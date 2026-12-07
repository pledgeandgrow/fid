#!/bin/bash
# adb-test.sh — XT68: run the test suite on Android through adb. Each test
# is built with `fid emit --target <target>` (the machine layer, no C
# compiler), pushed to the device or emulator, run there with adb shell,
# and its output, exit code and panic compared with the interpreter's
# (`fid run`), as scripts/cross-test.sh does for the Linux targets and
# scripts/wasm-test.sh for WebAssembly.
#
# Usage:
#   tests/android/adb-test.sh [test.fd ...]
#     no files: a starter set (hello, arithmetic, strings, vec, struct)
#     ALL=1:    the suite's normal tests and run-time panic tests (the
#               selection of scripts/cross-test.sh)
#   TARGET=<t>          default x86_64-android (the emulator on an x86
#                       host); aarch64-android for an ARM device
#   FID=<path to fid>   default release/fid.exe (release/fid off Windows)
#   ADB=<path to adb>   default: adb on PATH, else the SDK under
#                       %LOCALAPPDATA%\Android\Sdk on Windows
#   ADB_SERIAL=<serial> pick one device of `adb devices` (default: the only
#                       one; required when several are attached)
#   JOBS=<n>            parallel builds, default 4 (device runs are serial)
#   OUT=<dir>           default build/android-test/<target>
#   REUSE=1             keep the results of tests already run in $OUT
#   LANE_SKIPS=<file>   default scripts/lane-skips.txt (/dev/null: none)
#   ANDROID_LANE=<name> the lane name its patterns are matched against,
#                       default <target>
#   ANDROID_ROOT=1      use `adb root` on a userdebug emulator; required for
#                       filesystem AF_UNIX sockets (SELinux denies shell_data_file)
#
# The device must already be booted (the emulator: `emulator -avd <name>`;
# the script waits for sys.boot_completed). Results: $OUT/results.txt
# (PASS/FAIL/BUILD/SKIP per test) and a summary.
#
# How the run works: adb shell merges stdout and stderr, so the binaries
# are pushed once with a generated device-side script that runs each test
# with output redirected to files (and the test's `//@ env:` assignments),
# then the whole output tree comes back in one adb pull.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; *) HOST=other ;; esac
TARGET="${TARGET:-x86_64-android}"
if [ -z "${FID:-}" ]; then
  if [ "$HOST" = windows ]; then FID=release/fid.exe; else FID=release/fid; fi
fi
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
if [ -z "${ADB:-}" ]; then
  if command -v adb > /dev/null 2>&1; then
    ADB=adb
  elif [ "$HOST" = windows ] && [ -n "${LOCALAPPDATA:-}" ] && [ -x "$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe" ]; then
    ADB="$LOCALAPPDATA/Android/Sdk/platform-tools/adb.exe"
  else
    echo "adb-test: no adb (install the Android SDK platform-tools or set ADB=)" >&2
    exit 2
  fi
fi
JOBS="${JOBS:-4}"
OUT="${OUT:-build/android-test/$TARGET}"
LANE_SKIPS="${LANE_SKIPS:-scripts/lane-skips.txt}"
ANDROID_LANE="${ANDROID_LANE:-$TARGET}"
mkdir -p "$OUT"

# adb through Git Bash: MSYS turns /data/... into a Windows path without
# this, and adb's own arguments must stay exactly as written
adbh() { MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' "$ADB" ${ADB_SERIAL:+-s "$ADB_SERIAL"} "$@"; }

# --- device present and booted ----------------------------------------------
if ! adbh get-state > /dev/null 2>&1; then
  echo "adb-test: no device (start the emulator or attach one; adb devices)" >&2
  exit 2
fi
for i in $(seq 1 60); do
  bc=$(adbh shell 'getprop sys.boot_completed' 2>/dev/null | tr -d '\r')
  [ "$bc" = 1 ] && break
  sleep 5
done
if [ "${bc:-}" != 1 ]; then
  echo "adb-test: the device never finished booting" >&2
  exit 2
fi
if [ "${ANDROID_ROOT:-0}" = 1 ]; then
  adbh root > /dev/null 2>&1
  adbh wait-for-device > /dev/null 2>&1
  case "$(adbh shell id 2>/dev/null | tr -d '\r')" in uid=0\(root\)*) ;; *)
    echo "adb-test: ANDROID_ROOT=1 requested, but adb root did not provide a root shell" >&2
    exit 2
  ;; esac
fi

# --- test selection -----------------------------------------------------------
skip_re='^(test_comptime_basic|test_comptime_func|test_comptime_reflect|test_comptime_serialize|test_comptime_gen|test_http|test_json|test_tensor|test_autodiff|test_kv_cache|test_quantization|test_checkpoint|test_shard|test_lora|test_simd|test_shape|test_shape_verify|test_wasm|test_allocator|test_effect_handler|test_asm|test_asm_pe|test_bare.*|test_boot|test_interrupt|test_mmu|test_gat|test_ffi_header|test_dlopen|test_game_stdlib|test_kernel_serial|test_serial_hello|test_os_gaps|test_phase8b|test_vec_math|test_sqlite|test_pe_.*|test_parse_header_sqlite|test_lib_(sdl|gl|font|image|audio|audio_mixer|shader|mesh)|test_elf_native|test_dll_.*)\.fd$'
TESTS=()
if [ $# -gt 0 ]; then
  TESTS=("$@")
elif [ "${ALL:-}" = 1 ]; then
  experr=$'\n'$(awk 'FNR <= 3 && /expect-error/ { print FILENAME; nextfile } FNR > 3 { nextfile }' tests/bootstrap/*.fd)$'\n'
  for f in tests/bootstrap/*.fd; do
    b="${f##*/}"
    case "$b" in test_panic_*_fail.fd) TESTS+=("$f"); continue ;; esac
    case "$b" in *_fail.fd|*_fail2.fd) continue ;; esac
    if [[ "$b" =~ $skip_re ]]; then
      case "$b" in test_wasm_*) ;; *) continue ;; esac
    fi
    if [[ "$experr" == *$'\n'"$f"$'\n'* ]]; then continue; fi
    TESTS+=("$f")
  done
else
  for b in hello arithmetic strings test_vec_builtins test_struct_eq test_vec_f64 test_bg129_match_patterns; do
    TESTS+=("tests/bootstrap/$b.fd")
  done
fi

# The tests left out on this lane, "<test>|<reason>" lines
LSKIP=$'\n'
if [ -f "$LANE_SKIPS" ]; then
  while read -r spat stest swhy; do
    case "$spat" in ''|'#'*) continue ;; esac
    stest="${stest%$'\r'}"; swhy="${swhy%$'\r'}"
    sneg=0
    case "$spat" in '!'*) sneg=1; spat="${spat#!}" ;; esac
    smatch=0
    # shellcheck disable=SC2254
    case "$ANDROID_LANE" in $spat) smatch=1 ;; esac
    [ "$smatch" != "$sneg" ] && LSKIP="$LSKIP$stest|${swhy:-skipped on $ANDROID_LANE}"$'\n'
  done < "$LANE_SKIPS"
fi
# A `//@ backends:` line without `android` (one awk over all the files); one
# that names it: checked against the Expected output block (WBLK)
WBLK=$'\n'
if [ ${#TESTS[@]} -gt 0 ]; then
  while IFS='|' read -r bf bl; do
    [ -n "$bf" ] || continue
    bb="${bf##*/}"; bb="${bb%.fd}"
    case ",$bl," in *,android,*) WBLK="$WBLK$bb"$'\n' ;; *) LSKIP="$LSKIP$bb|its //@ backends: line is $bl"$'\n' ;; esac
  done < <(awk '{ sub(/\r$/, "") } /^\/\/@ backends:/ { v = $0; sub(/^\/\/@ backends: */, "", v); gsub(/[ \t]/, "", v); print FILENAME "|" v; nextfile }' "${TESTS[@]}" 2>/dev/null)
fi
ALL_TESTS=("${TESTS[@]+"${TESTS[@]}"}")
TESTS=()
lskip=0
for f in "${ALL_TESTS[@]+"${ALL_TESTS[@]}"}"; do
  b="${f##*/}"; b="${b%.fd}"
  if [[ "$LSKIP" == *$'\n'"$b|"* ]]; then lskip=$((lskip + 1)); else TESTS+=("$f"); fi
done
echo "adb-test ($TARGET): ${#TESTS[@]} tests, $JOBS at a time, output in $OUT$([ "$lskip" = 0 ] || echo " ($lskip skipped on $ANDROID_LANE)")"

# --- build + reference (parallel) ---------------------------------------------
one() {
  local f="$1" b; b=$(basename "$f" .fd)
  if [ "${REUSE:-}" = 1 ] && [ -f "$OUT/$b.actual_rc" ]; then return; fi
  local ev=() l
  while IFS= read -r l; do [ -n "$l" ] && ev+=("$l"); done < <(tr -d '\r' < "$f" | sed -n 's#^//@ env: *##p')
  timeout 120 env "${ev[@]+"${ev[@]}"}" "$FID" run "$f" < /dev/null > "$OUT/$b.expected" 2> "$OUT/$b.expected_err"
  echo $? > "$OUT/$b.expected_rc"
  timeout 600 "$FID" emit "$f" --target "$TARGET" -o "$OUT/$b.bin" > "$OUT/$b.build.log" 2>&1
  echo $? > "$OUT/$b.build_rc"
}
export -f one
export FID OUT REUSE TARGET
if [ ${#TESTS[@]} -gt 0 ]; then
  printf '%s\n' "${TESTS[@]}" | xargs -P "$JOBS" -I{} bash -c 'one "$@"' _ {}
fi

# --- push + run on the device (one round trip each way) ------------------------
DEV=/data/local/tmp/fidtest
run_names=()
for f in "${TESTS[@]+"${TESTS[@]}"}"; do
  b=$(basename "$f" .fd)
  if [ "$(cat "$OUT/$b.build_rc" 2>/dev/null)" = 0 ]; then
    run_names+=("$b")
    echo "$f" > "$OUT/$b.srcpath"
  fi
done
if [ ${#run_names[@]} -gt 0 ]; then
  adbh shell "rm -rf $DEV; mkdir -p $DEV/bin $DEV/out" < /dev/null > /dev/null 2>&1
  # the device-side script: one line per test, env assignments included
  {
    echo "cd /data/local/tmp/fidtest"
  } > "$OUT/device-run.sh"
  for b in "${run_names[@]+"${run_names[@]}"}"; do
    evline=""
    srcf=$(cat "$OUT/$b.srcpath" 2>/dev/null)
    while IFS= read -r l; do [ -n "$l" ] && evline="$evline $l"; done < <(tr -d '\r' < "$srcf" 2>/dev/null | sed -n 's#^//@ env: *##p')
    echo "timeout 120 env$evline /data/local/tmp/fidtest/bin/$b < /dev/null > /data/local/tmp/fidtest/out/$b.out 2> /data/local/tmp/fidtest/out/$b.err; echo \$? > /data/local/tmp/fidtest/out/$b.rc" >> "$OUT/device-run.sh"
  done
  for b in "${run_names[@]+"${run_names[@]}"}"; do
    adbh push "$OUT/$b.bin" "$DEV/bin/$b" > /dev/null 2>&1 || echo "adb-test: push failed for $b" >&2
  done
  # The fixtures tests read with paths relative to the repo root: all of
  # tests/bootstrap (data files, cparser headers, at_import/, the sources
  # some tests read), plus the website, robot-policy and qualified-name
  # fixtures outside it. Keep those paths in one tar unpacked at $DEV by the
  # device's toybox tar (XT66; ~75 MB, one push).
  (cd "$ROOT" && tar cf - --exclude='*.fidcache' --exclude='.fidcache' --exclude='*.fides-*' \
    tests/bootstrap docs examples/robot_policy/policy.onnx README.md stdlib/core.fd) > "$OUT/fixtures.tar"
  adbh push "$OUT/fixtures.tar" "$DEV/fixtures.tar" > /dev/null 2>&1
  adbh shell "cd $DEV && tar xf $DEV/fixtures.tar && rm $DEV/fixtures.tar" < /dev/null > /dev/null 2>&1
  rm -f "$OUT/fixtures.tar"
  adbh push "$OUT/device-run.sh" "$DEV/run.sh" > /dev/null 2>&1
  adbh shell "chmod 755 $DEV/bin/*; sh $DEV/run.sh" < /dev/null > /dev/null 2>&1
  rm -rf "$OUT/device"
  adbh pull "$DEV/out" "$OUT/device" > /dev/null 2>&1
  for b in "${run_names[@]+"${run_names[@]}"}"; do
    cp "$OUT/device/$b.out" "$OUT/$b.actual" 2>/dev/null || : > "$OUT/$b.actual"
    cp "$OUT/device/$b.err" "$OUT/$b.stderr" 2>/dev/null || : > "$OUT/$b.stderr"
    tr -d '\r' < "$OUT/device/$b.rc" 2>/dev/null | tr -d ' \n' > "$OUT/$b.actual_rc" || echo 124 > "$OUT/$b.actual_rc"
    [ -s "$OUT/$b.actual_rc" ] || echo 124 > "$OUT/$b.actual_rc"
  done
fi

# --- compare (the same rules as scripts/wasm-test.sh) ---------------------------
panic_key() { grep -a -m1 '^Panic:' "$1" 2>/dev/null | tr -d '\r' | sed -E 's/( at [^ ]+:[0-9]+| at line [0-9]+)? in [A-Za-z_][A-Za-z0-9_]*( \([^)]*\))?$//; s/^(Panic: [^:]*).*/\1/; s/ at line [0-9]+$//; s/ at 0x[0-9A-Fa-f]+$//'; }
interp_no_ref() {
  grep -aq -e 'is not available in the interpreter' \
           -e '^Panic: a C function pointer .* can only be called in a C build' \
           -e '^Panic: Unknown runtime function' \
           -e '^Panic: p_socket_listen: a TCP socket needs a native build' \
           -e 'the interpreter holds at most' \
           -e '^Panic: out of memory (allocating [0-9]* bytes)' \
           -e '^Panic: out of memory ([0-9]* bytes requested)' \
           -e '^Panic: Recursion depth limit ([0-9]*) exceeded' "$1" 2>/dev/null
}
block_of() {
  awk '
    { sub(/\r$/, "") }
    /^\/\/ Expected output:/ { on = 1; next }
    on && /^\/\/ Expected exit:/ { next }
    on && /^\/\// { sub(/^\/\/ ?/, ""); sub(/^[ \t]+/, ""); sub(/[ \t]+$/, ""); print; next }
    on { exit }
  ' "$1"
}
has_block() { grep -q '^// Expected output:' "$1" 2>/dev/null; }
block_exit_of() {
  local e
  e=$(tr -d '\r' < "$1" | sed -n 's#^// Expected exit: *\([0-9][0-9]*\).*#\1#p' | head -1)
  echo "${e:-0}"
}
same_as_block() {
  tr -d '\r' < "$1" 2>/dev/null | awk -v exp_file="$2" '
    BEGIN { n = 0; while ((getline l < exp_file) > 0) { n++; e[n] = l } }
    { sub(/^[ \t]+/, ""); sub(/[ \t]+$/, ""); m++; a[m] = $0 }
    END {
      if (m != n) exit 1
      for (i = 1; i <= n; i++) {
        if (e[i] ~ /\.\.\.$/) {
          p = substr(e[i], 1, length(e[i]) - 3)
          if (substr(a[i], 1, length(p)) != p) exit 1
        } else if (a[i] != e[i]) exit 1
      }
    }
  '
}
pass=0; fail=0; berr=0; skip=0
: > "$OUT/results.txt"
printf '%s' "$LSKIP" | while IFS='|' read -r sb swhy; do
  [ -n "$sb" ] || continue
  for f in "${ALL_TESTS[@]+"${ALL_TESTS[@]}"}"; do
    case "$f" in */"$sb.fd"|"$sb.fd") echo "SKIP  $sb ($swhy)" >> "$OUT/results.txt"; break ;; esac
  done
done
for f in "${TESTS[@]+"${TESTS[@]}"}"; do
  b=$(basename "$f" .fd)
  erc=$(cat "$OUT/$b.expected_rc" 2>/dev/null)
  if grep -aq '^Compilation error\|^Compilation errors\|^error: ' "$OUT/$b.expected" "$OUT/$b.expected_err" 2>/dev/null; then
    echo "SKIP  $b (fid run gives no reference: a compile error)" >> "$OUT/results.txt"; skip=$((skip+1)); continue
  fi
  byblock=0; whyblock=""
  if [[ "$WBLK" == *$'\n'"$b"$'\n'* ]] && has_block "$f"; then
    whyblock="its //@ backends: line names android"
  elif [ "$erc" = 124 ]; then
    whyblock="fid run timed out"
  elif interp_no_ref "$OUT/$b.expected_err"; then
    whyblock="fid run: $(grep -a -m1 '^Panic:' "$OUT/$b.expected_err" | tr -d '\r' | cut -c8-80)"
  fi
  if [ -n "$whyblock" ]; then
    if ! has_block "$f"; then
      echo "SKIP  $b (no reference: $whyblock, and the test has no Expected output)" >> "$OUT/results.txt"; skip=$((skip+1)); continue
    fi
    byblock=1
  fi
  if [ "$(cat "$OUT/$b.build_rc" 2>/dev/null)" != 0 ]; then
    echo "BUILD $b: $(grep -av '^\[build\]\|^\[prof\]' "$OUT/$b.build.log" 2>/dev/null | grep -a -m1 -i 'error\|not available\|panic\|INVALID' | cut -c1-160)" >> "$OUT/results.txt"
    berr=$((berr+1)); continue
  fi
  arc=$(cat "$OUT/$b.actual_rc" 2>/dev/null)
  if [ "$byblock" = 1 ]; then
    block_of "$f" > "$OUT/$b.expected_block"
    xrc=$(block_exit_of "$f")
    if [ "$arc" = "$xrc" ] && same_as_block "$OUT/$b.actual" "$OUT/$b.expected_block"; then
      echo "PASS  $b" >> "$OUT/results.txt"; pass=$((pass+1))
    else
      echo "FAIL  $b (rc $arc, its Expected output: rc $xrc; $whyblock)" >> "$OUT/results.txt"; fail=$((fail+1))
    fi
    continue
  fi
  if [ "$arc" = "$erc" ] && [ "$(panic_key "$OUT/$b.expected_err")" = "$(panic_key "$OUT/$b.stderr")" ] \
     && cmp -s <(tr -d '\r' < "$OUT/$b.expected") <(tr -d '\r' < "$OUT/$b.actual" 2>/dev/null); then
    echo "PASS  $b" >> "$OUT/results.txt"; pass=$((pass+1))
  else
    echo "FAIL  $b (rc $arc, interpreter $erc)" >> "$OUT/results.txt"; fail=$((fail+1))
  fi
done
skip=$((skip + lskip))
grep -v '^PASS' "$OUT/results.txt" | head -60
echo "adb-test ($TARGET): $pass passed, $fail failed, $berr did not build, $skip skipped (of ${#ALL_TESTS[@]})"
[ $fail = 0 ] && [ $berr = 0 ]

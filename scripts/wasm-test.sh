#!/bin/bash
# wasm-test.sh — run tests through the native WebAssembly backend (release
# F9): each test is built with `fid wasm` (compiler/wasm.fd, no C compiler),
# run under Node's WASI (scripts/wasm-run.mjs), and its output, exit code
# and panic message compared with the interpreter's (`fid run`), as
# scripts/cross-test.sh does for the other targets.
#
# Usage:
#   scripts/wasm-test.sh [test.fd ...]
#     no files: tests/bootstrap/test_wasm_*.fd and the F6 integer tests
#     ALL=1:    the suite's normal tests and run-time panic tests (the
#               selection of scripts/cross-test.sh)
#   FID=<path to fid>   default release/fid.exe (release/fid off Windows)
#   JOBS=<n>            parallel builds, default 4
#   OUT=<dir>           default build/wasm-native
#   REUSE=1             keep the results of tests already run in $OUT
#   LANE_SKIPS=<file>   default scripts/lane-skips.txt (/dev/null: none)
#   WASM_LANE=<name>    the lane name its patterns are matched against,
#                       default wasm32-wasi-native (so `wasm32-wasi*`
#                       entries hold for this lane and the C path's)
#   WASM_RUNTIME=<rt>   what runs each .wasm (XT41: a lane per runtime):
#                       node (default; scripts/wasm-run.mjs, Node's WASI),
#                       wasmtime (`wasmtime run`, the folder as "." and "/",
#                       the host's temporary directory as /tmp, the
#                       environment inherited), browser (headless Chrome/
#                       Chromium, scripts/wasm-browser-run.mjs: no file
#                       system, so a test that needs one is a SKIP "not
#                       available in the browser")
#
# XT41: before the suite the lane checks that the compiler it was given runs
# here at all (a preflight `fid version` and `fid run`), and a wasmtime trap
# is reported as node's host reports a panic, so a test that panics by design
# compares on both runtimes.
#
# Results: $OUT/results.txt (PASS/FAIL/BUILD/SKIP per test) and a summary.
#
# XT28: what a test cannot do on WebAssembly by its nature (threads that
# share memory, sockets, processes, C libraries, an x86-64-only main) is
# not built and is listed as "SKIP  <test> (<reason>)", from
#   - scripts/lane-skips.txt: "<lane pattern> <test> <reason>" (the list of
#     scripts/cross-test.sh), and
#   - the test's own `//@ backends:` line (scripts/verify/expect.py): a
#     test that names its backends and not `wasm` is skipped here.
# When the interpreter gives no reference (it timed out, cannot call C,
# lacks a runtime function, or hit its own memory or recursion limit), the
# test's `// Expected output:` block is the reference, as in
# scripts/cross-test.sh; with no block it is a SKIP. A test whose
# `//@ backends:` line names `wasm` is checked against its Expected output
# block, as scripts/verify/expect.py checks each backend it names, whatever
# `fid run` prints (a test the interpreter fails, or skips by design).
set -u
cd "$(dirname "$0")/.." || exit 1
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; *) HOST=other ;; esac
if [ -z "${FID:-}" ]; then
  if [ "$HOST" = windows ]; then FID=release/fid.exe; else FID=release/fid; fi
fi
JOBS="${JOBS:-4}"
OUT="${OUT:-build/wasm-native}"
LANE_SKIPS="${LANE_SKIPS:-scripts/lane-skips.txt}"
WASM_LANE="${WASM_LANE:-wasm32-wasi-native}"
WASM_RUNTIME="${WASM_RUNTIME:-node}"
case "$WASM_RUNTIME" in
  node|browser) ;;
  wasmtime) command -v wasmtime > /dev/null 2>&1 || { echo "wasm-test: WASM_RUNTIME=wasmtime but no wasmtime on PATH"; exit 2; } ;;
  *) echo "wasm-test: WASM_RUNTIME must be node, wasmtime or browser (got $WASM_RUNTIME)"; exit 2 ;;
esac
# wasmtime's /tmp: the host's temporary directory, as a path wasmtime reads
WT_TMP="${TMPDIR:-${TMP:-/tmp}}"
command -v cygpath > /dev/null 2>&1 && WT_TMP=$(cygpath -m "$WT_TMP")
mkdir -p "$OUT"

# XT41: a compiler that cannot run here turns every test into a failure of
# its own. On Dec 7 this lane recorded 1576 "BUILD <test>: " lines with an
# empty reason: release/fid was an artifact built on an AVX-512 runner and
# died with SIGILL (132) on a runner without it, so each log was empty and
# the reason grep found nothing (report_build, below). Say what is wrong
# once, before the suite, and stop.
sig_name() {   # $1 = a wait status: 128+N is the C name of signal N
  # Windows has no signals: a crash is an NTSTATUS above 0xC0000000
  # (0xC0000005 is an access violation)
  if [ "$1" -ge 3221225472 ] 2>/dev/null; then
    printf 'status 0x%X' "$1"
    return
  fi
  case $(($1 - 128)) in
    4) echo SIGILL ;;
    6) echo SIGABRT ;;
    7) echo SIGBUS ;;
    9) echo SIGKILL ;;
    11) echo SIGSEGV ;;
    15) echo SIGTERM ;;
    *) echo "signal $(($1 - 128))" ;;
  esac
}
preflight() {
  local out rc
  # every module is validated with it, and the node lane runs on it (TG16)
  command -v node > /dev/null 2>&1 || {
    echo "wasm-test: no node on PATH: every module is validated with it (tests/wasm/validate.mjs, TG16)"
    exit 2
  }
  out=$(timeout 120 "$FID" version 2>&1); rc=$?
  if [ "$rc" -ge 128 ]; then
    echo "wasm-test: $FID was killed by $(sig_name "$rc"): it does not run on this machine."
    echo "  An artifact built for another runner's CPU? scripts/ci/build-fid.sh asks zig for the baseline."
    exit 2
  elif [ "$rc" != 0 ]; then
    echo "wasm-test: $FID version exited $rc${out:+: $(printf '%s' "$out" | head -1)}"
    exit 2
  fi
  out=$(timeout 300 "$FID" run tests/bootstrap/hello.fd 2>&1); rc=$?
  if [ "$rc" -ge 128 ]; then
    echo "wasm-test: $FID run was killed by $(sig_name "$rc") on tests/bootstrap/hello.fd: the compiler does not work on this machine"
    exit 2
  elif [ "$rc" != 0 ] || [ -z "$out" ]; then
    echo "wasm-test: $FID run tests/bootstrap/hello.fd exited $rc with no output: the compiler does not work on this machine"
    exit 2
  fi
}
preflight

skip_re='^(test_comptime_basic|test_comptime_func|test_comptime_reflect|test_comptime_serialize|test_comptime_gen|test_http|test_json|test_tensor|test_autodiff|test_kv_cache|test_quantization|test_checkpoint|test_shard|test_lora|test_simd|test_shape|test_shape_verify|test_wasm|test_allocator|test_effect_handler|test_asm|test_asm_pe|test_bare.*|test_boot|test_interrupt|test_mmu|test_gat|test_ffi_header|test_dlopen|test_game_stdlib|test_kernel_serial|test_serial_hello|test_os_gaps|test_phase8b|test_vec_math|test_sqlite|test_pe_.*|test_parse_header_sqlite|test_lib_(sdl|gl|font|image|audio|audio_mixer|shader|mesh)|test_elf_native|test_dll_.*)\.fd$'
TESTS=()
if [ $# -gt 0 ]; then
  TESTS=("$@")
elif [ "${ALL:-}" = 1 ]; then
  # the files with `expect-error` in their first 3 lines, in one pass
  experr=$'\n'$(awk 'FNR <= 3 && /^[ \t]*\/\/[ \t]*expect-error[ \t]*:/ { print FILENAME; nextfile } FNR > 3 { nextfile }' tests/bootstrap/*.fd)$'\n'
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
  for f in tests/bootstrap/test_wasm_*.fd; do [ -f "$f" ] && TESTS+=("$f"); done
  for b in test_int_semantics test_panic_overflow_fail test_panic_div_zero_fail test_panic_min_div_fail; do
    TESTS+=("tests/bootstrap/$b.fd")
  done
fi

# The tests left out on this lane, "<test>|<reason>" lines
LSKIP=$'\n'
if [ -f "$LANE_SKIPS" ]; then
  while read -r spat stest swhy; do
    case "$spat" in ''|'#'*) continue ;; esac
    stest="${stest%$'\r'}"; swhy="${swhy%$'\r'}"   # a CRLF checkout
    sneg=0
    case "$spat" in '!'*) sneg=1; spat="${spat#!}" ;; esac
    smatch=0
    # shellcheck disable=SC2254
    case "$WASM_LANE" in $spat) smatch=1 ;; esac
    [ "$smatch" != "$sneg" ] && LSKIP="$LSKIP$stest|${swhy:-skipped on $WASM_LANE}"$'\n'
  done < "$LANE_SKIPS"
fi
# A `//@ backends:` line without `wasm` (one awk over all the files); one
# that names it: checked against the Expected output block (WBLK)
WBLK=$'\n'
if [ ${#TESTS[@]} -gt 0 ]; then
  while IFS='|' read -r bf bl; do
    [ -n "$bf" ] || continue
    bb="${bf##*/}"; bb="${bb%.fd}"
    case ",$bl," in *,wasm,*) WBLK="$WBLK$bb"$'\n' ;; *) LSKIP="$LSKIP$bb|its //@ backends: line is $bl"$'\n' ;; esac
  done < <(awk '{ sub(/\r$/, "") } /^\/\/@ backends:/ { v = $0; sub(/^\/\/@ backends: */, "", v); gsub(/[ \t]/, "", v); print FILENAME "|" v; nextfile }' "${TESTS[@]}" 2>/dev/null)
fi
ALL_TESTS=("${TESTS[@]+"${TESTS[@]}"}")
TESTS=()
lskip=0
for f in "${ALL_TESTS[@]+"${ALL_TESTS[@]}"}"; do
  b="${f##*/}"; b="${b%.fd}"
  if [[ "$LSKIP" == *$'\n'"$b|"* ]]; then lskip=$((lskip + 1)); else TESTS+=("$f"); fi
done
echo "fid wasm: ${#TESTS[@]} tests under $WASM_RUNTIME, $JOBS at a time, output in $OUT$([ "$lskip" = 0 ] || echo " ($lskip skipped on $WASM_LANE)")"

one() {
  local f="$1" b; b=$(basename "$f" .fd)
  if [ "${REUSE:-}" = 1 ] && [ -f "$OUT/$b.actual_rc" ]; then return; fi
  # the test's `//@ env: NAME=value` lines (scripts/verify/expect.py), set
  # for the reference run, the build and the run under Node
  local ev=() l
  while IFS= read -r l; do [ -n "$l" ] && ev+=("$l"); done < <(tr -d '\r' < "$f" | sed -n 's#^//@ env: *##p')
  timeout 120 env "${ev[@]+"${ev[@]}"}" "$FID" run "$f" < /dev/null > "$OUT/$b.expected" 2> "$OUT/$b.expected_err"
  echo $? > "$OUT/$b.expected_rc"
  timeout 600 env "${ev[@]+"${ev[@]}"}" "$FID" wasm "$f" -o "$OUT/$b.wasm" > "$OUT/$b.build.log" 2>&1
  local rc=$?
  echo $rc > "$OUT/$b.build_rc"
  # TG16: a module the engine does not validate counts as BUILD
  if [ $rc = 0 ] && ! node tests/wasm/validate.mjs "$OUT/$b.wasm" > "$OUT/$b.valid.log" 2>&1; then
    cat "$OUT/$b.valid.log" >> "$OUT/$b.build.log"
    echo 1 > "$OUT/$b.build_rc"
    rc=1
  fi
  if [ $rc = 0 ]; then
    case "$WASM_RUNTIME" in
      wasmtime)
        # XT41: wasmtime's default wasm stack (512 KiB) traps a deep
        # recursion that node's stack holds — test_cn80_deep_recursion,
        # 10,000 frames: "call stack exhausted", exit 134 — so give the lane
        # the room node has (8 MiB).
        # On Windows, MSYS rewrites --env TEMP=/tmp back to the host path and
        # inherited TEMP/TMP/TMPDIR override the guest values. Unset just those
        # three, keep every other test variable, and use the /tmp preopen below.
        timeout 60 env -u TEMP -u TMP -u TMPDIR "${ev[@]+"${ev[@]}"}" MSYS2_ARG_CONV_EXCL='*' MSYS_NO_PATHCONV=1 wasmtime run -W max-wasm-stack=8388608 -S inherit-env=y --env TEMP=/tmp --env TMPDIR=/tmp --env TMP=/tmp --dir .::. --dir .::/ --dir "$WT_TMP::/tmp" "$OUT/$b.wasm" < /dev/null > "$OUT/$b.actual" 2> "$OUT/$b.stderr" ;;
      browser)
        timeout 90 env "${ev[@]+"${ev[@]}"}" node scripts/wasm-browser-run.mjs "$OUT/$b.wasm" < /dev/null > "$OUT/$b.actual" 2> "$OUT/$b.stderr" ;;
      *)
        timeout 60 env "${ev[@]+"${ev[@]}"}" node scripts/wasm-run.mjs "$OUT/$b.wasm" < /dev/null > "$OUT/$b.actual" 2> "$OUT/$b.stderr" ;;
    esac
    local arc=$?
    # XT41: wasmtime reports a trap as the runtime's own error with exit
    # status 134 on Linux and 3 on Windows, where scripts/wasm-run.mjs (node)
    # turns it into what a panic is on the other targets — "Panic: ..." and
    # exit status 1 — so a
    # test that panics by design compares. Map it the same way, or the
    # deliberate dangling deref of test_deref_minimal fails on this lane
    # alone.
    if [ "$WASM_RUNTIME" = wasmtime ] && { [ "$arc" = 134 ] || [ "$arc" = 3 ]; } && grep -aq 'wasm trap:' "$OUT/$b.stderr" 2>/dev/null; then
      local trap
      trap=$(grep -a -m1 'wasm trap:' "$OUT/$b.stderr" | sed 's/.*wasm trap:[[:space:]]*//' | tr -d '\r')
      case "$trap" in
        'out of bounds memory access') pmsg='Invalid memory access (null or dangling pointer)' ;;
        'call stack exhausted') pmsg='Stack overflow' ;;
        *) pmsg="WebAssembly trap: $trap" ;;
      esac
      printf 'Panic: %s\n' "$pmsg" > "$OUT/$b.stderr"
      arc=1
    fi
    echo "$arc" > "$OUT/$b.actual_rc"
  fi
}
export -f one
export FID OUT REUSE WASM_RUNTIME WT_TMP
if [ ${#TESTS[@]} -gt 0 ]; then
  printf '%s\n' "${TESTS[@]}" | xargs -P "$JOBS" -I{} bash -c 'one "$@"' _ {}
fi

# The panic's message without its details (the interpreter also prints
# the operands, and " at line N", which compiled code does not)
panic_key() { grep -a -m1 '^Panic:' "$1" 2>/dev/null | tr -d '\r' | sed -E 's/( at [^ ]+:[0-9]+| at line [0-9]+)? in [A-Za-z_][A-Za-z0-9_]*( \([^)]*\))?$//; s/^(Panic: [^:]*).*/\1/; s/ at line [0-9]+$//; s/ at 0x[0-9A-Fa-f]+$//'; }
# What the interpreter cannot do, so that its run is no reference: call C
# (compiler/interp.fd "FFI function ... is not available in the interpreter",
# a C function pointer), a runtime function only a native build has
# ("p_socket_listen: a TCP socket needs a native build", test_http_server),
# a builtin it does not have, its own memory limit and its recursion limit
# (compiled code has neither), and the fid process itself out of memory (its
# C runtime's __p_oom, "out of memory (allocating N bytes)": the host's
# memory, not the program's)
interp_no_ref() {
  grep -aq -e 'is not available in the interpreter' \
           -e '^Panic: a C function pointer .* can only be called in a C build' \
           -e '^Panic: Unknown runtime function' \
           -e 'needs a native build' \
           -e 'the interpreter holds at most' \
           -e "^Panic: Out of memory: the interpreter's heap limit" \
           -e '^Panic: out of memory (allocating [0-9]* bytes)' \
           -e '^Panic: out of memory ([0-9]* bytes requested)' \
           -e '^Panic: Recursion depth limit ([0-9]*) exceeded' "$1" 2>/dev/null
}
# The test's `// Expected output:` block (scripts/cross-test.sh): each `// `
# stripped, a line ending in `...` matching any line that starts with the
# rest, `// Expected exit: N` (default 0), lines compared without their
# leading and trailing blanks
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
same_as_block() {   # $1 = actual output, $2 = expected lines (block_of)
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
# The first line where the output differs, for a FAIL's reason: "rc 0,
# interpreter 0" alone does not say what differed (test_fc75_interp_printf
# failed that way on one runner and passed in the same lane locally, XT41).
out_diff() {   # $1 = expected, $2 = actual; "" when the two agree
  awk '
    { sub(/\r$/, ""); sub(/[ \t]+$/, "") }
    FILENAME == ARGV[1] { want[++n] = $0; next }
    { got[++m] = $0 }
    END {
      k = (n > m ? n : m)
      for (i = 1; i <= k; i++)
        if (want[i] != got[i]) {
          printf "line %d: got %s, want %s\n", i, (i <= m ? got[i] : "(no line)"), (i <= n ? want[i] : "(no line)")
          exit
        }
    }
  ' "$1" "$2" 2>/dev/null | cut -c1-140
}
# Why a build failed, never empty: the compiler's own error line when there
# is one, else the exit status (a signal is a fid that cannot run here), else
# the log's last line. On Dec 7 the lane wrote 1576 "BUILD <test>: " lines
# with nothing after the colon, and there was nothing to go on (XT41).
build_reason() {   # $1 = build log, $2 = build status
  local why last
  why=$(grep -av '^\[build\]\|^\[prof\]' "$1" 2>/dev/null | grep -a -m1 -i 'error\|not available\|panic\|INVALID' | cut -c1-160)
  if [ -z "$why" ]; then
    case "${2:-}" in
      ''|*[!0-9]*) why="no build status" ;;
      *) if [ "$2" -ge 128 ]; then why="fid wasm was killed by $(sig_name "$2")"
         else why="fid wasm exited $2 with no message"; fi ;;
    esac
    last=$(grep -av '^\[build\]\|^\[prof\]' "$1" 2>/dev/null | grep -a -v '^[[:space:]]*$' | tail -1 | cut -c1-140)
    [ -n "$last" ] && why="$why: $last"
  fi
  printf '%s' "$why"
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
  # A compile error is no reference, and it is not a panic a backend can
  # reproduce: fid prints "Compilation error:" or a coded "error[E0NN]:" and
  # exits nonzero, so match both, not only the bare "error: " (XT41).
  cerr=""
  if [ "${erc:-0}" != 0 ]; then
    cerr=$(grep -ah -m1 '^Compilation error\|^Compilation errors\|^error: \|^error\[' "$OUT/$b.expected" "$OUT/$b.expected_err" 2>/dev/null | head -1 | tr -d '\r')
  fi
  if [ -n "$cerr" ]; then
    echo "SKIP  $b (fid run gives no reference: $(printf '%s' "$cerr" | cut -c1-120))" >> "$OUT/results.txt"; skip=$((skip+1)); continue
  fi
  byblock=0; whyblock=""
  if [[ "$WBLK" == *$'\n'"$b"$'\n'* ]] && has_block "$f"; then
    whyblock="its //@ backends: line names wasm"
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
  brc=$(cat "$OUT/$b.build_rc" 2>/dev/null)
  if [ "$brc" != 0 ]; then
    echo "BUILD $b: $(build_reason "$OUT/$b.build.log" "$brc")" >> "$OUT/results.txt"
    berr=$((berr+1)); continue
  fi
  # PL4: what WebAssembly has no way to do (processes) is a clear panic
  if grep -aq '^Panic: not available in WebAssembly' "$OUT/$b.stderr" 2>/dev/null; then
    echo "SKIP  $b ($(grep -a -m1 '^Panic: not available in WebAssembly' "$OUT/$b.stderr" | cut -c8-120))" >> "$OUT/results.txt"; skip=$((skip+1)); continue
  fi
  # XT41: the browser's host has no file system (scripts/wasm-browser-run.mjs)
  if [ "$WASM_RUNTIME" = browser ] && grep -aq '^Panic: not available in the browser' "$OUT/$b.stderr" 2>/dev/null; then
    echo "SKIP  $b ($(grep -a -m1 '^Panic: not available in the browser' "$OUT/$b.stderr" | cut -c8-120))" >> "$OUT/results.txt"; skip=$((skip+1)); continue
  fi
  # XT41: WASI reserves exit statuses 126 and up and wasmtime refuses them
  # (the runtime already passes only the low byte, wasi.fd): a test that
  # must end with one cannot pass under wasmtime, whatever the program does
  if [ "$WASM_RUNTIME" = wasmtime ]; then
    if [ "$byblock" = 1 ]; then wrc=$(block_exit_of "$f"); else wrc="${erc:-0}"; fi
    case "$wrc" in ''|*[!0-9]*) wrc=0 ;; esac
    if [ $((wrc & 255)) -ge 126 ]; then
      echo "SKIP  $b (exit status $((wrc & 255)): WASI reserves 126 and up, and wasmtime refuses them)" >> "$OUT/results.txt"; skip=$((skip+1)); continue
    fi
  fi
  arc=$(cat "$OUT/$b.actual_rc" 2>/dev/null)
  if [ "$byblock" = 1 ]; then
    block_of "$f" > "$OUT/$b.expected_block"
    xrc=$(block_exit_of "$f")
    if [ "$arc" = "$xrc" ] && same_as_block "$OUT/$b.actual" "$OUT/$b.expected_block"; then
      echo "PASS  $b" >> "$OUT/results.txt"; pass=$((pass+1))
    else
      d=$(out_diff "$OUT/$b.expected_block" "$OUT/$b.actual")
      [ -n "$d" ] && d=", output $d"
      echo "FAIL  $b (rc $arc, its Expected output: rc $xrc; $whyblock$d)" >> "$OUT/results.txt"; fail=$((fail+1))
    fi
    continue
  fi
  if [ "$arc" = "$erc" ] && [ "$(panic_key "$OUT/$b.expected_err")" = "$(panic_key "$OUT/$b.stderr")" ] \
     && cmp -s <(tr -d '\r' < "$OUT/$b.expected") <(tr -d '\r' < "$OUT/$b.actual" 2>/dev/null); then
    echo "PASS  $b" >> "$OUT/results.txt"; pass=$((pass+1))
  else
    d=$(out_diff "$OUT/$b.expected" "$OUT/$b.actual")
    if [ -n "$d" ]; then d=", output $d"
    else d=", panic: got '$(panic_key "$OUT/$b.stderr")', interpreter '$(panic_key "$OUT/$b.expected_err")'"
    fi
    echo "FAIL  $b (rc $arc, interpreter $erc$d)" >> "$OUT/results.txt"; fail=$((fail+1))
  fi
done
skip=$((skip + lskip))
grep -v '^PASS' "$OUT/results.txt" | head -60
echo "fid wasm ($WASM_RUNTIME): $pass passed, $fail failed, $berr did not build, $skip skipped (of ${#ALL_TESTS[@]})"
[ $fail = 0 ] && [ $berr = 0 ]

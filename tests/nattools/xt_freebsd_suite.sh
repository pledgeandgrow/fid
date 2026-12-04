#!/usr/bin/env bash
# Target roadmap XT49 / XT51: the test suite on a FreeBSD kernel. Each test
# is built with `fid emit --target <arch>-freebsd` (the machine layer, no C
# compiler); the images go onto a read-only FAT drive in batches, one
# FreeBSD boot per batch (the official bootonly ISO under QEMU, driven over
# the serial console by tests/nattools/fbvm.py), and each test's output,
# exit code and panic are compared with the interpreter's (`fid run` on
# this host) by the rules of tests/android/adb-test.sh and
# scripts/wasm-test.sh: the selection of scripts/cross-test.sh with ALL=1,
# scripts/lane-skips.txt for the lane `<arch>-freebsd`, a `//@ backends:`
# line without `run` (or no usable reference from `fid run`) checked
# against the test's `// Expected output:` block, `//@ env:` assignments.
#
#   FID=<fid> ISO=<bootonly iso> ARCH=aarch64 bash tests/nattools/xt_freebsd_suite.sh [tests...]
#
# Environment (and xt_freebsd_vm_check.sh's QEMU_DIR, FIRMWARE, ACCEL):
#   ALL=1      the whole suite (no files given: the default)
#   JOBS=<n>   parallel builds and references, default 2
#   BATCH=<n>  images per boot, default 250 (vvfat's FAT16 holds ~500 MB)
#   OUT=<dir>  default build/freebsd-suite/<arch>
#   REUSE=1    keep the builds, references and VM results already in OUT
#   MEM=<MB>   the VM's memory, default 2048
#   PORT       the serial console's first TCP port (one per batch), 4600
# The VM's working folder is a tmpfs holding a copy of tests/bootstrap's
# files, so tests that read fixtures by their path from the repository root
# find them, as `fid run` does from the root here. Each test runs with
# `timeout 120`, stdin /dev/null. Its stdout comes back base64-encoded
# (exact bytes), its stderr's first 20 lines as text.
# Results: $OUT/results.txt (PASS/FAIL/BUILD/SKIP per test) and a summary;
# exit 0 when nothing failed or failed to build.
set -u
cd "$(dirname "$0")/../.." || exit 2
ROOT=$(pwd)
FID="${FID:-release/fid.exe}"
case "$FID" in /* | [A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
ARCH="${ARCH:-aarch64}"
ISO="${ISO:-}"
JOBS="${JOBS:-2}"
BATCH="${BATCH:-250}"
MEM="${MEM:-2048}"
PORT="${PORT:-4600}"
TARGET="$ARCH-freebsd"
OUT="${OUT:-build/freebsd-suite/$ARCH}"
LANE_SKIPS="${LANE_SKIPS:-scripts/lane-skips.txt}"
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
PY=python3
command -v "$PY" > /dev/null 2>&1 || PY=python
if [ -z "$ISO" ] || [ ! -f "$ISO" ]; then
    echo "usage: FID=<fid> ISO=<FreeBSD bootonly iso> [ARCH=x86_64|aarch64] bash $0 [tests...]"
    exit 2
fi
if [ -z "${FID_HOME:-}" ]; then
    FID_HOME="$ROOT"
    command -v cygpath > /dev/null 2>&1 && FID_HOME=$(cygpath -w "$FID_HOME")
    export FID_HOME
fi

# --- test selection (adb-test.sh's) -------------------------------------
skip_re='^(test_comptime_basic|test_comptime_func|test_comptime_reflect|test_comptime_serialize|test_comptime_gen|test_http|test_json|test_tensor|test_autodiff|test_kv_cache|test_quantization|test_checkpoint|test_shard|test_lora|test_simd|test_shape|test_shape_verify|test_wasm|test_allocator|test_effect_handler|test_asm|test_asm_pe|test_bare.*|test_boot|test_interrupt|test_mmu|test_gat|test_ffi_header|test_dlopen|test_game_stdlib|test_kernel_serial|test_serial_hello|test_os_gaps|test_phase8b|test_vec_math|test_sqlite|test_pe_.*|test_parse_header_sqlite|test_lib_(sdl|gl|font|image|audio|audio_mixer|shader|mesh)|test_elf_native|test_dll_.*)\.fd$'
TESTS=()
if [ $# -gt 0 ]; then
    TESTS=("$@")
else
    experr=$'\n'$(awk 'FNR <= 3 && /expect-error/ { print FILENAME; nextfile } FNR > 3 { nextfile }' tests/bootstrap/*.fd)$'\n'
    for f in tests/bootstrap/*.fd; do
        b="${f##*/}"
        case "$b" in test_panic_*_fail.fd) TESTS+=("$f"); continue ;; esac
        case "$b" in *_fail.fd | *_fail2.fd) continue ;; esac
        if [[ "$b" =~ $skip_re ]]; then
            case "$b" in test_wasm_*) ;; *) continue ;; esac
        fi
        if [[ "$experr" == *$'\n'"$f"$'\n'* ]]; then continue; fi
        TESTS+=("$f")
    done
fi
LSKIP=$'\n'
if [ -f "$LANE_SKIPS" ]; then
    while read -r spat stest swhy; do
        case "$spat" in '' | '#'*) continue ;; esac
        stest="${stest%$'\r'}"
        swhy="${swhy%$'\r'}"
        sneg=0
        case "$spat" in '!'*) sneg=1; spat="${spat#!}" ;; esac
        smatch=0
        # shellcheck disable=SC2254
        case "$TARGET" in $spat) smatch=1 ;; esac
        [ "$smatch" != "$sneg" ] && LSKIP="$LSKIP$stest|${swhy:-skipped on $TARGET}"$'\n'
    done < "$LANE_SKIPS"
fi
# a native lane runs a test whatever its `//@ backends:` line names; a line
# without `run` is checked against the Expected output block (cross-test.sh)
WBLK=$'\n'
if [ ${#TESTS[@]} -gt 0 ]; then
    while IFS='|' read -r bf bl; do
        [ -n "$bf" ] || continue
        bb="${bf##*/}"
        bb="${bb%.fd}"
        case ",$bl," in *,run,*) ;; *) WBLK="$WBLK$bb"$'\n' ;; esac
    done < <(awk '{ sub(/\r$/, "") } /^\/\/@ backends:/ { v = $0; sub(/^\/\/@ backends: */, "", v); gsub(/[ \t]/, "", v); print FILENAME "|" v; nextfile }' "${TESTS[@]}" 2> /dev/null)
fi
ALL_TESTS=("${TESTS[@]}")
TESTS=()
lskip=0
for f in "${ALL_TESTS[@]}"; do
    b="${f##*/}"
    b="${b%.fd}"
    if [[ "$LSKIP" == *$'\n'"$b|"* ]]; then lskip=$((lskip + 1)); else TESTS+=("$f"); fi
done
echo "freebsd-suite ($TARGET): ${#TESTS[@]} tests, $JOBS builds at a time, $BATCH per boot, output in $OUT ($lskip skipped on $TARGET)"

# --- build + reference (parallel) ---------------------------------------
one() {
    local f="$1" b
    b=$(basename "$f" .fd)
    if [ "${REUSE:-}" = 1 ] && [ -f "$OUT/$b.build_rc" ]; then return; fi
    local ev=() l
    while IFS= read -r l; do [ -n "$l" ] && ev+=("$l"); done < <(tr -d '\r' < "$f" | sed -n 's#^//@ env: *##p')
    timeout 120 env "${ev[@]+"${ev[@]}"}" "$FID" run "$f" < /dev/null > "$OUT/$b.expected" 2> "$OUT/$b.expected_err"
    echo $? > "$OUT/$b.expected_rc"
    timeout 600 "$FID" emit "$f" --target "$TARGET" -o "$OUT/bin/$b" > "$OUT/$b.build.log" 2>&1
    echo $? > "$OUT/$b.build_rc"
    rm -f "$OUT/bin/$b".fides-* 2> /dev/null
}
export -f one
export FID OUT REUSE TARGET
mkdir -p "$OUT/bin"
printf '%s\n' "${TESTS[@]}" | xargs -P "$JOBS" -I{} bash -c 'one "$@"' _ {}

# --- run in the VM, BATCH images per boot --------------------------------
QEMU_DIR="${QEMU_DIR:-}"
ACCEL="${ACCEL:-}"
if [ -z "$ACCEL" ]; then
    if [ "$ARCH" = aarch64 ]; then
        ACCEL=tcg
    elif [ -w /dev/kvm ]; then
        ACCEL=kvm
    elif [ "${OS:-}" = Windows_NT ]; then
        ACCEL=whpx
    else
        ACCEL=tcg
    fi
fi
FIRMWARE="${FIRMWARE:-}"
if [ -z "$FIRMWARE" ]; then
    if [ "$ARCH" = x86_64 ]; then
        cands=("$QEMU_DIR/share/edk2-x86_64-code.fd" /usr/share/qemu/edk2-x86_64-code.fd /usr/share/ovmf/OVMF.fd /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd)
    else
        cands=("$QEMU_DIR/share/edk2-aarch64-code.fd" /usr/share/qemu/edk2-aarch64-code.fd /usr/share/AAVMF/AAVMF_CODE.fd /usr/share/qemu-efi-aarch64/QEMU_EFI.fd)
    fi
    for c in "${cands[@]}"; do
        if [ -f "$c" ]; then FIRMWARE="$c"; break; fi
    done
fi
if [ -z "$FIRMWARE" ]; then
    echo "no EFI firmware for $ARCH (set FIRMWARE)"
    exit 2
fi
FW_MODE=bios
case "$(basename "$FIRMWARE")" in edk2-*-code.fd | *_CODE*) FW_MODE=pflash ;; esac
QEMU=qemu-system-x86_64
[ "$ARCH" = aarch64 ] && QEMU=qemu-system-aarch64
[ -n "$QEMU_DIR" ] && QEMU="$QEMU_DIR/$QEMU"
ISO_ABS="$ISO"
case "$ISO" in /* | [A-Za-z]:*) ;; *) ISO_ABS="$ROOT/$ISO" ;; esac
DRIVER="$ROOT/tests/nattools/fbvm.py"
if command -v cygpath > /dev/null 2>&1; then
    ISO_ABS=$(cygpath -m "$ISO_ABS")
    FIRMWARE=$(cygpath -m "$FIRMWARE")
    DRIVER=$(cygpath -m "$DRIVER")
fi

runnable=()
for f in "${TESTS[@]}"; do
    b=$(basename "$f" .fd)
    if [ "$(cat "$OUT/$b.build_rc" 2> /dev/null)" = 0 ] && [ -f "$OUT/bin/$b" ]; then
        if [ "${REUSE:-}" = 1 ] && [ -f "$OUT/vm/$b.rc" ]; then continue; fi
        runnable+=("$f")
    fi
done
mkdir -p "$OUT/vm"
nb=0
i=0
while [ $i -lt ${#runnable[@]} ]; do
    nb=$((nb + 1))
    XF="$OUT/xfer"
    rm -rf "$XF"
    mkdir -p "$XF/bin" "$XF/tests"
    # the fixtures: tests/bootstrap without the sources' caches
    (cd tests && tar cf - --exclude='*.fidcache' --exclude='.fidcache' --exclude='*.fides-*' bootstrap) | (cd "$XF/tests" && tar xf -)
    : > "$XF/run.sh"
    cat >> "$XF/run.sh" << 'EOF'
#!/bin/sh
# one batch: the fixtures copied to a tmpfs once, then each program run
# from its root
W=/tmp/w
mkdir -p $W
mount -t tmpfs -o size=900m tmpfs $W 2> /dev/null
mkdir -p $W/root
cp -R /tmp/f/tests $W/root/
cd $W/root
EOF
    k=0
    while [ $k -lt "$BATCH" ] && [ $i -lt ${#runnable[@]} ]; do
        f="${runnable[$i]}"
        b=$(basename "$f" .fd)
        cp "$OUT/bin/$b" "$XF/bin/$b"
        evline=""
        while IFS= read -r l; do [ -n "$l" ] && evline="$evline $l"; done < <(tr -d '\r' < "$f" | sed -n 's#^//@ env: *##p')
        cat >> "$XF/run.sh" << EOF
timeout 120 env$evline /tmp/f/bin/$b < /dev/null > /tmp/o 2> /tmp/e; rc=\$?
echo "RES $b \$rc"
head -c 4000000 /tmp/o | b64encode -r - | sed 's/^/B64 $b /'
head -n 20 /tmp/e | sed 's/^/ERR $b /'
EOF
        i=$((i + 1))
        k=$((k + 1))
    done
    echo 'echo RUN_DONE' >> "$XF/run.sh"
    echo "batch $nb: $k image(s), booting FreeBSD ($ARCH, $ACCEL)"
    (cd "$OUT" && "$PY" -I "$DRIVER" "$QEMU" "$ARCH" "$ACCEL" "$FIRMWARE" "$ISO_ABS" "$((PORT + nb))" "vm-serial-$nb.log" 7200 "$FW_MODE" "$MEM" xfer) > "$OUT/vm-$nb.out" 2>&1
    if ! grep -q '^RUN_DONE' "$OUT/vm-$nb.out"; then
        echo "batch $nb: the VM run did not finish: $OUT/vm-$nb.out"
        tail -n 15 "$OUT/vm-$nb.out"
    fi
    # split the batch's results into vm/<test>.{out,err,rc}
    "$PY" -I - "$OUT/vm-$nb.out" "$OUT/vm" << 'PYEOF'
import base64, os, re, sys
src, dst = sys.argv[1], sys.argv[2]
outs, errs, rcs = {}, {}, {}
for line in open(src, encoding='utf-8', errors='replace'):
    line = line.rstrip('\n')
    m = re.match(r'RES (\S+) (\d+)$', line)
    if m:
        rcs[m.group(1)] = m.group(2)
        outs.setdefault(m.group(1), [])
        errs.setdefault(m.group(1), [])
        continue
    m = re.match(r'B64 (\S+) (\S*)$', line)
    if m:
        outs.setdefault(m.group(1), []).append(m.group(2))
        continue
    m = re.match(r'ERR (\S+) (.*)$', line)
    if m:
        errs.setdefault(m.group(1), []).append(m.group(2))
for t, rc in rcs.items():
    data = base64.b64decode(''.join(outs.get(t, [])) or b'')
    open(os.path.join(dst, t + '.out'), 'wb').write(data)
    open(os.path.join(dst, t + '.err'), 'w', encoding='utf-8').write(''.join(l + '\n' for l in errs.get(t, [])))
    open(os.path.join(dst, t + '.rc'), 'w').write(rc + '\n')
PYEOF
done
rm -rf "$OUT/xfer"

# --- compare (adb-test.sh's rules) ---------------------------------------
panic_key() { grep -a -m1 '^Panic:' "$1" 2> /dev/null | tr -d '\r' | sed -E 's/( at [^ ]+:[0-9]+| at line [0-9]+)? in [A-Za-z_][A-Za-z0-9_]*( \([^)]*\))?$//; s/^(Panic: [^:]*).*/\1/; s/ at line [0-9]+$//; s/ at 0x[0-9A-Fa-f]+$//'; }
interp_no_ref() {
    grep -aq -e 'is not available in the interpreter' \
        -e '^Panic: a C function pointer .* can only be called in a C build' \
        -e '^Panic: Unknown runtime function' \
        -e 'the interpreter holds at most' \
        -e '^Panic: out of memory (allocating [0-9]* bytes)' \
        -e '^Panic: out of memory ([0-9]* bytes requested)' \
        -e '^Panic: Recursion depth limit ([0-9]*) exceeded' "$1" 2> /dev/null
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
has_block() { grep -q '^// Expected output:' "$1" 2> /dev/null; }
block_exit_of() {
    local e
    e=$(tr -d '\r' < "$1" | sed -n 's#^// Expected exit: *\([0-9][0-9]*\).*#\1#p' | head -1)
    echo "${e:-0}"
}
same_as_block() {
    tr -d '\r' < "$1" 2> /dev/null | awk -v exp_file="$2" '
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
pass=0
fail=0
berr=0
skip=0
: > "$OUT/results.txt"
printf '%s' "$LSKIP" | while IFS='|' read -r sb swhy; do
    [ -n "$sb" ] || continue
    for f in "${ALL_TESTS[@]}"; do
        case "$f" in */"$sb.fd" | "$sb.fd") echo "SKIP  $sb ($swhy)" >> "$OUT/results.txt"; break ;; esac
    done
done
for f in "${TESTS[@]}"; do
    b=$(basename "$f" .fd)
    erc=$(cat "$OUT/$b.expected_rc" 2> /dev/null)
    if grep -aq '^Compilation error\|^Compilation errors\|^error: ' "$OUT/$b.expected" "$OUT/$b.expected_err" 2> /dev/null; then
        echo "SKIP  $b (fid run gives no reference: a compile error)" >> "$OUT/results.txt"
        skip=$((skip + 1))
        continue
    fi
    byblock=0
    whyblock=""
    if [[ "$WBLK" == *$'\n'"$b"$'\n'* ]] && has_block "$f"; then
        whyblock="its //@ backends: line leaves out run"
    elif [ "$erc" = 124 ]; then
        whyblock="fid run timed out"
    elif interp_no_ref "$OUT/$b.expected_err"; then
        whyblock="fid run: $(grep -a -m1 '^Panic:' "$OUT/$b.expected_err" | tr -d '\r' | cut -c8-80)"
    fi
    if [ -n "$whyblock" ]; then
        if ! has_block "$f"; then
            echo "SKIP  $b (no reference: $whyblock, and the test has no Expected output)" >> "$OUT/results.txt"
            skip=$((skip + 1))
            continue
        fi
        byblock=1
    fi
    if [ "$(cat "$OUT/$b.build_rc" 2> /dev/null)" != 0 ]; then
        echo "BUILD $b: $(grep -av '^\[build\]\|^\[prof\]' "$OUT/$b.build.log" 2> /dev/null | grep -a -m1 -i 'error\|not available\|panic\|INVALID' | cut -c1-160)" >> "$OUT/results.txt"
        berr=$((berr + 1))
        continue
    fi
    if [ ! -f "$OUT/vm/$b.rc" ]; then
        echo "FAIL  $b (no result from the VM)" >> "$OUT/results.txt"
        fail=$((fail + 1))
        continue
    fi
    arc=$(tr -d ' \r\n' < "$OUT/vm/$b.rc")
    if [ "$byblock" = 1 ]; then
        block_of "$f" > "$OUT/$b.expected_block"
        xrc=$(block_exit_of "$f")
        if [ "$arc" = "$xrc" ] && same_as_block "$OUT/vm/$b.out" "$OUT/$b.expected_block"; then
            echo "PASS  $b" >> "$OUT/results.txt"
            pass=$((pass + 1))
        else
            echo "FAIL  $b (rc $arc, its Expected output: rc $xrc; $whyblock)" >> "$OUT/results.txt"
            fail=$((fail + 1))
        fi
        continue
    fi
    if [ "$arc" = "$erc" ] && [ "$(panic_key "$OUT/$b.expected_err")" = "$(panic_key "$OUT/vm/$b.err")" ] \
        && cmp -s <(tr -d '\r' < "$OUT/$b.expected") <(tr -d '\r' < "$OUT/vm/$b.out"); then
        echo "PASS  $b" >> "$OUT/results.txt"
        pass=$((pass + 1))
    else
        echo "FAIL  $b (rc $arc, interpreter $erc)" >> "$OUT/results.txt"
        fail=$((fail + 1))
    fi
done
skip=$((skip + lskip))
grep -v '^PASS' "$OUT/results.txt" | grep -v '^SKIP' | head -80
echo "freebsd-suite ($TARGET): $pass passed, $fail failed, $berr did not build, $skip skipped (of ${#ALL_TESTS[@]})"
[ $fail = 0 ] && [ $berr = 0 ]

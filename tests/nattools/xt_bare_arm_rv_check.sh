#!/usr/bin/env bash
# Target roadmap XT100: the bare-metal tests on ARM64 and RISC-V 64 under
# QEMU, as scripts/bare-qemu-test.sh boots them on x86 (bare-metal.yml).
#
#   FID=release/fid.exe bash tests/nattools/xt_bare_arm_rv_check.sh [tests...]
#
# 1. The harness itself (always): two images written here (an ELF of a few
#    instructions per architecture) print "OK" and exit with status 3 the
#    way a freestanding program does on each machine:
#      aarch64  qemu-system-aarch64 -M virt -cpu cortex-a53 -kernel <elf>
#               -semihosting-config enable=on,target=native: the PL011 UART
#               at 0x09000000 is stdout, semihosting SYS_EXIT_EXTENDED
#               (ADP_Stopped_ApplicationExit, code) is QEMU's exit status
#      riscv64  qemu-system-riscv64 -M virt -bios default -kernel <elf>
#               (OpenSBI, then the image in S-mode at 0x80200000): the
#               16550 UART at 0x10000000 (or the SBI console) is stdout,
#               the SiFive test device at 0x100000 ends QEMU (0x5555: 0;
#               code << 16 | 0x3333: code); OpenSBI's banner comes first,
#               so the program's lines are the output's last ones
# 2. The bare tests (default: the ones that are not about x86's paging,
#    interrupts or faults: test_bare_print, test_bare_panic_handler, and
#    test_bare_vectors, XT95's exception vectors: brk / ebreak to an
#    @interrupt function that prints and returns; test_bare_uart, XT97's
#    PL011 / 16550 driver through Volatile; examples/riscv_virt_hello.fd,
#    XT99's board example (its `//@ arch: riscv64` line keeps it to that
#    machine); a
#    test with no `// Expected output:` block is not run): `fid emit <t> --bare --target
#    <arch>-none`, the image's machine checked (an ELF for EM_AARCH64 183 /
#    EM_RISCV 243), booted as above, its output and exit status compared
#    with the test's `// Expected output:` / `// Expected exit:` (as
#    bare-qemu-test.sh reads them).
#    Until --bare builds ARM64 and RISC-V images (target roadmap XT93,
#    XT94: on Nov 28 `--bare --target aarch64-none` still wrote the x86
#    Multiboot kernel), step 2 reports what it got and is skipped, with a
#    warning; XT_BARE_STRICT=1 makes that a failure.
#
# Environment: FID; QEMU_DIR (where qemu-system-* are; default PATH); ARCHS
# (default "aarch64 riscv64"); OUT; TIMEOUT (seconds per boot, default 30).
# Exit status: the number of failures.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID="${FID:-release/fid.exe}"
OUT="${OUT:-$(mktemp -d "${TMPDIR:-/tmp}/xt-bare-armrv.XXXXXX")}"
ARCHS="${ARCHS:-aarch64 riscv64}"
TIMEOUT="${TIMEOUT:-30}"
QEMU_DIR="${QEMU_DIR:-}"
STRICT="${XT_BARE_STRICT:-0}"
PY=python3
command -v "$PY" > /dev/null 2>&1 || PY=python
mkdir -p "$OUT"
fails=0
skips=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

qemu_for() {
    local q=qemu-system-$1
    [ -n "$QEMU_DIR" ] && q="$QEMU_DIR/$q"
    echo "$q"
}

# boot <arch> <elf> <out>: QEMU's exit status
boot() {
    local arch=$1 elf=$2 out=$3 q
    q=$(qemu_for "$arch")
    local img="$elf"
    command -v cygpath > /dev/null 2>&1 && img=$(cygpath -m "$elf")
    if [ "$arch" = aarch64 ]; then
        timeout "$TIMEOUT" "$q" -M virt -cpu cortex-a53 -m 128M -display none -serial stdio \
            -monitor none -no-reboot -nic none -semihosting-config enable=on,target=native \
            -kernel "$img" < /dev/null > "$out" 2> "$out.err"
    else
        timeout "$TIMEOUT" "$q" -M virt -m 128M -display none -serial stdio -monitor none \
            -no-reboot -nic none -bios default -kernel "$img" < /dev/null > "$out" 2> "$out.err"
    fi
}

# the program's lines of a boot's output: \r dropped; on RISC-V the last n
# lines (after OpenSBI's banner)
program_lines() {
    local arch=$1 out=$2 n=$3
    if [ "$arch" = riscv64 ]; then
        tr -d '\r' < "$out" | tail -n "$n"
    else
        tr -d '\r' < "$out"
    fi
}

expected_of() {
    awk '
      { sub(/\r$/, "") }
      /^\/\/ Expected output:/ { on = 1; next }
      on && /^\/\/ Expected exit:/ { next }
      on && /^\/\// { sub(/^\/\/ ?/, ""); print; next }
      on { exit }
    ' "$1"
}
exit_of() {
    local e
    e=$(tr -d '\r' < "$1" | sed -n 's#^// Expected exit: *\([0-9][0-9]*\).*#\1#p' | head -1)
    echo "${e:-0}"
}

# --- 1. the harness ---------------------------------------------------------
"$PY" - "$OUT" <<'PYEOF'
import os, struct, sys
out = sys.argv[1]
def elf(path, machine, base, code):
    ehdr = struct.pack('<4sBBBBB7sHHIQQQIHHHHHH', b'\x7fELF', 2, 1, 1, 0, 0, b'\0' * 7,
                       2, machine, 1, base, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    ph = struct.pack('<IIQQQQQQ', 1, 7, 0x1000, base, base, len(code), len(code), 0x1000)
    d = ehdr + ph
    open(path, 'wb').write(d + b'\0' * (0x1000 - len(d)) + code)
# movz x1, #0x900, lsl 16; three `mov w2, #c; strb w2, [x1]` ("OK\n");
# adr x1, blk; mov x0, #0x20; hlt #0xf000; b .; blk: 0x20026, 3
a64 = bytes.fromhex('0120a1d2e209805222000039620980522200003942018052220000'
                    '39a1000010000480d200005ed4000000141f2003d5'
                    '26000200000000000300000000000000')
# lui t0, 0x10000; three `li t1, c; sb t1, 0(t0)`; lui t0, 0x100;
# li t1, 0x33333; sw t1, 0(t0); j .
rv = bytes.fromhex('b70200101303f004238062001303b00423806200'
                   '1303a00023806200b702100037330300130333332'
                   '3a062006f000000')
elf(os.path.join(out, 'harness.aarch64.elf'), 183, 0x40080000, a64)
elf(os.path.join(out, 'harness.riscv64.elf'), 243, 0x80200000, rv)
PYEOF
for arch in $ARCHS; do
    q=$(qemu_for "$arch")
    if ! command -v "$q" > /dev/null 2>&1 && [ ! -x "$q" ] && [ ! -x "$q.exe" ]; then
        bad "$arch: no $q (apt install qemu-system-arm / qemu-system-misc opensbi)"
        continue
    fi
    boot "$arch" "$OUT/harness.$arch.elf" "$OUT/harness.$arch.out"
    st=$?
    got=$(program_lines "$arch" "$OUT/harness.$arch.out" 1)
    if [ "$st" = 3 ] && [ "$got" = OK ]; then
        ok "$arch harness: UART output and exit status 3 through QEMU"
    else
        bad "$arch harness: status $st, output '$got' ($OUT/harness.$arch.out, .err)"
    fi
done

# --- 2. the bare tests ------------------------------------------------------
TESTS=("$@")
if [ ${#TESTS[@]} -eq 0 ]; then
    TESTS=(tests/bootstrap/test_bare_print.fd tests/bootstrap/test_bare_panic_handler.fd
        tests/bootstrap/test_bare_vectors.fd tests/bootstrap/test_bare_uart.fd
        examples/riscv_virt_hello.fd)
fi
for arch in $ARCHS; do
    want_m=183
    [ "$arch" = riscv64 ] && want_m=243
    for t in "${TESTS[@]}"; do
        name=$(basename "$t" .fd)
        grep -q '^// Expected output:' "$t" || continue
        # `//@ arch: <a> [<b>]`: a board example for those machines only
        only=$(tr -d '\r' < "$t" | sed -n 's#^//@ arch: *##p' | head -1)
        if [ -n "$only" ]; then
            case " $only " in *" $arch "*) ;; *) continue ;; esac
        fi
        img="$OUT/$name.$arch.elf"
        rm -f "$img" "$img.exe"
        if ! "$FID" emit "$t" --bare --target "$arch-none" -o "$img" > "$img.log" 2>&1; then
            bad "$arch $name: build: $(grep -v '^\[' "$img.log" | tail -n 2 | tr '\n' ' ')"
            continue
        fi
        [ -f "$img" ] || img="$img.exe"
        what=$("$PY" - "$img" "$want_m" <<'PYEOF'
import struct, sys
d = open(sys.argv[1], 'rb').read()
want = int(sys.argv[2])
if d[:4] == b'\x7fELF':
    m = struct.unpack_from('<H', d, 18)[0]
    print('ok' if m == want else 'an ELF for machine %d' % m)
elif d[:2] == b'MZ':
    print('a PE (Windows) image')
elif struct.pack('<I', 0x1BADB002) in d[:8192]:
    print('the x86 Multiboot kernel')
else:
    print('no ELF (%d bytes)' % len(d))
PYEOF
)
        if [ "$what" != ok ]; then
            msg="$arch $name: --bare --target $arch-none wrote $what, not an $arch ELF (target roadmap XT93/XT94)"
            if [ "$STRICT" = 1 ]; then
                bad "$msg"
            else
                echo "skip $msg"
                skips=$((skips + 1))
                [ -n "${GITHUB_ACTIONS:-}" ] && echo "::warning::$msg"
            fi
            continue
        fi
        expected_of "$t" > "$OUT/$name.$arch.want"
        want_rc=$(exit_of "$t")
        boot "$arch" "$img" "$OUT/$name.$arch.out"
        st=$?
        n=$(wc -l < "$OUT/$name.$arch.want")
        program_lines "$arch" "$OUT/$name.$arch.out" "$n" > "$OUT/$name.$arch.got"
        if [ "$st" = "$want_rc" ] && cmp -s "$OUT/$name.$arch.want" "$OUT/$name.$arch.got"; then
            ok "$arch $name"
        else
            bad "$arch $name: status $st (want $want_rc); diff $OUT/$name.$arch.want $OUT/$name.$arch.got"
            diff "$OUT/$name.$arch.want" "$OUT/$name.$arch.got" | head -10 | sed 's/^/    /'
        fi
    done
done
if [ "$fails" -gt 0 ]; then
    echo "xt_bare_arm_rv_check: $fails failure(s) (outputs in $OUT)"
    exit "$fails"
fi
echo "xt_bare_arm_rv_check: no failure, $skips skipped (outputs in $OUT)"

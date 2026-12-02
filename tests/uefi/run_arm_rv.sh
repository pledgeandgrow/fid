#!/usr/bin/env bash
# tests/uefi/run_arm_rv.sh — UEFI applications of the machine layer for
# AArch64 and RISC-V 64 under QEMU + EDK2 (target roadmap XT89-XT92; the
# x86-64 `--uefi` images of pe_ir are tests/uefi/run.sh's).
#
#   FID=build/uefi/fid.exe bash tests/uefi/run_arm_rv.sh
#
# Per architecture (ARCHS, default "aarch64 riscv64"):
#   0. the harness: tests/uefi/efi_harness.py writes a PE32+ of a few
#      instructions (no compiler of ours) that prints "harness OK" and powers
#      off through ResetSystem; it must boot and QEMU must exit by itself.
#      A failure here is the QEMU/EDK2 setup's, not fid's.
#   1. `fid emit tests/uefi/uefi_arm_rv_hello.fd --target <arch>-uefi` and
#      tests/uefi/uefi_arm_rv_return.fd the same way ("Emitted UEFI
#      application" required)
#   2. tests/uefi/check_efi_nat.py on both images (PE32+ for machine 0xAA64 /
#      0x5064, EFI_APPLICATION, sections and their permissions, the UEFI
#      entry, every DIR64 base relocation); --dump of the hello image
#   3. hello booted as the removable-media boot file EFI/BOOT/BOOTAA64.EFI /
#      BOOTRISCV64.EFI of a FAT folder: its `// Expected output:` lines must
#      be on the console in order (ConOut, then the UART after
#      ExitBootServices), and QEMU must exit by itself (the program's
#      ResetSystem(EfiResetShutdown)), not by the timeout
#   4. the return path: no boot file, so EDK2 starts its UEFI shell, whose
#      startup.nsh runs ret.efi, echoes %lasterror% and resets: the
#      program's line, then "status 0x3" (main's result, handed back to the
#      shell through nat_uefi_return), and QEMU exits
#
# Environment: FID (default release/fid.exe); QEMU_DIR (where
# qemu-system-aarch64/-riscv64 and share/edk2-*.fd are; default: PATH, else
# "C:\Program Files\qemu"); FW_DIR (the edk2-*.fd files; default
# $QEMU_DIR/share, else /usr/share/qemu); ARCHS; OUT (default a new
# temporary folder); TIMEOUT (seconds per boot, default 120).
# Exit status: the number of failures.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID="${FID:-release/fid.exe}"
ARCHS="${ARCHS:-aarch64 riscv64}"
TIMEOUT="${TIMEOUT:-120}"
OUT="${OUT:-$(mktemp -d "${TMPDIR:-/tmp}/uefi-armrv.XXXXXX")}"
mkdir -p "$OUT"
PY=python3
command -v "$PY" > /dev/null 2>&1 || PY=python
QEMU_DIR="${QEMU_DIR:-}"
if [ -z "$QEMU_DIR" ] && ! command -v qemu-system-aarch64 > /dev/null 2>&1 && [ -d "/c/Program Files/qemu" ]; then
    QEMU_DIR="/c/Program Files/qemu"
fi
FW_DIR="${FW_DIR:-}"
if [ -z "$FW_DIR" ]; then
    if [ -n "$QEMU_DIR" ] && [ -d "$QEMU_DIR/share" ]; then
        FW_DIR="$QEMU_DIR/share"
    else
        FW_DIR=/usr/share/qemu
    fi
fi
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

qemu_for() {
    local q=qemu-system-$1
    [ -n "$QEMU_DIR" ] && q="$QEMU_DIR/$q"
    echo "$q"
}
# a path for QEMU's command line (a Windows QEMU from Git Bash wants C:/...)
qpath() {
    if command -v cygpath > /dev/null 2>&1; then cygpath -m "$1"; else echo "$1"; fi
}

# boot <arch> <esp dir> <console file>: QEMU's exit status (124: timeout)
boot() {
    local arch=$1 esp=$2 con=$3 q code vars
    q=$(qemu_for "$arch")
    if [ "$arch" = aarch64 ]; then
        code="$FW_DIR/edk2-aarch64-code.fd"
        vars="$OUT/vars.aarch64.fd"
        cp "$FW_DIR/edk2-arm-vars.fd" "$vars"
        timeout "$TIMEOUT" "$q" -M virt -cpu cortex-a57 -m 256 -nographic -no-reboot -net none \
            -drive "if=pflash,format=raw,unit=0,readonly=on,file=$(qpath "$code")" \
            -drive "if=pflash,format=raw,unit=1,file=$(qpath "$vars")" \
            -drive "format=raw,file=fat:rw:$(qpath "$esp")" < /dev/null > "$con" 2>&1
    else
        code="$FW_DIR/edk2-riscv-code.fd"
        vars="$OUT/vars.riscv64.fd"
        cp "$FW_DIR/edk2-riscv-vars.fd" "$vars"
        timeout "$TIMEOUT" "$q" -M virt -m 256 -nographic -no-reboot -net none \
            -drive "if=pflash,format=raw,unit=0,readonly=on,file=$(qpath "$code")" \
            -drive "if=pflash,format=raw,unit=1,file=$(qpath "$vars")" \
            -drive "format=raw,file=fat:rw:$(qpath "$esp")" < /dev/null > "$con" 2>&1
    fi
}

boot_name() {
    if [ "$1" = aarch64 ]; then echo BOOTAA64.EFI; else echo BOOTRISCV64.EFI; fi
}

expected_of() {
    awk '
      { sub(/\r$/, "") }
      /^\/\/ Expected output:/ { on = 1; next }
      on && /^\/\// { sub(/^\/\/ ?/, ""); print; next }
      on { exit }
    ' "$1"
}

# in_order <console> <expected file>: every expected line, in order, as a
# whole line of the console (escape sequences and CRs dropped)
in_order() {
    "$PY" - "$1" "$2" <<'PYEOF'
import re, sys
con = open(sys.argv[1], 'rb').read().decode('utf-8', 'replace')
con = re.sub(r'\x1b\[[0-9;?=]*[A-Za-z]', '', con).replace('\r', '')
lines = con.split('\n')
want = [l.rstrip('\n') for l in open(sys.argv[2]).read().split('\n') if l != '']
i = 0
missing = []
for w in want:
    j = i
    while j < len(lines) and lines[j].strip() != w:
        j += 1
    if j == len(lines):
        missing.append(w)
    else:
        i = j + 1
for m in missing:
    print('  missing (in order): ' + m)
sys.exit(1 if missing else 0)
PYEOF
}

for arch in $ARCHS; do
    q=$(qemu_for "$arch")
    if ! command -v "$q" > /dev/null 2>&1 && [ ! -x "$q" ] && [ ! -x "$q.exe" ]; then
        bad "$arch: no $q (QEMU_DIR)"
        continue
    fi
    if [ "$arch" = aarch64 ]; then fw="$FW_DIR/edk2-aarch64-code.fd"; else fw="$FW_DIR/edk2-riscv-code.fd"; fi
    if [ ! -f "$fw" ]; then
        bad "$arch: no firmware $fw (FW_DIR)"
        continue
    fi
    bootf=$(boot_name "$arch")

    # --- 0. the harness -----------------------------------------------------
    "$PY" tests/uefi/efi_harness.py "$OUT" "$arch"
    esp="$OUT/esp-harness-$arch"
    rm -rf "$esp"
    mkdir -p "$esp/EFI/BOOT"
    cp "$OUT/harness.$arch.efi" "$esp/EFI/BOOT/$bootf"
    boot "$arch" "$esp" "$OUT/harness.$arch.out"
    st=$?
    printf 'harness OK\n' > "$OUT/harness.want"
    if [ "$st" != 124 ] && in_order "$OUT/harness.$arch.out" "$OUT/harness.want" > /dev/null; then
        ok "$arch harness: EDK2 booted a hand-written PE32+ and ResetSystem stopped QEMU"
    else
        bad "$arch harness: QEMU status $st ($OUT/harness.$arch.out): the QEMU/EDK2 setup, not fid"
        continue
    fi

    # --- 1./2. build and check --------------------------------------------
    built=1
    for t in hello return; do
        img="$OUT/$t.$arch.efi"
        rm -f "$img" "$img.exe"
        if "$FID" emit "tests/uefi/uefi_arm_rv_$t.fd" --target "$arch-uefi" -o "$img" > "$img.log" 2>&1 \
           && grep -q 'Emitted UEFI application' "$img.log" && [ -f "$img" ]; then
            ok "$arch emit $t: $(grep -m1 'Emitted UEFI' "$img.log")"
        else
            bad "$arch emit $t: $(grep -v '^\[' "$img.log" | tail -n 3 | tr '\n' ' ')"
            built=0
            continue
        fi
        if "$PY" tests/uefi/check_efi_nat.py "$img" "$arch" > "$img.chk" 2>&1; then
            ok "$arch check $t: $(tail -n 1 "$img.chk")"
        else
            bad "$arch check $t:"; sed 's/^/    /' "$img.chk"
        fi
    done
    [ -f "$OUT/hello.$arch.efi" ] && "$PY" tests/uefi/check_efi_nat.py "$OUT/hello.$arch.efi" "$arch" --dump | sed 's/^/    /'
    [ "$built" = 1 ] || continue

    # --- 3. hello as the boot file ------------------------------------------
    esp="$OUT/esp-hello-$arch"
    rm -rf "$esp"
    mkdir -p "$esp/EFI/BOOT"
    cp "$OUT/hello.$arch.efi" "$esp/EFI/BOOT/$bootf"
    expected_of tests/uefi/uefi_arm_rv_hello.fd > "$OUT/hello.want"
    boot "$arch" "$esp" "$OUT/hello.$arch.out"
    st=$?
    if in_order "$OUT/hello.$arch.out" "$OUT/hello.want" > "$OUT/hello.$arch.diff" && [ "$st" != 124 ]; then
        ok "$arch boot hello: $(wc -l < "$OUT/hello.want") lines in order, QEMU powered off by the program (status $st)"
    else
        bad "$arch boot hello: QEMU status $st (124: timeout) ($OUT/hello.$arch.out)"
        cat "$OUT/hello.$arch.diff"
        sed -e 's/\x1b\[[0-9;?=]*[A-Za-z]//g' -e 's/\r//g' "$OUT/hello.$arch.out" | tail -n 12 | sed 's/^/    | /'
    fi

    # --- 4. the return path, from the UEFI shell ----------------------------
    esp="$OUT/esp-return-$arch"
    rm -rf "$esp"
    mkdir -p "$esp"
    cp "$OUT/return.$arch.efi" "$esp/ret.efi"
    printf 'fs0:\r\nret.efi\r\necho status %%lasterror%%\r\nreset -s\r\n' > "$esp/startup.nsh"
    expected_of tests/uefi/uefi_arm_rv_return.fd > "$OUT/return.want"
    boot "$arch" "$esp" "$OUT/return.$arch.out"
    st=$?
    if in_order "$OUT/return.$arch.out" "$OUT/return.want" > "$OUT/return.$arch.diff" && [ "$st" != 124 ]; then
        ok "$arch return path: back in the shell with main's result as EFI_STATUS (status $st)"
    else
        bad "$arch return path: QEMU status $st ($OUT/return.$arch.out)"
        cat "$OUT/return.$arch.diff"
        sed -e 's/\x1b\[[0-9;?=]*[A-Za-z]//g' -e 's/\r//g' "$OUT/return.$arch.out" | tail -n 12 | sed 's/^/    | /'
    fi
done

if [ "$fails" -gt 0 ]; then
    echo "run_arm_rv: $fails failure(s) (outputs in $OUT)"
    exit "$fails"
fi
echo "run_arm_rv: no failure (outputs in $OUT)"

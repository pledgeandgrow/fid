#!/usr/bin/env bash
# XT78 (docs/roadmap/target-roadmap.md): the Mach-O of an iOS device build,
# `fid emit --target aarch64-ios` (compiler/nat_enc.fd nat_macho_img with
# the platform nat_macho_set_platform chose, XT77). Structure only: no
# iPhone or simulator here, nothing runs it. Three readers, each on its own:
#   1. scripts/macho-check.py --platform=2 (headers, segments, LC_MAIN,
#      dyld's rebase/bind opcodes replayed, the code signature's page hashes)
#   2. tools/macho_check.fd --platform=2, the Fides port of 1 (MACHO_CHECK=
#      a built macho_check.exe; else `$FID run tools/macho_check.fd`, slow)
#   3. tests/nattools/xt78_macho_dump.py: every load command printed, the
#      platform (2 PLATFORM_IOS) and minos (15.0, or what the target names:
#      aarch64-ios17.2 -> 17.2), LC_LOAD_DYLINKER /usr/lib/dyld, libSystem as
#      dylib ordinal 1 with every bind naming it, LC_MAIN in __text
#   4. llvm-objdump --macho --private-headers / --bind, when found
#      (LLVM_BIN): "platform ios", libSystem's binds
#
# Usage: FID=release/fid.exe bash tests/nattools/xt78_ios_macho_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
PY=${PY:-python3}
command -v "$PY" > /dev/null 2>&1 || PY=python
SRC=${SRC:-tests/bootstrap/hello.fd}
LLVM_BIN=${LLVM_BIN:-}
if [ -z "$LLVM_BIN" ]; then
    if command -v llvm-objdump > /dev/null 2>&1; then
        LLVM_BIN=$(dirname "$(command -v llvm-objdump)")
    else
        for d in /c/Users/"${USER:-$USERNAME}"/AppData/Local/Programs/llvm*/bin; do
            [ -x "$d/llvm-objdump.exe" ] && LLVM_BIN=$d
        done
    fi
fi
T=${OUT:-$(mktemp -d "${TMPDIR:-/tmp}/xt78.XXXXXX")}
mkdir -p "$T"
fail=0
bad() { echo "FAIL: $*"; fail=1; }

# target | minos expected
for c in "aarch64-ios|0xf0000" "aarch64-ios17.2|0x110200"; do
    tgt=${c%%|*}
    minos=${c##*|}
    img="$T/$tgt"
    if ! "$FID" emit "$SRC" --target "$tgt" -o "$img" < /dev/null > "$img.log" 2>&1 || [ ! -f "$img" ]; then
        tail -5 "$img.log"
        bad "emit --target $tgt"
        continue
    fi
    if "$PY" scripts/macho-check.py "$img" --quiet --platform=2 > "$img.chk1" 2>&1; then
        echo "ok   $tgt: scripts/macho-check.py --platform=2"
    else
        cat "$img.chk1"; bad "$tgt: scripts/macho-check.py"
    fi
    if [ -n "${MACHO_CHECK:-}" ]; then
        "$MACHO_CHECK" "$img" --quiet --platform=2 > "$img.chk2" 2>&1
    else
        "$FID" run tools/macho_check.fd "$img" --quiet --platform=2 > "$img.chk2" 2>&1
    fi
    if [ $? = 0 ] && ! grep -q FAIL "$img.chk2"; then
        echo "ok   $tgt: tools/macho_check.fd --platform=2"
    else
        grep -v '^\[' "$img.chk2" | tail -5; bad "$tgt: tools/macho_check.fd"
    fi
    if "$PY" tests/nattools/xt78_macho_dump.py "$img" --platform=2 --minos="$minos" > "$img.dump" 2>&1; then
        echo "ok   $tgt: $(tail -n 1 "$img.dump")"
    else
        cat "$img.dump"; bad "$tgt: xt78_macho_dump.py"
    fi
    [ "$tgt" = aarch64-ios ] && sed 's/^/    /' "$img.dump"
    if [ -n "$LLVM_BIN" ]; then
        hdr=$("$LLVM_BIN/llvm-objdump" --macho --private-headers "$img" < /dev/null 2>&1)
        echo "$hdr" | grep -q "platform ios$" || bad "$tgt: llvm-objdump: no 'platform ios'"
        echo "$hdr" | grep -q "name /usr/lib/libSystem.B.dylib" || bad "$tgt: llvm-objdump: no LC_LOAD_DYLIB libSystem"
        echo "$hdr" | grep -q "cmd LC_MAIN" || bad "$tgt: llvm-objdump: no LC_MAIN"
        binds=$("$LLVM_BIN/llvm-objdump" --macho --bind "$img" < /dev/null 2>&1)
        nb=$(echo "$binds" | grep -c "libSystem")
        [ "$nb" -gt 0 ] || bad "$tgt: llvm-objdump --bind: nothing from libSystem"
        echo "ok   $tgt: llvm-objdump reads platform ios, LC_MAIN, LC_LOAD_DYLIB libSystem, $nb binds from libSystem"
        if [ "$tgt" = aarch64-ios ]; then
            echo "$hdr" | grep -B1 -A4 "LC_BUILD_VERSION" | sed 's/^/    /'
            echo "$binds" | head -6 | sed 's/^/    /'
        fi
    else
        echo "skip llvm-objdump (LLVM_BIN)"
    fi
done
[ "$fail" = 0 ] && echo "xt78_ios_macho_check: ok ($T)" || echo "xt78_ios_macho_check: failures ($T)"
exit $fail

#!/usr/bin/env bash
# XT9 (docs/roadmap/target-roadmap.md): C functions of macOS system
# libraries and frameworks bound by name through dyld, with no .tbd file,
# no SDK and no linker (compiler/nat_obj.fd nat_macho_dylib_path,
# nat_macho_import, nat_macho_img). tests/nattools/xt9_frameworks.fd calls
# getpid (libSystem), CFAbsoluteTimeGetCurrent (CoreFoundation) and
# SecRandomCopyBytes (Security).
#   1. On any host: `fid emit --target aarch64-macos|x86_64-macos` writes a
#      Mach-O whose load commands name the three libraries
#      (LC_LOAD_DYLIB) and whose bind opcodes bind each function to a
#      pointer of __DATA under its library's ordinal
#      (tests/nattools/macho_imports_check.py); the ad-hoc signature still
#      covers the file (tools/macho-sign-check.py).
#   2. On macOS only: the program runs and prints its three "ok" lines.
# Usage: FID=release/fid.exe bash tests/nattools/xt9_frameworks_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
PY=${PY:-python3}
command -v "$PY" >/dev/null 2>&1 || PY=python
T=build/xt9-check.$$
mkdir -p "$T"
fail=0
bad() { echo "FAIL: $*"; fail=1; }
CF=/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation
SEC=/System/Library/Frameworks/Security.framework/Security

for target in aarch64-macos x86_64-macos; do
    out="$T/xt9-$target"
    if ! "$FID" emit tests/nattools/xt9_frameworks.fd --target "$target" -o "$out" >"$T/$target.log" 2>&1; then
        tail -5 "$T/$target.log"
        bad "emit --target $target"
        continue
    fi
    if "$PY" tests/nattools/macho_imports_check.py "$out" getpid CFAbsoluteTimeGetCurrent SecRandomCopyBytes /usr/lib/libSystem.B.dylib "$CF" "$SEC" >"$T/$target.imp" 2>&1; then
        grep -E "dylibs|_getpid|_CFAbsoluteTimeGetCurrent|_SecRandomCopyBytes" "$T/$target.imp" | sed "s|^|  [$target] |"
        # each function under its own library's ordinal
        grep -q "^  2 $CF _CFAbsoluteTimeGetCurrent " "$T/$target.imp" || bad "$target: CFAbsoluteTimeGetCurrent is not bound from CoreFoundation"
        grep -q "^  3 $SEC _SecRandomCopyBytes " "$T/$target.imp" || bad "$target: SecRandomCopyBytes is not bound from Security"
        grep -q "^  1 /usr/lib/libSystem.B.dylib _getpid " "$T/$target.imp" || bad "$target: getpid is not bound from libSystem"
    else
        tail -5 "$T/$target.imp"
        bad "macho_imports_check $target"
    fi
    "$PY" tools/macho-sign-check.py "$out" >"$T/$target.sig" 2>&1 || { tail -3 "$T/$target.sig"; bad "macho-sign-check $target"; }
done

if [ "$(uname -s)" = "Darwin" ]; then
    native=aarch64-macos
    [ "$(uname -m)" = "x86_64" ] && native=x86_64-macos
    chmod +x "$T/xt9-$native"
    got=$("$T/xt9-$native" 2>&1)
    if [ "$got" = "pid ok
time ok
random ok" ]; then
        echo "  [run $native] pid ok, time ok, random ok"
    else
        echo "$got"
        bad "run on macOS ($native)"
    fi
else
    echo "SKIP: not macOS: the program was not run (the image's load commands and binds were checked)"
fi

if [ "$fail" -eq 0 ]; then
    rm -rf "$T"
    echo "PASS"
    exit 0
fi
echo "FAILED (files left in $T)"
exit 1

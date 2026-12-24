#!/usr/bin/env bash
# XT3: directory-relative files on Darwin (stdlib/linux_runtime/darwin.fd).
# Any host: emit tests/nattools/xt3_darwin_at.fd for both macOS targets with
# the machine-layer verifier and check each ad-hoc signature independently.
# macOS: run the native image in an isolated output directory; the program
# creates, stats, renames and removes files relative to an opened directory.
#   FID=release/fid.exe bash tests/nattools/xt3_darwin_at_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) DEF=release/fid.exe ;; *) DEF=release/fid ;; esac
FID="${FID:-$DEF}"
PY="${PY:-python3}"
command -v "$PY" >/dev/null 2>&1 || PY=python
OUT="${OUT:-build/xt3-darwin-at}"
SRC=tests/nattools/xt3_darwin_at.fd
mkdir -p "$OUT"
fail=0
bad() { echo "FAIL: $*"; fail=1; }

if ! "$FID" check "$SRC" >"$OUT/check.log" 2>&1; then
    tail -8 "$OUT/check.log"
    bad "fid check $SRC"
fi

for target in aarch64-macos x86_64-macos; do
    image="$OUT/xt3-$target"
    if ! FID_VERIFY=1 "$FID" emit "$SRC" --target "$target" -o "$image" >"$OUT/$target.log" 2>&1; then
        tail -8 "$OUT/$target.log"
        bad "emit --target $target"
        continue
    fi
    if "$PY" tools/macho-sign-check.py "$image" >"$OUT/$target.sig" 2>&1; then
        echo "ok   $target: emit, machine verifier and signature"
    else
        tail -5 "$OUT/$target.sig"
        bad "macho-sign-check $target"
    fi
done

if [ "$(uname -s)" = "Darwin" ]; then
    native=aarch64-macos
    [ "$(uname -m)" = "x86_64" ] && native=x86_64-macos
    image="$OUT/xt3-$native"
    if [ -f "$image" ]; then
        chmod +x "$image"
        got=$(cd "$OUT" && "./xt3-$native" 2>&1 | tr -d '\r')
        want='open directory ok
create relative directory ok
create relative file ok
stat relative file ok
reject unsupported stat flags ok
rename relative file ok
remove relative file ok
directories removed ok'
        if [ "$got" = "$want" ]; then
            echo "ok   $native: directory-relative *at runtime probe"
        else
            echo "$got"
            bad "run $native: output differs"
        fi
    fi
else
    echo "SKIP: not macOS: directory-relative runtime execution was not tested"
fi

if [ "$fail" -eq 0 ]; then
    echo "PASS: XT3 Darwin *at checks (runtime run only on macOS)"
    exit 0
fi
echo "FAILED: files left in $OUT"
exit 1

#!/usr/bin/env bash
# XT5 (docs/roadmap/target-roadmap.md): the runtime's thread pointer on
# native macOS (stdlib/linux_runtime/darwin.fd: the thread block in a
# pthread key, nat_tls_get_mac / nat_tls_set_mac, made in pe_mac_start;
# pe_mac_clone / pe_mac_thread_main give each new thread its block, on a
# detached pthread with an 8 MB stack). Run after the compiler is built:
#   bash tests/nattools/xt5_darwin_tls_check.sh [fid]   (default release/fid.exe)
# On every host both macOS targets are emitted with the machine verifier and
# their ad-hoc signatures are checked independently. On a macOS host the
# host's architecture is then run RUNS times (default 5: a thread pointer
# shared by mistake shows as a wrong line only sometimes), and each run must
# exit 0 and print the file's "Expected output" block exactly.
# Exit 1 on a failure.
set -u
FID="${1:-release/fid.exe}"
RUNS="${RUNS:-5}"
if [ "$(uname -s)" != Darwin ]; then
    OUT="${OUT:-build/xt5-darwin-tls}"
    PY=python3
    command -v python3 >/dev/null 2>&1 || PY=python
    mkdir -p "$OUT"
    if ! "$FID" check tests/nattools/xt5_darwin_tls.fd >"$OUT/check.log" 2>&1; then
        tail -8 "$OUT/check.log"
        echo "FAIL XT5: fid check"
        exit 1
    fi
    for TGT in aarch64-macos x86_64-macos; do
        IMG="$OUT/xt5_darwin_tls-$TGT"
        if ! FID_VERIFY=1 "$FID" emit tests/nattools/xt5_darwin_tls.fd --target "$TGT" -o "$IMG" >"$IMG.log" 2>&1; then
            tail -8 "$IMG.log"
            echo "FAIL XT5 $TGT: emit"
            exit 1
        fi
        if ! "$PY" tools/macho-sign-check.py "$IMG" >"$IMG.sig" 2>&1; then
            tail -5 "$IMG.sig"
            echo "FAIL XT5 $TGT: signature"
            exit 1
        fi
        echo "ok   XT5 $TGT: emit, machine verifier and signature"
    done
    echo "skip XT5 runtime: not a macOS host"
    exit 0
fi
case "$(uname -m)" in
    arm64) TGT=aarch64-macos ;;
    x86_64) TGT=x86_64-macos ;;
    *) echo "skip XT5: unknown macOS architecture $(uname -m)"; exit 0 ;;
esac
SRC=tests/nattools/xt5_darwin_tls.fd
OUT="${TMPDIR:-/tmp}/fid-xt5"
mkdir -p "$OUT"
IMG="$OUT/xt5_darwin_tls-$TGT"

# The expected output: the comment lines after "// Expected output:" up to
# the first line that is not a comment, without the "// " prefix.
sed -n '/^\/\/ Expected output:/,/^[^\/]/p' "$SRC" \
    | sed '1d' | grep '^//' | sed 's|^// \{0,1\}||' >"$OUT/expected.txt"
if [ ! -s "$OUT/expected.txt" ]; then
    echo "FAIL XT5: no Expected output block in $SRC"
    exit 1
fi

if ! "$FID" emit "$SRC" --target "$TGT" -o "$IMG" >"$IMG.log" 2>&1; then
    echo "FAIL XT5 $TGT: emit failed ($(tail -1 "$IMG.log"))"
    exit 1
fi
chmod +x "$IMG"

fails=0
i=1
while [ "$i" -le "$RUNS" ]; do
    "$IMG" >"$IMG.out" 2>"$IMG.err"
    code=$?
    if [ "$code" -ne 0 ]; then
        echo "FAIL XT5 $TGT run $i: exit status $code, want 0"
        sed 's/^/    /' "$IMG.err"
        fails=$((fails + 1))
    elif ! diff -u "$OUT/expected.txt" "$IMG.out" >"$IMG.diff" 2>&1; then
        echo "FAIL XT5 $TGT run $i: output differs"
        sed 's/^/    /' "$IMG.diff"
        fails=$((fails + 1))
    else
        echo "ok   XT5 $TGT run $i"
    fi
    i=$((i + 1))
done

if [ "$fails" -ne 0 ]; then
    echo "$fails failure(s)"
    exit 1
fi
echo "all XT5 checks passed"

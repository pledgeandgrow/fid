#!/usr/bin/env bash
# XT5 (docs/roadmap/target-roadmap.md): the runtime's thread pointer on
# native macOS (stdlib/linux_runtime/darwin.fd: the thread block in a
# pthread key, nat_tls_get_mac / nat_tls_set_mac, made in pe_mac_start;
# pe_mac_clone / pe_mac_thread_main give each new thread its block, on a
# detached pthread with an 8 MB stack). Run after the compiler is built:
#   bash tests/nattools/xt5_darwin_tls_check.sh [fid]   (default release/fid.exe)
# On a macOS host only (uname -s = Darwin; elsewhere it skips with exit 0),
# for the host's architecture (aarch64-macos or x86_64-macos): `fid emit`
# builds tests/nattools/xt5_darwin_tls.fd (threads each with their own
# `@thread_local` values, sync_tls key value, heap and `spawn scope`),
# runs it RUNS times (default 5: a thread pointer shared by mistake shows
# as a wrong line only sometimes), and each run must exit 0 and print the
# file's "Expected output" block exactly.
# Exit 1 on a failure.
set -u
FID="${1:-release/fid.exe}"
RUNS="${RUNS:-5}"
if [ "$(uname -s)" != Darwin ]; then
    echo "skip XT5: not a macOS host"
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

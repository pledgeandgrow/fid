#!/usr/bin/env bash
# tests/ml/sampling_schema_1000.sh — 1,000 JSON-schema guided generations of
# stdlib/sampling.fd (aiml-roadmap AI39): tests/ml/test_sampling_schema.fd
# with FID_ML_SCHEMA_N=1000, built with `fid emit` (default) or `ccompile`
# (check.sh runs it with 5, as `fid run` is slow). Every generation must
# be a document json.fd parses and the schema's rules accept.
#
#   bash tests/ml/sampling_schema_1000.sh
#   BACKEND=ccompile N=5000 bash tests/ml/sampling_schema_1000.sh
#
# Environment: FID (default release/fid.exe, else fid on PATH), OUT (work
# folder, default ${TMPDIR:-/tmp}/fid-sampling-schema; never in the tree),
# CC for ccompile, N (default 1000). Exit 0 when the PASS line is printed.

set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2

case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) WIN=1; EXE=".exe" ;;
    *) WIN=0; EXE="" ;;
esac

if [ -z "${FID:-}" ]; then
    if [ -x "release/fid.exe" ]; then FID="$ROOT/release/fid.exe"
    elif [ -x "release/fid" ]; then FID="$ROOT/release/fid"
    else FID="$(command -v fid 2>/dev/null || true)"
    fi
fi
if [ -z "$FID" ] || [ ! -x "$FID" ]; then
    echo "sampling_schema_1000.sh: no fid (set FID=<compiler>)" >&2
    exit 2
fi
OUT="${OUT:-${TMPDIR:-/tmp}/fid-sampling-schema}"
mkdir -p "$OUT" || exit 2
if [ "$WIN" = 1 ] && command -v cygpath >/dev/null 2>&1; then
    export FID_HOME="$(cygpath -w "$ROOT")"
else
    export FID_HOME="$ROOT"
fi
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then
    export CC="zig cc"
fi

BACKEND="${BACKEND:-emit}"
BIN="$OUT/sampling_schema$EXE"
if ! "$FID" "$BACKEND" tests/ml/test_sampling_schema.fd -o "$BIN" > "$OUT/build.log" 2>&1; then
    echo "sampling_schema_1000.sh: the build failed ($OUT/build.log):" >&2
    tail -20 "$OUT/build.log" >&2
    exit 2
fi
FID_ML_SCHEMA_N="${N:-1000}" "$BIN" > "$OUT/run.log" 2>&1
code=$?
tail -n 2 "$OUT/run.log"
last="$(tail -n 1 "$OUT/run.log" | tr -d '\r')"
case "$last" in
    "PASS sampling_schema "*) [ "$code" = 0 ] && exit 0 ;;
esac
exit 1

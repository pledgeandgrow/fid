#!/usr/bin/env bash
# tests/ml/half_print_all.sh — f16_to_str and bf16_to_str of stdlib/half.fd
# on all 65,536 patterns of each type against NumPy's and ml_dtypes' str()
# (aiml-roadmap AI7). Not part of check.sh: under `fid run` it takes hours;
# built with `fid emit` (default) or `ccompile` it takes seconds.
#
#   bash tests/ml/half_print_all.sh            # emit
#   BACKEND=ccompile bash tests/ml/half_print_all.sh
#
# Environment: FID (default release/fid.exe, else fid on PATH), OUT (work
# folder, default ${TMPDIR:-/tmp}/fid-half-print; never in the tree), CC
# for ccompile. Exit 0 when the PASS line is printed.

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
    echo "half_print_all.sh: no fid (set FID=<compiler>)" >&2
    exit 2
fi
OUT="${OUT:-${TMPDIR:-/tmp}/fid-half-print}"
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
BIN="$OUT/half_print_all$EXE"
if ! "$FID" "$BACKEND" tests/ml/half_print_all.fd -o "$BIN" > "$OUT/build.log" 2>&1; then
    echo "half_print_all.sh: the build failed ($OUT/build.log):" >&2
    tail -20 "$OUT/build.log" >&2
    exit 2
fi
"$BIN" > "$OUT/run.log" 2>&1
code=$?
cat "$OUT/run.log"
last="$(tail -n 1 "$OUT/run.log" | tr -d '\r')"
case "$last" in
    "PASS half_print_all "*) [ "$code" = 0 ] && exit 0 ;;
esac
exit 1

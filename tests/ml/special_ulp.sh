#!/usr/bin/env bash
# tests/ml/special_ulp.sh — the error of stdlib/special.fd in ulps
# (aiml-roadmap AI11). Not part of check.sh: it takes about 20 minutes.
#
#   bash tests/ml/special_ulp.sh [--n N] [--only tanh,erf] [--types f64,f32] [--jobs J]
#
# Builds tests/ml/special_ulp_run.fd with `fid emit`, then
# tests/ml/special_ulp.py draws 100,000 arguments per function and type
# (fixed seeds), runs them through the program and compares every result
# with mpmath at 80 digits. It prints the largest error per function and
# type in ulps, with the argument, and the monotonicity check over the
# sorted arguments; exit 0 when every function is within 1 ulp (2 for
# erfinv, asinh and atanh) and monotonic.
#
# Environment: FID (default release/fid.exe, else fid on PATH), OUT (work
# folder, default ${TMPDIR:-/tmp}/fid-special-ulp; never in the tree),
# PYTHON (default python3, else python). Needs mpmath.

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
    echo "special_ulp.sh: no fid (set FID=<compiler>)" >&2
    exit 2
fi
if [ -z "${PYTHON:-}" ]; then
    if command -v python3 >/dev/null 2>&1 && python3 -c "import mpmath" 2>/dev/null; then PYTHON=python3
    else PYTHON=python
    fi
fi
OUT="${OUT:-${TMPDIR:-/tmp}/fid-special-ulp}"
mkdir -p "$OUT" || exit 2
if [ "$WIN" = 1 ] && command -v cygpath >/dev/null 2>&1; then
    export FID_HOME="$(cygpath -w "$ROOT")"
else
    export FID_HOME="$ROOT"
fi

BIN="$OUT/special_ulp_run$EXE"
if ! "$FID" emit tests/ml/special_ulp_run.fd -o "$BIN" > "$OUT/build.log" 2>&1; then
    echo "special_ulp.sh: the build failed ($OUT/build.log):" >&2
    tail -20 "$OUT/build.log" >&2
    exit 2
fi
echo "special_ulp.sh: $("$FID" version 2>/dev/null | head -1), emit"
exec "$PYTHON" tests/ml/special_ulp.py --exe "$BIN" --work "$OUT" "$@"

#!/bin/bash
# CN100: one OK/OPEN line per consistency indicator; missing evidence is OPEN.
# The Python driver always writes build/cons-check/results.json and report.md.
set -u
cd "$(dirname "$0")/.." || exit 2
PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
export BASH_EXE="${BASH_EXE:-$(command -v bash)}"
exec "$PY" scripts/cons_check.py "$@"

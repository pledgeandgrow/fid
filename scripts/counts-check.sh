#!/bin/bash
# CN85: docs/reference/counts.md is generated from the tree, not typed by hand.
set -u
cd "$(dirname "$0")/.." || exit 1
PY=""
for py in python3 python; do
  if command -v "$py" > /dev/null 2>&1; then PY="$py"; break; fi
done
[ -n "$PY" ] || { echo "counts-check: python3 not found" >&2; exit 2; }
"$PY" scripts/counts.py --check docs/reference/counts.md || exit 1
# CN85: overview documents must link the generated table rather than
# maintain copies of volatile current counts. Dated historical measurements
# are allowed to remain as evidence.
"$PY" scripts/counts.py --audit

#!/bin/bash
# 2g.49: the interpreter's heap splits a larger free block when it is used up;
# no two live blocks may overlap (compiler/interp.fd Memory_split_free).
#   bash tests/tooling/bg2g49-split-free-check.sh fid.exe
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
W="$(cygpath -m "$(mktemp -d)" 2>/dev/null || mktemp -d)"
trap 'rm -rf "$W"' EXIT
if "$FID" emit tests/tooling/bg2g49_split_free_unit.fd --no-cache -o "$W/u.exe" > "$W/log" 2>&1 && "$W/u.exe"; then
    echo "ok split free blocks"
else
    tail -5 "$W/log"; echo "FAIL split free blocks"; exit 1
fi

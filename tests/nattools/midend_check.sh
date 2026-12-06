#!/usr/bin/env bash
# OM132: expose the directed mid-end corpus to scripts/nattools-gates.sh and
# therefore the nightly verification job. The first positional argument is the
# compiler supplied by that runner; scripts/midend-check.sh takes it via FID.
set -u
cd "$(dirname "$0")/../.." || exit 1
if [ "$#" -gt 0 ]; then
    FID=$1
fi
export FID=${FID:-release/fid.exe}
exec bash scripts/midend-check.sh

#!/usr/bin/env bash
# XT79: real current-source iOS runtime semantics and the emitted import table.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
UNIT_EXE=${XT79_UNIT_EXE:-}
if [ -n "$UNIT_EXE" ]; then
    RUNNER=("$UNIT_EXE")
else
    RUNNER=("$FID" run tests/nattools/xt79_ios_runtime_unit.fd)
fi
mkdir -p build/xt79
HOME=/sandbox/home TMPDIR=/sandbox/tmp/ XT79_SEMANTIC=1 "${RUNNER[@]}" || exit 1
echo "xt79 focused check passed (no iOS simulator/device execution)"

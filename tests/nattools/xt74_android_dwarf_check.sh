#!/usr/bin/env bash
# XT74: current-source Android dynamic writer + independent DWARF reader.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
mkdir -p build/xt74
"$FID" run tests/nattools/xt74_android_dwarf_unit.fd || exit 1
python3 tests/nattools/xt74_android_dwarf_check.py || exit 1
echo "xt74 focused check passed (no adb/lldb/device execution)"

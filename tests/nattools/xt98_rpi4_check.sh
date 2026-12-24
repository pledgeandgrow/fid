#!/usr/bin/env bash
# XT98: real board encoder/writer and independent ELF inspection only.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
mkdir -p build/xt98
"$FID" run tests/nattools/xt98_rpi4_unit.fd || exit 1
python3 tests/nattools/xt98_rpi4_check.py || exit 1
"$FID" run examples/rpi4_uart_hello.fd || exit 1
echo "xt98 focused check passed (no raspi4b emulator/hardware execution)"

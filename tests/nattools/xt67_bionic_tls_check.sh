#!/usr/bin/env bash
# XT67: actual current-source bionic TLS encoder, independently decoded.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
mkdir -p build/xt67
"$FID" run tests/nattools/xt67_bionic_tls_unit.fd || exit 1
python3 tests/nattools/xt67_bionic_tls_check.py || exit 1
echo "xt67 focused check passed (no Android device/bionic execution)"

#!/usr/bin/env bash
# XT83: real UIKit source with an independent fake Objective-C runtime.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
"$FID" run tests/nattools/xt83_uikit_unit.fd || exit 1
echo "xt83 focused check passed (no UIKit simulator/device execution)"

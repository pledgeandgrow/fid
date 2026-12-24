#!/usr/bin/env bash
# XT33-XT37: focused source units and independent host/binary fixtures.
set -euo pipefail
cd "$(dirname "$0")/../.."
FID="${FID:-release/fid.exe}"
NODE="${NODE:-node}"
mkdir -p build/roadmap-targets/xt33
"$FID" run tests/nattools/xt33_component_unit.fd
python3 tests/nattools/xt33_component_parse.py
"$FID" run tests/nattools/xt35_wasm_unit.fd
python3 tests/nattools/xt35_wasm_fixtures.py
"$NODE" tests/nattools/xt35_wasm_hosts_test.mjs
printf '%s\n' 'NO compiler rebuild, new-driver emit, preview2 execution, browser run, or Fides scheduler integration was performed.'

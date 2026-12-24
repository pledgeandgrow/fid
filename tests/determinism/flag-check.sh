#!/usr/bin/env bash
# AI64: `fid run --deterministic` must select exactly FIDES_DETERMINISTIC=1.
set -u
cd "$(dirname "$0")/../.."
FID="${FID:-release/fid.exe}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-ai64-flag}"
mkdir -p "$OUT"
env -u FIDES_DETERMINISTIC "$FID" run tests/determinism/flag_probe.fd > "$OUT/off.txt" || exit 1
env -u FIDES_DETERMINISTIC "$FID" run tests/determinism/flag_probe.fd --deterministic > "$OUT/flag.txt" || exit 1
FIDES_DETERMINISTIC=1 "$FID" run tests/determinism/flag_probe.fd > "$OUT/env.txt" || exit 1
tr -d '\r' < "$OUT/off.txt" > "$OUT/off.clean"
tr -d '\r' < "$OUT/flag.txt" > "$OUT/flag.clean"
tr -d '\r' < "$OUT/env.txt" > "$OUT/env.clean"
grep -qx ordinary "$OUT/off.clean" || { echo "FAIL ordinary probe"; exit 1; }
cmp -s "$OUT/flag.clean" "$OUT/env.clean" || { echo "FAIL --deterministic differs from environment"; exit 1; }
grep -qx deterministic "$OUT/flag.clean" || { echo "FAIL flag did not enable deterministic mode"; exit 1; }
echo "PASS deterministic CLI flag"

#!/usr/bin/env bash
# PE88's pruned build can retry iropt_native in the same compiler process.
# Exercise both normal allocation and the crash tracer: tracing changes timing
# and allocation patterns, so a traced pass alone cannot validate the fix.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/pe88-irocache-retry}"
mkdir -p "$OUT"
awk '/^\/\/ Expected output:/{on=1; next} on && /^\/\/ /{sub(/^\/\/ /, ""); print; next} on{exit}' \
  tests/bootstrap/test_std_pv_model.fd > "$OUT/expected.txt"

run_retry() {
  local mode="$1"
  local dir="$OUT/$mode"
  local exe="$dir/pv-model.exe"
  mkdir -p "$dir"
  rm -f "$exe" "$exe.fides-stamp" "$exe.fides-fncache.pe" "$exe.fides-irocache"

  local -a trace=()
  if [[ "$mode" == traced ]]; then trace=(env FID_CRASH_TRACE=1); fi
  if ! "${trace[@]}" "$FID" emit tests/bootstrap/test_std_pv_model.fd \
      --target x86_64-windows-pe -o "$exe" > "$dir/emit.log" 2>&1; then
    echo "FAIL: PE88 unpruned retry ($mode) with the IR memo (last 40 log lines):"
    tail -40 "$dir/emit.log"
    return 1
  fi
  if ! grep -q 'building again with every function' "$dir/emit.log"; then
    echo "FAIL: the $mode test did not exercise PE88's unpruned retry"
    return 1
  fi
  if ! "$exe" 2>&1 | tr -d '\r' > "$dir/actual.txt"; then
    echo "FAIL: the $mode retry-built executable did not run"
    return 1
  fi
  if ! cmp -s "$OUT/expected.txt" "$dir/actual.txt"; then
    echo "FAIL: $mode retry-built executable output differs:"
    diff "$OUT/expected.txt" "$dir/actual.txt" | head -20
    return 1
  fi
  echo "OK: PE88 $mode unpruned retry keeps vector allocation memory-safe and preserves program output"
}

run_retry ordinary || exit 1
run_retry traced || exit 1

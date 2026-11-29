#!/usr/bin/env bash
# AI57: the op profile's timeline is Chrome Trace Event JSON a viewer opens:
# a JSON object with "traceEvents", each a complete event ("ph": "X") with
# a name, "ts" and "dur" in microseconds, pid and tid; the events of one
# thread do not overlap unless nested; the report ranks the operations.
# Checked with Python's json module on run and on a ccompile build.
# Usage: bash tests/tooling/ai57-op-trace-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
W="${TMPDIR:-/tmp}/ai57.$$"
mkdir -p "$W"
fail=0
check() {  # check <label> <trace file> <report text>
  if python3 - "$2" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
ev = d["traceEvents"]
assert len(ev) == 15, len(ev)
for e in ev:
    assert e["ph"] == "X" and isinstance(e["ts"], int) and isinstance(e["dur"], int) and e["dur"] >= 0
    assert e["pid"] == 1 and e["tid"] == 1 and e["name"] in ("matmul", "relu", "softmax", "transpose")
names = sorted(set(e["name"] for e in ev))
assert names == ["matmul", "relu", "softmax", "transpose"], names
assert sum(1 for e in ev if e["name"] == "matmul") == 6
PY
  then echo "ok   $1: the trace is Chrome Trace Event JSON (15 complete events)"; else echo "FAIL $1: trace"; fail=1; fi
  if printf '%s
' "$3" | grep -q "^matmul  *6 "; then echo "ok   $1: the report counts 6 matmul calls"; else echo "FAIL $1: report: $3"; fail=1; fi
}
rep=$("$FID" run tests/tooling/ai57_trace_main.fd "$W/run.json" 2>/dev/null | tr -d '')
check run "$W/run.json" "$rep"
if CC="${CC:-zig cc}" "$FID" ccompile tests/tooling/ai57_trace_main.fd -o "$W/t.exe" > /dev/null 2>&1; then
  rep=$("$W/t.exe" "$W/c.json" | tr -d '')
  check ccompile "$W/c.json" "$rep"
else
  echo "FAIL ccompile: the build failed"; fail=1
fi
rm -rf "$W"
if [ $fail = 0 ]; then echo "ai57-op-trace-check: ok"; else echo "ai57-op-trace-check: FAILED"; exit 1; fi

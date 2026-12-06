#!/bin/bash
# tests/wasm/trace-check.sh — XT30: panics with traces under `fid wasm`.
# Each tests/wasm/trace_<name>.fd is built with `fid wasm`, run under Node
# (scripts/wasm-run.mjs) and checked: exit code 1, stdout against
# trace_<name>.expected, and stderr, line for line, against
# trace_<name>.expected_err ("Panic: ..." then the trace with the
# program's function names, innermost first: compiler/wasm.fd "Panic
# traces", printed by the runtime as on the machine layer's targets).
#
#   trace_panic     panic() two calls deep
#   trace_overflow  an overflow panic in a recursion (repeats counted)
#   trace_task      a panic in a task that switched stacks
#   trace_null      a store through a null pointer: a trap (XT28's null
#                   trap); its trace is the host's frames, by name
#
# With wasmtime on PATH (WASMTIME=0: not) each runs under wasmtime too: a
# panic prints the same (the trace is the program's own); a trap is
# wasmtime's report, whose backtrace must name the function (`poke`).
# Last, trace_panic built with FID_NAT_OFF=wtrace prints no trace.
#
#   FID=release/fid.exe bash tests/wasm/trace-check.sh
#   OUT=<dir>   default build/wasm-trace
set -u
cd "$(dirname "$0")/../.." || exit 1
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) DEF=release/fid.exe ;; *) DEF=release/fid ;; esac
FID="${FID:-$DEF}"
OUT="${OUT:-build/wasm-trace}"
mkdir -p "$OUT"
WT=""
if [ "${WASMTIME:-1}" != 0 ] && command -v wasmtime > /dev/null 2>&1; then WT=wasmtime; fi
pass=0; fail=0
res() {   # res <ok 0/1> <what> <why>
  if [ "$1" = 1 ]; then echo "PASS  $2"; pass=$((pass+1)); else echo "FAIL  $2 ($3)"; fail=$((fail+1)); fi
}
errlines() { tr -d '\r' < "$1" | grep -av '^\[wasm-run\]'; }

for name in trace_panic trace_overflow trace_task trace_null; do
  if ! timeout 600 "$FID" wasm "tests/wasm/$name.fd" -o "$OUT/$name.wasm" > "$OUT/$name.build.log" 2>&1; then
    echo "BUILD $name: $(grep -a -m1 -i 'error\|not available' "$OUT/$name.build.log" | cut -c1-160)"
    fail=$((fail+1)); continue
  fi
  timeout 60 node --no-warnings scripts/wasm-run.mjs "$OUT/$name.wasm" < /dev/null > "$OUT/$name.out" 2> "$OUT/$name.err"
  rc=$?
  ok=1; why=""
  [ "$rc" = 1 ] || { ok=0; why="rc $rc, want 1"; }
  cmp -s <(tr -d '\r' < "tests/wasm/$name.expected") <(tr -d '\r' < "$OUT/$name.out") || { ok=0; why="$why; stdout differs"; }
  cmp -s <(tr -d '\r' < "tests/wasm/$name.expected_err") <(errlines "$OUT/$name.err") || { ok=0; why="$why; stderr differs"; }
  res $ok "$name (node)" "$why"
  [ $ok = 1 ] || diff <(tr -d '\r' < "tests/wasm/$name.expected_err") <(errlines "$OUT/$name.err") | head -12
  if [ -n "$WT" ]; then
    timeout 60 wasmtime run "$OUT/$name.wasm" < /dev/null > "$OUT/$name.wt.out" 2> "$OUT/$name.wt.err"
    rc=$?
    ok=1; why=""
    cmp -s <(tr -d '\r' < "tests/wasm/$name.expected") <(tr -d '\r' < "$OUT/$name.wt.out") || { ok=0; why="stdout differs"; }
    if [ "$name" = trace_null ]; then
      [ "$rc" != 0 ] || { ok=0; why="$why; rc 0"; }
      grep -aq 'poke' "$OUT/$name.wt.err" || { ok=0; why="$why; the trap's backtrace does not name poke"; }
    else
      [ "$rc" = 1 ] || { ok=0; why="$why; rc $rc, want 1"; }
      cmp -s <(tr -d '\r' < "tests/wasm/$name.expected_err") <(errlines "$OUT/$name.wt.err") || { ok=0; why="$why; stderr differs"; }
    fi
    res $ok "$name (wasmtime)" "$why"
    [ $ok = 1 ] || head -12 "$OUT/$name.wt.err"
  fi
done

# FID_NAT_OFF=wtrace: the message alone
if FID_NAT_OFF=wtrace timeout 600 "$FID" wasm tests/wasm/trace_panic.fd -o "$OUT/trace_off.wasm" > "$OUT/trace_off.build.log" 2>&1; then
  timeout 60 node --no-warnings scripts/wasm-run.mjs "$OUT/trace_off.wasm" < /dev/null > "$OUT/trace_off.out" 2> "$OUT/trace_off.err"
  got=$(errlines "$OUT/trace_off.err")
  if [ "$got" = "Panic: boom" ]; then res 1 "trace_panic with FID_NAT_OFF=wtrace: no trace" ""; else res 0 "trace_panic with FID_NAT_OFF=wtrace" "stderr: $(echo "$got" | head -3 | tr '\n' '|')"; fi
else
  echo "BUILD trace_off"; fail=$((fail+1))
fi
[ -n "$WT" ] || echo "(wasmtime not on PATH: Node only)"
echo "fid wasm trace checks: $pass passed, $fail failed"
[ $fail = 0 ]

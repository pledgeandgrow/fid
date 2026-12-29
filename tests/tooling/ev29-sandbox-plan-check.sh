#!/usr/bin/env bash
# tests/tooling/ev29-sandbox-plan-check.sh — EV29: `fid audit` says which
# `extern "C"` declarations of a file can run inside a linear-memory sandbox,
# and `--sandbox-plan` writes the document scripts/evolution_sandbox.py turns
# into thunk glue.
#
#   bash tests/tooling/ev29-sandbox-plan-check.sh
#
# Environment: FID (the compiler; default release/fid.exe, release/fid or
# fid on PATH), OUT (default build/ev29-plan).
#
# 1. tests/tooling/ev29-plan/externs_source.fd has six externs; exactly
#    png_decode (an input buffer, a string and a scalar) and png_info
#    (scalars only: usize is an i64 to the parser) are sandboxable, and
#    each other one is refused for a stated reason.
# 2. The plan written for it is the glue generator's document, byte for
#    byte what this check expects.
# 3. The generator accepts that document and emits the thunk
#    fd_externs_source_png_decode; the glue itself is compiled and run by
#    tests/tooling/ev29-sandbox-glue-check.sh.
# 4. A file with no extern, and a --sandbox-plan for a file where nothing is
#    sandboxable, both fail with a message instead of writing a file.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2

if [ -z "${FID:-}" ]; then
    if [ -x "release/fid.exe" ]; then FID="$ROOT/release/fid.exe"
    elif [ -x "release/fid" ]; then FID="$ROOT/release/fid"
    else FID="$(command -v fid 2>/dev/null || true)"
    fi
fi
if [ -z "$FID" ] || [ ! -x "$FID" ]; then
    echo "ev29 sandbox plan: no fid (set FID=<compiler>)" >&2
    exit 2
fi
OUT="${OUT:-build/ev29-plan}"
rm -rf "$OUT"
mkdir -p "$OUT" || exit 2
PY=""
for py in python3 python; do
    if command -v "$py" > /dev/null 2>&1; then PY="$py"; break; fi
done
[ -n "$PY" ] || { echo "ev29 sandbox plan: python3 not found" >&2; exit 2; }
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) export FID_HOME="$(cygpath -w "$ROOT")" ;;
    *) export FID_HOME="$ROOT" ;;
esac

fails=0
fail() {
    echo "FAIL $1"
    fails=$((fails + 1))
}

# 1 and 2: the report and the document
"$FID" audit tests/tooling/ev29-plan/externs_source.fd --sandbox-plan "$OUT/plan.json" > "$OUT/audit.txt" 2> "$OUT/audit.err"
if [ $? -ne 0 ]; then
    fail "fid audit --sandbox-plan exited nonzero"; cat "$OUT/audit.err"
fi
grep -q '^extern "C" declarations: 6, sandboxable in a linear memory: 2$' "$OUT/audit.txt" \
    || fail "summary line"
while read -r line; do
    grep -qF -- "$line" "$OUT/audit.txt" || fail "report line: $line"
done <<'LINES'
  png_decode: sandboxable (input buffers: bytes, label; scalars: mode)
  png_info: sandboxable (scalars: len)
  png_version: not sandboxable, it returns *const u8, not a scalar
  png_write: not sandboxable, parameter bytes is a mutable pointer (an output): only input buffers cross the boundary
  png_each: not sandboxable, parameter cb is a callback
  png_flag: not sandboxable, parameter ok is a bool
LINES
grep -q '^sandbox plan written to ' "$OUT/audit.txt" || fail "no 'sandbox plan written' line"
[ -s "$OUT/plan.json" ] || fail "plan.json was not written"
if [ -s "$OUT/plan.json" ]; then
    "$PY" - "$OUT/plan.json" <<'PYEOF' || fail "plan.json differs from the expected document"
import json, sys
got = open(sys.argv[1], encoding="utf-8").read()
want = ('{"format": "fides-sandbox-externs-v1", "module": "externs_source", "functions": ['
        '{"name": "png_decode", "params": ['
        '{"name": "bytes", "type": "buffer", "direction": "in"}, '
        '{"name": "label", "type": "buffer", "direction": "in"}, '
        '{"name": "mode", "type": "i32"}], "result": "i32"}, '
        '{"name": "png_info", "params": ['
        '{"name": "len", "type": "u64"}], "result": "i32"}]}\n')
if got != want:
    print("got:", got, "want:", want, sep="\n")
    sys.exit(1)
json.loads(got)  # and it is JSON
PYEOF
fi

# 3: the generator takes the document and emits the thunk
if [ -s "$OUT/plan.json" ]; then
    "$PY" scripts/evolution_sandbox.py "$OUT/plan.json" "$OUT/generated.json" 2> "$OUT/generate.err" \
        || { fail "scripts/evolution_sandbox.py refused the plan"; cat "$OUT/generate.err"; }
    if [ -s "$OUT/generated.json" ]; then
        "$PY" - "$OUT/generated.json" <<'PYEOF' || fail "the generated plan has no fd_externs_source_png_decode thunk"
import json, sys
plan = json.load(open(sys.argv[1], encoding="utf-8"))
glue = plan["glue"]
need = ["int fd_externs_source_png_decode(FdSandbox *sandbox, const uint8_t *bytes, size_t bytes_len, const uint8_t *label, size_t label_len, int32_t mode, int32_t *out_result) {",
        "wasm_externs_source_png_decode(sandbox, _fd_offset_0, (uint64_t)bytes_len, _fd_offset_1, (uint64_t)label_len, mode)"]
missing = [n for n in need if n not in glue]
if missing:
    print("missing from the glue:", *missing, sep="\n  ")
    sys.exit(1)
PYEOF
    fi
fi

# 4: nothing to write is an error, not an empty file
cat > "$OUT/none_sandboxable.fd" <<'FDEOF'
// EV29 check: a callback extern cannot be sandboxed.
extern "C" {
    fn each(x: *const u8, n: usize, cb: fn(i32) -> i32) -> i32;
}
fn main() -> i64 {
    return 0;
}
FDEOF
cat > "$OUT/no_extern.fd" <<'FDEOF'
// EV29 check: no extern declaration at all.
fn main() -> i64 {
    return 0;
}
FDEOF
rm -f "$OUT/none.json" "$OUT/none2.json"
"$FID" audit "$OUT/none_sandboxable.fd" --sandbox-plan "$OUT/none.json" > "$OUT/none.txt" 2> "$OUT/none.err"
[ $? -eq 1 ] || fail "a file with nothing sandboxable must exit 1"
[ -e "$OUT/none.json" ] && fail "a file with nothing sandboxable wrote a plan"
grep -q 'no extern is sandboxable, nothing written' "$OUT/none.err" || fail "no message for nothing sandboxable"
"$FID" audit "$OUT/no_extern.fd" --sandbox-plan "$OUT/none2.json" > "$OUT/none2.txt" 2> "$OUT/none2.err"
[ $? -eq 1 ] || fail "a file without externs must exit 1"
[ -e "$OUT/none2.json" ] && fail "a file without externs wrote a plan"
grep -q 'has no extern' "$OUT/none2.err" || fail "no message for a file without externs"

if [ "$fails" -eq 0 ]; then
    echo "ev29 sandbox plan: PASS ($FID)"
    exit 0
fi
echo "ev29 sandbox plan: FAIL ($fails)"
exit 1

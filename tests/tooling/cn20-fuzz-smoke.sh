#!/usr/bin/env bash
# CN20 focused smoke: no C toolchain and no compiler rebuild required.
# This is regression/preflight evidence only; it never closes the 24-hour goal.
set -u
cd "$(dirname "$0")/../.." || exit 1

FID="${FID:-release/fid-dev.exe}"
OUT="${OUT:-build/cn20-fuzz-smoke}"
mkdir -p "$OUT/tools"

fail() {
  echo "cn20-fuzz-smoke: FAIL: $*" >&2
  exit 1
}

[ -f "$FID" ] || fail "compiler not found: $FID"
python3 tests/tooling/cn20-release-driver-check.py || fail "offline driver checks"

# Exercise the former 2g.83 ownership path without a working C compiler. The
# fixture has ordinary functions and an impl-method list, both rewritten by
# fuzz_cov_program. C generation must finish before the expected CC failure;
# a compiler ownership panic therefore cannot be mistaken for a missing CC.
CC=__cn20_missing_cc__ FIDES_NO_CACHE=1 "$FID" ccompile \
  tests/tooling/cn20_fuzz_cov.fd --fuzz-cov -o "$OUT/coverage.exe" \
  > "$OUT/coverage.log" 2>&1
coverage_rc=$?
[ "$coverage_rc" -ne 0 ] || fail "the deliberately unavailable CC unexpectedly succeeded"
grep -q '\[build\] fuzz coverage:' "$OUT/coverage.log" || {
  tail -80 "$OUT/coverage.log" >&2
  fail "coverage instrumentation did not run"
}
grep -q '\[ccompile\] C codegen done\.' "$OUT/coverage.log" || {
  tail -80 "$OUT/coverage.log" >&2
  fail "C generation did not complete before the CC failure"
}
grep -q '__cn20_missing_cc__' "$OUT/coverage.log" || {
  tail -80 "$OUT/coverage.log" >&2
  fail "failure did not name the deliberately unavailable CC"
}
[ -f "$OUT/coverage.c" ] || fail "ccompile left no generated C"
grep -q 'p__fz_hit_user' "$OUT/coverage.c" || fail "generated C has no coverage hits"
echo "cn20-fuzz-smoke: coverage C generated before expected CC failure"

# Reduction must preserve the requested panic, not merely exit nonzero.
"$FID" reduce tests/tooling/cn20_reduce_input.fd -o "$OUT/reduced.fd" \
  --fails run --match CN20_REDUCE_KEEP --timeout 20 \
  > "$OUT/reduce.log" 2>&1 || {
    tail -80 "$OUT/reduce.log" >&2
    fail "fid reduce failed"
  }
"$FID" run "$OUT/reduced.fd" > "$OUT/replay.log" 2>&1
replay_rc=$?
[ "$replay_rc" -ne 0 ] || fail "reduced program unexpectedly passed"
grep -q 'CN20_REDUCE_KEEP' "$OUT/replay.log" || fail "reduced program lost its panic"
echo "cn20-fuzz-smoke: reduced panic replayed (exit $replay_rc)"

# Three deterministic seeds exercise fid ir-fuzz and native execution where
# the host supports it; fuzz_ir.sh retains failing IR under this owned OUT.
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) ir_target=x86_64-windows ;;
  Linux)
    case "$(uname -m)" in
      x86_64) ir_target=x86_64-linux ;;
      aarch64) ir_target=aarch64-linux ;;
      riscv64) ir_target=riscv64-linux ;;
      *) fail "unsupported Linux architecture: $(uname -m)" ;;
    esac ;;
  *) fail "unsupported host: $(uname -s)" ;;
esac
FID="$FID" TARGET="$ir_target" OUT="$OUT/ir" \
  bash scripts/fuzz/fuzz_ir.sh 3 1 || fail "IR fuzz smoke"

# Build the actual Fides drivers natively. Run only the interpreter backend
# here: the release preflight exercises the C lanes when a toolchain exists.
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    for tool in fuzz_nightly fuzz_gen fuzz_triage; do
      "$FID" emit "tools/$tool.fd" --nat -o "$OUT/tools/$tool.exe" \
        > "$OUT/$tool-build.log" 2>&1 || {
          tail -80 "$OUT/$tool-build.log" >&2
          fail "native build of tools/$tool.fd"
        }
    done
    FID="$FID" FUZZ_GEN="$OUT/tools/fuzz_gen.exe" \
      FUZZ_TRIAGE="$OUT/tools/fuzz_triage.exe" FUZZ_BACKENDS=run \
      N=1 SEED="${SEED:-40}" RUN_TIMEOUT=180 OUT="$OUT/nightly" \
      "$OUT/tools/fuzz_nightly.exe" > "$OUT/nightly.log" 2>&1 || {
        tail -100 "$OUT/nightly.log" >&2
        fail "native run-only nightly"
      }
    passes=$(grep -c '^1 programs, 0 disagreements' "$OUT/nightly.log" || true)
    [ "$passes" -eq 2 ] || {
      tail -100 "$OUT/nightly.log" >&2
      fail "plain and rich native nightly totals were not both clean"
    }
    echo "cn20-fuzz-smoke: native tools built; plain/rich run-only nightly clean"
    ;;
  *) echo "cn20-fuzz-smoke: native Windows tool smoke skipped on this host" ;;
esac

echo "cn20-fuzz-smoke: PASS (smoke only; CN20 remains open until a clean 86400-second release run)"

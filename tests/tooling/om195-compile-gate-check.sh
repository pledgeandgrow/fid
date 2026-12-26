#!/bin/bash
# OM195: prove the per-stage compile-time gate rejects regressions and lost rows.
set -u
cd "$(dirname "$0")/../.." || exit 1
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
FAKE="$TMP/fid"
cat > "$FAKE" <<'EOF'
#!/bin/bash
scale=${FAKE_SCALE:-100}
emit() {
  local name=$1 base=$2 ms
  [ "${FAKE_OMIT_STAGE:-}" = "$name" ] && return
  ms=$((base * scale / 100))
  echo "[time] $name: $ms ms"
}
emit 'user lex+parse' 10
emit typecheck 20
emit lower 30
emit iropt 40
emit 'native code' 50
emit 'nat data+image' 10
emit write 5
[ "${FAKE_OMIT_TOTAL:-0}" = 1 ] || echo "[time] total: $((200 * scale / 100)) ms"
exit 0
}
emit "$@"
EOF
chmod +x "$FAKE"
BASE="$TMP/baseline"
OUT="$TMP/out"
COMMON=(FID="$FAKE" RUNS=1 MIN_MS=0 PROGS=tests/bootstrap/hello.fd COMPILE_GATE_BASE="$BASE" OUT="$OUT")
bad=0

if ! env "${COMMON[@]}" FAKE_SCALE=100 bash scripts/compile-gate.sh --save > "$TMP/save.log" 2>&1; then
  echo "FAIL OM195: could not record a fake baseline"; cat "$TMP/save.log"; bad=1
fi
if ! env "${COMMON[@]}" FAKE_SCALE=100 LIMIT_PCT=10 bash scripts/compile-gate.sh > "$TMP/same.log" 2>&1; then
  echo "FAIL OM195: unchanged timings did not pass"; cat "$TMP/same.log"; bad=1
fi
if env "${COMMON[@]}" FAKE_SCALE=125 LIMIT_PCT=10 bash scripts/compile-gate.sh > "$TMP/slow.log" 2>&1; then
  echo "FAIL OM195: a 25% stage regression passed"; bad=1
elif ! grep -q 'FAIL hello lower' "$TMP/slow.log"; then
  echo "FAIL OM195: regression did not name its stage"; cat "$TMP/slow.log"; bad=1
fi
if env "${COMMON[@]}" FAKE_OMIT_TOTAL=1 bash scripts/compile-gate.sh > "$TMP/nototal.log" 2>&1; then
  echo "FAIL OM195: a missing total row passed"; bad=1
elif ! grep -q 'no numeric' "$TMP/nototal.log"; then
  echo "FAIL OM195: missing total was not diagnosed"; cat "$TMP/nototal.log"; bad=1
fi
if env "${COMMON[@]}" FAKE_OMIT_STAGE=lower LIMIT_PCT=10 bash scripts/compile-gate.sh > "$TMP/nostage.log" 2>&1; then
  echo "FAIL OM195: a disappeared lower row passed"; bad=1
elif ! grep -q 'stage row disappeared' "$TMP/nostage.log"; then
  echo "FAIL OM195: disappeared stage was not diagnosed"; cat "$TMP/nostage.log"; bad=1
fi

# The checked-in fixed corpus really contains every requested stage family.
for name in hello test_hashmap test_tasks; do
  for stage in 'user lex+parse' typecheck lower iropt 'native code' 'nat data+image' write total; do
    if ! awk -F'|' -v n="$name" -v s="$stage" '$1 == n && $2 == s {ok=1} END {exit !ok}' scripts/compile-gate.baseline; then
      echo "FAIL OM195: checked-in baseline lacks $name/$stage"; bad=1
    fi
  done
done

[ "$bad" = 0 ] && echo "om195-compile-gate-check: ok (baseline, unchanged, slowdown, missing total, missing stage, stage coverage)"
exit "$bad"

#!/bin/bash
# Focused explain checks for FC116 (field Vec identity) and FC117 (push lengths).
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/fc116-fc117}"
mkdir -p "$OUT"
bad=0

check() {
  local label="$1"; shift
  if "$@" > /dev/null 2>&1; then echo "PASS $label"; else echo "FAIL $label"; bad=$((bad + 1)); fi
}

section() {
  awk -v h="fn $2:" 'index($0, h) == 1 { on = 1; print; next } /^fn [A-Za-z_0-9]*:/ { on = 0 } on' "$1"
}

explain() {
  "$FID" explain "$1" "$2" > "$OUT/$3.txt" 2>&1
}

explain tests/bootstrap/test_fc116_vec_field.fd field_sum fc116.field
section "$OUT/fc116.field.txt" field_sum > "$OUT/fc116.field.sec"
check "FC116 field loop removes get bounds check" grep -q 'removed bounds check' "$OUT/fc116.field.sec"

explain tests/bootstrap/test_fc116_vec_field.fd field_replace_in_loop fc116.replace
section "$OUT/fc116.replace.txt" field_replace_in_loop > "$OUT/fc116.replace.sec"
check "FC116 direct field replacement keeps bounds check" grep -q 'kept bounds check' "$OUT/fc116.replace.sec"

explain tests/bootstrap/test_fc116_vec_field.fd field_replace_via_call fc116.alias
section "$OUT/fc116.alias.txt" field_replace_via_call > "$OUT/fc116.alias.sec"
check "FC116 mutating call keeps bounds check" grep -q 'kept bounds check' "$OUT/fc116.alias.sec"

explain tests/bootstrap/test_fc117_vec_push.fd sum_pushed fc117.pushed
section "$OUT/fc117.pushed.txt" sum_pushed > "$OUT/fc117.pushed.sec"
check "FC117 dominating pushes remove get/set checks" test "$(grep -c 'removed bounds check' "$OUT/fc117.pushed.sec")" -ge 2

explain tests/bootstrap/test_fc117_vec_push.fd maybe_short fc117.branch
section "$OUT/fc117.branch.txt" maybe_short > "$OUT/fc117.branch.sec"
check "FC117 conditional push keeps bounds check" grep -q 'kept bounds check' "$OUT/fc117.branch.sec"

explain tests/bootstrap/test_fc117_vec_push.fd too_few_pushes fc117.short
section "$OUT/fc117.short.txt" too_few_pushes > "$OUT/fc117.short.sec"
check "FC117 insufficient pushes keep bounds check" grep -q 'kept bounds check' "$OUT/fc117.short.sec"

exit "$bad"

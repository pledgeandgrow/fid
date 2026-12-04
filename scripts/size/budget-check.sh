#!/bin/bash
# scripts/size/budget-check.sh -- the size budget gate (optimisation
# roadmap OM6). Compares the sizes scripts/size/corpus.sh measured
# ($OUT/sizes.tsv) with the recorded budgets (tests/opt/size-budget.txt)
# and fails when an executable is more than 2% over its budget.
#
#   bash scripts/size/corpus.sh && bash scripts/size/budget-check.sh
#
# Budget file lines:  <lane> <program> <bytes> <YYYY-MM-DD> <why ...>
# Every line carries the date it was set and why; a budget is raised only by
# writing a new line with a new date and a justification:
#   UPDATE=1 REASON="..." bash scripts/size/budget-check.sh
# rewrites the lines of the lanes measured (sizes that went down or are new
# are taken without REASON; any that went up need it, else nothing is
# written and the gate fails). A lane/program the file has no line for is
# reported, not failed (a new corpus program or lane).
#
# Environment: OUT (default build/size), BUDGET (default
# tests/opt/size-budget.txt), TOLERANCE percent (default 2), GATE_LANES
# (default: every lane in the budget file that was measured; the c lane's
# size depends on the C compiler's version, so its lines are kept for the
# record and gated only when GATE_LANES names it).
set -u
cd "$(dirname "$0")/../.." || exit 1
OUT="${OUT:-build/size}"
BUDGET="${BUDGET:-tests/opt/size-budget.txt}"
TOL="${TOLERANCE:-2}"
SIZES="$OUT/sizes.tsv"
[ -f "$SIZES" ] || { echo "budget-check: no $SIZES (run scripts/size/corpus.sh first)"; exit 2; }
[ -f "$BUDGET" ] || : > "$BUDGET"
GATE_LANES="${GATE_LANES:-pe elf wasm}"
today=$(date +%F)

awk -v tol="$TOL" -v gate=" $GATE_LANES " -v update="${UPDATE:-0}" -v reason="${REASON:-}" -v today="$today" -v bfile="$BUDGET" '
  BEGIN { FS = "[ \t]+" }
  FILENAME == bfile {              # the budget file
    sub(/\r$/, "")
    if ($0 ~ /^#/ || $0 ~ /^[ \t]*$/) { hdr[++nh] = $0; next }
    k = $1 " " $2; bud[k] = $3; line[k] = $0; order[++nk] = k
    if ($4 !~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/ || NF < 5) { printf "BAD   %s: a budget line needs a date and a reason\n", $0; bad++ }
    next
  }
  {                                 # sizes.tsv: lane program bytes verdict
    split($0, f, "\t"); lane = f[1]; prog = f[2]; size = f[3]; k = lane " " prog
    if (f[4] == "SKIP") next          # a lane the program is not built on
    if (size == "-") { printf "FAIL  %s %s did not build\n", lane, prog; fail++; next }
    if (f[4] == "WRONG") { printf "FAIL  %s %s prints something else than its Expected output\n", lane, prog; fail++ }
    meas[k] = size; mord[++nm] = k
    if (!(k in bud)) { printf "NEW   %s %s %d bytes (no budget)\n", lane, prog, size; next }
    lim = bud[k] * (1 + tol / 100.0)
    d = size - bud[k]; pct = bud[k] ? 100.0 * d / bud[k] : 0
    gated = index(gate, " " lane " ") > 0
    if (size > lim) {
      if (gated) { printf "FAIL  %s %s %d bytes, budget %d (+%.2f%%, over %s%%)\n", lane, prog, size, bud[k], pct, tol; fail++; up++ }
      else printf "OVER  %s %s %d bytes, budget %d (+%.2f%%; lane not gated)\n", lane, prog, size, bud[k], pct
    } else if (d > 0) { printf "ok    %s %s %d bytes, budget %d (+%.2f%%)\n", lane, prog, size, bud[k], pct; up++ }
    else printf "ok    %s %s %d bytes, budget %d (%.2f%%)\n", lane, prog, size, bud[k], pct
  }
  END {
    if (update == "1") {
      if (up > 0 && reason == "") { print "budget-check: sizes went up; UPDATE=1 needs REASON=\"...\" (a dated justification); nothing written"; exit 1 }
      for (i = 1; i <= nh; i++) print hdr[i] > bfile
      for (i = 1; i <= nk; i++) { k = order[i]; if (!(k in meas)) print line[k] > bfile }
      for (i = 1; i <= nm; i++) {
        k = mord[i]
        if ((k in bud) && meas[k] == bud[k]) { print line[k] > bfile; continue }
        why = (k in bud) ? (meas[k] > bud[k] ? reason : "went down from " bud[k] (reason != "" ? "; " reason : "")) : (reason != "" ? reason : "first recorded")
        printf "%s %d %s %s\n", k, meas[k], today, why > bfile
      }
      printf "budget-check: %s rewritten\n", bfile
      exit 0
    }
    if (fail + bad > 0) { printf "budget-check: %d over budget or not built, %d bad lines\n", fail, bad; exit 1 }
    print "budget-check: every gated size within its budget"
  }
' "$BUDGET" "$SIZES"

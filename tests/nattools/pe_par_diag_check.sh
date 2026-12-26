#!/usr/bin/env bash
# FC94: parallel worker-record failures are internal compiler errors with
# workarounds. Exercise their formatters, the real cache-admission helper and
# malformed records, then check that ordered generation uses those paths.
# No source check requires a particular `done` assignment.
#
#   bash tests/nattools/pe_par_diag_check.sh [fid]
set -u
FID="${1:-${FID:-release/fid.exe}}"
OUT=$(mktemp -d)
UNIT=tests/nattools/pe_par_diag_unit.fd
RECORD_UNIT=tests/nattools/pe_par_record_unit.fd
LOG="$OUT/unit.log"
RECORD_LOG="$OUT/record-unit.log"

if ! "$FID" run "$UNIT" > "$LOG" 2>&1; then
    echo "FAIL pe_par_diag_unit: formatter unit did not run (see $LOG)"
    exit 1
fi
if ! "$FID" run "$RECORD_UNIT" > "$RECORD_LOG" 2>&1; then
    echo "FAIL pe_par_record_unit: worker-record regression did not run (see $RECORD_LOG)"
    exit 1
fi
failed=0
if ! grep -qF -- 'internal compiler error: the code of `placement_probe` could not be placed after parallel PE generation' "$LOG"; then
    echo "FAIL pe_par_diag_unit: internal error or function name missing (see $LOG)"
    failed=1
fi
if ! grep -qF -- 'Fix: this is a compiler bug: report it with the program; meanwhile retry with `FID_MEM_EARLY=0` or `FID_PE_PAR=0`, or build through C (`fid ccompile`)' "$LOG"; then
    echo "FAIL pe_par_diag_unit: actionable Fix line missing (see $LOG)"
    failed=1
fi
if ! grep -qF -- 'internal compiler error: the worker record for `record_probe` is truncated or has an invalid length after parallel PE generation' "$LOG"; then
    echo "FAIL pe_par_diag_unit: malformed-record error missing (see $LOG)"
    failed=1
fi
if ! grep -qF -- 'ok   rejected records leave cache and accounting untouched' "$RECORD_LOG" || ! grep -qF -- 'ok   exact, truncated, negative and oversized record lengths' "$RECORD_LOG"; then
    echo "FAIL pe_par_record_unit: behavioral rejection checks missing (see $RECORD_LOG)"
    failed=1
fi

PY=$(command -v python3 || command -v python)
if ! "$PY" - compiler/pe_ir.fd <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text(encoding="utf-8")
try:
    ordered = source.split("fn PeirGen_gen_par", 1)[1].split("\n// ===", 1)[0]
except IndexError:
    print("FAIL placement control flow: PeirGen_gen_par not found")
    raise SystemExit(1)
required = (
    "done = PeirGen_par_place_record(self, name, keys.get(i), rec);",
    "if !peir_par_record_bounds(&r, len)",
    "g_pe_label_errors.push(peir_par_record_error(name));",
    "g_pe_label_errors.push(peir_par_placement_error(name));",
    "PeirGen_gen_cached(self, name, g_pe_par_fns.get(ji - 1), module);",
)
for needle in required:
    if needle not in ordered:
        print(f"FAIL placement control flow: missing {needle}")
        raise SystemExit(1)
# Raw cache writes/comparisons live in PeirGen_par_place_record, whose
# behavioral unit proves that false placement leaves all of them untouched.
for forbidden in ("PeirGen_fc_put(", "PeirGen_fc_compare("):
    if forbidden in ordered:
        print(f"FAIL placement control flow: ordered loop still contains {forbidden}")
        raise SystemExit(1)
PY
then
    failed=1
fi

if [ "$failed" -eq 0 ]; then
    echo "ok   pe_par_diag_unit: coded errors and actionable Fix lines"
    echo "ok   pe_par_record_unit: rejected records never enter cache/accounting"
    echo "ok   placement control flow: bounded records and retained-IR fallback"
fi
[ "$failed" -eq 0 ]

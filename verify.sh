
#!/bin/bash
# verify.sh — Fides compiler verification script
#
# Usage:
#   ./verify.sh              Build + run all tests, compare to baseline
#   ./verify.sh --save       Build + run all tests, save as new baseline
#   ./verify.sh --quick      Build only (no tests) — fast syntax/type check
#   ./verify.sh --golden     (gone: says so and exits 2; CN10)
#   ./verify.sh --help       Show this help
#
# A C or PE failure of a whole-compiler test (scripts/long-tests.txt) is
# rerun with a longer time limit by scripts/long-tests.sh before it counts
# (release-roadmap A12); VERIFY_NO_LONG_RERUN=1 turns the rerun off.
#
# This script prevents the "fix one thing, break everything" problem by:
#   1. Capturing a known-good baseline of test results
#   2. Diffing current results against baseline after every change
#   3. Showing exactly which tests regressed (not just "N failed")
#
# ALWAYS run this before and after making changes to the compiler.

set -e

cd "$(dirname "$0")"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

FIDESC="./target/release/fidesc"
BASELINE_DIR="tests/bootstrap/baseline"
BASELINE_FILE="$BASELINE_DIR/test_results.txt"

# --- Help ---
if [[ "$1" == "--help" || "$1" == "-h" ]]; then
    cat <<'EOF'
verify.sh — Fides compiler verification

Commands:
  (default)  Build release + run fidesc test + diff against baseline
  --save     Build release + run fidesc test + save results as new baseline
  --quick    Build release only (no tests) — fast check
  --golden   Gone (no generator exists): prints so and exits 2
  --help     This help message

Baseline is stored in tests/bootstrap/baseline/test_results.txt
Golden files are stored in tests/bootstrap/golden/

Workflow:
  1. Before making changes:    ./verify.sh          (confirm baseline passes)
  2. Make your change
  3. After making changes:     ./verify.sh          (see what regressed)
  4. If regressions:           fix them
  5. If intentional changes:   ./verify.sh --save   (update baseline)
EOF
    exit 0
fi

# --- Quick mode: build only ---
if [[ "$1" == "--quick" ]]; then
    echo -e "${YELLOW}Building (release)...${NC}"
    cargo build --release 2>&1 | tail -3
    echo -e "${GREEN}Build OK${NC}"
    exit 0
fi

# --- Golden mode: regenerate golden files ---
if [[ "$1" == "--golden" ]]; then
    # CN10: there is no golden-file generator (scripts/gen_golden.sh was
    # never written); the option is kept only to say so
    echo -e "${RED}--golden is gone: no script regenerates golden files. Capture the dump-* output by hand into tests/bootstrap/golden/ (AGENTS.md, \"What To Do After Every Change\").${NC}"
    exit 2
    echo -e "${GREEN}Golden files regenerated${NC}"
    exit 0
fi

# --- Build ---
echo -e "${YELLOW}Building (release)...${NC}"
cargo build --release 2>&1 | grep -E "^(error|Finished)" || true

if [[ ! -x "$FIDESC" ]]; then
    echo -e "${RED}ERROR: fidesc binary not found at $FIDESC${NC}"
    exit 1
fi

# --- Run tests ---
echo -e "${YELLOW}Running normal tests...${NC}"
TEST_OUTPUT=$($FIDESC test 2>&1 || true)
echo "$TEST_OUTPUT"

echo -e "${YELLOW}Running expected-fail tests...${NC}"
FAIL_OUTPUT=$($FIDESC test --fail 2>&1 || true)
echo "$FAIL_OUTPUT"

# Combine for baseline storage
COMBINED_OUTPUT="${TEST_OUTPUT}

${FAIL_OUTPUT}"

# --- Whole-compiler tests: rerun a C/PE failure with a longer limit ---
# (release-roadmap A12) `fidesc test` gives every compiled test 30 s
# (run_with_timeout in the frozen src/main.rs). The tests listed in
# scripts/long-tests.txt run the self-hosted compiler inside themselves and
# can need more on a loaded machine; a C or PE failure of one of them is
# rerun by scripts/long-tests.sh (LIMIT, default 300 s) and dropped from the
# results when that run matches the interpreter. A real failure stays.
if [[ -f scripts/long-tests.txt && "${VERIFY_NO_LONG_RERUN:-}" != 1 ]]; then
    LONG_NOTES=""
    while IFS= read -r line; do
        [[ -z "$line" ]] && continue
        backend=""
        case "$line" in
            *"[FAIL] c codegen: "*) backend=c ;;
            *"[FAIL] pe emit: "*)   backend=pe ;;
        esac
        [[ -z "$backend" ]] && continue
        name=$(echo "$line" | sed -E 's/.*\[FAIL\] (c codegen|pe emit): ([A-Za-z0-9_]+).*/\2/')
        bash scripts/long-tests.sh --is-long "$name" < /dev/null || continue
        echo -e "${YELLOW}Rerunning $name ($backend) with a longer limit (scripts/long-tests.sh)...${NC}"
        if FIDESC="$FIDESC" bash scripts/long-tests.sh "$name" "$backend" < /dev/null; then
            COMBINED_OUTPUT=$(printf '%s\n' "$COMBINED_OUTPUT" | grep -vF -- "$line" || true)
            LONG_NOTES="${LONG_NOTES}  [LONG PASS] ${backend}: ${name} (passed with scripts/long-tests.sh)
"
        fi
    done <<< "$(echo "$COMBINED_OUTPUT" | grep -E '^\s*\[FAIL\] (c codegen|pe emit): ' || true)"
    if [[ -n "$LONG_NOTES" ]]; then
        echo "$LONG_NOTES"
        COMBINED_OUTPUT="${COMBINED_OUTPUT}

${LONG_NOTES}"
    fi
fi

# --- Save mode: just save and exit ---
if [[ "$1" == "--save" ]]; then
    mkdir -p "$BASELINE_DIR"
    echo "$COMBINED_OUTPUT" > "$BASELINE_FILE"
    echo -e "${GREEN}Baseline saved to $BASELINE_FILE${NC}"
    exit 0
fi

# --- Diff mode: compare to baseline ---
if [[ ! -f "$BASELINE_FILE" ]]; then
    echo ""
    echo -e "${YELLOW}No baseline found. Run: ./verify.sh --save${NC}"
    echo -e "${YELLOW}to capture the current results as baseline.${NC}"
    exit 0
fi

# Extract failures for comparison (includes [FAIL] and [UNEXPECTED PASS])
CURRENT_FAILS=$(echo "$COMBINED_OUTPUT" | grep -E "^\s*\[FAIL\]|^\s*\[UNEXPECTED" || true)
BASELINE_FAILS=$(grep -E "^\s*\[FAIL\]|^\s*\[UNEXPECTED" "$BASELINE_FILE" || true)

# Extract summary lines
CURRENT_SUMMARY=$(echo "$COMBINED_OUTPUT" | grep -E "^(Interpreter|C Codegen|PE Emitter):")
BASELINE_SUMMARY=$(grep -E "^(Interpreter|C Codegen|PE Emitter):" "$BASELINE_FILE")

echo ""
echo "=========================================="
echo "BASELINE COMPARISON"
echo "=========================================="
echo ""
echo "--- Baseline ---"
echo "$BASELINE_SUMMARY"
echo ""
echo "--- Current ---"
echo "$CURRENT_SUMMARY"
echo ""

# Compare failures
if [[ "$CURRENT_FAILS" == "$BASELINE_FAILS" ]]; then
    echo -e "${GREEN}✓ No regressions — same failures as baseline${NC}"
    exit 0
else
    # Show new failures (in current but not baseline)
    NEW_FAILS=""
    while IFS= read -r line; do
        if [[ -n "$line" ]] && ! echo "$BASELINE_FAILS" | grep -qF "$line"; then
            NEW_FAILS="$NEW_FAILS$line\n"
        fi
    done <<< "$CURRENT_FAILS"

    # Show fixed tests (in baseline but not current)
    FIXED=""
    while IFS= read -r line; do
        if [[ -n "$line" ]] && ! echo "$CURRENT_FAILS" | grep -qF "$line"; then
            FIXED="$FIXED$line\n"
        fi
    done <<< "$BASELINE_FAILS"

    if [[ -n "$FIXED" ]]; then
        echo -e "${GREEN}Fixed (no longer failing):${NC}"
        echo -e "$FIXED"
    fi

    if [[ -n "$NEW_FAILS" ]]; then
        echo -e "${RED}REGRESSIONS (new failures):${NC}"
        echo -e "$NEW_FAILS"
        echo ""
        echo -e "${RED}⚠  Regressions detected! Fix these before saving a new baseline.${NC}"
        exit 1
    else
        echo -e "${GREEN}✓ No regressions — some tests fixed!${NC}"
        echo -e "${YELLOW}Run ./verify.sh --save to update the baseline.${NC}"
        exit 0
    fi
fi

#!/usr/bin/env bash
# FC21: every FID_*/FIDES_* environment variable the compiler reads is
# either in the registry of build-affecting variables (compiler/inc.fd
# inc_build_env_names: held by the build stamp and the IR cache's salt) or
# in the list below of variables that do not change what a build emits
# (caches, statistics, traces, debug prints, parallelism that gives the same
# output). A new read in neither fails this check.
# Reads looked for: env_or_empty("…"), env_var("…"), p_getenv("…"),
# getenv("…"), the native writer's nat_env_str("…") and the autodiff pass's
# ag_env_is("…", …) with a literal name, in compiler/*.fd.
# Usage: bash tests/tooling/fc21-env-registry-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1

# Read by the compiler, and do not change its output.
NO_OUTPUT="
FIDES_CAS FIDES_CHECK_CORE FIDES_INC_DEBUG FIDES_INC_DISPATCH
FIDES_INC_EFFECTS FIDES_INC_EQ FIDES_INC_FLAT FIDES_INC_INSTANCES
FIDES_INC_IR FIDES_INC_LAYOUTS FIDES_INC_OWN_NAMES FIDES_INC_SCOPE_DATA
FIDES_NO_CACHE FIDES_SEED_STORE FIDES_SELF_HASH FIDES_SELF_HASH_MEMO
	FID_SEMANTIC_CACHE FIDES_COLLECTIONS_CACHE
FIDES_TEST_NOW FIDES_TEST_SEED
FID_ARK_CAPS FID_ARK_DEV FID_ASTCACHE FID_CB2 FID_CB2_DEBUG
FID_CRASH_REPORT FID_CRASH_TEST FID_CRASH_TRACE FID_C_PRUNE_DIAG
FID_CT_FULL FID_DEBUG_IRCACHE FID_DOC_VERSION FID_EGRAPH_STATS FID_FNCACHE
	FID_AUTOGRAD_DUMP FID_EXPLAIN_SLOTS
FID_DEBUG_DAP FID_FMT_WIDTH FID_LSP_CACHE FID_PE_ASLR_STATS
FID_PE_RELAX_STATS FID_TV_LOG
FID_FN_ARENA FID_HOF_DBG FID_HOME FID_IMPCACHE FID_IMPCACHE_DIR FID_IRCACHE
FID_IRCACHE_BORROW FID_IRCACHE_STATS FID_IROCACHE FID_IROCACHE_PRM FID_IROCACHE_STATS FID_IROCACHE_VERIFY
FID_IROPT_STATS FID_IROPT_INPLACE FID_IR_FN_IDS FID_IR_UNITS FID_IV_DBG FID_LIB_PATH FID_MECACHE
FID_MECACHE_STATS FID_MONO_FULL FID_MONO_STATS FID_NAT_DUMP FID_NAT_PAR
FID_NO_FAST_EXIT FID_PAR FID_PARSE_AHEAD FID_PE_DEBUG_RA FID_PE_INL_TRACE
FID_PE_FNCACHE_STATS FID_PE_FNCACHE_VERIFY FID_PE_PAR FID_PP_VERIFY FID_PS_WHY FID_RANGE_WHY FID_RULE_STATS
FID_SERVE FID_SERVE_IRCACHE FID_SERVE_TIME FID_SSA_DUMP FID_TV_SELFTEST
FID_TV_SELFTEST_TRACE FID_TV_TRACE FID_VERSION_WHY FID_VSROA_DBG
FIDES_PYTHON FID_CACHE_SPILL FID_MAX_MEMORY FID_MEMORY FID_MEM_EARLY FID_LSP_LINT FID_LSP_LINT_MS FID_PRELIB FID_PRELIB_KEY FID_PRELIB_MAKE
FID_PE88_LIST FID_REACH_WHY FID_ITASK_QUIET
FID_STR_INTERN FID_STR_INTERN_STATS FID_TYPE_INTERN
"

# The registry: the names pushed in inc_build_env_names.
REGISTRY=$(awk '/^pub fn inc_build_env_names\(\)/{on=1; next} on && /^}/{on=0} on' compiler/inc.fd \
  | grep -oE 'v\.push\("FID(ES)?_[A-Z0-9_]*"\)' | sed -E 's/^v\.push\("//; s/"\)$//' | sort -u)
if [ -z "$REGISTRY" ]; then
  echo "FAIL: no registry found in compiler/inc.fd inc_build_env_names"
  exit 1
fi

READS=$(grep -ohE '(env_or_empty|env_var|getenv|nat_env_str|ag_env_is)\("FID(ES)?_[A-Z0-9_]*"' compiler/*.fd \
  | sed -E 's/^.*\("//; s/"$//' | sort -u)

fail=0
n=0
for v in $READS; do
  n=$((n + 1))
  if printf '%s\n' "$REGISTRY" | grep -qx "$v"; then
    continue
  fi
  case " $(echo $NO_OUTPUT) " in
    *" $v "*) continue ;;
  esac
  echo "FAIL $v: read in $(grep -lE "\"$v\"" compiler/*.fd | tr '\n' ' ')but neither in inc_build_env_names (compiler/inc.fd) nor in this script's NO_OUTPUT list"
  fail=1
done

# A registry name nobody reads is stale.
for v in $REGISTRY; do
  if ! printf '%s\n' "$READS" | grep -qx "$v"; then
    echo "FAIL $v: in the registry but read nowhere in compiler/*.fd"
    fail=1
  fi
done

# The stamp and the IR cache's salt both use the registry.
if grep -q 'inc_build_env_key()' compiler/inc.fd && grep -q 'inc_build_env_key()' compiler/ir_ser.fd; then
  echo "ok   the stamp (inc.fd) and the IR cache's salt (ir_ser.fd) use inc_build_env_key"
else
  echo "FAIL the stamp or the IR cache's salt does not use inc_build_env_key"
  fail=1
fi

if [ "$fail" = 0 ]; then
  echo "ok   $n FID/FIDES variables read: each in the registry or the no-output list"
  echo "PASS"
else
  echo "FAILED"
fi
exit "$fail"

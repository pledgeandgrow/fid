#!/usr/bin/env bash
# OM110: shared reachability kernel and stage expected-set differential.
# Uses the existing C-built compiler; no self-hosted build is performed.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid-dev.exe}
fails=0

if "$FID" run tests/tooling/om110_reach_unit.fd; then
    echo "ok   OM110 generic differential + AST/native/pe88/deadf/C expected sets"
else
    echo "FAIL OM110 shared reachability unit"
    fails=$((fails + 1))
fi

if OM110_ALL_LATE=1 FID_C_STR_ROOTS=all FID_C_RT_ROOTS=all \
        "$FID" run tests/tooling/om110_reach_unit.fd; then
    echo "ok   OM110 generated-C compatibility root switches"
else
    echo "FAIL OM110 generated-C compatibility root switches"
    fails=$((fails + 1))
fi

if "$FID" run tests/tooling/om19_reach_unit.fd; then
    echo "ok   existing AST reach/lower regression"
else
    echo "FAIL existing AST reach/lower regression"
    fails=$((fails + 1))
fi

if bash tests/tooling/om105-runtime-roots-check.sh; then
    echo "ok   canonical generated-body edge catalog"
else
    echo "FAIL canonical generated-body edge catalog"
    fails=$((fails + 1))
fi

if [ "$fails" -eq 0 ]; then
    echo "om110-reach-check: PASS"
else
    echo "om110-reach-check: $fails failure(s)"
fi
exit "$fails"

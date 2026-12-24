#!/bin/bash
# BG516: a cold panic in an inlined one-line function retains its own frame and
# line, followed by every caller's call-site line. Run on Linux or under WSL;
# no Windows C toolchain is needed for the WSL lane.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
CC=${CC:-cc}
mkdir -p build
D=$(mktemp -d ./build/bg516-check.XXXXXX)
D=$(cd "$D" && pwd)
trap 'rm -rf "$D"' EXIT

GEN_C="$D/probe.c"
if command -v wslpath >/dev/null 2>&1; then
    GEN_C=$(wslpath -m "$GEN_C")
    export WSLENV="FID_BG516_C${WSLENV:+:$WSLENV}"
fi
if ! FID_BG516_C="$GEN_C" "$FID" run tests/tooling/bg516_trace_rows_unit.fd >"$D/unit.out" 2>"$D/unit.err"; then
    cat "$D/unit.err"
    exit 1
fi
if [ ! -f "$D/probe.c" ]; then
    echo "FAIL: BG516 generated C is missing at $D/probe.c"
    exit 1
fi
if ! $CC -O2 -w -ffunction-sections -fdata-sections -fno-optimize-sibling-calls \
        "$D/probe.c" -Wl,--gc-sections -o "$D/probe" >"$D/build.out" 2>"$D/build.err"; then
    cat "$D/build.err"
    exit 1
fi
"$D/probe" >"$D/out" 2>"$D/err"
rc=$?
if [ "$rc" -eq 0 ]; then
    echo "FAIL: BG516 probe did not panic"
    exit 1
fi
cat >"$D/expected" <<'EOF'
Panic: bg516 cold inline at tests/tooling/om8/nested.fd:4 in inner
stack trace:
    inner at tests/tooling/om8/nested.fd:4
    middle at tests/tooling/om8/nested.fd:8
    outer at tests/tooling/om8/nested.fd:12
    main at tests/tooling/om8/nested.fd:20
EOF
if ! diff -u --strip-trailing-cr "$D/expected" "$D/err"; then
    echo "FAIL: BG516 cold inline trace differs"
    exit 1
fi
echo "bg516 cold inline trace: PASS"

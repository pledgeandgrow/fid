#!/usr/bin/env bash
# BG523: the interpreter of an emit-built fid panics on test_task_interleave.
#
#   bash tests/verify/bugs/bg523_emit_fid_interp_oob.sh <emit-built fid> [C-built fid]
#
# `fid run tests/bootstrap/test_task_interleave.fd` under a compiler that
# `fid emit` built stops after `a1 b1 a2` with "Panic: Vec index out of
# bounds at compiler/interp.fd:898 in Memory_alloc_in" (exit 1). A C-built
# fid of the same tree prints the 11 lines of the interleaving with an
# empty stderr. After the panic the process may not exit (Dec 29: the
# trace is printed and the process stays), so each run gets a time limit.
# Exit status: 0 when the fault was reproduced, 1 when the emit-built fid
# ran the test to the end, 2 on a usage error.
#
# Dec 29: build/fc137/fid-head.exe (release/fid-dev.exe emit of a clean
# worktree of b3933302, --memory=low, 98 s) against release/fid-dev.exe
# (C-built from the tree at 14:07): 6 lines and the panic, then no exit.
# This is FC74's blocker: the interpreter is wrong under the native
# runtime before any task order is compared. With FC74_MULTI=1
# FIDES_WORKERS=2 the emit-built fid does not finish either.
set -u
cd "$(dirname "$0")/../../.." || exit 1
FID=${1:-}
REF=${2:-}
LIMIT=60
if [ -n "${3:-}" ]; then
    LIMIT="$3"
fi
if [ -z "$FID" ]; then
    echo "usage: bash tests/verify/bugs/bg523_emit_fid_interp_oob.sh <emit-built fid> [C-built fid] [seconds]" >&2
    exit 2
fi
mkdir -p build/bg523 || exit 1
run_fid() {
    # run_fid <tag> <command...>: stdout and stderr go to build/bg523/<tag>.*
    local tag=$1
    shift
    if command -v timeout > /dev/null 2>&1; then
        timeout "$LIMIT" "$@" > "build/bg523/$tag.out" 2> "build/bg523/$tag.err"
    else
        "$@" > "build/bg523/$tag.out" 2> "build/bg523/$tag.err"
    fi
}
tag=emit
run_fid "$tag" "$FID" run tests/bootstrap/test_task_interleave.fd
rc=$?
lines=$(wc -l < build/bg523/$tag.out | tr -d ' ')
if [ $rc -eq 0 ] && ! grep -q "Panic" build/bg523/$tag.err; then
    echo "not reproduced: the emit-built fid ran the test to the end ($lines lines)"
    exit 1
fi
if grep -q "Panic" build/bg523/$tag.err; then
    echo "REPRODUCED: the emit-built fid stopped after $lines lines with:"
    head -1 build/bg523/$tag.err
else
    echo "REPRODUCED: the emit-built fid did not finish in $LIMIT s ($lines lines, exit $rc)"
fi
if [ -n "$REF" ]; then
    tag=ref
    run_fid "$tag" "$REF" run tests/bootstrap/test_task_interleave.fd
    rrc=$?
    echo "the C-built fid: $(wc -l < build/bg523/$tag.out | tr -d ' ') lines, exit $rrc, stderr $(wc -c < build/bg523/$tag.err | tr -d ' ') bytes"
fi
exit 0

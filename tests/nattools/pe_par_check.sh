#!/bin/bash
# pe_par_check.sh [FID]: code generation on several threads in the default
# Windows backend (compiler/pe_ir.fd PeirGen_gen_par, FID_PE_PAR=<n>), on a
# Windows host. Every program (PROGS, default: every seventh
# tests/bootstrap/*.fd but the _fail tests, plus the MM type/mono units) built
# with FID_PE_PAR=0 must be the same bytes with 1, 3 and 8 threads, and with 8
# threads and the function cache, filled and then used (hits).
# par_emit_globals.py: the workers write no module variable.
#
#   bash tests/nattools/pe_par_check.sh release/fid.exe
#   JOBS=4 PROGS="tests/bootstrap/hello.fd" bash tests/nattools/pe_par_check.sh
set -u
FID="${1:-release/fid.exe}"
JOBS="${JOBS:-4}"
OUT=$(mktemp -d)
if [ -z "${PROGS:-}" ]; then
    PROGS=$(ls tests/bootstrap/*.fd | grep -v '_fail\.fd$' | awk 'NR % 7 == 1')
    # Always cover the ownership-heavy type/mono units that exposed the
    # parallel early-release crash; the bootstrap sample alone is intermittent.
    PROGS="$PROGS tests/tooling/mm_type_unit.fd tests/tooling/mm_mono_race.fd"
fi
one() {
    local p="$1" fid="$3" n bad="" k
    n=$(basename "$p" .fd)
    local d="$2/$n"
    mkdir -p "$d"
    export FIDES_NO_CACHE=1 FID_FNCACHE=0
    if ! FID_PE_PAR=0 "$fid" emit "$p" -o "$d/ref.exe" > "$d/ref.log" 2>&1; then
        echo "skip $n"
        return 0
    fi
    for k in 1 3 8; do
        FID_PE_PAR=$k "$fid" emit "$p" -o "$d/p$k.exe" > "$d/p$k.log" 2>&1
        cmp -s "$d/ref.exe" "$d/p$k.exe" || bad="$bad threads=$k"
    done
    for k in cold warm; do
        FID_PE_PAR=8 FID_FNCACHE="$d/fc" FID_PE_FNCACHE_STATS=1 "$fid" emit "$p" -o "$d/$k.exe" > "$d/$k.log" 2>&1
        cmp -s "$d/ref.exe" "$d/$k.exe" || bad="$bad cache-$k"
    done
    grep -q "fncache: [1-9][0-9]* hits" "$d/warm.log" || bad="$bad no-hits"
    if [ -n "$bad" ]; then echo "FAIL $n:$bad"; else echo "ok $n"; fi
}
export -f one
printf '%s\n' $PROGS | xargs -P "$JOBS" -I{} bash -c 'one "$@"' _ {} "$OUT" "$FID" > "$OUT/results.txt"
ok=$(grep -c '^ok ' "$OUT/results.txt")
skip=$(grep -c '^skip ' "$OUT/results.txt")
nfail=$(grep -c '^FAIL ' "$OUT/results.txt")
grep '^FAIL ' "$OUT/results.txt" | head -40
PY=$(command -v python3 || command -v python)
gfail=0
"$PY" tests/nattools/par_emit_globals.py . --self-test || gfail=1
echo "pe_par_check: $ok identical, $nfail failed, $skip not built by pe_ir (files in $OUT)"
[ "$nfail" -eq 0 ] && [ "$ok" -gt 0 ] && [ $gfail -eq 0 ]

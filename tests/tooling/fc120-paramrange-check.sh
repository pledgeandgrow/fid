#!/bin/bash
# FC120 (docs/roadmap/compiler-roadmap.md): paramrange's share of the IR
# optimizer (LF10, checks.fd peir_note_param_ranges) and the same image
# with its shortcuts on and off (FID_IROPT_OFF=prmfast: every caller
# analysed in both rounds, as before; FID_IROPT_OFF=rangerows: the range
# analysis's per-value id lists made up front, as before).
#   FID=build/<new>/fid.exe bash tests/tooling/fc120-paramrange-check.sh
# Run from the repository root (or anywhere: it changes to it). Exit 0 when
# every check passes. LIMIT (default 10) is the most paramrange may take,
# in percent of iropt's time; the share is the least of RUNS (default 3)
# runs, on a quiet machine.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/fc120-check}"
LIMIT="${LIMIT:-10}"
RUNS="${RUNS:-3}"
mkdir -p "$OUT"
bad=0
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; bad=$((bad + 1)); }

# Any non-empty FID_IROPT_OFF gives another image than an unset one (seen
# Dec 4 with build/r15: `zzzz` and `prmfast` gave the same image, unset
# another), whatever names it holds; so every build compared here sets it,
# starting with a name no pass reads.
BASE=fc120none

# 1. paramrange's share of iropt (FID_IROPT_STATS=1, --no-cache)
for p in bench/work/fides/json.fd bench/work/fides/compiler.fd; do
    n=$(basename "$p" .fd)
    best=""
    r=0
    while [ $r -lt "$RUNS" ]; do
        FID_IROPT_STATS=1 "$FID" emit "$p" --no-cache -o "$OUT/$n.stats.exe" > "$OUT/$n.stats.$r.txt" 2>&1
        pr=$(sed -n 's/^iropt: pass paramrange: \([0-9]*\) ms.*/\1/p' "$OUT/$n.stats.$r.txt" | head -1)
        tot=$(sed -n 's/^iropt: instructions .* in \([0-9]*\) ms$/\1/p' "$OUT/$n.stats.$r.txt" | head -1)
        if [ -n "$pr" ] && [ -n "$tot" ] && [ "$tot" -gt 0 ]; then
            share=$((pr * 1000 / tot))
            echo "     $n run $r: paramrange $pr ms of iropt $tot ms ($((share / 10)).$((share % 10))%)"
            if [ -z "$best" ] || [ "$share" -lt "$best" ]; then best=$share; fi
        fi
        r=$((r + 1))
    done
    if [ -z "$best" ]; then
        no "$n: no 'pass paramrange' / 'instructions ... in' lines (see $OUT/$n.stats.0.txt)"
    elif [ "$best" -lt $((LIMIT * 10)) ]; then
        ok "$n: paramrange $((best / 10)).$((best % 10))% of iropt (limit $LIMIT%)"
    else
        no "$n: paramrange $((best / 10)).$((best % 10))% of iropt (limit $LIMIT%)"
    fi
    # the same share with the shortcuts off, for the record
    FID_IROPT_STATS=1 FID_IROPT_OFF=$BASE,prmfast,rangerows "$FID" emit "$p" --no-cache -o "$OUT/$n.stats-off.exe" > "$OUT/$n.stats-off.txt" 2>&1
    pr=$(sed -n 's/^iropt: pass paramrange: \([0-9]*\) ms.*/\1/p' "$OUT/$n.stats-off.txt" | head -1)
    tot=$(sed -n 's/^iropt: instructions .* in \([0-9]*\) ms$/\1/p' "$OUT/$n.stats-off.txt" | head -1)
    echo "     $n with prmfast,rangerows off: paramrange ${pr:-?} ms of iropt ${tot:-?} ms"
done

# 2. the same image with each shortcut on and off
for p in bench/work/fides/json.fd bench/work/fides/compiler.fd bench/game/fides/regexredux.fd; do
    n=$(basename "$p" .fd)
    if ! FID_IROPT_OFF=$BASE "$FID" emit "$p" --no-cache -o "$OUT/$n.on.exe" > "$OUT/$n.on.txt" 2>&1; then
        no "$n: emit (see $OUT/$n.on.txt)"
        continue
    fi
    for sw in prmfast rangerows prmfast,rangerows; do
        tag=$(echo "$sw" | tr ',' '-')
        if ! FID_IROPT_OFF=$BASE,$sw "$FID" emit "$p" --no-cache -o "$OUT/$n.$tag.exe" > "$OUT/$n.$tag.txt" 2>&1; then
            no "$n: emit with $sw off"
        elif cmp -s "$OUT/$n.on.exe" "$OUT/$n.$tag.exe"; then
            ok "$n: image identical with $sw off"
        else
            no "$n: image differs with $sw off"
        fi
    done
done

# 3. fid explain (which runs paramrange too) says the same with prmfast off
FID_IROPT_OFF=$BASE "$FID" explain bench/game/fides/regexredux.fd > "$OUT/rr.explain.on.txt" 2> /dev/null
FID_IROPT_OFF=$BASE,prmfast,rangerows "$FID" explain bench/game/fides/regexredux.fd > "$OUT/rr.explain.off.txt" 2> /dev/null
if [ -s "$OUT/rr.explain.on.txt" ] && cmp -s "$OUT/rr.explain.on.txt" "$OUT/rr.explain.off.txt"; then
    ok "regexredux: explain output identical with prmfast,rangerows off"
else
    no "regexredux: explain output differs with prmfast,rangerows off (diff $OUT/rr.explain.on.txt $OUT/rr.explain.off.txt)"
fi

exit "$bad"

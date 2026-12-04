#!/bin/bash
# FC113 (docs/roadmap/compiler-roadmap.md): the IR optimizer's memo (CS6,
# ir_ser.fd imc_*) runs under the default switches, paramrange on: a
# second `fid emit` of an unchanged program hits it for every function the
# passes run on, and the image is byte-identical to the first one's.
#   FID=build/<new>/fid.exe bash tests/tooling/fc113-memo-check.sh
# Run from the repository root (or anywhere: it changes to it). Exit 0 when
# every check passes.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/fc113-check}"
mkdir -p "$OUT"
bad=0
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; bad=$((bad + 1)); }

# the first [irocache] line: "H hits, M misses, R recorded, U unkeyed, V mismatches"
field() { sed -n "s/^\[irocache\] \([0-9]*\) hits, \([0-9]*\) misses, \([0-9]*\) recorded, \([0-9]*\) unkeyed, \([0-9]*\) mismatches$/\\$2/p" "$1" | head -1; }

# The build stamp (<out>.fides-stamp) would skip the second build outright
# and pe_ir's function cache (<out>.fides-fncache.pe) would replay its
# machine code: both go before each build, the memo (<out>.fides-irocache)
# stays. Only files this script made are removed.
fresh() {
    rm -f "$1.fides-stamp" "$1.fides-fncache.pe"
}

for p in tests/bootstrap/hello.fd bench/work/fides/json.fd bench/game/fides/regexredux.fd; do
    n=$(basename "$p" .fd)
    exe="$OUT/$n.exe"
    rm -f "$exe" "$exe.fides-irocache"
    fresh "$exe"
    # 1. first build: misses, recorded
    if ! env -u FID_IROPT_OFF -u FID_IROPT_ON -u FID_IROPT_STATS -u FID_IROCACHE -u FIDES_NO_CACHE FID_IROCACHE_STATS=1 "$FID" emit "$p" -o "$exe" > "$OUT/$n.1.txt" 2>&1; then
        no "$n: first emit (see $OUT/$n.1.txt)"
        continue
    fi
    cp "$exe" "$OUT/$n.first.exe"
    h1=$(field "$OUT/$n.1.txt" 1); r1=$(field "$OUT/$n.1.txt" 3)
    if [ -z "$h1" ]; then
        no "$n: no [irocache] line on the first build: the memo did not run with paramrange on"
        continue
    fi
    if [ -f "$exe.fides-irocache" ] && [ "${r1:-0}" -gt 0 ]; then
        ok "$n: first build recorded $r1 functions"
    else
        no "$n: first build recorded nothing (${r1:-?}) or wrote no $exe.fides-irocache"
    fi
    # 2. second build of the same program: every function a hit
    fresh "$exe"
    env -u FID_IROPT_OFF -u FID_IROPT_ON -u FID_IROPT_STATS -u FID_IROCACHE -u FIDES_NO_CACHE FID_IROCACHE_STATS=1 "$FID" emit "$p" -o "$exe" > "$OUT/$n.2.txt" 2>&1
    h2=$(field "$OUT/$n.2.txt" 1); m2=$(field "$OUT/$n.2.txt" 2); u2=$(field "$OUT/$n.2.txt" 4)
    if [ -n "$h2" ] && [ "$h2" -gt 0 ] && [ "${m2:-1}" = 0 ] && [ "${u2:-1}" = 0 ]; then
        ok "$n: second build $h2 hits, 0 misses, 0 unkeyed"
    else
        no "$n: second build hits ${h2:-?}, misses ${m2:-?}, unkeyed ${u2:-?} (see $OUT/$n.2.txt)"
    fi
    if cmp -s "$OUT/$n.first.exe" "$exe"; then
        ok "$n: image identical to the first build's"
    else
        no "$n: image differs from the first build's"
    fi
    # 3. a hit gives what the passes give (FID_IROCACHE_VERIFY=1 runs them too)
    fresh "$exe"
    env -u FID_IROPT_OFF -u FID_IROPT_ON -u FID_IROPT_STATS -u FID_IROCACHE -u FIDES_NO_CACHE FID_IROCACHE_STATS=1 FID_IROCACHE_VERIFY=1 "$FID" emit "$p" -o "$exe" > "$OUT/$n.3.txt" 2>&1
    v3=$(field "$OUT/$n.3.txt" 5)
    if [ "${v3:-1}" = 0 ] && ! grep -q "^\[irocache\] MISMATCH" "$OUT/$n.3.txt"; then
        ok "$n: FID_IROCACHE_VERIFY=1: 0 mismatches"
    else
        no "$n: FID_IROCACHE_VERIFY=1: ${v3:-?} mismatches (see $OUT/$n.3.txt)"
    fi
    # 4. FID_IROCACHE_PRM=0: off with paramrange, as before FC113
    fresh "$exe"
    env -u FID_IROPT_OFF -u FID_IROPT_ON -u FID_IROPT_STATS -u FID_IROCACHE -u FIDES_NO_CACHE FID_IROCACHE_STATS=1 FID_IROCACHE_PRM=0 "$FID" emit "$p" -o "$exe" > "$OUT/$n.4.txt" 2>&1
    if grep -q "^\[irocache\]" "$OUT/$n.4.txt"; then
        no "$n: FID_IROCACHE_PRM=0 still ran the memo"
    else
        ok "$n: FID_IROCACHE_PRM=0 turns the memo off"
    fi
    if cmp -s "$OUT/$n.first.exe" "$exe"; then
        ok "$n: image with FID_IROCACHE_PRM=0 identical"
    else
        no "$n: image with FID_IROCACHE_PRM=0 differs"
    fi
done

# 5. an edit misses for the changed function (and those naming it) only
src="$OUT/edit.fd"
cp bench/work/fides/json.fd "$src"
exe="$OUT/edit.exe"
rm -f "$exe" "$exe.fides-irocache"
fresh "$exe"
env -u FID_IROPT_OFF -u FID_IROPT_ON -u FID_IROPT_STATS -u FID_IROCACHE -u FIDES_NO_CACHE FID_IROCACHE_STATS=1 "$FID" emit "$src" -o "$exe" > "$OUT/edit.1.txt" 2>&1
printf '\nfn fc113_extra(x: i64) -> i64 {\n    return x + 1;\n}\n' >> "$src"
fresh "$exe"
env -u FID_IROPT_OFF -u FID_IROPT_ON -u FID_IROPT_STATS -u FID_IROCACHE -u FIDES_NO_CACHE FID_IROCACHE_STATS=1 "$FID" emit "$src" -o "$exe" > "$OUT/edit.2.txt" 2>&1
he=$(field "$OUT/edit.2.txt" 1)
if [ -n "$he" ] && [ "$he" -gt 0 ]; then
    ok "edited program: $he hits after adding an unused function"
else
    no "edited program: no hits after adding an unused function (see $OUT/edit.2.txt)"
fi

exit "$bad"

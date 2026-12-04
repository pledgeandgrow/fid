#!/bin/bash
# FC116 (docs/roadmap/compiler-roadmap.md): a counted loop over a Vec
# reached through a struct field keeps its bounds proof across a call to a
# function that writes only its own locals (checks.fd peir_note_vec_safe,
# FID_IROPT_OFF=vsafecall). The workload: bench/game/fides/regexredux.fd,
# find_at's loop over `p.alts` that calls match_at. Before (Dec 4, r15):
# `fid explain` kept 13 checks in match_at and 4 in find_at.
#   FID=build/<new>/fid.exe bash tests/tooling/fc116-regexredux-check.sh
# Run from the repository root (or anywhere: it changes to it). Exit 0 when
# every check passes.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/fc116-check}"
mkdir -p "$OUT"
bad=0
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; bad=$((bad + 1)); }

# the lines of `fn <name>:` in an explain listing
section() {
    awk -v h="fn $2:" 'index($0, h) == 1 { on = 1; print; next } /^fn [A-Za-z_0-9]*:/ { on = 0 } on' "$1"
}
kept() { section "$1" "$2" | grep -c '^ *kept '; }
removed() { section "$1" "$2" | grep -c '^ *removed '; }
kept_bounds() { section "$1" "$2" | grep -c '^ *kept bounds check'; }

RR=bench/game/fides/regexredux.fd
# 1. explain with the call facts (default) and without (vsafecall off). Any
# non-empty FID_IROPT_OFF changes some output against an unset one, so both
# set it (fc116none: a name no pass reads).
FID_IROPT_OFF=fc116none "$FID" explain "$RR" > "$OUT/rr.on.txt" 2> /dev/null
FID_IROPT_OFF=fc116none,vsafecall "$FID" explain "$RR" > "$OUT/rr.off.txt" 2> /dev/null
for fn in match_at find_at; do
    echo "     $fn: vsafecall off: $(removed "$OUT/rr.off.txt" $fn) removed, $(kept "$OUT/rr.off.txt" $fn) kept; on: $(removed "$OUT/rr.on.txt" $fn) removed, $(kept "$OUT/rr.on.txt" $fn) kept"
done
kb_off=$(kept_bounds "$OUT/rr.off.txt" find_at)
kb_on=$(kept_bounds "$OUT/rr.on.txt" find_at)
if [ "$kb_on" -lt "$kb_off" ]; then
    ok "find_at: bounds checks kept $kb_off -> $kb_on (the p.alts loop)"
else
    no "find_at: bounds checks kept $kb_off -> $kb_on: no field-Vec check removed"
fi
if section "$OUT/rr.on.txt" find_at | grep -q 'removed bounds check'; then
    ok "find_at: explain names a removed bounds check"
else
    no "find_at: no 'removed bounds check' line"
fi
# nothing that was removed comes back
for fn in match_at find_at count_matches replace_all; do
    r_off=$(removed "$OUT/rr.off.txt" $fn)
    r_on=$(removed "$OUT/rr.on.txt" $fn)
    if [ "$r_on" -ge "$r_off" ]; then
        ok "$fn: removed $r_off -> $r_on"
    else
        no "$fn: removed $r_off -> $r_on (fewer)"
    fi
done

# 2. the call facts never let a call that replaces the field through
# (test_fc116_vec_field: replace_values stores to value.values) pass
T=tests/bootstrap/test_fc116_vec_field.fd
"$FID" explain "$T" > "$OUT/field.txt" 2> /dev/null
if section "$OUT/field.txt" field_replace_via_call | grep -q 'kept bounds check'; then
    ok "field_replace_via_call keeps its bounds check"
else
    no "field_replace_via_call lost its bounds check"
fi
if section "$OUT/field.txt" field_sum | grep -q 'removed bounds check'; then
    ok "field_sum: bounds check removed"
else
    no "field_sum: bounds check kept"
fi

# 3. native: iropt reports the functions, the program prints the same with
# vsafecall on and off (the full benchmark, n = 500000)
FID_IROPT_STATS=1 FID_IROPT_OFF=fc116none "$FID" emit "$RR" --no-cache -o "$OUT/rr.on.exe" > "$OUT/rr.on.build.txt" 2>&1
FID_IROPT_OFF=fc116none,vsafecall "$FID" emit "$RR" --no-cache -o "$OUT/rr.off.exe" > "$OUT/rr.off.build.txt" 2>&1
nv=$(sed -n 's/^iropt: vsafecall \([0-9]*\) functions.*/\1/p' "$OUT/rr.on.build.txt" | head -1)
if [ -n "$nv" ] && [ "$nv" -gt 0 ]; then
    ok "emit: iropt found $nv functions that keep their callers' Vecs"
else
    no "emit: no 'iropt: vsafecall' line or 0 functions (see $OUT/rr.on.build.txt)"
fi
if [ -x "$OUT/rr.on.exe" ] && [ -x "$OUT/rr.off.exe" ]; then
    t0=$(date +%s%N)
    "$OUT/rr.on.exe" > "$OUT/rr.on.out" 2>&1
    t1=$(date +%s%N)
    "$OUT/rr.off.exe" > "$OUT/rr.off.out" 2>&1
    t2=$(date +%s%N)
    echo "     regexredux native: vsafecall on $(( (t1 - t0) / 1000000 )) ms, off $(( (t2 - t1) / 1000000 )) ms (one run each; time on a quiet machine)"
    if [ -s "$OUT/rr.on.out" ] && cmp -s "$OUT/rr.on.out" "$OUT/rr.off.out"; then
        ok "regexredux output identical with vsafecall on and off: $(head -c 80 "$OUT/rr.on.out")"
    else
        no "regexredux output differs with vsafecall on and off"
    fi
else
    no "regexredux: emit failed (see $OUT/rr.on.build.txt, $OUT/rr.off.build.txt)"
fi
# the suite's copy (n = 200) and its expected value
V=tests/bootstrap/test_verify_bm_regexredux.fd
want=$(sed -n 's|^// \([0-9][0-9]*\)$|\1|p' "$V" | head -1)
if "$FID" emit "$V" --no-cache -o "$OUT/v.exe" > "$OUT/v.build.txt" 2>&1; then
    got=$("$OUT/v.exe" 2>&1 | tr -d '\r')
    if [ "$got" = "$want" ]; then
        ok "test_verify_bm_regexredux prints $want"
    else
        no "test_verify_bm_regexredux printed '$got', expected '$want'"
    fi
else
    no "test_verify_bm_regexredux: emit failed"
fi

exit "$bad"

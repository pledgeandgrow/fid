#!/usr/bin/env bash
# MM72-MM76: exact numeric-bucket ICF, concurrency and deterministic replay.
# Usage: bash tests/tooling/mm-coalesce-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/coalescing"
mkdir -p "$OUT"
CC="${CC:-zig cc}"
export CC
export FID_VERIFY=1
EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
check_unit() {
    if [ -f "$OUT/$1.out" ] && grep -q '^fold: exact duplicates only$' "$OUT/$1.out" \
        && grep -q '^calls: redirected, different body retained$' "$OUT/$1.out" \
        && grep -q '^DFE: unaddressed copy removed$' "$OUT/$1.out" \
        && grep -q '^address: function reference preserved$' "$OUT/$1.out" \
        && grep -q '^workers: 400$' "$OUT/$1.out"; then
        ok "$1: exact folding, call/address identity, DFE and four workers"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out" 2>/dev/null) $(tail -c 300 "$OUT/$1.err" 2>/dev/null)"
    fi
}

if "$FID" ccompile tests/tooling/mm_coalesce_unit.fd -o "$OUT/unit$EXT" --no-cache > "$OUT/unit-build.log" 2>&1 \
    && [ -s "$OUT/unit$EXT" ]; then
    "$OUT/unit$EXT" > "$OUT/unit-c.out" 2> "$OUT/unit-c.err"
    check_unit unit-c
else
    bad "unit C build: $(tail -c 500 "$OUT/unit-build.log")"
fi
"$FID" run tests/tooling/mm_coalesce_unit.fd > "$OUT/unit-run.out" 2> "$OUT/unit-run.err"
check_unit unit-run

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    if "$FID" emit tests/tooling/mm_coalesce_unit.fd "${extra[@]}" -o "$OUT/unit-$backend$EXT" --no-cache > "$OUT/unit-$backend-build.log" 2>&1 \
        && [ -s "$OUT/unit-$backend$EXT" ]; then
        "$OUT/unit-$backend$EXT" > "$OUT/unit-$backend.out" 2> "$OUT/unit-$backend.err"
        check_unit "unit-$backend"
    else
        bad "unit $backend build: $(tail -c 500 "$OUT/unit-$backend-build.log")"
    fi
done

if "$FID" ccompile tests/tooling/mm_coalesce_unit.fd -o "$OUT/unit-leaks$EXT" --no-cache --leaks > "$OUT/unit-leaks-build.log" 2>&1 \
    && "$OUT/unit-leaks$EXT" > "$OUT/unit-leaks.out" 2> "$OUT/unit-leaks.err"; then
    check_unit unit-leaks
    if grep -q 'fid --leaks: .* block(s), .* bytes' "$OUT/unit-leaks.err" \
        && ! grep -q 'Invalid free\|Invalid memory access' "$OUT/unit-leaks.err"; then
        ok "leak instrumented unit: no invalid free or access"
    else
        bad "leak summary or memory safety: $(tail -c 300 "$OUT/unit-leaks.err")"
    fi
else
    bad "leak instrumented unit: $(tail -c 500 "$OUT/unit-leaks-build.log")"
fi

# Independent processes exercise the same numeric buckets and canonical order.
if [ -s "$OUT/unit$EXT" ]; then
    for n in 1 2 3 4; do
        "$OUT/unit$EXT" > "$OUT/concurrent-$n.out" 2> "$OUT/concurrent-$n.err" &
    done
    wait
    race_ok=1
    for n in 1 2 3 4; do
        cmp -s "$OUT/unit-c.out" "$OUT/concurrent-$n.out" || race_ok=0
    done
    if [ "$race_ok" = 1 ]; then
        ok "four independent processes: identical exact-fold results"
    else
        bad "independent-process coalescing parity"
    fi
fi

SRC=tests/bootstrap/test_midend_icf.fd
"$FID" run "$SRC" > "$OUT/reference.out" 2> "$OUT/reference.err"
for mode in on off repeat; do
    extra=""
    if [ "$mode" = off ]; then extra=icf; fi
    if FID_C_IROPT=1 FID_IROPT_OFF="$extra" "$FID" dump-c "$SRC" --no-cache > "$OUT/$mode.c" 2> "$OUT/$mode.err"; then
        :
    else
        bad "$mode ICF C generation: $(tail -c 400 "$OUT/$mode.err")"
    fi
done
if [ -s "$OUT/on.c" ] && cmp -s "$OUT/on.c" "$OUT/repeat.c"; then
    ok "fresh-process enabled ICF: byte-identical generated C"
else
    bad "enabled ICF generated-C determinism"
fi

for mode in on off; do
    extra=""
    if [ "$mode" = off ]; then extra=icf; fi
    if FID_IROPT_OFF="$extra" "$FID" ccompile "$SRC" --iropt -o "$OUT/program-$mode$EXT" --no-cache > "$OUT/program-$mode-build.log" 2>&1 \
        && "$OUT/program-$mode$EXT" > "$OUT/program-$mode.out" 2> "$OUT/program-$mode.err"; then
        :
    else
        bad "$mode optimized executable: $(tail -c 400 "$OUT/program-$mode-build.log")"
    fi
done
if [ -f "$OUT/program-on.out" ] && cmp -s "$OUT/reference.out" "$OUT/program-on.out" \
    && cmp -s "$OUT/reference.out" "$OUT/program-off.out"; then
    ok "ICF enabled/disabled optimized executables match the interpreter"
else
    bad "ICF runtime output parity"
fi

# ICF intentionally changes generated C, so validation is compared with the
# enabled artifact, never with the disabled pass artifact.
if FID_VALIDATE=1 FID_C_IROPT=1 "$FID" dump-c "$SRC" --no-cache > "$OUT/validated.c" 2> "$OUT/validated.err" \
    && cmp -s "$OUT/on.c" "$OUT/validated.c" \
    && grep -Eq '^tv: [1-9][0-9]* pass results checked, 0 rejected' "$OUT/validated.err"; then
    ok "translation validation: coalescing accepted, output unchanged"
else
    bad "translation validation or rollback gate: $(tail -c 400 "$OUT/validated.err")"
fi

WARM="$OUT/warm-cache-$$"
mkdir -p "$WARM/import"
if FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IROCACHE="$WARM/iropt.bin" FID_IRCACHE_STATS=1 FID_IROCACHE_STATS=1 FID_C_IROPT=1 "$FID" dump-c "$SRC" > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IROCACHE="$WARM/iropt.bin" FID_IRCACHE_STATS=1 FID_IROCACHE_STATS=1 FID_C_IROPT=1 "$FID" dump-c "$SRC" > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IROCACHE="$WARM/iropt.bin" FID_IRCACHE_STATS=1 FID_IROCACHE_STATS=1 FID_C_IROPT=1 "$FID" dump-c "$SRC" > "$WARM/repeat.c" 2> "$WARM/repeat.err"; then
    if cmp -s "$OUT/on.c" "$WARM/cold.c" && cmp -s "$WARM/cold.c" "$WARM/warm.c" \
        && cmp -s "$WARM/cold.c" "$WARM/repeat.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[irocache\] [1-9][0-9]* hits,' "$WARM/warm.err"; then
        ok "warm lowering/iropt caches: deterministic exact-fold replay"
    else
        bad "warm-cache hit evidence or output parity"
    fi
else
    bad "warm-cache build: $(tail -c 400 "$WARM/repeat.err")"
fi

echo "mm-coalesce-check: $fails failure(s)"
[ "$fails" = 0 ]

#!/usr/bin/env bash
# MM42-MM46: owned-enum reads removed from fold without changing IR semantics.
# Usage: bash tests/tooling/mm-inplace-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/inplace"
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
    if [ -f "$OUT/$1.out" ] && grep -q '^fold: payload replaced once$' "$OUT/$1.out" \
        && grep -q '^ids and lookup: unchanged$' "$OUT/$1.out" \
        && grep -q '^metadata: retained$' "$OUT/$1.out" \
        && grep -q '^traps: not folded$' "$OUT/$1.out" \
        && grep -q '^workers: 400$' "$OUT/$1.out"; then
        ok "$1: local rewrite, metadata, traps and four workers"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out" 2>/dev/null) $(tail -c 300 "$OUT/$1.err" 2>/dev/null)"
    fi
}

if "$FID" ccompile tests/tooling/mm_inplace_unit.fd -o "$OUT/unit$EXT" --no-cache > "$OUT/unit-build.log" 2>&1 \
    && [ -s "$OUT/unit$EXT" ]; then
    "$OUT/unit$EXT" > "$OUT/unit-c.out" 2> "$OUT/unit-c.err"
    check_unit unit-c
else
    bad "unit C build: $(tail -c 500 "$OUT/unit-build.log")"
fi
"$FID" run tests/tooling/mm_inplace_unit.fd > "$OUT/unit-run.out" 2> "$OUT/unit-run.err"
check_unit unit-run

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    if "$FID" emit tests/tooling/mm_inplace_unit.fd "${extra[@]}" -o "$OUT/unit-$backend$EXT" --no-cache > "$OUT/unit-$backend-build.log" 2>&1 \
        && [ -s "$OUT/unit-$backend$EXT" ]; then
        "$OUT/unit-$backend$EXT" > "$OUT/unit-$backend.out" 2> "$OUT/unit-$backend.err"
        check_unit "unit-$backend"
    else
        bad "unit $backend build: $(tail -c 500 "$OUT/unit-$backend-build.log")"
    fi
done

# The direct unit is also the allocation/invalid-access gate for independent
# function edits. Compiler-wide memory measurements remain a later MM47 job.
if "$FID" ccompile tests/tooling/mm_inplace_unit.fd -o "$OUT/unit-leaks$EXT" --no-cache --leaks > "$OUT/unit-leaks-build.log" 2>&1 \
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

# C normally skips iropt. FID_C_IROPT makes both representation paths run the
# same fold pass; compare the same source, not artifacts of different programs.
for src in tests/bootstrap/test_opt_fold.fd tests/midend/fold.fd; do
    stem=$(basename "$src" .fd)
    if FID_C_IROPT=1 FID_IROPT_INPLACE=1 "$FID" dump-c "$src" --no-cache > "$OUT/$stem-on.c" 2> "$OUT/$stem-on.err" \
        && FID_C_IROPT=1 FID_IROPT_INPLACE=0 "$FID" dump-c "$src" --no-cache > "$OUT/$stem-off.c" 2> "$OUT/$stem-off.err" \
        && FID_C_IROPT=1 FID_IROPT_INPLACE=1 "$FID" dump-c "$src" --no-cache > "$OUT/$stem-repeat.c" 2> "$OUT/$stem-repeat.err" \
        && cmp -s "$OUT/$stem-on.c" "$OUT/$stem-off.c" \
        && cmp -s "$OUT/$stem-on.c" "$OUT/$stem-repeat.c"; then
        ok "$stem: enabled/fallback/repeated C is byte-identical"
    else
        bad "$stem: in-place output parity or fresh-process determinism"
    fi
done

# Translation validation checks and, if rejected, rolls back each changed fold.
if FID_VALIDATE=1 FID_C_IROPT=1 FID_IROPT_INPLACE=1 "$FID" dump-c tests/midend/fold.fd --no-cache > "$OUT/validated.c" 2> "$OUT/validated.err" \
    && cmp -s "$OUT/fold-on.c" "$OUT/validated.c" \
    && grep -Eq '^tv: [1-9][0-9]* pass results checked, 0 rejected' "$OUT/validated.err"; then
    ok "translation validation: folds accepted, output unchanged"
else
    bad "translation validation or rollback gate: $(tail -c 400 "$OUT/validated.err")"
fi

# Optimized C executables must agree with the reference program, not just with
# each other's generated text.
for mode in 1 0; do
    if FID_IROPT_INPLACE="$mode" "$FID" ccompile tests/bootstrap/test_opt_fold.fd --iropt -o "$OUT/fold-exe-$mode$EXT" --no-cache > "$OUT/fold-exe-$mode-build.log" 2>&1 \
        && "$OUT/fold-exe-$mode$EXT" > "$OUT/fold-exe-$mode.out" 2> "$OUT/fold-exe-$mode.err"; then
        :
    else
        bad "optimized executable mode $mode: $(tail -c 400 "$OUT/fold-exe-$mode-build.log")"
    fi
done
if [ -f "$OUT/fold-exe-1.out" ] && cmp -s "$OUT/fold-exe-1.out" "$OUT/fold-exe-0.out"; then
    ok "optimized C executables: enabled/fallback output identical"
else
    bad "optimized executable output parity"
fi

WARM="$OUT/warm-cache-$$"
mkdir -p "$WARM/import"
if FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IROCACHE="$WARM/iropt.bin" FID_IRCACHE_STATS=1 FID_IROCACHE_STATS=1 FID_C_IROPT=1 FID_IROPT_INPLACE=1 "$FID" dump-c tests/midend/fold.fd > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IROCACHE="$WARM/iropt.bin" FID_IRCACHE_STATS=1 FID_IROCACHE_STATS=1 FID_C_IROPT=1 FID_IROPT_INPLACE=1 "$FID" dump-c tests/midend/fold.fd > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IROCACHE="$WARM/iropt.bin" FID_IRCACHE_STATS=1 FID_IROCACHE_STATS=1 FID_C_IROPT=1 FID_IROPT_INPLACE=0 "$FID" dump-c tests/midend/fold.fd > "$WARM/off.c" 2> "$WARM/off.err"; then
    if cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/off.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[irocache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[irocache\] [1-9][0-9]* hits,' "$WARM/off.err"; then
        ok "warm lowering/iropt caches: enabled/fallback byte-identical replay"
    else
        bad "warm-cache hit evidence or output parity"
    fi
else
    bad "warm-cache build: $(tail -c 400 "$WARM/off.err")"
fi

echo "mm-inplace-check: $fails failure(s)"
[ "$fails" = 0 ]

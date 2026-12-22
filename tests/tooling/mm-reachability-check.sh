#!/usr/bin/env bash
# MM92-MM96: one generated-body edge list and verified ownership-copy removal.
# Usage: bash tests/tooling/mm-reachability-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/reachability"
mkdir -p "$OUT"
CC="${CC:-zig cc}"
export CC
export FID_VERIFY=1
EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if bash tests/tooling/om105-runtime-roots-check.sh > "$OUT/roots.log" 2>&1 \
    && SELFTEST=1 bash tests/tooling/om105-runtime-roots-check.sh > "$OUT/roots-selftest.log" 2>&1; then
    ok "canonical generated-body edges: IR DFE and C liveness; negative self-test"
else
    bad "canonical reachability table: $(tail -c 500 "$OUT/roots.log") $(tail -c 500 "$OUT/roots-selftest.log")"
fi

# LF15 is the existing main-path ownership-copy reduction. Its focused gate
# proves both the optimization and the cases that must retain their counts.
if bash tests/rc_cancel/check.sh "$FID" > "$OUT/rc-cancel.log" 2>&1 \
    && grep -q '^rc_cancel: all passed$' "$OUT/rc-cancel.log"; then
    removed=$(grep -E '^ok    [0-9]+ counts removed in all$' "$OUT/rc-cancel.log" | tail -1)
    ok "ownership-copy reduction: read-only counts removed; moves/mutations retained${removed:+ ($removed)}"
    ok "ownership enabled/disabled: output parity and every block freed"
else
    bad "ownership-copy cancellation: $(tail -c 700 "$OUT/rc-cancel.log")"
fi

SRC=tests/bootstrap/test_vec_builtins.fd
"$FID" run "$SRC" > "$OUT/reference.out" 2> "$OUT/reference.err"
if FID_C_IROPT=1 "$FID" dump-c "$SRC" --no-cache > "$OUT/on.c" 2> "$OUT/on.err" \
    && FID_C_IROPT=1 "$FID" dump-c "$SRC" --no-cache > "$OUT/repeat.c" 2> "$OUT/repeat.err" \
    && cmp -s "$OUT/on.c" "$OUT/repeat.c" \
    && grep -q 'rg_vec_fit(' "$OUT/on.c" && grep -q 'vec_elem_dup(' "$OUT/on.c"; then
    ok "generated Vec bodies: required callees retained; repeated C identical"
else
    bad "generated-body reachability or C determinism: $(tail -c 400 "$OUT/repeat.err")"
fi

if FID_VALIDATE=1 FID_C_IROPT=1 "$FID" dump-c "$SRC" --no-cache > "$OUT/validated.c" 2> "$OUT/validated.err" \
    && cmp -s "$OUT/on.c" "$OUT/validated.c" \
    && grep -Eq '^tv: [1-9][0-9]* pass results checked, 0 rejected' "$OUT/validated.err"; then
    ok "translation validation: optimized generated-body users accepted"
else
    bad "translation validation: $(tail -c 400 "$OUT/validated.err")"
fi

if "$FID" ccompile "$SRC" --iropt -o "$OUT/vec-c$EXT" --no-cache > "$OUT/vec-c-build.log" 2>&1 \
    && "$OUT/vec-c$EXT" > "$OUT/vec-c.out" 2> "$OUT/vec-c.err" \
    && cmp -s "$OUT/reference.out" "$OUT/vec-c.out"; then
    ok "optimized C executable: generated Vec bodies match interpreter"
else
    bad "generated-body C executable: $(tail -c 400 "$OUT/vec-c-build.log")"
fi

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    if "$FID" emit "$SRC" "${extra[@]}" -o "$OUT/vec-$backend$EXT" --no-cache > "$OUT/vec-$backend-build.log" 2>&1 \
        && "$OUT/vec-$backend$EXT" > "$OUT/vec-$backend.out" 2> "$OUT/vec-$backend.err" \
        && cmp -s "$OUT/reference.out" "$OUT/vec-$backend.out"; then
        ok "$backend backend: shared generated-body edges preserve output"
    else
        bad "$backend generated-body build/output: $(tail -c 400 "$OUT/vec-$backend-build.log")"
    fi
done

if "$FID" ccompile "$SRC" --iropt -o "$OUT/vec-leaks$EXT" --no-cache --leaks > "$OUT/vec-leaks-build.log" 2>&1 \
    && "$OUT/vec-leaks$EXT" > "$OUT/vec-leaks.out" 2> "$OUT/vec-leaks.err" \
    && cmp -s "$OUT/reference.out" "$OUT/vec-leaks.out" \
    && grep -q 'fid --leaks: .* block(s), .* bytes' "$OUT/vec-leaks.err" \
    && ! grep -q 'Invalid free\|Invalid memory access' "$OUT/vec-leaks.err"; then
    ok "leak-instrumented generated bodies: no invalid free or access"
else
    bad "generated-body leak gate: $(tail -c 400 "$OUT/vec-leaks.err")"
fi

if [ -s "$OUT/vec-c$EXT" ]; then
    for n in 1 2 3 4; do
        "$OUT/vec-c$EXT" > "$OUT/concurrent-$n.out" 2> "$OUT/concurrent-$n.err" &
    done
    wait
    race_ok=1
    for n in 1 2 3 4; do
        cmp -s "$OUT/reference.out" "$OUT/concurrent-$n.out" || race_ok=0
    done
    if [ "$race_ok" = 1 ]; then
        ok "four concurrent optimized programs: identical ownership/Vec behavior"
    else
        bad "concurrent generated-body/ownership output parity"
    fi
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
        ok "warm lowering/iropt caches: deterministic generated-body replay"
    else
        bad "warm-cache parity or hit evidence"
    fi
else
    bad "warm-cache build: $(tail -c 400 "$WARM/repeat.err")"
fi

echo "mm-reachability-check: $fails failure(s)"
[ "$fails" = 0 ]

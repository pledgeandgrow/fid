#!/usr/bin/env bash
# MM62-MM66: buffer-backed lowered-IR entries and deterministic incremental reuse.
# Usage: bash tests/tooling/mm-incremental-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/incremental"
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
    if [ -f "$OUT/$1.out" ] && grep -q '^backed entry: no owned payload, exact slice copy$' "$OUT/$1.out" \
        && grep -q '^fresh entry: owned payload retained$' "$OUT/$1.out" \
        && grep -q '^invalid slices: rejected$' "$OUT/$1.out" \
        && grep -q '^hash: backed and owned agree$' "$OUT/$1.out" \
        && grep -q '^lookup reader: borrowed, bounded and hit-accounted$' "$OUT/$1.out" \
        && grep -q '^iropt reader: bounded file and owned replay$' "$OUT/$1.out"; then
        ok "$1: backed/owned payload contract"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out" 2>/dev/null) $(tail -c 300 "$OUT/$1.err" 2>/dev/null)"
    fi
}
check_lifecycle() {
    if [ -f "$OUT/$2.out" ] && grep -q "^finish: $1$" "$OUT/$2.out" \
        && grep -q '^schema: current iropt memo version$' "$OUT/$2.out" \
        && grep -q '^reload: real file hit and exact function$' "$OUT/$2.out"; then
        ok "$2: $1, current schema and bounded reload"
    else
        bad "$2: $(tr '\n' ' ' < "$OUT/$2.out" 2>/dev/null) $(tail -c 300 "$OUT/$2.err" 2>/dev/null)"
    fi
}

if "$FID" ccompile tests/tooling/mm_incremental_unit.fd -o "$OUT/unit$EXT" --no-cache > "$OUT/unit-build.log" 2>&1 \
    && [ -s "$OUT/unit$EXT" ]; then
    for mode in 1 0; do
        FID_IRCACHE_BORROW="$mode" "$OUT/unit$EXT" > "$OUT/unit-c-$mode.out" 2> "$OUT/unit-c-$mode.err"
        check_unit "unit-c-$mode"
    done
else
    bad "unit C build: $(tail -c 500 "$OUT/unit-build.log")"
fi
for mode in 1 0; do
    FID_IRCACHE_BORROW="$mode" "$FID" run tests/tooling/mm_incremental_unit.fd > "$OUT/unit-run-$mode.out" 2> "$OUT/unit-run-$mode.err"
    check_unit "unit-run-$mode"
done

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    if "$FID" emit tests/tooling/mm_incremental_unit.fd "${extra[@]}" -o "$OUT/unit-$backend$EXT" --no-cache > "$OUT/unit-$backend-build.log" 2>&1 \
        && [ -s "$OUT/unit-$backend$EXT" ]; then
        for mode in 1 0; do
            FID_IRCACHE_BORROW="$mode" "$OUT/unit-$backend$EXT" > "$OUT/unit-$backend-$mode.out" 2> "$OUT/unit-$backend-$mode.err"
            check_unit "unit-$backend-$mode"
        done
    else
        bad "unit $backend build: $(tail -c 500 "$OUT/unit-$backend-build.log")"
    fi
done

if "$FID" ccompile tests/tooling/mm_incremental_unit.fd -o "$OUT/unit-leaks$EXT" --no-cache --leaks > "$OUT/unit-leaks-build.log" 2>&1 \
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

# A one-shot emit must drop both memo generations before backend code
# generation. A server keeps them. In either mode the just-written file must
# reload and replay an actual bounded IrFunction entry.
LIFE=tests/tooling/mm_imc_lifecycle_unit.fd
if "$FID" ccompile "$LIFE" -o "$OUT/lifecycle$EXT" --no-cache > "$OUT/lifecycle-build.log" 2>&1 \
    && [ -s "$OUT/lifecycle$EXT" ]; then
    FID_IROCACHE="$OUT/lifecycle-c-retained.bin" "$OUT/lifecycle$EXT" > "$OUT/lifecycle-c-retained.out" 2> "$OUT/lifecycle-c-retained.err"
    check_lifecycle "retained in-process memo" lifecycle-c-retained
    FID_IROCACHE="$OUT/lifecycle-c-emit.bin" "$OUT/lifecycle$EXT" emit > "$OUT/lifecycle-c-emit.out" 2> "$OUT/lifecycle-c-emit.err"
    check_lifecycle "released one-shot memo" lifecycle-c-emit
else
    bad "lifecycle unit C build: $(tail -c 500 "$OUT/lifecycle-build.log")"
fi
FID_IROCACHE="$OUT/lifecycle-run.bin" "$FID" run "$LIFE" > "$OUT/lifecycle-run.out" 2> "$OUT/lifecycle-run.err"
check_lifecycle "retained in-process memo" lifecycle-run

extra=("${EARGS[@]}")
if "$FID" emit "$LIFE" "${extra[@]}" -o "$OUT/lifecycle-native$EXT" --no-cache > "$OUT/lifecycle-native-build.log" 2>&1 \
    && [ -s "$OUT/lifecycle-native$EXT" ]; then
    FID_IROCACHE="$OUT/lifecycle-native.bin" "$OUT/lifecycle-native$EXT" emit > "$OUT/lifecycle-native.out" 2> "$OUT/lifecycle-native.err"
    check_lifecycle "released one-shot memo" lifecycle-native
else
    bad "lifecycle unit native build: $(tail -c 500 "$OUT/lifecycle-native-build.log")"
fi
if "$FID" ccompile "$LIFE" -o "$OUT/lifecycle-leaks$EXT" --no-cache --leaks > "$OUT/lifecycle-leaks-build.log" 2>&1 \
    && FID_IROCACHE="$OUT/lifecycle-leaks.bin" "$OUT/lifecycle-leaks$EXT" emit > "$OUT/lifecycle-leaks.out" 2> "$OUT/lifecycle-leaks.err"; then
    check_lifecycle "released one-shot memo" lifecycle-leaks
    if grep -q 'fid --leaks: .* block(s), .* bytes' "$OUT/lifecycle-leaks.err" \
        && ! grep -q 'Invalid free\|Invalid memory access' "$OUT/lifecycle-leaks.err"; then
        ok "one-shot lifecycle leak unit: no invalid free or access"
    else
        bad "one-shot lifecycle leak summary or memory safety: $(tail -c 300 "$OUT/lifecycle-leaks.err")"
    fi
else
    bad "one-shot lifecycle leak unit: $(tail -c 500 "$OUT/lifecycle-leaks-build.log")"
fi

WARM="$OUT/warm"
mkdir -p "$WARM"
PROG="$WARM/prog.fd"
CACHE="$WARM/lowered.bin"
rm -f "$CACHE" "$WARM/cold.bin"
cp tests/tooling/mm_incremental_edit.fd "$PROG"
export FID_ASTCACHE=off
export FID_IMPCACHE=off
if FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && [ -s "$CACHE" ]; then
    cp "$CACHE" "$WARM/cold.bin"
    ok "cold lowering cache written"
else
    bad "cold lowering cache: $(tail -c 400 "$WARM/cold.err")"
fi
if FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 FID_IRCACHE_BORROW=1 "$FID" dump-c "$PROG" > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 FID_IRCACHE_BORROW=1 "$FID" dump-c "$PROG" > "$WARM/repeat.c" 2> "$WARM/repeat.err" \
    && FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 FID_IRCACHE_BORROW=0 "$FID" dump-c "$PROG" > "$WARM/warm-copy.c" 2> "$WARM/warm-copy.err" \
    && FID_IRCACHE=off "$FID" dump-c "$PROG" > "$WARM/off.c" 2> "$WARM/off.err"; then
    if cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/repeat.c" \
        && cmp -s "$WARM/cold.c" "$WARM/warm-copy.c" \
        && cmp -s "$WARM/cold.c" "$WARM/off.c" && cmp -s "$WARM/cold.bin" "$CACHE" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/repeat.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm-copy.err"; then
        ok "cold/warm/repeat/copy-fallback/off: identical C and deterministic cache bytes"
    else
        bad "warm replay parity, cache determinism or hit evidence"
    fi
else
    bad "warm/repeat/off builds: $(tail -c 400 "$WARM/repeat.err")"
fi

# MM53/MM54: isolate the optimizer memo from lowering reuse. A warm run must
# decode real file-backed entries through imc_take, not merely reuse source IR.
OCACHE="$WARM/iropt.bin"
rm -f "$OCACHE"
if FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE=off FID_IROCACHE="$OCACHE" FID_IROCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/iropt-cold.c" 2> "$WARM/iropt-cold.err" \
    && [ -s "$OCACHE" ] \
    && FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE=off FID_IROCACHE="$OCACHE" FID_IROCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/iropt-warm.c" 2> "$WARM/iropt-warm.err" \
    && FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE=off FID_IROCACHE="$OCACHE" FID_IROCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/iropt-repeat.c" 2> "$WARM/iropt-repeat.err" \
    && FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE=off FID_IROCACHE=off "$FID" dump-c "$PROG" > "$WARM/iropt-off.c" 2> "$WARM/iropt-off.err"; then
    if cmp -s "$WARM/iropt-cold.c" "$WARM/iropt-warm.c" \
        && cmp -s "$WARM/iropt-cold.c" "$WARM/iropt-repeat.c" \
        && cmp -s "$WARM/iropt-cold.c" "$WARM/iropt-off.c" \
        && grep -Eq '^\[irocache\] [1-9][0-9]* hits,' "$WARM/iropt-warm.err" \
        && grep -Eq '^\[irocache\] [1-9][0-9]* hits,' "$WARM/iropt-repeat.err"; then
        ok "optimizer memo cold/warm/repeat/off: real hits, byte-identical C"
    else
        bad "optimizer memo replay parity or hit evidence"
    fi
else
    bad "optimizer memo cold/warm builds: $(tail -c 400 "$WARM/iropt-repeat.err")"
fi

# A synthetic spawn/task name is a ConstStr but fresh lowering does not intern
# it. Replaying every ConstStr used to add the worker name to the module string
# table, root an otherwise unreachable worker and retain the global it reads.
# Compare optimized IR, where that extra reachability is directly visible.
SPROG=tests/tooling/mm_incremental_spawn.fd
SCACHE="$WARM/spawn-ir.bin"
rm -f "$SCACHE"
if FID_MECACHE=off FID_IROCACHE=off FID_IRCACHE="$SCACHE" FID_IRCACHE_STATS=1 "$FID" opt "$SPROG" --pipeline c > "$WARM/spawn-cold.ir" 2> "$WARM/spawn-cold.err" \
    && FID_MECACHE=off FID_IROCACHE=off FID_IRCACHE="$SCACHE" FID_IRCACHE_STATS=1 "$FID" opt "$SPROG" --pipeline c > "$WARM/spawn-warm.ir" 2> "$WARM/spawn-warm.err" \
    && FID_MECACHE=off FID_IROCACHE=off FID_IRCACHE="$SCACHE" FID_IRCACHE_STATS=1 "$FID" opt "$SPROG" --pipeline c > "$WARM/spawn-repeat.ir" 2> "$WARM/spawn-repeat.err" \
    && FID_MECACHE=off FID_IROCACHE=off FID_IRCACHE=off "$FID" opt "$SPROG" --pipeline c > "$WARM/spawn-off.ir" 2> "$WARM/spawn-off.err"; then
    if cmp -s "$WARM/spawn-cold.ir" "$WARM/spawn-warm.ir" \
        && cmp -s "$WARM/spawn-cold.ir" "$WARM/spawn-repeat.ir" \
        && cmp -s "$WARM/spawn-cold.ir" "$WARM/spawn-off.ir" \
        && ! grep -q '^; --- Function: replay_worker ---$' "$WARM/spawn-warm.ir" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/spawn-warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/spawn-repeat.err"; then
        ok "spawn-name replay: exact string side effects and optimized-IR parity"
    else
        bad "spawn-name replay: optimized-IR parity, dead worker or hit evidence"
    fi
else
    bad "spawn-name optimized-IR builds: $(tail -c 400 "$WARM/spawn-repeat.err")"
fi

# Exercise both persistent cache families together, not only in isolation.
# Each warm run must consume real lowered and optimizer entries, and all four
# generated C files must match the cache-off result byte for byte.
SLCACHE="$WARM/spawn-c-lowered.bin"
SOCACHE="$WARM/spawn-c-iropt.bin"
rm -f "$SLCACHE" "$SOCACHE"
if FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE="$SLCACHE" FID_IRCACHE_STATS=1 FID_IROCACHE="$SOCACHE" FID_IROCACHE_STATS=1 "$FID" dump-c "$SPROG" > "$WARM/spawn-c-cold.c" 2> "$WARM/spawn-c-cold.err" \
    && FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE="$SLCACHE" FID_IRCACHE_STATS=1 FID_IROCACHE="$SOCACHE" FID_IROCACHE_STATS=1 "$FID" dump-c "$SPROG" > "$WARM/spawn-c-warm.c" 2> "$WARM/spawn-c-warm.err" \
    && FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE="$SLCACHE" FID_IRCACHE_STATS=1 FID_IROCACHE="$SOCACHE" FID_IROCACHE_STATS=1 "$FID" dump-c "$SPROG" > "$WARM/spawn-c-repeat.c" 2> "$WARM/spawn-c-repeat.err" \
    && FID_C_IROPT=1 FID_MECACHE=off FID_IRCACHE=off FID_IROCACHE=off "$FID" dump-c "$SPROG" > "$WARM/spawn-c-off.c" 2> "$WARM/spawn-c-off.err"; then
    if cmp -s "$WARM/spawn-c-cold.c" "$WARM/spawn-c-warm.c" \
        && cmp -s "$WARM/spawn-c-cold.c" "$WARM/spawn-c-repeat.c" \
        && cmp -s "$WARM/spawn-c-cold.c" "$WARM/spawn-c-off.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/spawn-c-warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/spawn-c-repeat.err" \
        && grep -Eq '^\[irocache\] [1-9][0-9]* hits,' "$WARM/spawn-c-warm.err" \
        && grep -Eq '^\[irocache\] [1-9][0-9]* hits,' "$WARM/spawn-c-repeat.err"; then
        ok "combined lowering+optimizer caches: real hits, cold/warm/repeat/off C identity"
    else
        bad "combined-cache replay parity or lowered/optimizer hit evidence"
    fi
else
    bad "combined-cache C builds: $(tail -c 400 "$WARM/spawn-c-repeat.err")"
fi

# A lowered function value carries GlobalAddr(__fnenv_...) but fresh lowering
# also creates the module global. Replay must recreate that declaration, and
# the resulting C must compile, not merely compare equal to another bad hit.
FNENV=tests/bootstrap/test_fn_value_static_env.fd
FCACHE="$WARM/fnenv.bin"
rm -f "$FCACHE" "$WARM/fnenv-warm$EXT"
if FID_IRCACHE="$FCACHE" FID_IRCACHE_STATS=1 "$FID" dump-c "$FNENV" > "$WARM/fnenv-cold.c" 2> "$WARM/fnenv-cold.err" \
    && FID_IRCACHE="$FCACHE" FID_IRCACHE_STATS=1 FID_IRCACHE_BORROW=1 "$FID" dump-c "$FNENV" > "$WARM/fnenv-warm.c" 2> "$WARM/fnenv-warm.err" \
    && FID_IRCACHE=off "$FID" dump-c "$FNENV" > "$WARM/fnenv-off.c" 2> "$WARM/fnenv-off.err" \
    && FID_IRCACHE="$FCACHE" "$FID" ccompile "$FNENV" -o "$WARM/fnenv-warm$EXT" > "$WARM/fnenv-build.log" 2>&1; then
    "$WARM/fnenv-warm$EXT" > "$WARM/fnenv-run.out" 2> "$WARM/fnenv-run.err"
    awk '/^\/\/ Expected output:/{on=1; next} on && /^\/\/ /{sub(/^\/\/ /, ""); print; next} on{exit}' "$FNENV" > "$WARM/fnenv-expected.out"
    if cmp -s "$WARM/fnenv-cold.c" "$WARM/fnenv-warm.c" \
        && cmp -s "$WARM/fnenv-cold.c" "$WARM/fnenv-off.c" \
        && grep -Fq 'static int64_t _g___fnenv_twice[4] = {0LL, 0LL, 0LL, 0LL};' "$WARM/fnenv-warm.c" \
        && grep -Fq 'static int64_t _g___fnenv_inc[4] = {0LL, 0LL, 0LL, 0LL};' "$WARM/fnenv-warm.c" \
        && grep -Fq 'static int64_t _g___fnenv_greet[4] = {0LL, 0LL, 0LL, 0LL};' "$WARM/fnenv-warm.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/fnenv-warm.err" \
        && cmp -s "$WARM/fnenv-expected.out" "$WARM/fnenv-run.out"; then
        ok "function-environment replay: declarations, warm C build and output"
    else
        bad "function-environment replay declaration/parity/output"
    fi
else
    bad "function-environment warm C build: $(tail -c 500 "$WARM/fnenv-build.log")"
fi

sed -i 's/return x \* 3; *\/\/ MM-INCREMENTAL-EDIT/return x * 4;  \/\/ MM-INCREMENTAL-EDIT/' "$PROG"
if FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/edit.c" 2> "$WARM/edit.err" \
    && FID_IRCACHE=off "$FID" dump-c "$PROG" > "$WARM/edit-off.c" 2> "$WARM/edit-off.err"; then
    if cmp -s "$WARM/edit.c" "$WARM/edit-off.c" && ! cmp -s "$WARM/off.c" "$WARM/edit.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/edit.err"; then
        ok "one-body edit: unrelated hits retained, fresh/cached C identical"
    else
        bad "one-body edit reuse or output parity: $(tail -c 300 "$WARM/edit.err")"
    fi
else
    bad "one-body edit build: $(tail -c 400 "$WARM/edit.err")"
fi

# Restore the original program and a valid artifact for every corruption case.
cp tests/tooling/mm_incremental_edit.fd "$PROG"
FID_IRCACHE=off "$FID" dump-c "$PROG" > "$WARM/base.c" 2> "$WARM/base.err"
for kind in magic version provenance payload truncated; do
    cp "$WARM/cold.bin" "$CACHE"
    python3 - "$CACHE" "$kind" <<'PY'
import sys
p, kind = sys.argv[1:]
d = bytearray(open(p, 'rb').read())
if kind == 'magic':
    d[0] ^= 1
elif kind == 'version':
    d[8] ^= 1
elif kind == 'provenance':
    d[16] ^= 1
elif kind == 'payload':
    d[len(d) // 2] ^= 1
else:
    d = d[:40]
open(p, 'wb').write(d)
PY
    if FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/$kind.c" 2> "$WARM/$kind.err" \
        && cmp -s "$WARM/base.c" "$WARM/$kind.c"; then
        ok "$kind cache damage: safe source fallback, identical C"
    else
        bad "$kind cache damage: $(tail -c 400 "$WARM/$kind.err")"
    fi
done

echo "mm-incremental-check: $fails failure(s)"
[ "$fails" = 0 ]

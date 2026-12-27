#!/usr/bin/env bash
# MM21-MM30: temporary compiler arenas, retained-result safety and cache parity.
# Usage: bash tests/tooling/mm-arena-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/arena"
mkdir -p "$OUT"
CC="${CC:-zig cc}"
export CC
# MM25: every applicable compiler path runs with IR verification enabled.
export FID_VERIFY=1
EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
fails=0
RACE_RUNS="${MM_RACE_RUNS:-8}"
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

# The runtime primitive gate covers ordinary allocation fallback, nested-window
# refusal, retained strings/vectors and all 321 marks on C, interpreter and emit.
if TMPDIR="$OUT/runtime" bash tests/tooling/fn-arena-check.sh "$FID" > "$OUT/runtime.log" 2>&1; then
    ok "runtime windows: C/interpreter/native fallback and retained results"
else
    bad "runtime window gate: $(tail -c 700 "$OUT/runtime.log")"
fi

# Marks and their nested counts belong to each worker heap. Exercise scoped
# vector churn and raw temporary allocations concurrently, then the fallback.
THREAD=tests/tooling/mm_arena_thread.fd
if "$FID" ccompile "$THREAD" -o "$OUT/thread$EXT" --no-cache > "$OUT/thread-build.log" 2>&1; then
    thread_ok=1
    for run in $(seq 1 "$RACE_RUNS"); do
        "$OUT/thread$EXT" > "$OUT/thread.out" 2> "$OUT/thread.err" || thread_ok=0
        grep -Eq '^workers: 800\r?$' "$OUT/thread.out" || thread_ok=0
    done
    if [ "$thread_ok" = 1 ]; then
        ok "concurrent scoped marks: four workers, $RACE_RUNS process runs"
    else
        bad "concurrent scoped marks: $(tail -c 300 "$OUT/thread.err")"
    fi
else
    bad "concurrent scoped-mark build: $(tail -c 500 "$OUT/thread-build.log")"
fi
if "$FID" run "$THREAD" > "$OUT/thread-run.out" 2> "$OUT/thread-run.err" \
    && grep -Eq '^workers: 800\r?$' "$OUT/thread-run.out"; then
    ok "concurrent scoped marks: interpreter fallback"
else
    bad "concurrent interpreter fallback: $(tail -c 300 "$OUT/thread-run.err")"
fi

# Native register allocation is the current phase integration. The compiler
# process opens the windows; the emitted program itself needs no arena support.
# FC8: code generation workers use the ordinary allocator, so the windows are
# there only without them (FID_NAT_PAR=0).
if [ -n "$EXT" ]; then EARGS=(--nat); else EARGS=(--target x86_64-linux); fi
for src in tests/bootstrap/hello.fd tests/bootstrap/test_vec_builtins.fd tests/selfhost/test_mono.fd; do
    stem=$(basename "$src" .fd)
    if FID_NAT_PAR=0 FID_FN_ARENA=0 "$FID" emit "$src" "${EARGS[@]}" --time -o "$OUT/$stem-off$EXT" > "$OUT/$stem-off.out" 2> "$OUT/$stem-off.err" \
        && FID_NAT_PAR=0 FID_FN_ARENA=1 "$FID" emit "$src" "${EARGS[@]}" --time -o "$OUT/$stem-on$EXT" > "$OUT/$stem-on.out" 2> "$OUT/$stem-on.err"; then
        far=$(grep -a '^\[time\] fn arenas:' "$OUT/$stem-on.err" | tr -d '\r' | head -1)
        nw=$(echo "$far" | sed -n 's/.*fn arenas: \([0-9][0-9]*\) windows.*/\1/p')
        miss=$(echo "$far" | sed -n 's/.* \([0-9][0-9]*\) not back at their mark.*/\1/p')
        if cmp -s "$OUT/$stem-off$EXT" "$OUT/$stem-on$EXT" \
            && [ -n "$nw" ] && [ "$nw" -gt 0 ] && [ "$miss" = 0 ] \
            && ! grep -aq '^\[time\] fn arenas:' "$OUT/$stem-off.err"; then
            ok "$stem native allocation: $nw windows, no missed restore, byte-identical executable"
        else
            bad "$stem native allocation parity/report: '$far'"
        fi
    else
        err="$OUT/$stem-on.err"
        if [ ! -f "$err" ]; then err="$OUT/$stem-off.err"; fi
        bad "$stem native allocation build: $(tail -c 500 "$err")"
    fi
done

# MM28: one lowered-IR/import artifact set must replay with the allocator mode
# changed. Arena addresses and marks are process-local and never cache keys.
WARM="$OUT/warm-cache-$$"
mkdir -p "$WARM/import"
if FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_FN_ARENA=1 "$FID" dump-c tests/selfhost/test_mono.fd --time > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_FN_ARENA=1 "$FID" dump-c tests/selfhost/test_mono.fd --time > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_FN_ARENA=0 "$FID" dump-c tests/selfhost/test_mono.fd --time > "$WARM/off.c" 2> "$WARM/off.err"; then
    far=$(grep -a '^\[time\] fn arenas:' "$WARM/cold.err" | tr -d '\r' | head -1)
    nw=$(echo "$far" | sed -n 's/.*fn arenas: \([0-9][0-9]*\) windows.*/\1/p')
    miss=$(echo "$far" | sed -n 's/.* \([0-9][0-9]*\) not back at their mark.*/\1/p')
    if cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/off.c" \
        && [ -n "$nw" ] && [ "$nw" -gt 0 ] && [ "$miss" = 0 ] \
        && ! grep -aq '^\[time\] fn arenas:' "$WARM/off.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/off.err" \
        && grep -Eq 'import cache: [1-9][0-9]* hit\(s\), 0 parsed' "$WARM/off.err"; then
        ok "mono keys and warm import/IR caches: $nw arena windows, on/on/off replay, byte-identical C"
    else
        bad "arena warm-cache hit evidence or output parity"
    fi
else
    bad "arena warm-cache build: $(tail -c 500 "$WARM/off.err")"
fi

# The hold block is closed by the fixture. Compare retained allocations instead
# of requiring unrelated lexer/compiler imports to have zero residual blocks.
if "$FID" ccompile tests/tooling/fn_arena_unit.fd -o "$OUT/leaks$EXT" --no-cache --leaks > "$OUT/leaks-build.log" 2>&1; then
    FID_FN_ARENA=1 "$OUT/leaks$EXT" > "$OUT/leaks-on.out" 2> "$OUT/leaks-on.err"
    on_rc=$?
    FID_FN_ARENA=0 "$OUT/leaks$EXT" > "$OUT/leaks-off.out" 2> "$OUT/leaks-off.err"
    off_rc=$?
    if [ "$on_rc" = 0 ] && [ "$off_rc" = 0 ] && python3 - "$OUT/leaks-on.err" "$OUT/leaks-off.err" <<'PY'
import re, sys
rows = []
for path in sys.argv[1:]:
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"fid --leaks: ([0-9]+) block\(s\), ([0-9]+) bytes", text)
    if not m:
        print("missing leak summary:", path, file=sys.stderr)
        raise SystemExit(1)
    rows.append(tuple(map(int, m.groups())))
print("arena retained blocks/bytes, on vs off:", rows)
raise SystemExit(0 if rows[0][0] <= rows[1][0] and rows[0][1] <= rows[1][1] else 1)
PY
    then ok "C leak delta: arena windows do not increase retained memory"; else bad "arena C leak delta regressed"; fi
else
    bad "arena leak build: $(tail -c 500 "$OUT/leaks-build.log")"
fi

echo "mm-arena-check: $fails failure(s)"
[ "$fails" = 0 ]

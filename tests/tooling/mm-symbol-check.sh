#!/usr/bin/env bash
# MM1-MM10: canonical compiler strings, ownership, races and determinism.
# Usage: bash tests/tooling/mm-symbol-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/symbols"
mkdir -p "$OUT"
CC="${CC:-zig cc}"
export CC
# MM5: every applicable compiler path runs with IR verification enabled.
export FID_VERIFY=1
EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
run_c() {
    # name, executable, extra environment is supplied by the caller
    "$2" > "$OUT/$1.out" 2> "$OUT/$1.err"
    echo $? > "$OUT/$1.rc"
}
check_unit() {
    # name, expected pointer line
    if [ "$(cat "$OUT/$1.rc")" = 0 ] && grep -q "^$2$" "$OUT/$1.out" \
        && grep -q '^bytes and NUL: preserved$' "$OUT/$1.out" \
        && grep -q '^requests: 8$' "$OUT/$1.out"; then
        ok "$1: bytes, NUL, pointer/fallback and counters"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out") $(tail -c 200 "$OUT/$1.err")"
    fi
}
check_race() {
    if [ "$(cat "$OUT/$1.rc")" = 0 ] && grep -q '^workers: 800$' "$OUT/$1.out" \
        && grep -q '^requests: 3200$' "$OUT/$1.out" \
        && grep -q '^static results: checked$' "$OUT/$1.out"; then
        ok "$1: four workers and exact atomic counters"
    else
        bad "$1: exit $(cat "$OUT/$1.rc"), $(tr '\n' ' ' < "$OUT/$1.out") $(tail -c 200 "$OUT/$1.err")"
    fi
}
build_c() {
    # source stem, extra arguments
    local stem="$1"
    shift
    if "$FID" ccompile "tests/tooling/$stem.fd" -o "$OUT/$stem$EXT" --no-cache "$@" > "$OUT/$stem-build.log" 2>&1 \
        && [ -s "$OUT/$stem$EXT" ]; then
        return 0
    fi
    bad "$stem C build: $(tail -c 500 "$OUT/$stem-build.log")"
    return 1
}

if build_c mm_symbol_unit; then
    FID_STR_INTERN_STATS=1 FID_STR_INTERN=1 run_c unit-on "$OUT/mm_symbol_unit$EXT"
    check_unit unit-on 'canonical pointers: yes'
    FID_STR_INTERN_STATS=1 FID_STR_INTERN=0 run_c unit-off "$OUT/mm_symbol_unit$EXT"
    check_unit unit-off 'canonical pointers: runtime fallback or disabled'
fi
if build_c mm_symbol_race; then
    FID_STR_INTERN_STATS=1 run_c race-c "$OUT/mm_symbol_race$EXT"
    check_race race-c
fi

FID_STR_INTERN_STATS=1 "$FID" run tests/tooling/mm_symbol_unit.fd > "$OUT/unit-run.out" 2> "$OUT/unit-run.err"
echo $? > "$OUT/unit-run.rc"
check_unit unit-run 'canonical pointers: runtime fallback or disabled'
FID_STR_INTERN_STATS=1 "$FID" run tests/tooling/mm_symbol_race.fd > "$OUT/race-run.out" 2> "$OUT/race-run.err"
echo $? > "$OUT/race-run.rc"
check_race race-run

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
if "$FID" emit tests/tooling/mm_symbol_unit.fd "${EARGS[@]}" -o "$OUT/unit-native$EXT" --no-cache > "$OUT/unit-native-build.log" 2>&1 \
    && [ -s "$OUT/unit-native$EXT" ]; then
    FID_STR_INTERN_STATS=1 run_c unit-native "$OUT/unit-native$EXT"
    check_unit unit-native 'canonical pointers: runtime fallback or disabled'
else
    bad "native unit build: $(tail -c 500 "$OUT/unit-native-build.log")"
fi
if "$FID" emit tests/tooling/mm_symbol_race.fd "${EARGS[@]}" -o "$OUT/race-native$EXT" --no-cache > "$OUT/race-native-build.log" 2>&1 \
    && [ -s "$OUT/race-native$EXT" ]; then
    FID_STR_INTERN_STATS=1 run_c race-native "$OUT/race-native$EXT"
    check_race race-native
else
    bad "native race build: $(tail -c 500 "$OUT/race-native-build.log")"
fi

# Windows has two native backends. The default above covers pe_ir; --nat covers
# the machine layer's pert_intern_str ordinary-string fallback as well.
if [ -n "$EXT" ]; then
    for stem in mm_symbol_unit mm_symbol_race; do
        if "$FID" emit "tests/tooling/$stem.fd" --nat -o "$OUT/$stem-nat$EXT" --no-cache > "$OUT/$stem-nat-build.log" 2>&1 \
            && [ -s "$OUT/$stem-nat$EXT" ]; then
            FID_STR_INTERN_STATS=1 run_c "$stem-nat" "$OUT/$stem-nat$EXT"
            if [ "$stem" = mm_symbol_unit ]; then
                check_unit "$stem-nat" 'canonical pointers: runtime fallback or disabled'
            else
                check_race "$stem-nat"
            fi
        else
            bad "$stem --nat build: $(tail -c 500 "$OUT/$stem-nat-build.log")"
        fi
    done
fi

# A process-lifetime canonical table may reduce retained blocks, never increase
# them. Existing lexer/test allocations are intentional; this is a delta gate.
if build_c mm_symbol_unit --leaks; then
    FID_STR_INTERN=1 run_c leaks-on "$OUT/mm_symbol_unit$EXT"
    FID_STR_INTERN=0 run_c leaks-off "$OUT/mm_symbol_unit$EXT"
    if python3 - "$OUT/leaks-on.err" "$OUT/leaks-off.err" <<'PY'
import re, sys
rows = []
for path in sys.argv[1:]:
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"fid --leaks: ([0-9]+) block\(s\), ([0-9]+) bytes", text)
    if not m:
        print("missing leak summary:", path, file=sys.stderr)
        raise SystemExit(1)
    rows.append(tuple(map(int, m.groups())))
print("symbol retained blocks/bytes, on vs off:", rows)
raise SystemExit(0 if rows[0][0] <= rows[1][0] and rows[0][1] <= rows[1][1] else 1)
PY
    then ok "C leak delta: interning does not increase retained memory"; else bad "C leak delta regressed"; fi
fi

# Environment switches are process-local representation choices. They must not
# enter artifact bytes, and two fresh processes must agree exactly.
if FID_STR_INTERN=1 "$FID" dump-c tests/bootstrap/hello.fd > "$OUT/deterministic-a.c" 2> "$OUT/deterministic-a.err" \
    && FID_STR_INTERN=1 "$FID" dump-c tests/bootstrap/hello.fd > "$OUT/deterministic-b.c" 2> "$OUT/deterministic-b.err" \
    && FID_STR_INTERN=0 "$FID" dump-c tests/bootstrap/hello.fd > "$OUT/deterministic-off.c" 2> "$OUT/deterministic-off.err" \
    && cmp -s "$OUT/deterministic-a.c" "$OUT/deterministic-b.c" \
    && cmp -s "$OUT/deterministic-a.c" "$OUT/deterministic-off.c"; then
    ok "hello C: repeated processes and on/off are byte-identical"
else
    bad "hello C determinism or on/off output parity"
fi

# MM8: replay the same import and lowered-IR artifacts with canonical storage
# enabled and disabled. Hits prove these are warm-cache runs, not fresh-process
# determinism alone; pointers and process-local representation never enter keys.
WARM="$OUT/warm-cache-$$"
mkdir -p "$WARM/import"
if FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_STR_INTERN=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_STR_INTERN=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_STR_INTERN=0 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/off.c" 2> "$WARM/off.err"; then
    if cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/off.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/off.err" \
        && grep -Eq 'import cache: [1-9][0-9]* hit\(s\), 0 parsed' "$WARM/warm.err" \
        && grep -Eq 'import cache: [1-9][0-9]* hit\(s\), 0 parsed' "$WARM/off.err"; then
        ok "warm import/IR caches: on/on/off replay with byte-identical C"
    else
        bad "warm-cache hit evidence or on/off output parity"
    fi
else
    bad "warm-cache build: $(tail -c 400 "$WARM/off.err")"
fi

echo "mm-symbol-check: $fails failure(s)"
[ "$fails" = 0 ]

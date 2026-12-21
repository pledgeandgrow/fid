#!/usr/bin/env bash
# MM32-MM36: module-local numeric function ids, DFE and deterministic replay.
# Usage: bash tests/tooling/mm-ir-id-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/ir-ids"
mkdir -p "$OUT"
CC="${CC:-zig cc}"
export CC
export FID_VERIFY=1
EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
run_case() { FID_IR_FN_IDS="$3" "$2" > "$OUT/$1.out" 2> "$OUT/$1.err"; echo $? > "$OUT/$1.rc"; }
check_unit() {
    if [ "$(cat "$OUT/$1.rc")" = 0 ] && grep -q '^ids: stable and reversible$' "$OUT/$1.out" \
        && grep -q '^missing ids: rejected$' "$OUT/$1.out" \
        && grep -q '^DFE: removed exactly dead$' "$OUT/$1.out" \
        && grep -q '^rebuilt ids: main=0 p_live=1$' "$OUT/$1.out"; then
        ok "$1: stable ids, DFE and invalidated-index rebuild"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out") $(tail -c 250 "$OUT/$1.err")"
    fi
}
check_race() {
    if [ "$(cat "$OUT/$1.rc")" = 0 ] && grep -q '^workers: 800$' "$OUT/$1.out"; then
        ok "$1: independent module-local ids across four workers"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out") $(tail -c 250 "$OUT/$1.err")"
    fi
}
build_c() {
    local stem="$1"
    shift
    if "$FID" ccompile "tests/tooling/$stem.fd" -o "$OUT/$stem$EXT" --no-cache "$@" > "$OUT/$stem-build.log" 2>&1 \
        && [ -s "$OUT/$stem$EXT" ]; then
        return 0
    fi
    bad "$stem C build: $(tail -c 500 "$OUT/$stem-build.log")"
    return 1
}

if build_c mm_ir_id_unit; then
    run_case unit-c-on "$OUT/mm_ir_id_unit$EXT" 1
    check_unit unit-c-on
    run_case unit-c-off "$OUT/mm_ir_id_unit$EXT" 0
    check_unit unit-c-off
fi
if build_c mm_ir_id_race; then
    run_case race-c-on "$OUT/mm_ir_id_race$EXT" 1
    check_race race-c-on
    run_case race-c-off "$OUT/mm_ir_id_race$EXT" 0
    check_race race-c-off
fi

for mode in 1 0; do
    FID_IR_FN_IDS="$mode" "$FID" run tests/tooling/mm_ir_id_unit.fd > "$OUT/unit-run-$mode.out" 2> "$OUT/unit-run-$mode.err"
    echo $? > "$OUT/unit-run-$mode.rc"
    check_unit "unit-run-$mode"
    FID_IR_FN_IDS="$mode" "$FID" run tests/tooling/mm_ir_id_race.fd > "$OUT/race-run-$mode.out" 2> "$OUT/race-run-$mode.err"
    echo $? > "$OUT/race-run-$mode.rc"
    check_race "race-run-$mode"
done

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    for stem in mm_ir_id_unit mm_ir_id_race; do
        if "$FID" emit "tests/tooling/$stem.fd" "${extra[@]}" -o "$OUT/$stem-$backend$EXT" --no-cache > "$OUT/$stem-$backend-build.log" 2>&1 \
            && [ -s "$OUT/$stem-$backend$EXT" ]; then
            for mode in 1 0; do
                run_case "$stem-$backend-$mode" "$OUT/$stem-$backend$EXT" "$mode"
                if [ "$stem" = mm_ir_id_unit ]; then check_unit "$stem-$backend-$mode"; else check_race "$stem-$backend-$mode"; fi
            done
        else
            bad "$stem $backend build: $(tail -c 500 "$OUT/$stem-$backend-build.log")"
        fi
    done
done

# Numeric membership must not retain more than the former string set.
if build_c mm_ir_id_unit --leaks; then
    run_case leaks-on "$OUT/mm_ir_id_unit$EXT" 1
    run_case leaks-off "$OUT/mm_ir_id_unit$EXT" 0
    if python3 - "$OUT/leaks-on.err" "$OUT/leaks-off.err" <<'PY'
import re, sys
rows = []
for path in sys.argv[1:]:
    text = open(path, encoding="utf-8", errors="replace").read()
    if "Invalid free" in text or "Invalid memory access" in text:
        raise SystemExit(1)
    m = re.search(r"fid --leaks: ([0-9]+) block\(s\), ([0-9]+) bytes", text)
    if not m:
        print("missing leak summary:", path, file=sys.stderr)
        raise SystemExit(1)
    rows.append(tuple(map(int, m.groups())))
print("numeric function ids retained blocks/bytes, on vs off:", rows)
raise SystemExit(0 if rows[0][0] <= rows[1][0] and rows[0][1] <= rows[1][1] else 1)
PY
    then ok "C leak delta: numeric ids do not increase retained memory"; else bad "C leak delta or memory safety regressed"; fi
fi

# Process-local positions never cross the artifact boundary. Fresh processes,
# the fallback and warm cache replay must all produce identical bytes.
if FID_IR_FN_IDS=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$OUT/deterministic-a.c" 2> "$OUT/deterministic-a.err" \
    && FID_IR_FN_IDS=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$OUT/deterministic-b.c" 2> "$OUT/deterministic-b.err" \
    && FID_IR_FN_IDS=0 "$FID" dump-c tests/selfhost/test_mono.fd > "$OUT/deterministic-off.c" 2> "$OUT/deterministic-off.err" \
    && cmp -s "$OUT/deterministic-a.c" "$OUT/deterministic-b.c" \
    && cmp -s "$OUT/deterministic-a.c" "$OUT/deterministic-off.c"; then
    ok "mono C: repeated processes and numeric/string fallback are byte-identical"
else
    bad "fresh-process determinism or numeric/string output parity"
fi

WARM="$OUT/warm-cache-$$"
mkdir -p "$WARM/import"
if FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_IR_FN_IDS=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_IR_FN_IDS=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_IR_FN_IDS=0 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/off.c" 2> "$WARM/off.err"; then
    if cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/off.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/off.err"; then
        ok "warm IR cache: on/on/off replay with byte-identical C"
    else
        bad "warm-cache hit evidence or numeric/string output parity"
    fi
else
    bad "warm-cache build: $(tail -c 400 "$WARM/off.err")"
fi

echo "mm-ir-id-check: $fails failure(s)"
[ "$fails" = 0 ]

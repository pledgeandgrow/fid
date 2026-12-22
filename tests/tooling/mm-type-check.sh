#!/usr/bin/env bash
# MM11-MM20: structural IR types and compact monomorphization identities.
# Usage: bash tests/tooling/mm-type-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/types"
mkdir -p "$OUT"
CC="${CC:-zig cc}"
export CC
# MM15: every applicable compiler path runs with IR verification enabled.
export FID_VERIFY=1
EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
fails=0
RACE_RUNS="${MM_RACE_RUNS:-25}"
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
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
run_case() { "$2" > "$OUT/$1.out" 2> "$OUT/$1.err"; echo $? > "$OUT/$1.rc"; }
check_type_unit() {
    if [ "$(cat "$OUT/$1.rc")" = 0 ] && grep -q '^structural keys: stable$' "$OUT/$1.out" \
        && grep -q '^cache replay: canonical$' "$OUT/$1.out" \
        && grep -q '^all IR variants: unique and repeatable$' "$OUT/$1.out" \
        && grep -q '^types: 6 unique, 33 hits$' "$OUT/$1.out"; then
        ok "$1: structural identity, direct cache replay and stable ids"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out") $(tail -c 200 "$OUT/$1.err")"
    fi
}
check_type_off() {
    if [ "$(cat "$OUT/$1.rc")" = 0 ] && grep -q '^structural keys: stable$' "$OUT/$1.out" \
        && grep -q '^cache replay: canonical$' "$OUT/$1.out" \
        && grep -q '^types: 0 unique, 0 hits$' "$OUT/$1.out"; then
        ok "$1: disabled structural-table fallback preserves results"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out") $(tail -c 200 "$OUT/$1.err")"
    fi
}
check_mono_unit() {
    local seen='numeric seen: compact'
    local names='mono keys: 3 names, 2 repeats'
    if [ "$2" = off ]; then
        seen='numeric seen: string fallback'
        names='mono keys: 0 names, 0 repeats'
    fi
    if [ "$(cat "$OUT/$1.rc")" = 0 ] && grep -q '^function name: id__Vec__Item$' "$OUT/$1.out" \
        && grep -q '^method name: Box__make__i64$' "$OUT/$1.out" \
        && grep -q '^structural keys: distinct and repeatable$' "$OUT/$1.out" \
        && grep -q '^all AST variants: unique and repeatable$' "$OUT/$1.out" \
        && grep -q "^$seen$" "$OUT/$1.out" \
        && grep -q '^legacy collision: still deduplicated$' "$OUT/$1.out" \
        && grep -q "^$names$" "$OUT/$1.err"; then
        ok "$1: full structural keys, compact ids and legacy-name parity"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out") $(tail -c 250 "$OUT/$1.err")"
    fi
}
check_race() {
    local kind="$1"
    local name="$2"
    if [ "$(cat "$OUT/$name.rc")" != 0 ] || ! grep -q '^workers: 800$' "$OUT/$name.out"; then
        bad "$name: $(tr '\n' ' ' < "$OUT/$name.out") $(tail -c 200 "$OUT/$name.err")"
        return
    fi
    if [ "$kind" = type ]; then
        if grep -q '^unique types: nonzero$' "$OUT/$name.out" && grep -q '^repeated lookups: nonzero$' "$OUT/$name.out"; then
            ok "$name: concurrent structural canonicalization"
        else bad "$name: missing type-table evidence"; fi
    else
        if grep -q '^instance names: nonzero$' "$OUT/$name.out" && grep -q '^repeated registrations: nonzero$' "$OUT/$name.out"; then
            ok "$name: concurrent instance registration and numeric seen ids"
        else bad "$name: missing mono-table evidence"; fi
    fi
}
check_race_off() {
    local kind="$1"
    local name="$2"
    local first='unique types: fallback'
    local second='repeated lookups: fallback'
    if [ "$kind" = mono ]; then
        first='instance names: fallback'
        second='repeated registrations: fallback'
    fi
    if [ "$(cat "$OUT/$name.rc")" = 0 ] && grep -q '^workers: 800$' "$OUT/$name.out" \
        && grep -q "^$first$" "$OUT/$name.out" \
        && grep -q "^$second$" "$OUT/$name.out"; then
        ok "$name: disabled-mode ownership and results preserved"
    else
        bad "$name: $(tr '\n' ' ' < "$OUT/$name.out") $(tail -c 200 "$OUT/$name.err")"
    fi
}

if build_c mm_type_unit; then
    FID_TYPE_INTERN=1 run_case type-c-on "$OUT/mm_type_unit$EXT"
    check_type_unit type-c-on
    FID_TYPE_INTERN=0 run_case type-c-off "$OUT/mm_type_unit$EXT"
    check_type_off type-c-off
fi
if build_c mm_mono_unit; then
    FID_TYPE_INTERN=1 FID_FN_ARENA=1 run_case mono-c-on "$OUT/mm_mono_unit$EXT"
    check_mono_unit mono-c-on on
    if grep -Eq '^mono key arenas: [1-9][0-9]* windows, 0 missed$' "$OUT/mono-c-on.err"; then
        ok "mono-c-on arena: structural-key windows used and restored"
    else
        bad "mono-c-on arena: $(tail -c 250 "$OUT/mono-c-on.err")"
    fi
    FID_TYPE_INTERN=0 FID_FN_ARENA=0 run_case mono-c-off "$OUT/mm_mono_unit$EXT"
    check_mono_unit mono-c-off off
fi
if build_c mm_type_race; then
    for i in $(seq 1 "$RACE_RUNS"); do
        FID_TYPE_INTERN=1 run_case "type-race-c-$i" "$OUT/mm_type_race$EXT"
        check_race type "type-race-c-$i"
    done
    FID_TYPE_INTERN=0 run_case type-race-c-off "$OUT/mm_type_race$EXT"
    check_race_off type type-race-c-off
fi
if build_c mm_mono_race; then
    for i in $(seq 1 "$RACE_RUNS"); do
        FID_TYPE_INTERN=1 FID_FN_ARENA=1 run_case "mono-race-c-$i" "$OUT/mm_mono_race$EXT"
        check_race mono "mono-race-c-$i"
        # Exercise the shared FNA state with arenas genuinely enabled; merely
        # compiling this spawned call graph does not detect runtime corruption.
        if ! grep -Eq '^mono race arenas: [1-9][0-9]* windows, 0 missed$' "$OUT/mono-race-c-$i.err"; then
            bad "mono-race-c-$i: enabled arena evidence: $(tail -c 200 "$OUT/mono-race-c-$i.err")"
        fi
    done
    FID_TYPE_INTERN=0 run_case mono-race-c-off "$OUT/mm_mono_race$EXT"
    check_race_off mono mono-race-c-off
fi

for stem in mm_type_unit mm_mono_unit mm_type_race mm_mono_race; do
    FID_TYPE_INTERN=1 "$FID" run "tests/tooling/$stem.fd" > "$OUT/$stem-run.out" 2> "$OUT/$stem-run.err"
    echo $? > "$OUT/$stem-run.rc"
    case "$stem" in
        mm_type_unit) check_type_unit "$stem-run" ;;
        mm_mono_unit) check_mono_unit "$stem-run" on ;;
        mm_type_race) check_race type "$stem-run" ;;
        mm_mono_race) check_race mono "$stem-run" ;;
    esac
done

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for stem in mm_type_unit mm_mono_unit mm_type_race mm_mono_race; do
    if "$FID" emit "tests/tooling/$stem.fd" "${EARGS[@]}" -o "$OUT/$stem-native$EXT" --no-cache > "$OUT/$stem-native-build.log" 2>&1 \
        && [ -s "$OUT/$stem-native$EXT" ]; then
        run_case "$stem-native" "$OUT/$stem-native$EXT"
        case "$stem" in
            mm_type_unit) check_type_unit "$stem-native" ;;
            mm_mono_unit) check_mono_unit "$stem-native" on ;;
            mm_type_race) check_race type "$stem-native" ;;
            mm_mono_race) check_race mono "$stem-native" ;;
        esac
    else
        bad "$stem native build: $(tail -c 500 "$OUT/$stem-native-build.log")"
    fi
done

# Windows also has the --nat machine layer. Exercise its ordinary-string
# fallback together with the structural type/mono tables and concurrent access.
if [ -n "$EXT" ]; then
    for stem in mm_type_unit mm_mono_unit mm_type_race mm_mono_race; do
        if "$FID" emit "tests/tooling/$stem.fd" --nat -o "$OUT/$stem-nat$EXT" --no-cache > "$OUT/$stem-nat-build.log" 2>&1 \
            && [ -s "$OUT/$stem-nat$EXT" ]; then
            FID_TYPE_INTERN=1 run_case "$stem-nat" "$OUT/$stem-nat$EXT"
            case "$stem" in
                mm_type_unit) check_type_unit "$stem-nat" ;;
                mm_mono_unit) check_mono_unit "$stem-nat" on ;;
                mm_type_race) check_race type "$stem-nat" ;;
                mm_mono_race) check_race mono "$stem-nat" ;;
            esac
        else
            bad "$stem --nat build: $(tail -c 500 "$OUT/$stem-nat-build.log")"
        fi
    done
fi

# Table shutdown is part of each fixture. Compare retained memory with the
# mechanism on and off rather than requiring unrelated lexer/AST allocations
# to disappear.
for kind in type mono; do
    if build_c "mm_${kind}_unit" --leaks; then
        FID_TYPE_INTERN=1 run_case "$kind-leaks-on" "$OUT/mm_${kind}_unit$EXT"
        FID_TYPE_INTERN=0 run_case "$kind-leaks-off" "$OUT/mm_${kind}_unit$EXT"
        if python3 - "$kind" "$OUT/$kind-leaks-on.err" "$OUT/$kind-leaks-off.err" <<'PY'
import re, sys
rows = []
for path in sys.argv[2:]:
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"fid --leaks: ([0-9]+) block\(s\), ([0-9]+) bytes", text)
    if not m:
        print("missing leak summary:", path, file=sys.stderr)
        raise SystemExit(1)
    rows.append(tuple(map(int, m.groups())))
print(sys.argv[1], "retained blocks/bytes, on vs off:", rows)
raise SystemExit(0 if rows[0][0] <= rows[1][0] and rows[0][1] <= rows[1][1] else 1)
PY
        then ok "$kind C leak delta: canonical tables do not increase retained memory"; else bad "$kind C leak delta regressed"; fi
    fi
done

# Full structural keys remain content, while process-local integer ids never
# cross the serialization boundary. Fresh-process and disabled-mode C agree.
if FID_TYPE_INTERN=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$OUT/deterministic-a.c" 2> "$OUT/deterministic-a.err" \
    && FID_TYPE_INTERN=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$OUT/deterministic-b.c" 2> "$OUT/deterministic-b.err" \
    && FID_TYPE_INTERN=0 "$FID" dump-c tests/selfhost/test_mono.fd > "$OUT/deterministic-off.c" 2> "$OUT/deterministic-off.err" \
    && cmp -s "$OUT/deterministic-a.c" "$OUT/deterministic-b.c" \
    && cmp -s "$OUT/deterministic-a.c" "$OUT/deterministic-off.c"; then
    ok "mono C: repeated processes and on/off are byte-identical"
else
    bad "mono C determinism or on/off output parity"
fi

# MM18: warm import and lowered-IR replay must depend on structural content,
# never process-local numeric ids or tree addresses. Run on/on/off against one
# artifact set and require actual cache hits as well as fresh-process parity.
WARM="$OUT/warm-cache-$$"
mkdir -p "$WARM/import"
if FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_TYPE_INTERN=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_TYPE_INTERN=1 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IMPCACHE_DIR="$WARM/import" FID_IRCACHE="$WARM/lowered.bin" FID_IRCACHE_STATS=1 FID_TYPE_INTERN=0 "$FID" dump-c tests/selfhost/test_mono.fd > "$WARM/off.c" 2> "$WARM/off.err"; then
    if cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/off.c" \
        && cmp -s "$OUT/deterministic-a.c" "$WARM/off.c" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/off.err" \
        && grep -Eq 'import cache: [1-9][0-9]* hit\(s\), 0 parsed' "$WARM/warm.err" \
        && grep -Eq 'import cache: [1-9][0-9]* hit\(s\), 0 parsed' "$WARM/off.err"; then
        ok "warm import/IR caches: structural replay on/on/off, byte-identical C"
    else
        bad "warm-cache hit evidence or structural on/off output parity"
    fi
else
    bad "warm-cache build: $(tail -c 400 "$WARM/off.err")"
fi

echo "mm-type-check: $fails failure(s)"
[ "$fails" = 0 ]

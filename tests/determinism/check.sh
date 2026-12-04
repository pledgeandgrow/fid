#!/usr/bin/env bash
# AI64 (aiml-roadmap): the same output bytes everywhere. Runs each program
# of tests/determinism (walks_map.fd excepted: it is a fixture of
# scripts/determinism-check.sh, not a program to compare) RUNS times
# (default 3) with FIDES_DETERMINISTIC=1 and without it, and requires:
#   - the same stdout on every run of a program, in each mode;
#   - with EMIT=1, the same stdout from `fid run`, a `fid ccompile` build
#     and a `fid emit` build, in each mode;
#   - no "...: false" line (each program checks an agreement of its own);
#   - with FIDES_DETERMINISTIC=1, every "<label> <sha256>" line equal to
#     the line of that label in tests/determinism/expected-hashes.txt: the
#     hashes another system must print too (cross-system comparison).
# Without the switch the hashes may differ between systems (the C
# library's exp and log), so only the run-to-run and backend checks apply.
#
# Usage:
#   FID=<fid> bash tests/determinism/check.sh
#   RUNS=5 EMIT=1 FID=release/fid.exe bash tests/determinism/check.sh
#   UPDATE=1 ...   rewrite expected-hashes.txt from this system's `run`
#                  output (record it, then compare on the other systems)
# Exits 0 when everything matches.
set -u
cd "$(dirname "$0")/../.."
FID="${FID:-release/fid.exe}"
RUNS="${RUNS:-3}"
EMIT="${EMIT:-0}"
UPDATE="${UPDATE:-0}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-ai64-determinism}"
mkdir -p "$OUT"
export FID_HOME="${FID_HOME:-$(pwd)}"
DIR=tests/determinism
EXPECTED="$DIR/expected-hashes.txt"
PROGS="${PROGS:-sampler_mlp par_reduce hashmap_output seeded_shuffle}"
EXE=""
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe" ;;
esac
fail=0
ok()  { echo "  ok    $*"; }
bad() { echo "  FAIL  $*"; fail=1; }

# run_one <mode on|off> <cmd...>: the command's stdout, CRs removed
run_one() {
    local mode="$1"; shift
    if [ "$mode" = on ]; then
        FIDES_DETERMINISTIC=1 "$@" 2>/dev/null | tr -d '\r'
    else
        env -u FIDES_DETERMINISTIC "$@" 2>/dev/null | tr -d '\r'
    fi
}

# build <prog> <backend>: the executable's path, or "" when the build failed
build() {
    local p="$1" b="$2" exe="$OUT/$1_$2$EXE"
    if "$FID" "$b" "$DIR/$p.fd" -o "$exe" > "$OUT/${p}_$b.log" 2>&1 && [ -f "$exe" ]; then
        echo "$exe"
    else
        echo ""
    fi
}

[ "$UPDATE" = 1 ] && {
    echo "# AI64: what tests/determinism's programs print under FIDES_DETERMINISTIC=1"
    echo "# (tests/determinism/check.sh compares every \"<label> <sha256>\" line)."
    echo "# Recorded $(date +%Y-%m-%d) with $FID run on $(uname -s 2>/dev/null) $(uname -m 2>/dev/null)."
} > "$OUT/expected.new"

for p in $PROGS; do
    echo "== $p"
    backends="run"
    [ "$EMIT" = 1 ] && backends="run ccompile emit"
    for mode in on off; do
        ref=""
        for b in $backends; do
            cmd=("$FID" run "$DIR/$p.fd")
            if [ "$b" != run ]; then
                exe="$(build "$p" "$b")"
                if [ -z "$exe" ]; then
                    bad "$p $b build failed ($OUT/${p}_$b.log)"
                    continue
                fi
                cmd=("$exe")
            fi
            first=""
            r=1
            while [ "$r" -le "$RUNS" ]; do
                run_one "$mode" "${cmd[@]}" > "$OUT/$p.$mode.$b.$r.txt"
                if [ ! -s "$OUT/$p.$mode.$b.$r.txt" ]; then
                    bad "$p $b (det $mode) run $r printed nothing"
                elif [ -z "$first" ]; then
                    first="$OUT/$p.$mode.$b.$r.txt"
                elif ! cmp -s "$first" "$OUT/$p.$mode.$b.$r.txt"; then
                    bad "$p $b (det $mode) run $r differs from run 1"
                    diff "$first" "$OUT/$p.$mode.$b.$r.txt" | head -6 | sed 's/^/        /'
                fi
                r=$((r + 1))
            done
            [ -z "$first" ] && continue
            if grep -q ": false" "$first"; then
                bad "$p $b (det $mode): $(grep ': false' "$first" | head -1)"
            fi
            if [ -z "$ref" ]; then
                ref="$first"
                ok "$p $b (det $mode): $RUNS runs identical"
            elif cmp -s "$ref" "$first"; then
                ok "$p $b (det $mode): $RUNS runs identical, the same as run"
            else
                bad "$p $b (det $mode) differs from run"
                diff "$ref" "$first" | head -6 | sed 's/^/        /'
            fi
        done
        if [ "$mode" = on ] && [ -n "$ref" ]; then
            # the "<label> <64 hex digits>" lines against the recorded ones
            grep -E '^[a-z_]+ [0-9a-f]{64}$' "$ref" > "$OUT/$p.hashes" || true
            if [ "$UPDATE" = 1 ]; then
                cat "$OUT/$p.hashes" >> "$OUT/expected.new"
                continue
            fi
            if [ ! -s "$OUT/$p.hashes" ]; then
                bad "$p printed no hash line"
            fi
            while read -r label hash; do
                want="$(grep -E "^$label " "$EXPECTED" 2>/dev/null | awk '{print $2}')"
                if [ -z "$want" ]; then
                    bad "$p: no recorded hash for $label in $EXPECTED (UPDATE=1 records it)"
                elif [ "$want" = "$hash" ]; then
                    ok "$p: $label matches the recorded hash"
                else
                    bad "$p: $label $hash, recorded $want"
                fi
            done < "$OUT/$p.hashes"
        fi
    done
done

if [ "$UPDATE" = 1 ]; then
    cp "$OUT/expected.new" "$EXPECTED"
    echo "wrote $EXPECTED"
fi
if [ $fail = 0 ]; then
    echo "determinism (AI64): ok ($OUT)"
else
    echo "determinism (AI64): FAILED ($OUT)"
fi
exit $fail

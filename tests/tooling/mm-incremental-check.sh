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
        && grep -q '^hash: backed and owned agree$' "$OUT/$1.out"; then
        ok "$1: backed/owned payload contract"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out" 2>/dev/null) $(tail -c 300 "$OUT/$1.err" 2>/dev/null)"
    fi
}

if "$FID" ccompile tests/tooling/mm_incremental_unit.fd -o "$OUT/unit$EXT" --no-cache > "$OUT/unit-build.log" 2>&1 \
    && [ -s "$OUT/unit$EXT" ]; then
    "$OUT/unit$EXT" > "$OUT/unit-c.out" 2> "$OUT/unit-c.err"
    check_unit unit-c
else
    bad "unit C build: $(tail -c 500 "$OUT/unit-build.log")"
fi
"$FID" run tests/tooling/mm_incremental_unit.fd > "$OUT/unit-run.out" 2> "$OUT/unit-run.err"
check_unit unit-run

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    if "$FID" emit tests/tooling/mm_incremental_unit.fd "${extra[@]}" -o "$OUT/unit-$backend$EXT" --no-cache > "$OUT/unit-$backend-build.log" 2>&1 \
        && [ -s "$OUT/unit-$backend$EXT" ]; then
        "$OUT/unit-$backend$EXT" > "$OUT/unit-$backend.out" 2> "$OUT/unit-$backend.err"
        check_unit "unit-$backend"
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

WARM="$OUT/warm"
mkdir -p "$WARM"
PROG="$WARM/prog.fd"
CACHE="$WARM/lowered.bin"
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
if FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_IRCACHE="$CACHE" FID_IRCACHE_STATS=1 "$FID" dump-c "$PROG" > "$WARM/repeat.c" 2> "$WARM/repeat.err" \
    && FID_IRCACHE=off "$FID" dump-c "$PROG" > "$WARM/off.c" 2> "$WARM/off.err"; then
    if cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/repeat.c" \
        && cmp -s "$WARM/cold.c" "$WARM/off.c" && cmp -s "$WARM/cold.bin" "$CACHE" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/warm.err" \
        && grep -Eq '^\[ircache\] [1-9][0-9]* hits,' "$WARM/repeat.err"; then
        ok "cold/warm/repeat/off: identical C and deterministic cache bytes"
    else
        bad "warm replay parity, cache determinism or hit evidence"
    fi
else
    bad "warm/repeat/off builds: $(tail -c 400 "$WARM/repeat.err")"
fi

sed -i 's/return x \* 3; \/\/ MM-INCREMENTAL-EDIT/return x * 4; \/\/ MM-INCREMENTAL-EDIT/' "$PROG"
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

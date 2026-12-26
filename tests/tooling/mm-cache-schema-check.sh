#!/usr/bin/env bash
# MM52-MM56: exact cache schemas, poisoned readers and deterministic replay.
# Usage: bash tests/tooling/mm-cache-schema-check.sh [fid]
set -eu
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
OUT="${MM_OUT:-build/mm-goals}/serialization"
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
    if [ -f "$OUT/$1.out" ] && grep -q '^header: 24-byte little-endian schema$' "$OUT/$1.out" \
        && grep -q '^payload: starts at byte 24$' "$OUT/$1.out" \
        && grep -q '^bounded views: exact, isolated and overflow-safe$' "$OUT/$1.out" \
        && grep -q '^reject: magic, version and provenance$' "$OUT/$1.out" \
        && grep -q '^reject: every truncated header$' "$OUT/$1.out" \
        && grep -q '^deterministic: repeated writes identical$' "$OUT/$1.out" \
        && grep -q '^workers: 400$' "$OUT/$1.out"; then
        ok "$1: exact bytes, rejection, determinism and four workers"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out" 2>/dev/null) $(tail -c 300 "$OUT/$1.err" 2>/dev/null)"
    fi
}
check_ser_index() {
    if [ -f "$OUT/$1.out" ] && grep -q '^layout: 3 entries, 139 canonical bytes$' "$OUT/$1.out" \
        && grep -q '^decode: words, bytes and empty entries stay bounded$' "$OUT/$1.out" \
        && grep -q '^deterministic: repeated writes identical$' "$OUT/$1.out" \
        && grep -q '^reject: provenance, every truncation and malformed descriptors$' "$OUT/$1.out" \
        && grep -q '^checksum: corruption is lazy and isolated to its entry$' "$OUT/$1.out" \
        && grep -q '^missing and overread: poisoned cursors$' "$OUT/$1.out"; then
        ok "$1: lazy descriptors, bounded cursors and corrupt-entry isolation"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out" 2>/dev/null) $(tail -c 300 "$OUT/$1.err" 2>/dev/null)"
    fi
}
check_bytes() {
    if [ -f "$OUT/$1.out" ] && grep -q '^words: compact and plain storage agree at every alignment$' "$OUT/$1.out" \
        && grep -q '^strings: binary data and every word tail round trip$' "$OUT/$1.out" \
        && grep -q '^slices: compact and plain sources preserve exact bytes$' "$OUT/$1.out" \
        && grep -q '^truncation: no partial string is accepted$' "$OUT/$1.out"; then
        ok "$1: compact storage preserves exact wire bytes and rejection"
    else
        bad "$1: $(tr '\n' ' ' < "$OUT/$1.out" 2>/dev/null) $(tail -c 300 "$OUT/$1.err" 2>/dev/null)"
    fi
}

if "$FID" ccompile tests/tooling/mm_cache_schema_unit.fd -o "$OUT/unit$EXT" --no-cache > "$OUT/unit-build.log" 2>&1 \
    && [ -s "$OUT/unit$EXT" ]; then
    "$OUT/unit$EXT" > "$OUT/unit-c.out" 2> "$OUT/unit-c.err"
    check_unit unit-c
else
    bad "unit C build: $(tail -c 500 "$OUT/unit-build.log")"
fi
"$FID" run tests/tooling/mm_cache_schema_unit.fd > "$OUT/unit-run.out" 2> "$OUT/unit-run.err"
check_unit unit-run
"$FID" run tests/tooling/mm_ser_index_unit.fd > "$OUT/ser-index-run.out" 2> "$OUT/ser-index-run.err"
check_ser_index ser-index-run

# Compact byte vectors must be representation-only: compare every alignment
# and string tail against the original bytewise wire format.
if "$FID" ccompile tests/tooling/mm_serialization_bytes_unit.fd -o "$OUT/bytes$EXT" --no-cache > "$OUT/bytes-build.log" 2>&1 \
    && [ -s "$OUT/bytes$EXT" ]; then
    "$OUT/bytes$EXT" > "$OUT/bytes-c.out" 2> "$OUT/bytes-c.err"
    check_bytes bytes-c
else
    bad "compact-byte unit C build: $(tail -c 500 "$OUT/bytes-build.log")"
fi
"$FID" run tests/tooling/mm_serialization_bytes_unit.fd > "$OUT/bytes-run.out" 2> "$OUT/bytes-run.err"
check_bytes bytes-run

EARGS=()
if [ -z "$EXT" ]; then EARGS=(--target x86_64-linux); fi
extra=("${EARGS[@]}")
if "$FID" emit tests/tooling/mm_serialization_bytes_unit.fd "${extra[@]}" -o "$OUT/bytes-native$EXT" --no-cache > "$OUT/bytes-native-build.log" 2>&1 \
    && [ -s "$OUT/bytes-native$EXT" ]; then
    "$OUT/bytes-native$EXT" > "$OUT/bytes-native.out" 2> "$OUT/bytes-native.err"
    check_bytes bytes-native
else
    bad "compact-byte unit native build: $(tail -c 500 "$OUT/bytes-native-build.log")"
fi
if "$FID" ccompile tests/tooling/mm_serialization_bytes_unit.fd -o "$OUT/bytes-leaks$EXT" --no-cache --leaks > "$OUT/bytes-leaks-build.log" 2>&1 \
    && "$OUT/bytes-leaks$EXT" > "$OUT/bytes-leaks.out" 2> "$OUT/bytes-leaks.err"; then
    check_bytes bytes-leaks
    if grep -q 'fid --leaks: .* block(s), .* bytes' "$OUT/bytes-leaks.err" \
        && ! grep -q 'Invalid free\|Invalid memory access' "$OUT/bytes-leaks.err"; then
        ok "compact-byte leak unit: no invalid free or access"
    else
        bad "compact-byte leak summary or memory safety: $(tail -c 300 "$OUT/bytes-leaks.err")"
    fi
else
    bad "compact-byte leak unit: $(tail -c 500 "$OUT/bytes-leaks-build.log")"
fi

for backend in native nat; do
    if [ "$backend" = nat ] && [ -z "$EXT" ]; then continue; fi
    extra=("${EARGS[@]}")
    if [ "$backend" = nat ]; then extra=(--nat); fi
    if "$FID" emit tests/tooling/mm_cache_schema_unit.fd "${extra[@]}" -o "$OUT/unit-$backend$EXT" --no-cache > "$OUT/unit-$backend-build.log" 2>&1 \
        && [ -s "$OUT/unit-$backend$EXT" ]; then
        "$OUT/unit-$backend$EXT" > "$OUT/unit-$backend.out" 2> "$OUT/unit-$backend.err"
        check_unit "unit-$backend"
    else
        bad "unit $backend build: $(tail -c 500 "$OUT/unit-$backend-build.log")"
    fi
done

if "$FID" ccompile tests/tooling/mm_cache_schema_unit.fd -o "$OUT/unit-leaks$EXT" --no-cache --leaks > "$OUT/unit-leaks-build.log" 2>&1 \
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

# Exercise the stdlib and import artifacts through their actual cache paths.
WARM="$OUT/warm"
mkdir -p "$WARM/import" "$WARM/import-good"
# Do not mix cache keys or deliberately truncated artifacts from an earlier
# compiler/run with this cold/warm cycle.
rm -f "$WARM"/import/*.bin "$WARM"/import-good/*.bin \
    "$WARM/stdlib.bin" "$WARM/stdlib.good"
SRC=tests/projects/cb1_impcache/main.fd
if FID_ASTCACHE="$WARM/stdlib.bin" FID_IMPCACHE_DIR="$WARM/import" "$FID" dump-c "$SRC" > "$WARM/cold.c" 2> "$WARM/cold.err" \
    && FID_ASTCACHE="$WARM/stdlib.bin" FID_IMPCACHE_DIR="$WARM/import" "$FID" dump-c "$SRC" > "$WARM/warm.c" 2> "$WARM/warm.err" \
    && FID_ASTCACHE=off FID_IMPCACHE=off "$FID" dump-c "$SRC" > "$WARM/off.c" 2> "$WARM/off.err"; then
    if [ -s "$WARM/stdlib.bin" ] && cmp -s "$WARM/cold.c" "$WARM/warm.c" && cmp -s "$WARM/cold.c" "$WARM/off.c" \
        && grep -Eq 'import cache: [1-9][0-9]* hit\(s\), 0 parsed, 0 saved' "$WARM/warm.err"; then
        ok "stdlib/import cold, warm and off: byte-identical C with cache hits"
    else
        bad "cold/warm/off cache parity or hit evidence: $(tail -c 300 "$WARM/warm.err")"
    fi
else
    bad "initial cache replay: $(tail -c 500 "$WARM/warm.err")"
fi

if [ -s "$WARM/stdlib.bin" ]; then
    cp "$WARM/stdlib.bin" "$WARM/stdlib.good"
    cp "$WARM"/import/*.bin "$WARM/import-good/"
    for kind in magic version provenance truncated; do
        python3 - "$WARM/stdlib.good" "$WARM/stdlib.bin" "$kind" <<'PY'
import sys
src, dst, kind = sys.argv[1:]
d = bytearray(open(src, 'rb').read())
if kind == 'magic':
    d[0] ^= 1
elif kind == 'version':
    d[8] ^= 1
elif kind == 'provenance':
    d[16] ^= 1
else:
    d = d[:16]
open(dst, 'wb').write(d)
PY
        rm -f "$WARM"/import/*.bin
        cp "$WARM"/import-good/*.bin "$WARM/import/"
        python3 - "$WARM/import" "$kind" <<'PY'
import pathlib, sys
root, kind = sys.argv[1:]
for p in pathlib.Path(root).glob('*.bin'):
    d = bytearray(p.read_bytes())
    if kind == 'magic':
        d[0] ^= 1
    elif kind == 'version':
        d[8] ^= 1
    elif kind == 'provenance':
        d[16] ^= 1
    else:
        d = d[:16]
    p.write_bytes(d)
PY
        if FID_ASTCACHE="$WARM/stdlib.bin" FID_IMPCACHE_DIR="$WARM/import" "$FID" dump-c "$SRC" > "$WARM/$kind.c" 2> "$WARM/$kind.err" \
            && cmp -s "$WARM/off.c" "$WARM/$kind.c"; then
            ok "$kind stdlib/import headers rejected; source fallback is byte-identical"
        else
            bad "$kind cache corruption: $(tail -c 400 "$WARM/$kind.err")"
        fi
    done
else
    bad "cache artifacts unavailable for corruption tests"
fi

echo "mm-cache-schema-check: $fails failure(s)"
[ "$fails" = 0 ]

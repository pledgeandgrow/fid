#!/usr/bin/env bash
# FC148: parse real SDL2 and SQLite headers, check the generated bindings,
# and compare SDL_Rect's Fides field offset/size with C's offsetof/sizeof.
# Run from the repository root. CC must name a working C compiler.
# SDL_HEADER and SQLITE_HEADER may select local copies; otherwise pinned
# upstream versions are downloaded once into build/fc148-headers/.
set -u
FID=${FID:-release/fid.exe}
CC=${CC:-}
CACHE=${FC148_HEADER_CACHE:-build/fc148-headers}
SDL_HEADER=${SDL_HEADER:-$CACHE/SDL_rect.h}
SQLITE_HEADER=${SQLITE_HEADER:-$CACHE/sqlite.h.in}
mkdir -p build "$CACHE"
TMP=$(mktemp -d build/fc148.XXXXXX) || exit 1
trap 'rm -rf "$TMP"' EXIT
fail=0

if [ ! -f "$SDL_HEADER" ]; then
    curl -L --fail --silent --show-error \
        https://raw.githubusercontent.com/libsdl-org/SDL/release-2.30.10/include/SDL_rect.h \
        -o "$SDL_HEADER" || exit 1
fi
if [ ! -f "$SQLITE_HEADER" ]; then
    curl -L --fail --silent --show-error \
        https://raw.githubusercontent.com/sqlite/sqlite/version-3.45.1/src/sqlite.h.in \
        -o "$SQLITE_HEADER" || exit 1
fi

for header in "$SDL_HEADER" "$SQLITE_HEADER"; do
    case "$header" in
        *SDL_rect.h) out="$TMP/SDL_rect.fd" ;;
        *) out="$TMP/sqlite.fd" ;;
    esac
    if "$FID" parse-header "$header" -o "$out" > "$TMP/parse.out" 2>&1; then
        echo "ok   parse-header $header"
    else
        echo "FAIL parse-header $header"
        cat "$TMP/parse.out"
        exit 1
    fi
done

cat > "$TMP/layout.fd" <<'EOF'
use SDL_rect;
use sqlite;

fn main() -> i64 {
    println(comptime field_offset(SDL_Rect.w));
    println(comptime struct_size(SDL_Rect));
    println(SQLITE_OK);
    return 0;
}
EOF

if "$FID" check "$TMP/layout.fd" > "$TMP/check.out" 2>&1; then
    echo 'ok   fid check accepts bindings generated from both real headers'
else
    echo 'FAIL fid check rejected the generated real-header bindings'
    cat "$TMP/check.out"
    fail=1
fi

if [ -z "$CC" ]; then
    echo 'FAIL CC is required for the C offsetof/sizeof comparison'
    exit 1
fi
cat > "$TMP/layout.c" <<'EOF'
#include <stddef.h>
#include <stdio.h>
typedef struct SDL_Rect { int x, y, w, h; } SDL_Rect;
int main(void) {
    printf("%zu\n%zu\n0\n", offsetof(SDL_Rect, w), sizeof(SDL_Rect));
    return 0;
}
EOF
# CC intentionally splits into the compiler and its arguments (for example,
# "/path/to/zig.exe cc").
$CC "$TMP/layout.c" -o "$TMP/c-layout.exe" > "$TMP/cc.out" 2>&1 || {
    echo 'FAIL the C offsetof oracle did not compile'
    cat "$TMP/cc.out"
    exit 1
}
"$TMP/c-layout.exe" > "$TMP/c.expected" || exit 1
if CC="$CC" "$FID" ccompile "$TMP/layout.fd" -o "$TMP/fides-layout.exe" > "$TMP/ccompile.out" 2>&1; then
    "$TMP/fides-layout.exe" > "$TMP/fides.actual" || fail=1
else
    echo 'FAIL ccompile of the real-header layout program failed'
    cat "$TMP/ccompile.out"
    fail=1
fi
# The C runtime and Fides use different text line endings on Windows.
tr -d '\r' < "$TMP/c.expected" > "$TMP/c.normalized"
tr -d '\r' < "$TMP/fides.actual" > "$TMP/fides.normalized"
if [ "$fail" -eq 0 ] && cmp -s "$TMP/c.normalized" "$TMP/fides.normalized"; then
    echo 'ok   Fides field_offset/struct_size match C offsetof/sizeof'
else
    echo 'FAIL Fides and C layout results differ'
    echo '--- C ---'
    cat "$TMP/c.expected"
    echo '--- Fides ---'
    cat "$TMP/fides.actual" 2>/dev/null
    fail=1
fi
exit "$fail"

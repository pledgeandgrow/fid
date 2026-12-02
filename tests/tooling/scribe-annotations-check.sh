#!/usr/bin/env bash
# scribe-annotations-check.sh -- `fid doc` keeps the docs of annotated items
# and lists parameters whole (docs/roadmap/compiler-roadmap.md):
#   FC138  a `///` block followed by `@annotation` lines documents the item
#          (it was dropped: 353 stdlib doc blocks; aes_gcm.md's
#          aes_key_expand had no description); the annotations show in the
#          item's signature
#   FC139  parameters are split at top-level commas only (`HashMap<str, i64>`
#          and `fn(i64, i64) -> i64` were cut apart: plc.md published
#          `mem`: `&HashMap<str`), and `@secret key` is the parameter `key`
#          with its annotation beside it, not a name `@secret key`
#
#   FID=release/fid.exe bash tests/tooling/scribe-annotations-check.sh
#   OUT=<dir>   default build/scribe-annotations-check
# Exit status 1 on a failure.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-}"
if [ -z "$FID" ]; then
  if [ -x release/fid.exe ]; then FID=release/fid.exe; else FID=release/fid; fi
fi
OUT="${OUT:-build/scribe-annotations-check}"
mkdir -p "$OUT"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
# has <label> <file> <fixed text>
has() {
    if [ -f "$2" ] && tr -d '\r' < "$2" | grep -qF -- "$3"; then ok "$1"; else bad "$1: no [$3] in $2"; fi
}
hasnt() {
    if [ -f "$2" ] && ! tr -d '\r' < "$2" | grep -qF -- "$3"; then ok "$1"; else bad "$1: [$3] in $2 (or no file)"; fi
}

cat > "$OUT/ann.fd" <<'EOF'
/// doc
@pure
pub fn f(x: i64) -> i64 {
    return x;
}

/// Mixes a key.
@secret
@wrapping @crashfree
pub fn g(@secret key: Vec<i64>, m: HashMap<str, i64>, h: fn(i64, i64) -> i64) -> i64 {
    return 0;
}

/// A record.
@repr(C)
pub struct Rec {
    pub a: i64,
}
EOF
rm -rf "$OUT/md"
"$FID" doc "$OUT/ann.fd" --format markdown --output "$OUT/md" > "$OUT/md.log" 2>&1
md="$OUT/md/ann.md"
# FC138
has "FC138 f keeps its doc" "$md" "doc"
has "FC138 f's signature shows @pure" "$md" "@pure"
has "FC138 g keeps its doc" "$md" "Mixes a key."
has "FC138 g's signature shows its annotations" "$md" "@wrapping @crashfree"
has "FC138 the struct keeps its doc" "$md" "A record."
has "FC138 the struct's signature shows @repr(C)" "$md" "@repr(C)"
# FC139
has "FC139 the map parameter whole" "$md" '- `m`: `HashMap<str, i64>`'
has "FC139 the function parameter whole" "$md" '- `h`: `fn(i64, i64) -> i64`'
has "FC139 the annotated parameter is key" "$md" '- `key`: `Vec<i64>` (`@secret`)'
hasnt "FC139 no parameter named @secret key" "$md" '`@secret key`'
hasnt "FC139 no cut map type" "$md" '`HashMap<str`'

# the stdlib cases the roadmap names
rm -rf "$OUT/aes"
"$FID" doc stdlib/aes_gcm.fd --format markdown --output "$OUT/aes" > "$OUT/aes.log" 2>&1
has "FC138 aes_gcm.md describes aes_key_expand" "$OUT/aes/aes_gcm.md" "Expand a 16-, 24- or 32-byte key"
rm -rf "$OUT/plc"
"$FID" doc stdlib/plc.fd --format markdown --output "$OUT/plc" > "$OUT/plc.log" 2>&1
hasnt "FC139 plc.md has no cut &HashMap<str" "$OUT/plc/plc.md" '`&HashMap<str`'

# HTML: the parameter's annotation beside its name
rm -rf "$OUT/html"
"$FID" doc "$OUT/ann.fd" --output "$OUT/html" > "$OUT/html.log" 2>&1
has "FC139 HTML: key with its annotation" "$OUT/html/ann.html" '<td class="name">key <span class="kind">@secret</span></td>'

if [ "$fails" -ne 0 ]; then echo "scribe-annotations-check: $fails failure(s)"; exit 1; fi
echo "scribe-annotations-check: all passed"

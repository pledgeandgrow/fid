#!/usr/bin/env bash
# OM89: transitive path pacts retain only their reachable APIs and private
# dependencies, while @export remains an explicit library root.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID=${FID:-release/fid-dev.exe}
case "$FID" in /*|?:*) ;; *) FID="$ROOT/$FID" ;; esac
export CC=${CC:-zig cc}
export FID_HOME=${FID_HOME:-$ROOT}
TMP=$(mktemp -d "${TMPDIR:-/tmp}/om89.XXXXXX")
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
has() { if grep -qF -- "$3" "$2"; then ok "$1"; else bad "$1: missing '$3' in $2"; fi; }
hasnt() { if grep -qF -- "$3" "$2"; then bad "$1: unexpected '$3' in $2"; else ok "$1"; fi; }
mkdir -p "$TMP/leaf" "$TMP/mid" "$TMP/app"

cat > "$TMP/leaf/ark.toml" <<'EOF'
[package]
name = "leaf"
version = "0.1.0"
EOF
cat > "$TMP/leaf/lib.fd" <<'EOF'
fn om89_leaf_live_private(x: i64) -> i64 { return x + 1; }
fn om89_leaf_dead_private() -> i64 { return 900; }

@cfg(feature = "boost")
pub fn om89_leaf_value() -> i64 { return om89_leaf_live_private(41); }

pub fn om89_leaf_dead_public() -> i64 { return om89_leaf_dead_private(); }
EOF
cat > "$TMP/mid/ark.toml" <<'EOF'
[package]
name = "mid"
version = "0.1.0"

[dependencies]
leaf = { path = "../leaf" }

[features]
default = ["mid_default"]
mid_default = ["leaf/boost"]
EOF
cat > "$TMP/mid/lib.fd" <<'EOF'
use leaf;
fn om89_mid_live_private() -> i64 { return om89_leaf_value(); }
pub fn om89_mid_value() -> i64 { return om89_mid_live_private(); }
pub fn om89_mid_dead_public() -> i64 { return 901; }
EOF
cat > "$TMP/app/ark.toml" <<'EOF'
[package]
name = "app"
version = "0.1.0"

[dependencies]
mid = { path = "../mid" }
EOF
cat > "$TMP/app/main.fd" <<'EOF'
use mid;
fn main() -> i64 {
    println(om89_mid_value());
    return 0;
}
EOF
cat > "$TMP/app/lib.fd" <<'EOF'
use mid;
fn om89_library_private_live() -> i64 { return om89_mid_value(); }
fn om89_library_private_dead() -> i64 { return 902; }

@export
fn om89_package_api() -> i64 { return om89_library_private_live(); }
EOF

if (cd "$TMP/app" && "$FID" ark install > install.log 2>&1); then
    ok "local app -> mid -> leaf installation"
else
    bad "ark install failed"
    tail -20 "$TMP/app/install.log"
fi
has "transitive leaf/boost in .features" "$TMP/app/ark_modules/.features" 'leaf = ["boost"]'
has "mid's default feature in .features" "$TMP/app/ark_modules/.features" 'mid = ["default", "mid_default"]'
has "transitive leaf/boost in ark.lock" "$TMP/app/ark.lock" 'features = ["boost"]'
has "mid's resolved features in ark.lock" "$TMP/app/ark.lock" 'features = ["default", "mid_default"]'

if (cd "$TMP/app" && "$FID" dump-c main.fd > app.c 2> dump.err); then
    has "used transitive feature API emitted" "$TMP/app/app.c" 'om89_leaf_value'
    has "used leaf private helper emitted" "$TMP/app/app.c" 'om89_leaf_live_private'
    has "used mid private helper emitted" "$TMP/app/app.c" 'om89_mid_live_private'
    hasnt "dead public leaf API pruned" "$TMP/app/app.c" 'om89_leaf_dead_public'
    hasnt "dead private leaf helper pruned" "$TMP/app/app.c" 'om89_leaf_dead_private'
    hasnt "dead public mid API pruned" "$TMP/app/app.c" 'om89_mid_dead_public'
else
    bad "multi-package dump-c failed"
    tail -20 "$TMP/app/dump.err"
fi
if (cd "$TMP/app" && "$FID" ccompile main.fd --cc-opt 2 -o app.exe > compile.log 2>&1); then
    out=$(cd "$TMP/app" && ./app.exe 2>&1); rc=$?
    if [ "$rc" = 0 ] && [ "$out" = 42 ]; then
        ok "multi-package executable prints 42 through propagated leaf/boost"
    else
        bad "multi-package executable: rc=$rc output='$out'"
    fi
else
    bad "multi-package ccompile failed"
    tail -20 "$TMP/app/compile.log"
fi

if (cd "$TMP/app" && "$FID" ccompile lib.fd --lib -o om89lib > lib.log 2>&1); then
    libc=$(ls "$TMP/app"/om89lib*.c 2>/dev/null | head -1)
    if [ -n "$libc" ]; then
        has "explicit package export retained" "$libc" 'om89_package_api'
        has "export's private dependency retained" "$libc" 'om89_library_private_live'
        hasnt "unreferenced library private function pruned" "$libc" 'om89_library_private_dead'
        hasnt "unreferenced package public API pruned from library" "$libc" 'om89_leaf_dead_public'
    else
        bad "library C file not found"
    fi
else
    bad "package library ccompile failed"
    tail -20 "$TMP/app/lib.log"
fi

if [ "$fails" = 0 ]; then
    echo "om89-package-pruning-check: PASS"
    exit 0
fi
echo "om89-package-pruning-check: $fails FAILED"
exit 1

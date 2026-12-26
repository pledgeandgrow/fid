#!/usr/bin/env bash
# XT63: exercise the OpenBSD/NetBSD native build -> target run -> compare
# handoff with a stand-in compiler. No BSD execution is claimed by this test.
set -euo pipefail
cd "$(dirname "$0")/../.."
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/fid" <<'EOF'
#!/usr/bin/env bash
case "$1" in
    run) printf 'Hello, Fides!\n'; exit 0 ;;
    emit)
        out=''; prev=''
        for arg in "$@"; do
            [ "$prev" = -o ] && out="$arg"
            prev="$arg"
        done
        printf '#!/usr/bin/env bash\nprintf "Hello, Fides!\\n"\n' > "$out"
        chmod +x "$out"
        exit 0 ;;
esac
exit 1
EOF
chmod +x "$TMP/fid"

for target in x86_64-openbsd aarch64-openbsd x86_64-netbsd aarch64-netbsd; do
    out="$TMP/$target"
    dir="$out-native"
    NATIVE=1 BUILD_ONLY=1 JOBS=1 FID="$TMP/fid" OUT="$out" \
        bash scripts/cross-test.sh "$target" tests/bootstrap/hello.fd > "$TMP/$target-build.log"
    grep -q "1 built only" "$TMP/$target-build.log"
    grep -q "^$target binaries built only" "$TMP/$target-build.log"
    bash "$dir/run-all.sh"
    NATIVE=1 COMPARE_ONLY=1 JOBS=1 FID="$TMP/fid" OUT="$out" \
        bash scripts/cross-test.sh "$target" tests/bootstrap/hello.fd > "$TMP/$target-compare.log"
    grep -q "$target: 1 passed, 0 failed" "$TMP/$target-compare.log"
    printf 'ok %s native build/run/compare handoff\n' "$target"
done
printf '%s\n' 'xt63 BSD cross-suite driver check passed (stand-in binaries; no BSD VM run)'

#!/usr/bin/env bash
# BG507: an imported module's multiline literals survive both parsing and an
# on-disk import-cache round trip without losing or doubling the LF.
#   FID=release/fid.exe bash tests/tooling/bg507-import-literal-check.sh
set -u
FID=${FID:-release/fid.exe}
TMP=$(mktemp -d)
mkdir -p "$TMP/cache"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/want" <<'EOF'
3 97 10 98
3 97 10 98
3 49 10 98
ok
EOF
fail=0
for run in miss hit; do
    FID_IMPCACHE_DIR="$TMP/cache" "$FID" run tests/bootstrap/test_bg507_import_literal.fd > "$TMP/$run.out" 2> "$TMP/$run.err"
    rc=$?
    if [ "$rc" -ne 0 ]; then
        echo "FAIL import-cache $run exited $rc"
        fail=1
    elif ! diff -u "$TMP/want" <(tr -d '\r' < "$TMP/$run.out"); then
        echo "FAIL import-cache $run changed a multiline literal"
        fail=1
    else
        echo "ok   import-cache $run preserves LF"
    fi
done
# `run` is quiet about the compiler's cache statistics; `check` reports them.
FID_IMPCACHE_DIR="$TMP/cache" "$FID" check tests/bootstrap/test_bg507_import_literal.fd > "$TMP/check.out" 2>&1
if ! grep -q '1 hit(s)' "$TMP/check.out"; then
    echo "FAIL the warmed import cache did not report a hit"
    fail=1
fi
if [ "$fail" -ne 0 ]; then
    cat "$TMP/miss.err" "$TMP/hit.err" "$TMP/check.out"
fi
exit "$fail"

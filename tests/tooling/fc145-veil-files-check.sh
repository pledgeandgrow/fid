#!/usr/bin/env bash
# FC145: veil reports each user source file separately, excludes the standard
# library, and --fail-under returns 1 when their combined coverage is partial.
#   FID=release/fid.exe bash tests/tooling/fc145-veil-files-check.sh
# Run from the repository root.
set -u
FID=${FID:-release/fid.exe}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
fail=0

cat > "$TMP/helper.fd" <<'EOF'
pub fn used(x: i64) -> i64 {
    return x + 1;
}

pub fn never_called(x: i64) -> i64 {
    return x - 1;
}
EOF
cat > "$TMP/main.fd" <<'EOF'
use helper;

fn local_never_called() -> i64 {
    return 9;
}

fn main() -> i64 {
    println(helper::used(4));
    return 0;
}
EOF

"$FID" veil "$TMP/main.fd" --files --output "$TMP/cov" > "$TMP/files.out" 2>&1
rc=$?
if [ "$rc" -eq 0 ]; then
    echo "ok   per-file coverage exits 0 without a threshold"
else
    echo "FAIL per-file coverage exited $rc"
    fail=1
fi
for name in main.fd helper.fd; do
    if grep -qF "$name" "$TMP/files.out"; then
        echo "ok   $name has a per-file row"
    else
        echo "FAIL $name is absent from the per-file report"
        fail=1
    fi
done
if grep -qE '(^|[/\\])(core|slice|vec)\.fd([[:space:]]|$)' "$TMP/files.out"; then
    echo "FAIL the per-file report contains a standard-library module"
    fail=1
else
    echo "ok   standard-library modules are excluded"
fi
if [ -f "$TMP/cov/coverage.txt" ] && grep -qF 'Per-File Coverage' "$TMP/cov/coverage.txt"; then
    echo "ok   the text report contains the per-file table"
else
    echo "FAIL coverage.txt has no per-file table"
    fail=1
fi

"$FID" veil "$TMP/main.fd" --fail-under 100 --output "$TMP/under" > "$TMP/under.out" 2>&1
rc=$?
if [ "$rc" -eq 1 ]; then
    echo "ok   partial coverage under a 100% threshold exits 1"
else
    echo "FAIL --fail-under 100 exited $rc, want 1"
    fail=1
fi
if grep -qF 'FAIL: line coverage of your files is under 100%' "$TMP/under.out"; then
    echo "ok   the threshold failure is explained"
else
    echo "FAIL the threshold failure has no diagnostic"
    fail=1
fi

if [ "$fail" -ne 0 ]; then
    echo '--- per-file output ---'
    cat "$TMP/files.out"
    echo '--- threshold output ---'
    cat "$TMP/under.out"
fi
exit "$fail"

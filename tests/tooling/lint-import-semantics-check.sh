#!/usr/bin/env bash
# CN89: unused-import lint recognizes semantic item uses, without accepting
# an import merely because a method with the same bare name was called.
# Run from the repository root:
#   FID=release/fid.exe bash tests/tooling/lint-import-semantics-check.sh

FID=${FID:-release/fid.exe}
FIX=tests/tooling/lint_import_semantics
fail=0
pass=0

ok() {
    echo "ok   $1"
    pass=$((pass + 1))
}

bad() {
    echo "FAIL $1"
    fail=$((fail + 1))
}

lint() {
    "$FID" lint "$1" --perf 2>&1 | tr -d '\r'
}

positive() {
    local file=$1
    local out
    out=$(lint "$FIX/$file.fd")
    if echo "$out" | grep -q "^warning: unused import: 'semantic_def'"; then
        bad "$file: semantic_def is used"
        echo "$out" | grep '^warning:\|^error' | sed 's/^/     /'
    elif echo "$out" | grep -q '^error'; then
        bad "$file: lint has no errors"
        echo "$out" | grep '^error' | sed 's/^/     /'
    else
        ok "$file: semantic_def is used"
    fi
}

negative() {
    local file=$1
    local out
    out=$(lint "$FIX/$file.fd")
    local count
    count=$(echo "$out" | grep -c "^warning: unused import: 'semantic_def'")
    if [ "$count" = 1 ] && ! echo "$out" | grep -q '^error'; then
        ok "$file: semantic_def remains unused"
    else
        bad "$file: exactly one unused semantic_def warning"
        echo "$out" | grep '^warning:\|^error' | sed 's/^/     /'
    fi
}

positive method
positive generic_method
positive type
positive generic_type
positive constant
positive static_method
positive enum_pattern
negative unused
negative local_method

out=$(lint stdlib/os.fd)
if echo "$out" | grep -q "^warning: unused import: 'typed_strings'"; then
    bad "stdlib/os.fd: ShellString type and raw method count as typed_strings uses"
elif echo "$out" | grep -q '^error'; then
    bad "stdlib/os.fd: lint has no errors"
    echo "$out" | grep '^error' | sed 's/^/     /'
else
    ok "stdlib/os.fd: no typed_strings false positive"
fi

echo "lint-import-semantics-check: $pass passed, $fail failed"
[ "$fail" = 0 ]

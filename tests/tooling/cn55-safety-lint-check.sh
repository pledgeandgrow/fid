#!/usr/bin/env bash
# cn55-safety-lint-check.sh — CN55: an `unsafe` block without a
# `// SAFETY:` comment (on its line or in the comment lines right above it)
# is a lint error: `fid lint` names its line and exits 1. One with the
# comment, or `unsafe` in a string or a comment, is not.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-$(mktemp -d 2>/dev/null || echo build/cn55-safety-lint-check)}"
mkdir -p "$OUT"
bad=0
fail() { echo "FAIL  $1"; bad=$((bad + 1)); }
ok() { echo "ok    $1"; }

[ -x "$FID" ] || { echo "cn55-safety-lint-check: no compiler at $FID (set FID)"; exit 2; }

cat > "$OUT/bare.fd" <<'EOF'
fn main() -> i64 {
    var x: i64 = 1;
    unsafe {
        x = x + 1;
    }
    println(int_to_str(x));
    return 0;
}
EOF

cat > "$OUT/justified.fd" <<'EOF'
/// An @unsafe annotation alone on its line opens no block.
@unsafe
fn raw_word(a: i64) -> i64 {
    return a;
}

fn main() -> i64 {
    var x: i64 = 1;
    // SAFETY: nothing raw happens here; the block is for the check
    unsafe {
        x = x + 1;
    }
    println("unsafe { in a string");
    // an `unsafe {` in a comment
    // SAFETY: raw_word only returns its argument
    unsafe {
        x = raw_word(x);
    }
    println(int_to_str(x));
    return 0;
}
EOF

"$FID" lint "$OUT/bare.fd" > "$OUT/bare.out" 2>&1
rc=$?
if [ "$rc" -ne 0 ] && grep -q 'error: line 3: an `unsafe` block without a `// SAFETY:` comment' "$OUT/bare.out"; then
  ok "an unsafe block without SAFETY: is a lint error (exit $rc)"
else
  fail "bare unsafe: exit $rc, $(head -3 "$OUT/bare.out" | tr '\n' ' ')"
fi

"$FID" lint "$OUT/justified.fd" > "$OUT/justified.out" 2>&1
rc=$?
if [ "$rc" -eq 0 ] && ! grep -q 'SAFETY:` comment' "$OUT/justified.out"; then
  ok "a justified block, an @unsafe annotation on its own line, and unsafe in strings and comments, pass"
else
  fail "justified: exit $rc, $(head -3 "$OUT/justified.out" | tr '\n' ' ')"
fi

if [ "$bad" -eq 0 ]; then
  echo "cn55-safety-lint-check: all passed"
  exit 0
fi
echo "cn55-safety-lint-check: $bad failed"
exit 1

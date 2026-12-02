#!/usr/bin/env bash
# cn56-qualify-check.sh — CN56: `fid qualify` says QUALIFIED for a program
# that passes every check, reaches no `unsafe` code outside the stdlib and
# has no lint warning, and NOT_QUALIFIED with each reason otherwise.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-$(mktemp -d 2>/dev/null || echo build/cn56-qualify-check)}"
mkdir -p "$OUT"
bad=0
fail() { echo "FAIL  $1"; bad=$((bad + 1)); }
ok() { echo "ok    $1"; }

[ -x "$FID" ] || { echo "cn56-qualify-check: no compiler at $FID (set FID)"; exit 2; }

cat > "$OUT/clean.fd" <<'EOF'
@no-recursion
fn add(a: i64, b: i64) -> i64 {
    return a + b;
}

fn main() -> i64 {
    println(int_to_str(add(2, 3)));
    return 0;
}
EOF

cat > "$OUT/unsafe.fd" <<'EOF'
fn main() -> i64 {
    var x: i64 = 4;
    // SAFETY: a raw read of a local's own address, for the check only
    unsafe {
        x = x + 1;
    }
    println(int_to_str(x));
    return 0;
}
EOF

cat > "$OUT/broken.fd" <<'EOF'
@no-recursion
fn f(n: i64) -> i64 {
    if n == 0 {
        return 0;
    }
    return f(n - 1);
}

fn main() -> i64 {
    println(int_to_str(f(3)));
    return 0;
}
EOF

# 1. A clean program is QUALIFIED, in the JSON and on stderr.
"$FID" qualify "$OUT/clean.fd" > "$OUT/clean.json" 2> "$OUT/clean.err"
if grep -q '"qualification": "QUALIFIED"' "$OUT/clean.json" && grep -q '^QUALIFIED' "$OUT/clean.err"; then
  ok "a clean program is QUALIFIED"
else
  fail "clean program: $(grep -o '"qualification": "[A-Z_]*"' "$OUT/clean.json") / $(head -3 "$OUT/clean.err" | tr '\n' ' ')"
fi
grep -q "not a certificate" "$OUT/clean.json" || fail "the JSON does not say it is not a certificate"

# 2. An unsafe block in the program: NOT_QUALIFIED, naming the site.
"$FID" qualify "$OUT/unsafe.fd" > "$OUT/unsafe.json" 2> "$OUT/unsafe.err"
if grep -q '"qualification": "NOT_QUALIFIED"' "$OUT/unsafe.json" && grep -q 'unsafe code reached: .*unsafe.fd:4: unsafe block' "$OUT/unsafe.json"; then
  ok "unsafe code is a reason, with its line"
else
  fail "unsafe program: $(grep -o '"failed": \[[^]]*' "$OUT/unsafe.json" | head -c 300)"
fi

# 3. A broken rule: NOT_QUALIFIED, naming the check that failed.
"$FID" qualify "$OUT/broken.fd" > "$OUT/broken.json" 2> "$OUT/broken.err"
if grep -q '"qualification": "NOT_QUALIFIED"' "$OUT/broken.json" && grep -q '"check: .*recurs' "$OUT/broken.json"; then
  ok "a broken rule is a reason"
else
  fail "broken program: $(grep -o '"failed": \[[^]]*' "$OUT/broken.json" | head -c 300)"
fi

if [ "$bad" -eq 0 ]; then
  echo "cn56-qualify-check: all passed"
  exit 0
fi
echo "cn56-qualify-check: $bad failed"
exit 1

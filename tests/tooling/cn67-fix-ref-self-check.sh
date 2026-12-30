#!/bin/bash
# CN67 (docs/roadmap/done/cons-roadmap.md): `fid fix <file.fd>` writes a method's
# receiver `self: &T` as `&self` and `self: &mut T` as `&mut self` when T is
# the type of its `impl` block (or `Self`, or the method is a `cap`
# declaration's) (main.fd cmd_fix, compiler/lsp.fd fix_ref_self_fixes).
# Fixture tests/tooling/cn67/ref_self.fd, copied to a scratch folder:
#   five receivers rewritten (cap, impl Rect twice, impl Area for Rect,
#   impl<T> Cell<T>); the free function's `self: &Rect` stays; the program
#   prints the same before and after; `--check` reports and leaves the file
#   as it was; a second `fid fix` finds nothing.
#   FID=release/fid.exe bash tests/tooling/cn67-fix-ref-self-check.sh
# Run from the repository root. Exit 0 when every check holds.
FID=${FID:-release/fid.exe}
SRC=tests/tooling/cn67/ref_self.fd
D=$(mktemp -d ./tests/_cn67_check.XXXXXX)
D=${D#./}
trap 'rm -rf "$D"' EXIT
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
F="$D/ref_self.fd"
cp "$SRC" "$F"
before=$("$FID" run "$F" 2>/dev/null | tr -d '\r')
"$FID" fix "$F" --check > "$D/check.txt" 2>&1
if cmp -s "$SRC" "$F"; then ok "--check leaves the file"; else bad "--check changed the file"; fi
n=$(grep -c '^fixed ' "$D/check.txt")
if [ "$n" = 5 ]; then ok "--check reports 5 fixes"; else bad "--check reports $n fixes, want 5"; cat "$D/check.txt"; fi
"$FID" fix "$F" > "$D/fix.txt" 2>&1
for want in 'fn area(&self) -> i64;' 'fn width(&self) -> i64 {' 'fn widen(&mut self, k: i64) {' 'fn area(&self) -> i64 {' 'fn get(&self) -> T {' 'fn Rect_height(self: &Rect) -> i64 {'; do
    if tr -d '\r' < "$F" | grep -qF -- "$want"; then ok "has: $want"; else bad "no line with: $want"; fi
done
left=$(tr -d '\r' < "$F" | grep -v '^ *//' | grep -c 'self: &')
if [ "$left" = 1 ]; then ok "one 'self: &' left (the free function)"; else bad "$left 'self: &' left, want 1"; fi
after=$("$FID" run "$F" 2>/dev/null | tr -d '\r')
if [ -n "$before" ] && [ "$before" = "$after" ]; then ok "same output: $(echo $after)"; else bad "output [$before] -> [$after]"; fi
"$FID" fix "$F" > "$D/again.txt" 2>&1
if grep -q 'nothing to fix' "$D/again.txt"; then ok "a second fix finds nothing"; else bad "a second fix: $(cat "$D/again.txt")"; fi
exit $fail

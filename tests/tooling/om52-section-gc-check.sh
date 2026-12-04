#!/bin/bash
# tests/tooling/om52-section-gc-check.sh -- optimisation roadmap OM52/OM53:
# `fid ccompile` builds with section garbage collection by default
# (-ffunction-sections -fdata-sections, then -Wl,--gc-sections, or
# -Wl,/OPT:REF for clang with Microsoft's linker) on ELF targets and on
# Windows through zig cc/clang; FID_C_GC=0 restores the old flags.
#
#   hello            runs, prints what it printed, and is smaller than the
#                    FID_C_GC=0 build
#   c_callback       Fides functions handed to C's qsort/bsearch (reached
#                    only through function pointers) still run
#   lib_export_exe   the @export program built as an executable
#   lib_export_lib   ccompile --lib of the same program (not changed by
#                    OM52: ccompile_lib) still exports add/greet
#   panic            a panic's stack trace keeps its frames and lines
#                    (the __p_fns table and the __p_lt rows survive GC)
#   linux_hello      (zig and a working WSL only) hello for x86_64-linux,
#                    run under WSL, smaller than with FID_C_GC=0
#
#   FID=<fid> bash tests/tooling/om52-section-gc-check.sh
#
# On Windows the check uses CC="zig cc" when CC is unset and zig is on
# PATH (MinGW gcc, the first compiler fid finds otherwise, gets no section
# GC: GNU ld for PE gained nothing from it). Prints ok/FAIL lines; exit 1
# on a failure.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=.exe; WIN=1 ;; *) X=""; WIN=0 ;; esac
FID="${FID:-release/fid$X}"
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
if [ "$WIN" = 1 ] && [ -z "${CC:-}" ] && command -v zig > /dev/null 2>&1; then
  export CC="zig cc"
fi
OUT=build/om52/check
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
unset FID_C_GC

bad=0
ok() { echo "ok   $*"; }
fail() { echo "FAIL $*"; bad=$((bad + 1)); }
fsize() { wc -c < "$1" | tr -d ' '; }
squash() { tr -d ' \r\n\t'; }

# build <label> <src> <out> [extra flags...]: ccompile with --no-cache
build() {
  local label="$1" src="$2" out="$3"; shift 3
  rm -f "$out" "$out.fides-stamp"
  local rc=0
  if [ -n "${NOGC:-}" ]; then
    FID_C_GC=0 "$FID" ccompile "$src" -o "$out" --no-cache "$@" > "$OUT/$label.log" 2>&1 || rc=1
  else
    "$FID" ccompile "$src" -o "$out" --no-cache "$@" > "$OUT/$label.log" 2>&1 || rc=1
  fi
  if [ "$rc" = 0 ] && [ -f "$out" ]; then
    return 0
  fi
  fail "$label: ccompile failed: $(grep -a -m1 -i -E 'error|fail' "$OUT/$label.log" | cut -c1-140)"
  return 1
}

# hello: output and size against FID_C_GC=0
HELLO_WANT="Hello,Fides!50yisbig"
if build hello tests/bootstrap/hello.fd "$OUT/hello$X" -v; then
  got=$("$OUT/hello$X" 2>&1 | squash)
  [ "$got" = "$HELLO_WANT" ] && ok "hello: runs, output as expected" || fail "hello: output '$got', expected '$HELLO_WANT'"
  if grep -q "section GC: function and data sections" "$OUT/hello.log"; then
    ok "hello: -v says section GC is on ($(grep -m1 'section GC:' "$OUT/hello.log" | cut -c1-120))"
  else
    fail "hello: -v does not say section GC is on: $(grep -m1 'section GC:' "$OUT/hello.log")"
  fi
  if NOGC=1 build hello_nogc tests/bootstrap/hello.fd "$OUT/hello_nogc$X"; then
    a=$(fsize "$OUT/hello$X"); b=$(fsize "$OUT/hello_nogc$X")
    if [ "$a" -lt $((b * 97 / 100)) ]; then ok "hello: $a bytes with section GC < $b with FID_C_GC=0"
    else fail "hello: $a bytes with section GC, not 3% smaller than $b with FID_C_GC=0"; fi
    got=$("$OUT/hello_nogc$X" 2>&1 | squash)
    [ "$got" = "$HELLO_WANT" ] && ok "hello: FID_C_GC=0 build runs" || fail "hello: FID_C_GC=0 build output '$got'"
  fi
fi

# c_callback: functions reached only through pointers handed to C
CB_WANT="432103"
if build c_callback tests/bootstrap/test_c_callback.fd "$OUT/c_callback$X"; then
  got=$("$OUT/c_callback$X" 2>&1 | squash)
  [ "$got" = "$CB_WANT" ] && ok "c_callback: qsort/bsearch callbacks run ($got)" || fail "c_callback: output '$got', expected '$CB_WANT'"
fi

# the @export program as an executable
LE_WANT="5hello,C2.5trueread without FS: true"
LE_WANT=$(printf '%s' "$LE_WANT" | squash)
if build lib_export_exe tests/bootstrap/test_cback_lib_export.fd "$OUT/lib_export$X"; then
  got=$("$OUT/lib_export$X" 2>&1 | squash)
  [ "$got" = "$LE_WANT" ] && ok "lib_export_exe: output as expected" || fail "lib_export_exe: output '$got', expected '$LE_WANT'"
fi

# ccompile --lib keeps its exports
if [ "$WIN" = 1 ]; then LIB="$OUT/cback_lib.dll"; else LIB="$OUT/libcback_lib.so"; fi
rm -f "$LIB"
if (cd "$OUT" && "$FID" ccompile "$ROOT/tests/bootstrap/test_cback_lib_export.fd" --lib --no-cache -o "$LIB") > "$OUT/lib.log" 2>&1; then
  built=$(ls "$OUT"/*cback_lib*.dll "$OUT"/*cback_lib*.so 2>/dev/null | head -1)
  if [ -z "$built" ]; then
    fail "lib_export_lib: no library written ($(tail -1 "$OUT/lib.log"))"
  elif command -v objdump > /dev/null 2>&1 || command -v nm > /dev/null 2>&1; then
    if [ "$WIN" = 1 ]; then syms=$(objdump -p "$built" 2>/dev/null); else syms=$(nm -D --defined-only "$built" 2>/dev/null); fi
    miss=""
    for s in add greet fides_init fides_call; do
      printf '%s\n' "$syms" | grep -qw "$s" || miss="$miss $s"
    done
    [ -z "$miss" ] && ok "lib_export_lib: exports add, greet, fides_init, fides_call" || fail "lib_export_lib: missing exports:$miss"
  else
    ok "lib_export_lib: built (no objdump/nm to list its exports)"
  fi
else
  fail "lib_export_lib: ccompile --lib failed: $(grep -a -m1 -i -E 'error|fail' "$OUT/lib.log" | cut -c1-140)"
fi

# a panic's trace: frames and lines survive GC
cat > "$OUT/om52_panic.fd" <<'EOF'
fn deep(v: Vec<i64>, i: i64) -> i64 {
    return v.get(i);
}
fn main() {
    var v: Vec<i64> = Vec::new();
    v.push(1);
    print(deep(v, 5));
}
EOF
if build panic "$OUT/om52_panic.fd" "$OUT/om52_panic$X"; then
  "$OUT/om52_panic$X" > "$OUT/panic.out" 2>&1; rc=$?
  NOGC=1 build panic_nogc "$OUT/om52_panic.fd" "$OUT/om52_panic_nogc$X" && "$OUT/om52_panic_nogc$X" > "$OUT/panic_nogc.out" 2>&1
  if [ "$rc" = 0 ]; then
    fail "panic: exit 0, expected a panic"
  elif ! grep -q "stack trace" "$OUT/panic.out" || ! grep -q "main" "$OUT/panic.out"; then
    fail "panic: no stack trace naming main: $(head -c 200 "$OUT/panic.out")"
  elif [ -f "$OUT/panic_nogc.out" ] && ! cmp -s "$OUT/panic.out" "$OUT/panic_nogc.out"; then
    fail "panic: trace differs from the FID_C_GC=0 build: $(head -c 200 "$OUT/panic.out") vs $(head -c 200 "$OUT/panic_nogc.out")"
  else
    ok "panic: trace as with FID_C_GC=0 ($(grep -m1 'main' "$OUT/panic.out" | sed 's/^ *//' | cut -c1-80))"
  fi
fi

# linux_hello: an ELF through zig cc, run under WSL (Windows hosts) or here
if command -v zig > /dev/null 2>&1; then
  RUNL=""
  if [ "$WIN" = 0 ] && [ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ]; then RUNL="sh -c"
  elif [ "$WIN" = 1 ] && [ "$(wsl.exe -e sh -c 'echo wsl-ok' 2>/dev/null | tr -d '\r\0')" = wsl-ok ]; then RUNL="wsl.exe -e sh -c"
  fi
  if build linux_hello tests/bootstrap/hello.fd "$OUT/hello_linux" --target x86_64-linux && \
     NOGC=1 build linux_hello_nogc tests/bootstrap/hello.fd "$OUT/hello_linux_nogc" --target x86_64-linux; then
    a=$(fsize "$OUT/hello_linux"); b=$(fsize "$OUT/hello_linux_nogc")
    if [ "$a" -lt $((b * 97 / 100)) ]; then ok "linux_hello: $a bytes with section GC < $b with FID_C_GC=0"
    else fail "linux_hello: $a bytes with section GC, not 3% smaller than $b"; fi
    if [ -n "$RUNL" ]; then
      got=$(cd "$OUT" && $RUNL './hello_linux' 2>&1 | squash)
      [ "$got" = "$HELLO_WANT" ] && ok "linux_hello: runs ($RUNL)" || fail "linux_hello: output '$got'"
    else
      echo "skip linux_hello: no way to run a Linux x86-64 binary here"
    fi
  fi
else
  echo "skip linux_hello: no zig"
fi

if [ "$bad" != 0 ]; then
  echo "om52-section-gc-check: $bad failure(s)"
  exit 1
fi
echo "om52-section-gc-check: ok"

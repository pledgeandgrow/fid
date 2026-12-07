#!/bin/bash
# cold-bootstrap.sh — prove the cold path from the frozen Rust compiler.
#
# Usage:
#   ./scripts/cold-bootstrap.sh [out_dir]      (default: build/coldboot)
#
# This is not the normal release bootstrap. It starts with target/release/fidesc,
# emits compiler/main.fd as C, builds that stage-1 compiler, uses stage 1 to emit
# stage 2, and builds stage 2. The normal pinned-stage bootstrap remains
# scripts/bootstrap.sh.
#
# Current scope: Windows x64 under MSYS/MinGW. fidesc's conservative collector
# is implemented for Windows; without it a fidesc-built compiler retains too
# much memory to self-compile on this machine. The import and AST caches are
# disabled because their serialization boundary is not yet part of the cold
# proof.
set -u
cd "$(dirname "$0")/.." || exit 1
OUT="${1:-build/coldboot}"

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) X=".exe"; LIBS=(-lws2_32) ;;
  *) echo "error: cold-bootstrap.sh currently requires Windows x64 (fidesc GC is Windows-only)" >&2; exit 1 ;;
esac

if [ -n "${CC:-}" ]; then
  CC_CMD=($CC)
elif command -v gcc >/dev/null; then CC_CMD=(gcc)
elif command -v clang >/dev/null; then CC_CMD=(clang)
elif command -v zig >/dev/null; then CC_CMD=(zig cc)
else echo "error: no C compiler found (set CC)" >&2; exit 1
fi

CFLAGS=(-std=gnu99 -O0 -w -DP_NO_ENV_LIMITS -fno-sanitize=all
        -Wno-error -Wno-int-conversion -Wno-incompatible-pointer-types
        -Wno-implicit-function-declaration -Wno-return-type)

mkdir -p "$OUT"

# Rename main and run it on a thread with a 1GB stack. The compiler recurses
# deeply; this is the same wrapper used by scripts/bootstrap.sh.
wrap() {
  sed 's/^int main(int argc, char\*\* argv)/int fides_main(int argc, char** argv)/' "$1" > "$2"
  cat >> "$2" <<'WEOF'

// === Stack wrapper (added by scripts/cold-bootstrap.sh) ===
typedef struct { int argc; char** argv; int ret; } MainArgs;
#include <windows.h>
static DWORD WINAPI thread_main(LPVOID p) { MainArgs* a = (MainArgs*)p; a->ret = fides_main(a->argc, a->argv); return 0; }
int main(int argc, char** argv) {
    MainArgs a = { argc, argv, 0 };
    HANDLE h = CreateThread(NULL, 1024*1024*1024, thread_main, &a, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    if (!h) return 1;
    WaitForSingleObject(h, INFINITE);
    CloseHandle(h);
    return a.ret;
}
WEOF
}

compile_c() {
  local c="$1" exe="$2" log="$3"
  echo "cc: $c -> $exe"
  if ! "${CC_CMD[@]}" "${CFLAGS[@]}" "$c" -o "$exe" "${LIBS[@]}" >"$log" 2>&1; then
    echo "error: C compile failed; see $log" >&2
    tail -30 "$log" >&2
    exit 1
  fi
}

run_checked() {
  # run_checked <fid> <log> <args...>: collector on, cache serialization off
  local fid="$1" log="$2"; shift 2
  env P_GC=1 FID_ASTCACHE=off FID_IMPCACHE=off ${P_GC_LOG:+P_GC_LOG=1} \
      "$fid" "$@" >"$log.out" 2>"$log.err"
}

echo "[cold] building fidesc"
cargo build --release || exit 1
FIDESC="target/release/fidesc$X"
[ -x "$FIDESC" ] || FIDESC="target/release/fidesc"

C1="$OUT/c1.c"; W1="$OUT/c1_wrapped.c"; F1="$OUT/fid-c1$X"
C2="$OUT/c2.c"; W2="$OUT/c2_wrapped.c"; F2="$OUT/fid-c2$X"

echo "[cold] fidesc dump-c compiler/main.fd"
if ! "$FIDESC" dump-c compiler/main.fd >"$C1" 2>"$OUT/c1.err"; then
  echo "error: fidesc dump-c failed; see $OUT/c1.err" >&2
  tail -30 "$OUT/c1.err" >&2
  exit 1
fi
wrap "$C1" "$W1"
compile_c "$W1" "$F1" "$OUT/c1.cc.log"

echo "[cold] stage-1 smoke tests"
"$F1" version >"$OUT/c1.version.out" 2>"$OUT/c1.version.err" || exit 1
run_checked "$F1" "$OUT/c1.hello" check tests/bootstrap/hello.fd || {
  echo "error: stage-1 hello check failed" >&2; tail -30 "$OUT/c1.hello.err" >&2; exit 1; }

echo "[cold] stage-1 checks compiler/main.fd"
run_checked "$F1" "$OUT/c1.check-compiler" check compiler/main.fd || {
  echo "error: stage-1 compiler check failed" >&2; tail -40 "$OUT/c1.check-compiler.err" >&2; exit 1; }

echo "[cold] stage-1 dump-c compiler/main.fd (stage 2 C)"
if ! run_checked "$F1" "$OUT/c2.dump" dump-c compiler/main.fd; then
  echo "error: stage-1 dump-c failed" >&2; tail -40 "$OUT/c2.dump.err" >&2; exit 1
fi
# run_checked redirects program stdout to a log; move the emitted C into place.
mv "$OUT/c2.dump.out" "$C2"
wrap "$C2" "$W2"
compile_c "$W2" "$F2" "$OUT/c2.cc.log"

echo "[cold] stage-2 smoke tests"
"$F2" version >"$OUT/c2.version.out" 2>"$OUT/c2.version.err" || exit 1
run_checked "$F2" "$OUT/c2.hello" check tests/bootstrap/hello.fd || {
  echo "error: stage-2 hello check failed" >&2; tail -30 "$OUT/c2.hello.err" >&2; exit 1; }

echo "COLD BOOTSTRAP OK"
echo "  stage 1: $F1"
echo "  stage 2: $F2"
echo "  logs:    $OUT"

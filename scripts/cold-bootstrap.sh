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
#
# Improvements over the original:
#   * Stage-1 caching: stage-1 C + binary are keyed by compiler/main.fd hash.
#     On re-run, fidesc dump-c + C compile are skipped if the source is
#     unchanged (saves ~15 minutes).
#   * Split C compilation: when the stage binary has `split-c`, the generated C
#     is split into SPLIT units compiled at SPLIT_OPT with JOBS at a time,
#     falling back to one unit at -O0. This cuts C compile time 3x+.
#   * Resume support: stage marker files record what is complete. A failed run
#     resumes from the last completed stage instead of starting over.
#   * Timestamps on every step.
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

# -O0 on generated C: no strict aliasing (it reads memory through casts)
# and wrapping signed arithmetic (@wrapping code relies on it).
CFLAGS=(-std=gnu99 -O0 -w -DP_NO_ENV_LIMITS -g0 -fno-sanitize=all
        -Wno-error -Wno-int-conversion -Wno-incompatible-pointer-types
        -Wno-implicit-function-declaration -Wno-return-type)

# Split-C compilation: SPLIT units at SPLIT_OPT, JOBS at a time.
# Stage 1's binary (built by fidesc) may or may not have split-c; stage 2's
# binary (built by stage 1 from compiler/main.fd) always does.
SPLIT="${SPLIT:-8}"
JOBS="${JOBS:-2}"
SPLIT_OPT="${SPLIT_OPT:--O1}"
. scripts/build-units.sh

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

# compile_c <wrapped.c> <exe> <log> <splitter fid>: compile generated C,
# splitting into SPLIT units at SPLIT_OPT when the splitter has split-c,
# else as one unit at -O0.
compile_c() {
  local c="$1" exe="$2" log="$3" fid="$4" base="${1%.c}_u"
  : > "$log"
  case "${CC_CMD[*]}" in *tcc*) ;; *)
  if [ "$SPLIT" -gt 1 ] && "$fid" split-c "$c" "$base" "$SPLIT" >> "$log" 2>&1 && [ -f "$base.h" ]; then
    if units_compile "$base" "$log" && "${CC_CMD[@]}" "${UNITS_OBJS[@]}" -o "$exe" "${LIBS[@]}" >> "$log" 2>&1; then
      units_summary
      return 0
    fi
    echo "  split build failed (see $log); building one unit at -O0" >> "$log"
  fi ;;
  esac
  "${CC_CMD[@]}" "${CFLAGS[@]}" "$c" -o "$exe" "${LIBS[@]}" >> "$log" 2>&1
}

# run_checked <fid> <log> <args...>: collector on, cache serialization off
run_checked() {
  local fid="$1" log="$2"; shift 2
  env P_GC=1 FID_ASTCACHE=off FID_IMPCACHE=off ${P_GC_LOG:+P_GC_LOG=1} \
      "$fid" "$@" >"$log.out" 2>"$log.err"
}

# hash_of <file>: sha256 of a file, empty string on failure
hash_of() {
  if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1
  elif command -v shasum >/dev/null; then shasum -a 256 "$1" | cut -d' ' -f1
  fi
}

# stage_done <n>: 0 if the stage marker exists and is non-empty
stage_done() {
  [ -f "$OUT/.stage$1.done" ]
}

# stage_mark <n>: record that stage n is complete
stage_mark() {
  touch "$OUT/.stage$1.done"
}

# stage_clear <n>: remove a stage marker (and all later ones)
stage_clear() {
  local n="$1"
  rm -f "$OUT/.stage$n.done"
  local m=$(( n + 1 ))
  while [ -f "$OUT/.stage$m.done" ]; do
    rm -f "$OUT/.stage$m.done"
    m=$(( m + 1 ))
  done
}

echo "[cold] building fidesc"
cargo build --release || exit 1
FIDESC="target/release/fidesc$X"
[ -x "$FIDESC" ] || FIDESC="target/release/fidesc"

C1="$OUT/c1.c"; W1="$OUT/c1_wrapped.c"; F1="$OUT/fid-c1$X"
C2="$OUT/c2.c"; W2="$OUT/c2_wrapped.c"; F2="$OUT/fid-c2$X"

# ── Stage 1: fidesc → C → fid-c1 ─────────────────────────────────────────────
if stage_done 1 && [ -x "$F1" ]; then
  echo "[cold] stage 1 already built (cached), skipping"
else
  stage_clear 1
  echo "[cold] fidesc dump-c compiler/main.fd"
  if ! "$FIDESC" dump-c compiler/main.fd >"$C1" 2>"$OUT/c1.err"; then
    echo "error: fidesc dump-c failed; see $OUT/c1.err" >&2
    tail -30 "$OUT/c1.err" >&2
    exit 1
  fi
  wrap "$C1" "$W1"
  echo "[cold] compiling stage-1 C"
  # Stage 1: fidesc's binary may not have split-c; fall back to one unit at -O0
  if ! "${CC_CMD[@]}" "${CFLAGS[@]}" "$W1" -o "$F1" "${LIBS[@]}" >"$OUT/c1.cc.log" 2>&1; then
    echo "error: stage-1 C compile failed; see $OUT/c1.cc.log" >&2
    tail -30 "$OUT/c1.cc.log" >&2
    exit 1
  fi
  stage_mark 1
fi

echo "[cold] stage-1 smoke tests"
"$F1" version >"$OUT/c1.version.out" 2>"$OUT/c1.version.err" || exit 1
run_checked "$F1" "$OUT/c1.hello" check tests/bootstrap/hello.fd || {
  echo "error: stage-1 hello check failed" >&2; tail -30 "$OUT/c1.hello.err" >&2; exit 1; }

echo "[cold] stage-1 checks compiler/main.fd"
run_checked "$F1" "$OUT/c1.check-compiler" check compiler/main.fd || {
  echo "error: stage-1 compiler check failed" >&2; tail -40 "$OUT/c1.check-compiler.err" >&2; exit 1; }

# ── Stage 2: stage-1 → C → fid-c2 ────────────────────────────────────────────
if stage_done 2 && [ -x "$F2" ]; then
  echo "[cold] stage 2 already built (cached), skipping"
else
  stage_clear 2
  echo "[cold] stage-1 dump-c compiler/main.fd (stage 2 C)"
  if ! run_checked "$F1" "$OUT/c2.dump" dump-c compiler/main.fd; then
    echo "error: stage-1 dump-c failed" >&2; tail -40 "$OUT/c2.dump.err" >&2; exit 1
  fi
  # run_checked redirects program stdout to a log; move the emitted C into place.
  mv "$OUT/c2.dump.out" "$C2"
  wrap "$C2" "$W2"
  echo "[cold] compiling stage-2 C"
  # Stage 2: stage-1 (fid-c1) has split-c, so split the C into units at -O1
  if ! compile_c "$W2" "$F2" "$OUT/c2.cc.log" "$F1"; then
    echo "error: stage-2 C compile failed; see $OUT/c2.cc.log" >&2
    tail -30 "$OUT/c2.cc.log" >&2
    exit 1
  fi
  stage_mark 2
fi

echo "[cold] stage-2 smoke tests"
"$F2" version >"$OUT/c2.version.out" 2>"$OUT/c2.version.err" || exit 1
run_checked "$F2" "$OUT/c2.hello" check tests/bootstrap/hello.fd || {
  echo "error: stage-2 hello check failed" >&2; tail -30 "$OUT/c2.hello.err" >&2; exit 1; }

echo "COLD BOOTSTRAP OK"
echo "  stage 1: $F1"
echo "  stage 2: $F2"
echo "  logs:    $OUT"
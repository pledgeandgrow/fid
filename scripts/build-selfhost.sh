#!/bin/bash
# build-selfhost.sh — build the self-hosted Fides compiler.
#
# Build workspace (OUT, default `build/selfhost`):
#   $OUT/fid-dev.c    — generated C source (fidesc dump-c compiler/main.fd)
#   $OUT/fid-dev.exe  — temporary compiled binary (with 1GB-stack wrapper)
# The default build publishes only fid-dev(.exe) into release/. Set
# KEEP_BUILD_OUTPUTS=1 to retain the generated C, logs, and temporary binary.
#
# Usage:
#   ./scripts/build-selfhost.sh            # dump-c + compile
#   OUT=/tmp/fid-dev-next ./scripts/build-selfhost.sh  # custom workspace
#   STAGE0=./build/bootstrap/fides-c2 ./scripts/build-selfhost.sh   # self-compile
#   DUMP_TARGET=x86_64-windows ./scripts/build-selfhost.sh           # explicit CFG target
#
# C compiler: $CC if set, else the first of tcc, gcc, clang, `zig cc`.
# The generated C is split into 8 units built at -O2 when the stage-0
# compiler has `split-c` (SPLIT, JOBS), else one ~70MB unit at -O0
# (optimizing it whole needs >16GB RAM with clang).
set -u
cd "$(dirname "$0")/.." || exit 1
# CN6: a development build names its commit too (`fid version`: "<base>+dev",
# then "commit: <commit>[+changes]" and "built: <date>"). build-info.sh
# stamps the values into compiler/build_info.fd for the compile and the trap
# puts the empty values back, as RELEASE=1 scripts/bootstrap.sh does.
FIDES_DEV=1 bash scripts/build-info.sh
trap 'bash scripts/build-info.sh --reset' EXIT
PUBLISH_DEV=0
if [ -z "${OUT:-}" ]; then
  OUT=build/selfhost
  PUBLISH_DEV=1
fi
# As scripts/bootstrap.sh: prefer the pinned self-hosted stage 0 (which has
# `split-c` and builds 8 units at -O2) over a cold fidesc start.
STAGE0="${STAGE0:-}"
DUMP_TARGET="${DUMP_TARGET:-}"
if [ -z "$STAGE0" ]; then
  for cand in "release/stage0/fid.exe" "release/stage0/fid"; do
    [ -x "$cand" ] && STAGE0="$cand" && break
  done
  # No pinned binary yet: fetch this host's (CI). A fidesc fallback cannot
  # self-compile the tree (2g.79); FID_STAGE0_FETCH=0 opts out.
  if [ -z "$STAGE0" ] && [ "${FID_STAGE0_FETCH:-1}" != 0 ]; then
    ./scripts/stage0-fetch.sh || true
    for cand in "release/stage0/fid.exe" "release/stage0/fid"; do
      [ -x "$cand" ] && STAGE0="$cand" && break
    done
  fi
  STAGE0="${STAGE0:-./target/release/fidesc}"
fi

# CN2: a pinned stage-0 fid checks the tree before it compiles it — a
# source it cannot check is named, file and line (STAGE0_CHECK=0 opts out)
STAGE0="$STAGE0" bash scripts/stage0-check.sh || exit 1

mkdir -p "$OUT"

if [ -n "${CC:-}" ]; then
  CC_CMD=($CC)
elif command -v tcc >/dev/null; then CC_CMD=(tcc)
elif command -v gcc >/dev/null; then CC_CMD=(gcc)
elif command -v clang >/dev/null; then CC_CMD=(clang)
elif command -v zig >/dev/null; then CC_CMD=(zig cc)
else echo "error: no C compiler found (set CC)"; exit 1; fi
# -DP_NO_ENV_LIMITS: FID_MEM_LIMIT / FID_CPU_LIMIT in the environment limit
# the programs fid builds, not fid itself while it compiles
CFLAGS=(-O0 -w -DP_NO_ENV_LIMITS)
case "${CC_CMD[*]}" in
  *tcc*) ;;
  # -g0: zig cc adds debug information by itself, and tracking it through a
  # giant function took clang over 13 GB (with -g0: under 1 GB, Dec 26)
  *) CFLAGS+=(-g0 -fno-sanitize=all -Wno-error -Wno-int-conversion -Wno-incompatible-pointer-types
              -Wno-implicit-function-declaration -Wno-return-type) ;;
esac
LIBS=()
OUT_EXE=fid-dev
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) LIBS=(-lws2_32); OUT_EXE=fid-dev.exe ;; Darwin) LIBS=(-lm -lpthread); CFLAGS+=(-D_XOPEN_SOURCE=600 -D_DARWIN_C_SOURCE) ;; *) LIBS=(-lm -lpthread -ldl); case "${CC_CMD[*]}${CC:-}" in *zig*) LIBS+=(-lunwind) ;; esac ;; esac

echo "[1/3] $STAGE0 dump-c compiler/main.fd${DUMP_TARGET:+ --target $DUMP_TARGET} > $OUT/fid-dev.c"
# not an array: the bash 3.2 of macOS calls an empty one unbound (set -u)
if ! "$STAGE0" dump-c compiler/main.fd ${DUMP_TARGET:+--target "$DUMP_TARGET"} > "$OUT/fid-dev.c" 2> "$OUT/fid-dev.log"; then
  echo "dump-c failed:"; grep -E "error" "$OUT/fid-dev.log" | head -20; exit 1
fi
echo "      ($(wc -c < "$OUT/fid-dev.c") bytes)"

# Rename main and run it on a thread with a 1GB stack (compiler recurses deeply).
echo "[2/3] wrapping main with 1GB-stack thread"
sed 's/^int main(int argc, char\*\* argv)/int fides_main(int argc, char** argv)/' "$OUT/fid-dev.c" > "$OUT/fid-dev_wrapped.c"
cat >> "$OUT/fid-dev_wrapped.c" <<'EOF'

// === Stack wrapper (added by scripts/build-selfhost.sh) ===
typedef struct { int argc; char** argv; int ret; } MainArgs;
#ifdef _WIN32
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
#else
#include <pthread.h>
static void* thread_main(void* p) { MainArgs* a = (MainArgs*)p; a->ret = fides_main(a->argc, a->argv); return 0; }
int main(int argc, char** argv) {
    MainArgs a = { argc, argv, 0 };
    pthread_attr_t attr; pthread_t t;
    pthread_attr_init(&attr);
    pthread_attr_setstacksize(&attr, (size_t)1024*1024*1024);
    if (pthread_create(&t, &attr, thread_main, &a) != 0) return 1;
    pthread_join(t, NULL);
    return a.ret;
}
#endif
EOF

echo "[3/3] ${CC_CMD[*]} -> $OUT/$OUT_EXE"
# As scripts/bootstrap.sh: when the stage-0 compiler has `fid split-c`, the C
# is split into SPLIT units (default 16) compiled at -O2, JOBS at a time
# (default 2: 4 at a time kills a memory-tight runner before the retry logic
# can help — the step is SIGTERMed whole, exit 143; override JOBS locally), and linked; the compiler is about 3x faster than one unit at
# -O0 (the Rust bootstrap, tcc or SPLIT=1: one unit at -O0). A unit that
# fails is built again alone, then at -O1 and -O0 (scripts/build-units.sh);
# a unit that builds at no level stops with exit 1 (2g.86).
# The generated C is the same either way: only the C compiler's work differs.
SPLIT="${SPLIT:-16}"
JOBS="${JOBS:-2}"
# SPLIT_OPT: the optimization level of the first build of every unit (-O2).
# SPLIT_OPT=-O1 or -O0 when the machine cannot commit the memory the giant
# units take at -O2 (Nov 27: 44 GB of a 48 GB commit limit taken by other
# programs, the units died at once, exit 5): the generated C is the same.
SPLIT_OPT="${SPLIT_OPT:--O2}"
if [ "${FID_BUILD_REQUIRE_O2:-0}" = 1 ] && [ "$SPLIT_OPT" != "-O2" ]; then
  echo "error: FID_BUILD_REQUIRE_O2=1 needs SPLIT_OPT=-O2 (got $SPLIT_OPT)"
  exit 1
fi
SPLIT_CFLAGS=("$SPLIT_OPT" -fno-strict-aliasing -fwrapv)
for f in "${CFLAGS[@]}"; do [ "$f" != "-O0" ] && SPLIT_CFLAGS+=("$f"); done
# the units of the split C: within the runner's memory, with the ladder
. scripts/build-units.sh
built=0
unit_summary=""
: > "$OUT/fid-dev.cc.log"
base="$OUT/fid-dev_wrapped_u"
case "${CC_CMD[*]}" in *tcc*) ;; *)
  if [ "$SPLIT" -gt 1 ] && "$STAGE0" split-c "$OUT/fid-dev_wrapped.c" "$base" "$SPLIT" >> "$OUT/fid-dev.cc.log" 2>&1 && [ -f "$base.h" ]; then
    # scripts/build-units.sh: the units within the runner's memory (on a
    # hosted runner the heavy ones alone, every compile with a limit), a
    # failed one again alone, then at -O1 and -O0; a unit that builds at
    # no level stops the build with exit 1 (2g.86)
    if ! units_compile "$base" "$OUT/fid-dev.cc.log"; then
      echo "      see $OUT/fid-dev.cc.log; SPLIT=1 builds one unit at -O0 (about 17x slower)"
      grep -E "error" "$OUT/fid-dev.cc.log" | head -20
      rm -f "${base}"_*.c "${base}"_*.o "$base.h"
      exit 1
    fi
    if "${CC_CMD[@]}" "${UNITS_OBJS[@]}" -o "$OUT/$OUT_EXE" "${LIBS[@]}" >> "$OUT/fid-dev.cc.log" 2>&1; then
      unit_summary="$(units_summary)"
      built=1
    else
      rc=$?
      echo "error: linking the $SPLIT units failed (exit $rc); see $OUT/fid-dev.cc.log"
      grep -E "error" "$OUT/fid-dev.cc.log" | head -20
      rm -f "${base}"_*.c "${base}"_*.o "$base.h"
      exit 1
    fi
    rm -f "${base}"_*.c "${base}"_*.o "$base.h"
  fi ;;
esac
if [ "$built" = 0 ] && [ "${FID_BUILD_REQUIRE_O2:-0}" = 1 ]; then
  echo "error: the required split build with every unit at -O2 was not available (need split-c, a compiler other than tcc, and SPLIT > 1; no -O0 fallback is allowed)"
  exit 1
fi
if [ "$built" = 0 ] && ! "${CC_CMD[@]}" "${CFLAGS[@]}" "$OUT/fid-dev_wrapped.c" -o "$OUT/$OUT_EXE" "${LIBS[@]}" >> "$OUT/fid-dev.cc.log" 2>&1; then
  echo "C compile failed:"; grep -E "error" "$OUT/fid-dev.cc.log" | head -20; exit 1
fi
if [ "$PUBLISH_DEV" = 1 ]; then
  mkdir -p release
  if ! cp "$OUT/$OUT_EXE" "release/$OUT_EXE"; then
    echo "error: could not publish release/$OUT_EXE (is the old executable still running?)"
    exit 1
  fi
  if [ "${KEEP_BUILD_OUTPUTS:-0}" != 1 ]; then
    rm -f "$OUT/fid-dev.c" "$OUT/fid-dev_wrapped.c"
    rm -f "$OUT/fid-dev.log" "$OUT/fid-dev.cc.log"
    rm -f "$OUT/fid-dev.pdb" "$OUT/$OUT_EXE"
  fi
  echo "OK: release/$OUT_EXE"
else
  echo "OK: $OUT/$OUT_EXE"
fi
# The acceptance summary is the last line, after the development stamp reset.
bash scripts/build-info.sh --reset
trap - EXIT
if [ -n "$unit_summary" ]; then echo "$unit_summary"; fi

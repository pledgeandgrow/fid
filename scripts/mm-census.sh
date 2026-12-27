#!/bin/bash
# mm-census.sh — build a live-heap census binary of the compiler (mature
# roadmap MM1/MM11/MM21/MM41/MM91 inventories).
#
#   STAGE0=release/fid-dev.exe bash scripts/mm-census.sh            # build
#   FID_CENSUS=build/mm-census/check.txt build/mm-census/fid-census.exe check compiler/main.fd
#
# The binary is the compiler built with the memory profile (P_MEMPROF: every
# allocation recorded with its four innermost Fides frames) plus
# scripts/mm-census.c, which writes a census of the live heap to $FID_CENSUS
# each time live bytes grow 10% past the last census (FID_CENSUS_MIN_MB,
# default 64). The file left at exit describes the heap within 10% of its
# peak. The binary is slow (a stack walk per allocation) and needs about
# 150 bytes of bookkeeping per live block: use it for measurement only.
# It writes only under OUT (default build/mm-census); no source changes.
set -u
cd "$(dirname "$0")/.." || exit 1
OUT="${OUT:-build/mm-census}"
STAGE0="${STAGE0:-release/fid-dev.exe}"
SPLIT="${SPLIT:-16}"
JOBS="${JOBS:-2}"
mkdir -p "$OUT"
CC_CMD=(${CC:-zig cc})
LIBS=()
EXE=fid-census
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) LIBS=(-lws2_32); EXE=fid-census.exe ;; Darwin) LIBS=(-lm -lpthread) ;; *) LIBS=(-lm -lpthread -ldl) ;; esac

echo "[1/4] $STAGE0 dump-c compiler/main.fd"
[ "${REUSE_C:-0}" = 1 ] && [ -s "$OUT/census.c" ] || "$STAGE0" dump-c compiler/main.fd > "$OUT/census.c" 2> "$OUT/census-dump.log" || { tail -20 "$OUT/census-dump.log"; exit 1; }

echo "[2/4] splice the memory profile and the census"
# P_MEMPROF before everything; the census just before p_malloc (where the
# debug allocator's table and the profile counters are already declared);
# a census check after each recorded allocation; main on a 1 GB stack.
python3 - "$OUT/census.c" "$OUT/census_wrapped.c" scripts/mm-census.c <<'EOF'
import sys
src, dst, census = sys.argv[1:4]
c = open(src, encoding="utf-8", errors="surrogateescape").read()
body = open(census, encoding="utf-8").read()
anchor = "\nP_MN_NOINLINE void* p_malloc(int64_t size) {\n"
note = "    __p_mp_note(r.site[0], r.at, size);\n"
assert c.count(anchor) == 1, "p_malloc anchor"
assert c.count(note) == 1, "profile note anchor"
c = c.replace(anchor, "\n" + body + anchor)
c = c.replace(note, note + "    __p_census_maybe();\n")
# split-c keeps a non-static prototype of every prelude function in the
# shared header; the debug allocator's renamed block allocator is defined
# `static` (trap 20), which then conflicts. Define it with external linkage.
for pat in ["static void* __p_block_malloc(int64_t size);\nstatic void __p_block_free(void* ptr);\nstatic\n#endif\n",
            "#ifdef P_MEMCHECK\nstatic\n#endif\nvoid p_free(void* ptr) {"]:
    assert c.count(pat) == 1, pat
    c = c.replace(pat, pat.replace("static ", "").replace("static\n", ""))
assert c.count("\nint main(int argc, char** argv) {") == 1, "main anchor"
c = c.replace("\nint main(int argc, char** argv) {", "\nint fides_main(int argc, char** argv) {")
c = "#define P_MEMPROF 1\nvoid __p_census_maybe(void);\n" + c + r'''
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
'''
open(dst, "w", encoding="utf-8", errors="surrogateescape").write(c)
EOF
[ $? = 0 ] || exit 1

echo "[3/4] split into $SPLIT units"
base="$OUT/census_u"
"$STAGE0" split-c "$OUT/census_wrapped.c" "$base" "$SPLIT" > "$OUT/census-cc.log" 2>&1 || { tail "$OUT/census-cc.log"; exit 1; }

# split-c moves the block allocator's definitions to a unit without the
# debug allocator's `#define p_malloc __p_block_malloc`: name them there
for u in "$base"_*.c; do
  grep -q '^P_MN_NOINLINE void\* p_malloc(int64_t size) {' "$u" && continue
  sed -i -e 's/^void\* p_malloc(int64_t size) { return __p_malloc_inl(size, 1); }$/void* __p_block_malloc(int64_t size) { return __p_malloc_inl(size, 1); }/' \
         -e 's/^void p_free(void\* ptr) {$/void __p_block_free(void* ptr) {/' "$u"
done
echo "[4/4] ${CC_CMD[*]} (JOBS=$JOBS, the ladder of scripts/build-units.sh)"
# As build-selfhost.sh: the units within the machine's memory, a unit that
# fails (exit 5 when the commit charge runs out) again alone, then lower
SPLIT_OPT="${SPLIT_OPT:--O1}"
SPLIT_CFLAGS=("$SPLIT_OPT" -g0 -w -DP_NO_ENV_LIMITS -fno-strict-aliasing -fwrapv -fno-sanitize=all -Wno-error
              -Wno-int-conversion -Wno-incompatible-pointer-types -Wno-implicit-function-declaration -Wno-return-type)
. scripts/build-units.sh
units_compile "$base" "$OUT/census-cc.log" || { echo "unit failed: see $OUT/census-cc.log"; exit 1; }
"${CC_CMD[@]}" "${UNITS_OBJS[@]}" -o "$OUT/$EXE" "${LIBS[@]}" >> "$OUT/census-cc.log" 2>&1 || { tail -20 "$OUT/census-cc.log"; exit 1; }
units_summary
rm -f "$base"_*.c "$base"_*.o "$base.h"
echo "OK: $OUT/$EXE"

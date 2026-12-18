#!/bin/bash
# om116-hello-size.sh — optimisation-roadmap OM116: the size of the minimal
# hello executable the compiler itself produces, before and after the C
# path's size work, with identical output.
#
# Builds tests/bootstrap/hello.fd (or SRC) through `fid ccompile` in four
# ways and prints one markdown row per build, ready for the measurement
# table of docs/roadmap/optimisation-roadmap.md:
#   before  FID_C_PRUNE=0 FID_C_RT_ROOTS=all FID_C_STR_ROOTS=all
#           FID_C_WO_GLOBALS=0: the whole C, as before the OM work
#   pruned  the default (pruning, OM15/OM16/OM42/OM43/OM106)
#   size    `--size` (OM81: -Os, function/data sections, linker GC)
#   size-s  `--size`, then the executable stripped (strip/llvm-strip when
#           found; the row is left out otherwise)
# and `fid emit` (the native backend of this host) for comparison. Each
# executable must print what `fid run` prints and exit 0. Run it on Windows
# x64 and on Linux x86_64 (OM116 needs both).
#
#   FID=<compiler>   default release/fid.exe (or the first argument)
#   CC=<compiler>    default zig cc
#   SRC=<program>    default tests/bootstrap/hello.fd
#   OUT=<dir>        default build/om116 (the executables are kept)
#   TARGET=<target>  build for another target with `--target` instead of this
#                    host (x86_64-linux, aarch64-linux, riscv64-linux): the
#                    rows are labelled with it, and on Windows the
#                    executables run in WSL (under qemu-user for the last two)
# Exit status: the number of builds that failed or printed something else.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export CC=${CC:-zig cc}
SRC=${SRC:-tests/bootstrap/hello.fd}
OUT=${OUT:-build/om116}
mkdir -p "$OUT"

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) EXE=.exe; HOST="Windows x64" ;;
    Linux) EXE=; HOST="Linux $(uname -m)" ;;
    Darwin) EXE=; HOST="macOS $(uname -m)" ;;
    *) EXE=; HOST="$(uname -s) $(uname -m)" ;;
esac

# TARGET: what runs an executable of that target (nothing: this host), and
# the flag of every build
TARGS=()
RUNNER=()
if [ -n "${TARGET:-}" ]; then
    TARGS=(--target "$TARGET")
    EXE=
    HOST="$TARGET"
    case "$(uname -s) ($(uname -m))" in
        MINGW*|MSYS*|CYGWIN*)
            case "$TARGET" in
                x86_64-linux) RUNNER=(wsl.exe --) ;;
                aarch64-linux) RUNNER=(wsl.exe -- qemu-aarch64) ;;
                riscv64-linux) RUNNER=(wsl.exe -- qemu-riscv64) ;;
            esac
            ;;
        *" (aarch64)"|*" (riscv64)") ;;
        *) case "$TARGET" in
               aarch64-linux) RUNNER=(qemu-aarch64) ;;
               riscv64-linux) RUNNER=(qemu-riscv64) ;;
           esac
           ;;
    esac
fi

# the path of a file as WSL names it (C:/x/y -> /mnt/c/x/y)
linpath() { cygpath -m "$1" | sed -E 's|^([A-Za-z]):|/mnt/\L\1|'; }

fails=0
"$FID" run "$SRC" > "$OUT/ref.out" 2>&1
ver=$("$FID" version 2>/dev/null | head -1)
commit=$(git rev-parse --short HEAD 2>/dev/null)

bytes() { wc -c < "$1" | tr -d ' '; }
row() {
    # name exe how
    local name=$1 exe=$2 how=$3
    if [ ! -f "$exe" ]; then
        echo "| $(date +%Y-%m-%d) | $HOST | $name | build failed | | $how |"
        fails=$((fails + 1))
        return
    fi
    if [ ${#RUNNER[@]} -gt 0 ]; then
        MSYS_NO_PATHCONV=1 "${RUNNER[@]}" "$(linpath "$exe")" > "$OUT/$name.out" 2>&1
    else
        "$exe" > "$OUT/$name.out" 2>&1
    fi
    local code=$?
    local same=same
    # a WSL run ends its lines with LF where the Windows ones end with CRLF
    if [ $code -ne 0 ] || ! cmp -s <(tr -d '\r' < "$OUT/ref.out") <(tr -d '\r' < "$OUT/$name.out"); then
        same="DIFFERS (exit $code)"
        fails=$((fails + 1))
    fi
    echo "| $(date +%Y-%m-%d) | $HOST | $name | $(bytes "$exe") | $same | $how |"
}

echo "OM116: $SRC with $FID ($ver, tree $commit), CC=$CC${TARGET:+, --target $TARGET}"
echo ""
echo "| date | host | build | bytes | output vs fid run | how |"
echo "|---|---|---|---|---|---|"

FID_C_PRUNE=0 FID_C_RT_ROOTS=all FID_C_STR_ROOTS=all FID_C_WO_GLOBALS=0 \
    "$FID" ccompile "$SRC" "${TARGS[@]}" -o "$OUT/before$EXE" > "$OUT/before.log" 2>&1
row before "$OUT/before$EXE" "FID_C_PRUNE=0 FID_C_RT_ROOTS=all FID_C_STR_ROOTS=all FID_C_WO_GLOBALS=0 fid ccompile"

"$FID" ccompile "$SRC" "${TARGS[@]}" -o "$OUT/pruned$EXE" > "$OUT/pruned.log" 2>&1
row pruned "$OUT/pruned$EXE" "fid ccompile"

"$FID" ccompile "$SRC" --size "${TARGS[@]}" -o "$OUT/size$EXE" > "$OUT/size.log" 2>&1
row size "$OUT/size$EXE" "fid ccompile --size"

strip_tool=""
for s in strip llvm-strip; do
    if command -v "$s" > /dev/null 2>&1; then strip_tool=$s; break; fi
done
if [ ${#RUNNER[@]} -gt 0 ] && [ "${RUNNER[0]}" = wsl.exe ]; then
    # the executable is a Linux file: WSL's own strip
    strip_tool="wsl strip"
fi
if [ -n "$strip_tool" ] && [ -f "$OUT/size$EXE" ]; then
    cp "$OUT/size$EXE" "$OUT/size-s$EXE"
    stripped=1
    if [ "$strip_tool" = "wsl strip" ]; then
        MSYS_NO_PATHCONV=1 wsl.exe -- strip "$(linpath "$OUT/size-s$EXE")" 2>/dev/null || stripped=0
    else
        "$strip_tool" "$OUT/size-s$EXE" 2>/dev/null || stripped=0
    fi
    if [ $stripped = 1 ]; then
        row size-s "$OUT/size-s$EXE" "fid ccompile --size, then $strip_tool"
    fi
fi

"$FID" emit "$SRC" "${TARGS[@]}" -o "$OUT/native$EXE" > "$OUT/native.log" 2>&1
row native "$OUT/native$EXE" "fid emit${TARGET:+ --target $TARGET}"

if [ -f "$OUT/before$EXE" ] && [ -f "$OUT/size$EXE" ]; then
    b=$(bytes "$OUT/before$EXE"); s=$(bytes "$OUT/size$EXE")
    echo ""
    echo "before -> size: $b -> $s bytes ($(( (b - s) * 100 / b ))% smaller)"
fi
echo "om116-hello-size: $fails failed"
exit $fails

#!/bin/bash
# om8-panic-modes-check.sh — optimisation-roadmap OM8: a panic names its
# place and its frames in every optimization mode of the C path, not only
# in the default one CN73 checks.
#
# Modes (each an environment for `fid ccompile`):
#   pruned     the default (pruning on, no mid-end)
#   whole      FID_C_PRUNE=0
#   iropt      FID_C_IROPT=1 (OM21: the mid-end before C generation)
#   iropt-whole FID_C_IROPT=1 FID_C_PRUNE=0
#   size       `ccompile --size` (OM81: -Os, sections, linker GC)
# For each mode:
#   1. the CN73 harness (tests/tooling/cn73-panic-place-check.sh) on the C
#      backends c, c0 and cg (the size mode: c only, through CN73_EXTRA)
#   2. the three OM8 programs of tests/tooling/om8:
#        nested.fd  a panic three calls deep: place and every frame's line
#        thread.fd  a panic on a spawned thread: the thread's function and line
#        line.fd    the panicking line far into its function, after code an
#                   optimizer may fold: that line, and main's
# A relaxed mode (one where a frame may go) would be listed here, off by
# default; there is none.
#
#   FID=<compiler>  default release/fid.exe
#   CC=<compiler>   default zig cc
#   MODES=<list>    default "pruned whole iropt iropt-whole size"
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
MODES=${MODES:-pruned whole iropt iropt-whole size}
D=$(mktemp -d ./tests/_om8_check.XXXXXX)
trap 'rm -rf "$D"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

mode_env() {
    case $1 in
        pruned) echo "" ;;
        whole) echo "FID_C_PRUNE=0" ;;
        iropt) echo "FID_C_IROPT=1" ;;
        iropt-whole) echo "FID_C_IROPT=1 FID_C_PRUNE=0" ;;
        size) echo "" ;;
    esac
}
mode_flags() {
    case $1 in
        size) echo "--size" ;;
        *) echo "" ;;
    esac
}

has() {
    if tr -d '\r' < "$2" | grep -qF -- "$3"; then ok "$1"; else bad "$1: no line with: $3"; sed 's/^/       | /' "$2" | head -12; fi
}
line_of() { grep -n -- "$2" "$1" | head -1 | cut -d: -f1; }

for m in $MODES; do
    envs=$(mode_env "$m")
    flags=$(mode_flags "$m")

    # 1. CN73's programs, on the C backends, in this mode
    if [ "$m" = "size" ]; then
        # --size is a flag, not an environment: the plain c backend with it
        for t in ovf index call div; do
            P=tests/tooling/cn73/$t.fd
            here=$(line_of "$P" "// panic here")
            call=$(line_of "$P" "// call here")
            if "$FID" ccompile "$P" --size -o "$D/$t-size.exe" > "$D/b.txt" 2>&1; then
                "$D/$t-size.exe" > "$D/out.txt" 2> "$D/err.txt"
                has "$m cn73 $t: its place" "$D/err.txt" " at $P:$here in "
                has "$m cn73 $t: main's line" "$D/err.txt" "    main at $P:$call"
            else
                bad "$m cn73 $t: ccompile --size failed"; head -5 "$D/b.txt"
            fi
        done
    else
        if env $envs BACKENDS="c c0 cg" FID="$FID" bash tests/tooling/cn73-panic-place-check.sh > "$D/cn73.txt" 2>&1; then
            ok "$m: CN73 harness on c, c0, cg ($(grep -c '^ok' "$D/cn73.txt") checks)"
        else
            bad "$m: CN73 harness"; grep '^FAIL' "$D/cn73.txt" | head -8
        fi
    fi

    # 2. the OM8 programs
    for t in nested thread line; do
        P=tests/tooling/om8/$t.fd
        exe="$D/$t-$m.exe"
        if ! env $envs "$FID" ccompile "$P" $flags -o "$exe" > "$D/b.txt" 2>&1; then
            bad "$m $t: ccompile failed"; head -5 "$D/b.txt"
            continue
        fi
        "$exe" > "$D/out.txt" 2> "$D/err.txt"
        code=$?
        if [ $code -eq 0 ]; then
            bad "$m $t: exited 0, no panic"
            continue
        fi
        here=$(line_of "$P" "// panic here")
        case $t in
            nested)
                has "$m nested: the message" "$D/err.txt" "Panic: Vec index out of bounds"
                has "$m nested: its place" "$D/err.txt" " at $P:$here in inner"
                has "$m nested: middle's frame" "$D/err.txt" "    middle at $P:$(line_of "$P" "// frame middle")"
                has "$m nested: outer's frame" "$D/err.txt" "    outer at $P:$(line_of "$P" "// frame outer")"
                has "$m nested: main's line" "$D/err.txt" "    main at $P:$(line_of "$P" "// call here")"
                ;;
            thread)
                has "$m thread: the message" "$D/err.txt" "Panic: worker failed"
                has "$m thread: its place on the thread" "$D/err.txt" " at $P:$here in work"
                ;;
            line)
                has "$m line: the message" "$D/err.txt" "Panic: Division by zero"
                has "$m line: its place" "$D/err.txt" " at $P:$here in compute"
                has "$m line: main's line" "$D/err.txt" "    main at $P:$(line_of "$P" "// call here")"
                ;;
        esac
    done
done

echo "om8-panic-modes-check: $fails failed"
exit $fails

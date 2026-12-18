#!/bin/bash
# om75-panic-modes-check.sh — optimisation-roadmap OM75: the panic detail
# modes of the C path are explicit and behave as documented
# (compiler/main.fd apply_panic_mode, codegen_c.fd g_c_panic_mode; every
# build below is `fid ccompile`, the C path only):
#   full (the default)  the message and a stack trace whose frames carry
#                       the line of each call (`    main at <file>:<line>`)
#   compact             the same frames' functions and files, no line
#                       anywhere (the call-site rows are left out, as
#                       --size, OM76)
#   minimal             P_PANIC_MINIMAL: the message and its line, no
#                       stack trace at all
#   default             no --panic flag builds and panics byte for byte
#                       like --panic full
#   unknown             `--panic bogus` is refused with the mode list and
#                       builds nothing
# The frame rows are asserted on a `--cc-opt 0` build (CN73's c0 lane):
# at the default -O2 zig inlines small functions into main and their
# frames go. Programs: tests/tooling/om75/nested.fd (a Vec-index panic
# three calls deep) and tests/tooling/om75/div.fd (a check's panic,
# Division by zero, whose minimal output is the message and its line).
#
#   FID=<compiler>  default release/fid.exe
#   CC=<compiler>   default zig cc
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
D=$(mktemp -d ./tests/_om75_check.XXXXXX)
trap 'rm -rf "$D"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

has() {
    if tr -d '\r' < "$2" | grep -qF -- "$3"; then ok "$1"; else bad "$1: no line with: $3"; sed 's/^/       | /' "$2" | head -8; fi
}
lacks() {
    if tr -d '\r' < "$2" | grep -qF -- "$3"; then bad "$1: has (wanted none): $3"; sed 's/^/       | /' "$2" | head -8; else ok "$1"; fi
}
line_of() { grep -n -- "$2" "$1" | head -1 | cut -d: -f1; }

# panic_run <src> <flags...>: builds to $D/prog.exe, runs it, writes
# stdout to $D/out.txt and stderr to $D/err.txt; echoes the exit status
panic_run() {
    local src="$1"
    shift
    rm -f "$D/prog.exe"
    if ! "$FID" ccompile "$src" "$@" -o "$D/prog.exe" > "$D/build.txt" 2>&1; then
        echo "build-failed"
        return
    fi
    "$D/prog.exe" > "$D/out.txt" 2> "$D/err.txt"
    echo $?
}

P=tests/tooling/om75/nested.fd
here=$(line_of "$P" "// panic here")
mid=$(line_of "$P" "// frame middle")
outl=$(line_of "$P" "// frame outer")
call=$(line_of "$P" "// call here")

# --- full: every frame, each with its call-site line (a --cc-opt 0 build) -----
st=$(panic_run "$P" --cc-opt 0 --panic full)
if [ "$st" = "1" ]; then ok "full: panics with status 1"; else bad "full: exit status $st (want 1)"; fi
has "full: the message" "$D/err.txt" "Panic: Vec index out of bounds"
has "full: middle's frame with the call's line" "$D/err.txt" "    middle at $P:$mid"
has "full: outer's frame with the call's line" "$D/err.txt" "    outer at $P:$outl"
has "full: main's frame with the call's line" "$D/err.txt" "    main at $P:$call"
has "full: a stack trace header" "$D/err.txt" "stack trace:"
cp "$D/err.txt" "$D/err-c0-full.txt"

# the place with its line on the default -O2 build (the frames inline into
# main there, so which frame carries the row is zig's business; that the
# place names a line is the mode's)
st=$(panic_run "$P" --panic full)
if [ "$st" = "1" ]; then ok "full -O2: panics with status 1"; else bad "full -O2: exit status $st (want 1)"; fi
if tr -d '\r' < "$D/err.txt" | grep -Eq "^Panic: Vec index out of bounds at $P:[0-9]+ in [A-Za-z_][A-Za-z_0-9]*$"; then
    ok "full -O2: the place has a line"
else
    bad "full -O2: no place with a line"; sed 's/^/       | /' "$D/err.txt" | head -4
fi
cp "$D/err.txt" "$D/err-full.txt"

# --- compact: the frames' functions and files, no line anywhere ---------------
st=$(panic_run "$P" --cc-opt 0 --panic compact)
if [ "$st" = "1" ]; then ok "compact: panics with status 1"; else bad "compact: exit status $st (want 1)"; fi
has "compact: the message" "$D/err.txt" "Panic: Vec index out of bounds"
has "compact: middle's frame" "$D/err.txt" "    middle ($P)"
has "compact: outer's frame" "$D/err.txt" "    outer ($P)"
has "compact: main's frame" "$D/err.txt" "    main ($P)"
lacks "compact: no call-site row" "$D/err.txt" "    main at $P:$call"
if grep -q " at $P:[0-9]" "$D/err.txt"; then bad "compact: a frame or the place carries a line"; else ok "compact: no line number anywhere"; fi

# --- minimal: the message and its line, no frames -----------------------------
st=$(panic_run "$P" --panic minimal)
if [ "$st" = "1" ]; then ok "minimal: panics with status 1"; else bad "minimal: exit status $st (want 1)"; fi
has "minimal: the message" "$D/err.txt" "Panic: Vec index out of bounds"
lacks "minimal: no stack trace header" "$D/err.txt" "stack trace:"
lacks "minimal: no frames" "$D/err.txt" "    main"
if [ "$(tr -d '\r' < "$D/err.txt" | grep -c .)" = "1" ]; then ok "minimal: one line of output"; else bad "minimal: $(tr -d '\r' < "$D/err.txt" | grep -c .) lines of output"; sed 's/^/       | /' "$D/err.txt" | head -6; fi

# --- the default is full ------------------------------------------------------
st=$(panic_run "$P")
if [ "$st" = "1" ]; then ok "default: panics with status 1"; else bad "default: exit status $st (want 1)"; fi
if diff -q --strip-trailing-cr "$D/err-full.txt" "$D/err.txt" > /dev/null; then
    ok "default: stderr is --panic full's byte for byte"
else
    bad "default: stderr differs from --panic full"
    diff --strip-trailing-cr "$D/err-full.txt" "$D/err.txt" | head -6
fi

# --- an unknown mode is refused ----------------------------------------------
if "$FID" ccompile "$P" --panic bogus -o "$D/bogus.exe" > "$D/bogus.txt" 2>&1; then
    bad "unknown: --panic bogus built"
else
    ok "unknown: --panic bogus is refused"
fi
has "unknown: the error names the modes" "$D/bogus.txt" "error: --panic bogus: the modes are full, compact and minimal"
[ -f "$D/bogus.exe" ] && bad "unknown: an executable was left behind" || ok "unknown: no executable"

# --- a check's panic (p_panic_ln): minimal is the message and its line -------
Q=tests/tooling/om75/div.fd
dhere=$(line_of "$Q" "// panic here")
st=$(panic_run "$Q" --panic minimal)
if [ "$st" = "1" ]; then ok "minimal div: panics with status 1"; else bad "minimal div: exit status $st (want 1)"; fi
has "minimal div: the message with its line" "$D/err.txt" "Panic: Division by zero at line $dhere"
if [ "$(tr -d '\r' < "$D/err.txt" | grep -c .)" = "1" ]; then ok "minimal div: one line of output"; else bad "minimal div: $(tr -d '\r' < "$D/err.txt" | grep -c .) lines"; sed 's/^/       | /' "$D/err.txt" | head -4; fi

# full keeps the place and the frames for a check's panic too
st=$(panic_run "$Q" --panic full)
has "full div: the message with its place" "$D/err.txt" "Panic: Division by zero at $Q:$dhere in compute"

echo "om75-panic-modes-check: $fails failed"
exit $fails

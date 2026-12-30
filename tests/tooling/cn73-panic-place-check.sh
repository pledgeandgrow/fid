#!/bin/bash
# CN73 (docs/roadmap/done/cons-roadmap.md): a panic names its place on every
# backend, with no external tool: "Panic: <message> at <file>:<line> in
# <function>", then "stack trace:" and a line per frame,
# "    <function> at <file>:<line>". The four programs of tests/tooling/cn73
# panic in a function of their own (an overflow, an index out of bounds, a
# call of panic, a division by zero); each marks the line that panics
# ("// panic here") and the line of main that calls it ("// call here").
#   run      (compiler/interp.fd)    place and every frame's line
#   emit     (pe_ir, Windows)        place and every frame's line
#   --nat    (nat_ir)                place and every frame's line
#   ccompile (C; CC, default zig cc) place and every frame's line (the
#                                    call-site rows, P_L: no per-call work;
#                                    the small functions are inlined at -O2)
#   ccompile --cc-opt 0 (c0)         the same, with nothing inlined
#   ccompile -g (cg)                 place and every frame's line (a frame
#                                    record per call: -g only, known bug 15)
#   FID=release/fid.exe bash tests/tooling/cn73-panic-place-check.sh
# Run from the repository root. Exit 0 when every check passes. BACKENDS
# (default "run emit nat c c0 cg") picks some.
FID=${FID:-release/fid.exe}
CC=${CC:-zig cc}
export CC
BACKENDS=${BACKENDS:-run emit nat c c0 cg}
D=$(mktemp -d ./tests/_cn73_check.XXXXXX)
D=${D#./}
trap 'rm -rf "$D"' EXIT
fail=0
has() {
    if tr -d '\r' < "$2" | grep -qF -- "$3"; then echo "ok   $1"; else echo "FAIL $1: no line with: $3"; sed 's/^/       | /' "$2" | head -12; fail=1; fi
}
declare -A MSG=([ovf]="Integer overflow on addition" [index]="Vec index out of bounds" [call]="too big" [div]="Division by zero")
declare -A FN=([ovf]=add [index]=get [call]=check [div]=d)
for t in ovf index call div; do
    P=tests/tooling/cn73/$t.fd
    here=$(grep -n "// panic here" "$P" | cut -d: -f1)
    call=$(grep -n "// call here" "$P" | cut -d: -f1)
    f=${FN[$t]}
    for b in $BACKENDS; do
        exe="$D/$t-$b.exe"
        case $b in
            run) "$FID" run "$P" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
            emit) "$FID" emit "$P" -o "$exe" > "$D/b.txt" 2>&1 && "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
            nat) "$FID" emit "$P" --nat -o "$exe" > "$D/b.txt" 2>&1 && "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
            c) "$FID" ccompile "$P" -o "$exe" > "$D/b.txt" 2>&1 && "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
            c0) "$FID" ccompile "$P" --cc-opt 0 -o "$exe" > "$D/b.txt" 2>&1 && "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
            cg) "$FID" ccompile "$P" -g -o "$exe" > "$D/b.txt" 2>&1 && "$exe" > "$D/out.txt" 2> "$D/err.txt"; code=$? ;;
        esac
        if [ $code -eq 1 ] && grep -qx "start" <(tr -d '\r' < "$D/out.txt"); then echo "ok   $t $b: prints start, exits 1"; else echo "FAIL $t $b: exit $code"; cat "$D/b.txt" "$D/err.txt" 2>/dev/null | head -8; fail=1; continue; fi
        has "$t $b: the message" "$D/err.txt" "Panic: ${MSG[$t]}"
        has "$t $b: its place" "$D/err.txt" " at $P:$here in $f"
        has "$t $b: the frame's line" "$D/err.txt" "    $f at $P:$here"
        has "$t $b: main's line" "$D/err.txt" "    main at $P:$call"
    done
done
exit $fail

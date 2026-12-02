#!/usr/bin/env bash
# FC16 (docs/roadmap/compiler-roadmap.md): identical-function folding is
# confirmed word for word (nat_ir.fd ng_mir_same), not on the two-hash key
# alone. FID_NAT_ON=foldcollide gives every function the same fold key, so
# a fold that trusted the key would run one function's body for another;
# with the exact compare the program prints what `fid run` prints. The
# inliners are off so the small functions stay functions.
#
#   FID=<a fid built from the tree> bash tests/nattools/fc16_fold_collide_check.sh
#   TARGETS="--nat x86_64-linux" (default: --nat on Windows, x86_64-linux elsewhere)
#
# Passing: the last line is "fc16_fold_collide_check: N ok, 0 failed".
set -u
FID="${FID:-release/fid.exe}"
OUT="${OUT:-${TMPDIR:-/tmp}/fc16_fold_collide}"
SRC="${SRC:-tests/nattools/fc16_fold_collide.fd}"
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) TARGETS="${TARGETS:---nat}" ;;
    *) TARGETS="${TARGETS:-x86_64-linux}" ;;
esac
mkdir -p "$OUT"
ok=0
failed=0
want="$("$FID" run "$SRC" 2>/dev/null)"
for t in $TARGETS; do
    exe="$OUT/fc16_$(echo "$t" | tr -d '-').exe"
    rm -f "$exe"
    if [ "$t" = "--nat" ]; then
        flags="--nat"
    else
        flags="--target $t"
    fi
    for mode in plain collide; do
        on=""
        if [ "$mode" = collide ]; then
            on="foldcollide"
        fi
        # shellcheck disable=SC2086
        if ! FID_NAT_ON="$on" FID_IROPT_OFF=inline,inline2,inlineclo "$FID" emit "$SRC" $flags -o "$exe" >"$exe.log" 2>&1; then
            echo "FAIL $t $mode: did not build (see $exe.log)"
            failed=$((failed + 1))
            continue
        fi
        got="$("$exe" 2>&1)"
        if [ "$got" = "$want" ]; then
            ok=$((ok + 1))
        else
            echo "FAIL $t $mode: output differs from fid run"
            echo "  want: $(echo "$want" | tr '\n' ' ')"
            echo "  got:  $(echo "$got" | tr '\n' ' ')"
            failed=$((failed + 1))
        fi
    done
done
echo "fc16_fold_collide_check: $ok ok, $failed failed"
[ "$failed" -eq 0 ]

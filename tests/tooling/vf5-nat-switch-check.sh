#!/usr/bin/env bash
# vf5-nat-switch-check.sh — llvm-roadmap VF5: the machine layer's
# argument-register hints (RA7, FID_NAT_OFF=arghint) and live-range
# splitting (RA4, FID_NAT_OFF=split) have directed tests of their own,
# tests/bootstrap/test_verify_nat_arghint.fd and
# tests/bootstrap/test_verify_nat_split.fd. scripts/verify/nat-pass-reach.py
# has no PLAN row for the two passes yet, so this script runs their matrix
# on the host machine layer (`emit --nat` on Windows, `emit --target
# x86_64-linux` elsewhere), one test after the other:
#   base    builds (also under FID_VERIFY=1), prints the file's expected
#           output, and agrees with `fid run`
#   off     FID_NAT_OFF=<pass>: the image changes (the test reaches the
#           pass) and the output stays the expected one (VF4)
#   mutant  FID_NAT_MUTATE=<pass>: the output changes (the mutant is
#           killed), and a FID_VERIFY=1 build of the mutant fails with the
#           checker's message (the register-allocation checker's
#           "argument register", the split checker ng_split_check's
#           "live-range split")
#   FID=<compiler>   default release/fid.exe
#   TARGET=nat|x86_64-linux  default nat on Windows, x86_64-linux elsewhere
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; *) HOST=linux ;; esac
TARGET=${TARGET:-$(case $HOST in windows) echo nat ;; *) echo x86_64-linux ;; esac)}
TMP=$(mktemp -d ./tests/_vf5_nat_check.XXXXXX)
TMP=${TMP#./}
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
EXE=""
[ "$HOST" = windows ] && EXE=".exe"

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

expected() { awk '/^\/\/ Expected output:/ { f = 1; next } f && /^\/\/ / { sub(/^\/\/ /, ""); print; next } f { exit }' "$1" | tr -d '\r'; }

# emit_run <src> <exe path> <log> [env assignments...] : build on $TARGET,
# run it, print the output (empty when the build fails)
emit_run() {
    local src="$1" exe="$2" log="$3"
    shift 3
    local targ=(--target "$TARGET")
    [ "$TARGET" = nat ] && targ=(--nat)
    if ! env "$@" "$FID" emit "$src" "${targ[@]}" -o "$exe" > "$log" 2>&1; then
        return 1
    fi
    "$exe" 2>&1 | tr -d '\r'
}

for spec in "test_verify_nat_arghint.fd arghint" "test_verify_nat_split.fd split"; do
    set -- $spec
    src=tests/bootstrap/$1
    pass=$2
    short=${pass}
    want="$(expected "$src")"
    [ -n "$want" ] || { bad "$short: no expected output block"; continue; }

    got=$(emit_run "$src" "$TMP/$short-base$EXE" "$TMP/$short-base.log")
    if [ "$got" = "$want" ]; then
        ok "$short base: expected output"
    else
        bad "$short base: output differs (want the Expected output block)"
        diff <(echo "$want") <(echo "$got") | head -6
    fi

    # the interpreter agrees (it runs no optimizer)
    igrun=$("$FID" run "$src" 2>&1 | tr -d '\r')
    if [ "$igrun" = "$want" ]; then
        ok "$short base: agrees with fid run"
    else
        bad "$short base: fid run differs"
        diff <(echo "$want") <(echo "$igrun") | head -6
    fi

    # FID_VERIFY=1: the base still builds (the verifiers accept it)
    if emit_run "$src" "$TMP/$short-vbase$EXE" "$TMP/$short-vbase.log" FID_VERIFY=1 > /dev/null; then
        ok "$short base: builds under FID_VERIFY=1"
    else
        bad "$short base: FID_VERIFY=1 build failed: $(grep -v '^\[' "$TMP/$short-vbase.log" | tail -2)"
    fi

    # the pass off: the image changes, the output does not
    if ! env FID_NAT_OFF=$pass "$FID" emit "$src" $( [ "$TARGET" = nat ] && echo --nat || echo --target "$TARGET") -o "$TMP/$short-off$EXE" > "$TMP/$short-off.log" 2>&1; then
        bad "$short off: build failed: $(grep -v '^\[' "$TMP/$short-off.log" | tail -2)"
    elif [ "$(sha256sum < "$TMP/$short-base$EXE")" = "$(sha256sum < "$TMP/$short-off$EXE")" ]; then
        bad "$short off: image unchanged (the pass is not reached)"
    else
        offrun=$("$TMP/$short-off$EXE" 2>&1 | tr -d '\r')
        if [ "$offrun" = "$want" ]; then
            ok "$short off: image changed, same output"
        else
            bad "$short off: output changed with the pass off"
            diff <(echo "$want") <(echo "$offrun") | head -6
        fi
    fi

    # the mutant: the output must change; under FID_VERIFY=1 the checker
    # must refuse the build
    if env FID_NAT_MUTATE=$pass "$FID" emit "$src" $( [ "$TARGET" = nat ] && echo --nat || echo --target "$TARGET") -o "$TMP/$short-mut$EXE" > "$TMP/$short-mut.log" 2>&1; then
        mutrun=$("$TMP/$short-mut$EXE" 2>&1 | tr -d '\r')
        if [ "$mutrun" != "$want" ]; then
            ok "$short mutant: output changed (killed)"
        else
            bad "$short mutant: SURVIVED (output unchanged)"
        fi
    else
        # a build that fails without the verifier is not a kill
        bad "$short mutant: build failed without FID_VERIFY=1: $(grep -v '^\[' "$TMP/$short-mut.log" | tail -2)"
    fi
    if env FID_VERIFY=1 FID_NAT_MUTATE=$pass "$FID" emit "$src" $( [ "$TARGET" = nat ] && echo --nat || echo --target "$TARGET") -o "$TMP/$short-mutv$EXE" > "$TMP/$short-mutv.log" 2>&1; then
        bad "$short mutant: FID_VERIFY=1 build passed (the checker missed it)"
    else
        what=$(grep -o 'argument register.*' "$TMP/$short-mutv.log" | head -1)
        [ -n "$what" ] || what=$(grep -o 'live-range split.*' "$TMP/$short-mutv.log" | head -1)
        if [ -n "$what" ]; then
            ok "$short mutant: the checker rejects it (${what:0:60})"
        else
            bad "$short mutant: FID_VERIFY=1 build failed without the checker's message: $(grep -v '^\[' "$TMP/$short-mutv.log" | tail -2)"
        fi
    fi
done

echo "vf5-nat-switch-check: $fails failed"
exit $fails

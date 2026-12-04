#!/usr/bin/env bash
# FC7 (docs/roadmap/compiler-roadmap.md): closure calls take the union
# clobber mask of their possible functions (compiler/nat_ir.fd
# ng_clo_set_id, ng_clo_set_mask; FID_NAT_OFF=cloclobber: every register).
#
#   FID=release/fid.exe bash tests/nattools/fc7_closure_clobber_check.sh
#
# tests/nattools/fc7_closure_clobber.fd (closures chosen at run time, made
# in loops, capture-less and counting ones, each called with values live
# across the call) is built natively for --nat Windows (on Windows),
# x86_64-linux and aarch64-linux (run through WSL on Windows, and qemu for
# AArch64; skipped when this host cannot run them), in two mid-end
# variants: the default, and FID_IROPT_OFF=closuredevirt,hofspec (the
# mid-end leaves every closure call to the backend). Per build:
#   - the output equals `fid run`'s, also built under FID_VERIFY=1 (the
#     allocation checker) and with FID_NAT_OFF=cloclobber;
#   - `--stats` prints "[cloclobber] N indirect calls, K with known closure
#     targets, M with a narrowed clobber mask": M > 0 in the
#     closuredevirt-off variant (the default variant's M is printed), and
#     K = M = 0 with FID_NAT_OFF=cloclobber.
# Known (Dec 4): with the default mid-end, `table` prints a wrong sum on
# every native backend, with the compiler of before FC7 too: closuredevirt
# turns a closure variable assigned in two `if`s into a call of the last
# closure assigned (repro: three capture-less closures, `var g = sq; if
# i % 3 == 1 { g = neg; } if i % 3 == 2 { g = tri; } println(g(i));`).
# That is an iropt.fd bug, not FC7's; the closuredevirt-off variant is
# the FC7 gate. KNOWN_CDEV=1 counts the default variant's output
# mismatches as notes instead of failures.
# Exit 0 when every check holds.
set -u
FID="${FID:-${1:-release/fid.exe}}"
SRC=tests/nattools/fc7_closure_clobber.fd
OUT="${OUT:-build/fc10/fc7}"
mkdir -p "$OUT"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
note() { echo "note $1"; }

HOST=linux
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; esac
WSL=""
# AGENTS.md Known Bug 28: wsl.exe is on PATH on every Windows, with no
# distribution installed too
if [ "$HOST" = windows ] && command -v wsl.exe >/dev/null 2>&1 && wsl.exe -e sh -c 'echo wsl-ok' 2>/dev/null | grep -q 'wsl-ok'; then WSL="wsl.exe -e"; fi

# run_exe <dir> <exe> <target>: the program's output; status 99 when this
# host cannot run it
run_exe() {
    local dir="$1" exe="$2" t="$3" q=""
    case "$t" in
        aarch64-linux) q=qemu-aarch64 ;;
    esac
    case "$t" in
        *-linux)
            if [ "$HOST" = windows ] && [ -z "$WSL" ]; then return 99; fi
            if [ -n "$q" ]; then
                if [ -n "$WSL" ]; then
                    (cd "$dir" && $WSL sh -c "command -v $q >/dev/null") || return 99
                elif ! command -v "$q" >/dev/null 2>&1; then
                    if [ "$(uname -m)" = "${t%%-*}" ]; then q=""; else return 99; fi
                fi
            elif [ "$HOST" = linux ] && [ "$(uname -m)" != x86_64 ]; then
                return 99
            fi
            (cd "$dir" && $WSL $q "./$exe" 2>&1 | tr -d '\r')
            ;;
        windows)
            [ "$HOST" = windows ] || return 99
            (cd "$dir" && "./$exe" 2>&1 | tr -d '\r')
            ;;
    esac
}

REF="$("$FID" run "$SRC" 2>&1 | tr -d '\r')"
WANT="$(sed -n '/^\/\/ Expected output:/,/^[^/]/p' "$SRC" | sed -n 's|^// \(.*\)|\1|p' | sed '1d')"
if [ "$REF" = "$WANT" ]; then ok "fid run prints the expected lines"; else bad "fid run differs from the file's expected lines"; fi

# stats <log>: "known narrowed" from the [cloclobber] line ("" when none)
stats() {
    sed -n 's/^\[cloclobber\] [0-9]* indirect calls, \([0-9]*\) with known closure targets, \([0-9]*\) with a narrowed clobber mask.*/\1 \2/p' "$1" | tail -1
}

TARGETS="x86_64-linux aarch64-linux"
[ "$HOST" = windows ] && TARGETS="windows $TARGETS"

for t in $TARGETS; do
    targ=(--target "$t"); ext=""
    if [ "$t" = windows ]; then targ=(--nat); ext=".exe"; fi
    for variant in cdoff default; do
        iro=""
        [ "$variant" = cdoff ] && iro="closuredevirt,hofspec"
        for mode in plain verify noclo; do
            name="fc7-$t-$variant-$mode"
            exe="$name$ext"
            rm -f "$OUT/$exe"
            # --stats on every build: it also turns the function cache off
            case "$mode" in
                plain)  env ${iro:+FID_IROPT_OFF=$iro} "$FID" emit "$SRC" "${targ[@]}" --stats -o "$OUT/$exe" > "$OUT/$name.log" 2>&1 ;;
                verify) env ${iro:+FID_IROPT_OFF=$iro} FID_VERIFY=1 "$FID" emit "$SRC" "${targ[@]}" --stats -o "$OUT/$exe" > "$OUT/$name.log" 2>&1 ;;
                noclo)  env ${iro:+FID_IROPT_OFF=$iro} FID_NAT_OFF=cloclobber "$FID" emit "$SRC" "${targ[@]}" --stats -o "$OUT/$exe" > "$OUT/$name.log" 2>&1 ;;
            esac
            if [ ! -s "$OUT/$exe" ]; then
                bad "$name: build failed: $(grep -v '^\[' "$OUT/$name.log" | tail -2 | tr '\n' ' ')"
                continue
            fi
            s="$(stats "$OUT/$name.log")"
            known="${s%% *}"; narrow="${s##* }"
            if [ -z "$s" ]; then
                bad "$name: no [cloclobber] line under --stats"
            elif [ "$mode" = noclo ]; then
                if [ "$known" = 0 ] && [ "$narrow" = 0 ]; then ok "$name: FID_NAT_OFF=cloclobber: no target sets, no narrowed mask"; else bad "$name: FID_NAT_OFF=cloclobber still reports $known known, $narrow narrowed"; fi
            elif [ "$variant" = cdoff ]; then
                if [ "$narrow" -gt 0 ] 2>/dev/null; then ok "$name: $known closure calls with known targets, $narrow narrowed"; else bad "$name: no narrowed closure call ($known known)"; fi
            else
                note "$name: $known closure calls with known targets, $narrow narrowed (default mid-end)"
            fi
            got="$(run_exe "$OUT" "$exe" "$t")"; st=$?
            if [ $st = 99 ]; then
                note "$name: built, not run (this host cannot run $t)"
            elif [ "$got" = "$REF" ]; then
                ok "$name: output equals fid run"
            elif [ "$variant" = default ] && [ "${KNOWN_CDEV:-0}" = 1 ]; then
                note "$name: output differs (known closuredevirt bug): $(diff <(echo "$REF") <(echo "$got") | grep '^>' | tr '\n' ' ')"
            else
                bad "$name: output differs from fid run: $(diff <(echo "$REF") <(echo "$got") | grep '^[<>]' | tr '\n' ' ')"
            fi
        done
    done
done

if [ $fails = 0 ]; then echo "fc7_closure_clobber_check: all checks hold"; else echo "fc7_closure_clobber_check: $fails failed"; fi
[ $fails = 0 ]

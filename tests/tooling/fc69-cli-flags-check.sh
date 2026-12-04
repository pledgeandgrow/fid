#!/usr/bin/env bash
# FC69: fid checks its command line once (compiler/cli.fd).
#  - every "--flag" literal of compiler/*.fd is in cli_known_flags (a flag
#    a stage reads but the list lacks would be rejected at dispatch);
#  - `fid run -v x.fd` runs x.fd (it took -v for the file), the program
#    not seeing the -v;
#  - `fid ccompile x.fd --relase` fails, suggesting --release;
#  - real flags across commands are accepted, and what follows the file of
#    `fid run` (the program's arguments) is not checked;
#  - `fid help` lists every command of the table, `fid help <cmd>` its
#    flags, and an unknown command names the closest one.
# Usage: FID=<fid> bash tests/tooling/fc69-cli-flags-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID="${1:-${FID:-release/fid.exe}}"
case "$FID" in /*|?:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
W="${TMPDIR:-/tmp}/fc69.$$"
mkdir -p "$W"
fails=0
ok()  { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

# --- the source: every flag literal is in the table ---------------------
known=" $(sed -n '/^pub fn cli_known_flags/,/^}/p' compiler/cli.fd | grep -o '"--[^"]*"' | head -1 | tr -d '"') "
missing=""
for f in $(grep -ohE '"--[a-zA-Z0-9][a-zA-Z0-9_-]*=?"' $(ls compiler/*.fd | grep -v '/cli.fd$') | tr -d '"' | sed 's/=$//' | sort -u); do
    case "$known" in *" $f "*) ;; *) missing="$missing $f" ;; esac
done
if [ -z "$missing" ]; then
    ok "every \"--flag\" literal of compiler/*.fd is in cli_known_flags"
else
    bad "flags read in compiler/*.fd but not in cli.fd cli_known_flags:$missing"
fi

cp tests/tooling/fc71_args_main.fd "$W/args.fd"
cp tests/bootstrap/hello.fd "$W/hello.fd"

# --- fid run -v x.fd ------------------------------------------------------
"$FID" run -v "$W/args.fd" a b > "$W/runv.out" 2> "$W/runv.err"
rc=$?
if [ "$rc" = 0 ] && tr -d '\r' < "$W/runv.out" | grep -qx "args: a b"; then
    ok "fid run -v x.fd a b: runs x.fd, the program gets a b"
else
    bad "fid run -v x.fd a b: rc $rc, out [$(head -c 200 "$W/runv.out")] err [$(head -c 300 "$W/runv.err")]"
fi
"$FID" run --max-steps 100000000 "$W/hello.fd" > "$W/runm.out" 2> "$W/runm.err"
rc=$?
if [ "$rc" = 0 ] && grep -q "Hello, Fides!" "$W/runm.out"; then
    ok "fid run --max-steps N x.fd: a flag with a value before the file"
else
    bad "fid run --max-steps N x.fd: rc $rc [$(head -c 300 "$W/runm.err")]"
fi
"$FID" run "$W/args.fd" --not-a-fid-flag x > "$W/runp.out" 2> "$W/runp.err"
rc=$?
if [ "$rc" = 0 ] && tr -d '\r' < "$W/runp.out" | grep -qx "args: --not-a-fid-flag x"; then
    ok "fid run x.fd --anything: the program's arguments are not checked"
else
    bad "fid run x.fd --not-a-fid-flag x: rc $rc out [$(head -c 200 "$W/runp.out")] err [$(head -c 200 "$W/runp.err")]"
fi

# --- an unknown flag ------------------------------------------------------
"$FID" ccompile "$W/hello.fd" --relase -o "$W/h.exe" > "$W/typo.out" 2> "$W/typo.err"
rc=$?
if [ "$rc" != 0 ] && grep -q -- "--relase" "$W/typo.err" && grep -q -- "'--release'" "$W/typo.err"; then
    ok "fid ccompile x.fd --relase: rejected, --release suggested"
else
    bad "fid ccompile x.fd --relase: rc $rc [$(head -c 300 "$W/typo.err")]"
fi
"$FID" --borrowck=warn --tmeout 5 check "$W/hello.fd" > "$W/gtypo.out" 2> "$W/gtypo.err"
rc=$?
if [ "$rc" != 0 ] && grep -q -- "'--timeout'" "$W/gtypo.err"; then
    ok "fid --tmeout 5 check: a global flag is checked too (--timeout suggested)"
else
    bad "fid --tmeout 5 check: rc $rc [$(head -c 300 "$W/gtypo.err")]"
fi

# --- real flags are accepted ----------------------------------------------
accept() {
    local what="$1"; shift
    "$@" > "$W/acc.out" 2> "$W/acc.err"
    local rc=$?
    if grep -q "unknown flag" "$W/acc.err"; then
        bad "$what: [$(grep "unknown flag" "$W/acc.err" | head -1)]"
    elif [ "$rc" != 0 ]; then
        bad "$what: rc $rc [$(head -c 300 "$W/acc.err")]"
    else
        ok "$what"
    fi
}
accept "check --time" "$FID" check "$W/hello.fd" --time
accept "--borrowck=warn --timeout 30 check" "$FID" --borrowck=warn --timeout 30 check "$W/hello.fd"
accept "--edition=2026 check --json" "$FID" --edition=2026 check "$W/hello.fd" --json
accept "dump-c --release" "$FID" dump-c "$W/hello.fd" --release
accept "dump-ir" "$FID" dump-ir "$W/hello.fd"
accept "opt --fn main" "$FID" opt "$W/hello.fd" --fn main
accept "run --release --max-recursion 1000" "$FID" run "$W/hello.fd" --release --max-recursion 1000
accept "run x.fd -- --x" "$FID" run "$W/hello.fd" -- --x
accept "lint --perf" "$FID" lint "$W/hello.fd" --perf
accept "emit --target x86_64-linux --no-cache -o" "$FID" emit "$W/hello.fd" --target x86_64-linux --no-cache -o "$W/h.elf"
accept "audit --stdlib" "$FID" audit "$W/hello.fd" --stdlib

# --- help -----------------------------------------------------------------
"$FID" help > "$W/help.out" 2> "$W/help.err"
rc=$?
help_text=$(cat "$W/help.out" "$W/help.err" | tr -d '\r')
nmiss=""
ncmd=0
for names in $(sed -n '/^pub fn cli_commands/,/^}/p' compiler/cli.fd | grep -o 't.push("[^|]*|' | sed -e 's/^t.push("//' -e 's/|$//'); do
    ncmd=$((ncmd + 1))
    line="fid $(printf '%s' "$names" | tr ',' '|')"
    if ! printf '%s\n' "$help_text" | grep -qF -- "$line"; then
        nmiss="$nmiss $names"
    fi
done
if [ "$rc" = 0 ] && [ "$ncmd" -gt 40 ] && [ -z "$nmiss" ]; then
    ok "fid help lists all $ncmd commands of the table"
else
    bad "fid help: rc $rc, $ncmd commands, not listed:$nmiss"
fi
"$FID" help ccompile > "$W/hc.out" 2>&1
if grep -q -- "--release" "$W/hc.out"; then
    ok "fid help ccompile lists its flags"
else
    bad "fid help ccompile: [$(head -c 200 "$W/hc.out")]"
fi
"$FID" ccompil "$W/hello.fd" > "$W/uc.out" 2>&1
rc=$?
if [ "$rc" != 0 ] && grep -q "Did you mean 'ccompile'" "$W/uc.out"; then
    ok "fid ccompil: the closest command is named"
else
    bad "fid ccompil: rc $rc [$(head -c 200 "$W/uc.out")]"
fi

rm -rf "$W"
if [ "$fails" -gt 0 ]; then
    echo "fc69-cli-flags-check: $fails failed"
    exit 1
fi
echo "fc69-cli-flags-check: all passed"

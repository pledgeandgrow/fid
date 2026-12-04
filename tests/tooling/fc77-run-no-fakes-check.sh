#!/usr/bin/env bash
# FC77 (docs/roadmap/compiler-roadmap.md): `fid run` does not fake TCP or
# SQLite. Before, p_socket_listen gave 1 and p_socket_accept 2, reads were
# empty, p_net_read always "read" 13 bytes, and the SQLite calls answered
# SQLITE_OK / SQLITE_DONE with no rows, so a program ran on and printed
# made-up results. Now each such call stops the program with a message
# naming the builtin and "needs a native build" (compiler/interp.fd
# interp_needs_native). The Unix-domain sockets the interpreter simulates in
# one process (p_unix_*, iux_*) are unchanged.
# Usage: bash tests/tooling/fc77-run-no-fakes-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID="${1:-${FID:-release/fid.exe}}"
case "$FID" in /*|?:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
W="${TMPDIR:-/tmp}/fc77.$$"
mkdir -p "$W"
trap 'rm -rf "$W"' EXIT
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }

# a TCP server: the listen must not "succeed"
cat > "$W/tcp.fd" <<'FD'
use http;

fn handle(req: HttpRequest) -> str {
    return build_response(200, "text/plain", "hi");
}

fn main() -> i64 {
    println("before listen");
    val served: bool = http_serve(18077, handle);
    if served {
        println("after listen: served");
    } else {
        println("after listen: refused");
    }
    return 0;
}
FD
# SQLite: the open must not "succeed"
cat > "$W/sql.fd" <<'FD'
use sqlite;

fn main() -> i64 {
    println("before open");
    val db: SQLite = SQLite::open(":memory:");
    println("after open");
    return 0;
}
FD

for prog in tcp sql; do
    "$FID" run "$W/$prog.fd" > "$W/$prog.out" 2>&1
    rc=$?
    if [ $rc -eq 0 ]; then
        bad "$prog: fid run exited 0 (a faked call let it finish)"
    else
        ok "$prog: fid run stops (exit $rc)"
    fi
    if grep -q "needs a native build" "$W/$prog.out"; then
        ok "$prog: the message says it needs a native build"
    else
        bad "$prog: no 'needs a native build' message"
        head -5 "$W/$prog.out"
    fi
    if grep -q "^after" "$W/$prog.out"; then
        bad "$prog: the program ran past the faked call"
    else
        ok "$prog: nothing after the call was printed"
    fi
done
grep -q "^before listen" "$W/tcp.out" && ok "tcp: the program ran up to the call" || bad "tcp: the program did not start"

[ $fail -eq 0 ] && echo "PASS fc77-run-no-fakes" || echo "FAIL fc77-run-no-fakes"
exit $fail

#!/bin/bash
# OM112 (docs/roadmap/optimisation-roadmap.md): repeated C compilation in
# one process gives what a fresh process gives. One `fid serve` process
# builds three programs in turn, with and without --size, twice over; the C
# of each request must be byte-identical to the C a fresh `fid ccompile` of
# the same request wrote (codegen_c.fd cg_reset_state, main.fd
# serve_reset_backend_state: the live sets, --size, register-all and the
# extern parameter casts of the request before). Only the C is compared: it
# is written before the C compiler runs, so a missing C compiler fails no
# check here.
#   FID=release/fid.exe bash tests/tooling/om112-serve-repeat-check.sh
# Run from the repository root.
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
TMP=$(mktemp -d)
# the paths go inside request lines, which Git Bash does not convert
if command -v cygpath >/dev/null 2>&1; then TMP=$(cygpath -m "$TMP"); fi
trap 'rm -rf "$TMP"' EXIT
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }

# a: a dead function and a dead global whose initializer names a function
cat > "$TMP/a.fd" <<'FD'
var g_dead: str = "a_named_by_dead_global";

fn a_named_by_dead_global() -> i64 {
    return 7;
}

fn a_never_called() -> i64 {
    println("a dead string");
    return 1;
}

fn a_sum(n: i64) -> i64 {
    var s: i64 = 0;
    var i: i64 = 1;
    while i <= n {
        s = s + i;
        i = i + 1;
    }
    return s;
}

fn main() -> i64 {
    println(int_to_str(a_sum(10)));
    return 0;
}
FD
# b: a trait object (dyn edges), a live global with a non-literal initializer
cat > "$TMP/b.fd" <<'FD'
cap Shape {
    fn area(self) -> i64;
}

struct Sq {
    s: i64,
}

impl Shape for Sq {
    pub fn area(self: Sq) -> i64 {
        return self.s * self.s;
    }
}

var g_base: Vec<i64> = Vec::new();

fn b_unused_helper(x: i64) -> i64 {
    return x * 3;
}

fn main() -> i64 {
    g_base.push(4);
    val sh = Sq { s: g_base.get(0) } as dyn Shape;
    println(int_to_str(sh.area()));
    return 0;
}
FD
# c: a function only a string names (spawn by name)
cat > "$TMP/c.fd" <<'FD'
fn c_worker(n: i64) -> i64 {
    return n + 1;
}

fn c_dead() -> i64 {
    return 0;
}

fn main() -> i64 {
    val t = p_thread_spawn("c_worker", 1, 41);
    println(int_to_str(p_future_poll(t)));
    return 0;
}
FD

# the requests, in the order the server gets them
REQS=(
    "a plain"
    "b plain"
    "a size"
    "c plain"
    "b size"
    "a plain"
    "c size"
    "b plain"
)
req_args() {
    local prog=$1 mode=$2 tag=$3
    local extra=""
    [ "$mode" = size ] && extra=" --size"
    echo "$TMP/$prog.fd -o $TMP/$tag.exe --no-cache$extra"
}

# fresh processes: one ccompile per request
i=0
for r in "${REQS[@]}"; do
    set -- $r
    tag="r$i-$1-$2"
    "$FID" ccompile $(req_args "$1" "$2" "$tag") > "$TMP/$tag.fresh.log" 2>&1
    if [ -s "$TMP/$tag.c" ]; then
        mv "$TMP/$tag.c" "$TMP/$tag.fresh.c"
    else
        bad "fresh ccompile of request $i ($r) wrote no C"
        head -12 "$TMP/$tag.fresh.log" | sed 's/^/     /'
    fi
    rm -f "$TMP/$tag.exe"
    i=$((i + 1))
done

# one serve process: the same requests in turn
coproc SRV { "$FID" serve 2>"$TMP/serve.err"; }
ask() {
    echo "$1" >&"${SRV[1]}"
    local l
    while IFS= read -r l <&"${SRV[0]}"; do
        l=${l%$'\r'}
        case "$l" in done*) break ;; esac
    done
}
i=0
for r in "${REQS[@]}"; do
    set -- $r
    tag="r$i-$1-$2"
    ask "ccompile $(req_args "$1" "$2" "$tag")"
    if [ ! -s "$TMP/$tag.c" ]; then
        bad "serve request $i ($r) wrote no C"
    elif [ -s "$TMP/$tag.fresh.c" ] && cmp -s "$TMP/$tag.c" "$TMP/$tag.fresh.c"; then
        ok "request $i ($r): the C is the fresh process's, byte for byte"
    else
        bad "request $i ($r): the C differs from a fresh process's"
        diff "$TMP/$tag.fresh.c" "$TMP/$tag.c" | head -8
    fi
    i=$((i + 1))
done
echo "quit" >&"${SRV[1]}"
wait 2>/dev/null
if [ $fail -ne 0 ] && [ -s "$TMP/serve.err" ]; then
    echo "--- serve diagnostics ---"
    tail -30 "$TMP/serve.err" | sed 's/^/     /'
fi

# the pruning still prunes inside serve (not a fallback that keeps all)
if [ -s "$TMP/r0-a-plain.c" ] && ! grep -q "a_never_called(" "$TMP/r0-a-plain.c"; then
    ok "a dead function is absent from the served C"
else
    bad "the served C keeps a dead function"
fi
if [ -s "$TMP/r2-a-size.c" ] && ! grep -q "__p_prof_anchor" "$TMP/r2-a-size.c" && [ -s "$TMP/r5-a-plain.c" ] && grep -q "__p_prof_anchor" "$TMP/r5-a-plain.c"; then
    ok "--size of one request does not carry over to the next"
else
    bad "--size leaked into a later request, or did not apply"
fi
[ $fail -eq 0 ] && echo "PASS om112-serve-repeat" || echo "FAIL om112-serve-repeat"
exit $fail

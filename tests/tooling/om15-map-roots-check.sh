#!/usr/bin/env bash
# OM15: map construction follows reachable map types/operations and map
# printing follows reachable map prints. Generic Vec helpers alone must not
# keep either HashMap_new or HashMap_to_str. Run from the repository root:
#   FID=build/goal-om15/fid.exe bash tests/tooling/om15-map-roots-check.sh
# If no host C compiler is on PATH, Windows hosts use WSL's cc for execution.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
TMP=${TMPDIR:-/tmp}/fid-om15-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

cat > "$TMP/vec.fd" <<'FD'
fn main() {
    var v: Vec<i64> = Vec::new();
    v.push(4);
    v.push(7);
    println(v);
    println(v.pop());
    println(v.len());
}
FD

cat > "$TMP/map-use.fd" <<'FD'
fn main() {
    var m: HashMap<str, i64> = HashMap::new();
    m.insert("answer", 42);
    println(m.len());
    println(m.get("answer"));
}
FD

dump_c() {
    local src=$1 tag=$2
    shift 2
    if ! env "$@" "$FID" dump-c "$src" --no-cache > "$TMP/$tag.c" 2> "$TMP/$tag.err"; then
        bad "$tag: dump-c failed"
        sed 's/^/     /' "$TMP/$tag.err" | head -12
        return 1
    fi
    return 0
}

has_fn() {
    grep -Eq "^static [^;]*$2\\([^;]*\\) \\{" "$1"
}

expect_fn() {
    local want=$1 file=$2 fn=$3 label=$4
    if [ "$want" = yes ]; then
        if has_fn "$file" "$fn"; then ok "$label: $fn is present"; else bad "$label: $fn is missing"; fi
    else
        if has_fn "$file" "$fn"; then bad "$label: $fn is present"; else ok "$label: $fn is absent"; fi
    fi
}

run_c() {
    local tag=$1 expected=$2
    local bin="$TMP/$tag.bin"
    if command -v cc >/dev/null 2>&1; then
        if ! cc -std=gnu99 -O0 -w "$TMP/$tag.c" -o "$bin" -lm -lpthread -ldl > "$TMP/$tag.cc.log" 2>&1; then
            bad "$tag: C build failed"
            tail -12 "$TMP/$tag.cc.log" | sed 's/^/     /'
            return
        fi
    elif command -v wsl.exe >/dev/null 2>&1 && command -v cygpath >/dev/null 2>&1; then
        local wc wb
        wc=$(cygpath -m "$TMP/$tag.c")
        wb=$(cygpath -m "$bin")
        if ! wsl.exe sh -c 'c=$(wslpath -a "$1") && b=$(wslpath -a "$2") && cc -std=gnu99 -O0 -w "$c" -o "$b" -lm -lpthread -ldl' sh "$wc" "$wb" > "$TMP/$tag.cc.log" 2>&1; then
            bad "$tag: WSL C build failed"
            tail -12 "$TMP/$tag.cc.log" | sed 's/^/     /'
            return
        fi
    else
        bad "$tag: no C compiler or WSL C compiler"
        return
    fi
    local got
    if command -v wsl.exe >/dev/null 2>&1 && ! command -v cc >/dev/null 2>&1; then
        got=$(wsl.exe "$(wsl.exe wslpath -a "$(cygpath -m "$bin")" | tr -d '\r')" 2>&1)
    else
        got=$("$bin" 2>&1)
    fi
    if [ "$got" = "$expected" ]; then
        ok "$tag: compiled output matches"
    else
        bad "$tag: expected [$expected], got [$got]"
    fi
}

# The existing hello and a program that constructs, prints and pops a Vec must
# carry no map constructor or map formatter.
if dump_c tests/bootstrap/hello.fd hello; then
    expect_fn no "$TMP/hello.c" HashMap_new hello
    expect_fn no "$TMP/hello.c" HashMap_to_str hello
    run_c hello 'Hello, Fides!50y is big'
fi
if dump_c "$TMP/vec.fd" vec; then
    expect_fn no "$TMP/vec.c" HashMap_new vec
    expect_fn no "$TMP/vec.c" HashMap_to_str vec
    run_c vec $'[4, 7]\n7\n1'
fi

# A map that is never printed needs construction, not the map formatter.
if dump_c "$TMP/map-use.fd" map-use; then
    expect_fn yes "$TMP/map-use.c" HashMap_new map-use
    expect_fn no "$TMP/map-use.c" HashMap_to_str map-use
    run_c map-use $'1\n42'
fi

# Direct map printing roots the formatter; explain reports that exact root.
if dump_c tests/bootstrap/test_print_map.fd map-print; then
    expect_fn yes "$TMP/map-print.c" HashMap_new map-print
    expect_fn yes "$TMP/map-print.c" HashMap_to_str map-print
    run_c map-print '{alice: 30, bob: 25}'
    if "$FID" explain tests/bootstrap/test_print_map.fd --reach HashMap_to_str > "$TMP/reach.out" 2>&1 && grep -qF "a reachable print of a map calls HashMap_to_str by name (OM15)" "$TMP/reach.out"; then
        ok "map-print: explain identifies the typed print root"
    else
        bad "map-print: explain did not identify the typed print root"
        head -12 "$TMP/reach.out" | sed 's/^/     /'
    fi
fi

# The type of the pop result must retain the empty-map constructor even though
# this program never constructs a map directly and never prints one.
if dump_c tests/bootstrap/test_bg309_pop_empty_vec_of_vecs.fd nested-empty; then
    expect_fn yes "$TMP/nested-empty.c" HashMap_new nested-empty
    expect_fn no "$TMP/nested-empty.c" HashMap_to_str nested-empty
    run_c nested-empty $'len 0\npushed 1\nlen 0\nmap 0\nback 2 0'
fi

# Compatibility switch: the previous unconditional map roots remain available.
if dump_c tests/bootstrap/hello.fd all-roots FID_C_RT_ROOTS=all; then
    expect_fn yes "$TMP/all-roots.c" HashMap_new all-roots
    expect_fn yes "$TMP/all-roots.c" HashMap_to_str all-roots
fi

if [ "$fails" -eq 0 ]; then
    echo "PASS om15-map-roots"
else
    echo "FAIL om15-map-roots ($fails checks)"
fi
exit "$fails"

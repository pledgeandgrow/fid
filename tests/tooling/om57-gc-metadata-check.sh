#!/usr/bin/env bash
# OM57: linker GC must retain logical traces, crash handling and unwind data.
# Run natively, or from Windows with TARGET=x86_64-linux and a CC that emits ELF.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
FID=${FID:-release/fid.exe}
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; Linux) HOST=linux ;; *) HOST=other ;; esac
TARGET=${TARGET:-}
if [ -z "$TARGET" ]; then
    case "$HOST" in windows) TARGET=x86_64-windows ;; linux) TARGET=x86_64-linux ;; esac
fi
target_flags=()
[ -n "$TARGET" ] && target_flags=(--target "$TARGET")
case "$TARGET" in *windows*) X=.exe ;; *) X="" ;; esac
export CC=${CC:-zig cc}
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-0}
D=$(mktemp -d ./tests/_om57_check.XXXXXX)
trap 'rm -rf "$D"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

run_exe() {
    if [ "$TARGET" = x86_64-linux ] && [ "$HOST" = windows ]; then
        local p
        p=$(cygpath -m "$1")
        wsl.exe -e bash -c 'p=$(wslpath -a "$1"); cd "$(dirname "$p")"; exec "./$(basename "$p")"' _ "$p"
    else
        "$1"
    fi
}

cat > "$D/panic.fd" <<'FD'
fn deep(v: Vec<i64>, i: i64, n: i64) -> i64 {
    if n > 0 {
        return deep(v, i, n - 1);
    }
    return v.get(i);
}
fn main() {
    var v: Vec<i64> = Vec::new();
    v.push(1);
    print(deep(v, 5, 3));
}
FD
cat > "$D/overflow.fd" <<'FD'
fn deep(n: i64) -> i64 {
    return deep(n + 1) + 1;
}
fn main() {
    println(deep(0));
}
FD

build() {
    local gc=$1 src=$2 out=$3 log=$4
    # ${a[@]+"${a[@]}"}: bash 3.2 (macOS) calls an empty array unbound under set -u
    FID_C_GC=$gc "$FID" ccompile "$src" ${target_flags[@]+"${target_flags[@]}"} --no-cache -o "$out" > "$log" 2>&1
}

compare_panic() {
    local label=$1 src=$2 required=$3
    if ! build 1 "$src" "$D/$label-gc$X" "$D/$label-gc.cc"; then
        bad "$label: GC build failed"; head -8 "$D/$label-gc.cc"; return
    fi
    if ! build 0 "$src" "$D/$label-nogc$X" "$D/$label-nogc.cc"; then
        bad "$label: non-GC build failed"; head -8 "$D/$label-nogc.cc"; return
    fi
    run_exe "$D/$label-gc$X" > "$D/$label-gc.out" 2> "$D/$label-gc.err"
    local grc=$?
    run_exe "$D/$label-nogc$X" > "$D/$label-nogc.out" 2> "$D/$label-nogc.err"
    local nrc=$?
    # addresses differ between the two builds; -i.bak and no \+ for BSD sed
    for f in "$D/$label-gc.out" "$D/$label-gc.err" "$D/$label-nogc.out" "$D/$label-nogc.err"; do
        sed -i.bak 's/0x[0-9a-fA-F][0-9a-fA-F]*/0xADDR/g' "$f" && rm -f "$f.bak"
    done
    if [ $grc -eq 0 ] || [ $grc -ne $nrc ]; then
        bad "$label: exit status differs ($grc GC, $nrc non-GC)"
    elif ! cmp -s "$D/$label-gc.out" "$D/$label-nogc.out" || ! cmp -s "$D/$label-gc.err" "$D/$label-nogc.err"; then
        bad "$label: output or trace differs under GC"
    elif ! grep -q "$required" "$D/$label-gc.err"; then
        bad "$label: retained trace does not name $required"
    else
        ok "$label: status, output and $required trace identical with GC"
    fi
}

compare_panic nested-panic "$D/panic.fd" deep
compare_panic foreign-thread tests/tooling/om8/thread.fd work

# The crash handler and its stack walker must survive GC as well as p_panic.
if build 1 "$D/overflow.fd" "$D/overflow$X" "$D/overflow.cc"; then
    run_exe "$D/overflow$X" > "$D/overflow.out" 2> "$D/overflow.err"
    rc=$?
    if [ $rc -ne 0 ] && grep -q "Stack overflow" "$D/overflow.err" && grep -q "deep" "$D/overflow.err"; then
        ok "stack-overflow crash handler and deep frame survive GC"
    else
        bad "stack-overflow crash report missing under GC (exit $rc)"; head -12 "$D/overflow.err"
    fi
else
    bad "stack-overflow GC build failed"; head -8 "$D/overflow.cc"
fi

# On ELF, separately verify that the platform unwinder and the logical tables
# were not collected. This is metadata evidence in addition to execution.
if [ "$TARGET" = x86_64-linux ] && [ -f "$D/nested-panic-gc$X" ]; then
    p=$(cygpath -m "$D/nested-panic-gc$X" 2>/dev/null || echo "$D/nested-panic-gc$X")
    if [ "$HOST" = windows ]; then
        wsl.exe -e bash -c 'p=$(wslpath -a "$1"); readelf -S "$p"; nm -a "$p"' _ "$p" > "$D/elf.txt" 2>&1
    else
        readelf -S "$D/nested-panic-gc$X" > "$D/elf.txt" 2>&1
        nm -a "$D/nested-panic-gc$X" >> "$D/elf.txt" 2>&1
    fi
    if grep -q '\.eh_frame' "$D/elf.txt" && grep -q '__p_fns' "$D/elf.txt" && grep -q '__p_lt' "$D/elf.txt"; then
        ok "ELF .eh_frame, __p_fns and __p_lt survive GC"
    else
        bad "ELF unwind/logical metadata missing after GC"
    fi
fi

echo "om57-gc-metadata-check: $fails failed"
exit $fails

#!/bin/bash
# mem-early-check.sh [FID]: `fid emit` frees what it needs no more (syntax
# trees once lowered, a function's IR once its code exists) and writes its
# cache records out as they are made. None of it may change the output:
# every program is built plainly (FID_MEM_EARLY=0, no cache, one thread) and
# with all of it on, with small limits so that small programs take the same
# paths as big ones; then again from the caches it wrote.
#   PROGS="a.fd b.fd" JOBS=4 bash tests/tooling/mem-early-check.sh fid.exe
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
JOBS="${JOBS:-4}"
W="$(cygpath -m "$(mktemp -d)" 2>/dev/null || mktemp -d)"
trap 'rm -rf "$W"' EXIT
PROGS="${PROGS:-tests/bootstrap/hello.fd tests/bootstrap/test_hpack.fd tests/bootstrap/test_tzif.fd tests/bootstrap/test_std_acme.fd tests/bootstrap/test_tg21_vec_f32_compact.fd tests/bootstrap/test_shared_str_threads.fd $(ls tests/bootstrap/*dyn*.fd tests/bootstrap/*trait*.fd 2>/dev/null | grep -v _fail | head -8)}"

one() {
    p="$1"; n="$(basename "$p" .fd)"; d="$W/$n"; mkdir -p "$d"
    if ! FID_MEM_EARLY=0 FID_PE_PAR=0 "$FID" emit "$p" --no-cache -o "$d/ref.exe" > "$d/ref.log" 2>&1; then
        echo "skip $n (not built)"; return
    fi
    # no cache: freed early, on four threads and on one
    for t in 4 1; do
        FID_PE_PAR=$t "$FID" emit "$p" --no-cache -o "$d/t$t.exe" > "$d/t$t.log" 2>&1
        cmp -s "$d/ref.exe" "$d/t$t.exe" || { echo "FAIL $n: freed early, $t thread(s): another image"; return; }
    done
    # the caches, written in parts; what a stopped build left must go
    echo junk > "$d/c.exe.fides-irocache.1.part"
    printf '%s' "$d/c.exe.fides-irocache.1.part" > "$d/c.exe.fides-irocache.tmp"
    for step in cold warm; do
        rm -f "$d/c.exe" "$d/c.exe.fides-stamp"
        FID_CACHE_SPILL=1000 FID_PE_PAR=4 FID_IROCACHE_STATS=1 FID_PE_FNCACHE_STATS=1 "$FID" emit "$p" -o "$d/c.exe" > "$d/$step.log" 2>&1
        cmp -s "$d/ref.exe" "$d/c.exe" || { echo "FAIL $n: $step cache, written in parts: another image"; return; }
    done
    grep -q 'irocache\] [1-9][0-9]* hits, 0 misses' "$d/warm.log" || { echo "FAIL $n: optimizer cache: $(grep -m1 'irocache\] [0-9]' "$d/warm.log" | cut -c1-120)"; return; }
    grep -q 'fncache: [1-9][0-9]* hits, 0 misses' "$d/warm.log" || { echo "FAIL $n: code cache: $(grep -m1 'fncache: ' "$d/warm.log" | cut -c1-120)"; return; }
    left="$(ls "$d" | grep -E '\.(part|tmp)$' | tr '\n' ' ')"
    [ -z "$left" ] || { echo "FAIL $n: left behind: $left"; return; }
    # a code cache cut short is not used
    f="$d/c.exe.fides-fncache.pe"
    head -c $(( $(stat -c %s "$f") - 9 )) "$f" > "$f.cut" && mv "$f.cut" "$f"
    rm -f "$d/c.exe" "$d/c.exe.fides-stamp"
    FID_PE_FNCACHE_STATS=1 "$FID" emit "$p" -o "$d/c.exe" > "$d/cut.log" 2>&1
    cmp -s "$d/ref.exe" "$d/c.exe" || { echo "FAIL $n: a code cache cut short: another image"; return; }
    grep -q 'fncache: 0 hits' "$d/cut.log" || { echo "FAIL $n: a code cache cut short was used"; return; }
    echo "ok $n"
}
export -f one; export FID W
printf '%s\n' $PROGS | xargs -P "$JOBS" -I{} bash -c 'one {}' | tee "$W/res"
if "$FID" run tests/tooling/mem_fit_unit.fd 2>&1 | grep -q 'mem_fit ok'; then echo "ok mem_fit" | tee -a "$W/res"; else echo "FAIL mem_fit" | tee -a "$W/res"; fi
bad=$(grep -c '^FAIL' "$W/res")
echo "mem-early-check: $(grep -c '^ok' "$W/res") ok, $bad failed, $(grep -c '^skip' "$W/res") skipped"
[ "$bad" -eq 0 ]

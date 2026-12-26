#!/bin/bash
# mem-modes-check.sh [FID]: --memory=low|auto and --max-memory change
# how much memory a build takes, never what it makes. Every program is built
# in each mode, without a cache and from an empty one; the caches of one mode
# serve the others, and none of the flags makes an output out of date.
#   PROGS="a.fd b.fd" JOBS=4 bash tests/tooling/mem-modes-check.sh fid.exe
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-release/fid.exe}"
JOBS="${JOBS:-4}"
W="$(cygpath -m "$(mktemp -d)" 2>/dev/null || mktemp -d)"
trap 'rm -rf "$W"' EXIT
T=tests/bootstrap
PROGS="${PROGS:-$T/hello.fd $T/test_hpack.fd $T/test_std_acme.fd $T/test_std_pv_model.fd $T/test_tg21_vec_f32_compact.fd $T/test_shared_str_threads.fd $T/test_bg184_dyn_struct_result.fd $T/test_bg144_trait_method_collision.fd}"
unset FID_MEMORY FID_MAX_MEMORY FID_MEM_EARLY FID_PE_PAR

one() {
    p="$1"; n="$(basename "$p" .fd)"; d="$W/$n"; mkdir -p "$d"
    if ! FID_MEM_EARLY=0 FID_PE_PAR=0 "$FID" emit "$p" --no-cache -o "$d/ref.exe" > "$d/ref.log" 2>&1; then
        echo "FAIL $n: not built: $(grep -a -m1 -i error "$d/ref.log")"; return
    fi
    k=0
    # --max-memory=1M: no room at all, so auto takes one thread
    for m in --memory=low --memory=auto --max-memory=1M "--max-memory 64G"; do
        k=$((k + 1))
        "$FID" emit "$p" $m --no-cache -o "$d/m$k.exe" > "$d/m$k.log" 2>&1
        cmp -s "$d/ref.exe" "$d/m$k.exe" || { echo "FAIL $n: $m made another program"; return; }
    done
    # an empty cache filled in one mode, read in the next
    for m in low auto low; do
        rm -f "$d/c.exe" "$d/c.exe.fides-stamp"
        FID_MEMORY=$m "$FID" emit "$p" -o "$d/c.exe" > "$d/c.log" 2>&1
        cmp -s "$d/ref.exe" "$d/c.exe" || { echo "FAIL $n: FID_MEMORY=$m with the caches made another program"; return; }
    done
    # the same build in another mode is up to date
    for m in --memory=low "--max-memory 3G"; do
        "$FID" emit "$p" $m -o "$d/c.exe" > "$d/u.log" 2>&1
        grep -aq 'up to date' "$d/u.log" || { echo "FAIL $n: $m made the output out of date"; return; }
    done
    echo "ok $n"
}

flags() {
    H=$T/hello.fd
    for bad in --memory=fast --max-memory=lots --max-memory=0G --max-memory=2048; do
        if "$FID" emit $H $bad --no-cache -o "$W/bad.exe" > "$W/bad.log" 2>&1 || ! grep -aq "error: --m" "$W/bad.log"; then
            echo "FAIL flags: $bad was not refused"; return
        fi
    done
    # after `--` the words are the program's
    if ! "$FID" run $H -- --memory=quick > "$W/arg.log" 2>&1; then
        echo "FAIL flags: --memory after -- was read as fid's"; return
    fi
    # `fid run --max-memory <MB>` is another flag: the program's own limit
    if ! "$FID" run --max-memory 0 $H > "$W/run.log" 2>&1; then
        echo "FAIL flags: fid run --max-memory 0 no longer works"; return
    fi
    echo "ok flags"
}

unit() {
    if "$FID" run tests/tooling/mem_modes_unit.fd 2>&1 | grep -q 'mem_modes ok'; then
        echo "ok unit"
    else
        echo "FAIL unit: mem_modes_unit.fd"
    fi
}

{
    flags & unit &
    for p in $PROGS; do
        while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do wait -n; done
        one "$p" &
    done
    wait
} | tee "$W/all.log"
bad=$(grep -c '^FAIL' "$W/all.log"); good=$(grep -c '^ok' "$W/all.log")
echo "mem-modes-check: $good ok, $bad failed"
[ "$bad" = 0 ] && [ "$good" -gt 2 ]

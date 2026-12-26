#!/usr/bin/env bash
# FC8: current-source nat_ir MIR preparation/allocation worker checks.
# Run from the repository root:
#   bash tests/nattools/fc8_par_alloc_check.sh [fid]
# FC8_BENCH=1 adds three interleaved 0/1/4-worker timing rounds.  The
# fixture sizes are FC8_BENCH_FUNCS (64) and FC8_BENCH_OPS (500); its
# independent functions omit work-to-leaf calls unless FC8_BENCH_DEPS=1.
set -u

FID="${1:-release/fid-dev.exe}"
OUT="${FC8_GATE_OUT:-build/fc8/gate}"
EXE="$OUT/fc8_par_alloc_unit.exe"
FUNCS="${FC8_GATE_FUNCS:-8}"
OPS="${FC8_GATE_OPS:-120}"
mkdir -p "$OUT"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
if "$PY" tests/nattools/par_emit_globals.py --self-test . >"$OUT/globals.log" 2>&1; then
    ok "worker global-write scan and mutation self-test"
else
    bad "worker global-write scan (see $OUT/globals.log)"
fi

if "$FID" check compiler/nat_ir.fd >"$OUT/check-nat_ir.log" 2>&1; then
    ok "compiler/nat_ir.fd type/borrow/effect check"
else
    bad "compiler/nat_ir.fd check (see $OUT/check-nat_ir.log)"
fi
if "$FID" check tests/nattools/fc8_par_alloc_unit.fd >"$OUT/check-harness.log" 2>&1; then
    ok "FC8 current-source harness check"
else
    bad "FC8 harness check (see $OUT/check-harness.log)"
fi
if ! FID_PE_PAR=1 "$FID" emit tests/nattools/fc8_par_alloc_unit.fd -o "$EXE" >"$OUT/build-harness.log" 2>&1; then
    bad "FC8 harness native emission (see $OUT/build-harness.log)"
    echo "$fails failure(s)"
    exit 1
fi
ok "FC8 harness emitted; it executes the imported compiler/nat_ir.fd"

# run_image <name> <workers|default> <variant> <cache> [extra env ...]
run_image() {
    local name="$1" workers="$2" variant="$3" cache="$4"
    shift 4
    local img="$OUT/$name.img" log="$OUT/$name.log"
    if [ "$workers" = default ]; then
        env -u FID_NAT_PAR -u FID_NAT_ON -u FID_NAT_OFF -u FID_NAT_DUMP \
            -u FID_NAT_MUTATE -u FID_VERIFY \
            FC8_FUNCS="$FUNCS" FC8_OPS="$OPS" FC8_VARIANT="$variant" FC8_DEPS=1 \
            FC8_OUT="$img" FID_FNCACHE="$cache" "$@" "$EXE" >"$log" 2>&1
    else
        env -u FID_NAT_ON -u FID_NAT_OFF -u FID_NAT_DUMP \
            -u FID_NAT_MUTATE -u FID_VERIFY \
            FC8_FUNCS="$FUNCS" FC8_OPS="$OPS" FC8_VARIANT="$variant" FC8_DEPS=1 \
            FC8_OUT="$img" FID_NAT_PAR="$workers" FID_FNCACHE="$cache" \
            "$@" "$EXE" >"$log" 2>&1
    fi
    if [ "$?" -eq 0 ]; then
        ok "$name image generated"
    else
        bad "$name generation (see $log)"
        return 1
    fi
}

same() {
    local image="$1" reference="$2" label="$3"
    if [ -f "$image" ] && [ -f "$reference" ] && cmp -s "$image" "$reference"; then
        ok "$label: byte-identical"
    else
        bad "$label: images differ or are missing"
    fi
}

run_image cache-off-0 0 0 off
run_image cache-off-1 1 0 off
run_image cache-off-4 4 0 off
run_image cache-off-default default 0 off
same "$OUT/cache-off-1.img" "$OUT/cache-off-0.img" "cache off, 0 versus 1 worker"
same "$OUT/cache-off-4.img" "$OUT/cache-off-0.img" "cache off, 0 versus 4 workers"
same "$OUT/cache-off-default.img" "$OUT/cache-off-4.img" "unset FID_NAT_PAR defaults to 4 workers"

run_image variant-1-reference 0 1 off
for n in 1 4; do
    cache="$OUT/cache-$n.bin"
    rm -f "$cache"
    run_image "cache-$n-cold" "$n" 0 "$cache"
    run_image "cache-$n-warm" "$n" 0 "$cache"
    same "$OUT/cache-$n-cold.img" "$OUT/cache-off-0.img" "cold cache, $n worker(s)"
    same "$OUT/cache-$n-warm.img" "$OUT/cache-off-0.img" "warm cache, $n worker(s)"

    # A quarter of leaf/work pairs change; main and the other pairs hit.
    run_image "cache-$n-mixed" "$n" 1 "$cache"
    run_image "cache-$n-mixed-warm" "$n" 1 "$cache"
    same "$OUT/cache-$n-mixed.img" "$OUT/variant-1-reference.img" "partially invalidated cache, $n worker(s)"
    same "$OUT/cache-$n-mixed-warm.img" "$OUT/variant-1-reference.img" "rewarmed variant cache, $n worker(s)"
done

for n in 0 1 4; do
    run_image "stress-$n" "$n" 0 off FID_VERIFY=1 FID_NAT_ON=splitall,bparams
done
same "$OUT/stress-1.img" "$OUT/stress-0.img" "splitall+bparams and FID_VERIFY, 0 versus 1 worker"
same "$OUT/stress-4.img" "$OUT/stress-0.img" "splitall+bparams and FID_VERIFY, 0 versus 4 workers"

for image in cache-off-0 variant-1-reference cache-1-mixed cache-4-mixed stress-0 stress-4; do
    if [ -f "$OUT/$image.img" ]; then
        sha256sum "$OUT/$image.img"
    fi
done

median3() {
    printf '%s\n' "$1" "$2" "$3" | sort -n | sed -n '2p'
}

if [ "${FC8_BENCH:-0}" = 1 ] && [ "$fails" -eq 0 ]; then
    bf="${FC8_BENCH_FUNCS:-64}"
    bo="${FC8_BENCH_OPS:-500}"
    bd="${FC8_BENCH_DEPS:-0}"
    echo "benchmark: $bf function pairs, $bo operations, dependencies=$bd, cache off; native_ms excludes fixture construction"
    for n in 0 1 4; do eval "times_$n=''"; done
    for rep in 1 2 3; do
        for n in 0 1 4; do
            log="$OUT/bench-$rep-$n.log"
            if env -u FID_NAT_ON -u FID_NAT_OFF -u FID_NAT_DUMP \
                -u FID_NAT_MUTATE -u FID_VERIFY \
                FC8_FUNCS="$bf" FC8_OPS="$bo" FC8_VARIANT=0 FC8_DEPS="$bd" \
                FID_NAT_PAR="$n" FID_FNCACHE=off "$EXE" >"$log" 2>&1; then
                ms=$(sed -n 's/^FC8 image bytes=[0-9][0-9]* native_ms=\([0-9][0-9]*\).*/\1/p' "$log" | tail -1)
                if [ -n "$ms" ]; then
                    eval "times_$n=\"\${times_$n} $ms\""
                    echo "benchmark round=$rep workers=$n native_ms=$ms"
                else
                    bad "benchmark round $rep, $n workers: native_ms missing"
                fi
            else
                bad "benchmark round $rep, $n workers (see $log)"
            fi
        done
    done
    for n in 0 1 4; do
        eval "set -- \$times_$n"
        if [ "$#" -eq 3 ]; then
            med=$(median3 "$1" "$2" "$3")
            eval "median_$n=$med"
            echo "benchmark median workers=$n native_ms=$med"
        fi
    done
    if [ "${median_0:-0}" -gt 0 ] && [ "${median_4:-0}" -gt 0 ]; then
        awk -v s="$median_0" -v p="$median_4" 'BEGIN { printf "benchmark speedup 0/4 workers: %.3fx\n", s / p }'
    fi
    if [ "${median_1:-0}" -gt 0 ] && [ "${median_4:-0}" -gt 0 ]; then
        awk -v s="$median_1" -v p="$median_4" 'BEGIN { printf "benchmark speedup 1/4 workers: %.3fx\n", s / p }'
    fi
fi

if [ "$fails" -gt 0 ]; then
    echo "$fails failure(s)"
    exit 1
fi
echo "all passed"

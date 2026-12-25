#!/usr/bin/env bash
# OP9 / PE88 / WP7: vecdata introduces vec_code and vec_ld after PE88's
# pre-mid-end prune and after envtrim. Check both helper calling conventions
# (trimmed, and pinned by string literals), with the IR verifier enabled, and
# compare sharp-pruned, legacy-pruned and unpruned native output. A generic
# full-runtime retry is not itself a failure: unrelated reachability gaps can
# legitimately use that recovery path.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
OUT=${OUT:-build/pe88-vecdata}
mkdir -p "$OUT"
bad=0

build() {
    local label=$1
    local mode=$2
    local source=$3
    local extra=()
    if [ "$mode" = full ]; then
        extra=(FID_PE_PRUNE=0)
    elif [ "$mode" = legacy ]; then
        extra=(FID_PE88_SHARP=0)
    fi
    env FID_VERIFY=1 FID_IROPT_ON=licmguard,vecdata "${extra[@]}" \
        "$FID" emit "$source" --target x86_64-windows --no-cache \
        -o "$OUT/$label.exe" > "$OUT/$label.log" 2>&1
}

for kind in plain env; do
    source=tests/bootstrap/test_midend_vec_data.fd
    if [ "$kind" = env ]; then
        source=tests/bootstrap/test_midend_vec_data_env.fd
    fi
    for mode in pruned legacy full; do
        label=$kind-$mode
        if ! build "$label" "$mode" "$source"; then
            echo "FAIL $label vecdata build or IR verification"
            bad=1
        fi
    done
done

if [ "$bad" -eq 0 ]; then
    for kind in plain env; do
        for mode in pruned legacy full; do
            label=$kind-$mode
            timeout 60 "$OUT/$label.exe" > "$OUT/$label.out" 2>&1
            status=$?
            echo "$status" > "$OUT/$label.status"
        done
        for mode in pruned legacy; do
            label=$kind-$mode
            full=$kind-full
            if ! cmp -s "$OUT/$label.status" "$OUT/$full.status"; then
                echo "FAIL $label exit differs from $full"
                bad=1
            elif ! cmp -s "$OUT/$label.out" "$OUT/$full.out"; then
                echo "FAIL $label output differs from $full"
                bad=1
            fi
        done
    done
fi

if [ "$bad" -eq 0 ]; then
    echo "pe88-vecdata-check: PASS (both calling conventions; sharp, legacy and full output match)"
else
    echo "pe88-vecdata-check: FAILED (logs in $OUT)"
fi
exit "$bad"

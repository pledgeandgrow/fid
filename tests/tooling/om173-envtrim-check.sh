#!/usr/bin/env bash
# OM173: focused environment-trimming ABI and differential gate.
set -u
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/om173-envtrim}"
mkdir -p "$OUT"
bad=0
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; bad=$((bad + 1)); }

if "$FID" run tests/tooling/om173_envtrim_unit.fd >"$OUT/unit.out" 2>"$OUT/unit.err"; then
    grep -q '^om173 environment trim unit: PASS$' "$OUT/unit.out" \
        && ok "real envtrim ABI unit" || no "envtrim unit verdict"
else
    no "envtrim unit build/run: $(head -1 "$OUT/unit.err")"
fi

E=tests/bootstrap/test_irswitch_envtrim.fd
for mode in default off; do
    log="$OUT/stats-$mode.log"
    exe="$OUT/stats-$mode.exe"
    off=inline,inline2
    [ "$mode" = off ] && off="$off,envtrim"
    if env FIDES_NO_CACHE=1 FID_IROPT_STATS=1 FID_IROPT_OFF="$off" "$FID" emit "$E" --target x86_64-windows -o "$exe" >"$log" 2>&1; then
        n=$(sed -n 's/^iropt: envtrim \([0-9]*\) calls.*/\1/p' "$log" | tr -d '\r' | head -1)
        if [ "$mode" = default ] && [ -n "$n" ] && [ "$n" -gt 0 ]; then
            ok "default envtrim fires ($n calls)"
        elif [ "$mode" = off ] && [ "$n" = 0 ]; then
            ok "FID_IROPT_OFF=envtrim disables it"
        else
            no "$mode envtrim statistic '$n'"
        fi
    else
        no "$mode statistics build: $(head -1 "$log")"
    fi
done

expected() {
    sed -n '/^\/\/ Expected output:/,$p' "$1" | sed '/^\/\//!q' | sed -n 's|^// \(.*\)|\1|p' | sed '1d'
}

check_program() {
    local src="$1" n base want
    n=$(basename "$src" .fd)
    base="$OUT/$n"
    expected "$src" >"$base.want"
    want="$base.want"
    if [ ! -s "$want" ]; then
        "$FID" run "$src" >"$base.want" 2>"$base.run.err" || no "$n interpreter reference"
    fi
    for target in pe nat; do
        extra=""
        [ "$target" = nat ] && extra="--nat"
        for mode in default off; do
            exe="$base.$target.$mode.exe"
            log="$exe.log"
            off=deadf
            [ "$mode" = off ] && off="envtrim,$off"
            if env FIDES_NO_CACHE=1 FID_VERIFY=1 FID_IROPT_OFF="$off" "$FID" emit "$src" --target x86_64-windows $extra -o "$exe" >"$log" 2>&1; then
                timeout 60 "$exe" >"$exe.out" 2>&1
                rc=$?
                if [ "$rc" = 0 ] && cmp -s "$exe.out" "$want"; then
                    ok "$n $target $mode"
                else
                    no "$n $target $mode output/status ($rc)"
                fi
            else
                no "$n $target $mode build: $(grep -m1 -i error "$log")"
            fi
        done
    done
}

for src in \
    tests/bootstrap/test_irswitch_envtrim.fd \
    tests/bootstrap/test_midend_wp_named.fd \
    tests/bootstrap/test_c_callback.fd \
    tests/bootstrap/test_cfp_closure_mix.fd \
    tests/bootstrap/test_bg183_dyn_generic_impl.fd; do
    check_program "$src"
done

# The C path deliberately retains its uniform public environment-word ABI.
if "$FID" run tests/tooling/om22_c_policy_unit.fd >"$OUT/c-policy.out" 2>"$OUT/c-policy.err" \
        && grep -q '^om22 C/target policy unit: PASS$' "$OUT/c-policy.out"; then
    ok "C pass manager keeps the uniform environment ABI"
else
    no "C environment ABI policy"
fi

echo "om173-envtrim-check: $bad failed"
exit "$bad"

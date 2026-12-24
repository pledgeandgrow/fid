#!/usr/bin/env bash
# XT81: current-source Mach-O CodeDirectory + certificate-backed detached CMS.
# OpenSSL verifies the signature over the CodeDirectory; codesign is optional.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
OUT=build/xt81
TIMEOUT=${XT81_TIMEOUT:-900}
KINDS=${XT81_KINDS:-"adhoc rsa ec"}
UNIT_EXE=${XT81_UNIT_EXE:-}
if [ -n "$UNIT_EXE" ]; then
    RUNNER=("$UNIT_EXE")
else
    RUNNER=("$FID" run tests/nattools/xt81_cms_macho_unit.fd)
fi
mkdir -p "$OUT"
command -v openssl >/dev/null 2>&1 || { echo "xt81: openssl is required"; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "xt81: python3 is required"; exit 2; }

cat > "$OUT/entitlements.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>application-identifier</key><string>TEAMID.com.fides.xt81</string>
<key>get-task-allow</key><true/>
</dict></plist>
EOF

make_credentials() {
    kind=$1
    if [ "$kind" = rsa ]; then
        timeout 60 env MSYS2_ARG_CONV_EXCL='*' openssl req -x509 -newkey rsa:2048 -nodes -days 2 \
            -subj /CN=Fides-XT81-RSA -keyout "$OUT/rsa-key.pem" \
            -out "$OUT/rsa-cert.pem" >"$OUT/rsa-keygen.log" 2>&1 || return 1
    else
        timeout 60 openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
            -out "$OUT/ec-key.pem" >"$OUT/ec-keygen.log" 2>&1 || return 1
        timeout 60 env MSYS2_ARG_CONV_EXCL='*' openssl req -new -x509 -key "$OUT/ec-key.pem" -days 2 \
            -subj /CN=Fides-XT81-EC -out "$OUT/ec-cert.pem" \
            >>"$OUT/ec-keygen.log" 2>&1 || return 1
    fi
}

run_kind() {
    kind=$1
    image="$OUT/$kind.macho"
    log="$OUT/$kind-unit.log"
    rm -f "$image"
    start=$(date +%s)
    if [ "$kind" = adhoc ]; then
        timeout "$TIMEOUT" env XT81_OUTPUT="$image" \
            FID_MAC_IDENTIFIER=com.fides.xt81 \
            "${RUNNER[@]}" >"$log" 2>&1
        rc=$?
    else
        make_credentials "$kind" || { echo "xt81 $kind credential generation failed"; return 1; }
        timeout "$TIMEOUT" env XT81_OUTPUT="$image" \
            FID_MAC_IDENTIFIER=com.fides.xt81 \
            FID_MAC_ENTITLEMENTS="$OUT/entitlements.plist" \
            FID_MAC_SIGN_KEY="$OUT/$kind-key.pem" \
            FID_MAC_SIGN_CERT="$OUT/$kind-cert.pem" \
            "${RUNNER[@]}" >"$log" 2>&1
        rc=$?
    fi
    end=$(date +%s)
    cat "$log"
    echo "xt81 $kind writer stage: rc=$rc elapsed=$((end-start))s timeout=${TIMEOUT}s"
    [ "$rc" -eq 0 ] || return "$rc"
    [ -s "$image" ] || { echo "xt81 $kind: no image"; return 1; }
    if [ "$kind" = adhoc ]; then
        python3 tests/nattools/xt81_cms_macho_check.py "$image" \
            --out "$OUT/$kind" --kind adhoc || return 1
        return 0
    fi
    python3 tests/nattools/xt81_cms_macho_check.py "$image" \
        --out "$OUT/$kind" --kind "$kind" --cert "$OUT/$kind-cert.pem" || return 1
    timeout 60 openssl cms -verify -binary -verify_retcode -noverify -inform DER \
        -in "$OUT/$kind/cms.der" -content "$OUT/$kind/cd.bin" \
        -out "$OUT/$kind/openssl-content.bin" >"$OUT/$kind-openssl.log" 2>&1
    rc=$?
    cat "$OUT/$kind-openssl.log"
    [ "$rc" -eq 0 ] || { echo "xt81 $kind OpenSSL verification stage: rc=$rc timeout=60s"; return "$rc"; }
    cmp "$OUT/$kind/cd.bin" "$OUT/$kind/openssl-content.bin" || return 1
    echo "xt81 $kind OpenSSL detached-CMS verification ok"
    if command -v codesign >/dev/null 2>&1; then
        timeout 60 codesign --verify --verbose=4 "$image" || return 1
        echo "xt81 $kind codesign --verify ok"
    else
        echo "xt81 $kind codesign --verify skipped (not macOS)"
    fi
}

for kind in $KINDS; do
    case $kind in
        adhoc|rsa|ec) run_kind "$kind" || exit 1 ;;
        *) echo "xt81: unknown kind $kind"; exit 2 ;;
    esac
done
echo "xt81 focused check passed ($KINDS; no iOS simulator/device execution)"

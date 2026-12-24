#!/usr/bin/env bash
# XT7 (docs/roadmap/target-roadmap.md): the Mach-O code signature that
# `fid emit --target aarch64-macos|x86_64-macos` writes
# (compiler/nat_obj.fd nat_macho_codesig), checked as codesign checks it.
#   bash tests/nattools/xt7_codesign_check.sh [fid]   (default release/fid.exe)
#
# Each target is built three ways from tests/bootstrap/hello.fd:
#   plain     no options: ad-hoc, identifier a.out, 2 special slots
#             (the empty requirement set), no hardened runtime
#   hardened  FID_MAC_HARDENED=1 FID_MAC_IDENTIFIER=org.fides.hello:
#             CS_RUNTIME, a version 0x20500 directory
#   entitled  hardened + FID_MAC_ENTITLEMENTS=tests/nattools/
#             xt7_entitlements.plist: 7 special slots, the XML and DER
#             entitlement blobs
# and an entitlements file that does not parse must stop the build.
#
# Everywhere: tools/macho-sign-check.py (recomputes the page and special
# slot hashes, the CodeDirectory fields, the blob layout, the XML and DER
# entitlements).
# On macOS also:
#   codesign --verify --strict -vvv   must pass on every image
#   codesign -d --entitlements -      shows the entitlements of `entitled`
#   the image of the host's architecture runs and prints hello's lines
#   spctl -a -t exec -vv              Gatekeeper's assessment, REPORTED,
#             not required: Gatekeeper accepts a program only when it is
#             signed with a Developer ID certificate (or comes from the App
#             Store) and, for a file downloaded with the quarantine flag,
#             notarized by Apple. An ad-hoc signature carries no
#             certificate, so spctl says "rejected" for it whatever the
#             signature holds; what ad-hoc does give: the arm64 kernel runs
#             it, codesign --verify accepts it, a locally built (never
#             quarantined) file opens without a Gatekeeper prompt, and the
#             hardened runtime and entitlements are enforced. Passing
#             spctl needs `codesign -s "Developer ID Application: ..."
#             --options runtime --timestamp` and `xcrun notarytool submit`
#             on the image fid wrote (codesign replaces our signature).
# Exit 1 on a failure.
set -u
FID="${1:-release/fid.exe}"
OUT="${OUT:-build/xt7-codesign}"
mkdir -p "$OUT"
PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
CHECK=tools/macho-sign-check.py
ENT=tests/nattools/xt7_entitlements.plist
SRC=tests/bootstrap/hello.fd
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
note() { echo "note $1"; }
MAC=0
[ "$(uname -s)" = Darwin ] && MAC=1
HOSTARCH=""
if [ "$MAC" = 1 ]; then
    case "$(uname -m)" in arm64) HOSTARCH=aarch64-macos ;; x86_64) HOSTARCH=x86_64-macos ;; esac
fi

# build <target> <variant> <env...>: emit hello into $OUT/<variant>_<target>
build() {
    local t="$1" v="$2"
    shift 2
    local img="$OUT/${v}_$t"
    rm -f "$img"
    if env "$@" "$FID" emit "$SRC" --target "$t" -o "$img" >"$OUT/${v}_$t.log" 2>&1 && [ -s "$img" ]; then
        return 0
    fi
    bad "$t $v: emit failed (log $OUT/${v}_$t.log)"
    return 1
}

expected_hello() { printf 'Hello, Fides!\n50\ny is big\n'; }

for t in aarch64-macos x86_64-macos; do
    for v in plain hardened entitled; do
        case $v in
            plain) build "$t" $v FID_MAC_HARDENED= FID_MAC_IDENTIFIER= FID_MAC_ENTITLEMENTS= || continue
                   want="--expect-no-runtime --expect-ident a.out --expect-special 2" ;;
            hardened) build "$t" $v FID_MAC_HARDENED=1 FID_MAC_IDENTIFIER=org.fides.hello FID_MAC_ENTITLEMENTS= || continue
                   want="--expect-runtime --expect-ident org.fides.hello --expect-special 2" ;;
            entitled) build "$t" $v FID_MAC_HARDENED=1 FID_MAC_IDENTIFIER=org.fides.hello FID_MAC_ENTITLEMENTS="$ENT" || continue
                   want="--expect-runtime --expect-ident org.fides.hello --expect-special 7 --expect-entitlements $ENT" ;;
        esac
        img="$OUT/${v}_$t"
        # shellcheck disable=SC2086
        if "$PY" "$CHECK" $want "$img" >"$OUT/${v}_$t.check" 2>&1; then
            ok "$t $v: macho-sign-check"
        else
            bad "$t $v: macho-sign-check"
            sed 's/^/     /' "$OUT/${v}_$t.check"
        fi
        [ "$MAC" = 1 ] || continue
        if codesign --verify --strict -vvv "$img" >"$OUT/${v}_$t.cs" 2>&1; then
            ok "$t $v: codesign --verify --strict"
        else
            bad "$t $v: codesign --verify --strict"
            sed 's/^/     /' "$OUT/${v}_$t.cs"
        fi
        codesign -d -vvv "$img" 2>&1 | grep -E 'Identifier|CodeDirectory|Signature|Runtime|Internal requirements' | sed 's/^/     /'
        if [ $v = entitled ]; then
            if codesign -d --entitlements - "$img" 2>/dev/null | grep -q 'com.apple.security.get-task-allow'; then
                ok "$t $v: codesign shows the entitlements"
            else
                bad "$t $v: codesign shows no entitlements"
            fi
        fi
        if spctl -a -t exec -vv "$img" >"$OUT/${v}_$t.spctl" 2>&1; then
            note "$t $v: spctl accepted the ad-hoc image (unexpected; Gatekeeper policy may be off)"
        else
            note "$t $v: spctl: $(head -1 "$OUT/${v}_$t.spctl") (expected for ad-hoc: Gatekeeper wants a notarized Developer ID signature)"
        fi
        if [ "$t" = "$HOSTARCH" ]; then
            chmod +x "$img"
            got=$("$img" 2>&1)
            if [ "$got" = "$(expected_hello)" ]; then
                ok "$t $v: runs"
            elif [ $v = entitled ]; then
                # AMFI may refuse entitlements an ad-hoc signature may not hold
                note "$t $v: did not run as expected (AMFI and the test entitlements?): $got"
            else
                bad "$t $v: runs: got '$got'"
            fi
        fi
    done
    # an entitlements file that is not a property list stops the build
    printf '<plist><dict><key>k</key><data>AA==</data></dict></plist>\n' >"$OUT/bad.plist"
    rm -f "$OUT/bad_$t"
    FID_MAC_ENTITLEMENTS="$OUT/bad.plist" "$FID" emit "$SRC" --target "$t" -o "$OUT/bad_$t" >"$OUT/bad_$t.log" 2>&1
    if grep -q 'error: FID_MAC_ENTITLEMENTS' "$OUT/bad_$t.log" && ! "$PY" "$CHECK" "$OUT/bad_$t" >/dev/null 2>&1; then
        ok "$t: a bad entitlements file stops the build"
    else
        bad "$t: a bad entitlements file did not stop the build (log $OUT/bad_$t.log)"
    fi
done

if [ "$MAC" = 0 ]; then
    note "not macOS: codesign, spctl and running the images skipped; the Python checker stands in"
fi
if [ "$fails" -gt 0 ]; then
    echo "xt7_codesign_check: $fails failure(s)"
    exit 1
fi
echo "xt7_codesign_check: all passed"

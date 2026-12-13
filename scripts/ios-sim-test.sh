#!/usr/bin/env bash
# ios-sim-test.sh — target roadmap XT80: run `fid emit --target
# <arch>-ios-simulator` programs on the iOS simulator and compare each
# with `fid run` (or the file's `// Expected output:` block), on a Mac with
# Xcode.
#
#   bash scripts/ios-sim-test.sh [test.fd ...]
#     no files: a small default set; SUITE=1: every tests/bootstrap test
#     (not *_fail.fd), less scripts/lane-skips.txt's `*-ios*` lines
#
#   FID=<fid>          default release/fid
#   OUT=<dir>          default build/ios-sim
#   DEVICE=<udid>      a booted or bootable simulator device; default: the
#                      first available iPhone, booted here (and shut down
#                      at the end when this script booted it), else one
#                      created as "fid-test" from the newest iOS runtime
#   JOBS=<n>           parallel builds, default 4
#
# Each program is built with the host's simulator target (arm64:
# aarch64-ios-simulator; x86_64: x86_64-ios-simulator), ad-hoc signed as
# `fid emit` writes it (the simulator needs no real signature), and run
# with `xcrun simctl spawn <device> <path>` (the simulator sees the Mac's
# file system), standard input empty, at most 60 s. Results:
# $OUT/results.txt (PASS / FAIL / BUILD / SKIP per test) and a summary;
# exit 1 when a test failed or did not build.
set -u
cd "$(dirname "$0")/.." || exit 1
FID="${FID:-release/fid}"
OUT="${OUT:-build/ios-sim}"
JOBS="${JOBS:-4}"
if [ "$(uname -s)" != Darwin ]; then
    echo "ios-sim-test: needs macOS with Xcode (xcrun simctl)"; exit 2
fi
command -v xcrun > /dev/null 2>&1 || { echo "ios-sim-test: no xcrun (install Xcode)"; exit 2; }
case "$(uname -m)" in
    arm64) TARGET=aarch64-ios-simulator ;;
    *)     TARGET=x86_64-ios-simulator ;;
esac
mkdir -p "$OUT"
: > "$OUT/results.txt"

# the tests
TESTS=()
if [ $# -gt 0 ]; then
    TESTS=("$@")
elif [ "${SUITE:-}" = 1 ]; then
    for f in tests/bootstrap/test_*.fd; do
        case "$f" in *_fail.fd|*_fail2.fd) continue ;; esac
        TESTS+=("$f")
    done
else
    TESTS=(tests/bootstrap/hello.fd tests/bootstrap/arithmetic.fd
           tests/bootstrap/strings.fd tests/bootstrap/test_file.fd
           tests/bootstrap/test_machine_os_services.fd)
fi
# scripts/lane-skips.txt: "<target pattern> <test> <reason>"
SKIPS=$'\n'
if [ -f scripts/lane-skips.txt ]; then
    while read -r spat stest swhy; do
        case "$spat" in ''|'#'*) continue ;; esac
        stest="${stest%$'\r'}"; swhy="${swhy%$'\r'}"
        neg=0
        case "$spat" in '!'*) neg=1; spat="${spat#!}" ;; esac
        m=0
        # shellcheck disable=SC2254
        case "$TARGET" in $spat) m=1 ;; esac
        [ "$m" != "$neg" ] && SKIPS="$SKIPS$stest|$swhy"$'\n'
    done < scripts/lane-skips.txt
fi

# the device
UDID="${DEVICE:-}"
BOOTED_HERE=0
if [ -z "$UDID" ]; then
    UDID=$(xcrun simctl list devices available | sed -n 's/^ *iPhone[^(]*(\([0-9A-F-]\{36\}\)) (Booted).*/\1/p' | head -1)
fi
if [ -z "$UDID" ]; then
    UDID=$(xcrun simctl list devices available | sed -n 's/^ *iPhone[^(]*(\([0-9A-F-]\{36\}\)) (Shutdown).*/\1/p' | head -1)
fi
if [ -z "$UDID" ]; then
    RT=$(xcrun simctl list runtimes available | sed -n 's/.*\(com\.apple\.CoreSimulator\.SimRuntime\.iOS-[0-9-]*\).*/\1/p' | tail -1)
    DT=$(xcrun simctl list devicetypes | sed -n 's/.*(\(com\.apple\.CoreSimulator\.SimDeviceType\.iPhone-[^)]*\)).*/\1/p' | tail -1)
    if [ -z "$RT" ] || [ -z "$DT" ]; then
        echo "ios-sim-test: no iOS simulator runtime installed (xcodebuild -downloadPlatform iOS)"; exit 2
    fi
    UDID=$(xcrun simctl create fid-test "$DT" "$RT")
fi
if ! xcrun simctl list devices | grep -F "$UDID" | grep -q '(Booted)'; then
    xcrun simctl boot "$UDID" || { echo "ios-sim-test: could not boot $UDID"; exit 2; }
    BOOTED_HERE=1
fi
xcrun simctl bootstatus "$UDID" -b > /dev/null 2>&1 || true
cleanup() { [ "$BOOTED_HERE" = 1 ] && xcrun simctl shutdown "$UDID" > /dev/null 2>&1; }
trap cleanup EXIT
echo "ios-sim-test: $TARGET on simulator $UDID, ${#TESTS[@]} tests, output in $OUT"

expected_block() {
    awk '/^\/\/ Expected output:/ { f = 1; next } f && /^\/\/( |$)/ { sub(/^\/\/ ?/, ""); print; next } f { exit }' "$1" | tr -d '\r'
}

# 1. references and builds
build_one() {
    local f=$1 b
    b=$(basename "$f" .fd)
    timeout 120 "$FID" run "$f" < /dev/null > "$OUT/$b.expected" 2> /dev/null
    echo $? > "$OUT/$b.expected_rc"
    timeout 600 "$FID" emit "$f" --target "$TARGET" -o "$OUT/$b.bin" > "$OUT/$b.build.log" 2>&1
    echo $? > "$OUT/$b.build_rc"
}
export -f build_one
export FID OUT TARGET
printf '%s\n' "${TESTS[@]}" | while read -r f; do
    b=$(basename "$f" .fd)
    [[ "$SKIPS" == *$'\n'"$b|"* ]] && continue
    printf '%s\n' "$f"
done | xargs -P "$JOBS" -I{} bash -c 'build_one "$1"' _ {}

# 2. runs and comparison
pass=0; fail=0; berr=0; skip=0
for f in "${TESTS[@]}"; do
    b=$(basename "$f" .fd)
    if [[ "$SKIPS" == *$'\n'"$b|"* ]]; then
        why=${SKIPS#*$'\n'"$b|"}; why=${why%%$'\n'*}
        echo "SKIP  $b ($why)" >> "$OUT/results.txt"; skip=$((skip + 1)); continue
    fi
    if [ "$(cat "$OUT/$b.build_rc" 2>/dev/null)" != 0 ]; then
        echo "BUILD $b ($OUT/$b.build.log)" >> "$OUT/results.txt"; berr=$((berr + 1)); continue
    fi
    timeout 60 xcrun simctl spawn "$UDID" "$(cd "$OUT" && pwd)/$b.bin" < /dev/null > "$OUT/$b.actual" 2> "$OUT/$b.stderr"
    rc=$?
    echo "$rc" > "$OUT/$b.actual_rc"
    erc=$(cat "$OUT/$b.expected_rc")
    want="$OUT/$b.expected"
    if [ "$erc" = 124 ] || { [ "$erc" != 0 ] && [ -n "$(expected_block "$f")" ]; }; then
        expected_block "$f" > "$OUT/$b.block"; want="$OUT/$b.block"; erc=0
    fi
    if [ "$rc" = "$erc" ] && diff -q <(tr -d '\r' < "$want") <(tr -d '\r' < "$OUT/$b.actual") > /dev/null; then
        echo "PASS  $b" >> "$OUT/results.txt"; pass=$((pass + 1))
    else
        echo "FAIL  $b (exit $rc, expected $erc; diff $want $OUT/$b.actual)" >> "$OUT/results.txt"; fail=$((fail + 1))
    fi
done
sort "$OUT/results.txt" -o "$OUT/results.txt"
grep -v '^PASS' "$OUT/results.txt" | head -40
echo "$TARGET (simulator): $pass passed, $fail failed, $berr did not build, $skip skipped"
[ "$fail" = 0 ] && [ "$berr" = 0 ]

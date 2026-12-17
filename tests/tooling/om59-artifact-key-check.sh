#!/usr/bin/env bash
# OM59: content-addressed C artifacts must separate every driver mode that
# changes compiler/linker behavior. A recording compiler makes cache hits and
# wrong-mode reuse visible without requiring each hosted toolchain.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
TMP=${TMPDIR:-/tmp}/fid-om59-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
if command -v cygpath >/dev/null 2>&1; then TMP=$(cygpath -m "$TMP"); fi
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

cat > "$TMP/app.fd" <<'FD'
fn main() -> i64 {
    println("om59");
    return 0;
}
FD
cat > "$TMP/fake-clang" <<'SH'
#!/usr/bin/env sh
{
    printf 'ARGS=%s\n' "$*"
    printf 'EPOCH=%s\n' "${SOURCE_DATE_EPOCH-}"
    printf 'NOREPRO=%s\n' "${FIDES_NO_REPRO-}"
} >> "$FAKE_CC_LOG"
saved=$*
out=
while [ "$#" -gt 0 ]; do
    if [ "$1" = "-o" ]; then shift; out=$1; break; fi
    shift
done
if [ -n "$out" ]; then
    {
        printf 'ARGS=%s\n' "$saved"
        printf 'EPOCH=%s\n' "${SOURCE_DATE_EPOCH-}"
        printf 'NOREPRO=%s\n' "${FIDES_NO_REPRO-}"
    } > "$out"
fi
exit 0
SH
chmod +x "$TMP/fake-clang"
export FAKE_CC_LOG="$TMP/commands.log"

# Remove only this test's output/stamp so every request reaches the artifact
# store. A correct same-mode request then reuses without invoking fake-clang.
run_case() {
    local tag=$1 expected=$2 opts=$3
    shift 3
    rm -f "$TMP/app" "$TMP/app.fides-stamp"
    : > "$FAKE_CC_LOG"
    env CC="$TMP/fake-clang" "$@" "$FID" ccompile "$TMP/app.fd" -o "$TMP/app" --target x86_64-linux --cc-opt 2 $opts > "$TMP/$tag.out" 2> "$TMP/$tag.err"
    local rc=$?
    if [ "$rc" -eq 0 ] && [ -s "$FAKE_CC_LOG" ] && grep -qF -- "$expected" "$TMP/app"; then
        ok "$tag compiled to its own keyed artifact"
    else
        bad "$tag reused another mode or did not compile (rc=$rc)"
    fi
}

run_case default 'EPOCH=0' ''
cp "$TMP/app" "$TMP/default.bytes"
rm -f "$TMP/app" "$TMP/app.fides-stamp"
: > "$FAKE_CC_LOG"
CC="$TMP/fake-clang" "$FID" ccompile "$TMP/app.fd" -o "$TMP/app" --target x86_64-linux --cc-opt 2 > "$TMP/repeat.out" 2> "$TMP/repeat.err"
if [ ! -s "$FAKE_CC_LOG" ] && cmp -s "$TMP/app" "$TMP/default.bytes" && grep -qF 'Reused cached artifact' "$TMP/repeat.out"; then
    ok "same input and mode reuse a byte-identical artifact"
else
    bad "same-mode artifact was not reused reproducibly"
fi

run_case size '-ffunction-sections -fdata-sections' '--size'
run_case gc-off 'EPOCH=0' '' FID_C_GC=0
if ! grep -qF -- '-Wl,--gc-sections' "$TMP/gc-off.out" "$TMP/app"; then
    ok "FID_C_GC=0 has a distinct artifact without GC flags"
else
    bad "FID_C_GC=0 artifact contains GC flags"
fi
run_case cflags '-DOM59_CACHE_TAG=59' '' FIDES_CFLAGS=-DOM59_CACHE_TAG=59
run_case cpu '-march=x86-64-v3' '--cpu x86-64-v3'
run_case max-mem '-DP_LIM_MEM_DEFAULT=1048576' '--max-mem 1M'
run_case cpu-limit '-DP_LIM_CPU_DEFAULT_MS=2500' '--cpu-limit 2.5'
run_case debug ' -g' '-g'
run_case no-repro 'NOREPRO=1' '' FIDES_NO_REPRO=1
run_case epoch 'EPOCH=123' '' SOURCE_DATE_EPOCH=123

rm -f "$TMP/app" "$TMP/app.fides-stamp"
: > "$FAKE_CC_LOG"
CC="$TMP/fake-clang" "$FID" ccompile "$TMP/app.fd" -o "$TMP/app" --target x86_64-linux --cc-opt 2 > "$TMP/default-again.out" 2> "$TMP/default-again.err"
if [ ! -s "$FAKE_CC_LOG" ] && cmp -s "$TMP/app" "$TMP/default.bytes"; then
    ok "returning to the default restores its original cached bytes"
else
    bad "another mode contaminated the default artifact"
fi

if [ "$fails" -eq 0 ]; then echo "PASS om59-artifact-key"; else echo "FAIL om59-artifact-key ($fails checks)"; fi
exit "$fails"

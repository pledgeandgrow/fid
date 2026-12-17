#!/usr/bin/env bash
# OM51: exercise the portable linker-GC decision on a real GNU toolchain and
# record fake compiler invocations for hosted targets that are not available
# locally. The fake invocations verify the driver's exact compile/link flags.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
TMP=${TMPDIR:-/tmp}/fid-om51-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
if command -v cygpath >/dev/null 2>&1; then TMP=$(cygpath -m "$TMP"); fi
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

cat > "$TMP/hello.fd" <<'FD'
fn main() -> i64 {
    println("om51");
    return 0;
}
FD

# A real ELF build proves that the conservative GNU default actually links
# and runs, rather than merely selecting plausible-looking flags.
if command -v cc >/dev/null 2>&1; then
    CC=cc "$FID" ccompile "$TMP/hello.fd" -o "$TMP/gnu-hello" --target x86_64-linux --no-cache -v > "$TMP/gnu.out" 2> "$TMP/gnu.err"
    rc=$?
    if [ "$rc" -eq 0 ] && [ "$("$TMP/gnu-hello" 2>/dev/null)" = "om51" ] && grep -qF -- '-Wl,--gc-sections' "$TMP/gnu.err"; then
        ok "GNU ELF default builds, runs and reports --gc-sections"
    else
        bad "GNU ELF default build or GC report failed (rc=$rc)"
    fi
else
    bad "no cc available for the real GNU ELF check"
fi

cat > "$TMP/fake-clang" <<'SH'
#!/usr/bin/env sh
printf '%s\n' "$*" >> "$FAKE_CC_LOG"
out=
while [ "$#" -gt 0 ]; do
    if [ "$1" = "-o" ]; then shift; out=$1; break; fi
    shift
done
[ -n "$out" ] && printf 'fake output\n' > "$out"
exit 0
SH
cp "$TMP/fake-clang" "$TMP/fake-gcc"
cp "$TMP/fake-clang" "$TMP/tcc"
chmod +x "$TMP/fake-clang" "$TMP/fake-gcc" "$TMP/tcc"
PATH="$TMP:$PATH"
export FAKE_CC_LOG="$TMP/commands.log"

run_fake() {
    local tag=$1 compiler=$2 target=$3 mode=$4
    : > "$FAKE_CC_LOG"
    CC=$compiler "$FID" ccompile "$TMP/hello.fd" -o "$TMP/$tag" --target "$target" --no-cache -v $mode > "$TMP/$tag.out" 2> "$TMP/$tag.err"
    return $?
}

run_fake mac "$TMP/fake-clang" aarch64-macos "--size"
if grep -qF -- '-ffunction-sections -fdata-sections' "$FAKE_CC_LOG" && grep -qF -- '-Wl,-dead_strip' "$FAKE_CC_LOG" && ! grep -qF -- '-Wl,--gc-sections' "$FAKE_CC_LOG" && grep -qF 'Mach-O' "$TMP/mac.err"; then
    ok "macOS selects sections and -dead_strip, never GNU --gc-sections"
else
    bad "macOS linker-GC decision is wrong"
fi

run_fake wasi "$TMP/fake-clang" wasm32-wasi "--size"
if grep -qF -- '-ffunction-sections -fdata-sections' "$FAKE_CC_LOG" && grep -qF -- '-Wl,--gc-sections' "$FAKE_CC_LOG" && grep -qE 'section GC|--size:' "$TMP/wasi.err"; then
    ok "WASI selects wasm-ld section garbage collection"
else
    bad "WASI linker-GC decision is wrong"
fi

run_fake msvc "$TMP/fake-clang" x86_64-windows "--size"
if grep -qF -- '-ffunction-sections -fdata-sections' "$FAKE_CC_LOG" && grep -qF -- '-Wl,/OPT:REF' "$FAKE_CC_LOG" && ! grep -qF -- '-Wl,--gc-sections' "$FAKE_CC_LOG" && grep -qF 'Microsoft linker' "$TMP/msvc.err"; then
    ok "clang with the Microsoft linker selects /OPT:REF"
else
    bad "Microsoft-linker GC decision is wrong"
fi

run_fake gnu-pe "$TMP/fake-gcc" x86_64-windows "--size"
if ! grep -qF -- '-ffunction-sections' "$FAKE_CC_LOG" && ! grep -qF -- '-Wl,--gc-sections' "$FAKE_CC_LOG" && grep -qF 'GNU ld for Windows' "$TMP/gnu-pe.err"; then
    ok "unsupported GNU-PE GC is omitted with an explicit diagnostic"
else
    bad "GNU-PE received unsupported flags or no diagnostic"
fi

run_fake tcc tcc x86_64-linux "--size"
if ! grep -qF -- '-ffunction-sections' "$FAKE_CC_LOG" && ! grep -qF -- '-Wl,--gc-sections' "$FAKE_CC_LOG" && grep -qF 'tcc has no section garbage collection' "$TMP/tcc.err"; then
    ok "tcc receives no unsupported flags and reports the limitation"
else
    bad "tcc received unsupported flags or no diagnostic"
fi

: > "$FAKE_CC_LOG"
FID_C_GC=0 CC="$TMP/fake-clang" "$FID" ccompile "$TMP/hello.fd" -o "$TMP/gc-off" --target x86_64-linux --no-cache -v > "$TMP/gc-off.out" 2> "$TMP/gc-off.err"
if ! grep -qF -- '-ffunction-sections' "$FAKE_CC_LOG" && ! grep -qF -- '-Wl,--gc-sections' "$FAKE_CC_LOG" && grep -qF 'section GC: off (FID_C_GC=0)' "$TMP/gc-off.err"; then
    ok "FID_C_GC=0 disables the default and exposes that decision"
else
    bad "FID_C_GC=0 did not disable and report section GC"
fi

if [ "$fails" -eq 0 ]; then echo "PASS om51-linker-gc"; else echo "FAIL om51-linker-gc ($fails checks)"; fi
exit "$fails"

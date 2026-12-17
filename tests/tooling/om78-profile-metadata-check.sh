#!/usr/bin/env bash
# OM78: conditional in-process profiler text, stable attach metadata and an
# actual `profile --pid` attach. Run on a hosted C-backend target with cc.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
TMP=${TMPDIR:-/tmp}/fid-om78-$$
mkdir -p "$TMP"
svc=
cleanup() {
    if [ -n "$svc" ]; then kill "$svc" 2>/dev/null; fi
    rm -rf "$TMP"
}
trap cleanup EXIT
if command -v cygpath >/dev/null 2>&1; then TMP=$(cygpath -m "$TMP"); fi
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

"$FID" dump-c tests/bootstrap/hello.fd --no-cache > "$TMP/plain.c" 2> "$TMP/plain.err"
if ! grep -qF 'Sampling profiler (fid profile)' "$TMP/plain.c" && grep -qF 'const __p_prof_anchor_t __p_prof_anchor = ' "$TMP/plain.c" && grep -qF 'const __p_fn_entry __p_fns[] = {' "$TMP/plain.c" && grep -qF '__p_fn_file_at' "$TMP/plain.c"; then
    ok "plain C omits the sampler but keeps attach and panic metadata"
else
    bad "plain C profiler/metadata selection is wrong"
fi
FID_C_OFF=profsampler "$FID" dump-c tests/bootstrap/hello.fd --no-cache > "$TMP/all.c" 2> "$TMP/all.err"
if grep -qF 'Sampling profiler (fid profile)' "$TMP/all.c"; then
    ok "FID_C_OFF=profsampler restores the sampler"
else
    bad "profsampler kill switch did not restore the sampler"
fi

CC=${CC:-cc} "$FID" ccompile tests/bootstrap/hello.fd --profile --no-cache -o "$TMP/profiled" > "$TMP/profiled.out" 2> "$TMP/profiled.err"
if [ -s "$TMP/profiled.c" ] && grep -qF '#define P_PROFILE 1' "$TMP/profiled.c" && grep -qF 'Sampling profiler (fid profile)' "$TMP/profiled.c" && grep -qF '__p_profile_start();' "$TMP/profiled.c"; then
    ok "--profile alone emits and starts the in-process sampler"
else
    bad "--profile C lacks its sampler or startup call"
fi
CC=${CC:-cc} "$FID" ccompile tests/bootstrap/hello.fd --no-cache -o "$TMP/plain" > "$TMP/plain-build.out" 2> "$TMP/plain-build.err"
FID_C_OFF=profsampler CC=${CC:-cc} "$FID" ccompile tests/bootstrap/hello.fd --no-cache -o "$TMP/sampler-all" > "$TMP/sampler-all.out" 2> "$TMP/sampler-all.err"
plain_c_bytes=$(wc -c < "$TMP/plain.c" 2>/dev/null)
all_c_bytes=$(wc -c < "$TMP/all.c" 2>/dev/null)
plain_bytes=$(wc -c < "$TMP/plain" 2>/dev/null)
all_bytes=$(wc -c < "$TMP/sampler-all" 2>/dev/null)
plain_output=$("$TMP/plain" 2>/dev/null)
all_output=$("$TMP/sampler-all" 2>/dev/null)
# Linker GC may already make the binaries identical. The generator's own size
# win is the smaller C; the linked binary must not grow or change behavior.
if [ "${plain_c_bytes:-0}" -gt 0 ] && [ "$plain_c_bytes" -lt "${all_c_bytes:-0}" ] && [ "${plain_bytes:-0}" -gt 0 ] && [ "$plain_bytes" -le "${all_bytes:-0}" ] && [ "$plain_output" = "$all_output" ]; then
    ok "conditional sampler shrinks C ($plain_c_bytes < $all_c_bytes bytes) with no binary regression ($plain_bytes <= $all_bytes bytes)"
else
    bad "conditional sampler changed size or behavior unexpectedly"
fi

P=tests/projects/co5_service/service.fd
CC=${CC:-cc} "$FID" ccompile "$P" --no-cache -o "$TMP/service" > "$TMP/service-build.out" 2> "$TMP/service-build.err"
if [ ! -x "$TMP/service" ]; then
    bad "could not build the profiler attach service"
    echo "FAIL om78-profile-metadata ($fails checks)"
    exit "$fails"
fi
FID_PROF_ATTACH=1 "$TMP/service" > "$TMP/service.out" 2>&1 &
svc=$!
sleep 1
"$FID" profile --pid "$svc" --seconds 2 -o "$TMP/attached.folded" > "$TMP/attach.out" 2>&1
rc=$?
if [ "$rc" -eq 0 ] && kill -0 "$svc" 2>/dev/null && grep -qF 'co5_hot 1' "$TMP/attached.folded" && grep -qF 'co5_cold 1' "$TMP/attached.folded"; then
    ok "profile --pid names hot and cold functions and detaches cleanly"
else
    bad "profile --pid attach failed or named no Fides functions (rc=$rc)"
    tail -10 "$TMP/attach.out" | sed 's/^/     /'
fi
kill "$svc" 2>/dev/null
svc=

if [ "$fails" -eq 0 ]; then echo "PASS om78-profile-metadata"; else echo "FAIL om78-profile-metadata ($fails checks)"; fi
exit "$fails"

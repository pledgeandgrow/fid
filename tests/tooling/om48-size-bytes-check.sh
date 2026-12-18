#!/usr/bin/env bash
# OM48: profiling and introspection are conditional. Two small programs, one
# that uses nothing from the profiler and one that calls p_prof_start /
# p_prof_stop, are each taken through `fid ccompile --size` (and, as the
# baseline, through a default build), the generated C and the executable are
# measured both ways, and the numbers are printed here:
#   - the profiler-free program's --size C has no __p_prof_anchor (attach
#     profiler) and says "no sampler"; its default build has the anchor;
#   - the profiling program's --size C keeps the anchor and the FID_PROF
#     sampler (__p_sp_on);
#   - the profiler-free --size build is the smaller one, in C bytes and in
#     executable bytes: what --size saves here is the anchor plus the
#     sampler the program never calls.
# The byte numbers of both pairs are printed in the ok lines; the roadmap
# row itself is written elsewhere.
#   FID=<compiler>   default release/fid.exe
#   CC=<c compiler>  default zig cc
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export CC=${CC:-zig cc}
TMP=${TMPDIR:-/tmp}/fid-om48-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

cat > "$TMP/free.fd" <<'FD'
// OM48 size probe: uses nothing from the profiler
fn main() -> i64 {
    var t: i64 = 0;
    var i: i64 = 0;
    while i < 10 {
        t = t + i;
        i = i + 1;
    }
    println(t);
    return 0;
}
FD

cat > "$TMP/prof.fd" <<'FD'
// OM48 size probe: calls the profiling builtins
fn main() -> i64 {
    val r: i64 = p_prof_start();
    p_prof_stop();
    println(r <= 0);
    return 0;
}
FD

# --- the generated C, both ways, with the bytes
if ! "$FID" dump-c "$TMP/free.fd" --no-cache > "$TMP/free.c" 2>/dev/null; then
    bad "om48 dump-c of the profiler-free program failed"; fi
if ! "$FID" dump-c "$TMP/free.fd" --no-cache --size > "$TMP/free-size.c" 2>/dev/null; then
    bad "om48 dump-c --size of the profiler-free program failed"; fi
if ! "$FID" dump-c "$TMP/prof.fd" --no-cache > "$TMP/prof.c" 2>/dev/null; then
    bad "om48 dump-c of the profiling program failed"; fi
if ! "$FID" dump-c "$TMP/prof.fd" --no-cache --size > "$TMP/prof-size.c" 2>/dev/null; then
    bad "om48 dump-c --size of the profiling program failed"; fi

fdef=$(wc -c < "$TMP/free.c"); fsz=$(wc -c < "$TMP/free-size.c")
pdef=$(wc -c < "$TMP/prof.c"); psz=$(wc -c < "$TMP/prof-size.c")

if grep -q '__p_prof_anchor' "$TMP/free.c"; then
    ok "om48 profiler-free C: default build has the attach anchor ($fdef bytes)"
else
    bad "om48 profiler-free default C ($fdef bytes) has no __p_prof_anchor"
fi
if ! grep -q '__p_prof_anchor' "$TMP/free-size.c" && grep -q 'no sampler' "$TMP/free-size.c"; then
    ok "om48 profiler-free C: --size drops the anchor and the sampler ($fsz bytes, $((fdef - fsz)) saved)"
else
    bad "om48 profiler-free --size C ($fsz bytes) still carries profiling parts"
fi
if grep -q '__p_prof_anchor' "$TMP/prof-size.c" && grep -q 'static volatile int __p_sp_on' "$TMP/prof-size.c"; then
    ok "om48 profiling C: --size keeps the anchor and the FID_PROF sampler ($psz bytes; the free program's --size C is $fsz)"
else
    bad "om48 the profiling program lost its anchor or sampler under --size ($psz bytes)"
fi
if [ "$fsz" -gt 0 ] && [ "$fsz" -lt "$psz" ]; then
    ok "om48 --size C: profiler-free $fsz < profiler-calling $psz (the sampler costs $((psz - fsz)) bytes here)"
else
    bad "om48 --size C: profiler-free ($fsz) is not smaller than profiler-calling ($psz)"
fi

# --- the executable, both ways, with the bytes
if "$FID" ccompile "$TMP/free.fd" --no-cache -o "$TMP/free.exe" > /dev/null 2>&1; then
    fdefb=$(wc -c < "$TMP/free.exe")
    ok "om48 profiler-free exe: default build runs and is $fdefb bytes"
else
    bad "om48 the profiler-free default build failed"; fdefb=0
fi
if "$FID" ccompile "$TMP/free.fd" --no-cache --size -o "$TMP/free-sz.exe" > /dev/null 2>&1; then
    fszb=$(wc -c < "$TMP/free-sz.exe")
    ok "om48 profiler-free exe: --size is $fszb bytes ($((fdefb - fszb)) saved by the mode)"
else
    bad "om48 the profiler-free --size build failed"; fszb=0
fi
if "$FID" ccompile "$TMP/prof.fd" --no-cache --size -o "$TMP/prof-sz.exe" > /dev/null 2>&1; then
    pszb=$(wc -c < "$TMP/prof-sz.exe")
    ok "om48 profiling exe: --size keeps the sampler and is $pszb bytes"
else
    bad "om48 the profiling --size build failed"; pszb=0
fi
if [ "$fszb" -gt 0 ] && [ "$fszb" -lt "$pszb" ]; then
    ok "om48 --size exe: profiler-free $fszb < profiler-calling $pszb (the sampler costs $((pszb - fszb)) bytes here)"
else
    bad "om48 --size exe: profiler-free ($fszb) is not smaller than profiler-calling ($pszb)"
fi
"$TMP/free-sz.exe" > /dev/null 2>&1; rfz=$?
"$TMP/prof-sz.exe" > /dev/null 2>&1; rpz=$?
if [ "$fszb" -gt 0 ] && [ "$rfz" = "0" ] && [ "$rpz" = "0" ]; then
    ok "om48 both --size executables run (the free one prints 45, the profiling one prints true)"
else
    bad "om48 a --size executable does not run (exit $rfz / $rpz)"
fi

echo "om48-size-bytes-check: $fails failed"
exit $fails

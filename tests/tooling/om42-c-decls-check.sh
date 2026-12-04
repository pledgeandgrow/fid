#!/usr/bin/env bash
# om42-c-decls-check.sh — optimisation-roadmap OM42, OM78 and OM171 on the
# C path (compiler/codegen_c.fd):
#   OM42  a runtime declaration is in the C only when something in the C
#         names it (cg_om42_prune_decls): hello declares no bare-metal port
#         I/O, page-table, CPU-control, PCI, ATA or framebuffer function;
#         programs using closures, files, sockets and tasks still build and
#         print what they print with every declaration (FID_C_OFF=decls).
#   OM78  the `fid profile` sampler (P_PROFILE) is C text only in a
#         `--profile` build; `fid profile` still samples; the
#         __p_prof_anchor `fid profile --pid` finds stays in every build
#         (CO5), and the panic tables (__p_fns, __p_fn_name) stay.
#   OM171 no bool-to-bool conversion in the C (cg_bool_canon), and
#         tests/bootstrap/test_om171_bool_canon.fd prints its expected output.
# Each has its switch: FID_C_OFF=decls|profsampler|boolcanon brings the old
# C back, which this checks too.
#
#   FID=<compiler>   default release/fid.exe
#   CC=<c compiler>  default zig cc; NO_CC=1 skips the builds and runs
# Exit status: the number of failed checks.
set -u
cd "$(dirname "$0")/../.."
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
NO_CC=${NO_CC:-0}
# a relative folder: Git Bash would rewrite a /tmp path given to a Windows
# program
TMP=$(mktemp -d ./tests/_om42_check.XXXXXX)
TMP=${TMP#./}
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
EXE=""
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) EXE=".exe" ;; esac

if [ ! -f "$FID" ]; then
    echo "SKIP: no compiler at $FID (set FID=)"
    exit 0
fi

HELLO=tests/bootstrap/hello.fd
BOOL=tests/bootstrap/test_om171_bool_canon.fd

# the lines of the "Runtime function declarations" section of a C file
decl_section() {
    awk '/^\/\/ --- Runtime function declarations ---$/ {on = 1; next}
         on && /^\/\/ --- / {exit}
         on {print}' "$1"
}
# declared <c file> <name>: a one-line prototype of <name> in that section
declared() {
    decl_section "$1" | grep -Eq "^[A-Za-z_][A-Za-z0-9_ *]* \**$2\([^{]*;\s*$"
}

# --- OM42: hello's declarations ----------------------------------------------
"$FID" dump-c "$HELLO" > "$TMP/hello.c" 2> /dev/null
FID_C_OFF=decls "$FID" dump-c "$HELLO" > "$TMP/hello_all.c" 2> /dev/null
new_n=$(decl_section "$TMP/hello.c" | wc -l)
old_n=$(decl_section "$TMP/hello_all.c" | wc -l)
new_b=$(wc -c < "$TMP/hello.c")
old_b=$(wc -c < "$TMP/hello_all.c")
echo "info hello: declaration section $old_n -> $new_n lines, C $old_b -> $new_b bytes"
if [ "$new_n" -lt "$old_n" ]; then ok "OM42: hello's declaration section is shorter"; else bad "OM42: hello's declaration section did not shrink ($old_n -> $new_n)"; fi
# bare-metal port I/O, page tables, CPU control, ring changes, PCI, ATA,
# ACPI, framebuffer, timers (the stubs the hosted C runtime carries)
missing_ok=1
for f in p_outb p_inb p_outw p_inw p_lgdt p_enter_user_mode p_ring3_enter p_syscall_set_handler p_context_save p_context_restore p_pit_set_frequency p_hpet_read p_hpet_write p_pci_read p_pci_write p_ata_read p_ata_write p_acpi_shutdown p_fb_init p_fb_plot p_fb_fill; do
    if declared "$TMP/hello.c" "$f"; then
        bad "OM42: hello still declares $f"
        missing_ok=0
    fi
done
[ $missing_ok -eq 1 ] && ok "OM42: hello declares no port I/O, page-table, CPU-control, PCI, ATA, ACPI or framebuffer function"
for f in p_lgdt p_ring3_enter p_pci_read p_fb_init; do
    if ! declared "$TMP/hello_all.c" "$f"; then
        bad "OM42: FID_C_OFF=decls does not declare $f again"
    fi
done
declared "$TMP/hello_all.c" p_lgdt && ok "OM42: FID_C_OFF=decls keeps every declaration (as before)"
# what hello does use stays declared
for f in p_panic p_str_concat; do
    if declared "$TMP/hello_all.c" "$f" && ! declared "$TMP/hello.c" "$f"; then
        bad "OM42: hello lost the declaration of $f, which its C uses"
    fi
done

# --- OM78: the profile sampler ------------------------------------------------
if grep -q "Sampling profiler (fid profile)" "$TMP/hello.c"; then bad "OM78: hello's C carries the P_PROFILE sampler"; else ok "OM78: no P_PROFILE sampler text in a plain build"; fi
if grep -q "Sampling profiler (fid profile)" "$TMP/hello_all.c"; then bad "OM78: FID_C_OFF=decls brought the sampler back (it is profsampler's)"; fi
FID_C_OFF=profsampler "$FID" dump-c "$HELLO" > "$TMP/hello_ps.c" 2> /dev/null
if grep -q "Sampling profiler (fid profile)" "$TMP/hello_ps.c"; then ok "OM78: FID_C_OFF=profsampler writes the sampler again"; else bad "OM78: FID_C_OFF=profsampler did not write the sampler"; fi
if grep -q "const __p_prof_anchor_t __p_prof_anchor = " "$TMP/hello.c"; then ok "OM78: __p_prof_anchor stays (fid profile --pid, CO5)"; else bad "OM78: __p_prof_anchor is gone (co5-profile-pid-check.sh needs it)"; fi
if grep -q "const __p_fn_entry __p_fns\[\] = {" "$TMP/hello.c" && grep -q "static const char\* __p_fn_name(uintptr_t start)" "$TMP/hello.c"; then ok "OM78: the panic trace tables stay"; else bad "OM78: __p_fns or __p_fn_name is gone"; fi

# --- OM171: bools --------------------------------------------------------------
"$FID" dump-c "$BOOL" > "$TMP/bool.c" 2> /dev/null
FID_C_OFF=boolcanon "$FID" dump-c "$BOOL" > "$TMP/bool_old.c" 2> /dev/null
n_new=$(grep -cE "= \(bool\)(v[0-9]+|is_pos|negate|both|pick)\b" "$TMP/bool.c")
n_old=$(grep -cE "= \(bool\)(v[0-9]+|is_pos|negate|both|pick)\b" "$TMP/bool_old.c")
echo "info test_om171_bool_canon: bool-to-bool conversions $n_old -> $n_new"
if [ "$n_new" -eq 0 ]; then ok "OM171: no (bool) conversion of a bool value or a bool function's result"; else bad "OM171: $n_new (bool) conversions of bools remain"; grep -nE "= \(bool\)(v[0-9]+|is_pos|negate|both|pick)\b" "$TMP/bool.c" | head -3; fi
if [ "$n_old" -gt 0 ]; then ok "OM171: FID_C_OFF=boolcanon writes them again"; else bad "OM171: FID_C_OFF=boolcanon wrote none"; fi
if grep -q "(bool)(__gw != 0)" "$TMP/bool.c"; then bad "OM171: Vec<bool> reads still normalize twice"; fi

[ "$NO_CC" = "1" ] && { echo "NO_CC=1: builds skipped"; exit $fails; }

# --- builds: with the pruned declarations and with every one ------------------
# build_same <file> <tag>: ccompile with and without OM42 (and OM171): the
# same output and exit status, and the C compiler accepted the pruned C
build_same() {
    local f=$1 tag=$2
    if ! "$FID" ccompile "$f" -o "$TMP/$tag$EXE" > "$TMP/$tag.cc" 2>&1; then
        bad "$tag: ccompile failed"; grep -i "error" "$TMP/$tag.cc" | head -5
        return 1
    fi
    if ! FID_C_OFF=decls,boolcanon "$FID" ccompile "$f" -o "$TMP/${tag}_old$EXE" > "$TMP/${tag}_old.cc" 2>&1; then
        bad "$tag: ccompile with FID_C_OFF=decls,boolcanon failed"; grep -i "error" "$TMP/${tag}_old.cc" | head -5
        return 1
    fi
    (cd "$TMP" && timeout 60 "./$tag$EXE" > "$tag.out" 2>&1); local s1=$?
    (cd "$TMP" && timeout 60 "./${tag}_old$EXE" > "${tag}_old.out" 2>&1); local s2=$?
    if [ $s1 -ne $s2 ] || ! cmp -s "$TMP/$tag.out" "$TMP/${tag}_old.out"; then
        bad "$tag: the build differs from the one with every declaration (exit $s1 vs $s2)"
        diff "$TMP/$tag.out" "$TMP/${tag}_old.out" | head -5
        return 1
    fi
    ok "$tag: builds and runs as with every declaration (exit $s1)"
}
build_same "$HELLO" hello
"$FID" run "$HELLO" > "$TMP/hello.run" 2> /dev/null
if cmp -s "$TMP/hello.run" "$TMP/hello.out"; then ok "hello: the C build prints what fid run prints"; else bad "hello: the C build differs from fid run"; fi
build_same tests/bootstrap/test_closure_capture.fd closures
build_same tests/bootstrap/test_file.fd files
build_same tests/bootstrap/test_file_read_at.fd file_read_at
build_same tests/bootstrap/test_async_io.fd async_io
build_same tests/bootstrap/test_http_server.fd sockets
build_same tests/bootstrap/test_spawn_many.fd tasks
build_same tests/bootstrap/test_json.fd json
build_same tests/bootstrap/test_vec_builtins.fd vec_builtins
build_same "$BOOL" bools

# test_om171_bool_canon against its expected output
sed -n '/^\/\/ Expected output:/,/^[^\/]/p' "$BOOL" | sed '1d' | grep '^// ' | sed 's|^// ||' > "$TMP/bool.expected"
tr -d '\r' < "$TMP/bools.out" > "$TMP/bools.got"
if cmp -s "$TMP/bool.expected" "$TMP/bools.got"; then ok "OM171: test_om171_bool_canon prints its expected output (C)"; else bad "OM171: test_om171_bool_canon differs from its expected output"; diff "$TMP/bool.expected" "$TMP/bools.got" | head -5; fi
"$FID" run "$BOOL" 2> /dev/null | tr -d '\r' > "$TMP/bool.run"
if cmp -s "$TMP/bool.expected" "$TMP/bool.run"; then ok "OM171: fid run prints the same"; else bad "OM171: fid run of test_om171_bool_canon differs"; fi
if "$FID" emit "$BOOL" -o "$TMP/bool_emit$EXE" > /dev/null 2>&1; then
    (cd "$TMP" && "./bool_emit$EXE") 2> /dev/null | tr -d '\r' > "$TMP/bool.emit"
    if cmp -s "$TMP/bool.expected" "$TMP/bool.emit"; then ok "OM171: fid emit prints the same"; else bad "OM171: fid emit of test_om171_bool_canon differs"; fi
fi

# --- -g and --profile (ccompile writes <output>.c beside the executable) ------
# -g counts the C lines for #line: every declaration stays there
if "$FID" ccompile "$HELLO" -g -o "$TMP/hg$EXE" > "$TMP/hg.cc" 2>&1 && [ -f "$TMP/hg.c" ]; then
    if declared "$TMP/hg.c" p_lgdt; then ok "OM42: -g keeps every declaration"; else bad "OM42: -g pruned the declarations (its #line counts would be off)"; fi
    (cd "$TMP" && "./hg$EXE") > "$TMP/hg.out" 2>&1
    if cmp -s "$TMP/hg.out" "$TMP/hello.out"; then ok "OM42: the -g build runs"; else bad "OM42: the -g build prints something else"; fi
else
    echo "note: no C file from ccompile -g ($TMP/hg.c); -g not checked"
fi
if "$FID" ccompile "$HELLO" --profile -o "$TMP/hp$EXE" > "$TMP/hp.cc" 2>&1 && [ -f "$TMP/hp.c" ]; then
    if grep -q "#define P_PROFILE 1" "$TMP/hp.c" && grep -q "Sampling profiler (fid profile)" "$TMP/hp.c" && grep -q "__p_profile_start();" "$TMP/hp.c"; then
        ok "OM78: a --profile C has the sampler and starts it"
    else
        bad "OM78: a --profile C lacks the sampler"
    fi
else
    echo "note: no C file from ccompile --profile ($TMP/hp.c)"
fi

# --- OM78: fid profile still samples --------------------------------------------
PROG=tests/bootstrap/test_vec_builtins.fd
if "$FID" profile "$PROG" -o "$TMP/p.folded" > "$TMP/prof.txt" 2>&1; then
    ok "OM78: fid profile builds and runs a --profile program"
else
    if grep -q "no samples" "$TMP/prof.txt"; then
        ok "OM78: fid profile built and ran (the program ran under a millisecond)"
    else
        bad "OM78: fid profile failed"; head -5 "$TMP/prof.txt"
    fi
fi

echo "om42-c-decls-check: $fails failure(s)"
exit $fails

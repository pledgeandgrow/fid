#!/usr/bin/env bash
# OM31/OM32/OM34/OM38/OM39/OM47/OM48/OM74/OM81/OM108/OM109/OM111/OM114/OM134: the C path's
# pruning modes, diagnostics and the size mode. Needs a C compiler ($CC,
# else zig cc) for the ccompile parts.
#   FID=build/x/fid-dev.exe bash tests/tooling/om-c-prune-modes-check.sh
set -u
FID=${FID:-release/fid.exe}
export CC=${CC:-zig cc}
TMP=${TMPDIR:-/tmp}/fid-omc-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

cat > "$TMP/dead.fd" <<'FD'
fn zz_om31_never_called() -> i64 {
    println("dead string zz_om31_dead_only");
    return 1000;
}

fn main() -> i64 {
    println("om31 live");
    return 0;
}
FD

# OM31: the forced dynamic-registration mode keeps (and registers) it
FID_C_REGISTER_ALL=1 "$FID" dump-c "$TMP/dead.fd" > "$TMP/regall.c" 2>/dev/null
if grep -q 'p_thread_register("zz_om31_never_called"' "$TMP/regall.c"; then
    ok "om31 FID_C_REGISTER_ALL=1 keeps and registers a dead function"
else
    bad "om31 FID_C_REGISTER_ALL=1 lost the dead function"
fi

# OM34: what pruning saves on hello (bytes of C, reported)
"$FID" dump-c tests/bootstrap/hello.fd > "$TMP/hello.c" 2>/dev/null
FID_C_PRUNE=0 "$FID" dump-c tests/bootstrap/hello.fd > "$TMP/hello-all.c" 2>/dev/null
pb=$(wc -c < "$TMP/hello.c"); ab=$(wc -c < "$TMP/hello-all.c")
if [ "$pb" -gt 0 ] && [ "$pb" -lt "$ab" ]; then
    ok "om34 hello C: $pb bytes pruned, $ab whole ($((ab - pb)) bytes saved)"
else
    bad "om34 pruned hello C ($pb) is not smaller than the whole ($ab)"
fi

# OM39: the verbose mode names what it dropped
FID_C_PRUNE_DIAG=1 "$FID" dump-c "$TMP/dead.fd" > /dev/null 2> "$TMP/diag.err"
if grep -q '\[c-prune\] dropped: zz_om31_never_called' "$TMP/diag.err" && grep -q '\[c-prune\] functions live/total' "$TMP/diag.err"; then
    ok "om39 FID_C_PRUNE_DIAG=1 lists dropped symbols"
else
    bad "om39 FID_C_PRUNE_DIAG=1 did not list the dropped function"
fi

# OM114: a live call to a function the live set lost (forced) is reported
# by the compiler with caller, callee, edge kind and the workaround
cat > "$TMP/om114.fd" <<'FD'
fn zz_om114_helper(x: i64) -> i64 {
    return x * 3;
}

fn main() -> i64 {
    println(zz_om114_helper(14));
    return 0;
}
FD
FID_C_PRUNE_DROP=zz_om114_helper "$FID" ccompile "$TMP/om114.fd" -o "$TMP/om114.exe" > "$TMP/om114.out" 2> "$TMP/om114.err"
rc=$?
if [ $rc -ne 0 ] && grep -q "left out \`zz_om114_helper\`, which \`main\` reaches by a call edge" "$TMP/om114.out" "$TMP/om114.err" && grep -q 'FID_C_PRUNE=0' "$TMP/om114.out" "$TMP/om114.err"; then
    ok "om114 missing callee named with caller, edge kind and FID_C_PRUNE=0"
else
    bad "om114 forced omission not diagnosed (rc=$rc)"; cat "$TMP/om114.out" "$TMP/om114.err" | grep -v '^\[' | head -5
fi
if "$FID" ccompile "$TMP/om114.fd" -o "$TMP/om114b.exe" > /dev/null 2>&1 && [ "$("$TMP/om114b.exe")" = "42" ]; then
    ok "om114 the same program without the forced omission builds and runs"
else
    bad "om114 the program itself does not build"
fi

# OM109: a dead global's initializer roots nothing; a live one's does
cat > "$TMP/om109.fd" <<'FD'
var g_om109_dead: str = "zz_om109_target";
var g_om109_live: str = "zz_om109_kept";

fn zz_om109_target() -> i64 {
    return 1;
}

fn zz_om109_kept() -> i64 {
    return 2;
}

fn main() -> i64 {
    println(g_om109_live);
    return 0;
}
FD
"$FID" dump-c "$TMP/om109.fd" > "$TMP/om109.c" 2>/dev/null
if ! grep -q 'zz_om109_target(' "$TMP/om109.c" && grep -q 'zz_om109_kept(' "$TMP/om109.c"; then
    ok "om109 only surviving globals' initializers root functions"
else
    bad "om109 dead initializer kept its function, or the live one lost it"
fi
FID_C_INIT_ROOTS=all "$FID" dump-c "$TMP/om109.fd" > "$TMP/om109all.c" 2>/dev/null
if grep -q 'zz_om109_target(' "$TMP/om109all.c"; then
    ok "om109 FID_C_INIT_ROOTS=all restores every initializer edge"
else
    bad "om109 FID_C_INIT_ROOTS=all did not restore the edge"
fi

# OM47: hosted hello has no bare-metal or hardware primitive (port I/O, MSR,
# the APICs, physical memory, the kernel and device stubs, the volatile MMIO
# accessors: codegen_c.fd cg_is_bare_prim); a program calling one gets them
if grep -Eq 'p_inb\(|p_msr_read\(|p_lapic_write\(|_phys_mem\[|p_lgdt\(|p_pci_read\(|p_acpi_shutdown\(|p_fb_init\(|p_volatile_load\(' "$TMP/hello.c"; then
    bad "om47 hosted hello carries bare-metal or hardware primitives"
else
    ok "om47 hosted hello has no port I/O, MSR, APIC, physical-memory, kernel, device or volatile-access primitive"
fi
cat > "$TMP/om47.fd" <<'FD'
fn send(c: i64) {
    p_serial_putc(c);
    p_pci_write(0, 0, 0, 0, 0);
}

fn main() -> i64 {
    send(65);
    println("sent " + int_to_str(p_pci_read(0, 0, 0, 0)));
    return 0;
}
FD
if "$FID" ccompile "$TMP/om47.fd" -o "$TMP/om47.exe" > /dev/null 2>&1 && [ "$("$TMP/om47.exe")" = "sent 0" ]; then
    ok "om47 a program that calls p_serial_putc and p_pci_read still builds and runs"
else
    bad "om47 a program calling a bare primitive does not build"
fi
# OM47, the Linux side. The C path writes one C text for every hosted target
# (the platforms are #if blocks in it), so the grep above covers Linux too;
# Linux's own part is that the link and the run work there. On Windows the
# program is built for x86_64-linux and run in WSL when WSL answers.
if command -v wsl.exe > /dev/null 2>&1 && [ "$(timeout 60 wsl.exe -e sh -c 'echo wsl-ok' 2>/dev/null | tr -d '\r')" = "wsl-ok" ]; then
    linpath=$(cygpath -m "$TMP" | sed -E 's|^([A-Za-z]):|/mnt/\L\1|')/om47lin
    if "$FID" ccompile "$TMP/om47.fd" --target x86_64-linux -o "$TMP/om47lin" > /dev/null 2>&1 \
        && [ "$(MSYS_NO_PATHCONV=1 timeout 60 wsl.exe -- "$linpath" 2>/dev/null | tr -d '\r')" = "sent 0" ]; then
        ok "om47 a program that calls p_serial_putc and p_pci_read builds and runs for x86_64-linux"
    else
        bad "om47 a program calling a bare primitive does not build or run for x86_64-linux"
    fi
fi

# OM74: each panic file name is stored once
n_core=$(grep -c '^static const char __p_ff[0-9]*\[\] = "stdlib/core.fd";' "$TMP/hello.c")
n_lit=$(grep -c '^    "stdlib/core.fd",$' "$TMP/hello.c")
if [ "$n_core" = "1" ] && [ "$n_lit" = "0" ]; then
    ok "om74 stdlib/core.fd stored once in the panic file table"
else
    bad "om74 panic file names not deduplicated ($n_core definitions, $n_lit table literals)"
fi

# OM32: hello's C has a prototype before every external definition
if command -v zig > /dev/null 2>&1; then
    if zig cc -c -w -Wmissing-prototypes -Werror=missing-prototypes -o "$TMP/hello.o" "$TMP/hello.c" 2> "$TMP/proto.err"; then
        ok "om32 hello C compiles with -Werror=missing-prototypes"
    else
        bad "om32 missing prototypes:"; grep -o "no previous prototype for function '[^']*'" "$TMP/proto.err" | sort -u | head -10
    fi
else
    echo "skip om32 (no zig)"
fi

# OM48/OM81: --size drops the attach anchor and FID_PROF sampler, adds -Os
# and linker GC; the program behaves the same
"$FID" dump-c tests/bootstrap/hello.fd --size > "$TMP/hello-size.c" 2>/dev/null
if grep -q '__p_prof_anchor' "$TMP/hello.c" && ! grep -q '__p_prof_anchor' "$TMP/hello-size.c" && grep -q 'no sampler' "$TMP/hello-size.c"; then
    ok "om48 --size C has no profiler anchor or FID_PROF sampler"
else
    bad "om48 --size C still has profiling-only parts"
fi
"$FID" ccompile tests/bootstrap/hello.fd -o "$TMP/h.exe" > /dev/null 2>&1
"$FID" ccompile tests/bootstrap/hello.fd -o "$TMP/hs.exe" --size > /dev/null 2>&1
if [ -f "$TMP/h.exe" ] && [ -f "$TMP/hs.exe" ] && [ "$("$TMP/h.exe")" = "$("$TMP/hs.exe")" ]; then
    hb=$(wc -c < "$TMP/h.exe"); sb=$(wc -c < "$TMP/hs.exe")
    if [ "$sb" -lt "$hb" ]; then
        ok "om81 ccompile --size: $sb bytes vs $hb (same output)"
    else
        bad "om81 --size binary ($sb) not smaller than default ($hb)"
    fi
else
    bad "om81 --size build failed or prints differently"
fi

# OM59/OM81: the artifact key distinguishes --size even at the same explicit
# C optimization level. Repeating either mode reuses only its own artifact.
cache_exe="$TMP/cache-key.exe"
if "$FID" ccompile tests/bootstrap/hello.fd --cc-opt 2 -o "$cache_exe" > "$TMP/cache-default.log" 2>&1; then
    default_sum=$(sha256sum "$cache_exe" | cut -d' ' -f1)
    rm -f "$cache_exe"
    "$FID" ccompile tests/bootstrap/hello.fd --size --cc-opt 2 -o "$cache_exe" > "$TMP/cache-size.log" 2>&1
    size_sum=$(sha256sum "$cache_exe" | cut -d' ' -f1)
    if ! grep -q 'Reused cached artifact' "$TMP/cache-size.log" && [ "$size_sum" != "$default_sum" ]; then
        ok "om59 --size --cc-opt 2 does not reuse the default --cc-opt 2 artifact"
    else
        bad "om59 size/default cache collision or missing size build"
    fi
    rm -f "$cache_exe"
    "$FID" ccompile tests/bootstrap/hello.fd --size --cc-opt 2 -o "$cache_exe" > "$TMP/cache-size2.log" 2>&1
    size_sum2=$(sha256sum "$cache_exe" | cut -d' ' -f1)
    if grep -q 'Reused cached artifact' "$TMP/cache-size2.log" && [ "$size_sum2" = "$size_sum" ]; then
        ok "om59 an identical --size build reuses a byte-identical artifact"
    else
        bad "om59 repeated --size build did not reuse its own artifact"
    fi
    rm -f "$cache_exe"
    "$FID" ccompile tests/bootstrap/hello.fd --cc-opt 2 -o "$cache_exe" > "$TMP/cache-default2.log" 2>&1
    default_sum2=$(sha256sum "$cache_exe" | cut -d' ' -f1)
    if grep -q 'Reused cached artifact' "$TMP/cache-default2.log" && [ "$default_sum2" = "$default_sum" ]; then
        ok "om59 returning to default mode reuses the original artifact"
    else
        bad "om59 default artifact changed after a --size build"
    fi
else
    bad "om59 initial cache-key build failed"
fi
cat > "$TMP/om48p.fd" <<'FD'
fn main() -> i64 {
    val r: i64 = p_prof_start();
    p_prof_stop();
    println(r <= 0);
    return 0;
}
FD
if "$FID" dump-c "$TMP/om48p.fd" --size 2>/dev/null | grep -q 'static volatile int __p_sp_on'; then
    ok "om48 a program calling p_prof_* keeps the sampler under --size"
else
    bad "om48 --size dropped the sampler of a program that calls p_prof_start"
fi

# OM38: --lib roots the exports; a private dead function is still pruned
cat > "$TMP/om38lib.fd" <<'FD'
fn om38_private_helper(a: i64) -> i64 {
    return a + 1;
}

fn zz_om38_private_dead() -> i64 {
    return 99;
}

@export
fn om38_add(a: i64, b: i64) -> i64 {
    return om38_private_helper(a) + b - 1;
}
FD
(cd "$TMP" && "$FID" ccompile om38lib.fd --lib -o om38lib > lib.out 2> lib.err)
libc=$(ls "$TMP"/om38lib*.c 2>/dev/null | head -1)
if [ -n "$libc" ] && grep -q 'om38_add' "$libc" && grep -q 'om38_private_helper' "$libc" && ! grep -q 'zz_om38_private_dead' "$libc"; then
    ok "om38 --lib keeps the export and its callee, prunes the private dead function"
else
    bad "om38 --lib C (${libc:-none}) wrong"; grep -v '^\[' "$TMP/lib.out" "$TMP/lib.err" | head -5
fi
if [ -f "$TMP/om38lib.h" ] && grep -q 'om38_add' "$TMP/om38lib.h"; then
    ok "om38 --lib header declares the export"
else
    bad "om38 --lib header missing the export"
fi
cat > "$TMP/nomain.fd" <<'FD'
fn om38_nomain_a() -> i64 {
    return 1;
}

fn om38_nomain_b() -> i64 {
    return om38_nomain_a() + 1;
}
FD
"$FID" dump-c "$TMP/nomain.fd" > "$TMP/nomain.c" 2>/dev/null
if grep -q 'om38_nomain_a(' "$TMP/nomain.c" && grep -q 'om38_nomain_b(' "$TMP/nomain.c"; then
    ok "om38 a module without main keeps every function (no executable roots)"
else
    bad "om38 no-main module lost functions"
fi

# OM134: dead stack slots go after promotion (emit runs the mid-end); the
# same output with the pass off
cat > "$TMP/om134.fd" <<'FD'
struct P {
    x: i64,
    y: i64,
}

fn sum_to(n: i64) -> i64 {
    var t: i64 = 0;
    var i: i64 = 0;
    var unused_tmp: i64 = 5;
    while i < n {
        t = t + i;
        i = i + 1;
    }
    val p: P = P { x: t, y: 2 };
    return p.x * p.y;
}

fn main() -> i64 {
    println(sum_to(10));
    return 0;
}
FD
FID_IROPT_STATS=1 "$FID" emit "$TMP/om134.fd" -o "$TMP/om134.exe" > /dev/null 2> "$TMP/om134.err"
FID_IROPT_OFF=dalloca "$FID" emit "$TMP/om134.fd" -o "$TMP/om134off.exe" > /dev/null 2>&1
o1=$("$TMP/om134.exe" 2>&1); o2=$("$TMP/om134off.exe" 2>&1)
nd=$(grep -o 'dead allocas [0-9]*' "$TMP/om134.err" | head -1 | grep -o '[0-9]*$')
if [ "$o1" = "90" ] && [ "$o2" = "90" ] && [ -n "$nd" ]; then
    ok "om134 dead allocas pass: same output on and off ($nd functions changed)"
else
    bad "om134 outputs '$o1' / '$o2', stats '${nd:-none}'"
fi

# OM111: the libraries linked are the final live graph's: a library a live
# function calls gets its PLINK line, one only a dead function calls does
# not. FID_C_PRUNE=0 emits every *lowered* function; lowering has already
# omitted the dead caller, so the fallback must make the same link choice.
# Only the C is read (dump-c): neither library exists.
cat > "$TMP/om111.fd" <<'FD'
// SAFETY: libraries no machine has; only the C is generated.
extern "C" link "zz_om111_used" {
    fn zz_om111_used_fn(x: i64) -> i64;
}

// SAFETY: as above.
extern "C" link "zz_om111_dead" {
    fn zz_om111_dead_fn(x: i64) -> i64;
}

fn om111_live(x: i64) -> i64 {
    var r: i64 = 0;
    // SAFETY: never run; the C is only generated.
    unsafe { r = zz_om111_used_fn(x); }
    return r;
}

fn om111_dead(x: i64) -> i64 {
    var r: i64 = 0;
    // SAFETY: never run.
    unsafe { r = zz_om111_dead_fn(x); }
    return r;
}

fn main() -> i64 {
    println(om111_live(1));
    return 0;
}
FD
"$FID" dump-c "$TMP/om111.fd" > "$TMP/om111.c" 2>/dev/null
FID_C_PRUNE=0 "$FID" dump-c "$TMP/om111.fd" > "$TMP/om111all.c" 2>/dev/null
if grep -q '// PLINK: zz_om111_used' "$TMP/om111.c" && ! grep -q '// PLINK: zz_om111_dead' "$TMP/om111.c"; then
    ok "om111 the live function's library is linked, the dead one's is not"
else
    bad "om111 PLINK lines: $(grep -o '// PLINK: zz_om111_[a-z]*' "$TMP/om111.c" | tr '\n' ' ')"
fi
if grep -q '// PLINK: zz_om111_used' "$TMP/om111all.c" && ! grep -q '// PLINK: zz_om111_dead' "$TMP/om111all.c"; then
    ok "om111 FID_C_PRUNE=0 keeps the live graph's library choice"
else
    bad "om111 FID_C_PRUNE=0 PLINK lines: $(grep -o '// PLINK: zz_om111_[a-z]*' "$TMP/om111all.c" | tr '\n' ' ')"
fi

# OM108: a global nothing names loses an initializer that only allocates
# (Vec::new()); one that prints or panics still runs at startup, named or
# not. FID_INIT_PRUNE=0 runs them all again.
cat > "$TMP/om108.fd" <<'FD'
var zz_om108_alloc: Vec<i64> = Vec::new();
var zz_om108_map: HashMap<str, i64> = HashMap::new();
var zz_om108_io: i64 = om108_say();

fn om108_say() -> i64 {
    println("om108 init ran");
    return 1;
}

fn main() -> i64 {
    println("om108 main");
    return 0;
}
FD
cat > "$TMP/om108p.fd" <<'FD'
var zz_om108_boom: i64 = om108_boom(3);

fn om108_boom(n: i64) -> i64 {
    var v: Vec<i64> = Vec::new();
    v.push(n);
    return v.get(n);
}

fn main() -> i64 {
    println("om108 main ran");
    return 0;
}
FD
"$FID" dump-c "$TMP/om108.fd" > "$TMP/om108.c" 2>/dev/null
FID_INIT_PRUNE=0 "$FID" dump-c "$TMP/om108.fd" > "$TMP/om108keep.c" 2>/dev/null
if [ -s "$TMP/om108.c" ] && ! grep -q '_g_zz_om108_alloc\b' "$TMP/om108.c" && ! grep -q '_g_zz_om108_map\b' "$TMP/om108.c" && grep -q 'om108_say' "$TMP/om108.c"; then
    ok "om108 unnamed allocating initializers are gone, the printing one stays"
else
    bad "om108 C: alloc $(grep -c '_g_zz_om108_alloc' "$TMP/om108.c"), map $(grep -c '_g_zz_om108_map' "$TMP/om108.c"), say $(grep -c 'om108_say' "$TMP/om108.c")"
fi
if grep -q '_g_zz_om108_alloc' "$TMP/om108keep.c"; then
    ok "om108 FID_INIT_PRUNE=0 keeps every initializer"
else
    bad "om108 FID_INIT_PRUNE=0 still dropped the allocating initializer"
fi
o108=$("$FID" run "$TMP/om108.fd" 2>&1 | grep -v '^\[')
if [ "$o108" = "om108 init ran
om108 main" ]; then
    ok "om108 the printing initializer still runs before main (run)"
else
    bad "om108 run printed: $o108"
fi
o108p=$("$FID" run "$TMP/om108p.fd" 2>&1); rc108p=$?
if [ $rc108p -ne 0 ] && ! echo "$o108p" | grep -q 'om108 main ran'; then
    ok "om108 a panicking initializer of an unnamed global still panics at startup"
else
    bad "om108 panicking initializer skipped (rc $rc108p): $(echo "$o108p" | head -2)"
fi

if [ $fails -eq 0 ]; then
    echo "om-c-prune-modes-check: PASS"
    exit 0
fi
echo "om-c-prune-modes-check: $fails FAILED"
exit 1

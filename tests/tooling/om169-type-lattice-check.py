#!/usr/bin/env python3
# OM169 (docs/roadmap/optimisation-roadmap.md): the generated-C type lattice is
# written down in docs/reference/codegen-c-types.md and the compiler follows it.
#
#   FID=<fid> CC="zig cc" python3 tests/tooling/om169-type-lattice-check.py
#
# Part 1 dumps a probe program's C with `fid dump-c` and checks each IR type's
# documented C form appears (c_type / c_type_global / out-param rule,
# codegen_c.fd:1230/1304/1466). Part 2 mutates the generated C (the int64_t
# slot that receives 2^40 becomes int32_t), compiles both versions with the
# host's flags (`fid ccompile` uses -w and links -lws2_32 on Windows) and
# requires different output: the mapping in the document is what the code uses.
import os, re, subprocess, sys, tempfile

FID = os.environ.get("FID", "release/fid.exe")
CC = os.environ.get("CC", "zig cc")

PROBE = r"""
struct Probe { a: i64, b: f64 }

fn take(v: Vec<i64>, s: str, p: Probe) -> i64 {
    return v.len() + str_len(s) + p.a;
}

fn mkp() -> Probe {
    return Probe { a: 1, b: 2.0 };
}

fn main() -> i64 {
    var big: i64 = 1099511627776;
    var v: Vec<i64> = Vec::new();
    v.push(big);
    var s: str = "hi";
    var p: Probe = mkp();
    var f: f64 = 2.5;
    var g: f32 = 1.5;
    var u: u64 = 7;
    var b: bool = true;
    var arr: [i64; 2] = [1, 2];
    println(int_to_str(take(v, s, p) + big + u + arr[0] + arr[1]));
    if b { println(f + g); }
    return 0;
}
"""

# (IR type / rule, regex expected in the dumped C for the probe)
EXPECT = [
    ("i64 local slot", r"int64_t\s+v\d+\s*=\s*0"),
    ("the 2^40 constant flows through it", r"=\s*1099511627776LL"),
    ("u64 local", r"uint64_t\s+v\d+"),
    ("f64 local", r"double\s+v\d+"),
    ("f32 local", r"float\s+v\d+"),
    ("bool local", r"\bbool\s+v\d+"),
    ("str is const char* in C", r"const char\*"),
    ("Vec param is a void* handle", r"take\(void\*\s*\w+,\s*void\*\s*\w+,\s*void\*\s*\w+,\s*void\*\s*\w+\)"),
    ("struct definition emitted", r"struct Probe_s\s*\{"),
    ("struct return via hidden out-param (void*)", r"static void mkp\(void\*\s*\w+,\s*void\*\s*\w+\)"),
    ("array local of i64", r"int64_t\s+\w+\s*\[\s*2\s*\]"),
]

fails = 0
def ok(m): print("ok   " + m)
def bad(m):
    global fails; fails += 1; print("FAIL " + m)

def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

tmp = tempfile.mkdtemp(prefix="fid-om169-")
probe = os.path.join(tmp, "probe.fd")
open(probe, "w").write(PROBE)

r = run([FID, "dump-c", probe])
if r.returncode != 0:
    print("FAIL dump-c of the probe: " + r.stderr.strip()[:300]); sys.exit(1)
c = r.stdout
c_path = os.path.join(tmp, "probe.c")
open(c_path, "w").write(c)

for label, pat in EXPECT:
    if re.search(pat, c):
        ok("om169 %s present in the generated C" % label)
    else:
        bad("om169 %s: /%s/ not found in the generated C" % (label, pat))

# global storage: a global struct is stored by value (c_type_global, not a pointer)
g = os.path.join(tmp, "glob.fd")
body = PROBE.replace("struct Probe { a: i64, b: f64 }\n\n", "", 1).replace("fn main", "fn main2")
open(g, "w").write("struct Probe { a: i64, b: f64 }\nvar gp: Probe = Probe { a: 1, b: 0.5 };\n" + body)
r = run([FID, "dump-c", g])
if r.returncode == 0 and re.search(r"struct Probe_s\s+\w+\s*=", r.stdout):
    ok("om169 a global struct is stored by value (c_type_global)")
else:
    bad("om169 no by-value global struct storage found (rc=%s)" % r.returncode)

# Part 2: in main, narrow the int64_t slot that receives 2^40 to int32_t.
libs = ["-lws2_32"] if os.name == "nt" else ["-lm"]
ma = re.search(r"(\w+)\s*=\s*1099511627776LL\s*;", c)
mi = re.search(r"static int64_t main_entry\s*\(", c)
if not ma or not mi:
    bad("om169 mutation hook: main_entry or the 2^40 assignment not found")
else:
    var = ma.group(1)
    tail = c[mi.start():]
    decl = re.search(r"int64_t\s+%s\s*=\s*0\s*;" % var, tail)
    if not decl:
        bad("om169 mutation hook: no `int64_t %s = 0;` in main" % var)
    else:
        abs_decl = mi.start() + decl.start()
        mut = c[:abs_decl] + c[abs_decl:].replace("int64_t", "int32_t", 1)
        mc_path = os.path.join(tmp, "probe_mut.c")
        open(mc_path, "w").write(mut)
        exe = os.path.join(tmp, "probe.exe")
        mexe = os.path.join(tmp, "probe_mut.exe")
        base = CC.split() + ["-O0", "-w"]
        r1 = run(base + [c_path, "-o", exe] + libs)
        r2 = run(base + [mc_path, "-o", mexe] + libs)
        if r1.returncode != 0:
            errs = [l for l in r1.stderr.splitlines() if "error" in l][:2]
            bad("om169 the probe C does not compile with %s: %s" % (CC, errs))
        elif r2.returncode != 0:
            ok("om169 narrowing int64_t->int32_t on the 2^40 slot breaks the build (mapping is load-bearing)")
        else:
            o1 = run([exe]).stdout
            o2 = run([mexe]).stdout
            if o1 != o2:
                ok("om169 narrowing int64_t->int32_t on the 2^40 slot changes the output (%r vs %r)" % (o1.strip()[:40], o2.strip()[:40]))
            else:
                bad("om169 the mutation did not change the output")

print("om169-type-lattice-check: %d FAILED" % fails)
sys.exit(1 if fails else 0)

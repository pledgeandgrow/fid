#!/usr/bin/env python3
"""pass-pairs.py -- pass-order interactions, matrix-tested (OM130).

scripts/pass-matrix.sh turns one switch off at a time on a native target
and compares with all passes on. This script asks a different question:
does a program still print what its `// Expected output:` block says when
the mid-end runs without a pass, without two passes that feed each other,
or with an opt-in pass on and one of its partners off? A pair can be wrong
when neither pass alone is (one pass relies on a fact only the other used
to establish), and the expected block, not another optimized build, is
the reference.

Usage:
    python scripts/pass-pairs.py [--dry-run] [test.fd ...]

Rounds (ROUNDS="base singles pairs on" by default; base always runs):
    base      every pass as the compiler ships it
    singles   each default-on mid-end pass off   FID_IROPT_OFF=<p>
    pairs     each pair of PAIRS both off        FID_IROPT_OFF=<a>,<b>
    on        each opt-in pass on alone, and on with a partner off
              FID_IROPT_ON=<x> [FID_IROPT_OFF=<y>]
The compiler has no switch for the order of its passes (iropt.fd runs a
fixed pipeline), so order is exercised by removing what runs between two
passes and by adding opt-in passes into the pipeline.

Each configuration builds and runs every program of the corpus; its
stdout (lines trimmed, CR dropped; an expected line ending in `...`
matches any line starting with the rest) and exit status (`// Expected
exit: N`, default 0) must match the program's block. That is the same
comparison as scripts/cross-test.sh's block_of / same_as_block.

Environment:
    FID=<exe>        the compiler (default release/fid.exe); a .py file is
                     run with this Python (a stub for testing the script)
    BACKEND=emit     emit: `fid emit` (pe_ir on Windows, nat_ir elsewhere)
             nat     `fid emit --nat` on Windows, `fid emit` elsewhere
             ccompile `fid ccompile` with FID_C_IROPT=1 (OM21: without it
                     the C path runs no IR optimizer and no switch matters)
             run     the interpreter: it runs no IR optimizer, so only the
                     base configuration runs (RUN_MATRIX=1: all of them)
    EMIT_ARGS="..."  more build arguments (e.g. --target aarch64-linux)
    RUNNER="..."     command put in front of a built program (qemu-aarch64,
                     or python for the stub's programs)
    PAIRS="a,b c,d"  the pairs round (default: DEFAULT_PAIRS below). Each
                     word is a comma list of passes turned off; a name
                     written +name is turned on (FID_IROPT_ON) instead
    ON="..."         the on round, same syntax (default: each opt-in pass
                     alone and with the partners of ON_PARTNERS below);
                     ON_PARTNERS=all: each opt-in pass with every
                     default-on pass off in turn
    SINGLES="a b"    the singles round (default: every default-on pass the
                     compiler's source reads; see pass_lists)
    ROUNDS="..."     which rounds to run (base always runs)
    JOBS=N           parallel builds (default 4; mind the commit limit)
    LIMIT=N          only the first N programs of the corpus
    TIMEOUT=S        seconds per build and per run (default 300)
    KNOWN=<file>     expected failures, one "<config> <program>" per line
                     (`*` for any config; # comments): reported, not blocking
                     (default scripts/pass-pairs.known when it exists)
    OUT=<dir>        default build/pass-pairs/<backend>
    KEEP=1           keep the built programs (default: deleted after the run)

Output: $OUT/results.tsv (config, program, verdict, exit, detail; one row
per run), $OUT/matrix.tsv (a row per program, a column per config, the
verdict in each cell), $OUT/summary.txt, and $OUT/out/<config>/<prog>.out
for every run that did not pass.

Verdicts: ok; out (stdout differs), rc (exit status differs), build (the
compiler failed), timeout; base (the program fails the same way with every
pass on: reported once, under base); known (listed in KNOWN).

Exit status: 0 when every run is ok, base-equal or known; 1 otherwise
(any other difference blocks); 2 for a usage error.
"""

import concurrent.futures
import glob
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# The bootstrap programs of the default corpus, besides tests/midend/*.fd:
# each has an `// Expected output:` block, no FFI, tasks or input, and
# together they cover counted and nested loops, both inliners, closures,
# floats (NaN, f32 narrowing, saturation), strings, struct/enum payloads,
# tail calls and the alias-sensitive passes. A missing file is skipped
# with a note.
BOOTSTRAP = [
    # loops
    "test_counted_loop_step", "test_counted_loop_down", "test_midend_iv_bounded",
    "test_midend_licm_header", "test_midend_loop_tree", "test_midend_range_loop",
    "test_unroll_dead_store", "test_bg297_loop_jumps_ok", "test_midend_licm_guard",
    # inlining
    "test_midend_inline2", "test_midend_inline_closure", "test_midend_inline2_void",
    "test_inline_unsigned_param", "test_f32_inline_narrow", "test_cn23_sqrt_inline",
    # closures
    "test_cfp_closure_mix", "test_closure_capture_owner",
    "test_bg149_closure_capture_assign", "test_fix_fnval_capture_f64",
    # floats
    "test_float_nan_branch", "test_float_rem_exact", "test_float_to_int_saturate",
    "test_machine_float_mod",
    # strings
    "test_str_add_assign_places", "test_runtime_strcmp", "test_verify_bm_strings",
    "test_coalesce_str",
    # memory, constants, matches, tail calls
    "test_midend_dse_overwrite", "test_verify_opt_dse_sccp_iv", "test_sccp_unsigned",
    "test_midend_vec_alias", "test_midend_match_facts", "test_sra_struct_payload",
    "test_cn22_tailacc", "test_fc112_gconst_extremes",
]

# Pairs of default-on passes that feed each other, both turned off. Why
# each pair can go wrong when neither pass alone does:
DEFAULT_PAIRS = [
    "inline,sccp",        # inlining exposes constant arguments sccp folds
    "inline,inline2",     # the two inliners: each covers what the other skips
    "inline2,inlineclo",  # inlineclo is inline2's once-called closure rule alone
    "closuredevirt,inline",  # direct closure calls exist only for the inliner
    "hofspec,inline",     # per-closure clones vs inlining the closure body
    "fold,sccp",          # both fold constants; sccp also prunes branches
    "sccp,branchfacts",   # branch facts feed sccp's lattice in dominated blocks
    "gconst,sccp",        # folded globals are constants sccp propagates
    "gvn,licm",           # gvn merges what licm hoists; licm leaves copies gvn merges
    "gvn,forward",        # both remove repeated loads, with different alias rules
    "licm,loadhoist",     # two hoisters, one for values and one for loads
    "licm,licmguard",     # licmguard moves panicking calls licm leaves in place
    "licmcall,quietcall", # calls out of loops vs unused quiet calls removed
    "dse,promote",        # dse on slots vs slots promoted to values
    "dse,ssa",            # dse vs the SSA round trip's dead stores
    "dse,forward",        # forwarding makes stores dead; dse removes them
    "dse,dalloca",        # dalloca deletes slots dse emptied
    "promote,ssa",        # promote runs where ssa does not (iro_promote_here)
    "dce,quietcall",      # both delete unused calls and values
    "iv,unroll",          # unrolling relies on the iv form of a counted loop
    "iv,version",         # versioning's guard is the counted-loop proof
    "unroll,version",     # both copy loop bodies
    "loops,licm",         # licm needs the canonical preheader loops makes
    "loops,unroll",       # unroll matches canonical one-block loops
    "tailcall,tailacc",   # tailacc is a tailcall variant (off with it)
    "tailcall,inline",    # an inlined self call is no longer a tail call
    "matchfacts,tagcse",  # both know an enum's tag after a match
    "sra,forward",        # scalar replacement leaves loads forwarding removes
    "sra,inline2",        # inlined struct returns are what sra splits
    "spec,inline",        # per-constant clones vs inlining the call
    "devirt,dynspec",     # two ways to make a dyn call direct
    "fielddevirt,devirt",
    "vecalias,version",   # the versioned copy's checks rely on Vec alias rules
    "vecdata,licm",       # vecdata hoists the data pointer licm would hoist
    "lendref,forward",    # facts kept across a lending call, used by forward
]

# Opt-in passes and the default-on passes they interact with: each is
# tried alone (+x) and with each partner off (+x,y). An opt-in pass with no
# entry is tried alone only (ON_PARTNERS=all: with every default-on pass).
ON_PARTNERS = {
    "ipcp": ["inline", "sccp", "spec"],        # constants across calls
    "simplify": ["fold", "gvn", "sccp"],       # reassociation vs folding
    "branchfold": ["sccp", "branchfacts"],     # known conditions folded
    "rotate": ["licm", "loops", "version"],    # rotation runs last on each fn
    "ivsr": ["iv", "unroll"],                  # strength reduction of ivs
    "switch": ["sccp", "matchfacts"],          # x == k chains become trees
    "soleown": ["dse", "inline"],              # vec_own removed before inlining
    "vecsroa": ["sra", "inline2", "dse"],      # small Vecs become slots
    "promote": ["ssa", "dse"],                 # the old promotion everywhere
}

# ---------------------------------------------------------------------------
# Pass lists from the compiler's source (as scripts/switch-check.sh reads it)


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def pass_lists():
    """(default-on names FID_IROPT_OFF turns off, opt-in names FID_IROPT_ON
    turns on). A name both iro_pass_on and ime_on read is default-on only
    when IME_DEFAULT_ON lists it or the kill-switches page documents it as
    `FID_IROPT_OFF=<name>` (promote: off for every function, on with
    FID_IROPT_ON where ssa runs)."""
    src = "".join(read(f) for f in sorted(glob.glob(os.path.join(ROOT, "compiler", "*.fd"))))
    off = set(re.findall(r'iro_pass_on\("([a-z0-9_]+)"\)', src))
    ime = set(re.findall(r'ime_on\("([a-z0-9_]+)"\)', src))
    m = re.search(r'const IME_DEFAULT_ON: str = "([^"]*)"', src)
    dflt = set(n for n in (m.group(1).split(",") if m else []) if n)
    doc_path = os.path.join(ROOT, "docs", "verification", "kill-switches.md")
    doc = read(doc_path) if os.path.exists(doc_path) else ""
    documented_off = set(re.findall(r"`FID_IROPT_OFF=([a-z0-9_]+)`", doc))
    documented_on = set(re.findall(r"`FID_IROPT_ON=([a-z0-9_]+)`", doc))
    on_default = (off - ime) | (ime & dflt) | ((off & ime) & documented_off)
    # promote is both: off by FID_IROPT_OFF, and FID_IROPT_ON=promote runs
    # it also where ssa runs
    opt_in = (ime - on_default) | (((off & ime) & documented_on) - dflt)
    return sorted(on_default), sorted(opt_in)


# ---------------------------------------------------------------------------
# Configurations


class Config:
    def __init__(self, rnd, off, on):
        self.round = rnd
        self.off = list(off)
        self.on = list(on)

    @property
    def tag(self):
        if not self.off and not self.on:
            return "base"
        parts = []
        if self.on:
            parts.append("on:" + "+".join(self.on))
        if self.off:
            parts.append("off:" + "+".join(self.off))
        return "/".join(parts)

    @property
    def dirname(self):
        return re.sub(r"[^A-Za-z0-9_.+-]", "_", self.tag.replace("/", "__").replace(":", "-"))

    def env(self, base_env):
        e = dict(base_env)
        e.pop("FID_IROPT_OFF", None)
        e.pop("FID_IROPT_ON", None)
        if self.off:
            e["FID_IROPT_OFF"] = ",".join(self.off)
        if self.on:
            e["FID_IROPT_ON"] = ",".join(self.on)
        return e


def parse_word(rnd, word):
    off, on = [], []
    for n in word.split(","):
        n = n.strip()
        if not n:
            continue
        (on if n.startswith("+") else off).append(n.lstrip("+"))
    return Config(rnd, off, on)


def build_configs(env, defaults, opt_in, errors):
    rounds = env.get("ROUNDS", "base singles pairs on").split()
    configs = [Config("base", [], [])]
    known = set(defaults) | set(opt_in)

    def check(cfg, word):
        for n in cfg.off + cfg.on:
            if n not in known:
                errors.append("%s: `%s` names %s, which the compiler does not read "
                              "(a typo tests nothing)" % (cfg.round, word, n))
        for n in cfg.off:
            if n in opt_in and n not in defaults and n not in cfg.on:
                errors.append("%s: `%s` turns off %s, which is opt-in (off already)"
                              % (cfg.round, word, n))

    if "singles" in rounds:
        singles = env["SINGLES"].split() if "SINGLES" in env else defaults
        for p in singles:
            c = Config("singles", [p], [])
            check(c, p)
            configs.append(c)
    if "pairs" in rounds:
        words = env["PAIRS"].split() if "PAIRS" in env else DEFAULT_PAIRS
        for w in words:
            c = parse_word("pairs", w)
            check(c, w)
            configs.append(c)
    if "on" in rounds:
        if "ON" in env:
            words = env["ON"].split()
        else:
            words = []
            every = env.get("ON_PARTNERS") == "all"
            for x in opt_in:
                words.append("+" + x)
                for y in (defaults if every else ON_PARTNERS.get(x, [])):
                    if y != x:
                        words.append("+%s,%s" % (x, y))
        for w in words:
            c = parse_word("on", w)
            check(c, w)
            configs.append(c)
    # one run per distinct configuration (a pair listed twice, or a single
    # also given as a pair word)
    seen, out = set(), []
    for c in configs:
        key = (tuple(sorted(c.off)), tuple(sorted(c.on)))
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


# ---------------------------------------------------------------------------
# The corpus and its expected blocks


def corpus(args, env, notes):
    if args:
        files = list(args)
    else:
        files = sorted(glob.glob(os.path.join(ROOT, "tests", "midend", "*.fd")))
        for name in BOOTSTRAP:
            p = os.path.join(ROOT, "tests", "bootstrap", name + ".fd")
            if os.path.exists(p):
                files.append(p)
            else:
                notes.append("corpus: %s.fd not found, skipped" % name)
    progs = []
    for f in files:
        exp = expected_of(f)
        if exp is None:
            notes.append("corpus: %s has no // Expected output: block, skipped" % f)
            continue
        progs.append((os.path.splitext(os.path.basename(f))[0], f, exp[0], exp[1]))
    limit = int(env.get("LIMIT", "0") or 0)
    if limit > 0:
        progs = progs[:limit]
    return progs


def expected_of(path):
    """(lines, exit status) of the program's block, as cross-test.sh's
    block_of and block_exit_of read it; None when it has no block."""
    lines, on, found, rc = [], False, False, 0
    for raw in read(path).splitlines():
        line = raw.rstrip("\r")
        m = re.match(r"^// Expected exit: *([0-9]+)", line)
        if m:
            rc = int(m.group(1))
            if on:
                continue
        if line.startswith("// Expected output:"):
            on, found = True, True
            continue
        if on:
            if line.startswith("//"):
                lines.append(re.sub(r"^//( )?", "", line).strip())
            else:
                on = False
    if not found:
        return None
    return lines, rc


def same_as_block(actual, want):
    # awk's records: a final newline ends the last line, it opens none
    text = actual.replace("\r", "")
    got = [l.strip() for l in text.split("\n")] if text else []
    if text.endswith("\n"):
        got.pop()
    if len(got) != len(want):
        return False
    for a, e in zip(got, want):
        if e.endswith("..."):
            if not a.startswith(e[:-3]):
                return False
        elif a != e:
            return False
    return True


# ---------------------------------------------------------------------------
# Running


def command_prefix(value):
    """A command from an environment value: a .py file runs with this
    Python; otherwise split like a shell would (a path with spaces in
    quotes)."""
    # absolute: builds run in other folders, where a relative path is not found
    if value.lower().endswith(".py") and os.path.exists(value):
        return [sys.executable, os.path.abspath(value)]
    if os.path.exists(value):
        return [os.path.abspath(value)]
    return shlex.split(value)


def build_cmd(fid, backend, src, exe, extra):
    if backend == "ccompile":
        return fid + ["ccompile", src, "-o", exe] + extra
    if backend == "nat" and os.name == "nt":
        return fid + ["emit", src, "--nat", "-o", exe] + extra
    return fid + ["emit", src, "-o", exe] + extra


def run_one(cfg, prog, opts):
    name, src, want, want_rc = prog
    env = cfg.env(opts["env"])
    if opts["backend"] == "ccompile":
        env["FID_C_IROPT"] = "1"
    timeout = opts["timeout"]
    t0 = time.time()
    if opts["backend"] == "run":
        cmd = opts["fid"] + ["run", src]
    else:
        bdir = os.path.join(opts["out"], "bin", cfg.dirname)
        os.makedirs(bdir, exist_ok=True)
        exe = os.path.join(bdir, name + (".exe" if os.name == "nt" else ""))
        if os.path.exists(exe):
            os.remove(exe)
        bcmd = build_cmd(opts["fid"], opts["backend"], src, exe, opts["extra"])
        try:
            b = subprocess.run(bcmd, env=env, cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return ("timeout", "", "build over %ds" % timeout, "")
        btext = b.stdout.decode("utf-8", "replace")
        if b.returncode != 0 or not os.path.exists(exe):
            first = btext.strip().splitlines()[:1]
            return ("build", str(b.returncode), first[0] if first else "no output file", btext)
        cmd = opts["runner"] + [exe]
    try:
        r = subprocess.run(cmd, env=env, cwd=ROOT, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ("timeout", "", "run over %ds" % timeout, "")
    finally:
        if opts["backend"] != "run" and not opts["keep"]:
            try:
                os.remove(exe)
            except OSError:
                pass
    out = r.stdout.decode("utf-8", "replace")
    secs = "%.1fs" % (time.time() - t0)
    if not same_as_block(out, want):
        return ("out", str(r.returncode), "stdout differs (%s)" % secs,
                out + "\n--- stderr ---\n" + r.stderr.decode("utf-8", "replace"))
    if r.returncode != want_rc:
        return ("rc", str(r.returncode), "exit %d, want %d (%s)" % (r.returncode, want_rc, secs),
                out + "\n--- stderr ---\n" + r.stderr.decode("utf-8", "replace"))
    return ("ok", str(r.returncode), secs, "")


def same_failure(base, r):
    """Does run r fail as the base run of its program did (same verdict and
    exit status, same output; a build failure or timeout by its verdict)?"""
    bv, brc, _, btext = base
    v, rc, _, text = r
    return bv != "ok" and bv == v and brc == rc and (v in ("build", "timeout") or btext == text)


def load_known(path):
    known = set()
    if not path or not os.path.exists(path):
        return known
    for line in read(path).splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            parts = line.split()
            if len(parts) >= 2:
                known.add((parts[0], parts[1]))
    return known


def main(argv):
    env = dict(os.environ)
    dry = "--dry-run" in argv
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    args = [a for a in argv if a not in ("--dry-run",)]
    if any(a.startswith("-") for a in args):
        print("pass-pairs: unknown option %s (--dry-run, --help)" % args[0], file=sys.stderr)
        return 2
    backend = env.get("BACKEND", "emit")
    if backend not in ("emit", "nat", "ccompile", "run"):
        print("pass-pairs: BACKEND must be emit, nat, ccompile or run", file=sys.stderr)
        return 2

    defaults, opt_in = pass_lists()
    errors, notes = [], []
    configs = build_configs(env, defaults, opt_in, errors)
    if backend == "run" and env.get("RUN_MATRIX") != "1":
        notes.append("BACKEND=run: the interpreter runs no IR optimizer, so only base runs "
                     "(RUN_MATRIX=1 runs every configuration)")
        configs = configs[:1]
    progs = corpus(args, env, notes)
    for n in notes:
        print("note: " + n)
    if errors:
        for e in errors:
            print("pass-pairs: " + e, file=sys.stderr)
        return 2
    if not progs:
        print("pass-pairs: no programs in the corpus", file=sys.stderr)
        return 2

    fid = command_prefix(env.get("FID", os.path.join(ROOT, "release", "fid.exe")))
    runner = shlex.split(env["RUNNER"]) if env.get("RUNNER") else []
    extra = shlex.split(env.get("EMIT_ARGS", ""))
    out = os.path.abspath(env.get("OUT", os.path.join(ROOT, "build", "pass-pairs", backend)))
    counts = {}
    for c in configs:
        counts[c.round] = counts.get(c.round, 0) + 1
    head = ("pass pairs on %s: %d configurations (%s) x %d programs = %d runs"
            % (backend, len(configs), ", ".join("%s %d" % kv for kv in counts.items()),
               len(progs), len(configs) * len(progs)))

    if dry:
        print(head)
        print("default-on passes (%d): %s" % (len(defaults), " ".join(defaults)))
        print("opt-in passes (%d): %s" % (len(opt_in), " ".join(opt_in)))
        print("programs:")
        for p in progs:
            print("  %s  (%d expected lines, exit %d)" % (os.path.relpath(p[1], ROOT), len(p[2]), p[3]))
        print("configurations:")
        src = progs[0][1]
        exe = os.path.join(out, "bin", "<config>", progs[0][0])
        for c in configs:
            e = []
            if backend == "ccompile":
                e.append("FID_C_IROPT=1")
            if c.on:
                e.append("FID_IROPT_ON=" + ",".join(c.on))
            if c.off:
                e.append("FID_IROPT_OFF=" + ",".join(c.off))
            cmd = (fid + ["run", src]) if backend == "run" else build_cmd(fid, backend, src, exe, extra)
            print("  %-7s %-34s %s %s" % (c.round, c.tag, " ".join(e), " ".join(cmd)))
        return 0

    if os.path.isdir(out):
        # only what this script wrote there before
        for sub in ("out", "bin"):
            shutil.rmtree(os.path.join(out, sub), ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    opts = {"env": env, "backend": backend, "fid": fid, "runner": runner, "extra": extra,
            "out": out, "timeout": int(env.get("TIMEOUT", "300")),
            "keep": env.get("KEEP") == "1"}
    known_path = env.get("KNOWN", os.path.join(ROOT, "scripts", "pass-pairs.known"))
    known = load_known(known_path)
    jobs = max(1, int(env.get("JOBS", "4")))
    print(head)

    results = {}
    lock = threading.Lock()
    done = [0]
    total = len(configs) * len(progs)

    def task(c, p):
        r = run_one(c, p, opts)
        with lock:
            results[(c.tag, p[0])] = r
            done[0] += 1
            b = results.get(("base", p[0]))
            if r[0] != "ok" and not (c.tag != "base" and b and same_failure(b, r)):
                print("  [%d/%d] %-6s %-34s %s  %s" % (done[0], total, r[0], c.tag, p[0], r[2]),
                      flush=True)
        return r

    # base first: a program failing with every pass on is reported once,
    # and the other configurations compare against that failure
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        list(ex.map(lambda p: task(configs[0], p), progs))
        futs = [ex.submit(task, c, p) for c in configs[1:] for p in progs]
        for f in futs:
            f.result()

    # classify: base failures, the same failure again, known ones
    final = {}
    for c in configs:
        for p in progs:
            v, rc, detail, text = results[(c.tag, p[0])]
            if v != "ok":
                if (c.tag, p[0]) in known or ("*", p[0]) in known:
                    v = "known"
                elif c.tag != "base" and same_failure(results[("base", p[0])],
                                                      results[(c.tag, p[0])]):
                    v = "base"
                d = os.path.join(out, "out", c.dirname)
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, p[0] + ".out"), "w", encoding="utf-8") as f:
                    f.write(text)
            final[(c.tag, p[0])] = (v, rc, detail)

    with open(os.path.join(out, "results.tsv"), "w", encoding="utf-8") as f:
        f.write("config\tround\tprogram\tverdict\texit\tdetail\n")
        for c in configs:
            for p in progs:
                v, rc, detail = final[(c.tag, p[0])]
                f.write("%s\t%s\t%s\t%s\t%s\t%s\n" % (c.tag, c.round, p[0], v, rc, detail))
    with open(os.path.join(out, "matrix.tsv"), "w", encoding="utf-8") as f:
        f.write("program\t" + "\t".join(c.tag for c in configs) + "\n")
        for p in progs:
            f.write(p[0] + "\t" + "\t".join(final[(c.tag, p[0])][0] for c in configs) + "\n")

    blocking = [(c, p) for c in configs for p in progs
                if final[(c.tag, p[0])][0] not in ("ok", "base", "known")]
    lines = [head, "compiler: %s   backend args: %s" % (" ".join(fid), " ".join(extra) or "-")]
    bad_singles = set(c.tag for c, _ in blocking if c.round == "singles")
    for c in configs:
        vs = [final[(c.tag, p[0])][0] for p in progs]
        nok = vs.count("ok")
        fails = [p[0] for p in progs if final[(c.tag, p[0])][0] not in ("ok", "base", "known")]
        line = "%-7s %-34s %3d ok" % (c.round, c.tag, nok)
        for k in ("base", "known"):
            if vs.count(k):
                line += ", %d %s" % (vs.count(k), k)
        if fails:
            line += ", %d FAIL: %s" % (len(fails), " ".join(fails[:8]) + (" ..." if len(fails) > 8 else ""))
            # a pair whose passes are each fine alone is an interaction
            if c.round == "pairs" and len(c.off) >= 2 and not c.on and \
                    not any("off:" + n in bad_singles for n in c.off):
                line += "   <- pair only (neither pass alone fails)"
        lines.append(line)
    lines.append("pass pairs on %s: %d of %d runs differ from the expected output (blocking)"
                 % (backend, len(blocking), total))
    with open(os.path.join(out, "summary.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[2:]))
    print("results: %s, %s, %s" % (os.path.join(out, "results.tsv"),
                                    os.path.join(out, "matrix.tsv"),
                                    os.path.join(out, "summary.txt")))
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

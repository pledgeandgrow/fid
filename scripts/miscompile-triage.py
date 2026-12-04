#!/usr/bin/env python3
"""miscompile-triage.py -- which layer or pass of the compiler makes a
program print the wrong thing (optimisation roadmap OM94).

Given one program, a fid binary and a backend, the program is built and run
once as it is (the base) and then once per configuration of a matrix that
turns one layer or one pass off at a time, through the run-time switches of
docs/verification/kill-switches.md. Each run is compared with the expected
output; the first configuration (in matrix order, coarse layers before single
passes) whose output is right names the layer, and the first single pass
that does so names the pass. A reproduction bundle is written: the program,
the expected output, every command with its environment and outputs, fid's
version and hash, a repro script and a row for
docs/verification/miscompile-log.md.

    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --backend emit
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --backend nat
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe \\
        --backend emit --target aarch64-linux --runner "wsl.exe -e qemu-aarch64 {exe}"
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --backend ccompile
    python scripts/miscompile-triage.py prog.fd --fid release/fid.exe --dry-run

Backends: run (the interpreter), ccompile (the C path), emit (pe_ir on
Windows with no --target; nat_ir for a Linux/macOS/FreeBSD --target or on a
non-Windows host), nat (`emit --nat`, the machine layer on Windows).

Expected output, in this order: --expected FILE (exact text; --expect-exit N,
default 0), the program's `// Expected output:` block (`// Expected exit: N`;
a line ending in `...` matches any line starting with the rest, lines compared
without leading and trailing blanks, as scripts/cross-test.sh does), else
what `fid run` prints with the same fid (not usable with --backend run).

Modes: by default the matrix is layered -- every layer is first turned off as
a whole, and only a layer whose whole-off run fixes the output is expanded
into its single passes. --full runs every single pass whatever the layer rows
say. --only REGEX keeps the configurations whose tag matches.

The pass lists come from the compiler's source (--src, default this
repository), read the way scripts/switch-check.sh reads them, so a new pass is
in the matrix at once. They should be the source the fid binary was built
from; a pass the binary does not know is a configuration that changes nothing.

Testing hook: a --fid ending in .py is run with this Python (a stub compiler);
--runner "{py} {exe}" then runs what it built. --dry-run builds nothing and
prints the matrix and the commands.

Exit status: 0 when a layer or pass was found, 1 when the base run is right
(nothing to triage) or nothing in the matrix fixes it, 2 on a usage error.
"""

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Variables holding a comma list: a configuration's value is added to the
# base environment's, not put in its place.
LIST_VARS = {"FID_IROPT_OFF", "FID_NAT_OFF", "FID_PE_OFF", "FID_C_OFF",
             "FID_EGRAPH_OFF", "FID_RULES_OFF"}

# FID_NAT_OFF names of the rewrite rules and the e-graph (layer "rules")
RULE_NAMES = ("rules", "egraph", "purecse", "readcse", "egplace")

# Statuses of one configuration
OK, WRONG, BUILD, CRASH_TIMEOUT, SKIP = "ok", "wrong", "build-fail", "timeout", "dry-run"


# --- The pass lists, from the compiler's source ---------------------------

def source_names(src, reader):
    """Sorted names read by reader("name") in compiler/*.fd (switch-check.sh names)."""
    pat = re.compile(re.escape(reader) + r'\("([a-z0-9_]*)"\)')
    out = set()
    cdir = os.path.join(src, "compiler")
    if not os.path.isdir(cdir):
        return []
    for f in sorted(os.listdir(cdir)):
        if f.endswith(".fd"):
            with open(os.path.join(cdir, f), encoding="utf-8", errors="replace") as fh:
                out.update(pat.findall(fh.read()))
    return sorted(out)


def ime_default_on(src):
    """The opt-in passes on by default (iropt_me.fd IME_DEFAULT_ON)."""
    p = os.path.join(src, "compiler", "iropt_me.fd")
    try:
        text = open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    m = re.search(r'const IME_DEFAULT_ON: str = "([a-z0-9_,]*)"', text)
    return [x for x in m.group(1).split(",") if x] if m else []


def egraph_families(src):
    p = os.path.join(src, "compiler", "egraph.fd")
    try:
        text = open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    fams = re.findall(r'eg_rule_named\(off, "([a-z0-9_]*)"\)', text)
    return sorted({f for f in fams if f != "all"})


def pass_lists(src):
    """{group: [names]} for the switches the triage turns off one at a time."""
    iro = source_names(src, "iro_pass_on")
    ime = source_names(src, "ime_on")
    # default-on mid-end passes: iro_pass_on minus the opt-in ones, plus the
    # opt-in ones IME_DEFAULT_ON turns on (FID_IROPT_OFF=<name> turns each off)
    iropt = sorted((set(iro) - set(ime)) | (set(ime) & set(ime_default_on(src))))
    nat = sorted(set(source_names(src, "ng_on")) | set(source_names(src, "ru_on"))
                 | set(source_names(src, "eg_on")))
    pe = source_names(src, "peir_on")
    return {"iropt": iropt, "nat": nat, "pe": pe, "egraph": egraph_families(src)}


# --- The matrix -------------------------------------------------------------

class Config:
    """One build: a tag, its layer, kind (base, layer, pass, info), the
    variables it sets and the arguments it adds to the build command."""

    def __init__(self, tag, layer, kind, env=None, args=None, note=""):
        self.tag, self.layer, self.kind = tag, layer, kind
        self.env = env or {}
        self.args = args or []
        self.note = note

    def describe(self):
        parts = ["%s=%s" % kv for kv in sorted(self.env.items())] + self.args
        return " ".join(parts) if parts else "(as given)"


def backend_kind(backend, target):
    """run | c | pe | nat: which code generator the build goes through."""
    if backend == "run":
        return "run"
    if backend == "ccompile":
        return "c"
    if backend == "nat":
        return "nat"
    # emit: pe_ir is the default only on Windows with no target (or a Windows one)
    if target and not target.startswith("x86_64-windows"):
        return "nat"
    if target and target.startswith("x86_64-windows") and target != "x86_64-windows-pe":
        return "nat"
    return "pe" if os.name == "nt" else "nat"


def layer_rows(name, var, names, kind_note):
    """A layer's whole-off row and one row per name."""
    rows = [Config("%s-all" % name, name, "layer", {var: ",".join(names)},
                   note="every %s off" % kind_note)] if names else []
    for n in names:
        rows.append(Config("%s-%s" % (name, n), name, "pass", {var: n}))
    return rows


def build_matrix(bk, lists, base_env, base_args):
    """The configurations, coarse to fine, for the code generator bk."""
    m = []
    # 1. Front end and ownership: every backend reads these
    front = [
        Config("front-monofull", "front", "pass", {"FID_MONO_FULL": "1"}, note="mono rebuilds every body"),
        Config("front-monoshare", "front", "pass", {"FID_MONO_SHARE_OFF": "1"}, note="generic instances not shared"),
        Config("front-ctfull", "front", "pass", {"FID_CT_FULL": "1"}, note="comptime visits every function"),
        Config("front-ownmove", "front", "pass", {"FID_OWN_MOVE_OFF": "1"}, note="EV8 owned variants off"),
        Config("front-rcslots", "front", "pass", {"FID_RC_SLOTS_OFF": "1"}, note="LF15 parameter-slot copies counted"),
        Config("front-initprune", "front", "pass", {"FID_INIT_PRUNE": "0"}, note="OM108: every global initializer runs"),
        Config("front-switch", "front", "pass", {"FID_SWITCH": "off"}, note="no Switch instructions formed"),
    ]
    whole = {}
    for c in front:
        whole.update(c.env)
    m.append(Config("front-all", "front", "layer", dict(whole), note="every front-end shortcut off"))
    m += front
    if bk == "run":
        return m

    # 2. Reachability and pruning
    reach = [Config("reach-lowerall", "reach", "pass", {"FID_LOWER_ALL": "1"},
                    note="lower everything, not what reach.fd finds")]
    if bk in ("pe", "nat"):
        reach.append(Config("reach-peprune", "reach", "pass", {"FID_PE_PRUNE": "0"},
                            note="PE88: every function kept before the backend"))
        reach.append(Config("reach-midreach", "reach", "pass", {"FID_IROPT_OFF": "midreach,deadf"},
                            note="mid-end on every function, dead functions kept"))
    else:
        reach += [
            Config("reach-cprune", "reach", "pass", {"FID_C_PRUNE": "0"}, note="OM31-40: every function in the C"),
            Config("reach-cinitroots", "reach", "pass", {"FID_C_INIT_ROOTS": "all"}, note="OM109"),
            Config("reach-crtroots", "reach", "pass", {"FID_C_RT_ROOTS": "all"}, note="OM15"),
            Config("reach-cstrroots", "reach", "pass", {"FID_C_STR_ROOTS": "all"}, note="OM16"),
            Config("reach-cwoglobals", "reach", "pass", {"FID_C_WO_GLOBALS": "0"}, note="OM106"),
            Config("reach-cdynall", "reach", "pass", {"FID_C_DYN_ALL": "1"}, note="OM17"),
            Config("reach-fidoptoff", "reach", "pass", args=["--fid-opt", "off"], note="OM82"),
        ]
    whole, wargs = {}, []
    for c in reach:
        for k, v in c.env.items():
            whole[k] = merge_list(k, whole.get(k, ""), v)
        wargs += c.args
    m.append(Config("reach-all", "reach", "layer", whole, wargs, note="every reachability prune off"))
    m += reach

    # 3. The mid-end (the C path runs it only under FID_C_IROPT=1 / --iropt)
    c_iropt = base_env.get("FID_C_IROPT") == "1" or "--iropt" in base_args
    if bk in ("pe", "nat") or c_iropt:
        m += layer_rows("iropt", "FID_IROPT_OFF", lists["iropt"], "default-on mid-end pass")

    # 4. Rules and the e-graph: the machine layer, and pe_ir under FID_PE_RULES=1
    if bk == "nat" or (bk == "pe" and base_env.get("FID_PE_RULES") == "1"):
        rules = [Config("rules-rules", "rules", "pass", {"FID_NAT_OFF": "rules"}),
                 Config("rules-egraph", "rules", "pass", {"FID_NAT_OFF": "egraph"}),
                 Config("rules-rulesall", "rules", "pass", {"FID_RULES_OFF": "all"}),
                 Config("rules-purecse", "rules", "pass", {"FID_NAT_OFF": "purecse"}),
                 Config("rules-readcse", "rules", "pass", {"FID_NAT_OFF": "readcse"}),
                 Config("rules-egplace", "rules", "pass", {"FID_NAT_OFF": "egplace"})]
        for f in lists["egraph"]:
            rules.append(Config("rules-eg-%s" % f, "rules", "pass", {"FID_EGRAPH_OFF": f}))
        m.append(Config("rules-all", "rules", "layer", {"FID_NAT_OFF": ",".join(RULE_NAMES)},
                        note="rewrite rules and e-graph off"))
        m += rules

    # 5. The code generator
    if bk == "nat":
        # the rule passes are rows of layer 4, not again here
        nat = [n for n in lists["nat"] if n not in RULE_NAMES]
        m += layer_rows("nat", "FID_NAT_OFF", nat, "machine-layer pass")
    elif bk == "pe":
        m += layer_rows("pe", "FID_PE_OFF", lists["pe"], "pe_ir pass")
    else:
        cgen = [Config("cgen-decls", "cgen", "pass", {"FID_C_OFF": "decls"}, note="OM42"),
                Config("cgen-boolcanon", "cgen", "pass", {"FID_C_OFF": "boolcanon"}, note="OM171"),
                Config("cgen-profsampler", "cgen", "pass", {"FID_C_OFF": "profsampler"}, note="OM78")]
        m.append(Config("cgen-all", "cgen", "layer", {"FID_C_OFF": "all"}, note="every C-generator shortcut off"))
        m += cgen

    # 6. Toolchain and linker
    if bk == "c":
        tool = [Config("tool-cc-O0", "tool", "pass", args=["--cc-opt", "0"], note="C compiler at -O0"),
                Config("tool-cc-O1", "tool", "pass", args=["--cc-opt", "1"], note="C compiler at -O1"),
                Config("tool-gc", "tool", "pass", {"FID_C_GC": "0"}, note="OM52: no section GC at link")]
        m.append(Config("tool-all", "tool", "layer", {"FID_C_GC": "0"}, ["--cc-opt", "0"],
                        note="-O0 and no linker GC"))
        m += tool

    # 7. Everything above off at once: if even this is wrong, the bug is not
    # in an optimisation (lowering, runtime, library)
    every = {}
    eargs = []
    for c in m:
        if c.kind != "layer":
            continue
        for k, v in c.env.items():
            every[k] = merge_list(k, every.get(k, ""), v)
        # flag/value pairs, each flag once
        for i in range(0, len(c.args) - 1, 2):
            if c.args[i] not in eargs:
                eargs += c.args[i:i + 2]
    m.append(Config("everything-off", "all", "layer", every, eargs,
                    note="every layer above off together"))
    return m


def info_rows(bk):
    """Checks that do not turn anything off but may name the pass."""
    if bk in ("pe", "nat"):
        return [Config("check-verify-each", "check", "info", {"FID_VERIFY": "each"},
                       note="IR verifier after every iropt pass (FC24)"),
                Config("check-validate", "check", "info", {"FID_VALIDATE": "1"},
                       note="translation validation; 'tv:' lines name the pass")]
    return []


def merge_list(var, a, b):
    if var not in LIST_VARS:
        return b
    items = [x for x in (a + "," + b).split(",") if x]
    seen = []
    for x in items:
        if x not in seen:
            seen.append(x)
    return ",".join(seen)


# --- Expected output -------------------------------------------------------

def block_of(path):
    """(lines, exit) of a program's `// Expected output:` block, or None."""
    lines, on, ex = [], False, 0
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    found = False
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        m = re.match(r"^// Expected exit: *([0-9]+)", line)
        if m:
            ex = int(m.group(1))
        if line.startswith("// Expected output:"):
            on, found = True, True
            continue
        if on:
            if line.startswith("// Expected exit:"):
                continue
            if line.startswith("//"):
                lines.append(re.sub(r"^// ?", "", line).strip())
                continue
            on = False
    return (lines, ex) if found else None


def same_as_block(actual, expected):
    a = [l.strip() for l in actual.replace("\r", "").split("\n")]
    if a and a[-1] == "":
        a = a[:-1]
    if len(a) != len(expected):
        return False
    for got, want in zip(a, expected):
        if want.endswith("..."):
            if not got.startswith(want[:-3]):
                return False
        elif got != want:
            return False
    return True


def normalize(text):
    lines = [l.rstrip() for l in text.replace("\r", "").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return lines


class Expect:
    def __init__(self, kind, text=None, lines=None, rc=0, source=""):
        self.kind, self.text, self.lines, self.rc, self.source = kind, text, lines, rc, source

    def matches(self, out, rc):
        if rc != self.rc:
            return False
        if self.kind == "block":
            return same_as_block(out, self.lines)
        return normalize(out) == normalize(self.text)

    def as_text(self):
        if self.kind == "block":
            return "\n".join(self.lines) + "\n"
        return self.text


# --- Building and running --------------------------------------------------

def fid_cmd(fid):
    return [sys.executable, fid] if fid.endswith(".py") else [fid]


def exe_ext(bk, target):
    if bk == "run":
        return ""
    if target and target.startswith("wasm"):
        return ".wasm"
    if target and "windows" not in target:
        return ""
    return ".exe" if (os.name == "nt" or (target and "windows" in target)) else ""


def wsl_path(p):
    p = os.path.abspath(p).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):/(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2)) if m else p


def default_runner(target):
    """The command that runs a built executable, as a template with {exe}."""
    if not target or target.startswith("x86_64-windows"):
        return "{exe}"
    if target.startswith("wasm"):
        return "node scripts/wasm-run.mjs {exe}"
    if "linux" in target:
        host = platform.machine().lower()
        q = ""
        if target.startswith(("aarch64", "arm64")) and host not in ("aarch64", "arm64"):
            q = "qemu-aarch64 "
        elif target.startswith("riscv64") and host != "riscv64":
            q = "qemu-riscv64 "
        if os.name == "nt":
            return "wsl.exe -e " + q + "{wslexe}"
        return q + "{exe}"
    return "{exe}"


def runner_argv(template, exe):
    t = template.replace("{py}", shlex.quote(sys.executable).replace("\\", "/"))
    parts = shlex.split(t, posix=True)
    return [p.replace("{wslexe}", wsl_path(exe)).replace("{exe}", exe) for p in parts]


def build_argv(a, cfg, out):
    """The fid command line of one configuration."""
    argv = fid_cmd(a.fid)
    prog = os.path.abspath(a.program)
    if a.backend == "run":
        return argv + ["run", prog] + a.extra + cfg.args
    if a.backend == "ccompile":
        argv += ["ccompile", prog]
    else:
        argv += ["emit", prog]
        if a.backend == "nat":
            argv.append("--nat")
    if a.target:
        argv += ["--target", a.target]
    return argv + a.extra + cfg.args + ["-o", out]


def config_env(a, cfg):
    env = dict(a.base_env)
    for k, v in cfg.env.items():
        env[k] = merge_list(k, env.get(k, ""), v)
    return env


def run_proc(argv, env, timeout, cwd):
    full = dict(os.environ)
    full.update(env)
    t0 = time.time()
    try:
        p = subprocess.run(argv, env=full, cwd=cwd, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        return (p.returncode, p.stdout.decode("utf-8", "replace"),
                p.stderr.decode("utf-8", "replace"), False, time.time() - t0)
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace")
        err = (e.stderr or b"").decode("utf-8", "replace")
        return (None, out, err, True, time.time() - t0)
    except OSError as e:
        return (127, "", "cannot start %s: %s\n" % (argv[0], e), False, time.time() - t0)


def show(argv):
    """A command line to print or put in a script (forward slashes)."""
    return shlex.join([x.replace("\\", "/") for x in argv])


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def env_lines(env):
    return "".join("%s=%s\n" % kv for kv in sorted(env.items()))


def one(a, cfg, expect, bundle):
    """Build and run one configuration; returns its result dict."""
    d = os.path.join(bundle, "runs", cfg.tag)
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "prog" + exe_ext(a.bk, a.target))
    env = config_env(a, cfg)
    bargv = build_argv(a, cfg, out)
    r = {"tag": cfg.tag, "layer": cfg.layer, "kind": cfg.kind, "switch": cfg.describe(),
         "note": cfg.note, "env": env, "build": bargv, "run": None}
    write(os.path.join(d, "env.txt"), env_lines(env))
    write(os.path.join(d, "cmd.txt"), show(bargv) + "\n")
    if a.dry_run:
        r["status"] = SKIP
        if a.backend != "run":
            r["run"] = runner_argv(a.runner, out)
        return r
    rc, so, se, to, secs = run_proc(bargv, env, a.timeout, REPO)
    r["build_secs"] = round(secs, 2)
    if a.backend == "run":
        write(os.path.join(d, "stdout.txt"), so)
        write(os.path.join(d, "stderr.txt"), se)
        r["rc"], r["out"] = rc, so
        r["status"] = CRASH_TIMEOUT if to else (OK if expect.matches(so, rc) else WRONG)
        r["stderr_tail"] = se[-2000:]
        return r
    write(os.path.join(d, "build.log"), so + se)
    if to or rc != 0 or not os.path.exists(out):
        r["status"] = CRASH_TIMEOUT if to else BUILD
        r["build_rc"] = rc
        r["stderr_tail"] = (so + se)[-2000:]
        return r
    rargv = runner_argv(a.runner, out)
    r["run"] = rargv
    write(os.path.join(d, "cmd.txt"), show(bargv) + "\n" + show(rargv) + "\n")
    rc2, so2, se2, to2, secs2 = run_proc(rargv, {}, a.timeout, REPO)
    r["run_secs"] = round(secs2, 2)
    write(os.path.join(d, "stdout.txt"), so2)
    write(os.path.join(d, "stderr.txt"), se2)
    write(os.path.join(d, "rc.txt"), "%s\n" % rc2)
    r["rc"], r["out"] = rc2, so2
    r["stderr_tail"] = se2[-2000:]
    if (cfg.kind == "info"):
        # what the checks said during the build, not the run, is the point
        r["check_lines"] = [l for l in (so + se).splitlines()
                            if l.startswith("tv:") or "verif" in l.lower()][:40]
    r["status"] = CRASH_TIMEOUT if to2 else (OK if expect.matches(so2, rc2) else WRONG)
    if not a.keep:
        try:
            os.remove(out)
        except OSError:
            pass
    return r


def run_many(a, cfgs, expect, bundle):
    if a.jobs <= 1 or a.dry_run:
        return [one(a, c, expect, bundle) for c in cfgs]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        return list(ex.map(lambda c: one(a, c, expect, bundle), cfgs))


# --- Main --------------------------------------------------------------------

def fid_identity(a):
    """(version text, sha256 of the binary)."""
    h = hashlib.sha256()
    try:
        with open(a.fid, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        digest = h.hexdigest()
    except OSError:
        digest = "(cannot read %s)" % a.fid
    if a.dry_run and not a.fid.endswith(".py"):
        return "(not run: --dry-run)", digest
    rc, so, se, _, _ = run_proc(fid_cmd(a.fid) + ["version"], {}, 60, REPO)
    return (so + se).strip() or "(fid version printed nothing, rc %s)" % rc, digest


def find_expect(a, bundle):
    if a.expected:
        text = open(a.expected, encoding="utf-8", errors="replace").read()
        return Expect("text", text=text, rc=a.expect_exit, source="--expected %s" % a.expected)
    b = block_of(a.program)
    if b is not None:
        rc = a.expect_exit if a.expect_exit_given else b[1]
        return Expect("block", lines=b[0], rc=rc, source="the program's // Expected output: block")
    if a.backend == "run":
        return None
    argv = fid_cmd(a.fid) + ["run", os.path.abspath(a.program)] + a.extra_run
    if a.dry_run:
        return Expect("text", text="(dry run: `%s` not run)\n" % show(argv), rc=0,
                      source="fid run (not run: --dry-run)")
    rc, so, se, to, _ = run_proc(argv, a.base_env, a.timeout, REPO)
    write(os.path.join(bundle, "reference", "stdout.txt"), so)
    write(os.path.join(bundle, "reference", "stderr.txt"), se)
    write(os.path.join(bundle, "reference", "cmd.txt"), show(argv) + "\n")
    if to:
        sys.exit("miscompile-triage: `fid run` timed out; give --expected")
    return Expect("text", text=so, rc=rc if not a.expect_exit_given else a.expect_exit,
                  source="`fid run` with the same fid (rc %s)" % rc)


def first_diff(want, got):
    w, g = normalize(want), normalize(got)
    for i in range(max(len(w), len(g))):
        x = w[i] if i < len(w) else "(end)"
        y = g[i] if i < len(g) else "(end)"
        if x != y:
            return i + 1, x, y
    return None


def backend_label(a):
    s = {"run": "run", "ccompile": "ccompile", "emit": "emit", "nat": "emit `--nat`"}[a.backend]
    return s + (" `--target %s`" % a.target if a.target else "")


def verdict(results):
    """(first fixing config, first fixing single pass) in matrix order."""
    fix = [r for r in results if r["status"] == OK and r["kind"] in ("layer", "pass")]
    layer = fix[0] if fix else None
    single = next((r for r in fix if r["kind"] == "pass"), None)
    return layer, single, fix


def write_bundle(a, bundle, expect, ident, results, base):
    layer, single, fix = verdict(results)
    rows = ["tag\tlayer\tkind\tstatus\trc\tswitch"]
    for r in [base] + results:
        rows.append("%s\t%s\t%s\t%s\t%s\t%s" % (r["tag"], r["layer"], r["kind"], r["status"],
                                                r.get("rc", ""), r["switch"]))
    write(os.path.join(bundle, "matrix.tsv"), "\n".join(rows) + "\n")
    slim = [{k: v for k, v in r.items() if k != "out"} for r in results]
    with open(os.path.join(bundle, "results.json"), "w", encoding="utf-8") as fh:
        json.dump({"program": a.program, "backend": a.backend, "target": a.target,
                   "fid": a.fid, "fid_version": ident[0], "fid_sha256": ident[1],
                   "expected_from": expect.source, "expected_exit": expect.rc,
                   "base_env": a.base_env, "extra_args": a.extra, "mode": "full" if a.full else "layered",
                   "first_fixing_config": layer["tag"] if layer else None,
                   "first_fixing_pass": single["tag"] if single else None,
                   "base": {k: v for k, v in base.items() if k != "out"},
                   "results": slim}, fh, indent=1)
    shutil.copy(a.program, os.path.join(bundle, os.path.basename(a.program)))
    write(os.path.join(bundle, "expected.txt"), expect.as_text())
    write(os.path.join(bundle, "fid-version.txt"),
          "%s\nsha256 %s\npath %s\n" % (ident[0], ident[1], os.path.abspath(a.fid)))
    write(os.path.join(bundle, "environment.txt"),
          "host %s %s, python %s\nbase environment:\n%s" % (
              platform.platform(), platform.machine(), platform.python_version(),
              env_lines(a.base_env) or "(none)\n"))

    # repro.sh: the base build (wrong) and the fixing one (right)
    def sh(r):
        lines = []
        envp = " ".join("%s=%s" % (k, shlex.quote(v)) for k, v in sorted(r["env"].items()))
        lines.append((envp + " " if envp else "") + show(r["build"]))
        if r.get("run"):
            lines.append(show(r["run"]))
        return "\n".join(lines)
    rep = ["#!/bin/bash", "# Reproduction of a miscompile found by scripts/miscompile-triage.py",
           "# fid: %s (sha256 %s)" % (ident[0].splitlines()[0] if ident[0] else "?", ident[1]),
           "# expected output: expected.txt (%s), exit %s" % (expect.source, expect.rc),
           "", "# 1. as built by default: wrong", sh(base)]
    if single or layer:
        r = single or layer
        rep += ["", "# 2. with %s: right" % r["switch"], sh(r)]
    write(os.path.join(bundle, "repro.sh"), "\n".join(rep) + "\n")

    # The row for docs/verification/miscompile-log.md
    d = first_diff(expect.as_text(), base.get("out", "") or "")
    if base["status"] == BUILD:
        what = "`%s` does not build (exit %s)" % (os.path.basename(a.program), base.get("build_rc"))
    elif d:
        what = "`%s` prints `%s` at line %d where `%s` is expected" % (
            os.path.basename(a.program), d[2][:80], d[0], d[1][:80])
    else:
        what = "`%s` exits %s where %s is expected" % (os.path.basename(a.program), base.get("rc"), expect.rc)
    if single:
        cause = "goes away with `%s` (pass `%s` of layer %s; triage %s); cause not read yet" % (
            single["switch"], single["tag"].split("-", 1)[1], single["layer"], datetime.date.today())
    elif layer:
        cause = "goes away with `%s` (layer %s, no single pass alone; triage %s)" % (
            layer["switch"], layer["layer"], datetime.date.today())
    else:
        cause = "no switch of the triage matrix fixes it (not an optimisation; lowering, runtime or library)"
    row = "| M? | %s | %s | %s | — | `tests/verify/bugs/<name>.fd` (from the bundle's %s) | open |" % (
        backend_label(a), what, cause, os.path.basename(a.program))
    snippet = [
        "<!-- for docs/verification/miscompile-log.md, section \"Wrong code (miscompiles)\";",
        "     give it the next M number, copy the program to tests/verify/bugs/ with its",
        "     //> / //! lines, and fill in \"How it escaped\" -->",
        row, "",
        "Triage: `python scripts/miscompile-triage.py %s --fid %s --backend %s%s` "
        "(%s, sha256 %s...). Fixing configurations: %s." % (
            a.program, a.fid, a.backend, (" --target " + a.target) if a.target else "",
            (ident[0].splitlines() or ["?"])[0], ident[1][:16],
            ", ".join(("`%s`" % r["switch"]) if r["kind"] == "pass" else "%s (whole layer)" % r["tag"]
                      for r in fix[:12]) or "none")]
    write(os.path.join(bundle, "log-entry.md"), "\n".join(snippet) + "\n")
    return layer, single, fix


def parse_args(argv):
    p = argparse.ArgumentParser(description="Find the compiler layer or pass behind a wrong result (OM94).",
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("program")
    p.add_argument("--fid", default=os.path.join("release", "fid.exe" if os.name == "nt" else "fid"))
    p.add_argument("--backend", choices=["run", "ccompile", "emit", "nat"], default="emit")
    p.add_argument("--target", default="")
    p.add_argument("--runner", default="", help="run template: {exe}, {wslexe}, {py}")
    p.add_argument("--expected", default="", help="file with the expected standard output")
    p.add_argument("--expect-exit", type=int, default=None)
    p.add_argument("--env", action="append", default=[], help="NAME=value for every build (repeatable)")
    p.add_argument("--arg", action="append", default=[], help="extra argument for every build (repeatable)")
    p.add_argument("--src", default=REPO, help="compiler source the pass lists are read from")
    p.add_argument("--out", default="", help="bundle directory (default build/triage/<program>-<time>)")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--timeout", type=int, default=600, help="seconds per build and per run")
    p.add_argument("--keep", action="store_true", help="keep the built executables")
    p.add_argument("--full", action="store_true", help="every single pass, not only those of fixing layers")
    p.add_argument("--only", default="", help="regex: only configurations whose tag matches")
    p.add_argument("--no-checks", action="store_true", help="leave out the FID_VERIFY/FID_VALIDATE rows")
    p.add_argument("--dry-run", action="store_true", help="print the matrix and commands, build nothing")
    a = p.parse_args(argv)
    a.base_env = {}
    for kv in a.env:
        if "=" not in kv:
            p.error("--env wants NAME=value: %s" % kv)
        k, v = kv.split("=", 1)
        a.base_env[k] = v
    a.extra = list(a.arg)
    a.extra_run = []
    a.expect_exit_given = a.expect_exit is not None
    if a.expect_exit is None:
        a.expect_exit = 0
    if not os.path.isfile(a.program):
        p.error("no such program: %s" % a.program)
    if not a.fid.endswith(".py") and not os.path.isfile(a.fid) and not shutil.which(a.fid):
        if not a.dry_run:
            p.error("no such fid: %s" % a.fid)
    if os.path.isfile(a.fid):
        # builds run in other folders: a relative path would not be found there
        a.fid = os.path.abspath(a.fid)
    if a.backend == "run" and a.target:
        p.error("--target does not go with --backend run")
    a.bk = backend_kind(a.backend, a.target)
    if not a.runner:
        a.runner = default_runner(a.target)
    if not a.out:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        stem = os.path.splitext(os.path.basename(a.program))[0]
        a.out = os.path.join(REPO, "build", "triage", "%s-%s-%s" % (stem, a.backend, stamp))
    return a


def main(argv):
    a = parse_args(argv)
    bundle = os.path.abspath(a.out)
    os.makedirs(bundle, exist_ok=True)
    lists = pass_lists(a.src)
    matrix = build_matrix(a.bk, lists, a.base_env, a.extra)
    if not a.no_checks:
        matrix += info_rows(a.bk)
    if a.only:
        rx = re.compile(a.only)
        matrix = [c for c in matrix if rx.search(c.tag)]
    expect = find_expect(a, bundle)
    if expect is None:
        sys.exit("miscompile-triage: --backend run needs --expected or an // Expected output: block")
    ident = fid_identity(a)
    print("miscompile-triage: %s on %s (%s), %s" % (a.program, backend_label(a), a.bk, ident[0].splitlines()[0]
                                                    if ident[0] else "?"))
    print("  expected output from %s, exit %s" % (expect.source, expect.rc))
    print("  pass lists from %s: %d mid-end, %d machine-layer, %d pe_ir, %d e-graph families" % (
        a.src, len(lists["iropt"]), len(lists["nat"]), len(lists["pe"]), len(lists["egraph"])))
    print("  bundle: %s" % bundle)

    base = one(a, Config("base", "base", "base", note="as built by default"), expect, bundle)
    if a.dry_run:
        print("  [dry-run] base: %s" % show(base["build"]))
        if base.get("run"):
            print("            run:  %s" % show(base["run"]))
    else:
        print("  base: %s" % base["status"])
        if base["status"] == OK:
            print("miscompile-triage: the base build is right; nothing to triage")
            write(os.path.join(bundle, "results.json"), json.dumps({"base": "ok"}) + "\n")
            return 1

    # Layered: the layer rows and the info rows first, then the passes of
    # the layers whose whole-off row fixes the output (and, when no layer
    # row fixes it, nothing more: --full runs every pass anyway).
    if a.full or a.dry_run:
        todo = matrix
        results = run_many(a, todo, expect, bundle)
    else:
        first = [c for c in matrix if c.kind in ("layer", "info")]
        results = run_many(a, first, expect, bundle)
        fixed_layers = {r["layer"] for r in results if r["status"] == OK and r["kind"] == "layer"}
        second = [c for c in matrix if c.kind == "pass" and c.layer in fixed_layers]
        results += run_many(a, second, expect, bundle)
        order = {c.tag: i for i, c in enumerate(matrix)}
        results.sort(key=lambda r: order.get(r["tag"], 0))

    for r in results:
        mark = {OK: "RIGHT", WRONG: "wrong", BUILD: "build fails", CRASH_TIMEOUT: "timeout",
                SKIP: "-"}[r["status"]]
        line = "  %-28s %-11s %s" % (r["tag"], mark, r["switch"])
        if a.dry_run:
            envp = " ".join("%s=%s" % kv for kv in sorted(r["env"].items()))
            line = "  [dry-run] %-24s %s %s" % (r["tag"], envp, "fid " + show(r["build"][len(fid_cmd(a.fid)):]))
        print(line)
        for cl in r.get("check_lines", [])[:5]:
            print("      %s" % cl)
    layer, single, fix = write_bundle(a, bundle, expect, ident, results, base)
    if a.dry_run:
        print("miscompile-triage: dry run, %d configurations; bundle skeleton in %s" % (len(results), bundle))
        return 0
    if single:
        print("miscompile-triage: first fixing pass: %s (%s); first fixing configuration: %s" % (
            single["tag"], single["switch"], layer["tag"] if layer else single["tag"]))
    elif layer:
        print("miscompile-triage: first fixing configuration: %s (%s); no single pass alone fixes it%s" % (
            layer["tag"], layer["switch"], "" if a.full else " (try --full)"))
    else:
        print("miscompile-triage: nothing in the matrix fixes it: not an optimisation layer "
              "(look at lowering, the runtime, the library)")
    print("miscompile-triage: log row in %s" % os.path.join(bundle, "log-entry.md"))
    return 0 if (single or layer) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

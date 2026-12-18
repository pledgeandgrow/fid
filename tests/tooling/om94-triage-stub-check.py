#!/usr/bin/env python3
"""OM94: scripts/miscompile-triage.py finds the layer and the pass without a
compiler. A stub `fid` (a .py file, which the tool runs with this Python)
prints what its environment says, so each end of the tool is reached in
seconds: the layer and the pass it names, the single pass of --full, a
build that fails in one configuration, the C compiler's -O level, the
"base right" and the "nothing fixes" ends.

    python tests/tooling/om94-triage-stub-check.py

The stub: `version` prints a line, `run` prints the program's output, `emit`
and `ccompile` write that output into the file named by -o for the stub
runner, which prints it. STUB_MODE says when the output is wrong:
  iropt    unless FID_IROPT_OFF names `inline2` (a default-on pass)
  ccopt    (ccompile) unless `--cc-opt 0` is on the command line
  never    never: the base build is right
  always   always: nothing in the matrix fixes it
  build    as iropt, and a ccompile build with FID_C_GC=0 fails
Pass lists come from this repository's compiler source, as in a real run.
Prints ok/FAIL lines; exit status 1 when a check fails.
Logs stay in build/om94-stub/<case>/.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
TOOL = os.path.join(REPO, "scripts", "miscompile-triage.py")
OUT = os.path.join(REPO, "build", "om94-stub")

STUB_FID = r'''
import os, sys
mode = os.environ.get("STUB_MODE", "iropt")
args = sys.argv[1:]
def wrong():
    if mode == "never":
        return False
    if mode == "always":
        return True
    if args[0] == "ccompile" and mode == "ccopt":
        return "--cc-opt" not in args or args[args.index("--cc-opt") + 1] != "0"
    off = os.environ.get("FID_IROPT_OFF", "").split(",")
    return "inline2" not in off
def text():
    return "23\n" if wrong() else "42\n"
if args and args[0] == "version":
    print("stub fid 0.0 (the OM94 check)")
    sys.exit(0)
if args and args[0] == "run":
    sys.stdout.write(text())
    sys.exit(0)
if mode == "build" and os.environ.get("FID_C_GC", "") == "0":
    sys.stderr.write("stub: the build fails with FID_C_GC=0\n")
    sys.exit(1)
out = args[args.index("-o") + 1]
with open(out, "w") as fh:
    fh.write(text())
sys.exit(0)
'''

STUB_RUN = r'''
import sys
sys.stdout.write(open(sys.argv[1]).read())
'''

PROGRAM = """// OM94: the program of the stub check (never compiled: the stub prints)
// Expected output:
// 42
fn main() {
    println("42");
}
"""

fail = 0


def ok(what):
    print("ok   " + what)


def bad(what):
    global fail
    fail = 1
    print("FAIL " + what)


def forward(path):
    return os.path.abspath(path).replace("\\", "/")


def triage(tag, backend, mode, more=(), runner=True):
    """One tool run; returns (exit status, stdout, the matrix rows)."""
    d = os.path.join(OUT, tag)
    out = os.path.join(d, "out")
    argv = [sys.executable, TOOL, os.path.join(d, "prog.fd"), "--fid", os.path.join(d, "stub_fid.py"),
            "--backend", backend, "--out", out, "--src", REPO]
    if backend != "run" and runner:
        argv += ["--runner", "{py} %s {exe}" % forward(os.path.join(d, "stub_run.py"))]
    argv += list(more)
    env = dict(os.environ, STUB_MODE=mode, PYTHONIOENCODING="utf-8")
    p = subprocess.run(argv, cwd=REPO, env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    text = p.stdout.decode("utf-8", "replace")
    rows = []
    mpath = os.path.join(out, "matrix.tsv")
    if os.path.exists(mpath):
        for line in open(mpath, encoding="utf-8").read().splitlines()[1:]:
            rows.append(line.split("\t"))
    return p.returncode, text, rows


def write_case(tag):
    d = os.path.join(OUT, tag)
    if os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(d)
    with open(os.path.join(d, "stub_fid.py"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(STUB_FID)
    with open(os.path.join(d, "stub_run.py"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(STUB_RUN)
    with open(os.path.join(d, "prog.fd"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(PROGRAM)
    return d


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    named = "first fixing pass: iropt-inline2 (FID_IROPT_OFF=inline2); first fixing configuration: iropt-all"

    # the matrix of a compiled backend: `run` (the interpreter) runs no
    # optimizer, so its matrix has no iropt rows
    d = write_case("layered")
    rc, text, rows = triage("layered", "emit", "iropt")
    base = [r for r in rows if r[0] == "base"]
    passes = [r for r in rows if r[2] == "pass"]
    right = [r[0] for r in passes if r[3] == "ok"]
    if rc == 0 and named in text:
        ok("layered mode names the iropt layer and the inline2 pass")
    else:
        bad("layered mode: rc %s, %s" % (rc, text[-400:]))
    if base and base[0][3] == "wrong":
        ok("the base row is wrong")
    else:
        bad("the base row: %s" % (base[:1] or "missing"))
    if right == ["iropt-inline2"]:
        ok("of the pass rows only iropt-inline2 prints the right output (%d pass rows)" % len(passes))
    else:
        bad("pass rows that print the right output: %s" % right)
    log = os.path.join(OUT, "layered", "out", "log-entry.md")
    if os.path.exists(log) and "inline2" in open(log, encoding="utf-8").read():
        ok("the bundle holds a log row that names the pass")
    else:
        bad("log-entry.md missing or without the pass")

    write_case("full")
    rc, text, rows = triage("full", "emit", "iropt", ["--full"])
    right = [r[0] for r in rows if r[2] == "pass" and r[3] == "ok"]
    if rc == 0 and named in text and right == ["iropt-inline2"]:
        ok("--full runs every pass and names the same one (%d rows)" % len(rows))
    else:
        bad("--full: rc %s, right %s, %s" % (rc, right, text[-300:]))

    write_case("right")
    rc, text, rows = triage("right", "run", "never")
    if rc == 1 and "the base build is right; nothing to triage" in text:
        ok("a right base build ends the run with status 1")
    else:
        bad("base right: rc %s, %s" % (rc, text[-300:]))

    write_case("nothing")
    rc, text, rows = triage("nothing", "run", "always")
    if rc == 1 and "nothing in the matrix fixes it" in text and rows and all(r[3] == "wrong" for r in rows):
        ok("a wrong output no row fixes ends with status 1 (%d rows)" % len(rows))
    else:
        bad("nothing fixes: rc %s, %s" % (rc, text[-300:]))

    write_case("ccopt")
    rc, text, rows = triage("ccopt", "ccompile", "ccopt")
    want = "first fixing pass: tool-cc-O0 (--cc-opt 0); first fixing configuration: tool-all"
    if rc == 0 and want in text:
        ok("ccompile: the C compiler's -O level is found (the stub runner prints the built file)")
    else:
        bad("ccompile --cc-opt: rc %s, %s" % (rc, text[-500:]))

    write_case("build")
    rc, text, rows = triage("build", "ccompile", "build", ["--full", "--env", "FID_C_IROPT=1"])
    fails = [r for r in rows if r[3] == "build-fail"]
    if rc == 0 and named in text and fails and all("FID_C_GC=0" in r[5] for r in fails):
        ok("ccompile: a row whose build fails is recorded as such (%d rows) and the pass is still named" % len(fails))
    else:
        bad("build failure: rc %s, rows %s, %s" % (rc, [r[:4] for r in fails], text[-400:]))

    if fail == 0:
        print("om94-triage-stub-check: ok")
    else:
        print("om94-triage-stub-check: FAILED")
    return fail


if __name__ == "__main__":
    sys.exit(main())

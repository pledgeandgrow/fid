#!/usr/bin/env python3
"""memory-matrix.py -- value-semantics and leak checks across Fides backends.

Runs one or more small programs through:

  run       the interpreter
  ccompile  the C backend
  emit      the default native pe_ir backend
  nat       the machine-layer backend (`emit --nat`)

Execution stdout and exit status are compared across every mode that built.
For tests under tests/leaks (or every test with --leaks), the interpreter's
checked-allocator mode must report "every block was freed".

Usage:
  python scripts/memory-matrix.py [--fid release/fid-dev.exe]
  python scripts/memory-matrix.py --modes run,ccompile tests/bootstrap/x.fd
  python scripts/memory-matrix.py --leaks --jobs 2

This is a correctness gate, not a benchmark. Keep the default programs small.
"""

import argparse
import concurrent.futures
import glob
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT_TESTS = [
    "tests/bootstrap/test_2g120_enum_payload_value_copy.fd",
    "tests/bootstrap/test_2g51_array_mut_param.fd",
    "tests/bootstrap/test_vec_str_sort.fd",
    "tests/bootstrap/test_bg431_escaping_closures.fd",
    "tests/bootstrap/test_array_typed_let.fd",
    "tests/bootstrap/test_bg384_array_containers.fd",
    "tests/bootstrap/test_fc18_binding_after_replace.fd",
    "tests/leaks/value_semantics.fd",
    "tests/leaks/ownership.fd",
    "tests/leaks/escaping_closures.fd",
]

MODES = ("run", "ccompile", "emit", "nat")


def norm(data):
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def run_cmd(cmd, timeout, cwd=ROOT, env=None):
    try:
        p = subprocess.run(
            cmd,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            env=env,
        )
        return {
            "ok": p.returncode == 0,
            "code": p.returncode,
            "stdout": norm(p.stdout).decode("utf-8", "replace"),
            "stderr": norm(p.stderr).decode("utf-8", "replace"),
            "timeout": False,
        }
    except subprocess.TimeoutExpired as e:
        return {
            "ok": False,
            "code": -999,
            "stdout": norm(e.stdout or b"").decode("utf-8", "replace"),
            "stderr": norm(e.stderr or b"").decode("utf-8", "replace") + "\n<timeout>",
            "timeout": True,
        }
    except OSError as e:
        return {
            "ok": False,
            "code": -998,
            "stdout": "",
            "stderr": str(e),
            "timeout": False,
        }


def one_mode(fid, test, mode, work, timeout, own_verify=False):
    rel = os.path.relpath(os.path.abspath(test), ROOT)
    base = os.path.splitext(os.path.basename(test))[0]
    safe = base.replace("/", "_").replace("\\", "_")
    exe = os.path.join(work, safe + "-" + mode + (".exe" if os.name == "nt" else ""))

    if mode == "run":
        cmd = [fid, "run", rel]
        built = run_cmd(cmd, timeout)
        return mode, rel, {
            "build": {"ok": True, "code": 0, "stdout": "", "stderr": ""},
            "run": built,
        }

    if mode == "ccompile":
        build_cmd = [fid, "ccompile", rel, "-o", exe]
    elif mode == "emit":
        build_cmd = [fid, "emit", rel, "-o", exe]
    elif mode == "nat":
        build_cmd = [fid, "emit", rel, "--nat", "-o", exe]
    else:
        raise ValueError(mode)

    env = None
    if own_verify:
        env = os.environ.copy()
        env["FID_OWN_VERIFY"] = "1"
    build = run_cmd(build_cmd, timeout, env=env)
    if not build["ok"]:
        return mode, rel, {"build": build, "run": None}
    run = run_cmd([os.path.abspath(exe)], timeout)
    return mode, rel, {"build": build, "run": run}


def leak_check(fid, test, timeout):
    rel = os.path.relpath(os.path.abspath(test), ROOT)
    r = run_cmd([fid, "run", rel, "--leaks"], timeout)
    return {
        "ok": r["ok"] and "every block was freed" in r["stderr"],
        "code": r["code"],
        "report": ("every block was freed" in r["stderr"]),
        "stdout": r["stdout"],
        "stderr": r["stderr"],
    }


def analyze(rows, baseline_mode):
    """Add cross-mode comparison facts to one test's result rows."""
    usable = {}
    for mode, res in rows.items():
        if res["run"] is not None and res["run"]["ok"]:
            usable[mode] = (res["run"]["stdout"], res["run"]["code"])
    if baseline_mode in usable:
        base = usable[baseline_mode]
    elif usable:
        base = usable[sorted(usable)[0]]
    else:
        base = None
    for mode, res in rows.items():
        if res["run"] is None:
            res["status"] = "build-fail"
        elif not res["run"]["ok"]:
            res["status"] = "run-fail"
        elif base is not None and (res["run"]["stdout"], res["run"]["code"]) != base:
            res["status"] = "differs"
        else:
            res["status"] = "ok"
    return rows


def check_one(fid, test, modes, timeout, want_leak, own_verify=False):
    test_abs = os.path.join(ROOT, test)
    with tempfile.TemporaryDirectory(prefix="fid-mem-matrix-") as work:
        rows = {}
        for mode in modes:
            mode_name, rel, res = one_mode(os.path.abspath(fid), test_abs, mode, work, timeout, own_verify)
            rows[mode_name] = res
        rows = analyze(rows, "run")
        leak = leak_check(os.path.abspath(fid), test_abs, timeout) if want_leak else None
    return test, {"modes": rows, "leak": leak}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tests", nargs="*", help="tests to run (default: the ownership/value matrix)")
    ap.add_argument("--suite", choices=("core", "leaks", "all"), default="core", help="built-in matrix selection when no tests are named")
    ap.add_argument("--fid", default="release/fid-dev.exe" if os.name == "nt" else "release/fid")
    ap.add_argument("--modes", default=",".join(MODES), help="comma list: run,ccompile,emit,nat")
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--leaks", action="store_true", help="require the leak report for every test, not just tests/leaks")
    ap.add_argument("--own-verify", action="store_true", help="run compiled modes with FID_OWN_VERIFY=1")
    ap.add_argument("--json", action="store_true", help="print machine-readable details")
    args = ap.parse_args()

    if args.tests:
        tests = args.tests
    elif args.suite == "leaks":
        tests = sorted(os.path.relpath(t, ROOT) for t in glob.glob(os.path.join(ROOT, "tests", "leaks", "*.fd")))
    elif args.suite == "all":
        leak_tests = sorted(os.path.relpath(t, ROOT) for t in glob.glob(os.path.join(ROOT, "tests", "leaks", "*.fd")))
        tests = DEFAULT_TESTS + [t for t in leak_tests if t not in DEFAULT_TESTS]
    else:
        tests = DEFAULT_TESTS
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    bad = [m for m in modes if m not in MODES]
    if bad:
        print("memory-matrix: unknown mode(s): " + ",".join(bad), file=sys.stderr)
        return 2
    fid = os.path.abspath(os.path.join(ROOT, args.fid)) if not os.path.isabs(args.fid) else args.fid
    if not os.path.exists(fid):
        print("memory-matrix: fid not found: " + fid, file=sys.stderr)
        return 2
    missing = [t for t in tests if not os.path.exists(os.path.join(ROOT, t))]
    if missing:
        print("memory-matrix: missing test(s): " + ", ".join(missing), file=sys.stderr)
        return 2

    work_items = []
    for t in tests:
        want_leak = args.leaks or t.replace("\\", "/").startswith("tests/leaks/")
        work_items.append((t, want_leak))

    results = []
    if args.jobs > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
            futs = [ex.submit(check_one, fid, t, modes, args.timeout, wl, args.own_verify) for t, wl in work_items]
            for fut in futs:
                results.append(fut.result())
    else:
        for t, wl in work_items:
            results.append(check_one(fid, t, modes, args.timeout, wl, args.own_verify))

    failed = 0
    for test, res in sorted(results):
        pieces = []
        test_failed = False
        for mode in modes:
            row = res["modes"].get(mode)
            st = row["status"] if row else "not-run"
            pieces.append(mode + "=" + st)
            if st != "ok":
                test_failed = True
        if res["leak"] is not None:
            if res["leak"]["ok"]:
                pieces.append("leak=ok")
            else:
                pieces.append("leak=FAIL")
                test_failed = True
        if test_failed:
            failed += 1
        print(("FAIL " if test_failed else "ok   ") + test + "  " + " ".join(pieces))

    if args.json:
        print(json.dumps({t: r for t, r in results}, indent=2, sort_keys=True))

    print("memory-matrix: %d test(s), %d failed" % (len(results), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""OM124: differential oracle for original and optimized lowered IR.

Both lanes execute the same source with ``fid run``.  FID_C_REACH=1 selects
reachability-aware lowering; FID_C_IROPT selects whether iropt runs before the
IR reaches the interpreter.  No C compiler or second IR interpreter is needed.

The generated corpus covers arithmetic, branches, loops, Vec allocation,
panics and FID_MEM_LIMIT failures.  ``--self-test`` proves that the comparator
rejects status/stdout/stderr changes, including an injected optimized-lane
mutation.  A failure prints the exact arguments needed to reproduce it.
"""
import argparse
import difflib
import random
import sys
from collections import namedtuple
from pathlib import Path

from opt_gate_common import ROOT, clean_text, find_fid, run

FIXTURE = ROOT / "tests/midend/om124_ir_oracle.fd"
Behavior = namedtuple("Behavior", "rc stdout stderr")


def behavior_of(result):
    rc, stdout, stderr, _ms = result
    return Behavior(rc, clean_text(stdout), clean_text(stderr))


def compare(original, optimized):
    """Return human-readable differences; an empty list means equivalence."""
    problems = []
    if original.rc != optimized.rc:
        problems.append("exit status: original=%s optimized=%s" %
                        (original.rc, optimized.rc))
    for field in ("stdout", "stderr"):
        before = getattr(original, field)
        after = getattr(optimized, field)
        if before != after:
            diff = "".join(difflib.unified_diff(
                before.splitlines(True), after.splitlines(True),
                fromfile="original-" + field, tofile="optimized-" + field))
            problems.append(field + " differs:\n" + diff)
    return problems


def self_test():
    base = Behavior(0, "value 7\n", "")
    assert compare(base, base) == []
    mutations = [
        base._replace(rc=1),
        base._replace(stdout="value 8\n"),
        base._replace(stderr="Panic: injected\n"),
    ]
    for mutated in mutations:
        if not compare(base, mutated):
            raise AssertionError("comparator accepted an injected mismatch")
    if not compare(base, base._replace(stdout="value 7")):
        raise AssertionError("comparator ignored a final-newline difference")
    print("ok: comparator rejects status, stdout, stderr and newline mutations")


def generated_cases(seed=124, count=12):
    """Directed boundaries first, then reproducible generated argument sets."""
    cases = [
        ("arith", "0", "0"),
        ("arith", "-24", "24"),
        ("arith", "24", "-24"),
        ("vec", "-9", "0"),
        ("vec", "7", "1"),
        ("div", "-7", "2"),
        ("div", "-7", "-2"),
        ("div", "7", "0"),
        ("div", "-7", "0"),
        ("index", "4", "0"),
        ("index", "-1", "0"),
        ("alloc", "3", "8"),
    ]
    rng = random.Random(seed)
    for _ in range(count):
        cases.append(("arith", str(rng.randint(-40, 40)),
                      str(rng.randint(-12, 12))))
        cases.append(("vec", str(rng.randint(-30, 30)),
                      str(rng.randint(0, 24))))
        divisor = rng.choice((-8, -4, -2, -1, 0, 1, 2, 4, 8))
        cases.append(("div", str(rng.randint(-80, 80)), str(divisor)))
    return cases


def lane_result(fid, source, args, optimized, extra_env=None):
    env = {
        "FID_C_REACH": "1",
        "FID_C_IROPT": "1" if optimized else "0",
        # An ambient pass selection must not silently turn the original lane
        # into a different comparison or disable the optimized lane.
        "FID_IROPT_OFF": "",
        "FID_IROPT_ON": "",
        "FID_IROPT_STATS": "",
    }
    if extra_env:
        env.update(extra_env)
    return behavior_of(run([fid, "run", source, "--", *args], env=env))


def check_case(fid, source, args, extra_env=None):
    original = lane_result(fid, source, args, False, extra_env)
    optimized = lane_result(fid, source, args, True, extra_env)
    return compare(original, optimized), original, optimized


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fid", help="compiler (default: FID or release/fid.exe)")
    parser.add_argument("--source", type=Path, default=FIXTURE,
                        help="argument-driven Fides fixture")
    parser.add_argument("--seed", type=int, default=124)
    parser.add_argument("--count", type=int, default=12,
                        help="generated arithmetic/Vec/division triples")
    parser.add_argument("--self-test", action="store_true",
                        help="test only the comparator, without running fid")
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    fid = find_fid(args.fid)
    if not fid.is_file():
        print("FAIL: compiler not found: %s" % fid)
        return 2
    source = args.source.resolve()
    if not source.is_file():
        print("FAIL: fixture not found: %s" % source)
        return 2

    work = [(case, None) for case in generated_cases(args.seed, args.count)]
    # Same live-allocation program, once succeeding and once crossing the
    # interpreter's C-compatible heap accounting limit.
    work.append((("alloc", "12", "256"), {"FID_MEM_LIMIT": "32K"}))
    failures = 0
    panics = 0
    limited = 0
    for index, (case, extra_env) in enumerate(work, 1):
        problems, original, optimized = check_case(fid, source, case, extra_env)
        if original.rc != 0:
            panics += 1
        if extra_env:
            limited += 1
            if original.rc != 125 or "FID_MEM_LIMIT" not in original.stderr:
                problems.append("allocation lane did not exercise FID_MEM_LIMIT "
                                "(rc=%s)" % original.rc)
        if problems:
            failures += 1
            print("FAIL case %d: %s" % (index, " ".join(case)))
            for problem in problems:
                print(problem.rstrip())
            print("reproduce: FID_C_REACH=1 FID_C_IROPT={0,1} %s run %s -- %s" %
                  (fid, source, " ".join(case)))
        else:
            print("ok %02d/%02d: %-18s rc=%d" %
                  (index, len(work), " ".join(case), original.rc))
    print("OM124: %d cases, %d nonzero-status cases, %d memory-limit case, "
          "%d differences" % (len(work), panics, limited, failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

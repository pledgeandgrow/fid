#!/usr/bin/env python3
"""Regenerate the tests/ml oracle files (aiml-roadmap AI1).

Runs every tests/ml/oracle/gen_*.py, each in its own process from the
repository root, in name order. Needs Python with NumPy (and what each
generator imports: mpmath, torch, ...); running the tests never does.

    python tests/ml/oracle/gen.py            # all generators
    python tests/ml/oracle/gen.py tensor     # gen_tensor.py only (names without gen_ / .py)

Exits non-zero when a generator fails. After a run, `git diff --stat
tests/ml/oracle` shows what changed: a generator is deterministic, so an
unchanged generator rewrites its files byte for byte.
"""

import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def main(argv):
    gens = sorted(glob.glob(os.path.join(HERE, "gen_*.py")))
    if argv:
        want = set(a[4:] if a.startswith("gen_") else a for a in (x.removesuffix(".py") for x in argv))
        gens = [g for g in gens if os.path.basename(g)[4:-3] in want]
        missing = want - set(os.path.basename(g)[4:-3] for g in gens)
        if missing:
            print("gen.py: no generator for: " + ", ".join(sorted(missing)), file=sys.stderr)
            return 2
    failed = []
    for g in gens:
        rel = os.path.relpath(g, ROOT)
        print("== " + rel, flush=True)
        r = subprocess.run([sys.executable, g], cwd=ROOT)
        if r.returncode != 0:
            print("gen.py: %s failed (exit %d)" % (rel, r.returncode), file=sys.stderr)
            failed.append(rel)
    print("gen.py: %d generator(s), %d failed" % (len(gens), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Build, install and exercise the AI51 wheel without network access."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def run(command, **kwargs):
    print("+", " ".join(str(x) for x in command), flush=True)
    return subprocess.run([str(x) for x in command], check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ai51-", dir=ROOT / "build") as raw:
        work = Path(raw)
        run([sys.executable, ROOT / "tools/fides_pyext.py", ROOT / "tests/tooling/pyext_math.fd",
             "--fid", Path(args.fid).resolve(), "--name", "pyext_math", "--wheel"], cwd=work)
        wheels = list((work / "dist").glob("pyext_math-0.0.0-cp38-abi3-*.whl"))
        assert len(wheels) == 1, wheels
        wheel = wheels[0]
        site = work / "site"
        run([sys.executable, "-m", "pip", "install", "--target", site,
             "--no-deps", "--no-index", wheel])
        program = r'''
import pyext_math
assert pyext_math.add(20, 22) == 42
assert pyext_math.halve(5.0) == 2.5
assert pyext_math.positive(1) is True
assert pyext_math.positive(-1) is False
assert pyext_math.greet("Python") == "hello, Python"
try:
    pyext_math.fail(0)
except RuntimeError as exc:
    assert "pyext_math.fail" in str(exc)
else:
    raise AssertionError("Fides panic did not become RuntimeError")
print("PASS ai51 abi3 wheel: scalar calls, strings, bool, float, panic exception")
'''
        child_env = os.environ.copy()
        child_env["PYTHONPATH"] = str(site)
        run([sys.executable, "-c", program], env=child_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

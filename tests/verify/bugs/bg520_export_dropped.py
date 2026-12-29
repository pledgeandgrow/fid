"""BG520: an @export function that nothing calls is dropped on the C path.

Since the validated mid-end runs by default on the C path (5edac635,
Dec 26), `IrModule_dead_function_elimination` (compiler/ir.fd) removes a
function that only `@export` keeps: its roots are main, the interrupt and
kernel entries, runtime names, C callbacks, externs and the functions the
module's data names. A `--lib` build then writes a library without its
exports and a header that does not declare them.

    python tests/verify/bugs/bg520_export_dropped.py --fid release/fid-dev.exe

Builds one library with the default pipeline and one with FID_C_IROPT=0,
and prints PASS only when the default one defines the export in its C and
declares it in its header. Dec 29: FAIL with a compiler built from the
tree (0 occurrences), the Dec 24 release has 9; FID_C_IROPT=0 keeps them.
`tests/tooling/om9-dynamic-reach-check.sh` fails its `export` case for the
same reason.
"""
import argparse
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
NAME = "zz_bg520_exported"
SOURCE = f"""@export
fn {NAME}(a: i64) -> i64 {{
    return a + 1;
}}

fn main() -> i64 {{
    println("bg520");
    return 0;
}}
"""


def build(fid, work, env_extra, tag):
    out = work / f"export-{tag}.lib"
    env = dict(os.environ, **env_extra)
    proc = subprocess.run([str(fid), "ccompile", str(work / "export.fd"), "--lib", "--no-cache",
                           "-o", str(out)], cwd=str(ROOT), env=env, capture_output=True, text=True)
    text = proc.stdout + proc.stderr
    c_file = pathlib.Path(str(out) + ".c")
    header = re.search(r"C header (.+?)\)", text)
    defined = c_file.read_text(encoding="utf-8", errors="replace").count(NAME) if c_file.exists() else -1
    declared = len(re.findall(r"\b" + NAME + r"\s*\(", pathlib.Path(header.group(1)).read_text(
        encoding="utf-8", errors="replace"))) if header and pathlib.Path(header.group(1)).exists() else -1
    print(f"  {tag}: ccompile exit {proc.returncode}; {NAME} in the library's C: {defined}; "
          f"declared in the header: {declared}")
    return proc.returncode == 0 and defined > 0 and declared > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", default="release/fid.exe")
    ap.add_argument("--work", default="build/bg520")
    args = ap.parse_args()
    fid = pathlib.Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    work = ROOT / args.work
    work.mkdir(parents=True, exist_ok=True)
    (work / "export.fd").write_text(SOURCE, encoding="utf-8", newline="\n")
    default_ok = build(fid, work, {}, "default")
    build(fid, work, {"FID_C_IROPT": "0"}, "no-midend")
    print("bg520-export-dropped: " + ("PASS" if default_ok else "FAIL"))
    return 0 if default_ok else 1


if __name__ == "__main__":
    sys.exit(main())

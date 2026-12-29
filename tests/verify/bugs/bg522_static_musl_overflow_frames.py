"""BG522: a Linux cross build linked by zig cc reports a stack overflow
without a single frame.

`fid ccompile --target x86_64-linux` from Windows or macOS links a static
musl executable with zig cc. When it overflows its stack the guard-page
handler prints "Panic: Stack overflow" and then no frame, so the report
does not name the recursive function. The same C linked against glibc
(GCC, or zig cc with -target x86_64-linux-gnu) prints
`deep at <file> (60 times)`. Section GC is not involved: the frames are
missing with FID_C_GC=0 as well, and with the Dec 24 release compiler.

    python tests/verify/bugs/bg522_static_musl_overflow_frames.py --fid release/fid-dev.exe [--gcc-control]

Runs the executable through wsl.exe on Windows (bash elsewhere). With
--gcc-control the generated C is also linked by gcc in the same Linux and
run, to show the frames that the static build lacks. Exit 1 while the zig
build prints no frame.
"""
import argparse
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
SOURCE = """fn deep(n: i64) -> i64 {
    return deep(n + 1) + 1;
}

fn main() {
    println(deep(0));
}
"""
IS_WINDOWS = os.name == "nt"


def in_linux(argv, cwd):
    """Run argv under Linux: through wsl.exe from Windows, directly elsewhere."""
    if not IS_WINDOWS:
        return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, timeout=120)
    cmd = " ".join("'" + a.replace("'", "'\\''") + "'" for a in argv)
    return subprocess.run(["wsl.exe", "-e", "bash", "-c", cmd], cwd=str(cwd),
                          capture_output=True, text=True, timeout=180)


def report(name, proc):
    err = proc.stderr
    frames = [l.strip() for l in err.splitlines() if "deep" in l]
    print(f"  {name}: exit {proc.returncode}; stderr lines {len(err.splitlines())}; "
          f"first frame: {frames[0][:70] if frames else '-'}")
    return bool(frames)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", default="release/fid.exe")
    ap.add_argument("--work", default="build/bg522")
    ap.add_argument("--gcc-control", action="store_true")
    args = ap.parse_args()
    fid = pathlib.Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    work = ROOT / args.work
    work.mkdir(parents=True, exist_ok=True)
    (work / "overflow.fd").write_text(SOURCE, encoding="utf-8", newline="\n")
    env = dict(os.environ, FID_C_GC=os.environ.get("FID_C_GC", "1"))
    build = subprocess.run([str(fid), "ccompile", str(work / "overflow.fd"), "--target", "x86_64-linux",
                            "--no-cache", "-o", str(work / "overflow-zig")], cwd=str(ROOT), env=env,
                           capture_output=True, text=True)
    if build.returncode != 0:
        print("FAIL: the zig cross build did not succeed")
        print((build.stdout + build.stderr)[-600:])
        return 1
    zig = in_linux(["./overflow-zig"], work)
    zig_ok = report("zig cc, static musl", zig)
    if args.gcc_control:
        gcc = in_linux(["bash", "-c",
                        "gcc -O2 -g0 -w -o overflow-gcc overflow-zig.c -lm -lpthread && ./overflow-gcc"], work)
        report("gcc, glibc (control)", gcc)
    print("bg522-static-musl-overflow-frames: " + ("PASS" if zig_ok else "FAIL"))
    return 0 if zig_ok else 1


if __name__ == "__main__":
    sys.exit(main())

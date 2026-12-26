#!/usr/bin/env python3
"""OM79: generated-C panic dependencies and one real panic-path smoke test."""
import argparse
import json
from pathlib import Path
import sys

from om_c_fixture import compile_c, generate, run

MARKERS = {
    "logical_trace": "__p_trace_frame",
    "function_table": "__p_fns",
    "windows_stack_walk": "RtlVirtualUnwind",
    "gcc_unwind": "_Unwind_Backtrace",
    "apple_libunwind": "unw_init_local",
    "crash_handlers": "AddVectoredExceptionHandler",
    "embedded_longjmp": "__p_embed_jb",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--zig", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--c", help="reuse a current-source fixture instead of generating one")
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    zig = Path(args.zig).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    try:
        if args.c:
            source = Path(args.c).resolve()
        else:
            source, _, _ = generate(fid, work, "default")
        text = source.read_text(encoding="utf-8")
        dependencies = {name: marker in text for name, marker in MARKERS.items()}
        missing = [name for name, present in dependencies.items() if not present]
        if missing:
            raise RuntimeError("generated C lost panic dependency markers: " + ", ".join(missing))
        harness = work / "panic.c"
        exe = work / "panic.exe"
        harness.write_text(
            f'#define main om79_embedded_main\n#include "{source.as_posix()}"\n#undef main\n'
            'int main(void) { p_panic("om79-panic-marker"); return 0; }\n',
            encoding="utf-8",
        )
        built = compile_c(zig, harness, exe)
        if built.returncode != 0:
            raise RuntimeError(f"panic fixture compile: {(built.stdout + built.stderr)[-3000:]}")
        ran = run([exe], timeout=60)
        output = (ran.stdout + ran.stderr).replace("\r", "")
        if ran.returncode == 0 or "om79-panic-marker" not in output:
            raise RuntimeError(f"panic path returned {ran.returncode}: {output[-1500:]}")
    except RuntimeError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    report = {
        "source": str(source),
        "dependency_markers": dependencies,
        "panic": {"status": ran.returncode, "message_observed": True},
        "scope": "one Windows current-source C fixture; source markers are not a linked-symbol audit",
        "unfinished": [
            "embedded fides_call longjmp restoration across nested calls",
            "per-target linked unwinding-symbol audit",
            "feature selection of unused panic mechanisms",
            "cross-target panic matrix",
        ],
    }
    (work / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("om79 panic dependencies: PASS (smoke/dependency evidence only; no feature-selection claim)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

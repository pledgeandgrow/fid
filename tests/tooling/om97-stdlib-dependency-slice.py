#!/usr/bin/env python3
"""OM97: stdlib import-closure inventory plus one generated/binary size slice."""
import argparse
import json
from pathlib import Path
import re
import sys

from om_c_fixture import ROOT, compile_c, generate, pe_text

USE = re.compile(r"(?m)^use\s+([A-Za-z_][A-Za-z0-9_]*)\s*;")


def graph():
    modules = {}
    for path in sorted((ROOT / "stdlib").glob("*.fd")):
        text = path.read_text(encoding="utf-8")
        modules[path.stem] = {
            "path": str(path.relative_to(ROOT)),
            "bytes": path.stat().st_size,
            "imports": sorted(set(USE.findall(text))),
        }
    return modules


def closure(modules, root):
    seen = set()
    pending = [root]
    while pending:
        name = pending.pop()
        if name in seen or name not in modules:
            continue
        seen.add(name)
        pending.extend(modules[name]["imports"])
    return seen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--zig", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--c", help="reuse a current-source fixture instead of generating one")
    parser.add_argument("--binary", help="reuse a Windows binary corresponding to --c")
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    zig = Path(args.zig).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    modules = graph()
    selected = {}
    missing = set()
    for root in ("args", "csv", "encoding", "json", "math", "vec"):
        names = closure(modules, root)
        missing.update(name for name in modules.get(root, {"imports": []})["imports"] if name not in modules)
        selected[root] = {
            "module_count": len(names),
            "source_bytes": sum(modules[name]["bytes"] for name in names),
            "modules": sorted(names),
        }
    largest = sorted(
        ((root, len(closure(modules, root))) for root in modules),
        key=lambda row: (-row[1], row[0]),
    )[:20]
    try:
        if args.c:
            source = Path(args.c).resolve()
        else:
            source, _, _ = generate(fid, work, "default")
        if args.binary:
            binary = Path(args.binary).resolve()
        else:
            binary = work / "slice.exe"
            built = compile_c(zig, source, binary)
            if built.returncode != 0:
                raise RuntimeError(f"size-slice compile: {(built.stdout + built.stderr)[-3000:]}")
        c_data = source.read_bytes()
        text_size = pe_text(binary)
    except (RuntimeError, OSError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    report = {
        "module_count": len(modules),
        "import_edge_count": sum(len(row["imports"]) for row in modules.values()),
        "selected_closures": selected,
        "largest_import_closures": [{"root": root, "module_count": count} for root, count in largest],
        "missing_import_targets": sorted(missing),
        "size_slice": {
            "source": str(source),
            "c_lines": len(c_data.decode("utf-8").splitlines()),
            "c_bytes": len(c_data),
            "binary": str(binary),
            "binary_bytes": binary.stat().st_size,
            "pe_text": text_size,
        },
        "scope": "dependency and absolute-size baseline only; no before/after improvement is claimed",
        "unfinished": [
            "factor leaf stdlib facilities away from unrelated subsystems",
            "compare the same dependency closures and binary sizes before/after such a refactor",
            "run public stdlib behavior gates after modularization",
        ],
    }
    (work / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"om97 stdlib dependency/size slice: PASS; {len(modules)} modules, {report['import_edge_count']} edges, C {report['size_slice']['c_bytes']} bytes, PE .text {text_size['raw_bytes']} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

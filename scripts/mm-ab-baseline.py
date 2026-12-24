#!/usr/bin/env python3
"""Measure MM representation choices at the three roadmap scales.

    python3 scripts/mm-ab-baseline.py --fid release/fid.exe

Strings/types/numeric IDs/in-place folding use dump-c; arenas use native emission
so their register-allocation windows actually execute. Serialization performs a
cold warmup then measures a warm borrowed/copying cache replay. The default
inputs are hello, a generated 100,000-line program and compiler/main.fd.
Windows memory is peak commit charge (PeakPagefileUsage), not RSS; other systems
report ru_maxrss.
Artifacts belong under build/ and are diagnostic, not roadmap evidence until the
same current-tree compiler has passed the correctness and self-host gates.
"""
import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("mm_baseline", ROOT / "scripts" / "mm-baseline.py")
mm = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mm)

MECHANISMS = {
    "strings": "FID_STR_INTERN",
    "types": "FID_TYPE_INTERN",
    "arenas": "FID_FN_ARENA",
    "ir-ids": "FID_IR_FN_IDS",
    "inplace": "FID_IROPT_INPLACE",
    "serialization": "FID_IRCACHE_BORROW",
}


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--fid", default="release/fid.exe" if os.name == "nt" else "release/fid")
    p.add_argument("--out", default="build/mm-ab-baseline")
    p.add_argument("--lines", type=int, default=100000)
    p.add_argument("--only", choices=sorted(MECHANISMS), action="append")
    p.add_argument("--scales", choices=["hello", "generated", "compiler"], action="append")
    return p.parse_args()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def environment(name, enabled, cache_path=None):
    env = mm.base_env({
        "FIDES_NO_CACHE": "1",
        "FID_IMPCACHE": "off",
        "FID_IRCACHE": "off",
        "FID_STR_INTERN": "0",
        "FID_STR_INTERN_STATS": "0",
        "FID_TYPE_INTERN": "0",
        "FID_FN_ARENA": "0",
        "FID_IR_FN_IDS": "0",
        "FID_IROPT_INPLACE": "0",
        "FID_IRCACHE_BORROW": "0",
    })
    env[MECHANISMS[name]] = "1" if enabled else "0"
    if name == "inplace":
        env["FID_C_IROPT"] = "1"
    if name == "serialization":
        env.pop("FIDES_NO_CACHE", None)
        env["FID_IRCACHE"] = mm.qpath(cache_path)
        env["FID_IRCACHE_STATS"] = "1"
    if os.name == "nt":
        env["OS"] = "Windows_NT"
    return env


def main():
    args = parse_args()
    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.is_file():
        raise SystemExit(f"fid not found: {fid}")
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)
    (out / "outputs").mkdir(exist_ok=True)
    mechanisms = args.only or list(MECHANISMS)
    scales = args.scales or ["hello", "generated", "compiler"]

    if "generated" in scales:
        mm.run_generator(args.lines, out / "gen")
    sources = {
        "hello": "tests/bootstrap/hello.fd",
        "generated": mm.source_arg(out / "gen" / "prog.fd"),
        "compiler": "compiler/main.fd",
    }
    rows = []
    for mechanism in mechanisms:
        for scale in scales:
            pair = {}
            for enabled in (False, True):
                mode = "on" if enabled else "off"
                name = f"{mechanism}-{scale}-{mode}"
                suffix = (".exe" if os.name == "nt" else "") if mechanism == "arenas" else ".c"
                output_path = out / "outputs" / f"{name}{suffix}"
                log_path = out / "logs" / f"{name}.log"
                cache_path = out / "outputs" / f"{name}.ircache"
                if output_path.exists():
                    output_path.unlink()
                env = environment(mechanism, enabled, cache_path)
                warmup_rc = None
                warmup_sha256 = None
                if mechanism == "serialization":
                    cold_output = out / "outputs" / f"{name}-cold.c"
                    cold_log = out / "logs" / f"{name}-cold.log"
                    for stale in (cache_path, cold_output):
                        if stale.exists():
                            stale.unlink()
                    cold_cmd = [mm.qpath(fid), "dump-c", sources[scale], "--time"]
                    warmup_rc, _, _ = mm.measure(cold_cmd, cold_log, env, cold_output)
                    warmup_sha256 = sha256(cold_output) if cold_output.is_file() else None
                if mechanism == "arenas":
                    cmd = [mm.qpath(fid), "emit", sources[scale], "--time"]
                    if os.name == "nt":
                        cmd.append("--nat")
                    else:
                        cmd += ["--target", "x86_64-linux"]
                    cmd += ["-o", mm.qpath(output_path)]
                    rc, wall_ms, peak_kb = mm.measure(cmd, log_path, env)
                else:
                    cmd = [mm.qpath(fid), "dump-c", sources[scale], "--time"]
                    rc, wall_ms, peak_kb = mm.measure(cmd, log_path, env, output_path)
                arena_windows = None
                if mechanism == "arenas" and log_path.is_file():
                    match = re.search(r"fn arenas: ([0-9]+) windows", log_path.read_text(encoding="utf-8", errors="replace"))
                    arena_windows = int(match.group(1)) if match else 0
                cache_hits = None
                if mechanism == "serialization" and log_path.is_file():
                    match = re.search(r"^\[ircache\] ([0-9]+) hits,", log_path.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)
                    cache_hits = int(match.group(1)) if match else 0
                row = {
                    "mechanism": mechanism,
                    "scale": scale,
                    "mode": mode,
                    "returncode": rc,
                    "wall_ms": round(wall_ms, 1),
                    "peak_kib": peak_kb,
                    "arena_windows": arena_windows,
                    "cache_hits": cache_hits,
                    "warmup_returncode": warmup_rc,
                    "warmup_sha256": warmup_sha256,
                    "output_path": str(output_path.relative_to(ROOT)).replace("\\", "/"),
                    "output_bytes": output_path.stat().st_size if output_path.is_file() else None,
                    "output_sha256": sha256(output_path) if output_path.is_file() else None,
                }
                rows.append(row)
                pair[mode] = row
                extra = f" windows={arena_windows}" if arena_windows is not None else ""
                extra += f" hits={cache_hits}" if cache_hits is not None else ""
                print(f"{name}: rc={rc} wall={wall_ms / 1000:.2f}s peak={peak_kb / 1024:.1f}MiB{extra}", flush=True)
            pair["identical"] = bool(
                pair["off"]["output_sha256"] is not None
                and pair["off"]["output_sha256"] == pair["on"]["output_sha256"]
            )

    metric = "Windows peak commit charge" if os.name == "nt" else "peak resident set (ru_maxrss)"
    report = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "fid": mm.qpath(fid),
        "fid_sha256": sha256(fid),
        "metric": metric,
        "generated_lines": args.lines,
        "rows": rows,
    }
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# MM representation A/B baseline",
        "",
        f"Compiler: `{mm.relpath(fid)}`  ",
        f"Compiler SHA256: `{report['fid_sha256']}`  ",
        f"Memory: **{metric}**. One measured process per row.  ",
        "Strings/types/numeric IDs/in-place folding use `dump-c`; arenas use native `emit` and must report active windows.",
        "Serialization measures warm replay after a cold warmup and must report cache hits and cold/warm byte parity.",
        "",
        "| Mechanism | Scale | Mode | Wall s | Peak MiB | Output bytes | Arena windows | Cache hits |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['mechanism']} | {row['scale']} | {row['mode']} | "
            f"{row['wall_ms'] / 1000:.2f} | {row['peak_kib'] / 1024:.1f} | {row['output_bytes']} | "
            f"{row['arena_windows'] if row['arena_windows'] is not None else '-'} | "
            f"{row['cache_hits'] if row['cache_hits'] is not None else '-'} |"
        )
    lines += ["", "| Mechanism | Scale | Byte-identical on/off |", "|---|---|:---:|"]
    bad = False
    for mechanism in mechanisms:
        for scale in scales:
            pair = [r for r in rows if r["mechanism"] == mechanism and r["scale"] == scale]
            same = len(pair) == 2 and pair[0]["output_sha256"] == pair[1]["output_sha256"] is not None
            good = len(pair) == 2 and all(r["returncode"] == 0 for r in pair) and same
            if mechanism == "arenas" and len(pair) == 2:
                good = good and pair[0]["arena_windows"] == 0 and pair[1]["arena_windows"] > 0
            if mechanism == "serialization" and len(pair) == 2:
                good = good and all(
                    r["warmup_returncode"] == 0 and r["cache_hits"] is not None
                    and r["cache_hits"] > 0 and r["warmup_sha256"] is not None
                    and r["warmup_sha256"] == r["output_sha256"]
                    for r in pair
                )
            bad = bad or not good
            lines.append(f"| {mechanism} | {scale} | {'yes' if same else 'NO'} |")
    lines += [
        "",
        "These are measurements, not automatic proof of a roadmap memory improvement.",
        "Use repeated runs and the blocking correctness/self-host gates before changing MM status.",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote {mm.relpath(out / 'report.md')}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

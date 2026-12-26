#!/usr/bin/env python3
"""OM196: total and per-pass compiler peak-memory budgets.

For a baseline compile and each requested pass with that pass disabled, run
bench/peakmem.py --commit.  On Windows this is peak commit charge; elsewhere
it is peak resident memory.  The per-pass number is an on/off *attribution*,
not a literal allocator high-water mark inside the pass: disabling one pass
can change later passes too.

The total and every attribution run have an 8 GiB default hard cap.  A pass
that adds more than 25% (and at least 64 MiB) to the all-on peak fails.  With
--baseline, total peaks more than 25% above the earlier run also fail.

Example (the full compiler, cold C mid-end, resumable):
  python3 scripts/end_om196_memory.py --fid release/fid-dev \
    --program compiler/main.fd --command dump-c --out build/om196 --resume

Use --passes fold,dce for a quick smoke.  Results are JSON and TSV; --resume
skips rows already recorded for the identical compiler hash and configuration.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def discover_passes(root: Path = ROOT) -> list[str]:
    text = "\n".join((root / "compiler" / name).read_text(encoding="utf-8", errors="replace")
                     for name in ("iropt.fd", "iropt_me.fd"))
    found = set(re.findall(r'(?:iro_pass_on|ime_on)\("([a-zA-Z0-9_-]+)"\)', text))
    found.update(re.findall(r'out\.push\("([a-zA-Z0-9_-]+)"\)', text))
    return sorted(found - {"all", "irocache"})


def configuration(args: argparse.Namespace, fid: Path) -> dict:
    return {
        "schema": "fides-om196-memory/1",
        "fid": str(fid),
        "fid_sha256": sha256(fid),
        "program": str(args.program),
        "program_sha256": sha256((ROOT / args.program).resolve()),
        "command": args.command,
        "target": args.target,
        "passes": args.passes,
        "cap_mb": args.cap_mb,
        "limit_pct": args.limit_pct,
        "floor_mb": args.floor_mb,
    }


def measure(fid: Path, args: argparse.Namespace, out: Path, name: str,
            disabled: str | None) -> dict:
    env = dict(os.environ, FIDES_NO_CACHE="1", FID_C_IROPT="1")
    env.pop("FID_IROPT_OFF", None)
    if disabled:
        env["FID_IROPT_OFF"] = disabled
    if args.command == "dump-c":
        cmd = [str(fid), "dump-c", args.program]
    else:
        exe = out / f"{name}.exe" if os.name == "nt" else out / name
        cmd = [str(fid), "emit", args.program, "-o", str(exe)]
        if args.target:
            cmd += ["--target", args.target]
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    proc = subprocess.run([sys.executable, str(ROOT / "bench/peakmem.py"), "--commit", *cmd],
                          cwd=ROOT, env=env, text=True, capture_output=True)
    try:
        kb_s, ms_s, rc_s = proc.stdout.strip().split()
        result = {"peak_kb": int(kb_s), "wall_ms": float(ms_s), "exit_code": int(rc_s)}
    except (ValueError, AttributeError):
        result = {"peak_kb": -1, "wall_ms": 0.0, "exit_code": 125}
    result.update({"started_utc": started, "stderr": proc.stderr[-2000:],
                   "runner_exit_code": proc.returncode, "disabled": disabled})
    return result


def failures(config: dict, rows: list[dict], previous: dict | None = None) -> list[str]:
    bad: list[str] = []
    cap_kb = int(config["cap_mb"] * 1024)
    floor_kb = int(config["floor_mb"] * 1024)
    limit = float(config["limit_pct"])
    prior_rows = {r["pass"]: r for r in (previous or {}).get("rows", [])}
    if not rows or rows[0].get("pass") != "base":
        return ["missing all-on base row"]
    base = rows[0].get("on", {})
    if base.get("exit_code") != 0 or base.get("peak_kb", -1) < 0:
        bad.append("all-on compile failed or has no peak measurement")
    elif base["peak_kb"] > cap_kb:
        bad.append(f"all-on peak {base['peak_kb'] / 1024:.1f} MiB exceeds {config['cap_mb']} MiB")
    expected = ["base", *config["passes"]]
    names = [r.get("pass") for r in rows]
    for name in expected:
        if name not in names:
            bad.append(f"missing {name} measurement")
    for row in rows:
        name = row.get("pass", "?")
        on, off = row.get("on", {}), row.get("off")
        for label, result in (("on", on), ("off", off)):
            if result is None:
                continue
            if result.get("exit_code") != 0 or result.get("peak_kb", -1) < 0:
                bad.append(f"{name} {label} compile failed or has no peak measurement")
            elif result["peak_kb"] > cap_kb:
                bad.append(f"{name} {label} peak {result['peak_kb'] / 1024:.1f} MiB exceeds {config['cap_mb']} MiB")
        if name != "base" and on and off and on.get("peak_kb", -1) >= 0 and off.get("peak_kb", -1) >= 0:
            delta = on["peak_kb"] - off["peak_kb"]
            allowed = max(floor_kb, off["peak_kb"] * limit / 100.0)
            if delta > allowed:
                bad.append(f"{name} adds {delta / 1024:.1f} MiB ({delta * 100.0 / max(1, off['peak_kb']):.1f}%, "
                           f"over {limit:g}%/{config['floor_mb']} MiB floor)")
        if name in prior_rows and on and prior_rows[name].get("on", {}).get("peak_kb", 0) > 0:
            before = prior_rows[name]["on"]["peak_kb"]
            now = on.get("peak_kb", -1)
            if now >= 0 and now - before > max(floor_kb, before * limit / 100.0):
                bad.append(f"{name} total peak grew {before / 1024:.1f} -> {now / 1024:.1f} MiB "
                           f"(over {limit:g}%/{config['floor_mb']} MiB floor)")
    return bad


def write_outputs(out: Path, config: dict, rows: list[dict], bad: list[str]) -> None:
    payload = dict(config)
    payload.update({"updated_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "rows": rows,
                    "attribution": "whole-process peak with pass on minus whole-process peak with pass off; not an in-pass allocator high-water mark",
                    "failures": bad})
    (out / "results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = ["pass\ton_peak_kb\toff_peak_kb\tdelta_kb\ton_wall_ms\toff_wall_ms\ton_rc\toff_rc"]
    for row in rows:
        on, off = row["on"], row.get("off")
        lines.append("\t".join(map(str, [row["pass"], on.get("peak_kb", -1),
            off.get("peak_kb", "-") if off else "-",
            on.get("peak_kb", 0) - off.get("peak_kb", 0) if off else "-",
            on.get("wall_ms", 0), off.get("wall_ms", 0) if off else "-",
            on.get("exit_code", 125), off.get("exit_code", "-") if off else "-"])))
    (out / "results.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    lines = ["# OM196 compiler peak memory", "",
             "On/off deltas are whole-process attribution, not literal in-pass allocator high-water marks.", "",
             "| Pass | All-on MiB | Pass-off MiB | Attributed MiB |", "|---|---:|---:|---:|"]
    for row in rows:
        on, off = row["on"], row.get("off")
        lines.append(f"| {row['pass']} | {on.get('peak_kb', -1) / 1024:.1f} | "
                     f"{off['peak_kb'] / 1024:.1f} | {(on['peak_kb'] - off['peak_kb']) / 1024:+.1f} |" if off else
                     f"| base | {on.get('peak_kb', -1) / 1024:.1f} | - | - |")
    lines += ["", f"Hard-budget failures: **{len(bad)}**.", ""] + [f"- {x}" for x in bad]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fid", default="release/fid.exe")
    ap.add_argument("--program", default="compiler/main.fd")
    ap.add_argument("--command", choices=("dump-c", "emit"), default="dump-c")
    ap.add_argument("--target")
    ap.add_argument("--passes", help="comma list; default: source-discovered mid-end passes")
    ap.add_argument("--out", default="build/om196")
    ap.add_argument("--cap-mb", type=float, default=8192)
    ap.add_argument("--limit-pct", type=float, default=25)
    ap.add_argument("--floor-mb", type=float, default=64)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--baseline", type=Path, help="earlier results.json for total-peak regression checks")
    ap.add_argument("--check-only", action="store_true", help="re-evaluate existing results without compiling")
    args = ap.parse_args()
    fid = (ROOT / args.fid).resolve()
    if not fid.is_file():
        ap.error(f"no compiler at {fid}")
    if not (ROOT / args.program).is_file():
        ap.error(f"no program at {args.program}")
    discovered = discover_passes()
    args.passes = discovered if args.passes is None else [p.strip() for p in args.passes.split(",") if p.strip()]
    unknown = sorted(set(args.passes) - set(discovered))
    if unknown:
        ap.error("unknown pass(es): " + ",".join(unknown))
    if not args.passes:
        ap.error("no passes discovered")
    out = (ROOT / args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    config = configuration(args, fid)
    rows: list[dict] = []
    if args.resume or args.check_only:
        try:
            old = json.loads((out / "results.json").read_text(encoding="utf-8"))
            comparable = {k: v for k, v in old.items() if k in config}
            if comparable == config:
                rows = old.get("rows", [])
            elif args.check_only:
                ap.error("existing results are for a different configuration")
        except (OSError, ValueError):
            if args.check_only:
                ap.error("no readable existing results.json")
    if not args.check_only:
        if not rows or rows[0].get("pass") != "base":
            rows = [{"pass": "base", "on": measure(fid, args, out, "base", None), "off": None}]
            write_outputs(out, config, rows, ["measurement in progress"])
        done = {r.get("pass") for r in rows}
        for name in args.passes:
            if name in done:
                print(f"OM196 resume {name}", flush=True)
                continue
            print(f"OM196 {name}: all on / {name} off", flush=True)
            rows.append({"pass": name, "on": measure(fid, args, out, name + "-on", None),
                         "off": measure(fid, args, out, name + "-off", name)})
            write_outputs(out, config, rows, ["measurement in progress"])
    previous = None
    if args.baseline:
        previous = json.loads(args.baseline.read_text(encoding="utf-8"))
    bad = failures(config, rows, previous)
    write_outputs(out, config, rows, bad)
    for row in rows:
        off = row.get("off")
        delta = f"{(row['on']['peak_kb'] - off['peak_kb']) / 1024:+.1f}" if off else "-"
        print(f"{row['pass']:24} on {row['on'].get('peak_kb', -1) / 1024:8.1f} MiB; delta {delta:>8} MiB")
    for error in bad:
        print("FAIL " + error)
    print(f"end-om196-memory: {len(rows)} rows, {len(bad)} hard-budget failure(s); {out / 'results.json'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

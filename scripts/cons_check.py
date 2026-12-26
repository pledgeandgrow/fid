#!/usr/bin/env python3
"""CN100: recompute the end-roadmap weakness indicators, with no silent skips.

Every line is OK or OPEN. Missing CI runs, artifacts, tools, result rows or
local binaries are OPEN, never a successful skip. JSON and Markdown reports
are written even when checks fail. Live CI uses gh and GITHUB_TOKEN; --ci-json
is an explicit offline fixture/replay input, not live evidence.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ("README.md", "INDEX.md", "AGENTS.md", "docs/reference/changelog.md",
        "docs/reference/status.md", "docs/reference/selfhost.md",
        "docs/reference/quickstart.md", "docs/reference/releases.md")


@dataclass
class Check:
    goal: str
    ok: bool
    detail: str
    evidence: dict


def bash() -> str:
    if os.environ.get("BASH_EXE"):
        return os.environ["BASH_EXE"]
    if os.name == "nt":
        candidate = Path(r"C:\Program Files\Git\bin\bash.exe")
        if candidate.is_file():
            return str(candidate)
    return shutil.which("bash") or "bash"


def command(cmd: list[str], timeout: int, env: dict | None = None) -> dict:
    started = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return {"command": cmd, "exit_code": p.returncode, "stdout": p.stdout[-10000:],
                "stderr": p.stderr[-10000:], "wall_ms": round((time.perf_counter() - started) * 1000, 1)}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": cmd, "exit_code": 125, "stdout": "", "stderr": str(exc),
                "wall_ms": round((time.perf_counter() - started) * 1000, 1)}


def ci_checks(data: dict, root: Path, commit: str) -> list[Check]:
    expected = sorted(p.name for p in (root / ".github/workflows").glob("*.yml"))
    expected += sorted(p.name for p in (root / ".github/workflows").glob("*.yaml"))
    runs = data.get("workflow_runs")
    if not isinstance(runs, list):
        return [Check("CN3", False, "CI response has no workflow_runs list", {"response": data})]
    latest = {}
    for run in runs:
        if run.get("head_sha") != commit:
            continue
        path = str(run.get("path", ""))
        name = Path(path).name
        if name and name not in latest:
            latest[name] = run
    checks = []
    for name in expected:
        run = latest.get(name)
        if run is None:
            checks.append(Check("CN3/" + name, False, f"no run on {commit}", {"commit": commit}))
            continue
        ok = run.get("status") == "completed" and run.get("conclusion") == "success"
        checks.append(Check("CN3/" + name, ok,
            f"{run.get('status')}/{run.get('conclusion')}; run {run.get('id')} {run.get('html_url', '')}",
            {"id": run.get("id"), "head_sha": run.get("head_sha"), "status": run.get("status"),
             "conclusion": run.get("conclusion"), "event": run.get("event")}))
    return checks


RESULT_HEAD = re.compile(r"^=== Results \((normal|expected-fail)\) ===\s*$", re.M)
RESULT_ROW = re.compile(r"^(Interpreter|C Codegen|PE Emitter):\s*(\d+)/(\d+)", re.M)


def suite_counts(path: Path, required=("normal", "expected-fail")) -> tuple[dict, list[str]]:
    text = path.read_text(encoding="utf-8", errors="replace").replace("\r", "")
    sections = {}
    matches = list(RESULT_HEAD.finditer(text))
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[match.end():end]
        sections[match.group(1)] = {m.group(1): (int(m.group(2)), int(m.group(3)))
                                    for m in RESULT_ROW.finditer(body)}
    errors = []
    for section in required:
        for backend in ("Interpreter", "C Codegen", "PE Emitter"):
            if backend not in sections.get(section, {}):
                errors.append(f"missing {section}/{backend}")
    return sections, errors


def suite_checks(root: Path) -> list[Check]:
    normals = sorted(root.rglob("normal.txt")) if root.is_dir() else []
    if not normals:
        return [Check("CN4", False, f"no suite normal.txt under {root}", {"root": str(root)})]
    checks = []
    for normal in normals:
        fail = normal.with_name("fail.txt")
        if not fail.is_file():
            checks.append(Check("CN4/" + normal.parent.name, False, "missing expected-fail fail.txt", {}))
            continue
        try:
            a, ae = suite_counts(normal, required=("normal",))
            b, be = suite_counts(fail, required=("expected-fail",))
        except OSError as exc:
            checks.append(Check("CN4/" + normal.parent.name, False, str(exc), {}))
            continue
        combined = {"normal": a.get("normal", {}), "expected-fail": b.get("expected-fail", {})}
        errors = ae + be
        bad = [f"{section}/{backend} {passed}/{total}" for section, rows in combined.items()
               for backend, (passed, total) in rows.items() if passed != total]
        label = normal.parent.name
        checks.append(Check("CN4/" + label, not errors and not bad,
            "; ".join(errors + bad) if errors or bad else
            "; ".join(f"{s}/{b} {v[0]}/{v[1]}" for s, rows in combined.items() for b, v in rows.items()),
            {"normal": str(normal), "fail": str(fail), "counts": combined}))
    if len(normals) < 2:
        checks.append(Check("CN4/platforms", False,
                            f"only {len(normals)} platform result set(s), need Linux and Windows", {}))
    return checks


def benchmark_checks(root: Path) -> list[Check]:
    checks = []
    for suite in ("core", "game", "work"):
        path = root / f"compare-{suite}.json"
        if not path.is_file():
            checks.append(Check("CN21/" + suite, False, f"missing live comparison {path.name}", {}))
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            checks.append(Check("CN21/" + suite, False, str(exc), {}))
            continue
        cells = data.get("cells") or []
        ratios = [{"benchmark": c.get("bench"), "language": c.get("lang"),
                   "ratio": c["head_s"] / c["base_s"], "change_pct": c.get("change_pct"),
                   "verdict": c.get("verdict")}
                  for c in cells if c.get("base_s") and c.get("head_s")]
        ok = bool(cells) and data.get("failures") == 0 and bool(ratios)
        detail = f"{len(cells)} cells, {len(ratios)} base/head ratios, {data.get('failures', '?')} failures"
        checks.append(Check("CN21/" + suite, ok, detail,
                            {"path": str(path), "base": data.get("base"), "head": data.get("head"),
                             "ratios": ratios}))
    return checks


def placeholder_checks(root: Path) -> list[Check]:
    hits = []
    pattern = re.compile(r"@@[A-Z][A-Z0-9_]*@@")
    for name in DOCS:
        path = root / name
        if not path.is_file():
            hits.append(f"{name}: missing")
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{name}:{lineno}: {line.strip()}")
    return [Check("CN5/placeholders", not hits, f"{len(hits)} placeholder/missing-document finding(s)",
                  {"hits": hits})]


def markdown(checks: list[Check], metadata: dict) -> str:
    open_count = sum(not c.ok for c in checks)
    lines = ["# Consistency check (CN100)", "",
             f"Generated: `{metadata['generated_utc']}`; commit `{metadata['commit']}`; source: {metadata['evidence_source']}.", "",
             "OPEN includes missing evidence and unavailable tools. No check is silently skipped.", "",
             f"**{open_count} open / {len(checks)} checks.**", "",
             "| Goal / indicator | Verdict | Live detail |", "|---|---|---|"]
    for c in checks:
        detail = c.detail.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {c.goal} | {'OK' if c.ok else 'OPEN'} | {detail} |")
    lines += ["", "## Benchmark ratios", ""]
    for c in checks:
        ratios = c.evidence.get("ratios") if c.evidence else None
        if not ratios:
            continue
        lines += ["", f"### {c.goal}", "", "Head / base runtime; the comparison's noise-aware gate owns the verdict.", "",
                  "| Benchmark | Language | Ratio | Change | Verdict |", "|---|---|---:|---:|---|"]
        for r in ratios:
            lines.append(f"| {r['benchmark']} | {r['language']} | {r['ratio']:.3f} | {r['change_pct']:+.1f}% | {r['verdict']} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fid", default="release/fid.exe" if os.name == "nt" else "release/fid")
    ap.add_argument("--release-fid", default=None)
    ap.add_argument("--out", default="build/cons-check")
    ap.add_argument("--ci-json", type=Path)
    ap.add_argument("--benchmark-dir", type=Path, default=ROOT / "build/cons-check/benchmarks")
    ap.add_argument("--suite-dir", type=Path, default=ROOT / "build/cons-check/suite")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()
    out = (ROOT / args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fid = (ROOT / args.fid).resolve()
    release_fid = (ROOT / (args.release_fid or args.fid)).resolve()
    commit_p = command(["git", "rev-parse", "HEAD"], 30)
    commit = commit_p["stdout"].strip()
    if commit_p["exit_code"] or not re.fullmatch(r"[0-9a-f]{40}", commit):
        commit = "unknown"
    checks: list[Check] = []

    if args.ci_json:
        try:
            ci_data = json.loads(args.ci_json.read_text(encoding="utf-8"))
            checks += ci_checks(ci_data, ROOT, commit)
        except (OSError, ValueError) as exc:
            checks.append(Check("CN3", False, f"cannot read CI fixture: {exc}", {}))
        evidence_source = f"CI fixture {args.ci_json} (not live)"
    else:
        repo = os.environ.get("GITHUB_REPOSITORY")
        if not repo:
            p = command(["git", "config", "--get", "remote.origin.url"], 30)
            match = re.search(r"github\.com[:/]([^/]+/[^/.]+)", p["stdout"])
            repo = match.group(1) if match else None
        if not repo or not shutil.which("gh"):
            checks.append(Check("CN3", False, "live CI needs GITHUB_REPOSITORY/origin and gh", {}))
        else:
            p = command(["gh", "api", f"repos/{repo}/actions/runs?head_sha={commit}&per_page=100"], 120)
            try:
                ci_data = json.loads(p["stdout"]) if p["exit_code"] == 0 else {}
            except ValueError:
                ci_data = {}
            if not ci_data:
                checks.append(Check("CN3", False, f"gh api failed: {p['stderr']}", p))
            else:
                checks += ci_checks(ci_data, ROOT, commit)
        evidence_source = "live GitHub API and local commands"

    if not release_fid.is_file():
        checks.append(Check("CN5/release-fresh", False, f"missing {release_fid}", {}))
    else:
        p = command([bash(), "scripts/release-fresh.sh", str(release_fid)], args.timeout)
        checks.append(Check("CN5/release-fresh", p["exit_code"] == 0,
                            (p["stdout"] + p["stderr"]).strip().splitlines()[-1] if p["stdout"] or p["stderr"] else "no output", p))
    seed = ROOT / ("release/stage0/fid.exe" if os.name == "nt" else "release/stage0/fid")
    if not seed.is_file():
        checks.append(Check("CN1/stage0", False, f"missing {seed}", {}))
    else:
        p = command([bash(), "scripts/stage0-check.sh"], args.timeout)
        checks.append(Check("CN1/stage0", p["exit_code"] == 0,
                            (p["stdout"] + p["stderr"]).strip().splitlines()[-1] if p["stdout"] or p["stderr"] else "no output", p))
    if not fid.is_file():
        checks += [Check("run-stderr", False, f"missing {fid}", {}), Check("D9/hello-cold", False, f"missing {fid}", {})]
    else:
        p = command([str(fid), "run", "tests/bootstrap/hello.fd"], args.timeout)
        expected = "Hello, Fides!50y is big"
        stdout = p["stdout"].replace("\r", "").strip()
        ok = p["exit_code"] == 0 and stdout == expected and not p["stderr"]
        checks.append(Check("run-stderr", ok,
                            f"exit {p['exit_code']}, stdout {len(stdout)} bytes, stderr {len(p['stderr'])} bytes", p))
        env = dict(os.environ, FIDES_NO_CACHE="1")
        exe = out / ("hello.exe" if os.name == "nt" else "hello")
        p = command([str(fid), "emit", "tests/bootstrap/hello.fd", "--time", "-o", str(exe)], args.timeout, env)
        totals = re.findall(r"^\[time\] total:\s*(\d+) ms", p["stdout"] + p["stderr"], re.M)
        cold_ms = int(totals[-1]) if totals else round(p["wall_ms"])
        ok = p["exit_code"] == 0 and cold_ms < 500
        p["cold_ms"] = cold_ms
        checks.append(Check("D9/hello-cold", ok,
                            f"exit {p['exit_code']}, cold {cold_ms} ms (goal < 500 ms)", p))
    checks += benchmark_checks(args.benchmark_dir)
    checks += suite_checks(args.suite_dir)
    checks += placeholder_checks(ROOT)

    metadata = {"generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "commit": commit,
                "host": platform.platform(), "evidence_source": evidence_source}
    open_count = sum(not c.ok for c in checks)
    payload = {"schema": "fides-cons-check/1", **metadata, "open": open_count,
               "checks": [asdict(c) for c in checks]}
    (out / "results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (out / "report.md").write_text(markdown(checks, metadata), encoding="utf-8")
    for c in checks:
        print(f"{'OK  ' if c.ok else 'OPEN'} {c.goal}: {c.detail}")
    print(f"cons-check: {open_count} open / {len(checks)} checks; report {out / 'report.md'}")
    return 1 if open_count else 0


if __name__ == "__main__":
    sys.exit(main())

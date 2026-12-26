#!/usr/bin/env python3
"""CN20: preflight and time-box a clean release-compiler fuzz campaign.

The default run lasts 86400 seconds *after* preflight. It repeatedly drives the
Fides tools/fuzz_nightly executable on the interpreter, C and native lanes (and
the checked allocator where the nightly selects it), plus scripts/fuzz/fuzz_ir.sh.
Every round has its own seed and artifact directory. A finding stops the run.

    python3 scripts/fuzz/cn20_release.py --fid release/fid.exe \
        --out build/fuzz/cn20-release-YYYYMMDD

A shorter --duration is useful only as a smoke test and can never set
cn20_complete. No run is resumed into a non-empty output directory: evidence
from two compilers or campaigns cannot be mixed accidentally.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
DAY = 86400


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as out:
        for block in iter(lambda: out.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def absolute(path: str) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def campaign_verdict(duration: int, elapsed: float, rounds: int,
                     findings: list[str], aborted: bool = False) -> tuple[bool, str]:
    """Only an uninterrupted, finding-free, full-length campaign can close CN20."""
    if aborted:
        return False, "ABORTED: CN20 remains OPEN"
    if findings:
        return False, "FINDINGS: CN20 remains OPEN; reduce and file every kept repro"
    if duration < DAY:
        return False, "SMOKE ONLY: CN20 remains OPEN; a full run requires 86400 seconds"
    if elapsed < duration:
        return False, "INCOMPLETE: CN20 remains OPEN; the elapsed-time gate was not met"
    if rounds < 1:
        return False, "INCOMPLETE: CN20 remains OPEN; no complete fuzz round"
    return True, "CLEAN 24-HOUR RUN: review artifacts, keep the corpus, and update CN20"


def target_for_host() -> str:
    if os.name == "nt":
        return "x86_64-windows"
    machine = platform.machine().lower()
    if machine in ("aarch64", "arm64"):
        return "aarch64-linux"
    if machine == "riscv64":
        return "riscv64-linux"
    return "x86_64-linux"


def bash() -> str:
    if os.name == "nt":
        candidate = Path(r"C:\Program Files\Git\bin\bash.exe")
        if candidate.is_file():
            return str(candidate)
    return shutil.which("bash") or "bash"


class Driver:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.fid = absolute(args.fid)
        self.out = absolute(args.out)
        self.env = dict(os.environ)
        self.env.setdefault("CC", "zig cc")
        self.env["PYTHONUTF8"] = "1"
        self.started = utc_now()
        self.findings: list[str] = []

    def log_command(self, name: str, command: list[str], timeout: int,
                    env: dict[str, str] | None = None) -> int:
        log = self.out / f"{name}.log"
        command = [str(x) for x in command]
        wrapped = [sys.executable, str(ROOT / "scripts/timeout.py"), f"{max(1, timeout)}s", *command]
        with log.open("w", encoding="utf-8") as out:
            out.write("command: " + json.dumps(command) + "\n")
            out.flush()
            try:
                proc = subprocess.run(wrapped, cwd=ROOT, env=env or self.env,
                                      stdout=out, stderr=subprocess.STDOUT)
                return proc.returncode
            except OSError as exc:
                out.write(f"driver could not start command: {exc}\n")
                return 125

    def require(self, name: str, command: list[str], timeout: int = 900,
                env: dict[str, str] | None = None) -> None:
        rc = self.log_command(name, command, timeout, env)
        if rc != 0:
            raise RuntimeError(f"preflight {name} failed with exit {rc}; see {self.out / (name + '.log')}")

    def preflight(self) -> dict:
        if not self.fid.is_file():
            raise RuntimeError(f"compiler does not exist: {self.fid}")
        self.require("version", [self.fid, "version"], 60)
        version = (self.out / "version.log").read_text(encoding="utf-8", errors="replace")
        if self.args.duration >= DAY:
            self.require("release-fresh", [bash(), "scripts/release-fresh.sh", self.fid], 120)
        # This really runs the coverage-guided harness through ccompile, rather
        # than merely checking that --fuzz-cov reaches C generation.
        self.require("fuzz-preflight", [self.fid, "fuzz", "tests/tooling/cn20_fuzz_target.fd",
                                        "--seeds", str(self.args.fuzz_seeds),
                                        "--fuzz-seed", str(self.args.seed)], 900)
        reduced = self.out / "reduced.fd"
        self.require("reduce-preflight", [self.fid, "reduce", "tests/tooling/cn20_reduce_input.fd",
                                          "-o", reduced, "--fails", "run",
                                          "--match", "CN20_REDUCE_KEEP", "--timeout", "30"], 600)
        replay = self.log_command("reduce-replay", [self.fid, "run", reduced], 60)
        replay_text = (self.out / "reduce-replay.log").read_text(encoding="utf-8", errors="replace")
        if replay == 0 or "CN20_REDUCE_KEEP" not in replay_text:
            raise RuntimeError("reduced repro no longer preserves CN20_REDUCE_KEEP")
        ir_env = dict(self.env, FID=str(self.fid), OUT=str(self.out / "ir-preflight"),
                      TARGET=target_for_host())
        self.require("ir-preflight", [bash(), "scripts/fuzz/fuzz_ir.sh", "3", str(self.args.seed)],
                     900, ir_env)
        tools = self.out / "tools"
        tools.mkdir()
        ext = ".exe" if os.name == "nt" else ""
        built = {}
        for name in ("fuzz_nightly", "fuzz_gen", "fuzz_triage"):
            exe = tools / f"{name}{ext}"
            self.require(f"build-{name}", [self.fid, "ccompile", f"tools/{name}.fd", "-o", exe], 900)
            if not exe.is_file():
                raise RuntimeError(f"ccompile reported success but did not create {exe}")
            built[name] = exe
        return {"version": version, "sha256": sha256(self.fid), **built}

    def write_summary(self, summary: dict) -> None:
        text = json.dumps(summary, indent=2) + "\n"
        (self.out / "summary.json").write_text(text, encoding="utf-8")
        rows = [
            "# CN20 release fuzz campaign", "",
            f"- Started: `{summary['started_utc']}`",
            f"- Finished: `{summary.get('finished_utc', 'still running')}`",
            f"- Compiler: `{summary['compiler']['path']}`",
            f"- Compiler SHA-256: `{summary['compiler']['sha256']}`",
            f"- Requested duration: {summary['requested_duration_s']} seconds",
            f"- Fuzzing elapsed: {summary['elapsed_seconds']:.3f} seconds",
            f"- Complete rounds: {summary['completed_rounds']}",
            f"- Findings: {len(summary['findings'])}", "",
            f"**{summary['verdict']}**", "",
            "A short smoke, an aborted run, a finding, or a campaign with no complete round never closes CN20.",
        ]
        (self.out / "report.md").write_text("\n".join(rows) + "\n", encoding="utf-8")

    def campaign(self, metadata: dict) -> int:
        args = self.args
        summary = {
            "schema": "fides-cn20-fuzz/1", "started_utc": self.started,
            "finished_utc": None, "requested_duration_s": args.duration,
            "elapsed_seconds": 0.0, "completed_rounds": 0, "findings": self.findings,
            "compiler": {"path": str(self.fid), "sha256": metadata["sha256"],
                         "version": metadata["version"].splitlines()[1:]},
            "n_per_round": args.n, "ir_per_round": args.ir_count,
            "cn20_complete": False, "verdict": "RUNNING: CN20 remains OPEN",
        }
        self.write_summary(summary)
        started = time.monotonic()
        deadline = started + args.duration
        aborted = False
        rounds = 0
        try:
            while time.monotonic() < deadline and not self.findings:
                number = rounds + 1
                seed = args.seed + (number - 1) * args.n
                round_out = self.out / f"round-{number:06d}"
                round_out.mkdir()
                env = dict(self.env, FID=str(self.fid), N=str(args.n), SEED=str(seed),
                           OUT=str(round_out / "nightly"), BATCH=str(args.batch), RETRIES="1",
                           RUN_TIMEOUT="180", FUZZ_GEN=str(metadata["fuzz_gen"]),
                           FUZZ_TRIAGE=str(metadata["fuzz_triage"]))
                remaining = max(1, int(deadline - time.monotonic() + 0.5))
                rc = self.log_command(f"round-{number:06d}-nightly", [metadata["fuzz_nightly"]],
                                      remaining, env)
                if rc != 0:
                    if rc == 124 and time.monotonic() >= deadline:
                        break
                    self.findings.append(f"nightly round {number} exited {rc}; seed {seed}; {round_out}")
                    break
                if time.monotonic() >= deadline:
                    break
                ir_env = dict(self.env, FID=str(self.fid), OUT=str(round_out / "ir"),
                              TARGET=target_for_host())
                remaining = max(1, int(deadline - time.monotonic() + 0.5))
                rc = self.log_command(f"round-{number:06d}-ir",
                                      [bash(), "scripts/fuzz/fuzz_ir.sh", str(args.ir_count),
                                       str(args.seed + 1000000 + (number - 1) * args.ir_count)],
                                      remaining, ir_env)
                if rc != 0:
                    if rc == 124 and time.monotonic() >= deadline:
                        break
                    self.findings.append(f"ir-fuzz round {number} exited {rc}; {round_out / 'ir'}")
                    break
                rounds += 1
                summary["completed_rounds"] = rounds
                summary["elapsed_seconds"] = time.monotonic() - started
                self.write_summary(summary)
        except KeyboardInterrupt:
            aborted = True
        elapsed = time.monotonic() - started
        complete, verdict = campaign_verdict(args.duration, elapsed, rounds, self.findings, aborted)
        summary.update({"finished_utc": utc_now(), "elapsed_seconds": elapsed,
                        "completed_rounds": rounds, "cn20_complete": complete, "verdict": verdict})
        self.write_summary(summary)
        print(verdict)
        print(f"elapsed {elapsed:.3f}s; complete rounds {rounds}; findings {len(self.findings)}")
        print(f"report: {self.out / 'report.md'}")
        return 0 if complete or (args.duration < DAY and not self.findings and not aborted) else 1


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fid", default="release/fid.exe" if os.name == "nt" else "release/fid")
    ap.add_argument("--out", default="build/fuzz/cn20-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    ap.add_argument("--duration", type=int, default=DAY, help="fuzzing seconds after preflight; default 86400")
    ap.add_argument("--seed", type=int, default=int(dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")))
    ap.add_argument("--n", type=int, default=25, help="plain and rich programs per nightly round")
    ap.add_argument("--batch", type=int, default=5)
    ap.add_argument("--ir-count", type=int, default=25)
    ap.add_argument("--fuzz-seeds", type=int, default=64, help="coverage-guided preflight inputs")
    ap.add_argument("--preflight-only", action="store_true")
    args = ap.parse_args(argv)
    if args.duration < 1 or args.n < 1 or args.batch < 1 or args.ir_count < 1 or args.fuzz_seeds < 1:
        ap.error("duration, n, batch, ir-count and fuzz-seeds must all be positive")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    driver = Driver(args)
    if driver.out.exists() and any(driver.out.iterdir()):
        print(f"error: output directory is not empty: {driver.out}", file=sys.stderr)
        return 2
    driver.out.mkdir(parents=True, exist_ok=True)
    try:
        metadata = driver.preflight()
    except (OSError, RuntimeError) as exc:
        print(f"CN20 preflight failed: {exc}", file=sys.stderr)
        return 1
    print("CN20 preflight passed; short runs remain smoke evidence only")
    if args.preflight_only:
        return 0
    return driver.campaign(metadata)


if __name__ == "__main__":
    raise SystemExit(main())

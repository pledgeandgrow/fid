#!/usr/bin/env python3
"""CN101: record, verify and replay release-to-release bootstrap links.

A link identifies the previous tag and seed binary, exact source commit, built
compiler and fixpoint log by SHA-256.  `record` runs after RELEASE=1 bootstrap;
`verify` checks an evidence package; `replay` downloads that seed, checks out
that source into a fresh local clone, performs the three-stage release build,
and requires the rebuilt compiler to have the recorded hash.

Record does not claim that the historical chain is complete.  `merge` only
adds actual evidence packages to the public chain document.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(cmd: list[str], cwd: Path = ROOT, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, env=env, text=True, encoding="utf-8", errors="replace",
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def fid_version(path: Path) -> str:
    try:
        p = run([str(path), "version"])
    except OSError as exc:
        return f"unavailable: {exc}"
    return (p.stdout + p.stderr).splitlines()[0] if p.stdout or p.stderr else f"exit {p.returncode}"


def version_matches_tag(version: str, tag: str) -> bool:
    """The first version line must name exactly the release behind the v-tag."""
    fields = version.splitlines()[0].split() if version.splitlines() else []
    return len(fields) >= 2 and fields[0] == "fid" and fields[1] == tag[1:]


def make_record(args: argparse.Namespace) -> dict:
    seed, compiler, log = map(lambda p: p.resolve(), (args.seed, args.compiler, args.fixpoint_log))
    for label, path in (("seed", seed), ("compiler", compiler), ("fixpoint log", log)):
        if not path.is_file():
            raise ValueError(f"{label} does not exist: {path}")
    log_text = log.read_text(encoding="utf-8", errors="replace")
    if "FIXPOINT OK" not in log_text:
        raise ValueError("fixpoint log contains no FIXPOINT OK line")
    if args.previous_tag == args.current_tag:
        raise ValueError("previous and current tags are the same")
    if not args.current_tag.startswith("v") or not args.previous_tag.startswith("v"):
        raise ValueError("current and previous releases must use v-tags")
    if not COMMIT.fullmatch(args.source_commit):
        raise ValueError("source commit must be a full 40-character hash")
    record = {
        "schema": "fides-release-chain/1",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "repository": args.repository,
        "target": args.target,
        "previous_tag": args.previous_tag,
        "current_tag": args.current_tag,
        "source_commit": args.source_commit,
        "seed": {"url": args.seed_url, "sha256": sha256(seed), "version": fid_version(seed)},
        "compiler": {"sha256": sha256(compiler), "version": fid_version(compiler)},
        "fixpoint": {"log_sha256": sha256(log), "file": f"{args.target}.fixpoint.log",
                     "kind": "stage2-C==stage3-C (or native stage2==stage3 when NATIVE=1)"},
    }
    for section, tag in (("seed", args.previous_tag), ("compiler", args.current_tag)):
        if not version_matches_tag(record[section]["version"], tag):
            raise ValueError(f"{section} version {record[section]['version']!r} does not match {tag}")
    return record


def validate(evidence: dict) -> list[str]:
    bad: list[str] = []
    if evidence.get("schema") != "fides-release-chain/1":
        bad.append("wrong schema")
    for key in ("repository", "target", "previous_tag", "current_tag", "source_commit", "created_utc"):
        if not isinstance(evidence.get(key), str) or not evidence[key]:
            bad.append(f"missing {key}")
    for key in ("previous_tag", "current_tag"):
        if not str(evidence.get(key, "")).startswith("v"):
            bad.append(f"{key} is not a v-tag")
    if evidence.get("previous_tag") == evidence.get("current_tag"):
        bad.append("previous and current tags are the same")
    if not COMMIT.fullmatch(str(evidence.get("source_commit", ""))):
        bad.append("source_commit is not a full commit hash")
    for section, tag_key in (("seed", "previous_tag"), ("compiler", "current_tag")):
        value = evidence.get(section) or {}
        if not HEX.fullmatch(str(value.get("sha256", ""))):
            bad.append(f"{section}.sha256 is not SHA-256")
        if not value.get("version"):
            bad.append(f"{section}.version is missing")
        elif not version_matches_tag(str(value["version"]), str(evidence.get(tag_key, ""))):
            bad.append(f"{section}.version does not match {tag_key}")
    if not str((evidence.get("seed") or {}).get("url", "")).startswith(("https://", "file://")):
        bad.append("seed.url is not HTTPS (or file:// for an offline fixture)")
    fix = evidence.get("fixpoint") or {}
    if not HEX.fullmatch(str(fix.get("log_sha256", ""))):
        bad.append("fixpoint.log_sha256 is not SHA-256")
    if not fix.get("file") or Path(fix["file"]).name != fix["file"]:
        bad.append("fixpoint.file must be a plain file name")
    return bad


def write_package(evidence: dict, log: Path, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{evidence['target']}.json"
    (out / evidence["fixpoint"]["file"]).write_bytes(log.read_bytes())
    path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    lines = [f"{evidence['seed']['sha256']}  seed-by-download",
             f"{evidence['compiler']['sha256']}  compiler-by-download",
             f"{evidence['fixpoint']['log_sha256']}  {evidence['fixpoint']['file']}"]
    (out / f"{evidence['target']}.SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def verify_package(path: Path, seed: Path | None = None, compiler: Path | None = None) -> list[str]:
    try:
        evidence = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"cannot read evidence: {exc}"]
    bad = validate(evidence)
    if bad:
        return bad
    log = path.parent / evidence["fixpoint"]["file"]
    if not log.is_file():
        bad.append(f"missing fixpoint log {log.name}")
    else:
        if sha256(log) != evidence["fixpoint"]["log_sha256"]:
            bad.append("fixpoint log hash differs")
        if "FIXPOINT OK" not in log.read_text(encoding="utf-8", errors="replace"):
            bad.append("fixpoint log contains no FIXPOINT OK")
    for label, supplied, expected in (("seed", seed, evidence["seed"]["sha256"]),
                                      ("compiler", compiler, evidence["compiler"]["sha256"])):
        if supplied is not None and (not supplied.is_file() or sha256(supplied) != expected):
            bad.append(f"{label} hash differs or file is missing")
    return bad


def download(url: str, path: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as response, path.open("wb") as out:
        shutil.copyfileobj(response, out)


def replay(args: argparse.Namespace) -> int:
    evidence_path = args.evidence.resolve()
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    bad = verify_package(evidence_path)
    if bad:
        for error in bad:
            print("FAIL " + error)
        return 1
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = work / "source"
    if source.exists():
        print(f"FAIL replay work source already exists: {source}")
        return 1
    seed = work / ("seed.exe" if os.name == "nt" else "seed")
    download(evidence["seed"]["url"], seed)
    if sha256(seed) != evidence["seed"]["sha256"]:
        print("FAIL downloaded seed hash differs")
        return 1
    if os.name != "nt":
        seed.chmod(0o755)
    p = run(["git", "clone", "--no-hardlinks", str(ROOT), str(source)])
    if p.returncode:
        print(p.stdout + p.stderr)
        return 1
    p = run(["git", "checkout", "--detach", evidence["source_commit"]], source)
    if p.returncode:
        print("FAIL source commit is unavailable: " + p.stdout + p.stderr)
        return 1
    p = run(["bash", "scripts/stage0-fetch.sh", "--pin-file"], source)
    if p.returncode:
        print("FAIL cannot resolve stage-0 pin: " + p.stdout + p.stderr)
        return 1
    pin = source / p.stdout.strip().splitlines()[-1]
    pin.parent.mkdir(parents=True, exist_ok=True)
    pin.write_text(f"{evidence['seed']['sha256']}  seed for {evidence['previous_tag']}\n", encoding="utf-8")
    env = dict(os.environ, RELEASE="1", STAGE0=str(seed))
    log_path = work / "replay.log"
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.run(["bash", "scripts/bootstrap.sh"], cwd=source, env=env,
                              stdout=log, stderr=subprocess.STDOUT)
    text = log_path.read_text(encoding="utf-8", errors="replace")
    built = source / ("release/fid.exe" if os.name == "nt" else "release/fid")
    failures = []
    if proc.returncode:
        failures.append(f"replay bootstrap exited {proc.returncode}")
    if "FIXPOINT OK" not in text:
        failures.append("replay has no FIXPOINT OK")
    if not built.is_file():
        failures.append("replay produced no release compiler")
    elif sha256(built) != evidence["compiler"]["sha256"]:
        failures.append(f"rebuilt compiler hash {sha256(built)} != recorded {evidence['compiler']['sha256']}")
    result = {"schema": "fides-release-chain-replay/1", "source_commit": evidence["source_commit"],
              "target": evidence["target"], "previous_tag": evidence["previous_tag"],
              "current_tag": evidence["current_tag"], "compiler_sha256": sha256(built) if built.is_file() else None,
              "replay_log_sha256": sha256(log_path), "failures": failures}
    (work / "replay.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 1 if failures else 0


def render_chain(records: list[dict]) -> str:
    lines = ["# Release-to-release bootstrap chain (CN101)", "",
             "Each row below is generated from a hash-checked release evidence package.",
             "An empty table means no historical link has been recorded; it is not a",
             "claim that the chain is complete. Replays also require a byte-identical",
             "compiler. The independent fidesc diverse-double-compiling overlap remains",
             "a separate acceptance item.", "",
             "| Current | Previous seed | Target | Source commit | Seed SHA-256 | Compiler SHA-256 | Fixpoint log SHA-256 |",
             "|---|---|---|---|---|---|---|"]
    for e in sorted(records, key=lambda x: (x["current_tag"], x["target"])):
        lines.append(f"| {e['current_tag']} | {e['previous_tag']} | {e['target']} | `{e['source_commit']}` | "
                     f"`{e['seed']['sha256']}` | `{e['compiler']['sha256']}` | `{e['fixpoint']['log_sha256']}` |")
    lines += ["", f"Verified recorded links: **{len(records)}**.", "",
              "Replay one link with `python3 scripts/release_chain.py replay --evidence <link.json> --work <fresh-dir>`.",
              "The checkout used for replay must contain full Git history, because the fresh",
              "clone checks out the recorded historical source commit.", ""]
    return "\n".join(lines)


def merge(args: argparse.Namespace) -> int:
    records = []
    if args.chain.exists():
        for line in args.chain.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
    for path in args.evidence:
        evidence = json.loads(path.read_text(encoding="utf-8"))
        bad = validate(evidence)
        if bad:
            print(f"FAIL {path}: " + "; ".join(bad))
            return 1
        key = (evidence["current_tag"], evidence["target"])
        old = [r for r in records if (r["current_tag"], r["target"]) == key]
        if old and old[0] != evidence:
            print(f"FAIL conflicting immutable link {key}")
            return 1
        if not old:
            records.append(evidence)
    args.chain.parent.mkdir(parents=True, exist_ok=True)
    args.chain.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records), encoding="utf-8")
    args.doc.write_text(render_chain(records) + "\n", encoding="utf-8")
    print(f"release-chain: {len(records)} recorded link(s)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    rec = sub.add_parser("record")
    rec.add_argument("--target", required=True)
    rec.add_argument("--previous-tag", required=True)
    rec.add_argument("--current-tag", required=True)
    rec.add_argument("--source-commit", required=True)
    rec.add_argument("--repository", required=True)
    rec.add_argument("--seed", type=Path, required=True)
    rec.add_argument("--seed-url", required=True)
    rec.add_argument("--compiler", type=Path, required=True)
    rec.add_argument("--fixpoint-log", type=Path, required=True)
    rec.add_argument("--out", type=Path, required=True)
    ver = sub.add_parser("verify")
    ver.add_argument("evidence", type=Path)
    ver.add_argument("--seed", type=Path)
    ver.add_argument("--compiler", type=Path)
    rep = sub.add_parser("replay")
    rep.add_argument("--evidence", type=Path, required=True)
    rep.add_argument("--work", type=Path, required=True)
    mer = sub.add_parser("merge")
    mer.add_argument("--chain", type=Path, default=ROOT / "docs/verification/bootstrap-chain.jsonl")
    mer.add_argument("--doc", type=Path, default=ROOT / "docs/verification/bootstrap-chain.md")
    mer.add_argument("evidence", nargs="+", type=Path)
    args = ap.parse_args()
    try:
        if args.action == "record":
            evidence = make_record(args)
            path = write_package(evidence, args.fixpoint_log, args.out)
            print(f"release-chain: recorded {path}")
            return 0
        if args.action == "verify":
            bad = verify_package(args.evidence, args.seed, args.compiler)
            for error in bad:
                print("FAIL " + error)
            if not bad:
                print("release-chain: evidence package and fixpoint log verified")
            return 1 if bad else 0
        if args.action == "replay":
            return replay(args)
        if args.action == "merge":
            return merge(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"release-chain: {exc}")
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())

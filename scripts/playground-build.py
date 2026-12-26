#!/usr/bin/env python3
"""Build the self-hosted fid playground bundle (CN87).

    python3 scripts/playground-build.py --fid release/fid-dev \
      --shim node_modules/@bjorn3/browser_wasi_shim/dist --out build/playground

The output contains fid.wasm (compiled from compiler/main.fd by `fid wasm`),
stdlib.json, the pinned browser_wasi_shim modules, the playground pages, and
compiler.json naming the source commit and hashes. No fidesc/Rust artifact is
read by this script.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def run(args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, text=True, **kwargs)


def digest_sources(base=ROOT):
    h = hashlib.sha256()
    files = [path for d in ("compiler", "stdlib") for path in (base / d).rglob("*.fd")]
    files += [path for path in (base / "runtime" / "c").rglob("*") if path.is_file()]
    for path in sorted(files):
        rel = path.relative_to(base).as_posix().encode("utf-8")
        h.update(len(rel).to_bytes(4, "little"))
        h.update(rel)
        data = path.read_bytes()
        h.update(len(data).to_bytes(8, "little"))
        h.update(data)
    return h.hexdigest()


def main():
    default_fid = "release/fid-dev.exe" if os.name == "nt" else "release/fid-dev"
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fid", default=default_fid)
    ap.add_argument("--out", default="build/playground")
    ap.add_argument("--shim", required=True,
                    help="@bjorn3/browser_wasi_shim 0.4.2 dist directory")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="label an uncommitted local build as <commit>+dirty")
    ap.add_argument("--source-dir",
                    help="an already frozen compiler/+stdlib/ snapshot (always a dirty local build)")
    args = ap.parse_args()

    status = subprocess.run(["git", "status", "--porcelain", "--", "compiler", "stdlib", "runtime/c"],
                            cwd=ROOT, check=True, text=True, capture_output=True).stdout
    dirty = bool(status.strip()) or bool(args.source_dir)
    if dirty and not args.allow_dirty:
        print("playground-build: compiler/, stdlib/ or runtime/c/ has uncommitted changes; "
              "commit them or use --allow-dirty for an explicitly dirty local label",
              file=sys.stderr)
        return 2
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                            text=True, capture_output=True).stdout.strip()
    source_root = Path(args.source_dir).resolve() if args.source_dir else ROOT
    source_hash = digest_sources(source_root)
    out = (ROOT / args.out).resolve() if not Path(args.out).is_absolute() else Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    fid = (ROOT / args.fid).resolve() if not Path(args.fid).is_absolute() else Path(args.fid)
    wasm = out / "fid.wasm"
    env = dict(os.environ, FID_HOME=str(source_root), FIDES_NO_CACHE="1")
    print(f"playground-build: {fid} wasm compiler/main.fd -> {wasm}", flush=True)
    subprocess.run([str(fid), "wasm", "compiler/main.fd", "-o", str(wasm)],
                   cwd=source_root, env=env, check=True)
    data = wasm.read_bytes()
    if not data.startswith(b"\0asm"):
        print("playground-build: fid did not produce a WebAssembly module", file=sys.stderr)
        return 1

    stdlib = {}
    for path in sorted((source_root / "stdlib").rglob("*.fd")):
        stdlib[path.relative_to(source_root / "stdlib").as_posix()] = path.read_text(encoding="utf-8")
    (out / "stdlib.json").write_text(json.dumps(stdlib, ensure_ascii=False, separators=(",", ":")),
                                    encoding="utf-8")

    shim = Path(args.shim).resolve()
    if not (shim / "index.js").is_file():
        print(f"playground-build: WASI shim index.js not found in {shim}", file=sys.stderr)
        return 2
    shim_out = out / "wasi-shim"
    if shim_out.exists():
        shutil.rmtree(shim_out)
    shutil.copytree(shim, shim_out, ignore=shutil.ignore_patterns("*.map", "*.tsbuildinfo"))

    for name in ("embed.js", "embed.html", "example.html"):
        shutil.copy2(ROOT / "docs" / "playground" / name, out / name)
    shutil.copy2(ROOT / "docs" / "playground" / "embed.html", out / "index.html")
    meta = {
        "compiler": "fid",
        "selfHosted": True,
        "commit": commit,
        "dirty": dirty,
        "sourceSha256": source_hash,
        "wasmSha256": hashlib.sha256(data).hexdigest(),
        "wasiShim": "@bjorn3/browser_wasi_shim 0.4.2",
    }
    (out / "compiler.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    label = commit[:12] + ("+dirty" if dirty else "")
    print(f"playground-build: fid {label}; {len(data)} WASM bytes; "
          f"{len(stdlib)} stdlib modules; wasm sha256 {meta['wasmSha256']}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)

#!/usr/bin/env python3
"""Keep main-push CI at exactly 26 real jobs (not YAML/matrix shorthand)."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
main = (WORKFLOWS / "main.yml").read_text(encoding="utf-8").replace("\r\n", "\n")
body = main.split("\njobs:\n", 1)[1]
jobs = re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", body, re.MULTILINE)
errors = []
# AI31: the two fides-export jobs build no compiler: each runs the wheel
# against the artifact of its platform's build job
NO_TOOLCHAIN = {"python-export", "python-export-macos"}
if len(jobs) != 26:
    errors.append(f"main.yml defines {len(jobs)} jobs, expected 26: {', '.join(jobs)}")
if re.search(r"^    strategy:", body, re.MULTILINE):
    errors.append("main.yml must not use matrices: they multiply the executed job count")
# Match GitHub expressions only; filenames such as end_om93_matrix.py are not matrices.
if re.search(r"\$\{\{[^}]*\bmatrix\.", body):
    errors.append("main.yml still contains a matrix expression")

positions = list(re.finditer(r"^  ([A-Za-z0-9_-]+):\s*$", body, re.MULTILINE))
for index, match in enumerate(positions):
    end = positions[index + 1].start() if index + 1 < len(positions) else len(body)
    block = body[match.start():end]
    name = match.group(1)
    if "runs-on:" not in block:
        errors.append(f"{name} has no runner")
    if "actions/checkout@v4" not in block:
        errors.append(f"{name} has no checkout step")
    if "./.github/actions/fid-toolchain" not in block and name not in NO_TOOLCHAIN:
        errors.append(f"{name} has no toolchain step")

for need in re.findall(r"^    needs:\s*([A-Za-z0-9_-]+)\s*$", body, re.MULTILINE):
    if need not in jobs:
        errors.append(f"unknown job dependency: {need}")

uploads = set(re.findall(r"uses: actions/upload-artifact@v4\s*\n(?:\s+.*\n)*?\s+name:\s*([^\s]+)", body))
downloads = set(re.findall(r"uses: actions/download-artifact@v4\s*\n(?:\s+.*\n)*?\s+name:\s*([^\s]+)", body))
for artifact in sorted(downloads - uploads):
    errors.append(f"downloaded artifact has no producer in main.yml: {artifact}")

for path in sorted(WORKFLOWS.glob("*.yml")):
    if path.name == "main.yml":
        continue
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    header = text.split("\njobs:\n", 1)[0]
    match = re.search(r"^  push:\s*\n((?:^    .*\n|^      .*\n|^        .*\n)*)", header, re.MULTILINE)
    if not match:
        continue
    block = match.group(1)
    has_main = re.search(r"branches:\s*\[[^]]*\bmain\b", block) or re.search(r"branches:\s*\n\s*- main\s*$", block, re.MULTILINE)
    unrestricted = "branches:" not in block and "tags:" not in block
    if has_main or unrestricted:
        errors.append(f"{path.name} has a competing main-push trigger")

if errors:
    for error in errors:
        print(f"ci-job-count-check: {error}", file=sys.stderr)
    raise SystemExit(1)
print(f"ci-job-count-check: exactly {len(jobs)} main-push jobs; no matrices or competing workflows")
for index, name in enumerate(jobs, 1):
    print(f"  {index:2}. {name}")

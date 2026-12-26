#!/usr/bin/env python3
"""Keep the complete active/archived MM checklist and its CI gates accounted for."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent.parent
ACTIVE = ROOT / "docs" / "roadmap" / "mature-roadmap.md"
ARCHIVED = ROOT / "docs" / "roadmap" / "done" / "mature-roadmap.md"
WORKFLOW = ROOT / ".github" / "workflows" / "main.yml"
ENTRY = re.compile(r"^- \[([ x~])\] (MM\d+)\.", re.MULTILINE)
EXPECTED_ACTIVE = {
    f"MM{(track - 1) * 10 + stage}"
    for track in range(1, 11)
    for stage in range(2, 11)
}
EXPECTED_ARCHIVED = {f"MM{(track - 1) * 10 + 1}" for track in range(1, 11)}
GATES = [
    "mm-symbol-check.sh",
    "mm-type-check.sh",
    "mm-arena-check.sh",
    "mm-ir-id-check.sh",
    "mm-inplace-check.sh",
    "mm-cache-schema-check.sh",
    "mm-incremental-check.sh",
    "mm-coalesce-check.sh",
    "mm-generated-c-check.sh",
    "mm-reachability-check.sh",
]


def entries(path):
    text = path.read_text(encoding="utf-8")
    matches = list(ENTRY.finditer(text))
    result = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        result[match.group(2)] = (match.group(1), text[match.start():end])
    return result


def main():
    errors = []
    active = entries(ACTIVE)
    archived = entries(ARCHIVED)
    if set(active) != EXPECTED_ACTIVE:
        errors.append(f"active IDs differ: missing={sorted(EXPECTED_ACTIVE - set(active))}, extra={sorted(set(active) - EXPECTED_ACTIVE)}")
    if set(archived) != EXPECTED_ARCHIVED:
        errors.append(f"archived inventory IDs differ: {sorted(set(archived))}")
    overlap = set(active) & set(archived)
    if overlap:
        errors.append(f"IDs in both active and archived files: {sorted(overlap)}")

    partial = 0
    opened = 0
    completed = 0
    for gid in sorted(EXPECTED_ACTIVE, key=lambda x: int(x[2:])):
        status, block = active.get(gid, ("missing", ""))
        stage = int(gid[2:]) % 10
        want = (" ", "~", "x") if stage == 0 else ("~",)
        if status not in want:
            errors.append(f"{gid}: status {status!r}, expected one of {want!r}")
        if status == "~":
            partial += 1
        elif status == " ":
            opened += 1
        elif status == "x":
            completed += 1
        if "Dec 24" not in block:
            errors.append(f"{gid}: no dated Dec 24 disposition/evidence")
        if status == " " and "open/blocked" not in block:
            errors.append(f"{gid}: open entry lacks its explicit blocker")
    for gid, (status, _) in archived.items():
        if status != "x":
            errors.append(f"{gid}: archived inventory is not complete")

    workflow = WORKFLOW.read_text(encoding="utf-8")
    for gate in GATES:
        count = workflow.count(gate)
        if count != 2:
            errors.append(f"{gate}: expected Linux and Windows CI references, found {count}")
        if not (ROOT / "tests" / "tooling" / gate).is_file():
            errors.append(f"{gate}: gate file is missing")

    if errors:
        for error in errors:
            print("FAIL", error)
        return 1
    print(
        f"mm-lifecycle-check: {len(active)} active ({partial} partial, {opened} open, "
        f"{completed} complete), {len(archived)} archived inventories, {len(GATES)} gates on 2 platforms"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

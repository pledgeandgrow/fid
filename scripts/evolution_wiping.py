#!/usr/bin/env python3
"""EV23: final-code stack-slot/spill wiping checks on a linear machine IR.

The checker tracks secret copies, not just declarations. Every return must
have no live secret stack slot or spill. Full-width zeroing, copies, rewrites,
and unknown instructions are checked. Branches and calls are rejected by this
first linear slice rather than given an unsound may-be-zero assumption.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def verify_wiping(document: dict) -> dict:
    if not isinstance(document, dict) or document.get("format") != "fides-final-wiping-v1":
        raise ValueError("expected format fides-final-wiping-v1")
    rows = document.get("functions")
    if not isinstance(rows, list) or not rows:
        raise ValueError("functions must be a nonempty list")
    seen_functions: set[str] = set()
    verified = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not row["name"]:
            raise ValueError("invalid function record")
        name = row["name"]
        if name in seen_functions:
            raise ValueError(f"duplicate function: {name}")
        seen_functions.add(name)
        slot_rows = row.get("slots")
        instructions = row.get("instructions")
        if not isinstance(slot_rows, list) or not isinstance(instructions, list):
            raise ValueError(f"slots and instructions must be lists in {name}")
        widths: dict[str, int] = {}
        live: dict[str, bool] = {}
        spills: set[str] = set()
        for slot in slot_rows:
            if not isinstance(slot, dict) or not isinstance(slot.get("name"), str) or not slot["name"]:
                raise ValueError(f"invalid stack slot in {name}")
            slot_name = slot["name"]
            width = slot.get("width")
            if slot_name in widths or isinstance(width, bool) or not isinstance(width, int) or width <= 0:
                raise ValueError(f"duplicate/invalid stack slot {slot_name} in {name}")
            if not isinstance(slot.get("secret_at_entry", False), bool) or not isinstance(slot.get("spill", False), bool):
                raise ValueError(f"invalid slot flags for {slot_name} in {name}")
            widths[slot_name] = width
            live[slot_name] = slot.get("secret_at_entry", False)
            if slot.get("spill", False):
                spills.add(slot_name)

        def slot(name_: object) -> str:
            if not isinstance(name_, str) or name_ not in widths:
                raise ValueError(f"unknown stack slot in {name}: {name_!r}")
            return name_

        returned = False
        max_live = 0
        for instruction in instructions:
            if returned:
                raise ValueError(f"instructions after return are outside linear wiping analysis: {name}")
            if not isinstance(instruction, dict):
                raise ValueError(f"malformed machine instruction in {name}")
            op = instruction.get("op")
            if op == "write":
                dst = slot(instruction.get("dst"))
                value = instruction.get("value")
                if value not in {"secret", "public"}:
                    raise ValueError(f"unknown stored value provenance in {name}")
                live[dst] = value == "secret"
            elif op == "copy":
                src = slot(instruction.get("src"))
                dst = slot(instruction.get("dst"))
                live[dst] = live[src]
            elif op == "read":
                slot(instruction.get("src"))
            elif op == "zero":
                dst = slot(instruction.get("dst"))
                width = instruction.get("width")
                if width != widths[dst]:
                    raise ValueError(f"partial/invalid wipe of {dst} in {name}")
                live[dst] = False
            elif op == "ret":
                remaining = sorted(slot_name for slot_name, secret in live.items() if secret)
                if remaining:
                    raise ValueError(f"secret stack/spill values remain at return in {name}: {remaining}")
                returned = True
            elif op in {"branch", "jump", "call"}:
                raise ValueError(f"control flow/calls are outside this linear wiping slice: {name}")
            else:
                raise ValueError(f"unknown machine instruction in {name}: {op!r}")
            max_live = max(max_live, sum(1 for secret in live.values() if secret))
        if not returned:
            raise ValueError(f"function has no final return: {name}")
        verified.append({"function": name, "slots": len(widths), "spills": len(spills),
                         "max_live_secret_slots": max_live, "wiped_at_return": True})
    return {"format": "fides-wiping-verification-v1", "functions": verified,
            "scope": "linear-final-code-stack-and-spills"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        result = verify_wiping(json.loads(args.input.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""EV20: exact byte stack aggregation over final-code frame/call metadata.

The input is deliberately machine-level: frame_bytes must come from the final
function prologue/epilogue, not source locals. Recursive and indirect graphs
are rejected; this tool does not claim WCET or backend metadata extraction.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

MAX_I64 = (1 << 63) - 1


def stack_bounds(document: dict, entry: str) -> dict:
    if not isinstance(document, dict) or document.get("format") != "fides-machine-frames-v1":
        raise ValueError("expected format fides-machine-frames-v1")
    rows = document.get("functions")
    if not isinstance(rows, list) or not rows:
        raise ValueError("functions must be a nonempty list")
    functions: dict[str, tuple[int, list[str], bool, bool, str]] = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not row["name"]:
            raise ValueError("invalid function record")
        name = row["name"]
        if name in functions:
            raise ValueError(f"duplicate function: {name}")
        frame = row.get("frame_bytes")
        if isinstance(frame, bool) or not isinstance(frame, int) or frame < 0 or frame > MAX_I64:
            raise ValueError(f"invalid final-code frame size for {name}")
        calls = row.get("calls", [])
        if not isinstance(calls, list) or any(not isinstance(call, str) or not call for call in calls):
            raise ValueError(f"invalid direct call list for {name}")
        supported = row.get("supported", True)
        indirect = row.get("indirect", False)
        if not isinstance(supported, bool) or not isinstance(indirect, bool):
            raise ValueError(f"invalid support flags for {name}")
        reason = row.get("reason", "no reason supplied")
        if not isinstance(reason, str):
            raise ValueError(f"invalid unsupported reason for {name}")
        functions[name] = (frame, calls, supported, indirect, reason)
    if entry not in functions:
        raise ValueError(f"unknown entry function: {entry}")

    memo: dict[str, int] = {}
    active: list[str] = []

    def deepest(name: str) -> int:
        if name in active:
            raise ValueError("recursive call graph has no finite exact stack bound: " + " -> ".join(active + [name]))
        if name in memo:
            return memo[name]
        frame, calls, supported, indirect, reason = functions[name]
        if indirect:
            raise ValueError(f"indirect calls are outside exact stack analysis: {name}")
        if not supported:
            raise ValueError(f"unsupported final-code frame for {name}: {reason}")
        for callee in calls:
            if callee not in functions:
                raise ValueError(f"unknown callee {callee} in {name}")
        active.append(name)
        tail = max((deepest(callee) for callee in calls), default=0)
        total = frame + tail
        if total > MAX_I64:
            raise ValueError(f"stack bound overflows i64 at {name}")
        active.pop()
        memo[name] = total
        return total

    deepest_bytes = deepest(entry)
    result = {"format": "fides-stack-bound-v1", "entry": entry,
              "deepest_stack_bytes": deepest_bytes,
              "frame_bytes": {name: functions[name][0] for name in sorted(memo)},
              "acyclic_direct_calls": True}
    declared = document.get("declared_bounds", {})
    if declared is not None and not isinstance(declared, dict):
        raise ValueError("declared_bounds must be an object")
    if entry in declared:
        bound = declared[entry]
        if isinstance(bound, bool) or not isinstance(bound, int) or bound < 0:
            raise ValueError("invalid declared stack bound")
        result["declared_bound"] = bound
        result["within_declared_bound"] = deepest_bytes <= bound
        if deepest_bytes > bound:
            raise ValueError(f"deepest stack {deepest_bytes} exceeds declared bound {bound}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("entry")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = stack_bounds(json.loads(args.input.read_text(encoding="utf-8")), args.entry)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

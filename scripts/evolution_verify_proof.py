#!/usr/bin/env python3
"""EV19: independent verifier for hashed artifacts and machine-proof manifests.

A hash proves identity only. Effects and constant-time claims are rechecked
against a versioned instruction listing with explicit provenance. This tool is
standalone Python and shares no compiler code; PE section embedding and native
disassembly are separate, unimplemented integration work.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def _string_list(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise ValueError(f"{label} must be a list of nonempty strings")
    if len(set(value)) != len(value):
        raise ValueError(f"{label} contains duplicates")
    return value


def verify_proof(manifest: dict, listing: dict, artifact: bytes) -> dict:
    if not isinstance(manifest, dict) or manifest.get("format") != "fides-proof-manifest-v1":
        raise ValueError("expected format fides-proof-manifest-v1")
    expected_hash = manifest.get("artifact_sha256")
    if not isinstance(expected_hash, str) or len(expected_hash) != 64:
        raise ValueError("artifact_sha256 must be a SHA-256 hex digest")
    try:
        int(expected_hash, 16)
    except ValueError as exc:
        raise ValueError("artifact_sha256 is not hexadecimal") from exc
    actual_hash = hashlib.sha256(artifact).hexdigest()
    if actual_hash != expected_hash.lower():
        raise ValueError("artifact hash mismatch")
    functions = manifest.get("functions")
    if not isinstance(functions, list) or not functions:
        raise ValueError("proof functions must be a nonempty list")
    claims: dict[str, dict] = {}
    for claim in functions:
        if not isinstance(claim, dict) or not isinstance(claim.get("name"), str) or not claim["name"]:
            raise ValueError("invalid proof function")
        name = claim["name"]
        if name in claims:
            raise ValueError(f"duplicate proof function: {name}")
        claims[name] = {
            "effects": set(_string_list(claim.get("effects", []), f"effects for {name}")),
            "constant_time": claim.get("constant_time", False),
        }
        if not isinstance(claims[name]["constant_time"], bool):
            raise ValueError(f"constant_time must be boolean for {name}")

    if not isinstance(listing, dict) or listing.get("format") != "fides-machine-proof-input-v1":
        raise ValueError("expected format fides-machine-proof-input-v1")
    rows = listing.get("functions")
    if not isinstance(rows, list):
        raise ValueError("machine functions must be a list")
    instructions: dict[str, list] = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or row["name"] in instructions:
            raise ValueError("invalid or duplicate machine function")
        body = row.get("instructions")
        if not isinstance(body, list):
            raise ValueError(f"instructions must be a list for {row['name']}")
        instructions[row["name"]] = body
    if set(instructions) != set(claims):
        raise ValueError("proof claims and machine functions do not match exactly")

    verified = []
    for name in sorted(claims):
        claim = claims[name]
        observed_effects: set[str] = set()
        previous_offset = -1
        for instruction in instructions[name]:
            if not isinstance(instruction, dict) or not isinstance(instruction.get("mnemonic"), str) or not instruction["mnemonic"]:
                raise ValueError(f"unknown or malformed instruction in {name}")
            offset = instruction.get("offset")
            if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0 or offset <= previous_offset:
                raise ValueError(f"instruction offsets must be strictly increasing in {name}")
            previous_offset = offset
            observed_effects.update(_string_list(instruction.get("effects"), f"instruction effects in {name}"))
            condition = instruction.get("condition", "public")
            address = instruction.get("address", "public")
            if condition not in {"public", "secret", "unknown"} or address not in {"public", "secret", "unknown"}:
                raise ValueError(f"invalid provenance in {name}")
            if not isinstance(instruction.get("control", False), bool) or not isinstance(instruction.get("memory", False), bool):
                raise ValueError(f"control/memory flags must be boolean in {name}")
            if claim["constant_time"]:
                if instruction.get("control", False) and condition != "public":
                    raise ValueError(f"constant-time proof failed: secret/unknown branch in {name}")
                if instruction.get("memory", False) and address != "public":
                    raise ValueError(f"constant-time proof failed: secret/unknown address in {name}")
        if not observed_effects <= claim["effects"]:
            raise ValueError(f"effect proof failed for {name}: observed {sorted(observed_effects - claim['effects'])}")
        verified.append({"function": name, "effects": sorted(observed_effects),
                         "constant_time": claim["constant_time"],
                         "instruction_count": len(instructions[name])})
    return {"format": "fides-proof-verification-v1", "artifact_sha256": actual_hash,
            "verified": verified, "checker": "independent-manifest-v1"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("listing", type=Path)
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    try:
        result = verify_proof(json.loads(args.manifest.read_text(encoding="utf-8")),
                              json.loads(args.listing.read_text(encoding="utf-8")),
                              args.artifact.read_bytes())
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

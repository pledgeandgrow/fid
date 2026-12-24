#!/usr/bin/env python3
"""OM216 source contract plus an executable extraction-fuel model.

The source checks pin the compiler wiring.  The model exercises termination,
strict deterministic ties, zero-round saturation, and finite-cost fallback at
an extraction cap.  It is not presented as execution of a rebuilt compiler.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "compiler/egraph.fd"
INF = 1_000_000_000
EXTRACT_CAP = 50


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise AssertionError(f"{label}: missing {needle!r}")


@dataclass(frozen=True)
class Node:
    op: str
    children: tuple[int, ...] = ()


def operation_cost(op: str) -> int:
    if op == "leaf":
        return 0
    if op == "const":
        return 1
    if op == "mul":
        return 3
    if op in ("div", "mod"):
        return 20
    return 1


def extract(nodes: list[Node], classes: list[int], cap: int = EXTRACT_CAP):
    """Model egraph.fd's ascending-node, strict-improvement cost fixpoint."""
    roots = sorted(set(classes))
    best = {root: -1 for root in roots}
    costs = {root: INF for root in roots}
    changed = True
    iterations = 0
    while changed and iterations < cap:
        changed = False
        iterations += 1
        for index, node in enumerate(nodes):
            root = classes[index]
            cost = INF
            child_costs = [costs[child] for child in node.children]
            if all(value < INF for value in child_costs):
                cost = operation_cost(node.op) + sum(child_costs)
            if cost < costs[root]:
                costs[root] = cost
                best[root] = index
                changed = True
    return best, costs, iterations, changed


def saturate(rounds: int) -> tuple[int, int]:
    """A small fuel model: each round adds one union until stable."""
    assert rounds >= 0
    completed = 0
    unions = 0
    more = True
    while more and completed < rounds:
        more = completed < 3
        if more:
            unions += 1
        completed += 1
    return completed, unions


def source_checks() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    require(text, 'env_or_empty("FID_EGRAPH_MAX_ROUNDS")', "round environment")
    require(text, "while more && round < g_eg_max_rounds && eg_room(&g)", "round fuel")
    require(text, "if g_eg_max_rounds < 0", "negative round default")
    require(text, "cfg_h = mec_mix(cfg_h, g_eg_max_rounds)", "memo key")
    require(text, "while changed && iters < 50", "extraction cap")
    require(text, "g_eg_st_extract_iters = g_eg_st_extract_iters + iters", "iteration counter")
    require(text, "g_eg_st_cap_extract = g_eg_st_cap_extract + 1", "cap counter")
    require(text, "g_eg_st_extract_iters = 0", "iteration reset")
    require(text, "g_eg_st_cap_extract = 0", "cap reset")
    require(text, ", extraction iterations ", "statistics output")
    require(text, ", stopped by extraction ", "cap statistics output")
    require(text, "if cost < bcost.get(rc)", "strict cost improvement")
    require(text, "if bn >= 0", "unresolved-class fallback")
    require(text, "if x < 1000000000 && y < 1000000000", "finite binary operands")
    require(text, "if ux < 1000000000", "finite unary operand")
    require(text, "if va >= 0 && vb >= 0", "dominating operand fallback")
    require(text, "Only nodes that cannot panic are made (eg_sk_safe)", "panic/effect contract")
    require(text, "The skeleton keeps the IR's\n// order exactly", "effect ordering contract")
    if re.search(r"if\s+cost\s*<=\s*bcost", text):
        raise AssertionError("equal-cost replacement would make tie behavior depend on later nodes")


def model_checks() -> None:
    if saturate(0) != (0, 0):
        raise AssertionError("zero rounds did not skip saturation")
    if saturate(1) != (1, 1) or saturate(8) != (4, 3):
        raise AssertionError("round fuel/stable-stop model failed")

    # Equal-cost alternatives retain the first node, independent of cap.
    tie_nodes = [Node("leaf"), Node("const"), Node("const"), Node("add", (0, 1))]
    tie_classes = [0, 1, 1, 2]
    first = extract(tie_nodes, tie_classes)
    second = extract(tie_nodes, tie_classes)
    assert first == second, "identical extraction runs differ"
    assert first[0][1] == 1, "equal-cost tie did not retain the first node"
    assert first[2] == 2, "extraction did not reach a fixed point"
    assert not first[3], "fixed point was reported as capped"

    # A 60-level chain needs more than 50 relaxation passes.  The deepest
    # class remains unresolved; all already-resolved classes stay finite.
    nodes = []
    classes = []
    for level in range(61, 1, -1):
        nodes.append(Node("add", (level - 1, 1)))
        classes.append(level)
    nodes.extend((Node("leaf"), Node("const")))
    classes.extend((0, 1))
    capped = extract(nodes, classes)
    assert capped[2] == EXTRACT_CAP and capped[3], "long chain did not hit the cap"
    assert capped[0][61] == -1 and capped[1][61] == INF, "partial deep expression was exported"
    assert capped[0][0] == 60 and capped[1][0] == 0, "valid leaf fallback was lost"
    assert capped[0][1] == 61 and capped[1][1] == 1, "valid constant fallback was lost"
    assert capped[0][49] >= 0 and capped[1][49] < INF, "fully costed prefix was lost"
    assert extract(nodes, classes, cap=100)[0][61] >= 0, "sufficient fuel did not resolve chain"

    # Cyclic candidates have infinite cost until grounded; a leaf in the same
    # class remains a valid deterministic extraction even at a tiny cap.
    cyclic = [Node("leaf"), Node("add", (0, 1)), Node("const")]
    cyclic_classes = [0, 0, 1]
    grounded = extract(cyclic, cyclic_classes, cap=1)
    assert grounded[0][0] == 0 and grounded[1][0] == 0
    assert grounded[0][1] == 2 and grounded[1][1] == 1


def main() -> None:
    source_checks()
    model_checks()
    print("om216-egraph-termination: PASS")
    print("  source: round fuel, memo key, extraction accounting, finite fallback")
    print("  model: zero-round stop, deterministic ties, cap hit, valid fallback")


if __name__ == "__main__":
    main()

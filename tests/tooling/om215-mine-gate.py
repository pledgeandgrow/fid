#!/usr/bin/env python3
"""OM215: validate mined residual expressions before proposing a rewrite.

Input is the TSV emitted by ``fid test-rules --mine``.  Only panic-free
bitwise AND/OR/XOR expressions are considered by this initial gate.  Candidate
replacements are proper subexpressions (plus 0 and -1), never arbitrary text.

Every candidate gets an SMT-LIB obligation.  i8 proposals are decided by an
exhaustive 8-bit bit-vector solver; wider proposals require z3/cvc5 on PATH or
--solver.  A solver pass is still not enough: an generated Fides program must
also agree on exhaustive i8 inputs or directed boundary inputs for wider types.
Only then is a row written to proposals.tsv as ``validated``.  Nothing in this
tool edits compiler/rules.fd or enables a rule automatically.

``--self-test`` proves a valid i8 identity, rejects a wrong replacement before
differential execution, and runs the valid one's generated differential test.
"""
import argparse
import ast
import itertools
import shutil
import subprocess
import sys
from pathlib import Path

from opt_gate_common import ROOT, clean_text, find_fid, run

OPS = {ast.BitAnd: ("&", "bvand"), ast.BitOr: ("|", "bvor"),
       ast.BitXor: ("^", "bvxor")}


def parse_expression(text):
    tree = ast.parse(text, mode="eval").body

    def check(node):
        if isinstance(node, ast.Name):
            return node.id.startswith("v") and node.id[1:].isdigit()
        if isinstance(node, ast.Constant):
            return isinstance(node.value, int)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return check(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return check(node.left) and check(node.right)
        return False

    if not check(tree):
        raise ValueError("not a panic-free bitwise expression: " + text)
    return tree


def variables(tree):
    return sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name)},
                  key=lambda n: int(n[1:]))


def evaluate(tree, env, bits):
    mask = (1 << bits) - 1

    def ev(node):
        if isinstance(node, ast.Name):
            return env[node.id] & mask
        if isinstance(node, ast.Constant):
            return node.value & mask
        if isinstance(node, ast.UnaryOp):
            return (-ev(node.operand)) & mask
        left = ev(node.left)
        right = ev(node.right)
        if isinstance(node.op, ast.BitAnd):
            return left & right
        if isinstance(node.op, ast.BitOr):
            return left | right
        if isinstance(node.op, ast.BitXor):
            return left ^ right
        raise AssertionError(node)

    return ev(tree)


def node_text(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.UnaryOp):
        return "(-" + node_text(node.operand) + ")"
    return "(" + node_text(node.left) + " " + OPS[type(node.op)][0] + " " + node_text(node.right) + ")"


def node_size(node):
    return sum(1 for _ in ast.walk(node))


def replacements(tree):
    proper = []
    for node in ast.walk(tree):
        if node is not tree and isinstance(node, (ast.Name, ast.Constant, ast.BinOp)):
            if isinstance(node, ast.BinOp) and type(node.op) not in OPS:
                continue
            proper.append(node)
    proper.extend([ast.Constant(value=0), ast.Constant(value=-1)])
    unique = {}
    for node in proper:
        text = node_text(node)
        if text != node_text(tree) and node_size(node) < node_size(tree):
            unique[text] = node
    return [unique[key] for key in sorted(unique, key=lambda k: (node_size(unique[k]), k))]


def smt_text(tree, replacement, bits):
    names = variables(tree) + [v for v in variables(replacement) if v not in variables(tree)]

    def term(node):
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Constant):
            return "(_ bv%d %d)" % (node.value % (1 << bits), bits)
        if isinstance(node, ast.UnaryOp):
            return "(bvneg %s)" % term(node.operand)
        return "(%s %s %s)" % (OPS[type(node.op)][1], term(node.left), term(node.right))

    declarations = "".join("(declare-const %s (_ BitVec %d))\n" % (v, bits) for v in names)
    return ("; mined candidate: unsat proves equivalence\n(set-logic QF_BV)\n"
            + declarations + "(assert (not (= " + term(tree) + " " + term(replacement)
            + ")))\n(check-sat)\n")


def exhaustive_proof(tree, replacement, bits):
    names = sorted(set(variables(tree) + variables(replacement)),
                   key=lambda n: int(n[1:]))
    if len(names) > 2:
        return None  # keep the built-in decision path bounded
    domain = range(1 << bits)
    for values in itertools.product(domain, repeat=len(names)):
        env = dict(zip(names, values))
        if evaluate(tree, env, bits) != evaluate(replacement, env, bits):
            return False
    return True


def external_proof(solver, smt):
    proc = subprocess.run([solver, "-in"], input=smt, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=60)
    text = clean_text(proc.stdout + proc.stderr).strip()
    if proc.returncode != 0:
        raise RuntimeError("solver failed: " + text)
    if text.startswith("unsat"):
        return True
    if text.startswith("sat"):
        return False
    raise RuntimeError("solver did not decide candidate: " + text)


def fides_i64_literal(value):
    # The lexer treats a decimal literal as a positive i64 before unary minus;
    # spell MIN through an in-range subtraction instead of a raw 2**63 token.
    if value == -(1 << 63):
        return "(-9223372036854775807 - 1)"
    return str(value)


def differential_source(tree, replacement, ty):
    bits = int(ty[1:])
    names = sorted(set(variables(tree) + variables(replacement)),
                   key=lambda n: int(n[1:]))
    params = ", ".join("%s: %s" % (v, ty) for v in names)
    lines = ["// Generated by om215-mine-gate.py; do not enable a rule from this file.",
             "fn probe(%s) -> i64 {" % params,
             "    if (%s) == (%s) {" % (node_text(tree), node_text(replacement)),
             "        return 1;", "    }", "    return 0;", "}",
             "fn main() -> i64 {", "    var failures: i64 = 0;"]
    if bits == 8:
        domains = [range(-128, 128)] * len(names)
    else:
        lo = -(1 << (bits - 1))
        hi = (1 << (bits - 1)) - 1
        values = sorted(set((lo, lo + 1, -1025, -1024, -1023, -17, -16, -15,
                             -3, -2, -1, 0, 1, 2, 3, 15, 16, 17, 1023, 1024,
                             1025, hi - 1, hi)))
        values = [v for v in values if lo <= v <= hi]
        domains = [values] * len(names)
    # Recursively emit nested loops.  There are at most two variables from the
    # bounded solver path; external-solver rows keep the same directed limit.
    if len(names) > 2:
        raise ValueError("differential gate supports at most two leaves")
    counters = []
    for depth, domain in enumerate(domains):
        counter = "n%d" % depth
        counters.append(counter)
        indent = "    " * (depth + 1)
        if isinstance(domain, range):
            lines.append(indent + "var %s: i64 = %d;" % (counter, domain.start))
            lines.append(indent + "while %s < %d {" % (counter, domain.stop))
        else:
            lines.append(indent + "var values%d: Vec<i64> = Vec::new();" % depth)
            for value in domain:
                lines.append(indent + "values%d.push(%s);" % (depth, fides_i64_literal(value)))
            lines.append(indent + "var %s: i64 = 0;" % counter)
            lines.append(indent + "while %s < values%d.len() {" % (counter, depth))
    indent = "    " * (len(names) + 1)
    args = []
    for depth, name in enumerate(names):
        value = counters[depth]
        if bits != 8:
            value = "values%d.get(%s)" % (depth, counters[depth])
        args.append("(%s as %s)" % (value, ty))
    lines.append(indent + "if probe(%s) == 0 {" % ", ".join(args))
    lines.append(indent + "    failures = failures + 1;")
    lines.append(indent + "}")
    for depth in reversed(range(len(names))):
        indent = "    " * (depth + 1)
        lines.append(indent + "    %s = %s + 1;" % (counters[depth], counters[depth]))
        lines.append(indent + "}")
    lines += ["    println(failures);", "    return failures;", "}", ""]
    return "\n".join(lines)


def differential_check(fid, path, tree, replacement, ty):
    path.write_text(differential_source(tree, replacement, ty), encoding="utf-8", newline="\n")
    rc, stdout, stderr, _ms = run([fid, "run", path], env={
        "FID_C_REACH": "1", "FID_C_IROPT": "0",
        "FID_IROPT_OFF": "", "FID_IROPT_ON": "",
    })
    if rc != 0 or clean_text(stdout) != "0\n":
        return False, "rc=%d stdout=%r stderr=%r" % (rc, stdout, stderr)
    return True, "generated Fides differential inputs agree"


def self_test(fid, out):
    out.mkdir(parents=True, exist_ok=True)
    original = parse_expression("(v0 & 3) & v0")
    good = parse_expression("v0 & 3")
    bad = parse_expression("0")
    if exhaustive_proof(original, bad, 8) is not False:
        raise AssertionError("exhaustive solver accepted an injected wrong rewrite")
    if exhaustive_proof(original, good, 8) is not True:
        raise AssertionError("exhaustive solver rejected a valid rewrite")
    obligation = out / "self-test.smt2"
    obligation.write_text(smt_text(original, good, 8), encoding="utf-8", newline="\n")
    ok, detail = differential_check(fid, out / "self-test.fd", original, good, "i8")
    if not ok:
        raise AssertionError("valid proposal failed differential gate: " + detail)
    print("ok: valid i8 proposal passed exhaustive solver and Fides differential gate")
    wide_source = differential_source(original, good, "i64")
    if "push(-9223372036854775808)" in wide_source:
        raise AssertionError("generated raw out-of-range i64 minimum literal")
    ok, detail = differential_check(fid, out / "self-test-i64.fd", original, good, "i64")
    if not ok:
        raise AssertionError("i64 boundary differential gate failed: " + detail)
    print("ok: i64 directed boundaries, including MIN, passed differential gate")
    print("ok: injected `... = 0` proposal rejected before differential execution")


def read_rows(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("expression\t"):
        raise ValueError("missing miner TSV header")
    for line in lines[1:]:
        fields = line.split("\t")
        if len(fields) != 5:
            raise ValueError("malformed miner row: " + line)
        if fields[4] != "unvalidated":
            raise ValueError("gate input must be unvalidated: " + line)
        yield fields


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fid", help="compiler (default: FID or release/fid.exe)")
    parser.add_argument("--input", type=Path, help="miner TSV")
    parser.add_argument("--out", type=Path, default=ROOT / "build/om215")
    parser.add_argument("--solver", help="SMT-LIB solver executable")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    fid = find_fid(args.fid)
    if not fid.is_file():
        print("FAIL: compiler not found: %s" % fid)
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    if args.self_test:
        self_test(fid, args.out)
        return 0
    if not args.input:
        parser.error("--input is required without --self-test")
    solver = args.solver or shutil.which("z3") or shutil.which("cvc5")
    validated = []
    pending = rejected = 0
    for number, (expr, ty, count, functions, _status) in enumerate(read_rows(args.input), 1):
        if ty not in ("i8", "i16", "i32", "i64"):
            pending += 1
            continue
        try:
            tree = parse_expression(expr)
        except ValueError:
            pending += 1
            continue
        for replacement in replacements(tree):
            proposal = node_text(replacement)
            bits = int(ty[1:])
            smt = smt_text(tree, replacement, bits)
            proof_path = args.out / ("candidate-%04d.smt2" % number)
            proof_path.write_text(smt, encoding="utf-8", newline="\n")
            if bits == 8:
                proved = exhaustive_proof(tree, replacement, bits)
                proof_kind = "exhaustive-bv8"
            elif solver:
                proved = external_proof(solver, smt)
                proof_kind = "smt"
            else:
                proved = None
            if proved is False:
                rejected += 1
                continue
            if proved is None:
                pending += 1
                continue
            ok, detail = differential_check(fid, args.out / ("candidate-%04d.fd" % number),
                                            tree, replacement, ty)
            if not ok:
                rejected += 1
                print("FAIL differential: %s = %s: %s" % (expr, proposal, detail))
                continue
            validated.append((expr, ty, count, functions, proposal, proof_kind, "validated"))
            break  # simplest validated replacement for this residual expression
    output = args.out / "proposals.tsv"
    text = "expression\ttype\tcount\tfunctions\tproposal\tproof\tstatus\n"
    text += "".join("\t".join(row) + "\n" for row in validated)
    output.write_text(text, encoding="utf-8", newline="\n")
    print("OM215: %d validated proposals, %d rejected candidates, %d pending; %s" %
          (len(validated), rejected, pending, output))
    return 0


if __name__ == "__main__":
    sys.exit(main())

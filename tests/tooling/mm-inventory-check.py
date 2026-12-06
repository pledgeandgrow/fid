#!/usr/bin/env python3
"""Consistency check for docs/reference/memory-maturity-inventory.md.

Static and cheap: verifies that the source anchors cited by the
MM81/MM51/MM61 inventory still exist. Not a performance or correctness gate
for the mechanisms themselves.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace") as fh:
        return fh.read()


def need(text, needle, where, errors):
    if needle not in text:
        errors.append("%s: missing %r" % (where, needle))


def main():
    errors = []
    codegen = read("compiler/codegen_c.fd")
    compiler = read("compiler/compiler.fd")
    irser = read("compiler/ir_ser.fd")
    inc = read("compiler/inc.fd")
    nat = read("compiler/nat_ir.fd")
    doc = read("docs/reference/memory-maturity-inventory.md")
    bench = read("bench/compile-mem-baseline.txt")

    for needle in [
        "cg_live_graph",
        "cg_compute_bare_prims",
        "fn emit_string_consts",
        "string_const_index",
        "g_cg_live_globals",
        "g_cg_wo_globals",
        "FID_C_PRUNE_DIAG",
        "//@FN ",
    ]:
        need(codegen, needle, "compiler/codegen_c.fd", errors)

    for needle in ["fn astcache_save", "fn astcache_load", "fid-ast-", "fn imp_load", "fn imp_save", "fid-imp-"]:
        need(compiler, needle, "compiler/compiler.fd", errors)
    for needle in [
        "pub fn irc_begin",
        "pub fn irc_lookup",
        "pub fn irc_record",
        "pub fn irc_finish",
        "MEC_MAGIC",
        "IMC_MAGIC",
        "FID_IROCACHE_VERIFY",
    ]:
        need(irser, needle, "compiler/ir_ser.fd", errors)

    for needle in ["pub fn inc_compiler_hash", "pub fn inc_build_key", "pub fn inc_unit_build_key", "fides-stamp-fd 2"]:
        need(inc, needle, "compiler/inc.fd", errors)
    for needle in ["fn nc_key_of", "fn nc_replay", "FID_FNCACHE", "nc_cfg_salt"]:
        need(nat, needle, "compiler/nat_ir.fd", errors)

    ir = read("compiler/ir.fd")
    for needle in [
        "pub inst_at: Vec<i64>",
        "pub fn_index: i64",
        "pub str_index: i64",
        "pub value_metas: Vec<ValueIdMeta>",
        "pub fn IrFunction_get_inst",
        "pub fn IrFunction_lookup_local",
    ]:
        need(ir, needle, "compiler/ir.fd", errors)

    iropt = read("compiler/iropt.fd")
    for needle in ["pub fn iro_fold_identical", "fn iro_icf_candidate", "fn iro_icf_bytes"]:
        need(iropt, needle, "compiler/iropt.fd", errors)

    mono = read("compiler/mono.fd")
    for needle in ["pub fn mangle", "mono_share_setup", "FID_MONO_SHARE_OFF", "FID_MONO_STATS"]:
        need(mono, needle, "compiler/mono.fd", errors)

    om200 = read("tests/tooling/om200-instance-coalesce-audit.py")
    for needle in ["def audit", "def normalized"]:
        need(om200, needle, "tests/tooling/om200-instance-coalesce-audit.py", errors)

    for needle in [
        "MM31 — compact numeric IR IDs inventory",
        "MM71 — duplicate-instance coalescing inventory",
        "MM81 — generated-C reduction inventory",
        "MM51 — serialization-boundary inventory",
        "MM61 — incremental function-level compilation inventory",
        "mechanisms themselves are mature",
    ]:
        need(doc, needle, "docs/reference/memory-maturity-inventory.md", errors)

    for row in ["check@compiler/main.fd", "dump-c@compiler/main.fd", "emit@compiler/main.fd", "emit@gen:100000"]:
        need(bench, row, "bench/compile-mem-baseline.txt", errors)

    if re.search(r"\bTODO\b|\bTBD\b|fill me", doc, re.I):
        errors.append("memory-maturity-inventory.md contains placeholder text")

    if errors:
        for e in errors:
            print("FAIL", e)
        return 1
    print("mm-inventory-check: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

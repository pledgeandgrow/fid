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

    lower = read("compiler/lower.fd")
    # MM41 (the mid-end's copies: update-in-place passes) and MM91
    # (reachability and ownership-copy reduction), both Dec 18.
    iropt_me = read("compiler/iropt_me.fd")
    tv = read("compiler/tv.fd")
    egraph = read("compiler/egraph.fd")
    rules = read("compiler/rules.fd")
    ssa = read("compiler/ssa.fd")
    checks = read("compiler/checks.fd")
    irverify = read("compiler/irverify.fd")
    reach = read("compiler/reach.fd")
    mainfd = read("compiler/main.fd")
    for needle in [
        "fn iro_time",
        "var f: IrFunction = entry.func",
        "fn iro_verify_each",
        "fn iro_verify_fn_each",
        "FID_IROCACHE",
        "IRO_VSROA_MAX",
    ]:
        need(iropt, needle, "compiler/iropt.fd", errors)
    for needle in ["pub fn ime_function_passes", "IME_DEFAULT_ON"]:
        need(iropt_me, needle, "compiler/iropt_me.fd", errors)
    for needle in ["pub fn tv_snapshot", "pub fn tv_before", "pub fn tv_mod_before"]:
        need(tv, needle, "compiler/tv.fd", errors)
    for needle in ["pub fn egraph_run", "fn eg_function", "fn eg_rebuild", "FID_EGRAPH_MAX_NODES"]:
        need(egraph, needle, "compiler/egraph.fd", errors)
    need(rules, "pub fn rules_run", "compiler/rules.fd", errors)
    need(ssa, "pub fn ssa_round_trip", "compiler/ssa.fd", errors)
    need(checks, "pub struct IroCfg", "compiler/checks.fd", errors)
    need(irverify, "fn ir_verify", "compiler/irverify.fd", errors)
    for needle in ["pub fn reach_keep_set", "FID_LOWER_ALL", "FID_REACH_SHARP"]:
        need(reach, needle, "compiler/reach.fd", errors)
    for needle in [
        "pub var g_lower_keep",
        "Lowerer_rc_own_value",
        "fn lw_rc_cancel_pairs",
        "fn lw_rc_stack_vecs",
    ]:
        need(lower, needle, "compiler/lower.fd", errors)
    for needle in ["fn c_reach_keep_set", "FID_C_REACH", "FID_C_REGISTER_ALL"]:
        need(compiler, needle, "compiler/compiler.fd", errors)
    need(mainfd, "fn lw_keep_set", "compiler/main.fd", errors)
    for needle in ["pub fn ir_dfe_root", "fn ir_data_named_fns"]:
        need(ir, needle, "compiler/ir.fd", errors)
    for needle in [
        "fn cg_live_graph",
        "fn cg_is_live",
        "fn cg_runtime_root",
        "fn cg_reach_audit",
        "fn cg_fast_body_callees",
        "var g_c_file: bool = true;",
        "var g_c_env: bool = true;",
        "cg_read_prune_env",
        "FID_C_RT_ROOTS",
        "FID_C_STR_ROOTS",
    ]:
        need(codegen, needle, "compiler/codegen_c.fd", errors)
    for needle in [
        "MM41 — update-in-place passes inventory",
        "MM41 measurement baseline",
        "MM91 — precise reachability and ownership-copy reduction inventory",
        "MM91 measurement baseline",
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

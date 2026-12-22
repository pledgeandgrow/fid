#!/usr/bin/env python3
"""Consistency check for docs/reference/memory-maturity-inventory.md.

Static and cheap: verifies that the source anchors cited by the
MM1/MM11/MM21/MM31/MM51/MM61/MM71/MM81 inventory still exist. Not a
performance or correctness gate for the mechanisms themselves.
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
    lower = read("compiler/lower.fd")
    pe_stubs = read("compiler/pe_ir_stubs.fd")
    native_sys = read("stdlib/linux_runtime/sys.fd")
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

    sym = read("compiler/sym.fd")
    for needle in [
        "pub fn sym_intern",
        "pub fn sym_intern_literal",
        "p_shared_alloc(32)",
        "FID_STR_INTERN",
        "FID_STR_INTERN_STATS",
        "sym_has_nul",
    ]:
        need(sym, needle, "compiler/sym.fd", errors)
    lexer = read("compiler/lexer.fd")
    for needle in ["sym_intern(", "sym_intern_literal("]:
        need(lexer, needle, "compiler/lexer.fd", errors)

    ir = read("compiler/ir.fd")
    for needle in [
        "pub fn ir_type_key",
        "pub fn ir_type_intern",
        "pub fn ir_type_id",
        "pub fn ir_type_intern_close",
        "g_ir_type_lock",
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
    for needle in [
        "pub fn mangle",
        "pub fn mono_type_key",
        "pub fn mono_function_key",
        "pub fn mono_method_key",
        "pub seen_ids: Vec<i64>",
        "g_mono_key_lock",
        "pub fn mono_instance_key_close",
        "mono_share_setup",
        "FID_MONO_SHARE_OFF",
        "FID_MONO_STATS",
    ]:
        need(mono, needle, "compiler/mono.fd", errors)

    for needle in [
        "pub fn fn_arena_begin",
        "pub fn fn_arena_end",
        "pub fn fn_arena_keep_words",
        "pub fn fn_arena_keep_str",
        "pub fn fn_arena_close",
        "FID_FN_ARENA",
    ]:
        need(inc, needle, "compiler/inc.fd", errors)
    for needle in ["fn_arena_begin()", "fn_arena_keep_words", "ng_mir_alloc_body"]:
        need(nat, needle, "compiler/nat_ir.fd", errors)
    # The lowering arena wrapper was measured and rejected; only the original
    # analysis remains. Its removed body wrapper is deliberately not an anchor.
    need(lower, "fn lw_rc_use_counts(f: &IrFunction)", "compiler/lower.fd", errors)
    need(pe_stubs, 'names.push("p_intern_str")', "compiler/pe_ir_stubs.fd", errors)
    need(native_sys, "pub fn pert_intern_str", "stdlib/linux_runtime/sys.fd", errors)

    om200 = read("tests/tooling/om200-instance-coalesce-audit.py")
    for needle in ["def audit", "def normalized"]:
        need(om200, needle, "tests/tooling/om200-instance-coalesce-audit.py", errors)

    for needle in [
        "MM1 — interned strings and symbols inventory",
        "MM11 — interned types and monomorphization keys inventory",
        "MM21 — arena allocation inventory",
        "MM31 — compact numeric IR IDs inventory",
        "MM71 — duplicate-instance coalescing inventory",
        "MM81 — generated-C reduction inventory",
        "MM51 — serialization-boundary inventory",
        "MM61 — incremental function-level compilation inventory",
        "mechanisms themselves are mature",
    ]:
        need(doc, needle, "docs/reference/memory-maturity-inventory.md", errors)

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
    for needle in ["pub fn ir_dfe_root", "fn ir_data_named_fns", "pub fn ir_generated_body_callees"]:
        need(ir, needle, "compiler/ir.fd", errors)
    for needle in [
        "fn cg_live_graph",
        "fn cg_is_live",
        "fn cg_runtime_root",
        "fn cg_reach_audit",
        "ir_generated_body_callees(why_caller)",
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

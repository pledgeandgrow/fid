#!/usr/bin/env python3
"""hidden-inputs.py: the hidden inputs of a build and the cache keys that
hold them (docs/roadmap/optimisation-roadmap.md OM86).

A build's bytes depend on its source, the compiler, the command line and
the environment. Every cache that replays a build or a piece of one must
hold, in its key, each input that changes what it replays. This script:

  1. scans compiler/*.fd for every environment variable read: the readers
     (env_or_empty, env_var, p_getenv, getenv, getenv__raw), the wrappers
     around them (a function whose `name: str` parameter goes to a reader:
     found by the scan, e.g. nat_env_str, th_env, imc_env_h), and lists of
     names read in a loop (`vars.push("FID_INCLUDE")` beside a read of
     `vars.get(i)`);
  2. scans compiler/*.fd for every command-line flag (has_flag,
     get_flag_value, argv_has, nc_argv_has, `a == "--x"`,
     `str_starts_with(a, "--x=")`);
  3. classifies each with the reviewed tables ENV and FLAGS below (a reason
     per entry): "out" changes what a build emits or accepts, "host" is a
     property of the machine the compiler runs on (a cross-host difference,
     documented rather than keyed), "no" changes no output (caches, stats,
     traces, parallelism with the same output, other commands);
  4. finds what each cache's key holds (CACHES below: the functions that
     compute the key, followed through the functions they call, the
     globals they read and, for a key made in the middle of a function,
     the local values it is made of), and prints every output-affecting
     input a cache that replays its stage does not hold.

    python3 scripts/hidden-inputs.py                 print the report
    python3 scripts/hidden-inputs.py --write docs/verification/hidden-inputs.md
    python3 scripts/hidden-inputs.py --check         exit 1 on an unreviewed
                                                     name or a missing input
    python3 scripts/hidden-inputs.py --json          the findings as JSON
    python3 scripts/hidden-inputs.py --switches      the output-affecting
                                                     inputs, for repro-check.sh

The scan is textual (no type information): the coverage of a key made of
locals is followed within one function, and a global counts as held when
the key's code reads it. It reads files only.
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BASE_READERS = ["env_or_empty", "env_var", "p_getenv", "getenv", "getenv__raw"]
# Functions that write a variable, not read it.
NOT_READERS = {"env_override_set", "run_set_env", "p_setenv", "set_env"}

# ---------------------------------------------------------------------------
# Stages. A variable or flag names the stages whose output it changes; a
# cache names the stages it replays.
#   parse   lexing and parsing (the AST)        check  accept / reject
#   mono    monomorphization                    lower  AST -> IR
#   iropt   the IR optimizer (iropt, iropt_me)  rules  the rewrite rules
#   egraph  the e-graph
#   nat     nat_ir machine code (Linux, --nat)  pe     pe_ir machine code
#   c       the C generator                     cc     the C compiler's
#                                                      command line
#   link    what is linked, image layout        dbg    debug info (PDB/DWARF)
#   tv      translation validation (--validate) wasm   the WASM generator
#   thumb   Cortex-M Thumb-2
# ---------------------------------------------------------------------------
ALL_STAGES = {"parse", "check", "mono", "lower", "iropt", "rules", "egraph", "nat", "pe",
              "c", "cc", "link", "dbg", "tv", "wasm", "thumb"}

# ---------------------------------------------------------------------------
# ENV: name -> (class, stages, reason). Reviewed Dec 4 by reading each read.
# ---------------------------------------------------------------------------
R = "in inc_build_env_names"
ENV = {
    # -- the C compiler and its flags -----------------------------------
    "CC": ("out", "cc", "the C compiler ccompile runs; in the stamp (inc_key_env with_cc) and the artifact store's tool"),
    "FIDES_CC_OPT": ("out", "cc", "the C compiler's -O level; " + R),
    "FIDES_CFLAGS": ("out", "cc", "extra C compiler flags; " + R),
    "FIDES_NO_REPRO": ("out", "cc", "drops the reproducibility flags (-ffile-prefix-map, SOURCE_DATE_EPOCH); " + R),
    "FIDES_BUILD_VIA_C": ("out", "c", "emit/build through C instead of the native backend; " + R),
    "FIDES_COW_CHECK": ("out", "lower", "copy-on-write checks in lowered code; " + R),
    "FID_C_GC": ("out", "cc,link", "FID_C_GC=0 drops -ffunction-sections/--gc-sections from the C link (main.fd): other image bytes"),
    "FID_LIB_PATH": ("out", "link", "adds -L<dir> for a pact's `link` library (main.fd): which library is linked"),
    "SOURCE_DATE_EPOCH": ("out", "cc", "kept when set, else 0 is put in front of the C compiler (main.fd repro_env_prefix): timestamps in the image"),
    "FID_INCLUDE": ("out", "parse,c", "where @import(\"x.h\") finds a system header (compiler.fd cc_system_include_dirs)"),
    "C_INCLUDE_PATH": ("out", "parse,c", "as FID_INCLUDE, after it"),
    "INCLUDE": ("out", "parse,c", "MSVC's header path, as FID_INCLUDE, after it"),
    # -- pass selection --------------------------------------------------
    "FID_IROPT_OFF": ("out", "iropt,rules,egraph,nat", "IR optimizer passes off; " + R),
    "FID_IROPT_ON": ("out", "iropt,egraph,nat", "opt-in IR optimizer passes (egskel, egplace in the e-graph); " + R),
    "FID_INLINE2_LIMITS": ("out", "iropt", "the second inliner's limits (iropt_me); " + R),
    "FID_SWITCH": ("out", "iropt,lower", "switch lowering choice (ir.fd, iropt); " + R),
    "FID_NAT_OFF": ("out", "nat,rules,egraph", "machine-layer passes off; " + R),
    "FID_NAT_ON": ("out", "nat", "opt-in machine-layer passes (greedy, pie); " + R),
    "FID_NAT_FAST": ("out", "nat", "the fast allocator; " + R),
    "FID_NAT_FRAMES": ("out", "nat", "frame records; " + R),
    "FID_NAT_DEBUG": ("out", "nat,dbg", "the machine layer's debug build; " + R),
    "FID_NAT_DWARF": ("out", "nat,dbg", "DWARF sections; " + R),
    "FID_NAT_LINES": ("out", "nat,dbg", "line rows; " + R),
    "FID_NAT_LIBPATH": ("out", "link", "where nat_obj finds libraries to import from; " + R),
    "FID_NAT_MUTATE": ("out", "nat,rules,egraph", "a fault put in on purpose (mutation testing); " + R),
    "FID_NAT_REJECT": ("out", "check", "rejects a host build the machine layer cannot make; " + R),
    "FID_PE_REJECT": ("out", "check", "makes up a pe_ir failure, so the build is made again unpruned; " + R),
    "FID_RULES_ON": ("out", "nat", "named in nat_ir's salt and the registry; nothing else reads it now (rules.fd ru_on reads FID_NAT_OFF and --no-pass); " + R),
    "FID_RULES_OFF": ("out", "rules,nat", "rewrite rules off; " + R),
    "FID_EGRAPH_OFF": ("out", "egraph,nat", "e-graph passes off; " + R),
    "FID_LIBFACTS": ("out", "iropt,nat", "library facts file read by iropt and nat_ir; " + R),
    "FID_LIBFACTS_IN": ("out", "iropt,nat", "library facts written/read; " + R),
    "FID_VERIFY": ("out", "check,lower,nat", "IR verifier and allocation checker (stop a bad build; lowering keeps extra facts); " + R),
    "FID_VERIFY_INJECT": ("out", "iropt", "a fault put in on purpose for the verifier; " + R),
    "FID_MAC_IDENTIFIER": ("out", "link", "the code signature's identifier in a Mach-O image (nat_obj.fd)"),
    "FID_MAC_HARDENED": ("out", "link", "the hardened-runtime flag of the code signature (nat_obj.fd)"),
    "FID_MAC_ENTITLEMENTS": ("out", "link", "entitlements embedded in the code signature (nat_obj.fd)"),
    "FID_MAC_SIGN_KEY": ("out", "link", "private key used for the Mach-O CMS signature (nat_obj.fd)"),
    "FID_MAC_SIGN_CERT": ("out", "link", "certificate embedded in the Mach-O CMS signature (nat_obj.fd)"),
    "FID_THUMB_BOARD": ("out", "thumb", "the Cortex-M board when no --board is given (nat_thumb.fd): memory map of the image"),
    "FID_THUMB_FLAT": ("out", "thumb", "FID_THUMB_FLAT=1 writes raw flash contents instead of the image (nat_thumb.fd)"),
    # -- validation ------------------------------------------------------
    "FID_VALIDATE": ("out", "tv,check", "translation validation (can fail a build); " + R),
    "FID_VALIDATE_SMT": ("out", "tv,check", "validation through z3; " + R),
    "FID_TV_PAIRS": ("out", "tv", "which pairs are validated; " + R),
    "FID_TV_INJECT": ("out", "tv,iropt", "a fault put in on purpose; " + R),
    "FID_TV_INJECT_IN": ("out", "tv,iropt", "where the fault goes; " + R),
    "FID_TV_INJECT_KIND": ("out", "tv,iropt", "FID_TV_INJECT_KIND=float: the injected fault is a float one (tv.fd); goes with FID_TV_INJECT"),
    "FID_TV_LOG": ("no", "", "a log of validation (tv.fd), no output change"),
    "FID_TV_SELFTEST": ("no", "", "tv's self test command"),
    "FID_TV_SELFTEST_TRACE": ("no", "", "trace of the self test"),
    "FID_TV_TRACE": ("no", "", "trace of validation"),
    # -- lowering --------------------------------------------------------
    "FID_REGION_ARENA": ("out", "lower", "regions freed in one step (proposal 0005); " + R),
    "FID_REGION_DEBUG": ("out", "lower", "region debug checks in lowered code; " + R),
    "FID_OWN_MOVE_OFF": ("out", "lower", "ownership moves off; " + R),
    "FID_OWN_PAYLOAD": ("out", "lower", "an enum owns a plain struct payload's heap copy; " + R),
    "FID_MATCH_TAG_ONCE": ("out", "lower", "a match reads its enum's tag once; " + R),
    "FID_DROP_EARLY": ("out", "lower", "a str, Vec or map local is dropped after its last use; " + R),
    "FID_RC_SLOTS_OFF": ("out", "lower", "drop slots off; " + R),
    "FID_EV6_STATIC": ("out", "lower", "static event loops; " + R),
    "FID_LOWER_ALL": ("out", "lower,nat,pe", "lower everything, not only what reach finds; " + R),
    "FID_MONO_SHARE_OFF": ("out", "mono", "instances not shared; " + R),
    "FID_PGO_BLOCKS": ("out", "lower,nat", "PGO block counters; " + R),
    "FID_UPSERT_OFF": ("out", "lower", "FID_UPSERT_OFF=1 lowers a map upsert as written, two probes (lower.fd); " + R),
    "FID_SCOPE_EXEC_OFF": ("out", "lower", "FID_SCOPE_EXEC_OFF=1 lowers a scoped spawn to p_thread_spawn, as before (lower.fd lw_scope_exec_on)"),
    "FID_INIT_PRUNE": ("out", "lower,c", "unobservable initializers of private globals dropped (OM108); " + R),
    # -- accept / reject -------------------------------------------------
    "FID_ENSURE_OFF": ("out", "parse", "no run-time `given`/`ensure` checks: the parser leaves them out of the AST (parser.fd pd_ensure_off); " + R),
    "FID_TC_LOOSE": ("out", "check", "a looser type check; " + R),
    "FID_UNSAFE_COMPILER": ("out", "check", "the compiler's own unsafe allowances; " + R),
    "FID_CAP_TRANSITIVE": ("out", "check", "transitive capability check; " + R),
    "FID_LOCKCHECK": ("out", "check", "lock-order check; " + R),
    "FID_CT_FALLBACK": ("out", "lower", "comptime fallback to run time; " + R),
    "FID_CT_FUEL": ("out", "lower,check", "comptime fuel (a limit can fail or fold); " + R),
    "FID_AUTOGRAD": ("out", "lower", "FID_AUTOGRAD=tape leaves every grad block on the run-time tape (autograd.fd, AI68); " + R),
    # -- the C generator -------------------------------------------------
    "FID_C_CT_OFF": ("out", "c,check", "the C path's constant-time check off; " + R),
    "FID_C_LT_OFF": ("out", "c", "line tables off; " + R),
    "FID_C_PRUNE": ("out", "c", "C pruning; " + R),
    "FID_C_REACH": ("out", "c", "reachability on the C path; " + R),
    "FID_C_LINE_MARKS": ("out", "c", "#line marks; " + R),
    "FID_C_OFF": ("out", "c", "the C generator's shape switches (OM42/OM78); " + R),
    "FID_C_ON": ("out", "c", "the C generator's opt-in switches (OM64 castsame); " + R),
    "FID_C_IROPT": ("out", "iropt,c", "the IR optimizer on the C path (OM21); " + R),
    "FID_C_REGISTER_ALL": ("out", "c", "every function registered dynamically (OM31); " + R),
    "FID_C_INIT_ROOTS": ("out", "c", "pruning roots (OM38); " + R),
    "FID_C_RT_ROOTS": ("out", "c", "the map runtime as roots (OM15); " + R),
    "FID_C_STR_ROOTS": ("out", "c", "string runtime roots; " + R),
    "FID_C_WO_GLOBALS": ("out", "c", "write-only globals; " + R),
    "FID_C_DYN_ALL": ("out", "c", "every _<method> kept for dyn (OM17); " + R),
    "FID_C_LINE_ALL": ("out", "c,dbg", "-g line stores everywhere (OM72); " + R),
    "FID_C_PRUNE_DROP": ("out", "c", "pruned definitions dropped; " + R),
    "FID_C_DEF_DROP": ("out", "c", "definitions left out on purpose (OM119 test hook); " + R),
    "FID_C_PRUNE_DIAG": ("no", "", "prints why the C generator pruned"),
    "FID_REACH_ANN_ALL": ("out", "lower,c,nat,pe", "every annotated function a reach root (FC15); " + R),
    "FID_REACH_CORE": ("out", "lower,c,nat,pe", "core functions roots only when the compiler names them (OM13); " + R),
    # -- pe_ir -----------------------------------------------------------
    "FID_PE_RULES": ("out", "pe", "rules and e-graph on pe_ir's emit (FC114); " + R),
    "FID_PE_OFF": ("out", "pe", "pe_ir passes off; " + R),
    "FID_PE_CT_OFF": ("out", "pe,check", "pe_ir's J7 constant-time check off; " + R),
    "FID_PE_SYMS": ("out", "pe,link", "COFF symbols; " + R),
    "FID_PE_DEBUG": ("out", "pe,nat,dbg", "a debug build's line tables (pe_ir, nat_ir); " + R),
    "FID_PE_PRUNE": ("out", "pe,link", "pe_ir pruning; " + R),
    "FID_PE_TEST_UNPLACED": ("out", "pe", "a test hook leaving a label unplaced; " + R),
    "FID_PE_NX": ("out", "link", "the PE header's NX_COMPAT flags (FC95); " + R),
    "PE_DUMP_FN": ("no", "", "prints a function's pe_ir code; it also keeps the function out of the function cache (pe_ir.fd: no stale replay)"),
    "FID_PE_ASLR_STATS": ("no", "", "ASLR relocation statistics (pe_ir.fd)"),
    "FID_PE_RELAX_STATS": ("no", "", "branch relaxation statistics (pe_ir.fd)"),
    "FID_PE_DEBUG_RA": ("no", "", "prints pe_ir's allocation"),
    "FID_PE_INL_TRACE": ("no", "", "inliner trace"),
    "FID_PE_FNCACHE_STATS": ("no", "", "function cache statistics"),
    "FID_PE_FNCACHE_VERIFY": ("no", "", "checks function cache hits, same bytes"),
    "FID_PE_PAR": ("no", "", "parallel pe_ir code generation, same bytes"),
    "FID_MEM_EARLY": ("no", "", "frees syntax trees and IR early, same bytes"),
    "FID_MEMORY": ("no", "", "low or auto: how much memory a build uses, same bytes"),
    "FID_MAX_MEMORY": ("no", "", "memory target of a build, same bytes"),
    "FID_CACHE_SPILL": ("no", "", "when cache records go to disk, same bytes"),
    "FID_PE88_LIST": ("no", "", "lists functions (main.fd), no output change"),
    # -- debug info, host, image, WASM ------------------------------------
    "FID_DEBUG_PREFIX_MAP": ("out", "dbg", "paths in debug info; " + R),
    "FID_PDB": ("out", "dbg", "write a PDB; " + R),
    "FID_PDB_OUT": ("out", "dbg", "where the PDB goes (its name is in the image); " + R),
    "FID_HOST_ARCH": ("out", "nat,pe,link", "the host architecture the default target follows; " + R),
    "FID_IMAGE_ONLY": ("out", "link", "write the image only; " + R),
    "FID_WASM_MIR": ("out", "wasm", "WASM through the machine IR; " + R),
    "FID_WASM_SWITCH": ("out", "wasm", "WASM switch lowering; " + R),
    "FIDES_INC_DEBUG": ("no", "", "prints the incremental cache's decisions"),
    # -- caches: where they are and whether they are used (same output) --
    "FIDES_CAS": ("no", "", "remote artifact store address (inc.fd inc_cas_base); content-keyed"),
    "FIDES_CHECK_CORE": ("no", "", "checks core's bodies again; output the same"),
    "FIDES_INC_DISPATCH": ("no", "", "incremental front-end switch, same output (fc21 list)"),
    "FIDES_INC_EFFECTS": ("no", "", "incremental front-end switch, same output"),
    "FIDES_INC_EQ": ("no", "", "incremental front-end switch, same output"),
    "FIDES_INC_FLAT": ("no", "", "incremental front-end switch, same output"),
    "FIDES_INC_INSTANCES": ("no", "", "incremental front-end switch, same output"),
    "FIDES_INC_IR": ("no", "", "incremental front-end switch, same output"),
    "FIDES_INC_LAYOUTS": ("no", "", "incremental front-end switch, same output"),
    "FIDES_INC_OWN_NAMES": ("no", "", "incremental front-end switch, same output"),
    "FIDES_INC_SCOPE_DATA": ("no", "", "incremental front-end switch, same output"),
    "FIDES_NO_CACHE": ("no", "", "turns every cache off"),
    "FIDES_SEED_STORE": ("no", "", "a seed artifact store (content-keyed)"),
    "FIDES_SELF_HASH": ("no", "", "FIDES_SELF_HASH=exe: the compiler's identity from its bytes (stricter key)"),
    "FIDES_SELF_HASH_MEMO": ("no", "", "off: hash the executable every time"),
    "FID_ASTCACHE": ("no", "", "path of the checked-stdlib AST cache"),
    "FID_DEBUG_IRCACHE": ("no", "", "the IR cache in a debug build (same output)"),
    "FID_PRELIB": ("no", "", "path of the precompiled library (--quick)"),
    "FID_PRELIB_KEY": ("no", "", "the key a precompiled library is written with"),
    "FID_PRELIB_MAKE": ("no", "", "where a build writes the precompiled library"),
    "FID_FNCACHE": ("no", "", "path/switch of the per-function code caches"),
    "FID_IMPCACHE": ("no", "", "the import cache on/off"),
    "FID_IMPCACHE_DIR": ("no", "", "where the import cache is"),
    "FID_IRCACHE": ("no", "", "path/switch of the lowered-IR cache"),
    "FID_IRCACHE_STATS": ("no", "", "IR cache statistics"),
    "FID_IROCACHE": ("no", "", "the iropt per-function cache on/off"),
    "FID_IROCACHE_PRM": ("no", "", "FID_IROCACHE_PRM=0 turns the iropt cache off with paramrange (a cache switch)"),
    "FID_IROCACHE_STATS": ("no", "", "statistics"),
    "FID_IROCACHE_VERIFY": ("no", "", "verifies replayed entries"),
    "FID_MECACHE": ("no", "", "path/switch of the mid-end cache"),
    "FID_MECACHE_STATS": ("no", "", "statistics"),
    "FID_SERVE_IRCACHE": ("no", "", "`fid serve` keeps the IR cache in memory"),
    "FID_FN_ARENA": ("no", "", "per-function arena allocation in the compiler (memory only)"),
    # -- statistics, traces, dumps ----------------------------------------
    "FID_CB2": ("no", "", "a compile-time experiment switch with the same output (fc21 list)"),
    "FID_CB2_DEBUG": ("no", "", "its trace"),
    "FID_CRASH_REPORT": ("no", "", "where a compiler crash report goes"),
    "FID_CRASH_TEST": ("no", "", "makes the compiler crash on purpose (no artifact)"),
    "FID_CRASH_TRACE": ("no", "", "crash trace"),
    "FID_CT_FULL": ("no", "", "comptime substitution on every function (same output)"),
    "FID_EGRAPH_STATS": ("no", "", "statistics"),
    "FID_HOF_DBG": ("no", "", "debug print"),
    "FID_IROPT_STATS": ("no", "", "statistics"),
    "FID_IR_UNITS": ("no", "", "round-trips the IR through units (a check; same output)"),
    "FID_IV_DBG": ("no", "", "debug print"),
    "FID_MONO_FULL": ("no", "", "mono on every body (same output)"),
    "FID_MONO_STATS": ("no", "", "statistics"),
    "FID_NAT_DUMP": ("no", "", "prints a function's machine IR"),
    "FID_NAT_PAR": ("no", "", "parallel machine layer, same bytes"),
    "FID_NO_FAST_EXIT": ("no", "", "exits normally after writing the image"),
    "FID_PAR": ("no", "", "parallel front end, same output (SP9 checks it)"),
    "FID_PARSE_AHEAD": ("no", "", "parse the import closure ahead (same output)"),
    "FID_PP_VERIFY": ("no", "", "verifies the pretty printer"),
    "FID_PS_WHY": ("no", "", "explains a decision"),
    "FID_RANGE_WHY": ("no", "", "explains a decision"),
    "FID_REACH_WHY": ("no", "", "explains a decision"),
    "FID_AUTOGRAD_DUMP": ("no", "", "prints each grad block's fate (autograd.fd)"),
    "FID_RULE_STATS": ("no", "", "statistics"),
    "FID_SSA_DUMP": ("no", "", "dump"),
    "FID_VERSION_WHY": ("no", "", "explains a decision"),
    "FID_VSROA_DBG": ("no", "", "debug print"),
    "FID_ITASK_QUIET": ("no", "", "the interpreter's task messages (fid run)"),
    "FIDES_TRACE": ("no", "", "set for a child `fid run --trace-spans` (written, not a build input)"),
    "FIDES_TEST_NOW": ("no", "", "`fid test` clock"),
    "FIDES_TEST_SEED": ("no", "", "`fid test` seed"),
    "FIDES_SCHED_RANDOM": ("no", "", "a program's scheduler (runtime), not the compiler's output"),
    "FIDES_PROFILE_OUT": ("no", "", "a program's profile output (runtime)"),
    "FIDES_ROW": ("no", "", "`fid test -run` row (runtime)"),
    "FIDES_RUNQ": ("no", "", "runtime scheduler"),
    "FIDES_WORKERS": ("no", "", "runtime worker count"),
    "FIDES_UPDATE": ("no", "", "`fid test --update` goldens"),
    "FIDES_API": ("no", "", "runtime"),
    # -- other commands --------------------------------------------------
    "FID_CPU_LIMIT": ("no", "", "`fid run` interpreter limit"),
    "FID_MEM_LIMIT": ("no", "", "`fid run` interpreter limit"),
    "FID_DEBUG_DAP": ("no", "", "`fid debug` protocol"),
    "FID_FMT_WIDTH": ("no", "", "`fid fmt` line width"),
    "FID_LSP_CACHE": ("no", "", "`fid lsp`'s cache"),
    "FID_LSP_LINT": ("no", "", "`fid lsp`"),
    "FID_LSP_LINT_MS": ("no", "", "`fid lsp`"),
    "FID_DOC_VERSION": ("no", "", "`fid doc` version string"),
    "FID_SERVE": ("no", "", "port of a running `fid serve` to send the build to (same output)"),
    "FID_SERVE_TIME": ("no", "", "`fid serve` timing"),
    "FID_ARK_CAPS": ("no", "", "ark capability listing (fc21 list)"),
    "FID_ARK_DEV": ("no", "", "ark dev mode (fc21 list)"),
    "ARK_CACHE": ("no", "", "`fid ark`: package cache"),
    "ARK_FID": ("no", "", "`fid ark`: compiler to run"),
    "ARK_HOME": ("no", "", "`fid ark`"),
    "ARK_INDEX": ("no", "", "`fid ark`: package index"),
    "ARK_INDEX_KEY": ("no", "", "`fid ark`"),
    "ARK_INDEX_SEED": ("no", "", "`fid ark`"),
    "ARK_LINK": ("no", "", "`fid ark`"),
    "ARK_REQUIRE_SIGNED": ("no", "", "`fid ark`"),
    "ARK_TARGET": ("no", "", "`fid ark`: the target it passes to the build (as --target, in argv)"),
    "FID_HOME": ("out", "parse", "where stdlib imports resolve (the stamp holds it by name: inc_build_key; the IR cache holds the declarations, not the path)"),
    # -- host -----------------------------------------------------------
    "OS": ("host", "parse,c", "Windows_NT picks the host target @cfg and comptime target_os() read (compiler.fd ct_sync_target)"),
    "PATH": ("host", "link", "finds the compiler executable (inc_self_hash) and DLLs an import resolves to (nat_obj, pe_ir_enc)"),
    "SystemRoot": ("host", "link", "System32: DLL export tables for imports (nat_obj, pe_ir_enc, cparser headers)"),
    "windir": ("host", "link", "as SystemRoot"),
    "SDKROOT": ("host", "link", "the macOS SDK whose stubs list system exports (nat_obj nat_macho_sdk)"),
    "PROCESSOR_ARCHITECTURE": ("host", "", "ark's host triple"),
    "HOME": ("no", "", "user directories (ark, `fid serve` key files)"),
    "USERPROFILE": ("no", "", "as HOME"),
    "TEMP": ("no", "", "where caches and temporaries go (repro-check.sh varies it)"),
    "TMP": ("no", "", "as TEMP"),
    "TMPDIR": ("no", "", "as TEMP"),
}

# ---------------------------------------------------------------------------
# FLAGS: flag -> (class, stages, reason). The stamp and the unit key hold
# every argument word (inc_build_key); what matters per flag is whether the
# per-function caches, which do not see argv, hold what the flag sets.
# ---------------------------------------------------------------------------
FLAGS = {
    # code generation
    "--cpu": ("out", "nat,pe,cc", "instruction selection (BMI, Zba/Zbb) and -march"),
    "--size": ("out", "iropt,nat,c,cc", "size mode"),
    "--pie": ("out", "nat,link", "position-independent image"),
    "--no-pie": ("out", "nat,link", "not position-independent"),
    "--leaks": ("out", "nat,pe,c", "leak-recording allocator (runtime mode, entry stub; lowering does not read it)"),
    "--mem": ("out", "nat,pe,c", "memory profile at exit (runtime mode)"),
    "--checked-alloc": ("out", "nat,pe,c", "checked allocator (runtime mode, pe_ir allocation calls)"),
    "--fast-alloc": ("out", "nat", "the fast register allocator (RA14)"),
    "--fast": ("out", "nat", "as --fast-alloc"),
    "-g": ("out", "nat,pe,c,dbg", "debug info and frames"),
    "--debug": ("out", "nat,pe,c,dbg", "a debug build: the optimizer off (do_opt false), frames, pe_ir without unchecked ops"),
    "--release": ("out", "iropt,c,cc", "release build (C -O level)"),
    "--profile-use": ("out", "iropt,nat,pe", "PGO profile (its hash is in nat's salt)"),
    "--profile": ("out", "c", "instrumented C build (set_c_profile)"),
    "--target": ("out", "check,lower,nat,pe,c,cc,link", "the target (@cfg, the backend, the image)"),
    "--elf": ("out", "nat,link", "Linux ELF target"),
    "--macho": ("out", "link", "Mach-O object output path"),
    "--coff": ("out", "link", "COFF object output path"),
    "--nat": ("out", "nat", "Windows through the machine layer"),
    "--native": ("out", "nat", "native build"),
    "--via-c": ("out", "c,cc", "build through C"),
    "--bare": ("out", "pe,link", "bare-metal image"),
    "--boot": ("out", "pe,link", "bootable image"),
    "--uefi": ("out", "pe,link", "UEFI image"),
    "--lib": ("out", "c,cc,link", "a library"),
    "--obj": ("out", "link", "an object file"),
    "--lto": ("out", "iropt", "aggressive inlining"),
    "--no-opt": ("out", "iropt,nat,pe", "no optimizer"),
    "--iropt": ("out", "iropt,c", "the IR optimizer on the C path"),
    "--mid-end": ("out", "iropt", "the mid-end passes"),
    "--fid-opt": ("out", "iropt", "optimizer level"),
    "--cc-opt": ("out", "cc", "C -O level"),
    "--panic": ("out", "c", "panic detail (codegen_c.fd panic mode)"),
    "--pdb": ("out", "dbg", "PDB"),
    "--edition": ("out", "parse", "the default edition (also in inc_build_env_key)"),
    "--validate": ("out", "tv,check", "translation validation"),
    "--fuzz-cov": ("out", "c", "`__fz_hit` calls added to the AST before lowering (compiler.fd fuzz_cov_program)"),
    "--fuzz-cov-std": ("out", "c", "the same in the stdlib's modules"),
    "--coverage": ("no", "", "`fid test --coverage` through veil (no build artifact)"),
    "--max-mem": ("out", "c", "a memory limit compiled into the program (ccompile lim_defs)"),
    "--cpu-limit": ("out", "c", "a CPU limit compiled into the program (ccompile lim_defs)"),
    "--caps": ("out", "check", "capability restrictions (a program can be rejected)"),
    "--entry": ("out", "link", "the entry handler"),
    "--export": ("out", "link", "extra exports"),
    "--link": ("out", "link", "library name"),
    "--base": ("out", "link", "image base"),
    "--load": ("out", "link", "load address"),
    "--raw": ("out", "link", "raw image"),
    "--arch": ("out", "", "disasm's architecture (no build)"),
    "--allow-untranslated": ("out", "check", "c2fd accepts untranslated code"),
    "--stdlib": ("out", "check", "audit/check scope"),
    "--strict": ("out", "check", "stricter checks"),
    "--trace-spans": ("no", "", "prints a note; the program reads FIDES_TRACE at run time"),
    "--borrowck": ("out", "check", "borrow checker on/off/warn: accepts or rejects a program"),
    "--no-pass": ("out", "iropt,rules,egraph,nat,pe", "passes off by name (checks.fd iro_cli_off, read by iro_named_off with FID_IROPT_OFF/FID_NAT_OFF)"),
    "--crash-report": ("no", "", "where a compiler crash report goes"),
    "--reduce": ("no", "", "shrinks a crashing program (fid reduce)"),
    "--dump-mir": ("no", "", "prints the machine IR (turns the IR caches off)"),
    "--no-irocache": ("no", "", "the iropt cache off"),
    "--real-clock": ("no", "", "`fid run` clock"),
    "-o": ("no", "", "output path (the unit key leaves it out; the stamp holds it)"),
    "--output": ("no", "", "output path"),
    # caches and inspection
    "--no-cache": ("no", "", "no cache (left out of every key on purpose)"),
    "--no-fncache": ("no", "", "no function cache"),
    "--ir-cache": ("no", "", "the IR cache on (same output)"),
    "--inc": ("no", "", "incremental C units (left out of the unit key)"),
    "--seed-store": ("no", "", "a seed artifact store (left out of the unit key)"),
    "--time": ("no", "", "timing"),
    "--memory": ("no", "", "low or auto (left out of every key on purpose)"),
    "--quick": ("no", "", "links the precompiled library; its own stamp and key (prelib.fd)"),
    "--max-memory": ("no", "", "memory target (left out of every key on purpose)"),
    "--stats": ("no", "", "statistics"),
    "--verbose": ("no", "", "verbose"),
    "-v": ("no", "", "verbose"),
    "--remarks": ("no", "", "optimizer remarks (turns the iropt cache off)"),
    "--explain": ("no", "", "explain output"),
    "--stages": ("no", "", "explain stages"),
    "--reach": ("no", "", "explain reachability"),
    "--reach-all": ("no", "", "explain reachability"),
    "--save-ir": ("no", "", "writes the IR beside the build"),
    "--emit-only": ("no", "", "a command mode (c2fd)"),
    "--emit": ("no", "", "a command mode (c2fd)"),
    "--native-only": ("no", "", "a command mode"),
    "--fn": ("no", "", "dump one function"),
    "--text": ("no", "", "text output of a dump"),
    "--trace": ("no", "", "`fid run` trace"),
    "--record": ("no", "", "`fid run` recording"),
    "--steps": ("no", "", "debugger"),
    "--run": ("no", "", "run after build"),
    "-run": ("no", "", "`fid test` filter"),
    "--row": ("no", "", "`fid test` row"),
    "--filter": ("no", "", "test filter"),
    "--match": ("no", "", "test filter"),
    "--fail": ("no", "", "test/expect mode"),
    "--fails": ("no", "", "test listing"),
    "--expect": ("no", "", "expect mode"),
    "--update": ("no", "", "update goldens"),
    "--format": ("no", "", "report format"),
    "--json": ("no", "", "report format"),
    "--dry-run": ("no", "", "prints, does nothing"),
    "--check": ("no", "", "check mode of fmt/counts"),
    "--write": ("no", "", "fmt writes"),
    "--echo": ("no", "", "serve/repl echo"),
    "--cmd": ("no", "", "watch command"),
    "--crash-file": ("no", "", "reduce input"),
    "--fuzz": ("no", "", "fuzz command"),
    "--fuzz-std": ("no", "", "fuzz command"),
    "--dev-deps": ("no", "", "ark"),
    "--no-timeout": ("no", "", "test runner"),
    "--timeout": ("no", "", "test runner"),
    "--seconds": ("no", "", "fuzz/soak duration"),
    "--interval": ("no", "", "watch interval"),
    "--port": ("no", "", "serve port"),
    "--pid": ("no", "", "attach"),
    "--perf": ("no", "", "lint --perf"),
    "--alloc": ("no", "", "explain --alloc"),
    "--missed": ("no", "", "explain"),
    "--smt": ("no", "", "test-rules through z3"),
    "--wat": ("no", "", "wasm text dump"),
    "--relink": ("no", "", "serve relink request"),
    "--version": ("no", "", "prints the version"),
    "--help": ("no", "", "help"),
    "-h": ("no", "", "help"),
    "-n": ("no", "", "count"),
    "-f": ("no", "", "force/file"),
    "-w": ("no", "", "fmt write"),
    "--": ("no", "", "end of options"),
}

# ---------------------------------------------------------------------------
# Caches: name -> roots of its key, and the stages it replays.
#   ("fn", file, function)            the whole function and its callees
#   ("at", file, marker, [values])    the local values `values` of the
#                                     function holding `marker`, followed
#                                     through their assignments
# argv: "all" when every argument word enters the key.
# ---------------------------------------------------------------------------
CACHES = [
    {"name": "stamp", "what": "<output>.fides-stamp: an emit/ccompile is skipped when key and inputs match",
     "roots": [("fn", "inc", "inc_build_key")], "stages": ALL_STAGES, "argv": "all"},
    {"name": "unit", "what": "ccompile --inc unit objects (inc_unit_build_key, then .fidcache)",
     "roots": [("fn", "inc", "inc_unit_build_key")], "stages": ALL_STAGES - {"cc"}, "argv": "all but input, -o, --inc, --seed-store"},
    {"name": "artifact", "what": ".fidcache/<key>.exe: a C compile keyed on the canonical C, the tool and its flags",
     "roots": [("at", "main", "inc_canon_hash(c_code), cc, cc_opt", ["cc_opt", "target", "extra_libs", "art_cpu", "lim_defs", "cc"]),
               ("at", "main", "\"o2 \" + gcc_opt + flags", ["gcc_opt", "flags", "cc"])],
     "stages": {"cc"}, "argv": "via the flags string"},
    {"name": "ircache", "what": "FID_IRCACHE: lowered IR per function (ir_ser.fd irc_salt)",
     "roots": [("fn", "ir_ser", "irc_salt"), ("fn", "ir_ser", "irc_path")], "stages": {"mono", "lower"}, "argv": "none"},
    {"name": "irocache", "what": "the iropt per-function cache (iropt.fd iro_imc_salt + the pass bits)",
     "roots": [("fn", "iropt", "iro_imc_salt"), ("fn", "ir_ser", "imc_begin"),
               ("at", "iropt", "imc_salt = iro_imc_salt(module, imc_flags)", ["imc_flags", "imc_on"])],
     "stages": {"iropt"}, "argv": "none"},
    {"name": "mecache-rules", "what": "FID_MECACHE: the rewrite rules' per-function results (rules.fd)",
     "roots": [("at", "rules", "mec_key(MEC_RULES, pre_h, salt)", ["cfg_h", "salt", "memo"]), ("fn", "ir_ser", "mec_begin")],
     "stages": {"rules"}, "argv": "none"},
    {"name": "mecache-egraph", "what": "FID_MECACHE: the e-graph's per-function results (egraph.fd)",
     "roots": [("at", "egraph", "mec_key(MEC_EGRAPH, pre_h, cfg_h)", ["cfg_h", "memo"]), ("fn", "ir_ser", "mec_begin")],
     "stages": {"egraph"}, "argv": "none"},
    {"name": "nat-fncache", "what": "nat_ir's per-function machine code (nc_cfg_salt, nc_mod_salt)",
     "roots": [("fn", "nat_ir", "nc_cfg_salt"), ("fn", "nat_ir", "nc_mod_salt"), ("fn", "nat_ir", "nc_path_pick")],
     "stages": {"nat"}, "argv": "none"},
    {"name": "pe-fncache", "what": "pe_ir's per-function machine code (PeirGen_fc_salt)",
     "roots": [("fn", "pe_ir", "PeirGen_fc_salt"), ("fn", "pe_ir", "pe_fc_base_path")], "stages": {"pe"}, "argv": "none"},
    {"name": "astcache", "what": "FID_ASTCACHE: the parsed core + runtime (compiler.fd astcache_path)",
     "roots": [("at", "compiler", "g_astcache_lib_hash = lib_hash", ["lib_hash"]), ("fn", "compiler", "astcache_path")],
     "stages": {"parse"}, "argv": "none"},
    {"name": "impcache", "what": "the import cache (compiler.fd imp_key)",
     "roots": [("fn", "compiler", "imp_key"), ("at", "compiler", "g_imp_on = g_imp_builds", ["g_imp_on"])],
     "stages": {"parse"}, "argv": "none"},
]

# A cache that does not replay a stage's output needs no input of it, and
# a known, deliberate exception is listed here with its reason (cache,
# name) -> reason. Everything else missing is reported.
EXEMPT = {
    ("unit", "FID_HOME"): "by design (inc.fd inc_unit_build_key): a unit's key holds its functions' C, so where the stdlib came from does not matter",
    ("irocache", "FID_C_IROPT"): "selects whether iropt runs on the C path; what the passes do to a function is the same",
    ("irocache", "FID_LIBFACTS"): "iro_libfacts writes a facts file after the passes; the functions are the same",
    ("irocache", "FID_INLINE2_LIMITS"): "inline2 runs before the cached per-function loop of iropt_native, and the key hashes each function after it",
    ("irocache", "FID_TV_INJECT"): "tv_after puts a fault in only when tv_on() (FID_VALIDATE), and tv_on() turns the cache off (imc_on)",
    ("irocache", "FID_TV_INJECT_IN"): "as FID_TV_INJECT",
    ("irocache", "FID_TV_INJECT_KIND"): "as FID_TV_INJECT",
    ("pe-fncache", "FID_PE_DEBUG"): "a debug build sets g_pe_lines_file (pe_ir.fd pe_lines_setup) and PeirGen_fc_start skips the cache then",
    ("nat-fncache", "FID_HOST_ARCH"): "it picks the default target, which is in nc_cfg_salt as g.arch / g.win / g.mac",
    ("pe-fncache", "FID_HOST_ARCH"): "pe_ir makes Windows x64 only",
    ("nat-fncache", "FID_LOWER_ALL"): "it changes which functions exist; each entry is keyed on its function's IR and holds the function set it was made with (nc_names_hold)",
    ("pe-fncache", "FID_LOWER_ALL"): "it changes which functions exist; each entry is keyed on its function's IR, and the function set is in the salt (fc_rev)",
    ("nat-fncache", "FID_REACH_ANN_ALL"): "as FID_LOWER_ALL",
    ("pe-fncache", "FID_REACH_ANN_ALL"): "as FID_LOWER_ALL",
    ("pe-fncache", "FID_PE_PRUNE"): "as FID_LOWER_ALL: pruning drops whole functions",
    ("pe-fncache", "FID_PE_SYMS"): "COFF symbols are written by the image writer, not into a function's cached code",
    ("nat-fncache", "FID_PGO_BLOCKS"): "the block counters are instructions in the IR the cache keys",
    ("mecache-egraph", "FID_IROPT_ON"): "its e-graph parts (egskel, egplace) enter cfg_h as g_eg_skel and on_p",
    ("impcache", "FID_HOME"): "keyed on the file's text and path; FID_HOME picks the path",
    ("impcache", "FID_INCLUDE"): "C headers are not in the import cache",
    ("impcache", "C_INCLUDE_PATH"): "as FID_INCLUDE",
    ("impcache", "INCLUDE"): "as FID_INCLUDE",
    ("astcache", "FID_HOME"): "the key folds in the text of every library file read, wherever it was found",
    ("astcache", "FID_INCLUDE"): "core and the runtimes import no C header",
    ("astcache", "C_INCLUDE_PATH"): "as FID_INCLUDE",
    ("astcache", "INCLUDE"): "as FID_INCLUDE",
}

# The same for flags and the per-function caches, which do not see argv.
_PE_DBG = "a debug build sets g_pe_lines_file (pe_ir.fd pe_lines_setup) and PeirGen_fc_start skips the cache then"
_PE_BARE = "PeirGen_fc_start skips the cache in bare mode"
_NAT_TGT = "the target is in nc_cfg_salt as g.arch, g.win, g.mac"
_NAT_MEM = "reaches the runtime as lrt_mem_mode's initial value and the entry stub (nat_ir.fd ng_mem_mode), not any cached function"
FLAG_EXEMPT = {
    ("pe-fncache", "--debug"): _PE_DBG,
    ("pe-fncache", "-g"): _PE_DBG,
    ("pe-fncache", "--bare"): _PE_BARE,
    ("pe-fncache", "--boot"): _PE_BARE,
    ("pe-fncache", "--uefi"): _PE_BARE,
    ("pe-fncache", "--cpu"): "g_pe_cpu (pe_ir.fd, set from --cpu) is in PeirGen_fc_salt",
    ("pe-fncache", "--target"): "pe_ir builds Windows x64 only (other targets go to nat_ir or skip the cache in bare mode)",
    ("nat-fncache", "--target"): _NAT_TGT,
    ("nat-fncache", "--elf"): _NAT_TGT,
    ("nat-fncache", "--nat"): _NAT_TGT,
    ("nat-fncache", "--native"): _NAT_TGT,
    ("nat-fncache", "--leaks"): _NAT_MEM,
    ("nat-fncache", "--checked-alloc"): _NAT_MEM,
    ("nat-fncache", "--mem"): _NAT_MEM,
    ("pe-fncache", "--no-opt"): "the cache keys each function's IR as pe_ir gets it, which --no-opt changes",
    ("irocache", "--no-opt"): "iropt does not run, so nothing is replayed",
    ("astcache", "--edition"): "default_edition() is folded into lib_hash",
    ("impcache", "--edition"): "default_edition() is in imp_key",
}


# ---------------------------------------------------------------------------
# Scanning
# ---------------------------------------------------------------------------

def strip_comments(text):
    """Blank // comments (outside string literals), keep line numbers."""
    out = []
    for line in text.split("\n"):
        i, n, in_str = 0, len(line), False
        cut = n
        while i < n:
            c = line[i]
            if in_str:
                if c == "\\":
                    i += 2
                    continue
                if c == '"':
                    in_str = False
            else:
                if c == '"':
                    in_str = True
                elif c == "/" and i + 1 < n and line[i + 1] == "/":
                    cut = i
                    break
            i += 1
        out.append(line[:cut])
    return out


FN_RE = re.compile(r'^\s*(?:pub\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:<[^>]*>)?\s*\(([^)]*)\)')


class Fn:
    def __init__(self, mod, name, params, start):
        self.mod, self.name, self.params, self.start = mod, name, params, start
        self.lines = []  # (lineno, text)


def load_modules():
    mods = {}
    fns = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "compiler", "*.fd"))):
        mod = os.path.splitext(os.path.basename(path))[0]
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = strip_comments(fh.read())
        mods[mod] = lines
        cur = None
        for i, line in enumerate(lines, 1):
            m = FN_RE.match(line)
            if m:
                params = [p.split(":")[0].strip() for p in m.group(2).split(",") if ":" in p]
                cur = Fn(mod, m.group(1), params, i)
                # the first definition of a name wins (no overloading)
                fns.setdefault(m.group(1), cur)
                fns.setdefault(mod + "::" + m.group(1), cur)
            if cur is not None:
                cur.lines.append((i, line))
    return mods, fns


def all_fns(fns):
    return [f for k, f in fns.items() if "::" in k]


def find_wrappers(fns):
    """Functions that read the variable their name parameter names."""
    readers = set(BASE_READERS)
    changed = True
    while changed:
        changed = False
        for f in all_fns(fns):
            if f.name in readers or f.name in NOT_READERS or len(f.params) != 1:
                continue
            p = f.params[0]
            body = "\n".join(t for _, t in f.lines[1:])
            if re.search(r'\b(%s)\(\s*%s\s*\)' % ("|".join(map(re.escape, readers)), re.escape(p)), body):
                readers.add(f.name)
                changed = True
    return readers


def env_reads(fns, readers):
    """name -> list of (module, function, line); plus dynamic read sites."""
    lit = re.compile(r'\b(%s)\(\s*"([A-Za-z_][A-Za-z0-9_]*)"' % "|".join(map(re.escape, sorted(readers))))
    dyn = re.compile(r'\b(%s)\(\s*([a-z_][A-Za-z0-9_]*)\.get\(' % "|".join(map(re.escape, BASE_READERS)))
    push = re.compile(r'\.push\(\s*"([A-Z][A-Z0-9_]*)"\s*\)')
    reads, per_fn, dyn_sites = {}, {}, []
    for f in all_fns(fns):
        names = set()
        dynamic = False
        for ln, t in f.lines:
            for m in lit.finditer(t):
                if m.group(1) in NOT_READERS:
                    continue
                names.add(m.group(2))
                reads.setdefault(m.group(2), []).append((f.mod, f.name, ln))
            if dyn.search(t):
                dynamic = True
        if dynamic:
            # the names pushed here, or in a function called here that
            # builds the list (inc_build_env_key reads inc_build_env_names)
            pushed = set()
            bodies = [f]
            for _, t in f.lines[1:]:
                for cm in CALL_RE.finditer(t):
                    g = fns.get(cm.group(1))
                    if g is not None and g is not f and g not in bodies:
                        bodies.append(g)
            for b in bodies:
                for ln, t in b.lines:
                    for m in push.finditer(t):
                        pushed.add((m.group(1), ln))
            dyn_sites.append((f.mod, f.name, sorted(n for n, _ in pushed)))
            for n, ln in pushed:
                names.add(n)
                reads.setdefault(n, []).append((f.mod, f.name, ln))
        per_fn[f.mod + "::" + f.name] = names
    return reads, per_fn, dyn_sites


CALL_RE = re.compile(r'\b([A-Za-z_][A-Za-z0-9_]*)\s*\(')
GLOB_RE = re.compile(r'\b(g_[A-Za-z0-9_]+)\b')
IDENT_RE = re.compile(r'\b([A-Za-z_][A-Za-z0-9_]*)\b')
KEYWORDS = {"if", "while", "for", "match", "return", "fn", "var", "val", "let", "else", "true", "false", "as", "in"}


def build_global_env(fns, per_fn, registry_users):
    """global -> env names on the lines that assign it (and the
    conditions they sit under), through the functions called there."""
    assign = {}
    for f in all_fns(fns):
        lines = f.lines
        for idx, (ln, t) in enumerate(lines):
            for m in re.finditer(r'\b(g_[A-Za-z0-9_]+)\s*=(?!=)', t):
                ctx = [t]
                # the nearest enclosing `if` (less indented, above)
                ind = len(t) - len(t.lstrip())
                for j in range(idx - 1, max(-1, idx - 12), -1):
                    tj = lines[j][1]
                    if tj.strip() and len(tj) - len(tj.lstrip()) < ind:
                        if re.match(r'\s*(\}\s*else\s+)?if\b', tj):
                            ctx.append(tj)
                        break
                assign.setdefault(m.group(1), []).append((f, ctx))
    return assign


class Closure:
    def __init__(self, fns, per_fn, assign):
        self.fns, self.per_fn, self.assign = fns, per_fn, assign
        self.memo = {}

    def fn_env(self, key, depth=0, seen=None):
        """(env names, globals) read by function `key` and what it calls."""
        if key in self.memo:
            return self.memo[key]
        if seen is None:
            seen = set()
        if key in seen or depth > 12:
            return set(), set()
        seen.add(key)
        f = self.fns.get(key)
        if f is None:
            return set(), set()
        text = [t for _, t in f.lines[1:]]
        env, globs = self.text_env(text, depth, seen)
        env |= self.per_fn.get(key, set())
        # argument words the key's own code reads (e.g. iro_cli_off's
        # --no-pass): held as "argv:<flag>"
        for t in text:
            for pat in FLAG_PATTERNS:
                for m in pat.finditer(t):
                    env.add("argv:" + m.group(1))
        self.memo[key] = (env, globs)
        return env, globs

    def text_env(self, text, depth, seen, follow_globals=True):
        env, globs = set(), set()
        for t in text:
            for m in CALL_RE.finditer(t):
                name = m.group(1)
                if name in KEYWORDS:
                    continue
                f = self.fns.get(name)
                if f is not None:
                    e, g = self.fn_env(f.mod + "::" + f.name, depth + 1, seen)
                    env |= e
                    globs |= g
            for m in GLOB_RE.finditer(t):
                globs.add(m.group(1))
        if follow_globals:
            for g in list(globs):
                for f, ctx in self.assign.get(g, []):
                    for t in ctx:
                        env |= self.line_env(t, depth, seen)
        return env, globs

    def line_env(self, t, depth, seen):
        env = set(re.findall(r'"([A-Z][A-Z0-9_]+)"', t)) & set(ENV)
        for m in CALL_RE.finditer(t):
            f = self.fns.get(m.group(1))
            if f is not None:
                env |= self.fn_env(f.mod + "::" + f.name, depth + 1, seen)[0]
        return env

    def traced(self, fn, values, marker=None):
        """Env names and globals behind local values of `fn` (and the
        line holding `marker`, the key's own expression)."""
        want = set(values)
        rel = [(ln, t) for ln, t in fn.lines if marker and marker in t]
        changed = True
        while changed:
            changed = False
            for ln, t in fn.lines:
                m = re.match(r'\s*(?:var|val|let)?\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?::[^=]*)?=(?!=)(.*)$', t)
                if not m or m.group(1) not in want:
                    continue
                if (ln, t) not in rel:
                    rel.append((ln, t))
                    for idm in IDENT_RE.finditer(m.group(2)):
                        nm = idm.group(1)
                        if nm not in want and nm not in KEYWORDS and nm not in self.fns:
                            want.add(nm)
                            changed = True
        # the values' own lines, plus `if` conditions above them
        texts = [t for _, t in rel]
        env = set()
        for t in texts:
            env |= set(re.findall(r'"([A-Z][A-Z0-9_]+)"', t)) & set(ENV)
        e, g = self.text_env(texts, 0, set())
        return env | e, g, want


def find_fn_at(fns, mod, marker):
    for f in all_fns(fns):
        if f.mod != mod:
            continue
        for _, t in f.lines:
            if marker in t:
                return f
    return None


def cache_coverage(cache, fns, clos):
    env, globs, notes = set(), set(), []
    for root in cache["roots"]:
        if root[0] == "fn":
            f = fns.get(root[1] + "::" + root[2])
            if f is None:
                notes.append("root %s.%s not found" % (root[1], root[2]))
                continue
            e, g = clos.fn_env(root[1] + "::" + root[2])
            env |= e
            globs |= g
        else:
            f = find_fn_at(fns, root[1], root[2])
            if f is None:
                notes.append("marker not found in %s: %s" % (root[1], root[2]))
                continue
            e, g, _ = clos.traced(f, root[3], root[2])
            env |= e
            globs |= g
            notes.append("%s: values %s of %s.%s" % (cache["name"], ",".join(root[3]), f.mod, f.name))
    return env, globs, notes


FLAG_PATTERNS = [
    re.compile(r'\b(?:has_flag|get_flag_value|argv_has|nc_argv_has)\([^"\n]*"(-[A-Za-z0-9-]*)"'),
    re.compile(r'\b(?:a|arg|w|word|argv_at\([^)]*\))\s*==\s*"(-[A-Za-z0-9-]*)"'),
    re.compile(r'\bstr_starts_with\(\s*[a-z_]+\s*,\s*"(--[a-z0-9-]+)=?"'),
]
FLAG_SKIP_MODULES = {"ark", "lsp", "fmt", "scribe", "veil", "debugger", "interp"}


def scan_flags(fns):
    flags = {}
    for f in all_fns(fns):
        if f.mod in FLAG_SKIP_MODULES:
            continue
        for ln, t in f.lines:
            for pat in FLAG_PATTERNS:
                for m in pat.finditer(t):
                    flags.setdefault(m.group(1), []).append((f.mod, f.name, ln))
    return flags


def flag_globals(fns, flags):
    """flag -> globals assigned within a few lines of where it is read."""
    out = {}
    for flag, sites in flags.items():
        gs = set()
        for mod, fname, ln in sites:
            f = fns.get(mod + "::" + fname)
            if f is None:
                continue
            idx = [i for i, (l, _) in enumerate(f.lines) if l == ln]
            if not idx:
                continue
            i0 = idx[0]
            t0 = f.lines[i0][1]
            local = None
            m = re.match(r'\s*(?:var|val)\s+([A-Za-z_][A-Za-z0-9_]*)', t0)
            if m:
                local = m.group(1)
            for _, t in f.lines[i0:i0 + 8]:
                for g in re.finditer(r'\b(g_[A-Za-z0-9_]+)\s*=(?!=)', t):
                    gs.add(g.group(1))
            if local:
                for _, t in f.lines[i0:]:
                    mm = re.match(r'\s*(g_[A-Za-z0-9_]+)\s*=(?!=)(.*)', t)
                    if mm and re.search(r'\b%s\b' % re.escape(local), mm.group(2)):
                        gs.add(mm.group(1))
        out[flag] = gs
    return out


def registry(mods):
    lines = mods.get("inc", [])
    on, names = False, []
    for t in lines:
        if re.match(r'pub fn inc_build_env_names\(\)', t):
            on = True
            continue
        if on and t.startswith("}"):
            break
        if on:
            m = re.search(r'v\.push\("([A-Z0-9_]+)"\)', t)
            if m:
                names.append(m.group(1))
    return names


def stages_of(spec):
    return set(s for s in spec.split(",") if s)


def analyse():
    mods, fns = load_modules()
    readers = find_wrappers(fns)
    reads, per_fn, dyn_sites = env_reads(fns, readers)
    assign = build_global_env(fns, per_fn, None)
    clos = Closure(fns, per_fn, assign)
    reg = registry(mods)
    flags = scan_flags(fns)
    fglobs = flag_globals(fns, flags)

    caches = []
    for c in CACHES:
        env, globs, notes = cache_coverage(c, fns, clos)
        caches.append(dict(c, env=env, globs=globs, notes=notes))

    unreviewed_env = sorted(n for n in reads if n not in ENV)
    stale_env = sorted(n for n in ENV if n not in reads)
    unreviewed_flags = sorted(f for f in flags if f not in FLAGS)

    missing = []  # (cache, name, stages, reason)
    for name in sorted(reads):
        cls, st, reason = ENV.get(name, ("out", ",".join(sorted(ALL_STAGES)), "UNREVIEWED"))
        if cls != "out":
            continue
        need = stages_of(st)
        for c in caches:
            if not (need & c["stages"]):
                continue
            if name in c["env"] or (c["name"], name) in EXEMPT:
                continue
            missing.append((c["name"], name, ",".join(sorted(need & c["stages"])), reason))

    flag_missing = []  # per-function code caches vs the globals a flag sets
    for flag in sorted(flags):
        cls, st, reason = FLAGS.get(flag, ("out", "", "UNREVIEWED"))
        if cls != "out":
            continue
        need = stages_of(st)
        for c in caches:
            if c["argv"] != "none" or not (need & c["stages"]):
                continue
            if ("argv:" + flag) in c["env"] or (c["name"], flag) in FLAG_EXEMPT:
                continue
            gs = fglobs.get(flag, set())
            if not gs:
                flag_missing.append((c["name"], flag, "untraced", reason))
            elif not (gs & c["globs"]):
                flag_missing.append((c["name"], flag, "sets " + ",".join(sorted(gs)) + "; none in the key", reason))

    return dict(mods=mods, fns=fns, readers=sorted(readers), reads=reads, dyn_sites=dyn_sites,
                registry=reg, flags=flags, fglobs=fglobs, caches=caches,
                unreviewed_env=unreviewed_env, stale_env=stale_env, unreviewed_flags=unreviewed_flags,
                missing=missing, flag_missing=flag_missing)


def where(sites, k=3):
    mods = []
    for mod, fn, ln in sites:
        s = "%s.fd:%d" % (mod, ln)
        if s not in mods:
            mods.append(s)
    more = "" if len(mods) <= k else " (+%d)" % (len(mods) - k)
    return ", ".join(mods[:k]) + more


def report_md(a):
    o = []
    w = o.append
    w("# Hidden inputs of a build and the cache keys that hold them")
    w("")
    w("Generated by `python3 scripts/hidden-inputs.py --write docs/verification/hidden-inputs.md`")
    w("(OM86, docs/roadmap/optimisation-roadmap.md). Do not edit by hand: change the")
    w("reviewed tables in the script (ENV, FLAGS, CACHES, EXEMPT) and regenerate.")
    w("The byte-for-byte side of OM86 is scripts/repro-check.sh.")
    w("")
    w("A build's bytes depend on its source, the compiler, the command line and the")
    w("environment. Every cache that replays a build, or a piece of one, must hold in")
    w("its key each input that changes what it replays; an input it does not hold")
    w("is a stale-artifact bug waiting for someone to set that variable.")
    w("")
    n_out = sum(1 for n in a["reads"] if ENV.get(n, ("out",))[0] == "out")
    n_host = sum(1 for n in a["reads"] if ENV.get(n, ("",))[0] == "host")
    w("## Summary")
    w("")
    w("- environment variables read by compiler/*.fd: %d (%d output-affecting, %d host, %d no output)"
      % (len(a["reads"]), n_out, n_host, len(a["reads"]) - n_out - n_host))
    w("- in the registry inc_build_env_names (compiler/inc.fd): %d" % len(a["registry"]))
    w("- command-line flags: %d (%d output-affecting)" % (len(a["flags"]),
      sum(1 for f in a["flags"] if FLAGS.get(f, ("out",))[0] == "out")))
    w("- caches examined: %d" % len(a["caches"]))
    w("- output-affecting variables missing from a cache that replays their stage: %d" % len(a["missing"]))
    w("- output-affecting flags whose setting a per-function cache may not see: %d" % len(a["flag_missing"]))
    if a["unreviewed_env"] or a["unreviewed_flags"]:
        w("- UNREVIEWED: %d variables, %d flags (add them to the script's tables)"
          % (len(a["unreviewed_env"]), len(a["unreviewed_flags"])))
    w("")
    w("## Missing from a key")
    w("")
    if not a["missing"]:
        w("None.")
    else:
        w("| cache | variable | stages it replays | why it matters |")
        w("|---|---|---|---|")
        for c, n, st, reason in a["missing"]:
            w("| %s | `%s` | %s | %s |" % (c, n, st, reason.replace("|", "/")))
    w("")
    w("What would add them: a variable that changes a whole build goes into")
    w("`inc_build_env_names` (compiler/inc.fd), which feeds the stamp, the unit key and")
    w("the IR cache's salt at once. The per-function caches build their own salts and")
    w("hold only the switches they name: nat_ir.fd `nc_cfg_salt`, pe_ir.fd")
    w("`PeirGen_fc_salt`, iropt.fd `iro_imc_salt`, rules.fd/egraph.fd `cfg_h`, and")
    w("compiler.fd's AST/import keys; a missing switch there is added to that salt")
    w("(or the salt takes `inc_build_env_key()` whole, as irc_salt does).")
    w("")
    w("## Flags and the per-function caches")
    w("")
    w("The stamp and the unit key hold every argument word (inc_build_key,")
    w("inc_unit_build_key), so no flag is missing from them. The per-function caches")
    w("do not see argv: they hold what a flag sets only when their salt reads the")
    w("global the flag sets. \"untraced\" means the scan found no global the flag sets")
    w("near where it is read (it may reach the code another way): check by hand.")
    w("")
    if not a["flag_missing"]:
        w("None.")
    else:
        w("| cache | flag | finding | flag's effect |")
        w("|---|---|---|---|")
        for c, f, why, reason in a["flag_missing"]:
            w("| %s | `%s` | %s | %s |" % (c, f, why, reason))
    w("")
    w("## Caches and what their keys hold")
    w("")
    for c in a["caches"]:
        held = sorted(n for n in c["env"] if not n.startswith("argv:") and ENV.get(n, ("out",))[0] == "out")
        argv_held = sorted(n[5:] for n in c["env"] if n.startswith("argv:"))
        w("### %s" % c["name"])
        w("")
        w("%s. Stages replayed: %s. Argument words: %s." % (c["what"], ", ".join(sorted(c["stages"])) if c["stages"] != ALL_STAGES else "all", c["argv"]))
        w("")
        w("Output-affecting variables held (%d): %s" % (len(held), ", ".join("`%s`" % n for n in held) or "none"))
        if argv_held:
            w("")
            w("Argument words its key's code reads itself: %s" % ", ".join("`%s`" % n for n in argv_held))
        if c["notes"]:
            w("")
            for nt in c["notes"]:
                w("- %s" % nt)
        w("")
    w("## Every variable read")
    w("")
    w("| variable | class | stages | reason | read at | held by |")
    w("|---|---|---|---|---|---|")
    for n in sorted(a["reads"]):
        cls, st, reason = ENV.get(n, ("UNREVIEWED", "", ""))
        held = [c["name"] for c in a["caches"] if n in c["env"]]
        w("| `%s` | %s | %s | %s | %s | %s |" % (n, cls, st, reason.replace("|", "/"), where(a["reads"][n]), ", ".join(held)))
    w("")
    w("Readers (the base functions and the wrappers the scan found): %s." % ", ".join("`%s`" % r for r in a["readers"]))
    w("")
    if a["dyn_sites"]:
        w("Names read in a loop (`reader(list.get(i))`):")
        w("")
        for mod, fn, names in a["dyn_sites"]:
            w("- %s.fd `%s`: %s" % (mod, fn, ", ".join(names) or "(names from a callee)"))
        w("")
    w("## Every flag")
    w("")
    w("| flag | class | stages | reason | read at |")
    w("|---|---|---|---|---|")
    for f in sorted(a["flags"]):
        cls, st, reason = FLAGS.get(f, ("UNREVIEWED", "", ""))
        w("| `%s` | %s | %s | %s | %s |" % (f, cls, st, reason, where(a["flags"][f], 2)))
    w("")
    if a["stale_env"]:
        w("Reviewed but no longer read (drop from the script): %s" % ", ".join(a["stale_env"]))
        w("")
    w("## Limits of the scan")
    w("")
    w("- Textual: functions are found by `fn name(`; a call is a known name followed")
    w("  by `(`; method calls (`x.f()`) are not followed.")
    w("- A key made of locals is followed within its function only; a global counts")
    w("  as held when the key's code reads it, and the variables behind a global are")
    w("  those on the lines that assign it and the `if` right above them.")
    w("- \"host\" inputs (OS, PATH, SystemRoot, SDKROOT) change output only across")
    w("  machines; they are documented, not keyed: the compiler's identity differs")
    w("  per host build, and the stamp records the files a build read.")
    w("- A cache's stage list says what it replays; a variable of another stage")
    w("  reaches it only through its input (e.g. the nat cache keys a function's IR,")
    w("  so a lowering switch changes the key through the IR).")
    return "\n".join(o) + "\n"


def report_text(a):
    o = []
    for n in a["unreviewed_env"]:
        o.append("UNREVIEWED variable %s (%s)" % (n, where(a["reads"][n])))
    for f in a["unreviewed_flags"]:
        o.append("UNREVIEWED flag %s (%s)" % (f, where(a["flags"][f], 2)))
    for c, n, st, reason in a["missing"]:
        o.append("MISSING %-15s %-22s [%s] %s" % (c, n, st, reason))
    for c, f, why, reason in a["flag_missing"]:
        o.append("FLAG    %-15s %-22s %s" % (c, f, why))
    o.append("%d variables read, %d flags, %d caches; %d missing, %d flag findings, %d unreviewed"
             % (len(a["reads"]), len(a["flags"]), len(a["caches"]), len(a["missing"]),
                len(a["flag_missing"]), len(a["unreviewed_env"]) + len(a["unreviewed_flags"])))
    return "\n".join(o) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", metavar="MD", help="write the Markdown report")
    ap.add_argument("--check", action="store_true", help="exit 1 on unreviewed or missing inputs")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--switches", action="store_true",
                    help="list the output-affecting inputs, one per line: `env NAME stages` / `flag NAME stages` (scripts/repro-check.sh)")
    args = ap.parse_args()
    a = analyse()
    if args.switches:
        for n in sorted(a["reads"]):
            cls, st, _ = ENV.get(n, ("out", "", ""))
            if cls == "out":
                print("env %s %s" % (n, st or "-"))
        for f in sorted(a["flags"]):
            cls, st, _ = FLAGS.get(f, ("out", "", ""))
            if cls == "out":
                print("flag %s %s" % (f, st or "-"))
        return 0
    if args.json:
        print(json.dumps({"missing": a["missing"], "flag_missing": a["flag_missing"],
                          "unreviewed_env": a["unreviewed_env"], "unreviewed_flags": a["unreviewed_flags"],
                          "caches": {c["name"]: sorted(c["env"]) for c in a["caches"]}}, indent=1))
    else:
        sys.stdout.write(report_text(a))
    if args.write:
        with open(os.path.join(ROOT, args.write) if not os.path.isabs(args.write) else args.write, "w",
                  encoding="utf-8", newline="\n") as fh:
            fh.write(report_md(a))
    if args.check and (a["missing"] or a["unreviewed_env"] or a["unreviewed_flags"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

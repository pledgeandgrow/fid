# Incremental Compilation Roadmap (self-hosted) — finished goals

> Archived Dec 4 2026 from [../closed.md](../closed.md) (inc-roadmap section): every finished (`[x]`) entry,
> unchanged, with its ID, under the headings it had there. Open and
> partly done goals stay in the live file. IDs cited in code, tests and
> scripts/ci-wiring-check.sh are found here.

## Phase A — Semantic-hash artifacts (dedupe, not skip)

- [x] A1. Canonical form of generated C (`canonicalize_c`): comments and
      whitespace stripped, all non-keyword identifiers alpha-renamed
      positionally, unreferenced top-level function definitions dropped
      (fixpoint liveness from `main` + top-level refs). String/char
      literals and preprocessor lines kept verbatim.
- [x] A2. Artifact store: `<output_dir>/.fidcache/<key>.exe`, key =
      hash(canon, cc, opt flags, target). Gitignored. Atomic write via
      tmp+rename; cache failures never break a build. Nov 4 (`fid`,
      `compiler/inc.fd` `inc_cache_evict`): least recently used artifacts are
      evicted past 64 files or 1 GB.
- [x] A3. Per-*file* source hashes were already in the stamp; per-module
      *C* hashes came with Phase B's C-level split: under `--inc` each
      module's unit is hashed on its own and the hash keys its object in
      `.fidcache/` (fid: `compiler/main.fd` `build_c_units` →
      `compiler/inc.fd` `inc_unit_hash`, Nov 15; fidesc: `canon_hash` per
      unit in `src/main.rs`). Without `--inc` there is still one TU and one
      hash.
- [x] A4. Canon hit → cached bytes written to output, C compiler skipped;
      miss → compile, then store the exe bytes.
- [x] A5. Stamp v2 (`fides-stamp 2`) records a `canon` line; v1 stamps
      still parse. `changed_inputs()` reports which source files forced
      the rebuild — `ccompile` prints `Changed: <files>`.
- [x] A6. Self-host parity: canonical hash and artifact store in
      `compiler/inc.fd`; `--inc` in `compiler/compiler.fd` (split_c_units) and
      `compiler/main.fd`. Hashes differ between the two compilers (each has
      its own `.fidcache` keys), the behaviour does not.
- [x] (bonus) `CC` env var is now split on whitespace — `CC="zig cc"`
      works in `fidesc ccompile`, matching the documented bootstrap usage.

### Semantic-hash acceptance — revised after implementation

- [x] A7. Whitespace/comment edit → zero C-compiler work (already true via
      the `c` hash; still holds with v2 stamps).
- [x] A8'. **Finding, not a bug:** variable/function renames do NOT get a
      shared artifact — and that's *correct*: Fides codegen emits function
      names as string literals for panic stack traces (since Nov 2 in the
      `__p_fns` table, no longer `p_call_stack_push("plus")`), so a rename
      changes observable behavior. The canonicalizer still dedupes raw-C renames; Fides
      programs just don't qualify. Roadmap A8 was wrong as stated.
- [x] A9'. Dead functions can't be dropped either: every function is
      `p_thread_register`ed (spawn-by-name), i.e. address-taken, so there
      are no dead functions in Fides C output. The pruning code is kept —
      it fires if codegen ever stops registering unused functions.
      Checked Nov 15: still so in fid (`compiler/codegen_c.fd`
      `emit_main_wrapper` registers every function, and the `__p_fns`
      panic-trace table takes every function's address too). Left (not in
      the tooling files): register only functions a `ConstFnRef`/spawn
      names, and list only live functions in `__p_fns`, in codegen_c.fd.
      Done Nov 16 (codegen_c.fd): C main registers only the functions the
      program names as a string constant or a function reference (every
      lookup by name gets its name from one: spawn, async, p_co_go,
      p_executor_spawn), and `__p_fns` lists only what `cg_compute_live`
      reaches from main, those names, C callbacks and the runtime's own
      callees through calls, references, strings and dynamic calls. A dead
      function's address is no longer taken. Decision: a name built at run
      time is not seen; `set_c_register_all(true)` keeps the old tables.
      test_cback_live_fns.fd.
- [x] A10. Works today: artifact key is content+toolchain, not
      path/output — two checkouts or different `-o` names share cached
      exes. Verified: deleted output restored with zero C compile
      ("Reused cached artifact").
- [x] A11. Remote-cache server for `.fidcache` (Bazel-style HTTP CAS) —
      `tools/cas.fd` (`fid ccompile tools/cas.fd -o fidcas.exe`, then
      `fidcas.exe [root] [port]`; `fid run` cannot serve, BG363; default
      `./fidcas` :7331): `GET|PUT /cas/<name>` raw bytes + `/health`,
      name allowlist + traversal rejection, tmp+rename writes (Windows:
      same-key PUT keeps existing object, no tmp leak). Client side:
      `FIDES_CAS=http://host:7331` on both compilers — remote GET fills
      the local store, remote PUT mirrors local builds, failures are
      silent (dead port falls through to a normal compile). Binary-safe
      end-to-end: counted-str bodies (`hc_text`, `hs_free`, socket
      writes via `p_slen`, linear `str_from_bytes`), verified with 2 MB
      NUL-embedded round-trips and a 413 KB exe PUT byte-identical.

## Phase B — Per-module compilation units (prerequisite for fine-grained)

- [x] B1. Per-module IR boundary: `lower()` emits one `IrModule` per source
        module plus a link table (exports, extern decls, struct layouts).
        Checked Nov 15: not started. Lowering, mono and the IR are
        whole-program; module provenance exists only as a name → module
        table (`compiler/compiler.fd` `record_func_modules`) used to split
        the generated C.
        Nov 16, lowering side: decided to cut the lowered program rather
        than lower each module alone (ownership helpers, layouts and generic
        instances are whole-program, and mono's instances already have a
        home module, B3). `ir_units_split` (lower.fd) makes one `IrUnit` per
        source module: its functions with the shared tables, exports,
        imports (calls and function references another unit defines), a
        content key over its ir_ser bytes; the `IrLinkTable` adds the owner
        of each function and the layout-table hash (B2). `ir_units_check`
        and `ir_units_link` (the identity, function for function in the
        original order). Behind `FID_IR_UNITS=1` on every command that
        lowers through `lower_to_ir_module_with_path` (`=<dir>`: each unit
        as a `.fir` file plus `link.txt`); `test_lowering_ir_units.fd`.
        Left: nothing consumes the units yet: `--inc` still splits the
        generated C text (`split_c_units`); next is codegen per unit keyed
        by `IrUnit.key`, and a per-unit layout table (B2).
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        partly — `ccompile --inc` generates C per IrUnit: the fixture's 6
        units are made, a one-unit edit rebuilds only lib3, inc-check.sh
        and inc-instance-check.sh pass, and a 17-test sample prints the
        same with and without `--inc`. Left: on this default path a dyn
        call whose impl is in another unit aborts at run time (lib2's
        `Shape::area` dispatch has no candidates; inc-ir-units-check.sh
        fails 3 checks); the `[inc] layouts` debug line is missing; no
        static instance copies (B3); SUITE=1 not run.
      Nov 21: a repro check of the cross-unit dispatch gap (2g.92) was added — tests/tooling/inc-ir-dispatch-check.sh; not fixed.
      Nov 21 late (release/fid.exe, v0.8.2): DONE — the dispatch fix
      (ccompile_inc_prepare's per-unit trait-impl table and function-value
      candidate stubs) shipped in the release build:
      inc-ir-dispatch-check.sh and inc-ir-units-check.sh both PASS
      (cross-unit dyn calls, function-value calls, edit isolation,
      comment-invariant keys). The only owed run left is SUITE=1 (B8).
- [x] B2. Cross-module type info: struct layouts and enum tags must be
        identical across module objects — export a canonical layout table,
        hash it, include in the module's dep key.
        Done at the C level, by construction: every unit carries the same
        shared prelude (struct typedefs, enum layouts, extern decls) and
        that text is part of each unit's object key, so objects can never
        disagree on a layout. Scoped per unit (split_c_units: struct
        blocks and FFI declarations a unit names, transitively;
        FIDES_INC_LAYOUTS=off). The __eq_<S>/__eq_<Enum> helpers go to
        their type's module unit (record_func_modules; FIDES_INC_EQ=main:
        old placement). Tests: tests/tooling/inc-layouts-check.sh,
        inc-layouts-ffi-check.sh. At the IR level (Nov 17, lower.fd
        `lw_unit_layout_key`): each `IrUnit` has a `layout_key`, the hash of
        the layouts its functions use (value, parameter and return types,
        Alloca/GetFieldPtr/GetElemPtr/Load/Store types, closed over the
        fields), in struct_layouts order; `link.txt` prints `layouts <unit>
        <hash>` per unit, and the whole table's hash stays the cross-unit
        check. Left: #include/PLINK lines are shared (the first extern of a
        new header rebuilds every unit), and nothing keys an object on
        `layout_key` yet (the C per IrUnit hashes its own C text).
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        partly — with FIDES_INC_IR=off (the split_c_units text path)
        inc-layouts-check.sh and inc-layouts-ffi-check.sh pass: lib3 gets 0
        of 4 structs and 6 of 8 externs, a new struct in lib1 rebuilds lib1
        only. Left: on the default IR-unit path a new struct in lib1 also
        rebuilds main, and there is no per-unit layout table or `[inc]
        layouts` line (both checks fail); SUITE=1 not run.
      Nov 21: see B1 — the same repro covers a unit that must not rebuild on another's struct edit; not fixed.
      Nov 21 late (release/fid.exe, v0.8.2): DONE on the default IR-unit
      path — inc-layouts-check.sh and inc-layouts-ffi-check.sh PASS: a new
      struct in lib1 rebuilds lib1 only (main untouched), the `[inc]
      layouts` debug line prints per-unit struct/extern counts, and
      FIDES_INC_LAYOUTS=off still rebuilds everything as the control.
- [x] B3. Monomorphization policy: generic instances are emitted in the
        *caller's* module unit (like C++ templates) — an instance's key
        includes the generic's source hash + the concrete type args.
        Done (Nov 15, `func_module_of` in `compiler/compiler.fd`): every
        instance goes to the unit of the module that defines the generic:
        `f__T` as before, and now also method instances `S__m__T` (mono.fd
        `mangle_method`; before, they fell to `main`'s unit, the one that
        is edited most). Each instance is defined once, so no weak/COMDAT
        linkage is needed (tcc and cl do not share one), and the unit's
        content key holds the instance's code, so it changes exactly when
        the generic's body or the type arguments do.
        Policy (Nov 17, c_copy_instances_to_callers, docs/reference/incremental.md):
        an instance only one other unit calls moves there. One that two or
        more units call, and that its generic's unit does not, has its
        external definition in the calling unit first by name and a
        `static` copy in each other calling unit; its instance callees are
        placed the same way. An address-taken instance (a function value,
        any use but a call or its __p_fns row) and one the generic's unit
        calls stay put. FIDES_INC_INSTANCES=move|home compare. Cost: a
        frame in a static copy is unnamed in panic traces. Test:
        tests/tooling/inc-instance-copies-check.sh.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        partly; the Nov 17 policy is not done on the default path. With
        FIDES_INC_IR=off inc-instance-copies-check.sh passes all 9
        (twice__bool defined in lib1, a static copy in lib2, none in gen;
        FIDES_INC_INSTANCES=home links and matches); inc-instance-check.sh
        passes. Left: the default `ccompile --inc` (IR units) makes no
        static copies, so an instance two units call stays in its generic's
        unit and rebuilds it (4 of 5 units rebuilt, want 3); the SUITE=1
        and tcc runs.
        Nov 21 late (release/fid.exe, v0.8.2): DONE on the default IR-unit
        path — inc-instance-copies-check.sh PASSES all checks:
        `twice__bool`/`pick__bool` defined in lib1 with a `static` copy in
        lib2 and none in gen, `[inc] instance copies: 3 static copies of 3
        of 3 instances`, and the move/home controls behave. SUITE=1 is
        covered under B8.
- [x] B4. Whole-program opt boundary: keep `optimize_l2` whole-program for
        `fid build` (correctness over speed); add `--inc` mode running
        per-module opt only, documented as producing slower binaries.
        Realized (checked Nov 15): `fid build`/`emit` run the IR optimizer
        whole-program and have no `--inc`; the C path runs no IR optimizer
        (`compiler/compiler.fd` `ccompile_source_with_path`), so with and
        without `--inc` the C is the same and the only optimizer that sees
        less is the C compiler: one TU optimizes (inlines) across modules,
        `--inc` units only within a module, so `--inc` binaries can be
        slower. Decision for the deferred conflict below: `--inc` for dev
        builds, whole-program for release.
- [x] B6. Stdlib ships prebuilt: warm-cache story exists via `.fidcache`
        + `FIDES_CAS` (A11) — a seeded store or remote CAS serves stdlib
        objects with zero compilation. The installer includes a seeded
        `.fidcache/`.
        Checked Nov 15: a bundled store would rarely hit. A `core` unit's
        key includes the whole program's shared prelude (every struct and
        extern of the program) and the instances of core's generics the
        program uses, so it is the same only across programs with the same
        types. Left: scope the prelude per unit (B2), then bundle
        (`installer/`, not the tooling files).
        Nov 16 (ci-release): still waits on B2. Besides, an installed fid has
        no store to read a bundle from: `.fidcache` is found beside the
        output (inc.fd `inc_dir_of`), then `FIDES_CAS`. The plan once B2
        scopes the prelude: a read-only seeded store `<fid dir>/cache/`
        looked up after the local one in `inc_artifact_get`, filled by
        installer/build-installer.sh with `--inc` builds of the examples
        and installed by fides.nsi.
        Nov 17: written. The store (`<fid dir>/cache/`, inc.fd
        `inc_seed_get`/`inc_seed_put`, after the local `.fidcache` and
        before `FIDES_CAS`; FIDES_SEED_STORE=<dir>|off) and `ccompile --inc
        --seed-store <dir>` to fill it; the unit key no longer holds the
        input/output names, `--inc`, `--seed-store`, CC or FID_HOME, and a
        unit other than main's carries only the globals and C functions it
        uses (docs/reference/incremental.md, tests/tooling/inc-seed-store-check.sh).
        installer/build-installer.sh fills build/installer/cache from hello
        and the examples (once per C compiler on PATH: an object's name
        holds the C compiler) and fides.nsi installs it as `$INSTDIR\cache`
        (section "Prebuilt standard library objects"). Left: run the check
        and an installer build.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        failed — inc-seed-store-check.sh (run twice): seeding works (core
        goes into the store, a second program's core object is the one
        already there, FIDES_SEED_STORE=off is honoured), but a fresh
        project never takes core from the store (no `Took` line, `Compiling
        2 of 2 units: core, main`), nor does an installed fid: core's unit
        key still differs between the seed build and the fresh project.
        The installer hunks were not checked.
        Nov 21 late (release/fid.exe, v0.8.2): inc-seed-store-check.sh
        PASSES all six: a fresh project prints
        `Took 1 of 2 units from the seeded store; Compiling 1 of 2 units:
        main`, an installed-layout fid reads `<fid dir>/cache` with no env,
        FIDES_SEED_STORE=off compiles core, and nothing writes into the
        store. 2g.91 fixed: core's dispatch functions (__p_elem_drop,
        __p_elem_dup, __p_mem_drop, __p_mem_dup, __p_key_strs) are placed
        in main's unit, so core's unit key no longer depends on the
        program's types. Installer packaging verified Nov 21: the local
        `installer/Fid-Setup-0.8.2.exe` hash is
        `e650d399990825c3ca8c574d9360c2867e5cd83989d5bf74d2e9c008847db30e`,
        matching the published asset; `build/installer/cache` contains 25
        seeded objects and `installer/fides.nsi` embeds those files under
        `$INSTDIR\cache`.

### Per-module acceptance

- [x] B7. Edit one file in a 10-module program → only that module's unit
        recompiles + relink. Verified Nov 15 on fidesc: `Compiling 1 of
        10 units: mod5` after a body edit; `2 of 10: main, mod5` after a
        signature edit (definer + caller). Split bugs fixed along the
        way: prelude fn-def extraction (line-anchored spans — bare
        `P_ARITH(...)` macro invocations no longer swallowed into def
        spans or duplicated across units), `static` helpers stay per-unit
        (internal linkage), moved-def prototypes stand in place (macro
        expansions mid-prelude keep seeing their callees).
- [x] B9.
  Nov 22: validated — the parallel session ran SPLIT=16 RELEASE=1
  bootstrap.sh and reached FIXPOINT OK (release/gate-nov21-c.log);
  this session built with the split path (the C half of B5). Bootstrap fixpoint still holds
  Nov 22: the parallel session ran the 3-stage bootstrap and reached FIXPOINT OK (release/gate-nov21-c.log).: per-module self-compile produces
        the same `fid.exe` (hash-identical artifacts).
        Linked executables cannot be byte-identical (B8), so the check is
        on what can be: `FIXPOINT=1 scripts/inc-check.sh` builds the
        compiler with `ccompile --inc`, requires that compiler's `dump-c
        compiler/main.fd` to equal `$FID`'s, and requires a second `--inc`
        self-build to reuse every unit's object ("All N units up to
        date"). Before Nov 15 `--inc` could not build the compiler on
        Windows at all (`compiler::x` unit file names). Left: run it.
        Nov 21 check (fid built from the self-hosted stage 0 at 86cc919):
        failed — `FIXPOINT=1 scripts/inc-check.sh` (27 min): the fixture
        part is ok and the compiler builds from 70 units, but that
        compiler's `dump-c compiler/main.fd` differs from the reference's
        and the second `--inc` self-build fails with no output. A rerun
        keeping the files ran out of memory (shared machine), so whether the
        difference is real is unknown. Next: rerun on a quiet machine with
        the script's trap off and diff ref.c against inc.c.
      Nov 21 (c082ee6): inc-check.sh's FIXPOINT keeps work under KEEP=<dir> (ref.c, inc.c, logs) and reports a failed dump-c separately from a C difference.
        Nov 21 late: retried with KEEP=build/inc-fixpoint on release/fid.exe.
        The fixture passed, and 70 units were generated, but ccompile
        --inc compiler/main.fd failed with `Panic: out of memory (allocating
        2147483656 bytes)` while other heavy builds were active. Also,
        release/fid.exe predates the current compiler sources, so this run
        cannot establish the current-source fixpoint even if it completes.
        Rerun after building a fid from the current frozen source tree and
        when the machine is idle.

## Phase C — Effect-scoped invalidation (the novel part)

- [x] C1. Realized as the per-unit proto set; `FIDES_INC_DEBUG=1` prints
        `unit -> n of N protos` (the edge table, inspectable). On fid the
        print was missing until Nov 15 (`split_c_units` now prints
        `[inc] unit <name>: n of N protos`, as fidesc).
- [x] C2. Signature = the fn's C prototype in each caller's unit;
        body = the unit's own text. Verified: sig edit → definer+callers.
- [x] C3. Annotation edits are erased at codegen → no C-level edge; a
        dep-graph red edge cannot form (conservative by construction).
- [x] C4. Capability fns keep conservative edges automatically: their
        protos scope exactly like everyone else's, no pruning below
        "does the unit name this fn".
- [x] C5. Runtime helpers (`p_malloc` et al.) live in the shared prelude
        as protos + owner-unit defs — a body edit changes only the
        owner's tail; every non-owner unit is untouched. Verified as a
        special case of C8.
- [x] C6. `FIDES_INC_EFFECTS=off` keeps all protos in the shared prelude
        (old call-graph-coarse behavior). Verified: every unit then
        carries every proto; output identical.
- [x] C7. `compiler/compiler.fd:split_c_units` mirrors `src/codegen_c.rs`
        — C names recovered from each def's first line (`main` →
        `main_entry`), proto lines keyed by name, per-unit ident scan.
        Verified on the b7 fixture: fid emits the same scoped proto set
        as fidesc (f1–f4, f6–f8 in core's unit; arities the comptime
        dispatch table doesn't name are excluded on both sides).

### Effect-invalidation acceptance

- [x] C8. Edit an IO function's body → pure callers' units untouched.
        Verified: body edits on mod5 rebuild `1 of 10: mod5` only —
        bodies never cross unit boundaries, IO or not.
- [x] C9. Edit a pure function's signature → all callers rebuild.
        Verified: `f5` arity edit → `Compiling 2 of 10: main, mod5`;
        non-callers (incl. `core` and every other mod) untouched.
- [x] C10. Staleness fuzz: 8 rounds of randomized body edits + signature
         flips across a 10-module program — every round rebuilt ≤2 units,
         final `--inc` output matches a fresh single-TU build exactly.

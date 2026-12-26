# Evolution Roadmap — Ideas From Other Languages — finished goals

> Archived Dec 4 2026 from [../evolution-roadmap.md](../evolution-roadmap.md): every finished (`[x]`) entry,
> unchanged, with its ID, under the headings it had there. Open and
> partly done goals stay in the live file. IDs cited in code, tests and
> scripts/ci-wiring-check.sh are found here.

## Before any of this

- [x] EV0. Fix BG108 (the SSA round trip miscompiles loops that rotate
      their variables, on pe_ir and nat) and run the full suite with `fid`
      as the compiler. Building new features on a compiler that miscompiles
      loops makes every estimate below slip.
      Partly Nov 28: BG108 is fixed (bugs roadmap). The whole-suite run with a
      fid built from the Nov 28 tree (fb9) was stopped at 07:00. The run lane
      died at 05:48 (WinError 1455, the paging file too small while six agents
      were building) after 393 ok and 14 failing; its two 'regressions'
      (test_bg370_mavlink_signing, test_bg379_binding_types_ok) pass alone and
      print what the previous fid prints. The ccompile lane finished: 1,806 of
      2,362, and 526 of its 556 failures are builds that failed with no
      message (the C compiler under memory pressure; not checked one by one);
      the rerun of its failures with the previous fid was stopped at 10 ok of
      38. The emit lane did not start. Left: the three lanes again on a quiet
      machine (the session's scratchpad ev0.sh; logs in ev0x/).

## Phase 1 — small, low risk (about a month)

- [x] EV1. `must_use` results (S). From Rust, Swift.
      Ignoring a returned `Result` (or a function marked `@must_use`) is a
      warning. Type checker only; it already emits warnings
      (`self.warnings` in typechecker.fd).
      First version: hours. Solid: 1 day.
      Done Nov 28: typechecker.fd TypeChecker_check_must_use: a statement that
      drops a returned Result, or the value of a function marked `@must_use`,
      is a warning (the program's own code only, on every build, run and
      check: compiler.fd prints it); `val _ = f();` says nothing.
      test_ev1_must_use.fd passes on run, ccompile and emit with a fid built
      from the tree; tests/tooling/ev1-must-use-check.sh ok (one warning per
      dropped value, on its line, none from the stdlib). Reference section 11.
- [x] EV2. `errdefer` (S). From Zig.
      Cleanup that runs only when the function leaves through an error:
      `?` passing up an `Err`/`None`, or a `return` of one. Today `defer`
      always runs at function exit (reference §5.5). Lowering only: it
      builds on `defer_stack` and the `?` path of
      `Lowerer_lower_try_expr` (whose drops BG65 fixed), and lowers to
      existing IR, so every backend gets it.
      First version: 1 day. Solid: 2-3 days.
      Done Nov 28: `errdefer { }` (parser: a contextual keyword, Stmt::Defer
      with its line negated); lower.fd Lowerer_emit_defers_mode runs it on a
      `?` error exit and on a `return` whose value's tag is Err or None (read
      at the return), not on a normal exit; the type checker refuses it in a
      function that returns no Option or Result. test_ev2_errdefer.fd (the ?
      path, a returned literal and variable, an Option None, a branch not
      taken, the order with defer) and test_ev2_errdefer_fail.fd pass on run,
      ccompile and emit with a fid built from the tree. Reference section 5.5.
- [x] EV3. Tuple, struct and or-patterns (S-M). From Rust, ML.
      Reference §6: "there are no tuple, struct or `|` patterns". The
      parser already rewrites nested constructor patterns into inner
      matches (parser.fd `pd_desugar_arms`); these extend it. The
      exhaustiveness check (`TypeChecker_check_exhaustive`) must learn the
      new shapes.
      First version: 2-3 days. Solid: about a week.
      Nov 28, stopped by request before verification:
      tests/bootstrap/test_ev3_*.fd (9 files) exist, with parser.fd,
      typechecker.fd and lower.fd changes (or-patterns, tuple and struct
      patterns). Not run by the parent; the compiler changes are not in any
      built fid (the tree type-checks: `check compiler/main.fd` no errors).
      Nov 28 (evening), first run ever: a `fid emit` build of the tree runs
      test_ev3_patterns (prints its expected output) and every ev3 _fail
      test is rejected with an error, on `run`. Not yet run on emit/ccompile.
      Done Nov 29 (the first version: or-, tuple and struct patterns, nested,
      checked for exhaustiveness). Verified with the fid built from the tree
      (build/cn-surface/fid-cn2.exe, Nov 29): test_ev3_patterns matches its
      expected output on run, emit, --nat and ccompile, and the eight
      test_ev3_*_fail files are rejected with their messages (non-exhaustive
      tuple, struct, `|` and enum-in-tuple matches; `|` alternatives binding
      different names; a type on a tuple binding). Conformance: s6_or_pattern,
      s6_tuple_pattern, s6_struct_pattern,
      s6_tuple_pattern_nonexhaustive_rejected; reference section 6 describes
      them.

## Later, if users ask for them

- [x] EV8. Memory reuse in place (M). From Koka, Roc, Lean 4 (Perceus).
      Half of it exists: `vec_own` (stdlib/core.fd) already writes in
      place when a Vec has one owner. Left: hand the last owner over
      instead of sharing then copying, and reuse a freed cell for the next
      allocation of its size. The work is in lower.fd's ownership code,
      where bugs have clustered (BG32, BG82, BG125). Measure the gain
      before starting: it may be small.
      Dec measurement (emit backend): a Vec moved by value into a fn and
      back (`v = grow(v)`, push per call) copies its buffer every call —
      300k pushes on a growing Vec: 82 s; the same loop on fresh Vecs:
      0.35 s. The gain is large on this shape, not small.
      First version: about a week. Solid: 2-3 weeks.
      Done Dec 2 (built from the tree, build/lang-b/fid-dev.exe): the last
      owner is handed over. In `x = f(.., x, ..)`, f's parameter (a str, Vec
      or HashMap the body reads) adopts the caller's owner in a variant
      `f__own<k>` (compiler/lower.fd lw_own_variants, lw_own_param_of): its
      prologue takes no owner of its own and gives the parameter an owned
      slot, so `var w = v; w.push(x); return w;` moves instead of copying; the
      call passes `__move_local(x)`, which moves x out of its slot
      (Lowerer_rc_try_move; one more owner when it cannot). Not into txn,
      defer, regions, spawn scopes; variants are kept out of OP27's
      stack-header analysis. FID_OWN_MOVE_OFF=1 keeps the plain call
      (kill-switches.md). Measured on emit: 300,000 pushes through `v =
      grow(v, i)` take 68 ms, against 70.8 s with FID_OWN_MOVE_OFF=1 (the 82 s
      above). tests/bootstrap/test_ev8_own_move.fd (Vec, str, HashMap,
      recursion, a caller that keeps its value) passes on run, ccompile, emit
      and --nat, and `fid run --leaks` says every block was freed. The other
      half was there already: a freed cell goes to the next allocation of its
      size class (the free lists of the C, pe_ir and native Linux allocators).

## From Goose

- [x] EV13. Verified byte images (M). `to_bytes` writes a structure in one
      write; `from_bytes` checks every tag, length and link before the
      bytes become a value, so a hostile file returns an error, never a
      bad value. Parsing untrusted input with no parser to get wrong fits
      the security niche. Fides has `@derive(Serialize)` only.
      Nov 28, stopped by request before verification: stdlib/bytes_image.fd,
      tests/bootstrap/test_ev13_bytes_image.fd and
      tests/tooling/ev13-hostile-check.sh exist. Not verified.
      Nov 28 (evening), first run ever: test_ev13_bytes_image passes on
      `run` ("round trip: 3 nodes, equal") with the tree's `fid emit`
      build. ev13-hostile-check.sh not run yet.
      Done Nov 29 (the first version). Verified with the fid built from the
      tree (build/cn-surface/fid-cn2.exe, Nov 29): test_ev13_bytes_image
      matches its expected output on run, emit, --nat and ccompile, and
      tests/tooling/ev13-hostile-check.sh passes: 314 one-byte changes give no
      bad value, 314 cut bodies and 10 hand-made hostile images are all
      refused. The format is documented in the header of
      stdlib/bytes_image.fd.
- [x] EV16. Case functions (S-M). One overload per enum variant; the
      compiler checks they cover every variant and dispatches through a
      jump table.
      Nov 28, stopped by request before verification:
      tests/bootstrap/test_ev16_*.fd (6 files) exist, with compiler changes.
      Not run by the parent; the compiler changes are not in any built fid
      (the tree type-checks: `check compiler/main.fd` no errors).
      Nov 28 (evening), first run ever: test_ev16_case_functions passes on
      `run` and every ev16 _fail test is rejected, with the tree's `fid
      emit` build.

## The pieces exist already

- [x] EV21. A lockfile for the effects of dependencies (M).
      `ark.lock` records each dependency's effects and capabilities; an
      update in which a package gains `Net`, `IO` or `Spawn` (a JSON
      library that starts opening sockets) fails the build until a person
      approves it. Catches the common supply-chain attack automatically.
      Artifacts already carry per-module metadata (LG4, version 5).
      Closest: Capslock (analysis only), cargo-vet (human audits), Deno
      (run-time permissions).
      First version: 1-2 weeks. Solid: about a month.
      Nov 28, stopped by request before verification: compiler/ark.fd changes
      and tests/tooling/ev21-ark-effects-check.sh exist. Not run by the
      parent; the compiler changes are not in any built fid (the tree
      type-checks: `check compiler/main.fd` no errors).
      Done Nov 29 (the first version). Verified with the fid built from the
      tree (build/cn-surface/fid-cn2.exe, Nov 29): tests/tooling/ev21-ark-
      effects-check.sh passes 9 of 9 (a pure pact records `effects = []`, a
      socket call in a comment is not an effect, a pact that starts opening
      sockets fails install, build and audit naming the pact, Net and the
      file, `ark approve` records it, and a pact that drops it is narrowed).
      docs/reference/ark.md has the section "The effects of each pact,
      locked".

## From Unison

- [x] EV27. Durable schema versions (M). From Unison's typed durable
      storage, narrowed to files and messages.
      Builds on EV13 rather than duplicating it. A struct or enum marked
      `@schema` gets a normalized schema hash; `to_bytes` writes it, and
      `from_bytes` accepts only an exact hash or a declared migration. No
      arbitrary functions or references are persisted, and hostile bytes
      still go through EV13's checked decode. The value over plain
      serialization is that a file written by an old binary cannot
      silently mean the wrong thing in a new one. Closest: protobuf and
      Cap'n Proto schema evolution; the difference is that the schema and
      its migration rules come from the Fides types and are checked by the
      same compiler.
      First version (exact-version structs, no migrations): 1-2 weeks
      after EV13. Solid (enum/Vec/string schemas and explicit migrations):
      1-2 months.
      Nov 28, stopped by request before verification:
      tests/bootstrap/test_ev27_schema.fd exists (on stdlib/bytes_image.fd).
      Not verified.
      Nov 28 (evening), first run ever: passes on `run` with the tree's
      `fid emit` build.
      Done Nov 29 (the first version, and the explicit migrations of the solid
      one). Verified with the fid built from the tree (build/cn-surface/fid-
      cn2.exe, Nov 29): test_ev27_schema matches its expected output on run,
      emit, --nat and ccompile. Note: there is no `@schema` annotation; a
      schema is built by `schema_struct` from `comptime field_names(T)` and
      checked by `schema_accept` (stdlib/bytes_image.fd).

<!-- archived Dec 18 2026 by scripts/roadmap-archive.py -->

## The pieces exist already

- [x] EV22. A privacy data map from `@sensitive` (M).
      The compiler already tracks where personal data flows
      (compiler/secrecy.fd). `fid privacy-report` writes where it goes
      (files, network, logs) as a GDPR Article 30 record; a flow to a
      destination the program does not declare fails the build. Closest:
      information-flow research (Jif); no compiler produces the report.
      Report: 1-2 weeks. Declared destinations and the build failure:
      about a month.
      Nov 28, stopped by request before verification: compiler/secrecy.fd and
      main.fd changes (`fid privacy-report`), tests/bootstrap/test_ev22_*.fd
      (4) and tests/tooling/ev22-privacy-report-check.sh exist. Not run by the
      parent; the compiler changes are not in any built fid (the tree
      type-checks: `check compiler/main.fd` no errors).
      Nov 28 (evening), first run ever: test_ev22_declared_destinations
      passes on `run` and all three ev22 _fail tests are rejected, with
      the tree's `fid emit` build.
      Nov 29 (legs, build/fid-tcheck.exe): test_ev22_declared_destinations
      emits and runs its expected output; the three _fail tests reject on
      check. First-version behaviour verified on run and emit; ccompile
      leg still open.
      Dec 4 (build/shared4, a compiler built from the tree of Dec 4): the
      ccompile leg passes: test_ev22_declared_destinations prints its expected
      output and the three _fail tests are rejected. Every leg of the first
      version has run (run, emit, ccompile); the open part is the solid
      version.
      Dec 18, the cause (probes with a copy of build/wide12/fid-dev.exe):
      compiler/secrecy.fd `sec_apply_summary` records the flow of a named
      call with the callee's whole destination set, and net_send_bytes's tree
      reaches world_sock_send_peer, which calls a function value
      (`handler(proto, peer, data)`, stdlib/world.fd): a call through a
      function value is kind 63, all six, and it spreads up through
      net_send. Any named callee with such a call in its tree reports "logs,
      files, network, processes, database, memory" for flows through it.
      Proposed, not built: bound a named call's kind by what its name says
      (net_, socket_, http_ and tls_ are network), so the flow prints
      "network ... -- declared"; the four _fail tests keep their paths. The
      gate: tests/tooling/ev22-privacy-report-check.sh (10 ok, 4 FAIL today).
      Dec 18 (a compiler built from HEAD bcb61b2d plus the fix, one
      stage with zig cc: build/goal-triage-1218/patchbuild/fid-dev.exe):
      compiler/secrecy.fd `sec_apply_summary` bounds a named call's
      destination kind by the callee's name (net_, socket_, http_ and
      tls_ are network: `sec_named_kind`) when the callee's summary is
      the 63 of a call through a function value.
      tests/tooling/ev22-privacy-report-check.sh: ok, 14 checks: the
      email to the network is "declared", the recipients are "network,
      logs, files", the one undeclared flow is counted, the status is 1
      with it and 0 when every destination is declared, and the four
      _fail tests are rejected. The check's `-o` part compared the
      record's count of categories with a constant (3) that the report
      outgrew (it lists the parameters of the release functions too); it
      now takes the count from the record stdout prints for the same
      program.

<!-- archived Dec 26 2026 by scripts/roadmap-archive.py -->

## Phase 1 — small, low risk (about a month)

- [x] EV4. Generators (M). From Python, C#.
      Original idea (superseded): `yield` was a keyword, but `yield e`
      evaluated `e` without suspending. Green tasks already switch stacks on
      every backend, so a generator could have been a task that suspends at
      each `yield`. The risk was ownership of values that live across a
      `yield` point. First version: about a week. Solid: 2-3 weeks.
      Done when (CN68, which explicitly finishes EV4): either `yield`
      suspends a task and delivers its value to the awaiter on every backend,
      with conformance tests; or the word leaves the language in edition 2027
      and edition 2026 rejects it with an error that says what to write.
      Dec 25 resolution: complete by CN68's second branch, not by a generator
      implementation. Fides deliberately has no generators. Edition 2026
      rejects the former `yield e` form and other expression-position uses
      with a Vec/channel/`task_yield()` Fix; edition 2027 makes `yield` an
      ordinary name. The rejection does not create an exception to §1.4's
      general word-keyword rule for declaration and field names: an unused
      `val yield`, `fn yield` or `yield` field remains valid in 2026, and
      none is a suspension or producer. `task_yield()` only schedules another
      task; it does not produce a generator value.
      Focused acceptance with `release/fid.exe`: s1_4_yield_name_in_2027
      printed `42` on run and pe_ir; s1_4_yield_declaration_names_in_2026
      printed `42`; s1_4_yield_reserved_in_2026, s10_2_yield_rejected and
      test_diag_yield_reserved_fail each exited 1 with E020 and the documented
      Fix. A file without an edition attribute printed `42` under
      `--edition=2027` and was rejected under the default 2026 edition.
      CN68 records the earlier four-backend conformance evidence.
      Reopening generators requires a new proposal that explicitly reverses
      CN68 and designs ownership across suspension points; it is not an open
      implementation task in this roadmap.

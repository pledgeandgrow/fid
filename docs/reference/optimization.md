# Optimization: size, speed and debuggability

What `fid` does to make a program small or fast, what it gives up for
that, and how to turn each part off. Optimisation roadmap OM90. The
switches named here are all listed in
[docs/verification/kill-switches.md](../verification/kill-switches.md); the
commands in [tool.md](tool.md).

The examples are steps for `scripts/guide-check.py`:

    python scripts/guide-check.py --fid release/fid.exe --guide docs/reference/optimization.md

runs each `fid` block in a fresh directory and compares what it prints with
the "Output:" block after it. (Written Dec 4; the checker has not run on
this page yet.)

## 1. The modes

A build is one of four modes. The default is the one to ship; the others
trade something for something.

| Mode | Command | Fides mid-end | C compiler | Native code | Gives up |
|------|---------|---------------|------------|-------------|----------|
| default | `fid ccompile f.fd -o f` / `fid emit f.fd -o f` | on | `-O2` | optimized | nothing: exact panic traces stay |
| debug | `--debug` | off (no iropt, rules or e-graph: SP13) | `-O0` | default code generation | speed of the program; builds fastest |
| size | `--size` | on, unrolling off | `-Os`, sections and linker GC | no loop alignment, no inline vector bodies (TG19) | some speed; outside profiling (below) |
| debug info | `-g` (with any mode) | on, named slots kept (OM134) | as the mode says | DWARF / PDB; a panic prints the failing frame's values (CE8) | some size |

`--release` asks the C compiler for `-O2` explicitly (the default unless
`FIDES_CC_OPT` says otherwise). `--cc-opt 0|1|2|3|s` (or `FIDES_CC_OPT`)
picks the C compiler's level and wins over all of these; a program over
16 MB of C is compiled at `-O0` unless told otherwise (gcc and clang take
tens of minutes on one that large).

The interpreter (`fid run`) has no modes: it runs the IR as lowered.

## 2. What every build does

These are on in every mode, `--debug` included, because they change
neither what a program prints nor its panics:

- **Reachability.** `fid emit` lowers only the functions reachable from
  `main` (compiler/reach.fd); entry-like annotations (`@export`,
  `@interrupt`, ...) are roots, property annotations (`@pure`,
  `@constant_time`, ...) are not (FC15). The C path emits only what the
  final live graph reaches: functions, prototypes, strings, globals, types
  and externs (`cg_compute_live`, OM31–OM37).
- **Shared code.** Identical functions are folded on the machine layer
  after an exact compare (FC16), and generic instances share one body when
  their code is the same (mono).
- **Checks the compiler can prove.** A bounds or overflow check the range
  facts prove cannot fail is removed (compiler/checks.fd). The others
  stay in every mode: there is no unchecked mode.

What reachability cut in hello (generated C, OM40, Dec 1): 2,446,106
bytes and 76,849 lines before, 1,130,141 bytes and 34,142 lines after;
147 logical trace frames, was 447.

## 3. Panics and traces

A panic prints its message and the logical call stack of Fides functions,
in every mode: the trace is built from the machine stack and the function
tables (`__p_fns`), not from per-call bookkeeping, so it costs no time
until something panics.

Create `overflow.fd`:

```fides
fn add(a: i64, b: i64) -> i64 {
    return a + b;
}

fn main() {
    println("before");
    val big: i64 = 9223372036854775807;
    println(add(big, 1));
}
```

`fid run overflow.fd` prints `before` on standard output, then on
standard error `Panic: Integer overflow on addition` with `add` and `main`
in the trace, and exits with status 1. (Not a checked step: the guide
checker counts a non-zero exit as a failed step.)

- `-g` adds each frame's local values to the trace on the native paths
  (CE8; `emit -g` on pe_ir, the Linux targets and `--nat`).
- What a panic prints does not depend on the mode yet: a compact or
  minimal panic mode for size (OM75, OM76) is planned, not built.

## 4. Size

Measure first. `python scripts/size-report.py` reads an executable (PE or
ELF) and its generated C and writes JSON and Markdown: sections, the
largest symbols, the runtime against generated code, metadata (OM1, OM5);
`--stats` on the C path also prints the panic tables' file names and
bytes (OM74).

`--size` on `ccompile` (OM81) is one mode: the C leaves out what only
outside profiling needs (the `FID_PROF` sampler and the `__p_prof_anchor`
that `fid profile --pid` finds a program by; both stay when the program
calls `p_prof_*` itself), the C compiler gets `-Os` and
`-ffunction-sections -fdata-sections`, and the linker drops unused
sections (`--gc-sections`, `-dead_strip` on macOS, `/Gy /Gw` with cl; tcc
has no such option). On `emit`, `--size` is the machine layer's: no loop
alignment, no inline vector bodies, no unrolling.

Create `small.fd`:

```fides
fn main() {
    var total: i64 = 0;
    var i: i64 = 0;
    while i < 10 {
        total = total + i;
        i = i + 1;
    }
    println(total);
}
```

```bash
fid run small.fd
```

Output:

```
45
```

Built both ways (`fid ccompile small.fd -o small` and `fid ccompile
small.fd --size -o small-size`), the two print the same line; the second
is smaller. How much depends on the C compiler and the linker: the sizes
are measured by tests/tooling/om-c-prune-modes-check.sh, not promised here.

Bare-metal primitives (port I/O, MSRs, page tables) are not declared in a
hosted program's C unless it calls one (OM47).

## 5. Speed

The default mode is the fast one. Beyond it:

- **Profile-guided builds.** `fid run --profile f.fd` records which
  branches and blocks run; `fid emit f.fd --profile-use <profile>` lays
  out the cold ones last (PGO; `FID_NAT_OFF=pgolayout` turns that off).
- **The target CPU.** `--cpu x86-64-v3|x86-64-v4` lets the machine layer
  use BMI1 and wider vectors; `--cpu cortex-m3|m4|m7` on the Thumb targets
  (floats there are FC13).
- **`@simd`** on a loop asks for vectorization with relaxed cost limits
  ([simd-annotation.md](simd-annotation.md)).
- `fid explain f.fd [name]` prints which checks the optimizer removed and
  which it kept, and why (CP3); `fid explain f.fd --alloc` where a
  function allocates (CP2); `fid lint --perf` quadratic patterns in loops
  (CP9).

## 6. Escape hatches

When an optimization is suspected, turn it off and compare. Each switch
changes the output of the compiler only, never the meaning of the program,
so a different result is a bug in the switched-off part
(docs/verification/miscompile-log.md says how to file it).

| To get | Use |
|--------|-----|
| no mid-end at all | `--debug` (or `--no-opt` on `emit`) |
| one mid-end pass off | `--no-pass=<name>` or `FID_IROPT_OFF=<name>` (e.g. `inline`, `licm`, `promote`, `rangejoin`) |
| one machine-layer pass off | `FID_NAT_OFF=<name>` (e.g. `split`, `coalesce`, `fold`, `fregs`) |
| one pe_ir pass off | `FID_PE_OFF=<name>` (e.g. `ra`, `tail`, `layout`) |
| every function lowered, not only the reachable | `FID_LOWER_ALL=1` |
| whole-program C (no pruning) | `FID_C_PRUNE=0`, `FID_C_REACH=0` |
| every C function kept and registered for lookup by name | `FID_C_REGISTER_ALL=1` (OM31) |
| what pruning dropped | `FID_C_PRUNE_DIAG=1` (`[c-prune] dropped: <name>`) |
| the IR verifier and the allocation checker on every build | `FID_VERIFY=1` |
| every mid-end pass checked by translation validation | `--validate` (compiler/tv.fd, VF6) |

The pruning switches are part of the build cache's key, so switching one
does not reuse a build made without it.

## 7. Dynamic lookup

A function is reachable when a call names it. A function reached only by
its name at run time (a string given to a lookup) is not: pruning removes
it. A program that looks functions up by name must keep them:

- export it (`@export`), which makes it a root on every path;
- or build with `FID_C_REGISTER_ALL=1` on the C path, which keeps and
  registers every function (larger).

A missing callee is a build error that names the function and the edge
that was expected (OM114), not a wrong result at run time.

## 8. Limitations

- There is no single `-O` level for the Fides mid-end apart from
  `--debug` (OM82); its passes are switched one by one.
- No link-time optimization across separately compiled units (`ccompile
  --inc`): a whole-program build already sees everything (OM83).
- The C path runs no IR optimizer: the C compiler optimizes it.
- Panic detail is the same in every mode (OM75, OM76 not built).
- Several parts of section 4 and the C switches of section 6
  (`FID_C_REGISTER_ALL`, the `--size` profiling cut, the dropped-function
  list) were written on Dec 4 and had not been built or run when this page
  was written: see each goal's entry in
  docs/roadmap/optimisation-roadmap.md for its state.

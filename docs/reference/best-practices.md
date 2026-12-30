# Working on the Compiler: Lessons

Rules for changing `fid` (`compiler/*.fd`, `stdlib/core.fd`, the runtimes)
that each come from something that broke. Build and test commands, the
high-risk files and the known traps are in [AGENTS.md](../../AGENTS.md);
what a change must pass is in [CONTRIBUTING.md](../../CONTRIBUTING.md).
Pitfalls of writing Fides programs are in
[language-guide.md § 17](language-guide.md#17-pitfalls).

## Know the baseline

Run the checks your change affects before you change anything, and again
after: a failure you did not measure first cannot be told apart from one you
caused. Several suite tests fail on purpose or for known reasons
([known-bugs.md](known-bugs.md), [status.md](status.md)).

## The wider the blast radius, the smaller the change

Lowering (`lower.fd`), the type checker, `core.fd`, the register allocators
and encoders (`nat_ir.fd`, `nat_enc.fd`, `pe_ir*.fd`) and the image writers
touch every program; a wrong byte there corrupts output silently. Change
them one fix at a time, with a test, and do not tidy neighbouring code in
the same change ("while I'm here" fixes make a regression impossible to
place). Put a risky new behaviour behind a switch (`const NAME: bool`, or
an `FID_*_OFF` variable, listed in
[kill-switches.md](../verification/kill-switches.md)) so it can be turned
off and compared.

## Find the layer before the line

When a program misbehaves, find the first stage whose output is wrong:
`fid dump-tokens`, `dump-ast`, `dump-ir`, `dump-mir`, `dump-c`, `fid
disasm`, and `FID_NAT_DUMP=<function>` for the machine IR. Run the same
program on `fid run`, `ccompile`, `emit` and `--nat`: the backend that
differs points at the stage. `FID_VERIFY=1` runs the IR verifier and the
register-allocation checker on the native paths. Shrink the program first
(`fid reduce`): the smaller the reproducer, the faster the search.

## The oracle can be wrong

`fid run` (compiler/interp.fd) is the reference the suites compare against.
When it and a backend disagree, check the interpreter too: if it is wrong,
every backend that "matches" it is wrong as well. The suite's reference is
a C-built `fid` when a release is judged; an emit-built one gives the same
verdicts on the task tests (FC74, Dec 30), but not the same order of many
panic traces on stderr (BG525).

## A passing test is not a proof

A test shows that one output matched. Miscompiles that only show with
certain register assignments, ABI mistakes that only bite when a clobbered
register is live, and wrong code that happens to print the right thing all
pass. Read the generated IR or machine code when you change code
generation, keep the calling conventions in
[calling-conventions.md](calling-conventions.md), and fix a miscompile only
with a test that fails without the fix (CONTRIBUTING.md).

## No hidden size or layout assumptions

Take field offsets and sizes from the struct layout, never from
`index * 8`: enum fields are `(1 + payload)` words, and packed or
`@repr(C)` structs differ. A wrong offset shows up as unrelated tests
failing. When a stack-frame or spill layout is computed in one place and
used in another (allocator and prologue), change both together.

## Deterministic output

The same input must give the same bytes: caches, the bootstrap fixpoint and
golden comparisons depend on it. Do not let a hash map's slot order reach
generated code (walk sorted keys or a `Vec`), and do not use random numbers
in the compiler. `scripts/determinism-check.sh` compiles twice and compares;
`scripts/determinism-scan.py` lists code that walks map slots.

## Debug output is temporary

Remove debug prints before committing: they confuse the test harness, which
reads stderr for `Panic:` and `error:`. A print worth keeping goes behind an
environment variable (`FID_*`) and is documented with the others.

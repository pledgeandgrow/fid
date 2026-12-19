# tests/midend — the mid-end regression corpus (OM132)

Small programs, one per family of IR optimizer passes (compiler/iropt.fd,
compiler/iropt_me.fd, compiler/ssa.fd). Each one exercises a case where its
pass fires and edge cases where it must not change the result: an aliasing
write, a call with effects, a loop that never runs, overflow at the i64
limits, NaN.

| File | Passes (`//@ pass:` lines) |
|------|----------------------------|
| fold.fd | fold; fold,sccp,simplify |
| sccp.fd | sccp; branchfacts; sccp,branchfacts,fold |
| gvn.fd | gvn; gvn,forward |
| gvn_ops.fd | gvn; gvn,forward (exact assertions for every keyed operation class) |
| licm.fd | licm; licm,licmguard,licmcall |
| dse.fd | dse; dse,dalloca,lendref |
| dce.fd | dce; dce,quietcall |
| inline.fd | inline,inline2,inlineclo; inline2 |
| promote.fd | promote; ssa,promote |
| loops.fd | iv; unroll; iv,unroll,ivsr,ssaexit |
| version.fd | version; version,vecdata,vecalias |
| devirt.fd | devirt; devirt,dynspec,closuredevirt |
| tailcall.fd | tailcall |
| paramrange.fd | paramrange; paramrange,retrange |
| forward.fd | forward; forward,placefwd,loadhoist,sra |
| sra.fd | sra (OM140; structs and constant-indexed fixed arrays) |
| joinfwd.fd | joinfwd (OM136; `//@ on:` enables it for this file) |
| matchfacts.fd | matchfacts; matchfacts,tagcse |
| tagcse.fd | tagcse (OM150); tagcse,matchfacts |

## Format

- `// Expected output:` followed by one `// <line>` per line of stdout; the
  block ends at the first line that is not such a comment. The program
  exits with status 0.
- `//@ on: <names>`: enable opt-in passes through `FID_IROPT_ON` for this
  file's IR checks and runtime lanes.
- `//@ pass: <names>`: one per line; `<names>` is given to `FID_IROPT_OFF`
  as it is (a comma list turns several passes off at once). Pass names are
  those of docs/verification/kill-switches.md.
- `//@ ir: <fn>|<line>`: after optimization, `<fn>` printed by `fid opt --fn`
  must contain exactly `<line>` after leading and trailing whitespace is
  removed. The final block/instruction totals pin the overall IR shape; an
  individual instruction line can also pin a fold or rewrite.
- `//@ ir-off: <names>`: disable these passes only while producing IR for the
  file's exact assertions. Use this to keep small functions from being inlined
  away before their own optimized IR can be checked; runtime lanes are unchanged.

## Running

```bash
FID=release/fid.exe bash scripts/midend-check.sh             # every file
FID=release/fid.exe bash scripts/midend-check.sh tests/midend/gvn.fd
MIDEND_MODES="emit" MIDEND_OFF=0 bash scripts/midend-check.sh  # one lane, no reruns
```

Each program runs on `fid run`, `fid emit` and, on Windows, `fid emit
--nat`; the output must be the expected block. For every `//@ pass:` line
the two native lanes are built again with that `FID_IROPT_OFF` and must
print the same (the interpreter and the C path run no IR optimizer, so
they have no pass-off rerun). The script prints `ok`/`FAIL` per program,
lane and switch and exits 1 on any failure.

## Adding a case

Keep a program small and its output exact; give each edge case a printed
value that differs when the optimizer gets it wrong. Run it with
`fid run` first to get the expected block, then through the script.

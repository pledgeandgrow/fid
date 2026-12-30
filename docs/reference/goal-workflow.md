# Goal workflow

How an agent session works a roadmap goal through to "done" on the shared
development machine. The roadmaps (docs/roadmap/roadmap.md and the files it
indexes) cite these rules by number. The queue and run log of the Nov 27
night run that this page was written for are in git history.

## Hard rules

1. **One folder.** Work only inside this repository: no worktree, export or
   copy of the tree elsewhere.
2. **Another session edits this tree at the same time.** Before you touch a
   file, run `git status --porcelain -- <file>`. If it is modified or staged
   and you did not edit it yourself, do not edit or commit it: mark the goal
   `waiting` and take the next one. The other session may commit by
   sweeping the tree, so keep your edits uncommitted for as short a time as
   possible.
3. **Commit only your own files, by path** (`git add -- <files>`, then
   `git commit -m "<one line>" -- <files>`), and only when the user has
   asked for commits. Never `git commit -a`, `git add .`, push, `git stash`,
   `git reset`, `git checkout` of a file or `git clean`; never delete a file
   you did not create.
4. **Done means proved.** Change a goal's mark to `[x]` only when the
   entry's own definition of done holds on this machine, and write what ran
   into the entry: a dated note with the numbers and the binary. Otherwise
   leave the mark and add a dated note with the precise gap.
5. **One heavy job at a time.** A compiler build and a whole-suite run never
   overlap each other or another session's build. The limit on this machine
   is the commit limit, not free RAM: compare `CommitLimit - CommittedBytes`
   before a build (AGENTS.md); `fid emit compiler/main.fd` peaks at about
   2.7 GB of commit (5.4 GiB before Dec 25), and it needs `--memory=low`
   until BG521 is fixed.
6. **A result under pressure is not a result.** "out of memory" in a
   compiler log, a build that dies with no error text, a shell `fork`
   failure: wait for memory and run it once more before recording anything.
7. **Time.** A scheduled run works for at most 80 minutes: it finishes the
   goal in its hands, writes its notes, and stops.
8. **A step for a lane this machine cannot run is proved on a branch
   first.** The macOS lanes (bash 3.2, BSD tools) and the Editors job (no
   Emacs here) exist in CI only. Dispatch the workflow on a branch
   (`gh workflow run editors.yml --ref <branch>`; `main.yml` accepts
   `workflow_dispatch` too) and read its log before the step goes to main,
   or leave that lane out and say so in the entry. On Dec 30 two steps
   wired in without that stopped in CI: one on a bash 3.2 array, one on an
   Emacs check written from memory.

## Which compiler validates what

- **Standard library, `tools/`, tests** are read at run time: the newest
  release or development `fid` validates them with no build.
- **A change in `compiler/*.fd` needs a build**, to a side name, never over
  `release/fid.exe` or `release/fid-dev.exe`:

  ```
  OUT=build/<name> SPLIT_OPT=-O1 JOBS=1 CC="zig cc" bash scripts/build-selfhost.sh
  ```

  `build-selfhost.sh` first runs `scripts/stage0-check.sh`: the stage 0
  must still `check compiler/main.fd`. Read the script's last line: it says
  how many units were built at which level. Use a stage 0 built from a tree
  as new as the one you build (AGENTS.md, build provenance).
- **Three backends for every new or changed test**, then `--nat`:

  ```
  CC="zig cc" python scripts/verify/expect.py --fid <fid> --backends run,ccompile,emit <test.fd>
  ```

  Run a new test through the interpreter once before writing its expected
  output into it. The suite's reference (`fid run`) is a C-built fid when a
  release is judged; an emit-built one gives the same verdicts on the task
  tests (FC74, Dec 30), but not the same order of many panic traces on
  stderr (BG525).

## Procedure for each goal

1. Read the entry in its roadmap.
2. **Reproduce.** Find or write the test (for a bug,
   `tests/bootstrap/test_bg<N>_<name>.fd` with the entry's trigger and an
   `// Expected output:` block). If it already behaves, the fix is in the
   tree: go to step 4.
3. **Fix**, the smallest change that makes the entry's rule true.
4. **Validate:** the test on the three backends, and the gate the entry
   names.
5. **Record:** the mark and a dated note in the entry (rule 4).

Gate scripts live in tests/nattools and tests/tooling. A gate that needs
Linux needs a working WSL: test it first with
`wsl.exe -e sh -c 'echo wsl-ok'`. A path given to `fid serve` on stdin is
converted by no shell: give it `cygpath -m` paths.

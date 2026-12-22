Artifacts preserved before deleting C:\Users\pledg\png\fid\artifacts on 2026-12-22.

What was kept:

cleanup/
  MANIFEST.txt, ARCHIVE-LOG.txt, SHA256SUMS.txt
      Regression summaries and archive provenance for the deleted stable/bisect/worktree snapshots.
  worktrees/*/
      metadata plus complete tracked diff.patch files for p-lang-cn74, wt-base, wt-mm23,
      wt-mm53, and intended-tree. Their base commits are in p-lang git history.
  worktrees/intended-tree/om13-core-roots-check.py
      The one substantive untracked validation script not found in p-lang git history.
  ci-deltas-2026-12-22.tar.gz
      Compressed copy of the ci-fix-validation delta source snapshots:
      staged-tree-vs-intended-tree and rv-tp-fix-tree-vs-intended-tree. These were the only
      copies of those alternate source trees. Bulky validation logs, generated binaries,
      QEMU output, Zig/tooling copies, and reproducible build scratch were not kept.

ux-fides-os-merge/
  fides-os-premerge.diff and fides-os-premerge/
      Rollback snapshot of fides-os before the ux merge. Kept because fides-os still has
      substantial uncommitted merge work.
  ux-git-status.txt, ux-unstaged-vs-index.patch, apply_clean.py, resolve_merges.py
      Merge state/tooling. ux-source.tar.gz was not kept: all 610 non-build source files in it
      were verified byte-identical to the still-existing ux/ tree.

What was deliberately not kept:
  * ux merge preview/conflict scratch output (reproducible/intermediate).
  * desktop-analysis diffs (generated analysis scratch).
  * stable/bisect tarballs and detailed QEMU logs (historical evidence; summaries are in cleanup/MANIFEST.txt).
  * ci-fix-validation bulk logs, generated C/IR, binaries, toolchains, and build harvest scratch.

This directory is an archive, not part of the compiler build. Nothing in p-lang references it.

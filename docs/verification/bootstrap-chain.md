# Release-to-release bootstrap chain (CN101)

Each row below is generated from a hash-checked release evidence package.
An empty table means no historical link has been recorded; it is not a
claim that the chain is complete. Replays also require a byte-identical
compiler. The independent fidesc diverse-double-compiling overlap remains
a separate acceptance item.

| Current | Previous seed | Target | Source commit | Seed SHA-256 | Compiler SHA-256 | Fixpoint log SHA-256 |
|---|---|---|---|---|---|---|

Verified recorded links: **0**.

Replay one link with `python3 scripts/release_chain.py replay --evidence <link.json> --work <fresh-dir>`.
The checkout used for replay must contain full Git history, because the fresh
clone checks out the recorded historical source commit.

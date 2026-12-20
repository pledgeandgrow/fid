# Fid visibility tracking

External-platform presence and promotion actions for the language. Own-site
content (fid-lang.org blog, docs) is not tracked here — this file is only
about platforms that belong to others, where the audience already is.

Legend for status: **live** = action completed and publicly visible;
**pending** = submitted, waiting on a third-party maintainer;
**ready** = content prepared, blocked on an account or a human step.

## Completed actions

| Date | Platform | Action | Status | Links |
|------|----------|--------|--------|-------|
| 2026-12 | Rosetta Code | Language page created: `Category:Fid` with language infobox (machine-compiled, no GC, strong/static, imperative), features, links | live | https://rosettacode.org/wiki/Category:Fid |
| 2026-12 | Rosetta Code | Listed in the master language index (`Category:Programming Languages`) | live | https://rosettacode.org/wiki/Category:Programming_Languages |
| 2026-12 | Rosetta Code | 9 task implementations published, each verified against the real compiler before posting: Hello world/Text, FizzBuzz, Fibonacci sequence, Factorial, 100 doors, Even or odd, Leap year, 99 bottles of beer, Palindrome detection | live | e.g. https://rosettacode.org/wiki/FizzBuzz#Fid |
| 2026-12 | learnxinyminutes.com | Full "Learn Fid in Y minutes" tutorial (463 lines); every code block extracted and run through release/fid.exe before submission; lint-rule compliant (80-col, UTF-8, no CR) | pending | https://github.com/adambard/learnxinyminutes-docs/pull/5683 |
| 2026-12 | proglangdesign.net | Language catalog entry in `_data/projects.yml` (alphabetical, 122-char summary, tags: compiler/interpreter/systems/static types/strong types) | pending | https://github.com/proglangdesign/proglangdesign.github.io/pull/261 |
| 2026-12-20 | ChessMax/awesome-programming-languages (848★) | Fid entry in the F section (between Ficl and Fig); total and section counts bumped per repo convention. Maintainer merges language PRs in batches every few weeks | pending | https://github.com/ChessMax/awesome-programming-languages/pull/567 |
| 2026-12-20 | robertmuth/awesome-low-level-programming-languages (289★) | Full template entry (implementation language, backends, memory management, highlights) with hello-world and fibonacci snippets verified against release/fid.exe before submitting. Maintainer merges nearly everything within weeks; zero open PR backlog | pending | https://github.com/robertmuth/awesome-low-level-programming-languages/pull/21 |
| 2026-12-20 | ericspring08/Awesome-Programming-Languages (32★) | `Languages/Fid.md` page plus alphabetical README line after F#, per CONTRIBUTING.md. Low visibility and merge activity is sporadic (last merge 2026-05), but cost was minimal | pending | https://github.com/ericspring08/Awesome-Programming-Languages/pull/89 |
| 2026-12-20 | leostera/awesome-alt-langs (108★) | One-line entry between Fennel and flix, matching the list's flat lowercase style. Maintainer merges language additions every few weeks (Dec/Oct/Sep 2026) | pending | https://github.com/leostera/awesome-alt-langs/pull/27 |

| 2026-12 | dev.to (@pledgeandgrow) | First post drafted via API: "My compiler builds itself byte-for-byte — no LLVM, no assembler, no linker" (article id 5318770, unpublished draft; source in `build/visibility/devto-fixpoint.md`). Every fact verified against status.md/selfhost.md | ready | review at the draft URL, publish on approval |

Notes:

- PR forks live under the `mehdi-berel` GitHub account, branch `add-fid` in
  each: `mehdi-berel/learnxinyminutes-docs`, `mehdi-berel/proglangdesign.github.io`,
  `mehdi-berel/awesome-programming-languages`,
  `mehdi-berel/awesome-low-level-programming-languages`,
  `mehdi-berel/Awesome-Programming-Languages-1` (ericspring08 fork; GitHub
  appended the suffix), `mehdi-berel/awesome-alt-langs`.
- Rosetta Code account: `Pledgeandgrow` (email confirmed). Edits are done by
  driving the authenticated browser session — the site blocks direct API
  access behind Cloudflare. Page *creation* is hcaptcha-walled for new
  accounts; edits to existing pages pass fine.
- Verified implementations are kept in `build/rc-rosetta/` (gitignored)
  with `SUBMISSION-PACK.md`.

## External platforms: verified status (2026-12-20)

Alive and worth using:

| Platform | Type | Access path | Notes |
|----------|------|-------------|-------|
| rosettacode.org | implementation wiki | browser session, account exists | can scale to dozens more tasks autonomously |
| hanabi1224/Programming-Language-Benchmarks | benchmark suite | GitHub PR | accepts new languages; review is sporadic but merges happen |
| esolangs.org | hobby-language wiki | needs account | the appropriate wiki at this stage |
| wikidata.org | structured data | needs account | lower notability bar than Wikipedia; feeds knowledge graphs |
| dev.to | article platform | needs account | mirror posts with canonical URL |
| hackernoon.com | article platform | needs account | open submissions, wide distribution |
| phoronix.com | press | tip email/form | covers small languages with toolchain/benchmark angles |
| lwn.net | press | guest post | deep-dive material fits their audience exactly |
| devclass.com | dev news | pitch/tip | covers niche language releases |
| thenewstack.io | dev news | pitch | "what is X" language coverage |
| v2ex.com | community (Chinese) | needs account | receptive to self-hosted-toolchain stories |
| oschina.net | press (Chinese) | needs account | writes up even small project releases |
| habr.com | articles (Russian) | needs account + Russian translation | strongest PL-hobbyist audience anywhere |
| zenn.dev | articles (Japanese) | needs account | optional |
| r/ProgrammingLanguages | subreddit | needs Reddit account | expects creators to post; zero backlash risk |
| r/compilers | subreddit | needs Reddit account | bootstrap/PE-encoder story fits |
| r/adventofcode | subreddit | needs Reddit account | December solution megathreads, time-sensitive |
| Handmade Network (discord.gg/hmn) | Discord | join + participate | closest ideological fit; relationships required |
| programming.dev | Lemmy | needs account | senior-dev crowd, cross-post deep dives |
| lobste.rs | link aggregator | invite-gated | exact demographic; need an invite |
| !!Con (bangbangcon.com) | conference | CFP | 10-min talks, perfect fit for the fixpoint story |
| FOSDEM emerging-languages devroom | conference | CFP, opens ~October | the classic venue at this stage |
| CCC events | conference | lightning talks | low bar, technical audience |
| Software Unscripted | podcast | host pitch | language-design interview format, exact fit |
| CoRecursive | podcast | host pitch | language-creation story format |
| FLOSS Weekly | podcast | host pitch | welcoming to small projects |
| Try It Online (tio.run) | online runner | maintainer negotiation | redundant with own playground, low priority |

Verified dead — do not spend time:

| Platform | State |
|----------|-------|
| 99-bottles-of-beer.net | server unresponsive |
| programming-idioms.com | domain expired (NXDOMAIN) |
| pldb.com | domain for sale; repo still commits but the site is gone |
| The Computer Language Benchmarks Game (classic) | site alive but CONTRIBUTING.md: "unlikely to add other language implementations"; updates ~once a year |
| langdev.net | unreachable; community fragmented |
| aalhour/awesome-compilers | last merged PR Nov 2022; unmaintained despite 10k stars |
| gendotnew/programming-languages | last merged PR Jan 2024; unmaintained |
| patrickporto/awesome-compilers-languages | nothing but dependabot merges since 2021 |
| dev-aniketj/awesome-programming-languages | nothing but dependabot merges; 5 stars |
| gorciu-official/Awesome-Languages | personal 4-star list, no merged PRs at all |
| forkingachild/helloworlds | last merged PR 2024-07; 108 stars but unmaintained |
| mathvbarone/awesome-programming-languages | untouched since 2017 |
| TheBestUser01234567890/awesome-languages | 1 star, untouched since 2022 |
| savannahostrowski/awesome-pl-resources | learning-resources list (books/courses), not a project catalog; inactive since 2023 |

Not yet — revisit later:

| Platform | Blocker |
|----------|---------|
| Wikipedia article | notability: needs independent press coverage first; a premature article gets deleted publicly, which is worse than nothing |
| exercism.org | needs a committed track maintainer |
| GitHub Linguist (.fd recognition) | needs hundreds of repos using .fd first |
| Hacker News Show HN | one-shot resource; wait until install-to-running-binary is under 5 minutes on macOS/Linux, and the blog assets exist |
| leachim6/hello-world (12k★) | contributing.md bars authors from adding their own language without multiple independent notability sources; revisit once press coverage exists. Merges are also sporadic (last merge Jan 2026) |
| angrykoala/awesome-esolangs | wrong fit: fid is not an esoteric language, and the list's scope is enforced |
| dundalek/awesome-lisp-languages | wrong fit: fid is not a lisp |
| ilevd/clojure-like | wrong fit: Clojure dialects only |
| thechampagne/langs-in-zig | wrong fit: languages implemented in Zig only; fid is self-hosted |
| hummanta/awesome-compilers | active (merges monthly) but organized by the language each compiler is implemented in; fid's compiler is self-hosted fid, so there is no honest category — the frozen Rust bootstrap does not make it "a Rust-implemented language" without misleading readers |

## Ecosystem artifact registries (2026-12-20)

fid is more than the language: `editors/` holds a VS Code extension,
tree-sitter grammar (with committed parser.c and queries), zed extension,
helix/neovim/sublime/emacs support, and `tools/jupyter_kernel.fd` is a full
Jupyter kernel. Registries for these are PR targets of their own. Verified
status:

| Registry | Verdict | Detail |
|----------|---------|--------|
| jupyter/jupyter wiki "Jupyter kernels" | blocked | canonical kernels list, but the wiki is permission-restricted: `git push` as mehdi-berel gets 403, and wikis have no PR flow. The kernel itself is verified end-to-end: `tests/tooling/jupyter-kernel-check.py` PASS through real jupyter_client (kernel_info, execute -> 42, clean shutdown). Prepared row, ready if access is ever granted: `\| Fides \| [fid-jupyter-kernel](https://github.com/pledgeandgrow/fid/blob/main/docs/guides/jupyter.md) \| Jupyter (protocol 5.3) \| fid on PATH \| \| Written in Fides; speaks ZMTP 3.0 itself over TCP, no ZeroMQ library \|` — sorted after the F# row |
| zed-industries/extensions | PR submitted | active registry; `path` key in extensions.toml supports extensions inside monorepo subdirectories, so the submodule points at pledgeandgrow/fid (pinned to public main) with `path = "editors/zed"` — no separate extension repo needed. PR: https://github.com/zed-industries/extensions/pull/8739 (fork `mehdi-berel/extensions`, branch `add-fides`; the submodule clone was built from the local repo to skip a 204 MB download — the gitlink records the public commit). CI fixes applied after submission: (1) zed's packager reads the license only from the extension directory itself, so `editors/zed/LICENSE` (MIT) was added in fid `43b4e25c` and the submodule re-pinned; (2) `git submodule add` appends to `.gitmodules` unsorted and CI enforces `pnpm sort-extensions` output byte-for-byte, fixed in the fork (the sort script's two deps were run straight out of pnpm's `.pnpm` store because npmjs tarball downloads kept timing out). Remaining blocker: the zed CLA at https://zed.dev/cla requires a zed.dev sign-in via GitHub OAuth as mehdi-berel — needs the user's credentials in the browser, then `@cla-bot check` on the PR |
| nvim-treesitter/nvim-treesitter | not ready | hard requirements fid does not meet yet: grammar "tested by users", CI using tree-sitter's upstream workflows on the grammar repo, ts_query_ls-checked reference queries. Monorepo location is supported (`location` key), so the blockers are CI and user testing, not layout |
| helix-editor/helix | ready but half a day of work | `subpath` in grammar sources supports monorepos; needs `[[language]]`+`[[grammar]]` entries in helix's languages.toml, queries copied/adapted into runtime/queries/fides (capture names differ from the nvim ones), `cargo xtask docgen` + `query-check` verification (needs a Rust toolchain locally) |
| wbond/package_control_channel | needs dedicated repo | active (Dec 2026), but Package Control installs the referenced repository wholesale — a 204 MB compiler monorepo cannot be the package. Needs a small `sublime-fides` repo with the two editors/sublime files |
| melpa.org | needs packaging work first | MELPA recipes can point into monorepos (`:files` spec), but editors/emacs/fides.el is a fragment: no lexical-binding line, no package headers, fails package-lint as-is. Rewrite (~40 lines) + byte-compile test first |
| ml-tooling/best-of-jupyter | skip | auto-generated ranked list; projects enter through metrics collection, not editorial PRs; fid's kernel is not a standalone repo with measurable stats |
| qinfer/grpc_infer as LLM-inference projects | not listable yet | real quantized GGUF inference and a gRPC inference service exist in stdlib, but they are libraries, not user-facing products (no CLI, no server binary a user runs). Revisit when an `fid infer` style tool ships |

## Next actions

Executable by an agent autonomously (no user action needed):

1. Scale Rosetta Code: add 10-20 more task implementations through the
   existing browser session (every task is another indexed page).
2. hanabi1224/Programming-Language-Benchmarks: implement the benchmark
   suite in Fid, wire the build config, open the PR.
3. ~~Find further alive catalog-style GitHub repos~~ Done 2026-12-20: PRs
   open on ChessMax (#567), robertmuth (#21), ericspring08 (#89),
   leostera/awesome-alt-langs (#27). The search is exhausted for general
   language catalogs after two independent sweeps (repo search by name
   variants, topic search, maintenance verification of every hit) — every
   other awesome-style list found is dead, scope-excluded or barred by
   conflict-of-interest rules; all are recorded in the dead/scope tables
   above so the same repos are never re-evaluated. New angle needed for
   further catalog PRs: domain-specific lists (embedded, security,
   compiler-writing resources) where fid's domain features fit the scope.

Blocked on user action (account creation or credential handoff, then an
agent can do the rest):

1. dev.to account -> agent writes, publishes, and mirrors posts.
2. Reddit account -> agent drafts posts for r/ProgrammingLanguages and
   r/compilers; user posts or hands over a session.
3. esolangs.org account -> agent writes and maintains the wiki page.
4. wikidata.org account -> agent creates the structured entry.

Human-only (cannot be delegated to an agent):

1. Podcast pitches (CoRecursive, Software Unscripted, FLOSS Weekly) once
   the bootstrap-fixpoint write-up exists as the pitch object.
2. !!Con / FOSDEM / CCC talk submissions and delivery.
3. Handmade Network Discord presence — relationships, not posts.

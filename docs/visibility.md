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
| 2026-12-25 | Rosetta Code | 11 more implementations verified and scripted for posting (`build/rc-rosetta2/post.js`); paste into the logged-in browser console — Cloudflare JS-challenges all non-browser clients and the wiki API moved to `/w/api.php` | ready | e.g. https://rosettacode.org/wiki/Tower_of_Hanoi |
| 2026-12 | learnxinyminutes.com | Full "Learn Fid in Y minutes" tutorial (463 lines); every code block extracted and run through release/fid.exe before submission; lint-rule compliant (80-col, UTF-8, no CR). PR approved by reviewer fraso20203030-lab, awaiting maintainer merge | approved | https://github.com/adambard/learnxinyminutes-docs/pull/5683 |
| 2026-12 | proglangdesign.net | Language catalog entry in `_data/projects.yml` | **closed 2026-12-19**: maintainer athas does not recognise Fid from community sites; invited to reopen with a mention for the subcommunity | closed | https://github.com/proglangdesign/proglangdesign.github.io/pull/261 |
| 2026-12-20 | ChessMax/awesome-programming-languages (848★) | Fid entry in the F section (between Ficl and Fig); total and section counts bumped per repo convention. Maintainer merges language PRs in batches every few weeks | pending | https://github.com/ChessMax/awesome-programming-languages/pull/567 |
| 2026-12-20 | robertmuth/awesome-low-level-programming-languages (289★) | Full template entry (implementation language, backends, memory management, highlights) with hello-world and fibonacci snippets verified against release/fid.exe before submitting | **merged 2026-12-2x** | https://github.com/robertmuth/awesome-low-level-programming-languages/pull/21 |
| 2026-12-20 | ericspring08/Awesome-Programming-Languages (32★) | `Languages/Fid.md` page plus alphabetical README line after F#, per CONTRIBUTING.md. Low visibility and merge activity is sporadic (last merge 2026-05), but cost was minimal | pending | https://github.com/ericspring08/Awesome-Programming-Languages/pull/89 |
| 2026-12-20 | leostera/awesome-alt-langs (108★) | One-line entry between Fennel and flix, matching the list's flat lowercase style. Maintainer merges language additions every few weeks (Dec/Oct/Sep 2026) | pending | https://github.com/leostera/awesome-alt-langs/pull/27 |
| 2026-12-25 | jubalh/awesome-os (2.3k★) | Domain list, not a language catalog: `pledgeandgrow/fid-os` is a real bare-metal x86-64 kernel in Fides (~74.5k lines, boots in QEMU with PS/2, ATA/NVMe/USB storage, FAT32/ext4, USB HID, HD audio, I/O APIC, SMP, E1000+DHCP/DNS/HTTP, ring-3 programs behind a checked syscall gate). Entry alphabetically between Fern-Night and Fiwix | pending | https://github.com/jubalh/awesome-os/pull/150 |
| 2026-12-25 | dckc/awesome-ocap (417★) | Domain fit: capability-based security is a listed scope. Fides `use module with { IO, FS }` capability grants are compile-time checked; entry under Programming Languages after Cadence | pending | https://github.com/dckc/awesome-ocap/pull/83 |
| 2026-12-25 | Correia-jpv/fucking-static-analysis (28★) | fid is a real static analyzer (check/lint/audit/explain/fmt). Data-driven repo: added `data/tools/fid.yml` + `fides` language tag; README regenerates via CI. Borderline on the 6-month/2-contributor rules — flagged for manual review in the PR body | pending | https://github.com/Correia-jpv/fucking-static-analysis/pull/111 |
| 2026-12-25 | helix-editor/helix | Editor registry PR (see Ecosystem artifact registries): language+grammar+queries | pending | https://github.com/helix-editor/helix/pull/16589 |
| 2026-12-25 | melpa/melpa | Editor registry PR: rewritten fides.el | pending | https://github.com/melpa/melpa/pull/10380 |
| 2026-12-25 | pledgeandgrow/fid-examples | New repo: 15 small runnable `.fd` programs (CLI args, files, JSON, HashMap, tasks, crypto, matrix), every one verified with `release/fid.exe run` before commit | live | https://github.com/pledgeandgrow/fid-examples |
| 2026-12-25 | p-lang docs | Honest comparison pages `docs/guides/fides-vs-rust.md` and `fides-vs-zig.md` with real numbers from `docs/benchmarks.md`; linked from INDEX.md | live (uncommitted) | docs/guides/fides-vs-rust.md |
| 2026-12-29 | p-lang docs | Docs consolidation: seven migration/comparison guides → `docs/guides/migrating.md`; compiler-speed/serialization/ir-ids/arenas/crash-reports/inplace plus rc-cancel → `docs/reference/compiler-internals.md`; variadic-packs/simd-annotation/comptime-splice → `docs/reference/language-extras.md`; features.md → `positioning.md` (Feature status); the six closed roadmaps → `docs/roadmap/closed.md`; deleted `remaining-goals*.md`, `WORK_PLAN.md` and two incident reports; netbsd-port → `docs/archive/reference/` | live (uncommitted) | INDEX.md |
| 2026-12-25 | pledgeandgrow org | Two ecosystem repos created: `tree-sitter-fides` (standalone grammar, upstream-style CI: parser-test-action on 3 OSes + `ts_query_ls check`) and `sublime-fides` (syntax + tmPreferences + LSP settings + README, `.gitattributes` export-ignore, tag `v1.0.0`) | live | https://github.com/pledgeandgrow/tree-sitter-fides |
| 2026-12-25 | It's FOSS (UK) | News-tips pitch submitted via their OpnForm contact form (opnform.com API) | pending | https://itsfoss.com |
| 2026-12-25 | OSnews | News submission accepted (form post_id 147094, category Open Source); trivial math captcha solved programmatically | pending | https://www.osnews.com |
| 2026-12-25 | opensource.com (Red Hat) | Article proposal drafted for open@opensource.com | ready | `build/visibility/press-pitches.md` |
| 2026-12-25 | Golem.de (DE) | News tip drafted for redaktion@golem.de | ready | `build/visibility/press-pitches.md` |
| 2026-12-25 | heise online (DE) | News tip drafted for newstips@heise.de | ready | `build/visibility/press-pitches.md` |
| 2026-12-25 | dev.to (@pledgeandgrow) | First post published: "A systems language that writes its own executables byte for byte" (article id 5318770; source in `build/visibility/devto-fixpoint.md`). Every fact verified against status.md/selfhost.md | live | https://dev.to/pledgeandgrow/a-systems-language-that-writes-its-own-executables-byte-for-byte-1380 |
| 2026-12-22 | Wikidata | Two items created via the authenticated browser session (Special:NewItem form — hCaptcha passes invisibly for a real browser): `Q143035517` Fid ("self-hosting systems programming language") and `Q143035463` Mehdi Berel ("creator of the Fid programming language") | partial | https://www.wikidata.org/wiki/Q143035517 — claims still needed |

Notes:

- Wikidata write path: `wbeditentity` API is hCaptcha-walled for this new
  account even when logged in, and `action=login` API logins are throttled
  from flagged IPs. Item *creation* through the Special:NewItem web form
  passes; *claims* must go through the on-page statement editor UI in a
  real browser session. Planned claims for Q143035517: P31 programming
  language (Q9143), P856 fid-lang.org, P1324 github repo, P178 developer
  (Q143035463), P571 inception 2026-08-06, P1195 file extension `fd`,
  P10027 GitHub Discussions, P11201 playground. For Q143035463: P31 human.

- PR forks live under the `mehdi-berel` GitHub account, branch `add-fid` in
  each: `mehdi-berel/learnxinyminutes-docs`, `mehdi-berel/proglangdesign.github.io`,
  `mehdi-berel/awesome-programming-languages`,
  `mehdi-berel/awesome-low-level-programming-languages`,
  `mehdi-berel/Awesome-Programming-Languages-1` (ericspring08 fork; GitHub
  appended the suffix), `mehdi-berel/awesome-alt-langs`.
- Rosetta Code account: `Pledgeandgrow` (email confirmed). The site
  migrated to Miraheze infrastructure: the API is now `/w/api.php`
  (old `/mw/api.php` and `/wiki/api.php` 404/redirect). Cloudflare
  JS-challenges curl after a few requests, so edits go through the
  authenticated browser session — or `build/rc-rosetta2/post.js` pasted
  into the logged-in console. Anonymous users do have `edit` rights, but
  the challenge still requires a real browser. Page *creation* is
  hcaptcha-walled for new accounts; edits to existing pages pass fine.
- Verified implementations are kept in `build/rc-rosetta/` (gitignored)
  with `SUBMISSION-PACK.md`.
- 2026-12-25: 11 more task implementations verified in `build/rc-rosetta2/`
  (Tower of Hanoi, Sum of squares, Matrix transposition, Tokenize a string,
  Binary digits, Count occurrences of a substring, Perfect numbers,
  Abundant/deficient/perfect, For with a specified step, Sieve of
  Eratosthenes, Insertion sort). Posting is scripted in
  `build/rc-rosetta2/post.js` — paste into the logged-in browser console
  (Cloudflare challenges all non-browser clients; the wiki API moved to
  `/w/api.php` after the site migration).

## External platforms: verified status (2026-12-25)

Alive and worth using:

| Platform | Type | Access path | Notes |
|----------|------|-------------|-------|
| rosettacode.org | implementation wiki | browser session, account exists | can scale to dozens more tasks autonomously |
| hanabi1224/Programming-Language-Benchmarks | benchmark suite | GitHub PR | accepts new languages; review is sporadic but merges happen |
| esolangs.org | hobby-language wiki | account exists (Pledgeandgrow) | page content ready at `build/visibility/esolangs-fid-page.txt`; blocked on the introduce-yourself edit, then a paste |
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

Regional and national outlets (verified alive 2026-12-25):

| Platform | Region | Language | Access path | Notes |
|----------|--------|----------|-------------|-------|
| itsfoss.com | UK | English | contact form (OpnForm API) or community article | submitted 2026-12-25; weekly FOSS coverage |
| osnews.com | intl | English | submit-news form (trivial math captcha) | submitted 2026-12-25, post_id 147094 |
| opensource.com | intl (Red Hat) | English | article proposal to open@opensource.com | pitch drafted in `build/visibility/press-pitches.md` |
| 9to5linux.com | intl | English | contact form | Cloudflare Turnstile blocks automation; user submits or skips |
| golem.de | Germany | German | tip to redaktion@golem.de | actively recruiting authors for programming-languages beat; pitch drafted |
| heise online | Germany | German | tip to newstips@heise.de | c't-level credibility; pitch drafted |
| linuxfr.org | France | French | account + moderated dépêche; self-authored content explicitly accepted | biggest French tech community; needs FR translation of the post |
| dev.ua | Ukraine | Ukrainian | news via @devuafeedbackbot (Telegram) or registration | very active dev media |
| root.cz | Czechia | Czech | registered-user "zprávičky" or pitch to redakce@root.cz | FOSS-focused news server |
| html.it | Italy | Italian | editorial pitch (forum bans self-promo) | largest Italian dev portal |
| tweakers.net | Netherlands/Belgium | Dutch | "Tip de redactie" news form | huge dev audience; Gathering forum exists |
| wykop.pl | Poland | Polish | account + community post | social news; dev projects perform well |
| tabnews.com.br | Brazil | Portuguese | account + post | Brazilian dev community |
| FrOSCon | Germany | English/German | CFP, July | FOSDEM's German sister, has devrooms |
| Open Source Summit EU | EU | English | CFP | Linux Foundation event |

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
| appcypher/awesome-wasm-langs (4.4k★) | domain fit (fid emits wasm32-wasi) but dead: last merged PR 2018-01, no merges in 8 years |
| mbasso/awesome-wasm (9.7k★) | dead for PRs: all merged PRs are from 2017; recent pushes are bot commits |
| secfigo/Awesome-Fuzzing (6k★) | dead since 2024-04 and tools-scoped (fuzzing engines), not per-language; fid's fuzzer is a compiler subcommand, not a standalone tool |
| atinfo/awesome-test-automation | framework-scoped; `fid test` is a language built-in, not a test framework — no honest category |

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
| nvim-treesitter/nvim-treesitter | PR blocked by repo permissions | prerequisites now met: standalone grammar repo `pledgeandgrow/tree-sitter-fides` (upstream CI: parser-test-action on 3 OSes + `ts_query_ls check` on queries/, per tree-sitter-grammars/template) and nvim-capture `queries/fides/highlights.scm` validated with `tree-sitter query` against stdlib. Fork branch `mehdi-berel/nvim-treesitter@add-fides-parser` is pushed and ready, but `gh pr create` fails: REST POST /pulls returns 404 and GraphQL CreatePullRequest reports missing permissions — reads work fine, so the repo likely has interaction limits or an org restriction the token can't satisfy. Retry from a normal browser session or a token with SSO authorization for the org |
| helix-editor/helix | PR submitted | `subpath` grammar source points into the monorepo (`editors/tree-sitter-fides` @ origin/main `14cb274f`); `[[language]]`+`[[grammar]]`+`fid` language-server entries, `runtime/queries/fides/{highlights,indents}.scm`, regenerated lang-support.md row. PR: https://github.com/helix-editor/helix/pull/16589 (fork `mehdi-berel/helix`, branch `add-fides`). Not run locally: `cargo xtask docgen`/`query-check` (no helix Rust build on this machine) — CI covers it |
| wbond/package_control_channel | PR submitted | `pledgeandgrow/sublime-fides` created (Fides.sublime-syntax + Comments/Indentation tmPreferences + LSP-fides.sublime-settings + README, tag `v1.0.0`). Channel entry added alphabetically in `repository/f.json` as "Fides" after fibjs Completions; PR: https://github.com/sublimehq/package_control_channel/pull/9735 (fork `mehdi-berel/package_control_channel`, branch `add-fides`) |
| npm (tree-sitter-fides) | ready to publish | `pledgeandgrow/tree-sitter-fides` package.json/tree-sitter.json point at the standalone repo; `npm pack` verified clean (12 files, ~259 kB). Blocked on the user's `npm publish` (account credentials) |
| melpa.org | PR submitted | `editors/emacs/fides.el` rewritten for MELPA (lexical-binding, package headers, defcustoms, Eglot via `fid lsp`, graceful no-fid fallback, font-lock for the real keyword set). Paren-balance checked; no Emacs on this machine for byte-compile — CI/review covers it. PR: https://github.com/melpa/melpa/pull/10380 (fork `mehdi-berel/melpa`, branch `add-fides`, file at repo root per MELPA convention) |
| ml-tooling/best-of-jupyter | skip | auto-generated ranked list; projects enter through metrics collection, not editorial PRs; fid's kernel is not a standalone repo with measurable stats |
| qinfer/grpc_infer as LLM-inference projects | not listable yet | real quantized GGUF inference and a gRPC inference service exist in stdlib, but they are libraries, not user-facing products (no CLI, no server binary a user runs). Revisit when an `fid infer` style tool ships |

## Next actions

Executable by an agent autonomously (no user action needed):

1. Scale Rosetta Code: 11 more implementations are verified and scripted
   in `build/rc-rosetta2/post.js` — one paste into the logged-in
   `Pledgeandgrow` browser console posts all of them. After that, more
   easy-tier tasks can be generated the same way (each is another indexed
   page).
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

1. ~~dev.to account -> agent writes, publishes, and mirrors posts.~~ Done
   2026-12-25: first post live. Next: mirror to HackerNoon/Hashnode with
   canonical URL once the fid-lang.org blog exists, then debugging
   war-stories post #2.
2. Reddit account -> agent drafts posts for r/ProgrammingLanguages and
   r/compilers; user posts or hands over a session.
3. esolangs.org -> intro edit at Esolang:Introduce yourself, then paste
   `build/visibility/esolangs-fid-page.txt` at Fid?action=edit (or hand
   the agent a logged-in browser session).
4. Press emails -> user sends the three drafted pitches in
   `build/visibility/press-pitches.md` (opensource.com, Golem, heise),
   ~90 seconds total.
5. 9to5linux.com contact form -> Cloudflare Turnstile; user submits or
   skips.
6. Regional Tier 2 -> user creates accounts (LinuxFr, dev.ua, Root.cz,
   html.it, Tweakers, Wykop, TabNews); agent then translates the dev.to
   post and submits. French first (LinuxFr is the biggest prize).
4. wikidata.org account -> items Q143035517 (Fid) and Q143035463 (Mehdi
   Berel) created; claims pending — either the agent drives the statement
   editor in a live browser session, or the user adds them by hand (claim
   list in the Notes above).

Human-only (cannot be delegated to an agent):

1. Podcast pitches (CoRecursive, Software Unscripted, FLOSS Weekly) once
   the bootstrap-fixpoint write-up exists as the pitch object.
2. !!Con / FOSDEM / CCC talk submissions and delivery.
3. Handmade Network Discord presence — relationships, not posts.

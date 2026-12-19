# External roadmap

> Finished goals (1) were moved on Dec 4 2026, unchanged and with their IDs,
> to [done/external-roadmap.md](done/external-roadmap.md). This file keeps the open and partly done ones.

> Dec 4 2026: the goals that had no ID got AD17 to AD24 (after competitive's
> AD1 to AD16), so each can be cited.

Goals that no code change can finish: each one needs an outside party, money, or
people using Fides. They were moved here on Nov 21 2026 from the other roadmaps,
which keep a one-line `[>]` pointer where each goal was, so their IDs and
cross-references still work. None of these blocks a release.

## Security review

- [ ] **AD17. Independent security review** of the compiler and the runtime before
      anything is called production ready (from release J9, competitive "Set
      aside"). The internal evidence index is prepared at
      `docs/security/review-index.md`; the review itself needs an outside
      party: not done and not claimed.
  - [ ] External security audit of the compiler (from roadmap.md L10G).
  - [ ] Audit region safety: can it be bypassed? Our own evidence: competitive
        VF11, release M.
  - [ ] Audit capability security: can unprivileged code reach IO/FS/Net?
  - [ ] Audit the effect system: can effects be hidden?
  - [ ] Audit FFI: can unsafe C code bypass Fides safety? `fid audit` lists what
        a program reaches (release M10).
  - [ ] Publish the audit report.
- [ ] **AD18. A bug bounty** (from competitive "Set aside").

## Certification

- [ ] **AD19. A qualified toolchain process** per IEC 62304, ISO 26262 or DO-178C,
      through a certification body (from release L5, competitive "Set aside";
      XL, external).

## Production use

- [ ] **AD5. A real production service of ours**, on Fides, with its incidents
      written up (from competitive AD5; L).
- [ ] **AD16. A first company running Fides in production** (from competitive
      AD16; XL, not only effort).
  - [ ] Find 3 companies willing to pilot Fides in production (from roadmap.md
        L10H).
  - [ ] Document use case, results, lessons learned.
  - [ ] Publish the case studies.
  - [ ] Exit criterion (roadmap.md L10): at least 3 production case studies.

## Community and adoption

- [ ] **AD14. Ten external projects** built on Fides (from competitive AD14; XL,
      not only effort).
      Alias CN96 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN96. Ten packages that are not the author's demos (M).
        Part of AD14.
        Today: the `pacts` index holds one package, `textkit` (Nov 21). AD14
        "Ten external projects" is not started; ST6: no public Fides project
        is known besides this repository's fixtures.
        Done when: the index lists at least ten packages, at least five by
        other people, each with CI that builds with the release compiler;
        `ark install` of all ten works on Windows, Linux and macOS in CI.
- [ ] **AD15. Ten contributors** outside the core (from competitive AD15; XL,
      not only effort).
- [ ] **AD12. A public launch** once the beta gate is met, with honest limits
      (from competitive AD12; M).
      Alias CN98 (cons-roadmap.md, was [ ]), merged here Dec 4 2026. Its entry, as it was:
        CN98. A launch that can be checked (M). Part of AD12.
        Today: 35 stars, 0 forks, 1 to 6 downloads per prerelease (Nov 28).
        AD12 "public launch" is not started. benchmarks.md invites
        corrections, and no post points to it.
        Done when: one post on the website, then one on an aggregator, states
        the language's rules with links to the conformance tests and to the
        benchmark tables reproduced by `bench/run.sh` on a quiet machine; it
        names the open goals of this file as they are; this entry records
        stars, forks and downloads a week later.
- [ ] **AD20. A community forum** (Discourse or similar) and **Discord/Matrix** for
      real-time chat (from roadmap.md L10F). GitHub Discussions exists
      (competitive AD9).
  - [ ] Exit criterion (roadmap.md L10): an active community, forum and chat.

## Teaching and the book

- [ ] **AD21. University course** (from roadmap.md L10I):
  - [ ] Course materials at university level.
  - [ ] Topics: systems programming, memory safety, capability security, effect
        systems.
  - [ ] Lab exercises, using the playground.
  - [ ] Partner with at least one university to teach it (also the L10 exit
        criterion).
  Dec 7: the repo side is verified — `python3 tests/course/check_labs.py
        --structure-only` passes 13/13 labs, and lab01 runs clean with
        release/fid.exe (13 weeks of notes in docs/course/, 13 labs with
        starter/solution/expected.txt). Still open: a university partner
        (external).
- [ ] **AD22. The book in print**: free online, paid print and ebook (from
      roadmap.md L10B). The book itself, `docs/book/`, is code-side work
      (competitive AD6).

## Organisation

- [ ] **AD23. A foundation, full-time staff, conferences** (from competitive "Set
      aside").

## Infrastructure

- [ ] AD24. Dedicated benchmark and fuzzing machines (from competitive "Set aside").
      Provisioning and funding require an external owner; the repository can
      prepare repeatable workloads, but cannot supply dedicated hardware.

## Moved here on Dec 4 2026 from cons-roadmap.md

> These goals kept their IDs and their whole text; cons-roadmap.md keeps a `[>]` line for each.

### J. Ecosystem and the proof that the weaknesses are gone (CN96–CN100) (cons)

- [ ] CN99. A contributor who is not the author gets a patch merged (M).
      Today: the repository has two contributor names, the author's and a
      bot's; 0 forks; four issues carry `good first issue`, all four the
      author's internal to-dos; CONTRIBUTING.md exists and no workflow
      follows it.
      Done when: the steps of CONTRIBUTING.md (install, build the compiler
      from source, run one test, send a change) are followed verbatim by a
      workflow on a clean runner; ten issues carry `good first issue` with
      the test that must pass; one pull request from someone who is not
      the author is merged, and this entry links it.

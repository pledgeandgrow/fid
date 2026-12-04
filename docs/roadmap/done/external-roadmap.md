# External roadmap — finished goals

> Archived Dec 4 2026 from [../external-roadmap.md](../external-roadmap.md): every finished (`[x]`) entry,
> unchanged, with its ID, under the headings it had there. Open and
> partly done goals stay in the live file. IDs cited in code, tests and
> scripts/ci-wiring-check.sh are found here.

## Third-party publishing

- [x] **N3. Publish the VS Code extension on the Marketplace** (from
      release-roadmap N3). Done Nov 28 2026: fid-lang 0.1.0 is live on the
      Visual Studio Marketplace
      (marketplace.visualstudio.com/items?itemName=pledgeandgrow.fid-lang,
      publisher pledgeandgrow) and on Open VSX
      (open-vsx.org/extension/pledgeandgrow/fid-lang, the registry VS Code
      forks — VSCodium, Cursor, Windsurf — actually query; the top hit for
      "fid" there on day one). The extension in editors/vscode/ was brought
      up to the language first: the grammar learned raw strings, float
      exponents and the ~25 keywords added since it was written; the dead
      fides-lang.org links became fid-lang.org; snippets, a changelog, the
      brand icon (docs/fid-logo.svg) and an error dialog that points at the
      install docs were added. Left as polish, not part of this goal: the
      Open VSX namespace verification checkmark (the claim issue for
      pledgeandgrow is filed with Eclipse) and the editor-setup page on the
      website, which still says the extension is not published.

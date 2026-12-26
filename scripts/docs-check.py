#!/usr/bin/env python3
"""Check UTF-8 and local links in tracked Markdown files.

This deliberately checks repository-local targets only. External URL checks
belong in a separate, network-aware job with caching and rate-limit handling.
GitHub-compatible heading anchors are derived locally; inline and fenced code
is masked so examples such as `[text](url)` are not treated as real links.
"""
from __future__ import annotations

import re
import subprocess
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+[^)]*)?\)")
HTML_RE = re.compile(r"\b(?:href|src)=[\"']([^\"']+)[\"']", re.I)
HEADING_RE = re.compile(r"^ {0,3}#{1,6}\s+(.+?)\s*#*\s*$", re.M)
FENCED_CODE_RE = re.compile(r"^( {0,3})(```+|~~~+).*?^ {0,3}\2\s*$", re.M | re.S)
INLINE_CODE_RE = re.compile(r"(`+)(.*?)\1", re.S)
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "data:", "kimi-")


def slug(text: str) -> str:
    """Approximate GitHub's heading slug, including duplicate suffixes."""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[`*~]", "", text)
    text = unicodedata.normalize("NFKC", text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text, flags=re.UNICODE)
    return text.replace(" ", "-")


def mask_code(text: str) -> str:
    """Blank code without changing line numbers."""
    def blank(match: re.Match[str]) -> str:
        return "".join("\n" if c == "\n" else " " for c in match.group(0))

    return INLINE_CODE_RE.sub(blank, FENCED_CODE_RE.sub(blank, text))


def tracked_markdown() -> list[Path]:
    output = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*.md"], cwd=ROOT
    )
    names = [p.decode("utf-8") for p in output.split(b"\0") if p]
    # artifacts-preserved-* are frozen copies of other trees: their links
    # point into the tree they were copied from.
    return [ROOT / n for n in names if not n.startswith("artifacts-preserved-")]


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    files = tracked_markdown()
    texts: dict[Path, str] = {}
    anchors: dict[Path, set[str]] = {}
    errors: list[str] = []

    for file in files:
        rel = file.relative_to(ROOT)
        raw_bytes = file.read_bytes()
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"UTF8 {rel}: {exc}")
            text = raw_bytes.decode("utf-8", errors="surrogateescape")
        resolved = file.resolve()
        texts[resolved] = text
        found: set[str] = set()
        duplicates: defaultdict[str, int] = defaultdict(int)
        for match in HEADING_RE.finditer(text):
            base = slug(match.group(1))
            n = duplicates[base]
            found.add(base if n == 0 else f"{base}-{n}")
            duplicates[base] += 1
        found.update(re.findall(r"\b(?:id|name)=[\"']([^\"']+)[\"']", text))
        anchors[resolved] = found

    checked = 0
    for file in files:
        resolved = file.resolve()
        rel = file.relative_to(ROOT)
        text = texts[resolved]
        link_text = mask_code(text)
        for regex in (LINK_RE, HTML_RE):
            for match in regex.finditer(link_text):
                raw = (match.group(1) or match.group(2) or "").strip()
                if not raw or raw.startswith(EXTERNAL_PREFIXES):
                    continue
                line = text.count("\n", 0, match.start()) + 1
                target = unquote(raw.split("#", 1)[0])
                fragment = unquote(raw.split("#", 1)[1]) if "#" in raw else ""
                if target:
                    dest = ((ROOT / target.lstrip("/")) if target.startswith("/")
                            else (file.parent / target)).resolve()
                else:
                    dest = resolved
                checked += 1
                try:
                    dest.relative_to(ROOT.resolve())
                except ValueError:
                    errors.append(f"LINK {rel}:{line}: {raw} (outside repository)")
                    continue
                if not dest.exists():
                    errors.append(f"LINK {rel}:{line}: {raw} (missing target)")
                elif fragment and dest.suffix.lower() == ".md" and fragment not in anchors.get(dest, set()):
                    errors.append(f"ANCHOR {rel}:{line}: {raw} (anchor not found)")

    for error in errors:
        print(error)
    print(
        f"docs-check: {len(files)} Markdown files, {checked} local links, "
        f"{len(errors)} error(s)"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

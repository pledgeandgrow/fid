#!/usr/bin/env python3
"""
Weekly summary bot for a public GitHub repo.

Collects the past week's activity (commits, merged PRs, releases, closed issues)
and posts a short "journey" post to:

  1. Reddit (a subreddit)        -- implemented below
  2. A second platform           -- stub below; tell me which platform and I'll wire it in

Run locally:
    cp .env.example .env          # fill in your values
    python scripts/weekly-summary/post_weekly.py

Scheduled via .github/workflows/weekly-summary.yml (every Monday 09:00 UTC).
"""

from __future__ import annotations

import datetime as dt
import os
import sys
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

# ----------------------------- config -------------------------------------

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_REPO = os.getenv("GITHUB_REPO")  # "owner/repo"

SUBREDDIT = os.getenv("SUBREDDIT")

REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
REDDIT_USERNAME = os.getenv("REDDIT_USERNAME")
REDDIT_PASSWORD = os.getenv("REDDIT_PASSWORD")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "weekly-summary-bot/1.0")

ENABLE_PLATFORM_2 = os.getenv("ENABLE_PLATFORM_2", "false").lower() == "true"

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")

API = "https://api.github.com"
HEADERS = {"Accept": "application/vnd.github+json"}
if GITHUB_TOKEN:
    HEADERS["Authorization"] = f"Bearer {GITHUB_TOKEN}"


# ----------------------------- github -------------------------------------

def gh_get(path: str, params: dict | None = None) -> list[dict[str, Any]]:
    """Paginate a GitHub API list endpoint and return all items."""
    url = f"{API}/{path.lstrip('/')}"
    out: list[dict[str, Any]] = []
    page = 1
    while True:
        r = requests.get(
            url,
            headers=HEADERS,
            params={**(params or {}), "per_page": 100, "page": page},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        if not isinstance(data, list):
            return []
        out.extend(data)
        if len(data) < 100:
            break
        page += 1
    return out


def iso(d: dt.datetime) -> str:
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def collect_activity(days: int = 7) -> dict[str, list[dict[str, Any]]]:
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    since_iso = iso(since)

    commits = gh_get(f"repos/{GITHUB_REPO}/commits", {"since": since_iso})

    pulls = gh_get(f"repos/{GITHUB_REPO}/pulls", {"state": "all", "sort": "updated", "direction": "desc"})
    prs = [
        p for p in pulls
        if parse_iso(p.get("updated_at")) and parse_iso(p["updated_at"]) >= since
    ]

    releases = gh_get(f"repos/{GITHUB_REPO}/releases")
    rels = [
        r for r in releases
        if parse_iso(r.get("published_at")) and parse_iso(r["published_at"]) >= since
    ]

    issues = gh_get(f"repos/{GITHUB_REPO}/issues", {"state": "all", "sort": "updated", "direction": "desc"})
    closed_issues = [
        i for i in issues
        if "pull_request" not in i                       # exclude PRs (they appear in /pulls)
        and i.get("state") == "closed"
        and parse_iso(i.get("closed_at"))
        and parse_iso(i["closed_at"]) >= since
    ]

    return {
        "commits": commits,
        "prs": prs,
        "releases": rels,
        "closed_issues": closed_issues,
    }


# ----------------------------- summary ------------------------------------

def short(text: str | None, n: int = 90) -> str:
    if not text:
        return ""
    text = " ".join(str(text).split())
    return (text[:n] + "…") if len(text) > n else text


def build_summary(activity: dict[str, list[dict[str, Any]]]) -> tuple[str, str]:
    now = dt.datetime.now(dt.timezone.utc)
    since = now - dt.timedelta(days=7)
    week_label = f"{since:%b %d} – {now:%b %d}, {now:%Y}"

    commits = activity["commits"]
    prs = activity["prs"]
    releases = activity["releases"]
    closed_issues = activity["closed_issues"]

    authors = {c.get("commit", {}).get("author", {}).get("name") for c in commits if c.get("commit")}
    authors.discard(None)

    lines: list[str] = []
    lines.append(f"# {GITHUB_REPO} — weekly summary ({week_label})\n")
    lines.append(
        "Here's what landed this past week. Auto-generated every Monday from GitHub activity.\n"
    )

    lines.append("## 📦 Commits")
    lines.append(f"{len(commits)} commit{'s' if len(commits) != 1 else ''} "
                 f"by {', '.join(sorted(a or '?' for a in authors)) or 'unknown'}.\n")
    for c in commits[:6]:
        commit = c.get("commit", {}) or {}
        msg = short(commit.get("message", "").split("\n")[0], 80)
        author = (commit.get("author") or {}).get("name", "?")
        lines.append(f"- {msg} — by {author} (`{c.get('sha','')[:7]}`)")
    if len(commits) > 6:
        lines.append(f"- …and {len(commits) - 6} more.")
    lines.append("")

    lines.append("## 🔀 Pull requests merged")
    merged = [p for p in prs if p.get("merged_at")]
    lines.append(f"{len(merged)} pull request{'s' if len(merged) != 1 else ''} merged.\n")
    for p in merged[:6]:
        lines.append(f"- [{short(p.get('title'), 80)}]({p.get('html_url')}) by "
                     f"{(p.get('user') or {}).get('login','?')}")
    if len(merged) > 6:
        lines.append(f"- …and {len(merged) - 6} more.")
    lines.append("")

    lines.append("## 🏷️ New releases")
    for r in releases[:5]:
        lines.append(f"- [{short(r.get('name') or r.get('tag_name'), 60)}]({r.get('html_url')}) — "
                     f"{short(r.get('body'), 160)}")
    if not releases:
        lines.append("No new releases this week.")
    lines.append("")

    lines.append("## ✅ Issues closed")
    for i in closed_issues[:6]:
        lines.append(f"- [{short(i.get('title'), 80)}]({i.get('html_url')})")
    if len(closed_issues) > 6:
        lines.append(f"- …and {len(closed_issues) - 6} more.")
    if not closed_issues:
        lines.append("No issues closed this week.")
    lines.append("")

    lines.append(f"👉 [View all activity →](https://github.com/{GITHUB_REPO})")
    lines.append("")
    lines.append("---\n_This post was written by the weekly summary bot._")

    title = f"[{GITHUB_REPO}] Weekly summary — {week_label}"
    return title, "\n".join(lines)


# ----------------------------- reddit -------------------------------------

def post_to_reddit(title: str, body: str) -> str:
    try:
        import praw  # imported here so the script still imports without praw installed locally
    except ImportError as exc:
        raise RuntimeError("praw is required for Reddit posting: pip install praw") from exc

    if not all([REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USERNAME,
                REDDIT_PASSWORD, SUBREDDIT]):
        raise RuntimeError("Missing Reddit credentials (REDDIT_CLIENT_ID/SECRET/USERNAME/PASSWORD/SUBREDDIT)")

    reddit = praw.Reddit(
        client_id=REDDIT_CLIENT_ID,
        client_secret=REDDIT_CLIENT_SECRET,
        username=REDDIT_USERNAME,
        password=REDDIT_PASSWORD,
        user_agent=REDDIT_USER_AGENT,
    )

    submission = reddit.subreddit(SUBREDDIT).submit(title=title, selftext=body)
    return f"https://www.reddit.com{submission.permalink}"


# ----------------------------- platform 2 ---------------------------------

def post_to_platform_2(title: str, body: str) -> str:
    """
    Platform 2: Discord via webhook.

    Posts the weekly summary as a Discord embed. Requires
    DISCORD_WEBHOOK_URL (and ENABLE_PLATFORM_2=true).
    """
    if not DISCORD_WEBHOOK_URL:
        raise RuntimeError("Missing DISCORD_WEBHOOK_URL for Discord posting")

    # Discord embed description limit is 4096 chars; keep a margin.
    desc = body
    if len(desc) > 3900:
        desc = desc[:3850] + "\n…(truncated)"

    payload = {
        "embeds": [
            {
                "title": title[:256],  # embed title limit
                "description": desc,
                "color": 0x5865F2,  # Discord blurple
                "footer": {
                    "text": f"Weekly summary bot • {GITHUB_REPO}",
                },
            }
        ],
        # Fallback plain text for clients that don't render embeds.
        "content": f"**{title}**\n{body[:1900]}",
    }

    r = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=30)
    if r.status_code not in (200, 204):
        r.raise_for_status()
    return f"Discord webhook posted"


# ----------------------------- main ---------------------------------------

def main() -> int:
    missing = [k for k, v in {
        "GITHUB_TOKEN": GITHUB_TOKEN,
        "GITHUB_REPO": GITHUB_REPO,
    }.items() if not v]
    if missing:
        print(f"Missing required env vars: {', '.join(missing)}", file=sys.stderr)
        return 2

    if ENABLE_PLATFORM_2 and not SUBREDDIT:
        print("SUBREDDIT is required even when platform 2 is on", file=sys.stderr)
        return 2

    activity = collect_activity(days=7)
    total = sum(len(v) for v in activity.values())
    print(f"Collected {total} events over the last 7 days.")

    if total == 0:
        print("No activity this week — nothing to post.")
        return 0

    title, body = build_summary(activity)

    posted: list[str] = []

    if SUBREDDIT:
        try:
            url = post_to_reddit(title, body)
            posted.append(f"Reddit: {url}")
            print(f"Posted to r/{SUBREDDIT}: {url}")
        except Exception as exc:  # network/auth errors shouldn't crash the cron run silently
            print(f"Reddit post failed: {exc}", file=sys.stderr)

    if ENABLE_PLATFORM_2:
        try:
            url = post_to_platform_2(title, body)
            posted.append(f"Platform 2: {url}")
            print(f"Posted to platform 2: {url}")
        except NotImplementedError as exc:
            print(f"Platform 2 skipped: {exc}")
        except Exception as exc:
            print(f"Platform 2 post failed: {exc}", file=sys.stderr)

    if not posted:
        print("Nothing was posted (no targets configured).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

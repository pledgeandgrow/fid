# Weekly summary bot

Posts a "what we shipped this week" summary from GitHub to your subreddit (and, eventually, a second platform).

## How it works

Every Monday at 09:00 UTC (`.github/workflows/weekly-summary.yml`) the script:

1. Calls the GitHub API for the last 7 days: commits, merged pull requests, releases, closed issues.
2. Builds a short markdown summary (`# repo — weekly summary`).
3. Submits it as a text post to your subreddit via PRAW.
4. (Optional) Posts to platform #2 — currently a stub.

## One-time setup (Reddit)

1. Create a Reddit "script" app: https://www.reddit.com/prefs/apps → "create another app" → **script** → note `client_id` and `client_secret`.
2. Add these secrets to your GitHub repo (Settings → Secrets and variables → Actions):
   - `REDDIT_CLIENT_ID`
   - `REDDIT_CLIENT_SECRET`
   - `REDDIT_USERNAME` — the bot's Reddit username
   - `REDDIT_PASSWORD` — the bot's Reddit password
   - `REDDIT_USER_AGENT` — e.g. `weekly-summary-bot/1.0 by u/yourname`
   - `SUBREDDIT` — e.g. `yourorg`
3. Make sure the bot account is approved to post in the subreddit (moderator can add it as an approved submitter).

## One-time setup (Discord — platform 2)

1. In your Discord server: **Server Settings → Integrations → Webhooks → New Webhook**.
2. Pick the channel where the weekly summary should be posted, copy the webhook URL.
3. Add the secret `DISCORD_WEBHOOK_URL` to your GitHub repo (Settings → Secrets and variables → Actions).

## Local test

```bash
cp .env.example .env
# edit .env with your values
python scripts/weekly-summary/post_weekly.py
```

`GITHUB_TOKEN` defaults to `github.token` in Actions, so you don't need a separate secret for it.

## Adding / changing platforms

Platform 2 is now Discord. To swap it for another platform (Twitter/X, LinkedIn, Bluesky, …), edit `post_to_platform_2()` in `scripts/weekly-summary/post_weekly.py` and update the secret name in `.github/workflows/weekly-summary.yml` and `.env.example`.

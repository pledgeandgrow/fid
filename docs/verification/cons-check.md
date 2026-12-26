# Consistency check (CN100)

No hosted consistency run has been recorded for this tree yet. The weekly
`cons-check` job writes `results.json` and `report.md` even on failure; Pages
replaces this file from that run's artifact. Missing tools, CI runs, benchmark
comparisons, suite results and release inputs are reported OPEN, never skipped.

Run locally with:

```bash
bash scripts/cons-check.sh
```

A zero-open report is required before CN100 can close.

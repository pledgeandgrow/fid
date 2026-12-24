#!/bin/bash
# infer-ties-diff.sh — the 0018 ties gate: the suite twice over one fid, the
# borrow checker's elided rule and the inferred rule, reporting every test
# whose front-end verdict differs. borrowck is front-end only (a checker bug
# is a silent miscompile, not a crash: docs/reference/borrowchecker.md), and
# `fid check` runs the same checks as `fid run` without executing the
# program, so the check verdicts are the signal.
#
# The two runs' environments are RULE_A and RULE_B (one `NAME=value` each,
# empty for none). Defaults compare the elided rule (FID_INFER_TIES=0) with
# the shipped default (inferred, on since Dec 23). The phase-1 gate (the
# flag as opt-in) ran with RULE_A="" RULE_B="FID_INFER_TIES=1".
#
# Usage: scripts/infer-ties-diff.sh [dir ...]
#   dirs       default: tests/bootstrap tests/conformance tests/verify
#   FID=<path> the compiler (default: release/fid-dev.exe, then release/fid.exe)
#   JOBS=<n>   parallel checks (default 8)
#   LIMIT=<s>  timeout per check (default 120)
# Exit status: the number of tests that differed.
set -u
cd "$(dirname "$0")/.." || exit 1

FID="${FID:-}"
if [ -z "$FID" ]; then
  for cand in release/fid-dev.exe release/fid.exe release/fid; do
    [ -x "$cand" ] && FID="$cand" && break
  done
fi
if [ -z "$FID" ]; then
  echo "infer-ties-diff: no fid found; set FID=" >&2
  exit 1
fi
JOBS="${JOBS:-8}"
LIMIT="${LIMIT:-120}"
RULE_A="${RULE_A-FID_INFER_TIES=0}"
RULE_B="${RULE_B-}"
DIRS=("$@")
if [ ${#DIRS[@]} -eq 0 ]; then
  DIRS=(tests/bootstrap tests/conformance tests/verify)
fi
# SP19: a fid serve answering would check with its (possibly older) binary
unset FID_SERVE

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# The [build]/[prof] log lines and the "no errors (N ms)" line carry timings
# that are not deterministic; errors and program output are what a tie
# changes, so those are compared.
norm() {
  grep -avE '^\[(build|prof)\]' | sed -E 's/\([0-9]+ ms\)//' || true
}

: > "$WORK/list.txt"
for d in "${DIRS[@]}"; do
  [ -d "$d" ] || continue
  for f in "$d"/*.fd; do
    [ -f "$f" ] || continue
    printf '%s\telided\n' "$f" >> "$WORK/list.txt"
    printf '%s\tinfer\n' "$f" >> "$WORK/list.txt"
  done
done
NTOTAL=$(( $(wc -l < "$WORK/list.txt") / 2 ))
echo "infer-ties-diff: $NTOTAL tests x 2 rules, $JOBS jobs, fid=$FID"
echo "  rule A: ${RULE_A:-<default>}   rule B: ${RULE_B:-<default>}"

running=0
while IFS=$'\t' read -r f tag; do
  (
    base="$WORK/$(printf '%s' "$f" | tr '/' '_')"
    rc=0
    if [ "$tag" = infer ]; then
      env $RULE_B timeout "$LIMIT" "$FID" check "$f" > "$base.$tag.raw" 2>&1 || rc=$?
    else
      env $RULE_A timeout "$LIMIT" "$FID" check "$f" > "$base.$tag.raw" 2>&1 || rc=$?
    fi
    if [ "$rc" = 127 ]; then
      # the machine could not start the process (fork exhaustion under load
      # from other sessions): try once more before giving up on the test
      sleep 2
      if [ "$tag" = infer ]; then
        env $RULE_B timeout "$LIMIT" "$FID" check "$f" > "$base.$tag.raw" 2>&1 || rc=$?
      else
        env $RULE_A timeout "$LIMIT" "$FID" check "$f" > "$base.$tag.raw" 2>&1 || rc=$?
      fi
    fi
    echo "$rc" > "$base.$tag.rc"
    norm < "$base.$tag.raw" > "$base.$tag.out"
  ) &
  running=$((running + 1))
  if [ "$running" -ge "$JOBS" ]; then
    wait -n
    running=$((running - 1))
  fi
done < "$WORK/list.txt"
wait

ndiff=0
nincomplete=0
: > "$WORK/diffs.txt"
: > "$WORK/incomplete.txt"
for d in "${DIRS[@]}"; do
  [ -d "$d" ] || continue
  for f in "$d"/*.fd; do
    [ -f "$f" ] || continue
    base="$WORK/$(printf '%s' "$f" | tr '/' '_')"
    ra="$(cat "$base.elided.rc" 2> /dev/null || echo X)"
    rb="$(cat "$base.infer.rc" 2> /dev/null || echo X)"
    if [ "$ra" = 127 ] || [ "$rb" = 127 ] || [ "$ra" = X ] || [ "$rb" = X ]; then
      # a run the machine never completed says nothing about the two rules
      nincomplete=$((nincomplete + 1))
      echo "INCOMPLETE $f (rc $ra vs $rb)"
      printf '%s\n' "$f" >> "$WORK/incomplete.txt"
      continue
    fi
    if [ "$ra" != "$rb" ] || ! cmp -s "$base.elided.out" "$base.infer.out"; then
      ndiff=$((ndiff + 1))
      echo "DIFF $f (rc $ra vs $rb)"
      diff "$base.elided.out" "$base.infer.out" 2>/dev/null | head -8 | sed 's/^/    /'
      printf '%s\n' "$f" >> "$WORK/diffs.txt"
    fi
  done
done

mkdir -p build
cp "$WORK/diffs.txt" build/infer-ties-diffs.txt 2> /dev/null || true
cp "$WORK/incomplete.txt" build/infer-ties-incomplete.txt 2> /dev/null || true
echo "infer-ties-diff: $ndiff of $NTOTAL tests differ, $nincomplete incomplete"
[ "$ndiff" -eq 0 ] && [ "$nincomplete" -eq 0 ]
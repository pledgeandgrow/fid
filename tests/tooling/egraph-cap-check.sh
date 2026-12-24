#!/bin/bash
# egraph-cap-check.sh — SP14 / proposal 0011 and OM216: the e-graph's run
# ceilings (FID_EGRAPH_MAX_NODES / FID_EGRAPH_MAX_WORK /
# FID_EGRAPH_MAX_ROUNDS) are read, registered, memo'd and documented, and they only ever stop a graph early: ceilings set above the
# need keep the output of the program they were set on.
#
# Source (no compiler):
#  1. compiler/egraph.fd reads both names through env_or_empty, defines
#     eg_env_ceiling, takes the ceilings from g_eg_max_nodes / g_eg_max_work
#     (eg_budget and the seed loop), and mixes them into the mid-end memo's
#     key (CS1).
#  2. compiler/inc.fd's inc_build_env_names registers both.
#  3. docs/verification/kill-switches.md and docs/reference/optimization.md
#     name both.
#
# Build (with FID=<compiler>; the machine layer: `emit --nat` on Windows,
# `--target x86_64-linux` on an x86-64 Linux host; elsewhere TARGET=<target>
# with BUILD_ONLY behaviour, no run):
#  4. the e-graph budget test builds with ceilings above the need of its
#     graphs and with none: the output is the same and the expected output
#     holds.
#  5. the same test builds with a ceiling that binds (FID_EGRAPH_MAX_NODES=4):
#     the build still succeeds.
#
# Usage: tests/tooling/egraph-cap-check.sh
#   FID=<compiler>, OUT=<dir> (build/egraph-cap)
set -u
cd "$(dirname "$0")/../.." || exit 1
OUT="${OUT:-build/egraph-cap}"
mkdir -p "$OUT"
P=tests/bootstrap/test_egraph_budget.fd
DOC=docs/verification/kill-switches.md
OPT=docs/reference/optimization.md
bad=0
ok() { echo "OK    $1"; }
no() { echo "FAIL  $1"; bad=$((bad + 1)); }
skip() { echo "SKIP  $1"; }

# 1
if grep -q 'env_or_empty("FID_EGRAPH_MAX_NODES")' compiler/egraph.fd \
   && grep -q 'env_or_empty("FID_EGRAPH_MAX_WORK")' compiler/egraph.fd \
   && grep -q 'env_or_empty("FID_EGRAPH_MAX_ROUNDS")' compiler/egraph.fd; then
  ok "egraph.fd reads all three run ceilings"
else
  no "egraph.fd does not read the new ceilings"
fi
# 2
if grep -q 'g_eg_max_nodes' compiler/egraph.fd \
   && grep -q 'g_eg_max_work' compiler/egraph.fd \
   && grep -q 'g_eg_max_nodes = EG_MAX_NODES' compiler/egraph.fd \
   && grep -q 'cfg_h = mec_mix(cfg_h, g_eg_max_nodes)' compiler/egraph.fd \
   && grep -q 'cfg_h = mec_mix(cfg_h, g_eg_max_work)' compiler/egraph.fd \
   && grep -q 'cfg_h = mec_mix(cfg_h, g_eg_max_rounds)' compiler/egraph.fd; then
  ok "the ceilings feed eg_budget, the seed loop and the memo key"
else
  no "the ceilings are not wired through eg_budget, the seed loop and the memo key"
fi
# 3
if grep -q 'v.push("FID_EGRAPH_MAX_NODES")' compiler/inc.fd \
   && grep -q 'v.push("FID_EGRAPH_MAX_WORK")' compiler/inc.fd \
   && grep -q 'v.push("FID_EGRAPH_MAX_ROUNDS")' compiler/inc.fd; then
  ok "inc.fd's registry holds the ceilings"
else
  no "inc.fd's registry lacks the ceilings"
fi
# 4
if grep -qF '`FID_EGRAPH_MAX_NODES=<n>`' "$DOC" \
   && grep -qF '`FID_EGRAPH_MAX_WORK=<n>`' "$DOC" \
   && grep -qF '`FID_EGRAPH_MAX_ROUNDS=<n>`' "$DOC" \
   && grep -qF '`FID_EGRAPH_MAX_NODES=<n>`' "$OPT" \
   && grep -qF '`FID_EGRAPH_MAX_ROUNDS=<n>`' "$OPT"; then
  ok "the ceilings are documented (kill-switches.md, optimization.md)"
else
  no "the ceilings are not documented where the switches are"
fi

if [ "$bad" -gt 0 ]; then
  echo "egraph-cap-check: $bad failed"
  exit "$bad"
fi

if [ -z "${FID:-}" ]; then
  skip "FID not set: checks 5-6 (the compiler) not run"
  echo "egraph-cap-check: $bad failed"
  exit "$bad"
fi

# How to build for the machine layer here, and whether the result runs
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) HOST=windows ;; Darwin) HOST=macos ;; *) HOST=linux ;; esac
RUN=1
if [ -n "${TARGET:-}" ]; then
  EMIT=(--target "$TARGET"); RUN=0
elif [ "$HOST" = windows ]; then
  EMIT=(--nat)
elif [ "$HOST" = linux ] && [ "$(uname -m)" = x86_64 ]; then
  EMIT=(--target x86_64-linux)
elif [ "$HOST" = linux ] && [ "$(uname -m)" = aarch64 ]; then
  EMIT=(--target aarch64-linux)
else
  EMIT=(--target x86_64-linux); RUN=0
fi
X=bin; [ "$HOST" = windows ] && [ -z "${TARGET:-}" ] && X=exe

want() {  # the "// Expected output:" lines of a test's header
  awk '/^\/\/ Expected output:/ {on=1; next} on && /^\/\/ / {sub(/^\/\/ /, ""); print; next} on {exit}' "$1"
}
want "$P" > "$OUT/want.txt"

build() { # build <tag> <env...>: 0 when an image was written
  local tag="$1"; shift
  rm -f "$OUT/$tag.$X"
  env "$@" "$FID" emit "$P" "${EMIT[@]}" -o "$OUT/$tag.$X" > "$OUT/$tag.log" 2>&1 && [ -f "$OUT/$tag.$X" ]
}
run() { # run <tag>: the image's stdout, \r off, into $OUT/<tag>.out
  "$OUT/$1.$X" < /dev/null > "$OUT/$1.run" 2> "$OUT/$1.err"
  tr -d '\r' < "$OUT/$1.run" > "$OUT/$1.out"
}

# 5: ceilings above the need keep the default output
if build def && build cap FID_EGRAPH_MAX_NODES=40000 FID_EGRAPH_MAX_WORK=8000000; then
  if [ "$RUN" = 1 ]; then
    run def
    run cap
    if cmp -s "$OUT/def.out" "$OUT/cap.out"; then ok "ceilings above the need: same output"; else no "ceilings above the need: the output changed ($OUT/def.out, $OUT/cap.out)"; fi
    if cmp -s "$OUT/want.txt" "$OUT/def.out"; then ok "the expected output"; else no "not the expected output ($OUT/want.txt, $OUT/def.out)"; fi
  fi
  # 6: a ceiling that binds still builds
  if build bind FID_EGRAPH_MAX_NODES=4; then
    ok "FID_EGRAPH_MAX_NODES=4: did build"
  else
    no "FID_EGRAPH_MAX_NODES=4: did not build ($OUT/bind.log)"
  fi
else
  no "a build of $P failed ($OUT/def.log, $OUT/cap.log)"
fi

# 7: zero and one round both produce valid, identical program output.
if build rounds0 FID_EGRAPH_MAX_ROUNDS=0 && build rounds1 FID_EGRAPH_MAX_ROUNDS=1; then
  if [ "$RUN" = 1 ]; then
    run rounds0
    run rounds1
    if cmp -s "$OUT/want.txt" "$OUT/rounds0.out" \
       && cmp -s "$OUT/rounds0.out" "$OUT/rounds1.out"; then
      ok "zero/one round fuel: valid deterministic output"
    else
      no "zero/one round fuel changed output ($OUT/rounds0.out, $OUT/rounds1.out)"
    fi
  fi
else
  no "zero/one round build failed ($OUT/rounds0.log, $OUT/rounds1.log)"
fi

# 8: extraction progress and cap accounting is visible in the statistics.
if build extract_stats FID_EGRAPH_STATS=1 FID_EGRAPH_MAX_ROUNDS=0; then
  if grep -q 'extraction iterations [0-9]' "$OUT/extract_stats.log" \
     && grep -q 'stopped by extraction [0-9]' "$OUT/extract_stats.log"; then
    ok "statistics expose extraction iterations and cap hits"
  else
    no "statistics omit extraction accounting ($OUT/extract_stats.log)"
  fi
else
  no "statistics build failed ($OUT/extract_stats.log)"
fi

echo "egraph-cap-check: $bad failed"
exit "$bad"

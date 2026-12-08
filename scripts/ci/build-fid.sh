#!/usr/bin/env bash
# build-fid.sh — how CI builds a fid: the frozen Rust compiler, then one
# stage of the self-hosted build. One place for the sequence instead of a
# copy in every workflow (ci-consolidation, Dec 2026).
#
#   bash scripts/ci/build-fid.sh
#
# The environment passes through to scripts/build-selfhost.sh as before
# (CC, SPLIT, JOBS, SPLIT_OPT, STAGE0, FID_BUILD_MEM_MB, ...); CC defaults
# to `zig cc` here because every CI runner installs zig.
# SKIP_CARGO=1 skips the Rust build (a fidesc artifact of an earlier job
# already on the runner); the script fails when the fid it was to build is
# not there at the end — build-selfhost.sh can exit 0 on its -O0 fallback
# with no binary (2g.86), and a silent miss fails the job twenty steps
# later with a worse error.
set -u
cd "$(dirname "$0")/../.." || exit 1
export CC="${CC:-zig cc}"
# XT41: for a host target (no -target), zig cc compiles for the *native* CPU,
# where clang takes the target's baseline. A runner with AVX-512 (znver4)
# then puts `zmm` in every hot function of fid: the Dec 7 artifact carries
# 46,659 of them and 21,506 `ymm`, runs on a machine with AVX-512 and dies of
# SIGILL (exit 132) on a lane runner without it, before the suite. Ask for the
# portable baseline; this compiler is a test tool, not a benchmark. A caller
# that picked a CPU (-mcpu=, -march=) or a cross target keeps its choice.
case "$CC" in
  *zig*)
    case "$CC" in
      *-mcpu=*|*-march=*|*-target*) ;;
      *) CC="$CC -mcpu=baseline" ;;
    esac ;;
esac

case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=".exe" ;; *) X="" ;; esac

if [ "${SKIP_CARGO:-0}" != 1 ]; then
  echo "[1/2] cargo build --release (frozen bootstrap)"
  cargo build --release || exit 1
else
  echo "[1/2] cargo build skipped (SKIP_CARGO=1)"
fi

echo "[2/2] scripts/build-selfhost.sh (CC=$CC SPLIT=${SPLIT:-default} JOBS=${JOBS:-default})"
./scripts/build-selfhost.sh || exit 1

if [ ! -x "release/fid-dev$X" ]; then
  echo "FAILED: release/fid-dev$X is not there after the build"
  echo "(build-selfhost.sh exits 0 on its -O0 fallback even when nothing"
  echo "was built, 2g.86 — read its output above for the real error)"
  exit 1
fi
echo "build-fid: release/fid-dev$X ok"

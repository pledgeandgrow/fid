#!/usr/bin/env bash
# build-selfhost-split-fail-check.sh — scripts/build-selfhost.sh does not
# hide a failed split unit (known-bugs 2g.86), and CN41's required-O2 mode
# cannot silently produce an -O1/-O0 compiler.
#
# A scratch tree has a fake stage 0 (dump-c prints a one-line C program and
# split-c writes the units) and a fake C compiler. No real compiler is used
# and nothing is written outside the scratch tree.
#
# Cases:
#   1. a transient unit failure is retried alone at -O2; the last output line
#      says "8 units at -O2";
#   2. by default a persistent -O2-only failure can recover at -O1;
#   3. FID_BUILD_REQUIRE_O2=1 rejects that recovery before any -O1 compile;
#   4. a unit failing at every level stops the build, with no whole-C fallback;
#   5. required-O2 mode also rejects the whole-C fallback when split-c fails;
#   6. without required-O2 mode that traditional whole-C fallback still works.
#   7. required-O2 mode rejects an explicitly lower SPLIT_OPT up front.
#
# Usage: tests/tooling/build-selfhost-split-fail-check.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/scripts" "$T/compiler" "$T/stdlib"
cp "$ROOT/scripts/build-selfhost.sh" "$ROOT/scripts/build-units.sh" \
   "$ROOT/scripts/build-info.sh" "$ROOT/scripts/stage0-check.sh" "$T/scripts/"
cp "$ROOT/compiler/build_info.fd" "$T/compiler/"
: > "$T/compiler/main.fd"

cat > "$T/stage0" <<'EOF'
#!/usr/bin/env bash
case "$1" in
  check) exit 0 ;;
  dump-c) echo 'int main(int argc, char** argv) { return 0; }' ;;
  split-c)
    [ "${SPLIT_MODE:-ok}" = missing ] && exit 1
    base="$3"; n="$4"
    for k in $(seq 0 $((n - 1))); do echo "int u$k(void) { return $k; }" > "${base}_$k.c"; done
    : > "$base.h" ;;
  *) exit 2 ;;
esac
EOF
cat > "$T/cc" <<'EOF'
#!/usr/bin/env bash
# Fake C compiler: write its -o file; unit 1 follows FAIL_MODE.
out=""; unit1=0; whole=0; opt=""; prev=""
for a in "$@"; do
  [ "$prev" = "-o" ] && out="$a"
  case "$a" in
    *_u_1.c) unit1=1 ;;
    *fid-dev_wrapped.c) whole=1 ;;
    -O0|-O1|-O2) opt="$a" ;;
  esac
  prev="$a"
done
[ "$opt" = -O1 ] && echo "O1 unit build" >> "$FAKE_DIR/o1.log"
if [ "$opt" = -O0 ] && [ "$whole" = 1 ]; then
  echo "O0 whole-C build" >> "$FAKE_DIR/o0-whole.log"
fi
if [ "$unit1" = 1 ]; then
  case "$FAIL_MODE" in
    always) exit 5 ;;
    recover) [ "$opt" = -O2 ] && exit 5 ;;
    once)
      if [ ! -f "$FAKE_DIR/failed_once" ]; then : > "$FAKE_DIR/failed_once"; exit 5; fi ;;
  esac
fi
[ -n "$out" ] && : > "$out"
exit 0
EOF
chmod +x "$T/stage0" "$T/cc"

fail=0
run_case() {
  local mode="$1" require="${2:-0}" split="${3:-ok}" opt="${4:--O2}"
  local tag="${mode}_${require}_${split}"
  [ "$opt" != -O2 ] && tag="${tag}_${opt}"
  rm -f "$T/failed_once" "$T/o1.log" "$T/o0-whole.log"
  rm -rf "$T/release" "$T/build"
  (cd "$T" && FAKE_DIR="$T" FAIL_MODE="$mode" SPLIT_MODE="$split" \
     FID_BUILD_REQUIRE_O2="$require" STAGE0_CHECK=0 STAGE0="$T/stage0" \
     CC="$T/cc" SPLIT=8 JOBS=4 SPLIT_OPT="$opt" bash scripts/build-selfhost.sh) \
     > "$T/out_${tag}.txt" 2>&1
  echo $?
}
out_for() { cat "$T/out_$1.txt"; }

rc=$(run_case once 1)
out=$(out_for once_1_ok)
if [ "$rc" != 0 ] || [ "$(tail -1 "$T/out_once_1_ok.txt")" != "      (8 units at -O2)" ] || \
   ! grep -q "_u_1.c failed at -O2 (exit 5)" <<< "$out" || [ -f "$T/o1.log" ] || [ -f "$T/o0-whole.log" ]; then
  echo "FAIL transient required-O2: exit $rc"; echo "$out"; fail=1
else
  echo "ok   a transient failure is rebuilt alone; the last line says 8 units at -O2"
fi

rc=$(run_case recover)
out=$(out_for recover_0_ok)
if [ "$rc" != 0 ] || ! grep -q "8 units: 7 at -O2, 1 below it: unit 1-O1" <<< "$out" || [ ! -f "$T/o1.log" ]; then
  echo "FAIL default ladder: exit $rc"; echo "$out"; fail=1
else
  echo "ok   the default ladder can recover one unit at -O1"
fi

rc=$(run_case recover 1)
out=$(out_for recover_1_ok)
if [ "$rc" != 1 ] || ! grep -q "failed the required -O2 build" <<< "$out" || [ -f "$T/o1.log" ] || [ -f "$T/o0-whole.log" ]; then
  echo "FAIL required-O2 ladder rejection: exit $rc"; echo "$out"; fail=1
else
  echo "ok   required-O2 mode rejects the ladder before any -O1 compile"
fi

rc=$(run_case always)
out=$(out_for always_0_ok)
if [ "$rc" != 1 ] || ! grep -q "error: unit .*_u_1.c unbuildable at -O2 and below" <<< "$out" || [ -f "$T/o0-whole.log" ]; then
  echo "FAIL persistent unit failure: exit $rc"; echo "$out"; fail=1
else
  echo "ok   a unit failing at every level stops without a whole-C fallback"
fi

rc=$(run_case once 1 missing)
out=$(out_for once_1_missing)
if [ "$rc" != 1 ] || ! grep -q "required split build with every unit at -O2 was not available" <<< "$out" || [ -f "$T/o0-whole.log" ]; then
  echo "FAIL required-O2 fallback rejection: exit $rc"; echo "$out"; fail=1
else
  echo "ok   required-O2 mode rejects the monolithic -O0 fallback"
fi

rc=$(run_case once 0 missing)
out=$(out_for once_0_missing)
if [ "$rc" != 0 ] || [ ! -f "$T/o0-whole.log" ]; then
  echo "FAIL default fallback: exit $rc"; echo "$out"; fail=1
else
  echo "ok   the opt-in policy leaves the default monolithic fallback intact"
fi

rc=$(run_case once 1 ok -O1)
out=$(out_for once_1_ok_-O1)
if [ "$rc" != 1 ] || ! grep -q "FID_BUILD_REQUIRE_O2=1 needs SPLIT_OPT=-O2 (got -O1)" <<< "$out" || [ -f "$T/o1.log" ] || [ -f "$T/o0-whole.log" ]; then
  echo "FAIL explicit SPLIT_OPT rejection: exit $rc"; echo "$out"; fail=1
else
  echo "ok   required-O2 mode rejects an explicitly lower SPLIT_OPT"
fi

[ "$fail" = 0 ] && echo "PASS build-selfhost-split-fail-check" || { echo "FAILED build-selfhost-split-fail-check"; exit 1; }

#!/usr/bin/env bash
# FC100 (docs/roadmap/compiler-roadmap.md): branch relaxation in pe_ir
# (compiler/pe_ir_enc.fd PeirEnc_relax, pe_ir.fd PeirGen_relax_fn). Each
# program is built with plain `fid emit` (pe_ir) twice, with relaxation
# and with FID_PE_OFF=relax, and both run: stdout, stderr (a panic's
# message and trace, with their line numbers) and the exit code must be
# the same, and the relaxed .text must not be larger. Prints each
# program's .text size both ways and the total.
#
#   FID=build/<dir>/fid.exe bash tests/nattools/fc100_relax_check.sh
#   FILES="a.fd b.fd"   only these programs
#   OUT=<dir>           default build/fc95/fc100
#   SELF=1              also emit compiler/main.fd both ways and compare
#                       .text (minutes and ~5.5 GB of commit each: the
#                       parent's call; nothing is run)
#
# Programs (default): hello, tests/nattools/fc100_relax_prog.fd (loops of
# both reaches, a match of many arms, a closure, a panic at a known line)
# and six suite programs: loops, a match, closures, tasks, an overflow
# panic. Passing: every program SAME, at least one image smaller with
# relaxation (else the switch did nothing), last line
#   "fc100_relax_check: N same, 0 differ, 0 build failures; .text A -> B bytes"
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/fc95/fc100}"
mkdir -p "$OUT"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) ;; *) echo "fc100_relax_check: needs a Windows host (pe_ir builds Windows executables)"; exit 2 ;; esac
PY="$(command -v python3 || command -v python)"

if [ -n "${FILES:-}" ]; then
  TESTS=($FILES)
else
  TESTS=(tests/bootstrap/test_hello_simple.fd
         tests/nattools/fc100_relax_prog.fd
         tests/bootstrap/test_counted_loop_shapes.fd
         tests/bootstrap/test_vec_loop.fd
         tests/bootstrap/test_match_nested.fd
         tests/bootstrap/test_closure_capture.fd
         tests/bootstrap/test_tasks.fd
         tests/bootstrap/test_panic_overflow_fail.fd)
fi

# the SizeOfRawData of a PE image's .text (512-byte steps; VirtualSize is
# rounded to a page)
text_size() {
  "$PY" - "$1" <<'EOF'
import struct, sys
b = open(sys.argv[1], 'rb').read()
pe = struct.unpack_from('<I', b, 0x3C)[0]
n = struct.unpack_from('<H', b, pe + 6)[0]
opt = struct.unpack_from('<H', b, pe + 20)[0]
sec = pe + 24 + opt
for i in range(n):
    s = sec + 40 * i
    if b[s:s + 8].rstrip(b'\0') == b'.text':
        print(struct.unpack_from('<I', b, s + 16)[0])
        break
else:
    print(0)
EOF
}

same=0; diff=0; nobuild=0; smaller=0; tot_on=0; tot_off=0; tot_saved=0
for f in "${TESTS[@]}"; do
  b=$(basename "$f" .fd)
  on="$OUT/$b.on.exe"; off="$OUT/$b.off.exe"
  if ! FID_PE_RELAX_STATS=1 "$FID" emit "$f" -o "$on" > "$OUT/$b.on.build" 2>&1; then
    echo "NOBUILD  $b (relaxed; $OUT/$b.on.build)"; nobuild=$((nobuild+1)); continue
  fi
  if ! FID_PE_OFF=relax "$FID" emit "$f" -o "$off" > "$OUT/$b.off.build" 2>&1; then
    echo "NOBUILD  $b (FID_PE_OFF=relax; $OUT/$b.off.build)"; nobuild=$((nobuild+1)); continue
  fi
  timeout 300 "$on" > "$OUT/$b.on.out" 2> "$OUT/$b.on.err"; ec_on=$?
  timeout 300 "$off" > "$OUT/$b.off.out" 2> "$OUT/$b.off.err"; ec_off=$?
  expect=0
  case "$b" in fc100_relax_prog|test_panic_overflow_fail) expect=1 ;; esac
  ts_on=$(text_size "$on"); ts_off=$(text_size "$off")
  tot_on=$((tot_on + ts_on)); tot_off=$((tot_off + ts_off))
  # the bytes relaxation took out (its [relax] lines: "name: before -> after bytes")
  saved=$(grep '^\[relax\]' "$OUT/$b.on.build" | awk '{s += $3 - $5} END {print s + 0}')
  tot_saved=$((tot_saved + saved))
  [ "$saved" -gt 0 ] && smaller=$((smaller+1))
  if [ "$ec_on" = "$expect" ] && [ "$ec_on" = "$ec_off" ] && cmp -s "$OUT/$b.on.out" "$OUT/$b.off.out" && cmp -s "$OUT/$b.on.err" "$OUT/$b.off.err" && [ "$ts_on" -le "$ts_off" ]; then
    echo "SAME     $b  exit $ec_on  .text $ts_off -> $ts_on bytes (raw), $saved bytes of jumps taken out"
    same=$((same+1))
  else
    echo "DIFF     $b  exit $ec_on vs $ec_off  .text $ts_off -> $ts_on bytes (outputs in $OUT/$b.{on,off}.{out,err})"
    diff=$((diff+1))
  fi
  # a panic's place: the "file:line" pairs of stderr, both ways
  if grep -q ':[0-9]' "$OUT/$b.off.err"; then
    lon=$(grep -o '\.fd:[0-9]*' "$OUT/$b.on.err" | tr '\n' ' ')
    loff=$(grep -o '\.fd:[0-9]*' "$OUT/$b.off.err" | tr '\n' ' ')
    echo "         panic lines: relaxed [$lon] rel32 [$loff]"
  fi
done

if [ "${SELF:-}" = 1 ]; then
  echo "fc100: compiler/main.fd both ways (no run)"
  if "$FID" emit compiler/main.fd -o "$OUT/self.on.exe" > "$OUT/self.on.build" 2>&1 && \
     FID_PE_OFF=relax "$FID" emit compiler/main.fd -o "$OUT/self.off.exe" > "$OUT/self.off.build" 2>&1; then
    echo "         compiler .text $(text_size "$OUT/self.off.exe") -> $(text_size "$OUT/self.on.exe") bytes"
  else
    echo "NOBUILD  compiler/main.fd ($OUT/self.*.build)"; nobuild=$((nobuild+1))
  fi
fi

echo "fc100: relaxation made $smaller of $((same+diff)) images smaller"
echo "fc100_relax_check: $same same, $diff differ, $nobuild build failures; .text $tot_off -> $tot_on bytes (raw), $tot_saved bytes of jumps taken out"
[ "$diff" = 0 ] && [ "$nobuild" = 0 ] && [ "$smaller" -gt 0 ]

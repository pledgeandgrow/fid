#!/usr/bin/env bash
# FC95 (docs/roadmap/compiler-roadmap.md): ASLR and NX for the Windows
# executables of both PE writers: pe_ir (`fid emit`, compiler/pe_ir.fd
# step 11b, pe_ir_enc.fd pe_dll_chars) and the machine layer (`fid emit
# --nat`, nat_obj.fd nat_pe_aslr). Three parts:
#
#  1. headers: hello built both ways; llvm-readobj --file-headers
#     --coff-basereloc must show DYNAMIC_BASE, HIGH_ENTROPY_VA and
#     NX_COMPAT and a base relocation table; with the switch off
#     (FID_PE_OFF=aslr, FID_NAT_OFF=aslr) DYNAMIC_BASE must be gone.
#  2. runs: each program built with the switch on and off, both backends;
#     the "on" image is copied to RUNS files (Windows picks an EXE's base
#     per mapped file, so one file run twice usually keeps its base) and
#     each copy run: stdout (less `addr` lines), stderr and exit code must
#     equal the "off" build's.
#  3. bases: tests/nattools/fc95_aslr_prog.fd prints `addr <n>`, a string
#     literal's run-time address: the "on" copies must show at least two
#     different values, the "off" build the fixed base's (pe_ir: image at
#     0x140000000; --nat: 0x400000) every time.
#
#   FID=build/<dir>/fid.exe bash tests/nattools/fc95_aslr_check.sh
#   FILES="a.fd b.fd"   programs for part 2 (default below)
#   RUNS=4              copies run per "on" image
#   BACKENDS="pe nat"   which writers
#   OUT=<dir>           default build/fc95/fc95
#   READOBJ=<exe>       default %LOCALAPPDATA%\Programs\llvm-21.1.0\bin\llvm-readobj.exe
#
# Last line: "fc95_aslr_check: H header checks failed, S same, D differ,
# N build failures, B backends with moving bases"; exit 0 when H, D and N
# are 0 and every backend's base moved.
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${FID:-release/fid.exe}"
OUT="${OUT:-build/fc95/fc95}"
RUNS="${RUNS:-4}"
BACKENDS="${BACKENDS:-pe nat}"
mkdir -p "$OUT"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) ;; *) echo "fc95_aslr_check: needs a Windows host"; exit 2 ;; esac
LAD="${LOCALAPPDATA:-}"
if [ -n "$LAD" ] && command -v cygpath > /dev/null; then LAD="$(cygpath -u "$LAD")"; fi
READOBJ="${READOBJ:-$LAD/Programs/llvm-21.1.0/bin/llvm-readobj.exe}"

if [ -n "${FILES:-}" ]; then
  TESTS=($FILES)
else
  TESTS=(tests/nattools/fc95_aslr_prog.fd
         tests/bootstrap/test_hello_simple.fd
         tests/bootstrap/test_tasks.fd
         tests/bootstrap/test_closure_capture.fd
         tests/bootstrap/test_fn_value_static_env.fd
         tests/bootstrap/test_bg184_dyn_cast_inline.fd
         tests/bootstrap/test_globals.fd
         tests/bootstrap/test_global_init.fd
         tests/bootstrap/test_panic_overflow_fail.fd)
fi

# build $1 (pe|nat) of $2 into $3, the switch $4 (on|off)
build() {
  local be="$1" src="$2" exe="$3" sw="$4"
  local extra=()
  [ "$be" = nat ] && extra=(--nat)
  if [ "$sw" = off ]; then
    if [ "$be" = nat ]; then
      FID_NAT_OFF=aslr "$FID" emit "$src" "${extra[@]}" -o "$exe" > "$exe.build" 2>&1
    else
      FID_PE_OFF=aslr "$FID" emit "$src" "${extra[@]}" -o "$exe" > "$exe.build" 2>&1
    fi
  else
    FID_PE_ASLR_STATS=1 "$FID" emit "$src" "${extra[@]}" -o "$exe" > "$exe.build" 2>&1
  fi
}

hfail=0
# --- 1. headers -------------------------------------------------------------
for be in $BACKENDS; do
  for sw in on off; do
    exe="$OUT/hello.$be.$sw.exe"
    if ! build "$be" tests/bootstrap/test_hello_simple.fd "$exe" "$sw"; then
      echo "NOBUILD  hello $be $sw ($exe.build)"; hfail=$((hfail+1)); continue
    fi
    if [ ! -x "$READOBJ" ] && [ ! -f "$READOBJ" ]; then
      echo "fc95: no llvm-readobj at $READOBJ (READOBJ=...): header checks skipped"
      continue
    fi
    "$READOBJ" --file-headers --coff-basereloc "$exe" > "$exe.readobj" 2>&1
    has() { grep -q "$1" "$exe.readobj"; }
    ok=1
    if [ "$sw" = on ]; then
      for flag in IMAGE_DLL_CHARACTERISTICS_DYNAMIC_BASE IMAGE_DLL_CHARACTERISTICS_HIGH_ENTROPY_VA IMAGE_DLL_CHARACTERISTICS_NX_COMPAT; do
        has "$flag" || { echo "HEADER   hello $be: $flag missing ($exe.readobj)"; ok=0; }
      done
      has "IMAGE_FILE_RELOCS_STRIPPED" && { echo "HEADER   hello $be: RELOCS_STRIPPED set"; ok=0; }
      # the table: directory 5 not empty ("BaseRelocationTableSize: 0x0"
      # without one), then "BaseReloc [" lists one entry per relocation
      if has "BaseRelocationTableSize: 0x0[[:space:]]*$" ||! has "BaseRelocationTableSize"; then
        echo "HEADER   hello $be: no base relocation table"; ok=0
      fi
      nrel=$(grep -c "Type: DIR64" "$exe.readobj")
      echo "         hello $be: $nrel DIR64 relocations"
    else
      has IMAGE_DLL_CHARACTERISTICS_DYNAMIC_BASE && { echo "HEADER   hello $be off: DYNAMIC_BASE still set"; ok=0; }
      has IMAGE_DLL_CHARACTERISTICS_NX_COMPAT || { echo "HEADER   hello $be off: NX_COMPAT missing"; ok=0; }
    fi
    if [ "$ok" = 1 ]; then echo "HDR-OK   hello $be $sw"; else hfail=$((hfail+1)); fi
  done
done

# --- 2. and 3. runs and bases ------------------------------------------------
same=0; diff=0; nobuild=0; moved=0; nbe=0
for be in $BACKENDS; do
  nbe=$((nbe+1))
  on_addrs=""; off_addrs=""
  for f in "${TESTS[@]}"; do
    b=$(basename "$f" .fd)
    on="$OUT/$b.$be.on.exe"; off="$OUT/$b.$be.off.exe"
    if ! build "$be" "$f" "$on" on; then echo "NOBUILD  $b $be on ($on.build)"; nobuild=$((nobuild+1)); continue; fi
    if ! build "$be" "$f" "$off" off; then echo "NOBUILD  $b $be off ($off.build)"; nobuild=$((nobuild+1)); continue; fi
    grep '^\[aslr\]' "$on.build" | sed "s/^/         $b $be: /"
    timeout 300 "$off" > "$off.out" 2> "$off.err"; ec_off=$?
    expect=0
    [ "$b" = test_panic_overflow_fail ] && expect=1
    grep -v '^addr ' "$off.out" > "$off.cmp"
    off_addrs="$off_addrs $(grep '^addr ' "$off.out" | awk '{print $2}')"
    timeout 300 "$off" > "$off.out2" 2> /dev/null
    off_addrs="$off_addrs $(grep '^addr ' "$off.out2" | awk '{print $2}')"
    bad=0
    if [ "$ec_off" != "$expect" ]; then
      bad=1
      echo "DIFF     $b $be reference: exit $ec_off, expected $expect (see $off.out / $off.err)"
    fi
    r=1
    while [ "$r" -le "$RUNS" ]; do
      cp "$on" "$OUT/$b.$be.copy$r.exe"
      timeout 300 "$OUT/$b.$be.copy$r.exe" > "$on.out$r" 2> "$on.err$r"; ec=$?
      grep -v '^addr ' "$on.out$r" > "$on.cmp$r"
      on_addrs="$on_addrs $(grep '^addr ' "$on.out$r" | awk '{print $2}')"
      if [ "$ec" != "$ec_off" ] || ! cmp -s "$on.cmp$r" "$off.cmp" || ! cmp -s "$on.err$r" "$off.err"; then
        bad=1
        echo "DIFF     $b $be copy $r: exit $ec vs $ec_off (see $on.out$r / $on.err$r against $off.out / $off.err)"
      fi
      r=$((r+1))
    done
    if [ "$bad" = 0 ]; then echo "SAME     $b $be (exit $ec_off, $RUNS copies)"; same=$((same+1)); else diff=$((diff+1)); fi
  done
  # bases: distinct addresses of the "on" copies, the "off" ones fixed
  n_on=$(echo $on_addrs | tr ' ' '\n' | grep -c . )
  d_on=$(echo $on_addrs | tr ' ' '\n' | grep . | sort -u | wc -l)
  d_off=$(echo $off_addrs | tr ' ' '\n' | grep . | sort -u | wc -l)
  first_off=$(echo $off_addrs | tr ' ' '\n' | grep . | head -1)
  lo=5368709120; hi=5637144576     # pe_ir: 0x140000000 .. +256 MB
  if [ "$be" = nat ]; then lo=4194304; hi=272629760; fi   # 0x400000 .. +256 MB
  in_fixed=0
  if [ -n "$first_off" ] && [ "$first_off" -ge "$lo" ] && [ "$first_off" -lt "$hi" ]; then in_fixed=1; fi
  echo "fc95 $be: string literal at $d_on different addresses over $n_on runs with ASLR; without: $d_off ($first_off, in the fixed image: $in_fixed)"
  if [ "$d_on" -ge 2 ] && [ "$d_off" = 1 ] && [ "$in_fixed" = 1 ]; then moved=$((moved+1)); fi
done

echo "fc95_aslr_check: $hfail header checks failed, $same same, $diff differ, $nobuild build failures, $moved of $nbe backends with moving bases"
[ "$hfail" = 0 ] && [ "$diff" = 0 ] && [ "$nobuild" = 0 ] && [ "$moved" = "$nbe" ]

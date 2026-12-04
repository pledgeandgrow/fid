#!/usr/bin/env bash
# FC126: `fid gpu` inlines the helpers a kernel calls before it writes PTX
# or SPIR-V (a call had no translation: the kernel computed 0), and an
# instruction still without a translation is an error exit, not a warning
# (--allow-untranslated writes it as 0, the old behaviour).
# Usage: bash tests/tooling/fc126-gpu-inline-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
W="${TMPDIR:-/tmp}/fc126.$$"
mkdir -p "$W"
fail=0
K=tests/tooling/fc126_helper_kernel.fd
if "$FID" gpu "$K" --target ptx > "$W/k.ptx" 2> "$W/k.err"; then
  if grep -q "not translated" "$W/k.ptx"; then
    echo "FAIL ptx: something is left untranslated: $(grep -m1 'not translated' "$W/k.ptx")"; fail=1
  elif grep -q "mul.lo.s64" "$W/k.ptx" && grep -q ".visible .entry k_twice(" "$W/k.ptx"; then
    echo "ok   ptx: the helper is inlined (its multiply is in the kernel)"
  else
    echo "FAIL ptx: no multiply in the kernel"; fail=1
  fi
else
  echo "FAIL ptx: fid gpu failed: $(tail -2 "$W/k.err")"; fail=1
fi
if "$FID" gpu "$K" --target spirv -o "$W/k.spv" > /dev/null 2> "$W/s.err"; then
  if command -v python3 > /dev/null 2>&1 && ! python3 scripts/spirv-check.py "$W/k.spv" > "$W/s.chk" 2>&1; then
    echo "FAIL spirv: scripts/spirv-check.py: $(head -2 "$W/s.chk")"; fail=1
  else
    echo "ok   spirv: written with no untranslated instruction"
  fi
  if command -v spirv-val > /dev/null 2>&1; then
    if spirv-val --target-env vulkan1.0 "$W/k.spv" > "$W/s.val" 2>&1; then echo "ok   spirv-val"; else echo "FAIL spirv-val: $(head -2 "$W/s.val")"; fail=1; fi
  fi
else
  echo "FAIL spirv: fid gpu failed: $(tail -2 "$W/s.err")"; fail=1
fi
F=tests/tooling/fc126_float_kernel.fd
for t in ptx spirv; do
  if "$FID" gpu "$F" --target "$t" -o "$W/f.$t" > /dev/null 2> "$W/f.err"; then
    echo "FAIL $t: a kernel with an untranslated println was accepted"; fail=1
  elif grep -q "error: fid gpu: .* no .* translation" "$W/f.err"; then
    echo "ok   $t: untranslated instructions stop the command"
  else
    echo "FAIL $t: refused without the message: $(tail -1 "$W/f.err")"; fail=1
  fi
  if "$FID" gpu "$F" --target "$t" -o "$W/f2.$t" --allow-untranslated > /dev/null 2> "$W/f2.err" && grep -q "warning: fid gpu" "$W/f2.err"; then
    echo "ok   $t: --allow-untranslated writes them as 0 with a warning"
  else
    echo "FAIL $t: --allow-untranslated: $(tail -1 "$W/f2.err")"; fail=1
  fi
done
rm -rf "$W"
exit $fail

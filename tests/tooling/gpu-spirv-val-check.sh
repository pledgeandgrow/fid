#!/usr/bin/env bash
# FC127 + AI87: `fid gpu` on a kernel with if/else, loops and a break
# (tests/bootstrap/test_fc127_gpu_structured.fd) and on f32 kernels over
# buffers, saxpy and a reduction (tests/bootstrap/test_ai87_gpu_float.fd):
#   - PTX: written, no line "not translated";
#   - SPIR-V: written with no untranslated instruction and no "not
#     structured" warning; its text has OpLoopMerge/OpSelectionMerge
#     (FC127) and OpFMul/OpFAdd/OpAccessChain (AI87);
#   - spirv-val --target-env vulkan1.0 accepts it (skipped, with a
#     message, when spirv-val is not on PATH).
# Usage: bash tests/tooling/gpu-spirv-val-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
W="${TMPDIR:-/tmp}/gpuval.$$"
mkdir -p "$W"
fail=0
have_val=0
if command -v spirv-val > /dev/null 2>&1; then
  have_val=1
else
  echo "skip spirv-val: not on PATH (install the Vulkan SDK or SPIRV-Tools)"
fi
check_one() {
  local name="$1" file="$2"; shift 2
  # PTX
  if "$FID" gpu "$file" --target ptx > "$W/$name.ptx" 2> "$W/$name.perr"; then
    if grep -q "not translated" "$W/$name.ptx"; then
      echo "FAIL $name ptx: $(grep -m1 'not translated' "$W/$name.ptx")"; fail=1
    else
      echo "ok   $name ptx: nothing left untranslated"
    fi
  else
    echo "FAIL $name ptx: fid gpu failed: $(tail -2 "$W/$name.perr")"; fail=1
  fi
  # SPIR-V binary
  if "$FID" gpu "$file" --target spirv -o "$W/$name.spv" > /dev/null 2> "$W/$name.serr"; then
    if grep -q "not structured" "$W/$name.serr"; then
      echo "FAIL $name spirv: $(grep -m1 'not structured' "$W/$name.serr")"; fail=1
    else
      echo "ok   $name spirv: written, structured"
    fi
    if command -v python3 > /dev/null 2>&1 && ! python3 scripts/spirv-check.py "$W/$name.spv" > "$W/$name.chk" 2>&1; then
      echo "FAIL $name spirv: scripts/spirv-check.py: $(head -2 "$W/$name.chk")"; fail=1
    fi
    if [ "$have_val" = 1 ]; then
      if spirv-val --target-env vulkan1.0 "$W/$name.spv" > "$W/$name.val" 2>&1; then
        echo "ok   $name spirv-val --target-env vulkan1.0"
      else
        echo "FAIL $name spirv-val: $(head -3 "$W/$name.val")"; fail=1
      fi
    fi
  else
    echo "FAIL $name spirv: fid gpu failed: $(tail -2 "$W/$name.serr")"; fail=1
  fi
  # SPIR-V text: the instructions the goal is about
  if "$FID" gpu "$file" --target spirv --text > "$W/$name.txt" 2> /dev/null; then
    local op
    for op in "$@"; do
      if grep -q "  $op (" "$W/$name.txt"; then
        echo "ok   $name spirv text: has $op"
      else
        echo "FAIL $name spirv text: no $op"; fail=1
      fi
    done
  else
    echo "FAIL $name spirv --text: fid gpu failed"; fail=1
  fi
}
check_one fc127 tests/bootstrap/test_fc127_gpu_structured.fd OpLoopMerge OpSelectionMerge
check_one ai87 tests/bootstrap/test_ai87_gpu_float.fd OpLoopMerge OpFMul OpFAdd OpAccessChain OpTypeRuntimeArray
if grep -q "ld.global.f32" "$W/ai87.ptx" 2> /dev/null && grep -q "st.global.f32" "$W/ai87.ptx"; then
  echo "ok   ai87 ptx: ld.global.f32 / st.global.f32"
else
  echo "FAIL ai87 ptx: no ld.global.f32 / st.global.f32"; fail=1
fi
if grep -q "mul.rn.f32\|add.rn.f32" "$W/ai87.ptx" 2> /dev/null; then
  echo "ok   ai87 ptx: f32 arithmetic"
else
  echo "FAIL ai87 ptx: no mul.rn.f32 / add.rn.f32"; fail=1
fi
if command -v ptxas > /dev/null 2>&1; then
  for n in fc127 ai87; do
    if ptxas -arch=sm_80 "$W/$n.ptx" -o "$W/$n.cubin" > "$W/$n.ptxas" 2>&1; then echo "ok   $n ptxas"; else echo "FAIL $n ptxas: $(head -2 "$W/$n.ptxas")"; fail=1; fi
  done
fi
rm -rf "$W"
exit $fail

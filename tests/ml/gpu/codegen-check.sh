#!/usr/bin/env bash
# AI89/AI91/AI92/AI95 source-generation lane only. No GPU is launched and no
# shader compiler is required. BACKENDS=run,ccompile,emit selects Fides lanes.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"
if [ -z "${FID:-}" ]; then
    if [ -x "$ROOT/release/fid.exe" ]; then FID="$ROOT/release/fid.exe"; else FID="$ROOT/release/fid"; fi
fi
OUT="${OUT:-$ROOT/build/aiml-open/gpu-codegen}"
BACKENDS="${BACKENDS:-run}"
BACKENDS="${BACKENDS//,/ }"
mkdir -p "$OUT"
export FIDES_GPU_DUMP_DIR="$OUT"
for backend in $BACKENDS; do
    case "$backend" in
        run)
            "$FID" run tests/ml/test_gpu_codegen.fd
            ;;
        ccompile|emit)
            suffix=""; target_args=()
            case "$(uname -s)" in
                MINGW*|MSYS*|CYGWIN*)
                    suffix=".exe"
                    # Older fid releases can misdetect the Git Bash host.
                    target_args=(--target "${TARGET:-x86_64-windows}")
                    ;;
            esac
            if [ -n "${TARGET:-}" ]; then target_args=(--target "$TARGET"); fi
            exe="$OUT/gpu_codegen.$backend$suffix"
            "$FID" "$backend" tests/ml/test_gpu_codegen.fd "${target_args[@]}" -o "$exe"
            "$exe"
            ;;
        *) echo "unknown backend: $backend" >&2; exit 2 ;;
    esac
done
python tests/ml/gpu/codegen_check.py "$OUT"

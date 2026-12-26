#!/usr/bin/env bash
# AI93/AI96 generated source + CPU-oracle lane only. No GPU is launched and no
# shader compiler is required. BACKENDS=run,emit selects Fides lanes.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"
if [ -z "${FID:-}" ]; then
    if [ -x "$ROOT/release/fid-dev.exe" ]; then FID="$ROOT/release/fid-dev.exe";
    elif [ -x "$ROOT/release/fid.exe" ]; then FID="$ROOT/release/fid.exe";
    else FID="$ROOT/release/fid"; fi
fi
OUT="${OUT:-$ROOT/build/aiml-open/gpu-engine}"
BACKENDS="${BACKENDS:-run}"
BACKENDS="${BACKENDS//,/ }"
mkdir -p "$OUT"
export FIDES_GPU_DUMP_DIR="$OUT"
for backend in $BACKENDS; do
    case "$backend" in
        run)
            "$FID" run tests/ml/test_gpu_engine.fd
            ;;
        ccompile|emit)
            suffix=""; target_args=()
            case "$(uname -s)" in
                MINGW*|MSYS*|CYGWIN*)
                    suffix=".exe"
                    target_args=(--target "${TARGET:-x86_64-windows}")
                    ;;
            esac
            if [ -n "${TARGET:-}" ]; then target_args=(--target "$TARGET"); fi
            exe="$OUT/gpu_engine.$backend$suffix"
            "$FID" "$backend" tests/ml/test_gpu_engine.fd "${target_args[@]}" -o "$exe"
            "$exe"
            ;;
        *) echo "unknown backend: $backend" >&2; exit 2 ;;
    esac
done
python tests/ml/gpu/engine_check.py "$OUT"

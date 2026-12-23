#!/usr/bin/env bash
# AI67 data-parallel ring reduction: one interpreter rank, then four native
# processes compared with one joined-batch run. Keeps executables under the
# project build directory so Windows does not hit a noexec temporary mount.
set -euo pipefail
cd "$(dirname "$0")/../.."
FID="${1:-${FID:-release/fid.exe}}"
OUT=build/data-parallel-check
mkdir -p "$OUT"

"$FID" run tests/tp/dp_training.fd > "$OUT/interpreter.txt"
grep -q 'PASS data_parallel 1 rank(s)' "$OUT/interpreter.txt"

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) target=x86_64-windows; exe=.exe ;;
    Darwin*)
        exe=
        case "$(uname -m)" in
            arm64|aarch64) target=aarch64-macos ;;
            *) target=x86_64-macos ;;
        esac
        ;;
    *) target=x86_64-linux; exe= ;;
esac
"$FID" emit tests/tp/dp_training.fd --target "$target" -o "$OUT/dp_training$exe" > "$OUT/build.txt" 2>&1
"$OUT/dp_training$exe" > "$OUT/native.txt"
grep -q '^world 4$' "$OUT/native.txt"
grep -q 'PASS data_parallel 4 rank(s)' "$OUT/native.txt"
cat "$OUT/native.txt"

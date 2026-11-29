#!/bin/bash
# AI32 (aiml-roadmap): stdlib/hf_hub.fd against the Hugging Face Hub. Needs
# the network: runs only with HF_TESTS=1 (else it says so and passes).
#   HF_TESTS=1 FID=release/fid.exe [BACKEND=emit|ccompile] bash tests/tooling/hf-hub-check.sh
# Run from the repository root. Checks, with a fresh HF_HOME under OUT:
#   1. three files pinned by commit and sha256 download from public
#      repositories (gpt2 config.json, bert-base-uncased vocab.txt,
#      hf-internal-testing/tiny-random-bert-sharded-safetensors
#      model.safetensors.index.json);
#   2. the second call makes no request;
#   3. a download stopped at its half (FIDES_HF_STOP_AFTER: the process
#      exits with the .incomplete file on disk, as a killed one would)
#      resumes with a Range request and ends with the right sha256;
#   4. a 404 and a 401 are named errors (HfEntryNotFound, HfUnauthorized);
#   5. config.json and a safetensors index are read.
if [ "${HF_TESTS:-0}" != 1 ]; then
    echo "ok   skipped: set HF_TESTS=1 to run the Hugging Face Hub checks (network)"
    exit 0
fi
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(pwd)}"
BACKEND=${BACKEND:-emit}
OUT=${OUT:-${TMPDIR:-/tmp}/fid-hf-hub-check}
mkdir -p "$OUT"
EXE=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=.exe ;; esac
native() { if [ -n "$EXE" ]; then cygpath -m "$1"; else echo "$1"; fi; }
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi
BIN="$OUT/hf_hub_check_$BACKEND$EXE"
"$FID" $BACKEND tests/tooling/hf_hub_check.fd -o "$BIN" > "$OUT/build.log" 2>&1 || { echo "FAIL build: $(tail -3 "$OUT/build.log")"; exit 1; }
echo "ok   built with $BACKEND"
fail=0
run() {  # run <HF_HOME> <mode> [env...]
    local home="$1" mode="$2"; shift 2
    env HF_HOME="$(native "$home")" "$@" "$BIN" "$mode" 2>&1 | tr -d '\r' | sed 's/^/  /'
    return "${PIPESTATUS[0]}"
}
# short: Windows paths past MAX_PATH (260) fail in the C runtime, and the
# hub layout is deep (models--org--name/snapshots/<commit>/<file>)
H1="$OUT/h1"; H2="$OUT/h2"
rm -rf "$H1" "$H2"
mkdir -p "$H1" "$H2"
run "$H1" pinned || fail=1
run "$H1" again || fail=1
# 3. stop at the half: 64 KiB parts, stop once 115,754 bytes are on disk
run "$H2" partial FIDES_HF_CHUNK=65536 FIDES_HF_STOP_AFTER=115754; rc=$?
PART=$(ls "$H2"/hub/models--bert-base-uncased/blobs/*.incomplete 2>/dev/null | head -1)
if [ $rc = 3 ] && [ -n "$PART" ]; then
    echo "ok   the download stopped with $(wc -c < "$PART" | tr -d ' ') of 231508 bytes in $(basename "$PART")"
else
    echo "FAIL the download did not stop half-way (exit $rc, part '$PART')"; fail=1
fi
run "$H2" resume FIDES_HF_CHUNK=65536 || fail=1
if ls "$H2"/hub/models--bert-base-uncased/blobs/*.incomplete >/dev/null 2>&1; then echo "FAIL an .incomplete file is left"; fail=1; else echo "ok   no .incomplete file left"; fi
run "$H1" errors || fail=1
run "$H1" meta || fail=1
echo "     cache: $(find "$H1/hub" -maxdepth 1 | tail -n +2 | xargs -n1 basename | tr '\n' ' ')"
[ $fail = 0 ] && echo "hf-hub-check: all passed" || echo "hf-hub-check: FAILED"
exit $fail

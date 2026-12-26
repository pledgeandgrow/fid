#!/usr/bin/env bash
# MM stage 10: bind a stable source tree to a real C fixpoint and track gates.
# This script does not build the compiler. Run `manifest` immediately before a
# controlled three-stage bootstrap, then `check` with that bootstrap's output.
set -u
cd "$(dirname "$0")/../.." || exit 1

usage() {
    cat <<'EOF'
Usage:
  bash tests/tooling/mm-selfhost-check.sh manifest <manifest.json>
  bash tests/tooling/mm-selfhost-check.sh check <bootstrap-dir> <manifest.json> [track ...]

Tracks: symbol type arena ir-id inplace cache-schema incremental coalesce
        generated-c reachability (default: all ten).
The check requires c2.c == c3.c after CR normalization, the fixpoint compiler,
unchanged sources before and after the gates, and zero track-gate failures.
A pass supplies self-host evidence only; verify full-track scope before [x].
EOF
}

write_manifest() {
    local output="$1"
    mkdir -p "$(dirname "$output")" || return 1
    python3 - "$output" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

output = Path(sys.argv[1])
files = {}
for root in map(Path, ("compiler", "stdlib", "scripts", "tests")):
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix not in {".fd", ".sh", ".py"}:
            continue
        rel = path.as_posix()
        # RELEASE=1 intentionally stamps and restores this file around a build.
        if rel == "compiler/build_info.fd":
            continue
        files[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
canonical = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
manifest = {
    "format": "fides-mm-stage10-source-v1",
    "file_count": len(files),
    "source_sha256": hashlib.sha256(canonical).hexdigest(),
    "files": files,
}
output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"mm-selfhost manifest: {len(files)} files, {manifest['source_sha256']}")
PY
}

compare_manifests() {
    python3 - "$1" "$2" <<'PY'
import json
from pathlib import Path
import sys

before = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
after = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
if before.get("format") != "fides-mm-stage10-source-v1" or after.get("format") != before.get("format"):
    print("FAIL source manifest: missing or unsupported format", file=sys.stderr)
    raise SystemExit(1)
a = before.get("files", {})
b = after.get("files", {})
changed = sorted(path for path in a.keys() & b.keys() if a[path] != b[path])
added = sorted(b.keys() - a.keys())
removed = sorted(a.keys() - b.keys())
if changed or added or removed:
    for label, paths in (("changed", changed), ("added", added), ("removed", removed)):
        for path in paths:
            print(f"FAIL source manifest: {label} {path}", file=sys.stderr)
    raise SystemExit(1)
print(f"ok   stable source manifest: {len(a)} files, {before['source_sha256']}")
PY
}

goal_for() {
    case "$1" in
        symbol) echo MM10 ;;
        type) echo MM20 ;;
        arena) echo MM30 ;;
        ir-id) echo MM40 ;;
        inplace) echo MM50 ;;
        cache-schema) echo MM60 ;;
        incremental) echo MM70 ;;
        coalesce) echo MM80 ;;
        generated-c) echo MM90 ;;
        reachability) echo MM100 ;;
        *) return 1 ;;
    esac
}

normalized_hash() {
    tr -d '\r' < "$1" | sha256sum | awk '{print $1}'
}

if [ "$#" -lt 2 ]; then
    usage
    exit 2
fi

case "$1" in
    manifest)
        if [ "$#" -ne 2 ]; then usage; exit 2; fi
        write_manifest "$2"
        exit $?
        ;;
    check)
        if [ "$#" -lt 3 ]; then usage; exit 2; fi
        BOOT="$2"
        MANIFEST="$3"
        shift 3
        ;;
    *) usage; exit 2 ;;
esac

tracks=("$@")
if [ "${#tracks[@]}" -eq 0 ]; then
    tracks=(symbol type arena ir-id inplace cache-schema incremental coalesce generated-c reachability)
fi
for track in "${tracks[@]}"; do
    if ! goal_for "$track" > /dev/null; then
        echo "unknown track: $track" >&2
        usage
        exit 2
    fi
done

for artifact in "$BOOT/c2.c" "$BOOT/c3.c" "$MANIFEST"; do
    if [ ! -s "$artifact" ]; then
        echo "FAIL required artifact is missing or empty: $artifact" >&2
        exit 1
    fi
done

EXT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXT=.exe ;; esac
if [ -x "$BOOT/fides-c3$EXT" ]; then
    FID="$BOOT/fides-c3$EXT"
elif [ -x "$BOOT/fides-c2$EXT" ]; then
    # Without LAST_CC=1 bootstrap reuses the stage-2 executable after it emits
    # stage 3: its c3.c is already the checked fixpoint.
    FID="$BOOT/fides-c2$EXT"
else
    echo "FAIL no stage-2/stage-3 fixpoint compiler in $BOOT" >&2
    exit 1
fi

if ! cmp -s <(tr -d '\r' < "$BOOT/c2.c") <(tr -d '\r' < "$BOOT/c3.c"); then
    echo "FAIL stage 2 and stage 3 C differ after CR normalization" >&2
    exit 1
fi
H2="$(normalized_hash "$BOOT/c2.c")"
H3="$(normalized_hash "$BOOT/c3.c")"
{
    echo "c2_normalized_sha256=$H2"
    echo "c3_normalized_sha256=$H3"
    echo "fixpoint_compiler=$FID"
    sha256sum "$FID"
} > "$BOOT/mm-stage10-fixpoint.txt"
echo "ok   stage 2/stage 3 C fixpoint: $H2"

CURRENT="$BOOT/mm-stage10-current-manifest.json"
write_manifest "$CURRENT" || exit 1
if ! compare_manifests "$MANIFEST" "$CURRENT"; then
    echo "FAIL the bootstrap was not a stable-source proof" >&2
    exit 1
fi

fails=0
mkdir -p "$BOOT/mm-stage10-logs"
for track in "${tracks[@]}"; do
    goal="$(goal_for "$track")"
    log="$BOOT/mm-stage10-logs/$track.log"
    echo "=== $goal: $track gate on $FID ==="
    if MM_OUT="$BOOT/mm-stage10/$track" bash "tests/tooling/mm-$track-check.sh" "$FID" > "$log" 2>&1; then
        echo "ok   $goal track gate (focused mechanisms; fixpoint identity above)"
    else
        echo "FAIL $goal track gate: $log" >&2
        tail -20 "$log" >&2
        fails=$((fails + 1))
    fi
done

# Tests and scripts are part of the evidence too. A concurrent edit during the
# gates invalidates the result just as one during the bootstrap does.
write_manifest "$CURRENT" || exit 1
if ! compare_manifests "$MANIFEST" "$CURRENT"; then
    fails=$((fails + 1))
fi

if [ "$fails" -ne 0 ]; then
    echo "mm-selfhost-check: $fails failure(s); no listed stage-10 goal is proved"
    exit 1
fi
printf 'mm-selfhost-check: PASS self-host evidence for'
for track in "${tracks[@]}"; do printf ' %s' "$(goal_for "$track")"; done
printf '; stable source + stage 2/stage 3 C identity + full focused track gate(s)\n'
printf 'Verify the full-track scope before marking [x].\n'

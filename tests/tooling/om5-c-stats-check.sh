#!/usr/bin/env bash
# OM5: generated-C composition statistics are exact and do not change output.
set -u
FID=${FID:-release/fid.exe}
TMP=${TMPDIR:-/tmp}/fid-om5-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

"$FID" dump-c tests/bootstrap/hello.fd > "$TMP/plain.c" 2>"$TMP/plain.err" || {
    echo "om5: plain dump-c failed"; cat "$TMP/plain.err"; exit 1;
}
"$FID" dump-c tests/bootstrap/hello.fd --stats > "$TMP/stats.c" 2>"$TMP/stats.err" || {
    echo "om5: stats dump-c failed"; cat "$TMP/stats.err"; exit 1;
}
if ! cmp -s "$TMP/plain.c" "$TMP/stats.c"; then
    echo "om5: --stats changed the generated C bytes"
    exit 1
fi
line=$(grep '^\[c-stats\] ' "$TMP/stats.err" | tail -1)
if [ -z "$line" ]; then
    echo "om5: missing [c-stats] report"
    cat "$TMP/stats.err"
    exit 1
fi
for key in lowered_functions live_functions emitted_functions runtime_functions lines bytes strings trace_sites pruned_functions pruned_globals pruned_externs pruned_structs; do
    case " $line " in
        *" $key="*) ;;
        *) echo "om5: missing $key in $line"; exit 1 ;;
    esac
done
lines=$(wc -l < "$TMP/stats.c" | tr -d ' ')
bytes=$(wc -c < "$TMP/stats.c" | tr -d ' ')
case " $line " in
    *" lines=$lines "*) ;;
    *) echo "om5: line count mismatch: report [$line], wc $lines"; exit 1 ;;
esac
case " $line " in
    *" bytes=$bytes "*) ;;
    *) echo "om5: byte count mismatch: report [$line], wc $bytes"; exit 1 ;;
esac

echo "om5-c-stats-check: PASS"

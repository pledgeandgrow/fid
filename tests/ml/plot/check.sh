#!/usr/bin/env bash
# tests/ml/plot/check.sh — the pictures of stdlib/plot.fd (aiml-roadmap
# AI55): tests/ml/plot/plot_demo.fd is built on each backend and writes the
# six plots (line, scatter, bar, histogram, heatmap and confusion matrix,
# gray and RGB images) and two loss curves as SVG and PNG;
# check_images.py parses every SVG as XML and decodes every PNG with PIL
# (pixels equal to the raster the program drew), and the backends must
# write the same bytes. The numbers (histogram, colormap, PNG bytes) are
# tests/ml/test_plot.fd's, under tests/ml/check.sh.
#
#   bash tests/ml/plot/check.sh
#
# FID (default release/fid.exe), BACKENDS (default "emit ccompile"; run
# works but takes minutes), OUT (default $TMPDIR/fid-plot-check). Python
# with Pillow. Open $OUT/<backend>/index.html in a browser to see them.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT" || exit 2
FID="${FID:-release/fid.exe}"
BACKENDS="${BACKENDS:-emit ccompile}"
BACKENDS="${BACKENDS//,/ }"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-plot-check}"
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe"; WIN=1; export FID_HOME="$(cygpath -w "$ROOT")" ;;
    *) EXE=""; WIN=0; export FID_HOME="$ROOT" ;;
esac
native() { if [ "$WIN" = 1 ]; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
fail=0
first=""
for b in $BACKENDS; do
    dir="$OUT/$b"
    mkdir -p "$dir"
    rm -f "$dir"/*.svg "$dir"/*.png "$dir"/*.ppm
    case "$b" in
        run)
            if ! "$FID" run tests/ml/plot/plot_demo.fd "$(native "$dir")" > "$dir/out.txt" 2> "$dir/build.txt"; then
                echo "FAIL $b: plot_demo failed"; tail -5 "$dir/build.txt"; fail=1; continue
            fi ;;
        *)
            if ! "$FID" "$b" tests/ml/plot/plot_demo.fd -o "$dir/plot_demo$EXE" > "$dir/build.txt" 2>&1; then
                echo "FAIL $b: plot_demo does not build"; grep -v '^\[' "$dir/build.txt" | tail -5; fail=1; continue
            fi
            if ! "$dir/plot_demo$EXE" "$(native "$dir")" > "$dir/out.txt" 2>&1; then
                echo "FAIL $b: plot_demo failed"; tail -5 "$dir/out.txt"; fail=1; continue
            fi ;;
    esac
    echo "== $b ($(tail -1 "$dir/out.txt" | tr -d '\r'))"
    if [ -z "$first" ]; then
        python tests/ml/plot/check_images.py "$dir" || fail=1
        first="$dir"
    else
        python tests/ml/plot/check_images.py "$dir" "$first" || fail=1
    fi
done
if [ "$fail" = 0 ]; then echo "plot check: OK"; else echo "plot check: FAILED"; fi
exit $fail

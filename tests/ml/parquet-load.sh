#!/usr/bin/env bash
# tests/ml/parquet-load.sh — the load time and the peak memory of a 100 MB
# Parquet file (aiml-roadmap AI36).
#
#   bash tests/ml/parquet-load.sh
#   ROWS=1835000 RUNS=3 PY=<python with pyarrow and pandas> bash tests/ml/parquet-load.sh
#
# Writes a Parquet file with pandas and pyarrow (the versions
# tests/ml/oracle/gen_parquet.py pins; 1,835,000 rows give 100.04 MB), builds
# tests/ml/bench/bench_parquet.fd through C and runs it RUNS times through
# bench/peakmem.py: the peak commit charge (PeakPagefileUsage on Windows,
# ru_maxrss elsewhere) and the wall time. The program's own clock (open,
# columns, load) is printed once. The same load by pyarrow (read_table and
# the same checksum) is the reference row. Nothing is written into the tree:
# the file and the executable go to OUT.
#
#   FID    the compiler (default release/fid.exe, else fid on PATH)
#   PY     the interpreter that has pyarrow and pandas (default python)
#   ROWS   rows of the file (default 1835000)
#   RUNS   measured runs of each row (default 3)
#   OUT    build folder (default $TMPDIR/fid-parquet-load)
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2
EXE=""
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe"; export FID_HOME="$(cygpath -w "$ROOT")" ;;
    *) export FID_HOME="$ROOT" ;;
esac
if [ -z "${FID:-}" ]; then
    if [ -x release/fid.exe ]; then FID="$ROOT/release/fid.exe"
    elif [ -x release/fid ]; then FID="$ROOT/release/fid"
    else FID="$(command -v fid 2>/dev/null || echo fid)"; fi
fi
PY="${PY:-python}"
ROWS="${ROWS:-1835000}"
RUNS="${RUNS:-3}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-parquet-load}"
mkdir -p "$OUT" || exit 2

if ! "$PY" -c "import pyarrow, pandas" > /dev/null 2>&1; then
    echo "SKIP: $PY has no pyarrow and pandas (pip install pyarrow==22.0.0 pandas==2.3.3, or set PY=)"
    exit 2
fi

"$PY" - "$ROWS" "$OUT/big.parquet" <<'EOF'
# A DataFrame of id (int64), f0..f5 (float64, standard normal) and cat (a
# dictionary of five words), saved by DataFrame.to_parquet with its defaults
# (snappy, dictionary encoding). Deterministic: a seeded generator.
import os, sys
import numpy as np
import pandas as pd
import pyarrow as pa

rows, out = int(sys.argv[1]), sys.argv[2]
rng = np.random.default_rng(20261218)
frame = pd.DataFrame({"id": np.arange(rows, dtype=np.int64)})
for k in range(6):
    frame["f%d" % k] = rng.standard_normal(rows)
words = np.array(["red", "green", "blue", "amber", "teal"], dtype=object)
frame["cat"] = pa.array(words[rng.integers(0, 5, rows)], type=pa.string())
frame.to_parquet(out)
print("file: %d bytes, %d rows, %d columns, pandas %s, pyarrow %s" % (
    os.path.getsize(out), len(frame), frame.shape[1], pd.__version__, pa.__version__))
EOF
[ -f "$OUT/big.parquet" ] || { echo "FAIL: the file was not written"; exit 1; }

"$FID" ccompile tests/ml/bench/bench_parquet.fd -o "$OUT/bench_parquet$EXE" > "$OUT/build.log" 2>&1 \
    || { echo "FAIL: ccompile (see $OUT/build.log)"; tail -n 5 "$OUT/build.log"; exit 1; }
"$OUT/bench_parquet$EXE" "$OUT/big.parquet" | tail -n 3

cat > "$OUT/ref.py" <<'EOF'
# The reference load: read_table, then the first and the last row of every
# numeric column (the checksum bench_parquet.fd prints).
import sys
import pyarrow.parquet as pq

table = pq.read_table(sys.argv[1])
total = 0.0
for name in table.column_names:
    col = table.column(name)
    if str(col.type) in ("double", "int64"):
        a = col.to_numpy()
        total += float(a[0]) + float(a[-1])
print("rows %d, columns %d, checksum %.16g" % (table.num_rows, table.num_columns, total))
EOF
"$PY" "$OUT/ref.py" "$OUT/big.parquet"

row() {  # <name> <ENV=VAL or -> <command...>: RUNS times through peakmem; min and median wall ms, largest peak MiB
    local name="$1" pre="$2"; shift 2
    local peaks=() walls=()
    local i out
    for ((i = 0; i < RUNS; i++)); do
        if [ "$pre" = "-" ]; then out=$(python bench/peakmem.py --commit "$@" 2> /dev/null)
        else out=$(env "$pre" python bench/peakmem.py --commit "$@" 2> /dev/null); fi
        [ "$(echo "$out" | awk '{print $NF}')" = 0 ] || { echo "FAIL: $name exited with $(echo "$out" | awk '{print $NF}')"; exit 1; }
        peaks+=("${out%% *}"); out="${out#* }"; walls+=("${out%% *}")
    done
    printf '%-34s %3s %7.0f %7.0f %8.1f
' "$name" "$RUNS"         "$(printf '%s
' "${walls[@]}" | sort -n | head -n 1)"         "$(printf '%s
' "${walls[@]}" | sort -n | sed -n "$((RUNS / 2 + 1))p")"         "$(printf '%s
' "${peaks[@]}" | sort -n | tail -n 1 | awk '{print $1 / 1024}')"
}

echo
echo "row                               runs  min ms  med ms  peak MiB ($("$PY" -c 'import platform; print(platform.system())') peak commit charge)"
row "fid ccompile, load into a tensor" - "$OUT/bench_parquet$EXE" "$OUT/big.parquet"
# A virtual environment's python is a launcher on Windows: it starts the
# base interpreter as a child, and peakmem.py would measure the launcher.
# The base interpreter reads the environment's packages from PYTHONPATH.
BASE="$("$PY" -c 'import sys; print(sys._base_executable)')"
SITE="$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
row "pyarrow read_table (reference)" "PYTHONPATH=$SITE" "$BASE" "$OUT/ref.py" "$OUT/big.parquet"
echo "logs and files in $OUT"

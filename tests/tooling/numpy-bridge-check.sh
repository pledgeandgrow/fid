#!/bin/bash
# AI52 (aiml-roadmap): NumPy arrays without a copy (stdlib/python.fd py_nd_*).
#   FID=release/fid.exe PYTHON=python3 bash tests/tooling/numpy-bridge-check.sh
# Run from the repository root. Finds the Python of $PYTHON (default
# python3, else python), its shared library (python3.dll beside it on
# Windows; sysconfig's LIBDIR + INSTSONAME/LDLIBRARY on Linux; the
# framework or LIBDIR dylib on macOS) and builds tests/ml/test_numpy_bridge.fd
# with ccompile (and emit on Windows: a Linux `fid emit` executable is
# static and loads no library). Each executable runs with
#   FIDES_PYTHON_LIB  the library found
#   PYTHONHOME        sys.base_prefix
#   PYTHONPATH        that Python's sys.path (so a virtual environment's
#                     NumPy is found)
#   FIDES_PYTHON_REQUIRE=1  (a missing NumPy fails)
# and passes when its last line is `PASS numpy_bridge`: NumPy views in
# Fides and Fides buffers in NumPy share memory both ways, the owners count
# of a Fides buffer follows the NumPy arrays of it, DLPack both ways.
# Skips (exit 0, said so) when no Python or no shared libpython is found
# (a statically linked python has none to load).
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(pwd)}"
OUT=${OUT:-${TMPDIR:-/tmp}/fid-numpy-bridge-check}
mkdir -p "$OUT"
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
EXE=""
WIN=0
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=.exe; WIN=1 ;; esac
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi

PY=${PYTHON:-}
if [ -z "$PY" ]; then
    for p in python3 python; do
        if command -v "$p" >/dev/null 2>&1 && "$p" -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >/dev/null 2>&1; then PY=$p; break; fi
    done
fi
if [ -z "$PY" ]; then
    echo "numpy-bridge-check: skipped (no python3 on PATH)"
    exit 0
fi

# One line each: the library, PYTHONHOME, PYTHONPATH, the library's folder.
info=$("$PY" - <<'EOF' 2>/dev/null
import os, sys, sysconfig
lib = ""
if os.name == "nt":
    for d in (sys.base_prefix, os.path.dirname(sys.executable)):
        for n in ("python3.dll", "python%d%d.dll" % sys.version_info[:2]):
            if os.path.exists(os.path.join(d, n)):
                lib = os.path.join(d, n)
                break
        if lib:
            break
else:
    v = sysconfig.get_config_var
    cands = []
    fw = v("PYTHONFRAMEWORKPREFIX")
    if fw and v("PYTHONFRAMEWORK"):
        cands.append(os.path.join(fw, v("PYTHONFRAMEWORK") + ".framework", "Versions", v("VERSION") or "", v("PYTHONFRAMEWORK")))
    for d in (v("LIBDIR") or "", os.path.join(sys.base_prefix, "lib")):
        for n in (v("INSTSONAME"), v("LDLIBRARY")):
            if n and not n.endswith(".a"):
                cands.append(os.path.join(d, n))
    for c in cands:
        if c and os.path.exists(c):
            lib = c
            break
print(lib)
print(sys.base_prefix)
print(os.pathsep.join(p for p in sys.path if p and os.path.isdir(p)))
print(os.path.dirname(lib) if lib else "")
EOF
)
LIB=$(echo "$info" | sed -n 1p | tr -d '\r')
PYHOME=$(echo "$info" | sed -n 2p | tr -d '\r')
PYPATH=$(echo "$info" | sed -n 3p | tr -d '\r')
LIBDIR=$(echo "$info" | sed -n 4p | tr -d '\r')
if [ -z "$LIB" ]; then
    echo "numpy-bridge-check: skipped (no shared libpython for $PY: $("$PY" -V 2>&1))"
    exit 0
fi
ok "python: $("$PY" -V 2>&1 | tr -d '\r'), library $LIB"
if ! "$PY" -c "import numpy" >/dev/null 2>&1; then
    bad "$PY has no numpy (pip install numpy)"
fi

if [ -z "${BACKENDS+x}" ]; then
    BACKENDS="ccompile"
    [ $WIN = 1 ] && BACKENDS="ccompile emit"
fi
TARGET_ARGS=()
[ $WIN = 1 ] && TARGET_ARGS=(--target x86_64-windows)
for be in $BACKENDS; do
    exe="$OUT/test_numpy_bridge_$be$EXE"
    if [ $be = emit ]; then
        "$FID" emit tests/ml/test_numpy_bridge.fd "${TARGET_ARGS[@]}" -o "$exe" > "$exe.log" 2>&1
    else
        "$FID" ccompile tests/ml/test_numpy_bridge.fd "${TARGET_ARGS[@]}" -o "$exe" > "$exe.log" 2>&1
    fi
    if [ $? -ne 0 ] || [ ! -f "$exe" ]; then bad "$be: build failed ($(tail -2 "$exe.log"))"; continue; fi
    if [ $WIN = 1 ]; then
        out=$(PATH="$PATH:$(cygpath -u "$LIBDIR")" FIDES_PYTHON_LIB="$LIB" PYTHONHOME="$PYHOME" PYTHONPATH="$PYPATH" \
              FIDES_PYTHON_REQUIRE=1 "$exe" 2>&1 | tr -d '\r')
    else
        out=$(LD_LIBRARY_PATH="$LIBDIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" FIDES_PYTHON_LIB="$LIB" PYTHONHOME="$PYHOME" \
              PYTHONPATH="$PYPATH" FIDES_PYTHON_REQUIRE=1 "$exe" 2>&1)
    fi
    echo "$out" | sed 's/^/     /'
    last=$(echo "$out" | tail -1)
    if [ "$last" = "PASS numpy_bridge" ]; then
        ok "$be: NumPy views both ways, owners, DLPack ($(echo "$out" | grep '^BACKEND'))"
    else
        bad "$be: $last"
    fi
done
[ $fail = 0 ] && echo "numpy-bridge-check: all passed" || echo "numpy-bridge-check: FAILED"
exit $fail

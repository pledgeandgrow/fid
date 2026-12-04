#!/usr/bin/env bash
# FC91 (docs/roadmap/compiler-roadmap.md): round-trip the AST cache over the
# corpus. For every tests/conformance/**/*.fd and stdlib/*.fd file,
# tests/tooling/fc91_ast_roundtrip.fd compares program_flat(parse) with
# program_flat(ar_program(aw_program(parse))) (compiler/ast_ser.fd,
# compiler/flat_ast.fd): aw_program/ar_program feed the checked-library and
# import caches, where a field that is not written or not read back loses
# its meaning silently (BG35).
#
# Then the mutation case: in a copy of compiler/ (never the tree),
# ar_program forgets to read one field back (Program.module stays None):
# the check must report differences there.
#
#   FID=<a fid built from the tree> bash tests/tooling/fc91-ast-cache-roundtrip-check.sh
#   MUTATE=0 skips the mutation case; LIST=<file> checks only those paths.
#   Files that do not parse (SKIP lines in $OUT/real.txt: conformance files
#   whose `//! error:` is a parse error) are counted, not compared.
#
# Run from the repository root. Needs a C compiler for ccompile (CC, default
# "zig cc"). Passing: the last line is "fc91-ast-cache-roundtrip-check: PASS".
set -u
FID="${FID:-release/fid.exe}"
OUT="${OUT:-${TMPDIR:-/tmp}/fc91-ast-roundtrip}"
MUTATE="${MUTATE:-1}"
export CC="${CC:-zig cc}"
mkdir -p "$OUT"
REPO="$(pwd)"
command -v cygpath > /dev/null 2>&1 && REPO="$(cygpath -m "$REPO")"
case "$FID" in /*|?:*) ;; *) FID="$REPO/$FID" ;; esac
exe="$OUT/fc91_ast_roundtrip"
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) exe="$exe.exe" ;; esac

list="${LIST:-$OUT/files.txt}"
if [ -z "${LIST:-}" ]; then
    { find tests/conformance -name '*.fd' | sort; ls stdlib/*.fd | sort; } > "$list"
fi
echo "files: $(wc -l < "$list")"

if ! "$FID" ccompile tests/tooling/fc91_ast_roundtrip.fd -o "$exe" > "$OUT/build.txt" 2>&1; then
    echo "FAIL: tests/tooling/fc91_ast_roundtrip.fd does not build"; tail -5 "$OUT/build.txt"
    echo "fc91-ast-cache-roundtrip-check: FAIL"; exit 1
fi
"$exe" "$list" > "$OUT/real.txt" 2>&1
rc=$?
grep '^DIFF' "$OUT/real.txt" | head -40
tail -1 "$OUT/real.txt"
status=0
if [ $rc -ne 0 ]; then
    echo "FAIL: files differ after the cache round trip (all of them: $OUT/real.txt)"
    status=1
fi

if [ "$MUTATE" = "1" ]; then
    # a copy of compiler/ in which ar_program drops Program.module
    m="$OUT/mut"
    rm -rf "$m"
    mkdir -p "$m/tests/tooling"
    cp -r compiler "$m/compiler"
    : > "$m/Cargo.toml"
    cp tests/tooling/fc91_ast_roundtrip.fd "$m/tests/tooling/"
    python - "$m/compiler/ast_ser.fd" <<'EOF'
import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
i = t.index("pub fn ar_program(r: &mut ArBuf) -> Program {")
old = "    p.module = ar_optstr(r);"
j = t.index(old, i)
# read the field (keeps the reader in step) but keep None
t = t[:j] + "    ar_optstr(r); p.module = OptStr::None;" + t[j + len(old):]
open(p, "w", encoding="utf-8", newline="\n").write(t)
EOF
    grep -n -A3 "pub fn ar_program" "$m/compiler/ast_ser.fd" > "$OUT/mut-diff.txt"
    mexe="$OUT/fc91_mut"
    case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) mexe="$mexe.exe" ;; esac
    if ! (cd "$m" && FID_HOME="$REPO" "$FID" ccompile tests/tooling/fc91_ast_roundtrip.fd -o "$mexe") > "$OUT/mut-build.txt" 2>&1; then
        echo "FAIL: the mutated copy does not build"; tail -5 "$OUT/mut-build.txt"; cat "$OUT/mut-diff.txt"
        status=1
    else
        # the module line is only in files that declare `module`: give it those
        grep -l '^module ' $(cat "$list") 2>/dev/null | head -50 > "$OUT/mut-files.txt"
        "$mexe" "$OUT/mut-files.txt" > "$OUT/mut.txt" 2>&1
        mrc=$?
        tail -1 "$OUT/mut.txt"
        if [ $mrc -eq 0 ]; then
            echo "FAIL: the mutated reader (Program.module dropped) was not noticed"
            status=1
        else
            echo "ok   mutation noticed: $(grep -c '^DIFF' "$OUT/mut.txt") file(s) differ"
        fi
    fi
fi

if [ $status -eq 0 ]; then
    echo "fc91-ast-cache-roundtrip-check: PASS"
else
    echo "fc91-ast-cache-roundtrip-check: FAIL"
fi
exit $status

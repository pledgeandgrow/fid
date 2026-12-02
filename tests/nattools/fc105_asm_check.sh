#!/usr/bin/env bash
# FC105 (docs/roadmap/compiler-roadmap.md): an asm! template with an
# instruction the target's encoder does not know, or an in()/out() register
# the target does not have, is a compile error on the native paths (pe_ir
# PeirGen_gen_inst / pe_ir_generate_pe, nat_ir ng_gen_asm), naming the
# function, the line and a Fix; before, both built and gave 0. A template
# with a privileged instruction still gives 0 in a process (test_asm.fd's
# `hlt; cli`), and the templates of test_asm.fd and test_asm_c.fd still
# build (test_asm_c's `lea rax, [rcx + rdx]` and `imul rax, rax` are now
# encoded: pe_ir_stubs.fd pe_asm_lea / pe_asm_one).
#
#   FID=<a fid built from the tree> bash tests/nattools/fc105_asm_check.sh
#   TARGETS="emit nat x86_64-linux aarch64-linux" (default: emit and nat
#   too on Windows; only builds, nothing is run)
#
# Passing: the last line is "fc105_asm_check: N ok, 0 failed".
set -u
FID="${FID:-release/fid.exe}"
OUT="${OUT:-${TMPDIR:-/tmp}/fc105_asm_check}"
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) TARGETS="${TARGETS:-emit nat x86_64-linux aarch64-linux}" ;;
    *) TARGETS="${TARGETS:-x86_64-linux aarch64-linux}" ;;
esac
mkdir -p "$OUT"
ok=0
failed=0

# build <target> <file> <exe>: the build's exit code, its output in <exe>.log
build() {
    local t="$1" f="$2" o="$3"
    rm -f "$o"
    case "$t" in
        emit) "$FID" emit "$f" -o "$o" ;;
        nat) "$FID" emit "$f" --nat -o "$o" ;;
        *) "$FID" emit "$f" --target "$t" -o "$o" ;;
    esac >"$o.log" 2>&1
}

# must_fail <target> <file> <substring...>
must_fail() {
    local t="$1" f="$2" o
    shift 2
    o="$OUT/$(basename "$f" .fd).$t.exe"
    if build "$t" "$f" "$o"; then
        echo "FAIL $t $(basename "$f"): built, but must be rejected"
        failed=$((failed + 1))
        return
    fi
    for want in "$@"; do
        if ! grep -qF -- "$want" "$o.log"; then
            echo "FAIL $t $(basename "$f"): rejected without \"$want\" (see $o.log)"
            failed=$((failed + 1))
            return
        fi
    done
    ok=$((ok + 1))
}

# must_build <target> <file>
must_build() {
    local t="$1" f="$2" o
    o="$OUT/$(basename "$f" .fd).$t.exe"
    if build "$t" "$f" "$o"; then
        ok=$((ok + 1))
    else
        echo "FAIL $t $(basename "$f"): does not build (see $o.log)"
        failed=$((failed + 1))
    fi
}

for t in $TARGETS; do
    case "$t" in
        # rax is no register there: the operand is refused before the
        # instruction is looked up
        aarch64-linux|riscv64-linux)
            must_fail "$t" tests/nattools/fc105_asm_unknown_insn.fd "frobnicate rax" "(line 8)" "Fix:" ;;
        *)
            must_fail "$t" tests/nattools/fc105_asm_unknown_insn.fd "frobnicate rax" "unknown instruction" "(line 8)" "Fix:" ;;
    esac
    must_fail "$t" tests/nattools/fc105_asm_unknown_reg.fd 'in("xyz")' "(line 9)" "Fix:"
    case "$t" in
        aarch64-linux|riscv64-linux) ;;  # x86-64 templates
        *)
            must_build "$t" tests/bootstrap/test_asm.fd
            must_build "$t" tests/bootstrap/test_asm_c.fd
            must_build "$t" tests/bootstrap/test_windows_asm_regs.fd
            ;;
    esac
done
echo "fc105_asm_check: $ok ok, $failed failed"
[ "$failed" -eq 0 ]

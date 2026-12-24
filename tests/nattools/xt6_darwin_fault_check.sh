#!/usr/bin/env bash
# XT6 (docs/roadmap/target-roadmap.md): signals and panics with traces on
# native macOS (stdlib/linux_runtime/darwin.fd pe_mac_on_signal,
# pe_mac_overflow, pe_mac_uc_pc/fp/sp). Run after the compiler is built:
#   bash tests/nattools/xt6_darwin_fault_check.sh [fid]   (default release/fid.exe)
# Everywhere both macOS targets are emitted with the machine verifier and
# signature-checked. On a macOS host the host's architecture is then run.
#   tests/nattools/xt6_overflow.fd    "Panic: Stack overflow" (the guard
#       page under the main thread's stack) and a trace line naming xt6_deep;
#   tests/nattools/xt6_null_write.fd  "Panic: Invalid memory access" (a
#       write through a null pointer: SIGSEGV or SIGBUS) and a trace line
#       naming xt6_poke (the faulting function, read from the ucontext) or,
#       when the optimizer inlined it, xt6_store;
#   tests/nattools/xt6_panic.fd       "xt6 failed" and a trace line naming
#       xt6_fail.
# A trace line is one pe_trace_to writes: "    - <name>" or
# "    -| called from <name>".
# Exit 1 on a failure.
set -u
FID="${1:-release/fid.exe}"
if [ "$(uname -s)" != Darwin ]; then
    OUT="${OUT:-build/xt6-darwin-fault}"
    PY=python3
    command -v python3 >/dev/null 2>&1 || PY=python
    mkdir -p "$OUT"
    for TGT in aarch64-macos x86_64-macos; do
        for SRC in xt6_overflow xt6_thread_overflow xt6_null_write xt6_panic; do
            IMG="$OUT/$SRC-$TGT"
            if ! FID_VERIFY=1 "$FID" emit "tests/nattools/$SRC.fd" --target "$TGT" -o "$IMG" >"$IMG.log" 2>&1; then
                tail -8 "$IMG.log"
                echo "FAIL XT6 $TGT $SRC: emit"
                exit 1
            fi
            if ! "$PY" tools/macho-sign-check.py "$IMG" >"$IMG.sig" 2>&1; then
                tail -5 "$IMG.sig"
                echo "FAIL XT6 $TGT $SRC: signature"
                exit 1
            fi
            echo "ok   XT6 $TGT $SRC: emit, machine verifier and signature"
        done
    done
    echo "skip XT6 runtime: not a macOS host"
    exit 0
fi
case "$(uname -m)" in
    arm64) TGT=aarch64-macos ;;
    x86_64) TGT=x86_64-macos ;;
    *) echo "skip XT6: unknown macOS architecture $(uname -m)"; exit 0 ;;
esac
OUT="${TMPDIR:-/tmp}/fid-xt6"
mkdir -p "$OUT"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

# has_trace <stderr file> <name>...: a trace line naming one of the names
has_trace() {
    local f="$1"
    shift
    local n
    for n in "$@"; do
        if grep -E "^    -(\| called from)? $n( |\$)" "$f" >/dev/null 2>&1; then
            return 0
        fi
    done
    return 1
}

# check <program> <message> <trace names...>
check() {
    local src="tests/nattools/$1.fd" msg="$2"
    shift 2
    local img="$OUT/$(basename "$src" .fd)-$TGT"
    if ! "$FID" emit "$src" --target "$TGT" -o "$img" >"$img.log" 2>&1; then
        bad "XT6 $TGT $src: emit failed ($(tail -1 "$img.log"))"
        return
    fi
    chmod +x "$img"
    "$img" >"$img.out" 2>"$img.err"
    local code=$?
    if [ "$code" -ne 1 ]; then
        bad "XT6 $TGT $src: exit status $code, want 1"
        sed 's/^/    /' "$img.err"
        return
    fi
    if ! grep -F -- "$msg" "$img.err" >/dev/null 2>&1; then
        bad "XT6 $TGT $src: no \"$msg\" on stderr"
        sed 's/^/    /' "$img.err"
        return
    fi
    if ! has_trace "$img.err" "$@"; then
        bad "XT6 $TGT $src: no trace line naming $*"
        sed 's/^/    /' "$img.err"
        return
    fi
    ok "XT6 $TGT $src: \"$msg\" and a trace naming $*"
}

check xt6_overflow "Panic: Stack overflow" xt6_deep
check xt6_thread_overflow "Panic: Stack overflow" xt6_thread_deep
check xt6_null_write "Panic: Invalid memory access" xt6_poke xt6_store
check xt6_panic "xt6 failed" xt6_fail

if [ "$fails" -ne 0 ]; then
    echo "$fails failure(s)"
    exit 1
fi
echo "all XT6 checks passed"

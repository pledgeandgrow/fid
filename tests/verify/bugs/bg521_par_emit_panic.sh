#!/usr/bin/env bash
# BG521: the default (parallel) Windows self-emit panics in the PE generator.
#
#   bash tests/verify/bugs/bg521_par_emit_panic.sh [FID] [--serial]
#
# FID emits compiler/main.fd with the Windows x64 backend (pe_ir, the
# default) into build/bg521/. Without --serial the parallel workers run as
# they do by default and the bug is reproduced when the compiler panics with
# "a str without a string header" (exit 1). With --serial the emit is
# --memory=low (one worker) and must succeed. Exit status: 0 when the
# expected outcome was seen (the panic without --serial, a binary with it),
# 1 otherwise. About 90 s (the panic) or 100 s (serial).
#
# Dec 29, release/fid-dev.exe built from the tree at 14:07, Windows x64:
# 2 of 2 parallel runs panicked after about 90 s; --memory=low built
# build/fc74/fid-emit.exe in 103 s. The panic comes from the workers:
# Str_dup <- __own_dup_221 <- PeirGen_resolve_call__own1
# (compiler/pe_ir_stubs.fd:908) <- PeirGen_gen_inst (compiler/pe_ir.fd:5879)
# in PeirGen_gen_function / PeirGen_par_job / pe_par_worker.
set -u
cd "$(dirname "$0")/../../.." || exit 1
FID=release/fid-dev.exe
SERIAL=0
for a in "$@"; do
    case "$a" in
        --serial) SERIAL=1 ;;
        *) FID="$a" ;;
    esac
done
mkdir -p build/bg521 || exit 1
out=build/bg521/fid-par.exe
extra=()
tag=parallel
if [ "$SERIAL" = 1 ]; then
    out=build/bg521/fid-serial.exe
    extra=(--memory=low)
    tag=serial
fi
start=$(date +%s)
"$FID" emit compiler/main.fd --no-cache ${extra[@]+"${extra[@]}"} -o "$out" > "build/bg521/$tag.log" 2>&1
rc=$?
secs=$(( $(date +%s) - start ))
if [ "$SERIAL" = 0 ]; then
    if [ $rc -ne 0 ] && grep -q "a str without a string header" "build/bg521/$tag.log"; then
        echo "REPRODUCED ($tag, ${secs}s): the compiler panicked: a str without a string header"
        exit 0
    fi
    echo "not reproduced ($tag, ${secs}s, exit $rc); log: build/bg521/$tag.log"
    tail -3 "build/bg521/$tag.log"
    exit 1
fi
if [ $rc -eq 0 ] && [ -s "$out" ]; then
    echo "ok ($tag, ${secs}s): built $out"
    exit 0
fi
echo "FAIL ($tag, ${secs}s, exit $rc): the serial emit did not build"
tail -3 "build/bg521/$tag.log"
exit 1

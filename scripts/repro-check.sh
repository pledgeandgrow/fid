#!/usr/bin/env bash
# OM86 (docs/roadmap/optimisation-roadmap.md): optimization artifacts are
# reproducible and cache-safe. Two checks, each a set of real builds whose
# outputs are compared byte for byte:
#
#   repro     each program is built (emit, ccompile, dump-c) three times:
#               A  cold: an empty TEMP, every cache off (FIDES_NO_CACHE=1),
#                  working directory wa/, the environment in its order;
#               B  cold caches on: another empty TEMP, directory wb/, the
#                  environment in reverse order plus an unrelated variable;
#               C  warm: B's TEMP and function cache (B filled them),
#                  directory wc/, the environment sorted.
#             The input is given by an absolute path and the output as
#             `-o <name>` relative to the directory, so the argument words
#             are the same and only the directory, TEMP, the environment's
#             order and the caches' state differ. A, B and C must be
#             byte-identical.
#   switches  for each output-affecting switch (scripts/hidden-inputs.py
#             --switches: environment variables and flags), per program and
#             command:
#               W0 a build with the caches on, into w/ (twice: the second
#                  is warm), without the switch;
#               R  a cold reference build with the switch (FIDES_NO_CACHE=1,
#                  an empty TEMP), into r/;
#               W1 the build of W0 again, same directory, output, TEMP and
#                  caches, with the switch.
#             W1 must equal R: a cache that does not hold the switch
#             replays W0's artifact (STALE) or part of it (MIXED). When R
#             equals W0 the switch does not change this program's output
#             and the check says nothing (no-effect).
#
# Usage:
#   FID=release/fid.exe bash scripts/repro-check.sh [repro|switches|all] [--dry-run]
#   PROGS="hello test_generics"   programs (tests/bootstrap/<name>.fd or paths)
#   CMDS="emit ccompile dump-c"   commands to run
#   SWITCHES="env:FID_NAT_OFF flag:--size"   only these switches
#   OUT=<dir>                     work directory (default: a new temp dir)
#   KEEP_ENV=1                    keep inherited FID_*/FIDES_* variables
#   TIMEOUT=600                   seconds per build (when `timeout` exists)
#
# --dry-run prints every command it would run and compares nothing; it
# builds nothing. Each build is a real compile: run it on a quiet machine
# (AGENTS.md: the commit limit is the wall), not beside another big build.
# Exit status: 0 when nothing failed, 1 on a difference, a stale replay or a
# failed build.

set -u
cd "$(dirname "$0")/.." || exit 2
REPO_HOME=$(pwd -W 2>/dev/null || pwd)
ROOT=$(pwd)

MODE=all
DRY=0
for a in "$@"; do
    case "$a" in
        repro|switches|all) MODE=$a ;;
        --dry-run|-n) DRY=1 ;;
        -h|--help) sed -n '2,46p' "$0"; exit 0 ;;
        *) echo "repro-check: unknown argument $a" >&2; exit 2 ;;
    esac
done

FID="${FID:-release/fid.exe}"
case "$FID" in /*|?:/*|?:\\*) ;; *) FID="$ROOT/$FID" ;; esac
PROGS="${PROGS:-hello test_generics test_hashmap test_closure test_struct_eq test_vec_loop}"
CMDS="${CMDS:-emit ccompile dump-c}"
TIMEOUT="${TIMEOUT:-600}"
if [ -z "${OUT:-}" ]; then
    if [ "$DRY" = 1 ]; then OUT="${TMPDIR:-/tmp}/repro-check.dry"; else OUT=$(mktemp -d); fi
fi
EXE=""
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) EXE=".exe" ;; esac

fail=0
n_ok=0
n_fail=0
n_skip=0
n_noeff=0

say() { echo "$@"; }
bad() { say "FAIL $*"; fail=1; n_fail=$((n_fail + 1)); }

if [ "$DRY" = 0 ] && [ ! -f "$FID" ] && [ ! -f "$FID.exe" ]; then
    echo "repro-check: no compiler at $FID (set FID=)" >&2
    exit 2
fi
if [ "$DRY" = 0 ]; then mkdir -p "$OUT"; fi

prog_path() {
    # prog_path <name|path>: an absolute path of the program, "" if none
    local p="$1"
    case "$p" in *.fd) ;; *) p="tests/bootstrap/$p.fd" ;; esac
    case "$p" in /*|?:/*) ;; *) p="$ROOT/$p" ;; esac
    [ -f "$p" ] && echo "$p"
}

# --- the environment, in a chosen order --------------------------------------
# The inherited environment, minus the compiler's own switches (unless
# KEEP_ENV=1), so a switch set in the shell does not leak into every leg.
BASE_ENV=()
while IFS= read -r -d '' kv; do
    name="${kv%%=*}"
    case "$name" in
        ''|_|PWD|OLDPWD|SHLVL|TEMP|TMP|TMPDIR) continue ;;
        BASH_FUNC_*) continue ;;
    esac
    if [ "${KEEP_ENV:-0}" != 1 ]; then
        case "$name" in FID_*|FIDES_*) continue ;; esac
    fi
    BASE_ENV+=("$kv")
done < <(env -0)

ordered_env() {
    # ordered_env <normal|reverse|sorted>: BASE_ENV in that order, one per line
    local i
    case "$1" in
        reverse) for ((i = ${#BASE_ENV[@]} - 1; i >= 0; i--)); do printf '%s\0' "${BASE_ENV[$i]}"; done ;;
        sorted) printf '%s\0' "${BASE_ENV[@]}" | sort -z ;;
        *) printf '%s\0' "${BASE_ENV[@]}" ;;
    esac
}

# run_build <order> <dir> <temp> <log> <out-file> <name> <cmd> <prog> [VAR=val...] -- [flags...]
#   Runs `fid <cmd> <prog> [flags] -o <name>` (dump-c: stdout to <name>)
#   in <dir>, with TEMP/TMP/TMPDIR=<temp> and the environment in <order>
#   followed by the VAR=val words, and copies <dir>/<name> to <out-file>.
#   <name> is the same in every leg, so the argument words are too.
run_build() {
    local order="$1" dir="$2" tmp="$3" log="$4" outf="$5" name="$6" cmd="$7" prog="$8"
    shift 8
    local extra=()
    while [ $# -gt 0 ] && [ "$1" != "--" ]; do extra+=("$1"); shift; done
    [ $# -gt 0 ] && shift
    local flags=("$@")
    local argv=("$FID" "$cmd" "$prog" "${flags[@]}")
    if [ "$cmd" != "dump-c" ]; then argv+=("-o" "$name"); fi
    local tmo=()
    if [ "$DRY" = 0 ] && command -v timeout >/dev/null 2>&1; then tmo=(timeout "$TIMEOUT"); fi
    if [ "$DRY" = 1 ]; then
        local show="cd $dir && env -i <$order env> TEMP=$tmp TMP=$tmp TMPDIR=$tmp"
        local e
        for e in "${extra[@]}"; do show="$show $e"; done
        show="$show ${argv[*]}"
        if [ "$cmd" = "dump-c" ]; then show="$show > $name"; fi
        say "  \$ $show"
        return 0
    fi
    mkdir -p "$dir" "$tmp"
    local envs=()
    while IFS= read -r -d '' kv; do envs+=("$kv"); done < <(ordered_env "$order")
    # builds run outside the repository: FID_HOME tells fid where stdlib/ is
    # (fid looks for stdlib/core.fd under the working folder otherwise)
    envs+=("FID_HOME=$REPO_HOME" "TEMP=$tmp" "TMP=$tmp" "TMPDIR=$tmp" "${extra[@]}")
    local rc
    if [ "$cmd" = "dump-c" ]; then
        (cd "$dir" && "${tmo[@]}" env -i "${envs[@]}" "${argv[@]}" > "$name" 2> "$log")
        rc=$?
    else
        (cd "$dir" && "${tmo[@]}" env -i "${envs[@]}" "${argv[@]}" > "$log" 2>&1)
        rc=$?
        # a native build may write <name>.exe for -o <name>
        if [ ! -f "$dir/$name" ] && [ -f "$dir/$name.exe" ]; then cp "$dir/$name.exe" "$dir/$name"; fi
    fi
    rm -f "$outf"
    if [ -f "$dir/$name" ]; then cp "$dir/$name" "$outf"; fi
    return $rc
}

same() {
    # same <a> <b>: byte-identical (dry run: always)
    [ "$DRY" = 1 ] && return 0
    cmp -s "$1" "$2"
}

hash_of() {
    [ "$DRY" = 1 ] && { echo "-"; return; }
    sha256sum "$1" 2>/dev/null | cut -c1-16
}

# --- repro -------------------------------------------------------------------
repro_one() {
    local cmd="$1" prog="$2" label="$3"
    local d="$OUT/repro/$label/$cmd"
    local name="prog$EXE"
    [ "$cmd" = "dump-c" ] && name="prog.c"
    [ "$cmd" = "ccompile" ] && name="prog$EXE"
    say "-- repro $label $cmd"
    if [ "$DRY" = 0 ]; then rm -rf "$d"; mkdir -p "$d"; fi
    local ra rb rc
    run_build normal "$d/wa" "$d/ta" "$d/a.log" "$d/a.out" "$name" "$cmd" "$prog" FIDES_NO_CACHE=1 --
    ra=$?
    run_build reverse "$d/wb" "$d/tb" "$d/b.log" "$d/b.out" "$name" "$cmd" "$prog" \
        FID_IRCACHE=auto "FID_FNCACHE=$d/tb/fncache" FID_REPRO_NOISE=$$ --
    rb=$?
    run_build sorted "$d/wc" "$d/tb" "$d/c.log" "$d/c.out" "$name" "$cmd" "$prog" \
        FID_IRCACHE=auto "FID_FNCACHE=$d/tb/fncache" --
    rc=$?
    [ "$DRY" = 1 ] && { say "  (would compare a.out b.out c.out byte for byte)"; return; }
    if [ $ra -ne 0 ] || [ $rb -ne 0 ] || [ $rc -ne 0 ]; then
        bad "$label $cmd: a build failed (exit $ra/$rb/$rc; logs in $d)"
        return
    fi
    if same "$d/a.out" "$d/b.out" && same "$d/a.out" "$d/c.out"; then
        say "ok   $label $cmd: cold, other directory/TEMP/env order and warm caches byte-identical ($(hash_of "$d/a.out"))"
        n_ok=$((n_ok + 1))
    else
        local why=""
        same "$d/a.out" "$d/b.out" || why="$why cold-vs-other-dir/TEMP/env-order"
        same "$d/b.out" "$d/c.out" || why="$why cold-vs-warm-cache"
        bad "$label $cmd: outputs differ:$why ($(hash_of "$d/a.out") $(hash_of "$d/b.out") $(hash_of "$d/c.out")); $d"
        if command -v cmp >/dev/null 2>&1; then
            cmp "$d/a.out" "$d/b.out" 2>/dev/null | head -1 | sed 's/^/     /'
            cmp "$d/b.out" "$d/c.out" 2>/dev/null | head -1 | sed 's/^/     /'
        fi
    fi
}

# --- switches ----------------------------------------------------------------
# A value that changes output, per switch; "1" when not listed. SKIP:
# the switch needs a setup this check does not make (another C compiler,
# a library directory, a board, a fault that fails the build on purpose).
switch_value() {
    case "$1" in
        env:FID_IROPT_OFF) echo "inline,inline2,inlineclo" ;;
        env:FID_IROPT_ON) echo "all" ;;
        env:FID_NAT_OFF) echo "coalesce,split" ;;
        env:FID_NAT_ON) echo "greedy" ;;
        env:FID_PE_OFF) echo "ra" ;;
        env:FID_EGRAPH_OFF) echo "all" ;;
        env:FID_RULES_OFF) echo "all" ;;
        env:FID_INLINE2_LIMITS) echo "1,1,1,1" ;;
        env:FIDES_CC_OPT) echo "0" ;;
        env:FIDES_CFLAGS) echo "-DFID_REPRO_CHECK=1" ;;
        env:FID_DEBUG_PREFIX_MAP) echo "$ROOT=/src" ;;
        env:FID_HOST_ARCH) echo "aarch64" ;;
        env:FID_C_GC) echo "0" ;;
        env:FID_PE_PRUNE) echo "0" ;;
        env:SOURCE_DATE_EPOCH) echo "1700000000" ;;
        env:FID_SWITCH) echo "chain" ;;
        flag:--cpu) echo "x86-64-v3" ;;
        flag:--cc-opt) echo "0" ;;
        flag:--target) echo "x86_64-linux" ;;
        # another C compiler, the stdlib's location, directories to search
        env:CC|env:FID_HOME|env:FID_LIB_PATH|env:FID_NAT_LIBPATH|env:FID_INCLUDE|env:C_INCLUDE_PATH|env:INCLUDE) echo SKIP ;;
        # faults put in on purpose: the build is meant to fail or be wrong
        env:FID_NAT_MUTATE|env:FID_TV_INJECT|env:FID_TV_INJECT_IN|env:FID_TV_INJECT_KIND|env:FID_VERIFY_INJECT|env:FID_PE_TEST_UNPLACED|env:FID_C_DEF_DROP) echo SKIP ;;
        # files the build reads or writes beside it
        env:FID_LIBFACTS|env:FID_LIBFACTS_IN|env:FID_PDB_OUT|env:FID_MAC_ENTITLEMENTS) echo SKIP ;;
        # other targets than the program's default build
        env:FID_THUMB_BOARD|env:FID_THUMB_FLAT|env:FID_WASM_MIR|env:FID_WASM_SWITCH|env:FID_MAC_IDENTIFIER|env:FID_MAC_HARDENED) echo SKIP ;;
        # flags that need a value this check has none for, or make another
        # kind of artifact (an object, an image at an address, a library)
        flag:--fid-opt|flag:--panic|flag:--caps|flag:--entry|flag:--export|flag:--link|flag:--base|flag:--load|flag:--raw|flag:--arch|flag:--macho|flag:--coff|flag:--obj|flag:--lib|flag:--boot|flag:--uefi|flag:--bare|flag:--profile-use|flag:--no-pass|flag:--edition|flag:--max-mem|flag:--cpu-limit|flag:--allow-untranslated|flag:--stdlib|flag:--strict) echo SKIP ;;
        *) echo "1" ;;
    esac
}

# Which commands a switch's stages reach.
switch_cmds() {
    local stages="$1" out=""
    case ",$stages," in *,nat,*|*,pe,*|*,link,*|*,dbg,*|*,thumb,*|*,wasm,*) out="$out emit" ;; esac
    case ",$stages," in *,c,*|*,cc,*) out="$out ccompile" ;; esac
    case ",$stages," in *,parse,*|*,check,*|*,mono,*|*,lower,*|*,iropt,*|*,rules,*|*,egraph,*|*,tv,*) out="$out emit ccompile" ;; esac
    local c res=""
    for c in $CMDS; do
        case " $out " in *" $c "*) res="$res $c" ;; esac
        # dump-c follows ccompile's stages, without the C compiler
        if [ "$c" = dump-c ]; then
            case ",$stages," in *,c,*|*,parse,*|*,check,*|*,mono,*|*,lower,*|*,iropt,*) res="$res dump-c" ;; esac
        fi
    done
    echo $res
}

switch_one() {
    # switch_one <kind:name> <value> <cmd> <prog> <label>
    local sw="$1" val="$2" cmd="$3" prog="$4" label="$5"
    local kind="${sw%%:*}" name="${sw#*:}"
    local safe
    safe=$(echo "$name" | tr -c 'A-Za-z0-9_\n-' '_')
    local d="$OUT/switch/$safe/$label/$cmd"
    local oname="prog$EXE"
    [ "$cmd" = "dump-c" ] && oname="prog.c"
    local envw=() flagw=()
    if [ "$kind" = env ]; then
        envw=("$name=$val")
    else
        flagw=("$name")
        case "$val" in 1) ;; *) flagw+=("$val") ;; esac
    fi
    local cache_env=(FID_IRCACHE=auto "FID_FNCACHE=$d/tw/fncache")
    say "-- switch $sw=$val $label $cmd"
    if [ "$DRY" = 0 ]; then rm -rf "$d"; mkdir -p "$d"; fi
    local r0 r0b rr r1
    run_build normal "$d/w" "$d/tw" "$d/w0.log" "$d/w0.out" "$oname" "$cmd" "$prog" "${cache_env[@]}" --
    r0=$?
    run_build normal "$d/w" "$d/tw" "$d/w0b.log" "$d/w0b.out" "$oname" "$cmd" "$prog" "${cache_env[@]}" --
    r0b=$?
    run_build normal "$d/r" "$d/tr" "$d/r.log" "$d/r.out" "$oname" "$cmd" "$prog" FIDES_NO_CACHE=1 "${envw[@]}" -- "${flagw[@]}"
    rr=$?
    run_build normal "$d/w" "$d/tw" "$d/w1.log" "$d/w1.out" "$oname" "$cmd" "$prog" "${cache_env[@]}" "${envw[@]}" -- "${flagw[@]}"
    r1=$?
    [ "$DRY" = 1 ] && { say "  (would require w1.out == r.out; no-effect when r.out == w0.out)"; return; }
    if [ $r0 -ne 0 ] || [ $r0b -ne 0 ]; then
        bad "$sw $label $cmd: the build without the switch failed (exit $r0/$r0b; $d)"
        return
    fi
    if ! same "$d/w0.out" "$d/w0b.out"; then
        bad "$sw $label $cmd: the warm rebuild without the switch differs from the first build ($d)"
        return
    fi
    if [ $rr -ne 0 ]; then
        if [ $r1 -eq 0 ]; then
            bad "$sw $label $cmd: STALE: the cold build with the switch fails (exit $rr) but the cached build succeeds ($d)"
        else
            say "skip $sw $label $cmd: the switch makes the build fail (exit $rr, both legs)"
            n_skip=$((n_skip + 1))
        fi
        return
    fi
    if [ $r1 -ne 0 ]; then
        bad "$sw $label $cmd: the cached build with the switch fails (exit $r1), the cold one does not ($d)"
        return
    fi
    if same "$d/w1.out" "$d/r.out"; then
        if same "$d/r.out" "$d/w0.out"; then
            say "no-effect $sw $label $cmd (the switch does not change this output)"
            n_noeff=$((n_noeff + 1))
        else
            say "ok   $sw $label $cmd: rebuilt, equals the cold build with the switch"
            n_ok=$((n_ok + 1))
        fi
    elif same "$d/w1.out" "$d/w0.out"; then
        bad "$sw $label $cmd: STALE: the build with the switch replayed the artifact made without it ($d)"
    else
        bad "$sw $label $cmd: MIXED: the cached build with the switch equals neither the cold build with it nor the one without ($d)"
    fi
}

switch_list() {
    # lines "env NAME stages" / "flag NAME stages"
    if [ -n "${SWITCHES:-}" ]; then
        local s
        for s in $SWITCHES; do
            local k="${s%%:*}" n="${s#*:}" st
            st=$(python3 scripts/hidden-inputs.py --switches 2>/dev/null | awk -v k="$k" -v n="$n" '$1 == k && $2 == n {print $3}')
            echo "$k $n ${st:-parse,lower,iropt,nat,pe,c,cc}"
        done
        return
    fi
    local py=python3
    command -v "$py" >/dev/null 2>&1 || py=python
    "$py" scripts/hidden-inputs.py --switches
}

# --- main --------------------------------------------------------------------
say "repro-check: FID=$FID MODE=$MODE OUT=$OUT$([ "$DRY" = 1 ] && echo ' (dry run: nothing is built)')"
progs=()
for p in $PROGS; do
    pp=$(prog_path "$p")
    if [ -z "$pp" ]; then say "skip $p (no such program)"; continue; fi
    progs+=("$pp")
done
if [ ${#progs[@]} -eq 0 ]; then echo "repro-check: no programs" >&2; exit 2; fi

if [ "$MODE" = repro ] || [ "$MODE" = all ]; then
    for pp in "${progs[@]}"; do
        label=$(basename "$pp" .fd)
        for c in $CMDS; do repro_one "$c" "$pp" "$label"; done
    done
fi

if [ "$MODE" = switches ] || [ "$MODE" = all ]; then
    list=$(switch_list)
    if [ -z "$list" ]; then
        bad "no switch list (python3 scripts/hidden-inputs.py --switches failed)"
    fi
    # the switch legs build each program several times per switch: the
    # first program only, unless SWITCH_PROGS names more
    sprogs=("${progs[0]}")
    if [ -n "${SWITCH_PROGS:-}" ]; then
        sprogs=()
        for p in $SWITCH_PROGS; do pp=$(prog_path "$p"); [ -n "$pp" ] && sprogs+=("$pp"); done
    fi
    while read -r kind name stages; do
        [ -z "$kind" ] && continue
        sw="$kind:$name"
        val=$(switch_value "$sw")
        if [ "$val" = SKIP ]; then
            say "skip $sw (needs a setup this check does not make)"
            n_skip=$((n_skip + 1))
            continue
        fi
        cmds=$(switch_cmds "$stages")
        if [ -z "$cmds" ]; then
            say "skip $sw (stages $stages: none of CMDS=$CMDS)"
            n_skip=$((n_skip + 1))
            continue
        fi
        for pp in "${sprogs[@]}"; do
            label=$(basename "$pp" .fd)
            for c in $cmds; do switch_one "$sw" "$val" "$c" "$pp" "$label"; done
        done
    done <<< "$list"
fi

say "repro-check: $n_ok ok, $n_fail failed, $n_noeff no-effect, $n_skip skipped ($OUT)"
if [ "$DRY" = 1 ]; then
    say "repro-check: dry run, nothing was built or compared"
    exit 0
fi
exit $fail

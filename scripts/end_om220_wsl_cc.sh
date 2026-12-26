#!/usr/bin/env bash
# OM220: let a Windows fid running under WSL drive the Linux GCC.
# Windows paths in compiler arguments are converted; all other flags survive.
set -eu
args=()
for arg in "$@"; do
    case "$arg" in
        [A-Za-z]:[\\/]*)
            arg=$(wslpath -a "$arg")
            ;;
        /[a-z]/*)
            # Some Windows/MSYS launchers rewrite C:\... as /c/... .
            drive=${arg:1:1}
            arg=$(wslpath -a "${drive^^}:${arg:2}")
            ;;
    esac
    args+=("$arg")
done
exec gcc "${args[@]}"

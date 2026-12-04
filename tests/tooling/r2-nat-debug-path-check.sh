#!/bin/bash
# r2-nat-debug-path-check.sh — the test of miscompile-log entry R2 (VF12):
# the machine layer's Linux images do not carry the source path as given on
# the command line in their DWARF, so building the same program from two
# directories by an absolute path gives the same bytes
# (compiler/nat_enc.fd nat_dbg_written_path). It runs scripts/verify/repro.sh
# with ABSPATH=1 (the absolute path given) and HOSTSIM=1 on hello.fd for
# x86_64-linux, as the Dec 1 check of R2 did (CN18 named it as R2's test).
#
# Usage: FID=release/fid.exe bash tests/tooling/r2-nat-debug-path-check.sh
# Exit status 0 when every output repro.sh builds is reproducible.
set -u
cd "$(dirname "$0")/../.." || exit 1
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) FID="${FID:-release/fid.exe}" ;; *) FID="${FID:-release/fid}" ;; esac
export FID
ABSPATH=1 HOSTSIM=1 PAR= NAT_TARGETS=x86_64-linux bash scripts/verify/repro.sh tests/bootstrap/hello.fd

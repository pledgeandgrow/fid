#!/usr/bin/env bash
# Mach-O classic rebase opcodes: DO_REBASE_IMM_TIMES keeps its count in the
# opcode; only DO_REBASE_ULEB_TIMES reads a ULEB count after it.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${1:-${FID:-release/fid-dev}}
PY=${PY:-python3}
command -v "$PY" > /dev/null 2>&1 || PY=python

"$PY" - <<'PY'
from pathlib import Path

# Load the checker without running its command-line entry point.
source = Path("scripts/macho-check.py").read_text(encoding="utf-8")
source = source.removesuffix("sys.exit(main())\n")
ns = {"__name__": "macho_check_decoder_test"}
exec(compile(source, "scripts/macho-check.py", "exec"), ns)
c = ns["C"](bytes((0x53, 0x40, 0x60, 0x02, 0x00)))
c.rebases = []
c.rebase(0, 5)
want = [(0, 0), (0, 8), (0, 16), (0, 24), (0, 32)]
if c.rebases != want:
    raise SystemExit("FAIL: Python rebase decoder: %r != %r" % (c.rebases, want))
print("ok: Python immediate and ULEB rebase counts")
PY
py_rc=$?

if [ -x "$FID" ]; then
  "$FID" run tools/macho_check.fd --self-test
else
  echo "FAIL: no compiler at $FID"
  exit 1
fi
fd_rc=$?
[ "$py_rc" = 0 ] && [ "$fd_rc" = 0 ]

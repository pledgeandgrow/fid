#!/usr/bin/env bash
# XT24-XT27: actual callback/PDB writer units, package/CI wiring checks.
set -euo pipefail
cd "$(dirname "$0")/../.."
FID="${FID:-release/fid.exe}"
python3 - <<'PY'
from pathlib import Path
nat = Path('compiler/nat_ir.fd').read_text(encoding='utf-8')
obj = Path('compiler/nat_obj.fd').read_text(encoding='utf-8')
main = Path('compiler/main.fd').read_text(encoding='utf-8')
pdb = Path('compiler/pdb.fd').read_text(encoding='utf-8')
ci = Path('.github/workflows/main.yml').read_text(encoding='utf-8')
nsi = Path('installer/fides.nsi').read_text(encoding='utf-8')
checks = {
    'ARM64 C callbacks enabled': 'if !ng_on("cbadapt") || (g.win && !ng_x64(g))' not in nat,
    'ARM64 PE DWARF enabled': '(ng_x64(&g) || ng_a64(&g)) && ng_dbg_win_dwarf()' in nat,
    'PE DWARF receives architecture': 'nat_pe_debug_arch(g.arch,' in nat,
    'driver enables ARM64 -g': 'if nat_win && (debug_mode || has_flag(n, start, "-g"))' in main,
    'DWARF builder receives architecture': 'nat_dwarf_build(arch, image, NAT_PE_CODE_VA' in obj,
    'PDB DBI machine from image': 'pdb_u16(&mut dbi, machine);' in pdb,
    'PDB ARM64 register translation': 'pub fn pdb_cv_reg_arch(machine: i64, r: i64)' in pdb,
    'CI emits and executes native ARM64': 'hello-arm64.exe' in ci and 'ARM64 PE writer and runtime smoke' in ci,
    'CI target-built fid runs run/check/emit': 'Native ARM64 fid acceptance (XT26)' in ci and './build/xt26/fid-arm64.exe check tests/bootstrap/hello.fd' in ci and './build/xt26/fid-arm64.exe emit tests/bootstrap/hello.fd --target aarch64-windows' in ci,
    'ARM64 installer variant': '!ifdef ARM64' in nsi and 'Fid-Setup-ARM64-${VERSION}.exe' in nsi,
}
for name, ok in checks.items():
    print(('ok ' if ok else 'FAIL ') + name)
if not all(checks.values()):
    raise SystemExit(1)
PY
mkdir -p build/xt24
"$FID" run tests/nattools/xt24_windows_arm64_unit.fd
python3 tests/nattools/xt24_pdb_parse.py
printf '%s\n' 'SOURCE/UNIT ONLY: NOT a compiler rebuild, WinDbg session, or Windows ARM64 run.'

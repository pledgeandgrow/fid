#!/usr/bin/env bash
# XT15-XT27: focused source wiring and writer-unit checks only.
set -euo pipefail
cd "$(dirname "$0")/../.."
FID="${FID:-release/fid.exe}"
python3 - <<'PY'
from pathlib import Path
main = Path('compiler/main.fd').read_text(encoding='utf-8')
nat = Path('compiler/nat_ir.fd').read_text(encoding='utf-8')
obj = Path('compiler/nat_obj.fd').read_text(encoding='utf-8')
win = Path('stdlib/linux_runtime/win.fd').read_text(encoding='utf-8')
checks = {
    'old ARM64 rejection removed': 'aarch64_windows_error' not in main,
    'x64 default stays pe_ir': 'var nat_win: bool = ((cross_windows && cross_target_arch(target) == "aarch64")' in main,
    'ARM64 target selects nat_arch': 'target_uefi || (cross_windows && cross_target_arch(target) == "aarch64")' in main,
    'all emit-ir PE calls select arch': main.count('nat_generate_pe_arch(') == 3 and 'nat_generate_pe(m)' not in main,
    'architecture PE generator': 'pub fn nat_generate_pe_arch(module: IrModule, arch: i64)' in nat,
    'x64-only pdata/xdata': 'if ng_on("unwind") && ng_x64(&g)' in nat,
    'architecture PE DWARF': 'ng_on("debug") && (ng_x64(&g) || ng_a64(&g)) && ng_dbg_win_dwarf()' in nat,
    'architecture ASLR image': 'nat_pe_aslr_arch(g.arch,' in nat,
    'architecture fixed image': 'nat_pe_arch(g.arch,' in nat,
    'ARM64 import stub wired': 'nat_pe_arm64_stub(&mut g.e' in nat,
    'ARM64 primitives wired': 'ng_gen_primitives_win_a64(g);' in nat,
    'Linux clone excluded on Windows': 'if !g.mac && !g.win {' in nat,
    'ARM64 PE machine': 'return 0xAA64;' in obj,
    'packed unwind rejects noncanonical': 'callers must then emit full .xdata' in obj,
    'ARM64 stat layout': 'pe_win_st32(st + 20, 1);' in win and 'mode_at = 16;' in win,
    'ARM64 profiler context': 'pe_win_st32(ctx + 48, 4194307);' in win and 'pe_ld(ctx + 264)' in win,
}
for name, ok in checks.items():
    print(('ok ' if ok else 'FAIL ') + name)
if not all(checks.values()):
    raise SystemExit(1)

# A lightweight delimiter pass catches truncated local edits without
# claiming to type-check the self-hosted compiler.
for name in ('compiler/main.fd', 'compiler/nat_ir.fd', 'compiler/nat_obj.fd', 'stdlib/linux_runtime/win.fd'):
    text = Path(name).read_text(encoding='utf-8')
    stack = []
    pairs = {')': '(', ']': '[', '}': '{'}
    i = 0
    string = False
    line_comment = False
    block_comment = 0
    while i < len(text):
        c = text[i]
        n = text[i + 1] if i + 1 < len(text) else ''
        if line_comment:
            if c == '\n': line_comment = False
        elif block_comment:
            if c == '/' and n == '*': block_comment += 1; i += 1
            elif c == '*' and n == '/': block_comment -= 1; i += 1
        elif string:
            if c == '\\': i += 1
            elif c == '"': string = False
        elif c == '/' and n == '/': line_comment = True; i += 1
        elif c == '/' and n == '*': block_comment = 1; i += 1
        elif c == '"': string = True
        elif c in '([{': stack.append(c)
        elif c in ')]}':
            if not stack or stack.pop() != pairs[c]:
                raise SystemExit(f'FAIL delimiter balance: {name}')
        i += 1
    if stack or string or block_comment:
        raise SystemExit(f'FAIL unterminated construct: {name}')
    print('ok delimiters ' + name)
PY
"$FID" run tests/nattools/xt15_windows_arm64_unit.fd
printf '%s\n' 'SOURCE/UNIT ONLY: NOT compiled, emitted, or run on Windows ARM64.'

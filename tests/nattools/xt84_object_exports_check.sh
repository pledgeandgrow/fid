#!/usr/bin/env bash
# Target roadmap XT84: source-only checks for native-object C exports.
# release/fid.exe predates this implementation. This script deliberately does
# not claim that the edited compiler parses, type-checks or emits an object.
set -u
cd "$(dirname "$0")/../.." || exit 1
PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
"$PY" - <<'PY'
from pathlib import Path
import sys

main = Path("compiler/main.fd").read_text(encoding="utf-8")
ir = Path("compiler/nat_ir.fd").read_text(encoding="utf-8")
obj = Path("compiler/nat_obj.fd").read_text(encoding="utf-8")
failures = []


def function(text, name):
    marker = "fn " + name + "("
    start = text.find(marker)
    if start < 0:
        failures.append("missing function " + name)
        return ""
    brace = text.find("{", start + len(marker))
    depth = 0
    for at in range(brace, len(text)):
        if text[at] == "{":
            depth += 1
        elif text[at] == "}":
            depth -= 1
            if depth == 0:
                return text[start:at + 1]
    failures.append("unterminated function " + name)
    return ""


def need(label, text, token):
    if token not in text:
        failures.append(label + ": missing " + repr(token))


def reject(label, text, token):
    if token in text:
        failures.append(label + ": unexpected " + repr(token))


pin = function(ir, "nat_object_pin")
need("object pin", pin, "nat_pin_exports(module, str_split(g_ir_exports, \",\"));")
reject("object pin", pin, "pe_lib_init")
reject("object pin", pin, "main,")
need("driver", main, "if g_nat_shared || obj_mode {")
need("driver", main, "if g_nat_shared || (obj_mode && str_len(g_nat_export_names) > 0) {")
need("driver", main, "nat_object_pin(&mut nat_mod);")

exports = function(ir, "ng_export_roots")
need("export collector", exports, "fn ng_export_roots(g: &mut NatGen, module: &IrModule, mode: str, require_one: bool) -> str")
need("export collector", exports, "var l: i64 = ng_shared_adapter(g, module, fname);")
need("export collector", exports, "g_ng_sh_names.push(sym);")
need("export collector", exports, "g_ng_sh_labels.push(l);")
need("export collector", exports, "if require_one && g_ng_sh_names.len() == 0 {")
reject("export collector", exports, "NatEnc_place(&mut g.e, 0);")
reject("export collector", exports, "g_ng_sh_init.push")

object_roots = function(ir, "ng_object_roots")
need("object roots", object_roots, "if lib_mode {")
need("object roots", object_roots, "ng_lib_roots(g, module);")
need("object roots", object_roots, "g_ng_sh_names = Vec::new();")
need("object roots", object_roots, "g_ng_sh_labels = Vec::new();")
need("object roots", object_roots, "g_ng_sh_init = Vec::new();")
need("object roots", object_roots, 'return ng_export_roots(g, module, "--obj", false);')
reject("object roots", object_roots, "ng_shared_roots")
reject("object roots", object_roots, "ng_trap")

shared_roots = function(ir, "ng_shared_roots")
need("shared roots", shared_roots, 'ng_export_roots(g, module, "--shared", true)')
need("shared roots", shared_roots, 'ng_shared_adapter(g, module, "pe_lib_init")')
need("shared roots", shared_roots, 'ng_shared_adapter(g, module, "main")')
need("shared roots", shared_roots, "if !lib_mode {")

handoff = function(ir, "ng_object_export_symbols")
need("symbol handoff", handoff, "g_nat_obj_exports = Vec::new();")
need("symbol handoff", handoff, "g_nat_obj_export_offs = Vec::new();")
need("symbol handoff", handoff, "g_nat_obj_exports.push(g_ng_sh_names.get(i));")
need("symbol handoff", handoff, "NatEnc_label_offset(&g.e, g_ng_sh_labels.get(i))")

emit = function(ir, "nat_emit_object")
need("object cleanup", emit, "g_nat_object = true;")
need("object cleanup", emit, "g_nat_object = false;")
if emit.count("g_nat_obj_exports = Vec::new();") != 2 or emit.count("g_nat_obj_export_offs = Vec::new();") != 2:
    failures.append("object cleanup: export handoff must be cleared on entry and exit")

image = function(ir, "nat_generate_image1")
resolve = image.find("var err: str = NatEnc_resolve(&mut g.e);")
handoff_at = image.find("ng_object_export_symbols(&g);")
writers = [image.find(token) for token in (
    "nat_coff_object(&g.e", "nat_macho_object(arch, &g.e",
    "nat_elf_object(arch, g.e.code",
)]
if resolve < 0 or handoff_at < resolve or any(at < handoff_at for at in writers):
    failures.append("image: export offsets must be captured after resolve and before all three writers")
need("image", image, "} else if g_nat_object {")
need("image", image, "ng_object_roots(&mut g, &module, lib_mode);")

# All three object formats already consume the handoff. Keep this check here
# so a future writer change cannot silently drop C exports again.
if obj.count("nat_obj_export_syms(1)") != 3:
    failures.append("nat_obj: expected ELF, COFF and Mach-O to call nat_obj_export_syms(1) exactly once each")

if failures:
    print("xt84_object_exports_check: SOURCE CHECKS FAILED", file=sys.stderr)
    for failure in failures:
        print("  " + failure, file=sys.stderr)
    print("No current compiler or native object was built.", file=sys.stderr)
    sys.exit(1)
print("ok driver keeps @export/--export functions with C signatures")
print("ok object roots add C adapters without shared-library initialization")
print("ok resolved adapter offsets reach ELF, COFF and Mach-O writers; handoff is cleared")
print("xt84_object_exports_check: source checks passed; NOT compiled or emitted with the edited compiler")
PY

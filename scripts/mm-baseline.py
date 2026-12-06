#!/usr/bin/env python3
"""MM31/MM51/MM61 measurement baseline harness.

    python3 scripts/mm-baseline.py --quick
    python3 scripts/mm-baseline.py --full --fid release/stage0/fid.exe \
        --write build/mm-baseline-report.md

The harness writes generated programs, cache artifacts, executables and logs
under build/mm-baseline (or --out). It never edits compiler or test sources.
On Windows the memory column is peak commit charge (PeakPagefileUsage), not
working set and not the process's private bytes at one instant; elsewhere it
is ru_maxrss. This distinction is part of the baseline.

--quick is the default smoke mode: a 10k-line generated program and no
compiler-sized front-end runs. --full uses a 100k-line generated program and
adds `check` (cold and warm), plain `dump-c` of compiler/main.fd, and an
opt-in lowered-IR serialization probe; --skip-compiler-serialization omits
that second dump-c run.
"""
import argparse
import datetime as dt
import glob
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
CACHE_VARS = [
    "FID_ASTCACHE", "FID_IMPCACHE", "FID_IMPCACHE_DIR",
    "FID_IRCACHE", "FID_IRCACHE_STATS",
    "FID_IROCACHE", "FID_IROCACHE_STATS", "FID_IROCACHE_VERIFY",
    "FID_FNCACHE", "FID_PE_FNCACHE_STATS", "FIDES_NO_CACHE",
]


def qpath(path):
    """Absolute path in the slash form both Windows and MSYS tools accept."""
    return str(Path(path).resolve()).replace("\\", "/")


def relpath(path):
    return os.path.relpath(str(path), str(ROOT)).replace("\\", "/")


def read_text(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def load_peakmem():
    sys.path.insert(0, str(ROOT / "bench"))
    import peakmem  # bench/peakmem.py; no side effects outside its main guard
    return peakmem


def measure(cmd, log_path, env, stdout_path=None):
    """Run cmd, capture output, wall time and peak memory."""
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    peakmem = load_peakmem()
    start = time.perf_counter()
    with open(log_path, "wb") as log:
        outf = None
        try:
            if stdout_path is None:
                stdout = log
            else:
                outf = open(stdout_path, "wb")
                stdout = outf
            p = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=stdout, stderr=log)
            if os.name == "nt":
                rc = p.wait()
                peak_kb = peakmem.peak_kb_windows(p._handle, True)
            else:
                _, st, ru = os.wait4(p.pid, 0)
                p.returncode = 0
                rc = os.waitstatus_to_exitcode(st)
                peak_kb = ru.ru_maxrss // 1024 if sys.platform == "darwin" else ru.ru_maxrss
        finally:
            if outf is not None:
                outf.close()
    ms = (time.perf_counter() - start) * 1000.0
    return rc, ms, peak_kb


def base_env(extra=None):
    env = os.environ.copy()
    for name in CACHE_VARS:
        env.pop(name, None)
    env["FID_HOME"] = qpath(ROOT)
    if extra:
        env.update(extra)
    return env


def unlink_if_exists(path):
    try:
        Path(path).unlink()
    except FileNotFoundError:
        pass


def file_size(path):
    try:
        return Path(path).stat().st_size
    except OSError:
        return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_cache_bytes(path):
    total = 0
    count = 0
    for name in glob.glob(str(Path(path) / "fid-imp-*.bin")):
        total += file_size(name) or 0
        count += 1
    return count, total


def artifact_specs(out, tag):
    out = Path(out)
    return [
        ("ast", "AST artifact", out / f"{tag}-ast.bin", "file"),
        ("ir", "lowered-IR cache", out / f"{tag}-ir.bin", "file"),
        ("iro", "iropt memo", out / f"{tag}-iro.bin", "file"),
        ("pefc", "pe_ir function cache", out / f"{tag}-fncache.pe", "file"),
        ("imp", "import-cache artifacts", out / f"{tag}-imp", "impdir"),
    ]


def reset_artifacts(specs):
    for _key, _label, path, kind in specs:
        if kind == "impdir":
            Path(path).mkdir(parents=True, exist_ok=True)
            for old in glob.glob(str(Path(path) / "fid-imp-*.bin")):
                unlink_if_exists(old)
        else:
            unlink_if_exists(path)


def snapshot_artifacts(specs):
    snap = {}
    for key, label, path, kind in specs:
        if kind == "impdir":
            count, total = dir_cache_bytes(path)
            snap[key] = {"label": label, "path": path, "kind": kind,
                         "count": count, "bytes": total}
        else:
            snap[key] = {"label": label, "path": path, "kind": kind,
                         "count": 1 if file_size(path) is not None else 0,
                         "bytes": file_size(path)}
    return snap


def cache_env_for(out, tag, ir_cache=True):
    out = Path(out)
    imp = out / f"{tag}-imp"
    imp.mkdir(parents=True, exist_ok=True)
    env = {
        "FID_ASTCACHE": qpath(out / f"{tag}-ast.bin"),
        "FID_IMPCACHE_DIR": qpath(imp),
        "FID_IROCACHE": qpath(out / f"{tag}-iro.bin"),
        "FID_IROCACHE_STATS": "1",
        "FID_FNCACHE": qpath(out / f"{tag}-fncache"),
        "FID_PE_FNCACHE_STATS": "1",
    }
    if ir_cache:
        env["FID_IRCACHE"] = qpath(out / f"{tag}-ir.bin")
        env["FID_IRCACHE_STATS"] = "1"
    else:
        env["FID_IRCACHE"] = "off"
    return env


def prepare_output(path):
    unlink_if_exists(path)
    unlink_if_exists(str(path) + ".fides-stamp")


def log_text(path):
    try:
        return Path(path).read_bytes().decode("utf-8", errors="replace").replace("\r", "")
    except OSError:
        return ""


def first_line(text, prefix):
    for line in text.splitlines():
        if line.startswith(prefix):
            return line
    return ""


def selected_lines(text):
    prefixes = [
        "import cache:", "[build] import cache:", "[ircache]", "[irocache] ",
        "[pe] fncache:", "[build] pe88:", "[time] front end:", "[time] lower:",
        "[time] iropt:", "[time] native code:", "[time] C generation:",
        "[time] total:",
    ]
    out = []
    used = set()
    for prefix in prefixes:
        line = first_line(text, prefix)
        if line and line not in used:
            out.append(line)
            used.add(line)
    return out


def time_total_ms(text):
    line = first_line(text, "[time] total:")
    m = re.search(r":\s*([0-9]+)\s*ms", line)
    return int(m.group(1)) if m else None


def hit_miss(text, prefix):
    line = first_line(text, prefix)
    m = re.search(r"([0-9]+)\s+hits,\s*([0-9]+)\s+misses", line)
    return (int(m.group(1)), int(m.group(2))) if m else None


def hit_count(text, prefix):
    line = first_line(text, prefix)
    m = re.search(r"([0-9]+)\s+hits", line)
    return int(m.group(1)) if m else None


class Case:
    def __init__(self, name, purpose, cmd, rc, wall_ms, peak_kb, log_path,
                 stdout_path=None, artifact_snapshot=None):
        self.name = name
        self.purpose = purpose
        self.cmd = cmd
        self.rc = rc
        self.wall_ms = wall_ms
        self.peak_kb = peak_kb
        self.log_path = Path(log_path)
        self.stdout_path = Path(stdout_path) if stdout_path else None
        self.artifact_snapshot = artifact_snapshot or {}
        self.text = log_text(self.log_path)
        self.lines = selected_lines(self.text)
        self.time_total = time_total_ms(self.text)

    @property
    def peak_mb(self):
        return self.peak_kb / 1024.0 if self.peak_kb >= 0 else None


def run_case(out, fid, name, purpose, args, env_extra, specs=None, stdout_name=None):
    log_path = Path(out) / "logs" / f"{name}.log"
    stdout_path = Path(out) / "logs" / stdout_name if stdout_name else None
    cmd = [qpath(fid)] + args
    rc, wall, peak = measure(cmd, log_path, base_env(env_extra), stdout_path)
    snap = snapshot_artifacts(specs) if specs else {}
    return Case(name, purpose, cmd, rc, wall, peak, log_path, stdout_path, snap)


def run_generator(lines, gen_dir, touch=False):
    cmd = [sys.executable, str(ROOT / "bench" / "gen_lines.py")]
    if touch:
        cmd += ["--touch", str(gen_dir)]
    else:
        cmd += [str(lines), str(gen_dir)]
    subprocess.run(cmd, cwd=str(ROOT), check=True, stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT, text=True)


def source_arg(path):
    return relpath(path) if Path(path).is_absolute() else str(path).replace("\\", "/")


def collect_static():
    def line_of(rel, needle):
        path = ROOT / rel
        for n, line in enumerate(read_text(path).splitlines(), 1):
            if needle in line:
                return n
        return None

    def usage(token):
        count = 0
        files = 0
        for path in sorted((ROOT / "compiler").glob("*.fd")):
            n = read_text(path).count(token)
            if n:
                files += 1
                count += n
        return files, count

    keys = {
        "IrFunction": ("compiler/ir.fd", "pub struct IrFunction"),
        "inst_at field": ("compiler/ir.fd", "pub inst_at: Vec<i64>"),
        "IrModule": ("compiler/ir.fd", "pub struct IrModule"),
        "fn_index field": ("compiler/ir.fd", "pub fn_index: i64"),
        "str_index field": ("compiler/ir.fd", "pub str_index: i64"),
        "IrModule_fn_pos": ("compiler/ir.fd", "pub fn IrModule_fn_pos"),
        "ValueIdMeta": ("compiler/ir.fd", "pub struct ValueIdMeta"),
        "ValueIdInst": ("compiler/ir.fd", "pub struct ValueIdInst"),
        "IrFunction_get_meta": ("compiler/ir.fd", "pub fn IrFunction_get_meta"),
        "ast_ser_program": ("compiler/ast_ser.fd", "pub fn ast_ser_program"),
        "astcache_save": ("compiler/compiler.fd", "fn astcache_save"),
        "imp_load": ("compiler/compiler.fd", "fn imp_load"),
        "imp_save": ("compiler/compiler.fd", "fn imp_save"),
        "iw_irfunc": ("compiler/ir_ser.fd", "pub fn iw_irfunc"),
        "ir_irfunc": ("compiler/ir_ser.fd", "pub fn ir_irfunc"),
        "IR_FILE_VERSION": ("compiler/ir_ser.fd", "pub const IR_FILE_VERSION"),
        "IMC_VERSION": ("compiler/ir_ser.fd", "const IMC_VERSION"),
        "imc_finish": ("compiler/ir_ser.fd", "pub fn imc_finish"),
        "inc_up_to_date": ("compiler/inc.fd", "pub fn inc_up_to_date"),
        "inc_stamp_commit": ("compiler/inc.fd", "pub fn inc_stamp_commit"),
        "pe_fc_base_path": ("compiler/pe_ir.fd", "fn pe_fc_base_path"),
        "peir_fc_key": ("compiler/pe_ir.fd", "fn peir_fc_key"),
        "PeirGen_fc_salt": ("compiler/pe_ir.fd", "fn PeirGen_fc_salt"),
        "PEFC_VERSION": ("compiler/pe_ir.fd", "const PEFC_VERSION"),
    }
    lines = {name: (rel, line_of(rel, needle)) for name, (rel, needle) in keys.items()}
    tokens = [
        "inst_at", "IrModule_fn_pos", "str_index", "global_index", "effects_index",
        "aw_program", "ar_program", "iw_irfunc", "ir_irfunc", "inc_up_to_date",
        "peir_fc_key", "imc_finish",
    ]
    uses = {token: usage(token) for token in tokens}
    compiler_files = sorted((ROOT / "compiler").glob("*.fd"))
    compiler_lines = sum(len(read_text(p).splitlines()) for p in compiler_files)
    compiler_bytes = sum(p.stat().st_size for p in compiler_files)
    return {"lines": lines, "uses": uses, "compiler_files": len(compiler_files),
            "compiler_lines": compiler_lines, "compiler_bytes": compiler_bytes}


def git_value(args):
    try:
        r = subprocess.run(["git"] + args, cwd=str(ROOT), check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           text=True)
        return r.stdout.strip()
    except Exception:
        return "unknown"


def fid_version(fid):
    try:
        r = subprocess.run([qpath(fid), "version"], cwd=str(ROOT),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=10)
        return " / ".join(r.stdout.replace("\r", "").strip().splitlines()[:2])
    except Exception as e:
        return f"unavailable: {e}"


def mb(kb):
    if kb is None or kb < 0:
        return "n/a"
    return f"{kb / 1024.0:,.1f}"


def fmt_bytes(n):
    if n is None:
        return "absent"
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):,.2f} MiB"
    if n >= 1024:
        return f"{n / 1024:,.1f} KiB"
    return f"{n} B"


def link(rel, line=None):
    target = "../../" + rel
    if line:
        target += f"#L{line}"
    return f"[{rel}:{line}]({target})" if line else f"[{rel}]({target})"


def markdown_report(cases, artifacts, static, fid, args, extra):
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    head = git_value(["rev-parse", "--short=10", "HEAD"])
    dirty = git_value(["status", "--porcelain"])
    dirty_count = 0 if dirty in ("", "unknown") else len(dirty.splitlines())
    os_name = "Windows peak commit charge" if os.name == "nt" else "peak resident set (ru_maxrss)"
    out = []
    out.append("# Memory-maturity baseline: MM31, MM51 and MM61")
    out.append("")
    mode = "--full" if args.full else "--quick"
    command = (f"python3 scripts/mm-baseline.py {mode} --fid {relpath(Path(fid).resolve())} "
               f"--lines {args.lines}")
    if args.skip_compiler:
        command += " --skip-compiler"
    if args.skip_compiler_serialization:
        command += " --skip-compiler-serialization"
    if args.write:
        command += f" --write {args.write}"
    out.append(f"Generated by `{command}` on {now}.")
    out.append(f"Source tree HEAD `{head}` ({dirty_count} uncommitted path(s) when measured).")
    out.append(f"Compiler: `{relpath(Path(fid).resolve())}`; `{fid_version(fid)}`.")
    try:
        out.append(f"Compiler SHA256: `{sha256_file(fid)}`.")
    except OSError:
        pass
    gen_source = extra.get("gen_source") if extra else None
    if gen_source:
        out.append(f"Generated input: {args.lines:,} requested lines; `prog.fd` has "
                   f"{gen_source['lines']:,} lines and {gen_source['bytes']:,} bytes. Memory is **{os_name}**; ")
    else:
        out.append(f"Generated input: {args.lines:,} requested lines. Memory is **{os_name}**; ")
    out.append("the Windows number is what the commit limit is charged, not working-set bytes.")
    out.append(f"Compiler source inventory: {static['compiler_files']} `compiler/*.fd` files, "
               f"{static['compiler_lines']:,} lines, {static['compiler_bytes']:,} bytes.")
    out.append("")
    out.append("This is a baseline, not a claim that the later MM32-MM70 mechanisms exist.")
    out.append("It separates three things the copied track-level roadmap text had conflated:")
    out.append("what representation exists now, what it costs, and what ownership/lifetime rules")
    out.append("the current caches and indexes already have.")
    out.append("")

    out.append("## Run results")
    out.append("")
    out.append("| Case | Purpose | rc | wall ms | `[time] total` ms | peak memory MiB | stdout bytes |")
    out.append("|------|---------|---:|--------:|------------------:|----------------:|-------------:|")
    for c in cases:
        total = str(c.time_total) if c.time_total is not None else "-"
        stdout_bytes = fmt_bytes(file_size(c.stdout_path)) if c.stdout_path else "-"
        out.append(f"| `{c.name}` | {c.purpose} | {c.rc} | {c.wall_ms:,.1f} | {total} | {mb(c.peak_kb)} | {stdout_bytes} |")
    out.append("")
    out.append("Selected counter lines from the same runs:")
    out.append("")
    for c in cases:
        interesting = [x for x in c.lines if not x.startswith("[time]")]
        if interesting:
            out.append(f"- `{c.name}`: " + "; ".join(f"`{x}`" for x in interesting[:5]))
    out.append("")

    out.append("## Artifact sizes")
    out.append("")
    out.append("| Artifact | Files | Bytes | Path |")
    out.append("|----------|------:|------:|------|")
    for group, snap in artifacts:
        for key in ("ast", "imp", "ir", "iro", "pefc"):
            if key not in snap:
                continue
            a = snap[key]
            count = a["count"] if a["kind"] == "impdir" else (1 if a["bytes"] is not None else 0)
            out.append(f"| {group}: {a['label']} | {count} | {fmt_bytes(a['bytes'])} | `{relpath(a['path'])}` |")
    out.append("")

    out.append("## MM31 - compact numeric IR IDs")
    out.append("")
    out.append("Inventory of the current representation:")
    out.append("")
    irstruct = static["lines"]["IrFunction"]
    irat = static["lines"]["inst_at field"]
    mod = static["lines"]["IrModule"]
    fnpos = static["lines"]["IrModule_fn_pos"]
    out.append(f"- `IrFunction` owns `params`, `blocks`, `value_metas`, `insts` and `inst_at` ({link(*irat)}).")
    out.append("  Value ids and block ids are `i64` numbers. `inst_at` maps value id to position in")
    out.append("  `insts` plus one; zero means no instruction. Parameters have value ids without")
    out.append("  instruction entries, so id and vector index are deliberately not the same.")
    vmeta = static["lines"]["ValueIdMeta"]
    vinst = static["lines"]["ValueIdInst"]
    getmeta = static["lines"]["IrFunction_get_meta"]
    out.append(f"- The representation is compact in lookup shape, not width or storage: ids are 64-bit")
    out.append(f"  words, instructions are stored as `(id, inst)` pairs ({link(*vinst)}), metadata as")
    out.append(f"  `(id, meta)` pairs ({link(*vmeta)}), and metadata lookup falls back to a linear scan")
    out.append(f"  when the dense-position fast path does not hold ({link(*getmeta)}).")
    out.append(f"- `IrModule` owns the function, layout, string, extern, effects and global vectors ({link(*mod)}).")
    out.append("  `fn_index`, `str_index`, `struct_index`, `extern_index`, `effects_index` and")
    out.append("  `global_index` are lookup accelerators over those vectors, not a canonical")
    out.append("  numeric symbol representation. They are runtime hash-map handles stored as `i64`,")
    out.append("  lazily filled and rebuilt when stale.")
    out.append(f"- Function lookup goes through `IrModule_fn_pos` ({link(*fnpos)}), which validates that")
    out.append("  the cached position still contains the requested name before trusting it.")
    out.append("- String constants are interned per module through `str_index`; types and most")
    out.append("  function/symbol references are still names or recursive tree values. The IR")
    out.append("  serializer comments rely on this: instructions reference functions, strings and")
    out.append("  globals by name, so replayed functions need no relocation fixups.")
    out.append("")
    out.append("Usage counts in `compiler/*.fd` (occurrences / files):")
    out.append("")
    out.append("| Token | Occurrences | Files |")
    out.append("|-------|------------:|------:|")
    for token in ("inst_at", "IrModule_fn_pos", "str_index", "global_index", "effects_index"):
        files, count = static["uses"][token]
        out.append(f"| `{token}` | {count} | {files} |")
    out.append("")
    out.append("Cost baseline: the relevant rows are the large-input `check`, `dump-c` and `emit`")
    out.append("runs in the table above. No separate compact-ID experiment is reported; these are")
    out.append("costs of the current mixed representation (numeric values/blocks, name-keyed module")
    out.append("tables, recursive types).")
    out.append("")

    out.append("## MM51 - serialization boundaries")
    out.append("")
    asp = static["lines"]["ast_ser_program"]
    acs = static["lines"]["astcache_save"]
    iml = static["lines"]["imp_load"]
    irw = static["lines"]["iw_irfunc"]
    irv = static["lines"]["IR_FILE_VERSION"]
    imcv = static["lines"]["IMC_VERSION"]
    pefv = static["lines"]["PEFC_VERSION"]
    out.append(f"- AST codec: {link(*asp)} writes integer magic `4473414` and Program payload version 4.")
    out.append("  The file header still says `FIDA`, but the little-endian integer's first bytes are")
    out.append("  `46 42 44` (`FBD`); the import artifact's `4473417` starts `IBD`. This naming drift")
    out.append("  is itself a schema-documentation gap for MM52+.")
    out.append(f"  The checked-library artifact around it ({link(*acs)}) is outer version 5, carries the")
    out.append("  library hash, compiler hash and a `same` bit, and stores core once when nothing is")
    out.append("  merged. Import artifacts are version 1, keyed by module text, parser-visible names,")
    out.append(f"  edition and compiler hash ({link(*iml)}), and are written through a temporary file plus rename.")
    out.append(f"- Lowered IR functions serialize through `iw_irfunc`/`ir_irfunc` ({link(*irw)}).")
    out.append(f"  The standalone IR file format is version 4 ({link(*irv)}); the iropt memo is version 2")
    out.append(f"  ({link(*imcv)}); the pe_ir function cache is version 1 ({link(*pefv)}).")
    out.append("- The byte codec is owned memory in both directions: writers build a byte vector and")
    out.append("  readers decode into new owned AST/IR values. Readers bounds-check lengths and set")
    out.append("  `ok=false` on truncation; callers fall back to source or recompile rather than")
    out.append("  treating a damaged cache as authoritative.")
    out.append("- There is no lazy loading boundary yet: a hit decodes a whole artifact before use,")
    out.append("  and provenance is hash/key based rather than a typed interface schema with")
    out.append("  dependency edges. That is the main MM52+ design gap.")
    out.append("")
    out.append("Measured artifact sizes and cold/warm costs are in the tables above. The import-cache")
    out.append("rows count every `fid-imp-*.bin` file in the test cache directory.")
    caseidx = extra.get("case_index", {})
    cdump = caseidx.get("compiler_dump_c")
    cser = caseidx.get("compiler_dump_c_ircache")
    if cdump and cser:
        ir_bytes = None
        if "ir" in cser.artifact_snapshot:
            ir_bytes = cser.artifact_snapshot["ir"]["bytes"]
        out.append(f"- Compiler-scale serialization probe: plain `dump-c` wall {cdump.wall_ms:,.1f} ms /")
        out.append(f"  peak {mb(cdump.peak_kb)} MiB; with `FID_IRCACHE` wall {cser.wall_ms:,.1f} ms /")
        out.append(f"  peak {mb(cser.peak_kb)} MiB and a {fmt_bytes(ir_bytes)} lowered-IR artifact.")
        out.append("  The difference is the serialization boundary's whole-artifact memory cost, not")
        out.append("  normal compiler memory use.")
    out.append("")

    out.append("## MM61 - incremental function-level compilation")
    out.append("")
    incup = static["lines"]["inc_up_to_date"]
    incc = static["lines"]["inc_stamp_commit"]
    pekey = static["lines"]["peir_fc_key"]
    pesalt = static["lines"]["PeirGen_fc_salt"]
    imcf = static["lines"]["imc_finish"]
    out.append(f"- Whole-output stamps are content/dependency based ({link(*incup)}, {link(*incc)}).")
    out.append("  A no-op emit exits before the front end; this is the sub-second floor in the table.")
    out.append(f"- pe_ir function cache keys are serialized post-mid-end IR under a salt ({link(*pekey)}).")
    out.append(f"  The salt includes the compiler hash, backend switches, layouts, globals, externs,")
    out.append(f"  runtime overrides and relevant function-name sets ({link(*pesalt)}). A hit copies")
    out.append("  code bytes into the current layout and re-registers relocations, so linking remains")
    out.append("  per-build even when code generation is reused.")
    out.append(f"- The iropt memo writes used/new entries first and drops unused old entries ({link(*imcf)}).")
    out.append("  Entries are bounded by count and bytes; damaged entries fail validation and are")
    out.append("  ignored. `fid serve` additionally keeps lowered IR and native function code in")
    out.append("  memory for machine-layer builds; pe_ir's persistent function cache is the disk")
    out.append("  mechanism measured here.")
    out.append("- The generated-input incremental runs deliberately leave the lowered-IR cache off.")
    out.append("  That cache is opt-in because replaying lowered IR has measured near-cost parity with")
    out.append("  lowering. The hello rows measure the serialization caches together precisely so that")
    out.append("  interaction effects and their artifact sizes are visible rather than hidden.")
    idx = extra.get("case_index", {})
    hw = idx.get("hello_emit_warm")
    gw = idx.get("gen_warm")
    if hw and gw:
        hi_imc = hit_miss(hw.text, "[irocache] ")
        hi_pe = hit_miss(hw.text, "[pe] fncache:")
        gi_imc = hit_miss(gw.text, "[irocache] ")
        gi_pe = hit_miss(gw.text, "[pe] fncache:")
        hi_ir = hit_count(hw.text, "[ircache]")
        if hi_imc and hi_pe and gi_imc and gi_pe and hi_ir:
            out.append(f"- Observed cache interaction: warm hello had {hi_ir} lowered-IR hits but")
            out.append(f"  {hi_imc[1]} iropt-memo misses and {hi_pe[1]} pe_ir function-cache misses;")
            out.append(f"  the generated incremental warm run had {gi_imc[1]} and {gi_pe[1]} misses")
            out.append("  respectively. The contrast isolates a replay/key-stability interaction that")
            out.append("  MM52+ must either fix or explicitly reject as a supported cache combination.")
    out.append("")
    if "gen_edit" in extra.get("case_index", {}):
        cold = extra["case_index"].get("gen_cold")
        warm = extra["case_index"].get("gen_warm")
        edit = extra["case_index"].get("gen_edit")
        noop = extra["case_index"].get("gen_noop")
        if cold and warm and edit and noop:
            out.append("Derived ratios for the generated input:")
            out.append("")
            warm_ratio = warm.wall_ms / cold.wall_ms if cold.wall_ms else 0
            edit_ratio = edit.wall_ms / cold.wall_ms if cold.wall_ms else 0
            noop_ratio = noop.wall_ms / cold.wall_ms if cold.wall_ms else 0
            out.append(f"- warm identical source / cold wall time: {warm_ratio:.2f}x")
            out.append(f"- one-line edit / cold wall time: {edit_ratio:.2f}x")
            out.append(f"- no-op / cold wall time: {noop_ratio:.3f}x")
            out.append("")
    out.append("These are baseline costs of the current mechanisms, not proof of precise")
    out.append("dependency coverage or parallel cache safety. In particular, the synthetic input")
    out.append("is uniform and cache-friendly; compiler-shaped irregular input still needs the")
    out.append("later MM62-MM70 work.")
    out.append("")

    out.append("## Correctness and validation context")
    out.append("")
    out.append("- The harness itself only measures. The existing gates covering these mechanisms are")
    out.append("  `tests/tooling/cb1-impcache-check.sh`, `tests/tooling/fc91-ast-cache-roundtrip-check.sh`,")
    out.append("  `tests/tooling/ircache-check.sh`, `tests/tooling/irocache-check.sh` and the")
    out.append("  `tests/tooling/inc-*-check.sh` series.")
    if extra.get("exe_comparison"):
        out.append(f"- Identical-source cold/warm executable comparison: {extra['exe_comparison']}.")
    if extra.get("edit_output"):
        out.append(f"- One-line-edit executable output check: {extra['edit_output']}.")
    out.append("")
    out.append(f"Logs and artifacts are scratch files under `{relpath(args.out)}` and are not source of truth.")
    out.append("Regenerate this report with the command in the header rather than editing numbers by hand.")
    out.append("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fid", default="release/fid.exe" if os.name == "nt" else "release/fid")
    ap.add_argument("--out", default="build/mm-baseline")
    ap.add_argument("--write")
    ap.add_argument("--quick", action="store_true", help="10k-line generated input, no compiler-sized runs (default)")
    ap.add_argument("--full", action="store_true", help="100k-line generated input plus compiler/main.fd check/dump-c")
    ap.add_argument("--lines", type=int, default=None)
    ap.add_argument("--skip-compiler", action="store_true")
    ap.add_argument("--skip-compiler-serialization", action="store_true")
    args = ap.parse_args()
    if args.full:
        args.quick = False
    if args.lines is None:
        args.lines = 100000 if args.full else 10000

    fid = Path(args.fid)
    if not fid.is_absolute():
        fid = ROOT / fid
    if not fid.exists():
        raise SystemExit(f"fid not found: {fid}")
    out = ROOT / args.out if not Path(args.out).is_absolute() else Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)

    cases = []
    artifact_groups = []
    edit_output = ""

    # Import-cache boundary on a small multi-module project.
    imp_specs = artifact_specs(out, "import")
    reset_artifacts(imp_specs)
    imp_env = cache_env_for(out, "import")
    for mode in ("cold", "warm"):
        name = f"import_{mode}"
        cases.append(run_case(out, fid, name, "multi-module import cache",
                              ["run", "tests/projects/cb1_impcache/main.fd", "--time"],
                              imp_env, imp_specs))
    artifact_groups.append(("small import project", snapshot_artifacts(imp_specs)))

    # Front-end AST artifact and back-end serialization/incremental caches on hello.
    hello_specs = artifact_specs(out, "hello")
    reset_artifacts(hello_specs)
    hello_env = cache_env_for(out, "hello")
    cases.append(run_case(out, fid, "hello_check_cold", "hello front end, cold AST cache",
                          ["check", "tests/bootstrap/hello.fd", "--time"], hello_env, hello_specs))
    cases.append(run_case(out, fid, "hello_check_warm", "hello front end, warm AST cache",
                          ["check", "tests/bootstrap/hello.fd", "--time"], hello_env, hello_specs))

    cold_exe = out / ("hello-cold.exe" if os.name == "nt" else "hello-cold")
    warm_exe = out / ("hello-warm.exe" if os.name == "nt" else "hello-warm")
    prepare_output(cold_exe)
    cases.append(run_case(out, fid, "hello_emit_cold", "hello emit, cold caches",
                          ["emit", "tests/bootstrap/hello.fd", "-o", relpath(cold_exe), "--time"],
                          hello_env, hello_specs))
    prepare_output(warm_exe)
    cases.append(run_case(out, fid, "hello_emit_warm", "hello emit, warm caches",
                          ["emit", "tests/bootstrap/hello.fd", "-o", relpath(warm_exe), "--time"],
                          hello_env, hello_specs))
    hello_comparison = ""
    if cold_exe.exists() and warm_exe.exists():
        hello_comparison = ("hello cold/warm executables are byte-identical"
                            if sha256_file(cold_exe) == sha256_file(warm_exe)
                            else "hello cold/warm executables differ")
    cases.append(run_case(out, fid, "hello_emit_noop", "hello no-op emit stamp hit",
                          ["emit", "tests/bootstrap/hello.fd", "-o", relpath(warm_exe), "--time"],
                          hello_env, hello_specs))
    artifact_groups.append(("hello", snapshot_artifacts(hello_specs)))

    # Scaling input: generated straight-line integer program.
    gen_dir = out / "gen"
    run_generator(args.lines, gen_dir)
    gen_src = gen_dir / "prog.fd"
    gen_specs = artifact_specs(out, "gen")
    reset_artifacts(gen_specs)
    gen_env = cache_env_for(out, "gen", ir_cache=False)
    gen_cold = out / ("gen-cold.exe" if os.name == "nt" else "gen-cold")
    gen_warm = out / ("gen-warm.exe" if os.name == "nt" else "gen-warm")
    gen_edit = out / ("gen-edit.exe" if os.name == "nt" else "gen-edit")
    prepare_output(gen_cold)
    cases.append(run_case(out, fid, "gen_cold", f"generated {args.lines:,}-line emit, cold caches",
                          ["emit", source_arg(gen_src), "-o", relpath(gen_cold), "--time"],
                          gen_env, gen_specs))
    prepare_output(gen_warm)
    cases.append(run_case(out, fid, "gen_warm", "same source, warm function/IR/memo caches",
                          ["emit", source_arg(gen_src), "-o", relpath(gen_warm), "--time"],
                          gen_env, gen_specs))
    cases.append(run_case(out, fid, "gen_noop", "same output and source, stamp hit",
                          ["emit", source_arg(gen_src), "-o", relpath(gen_warm), "--time"],
                          gen_env, gen_specs))
    gen_comparison = ""
    if gen_cold.exists() and gen_warm.exists():
        gen_comparison = ("generated-input cold/warm executables are byte-identical"
                          if sha256_file(gen_cold) == sha256_file(gen_warm)
                          else "generated-input cold/warm executables differ")
    run_generator(args.lines, gen_dir, touch=True)
    prepare_output(gen_edit)
    cases.append(run_case(out, fid, "gen_edit", "one-line edit, partial cache reuse",
                          ["emit", source_arg(gen_src), "-o", relpath(gen_edit), "--time"],
                          gen_env, gen_specs))
    artifact_groups.append((f"generated {args.lines:,}-line input", snapshot_artifacts(gen_specs)))
    if gen_warm.exists() and gen_edit.exists():
        try:
            warm_run = subprocess.run([str(gen_warm)], stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, text=True, timeout=20)
            edit_run = subprocess.run([str(gen_edit)], stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, text=True, timeout=20)
            if warm_run.returncode == 0 and edit_run.returncode == 0:
                edit_output = (f"warm printed {warm_run.stdout.strip()!r}, edit printed "
                               f"{edit_run.stdout.strip()!r} (expected to differ)")
        except Exception as e:
            edit_output = f"could not run generated executables: {e}"

    # Real compiler-sized front end. Kept behind --full because dump-c is a heavy job.
    if args.full and not args.skip_compiler:
        comp_specs = artifact_specs(out, "compiler")
        reset_artifacts(comp_specs)
        comp_env = cache_env_for(out, "compiler", ir_cache=False)
        cases.append(run_case(out, fid, "compiler_check_cold", "compiler/main.fd check, cold AST/import caches",
                              ["check", "compiler/main.fd", "--time"], comp_env, comp_specs))
        cases.append(run_case(out, fid, "compiler_check_warm", "compiler/main.fd check, warm AST/import caches",
                              ["check", "compiler/main.fd", "--time"], comp_env, comp_specs))
        cases.append(run_case(out, fid, "compiler_dump_c", "compiler/main.fd dump-c, warm front-end caches",
                              ["dump-c", "compiler/main.fd", "--time"], comp_env, comp_specs,
                              stdout_name="compiler-main.c"))
        if not args.skip_compiler_serialization:
            ir_path = out / "compiler-ir.bin"
            unlink_if_exists(ir_path)
            comp_ir_env = dict(comp_env)
            comp_ir_env["FID_IRCACHE"] = qpath(ir_path)
            comp_ir_env["FID_IRCACHE_STATS"] = "1"
            cases.append(run_case(out, fid, "compiler_dump_c_ircache",
                                  "compiler/main.fd dump-c, opt-in lowered-IR serialization",
                                  ["dump-c", "compiler/main.fd", "--time"], comp_ir_env, comp_specs,
                                  stdout_name="compiler-main-ircache.c"))
        artifact_groups.append(("compiler/main.fd front end", snapshot_artifacts(comp_specs)))

    static = collect_static()
    comparisons = "; ".join(x for x in (hello_comparison, gen_comparison) if x)
    gen_text = read_text(gen_src)
    extra = {"case_index": {c.name: c for c in cases},
             "exe_comparison": comparisons,
             "edit_output": edit_output,
             "gen_source": {"lines": len(gen_text.splitlines()), "bytes": gen_src.stat().st_size}}
    report = markdown_report(cases, artifact_groups, static, fid, args, extra)
    if args.write:
        write_path = Path(args.write)
        if not write_path.is_absolute():
            write_path = ROOT / write_path
        write_path.parent.mkdir(parents=True, exist_ok=True)
        with open(write_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        print(f"wrote {relpath(write_path)}")
    else:
        print(report)

    failed = [c.name for c in cases if c.rc != 0]
    if failed:
        print("failed case(s): " + ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

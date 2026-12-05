use crate::ast::Program;
use crate::autograd;
use crate::codegen::CodeGen;
use crate::codegen_c;
use crate::comptime;
use crate::diag::ErrCode;
use crate::interp;
use crate::lexer::Lexer;
use crate::lower;
use crate::mono;
use crate::parser::Parser;
use crate::token::{Token, TokenKind};
use crate::typechecker::TypeChecker;
use crate::x86;
use crate::pe;
use crate::pir;
use crate::elf64;
use crate::linker;
use crate::ir::{Effect, IrModule, Inst};
use crate::wasm;

pub use crate::interp::RunResult;
pub use crate::interp::Value;

use std::path::{Path, PathBuf};
use std::collections::{HashMap, HashSet};

/// Enrich a list of error strings with source context display.
///
/// Parses the "line N" or "at L:C" from each error string, extracts the
/// corresponding source line, and renders a full Diag with caret.
/// Errors that don't have line info are passed through unchanged.
fn enrich_errors(errors: &[String], source: &str, file: &str) -> Vec<String> {
    use crate::diag::error_with_source;

    let source_lines: Vec<&str> = source.lines().collect();
    let mut result = Vec::new();

    for err in errors {
        let (line, col) = extract_line_col(err);
        if line == 0 || line > source_lines.len() {
            // No usable position: still tag the message with its diagnostic
            // code, just without a source span.
            let code = classify_error(err);
            if code != crate::diag::ErrCode::Custom {
                result.push(format!("error[{}]: {}", code.code(), err));
            } else {
                result.push(err.clone());
            }
            continue;
        }

        let source_line = source_lines[line - 1];
        let code = classify_error(err);
        let span_len = estimate_span(err, source_line, col);

        let mut diag = error_with_source(code, err.clone(), file, line, col, source, span_len);

        if let Some(help) = extract_help(err) {
            diag = diag.with_help(help);
        }

        result.push(diag.render());
    }

    result
}

/// Extract (line, col) from an error string.
fn extract_line_col(err: &str) -> (usize, usize) {
    // "Type error (line N): ..."
    if let Some(idx) = err.find("(line ") {
        let rest = &err[idx + 6..];
        if let Some(end) = rest.find(')') {
            if let Ok(line) = rest[..end].parse::<usize>() {
                return (line, 1);
            }
        }
    }
    // "Parse error at L:C: ..."
    if let Some(idx) = err.find("at ") {
        let rest = &err[idx + 3..];
        if let Some(colon) = rest.find(':') {
            if let Ok(line) = rest[..colon].parse::<usize>() {
                let after_colon = &rest[colon + 1..];
                if let Some(end) = after_colon.find(':') {
                    if let Ok(col) = after_colon[..end].parse::<usize>() {
                        return (line, col);
                    }
                }
                return (line, 1);
            }
        }
    }
    // "Error:L:C: ..." (lexer format)
    if err.starts_with("Error:") {
        let rest = &err[6..];
        if let Some(colon1) = rest.find(':') {
            if let Ok(line) = rest[..colon1].parse::<usize>() {
                let after = &rest[colon1 + 1..];
                if let Some(colon2) = after.find(':') {
                    if let Ok(col) = after[..colon2].parse::<usize>() {
                        return (line, col);
                    }
                }
                return (line, 1);
            }
        }
    }
    (0, 0)
}

/// Classify an error string into an ErrCode.
fn classify_error(err: &str) -> ErrCode {
    use crate::diag::ErrCode;
    // Normalize: strip "(line N)" from "Type error (line N): ..." → "Type error: ..."
    let normalized = if err.starts_with("Type error (line ") {
        if let Some(idx) = err.find("): ") {
            format!("Type error: {}", &err[idx + 3..])
        } else {
            err.to_string()
        }
    } else {
        err.to_string()
    };
    let e = normalized.as_str();
    if e.starts_with("Type error: undefined variable") { ErrCode::UndefinedVariable }
    else if e.starts_with("Type error: undefined function") { ErrCode::UndefinedFunction }
    else if e.starts_with("Type error: undefined struct") { ErrCode::UndefinedStruct }
    else if e.starts_with("Type error: struct") && e.contains("has no field") { ErrCode::UndefinedField }
    else if e.contains("cannot assign") { ErrCode::TypeMismatch }
    else if e.starts_with("Type error: if condition must be bool") { ErrCode::IfConditionNotBool }
    else if e.contains("expects") && e.contains("args") { ErrCode::ArgCountMismatch }
    else if e.contains("missing return") { ErrCode::MissingReturn }
    else if e.starts_with("Init error") { ErrCode::InitBeforeAssign }
    else if e.starts_with("Linear type error") || e.contains("already consumed") { ErrCode::LinearConsumed }
    else if e.contains("linear") { ErrCode::NotLinear }
    else if e.starts_with("Region error: use-after-free") { ErrCode::RegionUseAfterFree }
    else if e.starts_with("GPU region error") { ErrCode::GpuRegionViolation }
    else if e.starts_with("KV cache region error") { ErrCode::KvRegionViolation }
    else if e.starts_with("Region error") && e.contains("escapes region") { ErrCode::RegionEscape }
    else if e.starts_with("Region error") { ErrCode::RegionEscape }
    else if e.starts_with("Budget error") { ErrCode::RegionBudgetExceeded }
    else if e.starts_with("Misplaced annotation") { ErrCode::MisplacedAnnotation }
    else if e.starts_with("Escape error") || e.starts_with("Reference escape") { ErrCode::EscapeViolation }
    else if e.starts_with("Secret error") || e.starts_with("Secrecy") || e.contains("secret value reaching") { ErrCode::SecrecyViolation }
    else if e.starts_with("Capability error") { ErrCode::CapabilityDenied }
    else if e.starts_with("Sandbox error") { ErrCode::SandboxViolation }
    else if e.starts_with("Conservation error") { ErrCode::ConservationViolation }
    else if e.starts_with("Gas error") { ErrCode::GasExceeded }
    else if e.starts_with("Effect error") { ErrCode::EffectMismatch }
    else if e.starts_with("Parse error") { ErrCode::ExpectedToken }
    else if e.starts_with("Error:") { ErrCode::UnexpectedChar }
    else if e.starts_with("borrow error") { ErrCode::BorrowConflict }
    else if e.starts_with("Thread safety error") { ErrCode::ThreadSafetyViolation }
    else if e.starts_with("Panic:") { ErrCode::NoMain }
    else { ErrCode::Custom }
}

/// Estimate the span length for the caret.
fn estimate_span(err: &str, source_line: &str, _col: usize) -> usize {
    if let Some(idx) = err.find("variable '") {
        let rest = &err[idx + 10..];
        if let Some(end) = rest.find('\'') {
            let name = &rest[..end];
            if source_line.contains(name) { return name.len(); }
        }
    }
    if let Some(idx) = err.find("function '") {
        let rest = &err[idx + 10..];
        if let Some(end) = rest.find('\'') {
            let name = &rest[..end];
            if source_line.contains(name) { return name.len(); }
        }
    }
    if let Some(idx) = err.find("field '") {
        let rest = &err[idx + 7..];
        if let Some(end) = rest.find('\'') {
            let name = &rest[..end];
            if source_line.contains(name) { return name.len(); }
        }
    }
    1
}

/// Extract help text from an error that already contains "Fix:" or "Hint:".
fn extract_help(err: &str) -> Option<String> {
    if let Some(idx) = err.find("Fix: ") {
        return Some(err[idx + 5..].trim().to_string());
    }
    if let Some(idx) = err.find("Hint: ") {
        return Some(err[idx + 6..].trim().to_string());
    }
    None
}

pub struct CompileResult {
    pub assembly: String,
}

// ─── Stdlib auto-include ─────────────────────────────────────────────────
// Phase 1: stdlib/core.fd is automatically prepended to every program.
// User definitions take priority over stdlib duplicates (user can override).

const STDLIB_CORE: &str = include_str!("../stdlib/core.fd");

// Cached parsed stdlib for LSP (parsed once, reused across all LSP requests).
// This avoids re-parsing the ~3000-line stdlib/core.fd on every keystroke.
use std::sync::OnceLock;
static STDLIB_CACHE: OnceLock<Program> = OnceLock::new();

/// Get the parsed stdlib program, using a cache to avoid re-parsing on every call.
/// The first call parses; subsequent calls return the cached result.
fn get_cached_stdlib() -> &'static Program {
    STDLIB_CACHE.get_or_init(|| {
        match parse_source(STDLIB_CORE) {
            Ok(p) => p,
            Err(_) => Program::default(),
        }
    })
}

/// Walk up from `start` to find the project root — the first directory
/// containing a `stdlib/` subdirectory. We require `stdlib/` (not just
/// `compiler/`) because `tests/selfhost/` is a test directory that would
/// falsely match. Falls back to `start` itself if none is found.
fn find_project_root(start: &Path) -> PathBuf {
    let mut current = start.to_path_buf();
    loop {
        if current.join("stdlib").is_dir() {
            return current;
        }
        if !current.pop() {
            break;
        }
    }
    start.to_path_buf()
}

/// `stdlib/` directories of an *installed* toolchain, tried after the
/// source-relative and project-root candidates. Covers the layouts the
/// release artifacts produce:
///   - `$FID_HOME/stdlib`            (install.sh / install.ps1: ~/.fid)
///   - `<exe dir>/stdlib`             (Windows installer: C:\Program Files\Fides)
///   - `<exe dir>/../stdlib`          (archives: ~/.fid/bin/fidesc → ~/.fid/stdlib)
/// Without these, `use vec;` only resolves when the program lives inside the
/// repository or the CWD is the repository root.
fn installed_stdlib_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    if let Ok(home) = std::env::var("FID_HOME") {
        dirs.push(Path::new(&home).join("stdlib"));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(exe_dir) = exe.parent() {
            dirs.push(exe_dir.join("stdlib"));
            if let Some(parent) = exe_dir.parent() {
                dirs.push(parent.join("stdlib"));
            }
        }
    }
    dirs.retain(|d| d.is_dir());
    dirs
}

/// `use tls` is a different module on each system.
fn platform_module(path: String) -> String {
    match path.as_str() {
        "tls" if cfg!(windows) => "tls_windows".to_string(),
        "tls" => "tls_unix".to_string(),
        _ => path,
    }
}

/// `<dir>/<path>.fd` and `<dir>/<path>/mod.fd` for every installed stdlib dir.
fn installed_stdlib_candidates(path_str: &str) -> Vec<PathBuf> {
    installed_stdlib_dirs()
        .into_iter()
        .flat_map(|d| [d.join(format!("{}.fd", path_str)), d.join(format!("{}/mod.fd", path_str))])
        .collect()
}

fn parse_source(source: &str) -> Result<Program, Vec<String>> {
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    let mut parser = Parser::new(tokens);
    parser.parse().map_err(|e| vec![e])
}

pub fn build_program(source: &str) -> Result<Program, Vec<String>> {
    build_program_with_path(source, None)
}

/// Build a program with optional file path for resolving `use` imports.
/// When source_path is provided, `use foo::bar;` will look for `foo.fd` or
/// `foo/mod.fd` relative to the source file's directory.
/// With FIDES_TIME_PASSES set, prints how long each frontend pass took.
struct PassTimer {
    on: bool,
    last: std::cell::Cell<std::time::Instant>,
}

impl PassTimer {
    fn new() -> Self {
        PassTimer {
            on: std::env::var_os("FIDES_TIME_PASSES").is_some(),
            last: std::cell::Cell::new(std::time::Instant::now()),
        }
    }

    fn mark(&self, pass: &str) {
        if self.on {
            let now = std::time::Instant::now();
            eprintln!("[time] {}: {} ms", pass, now.duration_since(self.last.get()).as_millis());
            self.last.set(now);
        }
    }
}

/// The import cycle through `start`: `start`, then the module each one
/// waits for, back to `start` (only `start` when no path closes).
fn import_cycle(start: &str, deps_of: &HashMap<String, Vec<String>>) -> Vec<String> {
    fn waits_for(cur: &str, start: &str, deps_of: &HashMap<String, Vec<String>>, path: &mut Vec<String>, seen: &mut HashSet<String>) -> bool {
        if let Some(deps) = deps_of.get(cur) {
            for dep in deps {
                if dep == start {
                    path.push(dep.clone());
                    return true;
                }
                if seen.insert(dep.clone()) {
                    path.push(dep.clone());
                    if waits_for(dep, start, deps_of, path, seen) {
                        return true;
                    }
                    path.pop();
                }
            }
        }
        path.pop();
        false
    }
    let mut path = vec![start.to_string()];
    let mut seen: HashSet<String> = vec![start.to_string()].into_iter().collect();
    waits_for(start, start, deps_of, &mut path, &mut seen);
    path
}

pub fn build_program_with_path(source: &str, source_path: Option<&str>) -> Result<Program, Vec<String>> {
    build_program_with_runtime(source, source_path, &[])
}

/// The Fides runtime of native Windows executables: implementations of the
/// runtime builtins the PE backend has no machine code for. A call to
/// builtin `p_X` runs `pert_X` (see `pe::PeCodeGen::resolve_call`); the
/// functions a program does not use are left out of the executable.
pub const PE_RUNTIME: &[&str] = &[
    include_str!("../stdlib/pe_runtime/base.fd"),
    include_str!("../stdlib/pe_runtime/conc.fd"),
    include_str!("../stdlib/pe_runtime/tensor.fd"),
    include_str!("../stdlib/pe_runtime/data.fd"),
];

/// `build_program_with_path`, with `runtime` sources merged into
/// stdlib/core.fd (type-checked with it, as module core).
pub fn build_program_with_runtime(source: &str, source_path: Option<&str>, runtime: &[&str]) -> Result<Program, Vec<String>> {
    let timer = PassTimer::new();
    if let Some(p) = source_path {
        crate::inc::record_file(Path::new(p), source);
    }
    // Auto-detect color from TTY (can be overridden by main.rs before calling)
    use std::io::IsTerminal;
    crate::diag::set_color(std::io::stderr().is_terminal());

    // Parse stdlib first
    let mut stdlib = parse_source(STDLIB_CORE)?;

    // Extract stdlib struct/enum names so the user parser recognizes them
    let mut struct_names: Vec<String> = stdlib.structs.iter().map(|s| s.name.clone()).collect();
    let mut enum_names: Vec<String> = stdlib.enums.iter().map(|e| e.name.clone()).collect();

    // A backend's Fides runtime joins core (core's definitions win)
    for rt in runtime {
        let mut parser = Parser::with_names(Lexer::new(rt).tokenize(), struct_names.clone(), enum_names.clone());
        let rt_program = parser.parse().map_err(|e| vec![format!("PE runtime: {}", e)])?;
        struct_names.extend(rt_program.structs.iter().map(|s| s.name.clone()));
        enum_names.extend(rt_program.enums.iter().map(|e| e.name.clone()));
        stdlib = merge_programs(rt_program, stdlib);
    }

    // Parse user code with stdlib names pre-populated
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    // Check for lexer errors before parsing
    if !lexer.errors.is_empty() {
        let file = source_path.unwrap_or("<stdin>");
        return Err(enrich_errors(&lexer.errors, source, file));
    }
    // Save tokens for re-parsing after imports are loaded
    let user_tokens = tokens.clone();
    let mut parser = Parser::with_names(tokens, struct_names.clone(), enum_names.clone());
    let first_parse = parser.parse();
    // A root file may use a struct or enum imported through one of its own
    // `use` lines. Imports are resolved after this first parse, so keep a
    // placeholder and let the post-import re-parse produce the program (or
    // the real error) in that case. Without a source path there are no disk
    // imports to wait for.
    let initial_parse_error = match &first_parse {
        Ok(_) => None,
        Err(e) => Some(e.clone()),
    };
    let mut user = match first_parse {
        Ok(u) => u,
        Err(e) => {
            if source_path.is_none() {
                return Err(enrich_errors(&[e], source, "<stdin>"));
            }
            Program::default()
        }
    };

    // Collect all known struct/enum names (stdlib + user + resolved modules)
    struct_names.extend(user.structs.iter().map(|s| s.name.clone()));
    enum_names.extend(user.enums.iter().map(|e| e.name.clone()));

    // Resolve use imports — load files from disk
    let mut imported_modules: Vec<(String, Program)> = Vec::new();
    // Track which modules have been loaded to avoid duplicates
    let mut loaded_module_names: std::collections::HashSet<String> = std::collections::HashSet::new();
    // Modules put back until their imports are loaded, and those imports
    let mut deferred: std::collections::HashSet<String> = std::collections::HashSet::new();
    let mut deps_of: HashMap<String, Vec<String>> = HashMap::new();
    if let Some(src_path) = source_path {
        let base_dir = Path::new(src_path)
            .parent()
            .unwrap_or(Path::new("."));

        // Collect imports: start with user imports, then add transitive imports.
        // Reverse the list so that earlier imports (e.g. compiler::ast) are
        // processed before later ones (e.g. compiler::parser) when using pop()
        // (LIFO). This ensures struct/enum names from dependencies are available
        // when parsing dependent modules.
        let mut imports_to_process: Vec<String> = imports_from_tokens(&user_tokens)
            .into_iter()
            .rev()
            .collect();

        while let Some(import_path) = imports_to_process.pop() {
            // Skip "core" — it's auto-included
            if import_path == "core" {
                continue;
            }
            // Skip already-loaded modules
            if loaded_module_names.contains(&import_path) {
                continue;
            }

            // Try: <base_dir>/<path>.fd  and  <base_dir>/<path>/mod.fd
            let path_str = platform_module(import_path.replace("::", "/"));
            // Walk up from base_dir to find project root (the dir containing stdlib/ or compiler/).
            // This handles tests in tests/selfhost/ whose base_dir is a subdirectory.
            let project_root = find_project_root(base_dir);
            let candidates = [
                base_dir.join(format!("{}.fd", path_str)),
                base_dir.join(format!("{}/mod.fd", path_str)),
                base_dir.join("fides_modules").join(format!("{}.fd", path_str)),
                base_dir.join("fides_modules").join(format!("{}/mod.fd", path_str)),
                // Fallback: stdlib/ directory (for json, http, db, etc.)
                std::path::Path::new("stdlib").join(format!("{}.fd", path_str)),
                std::path::Path::new("stdlib").join(format!("{}/mod.fd", path_str)),
                // Fallback: project root (handles compiler::json → compiler/json.fd,
                // stdlib::vec → stdlib/vec.fd, etc. when CWD or base_dir is a subdir)
                project_root.join(format!("{}.fd", path_str)),
                project_root.join(format!("{}/mod.fd", path_str)),
            ];

            let mut found = None;
            for candidate in candidates.iter().chain(installed_stdlib_candidates(&path_str).iter()) {
                if candidate.exists() {
                    found = Some(candidate.clone());
                    break;
                }
                // A file created here later would change this import.
                crate::inc::record_absent(candidate);
            }

            if let Some(file_path) = found {
                let module_source = std::fs::read_to_string(&file_path)
                    .map_err(|e| vec![format!("Error reading '{}': {}", file_path.display(), e)])?;
                crate::inc::record_file(&file_path, &module_source);

                // Pre-scan: tokenize and extract just the imports, so we can
                // load this module's dependencies BEFORE parsing it fully.
                // This ensures that types from dependency modules (e.g.
                // TokenKind from compiler::token) are in struct_names/
                // enum_names when we parse this module (e.g. compiler::lexer).
                let mut pre_lex = Lexer::new(&module_source);
                let pre_toks = pre_lex.tokenize();
                // The import list comes from the tokens themselves: the
                // parse-based extraction below returns NOTHING when the
                // pre-parse trips over a struct literal of a type only a
                // dependency defines (pe_ir.fd's PeFcFix), which would hide
                // the module's own `use` lines and load it without its deps.
                let token_imports = imports_from_tokens(&pre_toks);
                let (pre_imports, pre_struct_names, pre_enum_names): (Vec<String>, Vec<String>, Vec<String>) = {
                    let mut pre_parser = Parser::with_names(
                        pre_toks,
                        struct_names.clone(),
                        enum_names.clone(),
                    );
                    // parse() collects imports; we also extract type names
                    // defined in this module so they're available during the
                    // full parse (e.g. ParseResultIfExpr in parser.fd).
                    if let Ok(pre_prog) = pre_parser.parse() {
                        let mut imports: Vec<String> = pre_prog.imports.iter().map(|i| i.path.clone()).collect();
                        for ti in &token_imports {
                            if !imports.contains(ti) {
                                imports.push(ti.clone());
                            }
                        }
                        let snames = pre_prog.structs.iter().map(|s| s.name.clone()).collect();
                        let enames = pre_prog.enums.iter().map(|e| e.name.clone()).collect();
                        (imports, snames, enames)
                    } else {
                        (token_imports, Vec::new(), Vec::new())
                    }
                };

                // Add this module's own type names to the name sets so they're
                // available during the full parse (for struct/enum literal
                // recognition within the module itself).
                for sn in &pre_struct_names {
                    if !struct_names.contains(sn) {
                        struct_names.push(sn.clone());
                    }
                }
                for en in &pre_enum_names {
                    if !enum_names.contains(en) {
                        enum_names.push(en.clone());
                    }
                }

                // Check if any dependencies are not yet loaded.
                // If so, defer this module: push it back onto the stack AFTER
                // its unloaded deps, so deps get processed first. The module
                // will be re-popped later when all deps are loaded.
                let unloaded_deps: Vec<String> = pre_imports.iter()
                    .filter(|d| !loaded_module_names.contains(*d) && **d != "core")
                    .cloned()
                    .collect();
                if !unloaded_deps.is_empty() {
                    // A module deferred before is met again once everything
                    // above it on the stack is dealt with. A dependency of
                    // it that is still unloaded is deferred too, or waits
                    // behind one that is: the two import each other. fid
                    // rejects a cycle as well (E041); without this the loop
                    // pushed the same modules until the memory was gone.
                    if deferred.contains(&import_path) {
                        return Err(vec![format!(
                            "Import cycle: {}\n  Fix: move what they share into a third module that both import.",
                            import_cycle(&import_path, &deps_of).join(" -> ")
                        )]);
                    }
                    deferred.insert(import_path.clone());
                    deps_of.insert(import_path.clone(), unloaded_deps.clone());
                    // Push this module back first, then push deps on top (LIFO)
                    imports_to_process.push(import_path.clone());
                    for dep in &unloaded_deps {
                        if !loaded_module_names.contains(dep) {
                            imports_to_process.push(dep.clone());
                        }
                    }
                    continue;
                }

                // All dependencies are loaded — parse the module with the
                // full name set (including types from all dependencies).
                let mut lex = Lexer::new(&module_source);
                let toks = lex.tokenize();
                let mut p = Parser::with_names(toks, struct_names.clone(), enum_names.clone());
                // Prefix parse errors with the module path: the parser only
                // knows line numbers, and the merged program checks many files.
                let imported = p.parse().map_err(|e| vec![format!("{}: {}", import_path, e)])?;

                let module_name = imported.module.clone()
                    .unwrap_or_else(|| import_path.clone());

                // Mark as loaded (import_path was already marked during pre-scan,
                // but module_name might differ — e.g. "compiler::lexer" vs "lexer")
                loaded_module_names.insert(import_path.clone());
                loaded_module_names.insert(module_name.clone());

                // Extract names from imported module for future imports
                struct_names.extend(imported.structs.iter().map(|s| s.name.clone()));
                enum_names.extend(imported.enums.iter().map(|e| e.name.clone()));

                // Add transitive imports from this module (in case pre-scan missed
                // any — e.g. if the pre-scan parse failed but the full parse succeeds)
                for trans_import in &imported.imports {
                    if !loaded_module_names.contains(&trans_import.path) {
                        imports_to_process.push(trans_import.path.clone());
                    }
                }

                imported_modules.push((module_name, imported));
            } else {
                // Suggest available modules in the base directory
                let mut suggestions: Vec<String> = Vec::new();
                if let Ok(entries) = std::fs::read_dir(base_dir) {
                    for entry in entries.flatten() {
                        if let Some(name) = entry.file_name().to_str() {
                            if name.ends_with(".fd") {
                                suggestions.push(name.trim_end_matches(".fd").to_string());
                            }
                        }
                    }
                }
                let suggestion = if !suggestions.is_empty() {
                    // Find closest match
                    let mut best: Option<(usize, &String)> = None;
                    for s in &suggestions {
                        let dist = edit_distance(&import_path, s);
                        if dist <= 3 && best.map_or(true, |(b, _)| dist < b) {
                            best = Some((dist, s));
                        }
                    }
                    if let Some((_, s)) = best {
                        format!(" — did you mean module '{}'?", s)
                    } else {
                        format!(" — available modules: {}", suggestions.join(", "))
                    }
                } else {
                    String::new()
                };
                return Err(vec![format!(
                    "Import error: could not resolve module '{}'{} (searched: {})",
                    import_path,
                    suggestion,
                    candidates.iter().map(|c| c.display().to_string()).collect::<Vec<_>>().join(", ")
                )]);
            }
        }
    }

    timer.mark("parse + imports");

    // Re-parse user code with full name set (including imported module names).
    // The first parse only knew stdlib + user names. Now that imports are loaded,
    // enum/struct names from imported modules are available, allowing the parser
    // to correctly recognize EnumName::Variant expressions from imported modules.
    if source_path.is_some() {
        let mut reparser = Parser::with_names(user_tokens.clone(), struct_names.clone(), enum_names.clone());
        match reparser.parse() {
            Ok(reparsed) => user = reparsed,
            Err(e) => {
                if initial_parse_error.is_some() {
                    let file = source_path.unwrap_or("<stdin>");
                    return Err(enrich_errors(&[e], source, file));
                }
                // If re-parsing fails after a clean first parse, keep the original
                // parse (it's likely a real error that the first parse already caught).
            }
        }
    }

    timer.mark("re-parse");

    // A user function named like a function of one imported module: each
    // side keeps its own (the module's copy is renamed module__name).
    qualify_shadowed_imports(&mut imported_modules, &mut user, &stdlib);

    // `cap Sub: Super`: Sub carries Super's methods (impl checks, vtables).
    let super_errors = inherit_supertrait_methods(&stdlib, &mut imported_modules, &mut user);
    if !super_errors.is_empty() {
        return Err(super_errors);
    }

    // Two non-stdlib modules defining the same top-level item used to collapse
    // silently into one (merge_programs keeps the later one), miscompiling every
    // caller of the shadowed definition. Reject it instead.
    {
        let user_module = user.module.clone().unwrap_or_else(|| "main".to_string());
        let mut all_modules: Vec<(&String, &Program)> =
            imported_modules.iter().map(|(n, p)| (n, p)).collect();
        all_modules.push((&user_module, &user));
        let mut conflicts = find_module_conflicts(&all_modules);
        // A type of core redefined by a module would be silently replaced
        for (module, prog) in imported_modules.iter() {
            for s in &prog.structs {
                if stdlib.structs.iter().any(|c| c.name == s.name) {
                    conflicts.push(format!(
                        "Duplicate definition: type '{}' is defined in both module 'core' and module '{}'",
                        s.name, module
                    ));
                }
            }
        }
        if !conflicts.is_empty() {
            return Err(conflicts);
        }
    }

    timer.mark("module checks");

    // Merge: start with stdlib, then add imported modules, then user (user wins)
    let mut program = stdlib.clone();

    // Phase B: record each function's origin module for per-module codegen
    // units. Method names here are the lowered mangled forms. Built on the
    // side because merge_programs keeps the later program's fields.
    let stdlib_mod_name = stdlib.module.clone().unwrap_or_else(|| "core".to_string());
    let user_mod_name = user.module.clone().unwrap_or_else(|| "main".to_string());
    let mut func_modules: std::collections::HashMap<String, String> = std::collections::HashMap::new();
    let mut record_origins = |prog: &Program, mod_name: &str| {
        for f in &prog.funcs {
            func_modules.insert(f.name.clone(), mod_name.to_string());
        }
        for imp in &prog.impls {
            for m in &imp.methods {
                func_modules.insert(format!("{}_{}", imp.struct_name, m.name), mod_name.to_string());
            }
        }
        for ti in &prog.trait_impls {
            for m in &ti.methods {
                func_modules.insert(format!("{}_{}", ti.type_name, m.name), mod_name.to_string());
            }
        }
    };
    record_origins(&stdlib, &stdlib_mod_name);
    for (mod_name, mod_prog) in &imported_modules {
        record_origins(mod_prog, mod_name);
    }
    record_origins(&user, &user_mod_name);

    // Merge imported modules
    for (_, mod_prog) in &imported_modules {
        program = merge_programs(program, mod_prog.clone());
    }

    // Merge user code (highest priority)
    program = merge_programs(program, user.clone());
    program.func_modules = func_modules;
    timer.mark("merge");

    // Phase 7.7: Conditional compilation — filter out items with @cfg annotations
    // that don't match the current platform/features.
    apply_cfg_filter(&mut program);

    // Phase 7.7: Process @derive annotations — generate Debug/Clone impl methods
    process_derive(&mut program);

    // R1.2: structural `==` for enums (the lowerer calls `__eq_<Enum>`).
    synthesize_enum_eq(&mut program);
    // R1.2b: structural `==` for structs (`__eq_<Struct>`).
    synthesize_struct_eq(&mut program);

    // Desugar layer/model declarations into structs + impls + functions
    desugar_layers_models(&mut program);

    // Phase 8B: Desugar ECS/StateMachine/EventHandler declarations
    desugar_phase8b(&mut program);

    timer.mark("derive + desugar");

    // Phase 3A: Process comptime gen blocks (before typechecking so generated
    // code is visible to the typechecker)
    program = comptime::process_gen(program);
    timer.mark("comptime gen");

    // Phase 3B.1: Fill in default trait methods.
    fill_default_trait_methods(&mut program);
    timer.mark("default trait methods");

    // Type check — register each module with its own name for visibility enforcement
    let mut tc = TypeChecker::new();
    let stdlib_module = stdlib.module.clone().unwrap_or_else(|| "core".to_string());
    // CS2: the baked-in stdlib (core.fd + the backend's runtime sources,
    // include_str!'d into this binary) was checked when the toolchain shipped
    // — don't re-check its bodies or report its diagnostics on every user
    // build. Disk-loaded modules always stay fully checked. FIDES_CHECK_STDLIB
    // restores full checking for stdlib development.
    let mut trusted_modules: std::collections::HashSet<String> = std::collections::HashSet::new();
    if std::env::var_os("FIDES_CHECK_STDLIB").is_none() {
        trusted_modules.insert(stdlib_module.clone());
    }
    tc.trusted_modules = trusted_modules.clone();
    tc.register_program(&stdlib, &stdlib_module);

    for (mod_name, mod_prog) in &imported_modules {
        tc.register_program(mod_prog, mod_name);
    }

    let user_module = user.module.clone().unwrap_or_else(|| "main".to_string());
    tc.register_program(&user, &user_module);

    // Re-register trait impl methods from the merged program so that
    // default trait methods (filled in by fill_default_trait_methods) are
    // visible to the typechecker.
    tc.register_trait_impls(&program);

    // Register comptime-generated functions and structs from the merged program
    // (these are not in the original user or stdlib programs)
    tc.register_generated_decls(&program);

    // Phase 3B.4: Verify trait impls match trait definitions
    tc.verify_trait_impls(&program);

    // Collect capabilities from user's use statements (with { IO, ... })
    tc.collect_capabilities(&user);

    // Check bodies of the merged program from the user's module context
    timer.mark("typecheck: register");
    tc.current_module = user_module.clone();
    tc.check_annotation_validity(&program);
    tc.check_bodies(&program);
    if !tc.errors.is_empty() {
        let file = source_path.unwrap_or("<stdin>");
        return Err(enrich_errors(&tc.errors, source, file));
    }
    timer.mark("typecheck: bodies");

    // References are second-class: none may outlive what it points to.
    let escape_errors = crate::escape::check_filtered(&program, &trusted_modules);
    timer.mark("escape check");
    if !escape_errors.is_empty() {
        let file = source_path.unwrap_or("<stdin>");
        return Err(enrich_errors(&escape_errors, source, file));
    }
    let secret_errors = crate::secrecy::check_filtered(&program, &trusted_modules);
    timer.mark("secrecy check");
    if !secret_errors.is_empty() {
        let file = source_path.unwrap_or("<stdin>");
        return Err(enrich_errors(&secret_errors, source, file));
    }

    // Run lint checks (warnings only, never errors)
    tc.run_lints(&program);
    timer.mark("lints");

    // Borrow check — runs after typecheck succeeds, before comptime/mono.
    // Mode is controlled by the global BORROWCK_MODE (set via --borrowck CLI flag).
    // Off by default; Warn emits warnings; On fails compilation on violations.
    let borrowck_mode = crate::borrowck::get_mode();
    if borrowck_mode != crate::borrowck::BorrowckMode::Off {
        let mut bc = crate::borrowck::BorrowChecker::new(&tc, borrowck_mode);
        bc.check(&program);
        match borrowck_mode {
            crate::borrowck::BorrowckMode::Warn => {
                for w in &bc.warnings {
                    eprintln!("borrow warning: {}", w);
                }
            }
            crate::borrowck::BorrowckMode::On => {
                if !bc.errors.is_empty() {
                    let file = source_path.unwrap_or("<stdin>");
                    return Err(enrich_errors(&bc.errors, source, file));
                }
            }
            crate::borrowck::BorrowckMode::Off => {}
        }
    }

    timer.mark("borrow check");

    // Phase 3A: comptime substitution
    let program = match comptime::substitute(&program) {
        Ok(p) => p,
        Err(errs) => return Err(errs),
    };
    timer.mark("comptime");

    // Monomorphize generics
    let program = mono::monomorphize(&program);
    timer.mark("monomorphize");
    Ok(program)
}

/// Desugar layer/model declarations into structs + impls + constructor functions.
///
/// `layer Dense { w: Tensor, b: Tensor, forward(self, x: Tensor) -> Tensor { ... } }`
/// desugars to:
///   struct Dense { w: Tensor, b: Tensor }
///   impl Dense { pf forward(self: Dense, x: Tensor) -> Tensor { ... } }
///   pf Dense_new(w: Tensor, b: Tensor) -> Dense { Dense { w, b } }  // constructor
///
/// `model MLP { l1: Dense(784, 128), l2: Dense(128, 10), forward(self, x) -> T { ... } }`
/// desugars to:
///   struct MLP { l1: Dense, l2: Dense }
///   impl MLP { pf forward(self: MLP, x: Tensor) -> Tensor { ... } }
///   pf MLP_new() -> MLP { MLP { l1: Dense_new(784, 128), l2: Dense_new(128, 10) } }
fn desugar_layers_models(program: &mut Program) {
    use crate::ast::{Func, ImplDef, Param, StructDef, Type, Expr, Stmt};

    // Desugar layers
    for layer in program.layers.drain(..) {
        // Create struct
        program.structs.push(StructDef {
            name: layer.name.clone(),
            fields: layer.fields.clone(),
            is_pub: layer.is_pub,
            annotations: Vec::new(),
            type_params: Vec::new(),
            line: 0,
        });

        // Create impl block with forward method
        let mut forward = layer.forward.clone();
        forward.is_pub = true;
        program.impls.push(ImplDef {
            struct_name: layer.name.clone(),
            type_params: Vec::new(),
            methods: vec![forward],
        });

        // Create constructor function: LayerName_new(fields...) -> LayerName
        let ctor_name = format!("{}_new", layer.name);
        let ctor_params = layer.fields.clone();
        let ctor_body = vec![Stmt::Return(
            Some(Expr::StructLit {
                name: layer.name.clone(),
                fields: layer.fields.iter().map(|f| {
                    (f.name.clone(), Expr::Ident(f.name.clone()))
                }).collect(),
                spread: None,
            }),
            0,
        )];
        program.funcs.push(Func {
            name: ctor_name,
            type_params: Vec::new(),
            type_param_bounds: Vec::new(),
            const_params: Vec::new(),
            params: ctor_params,
            ret_ty: Type::Named(layer.name.clone()),
            body: ctor_body,
            is_pub: layer.is_pub,
            is_comptime: false,
            declared_effects: Vec::new(),
            has_effect_annotation: false,
            is_interrupt: false,
            annotations: Vec::new(),
            preconditions: Vec::new(),
            postconditions: Vec::new(),
            is_async: false,
            line: 0,
        });
    }

    // Desugar models
    for model in program.models.drain(..) {
        // Create struct with layer fields
        let fields: Vec<Param> = model.layers.iter().map(|(name, layer_type, _)| {
            Param {
                name: name.clone(),
                ty: Type::Named(layer_type.clone()),
                is_pub: false,
                annotations: Vec::new(),
            }
        }).collect();

        program.structs.push(StructDef {
            name: model.name.clone(),
            fields,
            is_pub: model.is_pub,
            annotations: Vec::new(),
            type_params: Vec::new(),
            line: 0,
        });

        // Create impl block with forward method
        let mut forward = model.forward.clone();
        forward.is_pub = true;
        program.impls.push(ImplDef {
            struct_name: model.name.clone(),
            type_params: Vec::new(),
            methods: vec![forward],
        });

        // Create constructor: ModelName_new() -> ModelName
        // Body: ModelName { l1: LayerName_new(args...), l2: LayerName_new(args...), ... }
        let ctor_name = format!("{}_new", model.name);
        let struct_lit = Expr::StructLit {
            name: model.name.clone(),
            fields: model.layers.iter().map(|(field_name, layer_type, ctor_args)| {
                let mut args = Vec::new();
                for arg in ctor_args {
                    // Try to parse as int
                    if let Ok(n) = arg.parse::<i64>() {
                        args.push(Expr::IntLit(n));
                    } else {
                        args.push(Expr::Ident(arg.clone()));
                    }
                }
                let layer_ctor = format!("{}_new", layer_type);
                (field_name.clone(), Expr::Call {
                    callee: layer_ctor,
                    args,
                })
            }).collect(),
            spread: None,
        };
        let ctor_body = vec![Stmt::Return(Some(struct_lit), 0)];
        program.funcs.push(Func {
            name: ctor_name,
            type_params: Vec::new(),
            type_param_bounds: Vec::new(),
            const_params: Vec::new(),
            params: Vec::new(),
            ret_ty: Type::Named(model.name.clone()),
            body: ctor_body,
            is_pub: model.is_pub,
            is_comptime: false,
            declared_effects: Vec::new(),
            has_effect_annotation: false,
            is_interrupt: false,
            annotations: Vec::new(),
            preconditions: Vec::new(),
            postconditions: Vec::new(),
            is_async: false,
            line: 0,
        });
    }
}

/// Phase 8B: Desugar ECS components, systems, state machines, and event handlers
/// into regular Fides constructs (structs, functions, enums, match statements).
fn desugar_phase8b(program: &mut Program) {
    use crate::ast::{Func, Param, StructDef, EnumDef, EnumVariant, Type, Expr, Stmt, MatchArm, Pattern};

    let make_func = |name: String, params: Vec<Param>, ret_ty: Type, body: Vec<Stmt>, is_pub: bool| Func {
        name,
        type_params: Vec::new(),
        type_param_bounds: Vec::new(),
        const_params: Vec::new(),
        params,
        ret_ty,
        body,
        is_pub,
        is_comptime: false,
        declared_effects: Vec::new(),
        has_effect_annotation: false,
        is_interrupt: false,
        annotations: Vec::new(),
        preconditions: Vec::new(),
        postconditions: Vec::new(),
        is_async: false,
        line: 0,
    };

    // ── F18: Desugar components → structs ──
    for comp in program.components.drain(..) {
        program.structs.push(StructDef {
            name: comp.name.clone(),
            fields: comp.fields.clone(),
            is_pub: comp.is_pub,
            annotations: Vec::new(),
            type_params: Vec::new(),
            line: 0,
        });
    }

    // ── F20: Desugar event handlers → functions ──
    for eh in program.event_handlers.drain(..) {
        let func_name = format!("__on_{}", eh.event_name);
        let mut params = Vec::new();
        params.extend(eh.params.clone());
        program.funcs.push(make_func(
            func_name,
            params,
            Type::Void,
            eh.body.clone(),
            eh.is_pub,
        ));
    }

    // ── F19: Desugar state machines → enum + initial/handle functions ──
    for sm in program.state_machines.drain(..) {
        let sm_name = sm.name.clone();

        // Create enum with one variant per state (no data)
        let variants: Vec<EnumVariant> = sm.states.iter().map(|s| EnumVariant {
            name: s.name.clone(),
            data: None,
        }).collect();
        program.enums.push(EnumDef {
            name: sm_name.clone(),
            variants,
            type_params: Vec::new(),
            is_pub: sm.is_pub,
            line: 0,
        });

        // Create <SM>_initial() function — returns first state
        let first_state = sm.states.first().map(|s| s.name.clone()).unwrap_or("Error".to_string());
        let initial_name = format!("{}_initial", sm_name);
        program.funcs.push(make_func(
            initial_name,
            vec![],
            Type::Named(sm_name.clone()),
            vec![Stmt::Return(Some(Expr::EnumLit {
                enum_name: sm_name.clone(),
                variant: first_state.clone(),
                args: Vec::new(),
            }), 0)],
            sm.is_pub,
        ));

        // Create <SM>_handle(state, event) -> state function
        let handle_name = format!("{}_handle", sm_name);
        // Build match arms: one per state, each matching event → target
        let mut arms: Vec<MatchArm> = Vec::new();
        for state in &sm.states {
            // Pattern: StateName
            let pattern = Pattern::EnumVariant {
                enum_name: sm_name.clone(),
                variant: state.name.clone(),
                bindings: Vec::new(),
            };
            // Body: match on event string
            let mut event_arms: Vec<MatchArm> = Vec::new();
            for trans in &state.transitions {
                event_arms.push(MatchArm {
                    pattern: Pattern::StrLit(trans.event.clone()),
                    guard: None,
                    body: vec![Stmt::Return(Some(Expr::EnumLit {
                        enum_name: sm_name.clone(),
                        variant: trans.target.clone(),
                        args: Vec::new(),
                    }), 0)],
                });
            }
            // Default arm: return current state (no transition)
            event_arms.push(MatchArm {
                pattern: Pattern::Wildcard,
                guard: None,
                body: vec![Stmt::Return(Some(Expr::Ident("__state".to_string())), 0)],
            });
            let body = vec![Stmt::Match {
                expr: Expr::Ident("__event_type".to_string()),
                arms: event_arms,
                line: 0,
            }];
            arms.push(MatchArm {
                pattern,
                guard: None,
                body,
            });
        }
        // Default arm for unknown state
        arms.push(MatchArm {
            pattern: Pattern::Wildcard,
            guard: None,
            body: vec![Stmt::Return(Some(Expr::Ident("__state".to_string())), 0)],
        });

        program.funcs.push(make_func(
            handle_name,
            vec![
                Param {
                    name: "__state".to_string(),
                    ty: Type::Named(sm_name.clone()),
                    is_pub: false,
                annotations: Vec::new(),
                },
                Param {
                    name: "__event_type".to_string(),
                    ty: Type::Str,
                    is_pub: false,
                annotations: Vec::new(),
                },
            ],
            Type::Named(sm_name.clone()),
            vec![Stmt::Match {
                expr: Expr::Ident("__state".to_string()),
                arms,
                line: 0,
            }],
            sm.is_pub,
        ));
    }

    // ── F18: Desugar systems → functions (query statements stay as Stmt::Query) ──
    for sys in program.systems.drain(..) {
        let mut params = Vec::new();
        params.extend(sys.params.clone());
        program.funcs.push(make_func(
            sys.name.clone(),
            params,
            Type::Void,
            sys.body.clone(),
            sys.is_pub,
        ));
    }

    // ── F18: Desugar query statements → loops over entities ──
    desugar_query_stmts_in_program(program);
}

/// Recursively desugar all `Stmt::Query` nodes in a program's function bodies.
fn desugar_query_stmts_in_program(program: &mut Program) {
    for func in &mut program.funcs {
        desugar_query_stmts(&mut func.body);
    }
    for imp in &mut program.impls {
        for m in &mut imp.methods {
            desugar_query_stmts(&mut m.body);
        }
    }
}

fn desugar_query_stmts(stmts: &mut Vec<crate::ast::Stmt>) {
    use crate::ast::{Stmt, Expr};
    for stmt in stmts.iter_mut() {
        match stmt {
            Stmt::Query { components, body, .. } => {
                desugar_query_stmts(body);
                // Build: for entity in 0..__ecs_entity_count() { if has_all { body } }
                let entity_var = "entity".to_string();
                let mut cond: Option<Expr> = None;
                for comp in components {
                    let check = Expr::Binary {
                        op: crate::ast::BinOp::Neq,
                        left: Box::new(Expr::Call {
                            callee: "__ecs_has".to_string(),
                            args: vec![
                                Expr::StringLit(comp.clone()),
                                Expr::Ident(entity_var.clone()),
                            ],
                        }),
                        right: Box::new(Expr::IntLit(0)),
                    };
                    cond = Some(match cond {
                        None => check,
                        Some(prev) => Expr::Binary {
                            op: crate::ast::BinOp::And,
                            left: Box::new(prev),
                            right: Box::new(check),
                        },
                    });
                }
                let if_stmt = Stmt::If {
                    cond: cond.unwrap_or(Expr::BoolLit(true)),
                    then_block: body.clone(),
                    else_block: None,
                    line: 0,
                };
                let for_stmt = Stmt::For {
                    var: entity_var,
                    iterator: Expr::Range {
                        start: Box::new(Expr::IntLit(0)),
                        end: Box::new(Expr::Call {
                            callee: "__ecs_entity_count".to_string(),
                            args: Vec::new(),
                        }),
                        inclusive: false,
                    },
                    body: vec![if_stmt],
                    line: 0,
                };
                *stmt = for_stmt;
            }
            Stmt::If { then_block, else_block, .. } => {
                desugar_query_stmts(then_block);
                if let Some(eb) = else_block {
                    desugar_query_stmts(eb);
                }
            }
            Stmt::While { body, .. } => desugar_query_stmts(body),
            Stmt::For { body, .. } => desugar_query_stmts(body),
            Stmt::Loop { body, .. } => desugar_query_stmts(body),
            Stmt::Match { arms, .. } => {
                for arm in arms {
                    desugar_query_stmts(&mut arm.body);
                }
            }
            Stmt::Defer(body, _) => desugar_query_stmts(body),
            Stmt::Handle { body, handlers, .. } => {
                desugar_query_stmts(body);
                for h in handlers {
                    desugar_query_stmts(&mut h.body);
                }
            }
            Stmt::RegionBlock { body, .. } => desugar_query_stmts(body),
            Stmt::Sandbox { body, .. } => desugar_query_stmts(body),
            Stmt::Unsafe { body, .. } => desugar_query_stmts(body),
            Stmt::Txn { body, .. } => desugar_query_stmts(body),
            Stmt::ComptimeGen { block, .. } => desugar_query_stmts(block),
            Stmt::GradBlock { body, .. } => desugar_query_stmts(body),
            _ => {}
        }
    }
}

/// Phase 3B.1: Fill in default trait methods.
fn fill_default_trait_methods(program: &mut Program) {
    use crate::ast::{Func, Param, Type};

    let trait_map: HashMap<String, &crate::ast::TraitDef> = program.traits.iter()
        .map(|t| (t.name.clone(), t))
        .collect();

    for ti in program.trait_impls.iter_mut() {
        let trait_def = match trait_map.get(&ti.trait_name) {
            Some(t) => t,
            None => continue,
        };

        let provided: HashSet<String> = ti.methods.iter().map(|m| m.name.clone()).collect();

        for tm in &trait_def.methods {
            if provided.contains(&tm.name) {
                continue;
            }
            let default_body = match &tm.default_body {
                Some(b) => b.clone(),
                None => continue,
            };

            let self_type = Type::Named(ti.type_name.clone());
            let params: Vec<Param> = tm.params.iter().map(|p| {
                if p.name == "self" {
                    Param { name: p.name.clone(), ty: self_type.clone(), is_pub: false, annotations: Vec::new() }
                } else {
                    p.clone()
                }
            }).collect();

            ti.methods.push(Func {
                name: tm.name.clone(),
                type_params: Vec::new(),
                type_param_bounds: Vec::new(),
                const_params: Vec::new(),
                params,
                ret_ty: tm.ret_ty.clone(),
                body: default_body,
                is_pub: tm.is_pub,
                is_comptime: false,
                declared_effects: Vec::new(),
                has_effect_annotation: false,
                is_interrupt: false,
            annotations: Vec::new(),
            preconditions: Vec::new(),
            postconditions: Vec::new(),
            is_async: false,
            line: 0,
            });

        }
    }
}

/// Report top-level items defined in more than one (non-stdlib) module.
/// Functions (even within one module) and consts conflict on name alone; structs and enums conflict only
/// when their definitions differ (identical re-declarations are tolerated).
/// The user's program may define a function whose name an imported module
/// also defines. The imported copy is renamed `module__name`, and calls inside
/// the imported modules follow it: they cannot see the user's definitions,
/// so every caller keeps the function it was written against. A name defined
/// by two imported modules stays a conflict (find_module_conflicts).
///
/// A name two imported modules define is renamed in each, and `module::name`
/// in the program picks one; calls inside a module keep its own copy, or the
/// copy of the module it imports.
fn qualify_shadowed_imports(imported: &mut [(String, Program)], user: &mut Program, core: &Program) {
    let is_cfg = |f: &crate::ast::Func| f.annotations.iter().any(|a| a.name == "cfg");
    let user_funcs: HashSet<&str> = user.funcs.iter()
        .filter(|f| !is_cfg(f))
        .map(|f| f.name.as_str())
        .collect();
    let mut definers: HashMap<String, Vec<usize>> = HashMap::new();
    for (i, (_, prog)) in imported.iter().enumerate() {
        for f in &prog.funcs {
            if !is_cfg(f) && user_funcs.contains(f.name.as_str()) {
                definers.entry(f.name.clone()).or_default().push(i);
            }
        }
    }
    let mut renames: HashMap<String, String> = HashMap::new();
    for (name, mods) in &definers {
        if mods.len() == 1 {
            let module = imported[mods[0]].0.replace("::", "__");
            renames.insert(name.clone(), format!("{}__{}", module, name));
        }
    }
    let qualified_name = |module: &str, name: &str| format!("{}__{}", module.replace("::", "__"), name);
    // Names several imported modules define: every copy is renamed
    let mut count: HashMap<String, usize> = HashMap::new();
    for (_, prog) in imported.iter() {
        for f in prog.funcs.iter().filter(|f| !is_cfg(f)) {
            *count.entry(f.name.clone()).or_insert(0) += 1;
            // A private helper named like a core function stays the module's own
            if !f.is_pub && core.funcs.iter().any(|c| c.name == f.name) {
                *count.entry(f.name.clone()).or_insert(0) += 1;
            }
        }
    }
    let own: Vec<(String, Vec<String>, Vec<String>)> = imported.iter().map(|(module, prog)| {
        let names: Vec<String> = prog.funcs.iter().filter(|f| !is_cfg(f)).map(|f| f.name.clone()).collect();
        let imports: Vec<String> = prog.imports.iter().map(|i| i.path.clone()).collect();
        (module.clone(), names, imports)
    }).collect();
    let is_clash = |name: &str| count.get(name).copied().unwrap_or(0) > 1;
    // `module::name`, by the name the module is imported under
    let aliases: Vec<(String, String)> = user.imports.iter()
        .filter_map(|i| i.alias.clone().map(|a| (a, i.path.clone())))
        .collect();
    let mut qualified: HashMap<String, String> = HashMap::new();
    for call in crate::parser::take_qualified_calls() {
        let Some((seg, name)) = call.rsplit_once("::") else { continue; };
        let path = aliases.iter().find(|(a, _)| a == seg).map_or(seg, |(_, p)| p.as_str());
        let module = own.iter().find(|(m, _, _)| m == path || m.rsplit("::").next() == Some(path));
        match module {
            Some((m, names, _)) if names.iter().any(|n| n == name) => {
                let target = if is_clash(name) {
                    qualified_name(m, name)
                } else {
                    renames.get(name).cloned().unwrap_or_else(|| name.to_string())
                };
                qualified.insert(call.clone(), target);
            }
            None if seg == "core" => { qualified.insert(call.clone(), name.to_string()); }
            _ => {}
        }
    }
    if renames.is_empty() && qualified.is_empty() && !count.values().any(|c| *c > 1) {
        return;
    }
    for i in 0..imported.len() {
        let mut map = renames.clone();
        map.extend(qualified.iter().map(|(a, b)| (a.clone(), b.clone())));
        // A name it does not define: the copy of a module it imports
        for path in &own[i].2 {
            if let Some((m, names, _)) = own.iter().find(|(m, _, _)| m == path) {
                for n in names.iter().filter(|n| is_clash(n)) {
                    map.insert(n.clone(), qualified_name(m, n));
                }
            }
        }
        for n in own[i].1.iter().filter(|n| is_clash(n)) {
            map.insert(n.clone(), qualified_name(&own[i].0, n));
        }
        let prog = &mut imported[i].1;
        let rename_func = |f: &mut crate::ast::Func| {
            f.body = crate::mono::rename_calls(&f.body, &map);
        };
        for f in prog.funcs.iter_mut() {
            if !is_cfg(f) {
                if let Some(q) = map.get(&f.name) {
                    f.name = q.clone();
                }
            }
            rename_func(f);
        }
        for imp in prog.impls.iter_mut() {
            imp.methods.iter_mut().for_each(rename_func);
        }
        for ti in prog.trait_impls.iter_mut() {
            ti.methods.iter_mut().for_each(rename_func);
        }
    }
    if !qualified.is_empty() {
        let rename_func = |f: &mut crate::ast::Func| {
            f.body = crate::mono::rename_calls(&f.body, &qualified);
        };
        user.funcs.iter_mut().for_each(rename_func);
        for imp in user.impls.iter_mut() {
            imp.methods.iter_mut().for_each(rename_func);
        }
        for ti in user.trait_impls.iter_mut() {
            ti.methods.iter_mut().for_each(rename_func);
        }
    }
}

/// `cap Sub: Super { .. }`: a subtrait inherits its supertraits' methods
/// (transitively, supertrait methods first), so an impl of Sub must provide
/// them and a `dyn Sub` vtable carries them. A method Sub redeclares keeps
/// Sub's signature. Returns an error for each supertrait that is not defined.
fn inherit_supertrait_methods(
    stdlib: &Program,
    imported: &mut [(String, Program)],
    user: &mut Program,
) -> Vec<String> {
    fn collect(
        name: &str,
        defs: &HashMap<String, crate::ast::TraitDef>,
        seen: &mut HashSet<String>,
        out: &mut Vec<crate::ast::TraitMethod>,
    ) {
        if !seen.insert(name.to_string()) {
            return;
        }
        if let Some(t) = defs.get(name) {
            for s in &t.supertraits {
                collect(s, defs, seen, out);
            }
            for m in &t.methods {
                match out.iter().position(|o| o.name == m.name) {
                    Some(i) => out[i] = m.clone(),
                    None => out.push(m.clone()),
                }
            }
        }
    }
    let mut defs: HashMap<String, crate::ast::TraitDef> = HashMap::new();
    for t in stdlib.traits.iter()
        .chain(imported.iter().flat_map(|(_, p)| p.traits.iter()))
        .chain(user.traits.iter())
    {
        defs.insert(t.name.clone(), t.clone());
    }
    let mut errors = Vec::new();
    for t in defs.values() {
        for s in &t.supertraits {
            if !defs.contains_key(s) {
                errors.push(format!("Type error: trait '{}' is not defined (supertrait of '{}')", s, t.name));
            }
        }
    }
    if !errors.is_empty() || !defs.values().any(|t| !t.supertraits.is_empty()) {
        return errors;
    }
    let flatten = |p: &mut Program| {
        for t in p.traits.iter_mut() {
            if !t.supertraits.is_empty() {
                let mut out = Vec::new();
                collect(&t.name, &defs, &mut HashSet::new(), &mut out);
                t.methods = out;
            }
        }
    };
    for (_, p) in imported.iter_mut() {
        flatten(p);
    }
    flatten(user);
    errors
}

fn find_module_conflicts(modules: &[(&String, &Program)]) -> Vec<String> {
    use std::collections::HashMap;
    let mut errors = Vec::new();
    let mut funcs: HashMap<&str, &str> = HashMap::new();
    let mut consts: HashMap<&str, &str> = HashMap::new();
    let mut types: HashMap<&str, (&str, String)> = HashMap::new();
    for (module, prog) in modules {
        for f in &prog.funcs {
            // Platform alternatives selected by @cfg are filtered later.
            if f.annotations.iter().any(|a| a.name == "cfg") {
                continue;
            }
            if let Some(prev) = funcs.insert(&f.name, module) {
                errors.push(if prev == module.as_str() {
                    format!("Duplicate definition: function '{}' is defined twice in module '{}' (line {})",
                        f.name, module, f.line)
                } else {
                    format!("Duplicate definition: function '{}' is defined in both module '{}' and module '{}' (line {})",
                        f.name, prev, module, f.line)
                });
            }
        }
        for c in &prog.consts {
            if let Some(prev) = consts.insert(&c.name, module) {
                if prev != module.as_str() {
                    errors.push(format!(
                        "Duplicate definition: const '{}' is defined in both module '{}' and module '{}'",
                        c.name, prev, module
                    ));
                }
            }
        }
        let shapes = prog.structs.iter()
            .map(|s| (s.name.as_str(), format!("struct{:?}{:?}", s.type_params, s.fields)))
            .chain(prog.enums.iter()
                .map(|e| (e.name.as_str(), format!("enum{:?}{:?}", e.type_params, e.variants))));
        for (name, shape) in shapes {
            match types.get(name) {
                Some((prev, prev_shape)) if *prev != module.as_str() && *prev_shape != shape => {
                    errors.push(format!(
                        "Duplicate definition: type '{}' is defined differently in module '{}' and module '{}'",
                        name, prev, module
                    ));
                }
                Some(_) => {}
                None => { types.insert(name, (module, shape)); }
            }
        }
    }
    errors
}

/// Extract `use <path>;` import paths from a token stream. Used by the
/// module pre-scan: a full pre-parse can fail (e.g. a struct literal of a
/// type only a dependency defines), and a failed pre-parse used to hide the
/// module's own `use` lines, so it loaded without its dependencies.
fn imports_from_tokens(toks: &[Token]) -> Vec<String> {
    let mut out = Vec::new();
    let mut i = 0;
    while i < toks.len() {
        if toks[i].kind == TokenKind::Use {
            i += 1;
            let mut path = String::new();
            while i < toks.len() {
                match &toks[i].kind {
                    TokenKind::Ident(n) => {
                        if !path.is_empty() {
                            path.push_str("::");
                        }
                        path.push_str(n);
                    }
                    TokenKind::DoubleColon => {}
                    _ => break,
                }
                i += 1;
            }
            if !path.is_empty() {
                out.push(path);
            }
            // Skip the rest of the use statement (as-alias, with-caps) to ';'
            while i < toks.len() && toks[i].kind != TokenKind::Semicolon {
                i += 1;
            }
        } else {
            i += 1;
        }
    }
    out
}

fn merge_programs(stdlib: Program, user: Program) -> Program {
    let user_func_names: std::collections::HashSet<String> =
        user.funcs.iter().map(|f| f.name.clone()).collect();
    let user_struct_names: std::collections::HashSet<String> =
        user.structs.iter().map(|s| s.name.clone()).collect();
    let user_enum_names: std::collections::HashSet<String> =
        user.enums.iter().map(|e| e.name.clone()).collect();
    let user_const_names: std::collections::HashSet<String> =
        user.consts.iter().map(|c| c.name.clone()).collect();
    let user_alias_names: std::collections::HashSet<String> =
        user.type_aliases.iter().map(|t| t.name.clone()).collect();
    let user_impl_keys: std::collections::HashSet<(String, Vec<String>)> =
        user.impls.iter().map(|i| (i.struct_name.clone(), i.type_params.clone())).collect();

    let mut merged = user;

    // Add stdlib items that don't conflict with user definitions
    for f in stdlib.funcs {
        if !user_func_names.contains(&f.name) {
            merged.funcs.push(f);
        }
    }
    for s in stdlib.structs {
        if !user_struct_names.contains(&s.name) {
            merged.structs.push(s);
        }
    }
    for e in stdlib.enums {
        if !user_enum_names.contains(&e.name) {
            merged.enums.push(e);
        }
    }
    for c in stdlib.consts {
        if !user_const_names.contains(&c.name) {
            merged.consts.push(c);
        }
    }
    for t in stdlib.type_aliases {
        if !user_alias_names.contains(&t.name) {
            merged.type_aliases.push(t);
        }
    }
    for i in stdlib.impls {
        let key = (i.struct_name.clone(), i.type_params.clone());
        if !user_impl_keys.contains(&key) {
            merged.impls.push(i);
        }
    }

    // Merge traits (user wins on name conflicts)
    let user_trait_names: std::collections::HashSet<String> =
        merged.traits.iter().map(|t| t.name.clone()).collect();
    for t in stdlib.traits {
        if !user_trait_names.contains(&t.name) {
            merged.traits.push(t);
        }
    }

    // Merge trait impls (user wins on (trait, type) conflicts)
    let user_trait_impl_keys: std::collections::HashSet<(String, String)> =
        merged.trait_impls.iter().map(|ti| (ti.trait_name.clone(), ti.type_name.clone())).collect();
    for ti in stdlib.trait_impls {
        let key = (ti.trait_name.clone(), ti.type_name.clone());
        if !user_trait_impl_keys.contains(&key) {
            merged.trait_impls.push(ti);
        }
    }

    // Merge globals (user wins on name conflicts)
    let user_global_names: std::collections::HashSet<String> =
        merged.globals.iter().map(|g| g.name.clone()).collect();
    for g in stdlib.globals {
        if !user_global_names.contains(&g.name) {
            merged.globals.push(g);
        }
    }

    // Merge extern_decls (user wins on conflicts by pledge_name)
    let user_extern_names: std::collections::HashSet<String> =
        merged.extern_decls.iter().map(|e| e.pledge_name.clone()).collect();
    for e in stdlib.extern_decls {
        if !user_extern_names.contains(&e.pledge_name) {
            merged.extern_decls.push(e);
        }
    }

    merged
}

pub fn compile(source: &str) -> Result<CompileResult, Vec<String>> {
    let program = build_program(source)?;

    // Code generation
    let mut codegen = CodeGen::new();
    let assembly = codegen.generate(&program);

    Ok(CompileResult { assembly })
}

pub fn lower_to_ir(source: &str) -> Result<String, Vec<String>> {
    let program = build_program(source)?;

    // Lower to IR
    let module = lower::lower(&program);

    Ok(module.to_string())
}

/// Lower source to an IR module (for verification and analysis).
pub fn lower_to_ir_module(source: &str) -> Result<crate::ir::IrModule, Vec<String>> {
    let program = build_program(source)?;
    Ok(lower::lower(&program))
}

/// Lower source to PIR L2 (for hot-reload change detection).
/// Returns the L2 module which can be compared across reloads.
pub fn lower_to_l2(source: &str, source_path: &str) -> Result<crate::pir::L2Module, Vec<String>> {
    let program = build_program_with_path(source, Some(source_path))?;
    let module = lower::lower(&program);
    let l1 = pir::lower_ir_to_l1(&module);
    let l2 = pir::lower_l1_to_l2(&l1);
    Ok(l2)
}

pub fn lex(source: &str) -> Vec<String> {
    let mut lexer = Lexer::new(source);
    lexer
        .tokenize()
        .iter()
        .map(|t| format!("  {:>4}:{:<3} {:?}", t.line, t.col, t.kind))
        .collect()
}

pub fn parse_to_ast(source: &str) -> Result<String, String> {
    let stdlib = parse_source(STDLIB_CORE).map_err(|e| e.join("\n"))?;
    let struct_names: Vec<String> = stdlib.structs.iter().map(|s| s.name.clone()).collect();
    let enum_names: Vec<String> = stdlib.enums.iter().map(|e| e.name.clone()).collect();
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    let mut parser = Parser::with_names(tokens, struct_names, enum_names);
    let user = parser.parse()?;
    let program = merge_programs(stdlib, user);
    Ok(format!("{:#?}", program))
}

/// Parse source WITHOUT merging stdlib — for self-host parser differential testing.
/// Uses stdlib name hints for the parser but outputs only the user's AST.
pub fn parse_to_ast_raw(source: &str) -> Result<String, String> {
    let stdlib = parse_source(STDLIB_CORE).map_err(|e| e.join("\n"))?;
    let struct_names: Vec<String> = stdlib.structs.iter().map(|s| s.name.clone()).collect();
    let enum_names: Vec<String> = stdlib.enums.iter().map(|e| e.name.clone()).collect();
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    let mut parser = Parser::with_names(tokens, struct_names, enum_names);
    let user = parser.parse()?;
    Ok(format!("{:#?}", user))
}

/// Parse source WITHOUT merging stdlib, output in flat format for differential testing.
pub fn parse_to_ast_flat_raw(source: &str) -> Result<String, String> {
    let stdlib = parse_source(STDLIB_CORE).map_err(|e| e.join("\n"))?;
    let struct_names: Vec<String> = stdlib.structs.iter().map(|s| s.name.clone()).collect();
    let enum_names: Vec<String> = stdlib.enums.iter().map(|e| e.name.clone()).collect();
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    let mut parser = Parser::with_names(tokens, struct_names, enum_names);
    let user = parser.parse()?;
    Ok(crate::flat_ast::program_flat(&user))
}

/// Get diagnostics (errors) for a source file — used by LSP.
/// Returns a list of (line, column, message) tuples.
pub fn get_diagnostics(source: &str, source_path: Option<&str>) -> Vec<(usize, usize, String)> {
    match build_program_with_path(source, source_path) {
        Ok(_) => Vec::new(),
        Err(errors) => {
            errors.iter().map(|e| {
                // Parse error format: "Error:line:col: message" or "Type error (line X): message"
                // Try to extract line and column from the error string
                let (line, col, msg) = parse_error_position(e);
                (line, col, msg)
            }).collect()
        }
    }
}

/// Build a program and typechecker for LSP use (completion, hover, goto-definition).
/// Unlike `build_program_with_path`, this does NOT fail on type errors — it
/// registers all symbols that were successfully parsed so the LSP can provide
/// completions and hover info even for partially-correct code.
/// Returns (Program, TypeChecker) with symbol tables populated.
pub fn build_program_for_lsp(source: &str) -> (Program, TypeChecker) {
    // Use cached stdlib (parsed once, reused across all LSP requests)
    let stdlib = get_cached_stdlib();
    let stdlib_module = stdlib.module.clone().unwrap_or_else(|| "core".to_string());

    // Extract stdlib struct/enum names so the user parser recognizes them
    let struct_names: Vec<String> = stdlib.structs.iter().map(|s| s.name.clone()).collect();
    let enum_names: Vec<String> = stdlib.enums.iter().map(|e| e.name.clone()).collect();

    // Parse user code (tolerate errors — we still want partial symbols)
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    let mut parser = Parser::with_names(tokens, struct_names, enum_names);
    let user = parser.parse().unwrap_or_default();
    let user_module = user.module.clone().unwrap_or_else(|| "main".to_string());

    // Merge programs (simple merge — no desugaring/comptime for LSP)
    let mut program = Program {
        module: Some(user_module.clone()),
        ..Default::default()
    };

    let mut tc = TypeChecker::new();
    tc.register_program(&stdlib, &stdlib_module);
    tc.register_program(&user, &user_module);

    // Copy user items into the merged program for the LSP to traverse
    for f in &user.funcs { program.funcs.push(f.clone()); }
    for s in &user.structs { program.structs.push(s.clone()); }
    for e in &user.enums { program.enums.push(e.clone()); }
    for c in &user.consts { program.consts.push(c.clone()); }
    for ta in &user.type_aliases { program.type_aliases.push(ta.clone()); }
    for i in &user.impls { program.impls.push(i.clone()); }
    for ti in &user.trait_impls { program.trait_impls.push(ti.clone()); }
    program.imports = user.imports.clone();
    program.traits = user.traits.clone();

    (program, tc)
}

/// Parse an error string to extract (line, column, message).
fn parse_error_position(error: &str) -> (usize, usize, String) {
    // An enriched error: "error[E040]: <message>", then the source around it
    let error = error.lines().find(|l| !l.trim().is_empty()).unwrap_or(error);
    let error = match error.find("]: ") {
        Some(i) if error.starts_with("error[") => &error[i + 3..],
        _ => error,
    };
    // Format 1: "Error:line:col: message"
    if let Some(rest) = error.strip_prefix("Error:") {
        let parts: Vec<&str> = rest.splitn(3, ':').collect();
        if parts.len() >= 3 {
            let line = parts[0].parse::<usize>().unwrap_or(1);
            let col = parts[1].parse::<usize>().unwrap_or(1);
            return (line, col, parts[2].trim().to_string());
        }
    }
    // Format 2: "Type error (line X): message" or "Type error:line:col: message"
    if error.starts_with("Type error") {
        if let Some(start) = error.find("(line ") {
            let rest = &error[start + 6..];
            let digits: String = rest.chars().take_while(|c| c.is_ascii_digit()).collect();
            if let Ok(line) = digits.parse::<usize>() {
                return (line, 1, error.to_string());
            }
        }
        if let Some(rest) = error.strip_prefix("Type error:") {
            let parts: Vec<&str> = rest.splitn(3, ':').collect();
            if parts.len() >= 3 {
                let line = parts[0].trim().parse::<usize>().unwrap_or(1);
                let col = parts[1].trim().parse::<usize>().unwrap_or(1);
                return (line, col, parts[2].trim().to_string());
            }
        }
    }
    // Format 3: "Parse error at line:col: message"
    if error.starts_with("Parse error at ") {
        let rest = &error[14..];
        let parts: Vec<&str> = rest.splitn(3, ':').collect();
        if parts.len() >= 3 {
            let line = parts[0].parse::<usize>().unwrap_or(1);
            let col = parts[1].parse::<usize>().unwrap_or(1);
            return (line, col, parts[2].trim().to_string());
        }
    }
    (1, 1, error.to_string())
}

pub fn interpret_source(source: &str, verbose: bool) -> Result<(RunResult, Option<String>), Vec<String>> {
    let program = build_program(source)?;

    // Lower to IR
    let module = lower::lower(&program);

    // Interpret
    Ok(interp::interpret(module, verbose, false))
}

pub fn interpret_source_with_path(source: &str, source_path: &str, verbose: bool) -> Result<(RunResult, Option<String>), Vec<String>> {
    interpret_source_with_path_release(source, source_path, verbose, false)
}

/// Run lint checks on source code and return warnings.
/// Returns Ok(warnings) if compilation succeeds, Err(errors) if it fails.
pub fn lint_source(source: &str, source_path: &str) -> Result<Vec<String>, Vec<String>> {
    let _program = build_program_with_path(source, Some(source_path))?;
    // build_program_with_path already runs lints and stores warnings in tc,
    // but we don't have access to tc here. So we re-run lints on the program.
    // We need to reconstruct a typechecker and run just the lint portion.
    // Actually, build_program_with_path runs run_lints internally, but
    // doesn't expose the warnings. Let's use get_diagnostics instead.
    
    // Re-run with a fresh typechecker to get warnings
    let (_program, _tc) = build_program_with_lints(source, Some(source_path))?;
    Ok(_tc.warnings)
}

/// Build program and return both the program and the typechecker (with warnings).
fn build_program_with_lints(source: &str, source_path: Option<&str>) -> Result<(Program, TypeChecker), Vec<String>> {
    // Parse user code
    let mut lex = Lexer::new(source);
    let toks = lex.tokenize();
    let lexer_errors = lex.errors.clone();
    if !lexer_errors.is_empty() {
        return Err(lexer_errors);
    }
    let mut p = Parser::new(toks);
    let user = p.parse().map_err(|e| vec![e])?;

    // Load imports
    let mut imported_modules: Vec<(String, Program)> = Vec::new();
    if let Some(src_path) = source_path {
        let base_dir = std::path::Path::new(src_path)
            .parent()
            .unwrap_or(std::path::Path::new("."));

        for import in &user.imports {
            if import.path == "core" { continue; }
            let path_str = import.path.replace("::", "/");
            let candidates = [
                base_dir.join(format!("{}.fd", path_str)),
                base_dir.join(format!("{}/mod.fd", path_str)),
                base_dir.join("fides_modules").join(format!("{}.fd", path_str)),
                base_dir.join("fides_modules").join(format!("{}/mod.fd", path_str)),
                std::path::Path::new("stdlib").join(format!("{}.fd", path_str)),
                std::path::Path::new("stdlib").join(format!("{}/mod.fd", path_str)),
            ];

            let mut found = None;
            for candidate in candidates.iter().chain(installed_stdlib_candidates(&path_str).iter()) {
                if candidate.exists() {
                    found = Some(candidate.clone());
                    break;
                }
                // A file created here later would change this import.
                crate::inc::record_absent(candidate);
            }

            if let Some(file_path) = found {
                let module_source = std::fs::read_to_string(&file_path)
                    .map_err(|e| vec![format!("Error reading '{}': {}", file_path.display(), e)])?;
                crate::inc::record_file(&file_path, &module_source);
                let mut lex2 = Lexer::new(&module_source);
                let toks2 = lex2.tokenize();
                let mut p2 = Parser::new(toks2);
                let imported = p2.parse().map_err(|e| vec![e])?;
                let module_name = imported.module.clone()
                    .unwrap_or_else(|| import.path.clone());
                imported_modules.push((module_name, imported));
            }
        }
    }

    // Load core stdlib
    let core_source = include_str!("../stdlib/core.fd");
    let mut lex_core = Lexer::new(core_source);
    let toks_core = lex_core.tokenize();
    let mut p_core = Parser::new(toks_core);
    let core_program = p_core.parse().map_err(|e| vec![e])?;

    // Merge programs
    let user_module = user.module.clone().unwrap_or_else(|| "main".to_string());
    let mut program = Program {
        module: Some(user_module.clone()),
        ..Default::default()
    };

    // Register core first
    let mut tc = TypeChecker::new();
    tc.register_program(&core_program, "core");

    // Register imported modules
    for (mod_name, mod_prog) in &imported_modules {
        tc.register_program(mod_prog, mod_name);
        for f in &mod_prog.funcs { program.funcs.push(f.clone()); }
        for s in &mod_prog.structs { program.structs.push(s.clone()); }
        for e in &mod_prog.enums { program.enums.push(e.clone()); }
        for c in &mod_prog.consts { program.consts.push(c.clone()); }
        for ta in &mod_prog.type_aliases { program.type_aliases.push(ta.clone()); }
        for i in &mod_prog.impls { program.impls.push(i.clone()); }
        for ti in &mod_prog.trait_impls { program.trait_impls.push(ti.clone()); }
    }

    // Register user program
    tc.register_program(&user, &user_module);
    for f in &user.funcs { program.funcs.push(f.clone()); }
    for s in &user.structs { program.structs.push(s.clone()); }
    for e in &user.enums { program.enums.push(e.clone()); }
    for c in &user.consts { program.consts.push(c.clone()); }
    for ta in &user.type_aliases { program.type_aliases.push(ta.clone()); }
    for i in &user.impls { program.impls.push(i.clone()); }
    for ti in &user.trait_impls { program.trait_impls.push(ti.clone()); }
    program.imports = user.imports.clone();
    program.extern_decls = user.extern_decls.clone();

    // Type check
    tc.current_module = user_module.clone();
    tc.collect_capabilities(&user);
    tc.check_annotation_validity(&program);
    tc.check_bodies(&program);
    if !tc.errors.is_empty() {
        let file = source_path.unwrap_or("<stdin>");
        return Err(enrich_errors(&tc.errors, source, file));
    }
    let escape_errors = crate::escape::check(&program);
    if !escape_errors.is_empty() {
        let file = source_path.unwrap_or("<stdin>");
        return Err(enrich_errors(&escape_errors, source, file));
    }
    let secret_errors = crate::secrecy::check(&program);
    if !secret_errors.is_empty() {
        let file = source_path.unwrap_or("<stdin>");
        return Err(enrich_errors(&secret_errors, source, file));
    }

    // Run lints
    tc.run_lints(&program);

    Ok((program, tc))
}

pub fn interpret_source_with_path_release(source: &str, source_path: &str, verbose: bool, release: bool) -> Result<(RunResult, Option<String>), Vec<String>> {
    interpret_source_with_options(source, source_path, verbose, release, 1000)
}

/// Interpret with configurable max_recursion (SH-1.4).
/// max_recursion of 0 means unlimited.
pub fn interpret_source_with_options(source: &str, source_path: &str, verbose: bool, release: bool, max_recursion: usize) -> Result<(RunResult, Option<String>), Vec<String>> {
    interpret_source_traced(source, source_path, verbose, release, max_recursion, false)
}

/// Interpret with --trace flag (SH-1.2). Prints per-stage timing to stderr.
pub fn interpret_source_traced(source: &str, source_path: &str, verbose: bool, release: bool, max_recursion: usize, trace: bool) -> Result<(RunResult, Option<String>), Vec<String>> {
    interpret_source_traced_full(source, source_path, verbose, release, max_recursion, 0, trace)
}

/// Full version with max_steps support.
pub fn interpret_source_traced_full(source: &str, source_path: &str, verbose: bool, release: bool, max_recursion: usize, max_steps: u64, trace: bool) -> Result<(RunResult, Option<String>), Vec<String>> {
    interpret_source_traced_full2(source, source_path, verbose, release, max_recursion, max_steps, 0, trace)
}

/// Full version with max_steps and max_memory support.
pub fn interpret_source_traced_full2(source: &str, source_path: &str, verbose: bool, release: bool, max_recursion: usize, max_steps: u64, max_memory: u64, trace: bool) -> Result<(RunResult, Option<String>), Vec<String>> {
    use std::time::Instant;

    let t0 = Instant::now();
    let program = build_program_with_path(source, Some(source_path))?;
    let t1 = Instant::now();
    if trace { eprintln!("[trace] Frontend (lex+parse+typecheck+borrowck+comptime+mono): {:.2}ms", t1.duration_since(t0).as_secs_f64() * 1000.0); }

    // Lower to IR
    let t2 = Instant::now();
    let module = lower::lower(&program);
    let t3 = Instant::now();
    if trace { eprintln!("[trace] Lower (AST → IR): {:.2}ms, {} functions", t3.duration_since(t2).as_secs_f64() * 1000.0, module.functions.len()); }

    // Interpret
    let t4 = Instant::now();
    let result = interp::interpret_with_options_full2(module, verbose, release, max_recursion, max_steps, max_memory);
    let t5 = Instant::now();
    if trace { eprintln!("[trace] Interpreter: {:.2}ms", t5.duration_since(t4).as_secs_f64() * 1000.0); }

    if trace { eprintln!("[trace] Total: {:.2}ms", t5.duration_since(t0).as_secs_f64() * 1000.0); }

    Ok(result)
}

/// Interpret with trace recording enabled (for post-mortem debugging).
/// Returns the run result, stack trace string, and the execution trace.
pub fn interpret_source_with_trace(source: &str, source_path: &str, verbose: bool, _release: bool) -> Result<(RunResult, Option<String>, Vec<interp::TraceEntry>), Vec<String>> {
    let program = build_program_with_path(source, Some(source_path))?;
    let module = lower::lower(&program);
    let mut interp = interp::Interpreter::new(module);
    if verbose {
        // verbose() takes self by value, so we need to call it before other methods
        interp = interp.verbose();
    }
    interp.enable_recording();
    let result = interp.run();
    let trace = interp.get_trace().to_vec();
    let stack_trace = interp.format_panic_trace();
    Ok((result, stack_trace, trace))
}

/// Build source to x86_64 assembly (Stage 2 — no C runtime)
pub fn build_source(source: &str) -> Result<String, Vec<String>> {
    let program = build_program(source)?;

    // Lower to IR
    let module = lower::lower(&program);

    // Generate x86_64 assembly
    Ok(x86::generate_asm(&module))
}

/// Compile to C source code, then compile with gcc/clang to native binary
pub fn ccompile_source_with_path(source: &str, source_path: &str) -> Result<String, Vec<String>> {
    ccompile_source_traced(source, source_path, false)
}

/// C compile with --trace flag (SH-1.2). Prints per-stage timing to stderr.
pub fn ccompile_source_traced(source: &str, source_path: &str, trace: bool) -> Result<String, Vec<String>> {
    ccompile_source_debugged(source, source_path, trace, false)
}

/// `ccompile_source_traced`, plus `--debug` (`debug = true`): the generated
/// C carries `#line` directives back to the .fd source, so compiling it
/// with `-g` gives debuggers source lines.
pub fn ccompile_source_debugged(source: &str, source_path: &str, trace: bool, debug: bool) -> Result<String, Vec<String>> {
    use std::time::Instant;

    let t0 = Instant::now();
    let program = build_program_with_path(source, Some(source_path))?;
    let t1 = Instant::now();
    if trace { eprintln!("[trace] Frontend (lex+parse+typecheck+borrowck+comptime+mono): {:.2}ms", t1.duration_since(t0).as_secs_f64() * 1000.0); }

    let t2 = Instant::now();
    let module = lower::lower(&program);
    let t3 = Instant::now();
    if trace { eprintln!("[trace] Lower (AST → IR): {:.2}ms, {} functions", t3.duration_since(t2).as_secs_f64() * 1000.0, module.functions.len()); }

    let t4 = Instant::now();
    let c_code = codegen_c::generate_c_opts(&module, if debug { Some(source_path) } else { None });
    let t5 = Instant::now();
    if trace { eprintln!("[trace] C Codegen: {:.2}ms, {} lines", t5.duration_since(t4).as_secs_f64() * 1000.0, c_code.lines().count()); }

    if trace { eprintln!("[trace] Total: {:.2}ms", t5.duration_since(t0).as_secs_f64() * 1000.0); }

    Ok(c_code)
}

/// Like `ccompile_source_traced` but emits per-module C translation units
/// (Phase B): (module_name, c_source) pairs, sorted by module name. The
/// `main` unit carries the entry point and runtime implementation.
pub fn ccompile_source_units(source: &str, source_path: &str, trace: bool) -> Result<Vec<(String, String)>, Vec<String>> {
    use std::time::Instant;
    let t0 = Instant::now();
    let program = build_program_with_path(source, Some(source_path))?;
    let t1 = Instant::now();
    if trace { eprintln!("[trace] Frontend: {:.2}ms", t1.duration_since(t0).as_secs_f64() * 1000.0); }
    let module = lower::lower(&program);
    let units = codegen_c::generate_c_units(&module, &program.func_modules);
    if trace {
        let total: usize = units.iter().map(|(_, c)| c.len()).sum();
        eprintln!("[trace] C Codegen: {} units, {} bytes total", units.len(), total);
    }
    Ok(units)
}

pub fn build_source_with_path(source: &str, source_path: &str) -> Result<String, Vec<String>> {
    let program = build_program_with_path(source, Some(source_path))?;

    // Lower to IR
    let module = lower::lower(&program);

    // Generate x86_64 assembly
    Ok(x86::generate_asm(&module))
}

/// Build a native Linux ELF executable using the x86.rs stack-machine backend.
/// This is the simpler backend (no PIR, no register allocation) — each SSA value
/// lives on the stack. Uses AT&T syntax GAS assembly → elf64.rs assembler → linker.
pub fn build_x86_linux(source: &str, source_path: &str) -> Result<Vec<u8>, Vec<String>> {
    let program = build_program_with_path(source, Some(source_path))?;
    let module = lower::lower(&program);

    // Generate AT&T assembly via the x86.rs backend
    let asm = x86::generate_asm(&module);

    // Debug: dump assembly
    let _ = std::fs::write("/tmp/x86_debug.asm", &asm);

    // Assemble to ELF64 object file using our built-in assembler
    // (L3Module not needed — the assembler only uses the asm text)
    let pir_module = pir::L3Module::default();
    let obj = elf64::emit_object_file(&pir_module, &asm)
        .map_err(|e| vec![e])?;

    // Link with an empty runtime (the x86.rs backend includes its own runtime stubs)
    linker::link(&[obj], "_start")
        .map_err(|e| vec![e])
}

/// Direct PE emission — generate native .exe without ml64.exe or link.exe
pub fn emit_source_with_path(source: &str, source_path: &str) -> Result<Vec<u8>, Vec<String>> {
    emit_source_with_level(source, source_path, crate::opt::OptLevel::O2)
}

/// Emit a PE executable with a specific optimization level.
///
/// `O0` skips the optimizer entirely. `O1`/`O2`/`O3` run the PIR optimizer
/// on L2 before generating PE. This closes the stale roadmap gap where
/// `emit` was documented as "bypasses the optimizer."
pub fn emit_source_with_level(source: &str, source_path: &str, level: crate::opt::OptLevel) -> Result<Vec<u8>, Vec<String>> {
    emit_source_debug(source, source_path, level, false)
}

/// `emit_source_with_level`, plus `-g` (`debug = true`): the PE carries
/// DWARF v4 line tables and per-function DIEs so a standard debugger can
/// map machine code back to .fd source lines.
pub fn emit_source_debug(source: &str, source_path: &str, level: crate::opt::OptLevel, debug: bool) -> Result<Vec<u8>, Vec<String>> {
    let program = build_program_with_runtime(source, Some(source_path), PE_RUNTIME)?;
    let module = lower::lower(&program);

    // The PE backend generates code from the IR module; it does not consume
    // optimized PIR yet (the L3 path, generate_pe_from_l3, is planned), so
    // the optimization level has no effect here. Running the optimizer
    // anyway only cost time (minutes on large programs): its result was
    // discarded.
    let _ = level;

    // Generate PE file directly from IR module.
    pe::generate_pe_opts(&module, if debug { Some(source_path) } else { None })
}

/// Compile to WASM binary (Phase 5D.1).
/// Parses, typechecks, lowers to IR, then generates WASM bytecode.
pub fn compile_to_wasm(source: &str, source_path: &str, wat_mode: bool) -> Result<Vec<u8>, Vec<String>> {
    let program = build_program_with_path(source, Some(source_path))?;
    let module = lower::lower(&program);
    if wat_mode {
        Ok(wasm::dump_wat(&module).into_bytes())
    } else {
        Ok(wasm::generate_wasm(&module))
    }
}

/// Build a native executable in one step: parse → typecheck → lower → PIR →
/// optimize → codegen → link. Zero external tools required.
/// Supports x86-64 (full ELF linking), arm64 and riscv (assembly text output).
pub fn build_executable(source: &str, source_path: &str, target: &str, do_opt: bool, granted_caps: Option<&[String]>) -> Result<Vec<u8>, Vec<String>> {
    let level = if do_opt { crate::opt::OptLevel::O2 } else { crate::opt::OptLevel::O0 };
    build_executable_with_level(source, source_path, target, level, false, granted_caps, false)
}

/// Targets on which `build_executable_with_level` runs the post-codegen
/// constant-time verifier (`codegen_x64::verify_constant_time_asm`) and fails
/// the build on violations. Other targets rely on the source-level check only.
pub const POST_CODEGEN_CT_CHECK_TARGETS: &[&str] = &["x86-64"];

/// Names of all `@constant_time` functions in a (post-monomorphization)
/// program, using the same naming the lowering gives their assembly labels:
/// free functions keep their name, impl/trait methods are `Type_method`.
pub fn constant_time_function_names(program: &Program) -> Vec<String> {
    let is_ct = |anns: &[crate::ast::Annotation]| anns.iter().any(|a| a.name == "constant_time");
    let mut names = Vec::new();
    for f in &program.funcs {
        if is_ct(&f.annotations) {
            names.push(f.name.clone());
        }
    }
    for imp in &program.impls {
        for m in &imp.methods {
            if is_ct(&m.annotations) {
                names.push(format!("{}_{}", imp.struct_name, m.name));
            }
        }
    }
    for ti in &program.trait_impls {
        for m in &ti.methods {
            if is_ct(&m.annotations) {
                names.push(format!("{}_{}", ti.type_name, m.name));
            }
        }
    }
    names
}

/// Build a native executable with optional LTO (Link-Time Optimization).
/// LTO mode uses more aggressive inline limits for cross-module inlining.
pub fn build_executable_with_lto(source: &str, source_path: &str, target: &str, do_opt: bool, do_lto: bool, granted_caps: Option<&[String]>) -> Result<Vec<u8>, Vec<String>> {
    let level = if !do_opt {
        crate::opt::OptLevel::O0
    } else if do_lto {
        crate::opt::OptLevel::O3
    } else {
        crate::opt::OptLevel::O2
    };
    build_executable_with_level(source, source_path, target, level, do_lto, granted_caps, false)
}

/// Build a native executable at a specific `OptLevel`.
///
/// This is the main entry point used by both `build` and `build --opt-level=N`.
/// `O0` skips optimization entirely. `O1` runs only cheap passes. `O2` is the
/// default full pipeline. `O3` enables LTO-style inline thresholds.
/// `debug` (`-g`) asks the PE target for DWARF line tables.
pub fn build_executable_with_level(source: &str, source_path: &str, target: &str, level: crate::opt::OptLevel, do_lto: bool, granted_caps: Option<&[String]>, debug: bool) -> Result<Vec<u8>, Vec<String>> {
    // S-1B: Incremental compilation — reuse a cached optimized L2 module when
    // no input changed. The key covers every file the build read (imported
    // modules too: keying on the main file alone reused stale code after an
    // import changed) plus the opt level and lto flags.
    let windows = matches!(target, "x86-64-windows" | "x64-windows" | "windows");
    let program = build_program_with_runtime(source, Some(source_path), if windows { PE_RUNTIME } else { &[] })?;
    let mut source_hash = crate::inc::deps_snapshot().hash();
    source_hash ^= (level as u8 as u64).wrapping_shl(1) ^ (do_lto as u64);
    let cache = crate::inc::global_cache();
    let cached_l2 = cache.get(source_path, source_hash);

    let (l2, module, program) = if let Some(cached) = cached_l2 {
        // Cache hit: reuse the cached (already-optimized) L2 module.
        let mut module = lower::lower(&program);
        autograd::process_module(&mut module);
        if let Some(caps) = granted_caps {
            strip_ungranted_caps(&mut module, caps);
        }
        (cached, module, program)
    } else {
        // Cache miss: full pipeline.
        let mut module = lower::lower(&program);

        // Autograd pass: process grad blocks, generate backward code
        autograd::process_module(&mut module);

        // F5: Capability-aware linking — strip functions requiring ungranted capabilities
        if let Some(caps) = granted_caps {
            strip_ungranted_caps(&mut module, caps);
        }

        let l1 = pir::lower_ir_to_l1(&module);
        let mut l2 = pir::lower_l1_to_l2(&l1);

        if do_lto {
            let _ = crate::opt::optimize_l2_lto(&mut l2);
        } else {
            let _ = crate::opt::optimize_l2_with_level(&mut l2, level);
        }

        // Store the optimized L2 in the cache for future reuse.
        cache.store(source_path, source_hash, l2.clone());

        (l2, module, program)
    };

    let l3 = pir::lower_l2_to_l3(&l2, &module);

    match target {
        "x86-64" | "x64" => {
            let asm = crate::codegen_x64::generate_asm(&l3);
            // Always run peephole optimization on the generated assembly —
            // this catches redundant moves, zero idioms, dead stores, etc.
            // These are safe local transformations that don't affect semantics.
            let asm = crate::peephole::optimize(&asm);
            // Post-codegen constant-time verification: scan the final text
            // of every @constant_time function for branches, indexed loads,
            // variable-latency instructions and unverified calls. This runs
            // after peephole so it sees exactly what gets encoded.
            let ct_funcs = constant_time_function_names(&program);
            if !ct_funcs.is_empty() {
                let violations = crate::codegen_x64::verify_constant_time_asm(&asm, &ct_funcs);
                if !violations.is_empty() {
                    return Err(violations.iter().map(|v| v.to_string()).collect());
                }
            }
            let obj = crate::elf64::emit_object_file(&l3, &asm)
                .map_err(|e| vec![e])?;
            // Link with the pre-compiled Linux runtime (raw machine code)
            // F-1B: Use capability-aware runtime when caps are granted.
            let (rt_text, rt_syms, rt_rodata, rt_rodata_syms) = if let Some(caps) = granted_caps {
                let cap_set: std::collections::HashSet<String> = caps.iter().cloned().collect();
                crate::runtime_linux::runtime_parts_with_caps(&cap_set)
            } else {
                crate::runtime_linux::runtime_parts()
            };
            let rt_relocs = crate::runtime_linux::runtime_relocations();
            crate::linker::link_with_runtime(
                &[obj], "_start",
                &rt_text, &rt_syms,
                &rt_rodata, &rt_rodata_syms,
                &rt_relocs,
            )
                .map_err(|e| vec![e])
        }
        "arm64" | "aarch64" => {
            let asm = crate::codegen_arm64::generate_asm(&l3);
            // Assemble the ARM64 code using our built-in encoder
            let (user_text, user_syms, user_relocs) = crate::arm64_enc::assemble(&asm)
                .map_err(|e| vec![format!("ARM64 assembly error: {}", e)])?;
            // Get the ARM64 runtime
            let (rt_text, rt_syms, rt_rodata, rt_rodata_syms) = if let Some(caps) = granted_caps {
                let cap_set: std::collections::HashSet<String> = caps.iter().cloned().collect();
                crate::runtime_arm64::runtime_parts_with_caps(&cap_set)
            } else {
                crate::runtime_arm64::runtime_parts()
            };
            let rt_relocs = crate::runtime_arm64::runtime_relocations();
            // Link user code + runtime
            let user_syms_owned: Vec<(String, u64)> = user_syms.iter()
                .map(|(n, o)| (n.clone(), *o))
                .collect();
            crate::linker::link_raw_with_runtime_for_target(
                &user_text, &user_syms_owned, &user_relocs,
                &[], &[],  // user rodata (empty for now)
                "_start",
                &rt_text, &rt_syms,
                &rt_rodata, &rt_rodata_syms,
                &rt_relocs,
                "arm64",
            )
                .map_err(|e| vec![e])
        }
        "riscv" | "riscv64" => {
            let asm = crate::codegen_riscv::generate_asm(&l3);
            // Assemble the RISC-V code using our built-in encoder
            let (user_text, user_syms, user_relocs) = crate::riscv_enc::assemble(&asm)
                .map_err(|e| vec![format!("RISC-V assembly error: {}", e)])?;
            // Get the RISC-V runtime
            let (rt_text, rt_syms, rt_rodata, rt_rodata_syms) = if let Some(caps) = granted_caps {
                let cap_set: std::collections::HashSet<String> = caps.iter().cloned().collect();
                crate::runtime_riscv::runtime_parts_with_caps(&cap_set)
            } else {
                crate::runtime_riscv::runtime_parts()
            };
            let rt_relocs = crate::runtime_riscv::runtime_relocations();
            let user_syms_owned: Vec<(String, u64)> = user_syms.iter()
                .map(|(n, o)| (n.clone(), *o))
                .collect();
            crate::linker::link_raw_with_runtime_for_target(
                &user_text, &user_syms_owned, &user_relocs,
                &[], &[],
                "_start",
                &rt_text, &rt_syms,
                &rt_rodata, &rt_rodata_syms,
                &rt_relocs,
                "riscv",
            )
                .map_err(|e| vec![e])
        }
        "x86-64-windows" | "x64-windows" | "windows" => {
            // Windows PE cross-compilation — use the direct PE emitter
            // which generates x86-64 Windows .exe files with kernel32.dll imports
            crate::pe::generate_pe_opts(&module, if debug { Some(source_path) } else { None })
        }
        _ => Err(vec![format!("Unknown target: {}", target)])
    }
}

/// Bare-metal mode: skip stdlib, produce a flat binary (no PE headers, no C runtime).
/// The entry point is the `main` function. The binary is loaded at address 0x10000.
/// This is for No-OS / kernel / bootloader development (Phase 5A.2).
pub fn emit_bare(source: &str, _source_path: &str) -> Result<Vec<u8>, Vec<String>> {
    // Parse user code WITHOUT stdlib
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    let mut parser = Parser::new(tokens);
    let user = parser.parse().map_err(|e| vec![e])?;

    // Typecheck user code (no stdlib registration)
    let mut tc = TypeChecker::new();
    let user_module = user.module.clone().unwrap_or_else(|| "bare".to_string());
    tc.register_program(&user, &user_module);
    tc.collect_capabilities(&user);
    tc.check_annotation_validity(&user);
    tc.check_bodies(&user);
    if !tc.errors.is_empty() {
        return Err(tc.errors);
    }
    let escape_errors = crate::escape::check(&user);
    if !escape_errors.is_empty() {
        return Err(escape_errors);
    }
    let secret_errors = crate::secrecy::check(&user);
    if !secret_errors.is_empty() {
        return Err(secret_errors);
    }

    // Lower to IR
    let module = lower::lower(&user);

    // Generate flat binary (raw machine code, no PE headers)
    Ok(pe::generate_flat_binary(&module))
}

/// Boot mode: generate a Multiboot2-compatible kernel binary (Phase 5A.5).
/// Same as bare mode but with a multiboot2 header and boot entry point.
/// Supports `use` imports for multi-module kernels (Phase 5A.6).
pub fn emit_boot(source: &str, source_path: &str) -> Result<Vec<u8>, Vec<String>> {
    // Parse user code WITHOUT stdlib
    let mut lexer = Lexer::new(source);
    let tokens = lexer.tokenize();
    let mut parser = Parser::new(tokens);
    let user = parser.parse().map_err(|e| vec![e])?;

    // Resolve use imports — load files from disk (no stdlib in boot mode)
    let mut imported_modules: Vec<(String, Program)> = Vec::new();
    let mut loaded_module_names: std::collections::HashSet<String> = std::collections::HashSet::new();
    let mut struct_names: Vec<String> = user.structs.iter().map(|s| s.name.clone()).collect();
    let mut enum_names: Vec<String> = user.enums.iter().map(|e| e.name.clone()).collect();

    let base_dir = Path::new(source_path)
        .parent()
        .unwrap_or(Path::new("."));
    let project_root = find_project_root(base_dir);

    let mut imports_to_process: Vec<String> = user.imports.iter()
        .map(|i| i.path.clone())
        .rev()
        .collect();

    while let Some(import_path) = imports_to_process.pop() {
        if import_path == "core" { continue; }
        if loaded_module_names.contains(&import_path) { continue; }

        let path_str = platform_module(import_path.replace("::", "/"));
        let candidates = [
            base_dir.join(format!("{}.fd", path_str)),
            base_dir.join(format!("{}/mod.fd", path_str)),
            project_root.join(format!("{}.fd", path_str)),
            project_root.join(format!("{}/mod.fd", path_str)),
        ];

        let mut found = None;
        for candidate in candidates.iter().chain(installed_stdlib_candidates(&path_str).iter()) {
            if candidate.exists() {
                found = Some(candidate.clone());
                break;
            }
        }

        if let Some(file_path) = found {
            let module_source = std::fs::read_to_string(&file_path)
                .map_err(|e| vec![format!("Error reading '{}': {}", file_path.display(), e)])?;

            let mut lex = Lexer::new(&module_source);
            let toks = lex.tokenize();
            let mut p = Parser::with_names(toks, struct_names.clone(), enum_names.clone());
            let imported = p.parse().map_err(|e| vec![e])?;

            let module_name = imported.module.clone()
                .unwrap_or_else(|| import_path.clone());

            struct_names.extend(imported.structs.iter().map(|s| s.name.clone()));
            enum_names.extend(imported.enums.iter().map(|e| e.name.clone()));

            for trans_import in &imported.imports {
                if !loaded_module_names.contains(&trans_import.path) {
                    imports_to_process.push(trans_import.path.clone());
                }
            }

            loaded_module_names.insert(import_path.clone());
            imported_modules.push((module_name, imported));
        }
    }

    // Typecheck: register imported modules FIRST, then user code
    let mut tc = TypeChecker::new();
    // Register imported modules first so their functions are visible
    for (mod_name, mod_prog) in &imported_modules {
        tc.register_program(mod_prog, mod_name);
    }
    let user_module = user.module.clone().unwrap_or_else(|| "boot".to_string());
    tc.register_program(&user, &user_module);
    tc.collect_capabilities(&user);
    tc.check_annotation_validity(&user);
    tc.check_bodies(&user);
    if !tc.errors.is_empty() {
        return Err(tc.errors);
    }

    // Also check imported module bodies
    for (mod_name, mod_prog) in &imported_modules {
        tc.collect_capabilities(mod_prog);
        tc.check_annotation_validity(mod_prog);
        tc.check_bodies(mod_prog);
    }
    if !tc.errors.is_empty() {
        return Err(tc.errors);
    }
    let escape_errors = crate::escape::check(&user);
    if !escape_errors.is_empty() {
        return Err(escape_errors);
    }
    let secret_errors = crate::secrecy::check(&user);
    if !secret_errors.is_empty() {
        return Err(secret_errors);
    }

    // Merge: start with imported modules, then user (user wins)
    let mut merged_program = Program {
        module: user.module.clone(),
        funcs: Vec::new(),
        structs: Vec::new(),
        enums: Vec::new(),
        consts: Vec::new(),
        globals: Vec::new(),
        type_aliases: Vec::new(),
        impls: Vec::new(),
        imports: user.imports.clone(),
        attributes: Vec::new(),
        traits: Vec::new(),
        trait_impls: Vec::new(),
        extern_decls: Vec::new(),
        layers: Vec::new(),
        models: Vec::new(),
        components: Vec::new(),
        systems: Vec::new(),
        state_machines: Vec::new(),
        event_handlers: Vec::new(),
        func_modules: std::collections::HashMap::new(),
    };
    for (_, mod_prog) in &imported_modules {
        merged_program.funcs.extend(mod_prog.funcs.iter().cloned());
        merged_program.structs.extend(mod_prog.structs.iter().cloned());
        merged_program.enums.extend(mod_prog.enums.iter().cloned());
        merged_program.globals.extend(mod_prog.globals.iter().cloned());
        merged_program.consts.extend(mod_prog.consts.iter().cloned());
    }
    merged_program.funcs.extend(user.funcs.iter().cloned());
    merged_program.structs.extend(user.structs.iter().cloned());
    merged_program.enums.extend(user.enums.iter().cloned());
    merged_program.globals.extend(user.globals.iter().cloned());
    merged_program.consts.extend(user.consts.iter().cloned());

    // Lower to IR
    let module = lower::lower(&merged_program);

    // Generate multiboot2-compatible boot binary
    Ok(pe::generate_boot_binary(&module))
}

/// Simple Levenshtein edit distance for module name suggestions.
/// Generate a default expression for a given type (used by @derive(Deserialize)).
fn default_expr_for_type(ty: &crate::ast::Type) -> crate::ast::Expr {
    use crate::ast::{Type, Expr};
    match ty {
        Type::I64 | Type::I32 | Type::I16 | Type::I8 => Expr::IntLit(0),
        Type::U64 | Type::U32 | Type::U16 | Type::U8 => Expr::IntLit(0),
        Type::F64 | Type::F32 => Expr::FloatLit(0.0),
        Type::Bool => Expr::BoolLit(false),
        Type::Str => Expr::StringLit("".to_string()),
        Type::Named(name) => Expr::StructLit {
            name: name.clone(),
            fields: Vec::new(),
            spread: None,
        },
        _ => Expr::IntLit(0),
    }
}

/// Process @derive annotations — generate methods based on the derive list.
/// Supported derives:
///   @derive(Debug)  — generates a debug_str() method that returns a string representation
///   @derive(Clone)  — generates a clone() method that copies the struct
///   @derive(Default) — generates a default() method that returns a zero-initialized struct
///   @derive(PartialEq) — generates an equals() method that compares all fields with ==
/// R1.2: `==` / `!=` on enum values compare tag and payload. For every
/// non-generic enum, synthesize
///
///     fn __eq_E(__eq_a: E, __eq_b: E) -> bool {
///         match __eq_a {
///             E::V(__a0, __a1) => { match __eq_b { E::V(__b0, __b1) => { return __a0 == __b0 && __a1 == __b1; } _ => { return false; } } }
///             ...
///         }
///         return false;
///     }
///
/// and the lowerer turns `==` on enum operands into a call. Payload fields are
/// compared with `==` themselves: strings by content, nested enums
/// recursively, numbers by value. (Generic enums such as Option<T> are left to
/// R1.3.)
pub fn synthesize_enum_eq(program: &mut Program) {
    use crate::ast::{Func, Param, Type, Expr, Stmt, MatchArm, Pattern, BinOp};
    let mut generated: Vec<Func> = Vec::new();
    for e in &program.enums {
        if !e.type_params.is_empty() {
            continue;
        }
        let fname = format!("__eq_{}", e.name);
        if program.funcs.iter().any(|f| f.name == fname) {
            continue;
        }
        let pattern = |prefix: &str, variant: &str, n: usize| Pattern::EnumVariant {
            enum_name: e.name.clone(),
            variant: variant.to_string(),
            bindings: (0..n).map(|i| (format!("{}{}", prefix, i), String::new())).collect(),
        };
        let ret = |value: Expr| Stmt::Return(Some(value), 0);
        let mut arms = Vec::new();
        for v in &e.variants {
            let n = v.data.as_ref().map_or(0, |d| d.len());
            let mut same = Expr::BoolLit(true);
            for i in 0..n {
                let field_eq = Expr::Binary {
                    op: BinOp::Eq,
                    left: Box::new(Expr::Ident(format!("__a{}", i))),
                    right: Box::new(Expr::Ident(format!("__b{}", i))),
                };
                same = if i == 0 {
                    field_eq
                } else {
                    Expr::Binary { op: BinOp::And, left: Box::new(same), right: Box::new(field_eq) }
                };
            }
            let inner = Stmt::Match {
                expr: Expr::Ident("__eq_b".to_string()),
                arms: vec![
                    MatchArm { pattern: pattern("__b", &v.name, n), guard: None, body: vec![ret(same)] },
                    MatchArm { pattern: Pattern::Wildcard, guard: None, body: vec![ret(Expr::BoolLit(false))] },
                ],
                line: 0,
            };
            arms.push(MatchArm { pattern: pattern("__a", &v.name, n), guard: None, body: vec![inner] });
        }
        let param = |name: &str| Param {
            name: name.to_string(),
            ty: Type::Named(e.name.clone()),
            is_pub: false,
            annotations: Vec::new(),
        };
        generated.push(Func {
            name: fname,
            type_params: Vec::new(),
            type_param_bounds: Vec::new(),
            const_params: Vec::new(),
            params: vec![param("__eq_a"), param("__eq_b")],
            ret_ty: Type::Bool,
            body: vec![
                Stmt::Match { expr: Expr::Ident("__eq_a".to_string()), arms, line: 0 },
                ret(Expr::BoolLit(false)),
            ],
            is_pub: true,
            is_comptime: false,
            declared_effects: Vec::new(),
            has_effect_annotation: false,
            is_interrupt: false,
            annotations: Vec::new(),
            preconditions: Vec::new(),
            postconditions: Vec::new(),
            is_async: false,
            line: 0,
        });
    }
    program.funcs.extend(generated);
}

/// R1.2b: structural `==` for structs — the struct companion of
/// `synthesize_enum_eq`. For every non-generic struct, synthesize
///
///     fn __eq_S(__eq_a: S, __eq_b: S) -> bool {
///         return __eq_a.f0 == __eq_b.f0 && __eq_a.f1 == __eq_b.f1 && ...;
///     }
///
/// The field comparisons go back through `==`, so nested structs/enums get
/// their own synthesized __eq, strings compare by content, and opaque handles
/// (Vec, HashMap, ...) keep pointer identity — the same semantics a manual
/// field-wise compare has today. Structs containing generic-aggregate fields
/// (e.g. Option<T>) are skipped: generics are R1.3 territory, and synthesizing
/// `==` on them would itself fail to typecheck.
pub fn synthesize_struct_eq(program: &mut Program) {
    use crate::ast::{Func, Param, Type, Expr, Stmt, BinOp};

    // A generic aggregate field (Generic<T> whose def has type params) would
    // make the synthesized `==` fail typechecking — such structs are skipped.
    let mut generic_defs: std::collections::HashSet<String> = std::collections::HashSet::new();
    for s in &program.structs {
        if !s.type_params.is_empty() { generic_defs.insert(s.name.clone()); }
    }
    for e in &program.enums {
        if !e.type_params.is_empty() { generic_defs.insert(e.name.clone()); }
    }
    let has_generic_aggregate_field = |s: &crate::ast::StructDef| -> bool {
        s.fields.iter().any(|f| match &f.ty {
            Type::Generic { name, .. } => generic_defs.contains(name),
            _ => false,
        })
    };

    let mut generated: Vec<Func> = Vec::new();
    for s in &program.structs {
        if !s.type_params.is_empty() || has_generic_aggregate_field(s) {
            continue;
        }
        let fname = format!("__eq_{}", s.name);
        if program.funcs.iter().any(|f| f.name == fname) {
            continue;
        }
        let field_cmp = |f: &Param| Expr::Binary {
            op: BinOp::Eq,
            left: Box::new(Expr::FieldAccess {
                expr: Box::new(Expr::Ident("__eq_a".to_string())),
                field: f.name.clone(),
            }),
            right: Box::new(Expr::FieldAccess {
                expr: Box::new(Expr::Ident("__eq_b".to_string())),
                field: f.name.clone(),
            }),
        };
        let mut same = Expr::BoolLit(true);
        for (i, f) in s.fields.iter().enumerate() {
            let cmp = field_cmp(f);
            same = if i == 0 {
                cmp
            } else {
                Expr::Binary { op: BinOp::And, left: Box::new(same), right: Box::new(cmp) }
            };
        }
        let param = |name: &str| Param {
            name: name.to_string(),
            ty: Type::Named(s.name.clone()),
            is_pub: false,
            annotations: Vec::new(),
        };
        generated.push(Func {
            name: fname,
            type_params: Vec::new(),
            type_param_bounds: Vec::new(),
            const_params: Vec::new(),
            params: vec![param("__eq_a"), param("__eq_b")],
            ret_ty: Type::Bool,
            body: vec![Stmt::Return(Some(same), 0)],
            is_pub: true,
            is_comptime: false,
            declared_effects: Vec::new(),
            has_effect_annotation: false,
            is_interrupt: false,
            annotations: Vec::new(),
            preconditions: Vec::new(),
            postconditions: Vec::new(),
            is_async: false,
            line: 0,
        });
    }
    program.funcs.extend(generated);
}

fn process_derive(program: &mut Program) {
    use crate::ast::{Func, Param, Type, Expr, Stmt};

    let mut generated: Vec<Func> = Vec::new();

    for s in &program.structs {
        for ann in &s.annotations {
            if ann.name == "derive" {
                for arg in &ann.args {
                    let arg = arg.trim();
                    if arg == "Debug" {
                        let func_name = format!("{}_debug_str", s.name);
                        let self_type = Type::Named(s.name.clone());
                        let field_list = s.fields.iter()
                            .map(|f| format!("{}: ?", f.name))
                            .collect::<Vec<_>>()
                            .join(", ");
                        let debug_str = format!("{}({})", s.name, field_list);
                        let func = Func {
                            name: func_name,
                            type_params: Vec::new(),
                            type_param_bounds: Vec::new(),
                            const_params: Vec::new(),
                            params: vec![Param { name: "self".to_string(), ty: self_type, is_pub: false, annotations: Vec::new() }],
                            ret_ty: Type::Str,
                            body: vec![Stmt::Return(Some(Expr::StringLit(debug_str)), 0)],
                            is_pub: true,
                            is_comptime: false,
                            declared_effects: Vec::new(),
                            has_effect_annotation: false,
                            is_interrupt: false,
                            annotations: Vec::new(),
                            preconditions: Vec::new(),
                            postconditions: Vec::new(),
                            is_async: false,
            line: 0,
                        };
                        generated.push(func);
                    } else if arg == "Clone" {
                        let func_name = format!("{}_clone", s.name);
                        let self_type = Type::Named(s.name.clone());
                        let func = Func {
                            name: func_name,
                            type_params: Vec::new(),
                            type_param_bounds: Vec::new(),
                            const_params: Vec::new(),
                            params: vec![Param { name: "self".to_string(), ty: self_type.clone(), is_pub: false, annotations: Vec::new() }],
                            ret_ty: self_type,
                            body: vec![Stmt::Return(Some(Expr::Ident("self".to_string())), 0)],
                            is_pub: true,
                            is_comptime: false,
                            declared_effects: Vec::new(),
                            has_effect_annotation: false,
                            is_interrupt: false,
                            annotations: Vec::new(),
                            preconditions: Vec::new(),
                            postconditions: Vec::new(),
                            is_async: false,
            line: 0,
                        };
                        generated.push(func);
                    } else if arg == "Serialize" {
                        // Generate: pf to_json(self: StructName) -> str
                        // Returns a JSON string representation of the struct.
                        let func_name = format!("{}_to_json", s.name);
                        let self_type = Type::Named(s.name.clone());
                        // "{\"a\":" + <a> + ",\"b\":" + <b> + "}"
                        let mut body_expr = Expr::StringLit("{".to_string());
                        for (i, f) in s.fields.iter().enumerate() {
                            let sep = if i > 0 { "," } else { "" };
                            let key = Expr::StringLit(format!("{}\"{}\":", sep, f.name));
                            let field = Expr::FieldAccess {
                                expr: Box::new(Expr::Ident("self".to_string())),
                                field: f.name.clone(),
                            };
                            let call = |callee: &str, arg: Expr| Expr::Call { callee: callee.to_string(), args: vec![arg] };
                            let value = match &f.ty {
                                Type::I8 | Type::I16 | Type::I32 | Type::I64 | Type::U8 | Type::U16 | Type::U32
                                | Type::U64 => call("int_to_str", Expr::Cast { expr: Box::new(field), target_ty: Type::I64 }),
                                Type::F32 | Type::F64 => call("p_float_to_str", Expr::Cast { expr: Box::new(field), target_ty: Type::F64 }),
                                Type::Bool => call("p_bool_to_str", field),
                                Type::Str => call("p_json_string", field),
                                Type::Named(n) if n == "str" => call("p_json_string", field),
                                Type::Named(n) => call(&format!("{}_to_json", n), field),
                                _ => Expr::StringLit("null".to_string()),
                            };
                            for part in [key, value] {
                                body_expr = Expr::Binary {
                                    op: crate::ast::BinOp::Add,
                                    left: Box::new(body_expr),
                                    right: Box::new(part),
                                };
                            }
                        }
                        body_expr = Expr::Binary {
                            op: crate::ast::BinOp::Add,
                            left: Box::new(body_expr),
                            right: Box::new(Expr::StringLit("}".to_string())),
                        };
                        let func = Func {
                            name: func_name,
                            type_params: Vec::new(),
                            type_param_bounds: Vec::new(),
                            const_params: Vec::new(),
                            params: vec![Param { name: "self".to_string(), ty: self_type, is_pub: false, annotations: Vec::new() }],
                            ret_ty: Type::Str,
                            body: vec![Stmt::Return(Some(body_expr), 0)],
                            is_pub: true,
                            is_comptime: false,
                            declared_effects: Vec::new(),
                            has_effect_annotation: false,
                            is_interrupt: false,
                            annotations: Vec::new(),
                            preconditions: Vec::new(),
                            postconditions: Vec::new(),
                            is_async: false,
            line: 0,
                        };
                        generated.push(func);
                    } else if arg == "Default" {
                        // Generate: pf {name}_default() -> {name}
                        // Returns a struct with all fields set to their default values.
                        let func_name = format!("{}_default", s.name);
                        let self_type = Type::Named(s.name.clone());
                        let func = Func {
                            name: func_name,
                            type_params: Vec::new(),
                            type_param_bounds: Vec::new(),
                            const_params: Vec::new(),
                            params: Vec::new(),
                            ret_ty: self_type,
                            body: vec![Stmt::Return(Some(Expr::StructLit {
                                name: s.name.clone(),
                                fields: s.fields.iter().map(|f| {
                                    (f.name.clone(), default_expr_for_type(&f.ty))
                                }).collect(),
                                spread: None,
                            }), 0)],
                            is_pub: true,
                            is_comptime: false,
                            declared_effects: Vec::new(),
                            has_effect_annotation: false,
                            is_interrupt: false,
                            annotations: Vec::new(),
                            preconditions: Vec::new(),
                            postconditions: Vec::new(),
                            is_async: false,
            line: 0,
                        };
                        generated.push(func);
                    } else if arg == "Deserialize" {
                        // Generate: pf from_json(json: str) -> StructName
                        // Creates a struct from a JSON string (default-constructed for now).
                        let func_name = format!("{}_from_json", s.name);
                        let self_type = Type::Named(s.name.clone());
                        let func = Func {
                            name: func_name,
                            type_params: Vec::new(),
                            type_param_bounds: Vec::new(),
                            const_params: Vec::new(),
                            params: vec![Param { name: "json".to_string(), ty: Type::Str, is_pub: false, annotations: Vec::new() }],
                            ret_ty: self_type.clone(),
                            body: vec![Stmt::Return(Some(Expr::StructLit {
                                name: s.name.clone(),
                                fields: s.fields.iter().map(|f| {
                                    (f.name.clone(), default_expr_for_type(&f.ty))
                                }).collect(),
                                spread: None,
                            }), 0)],
                            is_pub: true,
                            is_comptime: false,
                            declared_effects: Vec::new(),
                            has_effect_annotation: false,
                            is_interrupt: false,
                            annotations: Vec::new(),
                            preconditions: Vec::new(),
                            postconditions: Vec::new(),
                            is_async: false,
            line: 0,
                        };
                        generated.push(func);
                    } else if arg == "PartialEq"
                        || (arg == "Eq" && !ann.args.iter().any(|a| a.trim() == "PartialEq"))
                    {
                        // Generate: pf {name}_equals(self: {name}, other: {name}) -> bool
                        // (Eq is PartialEq plus a promise; one function serves both.)
                        // Compares all fields with == and ANDs the results.
                        let func_name = format!("{}_equals", s.name);
                        let self_type = Type::Named(s.name.clone());
                        let other_param = Param { name: "other".to_string(), ty: self_type.clone(), is_pub: false, annotations: Vec::new() };
                        // Build the comparison expression: self.f1 == other.f1 && self.f2 == other.f2 && ...
                        let result_expr = if s.fields.is_empty() {
                            Expr::BoolLit(true)
                        } else {
                            // Chain field comparisons with And
                            s.fields.iter().enumerate().fold(None, |acc, (_, f)| {
                                let cmp = Expr::Binary {
                                    op: crate::ast::BinOp::Eq,
                                    left: Box::new(Expr::FieldAccess {
                                        expr: Box::new(Expr::Ident("self".to_string())),
                                        field: f.name.clone(),
                                    }),
                                    right: Box::new(Expr::FieldAccess {
                                        expr: Box::new(Expr::Ident("other".to_string())),
                                        field: f.name.clone(),
                                    }),
                                };
                                match acc {
                                    None => Some(cmp),
                                    Some(prev) => Some(Expr::Binary {
                                        op: crate::ast::BinOp::And,
                                        left: Box::new(prev),
                                        right: Box::new(cmp),
                                    }),
                                }
                            }).unwrap_or(Expr::BoolLit(true))
                        };
                        let func = Func {
                            name: func_name,
                            type_params: Vec::new(),
                            type_param_bounds: Vec::new(),
                            const_params: Vec::new(),
                            params: vec![
                                Param { name: "self".to_string(), ty: self_type.clone(), is_pub: false, annotations: Vec::new() },
                                other_param,
                            ],
                            ret_ty: Type::Bool,
                            body: vec![Stmt::Return(Some(result_expr), 0)],
                            is_pub: true,
                            is_comptime: false,
                            declared_effects: Vec::new(),
                            has_effect_annotation: false,
                            is_interrupt: false,
                            annotations: Vec::new(),
                            preconditions: Vec::new(),
                            postconditions: Vec::new(),
                            is_async: false,
            line: 0,
                        };
                        generated.push(func);
                    } else if arg == "Hash" {
                        // Generate: pf {name}_hash(self: {name}) -> i64, combining
                        // the fields as h = h * 31 + field (strings via
                        // p_str_hash, bools as 0/1). @wrapping: it never panics.
                        let self_type = Type::Named(s.name.clone());
                        let h = || Expr::Ident("__h".to_string());
                        let mut body = vec![Stmt::Let {
                            name: "__h".to_string(),
                            ty: Some(Type::I64),
                            expr: Expr::IntLit(17),
                            is_mut: true,
                            is_persist: false,
                            annotations: Vec::new(),
                            line: 0,
                        }];
                        for f in &s.fields {
                            let field = Expr::FieldAccess {
                                expr: Box::new(Expr::Ident("self".to_string())),
                                field: f.name.clone(),
                            };
                            let part = match &f.ty {
                                Type::I8 | Type::I16 | Type::I32 | Type::I64 | Type::U8 | Type::U16 | Type::U32 | Type::U64 => field,
                                Type::Str => Expr::Call { callee: "p_str_hash".to_string(), args: vec![field] },
                                Type::Bool => Expr::Cast { expr: Box::new(field), target_ty: Type::I64 },
                                _ => continue,
                            };
                            let mixed = Expr::Binary {
                                op: crate::ast::BinOp::Add,
                                left: Box::new(Expr::Binary {
                                    op: crate::ast::BinOp::Mul,
                                    left: Box::new(h()),
                                    right: Box::new(Expr::IntLit(31)),
                                }),
                                right: Box::new(part),
                            };
                            body.push(Stmt::Assign {
                                target: "__h".to_string(),
                                op: crate::ast::AssignOp::Assign,
                                expr: mixed,
                                line: 0,
                            });
                        }
                        body.push(Stmt::Return(Some(h()), 0));
                        generated.push(Func {
                            name: format!("{}_hash", s.name),
                            type_params: Vec::new(),
                            type_param_bounds: Vec::new(),
                            const_params: Vec::new(),
                            params: vec![Param { name: "self".to_string(), ty: self_type, is_pub: false, annotations: Vec::new() }],
                            ret_ty: Type::I64,
                            body,
                            is_pub: true,
                            is_comptime: false,
                            declared_effects: Vec::new(),
                            has_effect_annotation: false,
                            is_interrupt: false,
                            annotations: vec![crate::ast::Annotation { name: "wrapping".to_string(), args: Vec::new() }],
                            preconditions: Vec::new(),
                            postconditions: Vec::new(),
                            is_async: false,
                            line: 0,
                        });
                    }
                }
            }
        }
    }

    program.funcs.extend(generated);
}

/// Apply conditional compilation filtering — remove items with @cfg annotations
/// that don't match the current platform/features.
/// Supported @cfg args:
///   @cfg(platform = "linux")   — only include on Linux
///   @cfg(platform = "windows") — only include on Windows
///   @cfg(platform = "macos")   — only include on macOS
///   @cfg(feature = "name")     — only include if feature "name" is enabled
///   @cfg(debug)                — only include in debug builds
///   @cfg(release)              — only include in release builds
fn apply_cfg_filter(program: &mut Program) {
    let is_linux = cfg!(target_os = "linux");
    let is_windows = cfg!(target_os = "windows");
    let is_macos = cfg!(target_os = "macos");
    let is_debug = cfg!(debug_assertions);
    let is_x86_64 = cfg!(target_arch = "x86_64");
    let is_arm64 = cfg!(target_arch = "aarch64");
    let is_riscv = cfg!(target_arch = "riscv64");

    let check_cfg = |annotations: &[crate::ast::Annotation]| -> bool {
        for ann in annotations {
            if ann.name == "cfg" {
                for arg in &ann.args {
                    let arg = arg.trim();
                    // Parse key=value pairs
                    if let Some(eq_pos) = arg.find('=') {
                        let key = arg[..eq_pos].trim();
                        let val = arg[eq_pos+1..].trim().trim_matches('"');
                        let include = match (key, val) {
                            ("platform", "linux") | ("os", "linux") => is_linux,
                            ("platform", "windows") | ("os", "windows") => is_windows,
                            ("platform", "macos") | ("os", "macos") => is_macos,
                            ("target_arch", "x86_64") | ("arch", "x86_64") => is_x86_64,
                            ("target_arch", "aarch64") | ("arch", "aarch64") => is_arm64,
                            ("target_arch", "riscv64") | ("arch", "riscv64") => is_riscv,
                            // Backend targeting — always include (backend selected at codegen time)
                            ("backend", _) | ("target", _) => true,
                            // Feature flags — always include (not yet supported via CLI)
                            ("feature", _) => true,
                            _ => true,
                        };
                        if !include { return false; }
                    } else {
                        // Bare flags (no = sign)
                        let include = match arg {
                            "debug" => is_debug,
                            "release" => !is_debug,
                            "linux" => is_linux,
                            "windows" => is_windows,
                            "macos" => is_macos,
                            "x86_64" | "x64" => is_x86_64,
                            "aarch64" | "arm64" => is_arm64,
                            "riscv64" | "riscv" => is_riscv,
                            _ => true,
                        };
                        if !include { return false; }
                    }
                }
            }
        }
        true
    };

    program.funcs.retain(|f| check_cfg(&f.annotations));
    program.structs.retain(|s| check_cfg(&s.annotations));
}

fn edit_distance(a: &str, b: &str) -> usize {
    let a: Vec<char> = a.chars().collect();
    let b: Vec<char> = b.chars().collect();
    let mut dp = vec![vec![0; b.len() + 1]; a.len() + 1];
    for i in 0..=a.len() { dp[i][0] = i; }
    for j in 0..=b.len() { dp[0][j] = j; }
    for i in 1..=a.len() {
        for j in 1..=b.len() {
            if a[i-1] == b[j-1] {
                dp[i][j] = dp[i-1][j-1];
            } else {
                dp[i][j] = 1 + dp[i-1][j].min(dp[i][j-1]).min(dp[i-1][j-1]);
            }
        }
    }
    dp[a.len()][b.len()]
}

/// I-3A: Transitive Capability DCE — strip functions requiring capabilities not
/// in the granted set, then transitively eliminate all functions only reachable
/// through the stripped functions.
///
/// Improvements over the original F5 implementation:
///   1. Starts reachability BFS from ALL entry points ("main" and "_start"),
///      not just "main" — prevents stripping _start or its unique callees.
///   2. Tracks function references through `ConstStr` (used by `spawn` which
///      passes the callee name as a string to `p_thread_spawn`).
///   3. Conservatively keeps functions whose address is taken (indirect calls
///      via `CallPtr` or `DynCall` can't be statically resolved).
///   4. Tracks transitive closure: if `foo()` is stripped, everything only
///      callable through `foo()` is also stripped (BFS naturally handles this).
fn strip_ungranted_caps(module: &mut IrModule, granted_caps: &[String]) {
    use std::collections::{HashMap, HashSet};

    // Map capability names to the effects they grant
    let granted_effects: HashSet<Effect> = granted_caps.iter().filter_map(|cap| {
        match cap.as_str() {
            "IO" | "FS" => Some(Effect::IO),
            "Net" => Some(Effect::Net),
            "Spawn" => Some(Effect::Spawn),
            _ => None,
        }
    }).collect();

    // Find functions that require effects not in the granted set.
    // Entry points (main, _start) are never stripped.
    let mut to_remove: HashSet<String> = HashSet::new();
    for (name, effects) in &module.function_effects {
        if name == "main" || name == "_start" {
            continue;
        }
        for eff in effects.iter() {
            match eff {
                Effect::IO | Effect::Net | Effect::Spawn => {
                    if !granted_effects.contains(&eff) {
                        to_remove.insert(name.clone());
                        break;
                    }
                }
                _ => {}
            }
        }
    }

    if to_remove.is_empty() {
        return;
    }

    // Collect all known function names for ConstStr reference tracking.
    let known_functions: HashSet<String> = module.functions.keys().cloned().collect();

    // Build call graph, including indirect references via ConstStr.
    // Also track which functions have their address taken (for conservative
    // retention — indirect calls via CallPtr/DynCall can target them).
    let mut call_graph: HashMap<String, Vec<String>> = HashMap::new();
    let mut address_taken: HashSet<String> = HashSet::new();

    for (name, func) in &module.functions {
        let mut callees = Vec::new();
        for (_, inst) in &func.instructions {
            match inst {
                Inst::Call { func: callee, .. } => {
                    callees.push(callee.clone());
                }
                Inst::ConstStr { value } => {
                    // ConstStr containing a function name = address taken
                    // (used by spawn: p_thread_spawn(func_name, ...))
                    if known_functions.contains(value) {
                        address_taken.insert(value.clone());
                        callees.push(value.clone());
                    }
                }
                Inst::ConstFnRef { name } => {
                    // Function reference — address taken
                    let name = crate::ir::c_fn_target(name);
                    if known_functions.contains(name) {
                        address_taken.insert(name.to_string());
                        callees.push(name.to_string());
                    }
                }
                Inst::CallPtr { .. } | Inst::DynCall { .. } => {
                    // Indirect call — can't determine target statically.
                    // We conservatively keep all address-taken functions.
                    // (No specific edge added here; address_taken set handles retention.)
                }
                _ => {}
            }
        }
        call_graph.insert(name.clone(), callees);
    }

    // BFS from all entry points to find reachable functions.
    // Skip functions in to_remove (ungranted capabilities).
    // Address-taken functions are kept even if not directly reachable
    // (they may be called indirectly via CallPtr/DynCall), UNLESS they
    // require ungranted capabilities (in to_remove).
    let mut reachable: HashSet<String> = HashSet::new();
    let mut queue: Vec<String> = Vec::new();

    // Start from all entry points.
    for entry in &["main", "_start"] {
        if module.functions.contains_key(*entry) && !to_remove.contains(*entry) {
            queue.push(entry.to_string());
        }
    }

    while let Some(name) = queue.pop() {
        if reachable.contains(&name) || to_remove.contains(&name) {
            continue;
        }
        reachable.insert(name.clone());
        if let Some(callees) = call_graph.get(&name) {
            for callee in callees {
                if !reachable.contains(callee) {
                    queue.push(callee.clone());
                }
            }
        }
    }

    // Conservatively keep address-taken functions (indirect call targets),
    // unless they require ungranted capabilities.
    for fname in &address_taken {
        if !to_remove.contains(fname) {
            reachable.insert(fname.clone());
        }
    }

    // Remove unreachable functions (transitive closure of capability stripping).
    let removed: Vec<String> = module.functions.keys()
        .filter(|k| !reachable.contains(*k))
        .cloned()
        .collect();
    for name in &removed {
        module.functions.remove(name);
        module.function_effects.remove(name);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ir::{IrModule, IrFunction, BlockId, Effect, EffectSet, IrType, ValueMeta, Region};

    /// Build a minimal IrModule with the given functions and effects.
    fn make_module(
        funcs: &[(&str, &[&str], Option<&[Effect]>)],
    ) -> IrModule {
        let mut module = IrModule::new();
        for &(name, callees, effects) in funcs {
            let mut func = IrFunction::new(name.to_string(), IrType::I64);
            for callee in callees {
                let vid = func.new_value(ValueMeta {
                    ty: IrType::I64,
                    region: Region::Stack,
                    effects: EffectSet::new(),
                    source_line: None,
                    in_sandbox: false,
                    is_linear: false,
                    borrow_kind: crate::ir::BorrowKind::None,
                });
                func.instructions.insert(vid, Inst::Call {
                    func: callee.to_string(),
                    args: vec![],
                    ret_ty: IrType::I64,
                    effects: EffectSet::new(),
                });
            }
            module.functions.insert(name.to_string(), func);
            let eff = match effects {
                Some(e) => {
                    let mut es = EffectSet::new();
                    for &effect in e {
                        es.add(effect);
                    }
                    es
                }
                None => EffectSet::new(),
            };
            module.function_effects.insert(name.to_string(), eff);
        }
        module
    }

    #[test]
    fn strip_caps_removes_ungranted_net_function() {
        // main calls net_func (requires Net) and pure_func (no caps).
        // Granting only IO should strip net_func and keep pure_func.
        let mut module = make_module(&[
            ("main", &["net_func", "pure_func"], None),
            ("net_func", &[], Some(&[Effect::Net])),
            ("pure_func", &[], None),
        ]);

        strip_ungranted_caps(&mut module, &["IO".to_string()]);

        assert!(module.functions.contains_key("main"), "main must survive");
        assert!(!module.functions.contains_key("net_func"), "net_func requires Net — should be stripped");
        assert!(module.functions.contains_key("pure_func"), "pure_func has no caps — should survive");
    }

    #[test]
    fn strip_caps_transitive_closure() {
        // main calls helper, helper calls net_func.
        // If net_func is stripped, helper becomes unreachable (only called by main
        // but main no longer calls it through a stripped path).
        // Actually: main calls helper directly, helper calls net_func.
        // helper itself doesn't require Net, but its callee net_func does.
        // After stripping net_func, helper is still reachable from main,
        // but net_func is gone. helper's call to net_func becomes a dead edge.
        let mut module = make_module(&[
            ("main", &["helper"], None),
            ("helper", &["net_func"], None),
            ("net_func", &[], Some(&[Effect::Net])),
        ]);

        strip_ungranted_caps(&mut module, &["IO".to_string()]);

        assert!(module.functions.contains_key("main"));
        assert!(module.functions.contains_key("helper"), "helper doesn't require Net — should survive");
        assert!(!module.functions.contains_key("net_func"), "net_func should be stripped");
    }

    #[test]
    fn strip_caps_transitive_closure_eliminates_orphans() {
        // main calls foo, foo calls bar, bar calls net_func.
        // If net_func is stripped, bar is still reachable from main→foo→bar.
        // But if ONLY bar calls net_func, and bar itself doesn't require Net,
        // bar survives. The transitive closure removes net_func only.
        // Now test: orphan_func is only called by net_func.
        // After stripping net_func, orphan_func becomes unreachable.
        let mut module = make_module(&[
            ("main", &["net_func"], None),
            ("net_func", &["orphan_func"], Some(&[Effect::Net])),
            ("orphan_func", &[], None),
        ]);

        strip_ungranted_caps(&mut module, &["IO".to_string()]);

        assert!(module.functions.contains_key("main"));
        assert!(!module.functions.contains_key("net_func"), "net_func should be stripped");
        assert!(!module.functions.contains_key("orphan_func"), "orphan_func only called by stripped net_func — transitive DCE");
    }

    #[test]
    fn strip_caps_keeps_all_when_granted() {
        // When all capabilities are granted, nothing should be stripped.
        let mut module = make_module(&[
            ("main", &["net_func", "io_func"], None),
            ("net_func", &[], Some(&[Effect::Net])),
            ("io_func", &[], Some(&[Effect::IO])),
        ]);

        strip_ungranted_caps(&mut module, &["IO".to_string(), "Net".to_string()]);

        assert!(module.functions.contains_key("main"));
        assert!(module.functions.contains_key("net_func"));
        assert!(module.functions.contains_key("io_func"));
    }

    #[test]
    fn strip_caps_keeps_entry_points() {
        // _start should survive even if it's not called by main.
        let mut module = make_module(&[
            ("main", &[], None),
            ("_start", &["helper"], None),
            ("helper", &[], None),
        ]);

        strip_ungranted_caps(&mut module, &["IO".to_string()]);

        assert!(module.functions.contains_key("main"), "main must survive");
        assert!(module.functions.contains_key("_start"), "_start must survive (entry point)");
        assert!(module.functions.contains_key("helper"), "helper called by _start — should survive");
    }

    #[test]
    fn strip_caps_noop_when_nothing_to_strip() {
        // No functions require ungranted caps — should be a no-op.
        let mut module = make_module(&[
            ("main", &["pure_func"], None),
            ("pure_func", &[], None),
        ]);

        strip_ungranted_caps(&mut module, &["IO".to_string()]);

        assert!(module.functions.contains_key("main"));
        assert!(module.functions.contains_key("pure_func"));
    }
    #[test]
    fn root_imported_struct_literal_parses_after_imports() {
        let dir = std::env::temp_dir().join(format!(
            "fidesc-import-struct-{}-{}",
            std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join("imported.fd"), "module imported;
pub struct Imported { pub a: i64 }
").unwrap();
        let main_path = dir.join("main.fd");
        let main_src = "use imported;
fn main() -> i64 {
    val x: Imported = Imported { a: 7 };
    return x.a;
}
";
        std::fs::write(&main_path, main_src).unwrap();
        let built = build_program_with_path(main_src, Some(main_path.to_str().unwrap()));
        let _ = std::fs::remove_dir_all(&dir);
        assert!(built.is_ok(), "imported root struct literal rejected: {:?}", built.err());
    }

    /// Two modules that import each other: the loader put each back until
    /// the other was loaded, forever (a `fidesc ccompile` was found after
    /// hours, at 100% of a core). fid rejects the cycle as well (E041).
    #[test]
    fn import_cycle_is_reported() {
        let dir = std::env::temp_dir().join(format!(
            "fidesc-import-cycle-{}-{}",
            std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join("modb.fd"), "use modc;\npub fn hello_b() -> str {\n    return \"B\" + hello_c();\n}\n").unwrap();
        std::fs::write(dir.join("modc.fd"), "use modb;\npub fn hello_c() -> str {\n    return \"C\";\n}\n").unwrap();
        let main_path = dir.join("main.fd");
        let main_src = "use modb;\nfn main() -> i64 {\n    return 0;\n}\n";
        std::fs::write(&main_path, main_src).unwrap();
        let built = build_program_with_path(main_src, Some(main_path.to_str().unwrap()));
        let _ = std::fs::remove_dir_all(&dir);
        let err = built.err().unwrap_or_else(|| panic!("an import cycle was accepted"));
        let text = err.join("\n");
        assert!(text.contains("Import cycle: modb -> modc -> modb"), "{text:?}");
    }

}

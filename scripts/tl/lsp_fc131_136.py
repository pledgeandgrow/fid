#!/usr/bin/env python3
"""FC131, FC133, FC135, FC136 (docs/roadmap/compiler-roadmap.md): the
language server's `use` resolution, diagnostics, rename and hover, driven
over stdio like lsp_probe.py.

  FC131  definition finds the declaration in the module a `use` names, as
         the compiler finds it: a `compiler::lexer` function called from
         compiler/main.fd (compiler/lexer.fd, not compiler/compiler/lexer.fd),
         a stdlib function (stdlib/<m>.fd), a pact function
         (ark_modules/<pact>/src/lib.fd beside an ark.toml).
  FC133  diagnostics: an unused import is a warning (severity 2); an error
         carries its E-code and a range wider than one column.
  FC135  rename of `A.sum` leaves `B.sum` (and its calls) alone; renaming
         to `fn` (a keyword) or `1x` is an error response.
  FC136  hover over a local gives its type; over a documented function, its
         `///` text.

The server runs with the repository as its working directory and its root
(rootUri), as an editor opened on it does.

Usage: python3 scripts/tl/lsp_fc131_136.py <fid>
Prints one `ok`/`FAIL` line per check; the exit status is 1 on any FAIL.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SHAPES = """pub fn area(w: i64, h: i64) -> i64 {
    return w * h;
}
"""

UNUSED = """use shapes;

fn main() {
    var count: i64 = 3;
    println(int_to_str(count));
}
"""

BAD = """fn main() {
    var count: i64 = 3;
    println(int_to_str(count + nope_value));
}
"""

STDLIB_USER = """use encoding;

fn main() {
    println(hex_encode("hi"));
}
"""

PACT_LIB = """/// A pact's function.
pub fn pact_greet(name: str) -> str {
    return "hello " + name;
}
"""

PACT_USER = """use greetpact;

fn main() {
    println(pact_greet("x"));
}
"""

TWO_SUMS = """struct A {
    v: i64,
}

struct B {
    v: i64,
}

impl A {
    fn sum(self) -> i64 {
        return self.v;
    }
}

impl B {
    fn sum(self) -> i64 {
        return self.v * 2;
    }
}

fn main() {
    var a: A = A { v: 1 };
    var b: B = B { v: 2 };
    println(int_to_str(a.sum() + b.sum()));
}
"""

HOVER = """/// Adds two numbers.
/// The result is their sum.
fn add(x: i64, y: i64) -> i64 {
    return x + y;
}

fn main() {
    var count: i64 = add(1, 2);
    var other = add(count, 3);
    println(int_to_str(count + other));
}
"""


def send(proc, msg):
    body = json.dumps(msg, ensure_ascii=False).encode("utf-8")
    proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    proc.stdin.flush()


def read_message(proc):
    length = 0
    while True:
        line = proc.stdout.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1].strip())
    return json.loads(proc.stdout.read(length).decode("utf-8"))


def file_uri(path):
    p = os.path.abspath(path).replace("\\", "/")
    return "file://" + p if p.startswith("/") else "file:///" + p


def uri_path(uri):
    p = uri[len("file://"):] if uri.startswith("file://") else uri
    p = p.replace("%20", " ").replace("%3A", ":").replace("%3a", ":")
    if len(p) >= 3 and p[0] == "/" and p[2] == ":":
        p = p[1:]
    return os.path.normcase(os.path.normpath(p))


class Session:
    def __init__(self, fid):
        self.proc = subprocess.Popen([fid, "lsp"], stdin=subprocess.PIPE, cwd=REPO,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.rid = 0
        self.pubs = {}

    def request_msg(self, method, params):
        self.rid += 1
        rid = self.rid
        send(self.proc, {"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        while True:
            msg = read_message(self.proc)
            if msg is None:
                return None
            if msg.get("method") == "textDocument/publishDiagnostics":
                p = msg.get("params", {})
                self.pubs[p.get("uri")] = p.get("diagnostics", [])
            elif msg.get("id") == rid:
                return msg

    def request(self, method, params):
        return (self.request_msg(method, params) or {}).get("result")

    def notify(self, method, params):
        send(self.proc, {"jsonrpc": "2.0", "method": method, "params": params})

    def open(self, uri, text):
        self.notify("textDocument/didOpen",
                    {"textDocument": {"uri": uri, "languageId": "fides", "version": 1, "text": text}})
        # the diagnostics of didOpen come before the answer of any request
        self.request("textDocument/documentSymbol", {"textDocument": {"uri": uri}})
        return self.pubs.get(uri)

    def stop(self):
        try:
            self.request("shutdown", None)
            self.notify("exit", None)
            self.proc.wait(timeout=60)
        except Exception:
            self.proc.kill()


def write(d, name, text):
    path = os.path.join(d, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return file_uri(path)


def pos_of(text, needle, nth=0, offset=0):
    """(0-based line, column) of the nth `needle` in `text`, plus offset."""
    at = -1
    for _ in range(nth + 1):
        at = text.index(needle, at + 1)
    line = text.count("\n", 0, at)
    col = at - (text.rfind("\n", 0, at) + 1)
    return {"line": line, "character": col + offset}


def decl_line(text, pattern):
    for i, l in enumerate(text.split("\n")):
        if re.match(pattern, l):
            return i
    return -1


def location(r):
    if isinstance(r, list):
        r = r[0] if r else None
    return r


def main():
    fid = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "release/fid.exe")
    fails = 0

    def check(label, cond):
        nonlocal fails
        print(("  ok    " if cond else "  FAIL  ") + label)
        if not cond:
            fails += 1

    tmp = tempfile.mkdtemp(prefix="fid-lspfc131-")
    s = Session(fid)
    s.request("initialize", {"capabilities": {}, "rootUri": file_uri(REPO)})
    s.notify("initialized", {})

    # --- FC131: definition through `use` ---------------------------------
    main_path = os.path.join(REPO, "compiler", "main.fd")
    lexer_path = os.path.join(REPO, "compiler", "lexer.fd")
    with open(main_path, encoding="utf-8") as f:
        main_text = f.read()
    with open(lexer_path, encoding="utf-8") as f:
        lexer_text = f.read()
    fn = "lex_set_default_edition"
    main_uri = file_uri(main_path)
    s.open(main_uri, main_text)
    d = location(s.request("textDocument/definition", {
        "textDocument": {"uri": main_uri}, "position": pos_of(main_text, fn + "(", 0, 2)}))
    want = decl_line(lexer_text, r"(pub )?fn %s\(" % fn)
    check("FC131 definition of compiler::lexer's %s from compiler/main.fd: compiler/lexer.fd line %d (%r)"
          % (fn, want + 1, d),
          d is not None and uri_path(d["uri"]) == os.path.normcase(os.path.normpath(lexer_path))
          and d["range"]["start"]["line"] == want)

    std_uri = write(tmp, "stduser.fd", STDLIB_USER)
    s.open(std_uri, STDLIB_USER)
    enc = os.path.join(REPO, "stdlib", "encoding.fd")
    with open(enc, encoding="utf-8") as f:
        enc_text = f.read()
    d = location(s.request("textDocument/definition", {
        "textDocument": {"uri": std_uri}, "position": pos_of(STDLIB_USER, "hex_encode", 0, 2)}))
    want = decl_line(enc_text, r"(pub )?fn hex_encode\(")
    check("FC131 definition of the stdlib function hex_encode: stdlib/encoding.fd line %d (%r)" % (want + 1, d),
          d is not None and uri_path(d["uri"]) == os.path.normcase(os.path.normpath(enc))
          and d["range"]["start"]["line"] == want)

    proj = os.path.join(tmp, "proj")
    write(proj, "ark.toml", '[package]\nname = "app"\nversion = "0.1.0"\n\n[dependencies]\ngreetpact = { path = "../greetpact" }\n')
    write(proj, os.path.join("ark_modules", "greetpact", "src", "lib.fd"), PACT_LIB)
    pact_uri = write(proj, "app.fd", PACT_USER)
    s.open(pact_uri, PACT_USER)
    d = location(s.request("textDocument/definition", {
        "textDocument": {"uri": pact_uri}, "position": pos_of(PACT_USER, "pact_greet", 0, 2)}))
    lib = os.path.join(proj, "ark_modules", "greetpact", "src", "lib.fd")
    check("FC131 definition of the pact function pact_greet: ark_modules/greetpact/src/lib.fd line 2 (%r)" % (d,),
          d is not None and uri_path(d["uri"]) == os.path.normcase(os.path.normpath(lib))
          and d["range"]["start"]["line"] == 1)

    # --- FC133: diagnostics ----------------------------------------------
    write(tmp, "shapes.fd", SHAPES)
    un_uri = write(tmp, "unused.fd", UNUSED)
    diags = s.open(un_uri, UNUSED) or []
    warn = [x for x in diags if x.get("severity") == 2 and "unused import" in x.get("message", "")]
    check("FC133 an unused import is a warning, severity 2 (%r)" % (diags,), len(warn) == 1)
    check("FC133 the warning is on the `use shapes;` line, over `shapes`",
          len(warn) == 1 and warn[0]["range"]["start"]["line"] == 0
          and warn[0]["range"]["end"]["character"] - warn[0]["range"]["start"]["character"] == len("shapes"))
    bad_uri = write(tmp, "bad.fd", BAD)
    diags = s.open(bad_uri, BAD) or []
    errs = [x for x in diags if x.get("severity") == 1]
    check("FC133 the error has its E-code (%r)" % (diags,),
          len(errs) >= 1 and re.match(r"^E\d+$", str(errs[0].get("code", ""))) is not None)
    if errs:
        r = errs[0]["range"]
        width = r["end"]["character"] - r["start"]["character"]
        check("FC133 the error's range is the name, wider than one column (%r)" % (r,),
              r["start"]["line"] == 2 and r["end"]["line"] == 2 and width == len("nope_value"))
    else:
        check("FC133 the error's range is the name, wider than one column (no error)", False)

    # --- FC135: rename ----------------------------------------------------
    two_uri = write(tmp, "twosums.fd", TWO_SUMS)
    s.open(two_uri, TWO_SUMS)
    res = s.request("textDocument/rename", {"textDocument": {"uri": two_uri},
                                            "position": pos_of(TWO_SUMS, "a.sum", 0, 3), "newName": "total"})
    edits = ((res or {}).get("changes") or {}).get(two_uri, [])
    got = sorted((e["range"]["start"]["line"], e["range"]["start"]["character"]) for e in edits)
    a_decl = pos_of(TWO_SUMS, "fn sum", 0, 3)
    a_call = pos_of(TWO_SUMS, "a.sum", 0, 2)
    want = sorted([(a_decl["line"], a_decl["character"]), (a_call["line"], a_call["character"])])
    check("FC135 rename of A's sum: A's `fn sum` and `a.sum` only, B's left alone (%r, want %r)" % (got, want),
          got == want)
    res = s.request("textDocument/rename", {"textDocument": {"uri": two_uri},
                                            "position": pos_of(TWO_SUMS, "fn sum", 1, 3), "newName": "double"})
    edits = ((res or {}).get("changes") or {}).get(two_uri, [])
    got = sorted((e["range"]["start"]["line"], e["range"]["start"]["character"]) for e in edits)
    b_decl = pos_of(TWO_SUMS, "fn sum", 1, 3)
    b_call = pos_of(TWO_SUMS, "b.sum", 0, 2)
    want = sorted([(b_decl["line"], b_decl["character"]), (b_call["line"], b_call["character"])])
    check("FC135 rename at B's `fn sum`: B's declaration and `b.sum` only (%r, want %r)" % (got, want),
          got == want)
    for bad in ("fn", "1x"):
        msg = s.request_msg("textDocument/rename", {"textDocument": {"uri": two_uri},
                                                    "position": pos_of(TWO_SUMS, "a.sum", 0, 3), "newName": bad})
        check("FC135 rename to %r is an error (%r)" % (bad, msg),
              msg is not None and "error" in msg and msg.get("result") is None)

    # --- FC136: hover -----------------------------------------------------
    hv_uri = write(tmp, "hover.fd", HOVER)
    s.open(hv_uri, HOVER)

    def hover(p):
        r = s.request("textDocument/hover", {"textDocument": {"uri": hv_uri}, "position": p}) or {}
        return (r.get("contents") or {}).get("value", "")

    h = hover(pos_of(HOVER, "count +", 0, 1))
    check("FC136 hover over the local count: its type i64 (%r)" % h, "count" in h and "i64" in h)
    h = hover(pos_of(HOVER, "other)", 0, 1))
    check("FC136 hover over the local other (no annotation): add's result i64 (%r)" % h, "other" in h and "i64" in h)
    h = hover(pos_of(HOVER, "add(1", 0, 1))
    check("FC136 hover over the documented add: signature and doc text (%r)" % h,
          "fn add(" in h and "Adds two numbers." in h and "The result is their sum." in h)
    two_h = s.request("textDocument/hover", {"textDocument": {"uri": two_uri},
                                             "position": pos_of(TWO_SUMS, "b.sum", 0, 3)}) or {}
    tv = (two_h.get("contents") or {}).get("value", "")
    check("FC136 hover over b.sum: B's method, not A's (%r)" % tv, "B::sum" in tv)

    s.stop()
    if fails:
        print("lsp_fc131_136: %d failure(s)" % fails)
        return 1
    print("lsp_fc131_136: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

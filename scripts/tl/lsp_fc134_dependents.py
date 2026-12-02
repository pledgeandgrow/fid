#!/usr/bin/env python3
"""FC134 (docs/roadmap/compiler-roadmap.md): a change to a module re-checks
the open documents that import it, driven over stdio like lsp_probe.py.

  shapes.fd declares `area`; app.fd (`use shapes;`) calls it; other.fd
  imports nothing. All three are open.
  1. shapes.fd loses `area` (written to disk, then didChange): app.fd gets
     a publishDiagnostics with an error although it was not edited;
     other.fd gets none.
  2. `area` comes back (written, then didSave only): app.fd's diagnostics
     are published again, empty.
  3. through an open document: lib2.fd uses shapes, top.fd uses lib2;
     shapes.fd changes and top.fd is re-checked too.

Before FC134, didChange published the changed document's diagnostics only.
An imported module is read from its file, so the probe saves each change
first, as an editor does before its didSave.

Usage: python3 scripts/tl/lsp_fc134_dependents.py <fid>
Prints one `ok`/`FAIL` line per check; the exit status is 1 on any FAIL.
"""
import json
import os
import subprocess
import sys
import tempfile

SHAPES_WITH = """pub fn area(w: i64, h: i64) -> i64 {
    return w * h;
}

pub fn perimeter(w: i64, h: i64) -> i64 {
    return 2 * (w + h);
}
"""

SHAPES_WITHOUT = """pub fn perimeter(w: i64, h: i64) -> i64 {
    return 2 * (w + h);
}
"""

APP = """use shapes;

fn main() {
    println(int_to_str(area(2, 3)));
}
"""

OTHER = """fn main() {
    println("other");
}
"""

LIB2 = """use shapes;

pub fn twice_area(w: i64) -> i64 {
    return 2 * area(w, w);
}
"""

TOP = """use lib2;

fn main() {
    println(int_to_str(twice_area(3)));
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


class Session:
    def __init__(self, fid):
        self.proc = subprocess.Popen([fid, "lsp"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.rid = 0

    def request(self, method, params):
        """Send a request; the publishDiagnostics notifications that came
        before its answer, as {uri: [diagnostics of the last one]}, and the
        result."""
        self.rid += 1
        rid = self.rid
        send(self.proc, {"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        pubs = {}
        while True:
            msg = read_message(self.proc)
            if msg is None:
                return pubs, None
            if msg.get("method") == "textDocument/publishDiagnostics":
                p = msg.get("params", {})
                pubs[p.get("uri")] = p.get("diagnostics", [])
            elif msg.get("id") == rid:
                return pubs, msg.get("result")

    def notify(self, method, params):
        send(self.proc, {"jsonrpc": "2.0", "method": method, "params": params})

    def sync(self, uri):
        """The diagnostics published since the last sync: a request the
        server answers after every notification sent before it."""
        pubs, _ = self.request("textDocument/documentSymbol", {"textDocument": {"uri": uri}})
        return pubs

    def open(self, uri, text):
        self.notify("textDocument/didOpen",
                    {"textDocument": {"uri": uri, "languageId": "fides", "version": 1, "text": text}})

    def change(self, uri, text, version):
        self.notify("textDocument/didChange",
                    {"textDocument": {"uri": uri, "version": version},
                     "contentChanges": [{"text": text}]})

    def save(self, uri):
        self.notify("textDocument/didSave", {"textDocument": {"uri": uri}})

    def stop(self):
        try:
            self.request("shutdown", None)
            self.notify("exit", None)
            self.proc.wait(timeout=30)
        except Exception:
            self.proc.kill()


def write(tmp, name, text):
    path = os.path.join(tmp, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return "file://" + path.replace("\\", "/")


def main():
    fid = sys.argv[1] if len(sys.argv) > 1 else "release/fid.exe"
    fails = 0

    def check(label, cond):
        nonlocal fails
        print(("  ok    " if cond else "  FAIL  ") + label)
        if not cond:
            fails += 1

    tmp = tempfile.mkdtemp(prefix="fid-lspfc134-")
    shapes = write(tmp, "shapes.fd", SHAPES_WITH)
    app = write(tmp, "app.fd", APP)
    other = write(tmp, "other.fd", OTHER)
    s = Session(fid)
    s.request("initialize", {"capabilities": {}})
    s.notify("initialized", {})
    s.open(shapes, SHAPES_WITH)
    s.open(app, APP)
    s.open(other, OTHER)
    pubs = s.sync(app)
    check("app.fd checks clean when opened (%r)" % pubs.get(app),
          app in pubs and len(pubs[app]) == 0)

    # 1. `area` removed from shapes.fd: app.fd gets an error
    write(tmp, "shapes.fd", SHAPES_WITHOUT)
    s.change(shapes, SHAPES_WITHOUT, 2)
    pubs = s.sync(shapes)
    check("didChange of shapes.fd publishes app.fd's diagnostics (%s)" % sorted(pubs),
          app in pubs)
    check("app.fd has an error for the removed function (%r)" % pubs.get(app),
          len(pubs.get(app) or []) > 0)
    check("other.fd (no use of shapes) is not re-published", other not in pubs)

    # 2. `area` back, saved: didSave re-checks app.fd
    write(tmp, "shapes.fd", SHAPES_WITH)
    s.save(shapes)
    pubs = s.sync(shapes)
    check("didSave of shapes.fd publishes app.fd's diagnostics (%s)" % sorted(pubs),
          app in pubs)
    check("app.fd is clean again (%r)" % pubs.get(app),
          app in pubs and len(pubs[app]) == 0)

    # 3. through an open document: top.fd uses lib2.fd, which uses shapes
    lib2 = write(tmp, "lib2.fd", LIB2)
    top = write(tmp, "top.fd", TOP)
    s.change(shapes, SHAPES_WITH, 3)
    s.open(lib2, LIB2)
    s.open(top, TOP)
    s.sync(top)
    write(tmp, "shapes.fd", SHAPES_WITHOUT)
    s.change(shapes, SHAPES_WITHOUT, 4)
    pubs = s.sync(shapes)
    check("lib2.fd (use shapes) re-checked, with an error (%r)" % pubs.get(lib2),
          len(pubs.get(lib2) or []) > 0)
    check("top.fd (use lib2) re-checked too (%s)" % sorted(pubs), top in pubs)
    s.stop()

    if fails:
        print("lsp_fc134_dependents: %d failure(s)" % fails)
        return 1
    print("lsp_fc134_dependents: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

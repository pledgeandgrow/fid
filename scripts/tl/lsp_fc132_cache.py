#!/usr/bin/env python3
"""FC132 (docs/roadmap/compiler-roadmap.md): the language server reuses the
last checked program across requests.

  Opens compiler/main.fd (didOpen: one check, its diagnostics published),
  then sends 20 hovers on different symbols of the file. With the cache
  (FID_LSP_CACHE unset) the 20 hovers reuse the program the didOpen check
  built: `$/fid/stats` reports 1 build. With FID_LSP_CACHE=0 every hover
  builds again (21). A fid without the `$/fid/stats` request (before FC132)
  answers it with "method not found": the probe then reports the times only.

Usage: python3 scripts/tl/lsp_fc132_cache.py <fid> [--hovers N] [--file F]
Prints the wall time of didOpen and of the hovers, the build count, and one
`ok`/`FAIL` line (FAIL: more than one build with the cache on, or a hover
with no answer at all). Exit status 1 on FAIL. FID_LSP_CACHE in the
environment is passed through to the server.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]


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
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     cwd=str(ROOT))
        self.rid = 0
        self.pubs = {}

    def request(self, method, params):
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

    def notify(self, method, params):
        send(self.proc, {"jsonrpc": "2.0", "method": method, "params": params})

    def close(self):
        try:
            self.request("shutdown", None)
            self.notify("exit", None)
            self.proc.wait(timeout=30)
        except Exception:
            self.proc.kill()


def hover_points(text, n):
    """n (line, character, word) places: calls `name(` of distinct names
    past the file's `use` lines, spread over the file."""
    lines = text.split("\n")
    cands = []
    seen = set()
    for li, l in enumerate(lines):
        s = l.lstrip()
        if s.startswith("//") or s.startswith("use ") or s.startswith("module "):
            continue
        for m in re.finditer(r"\b([a-z_][A-Za-z0-9_]{3,})\(", l):
            w = m.group(1)
            if w in seen or w in ("if", "while", "match", "return", "str_len"):
                continue
            # not inside a string literal (a crude count of the quotes before)
            if l[:m.start()].count('"') % 2 == 1:
                continue
            seen.add(w)
            cands.append((li, m.start() + 1, w))
            break
    if len(cands) <= n:
        return cands
    step = len(cands) / float(n)
    return [cands[int(i * step)] for i in range(n)]


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    fid = os.path.abspath(args[0])
    n = 20
    target = ROOT / "compiler" / "main.fd"
    i = 1
    while i < len(args):
        if args[i] == "--hovers":
            n = int(args[i + 1])
            i += 2
        elif args[i] == "--file":
            target = pathlib.Path(args[i + 1]).resolve()
            i += 2
        else:
            i += 1
    text = target.read_text(encoding="utf-8")
    uri = target.as_uri()
    points = hover_points(text, n)
    cache = os.environ.get("FID_LSP_CACHE", "")
    print("fid:", fid)
    print("file:", target, "(%d lines), %d hovers, FID_LSP_CACHE=%s" % (text.count("\n"), len(points), cache or "(unset)"))

    s = Session(fid)
    s.request("initialize", {"processId": None, "rootUri": ROOT.as_uri(), "capabilities": {}})
    s.notify("initialized", {})
    t0 = time.time()
    s.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "fides", "version": 1, "text": text}})
    # the answer to a request comes after the didOpen's diagnostics
    s.request("textDocument/documentSymbol", {"textDocument": {"uri": uri}})
    t_open = time.time() - t0
    print("didOpen + diagnostics: %.2f s (%d diagnostics)" % (t_open, len(s.pubs.get(uri, []))))

    answered = 0
    t1 = time.time()
    for (li, ch, w) in points:
        th = time.time()
        r = s.request("textDocument/hover", {"textDocument": {"uri": uri}, "position": {"line": li, "character": ch}})
        dt = time.time() - th
        res = r.get("result") if r else None
        got = "content" if res else "null"
        if r is not None and "error" not in r:
            answered += 1
        print("  hover %-28s line %5d: %6.2f s  %s" % (w, li + 1, dt, got))
    t_hov = time.time() - t1
    print("20 hovers" if len(points) == 20 else "%d hovers" % len(points), "total: %.2f s (%.2f s each)" % (t_hov, t_hov / max(1, len(points))))

    st = s.request("$/fid/stats", {})
    builds = None
    if st is not None and "result" in st and isinstance(st["result"], dict):
        r = st["result"]
        builds = r.get("builds")
        print("stats: builds %s, cache hits %s, file reads %s, file cache hits %s" % (
            r.get("builds"), r.get("cacheHits"), r.get("fileReads"), r.get("fileCacheHits")))
    else:
        print("stats: no $/fid/stats in this fid (before FC132): time only")
    print("wall: %.2f s" % (time.time() - t0))
    s.close()

    fail = answered < len(points)
    if builds is not None and cache != "0" and builds != 1:
        fail = True
    if builds is not None and cache == "0" and builds != 1 + len(points):
        fail = True
    if fail:
        print("FAIL: builds %s with %d hovers (%d answered), FID_LSP_CACHE=%s" % (builds, len(points), answered, cache or "(unset)"))
        return 1
    print("ok: builds %s with %d hovers" % (builds if builds is not None else "(not counted)", len(points)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

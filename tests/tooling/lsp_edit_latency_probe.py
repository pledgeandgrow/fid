#!/usr/bin/env python3
"""CN42 (docs/roadmap/cons-roadmap.md): how long the language server takes
to publish diagnostics after an edit that changes one function, on a large
program.

Usage: python3 tests/tooling/lsp_edit_latency_probe.py <fid> <file.fd>
           [--edits N] [--limit-ms MS]

Starts `<fid> lsp`, opens <file.fd> (didOpen with its text; the first
diagnostics are waited for and timed as "open"), then N times (default 5)
changes the constant of the program's first function (`x + <k>` in
bench/gen_lines.py's programs, as its --touch does; any file: the first
integer literal after `=`, `+`, `*` or `%` following the first `fn`) and
sends the whole new text as didChange (full-document sync: what an editor
sends before its save; the server's diagnostics answer it); the time from
sending the change to the publishDiagnostics for the file is one sample. Prints the open time and every sample, then "edit
min/median ms"; exit 1 when the median is over --limit-ms (default 200), 2
when the server published nothing or died.
"""
import json
import os
import re
import subprocess
import sys
import time

CONST = re.compile(r"[=+*%] ([0-9]+)(?![0-9])")


def send(proc, msg):
    body = json.dumps(msg).encode("utf-8")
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


def wait_diags(proc, uri):
    while True:
        msg = read_message(proc)
        if msg is None:
            return None
        if msg.get("method") == "textDocument/publishDiagnostics" and msg["params"].get("uri") == uri:
            return msg["params"]["diagnostics"]


def edit(text, k):
    """The text with the first function's constant changed (k-th edit)."""
    at = text.find("fn ")
    m = CONST.search(text, max(at, 0))
    if not m:
        return text + chr(10) + "// edit %d" % k + chr(10)
    a, b = m.span(1)
    return text[:a] + str(int(m.group(1)) + 1) + text[b:]


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    fid, path = args[0], args[1]
    edits, limit = 5, 200.0
    if "--edits" in args:
        edits = int(args[args.index("--edits") + 1])
    if "--limit-ms" in args:
        limit = float(args[args.index("--limit-ms") + 1])
    path = os.path.abspath(path)
    if os.path.exists(fid):
        fid = os.path.abspath(fid)
    uri ="file:///" + path.replace(os.sep, "/").lstrip("/")
    text = open(path, encoding="utf-8").read()
    proc = subprocess.Popen([fid, "lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, cwd=os.path.dirname(path))
    send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"capabilities": {}, "rootUri": None}})
    while True:
        msg = read_message(proc)
        if msg is None:
            print("FAIL the server answered nothing")
            return 2
        if msg.get("id") == 1:
            break
    send(proc, {"jsonrpc": "2.0", "method": "initialized", "params": {}})
    t0 = time.perf_counter()
    send(proc, {"jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": uri, "languageId": "fides", "version": 1, "text": text}}})
    d = wait_diags(proc, uri)
    if d is None:
        print("FAIL no diagnostics after didOpen")
        return 2
    print("open: %.0f ms, %d diagnostics" % ((time.perf_counter() - t0) * 1000, len(d)))
    samples = []
    for k in range(edits):
        text = edit(text, k)
        t0 = time.perf_counter()
        send(proc, {"jsonrpc": "2.0", "method": "textDocument/didChange",
                    "params": {"textDocument": {"uri": uri, "version": k + 2},
                               "contentChanges": [{"text": text}]}})
        d = wait_diags(proc, uri)
        ms = (time.perf_counter() - t0) * 1000
        if d is None:
            print("FAIL no diagnostics after edit %d" % (k + 1))
            return 2
        samples.append(ms)
        print("edit %d: %.0f ms, %d diagnostics" % (k + 1, ms, len(d)))
    send(proc, {"jsonrpc": "2.0", "id": 9, "method": "shutdown", "params": None})
    send(proc, {"jsonrpc": "2.0", "method": "exit", "params": None})
    try:
        proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()
    s = sorted(samples)
    med = s[len(s) // 2]
    print("edit min/median ms: %.0f / %.0f (limit %.0f)" % (s[0], med, limit))
    return 0 if med <= limit else 1


if __name__ == "__main__":
    sys.exit(main())

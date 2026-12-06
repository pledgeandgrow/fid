#!/usr/bin/env python3
# FC147: `fid debug <file.fd> --dap` end to end (compiler/debugger.fd,
# Debugger_run_dap). Writes a small program to a temporary directory, starts
# the DAP server on it and drives one session over stdio:
#   initialize (capabilities), launch, the initialized event,
#   setBreakpoints (line 2, inside `square`), configurationDone, the stopped
#   event (reason breakpoint), threads, stackTrace (top frame square at
#   line 2, main below it at line 8), scopes, variables (argument n = 4, local
#   sq = 16 after a `next`), evaluate (`n`), continue to the exited and
#   terminated events (exit code 0), disconnect.
# A breakpoint with a condition (`n == 4`) checks supportsConditionalBreakpoints:
# the call square(2) does not stop.
#   FID=release/fid.exe python3 tests/tooling/fid-dap-check.py
# Run from the repository root. Exit 0 when every check passes.
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading

FID = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("FID", "release/fid.exe")
if not os.path.isabs(FID):
    FID = os.path.abspath(FID)
TIMEOUT = float(os.environ.get("FID_DAP_TIMEOUT", "120"))

PROGRAM = """fn square(n: i64) -> i64 {
    var sq: i64 = n * n;
    return sq;
}

fn main() -> i64 {
    var a: i64 = square(2);
    var b: i64 = square(4);
    println(a + b);
    return 0;
}
"""
# line 2: `var sq = n * n;` (the breakpoint), line 3: `return sq;`
BP_LINE = 2

failures = []


def check(cond, what):
    if cond:
        print("ok   " + what)
    else:
        print("FAIL " + what)
        failures.append(what)


class Dap:
    def __init__(self, args, cwd):
        env = dict(os.environ)
        env.setdefault("FID_HOME", os.getcwd())
        self.p = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.seq = 1
        self.msgs = queue.Queue()
        self.pending = []
        self.output = []
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._stderr, daemon=True).start()

    def _stderr(self):
        for line in self.p.stderr:
            sys.stderr.write("[fid] " + line.decode("utf-8", "replace"))

    def _reader(self):
        # Header blocks without Content-Length (the program's own output
        # before a message, debugger.fd's section head) are skipped.
        out = self.p.stdout
        buf = b""
        while True:
            while b"\r\n\r\n" not in buf:
                chunk = out.read1(4096) if hasattr(out, "read1") else out.read(1)
                if not chunk:
                    self.msgs.put(None)
                    return
                buf += chunk
            head, buf = buf.split(b"\r\n\r\n", 1)
            length = -1
            for h in head.split(b"\r\n"):
                if h.startswith(b"Content-Length:"):
                    length = int(h[len(b"Content-Length:"):].strip())
            if length < 0:
                if head.strip():
                    sys.stderr.write("[program] " + head.decode("utf-8", "replace") + "\n")
                continue
            while len(buf) < length:
                chunk = out.read1(4096) if hasattr(out, "read1") else out.read(1)
                if not chunk:
                    self.msgs.put(None)
                    return
                buf += chunk
            body, buf = buf[:length], buf[length:]
            self.msgs.put(json.loads(body.decode("utf-8")))

    def send(self, command, arguments=None):
        msg = {"seq": self.seq, "type": "request", "command": command}
        if arguments is not None:
            msg["arguments"] = arguments
        self.seq += 1
        data = json.dumps(msg).encode("utf-8")
        self.p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
        self.p.stdin.flush()
        return msg["seq"]

    def _next(self):
        if self.pending:
            return self.pending.pop(0)
        m = self.msgs.get(timeout=TIMEOUT)
        if m is None:
            raise EOFError("fid debug --dap closed its output")
        if m.get("type") == "event" and m.get("event") == "output":
            text = m["body"].get("output", "")
            self.output.append(text)
            sys.stderr.write("[output] " + text)
        return m

    def wait(self, pred):
        skipped = []
        try:
            while True:
                m = self._next()
                if pred(m):
                    self.pending = skipped + self.pending
                    return m
                skipped.append(m)
        except queue.Empty:
            self.pending = skipped + self.pending
            return None

    def request(self, command, arguments=None):
        s = self.send(command, arguments)
        return self.wait(lambda m: m.get("type") == "response" and m.get("request_seq") == s)

    def event(self, name):
        return self.wait(lambda m: m.get("type") == "event" and m.get("event") == name)


def body(m):
    return (m or {}).get("body") or {}


def var_map(dap, ref):
    r = dap.request("variables", {"variablesReference": ref})
    return {v["name"]: v["value"] for v in body(r).get("variables", [])}


def check_bare_session(tmp, prog):
    """A bare `fid debug --dap` takes its source from the launch request."""
    dap = Dap([FID, "debug", "--dap"], tmp)
    try:
        r = dap.request("initialize", {"adapterID": "fid"})
        check(r is not None and r.get("success"), "bare --dap initialize")
        r = dap.request("launch", {"program": prog, "stopOnEntry": False})
        check(r is not None and r.get("success"), "bare --dap launch supplies the program")
        check(dap.event("initialized") is not None, "bare --dap initialized event")
        r = dap.request("configurationDone")
        check(r is not None and r.get("success"), "bare --dap configurationDone")
        ex = dap.event("exited")
        check(ex is not None and body(ex).get("exitCode") == 0, "bare --dap exited with code 0")
        check("20\n" in "".join(dap.output), "program stdout is a DAP output event")
        check(dap.event("terminated") is not None, "bare --dap terminated event")
        r = dap.request("disconnect", {})
        check(r is not None and r.get("success"), "bare --dap disconnect")
    except (EOFError, BrokenPipeError, OSError) as e:
        check(False, "bare --dap session ended early: %s" % e)
    try:
        dap.p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        dap.p.kill()
        check(False, "bare --dap exits after disconnect")


def main():
    tmp = tempfile.mkdtemp(prefix="fid_dap_check_")
    prog = os.path.join(tmp, "dap_prog.fd")
    with open(prog, "w", newline="\n") as f:
        f.write(PROGRAM)
    dap = Dap([FID, "debug", prog, "--dap"], tmp)
    try:
        r = dap.request("initialize", {"clientID": "fid-dap-check", "adapterID": "fid",
                                       "linesStartAt1": True, "columnsStartAt1": True,
                                       "pathFormat": "path"})
        check(r is not None and r.get("success"), "initialize answered")
        caps = body(r)
        check(caps.get("supportsConfigurationDoneRequest") is True, "supportsConfigurationDoneRequest")
        check(caps.get("supportsConditionalBreakpoints") is True, "supportsConditionalBreakpoints")

        r = dap.request("launch", {"program": prog, "stopOnEntry": False})
        check(r is not None and r.get("success"), "launch succeeded")
        check(dap.event("initialized") is not None, "initialized event")

        r = dap.request("setBreakpoints", {"source": {"path": prog},
                                           "breakpoints": [{"line": BP_LINE, "condition": "n == 4"}]})
        bps = body(r).get("breakpoints", [])
        check(len(bps) == 1 and bps[0].get("verified") and bps[0].get("line") == BP_LINE,
              "breakpoint verified at line %d (got %r)" % (BP_LINE, bps))
        r = dap.request("configurationDone")
        check(r is not None and r.get("success"), "configurationDone")

        st = dap.event("stopped")
        check(st is not None and body(st).get("reason") == "breakpoint",
              "stopped at the breakpoint (got %r)" % body(st))
        r = dap.request("threads")
        check(len(body(r).get("threads", [])) == 1, "one thread")

        r = dap.request("stackTrace", {"threadId": 1})
        frames = body(r).get("stackFrames", [])
        check(len(frames) >= 2, "two frames (got %d)" % len(frames))
        if frames:
            top = frames[0]
            check(top.get("name") == "square" and top.get("line") == BP_LINE,
                  "top frame square at line %d (got %s:%s)" % (BP_LINE, top.get("name"), top.get("line")))
            check(os.path.basename(top.get("source", {}).get("path", "")) == "dap_prog.fd",
                  "top frame's source is the program")
        if len(frames) >= 2:
            check(frames[1].get("name") == "main" and frames[1].get("line") == 8,
                  "caller main at line 8 (got %s:%s)" % (frames[1].get("name"), frames[1].get("line")))
        fid0 = frames[0]["id"] if frames else 1

        r = dap.request("scopes", {"frameId": fid0})
        scopes = {s["name"]: s["variablesReference"] for s in body(r).get("scopes", [])}
        check("Locals" in scopes and "Arguments" in scopes, "scopes Locals and Arguments")
        args = var_map(dap, scopes.get("Arguments", 0))
        check(args.get("n") == "4", "argument n = 4 (the condition skipped n = 2; got %r)" % args)

        r = dap.request("evaluate", {"expression": "n", "frameId": fid0, "context": "repl"})
        check(r is not None and r.get("success") and body(r).get("result") == "4", "evaluate n = 4")
        r = dap.request("evaluate", {"expression": "nothing_here", "frameId": fid0})
        check(r is not None and not r.get("success"), "evaluate of an unknown name fails")

        r = dap.request("next", {"threadId": 1})
        check(r is not None and r.get("success"), "next")
        st = dap.event("stopped")
        check(st is not None and body(st).get("reason") == "step", "stopped after next (step)")
        r = dap.request("stackTrace", {"threadId": 1})
        frames = body(r).get("stackFrames", [])
        check(bool(frames) and frames[0].get("line") == BP_LINE + 1,
              "next stops at line %d" % (BP_LINE + 1))
        fid0 = frames[0]["id"] if frames else 1
        r = dap.request("scopes", {"frameId": fid0})
        scopes = {s["name"]: s["variablesReference"] for s in body(r).get("scopes", [])}
        locs = var_map(dap, scopes.get("Locals", 0))
        check(locs.get("sq") == "16", "local sq = 16 (got %r)" % locs)

        r = dap.request("continue", {"threadId": 1})
        check(r is not None and r.get("success"), "continue")
        ex = dap.event("exited")
        check(ex is not None and body(ex).get("exitCode") == 0, "exited with code 0")
        check(dap.event("terminated") is not None, "terminated event")
        r = dap.request("disconnect", {})
        check(r is not None and r.get("success"), "disconnect")
    except (EOFError, BrokenPipeError, OSError) as e:
        check(False, "session ended early: %s" % e)
    try:
        dap.p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        dap.p.kill()
        check(False, "fid debug --dap exits after disconnect")
    check("20\n" in "".join(dap.output), "program stdout is framed before exited")
    check_bare_session(tmp, prog)
    if failures:
        print("%d check(s) failed" % len(failures))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

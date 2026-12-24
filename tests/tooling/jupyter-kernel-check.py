#!/usr/bin/env python3
"""AI54: the Fides Jupyter kernel (tools/jupyter_kernel.fd) on a connection
file of its own, with no Jupyter installed.

    FID=build/r11/fid.exe python tests/tooling/jupyter-kernel-check.py
    KERNEL=<built kernel exe> FID=<fid> python tests/tooling/jupyter-kernel-check.py

Builds the kernel with `$FID ccompile` unless KERNEL names one, starts it,
then checks, through jupyter_client when it can be imported and through a
ZMTP 3.0 client written here otherwise (ZMTP=1 forces this one):
  1. kernel_info_reply (signed, language fides)
  2. the heartbeat echoes
  3. execute_request "val x: i64 = 6 * 7;\\nx" gives 42 (execute_result or
     stream) and execute_reply status ok with execution_count 1
  4. shutdown_request on control is answered and the kernel exits
Exit 0 when all hold.
"""

import hashlib
import hmac
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CODE = "val x: i64 = 6 * 7;\nx"
FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def find_fid():
    for c in (os.environ.get("FID"), os.path.join(ROOT, "build", "r11", "fid.exe"),
              os.path.join(ROOT, "release", "fid.exe"), os.path.join(ROOT, "release", "fid")):
        if c and os.path.exists(c):
            return os.path.abspath(c)
    return "fid"


def build_kernel(fid, tmp):
    if os.environ.get("KERNEL"):
        return os.path.abspath(os.environ["KERNEL"])
    exe = os.path.join(tmp, "fid-jupyter-kernel" + (".exe" if os.name == "nt" else ""))
    mode = os.environ.get("BUILD", "ccompile")
    cmd = [fid, mode, os.path.join(ROOT, "tools", "jupyter_kernel.fd"), "-o", exe]
    if mode == "emit" and os.name == "nt":
        cmd += ["--target", "x86_64-windows"]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0 or not os.path.exists(exe):
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        print("FAIL building the kernel")
        sys.exit(1)
    return exe


def free_ports(n):
    socks, ports = [], []
    for _ in range(n):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        socks.append(s)
        ports.append(s.getsockname()[1])
    for s in socks:
        s.close()
    return ports


# ─── A ZMTP 3.0 client (NULL mechanism) ─────────────────────────────────────

class Zmtp:
    def __init__(self, port, socket_type):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=60)
        self.buf = b""
        greeting = b"\xff" + b"\x00" * 8 + b"\x7f" + bytes([3, 0]) + b"NULL".ljust(20, b"\x00") + b"\x00" + b"\x00" * 31
        self.s.sendall(greeting)
        peer = self._read(64)
        assert peer[0] == 0xFF and peer[9] == 0x7F and peer[10] == 3, "bad greeting"
        name = b"Socket-Type"
        body = bytes([5]) + b"READY" + bytes([len(name)]) + name + struct.pack(">I", len(socket_type)) + socket_type.encode()
        self.s.sendall(self._frame(body, False, True))
        frames, is_cmd = self._recv_frames()
        assert is_cmd and frames[0][1:6] == b"READY", "no READY"

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise EOFError("connection closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    @staticmethod
    def _frame(body, more, cmd):
        flags = (1 if more else 0) | (4 if cmd else 0)
        if len(body) > 255:
            return bytes([flags | 2]) + struct.pack(">Q", len(body)) + body
        return bytes([flags, len(body)]) + body

    def _recv_frames(self):
        frames = []
        while True:
            flags = self._read(1)[0]
            size = struct.unpack(">Q", self._read(8))[0] if flags & 2 else self._read(1)[0]
            frames.append(self._read(size))
            if flags & 4:
                return frames, True
            if not flags & 1:
                return frames, False

    def send(self, frames):
        self.s.sendall(b"".join(self._frame(f, i + 1 < len(frames), False) for i, f in enumerate(frames)))

    def recv(self):
        while True:
            frames, is_cmd = self._recv_frames()
            if not is_cmd:
                return frames


class Session:
    def __init__(self, key):
        self.key = key.encode()
        self.session = str(uuid.uuid4())

    def sign(self, parts):
        if not self.key:
            return b""
        h = hmac.new(self.key, digestmod=hashlib.sha256)
        for p in parts:
            h.update(p)
        return h.hexdigest().encode()

    def msg(self, msg_type, content):
        header = {"msg_id": str(uuid.uuid4()), "session": self.session, "username": "check",
                  "date": "2026-12-04T00:00:00Z", "msg_type": msg_type, "version": "5.3"}
        parts = [json.dumps(header).encode(), b"{}", b"{}", json.dumps(content).encode()]
        return header["msg_id"], [b"<IDS|MSG>", self.sign(parts)] + parts

    def parse(self, frames):
        d = frames.index(b"<IDS|MSG>")
        sig, parts = frames[d + 1], frames[d + 2:d + 6]
        check(sig == self.sign(parts), "signature of " + json.loads(parts[0]).get("msg_type", "?"))
        header, parent, _meta, content = (json.loads(p) for p in parts)
        return header, parent, content


def run_raw(conn):
    sess = Session(conn["key"])
    iopub = Zmtp(conn["iopub_port"], "SUB")
    iopub.send([b"\x01"])  # subscribe to everything (ZMTP 3.0 form)
    shell = Zmtp(conn["shell_port"], "DEALER")
    control = Zmtp(conn["control_port"], "DEALER")
    hb = Zmtp(conn["hb_port"], "REQ")
    time.sleep(0.5)

    mid, frames = sess.msg("kernel_info_request", {})
    shell.send(frames)
    header, parent, content = sess.parse(shell.recv())
    check(header["msg_type"] == "kernel_info_reply" and parent.get("msg_id") == mid, "kernel_info_reply")
    check(content.get("language_info", {}).get("name") == "fides", "language_info.name is fides")

    hb.send([b"", b"ping"])
    check(hb.recv() == [b"", b"ping"], "heartbeat echo")

    mid, frames = sess.msg("execute_request", {"code": CODE, "silent": False, "store_history": True,
                                               "user_expressions": {}, "allow_stdin": False})
    shell.send(frames)
    header, parent, content = sess.parse(shell.recv())
    check(header["msg_type"] == "execute_reply" and content.get("status") == "ok", "execute_reply ok: " + json.dumps(content)[:300])
    check(content.get("execution_count") == 1, "execution_count 1")
    out = ""
    while True:
        h, p, c = sess.parse(iopub.recv())
        if p.get("msg_id") != mid:
            continue
        if h["msg_type"] == "execute_result":
            out += c["data"].get("text/plain", "")
        elif h["msg_type"] == "stream":
            out += c.get("text", "")
        elif h["msg_type"] == "error":
            print("\n".join(c.get("traceback", [])))
        elif h["msg_type"] == "status" and c.get("execution_state") == "idle":
            break
    check(out.strip() == "42", "output is 42 (got %r)" % out)

    # AI54/AI55: a plot.fd stdout record becomes a real rich display message.
    rich_code = 'use plot;\nplot_display_svg(plot_debug_combined("kernel", "x", "y"));'
    mid, frames = sess.msg("execute_request", {"code": rich_code, "silent": False, "store_history": True,
                                               "user_expressions": {}, "allow_stdin": False})
    shell.send(frames)
    header, parent, content = sess.parse(shell.recv())
    check(header["msg_type"] == "execute_reply" and content.get("status") == "ok", "rich display execute_reply ok")
    rich = ""
    while True:
        h, p, c = sess.parse(iopub.recv())
        if p.get("msg_id") != mid:
            continue
        if h["msg_type"] == "display_data":
            rich = c["data"].get("image/svg+xml", "")
        elif h["msg_type"] == "error":
            print("\n".join(c.get("traceback", [])))
        elif h["msg_type"] == "status" and c.get("execution_state") == "idle":
            break
    check(rich.startswith("<svg") and "kernel" in rich, "plot.fd renders as image/svg+xml display_data")

    # Function definitions persist without replaying earlier cell bodies.
    mid, frames = sess.msg("execute_request", {"code": "fn kept_answer() -> i64 { 40 + 2; }\nkept_answer()",
                                               "silent": False, "store_history": True,
                                               "user_expressions": {}, "allow_stdin": False})
    shell.send(frames)
    header, parent, content = sess.parse(shell.recv())
    check(content.get("status") == "ok", "definition cell execute_reply ok")
    while True:
        h, p, c = sess.parse(iopub.recv())
        if p.get("msg_id") == mid and h["msg_type"] == "status" and c.get("execution_state") == "idle":
            break
    mid, frames = sess.msg("execute_request", {"code": "kept_answer()", "silent": False, "store_history": True,
                                               "user_expressions": {}, "allow_stdin": False})
    shell.send(frames)
    header, parent, content = sess.parse(shell.recv())
    check(content.get("status") == "ok", "kept definition execute_reply ok")
    kept = ""
    while True:
        h, p, c = sess.parse(iopub.recv())
        if p.get("msg_id") != mid:
            continue
        if h["msg_type"] == "execute_result":
            kept += c["data"].get("text/plain", "")
        elif h["msg_type"] == "status" and c.get("execution_state") == "idle":
            break
    check(kept.strip() == "42", "definition persists across cells")

    mid, frames = sess.msg("shutdown_request", {"restart": False})
    control.send(frames)
    header, parent, content = sess.parse(control.recv())
    check(header["msg_type"] == "shutdown_reply", "shutdown_reply")


def run_jupyter_client(conn_path):
    from jupyter_client import BlockingKernelClient
    kc = BlockingKernelClient(connection_file=conn_path)
    kc.load_connection_file()
    kc.start_channels()
    try:
        reply = kc.kernel_info(reply=True, timeout=60)
        check(reply["content"]["language_info"]["name"] == "fides", "kernel_info_reply (jupyter_client)")
        mid = kc.execute(CODE)
        reply = kc.get_shell_msg(timeout=300)
        check(reply["content"]["status"] == "ok", "execute_reply ok (jupyter_client)")
        out = ""
        while True:
            m = kc.get_iopub_msg(timeout=60)
            if m["parent_header"].get("msg_id") != mid:
                continue
            t = m["msg_type"]
            if t == "execute_result":
                out += m["content"]["data"].get("text/plain", "")
            elif t == "stream":
                out += m["content"]["text"]
            elif t == "status" and m["content"]["execution_state"] == "idle":
                break
        check(out.strip() == "42", "output is 42 (got %r)" % out)
        kc.shutdown()
    finally:
        kc.stop_channels()


def main():
    fid = find_fid()
    tmp = tempfile.mkdtemp(prefix="fid-jupyter-")
    kernel = build_kernel(fid, tmp)
    ports = free_ports(5)
    conn = {"transport": "tcp", "ip": "127.0.0.1", "shell_port": ports[0], "control_port": ports[1],
            "stdin_port": ports[2], "iopub_port": ports[3], "hb_port": ports[4],
            "key": uuid.uuid4().hex, "signature_scheme": "hmac-sha256", "kernel_name": "fides"}
    conn_path = os.path.join(tmp, "kernel-check.json")
    with open(conn_path, "w") as f:
        json.dump(conn, f)
    proc = subprocess.Popen([kernel, "-f", conn_path, "--fid", fid], cwd=tmp)
    try:
        time.sleep(1.0)
        use_client = False
        if os.environ.get("ZMTP") != "1":
            try:
                import jupyter_client  # noqa: F401
                use_client = True
            except ImportError:
                pass
        print("client: " + ("jupyter_client" if use_client else "ZMTP written here"))
        if use_client:
            run_jupyter_client(conn_path)
        else:
            run_raw(conn)
        try:
            code = proc.wait(timeout=30)
            check(code == 0, "kernel exited 0 after shutdown (got %s)" % code)
        except subprocess.TimeoutExpired:
            check(False, "kernel exited after shutdown")
    finally:
        if proc.poll() is None:
            proc.kill()
    if FAILS:
        print("FAILED: %d check(s)" % len(FAILS))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

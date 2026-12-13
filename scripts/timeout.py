#!/usr/bin/env python3
"""A small portable subset of GNU timeout for the suite scripts.

Usage: python3 scripts/timeout.py DURATION COMMAND [ARG ...]
DURATION is seconds, with an optional s, m, h or d suffix. The child keeps
its exit status; a timed-out child and its process group are stopped and this
program exits 124. Command lookup errors use the shell's 126/127 statuses.
"""
import os
import signal
import subprocess
import sys
import time


def seconds(text):
    scale = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    try:
        if text and text[-1] in scale:
            return float(text[:-1]) * scale[text[-1]]
        return float(text)
    except ValueError:
        print(f"timeout: invalid time interval {text!r}", file=sys.stderr)
        raise SystemExit(125)


def stop_group(process):
    if process.poll() is not None:
        return
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            if process.poll() is not None:
                return
            time.sleep(0.02)
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        process.kill()


def main():
    if len(sys.argv) < 3:
        print("usage: timeout.py DURATION COMMAND [ARG ...]", file=sys.stderr)
        return 125
    limit = seconds(sys.argv[1])
    if limit < 0:
        print("timeout: invalid time interval", file=sys.stderr)
        return 125
    kwargs = {"start_new_session": True} if os.name == "posix" else {}
    try:
        process = subprocess.Popen(sys.argv[2:], **kwargs)
    except FileNotFoundError:
        print(f"timeout: failed to run command {sys.argv[2]!r}: No such file", file=sys.stderr)
        return 127
    except PermissionError:
        print(f"timeout: failed to run command {sys.argv[2]!r}: Permission denied", file=sys.stderr)
        return 126
    try:
        rc = process.wait(timeout=limit)
    except subprocess.TimeoutExpired:
        stop_group(process)
        process.wait()
        return 124
    return 128 - rc if rc < 0 else rc


if __name__ == "__main__":
    raise SystemExit(main())

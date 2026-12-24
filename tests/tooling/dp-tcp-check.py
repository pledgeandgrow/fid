#!/usr/bin/env python3
"""Native multi-process check for stdlib/dp_tcp.fd (AI67)."""
import os
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FID = Path(os.environ.get("FID", ROOT / "release" / "fid.exe"))
OUT = ROOT / "build" / "agent-dp-tcp-worker.exe"


def ports(world):
    for _ in range(100):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        base = s.getsockname()[1]
        s.close()
        if base + world > 65535:
            continue
        held = []
        try:
            for port in range(base, base + world):
                x = socket.socket()
                x.bind(("127.0.0.1", port))
                held.append(x)
            return base
        except OSError:
            pass
        finally:
            for x in held:
                x.close()
    raise RuntimeError("no consecutive loopback ports")


def main():
    cmd = [str(FID), "emit", "tests/tooling/dp_tcp_worker.fd", "-o", str(OUT)]
    if os.name == "nt":
        cmd += ["--target", "x86_64-windows"]
    subprocess.run(cmd, cwd=ROOT, check=True, timeout=180)
    worlds = tuple(int(v) for v in os.environ.get("WORLDS", "2,3,4").split(","))
    for world in worlds:
        base = ports(world)
        procs = [subprocess.Popen([str(OUT), str(rank), str(world), str(base)], cwd=ROOT,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                 for rank in range(world)]
        results = []
        try:
            for p in procs:
                results.append(p.communicate(timeout=90))
            if any(p.returncode for p in procs):
                for rank, (out, err) in enumerate(results):
                    print(f"rank {rank} rc={procs[rank].returncode}\n{out}\n{err}")
                return 1
            for out, err in results:
                print(out.strip())
                if err.strip():
                    print(err.strip())
        except subprocess.TimeoutExpired:
            for p in procs:
                if p.poll() is None:
                    p.kill()
            for rank, p in enumerate(procs):
                out, err = p.communicate()
                print(f"timed-out rank {rank}: stdout={out!r} stderr={err!r}")
            print(f"FAIL dp_tcp world={world}: timeout")
            return 1
        print(f"PASS dp_tcp_ring world={world}, 103 gradients, 17-value buckets")
    return 0


if __name__ == "__main__":
    sys.exit(main())

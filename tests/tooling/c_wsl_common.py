"""Minimal Linux-GCC runner for focused C-codegen gates.

On Windows the compiler and executables run in WSL; on Linux they run
natively.  Generated files stay in this repository's build directory.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]


class LinuxGcc:
    def __init__(self):
        self.wsl = os.name == "nt"
        self.prefix = ["wsl.exe", "-e"] if self.wsl else []
        if self.wsl and shutil.which("wsl.exe") is None:
            raise RuntimeError("WSL is required for the Linux-GCC gate on Windows")
        probe = self.run(["sh", "-c", "command -v gcc && command -v size && command -v objdump"])
        if probe.returncode != 0:
            raise RuntimeError("Linux GCC, binutils size and objdump are required")

    def path(self, path):
        path = Path(path).resolve()
        if not self.wsl:
            return str(path)
        result = subprocess.run(
            ["wsl.exe", "-e", "wslpath", "-a", str(path)],
            text=True, encoding="utf-8", errors="replace", capture_output=True,
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeError(f"wslpath failed for {path}: {result.stderr.strip()}")
        return result.stdout.strip()

    def run(self, argv, timeout=180):
        return subprocess.run(
            [*self.prefix, *[str(x) for x in argv]], cwd=ROOT,
            text=True, encoding="utf-8", errors="replace", capture_output=True,
            timeout=timeout,
        )

    def compile(self, c_file, output, opt=2, debug=False):
        argv = [
            "gcc", f"-O{opt}", "-std=c99", "-fno-strict-overflow",
            "-fno-strict-aliasing", "-fno-optimize-sibling-calls",
            "-ffunction-sections", "-fdata-sections",
        ]
        if debug:
            argv.append("-g")
        argv += [
            "-Wl,--gc-sections", self.path(c_file), "-o", self.path(output),
            "-lm", "-lpthread",
        ]
        return self.run(argv, timeout=240)

    def execute(self, executable, timeout=60):
        return self.run([self.path(executable)], timeout=timeout)

    def section(self, executable, name):
        result = self.run(["size", "-A", self.path(executable)])
        if result.returncode != 0:
            raise RuntimeError(f"size failed: {result.stderr.strip()}")
        match = re.search(rf"(?m)^{re.escape(name)}\s+(\d+)\s", result.stdout)
        if not match:
            raise RuntimeError(f"section {name} missing from size output")
        return int(match.group(1))

    def section_or_zero(self, executable, name):
        result = self.run(["size", "-A", self.path(executable)])
        if result.returncode != 0:
            raise RuntimeError(f"size failed: {result.stderr.strip()}")
        match = re.search(rf"(?m)^{re.escape(name)}\s+(\d+)\s", result.stdout)
        return int(match.group(1)) if match else 0

    def text_size(self, executable):
        """Return Berkeley-size text, data and bss (including metadata in text)."""
        result = self.run(["size", self.path(executable)])
        if result.returncode != 0:
            raise RuntimeError(f"size failed: {result.stderr.strip()}")
        lines = result.stdout.strip().splitlines()
        if len(lines) < 2:
            raise RuntimeError("unexpected size output")
        fields = lines[-1].split()
        return tuple(int(value) for value in fields[:3])

    def instructions(self, executable):
        result = self.run(["objdump", "-d", self.path(executable)])
        if result.returncode != 0:
            raise RuntimeError(f"objdump failed: {result.stderr.strip()}")
        return len(re.findall(r"(?m)^\s*[0-9a-f]+:\s", result.stdout))


def dump_c(fid, source, output, *, env=None, extra=()):
    """Generate Linux-target C with fid, returning subprocess.CompletedProcess."""
    environment = os.environ.copy()
    if env:
        environment.update(env)
    result = subprocess.run(
        [str(fid), "dump-c", str(source), "--target", "x86_64-linux", *extra],
        cwd=ROOT, env=environment, text=True, encoding="utf-8", errors="replace",
        capture_output=True, timeout=180,
    )
    if result.returncode == 0:
        Path(output).write_text(result.stdout, encoding="utf-8", newline="\n")
    return result

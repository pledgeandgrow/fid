#!/usr/bin/env python3
"""Clang command adapter for the pre-AI50 Windows release compiler.

The installed release predates the Windows link fixes and supplies -fPIC/-fPIE,
-lm and -lpthread to Clang's MSVC driver. Windows DLLs are PIC by default, the
MSVC C runtime supplies math, and this test uses no POSIX thread library.
Current compiler sources no longer need this adapter; keeping it in test
 tooling makes the release-binary integration command reproducible.
"""
from __future__ import annotations

import os
import subprocess
import sys

OBSOLETE = {"-fPIC", "-fPIE", "-lm", "-lpthread"}
args = [arg for arg in sys.argv[1:] if arg not in OBSOLETE]
raise SystemExit(subprocess.call([os.environ.get("FIDES_CLANG", "clang")] + args))

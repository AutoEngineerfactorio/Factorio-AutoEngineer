"""Run a script behind everything else, so it never makes the computer lag.

Processes the script starts, the test games included, inherit the priority.
"""
from __future__ import annotations

import os
import runpy
import sys

BELOW_NORMAL = 0x4000


def lower_priority() -> None:
    if os.name == "nt":
        import ctypes
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), BELOW_NORMAL)
    else:
        os.nice(10)


if __name__ == "__main__":
    lower_priority()
    sys.argv = sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")

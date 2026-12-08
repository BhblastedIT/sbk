""









from __future__ import annotations

import ctypes
import mmap
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import sbk_resources  # noqa: E402

MB = 2**20


def _strumento(pid: int) -> float:
    out = subprocess.run(
        ["footprint", "-p", str(pid)], capture_output=True, text=True, timeout=60
    ).stdout
    m = re.search(r"Footprint:\s+([\d.]+)\s+(KB|MB|GB)", out)
    assert m, out[:300]
    return float(m.group(1)) * {"KB": 2**10, "MB": 2**20, "GB": 2**30}[m.group(2)]


def _rss(pid: int) -> int:
    libc = ctypes.CDLL("/usr/lib/libSystem.dylib", use_errno=True)
    buf = (ctypes.c_uint64 * 32)()
    libc.proc_pid_rusage(ctypes.c_int(pid), ctypes.c_int(2), ctypes.byref(buf))
    return int(buf[8])


@pytest.mark.skipif(
    shutil.which("footprint") is None, reason="the footprint system tool is missing"
)
def test_phys_footprint_e_il_footprint_e_non_l_rss(tmp_path):
    file = tmp_path / "pagine.bin"
    with file.open("wb") as fh:
        fh.write(os.urandom(MB) * 150)
    with file.open("rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as m:
        somma = sum(m[i] for i in range(0, len(m), 4096))
        pid = os.getpid()
        nostro = sbk_resources.phys_footprint(pid)
        vero = _strumento(pid)
        rss = _rss(pid)
    assert somma >= 0 and nostro is not None

    assert rss - vero > 100 * MB, (rss / MB, vero / MB)

    assert abs(nostro - vero) < 20 * MB, (nostro / MB, vero / MB, rss / MB)

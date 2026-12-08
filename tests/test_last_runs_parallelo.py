""






from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCRITTORE = """
import sys
sys.path.insert(0, sys.argv[1])
from sbk_config import mark_last_run
for i in range(int(sys.argv[3])):
    mark_last_run(f"{sys.argv[2]}-{i}")
"""


def test_quattro_processi_insieme_non_perdono_marche(tmp_path):
    radice = tmp_path / "dati"
    radice.mkdir()
    scrittore = tmp_path / "scrittore.py"
    scrittore.write_text(SCRITTORE)
    env = dict(os.environ, SBK_DATA_ROOT=str(radice))

    prima = subprocess.run(
        [sys.executable, str(scrittore), str(ROOT / "tools"), "prima", "30"], env=env, timeout=120
    )
    assert prima.returncode == 0
    processi = [
        subprocess.Popen(
            [sys.executable, str(scrittore), str(ROOT / "tools"), f"p{n}", "150"], env=env
        )
        for n in range(4)
    ]
    for p in processi:
        assert p.wait(timeout=300) == 0
    file = next(radice.rglob("last-runs.json"))
    chiavi = json.loads(file.read_text())
    attese = {f"prima-{i}" for i in range(30)} | {f"p{n}-{i}" for n in range(4) for i in range(150)}
    assert attese <= set(chiavi), f"perse {len(attese - set(chiavi))} marche su {len(attese)}"

""









from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

_FIGLIO = r"""
import importlib.util, sys
from pathlib import Path
ROOT = Path(sys.argv[1])
for p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
    sys.path.insert(0, str(p))

def carica(nome, file):
    spec = importlib.util.spec_from_file_location(nome, ROOT / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod

app = carica("sb_app_inventario", "tools/secondbrain/sb-app.py")
catena = carica("xs_pipeline_inventario", "tools/cross-source/xs-pipeline-run.py")
print("APP\t" + app.INVENTARIO_L1)
print("CATENA\t" + catena._NOME_INVENTARIO)
"""


def _nomi(lingua: str, tmp_path: Path) -> dict[str, str]:
    figlio = tmp_path / "figlio.py"
    figlio.write_text(_FIGLIO, encoding="utf-8")
    ambiente = {
        **os.environ,
        "SB_LINGUA": lingua,
        "SB_RIPARTENZA_SECCA": "1",
        "SB_AVVISI_SECCO": "1",
    }
    esito = subprocess.run(
        [sys.executable, "-B", str(figlio), str(ROOT)],
        capture_output=True,
        text=True,
        env=ambiente,
        timeout=120,
        check=False,
    )
    assert esito.returncode == 0, esito.stderr[-2000:]
    righe = dict(r.split("\t", 1) for r in esito.stdout.splitlines() if "\t" in r)
    assert set(righe) >= {"APP", "CATENA"}, esito.stdout[-500:]
    return righe


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_la_chiave_dell_inventario_e_il_nome_che_scrive_la_catena(lingua: str, tmp_path: Path):
    ""
    nomi = _nomi(lingua, tmp_path)
    assert nomi["APP"] == nomi["CATENA"]


def test_la_chiave_non_cambia_con_la_lingua(tmp_path: Path):
    ""
    assert _nomi("it", tmp_path)["APP"] == _nomi("en", tmp_path)["APP"]

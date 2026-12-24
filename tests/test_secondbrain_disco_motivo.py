""






from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
T0 = 1_800_000_000


@pytest.fixture()
def app(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "sb_app_disco_motivo", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_disco_motivo"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "DISCO_STORIA", tmp_path / "disco.jsonl")
    monkeypatch.setattr(mod.IMP, "FILE", tmp_path / "imp.json")
    return mod


class _Uso:
    def __init__(self, libero_gb, totale_gb=8000):
        self.free = int(libero_gb * 1e9)
        self.total = int(totale_gb * 1e9)


def test_la_raffica_da_sola_dice_il_fatto_e_non_finisce_fra(app):
    app.spazio_disco(T0, _Uso(5800))
    d = app.spazio_disco(T0 + 3600, _Uso(5757))
    assert (d["salute"], d["motivo"]) == ("attenzione", "raffica")
    assert "Negli ultimi 60 minuti ne sono spariti circa 43 all'ora." in d["frase"]
    assert "finisce fra" not in d["frase"]

    assert "Un disco pieno" not in d["frase"]


def test_la_raffica_che_svuota_in_un_giorno_e_ore(app):
    app.spazio_disco(T0, _Uso(430, 2000))
    d = app.spazio_disco(T0 + 3600, _Uso(400, 2000))
    assert d["ore_alla_fine"] < 24
    assert (d["salute"], d["motivo"]) == ("attenzione", "ore")
    assert "a questo ritmo finisce fra 13 h" in d["frase"]
    assert "Un disco pieno ferma i run" in d["frase"]


def test_la_percentuale_vince_sulla_raffica(app):
    app.spazio_disco(T0, _Uso(1050))
    d = app.spazio_disco(T0 + 3600, _Uso(1000))
    assert (d["salute"], d["motivo"]) == ("attenzione", "percento")
    d = app.spazio_disco(T0 + 7200, _Uso(300))
    assert (d["salute"], d["motivo"]) == ("errore", "percento")


def test_l_autonomia_della_settimana_e_la_raffica_insieme(app):
    ""
    app.spazio_disco(T0, _Uso(5000))
    app.spazio_disco(T0 + 3 * 86400, _Uso(4100))
    d = app.spazio_disco(T0 + 3 * 86400 + 3600, _Uso(4085))
    assert d["giorni_autonomia"] is not None and d["giorni_autonomia"] < 30
    assert d["motivo"] == "autonomia"
    assert "Negli ultimi 60 minuti" in d["frase"] and "bastano per circa" in d["frase"]


def test_disco_a_posto_senza_motivo(app):
    app.spazio_disco(T0, _Uso(5000))
    d = app.spazio_disco(T0 + 3600, _Uso(4999))
    assert (d["salute"], d["motivo"]) == ("ok", None)


def test_la_frase_in_inglese(tmp_path):
    import subprocess

    codice = (
        "import importlib.util,sys,json; from pathlib import Path\n"
        f"spec=importlib.util.spec_from_file_location('m', '{ROOT}/tools/secondbrain/sb-app.py')\n"
        "m=importlib.util.module_from_spec(spec); sys.modules['m']=m; spec.loader.exec_module(m)\n"
        f"m.DISCO_STORIA=Path('{tmp_path}/d.jsonl'); m.IMP.FILE=Path('{tmp_path}/i.json')\n"
        "class U:\n    def __init__(s,f): s.free=int(f*1e9); s.total=int(8000e9)\n"
        f"m.spazio_disco({T0}, U(5800)); print(json.dumps(m.spazio_disco({T0 + 3600}, U(5757))))\n"
    )
    r = subprocess.run(
        [sys.executable, "-c", codice],
        cwd=ROOT,
        env={"SB_LINGUA": "en", "PATH": "/usr/bin:/bin", "SBK_DATA_ROOT": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr[-500:]
    import json

    d = json.loads(r.stdout.strip().splitlines()[-1])
    assert "In the last 60 minutes about 43 disappeared per hour." in d["frase"]
    assert "runs out" not in d["frase"] and d["motivo"] == "raffica"

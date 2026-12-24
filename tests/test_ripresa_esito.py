""


from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _ripresa():
    spec = importlib.util.spec_from_file_location(
        "sb_ripresa_prova", ROOT / "tools/secondbrain/sb_ripresa.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_la_colonna_esito_decide():
    R = _ripresa()

    assert not R._finale_chiuso(
        ["10:00", "tutto", "tent.1", "rc=2", "5s", "", "esito=non_chiuso"], "tutto"
    )

    assert R._finale_chiuso(
        ["10:00", "tutto", "tent.1", "rc=2", "5s", "nota", "esito=chiuso_continua"], "tutto"
    )

    assert R._finale_chiuso(["10:00", "ingest", "tent.2", "rc=2", "5s", ""], "ingest")
    assert not R._finale_chiuso(["10:00", "ingest", "tent.2", "rc=1", "5s", ""], "ingest")


def test_ferma_non_dice_da_capo_in_tutte_e_due_le_lingue():
    assert "da capo" not in _ripresa().FERMA["rilettura"]
    codice = (
        "import importlib.util,sys;"
        f"s=importlib.util.spec_from_file_location('r', {str(ROOT / 'tools/secondbrain/sb_ripresa.py')!r});"
        "m=importlib.util.module_from_spec(s);sys.modules['r']=m;s.loader.exec_module(m);print(m.FERMA['rilettura'])"
    )
    en = subprocess.run(
        [sys.executable, "-c", codice],
        env={**os.environ, "SB_LINGUA": "en"},
        capture_output=True,
        text=True,
        timeout=60,
    ).stdout
    assert en.startswith("The re-read") and "from scratch" not in en

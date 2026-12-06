""




from __future__ import annotations

import importlib.util
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
_spec = importlib.util.spec_from_file_location(
    "xs_pipeline_run_eta_email", ROOT / "tools" / "cross-source" / "xs-pipeline-run.py"
)
xpr = importlib.util.module_from_spec(_spec)
sys.modules["xs_pipeline_run_eta_email"] = xpr
_spec.loader.exec_module(xpr)

import sorgenti  # noqa: E402


def _file(percorso: Path, quando: float) -> None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_bytes(b"x")
    os.utime(percorso, (quando, quando))


def test_ogni_stadio_della_posta_misura_il_suo_dato(tmp_path, monkeypatch):
    adesso = time.time()
    caselle, allegati, team = adesso - 41 * 3600, adesso - 10 * 3600, adesso - 9 * 3600
    _file(tmp_path / "emails" / "lavoro" / "messages.parquet", caselle)
    _file(tmp_path / "emails" / "altra" / "messages.parquet", caselle - 60)
    _file(tmp_path / "emails" / "lavoro" / "allegati" / "indice.parquet", allegati)

    _file(tmp_path / "emails" / "filtered-messages.parquet", adesso)
    _file(tmp_path / "emails" / "daily-stats.parquet", adesso)
    monkeypatch.setattr(xpr, "DATA_ROOT", tmp_path)

    assert xpr._eta_di("email", sorgenti) == caselle
    assert xpr._eta_di("email_allegati", sorgenti) == allegati


def test_uno_stadio_senza_dato_suo_misura_quello_della_sorgente():
    assert sorgenti.dato_di("personio_assenze") == sorgenti.dato_di("personio")
    assert sorgenti.dato_di("non-esiste") == ()


def test_chi_dice_dove_sta_il_dato_di_un_lettore_dice_perche():
    ""

    for lettore, (modelli, perche) in sorgenti.DATO_DEI_LETTORI.items():
        assert lettore in sorgenti.SORGENTI or lettore in sorgenti.STADI_L1, lettore
        assert modelli and perche.strip(), lettore

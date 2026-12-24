""






from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path

import pytest

ESTRAZIONE = Path(__file__).resolve().parents[2] / "tools" / "cross-source" / "xs-l3-extract.py"


@pytest.fixture(scope="module")
def ex():
    sys.path.insert(0, str(ESTRAZIONE.parent))
    spec = importlib.util.spec_from_file_location("xs_l3_extract_prova_log", ESTRAZIONE)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def test_il_log_dice_di_quali_segnati_parla(ex, monkeypatch, caplog):
    zona = {"stato": "ok", "registrazioni": 3, "tactiq": {"T1"}, "attio": set(), "attio_file": set(),
            "segnati": {"tactiq:T2", "tactiq:T4"}}
    monkeypatch.setattr(ex, "scelte_della_zona", lambda chiamante, **kw: zona)
    with caplog.at_level(logging.INFO):
        assert ex.riunioni_escluse("tactiq") == ({"T1"}, "zona")
    testo = caplog.text


    assert "1 fuori fra coperte e testi sbagliati o inutili; 2 testi segnati restano" in testo
    assert "le «in parte» senza i tratti segnati" in testo

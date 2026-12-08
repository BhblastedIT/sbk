""










from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _fn():
    sys.path.insert(0, str(REPO / "tools" / "cross-source"))
    sys.path.insert(0, str(REPO / "tools"))
    spec = importlib.util.spec_from_file_location(
        "rq02_scoring", REPO / "tools" / "cross-source" / "rq-02-scoring.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["rq02_scoring"] = m
    spec.loader.exec_module(m)
    return m.normalize_person_key


E2P = {"persona1@aziendauno.example": "p_abc"}


def test_person_id_gia_risolto_passa():

    assert _fn()("p_000001", E2P) == "p_000001"


def test_email_nota_diventa_pid():

    assert _fn()("persona1@aziendauno.example", E2P) == "p_abc"


def test_email_ignota_resta_email():
    assert _fn()("ignota@y-com.example", E2P) == "ignota@y-com.example"


def test_estrae_email_da_angolari():
    assert _fn()("Nome1 Cognome1 <persona1@aziendauno.example>", E2P) == "p_abc"


def test_multi_destinatario_none():
    assert _fn()("Nome2 Cognome2, Nome1 Cognome1", E2P) is None


def test_ne_pid_ne_email_none():
    assert _fn()("solo un nome", E2P) is None


def test_caratteri_speciali_none():
    assert _fn()("path/rotto", E2P) is None

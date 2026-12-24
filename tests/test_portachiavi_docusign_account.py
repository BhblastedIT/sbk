""





from __future__ import annotations

import importlib
import importlib.util
import logging
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "tools"))

import secrets_adapter  # noqa: E402

RIGA = "Portachiavi chiuso o voce rifiutata per «sbk-prova» (conto)"


def _carica(nome: str, percorso: str):
    spec = importlib.util.spec_from_file_location(nome, ROOT / percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def _non_leggibile(*_a):
    raise secrets_adapter.SegretoNonLeggibile("sbk-prova", "conto", "KeyringLocked: (-128)")


@pytest.fixture
def ds(monkeypatch):
    mod = _carica("ds_l0_api_portachiavi", "tools/docusign/ds-l0-api.py")
    monkeypatch.setattr(mod, "get_secret", _non_leggibile)
    monkeypatch.delenv("DOCUSIGN_ACCOUNT_ID", raising=False)
    return mod


def test_l_account_predefinito_come_prima(ds, caplog):
    with caplog.at_level(logging.WARNING):
        assert ds.account_voluto() is None
    assert RIGA in caplog.text
    conti = [
        {"account_id": "A2", "base_uri": "https://b2"},
        {"account_id": "A1", "base_uri": "https://b1", "is_default": True},
    ]
    assert ds.account_di({"accounts": conti}, ds.account_voluto()) == ("A1", "https://b1")


def test_la_variabile_d_ambiente_resta_prima(ds, monkeypatch):
    monkeypatch.setenv("DOCUSIGN_ACCOUNT_ID", "A9")
    assert ds.account_voluto() == "A9"


def test_la_voce_assente_resta_none(ds, monkeypatch, caplog):
    monkeypatch.setattr(ds, "get_secret", lambda *a: None)
    with caplog.at_level(logging.WARNING):
        assert ds.account_voluto() is None
    assert "Portachiavi" not in caplog.text


def test_i_pdf_leggono_l_account_da_account_voluto():
    ""

    testo = (ROOT / "tools/docusign/ds-l0-pdf.py").read_text(encoding="utf-8")
    assert "api.account_voluto()" in testo and "get_secret" not in testo

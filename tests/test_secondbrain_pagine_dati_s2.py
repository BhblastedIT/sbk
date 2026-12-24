""


from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/secondbrain"))


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location("sb_app_s2", ROOT / "tools/secondbrain/sb-app.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_s2"] = mod
    spec.loader.exec_module(mod)
    return mod


def _parole(monkeypatch, lingua: str) -> dict[str, str]:
    monkeypatch.setenv("SB_LINGUA", lingua)
    import sb_parole

    return dict(importlib.reload(sb_parole).PAGINE_DATI)


def test_le_due_lingue_hanno_le_stesse_chiavi(monkeypatch):
    it = _parole(monkeypatch, "it")
    en = _parole(monkeypatch, "en")
    assert set(it) == set(en)
    assert all(v.strip() for v in [*it.values(), *en.values()])

    for d in (it, en):
        assert "{n}" in d["modelli_quota"]
        assert "{sezione}" in d["modelli_quota_apri"]


def test_le_frasi_inglesi_sono_quelle_delle_scelte(monkeypatch):
    en = _parole(monkeypatch, "en")
    assert (
        en["modelli_quota"]
        == "The model steps used up to {n}% of one subscription's week in the last 7 days"
    )
    assert en["sezione_controlli"] == "Automatic checks"
    assert en["per_fonte"] == "By source"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_passano_la_guardia_di_owner(app, monkeypatch, lingua):
    for chiave, testo in _parole(monkeypatch, lingua).items():
        assert app.problemi_di_parole(f"PAGINE_DATI.{chiave}", testo) == [], (lingua, chiave)


def test_arrivano_in_parole_app(app, monkeypatch):
    monkeypatch.setattr(app.P, "PAGINE_DATI", {"per_fonte": "By source"})
    stato = {"parole_app": {"avvisi": {}, "sezioni": {}}}
    app._s2_parole_pagine_dati(stato)
    assert stato["parole_app"]["pagine_dati"] == {"per_fonte": "By source"}


def test_senza_parole_app_non_crea_niente(app):
    stato: dict = {}
    app._s2_parole_pagine_dati(stato)
    assert stato == {}

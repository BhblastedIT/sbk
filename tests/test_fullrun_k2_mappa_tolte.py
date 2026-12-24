""







from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
CS = ROOT / "tools" / "cross-source"


def _carica(nome, percorso):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def pulizia(tmp_path, monkeypatch):
    mod = _carica("pulizia_k2", CS / "xs-l2-entity-map-cleanup.py")
    monkeypatch.setattr(mod, "ENRICHED_DIR", tmp_path)
    return mod


def _mappa(tmp_path: Path, voci: dict) -> Path:
    p = tmp_path / "entity-map.json"
    p.write_text(json.dumps(voci), encoding="utf-8")
    return p


def _rubrica(tmp_path: Path, pids: list[str]) -> None:
    pd.DataFrame({"person_id": pids}).to_parquet(tmp_path / "contacts-merged.parquet")


def _deposito(tmp_path: Path) -> list[dict]:
    p = tmp_path / "entity-map-tolte.jsonl"
    return [json.loads(r) for r in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


VOCE = {"person_id": "p_sparita", "canonical_name": "Nomefinto Sparito", "confidence": 0.85}


def test_la_voce_tolta_va_nel_deposito(pulizia, tmp_path):
    mappa = _mappa(tmp_path, {"a@esempio.example": {"person_id": "p_1"}, "c@esempio.example": VOCE})
    _rubrica(tmp_path, ["p_1"])
    pulizia.main.__wrapped__()
    assert json.loads(mappa.read_text()) == {"a@esempio.example": {"person_id": "p_1"}}
    (riga,) = _deposito(tmp_path)
    assert riga["chiave"] == "c@esempio.example" and riga["voce"] == VOCE
    assert riga["azione"] == "tolta" and riga["motivo"] and riga["il"]


def test_la_voce_torna_quando_la_persona_torna_nella_rubrica(pulizia, tmp_path):
    mappa = _mappa(tmp_path, {"a@esempio.example": {"person_id": "p_1"}, "c@esempio.example": VOCE})
    _rubrica(tmp_path, ["p_1"])
    pulizia.main.__wrapped__()
    os.utime(mappa, (1_700_000_000, 1_700_000_000))
    _rubrica(tmp_path, ["p_1", "p_sparita"])
    pulizia.main.__wrapped__()
    assert json.loads(mappa.read_text())["c@esempio.example"] == VOCE
    assert [r["azione"] for r in _deposito(tmp_path)] == ["tolta", "rimessa"], (
        "the deposit is added to, not rewritten"
    )
    assert mappa.stat().st_mtime != 1_700_000_000, (
        "the map has changed: its new date stays for --propaga"
    )

    os.utime(mappa, (1_700_000_000, 1_700_000_000))
    pulizia.main.__wrapped__()
    assert mappa.stat().st_mtime == 1_700_000_000
    assert len(_deposito(tmp_path)) == 2


def test_una_voce_rimessa_non_scavalca_la_voce_nuova_della_stessa_chiave(pulizia, tmp_path):
    ""
    mappa = _mappa(tmp_path, {"c@esempio.example": VOCE})
    _rubrica(tmp_path, ["p_1"])
    pulizia.main.__wrapped__()
    mappa.write_text(json.dumps({"c@esempio.example": {"person_id": "p_1"}}))
    _rubrica(tmp_path, ["p_1", "p_sparita"])
    pulizia.main.__wrapped__()
    assert json.loads(mappa.read_text()) == {"c@esempio.example": {"person_id": "p_1"}}


def test_la_persona_fusa_altrove_non_torna(pulizia, tmp_path):
    ""

    mappa = _mappa(tmp_path, {"a@esempio.example": {"person_id": "p_1"}, "c@esempio.example": VOCE})
    _rubrica(tmp_path, ["p_1"])
    pulizia.main.__wrapped__()
    _rubrica(tmp_path, ["p_1", "p_nuova_dalla_fusione"])
    pulizia.main.__wrapped__()
    assert "c@esempio.example" not in json.loads(mappa.read_text())
    assert [r["azione"] for r in _deposito(tmp_path)] == ["tolta"]


def test_una_riga_rotta_del_deposito_non_ferma_la_pulizia(pulizia, tmp_path):
    _mappa(tmp_path, {"a@esempio.example": {"person_id": "p_1"}, "c@esempio.example": VOCE})
    _rubrica(tmp_path, ["p_1"])
    (tmp_path / "entity-map-tolte.jsonl").write_text('{"chiave": "x", "voc\n', encoding="utf-8")
    pulizia.main.__wrapped__()
    testo = (tmp_path / "entity-map-tolte.jsonl").read_text(encoding="utf-8")
    assert testo.startswith('{"chiave": "x", "voc\n'), "the broken row stays where it was"
    assert json.loads(testo.splitlines()[1])["chiave"] == "c@esempio.example"

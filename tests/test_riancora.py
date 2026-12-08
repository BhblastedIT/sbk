""





import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))


@pytest.fixture
def mod():
    perc = REPO / "tools" / "cross-source" / "xs-l3-riancora-relazioni.py"
    spec = importlib.util.spec_from_file_location("riancora_test", perc)
    m = importlib.util.module_from_spec(spec)
    sys.modules["riancora_test"] = m
    spec.loader.exec_module(m)
    return m


def test_il_fact_id_e_identico_a_quello_dello_scrittore(mod):
    ""


    sorgente = (REPO / "tools" / "cross-source" / "xs-l3-extract-relationships.py").read_text()
    assert 'raw = f"{source_id}|{subject.lower().strip()}|{predicate}|{obj.lower().strip()}"' in (
        sorgente
    )
    assert "hashlib.md5(raw.encode()).hexdigest()[:16]" in sorgente.replace("  # noqa: S324", "")
    atteso = hashlib.md5(b"src|nomerca cognomerca|WORKS_AT|aziendauno").hexdigest()[:16]  # noqa: S324
    assert mod.fact_id("src", "Nomerca Cognomerca", "WORKS_AT", "Aziendauno") == atteso


def test_lo_spazio_e_il_maiuscolo_non_cambiano_il_fact_id(mod):
    a = mod.fact_id("s", "  Nomerca Cognomerca ", "KNOWS", "Aziendauno")
    b = mod.fact_id("s", "nomerca cognomerca", "KNOWS", "aziendauno")
    assert a == b


def test_un_omonimo_non_diventa_un_arco(mod, tmp_path, monkeypatch):
    ""


    import json
    import types

    radice = tmp_path / "knowledge" / "entities" / "person"
    radice.mkdir(parents=True)
    (radice / "person_a.json").write_text(
        json.dumps({"entity_id": "person_a", "canonical_name": "Nomercb Cognomerca", "facts": []})
    )
    (radice / "person_b.json").write_text(
        json.dumps({"entity_id": "person_b", "canonical_name": "Nomercb Cognomerca", "facts": []})
    )
    (radice / "person_c.json").write_text(
        json.dumps({"entity_id": "person_c", "canonical_name": "Nomercc Cognomercc", "facts": []})
    )
    monkeypatch.setattr(mod.cfg, "DATA_ROOT", tmp_path)
    idx = mod._indice_esatto()
    assert "nomercb cognomerca" not in idx
    assert idx.get("nomercc cognomercc") == "person_c"
    assert isinstance(idx, dict)
    del types


def test_gli_accenti_non_separano_la_stessa_persona(mod, tmp_path, monkeypatch):
    import json

    radice = tmp_path / "knowledge" / "entities" / "person"
    radice.mkdir(parents=True)
    (radice / "p.json").write_text(
        json.dumps({"entity_id": "p1", "canonical_name": "Persòna Farè", "facts": []})
    )
    monkeypatch.setattr(mod.cfg, "DATA_ROOT", tmp_path)
    assert mod._indice_esatto().get("persona fare") == "p1"


def test_non_si_usa_la_risoluzione_fuzzy(mod):
    ""

    sorgente = (REPO / "tools" / "cross-source" / "xs-l3-riancora-relazioni.py").read_text()
    assert "resolve_person_by_name(" not in sorgente.split('"""', 2)[2]

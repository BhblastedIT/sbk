""











from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

_TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
_CROSS = _TOOLS_DIR / "cross-source"
for _p in (_TOOLS_DIR, _CROSS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


@pytest.fixture()
def radice(tmp_path, monkeypatch):
    enriched = tmp_path / "enriched"
    enriched.mkdir()
    personio = tmp_path / "personio" / "processed"
    personio.mkdir(parents=True)
    nlp = tmp_path / "l3" / "nlp"
    nlp.mkdir(parents=True)
    knowledge = tmp_path / "knowledge"
    for sub in ["entities/person", "entities/organization", "facts/person", "facts/organization", "conflicts",
                "snapshots", "meta"]:
        (knowledge / sub).mkdir(parents=True)

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    monkeypatch.setattr("sbk_config.ENRICHED_DIR", enriched)
    monkeypatch.setattr("sbk_config.PERSONIO_PROCESSED_DIR", personio)
    monkeypatch.setattr("sbk_config.KNOWLEDGE_DIR", knowledge)
    monkeypatch.setattr("sbk_config.KNOWLEDGE_ENTITIES_DIR", knowledge / "entities")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_FACTS_DIR", knowledge / "facts")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_CONFLICTS_DIR", knowledge / "conflicts")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_SNAPSHOTS_DIR", knowledge / "snapshots")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_META_DIR", knowledge / "meta")
    monkeypatch.setattr("sbk_config.RELATIONSHIP_FACTS_FILE", nlp / "relationship-facts.parquet")
    monkeypatch.setattr("sbk_config.DEEP_FACTS_FILE", nlp / "deep-facts.parquet")

    m = sys.modules["xs_l2_knowledge_extract"]
    monkeypatch.setattr(m, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(m, "ENRICHED_DIR", enriched)
    monkeypatch.setattr(m, "PERSONIO_PROCESSED_DIR", personio)
    monkeypatch.setattr(m, "KNOWLEDGE_ENTITIES_DIR", knowledge / "entities")
    monkeypatch.setattr(m, "KNOWLEDGE_FACTS_DIR", knowledge / "facts")
    monkeypatch.setattr(m, "KNOWLEDGE_META_DIR", knowledge / "meta")
    monkeypatch.setattr(m, "_WATERMARK", None)
    monkeypatch.setattr(
        "xs_l2_incremento.WATERMARK_FILE", knowledge / "meta" / "l2-ingestione-watermarks.json"
    )
    m._reset_incremento()
    assert not str(tmp_path).startswith(str(Path.home() / ".sbk-data"))
    return tmp_path


def _riga(fid, categoria, sotto, oggetto, quando, chi="Persona Uno") -> dict:
    return {
        "fact_id": fid,
        "source_type": "email",
        "source_id": f"doc-{fid}",
        "source_date": "2026-12-01",
        "category": categoria,
        "subcategory": sotto,
        "subject": chi,
        "subject_person_id": None,
        "predicate": sotto,
        "object": oggetto,
        "counterparty": "",
        "timeline": quando,
        "context": "contesto finto",
        "confidence": "0.9",
    }


def _scrivi(radice: Path, righe: list[dict]) -> None:
    pd.DataFrame(righe).to_parquet(radice / "l3" / "nlp" / "deep-facts.parquet", index=False)


def _fatti_per_oggetto(facts) -> dict:
    return {
        str(f.value).split(": ", 1)[1]: f
        for f in facts
        if f.attribute.startswith("deep.") and ": " in str(f.value)
    }


def test_normalize_deadline_spostata():
    from scadenza import normalize_deadline

    assert normalize_deadline("2026-12-12") == "2026-12-12"
    assert normalize_deadline("entro il 2026-12-12 sera") == "2026-12-12"
    assert normalize_deadline("December 9, 2026", "2026-12-02") == "2026-12-09"
    assert normalize_deadline("subito") is None
    assert normalize_deadline("") is None
    assert normalize_deadline(None) is None
    assert normalize_deadline("fine mese") is None


def test_il_fatto_commitment_porta_la_scadenza(radice):
    m = sys.modules["xs_l2_knowledge_extract"]
    _scrivi(
        radice,
        [
            _riga("c1", "commitment", "delivery_commitment", "mandare il preventivo", "2026-12-12"),
            _riga(
                "c2", "commitment", "payment_commitment", "pagare la fattura", "December 9, 2026"
            ),
            _riga("c3", "commitment", "hire_commitment", "senza scadenza", ""),
            _riga("o4", "operational", "committed", "un compito", "2026-12-20"),
        ],
    )
    per = _fatti_per_oggetto(m.extract_from_deep_facts())
    assert per["mandare il preventivo"].altri.get("scadenza") == "2026-12-12"
    assert per["pagare la fattura"].altri.get("scadenza") == "2026-12-09"
    assert "scadenza" not in per["senza scadenza"].altri

    assert "scadenza" not in per["un compito"].altri

    assert per["mandare il preventivo"].value == "delivery_commitment: mandare il preventivo"


def test_la_scadenza_si_scrive_nella_scheda(radice):
    from knowledge_schema import fact_to_dict

    m = sys.modules["xs_l2_knowledge_extract"]
    _scrivi(
        radice,
        [_riga("c1", "commitment", "delivery_commitment", "mandare il preventivo", "2026-12-12")],
    )
    fatto = _fatti_per_oggetto(m.extract_from_deep_facts())["mandare il preventivo"]
    assert fact_to_dict(fatto)["scadenza"] == "2026-12-12"


def test_la_fusione_nel_giro_non_perde_la_scadenza(radice):
    m = sys.modules["xs_l2_knowledge_extract"]
    _scrivi(
        radice,
        [

            {**_riga("c1", "commitment", "delivery_commitment", "mandare il preventivo", ""), "confidence": "1.0"},
            {**_riga("c1b", "commitment", "delivery_commitment", "mandare il preventivo", "2026-12-12"),
             "confidence": "0.5"},
        ],
    )
    fatti = [f for f in m.reconcile(m.extract_from_deep_facts()) if f.attribute.startswith("deep.")]
    assert len(fatti) == 1
    assert fatti[0].altri.get("scadenza") == "2026-12-12"


def test_la_scheda_gia_scritta_prende_la_scadenza(radice):
    m = sys.modules["xs_l2_knowledge_extract"]
    _scrivi(radice, [_riga("c1", "commitment", "delivery_commitment", "mandare il preventivo", "")])
    m.write_profiles(m.reconcile(m.extract_from_deep_facts()), dry_run=False)
    schede = list((radice / "knowledge" / "entities" / "person").glob("*.json"))
    assert len(schede) == 1
    prima = [
        f for f in json.loads(schede[0].read_text())["facts"] if f["attribute"].startswith("deep.")
    ]
    assert len(prima) == 1 and "scadenza" not in prima[0]

    m._reset_incremento()
    _scrivi(
        radice,
        [_riga("c1", "commitment", "delivery_commitment", "mandare il preventivo", "2026-12-12")],
    )
    m.write_profiles(m.reconcile(m.extract_from_deep_facts()), dry_run=False)
    dopo = [
        f for f in json.loads(schede[0].read_text())["facts"] if f["attribute"].startswith("deep.")
    ]
    assert len(dopo) == 1
    assert dopo[0]["fact_id"] == prima[0]["fact_id"]
    assert dopo[0]["scadenza"] == "2026-12-12"

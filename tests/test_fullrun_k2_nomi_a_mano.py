""







from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "cross-source"))

EID = "person_0000k2a1"


def _carica(nome, percorso):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def xs(tmp_path, monkeypatch):
    mod = _carica(
        "xs_l2_knowledge_extract_k2", ROOT / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    )
    monkeypatch.setattr(mod, "KNOWLEDGE_ENTITIES_DIR", tmp_path / "entities")
    monkeypatch.setattr(mod, "KNOWLEDGE_FACTS_DIR", tmp_path / "facts")
    monkeypatch.setattr(mod, "_RICLASSIFICATI", set())
    monkeypatch.setattr(
        mod, "_classe_entita", lambda *_a, **_k: ("NON-PERSONA", "giudizio del classificatore")
    )
    import impostazioni_pipeline

    monkeypatch.setattr(impostazioni_pipeline, "FILE", tmp_path / "impostazioni-pipeline.json")
    mod._scheda = lambda: json.loads((tmp_path / "entities" / "person" / f"{EID}.json").read_text())
    return mod


def _a_mano(xs, attributo, valore, *, prova="Alex lo chiama cosi' in riunione", chiuso=False):
    f = xs._make_fact(
        EID,
        "person",
        attributo,
        valore,
        "manual_input",
        "manual-ingestion/prova-k2",
        record_id="prova-k2",
        confidence=0.9,
        evidence_quote=prova,
    )
    if chiuso:
        f.valid_to = "2026-11-30"
    return f


def _automatico(xs, valore):
    return xs._make_fact(
        EID, "person", "identity.name", valore, "email", "x.parquet", confidence=1.0
    )


def _nome_dopo_due_run(xs, primo):
    xs.write_profiles(primo)
    xs.write_profiles([_automatico(xs, "Nomefinto Automatico")])
    return xs._scheda()["canonical_name"]


def test_il_nome_a_mano_con_prova_resta_al_run_dopo(xs):
    assert (
        _nome_dopo_due_run(xs, [_a_mano(xs, "identity.name", "Nomefinto Giusto")])
        == "Nomefinto Giusto"
    )


def test_il_nome_a_mano_senza_prova_resta_come_prima(xs):
    primo = [_a_mano(xs, "identity.name", "Nomefinto Giusto", prova=None)]
    assert _nome_dopo_due_run(xs, primo) == "Nomefinto Automatico"


def test_il_nome_a_mano_chiuso_non_vince(xs):
    primo = [_a_mano(xs, "identity.name", "Nomefinto Giusto", chiuso=True)]
    assert _nome_dopo_due_run(xs, primo) == "Nomefinto Automatico"


def test_spenta_la_rielezione_torna_quella_di_prima(xs):
    import impostazioni_pipeline

    ok, _ = impostazioni_pipeline.imposta("kb", "a_mano_con_prova_vince", False)
    assert ok
    assert (
        _nome_dopo_due_run(xs, [_a_mano(xs, "identity.name", "Nomefinto Giusto")])
        == "Nomefinto Automatico"
    )


def test_la_classe_a_mano_con_prova_non_la_toglie_il_classificatore(xs):
    xs.write_profiles(
        [_automatico(xs, "Nomefinto Giusto"), _a_mano(xs, "identity.classe", "PERSONA")]
    )
    xs.write_profiles([_automatico(xs, "Nomefinto Giusto")])
    classi = [
        (f["value"], (f.get("source") or {}).get("source_type"))
        for f in xs._scheda()["facts"]
        if f["attribute"] == "identity.classe"
    ]
    assert classi == [("PERSONA", "manual_input")], classi


def test_la_classe_a_mano_senza_prova_la_riscrive_il_classificatore_come_prima(xs):
    xs.write_profiles(
        [_automatico(xs, "Nomefinto Giusto"), _a_mano(xs, "identity.classe", "PERSONA", prova=None)]
    )
    classi = [f["value"] for f in xs._scheda()["facts"] if f["attribute"] == "identity.classe"]
    assert classi == ["NON-PERSONA"]


def test_l_ingestione_a_mano_porta_la_prova(tmp_path):
    ing = _carica(
        "xs_manual_knowledge_ingest_k2",
        ROOT / "tools" / "cross-source" / "xs-manual-knowledge-ingest.py",
    )
    f = tmp_path / "fatti.json"
    f.write_text(
        json.dumps(
            {
                "batch_id": "prova-k2",
                "entities": [
                    {
                        "name": "Nomefinto Giusto",
                        "type": "person",
                        "facts": [
                            {
                                "attribute": "identity.name",
                                "value": "Nomefinto Giusto",
                                "evidence_quote": "la frase",
                            },
                            {"attribute": "contact.city", "value": "Citta finta"},
                        ],
                    }
                ],
            }
        )
    )
    fatti = ing.parse_fact_file(f)
    assert [x.source.evidence_quote for x in fatti] == ["la frase", None]


def test_l_impostazione_nasce_accesa(tmp_path, monkeypatch):
    import impostazioni_pipeline as IP

    monkeypatch.setattr(IP, "FILE", tmp_path / "impostazioni-pipeline.json")
    assert IP.leggi()["kb"]["a_mano_con_prova_vince"] is True
    assert "kb" in IP.SEZIONI_NUOVE and IP.NOMI_SEZIONI["kb"][1]

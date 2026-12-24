""

























from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))
sys.path.insert(0, str(REPO / "tests"))
import casi_veri  # noqa: E402




RISPOSTA_MULTI = "00000000-0000-0000-0000-000000000001"
RISPOSTA_SINGOLA = "00000000-0000-0000-0000-000000000002"
SORGENTE = "attio_call"


DEAL_MULTI = {
    "parties": ["Persona Uno", "Azienda Alfa"],
    "term_type": "offer",
    "description": "Internal review of the proposal",
    "value": None,
    "conditions": "stanno valutando la proposta in un incontro",
    "context": "Azienda Alfa stanno valutando la proposta in un incontro",
    "confidence": "medium",
}



DEAL_SINGOLO = {
    "parties": ["Persona Uno"],
    "term_type": "offer",
    "description": "chiedendo preventivi da 3 fornitori",
    "value": "3K EUR",
    "conditions": "consegna difficile da luogo",
    "context": "state chiedendo quanti? Tre, giusto?",
    "confidence": "high",
}


@pytest.fixture(scope="module")
def xs():
    perc = REPO / "tools" / "cross-source" / "xs-l3-extract-relationships.py"
    spec = importlib.util.spec_from_file_location("xs_l3_extract_m1", perc)
    if spec is None or spec.loader is None:  # pragma: no cover
        pytest.skip("extractor cannot be imported")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l3_extract_m1"] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception as e:  # pragma: no cover
        pytest.skip(f"extractor cannot be loaded: {e}")
    return mod


def _doc(source_id: str) -> dict:
    return {"source": SORGENTE, "source_id": source_id, "date": "2025-03-01"}


def _deal_terms(xs, deals: list[dict], source_id: str) -> list[dict]:
    fatti = xs.extract_facts_from_parsed({"deal_terms": deals}, _doc(source_id), None)
    return [f for f in fatti if f.get("fact_type") == "deal_term"]


def _join_vecchio(deals: list[dict]) -> list[dict]:
    ""
    return [{"subject": ", ".join(str(p) for p in d["parties"])} for d in deals]





def test_caso_reale_il_soggetto_e_una_parte_sola(xs):
    ""
    fatti = _deal_terms(xs, [DEAL_MULTI], RISPOSTA_MULTI)
    assert len(fatti) == 1
    f = fatti[0]

    assert f["subject"] == "Persona Uno"
    assert f["counterparty"] == "Azienda Alfa"

    assert "Azienda Alfa" not in f["subject"]
    assert not xs.soggetti_composti(fatti), f"subject still compound: {f['subject']!r}"


def test_caso_reale_la_controparte_non_si_perde(xs):
    ""
    f = _deal_terms(xs, [DEAL_MULTI], RISPOSTA_MULTI)[0]
    assert f["counterparty"] == "Azienda Alfa"

    tre = dict(DEAL_MULTI, parties=["Persona Uno", "Azienda Alfa", "Azienda Beta"])
    g = _deal_terms(xs, [tre], RISPOSTA_MULTI)[0]
    assert g["subject"] == "Persona Uno"
    assert g["counterparty"] == "Azienda Alfa, Azienda Beta"


def test_il_fact_id_non_cambia(xs):
    ""






    f = _deal_terms(xs, [DEAL_MULTI], RISPOSTA_MULTI)[0]
    atteso = xs.make_fact_id(
        RISPOSTA_MULTI,
        "Persona Uno, Azienda Alfa",
        "offer",
        "Internal review of the proposal (if: stanno valutando la proposta in un incontro)",
    )
    assert f["fact_id"] == atteso





def test_controllo_positivo_un_nome_solo_passa_identico(xs):
    ""
    fatti = _deal_terms(xs, [DEAL_SINGOLO], RISPOSTA_SINGOLA)
    assert len(fatti) == 1
    f = fatti[0]

    assert f["subject"] == "Persona Uno"
    assert f["counterparty"] == ""
    assert not xs.soggetti_composti(fatti)


    assert f["fact_id"] == xs.make_fact_id(
        RISPOSTA_SINGOLA,
        "Persona Uno",
        "offer",
        "chiedendo preventivi da 3 fornitori [3K EUR] (if: consegna difficile da luogo)",
    )





def test_il_presidio_non_e_cieco(xs):
    ""




    assert xs._riconoscitore_composti() is not None, (
        "the compound-name recognizer cannot be imported: the check "
        "would always return an empty list and the tests below would be green for nothing"
    )


def test_esca_il_presidio_vede_rosso_il_join_vecchio(xs):
    ""




    sabotato = _join_vecchio([DEAL_MULTI])
    assert sabotato[0]["subject"] == "Persona Uno, Azienda Alfa"

    visti = xs.soggetti_composti(sabotato)
    assert visti == ["Persona Uno, Azienda Alfa"], (
        "the check did NOT see the old join: it is blind, not green"
    )


def test_esca_il_presidio_non_grida_al_lupo(xs):
    ""
    assert xs.soggetti_composti([{"subject": "Persona Uno"}]) == []





def test_le_copie_non_sono_stale(xs):
    ""




    copie = casi_veri.richiedi("test_M1_soggetto_parties")
    cartella = xs.RELATIONSHIP_RESPONSES_DIR / copie["sorgente"]
    if not cartella.exists():  # pragma: no cover
        pytest.skip(f"answer cache missing: {cartella}")

    for voce in copie["copie"]:
        source_id, atteso = voce["source_id"], voce["deal"]
        perc = cartella / f"{source_id}.json"
        if not perc.exists():  # pragma: no cover
            pytest.skip(f"risposta reale assente: {perc}")
        vivi = json.loads(perc.read_text(encoding="utf-8")).get("deal_terms") or []
        assert atteso in vivi, (
            f"the copy in the test is no longer in the cache ({source_id}): "
            f"either the cache changed or the fixture is stale. It has to be realigned by hand."
        )

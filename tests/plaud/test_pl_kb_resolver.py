""











from __future__ import annotations

import json
import sys as _sys  # noqa: E402
from pathlib import Path
from pathlib import Path as _Path  # noqa: E402

import pytest

from tools.plaud.pl_kb_resolver import (
    CAT_GENERIC,
    CAT_SPECIFIC,
    CAT_UNIQUE,
    SINGLE_FACT_CAP,
    DictNameIndex,
    load_profile,
    resolve_mention,
    score_candidate,
)
from tools.plaud.pl_types import Candidate, EvidenceSource

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
import casi_veri  # noqa: E402


_V = casi_veri.traduttore("test_pl_kb_resolver")
_SENZA_CASI = pytest.mark.skipif(
    not casi_veri.presenti("test_pl_kb_resolver"),
    reason=f"real cases missing: {casi_veri.percorso('test_pl_kb_resolver')} is not there",
)



from sbk_config import DATA_ROOT  # noqa: E402

_REAL_KB = DATA_ROOT / "knowledge" / "entities" / "person"







def _fact(attribute: str, value: str, confidence: float = 1.0) -> dict:
    return {
        "attribute": attribute,
        "value": value,
        "confidence": confidence,
        "valid_from": None,
        "valid_to": None,
        "expired_at": None,
        "superseded_by": None,
    }


def _person(entity_id: str, canonical: str, facts: list[dict]) -> dict:
    return {
        "entity_id": entity_id,
        "entity_type": "person",
        "canonical_name": canonical,
        "facts": [_fact("identity.name", canonical)] + facts,
    }


@pytest.fixture()
def kb(tmp_path: Path) -> Path:
    ""





    d = tmp_path / "person"
    d.mkdir(parents=True)

    persona_a = _person(
        "persona_1",
        "Nome1 Cognome1",
        [
            _fact("crm.company", "Aziendaalfa Esempio Partner"),
            _fact("crm.job_title", "Chief Technology Officer"),
            _fact("contact.email", "nome1.cognome1@aziendaalfa.example"),
            _fact("relationship.works_with", "Persona Titolare"),
            _fact("deep.operational.discussed", "task: pipeline dati e speaker diarization"),
        ],
    )
    persona_b = _person(
        "persona_2",
        "Nome1 Cognome2",
        [
            _fact("crm.company", "Aziendadue"),
            _fact("crm.job_title", "Warehouse Operator"),
        ],
    )
    persona_c = _person(
        "persona_3",
        "Nome3 Cognome3",
        [
            _fact("crm.company", "Aziendatre (AZ3)"),
            _fact("crm.job_title", "Ruolo Esempio Tre, Area Esempio"),
        ],
    )
    for prof in (persona_a, persona_b, persona_c):
        (d / f"{prof['entity_id']}.json").write_text(json.dumps(prof), encoding="utf-8")
    return d


@pytest.fixture()
def name_index() -> DictNameIndex:
    return DictNameIndex(
        {
            "nome1 cognome1": ["persona_1"],
            "nome1 cognome2": ["persona_2"],

            "nome1": ["persona_1", "persona_2"],
            "nome3 cognome3": ["persona_3"],
            "p3": ["persona_3"],
        }
    )







def test_mention_risolta_con_confidence(kb: Path, name_index: DictNameIndex) -> None:
    ""

    cands = resolve_mention(
        "Nome1 Cognome1",
        {
            "company": "Aziendaalfa",
            "role": "CTO Chief Technology Officer",
        },
        name_index=name_index,
        kb_dir=kb,
    )
    assert len(cands) == 1
    top = cands[0]
    assert isinstance(top, Candidate)
    assert top.entity_id == "persona_1"

    assert top.confidence >= 0.75, top.confidence

    assert top.evidence
    assert all(e.source == EvidenceSource.KNOWLEDGE_BASE for e in top.evidence)
    kinds = {e.meta["kind"] for e in top.evidence}
    assert {"name", "company", "role"}.issubset(kinds)


def test_email_e_unique_alza_la_confidence(kb: Path, name_index: DictNameIndex) -> None:
    ""
    cands = resolve_mention(
        "Nome1 Cognome1",
        {"emails": ["nome1.cognome1@aziendaalfa.example"]},
        name_index=name_index,
        kb_dir=kb,
    )
    assert len(cands) == 1
    top = cands[0]
    email_ev = [e for e in top.evidence if e.meta["kind"] == "email"]
    assert email_ev, "expected an email evidence"
    assert email_ev[0].meta["category"] == CAT_UNIQUE

    assert top.confidence >= 0.8, top.confidence







def test_mention_ambigua_piu_candidati(kb: Path, name_index: DictNameIndex) -> None:
    ""

    cands = resolve_mention("Nome1", {}, name_index=name_index, kb_dir=kb)
    assert len(cands) >= 2
    ids = {c.entity_id for c in cands}
    assert {"persona_1", "persona_2"}.issubset(ids)

    for c in cands:
        assert c.confidence <= SINGLE_FACT_CAP + 1e-9, (c.entity_id, c.confidence)
        name_ev = [e for e in c.evidence if e.meta["kind"] == "name"]
        assert name_ev and name_ev[0].meta["category"] == CAT_GENERIC


def test_contesto_disambigua_tra_omonimi(kb: Path, name_index: DictNameIndex) -> None:
    ""

    cands = resolve_mention(
        "Nome1",
        {"company": "Aziendaalfa Esempio"},
        name_index=name_index,
        kb_dir=kb,
    )
    assert len(cands) >= 2
    top = cands[0]
    assert top.entity_id == "persona_1"

    assert top.confidence > SINGLE_FACT_CAP

    other = next(c for c in cands if c.entity_id == "persona_2")
    assert other.confidence <= SINGLE_FACT_CAP + 1e-9







def test_un_solo_fatto_generico_confidence_bassa(kb: Path, name_index: DictNameIndex) -> None:
    ""
    cands = resolve_mention("Nome1 Cognome2", {}, name_index=name_index, kb_dir=kb)
    assert len(cands) == 1
    top = cands[0]
    assert top.entity_id == "persona_2"
    assert len(top.evidence) == 1
    assert top.confidence <= SINGLE_FACT_CAP + 1e-9, top.confidence


def test_argomento_generico_non_basta_da_solo(kb: Path, name_index: DictNameIndex) -> None:
    ""

    cands = resolve_mention(
        "Nome1 Cognome1",
        {"topics": ["parliamo di pipeline dati e diarization"]},
        name_index=name_index,
        kb_dir=kb,
    )
    top = cands[0]
    topic_ev = [e for e in top.evidence if e.meta["kind"] == "topic"]
    assert topic_ev and topic_ev[0].meta["category"] == CAT_GENERIC
    assert top.confidence > SINGLE_FACT_CAP


def test_works_with_specifico(kb: Path, name_index: DictNameIndex) -> None:
    ""
    cands = resolve_mention(
        "Nome1 Cognome1",
        {"known_people": ["Persona Titolare"]},
        name_index=name_index,
        kb_dir=kb,
    )
    top = cands[0]
    ww = [e for e in top.evidence if e.meta["kind"] == "works_with"]
    assert ww and ww[0].meta["category"] == CAT_SPECIFIC
    assert top.confidence > SINGLE_FACT_CAP







def test_evidenze_hanno_quote(kb: Path, name_index: DictNameIndex) -> None:
    cands = resolve_mention(
        "Nome1 Cognome1",
        {"company": "Aziendaalfa", "role": "Chief Technology Officer"},
        name_index=name_index,
        kb_dir=kb,
    )
    top = cands[0]
    for ev in top.evidence:
        assert ev.quote, f"evidence without a quote: {ev.claim}"
        assert ev.source == EvidenceSource.KNOWLEDGE_BASE
        assert ev.entity_id == top.entity_id

    company_ev = next(e for e in top.evidence if e.meta["kind"] == "company")
    assert "Aziendaalfa Esempio Partner" in company_ev.quote

    assert top.to_dict()["evidence"][0]["quote"]







def test_nessun_indice_nessun_candidato(kb: Path) -> None:
    ""
    cands = resolve_mention("Nome1 Cognome1", {}, name_index=None, kb_dir=kb)
    assert cands == []


def test_nome_sconosciuto_ritorna_vuoto(kb: Path, name_index: DictNameIndex) -> None:
    cands = resolve_mention("Personaggio Inesistente", {}, name_index=name_index, kb_dir=kb)
    assert cands == []


def test_loader_iniettabile(name_index: DictNameIndex) -> None:
    ""
    prof = _person(
        "persona_1",
        "Nome1 Cognome1",
        [_fact("crm.company", "Aziendaalfa")],
    )
    cand = score_candidate("Nome1 Cognome1", {"company": "Aziendaalfa"}, "persona_1", prof)
    assert cand.entity_id == "persona_1"
    assert cand.confidence > SINGLE_FACT_CAP







@pytest.mark.dato_vero
@pytest.mark.skipif(
    not (_REAL_KB / (_V("person_0000c001") + ".json")).exists(),
    reason="real KB profile not present on this machine",
)
@_SENZA_CASI
def test_profilo_reale_con_azienda_e_ruolo() -> None:
    ""

    profile = load_profile(_V("person_0000c001"), _REAL_KB)
    assert profile is not None
    assert profile["canonical_name"] == _V("Persona Uno")

    idx = DictNameIndex({_V("persona uno"): [_V("person_0000c001")]})
    cands = resolve_mention(
        _V("Persona Uno"),
        {"company": _V("Azienda del caso vero"), "role": _V("Ruolo del caso vero")},
        name_index=idx,
        kb_dir=_REAL_KB,
    )
    assert len(cands) == 1
    top = cands[0]
    assert top.entity_id == _V("person_0000c001")
    kinds = {e.meta["kind"] for e in top.evidence}
    assert {"name", "company", "role"}.issubset(kinds)
    assert top.confidence >= 0.75, top.confidence
    assert all(e.quote for e in top.evidence)

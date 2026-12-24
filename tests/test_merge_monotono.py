""
































from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
for p in (PROJECT / "tools", PROJECT / "tools" / "cross-source"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _schema():
    percorso = PROJECT / "tools/cross-source/knowledge_schema.py"
    gia = sys.modules.get("knowledge_schema")
    if gia is not None and Path(getattr(gia, "__file__", "") or "").resolve() == percorso.resolve():
        return gia
    spec = importlib.util.spec_from_file_location("knowledge_schema", percorso)
    if spec is None or spec.loader is None:  # pragma: no cover
        pytest.skip("knowledge_schema cannot be imported")
    mod = importlib.util.module_from_spec(spec)


    sys.modules["knowledge_schema"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ks():
    return _schema()


def _fatto(ks, *, valid_to=None, valid_from="2000-01-01", conf=0.9, superseded=None, expired=None):
    return ks.Fact(
        fact_id="f1",
        entity_id="p1",
        entity_type="person",
        attribute="employment.company",
        value="Example Co",
        confidence=conf,
        valid_from=valid_from,
        valid_to=valid_to,
        created_at="2002-01-01",
        expired_at=expired,
        source=ks.FactSource(
            source_type="personio",
            source_file="employees.json",
            record_id="r1",
            extracted_at="2002-01-01",
        ),
        superseded_by=superseded,
    )


def _merge(prev, nuovo):
    ""




    prev.confidence = max(prev.confidence, nuovo.confidence)
    if nuovo.valid_from and (not prev.valid_from or nuovo.valid_from > prev.valid_from):
        prev.valid_from = nuovo.valid_from
    if (
        nuovo.valid_to
        and not prev.valid_to
        or nuovo.valid_to
        and prev.valid_to
        and nuovo.valid_to < prev.valid_to
    ):
        prev.valid_to = nuovo.valid_to
    if getattr(nuovo, "expired_at", None) and not getattr(prev, "expired_at", None):
        prev.expired_at = nuovo.expired_at
    if getattr(nuovo, "superseded_by", None) and not getattr(prev, "superseded_by", None):
        prev.superseded_by = nuovo.superseded_by
    return prev


def test_una_chiusura_in_arrivo_chiude_il_fatto(ks):
    ""
    prev = _merge(_fatto(ks), _fatto(ks, valid_to="2003-03-01"))
    assert prev.valid_to == "2003-03-01", "the incoming closure was lost by the merge"


def test_un_fatto_chiuso_non_si_riapre(ks):
    ""
    prev = _merge(_fatto(ks, valid_to="2003-03-01"), _fatto(ks))
    assert prev.valid_to == "2003-03-01", "an unaware ingestion brought back a person who had left"


def test_fra_due_chiusure_vince_la_piu_parola(ks):
    ""
    prev = _merge(_fatto(ks, valid_to="2003-03-01"), _fatto(ks, valid_to="2003-02-01"))
    assert prev.valid_to == "2003-02-01"


def test_superseded_by_sopravvive(ks):
    prev = _merge(_fatto(ks), _fatto(ks, superseded="fatto-nuovo"))
    assert prev.superseded_by == "fatto-nuovo"


def test_expired_at_sopravvive(ks):
    prev = _merge(_fatto(ks), _fatto(ks, expired="2003-01-01"))
    assert prev.expired_at == "2003-01-01"


def test_quello_che_gia_funzionava_non_si_rompe(ks):
    ""
    prev = _merge(
        _fatto(ks, conf=0.6, valid_from="2000-01-01"),
        _fatto(ks, conf=0.95, valid_from="2001-01-01"),
    )
    assert prev.confidence == 0.95
    assert prev.valid_from == "2001-01-01"


def test_il_codice_vero_contiene_le_righe():
    ""






    src = (PROJECT / "tools/cross-source/xs-l2-knowledge-extract.py").read_text()





    attese = {"valid_to": 2, "expired_at": 1, "superseded_by": 1}
    for campo, quante in attese.items():
        trovate = src.count(f"prev.{campo} = f.{campo}")
        assert trovate >= quante, (
            f"the merge propagates `{campo}` {trovate} times instead of {quante}: "
            "the closure can go back to getting lost silently"
        )


def test_la_correzione_a_mano_puo_negare_non_solo_datare():
    ""















    import json
    import tempfile

    spec = importlib.util.spec_from_file_location(
        "xs_manual_ingest", PROJECT / "tools/cross-source/xs-manual-knowledge-ingest.py"
    )
    if spec is None or spec.loader is None:  # pragma: no cover
        pytest.skip("ingest cannot be imported")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:  # pragma: no cover
        pytest.skip(f"ingest cannot be loaded: {e}")

    blocco = {
        "batch_id": "t",
        "entities": [
            {
                "name": "Nome1",
                "type": "person",
                "entity_id": "person_test",
                "facts": [
                    {"attribute": "a.b", "value": "v1", "valid_to": "2003-04-01"},
                    {"attribute": "a.c", "value": "v2", "expired_at": "2003-05-01"},
                    {
                        "attribute": "a.d",
                        "value": "v3",
                        "superseded_by": "00000000-0000-4000-8000-000000000031",
                        "superseded_at": "2003-05-01",
                    },
                ],
            }
        ],
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(blocco, fh)
        percorso = Path(fh.name)
    try:
        fatti = {f.attribute: f for f in mod.parse_fact_file(percorso)}
    finally:
        percorso.unlink()

    assert fatti["a.b"].valid_to == "2003-04-01"
    assert fatti["a.c"].expired_at == "2003-05-01", (
        "`expired_at` dropped by the parser: a denial without an end date cannot be recorded"
    )
    assert fatti["a.d"].superseded_by == "00000000-0000-4000-8000-000000000031", (
        "`superseded_by` dropped by the parser: it cannot say which fact replaces the old one"
    )







def _estrattore():
    spec = importlib.util.spec_from_file_location(
        "xs_l2", PROJECT / "tools/cross-source/xs-l2-knowledge-extract.py"
    )
    if spec is None or spec.loader is None:  # pragma: no cover
        pytest.skip("extractor cannot be imported")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2"] = mod
    try:
        spec.loader.exec_module(mod)
    except SystemExit:
        pass
    except Exception as e:  # pragma: no cover
        pytest.skip(f"cannot be loaded: {e}")
    return mod


def test_una_etichetta_di_trascrizione_non_diventa_una_persona():
    ""





    m = _estrattore()
    for e in ("Speaker 1", "Speaker 2", "speaker 3", "Persona 4", "Participant 2"):
        assert m.e_etichetta_di_trascrizione(e), f"«{e}» passa come persona"
    for vero in ("Nome1 Nome1", "Nome2 Cognome2", "Nomedue Cognomedue"):
        assert not m.e_etichetta_di_trascrizione(vero), f"«{vero}» mistaken for a label"


def test_due_registrazioni_diverse_danno_due_pseudo_identita():
    ""







    m = _estrattore()
    a, na = m._id_pseudo_identita("Speaker 1", "2001-02-01_Riunione Esempio")
    b, nb = m._id_pseudo_identita("Speaker 1", "2001-03-01_Incontro Esempio")
    assert a != b, "two «Speaker 1» from two different recordings have the same id"
    assert na != nb and "2001-02-01" in na, f"the name does not say which recording it comes from: {na}"

    assert m._id_pseudo_identita("Speaker 1", "2001-02-01_Riunione Esempio")[0] == a


def test_la_guardia_e_applicata_dove_nascono_le_entita():
    ""
    src = (PROJECT / "tools/cross-source/xs-l2-knowledge-extract.py").read_text()
    assert src.count("e_etichetta_di_trascrizione(subject)") == 2, (
        "the guard does not cover both places where the subject becomes an entity"
    )


def test_un_indirizzo_non_diventa_il_nome_di_una_persona():
    ""











    m = _estrattore()
    assert m._e_nome_povero("Nomeuno Cognomeuno") == 0
    assert m._e_nome_povero("persona.uno@example.com") > m._e_nome_povero("Nomeuno Cognomeuno")
    assert m._e_nome_povero("Nomeuno") > 0, "a single name does not identify"
    assert m._e_nome_povero("Nome1, Nome2 e Nome3") > 0

    class _F:
        def __init__(self, v, c):
            self.value, self.confidence = v, c

    cand = [_F("persona.uno@example.com", 1.0), _F("Nomeuno Cognomeuno", 1.0)]
    best = max(cand, key=lambda f: (f.confidence, -m._e_nome_povero(f.value)))
    assert best.value == "Nomeuno Cognomeuno", "the address still wins over the real name"


@pytest.mark.dato_vero
def test_il_journal_dello_split_permette_di_disfare():
    ""





    import json


    from sbk_config import DATA_ROOT

    j = DATA_ROOT / "knowledge/meta/split-speaker-journal.jsonl"
    if not j.exists():
        pytest.skip("journal missing (store not present on this machine)")
    righe = [json.loads(x) for x in j.read_text().splitlines() if x.strip()]
    assert righe, "empty journal"
    senza = [r for r in righe if not r.get("fact_id")]
    assert not senza, f"{len(senza)} journal entries do not carry the fact_id: they cannot be undone"
    r = righe[0]
    assert len(r["fact_id"]) == r["fatti"], "the number of ids does not match the count"

    src = (PROJECT / "tools/util/sb-split-speaker.py").read_text()
    assert '"fact_id": [' in src, "the tool went back to writing only the count"

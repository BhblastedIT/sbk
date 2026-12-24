""






















from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import sbk_config as cfg  # noqa: E402

try:
    import xs_l2_knowledge_extract as xke  # noqa: E402  (preloaded by conftest)
except Exception:  # pragma: no cover
    xke = None

import knowledge_schema as ks  # noqa: E402  (preloaded by conftest)




ENTITA = "person_0000b001"
FATTO_STORICO = "00000001-0000-4000-8000-0000000000b0"

pytestmark = pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")





def _profilo_finto(n_fatti: int = 40) -> dict:
    ""
    fatti = [
        {
            "fact_id": FATTO_STORICO if i == 0 else f"{i:08d}-0000-0000-0000-000000000000",
            "entity_id": ENTITA,
            "entity_type": "person",
            "attribute": "deep.commitment.investment_commitment",
            "value": f"impegno numero {i}",
            "confidence": 0.5,
            "valid_from": "2000-01-01",
            "valid_to": None,
            "created_at": "2001-02-01T00:00:00+00:00",
            "expired_at": None,
            "source": {
                "source_type": "email",
                "source_file": "l3/nlp/deep-facts.parquet",
                "record_id": f"rec{i:04d}",
                "extracted_at": "2001-02-01T00:00:00+00:00",
            },
            "superseded_by": None,
        }
        for i in range(n_fatti)
    ]
    return {
        "entity_id": ENTITA,
        "entity_type": "person",
        "canonical_name": "Persona Di Prova",
        "facts": fatti,
        "created_at": "2001-01-01T00:00:00+00:00",
        "updated_at": "2001-03-01T00:00:00+00:00",
        "version": 15,
    }


def _scena(tmp_path, monkeypatch, profilo: dict | None = None):
    ""
    ent = tmp_path / "entities"
    fac = tmp_path / "facts"
    (ent / "person").mkdir(parents=True)
    (fac / "person").mkdir(parents=True)
    monkeypatch.setattr(xke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(xke, "KNOWLEDGE_FACTS_DIR", fac)
    percorso = ent / "person" / f"{ENTITA}.json"
    percorso.write_text(json.dumps(profilo or _profilo_finto(), indent=2))
    return percorso, ent, fac


def _fatto_nuovo(valore: str = "Persona Di Prova"):
    return ks.Fact(
        fact_id=ks.generate_fact_id(),
        entity_id=ENTITA,
        entity_type="person",
        attribute="identity.name",
        value=valore,
        confidence=0.9,
        valid_from="2001-04-01",
        valid_to=None,
        created_at="2001-04-01T00:00:00+00:00",
        expired_at=None,
        source=ks.FactSource(
            source_type="email",
            source_file="x.parquet",
            record_id="r1",
            extracted_at="2001-04-01T00:00:00+00:00",
        ),
    )





def test_profilo_troncato_non_azzera_l_entita(tmp_path, monkeypatch):
    ""
    percorso, _ent, fac = _scena(tmp_path, monkeypatch)
    intero = percorso.read_bytes()
    troncato = intero[: int(len(intero) * 0.6)]
    percorso.write_bytes(troncato)

    stats = xke.write_profiles([_fatto_nuovo()], dry_run=False)

    assert percorso.read_bytes() == troncato, (
        "the damaged profile was OVERWRITTEN: the entity's history is lost"
    )
    assert stats.get("new_entities", 0) == 0, (
        "the damaged entity was counted as NEW (that is how the defect stayed silent)"
    )
    assert stats.get("profili_illeggibili") == 1, "the damage is not counted"
    assert ENTITA in stats.get("profili_illeggibili_esempi", []), "it is not known WHICH entity"
    assert not (fac / "person" / f"{ENTITA}.jsonl").exists(), (
        "the facts were rewritten anyway: the profile and the .jsonl diverge"
    )


def test_profilo_troncato_lo_dice_a_voce_alta(tmp_path, monkeypatch, caplog):
    ""
    percorso, _ent, _fac = _scena(tmp_path, monkeypatch)
    percorso.write_bytes(percorso.read_bytes()[:200])

    with caplog.at_level("ERROR", logger="sbk.knowledge-extract"):
        xke.write_profiles([_fatto_nuovo()], dry_run=False)

    righe = [r for r in caplog.records if r.levelname == "ERROR"]
    assert righe, "no ERROR: the damage goes silent again"
    assert ENTITA in righe[0].getMessage()





class _MuoreAMeta:
    ""

    def __iter__(self):
        yield '{"entity_id": "person_'
        raise KeyboardInterrupt("panic simulato")


def test_scrittura_interrotta_lascia_intatto_il_file_vecchio(tmp_path, monkeypatch):
    percorso, _ent, _fac = _scena(tmp_path, monkeypatch)
    prima = percorso.read_bytes()

    with pytest.raises(KeyboardInterrupt):
        cfg.safe_write_text(percorso, _MuoreAMeta(), fsync=True)

    assert percorso.read_bytes() == prima, "the interrupted write truncated the file"


def test_scrittura_interrotta_non_lascia_temporanei(tmp_path, monkeypatch):
    ""




    percorso, ent, _fac = _scena(tmp_path, monkeypatch)
    quanti_prima = len(list((ent / "person").iterdir()))

    with pytest.raises(KeyboardInterrupt):
        cfg.safe_write_text(percorso, _MuoreAMeta(), fsync=True)

    assert len(list((ent / "person").iterdir())) == quanti_prima, "e' rimasto un temporaneo"


def test_il_temporaneo_non_e_visibile_ai_lettori(tmp_path):
    ""
    cartella = tmp_path / "person"
    cartella.mkdir()
    visti = []

    def _spia():
        visti.append(sorted(p.name for p in cartella.glob("*.json")))
        return "contenuto"

    class _Guarda:
        def __iter__(self):
            yield _spia()

    cfg.safe_write_text(cartella / "person_nuovo.json", _Guarda())
    assert visti == [[]], f"un temporaneo era visibile come .json: {visti}"


def test_safe_write_json_e_gia_atomico():
    ""





    sorgente = (_TOOLS_DIR / "sbk_config.py").read_text()
    corpo = sorgente[sorgente.index("def safe_write_json") : sorgente.index("def safe_write_text")]
    assert "tmp.rename(p)" in corpo, "safe_write_json no longer renames: it is not atomic"
    assert "p.with_name(p.name" in corpo, "the temporary file is no longer in the same directory"


def test_il_write_path_del_kb_non_scrive_piu_in_chiaro():
    ""
    sorgente = (_TOOLS_DIR / "cross-source" / "xs-l2-knowledge-extract.py").read_text()


    nodo = next(
        n
        for n in ast.parse(sorgente).body
        if isinstance(n, ast.FunctionDef) and n.name == "write_profiles"
    )
    corpo = ast.get_source_segment(sorgente, nodo)
    assert "safe_write_json(" in corpo, "the profile is no longer written atomically"
    assert "safe_write_text(" in corpo, "the .jsonl facts are no longer written atomically"
    assert ".write_text(" not in corpo, "a non-atomic write is back in write_profiles"
    assert 'open(facts_path, "w")' not in corpo, (
        "the facts are truncated again before writing"
    )





def test_profilo_sano_si_aggiorna_come_prima(tmp_path, monkeypatch):
    ""

    percorso, _ent, fac = _scena(tmp_path, monkeypatch)
    prima = json.loads(percorso.read_text())

    stats = xke.write_profiles([_fatto_nuovo()], dry_run=False)
    dopo = json.loads(percorso.read_text())

    assert stats["updated_entities"] == 1 and stats.get("new_entities", 0) == 0
    assert stats.get("profili_illeggibili", 0) == 0
    assert dopo["version"] == prima["version"] + 1
    assert dopo["created_at"] == prima["created_at"], "the date of birth was rewritten"
    ids_prima = {f["fact_id"] for f in prima["facts"]}
    ids_dopo = {f["fact_id"] for f in dopo["facts"]}
    assert ids_prima <= ids_dopo, "the merge lost some historical fact_id"
    assert FATTO_STORICO in ids_dopo, "the historical fact of the real case is gone"


    nuovi = [f for f in dopo["facts"] if f["fact_id"] not in ids_prima]
    assert {f["attribute"] for f in nuovi} == {"identity.name", "identity.classe"}, (
        f"fatti nuovi inattesi: {[f['attribute'] for f in nuovi]}"
    )
    assert len(dopo["facts"]) == len(prima["facts"]) + 2, "the new fact did not get in"

    jsonl = fac / "person" / f"{ENTITA}.jsonl"
    assert sum(1 for _ in jsonl.open()) == len(dopo["facts"]), "profilo e .jsonl divergono"


def test_il_dry_run_non_scrive_niente(tmp_path, monkeypatch):
    ""
    percorso, _ent, fac = _scena(tmp_path, monkeypatch)
    prima = percorso.read_bytes()

    xke.write_profiles([_fatto_nuovo()], dry_run=True)

    assert percorso.read_bytes() == prima
    assert not (fac / "person" / f"{ENTITA}.jsonl").exists()

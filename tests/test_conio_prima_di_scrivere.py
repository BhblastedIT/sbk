""












import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))

import conio  # noqa: E402
import xs_l2_incremento as inc  # noqa: E402

COMPOSTI = [
    "Persona Uno, operatori di prova",
    "Persona Due / Azienda Alfa Team",
    "Persona Tre e Persona Quattro",
]
PULITI = [f"Nome{i} Cognome{i}" for i in range(7)]


@pytest.fixture
def ke():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_ke_prima", REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_ke_prima"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def store(tmp_path, ke, monkeypatch):
    ""
    kb = tmp_path / "knowledge"
    ent, fat, meta = kb / "entities", kb / "facts", kb / "meta"
    for d in ("person", "organization"):
        (ent / d).mkdir(parents=True)
        (fat / d).mkdir(parents=True)
    meta.mkdir(parents=True)
    for i in range(100):
        eid = f"person_pre{i:05d}"
        (ent / "person" / f"{eid}.json").write_text(
            json.dumps(
                {
                    "entity_id": eid,
                    "entity_type": "person",
                    "canonical_name": f"Gia Noto{i}",
                    "facts": [],
                    "created_at": "2000-01-01T00:00:00+00:00",
                    "updated_at": "2000-01-01T00:00:00+00:00",
                    "version": 1,
                }
            )
        )
    monkeypatch.setattr(ke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(ke, "KNOWLEDGE_FACTS_DIR", fat)
    monkeypatch.setattr(ke, "KNOWLEDGE_META_DIR", meta)
    monkeypatch.setattr(ke, "IMPRONTE_FATTI", meta / "impronte-fatti.json")
    monkeypatch.setattr(ke, "CONIO_ROSSO_FILE", meta / "conio-rosso.json")
    monkeypatch.setattr(inc, "WATERMARK_FILE", meta / "l2-ingestione-watermarks.json")
    monkeypatch.setattr(inc, "IMPRONTE_FILE", meta / "l2-ingestione-impronte.parquet")
    monkeypatch.setattr(ke, "_gia_organizzazione", lambda eid: False)
    monkeypatch.delenv("SBK_RUN_DIR", raising=False)


    real = importlib.util.spec_from_file_location

    def _senza_presidi(nome, *a, **k):
        if nome in ("sb_vocabolario_pipeline", "sb_copertura_pipeline", "sb_ratchet_pipeline"):
            raise RuntimeError("presidio spento nella prova")
        return real(nome, *a, **k)

    monkeypatch.setattr(importlib.util, "spec_from_file_location", _senza_presidi)
    return kb


def _fatti(ke, nomi):
    return [
        ke._make_fact(
            ke.generate_entity_id("person", nome),
            "person",
            "identity.name",
            nome,
            "relationship_facts",
            "l3/nlp/relationship-facts.parquet",
            record_id=f"r{i}",
            confidence=0.9,
        )
        for i, nome in enumerate(nomi)
    ]


def _estrattore(ke, nomi):
    ""


    def estrai():
        df = pd.DataFrame(
            {
                "fact_id": [f"r{i}" for i in range(len(nomi))],
                "subject": nomi,
                "extracted_at": ["2026-12-17T20:00:00+00:00"] * len(nomi),
            }
        )
        ke._get_watermark().filtra(df, "relationship-facts.parquet")
        return _fatti(ke, nomi)

    return estrai


def _fotografia_file(kb):
    return {
        str(p.relative_to(kb)): p.read_bytes()
        for p in sorted(kb.rglob("*"))
        if p.is_file() and p.name != "conio-rosso.json"
    }


def _gira(ke, monkeypatch, nomi, **kw):
    monkeypatch.setitem(ke.EXTRACTORS, "finta", _estrattore(ke, nomi))
    return ke.run_extraction(sources=["finta"], **kw)


def test_il_conio_rosso_non_scrive_niente(ke, store, monkeypatch):

    st = _gira(ke, monkeypatch, PULITI[:2])
    assert not st["conio"]["rosso"]
    for nome in (
        "l2-ingestione-watermarks.json",
        "l2-ingestione-impronte.parquet",
        "impronte-fatti.json",
        "last-extraction.json",
    ):
        assert (store / "meta" / nome).exists(), nome
    prima = _fotografia_file(store)

    st = _gira(ke, monkeypatch, COMPOSTI + PULITI[2:])
    assert st["conio"]["rosso"] and st["conio"]["prima_di_scrivere"]
    assert st["nate_person"] == 8 and st["nate_composite"] == 3
    assert _fotografia_file(store) == prima, "col conio rosso lo stadio ha scritto nel KB"
    rosso = json.loads((store / "meta" / "conio-rosso.json").read_text())
    assert rosso["nate_composite"] == 3 and sorted(rosso["esempi_composite"]) == sorted(COMPOSTI)
    assert rosso["verdetto"]["rosso"]


def test_controllo_positivo_un_giro_verde_scrive(ke, store, monkeypatch):
    st = _gira(ke, monkeypatch, PULITI)
    assert not st["conio"]["rosso"]
    assert len(list((store / "entities" / "person").glob("*.json"))) == 107
    assert (store / "meta" / "last-extraction.json").exists()
    assert not (store / "meta" / "conio-rosso.json").exists()


def test_il_verdetto_prima_e_dopo_e_lo_stesso_cifra_per_cifra(ke, store, monkeypatch):
    fatti = _fatti(ke, COMPOSTI + PULITI)
    nascite = ke.conta_nascite(fatti)
    comp0, pers0 = conio.fotografia(store / "entities" / "person", ke._e_composito)
    prima = conio.verdetto(
        nascite["nate_person"], nascite["nate_composite"], comp0, pers0, gia_scritte=False
    )
    st = ke.write_profiles(fatti, dry_run=False)
    comp1, pers1 = conio.fotografia(store / "entities" / "person", ke._e_composito)
    dopo = conio.verdetto(st["nate_person"], st["nate_composite"], comp1, pers1, gia_scritte=True)
    assert prima == dopo
    assert (nascite["nate_person"], nascite["nate_composite"]) == (10, 3)


def test_il_conto_prima_segue_le_regole_del_write_path(ke, store, monkeypatch):
    ""
    fatti = _fatti(ke, PULITI[:4])
    org = fatti[2].entity_id
    monkeypatch.setattr(ke, "_gia_organizzazione", lambda eid: eid == org)
    fatti[0].entity_id = "person_pre00001"
    fatti[1].entity_id = "ignoto_000000001"
    senza_nome = ke._make_fact(
        "person_n00009",
        "person",
        "work.role",
        "consulente",
        "email",
        "x",
        record_id="z",
        confidence=0.9,
    )
    n = ke.conta_nascite(fatti + [senza_nome])
    st = ke.write_profiles(fatti + [senza_nome], dry_run=True)
    assert n["nate_person"] == st["nate_person"] == 1


def test_il_deposito_in_dry_run_non_scrive(ke, store, monkeypatch, tmp_path):
    scritte = []

    class Finto:
        def deposita(self, riga):
            scritte.append(riga)
            return {"n_fatti": len(riga.fatti)}

    monkeypatch.setattr(ke, "_get_deposito", lambda: Finto())
    fatti = _fatti(ke, PULITI[:2])
    assert ke._deposita_fatti_senza_casa("ignoto_1", "x", fatti, dry_run=True) == 2
    assert scritte == []
    assert ke._deposita_fatti_senza_casa("ignoto_1", "x", fatti) == 2
    assert len(scritte) == 1


def test_il_run_esce_con_1_e_dice_che_il_kb_e_com_era(ke, monkeypatch, caplog):
    monkeypatch.setattr(
        ke,
        "run_extraction",
        lambda **kw: {
            "entities": 0,
            "new_entities": 0,
            "updated_entities": 0,
            "facts": 0,
            "conio": {"rosso": True, "perche": "prova", "prima_di_scrivere": True},
        },
    )
    args = type(
        "A",
        (),
        {
            "source": "all",
            "dry_run": False,
            "entity_id": None,
            "domain": "all",
            "incremental": False,
        },
    )()
    with pytest.raises(SystemExit) as e:
        ke._main_inner(args)
    assert e.value.code == 1
    assert (
        "GATE DEL CONIO ROSSO" in caplog.text
        and "Nessuna scheda, diario o watermark scritto" in caplog.text
    )

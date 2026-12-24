""











import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))

import xs_knowledge_conflict as xkc  # noqa: E402
import xs_l2_incremento as inc  # noqa: E402


def _fatti_finti(seme, n, entita=("person_a", "person_b")):
    r = random.Random(seme)
    attributi = ["relationship.knows", "deep.work", "identity.company", "identity.name"]
    valori = ["Alfa", "alfa ", "Beta", "Gamma", "", None, "Delta", "BETA"]
    out = []
    for _ in range(n):
        f = {
            "entity_id": r.choice(entita),
            "attribute": r.choice(attributi),
            "value": r.choice(valori),
        }
        if r.random() < 0.1:
            f["valid_to"] = "2026-01-01"
        if r.random() < 0.05:
            f["expired_at"] = "2026-01-01"
        out.append(f)
    return out


@pytest.mark.parametrize("seme", range(8))
def test_il_conto_e_quello_del_rilevamento(seme):
    esistenti, nuovi = _fatti_finti(seme, 300), _fatti_finti(seme + 100, 200)
    assert xkc.conta_conflitti(esistenti, nuovi) == len(xkc.detect_conflicts(esistenti, nuovi))


def test_il_conto_dei_casi_vuoti():
    assert xkc.conta_conflitti([], []) == 0
    assert xkc.conta_conflitti(_fatti_finti(1, 50), []) == 0
    assert xkc.conta_conflitti([], _fatti_finti(1, 50)) == 0





@pytest.fixture
def ke():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_ke_conflitti", REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_ke_conflitti"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def store(tmp_path, ke, monkeypatch):
    kb = tmp_path / "knowledge"
    ent, fat, meta = kb / "entities", kb / "facts", kb / "meta"
    for d in ("person", "organization"):
        (ent / d).mkdir(parents=True)
        (fat / d).mkdir(parents=True)
    meta.mkdir(parents=True)
    monkeypatch.setattr(ke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(ke, "KNOWLEDGE_FACTS_DIR", fat)
    monkeypatch.setattr(ke, "KNOWLEDGE_META_DIR", meta)
    monkeypatch.setattr(ke, "IMPRONTE_FATTI", meta / "impronte-fatti.json")
    monkeypatch.setattr(ke, "CONIO_ROSSO_FILE", meta / "conio-rosso.json")
    monkeypatch.setattr(inc, "WATERMARK_FILE", meta / "wm.json")
    monkeypatch.setattr(inc, "IMPRONTE_FILE", meta / "l2-ingestione-impronte.parquet")
    monkeypatch.setattr(ke, "_gia_organizzazione", lambda eid: False)
    monkeypatch.delenv("SBK_RUN_DIR", raising=False)
    vero = importlib.util.spec_from_file_location

    def _senza_presidi(nome, *a, **k):
        if nome in ("sb_vocabolario_pipeline", "sb_copertura_pipeline", "sb_ratchet_pipeline"):
            raise RuntimeError("presidio spento nella prova")
        return vero(nome, *a, **k)

    monkeypatch.setattr(importlib.util, "spec_from_file_location", _senza_presidi)
    return kb


def _fatti(ke, eid, nome, valori, rid):
    out = [
        ke._make_fact(
            eid, "person", "identity.name", nome, "email", "x", record_id=f"{rid}n", confidence=0.9
        )
    ]
    out += [
        ke._make_fact(
            eid,
            "person",
            "relationship.knows",
            v,
            "email",
            "x",
            record_id=f"{rid}{i}",
            confidence=0.6,
        )
        for i, v in enumerate(valori)
    ]
    return out


def _giro(ke, monkeypatch, fatti, tetto):
    monkeypatch.setattr(ke, "_tetto_conflitti", lambda: tetto)
    monkeypatch.setitem(ke.EXTRACTORS, "finta", lambda: list(fatti))
    return ke.run_extraction(sources=["finta"], dry_run=True)["conflict_stats"]


def test_l_entita_oltre_il_tetto_si_salta_e_le_altre_restano(ke, store, monkeypatch):
    grossa, piccola = "person_00000g01", "person_00000p01"

    ke.write_profiles(
        _fatti(ke, grossa, "Persona Grossa", [f"Vecchio {i}" for i in range(40)], "a")
        + _fatti(ke, piccola, "Persona Piccola", ["Vecchio 1", "Vecchio 2", "Vecchio 3"], "b"),
        dry_run=False,
    )
    nuovi = _fatti(ke, grossa, "Persona Grossa", [f"Nuovo {i}" for i in range(30)], "c") + _fatti(
        ke, piccola, "Persona Piccola", ["Nuovo 1", "Nuovo 2"], "d"
    )

    largo = _giro(ke, monkeypatch, nuovi, tetto=10**9)
    assert largo["saltate_per_memoria"] == 0 and largo["detected"] == 1206
    stretto = _giro(ke, monkeypatch, nuovi, tetto=100)
    assert stretto["saltate_per_memoria"] == 1 and stretto["coppie_saltate"] == 1200
    assert stretto["detected"] == 6, "la piccola si tratta come prima"


def _due_schede(ke, prima, seconda):
    ""

    in_scheda, nuovi = [], []
    for nome, n_scheda, n_nuovi in (prima, seconda):
        eid = ke.generate_entity_id("person", nome)
        in_scheda += _fatti(
            ke, eid, nome, [f"{nome} vecchio {i}" for i in range(n_scheda)], f"{nome}a"
        )
        nuovi += _fatti(ke, eid, nome, [f"{nome} nuovo {i}" for i in range(n_nuovi)], f"{nome}b")
    ke.write_profiles(in_scheda, dry_run=False)
    return nuovi


def test_il_tetto_e_del_giro_intero_non_di_ogni_scheda(ke, store, monkeypatch):
    ""

    nuovi = _due_schede(ke, ("Persona Alfa", 30, 20), ("Persona Beta", 30, 20))
    st = _giro(ke, monkeypatch, nuovi, tetto=1000)
    assert st["saltate_per_memoria"] == 1 and st["coppie_saltate"] == 600
    assert st["detected"] == 600


def test_il_tetto_si_spende_dalla_scheda_piu_piccola(ke, store, monkeypatch):
    ""

    nuovi = _due_schede(ke, ("Persona Grande", 30, 30), ("Persona Piccola", 3, 2))
    st = _giro(ke, monkeypatch, nuovi, tetto=905)
    assert st["saltate_per_memoria"] == 1 and st["coppie_saltate"] == 900
    assert st["detected"] == 6


def test_il_tetto_viene_dal_budget_di_memoria(ke, monkeypatch):
    import sbk_resources as sr

    class B:
        job_bytes = 16 * 1024**3

    monkeypatch.setattr(sr, "budget", lambda *a, **k: B())
    assert (
        ke._tetto_conflitti()
        == int(B.job_bytes * ke.PARTE_DEL_BUDGET_AI_CONFLITTI) // ke.BYTE_PER_CONFLITTO
    )
    monkeypatch.setattr(sr, "budget", lambda *a, **k: (_ for _ in ()).throw(OSError("no")))
    assert ke._tetto_conflitti() == ke.TETTO_CONFLITTI_DI_RISERVA


def test_il_conto_dello_stadio_e_json(ke, store, monkeypatch):
    ""
    st = _giro(
        ke, monkeypatch, _fatti(ke, "person_00000z01", "Persona Zeta", ["Uno"], "z"), tetto=10
    )
    json.dumps(st)

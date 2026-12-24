""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_XS = Path(__file__).resolve().parent.parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load():
    spec = importlib.util.spec_from_file_location(
        "xs_l4_backfill_speaker_quote", _XS / "xs-l4-backfill-speaker-quote.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["xs_l4_backfill_speaker_quote"] = m
    spec.loader.exec_module(m)
    return m


def _write(p, facts, canonical="Persona Sei"):
    p.write_text(json.dumps({"entity_id": "person_X", "canonical_name": canonical, "facts": facts}))


def _idname(v):
    return {
        "attribute": "identity.name",
        "value": v,
        "source": {"source_type": "e", "source_file": "x", "record_id": "r", "extracted_at": "t"},
    }


def _fact(attr, val, **src_extra):
    src = {"source_type": "e", "source_file": "x", "record_id": "r", "extracted_at": "t"}
    src.update(src_extra)
    return {"attribute": attr, "value": val, "source": src}


def test_fills_speaker_quote_subject_aware(tmp_path):
    m = _load()

    sq = {
        ("persona sei", "relationship.nda", "aziendauno"): ("Persona Due", "quote lunga verbatim")
    }
    f = tmp_path / "person_X.json"
    _write(f, [_idname("Persona Sei"), _fact("relationship.nda", "Aziendauno")])
    touched, spk, q, _ep = m._process_file(f, sq, {}, frozenset(), dry_run=False)
    assert (touched, spk, q) == (1, 1, 1)
    src = json.loads(f.read_text())["facts"][1]["source"]
    assert src["speaker"] == "Persona Due" and src["evidence_quote"] == "quote lunga verbatim"


def test_no_speaker_quote_leak_across_subjects(tmp_path):

    m = _load()
    sq = {("persona tre", "relationship.works_with", "persona titolare"): ("Nomedue", "sua quote")}
    f = tmp_path / "person_X.json"
    _write(f, [_idname("Persona Sei"), _fact("relationship.works_with", "Persona Titolare")])
    touched, spk, q, _ep = m._process_file(f, sq, {}, frozenset(), dry_run=False)
    assert (touched, spk, q) == (0, 0, 0)
    assert "speaker" not in json.loads(f.read_text())["facts"][1]["source"]


def test_composite_name_not_a_subject(tmp_path):
    m = _load()
    assert m._is_composite_name("Persona Uno, Nomesei De Cognomesei")
    assert m._is_composite_name("Persona Quattro and Nomeotto De Cognomeotto")
    assert not m._is_composite_name("Persona Sei")

    ep = {("persona sei", "relationship.nda", "v"): ["ep_A"]}
    f = tmp_path / "g.json"
    _write(
        f,
        [_idname("Nomeuno, Persona Sei e altri"), _fact("relationship.nda", "V")],
        canonical="Nomeuno, Persona Sei e altri",
    )
    _, _, _, ep_n = m._process_file(f, {}, ep, frozenset(), dry_run=False)
    assert ep_n == 0


def test_shared_name_only_owner_gets_provenance(tmp_path):
    m = _load()

    ep = {("nomeuno cognomeuno", "relationship.nda", "v"): ["ep_A"]}
    shared = frozenset({"nomeuno cognomeuno"})

    f = tmp_path / "not_owner.json"
    _write(
        f,
        [_idname("Nomeuno Cognomeuno"), _fact("relationship.nda", "V")],
        canonical="Nomeuno Cognomedue",
    )
    _, _, _, ep_n = m._process_file(f, {}, ep, shared, dry_run=False)
    assert ep_n == 0

    f2 = tmp_path / "owner.json"
    _write(
        f2,
        [_idname("Nomeuno Cognomeuno"), _fact("relationship.nda", "V")],
        canonical="Nomeuno Cognomeuno",
    )
    _, _, _, ep_n2 = m._process_file(f2, {}, ep, shared, dry_run=False)
    assert ep_n2 == 1


def test_episode_ids_merge_dedup_idempotent(tmp_path):
    m = _load()
    ep = {("persona sei", "relationship.nda", "v"): ["ep_A", "ep_B"]}
    f = tmp_path / "person_X.json"
    _write(f, [_idname("Persona Sei"), _fact("relationship.nda", "V")])
    f_facts = json.loads(f.read_text())["facts"]
    f_facts[1]["episode_ids"] = ["ep_B"]
    f.write_text(
        json.dumps({"entity_id": "person_X", "canonical_name": "Persona Sei", "facts": f_facts})
    )
    _, _, _, ep_n = m._process_file(f, {}, ep, frozenset(), dry_run=False)
    assert ep_n == 1
    assert json.loads(f.read_text())["facts"][1]["episode_ids"] == ["ep_A", "ep_B"]
    _, _, _, ep2 = m._process_file(f, {}, ep, frozenset(), dry_run=False)
    assert ep2 == 0


def test_does_not_overwrite_existing(tmp_path):
    m = _load()
    sq = {("persona sei", "relationship.x", "v"): ("NewSpk", "newq")}
    f = tmp_path / "person_X.json"
    _write(f, [_idname("Persona Sei"), _fact("relationship.x", "V", speaker="OldSpk")])
    _, spk, q, _ = m._process_file(f, sq, {}, frozenset(), dry_run=False)
    assert spk == 0 and q == 1
    assert json.loads(f.read_text())["facts"][1]["source"]["speaker"] == "OldSpk"


def test_dry_run_no_write(tmp_path):
    m = _load()
    sq = {("persona sei", "relationship.x", "v"): ("Spk", "q")}
    f = tmp_path / "person_X.json"
    _write(f, [_idname("Persona Sei"), _fact("relationship.x", "V")])
    before = f.read_text()
    touched, _, _, _ = m._process_file(f, sq, {}, frozenset(), dry_run=True)
    assert touched == 1
    assert f.read_text() == before


def test_noise_speaker_detection():
    m = _load()
    for s in [
        "Context",
        "Multiple participants",
        "Multiple",
        "System",
        "team",
        "speaker 3",
        "Persona_2",
        "unknown",
        "",
    ]:
        assert m._is_noise_speaker(s), f"{s} dovrebbe essere rumore"
    for s in ["Persona Due", "Persona Cinque"]:
        assert not m._is_noise_speaker(s)


def test_composite_canonical_owns_nothing(tmp_path):


    m = _load()
    ep = {("nomesette", "relationship.nda", "v"): ["ep_A"]}
    f = tmp_path / "grp.json"
    _write(
        f,
        [_idname("Nomesette De Cognomesette"), _fact("relationship.nda", "V")],
        canonical="Nomesette, Persona Titolare",
    )
    _, _, _, ep_n = m._process_file(f, {}, ep, frozenset(), dry_run=False)
    assert ep_n == 0


def test_aggregate_noise_speakers():
    m = _load()
    for s in [
        "Group chat participants",
        "Both participants",
        "Team Aziendauno",
        "Multiple parties",
        "Nomeuno Cognomeuno (Speaker 3)",
        "Various speakers",
    ]:
        assert m._is_noise_speaker(s), f"{s} dovrebbe essere rumore aggregato"
    for s in ["Persona Uno", "Persona Titolare"]:
        assert not m._is_noise_speaker(s)


def test_impegno_con_a_chi_ha_la_stessa_chiave_della_scheda(tmp_path, monkeypatch):
    ""

    import pyarrow as pa
    import pyarrow.parquet as pq

    m = _load()
    deep = tmp_path / "deep-facts.parquet"
    righe = {
        "subject": ["Persona Sei", "Persona Sei"],
        "predicate": ["promette", "firma"],
        "object": ["il preventivo", "il contratto"],
        "context": ["citazione uno", "citazione due"],
        "source_type": ["email", "email"],
        "source_id": ["m1", "m2"],
        "category": ["commitment", "deal"],
        "subcategory": ["delivery_commitment", ""],
        "counterparty": ["Persona Due", "Persona Due"],
    }
    pq.write_table(pa.table(righe), deep)
    monkeypatch.setattr(m, "DEEP_PARQUET", deep)
    monkeypatch.setattr(m, "REL_PARQUET", tmp_path / "manca.parquet")
    sq, _ep = m.build_provenance_map(valid_episodes=set())
    chiavi = {k[2] for k in sq if k[0] == "persona sei"}
    assert "promette: il preventivo" in chiavi
    assert not any("with persona due" in k and k.startswith("promette") for k in chiavi)
    assert any(k.startswith("firma: il contratto (with persona due") for k in chiavi)

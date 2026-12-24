""













from __future__ import annotations

import sys
from pathlib import Path

import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import knowledge_schema as ks  # noqa: E402  (preloaded by conftest)

try:
    import xs_l2_knowledge_extract as xke  # noqa: E402  (preloaded by conftest)
except Exception:  # pragma: no cover - if conftest did not load it
    xke = None





def _mk_fact(
    value="Nomeuno",
    attribute="identity.name",
    confidence=0.8,
    source_type="email",
    source_file="a.parquet",
    record_id="r1",
    valid_from="2024-01-01T00:00:00+00:00",
    entity_id="person_test",
):
    return ks.Fact(
        fact_id=ks.generate_fact_id(),
        entity_id=entity_id,
        entity_type="person",
        attribute=attribute,
        value=value,
        confidence=confidence,
        valid_from=valid_from,
        valid_to=None,
        created_at="2024-01-01T00:00:00+00:00",
        expired_at=None,
        source=ks.FactSource(
            source_type=source_type,
            source_file=source_file,
            record_id=record_id,
            extracted_at="2024-01-01T00:00:00+00:00",
        ),
    )





def test_fact_observation_dataclass_exists():
    ""
    assert hasattr(ks, "FactObservation")
    obs = ks.FactObservation(
        source_file="a.parquet",
        record_id="r1",
        source_type="email",
        valid_from="2024-01-01T00:00:00+00:00",
        extracted_at="2024-01-01T00:00:00+00:00",
        confidence=0.8,
    )
    assert obs.record_id == "r1"
    assert obs.confidence_curve == []


def test_fact_has_observations_field_default_empty():
    ""
    f = _mk_fact()
    assert hasattr(f, "observations")
    assert f.observations == []


def test_fact_observation_roundtrip():
    ""
    f = _mk_fact()
    f.observations = [
        ks.FactObservation("a.parquet", "r1", "email", "2024-01-01", "2024-01-01", 0.8),
        ks.FactObservation("b.parquet", "r2", "slack", "2024-02-01", "2024-02-01", 0.7),
        ks.FactObservation("c.parquet", "r3", "plaud", "2024-03-01", "2024-03-01", 0.6),
    ]
    d = ks.fact_to_dict(f)
    assert "observations" in d
    assert len(d["observations"]) == 3
    f2 = ks.dict_to_fact(d)
    assert len(f2.observations) == 3
    assert {o.record_id for o in f2.observations} == {"r1", "r2", "r3"}
    assert {o.source_type for o in f2.observations} == {"email", "slack", "plaud"}


def test_legacy_fact_dict_reads_with_empty_observations():
    ""
    f = _mk_fact()
    d = ks.fact_to_dict(f)
    d.pop("observations", None)
    f2 = ks.dict_to_fact(d)
    assert f2.observations == []

    assert f2.fact_id == f.fact_id
    assert f2.value == f.value
    assert f2.source.record_id == f.source.record_id


def test_serializer_no_field_loss_nn3():
    ""
    f = _mk_fact()
    f.observations = [
        ks.FactObservation("a.parquet", "r1", "email", "2024-01-01", "2024-01-01", 0.8),
    ]
    prof = ks.EntityProfile(
        entity_id="person_test",
        entity_type="person",
        canonical_name="Nomeuno",
        facts=[f],
    )
    d = ks.profile_to_dict(prof)
    prof2 = ks.dict_to_profile(d)
    assert len(prof2.facts) == 1
    assert len(prof2.facts[0].observations) == 1
    assert prof2.facts[0].observations[0].record_id == "r1"





@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_reconcile_populates_observations_union():
    ""
    facts = [
        _mk_fact(source_type="email", source_file="a.parquet", record_id="r1", confidence=0.8),
        _mk_fact(source_type="slack", source_file="b.parquet", record_id="r2", confidence=0.7),
        _mk_fact(source_type="plaud", source_file="c.parquet", record_id="r3", confidence=0.6),
    ]
    out = xke.reconcile(facts)
    assert len(out) == 1
    survivor = out[0]

    keys = {(o.source_file, o.record_id) for o in survivor.observations}
    assert keys == {("a.parquet", "r1"), ("b.parquet", "r2"), ("c.parquet", "r3")}





@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_require_anchor_columns_raises_on_missing():
    ""
    import pandas as pd

    broken = pd.DataFrame({"subject": ["A"], "predicate": ["works_with"], "object": ["B"]})
    with pytest.raises(RuntimeError, match="GATE 0b"):
        xke._require_anchor_columns(broken, "relationship-facts.parquet")


@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_require_anchor_columns_passes_when_present():
    ""
    import pandas as pd

    ok = pd.DataFrame({"fact_id": ["f1"], "source_date": ["2024-01-01"], "subject": ["A"]})
    xke._require_anchor_columns(ok, "relationship-facts.parquet")


@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_extract_relationship_aborts_on_broken_parquet(tmp_path, monkeypatch):
    ""
    import pandas as pd

    import sbk_config

    broken = pd.DataFrame(
        {
            "source_type": ["email"],
            "source_id": ["s1"],
            "fact_type": ["works_with"],
            "subject": ["Anomekb"],
            "predicate": ["works_with"],
            "object": ["Nomedue"],
            "context": [""],
            "confidence": ["0.8"],
            "speaker": [""],
        }
    )
    p = tmp_path / "relationship-facts.parquet"
    broken.to_parquet(p, index=False)
    monkeypatch.setattr(sbk_config, "RELATIONSHIP_FACTS_FILE", p)
    with pytest.raises(RuntimeError, match="GATE 0b"):
        xke.extract_from_relationship_facts()


@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_reconcile_empty_recordid_not_collapsed():
    ""
    facts = [
        _mk_fact(source_type="email", source_file="a.parquet", record_id="", confidence=0.8),
        _mk_fact(source_type="slack", source_file="b.parquet", record_id="", confidence=0.7),
    ]
    out = xke.reconcile(facts)
    assert len(out) == 1
    survivor = out[0]

    files = {o.source_file for o in survivor.observations}
    assert files == {"a.parquet", "b.parquet"}





@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_score_multi_source_beats_single():
    ""
    single = _mk_fact(confidence=0.5)
    multi = _mk_fact(confidence=0.5)
    multi.observations = [
        ks.FactObservation("a.parquet", "r1", "email", "2024-01-01", "2024-01-01", 0.5),
        ks.FactObservation("b.parquet", "r2", "slack", "2024-01-01", "2024-01-01", 0.5),
        ks.FactObservation("c.parquet", "r3", "plaud", "2024-01-01", "2024-01-01", 0.5),
    ]
    xke.score([single, multi])
    assert multi.confidence > single.confidence


@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_score_empty_recordid_not_corroboration():
    ""

    f = _mk_fact(confidence=0.5, attribute="employment.current_role", value="CEO")
    f.observations = [
        ks.FactObservation("a.parquet", "", "email", "2024-01-01", "2024-01-01", 0.5),
        ks.FactObservation("b.parquet", "", "slack", "2024-01-01", "2024-01-01", 0.5),
    ]
    assert xke._n_independent_sources(f) == 1


@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_score_identity_name_counts_distinct_source_file():
    ""



    f = _mk_fact(confidence=0.5, attribute="identity.name", value="Nomeuno")
    f.observations = [
        ks.FactObservation("deep.parquet", f"r{i}", "deep_facts", "2024-01-01", "2024-01-01", 0.5)
        for i in range(5)
    ]
    assert xke._n_independent_sources(f) == 1

    f.observations.append(
        ks.FactObservation(
            "rel.parquet", "x1", "relationship_facts", "2024-01-01", "2024-01-01", 0.5
        )
    )
    assert xke._n_independent_sources(f) == 2








def _same_logical_facts():
    ""












    return [
        xke._make_fact(
            "person_idem",
            "person",
            "identity.name",
            "Nomeuno",
            "email",
            "l3/nlp/deep-facts.parquet",
            record_id="rec_A",
        ),
        xke._make_fact(
            "person_idem",
            "person",
            "employment.current_role",
            "CEO",
            "email",
            "l3/nlp/deep-facts.parquet",
            record_id="rec_B",
        ),
    ]


@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_write_path_idempotent_no_regrowth(tmp_path, monkeypatch):
    ""
    import json

    ent_dir = tmp_path / "entities"
    fact_dir = tmp_path / "facts"
    monkeypatch.setattr(xke, "KNOWLEDGE_ENTITIES_DIR", ent_dir)
    monkeypatch.setattr(xke, "KNOWLEDGE_FACTS_DIR", fact_dir)


    xke.write_profiles(xke.reconcile(_same_logical_facts()))
    prof_path = ent_dir / "person" / "person_idem.json"
    n1 = len(json.loads(prof_path.read_text())["facts"])


    xke.write_profiles(xke.reconcile(_same_logical_facts()))
    n2 = len(json.loads(prof_path.read_text())["facts"])

    assert n2 == n1, f"cross-run regrowth: {n1} → {n2} facts (write-path not idempotent)"


@pytest.mark.skipif(xke is None, reason="xs_l2_knowledge_extract not loaded")
def test_write_path_merges_legacy_uuid_by_natural_key(tmp_path, monkeypatch):
    ""



















    import json

    ent_dir = tmp_path / "entities"
    fact_dir = tmp_path / "facts"
    monkeypatch.setattr(xke, "KNOWLEDGE_ENTITIES_DIR", ent_dir)
    monkeypatch.setattr(xke, "KNOWLEDGE_FACTS_DIR", fact_dir)


    (ent_dir / "person").mkdir(parents=True)
    legacy = _mk_fact(
        value="Nomeuno",
        attribute="identity.name",
        source_file="l3/nlp/deep-facts.parquet",
        record_id="rec_A",
        entity_id="person_idem",
    )
    legacy.fact_id = ks.generate_fact_id()
    legacy.observations = [
        ks.FactObservation(
            "l3/nlp/deep-facts.parquet", "rec_A", "email", "2024-01-01", "2024-01-01", 0.8
        )
    ]
    prof = ks.EntityProfile("person_idem", "person", "Nomeuno", facts=[legacy])
    prof_path = ent_dir / "person" / "person_idem.json"
    prof_path.write_text(json.dumps(ks.profile_to_dict(prof)))


    new_fact = xke._make_fact(
        "person_idem",
        "person",
        "identity.name",
        "Nomeuno",
        "email",
        "l3/nlp/deep-facts.parquet",
        record_id="rec_A",
    )

    assert new_fact.fact_id != legacy.fact_id


    assert new_fact.fact_id != ks.deterministic_fact_id("person_idem", "identity.name", "Nomeuno")
    xke.write_profiles([new_fact])

    facts = json.loads(prof_path.read_text())["facts"]

    nomeuno = [
        f for f in facts if f.get("attribute") == "identity.name" and f.get("value") == "Nomeuno"
    ]
    assert len(nomeuno) == 1, (
        f"regrowth: {len(nomeuno)} copies of identity.name=Nomeuno (expected 1)"
    )

    assert nomeuno[0]["fact_id"] == legacy.fact_id, (
        "the A.4 merge did not keep the existing fact_id: it is the net that makes "
        "path A safe on the in-place run"
    )

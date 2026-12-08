""














from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_TOOL = _REPO / "tools" / "cross-source" / "xs-l4-compact-observations.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("xs_l4_compact", _TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l4_compact"] = mod
    spec.loader.exec_module(mod)
    return mod




compact = _load_tool()





def make_fact(
    *,
    fact_id: str,
    entity_id: str,
    attribute: str,
    value,
    source_file: str,
    record_id: str,
    source_type: str = "email",
    confidence: float = 0.8,
    valid_from: str | None = "2024-01-01T00:00:00+00:00",
    created_at: str = "2026-01-01T00:00:00+00:00",
    observations: list | None = None,
    merged_fact_ids: list | None = None,
) -> dict:
    d = {
        "fact_id": fact_id,
        "entity_id": entity_id,
        "entity_type": "person",
        "attribute": attribute,
        "value": value,
        "confidence": confidence,
        "valid_from": valid_from,
        "valid_to": None,
        "created_at": created_at,
        "expired_at": None,
        "source": {
            "source_type": source_type,
            "source_file": source_file,
            "record_id": record_id,
            "extracted_at": created_at,
        },
        "superseded_by": None,
    }
    if observations is not None:
        d["observations"] = observations
    if merged_fact_ids is not None:
        d["merged_fact_ids"] = merged_fact_ids
    return d


def _survivors(new_facts: list[dict]) -> dict[str, dict]:
    return {f["fact_id"]: f for f in new_facts}





def test_type_a_collapse_same_five_tuple():
    eid = "person_aaa"
    facts = [
        make_fact(
            fact_id="f1",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
            confidence=0.70,
            created_at="2026-01-01T00:00:00+00:00",
        ),
        make_fact(
            fact_id="f2",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
            confidence=0.66,
            created_at="2026-02-01T00:00:00+00:00",
        ),
        make_fact(
            fact_id="f3",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
            confidence=0.68,
            created_at="2026-03-01T00:00:00+00:00",
        ),
    ]
    res = compact.compact_entity(eid, facts)
    assert len(res.new_facts) == 1
    surv = res.new_facts[0]

    assert surv["fact_id"] == "f1"

    assert len(surv["observations"]) == 1
    assert sorted(surv["observations"][0]["confidence_curve"]) == [0.66, 0.68, 0.70]

    assert sorted(surv["merged_fact_ids"]) == ["f2", "f3"]
    assert res.stats.typeA_collapsed == 2
    assert res.stats.typeB_observations == 0

    mapping = {r["old_fact_id"]: r["surviving_fact_id"] for r in res.sidecar}
    assert mapping == {"f2": "f1", "f3": "f1"}





def test_type_b_distinct_records_preserved():
    eid = "person_bbb"
    facts = [
        make_fact(
            fact_id="f1",
            entity_id=eid,
            attribute="relationship.works_with",
            value="Nomea",
            source_file="email.parquet",
            record_id="E1",
            source_type="email",
            confidence=0.80,
        ),
        make_fact(
            fact_id="f2",
            entity_id=eid,
            attribute="relationship.works_with",
            value="Nomea",
            source_file="tactiq.parquet",
            record_id="T9",
            source_type="plaud",
            confidence=0.55,
        ),
    ]
    res = compact.compact_entity(eid, facts)
    assert len(res.new_facts) == 1
    surv = res.new_facts[0]
    obs_keys = {(o["source_file"], o["record_id"]) for o in surv["observations"]}
    assert obs_keys == {("email.parquet", "E1"), ("tactiq.parquet", "T9")}
    assert res.stats.typeB_observations == 2

    assert surv["source"]["source_file"] == "email.parquet"
    assert surv["confidence"] == 0.80





def test_cross_value_never_merged():
    eid = "person_ccc"
    facts = [
        make_fact(
            fact_id="f1",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
        ),
        make_fact(
            fact_id="f2",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendac",
            source_file="sf.parquet",
            record_id="R2",
        ),
    ]
    res = compact.compact_entity(eid, facts)
    vals = {f["value"] for f in res.new_facts}
    assert vals == {"Aziendaa", "Aziendac"}
    assert len(res.new_facts) == 2


def test_cross_entity_facts_compact_within_own_entity():
    ""


    facts = [
        make_fact(
            fact_id="f1",
            entity_id="person_OTHER",
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
        ),
        make_fact(
            fact_id="f2",
            entity_id="person_OTHER",
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf2.parquet",
            record_id="R2",
        ),
        make_fact(
            fact_id="f3",
            entity_id="person_ccc",
            attribute="crm.company",
            value="Aziendab",
            source_file="sf.parquet",
            record_id="R3",
        ),
    ]
    res = compact.compact_entity("person_ccc", facts)
    out = res.new_facts

    by_eid = {}
    for f in out:
        by_eid.setdefault(f["entity_id"], []).append(f)
    assert len(by_eid["person_OTHER"]) == 1
    assert len(by_eid["person_OTHER"][0].get("observations", [])) == 2
    assert len(by_eid["person_ccc"]) == 1





def test_empty_record_id_passthrough():
    eid = "person_ddd"

    facts = [
        make_fact(
            fact_id="f1",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="",
        ),
        make_fact(
            fact_id="f2",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="",
        ),
    ]
    res = compact.compact_entity(eid, facts)
    assert len(res.new_facts) == 2
    assert res.changed is False
    assert res.stats.passthrough_empty_rid == 2

    for f in res.new_facts:
        assert "observations" not in f or f["observations"] == []





def _norm(facts: list[dict]) -> str:
    return json.dumps(sorted(facts, key=lambda x: x["fact_id"]), sort_keys=True, default=str)


def test_idempotent_double_run():
    eid = "person_eee"
    facts = [

        make_fact(
            fact_id="a1",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
            confidence=0.70,
            created_at="2026-01-01T00:00:00+00:00",
        ),
        make_fact(
            fact_id="a2",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
            confidence=0.66,
            created_at="2026-02-01T00:00:00+00:00",
        ),

        make_fact(
            fact_id="b1",
            entity_id=eid,
            attribute="relationship.works_with",
            value="Nomea",
            source_file="email.parquet",
            record_id="E1",
            confidence=0.80,
        ),
        make_fact(
            fact_id="b2",
            entity_id=eid,
            attribute="relationship.works_with",
            value="Nomea",
            source_file="tactiq.parquet",
            record_id="T9",
            confidence=0.55,
        ),

        make_fact(
            fact_id="c1",
            entity_id=eid,
            attribute="identity.name",
            value="Nomeb",
            source_file="x.parquet",
            record_id="",
        ),
    ]
    r1 = compact.compact_entity(eid, facts)
    assert r1.changed is True
    r2 = compact.compact_entity(eid, r1.new_facts)
    assert r2.changed is False
    assert _norm(r1.new_facts) == _norm(r2.new_facts)

    assert r2.sidecar == []





def test_merged_fact_ids_preserved_on_rerun():
    eid = "person_fff"
    facts = [
        make_fact(
            fact_id="f1",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
            confidence=0.70,
            created_at="2026-01-01T00:00:00+00:00",
        ),
        make_fact(
            fact_id="f2",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
            confidence=0.66,
            created_at="2026-02-01T00:00:00+00:00",
        ),
    ]
    r1 = compact.compact_entity(eid, facts)
    surv = _survivors(r1.new_facts)["f1"]
    assert surv["merged_fact_ids"] == ["f2"]

    r2 = compact.compact_entity(eid, r1.new_facts)
    surv2 = _survivors(r2.new_facts)["f1"]
    assert surv2["merged_fact_ids"] == ["f2"]
    assert r2.sidecar == []





def test_singleton_anchored_unchanged():
    eid = "person_ggg"
    facts = [
        make_fact(
            fact_id="f1",
            entity_id=eid,
            attribute="crm.company",
            value="Aziendaa",
            source_file="sf.parquet",
            record_id="R1",
        ),
    ]
    res = compact.compact_entity(eid, facts)
    assert res.changed is False
    assert res.new_facts[0] == facts[0]
    assert "observations" not in res.new_facts[0]





def _write_profile(path: Path, entity_id: str, facts: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "entity_id": entity_id,
                "entity_type": "person",
                "canonical_name": entity_id,
                "facts": facts,
                "created_at": "2026-01-01T00:00:00+00:00",
                "created_by": "test",
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_process_file_skips_megaorg(tmp_path):
    eid = next(iter(compact.MEGA_ORG_PLACEHOLDER_IDS))
    p = tmp_path / "person" / f"{eid}.json"
    _write_profile(
        p,
        eid,
        [
            make_fact(
                fact_id="f1",
                entity_id=eid,
                attribute="crm.company",
                value="Aziendaa",
                source_file="sf.parquet",
                record_id="R1",
            ),
            make_fact(
                fact_id="f2",
                entity_id=eid,
                attribute="crm.company",
                value="Aziendaa",
                source_file="sf.parquet",
                record_id="R1",
            ),
        ],
    )
    before = p.read_text()
    res = compact.process_file(p, set(compact.MEGA_ORG_PLACEHOLDER_IDS), apply=True, want_samples=0)
    assert res is None
    assert p.read_text() == before


def test_process_file_dry_run_no_write(tmp_path):
    eid = "person_hhh"
    p = tmp_path / "person" / f"{eid}.json"
    _write_profile(
        p,
        eid,
        [
            make_fact(
                fact_id="f1",
                entity_id=eid,
                attribute="crm.company",
                value="Aziendaa",
                source_file="sf.parquet",
                record_id="R1",
                confidence=0.70,
                created_at="2026-01-01T00:00:00+00:00",
            ),
            make_fact(
                fact_id="f2",
                entity_id=eid,
                attribute="crm.company",
                value="Aziendaa",
                source_file="sf.parquet",
                record_id="R1",
                confidence=0.66,
                created_at="2026-02-01T00:00:00+00:00",
            ),
        ],
    )
    before = p.read_text()
    res = compact.process_file(p, set(), apply=False, want_samples=0)
    assert res.changed is True
    assert p.read_text() == before


def test_process_file_apply_writes_and_preserves_extra_keys(tmp_path):
    eid = "person_iii"
    p = tmp_path / "person" / f"{eid}.json"
    _write_profile(
        p,
        eid,
        [
            make_fact(
                fact_id="f1",
                entity_id=eid,
                attribute="crm.company",
                value="Aziendaa",
                source_file="sf.parquet",
                record_id="R1",
                confidence=0.70,
                created_at="2026-01-01T00:00:00+00:00",
            ),
            make_fact(
                fact_id="f2",
                entity_id=eid,
                attribute="crm.company",
                value="Aziendaa",
                source_file="sf.parquet",
                record_id="R1",
                confidence=0.66,
                created_at="2026-02-01T00:00:00+00:00",
            ),
        ],
    )
    res = compact.process_file(p, set(), apply=True, want_samples=0)
    assert res.changed is True
    written = json.loads(p.read_text())

    assert written["created_by"] == "test"

    assert len(written["facts"]) == 1
    assert written["facts"][0]["fact_id"] == "f1"
    assert written["facts"][0]["merged_fact_ids"] == ["f2"]


    before = p.read_text()
    res2 = compact.process_file(p, set(), apply=True, want_samples=0)
    assert res2.changed is False
    assert p.read_text() == before

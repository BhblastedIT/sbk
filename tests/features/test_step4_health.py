""






from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path



_TOOL = Path(__file__).resolve().parents[2] / "tools" / "cross-source" / "xs-l4-store-health.py"
_spec = importlib.util.spec_from_file_location("xs_l4_store_health", _TOOL)
health = importlib.util.module_from_spec(_spec)
sys.modules["xs_l4_store_health"] = health
_spec.loader.exec_module(health)





def _fact(
    entity_id,
    attr,
    value,
    *,
    source_file="f.parquet",
    record_id="r1",
    source_type="email",
    created_at="2026-04-01T00:00:00+00:00",
    observations=None,
):
    return {
        "fact_id": f"{entity_id}-{attr}-{value}-{record_id}",
        "entity_id": entity_id,
        "entity_type": "person",
        "attribute": attr,
        "value": value,
        "confidence": 0.5,
        "valid_from": None,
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
        **({"observations": observations} if observations else {}),
    }


def _write_entity(dir_path: Path, entity_id, facts, *, name="", entity_type="person"):
    dir_path.mkdir(parents=True, exist_ok=True)
    doc = {
        "entity_id": entity_id,
        "entity_type": entity_type,
        "canonical_name": name or entity_id,
        "facts": facts,
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
        "version": 1,
    }
    (dir_path / f"{entity_id}.json").write_text(json.dumps(doc), encoding="utf-8")


def _store(tmp_path: Path) -> Path:
    return tmp_path / "entities"





def test_norm_value_matches_reconcile_convention():
    assert health.norm_value("  Hello ") == "hello"
    assert health.norm_value(None) == ""
    assert health.norm_value(123) == "123"





def test_five_tuple_duplicates_counted(tmp_path):
    store = _store(tmp_path)
    person = store / "person"

    facts = [
        _fact("person_a", "role", "ceo", record_id="rid1"),
        _fact("person_a", "role", "ceo", record_id="rid1"),
        _fact("person_a", "role", "ceo", record_id="rid1"),

        _fact("person_a", "role", "ceo", record_id="rid2"),
    ]
    _write_entity(person, "person_a", facts)

    snap = health.build_snapshot(store, workers=1)
    assert snap["dup_five_tuple"]["groups_gt1"] == 1
    assert snap["dup_five_tuple"]["redundant_rows"] == 2


def test_empty_recordid_never_grouped_in_five_tuple(tmp_path):
    store = _store(tmp_path)
    person = store / "person"

    facts = [
        _fact("person_b", "role", "cto", record_id=""),
        _fact("person_b", "role", "cto", record_id=""),
        _fact("person_b", "role", "cto", record_id=""),
    ]
    _write_entity(person, "person_b", facts)

    snap = health.build_snapshot(store, workers=1)
    assert snap["dup_five_tuple"]["groups_gt1"] == 0
    assert snap["dup_five_tuple"]["redundant_rows"] == 0

    assert snap["redundancy_three_tuple"]["redundant_rows"] == 2





def test_deanchored_pct_global_and_by_source_type(tmp_path):
    store = _store(tmp_path)
    person = store / "person"
    facts = [
        _fact("person_c", "a", "1", record_id="", source_type="email"),
        _fact("person_c", "b", "2", record_id="x", source_type="email"),
        _fact("person_c", "c", "3", record_id="", source_type="slack"),
        _fact("person_c", "d", "4", record_id="y", source_type="slack"),
    ]
    _write_entity(person, "person_c", facts)

    snap = health.build_snapshot(store, workers=1)
    assert snap["deanchored"]["empty_recordid"] == 2
    assert snap["deanchored"]["empty_recordid_pct"] == 50.0
    bst = snap["deanchored"]["by_source_type"]
    assert bst["email"]["empty_recordid"] == 1
    assert bst["email"]["empty_recordid_pct"] == 50.0
    assert bst["slack"]["empty_recordid"] == 1





def test_dual_homed_count(tmp_path):
    store = _store(tmp_path)
    person = store / "person"
    org = store / "organization"

    _write_entity(person, "person_shared", [_fact("person_shared", "a", "1")])
    _write_entity(
        org, "person_shared", [_fact("person_shared", "a", "1")], entity_type="organization"
    )
    _write_entity(person, "person_only", [_fact("person_only", "a", "1")])
    _write_entity(org, "org_only", [_fact("org_only", "a", "1")], entity_type="organization")

    snap = health.build_snapshot(store, workers=1)
    assert snap["dual_homed"]["count"] == 1
    assert snap["dual_homed"]["entities"] == ["person_shared.json"]





def test_three_tuple_redundancy_and_copies(tmp_path):
    store = _store(tmp_path)
    person = store / "person"

    facts = [_fact("person_d", "role", "ceo", record_id=f"r{i}") for i in range(4)]

    facts.append(_fact("person_d", "city", "cittauno", record_id="rc"))
    _write_entity(person, "person_d", facts)

    snap = health.build_snapshot(store, workers=1)
    assert snap["redundancy_three_tuple"]["redundant_rows"] == 3
    cpg = snap["copies_per_group"]
    assert cpg["max"] == 4
    assert cpg["n_groups"] == 2





def test_observations_populated_pct(tmp_path):
    store = _store(tmp_path)
    person = store / "person"
    facts = [
        _fact("person_e", "a", "1", observations=[{"source_file": "f", "record_id": "r"}]),
        _fact("person_e", "b", "2"),
    ]
    _write_entity(person, "person_e", facts)

    snap = health.build_snapshot(store, workers=1)
    assert snap["observations"]["populated"] == 1
    assert snap["observations"]["populated_pct"] == 50.0





def test_inventory_and_top_entities(tmp_path):
    store = _store(tmp_path)
    person = store / "person"
    _write_entity(
        person,
        "person_big",
        [_fact("person_big", f"a{i}", str(i)) for i in range(5)],
        name="AZIENDA Alfa",
    )
    _write_entity(person, "person_small", [_fact("person_small", "a", "1")], name="Someone")

    snap = health.build_snapshot(store, workers=1)
    inv = snap["inventory"]
    assert inv["n_entities"] == 2
    assert inv["n_facts"] == 6
    top = inv["top_entities_by_facts"]
    assert top[0]["entity_id"] == "person_big"
    assert top[0]["n_facts"] == 5
    assert top[0]["canonical_name"] == "AZIENDA Alfa"









def test_workers_parallel_matches_single(tmp_path):
    import subprocess

    store = _store(tmp_path)
    person = store / "person"
    for e in range(10):
        facts = [_fact(f"person_{e}", "role", "ceo", record_id=f"r{e}") for _ in range(3)]
        _write_entity(person, f"person_{e}", facts)

    def _run(workers):
        out = subprocess.run(
            [
                sys.executable,
                str(_TOOL),
                "--store",
                str(store),
                "--json",
                "--workers",
                str(workers),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)

    s1 = _run(1)
    s4 = _run(4)
    assert s1["inventory"]["n_facts"] == s4["inventory"]["n_facts"] == 30
    assert s1["dup_five_tuple"]["groups_gt1"] == s4["dup_five_tuple"]["groups_gt1"]
    assert (
        s1["redundancy_three_tuple"]["redundant_rows"]
        == s4["redundancy_three_tuple"]["redundant_rows"]
    )
    assert s1["inventory"]["n_entities"] == s4["inventory"]["n_entities"] == 10





def test_assert_clean_fails_on_five_tuple_dup(tmp_path):
    store = _store(tmp_path)
    person = store / "person"
    facts = [_fact("person_f", "role", "ceo", record_id="r1") for _ in range(2)]
    _write_entity(person, "person_f", facts)

    snap = health.build_snapshot(store, workers=1)
    ok, violations = health.assert_clean(snap, baseline=None)
    assert ok is False
    assert violations


def test_assert_clean_passes_when_no_dup(tmp_path):
    store = _store(tmp_path)
    person = store / "person"
    _write_entity(person, "person_g", [_fact("person_g", "role", "ceo", record_id="r1")])

    snap = health.build_snapshot(store, workers=1)
    ok, violations = health.assert_clean(snap, baseline=None)
    assert ok is True
    assert violations == []


def test_assert_clean_detects_growth_vs_baseline(tmp_path):
    store = _store(tmp_path)
    person = store / "person"
    org = store / "organization"
    _write_entity(person, "person_h", [_fact("person_h", "a", "1", record_id="r1")])
    _write_entity(
        org, "person_h", [_fact("person_h", "a", "1", record_id="r1")], entity_type="organization"
    )

    snap = health.build_snapshot(store, workers=1)
    baseline = {"dual_homed": {"count": 0}, "deanchored": {"empty_recordid_pct": 0.0}}
    ok, violations = health.assert_clean(snap, baseline=baseline)
    assert ok is False
    assert any("dual-homed" in v for v in violations)





def test_empty_store(tmp_path):
    store = _store(tmp_path)
    (store / "person").mkdir(parents=True)
    snap = health.build_snapshot(store, workers=1)
    assert snap["inventory"]["n_facts"] == 0
    assert snap["deanchored"]["empty_recordid_pct"] == 0.0
    assert snap["copies_per_group"]["max"] == 0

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

    for name, fn in [
        ("knowledge_schema", "knowledge_schema.py"),
        ("entity_dedup_index", "entity_dedup_index.py"),
    ]:
        if name not in sys.modules:
            s = importlib.util.spec_from_file_location(name, _XS / fn)
            m = importlib.util.module_from_spec(s)
            sys.modules[name] = m
            s.loader.exec_module(m)
    spec = importlib.util.spec_from_file_location(
        "l4_02_composite_split", _XS / "l4-02-composite-split.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["l4_02_composite_split"] = m
    spec.loader.exec_module(m)
    return m


l4 = _load()


def test_split_rewrites_entity_id_and_marks_shared(tmp_path, monkeypatch):
    monkeypatch.setattr(l4, "PERSON_DIR", tmp_path)
    monkeypatch.setattr(l4, "ARCHIVE_DIR", tmp_path / "archive")

    comp_id = "person_COMPOSITE"
    entity = {
        "entity_id": comp_id,
        "entity_type": "person",
        "canonical_name": "Nomecsx Cognomecsx, Nomecsy Cognomecsy",
        "facts": [

            {
                "entity_id": comp_id,
                "attribute": "identity.name",
                "value": "Nomecsx Cognomecsx",
                "confidence": 0.9,
            },

            {
                "entity_id": comp_id,
                "attribute": "identity.name",
                "value": "Nomecsy Cognomecsy",
                "confidence": 0.9,
            },

            {
                "entity_id": comp_id,
                "attribute": "deep.meeting.topic",
                "value": "budget Q3",
                "confidence": 0.7,
            },
        ],
    }
    p = tmp_path / f"{comp_id}.json"
    p.write_text(json.dumps(entity))


    class _Idx:
        def find_existing_entity(self, name, email=None):
            return None

    res = l4.process_composite(entity, p, _Idx(), dry_run=False)
    assert res["action"] == "split"


    all_facts = []
    for f in tmp_path.glob("person_*.json"):
        all_facts.extend(json.loads(f.read_text()).get("facts", []))


    assert all(f["entity_id"] != comp_id for f in all_facts), (
        "foreign-fact: entity_id of the composite not rewritten"
    )

    for f in tmp_path.glob("person_*.json"):
        d = json.loads(f.read_text())
        for fact in d["facts"]:
            assert fact["entity_id"] == d["entity_id"]
            assert fact.get("source_entity_id") == comp_id

    shared = [f for f in all_facts if f["attribute"] == "deep.meeting.topic"]
    assert len(shared) == 2 and all(f.get("shared") for f in shared)

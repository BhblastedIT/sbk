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
        "xs_l4_normalize_entity_id", _XS / "xs-l4-normalize-entity-id.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["xs_l4_normalize_entity_id"] = m
    spec.loader.exec_module(m)
    return m


def _write(p: Path, eid: str, facts: list[dict]) -> None:
    p.write_text(json.dumps({"entity_id": eid, "canonical_name": eid, "facts": facts}))


def test_rewrites_entity_id_and_preserves_provenance(tmp_path):
    m = _load()
    f = tmp_path / "person_X.json"
    _write(
        f,
        "person_X",
        [
            {"entity_id": "person_Y", "attribute": "crm.company", "value": "Aziendauno"},
            {"entity_id": "person_X", "attribute": "identity.name", "value": "Nomeuno"},
        ],
    )
    found, no_prov, rewritten = m._process_file(f, dry_run=False)
    assert found == 1 and no_prov == 1 and rewritten == 1
    data = json.loads(f.read_text())
    foreign = [x for x in data["facts"] if x["attribute"] == "crm.company"][0]
    assert foreign["entity_id"] == "person_X"
    assert foreign["source_entity_id"] == "person_Y"

    found2, _, _ = m._process_file(f, dry_run=False)
    assert found2 == 0


def test_dry_run_does_not_write(tmp_path):
    m = _load()
    f = tmp_path / "person_X.json"
    _write(f, "person_X", [{"entity_id": "person_Y", "attribute": "a", "value": "v"}])
    before = f.read_text()
    found, _, _ = m._process_file(f, dry_run=True)
    assert found == 1
    assert f.read_text() == before


def test_does_not_touch_existing_provenance(tmp_path):
    m = _load()
    f = tmp_path / "person_X.json"
    _write(
        f,
        "person_X",
        [{"entity_id": "person_Y", "source_entity_id": "person_Z", "attribute": "a", "value": "v"}],
    )
    found, no_prov, _ = m._process_file(f, dry_run=False)
    assert found == 1 and no_prov == 0
    data = json.loads(f.read_text())
    assert data["facts"][0]["source_entity_id"] == "person_Z"
    assert data["facts"][0]["entity_id"] == "person_X"

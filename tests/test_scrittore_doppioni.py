""






from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_XS = Path(__file__).resolve().parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load(nome: str, file: str):
    spec = importlib.util.spec_from_file_location(nome, _XS / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


xke = _load("xs_l2_knowledge_extract", "xs-l2-knowledge-extract.py")


@pytest.fixture
def store(tmp_path, monkeypatch):
    ent = tmp_path / "entities"
    monkeypatch.setattr(xke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(xke, "KNOWLEDGE_FACTS_DIR", tmp_path / "facts")
    monkeypatch.setattr(xke, "_RICLASSIFICATI", set())
    return ent


def test_i_doppioni_in_store_restano_coi_loro_legami(store):
    eid = "person_doppioni01"
    xke.write_profiles(
        [
            xke._make_fact(
                eid, "person", "identity.name", "Prova Doppioni", "email", "a.parquet", "r1"
            ),
            xke._make_fact(
                eid, "person", "relationship.meeting", "Riunione X", "email", "a.parquet", "r2"
            ),
        ],
        dry_run=False,
    )
    p = store / "person" / f"{eid}.json"
    d = json.loads(p.read_text())
    primo = next(f for f in d["facts"] if f["attribute"] == "relationship.meeting")
    primo["episode_ids"] = ["ep_a"]
    doppio = {**primo, "fact_id": "f:doppione-di-un-altro-stadio", "episode_ids": ["ep_b"],
              "source": {**primo["source"], "source_file": "altro/stadio", "record_id": "r9"}}
    d["facts"].append(doppio)
    p.write_text(json.dumps(d))

    xke.write_profiles(
        [
            xke._make_fact(
                eid, "person", "relationship.meeting", "Riunione X", "plaud", "b.parquet", "r3"
            )
        ],
        dry_run=False,
    )
    dopo = [
        f for f in json.loads(p.read_text())["facts"] if f["attribute"] == "relationship.meeting"
    ]
    ids = {f["fact_id"]: f for f in dopo}
    assert "f:doppione-di-un-altro-stadio" in ids and primo["fact_id"] in ids
    assert ids["f:doppione-di-un-altro-stadio"]["episode_ids"] == ["ep_b"]
    assert ids[primo["fact_id"]]["episode_ids"] == ["ep_a"]
    assert len(dopo) == 2

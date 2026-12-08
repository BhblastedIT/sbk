""




from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_XS = Path(__file__).resolve().parent.parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, _XS / fn)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def test_l4_01_merge_facts_rewrites_entity_id():
    l4 = _load("l4_01_email_anchor", "l4-01-email-anchor.py")
    canonical = [{"entity_id": "person_CANON", "attribute": "identity.name", "value": "Nomenfx"}]
    incoming = [{"entity_id": "person_FRAG", "attribute": "crm.company", "value": "Aziendauno"}]
    out = l4.merge_facts(canonical, incoming, canonical_id="person_CANON")
    moved = [f for f in out if f["attribute"] == "crm.company"][0]
    assert moved["entity_id"] == "person_CANON"
    assert moved["source_entity_id"] == "person_FRAG"
    assert all(f["entity_id"] == "person_CANON" for f in out)

""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_XS = Path(__file__).resolve().parent.parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load():
    spec = importlib.util.spec_from_file_location("xs_l3_router", _XS / "xs-l3-router.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["xs_l3_router"] = m
    spec.loader.exec_module(m)
    return m


def test_intent_classification_structured(monkeypatch):
    m = _load()

    monkeypatch.setattr(m.kq, "who_knows_subject", lambda s, **k: {"subject": s, "n_people": 3})
    monkeypatch.setattr(m.kq, "who_attended", lambda e: {"episode_id": e, "found": True})
    monkeypatch.setattr(m.kq, "co_participation", lambda p, **k: {"person_id": p, "n_co": 5})
    monkeypatch.setattr(m.kq, "person_episodes", lambda p, **k: {"person_id": p, "n_episodes": 2})
    monkeypatch.setattr(m.kq, "resolve_person", lambda s: "person_X" if s else None)
    monkeypatch.setattr(m, "_load_query_preprocessor", lambda: None)

    assert m.route("chi sa di Aziendauno?")["intent"] == "who_knows"
    assert m.route("chi era alla riunione ep_abc123def?")["intent"] == "who_attended"
    assert m.route("con chi mi vedo di più?")["intent"] == "co_participation"
    assert m.route("quali meeting ho avuto con Nomeuno?")["intent"] == "person_episodes"


def test_content_query_routes_semantic(monkeypatch):
    m = _load()
    monkeypatch.setattr(m, "_load_query_preprocessor", lambda: None)
    monkeypatch.setattr(m.kq, "resolve_person", lambda s: None)
    r = m.route("cosa si è detto sul fatturato del Q3?")
    assert r["route"] == "semantic" and r["intent"] == "content_search"
    assert r["hint"]["tool"] == "xs-l3-search.py"


def test_ep_id_and_subject_extraction():
    m = _load()
    assert m._extract_ep_id("chi era all'episodio ep_0000000000000001?") == "ep_0000000000000001"
    assert m._extract_ep_id("nessun episodio qui") is None
    assert m._extract_subject("chi sa di Aziendadue?").lower() == "aziendadue"
    assert (
        m._extract_subject("chi conosce il tema del deal Progettotre")
        .lower()
        .endswith("progettotre")
    )


def test_who_attended_requires_ep_id(monkeypatch):
    m = _load()
    monkeypatch.setattr(m, "_load_query_preprocessor", lambda: None)
    r = m.route("chi era alla riunione di ieri?")
    assert r["intent"] == "who_attended" and "error" in r

""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_XS = Path(__file__).resolve().parent.parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load():
    spec = importlib.util.spec_from_file_location("xs_l3_knows_query", _XS / "xs-l3-knows-query.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["xs_l3_knows_query"] = m
    spec.loader.exec_module(m)
    return m


def test_valid_date_rejects_future_and_garbage_and_null():
    m = _load()
    assert m._valid_date("2020-05-01") == "2020-05-01"
    assert m._valid_date("2049-01-01") is None
    assert (
        m._valid_date("2035-01-01") is None
    )
    assert m._valid_date(m._today()) == m._today()
    assert m._valid_date(None) is None
    assert m._valid_date("") is None
    assert m._valid_date("bad") is None


def test_who_attended_and_person_episodes_use_real_loaders(monkeypatch):
    m = _load()

    epidx = {
        "ep_1": {
            "title": "Board call",
            "subjects": ["Deal X"],
            "participants": [
                {
                    "person_id": "person_A",
                    "name": "Nomekqa",
                    "attendance": "spoke",
                    "resolved": True,
                },
                {"person_id": "person_B", "name": "", "attendance": "attended", "resolved": True},
                {"person_id": None, "name": "ghost", "attendance": "spoke", "resolved": False},
            ],
            "occurred_at": "2026-05-01",
            "ingested_at": "2026-05-01",
            "source_type": "calendar_event",
            "n_facts": 3,
        }
    }
    m._episode_index.cache_clear()
    m._load_knows.cache_clear()
    m._pid_to_name.cache_clear()
    monkeypatch.setattr(m, "_episode_index", lambda: epidx)
    monkeypatch.setattr(m, "_pid_to_name", lambda: {"person_A": "Nomekqa", "person_B": "Nomekqz"})
    monkeypatch.setattr(
        m,
        "_load_knows",
        lambda: [
            {
                "person_id": "person_A",
                "episode_id": "ep_1",
                "episode_type": "meeting",
                "access_type": "spoke",
                "occurred_at": "2026-05-01",
            },
            {
                "person_id": "person_B",
                "episode_id": "ep_1",
                "episode_type": "meeting",
                "access_type": "attended",
                "occurred_at": "2049-01-01",
            },
        ],
    )
    wa = m.who_attended("ep_1")
    assert wa["found"] and wa["n_participants"] == 2
    assert {p["name"] for p in wa["participants"]} == {"Nomekqa", "Nomekqz"}

    pe = m.person_episodes("person_B", access_type="attended")
    assert pe["n_episodes"] == 1
    assert pe["episodes"][0]["occurred_at"] is None


def test_co_participation_ranks_copresence_over_cc(monkeypatch):
    m = _load()
    epidx = {
        "ep_meet": {
            "occurred_at": "2024-01-01",
            "subjects": [],
            "participants": [],
            "title": "",
            "source_type": "calendar_event",
            "n_facts": 0,
        },
        "ep_mail": {
            "occurred_at": "2023-01-01",
            "subjects": [],
            "participants": [],
            "title": "",
            "source_type": "email",
            "n_facts": 0,
        },
    }

    knows = [
        {
            "person_id": "P",
            "episode_id": "ep_meet",
            "access_type": "attended",
            "occurred_at": "2024-01-01",
        },
        {
            "person_id": "P",
            "episode_id": "ep_mail",
            "access_type": "received",
            "occurred_at": "2023-01-01",
        },
        {
            "person_id": "Q",
            "episode_id": "ep_meet",
            "access_type": "attended",
            "occurred_at": "2024-01-01",
        },
        {
            "person_id": "R",
            "episode_id": "ep_mail",
            "access_type": "received",
            "occurred_at": "2023-01-01",
        },
    ]
    monkeypatch.setattr(m, "_episode_index", lambda: epidx)
    monkeypatch.setattr(m, "_load_knows", lambda: knows)
    monkeypatch.setattr(m, "_pid_to_name", lambda: {"P": "P", "Q": "Q", "R": "R"})
    cp = m.co_participation("P", top=5)

    assert cp["people"][0]["person_id"] == "Q"
    assert cp["people"][0]["shared_copresence"] == 1
    assert cp["people"][0]["first_together"] == "2024-01-01"
    r = next(p for p in cp["people"] if p["person_id"] == "R")
    assert r["shared_copresence"] == 0 and r["shared_total"] == 1


def test_person_episodes_keeps_null_date_under_filter(monkeypatch):
    m = _load()
    epidx = {
        "ep_ok": {
            "occurred_at": "2026-05-01",
            "subjects": [],
            "participants": [],
            "title": "",
            "source_type": "",
            "n_facts": 0,
        },
        "ep_null": {
            "occurred_at": None,
            "subjects": [],
            "participants": [],
            "title": "",
            "source_type": "",
            "n_facts": 0,
        },
        "ep_old": {
            "occurred_at": "2019-01-01",
            "subjects": [],
            "participants": [],
            "title": "",
            "source_type": "",
            "n_facts": 0,
        },
    }
    knows = [
        {
            "person_id": "P",
            "episode_id": "ep_ok",
            "access_type": "spoke",
            "occurred_at": "2026-05-01",
        },
        {"person_id": "P", "episode_id": "ep_null", "access_type": "spoke", "occurred_at": None},
        {
            "person_id": "P",
            "episode_id": "ep_old",
            "access_type": "spoke",
            "occurred_at": "2019-01-01",
        },
    ]
    monkeypatch.setattr(m, "_episode_index", lambda: epidx)
    monkeypatch.setattr(m, "_load_knows", lambda: knows)
    monkeypatch.setattr(m, "_pid_to_name", lambda: {"P": "P"})
    pe = m.person_episodes("P", after="2025-01-01")
    ids = {e["episode_id"] for e in pe["episodes"]}
    assert "ep_ok" in ids
    assert "ep_old" not in ids
    assert "ep_null" in ids
    assert pe["n_with_unknown_date"] == 1

    assert sum(pe["by_access"].values()) == pe["n_episodes"]


def test_who_knows_empty_subject_guard(monkeypatch):
    m = _load()
    monkeypatch.setattr(m, "_load_subject_index", lambda: {"deal x": ["ep_A"], "deal y": ["ep_B"]})
    monkeypatch.setattr(m, "_load_knows", lambda: [])
    monkeypatch.setattr(m, "_pid_to_name", lambda: {})
    res = m.who_knows_subject("   ")
    assert res["n_episodes"] == 0 and "error" in res


def test_group_records_flagged_and_ranked_last(monkeypatch):
    m = _load()
    monkeypatch.setattr(m, "_load_subject_index", lambda: {"deal x": ["ep_1"]})
    monkeypatch.setattr(
        m,
        "_load_knows",
        lambda: [
            {
                "person_id": "grp",
                "episode_id": "ep_1",
                "access_type": "spoke",
                "occurred_at": "2024-01-01",
            },
            {
                "person_id": "solo",
                "episode_id": "ep_1",
                "access_type": "spoke",
                "occurred_at": "2024-01-01",
            },
        ],
    )
    monkeypatch.setattr(
        m,
        "_pid_to_name",
        lambda: {"grp": "Nomeuno, Nomekqc e Nomekqd", "solo": "Nomekqb Cognomekqb"},
    )
    r = m.who_knows_subject("deal x")
    assert r["n_group_records"] == 1

    assert r["people"][0]["person_id"] == "solo" and r["people"][0]["is_group"] is False
    assert r["people"][-1]["person_id"] == "grp" and r["people"][-1]["is_group"] is True


def test_is_group_name():
    m = _load()
    for n in [
        "Persona Uno, Nomekqc De Nomekqe",
        "Nomekqg Cognomekqf / Nomekqh",
        "Nomekqi and Nomekqj",
    ]:
        assert m._is_group_name(n), n
    for n in ["Persona Uno", "Persona Titolare", ""]:
        assert not m._is_group_name(n)

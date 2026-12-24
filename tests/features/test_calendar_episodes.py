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


def test_calendar_event_is_valid_episode_source():
    es = _load("episode_schema", "episode_schema.py")
    assert es.is_episode_source("calendar_event")
    ep = es.make_episode("calendar_event", "evt-123", occurred_at="2009-01-02", title="Board call")
    assert ep.episode_type == "meeting"
    assert ep.episode_id == es.episode_id_for("calendar_event", "evt-123")
    assert ep.occurred_at == "2009-01-02"


def test_calendar_and_calendar_event_are_distinct():
    es = _load("episode_schema", "episode_schema.py")

    assert "calendar" in es.ENTITY_ANCHORED_SOURCE_TYPES
    assert not es.is_episode_source("calendar")

    assert es.is_episode_source("calendar_event")


def test_deterministic_year_bucket():
    m = _load("xs_l2_calendar_episodes", "xs-l2-calendar-episodes.py")
    assert m._year_of("2009-05-01") == "2009"
    assert m._year_of(None) == "unknown"
    assert m._year_of("bad") == "unknown"


def test_un_evento_con_la_data_sposta_l_episodio_da_unknown(tmp_path, monkeypatch):
    ""

    import json

    import pandas as pd

    m = _load("xs_l2_calendar_episodes", "xs-l2-calendar-episodes.py")
    ep_dir = tmp_path / "knowledge" / "episodes"
    persone = tmp_path / "knowledge" / "entities" / "person"
    persone.mkdir(parents=True)
    (persone / "person_0001.json").write_text(
        json.dumps(
            {
                "entity_id": "person_0001",
                "canonical_name": "Persona Uno",
                "facts": [{"attribute": "contact.email", "value": "uno@esempio.example"}],
            }
        )
    )
    cal = tmp_path / "calendars" / "prova"
    cal.mkdir(parents=True)
    pd.DataFrame(
        [
            {
                "id": "evt-1",
                "summary": "Riunione",
                "start_datetime": "2025-04-02T10:00:00",
                "organizer_email": "uno@esempio.example",
                "attendees": "",
            }
        ]
    ).to_parquet(cal / "events.parquet")
    eid = m.episode_id_for("calendar_event", "evt-1")
    vecchio = ep_dir / "unknown" / f"{eid}.json"
    vecchio.parent.mkdir(parents=True)
    vecchio.write_text(
        json.dumps({"episode_id": eid, "occurred_at": None, "participants": [], "subjects": []})
    )
    monkeypatch.setattr(m, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(m, "EPISODES_DIR", ep_dir)
    monkeypatch.setattr(m, "PERSON_DIR", persone)
    res = m.run(dry_run=False)
    file = sorted(ep_dir.glob("*/ep_*.json"))
    assert [p.parent.name for p in file] == ["2025"]
    d = json.loads(file[0].read_text())
    assert d["occurred_at"] == "2025-04-02"
    assert [p["person_id"] for p in d["participants"]] == ["person_0001"]
    assert res["created"] == 0 and res["spostati"] == 1 and res["updated"] == 1


    vecchio.write_text(
        json.dumps({"episode_id": eid, "occurred_at": None, "participants": [], "subjects": []})
    )
    secco = m.run(dry_run=True)
    assert vecchio.exists()
    res = m.run(dry_run=False)
    assert [p.parent.name for p in sorted(ep_dir.glob("*/ep_*.json"))] == ["2025"]
    assert secco.get("doppioni_tolti") == 1 and res.get("doppioni_tolti") == 1
    assert res["spostati"] == 0

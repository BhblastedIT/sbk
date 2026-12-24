""



from datetime import UTC, datetime

from tools.plaud.pl_calendar import (
    _is_excluded,
    _parse_attendees,
    _parse_dt,
    attendee_persons,
    emit_calendar_evidence,
    events_overlapping,
)
from tools.plaud.pl_types import EvidenceSource


def test_parse_dt_aware():
    dt = _parse_dt("2026-07-01T13:30:00+02:00")
    assert dt is not None and dt.tzinfo is not None
    assert _parse_dt("") is None
    assert _parse_dt("spazzatura") is None


def test_parse_attendees_json_and_string():
    j = '[{"email": "a@x-com.example", "status": "accepted"}, {"email": "B@y-com.example"}]'
    assert _parse_attendees(j) == ["a@x-com.example", "b@y-com.example"]
    assert _parse_attendees("a@x-com.example, b@y-com.example") == [
        "a@x-com.example",
        "b@y-com.example",
    ]
    assert _parse_attendees(None) == []


def test_is_excluded():
    assert _is_excluded("titolare.otto@esempio.example") is True
    assert _is_excluded("noreply@calendar-google-com.example") is True
    assert _is_excluded("marco@azienda-com.example") is False


def test_events_overlapping_time_based():
    ev = {
        "start_datetime": "2026-07-01T13:30:00+02:00",
        "end_datetime": "2026-07-01T14:00:00+02:00",
        "attendees": "[]",
    }

    rec = datetime(2026, 7, 1, 11, 32, tzinfo=UTC)
    assert len(events_overlapping([ev], rec, 20)) == 1

    far = datetime(2026, 7, 1, 15, 0, tzinfo=UTC)
    assert events_overlapping([ev], far, 20) == []


def test_attendee_persons_resolves_and_excludes():
    events = [
        {
            "attendees": '[{"email":"nomeuno@x-com.example"},{"email":"titolare.otto@esempio.example"},{"email":"ignoto@z-com.example"}]'
        }
    ]
    email_index = {
        "nomeuno@x-com.example": {"entity_id": "p1", "name": "Nomeuno De Cognomeuno"},

    }
    persons = attendee_persons(events, email_index)
    names = [p["name"] for p in persons]
    assert names == ["Nomeuno De Cognomeuno"]


def test_emit_calendar_evidence_is_pool_over_all_speakers():
    persons = [{"name": "Nomeuno De Cognomeuno", "entity_id": "p1", "email": "s@x-com.example"}]
    ev_by_spk = emit_calendar_evidence(["Speaker 1", "Speaker 2"], persons)

    assert set(ev_by_spk) == {"Speaker 1", "Speaker 2"}
    ev = ev_by_spk["Speaker 1"][0]
    assert ev.source == EvidenceSource.CALENDAR
    assert ev.claim == "e' Nomeuno De Cognomeuno"
    assert ev.entity_id == "p1"


def test_emit_calendar_evidence_empty():
    assert emit_calendar_evidence([], []) == {}
    assert emit_calendar_evidence(["Speaker 1"], []) == {}

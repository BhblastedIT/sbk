""









from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))





class TestInterruptionExitCompany:
    def test_terminated_employee(self):
        ""
        from rq_deep_analysis import analyze_interruption

        rel = {"state": "ended", "score": 5.0}
        personio = {
            "former@example.com": {
                "email": "former@example.com",
                "status": "terminated",
                "termination_date": "2025-12-01",
            }
        }
        result = analyze_interruption("former@example.com", rel, personio_index=personio)
        assert result["cause"] == "exit_company"
        assert result["confidence"] == "certain"


class TestInterruptionProject:
    def test_project_pattern(self):
        ""
        from rq_deep_analysis import analyze_interruption

        now = datetime.now(UTC)

        old_dates = [now - timedelta(days=400 - i * 20) for i in range(5)]

        burst_dates = [now - timedelta(days=100 - i * 2.5) for i in range(8)]
        dates = old_dates + burst_dates

        rel = {"state": "dormant", "score": 4.0}
        result = analyze_interruption("project@example.com", rel, interaction_dates=dates)
        assert result["cause"] == "project_ended"
        assert result["confidence"] == "high"


class TestInterruptionDecline:
    def test_gradual_decline(self):
        ""
        from rq_deep_analysis import analyze_interruption

        now = datetime.now(UTC)

        dates = [now - timedelta(days=365 - i * 3) for i in range(10)]

        dates += [now - timedelta(days=200 - i * 10) for i in range(5)]

        dates += [now - timedelta(days=100 - i * 10) for i in range(10)]

        rel = {"state": "cooling", "score": 3.0}
        result = analyze_interruption("cooling@example.com", rel, interaction_dates=dates)
        assert result["cause"] in ("natural_decline", "project_ended", "unknown")


class TestInterruptionActive:
    def test_active_no_interruption(self):
        ""
        from rq_deep_analysis import analyze_interruption

        rel = {"state": "active", "score": 7.0}
        result = analyze_interruption("active@example.com", rel)
        assert result["cause"] is None





class TestEventReactivation:
    def test_dormant_to_active(self):
        ""
        from rq_deep_analysis import detect_events

        current = {"state": "active", "score": 5.0, "breakdown": {}}
        previous = {"state": "dormant", "score": 2.0, "breakdown": {}}
        events = detect_events(current, previous)
        types = {e["type"] for e in events}
        assert "reactivation" in types


class TestEventSuddenCooling:
    def test_score_drop_30pct(self):
        ""
        from rq_deep_analysis import detect_events

        current = {"state": "cooling", "score": 3.0, "breakdown": {}}
        previous = {"state": "active", "score": 7.0, "breakdown": {}}
        events = detect_events(current, previous)
        types = {e["type"] for e in events}
        assert "sudden_cooling" in types


class TestEventTypeChange:
    def test_type_change_high_confidence(self):
        ""
        from rq_deep_analysis import detect_events

        current = {
            "state": "active",
            "score": 6.0,
            "breakdown": {},
            "relationship_type": "vendor",
            "type_confidence": "certain",
        }
        previous = {
            "state": "active",
            "score": 6.0,
            "breakdown": {},
            "relationship_type": "colleague_project",
            "type_confidence": "certain",
        }
        events = detect_events(current, previous)
        types = {e["type"] for e in events}
        assert "type_change" in types


class TestEventNoPrevious:
    def test_no_previous_no_events(self):
        ""
        from rq_deep_analysis import detect_events

        current = {"state": "active", "score": 5.0, "breakdown": {}}
        events = detect_events(current, None)
        assert events == []





class TestTimeline:
    def test_includes_first_interaction(self):
        ""
        from rq_deep_analysis import build_timeline

        rel = {"first_interaction": "2003-01-15", "state": "active"}
        timeline = build_timeline(rel)
        assert any("Prima interazione" in m["event"] for m in timeline)

    def test_includes_ended_state(self):
        ""
        from rq_deep_analysis import build_timeline

        rel = {
            "first_interaction": "2022-06-01",
            "last_interaction": "2004-12-31",
            "state": "ended",
        }
        timeline = build_timeline(rel)
        assert any("conclusa" in m["event"].lower() for m in timeline)

    def test_includes_detected_events(self):
        ""
        from rq_deep_analysis import build_timeline

        rel = {"first_interaction": "2003-01-01", "state": "active"}
        events = [
            {
                "type": "intensity_spike",
                "detail": "Intensity surged 0.3 -> 0.7",
                "significance": "medium",
                "date": "2004-06-15",
            }
        ]
        timeline = build_timeline(rel, events=events)
        assert any("Intensity surged" in m["event"] for m in timeline)





class TestEdgeCases:
    def test_empty_relationship(self):
        ""
        from rq_deep_analysis import analyze_interruption, build_timeline, detect_events

        rel = {}
        assert analyze_interruption("nobody@example.com", rel) is not None
        assert detect_events(rel, None) == []
        assert build_timeline(rel) == []

    def test_cause_label(self):
        ""
        from rq_deep_analysis import get_cause_label

        assert get_cause_label("exit_company") == "Uscita dall'azienda"
        assert get_cause_label("unknown") == "Causa non determinata"

    def test_peak_detection_small_dataset(self):
        ""
        from rq_deep_analysis import _detect_peak_period

        dates = [datetime.now(UTC) - timedelta(days=i) for i in range(3)]
        assert _detect_peak_period(dates) is None

""

from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from meeting_coaching import CHIAVE_TITOLARE, generate_coaching_notes  # noqa: E402
from meeting_engagement import (  # noqa: E402
    MeetingEngagement,
    compute_engagement,
    format_recap_email,
)
from recurring_meetings import (  # noqa: E402
    detect_recurring_series,
)




class TestEngagement:
    def test_two_speakers_balanced(self):
        segs = [
            {"speaker": "Titolare Esempio", "text": "word " * 50},
            {"speaker": "Nomeuno", "text": "word " * 50},
        ]
        result = compute_engagement(segs, meeting_id="test")
        assert isinstance(result, MeetingEngagement)
        assert result.speaker_count == 2
        assert result.balance_score > 0.8
        assert result.owner_speaking_pct > 0.4

    def test_one_speaker_dominates(self):
        segs = [
            {"speaker": "Titolare Esempio", "text": "word " * 90},
            {"speaker": "Other", "text": "word " * 10},
        ]
        result = compute_engagement(segs)
        assert result.speakers[0].speaking_pct > 0.8
        assert result.balance_score < 0.5

    def test_question_detection(self):
        segs = [
            {"speaker": "Alex", "text": "How should we approach this? What do you think?"},
            {"speaker": "Other", "text": "I think we should proceed."},
        ]
        result = compute_engagement(segs)
        alex = next(s for s in result.speakers if s.speaker == "Alex")
        assert alex.question_count >= 1
        assert alex.question_ratio > 0

    def test_italian_questions(self):
        segs = [
            {"speaker": "Alex", "text": "Come andiamo con il budget? Quando chiudiamo?"},
        ]
        result = compute_engagement(segs)
        assert result.speakers[0].question_count >= 1

    def test_empty_segments(self):
        result = compute_engagement([])
        assert result.total_words == 0
        assert result.speakers == []

    def test_turn_count(self):
        segs = [
            {"speaker": "A", "text": "First turn"},
            {"speaker": "B", "text": "Second turn"},
            {"speaker": "A", "text": "Third turn"},
            {"speaker": "B", "text": "Fourth turn"},
        ]
        result = compute_engagement(segs)
        a = next(s for s in result.speakers if s.speaker == "A")
        b = next(s for s in result.speakers if s.speaker == "B")
        assert a.turn_count == 2
        assert b.turn_count == 2

    def test_different_text_keys(self):
        segs = [{"speaker": "Alex", "transcript": "Some words here"}]
        result = compute_engagement(segs, text_key="transcript")
        assert result.total_words == 3





class TestRecapEmail:
    def test_basic_format(self):
        text = format_recap_email(
            summary="Discussed Q2 budget.",
            decisions=["Approved 2M budget", "Hired 3 engineers"],
            follow_ups=[{"task": "Send deck", "owner": "Nomeuno", "deadline": "2026-04-01"}],
            meeting_title="Budget Review",
            meeting_date="2026-03-30",
        )
        assert "Budget Review" in text
        assert "Approved 2M budget" in text
        assert "@Nomeuno" in text
        assert "2026-04-01" in text

    def test_empty_sections(self):
        text = format_recap_email(summary="Short meeting.", decisions=[], follow_ups=[])
        assert "Short meeting." in text

        assert not [r for r in text.splitlines() if r.startswith("**")], text





class TestRecurringMeetings:
    def test_detect_weekly_series(self):
        meetings = [
            {"meeting_id": f"m{i}", "title": "Team Sync", "date": f"2026-03-{1 + i * 7:02d}"}
            for i in range(5)
        ]
        series = detect_recurring_series(meetings)
        assert len(series) >= 1
        assert series[0].instance_count >= 3

    def test_different_titles_not_grouped(self):
        meetings = [
            {"meeting_id": "m1", "title": "Budget Review", "date": "2026-03-01"},
            {"meeting_id": "m2", "title": "Product Launch", "date": "2026-03-08"},
            {"meeting_id": "m3", "title": "Legal Meeting", "date": "2026-03-15"},
        ]
        series = detect_recurring_series(meetings, min_length=2)
        assert len(series) == 0

    def test_stuck_blocker_detection(self):
        meetings = [
            {
                "meeting_id": f"m{i}",
                "title": "Weekly Sync",
                "date": f"2026-03-{1 + i * 7:02d}",
                "decisions": ["Need to hire data scientist"],
            }
            for i in range(4)
        ]
        series = detect_recurring_series(meetings)
        assert len(series) >= 1
        assert len(series[0].stuck_blockers) >= 1

    def test_new_topics_detected(self):
        meetings = [
            {"meeting_id": "m1", "title": "Sync", "date": "2026-03-01", "topics": ["budget"]},
            {"meeting_id": "m2", "title": "Sync", "date": "2026-03-08", "topics": ["budget"]},
            {"meeting_id": "m3", "title": "Sync", "date": "2026-03-15", "topics": ["budget"]},
            {
                "meeting_id": "m4",
                "title": "Sync",
                "date": "2026-03-22",
                "topics": ["budget", "hiring"],
            },
        ]
        series = detect_recurring_series(meetings)
        assert len(series) >= 1
        assert "hiring" in series[0].new_topics

    def test_empty_input(self):
        assert detect_recurring_series([]) == []

    def test_frequency_detection(self):
        meetings = [
            {
                "meeting_id": f"m{i}",
                "title": "1:1 Nomeuno",
                "date": f"2026-{(i // 4) + 1:02d}-{(i % 4) * 7 + 1:02d}",
            }
            for i in range(8)
        ]
        series = detect_recurring_series(meetings)
        if series:
            assert series[0].frequency in ("weekly", "biweekly", "irregular")





class TestCoaching:
    def test_dominance_warning(self):
        notes = generate_coaching_notes(
            owner_speaking_pct=0.65,
            speakers=[
                {
                    "speaker": "Alex",
                    "speaking_pct": 0.65,
                    CHIAVE_TITOLARE: True,
                    "question_ratio": 0.1,
                },
                {"speaker": "Other", "speaking_pct": 0.35},
            ],
        )
        dominance = [n for n in notes if n.category == "dominance"]
        assert len(dominance) == 1
        assert "65%" in dominance[0].message

    def test_silent_attendee_alert(self):
        notes = generate_coaching_notes(
            owner_speaking_pct=0.40,
            speakers=[
                {
                    "speaker": "Alex",
                    "speaking_pct": 0.40,
                    CHIAVE_TITOLARE: True,
                    "question_ratio": 0.2,
                },
                {"speaker": "Nomeuno", "speaking_pct": 0.50},
                {"speaker": "Silent Person", "speaking_pct": 0.05},
            ],
        )
        silent = [n for n in notes if n.category == "silent_attendee"]
        assert len(silent) == 1
        assert "Silent Person" in silent[0].message

    def test_stuck_blocker(self):
        notes = generate_coaching_notes(stuck_blockers=["hire data scientist"])
        blockers = [n for n in notes if n.category == "stuck_blocker"]
        assert len(blockers) == 1

    def test_good_balance_praised(self):
        notes = generate_coaching_notes(
            balance_score=0.85,
            speakers=[{"speaker": "A", "speaking_pct": 0.5}, {"speaker": "B", "speaking_pct": 0.5}],
        )
        balance = [n for n in notes if n.category == "balance"]
        assert len(balance) == 1
        assert balance[0].severity == "info"

    def test_no_notes_for_perfect_meeting(self):
        notes = generate_coaching_notes(
            owner_speaking_pct=0.45,
            balance_score=0.85,
            speakers=[
                {
                    "speaker": "Alex",
                    "speaking_pct": 0.45,
                    CHIAVE_TITOLARE: True,
                    "question_ratio": 0.3,
                },
                {"speaker": "Other", "speaking_pct": 0.55},
            ],
        )
        warnings = [n for n in notes if n.severity == "warning"]
        assert len(warnings) == 0

    def test_empty_input(self):
        notes = generate_coaching_notes()
        assert isinstance(notes, list)

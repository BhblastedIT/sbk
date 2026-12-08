""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from meeting_graph import (  # noqa: E402
    MeetingSource,
    UnifiedMeeting,
    build_meeting_graph,
    compute_date_proximity,
    compute_duration_alignment,
    compute_match_score,
    compute_speaker_overlap,
    compute_title_similarity,
    meeting_graph_to_json,
)


def _src(
    source_type="tactiq", title="Team Sync", date="2009-03-15", duration_s=1800, speakers=None
):
    return MeetingSource(
        source_type=source_type,
        source_id=f"{source_type}-{date}-{title[:10]}",
        title=title,
        date=date,
        duration_s=duration_s,
        speakers=speakers or [],
    )





class TestDateProximity:
    def test_same_day(self):
        assert compute_date_proximity("2009-03-15", "2009-03-15") == 1.0

    def test_one_day_apart(self):
        assert compute_date_proximity("2009-03-15", "2009-03-16") == 0.5

    def test_far_apart(self):
        assert compute_date_proximity("2009-03-15", "2009-03-20") == 0.0





class TestTitleSimilarity:
    def test_identical(self):
        assert compute_title_similarity("Team Sync", "Team Sync") == 1.0

    def test_similar(self):
        score = compute_title_similarity("Team Sync Meeting", "Team Sync")
        assert score > 0.6

    def test_different(self):
        score = compute_title_similarity("Budget Review", "Product Launch")
        assert score < 0.4

    def test_date_stripped(self):
        score = compute_title_similarity("Sync 15/03/2009", "Sync")
        assert score > 0.7





class TestDurationAlignment:
    def test_same_duration(self):
        assert compute_duration_alignment(1800, 1800) == 1.0

    def test_close_duration(self):
        assert compute_duration_alignment(1800, 1600) >= 0.7

    def test_very_different(self):
        assert compute_duration_alignment(1800, 600) <= 0.4

    def test_unknown_neutral(self):
        assert compute_duration_alignment(0, 1800) == 0.5





class TestSpeakerOverlap:
    def test_same_speakers(self):
        assert compute_speaker_overlap(["Owner", "Nomeuno"], ["Owner", "Nomeuno"]) == 1.0

    def test_partial_overlap(self):
        score = compute_speaker_overlap(["Owner", "Nomeuno"], ["Owner", "Nomedue"])
        assert 0.3 < score < 0.7

    def test_no_overlap(self):
        assert compute_speaker_overlap(["Owner"], ["Nomedue"]) == 0.0

    def test_unknown_neutral(self):
        assert compute_speaker_overlap([], ["Owner"]) == 0.5





class TestMultiSignalMatch:
    def test_same_meeting_high_score(self):
        a = _src("tactiq", "Team Sync", "2009-03-15", 1800, ["Owner", "Nomeuno"])
        b = _src("attio", "Team Sync", "2009-03-15", 1750, ["Owner", "Nomeuno"])
        score = compute_match_score(a, b)
        assert score > 0.8

    def test_different_meeting_low_score(self):
        a = _src("tactiq", "Budget Review", "2009-03-15", 3600)
        b = _src("attio", "Product Launch", "2009-03-20", 1800)
        score = compute_match_score(a, b)
        assert score < 0.3

    def test_same_day_different_title(self):
        ""
        a = _src("tactiq", "Meeting A", "2009-03-15", 1800)
        b = _src("attio", "Meeting B", "2009-03-15", 1800)
        score = compute_match_score(a, b)


        assert score > 0.5





class TestBuildMeetingGraph:
    def test_empty_sources(self, tmp_path):
        meetings = build_meeting_graph(
            tactiq_dir=tmp_path,
            attio_dir=tmp_path,
            plaud_crossref=tmp_path / "nonexistent.json",
        )
        assert meetings == []

    def test_tactiq_only_creates_orphans(self, tmp_path):
        ""

        proc = tmp_path / "processed"
        proc.mkdir()
        df = pd.DataFrame(
            {
                "meeting_id": ["t1", "t2"],
                "title": ["Budget Review", "Team Sync"],
                "created_date": ["2009-03-15", "2009-03-16"],
                "duration_s": [1800, 3600],
                "word_count": [500, 1000],
            }
        )
        df.to_parquet(proc / "meetings.parquet")

        meetings = build_meeting_graph(
            tactiq_dir=tmp_path,
            attio_dir=tmp_path / "empty",
            plaud_crossref=tmp_path / "no.json",
        )
        assert len(meetings) == 2
        assert all(len(m.sources) == 1 for m in meetings)
        assert all("tactiq" in m.sources for m in meetings)

    def test_attio_tactiq_match(self, tmp_path):
        ""

        proc = tmp_path / "tactiq" / "processed"
        proc.mkdir(parents=True)
        pd.DataFrame(
            {
                "meeting_id": ["t1"],
                "title": ["Budget Review Q2"],
                "created_date": ["2009-03-15"],
                "duration_s": [1800],
                "word_count": [500],
            }
        ).to_parquet(proc / "meetings.parquet")


        attio_tr = tmp_path / "attio" / "transcripts"
        attio_tr.mkdir(parents=True)
        (attio_tr / "abc123.json").write_text(
            json.dumps(
                {
                    "meeting_id": "a1",
                    "meeting_title": "Budget Review Q2",
                    "meeting_date": "2009-03-15",
                    "segments": [
                        {"speaker": "Owner", "text": "word " * 100, "start": 0, "end": 1800}
                    ],
                }
            )
        )

        meetings = build_meeting_graph(
            tactiq_dir=tmp_path / "tactiq",
            attio_dir=tmp_path / "attio",
            plaud_crossref=tmp_path / "no.json",
        )

        multi = [m for m in meetings if len(m.sources) >= 2]
        assert len(multi) == 1
        assert "attio" in multi[0].sources
        assert "tactiq" in multi[0].sources





class TestSerialization:
    def test_to_json(self):
        meetings = [
            UnifiedMeeting(
                meeting_id="mtg-test",
                canonical_date="2009-03-15",
                canonical_title="Test Meeting",
                sources={"tactiq": _src()},
                match_confidence=0.95,
                attendees=["persona.n1@esempio-invalid.example"],
            )
        ]
        result = meeting_graph_to_json(meetings)
        assert result["total_meetings"] == 1
        assert result["meetings"][0]["meeting_id"] == "mtg-test"
        assert result["meetings"][0]["source_count"] == 1
        assert "generated_at" in result

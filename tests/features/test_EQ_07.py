""










import json
import tempfile
from pathlib import Path

from knowledge_schema import SOURCE_RELIABILITY, compute_confidence
from plaud_quality import (
    CHIAVE_SEGMENTI_TITOLARE,
    build_quality_index,
    compute_transcript_quality,
    get_quality_score,
    load_quality_index,
)




def _make_result(
    source_file="2024-01-01_Test_Meeting.json",
    category="clean_multi",
    named_speakers=None,
    generic_speakers=None,
    speakers_plaud=None,
    owner_segments=10,
    other_segments=8,
    uncertain_segments=2,
    avg_confidence=0.75,
    calendar_event=None,
    total_segments=20,
):
    ""
    if named_speakers is None:
        named_speakers = ["Persona Titolare", "Nomesei"]
    if generic_speakers is None:
        generic_speakers = []
    if speakers_plaud is None:
        speakers_plaud = named_speakers + generic_speakers
    return {
        "source_file": source_file,
        "title": source_file.replace(".json", ""),
        "category": category,
        "duration_min": 15.0,
        "total_segments": total_segments,
        "speakers_plaud": speakers_plaud,
        "named_speakers": named_speakers,
        "generic_speakers": generic_speakers,
        "speaker_transitions": 5,
        "calendar_match": {
            "event": calendar_event,
            "attendees": ["persona@example.com", "other@example.com"] if calendar_event else [],
            "confidence": "high" if calendar_event else None,
        },
        "speaker_map": {},
        "segments": [],
        "stats": {
            CHIAVE_SEGMENTI_TITOLARE: owner_segments,
            "other_segments": other_segments,
            "uncertain_segments": uncertain_segments,
            "avg_confidence": avg_confidence,
            "titolare_chars": owner_segments * 100,
            "other_chars": other_segments * 100,
            "uncertain_chars": uncertain_segments * 100,
            "needs_review": uncertain_segments > total_segments * 0.3,
        },
        "titolare_extract": "test text",
    }





class TestQualityScoring:
    def test_high_quality_transcript(self):
        ""
        result = _make_result(
            named_speakers=["Titolare", "Nomesei"],
            generic_speakers=[],
            avg_confidence=0.85,
            calendar_event="Call con Nomesei",
            owner_segments=10,
            other_segments=8,
            uncertain_segments=1,
            total_segments=19,
        )
        q = compute_transcript_quality(result)
        assert q.quality_score >= 0.8, f"High quality should be >= 0.8, got {q.quality_score}"
        assert q.calendar_bonus == 0.1
        assert q.speaker_score == 1.0

    def test_low_quality_transcript(self):
        ""
        result = _make_result(
            named_speakers=[],
            generic_speakers=["Speaker 1", "Speaker 2", "Speaker 3", "Speaker 4"],
            avg_confidence=0.2,
            owner_segments=2,
            other_segments=1,
            uncertain_segments=15,
            total_segments=18,
        )
        q = compute_transcript_quality(result)
        assert q.quality_score < 0.5, f"Low quality should be < 0.5, got {q.quality_score}"
        assert q.speaker_score == 0.3
        assert q.diarization_score == 0.7

    def test_monologue_quality(self):
        ""
        result = _make_result(category="monologue", avg_confidence=0.95)
        q = compute_transcript_quality(result)
        assert q.diarization_score == 1.0

    def test_no_speakers_at_all(self):
        ""
        result = _make_result(named_speakers=[], generic_speakers=[], speakers_plaud=[])
        q = compute_transcript_quality(result)
        assert q.speaker_score == 0.1

    def test_three_speakers_penalty(self):
        ""
        result = _make_result(
            speakers_plaud=["Titolare", "Person A", "Person B"],
        )
        q = compute_transcript_quality(result)
        assert q.diarization_score == 0.85

    def test_calendar_bonus_applied(self):
        ""
        without_cal = _make_result(calendar_event=None)
        with_cal = _make_result(calendar_event="Call con team")
        q_without = compute_transcript_quality(without_cal)
        q_with = compute_transcript_quality(with_cal)
        assert q_with.quality_score > q_without.quality_score
        assert q_with.calendar_bonus == 0.1
        assert q_without.calendar_bonus == 0.0

    def test_uncertain_segments_penalize(self):
        ""
        mostly_certain = _make_result(
            owner_segments=15, other_segments=3, uncertain_segments=2, total_segments=20
        )
        mostly_uncertain = _make_result(
            owner_segments=2, other_segments=1, uncertain_segments=17, total_segments=20
        )
        q_certain = compute_transcript_quality(mostly_certain)
        q_uncertain = compute_transcript_quality(mostly_uncertain)
        assert q_certain.segment_score > q_uncertain.segment_score

    def test_quality_score_clamped(self):
        ""
        q = compute_transcript_quality(_make_result())
        assert 0.1 <= q.quality_score <= 1.0





class TestQualityIndex:
    def test_build_and_load_index(self):
        ""
        with tempfile.TemporaryDirectory() as tmpdir:
            proc_dir = Path(tmpdir)

            results = [
                _make_result("transcript_a.json", avg_confidence=0.9),
                _make_result("transcript_b.json", avg_confidence=0.3),
            ]
            (proc_dir / "_full_results_v2.json").write_text(json.dumps(results))


            index = build_quality_index(proc_dir)
            assert len(index) == 2
            assert "transcript_a" in index
            assert "transcript_b" in index
            assert index["transcript_a"].quality_score > index["transcript_b"].quality_score


            loaded = load_quality_index(proc_dir)
            assert len(loaded) == 2
            assert isinstance(loaded["transcript_a"], float)

    def test_load_missing_index(self):
        ""
        with tempfile.TemporaryDirectory() as tmpdir:
            loaded = load_quality_index(Path(tmpdir))
            assert loaded == {}

    def test_get_quality_score_default(self):
        ""
        assert get_quality_score("nonexistent", {}) == 0.5

    def test_get_quality_score_known(self):
        ""
        qi = {"my_transcript": 0.82}
        assert get_quality_score("my_transcript", qi) == 0.82





class TestKnowledgeSchemaIntegration:
    def test_plaud_in_source_reliability(self):
        ""
        assert "plaud" in SOURCE_RELIABILITY
        assert 0.0 < SOURCE_RELIABILITY["plaud"] < 1.0

    def test_compute_confidence_quality_modifier(self):
        ""
        base = compute_confidence("plaud", 1, 0.0)
        modified = compute_confidence("plaud", 1, 0.0, quality_modifier=0.5)
        assert modified < base

        assert abs(modified - base * 0.5) < 0.01

    def test_compute_confidence_quality_modifier_default(self):
        ""
        base = compute_confidence("email", 1, 0.0)
        with_default = compute_confidence("email", 1, 0.0, quality_modifier=1.0)
        assert base == with_default

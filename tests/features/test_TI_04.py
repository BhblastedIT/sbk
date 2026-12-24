""

from __future__ import annotations

import json
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from enhanced_extraction import (  # noqa: E402
    EnrichedTranscript,
    compute_quality_inheritance,
    enrich_transcript_for_extraction,
    load_plaud_with_attribution,
    prepare_enriched_prompt,
)




class TestPlaudLoading:
    def test_load_processed_over_raw(self, tmp_path):
        ""
        proc = tmp_path / "processed"
        proc.mkdir()
        processed_data = [
            {
                "source_file": "test.json",
                "segments": [
                    {
                        "content": "Hello",
                        "speaker": "Alexander",
                        "confidence": 0.85,
                        "attribution": "alexander",
                    },
                ],
            }
        ]
        (proc / "_full_results_v2.json").write_text(json.dumps(processed_data))


        raw = tmp_path / "raw"
        raw.mkdir()
        (raw / "test.json").write_text(json.dumps([{"content": "Hello", "speaker": "Speaker 1"}]))

        result = load_plaud_with_attribution(tmp_path)
        assert len(result) == 1
        assert result[0]["segments"][0]["confidence"] == 0.85

    def test_fallback_to_raw(self, tmp_path):
        ""
        raw = tmp_path / "raw"
        raw.mkdir()
        (raw / "test.json").write_text(
            json.dumps([{"content": "Hello world test", "speaker": "Speaker 1"}])
        )

        result = load_plaud_with_attribution(tmp_path)
        assert len(result) == 1
        assert result[0]["segments"][0]["confidence"] == 0.5

    def test_empty_dir(self, tmp_path):
        result = load_plaud_with_attribution(tmp_path)
        assert result == []





class TestEnrichedPrompt:
    def test_basic_prompt(self):
        result = prepare_enriched_prompt(
            title="Budget Review",
            date="2009-03-15",
            transcript_text="Speaker: Let's discuss the budget.",
        )
        assert "Title: Budget Review" in result
        assert "Date: 2009-03-15" in result
        assert "Let's discuss the budget" in result

    def test_prompt_with_context(self):
        result = prepare_enriched_prompt(
            title="Budget Review",
            date="2009-03-15",
            transcript_text="Text here.",
            context_block="Meeting type: 1:1\nParticipants:\n  - Nomeuno (Aziendauno)",
        )
        assert "## Meeting Context" in result
        assert "Nomeuno" in result
        assert "## Transcript" in result

    def test_no_context_no_section(self):
        result = prepare_enriched_prompt(title="Test", date="2009-03-15", transcript_text="Text.")
        assert "## Meeting Context" not in result

    def test_context_truncated(self):
        long_context = "A" * 5000
        result = prepare_enriched_prompt(
            title="Test",
            date="2009-03-15",
            transcript_text="Text.",
            context_block=long_context,
            max_context_chars=500,
        )

        context_section = result.split("## Transcript")[0]
        assert len(context_section) < 600





class TestQualityInheritance:
    def test_high_quality_named(self):
        conf = compute_quality_inheritance(0.85, segment_quality=0.95, speaker_type="named")
        assert conf > 0.70

    def test_gap_filled_discount(self):
        normal = compute_quality_inheritance(0.85, segment_quality=0.9, gap_filled=False)
        filled = compute_quality_inheritance(0.85, segment_quality=0.9, gap_filled=True)
        assert filled < normal

    def test_unknown_speaker_discount(self):
        named = compute_quality_inheritance(0.80, speaker_type="named")
        unknown = compute_quality_inheritance(0.80, speaker_type="unknown")
        assert unknown < named

    def test_never_zero(self):
        conf = compute_quality_inheritance(0.01, segment_quality=0.1, speaker_type="unattributed")
        assert conf >= 0.05

    def test_garbled_segment_low_but_nonzero(self):
        conf = compute_quality_inheritance(0.60, segment_quality=0.1, speaker_type="generic")
        assert 0.05 <= conf < 0.20

    def test_perfect_conditions(self):
        conf = compute_quality_inheritance(1.0, segment_quality=1.0, speaker_type="named")
        assert conf == 1.0





class TestEnrichTranscript:
    def test_returns_enriched(self):
        result = enrich_transcript_for_extraction(
            meeting_id="test-1",
            title="Budget Review",
            date="2009-03-15",
            source="tactiq",
            transcript_text="Let's discuss the budget for Q2.",
            speaker_names=["Unknown Person"],
        )
        assert isinstance(result, EnrichedTranscript)
        assert result.meeting_id == "test-1"
        assert result.title == "Budget Review"
        assert "budget" in result.text.lower()

    def test_context_populated(self):
        result = enrich_transcript_for_extraction(
            meeting_id="test-2",
            title="1:1 with Partner",
            date="2009-03-15",
            transcript_text="Hello.",
            speaker_names=["Owner", "Partner"],
        )


        assert isinstance(result.context_block, str)

    def test_empty_transcript(self):
        result = enrich_transcript_for_extraction(meeting_id="empty")
        assert result.text == ""
        assert result.segment_count == 0

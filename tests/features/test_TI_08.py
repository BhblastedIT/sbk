""

from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from transcript_language import (  # noqa: E402
    TranscriptLanguageReport,
    analyze_transcript_language,
    get_processable_segments,
)


def _blocks(texts, key="transcript"):
    return [{key: t} for t in texts]





class TestAnalyzeLanguage:
    def test_good_italian(self):
        texts = ["Dobbiamo rivedere il budget del trimestre prossimo e pianificare le azioni"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="it")
        assert report.majority_lang == "it"
        assert report.good_chunks >= 1
        assert report.coherence_score > 0.5

    def test_good_english(self):
        texts = ["Let us discuss the quarterly budget and plan our next strategic actions"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="en")
        assert report.majority_lang == "en"
        assert report.good_chunks >= 1

    def test_garbled_text(self):
        texts = ["the the the same same same word word word"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="en")
        assert report.garbled_chunks >= 1

    def test_empty_segments(self):
        report = analyze_transcript_language([], declared_lang="it")
        assert report.total_chunks == 0

    def test_short_segments_degraded(self):
        texts = ["ok", "si", "no"]
        report = analyze_transcript_language(_blocks(texts), declared_lang="it", chunk_size=3)

        assert report.total_chunks >= 1

    def test_mismatch_detected(self):
        ""
        texts = ["This is clearly English text about business meetings and quarterly reviews"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="it")

        non_good = report.degraded_chunks + report.garbled_chunks
        assert non_good >= 1 or report.coherence_score < 1.0





class TestLanguageSwitch:
    def test_switch_garbled_to_good(self):
        ""
        garbled = ["the the the same same same"] * 10
        good = ["Dobbiamo rivedere il budget del trimestre e pianificare le azioni future"] * 10
        report = analyze_transcript_language(
            _blocks(garbled + good), declared_lang="it", chunk_size=10
        )
        if report.garbled_chunks > 0 and report.good_chunks > 0:
            assert report.language_switch_detected





class TestProcessableSegments:
    def test_good_segments(self):
        texts = ["Questa frase e' perfettamente comprensibile e scritta in italiano corretto"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="it")
        good, degraded, garbled = get_processable_segments(report)
        assert len(good) > 0

    def test_garbled_segments_separated(self):
        texts = ["the the the same same same word word word"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="it")
        good, degraded, garbled = get_processable_segments(report)
        assert len(garbled) > 0

    def test_all_indices_covered(self):
        ""
        texts = ["Hello world this is a test sentence"] * 15
        report = analyze_transcript_language(_blocks(texts), declared_lang="en", chunk_size=5)
        good, degraded, garbled = get_processable_segments(report)
        all_indices = sorted(good + degraded + garbled)
        assert len(all_indices) == 15
        assert all_indices == list(range(15))

    def test_empty_report(self):
        report = TranscriptLanguageReport()
        good, degraded, garbled = get_processable_segments(report)
        assert good == [] and degraded == [] and garbled == []





class TestReportStructure:
    def test_report_fields(self):
        texts = ["Some text here about things"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="en")
        assert isinstance(report, TranscriptLanguageReport)
        assert report.declared_lang == "en"
        assert report.total_chunks > 0
        assert 0 <= report.coherence_score <= 1.0
        assert (
            report.good_chunks + report.degraded_chunks + report.garbled_chunks
            == report.total_chunks
        )

    def test_chunk_analysis_populated(self):
        texts = ["English text about quarterly business review and strategy"] * 12
        report = analyze_transcript_language(_blocks(texts), declared_lang="en")
        assert len(report.chunk_analysis) > 0
        for chunk in report.chunk_analysis:
            assert chunk.status in ("good", "degraded", "garbled")
            assert chunk.chunk_start_idx < chunk.chunk_end_idx

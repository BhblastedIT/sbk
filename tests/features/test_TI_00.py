""

from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from transcript_quality import (  # noqa: E402
    TranscriptQualityReport,
    assess_attio_transcript,
    assess_plaud_transcript,
    assess_tactiq_transcript,
    detect_language_per_chunk,
    is_garbled,
)




class TestGarbledDetection:
    def test_empty_is_garbled(self):
        assert is_garbled("")

    def test_whitespace_is_garbled(self):
        assert is_garbled("   ")

    def test_repeated_words_garbled(self):
        assert is_garbled("the the the same thing")

    def test_normal_text_not_garbled(self):
        assert not is_garbled("This is a perfectly normal sentence about work")

    def test_short_ack_not_garbled(self):
        assert not is_garbled("ok")
        assert not is_garbled("si")
        assert not is_garbled("grazie")

    def test_ultra_short_non_ack_garbled(self):
        assert is_garbled("zz")

    def test_italian_sentence_not_garbled(self):
        assert not is_garbled("Dobbiamo rivedere il budget del prossimo trimestre")





class TestLanguageDetection:
    def test_english_detected(self):
        texts = [
            "This is a long English sentence about business strategy and quarterly results"
        ] * 12
        results = detect_language_per_chunk(texts, chunk_size=10, expected_lang="en")
        assert len(results) >= 1
        assert results[0][1] == "en"
        assert results[0][3] is True

    def test_italian_detected(self):
        texts = [
            "Questa e' una frase italiana sulla strategia aziendale e i risultati trimestrali"
        ] * 12
        results = detect_language_per_chunk(texts, chunk_size=10, expected_lang="it")
        assert results[0][1] == "it"
        assert results[0][3] is True

    def test_mismatch_detected(self):
        texts = ["This is clearly English text about meetings and projects"] * 12
        results = detect_language_per_chunk(texts, chunk_size=10, expected_lang="it")
        assert results[0][3] is False

    def test_short_text_fallback(self):
        texts = ["ok"]
        results = detect_language_per_chunk(texts, chunk_size=10, expected_lang="it")
        assert len(results) == 1





class TestTactiqAssessment:
    def test_good_transcript(self):
        blocks = [
            {
                "speakerName": "Persona Titolare",
                "transcript": "Buongiorno a tutti, iniziamo con il punto sulla strategia",
                "isDeleted": False,
            },
            {
                "speakerName": "Persona Uno",
                "transcript": "Si, ho preparato la presentazione sul budget del trimestre",
                "isDeleted": False,
            },
        ] * 10
        report = assess_tactiq_transcript(blocks, declared_lang="it", duration_s=1800)
        assert isinstance(report, TranscriptQualityReport)
        assert report.source == "tactiq"
        assert report.overall_score > 0.5
        assert report.speaker_coverage > 0.9
        assert report.garbled_ratio < 0.1

    def test_garbled_transcript(self):
        blocks = [
            {"speakerName": "", "transcript": "the the the", "isDeleted": False},
            {"speakerName": "", "transcript": "zz", "isDeleted": False},
            {"speakerName": "", "transcript": "", "isDeleted": False},
        ] * 5
        report = assess_tactiq_transcript(blocks, declared_lang="en")
        assert report.garbled_ratio > 0.5
        assert report.overall_score < 0.5

    def test_deleted_blocks_excluded(self):
        blocks = [
            {"speakerName": "Speaker", "transcript": "Good morning", "isDeleted": False},
            {"speakerName": "Speaker", "transcript": "DELETED", "isDeleted": True},
        ]
        report = assess_tactiq_transcript(blocks, declared_lang="en")
        assert report.segment_count == 1

    def test_empty_blocks(self):
        report = assess_tactiq_transcript([], declared_lang="en")
        assert report.overall_score == 0.1

    def test_no_speaker_lower_quality(self):
        blocks_named = [
            {
                "speakerName": "Nometia Cognometia",
                "transcript": "Let us discuss the quarterly results and strategy for next year",
                "isDeleted": False,
            }
        ] * 5
        blocks_generic = [
            {
                "speakerName": "",
                "transcript": "Let us discuss the quarterly results and strategy for next year",
                "isDeleted": False,
            }
        ] * 5
        named = assess_tactiq_transcript(blocks_named, declared_lang="en")
        generic = assess_tactiq_transcript(blocks_generic, declared_lang="en")
        assert named.overall_score > generic.overall_score
        assert named.speaker_coverage > generic.speaker_coverage





class TestAttioAssessment:
    def test_good_transcript(self):
        ""

        words = "Let us start with the agenda for today we have many things to discuss about the budget and strategy".split()
        segments = [
            {
                "speaker": "Persona Titolare",
                "text": word,
                "start": i * 100.0,
                "end": i * 100.0 + 0.4,
            }
            for i, word in enumerate(words)
        ]
        report = assess_attio_transcript(segments, duration_s=1800)
        assert report.source == "attio"
        assert report.overall_score > 0.5
        assert report.speaker_coverage > 0.9

    def test_word_level_grouping(self):
        ""
        segments = [
            {"speaker": "Speaker A", "text": "Hello", "start": 0, "end": 0.5},
            {"speaker": "Speaker A", "text": "how", "start": 0.6, "end": 1.0},
            {"speaker": "Speaker A", "text": "are", "start": 1.1, "end": 1.5},
            {"speaker": "Speaker A", "text": "you", "start": 1.6, "end": 2.0},
            {"speaker": "Speaker B", "text": "Fine", "start": 2.5, "end": 3.0},
            {"speaker": "Speaker B", "text": "thanks", "start": 3.1, "end": 3.5},
        ]
        report = assess_attio_transcript(segments)

        assert report.segment_count == 2

    def test_empty_segments(self):
        report = assess_attio_transcript([])
        assert report.overall_score == 0.1





class TestPlaudAssessment:
    def test_named_speakers_high_quality(self):
        segments = [
            {
                "content": "Dobbiamo rivedere il budget del trimestre prossimo",
                "speaker": "Persona Titolare",
                "confidence": 0.85,
            },
            {
                "content": "Si certo, ho i numeri pronti per la presentazione",
                "speaker": "Persona Uno",
                "confidence": 0.80,
            },
        ] * 5
        report = assess_plaud_transcript(segments, plaud_quality_score=0.75)
        assert report.overall_score > 0.6
        assert report.speaker_coverage > 0.9

    def test_generic_speakers_lower_quality(self):
        segments = [
            {"content": "Dobbiamo rivedere il budget", "speaker": "Speaker 1", "confidence": 0.4},
            {"content": "Si certo ho i numeri", "speaker": "Speaker 2", "confidence": 0.4},
        ] * 5
        report = assess_plaud_transcript(segments, plaud_quality_score=0.4)
        assert report.overall_score < 0.6
        assert report.speaker_coverage < 0.1

    def test_low_plaud_quality_reduces_score(self):
        segments = [
            {"content": "Some text here about things", "speaker": "Speaker 1", "confidence": 0.3},
        ] * 3
        high_q = assess_plaud_transcript(segments, plaud_quality_score=0.9)
        low_q = assess_plaud_transcript(segments, plaud_quality_score=0.2)
        assert high_q.overall_score > low_q.overall_score

    def test_empty_segments(self):
        report = assess_plaud_transcript([])
        assert report.overall_score == 0.1





class TestCrossSourceComparison:
    def test_attio_higher_baseline_than_plaud(self):
        ""
        content = "Let us discuss the quarterly results and our strategy going forward"
        attio_segs = [
            {"speaker": "Person A", "text": word, "start": i * 0.5, "end": i * 0.5 + 0.4}
            for i, word in enumerate(content.split())
        ]
        plaud_segs = [{"content": content, "speaker": "Speaker 1", "confidence": 0.5}]

        attio_report = assess_attio_transcript(attio_segs)
        plaud_report = assess_plaud_transcript(plaud_segs, plaud_quality_score=0.5)

        assert attio_report.overall_score > plaud_report.overall_score

    def test_all_sources_produce_reports(self):
        ""
        tactiq = assess_tactiq_transcript(
            [{"speakerName": "X", "transcript": "Hello world", "isDeleted": False}],
            declared_lang="en",
        )
        attio = assess_attio_transcript(
            [{"speaker": "X", "text": "Hello", "start": 0, "end": 0.5}],
        )
        plaud = assess_plaud_transcript(
            [{"content": "Hello world", "speaker": "X", "confidence": 0.8}],
        )
        for report in [tactiq, attio, plaud]:
            assert isinstance(report, TranscriptQualityReport)
            assert 0.0 <= report.overall_score <= 1.0
            assert report.segment_count >= 1

""

from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from speaker_correction import (  # noqa: E402
    _NOME_PROPRIETARIO,
    apply_corrections,
    correct_from_calendar,
    correct_from_cross_source,
    correct_from_vocabulary,
)


def _seg(speaker="Speaker 1", text="word " * 10, start_s=0):
    return {"speaker": speaker, "content": text, "start_s": start_s}











class TestCalendarCorrection:
    def test_two_person_call_identifies_speakers_from_the_vocabulary(self):
        segs = [
            _seg("Speaker 1", "A fake phrase with a test word"),
            _seg("Speaker 2", "I agree with your proposal for the next quarter"),
        ]
        result = correct_from_calendar(segs, [_NOME_PROPRIETARIO, "Persona Uno"])
        assert result[0].corrected_speaker == _NOME_PROPRIETARIO
        assert result[0].is_owner
        assert result[1].corrected_speaker == "Persona Uno"


    def test_named_speaker_preserved(self):
        segs = [_seg("Persona Uno", "Let's discuss the budget")]
        result = correct_from_calendar(segs, ["Titolare Esempio", "Persona Uno"])
        assert result[0].corrected_speaker == "Persona Uno"
        assert result[0].correction_source == "none"

    def test_multi_person_call_no_correction(self):
        segs = [_seg("Speaker 1", "Hello")]
        result = correct_from_calendar(segs, ["Owner", "Nomeuno", "Nomedue"])
        assert result[0].correction_source == "none"





class TestCrossSourceCorrection:
    def test_align_by_timestamp(self):
        plaud = [_seg("Speaker 1", "Hello world", start_s=10)]
        ref = [{"speaker": "Persona Uno", "text": "Hello world", "start_s": 12}]
        result = correct_from_cross_source(plaud, ref, time_tolerance_s=5)
        assert result[0].corrected_speaker == "Persona Uno"
        assert result[0].correction_source == "cross_source"
        assert result[0].confidence == 0.80

    def test_too_far_apart_no_correction(self):
        plaud = [_seg("Speaker 1", "Hello", start_s=10)]
        ref = [{"speaker": "Nomeuno", "text": "World", "start_s": 100}]
        result = correct_from_cross_source(plaud, ref, time_tolerance_s=5)
        assert result[0].correction_source == "none"

    def test_named_plaud_preserved(self):
        plaud = [_seg("Persona Due", "Discussion about budget", start_s=10)]
        ref = [{"speaker": "Wrong Name", "text": "Whatever", "start_s": 10}]
        result = correct_from_cross_source(plaud, ref)
        assert result[0].corrected_speaker == "Persona Due"

    def test_empty_reference(self):
        plaud = [_seg("Speaker 1", "Hello")]
        result = correct_from_cross_source(plaud, [])
        assert result[0].correction_source == "none"





class TestVocabularyCorrection:
    def test_the_vocabulary_is_detected(self):
        segs = [_seg("Speaker 1", "This is a fake phrase with a test word")]
        result = correct_from_vocabulary(segs)
        assert result[0].corrected_speaker == _NOME_PROPRIETARIO
        assert result[0].is_owner
        assert result[0].correction_source == "vocabulary"

    def test_one_word_of_the_vocabulary_is_not_enough(self):
        segs = [_seg("Speaker 1", "Only a fake phrase here")]
        result = correct_from_vocabulary(segs)
        assert result[0].correction_source == "none"


    def test_generic_text_not_owner(self):
        segs = [_seg("Speaker 1", "Let's schedule the meeting for next Tuesday")]
        result = correct_from_vocabulary(segs)
        assert result[0].correction_source == "none"

    def test_named_speaker_not_overridden(self):
        segs = [_seg("Nomeuno", "a fake phrase with a test word")]
        result = correct_from_vocabulary(segs)
        assert result[0].corrected_speaker == "Nomeuno"





class TestApplyCorrections:
    def test_empty_segments(self):
        corrections, report = apply_corrections([])
        assert len(corrections) == 0
        assert report.total_segments == 0

    def test_calendar_takes_priority(self):
        segs = [_seg("Speaker 1", "a fake phrase and a test word here")]
        corrections, report = apply_corrections(
            segs,
            attendees=["Titolare Esempio", "Alex Demo"],
        )

        assert corrections[0].correction_source == "calendar"

    def test_vocabulary_fills_gaps_with_the_given_vocabulary(self):
        segs = [_seg("Speaker 1", "a fake phrase and a test word")]
        corrections, report = apply_corrections(segs)

        assert corrections[0].correction_source == "vocabulary"
        assert report.corrected >= 1


    def test_report_counts(self):
        segs = [
            _seg("Nomeuno", "Already named speaker"),
            _seg("Speaker 1", "a fake phrase and a test word"),
            _seg("Speaker 2", "Generic text nothing special here today"),
        ]
        corrections, report = apply_corrections(segs)
        assert report.total_segments == 3
        assert report.already_named >= 1

    def test_named_speakers_high_confidence(self):
        segs = [_seg("Persona Uno", "Budget discussion")]
        corrections, _ = apply_corrections(segs)
        assert corrections[0].confidence >= 0.80

    def test_unattributed_low_confidence(self):
        segs = [_seg("Speaker 1", "Generic words nothing identifiable")]
        corrections, report = apply_corrections(segs)
        assert corrections[0].confidence <= 0.50
        assert report.unattributed >= 1

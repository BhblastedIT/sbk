""

from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from kb_quality_scaler import (  # noqa: E402
    classify_speaker_type,
    scale_fact_confidence,
    scale_facts_batch,
    should_attribute_to_person,
)




class TestClassifySpeakerType:
    def test_named_speaker(self):
        assert classify_speaker_type("Persona Uno") == "named"

    def test_generic_speaker(self):
        assert classify_speaker_type("Speaker 1") == "generic"
        assert classify_speaker_type("speaker 2") == "generic"

    def test_unknown_speaker(self):
        assert classify_speaker_type("Unknown") == "generic"

    def test_empty_is_unattributed(self):
        assert classify_speaker_type("") == "unattributed"
        assert classify_speaker_type(None) == "unattributed"

    def test_short_name_unknown(self):
        assert classify_speaker_type("AB") == "unknown"





class TestScaleConfidence:
    def test_named_speaker_full_quality(self):
        conf, cat = scale_fact_confidence(
            0.85, source_reliability=0.90, segment_quality=1.0, speaker_type="named"
        )
        assert conf > 0.70
        assert cat == "attributed"

    def test_generic_speaker_reduced(self):
        conf, cat = scale_fact_confidence(
            0.85, source_reliability=0.75, segment_quality=0.8, speaker_type="generic"
        )
        assert conf < 0.60
        assert cat == "partially_attributed"

    def test_unattributed_very_low(self):
        conf, cat = scale_fact_confidence(
            0.60, source_reliability=0.55, segment_quality=0.5, speaker_type="unattributed"
        )
        assert conf < 0.15
        assert cat == "unattributed_conversation"

    def test_never_zero(self):
        conf, _ = scale_fact_confidence(
            0.01, source_reliability=0.1, segment_quality=0.1, speaker_type="unattributed"
        )
        assert conf >= 0.05

    def test_named_high_quality_attributed(self):
        _, cat = scale_fact_confidence(
            0.90, source_reliability=0.95, segment_quality=0.95, speaker_type="named"
        )
        assert cat == "attributed"

    def test_unknown_speaker_scaling(self):
        conf_named, _ = scale_fact_confidence(0.80, speaker_type="named")
        conf_unknown, _ = scale_fact_confidence(0.80, speaker_type="unknown")
        assert conf_named > conf_unknown





class TestBatchScaling:
    def test_batch_adds_fields(self):
        facts = [
            {"confidence": 0.85, "speaker": "Persona Uno"},
            {"confidence": "medium", "speaker": "Speaker 1"},
            {"confidence": 0.60, "speaker": ""},
        ]
        result = scale_facts_batch(facts, source_reliability=0.70)
        for f in result:
            assert "scaled_confidence" in f
            assert "fact_category" in f
            assert "speaker_type" in f

    def test_batch_named_vs_generic(self):
        facts = [
            {"confidence": 0.85, "speaker": "Persona Uno"},
            {"confidence": 0.85, "speaker": "Speaker 1"},
        ]
        result = scale_facts_batch(facts, source_reliability=0.80)
        assert result[0]["scaled_confidence"] > result[1]["scaled_confidence"]
        assert result[0]["speaker_type"] == "named"
        assert result[1]["speaker_type"] == "generic"

    def test_batch_string_confidence_converted(self):
        facts = [{"confidence": "high", "speaker": "Owner"}]
        result = scale_facts_batch(facts)
        assert result[0]["scaled_confidence"] > 0.50

    def test_empty_batch(self):
        assert scale_facts_batch([]) == []





class TestShouldAttribute:
    def test_attributed_yes(self):
        assert should_attribute_to_person("attributed") is True

    def test_partially_yes(self):
        assert should_attribute_to_person("partially_attributed") is True

    def test_unattributed_no(self):
        assert should_attribute_to_person("unattributed_conversation") is False

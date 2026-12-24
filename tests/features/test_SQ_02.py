""





from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
if str(_TOOLS / "cross-source") not in sys.path:
    sys.path.insert(0, str(_TOOLS / "cross-source"))





class TestProcessVoiceMemos:
    def test_voice_memos_in_source_processors(self):
        import importlib

        mod = importlib.import_module("rq-00-weight-interactions")
        assert "voice_memos" in mod._SOURCE_PROCESSORS

    def test_voice_memos_returns_rows_for_mentioned_people(self, tmp_path, monkeypatch):
        vm_df = pd.DataFrame(
            {
                "recording_id": ["r1", "r2"],
                "title": ["Meeting recap", "Strategy notes"],
                "source": ["voice_memo", "voice_memo"],
                "source_file": ["a.m4a", "b.m4a"],
                "duration_seconds": [120, 300],
                "duration_minutes": [2.0, 5.0],
                "date": pd.to_datetime(["2009-03-01", "2009-03-15"]),
                "location": [None, None],
                "language": ["it", "it"],
                "word_count": [200, 500],
                "segment_count": [10, 25],
                "speaker_count": [1, 1],
                "has_diarization": [True, True],
                "topics": [None, None],
                "entities_companies": [None, None],
                "entities_people": [
                    json.dumps(["Persona Due", "Persona Uno"]),
                    json.dumps(["Persona"]),
                ],
            }
        )
        vm_dir = tmp_path / "voice-memos" / "processed"
        vm_dir.mkdir(parents=True)
        vm_df.to_parquet(vm_dir / "recordings-index.parquet")

        import sbk_config

        monkeypatch.setattr(sbk_config, "VOICE_MEMOS_PROCESSED_DIR", vm_dir)

        import importlib

        mod = importlib.import_module("rq-00-weight-interactions")

        result = mod.process_voice_memos()
        assert len(result) == 3
        assert (result["source"] == "voice_memo").all()
        assert (result["interaction_type"] == "voice_memo_mention").all()
        assert (result["weight"] == 0.4).all()

    def test_voice_memos_empty_when_no_people(self, tmp_path, monkeypatch):
        vm_df = pd.DataFrame(
            {
                "recording_id": ["r1"],
                "title": ["Solo notes"],
                "source": ["voice_memo"],
                "source_file": ["a.m4a"],
                "duration_seconds": [60],
                "duration_minutes": [1.0],
                "date": pd.to_datetime(["2009-03-01"]),
                "location": [None],
                "language": ["it"],
                "word_count": [100],
                "segment_count": [5],
                "speaker_count": [1],
                "has_diarization": [False],
                "topics": [None],
                "entities_companies": [None],
                "entities_people": [None],
            }
        )
        vm_dir = tmp_path / "voice-memos" / "processed"
        vm_dir.mkdir(parents=True)
        vm_df.to_parquet(vm_dir / "recordings-index.parquet")

        import sbk_config

        monkeypatch.setattr(sbk_config, "VOICE_MEMOS_PROCESSED_DIR", vm_dir)

        import importlib

        mod = importlib.import_module("rq-00-weight-interactions")

        result = mod.process_voice_memos()
        assert len(result) == 0

    def test_voice_memos_missing_dir(self, tmp_path, monkeypatch):
        import sbk_config

        monkeypatch.setattr(sbk_config, "VOICE_MEMOS_PROCESSED_DIR", tmp_path / "nonexistent")

        import importlib

        mod = importlib.import_module("rq-00-weight-interactions")

        result = mod.process_voice_memos()
        assert len(result) == 0





class TestPlaudTactiq:
    def test_classify_call_1to1(self):
        from rq_interaction_weights import classify_call

        itype, weight = classify_call(participant_count=2)
        assert itype == "call_1to1"
        assert weight == pytest.approx(1.0)

    def test_classify_call_small_group(self):
        from rq_interaction_weights import classify_call

        itype, weight = classify_call(participant_count=4)
        assert itype == "call_small_group"
        assert weight == pytest.approx(0.7)

    def test_classify_call_large(self):
        from rq_interaction_weights import classify_call

        itype, weight = classify_call(participant_count=10)
        assert itype == "call_large_passive"
        assert weight == pytest.approx(0.1)





class TestVoiceWeightOrdering:
    def test_voice_memo_lower_than_call(self):
        ""
        from rq_interaction_weights import classify_call

        _, call_w = classify_call(participant_count=2)
        vm_w = 0.4
        assert call_w > vm_w

    def test_call_1to1_highest_weight(self):
        from rq_interaction_weights import classify_call

        _, w1 = classify_call(participant_count=2)
        _, w2 = classify_call(participant_count=4)
        _, w3 = classify_call(participant_count=10)
        assert w1 > w2 > w3

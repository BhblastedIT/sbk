""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from kb_fact_triage import (  # noqa: E402
    categorize_need_facts,
    convert_confidence_to_float,
    triage_relationship_facts,
)




class TestConfidenceConversion:
    def test_string_high(self):
        df = pd.DataFrame({"confidence": ["high"]})
        result = convert_confidence_to_float(df)
        assert result["confidence"].iloc[0] == 0.85

    def test_string_medium(self):
        df = pd.DataFrame({"confidence": ["medium"]})
        result = convert_confidence_to_float(df)
        assert result["confidence"].iloc[0] == 0.60

    def test_string_low(self):
        df = pd.DataFrame({"confidence": ["low"]})
        result = convert_confidence_to_float(df)
        assert result["confidence"].iloc[0] == 0.35

    def test_float_passthrough(self):
        df = pd.DataFrame({"confidence": [0.92]})
        result = convert_confidence_to_float(df)
        assert result["confidence"].iloc[0] == 0.92

    def test_mixed_types(self):
        df = pd.DataFrame({"confidence": ["high", 0.5, "low", "medium"]})
        result = convert_confidence_to_float(df)
        assert list(result["confidence"]) == [0.85, 0.5, 0.35, 0.60]





class TestNeedCategorization:
    def _make_needs(self, dates, pids=None, predicates=None):
        n = len(dates)
        return pd.DataFrame(
            {
                "fact_type": ["need"] * n,
                "source_date": dates,
                "subject_person_id": pids or [f"p_{i}" for i in range(n)],
                "predicate": predicates or ["LOOKING_FOR"] * n,
                "confidence": ["medium"] * n,
            }
        )

    def test_recent_is_active(self):
        now = datetime.now(UTC)
        df = self._make_needs([now.isoformat()])
        result = categorize_need_facts(df)
        assert result["need_category"].iloc[0] == "need_active"
        assert result["need_weight"].iloc[0] == 0.5

    def test_old_is_resolved(self):
        old = (datetime.now(UTC) - timedelta(days=120)).isoformat()
        df = self._make_needs([old])
        result = categorize_need_facts(df)
        assert result["need_category"].iloc[0] == "need_resolved"
        assert result["need_weight"].iloc[0] == 0.1

    def test_recurring_detected(self):
        now = datetime.now(UTC)
        dates = [now.isoformat()] * 4
        pids = ["p_same"] * 4
        preds = ["LOOKING_FOR"] * 4
        df = self._make_needs(dates, pids, preds)
        result = categorize_need_facts(df)
        assert all(result["need_category"] == "need_recurring")
        assert all(result["need_weight"] == 0.8)

    def test_recurring_beats_resolved(self):
        ""
        old = (datetime.now(UTC) - timedelta(days=200)).isoformat()
        dates = [old] * 5
        pids = ["p_same"] * 5
        preds = ["WORKING_ON"] * 5
        df = self._make_needs(dates, pids, preds)
        result = categorize_need_facts(df)
        assert all(result["need_category"] == "need_recurring")

    def test_non_need_untouched(self):
        df = pd.DataFrame(
            {
                "fact_type": ["relationship"],
                "source_date": [datetime.now(UTC).isoformat()],
                "subject_person_id": ["p_1"],
                "predicate": ["PARTNER_OF"],
                "confidence": ["high"],
            }
        )
        result = categorize_need_facts(df)
        assert result["need_category"].iloc[0] == ""
        assert result["need_weight"].iloc[0] == 1.0

    def test_30_to_90_days_is_active(self):
        mid = (datetime.now(UTC) - timedelta(days=60)).isoformat()
        df = self._make_needs([mid])
        result = categorize_need_facts(df)
        assert result["need_category"].iloc[0] == "need_active"





class TestTriagePipeline:
    def test_full_triage(self):
        now = datetime.now(UTC)
        old = (now - timedelta(days=200)).isoformat()
        df = pd.DataFrame(
            {
                "fact_type": ["need", "need", "relationship"],
                "source_date": [now.isoformat(), old, now.isoformat()],
                "subject_person_id": ["p_1", "p_2", "p_3"],
                "predicate": ["LOOKING_FOR", "WORKING_ON", "PARTNER_OF"],
                "confidence": ["high", "low", "medium"],
            }
        )
        result = triage_relationship_facts(df)

        assert result["confidence"].iloc[0] == 0.85
        assert result["confidence"].iloc[1] == 0.35

        assert result["need_category"].iloc[0] == "need_active"
        assert result["need_category"].iloc[1] == "need_resolved"
        assert result["need_category"].iloc[2] == ""

    def test_empty_df(self):
        df = pd.DataFrame(
            columns=["fact_type", "source_date", "subject_person_id", "predicate", "confidence"]
        )
        result = triage_relationship_facts(df)
        assert len(result) == 0

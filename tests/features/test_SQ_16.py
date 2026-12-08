""



from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
if str(_TOOLS / "cross-source") not in sys.path:
    sys.path.insert(0, str(_TOOLS / "cross-source"))


class TestRankingInvariants:
    ""

    def _score(self, signals_dict, rel_type="unknown"):
        from rq_scoring_v3 import score_person_v3

        config_path = (
            Path(__file__).resolve().parent.parent.parent
            / "tools/cross-source/scoring-config-v3.json"
        )
        import json

        config = json.loads(config_path.read_text())
        from rq_missing_data import MissingDataHandler

        handler = MissingDataHandler(config_path)
        signals = pd.Series(signals_dict)
        return score_person_v3(signals, rel_type, handler, config)

    def test_active_beats_dormant(self):
        ""
        active = self._score(
            {
                "recency_weighted_frequency": 0.8,
                "last_interaction_days_ago": 5,
                "personal_topic_count": 3,
            }
        )
        dormant = self._score(
            {
                "recency_weighted_frequency": 0.05,
                "last_interaction_days_ago": 500,
                "personal_topic_count": 1,
            }
        )
        assert active.score > dormant.score

    def test_family_with_contact_beats_zero_contact_family(self):
        ""
        active_family = self._score(
            {
                "is_family": True,
                "recency_weighted_frequency": 0.5,
                "personal_topic_count": 5,
                "last_interaction_days_ago": 10,
            },
            rel_type="family",
        )
        zero_family = self._score(
            {"is_family": True},
            rel_type="family",
        )
        assert active_family.score > zero_family.score

    def test_deep_single_channel_beats_shallow_multi(self):
        ""
        deep_wa = self._score(
            {
                "recency_weighted_frequency": 0.7,
                "last_interaction_days_ago": 3,
                "whatsapp_late_night_pct": 0.3,
                "whatsapp_informal_score": 0.6,
                "personal_topic_count": 8,
            }
        )
        shallow_multi = self._score(
            {
                "recency_weighted_frequency": 0.2,
                "last_interaction_days_ago": 30,
                "signal_coverage": 0.8,
            }
        )
        assert deep_wa.score > shallow_multi.score


class TestAntiPatterns:
    ""

    def _score(self, signals_dict, rel_type="unknown"):
        from rq_scoring_v3 import score_person_v3

        config_path = (
            Path(__file__).resolve().parent.parent.parent
            / "tools/cross-source/scoring-config-v3.json"
        )
        import json

        config = json.loads(config_path.read_text())
        from rq_missing_data import MissingDataHandler

        handler = MissingDataHandler(config_path)
        signals = pd.Series(signals_dict)
        return score_person_v3(signals, rel_type, handler, config)

    def test_zero_signals_stays_low(self):
        ""
        result = self._score({})
        assert result.score < 3.0

    def test_severity_4_near_minimum(self):
        ""
        result = self._score(
            {
                "recency_weighted_frequency": 0.5,
                "severity_penalty": 0.90,
            }
        )
        assert result.score < 2.5

    def test_high_frequency_alone_not_top(self):
        ""
        result = self._score({"recency_weighted_frequency": 1.0})
        assert result.score < 8.0, "Frequency alone should not reach inner_circle"

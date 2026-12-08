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


class TestFrequencyWeight:
    def test_v3_frequency_weight_is_20_pct(self):
        ""
        from rq_scoring_v3 import normalize_iq_v3


        full = pd.Series(
            {
                "recency_weighted_frequency": 1.0,
                "email_response_latency_hours": 2.0,
                "slack_response_latency_hours": 1.0,
                "contact_rhythm_cov": 0.5,
                "turn_taking_balance": 0.8,
                "relationship_duration_days": 1000,
            }
        )
        result = normalize_iq_v3(full)

        assert result < 0.95

    def test_v2_frequency_diluted_by_duration(self):
        ""
        from rq_scoring_v2 import normalize_interaction_quality

        freq_only = pd.Series({"recency_weighted_frequency": 1.0})
        freq_plus_dur = pd.Series(
            {
                "recency_weighted_frequency": 1.0,
                "relationship_duration_days": 365 * 10,
            }
        )

        r1 = normalize_interaction_quality(freq_only)
        r2 = normalize_interaction_quality(freq_plus_dur)
        assert r2 < r1, "Duration dilutes frequency-only score"


class TestDurationSignal:
    def test_v3_duration_with_low_freq(self):
        ""
        from rq_scoring_v3 import normalize_iq_v3

        short = pd.Series(
            {
                "recency_weighted_frequency": 0.1,
                "relationship_duration_days": 90,
            }
        )
        long = pd.Series(
            {
                "recency_weighted_frequency": 0.1,
                "relationship_duration_days": 4380,
            }
        )
        assert normalize_iq_v3(long) > normalize_iq_v3(short)

    def test_v2_duration_with_low_freq(self):
        ""
        from rq_scoring_v2 import normalize_interaction_quality

        short = pd.Series(
            {
                "recency_weighted_frequency": 0.1,
                "relationship_duration_days": 90,
            }
        )
        long = pd.Series(
            {
                "recency_weighted_frequency": 0.1,
                "relationship_duration_days": 4380,
            }
        )
        assert normalize_interaction_quality(long) > normalize_interaction_quality(short)

    def test_long_duration_higher_than_short(self):
        ""
        from rq_scoring_v3 import normalize_iq_v3

        short = pd.Series({"recency_weighted_frequency": 0.5, "relationship_duration_days": 90})
        long = pd.Series({"recency_weighted_frequency": 0.5, "relationship_duration_days": 4380})
        assert normalize_iq_v3(long) > normalize_iq_v3(short)

    def test_duration_uses_log_scale(self):
        ""
        from rq_scoring_v3 import _log_norm

        y1 = _log_norm(365, 365 * 5)
        y5 = _log_norm(365 * 5, 365 * 5)
        y10 = _log_norm(365 * 10, 365 * 5)
        diff_1_5 = y5 - y1
        diff_5_10 = y10 - y5
        assert diff_1_5 > diff_5_10, "Log scale: early years differentiate more"

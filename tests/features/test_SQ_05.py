""



from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
if str(_TOOLS / "cross-source") not in sys.path:
    sys.path.insert(0, str(_TOOLS / "cross-source"))


class TestLogNorm:
    def test_zero_returns_zero(self):
        from rq_scoring_v3 import _log_norm

        assert _log_norm(0, 10) == 0.0

    def test_reference_returns_about_0_7(self):
        from rq_scoring_v3 import _log_norm

        result = _log_norm(10, 10)
        assert 0.6 <= result <= 0.8

    def test_reference_times_3_returns_1(self):
        from rq_scoring_v3 import _log_norm

        result = _log_norm(30, 10)
        assert result == pytest.approx(1.0)

    def test_monotonically_increasing(self):
        from rq_scoring_v3 import _log_norm

        values = [1, 5, 10, 20, 50, 100, 500]
        results = [_log_norm(v, 50) for v in values]
        for i in range(len(results) - 1):
            assert results[i] < results[i + 1], f"Not increasing at {values[i]}→{values[i + 1]}"

    def test_differentiates_above_old_cap(self):
        ""
        from rq_scoring_v3 import _log_norm

        at_cap = _log_norm(50, 50)
        above_cap = _log_norm(781, 50)
        assert above_cap > at_cap

    def test_v2_log_norm_same_behavior(self):
        from rq_scoring_v2 import _log_norm

        assert _log_norm(0, 10) == 0.0
        assert _log_norm(10, 10) > 0.5
        assert _log_norm(30, 10) == pytest.approx(1.0)


class TestNormalizersDifferentiate:
    def test_intimacy_personal_topics_38_vs_10(self):
        ""
        from rq_scoring_v3 import normalize_intimacy_v3

        s10 = pd.Series({"personal_topic_count": 10})
        s38 = pd.Series({"personal_topic_count": 38})
        assert normalize_intimacy_v3(s38) > normalize_intimacy_v3(s10)

    def test_trust_action_items_781_vs_50(self):
        ""
        from rq_scoring_v3 import normalize_trust_v3

        s50 = pd.Series({"action_items_count": 50})
        s781 = pd.Series({"action_items_count": 781})
        assert normalize_trust_v3(s781) > normalize_trust_v3(s50)

    def test_structural_introductions_30_vs_10(self):
        ""
        from rq_scoring_v3 import normalize_structural_v3

        s10 = pd.Series({"introductions_count": 10})
        s30 = pd.Series({"introductions_count": 30})
        assert normalize_structural_v3(s30) > normalize_structural_v3(s10)

    def test_v2_intimacy_personal_topics_15_vs_5(self):
        ""
        from rq_scoring_v2 import normalize_intimacy

        s5 = pd.Series({"personal_topic_count": 5})
        s15 = pd.Series({"personal_topic_count": 15})
        assert normalize_intimacy(s15) > normalize_intimacy(s5)

    def test_v2_trust_action_items_200_vs_50(self):
        ""
        from rq_scoring_v2 import normalize_trust_commitment

        s50 = pd.Series({"action_items_count": 50})
        s200 = pd.Series({"action_items_count": 200})
        assert normalize_trust_commitment(s200) > normalize_trust_commitment(s50)


class TestNormalizersStillWork:
    def test_intimacy_zero_signals(self):
        from rq_scoring_v3 import normalize_intimacy_v3

        result = normalize_intimacy_v3(pd.Series({}))

        assert result < 0.15

    def test_trust_zero_signals(self):
        from rq_scoring_v3 import normalize_trust_v3

        result = normalize_trust_v3(pd.Series({}))
        assert result == pytest.approx(0.0, abs=0.01)

    def test_structural_zero_signals(self):
        from rq_scoring_v3 import normalize_structural_v3

        result = normalize_structural_v3(pd.Series({}))
        assert result == pytest.approx(0.0, abs=0.01)

    def test_comm_quality_zero_signals(self):
        from rq_scoring_v3 import normalize_comm_quality

        result = normalize_comm_quality(pd.Series({}))

        assert result < 0.15

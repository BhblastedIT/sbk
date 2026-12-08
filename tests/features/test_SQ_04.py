""



from __future__ import annotations

import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
if str(_TOOLS / "cross-source") not in sys.path:
    sys.path.insert(0, str(_TOOLS / "cross-source"))


class TestRecencyDecayFloor:
    def test_v3_floor_is_005(self):
        from rq_scoring_v3 import _compute_recency_multiplier

        result = _compute_recency_multiplier(days_ago=2000, half_life=180)
        assert result == pytest.approx(0.15)

    def test_v2_floor_is_005(self):
        from rq_scoring_v2 import _compute_recency_multiplier

        result = _compute_recency_multiplier(days_ago=2000, half_life=180)
        assert result == pytest.approx(0.15)

    def test_2_years_lower_than_1_year(self):
        from rq_scoring_v3 import _compute_recency_multiplier

        y1 = _compute_recency_multiplier(365, 180)
        y2 = _compute_recency_multiplier(730, 180)
        assert y2 < y1, "2 years inactive should score lower than 1 year"

    def test_long_inactive_at_floor(self):
        from rq_scoring_v3 import _compute_recency_multiplier

        y2 = _compute_recency_multiplier(730, 180)
        y5 = _compute_recency_multiplier(1825, 180)

        assert y2 <= 0.15
        assert y5 <= 0.15
        assert y2 < _compute_recency_multiplier(30, 180)

    def test_today_is_1(self):
        from rq_scoring_v3 import _compute_recency_multiplier

        assert _compute_recency_multiplier(0, 180) == 1.0


class TestScoreFloors:
    def test_family_floor_reduced(self):
        ""
        import json

        config = json.loads(
            (
                Path(__file__).resolve().parent.parent.parent
                / "tools/cross-source/scoring-config-v3.json"
            ).read_text()
        )
        assert config["score_floors"]["family"] == 2.0

    def test_friend_floor_reduced(self):
        ""
        import json

        config = json.loads(
            (
                Path(__file__).resolve().parent.parent.parent
                / "tools/cross-source/scoring-config-v3.json"
            ).read_text()
        )
        assert config["score_floors"]["personal_friend"] == 1.5


class TestScaleFactorConsistency:
    def test_v2_scale_is_9(self):
        ""
        from rq_scoring_v2 import compute_score_v2


        dims = {
            "intimacy": 0.8,
            "interaction_quality": 0.8,
            "structural": 0.8,
            "trust_commitment": 0.8,
            "negative_signals": 0.0,
        }
        score = compute_score_v2(dims, recency_multiplier=1.0)


        assert score < 10.0, "Score should not hit 10.0 with 9.0 scale"


class TestExEmployeePenaltyRemoved:
    def test_ex_employee_no_flat_penalty(self):
        ""
        from rq_scoring_v2 import compute_score_v2

        dims = {
            "intimacy": 0.5,
            "interaction_quality": 0.5,
            "structural": 0.5,
            "trust_commitment": 0.5,
            "negative_signals": 0.0,
        }
        normal = compute_score_v2(dims, recency_multiplier=1.0, is_ex_employee=False)
        ex_emp = compute_score_v2(dims, recency_multiplier=1.0, is_ex_employee=True)

        assert ex_emp == normal

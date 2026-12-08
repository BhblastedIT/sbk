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


class TestAdaptiveDecay:
    def test_weekly_contact_shorter_halflife(self):
        ""
        from rq_scoring_v3 import _compute_recency_multiplier





        weekly = _compute_recency_multiplier(30, half_life=14)
        monthly = _compute_recency_multiplier(30, half_life=180)
        assert weekly < monthly, "Weekly contact decays faster at 30 days"

    def test_floor_still_005(self):
        ""
        from rq_scoring_v3 import _compute_recency_multiplier

        result = _compute_recency_multiplier(5000, half_life=7)
        assert result == pytest.approx(0.15)

    def test_daily_contact_fast_decay(self):
        ""
        from rq_scoring_v3 import _compute_recency_multiplier

        result = _compute_recency_multiplier(14, half_life=7)
        assert result == pytest.approx(0.25, abs=0.01)

""










from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))


@pytest.fixture(autouse=True)
def _reset_caches():
    import sbk_config

    sbk_config._decay_config_cache = None
    sbk_config._interaction_weights_cache = None
    yield
    sbk_config._decay_config_cache = None
    sbk_config._interaction_weights_cache = None





class TestDecayFormula:
    def test_half_life_halves_score(self):
        ""
        from rq_temporal_decay import compute_decay

        result = compute_decay(10.0, days_since_last=30, half_life_days=30)
        assert abs(result - 5.0) < 0.01

    def test_two_half_lives_quarters_score(self):
        ""
        from rq_temporal_decay import compute_decay

        result = compute_decay(10.0, days_since_last=60, half_life_days=30)
        assert abs(result - 2.5) < 0.01

    def test_zero_days_no_decay(self):
        ""
        from rq_temporal_decay import compute_decay

        result = compute_decay(8.5, days_since_last=0, half_life_days=30)
        assert result == 8.5

    def test_zero_half_life_no_decay(self):
        ""
        from rq_temporal_decay import compute_decay

        result = compute_decay(8.5, days_since_last=100, half_life_days=0)
        assert result == 8.5





class TestStateTransitions:
    def test_active_within_cadence(self):
        ""
        from rq_temporal_decay import determine_state

        state, reactivated = determine_state(
            days_since_last=5,
            expected_cadence=7,
        )
        assert state == "active"
        assert not reactivated

    def test_cooling_between_2x_and_5x(self):
        ""
        from rq_temporal_decay import determine_state

        state, reactivated = determine_state(
            days_since_last=21,
            expected_cadence=7,
        )
        assert state == "cooling"
        assert not reactivated

    def test_dormant_beyond_5x(self):
        ""
        from rq_temporal_decay import determine_state

        state, reactivated = determine_state(
            days_since_last=50,
            expected_cadence=7,
        )
        assert state == "dormant"
        assert not reactivated

    def test_ended_with_explicit_event(self):
        ""
        from rq_temporal_decay import determine_state

        state, reactivated = determine_state(
            days_since_last=5,
            expected_cadence=7,
            has_explicit_end=True,
        )
        assert state == "ended"
        assert not reactivated

    def test_active_with_infinite_cadence_recent(self):
        ""
        from rq_temporal_decay import determine_state

        state, _ = determine_state(
            days_since_last=10,
            expected_cadence=float("inf"),
        )
        assert state == "active"





class TestReactivation:
    def test_reactivation_from_dormant(self):
        ""
        from rq_temporal_decay import determine_state

        state, reactivated = determine_state(
            days_since_last=2,
            expected_cadence=7,
            previous_state="dormant",
            recent_interaction_count=4,
        )
        assert state == "active"
        assert reactivated

    def test_no_reactivation_insufficient_interactions(self):
        ""
        from rq_temporal_decay import determine_state

        state, reactivated = determine_state(
            days_since_last=50,
            expected_cadence=7,
            previous_state="dormant",
            recent_interaction_count=1,
        )
        assert state == "dormant"
        assert not reactivated





class TestExpectedCadence:
    def test_regular_weekly_cadence(self):
        ""
        from sbk_config import compute_expected_cadence

        now = datetime(2009, 3, 22, tzinfo=UTC)
        dates = [now - timedelta(days=i * 7) for i in range(10)]
        cadence = compute_expected_cadence(dates)
        assert abs(cadence - 7.0) < 0.1

    def test_single_interaction_infinite(self):
        ""
        from sbk_config import compute_expected_cadence

        dates = [datetime(2009, 3, 22, tzinfo=UTC)]
        cadence = compute_expected_cadence(dates)
        assert cadence == float("inf")

    def test_empty_interactions_infinite(self):
        ""
        from sbk_config import compute_expected_cadence

        cadence = compute_expected_cadence([])
        assert cadence == float("inf")





class TestEdgeCases:
    def test_full_decay_analysis(self):
        ""
        from rq_temporal_decay import compute_relationship_decay

        now = datetime(2009, 3, 22, tzinfo=UTC)
        last = datetime(2009, 3, 10, tzinfo=UTC)
        dates = [now - timedelta(days=i * 3) for i in range(10)]

        result = compute_relationship_decay(
            score_at_last_interaction=7.5,
            last_interaction_date=last,
            now=now,
            relationship_type="default",
            interaction_dates=dates,
        )

        assert "decayed_score" in result
        assert "state" in result
        assert "is_reactivation" in result
        assert "days_since_last" in result
        assert "half_life_days" in result
        assert result["half_life_days"] == 30
        assert result["decayed_score"] < 7.5
        assert result["state"] in ("active", "cooling", "dormant", "ended")

    def test_negative_days_treated_as_zero(self):
        ""
        from rq_temporal_decay import compute_decay

        result = compute_decay(10.0, days_since_last=-5, half_life_days=30)
        assert result == 10.0

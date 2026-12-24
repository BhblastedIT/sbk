""














from datetime import date, timedelta

import numpy as np
import pandas as pd
from conftest import xs_decay




class TestAssignTier:
    def test_inner_tier(self):
        assert xs_decay.assign_tier(80) == "inner"
        assert xs_decay.assign_tier(70) == "inner"

    def test_sympathy_tier(self):
        assert xs_decay.assign_tier(60) == "sympathy"
        assert xs_decay.assign_tier(50) == "sympathy"

    def test_affinity_tier(self):
        assert xs_decay.assign_tier(40) == "affinity"
        assert xs_decay.assign_tier(30) == "affinity"

    def test_active_tier(self):
        assert xs_decay.assign_tier(20) == "active"
        assert xs_decay.assign_tier(15) == "active"

    def test_no_tier_below_threshold(self):
        assert xs_decay.assign_tier(14) is None
        assert xs_decay.assign_tier(0) is None

    def test_tier_boundary_exact(self):
        ""
        assert xs_decay.assign_tier(70) == "inner"
        assert xs_decay.assign_tier(50) == "sympathy"
        assert xs_decay.assign_tier(30) == "affinity"
        assert xs_decay.assign_tier(15) == "active"





class TestDecayMath:
    def test_compute_lambda(self):

        lam = xs_decay.compute_lambda(139)
        assert abs(lam - np.log(2) / 139) < 1e-10

    def test_compute_lambda_short_halflife(self):
        lam = xs_decay.compute_lambda(14)
        assert lam > xs_decay.compute_lambda(139)

    def test_decayed_score_zero_days(self):
        ""
        score = xs_decay.compute_decayed_score(80, 0.005, 0)
        assert abs(score - 80) < 1e-10

    def test_decayed_score_halflife(self):
        ""
        half_life = 139
        lam = xs_decay.compute_lambda(half_life)
        score = xs_decay.compute_decayed_score(80, lam, half_life)
        assert abs(score - 40) < 0.1

    def test_decayed_score_decreases(self):
        ""
        lam = xs_decay.compute_lambda(69)
        s1 = xs_decay.compute_decayed_score(50, lam, 10)
        s2 = xs_decay.compute_decayed_score(50, lam, 30)
        assert s1 > s2

    def test_decayed_score_never_negative(self):
        lam = xs_decay.compute_lambda(14)
        score = xs_decay.compute_decayed_score(100, lam, 10000)
        assert score >= 0





class TestComputeEWMA:
    def test_empty_gaps_returns_tier_default(self):
        ""
        result = xs_decay.compute_ewma([], tier="inner")
        assert result == 14

    def test_empty_gaps_active_tier(self):
        result = xs_decay.compute_ewma([], tier="active")
        assert result == 90

    def test_single_gap_uses_tier_default(self):
        ""
        result = xs_decay.compute_ewma([7.0], tier="sympathy")
        assert result == 30

    def test_two_gaps_uses_tier_default(self):
        ""
        result = xs_decay.compute_ewma([10.0, 20.0], tier="affinity")
        assert result == 60

    def test_three_gaps_uses_ewma(self):
        ""
        gaps = [10.0, 20.0, 15.0]
        result = xs_decay.compute_ewma(gaps, tier="inner")


        assert abs(result - 13.6) < 0.1

    def test_many_gaps_ewma(self):
        gaps = [30.0, 28.0, 35.0, 25.0, 30.0]
        result = xs_decay.compute_ewma(gaps, tier="active")
        assert result > xs_decay.MIN_EXPECTED_GAP
        assert result < xs_decay.MAX_EXPECTED_GAP

    def test_floor_enforcement(self):
        ""
        gaps = [1.0, 1.0, 1.0, 1.0, 1.0]
        result = xs_decay.compute_ewma(gaps, tier="inner")
        assert result == xs_decay.MIN_EXPECTED_GAP

    def test_ceiling_enforcement(self):
        ""
        gaps = [400.0, 500.0, 600.0]
        result = xs_decay.compute_ewma(gaps, tier="active")
        assert result == xs_decay.MAX_EXPECTED_GAP

    def test_none_tier_uses_active_default(self):
        result = xs_decay.compute_ewma([], tier=None)
        assert result == 90

    def test_unknown_tier_uses_active_default(self):
        result = xs_decay.compute_ewma([], tier="nonexistent")
        assert result == 90





class TestCleanupState:
    def test_removes_orphans(self):
        state = {
            "p_0001": {"decayed_score": 50, "days_since": 10},
            "p_0002": {"decayed_score": 30, "days_since": 5},
            "valid_pid_1": {"decayed_score": 60, "days_since": 3},
        }
        valid_pids = {"valid_pid_1", "valid_pid_2"}
        cleaned, stats = xs_decay.cleanup_state(state, valid_pids)

        assert "valid_pid_1" in cleaned
        assert "p_0001" not in cleaned
        assert "p_0002" not in cleaned
        assert stats["orphaned"] == 2

    def test_removes_dead_entries(self):
        state = {
            "pid_alive": {"decayed_score": 30, "days_since": 100},
            "pid_dead": {"decayed_score": 0, "days_since": 400},
            "pid_dead2": {"decayed_score": 0, "days_since": 366},
        }
        valid_pids = {"pid_alive", "pid_dead", "pid_dead2"}
        cleaned, stats = xs_decay.cleanup_state(state, valid_pids)

        assert "pid_alive" in cleaned
        assert "pid_dead" not in cleaned
        assert "pid_dead2" not in cleaned
        assert stats["dead"] == 2

    def test_keeps_zero_score_recent(self):
        ""
        state = {
            "pid_recent_zero": {"decayed_score": 0, "days_since": 200},
        }
        valid_pids = {"pid_recent_zero"}
        cleaned, stats = xs_decay.cleanup_state(state, valid_pids)

        assert "pid_recent_zero" in cleaned
        assert stats["dead"] == 0

    def test_empty_state(self):
        cleaned, stats = xs_decay.cleanup_state({}, {"a", "b"})
        assert cleaned == {}
        assert stats["removed"] == 0

    def test_stats_accuracy(self):
        state = {
            "orphan1": {"decayed_score": 10, "days_since": 5},
            "dead1": {"decayed_score": 0, "days_since": 500},
            "keep1": {"decayed_score": 40, "days_since": 10},
        }
        valid_pids = {"dead1", "keep1"}
        cleaned, stats = xs_decay.cleanup_state(state, valid_pids)

        assert stats["total_before"] == 3
        assert stats["total_after"] == 1
        assert stats["orphaned"] == 1
        assert stats["dead"] == 1
        assert stats["removed"] == 2





class TestCleanupCooldowns:
    def test_removes_expired(self):
        today = date.today()
        yesterday = (today - timedelta(days=1)).isoformat()
        tomorrow = (today + timedelta(days=1)).isoformat()
        last_week = (today - timedelta(days=7)).isoformat()

        cooldowns = {
            "pid_expired1": yesterday,
            "pid_expired2": last_week,
            "pid_active": tomorrow,
            "pid_today": today.isoformat(),
        }
        cleaned, removed = xs_decay.cleanup_cooldowns(cooldowns)

        assert "pid_active" in cleaned
        assert "pid_today" in cleaned
        assert "pid_expired1" not in cleaned
        assert "pid_expired2" not in cleaned
        assert removed == 2

    def test_empty_cooldowns(self):
        cleaned, removed = xs_decay.cleanup_cooldowns({})
        assert cleaned == {}
        assert removed == 0

    def test_all_expired(self):
        cooldowns = {
            "a": "2020-01-01",
            "b": "2021-06-15",
        }
        cleaned, removed = xs_decay.cleanup_cooldowns(cooldowns)
        assert len(cleaned) == 0
        assert removed == 2





class TestComputeInterContactGaps:
    def test_simple_gaps(self):
        dates = ["2025-01-01", "2025-01-11", "2025-01-21"]
        gaps = xs_decay.compute_inter_contact_gaps(dates)
        assert gaps == [10.0, 10.0]

    def test_single_date_no_gaps(self):
        gaps = xs_decay.compute_inter_contact_gaps(["2025-01-01"])
        assert gaps == []

    def test_empty_dates_no_gaps(self):
        gaps = xs_decay.compute_inter_contact_gaps([])
        assert gaps == []

    def test_zero_gap_skipped(self):
        ""
        dates = ["2025-01-01", "2025-01-01", "2025-01-10"]
        gaps = xs_decay.compute_inter_contact_gaps(dates)

        assert gaps == [9.0]

    def test_invalid_date_skipped(self):
        dates = ["2025-01-01", "invalid", "2025-01-15"]
        gaps = xs_decay.compute_inter_contact_gaps(dates)


        assert len(gaps) <= 1





class TestGapConstants:
    def test_min_gap_samples_positive(self):
        assert xs_decay.MIN_GAP_SAMPLES >= 2

    def test_default_gaps_cover_all_tiers(self):
        for tier in xs_decay.TIER_ORDER:
            assert tier in xs_decay.DEFAULT_GAP_BY_TIER

    def test_gap_defaults_ordered(self):
        ""
        assert xs_decay.DEFAULT_GAP_BY_TIER["inner"] < xs_decay.DEFAULT_GAP_BY_TIER["sympathy"]
        assert xs_decay.DEFAULT_GAP_BY_TIER["sympathy"] < xs_decay.DEFAULT_GAP_BY_TIER["affinity"]
        assert xs_decay.DEFAULT_GAP_BY_TIER["affinity"] < xs_decay.DEFAULT_GAP_BY_TIER["active"]

    def test_floor_less_than_ceiling(self):
        assert xs_decay.MIN_EXPECTED_GAP < xs_decay.MAX_EXPECTED_GAP





class TestSafeDateStr:
    def test_valid_date(self):
        assert xs_decay._safe_date_str("2025-06-15", "2025-12-31") == "2025-06-15"

    def test_timestamp_truncated(self):
        assert xs_decay._safe_date_str("2025-06-15 14:30:00", "2025-12-31") == "2025-06-15"

    def test_future_date_rejected(self):
        assert xs_decay._safe_date_str("2026-12-31", "2026-02-17") is None

    def test_none_value(self):
        assert xs_decay._safe_date_str(None, "2025-12-31") is None

    def test_nan_value(self):
        assert xs_decay._safe_date_str(float("nan"), "2025-12-31") is None

    def test_invalid_format(self):
        assert xs_decay._safe_date_str("not-a-date", "2025-12-31") is None

    def test_pandas_timestamp(self):
        ts = pd.Timestamp("2025-03-15 10:00:00")
        assert xs_decay._safe_date_str(ts, "2025-12-31") == "2025-03-15"





class TestAddDatesToTimeline:
    def test_adds_valid_dates(self):
        timelines = {}
        xs_decay._add_dates_to_timeline(
            timelines, "pid1", ["2025-01-01", "2025-06-15"], "2025-12-31"
        )
        assert timelines["pid1"] == ["2025-01-01", "2025-06-15"]

    def test_skips_invalid(self):
        timelines = {}
        xs_decay._add_dates_to_timeline(
            timelines, "pid1", [None, float("nan"), "invalid"], "2025-12-31"
        )
        assert "pid1" not in timelines

    def test_appends_to_existing(self):
        timelines = {"pid1": ["2025-01-01"]}
        xs_decay._add_dates_to_timeline(timelines, "pid1", ["2025-02-01"], "2025-12-31")
        assert timelines["pid1"] == ["2025-01-01", "2025-02-01"]





class TestNonHumanFiltering:
    ""

    def test_import_exists(self):
        ""
        assert hasattr(xs_decay, "is_bot_or_service")

    def test_known_bots_detected(self):
        from sbk_config import is_bot_or_service

        assert is_bot_or_service("Slack Bot")
        assert is_bot_or_service("Zapier")
        assert is_bot_or_service("Intercom")
        assert is_bot_or_service("Calendar Notification")

    def test_real_people_pass(self):
        from sbk_config import is_bot_or_service

        assert not is_bot_or_service("Nomedcy Cognomedcy")
        assert not is_bot_or_service("Persona Due")
        assert not is_bot_or_service("Persona Uno")

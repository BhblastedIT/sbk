""








import numpy as np




TIERS = {
    "inner": {"min_score": 70, "capacity": 5, "half_life_days": 139},
    "sympathy": {"min_score": 50, "capacity": 15, "half_life_days": 69},
    "affinity": {"min_score": 30, "capacity": 50, "half_life_days": 35},
    "active": {"min_score": 15, "capacity": 150, "half_life_days": 14},
}
TIER_ORDER = ["inner", "sympathy", "affinity", "active"]

EWMA_ALPHA = 0.3
MIN_GAP_SAMPLES = 3
DEFAULT_GAP_BY_TIER = {"inner": 14, "sympathy": 30, "affinity": 60, "active": 90}
MIN_EXPECTED_GAP = 3
MAX_EXPECTED_GAP = 365


def assign_tier(score: float) -> str | None:
    for tier_name in TIER_ORDER:
        if score >= TIERS[tier_name]["min_score"]:
            return tier_name
    return None


def compute_lambda(half_life_days: float) -> float:
    return np.log(2) / half_life_days


def compute_decayed_score(baseline: float, lambda_val: float, days_elapsed: float) -> float:
    return baseline * np.exp(-lambda_val * days_elapsed)


def compute_ewma(gaps: list[float], tier: str | None = None, alpha: float = EWMA_ALPHA) -> float:
    if len(gaps) < MIN_GAP_SAMPLES:
        raw = float(DEFAULT_GAP_BY_TIER.get(tier or "active", 90))
    else:
        raw = gaps[0]
        for g in gaps[1:]:
            raw = alpha * g + (1 - alpha) * raw
    return max(MIN_EXPECTED_GAP, min(MAX_EXPECTED_GAP, raw))


def cleanup_state(state: dict, valid_pids: set) -> tuple[dict, dict]:
    cleaned = {}
    stats = {"orphaned": 0, "dead": 0, "total_before": len(state)}
    for pid, entry in state.items():
        if pid not in valid_pids:
            stats["orphaned"] += 1
            continue
        if entry.get("decayed_score", 0) == 0 and entry.get("days_since", 0) > 365:
            stats["dead"] += 1
            continue
        cleaned[pid] = entry
    stats["total_after"] = len(cleaned)
    stats["removed"] = stats["total_before"] - stats["total_after"]
    return cleaned, stats


def _safe_date_str(value, today_str: str) -> str | None:
    import pandas as pd

    if pd.isna(value):
        return None
    s = str(value)[:10]
    if len(s) != 10 or s[4] != "-" or s[7] != "-":
        return None
    if s > today_str:
        return None
    return s





class TestAssignTier:
    def test_inner_tier(self):
        assert assign_tier(80) == "inner"

    def test_sympathy_tier(self):
        assert assign_tier(55) == "sympathy"

    def test_affinity_tier(self):
        assert assign_tier(35) == "affinity"

    def test_active_tier(self):
        assert assign_tier(20) == "active"

    def test_below_active_returns_none(self):
        assert assign_tier(10) is None

    def test_exact_boundary(self):
        assert assign_tier(70) == "inner"
        assert assign_tier(50) == "sympathy"
        assert assign_tier(30) == "affinity"
        assert assign_tier(15) == "active"





class TestComputeLambda:
    def test_half_life_property(self):
        ""
        half_life = 30.0
        lam = compute_lambda(half_life)
        result = compute_decayed_score(100.0, lam, half_life)
        assert abs(result - 50.0) < 0.01, f"After half-life, score should be ~50, got {result}"

    def test_no_elapsed_time(self):
        lam = compute_lambda(30.0)
        result = compute_decayed_score(80.0, lam, 0.0)
        assert result == 80.0

    def test_score_decreases_over_time(self):
        lam = compute_lambda(30.0)
        s1 = compute_decayed_score(100.0, lam, 10.0)
        s2 = compute_decayed_score(100.0, lam, 20.0)
        assert s1 > s2 > 0





class TestComputeEwma:
    def test_insufficient_samples_uses_tier_default(self):
        result = compute_ewma([10.0, 20.0], tier="inner")
        assert result == 14.0, f"Insufficient samples should use inner default (14), got {result}"

    def test_sufficient_samples(self):
        gaps = [10.0, 15.0, 20.0, 25.0]
        result = compute_ewma(gaps)
        assert MIN_EXPECTED_GAP <= result <= MAX_EXPECTED_GAP

    def test_clamped_minimum(self):
        ""
        gaps = [0.5, 0.5, 0.5, 0.5]
        result = compute_ewma(gaps)
        assert result == MIN_EXPECTED_GAP

    def test_clamped_maximum(self):
        ""
        gaps = [500.0, 600.0, 700.0, 800.0]
        result = compute_ewma(gaps)
        assert result == MAX_EXPECTED_GAP

    def test_no_tier_uses_active_default(self):
        result = compute_ewma([5.0])
        assert result == 90.0





class TestCleanupState:
    def test_removes_orphaned(self):
        state = {"p1": {"decayed_score": 50}, "p2": {"decayed_score": 60}}
        valid = {"p1"}
        cleaned, stats = cleanup_state(state, valid)
        assert "p1" in cleaned
        assert "p2" not in cleaned
        assert stats["orphaned"] == 1

    def test_removes_dead(self):
        state = {"p1": {"decayed_score": 0, "days_since": 400}}
        valid = {"p1"}
        cleaned, stats = cleanup_state(state, valid)
        assert len(cleaned) == 0
        assert stats["dead"] == 1

    def test_keeps_valid(self):
        state = {"p1": {"decayed_score": 50, "days_since": 10}}
        valid = {"p1"}
        cleaned, stats = cleanup_state(state, valid)
        assert len(cleaned) == 1
        assert stats["removed"] == 0





class TestSafeDateStr:
    def test_valid_date(self):
        assert _safe_date_str("2009-03-15T10:00:00", "2009-04-01") == "2009-03-15"

    def test_future_date_rejected(self):
        assert _safe_date_str("2030-01-01", "2009-04-01") is None

    def test_nan_rejected(self):
        assert _safe_date_str(float("nan"), "2009-04-01") is None

    def test_invalid_format(self):
        assert _safe_date_str("not-a-date", "2009-04-01") is None

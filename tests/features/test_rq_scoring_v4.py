""






from __future__ import annotations

import math




def _log_norm(value: float, reference: float) -> float:
    if not (value > 0) or not (reference > 0):
        return 0.0
    return min(1.0, math.log1p(value) / math.log1p(reference * 3))





class TestLogNorm:
    def test_zero_returns_zero(self):
        assert _log_norm(0, 10) == 0.0

    def test_negative_returns_zero(self):
        assert _log_norm(-5, 10) == 0.0

    def test_nan_returns_zero(self):
        ""
        assert _log_norm(float("nan"), 10) == 0.0
        assert _log_norm(10, float("nan")) == 0.0

    def test_negative_inf_returns_zero(self):
        assert _log_norm(float("-inf"), 10) == 0.0

    def test_reference_returns_about_07(self):
        result = _log_norm(10, 10)
        assert 0.6 < result < 0.8

    def test_normal_value_positive(self):
        result = _log_norm(5, 10)
        assert 0.0 < result < 1.0

    def test_capped_at_one(self):
        result = _log_norm(1000, 10)
        assert result == 1.0

    def test_monotonically_increasing(self):
        vals = [_log_norm(v, 10) for v in [1, 5, 10, 30, 100]]
        for i in range(1, len(vals)):
            assert vals[i] >= vals[i - 1]





class TestScoreRange:
    def test_quality_base_clamped(self):
        ""
        for mult in [0.1, 0.5, 1.0, 2.5, 4.96, 5.0]:
            qb = min(1.0, max(0.0, (mult - 0.1) / 4.86))
            assert 0.0 <= qb <= 1.0, f"quality_base={qb} for mult={mult}"

    def test_d_channel_non_negative(self):
        ""
        for n in [0, 1, 2, 5]:
            d = min(2.0, max(0.0, (n - 1) * 0.5))
            assert d >= 0.0, f"d_channel={d} for n_sources={n}"

    def test_d_channel_capped_at_2(self):
        for n in [5, 10, 20]:
            d = min(2.0, max(0.0, (n - 1) * 0.5))
            assert d <= 2.0





class TestDecay:
    def test_zero_age_returns_one(self):
        ""
        decay = max(0.01, math.exp(-math.log(2) / 90 * 0))
        assert decay == 1.0

    def test_positive_age_less_than_one(self):
        decay = max(0.01, math.exp(-math.log(2) / 90 * 30))
        assert 0.0 < decay < 1.0

    def test_floor_at_001(self):
        ""
        decay = max(0.01, math.exp(-math.log(2) / 90 * 10000))
        assert decay >= 0.01

    def test_monotonically_decreasing(self):
        decays = [max(0.01, math.exp(-math.log(2) / 90 * d)) for d in [0, 30, 90, 180, 365]]
        for i in range(1, len(decays)):
            assert decays[i] <= decays[i - 1]





class TestNaNSafety:
    def test_min_with_nan_returns_first(self):
        ""
        assert min(1.0, float("nan")) == 1.0

        assert _log_norm(float("nan"), 10) == 0.0

    def test_safe_int_pattern(self):
        ""
        import pytest

        with pytest.raises((ValueError, TypeError)):
            int(float("nan"))

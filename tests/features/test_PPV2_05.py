""












from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_LIB_DIR = Path(__file__).resolve().parent.parent.parent / "tools" / "lib"
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

from correlation_engine import (  # noqa: E402
    add_confidence_intervals,
    add_effect_sizes,
    adf_test,
    apply_bh_correction,
    apply_bonferroni,
    classify_effect_size,
    detect_change_points,
    fisher_ci,
    seasonal_decompose,
)




class TestBHCorrection:
    def test_bh_less_conservative_than_bonferroni(self):
        ""
        results = [
            {"correlation_r": 0.4, "p_value": 0.01, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.35, "p_value": 0.02, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.3, "p_value": 0.03, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.25, "p_value": 0.04, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.2, "p_value": 0.05, "method": "spearman", "n_observations": 50},
        ]
        import copy

        bh_results = apply_bh_correction(copy.deepcopy(results), min_r=0.1)
        bonf_results = apply_bonferroni(copy.deepcopy(results), min_r=0.1)

        for bh_r, bonf_r in zip(bh_results, bonf_results):
            assert bh_r["p_adjusted"] <= bonf_r["p_adjusted"]

    def test_bh_single_result(self):
        ""
        results = [
            {"correlation_r": 0.5, "p_value": 0.01, "method": "spearman", "n_observations": 50}
        ]
        bh = apply_bh_correction(results, min_r=0.3)
        assert bh[0]["p_adjusted"] == pytest.approx(0.01)

    def test_bh_nan_p_value(self):
        ""
        results = [
            {"correlation_r": np.nan, "p_value": np.nan, "method": "var", "n_observations": 0}
        ]
        bh = apply_bh_correction(results)
        assert np.isnan(bh[0]["p_adjusted"])
        assert bh[0]["is_significant"] is False

    def test_bh_family_separation(self):
        ""
        results = [
            {"correlation_r": 0.4, "p_value": 0.01, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.35, "p_value": 0.02, "method": "spearman", "n_observations": 50},
            {"correlation_r": np.nan, "p_value": 0.01, "method": "granger", "n_observations": 100},
        ]
        bh = apply_bh_correction(results, min_r=0.1)

        granger_r = [r for r in bh if r["method"] == "granger"][0]
        assert granger_r["p_adjusted"] == pytest.approx(0.01)

    def test_bh_monotonicity(self):
        ""
        results = [
            {"correlation_r": 0.5, "p_value": 0.001, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.4, "p_value": 0.005, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.3, "p_value": 0.01, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.2, "p_value": 0.02, "method": "spearman", "n_observations": 50},
            {"correlation_r": 0.1, "p_value": 0.04, "method": "spearman", "n_observations": 50},
        ]
        bh = apply_bh_correction(results, min_r=0.0)
        sorted_bh = sorted(bh, key=lambda r: r["p_value"])
        for i in range(len(sorted_bh) - 1):
            assert sorted_bh[i]["p_adjusted"] <= sorted_bh[i + 1]["p_adjusted"]





class TestFisherCI:
    def test_ci_perfect_correlation(self):
        ""
        ci_low, ci_high = fisher_ci(0.9, 100)
        assert ci_low > 0.8
        assert ci_high < 1.0
        assert ci_high - ci_low < 0.2

    def test_ci_zero_correlation(self):
        ""
        ci_low, ci_high = fisher_ci(0.0, 100)
        assert ci_low < 0
        assert ci_high > 0
        assert abs(ci_low + ci_high) < 0.01

    def test_ci_small_n_wider(self):
        ""
        ci_small_n = fisher_ci(0.5, 20)
        ci_large_n = fisher_ci(0.5, 200)
        width_small = ci_small_n[1] - ci_small_n[0]
        width_large = ci_large_n[1] - ci_large_n[0]
        assert width_small > width_large

    def test_ci_nan_r(self):
        ""
        ci_low, ci_high = fisher_ci(np.nan, 100)
        assert np.isnan(ci_low)
        assert np.isnan(ci_high)

    def test_ci_insufficient_n(self):
        ""
        ci_low, ci_high = fisher_ci(0.5, 3)
        assert np.isnan(ci_low)
        assert np.isnan(ci_high)

    def test_add_ci_to_results(self):
        ""
        results = [
            {"correlation_r": 0.5, "n_observations": 100, "p_value": 0.01},
            {"correlation_r": np.nan, "n_observations": 0, "p_value": np.nan},
        ]
        updated = add_confidence_intervals(results)
        assert "ci_lower" in updated[0]
        assert "ci_upper" in updated[0]
        assert "ci_width" in updated[0]
        assert not np.isnan(updated[0]["ci_lower"])
        assert np.isnan(updated[1]["ci_lower"])





class TestEffectSize:
    def test_large(self):
        assert classify_effect_size(0.55) == "large"
        assert classify_effect_size(-0.60) == "large"

    def test_medium(self):
        assert classify_effect_size(0.35) == "medium"
        assert classify_effect_size(-0.45) == "medium"

    def test_small(self):
        assert classify_effect_size(0.15) == "small"
        assert classify_effect_size(-0.25) == "small"

    def test_negligible(self):
        assert classify_effect_size(0.05) == "negligible"

    def test_nan(self):
        assert classify_effect_size(np.nan) == "none"

    def test_add_effect_sizes(self):
        ""
        results = [
            {"correlation_r": 0.5},
            {"correlation_r": 0.15},
            {"correlation_r": np.nan},
        ]
        updated = add_effect_sizes(results)
        assert updated[0]["effect_size"] == "large"
        assert updated[1]["effect_size"] == "small"
        assert updated[2]["effect_size"] == "none"





class TestADFTest:
    def test_stationary_series(self):
        ""
        np.random.seed(42)
        series = pd.Series(np.random.randn(200))
        result = adf_test(series)
        assert "error" not in result
        assert result["is_stationary"] is True

    def test_nonstationary_series(self):
        ""
        np.random.seed(42)
        series = pd.Series(np.cumsum(np.random.randn(200)))
        result = adf_test(series)
        assert "error" not in result
        assert result["is_stationary"] is False

    def test_insufficient_data(self):
        ""
        series = pd.Series([1, 2, 3, 4, 5])
        result = adf_test(series)
        assert "error" in result





class TestSTLDecomposition:
    def test_weekly_decomposition(self):
        ""
        np.random.seed(42)
        n = 100
        trend = np.linspace(0, 10, n)
        seasonal = np.sin(np.arange(n) * 2 * np.pi / 7) * 2
        noise = np.random.randn(n) * 0.5
        series = pd.Series(trend + seasonal + noise)

        result = seasonal_decompose(series, period=7)
        assert "error" not in result
        assert len(result["trend"]) == n
        assert len(result["seasonal"]) == n
        assert len(result["residual"]) == n
        assert result["period"] == 7

    def test_insufficient_data(self):
        ""
        series = pd.Series([1, 2, 3, 4, 5])
        result = seasonal_decompose(series, period=7)
        assert "error" in result





class TestChangePointDetection:
    def test_clear_mean_shift(self):
        ""
        np.random.seed(42)
        seg1 = np.random.randn(50) + 0
        seg2 = np.random.randn(50) + 5
        series = pd.Series(np.concatenate([seg1, seg2]))

        result = detect_change_points(series, min_size=14)
        assert "error" not in result
        assert result["n_segments"] >= 2
        assert len(result["breakpoints"]) >= 1

        assert any(40 <= b <= 60 for b in result["breakpoints"])

    def test_no_shift_series(self):
        ""
        np.random.seed(42)
        series = pd.Series(np.random.randn(100))
        result = detect_change_points(series, min_size=14)
        assert "error" not in result

        assert result["n_segments"] >= 1

    def test_insufficient_data(self):
        ""
        series = pd.Series([1, 2, 3, 4, 5])
        result = detect_change_points(series, min_size=14)
        assert "error" in result





class TestExpandedPairs:
    def test_phase1_pairs_count(self):
        ""
        _tools_dir = Path(__file__).resolve().parent.parent.parent / "tools"
        if str(_tools_dir) not in sys.path:
            sys.path.insert(0, str(_tools_dir))

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "xs_l3_correlate",
            _tools_dir / "cross-source" / "xs-l3-correlate.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        assert len(mod.PHASE1_PAIRS) >= 30

    def test_granger_pairs_count(self):
        ""
        _tools_dir = Path(__file__).resolve().parent.parent.parent / "tools"
        if str(_tools_dir) not in sys.path:
            sys.path.insert(0, str(_tools_dir))

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "xs_l3_correlate",
            _tools_dir / "cross-source" / "xs-l3-correlate.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        assert len(mod.PHASE2_GRANGER_PAIRS) >= 9

    def test_var_models_count(self):
        ""
        _tools_dir = Path(__file__).resolve().parent.parent.parent / "tools"
        if str(_tools_dir) not in sys.path:
            sys.path.insert(0, str(_tools_dir))

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "xs_l3_correlate",
            _tools_dir / "cross-source" / "xs-l3-correlate.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        assert len(mod.PHASE2_VAR_MODELS) == 3
        for var_spec in mod.PHASE2_VAR_MODELS:
            assert "name" in var_spec
            assert "targets" in var_spec
            assert "features" in var_spec





class TestOutputSchema:
    def test_correlations_have_new_columns(self):
        ""
        corr_path = Path.home() / ".sbk-data" / "l3" / "performance" / "correlations.parquet"
        if not corr_path.exists():
            pytest.skip("Correlations file not available")

        df = pd.read_parquet(corr_path)
        for col in ["ci_lower", "ci_upper", "ci_width", "effect_size", "correction_method"]:
            assert col in df.columns, f"Missing column: {col}"

    def test_meta_has_diagnostics(self):
        ""
        import json

        meta_path = Path.home() / ".sbk-data" / "l3" / "performance" / "correlation-meta.json"
        if not meta_path.exists():
            pytest.skip("Meta file not available")

        with open(meta_path) as f:
            meta = json.load(f)

        assert "correction_method" in meta
        assert "stationarity" in meta
        assert "change_points" in meta
        assert meta["correction_method"] in ("bonferroni", "bh")

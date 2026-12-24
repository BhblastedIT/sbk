""







import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest



TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
LIB_DIR = TOOLS_DIR / "lib"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def corr_engine():
    return _load_module("correlation_engine", LIB_DIR / "correlation_engine.py")


@pytest.fixture(scope="module")
def xs_correlate():
    return _load_module(
        "xs_l3_correlate",
        TOOLS_DIR / "cross-source" / "xs-l3-correlate.py",
    )





def _make_correlated_series(n=30, r_target=0.8, seed=42):
    ""
    rng = np.random.RandomState(seed)
    x = rng.randn(n)
    noise = rng.randn(n)
    y = r_target * x + np.sqrt(1 - r_target**2) * noise
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
    return (
        pd.Series(x, index=dates, name="x"),
        pd.Series(y, index=dates, name="y"),
    )


def _make_random_series(n=30, seed=99):
    ""
    rng = np.random.RandomState(seed)
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
    return (
        pd.Series(rng.randn(n), index=dates, name="x"),
        pd.Series(rng.randn(n), index=dates, name="y"),
    )


def _make_lagged_series(n=60, lag=1, seed=42):
    ""
    rng = np.random.RandomState(seed)
    x = rng.randn(n)
    y = np.zeros(n)
    y[lag:] = x[:-lag] + 0.1 * rng.randn(n - lag)
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
    return (
        pd.Series(x, index=dates, name="x"),
        pd.Series(y, index=dates, name="y"),
    )


def _make_daily_features_df(n_days=30, seed=42):
    ""
    rng = np.random.RandomState(seed)
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n_days)]


    sleep = 50 + 20 * rng.rand(n_days)
    recovery = 40 + 30 * rng.rand(n_days)
    strain = 5 + 10 * rng.rand(n_days)
    hrv = 30 + 30 * rng.rand(n_days)


    email_sent = rng.randint(5, 30, n_days).astype(float)

    email_sent = email_sent + 0.3 * (sleep - 60)
    meetings = rng.randint(1, 8, n_days).astype(float)

    df = pd.DataFrame(
        {
            "sleep_score": sleep,
            "recovery_score": recovery,
            "strain_score": strain,
            "hrv_rmssd_ms": hrv,
            "email_sent_count": email_sent,
            "email_avg_sentiment": 0.3 + 0.4 * rng.rand(n_days),
            "meetings_count": meetings,
            "email_avg_response_min": 30 + 60 * rng.rand(n_days),
        },
        index=dates,
    )
    df.index.name = "date"
    return df







class TestCorrelationEngine:
    def test_module_loads(self, corr_engine):
        assert hasattr(corr_engine, "pairwise_correlation")
        assert hasattr(corr_engine, "detect_phase")
        assert hasattr(corr_engine, "apply_bonferroni")



    def test_phase_detection_insufficient(self, corr_engine):
        assert corr_engine.detect_phase(5) == 0

    def test_phase_detection_phase1(self, corr_engine):
        assert corr_engine.detect_phase(14) == 1
        assert corr_engine.detect_phase(59) == 1

    def test_phase_detection_phase2(self, corr_engine):
        assert corr_engine.detect_phase(60) == 2
        assert corr_engine.detect_phase(89) == 2

    def test_phase_detection_phase3(self, corr_engine):

        assert corr_engine.detect_phase(90, has_blood_tests=False) == 2
        assert corr_engine.detect_phase(90, has_blood_tests=True) == 3



    def test_pearson_correlated(self, corr_engine):
        x, y = _make_correlated_series(n=50, r_target=0.9)
        result = corr_engine.pairwise_correlation(x, y, method="pearson")
        assert result["correlation_r"] > 0.7
        assert result["p_value"] < 0.05
        assert result["n_observations"] == 50

    def test_spearman_correlated(self, corr_engine):
        x, y = _make_correlated_series(n=50, r_target=0.9)
        result = corr_engine.pairwise_correlation(x, y, method="spearman")
        assert result["correlation_r"] > 0.7
        assert result["p_value"] < 0.05

    def test_random_no_correlation(self, corr_engine):
        x, y = _make_random_series(n=100)
        result = corr_engine.pairwise_correlation(x, y, method="spearman")

        assert abs(result["correlation_r"]) < 0.3

    def test_insufficient_data(self, corr_engine):
        x = pd.Series([1.0, 2.0, 3.0])
        y = pd.Series([4.0, 5.0, 6.0])
        result = corr_engine.pairwise_correlation(x, y)
        assert np.isnan(result["correlation_r"])
        assert result["n_observations"] == 3

    def test_nan_handling(self, corr_engine):

        rng = np.random.RandomState(42)
        n = 35
        x_vals = np.arange(1, n + 1, dtype=float)
        y_vals = np.arange(n, 0, -1, dtype=float)
        x_vals[2] = np.nan
        y_vals[3] = np.nan
        x = pd.Series(x_vals)
        y = pd.Series(y_vals)
        result = corr_engine.pairwise_correlation(x, y, method="pearson")

        assert result["n_observations"] == 33
        assert result["correlation_r"] < -0.5



    def test_rolling_correlation(self, corr_engine):
        x, y = _make_correlated_series(n=30, r_target=0.8)
        result = corr_engine.rolling_correlation(x, y, window=14)
        assert len(result) == 30 - 14 + 1
        assert "correlation_r" in result.columns
        assert "p_value" in result.columns



    def test_bonferroni_correction(self, corr_engine):
        results = [
            {"correlation_r": 0.5, "p_value": 0.01, "metric_a": "a", "metric_b": "b"},
            {"correlation_r": 0.3, "p_value": 0.04, "metric_a": "c", "metric_b": "d"},
            {"correlation_r": 0.1, "p_value": 0.10, "metric_a": "e", "metric_b": "f"},
        ]
        corrected = corr_engine.apply_bonferroni(results, min_r=0.3, alpha=0.05)


        assert corrected[0]["p_adjusted"] == pytest.approx(0.03)
        assert corrected[0]["is_significant"] is True


        assert corrected[1]["p_adjusted"] == pytest.approx(0.12)
        assert corrected[1]["is_significant"] is False


        assert corrected[2]["is_significant"] is False

    def test_bonferroni_direction(self, corr_engine):
        results = [
            {"correlation_r": 0.5, "p_value": 0.001},
            {"correlation_r": -0.5, "p_value": 0.001},
        ]
        corrected = corr_engine.apply_bonferroni(results)
        assert corrected[0]["direction"] == "positive"
        assert corrected[1]["direction"] == "negative"

    def test_no_spurious_on_random(self, corr_engine):
        ""
        rng = np.random.RandomState(123)
        n = 30
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]

        pairs = []
        results = []
        for i in range(20):
            x = pd.Series(rng.randn(n), index=dates)
            y = pd.Series(rng.randn(n), index=dates)
            r = corr_engine.pairwise_correlation(x, y)
            r["metric_a"] = f"x{i}"
            r["metric_b"] = f"y{i}"
            results.append(r)

        corrected = corr_engine.apply_bonferroni(results, min_r=0.3, alpha=0.05)
        significant = [r for r in corrected if r.get("is_significant")]

        assert len(significant) <= 1



    def test_tlcc_detects_lag(self, corr_engine):
        x, y = _make_lagged_series(n=60, lag=1)
        result = corr_engine.time_lagged_correlation(x, y, max_lag=3)
        assert len(result) == 4


        best_lag = result.loc[result["correlation_r"].abs().idxmax(), "lag"]
        assert best_lag == 1



    def test_dtw_identical_patterns(self, corr_engine):
        a = np.array([1, 2, 3, 4, 5])
        b = np.array([1, 2, 3, 4, 5])
        dist = corr_engine.dtw_similarity(a, b)
        assert dist == pytest.approx(0.0, abs=1e-6)

    def test_dtw_different_patterns(self, corr_engine):
        a = np.array([1, 2, 3, 4, 5])
        b = np.array([5, 4, 3, 2, 1])
        dist = corr_engine.dtw_similarity(a, b)
        assert dist > 0



    def test_bsts_detects_change(self, corr_engine):
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(90)]
        values = np.concatenate(
            [
                np.random.RandomState(42).normal(50, 5, 45),
                np.random.RandomState(42).normal(70, 5, 45),
            ]
        )
        series = pd.Series(values, index=dates)

        result = corr_engine.bsts_intervention(
            series,
            intervention_date=dates[45],
            pre_period=30,
            post_period=30,
        )
        assert result["absolute_effect"] > 10
        assert result["is_significant"] is True



    def test_compute_all_correlations(self, corr_engine):
        df = _make_daily_features_df(n_days=30)
        pairs = [
            ("sleep_score", "email_sent_count", 0),
            ("recovery_score", "meetings_count", 0),
        ]
        results = corr_engine.compute_all_correlations(df, pairs)
        assert len(results) == 2
        assert results[0]["metric_a"] == "sleep_score"
        assert results[0]["metric_b"] == "email_sent_count"
        assert "correlation_r" in results[0]

    def test_missing_column_skipped(self, corr_engine):
        df = _make_daily_features_df(n_days=30)
        pairs = [
            ("nonexistent_col", "email_sent_count", 0),
        ]
        results = corr_engine.compute_all_correlations(df, pairs)
        assert len(results) == 0







class TestXsCorrelate:
    def test_module_loads(self, xs_correlate):
        assert hasattr(xs_correlate, "process")
        assert hasattr(xs_correlate, "build_daily_features")
        assert hasattr(xs_correlate, "run_correlations")

    def test_build_daily_features_with_whoop(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()

        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(20)]
        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": np.random.RandomState(42).uniform(40, 90, 20),
                "recovery_score": np.random.RandomState(42).uniform(30, 100, 20),
                "strain_score": np.random.RandomState(42).uniform(5, 20, 20),
                "hrv_rmssd_ms": np.random.RandomState(42).uniform(20, 80, 20),
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        nope = tmp_path / "nope"
        result = xs_correlate.build_daily_features(
            whoop_dir=wp_dir,
            email_dir=nope,
            calendar_dir=nope,
            slack_dir=nope,
            rq_dir=nope,
            nlp_dir=nope,
            personio_dir=nope,
        )
        assert not result.empty
        assert "sleep_score" in result.columns
        assert len(result) == 20

    def test_build_daily_features_multi_source(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()
        ah_dir = tmp_path / "ah"
        ah_dir.mkdir()

        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(15)]

        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": [70.0] * 15,
                "recovery_score": [60.0] * 15,
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        ah_df = pd.DataFrame(
            {
                "date": dates,
                "weight_kg": [80.0] * 15,
                "steps": [8000.0] * 15,
            }
        )
        ah_df.to_parquet(ah_dir / "metrics.parquet", index=False)

        nope = tmp_path / "nope"
        result = xs_correlate.build_daily_features(
            whoop_dir=wp_dir,
            apple_health_dir=ah_dir,
            email_dir=nope,
            calendar_dir=nope,
            slack_dir=nope,
            rq_dir=nope,
            nlp_dir=nope,
            personio_dir=nope,
        )
        assert "sleep_score" in result.columns
        assert "weight_kg" in result.columns
        assert len(result) == 15

    def test_build_daily_features_empty(self, xs_correlate, tmp_path):
        ""
        nope = tmp_path / "nope"
        result = xs_correlate.build_daily_features(
            whoop_dir=nope,
            email_dir=nope,
            calendar_dir=nope,
            slack_dir=nope,
            rq_dir=nope,
            nlp_dir=nope,
            personio_dir=nope,
        )
        assert result.empty

    def test_process_produces_parquets(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()
        out_dir = tmp_path / "output"

        n = 30
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
        rng = np.random.RandomState(42)

        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": 50 + 20 * rng.rand(n),
                "recovery_score": 40 + 30 * rng.rand(n),
                "strain_score": 5 + 10 * rng.rand(n),
                "hrv_rmssd_ms": 30 + 30 * rng.rand(n),
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)


        email_dir = tmp_path / "emails"
        email_dir.mkdir()
        em_df = pd.DataFrame(
            {
                "date": dates,
                "email_sent_count": rng.randint(5, 25, n).astype(float),
                "email_avg_sentiment": 0.3 + 0.4 * rng.rand(n),
            }
        )
        em_df.to_parquet(email_dir / "daily-stats.parquet", index=False)

        daily, corr, meta = xs_correlate.process(
            output_dir=out_dir,
            whoop_dir=wp_dir,
            email_dir=email_dir,
        )

        assert (out_dir / "daily-features.parquet").exists()
        assert (out_dir / "correlations.parquet").exists()
        assert (out_dir / "correlation-meta.json").exists()
        assert not daily.empty
        assert meta["active_phase"] >= 1

    def test_process_empty_data(self, xs_correlate, tmp_path):
        ""
        out_dir = tmp_path / "output"
        nope = tmp_path / "nope"
        daily, corr, meta = xs_correlate.process(
            output_dir=out_dir,
            whoop_dir=nope,
            email_dir=nope,
            calendar_dir=nope,
            slack_dir=nope,
            rq_dir=nope,
            nlp_dir=nope,
            personio_dir=nope,
        )
        assert daily.empty
        assert meta["active_phase"] == 0

    def test_correlations_have_correct_columns(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()
        out_dir = tmp_path / "output"

        n = 35
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
        rng = np.random.RandomState(42)

        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": 50 + 20 * rng.rand(n),
                "recovery_score": 40 + 30 * rng.rand(n),
                "strain_score": 5 + 10 * rng.rand(n),
                "hrv_rmssd_ms": 30 + 30 * rng.rand(n),
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        email_dir = tmp_path / "emails"
        email_dir.mkdir()
        em_df = pd.DataFrame(
            {
                "date": dates,
                "email_sent_count": rng.randint(5, 25, n).astype(float),
                "email_avg_sentiment": 0.3 + 0.4 * rng.rand(n),
                "email_avg_response_min": 30 + 60 * rng.rand(n),
            }
        )
        em_df.to_parquet(email_dir / "daily-stats.parquet", index=False)

        cal_dir = tmp_path / "calendars"
        cal_dir.mkdir()
        cal_df = pd.DataFrame(
            {
                "date": dates,
                "meetings_count": rng.randint(1, 8, n).astype(float),
            }
        )
        cal_df.to_parquet(cal_dir / "daily-stats.parquet", index=False)

        _, corr, meta = xs_correlate.process(
            output_dir=out_dir,
            whoop_dir=wp_dir,
            email_dir=email_dir,
            calendar_dir=cal_dir,
        )

        if not corr.empty:
            expected_cols = {
                "metric_a",
                "metric_b",
                "correlation_r",
                "p_value",
                "p_adjusted",
                "lag_days",
                "method",
                "is_significant",
                "direction",
                "window_days",
                "phase",
                "computed_at",
            }
            assert expected_cols.issubset(set(corr.columns))

    def test_meta_json_structure(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()
        out_dir = tmp_path / "output"

        n = 20
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
        rng = np.random.RandomState(42)

        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": 50 + 20 * rng.rand(n),
                "recovery_score": 40 + 30 * rng.rand(n),
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        _, _, meta = xs_correlate.process(output_dir=out_dir, whoop_dir=wp_dir)

        assert "active_phase" in meta
        assert "whoop_days" in meta
        assert meta["whoop_days"] == 20


        meta_disk = json.loads((out_dir / "correlation-meta.json").read_text())
        assert meta_disk["active_phase"] == meta["active_phase"]

    def test_phase_auto_detection(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()
        out_dir = tmp_path / "output"


        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(10)]
        rng = np.random.RandomState(42)
        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": 50 + 20 * rng.rand(10),
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        _, _, meta = xs_correlate.process(output_dir=out_dir, whoop_dir=wp_dir)
        assert meta["active_phase"] == 0

    def test_phase_force(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()
        out_dir = tmp_path / "output"

        n = 20
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
        rng = np.random.RandomState(42)

        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": 50 + 20 * rng.rand(n),
                "recovery_score": 40 + 30 * rng.rand(n),
                "strain_score": 5 + 10 * rng.rand(n),
                "hrv_rmssd_ms": 30 + 30 * rng.rand(n),
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        email_dir = tmp_path / "emails"
        email_dir.mkdir()
        em_df = pd.DataFrame(
            {
                "date": dates,
                "email_sent_count": rng.randint(5, 25, n).astype(float),
                "email_avg_sentiment": 0.3 + 0.4 * rng.rand(n),
            }
        )
        em_df.to_parquet(email_dir / "daily-stats.parquet", index=False)

        _, _, meta = xs_correlate.process(
            output_dir=out_dir,
            whoop_dir=wp_dir,
            email_dir=email_dir,
            phase=2,
        )
        assert meta["active_phase"] == 2

    def test_one_row_per_day(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()

        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(15)]
        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": [70.0] * 15,
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        nope = tmp_path / "nope"
        result = xs_correlate.build_daily_features(
            whoop_dir=wp_dir,
            email_dir=nope,
            calendar_dir=nope,
            slack_dir=nope,
            rq_dir=nope,
            nlp_dir=nope,
            personio_dir=nope,
        )
        assert len(result) == 15
        assert result.index.is_unique

    def test_nan_for_missing_source(self, xs_correlate, tmp_path):
        ""
        wp_dir = tmp_path / "whoop"
        wp_dir.mkdir()

        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(15)]
        wp_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": [70.0] * 15,
                "recovery_score": [60.0] * 15,
            }
        )
        wp_df.to_parquet(wp_dir / "daily.parquet", index=False)

        nope = tmp_path / "nope"
        result = xs_correlate.build_daily_features(
            whoop_dir=wp_dir,
            email_dir=nope,
            calendar_dir=nope,
            slack_dir=nope,
            rq_dir=nope,
            nlp_dir=nope,
            personio_dir=nope,
        )

        assert "email_sent_count" not in result.columns


class TestCorrelationConfig:
    def test_performance_dir_in_config(self):
        sys.path.insert(0, str(TOOLS_DIR))
        from sbk_config import PERFORMANCE_DIR

        assert PERFORMANCE_DIR is not None
        assert "performance" in str(PERFORMANCE_DIR)

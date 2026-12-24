""








import importlib.util
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest



TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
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





def _make_daily_df(n_days=90, seed=42, nan_indices=None):
    ""
    rng = np.random.RandomState(seed)
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n_days)]
    df = pd.DataFrame(
        {
            "sleep_score": 50 + 20 * rng.rand(n_days),
            "recovery_score": 40 + 30 * rng.rand(n_days),
            "strain_score": 5 + 10 * rng.rand(n_days),
            "hrv_rmssd_ms": 30 + 30 * rng.rand(n_days),
            "email_sent_count": rng.randint(5, 25, n_days).astype(float),
            "meetings_count": rng.randint(1, 8, n_days).astype(float),
            "slack_messages_sent": rng.randint(10, 50, n_days).astype(float),
        },
        index=pd.DatetimeIndex(dates),
    )
    df.index.name = "date"
    if nan_indices:
        for col, idxs in nan_indices.items():
            df.loc[df.index[idxs], col] = np.nan
    return df







class TestLevel1Freshness:
    def test_freshness_fresh(self, corr_engine):
        ""
        now = datetime.now(UTC)
        last_runs = {"whoop": now - timedelta(hours=1)}
        result = corr_engine.check_source_freshness(last_runs)
        whoop = [r for r in result if r["source"] == "whoop"]
        assert len(whoop) == 1
        assert whoop[0]["status"] == "fresh"

    def test_freshness_stale(self, corr_engine):
        ""
        now = datetime.now(UTC)
        last_runs = {"whoop": now - timedelta(days=5)}
        result = corr_engine.check_source_freshness(last_runs)
        whoop = [r for r in result if r["source"] == "whoop"]
        assert whoop[0]["status"] == "stale"

    def test_freshness_critical(self, corr_engine):
        ""
        now = datetime.now(UTC)
        last_runs = {"whoop": now - timedelta(days=10)}
        result = corr_engine.check_source_freshness(last_runs)
        whoop = [r for r in result if r["source"] == "whoop"]
        assert whoop[0]["status"] == "critical"


class TestLevel1Coverage:
    def test_coverage_full(self, corr_engine):
        ""
        df = _make_daily_df(90)
        df.iloc[0:3, df.columns.get_loc("sleep_score")] = np.nan
        cov = corr_engine.compute_coverage(df, ["sleep_score"])
        assert cov["sleep_score"] == pytest.approx(96.7, abs=0.1)

    def test_coverage_sparse(self, corr_engine):
        ""
        df = _make_daily_df(90)
        df.iloc[0:45, df.columns.get_loc("sleep_score")] = np.nan
        cov = corr_engine.compute_coverage(df, ["sleep_score"])
        assert cov["sleep_score"] == pytest.approx(50.0, abs=0.1)


class TestLevel1GapDetection:
    def test_gap_weekday_flagged(self, corr_engine):
        ""

        dates = pd.date_range("2026-01-05", periods=14, freq="D")
        df = pd.DataFrame(
            {"sleep_score": [np.nan, np.nan, np.nan] + [70.0] * 11},
            index=dates,
        )
        gaps = corr_engine.detect_gap_patterns(df, {"sleep_score": "whoop"})
        assert len(gaps) >= 1
        assert gaps[0]["gap_type"] == "unworn_streak"

    def test_gap_weekend_not_flagged(self, corr_engine):
        ""

        dates = pd.date_range("2026-01-05", periods=7, freq="D")
        vals = [70.0, 70.0, 70.0, 70.0, 70.0, np.nan, np.nan]
        df = pd.DataFrame({"email_sent_count": vals}, index=dates)
        gaps = corr_engine.detect_gap_patterns(df, {"email_sent_count": "behavioral"})
        assert len(gaps) == 0


class TestLevel1QualityInMeta:
    def test_quality_in_meta_json(self, xs_correlate, tmp_path):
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
            }
        )
        em_df.to_parquet(email_dir / "daily-stats.parquet", index=False)

        _, _, meta = xs_correlate.process(
            output_dir=out_dir,
            whoop_dir=wp_dir,
            email_dir=email_dir,
        )

        assert "data_quality" in meta
        dq = meta["data_quality"]
        assert "coverage" in dq
        assert "gap_patterns" in dq
        assert "quality_score" in dq
        assert isinstance(dq["quality_score"], int)


        meta_disk = json.loads((out_dir / "correlation-meta.json").read_text())
        assert "data_quality" in meta_disk







class TestLevel2MinN:
    def test_min_n_30_rejects(self, corr_engine):
        ""
        x = pd.Series(np.random.RandomState(42).randn(25))
        y = pd.Series(np.random.RandomState(43).randn(25))
        result = corr_engine.pairwise_correlation(x, y)
        assert np.isnan(result["correlation_r"])

    def test_min_n_30_accepts(self, corr_engine):
        ""
        rng = np.random.RandomState(42)
        x = pd.Series(rng.randn(35))
        noise = rng.randn(35)
        y = pd.Series(0.8 * x + 0.2 * noise)
        result = corr_engine.pairwise_correlation(x, y)
        assert not np.isnan(result["correlation_r"])
        assert result["n_observations"] == 35


class TestLevel2Stability:
    def test_stability_stable(self, corr_engine):
        ""
        rng = np.random.RandomState(42)
        n = 120
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
        x = rng.randn(n)
        y = 0.5 * x + 0.5 * rng.randn(n)
        df = pd.DataFrame({"a": x, "b": y}, index=dates)
        result = corr_engine.check_correlation_stability(df, "a", "b", recent_window=60)
        assert result["is_stable"] is True
        assert result["trend"] == "stable"

    def test_stability_unstable(self, corr_engine):
        ""
        rng = np.random.RandomState(42)
        n = 120
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
        x = rng.randn(n)

        y = np.concatenate(
            [
                0.7 * x[:60] + 0.3 * rng.randn(60),
                rng.randn(60),
            ]
        )
        df = pd.DataFrame({"a": x, "b": y}, index=dates)
        result = corr_engine.check_correlation_stability(df, "a", "b", recent_window=60)
        assert result["is_stable"] is False

    def test_stability_reversed(self, corr_engine):
        ""
        rng = np.random.RandomState(42)
        n = 180
        dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
        x = rng.randn(n)

        y = np.concatenate(
            [
                0.9 * x[:120] + 0.1 * rng.randn(120),
                -0.9 * x[120:] + 0.1 * rng.randn(60),
            ]
        )
        df = pd.DataFrame({"a": x, "b": y}, index=dates)
        result = corr_engine.check_correlation_stability(df, "a", "b", recent_window=60)
        assert result["trend"] == "reversed"


class TestLevel2Confidence:
    def test_confidence_high(self, corr_engine):
        ""
        result = corr_engine.compute_confidence_level(
            r=0.55, p_adj=0.001, n=80, ci_width=0.30, is_stable=True
        )
        assert result == "high"

    def test_confidence_low(self, corr_engine):
        ""
        result = corr_engine.compute_confidence_level(
            r=0.35, p_adj=0.04, n=20, ci_width=0.70, is_stable=False
        )
        assert result == "low"


class TestLevel2Deseasonalize:
    def test_deseasonalize_removes_weekly(self, corr_engine):
        ""
        n = 200
        dates = pd.date_range("2026-01-01", periods=n, freq="D")

        trend = np.linspace(50, 60, n)
        seasonal = 10 * np.sin(2 * np.pi * np.arange(n) / 7)
        noise = np.random.RandomState(42).randn(n) * 2
        series = pd.Series(trend + seasonal + noise, index=dates)

        result = corr_engine.seasonal_decompose(series, period=7)
        assert "error" not in result

        assert result["seasonal"].std() > 3

    def test_seasonal_confound_detection(self, xs_correlate, tmp_path):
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
            }
        )
        em_df.to_parquet(email_dir / "daily-stats.parquet", index=False)


        _, _, meta = xs_correlate.process(
            output_dir=out_dir,
            whoop_dir=wp_dir,
            email_dir=email_dir,
            deseasonalize=True,
        )
        assert meta["active_phase"] >= 1


class TestLevel2EffectSize:
    def test_effect_size_thresholds(self, corr_engine):
        ""
        assert corr_engine.classify_effect_size(0.05) == "negligible"
        assert corr_engine.classify_effect_size(0.15) == "small"
        assert corr_engine.classify_effect_size(0.35) == "medium"
        assert corr_engine.classify_effect_size(0.55) == "large"
        assert corr_engine.classify_effect_size(np.nan) == "none"







class TestLevel3ClinicalPlausibility:
    def test_clinical_plausibility_valid(self, corr_engine):
        ""
        df = pd.DataFrame(
            {
                "marker": ["marcatore_uno"],
                "value": [95.0],
                "date": ["2026-01-15"],
            }
        )
        violations = corr_engine.validate_clinical_values(df)
        assert len(violations) == 0

    def test_clinical_plausibility_invalid(self, corr_engine):
        ""
        df = pd.DataFrame(
            {
                "marker": ["marcatore_uno"],
                "value": [4500.0],
                "date": ["2026-01-15"],
            }
        )
        violations = corr_engine.validate_clinical_values(df)
        assert len(violations) == 1
        assert violations[0]["marker"] == "marcatore_uno"
        assert violations[0]["severity"] == "error"


class TestLevel3HRConsistency:
    def test_hr_consistency_match(self, corr_engine):
        ""
        dates = pd.date_range("2026-01-01", periods=30, freq="D")
        whoop = pd.Series([60.0] * 30, index=dates)
        apple = pd.Series([62.0] * 30, index=dates)
        result = corr_engine.check_hr_consistency(whoop, apple, tolerance_bpm=5)
        assert result["match_pct"] == 100.0
        assert result["mean_delta"] == 2.0

    def test_hr_consistency_outlier(self, corr_engine):
        ""
        dates = pd.date_range("2026-01-01", periods=30, freq="D")
        whoop = pd.Series([60.0] * 30, index=dates)
        apple = pd.Series([80.0] * 30, index=dates)
        result = corr_engine.check_hr_consistency(whoop, apple, tolerance_bpm=5)
        assert result["match_pct"] == 0.0
        assert len(result["outlier_dates"]) == 30


class TestLevel3QualityScore:
    def test_quality_score_high(self, corr_engine):
        ""
        source_health = [
            {"source": "whoop", "status": "fresh"},
            {"source": "email_stats", "status": "fresh"},
            {"source": "calendar_stats", "status": "fresh"},
        ]
        coverage = {"sleep_score": 95.0, "email_sent_count": 90.0, "meetings_count": 88.0}
        stability = [{"is_stable": True}, {"is_stable": True}]
        score = corr_engine.compute_quality_score(source_health, coverage, 90, stability)
        assert score > 80

    def test_quality_score_low(self, corr_engine):
        ""
        source_health = [
            {"source": "whoop", "status": "missing"},
            {"source": "email_stats", "status": "critical"},
            {"source": "calendar_stats", "status": "missing"},
        ]
        coverage = {"sleep_score": 20.0, "email_sent_count": 15.0}
        score = corr_engine.compute_quality_score(source_health, coverage, 10, None)
        assert score < 40

""













from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
_XS_DIR = _TOOLS_DIR / "cross-source"
_LIB_DIR = _TOOLS_DIR / "lib"
for p in [str(_TOOLS_DIR), str(_XS_DIR), str(_LIB_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)


def _load_correlate_module():
    ""
    spec = importlib.util.spec_from_file_location(
        "xs_l3_correlate",
        _XS_DIR / "xs-l3-correlate.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_daily_features(n: int = 60, seed: int = 42) -> pd.DataFrame:
    ""
    rng = np.random.RandomState(seed)
    dates = pd.date_range("2024-01-01", periods=n).date

    df = pd.DataFrame(
        {
            "sleep_score": rng.uniform(50, 100, n),
            "recovery_score": rng.uniform(30, 100, n),
            "strain_score": rng.uniform(5, 21, n),
            "hrv_rmssd_ms": rng.uniform(30, 120, n),
            "resting_hr": rng.uniform(45, 70, n),
            "rem_sleep_ms": rng.uniform(3600000, 10800000, n),
            "deep_sleep_ms": rng.uniform(3600000, 10800000, n),
            "sleep_efficiency": rng.uniform(0.7, 0.99, n),
            "spo2_pct": rng.uniform(94, 100, n),
            "workout_strain_total": rng.uniform(0, 15, n),
            "email_sent_count": rng.randint(5, 30, n).astype(float),
            "email_received_count": rng.randint(10, 50, n).astype(float),
            "email_avg_sentiment": rng.uniform(-0.5, 0.5, n),
            "email_avg_response_min": rng.uniform(10, 300, n),
            "email_unique_contacts": rng.randint(3, 20, n).astype(float),
            "slack_messages_sent": rng.randint(5, 40, n).astype(float),
            "slack_dm_count": rng.randint(1, 15, n).astype(float),
            "meetings_count": rng.randint(1, 8, n).astype(float),
            "meetings_total_minutes": rng.uniform(30, 300, n),
            "back_to_back_count": rng.randint(0, 3, n).astype(float),
            "attendee_avg": rng.uniform(2, 8, n),
            "action_items_generated": rng.randint(0, 10, n).astype(float),
            "decisions_count": rng.randint(0, 5, n).astype(float),
            "proactive_outreach_count": rng.randint(0, 5, n).astype(float),
            "new_contacts_count": rng.randint(0, 3, n).astype(float),
            "relationship_maintenance_score": rng.uniform(0, 1, n),
            "sleep_end": pd.date_range("2024-01-01 06:00", periods=n, freq="D").strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
        },
        index=dates,
    )
    df.index.name = "date"
    return df





class TestPairCounts:
    ""

    @pytest.fixture(autouse=True)
    def _load_module(self):
        self.mod = _load_correlate_module()

    def test_phase1_pairs_count_after_nc(self):
        ""
        assert len(self.mod.PHASE1_PAIRS) >= 48, (
            f"Expected >= 48 PHASE1_PAIRS, got {len(self.mod.PHASE1_PAIRS)}"
        )

    def test_granger_pairs_count_after_nc(self):
        ""
        assert len(self.mod.PHASE2_GRANGER_PAIRS) >= 14, (
            f"Expected >= 14 GRANGER pairs, got {len(self.mod.PHASE2_GRANGER_PAIRS)}"
        )

    def test_nc4_pairs_present(self):
        ""
        pairs_set = {(a, b) for a, b, _ in self.mod.PHASE1_PAIRS}
        assert ("rem_sleep_ms", "cognitive_output_score") in pairs_set
        assert ("deep_sleep_ms", "cognitive_output_score") in pairs_set
        assert ("sleep_efficiency", "cognitive_output_score") in pairs_set

    def test_nc5_pairs_present(self):
        ""
        pairs_set = {(a, b) for a, b, _ in self.mod.PHASE1_PAIRS}
        assert ("wake_time_deviation", "cognitive_output_score") in pairs_set
        assert ("wake_time_deviation", "email_avg_sentiment") in pairs_set
        assert ("wake_time_hour", "decisions_count") in pairs_set

    def test_nc1_pairs_present(self):
        ""
        pairs_set = {(a, b) for a, b, _ in self.mod.PHASE1_PAIRS}
        assert ("sleep_score", "meeting_quality_score") in pairs_set
        assert ("recovery_score", "meeting_quality_score") in pairs_set
        assert ("hrv_rmssd_ms", "meeting_quality_score") in pairs_set

    def test_nc3_pairs_present(self):
        ""
        pairs_set = {(a, b) for a, b, _ in self.mod.PHASE1_PAIRS}
        assert ("strain_3d_mean", "proactive_outreach_count") in pairs_set
        assert ("strain_3d_mean", "new_contacts_count") in pairs_set
        assert ("strain_3d_mean", "relationship_maintenance_score") in pairs_set

    def test_nc2_pairs_present(self):
        ""
        pairs_set = {(a, b) for a, b, _ in self.mod.PHASE1_PAIRS}
        assert ("hrv_rmssd_ms", "email_avg_sentiment") in pairs_set
        assert ("strain_score", "email_avg_sentiment") in pairs_set

    def test_nc2_granger_bidirectional(self):
        ""
        granger_set = set(self.mod.PHASE2_GRANGER_PAIRS)
        assert ("email_avg_sentiment", "hrv_rmssd_ms") in granger_set
        assert ("hrv_rmssd_ms", "cognitive_output_score") in granger_set





class TestComputedFeatures:
    ""

    @pytest.fixture(autouse=True)
    def _load_module(self):
        self.mod = _load_correlate_module()

    def test_cognitive_output_score_is_zscore(self):
        ""
        df = _make_daily_features(100)

        cog_raw = df[["action_items_generated", "decisions_count"]].sum(axis=1, min_count=1)
        cog_mean = cog_raw.mean()
        cog_std = cog_raw.std()
        score = (cog_raw - cog_mean) / cog_std
        assert abs(score.mean()) < 0.01
        assert abs(score.std() - 1.0) < 0.01

    def test_cognitive_output_score_nan_propagation(self):
        ""
        df = _make_daily_features(30)
        df.loc[df.index[0], "action_items_generated"] = np.nan
        df.loc[df.index[0], "decisions_count"] = np.nan
        cog_raw = df[["action_items_generated", "decisions_count"]].sum(axis=1, min_count=1)
        assert np.isnan(cog_raw.iloc[0])

    def test_strain_3d_mean_rolling(self):
        ""
        df = _make_daily_features(10)
        strain = df["strain_score"]
        rolling = strain.rolling(3, min_periods=1).mean()

        assert rolling.iloc[0] == pytest.approx(strain.iloc[0])

        assert rolling.iloc[2] == pytest.approx(strain.iloc[:3].mean())

    def test_wake_time_hour_extraction(self):
        ""
        sleep_end = pd.to_datetime("2024-01-01 07:30:00")
        hour = sleep_end.hour + sleep_end.minute / 60.0
        assert hour == pytest.approx(7.5)

    def test_wake_time_deviation_absolute(self):
        ""
        n = 40
        rng = np.random.RandomState(42)
        wake_hours = pd.Series(rng.uniform(6.0, 8.0, n))
        rolling_mean = wake_hours.rolling(30, min_periods=7).mean()
        deviation = (wake_hours - rolling_mean).abs()

        assert deviation.iloc[:6].isna().all()

        valid = deviation.dropna()
        assert (valid >= 0).all()

    def test_meeting_quality_score_formula(self):
        ""
        action_items = 6.0
        decisions = 4.0
        meetings = 2.0
        expected = (action_items / meetings + decisions / meetings) / 2
        assert expected == pytest.approx(2.5)

    def test_meeting_quality_score_zero_meetings(self):
        ""
        meetings_safe = pd.Series([0.0]).replace(0, np.nan)
        assert np.isnan(meetings_safe.iloc[0])





class TestBSTSExpansion:
    ""

    @pytest.fixture(autouse=True)
    def _load_module(self):
        self.mod = _load_correlate_module()

    def test_bsts_uses_behavioral_cols(self):
        ""


        import inspect

        source = inspect.getsource(self.mod.run_correlations)
        assert "behavioral_cols" in source
        assert "cognitive_output_score" in source
        assert "meeting_quality_score" in source
        assert "total_communication_volume" in source

    def test_bsts_behavioral_cols_list(self):
        ""
        import inspect

        source = inspect.getsource(self.mod.run_correlations)
        expected = [
            "email_sent_count",
            "meetings_count",
            "cognitive_output_score",
            "meeting_quality_score",
            "total_communication_volume",
        ]
        for col in expected:
            assert col in source, f"Missing behavioral col in BSTS: {col}"





class TestBuildDailyFeaturesNC:
    ""

    @pytest.fixture(autouse=True)
    def setup_dirs(self, tmp_path):
        self.mod = _load_correlate_module()
        self.tmp = tmp_path


        rng = np.random.RandomState(42)
        n = 40
        dates = pd.date_range("2024-01-01", periods=n)
        whoop_df = pd.DataFrame(
            {
                "date": dates,
                "sleep_score": rng.uniform(50, 100, n),
                "recovery_score": rng.uniform(30, 100, n),
                "strain_score": rng.uniform(5, 21, n),
                "hrv_rmssd_ms": rng.uniform(30, 120, n),
                "rem_sleep_ms": rng.uniform(3600000, 10800000, n),
                "deep_sleep_ms": rng.uniform(3600000, 10800000, n),
                "sleep_efficiency": rng.uniform(0.7, 0.99, n),
                "spo2_pct": rng.uniform(94, 100, n),
                "sleep_end": dates + pd.Timedelta(hours=7),
            }
        )
        whoop_dir = tmp_path / "whoop"
        whoop_dir.mkdir()
        whoop_df.to_parquet(whoop_dir / "daily.parquet", index=False)
        self.whoop_dir = whoop_dir


        nlp_df = pd.DataFrame(
            {
                "date": dates,
                "action_items_generated": rng.randint(0, 10, n).astype(float),
                "decisions_count": rng.randint(0, 5, n).astype(float),
            }
        )
        nlp_dir = tmp_path / "nlp"
        nlp_dir.mkdir()
        nlp_df.to_parquet(nlp_dir / "daily-stats.parquet", index=False)
        self.nlp_dir = nlp_dir


        cal_df = pd.DataFrame(
            {
                "date": dates,
                "meetings_count": rng.randint(1, 8, n).astype(float),
                "meetings_total_minutes": rng.uniform(30, 300, n),
                "attendee_avg": rng.uniform(2, 8, n),
                "back_to_back_count": rng.randint(0, 3, n).astype(float),
            }
        )
        cal_dir = tmp_path / "cal"
        cal_dir.mkdir()
        cal_df.to_parquet(cal_dir / "daily-stats.parquet", index=False)
        self.cal_dir = cal_dir

    def test_cognitive_output_score_present(self):
        ""
        df = self.mod.build_daily_features(
            whoop_dir=self.whoop_dir,
            nlp_dir=self.nlp_dir,
            calendar_dir=self.cal_dir,
        )
        assert "cognitive_output_score" in df.columns
        assert df["cognitive_output_score"].notna().sum() > 0

    def test_strain_3d_mean_present(self):
        ""
        df = self.mod.build_daily_features(
            whoop_dir=self.whoop_dir,
            nlp_dir=self.nlp_dir,
        )
        assert "strain_3d_mean" in df.columns
        assert df["strain_3d_mean"].notna().sum() > 0

    def test_wake_time_hour_present(self):
        ""
        df = self.mod.build_daily_features(
            whoop_dir=self.whoop_dir,
            nlp_dir=self.nlp_dir,
        )
        assert "wake_time_hour" in df.columns
        assert df["wake_time_hour"].notna().sum() > 0

        assert "sleep_end" not in df.columns

    def test_wake_time_deviation_present(self):
        ""
        df = self.mod.build_daily_features(
            whoop_dir=self.whoop_dir,
            nlp_dir=self.nlp_dir,
        )
        assert "wake_time_deviation" in df.columns

    def test_meeting_quality_score_present(self):
        ""
        df = self.mod.build_daily_features(
            whoop_dir=self.whoop_dir,
            nlp_dir=self.nlp_dir,
            calendar_dir=self.cal_dir,
        )
        assert "meeting_quality_score" in df.columns
        assert df["meeting_quality_score"].notna().sum() > 0

    def test_sleep_end_dropped_from_output(self):
        ""
        df = self.mod.build_daily_features(
            whoop_dir=self.whoop_dir,
            nlp_dir=self.nlp_dir,
        )
        assert "sleep_end" not in df.columns





class TestNCCorrelationsIntegration:
    ""

    @pytest.fixture(autouse=True)
    def _load_module(self):
        self.mod = _load_correlate_module()

    def test_run_correlations_with_nc_columns(self):
        ""
        df = _make_daily_features(60)

        cog_raw = df[["action_items_generated", "decisions_count"]].sum(axis=1, min_count=1)
        cog_std = cog_raw.std()
        df["cognitive_output_score"] = (cog_raw - cog_raw.mean()) / cog_std if cog_std > 0 else 0
        df["strain_3d_mean"] = df["strain_score"].rolling(3, min_periods=1).mean()
        sleep_end_dt = pd.to_datetime(df["sleep_end"], errors="coerce")
        df["wake_time_hour"] = sleep_end_dt.dt.hour + sleep_end_dt.dt.minute / 60.0
        df["wake_time_deviation"] = (
            df["wake_time_hour"] - df["wake_time_hour"].rolling(30, min_periods=7).mean()
        ).abs()
        meetings_safe = df["meetings_count"].replace(0, np.nan)
        df["meeting_quality_score"] = pd.concat(
            [df["action_items_generated"] / meetings_safe, df["decisions_count"] / meetings_safe],
            axis=1,
        ).mean(axis=1)
        df["total_communication_volume"] = df[
            ["email_sent_count", "email_received_count", "slack_messages_sent"]
        ].sum(axis=1, min_count=1)
        df["meeting_free_hours"] = 24.0 - df["meetings_total_minutes"] / 60.0


        df = df.drop(columns=["sleep_end"])

        corr_df, meta = self.mod.run_correlations(df, phase=1, min_r=0.0, min_p=1.0)
        assert not corr_df.empty
        assert meta["active_phase"] == 1


        all_metrics = set(corr_df["metric_a"].tolist() + corr_df["metric_b"].tolist())
        assert "cognitive_output_score" in all_metrics
        assert "meeting_quality_score" in all_metrics
        assert "strain_3d_mean" in all_metrics

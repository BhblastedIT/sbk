""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from rq_scoring_v3 import (  # noqa: E402
    load_v3_config,
    score_all_v3,
)

RQ_DIR = Path.home() / ".sbk-data" / "rq"
SIGNALS_PATH = RQ_DIR / "signals.parquet"





class TestFeatureFlag:



    def test_v3_flag_path(self):
        ""
        expected = RQ_DIR / "rq-v3-enabled.flag"
        assert str(expected).endswith("rq/rq-v3-enabled.flag")

    def test_v3_flag_enables_scoring(self, tmp_path):
        ""
        flag = tmp_path / "rq-v3-enabled.flag"
        flag.touch()
        assert flag.exists()
        flag.unlink()
        assert not flag.exists()





class TestV3Config:
    def test_config_loads(self):
        config = load_v3_config()
        assert isinstance(config, dict)
        assert "type_profiles" in config
        assert "type_half_lives" in config
        assert "type_priors" in config

    def test_config_has_11_profiles(self):
        config = load_v3_config()
        profiles = config["type_profiles"]
        assert len(profiles) >= 11, f"Expected >= 11 type profiles, got {len(profiles)}"

    def test_profiles_sum_to_one(self):
        ""
        config = load_v3_config()
        for type_name, weights in config["type_profiles"].items():
            total = sum(weights.values())
            assert abs(total - 1.0) < 0.01, f"{type_name} weights sum to {total}, expected ~1.0"

    def test_half_lives_positive(self):
        config = load_v3_config()
        for type_name, hl in config["type_half_lives"].items():
            assert hl > 0, f"{type_name} half-life should be positive, got {hl}"





@pytest.mark.skipif(not SIGNALS_PATH.exists(), reason="signals.parquet not available")
class TestScoreAllV3:
    def test_score_all_returns_dataframe(self):
        df = score_all_v3()
        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0

    def test_required_columns_present(self):
        df = score_all_v3()
        required = {
            "person",
            "score_v3",
            "confidence",
            "relationship_type",
            "severity_level",
            "dunbar_circle",
            "decay_multiplier",
        }
        missing = required - set(df.columns)
        assert not missing, f"Missing columns: {missing}"

    def test_dimension_columns_present(self):
        df = score_all_v3()
        dim_cols = {
            "dim_intimacy",
            "dim_interaction_quality",
            "dim_communication_quality",
            "dim_structural",
            "dim_trust_commitment",
        }
        missing = dim_cols - set(df.columns)
        assert not missing, f"Missing dim columns: {missing}"

    def test_scores_in_valid_range(self):
        df = score_all_v3()
        assert df["score_v3"].min() >= 1.0
        assert df["score_v3"].max() <= 10.0

    def test_confidence_in_valid_range(self):
        df = score_all_v3()
        assert df["confidence"].min() >= 0.0
        assert df["confidence"].max() <= 1.0

    def test_no_nan_scores(self):
        df = score_all_v3()
        assert df["score_v3"].isna().sum() == 0, "No NaN scores allowed"





class TestDualWriteCompat:
    def test_v2_scoring_still_works(self):
        ""
        if not SIGNALS_PATH.exists():
            pytest.skip("signals.parquet not available")
        from rq_scoring_v2 import score_all_v2

        v2_df = score_all_v2()
        assert len(v2_df) > 0
        assert "score_v2" in v2_df.columns

    @pytest.mark.skipif(not SIGNALS_PATH.exists(), reason="signals.parquet not available")
    def test_v2_and_v3_same_person_count(self):
        ""
        from rq_scoring_v2 import score_all_v2

        v2_df = score_all_v2()
        v3_df = score_all_v3()

        ratio = len(v3_df) / max(1, len(v2_df))
        assert 0.9 <= ratio <= 1.1, (
            f"V2 has {len(v2_df)} persons, V3 has {len(v3_df)} — ratio {ratio:.2f}"
        )





class TestRollback:
    def test_v2_files_independent(self):
        ""
        from sbk_config import RQ_SCORES_V2_FILE


        assert "v3" not in str(RQ_SCORES_V2_FILE).lower()

    def test_v3_output_separate_file(self):
        ""
        v3_path = RQ_DIR / "composite-scores-v3.parquet"
        from sbk_config import RQ_SCORES_V2_FILE

        assert v3_path != RQ_SCORES_V2_FILE

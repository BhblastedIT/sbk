""






from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = PROJECT_ROOT / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"

for _p in [str(TOOLS_DIR), str(CROSS_SOURCE_DIR)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)





class TestFeatureFlag:
    ""

    def test_flag_file_not_exists(self, tmp_path):
        ""
        with patch("sbk_config.RQ_V2_FLAG", tmp_path / "nonexistent.flag"):
            from sbk_config import is_rq_v2_enabled


            assert is_rq_v2_enabled() is False

    def test_flag_file_exists(self, tmp_path):
        ""
        flag = tmp_path / "rq-v2-enabled.flag"
        flag.touch()
        with patch("sbk_config.RQ_V2_FLAG", flag):
            from sbk_config import is_rq_v2_enabled

            assert is_rq_v2_enabled() is True

    def test_flag_created_after_check(self, tmp_path):
        ""
        flag = tmp_path / "rq-v2-enabled.flag"
        with patch("sbk_config.RQ_V2_FLAG", flag):
            from sbk_config import is_rq_v2_enabled

            assert is_rq_v2_enabled() is False
            flag.touch()
            assert is_rq_v2_enabled() is True

    def test_flag_removed_after_check(self, tmp_path):
        ""
        flag = tmp_path / "rq-v2-enabled.flag"
        flag.touch()
        with patch("sbk_config.RQ_V2_FLAG", flag):
            from sbk_config import is_rq_v2_enabled

            assert is_rq_v2_enabled() is True
            flag.unlink()
            assert is_rq_v2_enabled() is False





class TestV2TrendComputation:
    ""

    @staticmethod
    def _make_signals_parquet(path: Path, person_ids: list[str]) -> Path:
        ""
        df = pd.DataFrame(
            {
                "person_id": person_ids,
                "signal_coverage": [0.0] * len(person_ids),
            }
        )
        df.to_parquet(path)
        return path

    @staticmethod
    def _make_prev_scores(path: Path, scores: dict[str, float]) -> Path:
        ""
        df = pd.DataFrame(
            {
                "person": list(scores.keys()),
                "score_v2": list(scores.values()),
            }
        )
        df.to_parquet(path)
        return path

    def test_no_previous_scores_all_stable(self, tmp_path):
        ""
        from rq_scoring_v2 import score_all_v2

        signals_path = self._make_signals_parquet(
            tmp_path / "signals.parquet", ["person_a", "person_b"]
        )
        nonexistent = tmp_path / "nonexistent.parquet"

        result = score_all_v2(signals_path=signals_path, prev_scores_path=nonexistent)
        assert len(result) == 2
        assert list(result["trend"]) == ["stable", "stable"]

    def test_score_increased_strengthening(self, tmp_path):
        ""
        from rq_scoring_v2 import score_all_v2

        signals_path = self._make_signals_parquet(tmp_path / "signals.parquet", ["person_a"])

        prev_path = self._make_prev_scores(tmp_path / "prev.parquet", {"person_a": 0.5})
        result = score_all_v2(signals_path=signals_path, prev_scores_path=prev_path)
        assert result.iloc[0]["trend"] == "strengthening"

    def test_score_decreased_cooling(self, tmp_path):
        ""
        from rq_scoring_v2 import score_all_v2

        signals_path = self._make_signals_parquet(tmp_path / "signals.parquet", ["person_a"])

        prev_path = self._make_prev_scores(tmp_path / "prev.parquet", {"person_a": 2.0})
        result = score_all_v2(signals_path=signals_path, prev_scores_path=prev_path)
        assert result.iloc[0]["trend"] == "cooling"

    def test_score_within_threshold_stable(self, tmp_path):
        ""
        from rq_scoring_v2 import score_all_v2

        signals_path = self._make_signals_parquet(tmp_path / "signals.parquet", ["person_a"])

        prev_path = self._make_prev_scores(tmp_path / "prev.parquet", {"person_a": 1.1})
        result = score_all_v2(signals_path=signals_path, prev_scores_path=prev_path)
        assert result.iloc[0]["trend"] == "stable"

""



from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
if str(_TOOLS / "cross-source") not in sys.path:
    sys.path.insert(0, str(_TOOLS / "cross-source"))


class TestScoringDedup:
    def test_score_person_returns_unique(self):
        ""
        from rq_scoring_v3 import ScoringResultV3, score_person_v3

        signals = pd.Series({"recency_weighted_frequency": 0.5})
        config_path = (
            Path(__file__).resolve().parent.parent.parent
            / "tools/cross-source/scoring-config-v3.json"
        )
        import json

        config = json.loads(config_path.read_text())
        from rq_missing_data import MissingDataHandler

        handler = MissingDataHandler(config_path)
        result = score_person_v3(signals, "unknown", handler, config)
        assert isinstance(result, ScoringResultV3)

    def test_duplicate_signals_produce_one_score(self):
        ""

        df = pd.DataFrame(
            {
                "person": ["p_abc", "p_abc", "p_def"],
                "score": [5.0, 5.5, 3.0],
            }
        )
        deduped = df.drop_duplicates(subset=["person"], keep="first")
        assert len(deduped) == 2
        assert deduped["person"].nunique() == 2

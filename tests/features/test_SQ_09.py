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


class TestInteractionDedup:
    def test_drop_duplicates_after_explode(self):
        ""
        df = pd.DataFrame(
            {
                "source": ["email", "email", "email", "slack"],
                "interaction_id": ["e1", "e1", "e2", "s1"],
                "to_addr": [
                    "anomesqd@x-com.example",
                    "anomesqd@x-com.example",
                    "anomesqd@x-com.example",
                    "bnomesqe",
                ],
                "weight": [1.0, 1.0, 0.5, 0.8],
            }
        )
        deduped = df.drop_duplicates(subset=["source", "interaction_id", "to_addr"], keep="first")
        assert len(deduped) == 3

    def test_different_recipients_not_deduped(self):
        ""
        df = pd.DataFrame(
            {
                "source": ["email", "email"],
                "interaction_id": ["e1", "e1"],
                "to_addr": ["anomesqd@x-com.example", "bnomesqe@y-com.example"],
                "weight": [1.0, 0.5],
            }
        )
        deduped = df.drop_duplicates(subset=["source", "interaction_id", "to_addr"], keep="first")
        assert len(deduped) == 2

    def test_cc_aggregation_concept(self):
        ""
        df = pd.DataFrame(
            {
                "to_addr": ["anomesqd", "anomesqd", "anomesqd", "bnomesqe"],
                "date": pd.to_datetime(["2009-03-01", "2009-03-01", "2009-03-02", "2009-03-01"]),
                "interaction_type": [
                    "cc_internal_team",
                    "cc_internal_team",
                    "cc_internal_team",
                    "direct_1to1",
                ],
                "weight": [0.04, 0.04, 0.04, 1.0],
            }
        )

        cc_mask = df["interaction_type"].str.startswith("cc_")
        cc_df = df[cc_mask]
        cc_agg = (
            cc_df.groupby(["to_addr", cc_df["date"].dt.date]).agg({"weight": "max"}).reset_index()
        )

        assert len(cc_agg) == 2

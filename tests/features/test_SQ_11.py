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


class TestTypeHistory:
    def test_append_type_history(self, tmp_path):
        ""
        history_path = tmp_path / "type-history.parquet"


        t1 = pd.DataFrame(
            {
                "person_id": ["p_a", "p_b"],
                "relationship_type": ["colleague", "acquaintance"],
                "confidence": ["probable", "unverified"],
                "run_date": pd.Timestamp("2009-03-01"),
            }
        )
        t1.to_parquet(history_path, index=False)


        t2 = pd.DataFrame(
            {
                "person_id": ["p_a", "p_b"],
                "relationship_type": ["close_partner", "colleague"],
                "confidence": ["probable", "probable"],
                "run_date": pd.Timestamp("2009-03-15"),
            }
        )
        existing = pd.read_parquet(history_path)
        combined = pd.concat([existing, t2], ignore_index=True)
        combined.to_parquet(history_path, index=False)

        result = pd.read_parquet(history_path)
        assert len(result) == 4
        assert result["person_id"].nunique() == 2

    def test_type_transition_detected(self):
        ""
        history = pd.DataFrame(
            {
                "person_id": ["p_a", "p_a"],
                "relationship_type": ["colleague", "close_partner"],
                "run_date": pd.to_datetime(["2009-03-01", "2009-03-15"]),
            }
        )

        transitions = []
        for pid, group in history.groupby("person_id"):
            types = group.sort_values("run_date")["relationship_type"].tolist()
            for i in range(1, len(types)):
                if types[i] != types[i - 1]:
                    transitions.append(
                        {"person_id": pid, "from_type": types[i - 1], "to_type": types[i]}
                    )
        assert len(transitions) == 1
        assert transitions[0]["from_type"] == "colleague"
        assert transitions[0]["to_type"] == "close_partner"

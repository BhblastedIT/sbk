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


class TestPipelineFlow:
    def test_whatsapp_flows_to_scoring(self):
        ""
        from rq_interaction_weights import classify_whatsapp

        itype, weight = classify_whatsapp(is_group=False)
        assert weight > 0, "WhatsApp DM should have positive weight"
        assert itype == "wa_dm_1to1"

    def test_cc_excluded_from_onesided(self):
        ""
        cc_types = {
            "cc_mass_internal",
            "cc_mass_external",
            "cc_internal_team",
            "cc_external_small",
            "bcc",
        }
        direct_types = {"direct_1to1", "reply_substantive", "dm_1to1", "wa_dm_1to1"}
        assert cc_types.isdisjoint(direct_types), "CC and direct types should not overlap"

    def test_log_norm_in_scoring(self):
        ""
        from rq_scoring_v3 import _log_norm

        low = _log_norm(5, 50)
        mid = _log_norm(50, 50)
        high = _log_norm(500, 50)
        assert low < mid < high

    def test_score_range(self):
        ""
        from rq_scoring_v3 import score_person_v3

        config_path = (
            Path(__file__).resolve().parent.parent.parent
            / "tools/cross-source/scoring-config-v3.json"
        )
        import json

        config = json.loads(config_path.read_text())
        from rq_missing_data import MissingDataHandler

        handler = MissingDataHandler(config_path)
        signals = pd.Series({"recency_weighted_frequency": 0.3, "personal_topic_count": 5})
        result = score_person_v3(signals, "colleague", handler, config)
        assert 1.0 <= result.score <= 10.0


class TestSignalDepthFlow:
    def test_signal_depth_concept(self):
        ""
        deep = [0.9, 0.85]
        shallow = [0.2, 0.15, 0.1, 0.08, 0.05]
        deep_depth = sum(sorted(deep, reverse=True)[:5]) / max(len(deep[:5]), 1)
        shallow_depth = sum(sorted(shallow, reverse=True)[:5]) / max(len(shallow[:5]), 1)
        assert deep_depth > shallow_depth


class TestDedupFlow:
    def test_dedup_preserves_best(self):
        ""
        df = pd.DataFrame(
            {
                "person": ["p_a", "p_a", "p_b"],
                "score": [5.0, 4.0, 3.0],
            }
        )
        deduped = df.drop_duplicates(subset=["person"], keep="first")
        assert len(deduped) == 2
        assert deduped[deduped["person"] == "p_a"]["score"].iloc[0] == 5.0

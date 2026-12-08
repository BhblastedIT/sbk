""

from __future__ import annotations

import json
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))





class TestConfidenceConversion:
    def test_high_to_float(self):

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "xs_rel",
            _TOOLS_DIR / "cross-source" / "xs-l3-extract-relationships.py",
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules["xs_rel"] = mod
        spec.loader.exec_module(mod)

        assert mod._conf_to_float("high") == 0.85

    def test_medium_to_float(self):
        from xs_rel import _conf_to_float

        assert _conf_to_float("medium") == 0.60

    def test_low_to_float(self):
        from xs_rel import _conf_to_float

        assert _conf_to_float("low") == 0.35

    def test_none_defaults_medium(self):
        from xs_rel import _conf_to_float

        assert _conf_to_float(None) == 0.60

    def test_float_passthrough(self):
        from xs_rel import _conf_to_float

        assert _conf_to_float(0.92) == 0.92

    def test_empty_string_defaults_medium(self):
        from xs_rel import _conf_to_float

        assert _conf_to_float("") == 0.60





class TestConflictAutoResolve:
    def test_high_confidence_new_resolves(self):
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "new_fact": {"confidence": 0.85},
            "existing_fact": {"confidence": 0.50},
            "recommended_action": "pending_review",
        }
        result = resolve_conflict(conflict)
        assert result["recommended_action"] == "expire_old"

    def test_high_confidence_old_keeps(self):
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "new_fact": {"confidence": 0.40},
            "existing_fact": {"confidence": 0.85},
            "recommended_action": "pending_review",
        }
        result = resolve_conflict(conflict)
        assert result["recommended_action"] == "keep_old"

    def test_low_both_stays_pending(self):
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "new_fact": {"confidence": 0.50},
            "existing_fact": {"confidence": 0.50},
            "recommended_action": "pending_review",
        }
        result = resolve_conflict(conflict)
        assert result["recommended_action"] == "pending_review"

    def test_auto_resolve_empty(self, tmp_path, monkeypatch):
        from xs_knowledge_conflict import auto_resolve_pending

        monkeypatch.setattr("xs_knowledge_conflict._conflicts_dir", lambda: tmp_path)
        result = auto_resolve_pending()
        assert result["resolved"] == 0
        assert result["total"] == 0

    def test_auto_resolve_processes_pending(self, tmp_path, monkeypatch):
        from xs_knowledge_conflict import auto_resolve_pending

        monkeypatch.setattr("xs_knowledge_conflict._conflicts_dir", lambda: tmp_path)


        pending = [
            {
                "conflict_id": "c1",
                "conflict_type": "contradiction",
                "new_fact": {"confidence": 0.90},
                "existing_fact": {"confidence": 0.40},
                "recommended_action": "pending_review",
            },
            {
                "conflict_id": "c2",
                "conflict_type": "contradiction",
                "new_fact": {"confidence": 0.50},
                "existing_fact": {"confidence": 0.50},
                "recommended_action": "pending_review",
            },
        ]
        (tmp_path / "pending-review.json").write_text(json.dumps(pending))

        result = auto_resolve_pending()
        assert result["resolved"] == 1
        assert result["still_pending"] == 1


        remaining = json.loads((tmp_path / "pending-review.json").read_text())
        assert len(remaining) == 1
        assert remaining[0]["conflict_id"] == "c2"





class TestBCCExtraction:
    def test_bcc_direction_exists(self):
        ""

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "em_l1",
            _TOOLS_DIR / "email" / "em-l1-enrich.py",
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules["em_l1"] = mod


        source = Path(_TOOLS_DIR / "email" / "em-l1-enrich.py").read_text()
        assert '"bcc"' in source
        assert "msg_count_bcc" in source

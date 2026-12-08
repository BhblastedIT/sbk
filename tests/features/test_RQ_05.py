""












from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))




SAMPLE_REL_ACTIVE = {
    "person": "persona.n1@example.com",
    "score": 8.2,
    "breakdown": {
        "frequency": 0.85,
        "intensity": 0.90,
        "reciprocity": 0.81,
        "channel_diversity": 0.60,
        "shared_context": 0.95,
    },
    "trend": "stable",
    "dunbar_circle": "inner_circle",
    "state": "active",
    "relationship_type": "colleague_team",
    "type_confidence": "certain",
}

SAMPLE_REL_DORMANT = {
    "person": "old@example.com",
    "score": 2.1,
    "breakdown": {
        "frequency": 0.10,
        "intensity": 0.20,
        "reciprocity": 0.30,
        "channel_diversity": 0.20,
        "shared_context": 0.10,
    },
    "trend": "cooling",
    "dunbar_circle": "full_network",
    "state": "dormant",
    "relationship_type": "acquaintance",
    "type_confidence": "probable",
}

SAMPLE_REL_LOW = {
    "person": "weak@example.com",
    "score": 1.5,
    "breakdown": {
        "frequency": 0.05,
        "intensity": 0.05,
        "reciprocity": 0.10,
        "channel_diversity": 0.05,
        "shared_context": 0.0,
    },
    "trend": "stable",
    "dunbar_circle": "extended",
    "state": "active",
    "relationship_type": "acquaintance",
    "type_confidence": "unverified",
}





class TestAdaptiveThreshold:
    def test_profile_context(self):
        ""
        from rq_smart_summary import get_adaptive_threshold

        th = get_adaptive_threshold("profile")
        assert th["min_score"] == 3.0
        assert "active" in th["states"]
        assert "dormant" not in th["states"]

    def test_historical_context(self):
        ""
        from rq_smart_summary import get_adaptive_threshold

        th = get_adaptive_threshold("historical")
        assert th["min_score"] == 0.0
        assert "dormant" in th["states"]
        assert "ended" in th["states"]

    def test_unknown_context_defaults_to_profile(self):
        ""
        from rq_smart_summary import get_adaptive_threshold

        th = get_adaptive_threshold("nonexistent")
        assert th["min_score"] == 3.0





class TestRelationshipFiltering:
    def test_profile_filter_keeps_high_score(self):
        ""
        from rq_smart_summary import filter_relationships, get_adaptive_threshold

        rels = [SAMPLE_REL_ACTIVE, SAMPLE_REL_DORMANT, SAMPLE_REL_LOW]
        th = get_adaptive_threshold("profile")
        filtered = filter_relationships(rels, th)
        assert len(filtered) == 1
        assert filtered[0]["person"] == "persona.n1@example.com"

    def test_historical_filter_keeps_all(self):
        ""
        from rq_smart_summary import filter_relationships, get_adaptive_threshold

        rels = [SAMPLE_REL_ACTIVE, SAMPLE_REL_DORMANT]
        th = get_adaptive_threshold("historical")
        filtered = filter_relationships(rels, th)
        assert len(filtered) == 2

    def test_colleagues_filter_by_type(self):
        ""
        from rq_smart_summary import filter_relationships, get_adaptive_threshold

        vendor_rel = {
            **SAMPLE_REL_ACTIVE,
            "relationship_type": "vendor",
            "score": 5.0,
        }
        colleague_rel = {
            **SAMPLE_REL_ACTIVE,
            "score": 5.0,
        }
        th = get_adaptive_threshold("colleagues")
        filtered = filter_relationships([vendor_rel, colleague_rel], th)
        assert len(filtered) == 1
        assert filtered[0]["relationship_type"] == "colleague_team"





class TestNarrativeFormatting:
    def test_active_relationship_narrative(self):
        ""
        from rq_smart_summary import format_narrative

        text = format_narrative("Persona Uno", SAMPLE_REL_ACTIVE)
        assert "Persona Uno" in text
        assert "8.2" in text
        assert "collaboratore strettissimo" in text

    def test_dormant_relationship_narrative(self):
        ""
        from rq_smart_summary import format_narrative

        text = format_narrative("Old Contact", SAMPLE_REL_DORMANT)
        assert "Dormiente" in text





class TestBreakdownFormatting:
    def test_breakdown_has_all_dimensions(self):
        ""
        from rq_smart_summary import format_breakdown

        text = format_breakdown("Persona Uno", SAMPLE_REL_ACTIVE)
        assert "Frequenza" in text
        assert "Intensita'" in text
        assert "Reciprocita'" in text
        assert "Canali" in text
        assert "Contesto" in text
        assert "\u2588" in text





class TestConfidenceDisplay:
    def test_certain_is_direct(self):
        ""
        from rq_smart_summary import get_confidence_display

        d = get_confidence_display("certain")
        assert d["show"] is True
        assert d["prefix"] == ""

    def test_probable_has_qualifier(self):
        ""
        from rq_smart_summary import get_confidence_display

        d = get_confidence_display("probable")
        assert d["show"] is True
        assert "Probabilmente" in d["prefix"]

    def test_unverified_hidden(self):
        ""
        from rq_smart_summary import get_confidence_display

        d = get_confidence_display("unverified")
        assert d["show"] is False





class TestLazyRefresh:
    def test_no_score_needs_refresh(self):
        ""
        from rq_smart_summary import needs_refresh

        assert needs_refresh(None) is True

    def test_recent_score_no_refresh(self):
        ""
        from rq_smart_summary import needs_refresh

        now = datetime.now(UTC)
        scored_1h_ago = (now - timedelta(hours=1)).isoformat()
        assert needs_refresh(scored_1h_ago, interaction_count=30, now=now) is False

    def test_old_score_needs_refresh(self):
        ""
        from rq_smart_summary import needs_refresh

        now = datetime.now(UTC)
        scored_10h_ago = (now - timedelta(hours=10)).isoformat()
        assert needs_refresh(scored_10h_ago, interaction_count=30, now=now) is True

    def test_high_volume_accepts_weekly(self):
        ""
        from rq_smart_summary import needs_refresh

        now = datetime.now(UTC)
        scored_48h_ago = (now - timedelta(hours=48)).isoformat()

        assert needs_refresh(scored_48h_ago, interaction_count=1000, now=now) is False





class TestDataLoading:
    def test_load_nonexistent_returns_none(self, tmp_path):
        ""
        from rq_smart_summary import load_relationship_detail

        result = load_relationship_detail("nobody", tmp_path)
        assert result is None

    def test_load_valid_json(self, tmp_path):
        ""
        import json

        from rq_smart_summary import load_relationship_detail

        data = {"score": 5.0, "type": "vendor"}
        (tmp_path / "test_person.json").write_text(json.dumps(data))
        result = load_relationship_detail("test_person", tmp_path)
        assert result is not None
        assert result["score"] == 5.0

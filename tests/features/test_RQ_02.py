""











from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))





class TestScoringFormula:
    def test_perfect_score(self):
        ""
        from rq_composite_scoring import compute_composite_score

        dims = {
            "frequency": 1.0,
            "intensity": 1.0,
            "reciprocity": 1.0,
            "channel_diversity": 1.0,
            "shared_context": 1.0,
        }
        assert compute_composite_score(dims) == 10.0

    def test_minimum_score(self):
        ""
        from rq_composite_scoring import compute_composite_score

        dims = {
            "frequency": 0.0,
            "intensity": 0.0,
            "reciprocity": 0.0,
            "channel_diversity": 0.0,
            "shared_context": 0.0,
        }
        assert compute_composite_score(dims) == 1.0

    def test_mid_score(self):
        ""
        from rq_composite_scoring import compute_composite_score

        dims = {
            "frequency": 0.5,
            "intensity": 0.5,
            "reciprocity": 0.5,
            "channel_diversity": 0.5,
            "shared_context": 0.5,
        }
        score = compute_composite_score(dims)
        assert abs(score - 5.5) < 0.01





class TestFrequencyNorm:
    def test_max_contact_gets_1(self):
        ""
        from rq_composite_scoring import normalize_frequency

        result = normalize_frequency(1000.0, 1000.0)
        assert abs(result - 1.0) < 0.01

    def test_zero_interactions(self):
        ""
        from rq_composite_scoring import normalize_frequency

        assert normalize_frequency(0.0, 1000.0) == 0.0


class TestIntensityNorm:
    def test_high_intensity(self):
        ""
        from rq_composite_scoring import normalize_intensity

        result = normalize_intensity(
            avg_meeting_duration_min=90.0,
            avg_email_length_chars=1500.0,
            avg_thread_depth=15.0,
        )
        assert result > 0.7


class TestReciprocityNorm:
    def test_perfect_balance(self):
        ""
        from rq_composite_scoring import normalize_reciprocity

        result = normalize_reciprocity(50, 50)
        assert result == 1.0

    def test_one_sided(self):
        ""
        from rq_composite_scoring import normalize_reciprocity

        result = normalize_reciprocity(100, 1)
        assert result < 0.05


class TestChannelDiversityNorm:
    def test_all_channels(self):
        ""
        from rq_composite_scoring import normalize_channel_diversity

        assert normalize_channel_diversity(5) == 1.0


class TestSharedContextNorm:
    def test_full_context(self):
        ""
        from rq_composite_scoring import normalize_shared_context


        result = normalize_shared_context(
            shared_recurring_meetings=10,
            shared_email_threads=50,
            shared_calls=20,
            same_deal=True,
        )
        assert abs(result - 1.0) < 0.001





class TestTrendDetection:
    def test_strengthening(self):
        ""
        from rq_composite_scoring import detect_trend

        assert detect_trend(7.2, score_30d_ago=6.0) == "strengthening"

    def test_cooling(self):
        ""
        from rq_composite_scoring import detect_trend

        assert detect_trend(4.8, score_30d_ago=6.0) == "cooling"

    def test_stable(self):
        ""
        from rq_composite_scoring import detect_trend

        assert detect_trend(5.0, score_90d_ago=5.1) == "stable"

    def test_ended_state(self):
        ""
        from rq_composite_scoring import detect_trend

        assert detect_trend(5.0, score_30d_ago=5.0, state="ended") == "ended"





class TestDunbarMapping:
    def test_inner_circle(self):
        ""
        from rq_composite_scoring import get_dunbar_circle

        assert get_dunbar_circle(9.0) == "inner_circle"

    def test_active_network(self):
        ""
        from rq_composite_scoring import get_dunbar_circle

        assert get_dunbar_circle(4.0) == "active_network"

    def test_extended(self):
        ""
        from rq_composite_scoring import get_dunbar_circle

        assert get_dunbar_circle(1.0) == "extended"





class TestFullPipeline:
    def test_score_relationship_returns_all_fields(self):
        ""
        from rq_composite_scoring import score_relationship

        result = score_relationship(
            weighted_interaction_count=500.0,
            max_in_network=1000.0,
            initiated=50,
            received=40,
            active_channels=3,
            same_team=True,
        )
        assert "score" in result
        assert "breakdown" in result
        assert "trend" in result
        assert "dunbar_circle" in result
        assert 1.0 <= result["score"] <= 10.0
        assert len(result["breakdown"]) == 5

    def test_high_quality_relationship(self):
        ""
        from rq_composite_scoring import score_relationship

        result = score_relationship(
            weighted_interaction_count=800.0,
            max_in_network=1000.0,
            avg_meeting_duration_min=60.0,
            avg_email_length_chars=1000.0,
            avg_thread_depth=10.0,
            initiated=100,
            received=90,
            reciprocal_channels=3,
            active_channels=4,
            same_team=True,
            shared_recurring_meetings=3,
            shared_email_threads=10,
        )
        assert result["score"] >= 7.0
        assert result["dunbar_circle"] in ("inner_circle", "sympathy_group")





class TestEdgeCases:
    def test_zero_everything(self):
        ""
        from rq_composite_scoring import score_relationship

        result = score_relationship(
            weighted_interaction_count=0.0,
            max_in_network=0.0,
        )
        assert result["score"] == 1.0
        assert result["dunbar_circle"] == "extended"

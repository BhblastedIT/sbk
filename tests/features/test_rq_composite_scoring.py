""





import sys
from pathlib import Path


_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
_CROSS_SOURCE_DIR = _TOOLS_DIR / "cross-source"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
if str(_CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(_CROSS_SOURCE_DIR))

from rq_composite_scoring import (
    compute_composite_score,
    detect_trend,
    get_dunbar_circle,
    get_dunbar_label,
    normalize_frequency,
    normalize_intensity,
    normalize_reciprocity,
    normalize_shared_context,
    score_relationship,
)




class TestCompositeScore:
    def test_zero_dims_returns_minimum(self):
        dims = {"frequency": 0.0, "intensity": 0.0, "reciprocity": 0.0, "shared_context": 0.0}
        score = compute_composite_score(dims)
        assert score == 1.0, f"All-zero dims should give minimum score 1.0, got {score}"

    def test_max_dims_returns_maximum(self):
        dims = {"frequency": 1.0, "intensity": 1.0, "reciprocity": 1.0, "shared_context": 1.0}
        score = compute_composite_score(dims)
        assert score == 10.0, f"All-max dims should give score 10.0, got {score}"

    def test_partial_dims(self):
        dims = {"frequency": 0.5, "intensity": 0.5, "reciprocity": 0.5, "shared_context": 0.5}
        score = compute_composite_score(dims)
        assert 4.0 < score < 7.0, f"Half dims should give mid-range score, got {score}"

    def test_custom_weights(self):
        dims = {"frequency": 1.0, "intensity": 0.0, "reciprocity": 0.0, "shared_context": 0.0}
        weights = {"frequency": 1.0, "intensity": 0.0, "reciprocity": 0.0, "shared_context": 0.0}
        score = compute_composite_score(dims, weights)
        assert score == 10.0, f"Full weight on max dim should give 10.0, got {score}"

    def test_missing_dims_treated_as_zero(self):
        dims = {"frequency": 1.0}
        score = compute_composite_score(dims)
        assert 1.0 < score < 10.0, f"Single dim should give partial score, got {score}"





class TestNormalizeFrequency:
    def test_zero_interactions(self):
        assert normalize_frequency(0.0, 100.0) == 0.0

    def test_max_interactions(self):
        result = normalize_frequency(100.0, 100.0)
        assert result == 1.0, f"Max interactions should normalize to 1.0, got {result}"

    def test_log_scaling(self):
        ""
        low = normalize_frequency(10.0, 1000.0)
        high = normalize_frequency(100.0, 1000.0)
        assert 0.0 < low < high <= 1.0

    def test_zero_max_returns_zero(self):
        assert normalize_frequency(50.0, 0.0) == 0.0





class TestNormalizeIntensity:
    def test_all_zero(self):
        assert normalize_intensity() == 0.0

    def test_max_values(self):
        result = normalize_intensity(120.0, 2000.0, 20.0)
        assert result == 1.0, f"Max values should give 1.0, got {result}"

    def test_partial_values(self):
        result = normalize_intensity(avg_meeting_duration_min=60.0)
        assert 0.0 < result < 1.0





class TestNormalizeReciprocity:
    def test_zero_interactions(self):
        assert normalize_reciprocity(0, 0) == 0.0

    def test_perfectly_balanced(self):
        result = normalize_reciprocity(100, 100)
        assert result == 1.0, f"Perfect balance with high volume should give 1.0, got {result}"

    def test_one_sided(self):
        result = normalize_reciprocity(100, 0)
        assert result == 0.0, f"Completely one-sided should give 0.0, got {result}"

    def test_volume_matters(self):
        ""
        result = normalize_reciprocity(100, 50)
        assert result > 0.5, f"High volume both ways should score > 0.5, got {result}"





class TestNormalizeSharedContext:
    def test_no_shared_activities(self):
        assert normalize_shared_context() == 0.0

    def test_rich_context(self):
        result = normalize_shared_context(
            shared_recurring_meetings=10,
            shared_email_threads=50,
            shared_calls=20,
            same_deal=True,
        )
        assert result == 1.0, f"Rich context should give 1.0, got {result}"

    def test_meetings_only(self):
        result = normalize_shared_context(shared_recurring_meetings=5)
        assert 0.0 < result < 1.0





class TestDetectTrend:
    def test_ended_state(self):
        assert detect_trend(5.0, state="ended") == "ended"

    def test_dormant_state(self):
        assert detect_trend(5.0, state="dormant") == "dormant"

    def test_strengthening(self):
        assert detect_trend(8.0, score_30d_ago=5.0) == "strengthening"

    def test_cooling(self):
        assert detect_trend(4.0, score_30d_ago=8.0) == "cooling"

    def test_stable_no_history(self):
        assert detect_trend(5.0) == "stable"





class TestDunbarCircle:
    def test_inner_circle(self):
        assert get_dunbar_circle(9.0) == "inner_circle"

    def test_extended(self):
        assert get_dunbar_circle(1.0) == "extended"

    def test_label(self):
        label = get_dunbar_label("inner_circle")
        assert label == "Collaboratore strettissimo"





class TestScoreRelationship:
    def test_returns_all_fields(self):
        result = score_relationship(
            weighted_interaction_count=50.0,
            max_in_network=100.0,
            initiated=30,
            received=20,
        )
        assert "score" in result
        assert "breakdown" in result
        assert "trend" in result
        assert "dunbar_circle" in result
        assert "dunbar_label" in result
        assert 1.0 <= result["score"] <= 10.0

    def test_zero_everything(self):
        result = score_relationship(
            weighted_interaction_count=0.0,
            max_in_network=0.0,
        )
        assert result["score"] == 1.0
        assert result["dunbar_circle"] == "extended"

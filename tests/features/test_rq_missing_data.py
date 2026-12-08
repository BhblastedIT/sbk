""





import json
import sys
from pathlib import Path

import pytest


_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
_CROSS_SOURCE_DIR = _TOOLS_DIR / "cross-source"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
if str(_CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(_CROSS_SOURCE_DIR))

from rq_missing_data import (
    OBSERVED_STRONG,
    OBSERVED_WEAK,
    UNOBSERVED,
    MissingDataHandler,
)



MINIMAL_CONFIG = {
    "signal_thresholds": {
        "email_response_latency_hours": {"strong": 10, "weak": 2, "default": 48.0},
        "formality_score": {"strong": 5, "weak": 1, "default": 0.5},
    },
    "signal_to_dimension": {
        "email_response_latency_hours": "interaction_quality",
        "formality_score": "communication_quality",
        "personal_topic_count": "intimacy",
    },
    "type_priors": {
        "family": {
            "intimacy": 0.70,
            "interaction_quality": 0.10,
            "communication_quality": 0.30,
        },
        "acquaintance": {
            "intimacy": 0.05,
            "interaction_quality": 0.10,
            "communication_quality": 0.10,
        },
    },
    "score_floors": {
        "family": 40.0,
        "acquaintance": 0.0,
    },
    "confidence_weights": {
        "OBSERVED_STRONG": 1.0,
        "OBSERVED_WEAK": 0.5,
        "PARTIALLY_OBSERVED": 0.3,
        "UNOBSERVED": 0.0,
    },
}


@pytest.fixture
def handler(tmp_path):
    ""
    config_file = tmp_path / "scoring-config-v3.json"
    config_file.write_text(json.dumps(MINIMAL_CONFIG))
    return MissingDataHandler(config_path=config_file)





class TestClassifyStatus:
    def test_none_value_is_unobserved(self, handler):
        assert handler.classify_status("email_response_latency_hours", None) == UNOBSERVED

    def test_strong_with_high_sample_count(self, handler):
        result = handler.classify_status("email_response_latency_hours", 24.0, sample_count=15)
        assert result == OBSERVED_STRONG

    def test_weak_with_low_sample_count(self, handler):
        result = handler.classify_status("email_response_latency_hours", 24.0, sample_count=3)
        assert result == OBSERVED_WEAK

    def test_default_value_is_unobserved(self, handler):
        ""
        result = handler.classify_status("email_response_latency_hours", 48.0)
        assert result == UNOBSERVED

    def test_boolean_true_is_strong(self, handler):
        result = handler.classify_status("unknown_signal", True)
        assert result == OBSERVED_STRONG

    def test_boolean_false_is_unobserved(self, handler):
        result = handler.classify_status("unknown_signal", False)
        assert result == UNOBSERVED

    def test_nan_is_unobserved(self, handler):
        result = handler.classify_status("unknown_signal", float("nan"))
        assert result == UNOBSERVED

    def test_zero_is_observed_strong(self, handler):
        ""
        result = handler.classify_status("unknown_signal", 0)
        assert result == OBSERVED_STRONG





class TestApplyPrior:
    def test_observed_strong_returns_value(self, handler):
        result = handler.apply_prior(0.75, OBSERVED_STRONG, "intimacy", "family")
        assert result == 0.75

    def test_observed_weak_blends(self, handler):
        result = handler.apply_prior(0.50, OBSERVED_WEAK, "intimacy", "family")

        assert abs(result - 0.56) < 0.01

    def test_unobserved_returns_prior(self, handler):
        result = handler.apply_prior(None, UNOBSERVED, "intimacy", "family")
        assert result == 0.70

    def test_unknown_type_returns_zero_prior(self, handler):
        result = handler.apply_prior(None, UNOBSERVED, "intimacy", "unknown_type")
        assert result == 0.0





class TestApplyFloor:
    def test_family_floor(self, handler):
        result = handler.apply_floor(20.0, "family")
        assert result == 40.0, "Score below floor should be raised to floor"

    def test_above_floor(self, handler):
        result = handler.apply_floor(60.0, "family")
        assert result == 60.0, "Score above floor should remain"

    def test_no_floor_type(self, handler):
        result = handler.apply_floor(10.0, "unknown_type")
        assert result == 10.0, "Unknown type has no floor"





class TestComputeConfidence:
    def test_all_strong(self, handler):
        statuses = {"s1": OBSERVED_STRONG, "s2": OBSERVED_STRONG}
        result = handler.compute_confidence(statuses)
        assert result == 1.0

    def test_all_unobserved(self, handler):
        statuses = {"s1": UNOBSERVED, "s2": UNOBSERVED}
        result = handler.compute_confidence(statuses)
        assert result == 0.0

    def test_mixed(self, handler):
        statuses = {"s1": OBSERVED_STRONG, "s2": UNOBSERVED}
        result = handler.compute_confidence(statuses)
        assert result == 0.5

    def test_empty_returns_zero(self, handler):
        assert handler.compute_confidence({}) == 0.0





class TestGetDimensionStatus:
    def test_strong_wins(self, handler):
        statuses = {
            "email_response_latency_hours": OBSERVED_STRONG,
            "formality_score": OBSERVED_WEAK,
        }
        result = handler.get_dimension_status(statuses, "interaction_quality")
        assert result == OBSERVED_STRONG

    def test_no_signals_in_dimension(self, handler):
        result = handler.get_dimension_status({}, "nonexistent_dim")
        assert result == UNOBSERVED





class TestProcessPerson:
    def test_returns_all_keys(self, handler):
        signals = {
            "email_response_latency_hours": 12.0,
            "formality_score": None,
            "personal_topic_count": 5,
        }
        result = handler.process_person(signals, "family")
        assert "data_statuses" in result
        assert "dimension_statuses" in result
        assert "dimension_adjustments" in result
        assert "confidence" in result
        assert "floor" in result
        assert result["floor"] == 40.0

    def test_unobserved_dimension_gets_prior_adjustment(self, handler):
        signals = {
            "email_response_latency_hours": None,
            "formality_score": None,
            "personal_topic_count": None,
        }
        result = handler.process_person(signals, "family")

        assert result["dimension_adjustments"]["intimacy"] == 0.70
        assert result["confidence"] == 0.0

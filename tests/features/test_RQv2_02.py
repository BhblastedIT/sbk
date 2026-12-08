""




from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
if str(CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(CROSS_SOURCE_DIR))

from rq_scoring_v2 import (  # noqa: E402
    compute_score_v2,
    get_dunbar_circle_v2,
    normalize_interaction_quality,
    normalize_intimacy,
    normalize_negative_signals,
    normalize_structural,
    normalize_trust_commitment,
    score_person_v2,
)




def _make_signals(**kwargs) -> pd.Series:
    ""
    defaults = {
        "person_id": "p_test",
        "is_family": False,
        "personal_topic_count": 0,
        "whatsapp_late_night_pct": 0.0,
        "whatsapp_informal_score": 0.0,
        "weekend_evening_email_ratio": 0.0,
        "topic_breadth": 0,
        "email_response_latency_hours": 48.0,
        "slack_response_latency_hours": 24.0,
        "contact_rhythm_cov": 1.0,
        "recency_weighted_frequency": 0.0,
        "pagerank": 0.0,
        "betweenness": 0.0,
        "introductions_count": 0,
        "multiplexity_bidir": 0,
        "promise_completion_ratio": 0.0,
        "action_items_count": 0,
        "attio_connection_strength": 0.0,
        "commitment_facts_count": 0,
        "rejection_count": 0,
        "ghosting_score": 0.0,
        "one_sided_ratio": 0.0,
        "is_ex_employee": False,
        "last_interaction_days_ago": 0.0,
        "signal_coverage": 0.5,
    }
    defaults.update(kwargs)
    return pd.Series(defaults)





class TestScoreRanges:
    def test_perfect_score(self):
        ""
        signals = _make_signals(
            is_family=True,
            personal_topic_count=10,
            whatsapp_late_night_pct=0.5,
            whatsapp_informal_score=1.0,
            weekend_evening_email_ratio=0.5,
            topic_breadth=15,
            email_response_latency_hours=0.5,
            slack_response_latency_hours=0.5,
            contact_rhythm_cov=0.1,
            recency_weighted_frequency=1.0,
            pagerank=0.05,
            betweenness=0.05,
            introductions_count=15,
            multiplexity_bidir=5,
            promise_completion_ratio=1.0,
            action_items_count=100,
            attio_connection_strength=1.0,
            commitment_facts_count=30,
            signal_coverage=1.0,
        )
        result = score_person_v2(signals)
        assert result.score >= 8.0

    def test_minimum_score(self):
        ""
        signals = _make_signals(
            rejection_count=10,
            ghosting_score=1.0,
            one_sided_ratio=1.0,
            is_ex_employee=True,
        )
        result = score_person_v2(signals)
        assert result.score <= 2.0

    def test_average_person(self):
        ""
        signals = _make_signals(
            recency_weighted_frequency=0.4,
            email_response_latency_hours=12.0,
            contact_rhythm_cov=0.5,
            attio_connection_strength=0.5,
            signal_coverage=0.3,
        )
        result = score_person_v2(signals)
        assert 2.0 <= result.score <= 7.0





class TestSpecificSignals:
    def test_family_boost(self):
        ""
        family = _make_signals(is_family=True)
        no_family = _make_signals(is_family=False)

        int_family = normalize_intimacy(family)
        int_no = normalize_intimacy(no_family)
        assert int_family > int_no
        assert int_family >= 0.10

    def test_ex_employee_penalty(self):
        ""
        ex = _make_signals(is_ex_employee=True)
        not_ex = _make_signals(is_ex_employee=False)

        neg_ex = normalize_negative_signals(ex)
        neg_not = normalize_negative_signals(not_ex)
        assert neg_ex > neg_not

    def test_ghosting_penalty(self):
        ""
        ghosted = _make_signals(ghosting_score=0.8)
        normal = _make_signals(ghosting_score=0.0)

        neg_ghosted = normalize_negative_signals(ghosted)
        neg_normal = normalize_negative_signals(normal)
        assert neg_ghosted > neg_normal





class TestNormalizers:
    def test_normalize_intimacy_range(self):
        ""
        for val in [0.0, 0.5, 1.0]:
            s = _make_signals(whatsapp_informal_score=val)
            result = normalize_intimacy(s)
            assert 0.0 <= result <= 1.0

    def test_normalize_interaction_quality_latency(self):
        ""
        fast = _make_signals(email_response_latency_hours=1.0)
        slow = _make_signals(email_response_latency_hours=40.0)

        assert normalize_interaction_quality(fast) > normalize_interaction_quality(slow)

    def test_normalize_structural_pagerank(self):
        ""
        high_pr = _make_signals(pagerank=0.04)
        low_pr = _make_signals(pagerank=0.001)

        assert normalize_structural(high_pr) > normalize_structural(low_pr)

    def test_normalize_trust_promise(self):
        ""
        reliable = _make_signals(promise_completion_ratio=0.9)
        unreliable = _make_signals(promise_completion_ratio=0.1)

        assert normalize_trust_commitment(reliable) > normalize_trust_commitment(unreliable)

    def test_normalize_negative_zero(self):
        ""
        clean = _make_signals()
        assert normalize_negative_signals(clean) == 0.0





class TestFormulaBoundaries:
    def test_clamp_low(self):
        ""
        dims = {
            "intimacy": 0.0,
            "interaction_quality": 0.0,
            "structural": 0.0,
            "trust_commitment": 0.0,
            "negative_signals": 1.0,
        }
        score = compute_score_v2(dims)
        assert score >= 1.0

    def test_clamp_high(self):
        ""
        dims = {
            "intimacy": 1.0,
            "interaction_quality": 1.0,
            "structural": 1.0,
            "trust_commitment": 1.0,
            "negative_signals": 0.0,
        }
        score = compute_score_v2(dims)
        assert score <= 10.0





class TestConfidence:
    def test_confidence_from_coverage(self):
        ""
        signals = _make_signals(signal_coverage=0.75)
        result = score_person_v2(signals)
        assert result.confidence == 0.75

    def test_low_confidence_flag(self):
        ""
        signals = _make_signals(signal_coverage=0.15)
        result = score_person_v2(signals)
        assert result.confidence < 0.3





class TestCustomWeights:
    def test_weights_from_config(self):
        ""
        signals = _make_signals(
            is_family=True,
            recency_weighted_frequency=0.5,
        )

        r1 = score_person_v2(signals)

        custom_weights = {
            "intimacy": 0.90,
            "interaction_quality": 0.0,
            "structural": 0.0,
            "trust_commitment": 0.0,
            "negative_signals": 0.10,
        }
        r2 = score_person_v2(signals, weights=custom_weights)

        assert r1.score != r2.score





class TestMissingSignals:
    def test_nan_treated_as_default(self):
        ""
        signals = _make_signals()

        signals["pagerank"] = 0.0
        signals["betweenness"] = 0.0
        result = score_person_v2(signals)
        assert 1.0 <= result.score <= 10.0





class TestDunbarMapping:
    def test_inner_circle(self):
        assert get_dunbar_circle_v2(9.0) == "inner_circle"

    def test_sympathy_group(self):
        assert get_dunbar_circle_v2(6.5) == "sympathy_group"

    def test_active_network(self):
        assert get_dunbar_circle_v2(4.0) == "active_network"

    def test_full_network(self):
        assert get_dunbar_circle_v2(2.0) == "full_network"

    def test_extended(self):
        assert get_dunbar_circle_v2(1.0) == "extended"

""












from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))





class TestSeverityScale:
    def test_sev0_friction_low_penalty(self):
        ""
        from rq_negative_severity import compute_penalty

        p = compute_penalty(0)
        assert 0.04 <= p <= 0.06

    def test_sev3_betrayal_high_penalty(self):
        ""
        from rq_negative_severity import compute_penalty

        p = compute_penalty(3)
        assert 0.45 <= p <= 0.55

    def test_sev5_hostile_near_total(self):
        ""
        from rq_negative_severity import compute_penalty

        p = compute_penalty(5)
        assert 0.85 <= p <= 0.95

    def test_penalty_capped_at_1(self):
        ""
        from rq_negative_severity import compute_penalty

        p = compute_penalty(5, intentionality_mult=1.5)
        assert p <= 1.0





class TestIntentionality:
    def test_disruption_reduces_penalty(self):
        ""
        from rq_negative_severity import compute_penalty

        base = compute_penalty(2, 1.0)
        reduced = compute_penalty(2, 0.7)
        assert reduced < base

    def test_premeditation_amplifies(self):
        ""
        from rq_negative_severity import compute_penalty

        base = compute_penalty(3, 1.0)
        amplified = compute_penalty(3, 1.5)
        assert amplified > base

    def test_default_negligence(self):
        ""
        from rq_negative_severity import SEVERITY_SCALE, compute_penalty

        p = compute_penalty(2, 1.0)
        assert p == SEVERITY_SCALE[2]["base_penalty"]





class TestTerminationMapping:
    def test_employee_quit_sev0(self):
        ""
        from rq_negative_severity import classify_departure

        event = classify_departure("p_test", {"termination_type": "employee-quit"})
        assert event is not None
        assert event.event_type == "departure_clean"
        assert event.severity == 0

    def test_fired_sev2(self):
        ""
        from rq_negative_severity import classify_departure

        event = classify_departure("p_test", {"termination_type": "fired"})
        assert event is not None
        assert event.event_type == "departure_hostile"
        assert event.severity == 2

    def test_court_settlement_sev3(self):
        ""
        from rq_negative_severity import classify_departure

        event = classify_departure("p_test", {"termination_type": "court-settlement"})
        assert event is not None
        assert event.event_type == "departure_legal"
        assert event.severity == 3

    def test_contract_expired_sev0(self):
        ""
        from rq_negative_severity import classify_departure

        event = classify_departure("p_test", {"termination_type": "contract-expired"})
        assert event is not None
        assert event.severity == 0
        assert event.intentionality == "disruption"

    def test_irrevocable_suspension_sev2(self):
        ""
        from rq_negative_severity import classify_departure

        event = classify_departure("p_test", {"termination_type": "irrevocable-suspension"})
        assert event is not None
        assert event.severity == 2
        assert event.intentionality == "reneging"

    def test_termination_agreement_sev1(self):
        ""
        from rq_negative_severity import classify_departure

        event = classify_departure("p_test", {"termination_type": "termination-agreement"})
        assert event is not None
        assert event.severity == 1

    def test_unknown_termination_sev1(self):
        ""
        from rq_negative_severity import classify_departure

        event = classify_departure("p_test", {"termination_type": "unknown-type"})
        assert event is not None
        assert event.severity == 1
        assert event.event_type == "departure_tense"

    def test_escalation_keyword_increases_severity(self):
        ""
        from rq_negative_severity import classify_departure


        event = classify_departure(
            "p_test",
            {"termination_type": "fired", "termination_reason": "Data theft detected"},
        )
        assert event is not None
        assert event.severity == 3





class TestRejectionClassification:
    def test_1_rejection_sev1(self):
        ""
        from rq_negative_severity import classify_rejections

        event = classify_rejections("p_test", 1)
        assert event is not None
        assert event.severity == 1

    def test_4_rejections_sev2(self):
        ""
        from rq_negative_severity import classify_rejections

        event = classify_rejections("p_test", 4)
        assert event is not None
        assert event.severity == 2

    def test_8_rejections_sev3(self):
        ""
        from rq_negative_severity import classify_rejections

        event = classify_rejections("p_test", 8)
        assert event is not None
        assert event.severity == 3

    def test_0_rejections_no_event(self):
        ""
        from rq_negative_severity import classify_rejections

        event = classify_rejections("p_test", 0)
        assert event is None





class TestGhostingDetection:
    def test_high_one_sided_triggers_ghosting(self):
        ""
        from rq_negative_severity import detect_ghosting

        event = detect_ghosting("p_test", one_sided_ratio=0.95)
        assert event is not None
        assert event.severity == 1
        assert event.event_type == "ghosting"

    def test_low_one_sided_no_ghosting(self):
        ""
        from rq_negative_severity import detect_ghosting

        event = detect_ghosting("p_test", one_sided_ratio=0.7)
        assert event is None

    def test_ghosting_score_triggers(self):
        ""
        from rq_negative_severity import detect_ghosting

        event = detect_ghosting("p_test", one_sided_ratio=0.0, ghosting_score=0.6)
        assert event is not None
        assert event.event_type == "ghosting"





class TestAggregation:
    def test_max_severity_wins(self):
        ""
        from rq_negative_severity import NegativeEvent, aggregate_severity

        events = [
            NegativeEvent("rejection", "professional", 1, "negligence", 1.0, "rf", "1 rej"),
            NegativeEvent("departure_legal", "departure", 3, "reneging", 1.3, "personio", "court"),
        ]
        sev, penalty = aggregate_severity(events)
        assert sev == 3

        assert 0.60 <= penalty <= 0.70

    def test_same_level_compounds(self):
        ""
        from rq_negative_severity import NegativeEvent, aggregate_severity

        events = [
            NegativeEvent("rejection", "professional", 2, "negligence", 1.0, "rf", "rej"),
            NegativeEvent("fired", "departure", 2, "negligence", 1.0, "personio", "fired"),
        ]
        _, penalty_compound = aggregate_severity(events)


        _, penalty_single = aggregate_severity(events[:1])
        assert penalty_compound > penalty_single

    def test_intentionality_max_wins(self):
        ""
        from rq_negative_severity import NegativeEvent, aggregate_severity

        events = [
            NegativeEvent("rejection", "professional", 2, "negligence", 1.0, "rf", "rej"),
            NegativeEvent(
                "departure_hostile", "departure", 2, "premeditation", 1.5, "personio", "fired"
            ),
        ]
        _, penalty = aggregate_severity(events)

        assert penalty > 0.30 * 1.0

    def test_empty_events_zero_penalty(self):
        ""
        from rq_negative_severity import aggregate_severity

        sev, penalty = aggregate_severity([])
        assert sev == 0
        assert penalty == 0.0





class TestBackwardCompat:
    def test_v2_scoring_unchanged(self):
        ""
        from rq_scoring_v2 import compute_score_v2

        dims = {
            "intimacy": 0.5,
            "interaction_quality": 0.6,
            "structural": 0.3,
            "trust_commitment": 0.4,
            "negative_signals": 0.8,
        }
        score_v2 = compute_score_v2(dims, use_severity_v3=False, is_ex_employee=True)
        assert 1.0 <= score_v2 <= 10.0

        score_no_ex = compute_score_v2(dims, use_severity_v3=False, is_ex_employee=False)
        assert score_v2 == score_no_ex

    def test_v3_scoring_uses_severity(self):
        ""
        from rq_scoring_v2 import compute_score_v2

        dims = {
            "intimacy": 0.5,
            "interaction_quality": 0.6,
            "structural": 0.3,
            "trust_commitment": 0.4,
            "negative_signals": 0.8,
        }

        score_v3 = compute_score_v2(
            dims,
            use_severity_v3=True,
            severity_penalty=0.5,
            is_ex_employee=True,
        )

        score_v3_no_ex = compute_score_v2(
            dims,
            use_severity_v3=True,
            severity_penalty=0.5,
            is_ex_employee=False,
        )

        assert score_v3 == score_v3_no_ex
        assert 1.0 <= score_v3 <= 10.0

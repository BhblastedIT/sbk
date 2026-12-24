""












from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))





class TestMeetingPairs:
    def test_basic_pair_extraction(self):
        ""
        from rq_third_party import build_meeting_pairs

        events = [
            {
                "attendees": "anomerqf@corp-com.example,bnomerqg@corp-com.example,titolare.otto@esempio.example"
            },
        ]
        pairs = build_meeting_pairs(events)
        key = ("anomerqf@corp-com.example", "bnomerqg@corp-com.example")
        assert key in pairs
        assert pairs[key] == 1

    def test_owner_excluded_from_pairs(self):
        ""
        from rq_third_party import build_meeting_pairs

        events = [
            {"attendees": "titolare.otto@esempio.example,anomerqf@corp-com.example"},
        ]
        pairs = build_meeting_pairs(events)
        assert len(pairs) == 0

    def test_multiple_meetings_accumulate(self):
        ""
        from rq_third_party import build_meeting_pairs

        events = [
            {
                "attendees": "anomerqf@corp-com.example,bnomerqg@corp-com.example,titolare.otto@esempio.example"
            },
            {"attendees": "bnomerqg@corp-com.example,anomerqf@corp-com.example"},
            {
                "attendees": "anomerqf@corp-com.example,bnomerqg@corp-com.example,nomerqq@corp-com.example"
            },
        ]
        pairs = build_meeting_pairs(events)
        key = ("anomerqf@corp-com.example", "bnomerqg@corp-com.example")
        assert pairs[key] == 3





class TestEmailPairs:
    def test_thread_co_participation(self):
        ""
        from rq_third_party import build_email_thread_pairs

        emails = [
            {
                "from_addr": "anomerqf@corp-com.example",
                "to_addr": "titolare.otto@esempio.example",
                "cc": "",
                "thread_id": "t1",
            },
            {
                "from_addr": "bnomerqg@corp-com.example",
                "to_addr": "titolare.otto@esempio.example",
                "cc": "",
                "thread_id": "t1",
            },
        ]
        thread_pairs, _ = build_email_thread_pairs(emails)
        key = ("anomerqf@corp-com.example", "bnomerqg@corp-com.example")
        assert key in thread_pairs
        assert thread_pairs[key] == 1

    def test_cc_pattern_detection(self):
        ""
        from rq_third_party import build_email_thread_pairs

        emails = [
            {
                "from_addr": "anomerqf@corp-com.example",
                "to_addr": "titolare.otto@esempio.example",
                "cc": "bnomerqg@corp-com.example",
                "thread_id": "t1",
            },
        ]
        _, cc_pairs = build_email_thread_pairs(emails)
        key = ("anomerqf@corp-com.example", "bnomerqg@corp-com.example")
        assert key in cc_pairs

    def test_empty_cc_no_pairs(self):
        ""
        from rq_third_party import build_email_thread_pairs

        emails = [
            {
                "from_addr": "anomerqf@corp-com.example",
                "to_addr": "titolare.otto@esempio.example",
                "cc": "",
                "thread_id": "t1",
            },
        ]
        _, cc_pairs = build_email_thread_pairs(emails)
        assert len(cc_pairs) == 0





class TestCompanyPairs:
    def test_same_team(self):
        ""
        from rq_third_party import build_company_pairs

        personio = {
            "persona.n2@esempio.example": {
                "email": "persona.n2@esempio.example",
                "team": "Engineering",
                "status": "active",
            },
            "persona.n3@esempio.example": {
                "email": "persona.n3@esempio.example",
                "team": "Engineering",
                "status": "active",
            },
        }
        _, team_pairs = build_company_pairs(personio)
        key = ("persona.n2@esempio.example", "persona.n3@esempio.example")
        assert key in team_pairs

    def test_terminated_excluded(self):
        ""
        from rq_third_party import build_company_pairs

        personio = {
            "persona.n2@esempio.example": {
                "email": "persona.n2@esempio.example",
                "team": "Engineering",
                "status": "active",
            },
            "persona.n3@esempio.example": {
                "email": "persona.n3@esempio.example",
                "team": "Engineering",
                "status": "terminated",
            },
        }
        _, team_pairs = build_company_pairs(personio)
        assert len(team_pairs) == 0





class TestSignalAggregation:
    def test_signals_merged(self):
        ""
        from rq_third_party import aggregate_signals

        meeting = {("anomerqf@corp-com.example", "bnomerqg@corp-com.example"): 5}
        thread = {("anomerqf@corp-com.example", "bnomerqg@corp-com.example"): 4}
        result = aggregate_signals(meeting, thread, {}, {}, {})
        pair = ("anomerqf@corp-com.example", "bnomerqg@corp-com.example")
        assert pair in result
        signal_types = {s["type"] for s in result[pair]}
        assert "co_meeting" in signal_types
        assert "shared_threads" in signal_types

    def test_below_threshold_excluded(self):
        ""
        from rq_third_party import aggregate_signals


        meeting = {("anomerqf@corp-com.example", "bnomerqg@corp-com.example"): 2}
        result = aggregate_signals(meeting, {}, {}, {}, {})
        assert len(result) == 0





class TestStrengthCalculation:
    def test_single_strong_signal(self):
        ""
        from rq_third_party import compute_third_party_strength

        signals = [{"type": "same_team", "count": 1, "confidence": 0.95}]
        strength = compute_third_party_strength(signals)
        assert strength > 0.8

    def test_multiple_signals_boost(self):
        ""
        from rq_third_party import compute_third_party_strength

        single = [{"type": "co_meeting", "count": 5, "confidence": 0.7}]
        multiple = [
            {"type": "co_meeting", "count": 5, "confidence": 0.7},
            {"type": "shared_threads", "count": 4, "confidence": 0.6},
        ]
        assert compute_third_party_strength(multiple) > compute_third_party_strength(single)





class TestWarmIntros:
    def test_basic_warm_intro(self):
        ""
        from rq_third_party import find_warm_intros

        owner_rels = {"bridge@corp-com.example": 7.0}
        pair = ("bridge@corp-com.example", "target@corp-com.example")
        strengths = {pair: 0.8}
        signals = {pair: [{"type": "same_team", "count": 1, "confidence": 0.95}]}

        intros = find_warm_intros(
            target_email="target@corp-com.example",
            owner_relationships=owner_rels,
            third_party_strengths=strengths,
            third_party_signals=signals,
            min_bridge_score=3.0,
        )
        assert len(intros) == 1
        assert intros[0]["bridge"] == "bridge@corp-com.example"
        assert intros[0]["path_strength"] > 0

    def test_weak_bridge_excluded(self):
        ""
        from rq_third_party import find_warm_intros

        owner_rels = {"bridge@corp-com.example": 2.0}
        pair = ("bridge@corp-com.example", "target@corp-com.example")
        strengths = {pair: 0.8}
        signals = {pair: [{"type": "same_team", "count": 1, "confidence": 0.95}]}

        intros = find_warm_intros(
            target_email="target@corp-com.example",
            owner_relationships=owner_rels,
            third_party_strengths=strengths,
            third_party_signals=signals,
            min_bridge_score=3.0,
        )
        assert len(intros) == 0





class TestEdgeCases:
    def test_empty_inputs(self):
        ""
        from rq_third_party import (
            aggregate_signals,
            build_email_thread_pairs,
            build_meeting_pairs,
            compute_third_party_strength,
        )

        assert build_meeting_pairs([]) == {}
        thread, cc = build_email_thread_pairs([])
        assert thread == {}
        assert cc == {}
        assert aggregate_signals({}, {}, {}, {}, {}) == {}
        assert compute_third_party_strength([]) == 0.0

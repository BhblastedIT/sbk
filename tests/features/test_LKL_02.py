""







from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))





@pytest.fixture()
def conflict_dirs(tmp_path, monkeypatch):
    ""
    knowledge = tmp_path / "knowledge"
    conflicts = knowledge / "conflicts"
    entities_person = knowledge / "entities" / "person"
    for d in [conflicts, entities_person]:
        d.mkdir(parents=True)

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    monkeypatch.setattr("sbk_config.KNOWLEDGE_DIR", knowledge)
    monkeypatch.setattr("sbk_config.KNOWLEDGE_ENTITIES_DIR", knowledge / "entities")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_CONFLICTS_DIR", conflicts)
    return tmp_path


def _make_fact_dict(
    entity_id="person_abc123",
    attribute="employment.current_role",
    value="Engineer",
    source_type="personio",
    confidence=0.9,
    extracted_at=None,
    expired_at=None,
    valid_to=None,
    fact_id=None,
):
    ""
    if extracted_at is None:
        extracted_at = datetime.now(UTC).isoformat()
    return {
        "fact_id": fact_id or f"f:test:{id(value)}",
        "entity_id": entity_id,
        "entity_type": "person",
        "attribute": attribute,
        "value": value,
        "confidence": confidence,
        "valid_from": None,
        "valid_to": valid_to,
        "created_at": extracted_at,
        "expired_at": expired_at,
        "source": {
            "source_type": source_type,
            "source_file": "test",
            "record_id": "",
            "extracted_at": extracted_at,
        },
        "superseded_by": None,
    }





class TestWeightMatrix:
    def test_weight_matrix_manual_override_always_1(self):
        from xs_knowledge_conflict import get_source_weight

        for attr in [
            "employment.current_role",
            "crm.company",
            "communication.email_total",
            "relationship.reports_to",
            "identity.name",
        ]:
            w = get_source_weight("manual_override", attr)
            assert w == 1.0, f"manual_override for {attr} should be 1.0, got {w}"

    def test_weight_matrix_personio_employment_1(self):
        from xs_knowledge_conflict import get_source_weight

        w = get_source_weight("personio", "employment.current_role")
        assert w == 1.0

    def test_classify_attribute_employment(self):
        from xs_knowledge_conflict import _classify_attribute

        assert _classify_attribute("employment.current_role") == "employment"
        assert _classify_attribute("employment.department") == "employment"

    def test_get_source_weight_unknown_defaults_03(self):
        from xs_knowledge_conflict import get_source_weight

        w = get_source_weight("some_unknown_source", "employment.current_role")
        assert w == 0.3





class TestRecencyBonus:
    def test_recency_bonus_today(self):
        from xs_knowledge_conflict import recency_bonus

        now = datetime.now(UTC).isoformat()
        assert recency_bonus(now) == 1.0

    def test_recency_bonus_120_days(self):
        from xs_knowledge_conflict import recency_bonus

        old = (datetime.now(UTC) - timedelta(days=120)).isoformat()
        assert recency_bonus(old) == 0.5

    def test_recency_bonus_30_days_between(self):
        from xs_knowledge_conflict import recency_bonus

        mid = (datetime.now(UTC) - timedelta(days=30)).isoformat()
        b = recency_bonus(mid)
        assert 0.5 < b < 1.0, f"30 days should be between 0.5 and 1.0, got {b}"

    def test_recency_bonus_empty_floor(self):
        from xs_knowledge_conflict import recency_bonus

        assert recency_bonus("") == 0.5
        assert recency_bonus(None) == 0.5





class TestConfidenceScoring:
    def test_confidence_single_strong_source(self):
        from xs_knowledge_conflict import compute_fact_confidence

        fact = _make_fact_dict(
            attribute="employment.current_role",
            value="CTO",
            source_type="personio",
        )
        conf = compute_fact_confidence(fact, [fact])

        assert conf >= 0.8

    def test_confidence_equal_support_contradict(self):
        from xs_knowledge_conflict import compute_fact_confidence

        fact = _make_fact_dict(value="CTO", source_type="email")
        supporting = _make_fact_dict(value="CTO", source_type="slack")
        contradicting = _make_fact_dict(value="CEO", source_type="attio")
        all_facts = [fact, supporting, contradicting]

        conf = compute_fact_confidence(fact, all_facts)

        assert 0.3 < conf < 0.9

    def test_confidence_multi_source_bonus(self):
        from xs_knowledge_conflict import compute_fact_confidence

        fact = _make_fact_dict(value="CTO", source_type="email")
        s1 = _make_fact_dict(value="CTO", source_type="slack")
        s2 = _make_fact_dict(value="CTO", source_type="attio")
        all_facts = [fact, s1, s2]

        conf = compute_fact_confidence(fact, all_facts)

        assert conf >= 0.7

    def test_confidence_no_evidence(self):
        from xs_knowledge_conflict import compute_fact_confidence

        fact = _make_fact_dict(
            value="CTO",
            source_type="email",
            attribute="employment.current_role",
        )

        conf = compute_fact_confidence(fact, [fact])

        assert conf == 0.5





class TestConflictDetection:
    def test_detect_contradiction(self):
        from xs_knowledge_conflict import detect_conflicts

        existing = [
            _make_fact_dict(value="Aziendauno", attribute="employment.company"),
        ]
        new = [
            _make_fact_dict(value="Aziendafinta", attribute="employment.company"),
        ]
        conflicts = detect_conflicts(existing, new)
        assert len(conflicts) == 1
        assert conflicts[0]["conflict_type"] == "contradiction"

    def test_un_fatto_vecchio_non_e_un_conflitto(self):
        ""











        from xs_knowledge_conflict import detect_conflicts

        old_date = (datetime.now(UTC) - timedelta(days=60)).isoformat()
        existing = [
            _make_fact_dict(
                value="Engineer",
                attribute="employment.current_role",
                extracted_at=old_date,
            ),
        ]

        conflicts = detect_conflicts(existing, [])
        assert conflicts == []

    def test_no_conflict_same_value(self):
        from xs_knowledge_conflict import detect_conflicts

        existing = [_make_fact_dict(value="Engineer")]
        new = [_make_fact_dict(value="Engineer")]
        conflicts = detect_conflicts(existing, new)

        contradictions = [c for c in conflicts if c["conflict_type"] == "contradiction"]
        assert len(contradictions) == 0

    def test_expired_facts_ignored(self):
        from xs_knowledge_conflict import detect_conflicts

        existing = [
            _make_fact_dict(
                value="Aziendauno",
                attribute="employment.company",
                expired_at=datetime.now(UTC).isoformat(),
            ),
        ]
        new = [_make_fact_dict(value="Aziendafinta", attribute="employment.company")]
        conflicts = detect_conflicts(existing, new)
        contradictions = [c for c in conflicts if c["conflict_type"] == "contradiction"]
        assert len(contradictions) == 0





class TestResolution:
    def test_resolve_high_new_confidence(self):
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "existing_fact": {"confidence": 0.4},
            "new_fact": {"confidence": 0.85},
            "recommended_action": "pending_review",
        }
        resolved = resolve_conflict(conflict)
        assert resolved["recommended_action"] == "expire_old"

    def test_resolve_high_old_confidence(self):
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "existing_fact": {"confidence": 0.85},
            "new_fact": {"confidence": 0.4},
            "recommended_action": "pending_review",
        }
        resolved = resolve_conflict(conflict)
        assert resolved["recommended_action"] == "keep_old"

    def test_resolve_both_uncertain(self):
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "existing_fact": {"confidence": 0.5},
            "new_fact": {"confidence": 0.5},
            "recommended_action": "",
        }
        resolved = resolve_conflict(conflict)
        assert resolved["recommended_action"] == "pending_review"





class TestQueue:
    def test_pending_review_load_missing(self, conflict_dirs):
        from xs_knowledge_conflict import load_pending_review

        items = load_pending_review()
        assert items == []

    def test_pending_review_roundtrip(self, conflict_dirs):
        from xs_knowledge_conflict import load_pending_review, save_pending_review

        items = [
            {"conflict_id": "c1", "entity_id": "person_abc", "attribute": "employment.role"},
            {"conflict_id": "c2", "entity_id": "person_def", "attribute": "crm.company"},
        ]
        save_pending_review(items)
        loaded = load_pending_review()
        assert len(loaded) == 2
        assert loaded[0]["conflict_id"] == "c1"
        assert loaded[1]["conflict_id"] == "c2"

    def test_pending_review_dedup(self, conflict_dirs):
        from xs_knowledge_conflict import add_to_pending_review, load_pending_review

        c1 = {
            "conflict_id": "c1",
            "entity_id": "person_abc",
            "attribute": "employment.role",
            "value": "old",
        }
        c2 = {
            "conflict_id": "c2",
            "entity_id": "person_abc",
            "attribute": "employment.role",
            "value": "new",
        }
        add_to_pending_review(c1)
        add_to_pending_review(c2)

        items = load_pending_review()
        assert len(items) == 1
        assert items[0]["conflict_id"] == "c2"





class TestOverride:
    def test_manual_override_confidence_1(self):
        from xs_knowledge_conflict import create_manual_override

        override = create_manual_override(
            entity_id="person_abc",
            entity_type="person",
            attribute="employment.current_role",
            value="CTO",
        )
        assert override["confidence"] == 1.0
        assert override["source"]["source_type"] == "manual_override"
        assert override["fact_id"].startswith("f:override:")

    def test_manual_override_expires_existing(self, conflict_dirs):
        from xs_knowledge_conflict import apply_manual_override_to_entity


        entity_dir = conflict_dirs / "knowledge" / "entities" / "person"
        profile = {
            "entity_id": "person_abc",
            "entity_type": "person",
            "canonical_name": "Test Person",
            "facts": [
                {
                    "fact_id": "f:existing:1",
                    "entity_id": "person_abc",
                    "entity_type": "person",
                    "attribute": "employment.current_role",
                    "value": "Engineer",
                    "confidence": 0.8,
                    "valid_from": None,
                    "valid_to": None,
                    "created_at": datetime.now(UTC).isoformat(),
                    "expired_at": None,
                    "source": {
                        "source_type": "personio",
                        "source_file": "test",
                        "record_id": "",
                        "extracted_at": datetime.now(UTC).isoformat(),
                    },
                    "superseded_by": None,
                },
            ],
            "created_at": datetime.now(UTC).isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
            "version": 1,
        }
        entity_path = entity_dir / "person_abc.json"
        entity_path.write_text(json.dumps(profile))

        result = apply_manual_override_to_entity(
            entity_id="person_abc",
            entity_type="person",
            attribute="employment.current_role",
            value="CTO",
        )
        assert result is True


        updated = json.loads(entity_path.read_text())
        facts = updated["facts"]
        assert len(facts) == 2


        old = [f for f in facts if f["fact_id"] == "f:existing:1"][0]
        assert old["expired_at"] is not None


        new = [f for f in facts if f["fact_id"].startswith("f:override:")][0]
        assert new["value"] == "CTO"
        assert new["confidence"] == 1.0
        assert new["expired_at"] is None





class TestBugFixes:
    ""

    def test_revenue_finance_in_weight_matrix(self):
        ""
        from xs_knowledge_conflict import WEIGHT_MATRIX, _classify_attribute, get_source_weight

        for source_name, weights in WEIGHT_MATRIX.items():
            assert "revenue_finance" in weights, f"Source '{source_name}' missing revenue_finance"


        assert _classify_attribute("financial.revenue") == "revenue_finance"
        assert _classify_attribute("revenue.annual") == "revenue_finance"
        assert _classify_attribute("valuation.pre_money") == "revenue_finance"


        w = get_source_weight("attio", "financial.revenue")
        assert w == 0.8

    def test_resolve_conflict_none_confidence(self):
        ""
        from xs_knowledge_conflict import resolve_conflict


        conflict = {
            "conflict_type": "contradiction",
            "existing_fact": {"confidence": None},
            "new_fact": {"confidence": None},
            "recommended_action": "pending_review",
        }
        resolved = resolve_conflict(conflict)

        assert resolved["recommended_action"] == "pending_review"

    def test_resolve_conflict_none_new_confidence_high_old(self):
        ""
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "existing_fact": {"confidence": 0.9},
            "new_fact": {"confidence": None},
            "recommended_action": "",
        }
        resolved = resolve_conflict(conflict)
        assert resolved["recommended_action"] == "keep_old"

    def test_resolve_conflict_none_old_confidence_high_new(self):
        ""
        from xs_knowledge_conflict import resolve_conflict

        conflict = {
            "conflict_type": "contradiction",
            "existing_fact": {"confidence": None},
            "new_fact": {"confidence": 0.9},
            "recommended_action": "",
        }
        resolved = resolve_conflict(conflict)
        assert resolved["recommended_action"] == "expire_old"

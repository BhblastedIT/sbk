""









from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd  # noqa: E402
import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from knowledge_schema import EntityProfile, generate_entity_id, profile_to_dict  # noqa: E402




@pytest.fixture()
def mock_knowledge_root(tmp_path, monkeypatch):
    ""
    enriched = tmp_path / "enriched"
    enriched.mkdir()
    personio = tmp_path / "personio" / "processed"
    personio.mkdir(parents=True)
    nlp = tmp_path / "l3" / "nlp"
    nlp.mkdir(parents=True)
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    for sub in [
        "entities/person",
        "entities/organization",
        "facts/person",
        "facts/organization",
        "conflicts",
        "snapshots",
        "meta",
    ]:
        (knowledge / sub).mkdir(parents=True)

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    monkeypatch.setattr("sbk_config.ENRICHED_DIR", enriched)
    monkeypatch.setattr("sbk_config.PERSONIO_PROCESSED_DIR", personio)
    monkeypatch.setattr("sbk_config.KNOWLEDGE_DIR", knowledge)
    monkeypatch.setattr("sbk_config.KNOWLEDGE_ENTITIES_DIR", knowledge / "entities")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_FACTS_DIR", knowledge / "facts")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_CONFLICTS_DIR", knowledge / "conflicts")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_SNAPSHOTS_DIR", knowledge / "snapshots")
    monkeypatch.setattr("sbk_config.KNOWLEDGE_META_DIR", knowledge / "meta")
    monkeypatch.setattr("sbk_config.RELATIONSHIP_FACTS_FILE", nlp / "relationship-facts.parquet")
    monkeypatch.setattr("sbk_config.DEEP_FACTS_FILE", nlp / "deep-facts.parquet")

    extract_mod = sys.modules.get("xs_l2_knowledge_extract")
    if extract_mod:
        monkeypatch.setattr(extract_mod, "DATA_ROOT", tmp_path)
        monkeypatch.setattr(extract_mod, "ENRICHED_DIR", enriched)
        monkeypatch.setattr(extract_mod, "PERSONIO_PROCESSED_DIR", personio)
        monkeypatch.setattr(extract_mod, "KNOWLEDGE_ENTITIES_DIR", knowledge / "entities")
        monkeypatch.setattr(extract_mod, "KNOWLEDGE_FACTS_DIR", knowledge / "facts")
        monkeypatch.setattr(extract_mod, "KNOWLEDGE_META_DIR", knowledge / "meta")

    return tmp_path





class TestB4UnifiedEntityId:
    ""

    def test_ignores_person_id(self):
        ""
        from xs_l2_knowledge_extract import _resolve_person_entity_id

        name = "Nomeeqa Cognomeeqn"
        eid_without = _resolve_person_entity_id(name)
        eid_with = _resolve_person_entity_id(name, person_id="p_abc12345")
        assert eid_without == eid_with

    def test_deterministic(self):
        ""
        from xs_l2_knowledge_extract import _resolve_person_entity_id

        eid1 = _resolve_person_entity_id("Titolare Esempio")
        eid2 = _resolve_person_entity_id("Titolare Esempio")
        assert eid1 == eid2

    def test_no_person_p_prefix(self):
        ""
        from xs_l2_knowledge_extract import _resolve_person_entity_id

        eid = _resolve_person_entity_id("Test User", person_id="p_deadbeef1234")
        assert not eid.startswith("person_p_")
        assert eid.startswith("person_")

    def test_matches_generate_entity_id(self):
        ""
        from xs_l2_knowledge_extract import _resolve_person_entity_id

        name = "Sempronio Caio"
        eid = _resolve_person_entity_id(name, person_id="some_id_123")
        expected = generate_entity_id("person", name)
        assert eid == expected





class TestB1IdentityNameEmission:
    ""

    def test_slack_emits_identity_name(self, mock_knowledge_root):
        from xs_l2_knowledge_extract import extract_from_slack

        enriched = mock_knowledge_root / "enriched"
        df = pd.DataFrame(
            {
                "name": ["Nomeeqd Test"],
                "person_id": ["p1"],
                "slack_user_id": ["U123"],
                "slack_messages": [50],
                "slack_last_seen": ["2026-03-10"],
                "slack_first_seen": ["2025-01-01"],
                "has_slack": [True],
            }
        )
        df.to_parquet(enriched / "contacts-merged.parquet")
        facts = extract_from_slack()
        name_facts = [f for f in facts if f.attribute == "identity.name"]
        assert len(name_facts) >= 1
        assert name_facts[0].value == "Nomeeqd Test"

    def test_attio_emits_identity_name(self, mock_knowledge_root):
        from xs_l2_knowledge_extract import extract_from_attio

        enriched = mock_knowledge_root / "enriched"
        df = pd.DataFrame(
            {
                "name": ["Nomeeqe COGNOMEEQF"],
                "person_id": ["p2"],
                "has_attio": [True],
                "attio_company": ["Acme"],
                "attio_job_title": ["CEO"],
                "attio_connection_strength": [None],
                "attio_relationship_score": [None],
                "attio_last_interaction": [None],
                "attio_linkedin": [None],
                "attio_sourcing_stage": [None],
            }
        )
        df.to_parquet(enriched / "contacts-merged.parquet")
        facts = extract_from_attio()
        name_facts = [f for f in facts if f.attribute == "identity.name"]
        assert len(name_facts) >= 1
        assert name_facts[0].value == "Nomeeqe COGNOMEEQF"

    def test_docusign_emits_identity_name(self, mock_knowledge_root):
        from xs_l2_knowledge_extract import extract_from_docusign

        enriched = mock_knowledge_root / "enriched"
        df = pd.DataFrame(
            {
                "name": ["Nomeeqo Cognomeeqh"],
                "person_id": ["p3"],
                "has_docusign": [True],
                "docusign_contracts": [3],
                "ds_first_contract": ["2025-01-15"],
                "ds_last_contract": ["2026-02-01"],
            }
        )
        df.to_parquet(enriched / "contacts-merged.parquet")
        facts = extract_from_docusign()
        name_facts = [f for f in facts if f.attribute == "identity.name"]
        assert len(name_facts) >= 1
        assert name_facts[0].value == "Nomeeqo Cognomeeqh"

    def test_relationship_facts_emits_identity_name(self, mock_knowledge_root):
        from xs_l2_knowledge_extract import extract_from_relationship_facts

        nlp = mock_knowledge_root / "l3" / "nlp"
        df = pd.DataFrame(
            {
                "subject": ["Nomeuno Cognomeeqn"],
                "subject_person_id": [None],
                "fact_type": ["relationship"],
                "predicate": ["WORKS_AT"],
                "object": ["Initech"],
                "confidence": [0.9],
                "source_date": ["2026-03-01"],
                "fact_id": ["f1"],
            }
        )
        df.to_parquet(nlp / "relationship-facts.parquet")
        facts = extract_from_relationship_facts()
        name_facts = [f for f in facts if f.attribute == "identity.name"]
        assert len(name_facts) >= 1
        assert name_facts[0].value == "Nomeuno Cognomeeqn"

    def test_deep_facts_emits_identity_name(self, mock_knowledge_root):
        from xs_l2_knowledge_extract import extract_from_deep_facts

        nlp = mock_knowledge_root / "l3" / "nlp"
        df = pd.DataFrame(
            {
                "subject": ["Nomeeqi Cognomeeqj"],
                "subject_person_id": [None],
                "predicate": ["mentioned_in"],
                "object": ["quarterly report"],
                "category": ["business"],
                "subcategory": [None],
                "confidence": [0.8],
                "source_date": ["2026-02-15"],
                "fact_id": ["f2"],
            }
        )
        df.to_parquet(nlp / "deep-facts.parquet")
        facts = extract_from_deep_facts()
        name_facts = [f for f in facts if f.attribute == "identity.name"]
        assert len(name_facts) >= 1
        assert name_facts[0].value == "Nomeeqi Cognomeeqj"





class TestB3PredicatePreservation:
    ""

    def test_predicate_used_over_fact_type(self, mock_knowledge_root):
        from xs_l2_knowledge_extract import extract_from_relationship_facts

        nlp = mock_knowledge_root / "l3" / "nlp"
        df = pd.DataFrame(
            {
                "subject": ["Nomeeqd Test"],
                "subject_person_id": [None],
                "fact_type": ["relationship"],
                "predicate": ["PARTNER_OF"],
                "object": ["Nomeeqe Cognomeeqm"],
                "confidence": [0.9],
                "source_date": ["2026-03-01"],
                "fact_id": ["f100"],
            }
        )
        df.to_parquet(nlp / "relationship-facts.parquet")
        facts = extract_from_relationship_facts()
        rel_facts = [f for f in facts if f.attribute.startswith("relationship.")]
        assert len(rel_facts) == 1
        assert rel_facts[0].attribute == "relationship.partner_of"

    def test_predicate_fallback_to_fact_type(self, mock_knowledge_root):
        ""
        from xs_l2_knowledge_extract import extract_from_relationship_facts

        nlp = mock_knowledge_root / "l3" / "nlp"
        df = pd.DataFrame(
            {
                "subject": ["Nomeeqo Test"],
                "subject_person_id": [None],
                "fact_type": ["INVESTOR_IN"],
                "predicate": [None],
                "object": ["Luogoeqc"],
                "confidence": [0.85],
                "source_date": ["2026-02-01"],
                "fact_id": ["f101"],
            }
        )
        df.to_parquet(nlp / "relationship-facts.parquet")
        facts = extract_from_relationship_facts()
        rel_facts = [f for f in facts if f.attribute.startswith("relationship.")]
        assert len(rel_facts) == 1
        assert rel_facts[0].attribute == "relationship.investor_in"

    def test_multiple_predicates_preserved(self, mock_knowledge_root):
        ""
        from xs_l2_knowledge_extract import extract_from_relationship_facts

        nlp = mock_knowledge_root / "l3" / "nlp"
        df = pd.DataFrame(
            {
                "subject": ["Owner Test", "Owner Test"],
                "subject_person_id": [None, None],
                "fact_type": ["relationship", "relationship"],
                "predicate": ["FAMILY_OF", "WORKS_WITH"],
                "object": ["Brother Test", "Colleague Test"],
                "confidence": [0.9, 0.8],
                "source_date": ["2026-03-01", "2026-03-01"],
                "fact_id": ["f200", "f201"],
            }
        )
        df.to_parquet(nlp / "relationship-facts.parquet")
        facts = extract_from_relationship_facts()
        rel_attrs = {f.attribute for f in facts if f.attribute.startswith("relationship.")}
        assert "relationship.family_of" in rel_attrs
        assert "relationship.works_with" in rel_attrs





class TestB2CanonicalNameUpdate:
    ""

    def test_updates_canonical_name_on_existing_profile(self, mock_knowledge_root):
        from knowledge_schema import _now_iso
        from xs_l2_knowledge_extract import _make_fact, write_profiles

        eid = generate_entity_id("person", "Test User")
        knowledge_dir = mock_knowledge_root / "knowledge"


        old_profile = EntityProfile(
            entity_id=eid,
            entity_type="person",
            canonical_name=eid,
            facts=[],
            created_at=_now_iso(),
            updated_at=_now_iso(),
            version=1,
        )
        profile_path = knowledge_dir / "entities" / "person" / f"{eid}.json"
        profile_path.write_text(json.dumps(profile_to_dict(old_profile), default=str))


        new_facts = [
            _make_fact(eid, "person", "identity.name", "Test User", "email", "test.parquet"),
            _make_fact(eid, "person", "contact.email", "test@example.com", "email", "test.parquet"),
        ]
        write_profiles(new_facts, dry_run=False)


        updated = json.loads(profile_path.read_text())
        assert updated["canonical_name"] == "Test User"
        assert updated["canonical_name"] != eid

    def test_picks_highest_confidence_name(self, mock_knowledge_root):
        from knowledge_schema import _now_iso
        from xs_l2_knowledge_extract import _make_fact, write_profiles

        eid = generate_entity_id("person", "Nomeeqk Cognomeeql")
        knowledge_dir = mock_knowledge_root / "knowledge"


        old_profile = EntityProfile(
            entity_id=eid,
            entity_type="person",
            canonical_name=eid,
            facts=[],
            created_at=_now_iso(),
            updated_at=_now_iso(),
            version=1,
        )
        profile_path = knowledge_dir / "entities" / "person" / f"{eid}.json"
        profile_path.write_text(json.dumps(profile_to_dict(old_profile), default=str))


        new_facts = [
            _make_fact(
                eid,
                "person",
                "identity.name",
                "M. Cognomeeql",
                "slack",
                "test.parquet",
                confidence=0.55,
            ),
            _make_fact(
                eid,
                "person",
                "identity.name",
                "Nomeeqk Cognomeeql",
                "personio",
                "test.parquet",
                confidence=0.95,
            ),
        ]
        write_profiles(new_facts, dry_run=False)

        updated = json.loads(profile_path.read_text())
        assert updated["canonical_name"] == "Nomeeqk Cognomeeql"

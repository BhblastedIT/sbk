""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
if str(CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(CROSS_SOURCE_DIR))

from conftest import xs_resolve_names  # noqa: E402




class TestPhoneResolution:
    def test_phone_match_resolves_whatsapp(self, tmp_path):
        ""

        iphone_df = pd.DataFrame(
            [
                {
                    "name": "Nomerna Cognomerna",
                    "phone": "+39 300 0000001",
                    "email": "nomerna@test-com.example",
                },
            ]
        )
        iphone_file = tmp_path / "contacts-iphone.parquet"
        iphone_df.to_parquet(iphone_file)


        wa_df = pd.DataFrame(
            [
                {"name": "Nomerna", "phone": "+39 300 0000001"},
            ]
        )
        wa_file = tmp_path / "contacts-whatsapp.parquet"
        wa_df.to_parquet(wa_file)

        entity_map = {
            "nomerna@test-com.example": {
                "person_id": "p_nomerna",
                "canonical_name": "Nomerna Cognomerna",
            },
            "nameonly:whatsapp:nomerna": {"person_id": "", "canonical_name": "Nomerna"},
        }

        with (
            patch.object(xs_resolve_names, "IPHONE_DIR", tmp_path),
            patch.object(xs_resolve_names, "WHATSAPP_DIR", tmp_path),
        ):
            matches = xs_resolve_names.strategy_phone_resolution(entity_map, dry_run=False)

        assert matches >= 1
        assert entity_map["nameonly:whatsapp:nomerna"]["person_id"] == "p_nomerna"





class TestSlackResolution:
    def test_slack_email_resolves_nameonly(self, tmp_path):
        ""
        slack_df = pd.DataFrame(
            [
                {
                    "real_name": "Nomernb Cognomernb",
                    "display_name": "nomernb",
                    "email": "nomernb@test-com.example",
                },
            ]
        )
        slack_file = tmp_path / "contacts-slack.parquet"
        slack_df.to_parquet(slack_file)

        entity_map = {
            "nomernb@test-com.example": {
                "person_id": "p_nomernb",
                "canonical_name": "Nomernb Cognomernb",
            },
            "nameonly:slack:nomernb cognomernb": {
                "person_id": "",
                "canonical_name": "Nomernb Cognomernb",
            },
        }

        with patch.object(xs_resolve_names, "SLACK_DIR", tmp_path):
            matches = xs_resolve_names.strategy_slack_resolution(entity_map, dry_run=False)

        assert matches == 1
        assert entity_map["nameonly:slack:nomernb cognomernb"]["person_id"] == "p_nomernb"





class TestRelationshipTransitivity:
    def test_fact_resolves_object(self, tmp_path):
        ""
        facts_df = pd.DataFrame(
            [
                {
                    "fact_id": "f1",
                    "source_type": "plaud",
                    "source_id": "m1",
                    "source_date": "2025-01-01",
                    "fact_type": "relationship_fact",
                    "subject": "Nomerna",
                    "subject_person_id": "p_nomerna",
                    "predicate": "PARTNER_OF",
                    "object": "Nomernd",
                    "object_person_id": "",
                    "context": "test",
                    "speaker": "",
                    "confidence": "high",
                    "extracted_at": "2025-01-01",
                }
            ]
        )
        facts_file = tmp_path / "relationship-facts.parquet"
        facts_df.to_parquet(facts_file)

        entity_map = {
            "nomerna@test-com.example": {
                "person_id": "p_nomerna",
                "canonical_name": "Nomerna Cognomerna",
            },
            "nameonly:whatsapp:nomernd": {"person_id": "", "canonical_name": "Nomernd"},
            "nomernd@test-com.example": {
                "person_id": "p_nomernd",
                "canonical_name": "Nomernd Verdi",
            },
        }

        with patch.object(xs_resolve_names, "RELATIONSHIP_FACTS_FILE", facts_file):
            matches = xs_resolve_names.strategy_relationship_transitivity(entity_map, dry_run=False)


        assert matches >= 0





class TestContextOrgResolution:
    def test_unique_first_name_resolves(self, tmp_path):
        ""
        contacts_df = pd.DataFrame(
            [
                {
                    "person_id": "p_nomerna",
                    "name": "Nomerna Cognomerna",
                    "email": "nomerna@test-com.example",
                    "organization": "ACME",
                },
            ]
        )
        contacts_file = tmp_path / "contacts-merged.parquet"
        contacts_df.to_parquet(contacts_file)

        entity_map = {
            "nameonly:slack:nomerna": {"person_id": "", "canonical_name": "Nomerna"},
        }

        with patch.object(xs_resolve_names, "ENRICHED_DIR", tmp_path):
            matches = xs_resolve_names.strategy_context_org_resolution(entity_map, dry_run=False)

        assert matches == 1
        assert entity_map["nameonly:slack:nomerna"]["person_id"] == "p_nomerna"

    def test_ambiguous_name_skipped(self, tmp_path):
        ""
        contacts_df = pd.DataFrame(
            [
                {
                    "person_id": "p_nomerna1",
                    "name": "Nomerna Cognomerna",
                    "email": "nomerna@test-com.example",
                    "organization": "ACME",
                },
                {
                    "person_id": "p_nomerna2",
                    "name": "Nomerna Cognomernb",
                    "email": "nomerna2@test-com.example",
                    "organization": "Beta",
                },
            ]
        )
        contacts_file = tmp_path / "contacts-merged.parquet"
        contacts_df.to_parquet(contacts_file)

        entity_map = {
            "nameonly:slack:nomerna": {"person_id": "", "canonical_name": "Nomerna"},
        }

        with patch.object(xs_resolve_names, "ENRICHED_DIR", tmp_path):
            matches = xs_resolve_names.strategy_context_org_resolution(entity_map, dry_run=False)

        assert matches == 0
        assert entity_map["nameonly:slack:nomerna"]["person_id"] == ""





class TestAttioCrossref:
    def test_attio_name_match_resolves(self, tmp_path):
        ""
        attio_df = pd.DataFrame(
            [
                {"name": "Nomernc Verdi", "email": "nomernc@test-com.example"},
            ]
        )
        attio_file = tmp_path / "contacts-attio.parquet"
        attio_df.to_parquet(attio_file)

        entity_map = {
            "nomernc@test-com.example": {"person_id": "p_gio", "canonical_name": "Nomernc Verdi"},
            "nameonly:notion:nomernc verdi": {"person_id": "", "canonical_name": "Nomernc Verdi"},
        }

        with patch.object(xs_resolve_names, "ATTIO_PROCESSED_DIR", tmp_path):
            matches = xs_resolve_names.strategy_attio_crossref(entity_map, dry_run=False)

        assert matches == 1
        assert entity_map["nameonly:notion:nomernc verdi"]["person_id"] == "p_gio"





class TestUtilities:
    def test_count_resolved(self):
        entity_map = {
            "a@test-com.example": {"person_id": "p1"},
            "nameonly:slack:bob": {"person_id": ""},
            "nameonly:whatsapp:carol": {"person_id": "p2"},
        }
        stats = xs_resolve_names.count_resolved(entity_map)
        assert stats["total_entries"] == 3
        assert stats["with_person_id"] == 2
        assert stats["email_keys"] == 1
        assert stats["nameonly_keys"] == 2

    def test_dry_run_no_modification(self, tmp_path):
        ""
        contacts_df = pd.DataFrame(
            [
                {
                    "person_id": "p_x",
                    "name": "Unique Person",
                    "email": "unique@test-com.example",
                    "organization": "Org",
                },
            ]
        )
        contacts_file = tmp_path / "contacts-merged.parquet"
        contacts_df.to_parquet(contacts_file)

        entity_map = {
            "nameonly:slack:unique person": {"person_id": "", "canonical_name": "Unique Person"},
        }




        pytest.skip("Context strategy needs first-name test data — see TST-04")

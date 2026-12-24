""









import json
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import dati_propri
import pytest




def _make_profile(entity_id, name, entity_type="person", facts=None):
    ""
    return {
        "entity_id": entity_id,
        "entity_type": entity_type,
        "canonical_name": name,
        "facts": facts or [],
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-03-15T00:00:00Z",
        "version": 1,
    }


def _make_fact(attribute, value, source_type="email", confidence=0.8, expired_at=None):
    ""
    return {
        "fact_id": f"f:test:{attribute}-{str(value)[:10]}",
        "entity_id": "test",
        "entity_type": "person",
        "attribute": attribute,
        "value": value,
        "confidence": confidence,
        "valid_from": "2026-01-01T00:00:00Z",
        "valid_to": None,
        "created_at": "2026-03-01T00:00:00Z",
        "expired_at": expired_at,
        "source": {
            "source_type": source_type,
            "source_file": "test",
            "record_id": "",
            "extracted_at": "2026-03-01T00:00:00Z",
        },
        "superseded_by": None,
    }


def _setup_knowledge_dir(tmp_path):
    ""
    knowledge_dir = tmp_path / "knowledge"
    (knowledge_dir / "entities" / "person").mkdir(parents=True)
    (knowledge_dir / "entities" / "organization").mkdir(parents=True)
    (knowledge_dir / "conflicts").mkdir(parents=True)
    return knowledge_dir


def _write_profile(knowledge_dir, entity_type, profile):
    ""
    eid = profile["entity_id"]
    etype_dir = "organization" if entity_type == "organization" else entity_type
    path = knowledge_dir / "entities" / etype_dir / f"{eid}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, indent=2))
    return path







class TestProfileCleanup:
    ""

    def test_fix_from_identity_name(self, tmp_path):
        ""
        from conftest import load_module

        mod = load_module(
            "xs_util_cleanup_nameless",
            Path(__file__).resolve().parent.parent.parent
            / "tools"
            / "cross-source"
            / "xs-util-cleanup-nameless.py",
        )

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        eid = "person_abc123def456abc123def456abc123def456abc1"
        profile = _make_profile(eid, eid, facts=[_make_fact("identity.name", "Nomeeha Cognomeehb")])
        _write_profile(knowledge_dir, "person", profile)

        counts = mod.cleanup_nameless_profiles(knowledge_dir=knowledge_dir, apply=True)

        assert counts["fixed"] == 1
        assert counts["total_nameless"] == 1


        updated = json.loads((knowledge_dir / "entities" / "person" / f"{eid}.json").read_text())
        assert updated["canonical_name"] == "Nomeeha Cognomeehb"

    def test_skip_cluster_member(self, tmp_path):
        ""
        from conftest import load_module

        mod = load_module(
            "xs_util_cleanup_nameless",
            Path(__file__).resolve().parent.parent.parent
            / "tools"
            / "cross-source"
            / "xs-util-cleanup-nameless.py",
        )

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        eid = "person_abc123def456abc123def456abc123def456abc1"
        profile = _make_profile(eid, eid, facts=[_make_fact("employment.company", "Aziendauno")])
        _write_profile(knowledge_dir, "person", profile)


        cluster_data = {
            "version": 2,
            "clusters": {eid: {"members": [{"entity_id": eid}, {"entity_id": "person_other"}]}},
        }
        (knowledge_dir / "entity-clusters.json").write_text(json.dumps(cluster_data))

        counts = mod.cleanup_nameless_profiles(knowledge_dir=knowledge_dir, apply=True)

        assert counts["in_cluster_skipped"] == 1

        assert (knowledge_dir / "entities" / "person" / f"{eid}.json").exists()

    def test_archive_profile_with_facts(self, tmp_path):
        ""
        from conftest import load_module

        mod = load_module(
            "xs_util_cleanup_nameless",
            Path(__file__).resolve().parent.parent.parent
            / "tools"
            / "cross-source"
            / "xs-util-cleanup-nameless.py",
        )

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        eid = "person_abc123def456abc123def456abc123def456abc1"
        profile = _make_profile(eid, eid, facts=[_make_fact("employment.company", "Aziendaehi")])
        _write_profile(knowledge_dir, "person", profile)

        counts = mod.cleanup_nameless_profiles(knowledge_dir=knowledge_dir, apply=True)

        assert counts["archived"] == 1

        assert not (knowledge_dir / "entities" / "person" / f"{eid}.json").exists()
        assert (knowledge_dir / ".nameless-archive" / f"{eid}.json").exists()







class TestQueueManagement:
    ""

    def test_confidence_gate_below_threshold(self):
        ""
        from xs_knowledge_conflict import (
            add_to_pending_review,
            load_pending_review,
            save_pending_review,
        )

        with tempfile.TemporaryDirectory() as td:
            conflicts_dir = Path(td)
            with patch("xs_knowledge_conflict._conflicts_dir", return_value=conflicts_dir):

                save_pending_review([])


                conflict = {
                    "conflict_id": "test-low",
                    "entity_id": "person_123",
                    "attribute": "identity.email",
                    "confidence": 0.5,
                }
                add_to_pending_review(conflict)

                items = load_pending_review()
                assert len(items) == 0

    def test_confidence_gate_above_threshold(self):
        ""
        from xs_knowledge_conflict import (
            add_to_pending_review,
            load_pending_review,
            save_pending_review,
        )

        with tempfile.TemporaryDirectory() as td:
            conflicts_dir = Path(td)
            with patch("xs_knowledge_conflict._conflicts_dir", return_value=conflicts_dir):
                save_pending_review([])

                conflict = {
                    "conflict_id": "test-high",
                    "entity_id": "person_123",
                    "attribute": "identity.email",
                    "confidence": 0.85,
                }
                add_to_pending_review(conflict)

                items = load_pending_review()
                assert len(items) == 1

    def test_age_out_old_items(self):
        ""
        from xs_knowledge_conflict import (
            age_out_pending_review,
            load_pending_review,
            save_pending_review,
        )

        with tempfile.TemporaryDirectory() as td:
            conflicts_dir = Path(td)
            with patch("xs_knowledge_conflict._conflicts_dir", return_value=conflicts_dir):
                old_date = (datetime.now(UTC) - timedelta(days=45)).isoformat()
                recent_date = (datetime.now(UTC) - timedelta(days=5)).isoformat()

                items = [
                    {
                        "conflict_id": "old",
                        "entity_id": "p1",
                        "attribute": "a1",
                        "created_at": old_date,
                    },
                    {
                        "conflict_id": "new",
                        "entity_id": "p2",
                        "attribute": "a2",
                        "created_at": recent_date,
                    },
                ]
                save_pending_review(items)

                removed = age_out_pending_review()
                assert removed == 1

                remaining = load_pending_review()
                assert len(remaining) == 1
                assert remaining[0]["conflict_id"] == "new"

    def test_age_out_recent_items_kept(self):
        ""
        from xs_knowledge_conflict import (
            age_out_pending_review,
            load_pending_review,
            save_pending_review,
        )

        with tempfile.TemporaryDirectory() as td:
            conflicts_dir = Path(td)
            with patch("xs_knowledge_conflict._conflicts_dir", return_value=conflicts_dir):
                recent_date = (datetime.now(UTC) - timedelta(days=5)).isoformat()
                items = [
                    {
                        "conflict_id": "recent1",
                        "entity_id": "p1",
                        "attribute": "a1",
                        "created_at": recent_date,
                    },
                    {
                        "conflict_id": "recent2",
                        "entity_id": "p2",
                        "attribute": "a2",
                        "created_at": recent_date,
                    },
                ]
                save_pending_review(items)

                removed = age_out_pending_review()
                assert removed == 0

                remaining = load_pending_review()
                assert len(remaining) == 2

    def test_priority_score_formula(self):
        ""
        from xs_knowledge_conflict import _priority_score

        recent = datetime.now(UTC).isoformat()
        old = (datetime.now(UTC) - timedelta(days=60)).isoformat()


        item_high = {"confidence": 0.95, "in_cluster": True, "created_at": recent}

        item_low = {"confidence": 0.76, "in_cluster": False, "created_at": old}

        score_high = _priority_score(item_high)
        score_low = _priority_score(item_low)

        assert score_high > score_low

        assert score_high > 0.8

    def test_priority_sort_order(self):
        ""
        from xs_knowledge_conflict import _priority_score

        recent = datetime.now(UTC).isoformat()
        items = [
            {"confidence": 0.5, "created_at": recent, "name": "low"},
            {"confidence": 0.99, "in_cluster": True, "created_at": recent, "name": "high"},
            {"confidence": 0.8, "created_at": recent, "name": "mid"},
        ]
        items.sort(key=_priority_score, reverse=True)
        assert items[0]["name"] == "high"
        assert items[-1]["name"] == "low"

    def test_max_queue_depth_overflow(self):
        ""
        from xs_knowledge_conflict import (
            MAX_QUEUE_DEPTH,
            batch_add_to_pending_review,
            load_pending_review,
            save_pending_review,
        )

        with tempfile.TemporaryDirectory() as td:
            conflicts_dir = Path(td)
            with patch("xs_knowledge_conflict._conflicts_dir", return_value=conflicts_dir):

                existing = [
                    {
                        "conflict_id": f"existing-{i}",
                        "entity_id": f"p_{i}",
                        "attribute": "a1",
                        "confidence": 0.8,
                        "created_at": datetime.now(UTC).isoformat(),
                    }
                    for i in range(MAX_QUEUE_DEPTH)
                ]
                save_pending_review(existing)


                new_items = [
                    {
                        "conflict_id": f"new-{i}",
                        "entity_id": f"new_p_{i}",
                        "attribute": "a1",
                        "confidence": 0.9,
                        "created_at": datetime.now(UTC).isoformat(),
                    }
                    for i in range(100)
                ]
                esito = batch_add_to_pending_review(new_items)





                assert esito.valore <= MAX_QUEUE_DEPTH
                assert esito.su == MAX_QUEUE_DEPTH + len(new_items)
                assert esito.saltati["over the limit"] == len(new_items)
                assert esito.parziale is True
                remaining = load_pending_review()
                assert len(remaining) <= MAX_QUEUE_DEPTH

    def test_pagination_api(self):
        ""
        from xs_knowledge_conflict import load_pending_review, save_pending_review

        with tempfile.TemporaryDirectory() as td:
            conflicts_dir = Path(td)
            with patch("xs_knowledge_conflict._conflicts_dir", return_value=conflicts_dir):
                items = [
                    {
                        "conflict_id": f"item-{i}",
                        "entity_id": f"p_{i}",
                        "attribute": "a1",
                        "confidence": 0.8 + i * 0.001,
                        "created_at": datetime.now(UTC).isoformat(),
                    }
                    for i in range(75)
                ]
                save_pending_review(items)

                loaded = load_pending_review()
                assert len(loaded) == 75


                page = 2
                page_size = 50
                total = len(loaded)
                start = (page - 1) * page_size
                page_items = loaded[start : start + page_size]
                total_pages = (total + page_size - 1) // page_size

                assert len(page_items) == 25
                assert total_pages == 2







class TestUniversalQueryRouter:
    ""

    def test_query_organization_by_name(self, tmp_path):
        ""
        from golden_record import KnowledgeQueryRouter

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        org_profile = _make_profile("org_aziendauno", "Aziendauno", entity_type="organization")
        _write_profile(knowledge_dir, "organization", org_profile)

        router = KnowledgeQueryRouter(
            knowledge_dir=knowledge_dir, cluster_index_path=tmp_path / "no-clusters.json"
        )
        result = router.query_organization("Aziendauno")

        assert result is not None
        assert result["canonical_name"] == "Aziendauno"

    def test_query_organization_by_id(self, tmp_path):
        ""
        from golden_record import KnowledgeQueryRouter

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        org_profile = _make_profile("org_aziendauno", "Aziendauno", entity_type="organization")
        _write_profile(knowledge_dir, "organization", org_profile)

        router = KnowledgeQueryRouter(
            knowledge_dir=knowledge_dir, cluster_index_path=tmp_path / "no-clusters.json"
        )
        result = router.query_organization("org_aziendauno")

        assert result is not None
        assert result["entity_id"] == "org_aziendauno"

    def test_query_entity_person_hit(self, tmp_path):
        ""
        from golden_record import KnowledgeQueryRouter

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        person_profile = _make_profile("person_marco", "Nomeeha Cognomeehb")
        _write_profile(knowledge_dir, "person", person_profile)

        router = KnowledgeQueryRouter(
            knowledge_dir=knowledge_dir, cluster_index_path=tmp_path / "no-clusters.json"
        )
        result = router.query_entity("Nomeeha")

        assert result is not None
        assert result["canonical_name"] == "Nomeeha Cognomeehb"

    def test_query_entity_org_fallthrough(self, tmp_path):
        ""
        from golden_record import KnowledgeQueryRouter

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        org_profile = _make_profile("org_abe", "Alfa Beta Esempio", entity_type="organization")
        _write_profile(knowledge_dir, "organization", org_profile)

        router = KnowledgeQueryRouter(
            knowledge_dir=knowledge_dir, cluster_index_path=tmp_path / "no-clusters.json"
        )
        result = router.query_entity("Alfa Beta")

        assert result is not None
        assert result["canonical_name"] == "Alfa Beta Esempio"

    def test_search_by_name_extended_deal(self, tmp_path):
        ""
        from golden_record import KnowledgeQueryRouter

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        deal_dir = knowledge_dir / "entities" / "deal"
        deal_dir.mkdir(parents=True)
        deal_profile = _make_profile("deal_001", "Series A Round", entity_type="deal")
        (deal_dir / "deal_001.json").write_text(json.dumps(deal_profile))

        router = KnowledgeQueryRouter(
            knowledge_dir=knowledge_dir, cluster_index_path=tmp_path / "no-clusters.json"
        )
        result = router._search_by_name("Series A")

        assert result is not None
        assert result["canonical_name"] == "Series A Round"

    def test_bridge_uses_query_entity(self, tmp_path):
        ""
        from golden_record import KnowledgeQueryRouter

        knowledge_dir = _setup_knowledge_dir(tmp_path)
        org_profile = _make_profile("org_test", "Aziendaehh", entity_type="organization")
        _write_profile(knowledge_dir, "organization", org_profile)

        router = KnowledgeQueryRouter(
            knowledge_dir=knowledge_dir, cluster_index_path=tmp_path / "no-clusters.json"
        )


        result = router.query_entity("Aziendaehh")
        assert result is not None
        assert result["entity_type"] == "organization"


        result_person = router.query_person("Aziendaehh")









class TestOrgEnrichment:
    ""

    def _load_mod(self):
        from conftest import load_module

        return load_module(
            "xs_l2_org_enrich",
            Path(__file__).resolve().parent.parent.parent
            / "tools"
            / "cross-source"
            / "xs-l2-org-enrich.py",
        )

    def test_create_org_from_employment(self, tmp_path):
        ""
        mod = self._load_mod()
        knowledge_dir = _setup_knowledge_dir(tmp_path)

        person = _make_profile(
            "person_001",
            "Nomeeha Cognomeehb",
            facts=[_make_fact("employment.company", "Aziendaehg Inc", source_type="email")],
        )
        _write_profile(knowledge_dir, "person", person)

        counts = mod.enrich_organizations(knowledge_dir=knowledge_dir, apply=True)
        assert counts["created"] == 1


        org_dir = knowledge_dir / "entities" / "organization"
        org_files = list(org_dir.glob("*.json"))
        assert len(org_files) == 1
        org = json.loads(org_files[0].read_text())
        assert org["canonical_name"] == "Aziendaehg Inc"

    def test_normalize_company_names(self, tmp_path):
        ""
        mod = self._load_mod()



        mappa = dati_propri.carica("xs-l2-org-enrich", "ALIAS_TERZI", {}) or {}
        if not mappa:
            pytest.skip("no alias in the private file of xs-l2-org-enrich")
        for alias, intero in mappa.items():
            assert mod._normalize_company_name(alias) == intero
        assert mod._normalize_company_name("Random Corp") == "Random Corp"

    def test_no_overwrite_existing_high_confidence(self, tmp_path):
        ""
        mod = self._load_mod()
        knowledge_dir = _setup_knowledge_dir(tmp_path)


        person = _make_profile(
            "person_001",
            "Nomeeha Cognomeehb",
            facts=[_make_fact("employment.company", "Aziendaehh", source_type="email")],
        )
        _write_profile(knowledge_dir, "person", person)


        org = _make_profile(
            "org_existing",
            "Aziendaehh",
            entity_type="organization",
            facts=[_make_fact("organization.team_size", 50, confidence=0.95)],
        )
        _write_profile(knowledge_dir, "organization", org)

        counts = mod.enrich_organizations(knowledge_dir=knowledge_dir, apply=True)

        assert counts["enriched"] == 1 or counts["skipped"] == 1

    def test_dry_run_no_writes(self, tmp_path):
        ""
        mod = self._load_mod()
        knowledge_dir = _setup_knowledge_dir(tmp_path)

        person = _make_profile(
            "person_001",
            "Nomeehc Cognomeehd",
            facts=[_make_fact("employment.company", "Aziendaehj", source_type="attio")],
        )
        _write_profile(knowledge_dir, "person", person)

        counts = mod.enrich_organizations(knowledge_dir=knowledge_dir, apply=False)
        assert counts["created"] == 1


        org_dir = knowledge_dir / "entities" / "organization"
        org_files = list(org_dir.glob("*.json"))
        assert len(org_files) == 0

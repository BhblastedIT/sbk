""








import json
from datetime import UTC, datetime, timedelta

from golden_record import (
    GoldenRecordEngine,
    KnowledgeQueryRouter,
    collect_golden_record_changes,
    load_cluster_index,
)


def _make_profile(entity_id, name, facts=None, entity_type="person"):
    return {
        "entity_id": entity_id,
        "entity_type": entity_type,
        "canonical_name": name,
        "facts": facts or [],
        "created_at": "2000-01-01T00:00:00Z",
        "updated_at": "2000-02-01T00:00:00Z",
        "version": 1,
    }


def _make_fact(attribute, value, source_type="email", confidence=0.8):
    return {
        "fact_id": f"test-{attribute}-{value[:10]}",
        "entity_id": "test",
        "entity_type": "person",
        "attribute": attribute,
        "value": value,
        "confidence": confidence,
        "source": {"source_type": source_type},
    }


def _setup_knowledge(tmp_path):
    ""
    knowledge_dir = tmp_path / "knowledge"
    person_dir = knowledge_dir / "entities" / "person"
    person_dir.mkdir(parents=True)


    p1 = _make_profile(
        "person_001",
        "Nome1 Cognome1",
        [
            _make_fact("identity.name", "Nome1 Cognome1", "email"),
            _make_fact("identity.email", "nome1@test-com.example", "email"),
            _make_fact("employment.company", "Aziendauno", "linkedin"),
            _make_fact("employment.current_role", "CTO", "linkedin"),
        ],
    )
    (person_dir / "person_001.json").write_text(json.dumps(p1))


    p2 = _make_profile(
        "person_002",
        "Nome1 A. Cognome1",
        [
            _make_fact("identity.name", "Nome1 A. Cognome1", "attio"),
            _make_fact("identity.email", "ncognome1@work-com.example", "attio"),
        ],
    )
    (person_dir / "person_002.json").write_text(json.dumps(p2))


    p3 = _make_profile(
        "person_003",
        "Nome2 Cognome2",
        [
            _make_fact("identity.name", "Nome2 Cognome2", "email"),
            _make_fact("employment.company", "Aziendauno", "email"),
            _make_fact("employment.current_role", "Designer", "email"),
            _make_fact("relationship.works_with", "Nome1 Cognome1", "email"),
        ],
    )
    (person_dir / "person_003.json").write_text(json.dumps(p3))


    cluster_index = {
        "version": 2,
        "clusters": {
            "person_001": {
                "members": [
                    {"entity_id": "person_001", "confidence": 0.99, "method": "email_exact"},
                    {"entity_id": "person_002", "confidence": 0.95, "method": "splink_auto"},
                ]
            }
        },
        "decisions": [
            {
                "id": "dec-001",
                "action": "merge",
                "cluster_id": "person_001",
                "entity_ids": ["person_001", "person_002"],
                "confidence": 0.95,
                "method": "splink_auto",
                "timestamp": datetime.now(UTC).isoformat(),
                "status": "active",
            }
        ],
    }
    cluster_path = knowledge_dir / "entity-clusters.json"
    cluster_path.write_text(json.dumps(cluster_index))

    return knowledge_dir, cluster_path





class TestQueryRouterDiscovery:
    def test_discovers_knowledge_store(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        assert "knowledge_store" in router.sources

    def test_discovers_golden_record(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        assert "golden_record" in router.sources

    def test_no_golden_record_without_cluster(self, tmp_path):
        ""
        knowledge_dir = tmp_path / "knowledge"
        (knowledge_dir / "entities" / "person").mkdir(parents=True)
        router = KnowledgeQueryRouter(knowledge_dir, tmp_path / "nonexistent.json")
        assert "golden_record" not in router.sources
        assert "knowledge_store" in router.sources





class TestQueryRouterPerson:
    def test_query_by_entity_id(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        result = router.query_person("person_001")
        assert result is not None
        assert result["_cluster_size"] == 2

    def test_query_by_name(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        result = router.query_person("Nome1 Cognome1")
        assert result is not None
        assert result.get("_cluster_size", 1) >= 1

    def test_query_nonexistent(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        result = router.query_person("Nonexistent Person")
        assert result is None





class TestQueryRouterCompanyTeam:
    def test_finds_team_members(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        team = router.query_company_team("Aziendauno")
        names = [m["name"] for m in team]
        assert len(team) >= 1

        assert any("Nome2" in n or "Nome1" in n for n in names)

    def test_empty_for_unknown_company(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        team = router.query_company_team("NonexistentCorp")
        assert team == []





class TestQueryRouterRelationships:
    def test_finds_relationships(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        rels = router.query_relationships("Nome1 Cognome1")
        assert len(rels) >= 1
        assert any("works_with" in r["attribute"] for r in rels)

    def test_empty_for_no_relationships(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        router = KnowledgeQueryRouter(knowledge_dir, cluster_path)
        rels = router.query_relationships("Nonexistent Person")
        assert rels == []





class TestCollectGoldenRecordChanges:
    def test_collects_recent_merges(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        since = datetime.now(UTC) - timedelta(hours=1)
        changes = collect_golden_record_changes(since, cluster_path)
        assert len(changes) == 1
        assert changes[0]["type"] == "new_merge"
        assert "person_001" in changes[0]["entities"]

    def test_ignores_old_decisions(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        since = datetime.now(UTC) + timedelta(hours=1)
        changes = collect_golden_record_changes(since, cluster_path)
        assert len(changes) == 0

    def test_empty_without_cluster_file(self, tmp_path):
        ""
        changes = collect_golden_record_changes(
            datetime.now(UTC) - timedelta(hours=24),
            tmp_path / "nonexistent.json",
        )
        assert changes == []





class TestUndoMergeIntegration:
    def test_undo_splits_cluster(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        engine = GoldenRecordEngine(cluster_path, knowledge_dir)


        assert engine.find_cluster("person_002") is not None


        result = engine.undo_merge("person_001", "person_002")
        assert result is True


        engine2 = GoldenRecordEngine(cluster_path, knowledge_dir)
        assert engine2.find_cluster("person_002") is None

    def test_undo_adds_reject_decision(self, tmp_path):
        ""
        knowledge_dir, cluster_path = _setup_knowledge(tmp_path)
        engine = GoldenRecordEngine(cluster_path, knowledge_dir)
        engine.undo_merge("person_001", "person_002")

        data = load_cluster_index(cluster_path)
        decisions = data["decisions"]
        assert len(decisions) == 2
        assert decisions[0]["status"] == "retracted"
        assert decisions[1]["action"] == "reject"

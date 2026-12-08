""










import json
import tempfile
from pathlib import Path

from golden_record import (
    GoldenRecordEngine,
    apply_survivorship_canonical_name,
    apply_survivorship_first_non_null,
    apply_survivorship_priority,
    apply_survivorship_union,
    build_inverse_index,
    detect_all_conflicts,
    detect_conflicts,
    load_cluster_index,
    load_entity_profile,
    merge_all_facts,
    migrate_from_splink_clusters,
    save_cluster_index,
)


def _make_fact(attribute, value, source_type="email", confidence=0.8):
    ""
    return {
        "fact_id": f"test-{attribute}-{value[:10]}",
        "entity_id": "test",
        "entity_type": "person",
        "attribute": attribute,
        "value": value,
        "confidence": confidence,
        "source": {"source_type": source_type},
    }


def _make_profile(entity_id, name, facts=None, source_type="email"):
    ""
    return {
        "entity_id": entity_id,
        "entity_type": "person",
        "canonical_name": name,
        "facts": facts or [],
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-03-01T00:00:00Z",
        "version": 1,
    }





class TestSurvivorshipCanonicalName:
    def test_priority_source(self):
        ""
        profiles = [
            _make_profile(
                "p1",
                "Nomeega Cognomeegb",
                [_make_fact("identity.name", "Nomeega Cognomeegb", "email")],
            ),
            _make_profile(
                "p2",
                "Nomeega A. Cognomeegb",
                [_make_fact("identity.name", "Nomeega A. Cognomeegb", "attio")],
            ),
        ]
        result = apply_survivorship_canonical_name(profiles)
        assert result == "Nomeega A. Cognomeegb"

    def test_longest_when_same_source(self):
        ""
        profiles = [
            _make_profile(
                "p1",
                "Nomeega",
                [_make_fact("identity.name", "Nomeega", "linkedin")],
            ),
            _make_profile(
                "p2",
                "Nomeega Cognomeegb",
                [_make_fact("identity.name", "Nomeega Cognomeegb", "linkedin")],
            ),
        ]
        result = apply_survivorship_canonical_name(profiles)
        assert result == "Nomeega Cognomeegb"


class TestSurvivorshipPriority:
    def test_picks_highest_priority(self):
        ""
        facts = [
            _make_fact("identity.title", "CEO", "email"),
            _make_fact("identity.title", "Chief Executive", "linkedin"),
        ]
        result = apply_survivorship_priority(facts, "identity.title")
        assert result["value"] == "Chief Executive"

    def test_no_matching_facts(self):
        ""
        facts = [_make_fact("identity.name", "Nomeega", "email")]
        result = apply_survivorship_priority(facts, "identity.title")
        assert result is None


class TestSurvivorshipUnion:
    def test_collects_unique_values(self):
        ""
        facts = [
            _make_fact("identity.email", "a@b-com.example", "email"),
            _make_fact("identity.email", "c@d-com.example", "attio"),
            _make_fact("identity.email", "a@b-com.example", "linkedin"),
        ]
        result = apply_survivorship_union(facts, "identity.email")
        values = [f["value"] for f in result]
        assert len(result) == 2
        assert "a@b-com.example" in values
        assert "c@d-com.example" in values


class TestSurvivorshipFirstNonNull:
    def test_returns_first(self):
        ""
        facts = [
            _make_fact("identity.linkedin_url", "", "email"),
            _make_fact("identity.linkedin_url", "https://linkedin.com/in/test", "linkedin"),
        ]
        result = apply_survivorship_first_non_null(facts, "identity.linkedin_url")
        assert result["value"] == "https://linkedin.com/in/test"


class TestMergeAllFacts:
    def test_deduplicates(self):
        ""
        profiles = [
            _make_profile(
                "p1",
                "A",
                [
                    _make_fact("identity.name", "Nomeega", "email"),
                    _make_fact("identity.title", "CEO", "email"),
                ],
            ),
            _make_profile(
                "p2",
                "B",
                [
                    _make_fact("identity.name", "Nomeega", "email"),
                    _make_fact(
                        "identity.title", "CEO", "linkedin"
                    ),
                ],
            ),
        ]
        result = merge_all_facts(profiles)
        assert len(result) == 3





class TestConflictDetection:
    def test_no_conflict_same_values(self):
        ""
        facts = [
            _make_fact("identity.name", "Nomeega Cognomeegb", "email"),
            _make_fact("identity.name", "Nomeega Cognomeegb", "attio"),
        ]
        conflicts = detect_conflicts(facts, "identity.name")
        assert len(conflicts) == 0

    def test_name_conflict(self):
        ""
        facts = [
            _make_fact("identity.company", "Aziendauno", "email"),
            _make_fact("identity.company", "Aziendaegf Ltd", "linkedin"),
        ]
        conflicts = detect_conflicts(facts, "identity.company")
        assert len(conflicts) == 1
        assert conflicts[0]["value_a"] == "Aziendauno"
        assert conflicts[0]["value_b"] == "Aziendaegf Ltd"

    def test_no_conflict_substring(self):
        ""
        facts = [
            _make_fact("identity.name", "Nomeega", "email"),
            _make_fact("identity.name", "Nomeega Cognomeegb", "attio"),
        ]
        conflicts = detect_conflicts(facts, "identity.name")
        assert len(conflicts) == 0

    def test_detect_all_conflicts(self):
        ""
        facts = [
            _make_fact("identity.name", "Nomeega Cognomeegb", "email"),
            _make_fact("identity.name", "Ipsum Lorem", "linkedin"),
            _make_fact("identity.company", "Same Corp", "email"),
            _make_fact("identity.company", "Same Corp", "linkedin"),
        ]
        conflicts = detect_all_conflicts(facts)
        assert len(conflicts) == 1





class TestClusterIndex:
    def test_load_missing_file(self):
        ""
        result = load_cluster_index(Path("/tmp/nonexistent_cluster.json"))
        assert result["version"] == 2
        assert result["clusters"] == {}

    def test_save_and_load(self):
        ""
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = Path(f.name)

        data = {
            "version": 2,
            "clusters": {
                "p1": {
                    "members": [
                        {"entity_id": "p1", "confidence": 0.99, "method": "test"},
                        {"entity_id": "p2", "confidence": 0.95, "method": "test"},
                    ]
                }
            },
            "decisions": [],
        }
        save_cluster_index(data, path)
        loaded = load_cluster_index(path)
        assert loaded["version"] == 2
        assert len(loaded["clusters"]) == 1
        path.unlink()

    def test_inverse_index(self):
        ""
        clusters = {
            "cluster_a": {
                "members": [
                    {"entity_id": "p1"},
                    {"entity_id": "p2"},
                ]
            },
            "cluster_b": {
                "members": [
                    {"entity_id": "p3"},
                ]
            },
        }
        inverse = build_inverse_index(clusters)
        assert inverse["p1"] == "cluster_a"
        assert inverse["p2"] == "cluster_a"
        assert inverse["p3"] == "cluster_b"





class TestGoldenRecordEngine:
    def _setup_engine(self, tmp_path):
        ""
        knowledge_dir = tmp_path / "knowledge"
        person_dir = knowledge_dir / "entities" / "person"
        person_dir.mkdir(parents=True)


        p1 = _make_profile(
            "person_001",
            "Nomeega Cognomeegb",
            [
                _make_fact("identity.name", "Nomeega Cognomeegb", "email"),
                _make_fact("identity.email", "nomeega@test-com.example", "email"),
                _make_fact("identity.title", "Developer", "email"),
            ],
        )
        (person_dir / "person_001.json").write_text(json.dumps(p1))


        p2 = _make_profile(
            "person_002",
            "Nomeega A. Cognomeegb",
            [
                _make_fact("identity.name", "Nomeega A. Cognomeegb", "linkedin"),
                _make_fact("identity.email", "nomeegc@work-com.example", "linkedin"),
                _make_fact("identity.title", "Senior Developer", "linkedin"),
            ],
        )
        (person_dir / "person_002.json").write_text(json.dumps(p2))


        cluster_index = {
            "version": 2,
            "clusters": {
                "person_001": {
                    "members": [
                        {
                            "entity_id": "person_001",
                            "confidence": 0.99,
                            "method": "email_exact",
                        },
                        {
                            "entity_id": "person_002",
                            "confidence": 0.95,
                            "method": "splink_auto",
                        },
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
                    "timestamp": "2026-03-01T00:00:00Z",
                    "status": "active",
                }
            ],
        }
        cluster_path = knowledge_dir / "entity-clusters.json"
        cluster_path.write_text(json.dumps(cluster_index))

        return knowledge_dir, cluster_path

    def test_single_source_golden(self, tmp_path):
        ""
        knowledge_dir, cluster_path = self._setup_engine(tmp_path)


        person_dir = knowledge_dir / "entities" / "person"
        p3 = _make_profile("person_003", "Nomeegg Lorem")
        (person_dir / "person_003.json").write_text(json.dumps(p3))

        engine = GoldenRecordEngine(cluster_path, knowledge_dir)
        golden = engine.get_golden_record("person_003")
        assert golden["canonical_name"] == "Nomeegg Lorem"
        assert golden["_cluster_size"] == 1

    def test_multi_source_golden(self, tmp_path):
        ""
        knowledge_dir, cluster_path = self._setup_engine(tmp_path)
        engine = GoldenRecordEngine(cluster_path, knowledge_dir)

        golden = engine.get_golden_record("person_001")
        assert golden["_cluster_size"] == 2
        assert len(golden["facts"]) > 0

        email_facts = [f for f in golden["facts"] if f["attribute"] == "identity.email"]
        assert len(email_facts) == 2

    def test_undo_merge(self, tmp_path):
        ""
        knowledge_dir, cluster_path = self._setup_engine(tmp_path)
        engine = GoldenRecordEngine(cluster_path, knowledge_dir)

        assert engine.find_cluster("person_001") is not None
        result = engine.undo_merge("person_001", "person_002")
        assert result is True


        engine2 = GoldenRecordEngine(cluster_path, knowledge_dir)
        assert engine2.find_cluster("person_002") is None

    def test_undo_preserves_decisions(self, tmp_path):
        ""
        knowledge_dir, cluster_path = self._setup_engine(tmp_path)
        engine = GoldenRecordEngine(cluster_path, knowledge_dir)

        engine.undo_merge("person_001", "person_002")


        with open(cluster_path) as f:
            data = json.load(f)
        decisions = data["decisions"]
        assert len(decisions) == 2
        assert decisions[0]["status"] == "retracted"
        assert decisions[1]["action"] == "reject"

    def test_golden_record_via_secondary_member(self, tmp_path):
        ""
        knowledge_dir, cluster_path = self._setup_engine(tmp_path)
        engine = GoldenRecordEngine(cluster_path, knowledge_dir)

        golden_primary = engine.get_golden_record("person_001")
        golden_secondary = engine.get_golden_record("person_002")
        assert golden_primary["_cluster_size"] == golden_secondary["_cluster_size"] == 2
        assert golden_primary["facts"] == golden_secondary["facts"]





class TestCorruptJSON:
    def test_load_cluster_index_corrupt(self, tmp_path):
        ""
        path = tmp_path / "corrupt-clusters.json"
        path.write_text("{invalid json!!")
        result = load_cluster_index(path)
        assert result["version"] == 2
        assert result["clusters"] == {}

    def test_load_entity_profile_corrupt(self, tmp_path):
        ""
        knowledge_dir = tmp_path / "knowledge"
        person_dir = knowledge_dir / "entities" / "person"
        person_dir.mkdir(parents=True)
        (person_dir / "person_corrupt.json").write_text("not valid json{{")
        result = load_entity_profile("person_corrupt", knowledge_dir)
        assert result is None





class TestMigrateFromSplinkClusters:
    def test_migration_valid_data(self, tmp_path):
        ""
        knowledge_dir = tmp_path / "knowledge"
        person_dir = knowledge_dir / "entities" / "person"
        person_dir.mkdir(parents=True)


        p1 = _make_profile("person_xaa", "Nomeega Cognomeegb")
        (person_dir / "person_xaa.json").write_text(json.dumps(p1))
        p2 = _make_profile("person_xbb", "Ipsum Lorem")
        (person_dir / "person_xbb.json").write_text(json.dumps(p2))


        splink_data = {
            "clusters": {
                "c1": {
                    "members": [
                        {"name": "Nomeega Cognomeegb", "confidence": 0.92, "method": "splink_auto"},
                        {"name": "nomeega cognomeegb", "confidence": 0.92, "method": "splink_auto"},
                    ]
                }
            }
        }
        splink_path = tmp_path / "entity-clusters-splink.json"
        splink_path.write_text(json.dumps(splink_data))

        output_path = tmp_path / "entity-clusters.json"
        result = migrate_from_splink_clusters(splink_path, output_path, knowledge_dir)
        assert len(result["clusters"]) == 1
        assert len(result["decisions"]) == 1
        assert result["decisions"][0]["action"] == "merge"

    def test_migration_missing_splink_file(self, tmp_path):
        ""
        result = migrate_from_splink_clusters(
            tmp_path / "nonexistent.json",
            tmp_path / "output.json",
            tmp_path / "knowledge",
        )
        assert result["clusters"] == {}
        assert result["decisions"] == []

    def test_migration_skips_small_clusters(self, tmp_path):
        ""
        knowledge_dir = tmp_path / "knowledge"
        person_dir = knowledge_dir / "entities" / "person"
        person_dir.mkdir(parents=True)

        splink_data = {
            "clusters": {
                "c1": {
                    "members": [
                        {"name": "Solo Person", "confidence": 0.95, "method": "splink_auto"},
                    ]
                }
            }
        }
        splink_path = tmp_path / "splink.json"
        splink_path.write_text(json.dumps(splink_data))

        output_path = tmp_path / "clusters.json"
        result = migrate_from_splink_clusters(splink_path, output_path, knowledge_dir)
        assert result["clusters"] == {}

    def test_migration_no_name_match(self, tmp_path):
        ""
        knowledge_dir = tmp_path / "knowledge"
        person_dir = knowledge_dir / "entities" / "person"
        person_dir.mkdir(parents=True)


        splink_data = {
            "clusters": {
                "c1": {
                    "members": [
                        {"name": "Unknown Person A", "confidence": 0.9, "method": "splink_auto"},
                        {"name": "Unknown Person B", "confidence": 0.9, "method": "splink_auto"},
                    ]
                }
            }
        }
        splink_path = tmp_path / "splink.json"
        splink_path.write_text(json.dumps(splink_data))

        output_path = tmp_path / "clusters.json"
        result = migrate_from_splink_clusters(splink_path, output_path, knowledge_dir)

        assert result["clusters"] == {}

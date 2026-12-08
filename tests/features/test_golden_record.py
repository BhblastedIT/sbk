""








import json
from pathlib import Path

from rapidfuzz import fuzz



SOURCE_PRIORITY = [
    "attio",
    "linkedin",
    "personio",
    "email",
    "contacts-merged",
    "plaud",
    "tactiq",
    "slack",
    "calendar",
    "whatsapp",
    "docusign",
    "notion",
    "relationship-facts",
    "deep_facts",
    "network-graph",
]


def _source_rank(source_type: str) -> int:
    try:
        return SOURCE_PRIORITY.index(source_type)
    except ValueError:
        return len(SOURCE_PRIORITY)


def _get_fact_source_type(fact: dict) -> str:
    source = fact.get("source", {})
    if isinstance(source, dict):
        return source.get("source_type", "")
    return ""


def build_inverse_index(clusters: dict) -> dict[str, str]:
    inverse = {}
    for cluster_id, cluster_info in clusters.items():
        for member in cluster_info.get("members", []):
            eid = member.get("entity_id", "")
            if eid:
                inverse[eid] = cluster_id
    return inverse


def apply_survivorship_canonical_name(profiles: list[dict]) -> str:
    candidates = []
    for p in profiles:
        name = p.get("canonical_name", "")
        if not name:
            continue
        source_types = set()
        for fact in p.get("facts", []):
            st = _get_fact_source_type(fact)
            if st:
                source_types.add(st)
        best_rank = min((_source_rank(s) for s in source_types), default=999)
        candidates.append((best_rank, len(name), name))
    if not candidates:
        return ""
    candidates.sort(key=lambda x: (x[0], -x[1]))
    return candidates[0][2]


def apply_survivorship_priority(all_facts: list[dict], attribute: str) -> dict | None:
    matching = [f for f in all_facts if f.get("attribute") == attribute]
    if not matching:
        return None
    matching.sort(key=lambda f: _source_rank(_get_fact_source_type(f)))
    return matching[0]


def apply_survivorship_union(all_facts: list[dict], attribute: str) -> list[dict]:
    matching = [f for f in all_facts if f.get("attribute") == attribute]
    seen_values = set()
    unique = []
    for fact in matching:
        val = str(fact.get("value", "")).strip().lower()
        if val and val not in seen_values:
            seen_values.add(val)
            unique.append(fact)
    return unique


def apply_survivorship_first_non_null(all_facts: list[dict], attribute: str) -> dict | None:
    for fact in all_facts:
        if fact.get("attribute") == attribute and fact.get("value"):
            return fact
    return None


def merge_all_facts(profiles: list[dict]) -> list[dict]:
    all_facts = []
    seen = set()
    for profile in profiles:
        for fact in profile.get("facts", []):
            key = (
                fact.get("attribute", ""),
                str(fact.get("value", ""))[:100],
                _get_fact_source_type(fact),
            )
            if key not in seen:
                seen.add(key)
                all_facts.append(fact)
    return all_facts


from itertools import combinations


def detect_conflicts(all_facts: list[dict], attribute: str) -> list[dict]:
    matching = [f for f in all_facts if f.get("attribute") == attribute and f.get("value")]
    if len(matching) < 2:
        return []
    conflicts = []
    for fact_a, fact_b in combinations(matching, 2):
        val_a = str(fact_a["value"]).strip()
        val_b = str(fact_b["value"]).strip()
        if val_a == val_b:
            continue
        if val_a.lower() in val_b.lower() or val_b.lower() in val_a.lower():
            continue
        similarity = fuzz.ratio(val_a, val_b)
        if similarity < 70:
            conflicts.append(
                {
                    "attribute": attribute,
                    "source_a": _get_fact_source_type(fact_a),
                    "value_a": val_a,
                    "source_b": _get_fact_source_type(fact_b),
                    "value_b": val_b,
                    "similarity": similarity,
                }
            )
    return conflicts


def load_cluster_index(path: Path | None = None) -> dict:
    if path is None or not path.exists():
        return {"version": 2, "clusters": {}, "decisions": []}
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {"version": 2, "clusters": {}, "decisions": []}





class TestSourceRank:
    def test_attio_is_highest(self):
        assert _source_rank("attio") == 0

    def test_linkedin_second(self):
        assert _source_rank("linkedin") == 1

    def test_unknown_source_lowest(self):
        rank = _source_rank("unknown_source")
        assert rank == len(SOURCE_PRIORITY)





class TestBuildInverseIndex:
    def test_empty_clusters(self):
        assert build_inverse_index({}) == {}

    def test_maps_members_to_cluster(self):
        clusters = {
            "cluster_1": {
                "members": [
                    {"entity_id": "p_abc123"},
                    {"entity_id": "p_def456"},
                ]
            }
        }
        inverse = build_inverse_index(clusters)
        assert inverse["p_abc123"] == "cluster_1"
        assert inverse["p_def456"] == "cluster_1"

    def test_skips_empty_entity_id(self):
        clusters = {"c1": {"members": [{"entity_id": ""}, {"entity_id": "p_valid"}]}}
        inverse = build_inverse_index(clusters)
        assert "" not in inverse
        assert "p_valid" in inverse





class TestSurvivorshipCanonicalName:
    def test_attio_wins_over_slack(self):
        profiles = [
            {
                "canonical_name": "Nome1 C.",
                "facts": [{"source": {"source_type": "slack"}}],
            },
            {
                "canonical_name": "Nome1 Cognome1",
                "facts": [{"source": {"source_type": "attio"}}],
            },
        ]
        assert apply_survivorship_canonical_name(profiles) == "Nome1 Cognome1"

    def test_longer_name_wins_same_priority(self):
        profiles = [
            {
                "canonical_name": "N2. Cognome2",
                "facts": [{"source": {"source_type": "attio"}}],
            },
            {
                "canonical_name": "Nome2 Cognome2",
                "facts": [{"source": {"source_type": "attio"}}],
            },
        ]
        assert apply_survivorship_canonical_name(profiles) == "Nome2 Cognome2"

    def test_empty_profiles(self):
        assert apply_survivorship_canonical_name([]) == ""





class TestSurvivorshipPriority:
    def test_picks_highest_priority(self):
        facts = [
            {
                "attribute": "identity.title",
                "value": "Developer",
                "source": {"source_type": "slack"},
            },
            {"attribute": "identity.title", "value": "CTO", "source": {"source_type": "attio"}},
        ]
        result = apply_survivorship_priority(facts, "identity.title")
        assert result["value"] == "CTO"

    def test_no_matching_returns_none(self):
        facts = [
            {
                "attribute": "identity.email",
                "value": "x@x-com.example",
                "source": {"source_type": "email"},
            }
        ]
        assert apply_survivorship_priority(facts, "identity.title") is None





class TestSurvivorshipUnion:
    def test_deduplicates_values(self):
        facts = [
            {
                "attribute": "identity.email",
                "value": "a@x-com.example",
                "source": {"source_type": "email"},
            },
            {
                "attribute": "identity.email",
                "value": "a@x-com.example",
                "source": {"source_type": "attio"},
            },
            {
                "attribute": "identity.email",
                "value": "b@x-com.example",
                "source": {"source_type": "slack"},
            },
        ]
        result = apply_survivorship_union(facts, "identity.email")
        assert len(result) == 2

    def test_empty_facts(self):
        assert apply_survivorship_union([], "identity.email") == []





class TestMergeAllFacts:
    def test_deduplicates_across_profiles(self):
        profiles = [
            {"facts": [{"attribute": "role", "value": "CTO", "source": {"source_type": "attio"}}]},
            {"facts": [{"attribute": "role", "value": "CTO", "source": {"source_type": "attio"}}]},
        ]
        result = merge_all_facts(profiles)
        assert len(result) == 1

    def test_keeps_different_sources(self):
        profiles = [
            {"facts": [{"attribute": "role", "value": "CTO", "source": {"source_type": "attio"}}]},
            {
                "facts": [
                    {"attribute": "role", "value": "CTO", "source": {"source_type": "linkedin"}}
                ]
            },
        ]
        result = merge_all_facts(profiles)
        assert len(result) == 2





class TestDetectConflicts:
    def test_no_conflict_identical_values(self):
        facts = [
            {"attribute": "identity.title", "value": "CTO", "source": {"source_type": "attio"}},
            {"attribute": "identity.title", "value": "CTO", "source": {"source_type": "linkedin"}},
        ]
        assert detect_conflicts(facts, "identity.title") == []

    def test_detects_different_titles(self):
        facts = [
            {
                "attribute": "identity.title",
                "value": "Chief Technology Officer",
                "source": {"source_type": "attio"},
            },
            {
                "attribute": "identity.title",
                "value": "Marketing Manager",
                "source": {"source_type": "linkedin"},
            },
        ]
        conflicts = detect_conflicts(facts, "identity.title")
        assert len(conflicts) == 1
        assert conflicts[0]["attribute"] == "identity.title"

    def test_no_conflict_substring(self):
        ""
        facts = [
            {
                "attribute": "identity.company",
                "value": "Aziendauno",
                "source": {"source_type": "attio"},
            },
            {
                "attribute": "identity.company",
                "value": "Aziendauno S.r.l.",
                "source": {"source_type": "personio"},
            },
        ]
        assert detect_conflicts(facts, "identity.company") == []

    def test_single_fact_no_conflict(self):
        facts = [
            {"attribute": "identity.title", "value": "CEO", "source": {"source_type": "attio"}}
        ]
        assert detect_conflicts(facts, "identity.title") == []





class TestLoadClusterIndex:
    def test_nonexistent_path(self, tmp_path):
        result = load_cluster_index(tmp_path / "missing.json")
        assert result == {"version": 2, "clusters": {}, "decisions": []}

    def test_valid_file(self, tmp_path):
        data = {"version": 2, "clusters": {"c1": {"members": []}}, "decisions": []}
        path = tmp_path / "clusters.json"
        path.write_text(json.dumps(data))
        result = load_cluster_index(path)
        assert "c1" in result["clusters"]

    def test_corrupt_json(self, tmp_path):
        path = tmp_path / "corrupt.json"
        path.write_text("{invalid json")
        result = load_cluster_index(path)
        assert result == {"version": 2, "clusters": {}, "decisions": []}

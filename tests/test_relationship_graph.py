""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import PropertyMock, patch

import networkx as nx
import pandas as pd

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
if str(CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(CROSS_SOURCE_DIR))

from conftest import xs_graph  # noqa: E402




def _make_facts_df(rows: list[dict]) -> pd.DataFrame:
    ""
    cols = [
        "fact_id",
        "source_type",
        "source_id",
        "source_date",
        "fact_type",
        "subject",
        "subject_person_id",
        "predicate",
        "object",
        "object_person_id",
        "context",
        "speaker",
        "confidence",
        "extracted_at",
    ]
    for row in rows:
        for c in cols:
            row.setdefault(c, "")
    return pd.DataFrame(rows)


def _make_graph_with_people() -> tuple[nx.Graph, set[str]]:
    ""
    G = nx.Graph()
    G.add_node("p_owner", name="Alexander", score=100, node_type="person")
    G.add_node("p_nomegrafa", name="Nomegrafa Cognomegrafa", score=50, node_type="person")
    G.add_node("p_nomegrafb", name="Nomegrafb Verdi", score=30, node_type="person")
    G.add_node("p_nomegrafc", name="Nomegrafc Cognomegrafc", score=20, node_type="person")
    valid = {"p_owner", "p_nomegrafa", "p_nomegrafb", "p_nomegrafc"}
    return G, valid





class TestRelationshipEdges:
    def test_adds_partner_edge(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "PARTNER_OF",
                    "object": "Nomegrafb",
                    "object_person_id": "p_nomegrafb",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with (
            patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file),
            patch(
                "xs_l3_common.SBKData.relationship_facts",
                new_callable=PropertyMock,
                return_value=facts,
            ),
        ):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(G, data, valid)

        assert new == 1
        assert merged == 0
        edge_key = ("p_nomegrafb", "p_nomegrafa")
        assert G.has_edge(*edge_key)
        edge_data = G.edges[edge_key]
        assert edge_data["rel_partner_of"] == 1
        assert edge_data["rel_weight"] == 10

    def test_correct_weights_per_predicate(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "FRIEND_OF",
                    "object": "Nomegrafc",
                    "object_person_id": "p_nomegrafc",
                    "confidence": "high",
                },
                {
                    "fact_id": "f2",
                    "fact_type": "relationship_fact",
                    "subject": "Owner",
                    "subject_person_id": "p_owner",
                    "predicate": "FAMILY_OF",
                    "object": "Nomegrafa",
                    "object_person_id": "p_nomegrafa",
                    "confidence": "high",
                },
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(G, data, valid)

        assert new == 2

        friend_edge = G.edges[tuple(sorted(["p_nomegrafa", "p_nomegrafc"]))]
        assert friend_edge["rel_weight"] == 5
        assert friend_edge["rel_friend_of"] == 1

        family_edge = G.edges[tuple(sorted(["p_owner", "p_nomegrafa"]))]
        assert family_edge["rel_weight"] == 8

    def test_merges_with_existing_interaction_edge(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        edge_key = tuple(sorted(["p_owner", "p_nomegrafa"]))
        G.add_edge(
            *edge_key,
            email_msgs=10,
            email_threads=3,
            cal_events=2,
            tactiq_meetings=0,
            slack_msgs=0,
            weight=16,
            edge_type="interaction",
        )

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Owner",
                    "subject_person_id": "p_owner",
                    "predicate": "ADVISOR_TO",
                    "object": "Nomegrafa",
                    "object_person_id": "p_nomegrafa",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(G, data, valid)

        assert new == 0
        assert merged == 1
        edge_data = G.edges[edge_key]
        assert edge_data["email_msgs"] == 10
        assert edge_data["rel_advisor_to"] == 1
        assert edge_data["rel_weight"] == 5

    def test_skips_low_confidence(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "PARTNER_OF",
                    "object": "Nomegrafb",
                    "object_person_id": "p_nomegrafb",
                    "confidence": "low",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(G, data, valid)

        assert new == 0
        assert merged == 0

    def test_skips_unresolved_pids(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "PARTNER_OF",
                    "object": "Unknown",
                    "object_person_id": "",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(G, data, valid)

        assert new == 0

    def test_no_facts_file_returns_zero(self):
        ""
        G, valid = _make_graph_with_people()

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", Path("/nonexistent/file.parquet")):
            data = type(
                "MockData", (), {"relationship_facts": pd.DataFrame(), "person_annotations": {}}
            )()
            new, merged = xs_graph._add_relationship_edges(G, data, valid)

        assert new == 0
        assert merged == 0





class TestPersonNodeEnrichment:
    def test_birthday_added(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "personal_detail",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "birthday",
                    "object": "15 marzo",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            enriched = xs_graph._enrich_person_nodes(G, data, valid)

        assert enriched >= 1
        assert G.nodes["p_nomegrafa"]["birthday"] == "15 marzo"

    def test_needs_added(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "need",
                    "subject": "Nomegrafc",
                    "subject_person_id": "p_nomegrafc",
                    "predicate": "looking_for",
                    "object": "CTO per aziendalfa",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            enriched = xs_graph._enrich_person_nodes(G, data, valid)

        assert enriched >= 1
        assert "CTO per aziendalfa" in G.nodes["p_nomegrafc"]["current_needs"]

    def test_tags_from_hobbies(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "personal_detail",
                    "subject": "Nomegrafb",
                    "subject_person_id": "p_nomegrafb",
                    "predicate": "hobby",
                    "object": "esempio",
                    "confidence": "high",
                },
                {
                    "fact_id": "f2",
                    "fact_type": "personal_detail",
                    "subject": "Nomegrafb",
                    "subject_person_id": "p_nomegrafb",
                    "predicate": "preference",
                    "object": "vino rosso",
                    "confidence": "medium",
                },
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            enriched = xs_graph._enrich_person_nodes(G, data, valid)

        assert enriched >= 1
        tags = G.nodes["p_nomegrafb"]["tags"]
        assert "esempio" in tags
        assert "vino rosso" in tags

    def test_annotations_enrich_node(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts_file = tmp_path / "relationship-facts.parquet"
        _make_facts_df([]).to_parquet(facts_file)

        annotations = {
            "Nomegrafa Cognomegrafa": {
                "birthday": "15 marzo 1985",
                "location": "Città Beta",
                "tags": ["tech", "investor"],
            }
        }

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type(
                "MockData",
                (),
                {
                    "relationship_facts": pd.DataFrame(
                        columns=[
                            "fact_id",
                            "source_type",
                            "source_id",
                            "source_date",
                            "fact_type",
                            "subject",
                            "subject_person_id",
                            "predicate",
                            "object",
                            "object_person_id",
                            "context",
                            "speaker",
                            "confidence",
                            "extracted_at",
                        ]
                    ),
                    "person_annotations": annotations,
                },
            )()
            xs_graph._enrich_person_nodes(G, data, valid)

        assert G.nodes["p_nomegrafa"].get("birthday") == "15 marzo 1985"
        assert G.nodes["p_nomegrafa"].get("location") == "Città Beta"
        assert G.nodes["p_nomegrafa"].get("tags") == ["tech", "investor"]





class TestExportIntegration:
    def test_export_includes_rel_fields(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()


        edge_key = tuple(sorted(["p_owner", "p_nomegrafa"]))
        G.add_edge(
            *edge_key,
            email_msgs=5,
            email_threads=2,
            email_co_msgs=0,
            email_co_threads=0,
            cal_events=1,
            tactiq_meetings=0,
            slack_msgs=0,
            rel_weight=10,
            rel_partner_of=1,
            weight=18,
            edge_type="interaction",
        )

        communities = {"p_owner": 0, "p_nomegrafa": 0, "p_nomegrafb": 1, "p_nomegrafc": 1}
        centrality = {}

        export_file = tmp_path / "network-graph.json"
        with (
            patch.object(xs_graph, "NETWORK_GRAPH_FILE", export_file),
            patch.object(xs_graph, "EXPORTS_DIR", tmp_path),
        ):
            xs_graph.export_network_graph(G, communities, centrality)

        output = json.loads(export_file.read_text())
        edges = output["edges"]
        assert len(edges) == 1
        assert edges[0]["rel_weight"] == 10
        assert edges[0]["rel_partner_of"] == 1

    def test_export_includes_enriched_node_attrs(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()
        G.nodes["p_nomegrafa"]["birthday"] = "15 marzo"
        G.nodes["p_nomegrafa"]["location"] = "Città Beta"
        G.nodes["p_nomegrafa"]["tags"] = ["tech", "investor"]
        G.nodes["p_nomegrafb"]["current_needs"] = ["CTO per aziendalfa"]

        communities = {"p_owner": 0, "p_nomegrafa": 0, "p_nomegrafb": 1, "p_nomegrafc": 1}
        centrality = {}

        export_file = tmp_path / "network-graph.json"
        with (
            patch.object(xs_graph, "NETWORK_GRAPH_FILE", export_file),
            patch.object(xs_graph, "EXPORTS_DIR", tmp_path),
        ):
            xs_graph.export_network_graph(G, communities, centrality)

        output = json.loads(export_file.read_text())
        nodes_by_id = {n["person_id"]: n for n in output["nodes"]}

        nomegrafa = nodes_by_id["p_nomegrafa"]
        assert nomegrafa["birthday"] == "15 marzo"
        assert nomegrafa["location"] == "Città Beta"
        assert nomegrafa["tags"] == ["tech", "investor"]

        nomegrafb = nodes_by_id["p_nomegrafb"]
        assert nomegrafb["current_needs"] == ["CTO per aziendalfa"]


        nomegrafc = nodes_by_id["p_nomegrafc"]
        assert "birthday" not in nomegrafc
        assert "current_needs" not in nomegrafc





class TestOwnerAliasRemapping:
    ""

    @staticmethod
    def _make_graph_with_owner():
        ""
        G = nx.Graph()
        G.add_node(
            xs_graph._ID_DEL_TITOLARE, name="Persona Titolare", score=100, node_type="person"
        )
        G.add_node("p_nomegrafa", name="Nomegrafa Cognomegrafa", score=50, node_type="person")
        G.add_node("p_nomegrafb", name="Nomegrafb Verdi", score=30, node_type="person")
        G.add_node("p_nomegrafc", name="Nomegrafc Cognomegrafc", score=20, node_type="person")
        valid = {xs_graph._ID_DEL_TITOLARE, "p_nomegrafa", "p_nomegrafb", "p_nomegrafc"}
        return G, valid

    def test_owner_alias_remapped_in_relationship_edges(self, tmp_path):
        ""
        G, valid = self._make_graph_with_owner()
        owner_aliases = {"p_owner_alias"}

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Titolare",
                    "subject_person_id": "p_owner_alias",
                    "predicate": "WORKS_WITH",
                    "object": "Nomegrafa",
                    "object_person_id": "p_nomegrafa",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(
                G, data, valid, owner_aliases=owner_aliases
            )

        assert new == 1
        edge_key = tuple(sorted([xs_graph._ID_DEL_TITOLARE, "p_nomegrafa"]))
        assert G.has_edge(*edge_key)
        assert G.edges[edge_key]["rel_works_with"] == 1

    def test_owner_alias_as_object_remapped(self, tmp_path):
        ""
        G, valid = self._make_graph_with_owner()
        owner_aliases = {"p_owner_alias"}

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "ADVISOR_TO",
                    "object": "Titolare",
                    "object_person_id": "p_owner_alias",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(
                G, data, valid, owner_aliases=owner_aliases
            )

        assert new == 1
        edge_key = tuple(sorted([xs_graph._ID_DEL_TITOLARE, "p_nomegrafa"]))
        assert G.has_edge(*edge_key)

    def test_both_sides_owner_alias_skipped(self, tmp_path):
        ""
        G, valid = self._make_graph_with_owner()
        owner_aliases = {"p_alias_1", "p_alias_2"}

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Owner 1",
                    "subject_person_id": "p_alias_1",
                    "predicate": "WORKS_WITH",
                    "object": "Owner 2",
                    "object_person_id": "p_alias_2",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            new, merged = xs_graph._add_relationship_edges(
                G, data, valid, owner_aliases=owner_aliases
            )

        assert new == 0
        assert merged == 0

    def test_no_aliases_works_as_before(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "FRIEND_OF",
                    "object": "Nomegrafb",
                    "object_person_id": "p_nomegrafb",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()

            new, merged = xs_graph._add_relationship_edges(G, data, valid)

        assert new == 1

    def test_owner_alias_enrichment_remapped(self, tmp_path):
        ""
        G, valid = self._make_graph_with_owner()
        owner_aliases = {"p_owner_alias"}

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "personal_detail",
                    "subject": "Titolare",
                    "subject_person_id": "p_owner_alias",
                    "predicate": "location",
                    "object": "Città Alfa",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            enriched = xs_graph._enrich_person_nodes(G, data, valid, owner_aliases=owner_aliases)

        assert enriched >= 1
        assert G.nodes[xs_graph._ID_DEL_TITOLARE].get("location") == "Città Alfa"

    def test_owner_alias_needs_remapped(self, tmp_path):
        ""
        G, valid = self._make_graph_with_owner()
        owner_aliases = {"p_owner_alias"}

        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "need",
                    "subject": "Titolare",
                    "subject_person_id": "p_owner_alias",
                    "predicate": "looking_for",
                    "object": "VP Engineering",
                    "confidence": "high",
                }
            ]
        )

        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            enriched = xs_graph._enrich_person_nodes(G, data, valid, owner_aliases=owner_aliases)

        assert enriched >= 1
        assert "VP Engineering" in G.nodes[xs_graph._ID_DEL_TITOLARE]["current_needs"]





class TestWeightConstants:
    def test_all_predicates_have_weights(self):
        ""
        expected = {
            "PARTNER_OF",
            "FAMILY_OF",
            "INVESTED_IN",
            "FRIEND_OF",
            "ADVISOR_TO",
            "REPORTS_TO",
            "RECOMMENDED_BY",
            "INTRODUCED_BY",
            "WORKS_WITH",
            "KNOWS_FROM",
        }
        assert set(xs_graph.RELATIONSHIP_WEIGHTS.keys()) == expected

    def test_partner_is_highest_weight(self):
        ""
        max_pred = max(xs_graph.RELATIONSHIP_WEIGHTS, key=xs_graph.RELATIONSHIP_WEIGHTS.get)
        assert max_pred == "PARTNER_OF"
        assert xs_graph.RELATIONSHIP_WEIGHTS["PARTNER_OF"] == 10





class TestKnowledgeEnrichment:
    def test_working_on_to_projects(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()
        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "need",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "WORKING_ON",
                    "object": "AI analytics platform",
                    "confidence": "high",
                }
            ]
        )
        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            xs_graph._enrich_person_nodes(G, data, valid)

        assert "AI analytics platform" in G.nodes["p_nomegrafa"]["projects"]

    def test_background_enrichment(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()
        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "personal_detail",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "background",
                    "object": "ex-Alfa Sachs",
                    "confidence": "high",
                }
            ]
        )
        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            xs_graph._enrich_person_nodes(G, data, valid)

        assert "ex-Alfa Sachs" in G.nodes["p_nomegrafa"]["background"]

    def test_interested_in_to_interests(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()
        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "need",
                    "subject": "Nomegrafb",
                    "subject_person_id": "p_nomegrafb",
                    "predicate": "INTERESTED_IN",
                    "object": "machine learning",
                    "confidence": "medium",
                }
            ]
        )
        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            xs_graph._enrich_person_nodes(G, data, valid)

        assert "machine learning" in G.nodes["p_nomegrafb"]["interests"]

    def test_struggling_with_to_challenges(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()
        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "need",
                    "subject": "Nomegrafc",
                    "subject_person_id": "p_nomegrafc",
                    "predicate": "STRUGGLING_WITH",
                    "object": "hiring senior devs",
                    "confidence": "high",
                }
            ]
        )
        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            xs_graph._enrich_person_nodes(G, data, valid)

        assert "hiring senior devs" in G.nodes["p_nomegrafc"]["challenges"]

    def test_family_of_bidirectional(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()
        facts = _make_facts_df(
            [
                {
                    "fact_id": "f1",
                    "fact_type": "relationship_fact",
                    "subject": "Nomegrafa",
                    "subject_person_id": "p_nomegrafa",
                    "predicate": "FAMILY_OF",
                    "object": "Nomegrafb",
                    "object_person_id": "p_nomegrafb",
                    "confidence": "high",
                }
            ]
        )
        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            xs_graph._enrich_person_nodes(G, data, valid)

        assert "Nomegrafb" in G.nodes["p_nomegrafa"]["family"]
        assert "Nomegrafa" in G.nodes["p_nomegrafb"]["family"]

    def test_current_needs_cap_raised(self, tmp_path):
        ""
        G, valid = _make_graph_with_people()
        facts_rows = [
            {
                "fact_id": f"f{i}",
                "fact_type": "need",
                "subject": "Nomegrafa",
                "subject_person_id": "p_nomegrafa",
                "predicate": "LOOKING_FOR",
                "object": f"need_{i}",
                "confidence": "high",
            }
            for i in range(20)
        ]
        facts = _make_facts_df(facts_rows)
        facts_file = tmp_path / "relationship-facts.parquet"
        facts.to_parquet(facts_file)

        with patch.object(xs_graph, "RELATIONSHIP_FACTS_FILE", facts_file):
            data = type("MockData", (), {"relationship_facts": facts, "person_annotations": {}})()
            xs_graph._enrich_person_nodes(G, data, valid)

        assert len(G.nodes["p_nomegrafa"]["current_needs"]) == 15

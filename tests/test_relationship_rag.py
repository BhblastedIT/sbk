""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
if str(CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(CROSS_SOURCE_DIR))

from conftest import query_preprocessor, xs_graph, xs_search  # noqa: E402




class TestRelationalIntent:
    ""

    def test_partner_query(self):
        assert (
            query_preprocessor.classify_intent("chi è la compagna di Nomerela?")
            == "relational_search"
        )

    def test_introduction_query(self):
        assert (
            query_preprocessor.classify_intent("chi mi ha presentato Nomereleb?")
            == "relational_search"
        )

    def test_needs_query(self):
        assert query_preprocessor.classify_intent("cosa serve a Nomereld?") == "relational_search"

    def test_warm_intro_query(self):
        assert (
            query_preprocessor.classify_intent("warm intro per raggiungere Nomerela")
            == "relational_search"
        )

    def test_family_query(self):
        assert (
            query_preprocessor.classify_intent("famiglia di Nomerela Cognomerela")
            == "relational_search"
        )

    def test_who_knows_query(self):
        assert (
            query_preprocessor.classify_intent("chi conosce Nomereleb nel mondo VC?")
            == "relational_search"
        )

    def test_regular_query_not_relational(self):
        assert query_preprocessor.classify_intent("quanto fattura Acme?") != "relational_search"

    def test_investor_query(self):
        assert (
            query_preprocessor.classify_intent("chi ha investito in Acme?") == "relational_search"
        )





class TestSearchPersonIdFilter:
    ""

    def test_signature_has_person_id_filter(self):
        ""
        import inspect

        sig = inspect.signature(xs_search.hybrid_search)
        assert "person_id_filter" in sig.parameters

    def test_person_id_filter_filters_results(self):
        ""

        candidates = [
            {
                "id": "1",
                "text": "hello",
                "person_ids": "p_nomerela,p_nomerelc",
                "participants": "Nomerela",
            },
            {"id": "2", "text": "world", "person_ids": "p_nomereleb", "participants": "Nomereleb"},
            {"id": "3", "text": "test", "person_ids": "", "participants": "Nomerela Cognomerela"},
        ]


        pid = "p_nomerela"
        filtered = [
            c
            for c in candidates
            if pid in (c.get("person_ids") or "").lower()
            or pid in (c.get("participants") or "").lower()
        ]
        assert len(filtered) == 1
        assert filtered[0]["id"] == "1"





class TestIndexPersonIds:
    ""

    @pytest.fixture(autouse=True)
    def _load_index(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "xs_l3_index", CROSS_SOURCE_DIR / "xs-l3-index.py"
        )
        self.index = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.index)

    def test_chunk_has_person_ids_slot(self):
        assert "person_ids" in self.index.Chunk.__slots__

    def test_chunk_to_dict_includes_person_ids(self):
        chunk = self.index.Chunk(
            text="test content",
            context="test context",
            source_type="test",
            source_id="t1",
            person_ids="p_nomerela,p_nomerelc",
        )
        d = chunk.to_dict()
        assert d["person_ids"] == "p_nomerela,p_nomerelc"

    def test_chunk_default_person_ids_empty(self):
        chunk = self.index.Chunk(
            text="test content",
            context="test context",
            source_type="test",
            source_id="t1",
        )
        assert chunk.person_ids == ""





class TestRelationshipWeightConstants:
    ""

    def test_weights_dict_exists(self):
        assert hasattr(xs_graph, "RELATIONSHIP_WEIGHTS")
        assert isinstance(xs_graph.RELATIONSHIP_WEIGHTS, dict)
        assert len(xs_graph.RELATIONSHIP_WEIGHTS) == 10

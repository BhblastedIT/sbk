""




import sys
from datetime import datetime, timedelta
from pathlib import Path


TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
CROSS_SOURCE_DIR = TOOLS_DIR / "cross-source"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
if str(CROSS_SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(CROSS_SOURCE_DIR))

import query_preprocessor as qp  # noqa: E402, I001
from conftest import xs_search  # noqa: E402





class TestDatePatternDomani:
    ""

    def test_domani_returns_future(self):
        now = datetime.now()
        result = qp.extract_date_filter("cosa ho domani?")
        assert result is not None

        tomorrow = now + timedelta(days=1)
        assert result["after"] == now.strftime("%Y-%m-%d")
        assert result["before"] == tomorrow.strftime("%Y-%m-%d")
        assert result["label"] == "domani"

    def test_dopodomani_before_domani(self):
        ""
        result = qp.extract_date_filter("dopodomani ho un meeting")
        assert result is not None
        assert result["label"] == "dopodomani"


class TestDatePatternAnnoScorso:
    ""

    def test_anno_scorso(self):
        now = datetime.now()
        result = qp.extract_date_filter("deal anno scorso")
        assert result is not None

        assert result["after"] == f"{now.year - 1}-01-01"
        assert result["before"] == f"{now.year - 1}-12-31"
        assert result["label"] == "anno scorso"

    def test_l_anno_scorso(self):
        result = qp.extract_date_filter("meeting l'anno scorso con Nomeuno")
        assert result is not None
        assert "anno scorso" in result["label"]


class TestDatePatternQuestAnno:
    ""

    def test_quest_anno(self):
        now = datetime.now()
        result = qp.extract_date_filter("decisioni prese quest'anno")
        assert result is not None

        assert result["after"] == f"{now.year}-01-01"
        assert "before" not in result
        assert result["label"] == "quest'anno"

    def test_questo_anno(self):
        now = datetime.now()
        result = qp.extract_date_filter("fatturato questo anno")
        assert result is not None

        assert result["after"] == f"{now.year}-01-01"


class TestDatePatternScorsoGiorno:
    ""

    def test_venerdi_scorso(self):
        now = datetime.now()
        result = qp.extract_date_filter("meeting venerdì scorso")
        assert result is not None


        assert result["after"] == result["before"]
        target = datetime.strptime(result["after"], "%Y-%m-%d")
        assert target.weekday() == 4

    def test_scorso_lunedi(self):
        result = qp.extract_date_filter("call scorso lunedì con ssnomea")
        assert result is not None
        target = datetime.strptime(result["after"], "%Y-%m-%d")
        assert target.weekday() == 0

    def test_martedi_scorso(self):
        result = qp.extract_date_filter("cosa ha detto martedì scorso?")
        assert result is not None
        target = datetime.strptime(result["after"], "%Y-%m-%d")
        assert target.weekday() == 1


class TestDatePatternEnglishBasic:
    ""

    def test_last_week(self):
        now = datetime.now()
        result = qp.extract_date_filter("email from last week")
        assert result is not None

        expected = now - timedelta(weeks=1)
        assert result["after"] == expected.strftime("%Y-%m-%d")
        assert result["label"] == "last week"

    def test_last_month(self):
        result = qp.extract_date_filter("deals closed last month")
        assert result is not None
        assert result["label"] == "last month"

    def test_yesterday(self):
        now = datetime.now()
        result = qp.extract_date_filter("what happened yesterday?")
        assert result is not None

        expected = now - timedelta(days=1)
        assert result["after"] == expected.strftime("%Y-%m-%d")
        assert result["label"] == "yesterday"

    def test_last_year(self):
        now = datetime.now()
        result = qp.extract_date_filter("revenue last year")
        assert result is not None

        assert result["after"] == f"{now.year - 1}-01-01"
        assert result["before"] == f"{now.year - 1}-12-31"


class TestDatePatternRange:
    ""

    def test_iso_range(self):
        result = qp.extract_date_filter("email dal 2025-06-01 al 2025-09-30")
        assert result is not None
        assert result["after"] == "2025-06-01"
        assert result["before"] == "2025-09-30"

    def test_month_range(self):
        now = datetime.now()
        result = qp.extract_date_filter("meeting da gennaio a marzo")
        assert result is not None

        assert result["after"] == f"{now.year}-01-01"
        assert result["before"].endswith("-31")


class TestDatePatternExisting:
    ""

    def test_ieri(self):
        result = qp.extract_date_filter("email di ieri")
        assert result is not None
        assert result["label"] == "ieri"

    def test_oggi(self):
        result = qp.extract_date_filter("meeting di oggi")
        assert result is not None
        assert result["label"] == "oggi"

    def test_settimana_scorsa(self):
        result = qp.extract_date_filter("la settimana scorsa")
        assert result is not None
        assert result["label"] == "la settimana scorsa"

    def test_q4_2025(self):
        result = qp.extract_date_filter("risultati q4 2025")
        assert result is not None
        assert result["after"] == "2025-10-01"
        assert result["before"] == "2025-12-31"

    def test_no_date(self):
        result = qp.extract_date_filter("chi è Nomequattro Rossi?")
        assert result is None





class TestEstimateTokens:
    ""

    def test_empty_string(self):
        assert xs_search._estimate_tokens("") == 0

    def test_short_string(self):

        assert xs_search._estimate_tokens("hello world!") == 3

    def test_longer_string(self):
        text = "a" * 400
        assert xs_search._estimate_tokens(text) == 100


class TestFormatContextForClaude:
    ""

    def _make_results(self, n, text_size=100):
        ""
        return [
            {
                "source_type": "email",
                "date": "2026-02-10",
                "context": f"Thread {i}",
                "text": f"Content {'x' * text_size}",
                "participants": "test@example.com",
            }
            for i in range(n)
        ]

    def test_small_results_all_included(self):
        results = self._make_results(3, text_size=50)
        context = xs_search.format_context_for_claude(results, max_tokens=10000)
        assert "Source 1" in context
        assert "Source 2" in context
        assert "Source 3" in context

    def test_large_results_truncated(self):


        results = self._make_results(10, text_size=500)
        context = xs_search.format_context_for_claude(results, max_tokens=300)
        assert "Source 1" in context
        assert "Source 10" not in context

    def test_single_large_result_always_included(self):
        ""
        results = self._make_results(1, text_size=100000)
        context = xs_search.format_context_for_claude(results, max_tokens=100)
        assert "Source 1" in context

    def test_default_max_tokens(self):
        ""
        assert xs_search.MAX_CONTEXT_TOKENS == 12_000





class TestQueryPipelineIntegration:
    ""

    def test_intent_classification(self):
        assert qp.classify_intent("quando ho visto Nomequattro?") == "temporal_search"
        assert qp.classify_intent("chi è Nomeuno?") == "person_lookup"
        assert qp.classify_intent("cosa devo fare?") == "action_search"
        assert qp.classify_intent("cosa abbiamo deciso su M&A?") == "decision_search"
        assert qp.classify_intent("cerca qualcosa") == "general_search"

    def test_acronym_expansion(self):
        variants = qp.expand_acronyms("stato crm oggi")
        assert len(variants) >= 2
        assert any("Attio" in v for v in variants)

    def test_normalize_query(self):
        assert qp.normalize_query("  troppi   spazi  ") == "troppi spazi"
        assert qp.normalize_query("") == ""

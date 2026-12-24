""











from xs_l3_extract_relationships import (
    PREDICATE_NORMALIZE,
    SYSTEM_PROMPT,
    build_system_prompt,
    extract_facts_from_parsed,
    get_fact_limits,
)




class TestExpandedPredicates:
    def test_19_predicates_in_prompt(self):
        ""
        expected = [
            "WORKS_AT",
            "WORKS_WITH",
            "REPORTS_TO",
            "MANAGES",
            "FOUNDED",
            "ADVISES",
            "PARTNER_OF",
            "CLIENT_OF",
            "PROVIDES_SERVICE_TO",
            "INVESTOR_IN",
            "OWNS_EQUITY_IN",
            "LENDS_TO",
            "BORROWS_FROM",
            "PAYS",
            "PAID_BY",
            "FAMILY_OF",
            "FRIEND_OF",
            "LIVES_IN",
            "KNOWS",
            "INTRODUCED_BY",
            "MEMBER_OF",
        ]
        for pred in expected:
            assert pred in SYSTEM_PROMPT, f"Missing predicate {pred} in SYSTEM_PROMPT"

    def test_normalize_works_at_synonyms(self):
        ""
        assert PREDICATE_NORMALIZE["EMPLOYED_AT"] == "WORKS_AT"
        assert PREDICATE_NORMALIZE["WORKS_FOR"] == "WORKS_AT"
        assert PREDICATE_NORMALIZE["HIRED_BY"] == "WORKS_AT"

    def test_normalize_manages_synonyms(self):
        ""
        assert PREDICATE_NORMALIZE["LEADS"] == "MANAGES"
        assert PREDICATE_NORMALIZE["SUPERVISES"] == "MANAGES"

    def test_normalize_financial_predicates(self):
        ""
        assert PREDICATE_NORMALIZE["INVESTED_IN"] == "INVESTOR_IN"
        assert PREDICATE_NORMALIZE["OWNS"] == "OWNS_EQUITY_IN"
        assert PREDICATE_NORMALIZE["SHAREHOLDER_OF"] == "OWNS_EQUITY_IN"
        assert PREDICATE_NORMALIZE["LENT_TO"] == "LENDS_TO"

    def test_backward_compat_old_predicates(self):
        ""
        assert PREDICATE_NORMALIZE["FAMILY"] == "FAMILY_OF"
        assert PREDICATE_NORMALIZE["WORKED_WITH"] == "WORKS_WITH"
        assert PREDICATE_NORMALIZE["FOUNDED"] == "FOUNDER_OF"
        assert PREDICATE_NORMALIZE["MARRIED_TO"] == "FAMILY_OF"

    def test_normalize_knows_variants(self):
        ""
        assert PREDICATE_NORMALIZE["KNOWS_FROM"] == "KNOWS"
        assert PREDICATE_NORMALIZE["MET_AT"] == "KNOWS"
        assert PREDICATE_NORMALIZE["RECOMMENDED_BY"] == "INTRODUCED_BY"





class TestAdaptiveLimits:
    def test_short_doc_limits(self):
        ""
        facts, ctx = get_fact_limits(200)
        assert facts == 5
        assert ctx == 150

    def test_medium_doc_limits(self):
        ""
        facts, ctx = get_fact_limits(1000)
        assert facts == 10
        assert ctx == 200

    def test_long_doc_limits(self):
        ""
        facts, ctx = get_fact_limits(3000)
        assert facts == 15
        assert ctx == 250

    def test_meeting_doc_limits(self):
        ""
        facts, ctx = get_fact_limits(10000)
        assert facts == 25
        assert ctx == 250

    def test_long_meeting_limits(self):
        ""
        facts, ctx = get_fact_limits(20000)
        assert facts == 35
        assert ctx == 300





class TestBuildSystemPrompt:
    def test_injects_max_facts_short(self):
        ""
        prompt = build_system_prompt(200)
        assert "Maximum 5 facts" in prompt

    def test_injects_max_facts_long(self):
        ""
        prompt = build_system_prompt(20000)
        assert "Maximum 35 facts" in prompt

    def test_injects_max_context(self):
        ""
        prompt = build_system_prompt(10000)
        assert "max 250 chars" in prompt





class TestContextExpansion:
    def test_financial_context_250_chars(self):
        ""
        long_context = (
            "Persona Uno holds 10% of Azienda Alfa. The equity was transferred through a complex deal "
            + "x" * 200
        )
        parsed = {
            "relationship_facts": [],
            "personal_details": [],
            "introductions": [],
            "needs_and_interests": [],
            "financial_facts": [
                {
                    "person_or_entity": "Alex Demo",
                    "fact_type": "equity_stake",
                    "value": "36%",
                    "currency": "",
                    "context": long_context,
                    "confidence": "high",
                }
            ],
            "deal_terms": [],
        }
        doc = {"source": "plaud", "source_id": "test", "date": "2024-01-01"}
        facts = extract_facts_from_parsed(parsed, doc)
        financial_facts = [f for f in facts if f["fact_type"] == "financial_fact"]
        assert len(financial_facts) == 1

        assert len(financial_facts[0]["context"]) == 250

    def test_deal_terms_context_250_chars(self):
        ""
        long_context = "Term sheet condition: " + "y" * 250
        parsed = {
            "relationship_facts": [],
            "personal_details": [],
            "introductions": [],
            "needs_and_interests": [],
            "financial_facts": [],
            "deal_terms": [
                {
                    "parties": ["Demo", "ACME"],
                    "term_type": "condition",
                    "description": "Must close by Q2",
                    "value": "",
                    "conditions": "",
                    "context": long_context,
                    "confidence": "high",
                }
            ],
        }
        doc = {"source": "email", "source_id": "test2", "date": "2024-01-01"}
        facts = extract_facts_from_parsed(parsed, doc)
        deal_facts = [f for f in facts if f["fact_type"] == "deal_term"]
        assert len(deal_facts) == 1
        assert len(deal_facts[0]["context"]) == 250

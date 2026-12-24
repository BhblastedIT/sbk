""









import pandas as pd
from conftest import em_enrich


def _make_msgs(rows: list[dict]) -> pd.DataFrame:
    ""
    defaults = {
        "from_addr": "",
        "to_addr": "",
        "cc": "",
        "date": pd.Timestamp("2025-01-01"),
        "subject": "test",
        "thread_id": "t1",
        "id": "m1",
        "account": "test",
        "labels": "",
    }
    records = []
    for r in rows:
        record = {**defaults, **r}
        records.append(record)
    return pd.DataFrame(records)


class TestBuildInteractionsDirect:
    ""

    def test_single_recipient(self):
        msgs = _make_msgs([{"from_addr": "a@x-com.example", "to_addr": "b@x-com.example"}])
        result = em_enrich.build_interactions(msgs)
        assert len(result) == 1
        row = result.iloc[0]
        assert row["from_email"] == "a@x-com.example"
        assert row["to_email"] == "b@x-com.example"
        assert row["relation_type"] == "direct"

    def test_multiple_to_recipients(self):
        msgs = _make_msgs(
            [{"from_addr": "a@x-com.example", "to_addr": "b@x-com.example, c@x-com.example"}]
        )
        result = em_enrich.build_interactions(msgs)
        direct = result[result["relation_type"] == "direct"]
        assert len(direct) == 2
        assert set(direct["to_email"]) == {"b@x-com.example", "c@x-com.example"}

    def test_cc_creates_direct_edge(self):
        msgs = _make_msgs([{"from_addr": "a@x-com.example", "cc": "d@x-com.example"}])
        result = em_enrich.build_interactions(msgs)
        direct = result[result["relation_type"] == "direct"]
        assert len(direct) == 1
        assert direct.iloc[0]["to_email"] == "d@x-com.example"

    def test_self_loop_excluded(self):
        msgs = _make_msgs(
            [{"from_addr": "a@x-com.example", "to_addr": "a@x-com.example, b@x-com.example"}]
        )
        result = em_enrich.build_interactions(msgs)
        direct = result[result["relation_type"] == "direct"]
        assert len(direct) == 1
        assert direct.iloc[0]["to_email"] == "b@x-com.example"


class TestBuildInteractionsCoRecipient:
    ""

    def test_two_to_recipients_create_co_edge(self):
        msgs = _make_msgs(
            [{"from_addr": "sender@x-com.example", "to_addr": "a@x-com.example, b@x-com.example"}]
        )
        result = em_enrich.build_interactions(msgs)
        co = result[result["relation_type"] == "co_recipient"]
        assert len(co) == 1
        emails = {co.iloc[0]["from_email"], co.iloc[0]["to_email"]}
        assert emails == {"a@x-com.example", "b@x-com.example"}

    def test_three_recipients_create_three_co_edges(self):
        msgs = _make_msgs(
            [
                {
                    "from_addr": "sender@x-com.example",
                    "to_addr": "a@x-com.example, b@x-com.example, c@x-com.example",
                }
            ]
        )
        result = em_enrich.build_interactions(msgs)
        co = result[result["relation_type"] == "co_recipient"]
        assert len(co) == 3

    def test_to_plus_cc_creates_co_edges(self):
        msgs = _make_msgs(
            [
                {
                    "from_addr": "sender@x-com.example",
                    "to_addr": "a@x-com.example",
                    "cc": "b@x-com.example",
                }
            ]
        )
        result = em_enrich.build_interactions(msgs)
        co = result[result["relation_type"] == "co_recipient"]
        assert len(co) == 1
        emails = {co.iloc[0]["from_email"], co.iloc[0]["to_email"]}
        assert emails == {"a@x-com.example", "b@x-com.example"}

    def test_single_recipient_no_co_edge(self):
        msgs = _make_msgs([{"from_addr": "sender@x-com.example", "to_addr": "a@x-com.example"}])
        result = em_enrich.build_interactions(msgs)
        co = result[result["relation_type"] == "co_recipient"]
        assert len(co) == 0

    def test_sender_excluded_from_co_recipients(self):
        ""
        msgs = _make_msgs(
            [{"from_addr": "sender@x-com.example", "to_addr": "a@x-com.example, b@x-com.example"}]
        )
        result = em_enrich.build_interactions(msgs)
        co = result[result["relation_type"] == "co_recipient"]
        all_emails = set(co["from_email"]) | set(co["to_email"])
        assert "sender@x-com.example" not in all_emails

    def test_co_edges_sorted_alphabetically(self):
        ""
        msgs = _make_msgs(
            [{"from_addr": "sender@x-com.example", "to_addr": "z@x-com.example, a@x-com.example"}]
        )
        result = em_enrich.build_interactions(msgs)
        co = result[result["relation_type"] == "co_recipient"]
        assert co.iloc[0]["from_email"] == "a@x-com.example"
        assert co.iloc[0]["to_email"] == "z@x-com.example"


class TestBuildInteractionsAggregation:
    ""

    def test_same_pair_aggregates(self):
        msgs = _make_msgs(
            [
                {"from_addr": "a@x-com.example", "to_addr": "b@x-com.example", "thread_id": "t1"},
                {"from_addr": "a@x-com.example", "to_addr": "b@x-com.example", "thread_id": "t2"},
            ]
        )
        result = em_enrich.build_interactions(msgs)
        direct = result[result["relation_type"] == "direct"]
        assert len(direct) == 1
        assert direct.iloc[0]["msg_count"] == 2
        assert direct.iloc[0]["thread_count"] == 2

    def test_co_edges_aggregate_across_emails(self):
        msgs = _make_msgs(
            [
                {
                    "from_addr": "s@x-com.example",
                    "to_addr": "a@x-com.example, b@x-com.example",
                    "thread_id": "t1",
                },
                {
                    "from_addr": "s@x-com.example",
                    "to_addr": "a@x-com.example, b@x-com.example",
                    "thread_id": "t2",
                },
            ]
        )
        result = em_enrich.build_interactions(msgs)
        co = result[result["relation_type"] == "co_recipient"]
        assert len(co) == 1
        assert co.iloc[0]["msg_count"] == 2

    def test_date_range_tracks_first_last(self):
        msgs = _make_msgs(
            [
                {
                    "from_addr": "a@x-com.example",
                    "to_addr": "b@x-com.example",
                    "date": pd.Timestamp("2025-01-01"),
                },
                {
                    "from_addr": "a@x-com.example",
                    "to_addr": "b@x-com.example",
                    "date": pd.Timestamp("2025-06-15"),
                },
            ]
        )
        result = em_enrich.build_interactions(msgs)
        row = result.iloc[0]
        assert row["first_date"] == pd.Timestamp("2025-01-01")
        assert row["last_date"] == pd.Timestamp("2025-06-15")


class TestBuildInteractionsEmpty:
    ""

    def test_no_messages(self):
        msgs = _make_msgs([])
        result = em_enrich.build_interactions(msgs)
        assert len(result) == 0

    def test_only_self_emails(self):
        msgs = _make_msgs([{"from_addr": "a@x-com.example", "to_addr": "a@x-com.example"}])
        result = em_enrich.build_interactions(msgs)
        assert len(result) == 0


class TestParseHelpers:
    ""

    def test_parse_email_addr(self):
        assert (
            em_enrich.parse_email_addr("Nomeena <nomeena@x-com.example>") == "nomeena@x-com.example"
        )
        assert em_enrich.parse_email_addr("plain@x-com.example") == "plain@x-com.example"
        assert em_enrich.parse_email_addr("") == ""

    def test_parse_email_list(self):
        result = em_enrich.parse_email_list("a@x-com.example, b@x-com.example, c@x-com.example")
        assert result == ["a@x-com.example", "b@x-com.example", "c@x-com.example"]

    def test_parse_email_list_with_names(self):
        result = em_enrich.parse_email_list_with_names(
            "Nomeena <nomeena@x-com.example>, Jane <jane@x-com.example>"
        )
        assert len(result) == 2
        assert result[0][0] == "nomeena@x-com.example"
        assert result[1][0] == "jane@x-com.example"

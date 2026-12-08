""











from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import sbk_config  # noqa: E402


_ORIGINAL_OWN_EMAILS = sbk_config.OWN_EMAILS

sbk_config.OWN_EMAILS = {
    "owner@test-com.example",
    "owner.full@test-com.example",
}

sys.path.insert(0, str(_TOOLS_DIR / "rq"))

from importlib import import_module  # noqa: E402

rq_mod = import_module("rq-daily-stats")
compute_daily_stats = rq_mod.compute_daily_stats
extract_email = rq_mod.extract_email


sbk_config.OWN_EMAILS = _ORIGINAL_OWN_EMAILS




COLUMNS = [
    "source",
    "account",
    "interaction_id",
    "date",
    "from_addr",
    "to_addr",
    "interaction_type",
    "weight",
    "meeting_count",
]


def _make_row(
    from_addr: str,
    to_addr: str,
    date_str: str,
    source: str = "email",
    interaction_type: str = "direct_1to1",
    weight: float = 1.0,
) -> dict:
    return {
        "source": source,
        "account": "test",
        "interaction_id": f"id_{hash((from_addr, to_addr, date_str)) % 10000}",
        "date": date_str,
        "from_addr": from_addr,
        "to_addr": to_addr,
        "interaction_type": interaction_type,
        "weight": weight,
        "meeting_count": float("nan"),
    }


def _make_df(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    return pd.DataFrame(rows)





class TestEmptyInput:
    def test_empty_returns_expected_columns(self):
        result = compute_daily_stats(pd.DataFrame(columns=COLUMNS))
        assert list(result.columns) == [
            "date",
            "proactive_outreach_count",
            "new_contacts_count",
            "relationship_maintenance_score",
        ]
        assert len(result) == 0


class TestSingleOutboundProactive:
    def test_one_outbound_is_proactive(self):
        ""
        rows = [
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_contact1",
                date_str="2009-03-01 10:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows))
        assert len(result) == 1
        assert result.iloc[0]["proactive_outreach_count"] == 1


class TestNewContactDetection:
    def test_first_interaction_counts_as_new(self):
        ""
        rows = [
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_new_person",
                date_str="2009-03-01 10:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows))
        assert result.iloc[0]["new_contacts_count"] == 1

    def test_same_contact_second_day_not_new(self):
        ""
        rows = [
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_contact1",
                date_str="2009-03-01 10:00:00+00:00",
            ),
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_contact1",
                date_str="2009-03-02 10:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows))
        day2 = result[result["date"] == date(2009, 3, 2)]
        assert day2.iloc[0]["new_contacts_count"] == 0


class TestNotProactiveWithInbound:
    def test_inbound_within_48h_not_proactive(self):
        ""
        email_to_pid = {"anomepvq@example.com": "p_anomepvq"}
        rows = [

            _make_row(
                from_addr="Anomepvq <anomepvq@example.com>",
                to_addr="p_other_recipient",
                date_str="2009-03-01 04:00:00+00:00",
            ),

            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_anomepvq",
                date_str="2009-03-01 10:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows), email_to_pid=email_to_pid)
        assert result.iloc[0]["proactive_outreach_count"] == 0

    def test_inbound_beyond_48h_is_proactive(self):
        ""
        email_to_pid = {"persona1@example.com": "p_persona1"}
        rows = [

            _make_row(
                from_addr="Nome1 Cognome1 <persona1@example.com>",
                to_addr="p_other_recipient",
                date_str="2009-02-26 10:00:00+00:00",
            ),

            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_persona1",
                date_str="2009-03-01 10:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows), email_to_pid=email_to_pid)
        day = result[result["date"] == date(2009, 3, 1)]
        assert day.iloc[0]["proactive_outreach_count"] == 1


class TestMultiDayOutput:
    def test_three_days_output(self):
        ""
        rows = [
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_a",
                date_str="2009-03-01 10:00:00+00:00",
            ),
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_b",
                date_str="2009-03-02 10:00:00+00:00",
            ),
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_c",
                date_str="2009-03-03 10:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows))
        assert len(result) == 3
        assert result["proactive_outreach_count"].sum() == 3
        assert result["new_contacts_count"].sum() == 3

    def test_mixed_inbound_outbound_days(self):
        ""
        email_to_pid = {"nomeppq@example.com": "p_nomeppq"}
        rows = [

            _make_row(
                from_addr="Nomeppq <nomeppq@example.com>",
                to_addr="p_someone",
                date_str="2009-03-01 10:00:00+00:00",
            ),

            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_nomeppq",
                date_str="2009-03-02 08:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows), email_to_pid=email_to_pid)
        assert len(result) == 2
        day2 = result[result["date"] == date(2009, 3, 2)]
        assert day2.iloc[0]["proactive_outreach_count"] == 0


class TestMaintenanceScoreNaN:
    def test_maintenance_score_always_nan(self):
        ""
        rows = [
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_x",
                date_str="2009-03-01 10:00:00+00:00",
            ),
            _make_row(
                from_addr="Owner <owner@test-com.example>",
                to_addr="p_y",
                date_str="2009-03-02 10:00:00+00:00",
            ),
        ]
        result = compute_daily_stats(_make_df(rows))
        assert result["relationship_maintenance_score"].isna().all()


class TestExtractEmail:
    def test_name_angle_bracket(self):
        assert extract_email("Owner <owner@test-com.example>") == "owner@test-com.example"

    def test_raw_email(self):
        assert extract_email("owner@test-com.example") == "owner@test-com.example"

    def test_empty_string(self):
        assert extract_email("") == ""

    def test_none(self):
        assert extract_email(None) == ""

    def test_case_normalization(self):
        assert extract_email("OWNER@TEST-COM.EXAMPLE") == "owner@test-com.example"

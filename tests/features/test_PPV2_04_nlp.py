""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest


_SCRIPT = Path(__file__).resolve().parent.parent.parent / "tools" / "nlp" / "ai-daily-stats.py"
_spec = importlib.util.spec_from_file_location("ai_daily_stats", _SCRIPT)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
compute_daily_stats = _mod.compute_daily_stats





@pytest.fixture
def empty_action_df():
    return pd.DataFrame(
        columns=[
            "date",
            "meeting_id",
            "meeting_title",
            "speaker",
            "assignee",
            "action_text",
            "deadline",
            "context",
            "extraction_method",
            "pattern_matched",
            "source",
        ]
    )


@pytest.fixture
def basic_action_df():
    ""
    return pd.DataFrame(
        [
            {"date": "2009-03-10", "action_text": "Send report"},
            {"date": "2009-03-10", "action_text": "Review PR"},
            {"date": "2009-03-10", "action_text": "Update docs"},
        ]
    )


@pytest.fixture
def multi_day_action_df():
    ""
    return pd.DataFrame(
        [
            {"date": "2009-03-10", "action_text": "Task A"},
            {"date": "2009-03-10", "action_text": "Task B"},
            {"date": "2009-03-10", "action_text": "Task C"},
            {"date": "2009-03-11", "action_text": "Task D"},
        ]
    )


@pytest.fixture
def decisions_df():
    ""
    return pd.DataFrame(
        [
            {"date": "2009-03-10", "decision_text": "Go with option A"},
            {"date": "2009-03-10", "decision_text": "Approve budget"},
            {"date": "2009-03-12", "decision_text": "Delay launch"},
        ]
    )





class TestEmptyInput:
    def test_empty_returns_empty_with_schema(self, empty_action_df):
        result = compute_daily_stats(empty_action_df)
        assert result.empty
        expected_cols = {"date", "action_items_generated", "decisions_count"}
        assert expected_cols == set(result.columns)

    def test_empty_with_no_decisions(self, empty_action_df):
        result = compute_daily_stats(empty_action_df, decisions_df=None)
        assert result.empty

    def test_empty_with_empty_decisions(self, empty_action_df):
        empty_dec = pd.DataFrame(columns=["date", "decision_text"])
        result = compute_daily_stats(empty_action_df, decisions_df=empty_dec)
        assert result.empty


class TestBasicCount:
    def test_single_day_count(self, basic_action_df):
        result = compute_daily_stats(basic_action_df)
        assert len(result) == 1
        assert result.iloc[0]["action_items_generated"] == 3
        assert result.iloc[0]["decisions_count"] == 0

    def test_decisions_included(self, basic_action_df, decisions_df):
        result = compute_daily_stats(basic_action_df, decisions_df)
        row_mar10 = result[result["date"] == pd.Timestamp("2009-03-10")].iloc[0]
        assert row_mar10["action_items_generated"] == 3
        assert row_mar10["decisions_count"] == 2


class TestMultiDay:
    def test_multiple_days(self, multi_day_action_df):
        result = compute_daily_stats(multi_day_action_df)
        assert len(result) == 2
        result = result.sort_values("date").reset_index(drop=True)
        assert result.iloc[0]["action_items_generated"] == 3
        assert result.iloc[1]["action_items_generated"] == 1

    def test_outer_join_fills_zeros(self, multi_day_action_df, decisions_df):
        result = compute_daily_stats(multi_day_action_df, decisions_df)

        assert len(result) == 3
        result = result.sort_values("date").reset_index(drop=True)

        row_mar12 = result[result["date"] == pd.Timestamp("2009-03-12")].iloc[0]
        assert row_mar12["action_items_generated"] == 0
        assert row_mar12["decisions_count"] == 1

    def test_dates_sorted(self, multi_day_action_df):
        result = compute_daily_stats(multi_day_action_df)
        dates = list(result["date"])
        assert dates == sorted(dates)


class TestSchema:
    def test_output_columns(self, basic_action_df):
        result = compute_daily_stats(basic_action_df)
        expected = {"date", "action_items_generated", "decisions_count"}
        assert set(result.columns) == expected

    def test_date_is_datetime(self, basic_action_df):
        result = compute_daily_stats(basic_action_df)
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

    def test_counts_are_int(self, basic_action_df, decisions_df):
        result = compute_daily_stats(basic_action_df, decisions_df)
        assert result["action_items_generated"].dtype in ("int64", "int32", "int")
        assert result["decisions_count"].dtype in ("int64", "int32", "int")

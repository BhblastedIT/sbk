""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest


_SCRIPT = Path(__file__).resolve().parent.parent.parent / "tools" / "slack" / "sl-l2-daily-stats.py"
_spec = importlib.util.spec_from_file_location("sl_l2_daily_stats", _SCRIPT)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
compute_daily_stats = _mod.compute_daily_stats
OWNER_NAME = _mod.OWNER_NAME


@pytest.fixture
def empty_df():
    return pd.DataFrame(
        columns=[
            "from_user",
            "to_user",
            "channel",
            "channel_id",
            "timestamp",
            "message_type",
            "source",
        ]
    )


@pytest.fixture
def single_message_df():
    return pd.DataFrame(
        [
            {
                "from_user": OWNER_NAME,
                "to_user": "John Doe",
                "channel": "general",
                "channel_id": "C001",
                "timestamp": "2026-03-10T10:00:00",
                "message_type": "mention",
                "source": "slack",
            }
        ]
    )


@pytest.fixture
def multi_day_df():
    rows = [

        {
            "from_user": OWNER_NAME,
            "to_user": "Anomepvt",
            "channel": "general",
            "channel_id": "C001",
            "timestamp": "2026-03-10T09:00:00",
            "message_type": "dm",
            "source": "slack",
        },
        {
            "from_user": OWNER_NAME,
            "to_user": "Bob",
            "channel": "dm-bob",
            "channel_id": "C002",
            "timestamp": "2026-03-10T10:00:00",
            "message_type": "dm",
            "source": "slack",
        },
        {
            "from_user": OWNER_NAME,
            "to_user": "Team",
            "channel": "general",
            "channel_id": "C001",
            "timestamp": "2026-03-10T11:00:00",
            "message_type": "mention",
            "source": "slack",
        },

        {
            "from_user": OWNER_NAME,
            "to_user": "Nomepvt",
            "channel": "dev",
            "channel_id": "C003",
            "timestamp": "2026-03-11T14:00:00",
            "message_type": "mention",
            "source": "slack",
        },

        {
            "from_user": "Anomepvt",
            "to_user": OWNER_NAME,
            "channel": "general",
            "channel_id": "C001",
            "timestamp": "2026-03-10T09:30:00",
            "message_type": "dm",
            "source": "slack",
        },
    ]
    return pd.DataFrame(rows)


class TestEmptyInput:
    def test_empty_returns_empty_with_schema(self, empty_df):
        result = compute_daily_stats(empty_df)
        assert result.empty
        expected_cols = {
            "date",
            "slack_messages_sent",
            "slack_dm_count",
            "slack_channels_active",
            "slack_avg_response_min",
        }
        assert expected_cols == set(result.columns)


class TestSingleMessage:
    def test_single_message_counts(self, single_message_df):
        result = compute_daily_stats(single_message_df)
        assert len(result) == 1
        assert result.iloc[0]["slack_messages_sent"] == 1
        assert result.iloc[0]["slack_dm_count"] == 0
        assert result.iloc[0]["slack_channels_active"] == 1


class TestOwnerFilter:
    def test_excludes_other_users(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)

        total = result["slack_messages_sent"].sum()
        assert total == 4

    def test_no_owner_messages(self):
        df = pd.DataFrame(
            [
                {
                    "from_user": "Someone Else",
                    "to_user": "Another",
                    "channel": "random",
                    "channel_id": "C999",
                    "timestamp": "2026-03-10T10:00:00",
                    "message_type": "dm",
                    "source": "slack",
                }
            ]
        )
        result = compute_daily_stats(df)
        assert result.empty


class TestDMCount:
    def test_dm_count_per_day(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)
        result = result.sort_values("date").reset_index(drop=True)

        assert result.iloc[0]["slack_dm_count"] == 2

        assert result.iloc[1]["slack_dm_count"] == 0


class TestChannelsActive:
    def test_channels_active_per_day(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)
        result = result.sort_values("date").reset_index(drop=True)

        assert result.iloc[0]["slack_channels_active"] == 2

        assert result.iloc[1]["slack_channels_active"] == 1


class TestMultiDay:
    def test_multiple_days_produced(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)
        assert len(result) == 2

    def test_dates_sorted(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)
        dates = list(result["date"])
        assert dates == sorted(dates)


class TestResponseTimeComputed:
    def test_response_time_column_exists(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)
        assert "slack_avg_response_min" in result.columns


class TestOutputSchema:
    def test_output_columns(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)
        expected = {
            "date",
            "slack_messages_sent",
            "slack_dm_count",
            "slack_channels_active",
            "slack_avg_response_min",
        }
        assert set(result.columns) == expected

    def test_date_is_datetime(self, multi_day_df):
        result = compute_daily_stats(multi_day_df)
        assert pd.api.types.is_datetime64_any_dtype(result["date"])

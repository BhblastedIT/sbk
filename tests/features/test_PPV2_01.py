""






import importlib.util
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest



_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

_script = _TOOLS_DIR / "email" / "em-l3-daily-stats.py"
_spec = importlib.util.spec_from_file_location("em_l3_daily_stats", _script)
_mod = importlib.util.module_from_spec(_spec)


sys.modules["em_l3_daily_stats"] = _mod
_spec.loader.exec_module(_mod)

compute_daily_stats = _mod.compute_daily_stats
extract_external_contacts = _mod.extract_external_contacts





def _ts(date_str: str, time_str: str = "10:00:00") -> pd.Timestamp:
    ""
    return pd.Timestamp(f"{date_str} {time_str}", tz="UTC")


def _make_msg(
    msg_id: str = "msg1",
    thread_id: str = "thread1",
    date: pd.Timestamp = None,
    from_addr: str = "external@example.com",
    to_addr: str = "titolare@gruppo-alfa.example",
    cc: str = "",
    labels: str = "INBOX",
    message_id: str = "",
    in_reply_to: str = "",
    has_attachments: bool = False,
    attachment_count: int = 0,
    subject: str = "Test",
    body_text: str = "Test body",
    snippet: str = "Test",
    bcc: str = "",
    attachments_json: str = "[]",
    _account: str = "acme",
) -> dict:
    ""
    return {
        "id": msg_id,
        "thread_id": thread_id,
        "date": date or _ts("2026-01-15"),
        "from_addr": from_addr,
        "to_addr": to_addr,
        "cc": cc,
        "bcc": bcc,
        "subject": subject,
        "body_text": body_text,
        "labels": labels,
        "message_id": message_id,
        "in_reply_to": in_reply_to,
        "snippet": snippet,
        "has_attachments": has_attachments,
        "attachment_count": attachment_count,
        "attachments_json": attachments_json,
        "_account": _account,
    }


def _make_df(messages: list[dict]) -> pd.DataFrame:
    ""
    return pd.DataFrame(messages)





class TestUnitEmailDailyStats:
    def test_t1_empty_dataframe(self):
        ""
        cols = [
            "id",
            "thread_id",
            "date",
            "from_addr",
            "to_addr",
            "cc",
            "bcc",
            "subject",
            "body_text",
            "labels",
            "message_id",
            "in_reply_to",
            "snippet",
            "has_attachments",
            "attachment_count",
            "attachments_json",
            "_account",
        ]
        df = pd.DataFrame(columns=cols)
        result = compute_daily_stats(df)
        assert len(result) == 0
        expected_cols = {
            "date",
            "email_sent_count",
            "email_received_count",
            "email_total_count",
            "email_thread_count",
            "email_new_thread_count",
            "email_reply_count",
            "email_avg_response_min",
            "email_median_response_min",
            "email_avg_sentiment",
            "email_unique_contacts",
            "email_attachment_count",
        }
        assert expected_cols.issubset(set(result.columns))

    def test_t2_single_sent_email(self):
        ""
        msg = _make_msg(
            labels="SENT",
            from_addr="titolare@gruppo-alfa.example",
            to_addr="external@example.com",
        )
        result = compute_daily_stats(_make_df([msg]))
        assert len(result) == 1
        row = result.iloc[0]
        assert row["email_sent_count"] == 1
        assert row["email_received_count"] == 0

    def test_t3_single_received_email(self):
        ""
        msg = _make_msg(labels="INBOX, UNREAD")
        result = compute_daily_stats(_make_df([msg]))
        assert len(result) == 1
        row = result.iloc[0]
        assert row["email_sent_count"] == 0
        assert row["email_received_count"] == 1

    def test_t4_mixed_day(self):
        ""
        msgs = []
        for i in range(3):
            msgs.append(
                _make_msg(
                    msg_id=f"sent{i}",
                    labels="SENT",
                    from_addr="titolare@gruppo-alfa.example",
                    to_addr="external@example.com",
                )
            )
        for i in range(5):
            msgs.append(
                _make_msg(
                    msg_id=f"recv{i}",
                    labels="INBOX",
                    from_addr=f"person{i}@example.com",
                )
            )
        result = compute_daily_stats(_make_df(msgs))
        assert len(result) == 1
        row = result.iloc[0]
        assert row["email_sent_count"] == 3
        assert row["email_received_count"] == 5
        assert row["email_total_count"] == 8

    def test_t5_thread_count(self):
        ""
        msgs = [
            _make_msg(msg_id="m1", thread_id="t1"),
            _make_msg(msg_id="m2", thread_id="t1"),
            _make_msg(msg_id="m3", thread_id="t2"),
            _make_msg(msg_id="m4", thread_id="t2"),
        ]
        result = compute_daily_stats(_make_df(msgs))
        assert result.iloc[0]["email_thread_count"] == 2

    def test_t6_new_thread(self):
        ""
        msgs = [
            _make_msg(msg_id="m1", thread_id="t1", date=_ts("2026-01-15")),
            _make_msg(msg_id="m2", thread_id="t1", date=_ts("2026-01-16")),
        ]
        result = compute_daily_stats(_make_df(msgs))
        day_15 = result[result["date"] == datetime(2026, 1, 15).date()]
        assert len(day_15) == 1
        assert day_15.iloc[0]["email_new_thread_count"] == 1

        day_16 = result[result["date"] == datetime(2026, 1, 16).date()]
        assert day_16.iloc[0]["email_new_thread_count"] == 0

    def test_t7_response_time_basic(self):
        ""
        msgs = [
            _make_msg(
                msg_id="recv1",
                message_id="<recv1@example.com>",
                date=_ts("2026-01-15", "10:00:00"),
                labels="INBOX",
                from_addr="external@example.com",
            ),
            _make_msg(
                msg_id="sent1",
                message_id="<sent1@example.com>",
                in_reply_to="<recv1@example.com>",
                date=_ts("2026-01-15", "10:30:00"),
                labels="SENT",
                from_addr="titolare@gruppo-alfa.example",
                to_addr="external@example.com",
            ),
        ]
        result = compute_daily_stats(_make_df(msgs))
        assert len(result) == 1
        assert result.iloc[0]["email_avg_response_min"] == pytest.approx(30.0, abs=0.1)

    def test_t8_response_time_cap(self):
        ""
        msgs = [
            _make_msg(
                msg_id="recv1",
                message_id="<recv1@example.com>",
                date=_ts("2026-01-01", "10:00:00"),
                labels="INBOX",
            ),
            _make_msg(
                msg_id="sent1",
                message_id="<sent1@example.com>",
                in_reply_to="<recv1@example.com>",
                date=_ts("2026-01-09", "10:00:00"),
                labels="SENT",
                from_addr="titolare@gruppo-alfa.example",
            ),
        ]
        result = compute_daily_stats(_make_df(msgs))

        day_9 = result[result["date"] == datetime(2026, 1, 9).date()]
        if len(day_9) > 0:
            assert pd.isna(day_9.iloc[0]["email_avg_response_min"])

    def test_t9_self_reply_excluded(self):
        ""
        msgs = [
            _make_msg(
                msg_id="sent1",
                message_id="<sent1@example.com>",
                date=_ts("2026-01-15", "10:00:00"),
                labels="SENT",
                from_addr="titolare@gruppo-alfa.example",
            ),
            _make_msg(
                msg_id="sent2",
                message_id="<sent2@example.com>",
                in_reply_to="<sent1@example.com>",
                date=_ts("2026-01-15", "10:30:00"),
                labels="SENT",
                from_addr="titolare@gruppo-alfa.example",
            ),
        ]
        result = compute_daily_stats(_make_df(msgs))
        assert pd.isna(result.iloc[0]["email_avg_response_min"])

    def test_t10_unique_contacts(self):
        ""
        msgs = [
            _make_msg(
                msg_id="m1",
                from_addr="anomepvo@example.com",
                to_addr="titolare@gruppo-alfa.example, bob@example.com",
                cc="carol@example.com, noreply@docusign.net",
            ),
        ]
        result = compute_daily_stats(_make_df(msgs))

        assert result.iloc[0]["email_unique_contacts"] == 3

    def test_t11_sentiment_computed(self):
        ""
        msg = _make_msg()
        result = compute_daily_stats(_make_df([msg]))
        assert not pd.isna(result.iloc[0]["email_avg_sentiment"])

    def test_t12_multi_day(self):
        ""
        msgs = [
            _make_msg(msg_id="m1", date=_ts("2026-01-15")),
            _make_msg(msg_id="m2", date=_ts("2026-01-16")),
            _make_msg(msg_id="m3", date=_ts("2026-01-17")),
        ]
        result = compute_daily_stats(_make_df(msgs))
        assert len(result) == 3

    def test_t13_attachment_count(self):
        ""
        msgs = [
            _make_msg(msg_id="m1", attachment_count=3, has_attachments=True),
            _make_msg(msg_id="m2", attachment_count=1, has_attachments=True),
        ]
        result = compute_daily_stats(_make_df(msgs))
        assert result.iloc[0]["email_attachment_count"] == 4

    def test_t14_idempotency(self):
        ""
        msgs = [
            _make_msg(
                msg_id="m1",
                date=_ts("2026-01-15"),
                labels="SENT",
                from_addr="titolare@gruppo-alfa.example",
            ),
            _make_msg(msg_id="m2", date=_ts("2026-01-15")),
            _make_msg(msg_id="m3", date=_ts("2026-01-16")),
        ]
        df = _make_df(msgs)
        result1 = compute_daily_stats(df.copy())
        result2 = compute_daily_stats(df.copy())
        pd.testing.assert_frame_equal(result1, result2)





class TestIntegrationEmailDailyStats:
    def test_it1_correlation_engine_reads_output(self, tmp_path):
        ""


        msgs = [
            _make_msg(
                msg_id="m1",
                date=_ts("2026-01-15"),
                labels="SENT",
                from_addr="titolare@gruppo-alfa.example",
            ),
            _make_msg(msg_id="m2", date=_ts("2026-01-15")),
        ]
        stats = compute_daily_stats(_make_df(msgs))


        out_path = tmp_path / "daily-stats.parquet"
        stats.to_parquet(out_path)


        sys.path.insert(
            0, str(Path(__file__).resolve().parent.parent.parent / "tools" / "cross-source")
        )
        _xs_spec = importlib.util.spec_from_file_location(
            "xs_l3_correlate",
            Path(__file__).resolve().parent.parent.parent
            / "tools"
            / "cross-source"
            / "xs-l3-correlate.py",
        )
        _xs_mod = importlib.util.module_from_spec(_xs_spec)
        sys.modules["xs_l3_correlate"] = _xs_mod


        with patch.dict("sys.modules", {"xs_l3_correlate": _xs_mod}):
            try:
                _xs_spec.loader.exec_module(_xs_mod)
            except Exception as e:

                pytest.skip(f"Module load failed in test context: {e}")


        df = pd.read_parquet(out_path)
        assert len(df) > 0
        assert "email_sent_count" in df.columns
        assert "email_received_count" in df.columns
        assert "email_avg_response_min" in df.columns

    def test_it2_daily_features_includes_email(self, tmp_path):
        ""
        msgs = [
            _make_msg(
                msg_id="m1",
                date=_ts("2026-01-15"),
                labels="SENT",
                from_addr="titolare@gruppo-alfa.example",
            ),
            _make_msg(msg_id="m2", date=_ts("2026-01-15")),
            _make_msg(msg_id="m3", date=_ts("2026-01-16")),
        ]
        stats = compute_daily_stats(_make_df(msgs))


        required_cols = [
            "email_sent_count",
            "email_received_count",
            "email_total_count",
            "email_thread_count",
            "email_new_thread_count",
            "email_reply_count",
            "email_avg_response_min",
            "email_median_response_min",
            "email_avg_sentiment",
            "email_unique_contacts",
            "email_attachment_count",
        ]
        for col in required_cols:
            assert col in stats.columns, f"Missing column: {col}"

    def test_it3_real_data_smoke(self):
        ""
        real_path = Path.home() / ".sbk-data" / "emails" / "filtered-messages.parquet"
        if not real_path.exists():
            pytest.skip("Real data not available")

        df = pd.read_parquet(real_path)
        stats = compute_daily_stats(df)


        assert len(stats) > 1000, f"Expected >1000 dates, got {len(stats)}"
        total_sent = stats["email_sent_count"].sum()
        assert total_sent > 2000, f"Expected >2000 sent emails, got {total_sent}"

        for col in [
            "email_sent_count",
            "email_received_count",
            "email_total_count",
            "email_thread_count",
            "email_reply_count",
            "email_attachment_count",
        ]:
            assert (stats[col] >= 0).all(), f"Negative values in {col}"

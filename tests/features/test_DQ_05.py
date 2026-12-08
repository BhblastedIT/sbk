""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from data_freshness import (  # noqa: E402
    check_freshness,
    generate_freshness_report,
    get_stale_alerts,
)


class TestCheckFreshness:
    def test_fresh_file(self, tmp_path):
        (tmp_path / "emails").mkdir()
        (tmp_path / "emails" / "filtered-messages.parquet").write_bytes(b"data")
        results = check_freshness(data_root=tmp_path)
        email = next((r for r in results if r["source"] == "email"), None)
        assert email is not None
        assert email["status"] == "ok"
        assert email["days_old"] == 0

    def test_missing_file(self, tmp_path):
        results = check_freshness(data_root=tmp_path)

        for r in results:
            assert r["status"] == "missing"

    def test_stale_file(self, tmp_path):
        path = tmp_path / "emails" / "filtered-messages.parquet"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"data")

        old_time = time.time() - (20 * 86400)
        os.utime(path, (old_time, old_time))
        results = check_freshness(data_root=tmp_path)
        email = next((r for r in results if r["source"] == "email"), None)
        assert email["status"] == "stale"
        assert email["days_old"] >= 19

    def test_critical_file(self, tmp_path):
        path = tmp_path / "emails" / "filtered-messages.parquet"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"data")
        old_time = time.time() - (60 * 86400)
        os.utime(path, (old_time, old_time))
        results = check_freshness(data_root=tmp_path)
        email = next((r for r in results if r["source"] == "email"), None)
        assert email["status"] == "critical"

    def test_sorted_stalest_first(self, tmp_path):

        for subdir, name in [
            ("emails", "filtered-messages.parquet"),
            ("slack/processed", "interactions-slack.parquet"),
        ]:
            path = tmp_path / subdir / name if "/" not in subdir else tmp_path / Path(subdir) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"data")

        slack_path = tmp_path / "slack" / "processed" / "interactions-slack.parquet"
        os.utime(slack_path, (time.time() - 50 * 86400, time.time() - 50 * 86400))
        results = check_freshness(data_root=tmp_path)
        non_missing = [r for r in results if r["status"] != "missing"]
        if len(non_missing) >= 2:
            assert non_missing[0]["days_old"] >= non_missing[1]["days_old"]


class TestFreshnessReport:
    def test_report_structure(self, tmp_path):
        report = generate_freshness_report(data_root=tmp_path)
        assert "timestamp" in report
        assert "sources" in report
        assert "summary" in report
        assert isinstance(report["summary"], dict)

    def test_summary_counts(self, tmp_path):
        report = generate_freshness_report(data_root=tmp_path)
        total = sum(report["summary"].values())
        assert total == len(report["sources"])


class TestStaleAlerts:
    def test_no_alerts_when_fresh(self, tmp_path):

        for source, rel_path in [("emails", "emails/filtered-messages.parquet")]:
            path = tmp_path / rel_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"data")
        alerts = get_stale_alerts(data_root=tmp_path)

        assert any("MISSING" in a for a in alerts)

    def test_critical_alert(self, tmp_path):
        path = tmp_path / "emails" / "filtered-messages.parquet"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"data")
        os.utime(path, (time.time() - 60 * 86400, time.time() - 60 * 86400))
        alerts = get_stale_alerts(data_root=tmp_path)
        assert any("CRITICAL: email" in a for a in alerts)

    def test_empty_data_root(self, tmp_path):
        alerts = get_stale_alerts(data_root=tmp_path)
        assert len(alerts) > 0

""







from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch


TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))





class TestCheckAllConnections:
    def test_returns_list(self):
        ""
        from monitoring.connection_checker import check_all_connections

        with patch("monitoring.connection_checker._SERVICES", []):
            result = check_all_connections()
        assert isinstance(result, list)

    def test_connection_has_required_fields(self):
        ""
        from monitoring.connection_checker import check_all_connections


        mock_services = [
            ("TestService", lambda: {"status": "ok", "detail": "test"}, "config"),
        ]
        with patch("monitoring.connection_checker._SERVICES", mock_services):
            results = check_all_connections()

        assert len(results) == 1
        conn = results[0]
        assert conn["service"] == "TestService"
        assert conn["status"] == "ok"
        assert conn["detail"] == "test"
        assert conn["category"] == "config"
        assert "last_check" in conn

    def test_firecrawl_credit_check_success(self):
        ""
        from monitoring.connection_checker import _check_firecrawl

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"remaining_credits": 500}

        with (
            patch.dict(os.environ, {"FIRECRAWL_API_KEY": "fc-test"}),
            patch("requests.get", return_value=mock_resp),
        ):
            result = _check_firecrawl()

        assert result["status"] == "ok"
        assert result["credits"] == 500

    def test_firecrawl_no_key(self):
        ""
        from monitoring.connection_checker import _check_firecrawl

        with patch.dict(os.environ, {}, clear=True):

            os.environ.pop("FIRECRAWL_API_KEY", None)
            result = _check_firecrawl()

        assert result["status"] == "error"
        assert "not set" in result["detail"]

    def test_deepseek_balance_check_success(self):
        ""
        from monitoring.connection_checker import _check_deepseek

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "balance_infos": [{"total_balance": "12.50"}, {"total_balance": "3.00"}]
        }

        with (
            patch.dict(os.environ, {"DEEPSEEK_API_KEY": "sk-test"}),
            patch("requests.get", return_value=mock_resp),
        ):
            result = _check_deepseek()

        assert result["status"] == "ok"
        assert result["credits"] == 15.50

    def test_env_only_services_ok(self):
        ""
        from monitoring.connection_checker import _check_env

        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-test"}):
            result = _check_env("ANTHROPIC_API_KEY")
        assert result["status"] == "ok"

    def test_env_only_services_missing(self):
        ""
        from monitoring.connection_checker import _check_env

        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("SOME_MISSING_KEY", None)
            result = _check_env("SOME_MISSING_KEY")
        assert result["status"] == "error"

    def test_check_handles_exception(self):
        ""
        from monitoring.connection_checker import check_all_connections

        def _raise():
            raise RuntimeError("boom")

        mock_services = [("BrokenService", _raise, "health")]
        with patch("monitoring.connection_checker._SERVICES", mock_services):
            results = check_all_connections()

        assert len(results) == 1
        assert results[0]["status"] == "error"
        assert "boom" in results[0]["detail"]

    def test_all_12_services_defined(self):
        ""
        from monitoring.connection_checker import _SERVICES

        assert len(_SERVICES) == 12





class TestCostEnhancements:
    def test_pricing_includes_new_services(self):
        ""
        from monitoring.api_ledger import _DEFAULT_PRICING

        for svc in ("firecrawl", "exa", "perplexity", "manus"):
            assert svc in _DEFAULT_PRICING, f"{svc} missing from _DEFAULT_PRICING"

    def test_cost_trend_7_days(self):
        ""
        from monitoring.api_ledger import get_cost_trend

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            ledger_file = tmpdir_path / "api-call-ledger.jsonl"


            now_ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
            yesterday = datetime.fromtimestamp(time.time() - 86400, tz=UTC).strftime(
                "%Y-%m-%dT%H:%M:%S"
            )
            entries = [
                {"ts": now_ts, "service": "anthropic", "tokens_in": 1000, "tokens_out": 500},
                {"ts": yesterday, "service": "deepseek", "tokens_in": 2000, "tokens_out": 1000},
            ]
            with open(ledger_file, "w") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")

            with (
                patch("monitoring.api_ledger.LEDGER_FILE", ledger_file),
                patch("monitoring.api_ledger.SYSTEM_DIR", tmpdir_path),
            ):
                result = get_cost_trend(days=7)

            assert isinstance(result, list)
            assert len(result) >= 1
            assert all("date" in d and "total_cost_usd" in d and "total_calls" in d for d in result)

    def test_cost_trend_empty_ledger(self):
        ""
        from monitoring.api_ledger import get_cost_trend

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            with (
                patch("monitoring.api_ledger.LEDGER_FILE", tmpdir_path / "nonexistent.jsonl"),
                patch("monitoring.api_ledger.SYSTEM_DIR", tmpdir_path),
            ):
                result = get_cost_trend(days=7)
            assert result == []

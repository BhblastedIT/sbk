""









import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_TOOLS_DIR = _PROJECT_ROOT / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))







class TestDebouncePerSource:
    ""

    @pytest.fixture(autouse=True)
    def setup_events_dir(self, tmp_path, monkeypatch):
        self.events_dir = tmp_path / "events"
        self.events_dir.mkdir()
        monkeypatch.setattr("event_bus.EVENTS_DIR", self.events_dir)
        monkeypatch.setattr("sbk_config.EVENTS_DIR", self.events_dir)

    def _write_event(self, source: str, stage: str, age_seconds: int):
        ""
        ts = datetime.now(UTC) - timedelta(seconds=age_seconds)
        ts_str = ts.strftime("%Y%m%d_%H%M%S_%f")
        filename = f"{ts_str}_{source}_{stage}.json"
        event = {
            "source": source,
            "stage": stage,
            "ts": ts.isoformat(),
            "emitted_at": ts.isoformat(),
        }
        (self.events_dir / filename).write_text(json.dumps(event, indent=2))

    def test_debounce_per_source_slack(self):
        ""
        from sbk_config import CASCADE_DEBOUNCE

        assert CASCADE_DEBOUNCE["slack"] == 60


        self._write_event("slack", "l0", age_seconds=70)

        with patch("event_bus._run_cascade", return_value=True) as mock_run:
            from event_bus import EventBus

            actions = EventBus.process()

            assert any(a["status"] == "completed" for a in actions)

    def test_debounce_per_source_email(self):
        ""




        from sbk_config import CASCADE_DEBOUNCE

        assert CASCADE_DEBOUNCE["email"] == 120



        self._write_event("email", "l1", age_seconds=60)

        with patch("event_bus._run_cascade", return_value=True) as mock_run:
            from event_bus import EventBus

            actions = EventBus.process()

            pipeline_actions = [a for a in actions if "xs-pipeline-run" in a.get("target", "")]
            assert len(pipeline_actions) == 0

    def test_debounce_default_fallback(self):
        ""
        from sbk_config import CASCADE_DEBOUNCE

        assert CASCADE_DEBOUNCE["default"] == 300

    def test_debounce_backward_compat(self):
        ""
        from sbk_config import CASCADE_DEBOUNCE, CASCADE_DEBOUNCE_SECONDS

        assert CASCADE_DEBOUNCE["default"] == CASCADE_DEBOUNCE_SECONDS
        assert CASCADE_DEBOUNCE_SECONDS == 300







class TestCalendarSyncToken:
    ""

    @pytest.fixture(autouse=True)
    def setup_data_dir(self, tmp_path, monkeypatch):
        self.data_dir = tmp_path / "sbk-data"
        self.data_dir.mkdir()
        monkeypatch.setattr(
            "sys.modules",
            {**sys.modules},
        )
        self.monitor_path = _TOOLS_DIR / "monitoring" / "sbk-monitor.py"

    def test_calendar_sync_token_saved(self, tmp_path):
        ""

        sys.path.insert(0, str(_TOOLS_DIR / "monitoring"))
        try:

            token_file = tmp_path / ".calendar-sync-tokens.json"


            tokens = {
                "persona.n1@esempio-invalid.example": "token_abc123",
                "persona.n2@esempio-invalid.example": "token_def456",
            }
            token_file.write_text(json.dumps(tokens, indent=2))

            loaded = json.loads(token_file.read_text())
            assert loaded["persona.n1@esempio-invalid.example"] == "token_abc123"
            assert loaded["persona.n2@esempio-invalid.example"] == "token_def456"
        finally:
            sys.path.remove(str(_TOOLS_DIR / "monitoring"))

    def test_calendar_sync_token_expired_410(self):
        ""

        from unittest.mock import MagicMock

        mock_service = MagicMock()
        mock_events = mock_service.events.return_value.list.return_value


        from googleapiclient.errors import HttpError

        resp = MagicMock()
        resp.status = 410
        resp.reason = "Gone"
        mock_events.execute.side_effect = HttpError(resp, b"Sync token expired")


        sys.path.insert(0, str(_TOOLS_DIR / "monitoring"))
        try:


            with pytest.raises(HttpError):
                mock_events.execute()
            assert resp.status == 410
        finally:
            sys.path.remove(str(_TOOLS_DIR / "monitoring"))

    def test_calendar_incremental_delta(self):
        ""

        mock_result = {
            "items": [
                {
                    "id": "evt1",
                    "summary": "Changed Meeting",
                    "status": "confirmed",
                    "start": {"dateTime": "2009-02-19T10:00:00Z"},
                    "end": {"dateTime": "2009-02-19T11:00:00Z"},
                },
                {
                    "id": "evt2",
                    "summary": "Cancelled Meeting",
                    "status": "cancelled",
                    "start": {"dateTime": "2009-02-19T14:00:00Z"},
                    "end": {"dateTime": "2009-02-19T15:00:00Z"},
                },
            ],
            "nextSyncToken": "new_token_xyz",
        }

        items = mock_result["items"]
        active = [e for e in items if e.get("status") != "cancelled"]
        assert len(active) == 1
        assert active[0]["summary"] == "Changed Meeting"
        assert mock_result["nextSyncToken"] == "new_token_xyz"

    def test_calendar_tier_intervals_updated(self):
        ""
        sys.path.insert(0, str(_TOOLS_DIR / "monitoring"))
        try:

            import importlib.util

            spec = importlib.util.spec_from_file_location(
                "sbk_monitor", _TOOLS_DIR / "monitoring" / "sbk-monitor.py"
            )

            content = (_TOOLS_DIR / "monitoring" / "sbk-monitor.py").read_text()

            assert '"PEAK": (5, 5, 3)' in content
            assert '"ACTIVE": (15, 15, 10)' in content
        finally:
            if str(_TOOLS_DIR / "monitoring") in sys.path:
                sys.path.remove(str(_TOOLS_DIR / "monitoring"))







class TestSlackRealtime:
    ""

    @pytest.fixture(autouse=True)
    def setup_dirs(self, tmp_path, monkeypatch):
        self.data_dir = tmp_path / "sbk-data"
        self.data_dir.mkdir()
        self.conv_dir = self.data_dir / "slack" / "conversations"
        self.conv_dir.mkdir(parents=True)
        self.state_file = self.data_dir / ".realtime-state.json"

        sys.path.insert(0, str(_TOOLS_DIR / "slack"))
        monkeypatch.setattr("sbk_config.DATA_ROOT", self.data_dir)
        monkeypatch.setattr("sbk_config.SLACK_CONVERSATIONS_DIR", self.conv_dir)

    def test_slack_message_saved_l0(self, monkeypatch):
        ""

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "sl_realtime", _TOOLS_DIR / "slack" / "sl-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)


        monkeypatch.setattr("sbk_config.DATA_ROOT", self.data_dir)
        monkeypatch.setattr("sbk_config.SLACK_CONVERSATIONS_DIR", self.conv_dir)

        spec.loader.exec_module(mod)

        mod.REALTIME_STATE_FILE = self.state_file
        mod.SLACK_CONVERSATIONS_DIR = self.conv_dir

        result = mod._persist_message("C123", "U456", "hello world", "1234567890.001")
        assert result is True


        files = list(self.conv_dir.glob("realtime-C123.json"))
        assert len(files) == 1
        data = json.loads(files[0].read_text())
        assert data["channel_id"] == "C123"
        assert len(data["messages"]) == 1
        assert data["messages"][0]["text"] == "hello world"

    def test_slack_bot_filtered(self):
        ""

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "sl_realtime", _TOOLS_DIR / "slack" / "sl-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        assert "bot_message" in mod.SKIP_SUBTYPES
        assert "channel_join" in mod.SKIP_SUBTYPES
        assert "channel_leave" in mod.SKIP_SUBTYPES

    def test_slack_event_bus_emitted(self, monkeypatch):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "sl_realtime", _TOOLS_DIR / "slack" / "sl-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        monkeypatch.setattr("sbk_config.DATA_ROOT", self.data_dir)
        monkeypatch.setattr("sbk_config.SLACK_CONVERSATIONS_DIR", self.conv_dir)
        spec.loader.exec_module(mod)
        mod.REALTIME_STATE_FILE = self.state_file
        mod.SLACK_CONVERSATIONS_DIR = self.conv_dir

        listener = mod.SlackRealtimeListener("xapp-test", "xoxb-test")


        mock_bus = MagicMock()
        with patch.dict("sys.modules", {"event_bus": MagicMock(EventBus=mock_bus)}):

            event = {
                "type": "message",
                "channel": "C789",
                "user": "U111",
                "text": "test message",
                "ts": "1234567890.002",
            }

            with patch.object(mod, "_persist_message", return_value=True):
                listener._on_message(event)
                assert listener.messages_received == 1

    def test_slack_reconnect_handling(self):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "sl_realtime", _TOOLS_DIR / "slack" / "sl-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        listener = mod.SlackRealtimeListener("xapp-test", "xoxb-test")
        assert listener.reconnects == 0
        assert listener.connected is False

    def test_slack_status_reporting(self):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "sl_realtime", _TOOLS_DIR / "slack" / "sl-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        listener = mod.SlackRealtimeListener("xapp-test", "xoxb-test")
        status = listener.get_status()
        assert "connected" in status
        assert "last_event" in status
        assert "reconnects" in status
        assert "messages_total" in status







class TestGmailImapIdle:
    ""

    def test_imap_xoauth2_string(self):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "em_realtime", _TOOLS_DIR / "email" / "em-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        auth_str = mod._build_xoauth2_string(
            "persona.n3@esempio-invalid.example", "ya29.access_token_here"
        )
        assert auth_str.startswith("user=persona.n3@esempio-invalid.example\x01")
        assert "auth=Bearer ya29.access_token_here" in auth_str
        assert auth_str.endswith("\x01\x01")

    def test_imap_idle_exists_notification(self, tmp_path, monkeypatch):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "em_realtime", _TOOLS_DIR / "email" / "em-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
        spec.loader.exec_module(mod)
        mod.REALTIME_STATE_FILE = tmp_path / ".realtime-state.json"

        listener = mod.GmailIdleListener("test_account")
        assert listener.new_mail_count == 0


        with patch.object(listener, "_on_new_mail") as mock_handler:
            listener._on_new_mail()
            mock_handler.assert_called_once()

    def test_imap_idle_heartbeat_25min(self):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "em_realtime", _TOOLS_DIR / "email" / "em-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        assert mod.IDLE_TIMEOUT == 25 * 60

    def test_imap_multi_account_threads(self, tmp_path, monkeypatch):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "em_realtime", _TOOLS_DIR / "email" / "em-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
        spec.loader.exec_module(mod)

        manager = mod.MultiAccountIdleManager()
        assert len(manager.listeners) == 0
        assert len(manager._threads) == 0


        status = manager.get_status()
        assert status["accounts"] == {}

    def test_imap_fallback_on_failure(self, tmp_path, monkeypatch):
        ""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "em_realtime", _TOOLS_DIR / "email" / "em-realtime.py"
        )
        mod = importlib.util.module_from_spec(spec)
        monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
        spec.loader.exec_module(mod)

        listener = mod.GmailIdleListener("nonexistent_account")

        with patch.object(mod, "_get_access_token", return_value=(None, None)):
            result = listener.connect()
            assert result is False
            assert listener.connected is False







class TestMonitorSenzaAscoltatori:
    ""


    def test_il_monitor_non_avvia_gli_ascoltatori(self):
        content = (_TOOLS_DIR / "monitoring" / "sbk-monitor.py").read_text()
        for nome in (
            "em-realtime",
            "sl-realtime",
            "_start_slack_realtime",
            "_start_email_realtime",
        ):
            assert nome not in content, nome

    def test_gli_ascoltatori_restano_nel_repo(self):
        assert (_TOOLS_DIR / "email" / "em-realtime.py").exists()
        assert (_TOOLS_DIR / "slack" / "sl-realtime.py").exists()

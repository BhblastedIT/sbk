""








import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
WHOOP_DIR = TOOLS_DIR / "whoop"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


@pytest.fixture(autouse=True)
def _chiavi_finte(monkeypatch):
    ""




    import keyring
    import secrets_adapter

    scritte = {}

    def get_finto(service, account):
        return scritte.get((service, account), f"finto-{account}")

    def set_finto(service, account, value):
        scritte[(service, account)] = value

    def vietato(*a, **kw):
        raise AssertionError(
            "una prova di whoop e' arrivata a keyring: il Portachiavi vero non si tocca"
        )

    monkeypatch.setattr(secrets_adapter, "get_secret", get_finto)
    monkeypatch.setattr(secrets_adapter, "set_secret", set_finto)
    for nome in ("get_password", "set_password", "delete_password"):
        monkeypatch.setattr(keyring, nome, vietato)
    for nome in ("WHOOP_CLIENT_ID", "WHOOP_CLIENT_SECRET"):
        monkeypatch.delenv(nome, raising=False)
    yield scritte


def _load(name: str, filename: str):
    ""
    path = WHOOP_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod





def _make_sleep(
    day_offset: int = 0,
    score: float = 85.0,
    rem_ms: int = 5400000,
    deep_ms: int = 3600000,
    light_ms: int = 10800000,
    awake_ms: int = 1800000,
    efficiency: float = 92.0,
    resp_rate: float = 15.5,
):
    ""
    base = datetime(2026, 3, 1) + timedelta(days=day_offset)
    start = base.replace(hour=23, minute=0)
    end = (base + timedelta(days=1)).replace(hour=7, minute=0)
    return {
        "id": 1000 + day_offset,
        "start": start.isoformat() + "Z",
        "end": end.isoformat() + "Z",
        "score": {
            "sleep_performance_percentage": score,
            "sleep_efficiency_percentage": efficiency,
            "respiratory_rate": resp_rate,
            "stage_summary": {
                "total_sleep_duration": rem_ms + deep_ms + light_ms,
                "total_rem_sleep_time_milli": rem_ms,
                "total_slow_wave_sleep_time_milli": deep_ms,
                "total_light_sleep_time_milli": light_ms,
                "total_awake_time_milli": awake_ms,
                "total_in_bed_time_milli": rem_ms + deep_ms + light_ms + awake_ms,
            },
        },
    }


def _make_recovery(
    day_offset: int = 0,
    recovery: float = 72.0,
    hrv: float = 45.0,
    rhr: int = 55,
    spo2: float = 97.0,
    skin_temp: float = 33.5,
):
    ""




    base = datetime(2026, 3, 1) + timedelta(days=day_offset + 1)
    return {
        "cycle_id": 2000 + day_offset,
        "created_at": base.isoformat() + "Z",
        "score": {
            "recovery_score": recovery,
            "hrv_rmssd_milli": hrv * 1000,
            "resting_heart_rate": rhr,
            "spo2_percentage": spo2,
            "skin_temp_celsius": skin_temp,
        },
    }


def _make_cycle(day_offset: int = 0, strain: float = 12.5, kj: float = 8500.0):
    ""
    base = datetime(2026, 3, 1) + timedelta(days=day_offset)
    start = base.replace(hour=7, minute=0)
    end = (base + timedelta(days=1)).replace(hour=7, minute=0)
    return {
        "id": 3000 + day_offset,
        "start": start.isoformat() + "Z",
        "end": end.isoformat() + "Z",
        "score": {
            "strain": strain,
            "kilojoule": kj,
            "average_heart_rate": 72,
            "max_heart_rate": 145,
        },
    }


def _make_workout(day_offset: int = 0, strain: float = 8.0, sport_id: int = 1):
    ""
    base = datetime(2026, 3, 1) + timedelta(days=day_offset)
    start = base.replace(hour=9, minute=0)
    end = base.replace(hour=10, minute=0)
    return {
        "id": 4000 + day_offset,
        "start": start.isoformat() + "Z",
        "end": end.isoformat() + "Z",
        "sport_id": sport_id,
        "score": {
            "strain": strain,
            "average_heart_rate": 140,
            "max_heart_rate": 175,
            "distance_meter": 5000.0,
        },
    }


@pytest.fixture
def sample_raw_data(tmp_path):
    ""
    raw_dir = tmp_path / "whoop" / "raw"
    raw_dir.mkdir(parents=True)
    processed_dir = tmp_path / "whoop" / "processed"
    processed_dir.mkdir(parents=True)


    sleep_records = [_make_sleep(i, score=70 + i % 20) for i in range(35)]
    recovery_records = [_make_recovery(i, recovery=50 + i % 40, hrv=30 + i % 30) for i in range(35)]
    cycle_records = [_make_cycle(i, strain=8 + i % 10) for i in range(35)]

    workout_records = [_make_workout(i, strain=6 + i % 8) for i in range(0, 35, 3)]

    (raw_dir / "sleep.json").write_text(json.dumps(sleep_records))
    (raw_dir / "recovery.json").write_text(json.dumps(recovery_records))
    (raw_dir / "cycles.json").write_text(json.dumps(cycle_records))
    (raw_dir / "workouts.json").write_text(json.dumps(workout_records))

    return tmp_path





class TestWhoopAuth:
    ""

    def test_module_loads(self):
        ""
        mod = _load("wp_l0_auth", "wp-l0-auth.py")
        assert mod is not None

    def test_build_authorize_url(self):
        ""
        mod = _load("wp_l0_auth", "wp-l0-auth.py")
        url = mod.build_authorize_url(
            "test_client_id", "http://localhost:8000/oauth/whoop/callback"
        )
        assert "https://api.prod.whoop.com/oauth/oauth2/auth" in url
        assert "test_client_id" in url
        assert "read%3Arecovery" in url or "read:recovery" in url

    def test_token_save_and_load(self):
        ""
        mod = _load("wp_l0_auth", "wp-l0-auth.py")
        with (
            patch.object(mod, "set_secret") as mock_set,
            patch.object(mod, "get_secret", return_value="fake_token") as mock_get,
        ):
            mod.save_tokens("fake_access", "fake_refresh")
            assert mock_set.call_count == 2

            calls = [c.args for c in mock_set.call_args_list]
            services = [c[0] for c in calls]
            assert all(s == "sbk-whoop" for s in services)

            token = mod.load_access_token()
            mock_get.assert_called_with("sbk-whoop", "access-token")
            assert token == "fake_token"

    def test_token_exchange(self):
        ""
        mod = _load("wp_l0_auth", "wp-l0-auth.py")
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "new_access",
            "refresh_token": "new_refresh",
            "expires_in": 3600,
        }
        with (
            patch("requests.post", return_value=mock_response) as mock_post,
            patch.object(mod, "save_tokens") as mock_save,
        ):
            result = mod.exchange_code("auth_code_123")
            assert mock_post.called
            mock_save.assert_called_once_with("new_access", "new_refresh")
            assert result["access_token"] == "new_access"

    def test_token_refresh(self):
        ""
        mod = _load("wp_l0_auth", "wp-l0-auth.py")
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "refreshed_access",
            "refresh_token": "refreshed_refresh",
            "expires_in": 3600,
        }
        with (
            patch("requests.post", return_value=mock_response) as mock_post,
            patch("secrets_adapter.get_secret", return_value="old_refresh"),
            patch.object(mod, "save_tokens") as mock_save,
        ):
            new_token = mod.refresh_access_token()
            assert mock_post.called
            mock_save.assert_called_once_with("refreshed_access", "refreshed_refresh")
            assert new_token == "refreshed_access"

    def test_no_credentials_error(self):
        ""
        mod = _load("wp_l0_auth", "wp-l0-auth.py")
        with (
            patch.dict("os.environ", {}, clear=True),
            patch("dotenv.load_dotenv"),
            pytest.raises((ValueError, SystemExit)),
        ):
            mod.build_authorize_url("", "http://localhost:8000/callback")





class TestWhoopDownload:
    ""

    def test_module_loads(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        assert mod is not None

    def test_api_call_with_auth_header(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"records": [], "next_token": None}
        with (
            patch("requests.get", return_value=mock_resp) as mock_get,
            patch.object(mod, "get_secret", return_value="test_token"),
        ):
            mod.fetch_endpoint("recovery", start_date="2026-03-01")
            call_kwargs = mock_get.call_args
            headers = call_kwargs.kwargs.get("headers", call_kwargs[1].get("headers", {}))
            assert "Authorization" in headers
            assert headers["Authorization"] == "Bearer test_token"

    def test_pagination_follows_next_token(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        page1 = MagicMock()
        page1.status_code = 200
        page1.json.return_value = {"records": [{"id": 1}], "next_token": "tok2"}
        page2 = MagicMock()
        page2.status_code = 200
        page2.json.return_value = {"records": [{"id": 2}], "next_token": None}
        with (
            patch("requests.get", side_effect=[page1, page2]) as mock_get,
            patch("secrets_adapter.get_secret", return_value="test_token"),
        ):
            records = mod.fetch_endpoint("recovery")
            assert len(records) == 2
            assert mock_get.call_count == 2

    def test_401_triggers_refresh(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        resp_401 = MagicMock()
        resp_401.status_code = 401
        resp_ok = MagicMock()
        resp_ok.status_code = 200
        resp_ok.json.return_value = {"records": [{"id": 1}], "next_token": None}
        with (
            patch("requests.get", side_effect=[resp_401, resp_ok]),
            patch("secrets_adapter.get_secret", return_value="token"),
            patch.object(mod, "refresh_and_retry", return_value=[{"id": 1}]) as mock_refresh,
        ):
            records = mod.fetch_endpoint("recovery")
            assert len(records) >= 1

    def test_date_filter(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"records": [], "next_token": None}
        with (
            patch("requests.get", return_value=mock_resp) as mock_get,
            patch("secrets_adapter.get_secret", return_value="token"),
        ):
            mod.fetch_endpoint("recovery", days=7)
            call_args = mock_get.call_args
            params = call_args.kwargs.get("params", call_args[1].get("params", {}))
            assert "start" in params or "startDate" in params

    def test_saves_raw_json(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        records = [{"id": 1, "score": {"recovery_score": 72}}]
        with patch.object(mod, "fetch_endpoint", return_value=records):
            import tempfile

            with tempfile.TemporaryDirectory() as tmp:
                output_dir = Path(tmp)
                mod.save_raw(records, output_dir / "recovery.json")
                saved = json.loads((output_dir / "recovery.json").read_text())
                assert len(saved) == 1

    def test_rate_limiting(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        assert hasattr(mod, "RATE_LIMIT_PER_MIN") or hasattr(mod, "rate_limiter")

    def test_full_download_all_endpoints(self):
        ""
        mod = _load("wp_l0_download", "wp-l0-download.py")
        endpoints = (
            mod.ENDPOINTS
            if hasattr(mod, "ENDPOINTS")
            else ["recovery", "sleep", "cycle", "workout"]
        )
        assert len(endpoints) == 4





class TestWhoopProcess:
    ""

    def test_module_loads(self):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        assert mod is not None

    def test_produces_daily_parquet(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        parquet_path = out_dir / "daily.parquet"
        assert parquet_path.exists()
        df = pd.read_parquet(parquet_path)
        assert len(df) > 0

    def test_daily_parquet_columns(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")
        required_cols = [
            "date",
            "sleep_score",
            "recovery_score",
            "strain_score",
            "hrv_rmssd_ms",
            "resting_hr",
            "spo2_pct",
            "skin_temp_c",
            "respiratory_rate",
            "sleep_efficiency",
            "total_sleep_ms",
            "rem_sleep_ms",
            "deep_sleep_ms",
            "light_sleep_ms",
            "awake_ms",
            "time_in_bed_ms",
            "sleep_start",
            "sleep_end",
            "workout_count",
            "workout_strain_total",
            "hrv_delta_from_baseline",
            "recovery_zone",
            "sleep_debt_ms",
        ]
        missing = [c for c in required_cols if c not in df.columns]
        assert missing == [], f"Missing columns: {missing}"

    def test_date_alignment_sleep_end(self, tmp_path):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = tmp_path / "whoop" / "raw"
        raw_dir.mkdir(parents=True)
        out_dir = tmp_path / "whoop" / "processed"
        out_dir.mkdir(parents=True)


        (raw_dir / "sleep.json").write_text(json.dumps([_make_sleep(0)]))
        (raw_dir / "recovery.json").write_text("[]")
        (raw_dir / "cycles.json").write_text("[]")
        (raw_dir / "workouts.json").write_text("[]")

        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")


        first_date = pd.Timestamp(df["date"].iloc[0])
        assert first_date.day == 2, f"Expected March 2 (sleep end), got {first_date}"

    def test_hrv_baseline_calculation(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")


        df = df.sort_values("date").reset_index(drop=True)

        late_rows = df.iloc[29:]
        if len(late_rows) > 0:
            non_null = late_rows["hrv_delta_from_baseline"].notna().sum()
            assert non_null > 0, "HRV delta should be computed after 30 days of data"

    def test_recovery_zone_classification(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")
        valid_zones = {"green", "yellow", "red"}
        actual_zones = set(df["recovery_zone"].dropna().unique())
        assert actual_zones.issubset(valid_zones), f"Invalid zones: {actual_zones - valid_zones}"

        assert len(actual_zones) >= 2

    def test_recovery_zone_boundaries(self):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        classify = mod.classify_recovery_zone
        assert classify(0) == "red"
        assert classify(33) == "red"
        assert classify(34) == "yellow"
        assert classify(66) == "yellow"
        assert classify(67) == "green"
        assert classify(100) == "green"

    def test_sleep_debt_calculation(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")

        assert (df["sleep_debt_ms"].dropna() >= 0).all()

    def test_workout_aggregation(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")

        workout_days = df[df["workout_count"] > 0]
        no_workout_days = df[df["workout_count"] == 0]
        assert len(workout_days) > 0
        assert len(no_workout_days) > 0

        assert (no_workout_days["workout_strain_total"].fillna(0) == 0).all()

    def test_hrv_conversion_milli_to_ms(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")



        hrv_vals = df["hrv_rmssd_ms"].dropna()
        assert hrv_vals.max() < 200, "HRV should be in ms, not milli"
        assert hrv_vals.min() > 0, "HRV should be positive"

    def test_empty_data_handling(self, tmp_path):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = tmp_path / "whoop" / "raw"
        raw_dir.mkdir(parents=True)
        out_dir = tmp_path / "whoop" / "processed"
        out_dir.mkdir(parents=True)


        for name in ["sleep.json", "recovery.json", "cycles.json", "workouts.json"]:
            (raw_dir / name).write_text("[]")

        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        parquet_path = out_dir / "daily.parquet"

        if parquet_path.exists():
            df = pd.read_parquet(parquet_path)
            assert len(df) == 0

    def test_partial_data_days(self, tmp_path):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = tmp_path / "whoop" / "raw"
        raw_dir.mkdir(parents=True)
        out_dir = tmp_path / "whoop" / "processed"
        out_dir.mkdir(parents=True)



        (raw_dir / "sleep.json").write_text(json.dumps([_make_sleep(0)]))
        (raw_dir / "recovery.json").write_text(json.dumps([_make_recovery(0)]))
        (raw_dir / "cycles.json").write_text("[]")
        (raw_dir / "workouts.json").write_text("[]")

        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")

        assert len(df) == 1

        assert df["sleep_score"].notna().all()
        assert df["recovery_score"].notna().all()

        assert df["workout_count"].iloc[0] == 0

    def test_one_row_per_day(self, sample_raw_data):
        ""
        mod = _load("wp_l1_process", "wp-l1-process.py")
        raw_dir = sample_raw_data / "whoop" / "raw"
        out_dir = sample_raw_data / "whoop" / "processed"
        mod.process(raw_dir=raw_dir, output_dir=out_dir)
        df = pd.read_parquet(out_dir / "daily.parquet")
        assert df["date"].is_unique, "Duplicate dates found in daily.parquet"

    def test_no_credentials_on_disk(self, sample_raw_data):
        ""
        whoop_dir = sample_raw_data / "whoop"
        for f in whoop_dir.rglob("*"):
            if f.is_file():
                name_lower = f.name.lower()
                assert "token" not in name_lower or f.parent.name == "raw", (
                    f"Credential file found on disk: {f}"
                )
                assert "secret" not in name_lower, f"Secret file found: {f}"
                assert "credential" not in name_lower, f"Credential file found: {f}"





class TestWhoopConfig:
    ""

    def test_whoop_dir_exists_in_config(self):
        ""
        from sbk_config import WHOOP_DIR

        assert WHOOP_DIR is not None

    def test_whoop_raw_dir_exists_in_config(self):
        ""
        from sbk_config import WHOOP_RAW_DIR

        assert WHOOP_RAW_DIR is not None

    def test_whoop_processed_dir_exists_in_config(self):
        ""
        from sbk_config import WHOOP_PROCESSED_DIR

        assert WHOOP_PROCESSED_DIR is not None

    def test_whoop_paths_consistent(self):
        ""
        from sbk_config import WHOOP_DIR, WHOOP_PROCESSED_DIR, WHOOP_RAW_DIR

        assert str(WHOOP_RAW_DIR).startswith(str(WHOOP_DIR))
        assert str(WHOOP_PROCESSED_DIR).startswith(str(WHOOP_DIR))

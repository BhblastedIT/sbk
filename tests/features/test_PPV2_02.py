""






from __future__ import annotations

import datetime
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest




def _make_event(
    event_id: str,
    summary: str,
    start: str,
    end: str,
    attendee_count: int = 2,
    calendar_name: str = "test",
) -> dict:
    ""
    return {
        "id": event_id,
        "summary": summary,
        "start_datetime": start,
        "end_datetime": end,
        "start_timezone": "",
        "location": "",
        "description": "",
        "organizer_email": "test@example.com",
        "attendees": "",
        "attendee_count": attendee_count,
        "status": "confirmed",
        "calendar_name": calendar_name,
    }


def _write_events(tmpdir: Path, account: str, events: list[dict]) -> None:
    ""
    acct_dir = tmpdir / account
    acct_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(events)
    df.to_parquet(acct_dir / "events.parquet", index=False)


@pytest.fixture
def sample_events():
    ""
    return [
        _make_event(
            "e1", "Morning sync", "2003-06-05T09:00:00+02:00", "2003-06-05T09:30:00+02:00", 3
        ),
        _make_event(
            "e2", "Sprint planning", "2003-06-05T09:40:00+02:00", "2003-06-05T10:40:00+02:00", 5
        ),
        _make_event(
            "e3", "1:1 with PM", "2003-06-05T11:00:00+02:00", "2003-06-05T11:30:00+02:00", 2
        ),
        _make_event(
            "e4", "Lunch meeting", "2003-06-05T12:30:00+02:00", "2003-06-05T13:30:00+02:00", 0
        ),
        _make_event(
            "e5", "Team retro", "2003-06-05T14:00:00+02:00", "2003-06-05T15:00:00+02:00", 8
        ),
    ]


@pytest.fixture
def cal_module():
    ""
    import importlib.util
    import sys

    tools_dir = str(Path(__file__).resolve().parent.parent.parent / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)

    script_path = (
        Path(__file__).resolve().parent.parent.parent
        / "tools"
        / "calendar"
        / "ca-l2-daily-stats.py"
    )
    spec = importlib.util.spec_from_file_location("ca_l2_daily_stats", str(script_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod





class TestDedup:
    ""

    def test_dedup_removes_duplicates_across_accounts(self, cal_module, sample_events):
        ""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            for acct in ["aziendauno", "aziendadue", "privato-gmail", "calendariofinto"]:
                _write_events(tmpdir, acct, sample_events)


            extra = [
                _make_event(
                    "extra1",
                    "Aziendauno call",
                    "2003-06-05T16:00:00+02:00",
                    "2003-06-05T17:00:00+02:00",
                )
            ]
            _write_events(tmpdir, "aziendauno", sample_events[:2] + extra)

            all_events = cal_module.load_all_events(tmpdir)
            deduped = cal_module.dedup_events(all_events)


            assert len(deduped) == 6


class TestAllDayExclusion:
    ""

    def test_all_day_events_excluded(self, cal_module):
        ""
        events = [
            _make_event("e1", "Meeting", "2003-06-05T09:00:00+02:00", "2003-06-05T10:00:00+02:00"),
            _make_event("e2", "Travel day", "2003-06-05", "2003-06-06"),
            _make_event("e3", "Conference", "2003-06-06", "2003-06-08"),
        ]
        df = pd.DataFrame(events)
        result = cal_module.parse_event_datetimes(df)
        assert len(result) == 1
        assert result.iloc[0]["id"] == "e1"


class TestDuration:
    ""

    def test_duration_60min(self, cal_module):
        ""
        events = [
            _make_event("e1", "Meeting", "2003-06-05T09:00:00+02:00", "2003-06-05T10:00:00+02:00"),
        ]
        df = pd.DataFrame(events)
        parsed = cal_module.parse_event_datetimes(df)
        result = cal_module.compute_duration(parsed, 720)
        assert result.iloc[0]["_duration_min"] == pytest.approx(60.0)


class TestDurationCap:
    ""

    def test_duration_capped_at_max(self, cal_module):
        ""
        events = [
            _make_event(
                "e1", "5-day block", "2003-06-05T09:00:00+02:00", "2003-06-10T09:00:00+02:00"
            ),
        ]
        df = pd.DataFrame(events)
        parsed = cal_module.parse_event_datetimes(df)
        result = cal_module.compute_duration(parsed, 720)
        assert result.iloc[0]["_duration_min"] == pytest.approx(720.0)


class TestBackToBack:
    ""

    def test_back_to_back_within_gap(self, cal_module):
        ""
        events = [
            _make_event("e1", "A", "2003-06-05T09:00:00+02:00", "2003-06-05T09:50:00+02:00"),
            _make_event("e2", "B", "2003-06-05T10:00:00+02:00", "2003-06-05T11:00:00+02:00"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", events)
            result = cal_module.run(tmpdir, dry_run=True, btb_gap=15)
            assert result.iloc[0]["back_to_back_count"] == 1

    def test_no_back_to_back_wide_gap(self, cal_module):
        ""
        events = [
            _make_event("e1", "A", "2003-06-05T09:00:00+02:00", "2003-06-05T09:30:00+02:00"),
            _make_event("e2", "B", "2003-06-05T10:00:00+02:00", "2003-06-05T11:00:00+02:00"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", events)
            result = cal_module.run(tmpdir, dry_run=True, btb_gap=15)
            assert result.iloc[0]["back_to_back_count"] == 0

    def test_back_to_back_with_overlap(self, cal_module):
        ""
        events = [
            _make_event("e1", "A", "2003-06-05T10:00:00+02:00", "2003-06-05T11:00:00+02:00"),
            _make_event("e2", "B", "2003-06-05T10:45:00+02:00", "2003-06-05T11:30:00+02:00"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", events)
            result = cal_module.run(tmpdir, dry_run=True, btb_gap=15)
            assert result.iloc[0]["back_to_back_count"] == 1


class TestGapAverage:
    ""

    def test_gap_avg_excludes_negative(self, cal_module):
        ""
        events = [
            _make_event("e1", "A", "2003-06-05T09:00:00+02:00", "2003-06-05T10:00:00+02:00"),
            _make_event(
                "e2", "B", "2003-06-05T09:50:00+02:00", "2003-06-05T10:30:00+02:00"
            ),
            _make_event(
                "e3", "C", "2003-06-05T11:00:00+02:00", "2003-06-05T12:00:00+02:00"
            ),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", events)
            result = cal_module.run(tmpdir, dry_run=True, btb_gap=15)

            assert result.iloc[0]["meeting_gap_avg_min"] == pytest.approx(30.0)


class TestSingleMeetingDay:
    ""

    def test_single_meeting_day(self, cal_module):
        ""
        events = [
            _make_event("e1", "Solo", "2003-06-05T09:00:00+02:00", "2003-06-05T10:00:00+02:00"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", events)
            result = cal_module.run(tmpdir, dry_run=True)
            row = result.iloc[0]
            assert row["back_to_back_count"] == 0
            assert np.isnan(row["meeting_gap_avg_min"])


class TestTimezoneParsing:
    ""

    def test_tz_aware_date_extraction(self, cal_module):
        ""
        events = [
            _make_event("e1", "TZ test", "2003-06-05T09:30:00+02:00", "2003-06-05T10:30:00+02:00"),
        ]
        df = pd.DataFrame(events)
        parsed = cal_module.parse_event_datetimes(df)
        assert parsed.iloc[0]["_local_date"] == datetime.date(2003, 6, 5)
        assert parsed.iloc[0]["_start_hour"] == pytest.approx(9.5)


class TestOutputSchema:
    ""

    def test_output_columns_and_types(self, cal_module, sample_events):
        ""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", sample_events)
            result = cal_module.run(tmpdir, dry_run=True)

            expected_cols = [
                "date",
                "meetings_count",
                "meetings_total_minutes",
                "first_meeting_hour",
                "last_meeting_hour",
                "back_to_back_count",
                "meeting_gap_avg_min",
                "longest_meeting_min",
                "attendee_avg",
                "solo_block_count",
            ]
            assert list(result.columns) == expected_cols


            assert result["meetings_count"].dtype == np.int64
            assert result["back_to_back_count"].dtype == np.int64
            assert result["solo_block_count"].dtype == np.int64
            assert result["meetings_total_minutes"].dtype == np.float64


            assert isinstance(result.iloc[0]["date"], datetime.date)


class TestIdempotency:
    ""

    def test_running_twice_produces_same_output(self, cal_module, sample_events):
        ""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", sample_events)

            r1 = cal_module.run(tmpdir, dry_run=True)
            r2 = cal_module.run(tmpdir, dry_run=True)

            pd.testing.assert_frame_equal(r1, r2)


class TestCorrelateIntegration:
    ""

    def test_load_calendar_stats_returns_data(self, cal_module, sample_events):
        ""
        import sys

        tools_dir = str(Path(__file__).resolve().parent.parent.parent / "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            _write_events(tmpdir, "test", sample_events)
            cal_module.run(tmpdir)


            stats_path = tmpdir / "daily-stats.parquet"
            assert stats_path.exists()
            df = pd.read_parquet(stats_path)
            assert not df.empty
            assert "meetings_count" in df.columns
            assert "meetings_total_minutes" in df.columns


            df["date"] = pd.to_datetime(df["date"]).dt.date
            df = df.set_index("date")
            assert isinstance(df.index[0], datetime.date)


class TestKnownDaySpotCheck:
    ""

    @pytest.mark.dato_vero
    def test_busiest_day_on_real_data(self):
        ""
        from sbk_config import DATA_ROOT


        stats_path = DATA_ROOT / "calendars" / "daily-stats.parquet"
        if not stats_path.exists():
            pytest.skip("Real data not available")

        df = pd.read_parquet(stats_path)
        df["date"] = pd.to_datetime(df["date"]).dt.date
        busiest = df.loc[df["meetings_count"].idxmax()]
        assert busiest["date"] == datetime.date(*(int(x) for x in _casi()["giorno"].split(",")))
        assert busiest["meetings_count"] == int(_casi()["riunioni"])


def _casi():
    ""
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import casi_veri

    return casi_veri.richiedi("test_PPV2_02")["valori"]

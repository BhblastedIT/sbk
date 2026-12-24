""






from __future__ import annotations

import sys
from datetime import timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "jobs"))

import jb_catalog  # noqa: E402
import jb_status  # noqa: E402
from jb_model import parse  # noqa: E402




PRIMA = timezone(timedelta(hours=0))
SKEW = {
    "skewed": True,
    "tz_changed_at": "2026-11-30T19:44:21+06:00",
    "evaluator_started_at": "2026-11-26T15:27:53+06:00",
}

BACKUP = [{"Weekday": 0, "Hour": 3, "Minute": 0}]
QUARTI = [{"Minute": m} for m in (0, 15, 30, 45)]
CINQUE = [{"Minute": m} for m in range(0, 60, 5)]


@pytest.fixture
def lontano(monkeypatch):
    ""
    from zoneinfo import ZoneInfo

    monkeypatch.setattr(jb_catalog, "_tz", lambda: ZoneInfo("Asia/Dhaka"))

    def metti(ora: str):
        t = parse(ora)
        monkeypatch.setattr(jb_status, "now", lambda: t)
        monkeypatch.setattr(jb_catalog, "now", lambda: t)

    return metti


def _ev(fase: str, at: str, pid: int = 1) -> dict:
    return {
        "job": "com.sbk.prova",
        "phase": fase,
        "at": at,
        "outcome": "ok",
        "detail": "",
        "pid": pid,
    }


def test_il_fuso_del_valutatore_viene_dal_registro():
    eventi = [
        _ev("start", "2026-11-20T02:00:05+00:00"),
        _ev(
            "start", "2026-11-26T10:00:05+00:00"
        ),
        _ev("start", "2026-12-01T08:00:05+06:00"),
    ]
    fuso = jb_status._fuso_del_valutatore(SKEW, eventi)
    assert fuso == PRIMA

    assert jb_status._fuso_del_valutatore({**SKEW, "skewed": False}, eventi) is None
    assert jb_status._fuso_del_valutatore(None, eventi) is None

    assert jb_status._fuso_del_valutatore(SKEW, eventi[2:]) is None
    assert jb_status._fuso_del_valutatore({**SKEW, "tz_changed_at": "boh"}, eventi) is None


def test_un_giro_all_ora_del_fuso_di_prima_e_puntuale_col_fuso_del_valutatore(lontano):
    ""
    j = {"calendar": [{"Hour": 2, "Minute": 0}]}
    lontano("2026-12-01T08:02:00+06:00")
    row = {"began_at": "2026-12-01T08:00:05+06:00", "last_run": "x", "where": "local"}
    assert jb_status._punctuality(dict(row), j, [], None)[0] == "late"
    r = dict(row)
    assert jb_status._punctuality(r, j, [], PRIMA)[0] == "on_time"
    assert parse(r["previous_due"]) == parse("2026-12-01T02:00:00+00:00")

    lontano("2026-12-02T06:00:00+06:00")
    r = dict(row)
    assert jb_status._punctuality(r, j, [], PRIMA)[0] == "on_time"
    lontano("2026-12-02T06:00:00+06:00")
    assert jb_status._punctuality(dict(row), j, [], None)[0] == "missed"


def test_senza_cambio_di_fuso_non_cambia_niente(lontano):
    j = {"calendar": [{"Hour": 2, "Minute": 0}]}
    for began, atteso in (
        ("2026-12-01T02:00:05+06:00", "on_time"),
        ("2026-12-01T02:40:00+06:00", "late"),
    ):
        a = {"began_at": began, "last_run": "x", "where": "local"}
        b = dict(a)
        lontano("2026-12-01T02:45:00+06:00")
        assert jb_status._punctuality(a, j, [], None)[0] == atteso

        from zoneinfo import ZoneInfo

        assert jb_status._punctuality(b, j, [], ZoneInfo("Asia/Dhaka"))[0] == atteso


def test_il_prossimo_giro_vero_si_calcola_dal_fuso():
    nf = jb_catalog.next_fire(
        [{"Hour": 2, "Minute": 0}], parse("2026-12-01T09:00:00+06:00"), tz=PRIMA
    )
    assert nf == parse("2026-12-02T02:00:00+00:00")


def test_un_giro_a_pezzi_si_misura_dal_primo_pezzo():
    ""
    eventi = [
        _ev("start", "2026-11-22T03:00:03+00:00", 9),
        _ev("end", "2026-11-22T06:00:00+00:00", 10),
        _ev("start", "2026-11-29T03:00:04+00:00", 70936),
        _ev("end", "2026-11-29T05:04:37+00:00", 70936),
        _ev("start", "2026-11-29T05:04:39+00:00", 18679),
        _ev("end", "2026-11-29T05:10:15+00:00", 18680),
        _ev("start", "2026-11-29T05:10:18+00:00", 27841),
        _ev("end", "2026-11-29T06:17:41+00:00", 27841),
        _ev("start", "2026-11-29T06:17:41+00:00", 16727),
        _ev("end", "2026-11-29T06:19:52+00:00", 16727),
    ]
    assert (
        jb_status._inizio_del_giro("2026-11-29T06:17:41+00:00", eventi, BACKUP, PRIMA)
        == "2026-11-29T03:00:04+00:00"
    )


def test_giri_da_zero_secondi_non_si_incatenano():
    ""
    eventi = [
        _ev("start", "2026-11-29T04:45:04+00:00", 82539),
        _ev("end", "2026-11-29T04:45:04+00:00", 82540),
        _ev("start", "2026-11-29T05:00:05+00:00", 7606),
        _ev("end", "2026-11-29T05:00:05+00:00", 7607),
    ]
    assert (
        jb_status._inizio_del_giro("2026-11-29T05:00:05+00:00", eventi, QUARTI, PRIMA)
        == "2026-11-29T05:00:05+00:00"
    )

    eventi = [
        _ev("start", "2026-11-29T05:00:00+00:00"),
        _ev("end", "2026-11-29T05:01:30+00:00"),
        _ev("start", "2026-11-29T05:03:00+00:00"),
    ]
    assert (
        jb_status._inizio_del_giro("2026-11-29T05:03:00+00:00", eventi, QUARTI, PRIMA)
        == "2026-11-29T05:03:00+00:00"
    )
    assert jb_status._inizio_del_giro("non c'è", eventi) == "non c'è"


def test_un_lavoro_fitto_non_si_attacca_al_giro_di_prima(lontano):
    ""
    from datetime import datetime, timedelta

    eventi = []
    t = datetime.fromisoformat("2026-12-02T12:00:05+06:00")
    while t <= datetime.fromisoformat("2026-12-02T14:00:05+06:00"):
        eventi += [
            _ev("start", t.isoformat()),
            _ev("end", (t + timedelta(seconds=270)).isoformat()),
        ]
        t += timedelta(minutes=5)
    ultimo = "2026-12-02T14:00:05+06:00"
    assert jb_status._inizio_del_giro(ultimo, eventi, CINQUE, None) == ultimo
    lontano("2026-12-02T14:02:00+06:00")
    row = {
        "began_at": jb_status._inizio_del_giro(ultimo, eventi, CINQUE, None),
        "last_run": "x",
        "where": "local",
    }
    assert jb_status._punctuality(row, {"calendar": CINQUE}, [], None)[0] == "on_time"

    assert jb_status._inizio_del_giro(ultimo, eventi) == ultimo


def _compute_con(tmp_path, monkeypatch, vivo):
    import json

    cat = tmp_path / "catalog.json"
    job = {
        "key": "com.sbk.prova",
        "where": "local",
        "ours": True,
        "loaded": True,
        "last_exit": 0,
        "calendar": [{"Hour": 3, "Minute": 0}],
        "schedule": "daily at 03:00",
        "log_path": None,
        "log_paths": [],
    }

    cat.write_text(json.dumps({"jobs": [job], "tz_skew": SKEW}))
    eventi = [
        _ev("start", "2026-11-26T10:00:05+00:00"),
        _ev("end", "2026-11-26T10:00:09+00:00"),
        _ev("start", "2026-12-04T03:00:05+06:00"),
        _ev("end", "2026-12-04T03:00:09+06:00"),
    ]
    monkeypatch.setattr(jb_status, "CATALOG", cat)
    monkeypatch.setattr(jb_status, "_loaded", lambda: {})
    monkeypatch.setattr(jb_status, "read_events", lambda months=3: eventi)
    monkeypatch.setattr(jb_status, "_presence", lambda: [])
    monkeypatch.setattr(jb_catalog, "tz_skew", lambda: vivo)
    return jb_status.compute()


def test_dopo_il_logout_lo_sfasamento_si_legge_dal_vivo(tmp_path, monkeypatch, lontano):
    ""
    lontano("2026-12-04T05:00:00+06:00")
    riparato = {
        "skewed": False,
        "tz_changed_at": "2026-11-30T19:44:21+06:00",
        "evaluator_started_at": "2026-12-03T20:00:00+06:00",
    }
    st = _compute_con(tmp_path, monkeypatch, riparato)
    riga = st["jobs"][0]
    assert riga["punctuality"] == "on_time" and not riga["attention"]
    assert st["tz_skew"]["skewed"] is False and st["evaluator_tz"] is None

    st = _compute_con(tmp_path, monkeypatch, SKEW)
    assert st["jobs"][0]["punctuality"] != "on_time" and st["evaluator_tz"] == "+00:00"

    st = _compute_con(tmp_path, monkeypatch, {"skewed": False, "evaluator_started_at": None})
    assert st["tz_skew"]["skewed"] is True

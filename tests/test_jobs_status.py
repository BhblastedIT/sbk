""






from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "jobs"))

import jb_status  # noqa: E402
from jb_model import parse, stamp  # noqa: E402

CEST = timezone(timedelta(hours=2))


def _job(**kw) -> dict:
    j = {
        "key": "com.sbk.prova",
        "where": "local",
        "loaded": True,
        "last_exit": 0,
        "calendar": [],
        "schedule": "daily at 08:30",
        "log_path": None,
        "log_paths": [],
    }
    j.update(kw)
    return j


def _log(path: Path, righe: list[str], mtime: datetime) -> str:
    path.write_text("\n".join(righe) + "\n")
    os.utime(path, (mtime.timestamp(), mtime.timestamp()))
    return str(path)





def test_riga_errore_solo_dall_ultimo_giro_e_filtrata(tmp_path):
    log = _log(
        tmp_path / "product-signal-log.txt",
        [
            "[product_signal 2009-10-11T06:30:00Z] ERROR errore di ieri, non va mostrato",
            "[product_signal 2009-10-11T06:31:00Z] file .sql aggregato rimosso",
            "/x/urllib3/__init__.py:35: NotOpenSSLWarning: urllib3 v2 only supports OpenSSL",
            "  warnings.warn(",
            "[product_signal 2009-10-12T06:31:00Z] querying PostHog...",
            'PostHog query HTTP 504: {"detail":"timeout"} token=abcdefghijklmnopqrstuvwxyz0123',
        ],
        datetime(2009, 10, 12, 8, 31, tzinfo=CEST),
    )
    dal = datetime(2009, 10, 12, 8, 30, tzinfo=CEST)
    riga = jb_status._riga_errore(log, dal)
    assert riga.startswith("PostHog query HTTP 504")
    assert "abcdefghijklmnop" not in riga and "[redacted]" in riga


def test_riga_errore_niente_se_il_log_non_e_dell_ultimo_giro(tmp_path):
    log = _log(
        tmp_path / "a.log",
        ["2009-10-11 03:02:00 [ERROR] vecchio"],
        datetime(2009, 10, 11, 3, 3, tzinfo=CEST),
    )
    assert jb_status._riga_errore(log, datetime(2009, 10, 12, 8, 30, tzinfo=CEST)) == ""


def _fuso_di_roma(monkeypatch) -> None:
    ""

    import time

    monkeypatch.setenv("TZ", "Europe/Rome")
    time.tzset()


def test_riga_errore_traceback_da_l_eccezione(tmp_path, monkeypatch):
    import time

    _fuso_di_roma(monkeypatch)
    try:
        _riga_errore_traceback(tmp_path)
    finally:
        monkeypatch.undo()
        time.tzset()


def _riga_errore_traceback(tmp_path):
    log = _log(
        tmp_path / "b.log",
        [
            "2009-10-12 08:31:00 avvio",
            "Traceback (most recent call last):",
            '  File "x.py", line 3, in <module>',
            "requests.exceptions.ConnectTimeout: host irraggiungibile",
        ],
        datetime(2009, 10, 12, 8, 31, tzinfo=CEST),
    )
    riga = jb_status._riga_errore(log, datetime(2009, 10, 12, 8, 30, tzinfo=CEST))
    assert riga == "requests.exceptions.ConnectTimeout: host irraggiungibile"


def test_codice_senza_motivo_prende_la_riga_del_log(tmp_path, monkeypatch):
    dal = datetime(2009, 10, 12, 8, 30, tzinfo=CEST)
    log = _log(
        tmp_path / "p.log",
        ["[ps 2009-10-12T06:31:00Z] querying", "PostHog query HTTP 504: timeout"],
        dal + timedelta(minutes=1),
    )
    monkeypatch.setattr(jb_status, "prev_fire", lambda cal, ref=None: dal)
    r = jb_status._one(
        _job(last_exit=1, log_path=log, calendar=[{"Hour": 8, "Minute": 30}]), [], []
    )
    assert r["attention"] is True and r["outcome"] == "failed"
    assert r["why"] == (
        "launchd says the last run ended with code 1 — log: PostHog query HTTP 504: timeout"
    )





def test_frase_generica_non_si_incolla_al_codice(tmp_path):
    inizio = datetime.now().astimezone() - timedelta(hours=1)
    fine = inizio + timedelta(minutes=2)
    log = _log(
        tmp_path / "backup-stderr.log",
        [
            "03:01:00 [ERROR] Insufficient free space. della settimana prima",
            "03:02:00 [ERROR] Insufficient free space. ratio: 100.0 GB free",
        ],
        inizio + timedelta(minutes=1),
    )
    evs = [
        {"job": "com.sbk.backup", "phase": "start", "at": stamp(inizio), "detail": ""},
        {
            "job": "com.sbk.backup",
            "phase": "end",
            "at": stamp(fine),
            "outcome": "unknown",
            "detail": "ran and did not declare how it went",
        },
    ]
    r = jb_status._one(_job(key="com.sbk.backup", last_exit=1, log_path=log), evs, [])
    assert "did not declare" not in r["why"]
    assert r["detail"] == ""
    assert r["why"] == (
        "launchd says the last run ended with code 1 — log: "
        "03:02:00 [ERROR] Insufficient free space. ratio: 100.0 GB free"
    )


def test_motivo_dichiarato_vince_sul_log(tmp_path):
    inizio = datetime.now().astimezone() - timedelta(hours=1)
    evs = [
        {"job": "k", "phase": "start", "at": stamp(inizio), "detail": ""},
        {
            "job": "k",
            "phase": "end",
            "at": stamp(inizio + timedelta(minutes=1)),
            "outcome": "failed",
            "detail": "not enough free disk: 80.0 GiB free, guard needs 300.0 GiB",
        },
    ]
    r = jb_status._one(_job(key="k", last_exit=1), evs, [])
    assert r["why"].endswith("— not enough free disk: 80.0 GiB free, guard needs 300.0 GiB")





def test_demone_vivo_porta_il_pid():
    r = jb_status._one(_job(keepalive=True, pid=1728), [], [])
    assert r["pid"] == 1728 and r["attention"] is False and r["why"] == ""


def test_demone_caricato_senza_processo_lo_dice():
    r = jb_status._one(_job(keepalive=True, pid=None), [], [])
    assert r["attention"] is False
    assert "not running now" in r["why"]


def test_caricato_senza_plist_chiede_attenzione():
    r = jb_status._one(
        _job(key="com.sbk.oneshot.x", plist_gone=True, schedule="daily at 08:00"), [], []
    )
    assert r["attention"] is True and r["plist_gone"] is True
    assert r["why"].startswith("loaded, but its plist is gone: it still fires (daily at 08:00)")


def test_serie_col_segno_dei_giri_a_mano():
    t = datetime.now().astimezone() - timedelta(days=2)
    evs = [
        {"phase": "start", "at": stamp(t), "detail": ""},
        {"phase": "end", "at": stamp(t + timedelta(hours=3)), "outcome": "ok", "detail": "x"},
        {"phase": "start", "at": stamp(t + timedelta(days=1)), "detail": "[manuale]"},
        {
            "phase": "end",
            "at": stamp(t + timedelta(days=1, seconds=40)),
            "outcome": "unknown",
            "detail": "ran and did not declare how it went [manuale]",
        },
        {
            "phase": "end",
            "at": stamp(t + timedelta(days=1, minutes=5)),
            "outcome": "nothing",
            "detail": "dry run",
        },
    ]
    r = jb_status._one(_job(), evs, [])
    assert r["history"] == ["ok", "manual:unknown", "manual:nothing"]

    assert r["outcome"] == "ok"





def test_rinfresca_ricalcola_il_prossimo_giro_dei_remoti(monkeypatch):
    monkeypatch.setattr(jb_status, "_loaded", lambda: {})
    passato = stamp(datetime.now().astimezone() - timedelta(hours=1))
    cat = {
        "jobs": [
            {
                "key": "vercel:v:/a",
                "where": "vercel",
                "crons": ["0 * * * *"],
                "next_expected": passato,
            },

            {
                "key": "vercel:v:/b",
                "where": "vercel",
                "schedule": "cron 0 * * * * (UTC)",
                "next_expected": passato,
            },
        ]
    }
    jb_status._rinfresca(cat)
    adesso = datetime.now().astimezone()
    for j in cat["jobs"]:
        prossimo = parse(j["next_expected"])
        assert adesso < prossimo <= adesso + timedelta(hours=1, minutes=1)





def test_esiti_github_in_forma_di_ledger(tmp_path, monkeypatch):
    adesso = datetime.now(UTC).replace(microsecond=0)

    def z(d: timedelta) -> str:
        return (adesso - d).isoformat().replace("+00:00", "Z")

    giri = [
        {
            "status": "in_progress",
            "conclusion": "",
            "createdAt": z(timedelta(minutes=5)),
            "updatedAt": z(timedelta(minutes=4)),
            "event": "schedule",
        },
        {
            "status": "completed",
            "conclusion": "failure",
            "createdAt": z(timedelta(hours=20)),
            "updatedAt": z(timedelta(hours=19, minutes=58)),
            "event": "workflow_dispatch",
        },
        {
            "status": "completed",
            "conclusion": "success",
            "createdAt": z(timedelta(hours=30)),
            "updatedAt": z(timedelta(hours=29, minutes=58)),
            "event": "schedule",
        },
    ]
    chiamate = []

    def finto(cmd, **kw):
        chiamate.append((cmd, kw.get("cwd")))
        return subprocess.CompletedProcess(cmd, 0, json.dumps(giri), "")

    monkeypatch.setattr(jb_status.subprocess, "run", finto)
    evs = jb_status._esiti_github("github:r:daily-publish.yml", str(tmp_path), "daily-publish.yml")
    assert chiamate[0][0][:5] == ["gh", "run", "list", "--workflow", "daily-publish.yml"]
    assert chiamate[0][1] == str(tmp_path)
    fini = [e for e in evs if e["phase"] == "end"]
    assert [e["outcome"] for e in fini] == ["ok", "failed"]
    assert "[manuale]" in fini[1]["detail"]
    r = jb_status._one(
        _job(key="github:r:daily-publish.yml", where="github", loaded=False), evs, []
    )
    assert r["history"] == ["ok", "manual:failed"]
    assert r["outcome"] == "running"


def test_esiti_github_senza_gh_restano_vuoti(tmp_path, monkeypatch):
    def rotto(cmd, **kw):
        raise FileNotFoundError("gh")

    monkeypatch.setattr(jb_status.subprocess, "run", rotto)
    assert jb_status._esiti_github("github:r:x.yml", str(tmp_path), "x.yml") == []
    monkeypatch.setattr(
        jb_status.subprocess,
        "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "auth"),
    )
    assert jb_status._esiti_github("github:r:x.yml", str(tmp_path), "x.yml") == []





def test_compute_porta_gli_avvisi_di_declared(tmp_path, monkeypatch):
    cat = tmp_path / "catalog.json"
    cat.write_text(json.dumps({"jobs": [], "overlay_complaints": ["declared 'x' matches no job"]}))
    monkeypatch.setattr(jb_status, "CATALOG", cat)
    monkeypatch.setattr(jb_status, "_loaded", lambda: {})
    monkeypatch.setattr(jb_status, "read_events", lambda months=3: [])
    monkeypatch.setattr(jb_status, "_presence", lambda: [])
    st = jb_status.compute()
    assert st["overlay_complaints"] == ["declared 'x' matches no job"]

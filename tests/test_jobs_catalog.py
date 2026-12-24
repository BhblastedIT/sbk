""





from __future__ import annotations

import json
import os
import plistlib
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "jobs"))

import jb_catalog  # noqa: E402
import jb_model  # noqa: E402
from jb_catalog import Job  # noqa: E402

ROMA = ZoneInfo("Europe/Rome")


@pytest.fixture
def roma(monkeypatch):
    monkeypatch.setattr(jb_catalog, "_tz", lambda: ROMA)





def test_describe_tutti_gli_orari_giornalieri():
    cal = [{"Hour": h, "Minute": m} for h, m in ((20, 0), (2, 30), (13, 30), (7, 30))]
    assert jb_catalog.describe(cal, None, False) == "daily at 02:30, 07:30, 13:30, 20:00"


def test_describe_taglia_solo_oltre_sei():
    cal = [{"Day": d, "Hour": 3, "Minute": 0} for d in range(1, 8)]
    testo = jb_catalog.describe(cal, None, False)
    assert testo.startswith("7 slots: day 1 of the month at 03:00")
    assert testo.endswith("and 1 more")
    cal6 = cal[:6]
    assert "..." not in jb_catalog.describe(cal6, None, False)


def test_describe_forme_di_prima_invariate():
    lun_ven = [{"Hour": 8, "Minute": 0, "Weekday": d} for d in range(1, 6)]
    assert jb_catalog.describe(lun_ven, None, False) == "Mon-Fri at 08:00"
    assert jb_catalog.describe([{"Hour": 3, "Minute": 0, "Weekday": 0}], None, False) == (
        "Sundays at 03:00"
    )
    assert "ONCE A YEAR" in jb_catalog.describe(
        [{"Month": 9, "Day": 9, "Hour": 10, "Minute": 7}], None, False
    )





def test_next_fire_attraversa_il_cambio_d_ora_di_ottobre(roma):
    ref = datetime(2026, 10, 19, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    nf = jb_catalog.next_fire([{"Hour": 3, "Minute": 0, "Weekday": 0}], ref)
    assert jb_model.stamp(nf) == "2026-10-25T03:00:00+01:00"


def test_next_fire_attraversa_il_cambio_d_ora_di_marzo(roma):
    ref = datetime(2027, 3, 22, 12, 0, tzinfo=timezone(timedelta(hours=1)))
    nf = jb_catalog.next_fire([{"Hour": 3, "Minute": 0, "Weekday": 0}], ref)
    assert jb_model.stamp(nf) == "2027-03-28T03:00:00+02:00"


def test_prev_fire_attraversa_il_cambio_d_ora(roma):
    ref = datetime(2026, 10, 26, 12, 0, tzinfo=timezone(timedelta(hours=1)))
    pf = jb_catalog.prev_fire([{"Hour": 3, "Minute": 0, "Weekday": 0}], ref)
    assert jb_model.stamp(pf) == "2026-10-25T03:00:00+01:00"


def test_fuso_locale_legge_tz(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Rome")
    assert str(jb_model.fuso_locale()) == "Europe/Rome"
    monkeypatch.setenv("TZ", "Non/Esiste")
    assert jb_model.fuso_locale() is None




STAMPA = """gui/501/{label} = {{
\tactive count = 0
\tpath = {path}
\ttype = LaunchAgent
\tstate = not running
\tprogram = /bin/zsh
\targuments = {{
\t\t/bin/zsh
\t\t{script}
\t}}
\tstdout path = {log}
\tstderr path = {log}
\tenvironment = {{
\t\tAPI_KEY => NONDEVEUSCIRE-xxxxxxxx
\t}}
\truns = 1
\tlast exit code = 0
\tevent triggers = {{
\t\t{label}.268435485 => {{
\t\t\tkeepalive = 0
\t\t\tservice = {label}
\t\t\tstream = com.apple.launchd.calendarinterval
\t\t\tmonitor = com.apple.UserEventAgent-Aqua
\t\t\tdescriptor = {{
\t\t\t\t"Minute" => 0
\t\t\t\t"Hour" => 8
\t\t\t}}
\t\t}}
\t}}
\tspawn type = daemon (3)
}}
"""


def test_leggi_print_non_porta_fuori_l_ambiente():
    testo = STAMPA.format(
        label="com.sbk.oneshot.x", path="/nessuno.plist", script="/a/b.sh", log="/a/b.log"
    )
    info = jb_catalog._leggi_print(testo)
    assert info["arguments"] == ["/bin/zsh", "/a/b.sh"]
    assert info["calendar"] == [{"Minute": 0, "Hour": 8}]
    assert info["path"] == "/nessuno.plist"
    assert "NONDEVEUSCIRE" not in json.dumps(info)


def test_orfani_trova_solo_i_nostri(monkeypatch, tmp_path):
    nostro = os.path.expanduser("~/.sbk-data/work/prova/invia.sh")
    stampe = {
        "com.sbk.oneshot.acme-intro": STAMPA.format(
            label="com.sbk.oneshot.acme-intro",
            path=str(tmp_path / "sparito.plist"),
            script=nostro,
            log=str(tmp_path / "invio.log"),
        ),
        "com.docker.helper": STAMPA.format(
            label="com.docker.helper",
            path=str(tmp_path / "docker.plist"),
            script="/Applications/Docker.app/helper",
            log="/dev/null",
        ),
    }
    chiesti = []

    def stampa(label):
        chiesti.append(label)
        return stampe.get(label, "")

    monkeypatch.setattr(jb_catalog, "_print_servizio", stampa)
    stato = {
        "com.sbk.oneshot.acme-intro": {"pid": None, "last_exit": 0},
        "com.docker.helper": {"pid": 12, "last_exit": 0},
        "com.apple.qualcosa": {"pid": 1, "last_exit": 0},
        "com.sbk.backup": {"pid": None, "last_exit": 1},
    }
    jobs = jb_catalog._orfani(stato, {"com.sbk.backup"})
    assert "com.apple.qualcosa" not in chiesti and "com.sbk.backup" not in chiesti
    assert [j.key for j in jobs] == ["com.sbk.oneshot.acme-intro"]
    j = jobs[0]
    assert j.plist_gone is True and j.loaded is True and j.ours is True
    assert j.schedule == "daily at 08:00"
    assert j.log_paths == [str(tmp_path / "invio.log")]





def test_log_paths_senza_doppioni(monkeypatch, tmp_path):
    lo_stesso = str(tmp_path / "product-signal-log.txt")
    plist = {
        "Label": "com.progetto-finto.product-signal",
        "ProgramArguments": [str(tmp_path / "progetto-finto" / "scripts" / "x.py")],
        "StandardOutPath": lo_stesso,
        "StandardErrorPath": lo_stesso,
        "StartCalendarInterval": {"Hour": 8, "Minute": 30},
    }
    (tmp_path / "com.progetto-finto.product-signal.plist").write_bytes(plistlib.dumps(plist))
    monkeypatch.setattr(jb_catalog, "LAUNCH_AGENTS", tmp_path)
    monkeypatch.setattr(jb_catalog, "_loaded", lambda: {})
    (job,) = jb_catalog.discover_local()
    assert job.log_paths == [lo_stesso]





def test_overlay_esatto_prima_poi_ripiego_con_avviso():
    jobs = [
        Job(key="vercel:v:/api/watchdog/", where="vercel"),
        Job(key="vercel:v:/api/report/?period=weekly", where="vercel"),
        Job(key="com.a"),
    ]
    overlay = {
        "vercel:v:/api/watchdog": {"title": "Site watchdog"},
        "vercel:v:/api/report?period=weekly": {"title": "Weekly report"},
        "com.a": {"title": "A"},
        "com.sparito": {"title": "Gone"},
    }
    abbinati, avvisi = jb_catalog._abbina_overlay(jobs, overlay)
    assert abbinati == {
        "com.a": "com.a",
        "vercel:v:/api/watchdog/": "vercel:v:/api/watchdog",
        "vercel:v:/api/report/?period=weekly": "vercel:v:/api/report?period=weekly",
    }
    assert sum("only after dropping the trailing slash" in a for a in avvisi) == 2
    assert any("'com.sparito' matches no job" in a for a in avvisi)


def test_overlay_niente_fusione_se_due_lavori_collassano():
    jobs = [Job(key="vercel:v:/x", where="vercel"), Job(key="vercel:v:/x/", where="vercel")]
    abbinati, avvisi = jb_catalog._abbina_overlay(jobs, {"vercel:v:/x": {"title": "X"}})
    assert abbinati == {"vercel:v:/x": "vercel:v:/x"}
    assert any("differ only by a trailing slash" in a for a in avvisi)


def test_overlay_niente_fusione_se_due_chiavi_collassano():
    jobs = [Job(key="vercel:v:/x/", where="vercel")]
    overlay = {"vercel:v:/x": {"title": "A"}, "vercel:v:/x/": {"title": "B"}}
    abbinati, avvisi = jb_catalog._abbina_overlay(jobs, overlay)
    assert abbinati == {"vercel:v:/x/": "vercel:v:/x/"}
    assert any("declared ['vercel:v:/x', 'vercel:v:/x/']" in a for a in avvisi)
    assert any("'vercel:v:/x' matches no job" in a for a in avvisi)


def test_ripiego_solo_per_vercel_e_mai_radice_vuota():
    assert jb_catalog._norm_vercel("vercel:v:/") == "vercel:v:/"
    assert jb_catalog._norm_vercel("vercel:v:/a/?q=1") == "vercel:v:/a?q=1"
    assert jb_catalog._norm_vercel("github:v:/a/") == "github:v:/a/"
    jobs = [Job(key="github:v:wf.yml/", where="github")]
    abbinati, _ = jb_catalog._abbina_overlay(jobs, {"github:v:wf.yml": {"title": "W"}})
    assert abbinati == {}


def test_build_applica_i_nomi_e_porta_gli_avvisi(monkeypatch, tmp_path):
    dich = tmp_path / "declared.json"
    dich.write_text(json.dumps({"vercel:v:/api/watchdog": {"title": "Site watchdog"}}))
    monkeypatch.setattr(jb_catalog, "OVERLAY", dich)
    monkeypatch.setattr(jb_catalog, "discover_local", lambda: [])
    monkeypatch.setattr(
        jb_catalog,
        "discover_remote",
        lambda: [Job(key="vercel:v:/api/watchdog/", where="vercel", title="v /api/watchdog/")],
    )
    monkeypatch.setattr(jb_catalog, "tz_skew", lambda: {"skewed": False})
    cat = jb_catalog.build()
    assert cat["jobs"][0]["title"] == "Site watchdog"
    assert any("trailing slash" in a for a in cat["overlay_complaints"])





def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.email=prova@example.example",
            "-c",
            "user.name=prova",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
    )


def test_definizioni_lette_dal_ramo_remoto_non_dal_ramo_di_prova(tmp_path):
    repo = tmp_path / "sito"
    (repo / ".github" / "workflows").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    (repo / "vercel.json").write_text(
        json.dumps({"crons": [{"path": "/a", "schedule": "0 1 * * *"}]})
    )
    (repo / ".github" / "workflows" / "pub.yml").write_text(
        "on:\n  schedule:\n    - cron: '5 5 * * *'\n"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")

    _git(repo, "checkout", "-q", "-b", "prova")
    (repo / "vercel.json").write_text(
        json.dumps(
            {
                "crons": [
                    {"path": "/a", "schedule": "0 1 * * *"},
                    {"path": "/b", "schedule": "0 2 * * *"},
                ]
            }
        )
    )
    vj, flussi, da = jb_catalog._leggi_definizioni(repo)
    assert da == "origin/main"
    assert [c["path"] for c in json.loads(vj)["crons"]] == ["/a"]
    assert [n for n, _ in flussi] == ["pub.yml"]


def test_definizioni_senza_remoto_dalla_cartella_di_lavoro(tmp_path):
    repo = tmp_path / "locale"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "vercel.json").write_text(
        json.dumps({"crons": [{"path": "/z", "schedule": "0 3 * * *"}]})
    )
    vj, flussi, da = jb_catalog._leggi_definizioni(repo)
    assert da == "working tree (no origin branch)"
    assert json.loads(vj)["crons"][0]["path"] == "/z"
    assert flussi == []





def _launchctl_registrato(monkeypatch) -> list[list[str]]:
    lanciati: list[list[str]] = []

    def finto(cmd, *a, **k):
        lanciati.append(list(cmd))
        uscita = (
            "PID\tStatus\tLabel\n-\t1\tcom.sbk.backup\n"
            if cmd[:2] == ["launchctl", "list"]
            else "{\n\tpath = /x.plist\n\tstdout path = /x.log\n}\n"
        )
        return subprocess.CompletedProcess(cmd, 0, stdout=uscita, stderr="")

    monkeypatch.setattr(jb_catalog.subprocess, "run", finto)
    return lanciati


def test_nelle_prove_launchctl_non_si_interroga(monkeypatch):
    ""

    assert os.environ.get("SB_LAUNCHCTL_MUTO")
    lanciati = _launchctl_registrato(monkeypatch)
    assert jb_catalog._loaded() == {}
    assert jb_catalog._print_servizio("com.sbk.backup") == ""
    assert lanciati == []


def test_senza_la_variabile_launchctl_si_legge_come_sempre(monkeypatch):
    monkeypatch.delenv("SB_LAUNCHCTL_MUTO", raising=False)
    lanciati = _launchctl_registrato(monkeypatch)
    assert jb_catalog._loaded() == {"com.sbk.backup": {"pid": None, "last_exit": 1}}
    assert "stdout path = /x.log" in jb_catalog._print_servizio("com.sbk.backup")
    assert [c[:2] for c in lanciati] == [["launchctl", "list"], ["launchctl", "print"]]

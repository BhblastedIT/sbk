""







from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _ca():
    spec = importlib.util.spec_from_file_location(
        "ca_l0_app",
        Path(os.environ.get("CA_L0_SCRIPT", ROOT / "tools/calendar/ca-l0-download.py")),
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ca_l0_app"] = mod
    spec.loader.exec_module(mod)
    return mod


class _Esegui:
    def __init__(self, risposta):
        self.risposta = risposta

    def execute(self):
        if isinstance(self.risposta, Exception):
            raise self.risposta
        return self.risposta


class _Servizio:
    ""

    def __init__(self, email: str, calendari: list[dict], eventi: dict[str, list[dict]]):
        self.email, self.calendari, self.eventi = email, calendari, eventi
        self.chiamate: list[dict] = []

    def calendars(self):
        return SimpleNamespace(get=lambda calendarId: _Esegui({"id": self.email}))

    def calendarList(self):  # noqa: N802 the Google name
        return SimpleNamespace(list=lambda pageToken=None: _Esegui({"items": self.calendari}))

    def events(self):
        def lista(**p):
            self.chiamate.append(p)
            return _Esegui({"items": self.eventi.get(p["calendarId"], []), "nextSyncToken": "tok"})

        return SimpleNamespace(list=lista)


EVENTO_PIENO = {
    "id": "e1",
    "summary": "Riunione",
    "start": {"dateTime": "2009-11-17T10:00:00+01:00", "timeZone": "Europe/Rome"},
    "end": {"dateTime": "2009-11-17T11:00:00-05:00", "timeZone": "America/New_York"},
    "status": "confirmed",
    "eventType": "focusTime",
    "transparency": "transparent",
    "colorId": "5",
    "htmlLink": "https://www.google.com/calendar/event?eid=finto",
    "recurringEventId": "serie",
    "visibility": "private",
    "updated": "2009-11-14T22:00:00.000Z",
    "organizer": {"email": "titolare@casfinta.example", "self": True},
    "attendees": [
        {"email": "nomecal@studio.example", "responseStatus": "accepted"},
        {"email": "titolare@casfinta.example", "responseStatus": "tentative", "self": True},
    ],
}


def test_le_righe_hanno_i_campi_per_la_settimana():
    ca = _ca()
    r = ca._riga_evento(EVENTO_PIENO)
    assert (r["event_type"], r["transparency"], r["color_id"]) == ("focusTime", "transparent", "5")
    assert r["html_link"].endswith("finto") and r["recurring_event_id"] == "serie"
    assert (r["visibility"], r["end_timezone"], r["updated"]) == (
        "private",
        "America/New_York",
        "2009-11-14T22:00:00.000Z",
    )
    assert (r["self_status"], r["organizer_self"]) == ("tentative", "1")
    assert json.loads(r["attendees"])[1] == {
        "email": "titolare@casfinta.example",
        "status": "tentative",
    }, "the attendees as before"
    vuota = ca._riga_evento({"id": "x"})
    nuovi = (
        "event_type",
        "transparency",
        "color_id",
        "html_link",
        "recurring_event_id",
        "visibility",
        "end_timezone",
        "updated",
        "self_status",
        "organizer_self",
    )
    assert all(vuota[k] == "" for k in nuovi)


def test_le_righe_vecchie_senza_i_campi_nuovi_si_fondono(tmp_path):
    ca = _ca()
    pq = tmp_path / "events.parquet"
    vecchie = pd.DataFrame(
        [
            {
                "id": "a",
                "summary": "vecchia",
                "start_datetime": "2009-10-01T10:00:00+02:00",
                "calendar_id": "c",
            }
        ]
    )
    vecchie.to_parquet(pq)
    df = ca.merge_events_incremental(pq, [EVENTO_PIENO], pq)
    letto = pd.read_parquet(pq)
    assert sorted(letto["id"]) == ["a", "e1"] and len(df) == 2
    riga_a = letto[letto["id"] == "a"].iloc[0]
    assert pd.isna(riga_a["event_type"]) and letto[letto["id"] == "e1"].iloc[0]["color_id"] == "5"
    ca.merge_events_incremental(pq, [{**EVENTO_PIENO, "summary": "cambiata"}], pq)
    assert pd.read_parquet(pq).set_index("id").loc["e1", "summary"] == "cambiata"


def test_senza_login_non_apre_il_browser(monkeypatch):
    ca = _ca()
    monkeypatch.setattr(ca, "get_secret", lambda *a: None)

    def browser(nome):
        raise AssertionError("the browser login does not open with --senza-login")

    monkeypatch.setattr(ca, "_auth_and_build", browser)
    with pytest.raises(ca.SenzaLogin):
        ca.get_calendar_service("privata", "titolare@gmail.example", senza_login=True)
    monkeypatch.setattr(ca, "_auth_and_build", lambda nome: f"login per {nome}")
    assert ca.get_calendar_service("privata", "titolare@gmail.example") == "login per privata", (
        "without the option, as before"
    )


@pytest.fixture
def giro(tmp_path, monkeypatch):
    ""

    ca = _ca()
    cal = tmp_path / "calendars"
    (tmp_path / "accounts.json").write_text(
        json.dumps(
            {
                "casfinta": {"email": "titolare@casfinta.example"},
                "privata": {"email": "titolare@gmail.example"},
            }
        )
    )
    marche: list[str] = []
    monkeypatch.setattr(ca, "CALENDARS_DIR", cal)
    monkeypatch.setattr(ca, "RAW_CALENDAR_DIR", tmp_path / "raw")
    monkeypatch.setattr(ca, "GMAIL_ACCOUNTS_FILE", tmp_path / "accounts.json")
    monkeypatch.setattr(ca, "acquire_pid_lock", lambda *a, **k: True)
    monkeypatch.setattr(ca, "mark_last_run", marche.append)
    monkeypatch.setattr(ca, "_calendari_della_pipeline", lambda: set())
    bus = ModuleType("event_bus")
    bus.EventBus = SimpleNamespace(emit=lambda *a, **k: None)
    monkeypatch.setitem(sys.modules, "event_bus", bus)
    servizio = _Servizio(
        "titolare@casfinta.example",
        [
            {
                "id": "titolare@casfinta.example",
                "summary": "titolare@casfinta.example",
                "summaryOverride": "Lavoro",
                "primary": True,
                "backgroundColor": "#9fe1e7",
                "foregroundColor": "#000000",
                "accessRole": "owner",
                "selected": True,
            },
            {
                "id": "calfint@group.example",
                "summary": "Calfint",
                "backgroundColor": "#f83a22",
                "foregroundColor": "#000000",
                "accessRole": "reader",
                "hidden": True,
            },
            {
                "id": "it.italian#holiday@group.v.calendar.google.com",
                "summary": "Festività in Italia",
            },
        ],
        {
            "titolare@casfinta.example": [EVENTO_PIENO],
            "calfint@group.example": [{**EVENTO_PIENO, "id": "e2"}],
        },
    )

    def servizi(nome, email="", senza_login=False):
        if nome == "privata":
            if senza_login:
                raise ca.SenzaLogin(nome)
            raise AssertionError("without --senza-login this test would open the browser")
        return servizio

    monkeypatch.setattr(ca, "get_calendar_service", servizi)
    return SimpleNamespace(ca=ca, cal=cal, marche=marche, servizio=servizio, tmp=tmp_path)


def test_un_giro_senza_login_scrive_calendari_stato_e_righe(giro, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ca-l0-download.py", "--senza-login"])
    with pytest.raises(SystemExit) as uscita:
        giro.ca.main()
    assert uscita.value.code == 1, "a skipped mailbox is not a complete round"
    assert giro.marche == ["calendar-casfinta"], "the mark only for the mailbox that went through"

    voci = json.loads((giro.cal / "casfinta" / "calendari.json").read_text())
    per_id = {c["id"]: c for c in voci["calendari"]}
    lavoro = per_id["titolare@casfinta.example"]
    assert (lavoro["nome"], lavoro["nome_google"], lavoro["colore"], lavoro["testo"]) == (
        "Lavoro",
        "titolare@casfinta.example",
        "#9fe1e7",
        "#000000",
    )
    assert lavoro["primario"] and lavoro["scelto"] and lavoro["scaricato"] and not lavoro["saltato"]
    calfint = per_id["calfint@group.example"]
    assert (
        calfint["nascosto"]
        and not calfint["scelto"]
        and calfint["ruolo"] == "reader"
        and calfint["scaricato"]
    )
    festa = per_id["it.italian#holiday@group.v.calendar.google.com"]
    assert festa["saltato"] and not festa["scaricato"]
    assert not list(giro.cal.glob("casfinta/*.tmp")), "written whole and renamed"

    stato = json.loads((giro.cal / "stato-giro.json").read_text())
    assert (
        stato["in_corso"] is False
        and stato["uscita"] == 1
        and stato["opzioni"]["senza_login"] is True
    )
    assert (
        stato["caselle"]["casfinta"]["esito"] == "ok"
        and stato["caselle"]["casfinta"]["eventi"] == 2
    )
    assert stato["caselle"]["privata"]["esito"] == "senza_login"
    assert stato["finito"] and stato["partito"]

    righe = pd.read_parquet(giro.cal / "casfinta" / "events.parquet").set_index("id")
    assert set(righe.index) == {"e1", "e2"}
    assert (
        righe.loc["e2", "calendar_id"] == "calfint@group.example"
        and righe.loc["e1", "color_id"] == "5"
    )
    assert {p["calendarId"] for p in giro.servizio.chiamate} == {
        "titolare@casfinta.example",
        "calfint@group.example",
    }


def test_senza_l_opzione_il_giro_non_cambia_strada(giro, monkeypatch):
    ""
    monkeypatch.setattr(sys, "argv", ["ca-l0-download.py"])
    with pytest.raises(SystemExit):
        giro.ca.main()
    stato = json.loads((giro.cal / "stato-giro.json").read_text())
    assert stato["caselle"]["privata"]["esito"] == "accesso"
    assert "AssertionError" in stato["caselle"]["privata"]["motivo"]


def test_lo_stato_si_chiude_anche_se_il_giro_muore(giro, monkeypatch):
    def rotto(*a, **k):
        raise RuntimeError("disco pieno")

    monkeypatch.setattr(giro.ca, "events_to_parquet", rotto)
    monkeypatch.setattr(giro.ca, "merge_events_incremental", rotto)
    monkeypatch.setattr(sys, "argv", ["ca-l0-download.py", "--senza-login"])
    with pytest.raises(RuntimeError):
        giro.ca.main()
    stato = json.loads((giro.cal / "stato-giro.json").read_text())
    assert stato["in_corso"] is False and stato["uscita"] == 1


def test_un_calendario_che_fallisce_lo_dice(giro, monkeypatch):
    vecchio = giro.servizio.events

    def eventi():
        lista = vecchio()

        def con_errore(**p):
            if p["calendarId"] == "calfint@group.example":
                return _Esegui(RuntimeError("quota"))
            return lista.list(**p)

        return SimpleNamespace(list=con_errore)

    monkeypatch.setattr(giro.servizio, "events", eventi)
    monkeypatch.setattr(
        sys, "argv", ["ca-l0-download.py", "--senza-login", "--account", "casfinta"]
    )
    with pytest.raises(SystemExit):
        giro.ca.main()
    stato = json.loads((giro.cal / "stato-giro.json").read_text())
    assert (
        stato["caselle"]["casfinta"]["esito"] == "errore"
        and "quota" in stato["caselle"]["casfinta"]["motivo"]
    )
    assert stato["caselle"]["casfinta"]["eventi"] == 1, "the other calendar arrived"
    assert giro.marche == []


def test_l_elenco_non_scrive_lo_stato(giro, monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["ca-l0-download.py", "--list", "--senza-login", "--account", "casfinta"]
    )
    giro.ca.main()
    assert "=== casfinta" in capsys.readouterr().out
    assert (
        not (giro.cal / "stato-giro.json").exists()
        and not (giro.cal / "casfinta" / "calendari.json").exists()
    )

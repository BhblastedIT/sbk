""


from __future__ import annotations

import datetime as dt
import importlib.util
from pathlib import Path

_F = Path(__file__).resolve().parents[2] / "tools" / "plaud" / "pl_contesto.py"
_spec = importlib.util.spec_from_file_location("pl_contesto", _F)
pc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pc)

T = dt.datetime


def _ev(a, b, titolo, luogo="", call=False):
    return {"a": a, "b": b, "titolo": titolo, "luogo": luogo, "call": call}


ORARI = [
    _ev(T(2026, 11, 19, 8, 55), T(2026, 11, 19, 10, 0), "Trip Cittalfa-Cibe, Train 0000, Coach 1"),
    _ev(T(2026, 11, 21, 9, 0), T(2026, 11, 21, 9, 30), "Task manager"),
    _ev(T(2026, 11, 21, 11, 0), T(2026, 11, 21, 12, 0), "Pranzo"),
    _ev(T(2026, 11, 21, 15, 0), T(2026, 11, 21, 16, 0), "Visita", "Cittalfa, sede"),
    _ev(T(2026, 11, 21, 18, 0), T(2026, 11, 21, 18, 30), "Call Personauno", call=True),
]
INTERI = [
    {"titolo": "Acme in presenza", "da": dt.date(2026, 11, 20), "a": dt.date(2026, 11, 22)},
    {"titolo": "Viaggio vecchio", "da": dt.date(2026, 11, 1), "a": dt.date(2026, 11, 3)},
]


def test_la_giornata_tiene_quello_che_dice_dove_eri():
    c = pc.contesto_di(T(2026, 11, 21, 11, 30), 52, ORARI, INTERI)

    assert [(g["ora"], g["titolo"], g["durante"]) for g in c["giornata"]] == [
        ("11:00", "Pranzo", True),
        ("15:00", "Visita", False),
        ("18:00", "Call Personauno", False),
    ]
    assert c["periodo"] == ["Acme in presenza"]
    assert c["viaggio"] == {"giorno": "2026-11-19", "ora": "08:55", "titolo": "Trip Cittalfa-Cibe"}


def test_un_viaggio_di_piu_di_tre_giorni_prima_non_conta():
    c = pc.contesto_di(T(2026, 11, 23, 10, 0), 30, ORARI, INTERI)
    assert c == {"giornata": [], "periodo": [], "viaggio": None}


def test_raccogli_salta_le_registrazioni_senza_ora():
    q = {
        "registrazioni": [
            {"id": "a", "inizio": "2026-11-21T11:30", "durata_min": 10},
            {"id": "b", "inizio": None},
        ]
    }
    doc = pc.raccogli(q, ORARI, INTERI)
    assert list(doc["registrazioni"]) == ["a"] and doc["totali"] == {
        "registrazioni": 1,
        "con_contesto": 1,
    }


def test_i_periodi_che_non_dicono_dove_eri_si_scartano():
    assert pc.PERIODO_NO.search("Happy birthday!") and pc.PERIODO_NO.search(
        "🎯 OKRs 2025 -> OKRs Q3 CYCLE"
    )
    assert pc.PERIODO_NO.search("Office") and not pc.PERIODO_NO.search("Acme in presenza")
    assert pc.LUOGO_CALL.search(
        "Google Meet (istruzioni)".replace("Google Meet", "https://meet.google.com/x")
    )

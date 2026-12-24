""







from __future__ import annotations

import datetime

import pytest
from sb_pagine_finte import carica, in_inglese, per_id, riga, scrivi_registro

GIOVEDI = datetime.date(2026, 12, 3)


@pytest.fixture
def m(tmp_path, monkeypatch):
    return carica(tmp_path, monkeypatch)


def _g(m, giorno, oggi=GIOVEDI):
    return m._gruppo_tempo(giorno, oggi)


def test_un_giovedi_in_inglese(m, monkeypatch):
    in_inglese(m, monkeypatch)
    d = datetime.date
    attesi = {
        d(2026, 12, 3): "Today",
        d(2026, 12, 2): "Yesterday",
        d(2026, 11, 30): "This week",
        d(2026, 11, 29): "Last week",
        d(2026, 11, 23): "Last week",
        d(2026, 11, 22): "Week of November 16",
        d(2026, 11, 16): "Week of November 16",
        d(2026, 11, 2): "Week of November 2",
        d(2026, 11, 1): "Week of October 26",
        d(2026, 10, 31): "October",
        d(2026, 8, 20): "August",
        d(2025, 12, 31): "December 2025",
    }
    for giorno, titolo in attesi.items():
        assert _g(m, giorno)[1] == titolo, giorno
    assert m._gruppo_tempo(None, GIOVEDI) == (m.ORDINE_IN_FONDO, "No date")
    assert not any(t.startswith("W") and t[1:2].isdigit() for t in attesi.values())


def test_l_ordine_e_uguale_dentro_il_gruppo_e_cresce_coi_gruppi(m):
    d = datetime.date
    assert _g(m, d(2026, 11, 22))[0] == _g(m, d(2026, 11, 16))[0]
    assert _g(m, d(2026, 10, 31))[0] == _g(m, d(2026, 10, 1))[0]
    giorni = [
        d(2026, 12, 3),
        d(2026, 12, 2),
        d(2026, 11, 30),
        d(2026, 11, 25),
        d(2026, 11, 18),
        d(2026, 11, 1),
        d(2026, 10, 5),
        d(2025, 12, 31),
    ]
    ordini = [_g(m, g)[0] for g in giorni]
    assert ordini == sorted(ordini) and len(set(ordini)) == len(ordini)


def test_un_lunedi_e_il_primo_dell_anno(m, monkeypatch):
    in_inglese(m, monkeypatch)
    lunedi = datetime.date(2026, 12, 7)
    assert _g(m, datetime.date(2026, 12, 6), lunedi)[1] == "Yesterday"
    assert _g(m, datetime.date(2026, 12, 5), lunedi)[1] == "Last week"
    capodanno = datetime.date(2027, 1, 1)

    assert _g(m, datetime.date(2026, 12, 1), capodanno)[1] == "Week of November 30"
    assert _g(m, datetime.date(2026, 11, 29), capodanno)[1] == "November 2026"


def test_in_italiano(m, monkeypatch):
    in_inglese(m, monkeypatch, False)
    assert _g(m, datetime.date(2026, 11, 18))[1] == "Settimana del 16 novembre"
    assert _g(m, datetime.date(2026, 11, 25))[1] == "La settimana scorsa"
    assert _g(m, datetime.date(2026, 10, 5))[1] == "Ottobre"


def test_i_campi_vecchi_restano_e_i_nuovi_ci_sono(m):
    scrivi_registro(m, [riga("a", "A", "2026-11-18T10:00:00Z")])
    p = per_id(m.stato())["a"]
    assert {"gruppo_data", "ordine_data", "gruppo_tempo", "ordine_tempo"} <= set(p)


def test_i_mesi_in_inglese(m, monkeypatch):
    in_inglese(m, monkeypatch)
    anno = datetime.date.today().year
    d = datetime.datetime(anno, 11, 13, 9, 5).astimezone()
    if d.date() >= datetime.date.today() - datetime.timedelta(days=1):
        d = d.replace(month=2)
    mese, mese_it = ("November", "novembre") if d.month == 11 else ("February", "febbraio")
    assert m._quando_testo(d) == f"{mese} 13"
    assert m._del(d) == f"from {mese} 13 at 09:05"
    assert m._quando_breve(d) == f"{mese[:3]} 13"
    in_inglese(m, monkeypatch, False)
    assert m._quando_testo(d) == f"il 13 {mese_it}"
    assert m._quando_breve(d) == f"13 {mese_it[:3]}"

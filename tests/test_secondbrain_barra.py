""







from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location("sb_app", ROOT / "tools/secondbrain/sb-app.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app"] = mod
    spec.loader.exec_module(mod)
    return mod


def _ieri_alle_0102() -> str:
    return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%dT01:02:00")


def _giro(nome: str, esito: str, **altro) -> dict:
    return {"inizio": _ieri_alle_0102(), "nome": nome, "esito": esito, **altro}


@pytest.mark.parametrize(
    ("nome", "esito", "simbolo", "salute", "frase"),
    [
        ("full run", "finito", "spunta", "ok", "Ultimo full run ieri alle 01:02"),
        (
            "full run",
            "incompleto",
            "attenzione",
            "attenzione",
            "Ultimo full run ieri alle 01:02, incompleto",
        ),
        (
            "scarico",
            "finito",
            "pallino",
            "neutra",
            "Ultimo scarico ieri alle 01:02, senza rilettura",
        ),
        (
            "full run",
            "non_finito",
            "attenzione",
            "attenzione",
            "Ultimo full run ieri alle 01:02, non finito",
        ),
        (
            "full run",
            "interrotto",
            "attenzione",
            "attenzione",
            "Ultimo full run ieri alle 01:02, interrotto",
        ),
        (
            "full run",
            "fermato",
            "fermato",
            "neutra",

            "Ultimo full run ieri alle 01:02, fermato",
        ),
        (
            "scarico",
            "incompleto",
            "attenzione",
            "attenzione",
            "Ultimo scarico ieri alle 01:02, incompleto",
        ),
    ],
)
def test_la_pillola_dice_com_e_finito_con_una_frase_sola(app, nome, esito, simbolo, salute, frase):
    c = app._capsula(_giro(nome, esito))
    assert (c["simbolo"], c["salute"], c["frase"]) == (simbolo, salute, frase)


def test_mai_un_full_run_e_niente_in_corso_non_c_e_piu(app):
    c = app._capsula(None)
    assert c["frase"] == "Nessun full run ancora" and c["simbolo"] == "mai"
    for g in (None, _giro("full run", "finito"), _giro("scarico", "finito")):
        tutto = " ".join(str(v) for v in app._capsula(g).values())
        assert "Niente in corso" not in tutto


def test_lo_scarico_senza_rilettura_non_e_verde(app):
    ""
    assert app._capsula(_giro("scarico", "finito"))["salute"] != "ok"


def test_l_aiuto_dice_da_quando_e_le_frasi_del_run(app):
    c = app._capsula(
        _giro("full run", "finito", ultima_volta="L'ultimo full run è partito ieri alle 01:02.")
    )
    assert c["aiuto"].startswith("L'ultimo full run è partito ieri alle 01:02.")
    assert "(⌘J)" in c["aiuto_run"] and "(⌘J)" in c["aiuto_terminale"] and c["da_terminale"]


def test_le_due_conferme_si_dicono_e_il_bottone_non_ha_il_prezzo(app):
    t = app.P.COMPLETA
    assert t["bottone"] == "Completa" and "$" not in t["bottone"]
    assert t["sottotitolo"].startswith("Conferma 1 di 2.") and t["sottotitolo_tutto"].startswith(
        "Conferma 1 di 2."
    )
    assert t["conferma_messaggio"].startswith("Conferma 2 di 2.")


    for chiave in ("avanti", "conferma_si", "conferma_titolo"):
        assert "{cifra}" not in t[chiave] and "$" not in t[chiave]
        assert "spend" not in t[chiave].lower()


def test_le_parole_della_barra_passano_la_guardia(app):
    parole = [
        (d, x)
        for d, x in app.parole_del_motore()
        if d.startswith(("sb_parole.CAPSULA", "sb_parole.COMPLETA"))
    ]
    assert len(parole) == len(app.P.CAPSULA) + len(app.P.COMPLETA)
    assert app.problemi_parole_motore(parole) == []

    assert any(d.startswith("sb_pagine.TESTI") for d, _ in app.parole_del_motore())

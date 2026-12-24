""






from __future__ import annotations

import json
import os
import subprocess
import sys
import unicodedata

import pytest
from sb_pagine_finte import DATI, MOTORE, MOTORE_VELOCE, ambiente, prepara, riga


def _registro(env: dict, righe: list) -> None:
    with open(os.path.join(env["SB_PAGINE_BASE"], "registro.jsonl"), "w", encoding="utf-8") as fh:
        for r in righe:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


@pytest.fixture
def env(tmp_path):
    prepara(str(tmp_path))
    e = {**os.environ, **ambiente(str(tmp_path)), "PYTHONDONTWRITEBYTECODE": "1"}
    _registro(
        e,
        [
            riga(
                "a",
                "Prima pagina",
                "2026-12-01T10:00:00Z",
                principale=f"{DATI}/work/acme/prezzi/a.html",
                come="letto dalla sessione nel momento della pubblicazione",
            ),
            riga(
                "b",
                "Seconda pagina",
                "2026-11-30T10:00:00Z",
                principale=f"{DATI}/work/acme/prezzi/b.html",
                come_chiave="stessa_galleria",
                come_dati={"pagina": "a"},
            ),
        ],
    )
    return e


def _gesto(env, *argv, lingua="it", veloce=False):
    cmd = (
        [sys.executable, MOTORE_VELOCE, "pagine-gesto", *argv]
        if veloce
        else [sys.executable, MOTORE, "gesto", *argv]
    )
    out = subprocess.run(
        cmd, env={**env, "SB_LINGUA": lingua}, capture_output=True, text=True, timeout=60
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_il_gesto_dal_processo_torna_l_elenco_con_l_esito(env):
    out = _gesto(env, "fissa", "a")
    assert out["esito"]["ok"] is True
    assert {p["id"]: p["fissata"] for p in out["pagine"]} == {"a": True, "b": False}
    assert out["organizzazioni"][0]["id"] == "acme"


def test_un_tag_scomposto_arriva_composto(env):
    out = _gesto(env, "tag", "b", unicodedata.normalize("NFD", "Novità"))
    assert out["tag_noti"] == [{"nome": "Novità", "pagine": 1}]


def test_le_parole_nella_lingua_dell_app(env):
    en = _gesto(env, "nascondi", "b", lingua="en")
    assert en["testi"]["fissa"] == "Pin to top" and en["testi"]["nascoste"] == "{n} hidden"
    it = _gesto(env, "mostra", "b", lingua="it")
    assert it["testi"]["fissa"] != "Pin to top"


def test_la_frase_su_come_si_sa_l_account_segue_la_lingua(env):
    en = {p["id"]: p for p in _gesto(env, "sfissa", "a", lingua="en")["pagine"]}

    assert en["a"]["come_chiave"] == "sessione_al_momento"

    assert en["a"]["frase_come"] == "The page opens online with this account."

    assert en["b"]["frase_come"].endswith("“Prima pagina”")
    it = {p["id"]: p for p in _gesto(env, "sfissa", "a", lingua="it")["pagine"]}
    assert it["a"]["frase_come"] == "Online la pagina si apre con questo account."


def test_un_verbo_sconosciuto_non_scrive_niente(env):
    out = _gesto(env, "cancella", "a")
    assert out["esito"]["ok"] is False and out["esito"]["frase"]
    assert not os.path.exists(os.path.join(env["SB_PAGINE_SCELTE"], "scelte.json"))


def test_il_motore_veloce_porta_il_gesto(env):
    ""
    out = _gesto(env, "fissa", "a", veloce=True)
    assert out["esito"]["ok"] is True
    assert {p["id"]: p["fissata"] for p in out["pagine"]} == {"a": True, "b": False}
    elenco = subprocess.run(
        [sys.executable, MOTORE_VELOCE, "pagine"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert "esito" not in json.loads(elenco.stdout)

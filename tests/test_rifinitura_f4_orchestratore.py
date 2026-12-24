""


import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SWIFT = ROOT / "tools" / "secondbrain" / "app" / "Sources" / "SecondBrain"
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))


def _parole(monkeypatch, lingua):
    monkeypatch.setenv("SB_LINGUA", lingua)
    sys.modules.pop("sb_parole", None)
    return importlib.import_module("sb_parole")


def test_il_ripiego_del_menu_dice_il_nome_del_run_dell_app():
    testo = (SWIFT / "App.swift").read_text(encoding="utf-8")
    assert "Full run complete…" not in testo
    assert "Complete full run…" in testo


@pytest.mark.parametrize("lingua,una", [("en", "once"), ("it", "una volta")])
def test_il_guardiano_intervenuto_una_volta_ha_la_sua_frase(monkeypatch, lingua, una):
    P = _parole(monkeypatch, lingua)
    for chiave in ("interventi_1_quota", "interventi_1_pericolo"):
        frase = P.PAGINE_DATI[chiave]
        assert una in frase and "{" not in frase and ":" not in frase, (chiave, frase)
    sys.modules.pop("sb_parole", None)


def test_lo_swift_usa_la_frase_di_una_volta():
    testo = (SWIFT / "PaginaStrumenti.swift").read_text(encoding="utf-8")
    assert (
        'tot == 1, let f = ParoleDati.frase(g.per_quota == 1 ? "interventi_1_quota" : "interventi_1_pericolo")'
        in testo
    )


def test_il_giro_vecchio_delle_regole_del_mac_non_si_chiama_run(monkeypatch):
    P = _parole(monkeypatch, "en")
    assert P.PAGINE_DATI["regole_mac_vecchia"] == "The last check is more than an hour old."
    sys.modules.pop("sb_parole", None)

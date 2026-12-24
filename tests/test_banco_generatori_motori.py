""












import importlib.util
import re
import types
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
BANCO = RADICE / "tools" / "secondbrain" / "banco"


def _carica(nome: str):
    spec = importlib.util.spec_from_file_location(f"banco_motori_{nome}", BANCO / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


PAGINE = _carica("fa_pagine_banco")
PROGETTI = _carica("fa_progetti_banco")
FRASE = "Re-reads the list and looks for pages made by older sessions, which do not register them on their own."


def _sostituisci(testo: str, vietati: list[str]) -> str:
    ""
    for nome in vietati:
        if nome != Path.home().name:
            testo = re.sub(rf"\b{re.escape(nome)}\b", "Account A", testo, flags=re.I)
    return testo


def test_sul_motore_con_piu_account_i_nomi_da_togliere_sono_quelli_di_prima():
    motore = types.SimpleNamespace(
        SNAPSHOT="/finta/istantanea.json",
        ACCOUNT_PRINCIPALE="acct-finto",
        NOMI_PARTENZA={
            "organizzazioni": {
                "personal": {"it": "Personale", "en": "Personal"},
                "org-finta": {"it": "Org Finta", "en": "Org Finta"},
            },
            "account": {"acct-finto": {"it": "Studio Finto", "en": "Studio Finto"}},
        },
    )
    assert PAGINE._vietati(motore) == sorted(
        {Path.home().name, "acct-finto", "org-finta", "Org Finta", "Studio Finto"}
    )


def test_sul_motore_con_l_account_unico_la_parola_fissa_non_si_toglie():
    motore = types.SimpleNamespace(ACCOUNT_PRINCIPALE="own")
    assert PAGINE._vietati(motore) == [Path.home().name]
    assert _sostituisci(FRASE, PAGINE._vietati(motore)) == FRASE


def test_il_controllo_vede_la_frase_rotta_di_prima():
    ""
    assert _sostituisci(FRASE, [Path.home().name, "own"]).endswith("on their Account A.")


def test_un_nome_vuoto_non_entra_mai():
    motore = types.SimpleNamespace(
        SNAPSHOT="",
        ACCOUNT_PRINCIPALE="",
        NOMI_PARTENZA={
            "organizzazioni": {"personal": {"it": "Personale", "en": "Personal"}},
            "account": {},
        },
    )
    assert "" not in PAGINE._vietati(motore)
    assert _sostituisci(FRASE, PAGINE._vietati(motore)) == FRASE

    assert _sostituisci("on their own", ["", Path.home().name]).count("Account A") >= 3


def test_i_posti_obbligatori_li_ha_ogni_motore():
    assert PAGINE._POSTI_SEMPRE == ("BASE", "REGISTRO", "ERRORI")
    assert set(PAGINE._POSTI_SE_CI_SONO) == {
        "SNAPSHOT",
        "NOMI",
        "SCELTE",
        "NOMI_POSTI",
        "ORGANIZZAZIONI",
    }


def test_la_fonte_detta_ha_le_virgolette_basse_e_la_data():

    for frase in (f"mettilo P{livello}" for livello in range(4)):
        assert PROGETTI._detta(frase) == f"«{frase}» la persona, 2026-12-08"

    assert re.fullmatch(
        r"«[^«»]*\w[^«»]*» .*\d{4}-\d{2}-\d{2}", PROGETTI._detta("the new site online")
    )

""




from __future__ import annotations

import dataclasses
import sys
from collections import namedtuple
from pathlib import Path

import pytest

CARTELLA = Path(__file__).resolve().parent.parent / "tools" / "secondbrain"
if str(CARTELLA) not in sys.path:
    sys.path.append(str(CARTELLA))

import sb_lingua  # noqa: E402
from sb_lingua import Coppie, campo, con_lingua, scegli, t  # noqa: E402

_STADI: Coppie = {
    "l0": (
        ("Scarica le fonti", "Source download"),
        ("Porta i dati nuovi.", "Brings the new data."),
    ),
    "l1": ("Pulisci", "Clean"),
    "numero": 3,
    "vuota": None,
    "elenco": [("uno", "one"), ("due", "two")],
    "annidata": {"titolo": ("Titolo", "Title"), "ordine": 2, "parole": ("Parole", "Words")},
    "full": ("Full run", "Full run"),
}


def test_scegli_tiene_chiavi_e_ordine_e_prende_la_meta():
    it = scegli(_STADI, "it")
    en = scegli(_STADI, "en")
    assert list(it) == list(_STADI) == list(en)
    assert it["l0"] == ("Scarica le fonti", "Porta i dati nuovi.")
    assert en["l0"] == ("Source download", "Brings the new data.")
    assert it["l1"] == "Pulisci" and en["l1"] == "Clean"
    assert it["numero"] == 3 and it["vuota"] is None
    assert it["elenco"] == ["uno", "due"] and en["elenco"] == ["one", "two"]
    assert it["annidata"] == {"titolo": "Titolo", "ordine": 2, "parole": "Parole"}
    assert list(en["annidata"]) == ["titolo", "ordine", "parole"]
    assert it["full"] == en["full"] == "Full run"

    assert _STADI["l1"] == ("Pulisci", "Clean")


def test_scegli_senza_lingua_segue_la_lingua_di_adesso():
    with con_lingua("en"):
        assert scegli(_STADI)["l1"] == "Clean"
    with con_lingua("it"):
        assert scegli(_STADI)["l1"] == "Pulisci"


def test_scegli_namedtuple_e_dataclass():
    Voce = namedtuple("Voce", "nome aiuto")

    @dataclasses.dataclass(frozen=True)
    class Errore:
        id: str
        causa: tuple
        firma: str = "regex che resta"

    tabella: Coppie = {
        "a": Voce(("Nome", "Name"), ("Aiuto", "Help")),
        "b": Voce("solo", "dato"),
        "c": Errore("E1", ("La causa", "The cause")),
    }
    it, en = scegli(tabella, "it"), scegli(tabella, "en")
    assert (
        isinstance(it["a"], Voce)
        and it["a"] == Voce("Nome", "Aiuto")
        and en["a"] == Voce("Name", "Help")
    )

    assert it["b"] == Voce("solo", "dato") and en["b"] == Voce("solo", "dato")
    assert it["c"] == Errore("E1", "La causa") and en["c"] == Errore("E1", "The cause")
    assert tabella["c"].causa == ("La causa", "The cause")


_TESTI: Coppie = {
    "conto": ("{n} spunti da {fonte}", "{n} ideas from {fonte}"),
    "graffa": ("una { sola", "a lone {"),
    "doppie": ("{{letterale}}", "{{literal}}"),
    "formato": ("{n:,} righe", "{n:,} rows"),
    "struttura": (("Uno", "One"), ("Due", "Two")),
}


def test_t_riempie_i_segnaposti_nelle_due_lingue():
    assert t(_TESTI, "conto", "it", n=3, fonte="Plaud") == "3 spunti da Plaud"
    assert t(_TESTI, "conto", "en", n=3, fonte="Plaud") == "3 ideas from Plaud"

    assert t(_TESTI, "conto", "it", n=3) == "3 spunti da {fonte}"
    assert t(_TESTI, "doppie", "it") == "{letterale}"
    with con_lingua("en"):
        assert t(_TESTI, "conto", n=1, fonte="Attio") == "1 ideas from Attio"


def test_t_non_cade_mai(capsys):
    sb_lingua._MANCANTI_DETTE.discard("non-c-e")
    assert t(_TESTI, "non-c-e", "it") == ""
    assert t(_TESTI, "non-c-e", "en", riserva=("Riserva {x}", "Fallback {x}"), x=2) == "Fallback 2"
    assert t(_TESTI, "non-c-e", "it", riserva=("Riserva {x}", "Fallback {x}"), x=2) == "Riserva 2"
    err = capsys.readouterr().err

    assert err.count("non-c-e") == 1 and "sb_lingua" in err

    assert t(_TESTI, "graffa", "it") == "una { sola"
    assert t(_TESTI, "formato", "it", n="tre") == "{n:,} righe"
    assert t(_TESTI, "formato", "it", n=2012) == "2,012 righe"

    assert t(_TESTI, "struttura", "en") == ("One", "Two")





_EN_VUOTO = ""
_EN_SPAZI = "   "


@pytest.mark.parametrize(
    ("dato", "lingua", "atteso"),
    [
        ({"nome": "Pulizia", "nome_en": "Cleaning"}, "en", "Cleaning"),
        ({"nome": "Pulizia", "nome_en": "Cleaning"}, "it", "Pulizia"),
        ({"nome": "Pulizia", "nome_en": _EN_VUOTO}, "en", "Pulizia"),
        ({"nome": "Pulizia", "nome_en": _EN_SPAZI}, "en", "Pulizia"),
        ({"nome": "Pulizia", "nome_en": None}, "en", "Pulizia"),
        ({"nome": "Pulizia"}, "en", "Pulizia"),
        ({"nome": ["a"], "nome_en": ["b"]}, "en", ["b"]),
        ({"nome": ["a"], "nome_en": []}, "en", ["a"]),
        ({}, "en", None),
    ],
)
def test_campo(dato, lingua, atteso):
    assert campo(dato, "nome", lingua) == atteso


def test_campo_predefinito_e_lingua_di_adesso():
    assert campo({}, "nome", "it", predefinito="-") == "-"
    with con_lingua("en"):
        assert campo({"nome": "Pulizia", "nome_en": "Cleaning"}, "nome") == "Cleaning"
    with con_lingua("it"):
        assert campo({"nome": "Pulizia", "nome_en": "Cleaning"}, "nome") == "Pulizia"


def test_coppie_e_un_dizionario():
    assert Coppie is dict
    assert isinstance(_STADI, Coppie)

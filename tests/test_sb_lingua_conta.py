""




from __future__ import annotations

import sys
from pathlib import Path

import pytest

CARTELLA = Path(__file__).resolve().parent.parent / "tools" / "secondbrain"
if str(CARTELLA) not in sys.path:
    sys.path.append(str(CARTELLA))

from sb_lingua import Coppie, con_lingua, conta  # noqa: E402

_T: Coppie = {
    "domande_uno": ("Una domanda per te", "One question for you"),
    "domande_n": ("{n} domande per te", "{n} questions for you"),
    "righe": ("{n} righe in {dove}", "{n} rows in {dove}"),
    "minuti_n": ("{minuti} minuti di voce", "{minuti} minutes of voice"),
}


@pytest.mark.parametrize(
    ("chiave", "n", "lingua", "atteso"),
    [
        ("domande_n", 1, "it", "Una domanda per te"),
        ("domande_n", 1, "en", "One question for you"),
        ("domande_n", 2, "it", "2 domande per te"),
        ("domande_n", 2012, "it", "2.012 domande per te"),
        ("domande_n", 2012, "en", "2,012 questions for you"),
        ("domande_n", 0, "it", "0 domande per te"),
        ("righe", 1, "it", "1 righe in {dove}"),
        ("righe", 1500, "en", "1,500 rows in {dove}"),
    ],
)
def test_conta(chiave, n, lingua, atteso):
    assert conta(_T, chiave, n, lingua) == atteso


def test_conta_segnaposto_riserva_e_lingua_di_adesso():
    assert conta(_T, "minuti_n", 12, "it", segnaposto="minuti") == "12 minuti di voce"
    assert conta(_T, "righe", 3, "it", dove="Posta") == "3 righe in Posta"

    assert conta(_T, "righe", 3, "it", n="tre", dove="Posta") == "tre righe in Posta"
    assert conta(_T, "non-c-e_n", 4, "en", riserva=("{n} cose", "{n} things")) == "4 things"
    with con_lingua("en"):
        assert conta(_T, "domande_n", 3) == "3 questions for you"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_uguale_a_conta_di_sb_audio_testi(lingua):
    ""

    import sb_audio_testi as T

    chiavi = sorted(
        {k for k in T.TESTI if k.endswith("_n")}
        | {k[: -len("_uno")] for k in T.TESTI if k.endswith("_uno")}
    )
    assert len(chiavi) > 10
    for k in chiavi:
        if k not in T.TESTI:
            continue
        for n in (0, 1, 2, 11, 1500, 2012):
            atteso = T.conta(k, n, lingua)
            nome = T._SEGNAPOSTO_NUMERO.get(k, "n")
            assert conta(T.TESTI, k, n, lingua, segnaposto=nome) == atteso, (k, n, lingua)

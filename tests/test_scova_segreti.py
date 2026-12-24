""



























from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "tools") not in sys.path:
    sys.path.insert(0, str(REPO / "tools"))

SCOVA = REPO / "tools" / "security" / "sc-scova-segreti.py"


@pytest.fixture(scope="module")
def sc():
    spec = importlib.util.spec_from_file_location("sc_test", SCOVA)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sc_test"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def foglio_a_due_schede(tmp_path):
    ""
    pd = pytest.importorskip("pandas")
    pytest.importorskip("openpyxl")
    f = tmp_path / "due-schede.xlsx"
    with pd.ExcelWriter(f) as w:
        pd.DataFrame({"Societa": ["Alfa", "Beta"], "Note": ["x", "y"]}).to_excel(
            w, sheet_name="Panoramica", index=False
        )
        pd.DataFrame(
            {
                "Banca": ["Uno", "Due", "Tre"],
                "Login portale": ["a", "b", "c"],
                "Password banca": ["…", "…", "…"],
                "2FA": ["si", "si", "no"],
            }
        ).to_excel(w, sheet_name="Accessi banche", index=False)
    return f


def test_legge_tutte_le_schede_non_la_prima(sc, foglio_a_due_schede):
    v = sc.esamina(foglio_a_due_schede)
    assert v is not None, "the sheet with the passwords in the second tab was not seen"
    assert "password" in v["tipi_nelle_intestazioni"], (
        f"the passwords are in the SECOND tab and were not seen: {v}"
    )
    assert "otp" in v["tipi_nelle_intestazioni"], (
        "the 2FA column is in the second tab: without reading it the second factor "
        "stays invisible, and that is what happened on the real file"
    )


def test_le_righe_contano_tutte_le_schede(sc, foglio_a_due_schede):
    ""
    v = sc.esamina(foglio_a_due_schede)
    assert v["righe"] == 5, (
        f"counted {v['righe']} rows instead of 5 (2 in the first tab + 3 in the second): "
        "the count stops at a single tab"
    )


def test_il_nome_della_scheda_conta_come_intestazione(sc, foglio_a_due_schede):
    ""
    testo = SCOVA.read_text(encoding="utf-8")
    i = testo.index("def _righe_excel(")
    corpo = testo[i : testo.index("\ndef ", i + 10)]
    assert "sheet_name=None" in corpo, (
        "`read_excel` senza `sheet_name=None` legge solo la prima scheda: e' la riga "
        "che ha fatto vedere il 10% dell'archivio bancario del gruppo"
    )
    assert "intest.append(str(nome))" in corpo, "the sheet name does not get into the headers"


def test_i_confini_di_parola_valgono_per_TUTTE_le_parole(sc):
    ""








    assert sc._conta("specializzazione dei servizi", "pec") == 0
    assert sc._conta("accessibilita e usabilita", "accessi") == 0
    assert sc._conta("seed keyword per la campagna", "seed phrase") == 0

    assert sc._conta("colonna password del portale", "password") == 1
    assert sc._conta("elenco accessi banche", "accessi") == 1


def test_lo_strumento_non_puo_stampare_un_valore():
    ""





    testo = SCOVA.read_text(encoding="utf-8")
    i = testo.index('    return {\n        "percorso"')
    voce = testo[i : testo.index("    }", i)]
    for vietato in ("valore", "cella", "celle", "riga_testo", "contenuto", "corpo["):
        assert vietato not in voce, f"the result exposes `{vietato}`: it is a value, not a position"

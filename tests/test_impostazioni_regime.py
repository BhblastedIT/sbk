""




from __future__ import annotations

import ast
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import impostazioni_pipeline as IP  # noqa: E402

OGGI = datetime(2026, 12, 3, 14, 0)


@pytest.fixture(autouse=True)
def file_finto(tmp_path, monkeypatch):
    monkeypatch.setattr(IP, "FILE", tmp_path / "impostazioni-pipeline.json")
    return tmp_path / "impostazioni-pipeline.json"


def test_la_doppia_conferma_parte_accesa():
    assert IP.leggi()["run"]["doppia_conferma"] is True
    assert IP.frase("run") == "il full run chiede una seconda conferma"


def test_le_sezioni_nuove_non_arrivano_a_descrivi_di_default():
    ""
    di_difetto = {v["sezione"] for v in IP.descrivi()}
    assert not di_difetto & set(IP.SEZIONI_NUOVE)
    tutte = {v["sezione"] for v in IP.descrivi(tutte=True)}
    assert {"modelli", "run"} <= tutte
    assert [v["chiave"] for v in IP.descrivi("modelli")][0] == "mesi"

    assert set(IP.descrivi()[0]) == {
        "sezione",
        "chiave",
        "tipo",
        "nome",
        "unita",
        "valore",
        "partenza",
        "minimo",
        "massimo",
        "spiegazione",
        "cambiata",
    }


def test_le_soglie_nuove_hanno_le_due_lingue():
    nuove = [v for v in IP.descrivi(tutte=True) if v["sezione"] in ("modelli", "run")]




    quante = 1 + len(IP.STADI_REGIME) + len(IP.FONTI_REGIME) + 1 + 1 + 2 + 1
    assert "tempo_temi_ore" in {v["chiave"] for v in nuove if v["sezione"] == "modelli"}
    assert len(nuove) == quante
    for v in nuove:
        assert v["nome"] and v["nome_en"] and v["spiegazione"] and v["spiegazione_en"], v["chiave"]
        assert v["sezione_nome"] and v["sezione_nome_en"]
        assert ":" not in v["spiegazione"] and "—" not in v["spiegazione"]
    avanzate = {v["chiave"] for v in nuove if v["avanzata"]}
    assert "mesi" not in avanzate and "mesi_gdrive" in avanzate and "mesi_l3_extract" in avanzate


def test_il_pavimento_per_stadio_e_per_fonte():
    assert IP.imposta("modelli", "mesi_l3_extract_rel", 3) == (True, "")
    assert IP.imposta("modelli", "mesi_gdrive", 6) == (True, "")
    rel = IP.pavimento("l3_extract_rel", OGGI)
    assert rel["plaud"] == "2026-09-03"
    assert rel["gdrive"] == "2026-06-03"
    dec = IP.pavimento("l3_extract", OGGI)
    assert dec["plaud"] == "2025-12-03" and dec["gdrive"] == "2026-06-03"
    assert IP.argomenti_pavimento("l3_extract_rel", OGGI) == [
        "--dal",
        "2026-09-03",
        "--dal-fonte",
        "gdrive=2026-06-03",
    ]


def test_meno_uno_vuol_dire_come_sopra():
    assert IP.leggi()["modelli"]["mesi_gdrive"] == -1
    assert set(IP.pavimento("l3_extract", OGGI).values()) == {"2025-12-03"}
    assert IP.argomenti_pavimento("l3_extract", OGGI) == ["--dal", "2025-12-03"]


def test_zero_vuol_dire_tutti():
    IP.imposta("modelli", "mesi", 0)
    assert set(IP.pavimento("l3_extract", OGGI).values()) == {None}
    assert IP.argomenti_pavimento("l3_extract", OGGI) == []
    IP.imposta("modelli", "mesi_email", 2)
    assert IP.argomenti_pavimento("l3_extract", OGGI) == ["--dal-fonte", "email=2026-10-03"]
    IP.imposta("modelli", "mesi", 12)
    IP.imposta("modelli", "mesi_email", 0)
    assert IP.argomenti_pavimento("l3_extract", OGGI) == [
        "--dal",
        "2025-12-03",
        "--dal-fonte",
        "email=tutto",
    ]
    assert "Email tutti" in IP.frase("modelli")


def test_i_mesi_sono_di_calendario_e_il_giorno_che_manca_e_l_ultimo():
    assert IP._mesi_indietro(datetime(2026, 3, 31), 1) == "2026-02-28"
    assert IP._mesi_indietro(datetime(2026, 1, 15), 1) == "2025-12-15"
    assert IP._mesi_indietro(datetime(2026, 12, 3), 12) == "2025-12-03"


def test_un_valore_fuori_dai_limiti_non_si_scrive():
    ok, perche = IP.imposta("modelli", "mesi", 121)
    assert not ok and "120" in perche
    assert IP.imposta("modelli", "mesi_gdrive", -2)[0] is False


def _lista_nel_sorgente(percorso: Path, nome: str) -> set[str]:
    albero = ast.parse(percorso.read_text(encoding="utf-8"))
    for nodo in ast.walk(albero):
        if isinstance(nodo, ast.Assign) and any(getattr(t, "id", "") == nome for t in nodo.targets):
            return {e.value for e in nodo.value.elts}
    raise AssertionError(f"{nome} non trovato in {percorso.name}")


def test_le_fonti_del_regime_sono_quelle_dei_tre_stadi():
    cs = ROOT / "tools" / "cross-source"
    assert set(IP.FONTI_REGIME) == _lista_nel_sorgente(
        cs / "xs-l3-extract-relationships.py", "SOURCES"
    )
    assert set(IP.FONTI_REGIME) == _lista_nel_sorgente(cs / "xs-l3-extract.py", "ALL_SOURCES")
    assert set(IP.FONTI_REGIME) == _lista_nel_sorgente(cs / "xs-l3-deep-extract.py", "DEEP_SOURCES")





def test_il_tempo_dei_temi_parte_da_tre_ore_e_zero_lo_toglie():
    ""

    s = next(s for s in IP.SOGLIE if (s.sezione, s.chiave) == ("modelli", "tempo_temi_ore"))
    assert (s.partenza, s.minimo, s.massimo, s.vale) == (3, 0, 24, "step")
    assert s.nome and s.nome_en and s.spiegazione and s.spiegazione_en and s.unita_en == "hours"
    assert IP.tempo_dei_temi_s() == 3 * 3600
    assert IP.imposta("modelli", "tempo_temi_ore", 5)[0]
    assert IP.tempo_dei_temi_s() == 5 * 3600
    assert IP.imposta("modelli", "tempo_temi_ore", 0)[0]
    assert IP.tempo_dei_temi_s() is None
    assert not IP.imposta("modelli", "tempo_temi_ore", 25)[0]
    assert IP.tempo_dei_temi_s() is None, "un valore rifiutato non cambia quello scritto"


def test_la_frase_dei_modelli_dice_il_tempo_dei_temi_e_solo_i_mesi_come_eccezioni():
    ""

    atteso = (
        "i modelli leggono i testi degli ultimi 12 mesi, i temi delle riunioni al più 3 ore per run"
    )
    f = IP.frase("modelli")
    assert f == atteso, f
    IP.imposta("modelli", "tempo_temi_ore", 0)
    assert "temi delle riunioni" not in IP.frase("modelli")
    assert "progetti_prima_lettura" not in IP.frase("modelli")



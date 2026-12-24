""



import importlib
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

RADICE = Path(__file__).resolve().parents[1]
OGGI = datetime(2026, 11, 14, 10, 0)
ROMA = ZoneInfo("Europe/Rome")
G = 86_400_000


def ms(giorni: int, ora: int = 19) -> int:
    ""
    return int(OGGI.replace(hour=ora, minute=0, tzinfo=ROMA).timestamp() * 1000) + giorni * G


@pytest.fixture
def cose(monkeypatch):
    monkeypatch.setenv("SB_COSE_ADESSO", OGGI.isoformat())
    monkeypatch.syspath_prepend(str(RADICE / "tools/secondbrain"))
    sys.modules.pop("sb_cose", None)
    return importlib.import_module("sb_cose")


def test_la_meta_clickup_e_uscita(cose):
    ""
    for nome in ("LISTA", "API", "CARTELLA", "_api", "_chiave", "_leggi_clickup", "_copia", "_salva", "stato",
                 "fatta", "riapri", "data", "priorita", "stima", "davanti", "esegui", "_pagina"):
        assert not hasattr(cose, nome), nome
    testo = (RADICE / "tools/secondbrain/sb_cose.py").read_text(encoding="utf-8")
    assert "api.clickup.com" not in testo and "urllib" not in testo


def test_restano_gli_aiuti_che_il_motore_importa(cose):
    ""
    for nome in ("_adesso", "_area", "_da_ms", "_data_lunga", "_ferma", "_frase_scadenza", "_il", "_in_ms",
                 "_PALLINI", "_quando", "_quando_parole", "_scelte_data", "_titolo", "AREE_FORMA", "Errore",
                 "FUSO", "GIORNI", "MESI", "TESTI", "VELOCE"):
        assert hasattr(cose, nome), nome


def test_la_scadenza_a_parole(cose):
    oggi = cose._adesso()
    assert cose._frase_scadenza({"due_date": ms(1)}, oggi)[:2] == ("domani", "piana")
    assert cose._frase_scadenza({"due_date": ms(0)}, oggi)[:2] == ("oggi", "allarme")
    assert cose._frase_scadenza({"due_date": ms(-4)}, oggi)[:2] == (
        "scaduta da 4 giorni",
        "allarme",
    )
    assert cose._frase_scadenza({"due_date": ms(-1)}, oggi)[0] == "scaduta ieri"
    assert cose._frase_scadenza({"due_date": ms(-40)}, oggi)[1] == "spenta"
    assert cose._frase_scadenza({}, oggi) == ("", "vuota", "")
    assert cose._ferma({"due_date": ms(-8)}, oggi) and not cose._ferma({"due_date": ms(-7)}, oggi)


def test_il_giorno_non_cambia_col_mac_in_un_altro_fuso(cose, monkeypatch):
    import time

    monkeypatch.setenv("TZ", "Asia/Tokyo")
    time.tzset()
    try:

        assert cose._frase_scadenza({"due_date": ms(1)}, cose._adesso())[0] == "domani"
    finally:
        monkeypatch.delenv("TZ")
        time.tzset()


def test_giorno_sbagliato_e_un_errore_con_la_sua_frase(cose):
    with pytest.raises(cose.Errore) as e:
        cose._quando("32/13", cose._adesso())
    assert cose.TESTI[e.value.chiave] == "Quel giorno non l'ho capito."
    assert cose._quando("togli", cose._adesso()) is None


def test_lunedi_sparisce_quando_ripete_domani(cose, monkeypatch):
    monkeypatch.setenv("SB_COSE_ADESSO", datetime(2026, 11, 15, 10, 0).isoformat())
    assert [s["id"] for s in cose._scelte_data(cose._adesso())] == [
        "oggi",
        "domani",
        "settimana",
        "mese",
    ]


def test_fine_mese(cose, monkeypatch):
    monkeypatch.setenv("SB_COSE_ADESSO", datetime(2027, 1, 31, 10, 0).isoformat())
    g = datetime.fromtimestamp(cose._quando("mese", cose._adesso()) / 1000, ROMA)
    assert (g.month, g.day) == (2, 28)


def test_adesso_con_il_fuso_scritto(cose, monkeypatch):
    monkeypatch.setenv("SB_COSE_ADESSO", "2026-11-14T10:00:00+01:00")
    assert cose._adesso() == datetime(2026, 11, 14, 10, 0)


def test_titolo_e_area(cose):
    assert cose._titolo("[G1] Urgente **morta**") == "Urgente morta"
    assert cose._area({"name": "[ZZ-2] Sigla nuova", "description": "niente"}) == "Altro"


def test_nessuna_frase_ha_due_punti_o_trattini_lunghi(cose):
    for k, frase in cose.TESTI.items():
        assert "—" not in frase and ": " not in frase, k

""




import importlib.util
import json
import os
import subprocess
import sys

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(QUI)
FILE = os.path.join(REPO, "tools", "util", "forma_notifica.py")


def _sigla() -> str:
    ""
    spec = importlib.util.spec_from_file_location(
        "sb_nomi_edizione_forma_notifica",
        os.path.join(REPO, "tools", "secondbrain", "sb_nomi_edizione.py"),
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.SIGLA


SIGLA = _sigla()

MITTENTE = "Avvisi"


@pytest.fixture(scope="module")
def fm():
    spec = importlib.util.spec_from_file_location("forma_notifica_prova", FILE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_il_modulo_viene_dalla_copia(fm):
    assert os.path.realpath(fm.__file__) == os.path.realpath(FILE)


def test_titolo_uguale_al_mittente_diventa_la_prima_frase(fm):
    f = fm.forma(MITTENTE, MITTENTE, "3 accounts disconnected. They won't reconnect on their own.")
    assert f["titolo"] == "3 accounts disconnected"
    assert f["testo"] == "They won't reconnect on their own."
    assert f["sottotitolo"] == MITTENTE
    assert "titolo-dal-testo" in f["cambi"]


def test_titolo_vuoto_o_nome_dell_app_diventa_la_prima_frase(fm):
    for titolo in ("", "   ", SIGLA, "sbk", "SecondBrain"):
        f = fm.forma(
            "Memoria del Mac",
            titolo,
            "Chrome usa 9 GB di memoria. Chiudi le schede che non servono.",
        )
        assert f["titolo"] == "Chrome usa 9 GB di memoria", titolo
        assert f["testo"] == "Chiudi le schede che non servono."


def test_il_taglio_e_solo_su_punto_e_spazio_mai_dentro_i_caporali(fm):
    f = fm.forma("X", "X", "Apri «Resume where you left off. Then wait» dopo. Il resto qui.")
    assert f["titolo"] == "Apri «Resume where you left off. Then wait» dopo"
    assert f["testo"] == "Il resto qui."

    f = fm.forma("X", "X", "Aggiornata la 0.46.3 su demo.local senza errori. Fine.")
    assert f["titolo"] == "Aggiornata la 0.46.3 su demo.local senza errori"

    f = fm.forma("X", "X", "Pronto? Sì! Va bene. Fine.")
    assert f["titolo"] == "Pronto? Sì! Va bene"


def test_il_taglio_non_cade_dentro_le_virgolette_inglesi(fm, monkeypatch):
    monkeypatch.setenv("SB_LINGUA", "en")
    f = fm.forma("X", "X", "Open “Resume where you left off. Then wait” later. The rest here.")
    assert f["titolo"] == "Open “Resume where you left off. Then wait” later"
    assert f["testo"] == "The rest here."


def test_in_italiano_le_virgolette_inglesi_non_contano(fm, monkeypatch):
    monkeypatch.setenv("SB_LINGUA", "it")
    f = fm.forma("X", "X", "Un “titolo. strano” in italiano. Resto.")
    assert f["titolo"] == "Un “titolo"
    assert f["testo"] == "strano” in italiano. Resto."


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_una_virgoletta_inglese_sola_dentro_i_caporali_non_li_chiude(fm, monkeypatch, lingua):
    monkeypatch.setenv("SB_LINGUA", lingua)
    f = fm.forma("X", "X", "Monitor «27” Dell. Nero» arrivato. Resto.")
    assert f["titolo"] == "Monitor «27” Dell. Nero» arrivato"
    assert f["testo"] == "Resto."


def test_frase_oltre_120_caratteri_non_e_un_titolo(fm):
    lunga = "a" * 121 + ". Seconda frase."
    f = fm.forma(MITTENTE, MITTENTE, lunga)
    assert f["titolo"] == MITTENTE
    assert f["testo"] == lunga

    assert f["sottotitolo"] == ""
    giusta = "b" * 120 + ". Seconda."
    assert fm.forma(MITTENTE, MITTENTE, giusta)["titolo"] == "b" * 120


def test_un_titolo_dato_resta_e_perde_solo_il_punto_finale(fm):
    f = fm.forma(
        "Terminale", "Aggiornamento del terminale annullato.", "Torna alla versione di prima."
    )
    assert f["titolo"] == "Aggiornamento del terminale annullato"
    assert f["testo"] == "Torna alla versione di prima."
    assert f["sottotitolo"] == "Terminale"


def test_sottotitolo_tolto_nei_gruppi_dell_app_e_se_e_l_app(fm):
    for g in ("run", "lavori", "mac", "app"):
        assert (
            fm.forma("Memoria del Mac", "Chrome usa 9 GB", "testo", gruppo=g)["sottotitolo"] == ""
        )
    assert (
        fm.forma("Memoria del Mac", "Chrome usa 9 GB", "testo", gruppo="abbonamenti")["sottotitolo"]
        == "Memoria del Mac"
    )
    assert fm.forma(SIGLA, "Fatto", "testo")["sottotitolo"] == ""
    assert fm.forma("X", "Fatto", "testo", sottotitolo="SBK")["sottotitolo"] == ""
    assert fm.forma("X", "Fatto", "testo", sottotitolo="Fatto")["sottotitolo"] == ""
    assert fm.forma("X", "Fatto", "testo", sottotitolo="Fase L3")["sottotitolo"] == "Fase L3"

    f = fm.forma(
        "Installatore", "La firma sta per scadere", "t", sottotitolo="Installatore", gruppo="app"
    )
    assert f["sottotitolo"] == "Installatore"


def test_testo_che_ripete_il_titolo_si_toglie(fm):
    f = fm.forma("Lavori", "Il blog non riesce", "Il blog non riesce.")
    assert f["titolo"] == "Il blog non riesce" and f["testo"] == ""
    assert "testo-uguale-al-titolo" in f["cambi"]


def test_la_sigla_in_testa_al_testo_si_toglie(fm):
    f = fm.forma(
        "X", "Run finito", f"In {SIGLA} “Resume where you left off” completes what is missing."
    )
    assert f["testo"] == "“Resume where you left off” completes what is missing."
    assert "app-in-testa-al-testo" in f["cambi"]


def test_gruppo_sconosciuto_o_assente_va_in_altri(fm):
    assert fm.forma("X", "T", "t")["gruppo"] == "altri"
    assert fm.forma("X", "T", "t", gruppo="lavori-del-mac")["gruppo"] == "altri"
    assert fm.forma("X", "T", "t", gruppo="abbonamenti")["gruppo"] == "abbonamenti"
    assert set(fm.GRUPPI) == {"run", "lavori", "mac", "abbonamenti", "app", "altri"}


def test_non_solleva_mai(fm):
    class Strano:
        def __str__(self):
            raise ValueError("no")

    f = fm.forma(None, None, None)
    assert set(f) == {"titolo", "sottotitolo", "testo", "gruppo", "cambi"}
    f = fm.forma("X", Strano(), "t")
    assert isinstance(f, dict)


def test_lo_scambio_fra_titolo_e_mittente_non_c_e_piu_per_chi_manda_il_suo_nome_come_titolo(fm):
    ""

    testi = [
        "The terminal isn't answering. I'll try again in 5 minutes.",
        "2 accounts disconnected. They won't reconnect on their own.",
        "The free reset worked on one account. The others wait for tomorrow.",
        "Claude is back on account 3.",
    ]
    for t in testi:
        f = fm.forma(MITTENTE, MITTENTE, t)
        assert f["titolo"] != MITTENTE and f["sottotitolo"] == MITTENTE
        assert f["titolo"] != f["sottotitolo"]


def test_gira_col_python_di_sistema_e_sola_libreria_standard():
    py = "/usr/bin/python3"
    if not os.path.exists(py):
        pytest.skip("niente Python di sistema")
    codice = (
        "import importlib.util, json, sys;"
        f"s = importlib.util.spec_from_file_location('f', {FILE!r});"
        "m = importlib.util.module_from_spec(s); s.loader.exec_module(m);"
        f"print(json.dumps([sys.version_info[:2], m.forma({MITTENTE!r}, {MITTENTE!r}, 'Uno. Due.')]))"
    )
    r = subprocess.run([py, "-I", "-c", codice], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    versione, f = json.loads(r.stdout)
    assert f["titolo"] == "Uno" and f["testo"] == "Due."
    print("python di sistema", versione, file=sys.stderr)

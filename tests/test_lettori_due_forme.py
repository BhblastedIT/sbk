""






from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
for p in (RADICE / "tools", RADICE / "tools" / "secondbrain", RADICE / "tools" / "cross-source"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import diario_giro as DG  # noqa: E402
import esito_rilettura as ER  # noqa: E402


def _app(lingua: str, monkeypatch):
    monkeypatch.setenv("SB_LINGUA", lingua)
    nome = f"sb_app_due_forme_{lingua}"
    spec = importlib.util.spec_from_file_location(
        nome, RADICE / "tools" / "secondbrain" / "sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def test_la_fine_del_diario_nelle_due_forme():
    di_sempre = ["23/12 03:40:00", DG.FINE, DG.FERMATO, DG.PREFISSO_NON_CHIUSI + DG.NESSUNO]
    prodotto = ["23/12 03:40:00", "END", "STOPPED", "not closed: none"]
    for campi in (di_sempre, prodotto):
        f = DG.leggi_fine(campi)
        assert DG.e_riga_di_fine(campi)
        assert (f.presente, f.fermato, f.con_elenco, f.non_chiusi) == (True, True, True, ())
        assert f.campo_di_prima() == DG.NESSUNO
    elenco = DG.leggi_fine(["23/12 03:40:00", "END", "not closed: gdrive, slack"])
    assert elenco.non_chiusi == ("gdrive", "slack")
    assert DG.elenco("none") == () and DG.elenco(DG.NESSUNO) == ()


def test_la_riga_del_tentativo_nelle_due_forme():
    assert ER.riga_chiusa(["23/12 03:40:00", "ingest", "tent.2", "rc=0", "12s"], "ingest")
    assert ER.riga_chiusa(["23/12 03:40:00", "ingest", "attempt.2", "rc=0", "12s"], "ingest")
    assert not ER.riga_chiusa(["23/12 03:40:00", "ingest", "attempt.2", "rc=1", "12s"], "ingest")


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_le_righe_del_registro_del_prodotto_si_leggono_in_ogni_lingua(lingua, monkeypatch):
    app = _app(lingua, monkeypatch)
    assert app._RE_FINE.match("── end 23/12 03:40:00 · exit 2")[1] == "2"
    assert app._RE_ESITO_SOLO.search("── outcome: FAILED ──")[1] == "FAILED"
    assert app._RE_MORTI.search("Pipeline FAILED — dead: a, b (2 stages)")[1].strip() == "a, b"
    assert app._RE_AVVISI_ESITO.search("Pipeline INCOMPLETE — 3/4, warnings: 1")[1] == "1"
    assert app._RE_TIMEOUT.match("03:41:02 INFO    TIMEOUT after 600 s (0.2 h)")
    assert app._RE_LOCK.match(
        "03:41:02 WARNING   LOCK HELD by another instance (exit 75) after 1.0 s"
    )
    assert (
        app._RE_PAUSA_ORCH.match("03:41:02 WARNING ⏸ PAUSE before L3: it restarts")["nome"] == "L3"
    )
    assert app._RE_RIPRESA_ORCH.match("03:41:02 WARNING ▶ RESUME after 12 s, before L3")
    m = app._RE_ESITO_MODO.search("Outcome: Pipeline INCOMPLETE — 3/4, skipped: x (exit 2)")
    assert m[2] == "2"
    grezzo = app._esito_grezzo(
        {"comando": "xs-pipeline-run.py --single-stage x"}, [m[0], "── exit 2"]
    )
    assert grezzo["esito"] == "non_partito"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_il_comando_con_le_opzioni_inglesi_si_legge_coi_nomi_interni(lingua, monkeypatch):
    app = _app(lingua, monkeypatch)
    assert app._comando_interno("xs-pipeline-run.py --all --single-stage x") == (
        "xs-pipeline-run.py --tutto --solo-stadio x"
    )
    assert (
        app._comando_interno("xs-l0-refresh.py --only gdrive") == "xs-l0-refresh.py --solo gdrive"
    )
    assert app._comando_interno("xs-pipeline-run.py --tutto") == "xs-pipeline-run.py --tutto"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_le_due_forme_provano_prima_la_lingua_dell_app(lingua, monkeypatch):
    app = _app(lingua, monkeypatch)
    tabella = {"valore": (r"(?P<x>uno)", r"(?P<x>one|uno)")}
    r = app._DueForme(tabella, "^")
    assert r.pattern == ("^(?P<x>uno)" if lingua == "it" else "^(?P<x>one|uno)")
    assert r.match("one")["x"] == "one" and r.match("uno")["x"] == "uno"
    assert r.findall("due") == [] and list(r.finditer("due")) == []

""














import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))


@pytest.fixture
def grafo():
    perc = REPO / "tools" / "cross-source" / "xs-l3-graph.py"
    spec = importlib.util.spec_from_file_location("grafo_test", perc)
    m = importlib.util.module_from_spec(spec)
    sys.modules["grafo_test"] = m
    spec.loader.exec_module(m)
    return m


def test_le_stringhe_passano(grafo):
    s = pd.Series(["high", "medium", "low", None])
    assert list(grafo._conf_ok(s)) == [True, True, False, False]


def test_i_numeri_passano_uguale(grafo):
    ""
    s = pd.Series([0.85, 0.60, 0.35, None])
    assert list(grafo._conf_ok(s)) == [True, True, False, False]


def test_i_due_formati_danno_lo_stesso_verdetto(grafo):
    ""

    parole = grafo._conf_ok(pd.Series(["high", "medium", "low"]))
    numeri = grafo._conf_ok(pd.Series([0.85, 0.60, 0.35]))
    assert list(parole) == list(numeri)


def test_il_peso_dell_arco_non_dipende_dal_formato(grafo):
    assert grafo._conf_valore("high") == grafo._conf_valore(0.85)
    assert grafo._conf_valore("medium") == grafo._conf_valore(0.60)


def test_il_filtro_non_e_piu_una_stringa_nel_sorgente(grafo):
    ""

    src = (REPO / "tools" / "cross-source" / "xs-l3-graph.py").read_text()
    assert 'isin(["high", "medium"])' not in src


def test_la_lettura_della_confidence_sta_in_un_posto_solo():
    ""


    import sbk_config as cfg

    assert cfg.confidenza("high") == cfg.confidenza(0.85)
    assert cfg.confidenza("medium") == 0.60

    assert cfg.confidenza("boh") == 0.60
    assert cfg.confidenza(None) == 0.60


def test_nessun_consumatore_confronta_piu_con_le_parole():
    ""
    sospetti = [
        "cross-source/xs-l3-graph.py",
        "cross-source/xs-l3-fact-index.py",
        "cross-source/xs-l3-annotate.py",
        "cross-source/xs-l2-entity-resolve.py",
    ]
    for rel in sospetti:
        src = (REPO / "tools" / rel).read_text()
        for veleno in (
            '["confidence"] == "high"',
            '["confidence"] == "medium"',
            'isin(["high", "medium"])',
        ):
            assert veleno not in src, f"{rel} still compares the confidence with a word"

""















from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT / "tools") not in sys.path:
    sys.path.insert(0, str(PROJECT / "tools"))


@pytest.fixture(scope="module")
def voc():
    spec = importlib.util.spec_from_file_location(
        "sb_vocabolario", PROJECT / "tools/util/sb-vocabolario.py"
    )
    if spec is None or spec.loader is None:  # pragma: no cover
        pytest.skip("sb-vocabolario cannot be imported")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_vocabolario"] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception as e:  # pragma: no cover
        pytest.skip(f"cannot be loaded: {e}")
    return mod


def test_impara_senza_ricevere_liste(voc):
    ""
    import inspect

    firma = inspect.signature(voc.impara)
    assert not firma.parameters, "impara() receives a list: then it does not learn it"
    src = (PROJECT / "tools/util/sb-vocabolario.py").read_text()
    assert "COMPANY_SUFFIXES" not in src.split("def impara")[1][:2000], (
        "impara() looks up the hard-wired vocabulary: it would be circular"
    )





@pytest.mark.dato_vero
def test_la_frequenza_non_basta(voc):
    ""



    r = voc.impara()
    imparate = r["imparate"]
    for parola in ("capital", "ventures", "partners"):
        assert parola not in imparate, f"«{parola}» learned as an abbreviation: it is part of the name"


@pytest.mark.dato_vero
def test_impara_le_sigle_vere(voc):
    ""
    r = voc.impara()
    assert "srl" in r["imparate"], "it does not even learn the most common abbreviation"
    d = r["imparate"]["srl"]
    assert d["rapporto"] >= voc.SOGLIA_PROVA and d["su"] >= voc.MINIMO_OCCORRENZE







_NOMI_FINTI = (
    [f"Azienda{i}" for i in "ABCDEF"]
    + [f"Azienda{i} Srl" for i in "ABCDEF"]
    + [f"Fondo{i} Capital" for i in "ABCDEF"]
    + [f"Azienda{i} Societa Benefit" for i in "ABCDE"]
    + ["AziendaA Finsuffisso", "AziendaB Finsuffisso", "AziendaC Finsuffisso"]
)


@pytest.fixture
def voc_finto(voc, tmp_path, monkeypatch):
    org = tmp_path / "entities" / "organization"
    org.mkdir(parents=True)
    for i, nome in enumerate(_NOMI_FINTI):
        (org / f"org_{i:04d}.json").write_text(
            json.dumps({"canonical_name": nome}), encoding="utf-8"
        )
    monkeypatch.setattr(voc, "ORG", tmp_path / "entities")
    monkeypatch.setattr(voc, "ATTIO", tmp_path / "attio" / "companies.parquet")
    return voc


def test_la_frequenza_non_basta_sul_dato_finto(voc_finto):
    imparate = voc_finto.impara()["imparate"]
    assert "capital" not in imparate, "«capital» learned as an abbreviation: it is part of the name"
    assert "srl" in imparate


def test_impara_le_sigle_sul_dato_finto(voc_finto):
    imparate = voc_finto.impara()["imparate"]
    d = imparate["srl"]
    assert d["rapporto"] >= voc_finto.SOGLIA_PROVA and d["su"] >= voc_finto.MINIMO_OCCORRENZE
    assert "societa benefit" in imparate, "the two-word form is not learned"
    assert "finsuffisso" not in imparate, "learned below the minimum number of occurrences"


def test_una_soglia_bassa_non_basta(voc):
    ""





    assert voc.MINIMO_OCCORRENZE >= 3
    r = voc.impara()
    for parola, d in r["imparate"].items():
        assert d["su"] >= voc.MINIMO_OCCORRENZE, f"«{parola}» imparata su {d['su']} occorrenze"


def test_il_vocabolario_e_letto_da_chi_serve():
    ""
    cfg_src = (PROJECT / "tools/sbk_config.py").read_text()
    assert "def sigle_societarie" in cfg_src
    assert "vocabolario-sigle.json" in cfg_src, "the key does not read the learned vocabulary"
    i = cfg_src.find("def chiave_organizzazione")
    assert "sigle_societarie()" in cfg_src[i : i + 3000], (
        "the key still uses only the hard-wired list"
    )

    gate = (PROJECT / "tools/cross-source/xs-l4-reclassify-entities.py").read_text()
    assert "sigle_societarie" in gate, "GATE 0a went back to its nine hand-written abbreviations"


def test_gira_a_ogni_giro_di_pipeline():
    ""
    src = (PROJECT / "tools/cross-source/xs-l2-knowledge-extract.py").read_text()
    assert "sb-vocabolario.py" in src, "the vocabulary is no longer updated inside the pipeline"
    i = src.find("sb-vocabolario.py")
    blocco = src[max(0, i - 1500) : i + 1500]
    assert "nuove" in blocco and "cadute" in blocco, (
        "the run does not say what changed: a vocabulary that grows silently "
        "cannot be told apart from a stopped one"
    )
    assert "log.warning" in blocco, "a silent failure would make it look up to date"



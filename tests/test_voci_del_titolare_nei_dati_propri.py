""







from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUADRO = ROOT / "tools" / "plaud" / "pl_quadro.py"
ESTRAZIONE = ROOT / "tools" / "cross-source" / "xs-l3-extract.py"
DIVISIONE = ROOT / "tools" / "cross-source" / "l4-02-composite-split.py"


def _carica(percorso: Path, nome: str):
    if str(percorso.parent) not in sys.path:
        sys.path.insert(0, str(percorso.parent))
    spec = importlib.util.spec_from_file_location(nome, percorso)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def _senza_dati(tmp_path, monkeypatch, percorso: Path, nome: str):
    vuota = tmp_path / "privato"
    vuota.mkdir(exist_ok=True)
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    return _carica(percorso, nome)


def _indice_dei_nomi(tmp_path, primi: list[str]) -> Path:
    ""
    full = {f"{p} cognome{i}": [f"id-{p}-{i}"] for p in primi for i in range(4)}
    f = tmp_path / "pl-name-index.json"
    f.write_text(json.dumps({"full": full}), encoding="utf-8")
    return f





def test_quadro_le_parole_di_casa_contano_fra_le_parole_comuni(tmp_path, monkeypatch):
    q = _carica(QUADRO, "pl_quadro_con_parole_di_casa")

    assert {"borgofinto", "gruppofinto", "nomignolofinto"} <= q.PAROLE_COMUNI
    assert "management" in q.PAROLE_COMUNI and "napoli" in q.PAROLE_COMUNI
    monkeypatch.setattr(
        q, "NAME_INDEX", _indice_dei_nomi(tmp_path, ["borgofinto", "nomignolofinto", "persona"])
    )
    pool, _ = q.nomi_kb()
    assert "persona" in pool
    assert "borgofinto" not in pool and "nomignolofinto" not in pool


def test_quadro_senza_la_chiave_restano_le_parole_scritte(tmp_path, monkeypatch):
    q = _senza_dati(tmp_path, monkeypatch, QUADRO, "pl_quadro_senza_parole_di_casa")
    assert "borgofinto" not in q.PAROLE_COMUNI
    assert "management" in q.PAROLE_COMUNI and "napoli" in q.PAROLE_COMUNI
    monkeypatch.setattr(q, "NAME_INDEX", _indice_dei_nomi(tmp_path, ["borgofinto", "persona"]))
    pool, _ = q.nomi_kb()
    assert {"borgofinto", "persona"} <= pool


def test_quadro_un_dato_di_forma_diversa_non_rompe(tmp_path, monkeypatch):
    priv = tmp_path / "privato"
    priv.mkdir()
    (priv / "pl_quadro.json").write_text(
        json.dumps({"PAROLE_COMUNI_DI_CASA": ["", 3, None, "Valida"]}), encoding="utf-8"
    )
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(priv))
    q = _carica(QUADRO, "pl_quadro_dato_strano")
    assert "valida" in q.PAROLE_COMUNI
    assert "" not in q.PAROLE_COMUNI





def _corte(m, testi: list[str]) -> list[str]:
    import pandas as pd

    df = pd.DataFrame({"entity_text": testi, "entity_type": ["ORG"] * len(testi)})
    return m.filter_short_entities(df)["entity_text"].tolist()


def test_estrazione_la_sigla_di_casa_resta_fra_le_entita_corte():
    m = _carica(ESTRAZIONE, "xs_l3_extract_con_sigle_di_casa")

    assert "zq" in m.SHORT_ENTITY_ALLOWLIST
    assert {"uk", "us", "eu", "ai", "vc", "pe", "hr", "pr", "it"} <= m.SHORT_ENTITY_ALLOWLIST
    assert _corte(m, ["ZQ", "AI", "Qx"]) == ["ZQ", "AI"]


def test_estrazione_senza_la_chiave_restano_le_sigle_scritte(tmp_path, monkeypatch):
    m = _senza_dati(tmp_path, monkeypatch, ESTRAZIONE, "xs_l3_extract_senza_sigle_di_casa")
    assert {"uk", "us", "eu", "ai", "vc", "pe", "hr", "pr", "it"} == m.SHORT_ENTITY_ALLOWLIST
    assert _corte(m, ["ZQ", "AI"]) == ["AI"]





def _divisione(nome: str, monkeypatch):
    if str(DIVISIONE.parent.parent) not in sys.path:
        sys.path.insert(0, str(DIVISIONE.parent.parent))
    m = _carica(DIVISIONE, nome)

    monkeypatch.setattr(m, "_COMPANY_WORDS", m._COMPANY_WORDS_FALLBACK)
    return m


def test_divisione_le_parole_di_casa_fanno_societa(monkeypatch):
    m = _divisione("l4_02_con_parole_di_casa", monkeypatch)

    assert {"societafinta", "attorifinti", "srl", "holding", "finance"} <= m._COMPANY_WORDS_FALLBACK
    assert m.is_likely_company_or_noise("Persona Societafinta")
    assert m.is_likely_company_or_noise("Nomefinto Attorifinti")
    assert not m.is_likely_company_or_noise("Nomefinto Cognomefinto")


def test_divisione_senza_la_chiave_restano_le_parole_scritte(tmp_path, monkeypatch):
    vuota = tmp_path / "privato"
    vuota.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(vuota))
    m = _divisione("l4_02_senza_parole_di_casa", monkeypatch)
    assert "societafinta" not in m._COMPANY_WORDS_FALLBACK
    assert {"srl", "holding", "finance"} <= m._COMPANY_WORDS_FALLBACK
    assert not m.is_likely_company_or_noise("Persona Societafinta")
    assert m.is_likely_company_or_noise("Persona Holding")

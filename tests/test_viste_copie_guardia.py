""









from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
for _p in (str(TOOLS), str(TOOLS / "cross-source")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _carica(nome: str, percorso: Path):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def ddb(tmp_path, monkeypatch):
    mod = _carica(
        "xs_l2_duckdb_setup_copie_guardia", TOOLS / "cross-source" / "xs-l2-duckdb-setup.py"
    )
    monkeypatch.setattr(mod, "DATA_ROOT", tmp_path)
    return mod


def _scrivi(percorso: Path) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"id": ["a", "b"], "n": [1, 2]}).to_parquet(percorso)
    return percorso


def _radice_con_le_copie(tmp_path: Path) -> tuple[Path, Path]:
    ""
    vivo = _scrivi(tmp_path / "whatsapp" / "processed" / "chat-texts.parquet")
    copia = _scrivi(
        tmp_path
        / "system"
        / "guardia-stadi"
        / "20261206-180517"
        / "l3_deep_extract"
        / "005-deep-facts.parquet"
    )
    return vivo, copia


def test_le_copie_di_prima_di_uno_stadio_non_sono_fra_i_file_delle_viste(tmp_path, ddb):
    vivo, _copia = _radice_con_le_copie(tmp_path)

    assert ddb.find_all_parquets() == [vivo]


def test_le_viste_si_costruiscono_anche_con_le_copie_di_prima_nella_radice(tmp_path, ddb):
    ""
    vivo, _copia = _radice_con_le_copie(tmp_path)
    con = duckdb.connect()
    try:
        create = ddb.build_views(con)
        righe = con.execute('SELECT count(*) FROM "whatsapp"."chat_texts"').fetchone()[0]
    finally:
        con.close()

    assert create == [("whatsapp", "chat_texts", str(vivo))]
    assert righe == 2


def test_le_altre_cartelle_della_radice_restano_dato(tmp_path, ddb):
    ""
    vivo = _scrivi(tmp_path / "system-health" / "misure.parquet")

    assert ddb.find_all_parquets() == [vivo]

""



from __future__ import annotations

import importlib.util
import logging
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "tools" / "cross-source"
for _p in (ROOT / "tools", CS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

RIGA = re.compile(r"^\[tempo\] (.+): (\d+\.\d\d) s$")



CARTELLA = Path(os.environ.get("F1_CS_DIR") or CS)


def _carica(nome: str, file: str):
    spec = importlib.util.spec_from_file_location(nome, CARTELLA / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def test_ogni_vista_di_duckdb_ha_la_sua_riga_di_tempo(tmp_path, monkeypatch, capsys):
    import pandas as pd

    db = _carica("xs_l2_duckdb_setup_t", "xs-l2-duckdb-setup.py")
    for nome in ("alfa", "beta"):
        cartella = tmp_path / "fonte" / "processed"
        cartella.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"x": [1, 2]}).to_parquet(cartella / f"{nome}.parquet")
    monkeypatch.setattr(db, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(db, "DUCKDB_PATH", tmp_path / "prova.duckdb")
    creati = db.setup_database()
    assert [v for _, v, _ in creati] == ["alfa", "beta"]
    righe = [r for r in capsys.readouterr().out.splitlines() if r.startswith("[tempo]")]
    cose = [RIGA.match(r).group(1) for r in righe]
    assert cose == [
        "parquet search (2)",
        "vista fonte.alfa",
        "vista fonte.beta",
        "viste (2)",
    ]


def test_le_fasi_dei_contatti_nascosti_dicono_il_tempo(caplog):
    sh = _carica("xs_l3_shadow_extract_t", "xs-l3-shadow-extract.py")
    assert RIGA.match(sh.riga_tempo("candidati", 1.234))
    with caplog.at_level(logging.INFO, logger="sbk-l3-shadow"), sh._Tempo("prova"):
        pass
    assert any(RIGA.match(r.getMessage()) for r in caplog.records)

    caplog.clear()
    try:
        with caplog.at_level(logging.INFO, logger="sbk-l3-shadow"), sh._Tempo("rotta"):
            raise ValueError("x")
    except ValueError:
        pass
    assert [r.getMessage().split(":")[0] for r in caplog.records] == ["[tempo] rotta"]

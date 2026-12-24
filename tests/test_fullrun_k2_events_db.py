""








from __future__ import annotations

import ast
import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "tools" / "cross-source"


@pytest.fixture()
def xpr(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("xpr_k2_events", CS / "xs-pipeline-run.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xpr_k2_events"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "DATA_ROOT", tmp_path)
    (tmp_path / "rq").mkdir()
    return mod


def _db(tmp_path: Path, righe: int) -> Path:
    ""

    p = tmp_path / "rq" / "events.db"
    con = sqlite3.connect(p)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA wal_autocheckpoint=0")
    con.execute(
        "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, source TEXT, source_id TEXT)"
    )
    con.execute("CREATE TABLE IF NOT EXISTS score_history (person_id TEXT, date TEXT)")
    con.executemany(
        "INSERT INTO events (source, source_id) VALUES (?, ?)",
        [("email", str(i)) for i in range(righe)],
    )
    con.execute("INSERT INTO score_history VALUES ('p_1', '2026-12-04')")
    con.commit()
    con.close()
    return p


def _righe(p: Path) -> int:
    con = sqlite3.connect(p)
    try:
        return con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    finally:
        con.close()


def test_un_backfill_che_esce_bene_e_perde_righe_si_rimette_ed_e_rosso(xpr, tmp_path):
    db = _db(tmp_path, 50)
    xpr._copia_bak_events()
    assert xpr._CONTI_EVENTS_PRIMA == {"events": 50, "score_history": 1}

    con = sqlite3.connect(db)
    con.execute("DELETE FROM events WHERE id > 10")
    con.commit()
    con.close()
    assert _righe(db) == 10
    assert xpr._ripristina_events_se_piu_piccolo() is False
    assert _righe(db) == 50, "the earlier copy put back"


def test_righe_che_crescono_passano(xpr, tmp_path):
    db = _db(tmp_path, 5)
    xpr._copia_bak_events()
    con = sqlite3.connect(db)
    con.execute("INSERT INTO events (source, source_id) VALUES ('slack', 'x')")
    con.commit()
    con.close()
    assert xpr._ripristina_events_se_piu_piccolo() is True
    assert _righe(db) == 6


def test_la_copia_e_coerente_anche_con_pagine_nel_wal(xpr, tmp_path):
    db = _db(tmp_path, 30)
    lettore = sqlite3.connect(db)
    lettore.execute("BEGIN")
    lettore.execute("SELECT COUNT(*) FROM events").fetchone()
    scrittore = sqlite3.connect(db)
    scrittore.executemany(
        "INSERT INTO events (source, source_id) VALUES ('wa', ?)", [(str(i),) for i in range(20)]
    )
    scrittore.commit()
    scrittore.close()
    assert Path(str(db) + "-wal").stat().st_size > 0, "the new rows are in the -wal"
    xpr._copia_bak_events()
    lettore.rollback()
    lettore.close()
    assert _righe(tmp_path / "rq" / "events.db.bak") == 50


def test_senza_db_non_si_conta_e_non_si_rimette(xpr):
    xpr._copia_bak_events()
    assert xpr._CONTI_EVENTS_PRIMA is None
    assert xpr._ripristina_events_se_piu_piccolo() is None


def test_il_controllo_si_fa_sempre_non_solo_dopo_un_fallimento():
    ""






    testo = (CS / "xs-pipeline-run.py").read_text(encoding="utf-8")
    albero = ast.parse(testo)
    chiamate = [
        ast.unparse(n)
        for n in ast.walk(albero)
        if isinstance(n, ast.Call) and "_ripristina_events_se_piu_piccolo" in ast.unparse(n.func)
    ]
    assert chiamate == ["_ripristina_events_se_piu_piccolo()"], chiamate
    esegui = next(
        n for n in ast.walk(albero) if isinstance(n, ast.FunctionDef) and n.name == "_esegui"
    )
    corpo = ast.unparse(esegui)

    blocco = next(
        n
        for n in ast.walk(esegui)
        if isinstance(n, ast.If) and ast.unparse(n.test) == "controllo_dopo is not None"
    )
    assert "ok" not in ast.unparse(blocco.test)
    assert "errors.append(pid)" in corpo and "_ferma_a_valle" in corpo
    assert "controllo_dopo=_controllo_events" in testo
    assert "shutil.copy2(events_db" not in testo, "the copy goes through the sqlite backup API"

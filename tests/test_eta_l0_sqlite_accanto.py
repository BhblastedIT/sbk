""





from __future__ import annotations

import importlib.util
import os
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
for p in (REPO / "tools", REPO / "tools" / "cross-source"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

RUNNER = REPO / "tools" / "cross-source" / "xs-pipeline-run.py"


@pytest.fixture(scope="module")
def orch():
    spec = importlib.util.spec_from_file_location("xs_pipeline_run_sqlite", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_pipeline_run_sqlite"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("nome", ["chat.sqlite-wal", "chat.sqlite-shm", "chat.sqlite-journal"])
def test_i_file_accanto_al_database_non_sono_dato(orch, nome):
    assert not orch._e_dato(Path(nome))


def test_il_database_resta_dato(orch):
    assert orch._e_dato(Path("chat.sqlite"))


def test_una_fonte_ferma_col_database_appena_aperto_resta_vecchia(orch, tmp_path):
    db = tmp_path / "chat.sqlite"
    db.write_bytes(b"SQLite format 3\x00")
    os.utime(db, (time.time() - 100 * 86400,) * 2)
    for coda in ("-wal", "-shm", "-journal"):
        (tmp_path / f"chat.sqlite{coda}").write_bytes(b"x")
    quando = orch._mtime_piu_recente(tmp_path)
    assert quando is not None, "the database is there and must be seen"
    giorni = (time.time() - quando) / 86400
    assert giorni > 90, (
        f"measured {giorni:.0f} days: a file next to the database still counts as data"
    )

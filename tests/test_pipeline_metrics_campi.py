""





from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CS = TOOLS / "cross-source"
for _p in (TOOLS, CS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from monitoring import pipeline_metrics as PM  # noqa: E402


def _carica(nome: str):
    spec = importlib.util.spec_from_file_location(nome, CS / "xs-pipeline-run.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def test_run_id_e_modo_si_scrivono_solo_se_ci_sono(monkeypatch, tmp_path):
    monkeypatch.setattr(PM, "SYSTEM_DIR", tmp_path)
    monkeypatch.setattr(PM, "METRICS_FILE", tmp_path / "m.jsonl")
    PM.log_pipeline_run("s", "l2", "x", "completed", 1.0)
    PM.log_pipeline_run("s", "l2", "x", "completed", 1.0, run_id="r1", modo="tutto")
    vecchia, nuova = (json.loads(r) for r in (tmp_path / "m.jsonl").read_text().splitlines())
    assert not {"run_id", "modo"} & set(vecchia)
    assert nuova["run_id"] == "r1" and nuova["modo"] == "tutto"


@pytest.fixture()
def orch(monkeypatch):
    o = _carica("xpr_metrics_campi")
    righe: list[dict] = []
    monkeypatch.setattr(PM, "log_pipeline_run", lambda *a, **k: righe.append(k))
    o._righe = righe
    return o


def test_la_catena_mette_run_e_modo_nella_riga(orch, monkeypatch):
    ""
    monkeypatch.setenv("SBK_RUN_ID", "20261203-130000-full-run")
    monkeypatch.setattr(orch, "_MODO_DEL_RUN", "tutto")
    orch._log_metrics("L2 Merge", Path("xs-l2-merge.py"), "completed", 3.0, 0)
    riga = orch._righe[-1]
    assert riga["run_id"] == "20261203-130000-full-run"
    assert riga["modo"] == "tutto"


def test_da_terminale_il_run_e_il_processo(orch, monkeypatch):
    monkeypatch.delenv("SBK_RUN_ID", raising=False)
    orch._log_metrics("L2 Merge", Path("xs-l2-merge.py"), "completed", 3.0, 0)
    orch._log_metrics("L2 DuckDB Views", Path("xs-l2-duckdb-setup.py"), "completed", 1.0, 0)
    primo, secondo = orch._righe[-2:]
    assert primo["run_id"] and primo["run_id"] == secondo["run_id"]
    assert "-catena-" in primo["run_id"]
    assert primo["modo"] is None


def test_run_pipeline_fissa_il_modo(orch):
    ""

    orch.run_pipeline("nessuno")
    assert orch._MODO_DEL_RUN is None
    assert orch.normalizza_modo("auto") is None
    assert orch.normalizza_modo("propaga") == "propaga"

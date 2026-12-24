""






from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import un_run_alla_volta  # noqa: E402


@pytest.fixture()
def diario(tmp_path, monkeypatch):
    f = tmp_path / "runs-da-terminale.jsonl"
    monkeypatch.setattr(un_run_alla_volta, "DIARIO", f)
    monkeypatch.delenv("SBK_RUN_ID", raising=False)
    return f


@pytest.fixture()
def app(diario, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "sb_app_terminale", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_terminale"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "DIARIO_TERMINALE", diario)
    monkeypatch.setattr(mod, "_pid_di", lambda pid, script: False)
    return mod


def _righe(f: Path) -> list[dict]:
    return [json.loads(r) for r in f.read_text(encoding="utf-8").splitlines()]


def test_inizio_e_fine_si_scrivono_una_volta(diario):
    rid = un_run_alla_volta.diario_inizio("rilettura", ["xs-pipeline-run.py", "--ingest"])
    un_run_alla_volta.diario_fine(rid, 2)
    un_run_alla_volta.diario_fine(rid, 2)
    righe = _righe(diario)
    assert len(righe) == 2
    assert righe[0]["tipo"] == "rilettura" and righe[0]["argomenti"] == ["--ingest"]
    assert righe[1] == {"run_id": rid, "fine": righe[1]["fine"], "rc": 2}


def test_un_run_dell_app_non_si_scrive_qui(diario, monkeypatch):
    monkeypatch.setenv("SBK_RUN_ID", "20261023-app")
    assert un_run_alla_volta.diario_inizio("giro") is None
    assert not diario.exists()


def test_la_pagina_run_li_vede_con_il_loro_esito(app, diario, tmp_path):
    giro = tmp_path / "giro"
    giro.mkdir()
    (giro / "esiti.tsv").write_text(
        "23/10 02:00:00\tINIZIO\t24 passi\tpoi-ingest\n23/10 05:00:00\tFINE\tnon chiusi: drive, slack\n",
        encoding="utf-8",
    )
    voci = [
        {"run_id": "g1", "tipo": "giro", "pid": 11, "argomenti": ["--poi-ingest"], "cartella": str(giro),
         "inizio": "2026-10-23T02:00:00", "fine": None},
        {"run_id": "g1", "fine": "2026-10-23T05:00:00", "rc": 1},
        {"run_id": "r1", "tipo": "rilettura", "pid": 12, "argomenti": ["--ingest"], "cartella": None,
         "inizio": "2026-10-22T10:00:00", "fine": None},
        {"run_id": "r1", "fine": "2026-10-22T20:00:00", "rc": 2},
        {"run_id": "r2", "tipo": "rilettura", "pid": 13, "argomenti": ["--propaga"], "cartella": None,
         "inizio": "2026-10-21T10:00:00", "fine": None},
    ]
    diario.write_text("".join(json.dumps(v) + "\n" for v in voci), encoding="utf-8")
    runs = {r["run_id"]: r for r in app._runs_da_terminale()}
    assert runs["g1"]["esito"] == "incompleto"

    assert runs["g1"]["frase"] == "con fonti non chiuse, drive e " + app.P.nome_fonte("slack")
    assert "slack" not in runs["g1"]["frase"]
    assert app._nome_run(runs["g1"]) == app.P.RUN["full"]["nome"]
    assert runs["r1"]["esito"] == "incompleto" and runs["r1"]["frase"] == "finita, incompleta"

    assert runs["r2"]["esito"] == "interrotto" and runs["r2"]["rc"] is None
    assert all(r["vivo"] is False and r["da_terminale"] for r in runs.values())


def test_quello_che_gira_adesso_non_e_storia(app, diario, monkeypatch):
    voce = {"run_id": "r3", "tipo": "rilettura", "pid": 14, "argomenti": [], "inizio": "2026-10-23T14:00:00",
            "fine": None}
    diario.write_text(json.dumps(voce) + "\n", encoding="utf-8")
    monkeypatch.setattr(app, "_pid_di", lambda pid, script: True)
    assert app._runs_da_terminale() == []


def test_il_dettaglio_e_il_registro_si_aprono_anche_da_terminale(app, diario, tmp_path):
    giro = tmp_path / "giro"
    (giro / "log").mkdir(parents=True)
    (giro / "esiti.tsv").write_text(
        "23/10 02:00:00\tINIZIO\t24 passi\tpoi-ingest\n", encoding="utf-8"
    )
    (giro / "log" / "ingest.log").write_text("riga della rilettura\n", encoding="utf-8")
    voci = [
        {"run_id": "g1", "tipo": "giro", "pid": 21, "argomenti": ["--poi-ingest"], "cartella": str(giro),
         "inizio": "2026-10-23T02:00:00", "fine": "2026-10-23T05:00:00", "rc": 0},
        {"run_id": "r1", "tipo": "rilettura", "pid": 22, "argomenti": ["--ingest"], "giro_pid": "21",
         "inizio": "2026-10-23T03:00:00", "fine": "2026-10-23T05:00:00", "rc": 0},
        {"run_id": "r2", "tipo": "rilettura", "pid": 23, "argomenti": ["--propaga"],
         "inizio": "2026-10-22T10:00:00", "fine": "2026-10-22T11:00:00", "rc": 0},
    ]
    diario.write_text("".join(json.dumps(v) + "\n" for v in voci), encoding="utf-8")
    assert app.cmd_log("g1", 50)["righe"][-1].startswith("23/10 02:00:00")
    assert app.cmd_log("r1", 50)["righe"] == ["riga della rilettura"]
    assert app.cmd_log("r2", 50) == {
        "ok": True,
        "vivo": False,
        "righe": ["Lanciata da un terminale. Il registro sta dove l'ha scritto chi l'ha lanciata."],
    }
    assert app.cmd_run("g1")["ok"] is True
    assert app.cmd_run("r2")["ok"] is True

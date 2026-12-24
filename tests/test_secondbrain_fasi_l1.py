""





from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

INIZIO = [
    "01:50:20 INFO L1 Phase 1-pre (personio): running 2 scripts one at a time (SBK_L1_SEQUENZIALE=1)",
    "01:50:20 INFO RUNNING: personio (pe-l1-enrich.py )",
    "01:50:22 INFO   OK in 1.1s",
    "01:50:22 INFO RUNNING: personio_assenze (pe-l2-absences-daily.py )",
    "01:50:24 INFO   OK in 1.1s",
    "01:50:24 INFO   Phase 1-pre (personio) completed: 2/2 OK in 4.2s",
    "01:50:24 INFO L1 Phase 1 (base): running 16 scripts one at a time (SBK_L1_SEQUENZIALE=1)",
    "01:50:24 INFO RUNNING: email (em-l1-enrich.py --incremental)",
    "01:50:28 INFO   OK in 2.7s",
    "01:50:28 INFO RUNNING: email_allegati (em-l1-allegati.py --incremental)",
    "01:50:29 INFO   OK in 0.8s",
    "01:50:32 INFO RUNNING: attio (at-l1-enrich.py )",
]


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location(
        "sb_app_fasi_l1", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_fasi_l1"] = mod
    spec.loader.exec_module(mod)
    return mod


def _passi(a: dict) -> dict:
    return {p["id"]: p for p in a["passi"]}


def test_la_fase_resta_in_corso_finche_non_chiude(app):
    a = app._leggi_orchestratore(INIZIO, "ingest", None)
    p = _passi(a)
    assert p["l1_personio"]["stato"] == "fatto" and p["l1_personio"]["durata_s"] == 1.1
    assert (
        p["l1_personio_assenze"]["stato"] == "fatto"
        and p["l1_personio_assenze"]["inizio"] == "01:50:22"
    )
    assert p["l1_phase1"]["stato"] == "in_corso", p["l1_phase1"]
    assert p["l1_phase1"]["nota"] == "2 letture chiuse su 16, adesso attio"
    assert a["corrente"]["id"] == "l1_phase1" and a["corrente"]["dalle"] == "01:50:24"


def test_una_lettura_caduta_non_chiude_la_fase_e_poi_si_nomina(app):
    righe = [
        *INIZIO,
        "01:51:00 ERROR   FAILED (exit 1) in 28.0s",
        "01:51:01 INFO RUNNING: chatgpt (cg-l1-enrich.py )",
        "01:51:10 INFO   OK in 8.7s",
    ]
    p = _passi(app._leggi_orchestratore(righe, "ingest", None))
    assert (
        p["l1_phase1"]["stato"] == "in_corso" and p["l1_phase1"]["nota"] == "3 letture chiuse su 16"
    )
    fine = [
        *righe,
        "02:20:00 ERROR   [attio] NON CHIUSO dopo i tentativi: la fonte si ferma, la catena no",
        "02:20:00 INFO   Phase 1 (base) completed: 15/16 OK in 1776.0s",
    ]
    p = _passi(app._leggi_orchestratore(fine, "ingest", None))
    assert p["l1_phase1"]["stato"] == "fallito"
    assert p["l1_phase1"]["nota"] == "15/16 sorgenti, non chiuse: attio"
    assert p["l1_phase1"]["durata_s"] == 1776.0

""






from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import date
from pathlib import Path

import pytest


SCRIPT = Path(
    os.environ.get(
        "PE_L0_SCRIPT", Path(__file__).resolve().parents[1] / "tools/personio/pe-l0-download.py"
    )
)
_SPEC = importlib.util.spec_from_file_location("pe_l0_download_storia", SCRIPT)
pe = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pe)

OGGI = date(2026, 10, 1)


PRIMA_ASSUNZIONE = "2017-01-01T00:00:00+01:00"
STORIA_DAL = "2017-01"
PRIMA_FINESTRA = "2017-01-01"
MESI_DALLA_PRIMA = 118


@pytest.fixture
def dir_dati(tmp_path, monkeypatch):
    monkeypatch.setattr(pe, "PERSONIO_DIR", tmp_path)
    (tmp_path / "employees-flat.json").write_text(
        json.dumps(
            [
                {"id": 1, "hire_date": PRIMA_ASSUNZIONE},
                {"id": 2, "hire_date": "2025-03-01T00:00:00+01:00"},
            ]
        )
    )
    return tmp_path


def _rec(rid: str, dal: str, valore: float = 1.0) -> dict:
    return {"id": rid, "effective_from": dal, "person": {"id": "1"}, "amount": {"value": valore}}


def test_la_prima_volta_si_parte_dalla_prima_assunzione(dir_dati):

    assert pe.mesi_compensations({}, OGGI) == MESI_DALLA_PRIMA


def test_il_file_di_prima_senza_storia_rifa_tutto(dir_dati):
    assert (
        pe.mesi_compensations({"data": [], "total": 100, "mesi_coperti": 24}, OGGI)
        == MESI_DALLA_PRIMA
    )


def test_con_la_storia_fino_alla_prima_assunzione_bastano_24_finestre(dir_dati):
    assert pe.mesi_compensations({"storia_dal": STORIA_DAL}, OGGI) == 24


def test_la_fusione_tiene_la_storia_e_mette_da_parte_chi_non_torna(dir_dati):
    storico = {
        "storia_dal": STORIA_DAL,
        "data": [
            _rec("vecchia", "2019-05-01"),
            _rec("cambiata", "2025-06-01", 1.0),
            _rec("tolta", "2026-02-01"),
            _rec("futura", "2027-01-01"),
        ],
    }
    nuovi = [_rec("cambiata", "2025-06-01", 2.0), _rec("nuova", "2026-09-01")]
    record, spariti, storia_dal = pe.fondi_compensations(storico, nuovi, 24, OGGI)
    per_id = {r["id"]: r for r in record}
    assert set(per_id) == {"vecchia", "cambiata", "futura", "nuova"}
    assert per_id["cambiata"]["amount"]["value"] == 2.0
    assert [(s["id"], s["sparito_il"]) for s in spariti] == [("tolta", "2026-10-01")]
    assert storia_dal == STORIA_DAL


def test_main_scarica_la_storia_una_volta_e_poi_fonde(dir_dati, monkeypatch):
    finestre: list[str] = []

    def pagina(percorso, token, *, params=None):
        assert percorso == "/v2/compensations"
        finestre.append(params["start_date"])

        if params["start_date"].startswith("2019-"):
            return [_rec("2019", "2019-01-01")]
        return [_rec("oggi", "2025-01-01")]

    monkeypatch.setattr(pe, "_pagina_v2", pagina)
    monkeypatch.setattr(pe, "authenticate", lambda: "tok")
    monkeypatch.setattr(pe, "mark_last_run", lambda *_a, **_k: None)
    monkeypatch.setattr(pe.time, "sleep", lambda _s: None)
    monkeypatch.setattr(sys, "argv", ["pe-l0-download.py", "--only", "compensations"])

    pe.main()
    primo = json.loads((dir_dati / "compensations.json").read_text())
    assert len(finestre) > 24 and finestre[-1] == PRIMA_FINESTRA
    assert {r["id"] for r in primo["data"]} == {"2019", "oggi"}
    assert primo["storia_dal"] == STORIA_DAL

    finestre.clear()
    pe.main()
    secondo = json.loads((dir_dati / "compensations.json").read_text())
    assert len(finestre) == 24

    assert {r["id"] for r in secondo["data"]} == {"2019", "oggi"}

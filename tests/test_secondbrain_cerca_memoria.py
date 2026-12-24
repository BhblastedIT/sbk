""







from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
GB = 1024**3

USCITA_FINTA = (
    "## Risultati (1)\\n\\n"
    "1. [email] 2026-10-01 (score: 0.91)\\n"
    "   Context: Re: argomentoxx\\n"
    "   La argomentoxx resta quella di ipsumfint.\\n"
)


@pytest.fixture()
def app(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "sb_app_cerca", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_cerca"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "MISURA_CERCA", tmp_path / "cerca-memoria.json")
    return mod


@pytest.fixture()
def risorse(monkeypatch):
    ""
    import sbk_resources as R

    stato = {"entra": False, "seg": 0.3, "rilasciati": 0, "chiesto": None}

    class FintoLease:
        def __init__(self, script, *, need_frac=0.10, klass="batch"):
            stato["chiesto"] = need_frac

        def acquire(self):
            return stato["entra"]

        def release(self):
            stato["rilasciati"] += 1

    monkeypatch.setattr(R, "Lease", FintoLease)
    monkeypatch.setattr(R, "pressure", lambda: SimpleNamespace(seg_ratio=stato["seg"]))
    monkeypatch.setattr(R, "tree_footprint", lambda pid: 3 * GB)
    monkeypatch.setattr(R, "total_ram_bytes", lambda: 48 * GB)
    return stato


def _ricerca_finta(app, monkeypatch, tmp_path, attesa_s: float) -> None:
    script = tmp_path / "finto_cerca.py"
    script.write_text(
        f"import time\ntime.sleep({attesa_s})\nprint('{USCITA_FINTA}', end='')\n", encoding="utf-8"
    )
    monkeypatch.setattr(app, "PY", [sys.executable])
    monkeypatch.setattr(app, "CERCA", script)


def test_senza_misura_chiede_il_due_per_cento(app, risorse):
    assert app._bisogno_cerca() == 0.02


def test_con_la_misura_chiede_il_picco_con_un_quarto_in_piu(app, risorse):
    app.MISURA_CERCA.write_text(json.dumps({"picco_byte": 4 * GB}), encoding="utf-8")
    assert app._bisogno_cerca() == pytest.approx(4 * 1.25 / 48)


def test_senza_posto_la_ricerca_non_parte_e_dice_quanto_prende(app, risorse, monkeypatch):
    risorse.update(entra=False, seg=0.6)
    app.MISURA_CERCA.write_text(json.dumps({"picco_byte": int(4.6 * GB)}), encoding="utf-8")

    def vietato(*a, **kw):
        raise AssertionError("la ricerca non doveva partire")

    monkeypatch.setattr(app.subprocess, "Popen", vietato)
    assert app.cmd_cerca("cosa ha detto Nomeuno") == {
        "ok": False,
        "errore": "Il Mac adesso non ha memoria libera per la ricerca, che prende circa 4,6 GB. Riprova fra poco.",
    }


def test_con_la_pressione_bassa_parte_anche_senza_lease_e_scrive_il_suo_picco(
    app, risorse, monkeypatch, tmp_path
):
    risorse.update(entra=False, seg=0.3)
    _ricerca_finta(app, monkeypatch, tmp_path, attesa_s=1.2)
    out = app.cmd_cerca("cosa ha detto Nomeuno")
    assert out["ok"] is True
    assert out["risultati"][0]["fonte"] == "email"
    assert "ipsumfint" in out["risultati"][0]["testo"]
    assert json.loads(app.MISURA_CERCA.read_text(encoding="utf-8"))["picco_byte"] == 3 * GB
    assert risorse["rilasciati"] == 0


def test_col_lease_lo_rende_alla_fine(app, risorse, monkeypatch, tmp_path):
    risorse.update(entra=True, seg=0.3)
    _ricerca_finta(app, monkeypatch, tmp_path, attesa_s=0.1)
    assert app.cmd_cerca("x")["ok"] is True
    assert risorse["rilasciati"] == 1


def test_si_ferma_se_il_mac_finisce_la_memoria_mentre_cerca(app, risorse, monkeypatch, tmp_path):
    risorse.update(entra=True, seg=0.85)
    _ricerca_finta(app, monkeypatch, tmp_path, attesa_s=30)
    t0 = time.time()
    out = app.cmd_cerca("x")
    assert time.time() - t0 < 15
    assert out == {
        "ok": False,
        "errore": "Ho fermato la ricerca perché il Mac stava finendo la memoria. Riprova con meno lavori aperti.",
    }
    assert risorse["rilasciati"] == 1

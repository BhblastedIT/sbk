""












from __future__ import annotations

import importlib.util
import os
import re
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def app(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("sb_app", ROOT / "tools/secondbrain/sb-app.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app"] = mod
    spec.loader.exec_module(mod)
    system = tmp_path / "system"
    system.mkdir()
    monkeypatch.setattr(mod, "SYSTEM", system)
    return mod


def _utc(ore_fa: float) -> str:
    return (datetime.now(UTC) - timedelta(hours=ore_fa)).strftime("%Y-%m-%dT%H:%M:%S")


def _uscita(tmp_path: Path, ore_fa: float) -> Path:
    ""
    f = tmp_path / "tasks.parquet"
    f.write_bytes(b"finto")
    quando = time.time() - ore_fa * 3600
    os.utime(f, (quando, quando))
    return f


def _della_catena(idx, nome: str, ore_fa: float, stato: str = "completed") -> str:
    ts = _utc(ore_fa)
    idx.aggiungi(
        {
            "ts": ts,
            "stage": "l1",
            "source": nome,
            "status": stato,
            "duration_s": 14.9,
            "caller": "orchestrator",
        },
        ts,
    )
    return ts


def _dello_script(idx, nome: str, ore_fa: float) -> str:
    ts = _utc(ore_fa)
    idx.aggiungi(
        {
            "ts": ts,
            "stage": "l1",
            "source": nome,
            "status": "success",
            "duration_s": 5,
            "caller": "pipeline_decorator",
        },
        ts,
    )
    return ts


@pytest.fixture()
def clickup(app, tmp_path, monkeypatch):
    ""
    uscita = _uscita(tmp_path, 48)
    monkeypatch.setitem(app.L1_USCITA, "clickup", uscita)
    monkeypatch.setattr(app, "USCITA_DALLA_CATENA", {uscita: "clickup"})
    return uscita


def test_la_lettura_della_catena_vale_anche_se_l_uscita_e_rimasta_uguale(app, clickup):
    ""
    idx = app.Indice()
    ts = _della_catena(idx, "clickup", 1)

    lettura = app._l1_fonte(idx, "clickup", app.sorgenti.SORGENTI["clickup"])

    assert lettura == app._locale_da_utc(ts)


def test_i_dati_scaricati_prima_di_quella_lettura_non_aspettano_piu(app, clickup):
    ""
    idx = app.Indice()
    _della_catena(idx, "clickup", 1)
    dato = app._locale_da_utc(_utc(3))

    lettura = app._l1_fonte(idx, "clickup", app.sorgenti.SORGENTI["clickup"])

    assert app._attesa_lettura(dato, lettura, [_utc(3)]) is None


def test_i_dati_arrivati_dopo_la_lettura_aspettano_ancora(app, clickup):
    idx = app.Indice()
    _della_catena(idx, "clickup", 5)
    dato = app._locale_da_utc(_utc(1))

    lettura = app._l1_fonte(idx, "clickup", app.sorgenti.SORGENTI["clickup"])

    assert app._attesa_lettura(dato, lettura, [_utc(1)]) == dato


def test_la_riga_di_uno_script_lanciato_a_mano_non_basta(app, tmp_path, monkeypatch):
    ""
    uscita = _uscita(tmp_path, 48)
    monkeypatch.setitem(app.L1_USCITA, "calendar", uscita)
    monkeypatch.setattr(app, "USCITA_DALLA_CATENA", {uscita: "calendar"})
    idx = app.Indice()
    _dello_script(idx, "calendar-l1", 1)

    lettura = app._l1_fonte(idx, "calendar", app.sorgenti.SORGENTI["calendar"])

    assert lettura == app._iso(uscita.stat().st_mtime)


def test_un_passo_della_catena_che_non_ha_chiuso_non_e_una_lettura(app, clickup):
    idx = app.Indice()
    _della_catena(idx, "clickup", 1, stato="failed")

    lettura = app._l1_fonte(idx, "clickup", app.sorgenti.SORGENTI["clickup"])

    assert lettura == app._iso(clickup.stat().st_mtime)


def test_un_uscita_riscritta_dopo_la_catena_tiene_la_sua_data(app, tmp_path, monkeypatch):
    ""
    uscita = _uscita(tmp_path, 1)
    monkeypatch.setitem(app.L1_USCITA, "clickup", uscita)
    monkeypatch.setattr(app, "USCITA_DALLA_CATENA", {uscita: "clickup"})
    idx = app.Indice()
    _della_catena(idx, "clickup", 30)

    lettura = app._l1_fonte(idx, "clickup", app.sorgenti.SORGENTI["clickup"])

    assert lettura == app._iso(uscita.stat().st_mtime)


def test_lo_stadio_di_gruppo_non_resta_indietro_per_un_membro_rimasto_uguale(
    app, tmp_path, monkeypatch
):
    ""
    uscita = _uscita(tmp_path, 48)
    monkeypatch.setattr(app, "USCITA_DALLA_CATENA", {uscita: "whoop"})
    monkeypatch.setitem(
        app.MEMBRI_L1, "l1_phase2", (("Plaud", ("pl-l1",), None), ("Whoop", (), uscita))
    )
    idx = app.Indice()
    _dello_script(idx, "pl-l1", 1)
    ts = _della_catena(idx, "whoop", 2)

    fase = app._membri(idx, "l1_phase2")

    assert fase["quando"] == app._locale_da_utc(ts)
    assert fase["membri"]["Whoop"] == app._locale_da_utc(ts)


def test_i_nomi_sono_quelli_con_cui_la_catena_lancia_quei_passi(app):
    ""

    catena = (ROOT / "tools/cross-source/xs-pipeline-run.py").read_text(encoding="utf-8")
    for nome in app.USCITA_DALLA_CATENA.values():
        assert re.search(rf'^    "{nome}": _TOOLS_DIR / ', catena, re.MULTILINE), nome

    misurate = {u for membri in app.MEMBRI_L1.values() for _n, _nomi, u in membri if u is not None}
    misurate |= set(app.L1_USCITA.values())
    assert misurate == set(app.USCITA_DALLA_CATENA)

""






from __future__ import annotations

import importlib.util
import json
import subprocess as sp
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location(
        "sb_app_step_in_corso", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_step_in_corso"] = mod
    spec.loader.exec_module(mod)
    return mod


def _ts(testo: str) -> float:
    return datetime.strptime(testo, "%Y-%m-%d %H:%M:%S").timestamp()


def test_il_tempo_di_processore_di_ps(app):
    assert app._secondi_cpu("44:32.78") == pytest.approx(2672.78)
    assert app._secondi_cpu("829:45.39") == pytest.approx(49785.39)
    assert app._secondi_cpu("1-02:03:04") == pytest.approx(86400 + 7384)
    assert app._secondi_cpu("non") is None


def test_l_ora_del_registro_diventa_un_istante(app):
    adesso = _ts("2026-10-20 15:09:00")
    assert app._partito("03:16:08", adesso) == _ts("2026-10-20 03:16:08")

    assert app._partito("23:50:00", _ts("2026-10-21 00:10:00")) == _ts("2026-10-20 23:50:00")
    assert app._partito(None, adesso) is None
    assert app._partito("03:16", adesso) is None


def _punto(tmp_path, monkeypatch, voci: dict, salvato: float):
    f = tmp_path / "index-checkpoint.json"
    f.write_text(json.dumps(voci))
    import os

    os.utime(f, (salvato, salvato))
    monkeypatch.setattr(sys.modules["sb_app_step_in_corso"], "_PUNTO_INDICE", f)


def _utc(testo: str) -> str:
    return datetime.fromtimestamp(_ts(testo), UTC).isoformat()


def test_l_indice_dice_le_fonti_chiuse_in_questo_step_e_l_ultimo_salvataggio(
    app, tmp_path, monkeypatch
):
    partito = _ts("2026-10-20 03:16:08")
    _punto(
        tmp_path,
        monkeypatch,
        {

            "network": {"count": 129, "timestamp": _utc("2026-04-02 02:50:31")},
            "gdrive": {"count": 225291, "timestamp": _utc("2026-10-20 10:25:44")},
            "attio_call": {"count": 119727, "timestamp": _utc("2026-10-20 14:37:13")},
            "_rebuild_state": {"last_rebuilt_rows": 1},
        },
        _ts("2026-10-20 15:30:00"),
    )

    _punto(tmp_path, monkeypatch, {"gdrive": {"count": 1}}, _ts("2026-10-19 10:00:00"))
    assert "non ha ancora salvato" in app._avanzamento_indice(partito)["frase"]


def test_l_indice_conta_le_fonti_chiuse_e_la_parte_di_una_fonte_a_meta(app, tmp_path, monkeypatch):
    ""
    partito = _ts("2026-10-20 03:16:08")
    _punto(
        tmp_path,
        monkeypatch,
        {
            "network": {"count": 129, "timestamp": _utc("2026-04-02 02:50:31")},
            "gdrive": {"count": 225291, "timestamp": _utc("2026-10-20 10:25:44")},
            "attio_call": {"count": 119727, "timestamp": _utc("2026-10-20 14:37:13")},
            "email": {
                "partial_count": 30000,
                "partial_timestamp": _utc("2026-10-20 15:30:00"),
            },
            "_rebuild_state": {"last_rebuilt_rows": 1},
        },
        _ts("2026-10-20 15:30:00"),
    )
    a = app._avanzamento_indice(partito)
    assert a["pezzi"] == 225291 + 119727 + 30000 and a["fonti"] == 2
    assert (
        a["frase"] == "Ha già calcolato 375.018 pezzi in 2 fonti, l'ultimo salvataggio alle 15:30."
    )


def _av_indice() -> dict:
    return {
        "tipo": "stadi",
        "passi": [
            {"id": "l3_graph", "nome": "L3 Graph", "stato": "fatto"},
            {"id": "l3_index", "nome": "L3 Index", "stato": "in_corso"},
            {"id": "l3_fact_index", "nome": "L3 Fact Index", "stato": "da_fare"},
            {"id": "l3_decay", "nome": "L3 Decay", "stato": "da_fare"},
        ],
        "corrente": {"id": "l3_index", "nome": "L3 Index", "dalle": "03:16:08"},
    }


def test_la_rilettura_dice_da_quanto_gira_e_che_lavora(app, monkeypatch, tmp_path):
    adesso = _ts("2026-10-20 15:09:00")
    av = _av_indice()
    monkeypatch.setattr(
        app,
        "_avanzamento_indice",
        lambda partito: {
            "frase": "Ha già calcolato 10 pezzi in una fonte.",
            "salvato_ts": adesso - 456,
        },
    )
    monkeypatch.setitem(app._SONDE, "l3_index", app._avanzamento_indice)
    monkeypatch.setattr(app, "_step_al_lavoro", lambda run_id, adesso: "Indice di ricerca")
    registro = tmp_path / "run.log"
    registro.write_text("03:26:38 WARNING   [risorse] 'L3 Index' a 9.6 GB (budget 9.6 GB)\n")
    import os

    os.utime(registro, (_ts("2026-10-20 03:26:38"), _ts("2026-10-20 03:26:38")))

    app._segni_dello_step(av, "run-1", registro, adesso)

    c = av["corrente"]
    assert c["partito"] == "2026-10-20T03:16:08" and c["da_s"] == 42772

    assert c["ultimo_segno_s"] == 456
    assert c["come_va"] == "Lavora. Ha già calcolato 10 pezzi in una fonte."
    assert app._riga_avanzamento(av) == "Step 2 di 4, adesso Indice di ricerca, da 11 h 52 min."


def test_uno_step_zitto_col_processore_fermo_si_dice(app, monkeypatch, tmp_path):
    adesso = _ts("2026-10-20 15:09:00")
    av = _av_indice()
    av["corrente"]["id"] = "l3_decay"
    monkeypatch.setattr(app, "_step_al_lavoro", lambda run_id, adesso: None)
    registro = tmp_path / "run.log"
    registro.write_text("x\n")
    import os

    os.utime(registro, (adesso - 3 * 3600, adesso - 3 * 3600))
    av["corrente"]["dalle"] = "11:00:00"

    app._segni_dello_step(av, "run-1", registro, adesso)

    assert av["corrente"]["come_va"] == "Nessun segno da 3 h e il processore è fermo."


def test_la_previsione_non_promette_la_fine_di_uno_step_oltre_il_solito(app):
    adesso = _ts("2026-10-20 15:09:00")
    av = _av_indice()
    durate = {"L3 Index": 199.25, "L3 Fact Index": 0.75, "L3 Decay": 8.3}
    av["corrente"]["da_s"] = 42772
    p = app.previsione(av, durate, adesso)
    assert p["fine_prevista"] is None and p["restano_s"] is None
    assert p["oltre_il_solito"] == [
        {"nome": "Indice di ricerca", "da_s": 42772, "di_solito_s": 199}
    ]
    assert p["frase"] == (
        "Fine non prevedibile. Indice di ricerca gira da 11 h 52 min, di solito dura 3 min. "
        "Gli step dopo di solito durano 9 s."
    )

    av["corrente"]["da_s"] = 100
    p = app.previsione(av, durate, adesso)
    assert p["rilettura_s"] == round(199.25 - 100 + 0.75 + 8.3)
    assert "frase" not in p and p["fine_prevista"] is not None


def test_il_processore_dello_step_si_legge_dagli_script_marcati(app, monkeypatch):
    ps = "\n".join(
        [
            "77510   0:44.55 /x/.venv/bin/python /x/tools/secondbrain/sb-run.py --run r",
            "77532   0:00.10 uv run python /x/tools/cross-source/xs-pipeline-run.py --ingest",
            "77562   1:38.37 /x/.venv/bin/python3 /x/tools/cross-source/xs-pipeline-run.py --ingest",
            "60269  44:32.78 /x/.venv/bin/python3 /x/tools/cross-source/xs-l3-index.py --incremental",
            "70000  10:00.00 /x/.venv/bin/python3 /x/tools/cross-source/xs-l3-graph.py",
        ]
    )
    monkeypatch.setattr(
        app.subprocess,
        "run",
        lambda *a, **k: sp.CompletedProcess(a[0] if a else [], 0, stdout=ps, stderr=""),
    )

    class Custode:
        @staticmethod
        def marcato(pid, marca):

            return pid != 70000

    monkeypatch.setattr(app, "_custode", lambda: Custode)
    assert app._cpu_dello_step("r") == (pytest.approx(2672.78), "xs-l3-index.py")

""





from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CS = TOOLS / "cross-source"
for _p in (TOOLS, CS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import conto_lavoro as CL  # noqa: E402
from monitoring import pipeline_metrics as PM  # noqa: E402


RUNNER = Path(os.environ.get("F1_RUNNER") or CS / "xs-pipeline-run.py")


def _carica(nome: str):
    spec = importlib.util.spec_from_file_location(nome, RUNNER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod





def test_senza_variabile_scrivi_non_fa_niente(monkeypatch):
    monkeypatch.delenv(CL.VARIABILE, raising=False)
    assert CL.scrivi(CL.Conto("file", 3, davanti=10, invariati=7)) is None


def test_scrivi_e_leggi_fanno_il_giro(monkeypatch, tmp_path):
    dove = tmp_path / "c" / "conto.json"
    monkeypatch.setenv(CL.VARIABILE, str(dove))
    assert CL.scrivi(CL.Conto("file", 3, davanti=10, invariati=7)) == dove
    letto = CL.leggi(dove)
    assert letto == {
        "schema": 1,
        "unita": "file",
        "fatti": 3,
        "davanti": 10,
        "invariati": 7,
        "da_riprendere": 0,
        "niente_di_nuovo": False,
    }
    assert not (dove.parent / "conto.json.tmp").exists()


def test_niente_di_nuovo_solo_senza_fatti_e_senza_resto():
    assert CL.Conto("messaggio", 0, davanti=50, invariati=50).niente_di_nuovo
    assert not CL.Conto("messaggio", 0, da_riprendere=2).niente_di_nuovo


def test_unita_sconosciuta_e_negativi_si_rifiutano():
    with pytest.raises(ValueError):
        CL.Conto("litri", 1)
    with pytest.raises(ValueError):
        CL.Conto("file", -1)


def test_un_conto_di_un_giro_prima_non_vale(tmp_path):
    dove = tmp_path / "conto.json"
    CL.scrivi(CL.Conto("file", 1), dove)
    vecchio = time.time() - 60
    os.utime(dove, (vecchio, vecchio))
    assert CL.leggi(dove, non_prima_di=time.time() - 5) is None
    assert CL.leggi(dove) is not None
    (tmp_path / "rotto.json").write_text("{non json")
    assert CL.leggi(tmp_path / "rotto.json") is None





def test_i_campi_nuovi_si_scrivono_solo_se_ci_sono(monkeypatch, tmp_path):
    monkeypatch.setattr(PM, "SYSTEM_DIR", tmp_path)
    monkeypatch.setattr(PM, "METRICS_FILE", tmp_path / "m.jsonl")
    PM.log_pipeline_run("s", "l2", "x", "completed", 1.0)
    PM.log_pipeline_run(
        "s",
        "l2",
        "x",
        "completed",
        1.0,
        stadio_id="l2_merge",
        lavoro={"unita": "file", "fatti": 1},
        seg_ratio_inizio=0.12345,
        seg_ratio_fine=0.2,
    )
    vecchia, nuova = (json.loads(r) for r in (tmp_path / "m.jsonl").read_text().splitlines())
    assert not {"stadio_id", "lavoro", "seg_ratio_inizio", "seg_ratio_fine"} & set(vecchia)
    assert nuova["stadio_id"] == "l2_merge"
    assert nuova["lavoro"] == {"unita": "file", "fatti": 1}
    assert nuova["seg_ratio_inizio"] == 0.123 and nuova["seg_ratio_fine"] == 0.2





def _budget():
    import sbk_resources as R

    return R.Budget(
        total_ram=48 * 1024**3,
        job_bytes=12 * 1024**3,
        duckdb_bytes=1024**3,
        threads=1,
        pressure=R.pressure(),
    )


@pytest.fixture()
def orch(monkeypatch, tmp_path):
    import sbk_resources as R

    o = _carica("xpr_conto_lavoro")
    monkeypatch.setattr(R, "LEASE_DIR", tmp_path / "leases")
    monkeypatch.setattr(o, "_wait_and_budget", lambda nome: _budget())
    monkeypatch.setattr(o, "DATA_ROOT", tmp_path / "dati")
    monkeypatch.delenv("SBK_RUN_DIR", raising=False)
    monkeypatch.delenv("SBK_RUN_ID", raising=False)
    righe: list[dict] = []
    monkeypatch.setattr(PM, "log_pipeline_run", lambda *a, **k: righe.append(k))
    o._righe_misure = righe
    return o


def _stadio(tmp_path: Path, corpo: str) -> Path:
    script = tmp_path / "stadio.py"
    script.write_text(f"import sys\nsys.path.insert(0, {str(TOOLS)!r})\n{corpo}\n")
    return script


def test_la_catena_passa_il_file_e_mette_il_conto_nelle_misure(orch, tmp_path):
    ""
    nome = orch.CATENA_PER_ID["l2_sqi"].nome
    script = _stadio(
        tmp_path,
        "import conto_lavoro as C\nC.scrivi(C.Conto('messaggio', 4, davanti=40, invariati=36))",
    )
    ok, _ = orch._run_script_una_volta(nome, script, [])
    assert ok
    riga = orch._righe_misure[-1]
    assert riga["stadio_id"] == "l2_sqi"
    assert riga["lavoro"]["fatti"] == 4 and riga["lavoro"]["davanti"] == 40
    assert riga["seg_ratio_inizio"] is not None and riga["seg_ratio_fine"] is not None
    assert (tmp_path / "dati" / "system" / "conto-lavoro" / "l2_sqi.json").exists()


def test_uno_stadio_che_non_scrive_il_conto_ha_lavoro_vuoto(orch, tmp_path):
    nome = orch.CATENA_PER_ID["l2_sqi"].nome
    ok, _ = orch._run_script_una_volta(nome, _stadio(tmp_path, "pass"), [])
    assert ok
    assert orch._righe_misure[-1]["lavoro"] is None
    assert orch._righe_misure[-1]["stadio_id"] == "l2_sqi"


def test_la_lettura_l1_ha_la_chiave_l1_fonte(orch):
    fonte = next(iter(orch.L1_SCRIPTS_BASE))
    assert orch._stadio_id_di(fonte) == f"l1:{fonte}"
    assert orch._stadio_id_di("nessuno") is None
    assert orch._ambiente_dello_stadio(None) is None


def test_la_riga_del_lavoro():
    o = _carica("xpr_conto_lavoro_riga")
    assert o._riga_del_lavoro(None) == ""
    assert (
        o._riga_del_lavoro({"unita": "file", "fatti": 12, "davanti": 1982, "invariati": 1970})
        == "[lavoro] 12 file rifatti su 1982, 1970 uguali"
    )
    assert (
        o._riga_del_lavoro({"unita": "file", "fatti": 0, "davanti": 9, "niente_di_nuovo": True})
        == "[lavoro] nothing new (9 file checked)"
    )

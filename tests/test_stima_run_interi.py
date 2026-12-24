""







from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def _carica(nome: str, percorso: Path):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


XPR = _carica("xs_pipeline_run_stima_interi", ROOT / "tools/cross-source/xs-pipeline-run.py")
import stima_run as SR  # noqa: E402

ADESSO = datetime(2026, 12, 4, 6, 0)
LETTURE = {"email": "l1_phase1", "gdrive": "l1_phase1"}


def _run(
    radice: Path,
    nome: str,
    inizio: datetime,
    scarico_s: int,
    rilettura_s: int,
    *,
    passi=28,
    forma="poi-ingest",
    ripreso=False,
    rc_finale=0,
) -> tuple[Path, datetime]:
    ""
    giro = radice / "work" / "sbk" / "pipeline-fullrun" / nome
    giro.mkdir(parents=True, exist_ok=True)
    f = lambda t: t.strftime("%d/%m %H:%M:%S")  # noqa: E731
    tc = inizio + timedelta(seconds=scarico_s)
    t1 = tc + timedelta(seconds=rilettura_s)
    testa = f"{f(inizio)}\tINIZIO\t{passi} passi\t{forma}" + ("\tripreso" if ripreso else "")
    righe = [
        testa,
        f"{f(tc - timedelta(seconds=30))}\tgdrive\ttent.1\trc=0\t{scarico_s - 40}s\t",
        f"{f(tc)}\tbackup-kb\trc=0\tcopia.tar.gz",
        f"{f(t1)}\tingest\ttent.1\trc={rc_finale}\t{rilettura_s}s\t",
        f"{f(t1)}\tFINE\tnon chiusi: nessuno",
    ]
    (giro / "esiti.tsv").write_text("\n".join(righe) + "\n", encoding="utf-8")
    return giro / "esiti.tsv", tc


def _righe_del_run(
    tc_locale: datetime, scarto_h: int, lettura_s: float, indice_s: float
) -> list[dict]:
    ""
    t = tc_locale - timedelta(hours=scarto_h)
    out = []
    for fonte, quota in (("email", 0.25), ("gdrive", 0.75)):
        t += timedelta(seconds=lettura_s * quota)
        out.append(
            {
                "ts": t.strftime("%Y-%m-%dT%H:%M:%S"),
                "source": fonte,
                "status": "completed",
                "duration_s": lettura_s * quota,
                "caller": "orchestrator",
            }
        )
    t += timedelta(seconds=indice_s)
    out.append(
        {
            "ts": t.strftime("%Y-%m-%dT%H:%M:%S"),
            "stadio_id": "l3_index",
            "status": "completed",
            "duration_s": indice_s,
            "caller": "orchestrator",
        }
    )
    return out


def _tre_run(tmp_path: Path, *, giri_piccoli: int = 20):
    ""
    metrics: list[dict] = []
    diari = []

    for nome, ini, sc, le, ix, h in (
        ("2026-10-30-app-full-run", datetime(2026, 10, 30, 22, 0), 12_909, 1_473, 4_959, 1),
        ("2026-11-19-app-full-run", datetime(2026, 11, 19, 1, 1), 11_229, 1_968, 7_552, 1),
        ("2026-12-02-app-full-run", datetime(2026, 12, 2, 22, 54, 42), 11_067, 1_875, 1_549, 7),
    ):
        diario, tc = _run(tmp_path, nome, ini, sc, int(le + ix))
        diari.append(diario)
        metrics += _righe_del_run(tc, h, le, ix)

    for i in range(giri_piccoli):
        t = datetime(2026, 11, 25, 8, 0) + timedelta(hours=i)
        for fonte in ("email", "gdrive"):
            metrics.append(
                {
                    "ts": t.strftime("%Y-%m-%dT%H:%M:%S"),
                    "source": fonte,
                    "status": "completed",
                    "duration_s": 0.5,
                    "caller": "orchestrator",
                }
            )
        metrics.append(
            {
                "ts": t.strftime("%Y-%m-%dT%H:%M:%S"),
                "stadio_id": "l3_index",
                "status": "completed",
                "duration_s": 100.0,
                "caller": "orchestrator",
            }
        )
    f = tmp_path / "pipeline-metrics.jsonl"
    f.write_text("".join(json.dumps(r) + "\n" for r in metrics), encoding="utf-8")
    return [f], diari


def _stima(metrics, diari):
    return SR.stima_prima(
        "ingest",
        abbonamento_libero=True,
        adesso=ADESSO,
        corsie=[["gdrive"]],
        catena=XPR,
        righe_modelli=[],
        metrics=metrics,
        diari=diari,
        nomi={},
        letture=LETTURE,
    )


def _step(stima, sid):
    return next(s for s in stima["step"] if s["id"] == sid)


def test_la_lettura_vale_quanto_e_durata_nei_run_interi(tmp_path):
    metrics, diari = _tre_run(tmp_path)
    lettura = _step(_stima(metrics, diari), "l1_phase1")

    assert lettura["s"] == 1_875.0
    assert lettura["misure"] == 3 and lettura["da_dove"] == "run_interi"


def test_l_indice_vale_quanto_e_durato_nei_run_interi(tmp_path):
    metrics, diari = _tre_run(tmp_path)
    indice = _step(_stima(metrics, diari), "l3_index")

    assert indice["s"] == 4_959.0


def test_lo_scarico_vale_lo_scarico_intero_dei_run(tmp_path):
    metrics, diari = _tre_run(tmp_path)
    st = _stima(metrics, diari)
    scarico = _step(st, "l0_download")



    assert (
        scarico["s"] == 11_219.0

        and scarico["da_dove"] == "senza_falliti_almeno"
        and scarico["run_interi_s"] == 11_229.0
        and scarico["misure"] == 3
    )
    assert st["scarico"]["corsie_s"] is not None
    assert st["scarico"]["corsie"][0]["passi"] == ["gdrive"]


def test_il_fuso_si_trova_per_run(tmp_path):
    metrics, diari = _tre_run(tmp_path, giri_piccoli=0)
    runs = SR.run_interi(metrics=metrics, diari=diari, nomi={}, letture=LETTURE, passi_del_piano=28)
    assert [r["legato"] for r in runs] == [True, True, True]
    assert [round(r["stadi"]["l1_phase1"]) for r in runs] == [1_473, 1_968, 1_875]


def test_non_sono_run_interi_il_ripreso_il_parziale_il_fallito_e_lo_scarico_solo(tmp_path):
    metrics, diari = _tre_run(tmp_path, giri_piccoli=0)
    altri = [
        _run(
            tmp_path, "2026-11-05-app-full-run", datetime(2026, 11, 5, 1, 0), 3_864, 4_661, passi=10
        )[0],
        _run(
            tmp_path,
            "2026-12-03-app-full-run-ripreso",
            datetime(2026, 12, 3, 9, 0),
            100,
            100,
            ripreso=True,
        )[0],
        _run(
            tmp_path, "2026-12-01-app-full-run", datetime(2026, 12, 1, 9, 0), 100, 100, rc_finale=1
        )[0],
        _run(
            tmp_path,
            "2026-10-20-app-full-run",
            datetime(2026, 10, 20, 9, 0),
            100,
            100,
            forma="solo L0",
        )[0],
    ]
    runs = SR.run_interi(
        metrics=metrics, diari=[*diari, *altri], nomi={}, letture=LETTURE, passi_del_piano=28
    )
    assert len(runs) == 3


def test_un_run_senza_misure_alla_fine_conta_lo_scarico_ma_non_gli_stadi(tmp_path):
    metrics, diari = _tre_run(tmp_path, giri_piccoli=0)
    solo = _run(tmp_path, "2026-11-28-app-full-run", datetime(2026, 11, 28, 9, 0), 9_000, 500)[0]
    runs = SR.run_interi(
        metrics=metrics, diari=[*diari, solo], nomi={}, letture=LETTURE, passi_del_piano=28
    )
    senza = next(r for r in runs if r["run"].startswith("2026-11-28"))
    assert senza["legato"] is False and senza["stadi"] == {}
    misure = SR.misure_dei_run_interi(runs)
    assert misure["l0_download"].misure == 4 and misure["l1_phase1"].misure == 3


def test_con_meno_di_tre_run_interi_resta_la_stima_di_prima(tmp_path):
    metrics, diari = _tre_run(tmp_path)
    st = _stima(metrics, diari[:2])
    assert _step(st, "l0_download")["da_dove"] != "run_interi"
    assert _step(st, "l1_phase1")["da_dove"] != "run_interi"
    assert "corsie_s" not in st["scarico"]


def test_il_totale_non_resta_sotto_i_run_veri(tmp_path):
    metrics, diari = _tre_run(tmp_path)
    st = _stima(metrics, diari)

    assert st["totale_s"] >= 14_491

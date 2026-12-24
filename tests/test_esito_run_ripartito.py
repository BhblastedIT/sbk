""







from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
QUI = ROOT / "tools" / "secondbrain"
for _p in (ROOT / "tools", ROOT / "tools" / "cross-source", QUI):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import esito_rilettura as ER  # noqa: E402

STADI = ["l3_extract", "l3_extract_rel"]


@pytest.fixture()
def app(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("sb_app_esito_ripartito", QUI / "sb-app.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_esito_ripartito"] = mod
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "FILE_RIPARTENZA", tmp_path / "system" / "ripartenza-abbonamento.json")
    return mod


def _ripartenza(cartella: Path, *, chiusa=True, fermata=False, aspetta=False, fine=True) -> None:
    ""
    (cartella / "log").mkdir(parents=True, exist_ok=True)
    saltati = [(s, "senza_abbonamento") for s in STADI] if aspetta else []
    stadi = tuple(ER.EsitoStadio(i, "saltato", m) for i, m in saltati) + tuple(
        ER.EsitoStadio(s, "chiuso") for s in STADI if not aspetta
    )
    e = ER.EsitoRilettura(1, "tutto", 2 if saltati else 0, "x", "", "", stadi)
    ER.scrivi(ER.percorso_accanto(cartella / "log" / "tutto.log"), e)
    righe = [
        "04/12 09:12:00\tINIZIO\t0 passi\tpoi-tutto\triparte o per l'abbonamento",
        "04/12 09:13:00\tbackup-kb\trc=0\tfinto",
        f"04/12 09:40:00\ttutto\ttent.1\trc={0 if chiusa else 1}\t{'esito=chiuso' if chiusa else 'esito=fallito'}",
    ]
    if fine:
        righe.append(
            "04/12 09:40:01\tFINE\tFERMATO\tnon chiusi: tutto"
            if fermata
            else "04/12 09:40:01\tFINE\tnon chiusi: nessuno"
        )
    (cartella / "esiti.tsv").write_text("\n".join(righe) + "\n")


def _memoria(app, origine: Path, ripartenza: Path) -> None:
    app.FILE_RIPARTENZA.parent.mkdir(parents=True, exist_ok=True)
    app.FILE_RIPARTENZA.write_text(
        json.dumps(
            {
                "origine": str(origine),
                "lanci": [
                    {
                        "quando": "2026-12-04T09:12:05+00:00",
                        "cartella": str(ripartenza),
                        "run_id": "r1",
                        "stadi": STADI,
                    }
                ],
                "ultimo_sguardo": "2026-12-04T09:12:05+00:00",
            }
        )
    )


def _fatti(origine: Path) -> dict:
    ""
    return {
        "schema": 1,
        "run_id": "o1",
        "cartella": str(origine),
        "tipo": "full_run",
        "finale": "tutto",
        "esito": "finito",
        "salute": "ok",
        "simbolo": "spunta",
        "inizio": "2026-12-04T04:15:14",
        "fine": "2026-12-04T08:50:00",
        "durata_s": 16486,
        "fasi": [{"id": "scarico", "fine": "2026-12-04T06:00:00", "esito": "fatto"}],
        "copia": {"esito": "fatto"},
        "fonti": {"chiuse": 21, "totale": 21},
        "stadi": {"chiusi": 42, "totale": 42, "fuori": 1},
        "non_chiusi": [],
        "saltati": [],
        "da_riprendere": [],
        "continua": list(STADI),
    }


def _esito(app, origine):
    return app._esito_run(_fatti(origine), [], None, None)


def test_dopo_la_ripartenza_chiusa_l_esito_lo_dice(app, tmp_path):
    origine, rip = tmp_path / "origine", tmp_path / "rip"
    origine.mkdir()
    _ripartenza(rip)
    _memoria(app, origine, rip)
    e = _esito(app, origine)
    assert e["ripartito"]["ora"] == "09:12" and e["ripartito"]["stadi"] == STADI
    assert e["capsula"]["frase"].endswith(app.P.CAPSULA["ripartito"].format(ora="09:12"))
    assert app.P.ESITO_RUN["ripartito"].format(ora="09:12") in e["righe"]["manca"]

    assert e["continua"] == []
    assert app.P.ESITO_RUN["manca_continua"] not in e["righe"]["manca"]

    cap = app._capsula({"inizio": "2026-12-04T04:15:14", "esito": "finito", "tipo": "full_run"}, e)
    assert cap["frase"] == e["capsula"]["frase"]


def test_prima_della_ripartenza_l_esito_resta_com_era(app, tmp_path):
    origine = tmp_path / "origine"
    origine.mkdir()
    e = _esito(app, origine)
    assert "ripartito" not in e
    assert e["continua"] == STADI
    assert app.P.ESITO_RUN["manca_continua"] in e["righe"]["manca"]


@pytest.mark.parametrize(
    "come",
    [
        {"chiusa": False},
        {"fermata": True},
        {"aspetta": True},
        {"fine": False},
    ],
    ids=["rilettura_non_chiusa", "fermata_da_owner", "aspetta_ancora", "ancora_senza_fine"],
)
def test_una_ripartenza_che_non_ha_chiuso_non_si_dice_chiusa(app, tmp_path, come):
    origine, rip = tmp_path / "origine", tmp_path / "rip"
    origine.mkdir()
    _ripartenza(rip, **come)
    _memoria(app, origine, rip)
    e = _esito(app, origine)
    assert "ripartito" not in e
    assert app.P.CAPSULA["ripartito"].format(ora="09:12") not in e["capsula"]["frase"]


def test_la_ripartenza_di_un_altro_run_non_vale(app, tmp_path):
    origine, altro, rip = tmp_path / "origine", tmp_path / "altro", tmp_path / "rip"
    origine.mkdir()
    altro.mkdir()
    _ripartenza(rip)
    _memoria(app, altro, rip)
    assert "ripartito" not in _esito(app, origine)


def test_una_memoria_storta_non_toglie_l_esito(app, tmp_path):
    origine = tmp_path / "origine"
    origine.mkdir()
    app.FILE_RIPARTENZA.parent.mkdir(parents=True, exist_ok=True)
    app.FILE_RIPARTENZA.write_text("{rotto")
    e = _esito(app, origine)
    assert e is not None and "ripartito" not in e


@pytest.mark.parametrize(
    "lingua,pillola,frase",
    [
        ("en", "model steps restarted at 09:12 and closed", "The model steps restarted at 09:12 with a free subscription and closed."),
        ("it", "stadi coi modelli ripartiti alle 09:12 e chiusi", "Gli stadi coi modelli sono ripartiti alle 09:12 con un abbonamento libero e hanno chiuso."),
    ],
)
def test_le_parole_nelle_due_lingue(lingua, pillola, frase):
    codice = (
        "import json,sys; sys.path.insert(0, sys.argv[1]); import sb_parole as P; "
        "print(json.dumps([P.CAPSULA['ripartito'], P.ESITO_RUN['ripartito']]))"
    )
    r = subprocess.run(
        [sys.executable, "-c", codice, str(QUI)],
        capture_output=True,
        text=True,
        env={**os.environ, "SB_LINGUA": lingua},
        timeout=60,
    )
    assert r.returncode == 0, r.stderr[-1500:]
    c, e = json.loads(r.stdout)
    assert c.format(ora="09:12") == pillola and e.format(ora="09:12") == frase

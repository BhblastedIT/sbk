""







from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]



_FIGLIO = r"""
import importlib.util, json, sys
from pathlib import Path
ROOT, CARTELLA, OP = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
ARG = json.loads(sys.argv[4])
for p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
    sys.path.insert(0, str(p))
spec = importlib.util.spec_from_file_location("sb_app_lingua", ROOT / "tools/secondbrain/sb-app.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["sb_app_lingua"] = mod
spec.loader.exec_module(mod)
mod.FULLRUN = CARTELLA / "pipeline-fullrun"
mod.SYSTEM = CARTELLA / "system"
mod.RUNS = mod.SYSTEM / "secondbrain-app-runs.jsonl"
mod.DIARIO_TERMINALE = mod.SYSTEM / "runs-da-terminale.jsonl"
out = {"file": mod.__file__}
if OP == "giro":
    giro = mod._ultimo_giro_l0()
    giro["vivo"] = False
    giro.update(mod._giro_intero(giro, []))
    out.update(giro=giro, capsula=mod._capsula(giro))
elif OP == "date":
    out["date"] = {ts: [mod._dal(ts), mod._del(ts), mod._wa_fino(ts), mod._dal_breve(ts)] for ts in ARG}
elif OP == "da_quanto":
    out["da_quanto"] = [mod._da_quanto(ts) for ts in ARG]
elif OP == "racconto":
    out["racconto"] = [mod._racconto(e, "", []) for e in ARG]
elif OP == "terminale":
    out["terminale"] = mod._esito_terminale("giro", ARG["rc"], ARG["cartella"])
elif OP == "fine_giro":
    out["fine_giro"] = mod._fine_giro(Path(ARG))
elif OP == "copie":
    mod.REGISTRO_COPIE = CARTELLA / "backup-stderr.log"
    mod.REGISTRO_COPIE.write_text("[INFO] niente\n", encoding="utf-8")
    out["copie"] = [
        mod._giro_della_domenica(
            [{"key": mod.SERVIZIO_COPIE, "outcome": "failed", "last_run": ts,
              "detail": "40.0 GiB free, guard needs 120.0 GiB"}]
        ).get("frase")
        for ts in ARG
    ]
print(json.dumps(out, ensure_ascii=False))
"""


def _motore(lingua: str, cartella: Path, op: str, arg=None) -> dict:
    r = subprocess.run(
        [sys.executable, "-c", _FIGLIO, str(ROOT), str(cartella), op, json.dumps(arg)],
        capture_output=True,
        text=True,
        timeout=180,
        env={**os.environ, "SB_LINGUA": lingua},
        cwd=str(cartella),
    )
    assert r.returncode == 0, r.stderr[-3000:]
    out = json.loads(r.stdout.strip().splitlines()[-1])

    assert Path(out["file"]).resolve() == (ROOT / "tools/secondbrain/sb-app.py").resolve()
    return out


def _ieri(ora: str) -> str:
    return (datetime.now() - timedelta(days=1)).strftime(f"%d/%m {ora}")


def _oggi(ora: str) -> str:
    return datetime.now().strftime(f"%d/%m {ora}")


def _diario(cartella: Path, righe: list[str], nome: str = "2026-12-02-app-full-run-225442") -> Path:
    d = cartella / "pipeline-fullrun" / f"{datetime.now():%Y}{nome[4:]}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "esiti.tsv").write_text("\n".join(righe) + "\n", encoding="utf-8")
    return d


def _run_finito(fine: str) -> list[str]:
    return [
        f"{_ieri('22:54:42')}\tINIZIO\t28 passi\tpoi-ingest",
        f"{_oggi('01:58:07')}\tgdrive\ttent.2\trc=0\t2959s\t",
        f"{_oggi('01:59:09')}\tbackup-kb\trc=0\tcopia.tar.gz",
        f"{_oggi('03:27:32')}\tingest\ttent.1\trc=0\t5302s\t",
        f"{_oggi('03:27:32')}\tFINE\t{fine}",
    ]


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_un_run_finito_bene_non_e_incompleto_in_nessuna_lingua(tmp_path, lingua):
    ""
    _diario(tmp_path, _run_finito("non chiusi: nessuno"))
    out = _motore(lingua, tmp_path, "giro")
    giro, capsula = out["giro"], out["capsula"]
    assert giro["non_chiusi_lista"] == []
    assert giro["non_chiusi"] == "nessuno"
    assert giro["tipo"] == "full_run"
    assert giro["esito"] == "finito"
    assert (capsula["simbolo"], capsula["salute"]) == ("spunta", "ok")
    assert "incomplet" not in capsula["frase"]


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_una_fonte_non_chiusa_e_incompleta_in_tutte_e_due_le_lingue(tmp_path, lingua):
    _diario(tmp_path, _run_finito("non chiusi: gdrive, slack"))
    giro = _motore(lingua, tmp_path, "giro")["giro"]
    assert giro["non_chiusi_lista"] == ["gdrive", "slack"]
    assert giro["non_chiusi"] == "gdrive, slack"
    assert giro["esito"] == "incompleto"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_un_run_fermato_legge_l_elenco_dopo_fermato(tmp_path, lingua):
    _diario(tmp_path, _run_finito("FERMATO\tnon chiusi: gdrive"))
    giro = _motore(lingua, tmp_path, "giro")["giro"]
    assert giro["fermato"] is True
    assert giro["non_chiusi_lista"] == ["gdrive"]
    assert giro["esito"] == "fermato"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_uno_scarico_senza_rilettura_e_uno_scarico_in_tutte_e_due_le_lingue(tmp_path, lingua):
    ""
    _diario(
        tmp_path,
        [
            f"{_ieri('01:54:00')}\tINIZIO\t28 passi\tsolo L0",
            f"{_ieri('02:52:00')}\tgdrive\ttent.1\trc=0\t100s\t",
            f"{_ieri('02:52:01')}\tFINE\tnon chiusi: nessuno",
        ],
        nome="2026-12-01-l0-refresh",
    )
    out = _motore(lingua, tmp_path, "giro")
    assert out["giro"]["tipo"] == "scarico"
    assert (out["capsula"]["simbolo"], out["capsula"]["salute"]) == ("pallino", "neutra")
    assert out["giro"]["titolo"] == ("Ultimo scarico" if lingua == "it" else "Last download")


def _ts(giorni: int, ora: str = "09:46:00") -> str:
    return (datetime.now() - timedelta(days=giorni)).strftime(f"%Y-%m-%dT{ora}")


def test_le_date_con_la_preposizione_non_cambiano_in_italiano(tmp_path):
    ""
    otto = datetime.now().replace(day=8)
    if (datetime.now().date() - otto.date()).days in (0, 1):
        otto = (otto - timedelta(days=40)).replace(day=8)
    date = [_ts(0), _ts(1), _ts(5), otto.strftime("%Y-%m-%dT10:00:00"), "2025-04-05T10:00:00"]
    out = _motore("it", tmp_path, "date", date)["date"]
    assert out[date[0]][0].startswith("da oggi alle ")
    assert out[date[1]][0].startswith("da ieri alle ")
    assert out[date[2]][0].startswith("dal ") and out[date[2]][1].startswith("del ")
    assert out[date[2]][2].startswith("fino al ")
    assert out[date[3]][0].startswith("dall'8 ") and out[date[3]][1].startswith("dell'8 ")
    assert out[date[3]][2].startswith("fino all'8 ") and out[date[3]][3].startswith("dall'8 ")
    assert out[date[4]] == [
        "dal 5 aprile 2025",
        "del 5 aprile 2025",
        "fino al 5 aprile 2025",
        "dal 5 apr 2025",
    ]


def test_le_date_con_la_preposizione_in_inglese(tmp_path):
    date = [_ts(0), _ts(1), "2025-04-05T10:00:00"]
    out = _motore("en", tmp_path, "date", date)["date"]
    assert out[date[0]][0].startswith("since today at ")
    assert out[date[1]][2].startswith("until yesterday at ")
    assert out[date[2]] == [
        "since April 5 2025",
        "of April 5 2025",
        "until April 5 2025",
        "since Apr 5 2025",
    ]


def test_da_quanto_in_inglese_dice_for_e_non_in(tmp_path):
    ""


    ts = [
        (datetime.now() - timedelta(hours=4, minutes=5)).strftime("%Y-%m-%dT%H:%M:%S"),
        _ts(3, "00:00:00"),
    ]
    en = _motore("en", tmp_path, "da_quanto", ts)["da_quanto"]
    it = _motore("it", tmp_path, "da_quanto", ts)["da_quanto"]
    assert en == ["for 4 hours", "for 3 days"]
    assert it == ["da 4 ore", "da 3 giorni"]


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_un_run_interrotto_dal_riavvio_lo_dice_in_tutte_e_due_le_lingue(tmp_path, lingua):
    ""
    casi = [
        {
            "esito": "interrotto",
            "frase": "the Mac restarted (02/12 03:00)",
            "motivo_tipo": "riavvio",
        },
        {
            "esito": "interrotto",
            "frase": "il Mac si e' riavviato (02/12 03:00)",
            "motivo_tipo": "riavvio",
        },

        {"esito": "interrotto", "frase": "the Mac restarted (02/12 03:00)"},
        {
            "esito": "interrotto",
            "frase": "the run keeper closed without writing the end",
            "motivo_tipo": "custode",
        },
    ]
    out = _motore(lingua, tmp_path, "racconto", casi)["racconto"]
    riavvio = (
        "Interrotto, il Mac si è riavviato."
        if lingua == "it"
        else "Interrupted, the Mac restarted."
    )
    assert out[:3] == [riavvio, riavvio, riavvio]
    assert out[3] != riavvio


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_la_fine_del_giro_da_terminale_non_chiama_nessuno_una_fonte(tmp_path, lingua):
    d = _diario(tmp_path, _run_finito("non chiusi: nessuno"))
    frase = _motore(lingua, tmp_path, "terminale", {"rc": 1, "cartella": str(d)})["terminale"][1]
    assert "nessuno" not in frase
    assert _motore(lingua, tmp_path, "fine_giro", str(d))["fine_giro"] == "nessuno"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_la_frase_del_disco_sceglie_il_tempo_dai_giorni_in_tutte_e_due_le_lingue(tmp_path, lingua):
    ""

    frasi = _motore(lingua, tmp_path, "copie", [_ts(0), _ts(1), _ts(5)])["copie"]
    presente = ("Manca spazio sul disco", "The disk is out of space")[lingua == "en"]
    passato = ("mancava spazio", "space was missing")[lingua == "en"]
    assert frasi[0].startswith(presente) and frasi[1].startswith(presente)
    assert passato in frasi[2] and not frasi[2].startswith(presente)
    if lingua == "en":
        assert all("oggi" not in f for f in frasi)

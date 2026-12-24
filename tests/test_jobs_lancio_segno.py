""






from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JB_SH = ROOT / "tools" / "jobs" / "jb.sh"
sys.path.insert(0, str(ROOT / "tools" / "jobs"))

import jb_model  # noqa: E402

LAB = "com.sbk.prova-segno"


def _ambiente(radice: Path) -> dict[str, str]:

    return {
        "HOME": str(radice),
        "PATH": "/usr/bin:/bin",
        "SBK": str(ROOT),
        "SBK_JOBS_ROOT": str(radice / "jobs"),
    }


def _eventi(radice: Path) -> list[dict]:
    out = []
    for f in sorted((radice / "jobs").glob("events-*.jsonl")):
        out += [json.loads(r) for r in f.read_text().splitlines() if r.strip()]
    return out


def _giro_shell(radice: Path) -> None:
    subprocess.run(
        [
            "/usr/bin/env",
            "-i",
            *[f"{k}={v}" for k, v in _ambiente(radice).items()],
            "/bin/bash",
            "-c",
            f'source "{JB_SH}"; jb_start {LAB}; jb_done ok "fatto"',
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )


def _segno(radice: Path, eta_s: float = 0) -> Path:
    f = radice / "jobs" / f"lancio-{LAB}.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("launched from the app\n")
    if eta_s:
        t = time.time() - eta_s
        os.utime(f, (t, t))
    return f


def test_modulo_dalla_copia():
    print(jb_model.__file__)
    assert jb_model.LANCIO_VALE_S == 120


def test_jb_sh_scrive_sotto_la_radice_spostata(tmp_path):
    _giro_shell(tmp_path)
    ev = _eventi(tmp_path)
    assert [e["phase"] for e in ev] == ["start", "end"]
    assert all("[manuale]" not in (e.get("detail") or "") for e in ev)


def test_jb_sh_col_segno_giovane_e_a_mano_e_lo_consuma(tmp_path):
    f = _segno(tmp_path)
    _giro_shell(tmp_path)
    ev = _eventi(tmp_path)
    assert all("[manuale]" in e["detail"] for e in ev), ev
    assert not f.exists() and f.with_name(f.name + ".usato").exists()

    _giro_shell(tmp_path)
    assert all("[manuale]" not in (e.get("detail") or "") for e in _eventi(tmp_path)[2:])


def test_jb_sh_col_segno_vecchio_non_e_a_mano(tmp_path):
    f = _segno(tmp_path, eta_s=jb_model.LANCIO_VALE_S + 60)
    _giro_shell(tmp_path)
    assert all("[manuale]" not in (e.get("detail") or "") for e in _eventi(tmp_path))
    assert f.exists()


def _giro_python(radice: Path) -> None:
    codice = (
        f"import sys; sys.path.insert(0, {str(ROOT / 'tools' / 'jobs')!r})\n"
        "from jb_auto import aggancia, esito\n"
        f"aggancia({LAB!r})\n"
        "esito('ok', 'fatto')\n"
    )
    subprocess.run(
        [
            "/usr/bin/env",
            "-i",
            *[f"{k}={v}" for k, v in _ambiente(radice).items()],
            sys.executable,
            "-c",
            codice,
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )


def test_jb_auto_col_segno_e_a_mano(tmp_path):
    f = _segno(tmp_path)
    _giro_python(tmp_path)
    ev = _eventi(tmp_path)
    assert len(ev) == 2 and all("[manuale]" in e["detail"] for e in ev), ev
    assert f.with_name(f.name + ".usato").exists()


def test_jb_auto_senza_segno_e_schedulato(tmp_path):
    _giro_python(tmp_path)
    ev = _eventi(tmp_path)
    assert len(ev) == 2 and all("[manuale]" not in (e.get("detail") or "") for e in ev)


def test_lanciato_dall_app_finestra(tmp_path, monkeypatch):
    monkeypatch.setattr(jb_model, "JOBS_ROOT", tmp_path / "jobs")
    f = _segno(tmp_path)
    assert jb_model.lanciato_dall_app(LAB, consuma=False)
    assert not jb_model.lanciato_dall_app(LAB, adesso=time.time() + 200, consuma=False)
    assert jb_model.lanciato_dall_app(LAB)
    assert not f.exists() and not jb_model.lanciato_dall_app(LAB)


def test_stato_dal_nome_una_regola_sola():
    assert jb_model.stato_dal_nome("com.a.plist") == ("com.a", "on")
    assert jb_model.stato_dal_nome("com.a.plist.disabled-20261019") == ("com.a", "off")
    assert jb_model.stato_dal_nome("com.a.plist.spento") == ("com.a", "off")
    assert jb_model.stato_dal_nome("com.a.plist.fatto") == ("com.a", "done")
    assert jb_model.stato_dal_nome("com.a.plist.bak") == ("com.a", "off")
    assert jb_model.stato_dal_nome("note.txt") == ("", "")
    assert jb_model.data_dal_nome("com.a.plist.disabled-20261019") == "2026-10-19"
    assert jb_model.data_dal_nome("com.a.plist.disabled-20261019-2") == "2026-10-19"
    assert jb_model.data_dal_nome("com.a.plist.spento") is None

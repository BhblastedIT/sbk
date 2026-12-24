""





from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "sb_pipeline_ctl_audit2811", ROOT / "tools" / "util" / "sb-pipeline-ctl.py"
)
ctl = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ctl)

HOME = Path.home()


@pytest.fixture
def finti(monkeypatch):
    righe = [
        (26347, "Thu Nov 26 15:59:12 2026", "/opt/homebrew/opt/postgresql@16/bin/postgres"),
        (14047, "Sat Nov 28 16:04:01 2026", "/x/Google Chrome for Testing"),
        (52560, "Fri Nov 27 01:47:00 2026", "/usr/bin/python3"),
        (377, "Thu Nov 26 06:21:44 2026", "/usr/libexec/servizio"),
        (900, "Thu Nov 26 06:21:44 2026", "/Applications/Qualcosa.app/Contents/MacOS/Qualcosa"),
        (901, "Thu Nov 26 06:21:44 2026", "/usr/libexec/illeggibile"),
        (14063, "Sat Nov 28 16:04:02 2026", "/x/Helpers/chrome_crashpad_handler"),
    ]
    cartelle = {
        26347: str(HOME / ".sbk-data/work/acme/f4e-tools/pg"),
        14047: str(HOME / ".sbk-data/work/acme/website/giro3/S2a"),
        52560: "/private/tmp/claude-501/abc/scratchpad/r2",
        377: str(HOME / ".sbk-data/work/servizio"),
        900: "/",
        901: None,
        14063: str(HOME / ".sbk-data/work/acme/website/giro3/S2a"),
    }
    monkeypatch.setattr(ctl, "_ps_padre_uno", lambda: righe)
    monkeypatch.setattr(ctl, "_pid_servizi_launchd", lambda: {377})
    monkeypatch.setattr(ctl, "_cartella_corrente", lambda pid: cartelle[pid])


def test_orfani_tiene_solo_le_cartelle_di_lavoro_e_non_i_servizi(finti):
    pids = [x["pid"] for x in ctl._orfani()]

    assert pids == [26347, 52560, 14047]


def test_orfani_non_stampa_righe_di_comando_ed_esce_zero(finti, capsys):
    assert ctl.cmd_orfani() == 0
    out = capsys.readouterr().out
    assert "postgres" in out and "Google Chrome for Testing" in out
    assert "~/.sbk-data/work/acme/f4e-tools/pg" in out

    assert "/opt/homebrew/opt" not in out
    assert "Nothing is closed" in out




def test_orfani_vuoto(monkeypatch, capsys):
    monkeypatch.setattr(ctl, "_ps_padre_uno", lambda: [])
    monkeypatch.setattr(ctl, "_pid_servizi_launchd", lambda: set())
    assert ctl.cmd_orfani() == 0
    assert "nessuno" in capsys.readouterr().out


def test_check_non_guarda_gli_orfani(monkeypatch):
    def vietato():
        raise AssertionError("check non deve chiamare _orfani")

    monkeypatch.setattr(ctl, "_orfani", vietato)
    monkeypatch.setattr(ctl, "_ps_sbk", lambda: [])
    monkeypatch.setattr(ctl, "_locks", lambda: [])
    monkeypatch.setattr(ctl, "pressure", lambda: SimpleNamespace(seg_ratio=0.1))
    assert ctl.cmd_check() == 0
    assert ctl.cmd_check(cleanup=True, force=True) == 0


def test_check_usa_la_soglia_di_ammissione_della_scala(monkeypatch):
    ""
    monkeypatch.setattr(ctl, "_ps_sbk", lambda: [])
    monkeypatch.setattr(ctl, "_locks", lambda: [])
    monkeypatch.setattr(ctl, "SEG_ADMIT_MAX", 0.75)
    monkeypatch.setattr(ctl, "pressure", lambda: SimpleNamespace(seg_ratio=0.72))
    assert ctl.cmd_check() == 0
    monkeypatch.setattr(ctl, "pressure", lambda: SimpleNamespace(seg_ratio=0.76))
    assert ctl.cmd_check() != 0

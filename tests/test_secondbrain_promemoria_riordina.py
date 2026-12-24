""



from __future__ import annotations

import importlib.util
import inspect
import plistlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _modulo():
    spec = importlib.util.spec_from_file_location(
        "r9_costruisci_riordina", ROOT / "tools/secondbrain/promemoria/costruisci.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["r9_costruisci_riordina"] = m
    spec.loader.exec_module(m)
    return m


def _casa(m, monkeypatch, tmp_path):
    casa = tmp_path / "casa"
    app = (
        casa
        / "Library/Application Support/SecondBrain Promemoria.noindex/SecondBrain Promemoria.app"
    )
    prima = casa / "Applications/SecondBrain Promemoria.app"
    agenti = casa / "Library/LaunchAgents"
    agenti.mkdir(parents=True)
    (prima / "Contents/MacOS").mkdir(parents=True)
    (prima / "Contents/MacOS/sb-promemoria").write_text("eseguibile finto")
    monkeypatch.setattr(m, "APP", app)
    monkeypatch.setattr(m, "APP_DI_PRIMA", prima)
    monkeypatch.setattr(m, "ESEGUIBILE", app / "Contents/MacOS/sb-promemoria")
    monkeypatch.setattr(m, "COLLEGAMENTO", casa / ".local/bin/sb-promemoria")
    monkeypatch.setattr(m, "PLIST", agenti / "com.sbk.promemoria.plist")
    monkeypatch.setattr(m, "PLIST_SPENTO", agenti / "com.sbk.promemoria.plist.spento")
    chiamate = []

    def run(cmd, **kw):
        chiamate.append([str(c) for c in cmd])
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(m.subprocess, "run", run)
    return app, prima, agenti, chiamate


def _plist(percorso: Path, eseguibile: Path) -> None:
    with open(percorso, "wb") as fh:
        plistlib.dump(
            {
                "Label": "com.sbk.promemoria",
                "ProgramArguments": [str(eseguibile), "allinea"],
                "StartInterval": 120,
            },
            fh,
        )


def test_riordina_non_registra_il_percorso_nuovo_e_corregge_il_plist_spento(tmp_path, monkeypatch):
    m = _modulo()
    app, prima, agenti, chiamate = _casa(m, monkeypatch, tmp_path)
    _plist(m.PLIST_SPENTO, prima / "Contents/MacOS/sb-promemoria")
    m.riordina()
    assert (app / "Contents/MacOS/sb-promemoria").read_text() == "eseguibile finto"
    assert not prima.exists()

    lsr = [c for c in chiamate if c[0] == m.LSREGISTER]
    assert lsr == [[m.LSREGISTER, "-u", str(prima)]]

    assert [c for c in chiamate if c[0] == m.MDIMPORT] == [["/usr/bin/mdimport", str(app)]]

    assert not [c for c in chiamate if c[0] in ("launchctl", "open")]
    dati = plistlib.loads(m.PLIST_SPENTO.read_bytes())
    assert dati["ProgramArguments"] == [str(app / "Contents/MacOS/sb-promemoria"), "allinea"]
    assert dati["StartInterval"] == 120 and dati["Label"] == "com.sbk.promemoria"

    assert sorted(p.name for p in agenti.iterdir()) == ["com.sbk.promemoria.plist.spento"]
    assert m.COLLEGAMENTO.resolve() == (app / "Contents/MacOS/sb-promemoria").resolve()


def test_riordina_due_volte_la_seconda_non_fa_niente(tmp_path, monkeypatch, capsys):
    m = _modulo()
    app, prima, agenti, chiamate = _casa(m, monkeypatch, tmp_path)
    _plist(m.PLIST_SPENTO, prima / "Contents/MacOS/sb-promemoria")
    m.riordina()
    capsys.readouterr()
    chiamate.clear()
    m.riordina()
    uscita = capsys.readouterr().out
    assert "niente da spostare" in uscita and "plist" not in uscita
    assert chiamate == []


def test_un_plist_acceso_si_corregge_e_si_dice_che_va_ricaricato(tmp_path, monkeypatch, capsys):
    m = _modulo()
    app, prima, agenti, chiamate = _casa(m, monkeypatch, tmp_path)
    _plist(m.PLIST, prima / "Contents/MacOS/sb-promemoria")
    m.riordina()
    dati = plistlib.loads(m.PLIST.read_bytes())
    assert dati["ProgramArguments"][0] == str(app / "Contents/MacOS/sb-promemoria")
    assert "costruisci.py agente" in capsys.readouterr().out
    assert not [c for c in chiamate if c[0] == "launchctl"]


def test_app_gia_spostata_il_plist_spento_vecchio_si_corregge_lo_stesso(tmp_path, monkeypatch):
    ""
    m = _modulo()
    app, prima, agenti, chiamate = _casa(m, monkeypatch, tmp_path)
    app.parent.mkdir(parents=True)
    prima.rename(app)
    _plist(m.PLIST_SPENTO, prima / "Contents/MacOS/sb-promemoria")
    m.riordina()
    assert plistlib.loads(m.PLIST_SPENTO.read_bytes())["ProgramArguments"][0] == str(
        app / "Contents/MacOS/sb-promemoria"
    )
    assert chiamate == []


def test_se_spotlight_non_risponde_riordina_va_avanti(tmp_path, monkeypatch):
    m = _modulo()
    app, prima, agenti, chiamate = _casa(m, monkeypatch, tmp_path)
    _plist(m.PLIST_SPENTO, prima / "Contents/MacOS/sb-promemoria")

    def run(cmd, **kw):
        chiamate.append([str(c) for c in cmd])
        if cmd[0] == m.MDIMPORT:
            raise subprocess.TimeoutExpired(cmd, 60)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(m.subprocess, "run", run)
    m.riordina()
    assert app.exists() and not prima.exists()
    assert m.COLLEGAMENTO.resolve() == (app / "Contents/MacOS/sb-promemoria").resolve()
    assert plistlib.loads(m.PLIST_SPENTO.read_bytes())["ProgramArguments"][0] == str(
        app / "Contents/MacOS/sb-promemoria"
    )


def test_build_non_rimette_l_app_nel_registro():
    m = _modulo()
    sorgente = inspect.getsource(m.build)
    assert "LSREGISTER" not in sorgente and '"-f"' not in sorgente

""






import fcntl
import importlib.util
import os
import time

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
MOTORE = os.path.join(os.path.dirname(QUI), "tools", "secondbrain", "sb_pagine.py")


@pytest.fixture
def pagine(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_PAGINE_BASE", str(tmp_path))
    spec = importlib.util.spec_from_file_location(f"sb_pagine_prova_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    lanci = []

    class PopenFinto:
        def __init__(self, args, **kw):
            lanci.append((args, kw))

    monkeypatch.setattr(m.subprocess, "Popen", PopenFinto)
    m.lanci = lanci
    return m


def test_mai_fatta_si_lancia(pagine):
    assert pagine.ricostruisci_in_sottofondo() is True
    ((args, kw),) = pagine.lanci
    assert args[0] == "/usr/bin/python3" and args[1].endswith("sb_pagine.py")
    assert args[2] == "ricostruisci-staccata" and kw["start_new_session"] is True


def test_fatta_da_poco_non_si_lancia(pagine):
    with open(pagine.SCANSIONE, "w") as fh:
        fh.write("{}")
    assert pagine.ricostruisci_in_sottofondo() is False
    assert pagine.lanci == []


def test_vecchia_si_rilancia(pagine):
    with open(pagine.SCANSIONE, "w") as fh:
        fh.write("{}")
    vecchio = time.time() - pagine.RICOSTRUZIONE_OGNI_SEC - 5
    os.utime(pagine.SCANSIONE, (vecchio, vecchio))
    assert pagine.ricostruisci_in_sottofondo() is True
    assert len(pagine.lanci) == 1


def test_una_sola_alla_volta(pagine, monkeypatch):
    def non_deve_partire(**kw):
        raise AssertionError("rebuild started while another one was running")

    monkeypatch.setattr(pagine, "ricostruisci", non_deve_partire)
    with open(pagine.LOCK_RICOSTRUZIONE, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert pagine._ricostruisci_staccata() == 0


def test_la_staccata_ricostruisce_e_lo_scrive(pagine, monkeypatch, capsys):
    chiamate = []

    def finta(**kw):
        chiamate.append(kw)
        return {"pagine": 64, "eventi_nuovi": 2, "secondi": 1.5}

    monkeypatch.setattr(pagine, "ricostruisci", finta)
    assert pagine._ricostruisci_staccata() == 0
    assert chiamate == [{"copie": True}]
    assert "64 pagine, 2 eventi nuovi" in capsys.readouterr().out

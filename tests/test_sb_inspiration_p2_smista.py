""






from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOTORE = ROOT / "tools" / "secondbrain" / "sb_inspiration.py"
NOME = "sb_inspiration_smista"


def _bacheca(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))
    spec = importlib.util.spec_from_file_location(f"sb_inspiration_p2s_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _caricamento_lento(monkeypatch, attesa=0.4):
    ""
    vero = importlib.machinery.SourceFileLoader.exec_module

    def lento(self, modulo):
        if getattr(modulo, "__name__", "") == NOME:
            time.sleep(attesa)
        return vero(self, modulo)

    monkeypatch.setattr(importlib.machinery.SourceFileLoader, "exec_module", lento)


def test_p2_smista_due_fili_vedono_il_modulo_intero(tmp_path, monkeypatch):
    ""

    m = _bacheca(tmp_path, monkeypatch)
    monkeypatch.delitem(sys.modules, NOME, raising=False)
    _caricamento_lento(monkeypatch)
    esiti, errori = [None, None], []

    def filo(i):
        try:
            S = m._smista_regole()
            esiti[i] = (S, S.ATTIVITA)

        except Exception as e:  # noqa: BLE001
            errori.append(f"{type(e).__name__}: {e}")

    primo = threading.Thread(target=filo, args=(0,))
    primo.start()
    time.sleep(0.1)
    secondo = threading.Thread(target=filo, args=(1,))
    secondo.start()
    primo.join(10)
    secondo.join(10)
    assert errori == [], errori
    assert esiti[0] and esiti[1]
    assert esiti[0][0] is esiti[1][0]
    assert esiti[0][1] == esiti[1][1] and esiti[0][1]


def test_p2_smista_un_caricamento_che_fallisce_non_lascia_un_modulo_a_meta(tmp_path, monkeypatch):
    ""
    m = _bacheca(tmp_path, monkeypatch)
    monkeypatch.delitem(sys.modules, NOME, raising=False)
    vero = importlib.machinery.SourceFileLoader.exec_module
    cadute = []

    def una_volta_cade(self, modulo):
        if getattr(modulo, "__name__", "") == NOME and not cadute:
            cadute.append(1)
            raise RuntimeError("caricamento interrotto")
        return vero(self, modulo)

    monkeypatch.setattr(importlib.machinery.SourceFileLoader, "exec_module", una_volta_cade)
    try:
        m._smista_regole()
    except RuntimeError:
        pass
    assert NOME not in sys.modules or hasattr(sys.modules[NOME], "ATTIVITA")
    assert m._smista_regole().ATTIVITA

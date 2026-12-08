""






import importlib.util
import sys
import types
import unicodedata
from pathlib import Path

LANCIATORE = Path(__file__).resolve().parents[1] / "tools" / "secondbrain" / "sb-motore.py"


def _lanciatore():
    spec = importlib.util.spec_from_file_location("sb_motore_tappa1", LANCIATORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_i_gesti_di_inspiration_ricevono_gli_accenti_composti(monkeypatch, capsys):
    visti = []
    finto = types.ModuleType("sb_inspiration_azioni")
    finto.esegui = lambda argv: visti.append(list(argv)) or {"ok": True}
    monkeypatch.setitem(sys.modules, "sb_inspiration_azioni", finto)
    composto = "e può andare anche in vetrina? Sì, perché è così"
    scomposto = unicodedata.normalize("NFD", composto)
    assert scomposto != composto
    esito = _lanciatore()._veloce(
        ["sb-motore.py", "inspiration", "parere", "Reelfint5bG", scomposto]
    )
    assert esito == 0
    assert visti == [["parere", "Reelfint5bG", composto]]
    assert capsys.readouterr().out.strip() == '{"ok": true}'


def test_un_testo_gia_composto_passa_uguale(monkeypatch, capsys):
    visti = []
    finto = types.ModuleType("sb_inspiration_azioni")
    finto.esegui = lambda argv: visti.append(list(argv)) or {"ok": True}
    monkeypatch.setitem(sys.modules, "sb_inspiration_azioni", finto)
    testo = "già composto, «così», più un'emoji 👍"
    assert _lanciatore()._veloce(["sb-motore.py", "inspiration", "rispondi", "x", "d1", testo]) == 0
    assert visti == [["rispondi", "x", "d1", testo]]

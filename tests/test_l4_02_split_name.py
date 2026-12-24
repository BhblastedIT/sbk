""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRIPT = (
    Path(__file__).resolve().parents[1] / "tools" / "cross-source" / "l4-02-composite-split.py"
)


def _load():
    root = _SCRIPT.parent
    for extra in (str(root), str(root.parent)):
        if extra not in sys.path:
            sys.path.insert(0, extra)
    spec = importlib.util.spec_from_file_location("l4_02_test", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["l4_02_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_virgole_dentro_parentesi_non_spezzano():
    mod = _load()
    parts = mod.split_composite_name("Azienda Alfa (Persona Sei, Nomedue, Nometre)")
    assert "Persona Sei" in parts and "Nomedue" in parts and "Nometre" in parts
    for p in parts:
        assert "(" not in p and ")" not in p, f"parentesi orfana in {p!r}"


def test_figli_ruolo_filtrati():
    mod = _load()
    assert mod.split_composite_name("Persona Tre / Management") == ["Persona Tre"]
    assert mod.split_composite_name("Consultants/Notary") == []
    assert mod.split_composite_name("Persona Sette / Operations") == ["Persona Sette"]


def test_casi_buoni_invariati():
    mod = _load()
    assert mod.split_composite_name("Persona Cinque / Persona Uno") == [
        "Persona Cinque",
        "Persona Uno",
    ]
    assert mod.split_composite_name("Personaa, Personab, Personac, Personad") == [
        "Personaa",
        "Personab",
        "Personac",
        "Personad",
    ]

    assert mod.split_composite_name("Persona Due (for company), Persona Quattro") == [
        "Persona Due",
        "Persona Quattro",
    ]


def test_nomi_veri_non_scambiati_per_ruoli():
    mod = _load()
    assert mod._e_solo_ruolo("Persona Otto") is False
    assert mod._e_solo_ruolo("Management") is True
    assert mod._e_solo_ruolo("Legal Team") is True
    assert mod._e_solo_ruolo("potential new commercial director") is True

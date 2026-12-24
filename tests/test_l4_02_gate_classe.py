""











from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _mod():
    sys.path.insert(0, str(REPO / "tools" / "cross-source"))
    sys.path.insert(0, str(REPO / "tools"))
    spec = importlib.util.spec_from_file_location(
        "l4_02_split", REPO / "tools" / "cross-source" / "l4-02-composite-split.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["l4_02_split"] = m
    spec.loader.exec_module(m)
    return m


def test_classe_entita_legge_il_fatto():
    m = _mod()
    data = {"facts": [{"attribute": "identity.classe", "value": "NON-PERSONA"}]}
    assert m.classe_entita(data) == "NON-PERSONA"


def test_classe_entita_none_se_mai_classificata():
    m = _mod()
    assert m.classe_entita({"facts": [{"attribute": "work.company", "value": "X"}]}) is None


def test_classi_ostili_contiene_i_due_valori():
    m = _mod()

    assert {"NON-PERSONA", "NOME-SPORCO"} == m.CLASSI_OSTILI


def test_predicate_alias():

    m = _mod()
    data = {"facts": [{"predicate": "identity.classe", "object": "NOME-SPORCO"}]}
    assert m.classe_entita(data) == "NOME-SPORCO"

""




from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

_EXTRACT = (
    Path(__file__).resolve().parents[1] / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
)


def _load_extract():
    spec = importlib.util.spec_from_file_location("xs_l2_ke_test", _EXTRACT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_ke_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_cap_costante_sotto_soglia():
    mod = _load_extract()
    assert mod.PLAUD_UNVERIFIED_CAP <= 0.55


def test_plaud_verified_consulta_alias_store(monkeypatch):
    mod = _load_extract()
    stub = types.ModuleType("tools.knowledge_aliases")
    stub.canonical = lambda raw: (
        {"name": "Persona Uno", "entity_id": "person_00000001", "via": "alias-store"}
        if "nomeventidue" in (raw or "").lower()
        else None
    )
    monkeypatch.setitem(sys.modules, "tools.knowledge_aliases", stub)
    mod._plaud_verified.cache_clear()
    assert mod._plaud_verified("Nomeventidue Cognomeventidue") is True
    assert mod._plaud_verified("persona due") is False
    assert mod._plaud_verified("") is False


def test_plaud_verified_fail_safe_su_import_rotto(monkeypatch):
    ""
    mod = _load_extract()
    broken = types.ModuleType("tools.knowledge_aliases")

    def _boom(raw):
        raise RuntimeError("store illeggibile")

    broken.canonical = _boom
    monkeypatch.setitem(sys.modules, "tools.knowledge_aliases", broken)
    mod._plaud_verified.cache_clear()
    assert mod._plaud_verified("chiunque") is False

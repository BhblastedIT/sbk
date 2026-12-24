""








from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _sb_app():
    for p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    nome = "sb_app_conto_json"
    spec = importlib.util.spec_from_file_location(nome, ROOT / "tools/secondbrain/sb-app.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("pid", ["l3_extract", "l3_extract_rel", "l3_deep_extract"])
def test_il_conto_a_secco_chiede_il_json(pid, monkeypatch, tmp_path):
    app = _sb_app()
    assert pid in {p.id for p in app.XPR.CATENA if p.coi_modelli}
    monkeypatch.setattr(app, "SYSTEM", tmp_path)
    chiesti = []

    def _finto(argv, **k):
        chiesti.append(list(argv))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(app.subprocess, "run", _finto)
    app._stima_di(pid, timeout_s=5)
    assert len(chiesti) == 1 and "--dry-run" in chiesti[0]
    assert "--json" in chiesti[0], (
        f"{pid}: the dry count does not ask for the JSON because XPR._conosce looks for '\"--json\"' in the text of the script, "
        "which declares the option in another form. Fix by C1 in xs-pipeline-run.py."
    )

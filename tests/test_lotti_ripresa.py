""








from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def lotti():
    sys.path.insert(0, str(ROOT / "tools"))
    spec = importlib.util.spec_from_file_location(
        "xs_batch_api_prova", ROOT / "tools/cross-source/xs_batch_api.py"
    )
    mod = importlib.util.module_from_spec(spec)

    sys.modules["xs_batch_api_prova"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_id_stabile_dipende_dal_documento_e_non_dalla_posizione(lotti):
    a = lotti.id_stabile("email", "doc-a", 0)
    assert a == lotti.id_stabile("email", "doc-a", 0)
    assert a != lotti.id_stabile("email", "doc-b", 0)
    assert a != lotti.id_stabile("email", "doc-a", 1)
    assert lotti.id_stabile("email", "doc-a", 0, prefisso="deep/").startswith("deep/email/")


    assert len(lotti.id_stabile("email", "x" * 500, 0)) == len(lotti.id_stabile("email", "x", 0))

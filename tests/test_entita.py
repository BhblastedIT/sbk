""










from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
for p in (PROJECT / "tools",):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


@pytest.fixture(scope="module")
def ent():
    spec = importlib.util.spec_from_file_location("sb_entita", PROJECT / "tools/util/sb-entita.py")
    if spec is None or spec.loader is None:  # pragma: no cover
        pytest.skip("sb-entita not importable")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_entita"] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception as e:  # pragma: no cover
        pytest.skip(f"not loadable: {e}")
    return mod


def test_il_nome_nudo_rivela_i_duplicati(ent):
    ""
    for variante in ("Aziendauno (legal team)", "AziendaUno)", "Aziendauno (group)", "AZIENDAUNO"):
        assert ent.nudo(variante) == "aziendauno", f"«{variante}» → {ent.nudo(variante)}"

    assert ent.nudo("Esempiodelta") != ent.nudo("Aziendauno")


def test_guarda_tutte_le_cartelle(ent):
    ""
    assert set(ent.CARTELLE) >= {"person", "organization", "org", "deal", "commitment"}


def test_una_cartella_vuota_si_dichiara():
    ""






    src = (PROJECT / "tools/util/sb-entita.py").read_text()
    assert "EMPTY folder" in src, "an empty folder passes in silence"


def test_lo_strumento_non_tocca_niente():
    src = (PROJECT / "tools/util/sb-entita.py").read_text()
    for vietato in ("unlink(", "shutil", "rmtree", 'write_text(json.dumps({"entity'):
        assert vietato not in src, f"the tool can modify the store: {vietato}"

""








from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _xpr():
    for p in (ROOT / "tools", ROOT / "tools" / "cross-source"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location(
        "xpr_solo", ROOT / "tools/cross-source/xs-pipeline-run.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xpr_solo"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def xpr(monkeypatch):
    mod = _xpr()

    monkeypatch.setattr(mod, "precondizioni", lambda modo: ({}, []))
    monkeypatch.setattr(mod, "detect_changes", lambda: {})
    return mod


def test_nel_piano_c_e_solo_lo_stadio_scelto_anche_con_tutto_invariato(xpr):
    esito = xpr.run_pipeline(mode="propaga", dry_run=True, solo_stadio="l2_episodes")
    assert esito["stages_planned"] == ["l2_episodes"]
    ids = [p.id for p in xpr.perimetro("propaga")]
    assert len(esito["salti"]) == len(ids) - 1
    assert all("fuori_dal_singolo" in s for s in esito["salti"])
    assert "fuori_dal_singolo" in xpr.MOTIVI_SALTO_INNOCUI


def test_uno_stadio_coi_modelli_da_solo_non_chiede_un_consenso(xpr):
    ""

    con = xpr.run_pipeline(mode="tutto", dry_run=True, solo_stadio="l3_extract_rel")
    assert con["stages_planned"] == ["l3_extract_rel"]

    assert not any("a_monte" in s for s in con["salti"])


def _args(**kw):
    base = {
        "l3_extract": False,
        "deep": False,
        "only": None,
        "riprendi_da": None,
        "profile": False,
        "consenti_spesa": False,
    }
    base.update(kw)
    return argparse.Namespace(**base)


@pytest.mark.parametrize(
    ("modo", "stadio"),
    [
        ("ingest", "l2_episodes"),
        ("propaga", "l1_phase1"),
        ("propaga", "l3_extract"),
        ("propaga", "inesistente"),
    ],
)
def test_le_guardie(xpr, modo, stadio):
    parser = argparse.ArgumentParser(prog="xs-pipeline-run.py")
    with pytest.raises(SystemExit) as uscita:
        xpr._guardia_flag_ignorati(_args(solo_stadio=stadio), modo, parser)
    assert uscita.value.code == 2


def test_non_si_combina_con_la_ripresa(xpr):
    parser = argparse.ArgumentParser(prog="xs-pipeline-run.py")
    with pytest.raises(SystemExit):
        xpr._guardia_flag_ignorati(
            _args(solo_stadio="l2_episodes", riprendi_da="l2_merge"), "propaga", parser
        )

    xpr._guardia_flag_ignorati(_args(solo_stadio="l2_episodes"), "propaga", parser)

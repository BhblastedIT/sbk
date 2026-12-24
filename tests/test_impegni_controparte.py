""








from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

CROSS = Path(__file__).resolve().parents[1] / "tools" / "cross-source"
STADIO_DEEP = CROSS / "xs-l3-deep-extract.py"

DOC = {"source": "email", "source_id": "doc-1", "date": "2026-12-01", "title": "Titolo finto"}


@pytest.fixture(scope="module")
def deep():
    if str(CROSS) not in sys.path:
        sys.path.insert(0, str(CROSS))
    spec = importlib.util.spec_from_file_location(
        "xs_l3_deep_extract_controparte_prova", STADIO_DEEP
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def _impegno(**altro) -> dict:
    base = {
        "person": "Persona Uno",
        "commitment_type": "delivery_commitment",
        "description": "mandare il preventivo",
        "amount": "",
        "currency": "",
        "deadline": "2026-12-12",
        "conditions": "",
        "context": "contesto finto",
        "confidence": "high",
    }
    base.update(altro)
    return base


def _solo(deep, item) -> dict:
    fatti = deep.extract_deep_facts({"commitment": [item]}, DOC)
    assert len(fatti) == 1
    return fatti[0]


def test_a_chi_finisce_in_counterparty(deep):
    f = _solo(deep, _impegno(to_whom="Persona Due"))
    assert f["category"] == "commitment"
    assert f["counterparty"] == "Persona Due"
    assert f["timeline"] == "2026-12-12"


def test_a_chi_in_lista_si_unisce(deep):
    f = _solo(deep, _impegno(to_whom=["Persona Due", "Persona Tre"]))
    assert f["counterparty"] == "Persona Due, Persona Tre"


def test_senza_a_chi_resta_vuoto(deep):
    assert _solo(deep, _impegno())["counterparty"] == ""
    assert _solo(deep, _impegno(to_whom=None))["counterparty"] == ""


def test_il_fact_id_non_cambia(deep):
    con = _solo(deep, _impegno(to_whom="Persona Due"))
    senza = _solo(deep, _impegno())
    assert con["fact_id"] == senza["fact_id"]

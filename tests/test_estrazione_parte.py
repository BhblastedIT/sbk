""












import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))


@pytest.fixture
def ke():
    perc = REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    spec = importlib.util.spec_from_file_location("ke_test", perc)
    m = importlib.util.module_from_spec(spec)
    sys.modules["ke_test"] = m
    spec.loader.exec_module(m)
    return m


def test_il_fatto_di_classe_si_puo_costruire(ke):
    ""

    f = ke.Fact(
        fact_id="classe-person_x",
        entity_id="person_x",
        entity_type="person",
        attribute="identity.classe",
        value="PERSONA",
        confidence=0.8,
        valid_from="2009-08-20",
        valid_to=None,
        expired_at=None,
        created_at="2009-08-20T00:00:00Z",
        source=ke.FactSource(
            source_type="classificatore",
            source_file="sb-persone.py",
            record_id="perché",
            extracted_at="2009-08-20T00:00:00Z",
        ),
    )
    assert f.attribute == "identity.classe"
    assert f.valid_to is None


def test_ogni_campo_obbligatorio_di_fact_e_passato_dal_codice(ke):
    ""

    import dataclasses

    obbligatori = {
        f.name
        for f in dataclasses.fields(ke.Fact)
        if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
    }
    sorgente = (REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py").read_text()
    inizio = sorgente.index('fact_id=f"classe-{eid}"')
    blocco = sorgente[inizio - 200 : inizio + 900]
    mancanti = [c for c in obbligatori if f"{c}=" not in blocco]
    assert not mancanti, f"the class Fact does not pass the required fields: {mancanti}"

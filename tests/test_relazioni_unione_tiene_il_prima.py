""












from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
ESTRATTORE = Path(
    os.environ.get(
        "XS_REL_SCRIPT", REPO / "tools" / "cross-source" / "xs-l3-extract-relationships.py"
    )
)
for _p in (REPO / "tools", REPO / "tools" / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


@pytest.fixture(scope="module")
def xs():
    spec = importlib.util.spec_from_file_location("xs_rel_unione", ESTRATTORE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_rel_unione"] = mod
    spec.loader.exec_module(mod)
    return mod


def _riga(fid: str, doc: str, oggetto: str) -> dict:
    return {
        "fact_id": fid,
        "source_type": "plaud",
        "source_id": doc,
        "source_date": "2026-11-20",
        "fact_type": "relationship_fact",
        "subject": "Persona Uno",
        "subject_person_id": "",
        "predicate": "WORKS_WITH",
        "object": oggetto,
        "object_person_id": "",
        "context": f"contesto {fid}",
        "speaker": "",
        "confidence": 0.8,
        "extracted_at": "2026-11-20T00:00:00",
    }


def test_l_unione_tiene_ogni_riga_di_prima(xs, tmp_path, monkeypatch):

    prima = [_riga(f"f{i}{d}", f"doc{d}", f"Azienda {i}") for i in range(3) for d in ("A", "B")]
    perc = tmp_path / "relationship-facts.parquet"
    pd.DataFrame(prima).to_parquet(perc, index=False)
    monkeypatch.setattr(xs, "RELATIONSHIP_FACTS_FILE", perc)

    xs.save_facts([_riga("nuovo1", "docC", "Azienda nuova")])

    dopo = pd.read_parquet(perc)
    assert set(r["fact_id"] for r in prima) <= set(dopo["fact_id"]), (
        "l'unione ha perso fatti di prima"
    )
    assert len(dopo) == len(prima) + 1

    assert set(pd.DataFrame(prima).columns) <= set(dopo.columns)


def test_un_fatto_rifatto_prende_la_versione_nuova_e_non_toglie_gli_altri(
    xs, tmp_path, monkeypatch
):
    prima = [_riga("f1", "docA", "Azienda 1"), _riga("f2", "docB", "Azienda 2")]
    perc = tmp_path / "relationship-facts.parquet"
    pd.DataFrame(prima).to_parquet(perc, index=False)
    monkeypatch.setattr(xs, "RELATIONSHIP_FACTS_FILE", perc)

    rifatto = _riga("f1", "docA", "Azienda 1")
    rifatto["context"] = "contesto nuovo"
    xs.save_facts([rifatto])

    dopo = pd.read_parquet(perc).set_index("fact_id")
    assert set(dopo.index) == {"f1", "f2"}
    assert dopo.loc["f1", "context"] == "contesto nuovo"

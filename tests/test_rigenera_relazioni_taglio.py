""








from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import pytest

RIGEN = (
    Path(__file__).resolve().parents[1] / "tools" / "cross-source" / "xs-l3-rigenera-relazioni.py"
)


@pytest.fixture(scope="module")
def rig():
    spec = importlib.util.spec_from_file_location("xs_l3_rigenera_relazioni_taglio_prova", RIGEN)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def _risposta(oggetto: str) -> dict:
    return {
        "relationship_facts": [
            {
                "subject": "Persona Uno",
                "predicate": "WORKS_AT",
                "object": oggetto,
                "quote": "lavoro lì",
                "summary": "Persona Uno lavora lì",
                "confidence": "high",
            }
        ],
        "personal_details": [],
        "introductions": [],
        "needs_and_interests": [],
        "financial_facts": [],
        "deal_terms": [],
    }


@pytest.fixture
def cache(rig, tmp_path, monkeypatch):
    ""

    monkeypatch.setenv("SBK_DATA", str(tmp_path))
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("SB_ATTIVITA_DIR", str(tmp_path / "attivita"))
    risposte = tmp_path / "relationship-responses"
    c = risposte / "tactiq"
    c.mkdir(parents=True)
    (c / "X.json").write_text(json.dumps(_risposta("Dal Testo Intero")))
    (c / "X__tagliato-a1b2c3d4e5.json").write_text(json.dumps(_risposta("Dal Taglio")))
    (c / "X__tagliato-a1b2c3d4e5_chunk_0.json").write_text(json.dumps(_risposta("Dal Pezzo")))
    (c / "Y.json").write_text(json.dumps(_risposta("Intero Senza Taglio")))
    (c / "Z.json").write_text(json.dumps(_risposta("Z Intero")))
    vecchio, nuovo = c / "Z__tagliato-0000000001.json", c / "Z__tagliato-0000000002.json"
    vecchio.write_text(json.dumps(_risposta("Z Taglio Vecchio")))
    nuovo.write_text(json.dumps(_risposta("Z Taglio Nuovo")))
    t = time.time()
    os.utime(vecchio, (t - 3600, t - 3600))
    monkeypatch.setattr(rig, "RISPOSTE", risposte)
    monkeypatch.setattr(rig, "DESTINAZIONE", tmp_path / "rigenerato.parquet")
    monkeypatch.setattr(rig, "IN_USO", tmp_path / "non-c-e.parquet")

    monkeypatch.setattr(rig, "date_per_sorgente", lambda mod, sorgente: {})

    monkeypatch.setattr(rig, "documenti_della_zona", lambda mod, sorgente: None, raising=False)
    monkeypatch.setattr(rig.cfg, "registra_riparazione", lambda *a, **k: None)
    for p in (rig.RISPOSTE, rig.DESTINAZIONE, rig.IN_USO):
        assert str(p).startswith(str(tmp_path)) and not str(p).startswith(
            str(Path.home() / ".sbk-data")
        )
    return c


def test_risale_al_documento_e_preferisce_il_taglio(rig, cache):
    scelte = [(f.name, sid) for f, sid in rig.risposte_da_leggere(cache)]
    assert scelte == [
        ("X__tagliato-a1b2c3d4e5.json", "X"),
        ("Y.json", "Y"),
        ("Z__tagliato-0000000002.json", "Z"),
    ]


def test_il_parquet_rigenerato_non_rimette_i_fatti_del_testo_intero(rig, cache):
    import pandas as pd

    esito = rig.rigenera(solo="tactiq", scrivi=True, unisci=False)
    df = pd.read_parquet(rig.DESTINAZIONE)
    assert set(df["source_id"]) == {"X", "Y", "Z"}
    assert set(df["object"]) == {"Dal Taglio", "Intero Senza Taglio", "Z Taglio Nuovo"}
    assert esito["answers on the full text skipped because of the cut"] == 2

    assert (cache / "X.json").exists() and (cache / "Z.json").exists()


def test_senza_taglio_non_cambia_niente(rig, cache):
    for f in list(cache.glob("*__tagliato-*")):
        f.rename(cache.parent / f.name)
    scelte = [(f.name, sid) for f, sid in rig.risposte_da_leggere(cache)]
    assert scelte == [("X.json", "X"), ("Y.json", "Y"), ("Z.json", "Z")]


def test_passa_dalla_zona(rig, cache, monkeypatch):
    ""


    import pandas as pd

    zona = {
        "X__tagliato-a1b2c3d4e5": {"source_id": "X", "taglio": "a1b2c3d4e5", "date": "2026-11-28"},
        "Z": {"source_id": "Z", "date": "2026-11-29"},
    }
    monkeypatch.setattr(rig, "documenti_della_zona", lambda mod, sorgente: zona, raising=False)
    esito = rig.rigenera(solo="tactiq", scrivi=True, unisci=False)
    df = pd.read_parquet(rig.DESTINAZIONE)
    assert set(df["source_id"]) == {"X", "Z"}
    assert set(df["object"]) == {"Dal Taglio", "Z Intero"}
    assert esito["documents outside the zone (wrong, useless, covered)"] == 1
    assert dict(zip(df["source_id"], df["source_date"], strict=False)) == {
        "X": "2026-11-28",
        "Z": "2026-11-29",
    }

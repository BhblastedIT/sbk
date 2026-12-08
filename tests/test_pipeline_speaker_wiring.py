""









from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _carica_orchestratore():
    sys.path.insert(0, str(REPO / "tools" / "cross-source"))
    sys.path.insert(0, str(REPO / "tools"))
    spec = importlib.util.spec_from_file_location(
        "xspr_wiring", REPO / "tools" / "cross-source" / "xs-pipeline-run.py"
    )
    m = importlib.util.module_from_spec(spec)


    sys.modules["xspr_wiring"] = m
    spec.loader.exec_module(m)
    return m


def test_produttore_nella_catena_prima_della_fase2():
    m = _carica_orchestratore()
    ids = [p.id for p in m.CATENA]
    assert "l1_speaker_analysis" in ids, "the producer is not in the CATENA"
    assert ids.index("l1_speaker_analysis") < ids.index("l1_phase2"), (
        "the producer must come before l1_phase2 (pl-l1-enrich reads the list it regenerates)"
    )


def test_produttore_solo_in_ingest_e_tutto():
    m = _carica_orchestratore()
    p = next(x for x in m.CATENA if x.id == "l1_speaker_analysis")
    assert p.nel_perimetro("tutto")
    assert p.nel_perimetro("ingest")

    assert not p.nel_perimetro("propaga")
    assert not p.nel_perimetro("ricostruisci")


def test_chiave_registry_non_e_plaud():



    m = _carica_orchestratore()
    assert "plaud_speakers" in m.L1_SCRIPTS_SPEAKERS
    assert "plaud_speakers" not in m.L1_INCREMENTAL

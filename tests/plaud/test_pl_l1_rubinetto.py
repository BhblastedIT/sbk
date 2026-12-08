""





from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_ENRICH = Path(__file__).resolve().parents[2] / "tools" / "plaud" / "pl-l1-enrich.py"


def _load_enrich():
    spec = importlib.util.spec_from_file_location("pl_l1_enrich", _ENRICH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pl_l1_enrich"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_label_plaud_terzo_scende_a_055_con_flag():
    mod = _load_enrich()
    segments = [
        {
            "speaker": "persona esempio01",
            "original_speaker": "Speaker 2",
            "content": "ciao a tutti",
        },
    ]
    smap = mod.pass1_plaud_labels(segments, {"category": "meeting"})
    entry = smap.get("Speaker 2")
    assert entry is not None, "the Plaud label must produce an entry"
    assert entry["confidence"] <= 0.55, f"confidence {entry['confidence']} > 0.55: the tap is open"
    assert entry.get("unverified") is True, "the unverified flag is missing"
    assert entry["source"] == "plaud_label"


def test_label_titolare_stesso_trattamento():
    mod = _load_enrich()
    segments = [
        {
            "speaker": "titolare.esempio",
            "original_speaker": "Speaker 1",
            "content": "allora, partiamo",
        },
    ]
    smap = mod.pass1_plaud_labels(segments, {"category": "meeting"})
    entry = smap.get("Speaker 1")
    assert entry is not None
    assert entry["confidence"] <= 0.55, "even 'titolare' from a Plaud label goes through the tap"
    assert entry.get("unverified") is True


def test_costante_rubinetto_sotto_soglia():
    mod = _load_enrich()
    assert mod.PLAUD_LABEL_CONF <= 0.55

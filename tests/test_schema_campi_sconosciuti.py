""





from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "cross-source"))

from knowledge_schema import (  # noqa: E402
    dict_to_fact,
    dict_to_profile,
    fact_to_dict,
    profile_to_dict,
)

FATTO = {
    "fact_id": "f1", "entity_id": "person_x", "entity_type": "person", "attribute": "relationship.meeting",
    "value": "v", "confidence": 0.9, "valid_from": "2026-11-26", "valid_to": None, "created_at": "2026-11-27",
    "expired_at": None, "source": {"source_type": "plaud", "source_file": "s", "record_id": "r", "extracted_at": "e"},
    "superseded_by": None, "episode_ids": ["ep_1", "ep_2"], "merged_fact_ids": ["a"], "source_entity_id": "person_y",
}


def test_fatto_andata_e_ritorno_tiene_i_campi_sconosciuti():
    d = fact_to_dict(dict_to_fact(FATTO))
    assert d["episode_ids"] == ["ep_1", "ep_2"]
    assert d["merged_fact_ids"] == ["a"] and d["source_entity_id"] == "person_y"
    assert dict(d) == FATTO


def test_scheda_andata_e_ritorno_tiene_i_campi_sconosciuti():
    scheda = {"entity_id": "person_x", "entity_type": "person", "canonical_name": "X", "facts": [FATTO],
              "created_at": "c", "updated_at": "u", "version": 3, "created_by": "xs-manual"}
    d = profile_to_dict(dict_to_profile(scheda))
    assert d["created_by"] == "xs-manual" and d["facts"][0]["episode_ids"] == ["ep_1", "ep_2"]


def test_un_campo_sconosciuto_non_scavalca_uno_noto():
    f = dict_to_fact(FATTO)
    f.altri["confidence"] = 0.1
    assert fact_to_dict(f)["confidence"] == 0.9

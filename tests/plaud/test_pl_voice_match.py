""


from tools.plaud.pl_types import EvidenceDirection, EvidenceSource
from tools.plaud.pl_voice_match import (
    build_clean_registry,
    cosine,
    emit_voice_evidence,
    match_speakers,
)


def test_cosine_basic():
    assert cosine([1, 0], [1, 0]) == 1.0
    assert abs(cosine([1, 0], [0, 1])) < 1e-9
    assert cosine([], [1]) == 0.0
    assert cosine([0, 0], [1, 1]) == 0.0


def test_build_clean_registry_drops_garbage():
    reg = {
        "index": [
            {"speaker_id": "s1", "entity_ids": ["person_1"]},
            {"speaker_id": "s2", "entity_ids": []},
        ],
        "speakers": [
            {
                "speaker_id": "s1",
                "speaker_name": "Nome1 Cognome1",
                "embeddings": {"auto": [1.0, 0.0]},
            },
            {
                "speaker_id": "s2",
                "speaker_name": "r",
                "embeddings": {"auto": [0.0, 1.0]},
            },
            {"speaker_id": "s3", "speaker_name": "Nome3", "embeddings": {"auto": []}},
        ],
    }
    clean = build_clean_registry(reg)
    names = {c["name"] for c in clean}
    assert "Nome1 Cognome1" in names
    assert "r" not in names
    assert "Nome3" not in names


def test_match_speakers_threshold_and_ranking():
    clean = [
        {"name": "Nome1", "entity_id": "p1", "vec": [1.0, 0.0]},
        {"name": "Nome2", "entity_id": "p2", "vec": [0.0, 1.0]},
    ]

    matches = match_speakers({"Speaker 1": [0.99, 0.01]}, clean, min_cosine=0.82)
    assert "Speaker 1" in matches
    top = matches["Speaker 1"][0]
    assert top["name"] == "Nome1"
    assert top["score"] > 0.9
    assert top["confident"] is True


def test_match_speakers_dedup_by_person():

    clean = [
        {"name": "Nomeuno", "entity_id": "p1", "vec": [1.0, 0.0]},
        {"name": "Nomeuno De Cognomeuno", "entity_id": "p1", "vec": [0.9, 0.1]},
        {"name": "Altro", "entity_id": "p2", "vec": [0.0, 1.0]},
    ]
    matches = match_speakers({"Speaker 1": [1.0, 0.0]}, clean)
    persons = [m["name"] for m in matches["Speaker 1"]]

    assert persons.count("Nomeuno") + persons.count("Nomeuno De Cognomeuno") == 1


def test_match_speakers_below_threshold_excluded():
    clean = [{"name": "Nome1", "entity_id": "p1", "vec": [1.0, 0.0]}]
    matches = match_speakers({"Speaker 1": [0.0, 1.0]}, clean, min_cosine=0.82)
    assert matches == {}


def test_emit_voice_evidence_shape():
    matches = {
        "Speaker 1": [{"name": "Nome1", "entity_id": "p1", "score": 0.97, "confident": True}]
    }
    ev_by_spk = emit_voice_evidence(matches)
    evs = ev_by_spk["Speaker 1"]
    assert len(evs) == 1
    ev = evs[0]
    assert ev.source == EvidenceSource.VOICE_EMBEDDING
    assert ev.direction == EvidenceDirection.SUPPORT
    assert ev.claim == "e' Nome1"
    assert ev.entity_id == "p1"
    assert ev.weight > 0
    assert ev.meta["confident"] is True
    assert ev.meta["signal"] == "voice_match"

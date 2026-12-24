""





import pytest

from tools.plaud.pl_types import (
    WRITE_LIMITS,
    Candidate,
    Evidence,
    EvidenceDirection,
    EvidenceSource,
    Lane,
    Provenance,
    SpeakerResolution,
)


def _sample_resolution() -> SpeakerResolution:
    ev_support = Evidence(
        source=EvidenceSource.TRANSCRIPT_CONTEXT,
        claim="e Persona Uno",
        weight=1.2,
        quote="Marco, come dicevi prima",
        entity_id="ent_123",
    )
    ev_contradict = Evidence(
        source=EvidenceSource.PLAUD_LABEL,
        claim="NON e Alexander",
        weight=-0.8,
        direction=EvidenceDirection.CONTRADICT,
    )
    cand = Candidate(
        name="Persona Uno",
        entity_id="ent_123",
        confidence=0.72,
        evidence=[ev_support, ev_contradict],
    )
    return SpeakerResolution(
        speaker_id="Speaker 1",
        candidates=[cand],
        posterior=0.72,
        contradiction_score=0.3,
        plaud_label="Speaker 1",
        plaud_disagree=True,
        lane=Lane.CONFIRM,
        provenance=Provenance.PLAUD_NATIVE,
    )


def test_enum_values_are_stable():

    assert [lane.value for lane in Lane] == ["AUTO", "CONFERMA", "CONTESTO"]
    assert [p.value for p in Provenance] == [
        "PLAUD_NATIVE",
        "MACHINE_WRITTEN",
        "OWNER_REVIEWED",
        "UNKNOWN",
    ]
    assert EvidenceSource.PLAUD_LABEL.value == "plaud_label"
    assert EvidenceDirection.CONTRADICT.value == "contradict"


def test_speaker_resolution_round_trip():
    res = _sample_resolution()
    restored = SpeakerResolution.from_dict(res.to_dict())
    assert restored.to_dict() == res.to_dict()


def test_evidence_round_trip():
    ev = Evidence(source=EvidenceSource.CALENDAR, claim="era in agenda", weight=0.5)
    assert Evidence.from_dict(ev.to_dict()).to_dict() == ev.to_dict()


def test_best_candidate_selection():
    res = SpeakerResolution(
        speaker_id="Speaker 2",
        candidates=[
            Candidate(name="Tizio", confidence=0.2),
            Candidate(name="Caio", confidence=0.9),
        ],
    )
    assert res.best.name == "Caio"


def test_best_is_none_when_no_candidates():
    assert SpeakerResolution(speaker_id="Speaker 9").best is None


def test_legacy_dict_backward_compat():

    assert _sample_resolution().to_legacy_dict() == {
        "identity": "Persona Uno",
        "confidence": 0.72,
        "source": "transcript_context",
    }


def test_plaud_disagree_is_the_wrong_match_signal():

    res = _sample_resolution()
    assert res.plaud_disagree is True
    assert res.best.name != res.plaud_label


def test_write_limits_are_global_and_conservative():

    assert WRITE_LIMITS.serialize_batches is True
    assert WRITE_LIMITS.max_writes_per_day <= 50
    assert WRITE_LIMITS.stop_after_consecutive_errors >= 1
    assert WRITE_LIMITS.min_seconds_between_writes > 0


def test_unknown_enum_value_raises():
    with pytest.raises(ValueError):
        Lane("NOPE")

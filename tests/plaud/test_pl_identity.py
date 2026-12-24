""






from tools.plaud.pl_identity import IdentityState, decide_identity
from tools.plaud.pl_types import (
    Candidate,
    Evidence,
    EvidenceDirection,
    EvidenceSource,
    SpeakerResolution,
)


def _res(**kw):
    r = SpeakerResolution(
        speaker_id=kw.pop("speaker_id", "Speaker 1"), candidates=kw.pop("candidates", [])
    )
    for k, v in kw.items():
        setattr(r, k, v)
    return r


def _plaud_ev(name):
    return Evidence(source=EvidenceSource.PLAUD_LABEL, claim=f"e' {name}", weight=0.2, quote="")


def _kb_ev(name):
    return Evidence(
        source=EvidenceSource.KNOWLEDGE_BASE, claim=f"e' {name}", weight=1.0, entity_id="p1"
    )


def test_plaud_label_only_goes_to_quarantine_not_verified():

    r = _res(
        speaker_id="Speaker 2",
        plaud_label="persona uno",
        candidates=[
            Candidate(
                name="persona uno",
                confidence=0.43,
                evidence=[_plaud_ev("persona uno"), _kb_ev("persona uno")],
            )
        ],
        posterior=0.43,
    )
    v = decide_identity(r)
    assert v.state is IdentityState.QUARANTINE
    assert v.kb_fact_grade is False
    assert v.confidence <= 0.55
    assert v.independent_sources == ()


def test_voice_confident_makes_verified_only_if_registry_trusted():
    voice = Evidence(
        source=EvidenceSource.VOICE_EMBEDDING,
        claim="e' Persona Tre",
        weight=1.2,
        meta={"cosine": 0.95, "confident": True},
    )
    r = _res(
        speaker_id="Speaker 4",
        plaud_label="Speaker 4",
        candidates=[Candidate(name="Persona Tre", confidence=0.7, evidence=[voice])],
        posterior=0.7,
    )

    v_untrusted = decide_identity(r, voice_registry_trusted=False)
    assert v_untrusted.state is not IdentityState.VERIFIED

    v_trusted = decide_identity(r, voice_registry_trusted=True)
    assert v_trusted.state is IdentityState.VERIFIED
    assert "VOICE" in v_trusted.independent_sources and v_trusted.kb_fact_grade


def test_voice_marked_trusted_in_meta_counts_even_if_registry_untrusted():
    voice = Evidence(
        source=EvidenceSource.VOICE_EMBEDDING,
        claim="e' X",
        weight=1.2,
        meta={"confident": True, "trusted": True},
    )
    r = _res(
        speaker_id="Speaker 1",
        plaud_label="Speaker 1",
        candidates=[Candidate(name="X", confidence=0.8, evidence=[voice])],
        posterior=0.8,
    )
    v = decide_identity(r, voice_registry_trusted=False)
    assert v.state is IdentityState.VERIFIED


def test_calendar_is_independent_source():
    cal = Evidence(source=EvidenceSource.CALENDAR, claim="e' Marco", weight=0.6)
    r = _res(
        speaker_id="Speaker 1",
        plaud_label="Speaker 1",
        candidates=[Candidate(name="Marco", confidence=0.6, evidence=[cal, _plaud_ev("Marco")])],
        posterior=0.6,
    )
    v = decide_identity(r)
    assert v.state is IdentityState.VERIFIED and "CALENDAR" in v.independent_sources


def test_direct_text_addressing_counts_as_independent():
    addr = Evidence(
        source=EvidenceSource.TRANSCRIPT_CONTEXT,
        claim="e' Persona Due",
        weight=0.8,
        meta={"signal": "addressing", "addressed_name": "Persona Due"},
    )
    r = _res(
        speaker_id="Speaker 3",
        plaud_label="Persona Due",
        candidates=[
            Candidate(name="Persona Due", confidence=0.6, evidence=[addr, _plaud_ev("Persona Due")])
        ],
        posterior=0.6,
    )
    v = decide_identity(r)
    assert v.state is IdentityState.VERIFIED and "TEXT_DIRECT" in v.independent_sources


def test_generic_topic_text_does_not_verify():

    topic = Evidence(
        source=EvidenceSource.TRANSCRIPT_CONTEXT,
        claim="parla di salute",
        weight=0.3,
        meta={"signal": "topic"},
    )
    r = _res(
        speaker_id="Speaker 2",
        plaud_label="persona uno",
        candidates=[
            Candidate(
                name="persona uno", confidence=0.4, evidence=[_plaud_ev("persona uno"), topic]
            )
        ],
        posterior=0.4,
    )
    v = decide_identity(r)
    assert v.state is IdentityState.QUARANTINE


def test_fusion_signature_forces_quarantine_with_flag():

    sup = Evidence(
        source=EvidenceSource.TRANSCRIPT_CONTEXT,
        claim="e' alexander",
        weight=0.8,
        direction=EvidenceDirection.SUPPORT,
        meta={"signal": "self_intro"},
    )
    con = Evidence(
        source=EvidenceSource.TRANSCRIPT_CONTEXT,
        claim="NON e' alexander",
        weight=0.8,
        direction=EvidenceDirection.CONTRADICT,
    )
    r = _res(
        speaker_id="Speaker 2",
        plaud_label="persona uno",
        candidates=[Candidate(name="alexander", confidence=0.5, evidence=[sup, con])],
        posterior=0.5,
    )
    v = decide_identity(r)
    assert v.suspected_fused is True
    assert v.state is IdentityState.QUARANTINE and v.kb_fact_grade is False


def test_generic_no_evidence_is_anonymous():
    r = _res(speaker_id="Speaker 1", plaud_label="Speaker 1", candidates=[])
    v = decide_identity(r)
    assert v.state is IdentityState.ANONYMOUS and v.name is None and v.kb_fact_grade is False

""






from tools.plaud.pl_types import Candidate, SpeakerResolution
from tools.plaud.pl_write_policy import (
    WriteAction,
    decide_write,
    is_generic_label,
    is_writable_name,
)


def test_is_writable_name_rejects_entity_ids_and_generics():
    for bad in [
        None,
        "",
        "Speaker 1",
        "person_0000b001",
        "person 90000000",
        "company_ab12cd",
        "entity_00ff99",
    ]:
        assert not is_writable_name(bad), bad
    for ok in ["Persona Due", "nom", "Nomesei", "persona tre"]:
        assert is_writable_name(ok), ok


def test_generic_slot_entity_id_name_is_not_written():

    r = _res(
        speaker_id="Speaker 4",
        plaud_label="Speaker 4",
        candidates=[Candidate(name="person_0000b001", confidence=0.5, entity_id="person_0000b001")],
    )
    d = decide_write(r)
    assert d.action is WriteAction.SKIP_NO_EVIDENCE
    assert d.writes_transcript is False


def test_generic_slot_corroborated_but_entity_id_name_not_written():
    r = _res(
        speaker_id="Speaker 5",
        plaud_label="Speaker 5",
        candidates=[Candidate(name="person_abc123", confidence=0.9, entity_id="person_abc123")],
        proposed_name="person_abc123",
        corroborated=True,
    )
    d = decide_write(r)

    assert d.writes_transcript is False
    assert d.action is WriteAction.SKIP_NO_EVIDENCE


def _res(**kw) -> SpeakerResolution:
    cands = kw.pop("candidates", [])
    r = SpeakerResolution(speaker_id=kw.pop("speaker_id", "Speaker 1"), candidates=cands)
    for k, v in kw.items():
        setattr(r, k, v)
    return r


def test_is_generic_label():
    for g in [None, "", "  ", "Speaker 1", "speaker_02", "SPK 3", "Speaker 12"]:
        assert is_generic_label(g), g
    for n in ["Persona Due", "Nomeuno", "Wpnomea Cognomeuno.tech"]:
        assert not is_generic_label(n), n


def test_generic_slot_corroborated_writes_and_enrolls():
    r = _res(
        speaker_id="Speaker 1",
        plaud_label="Speaker 1",
        candidates=[Candidate(name="Persona Due", confidence=0.9)],
        proposed_name="Persona Due",
        corroborated=True,
    )
    d = decide_write(r)
    assert d.action is WriteAction.WRITE_CERTAIN
    assert d.write_name == "Persona Due"
    assert d.enroll is True and d.certain is True
    assert d.writes_transcript is True


def test_generic_slot_weak_kb_resolved_writes_suggested_no_enroll():
    r = _res(
        speaker_id="Speaker 2",
        plaud_label="Speaker 2",

        candidates=[Candidate(name="Nomeplw", confidence=0.5, entity_id="person_p1")],
        proposed_name=None,
        corroborated=False,
    )
    d = decide_write(r)
    assert d.action is WriteAction.WRITE_SUGGESTED
    assert d.write_name == "Nomeplw"
    assert d.enroll is False and d.certain is False
    assert d.writes_transcript is True


def test_generic_slot_weak_text_token_without_entity_is_skipped():

    r = _res(
        speaker_id="Speaker 1",
        plaud_label="Speaker 1",
        candidates=[Candidate(name="tutti", confidence=0.4, entity_id=None)],
    )
    d = decide_write(r)
    assert d.action is WriteAction.SKIP_NO_EVIDENCE
    assert d.writes_transcript is False


def test_generic_slot_no_candidate_skips():
    r = _res(speaker_id="Speaker 3", plaud_label="Speaker 3", candidates=[])
    d = decide_write(r)
    assert d.action is WriteAction.SKIP_NO_EVIDENCE
    assert d.write_name is None and d.enroll is False
    assert d.writes_transcript is False


def test_named_confirmed_is_certain_no_write():
    r = _res(
        speaker_id="Speaker 1",
        plaud_label="Persona Due",
        candidates=[Candidate(name="Persona Due", confidence=0.8)],
        plaud_disagree=False,
    )
    d = decide_write(r)
    assert d.action is WriteAction.CONFIRM_ONLY
    assert d.write_name is None
    assert d.certain is True and d.enroll is False
    assert d.writes_transcript is False


def test_named_disagree_goes_to_review_never_overwrite():
    r = _res(
        speaker_id="Speaker 2",
        plaud_label="Persona Due",
        candidates=[Candidate(name="Persona Uno", confidence=0.85, entity_id="person_x")],
        plaud_disagree=True,
    )
    d = decide_write(r)
    assert d.action is WriteAction.REVIEW_CONFLICT
    assert d.write_name is None
    assert d.enroll is False and d.certain is False
    assert d.writes_transcript is False


def test_named_other_corroborated_proposal_goes_to_review():


    r = _res(
        speaker_id="Speaker 4",
        plaud_label="Wpnomea Cognomeuno.tech",
        candidates=[Candidate(name="Wpnomea Cognomedue", confidence=0.9)],
        proposed_name="Wpnomea Cognomedue",
        corroborated=True,
        plaud_disagree=False,
    )
    d = decide_write(r)
    assert d.action is WriteAction.REVIEW_CONFLICT
    assert d.write_name is None


def test_named_no_signal_keeps_plaud():
    r = _res(speaker_id="Speaker 5", plaud_label="Nomesette", candidates=[])
    d = decide_write(r)
    assert d.action is WriteAction.KEEP_PLAUD
    assert d.write_name is None and d.enroll is False


def test_only_generic_slots_ever_auto_write():

    named = _res(
        speaker_id="Speaker 1",
        plaud_label="Persona Due",
        candidates=[Candidate(name="Nomeotto", confidence=0.95)],
        proposed_name="Nomeotto",
        corroborated=True,
        plaud_disagree=True,
    )
    assert not decide_write(named).writes_transcript

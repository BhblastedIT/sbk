""

from tools.plaud import pl_voice_clean as vc
from tools.plaud.pl_types import EvidenceSource


def _reg(entries):
    return {"version": 1, "n_people": len(entries), "entries": entries}


def test_clean_registry_as_matchlist():
    reg = _reg(
        [
            {
                "name": "Persona Uno",
                "key": "persona uno",
                "entity_id": "p_m",
                "vec": [1.0, 0.0],
            },
            {"name": "Senza vec", "key": "x", "entity_id": None, "vec": []},
        ]
    )
    ml = vc.clean_registry_as_matchlist(reg)
    assert len(ml) == 1 and ml[0]["name"] == "Persona Uno" and ml[0]["entity_id"] == "p_m"


def test_emit_trusted_voice_evidence_marks_trusted():
    matches = {
        "Speaker 1": [{"name": "Persona Uno", "entity_id": "p_m", "score": 0.93, "confident": True}]
    }
    ev = vc.emit_trusted_voice_evidence(matches)
    assert "Speaker 1" in ev
    e = ev["Speaker 1"][0]
    assert e.source is EvidenceSource.VOICE_EMBEDDING
    assert e.meta["trusted"] is True
    assert e.meta["signal"] == "voice_match_clean"
    assert e.entity_id == "p_m"


def test_match_against_clean_end_to_end():

    reg = _reg(
        [
            {
                "name": "Persona Uno",
                "key": "persona uno",
                "entity_id": "p_m",
                "vec": [1.0, 0.0, 0.0, 0.0],
            }
        ]
    )
    spk_emb = {"Speaker 1": [0.99, 0.14, 0.0, 0.0]}
    ev = vc.match_against_clean(spk_emb, registry=reg)
    assert "Speaker 1" in ev and ev["Speaker 1"][0].meta["trusted"] is True


def test_match_against_empty_registry_returns_empty():
    assert vc.match_against_clean({"Speaker 1": [1.0, 0.0]}, registry=_reg([])) == {}


def test_verified_via_clean_voice_lifts_identity(monkeypatch):

    from tools.plaud.pl_identity import IdentityState, decide_identity
    from tools.plaud.pl_types import Candidate, SpeakerResolution

    reg = _reg(
        [
            {
                "name": "Persona Uno",
                "key": "persona uno",
                "entity_id": "p_m",
                "vec": [1.0, 0.0, 0.0, 0.0],
            }
        ]
    )
    ev = vc.match_against_clean({"Speaker 1": [0.99, 0.14, 0.0, 0.0]}, registry=reg)
    cand = Candidate(name="Persona Uno", confidence=0.8, evidence=ev["Speaker 1"])
    res = SpeakerResolution(
        speaker_id="Speaker 1", plaud_label="Speaker 1", candidates=[cand], posterior=0.8
    )

    v = decide_identity(res, voice_registry_trusted=False)
    assert v.state is IdentityState.VERIFIED and "VOICE" in v.independent_sources

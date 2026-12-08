""






from tools.plaud import pl_plan
from tools.plaud.pl_types import Candidate, SpeakerResolution


def _fake_resolutions():
    return {

        "Speaker 1": SpeakerResolution(
            speaker_id="Speaker 1",
            plaud_label="Speaker 1",
            candidates=[Candidate(name="Plnomea", confidence=0.9)],
            proposed_name="Plnomea",
            corroborated=True,
        ),

        "Speaker 2": SpeakerResolution(
            speaker_id="Speaker 2",
            plaud_label="Speaker 2",
            candidates=[Candidate(name="Plnomeb", confidence=0.5, entity_id="persona_2")],
        ),

        "Speaker 3": SpeakerResolution(
            speaker_id="Speaker 3",
            plaud_label="Nomeuno",
            candidates=[Candidate(name="Plnomec", confidence=0.9, entity_id="p")],
            plaud_disagree=True,
        ),

        "Speaker 4": SpeakerResolution(
            speaker_id="Speaker 4",
            plaud_label="Plnomed",
            candidates=[Candidate(name="Plnomed", confidence=0.8)],
        ),
    }


def test_build_plan_buckets(monkeypatch):
    monkeypatch.setattr(pl_plan, "resolve_speakers", lambda *a, **k: _fake_resolutions())
    plan = pl_plan.build_plan([{"speaker": "x"}], file_id="F1")

    assert plan["file_id"] == "F1"
    assert plan["n_speakers"] == 4

    assert plan["rename_ops_certain"] == {"Speaker 1": "Plnomea"}
    assert plan["enroll_speaker_ids"] == ["Speaker 1"]

    assert plan["rename_ops_suggested"] == {"Speaker 2": "Plnomeb"}

    assert len(plan["writes"]) == 2
    assert len(plan["review"]) == 1 and plan["review"][0]["speaker_id"] == "Speaker 3"
    assert len(plan["noops"]) == 1 and plan["noops"][0]["speaker_id"] == "Speaker 4"


def test_build_plan_summary_counts(monkeypatch):
    monkeypatch.setattr(pl_plan, "resolve_speakers", lambda *a, **k: _fake_resolutions())
    plan = pl_plan.build_plan([{"speaker": "x"}])
    s = plan["summary"]
    assert s.get("WRITE_CERTAIN") == 1
    assert s.get("WRITE_SUGGESTED") == 1
    assert s.get("REVIEW_CONFLICT") == 1
    assert s.get("CONFIRM_ONLY") == 1


def test_name_uniqueness_guard_drops_same_name_on_multiple_speakers(monkeypatch):

    def dupes():
        return {
            "Speaker 1": SpeakerResolution(
                speaker_id="Speaker 1",
                plaud_label="Speaker 1",
                candidates=[Candidate(name="Plnomee", confidence=0.6, entity_id="p_b")],
            ),
            "Speaker 2": SpeakerResolution(
                speaker_id="Speaker 2",
                plaud_label="Speaker 2",
                candidates=[Candidate(name="Plnomee", confidence=0.6, entity_id="p_b")],
            ),

            "Speaker 3": SpeakerResolution(
                speaker_id="Speaker 3",
                plaud_label="Speaker 3",
                candidates=[Candidate(name="Plnomea", confidence=0.9)],
                proposed_name="Plnomea",
                corroborated=True,
            ),
        }

    monkeypatch.setattr(pl_plan, "resolve_speakers", lambda *a, **k: dupes())
    plan = pl_plan.build_plan([{"speaker": "x"}])

    assert (
        "Speaker 1" not in plan["rename_ops_certain"]
        and "Speaker 1" not in plan["rename_ops_suggested"]
    )
    assert (
        "Speaker 2" not in plan["rename_ops_certain"]
        and "Speaker 2" not in plan["rename_ops_suggested"]
    )

    assert plan["rename_ops_certain"].get("Speaker 3") == "Plnomea"

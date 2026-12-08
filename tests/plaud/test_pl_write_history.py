""

from tools.plaud import pl_write_history as H


def test_record_and_revert_roundtrip(tmp_path):
    p = tmp_path / "hist.jsonl"
    e = H.record_write(
        "file_abc",
        {"Speaker 4": {"old": "Speaker 4", "new": "Persona Uno"}},
        ["raw", "polish"],
        note_title="Riunione",
        ts="2026-08-01T10:00:00+00:00",
        path=p,
    )
    assert e["kind"] == "rename"

    assert H.revert_rename_ops(e) == {"Speaker 4": "Speaker 4"}
    hist = H.load_history(p)
    assert len(hist) == 1 and hist[0]["file_id"] == "file_abc"
    assert H.last_write_for("file_abc", p)["ops"]["Speaker 4"]["new"] == "Persona Uno"


def test_enroll_record(tmp_path):
    p = tmp_path / "h.jsonl"
    H.record_enroll("file_x", [{"speaker_id": "Speaker 4", "name": "Nomesei"}], ts="t", path=p)
    hist = H.load_history(p)
    assert hist[0]["kind"] == "enroll" and hist[0]["enrolled"][0]["name"] == "Nomesei"


def test_append_only_and_last(tmp_path):
    p = tmp_path / "h.jsonl"
    H.record_write("f", {"Speaker 1": {"old": "Speaker 1", "new": "A"}}, ["raw"], ts="t1", path=p)
    H.record_write("f", {"Speaker 1": {"old": "A", "new": "B"}}, ["raw"], ts="t2", path=p)
    assert len(H.load_history(p)) == 2
    assert H.last_write_for("f", p)["ops"]["Speaker 1"]["new"] == "B"

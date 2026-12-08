""






import json

from tools.plaud.pl_calibrate import (
    CalibrationReport,
    bucket_of,
    evaluate,
    load_eval_by_file,
    name_matches,
    norm_name,
)




def test_norm_name_handles_none_and_spaces():
    assert norm_name(None) == ""
    assert norm_name("  Persona   Uno ") == "persona uno"


def test_name_matches_exact_and_containment():
    assert name_matches("Titolare", "Titolare Esempio") is True
    assert name_matches("esempio titolare", "Esempio") is True
    assert name_matches("Nomeuno", "Nomeuno") is True


def test_name_matches_rejects_empty():
    assert name_matches("", "Nomeuno") is False
    assert name_matches("Nomeuno", "") is False





def test_bucket_edges():
    assert bucket_of(0.0) == "0.00-0.35"
    assert bucket_of(0.349) == "0.00-0.35"
    assert bucket_of(0.35) == "0.35-0.45"
    assert bucket_of(0.80) == "0.75-1.01"
    assert bucket_of(1.0) == "0.75-1.01"





def test_report_accuracy():
    r = CalibrationReport(total=10, correct=8)
    assert r.accuracy == 0.8


def test_report_zero_division_safe():

    r = CalibrationReport()
    assert r.accuracy == 0.0
    assert r.confirm_accuracy == 0.0
    assert r.propose_accuracy == 0.0
    assert r.disagree_precision == 0.0


def test_report_disagree_precision():

    r = CalibrationReport(disagree_total=2, disagree_false=1)
    assert r.disagree_precision == 0.5

    r2 = CalibrationReport(disagree_total=3, disagree_false=0)
    assert r2.disagree_precision == 1.0


def test_report_to_dict_has_lanes_and_buckets():
    r = CalibrationReport(total=1, correct=1)
    r.bucket_hits["0.35-0.45"] = [1, 1]
    r.lane_hits["AUTO"] = [1, 1]
    d = r.to_dict()
    assert d["buckets"]["0.35-0.45"]["accuracy"] == 1.0
    assert d["lanes"]["AUTO"]["accuracy"] == 1.0





def test_load_eval_by_file(tmp_path):
    p = tmp_path / "eval.json"
    p.write_text(
        json.dumps(
            {
                "records": [
                    {"file": "a.json", "speaker_id": "Speaker 1", "truth_name": "Nomeuno"},
                    {"file": "a.json", "speaker_id": "Speaker 2", "truth_name": "Nomedue"},
                    {"file": "b.json", "speaker_id": "Speaker 1", "truth_name": "Owner"},
                ]
            }
        )
    )
    by_file = load_eval_by_file(p)
    assert set(by_file) == {"a.json", "b.json"}
    assert by_file["a.json"]["Speaker 2"] == "Nomedue"





def _write_transcript(path, segments):
    path.write_text(json.dumps(segments))


def test_evaluate_scores_and_covers_lanes(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()


    _write_transcript(
        raw / "conferma.json",
        [
            {"original_speaker": "Speaker 1", "speaker": "Nomeuno", "content": "ok proseguiamo"},
            {"original_speaker": "Speaker 1", "speaker": "Nomeuno", "content": "come dicevo"},
            {"original_speaker": "Speaker 2", "speaker": "Nomedue", "content": "certo"},
        ],
    )
    by_file = {
        "conferma.json": {"Speaker 1": "Nomeuno", "Speaker 2": "Nomedue"},
    }
    report = evaluate(by_file, raw, name_index=None, calibrated=True)
    assert report.total == 2

    assert report.correct == 2
    assert report.confirm_plaud_total == 2

    d = report.to_dict()
    assert "AUTO" in d["lanes"]
    assert d["lanes"]["AUTO"]["total"] >= 1


def test_evaluate_skips_missing_files(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    by_file = {"nonexiste.json": {"Speaker 1": "Nomeuno"}}
    report = evaluate(by_file, raw, name_index=None)
    assert report.total == 0

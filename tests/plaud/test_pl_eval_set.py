""











from __future__ import annotations

import json
from pathlib import Path

import pytest



from sbk_config import DATA_ROOT  # noqa: E402
from tools.plaud.pl_eval_set import (
    EvalRecord,
    build_eval_set,
    build_eval_set_with_stats,
    extract_ground_truth,
    is_named,
    save_eval_set,
)

REAL_RAW_DIR = DATA_ROOT / "plaud" / "raw"







@pytest.mark.parametrize(
    "value",
    [
        "Persona Titolare",
        "Nomeev",
        "persona due",
        "Persona Uno",
    ],
)
def test_is_named_accetta_nomi(value):
    assert is_named(value) is True


@pytest.mark.parametrize(
    "value",
    [
        "Speaker 1",
        "Speaker 2",
        "Speaker  10",
        "speaker 3",
        "SPEAKER 4",
        "Unknown",
        "unknown",
        "sconosciuto",
        "",
        "   ",
        None,
        123,
        {"speaker": "x"},
    ],
)
def test_is_named_rifiuta_generici_e_non_stringhe(value):
    assert is_named(value) is False







def test_extract_mappa_solo_speaker_rivisti():
    segments = [
        {"original_speaker": "Speaker 1", "speaker": "Speaker 1", "content": "a"},
        {"original_speaker": "Speaker 2", "speaker": "Persona Titolare", "content": "b"},
        {"original_speaker": "Speaker 2", "speaker": "Persona Titolare", "content": "c"},
        {"original_speaker": "Speaker 3", "speaker": "Speaker 3", "content": "d"},
    ]
    truth = extract_ground_truth(segments)

    assert truth == {"Speaker 2": "Persona Titolare"}


def test_extract_vuoto_se_tutto_generico():
    segments = [
        {"original_speaker": "Speaker 1", "speaker": "Speaker 1"},
        {"original_speaker": "Speaker 2", "speaker": "Speaker 2"},
    ]
    assert extract_ground_truth(segments) == {}


def test_extract_ignora_segmenti_senza_original_speaker():

    segments = [
        {"speaker": "Nomeev", "content": "x"},
        {"original_speaker": None, "speaker": "Nomepev"},
    ]
    assert extract_ground_truth(segments) == {}


def test_extract_maggioranza_sui_conflitti():

    segments = [
        {"original_speaker": "Speaker 1", "speaker": "Persona Tre"},
        {"original_speaker": "Speaker 1", "speaker": "Persona Tre"},
        {"original_speaker": "Speaker 1", "speaker": "Nomeev Cognomeev"},
    ]
    assert extract_ground_truth(segments) == {"Speaker 1": "Persona Tre"}


def test_extract_multi_speaker():
    segments = [
        {"original_speaker": "Speaker 1", "speaker": "Qux"},
        {"original_speaker": "Speaker 2", "speaker": "Speaker 2"},
        {"original_speaker": "Speaker 3", "speaker": "Nomep"},
    ]
    assert extract_ground_truth(segments) == {"Speaker 1": "Qux", "Speaker 3": "Nomep"}


def test_extract_deterministico():
    segments = [
        {"original_speaker": "Speaker 2", "speaker": "Nome Uno"},
        {"original_speaker": "Speaker 1", "speaker": "Nome Due"},
    ]
    a = extract_ground_truth(segments)
    b = extract_ground_truth(list(reversed(segments)))
    assert a == b == {"Speaker 1": "Nome Due", "Speaker 2": "Nome Uno"}







def _write_transcript(dir_path: Path, name: str, segments: list[dict]) -> None:
    (dir_path / name).write_text(json.dumps(segments), encoding="utf-8")


def test_build_scarta_file_solo_generici(tmp_path):
    _write_transcript(
        tmp_path,
        "reviewed.json",
        [
            {"original_speaker": "Speaker 1", "speaker": "Qux Cognomex"},
            {"original_speaker": "Speaker 2", "speaker": "Speaker 2"},
        ],
    )
    _write_transcript(
        tmp_path,
        "only_generic.json",
        [
            {"original_speaker": "Speaker 1", "speaker": "Speaker 1"},
            {"original_speaker": "Speaker 2", "speaker": "Speaker 2"},
        ],
    )
    records, stats = build_eval_set_with_stats(tmp_path)
    assert records == [
        EvalRecord(file="reviewed.json", speaker_id="Speaker 1", truth_name="Qux Cognomex")
    ]
    assert stats.files_scanned == 2
    assert stats.files_with_truth == 1
    assert stats.files_only_generic == 1
    assert stats.records == 1


def test_build_limit_e_ordinamento(tmp_path):
    _write_transcript(
        tmp_path,
        "b.json",
        [{"original_speaker": "Speaker 2", "speaker": "Nomesette"}],
    )
    _write_transcript(
        tmp_path,
        "a.json",
        [
            {"original_speaker": "Speaker 3", "speaker": "Nomeotto"},
            {"original_speaker": "Speaker 1", "speaker": "Qux"},
        ],
    )
    records = build_eval_set(tmp_path)

    assert [(r.file, r.speaker_id, r.truth_name) for r in records] == [
        ("a.json", "Speaker 1", "Qux"),
        ("a.json", "Speaker 3", "Nomeotto"),
        ("b.json", "Speaker 2", "Nomesette"),
    ]

    limited = build_eval_set(tmp_path, limit=1)
    assert {r.file for r in limited} == {"a.json"}


def test_build_tollera_json_rotto(tmp_path):
    (tmp_path / "broken.json").write_text("{ not json", encoding="utf-8")
    _write_transcript(
        tmp_path,
        "good.json",
        [{"original_speaker": "Speaker 1", "speaker": "Ok Name"}],
    )
    records, stats = build_eval_set_with_stats(tmp_path)
    assert stats.records == 1
    assert records[0].truth_name == "Ok Name"


def test_save_eval_set_json_valido(tmp_path):
    records = [EvalRecord(file="f.json", speaker_id="Speaker 1", truth_name="Nomenove")]
    _, stats = build_eval_set_with_stats(tmp_path)
    out = save_eval_set(records, tmp_path / "eval" / "set.json", stats=stats)
    assert out.exists()
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["version"] == 1
    assert loaded["records"] == [
        {"file": "f.json", "speaker_id": "Speaker 1", "truth_name": "Nomenove"}
    ]
    assert "stats" in loaded







@pytest.mark.dato_vero
@pytest.mark.skipif(not REAL_RAW_DIR.is_dir(), reason="real Plaud corpus not present")
def test_build_su_corpus_reale_non_vuoto():


    records, stats = build_eval_set_with_stats(REAL_RAW_DIR, limit=200)
    assert stats.files_scanned > 0
    assert stats.records > 0, "expected at least one file already reviewed in the real sample"

    for r in records:
        assert r.file.endswith(".json")
        assert r.speaker_id.lower().startswith("speaker ")
        assert is_named(r.truth_name)

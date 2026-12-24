""






from tools.plaud.pl_write import (
    POLISH_SOURCE_TYPE,
    build_patch_body,
    build_polish_segments,
)
from tools.plaud.pl_write_base import RenameOp


def _segs():
    return [
        {
            "start_time": 0,
            "end_time": 1,
            "content": "a",
            "speaker": "Speaker 1",
            "original_speaker": "Speaker 1",
            "embeddingKey": "k1",
        },
        {
            "start_time": 1,
            "end_time": 2,
            "content": "b",
            "speaker": "Speaker 2",
            "original_speaker": "Speaker 2",
            "embeddingKey": "k2",
        },
        {
            "start_time": 2,
            "end_time": 3,
            "content": "c",
            "speaker": "Speaker 1",
            "original_speaker": "Speaker 1",
            "embeddingKey": "k3",
        },
    ]


def test_raw_body_matches_original_speaker_and_keeps_embeddingkey():
    body, changed = build_patch_body(_segs(), [RenameOp("Speaker 1", "Nomeuno")])
    assert changed == 2
    tr = body["trans_result"]
    assert body["support_mul_summ"] is True
    assert [s["speaker"] for s in tr] == ["Nomeuno", "Speaker 2", "Nomeuno"]


    assert [s["embeddingKey"] for s in tr] == ["k1", "k2", "k3"]

    assert [s["original_speaker"] for s in tr] == ["Speaker 1", "Speaker 2", "Speaker 1"]


def test_polish_rinomina_lascia_i_nomi_di_riga():

    segs = _segs() + [
        {
            "start_time": 3,
            "end_time": 4,
            "content": "d",
            "speaker": "Nomedue",
            "original_speaker": "Speaker 1",
        }
    ]
    new, changed = build_polish_segments(segs, [RenameOp("Speaker 1", "Nomeuno")])
    assert changed == 2
    assert [s["speaker"] for s in new] == ["Nomeuno", "Speaker 2", "Nomeuno", "Nomedue"]


def test_polish_body_keeps_all_fields():
    new, changed = build_polish_segments(_segs(), [RenameOp("Speaker 2", "Nomeotto")])
    assert changed == 1
    assert [s["speaker"] for s in new] == ["Speaker 1", "Nomeotto", "Speaker 1"]

    assert new[1]["embeddingKey"] == "k2"
    assert all("content" in s for s in new)


def test_no_match_is_zero_changed_both():
    _, c_raw = build_patch_body(_segs(), [RenameOp("Speaker 9", "Nobody")])
    _, c_pol = build_polish_segments(_segs(), [RenameOp("Speaker 9", "Nobody")])
    assert c_raw == 0 and c_pol == 0


def test_polish_source_type_constant():
    assert POLISH_SOURCE_TYPE == "transaction_polish"

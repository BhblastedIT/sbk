""





import pytest

from tools.plaud.pl_write import (
    WriteError,
    build_patch_body,
    current_labels,
    parse_rename_arg,
)
from tools.plaud.pl_write_base import RenameOp


def _seg(orig, speaker, content="x", emb=None):
    s = {
        "start_time": 100,
        "end_time": 200,
        "content": content,
        "speaker": speaker,
        "original_speaker": orig,
    }
    if emb is not None:
        s["embeddingKey"] = emb
    return s





def test_body_matches_on_original_speaker_even_if_renamed():

    segs = [_seg("Speaker 1", "owner"), _seg("Speaker 2", "nomewrb")]
    body, changed = build_patch_body(segs, [RenameOp("Speaker 2", "TEST")])
    assert changed == 1
    assert body["trans_result"][1]["speaker"] == "TEST"
    assert body["trans_result"][0]["speaker"] == "owner"
    assert body["support_mul_summ"] is True


def test_body_has_only_five_fields_embeddingkey_excluded():

    segs = [_seg("Speaker 1", "Speaker 1", emb="abc123")]
    body, _ = build_patch_body(segs, [RenameOp("Speaker 1", "Nomewra")])
    seg_out = body["trans_result"][0]
    assert set(seg_out.keys()) == {
        "start_time",
        "end_time",
        "content",
        "speaker",
        "original_speaker",
    }
    assert "embeddingKey" not in seg_out
    assert seg_out["speaker"] == "Nomewra"


def test_body_zero_change_when_name_equals_current():
    segs = [_seg("Speaker 1", "Nomewrc")]
    body, changed = build_patch_body(segs, [RenameOp("Speaker 1", "Nomewrc")])
    assert changed == 0
    assert body["trans_result"][0]["speaker"] == "Nomewrc"


def test_body_all_segments_returned():

    segs = [_seg("Speaker 1", "a"), _seg("Speaker 2", "b"), _seg("Speaker 1", "a")]
    body, _ = build_patch_body(segs, [RenameOp("Speaker 1", "X")])
    assert len(body["trans_result"]) == 3


def test_body_multiple_renames():
    segs = [_seg("Speaker 1", "Speaker 1"), _seg("Speaker 2", "Speaker 2")]
    body, changed = build_patch_body(
        segs, [RenameOp("Speaker 1", "Nomewra"), RenameOp("Speaker 2", "Nomewrc")]
    )
    assert changed == 2
    assert body["trans_result"][0]["speaker"] == "Nomewra"
    assert body["trans_result"][1]["speaker"] == "Nomewrc"





def test_parse_rename_arg():
    op = parse_rename_arg("Speaker 2=Persona Uno")
    assert op.speaker_id == "Speaker 2"
    assert op.new_name == "Persona Uno"


def test_parse_rename_arg_trims():
    op = parse_rename_arg("  Speaker 1  =  Nomewra  ")
    assert op.speaker_id == "Speaker 1"
    assert op.new_name == "Nomewra"


def test_parse_rename_arg_invalid():
    with pytest.raises(WriteError):
        parse_rename_arg("no-equals-sign")





def test_current_labels():
    segs = [
        _seg("Speaker 1", "owner"),
        _seg("Speaker 2", "nomewrb"),
        _seg("Speaker 1", "owner"),
    ]
    labels = current_labels(segs)
    assert labels == {"Speaker 1": "owner", "Speaker 2": "nomewrb"}

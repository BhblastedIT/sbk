""






import pytest

from tools.plaud.pl_write import (
    WriteError,
    build_patch_body,
    current_labels,
    parse_rename_arg,
)
from tools.plaud.pl_write_base import RenameOp


def _seg(orig, speaker, content="x", emb=None, start=100):
    s = {
        "start_time": start,
        "end_time": start + 100,
        "content": content,
        "speaker": speaker,
        "original_speaker": orig,
    }
    if emb is not None:
        s["embeddingKey"] = emb
    return s





def test_a_pari_conto_l_etichetta_della_voce_e_quella_generica():
    ""

    segs = [
        _seg("Speaker 2", "Nomeuno Riga", start=0),
        _seg("Speaker 2", "Speaker 2", start=100),
        _seg("Speaker 2", "Nomeuno Riga", start=200),
        _seg("Speaker 2", "Speaker 2", start=300),
    ]
    assert current_labels(segs) == {"Speaker 2": "Speaker 2"}
    body, n = build_patch_body(segs, [RenameOp("Speaker 2", "Nomevoce")])
    assert n == 2
    assert [s["speaker"] for s in body["trans_result"]].count("Nomeuno Riga") == 2

    tutti_nomi = [
        _seg("Speaker 2", "Nomeuno Riga", start=0),
        _seg("Speaker 2", "Nomedue Riga", start=100),
    ]
    assert current_labels(tutti_nomi) == {"Speaker 2": "Nomeuno Riga"}


def test_la_rinomina_non_tocca_le_righe_escluse():
    ""

    segs = [
        _seg("Speaker 2", "Nomeuno Riga", start=0),
        _seg("Speaker 2", "Nomeuno Riga", start=100),
        _seg("Speaker 2", "Speaker 2", start=200),
    ]
    op = RenameOp("Speaker 2", "Nomevoce", righe_escluse=((0, 100), (100.0, 200.0)))
    body, n = build_patch_body(segs, [op])
    assert n == 1
    assert [s["speaker"] for s in body["trans_result"]] == [
        "Nomeuno Riga",
        "Nomeuno Riga",
        "Nomevoce",
    ]

    op = RenameOp(
        "Speaker 2", "Nomevoce", etichetta_prima="Nomeuno Riga", righe_escluse=((0, 100),)
    )
    body, n = build_patch_body(segs, [op])
    assert [s["speaker"] for s in body["trans_result"]] == ["Nomeuno Riga", "Nomevoce", "Speaker 2"]


def test_body_matches_on_original_speaker_even_if_renamed():

    segs = [_seg("Speaker 1", "nomewrd"), _seg("Speaker 2", "nomewrb")]
    body, changed = build_patch_body(segs, [RenameOp("Speaker 2", "TEST")])
    assert changed == 1
    assert body["trans_result"][1]["speaker"] == "TEST"
    assert body["trans_result"][0]["speaker"] == "nomewrd"
    assert body["support_mul_summ"] is True


def test_corpo_porta_la_riga_intera():


    cambiata = {
        "start_time": 0,
        "end_time": 900,
        "content": "a",
        "speaker": "Speaker 1",
        "original_speaker": "Speaker 1",
        "segment_uid": "uid-1",
        "embeddingKey": "emb-1",
        "chiave_sconosciuta": {"x": [1, 2]},
    }
    ferma = {
        "start_time": 900,
        "end_time": 1800,
        "content": "b",
        "speaker": "Speaker 2",
        "original_speaker": "Speaker 2",
        "segment_uid": "uid-2",
        "altra": 7,
    }
    body, changed = build_patch_body([cambiata, ferma], [RenameOp("Speaker 1", "Nomewra")])
    assert changed == 1
    out0, out1 = body["trans_result"]
    assert set(out0) == set(cambiata)
    assert {k: v for k, v in out0.items() if k != "speaker"} == {
        k: v for k, v in cambiata.items() if k != "speaker"
    }
    assert out0["speaker"] == "Nomewra"
    assert out1 == ferma


def test_corpo_non_toglie_mai_una_chiave_del_grezzo():

    segs = [_seg("Speaker 1", "Speaker 1", emb="abc123")]
    segs[0]["segment_uid"] = "u"
    body, _ = build_patch_body(segs, [RenameOp("Speaker 1", "Nomewra")])
    seg_out = body["trans_result"][0]
    assert set(segs[0]) <= set(seg_out)
    assert seg_out["embeddingKey"] == "abc123"
    assert seg_out["segment_uid"] == "u"
    assert seg_out["speaker"] == "Nomewra"


def test_original_speaker_si_aggiunge_solo_dove_manca():
    segs = [{"start_time": 0, "end_time": 1, "content": "a", "speaker": "Speaker 3"}]
    body, changed = build_patch_body(segs, [RenameOp("Speaker 3", "Nomewra")])
    assert changed == 1
    assert body["trans_result"][0]["original_speaker"] == "Speaker 3"
    assert body["trans_result"][0]["speaker"] == "Nomewra"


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


def test_rinomina_voce_lascia_i_nomi_di_riga():


    segs = [
        _seg("Speaker 2", "Speaker 2", start=0),
        _seg("Speaker 2", "Nomewra", start=100),
        _seg("Speaker 2", "Speaker 2", start=200),
        _seg("Speaker 2", "Speaker 2", start=300),
        _seg("Speaker 1", "Speaker 1", start=400),
    ]
    body, changed = build_patch_body(segs, [RenameOp("Speaker 2", "Nomewrb")])
    assert changed == 3
    assert [s["speaker"] for s in body["trans_result"]] == [
        "Nomewrb",
        "Nomewra",
        "Nomewrb",
        "Nomewrb",
        "Speaker 1",
    ]


def test_etichetta_prima_esplicita_vince_sulla_piu_frequente():

    segs = [
        _seg("Speaker 2", "Speaker 2", start=0),
        _seg("Speaker 2", "Speaker 2", start=100),
        _seg("Speaker 2", "Nomewra", start=200),
    ]
    body, changed = build_patch_body(
        segs, [RenameOp("Speaker 2", "Nomewrb", etichetta_prima="Nomewra")]
    )
    assert changed == 1
    assert [s["speaker"] for s in body["trans_result"]] == ["Speaker 2", "Speaker 2", "Nomewrb"]


def test_etichetta_prima_che_non_ce_non_cambia_niente():
    segs = [_seg("Speaker 2", "Speaker 2")]
    _, changed = build_patch_body(
        segs, [RenameOp("Speaker 2", "Nomewrb", etichetta_prima="Nomewrz")]
    )
    assert changed == 0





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
        _seg("Speaker 1", "nomewrd"),
        _seg("Speaker 2", "nomewrb"),
        _seg("Speaker 1", "nomewrd"),
    ]
    labels = current_labels(segs)
    assert labels == {"Speaker 1": "nomewrd", "Speaker 2": "nomewrb"}


def test_current_labels_prende_la_piu_frequente():

    segs = [
        _seg("Speaker 1", "Nomewra"),
        _seg("Speaker 1", "Speaker 1"),
        _seg("Speaker 1", "Speaker 1"),
        _seg("Speaker 1", "Speaker 1"),
    ]
    assert current_labels(segs) == {"Speaker 1": "Speaker 1"}

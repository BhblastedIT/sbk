""

from pathlib import Path

from tools.plaud import pl_voice_seed_wa as seed


def _make_chat(tmp: Path, chatname: str, lines: list[str], opus_files: list[str]):
    d = tmp / f"WhatsApp Chat - {chatname}"
    d.mkdir(parents=True)
    (d / "_chat.txt").write_text("\n".join(lines), encoding="utf-8")
    for f in opus_files:
        (d / f).write_bytes(b"fake-opus")
    return d


def test_parse_chat_extracts_counterpart_and_audio(tmp_path):
    d = _make_chat(
        tmp_path,
        "Nomeuno Cognomeuno",
        [
            "[7/24/23, 19:28:39] Nomeuno Cognomeuno: ‎<attached: a1.opus>",
            "[7/24/23, 19:29:00] Titolare Esempio: ciao",
            "[7/24/23, 19:30:00] Nomeuno Cognomeuno: ‎<attached: a2.opus>",
            "[7/24/23, 19:31:00] Titolare Esempio: ‎<attached: s1.opus>",
        ],
        ["a1.opus", "a2.opus", "s1.opus"],
    )
    info = seed.parse_chat(d / "_chat.txt")
    assert info["is_1to1"] is True
    assert info["counterpart"] == "Nomeuno Cognomeuno"
    assert len(info["audio"]["Nomeuno Cognomeuno"]) == 2
    assert len(info["audio"]["Titolare Esempio"]) == 1


def test_collect_person_clips_separates_self(tmp_path):
    _make_chat(
        tmp_path,
        "Nomeuno Cognomeuno",
        [
            "[1/1/24, 10:00:00] Nomeuno Cognomeuno: ‎<attached: m1.opus>",
            "[1/1/24, 10:01:00] Nomeuno Cognomeuno: ‎<attached: m2.opus>",
            "[1/1/24, 10:02:00] Titolare Esempio: ‎<attached: s1.opus>",
        ],
        ["m1.opus", "m2.opus", "s1.opus"],
    )
    people, self_clips = seed.collect_person_clips(roots=[tmp_path])
    assert "nomeuno cognomeuno" in people
    assert len(people["nomeuno cognomeuno"]["clips"]) == 2
    assert len(self_clips) == 1


def test_group_chat_ignored_for_counterpart(tmp_path):

    _make_chat(
        tmp_path,
        "Vsnomea Vscognomea",
        [
            "[1/1/24, 10:00:00] Nomeuno Cognomeuno: ‎<attached: m1.opus>",
            "[1/1/24, 10:01:00] Anna Verdi: ‎<attached: a1.opus>",
            "[1/1/24, 10:02:00] Titolare Esempio: ciao",
        ],
        ["m1.opus", "a1.opus"],
    )
    people, _ = seed.collect_person_clips(roots=[tmp_path])
    assert people == {}


def test_build_registry_with_fake_encoder(tmp_path):
    _make_chat(
        tmp_path,
        "Nomeuno Cognomeuno",
        [
            "[1/1/24, 10:00:00] Nomeuno Cognomeuno: ‎<attached: m1.opus>",
            "[1/1/24, 10:01:00] Nomeuno Cognomeuno: ‎<attached: m2.opus>",
            "[1/1/24, 10:02:00] Titolare Esempio: ‎<attached: s1.opus>",
            "[1/1/24, 10:03:00] Titolare Esempio: ‎<attached: s2.opus>",
        ],
        ["m1.opus", "m2.opus", "s1.opus", "s2.opus"],
    )

    enc_orig = seed.enc.to_wav16k
    seed.enc.to_wav16k = lambda p, **k: "/tmp/fake.wav"
    import os

    os_remove = os.remove
    os.remove = lambda p: None
    try:
        reg = seed.build_clean_registry(
            roots=[tmp_path],
            min_clips=2,
            resolve_kb=False,
            encoder=lambda wav: [1.0, 0.0, 0.0],
        )
    finally:
        seed.enc.to_wav16k = enc_orig
        os.remove = os_remove
    names = {e["name"] for e in reg["entries"]}
    assert "Nomeuno Cognomeuno" in names
    assert "Titolare Esempio" in names
    nomeuno = next(e for e in reg["entries"] if e["name"] == "Nomeuno Cognomeuno")
    assert nomeuno["n_clips"] == 2 and nomeuno["source"] == "whatsapp"
    assert len(nomeuno["vec"]) == 3


def test_norm_key():
    assert seed._norm_key("Nomeuno  Cognomeuno") == "nomeuno cognomeuno"
    assert seed._norm_key("nomeuno-cognomeuno") == "nomeuno cognomeuno"


def test_la_riga_del_titolare_legge_le_voci_finte():

    import json

    f = Path(__file__).resolve().parents[1] / "fixtures" / "privato" / "sb_plaud.json"
    voci = json.loads(f.read_text(encoding="utf-8"))
    assert voci["NOME_OWNER"].split()[0] == seed._NOME_TITOLARE

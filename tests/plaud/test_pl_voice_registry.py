""




from tools.plaud.pl_voice_registry import (
    extract_speakers,
    load_registry,
    match_to_kb,
    save_registry,
)


class _FakeIndex:
    ""

    def __init__(self, mapping):
        self._m = {k.lower(): set(v) for k, v in mapping.items()}

    def lookup(self, name):
        return set(self._m.get(name.lower(), set()))

    def resolve(self, name):
        return self.lookup(name)


def test_extract_speakers_from_data_wrapper():
    resp = {"data": {"speakers": [{"speaker_id": "a", "speaker_name": "Nomeuno"}]}}
    sp = extract_speakers(resp)
    assert len(sp) == 1 and sp[0]["speaker_name"] == "Nomeuno"


def test_extract_speakers_from_bare_list():
    assert len(extract_speakers([{"speaker_id": "a"}, {"speaker_id": "b"}])) == 2


def test_extract_speakers_empty():
    assert extract_speakers({"status": -1, "msg": "err"}) == []


def test_match_to_kb_resolves_names():
    speakers = [
        {"speaker_id": "s1", "speaker_name": "Persona Uno", "embeddings": {"auto": [0.1] * 256}},
        {"speaker_id": "s2", "speaker_name": "Sconosciuto", "embeddings": {"auto": []}},
    ]
    idx = _FakeIndex({"persona uno": {"person_1"}})
    matched = match_to_kb(speakers, idx)
    assert matched[0]["entity_ids"] == ["person_1"]
    assert matched[0]["has_embedding"] is True
    assert matched[0]["n_dims"] == 256
    assert matched[1]["entity_ids"] == []
    assert matched[1]["has_embedding"] is False


def test_match_to_kb_without_index():
    speakers = [{"speaker_id": "s1", "speaker_name": "Nomeuno"}]
    matched = match_to_kb(speakers, None)
    assert matched[0]["entity_ids"] == []


def test_save_and_load_registry(tmp_path, monkeypatch):

    import tools.plaud.pl_voice_registry as mod

    monkeypatch.setattr(mod, "REGISTRY_PATH", tmp_path / "_speaker_registry.json")
    speakers = [
        {"speaker_id": "s1", "speaker_name": "Nomedue", "embeddings": {"auto": [0.0] * 256}}
    ]
    dest = save_registry(speakers, path=tmp_path / "reg.json")
    reg = load_registry(dest)
    assert reg["n_speakers"] == 1
    assert reg["speakers"][0]["speaker_name"] == "Nomedue"
    assert reg["index"][0]["n_dims"] == 256


def test_load_registry_missing(tmp_path):
    assert load_registry(tmp_path / "nope.json") == {}

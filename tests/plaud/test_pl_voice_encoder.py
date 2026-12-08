""





import numpy as np
import pytest

from tools.plaud import pl_voice_encoder as enc


def _fake_encoder_factory(vec):
    return lambda wav_path: list(vec)


def test_l2_normalize():
    v = enc.l2_normalize([3.0, 4.0])
    assert abs(float(np.linalg.norm(v)) - 1.0) < 1e-9
    assert abs(v[0] - 0.6) < 1e-9 and abs(v[1] - 0.8) < 1e-9


def test_cosine_identity_and_orthogonal():
    a = [1.0, 0.0, 0.0]
    b = [0.0, 1.0, 0.0]
    assert abs(enc.cosine(a, a) - 1.0) < 1e-9
    assert abs(enc.cosine(a, b)) < 1e-9


def test_embed_file_uses_injected_encoder(monkeypatch, tmp_path):

    monkeypatch.setattr(enc, "to_wav16k", lambda p, **k: "/tmp/fake.wav")
    monkeypatch.setattr("os.remove", lambda p: None)
    v = enc.embed_file("/whatever.opus", encoder=_fake_encoder_factory([3.0, 4.0]))
    assert abs(float(np.linalg.norm(v)) - 1.0) < 1e-9


def test_embed_files_mean_skips_broken_and_normalizes(monkeypatch):
    monkeypatch.setattr(enc, "to_wav16k", lambda p, **k: "/tmp/fake.wav")
    monkeypatch.setattr("os.remove", lambda p: None)
    calls = {"n": 0}

    def flaky_encoder(wav):
        calls["n"] += 1
        if calls["n"] == 2:
            raise enc.VoiceEncoderError("clip corrotta")
        return [1.0, 0.0]

    m = enc.embed_files_mean(["a", "b", "c"], encoder=flaky_encoder)
    assert abs(float(np.linalg.norm(m)) - 1.0) < 1e-9


def test_embed_files_mean_raises_if_all_broken(monkeypatch):
    monkeypatch.setattr(enc, "to_wav16k", lambda p, **k: "/tmp/fake.wav")
    monkeypatch.setattr("os.remove", lambda p: None)

    def always_broken(wav):
        raise enc.VoiceEncoderError("kaputt")

    with pytest.raises(enc.VoiceEncoderError):
        enc.embed_files_mean(["a", "b"], encoder=always_broken)


def test_to_wav16k_missing_file_raises():
    with pytest.raises(enc.AudioNotFoundError):
        enc.to_wav16k("/nonexistent/path/xyz.opus")


def test_constants():
    assert enc.EMBED_DIM == 256
    assert "wespeaker" in enc.EMBED_MODEL.lower()

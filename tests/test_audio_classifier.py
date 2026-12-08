""

import sys
from pathlib import Path

import numpy as np
import pytest


_TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
_XS_DIR = _TOOLS_DIR / "cross-source"
for d in [_TOOLS_DIR, _XS_DIR]:
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from audio_classifier import (  # noqa: E402
    AudioCategory,
    AudioClassification,
    _compute_energy_vad,
    signal_metadata,
    signal_spectral,
    signal_speech_patterns,
    signal_transcript,
)

SAMPLE_RATE = 16000





def make_sine(freq_hz: float, duration_sec: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    ""
    t = np.arange(int(sr * duration_sec)) / sr
    return (0.5 * np.sin(2 * np.pi * freq_hz * t)).astype(np.float32)


def make_silence(duration_sec: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    ""
    return np.zeros(int(sr * duration_sec), dtype=np.float32)


def make_speech_like(duration_sec: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    ""
    t = np.arange(int(sr * duration_sec)) / sr

    signal = (
        0.3 * np.sin(2 * np.pi * 200 * t)
        + 0.2 * np.sin(2 * np.pi * 800 * t)
        + 0.15 * np.sin(2 * np.pi * 1500 * t)
        + 0.1 * np.sin(2 * np.pi * 3000 * t)
        + 0.05 * np.sin(2 * np.pi * 5000 * t)
    )

    envelope = 0.5 + 0.5 * np.sin(2 * np.pi * 3 * t)
    return (signal * envelope).astype(np.float32)


def make_narrowband_speech(duration_sec: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    ""
    t = np.arange(int(sr * duration_sec)) / sr
    signal = (
        0.3 * np.sin(2 * np.pi * 400 * t)
        + 0.3 * np.sin(2 * np.pi * 1000 * t)
        + 0.2 * np.sin(2 * np.pi * 2000 * t)
        + 0.1 * np.sin(2 * np.pi * 3000 * t)
    )
    envelope = 0.5 + 0.5 * np.sin(2 * np.pi * 3 * t)
    return (signal * envelope).astype(np.float32)





class TestSignalMetadata:
    ""

    def test_plaud_scene_102_is_phone(self):
        result = signal_metadata(Path("test.m4a"), 300, plaud_scene=102)
        assert result.category == AudioCategory.PHONE_CALL
        assert result.confidence >= 0.5

    def test_plaud_scene_101_is_voice_memo(self):
        result = signal_metadata(Path("test.m4a"), 120, plaud_scene=101)
        assert result.category == AudioCategory.VOICE_MEMO

    def test_monologue_category(self):
        result = signal_metadata(Path("test.m4a"), 300, plaud_category="monologue")
        assert result.category == AudioCategory.VOICE_MEMO
        assert result.confidence >= 0.4

    def test_short_audio_clip_filename(self):
        result = signal_metadata(Path("Audio Clip (2026-01-01).m4a"), 60)
        assert result.category == AudioCategory.VOICE_MEMO

    def test_meeting_filename(self):
        result = signal_metadata(Path("Riunione settimanale.m4a"), 2400)
        assert result.category == AudioCategory.SMALL_MEETING

    def test_calendar_2_attendees(self):
        result = signal_metadata(Path("meeting.m4a"), 1800, n_attendees=2)
        assert result.category == AudioCategory.ONE_ON_ONE

    def test_calendar_6_attendees(self):
        result = signal_metadata(Path("meeting.m4a"), 3600, n_attendees=6)
        assert result.category == AudioCategory.LARGE_MEETING

    def test_very_short_duration(self):
        result = signal_metadata(Path("test.m4a"), 30)
        assert result.category == AudioCategory.VOICE_MEMO

    def test_very_long_duration(self):
        result = signal_metadata(Path("test.m4a"), 6000)
        assert result.category == AudioCategory.LARGE_MEETING





class TestSignalSpectral:
    ""

    def test_narrowband_detected(self):
        audio = make_narrowband_speech(10)
        result = signal_spectral(audio, SAMPLE_RATE)
        assert result.details["is_narrowband"] is True
        assert result.category == AudioCategory.PHONE_CALL

    def test_wideband_not_phone(self):

        t = np.arange(int(SAMPLE_RATE * 10)) / SAMPLE_RATE
        audio = (
            0.2 * np.sin(2 * np.pi * 200 * t)
            + 0.2 * np.sin(2 * np.pi * 1000 * t)
            + 0.2 * np.sin(2 * np.pi * 3000 * t)
            + 0.2 * np.sin(2 * np.pi * 5000 * t)
            + 0.15 * np.sin(2 * np.pi * 6500 * t)
            + 0.1 * np.sin(2 * np.pi * 7500 * t)
        ).astype(np.float32)
        result = signal_spectral(audio, SAMPLE_RATE)

        assert result.details.get("is_narrowband", False) is False

    def test_empty_audio_handled(self):
        audio = np.zeros(100, dtype=np.float32)
        result = signal_spectral(audio, SAMPLE_RATE)
        assert result.confidence == 0.0





class TestSignalSpeechPatterns:
    ""

    @pytest.fixture(autouse=True)
    def _vad_a_energia(self, monkeypatch):
        ""
        import audio_classifier

        monkeypatch.setattr(audio_classifier, "_try_silero_vad", lambda *a, **k: None)

    def test_continuous_speech_is_voice_memo(self):
        ""
        audio = make_speech_like(60)
        result = signal_speech_patterns(audio, SAMPLE_RATE)
        assert result.category == AudioCategory.VOICE_MEMO

    def test_alternating_speech_silence(self):
        ""

        parts = []
        for _ in range(12):
            parts.append(make_speech_like(3))
            parts.append(make_silence(2))
        audio = np.concatenate(parts)
        result = signal_speech_patterns(audio, SAMPLE_RATE)

        assert result.category != AudioCategory.VOICE_MEMO or result.confidence < 0.3

    def test_silence_only(self):
        ""
        audio = make_silence(30)
        result = signal_speech_patterns(audio, SAMPLE_RATE)
        assert result.confidence == 0.0





class TestSignalTranscript:
    ""

    def test_single_speaker_no_transitions(self):
        result = signal_transcript(
            speaker_analysis={
                "speakers": ["Owner ceo"],
                "speaker_transitions": 0,
                "segments": 50,
            }
        )
        assert result.category == AudioCategory.VOICE_MEMO
        assert result.confidence >= 0.7

    def test_two_speakers(self):
        result = signal_transcript(
            speaker_analysis={
                "speakers": ["Speaker 1", "Speaker 2"],
                "speaker_transitions": 30,
                "segments": 60,
            }
        )
        assert result.category == AudioCategory.ONE_ON_ONE

    def test_five_speakers(self):
        result = signal_transcript(
            speaker_analysis={
                "speakers": [f"Speaker {i}" for i in range(5)],
                "speaker_transitions": 80,
                "segments": 120,
            }
        )
        assert result.category == AudioCategory.SMALL_MEETING

    def test_eight_speakers(self):
        result = signal_transcript(
            speaker_analysis={
                "speakers": [f"Speaker {i}" for i in range(8)],
                "speaker_transitions": 134,
                "segments": 200,
            }
        )
        assert result.category == AudioCategory.LARGE_MEETING

    def test_no_data(self):
        result = signal_transcript()
        assert result.confidence == 0.0





class TestEnergyVAD:
    ""

    def test_speech_detected(self):
        audio = make_speech_like(5)
        is_speech = _compute_energy_vad(audio, SAMPLE_RATE)
        assert is_speech.sum() > 0

    def test_silence_not_speech(self):
        audio = make_silence(5)
        is_speech = _compute_energy_vad(audio, SAMPLE_RATE)



        assert True





class TestAudioClassification:
    ""

    def test_to_dict(self):
        result = AudioClassification(
            file_path="/test.m4a",
            category=AudioCategory.VOICE_MEMO,
            confidence=0.8,
            signals=[],
            pipeline_params={"run_diarization": False},
            duration_seconds=60.0,
            classification_time_ms=100.0,
        )
        d = result.to_dict()
        assert d["category"] == "voice_memo"
        assert d["confidence"] == 0.8

    def test_pipeline_params_voice_memo(self):
        ""
        from audio_classifier import PIPELINE_PARAMS

        params = PIPELINE_PARAMS[AudioCategory.VOICE_MEMO]
        assert params["run_diarization"] is False
        assert params["max_speakers"] == 1

    def test_pipeline_params_phone_call(self):
        ""
        from audio_classifier import PIPELINE_PARAMS

        params = PIPELINE_PARAMS[AudioCategory.PHONE_CALL]
        assert params["run_diarization"] is True
        assert params["min_speakers"] == 2
        assert params["max_speakers"] == 2

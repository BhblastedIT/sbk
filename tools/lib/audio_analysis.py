""
















from __future__ import annotations

import logging
import math
import struct
import subprocess
import tempfile
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

log = logging.getLogger("asr.audio_analysis")



SNR_CLEAN = 25.0
SNR_MODERATE = 15.0
SNR_NOISY = 5.0
MIN_SPEECH_RATIO_FOR_ANALYSIS = 0.05


@dataclass
class AudioAnalysis:
    ""

    duration_s: float
    sample_rate: int
    snr_estimate_db: float
    speech_ratio: float
    silence_ratio: float
    avg_energy_db: float
    peak_energy_db: float
    quality_tier: str
    speech_segments: list[dict] | None = None
    analysis_method: str = "signal"
    error: str | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        if d.get("speech_segments"):

            d["speech_segment_count"] = len(d["speech_segments"])
            del d["speech_segments"]
        return d





def _ensure_wav_16k(audio_path: str, max_duration_s: float = 60.0) -> str | None:
    ""



    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name

    try:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            audio_path,
            "-t",
            str(max_duration_s),
            "-ar",
            "16000",
            "-ac",
            "1",
            "-sample_fmt",
            "s16",
            wav_path,
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=30)
        if result.returncode != 0 or not Path(wav_path).exists():
            Path(wav_path).unlink(missing_ok=True)
            return None
        return wav_path
    except Exception as e:
        log.warning("ffmpeg conversion failed: %s", e)
        Path(wav_path).unlink(missing_ok=True)
        return None





def _read_wav_samples(wav_path: str) -> tuple[list[float], int, float]:
    ""
    with wave.open(wav_path, "rb") as wf:
        n_channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    duration_s = n_frames / sample_rate


    if sample_width == 2:
        fmt = f"<{n_frames * n_channels}h"
        samples_int = struct.unpack(fmt, raw)
        max_val = 32768.0
    elif sample_width == 1:
        fmt = f"<{n_frames * n_channels}B"
        samples_int = struct.unpack(fmt, raw)
        samples_int = [s - 128 for s in samples_int]
        max_val = 128.0
    else:
        raise ValueError(f"Unsupported sample width: {sample_width}")


    if n_channels > 1:
        samples_int = samples_int[::n_channels]

    samples = [s / max_val for s in samples_int]
    return samples, sample_rate, duration_s


def _rms_energy(samples: list[float]) -> float:
    ""
    if not samples:
        return 0.0
    mean_sq = sum(s * s for s in samples) / len(samples)
    return math.sqrt(mean_sq)


def _energy_db(rms: float) -> float:
    ""
    if rms <= 0:
        return -100.0
    return 20 * math.log10(rms)


def _analyze_signal(samples: list[float], sample_rate: int, frame_ms: int = 30) -> dict:
    ""












    frame_size = int(sample_rate * frame_ms / 1000)
    n_frames = len(samples) // frame_size

    if n_frames < 3:
        rms = _rms_energy(samples)
        return {
            "snr_db": 0.0,
            "speech_ratio": 1.0 if rms > 0.01 else 0.0,
            "silence_ratio": 0.0 if rms > 0.01 else 1.0,
            "avg_energy_db": _energy_db(rms),
            "peak_energy_db": _energy_db(rms),
        }


    frame_energies = []
    for i in range(n_frames):
        start = i * frame_size
        end = start + frame_size
        frame = samples[start:end]
        rms = _rms_energy(frame)
        frame_energies.append(rms)


    sorted_energies = sorted(frame_energies)


    noise_count = max(1, n_frames // 5)
    noise_energies = sorted_energies[:noise_count]
    noise_rms = sum(noise_energies) / len(noise_energies) if noise_energies else 0.0


    silence_threshold = 0.005
    speech_threshold = max(noise_rms * 3.0, 0.02)


    speech_frames = 0
    silence_frames = 0
    speech_energy_sum = 0.0
    noise_energy_sum = 0.0
    peak_energy = 0.0

    for energy in frame_energies:
        if energy > speech_threshold:
            speech_frames += 1
            speech_energy_sum += energy * energy
        elif energy < silence_threshold:
            silence_frames += 1
        else:
            noise_energy_sum += energy * energy
        peak_energy = max(peak_energy, energy)

    speech_ratio = speech_frames / n_frames if n_frames > 0 else 0.0
    silence_ratio = silence_frames / n_frames if n_frames > 0 else 0.0


    if speech_frames > 0 and noise_rms > 0:
        speech_power = speech_energy_sum / speech_frames
        noise_power = noise_rms * noise_rms
        if noise_power > 0:
            snr_db = 10 * math.log10(speech_power / noise_power)
        else:
            snr_db = 60.0
    elif speech_frames > 0:
        snr_db = 40.0
    else:
        snr_db = 0.0

    avg_energy = sum(frame_energies) / n_frames if n_frames > 0 else 0.0

    return {
        "snr_db": round(min(snr_db, 60.0), 1),
        "speech_ratio": round(speech_ratio, 3),
        "silence_ratio": round(silence_ratio, 3),
        "avg_energy_db": round(_energy_db(avg_energy), 1),
        "peak_energy_db": round(_energy_db(peak_energy), 1),
    }





def _analyze_with_vad(wav_path: str) -> dict | None:
    ""



    try:
        import torch
        import torchaudio  # noqa: F401 (serve installato: Silero lo usa)
    except ImportError:
        return None

    try:
        model, utils = torch.hub.load(
            repo_or_dir="snakers4/silero-vad",
            model="silero_vad",
            trust_repo=True,
        )
        (get_speech_timestamps, _, read_audio, *_) = utils

        wav = read_audio(wav_path, sampling_rate=16000)
        speech_timestamps = get_speech_timestamps(
            wav, model, sampling_rate=16000, return_seconds=True
        )

        total_duration = len(wav) / 16000
        speech_duration = sum(seg["end"] - seg["start"] for seg in speech_timestamps)
        speech_ratio = speech_duration / total_duration if total_duration > 0 else 0.0

        return {
            "speech_segments": speech_timestamps,
            "speech_ratio": round(speech_ratio, 3),
            "speech_duration_s": round(speech_duration, 1),
            "total_duration_s": round(total_duration, 1),
        }
    except Exception as e:
        log.warning("Silero VAD failed: %s", e)
        return None





def classify_quality_tier(snr_db: float, speech_ratio: float) -> str:
    ""



    if speech_ratio < MIN_SPEECH_RATIO_FOR_ANALYSIS:
        return "very_noisy"

    if snr_db >= SNR_CLEAN:
        return "clean"
    elif snr_db >= SNR_MODERATE:
        return "moderate"
    elif snr_db >= SNR_NOISY:
        return "noisy"
    else:
        return "very_noisy"





def analyze_audio(
    audio_path: str,
    max_analysis_duration_s: float = 60.0,
    use_vad: bool = True,
) -> AudioAnalysis:
    ""













    duration_s = _get_duration(audio_path)


    wav_path = _ensure_wav_16k(audio_path, max_duration_s=max_analysis_duration_s)
    if wav_path is None:
        return AudioAnalysis(
            duration_s=duration_s,
            sample_rate=16000,
            snr_estimate_db=0.0,
            speech_ratio=0.0,
            silence_ratio=1.0,
            avg_energy_db=-100.0,
            peak_energy_db=-100.0,
            quality_tier="very_noisy",
            analysis_method="none",
            error="ffmpeg_conversion_failed",
        )

    try:

        samples, sample_rate, analyzed_duration = _read_wav_samples(wav_path)
        signal_result = _analyze_signal(samples, sample_rate)


        vad_result = None
        speech_segments = None
        if use_vad:
            vad_result = _analyze_with_vad(wav_path)
            if vad_result:

                signal_result["speech_ratio"] = vad_result["speech_ratio"]
                speech_segments = vad_result.get("speech_segments")

        quality_tier = classify_quality_tier(signal_result["snr_db"], signal_result["speech_ratio"])

        return AudioAnalysis(
            duration_s=duration_s,
            sample_rate=sample_rate,
            snr_estimate_db=signal_result["snr_db"],
            speech_ratio=signal_result["speech_ratio"],
            silence_ratio=signal_result["silence_ratio"],
            avg_energy_db=signal_result["avg_energy_db"],
            peak_energy_db=signal_result["peak_energy_db"],
            quality_tier=quality_tier,
            speech_segments=speech_segments,
            analysis_method="vad" if vad_result else "signal",
        )
    except Exception as e:
        log.error("Audio analysis failed for %s: %s", audio_path, e)
        return AudioAnalysis(
            duration_s=duration_s,
            sample_rate=16000,
            snr_estimate_db=0.0,
            speech_ratio=0.0,
            silence_ratio=1.0,
            avg_energy_db=-100.0,
            peak_energy_db=-100.0,
            quality_tier="moderate",
            analysis_method="none",
            error=str(e),
        )
    finally:
        Path(wav_path).unlink(missing_ok=True)


def _get_duration(path: str) -> float:
    ""
    try:
        r = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                path,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return float(r.stdout.strip())
    except Exception:
        return 0.0





def detect_language_whisper(
    audio_path: str,
    whisper_model_path: str,
    whisper_binary: str = "whisper-cli",
) -> str | None:
    ""



    wav_path = _ensure_wav_16k(audio_path, max_duration_s=30.0)
    if wav_path is None:
        return None

    try:
        result = subprocess.run(
            [
                whisper_binary,
                "-m",
                whisper_model_path,
                "-l",
                "auto",
                "-t",
                "2",
                "--no-prints",
                "-d",
                "30000",
                "-f",
                wav_path,
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = result.stdout + result.stderr


        import re

        lang_match = re.search(r"auto-detected language:\s*(\w+)", output, re.IGNORECASE)
        if lang_match:
            lang_name = lang_match.group(1).lower()

            lang_map = {
                "italian": "it",
                "english": "en",
                "spanish": "es",
                "french": "fr",
                "german": "de",
                "portuguese": "pt",
            }
            return lang_map.get(lang_name, lang_name[:2])
        return None
    except Exception as e:
        log.warning("Whisper language detection failed: %s", e)
        return None
    finally:
        Path(wav_path).unlink(missing_ok=True)

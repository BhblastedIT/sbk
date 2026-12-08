""












import sys
from pathlib import Path


_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))


from lib.parallel_transcribe import (
    TranscribeConfig,
    _deduplicate_boundary,
    _deduplicate_segments,
    _get_words,
    _has_repeated_ngrams,
    _seconds_to_ts,
    _ts_to_seconds,
    check_chunk_quality,
    merge_chunk_results,
    plan_chunks,
)




class TestPlanChunks:
    ""

    def test_short_audio_single_chunk(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600, min_chunk_s=30)
        chunks = plan_chunks(500.0, config)
        assert len(chunks) == 1
        assert chunks[0] == (0.0, 500.0)

    def test_short_audio_just_over_threshold(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600, min_chunk_s=30)

        chunks = plan_chunks(620.0, config)
        assert len(chunks) == 1

    def test_two_chunks(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600, min_chunk_s=30, overlap_s=3.0)
        chunks = plan_chunks(1200.0, config)
        assert len(chunks) == 2

        assert chunks[0][0] == 0.0

        assert chunks[1][0] < chunks[0][1]

    def test_six_hour_audio(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600, min_chunk_s=30, overlap_s=3.0)
        chunks = plan_chunks(21600.0, config)
        assert len(chunks) >= 35
        assert len(chunks) <= 37

        assert chunks[0][0] == 0.0
        assert chunks[-1][1] == 21600.0

    def test_chunks_with_silence_gaps(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600, min_chunk_s=30, overlap_s=3.0)

        silence_gaps = [
            {"start": 590.0, "end": 595.0, "duration": 5.0},
            {"start": 1180.0, "end": 1190.0, "duration": 10.0},
        ]
        chunks = plan_chunks(1800.0, config, silence_gaps)

        assert len(chunks) >= 3

        first_split = chunks[0][1] - config.overlap_s
        assert abs(first_split - 592.5) < 5.0

    def test_no_very_short_chunks(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600, min_chunk_s=30, overlap_s=3.0)
        chunks = plan_chunks(7200.0, config)
        for start, end in chunks:
            assert end - start >= config.min_chunk_s

    def test_overlap_between_consecutive_chunks(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600, min_chunk_s=30, overlap_s=3.0)
        chunks = plan_chunks(3600.0, config)
        for i in range(1, len(chunks)):
            overlap = chunks[i - 1][1] - chunks[i][0]

            assert overlap > 0
            assert overlap < 30

    def test_zero_duration_raises_single_chunk(self):
        ""
        config = TranscribeConfig(chunk_duration_s=600)
        chunks = plan_chunks(5.0, config)
        assert len(chunks) == 1





class TestTimestampConversion:
    ""

    def test_ts_to_seconds_zero(self):
        assert _ts_to_seconds("00:00:00.000") == 0.0

    def test_ts_to_seconds_simple(self):
        assert _ts_to_seconds("00:01:30.000") == 90.0

    def test_ts_to_seconds_with_millis(self):
        assert abs(_ts_to_seconds("00:00:05.500") - 5.5) < 0.001

    def test_ts_to_seconds_hours(self):
        assert _ts_to_seconds("02:30:00.000") == 9000.0

    def test_seconds_to_ts_zero(self):
        assert _seconds_to_ts(0.0) == "00:00:00.000"

    def test_seconds_to_ts_simple(self):
        assert _seconds_to_ts(90.0) == "00:01:30.000"

    def test_seconds_to_ts_hours(self):
        assert _seconds_to_ts(9000.0) == "02:30:00.000"

    def test_roundtrip(self):
        ""
        for secs in [0.0, 5.5, 90.0, 3661.123, 21599.999]:
            ts = _seconds_to_ts(secs)
            back = _ts_to_seconds(ts)
            assert abs(back - secs) < 0.002





class TestBoundaryDedup:
    ""

    def test_exact_overlap(self):
        ""
        prev = "we decided to move forward with the investment and we agreed on terms"
        next_text = "agreed on terms and the next step would be signing documents"
        result = _deduplicate_boundary(prev, next_text, window_words=15, similarity_threshold=0.5)

        assert result.startswith("and the next")
        assert "agreed on terms" not in result

    def test_no_overlap(self):
        ""
        prev = "first chunk talking about topic A and related things"
        next_text = "second chunk discussing topic B which is entirely different"
        result = _deduplicate_boundary(prev, next_text, window_words=15, similarity_threshold=0.5)
        assert result == next_text

    def test_short_text_no_dedup(self):
        ""
        result = _deduplicate_boundary("hi", "hello world", window_words=15)
        assert result == "hello world"

    def test_preserves_case_and_punctuation(self):
        ""
        prev = "the meeting will be on monday and we will discuss the plan"
        next_text = "Discuss the Plan. After that we move to Q&A."
        result = _deduplicate_boundary(prev, next_text, window_words=15, similarity_threshold=0.4)

        if result != next_text:
            assert result[0].isupper() or result.startswith("After") or result.startswith(".")

    def test_get_words_strips_punctuation(self):
        ""
        words = _get_words("Hello, World! This is a test.")
        assert words == ["hello", "world", "this", "is", "a", "test"]





class TestSegmentDedup:
    ""

    def test_no_overlapping_segments(self):
        ""
        segments = [
            {"start": 0, "end": 10, "text": "hello"},
            {"start": 10, "end": 20, "text": "world"},
            {"start": 20, "end": 30, "text": "foo"},
        ]
        result = _deduplicate_segments(segments)
        assert len(result) == 3

    def test_overlapping_segments_keeps_longer(self):
        ""
        segments = [
            {"start": 0, "end": 10, "text": "hello world this is great"},
            {"start": 2, "end": 11, "text": "hello world"},
        ]
        result = _deduplicate_segments(segments)
        assert len(result) == 1
        assert result[0]["text"] == "hello world this is great"

    def test_overlapping_replaces_with_longer(self):
        ""
        segments = [
            {"start": 0, "end": 10, "text": "short"},
            {"start": 5, "end": 15, "text": "this is a much longer segment with more content"},
        ]
        result = _deduplicate_segments(segments)
        assert len(result) == 1
        assert "much longer" in result[0]["text"]

    def test_empty_input(self):
        ""
        assert _deduplicate_segments([]) == []





class TestMergeResults:
    ""

    def _make_chunk(self, chunk_id, start, end, text, wc=None):
        return {
            "chunk_id": chunk_id,
            "start_s": start,
            "end_s": end,
            "text": text,
            "segments": [{"start": start, "end": end, "text": text}],
            "word_count": wc or len(text.split()),
            "elapsed_s": 30.0,
            "model_used": "test-model",
            "language_detected": "en",
            "quality_check": "ok",
            "error": None,
        }

    def test_merge_two_chunks(self):
        config = TranscribeConfig()
        results = [
            self._make_chunk(
                0, 0, 600, "the quick brown fox jumped over the lazy dog in the morning"
            ),
            self._make_chunk(
                1,
                597,
                1200,
                "the afternoon was spent working on the parallel transcription pipeline",
            ),
        ]
        merged = merge_chunk_results(results, config)
        assert merged.chunk_count == 2
        assert "quick brown fox" in merged.text
        assert "parallel transcription" in merged.text
        assert merged.word_count > 0

    def test_merge_handles_out_of_order(self):
        ""
        config = TranscribeConfig()
        results = [
            self._make_chunk(2, 1197, 1800, "third chunk"),
            self._make_chunk(0, 0, 600, "first chunk"),
            self._make_chunk(1, 597, 1200, "second chunk"),
        ]
        merged = merge_chunk_results(results, config)
        assert merged.text.index("first") < merged.text.index("second")
        assert merged.text.index("second") < merged.text.index("third")

    def test_merge_skips_failed_chunks(self):
        ""
        config = TranscribeConfig()
        results = [
            self._make_chunk(0, 0, 600, "first chunk"),
            {
                "chunk_id": 1,
                "start_s": 597,
                "end_s": 1200,
                "text": "",
                "segments": [],
                "word_count": 0,
                "elapsed_s": 10,
                "model_used": "test",
                "quality_check": "error",
                "error": "timeout",
            },
            self._make_chunk(2, 1197, 1800, "third chunk"),
        ]
        merged = merge_chunk_results(results, config)
        assert merged.word_count > 0
        assert len(merged.quality_warnings) == 1
        assert (
            "failed" in merged.quality_warnings[0].lower()
            or "timeout" in merged.quality_warnings[0].lower()
        )

    def test_merge_all_failed(self):
        ""
        config = TranscribeConfig()
        results = [
            {
                "chunk_id": 0,
                "start_s": 0,
                "end_s": 600,
                "text": "",
                "segments": [],
                "word_count": 0,
                "elapsed_s": 0,
                "model_used": "",
                "quality_check": "error",
                "error": "crash",
            },
        ]
        merged = merge_chunk_results(results, config)
        assert merged.text == ""
        assert merged.word_count == 0

    def test_merge_language_majority_vote(self):
        ""
        config = TranscribeConfig()
        results = [
            self._make_chunk(0, 0, 600, "testo italiano qui"),
            self._make_chunk(1, 597, 1200, "altro testo italiano"),
            self._make_chunk(2, 1197, 1800, "some english text here"),
        ]
        results[0]["language_detected"] = "it"
        results[1]["language_detected"] = "it"
        results[2]["language_detected"] = "en"
        merged = merge_chunk_results(results, config)
        assert merged.language_detected == "it"





class TestQualityChecks:
    ""

    def test_ok_transcription(self):

        words = [f"word{i}" for i in range(200)]
        text = " ".join(words)
        assert check_chunk_quality(text, 300.0) == "ok"

    def test_empty_output(self):
        assert check_chunk_quality("a", 60.0) == "empty_output"

    def test_low_density(self):
        text = "just five words here total"
        assert check_chunk_quality(text, 120.0) == "low_density"

    def test_hallucination_detection(self):


        phrase = "thank you much"
        text = " ".join([phrase] * 8)
        assert check_chunk_quality(text, 60.0) == "repetition_hallucination"

    def test_short_audio_not_flagged(self):
        ""
        assert check_chunk_quality("ok", 2.0) == "ok"


class TestRepeatedNgrams:
    ""

    def test_no_repetition(self):
        words = ["the", "quick", "brown", "fox", "jumps", "over", "the", "lazy", "dog"]
        assert not _has_repeated_ngrams(words, window=3, threshold=3)

    def test_clear_repetition(self):
        words = ("one two three " * 5).split()
        assert _has_repeated_ngrams(words, window=3, threshold=3)

    def test_short_text_no_detection(self):
        words = ["a", "b", "c"]
        assert not _has_repeated_ngrams(words, window=3, threshold=3)





class TestConfig:
    ""

    def test_default_values(self):
        config = TranscribeConfig()
        assert config.workers == 4
        assert config.gpu_workers == 1
        assert config.chunk_duration_s == 600
        assert config.overlap_s == 3.0

    def test_model_path_expansion(self):
        config = TranscribeConfig(model_path="~/whisper-models/test.bin")
        assert "~" not in config.model_path
        assert config.model_path.startswith("/")

    def test_custom_workers(self):
        config = TranscribeConfig(workers=8, gpu_workers=2)
        assert config.workers == 8
        assert config.gpu_workers == 2





class TestTimeEstimation:
    ""

    def test_estimate_returns_dict(self):
        config = TranscribeConfig()

        from lib.parallel_transcribe import ParallelTranscriber


        original_validate = ParallelTranscriber._validate_config
        ParallelTranscriber._validate_config = lambda self: None
        try:
            t = ParallelTranscriber(config)
            est = t.estimate_time(21600.0)
            assert "audio_duration_s" in est
            assert "parallel_estimate_s" in est
            assert "sequential_estimate_s" in est
            assert "estimated_speedup" in est
            assert est["estimated_speedup"] > 1.0
            assert est["parallel_estimate_s"] < est["sequential_estimate_s"]
        finally:
            ParallelTranscriber._validate_config = original_validate

    def test_estimate_speedup_positive(self):
        config = TranscribeConfig(workers=4, gpu_workers=1)
        from lib.parallel_transcribe import ParallelTranscriber

        original_validate = ParallelTranscriber._validate_config
        ParallelTranscriber._validate_config = lambda self: None
        try:
            t = ParallelTranscriber(config)
            est = t.estimate_time(7200.0)
            assert est["estimated_speedup"] > 1.0
        finally:
            ParallelTranscriber._validate_config = original_validate

""













from pathlib import Path

import pytest

from tools.plaud.pl_voice_embed import (
    AudioNotFoundError,
    DiarizationBackendError,
    DiarizationError,
    DiarSegment,
    RejoinPiece,
    UnionFind,
    _iter_pyannote_annotation,
    build_default_diarizer,
    coalesce_segments,
    diarize_file,
    is_pyannote_available,
    rejoin_pieces,
)






def _fake_dicts(_path):
    return [
        {"start": 0.0, "end": 2.0, "speaker": "SPEAKER_00"},
        {"start": 2.0, "end": 4.0, "speaker": "SPEAKER_01"},
        {"start": 4.0, "end": 6.0, "speaker": "SPEAKER_00"},
    ]


def _fake_tuples(_path):
    return [
        (4.0, 6.0, "A"),
        (0.0, 2.0, "B"),
        (2.0, 4.0, "A"),
    ]


class _FakeDiarizerObject:
    ""

    def __init__(self):
        self.calls = []

    def diarize(self, path, min_speakers=None, max_speakers=None):
        self.calls.append((path, min_speakers, max_speakers))
        return [{"start": 0.0, "end": 1.0, "speaker": "X"}]


@pytest.fixture
def audio_file(tmp_path) -> Path:
    ""

    p = tmp_path / "long_recording.wav"
    p.write_bytes(b"RIFF....fake-audio-bytes")
    return p







def test_diarize_file_with_dict_diarizer(audio_file):
    out = diarize_file(audio_file, diarizer=_fake_dicts)
    assert out == [
        {"start": 0.0, "end": 2.0, "speaker": "SPEAKER_00"},
        {"start": 2.0, "end": 4.0, "speaker": "SPEAKER_01"},
        {"start": 4.0, "end": 6.0, "speaker": "SPEAKER_00"},
    ]


def test_diarize_file_sorts_by_start(audio_file):
    out = diarize_file(audio_file, diarizer=_fake_tuples)
    starts = [s["start"] for s in out]
    assert starts == sorted(starts)
    assert out[0] == {"start": 0.0, "end": 2.0, "speaker": "B"}


def test_diarize_file_accepts_object_with_diarize_and_hints(audio_file):
    obj = _FakeDiarizerObject()
    out = diarize_file(audio_file, diarizer=obj, min_speakers=1, max_speakers=3)
    assert out == [{"start": 0.0, "end": 1.0, "speaker": "X"}]
    assert obj.calls == [(str(audio_file), 1, 3)]


def test_diarize_file_hints_fallback_when_signature_rejects(audio_file):

    def picky(path):
        return [{"start": 0.0, "end": 1.0, "speaker": "S"}]

    out = diarize_file(audio_file, diarizer=picky, min_speakers=2)
    assert out == [{"start": 0.0, "end": 1.0, "speaker": "S"}]


def test_diarize_file_drops_zero_duration_segments(audio_file):
    def with_junk(_path):
        return [
            {"start": 0.0, "end": 0.0, "speaker": "noise"},
            {"start": 5.0, "end": 3.0, "speaker": "reverse"},
            {"start": 1.0, "end": 2.0, "speaker": "real"},
        ]

    out = diarize_file(audio_file, diarizer=with_junk)
    assert out == [{"start": 1.0, "end": 2.0, "speaker": "real"}]


def test_diarize_file_coalesce_gap(audio_file):
    def fragmented(_path):
        return [
            {"start": 0.0, "end": 2.0, "speaker": "A"},
            {"start": 2.1, "end": 4.0, "speaker": "A"},
            {"start": 4.0, "end": 5.0, "speaker": "B"},
        ]

    out = diarize_file(audio_file, diarizer=fragmented, coalesce_gap=0.5)
    assert out == [
        {"start": 0.0, "end": 4.0, "speaker": "A"},
        {"start": 4.0, "end": 5.0, "speaker": "B"},
    ]







def test_diarize_file_missing_audio_raises_clear(tmp_path):
    with pytest.raises(AudioNotFoundError):
        diarize_file(tmp_path / "nope.wav", diarizer=_fake_dicts)


def test_diarize_file_no_backend_degrades_clearly(audio_file, monkeypatch):

    import tools.plaud.pl_voice_embed as mod

    monkeypatch.setattr(mod, "is_pyannote_available", lambda: False)
    with pytest.raises(DiarizationBackendError) as exc:
        diarize_file(audio_file, diarizer=None)
    assert "pyannote" in str(exc.value).lower()


def test_build_default_diarizer_without_pyannote(monkeypatch):
    import tools.plaud.pl_voice_embed as mod

    monkeypatch.setattr(mod, "is_pyannote_available", lambda: False)
    with pytest.raises(DiarizationBackendError):
        build_default_diarizer()


def test_diarize_file_malformed_segment_raises(audio_file):
    def broken(_path):
        return [{"start": 0.0, "speaker": "A"}]

    with pytest.raises(DiarizationError):
        diarize_file(audio_file, diarizer=broken)







def test_diarsegment_from_any_variants():
    assert DiarSegment.from_any((1, 2, "A")) == DiarSegment(1.0, 2.0, "A")
    assert DiarSegment.from_any({"start": 1, "end": 2, "label": "L"}) == DiarSegment(1.0, 2.0, "L")
    seg = DiarSegment(0.0, 1.0, "Z")
    assert DiarSegment.from_any(seg) is seg


def test_diarsegment_from_any_rejects_garbage():
    with pytest.raises(DiarizationError):
        DiarSegment.from_any("not-a-segment")
    with pytest.raises(DiarizationError):
        DiarSegment.from_any((1, 2))







def test_unionfind_basic():
    uf = UnionFind()
    uf.union("a", "b")
    uf.union("b", "c")
    uf.add("d")
    assert uf.find("a") == uf.find("c")
    assert uf.find("a") != uf.find("d")
    groups = uf.groups()
    sizes = sorted(len(g) for g in groups.values())
    assert sizes == [1, 3]


def test_unionfind_idempotent_union():
    uf = UnionFind()
    uf.union("x", "y")
    uf.union("x", "y")
    assert uf.find("x") == uf.find("y")
    assert len(uf.groups()) == 1







def test_rejoin_two_pieces_aligns_via_overlap():




    piece_a = RejoinPiece(
        piece_id="A",
        offset=0.0,
        segments=[
            {"start": 0.0, "end": 9.0, "speaker": "SPEAKER_00"},
            {"start": 9.0, "end": 11.0, "speaker": "SPEAKER_01"},
        ],
    )
    piece_b = RejoinPiece(
        piece_id="B",
        offset=7.0,
        segments=[
            {"start": 0.0, "end": 2.0, "speaker": "SPEAKER_00"},
            {"start": 2.0, "end": 13.0, "speaker": "SPEAKER_01"},
        ],
    )
    out = rejoin_pieces([piece_a, piece_b], min_overlap=0.5, coalesce_gap=0.0)

    speakers = {s["speaker"] for s in out}
    assert len(speakers) == 2

    assert min(s["start"] for s in out) == 0.0
    assert max(s["end"] for s in out) == 20.0

    first = [s for s in out if s["start"] == 0.0][0]
    assert first["speaker"] == "SPEAKER_00"

    last = [s for s in out if s["end"] == 20.0][0]
    assert last["speaker"] == "SPEAKER_01"


def test_rejoin_does_not_merge_distinct_speakers_same_piece():

    piece = RejoinPiece(
        piece_id="A",
        offset=0.0,
        segments=[
            {"start": 0.0, "end": 5.0, "speaker": "S0"},
            {"start": 1.0, "end": 4.0, "speaker": "S1"},
        ],
    )
    out = rejoin_pieces([piece], min_overlap=0.0)
    assert len({s["speaker"] for s in out}) == 2


def test_rejoin_min_overlap_prevents_spurious_merge():

    piece_a = RejoinPiece("A", 0.0, [{"start": 0.0, "end": 10.1, "speaker": "L"}])
    piece_b = RejoinPiece(
        "B",
        10.0,
        [{"start": 0.0, "end": 10.0, "speaker": "M"}],
    )
    out = rejoin_pieces([piece_a, piece_b], min_overlap=0.5)
    assert len({s["speaker"] for s in out}) == 2


def test_rejoin_extra_links_force_merge_by_voice():


    piece_a = RejoinPiece("A", 0.0, [{"start": 0.0, "end": 5.0, "speaker": "SPEAKER_00"}])
    piece_b = RejoinPiece("B", 100.0, [{"start": 0.0, "end": 5.0, "speaker": "SPEAKER_00"}])
    out = rejoin_pieces(
        [piece_a, piece_b],
        min_overlap=0.5,
        extra_links=[(("A", "SPEAKER_00"), ("B", "SPEAKER_00"))],
    )
    assert len({s["speaker"] for s in out}) == 1


def test_rejoin_transitive_alignment_three_pieces():

    a = RejoinPiece("A", 0.0, [{"start": 0.0, "end": 6.0, "speaker": "a0"}])
    b = RejoinPiece("B", 5.0, [{"start": 0.0, "end": 6.0, "speaker": "b0"}])
    c = RejoinPiece("C", 10.0, [{"start": 0.0, "end": 6.0, "speaker": "c0"}])
    out = rejoin_pieces([a, b, c], min_overlap=0.5, coalesce_gap=100.0)
    assert len({s["speaker"] for s in out}) == 1
    assert out[0]["start"] == 0.0
    assert out[-1]["end"] == 16.0


def test_rejoin_empty():
    assert rejoin_pieces([]) == []







def test_coalesce_merges_same_speaker_within_gap():
    segs = [
        DiarSegment(0.0, 2.0, "A"),
        DiarSegment(2.5, 4.0, "A"),
        DiarSegment(4.0, 5.0, "B"),
        DiarSegment(5.0, 6.0, "B"),
    ]
    out = coalesce_segments(segs, max_gap=1.0)
    assert [s.to_dict() for s in out] == [
        {"start": 0.0, "end": 4.0, "speaker": "A"},
        {"start": 4.0, "end": 6.0, "speaker": "B"},
    ]


def test_coalesce_respects_gap_threshold():
    segs = [DiarSegment(0.0, 2.0, "A"), DiarSegment(5.0, 6.0, "A")]
    out = coalesce_segments(segs, max_gap=1.0)
    assert len(out) == 2


def test_coalesce_empty():
    assert coalesce_segments([]) == []







class _FakeSegment:
    def __init__(self, start, end):
        self.start = start
        self.end = end


class _FakeAnnotation:
    ""

    def __init__(self, tracks):
        self._tracks = tracks

    def itertracks(self, yield_label=False):
        for seg, track, label in self._tracks:
            if yield_label:
                yield seg, track, label
            else:  # pragma: no cover
                yield seg, track


def test_iter_pyannote_annotation_adapter():
    ann = _FakeAnnotation(
        [
            (_FakeSegment(0.0, 1.5), "_", "SPEAKER_00"),
            (_FakeSegment(1.5, 3.0), "_", "SPEAKER_01"),
        ]
    )
    out = list(_iter_pyannote_annotation(ann))
    assert out == [
        {"start": 0.0, "end": 1.5, "speaker": "SPEAKER_00"},
        {"start": 1.5, "end": 3.0, "speaker": "SPEAKER_01"},
    ]







def test_is_pyannote_available_returns_bool():
    assert isinstance(is_pyannote_available(), bool)

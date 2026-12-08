""

from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from transcript_merger import (  # noqa: E402
    MergedTranscript,
    NormalizedSegment,
    compute_coverage,
    detect_gaps,
    determine_primary_source,
    fill_gaps,
    merge_transcript,
    resolve_conflicts,
)


def _seg(start, end, speaker="Owner", text="word " * 5, source="attio", quality=0.9):
    return NormalizedSegment(start, end, speaker, text, source, quality)





class TestGapDetection:
    def test_no_gaps_continuous(self):
        segs = [_seg(0, 300), _seg(300, 600), _seg(600, 900)]
        assert detect_gaps(segs, 900) == []

    def test_gap_in_middle(self):
        segs = [_seg(0, 300), _seg(600, 900)]
        gaps = detect_gaps(segs, 900)
        assert len(gaps) == 1
        assert gaps[0] == (300, 600)

    def test_gap_at_end(self):
        segs = [_seg(0, 600)]
        gaps = detect_gaps(segs, 900)
        assert len(gaps) == 1
        assert gaps[0][0] == 600

    def test_gap_at_start(self):
        segs = [_seg(300, 900)]
        gaps = detect_gaps(segs, 900)
        assert len(gaps) == 1
        assert gaps[0][1] == 300

    def test_empty_segments(self):
        gaps = detect_gaps([], 900)
        assert len(gaps) == 1

    def test_small_gaps_ignored(self):
        ""
        segs = [_seg(0, 300), _seg(303, 600)]
        gaps = detect_gaps(segs, 600)
        assert len(gaps) == 0





class TestCoverage:
    def test_full_coverage(self):
        segs = [_seg(0, 900)]
        assert compute_coverage(segs, 900) == 1.0

    def test_half_coverage(self):
        segs = [_seg(0, 450)]
        assert compute_coverage(segs, 900) == 0.5

    def test_zero_duration(self):
        assert compute_coverage([_seg(0, 100)], 0) == 0.0

    def test_empty_segments(self):
        assert compute_coverage([], 900) == 0.0





class TestGapFilling:
    def test_fill_single_gap(self):
        gaps = [(300, 600)]
        backup = [_seg(200, 700, source="tactiq")]
        filled = fill_gaps(gaps, backup)
        assert len(filled) == 1
        assert filled[0].start_s == 300
        assert filled[0].end_s == 600
        assert filled[0].source == "tactiq"

    def test_no_backup_for_gap(self):
        gaps = [(300, 600)]
        backup = [_seg(0, 100, source="tactiq")]
        filled = fill_gaps(gaps, backup)
        assert len(filled) == 0

    def test_multiple_gaps_filled(self):
        gaps = [(100, 200), (400, 500)]
        backup = [_seg(0, 600, source="tactiq")]
        filled = fill_gaps(gaps, backup)
        assert len(filled) == 2

    def test_empty_gaps(self):
        assert fill_gaps([], [_seg(0, 100)]) == []

    def test_empty_backup(self):
        assert fill_gaps([(100, 200)], []) == []





class TestConflictResolution:
    def test_primary_wins_overlap(self):
        primary = [_seg(0, 600, source="attio", quality=0.9)]
        backup = [_seg(0, 600, source="tactiq", quality=0.8)]
        result = resolve_conflicts(primary, backup)

        attio_segs = [s for s in result if s.source == "attio"]
        assert len(attio_segs) == 1

    def test_backup_wins_if_primary_very_low(self):
        primary = [_seg(0, 600, source="attio", quality=0.2)]
        backup = [_seg(0, 600, source="tactiq", quality=0.8)]
        result = resolve_conflicts(primary, backup)
        tactiq_segs = [s for s in result if s.source == "tactiq"]
        assert len(tactiq_segs) == 1

    def test_non_overlapping_kept(self):
        primary = [_seg(0, 300, source="attio")]
        backup = [_seg(300, 600, source="tactiq")]
        result = resolve_conflicts(primary, backup)
        assert len(result) == 2

    def test_empty_primary(self):
        result = resolve_conflicts([], [_seg(0, 600)])
        assert len(result) == 1

    def test_empty_backup(self):
        result = resolve_conflicts([_seg(0, 600)], [])
        assert len(result) == 1





class TestPrimarySource:
    def test_attio_preferred(self):
        sources = {
            "attio": [_seg(0, 600, source="attio")],
            "tactiq": [_seg(0, 600, source="tactiq")],
        }
        assert determine_primary_source(sources) == "attio"

    def test_tactiq_if_no_attio(self):
        sources = {
            "attio": [],
            "tactiq": [_seg(0, 600, source="tactiq")],
        }
        assert determine_primary_source(sources) == "tactiq"

    def test_plaud_last_resort(self):
        sources = {"plaud": [_seg(0, 600, source="plaud")]}
        assert determine_primary_source(sources) == "plaud"





class TestMergeTranscript:
    def test_single_source(self):
        sources = {"attio": [_seg(0, 600, source="attio")]}
        result = merge_transcript(sources, meeting_id="test")
        assert isinstance(result, MergedTranscript)
        assert result.meeting_id == "test"
        assert len(result.segments) == 1
        assert result.metrics.from_primary == 1
        assert result.metrics.from_gap_fill == 0

    def test_gap_filled_from_backup(self):
        ""
        sources = {
            "attio": [_seg(0, 300, source="attio"), _seg(600, 900, source="attio")],
            "tactiq": [_seg(0, 900, source="tactiq")],
        }
        result = merge_transcript(sources, meeting_id="test", meeting_duration_s=900)
        assert result.metrics.gaps_detected >= 1
        assert result.metrics.from_gap_fill >= 1
        assert result.metrics.coverage_after > result.metrics.coverage_before

    def test_empty_sources(self):
        result = merge_transcript({}, meeting_id="empty")
        assert result.segments == []
        assert result.metrics.total_segments == 0

    def test_merged_segments_sorted(self):
        sources = {
            "attio": [_seg(300, 600, source="attio")],
            "tactiq": [_seg(0, 300, source="tactiq")],
        }
        result = merge_transcript(sources, meeting_id="test")
        if len(result.segments) >= 2:
            assert result.segments[0].start_s <= result.segments[1].start_s

    def test_confidence_discount_on_gap_fill(self):
        sources = {
            "attio": [_seg(0, 300, source="attio", quality=0.9)],
            "tactiq": [_seg(300, 600, source="tactiq", quality=0.8)],
        }
        result = merge_transcript(sources, meeting_id="test", meeting_duration_s=600)
        gap_filled = [s for s in result.segments if s.gap_filled]
        primary = [s for s in result.segments if not s.gap_filled]
        if gap_filled and primary:
            assert gap_filled[0].confidence_adjusted < primary[0].confidence_adjusted

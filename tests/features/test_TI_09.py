""

from __future__ import annotations

import json
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from review_queue import (  # noqa: E402
    ReviewItem,
    build_review_queue,
    compute_priority,
    get_pending_reviews,
    load_review_queue,
    mark_reviewed,
    mark_skipped,
    save_review_queue,
)




class TestPriority:
    def test_high_importance_low_quality(self):
        ""
        score = compute_priority(participant_importance=8.0, avg_quality=0.3, total_segments=100)
        assert score > 2.0

    def test_low_importance_high_quality(self):
        ""
        score = compute_priority(participant_importance=1.0, avg_quality=0.9, total_segments=10)
        assert score < 0.5

    def test_perfect_quality_zero_priority(self):
        ""
        score = compute_priority(participant_importance=10.0, avg_quality=1.0, total_segments=100)
        assert score == 0.0

    def test_more_segments_higher_priority(self):
        ""
        short = compute_priority(participant_importance=5.0, avg_quality=0.3, total_segments=10)
        long = compute_priority(participant_importance=5.0, avg_quality=0.3, total_segments=200)
        assert long > short





class TestBuildQueue:
    def test_sorted_by_priority(self):
        items = [
            {
                "meeting_id": "low",
                "participant_importance": 1.0,
                "avg_quality": 0.8,
                "total_segments": 10,
            },
            {
                "meeting_id": "high",
                "participant_importance": 8.0,
                "avg_quality": 0.2,
                "total_segments": 100,
            },
        ]
        queue = build_review_queue(items)
        assert queue[0].meeting_id == "high"

    def test_min_priority_filter(self):
        items = [
            {
                "meeting_id": "low",
                "participant_importance": 0.1,
                "avg_quality": 0.95,
                "total_segments": 5,
            },
        ]
        queue = build_review_queue(items, min_priority=0.5)
        assert len(queue) == 0

    def test_max_items_limit(self):
        items = [
            {"meeting_id": f"m{i}", "total_segments": 50, "avg_quality": 0.3} for i in range(100)
        ]
        queue = build_review_queue(items, max_items=10)
        assert len(queue) <= 10

    def test_empty_input(self):
        assert build_review_queue([]) == []





class TestReviewStatus:
    def test_mark_reviewed(self):
        queue = [ReviewItem(meeting_id="m1"), ReviewItem(meeting_id="m2")]
        assert mark_reviewed(queue, "m1", notes="Looks good")
        assert queue[0].review_status == "reviewed"
        assert queue[0].notes == "Looks good"
        assert queue[0].reviewed_at != ""

    def test_mark_skipped(self):
        queue = [ReviewItem(meeting_id="m1")]
        assert mark_skipped(queue, "m1")
        assert queue[0].review_status == "skipped"

    def test_not_found(self):
        queue = [ReviewItem(meeting_id="m1")]
        assert not mark_reviewed(queue, "nonexistent")

    def test_get_pending(self):
        queue = [
            ReviewItem(meeting_id="m1", review_status="pending"),
            ReviewItem(meeting_id="m2", review_status="reviewed"),
            ReviewItem(meeting_id="m3", review_status="pending"),
        ]
        pending = get_pending_reviews(queue)
        assert len(pending) == 2
        assert all(p.review_status == "pending" for p in pending)





class TestPersistence:
    def test_save_and_load(self, tmp_path):
        queue = [
            ReviewItem(meeting_id="m1", title="Budget", priority_score=5.0),
            ReviewItem(meeting_id="m2", title="Sync", priority_score=2.0, review_status="reviewed"),
        ]
        path = tmp_path / "review-queue.json"
        save_review_queue(queue, path)
        assert path.exists()

        loaded = load_review_queue(path)
        assert len(loaded) == 2
        assert loaded[0].meeting_id == "m1"
        assert loaded[1].review_status == "reviewed"

    def test_load_missing_file(self, tmp_path):
        loaded = load_review_queue(tmp_path / "nonexistent.json")
        assert loaded == []

    def test_save_stats(self, tmp_path):
        queue = [
            ReviewItem(meeting_id="m1", review_status="pending"),
            ReviewItem(meeting_id="m2", review_status="reviewed"),
        ]
        path = tmp_path / "queue.json"
        save_review_queue(queue, path)
        data = json.loads(path.read_text())
        assert data["total"] == 2
        assert data["pending"] == 1
        assert data["reviewed"] == 1

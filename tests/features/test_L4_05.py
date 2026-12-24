""








from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch


_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

_XS_DIR = _TOOLS_DIR / "cross-source"
if str(_XS_DIR) not in sys.path:
    sys.path.insert(0, str(_XS_DIR))


_SCRIPT = _XS_DIR / "l4-05-confidence-recal.py"
_spec = importlib.util.spec_from_file_location("l4_05_confidence_recal", str(_SCRIPT))
recal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(recal)  # type: ignore[union-attr]




def _make_fact(
    attribute: str = "employment.company",
    value: str = "Acme Corp",
    confidence: float = 0.7,
    source_type: str = "email",
    fact_id: str | None = None,
    created_at: str | None = None,
    expired_at: str | None = None,
    record_id: str = "",
) -> dict:
    ""
    return {
        "fact_id": fact_id or f"fact_{attribute}_{source_type}_{value}",
        "attribute": attribute,
        "value": value,
        "confidence": confidence,
        "source": {"source_type": source_type, "record_id": record_id},
        "created_at": created_at or datetime.now(UTC).isoformat(),
        "expired_at": expired_at,
        "superseded_by": None,
    }


def _make_entity(
    entity_id: str = "person_test01",
    name: str = "Test Person",
    facts: list[dict] | None = None,
    version: int = 1,
) -> dict:
    ""
    return {
        "entity_id": entity_id,
        "entity_type": "person",
        "canonical_name": name,
        "facts": facts or [],
        "created_at": datetime.now(UTC).isoformat(),
        "updated_at": datetime.now(UTC).isoformat(),
        "version": version,
    }


def _write_entity(tmp_path: Path, entity: dict) -> Path:
    ""
    fpath = tmp_path / f"{entity['entity_id']}.json"
    fpath.write_text(json.dumps(entity, ensure_ascii=False), encoding="utf-8")
    return fpath







class TestSourceTierMapping:
    def test_tier_1_sources(self):
        for src in ("linkedin", "personio", "docusign"):
            f = _make_fact(source_type=src)
            assert recal.get_tier(f) == 1, f"{src} should be tier 1"

    def test_tier_1_manual_sources(self):
        for src in ("manual_input", "manual_merge"):
            f = _make_fact(source_type=src)
            assert recal.get_tier(f) == 1, f"{src} should be tier 1"

    def test_tier_2_sources(self):
        for src in ("email", "whatsapp", "slack", "attio", "plaud", "calendar", "static_import"):
            f = _make_fact(source_type=src)
            assert recal.get_tier(f) == 2, f"{src} should be tier 2"

    def test_tier_3_sources(self):
        for src in ("tactiq", "notion", "chatgpt", "gdrive", "deep_facts", "relationship_facts"):
            f = _make_fact(source_type=src)
            assert recal.get_tier(f) == 3, f"{src} should be tier 3"

    def test_tier_4_sources(self):
        for src in ("inferred", "unknown", "static"):
            f = _make_fact(source_type=src)
            assert recal.get_tier(f) == 4, f"{src} should be tier 4"

    def test_unknown_source_defaults_to_tier_4(self):
        f = _make_fact(source_type="totally_new_source_xyz")

        assert recal.get_tier(f) == 4

    def test_compound_source_type_preserved(self):
        ""
        f = _make_fact(source_type="deep_facts")
        assert recal.get_source_type(f) == "deep_facts"

    def test_relationship_facts_source_type(self):
        f = _make_fact(source_type="relationship_facts")
        assert recal.get_source_type(f) == "relationship_facts"
        assert recal.get_tier(f) == 3

    def test_source_as_string(self):
        ""
        f = {"source": "email", "confidence": 0.5}
        assert recal.get_source_type(f) == "email"

    def test_missing_source(self):
        f = {"confidence": 0.5}
        assert recal.get_source_type(f) == "unknown"







class TestFactDedup:
    def test_dedup_keeps_highest_confidence(self):
        facts = [
            _make_fact(confidence=0.6, source_type="email"),
            _make_fact(confidence=0.8, source_type="email"),
            _make_fact(confidence=0.5, source_type="email"),
        ]
        result = recal.dedup_facts(facts)
        assert len(result) == 1
        assert result[0]["confidence"] == 0.8

    def test_dedup_keeps_different_sources(self):
        facts = [
            _make_fact(confidence=0.6, source_type="email"),
            _make_fact(confidence=0.7, source_type="slack"),
        ]
        result = recal.dedup_facts(facts)
        assert len(result) == 2

    def test_dedup_keeps_different_attributes(self):
        facts = [
            _make_fact(attribute="employment.company", source_type="email"),
            _make_fact(attribute="relationship.role", source_type="email"),
        ]
        result = recal.dedup_facts(facts)
        assert len(result) == 2

    def test_dedup_normalizes_value(self):
        ""
        facts = [
            _make_fact(value="Acme Corp", confidence=0.6, source_type="email"),
            _make_fact(value="acme  corp", confidence=0.8, source_type="email"),
        ]
        result = recal.dedup_facts(facts)
        assert len(result) == 1

    def test_expired_facts_pass_through(self):
        expired_fact = _make_fact(expired_at="2026-01-01T00:00:00+00:00")
        live_fact = _make_fact(source_type="slack")
        facts = [expired_fact, live_fact]
        result = recal.dedup_facts(facts)

        assert len(result) == 2







class TestFactGrouping:
    def test_groups_by_attr_and_normalized_value(self):
        facts = [
            _make_fact(attribute="employment.company", value="Acme Corp", source_type="email"),
            _make_fact(attribute="employment.company", value="acme corp", source_type="slack"),
            _make_fact(attribute="relationship.role", value="CTO", source_type="email"),
        ]
        groups = recal.group_facts(facts)
        assert len(groups) == 2
        assert ("employment.company", "acme corp") in groups
        assert len(groups[("employment.company", "acme corp")]) == 2

    def test_expired_facts_excluded_from_groups(self):
        facts = [
            _make_fact(expired_at="2026-01-01T00:00:00+00:00"),
            _make_fact(source_type="email"),
        ]
        groups = recal.group_facts(facts)
        total = sum(len(v) for v in groups.values())
        assert total == 1







class TestConfirmationBoost:
    def test_no_boost_single_source(self):
        facts = [_make_fact(confidence=0.5, source_type="email")]
        result = recal.apply_confirmation_boost(facts)
        assert result[0]["confidence"] == 0.5

    def test_boost_two_sources(self):
        facts = [
            _make_fact(confidence=0.5, source_type="email"),
            _make_fact(confidence=0.6, source_type="slack"),
        ]
        result = recal.apply_confirmation_boost(facts)

        assert result[0]["confidence"] == 0.6
        assert result[1]["confidence"] == 0.7

    def test_boost_three_sources(self):
        facts = [
            _make_fact(confidence=0.5, source_type="email"),
            _make_fact(confidence=0.6, source_type="slack"),
            _make_fact(confidence=0.7, source_type="linkedin"),
        ]
        result = recal.apply_confirmation_boost(facts)

        assert result[0]["confidence"] == 0.65
        assert result[1]["confidence"] == 0.75
        assert result[2]["confidence"] == 0.85

    def test_boost_capped_at_095(self):
        facts = [
            _make_fact(confidence=0.9, source_type="email"),
            _make_fact(confidence=0.85, source_type="slack"),
            _make_fact(confidence=0.88, source_type="linkedin"),
        ]
        result = recal.apply_confirmation_boost(facts)

        assert result[0]["confidence"] == 0.95

    def test_boost_capped_at_090_for_two_sources(self):
        facts = [
            _make_fact(confidence=0.85, source_type="email"),
            _make_fact(confidence=0.80, source_type="slack"),
        ]
        result = recal.apply_confirmation_boost(facts)

        assert result[0]["confidence"] == 0.90

    def test_same_source_no_boost(self):
        ""
        facts = [
            _make_fact(confidence=0.5, source_type="email", record_id="r1"),
            _make_fact(confidence=0.6, source_type="email", record_id="r2"),
        ]
        result = recal.apply_confirmation_boost(facts)

        assert result[0]["confidence"] == 0.5

    def test_observations_provenance_counted(self):
        ""
        f = _make_fact(confidence=0.5, source_type="email")
        f["observations"] = [
            {"source_file": "a.parquet", "record_id": "r1", "source_type": "email"},
            {"source_file": "b.parquet", "record_id": "r2", "source_type": "slack"},
            {"source_file": "c.parquet", "record_id": "r3", "source_type": "plaud"},
        ]
        assert recal.count_independent_sources([f]) == 3

    def test_observations_empty_recordid_not_counted(self):
        ""
        f = _make_fact(confidence=0.5, source_type="email")
        f["observations"] = [
            {"source_file": "a.parquet", "record_id": "", "source_type": "email"},
            {"source_file": "b.parquet", "record_id": "", "source_type": "slack"},
        ]
        assert recal.count_independent_sources([f]) == 1

    def test_legacy_facts_fallback_to_source_type(self):
        ""
        facts = [
            _make_fact(confidence=0.5, source_type="email"),
            _make_fact(confidence=0.6, source_type="slack"),
        ]
        assert recal.count_independent_sources(facts) == 2







class TestContradictionDetection:
    def test_contradiction_on_unique_attr(self):
        facts = [
            _make_fact(attribute="employment.company", value="Acme", source_type="email"),
            _make_fact(attribute="employment.company", value="Beta Corp", source_type="linkedin"),
        ]
        updated, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 1
        assert conflicts[0]["attribute"] == "employment.company"

        for f in updated:
            assert f.get("conflict") is True

    def test_no_contradiction_on_non_unique_attr(self):
        ""
        facts = [
            _make_fact(
                attribute="deep.negotiation.anchor_point", value="Point A", source_type="email"
            ),
            _make_fact(
                attribute="deep.negotiation.anchor_point", value="Point B", source_type="slack"
            ),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 0

    def test_no_contradiction_same_value(self):
        facts = [
            _make_fact(attribute="employment.company", value="Acme Corp", source_type="email"),
            _make_fact(attribute="employment.company", value="acme corp", source_type="slack"),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 0

    def test_penalty_applied(self):
        facts = [
            _make_fact(
                attribute="employment.company", value="Acme", confidence=0.8, source_type="email"
            ),
            _make_fact(
                attribute="employment.company", value="Beta", confidence=0.7, source_type="linkedin"
            ),
        ]
        updated, _ = recal.detect_contradictions("p1", "Test", facts)

        confs = sorted([f["confidence"] for f in updated])
        assert confs == [0.5, 0.6]

    def test_penalty_floor_at_01(self):
        facts = [
            _make_fact(
                attribute="employment.company", value="A", confidence=0.15, source_type="email"
            ),
            _make_fact(
                attribute="employment.company", value="B", confidence=0.1, source_type="slack"
            ),
        ]
        updated, _ = recal.detect_contradictions("p1", "Test", facts)
        for f in updated:
            assert f["confidence"] >= 0.1

    def test_expired_facts_not_flagged(self):
        facts = [
            _make_fact(
                attribute="employment.company",
                value="Old Co",
                expired_at="2025-01-01T00:00:00+00:00",
            ),
            _make_fact(attribute="employment.company", value="New Co", source_type="email"),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 0







class TestTierFloorCap:
    def test_tier_1_floor(self):
        facts = [_make_fact(confidence=0.5, source_type="linkedin")]
        result = recal.apply_tier_floor_cap(facts, {})
        assert result[0]["confidence"] == 0.7

    def test_tier_2_floor(self):
        facts = [_make_fact(confidence=0.3, source_type="email")]
        result = recal.apply_tier_floor_cap(facts, {})
        assert result[0]["confidence"] == 0.5

    def test_tier_3_floor(self):
        facts = [_make_fact(confidence=0.1, source_type="tactiq")]
        result = recal.apply_tier_floor_cap(facts, {})
        assert result[0]["confidence"] == 0.3

    def test_tier_4_cap_no_confirmation(self):
        f = _make_fact(confidence=0.8, source_type="inferred", fact_id="f1")
        result = recal.apply_tier_floor_cap([f], {"f1": 1})
        assert result[0]["confidence"] == 0.5

    def test_tier_4_no_cap_with_confirmation(self):
        f = _make_fact(confidence=0.8, source_type="inferred", fact_id="f1")
        result = recal.apply_tier_floor_cap([f], {"f1": 2})
        assert result[0]["confidence"] == 0.8

    def test_tier_1_above_floor_unchanged(self):
        facts = [_make_fact(confidence=0.9, source_type="linkedin")]
        result = recal.apply_tier_floor_cap(facts, {})
        assert result[0]["confidence"] == 0.9

    def test_expired_facts_pass_through(self):
        f = _make_fact(
            confidence=0.2, source_type="linkedin", expired_at="2025-01-01T00:00:00+00:00"
        )
        result = recal.apply_tier_floor_cap([f], {})
        assert result[0]["confidence"] == 0.2







class TestTemporalDecay:
    def test_recent_fact_no_decay(self):
        now = datetime.now(UTC)
        f = _make_fact(confidence=0.8, created_at=now.isoformat())
        result = recal.apply_temporal_decay([f], now=now)
        assert result[0]["confidence"] == 0.8

    def test_old_fact_decays(self):
        now = datetime.now(UTC)
        old_date = (now - timedelta(days=200)).isoformat()
        f = _make_fact(confidence=0.8, created_at=old_date, source_type="email")
        result = recal.apply_temporal_decay([f], now=now)

        assert result[0]["confidence"] == 0.56

    def test_old_fact_with_recent_confirmation_no_decay(self):
        now = datetime.now(UTC)
        old_date = (now - timedelta(days=200)).isoformat()
        recent_date = (now - timedelta(days=10)).isoformat()
        facts = [
            _make_fact(confidence=0.8, created_at=old_date, source_type="email"),
            _make_fact(confidence=0.7, created_at=recent_date, source_type="slack"),
        ]
        result = recal.apply_temporal_decay(facts, now=now)

        assert result[0]["confidence"] == 0.8

    def test_decay_floor_at_01(self):
        now = datetime.now(UTC)
        old_date = (now - timedelta(days=300)).isoformat()
        f = _make_fact(confidence=0.12, created_at=old_date, source_type="email")
        result = recal.apply_temporal_decay([f], now=now)

        assert result[0]["confidence"] == 0.1

    def test_expired_fact_no_decay(self):
        now = datetime.now(UTC)
        old_date = (now - timedelta(days=400)).isoformat()
        f = _make_fact(
            confidence=0.8,
            created_at=old_date,
            expired_at="2025-01-01T00:00:00+00:00",
        )
        result = recal.apply_temporal_decay([f], now=now)
        assert result[0]["confidence"] == 0.8

    def test_confirmation_must_be_different_source(self):
        ""
        now = datetime.now(UTC)
        old_date = (now - timedelta(days=200)).isoformat()
        recent_date = (now - timedelta(days=10)).isoformat()
        facts = [
            _make_fact(confidence=0.8, created_at=old_date, source_type="email"),
            _make_fact(confidence=0.7, created_at=recent_date, source_type="email"),
        ]
        result = recal.apply_temporal_decay(facts, now=now)

        assert result[0]["confidence"] == 0.56







class TestConflictHints:
    def test_hint_possible_job_change(self):
        ""
        now = datetime.now(UTC)
        facts = [
            _make_fact(
                attribute="employment.company",
                value="Acme",
                source_type="email",
                created_at=(now - timedelta(days=250)).isoformat(),
            ),
            _make_fact(
                attribute="employment.company",
                value="Beta Corp",
                source_type="linkedin",
                created_at=now.isoformat(),
            ),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert conflicts[0]["hint"] == "possible_job_change"

    def test_hint_likely_outdated(self):
        ""
        now = datetime.now(UTC)
        facts = [
            _make_fact(
                attribute="employment.company",
                value="Acme",
                source_type="linkedin",
                created_at=now.isoformat(),
            ),
            _make_fact(
                attribute="employment.company",
                value="Beta",
                source_type="inferred",
                created_at=(now - timedelta(days=10)).isoformat(),
            ),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert conflicts[0]["hint"] == "likely_outdated"

    def test_hint_possible_typo(self):
        ""
        now = datetime.now(UTC)
        facts = [
            _make_fact(
                attribute="relationship.title",
                value="Senior Engineer",
                source_type="email",
                created_at=now.isoformat(),
            ),
            _make_fact(
                attribute="relationship.title",
                value="Senior Enginer",
                source_type="slack",
                created_at=now.isoformat(),
            ),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 1
        assert conflicts[0]["hint"] == "possible_typo"

    def test_conflict_log_structure(self):
        facts = [
            _make_fact(attribute="employment.company", value="A", source_type="email"),
            _make_fact(attribute="employment.company", value="B", source_type="slack"),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Nomelqa Cognomelqa", facts)
        c = conflicts[0]
        assert c["entity_id"] == "p1"
        assert c["entity_name"] == "Nomelqa Cognomelqa"
        assert c["attribute"] == "employment.company"
        assert len(c["values"]) == 2
        assert "hint" in c







class TestIncrementalVsFull:
    def test_full_returns_all_paths(self, tmp_path):
        person_dir = tmp_path / "person"
        person_dir.mkdir()
        for i in range(5):
            e = _make_entity(entity_id=f"person_{i:04d}")
            _write_entity(person_dir, e)

        with (
            patch.object(recal, "PERSON_DIR", person_dir),
            patch.object(recal, "LAST_RUN_FILE", tmp_path / ".recal-last-run"),
        ):
            paths = recal.get_entity_paths(full=True)
            assert len(paths) == 5

    def test_incremental_filters_by_mtime(self, tmp_path):
        person_dir = tmp_path / "person"
        person_dir.mkdir()


        for i in range(3):
            e = _make_entity(entity_id=f"person_{i:04d}")
            _write_entity(person_dir, e)


        last_run = tmp_path / ".recal-last-run"
        last_run.write_text(datetime.now(UTC).isoformat())


        import time

        time.sleep(0.05)
        e = _make_entity(entity_id="person_new")
        _write_entity(person_dir, e)

        with (
            patch.object(recal, "PERSON_DIR", person_dir),
            patch.object(recal, "LAST_RUN_FILE", last_run),
        ):
            paths = recal.get_entity_paths(full=False)
            assert len(paths) == 1
            assert paths[0].name == "person_new.json"

    def test_no_last_run_processes_all(self, tmp_path):
        person_dir = tmp_path / "person"
        person_dir.mkdir()
        for i in range(3):
            e = _make_entity(entity_id=f"person_{i:04d}")
            _write_entity(person_dir, e)

        with (
            patch.object(recal, "PERSON_DIR", person_dir),
            patch.object(recal, "LAST_RUN_FILE", tmp_path / "nonexistent"),
        ):
            paths = recal.get_entity_paths(full=False)
            assert len(paths) == 3







class TestCLIParsing:
    def test_default_is_dry_run(self):
        args = recal.parse_args([])
        assert args.dry_run is True
        assert args.apply is False

    def test_apply_flag(self):
        args = recal.parse_args(["--apply"])
        assert args.apply is True

    def test_full_flag(self):
        args = recal.parse_args(["--full"])
        assert args.full is True

    def test_conflicts_only(self):
        args = recal.parse_args(["--conflicts-only"])
        assert args.conflicts_only is True

    def test_verbose(self):
        args = recal.parse_args(["-v"])
        assert args.verbose is True

    def test_combined_flags(self):
        args = recal.parse_args(["--full", "--apply", "-v"])
        assert args.full is True
        assert args.apply is True
        assert args.verbose is True







class TestExpiredFactsSkipped:
    def test_expired_facts_not_deduped_against_live(self):
        ""
        expired = _make_fact(
            value="Old Corp",
            confidence=0.9,
            source_type="email",
            expired_at="2025-06-01T00:00:00+00:00",
        )
        live = _make_fact(value="Old Corp", confidence=0.7, source_type="email")
        result = recal.dedup_facts([expired, live])

        assert len(result) == 2

    def test_expired_facts_not_in_groups(self):
        expired = _make_fact(expired_at="2025-01-01T00:00:00+00:00")
        live = _make_fact(source_type="email")
        groups = recal.group_facts([expired, live])
        total = sum(len(v) for v in groups.values())
        assert total == 1

    def test_recalibrate_entity_preserves_expired(self):
        expired = _make_fact(
            confidence=0.3,
            expired_at="2025-01-01T00:00:00+00:00",
            source_type="inferred",
        )
        live = _make_fact(confidence=0.5, source_type="email")
        entity = _make_entity(facts=[expired, live])

        updated, _, stats = recal.recalibrate_entity(entity, dry_run=True)

        expired_facts = [f for f in updated["facts"] if f.get("expired_at")]
        assert len(expired_facts) == 1
        assert expired_facts[0]["confidence"] == 0.3







class TestRecalibrateEntityIntegration:
    def test_version_incremented(self):
        entity = _make_entity(version=3, facts=[_make_fact()])
        updated, _, _ = recal.recalibrate_entity(entity, dry_run=True)
        assert updated["version"] == 4

    def test_updated_at_refreshed(self):
        old_date = "2025-01-01T00:00:00+00:00"
        entity = _make_entity(facts=[_make_fact()])
        entity["updated_at"] = old_date
        updated, _, _ = recal.recalibrate_entity(entity, dry_run=True)
        assert updated["updated_at"] != old_date

    def test_dedup_counted_in_stats(self):
        facts = [
            _make_fact(confidence=0.6, source_type="email"),
            _make_fact(confidence=0.8, source_type="email"),
            _make_fact(confidence=0.5, source_type="email"),
        ]
        entity = _make_entity(facts=facts)
        _, _, stats = recal.recalibrate_entity(entity, dry_run=True)
        assert stats["deduped"] == 2

    def test_conflicts_only_mode(self):
        facts = [
            _make_fact(attribute="employment.company", value="A", source_type="email"),
            _make_fact(attribute="employment.company", value="B", source_type="slack"),
        ]
        entity = _make_entity(facts=facts)
        _, conflicts, stats = recal.recalibrate_entity(entity, dry_run=True, conflicts_only=True)
        assert len(conflicts) == 1

        assert stats["boosted"] == 0
        assert stats["decayed"] == 0

    def test_full_pipeline_multi_source_boost_and_tier(self):
        ""
        facts = [
            _make_fact(
                attribute="employment.company",
                value="Acme",
                confidence=0.6,
                source_type="linkedin",
            ),
            _make_fact(
                attribute="employment.company",
                value="Acme",
                confidence=0.5,
                source_type="email",
            ),
        ]
        entity = _make_entity(facts=facts)
        updated, _, stats = recal.recalibrate_entity(entity, dry_run=True)

        assert stats["deduped"] == 0



        live_facts = [f for f in updated["facts"] if not f.get("expired_at")]
        confs = sorted([f["confidence"] for f in live_facts])
        assert confs[0] >= 0.5
        assert confs[1] >= 0.7







class TestNormalizeValue:
    def test_lowercase(self):
        assert recal.normalize_value("HELLO") == "hello"

    def test_strip(self):
        assert recal.normalize_value("  hello  ") == "hello"

    def test_collapse_whitespace(self):
        assert recal.normalize_value("hello   world") == "hello world"

    def test_combined(self):
        assert recal.normalize_value("  HELLO   World  ") == "hello world"







class TestConfidenceRounding:
    def test_all_confidences_rounded_to_2_dp(self):
        facts = [
            _make_fact(confidence=0.333333, source_type="email"),
            _make_fact(confidence=0.666666, source_type="slack"),
            _make_fact(confidence=0.123456, source_type="linkedin"),
        ]
        entity = _make_entity(facts=facts)
        updated, _, _ = recal.recalibrate_entity(entity, dry_run=True)
        for f in updated["facts"]:
            if f.get("expired_at"):
                continue
            conf_str = str(f["confidence"])
            if "." in conf_str:
                decimals = len(conf_str.split(".")[1])
                assert decimals <= 2, f"Confidence {f['confidence']} has {decimals} decimal places"







class TestNormalizeCompanyValue:
    def test_strip_parenthetical(self):
        assert recal.normalize_company_value("ExampleCorp (co-founder)") == "examplecorp"

    def test_strip_dash_annotation(self):
        assert recal.normalize_company_value("gamma -- Director level") == "gamma"
        assert recal.normalize_company_value("delta — nota") == "delta"

    def test_strip_company_suffix(self):
        assert recal.normalize_company_value("Aziendlqa Capital") == "aziendlqa"
        assert recal.normalize_company_value("Aziendlqb Ventures") == "aziendlqb"

    def test_abbreviation_expansion(self, monkeypatch):

        monkeypatch.setattr(
            recal,
            "_ABBREVIATION_MAP",
            {"aaa": "azienda alfa uno esempio", "bbb": "azienda beta de esempio"},
        )
        assert recal.normalize_company_value("AAA") == "azienda alfa uno esempio"
        assert recal.normalize_company_value("BBB") == "azienda beta de esempio"

    def test_non_company_label(self):
        assert recal.normalize_company_value("Angel Investor") == ""
        assert recal.normalize_company_value("Freelance") == ""

    def test_basic_normalization(self):
        assert recal.normalize_company_value("  ACME Corp  ") == "acme corp"

    def test_empty_and_none(self):
        assert recal.normalize_company_value("") == ""
        assert recal.normalize_company_value(None) == ""







class TestOwnGroupWhitelist:
    ""


    def test_same_group_no_conflict(self):
        ""
        facts = [
            _make_fact(attribute="employment.company", value="Acme", source_type="email"),
            _make_fact(attribute="employment.company", value="Beta Studio", source_type="slack"),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 0

    def test_group_variants_no_conflict(self):
        ""
        facts = [
            _make_fact(attribute="employment.company", value="Acme", source_type="email"),
            _make_fact(attribute="employment.company", value="Acme Digital", source_type="slack"),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 0

    def test_group_comes_from_own_data(self):
        assert {"acme", "acme digital", "beta studio"} <= recal.OWN_GROUP


class TestCompanyConflictOutsideTheGroup:
    def test_real_conflict_still_detected(self):
        ""
        facts = [
            _make_fact(attribute="employment.company", value="delta", source_type="email"),
            _make_fact(attribute="employment.company", value="Esempio", source_type="slack"),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 1







class TestNullValueHandling:
    def test_none_value_returns_empty(self):
        assert recal.normalize_value(None) == ""

    def test_list_value_returns_empty(self):
        assert recal.normalize_value(["a", "b"]) == ""

    def test_dict_value_returns_empty(self):
        assert recal.normalize_value({"key": "val"}) == ""

    def test_null_source_type_returns_unknown(self):
        f = {"source": {"source_type": None}, "confidence": 0.5}
        assert recal.get_source_type(f) == "unknown"







class TestCLIStepAndLimit:
    def test_step_default_is_all(self):
        args = recal.parse_args([])
        assert args.step == "all"

    def test_step_dedup(self):
        args = recal.parse_args(["--step", "dedup"])
        assert args.step == "dedup"

    def test_step_boost_tier(self):
        args = recal.parse_args(["--step", "boost_tier"])
        assert args.step == "boost_tier"

    def test_step_conflicts(self):
        args = recal.parse_args(["--step", "conflicts"])
        assert args.step == "conflicts"

    def test_limit(self):
        args = recal.parse_args(["--limit", "100"])
        assert args.limit == 100

    def test_limit_default_none(self):
        args = recal.parse_args([])
        assert args.limit is None

    def test_combined_step_and_limit(self):
        args = recal.parse_args(["--step", "dedup", "--limit", "50", "--full"])
        assert args.step == "dedup"
        assert args.limit == 50
        assert args.full is True







class TestSteppedRecalibration:
    def test_dedup_step_only(self):
        facts = [
            _make_fact(confidence=0.6, source_type="email"),
            _make_fact(confidence=0.8, source_type="email"),
        ]
        entity = _make_entity(facts=facts)
        updated, _, stats = recal.recalibrate_entity_stepped(entity, dry_run=True, step="dedup")
        assert stats["deduped"] == 1
        assert stats["boosted"] == 0
        assert stats["tier_adjusted"] == 0

    def test_boost_tier_step_only(self):
        facts = [
            _make_fact(confidence=0.5, source_type="email"),
            _make_fact(confidence=0.5, source_type="slack"),
        ]
        entity = _make_entity(facts=facts)
        updated, _, stats = recal.recalibrate_entity_stepped(
            entity, dry_run=True, step="boost_tier"
        )
        assert stats["deduped"] == 0
        assert stats["boosted"] > 0







class TestCrmCompanyNotUnique:
    def test_crm_company_not_in_unique_attrs(self):
        assert "crm.company" not in recal.UNIQUE_ATTRS

    def test_crm_company_no_conflict(self):
        ""
        facts = [
            _make_fact(attribute="crm.company", value="A", source_type="email"),
            _make_fact(attribute="crm.company", value="B", source_type="slack"),
        ]
        _, conflicts = recal.detect_contradictions("p1", "Test", facts)
        assert len(conflicts) == 0

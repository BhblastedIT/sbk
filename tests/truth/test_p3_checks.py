""





from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
from truth.checks import (
    CheckStatus,
    check_false_success,
    check_freshness,
    check_frozen_snapshot,
    check_product_missing,
    check_sync_state_freshness,
    load_sync_state,
)

AS_OF = datetime(2009, 8, 12, tzinfo=UTC)





def test_freshness_no_date_column_is_broken_never_mtime(tmp_path):
    ""
    df = pd.DataFrame({"person": ["a", "b"], "value": [1, 2]})

    fresh_file = tmp_path / "no-date.parquet"
    df.to_parquet(fresh_file)
    assert fresh_file.exists()

    res = check_freshness(df, target="no-date")
    assert res.status is CheckStatus.BROKEN
    assert "mtime" in res.detail.lower()
    assert res.metrics["columns_present"] == []


def test_freshness_recent_date_is_ok():
    df = pd.DataFrame({"source_date": [AS_OF - timedelta(days=2), AS_OF - timedelta(days=1)]})
    res = check_freshness(df, as_of=AS_OF)
    assert res.status is CheckStatus.OK
    assert res.metrics["age_days"] == 1


def test_freshness_old_date_is_broken():
    df = pd.DataFrame({"source_date": [AS_OF - timedelta(days=200)]})
    res = check_freshness(df, as_of=AS_OF, warn_days=7, broken_days=30)
    assert res.status is CheckStatus.BROKEN


def test_freshness_degraded_between_thresholds():
    df = pd.DataFrame({"source_date": [AS_OF - timedelta(days=15)]})
    res = check_freshness(df, as_of=AS_OF, warn_days=7, broken_days=30)
    assert res.status is CheckStatus.DEGRADED


def test_freshness_clamps_future_dates():
    ""
    df = pd.DataFrame(
        {
            "source_date": [
                AS_OF + timedelta(days=100),
                AS_OF - timedelta(days=3),
            ]
        }
    )
    res = check_freshness(df, as_of=AS_OF, warn_days=7)
    assert res.status is CheckStatus.OK
    assert res.metrics["n_future_clamped"] == 1
    assert res.metrics["age_days"] == 3


def test_freshness_all_future_is_broken():
    df = pd.DataFrame({"source_date": [AS_OF + timedelta(days=100)]})
    res = check_freshness(df, as_of=AS_OF)
    assert res.status is CheckStatus.BROKEN
    assert res.metrics["n_future_clamped"] == 1


def test_freshness_clamps_prefloor_dates():
    df = pd.DataFrame(
        {"source_date": [datetime(1990, 1, 1, tzinfo=UTC), AS_OF - timedelta(days=2)]}
    )
    res = check_freshness(df, as_of=AS_OF)
    assert res.metrics["n_floor_clamped"] == 1
    assert res.status is CheckStatus.OK





def test_false_success_rq03_pattern_is_broken():
    n = 1000
    methods = ["llm_error"] * 993 + ["llm"] * 7
    df = pd.DataFrame({"method": methods, "rq_type": ["acquaintance"] * n})
    res = check_false_success(df, target="rq-03")
    assert res.status is CheckStatus.BROKEN
    assert res.metrics["n_error"] == 993
    assert res.metrics["error_frac"] > 0.9


def test_false_success_clean_is_ok():
    df = pd.DataFrame({"method": ["llm", "personio", "docusign"]})
    res = check_false_success(df)
    assert res.status is CheckStatus.OK


def test_false_success_no_columns_is_unknown():
    df = pd.DataFrame({"person": ["a"], "value": [1]})
    res = check_false_success(df)
    assert res.status is CheckStatus.UNKNOWN


def test_false_success_evidence_exception_detected():
    df = pd.DataFrame(
        {
            "evidence": [
                "Traceback (most recent call last): quota exhausted",
                "colleague at Aziendauno",
            ]
        }
    )
    res = check_false_success(df, broken_frac=0.4)
    assert res.metrics["n_evidence_exception_markers"] == 1
    assert res.status in (CheckStatus.DEGRADED, CheckStatus.BROKEN)


def test_false_success_small_fraction_degraded():
    df = pd.DataFrame({"method": ["llm"] * 99 + ["error"]})
    res = check_false_success(df, broken_frac=0.05)
    assert res.status is CheckStatus.DEGRADED





def test_product_missing_absent_file_is_broken(tmp_path):
    res = check_product_missing(tmp_path / "does-not-exist.parquet")
    assert res.status is CheckStatus.BROKEN
    assert res.metrics["exists"] is False


def test_product_missing_collapse_290_to_1_is_broken():
    res = check_product_missing(target="call-recordings", count=1, previous_count=290)
    assert res.status is CheckStatus.BROKEN
    assert res.metrics["drop_pct"] > 90


def test_product_missing_healthy_count():
    res = check_product_missing(target="x", count=100, previous_count=110)
    assert res.status is CheckStatus.OK


def test_product_missing_empty_is_broken():
    res = check_product_missing(target="x", count=0, min_rows=1)
    assert res.status is CheckStatus.BROKEN


def test_product_missing_reads_parquet_rows(tmp_path):
    df = pd.DataFrame({"a": range(42)})
    p = tmp_path / "prod.parquet"
    df.to_parquet(p)
    res = check_product_missing(p)
    assert res.status is CheckStatus.OK
    assert res.metrics["rows"] == 42





def test_frozen_snapshot_no_date_column_is_broken():
    df = pd.DataFrame({"x": [1, 2]})
    res = check_frozen_snapshot(df, previous_max_date=AS_OF - timedelta(days=10))
    assert res.status is CheckStatus.BROKEN


def test_frozen_snapshot_first_observation_unknown():
    df = pd.DataFrame({"source_date": [AS_OF - timedelta(days=3)]})
    res = check_frozen_snapshot(df, previous_max_date=None, as_of=AS_OF)
    assert res.status is CheckStatus.UNKNOWN


def test_frozen_snapshot_frozen_is_degraded():
    prev = AS_OF - timedelta(days=5)
    df = pd.DataFrame({"source_date": [prev]})
    res = check_frozen_snapshot(df, previous_max_date=prev, as_of=AS_OF)
    assert res.status is CheckStatus.DEGRADED
    assert "congelato" in res.detail or "frozen snapshot" in res.detail


def test_frozen_snapshot_advanced_is_ok():
    prev = AS_OF - timedelta(days=5)
    df = pd.DataFrame({"source_date": [AS_OF - timedelta(days=1)]})
    res = check_frozen_snapshot(df, previous_max_date=prev, as_of=AS_OF)
    assert res.status is CheckStatus.OK





def test_sync_state_per_account_fresh_and_stale():
    state = {
        "email": {
            "account_timestamps": {
                "aziendauno": (AS_OF - timedelta(hours=2)).isoformat(),
                "aziendadue": (AS_OF - timedelta(days=60)).isoformat(),
            },
            "last_check": (AS_OF - timedelta(hours=1)).isoformat(),
        },
        "slack": {"last_check": (AS_OF - timedelta(days=10)).isoformat()},
    }
    results = check_sync_state_freshness(state, as_of=AS_OF, warn_days=1, broken_days=3)
    by_target = {r.target: r.status for r in results}
    assert by_target["email:aziendauno"] is CheckStatus.OK
    assert by_target["email:aziendadue"] is CheckStatus.BROKEN
    assert by_target["sync:email"] is CheckStatus.OK
    assert by_target["sync:slack"] is CheckStatus.BROKEN


def test_load_sync_state_missing_returns_empty(tmp_path):
    assert load_sync_state(tmp_path) == {}


def test_load_sync_state_reads_file(tmp_path):
    import json

    (tmp_path / ".sync-state.json").write_text(json.dumps({"email": {"last_check": "x"}}))
    assert load_sync_state(tmp_path) == {"email": {"last_check": "x"}}


def test_check_result_status_coercion():
    from truth.checks.base import CheckResult

    r = CheckResult(check="x", target="t", status="ok")
    assert r.status is CheckStatus.OK
    with pytest.raises(ValueError):
        CheckResult(check="x", target="t", status="not-a-status")

""













from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import yaml
from contracts.write_guard import (
    Decision,
    WriteGuardAbort,
    check_write,
)


COLUMNS = ["subject", "predicate", "object", "source_type"]


def _write_contract(tmp_path: Path, *, min_rows: int = 100, max_drop_pct: float = 20.0) -> Path:
    ""
    doc = {
        "version": 1,
        "artifacts": {
            "fixture-art": {
                "path": "x/fixture.parquet",
                "tier": 2,
                "domain": "test",
                "inventory_class": "derived",
                "rebuild_class": "rebuildable",
                "schema": {"columns": dict.fromkeys(COLUMNS, "str")},
                "sanity": {
                    "min_rows": min_rows,
                    "max_drop_pct": max_drop_pct,
                    "sentinels": [
                        {"column": "subject", "min_non_null_pct": 90.0},
                        {"column": "predicate", "min_non_null_pct": 50.0},
                    ],
                    "quota": {"min_present": 2},
                },
            }
        },
    }
    p = tmp_path / "artifacts.yaml"
    p.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return p


def _healthy_df(n: int = 300) -> pd.DataFrame:
    return pd.DataFrame({c: [f"{c}-{i}" for i in range(n)] for c in COLUMNS})


def test_healthy_df_passes(tmp_path):
    cpath = _write_contract(tmp_path)
    v = check_write(_healthy_df(), "fixture-art", contract_path=cpath)
    assert v.ok, v.reasons
    assert v.decision == Decision.PASS
    assert v.reasons == []


def test_rq03_high_error_fraction_aborts(tmp_path):
    ""
    cpath = _write_contract(tmp_path)
    n = 300
    df = _healthy_df(n)

    n_err = round(n * 0.95)
    err_col = [None] * n
    for i in range(n_err):
        err_col[i] = "extraction failed at row"
    df["extract_error"] = err_col

    v = check_write(df, "fixture-art", contract_path=cpath)
    assert v.aborted
    assert any("error" in r for r in v.reasons)
    assert v.checks["error_fraction"] > 0.9
    assert "extract_error" in v.checks["error_columns"]


def test_error_sentinel_values_abort(tmp_path):
    ""
    cpath = _write_contract(tmp_path)
    n = 300
    df = _healthy_df(n)

    obj = [f"object-{i}" for i in range(n)]
    for i in range(round(n * 0.9)):
        obj[i] = "__ERROR__"
    df["object"] = obj

    v = check_write(df, "fixture-art", contract_path=cpath)
    assert v.aborted
    assert v.checks["error_fraction"] > 0.05


def test_drop_300_to_1_aborts(tmp_path, monkeypatch):
    ""

    cpath = _write_contract(tmp_path, min_rows=1)
    prev = tmp_path / "previous.parquet"
    _healthy_df(300).to_parquet(prev)
    prev_mtime = prev.stat().st_mtime

    df_now = _healthy_df(1)
    v = check_write(df_now, "fixture-art", previous_path=prev, contract_path=cpath)
    assert v.aborted
    assert any("drop" in r for r in v.reasons)
    assert v.checks["previous_count"] == 300

    assert prev.stat().st_mtime == prev_mtime


def test_min_rows_truncation_aborts(tmp_path):
    cpath = _write_contract(tmp_path, min_rows=100)
    v = check_write(_healthy_df(10), "fixture-art", contract_path=cpath)
    assert v.aborted
    assert any("min_rows" in r for r in v.reasons)


def test_missing_column_aborts(tmp_path):
    cpath = _write_contract(tmp_path)
    df = _healthy_df().drop(columns=["subject"])
    v = check_write(df, "fixture-art", contract_path=cpath)
    assert v.aborted
    assert any("subject" in r for r in v.reasons)


def test_sentinel_quota_aborts(tmp_path):
    ""
    cpath = _write_contract(tmp_path)
    df = _healthy_df()
    df["subject"] = None
    df["predicate"] = None
    v = check_write(df, "fixture-art", contract_path=cpath)
    assert v.aborted
    assert any("sentinels" in r for r in v.reasons)


def test_records_lost_aborts(tmp_path):
    cpath = _write_contract(tmp_path)
    v = check_write(_healthy_df(), "fixture-art", contract_path=cpath, records_lost=3)
    assert v.aborted
    assert any("records_lost" in r for r in v.reasons)


def test_records_lost_zero_ok(tmp_path):
    cpath = _write_contract(tmp_path)
    v = check_write(_healthy_df(), "fixture-art", contract_path=cpath, records_lost=0)
    assert v.ok, v.reasons


def test_dry_run_does_not_bypass_guard(tmp_path):
    ""
    cpath = _write_contract(tmp_path, min_rows=1)
    prev = tmp_path / "previous.parquet"
    _healthy_df(300).to_parquet(prev)
    df_now = _healthy_df(1)

    v = check_write(df_now, "fixture-art", previous_path=prev, contract_path=cpath, dry_run=True)
    assert v.aborted, "dry_run must not bypass the guard"
    assert v.checks["dry_run"] is True


def test_unknown_artifact_aborts_fail_closed(tmp_path):
    cpath = _write_contract(tmp_path)
    v = check_write(_healthy_df(), "does-not-exist", contract_path=cpath)
    assert v.aborted
    assert any("contract" in r for r in v.reasons)


def test_missing_previous_file_skips_drop_check(tmp_path):
    ""
    cpath = _write_contract(tmp_path, min_rows=1)
    missing = tmp_path / "nope.parquet"
    v = check_write(_healthy_df(50), "fixture-art", previous_path=missing, contract_path=cpath)
    assert v.ok, v.reasons
    assert v.checks["previous_count"] is None


def test_raise_if_aborted(tmp_path):
    cpath = _write_contract(tmp_path)
    v = check_write(_healthy_df(1), "fixture-art", contract_path=cpath)
    assert v.aborted
    with pytest.raises(WriteGuardAbort) as exc:
        v.raise_if_aborted()
    assert "fixture-art" in str(exc.value)


def test_does_not_mutate_df(tmp_path):
    cpath = _write_contract(tmp_path)
    df = _healthy_df()
    cols_before = list(df.columns)
    check_write(df, "fixture-art", contract_path=cpath)
    assert list(df.columns) == cols_before

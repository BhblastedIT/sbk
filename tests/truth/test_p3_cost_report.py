""





from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from monitoring import api_ledger
from truth.cost_report import compute_cost_report


@pytest.fixture
def tmp_ledger(tmp_path, monkeypatch):
    ""
    system_dir = tmp_path / "system"
    system_dir.mkdir(parents=True)
    ledger = system_dir / "api-call-ledger.jsonl"
    monkeypatch.setattr(api_ledger, "SYSTEM_DIR", system_dir)
    monkeypatch.setattr(api_ledger, "LEDGER_FILE", ledger)
    monkeypatch.setattr(api_ledger, "_last_rotation_date", None)
    return ledger


def _read(ledger):
    return [json.loads(ln) for ln in ledger.read_text().splitlines() if ln.strip()]





def test_paid_call_logs_cost_equiv_distinct_from_cost(tmp_ledger):
    api_ledger.log_api_call(
        "anthropic", "messages.create", "READ", "test", tokens_in=1_000_000, tokens_out=1_000_000
    )
    e = _read(tmp_ledger)[0]
    assert e["paid"] is True

    assert e["cost_equiv_usd"] == pytest.approx(18.0)
    assert e["cost_usd"] == pytest.approx(18.0)


def test_non_paid_call_has_zero_real_cost(tmp_ledger):
    api_ledger.log_api_call(
        "anthropic", "m", "READ", "test", tokens_in=1_000_000, tokens_out=0, paid=False
    )
    e = _read(tmp_ledger)[0]
    assert e["paid"] is False
    assert e["cost_usd"] == 0.0

    assert e["cost_equiv_usd"] == pytest.approx(3.0)
    assert e["cost_usd"] != e["cost_equiv_usd"]


def test_free_service_no_cost_fields(tmp_ledger):
    api_ledger.log_api_call("slack", "chat.postMessage", "WRITE", "test")
    e = _read(tmp_ledger)[0]
    assert "cost_usd" not in e


def test_log_error_call_records_failure(tmp_ledger):
    api_ledger.log_error_call(
        "anthropic", "messages.create", "rq-03", "quota exhausted 429", tokens_in=500_000
    )
    e = _read(tmp_ledger)[0]
    assert e["status"] == "error"
    assert e["paid"] is True
    assert "quota exhausted" in e["detail"]

    assert e["cost_usd"] == pytest.approx(1.5)


def test_pricing_meta_present():
    assert "anthropic" in api_ledger._PRICING_META
    assert api_ledger._PRICING_META["as_of"] == "2026-08-12"
    assert "anthropic" in api_ledger._PAID_SERVICES





def _write_ledger(path, entries):
    with open(path, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")


def test_cost_report_missing_ledger(tmp_path):
    rep = compute_cost_report(ledger_path=tmp_path / "nope.jsonl")
    assert rep["ledger_exists"] is False
    assert rep["total_calls"] == 0
    assert rep["flags"] == []


def test_cost_report_flags_drift(tmp_path):
    ledger = tmp_path / "l.jsonl"
    now = datetime(2009, 8, 12, 12, 0, tzinfo=UTC)
    ts = now.strftime("%Y-%m-%dT%H:%M:%S")

    _write_ledger(
        ledger,
        [
            {
                "ts": ts,
                "service": "anthropic",
                "status": "ok",
                "paid": True,
                "tokens_in": 1_000_000,
                "tokens_out": 0,
                "cost_equiv_usd": 3.0,
                "cost_usd": 9.0,
            }
        ],
    )
    rep = compute_cost_report(ledger_path=ledger, hours=24, as_of=now)
    drift_flags = [f for f in rep["flags"] if f["type"] == "cost_drift"]
    assert drift_flags and drift_flags[0]["service"] == "anthropic"
    assert rep["total_cost_usd"] == pytest.approx(9.0)
    assert rep["total_cost_equiv_usd"] == pytest.approx(3.0)


def test_cost_report_flags_paid_errors(tmp_path):
    ledger = tmp_path / "l.jsonl"
    now = datetime(2009, 8, 12, 12, 0, tzinfo=UTC)
    ts = now.strftime("%Y-%m-%dT%H:%M:%S")
    _write_ledger(
        ledger,
        [
            {"ts": ts, "service": "anthropic", "status": "error", "paid": True},
            {"ts": ts, "service": "anthropic", "status": "ok", "paid": True},
        ],
    )
    rep = compute_cost_report(ledger_path=ledger, hours=24, as_of=now)
    paid_err = [f for f in rep["flags"] if f["type"] == "paid_errors"]
    assert paid_err and paid_err[0]["paid_errors"] == 1


def test_cost_report_ignores_out_of_window(tmp_path):
    ledger = tmp_path / "l.jsonl"
    now = datetime(2009, 8, 12, 12, 0, tzinfo=UTC)
    old_ts = "2009-08-01T00:00:00"
    _write_ledger(
        ledger,
        [{"ts": old_ts, "service": "anthropic", "status": "error", "paid": True}],
    )
    rep = compute_cost_report(ledger_path=ledger, hours=24, as_of=now)
    assert rep["total_calls"] == 0

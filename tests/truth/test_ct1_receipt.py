""






from __future__ import annotations

from datetime import UTC, datetime

import pytest
from truth.receipt import (
    ADVANCING_OUTCOMES,
    HEALTH_STATUS,
    Mode,
    Outcome,
    Receipt,
    build_health_state_entry,
    read_receipts,
    receipts_path_for,
    write_receipt,
)

import sbk_config


def _receipt(**kw) -> Receipt:
    base = {
        "job_id": "test-job",
        "caller": "pytest",
        "status": Outcome.OK,
        "as_of": datetime(2009, 8, 12, 10, 0, tzinfo=UTC),
    }
    base.update(kw)
    return Receipt(**base)


def test_round_trip_json():
    r = _receipt(records_seen=10, records_written=9, records_lost=1, cost_usd=0.5)
    r2 = Receipt.from_json(r.to_json())
    assert r2.to_dict() == r.to_dict()
    assert r2.status is Outcome.OK
    assert r2.mode is Mode.NORMAL


def test_invalid_outcome_raises():
    with pytest.raises(ValueError):
        _receipt(status="totally_bogus")


def test_invalid_mode_raises():
    with pytest.raises(ValueError):
        _receipt(mode="turbo")


def test_naive_as_of_raises():
    with pytest.raises(ValueError):
        _receipt(as_of=datetime(2009, 8, 12, 10, 0))


def test_cost_and_cost_equiv_never_confused():
    r = _receipt(cost_usd=1.0, cost_equiv_usd=2.0)
    assert r.cost_usd == 1.0
    assert r.cost_equiv_usd == 2.0
    d = r.to_dict()
    assert d["cost_usd"] == 1.0 and d["cost_equiv_usd"] == 2.0

    assert Receipt.from_json(r.to_json()).cost_usd == 1.0
    assert Receipt.from_json(r.to_json()).cost_equiv_usd == 2.0


def test_writer_append_only(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    r1 = _receipt(job_id="a")
    r2 = _receipt(job_id="b")
    p1 = write_receipt(r1)
    p2 = write_receipt(r2)
    assert p1 == p2
    lines = p1.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    got = read_receipts(p1)
    assert [g.job_id for g in got] == ["a", "b"]

    write_receipt(_receipt(job_id="c"))
    assert len(p1.read_text(encoding="utf-8").splitlines()) == 3


def test_writer_uses_explicit_root(tmp_path):
    r = _receipt()
    p = write_receipt(r, root=tmp_path)
    assert str(p).startswith(str(tmp_path))
    assert p.name == "receipts-200908.jsonl"
    assert "system/receipts" in str(p)


def test_receipts_path_monthly():
    p = receipts_path_for("2009-08-12T10:00:00+00:00", root="/tmp/x")
    assert p.name == "receipts-200908.jsonl"


def test_advancing_outcomes():
    assert _receipt(status=Outcome.OK).advances_watermark
    assert _receipt(status=Outcome.EMPTY_CONFIRMED).advances_watermark
    assert not _receipt(status=Outcome.BROKEN).advances_watermark
    assert not _receipt(status=Outcome.REFUSED_PAID).advances_watermark
    assert frozenset({Outcome.OK, Outcome.EMPTY_CONFIRMED}) == ADVANCING_OUTCOMES


def test_health_state_entry_valid():
    e = build_health_state_entry(
        unit="email-aziendauno",
        status="healthy",
        as_of="2009-08-12T10:00:00+00:00",
        receipts_ref="system/receipts/receipts-200908.jsonl",
    )
    assert set(e) == {"unit", "status", "as_of", "receipts_ref"}
    assert e["status"] in HEALTH_STATUS


def test_health_state_entry_invalid_status():
    with pytest.raises(ValueError):
        build_health_state_entry("u", "on-fire", "2009-08-12T10:00:00+00:00", "ref")


def test_health_state_entry_naive_as_of():
    with pytest.raises(ValueError):
        build_health_state_entry("u", "healthy", "2009-08-12T10:00:00", "ref")

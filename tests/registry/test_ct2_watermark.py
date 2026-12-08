""






from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from registry.watermark import (
    WatermarkError,
    advance_watermark,
    load_watermarks,
    read_watermark,
    watermarks_path,
)
from truth.receipt import Outcome, Receipt

import sbk_config


def _receipt(status=Outcome.OK, as_of=None) -> Receipt:
    return Receipt(
        job_id="wm-job",
        caller="pytest",
        status=status,
        as_of=as_of or datetime(2009, 8, 12, 10, 0, tzinfo=UTC),
    )


def test_ok_receipt_advances(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    advanced = advance_watermark("gmail", _receipt(Outcome.OK))
    assert advanced is True
    wm = read_watermark("gmail")
    assert wm is not None
    assert wm["status"] == "ok"
    assert wm["job_id"] == "wm-job"

    assert datetime.fromisoformat(wm["cursor"]).tzinfo is not None


def test_empty_confirmed_advances(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    assert advance_watermark("slack", _receipt(Outcome.EMPTY_CONFIRMED)) is True
    assert read_watermark("slack")["status"] == "empty_confirmed"


def test_red_receipt_does_not_advance(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    for bad in (Outcome.BROKEN, Outcome.DEGRADED, Outcome.REFUSED_PAID, Outcome.SKIPPED_LOCK):
        assert advance_watermark("x", _receipt(bad)) is False

    assert not watermarks_path(tmp_path).exists()
    assert read_watermark("x") is None


def test_naive_cursor_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    naive = datetime(2009, 8, 12, 10, 0)
    with pytest.raises(WatermarkError):
        advance_watermark("gmail", _receipt(Outcome.OK), cursor=naive)


def test_atomic_no_tmp_leftover(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    advance_watermark("gmail", _receipt(Outcome.OK))
    p = watermarks_path(tmp_path)
    assert p.exists()

    leftovers = list(p.parent.glob("*.tmp"))
    assert leftovers == []

    data = load_watermarks(tmp_path)
    assert "gmail" in data


def test_does_not_touch_sync_state(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    advance_watermark("gmail", _receipt(Outcome.OK))

    assert not (tmp_path / ".sync-state.json").exists()
    assert not (tmp_path / "system" / "registry" / ".sync-state.json").exists()


def test_does_not_retreat(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    later = datetime(2009, 8, 12, 12, 0, tzinfo=UTC)
    earlier = datetime(2009, 8, 12, 8, 0, tzinfo=UTC)
    assert advance_watermark("gmail", _receipt(Outcome.OK), cursor=later) is True

    assert advance_watermark("gmail", _receipt(Outcome.OK), cursor=earlier) is False
    assert datetime.fromisoformat(read_watermark("gmail")["cursor"]) == later


def test_monotonic_advance(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    t0 = datetime(2009, 8, 12, 8, 0, tzinfo=UTC)
    advance_watermark("gmail", _receipt(Outcome.OK), cursor=t0)
    t1 = t0 + timedelta(hours=1)
    assert advance_watermark("gmail", _receipt(Outcome.OK), cursor=t1) is True
    assert datetime.fromisoformat(read_watermark("gmail")["cursor"]) == t1

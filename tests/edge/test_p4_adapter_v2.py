""

from __future__ import annotations

import pytest
from edge.adapter_v2 import (
    AdapterSpec,
    AdapterV2,
    CursorKind,
    RemoteInventory,
    RunResultV2,
)
from ingestion.adapters.base import ProbeResult


class _GoodAdapter:
    name = "gmail-official-api"
    type = "official-api"
    priority = 1
    tos = "safe"
    cursor_kind = CursorKind.SYNC_TOKEN.value
    fragile = False
    identity_ref = "oauth-account"

    def auth_probe(self) -> ProbeResult:
        return ProbeResult(ok=True, adapter=self.name)

    def run(self, watermark):  # noqa: ANN001
        return None

    def remote_inventory(self, scope: str) -> RemoteInventory:
        return RemoteInventory(scope=scope, count=10, as_of="2026-08-12T00:00:00+00:00")


class _MissingMethods:
    name = "x"
    type = "official-api"
    priority = 1
    tos = "safe"


def test_good_adapter_satisfies_protocol() -> None:
    assert isinstance(_GoodAdapter(), AdapterV2)


def test_incomplete_adapter_does_not_satisfy_protocol() -> None:
    assert not isinstance(_MissingMethods(), AdapterV2)


def test_remote_inventory_countable() -> None:
    inv = RemoteInventory("all", 5, "2026-08-12T00:00:00+00:00")
    assert inv.countable is True
    unknown = RemoteInventory("all", None, "2026-08-12T00:00:00+00:00")
    assert unknown.countable is False


def test_run_result_healthy_and_advance() -> None:
    r = RunResultV2(ok=True, records_seen=3, records_written=3, outcome="ok")
    assert r.healthy is True
    assert r.may_advance_watermark is True


def test_records_lost_blocks_advance() -> None:
    r = RunResultV2(ok=True, records_seen=290, records_written=1, records_lost=289)
    assert r.healthy is False
    assert r.may_advance_watermark is False


def test_degraded_blocks_advance() -> None:
    r = RunResultV2(ok=True, degraded=True, outcome="degraded")
    assert r.healthy is False
    assert r.may_advance_watermark is False


def test_empty_confirmed_requires_proof() -> None:
    with pytest.raises(ValueError):
        RunResultV2(ok=True, empty_confirmed=True, empty_proof="")


def test_empty_confirmed_with_proof_advances() -> None:
    r = RunResultV2(
        ok=True,
        empty_confirmed=True,
        empty_proof="cursor unchanged",
        outcome="empty_confirmed",
    )
    assert r.may_advance_watermark is True


def test_empty_confirmed_advances_even_if_not_healthy() -> None:

    r = RunResultV2(
        ok=False,
        empty_confirmed=True,
        empty_proof="remote count == local",
    )
    assert r.healthy is False
    assert r.may_advance_watermark is True


def test_negative_counts_rejected() -> None:
    with pytest.raises(ValueError):
        RunResultV2(ok=True, records_seen=-1)


def test_adapter_spec_validation() -> None:
    spec = AdapterSpec(
        name="tactiq",
        type="reverse-eng",
        priority=2,
        tos="safe",
        cursor_kind=CursorKind.WINDOW.value,
        fragile=True,
        identity_ref="tactiq-session",
    )
    spec.validate()


def test_adapter_spec_bad_cursor() -> None:
    spec = AdapterSpec(name="x", type="local", priority=1, tos="safe", cursor_kind="bogus")
    with pytest.raises(ValueError):
        spec.validate()


def test_adapter_spec_bad_priority() -> None:
    spec = AdapterSpec(name="x", type="local", priority=0, tos="safe")
    with pytest.raises(ValueError):
        spec.validate()

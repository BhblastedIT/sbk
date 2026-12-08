""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from edge import errors as E
from ingestion.loud_fail import AuthExpired
from pipeline_decorator import PermanentAPIError


def test_auth_permanent_is_authexpired_and_permanent() -> None:
    err = E.AuthPermanent("401")
    assert isinstance(err, AuthExpired)
    assert isinstance(err, PermanentAPIError)
    assert isinstance(err, E.EdgeError)


def test_auth_permanent_policy() -> None:
    p = E.policy_for(E.AuthPermanent("x"))
    assert p.outcome == E.OUTCOME_BROKEN
    assert p.reaction == E.Reaction.FALLBACK_ADAPTER
    assert p.advances_watermark is False


def test_rate_limited_carries_reset_at() -> None:
    reset = datetime(2026, 8, 1, 12, 0, tzinfo=UTC)
    err = E.RateLimited("429", reset_at=reset)
    assert err.reset_at == reset
    p = E.policy_for(err)
    assert p.outcome == E.OUTCOME_DEGRADED
    assert p.reaction == E.Reaction.RETRY_LATER
    assert p.advances_watermark is False


def test_transient_policy() -> None:
    p = E.policy_for(E.Transient("timeout"))
    assert p.outcome == E.OUTCOME_DEGRADED
    assert p.reaction == E.Reaction.RETRY_LATER
    assert p.advances_watermark is False


def test_remote_empty_requires_proof_and_advances() -> None:
    err = E.RemoteEmpty("nulla di nuovo", proof="cursor unchanged @T")
    assert err.proof
    p = E.policy_for(err)
    assert p.outcome == E.OUTCOME_EMPTY_CONFIRMED
    assert p.reaction == E.Reaction.ACCEPT_EMPTY
    assert p.advances_watermark is True


def test_remote_empty_is_only_advancing_error() -> None:
    advancing = [row for row in E.ERROR_TABLE if row.advances_watermark]
    assert len(advancing) == 1
    assert advancing[0].error is E.RemoteEmpty


def test_broken_policy() -> None:
    p = E.policy_for(E.Broken("schema changed"))
    assert p.outcome == E.OUTCOME_BROKEN
    assert p.reaction == E.Reaction.STOP_AND_ALERT
    assert p.advances_watermark is False


def test_policy_for_accepts_class_or_instance() -> None:
    a = E.policy_for(E.Broken)
    b = E.policy_for(E.Broken("x"))
    assert a.outcome == b.outcome == E.OUTCOME_BROKEN


def test_policy_for_rejects_non_edge_error() -> None:
    with pytest.raises(TypeError):
        E.policy_for(ValueError)  # type: ignore[arg-type]


def test_error_table_covers_all_public_errors() -> None:
    covered = {row.error for row in E.ERROR_TABLE}
    assert covered == {
        E.AuthPermanent,
        E.RateLimited,
        E.Transient,
        E.RemoteEmpty,
        E.Broken,
    }

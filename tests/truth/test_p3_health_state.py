""






from __future__ import annotations

from datetime import UTC, datetime

from truth import health_state as hs
from truth.checks.base import CheckResult, CheckStatus
from truth.receipt import Mode, Outcome, Receipt

AS_OF = datetime(2009, 8, 12, tzinfo=UTC)


def _receipt(job_id, status, as_of=AS_OF, **kw):
    return Receipt(job_id=job_id, caller="test", status=status, mode=Mode.NORMAL, as_of=as_of, **kw)


def test_unit_without_data_is_unknown():
    state = hs.build_health_state(["email-aziendauno"], as_of=AS_OF)
    unit = state["units"][0]
    assert unit["status"] == "unknown"
    assert state["summary"]["unknown"] == 1


def test_ok_receipt_makes_healthy():
    state = hs.build_health_state(
        ["email-aziendauno"],
        receipts_by_unit={"email-aziendauno": [_receipt("email-aziendauno", Outcome.OK)]},
        as_of=AS_OF,
    )
    assert state["units"][0]["status"] == "healthy"
    assert state["units"][0]["last_outcome"] == "ok"


def test_broken_check_overrides_ok_receipt():
    receipts = {"rq-03": [_receipt("rq-03", Outcome.OK)]}
    checks = {
        "rq-03": [
            CheckResult(check="false_success", target="rq-03", status=CheckStatus.BROKEN),
        ]
    }
    state = hs.build_health_state(
        ["rq-03"], receipts_by_unit=receipts, checks_by_unit=checks, as_of=AS_OF
    )
    assert state["units"][0]["status"] == "broken"
    assert state["units"][0]["checks"][0]["check"] == "false_success"


def test_degraded_receipt():
    state = hs.build_health_state(
        ["slack"],
        receipts_by_unit={"slack": [_receipt("slack", Outcome.DEGRADED)]},
        as_of=AS_OF,
    )
    assert state["units"][0]["status"] == "degraded"


def test_skipped_outcome_alone_is_unknown():
    ""
    state = hs.build_health_state(
        ["attio"],
        receipts_by_unit={"attio": [_receipt("attio", Outcome.SKIPPED_LOCK)]},
        as_of=AS_OF,
    )
    assert state["units"][0]["status"] == "unknown"


def test_latest_receipt_wins():
    older = _receipt("x", Outcome.BROKEN, as_of=datetime(2009, 8, 1, tzinfo=UTC))
    newer = _receipt("x", Outcome.OK, as_of=datetime(2009, 8, 12, tzinfo=UTC))
    state = hs.build_health_state(["x"], receipts_by_unit={"x": [older, newer]}, as_of=AS_OF)
    assert state["units"][0]["status"] == "healthy"


def test_known_debt_marked():
    state = hs.build_health_state(
        ["gdrive"], known_debt={"gdrive": "loader assente, deciso"}, as_of=AS_OF
    )
    assert state["known_debt"] == ["gdrive"]
    assert state["units"][0]["known_debt"] is True
    assert state["units"][0]["known_debt_note"] == "loader assente, deciso"


def test_default_units_count():
    state = hs.build_health_state(as_of=AS_OF)
    assert state["n_units"] == len(hs.DEFAULT_UNITS)
    assert len(state["units"]) == len(hs.DEFAULT_UNITS)


def test_write_health_state_atomic_and_history(tmp_path):
    state = hs.build_health_state(["x"], as_of=AS_OF)
    out = hs.write_health_state(state, root=tmp_path)
    assert out == tmp_path / "system" / "health-state.json"
    assert out.exists()


    hs.write_health_state(state, root=tmp_path)
    history = tmp_path / "system" / "health-state-history.jsonl"
    assert history.exists()
    lines = [ln for ln in history.read_text().splitlines() if ln.strip()]
    assert len(lines) == 2


def test_load_receipts_by_unit_from_disk(tmp_path):
    from truth.receipt import write_receipt

    write_receipt(_receipt("email-aziendauno", Outcome.OK), root=tmp_path)
    write_receipt(_receipt("slack", Outcome.BROKEN), root=tmp_path)
    by_unit = hs._load_receipts_by_unit(tmp_path)
    assert set(by_unit.keys()) == {"email-aziendauno", "slack"}
    assert by_unit["slack"][0].status is Outcome.BROKEN

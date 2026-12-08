""





from __future__ import annotations

import pytest
from registry.launch import RunResult, exit_code_for, launch
from registry.schema import JobManifest
from truth.receipt import Outcome, read_receipts, receipts_path_for

import sbk_config


class _SpyRunner:
    ""

    def __init__(self, exit_code=0, **kw):
        self.called = False
        self.env = None
        self.exit_code = exit_code
        self.kw = kw

    def __call__(self, job, *, env, timeout):
        self.called = True
        self.env = env
        return RunResult(exit_code=self.exit_code, **self.kw)


def _job(**over) -> JobManifest:
    base = {
        "job_id": "t-job",
        "cmd": "python3",
        "args": ["tools/dummy.py"],
        "state": "shadow",
        "timeout_s": 60,
    }
    base.update(over)
    return JobManifest(**base)





def test_exit_code_lock_is_75_never_0():
    assert exit_code_for(Outcome.SKIPPED_LOCK) == 75
    assert exit_code_for(Outcome.SKIPPED_LOCK) != 0


def test_exit_code_refused_nonzero():
    for o in (
        Outcome.REFUSED_PAID,
        Outcome.REFUSED_STATE,
        Outcome.REFUSED_PERIMETER,
        Outcome.REFUSED_BUDGET,
    ):
        assert exit_code_for(o) != 0
    assert exit_code_for(Outcome.OK) == 0


def test_unknown_outcome_never_zero():

    assert exit_code_for(Outcome.BROKEN) != 0





def test_off_state_refused_and_not_started(tmp_path):
    runner = _SpyRunner()
    r = launch(_job(state="off"), runner=runner, write=False)
    assert r.status is Outcome.REFUSED_STATE
    assert runner.called is False


def test_paid_without_ok_refused_and_not_started(tmp_path):
    runner = _SpyRunner()
    r = launch(_job(paid=True), runner=runner, paid_ok=False, write=False)
    assert r.status is Outcome.REFUSED_PAID
    assert runner.called is False
    assert exit_code_for(r.status) != 0


def test_paid_with_ok_runs(tmp_path):
    runner = _SpyRunner(exit_code=0)
    r = launch(_job(paid=True), runner=runner, paid_ok=True, write=False)
    assert runner.called is True
    assert r.status is Outcome.OK
    assert r.paid is True


def test_paid_without_budget_refused(tmp_path):
    runner = _SpyRunner()
    r = launch(_job(paid=True), runner=runner, paid_ok=True, budget_ok=False, write=False)
    assert r.status is Outcome.REFUSED_BUDGET
    assert runner.called is False


def test_perimeter_failclosed_when_loader_absent(tmp_path):

    runner = _SpyRunner()
    r = launch(_job(perimeter="anthropic-api"), runner=runner, write=False)
    assert r.status is Outcome.REFUSED_PERIMETER
    assert runner.called is False


def test_perimeter_injected_allow_runs(tmp_path):
    runner = _SpyRunner(exit_code=0)
    r = launch(
        _job(perimeter="anthropic-api"),
        runner=runner,
        perimeter_check=lambda job: True,
        write=False,
    )
    assert runner.called is True
    assert r.status is Outcome.OK


def test_perimeter_injected_deny_refuses(tmp_path):
    runner = _SpyRunner()
    r = launch(_job(perimeter="x"), runner=runner, perimeter_check=lambda job: False, write=False)
    assert r.status is Outcome.REFUSED_PERIMETER
    assert runner.called is False


def test_lock_occupied_skipped_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(sbk_config, "acquire_pid_lock", lambda name: False)
    runner = _SpyRunner()
    r = launch(_job(lock="pipeline-run"), runner=runner, write=False)
    assert r.status is Outcome.SKIPPED_LOCK
    assert runner.called is False
    assert exit_code_for(r.status) == 75


def test_lock_free_runs_and_releases(tmp_path, monkeypatch):
    released = {"n": 0}
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(sbk_config, "acquire_pid_lock", lambda name: True)
    monkeypatch.setattr(
        sbk_config, "release_pid_lock", lambda name: released.__setitem__("n", released["n"] + 1)
    )
    runner = _SpyRunner(exit_code=0)
    r = launch(_job(lock="pipeline-run"), runner=runner, write=False)
    assert r.status is Outcome.OK
    assert released["n"] == 1


def test_nonzero_exit_is_broken(tmp_path):
    runner = _SpyRunner(exit_code=3, stderr="boom")
    r = launch(_job(), runner=runner, write=False)
    assert r.status is Outcome.BROKEN
    assert "boom" in r.detail


def test_empty_confirmed(tmp_path):
    runner = _SpyRunner(exit_code=0, empty_confirmed=True)
    r = launch(_job(), runner=runner, write=False)
    assert r.status is Outcome.EMPTY_CONFIRMED


def test_night_window_skips(tmp_path):
    from datetime import UTC, datetime

    runner = _SpyRunner()
    at_2am = datetime(2009, 8, 12, 2, 0, tzinfo=UTC)
    r = launch(
        _job(night_ok=False),
        runner=runner,
        now=at_2am,
        night_window=(0, 6),
        write=False,
    )
    assert r.status is Outcome.SKIPPED_WINDOW
    assert runner.called is False


def test_night_ok_job_runs_at_night(tmp_path):
    from datetime import UTC, datetime

    runner = _SpyRunner(exit_code=0)
    at_2am = datetime(2009, 8, 12, 2, 0, tzinfo=UTC)
    r = launch(
        _job(night_ok=True),
        runner=runner,
        now=at_2am,
        night_window=(0, 6),
        write=False,
    )
    assert r.status is Outcome.OK


def test_env_strips_anthropic_for_nonpaid(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-should-not-pass")
    runner = _SpyRunner(exit_code=0)
    launch(_job(paid=False), runner=runner, write=False)
    assert not any(k.startswith("ANTHROPIC_") for k in runner.env)





def test_receipt_written_append_only(tmp_path):
    runner = _SpyRunner(exit_code=0)
    r1 = launch(_job(), runner=runner, write=True, root=tmp_path)
    r2 = launch(_job(), runner=_SpyRunner(exit_code=0), write=True, root=tmp_path)
    path = receipts_path_for(r1.as_of, root=tmp_path)
    receipts = read_receipts(path)
    assert len(receipts) == 2
    assert r2.status is Outcome.OK


def test_secret_in_argv_raises(tmp_path):
    from registry.env import SecretInArgvError

    runner = _SpyRunner()
    with pytest.raises(SecretInArgvError):
        launch(
            _job(args=["tools/x.py", "--key=sk-ant-abcdefghij000000"]), runner=runner, write=False
        )

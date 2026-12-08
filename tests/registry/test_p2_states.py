""

from __future__ import annotations

import pytest
from registry.states import (
    StateTransitionError,
    current_state,
    history,
    transition,
)

import sbk_config


def _root(tmp_path, monkeypatch):
    monkeypatch.setattr(sbk_config, "DATA_ROOT", tmp_path)
    return tmp_path


def test_default_state_is_off(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)
    assert current_state("job") == "off"


def test_off_to_shadow_to_canary(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)
    transition("job", "shadow", actor="owner")
    assert current_state("job") == "shadow"
    transition("job", "canary", actor="owner")
    assert current_state("job") == "canary"


def test_illegal_transition_raises(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)

    with pytest.raises(StateTransitionError):
        transition("job", "on", actor="owner")


def test_to_on_requires_signed_force(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)
    transition("job", "shadow", actor="owner")
    transition("job", "canary", actor="owner")

    with pytest.raises(StateTransitionError):
        transition("job", "on", actor="owner")

    bad = tmp_path / "bad.force"
    bad.write_text("job\n", encoding="utf-8")
    with pytest.raises(StateTransitionError):
        transition("job", "on", actor="owner", force_file=bad)

    good = tmp_path / "good.force"
    good.write_text("FORCE-ON job\napproved by owner\n", encoding="utf-8")
    ev = transition("job", "on", actor="owner", force_file=good)
    assert ev["forced"] is True
    assert current_state("job") == "on"


def test_on_pause_resume_requires_force(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)
    good = tmp_path / "f.force"
    good.write_text("FORCE-ON job", encoding="utf-8")
    transition("job", "shadow", actor="a")
    transition("job", "canary", actor="a")
    transition("job", "on", actor="a", force_file=good)
    transition("job", "paused", actor="a")
    assert current_state("job") == "paused"

    with pytest.raises(StateTransitionError):
        transition("job", "on", actor="a")
    transition("job", "on", actor="a", force_file=good)
    assert current_state("job") == "on"


def test_log_is_append_only(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)
    transition("job", "shadow", actor="a")
    transition("job", "off", actor="a")
    transition("job", "shadow", actor="a")
    h = history("job")
    assert len(h) == 3
    assert [e["to_state"] for e in h] == ["shadow", "off", "shadow"]


def test_deprecated_is_terminal(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)
    transition("job", "deprecated", actor="a")
    with pytest.raises(StateTransitionError):
        transition("job", "shadow", actor="a")


def test_separate_jobs_isolated(tmp_path, monkeypatch):
    _root(tmp_path, monkeypatch)
    transition("a", "shadow", actor="x")
    assert current_state("b") == "off"

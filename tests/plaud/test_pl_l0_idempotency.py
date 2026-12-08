""








import importlib.util
from pathlib import Path

import pytest

_MODULE_PATH = Path(__file__).resolve().parents[2] / "tools" / "plaud" / "pl-l0-download.py"


@pytest.fixture(scope="module")
def dl():
    spec = importlib.util.spec_from_file_location("pl_l0_download", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module





def test_version_key_prefers_version_ms(dl):
    assert dl._remote_version_key({"version_ms": 5, "edit_time": 9}) == ("version_ms", 5)


def test_version_key_falls_back_to_edit_time(dl):
    assert dl._remote_version_key({"version_ms": None, "edit_time": 100}) == ("edit_time", 100)


def test_version_key_none_when_no_signal(dl):

    assert dl._remote_version_key({}) is None





def test_never_seen_file_is_downloaded(dl):

    assert dl._needs_download("f1", ("version_ms", 5), {}, file_exists=False, force_ids=set()) == (
        True,
        "new",
    )


def test_same_version_is_skipped(dl):

    ledger = {"f1": {"version_ms": 5}}
    assert dl._needs_download(
        "f1", ("version_ms", 5), ledger, file_exists=True, force_ids=set()
    ) == (
        False,
        "unchanged",
    )


def test_newer_version_is_redownloaded(dl):

    ledger = {"f1": {"version_ms": 5}}
    assert dl._needs_download(
        "f1", ("version_ms", 6), ledger, file_exists=True, force_ids=set()
    ) == (
        True,
        "version_newer",
    )


def test_edit_time_newer_is_redownloaded(dl):

    ledger = {"f1": {"edit_time": 100}}
    assert dl._needs_download(
        "f1", ("edit_time", 250), ledger, file_exists=True, force_ids=set()
    ) == (
        True,
        "version_newer",
    )


def test_forced_redownload_overrides_everything(dl):

    ledger = {"f1": {"version_ms": 5}}
    assert dl._needs_download(
        "f1", ("version_ms", 5), ledger, file_exists=True, force_ids={"f1"}
    ) == (
        True,
        "forced",
    )


def test_legacy_mode_skips_existing_without_version(dl):

    assert dl._needs_download("f1", None, {}, file_exists=True, force_ids=set()) == (
        False,
        "legacy_exists",
    )


def test_existing_file_unknown_to_ledger_backfills_not_downloads(dl):


    decision, reason = dl._needs_download(
        "f1", ("version_ms", 5), {}, file_exists=True, force_ids=set()
    )
    assert decision is False
    assert reason.startswith("backfill")


def test_ledger_record_captures_all_signals(dl):
    rec = dl._ledger_record({"version_ms": 5, "edit_time": 100, "version": 3}, "2026-01-01_meeting")
    assert rec["version_ms"] == 5
    assert rec["edit_time"] == 100
    assert rec["out_name"] == "2026-01-01_meeting"

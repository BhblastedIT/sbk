"""Attachment download survives one bad attachment, and refused credentials still stop the run.

Two behaviors for the new dependency lock. httplib2 0.32 raises DecodeRatioError/DecodeLimitError (from Exception,
not OSError) on an over-inflated compressed response, so one such attachment must be recorded as an error without
taking down the whole mailbox run. Refused credentials (RefreshError) must still propagate and stop the run at once,
instead of asking for the token once per attachment. No Gmail: the service is faked.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _attachment(filename, size, att="att"):
    return {"filename": filename, "mime_type": "", "size": size, "attachment_id": att}


class DecodeRatioError(Exception):
    """Fake, named like httplib2 0.32's (`httplib2/decode.py`): it derives from Exception, not OSError."""


#: the real error where httplib2 has it (0.32+); with 0.31 only the fake is present
_DECOMPRESSION_ERRORS = [DecodeRatioError]
try:
    from httplib2.decode import DecodeLimitError as _RealDecodeLimit
    from httplib2.decode import DecodeRatioError as _RealDecodeRatio

    _DECOMPRESSION_ERRORS += [_RealDecodeRatio, _RealDecodeLimit]
except ImportError:
    pass


class _GmailThatStops:
    """Attachments by id, like `attachments().get(...).execute()`; one raises an error that is not about the network."""

    def __init__(self, error: type[Exception], broken: str):
        self.error, self.broken = error, broken

    def users(self):
        return self

    def messages(self):
        return self

    def attachments(self):
        return self

    def get(self, userId, messageId, id):  # noqa: A002, N803 - the Gmail API names
        self._id = id
        return self

    def execute(self):
        if self._id == self.broken:
            raise self.error("Amplification ratio 2048.0 (20971520/10240) exceeds limit 100")
        return {"data": base64.urlsafe_b64encode(b"%PDF fake " + self._id.encode()).decode()}


@pytest.mark.parametrize(
    "error", _DECOMPRESSION_ERRORS, ids=lambda c: f"{c.__module__}.{c.__name__}"
)
def test_one_attachment_that_will_not_decompress_is_an_error_and_the_run_goes_on(
    tmp_path, monkeypatch, error
):
    """httplib2 0.32 stops an over-inflated compressed response with an error that is not OSError: before, it left
    the thread and stopped the mailbox run, at every execution on the same attachment."""
    l0 = _load("em_l0_allegati_decompression", "tools/email/em-l0-allegati.py")
    folder = tmp_path / "emails" / "fakebox"
    folder.mkdir(parents=True)
    pd.DataFrame(
        [
            {"id": f"d{i}", "date": pd.Timestamp("2026-03-01", tz="UTC"),
             "attachments_json": json.dumps([_attachment(f"table{i}.csv", 1000 + i, att=f"a{i}")])}
            for i in range(3)
        ]
    ).to_parquet(folder / "messages.parquet")  # fmt: skip
    monkeypatch.setattr(l0, "_service", lambda label: _GmailThatStops(error, broken="a1"))
    counts = l0.download_mailbox("fakebox", "owner@example.com", folder, dry_run=False)
    index = pd.read_parquet(folder / "allegati" / "indice.parquet").set_index("msg_id")
    assert index.loc["d1", "stato"] == "errore"
    assert index.loc["d1", "motivo"] == error.__name__
    assert set(index.loc[["d0", "d2"], "stato"]) == {"scaricato"}, "the others download"
    assert Path(index.loc["d2", "percorso"]).read_bytes() == b"%PDF fake a2"
    assert counts["errori"] == 1
    to_do, _ = l0.plan_mailbox(folder)
    assert [r["msg_id"] for r in to_do] == ["d1"], "an error is retried next run, like the others"


def test_refused_credentials_stop_the_run_and_are_not_asked_once_per_attachment(
    tmp_path, monkeypatch
):
    """Refused credentials are not one attachment's error: google-auth renews them inside `execute()` and, if the
    renewal is refused, raises RefreshError. The run stops at sight, instead of asking for the token once per
    attachment and closing each one with an "errore" row."""
    from google.auth.exceptions import RefreshError

    l0 = _load("em_l0_allegati_credentials", "tools/email/em-l0-allegati.py")
    folder = tmp_path / "emails" / "fakebox"
    folder.mkdir(parents=True)
    how_many = 20
    pd.DataFrame(
        [
            {"id": f"c{i}", "date": pd.Timestamp("2026-03-01", tz="UTC"),
             "attachments_json": json.dumps([_attachment(f"table{i}.csv", 1000 + i, att=f"a{i}")])}
            for i in range(how_many)
        ]
    ).to_parquet(folder / "messages.parquet")  # fmt: skip
    calls = []

    class _RefusedCredentials(_GmailThatStops):
        def execute(self):
            calls.append(self._id)
            raise RefreshError("invalid_grant: Token has been expired or revoked.")

    monkeypatch.setattr(l0, "WORKERS", 1)
    monkeypatch.setattr(l0, "_service", lambda label: _RefusedCredentials(RefreshError, ""))
    with pytest.raises(RefreshError):
        l0.download_mailbox("fakebox", "owner@example.com", folder, dry_run=False)
    assert (
        0 < len(calls) <= l0.WORKERS * 4 < how_many
    ), f"execute called {len(calls)} times over {how_many} attachments: only those already in flight"

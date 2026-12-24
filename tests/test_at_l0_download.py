""






from __future__ import annotations

import importlib.util
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "at_l0_download",
    Path(__file__).resolve().parents[1] / "tools" / "attio" / "at-l0-download.py",
)
at = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(at)


@pytest.fixture
def tmp_dirs(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr(at, "ATTIO_DIR", tmp_path)
    monkeypatch.setattr(at, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    return tmp_path


class FakeClient:
    ""

    def __init__(self, recordings_by_meeting, transcripts=None, latency=0.0):
        self.recordings_by_meeting = recordings_by_meeting
        self.transcripts = transcripts or {}
        self.latency = latency
        self.calls = 0

    def get_call_recordings(self, mtg_id):
        self.calls += 1
        if self.latency:
            time.sleep(self.latency)
        return self.recordings_by_meeting.get(mtg_id, [])

    def get_transcript(self, mtg_id, rec_id):
        return self.transcripts.get((mtg_id, rec_id))

    def get_call_recording(self, mtg_id, rec_id):
        ""

        t = self.transcripts.get((mtg_id, rec_id))
        return None if t is None else {"transcript": t}


def _meetings(n):
    return [{"id": {"meeting_id": f"m{i}"}, "title": f"Meeting {i}"} for i in range(n)]


def test_collects_all_recordings_and_writes_transcripts(tmp_dirs):
    meetings = _meetings(5)
    recordings = {f"m{i}": [{"id": {"call_recording_id": f"r{i}"}}] for i in range(5)}
    transcripts = {
        (f"m{i}", f"r{i}"): {
            "transcript": [
                {"speaker": {"name": "Owner"}, "speech": f"hello {i}", "start_time": 0, "end_time": 1}
            ]
        }
        for i in range(5)
    }
    client = FakeClient(recordings, transcripts)

    at.export_transcripts(client, meetings, skip_existing=True, workers=4)


    written = sorted((tmp_dirs / "transcripts").glob("*.json"))
    assert len(written) == 5
    import json

    sample = json.loads((tmp_dirs / "transcripts" / "m2.json").read_text())
    assert sample["segments"][0]["speaker"] == "Owner"
    assert sample["segments"][0]["text"] == "hello 2"

    import pandas as pd

    df = pd.read_parquet(tmp_dirs / "call-recordings.parquet")
    assert len(df) == 5
    assert client.calls == 5


def _seg(testo):
    return {
        "transcript": [
            {"speaker": {"name": "Owner"}, "speech": testo, "start_time": 0, "end_time": 1}
        ]
    }


def test_file_completo_non_si_riscarica_ma_il_meeting_si_scansiona(tmp_dirs):
    ""

    import json

    meetings = _meetings(3)
    (tmp_dirs / "transcripts").mkdir(parents=True)
    (tmp_dirs / "transcripts" / "m1.json").write_text(
        json.dumps({"recording_id": "r1", "segments": [{"text": "x"}]})
    )
    client = FakeClient(
        {"m1": [{"id": {"call_recording_id": "r1"}}]}, {("m1", "r1"): _seg("nuovo")}
    )
    scaricati = []
    orig = client.get_call_recording
    client.get_call_recording = lambda m, r: scaricati.append((m, r)) or orig(m, r)

    at.export_transcripts(client, meetings, workers=2)

    assert client.calls == 3
    assert scaricati == []


def test_due_recording_nello_stesso_meeting_due_file(tmp_dirs):
    import json

    client = FakeClient(
        {"m0": [{"id": {"call_recording_id": "rA"}}, {"id": {"call_recording_id": "rB"}}]},
        {("m0", "rA"): _seg("prima"), ("m0", "rB"): _seg("seconda")},
    )
    at.export_transcripts(client, _meetings(1), workers=1)

    files = sorted(p.name for p in (tmp_dirs / "transcripts").glob("*.json"))
    assert files == ["m0.json", "m0__rB.json"] or files == ["m0.json", "m0__rA.json"]
    testi = {
        json.loads(p.read_text())["segments"][0]["text"]
        for p in (tmp_dirs / "transcripts").glob("*.json")
    }
    assert testi == {"prima", "seconda"}


def test_inventario_cumulativo_e_stati(tmp_dirs):
    import pandas as pd

    client = FakeClient(
        {"m0": [{"id": {"call_recording_id": "r0"}, "status": "completed", "web_url": "u"}]},
        {("m0", "r0"): {"transcript": []}},
    )
    at.export_transcripts(client, _meetings(1), workers=1)
    client2 = FakeClient({"m1": [{"id": {"call_recording_id": "r1"}}]}, {("m1", "r1"): _seg("ok")})
    at.export_transcripts(client2, [_meetings(2)[1]], workers=1)

    df = pd.read_parquet(tmp_dirs / "call-recordings.parquet").set_index("recording_id")
    assert set(df.index) == {"r0", "r1"}, "the inventory does not lose the recordings of the previous run"
    assert df.loc["r0", "transcript_status"] == "empty_in_attio"
    assert df.loc["r0", "web_url"] == "u"
    assert df.loc["r1", "transcript_status"] == "complete"


def test_stub_di_recording_sparita_si_marca(tmp_dirs):
    import json

    (tmp_dirs / "transcripts").mkdir(parents=True)
    stub = tmp_dirs / "transcripts" / "m0.json"
    stub.write_text(json.dumps({"meeting_id": "m0", "recording_id": "rX", "segments": []}))
    at.export_transcripts(FakeClient({"m0": []}), _meetings(1), workers=1)
    assert json.loads(stub.read_text())["_status"] == "recording_gone"


def test_un_meeting_che_fallisce_non_ferma_gli_altri(tmp_dirs):
    class Rotto(FakeClient):
        def get_call_recordings(self, mtg_id):
            if mtg_id == "m1":
                raise RuntimeError("502")
            return super().get_call_recordings(mtg_id)

    client = Rotto({"m0": [{"id": {"call_recording_id": "r0"}}]}, {("m0", "r0"): _seg("ok")})
    with pytest.raises(RuntimeError, match="non scansionati"):
        at.export_transcripts(client, _meetings(2), workers=2)
    assert (tmp_dirs / "transcripts" / "m0.json").exists()
    assert (tmp_dirs / "_coverage.json").exists()


def test_parallel_faster_than_serial(tmp_dirs):
    meetings = _meetings(24)
    recordings = {f"m{i}": [] for i in range(24)}

    t0 = time.time()
    at.export_transcripts(FakeClient(recordings, latency=0.03), meetings, workers=1)
    serial = time.time() - t0

    t0 = time.time()
    at.export_transcripts(FakeClient(recordings, latency=0.03), meetings, workers=8)
    parallel = time.time() - t0


    assert parallel < serial * 0.5, f"serial={serial:.2f}s parallel={parallel:.2f}s"


def test_request_retries_on_429(monkeypatch):
    client = at.AttioClient.__new__(at.AttioClient)
    import requests

    client.session = MagicMock()

    resp_429 = MagicMock(status_code=429, headers={"Retry-After": "0"})
    resp_ok = MagicMock(status_code=200, headers={})
    resp_ok.json.return_value = {"data": ["ok"]}
    resp_ok.raise_for_status.return_value = None
    client.session.get.side_effect = [resp_429, resp_ok]

    monkeypatch.setattr(at.time, "sleep", lambda *_: None)
    out = client._get("/things")
    assert out == {"data": ["ok"]}
    assert client.session.get.call_count == 2


    resp_404 = MagicMock(status_code=404, headers={})
    resp_404.raise_for_status.side_effect = requests.HTTPError(response=resp_404)
    client.session.get.side_effect = [resp_404]
    with pytest.raises(requests.HTTPError):
        client._get("/missing")


def test_retry_after_seconds_honors_header_and_backoff():
    import requests

    r = MagicMock(spec=requests.Response)
    r.headers = {"Retry-After": "12"}
    assert at._retry_after_seconds(r, 0) == 12.0
    r.headers = {}
    assert at._retry_after_seconds(r, 3) == 8.0
    assert at._retry_after_seconds(r, 10) == 60.0

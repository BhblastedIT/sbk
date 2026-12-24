""







from __future__ import annotations

import base64
import glob
import json
from pathlib import Path

import pytest

from tools.plaud.pl_exec_http import (
    ENVELOPE_CONSTANTS,
    PlaudHttpExecutor,
    build_envelope_headers,
    make_request_id,
)
from tools.plaud.pl_exec_session import PlaudSessionExecutor
from tools.plaud.pl_write_base import (
    GLOBAL_BREAKER,
    CircuitBreaker,
    CircuitBreakerOpen,
    LiveWriteDisabled,
    RenameDiff,
    RenameOp,
    WriteExecutor,
)
from tools.plaud.pl_wt_auth import (
    REFRESH_CHAIN,
    TokenKind,
    classify_token,
    decode_jwt_payload,
    extract_auth_context,
    plan_refresh,
    select_token,
    strip_bearer_prefix,
)

FILE_ID = "fixtureid0000000000000000000000"







def _find_real_transcript_with_speakers() -> list[dict] | None:
    ""


    from sbk_config import DATA_ROOT

    raw_dir = DATA_ROOT / "plaud" / "raw"
    for path in sorted(glob.glob(str(raw_dir / "*.json"))):
        name = Path(path).name
        if name.startswith("_"):
            continue
        try:
            data = json.loads(Path(path).read_text())
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(data, list) or not data:
            continue
        labels = {
            s.get("speaker")
            for s in data
            if isinstance(s, dict) and str(s.get("speaker", "")).startswith("Speaker")
        }

        if "Speaker 1" in labels:
            return data
    return None


@pytest.fixture
def raw_dir(tmp_path: Path) -> Path:
    ""



    segments = _find_real_transcript_with_speakers()
    if segments is None:
        segments = [
            {"content": "ciao", "speaker": "Speaker 1", "start_time": 0, "end_time": 10},
            {"content": "come va", "speaker": "Speaker 2", "start_time": 11, "end_time": 20},
            {"content": "bene", "speaker": "Speaker 1", "start_time": 21, "end_time": 30},
        ]
    (tmp_path / f"{FILE_ID}.json").write_text(json.dumps(segments))
    return tmp_path


def _speaker_counts(raw_dir: Path) -> dict[str, int]:
    data = json.loads((raw_dir / f"{FILE_ID}.json").read_text())
    counts: dict[str, int] = {}
    for seg in data:
        sp = seg.get("speaker")
        if sp:
            counts[sp] = counts.get(sp, 0) + 1
    return counts







def test_read_detail_offline_normalizes_segments(raw_dir: Path) -> None:
    ex = PlaudHttpExecutor(raw_dir=raw_dir)
    detail = ex.read_detail(FILE_ID)
    assert detail["file_id"] == FILE_ID
    assert detail["source"] == "local_http_offline"
    assert isinstance(detail["segments"], list)
    assert len(detail["segments"]) >= 1
    assert "Speaker 1" in {s.get("speaker") for s in detail["segments"]}


def test_read_detail_missing_file_raises(raw_dir: Path) -> None:
    ex = PlaudHttpExecutor(raw_dir=raw_dir)
    with pytest.raises(FileNotFoundError):
        ex.read_detail("nonexistent_id")


def test_dry_run_produces_expected_diff(raw_dir: Path, capsys) -> None:
    counts = _speaker_counts(raw_dir)
    expected = counts["Speaker 1"]
    ex = PlaudHttpExecutor(raw_dir=raw_dir)
    ops = [RenameOp(speaker_id="Speaker 1", new_name="Persona Uno", entity_id="ent_1")]
    result = ex.apply_rename(FILE_ID, ops)
    assert result.status == "dry_run"
    assert result.dry_run is True
    assert result.diff.matched_count == expected

    assert all(c.old_speaker == "Speaker 1" for c in result.diff.changes)
    assert all(c.new_speaker == "Persona Uno" for c in result.diff.changes)

    out = capsys.readouterr().out
    assert "[DRY-RUN]" in out
    assert "Persona Uno" in out


def test_dry_run_is_default_no_write(raw_dir: Path) -> None:
    ""
    ex = PlaudHttpExecutor(raw_dir=raw_dir)
    ops = [RenameOp(speaker_id="Speaker 1", new_name="X")]
    result = ex.apply_rename(FILE_ID, ops)
    assert result.dry_run is True
    assert result.status == "dry_run"


def test_diff_ignores_noop_rename(raw_dir: Path) -> None:
    ""
    ex = PlaudHttpExecutor(raw_dir=raw_dir)
    ops = [RenameOp(speaker_id="Speaker 1", new_name="Speaker 1")]
    result = ex.apply_rename(FILE_ID, ops)
    assert result.status == "aborted"
    assert "abort-zero-match" in result.reason







def test_abort_zero_match_on_unknown_speaker(raw_dir: Path) -> None:
    ex = PlaudHttpExecutor(raw_dir=raw_dir)
    ops = [RenameOp(speaker_id="Speaker 999", new_name="Fantasma")]
    result = ex.apply_rename(FILE_ID, ops, dry_run=False)
    assert result.status == "aborted"
    assert result.diff.matched_count == 0
    assert "abort-zero-match" in result.reason







class _Clock:
    ""

    def __init__(self, start: float = 1_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_breaker_daily_cap() -> None:
    clock = _Clock()
    br = CircuitBreaker(clock=clock)
    cap = br.limits.max_writes_per_day
    for _ in range(cap):
        br.check()
        br.record_success()
        clock.advance(br.limits.min_seconds_between_writes + 1)
    with pytest.raises(CircuitBreakerOpen, match="daily cap"):
        br.check()


def test_breaker_min_seconds_between_writes() -> None:
    clock = _Clock()
    br = CircuitBreaker(clock=clock)
    br.check()
    br.record_success()
    clock.advance(1.0)
    with pytest.raises(CircuitBreakerOpen, match="human pace"):
        br.check()
    clock.advance(br.limits.min_seconds_between_writes)
    br.check()


def test_breaker_consecutive_errors() -> None:
    clock = _Clock()
    br = CircuitBreaker(clock=clock)
    for _ in range(br.limits.stop_after_consecutive_errors):
        br.record_error()
        clock.advance(100)
    with pytest.raises(CircuitBreakerOpen, match="errors in a row"):
        br.check()


def test_breaker_rate_limit_stop() -> None:
    clock = _Clock()
    br = CircuitBreaker(clock=clock)
    br.record_error(rate_limited=True)
    with pytest.raises(CircuitBreakerOpen, match="rate-limit stop"):
        br.check()

    clock.advance(br.limits.stop_hours_on_rate_limit * 3600 - 10)
    with pytest.raises(CircuitBreakerOpen, match="rate-limit stop"):
        br.check()


def test_breaker_daily_rollover_resets_count() -> None:
    clock = _Clock()
    br = CircuitBreaker(clock=clock)
    for _ in range(br.limits.max_writes_per_day):
        br.check()
        br.record_success()
        clock.advance(br.limits.min_seconds_between_writes + 1)
    clock.advance(86400)
    br.check()







class _RecordingExecutor(WriteExecutor):
    ""

    def __init__(self, segments: list[dict], order: list[str], **kw) -> None:
        super().__init__(**kw)
        self._segments = segments
        self.order = order

    def read_detail(self, file_id: str) -> dict:
        return {"file_id": file_id, "segments": self._segments}

    def _transport_rename(self, file_id: str, diff: RenameDiff):
        self.order.append("transport")
        return {"ok": True, "changed": diff.matched_count}

    def health(self) -> bool:
        return True


def test_belt_backup_runs_before_transport_and_stamps_provenance() -> None:
    from tools.plaud.pl_types import Provenance

    order: list[str] = []
    segments = [{"speaker": "Speaker 1"}, {"speaker": "Speaker 2"}]

    def backup_hook(file_id: str, diff: RenameDiff) -> None:
        order.append("backup")

    clock = _Clock()
    ex = _RecordingExecutor(
        segments,
        order,
        breaker=CircuitBreaker(clock=clock),
        backup_hook=backup_hook,
        clock=clock,
    )
    ops = [RenameOp(speaker_id="Speaker 1", new_name="Nomeuno")]
    result = ex.apply_rename("fid", ops, dry_run=False)
    assert result.status == "applied"
    assert result.provenance == Provenance.MACHINE_WRITTEN
    assert order == ["backup", "transport"]
    assert ex.breaker._writes_today == 1


def test_belt_breaker_blocks_before_transport() -> None:
    ""
    order: list[str] = []
    segments = [{"speaker": "Speaker 1"}]
    clock = _Clock()
    breaker = CircuitBreaker(clock=clock)
    breaker.record_error(rate_limited=True)
    ex = _RecordingExecutor(segments, order, breaker=breaker, clock=clock)
    ops = [RenameOp(speaker_id="Speaker 1", new_name="Nomeuno")]
    with pytest.raises(CircuitBreakerOpen):
        ex.apply_rename("fid", ops, dry_run=False)
    assert "transport" not in order







def test_http_executor_live_write_disabled(raw_dir: Path) -> None:
    clock = _Clock()
    ex = PlaudHttpExecutor(raw_dir=raw_dir, breaker=CircuitBreaker(clock=clock), clock=clock)
    ops = [RenameOp(speaker_id="Speaker 1", new_name="Nomeuno")]
    with pytest.raises(LiveWriteDisabled):
        ex.apply_rename(FILE_ID, ops, dry_run=False)


def test_session_executor_live_write_disabled(raw_dir: Path) -> None:
    clock = _Clock()
    ex = PlaudSessionExecutor(raw_dir=raw_dir, breaker=CircuitBreaker(clock=clock), clock=clock)
    ops = [RenameOp(speaker_id="Speaker 1", new_name="Nomeuno")]
    with pytest.raises(LiveWriteDisabled):
        ex.apply_rename(FILE_ID, ops, dry_run=False)


def test_two_executors_produce_identical_dry_run_diff(raw_dir: Path) -> None:
    ""
    ops = [RenameOp(speaker_id="Speaker 1", new_name="Nomeuno")]
    http = PlaudHttpExecutor(raw_dir=raw_dir)
    sess = PlaudSessionExecutor(raw_dir=raw_dir)
    r_http = http.apply_rename(FILE_ID, ops)
    r_sess = sess.apply_rename(FILE_ID, ops)
    assert r_http.diff.matched_count == r_sess.diff.matched_count
    assert r_http.diff.render() == r_sess.diff.render()


def test_executor_health() -> None:
    assert PlaudHttpExecutor(api_domain=None, wt_token=None, device_id=None).health() is False
    assert (
        PlaudHttpExecutor(
            api_domain="https://api-euc1.plaud.ai", wt_token="wt", device_id="dev"
        ).health()
        is True
    )
    assert PlaudSessionExecutor().health() is True







def test_build_envelope_headers() -> None:
    headers = build_envelope_headers("WT_TOKEN", "DEVICE_UUID", request_id="fixedreqid")
    for key, value in ENVELOPE_CONSTANTS.items():
        assert headers[key] == value
    assert headers["X-Device-Id"] == "DEVICE_UUID"
    assert headers["X-Request-Id"] == "fixedreqid"
    assert headers["Authorization"] == "Bearer WT_TOKEN"

    assert "Content-Type" not in headers


def test_make_request_id_shape() -> None:
    rid = make_request_id()
    assert len(rid) == 11
    assert rid != make_request_id()


def test_http_executor_build_rename_headers_requires_wt(raw_dir: Path) -> None:
    ex = PlaudHttpExecutor(raw_dir=raw_dir)
    with pytest.raises(RuntimeError):
        ex.build_rename_headers()
    ok = PlaudHttpExecutor(raw_dir=raw_dir, wt_token="wt", device_id="dev")
    headers = ok.build_rename_headers()
    assert headers["Authorization"] == "Bearer wt"







def _jwt(payload: dict) -> str:
    def b64(d: dict) -> str:
        raw = json.dumps(d).encode()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    return f"{b64({'alg': 'none'})}.{b64(payload)}.sig"


def test_decode_jwt_payload_tolerates_prefix_and_garbage() -> None:
    tok = _jwt({"sub": "u1"})
    assert decode_jwt_payload("bearer " + tok) == {"sub": "u1"}
    assert decode_jwt_payload("not-a-jwt") == {}
    assert decode_jwt_payload("a.b.c") == {}


def test_strip_bearer_prefix() -> None:
    assert strip_bearer_prefix("bearer abc") == "abc"
    assert strip_bearer_prefix("Bearer abc") == "abc"
    assert strip_bearer_prefix("abc") == "abc"


def test_classify_token_by_form() -> None:
    ut = _jwt({"typ": "access", "sub": "u1"})
    urt = _jwt({"typ": "refresh", "sub": "u1"})
    wt = _jwt({"typ": "access", "workspace_id": "ws_1"})
    wrt = _jwt({"typ": "refresh", "workspace_id": "ws_1"})
    assert classify_token(ut) == TokenKind.UT
    assert classify_token(urt) == TokenKind.URT
    assert classify_token(wt) == TokenKind.WT
    assert classify_token(wrt) == TokenKind.WRT
    assert classify_token("not-a-jwt") == TokenKind.UNKNOWN


def test_select_token_prefers_form_over_key_name() -> None:
    ut = _jwt({"typ": "access", "sub": "u1"})
    wt = _jwt({"typ": "access", "workspace_id": "ws_1"})

    store = {"tok_alpha": ut, "tok_beta": wt}
    assert select_token(store, TokenKind.WT) == wt
    assert select_token(store, TokenKind.UT) == ut
    assert select_token(store, TokenKind.WRT) is None


def test_select_token_fallback_to_canonical_key() -> None:

    store = {"wtToken": "opaque-non-jwt-value"}
    assert select_token(store, TokenKind.WT) == "opaque-non-jwt-value"


def test_extract_auth_context() -> None:
    ut = _jwt({"typ": "access", "sub": "u1"})
    wt = _jwt({"typ": "access", "workspace_id": "ws_1"})
    store = {
        "authToken": ut,
        "wtToken": wt,
        "apiDomain": "https://api-euc1.plaud.ai",
        "workspaceList": [{"api_domain": "https://api-euc1.plaud.ai"}],
        "deviceSecret": "dev-secret",
    }
    ctx = extract_auth_context(store)
    assert ctx["wt"] == wt
    assert ctx["ut"] == ut
    assert ctx["api_domain"] == "https://api-euc1.plaud.ai"
    assert ctx["device_secret"] == "dev-secret"


def test_extract_auth_context_host_from_workspace_list() -> None:
    store = {"workspaceList": [{"api_domain": "https://api-usw2.plaud.ai"}]}
    ctx = extract_auth_context(store)
    assert ctx["api_domain"] == "https://api-usw2.plaud.ai"


def test_plan_refresh_chain() -> None:
    assert plan_refresh(-419).mints == TokenKind.WT
    assert plan_refresh(-419).token_used == TokenKind.WRT
    assert plan_refresh(-420).mints == TokenKind.WT
    assert plan_refresh(401).mints == TokenKind.UT
    assert plan_refresh(12345) is None
    assert set(REFRESH_CHAIN.keys()) == {-419, -420, 401}


def test_global_breaker_is_shared_default() -> None:
    ""
    a = PlaudHttpExecutor()
    b = PlaudSessionExecutor()
    assert a.breaker is GLOBAL_BREAKER
    assert b.breaker is GLOBAL_BREAKER

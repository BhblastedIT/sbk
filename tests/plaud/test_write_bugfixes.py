""







import base64
import json

from tools.plaud.pl_write_base import CircuitBreaker, RenameOp, WriteExecutor
from tools.plaud.pl_wt_auth import TokenKind, classify_token, decode_jwt_header


class _FakeExec(WriteExecutor):
    ""

    def __init__(self, segments):
        super().__init__(breaker=CircuitBreaker())
        self._segs = segments

    def read_detail(self, file_id):
        return {"segments": self._segs}

    def _transport_rename(self, file_id, diff):
        return {"ok": True}

    def health(self):
        return True


def _mkjwt(typ, payload):
    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()

    return f"{b64({'alg': 'HS256', 'typ': typ})}.{b64(payload)}.sig"





def test_compute_diff_matches_original_speaker_on_renamed_file():


    segs = [
        {"original_speaker": "Speaker 1", "speaker": "Persona Uno", "content": "a"},
        {"original_speaker": "Speaker 2", "speaker": "Speaker 2", "content": "b"},
    ]
    ex = _FakeExec(segs)
    diff = ex.compute_diff("f1", [RenameOp(speaker_id="Speaker 1", new_name="Nome1 C.")])
    assert diff.matched_count == 1
    assert diff.changes[0].old_speaker == "Persona Uno"
    assert diff.changes[0].new_speaker == "Nome1 C."


def test_compute_diff_matches_unnamed_speaker():

    segs = [{"original_speaker": "Speaker 1", "speaker": "Speaker 1", "content": "a"}]
    ex = _FakeExec(segs)
    diff = ex.compute_diff("f1", [RenameOp(speaker_id="Speaker 1", new_name="Nomedue")])
    assert diff.matched_count == 1
    assert diff.changes[0].new_speaker == "Nomedue"


def test_compute_diff_lascia_i_nomi_di_riga():


    segs = [
        {"original_speaker": "Speaker 1", "speaker": "Speaker 1", "content": "a"},
        {"original_speaker": "Speaker 1", "speaker": "Persona Uno", "content": "b"},
        {"original_speaker": "Speaker 1", "speaker": "Speaker 1", "content": "c"},
    ]
    ex = _FakeExec(segs)
    diff = ex.compute_diff("f1", [RenameOp(speaker_id="Speaker 1", new_name="Nomedue")])
    assert [c.index for c in diff.changes] == [0, 2]
    diff2 = ex.compute_diff(
        "f1",
        [RenameOp(speaker_id="Speaker 1", new_name="Nomedue", etichetta_prima="Persona Uno")],
    )
    assert [c.index for c in diff2.changes] == [1]


def test_compute_diff_no_change_when_already_target_name():
    segs = [{"original_speaker": "Speaker 1", "speaker": "Nome1", "content": "a"}]
    ex = _FakeExec(segs)
    diff = ex.compute_diff("f1", [RenameOp(speaker_id="Speaker 1", new_name="Nome1")])
    assert diff.matched_count == 0





def test_decode_jwt_header_reads_typ():
    assert decode_jwt_header(_mkjwt("WT", {"wid": "w"}))["typ"] == "WT"
    assert decode_jwt_header("not-a-jwt") == {}


def test_classify_token_uses_header_typ():
    assert classify_token(_mkjwt("WT", {"wid": "w"})) == TokenKind.WT
    assert classify_token(_mkjwt("WRT", {"wid": "w"})) == TokenKind.WRT
    assert classify_token(_mkjwt("UT", {"sub": "u"})) == TokenKind.UT
    assert classify_token(_mkjwt("URT", {"sub": "u"})) == TokenKind.URT


def test_classify_token_wt_wrt_distinguished_same_payload():

    payload = {"wid": "ws_x", "region": "eu"}
    assert classify_token(_mkjwt("WT", payload)) == TokenKind.WT
    assert classify_token(_mkjwt("WRT", payload)) == TokenKind.WRT


def test_classify_token_falls_back_to_payload_without_header_typ():

    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()

    tok = f"{b64({'alg': 'HS256'})}.{b64({'wid': 'ws_x'})}.sig"
    assert classify_token(tok) == TokenKind.WT


def test_classify_token_unknown_on_non_jwt():
    assert classify_token("random-non-jwt-value") == TokenKind.UNKNOWN

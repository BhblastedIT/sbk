""













from __future__ import annotations

import json


import sys
from pathlib import Path

import pytest

_PLAUD_DIR = Path(__file__).resolve().parents[2] / "tools" / "plaud"
if str(_PLAUD_DIR) not in sys.path:
    sys.path.insert(0, str(_PLAUD_DIR))

import pl_backup  # noqa: E402
from pl_backup import (  # noqa: E402
    BackupInvariantError,
    backup_transcript,
    count_preserved_fields,
    file_bytes_fetcher,
    has_backup_with_hash,
    read_ledger,
    require_backup_before_apply,
    sha256_bytes,
    write_bytes_atomic,
)



QUIRKY_RAW = (
    b'[{"speaker":"Speaker 1",   "content":"ciao",  "original_speaker":"Speaker 1",'
    b' "embeddingKey":"abc123"},\n'
    b' {"speaker" : "Speaker 2", "content":"ok", "original_speaker":"Speaker 2",'
    b' "embeddingKey":null}]\n'
)


def _real_raw_file() -> Path | None:
    ""
    raw_dir = pl_backup.PLAUD_DIR
    if not raw_dir.exists():
        return None
    for path in sorted(raw_dir.glob("*.json")):
        try:
            data = json.loads(path.read_bytes().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(data, list):
            continue
        has_os = any(isinstance(s, dict) and s.get("original_speaker") for s in data)
        has_ek = any(isinstance(s, dict) and s.get("embeddingKey") for s in data)
        if has_os and has_ek:
            return path
    return None


def test_sha256_bytes_pure():
    assert sha256_bytes(b"") == ("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
    assert sha256_bytes(b"abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_write_bytes_atomic_no_reserialization(tmp_path):
    dest = tmp_path / "out.json"
    write_bytes_atomic(QUIRKY_RAW, dest)

    assert dest.read_bytes() == QUIRKY_RAW

    assert list(tmp_path.glob("*.tmp*")) == []


def test_roundtrip_hash_byte_identical(tmp_path):
    fetch = file_bytes_fetcher_from_bytes(tmp_path, QUIRKY_RAW)
    res = backup_transcript(
        "file-quirky",
        fetch,
        backup_dir=tmp_path / "backups",
        ledger_path=tmp_path / "ledger.jsonl",
    )
    on_disk = res.backup_path.read_bytes()
    assert on_disk == QUIRKY_RAW
    assert sha256_bytes(on_disk) == res.sha256_pre
    assert res.byte_len == len(QUIRKY_RAW)


def test_ledger_append_grows(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    bdir = tmp_path / "backups"
    backup_transcript("f1", file_bytes_fetcher_from_bytes(tmp_path, b"[]"), bdir, ledger)
    backup_transcript("f2", file_bytes_fetcher_from_bytes(tmp_path, QUIRKY_RAW), bdir, ledger)
    records = read_ledger(ledger)
    assert len(records) == 2
    assert {r.file_id for r in records} == {"f1", "f2"}

    lines = ledger.read_text().splitlines()
    assert len(lines) == 2
    for line in lines:
        json.loads(line)


def test_preservation_fields_counted(tmp_path):
    counts = count_preserved_fields(QUIRKY_RAW)
    assert counts["n_segments"] == 2
    assert counts["n_speaker"] == 2
    assert counts["n_original_speaker"] == 2

    assert counts["n_embedding_key"] == 1

    res = backup_transcript(
        "file-quirky",
        file_bytes_fetcher_from_bytes(tmp_path, QUIRKY_RAW),
        tmp_path / "backups",
        tmp_path / "ledger.jsonl",
    )
    assert res.counts == counts
    rec = read_ledger(tmp_path / "ledger.jsonl")[0]
    assert rec.n_original_speaker == 2
    assert rec.n_embedding_key == 1


def test_invariant_blocks_apply_without_backup(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    sha = sha256_bytes(QUIRKY_RAW)

    assert not has_backup_with_hash("file-quirky", sha, ledger)
    with pytest.raises(BackupInvariantError):
        require_backup_before_apply("file-quirky", sha, ledger)

    backup_transcript(
        "file-quirky",
        file_bytes_fetcher_from_bytes(tmp_path, QUIRKY_RAW),
        tmp_path / "backups",
        ledger,
    )
    assert has_backup_with_hash("file-quirky", sha, ledger)
    require_backup_before_apply("file-quirky", sha, ledger)

    with pytest.raises(BackupInvariantError):
        require_backup_before_apply("file-quirky", sha256_bytes(b"modificato"), ledger)


def test_invariant_detects_deleted_backup_file(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    res = backup_transcript(
        "file-quirky",
        file_bytes_fetcher_from_bytes(tmp_path, QUIRKY_RAW),
        tmp_path / "backups",
        ledger,
    )
    res.backup_path.unlink()

    assert not has_backup_with_hash("file-quirky", res.sha256_pre, ledger)


def test_idempotent_on_hash(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    bdir = tmp_path / "backups"
    fetch = file_bytes_fetcher_from_bytes(tmp_path, QUIRKY_RAW)
    r1 = backup_transcript("file-quirky", fetch, bdir, ledger)
    r2 = backup_transcript("file-quirky", fetch, bdir, ledger)
    assert r1.already_present is False
    assert r2.already_present is True
    assert r1.sha256_pre == r2.sha256_pre

    assert len(read_ledger(ledger)) == 1


def test_roundtrip_on_real_transcript(tmp_path):
    real = _real_raw_file()
    if real is None:
        pytest.skip("no real transcript with original_speaker+embeddingKey in ~/.sbk-data")
    original_bytes = real.read_bytes()
    res = backup_transcript(
        "real-file",
        file_bytes_fetcher(real),
        tmp_path / "backups",
        tmp_path / "ledger.jsonl",
    )

    assert res.backup_path.read_bytes() == original_bytes
    assert sha256_bytes(original_bytes) == res.sha256_pre

    assert res.counts["n_segments"] > 0
    assert res.counts["n_original_speaker"] > 0
    assert res.counts["n_embedding_key"] > 0

    require_backup_before_apply("real-file", res.sha256_pre, tmp_path / "ledger.jsonl")







def file_bytes_fetcher_from_bytes(tmp_path, data: bytes):
    src = tmp_path / f"src_{sha256_bytes(data)[:8]}.json"
    src.write_bytes(data)
    return file_bytes_fetcher(src)

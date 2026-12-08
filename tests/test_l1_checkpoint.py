""





import json
import sys
from pathlib import Path

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_TOOLS_DIR = _PROJECT_ROOT / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from l1_checkpoint import L1Checkpoint, _sha256_file  # noqa: E402


@pytest.fixture()
def checkpoint_env(tmp_path, monkeypatch):
    ""
    checkpoint_dir = tmp_path / "l1-checkpoints"
    checkpoint_dir.mkdir()
    enriched_dir = tmp_path / "enriched"
    enriched_dir.mkdir()
    slack_dir = tmp_path / "slack" / "processed"
    slack_dir.mkdir(parents=True)
    attio_dir = tmp_path / "attio" / "processed"
    attio_dir.mkdir(parents=True)

    monkeypatch.setattr("sbk_config.L1_CHECKPOINT_DIR", checkpoint_dir)
    monkeypatch.setattr("sbk_config.ENRICHED_DIR", enriched_dir)
    monkeypatch.setattr("sbk_config.SLACK_DIR", slack_dir)
    monkeypatch.setattr("sbk_config.ATTIO_DIR", tmp_path / "attio")

    return {
        "checkpoint_dir": checkpoint_dir,
        "enriched_dir": enriched_dir,
        "slack_dir": slack_dir,
        "attio_dir": attio_dir,
    }


class TestL1CheckpointInit:
    def test_init_email(self, checkpoint_env):
        ckpt = L1Checkpoint("email")
        assert ckpt.source == "email"
        assert "email-l1-checkpoint.json" in str(ckpt._checkpoint_path)

    def test_init_slack(self, checkpoint_env):
        ckpt = L1Checkpoint("slack")
        assert ckpt.source == "slack"

    def test_init_attio(self, checkpoint_env):
        ckpt = L1Checkpoint("attio")
        assert ckpt.source == "attio"

    def test_init_unknown_source(self, checkpoint_env):
        ckpt = L1Checkpoint("unknown")
        assert ckpt.source == "unknown"
        assert ckpt._output_dir is None
        assert ckpt._output_files == []


class TestHasOutputChanged:
    def test_returns_true_no_checkpoint(self, checkpoint_env):
        ""
        ckpt = L1Checkpoint("email")
        assert ckpt.has_output_changed() is True

    def test_returns_true_no_output_files(self, checkpoint_env):
        ""
        ckpt = L1Checkpoint("email")

        ckpt.save()
        assert ckpt.has_output_changed() is True

    def test_returns_false_unchanged(self, checkpoint_env):
        ""
        enriched = checkpoint_env["enriched_dir"]
        (enriched / "contacts.parquet").write_bytes(b"contact data")
        (enriched / "interactions.parquet").write_bytes(b"interaction data")
        (enriched / "threads.parquet").write_bytes(b"thread data")

        ckpt = L1Checkpoint("email")
        ckpt.save()
        assert ckpt.has_output_changed() is False

    def test_returns_true_file_changed(self, checkpoint_env):
        ""
        enriched = checkpoint_env["enriched_dir"]
        (enriched / "contacts.parquet").write_bytes(b"contact data v1")
        (enriched / "interactions.parquet").write_bytes(b"interaction data")
        (enriched / "threads.parquet").write_bytes(b"thread data")

        ckpt = L1Checkpoint("email")
        ckpt.save()


        (enriched / "contacts.parquet").write_bytes(b"contact data v2")
        assert ckpt.has_output_changed() is True

    def test_returns_true_new_file_added(self, checkpoint_env):
        ""
        enriched = checkpoint_env["enriched_dir"]
        (enriched / "contacts.parquet").write_bytes(b"data")

        ckpt = L1Checkpoint("email")
        ckpt.save()


        (enriched / "interactions.parquet").write_bytes(b"new data")
        assert ckpt.has_output_changed() is True

    def test_slack_unchanged(self, checkpoint_env):
        ""
        slack_dir = checkpoint_env["slack_dir"]
        (slack_dir / "contacts-slack.parquet").write_bytes(b"slack contacts")
        (slack_dir / "interactions-slack.parquet").write_bytes(b"slack interactions")
        (slack_dir / "channels-activity.parquet").write_bytes(b"channels")

        ckpt = L1Checkpoint("slack")
        ckpt.save()
        assert ckpt.has_output_changed() is False

    def test_attio_changed(self, checkpoint_env):
        ""
        attio_dir = checkpoint_env["attio_dir"]
        (attio_dir / "contacts-attio.parquet").write_bytes(b"attio data v1")

        ckpt = L1Checkpoint("attio")
        ckpt.save()

        (attio_dir / "contacts-attio.parquet").write_bytes(b"attio data v2")
        assert ckpt.has_output_changed() is True

    def test_corrupted_checkpoint_returns_true(self, checkpoint_env):
        ""
        enriched = checkpoint_env["enriched_dir"]
        (enriched / "contacts.parquet").write_bytes(b"data")

        ckpt = L1Checkpoint("email")
        ckpt._checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        ckpt._checkpoint_path.write_text("not valid json")
        assert ckpt.has_output_changed() is True


class TestSave:
    def test_save_creates_checkpoint_file(self, checkpoint_env):
        enriched = checkpoint_env["enriched_dir"]
        (enriched / "contacts.parquet").write_bytes(b"data")

        ckpt = L1Checkpoint("email")
        ckpt.save()

        assert ckpt._checkpoint_path.exists()
        data = json.loads(ckpt._checkpoint_path.read_text())
        assert data["source"] == "email"
        assert "timestamp" in data
        assert "contacts.parquet" in data["fingerprints"]

    def test_save_creates_directory(self, tmp_path, monkeypatch):
        new_dir = tmp_path / "new_checkpoints"
        monkeypatch.setattr("sbk_config.L1_CHECKPOINT_DIR", new_dir)
        enriched = tmp_path / "enriched"
        enriched.mkdir()
        monkeypatch.setattr("sbk_config.ENRICHED_DIR", enriched)
        (enriched / "contacts.parquet").write_bytes(b"data")

        ckpt = L1Checkpoint("email")
        assert not new_dir.exists()
        ckpt.save()
        assert new_dir.exists()

    def test_save_overwrites_previous(self, checkpoint_env):
        enriched = checkpoint_env["enriched_dir"]
        (enriched / "contacts.parquet").write_bytes(b"data v1")

        ckpt = L1Checkpoint("email")
        ckpt.save()

        (enriched / "contacts.parquet").write_bytes(b"data v2")
        ckpt.save()

        data = json.loads(ckpt._checkpoint_path.read_text())
        fp = data["fingerprints"]["contacts.parquet"]
        assert fp == _sha256_file(enriched / "contacts.parquet")


class TestSha256File:
    def test_sha256_consistent(self, tmp_path):
        f = tmp_path / "test.bin"
        f.write_bytes(b"hello world")
        h1 = _sha256_file(f)
        h2 = _sha256_file(f)
        assert h1 == h2
        assert len(h1) == 64

    def test_sha256_different_content(self, tmp_path):
        f1 = tmp_path / "a.bin"
        f2 = tmp_path / "b.bin"
        f1.write_bytes(b"hello")
        f2.write_bytes(b"world")
        assert _sha256_file(f1) != _sha256_file(f2)

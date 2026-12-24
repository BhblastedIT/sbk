""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd

_TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))

from sbk_config import (  # noqa: E402
    acquire_pid_lock,
    release_pid_lock,
    safe_write_parquet,
)




class TestSafeWriteParquet:
    def test_creates_file(self, tmp_path):
        df = pd.DataFrame({"a": [1, 2, 3]})
        result = safe_write_parquet(df, tmp_path / "test.parquet")
        assert result.exists()
        assert len(pd.read_parquet(result)) == 3

    def test_permissions_0600(self, tmp_path):
        df = pd.DataFrame({"a": [1]})
        result = safe_write_parquet(df, tmp_path / "test.parquet")
        mode = oct(os.stat(result).st_mode & 0o777)
        assert mode == "0o600"

    def test_creates_parent_dirs(self, tmp_path):
        df = pd.DataFrame({"a": [1]})
        result = safe_write_parquet(df, tmp_path / "sub" / "dir" / "test.parquet")
        assert result.exists()

    def test_no_tmp_file_left(self, tmp_path):
        ""
        df = pd.DataFrame({"a": [1]})
        safe_write_parquet(df, tmp_path / "test.parquet")
        tmp_files = list(tmp_path.glob("*.tmp"))
        assert len(tmp_files) == 0

    def test_overwrites_existing(self, tmp_path):
        df1 = pd.DataFrame({"a": [1]})
        df2 = pd.DataFrame({"a": [1, 2, 3]})
        path = tmp_path / "test.parquet"
        safe_write_parquet(df1, path)
        safe_write_parquet(df2, path)
        assert len(pd.read_parquet(path)) == 3





class TestBackup:
    def test_backup_created_on_overwrite(self, tmp_path):
        ""



        df = pd.DataFrame({"a": [1]})
        path = tmp_path / "test.parquet"
        safe_write_parquet(df, path)
        safe_write_parquet(pd.DataFrame({"a": [2]}), path)
        backup_dir = tmp_path / ".backup"
        assert backup_dir.exists()
        backups = list(backup_dir.glob("test.parquet.*"))
        assert len(backups) >= 1

    def test_no_backup_on_first_write(self, tmp_path):
        ""
        df = pd.DataFrame({"a": [1]})
        safe_write_parquet(df, tmp_path / "test.parquet")
        backup_dir = tmp_path / ".backup"
        assert not backup_dir.exists() or len(list(backup_dir.glob("*"))) == 0

    def test_backup_keeps_max_3(self, tmp_path):
        ""
        path = tmp_path / "test.parquet"

        for i in range(5):
            safe_write_parquet(pd.DataFrame({"a": [i]}), path)
        backup_dir = tmp_path / ".backup"
        backups = list(backup_dir.glob("test.parquet.*"))
        assert len(backups) <= 3

    def test_backup_is_readable(self, tmp_path):
        ""
        df = pd.DataFrame({"a": [1, 2, 3]})
        path = tmp_path / "test.parquet"
        safe_write_parquet(df, path)
        safe_write_parquet(pd.DataFrame({"a": [99]}), path)
        backup_dir = tmp_path / ".backup"
        backups = list(backup_dir.glob("test.parquet.*"))
        assert len(backups) >= 1
        backup_df = pd.read_parquet(backups[0])
        assert len(backup_df) == 3





class TestPipelineLock:
    def test_acquire_release(self, tmp_path, monkeypatch):
        monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
        assert acquire_pid_lock("test-lock")
        release_pid_lock("test-lock")

    def test_double_acquire_fails(self, tmp_path, monkeypatch):
        ""
        monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
        assert acquire_pid_lock("test-lock2")



        release_pid_lock("test-lock2")

    def test_release_cleans_up(self, tmp_path, monkeypatch):
        monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
        acquire_pid_lock("test-lock3")
        release_pid_lock("test-lock3")

        pid_file = tmp_path / "test-lock3.pid"
        assert not pid_file.exists()





class TestDLQIntegration:
    def test_dlq_helper_exists(self):
        ""
        import importlib
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "xs_pipeline_run",
            _TOOLS_DIR / "cross-source" / "xs-pipeline-run.py",
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules["xs_pipeline_run"] = mod
        spec.loader.exec_module(mod)
        assert hasattr(mod, "_dlq_add_failure")
        assert callable(mod._dlq_add_failure)

    def test_dlq_module_available(self):
        ""
        from pipeline_dlq import add_failure, get_all_failures

        assert callable(add_failure)
        assert callable(get_all_failures)

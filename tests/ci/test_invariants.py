""







from __future__ import annotations

import ast
import textwrap
from pathlib import Path

import pytest
from truth.ci.ast_checks import (
    check_manifest_cli_contract,
    find_dry_run_guard_bypass,
    find_parquet_writes,
    find_subprocess_usage,
    new_violations,
    scan_tree,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
MANIFESTS_DIR = TOOLS_DIR / "registry" / "manifests"


def _parse(src: str) -> ast.Module:
    return ast.parse(textwrap.dedent(src))





def test_detects_subprocess_module_call():
    tree = _parse(
        """
        import subprocess
        def go():
            subprocess.run(["ls"])
        """
    )
    hits = find_subprocess_usage(tree)
    assert len(hits) == 1
    assert "subprocess.run" in hits[0][1]


def test_detects_subprocess_from_import():
    tree = _parse(
        """
        from subprocess import run
        def go():
            run(["ls"])
        """
    )
    hits = find_subprocess_usage(tree)
    assert len(hits) == 1


def test_detects_os_system():
    tree = _parse(
        """
        import os
        os.system("echo hi")
        """
    )
    hits = find_subprocess_usage(tree)
    assert len(hits) == 1
    assert "os.system" in hits[0][1]


def test_clean_source_no_subprocess():
    tree = _parse("x = 1\ndef f():\n    return x\n")
    assert find_subprocess_usage(tree) == []


def test_detects_parquet_write():
    tree = _parse(
        """
        def save(df, path):
            df.to_parquet(path)
        """
    )
    hits = find_parquet_writes(tree)
    assert len(hits) == 1
    assert "to_parquet" in hits[0][1]


def test_no_false_positive_on_safe_write():
    tree = _parse(
        """
        def save(df, path):
            safe_write_parquet(df, path)
        """
    )
    assert find_parquet_writes(tree) == []


def test_detects_dry_run_guard_bypass():
    tree = _parse(
        """
        def run(df, dry_run=False):
            if dry_run:
                return None
            check_write(df, "artifact", None)
        """
    )
    hits = find_dry_run_guard_bypass(tree)
    assert len(hits) == 1
    assert "dry_run" in hits[0][1]


def test_no_bypass_when_guard_before_dry_run():
    tree = _parse(
        """
        def run(df, dry_run=False):
            check_write(df, "artifact", None)
            if dry_run:
                return None
        """
    )
    assert find_dry_run_guard_bypass(tree) == []





def test_scan_tree_counts_violations(tmp_path):
    (tmp_path / "bad.py").write_text("import subprocess\nsubprocess.run(['x'])\n")
    (tmp_path / "clean.py").write_text("x = 1\n")
    counts = scan_tree(tmp_path)
    assert counts["subprocess"] == {"bad.py": 1}
    assert counts["parquet_write"] == {}


def test_new_violations_detects_added_file():
    baseline = {"subprocess": {"old.py": 2}}
    current = {"subprocess": {"old.py": 2, "new.py": 1}}
    nv = new_violations(current, baseline)
    assert "new.py" in nv["subprocess"]
    assert "old.py" not in nv.get("subprocess", {})


def test_new_violations_detects_increased_count():
    baseline = {"subprocess": {"f.py": 1}}
    current = {"subprocess": {"f.py": 3}}
    nv = new_violations(current, baseline)
    assert nv["subprocess"]["f.py"] == {"baseline": 1, "current": 3}


def test_new_violations_empty_when_equal():
    baseline = {"subprocess": {"f.py": 2}}
    assert new_violations({"subprocess": {"f.py": 2}}, baseline) == {}


def test_launch_and_safe_write_are_allowlisted(tmp_path):
    reg = tmp_path / "registry"
    reg.mkdir()
    (reg / "launch.py").write_text("import subprocess\nsubprocess.run(['x'])\n")
    (tmp_path / "sbk_config.py").write_text("def w(df, p):\n    df.to_parquet(p)\n")
    counts = scan_tree(tmp_path)
    assert counts["subprocess"] == {}
    assert counts["parquet_write"] == {}









def test_manifest_cli_contract_skipped_or_valid():
    if not MANIFESTS_DIR.exists():
        pytest.skip("manifests P2-2 not on disk yet: CLI contract turned on by the W7 acceptance test")
    findings = check_manifest_cli_contract(MANIFESTS_DIR)
    assert findings == [], f"manifest without an exec field: {findings}"

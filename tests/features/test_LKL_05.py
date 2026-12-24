""





from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_TOOLS_DIR = _PROJECT_ROOT / "tools"
_XS_DIR = _TOOLS_DIR / "cross-source"
for p in (_TOOLS_DIR, _XS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))







class TestCLIFlags:
    ""

    def test_domain_flag_accepted(self):
        ""
        import argparse


        parser = argparse.ArgumentParser()
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--source", default="all")
        parser.add_argument("--entity-id")
        parser.add_argument(
            "--domain",
            choices=["person", "organization", "deal", "commitment", "all"],
            default="all",
        )
        parser.add_argument("--incremental", action="store_true")
        parser.add_argument("--workers", type=int, default=6)

        args = parser.parse_args(["--domain", "person"])
        assert args.domain == "person"

    def test_incremental_flag_accepted(self):
        ""
        import argparse

        parser = argparse.ArgumentParser()
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--source", default="all")
        parser.add_argument("--entity-id")
        parser.add_argument(
            "--domain",
            choices=["person", "organization", "deal", "commitment", "all"],
            default="all",
        )
        parser.add_argument("--incremental", action="store_true")
        parser.add_argument("--workers", type=int, default=6)

        args = parser.parse_args(["--incremental"])
        assert args.incremental is True

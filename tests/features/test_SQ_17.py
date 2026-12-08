""



from __future__ import annotations

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
if str(_TOOLS / "cross-source") not in sys.path:
    sys.path.insert(0, str(_TOOLS / "cross-source"))


class TestConfigFreshness:
    def test_check_returns_alerts(self):
        from config_freshness import check_config_freshness

        config_dir = Path(__file__).resolve().parent.parent.parent / "tools/cross-source"
        alerts = check_config_freshness(config_dir)
        assert len(alerts) > 0
        assert all("file" in a and "days_old" in a and "is_stale" in a for a in alerts)

    def test_scoring_config_exists(self):
        from config_freshness import check_config_freshness

        config_dir = Path(__file__).resolve().parent.parent.parent / "tools/cross-source"
        alerts = check_config_freshness(config_dir)
        files = [a["file"] for a in alerts]
        assert "scoring-config-v3.json" in files

    def test_stale_detection(self, tmp_path):
        ""
        import os
        import time

        from config_freshness import check_config_freshness


        cfg = tmp_path / "scoring-config-v3.json"
        cfg.write_text("{}")

        old_time = time.time() - 200 * 86400
        os.utime(cfg, (old_time, old_time))

        alerts = check_config_freshness(tmp_path)
        stale = [a for a in alerts if a["is_stale"]]
        assert len(stale) >= 1

    def test_fresh_not_stale(self, tmp_path):
        ""
        from config_freshness import check_config_freshness

        cfg = tmp_path / "scoring-config-v3.json"
        cfg.write_text("{}")


        alerts = check_config_freshness(tmp_path)
        stale = [a for a in alerts if a["is_stale"]]
        assert len(stale) == 0

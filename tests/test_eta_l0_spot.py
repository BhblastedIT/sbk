""



from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
_spec = importlib.util.spec_from_file_location(
    "xs_pipeline_run_eta", ROOT / "tools" / "cross-source" / "xs-pipeline-run.py"
)
xpr = importlib.util.module_from_spec(_spec)
sys.modules["xs_pipeline_run_eta"] = xpr
_spec.loader.exec_module(xpr)


def test_spot_senza_file_non_ferma_l_avvio(monkeypatch):
    monkeypatch.setattr(xpr, "eta_l0", lambda: {"voicememos": None, "calendar": time.time() - 3600})
    xpr._stampa_eta_l0()

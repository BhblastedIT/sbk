""





from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def _gd():
    spec = importlib.util.spec_from_file_location(
        "gd_l0_dimensioni",
        os.environ.get("GD_L0_SCRIPT", ROOT / "tools" / "gdrive" / "gd-l0-download.py"),
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gd_l0_dimensioni"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_il_limite_largo_vale_solo_per_i_drive_scelti(tmp_path, monkeypatch):
    gd = _gd()
    drive = [{"id": n, "name": n} for n in ("Acme - Legal", "Demo Holding", "Acme - Marketing")]

    monkeypatch.setattr(gd, "DRIVE_PIU_GRANDI", frozenset({"Acme - Legal", "Demo Holding"}))
    monkeypatch.setattr(gd, "list_shared_drives", lambda svc: drive)
    monkeypatch.setattr(gd, "list_files", lambda svc, q, drive_id=None: [{"id": f"f-{drive_id}"}])
    monkeypatch.setattr(gd, "DATA_DIR", tmp_path)
    monkeypatch.setattr(gd, "MAX_GRANDI_B", 50 * 1024 * 1024)
    limiti = {}
    monkeypatch.setattr(
        gd,
        "_download_batch",
        lambda svc, files, out, nome, acc, **o: limiti.__setitem__(files[0]["id"], o["max_size"]),
    )
    gd.run_shared_drives(
        object(), 365, False, "conto-uno", include_media=False, max_size=15 * 1024 * 1024
    )
    assert limiti == {
        "f-Acme - Legal": 50 * 1024 * 1024,
        "f-Demo Holding": 50 * 1024 * 1024,
        "f-Acme - Marketing": 15 * 1024 * 1024,
    }

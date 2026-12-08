""




from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_RADICE = Path(__file__).resolve().parents[1]
SCRIPT = Path(os.environ.get("EM_L0_SCRIPT", _RADICE / "tools/email/em-l0-download.py"))
spec = importlib.util.spec_from_file_location("em_l0_download_cestino", SCRIPT)
em = importlib.util.module_from_spec(spec)
sys.modules["em_l0_download_cestino"] = em
spec.loader.exec_module(em)


class FintoGmail:
    def __init__(self):
        self.chiamate: list[dict] = []

    def users(self):
        return self

    def messages(self):
        return self

    def list(self, **params):
        self.chiamate.append(params)
        return self

    def execute(self):
        return {"messages": [{"id": "m1"}], "resultSizeEstimate": 1}


def test_si_chiede_il_cestino_e_si_toglie_lo_spam():
    g = FintoGmail()
    assert em.list_all_ids(g, "after:2026/10/01") == ["m1"]
    p = g.chiamate[0]
    assert p["includeSpamTrash"] is True
    assert p["q"] == "after:2026/10/01 -in:spam"


def test_senza_data_resta_solo_il_filtro_dello_spam():
    g = FintoGmail()
    em.list_all_ids(g, "")
    assert g.chiamate[0]["q"] == "-in:spam"

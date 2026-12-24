""











from __future__ import annotations

import os

CHIAVE = "SB_APP_SEGNO"


_preso = ""


def prendi() -> str:
    ""

    global _preso
    if CHIAVE in os.environ:
        _preso = os.environ.pop(CHIAVE) or ""
    return _preso

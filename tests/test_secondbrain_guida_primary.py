""





import json
import os
import re
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]


def _guida(lingua: str) -> str:
    codice = (
        "import json, sb_parole as P; print(json.dumps(P.GUIDA['sezioni'], ensure_ascii=False))"
    )
    r = subprocess.run(
        [sys.executable, "-B", "-c", codice],
        cwd=RADICE / "tools" / "secondbrain",
        env={**os.environ, "SB_LINGUA": lingua, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_in_inglese_la_guida_dice_primary_e_mai_main():
    g = _guida("en")
    assert "Primary inbox" in g
    assert not re.search(r"\bMain\b", g), g


def test_in_italiano_la_guida_resta_com_era():
    g = _guida("it")
    assert "Principale" in g or "principale" in g
    assert "Primary" not in g

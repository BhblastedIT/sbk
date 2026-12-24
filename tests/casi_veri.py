""







from __future__ import annotations

import json
import os
from pathlib import Path

import pytest


def cartella() -> Path:
    if os.environ.get("SBK_CASI_VERI_DIR"):
        return Path(os.environ["SBK_CASI_VERI_DIR"])

    import sys

    tools = str(Path(__file__).resolve().parent.parent / "tools")
    if tools not in sys.path:
        sys.path.append(tools)
    import dati_propri

    return dati_propri.cartella()


def percorso(nome: str) -> Path:
    return cartella() / "tests" / f"{nome}.json"


def leggi(nome: str) -> dict | None:
    p = percorso(nome)
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def richiedi(nome: str) -> dict:
    dati = leggi(nome)
    if dati is None:
        pytest.skip(f"real cases missing: {percorso(nome)} is missing")
    return dati


def presenti(nome: str) -> bool:
    return percorso(nome).is_file()


def traduttore(nome: str):
    ""
    valori = (leggi(nome) or {}).get("valori", {})

    def v(segnaposto: str) -> str:
        return valori.get(segnaposto, segnaposto)

    return v

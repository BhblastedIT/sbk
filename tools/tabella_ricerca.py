""













from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = 1
PREDEFINITA = "sbk_chunks"
CARTELLA = Path("l3") / "vectordb"
FILE_STATO = "tabella-di-ricerca.json"
FILE_LUCCHETTO = "tabella-di-ricerca.lock"

ID_CONTENUTO = "contenuto"
ID_STABILE = "stabile"
_NOME_BUONO = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


def radice() -> Path:
    for var in ("SBK_DATA_ROOT", "SBK_DATA"):
        v = os.environ.get(var, "").strip()
        if v:
            return Path(v)

    return Path(os.environ.get("SBK_DATA_ROOT", "").strip() or Path.home() / ".sbk-data")


def cartella(r: Path | None = None) -> Path:
    return (r or radice()) / CARTELLA


def stato(r: Path | None = None) -> dict:
    ""
    try:
        d = json.loads((cartella(r) / FILE_STATO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict) or not _NOME_BUONO.match(str(d.get("tabella", ""))):
        return {}
    return d


def nome(r: Path | None = None) -> str:
    ""
    return str(stato(r).get("tabella") or PREDEFINITA)


def id_stabili(r: Path | None = None) -> bool:
    return stato(r).get("id") == ID_STABILE


@contextmanager
def lucchetto(r: Path | None = None):
    ""
    import fcntl

    c = cartella(r)
    c.mkdir(parents=True, exist_ok=True)
    with (c / FILE_LUCCHETTO).open("a") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def metti_in_uso(tabella: str, *, id: str = ID_STABILE, r: Path | None = None) -> dict:
    ""

    if not _NOME_BUONO.match(tabella):
        raise ValueError(f"invalid table name: {tabella!r}")
    if id not in (ID_CONTENUTO, ID_STABILE):
        raise ValueError(f"unknown id: {id!r}")
    c = cartella(r)
    c.mkdir(parents=True, exist_ok=True)
    nuovo = {
        "schema": SCHEMA,
        "tabella": tabella,
        "id": id,
        "precedente": nome(r),
        "scritto_il": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    tmp = c / f".{FILE_STATO}.tmp"
    tmp.write_text(json.dumps(nuovo, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, c / FILE_STATO)
    return nuovo

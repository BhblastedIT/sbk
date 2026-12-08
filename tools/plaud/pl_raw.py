""










from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def _cartella_raw() -> Path:
    ""
    try:
        from sbk_config import PLAUD_DIR

        return Path(PLAUD_DIR)

    except Exception:  # noqa: BLE001

        radice = os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data"
        return Path(radice) / "plaud" / "raw"


def load_raw_segments(source_file: str, raw_dir: Path | str | None = None) -> list[dict[str, Any]]:
    ""



    base = Path(raw_dir) if raw_dir is not None else _cartella_raw()
    path = base / source_file
    if not path.exists():
        raise FileNotFoundError(f"Transcript not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        segs = data.get("segments") or data.get("transcript") or []
    else:
        segs = data
    return list(segs)


_NAME_INDEX_CACHE: Any | None = None
_NAME_INDEX_TRIED = False


def get_name_index() -> Any | None:
    ""
    global _NAME_INDEX_CACHE, _NAME_INDEX_TRIED
    if _NAME_INDEX_TRIED:
        return _NAME_INDEX_CACHE
    try:
        from tools.plaud.pl_name_index import load_or_build
    except ImportError:
        from pl_name_index import load_or_build  # type: ignore[no-redef]
    _NAME_INDEX_TRIED = True
    try:
        _NAME_INDEX_CACHE = load_or_build()

    except Exception:  # noqa: BLE001
        _NAME_INDEX_CACHE = None
    return _NAME_INDEX_CACHE


def reset_name_index_cache() -> None:
    ""
    global _NAME_INDEX_CACHE, _NAME_INDEX_TRIED
    _NAME_INDEX_CACHE = None
    _NAME_INDEX_TRIED = False

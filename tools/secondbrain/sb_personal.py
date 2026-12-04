""



















from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path


CARTELLA = ("personal", "features")


def radice_dati() -> Path:
    ""


    config = sys.modules.get("sbk_config")
    if config is not None and getattr(config, "DATA_ROOT", None) is not None:
        return Path(config.DATA_ROOT)
    return Path(os.environ.get("SBK_DATA_ROOT", str(Path.home() / ".sbk-data")))


def cartella() -> Path:
    ""
    return radice_dati().joinpath(*CARTELLA)


def personali(schema: str, accanto: Path) -> tuple[list[Path], list[Path]]:
    ""


    dove = cartella()
    if not dove.is_dir():
        return [], []
    nomi = {f.name for f in Path(accanto).glob(schema)}
    suoi = sorted(f for f in dove.glob(schema) if f.is_file())
    return [f for f in suoi if f.name not in nomi], [f for f in suoi if f.name in nomi]


def carica(percorso: Path):
    ""


    percorso = Path(percorso)
    gia = sys.modules.get(percorso.stem)
    if gia is not None and getattr(gia, "__file__", None) == str(percorso):
        return gia
    if str(percorso.parent) not in sys.path:
        sys.path.append(str(percorso.parent))
    spec = importlib.util.spec_from_file_location(percorso.stem, percorso)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[percorso.stem] = modulo
    try:
        spec.loader.exec_module(modulo)
    except BaseException:
        sys.modules.pop(percorso.stem, None)
        raise
    return modulo

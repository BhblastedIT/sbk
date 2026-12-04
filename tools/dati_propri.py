#!/usr/bin/env python3
""


































from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any



_MOTORE = str(Path(__file__).resolve().parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
import sb_personal


_SOTTOCARTELLA = Path("common") / "private"


_CACHE: dict[str, dict[str, Any] | None] = {}

_AVVISATI: set[str] = set()


def cartella() -> Path:
    ""



    esplicita = os.environ.get("SBK_PRIVATE_DIR")
    if esplicita:
        return Path(esplicita).expanduser()

    radice = os.environ.get("SBK_DATA_ROOT") or str(Path.home() / ".sbk-data")
    propri = Path(radice).expanduser() / _SOTTOCARTELLA
    if propri.is_dir():
        return propri
    return sb_personal.cartella_dati()


def percorso(nome: str) -> Path:
    ""
    return cartella() / nome


def _avvisa(chiave_avviso: str, messaggio: str) -> None:
    if chiave_avviso in _AVVISATI:
        return
    _AVVISATI.add(chiave_avviso)
    try:
        sys.stderr.write("dati_propri: " + messaggio + "\n")

    except Exception:  # noqa: BLE001
        pass


def _leggi_file(file: Path) -> dict[str, Any] | None:
    nome = str(file)
    if nome in _CACHE:
        return _CACHE[nome]
    dati: dict[str, Any] | None = None
    try:
        if not file.is_file():
            _avvisa(
                "file:" + nome,
                "missing file " + nome + " (using the default value)",
            )
        else:
            caricato = json.loads(file.read_text(encoding="utf-8"))
            if isinstance(caricato, dict):
                dati = caricato
            else:
                _avvisa(
                    "forma:" + nome,
                    "file " + nome + " does not hold a JSON object (using the default)",
                )

    except Exception as exc:  # noqa: BLE001
        tipo = type(exc).__name__
        _avvisa(
            "errore:" + nome,
            "cannot read file " + nome + " (" + tipo + "), using the default",
        )
        dati = None
    _CACHE[nome] = dati
    return dati


def carica(modulo: str, chiave: str, predefinito: Any) -> Any:
    ""
    file = cartella() / (modulo + ".json")
    dati = _leggi_file(file)
    if dati is None:
        return predefinito
    if chiave not in dati:
        _avvisa(
            "chiave:" + str(file) + ":" + chiave,
            "file " + str(file) + " has no key " + chiave,
        )
        return predefinito

    return copy.deepcopy(dati[chiave])


def dimentica() -> None:
    ""
    _CACHE.clear()
    _AVVISATI.clear()




_RE_CARICA = re.compile(r"""dati_propri\.carica\(\s*["']([^"']+)["']\s*,\s*["']([^"']+)["']""")
_RE_PERCORSO = re.compile(r"""dati_propri\.percorso\(\s*["']([^"']+)["']""")
_CARTELLE_CODICE = ("tools",)
_SALTA = {".venv", "node_modules", "__pycache__", ".git"}


def _radice_repo() -> Path:
    return Path(__file__).resolve().parent.parent


def attesi(radice: Path | None = None) -> tuple[dict[str, set[str]], set[str]]:
    ""
    radice = radice or _radice_repo()
    chiavi: dict[str, set[str]] = {}
    interi: set[str] = set()
    for nome_cartella in _CARTELLE_CODICE:
        base = radice / nome_cartella
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in _SALTA]
            for nome in filenames:
                if not nome.endswith(".py") or nome == "dati_propri.py":
                    continue
                try:
                    testo = (Path(dirpath) / nome).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if "dati_propri" not in testo:
                    continue
                for modulo, chiave in _RE_CARICA.findall(testo):
                    chiavi.setdefault(modulo, set()).add(chiave)
                for file in _RE_PERCORSO.findall(testo):
                    interi.add(file)
    return chiavi, interi


def controlla(radice: Path | None = None) -> int:
    ""
    chiavi, interi = attesi(radice)
    base = cartella()
    print("folder: " + str(base))
    manca = "MISSING"
    mancanti: list[str] = []
    for modulo in sorted(chiavi):
        file = base / (modulo + ".json")
        presenti: set[str] = set()
        stato = "present"
        if not file.is_file():
            stato = manca
        else:
            try:
                caricato = json.loads(file.read_text(encoding="utf-8"))
                presenti = set(caricato) if isinstance(caricato, dict) else set()
            except Exception:  # noqa: BLE001
                stato = "UNREADABLE"
        print("file " + modulo + ".json: " + stato)
        for chiave in sorted(chiavi[modulo]):
            ok = chiave in presenti
            if not ok:
                mancanti.append(modulo + ".json:" + chiave)
            print("  " + chiave + ": " + ("ok" if ok else manca))
    for nome in sorted(interi):
        ok = (base / nome).is_file()
        if not ok:
            mancanti.append(nome)
        print("whole file " + nome + ": " + ("ok" if ok else manca))
    n_chiavi = str(sum(len(v) for v in chiavi.values()))
    n_file, n_interi, n_mancano = str(len(chiavi)), str(len(interi)), str(len(mancanti))
    print(
        f"expected: {n_chiavi} keys in {n_file} files, {n_interi} whole files; missing: {n_mancano}"
    )
    return 1 if mancanti else 0


def _main(argv: list[str]) -> int:
    if "--controlla" in argv:
        return controlla()
    print("usage: " + "python3 -B tools/dati_propri.py --controlla")
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))

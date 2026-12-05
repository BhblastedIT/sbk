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


_PROBLEMI: dict[str, tuple[str, str]] = {}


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


def _leggi_file(file: Path, avvisa_se_manca: bool = True) -> dict[str, Any] | None:
    ""


    nome = str(file)
    if nome not in _CACHE:
        dati: dict[str, Any] | None = None
        try:
            if not file.is_file():
                _PROBLEMI[nome] = (
                    "file:" + nome,
                    "missing file " + nome + " (using the default value)",
                )
            else:
                caricato = json.loads(file.read_text(encoding="utf-8"))
                if isinstance(caricato, dict):
                    dati = caricato
                else:
                    _PROBLEMI[nome] = (
                        "forma:" + nome,
                        "file " + nome + " does not hold a JSON object (using the default)",
                    )

        except Exception as exc:  # noqa: BLE001
            tipo = type(exc).__name__
            _PROBLEMI[nome] = (
                "errore:" + nome,
                "cannot read file " + nome + " (" + tipo + "), using the default",
            )
            dati = None
        _CACHE[nome] = dati
    problema = _PROBLEMI.get(nome)
    if problema is not None and (avvisa_se_manca or not problema[0].startswith("file:")):
        _avvisa(problema[0], problema[1])
    return _CACHE[nome]


def carica(modulo: str, chiave: str, predefinito: Any, *, facoltativa: bool = False) -> Any:
    ""



    file = cartella() / (modulo + ".json")
    dati = _leggi_file(file, avvisa_se_manca=not facoltativa)
    if dati is None:
        return predefinito
    if chiave not in dati:
        if facoltativa:
            return predefinito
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
    _PROBLEMI.clear()




_RE_CARICA = re.compile(r"""dati_propri\.carica\(\s*["']([^"']+)["']\s*,\s*["']([^"']+)["']""")
_RE_PERCORSO = re.compile(r"""dati_propri\.percorso\(\s*["']([^"']+)["']""")

_RE_FACOLTATIVA = re.compile(r"\bfacoltativa\s*=\s*True\b")

_MAX_CHIAMATA = 4000
_APRE = "([{"
_CHIUDE = ")]}"
_CARTELLE_CODICE = ("tools",)
_SALTA = {".venv", "node_modules", "__pycache__", ".git"}


def _radice_repo() -> Path:
    return Path(__file__).resolve().parent.parent


def _resto_chiamata(testo: str, da: int) -> str:
    ""


    profondita = 1
    fine = min(len(testo), da + _MAX_CHIAMATA)
    virgolette = ""
    i = da
    while i < fine:
        c = testo[i]
        if virgolette:
            if c == "\\":
                i += 1
            elif c == virgolette:
                virgolette = ""
        elif c in "\"'":
            virgolette = c
        elif c == "#":
            a_capo = testo.find("\n", i, fine)
            i = fine if a_capo < 0 else a_capo
            continue
        elif c in _APRE:
            profondita += 1
        elif c in _CHIUDE:
            profondita -= 1
            if profondita == 0:
                return testo[da:i]
        i += 1
    return testo[da:fine]


def _chiamate(
    radice: Path | None = None,
) -> tuple[dict[str, set[str]], set[str], dict[str, set[str]]]:
    ""



    radice = radice or _radice_repo()
    chiavi: dict[str, set[str]] = {}
    interi: set[str] = set()
    con_parola: set[tuple[str, str]] = set()
    senza_parola: set[tuple[str, str]] = set()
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
                for trovata in _RE_CARICA.finditer(testo):
                    modulo, chiave = trovata.group(1), trovata.group(2)
                    chiavi.setdefault(modulo, set()).add(chiave)
                    if _RE_FACOLTATIVA.search(_resto_chiamata(testo, trovata.end())):
                        con_parola.add((modulo, chiave))
                    else:
                        senza_parola.add((modulo, chiave))
                for file in _RE_PERCORSO.findall(testo):
                    interi.add(file)
    facoltative: dict[str, set[str]] = {}
    for modulo, chiave in con_parola - senza_parola:
        facoltative.setdefault(modulo, set()).add(chiave)
    return chiavi, interi, facoltative


def attesi(radice: Path | None = None) -> tuple[dict[str, set[str]], set[str]]:
    ""

    chiavi, interi, _ = _chiamate(radice)
    return chiavi, interi


def facoltative(radice: Path | None = None) -> dict[str, set[str]]:
    ""
    return _chiamate(radice)[2]


def controlla(radice: Path | None = None) -> int:
    ""



    chiavi, interi, facolt = _chiamate(radice)
    base = cartella()
    print("folder: " + str(base))
    manca = "MISSING"
    non_scritta = "optional, not written"
    mancanti: list[str] = []
    for modulo in sorted(chiavi):
        file = base / (modulo + ".json")
        presenti: set[str] = set()
        stato = "present"
        facoltative_qui = facolt.get(modulo, set())
        rotto = False
        if not file.is_file():
            stato = manca
            if chiavi[modulo] <= facoltative_qui:
                stato = "not written, optional keys only"
        else:
            try:
                caricato = json.loads(file.read_text(encoding="utf-8"))
                presenti = set(caricato) if isinstance(caricato, dict) else set()
                rotto = not isinstance(caricato, dict)
            except Exception:  # noqa: BLE001
                stato = "UNREADABLE"
                rotto = True
        print("file " + modulo + ".json: " + stato)
        for chiave in sorted(chiavi[modulo]):
            ok = chiave in presenti
            if not ok and chiave in facoltative_qui and not rotto:
                print("  " + chiave + ": " + non_scritta)
                continue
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

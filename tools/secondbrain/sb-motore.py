#!/usr/bin/env python3
"""Entry point of the SecondBrain app's back end: the app runs it with a section and arguments (cose, pagine,
inspiration, plaud, agente) and gets JSON back; any other command goes to sb-app.py.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import sys
import unicodedata
from pathlib import Path

QUI = Path(__file__).resolve().parent


def _estensioni() -> list:
    """The command modules: every `sb_comandi_<name>.py` next to this file, then the ones in the personal folder of
    whoever installs (`sb_personal.py`), each in name order: pairs (module, personal). This file never names them. A
    module that doesn't load doesn't stop the others: its command goes on to the full engine, which says in words that
    it isn't there."""
    if str(QUI) not in sys.path:
        sys.path.insert(0, str(QUI))
    out = []
    try:
        import sb_personal

        suoi = sb_personal.personali("sb_comandi_*.py", QUI)[0]
    except Exception:  # noqa: BLE001 -- without the personal-folder file, only the modules next to this file
        suoi = []
    for f in sorted(QUI.glob("sb_comandi_*.py")) + suoi:
        personale = f.parent != QUI
        try:
            with _zitto(personale):
                out.append(
                    (
                        sb_personal.carica(f) if personale else importlib.import_module(f.stem),
                        personale,
                    )
                )
        except (Exception, SystemExit):  # noqa: BLE001 -- the full engine says it, and tries again
            continue
    return out


def _zitto(personale: bool):
    """While a personal module loads and registers, what it prints goes to stderr, not in front of the response JSON
    (`sb_personal.zitto`). A module next to this file is left as it was."""
    if not personale:
        return contextlib.nullcontext()
    import sb_personal

    return sb_personal.zitto()


def _saltato(modulo, quando: str, personale: bool = True, **altro) -> None:
    """A module, or one of its commands, that the quick engine skips: it goes in `sb_personal.SALTATI`, and sb-app.py,
    which starts later in the same process, says it in the missing command and in the state."""
    try:
        import sb_personal

        sb_personal.SALTATI.append(
            sb_personal.guasto(modulo.__file__, "comandi", quando, personale=personale, **altro)
        )
    except Exception:  # noqa: BLE001 -- without the personal-folder file it isn't said, but nothing falls
        pass


def _comandi_veloci() -> dict[str, list]:
    """Command name -> the functions of the command modules that serve it, in the order they register. Each one gets
    `argv` and returns the exit code, or None if the command isn't its own and goes on.

    A module that breaks while registering is skipped whole and the others answer. A personal module that registers
    even one name it can't take (an engine name or one of a module next to this file, in either of the two paths,
    `sb_personal.nomi_presi`; one taken by a personal module before it; empty or with spaces) loses all its quick
    commands, as it loses its groups in the app. Every skip is said by `_saltato`."""
    comandi: dict[str, list] = {}
    #: who registered each name; the taken names are read only if a personal module registers
    chi: dict[str, str] = {}
    presi: dict[str, str] | None = None
    moduli = _estensioni()

    for modulo, personale in moduli:
        fai = getattr(modulo, "registra_veloci", None)
        if not callable(fai):
            continue
        suoi: dict[str, list] = {}

        def registra(nome: str, funzione, suoi=suoi) -> None:
            suoi.setdefault(nome, []).append(funzione)

        try:
            with _zitto(personale):
                fai(registra)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            _saltato(modulo, "registra", e=e, personale=personale)
            continue
        dove = modulo.__file__ if personale else Path(modulo.__file__).name
        if personale and suoi:
            import sb_personal

            if presi is None:
                presi = sb_personal.nomi_presi([m for m, p in moduli if not p], QUI)
            fuori = [
                [n, None if not sb_personal.nome_valido(n) else presi.get(n, chi.get(n))]
                for n in suoi
                if not sb_personal.nome_valido(n) or n in presi or n in chi
            ]
            if fuori:
                _saltato(modulo, "preso", presi=fuori, fuori=list(suoi), via="veloce")
                continue
        for nome, funzioni in suoi.items():
            chi.setdefault(nome, dove)
            comandi.setdefault(nome, []).extend(funzioni)
    return comandi


def _veloce(argv: list[str]) -> int | None:
    ""
    if argv[1:2] == ["agente"]:


        sys.path.insert(0, str(QUI))
        import sb_agente

        testo = unicodedata.normalize("NFC", argv[2]) if len(argv) > 2 else ""
        print(json.dumps(sb_agente.apri(testo), ensure_ascii=False))
        return 0
    if argv[1:2] == ["pagine"]:
        sys.path.insert(0, str(QUI))
        import sb_pagine

        print(
            json.dumps(sb_pagine.per_app("--rileggi" in argv[2:]), ensure_ascii=False, default=str)
        )
        return 0
    if argv[1:2] == ["inspiration"]:
        sys.path.insert(0, str(QUI))
        if argv[2:]:

            import sb_inspiration_azioni




            argv = [unicodedata.normalize("NFC", a) for a in argv]

            print(
                json.dumps(sb_inspiration_azioni.esegui(argv[2:]), ensure_ascii=False, default=str)
            )
            return 0
        import sb_inspiration

        print(json.dumps(sb_inspiration.per_app(), ensure_ascii=False, default=str))
        return 0
    if argv[1:2] == ["plaud"]:

        sys.path.insert(0, str(QUI))
        import sb_plaud

        print(json.dumps(sb_plaud.per_app(), ensure_ascii=False, default=str))
        return 0
    if argv[1:2] == ["cose"]:



        argv = [unicodedata.normalize("NFC", a) for a in argv]

        sys.path.insert(0, str(QUI))



        import sb_attivita

        if argv[2:3] and argv[2].startswith("voce"):

            import sb_attivita_voce

            risposta = sb_attivita_voce.esegui(argv[2:])
        else:
            risposta = sb_attivita.esegui(argv[2:])
        sys.stdout.buffer.write(sb_attivita.json_per_app(risposta) + b"\n")
        sys.stdout.buffer.flush()
        return 0
    # last, the commands of the command modules (`_comandi_veloci`); a command nobody takes goes to the full engine
    for fai in _comandi_veloci().get(argv[1] if len(argv) > 1 else "", ()):
        esito = fai(argv)
        if esito is not None:
            return esito
    return None


def main() -> int:
    esito = _veloce(sys.argv)
    if esito is not None:
        return esito
    spec = importlib.util.spec_from_file_location("sb_app", QUI / "sb-app.py")
    mod = importlib.util.module_from_spec(spec)

    sys.modules["sb_app"] = mod
    spec.loader.exec_module(mod)
    return mod.main()


if __name__ == "__main__":
    sys.exit(main())

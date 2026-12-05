#!/usr/bin/env python3
""



















from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dati_propri  # noqa: E402


_MOTORE = str(Path(__file__).resolve().parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)








def principale() -> str:
    ""




    valore = dati_propri.carica("titolare", "PRINCIPALE", "", facoltativa=True)
    if not isinstance(valore, str):
        sys.stderr.write(
            "titolare: PRINCIPALE in titolare.json is not a string, using the first mailbox\n"
        )
        return ""
    return valore


def caselle() -> dict[str, str]:
    ""


    valore = dati_propri.carica("titolare", "CASELLE", {})
    if not isinstance(valore, dict):
        sys.stderr.write(
            "titolare: CASELLE in titolare.json is not a dictionary, no mailbox\n"
        )
        return {}
    return valore


def casella(nome: str | None = None) -> str:
    ""






    tutte = caselle()
    if not tutte:


        file = str(dati_propri.cartella() / "titolare.json")
        sys.stderr.write(
            "titolare: no mailbox. Write the key CASELLE ({name: mailbox}) in the file "
            + file
            + "\n"
        )
        return ""
    if nome is None:
        nome = principale() or next(iter(tutte), "")
    valore = tutte.get(nome, "")
    if not valore:
        sys.stderr.write(
            "titolare: missing mailbox «" + nome + "» (titolare.json in your own data)\n"
        )
    return valore


if __name__ == "__main__":
    print(casella(sys.argv[1] if len(sys.argv) > 1 else None), end="")

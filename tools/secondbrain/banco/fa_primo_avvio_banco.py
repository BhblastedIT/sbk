#!/usr/bin/env python3
""
















from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
MOTORE = QUI.parent
TOOLS = MOTORE.parent
for p in (str(TOOLS), str(MOTORE)):
    if p not in sys.path:
        sys.path.insert(0, p)

RISPOSTE = {
    "nome_intero": "Alex Demo",
    "soprannome": "Lex",
    "alias": ["Alessandro Demo"],
    "caselle": {"lavoro": "alex@example.com", "casa": "alex.demo@example.org"},
    "principale": "lavoro",
    "domini": ["example.com"],
}
SBAGLIATE = {"caselle": {"lavoro": "alex-at-example"}, "alias": ["Alessandro Demo"]}


def _campi(risposte: dict) -> dict:
    ""
    testi, righe, caselle = {}, {}, {}
    for k, v in risposte.items():
        if isinstance(v, dict):
            caselle[k] = [[n, a] for n, a in v.items()]
        elif isinstance(v, list):
            righe[k] = list(v)
        else:
            testi[k] = v
    return {"testi": testi, "righe": righe, "caselle": caselle}


def _file(cartella: Path, risposte: dict) -> str:
    ""
    fd, p = tempfile.mkstemp(suffix=".json", dir=cartella)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(risposte, f)
    return p


def una_lingua(lingua: str) -> dict[str, dict]:
    os.environ["SB_LINGUA"] = lingua
    import dati_propri
    import sb_primo_avvio as V

    out = {}
    with tempfile.TemporaryDirectory() as t:
        base = Path(t)
        propri = base / "propri"
        propri.mkdir()
        os.environ["SBK_PRIVATE_DIR"] = str(propri)
        dati_propri.dimentica()
        vuoto = V.esegui("stato")
        out["vuoto"] = {"stato": vuoto, "piano": None, "errori": None, **_campi({})}
        errori = V.esegui("a-secco", _file(base, SBAGLIATE))
        out["errori"] = {
            "stato": vuoto,
            "piano": None,
            "errori": errori.get("errori"),
            **_campi(SBAGLIATE),
        }
        V.esegui("salva", _file(base, RISPOSTE))
        altre = dict(RISPOSTE, nome_intero="Alex Altro")
        diverse = V.esegui("salva", _file(base, altre))
        stato_pieno = V.esegui("stato")
        out["diverse"] = {"stato": stato_pieno, "piano": diverse, "errori": None, **_campi(altre)}
        out["sola-lettura"] = {
            "stato": dict(stato_pieno, scrive=False),
            "piano": None,
            "errori": None,
            **_campi({}),
        }
        dati_propri.dimentica()
    return out


def main() -> int:
    for lingua in ("it", "en"):
        for nome, dati in una_lingua(lingua).items():
            (QUI / f"primo-avvio-{nome}.{lingua}.json").write_text(
                json.dumps(dati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(f"primo-avvio-{nome}.{lingua}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

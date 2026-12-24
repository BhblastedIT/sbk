#!/usr/bin/env python3
""




















from __future__ import annotations

import importlib
import sys
from pathlib import Path

_QUI = Path(__file__).resolve().parent
if str(_QUI) not in sys.path:
    sys.path.append(str(_QUI))

_MOTORE = str(_QUI / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import L


PORTACHIAVI_POSTA = "sbk-gmail"


def _accesso_attaccato():
    ""
    for f in sorted(_QUI.glob("google_accesso_*.py")):
        return importlib.import_module(f.stem)
    return None


ATTACCATO = _accesso_attaccato()


def attaccato() -> bool:
    ""
    return ATTACCATO is not None


def chiave() -> str:
    ""
    if ATTACCATO is None:
        return ""
    return ATTACCATO.chiave()


def della_casella(casella: str, permessi: list[str]):
    ""
    if ATTACCATO is None:
        return None
    return ATTACCATO.della_casella(casella, permessi)


def credenziali(
    casella: str,
    permessi: list[str],
    *,
    chiave: str | None = None,
    radice: Path | None = None,
    portachiavi: str = PORTACHIAVI_POSTA,
):
    ""



    if ATTACCATO is not None:
        return ATTACCATO.credenziali(casella, permessi, chiave=chiave, radice=radice)
    if not casella:
        raise SystemExit(
            L(
                "manca la casella per le credenziali di Google: nessun login senza una casella",
                "no mailbox for the Google credentials: no login without a mailbox",
            )
        )
    return _login(casella, list(permessi), portachiavi)



COMANDI_DI_LOGIN = {
    PORTACHIAVI_POSTA: "uv run python tools/email/em-l0-auth.py <label>",
    "sbk-gdrive": "python3 tools/gdrive/gd-l0-auth.py --account <label>",
}

CARTELLE_DEI_LOGIN = {"sbk-ga": "analytics", "sbk-gsc": "gsc"}

ETICHETTA_DI_PARTENZA = "default"


def _login(casella: str, permessi: list[str], portachiavi: str):
    ""
    import google_oauth

    if portachiavi.startswith(PORTACHIAVI_POSTA):
        etichetta, _indirizzo = google_oauth.gmail_label(casella)
        try:
            return google_oauth.credentials(portachiavi, etichetta, permessi)
        except google_oauth.NoLogin as e:
            raise SystemExit(_manca_il_login(portachiavi, [etichetta])) from e

    provate: list[str] = []
    for etichetta in _etichette(google_oauth, casella, portachiavi):
        provate.append(etichetta)
        try:
            return google_oauth.credentials(portachiavi, etichetta, permessi)
        except google_oauth.NoLogin:
            continue
    raise SystemExit(_manca_il_login(portachiavi, provate))


def _etichette(google_oauth, casella: str, portachiavi: str):
    ""


    viste: set[str] = set()
    for etichetta in _in_ordine(google_oauth, casella, portachiavi):
        if etichetta and etichetta not in viste:
            viste.add(etichetta)
            yield etichetta


def _in_ordine(google_oauth, casella: str, portachiavi: str):
    yield casella
    try:
        della_posta = google_oauth.gmail_label(casella)[0]
    except (SystemExit, Exception):  # noqa: BLE001
        della_posta = ""
    yield della_posta
    cartella = CARTELLE_DEI_LOGIN.get(portachiavi)
    if cartella:
        yield from _etichette_scritte(cartella)
    yield ETICHETTA_DI_PARTENZA


def _etichette_scritte(cartella: str) -> list[str]:
    ""
    import json

    try:
        import sbk_config

        testo = (sbk_config.DATA_ROOT / cartella / "accounts.json").read_text(encoding="utf-8")
        return [str(k) for k in json.loads(testo)]
    except (OSError, ValueError, TypeError, ImportError, AttributeError):
        return []


def _manca_il_login(portachiavi: str, provate: list[str]) -> str:
    ""
    cercati = ", ".join(f"{portachiavi}/{e}" for e in provate)
    comando = COMANDI_DI_LOGIN.get(portachiavi, "")
    if comando:
        return L(
            f"manca il login di Google: nessuno salvato come {cercati}. Fallo con: {comando}",
            f"no Google login: none stored as {cercati}. Sign in with: {comando}",
        )
    return L(
        f"manca il login di Google: nessuno salvato come {cercati}",
        f"no Google login: none stored as {cercati}",
    )

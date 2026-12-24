""








from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from controlli import Esito, nota_di_errore, peggiore, registra_tipo, stato_http  # noqa: E402

TOOLS = Path(__file__).resolve().parents[1]


def _scaricatore():
    nome = "ca_l0_download"
    mod = sys.modules.get(nome)
    if mod is None:
        spec = importlib.util.spec_from_file_location(
            nome, TOOLS / "calendar" / "ca-l0-download.py"
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nome] = mod
        spec.loader.exec_module(mod)
    return mod


def gettoni(cartella: Path) -> dict[str, dict[str, str]]:
    ""
    out: dict[str, dict[str, str]] = {}
    if not cartella.is_dir():
        return out
    for f in sorted(cartella.glob("*/sync-tokens.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d:
            out[f.parent.name] = {str(k): str(v) for k, v in d.items() if v}
    return out


def controlla(
    sorgente,
    cursore: dict,
    *,
    cartella: Path | None = None,
    servizio_per: Callable | None = None,
    **_contesto,
) -> Esito:
    if cartella is None or servizio_per is None:
        mod = _scaricatore()
        cartella = cartella or mod.CALENDARS_DIR
        if servizio_per is None:
            indirizzi = mod.get_known_accounts()

            def servizio_per(casella: str):
                return mod.get_calendar_service(
                    casella, indirizzi.get(casella, ""), senza_login=True
                )

    tutti = gettoni(cartella)
    calendari = sum(len(v) for v in tutti.values())
    if not calendari:
        return Esito("errore", errore="manca_il_cursore", conti={"calendari": 0})
    cambiati = 0
    scaduti = 0
    errori: list[str] = []
    for casella, tokens in tutti.items():
        try:
            svc = servizio_per(casella)
        except Exception as e:  # noqa: BLE001
            errori.append(nota_di_errore(e))
            continue
        for cal, token in tokens.items():
            try:
                r = svc.events().list(calendarId=cal, syncToken=token, maxResults=1).execute()
            except Exception as e:  # noqa: BLE001
                if stato_http(e) == 410:
                    scaduti += 1
                    continue
                errori.append(nota_di_errore(e))
                continue
            if r.get("items") or r.get("nextPageToken"):
                cambiati += 1
    conti = {
        "calendari": calendari,
        "cambiati": cambiati,
        "scaduti": scaduti,
        "errori": len(errori),
    }
    if cambiati or scaduti:
        return Esito(
            "cursore_scaduto" if scaduti and not cambiati else "nuovi",
            nuovi=cambiati + scaduti,
            conti=conti,
        )
    if errori:
        return Esito(peggiore(errori), conti=conti)
    return Esito("niente_di_nuovo", conti=conti)


registra_tipo("calendario", controlla)

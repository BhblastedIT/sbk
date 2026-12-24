#!/usr/bin/env python3
""
















from __future__ import annotations

import calendar
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


_TOOLS_TITOLARE = str(Path(__file__).resolve().parents[1])
if _TOOLS_TITOLARE not in sys.path:
    sys.path.append(_TOOLS_TITOLARE)
import titolare  # noqa: E402
from sb_forma import coppie
from sb_lingua import Coppie, L, inglese, scegli

sys.path.append(str(Path(__file__).resolve().parents[1]))
import dati_propri  # noqa: E402



SETTIMANA = 7


FUSO = ZoneInfo(os.environ.get("SB_COSE_FUSO", titolare.fuso() or "UTC"))

VELOCE = 30


_MESI: Coppie = {"voci": coppie("mesi")}
MESI = scegli(_MESI)["voci"]
_GIORNI: Coppie = {"voci": coppie("giorni")}
GIORNI = scegli(_GIORNI)["voci"]







_AREE_FORMA: Coppie = {"G-": ("Aspettano te", "Waiting on you")}
AREE_FORMA = scegli(_AREE_FORMA)
AREE = {"A1": "Area 1", "A2": "Area 2"}
AREE_DESCRIZIONE = {"Area 1": "Area 1", "Area 2": "Area 2"}




AREE_PERSONALI = tuple(dati_propri.carica("sb_cose", "AREE_PERSONALI", [], facoltativa=True) or ())






_TESTI: Coppie = {
    "data_oggi": ("Oggi", "Today"),
    "area_altro": ("Altro", "Other"),
    "data_domani": ("Domani, {giorno}", "Tomorrow, {giorno}"),
    "data_lunedi": ("Lunedì {numero}", "Monday {numero}"),
    "data_settimana": ("Fra una settimana, {giorno}", "In a week, {giorno}"),
    "data_mese": ("Fra un mese, {data}", "In a month, {data}"),
    "scadeva": ("scadeva {giorno}", "was due {giorno}"),
    "aiuto_scadeva": (
        "Doveva essere fatta entro {giorno}. La data non è più stata spostata.",
        "It was meant to be done by {giorno}. The date has not been moved since.",
    ),
    "scaduta_da": ("scaduta da {n} giorni", "overdue by {n} days"),
    "scaduta_ieri": ("scaduta ieri", "overdue since yesterday"),
    "aiuto_scaduta": (
        "Doveva essere fatta entro {giorno}.",
        "It was meant to be done by {giorno}.",
    ),
    "scade_oggi": ("oggi", "today"),
    "scade_domani": ("domani", "tomorrow"),
    "aiuto_scade": ("Scade {quando}.", "Due {quando}."),
    "errore_giorno": ("Quel giorno non l'ho capito.", "I did not understand that day."),
}
TESTI: dict[str, str] = scegli(_TESTI)


class Errore(Exception):
    ""

    def __init__(self, chiave: str, dettaglio: str = ""):
        super().__init__(chiave)
        self.chiave = chiave
        self.dettaglio = dettaglio





def _adesso() -> datetime:
    ""
    fissa = os.environ.get("SB_COSE_ADESSO")
    if not fissa:
        return datetime.now(FUSO).replace(tzinfo=None)
    d = datetime.fromisoformat(fissa)
    return d.astimezone(FUSO).replace(tzinfo=None) if d.tzinfo else d


def _da_ms(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, FUSO).replace(tzinfo=None)


def _in_ms(d: datetime) -> int:
    return int(d.replace(tzinfo=FUSO).timestamp() * 1000)





def _scadenza(t: dict) -> datetime | None:
    return _da_ms(t["due_date"]) if t.get("due_date") else None


def _giorni(t: dict, oggi: datetime) -> int | None:
    ""
    d = _scadenza(t)
    return None if d is None else (oggi.date() - d.date()).days


def _ferma(t: dict, oggi: datetime) -> bool:
    g = _giorni(t, oggi)
    return g is not None and g > SETTIMANA





def _data_lunga(d: datetime, oggi: datetime) -> str:
    ""
    s = L(f"{'1°' if d.day == 1 else d.day} {MESI[d.month - 1]}", f"{MESI[d.month - 1]} {d.day}")
    return s if d.year == oggi.year else f"{s} {d.year}"


def _il(d: datetime, oggi: datetime) -> str:
    ""
    return (L("l'", "") if d.day in (8, 11) else L("il ", "")) + _data_lunga(d, oggi)


def _quando_parole(d: datetime, oggi: datetime) -> str:
    ""
    g = (d.date() - oggi.date()).days
    if g == 0:
        return TESTI["scade_oggi"]
    if g == 1:
        return TESTI["scade_domani"]
    if 2 <= g <= 6:
        return f"{GIORNI[d.weekday()]} {d.day}"
    return _il(d, oggi)


def _frase_scadenza(t: dict, oggi: datetime) -> tuple[str, str, str]:
    ""
    g = _giorni(t, oggi)
    d = _scadenza(t)
    if g is None or d is None:
        return "", "vuota", ""
    il = _il(d, oggi)
    if g > SETTIMANA:
        return (
            TESTI["scadeva"].format(giorno=il),
            "spenta",
            TESTI["aiuto_scadeva"].format(giorno=il),
        )
    if g > 1:
        return TESTI["scaduta_da"].format(n=g), "allarme", TESTI["aiuto_scaduta"].format(giorno=il)
    if g == 1:
        return TESTI["scaduta_ieri"], "allarme", TESTI["aiuto_scaduta"].format(giorno=il)
    aiuto = TESTI["aiuto_scade"].format(quando=_quando_parole(d, oggi))
    if g == 0:
        return TESTI["scade_oggi"], "allarme", aiuto
    if g == -1:
        return TESTI["scade_domani"], "piana", aiuto
    if g >= -6:
        return GIORNI[d.weekday()], "piana", aiuto
    return il, "piana", aiuto


_CODICE = re.compile(r"^\s*\[([^\]]+)\]\s*")
_AREA = re.compile(r"Area:\s*([^·\n]+)")


def _titolo(nome: str) -> str:
    ""
    pulito = _CODICE.sub("", nome).replace("**", "").replace("`", "").strip()
    return pulito[:1].upper() + pulito[1:] if pulito else nome


def _area(t: dict) -> str:
    m = _CODICE.match(t.get("name") or "")
    if m:
        codice = m.group(1)
        for inizio, nome in AREE_FORMA.items():
            if codice.startswith(inizio):
                return nome
        sigla = re.match(r"[A-Za-z]+", codice)
        if sigla and sigla.group(0).upper() in AREE:
            return AREE[sigla.group(0).upper()]
    a = _AREA.search(t.get("description") or "")
    if a:
        return AREE_DESCRIZIONE.get(a.group(1).strip(), TESTI["area_altro"])
    return TESTI["area_altro"]


_PALLINI = re.compile("[\U0001f7e0-\U0001f7eb\U0001f534\U0001f535\u26aa\u26ab]\\s*")





def _scelte_data(oggi: datetime) -> list[dict]:
    ""
    domani = oggi + timedelta(days=1)
    settimana = oggi + timedelta(days=7)
    lunedi = oggi + timedelta(days=(7 - oggi.weekday()) or 7)
    mese = _da_ms(_quando("mese", oggi))
    scelte = [
        {"id": "oggi", "nome": TESTI["data_oggi"]},
        {
            "id": "domani",
            "nome": TESTI["data_domani"].format(giorno=f"{GIORNI[domani.weekday()]} {domani.day}"),
        },
    ]
    if lunedi.date() not in (domani.date(), settimana.date()):
        scelte.append({"id": "lunedi", "nome": TESTI["data_lunedi"].format(numero=lunedi.day)})
    scelte.append(
        {
            "id": "settimana",
            "nome": TESTI["data_settimana"].format(
                giorno=f"{GIORNI[settimana.weekday()]} {settimana.day}"
            ),
        }
    )
    scelte.append({"id": "mese", "nome": TESTI["data_mese"].format(data=_data_lunga(mese, oggi))})
    return scelte





def _quando(parola: str, oggi: datetime) -> int | None:
    ""

    if parola == "togli":
        return None
    if parola.startswith("ms:"):
        return int(parola[3:])
    base = oggi.replace(hour=12, minute=0, second=0, microsecond=0)
    if parola == "oggi":
        g = base
    elif parola == "domani":
        g = base + timedelta(days=1)
    elif parola == "lunedi":
        g = base + timedelta(days=(7 - base.weekday()) or 7)
    elif parola == "settimana":
        g = base + timedelta(days=7)
    elif parola == "mese":

        anno, mese = (base.year + 1, 1) if base.month == 12 else (base.year, base.month + 1)
        ultimo = calendar.monthrange(anno, mese)[1]
        g = base.replace(year=anno, month=mese, day=min(base.day, ultimo))
    else:
        try:
            g = datetime.strptime(parola, "%Y-%m-%d").replace(hour=12)
        except ValueError as e:
            raise Errore("errore_giorno", parola) from e
    return _in_ms(g)

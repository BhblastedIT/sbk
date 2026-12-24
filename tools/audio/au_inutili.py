""













































from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterable
from typing import Any

try:
    from . import au_ruoli as R
except ImportError:  # pragma: no cover
    import au_ruoli as R  # type: ignore[no-redef]



VERSIONE = 2



MOTIVI = ("quasi_niente", "stesso_testo", "sostituita_dai_pezzi")


FAMIGLIE: dict[str, dict[str, str]] = {
    "quasi_niente": {
        "it": "Al massimo dieci parole in tutto",
        "en": "Ten words or fewer in all",
    },
    "stesso_testo": {
        "it": "Lo stesso testo di un'altra registrazione",
        "en": "The same text as another recording",
    },
    "sostituita_dai_pezzi": {
        "it": "Registrazione lunga già divisa in pezzi",
        "en": "Long recording already split into parts",
    },
}



FONTI_TESTO_DELLA_CATENA = ("tactiq", "attio", "plaud", "voicememos")

STATI_GIUDICABILI = ("trascritta",)


PAROLE_QUASI_NIENTE = 10

PRESENTE_DALLA_CHAT = "chat"

STATO_SOSTITUITA = "sostituita"





COPERTURA_PEZZI_MIN = 0.99



MARGINE_PEZZI_S = 60.0

_LETTERE = re.compile(r"[^\W\d_]+")

_UNO_PER_CARATTERE = re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯豈-﫿]")
_FUORI_IMPRONTA = ("VERSIONE",)


def impronta_soglie() -> str:
    ""
    valori = sorted(
        (k, repr(v))
        for k, v in globals().items()
        if k.isupper()
        and not k.startswith("_")
        and k not in _FUORI_IMPRONTA
        and isinstance(v, int | float | str | tuple)
    )
    return hashlib.sha1(repr(valori).encode()).hexdigest()[:16]


def _testi(battute: Iterable[Any]) -> Iterable[str]:
    for b in battute or ():
        t = b.testo if hasattr(b, "testo") else (b.get("testo") if isinstance(b, dict) else b)
        if t:
            yield str(t)


def _parole_di(testo: str) -> list[str]:
    fuori: list[str] = []
    for p in _LETTERE.findall(testo.lower()):
        if _UNO_PER_CARATTERE.search(p):
            fuori.extend(ch for ch in p)
        else:
            fuori.append(p)
    return fuori


def parole(battute: Iterable[Any]) -> int:
    ""
    return sum(len(_parole_di(t)) for t in _testi(battute))


def impronta(battute: Iterable[Any]) -> str:
    ""

    tutte = [p for t in _testi(battute) for p in _parole_di(t)]
    return hashlib.sha1(" ".join(tutte).encode()).hexdigest()[:16] if tutte else ""


def _giudicabile(c: Any) -> bool:
    ""
    if getattr(c, "fonte", "") not in FONTI_TESTO_DELLA_CATENA:
        return False
    if (getattr(c, "stato_fonte", "") or "trascritta") not in STATI_GIUDICABILI:
        return False
    return not any(
        getattr(p, "da", "") == PRESENTE_DALLA_CHAT for p in getattr(c, "presenti", None) or ()
    )


def _sostituita(c: Any) -> bool:
    ""
    return (
        getattr(c, "fonte", "") == "plaud"
        and getattr(c, "stato_fonte", "") == STATO_SOSTITUITA
        and bool(pezzi_di(c))
    )


def pezzi_di(c: Any) -> list[str]:
    ""
    elenco = (getattr(c, "plaud", None) or {}).get("sostituita_da") or []
    return [x if str(x).startswith("plaud:") else f"plaud:{x}" for x in map(str, elenco) if x]


def _secondi(iso: str) -> float | None:
    import datetime as _dt

    try:
        d = _dt.datetime.fromisoformat(str(iso or ""))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=_dt.UTC)).timestamp()


def copertura_dei_pezzi(
    originale: Any, battute: Iterable[Any], pezzi: Iterable[Any]
) -> float | None:
    ""


    o0 = _secondi(getattr(originale, "inizio", ""))
    if o0 is None:
        return None
    tratti: list[tuple[float, float]] = []
    for p in pezzi:
        p0, dur = _secondi(getattr(p, "inizio", "")), getattr(p, "durata_s", None)
        if p0 is None or dur is None:
            return None
        if getattr(p, "stato_fonte", "") in STATI_GIUDICABILI:
            tratti.append((p0 - o0 - MARGINE_PEZZI_S, p0 - o0 + float(dur) + MARGINE_PEZZI_S))
    tot = dentro = 0
    for b in battute or ():
        n = len(_parole_di(str(getattr(b, "testo", "") or "")))
        tot += n
        t = getattr(b, "da_s", None)
        if t is not None and any(a <= float(t) <= z for a, z in tratti):
            dentro += n
    return dentro / tot if tot else None


def perche_inutile(
    cattura: Any,
    battute: Iterable[Any] | None,
    *,
    stesso_testo_di: str = "",
    pezzi: Iterable[Any] | None = None,
) -> str:
    ""





    if _sostituita(cattura):
        if pezzi is None:
            return ""
        pz = list(pezzi)
        if {getattr(p, "id", "") for p in pz} != set(pezzi_di(cattura)):
            return ""
        q = copertura_dei_pezzi(cattura, battute or (), pz)
        return "sostituita_dai_pezzi" if q is not None and q >= COPERTURA_PEZZI_MIN else ""
    if not _giudicabile(cattura):
        return ""
    if parole(battute or ()) <= PAROLE_QUASI_NIENTE:
        return "quasi_niente"
    if stesso_testo_di and stesso_testo_di != getattr(cattura, "id", ""):
        return "stesso_testo"
    return ""


def chi_resta(catture: Iterable[Any]) -> str:
    ""

    elenco = list(catture)
    if not elenco:
        return ""
    ordine = R.ORDINE_TESTO
    return min(
        elenco, key=lambda c: (ordine.index(c.fonte) if c.fonte in ordine else len(ordine), c.id)
    ).id


def _coppie(
    giro: list[Any], testo: Callable[[str], Iterable[Any]] | None
) -> Iterable[tuple[Any, list[Any]]]:
    ""

    for x in giro:
        if testo is None:
            c, bb = x
            yield c, list(bb or ())
            continue
        if not (_giudicabile(x) or _sostituita(x)):
            continue
        try:
            bb = list(testo(x.id) or ())

        except Exception:  # noqa: BLE001
            continue
        yield x, bb


def inutili(
    giro: Iterable[Any], testo: Callable[[str], Iterable[Any]] | None = None
) -> dict[str, str]:
    ""





    elenco = list(giro)
    schede = {
        (x if testo is not None else x[0]).id: (x if testo is not None else x[0]) for x in elenco
    }
    fuori: dict[str, str] = {}
    per_impronta: dict[str, list[Any]] = {}
    for c, bb in _coppie(elenco, testo):
        pz = None
        if _sostituita(c):
            ids = pezzi_di(c)
            pz = [schede[i] for i in ids if i in schede] if all(i in schede for i in ids) else None
        m = perche_inutile(c, bb, pezzi=pz)
        if m:
            fuori[c.id] = m
            continue
        if _giudicabile(c):
            h = impronta(bb)
            if h:
                per_impronta.setdefault(h, []).append(c)
    for copie in per_impronta.values():
        if len(copie) < 2:
            continue
        resta = chi_resta(copie)
        for c in copie:
            if c.id != resta:
                fuori[c.id] = "stesso_testo"
    return fuori

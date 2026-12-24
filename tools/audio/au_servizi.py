""



































from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable
from dataclasses import dataclass


VERSIONE = 1


SCRIVE = ("riassunto", "parlato", "avviso")

GRUPPI = ("nostri", "altri")


@dataclass(frozen=True)
class Servizio:
    chiave: str
    nome: str
    mittenti: tuple[str, ...]
    scrive: tuple[str, ...] = ("riassunto", "avviso")
    gruppo: str = "altri"
    riunioni: bool = True
    scarica: bool = True
    oggetto: str = ""
    link: tuple[str, ...] = ()
    titolo_fra_virgolette: bool = False



_RX_DOC = (
    r"docs\.google\.com/(?:document|spreadsheets|presentation)/(?:u/\d+/)?d/([A-Za-z0-9_-]{20,})"
)
_RX_FILE = (
    r"drive\.google\.com/(?:file/(?:u/\d+/)?d/|open\?(?:[^\s\"'<>]*&)?id=)([A-Za-z0-9_-]{20,})"
)

_OGG_DOC_RIUNIONE = r"(?i)(appunti di gemini|notes by gemini|gemini notes|trascrizione|transcript|registrazione|recording)"



SERVIZI: tuple[Servizio, ...] = (
    Servizio(
        "gemini",
        "Gemini",
        ("gemini-notes@google.com",),
        gruppo="nostri",
        link=(_RX_DOC, _RX_FILE),
        titolo_fra_virgolette=True,
    ),
    Servizio(
        "meet",
        "Google Meet",
        (
            "meetings-noreply@google.com",
            "meet-recordings-noreply@google.com",
            "meet-transcriptions-noreply@google.com",
        ),
        scrive=("avviso",),
        gruppo="nostri",
        link=(_RX_DOC, _RX_FILE),
    ),
    Servizio(
        "tactiq",
        "Tactiq",
        ("tactiq.io",),
        gruppo="nostri",

        link=(r"app\.tactiq\.io/[^\s\"'<>]*?([A-Za-z0-9]{20})(?![A-Za-z0-9])", r"app\.tactiq\.io/"),
    ),
    Servizio(
        "plaud",
        "Plaud",
        ("plaud.ai",),
        gruppo="nostri",
        link=(r"plaud\.ai/(?:share|s/|file)",),
    ),
    Servizio(
        "drive_riunione",
        "Google Drive",
        ("drive-shares-dm-noreply@google.com", "drive-shares-noreply@google.com"),
        scrive=("avviso",),
        gruppo="nostri",
        oggetto=_OGG_DOC_RIUNIONE,
        link=(_RX_DOC, _RX_FILE),
    ),
    Servizio(
        "attio",
        "Attio",
        ("attio.com",),
        gruppo="nostri",
        scarica=False,
        link=(r"attio\.com/[^\s\"'<>]*call",),
    ),
    Servizio("otter", "Otter", ("otter.ai",), link=(r"otter\.ai/(?:u|note|s)/",)),
    Servizio("fireflies", "Fireflies", ("fireflies.ai",), link=(r"fireflies\.ai/view/",)),
    Servizio(
        "zoom",
        "Zoom",
        ("zoom.us",),
        scrive=("riassunto", "parlato", "avviso"),
        link=(r"zoom\.us/rec/", r"zoom\.us/[^\s\"'<>]*(?:summary|meeting_summary|docs)"),
    ),
    Servizio("meetgeek", "MeetGeek", ("meetgeek.ai",), link=(r"meetgeek\.ai/(?:meeting|app)",)),
    Servizio("read_ai", "Read", ("read.ai",), link=(r"read\.ai/(?:reports|meetings|m)/",)),
    Servizio("gong", "Gong", ("gong.io",), link=(r"gong\.io/(?:call|e/)",)),
    Servizio("fathom", "Fathom", ("fathom.video",), link=(r"fathom\.video/(?:share|calls)/",)),
    Servizio("tldv", "tl;dv", ("tldv.io", "tl.dv"), link=(r"tldv\.io/app/meetings/",)),
    Servizio("sembly", "Sembly", ("sembly.ai",), link=(r"sembly\.ai/(?:app|meeting)",)),
    Servizio(
        "circleback", "Circleback", ("circleback.ai",), link=(r"circleback\.ai/(?:app|meetings)",)
    ),
    Servizio("webex", "Webex", ("webex.com",), link=(r"webex\.com/[^\s\"'<>]*(?:recording|ldr)",)),
    Servizio("airgram", "Airgram", ("airgram.io",)),
    Servizio("bluedot", "Bluedot", ("bluedothq.com",)),
    Servizio("wudpecker", "Wudpecker", ("wudpecker.io",)),
    Servizio("modjo", "Modjo", ("modjo.ai",), link=(r"modjo\.ai/(?:call|app)",)),

    Servizio("granola", "Granola", ("granola.ai", "granola.so")),
    Servizio("krisp", "Krisp", ("krisp.ai",)),
    Servizio("avoma", "Avoma", ("avoma.com",)),
    Servizio("notta", "Notta", ("notta.ai",)),
    Servizio("supernormal", "Supernormal", ("supernormal.com",)),
    Servizio("jamie", "Jamie", ("meetjamie.ai",)),
    Servizio("leexi", "Leexi", ("leexi.ai",)),
    Servizio("claap", "Claap", ("claap.io",)),
    Servizio("grain", "Grain", ("grain.com",)),

    Servizio(
        "loom",
        "Loom",
        ("loom.com",),
        scrive=("avviso",),
        riunioni=False,
        scarica=False,
        link=(r"loom\.com/share/",),
    ),
    Servizio(
        "turboscribe",
        "TurboScribe",
        ("turboscribe.ai",),
        scrive=("avviso",),
        riunioni=False,
        scarica=False,
    ),
    Servizio(
        "justcall",
        "JustCall",
        ("justcall.io",),
        scrive=("avviso",),
        riunioni=False,
        scarica=False,
        link=(r"justcall\.io/(?:app|recording|call)",),
    ),
)
PER_CHIAVE: dict[str, Servizio] = {s.chiave: s for s in SERVIZI}



_RX_INDIRIZZO = re.compile(r"<([^>]+)>")


def indirizzo(da: str) -> str:
    ""
    m = _RX_INDIRIZZO.search(da or "")
    return (m.group(1) if m else (da or "")).strip().strip('"').lower()


def _del_mittente(a: str, mittente: str) -> bool:
    if "@" in mittente:
        return a == mittente
    return a.endswith("@" + mittente) or a.endswith("." + mittente)


def servizio_di(da: str, oggetto: str = "") -> str:
    ""

    a = indirizzo(da)
    if "@" not in a:
        return ""
    for s in SERVIZI:
        if any(_del_mittente(a, m) for m in s.mittenti):
            if s.oggetto and not re.search(s.oggetto, oggetto or ""):
                continue
            return s.chiave
    return ""


def servizi(
    *, gruppo: str | None = None, riunioni: bool | None = None, scarica: bool | None = None
) -> tuple[Servizio, ...]:
    ""
    return tuple(
        s
        for s in SERVIZI
        if (gruppo is None or s.gruppo == gruppo)
        and (riunioni is None or s.riunioni == riunioni)
        and (scarica is None or s.scarica == scarica)
    )


def chiavi() -> tuple[str, ...]:
    ""

    return tuple(s.chiave for s in servizi(riunioni=True))


def pezzi(gruppo: str) -> dict[str, tuple[str, ...]]:
    ""


    return {s.chiave: s.mittenti for s in servizi(gruppo=gruppo, scarica=True) if not s.oggetto}



_PAROLE_OGGETTO_GMAIL = {
    "drive_riunione": (
        '"appunti di gemini"',
        '"notes by gemini"',
        '"gemini notes"',
        "trascrizione",
        "transcript",
        "registrazione",
        "recording",
    )
}


def ricerca_gmail(s: Servizio) -> str:
    ""

    q = f"from:({' OR '.join(s.mittenti)})" if len(s.mittenti) > 1 else f"from:{s.mittenti[0]}"
    parole = _PAROLE_OGGETTO_GMAIL.get(s.chiave)
    if parole:
        q += f" subject:({' OR '.join(parole)})"
    return q




_RX_ID_GOOGLE = re.compile(r"/d/([A-Za-z0-9_-]{20,})|[?&]id=([A-Za-z0-9_-]{20,})")


def id_documento(link: str) -> str:
    ""

    if "google.com" not in (link or ""):
        return ""
    m = _RX_ID_GOOGLE.search(link)
    return (m.group(1) or m.group(2)) if m else ""


def link_del_servizio(s: Servizio, links: Iterable[str]) -> tuple[str, str]:
    ""


    tutti = [x for x in links if isinstance(x, str) and x]
    for r in s.link:
        rx = re.compile(r)
        for x in tutti:
            m = rx.search(x)
            if m:
                return x, (m.group(1) if rx.groups and m.group(1) else "")
    for x in tutti:
        if i := id_documento(x):
            return x, i
    return "", ""




_RX_DATA = re.compile(r"\d{1,2}[/.\-]\d{1,2}([/.\-]\d{2,4})?")


def titolo_pulito(titolo: str) -> str:
    ""

    t = (titolo or "").lower().strip()
    t = _RX_DATA.sub("", t)
    t = re.sub(r"#\d+", "", t)
    return re.sub(r"\s+", " ", t).strip()


_MESI = {m: i + 1 for i, m in enumerate("gen feb mar apr mag giu lug ago set ott nov dic".split())}
_MESI |= {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}

_RX_OGG_IT = re.compile(r'"(.+?)\s*"\s+(\d{1,2})\s+([a-zà-ÿ]{3})[a-zà-ÿ]*\.?\s+(\d{4})', re.I)
_RX_OGG_EN = re.compile(r'"(.+?)\s*"\s+([a-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})', re.I)
_RX_VIRGOLETTE = re.compile(r'"(.+?)\s*"')

_RX_FISSE = re.compile(
    r"(?i)\b(re|fwd?|i|r|notes?|appunti|meeting|recap|summary|riepilogo|transcript|trascrizione|your|il tuo|la tua|"
    r"is ready|è pronto|è pronta|ready|recording|registrazione|from|di|del|della|with|con|notas|reunión)\b[:\-–]*"
)
_RX_DATA_SCRITTA = re.compile(
    r"\d{1,2}\s+[a-zà-ÿ]{3,9}\.?\s+\d{4}|[a-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}", re.I
)


def _giorno_gemini(oggetto: str) -> tuple[str, str] | None:
    m = _RX_OGG_IT.search(oggetto or "")
    if m:
        t, g, me, a = m.groups()
    else:
        m = _RX_OGG_EN.search(oggetto or "")
        if not m:
            return None
        t, me, g, a = m.groups()
    mm = _MESI.get(me.lower()[:3])
    if not mm:
        return None
    try:
        return t.strip(), dt.date(int(a), mm, int(g)).isoformat()
    except ValueError:
        return None


def _giorno_arrivo(arrivo: dt.datetime | None) -> str:
    if arrivo is None:
        return ""
    a = arrivo if arrivo.tzinfo else arrivo.replace(tzinfo=dt.UTC)
    return a.astimezone().date().isoformat()


_RX_INOLTRO = re.compile(r"(?i)^\s*((re|fwd?|i|r)\s*:\s*)+")


def titolo_e_giorno(s: Servizio, oggetto: str, arrivo: dt.datetime | None) -> tuple[str, str]:
    ""



    if s.titolo_fra_virgolette and (g := _giorno_gemini(oggetto)):
        return g
    m = _RX_VIRGOLETTE.search(oggetto or "")
    t = m.group(1).strip() if m else _RX_INOLTRO.sub("", oggetto or "").strip()
    return t, _giorno_arrivo(arrivo)


def titolo_chiave(s: Servizio, oggetto: str) -> str:
    ""



    del s
    m = _RX_VIRGOLETTE.search(oggetto or "")
    t = m.group(1) if m else _RX_FISSE.sub(" ", oggetto or "")
    t = _RX_DATA_SCRITTA.sub(" ", t)
    return titolo_pulito(re.sub(r"[^\w ]+", " ", t))





def controlla() -> list[str]:
    ""

    out: list[str] = []
    viste: set[str] = set()
    mittenti: dict[str, str] = {}
    for s in SERVIZI:
        if s.chiave in viste:
            out.append(f"duplicate key: {s.chiave}")
        viste.add(s.chiave)
        if s.chiave != s.chiave.lower() or not re.fullmatch(r"[a-z0-9_]+", s.chiave):
            out.append(f"key not lowercase or with symbols: {s.chiave}")
        if not s.nome:
            out.append(f"{s.chiave}: empty name")
        if not s.mittenti:
            out.append(f"{s.chiave}: no sender")
        for m in s.mittenti:
            if m != m.lower() or " " in m:
                out.append(f"{s.chiave}: sender not lowercase or with spaces: {m}")
            dominio = m.split("@", 1)[1] if "@" in m else m
            if "." not in dominio:
                out.append(f"{s.chiave}: sender without a real domain: {m}")
            if m in mittenti:
                out.append(f"duplicate sender: {m} in {mittenti[m]} and {s.chiave}")
            mittenti[m] = s.chiave
        if not s.scrive or any(x not in SCRIVE for x in s.scrive):
            out.append(f"{s.chiave}: unknown `scrive` {s.scrive}")
        if s.gruppo not in GRUPPI:
            out.append(f"{s.chiave}: unknown group {s.gruppo}")
        if s.scarica and not s.riunioni:
            out.append(f"{s.chiave}: `scarica` without `riunioni`")
        for r in (*s.link, *([s.oggetto] if s.oggetto else [])):
            try:
                re.compile(r)
            except re.error as e:
                out.append(f"{s.chiave}: rule that does not compile ({e})")
    return out

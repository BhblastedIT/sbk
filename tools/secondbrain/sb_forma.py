""
























from datetime import datetime

from sb_lingua import Coppie, L, con_lingua, inglese, scegli



_CALENDARIO: Coppie = {
    "mesi": (
        ("gennaio", "January"),
        ("febbraio", "February"),
        ("marzo", "March"),
        ("aprile", "April"),
        ("maggio", "May"),
        ("giugno", "June"),
        ("luglio", "July"),
        ("agosto", "August"),
        ("settembre", "September"),
        ("ottobre", "October"),
        ("novembre", "November"),
        ("dicembre", "December"),
    ),
    "mesi_corti": (
        ("gen", "Jan"),
        ("feb", "Feb"),
        ("mar", "Mar"),
        ("apr", "Apr"),
        ("mag", "May"),
        ("giu", "Jun"),
        ("lug", "Jul"),
        ("ago", "Aug"),
        ("set", "Sep"),
        ("ott", "Oct"),
        ("nov", "Nov"),
        ("dic", "Dec"),
    ),
    "giorni": (
        ("lunedì", "Monday"),
        ("martedì", "Tuesday"),
        ("mercoledì", "Wednesday"),
        ("giovedì", "Thursday"),
        ("venerdì", "Friday"),
        ("sabato", "Saturday"),
        ("domenica", "Sunday"),
    ),
    "giorni_corti": (
        ("lun", "Mon"),
        ("mar", "Tue"),
        ("mer", "Wed"),
        ("gio", "Thu"),
        ("ven", "Fri"),
        ("sab", "Sat"),
        ("dom", "Sun"),
    ),
}

CALENDARIO = scegli(_CALENDARIO)
MESI = CALENDARIO["mesi"]
MESI_CORTI = CALENDARIO["mesi_corti"]
GIORNI = CALENDARIO["giorni"]
GIORNI_CORTI = CALENDARIO["giorni_corti"]


def _norma(scelta: "str | None") -> "str | None":
    ""
    if scelta is None:
        return None
    return "en" if scelta == "en" else "it"


def calendario(scelta: "str | None" = None) -> dict:
    ""
    return scegli(_CALENDARIO, _norma(scelta))


def coppie(voce: str) -> tuple:
    ""


    return _CALENDARIO[voce]


def numero(n: "int | float", lingua: "str | None" = None) -> str:
    ""
    with con_lingua(_norma(lingua)):
        en = inglese()
    testo = f"{int(round(n)):,}"
    return testo if en else testo.replace(",", ".")


def decimale(x: float, lingua: "str | None" = None, cifre: int = 2) -> str:
    ""
    with con_lingua(_norma(lingua)):
        en = inglese()
    testo = f"{x:.{cifre}f}"
    return testo if en else testo.replace(".", ",")


def numero_con_decimali(x: float, decimali: int = 0, lingua: "str | None" = None) -> str:
    ""

    with con_lingua(_norma(lingua)):
        en = inglese()
    testo = f"{x:,.{decimali}f}"

    return testo if en else testo.translate(str.maketrans(",.", ".,"))


def data(giorno, lingua: "str | None" = None, anno: bool = False) -> str:
    ""
    with con_lingua(_norma(lingua)):
        mesi = calendario()["mesi"]
    testo = f"{giorno.day} {mesi[giorno.month - 1]}"
    return f"{testo} {giorno.year}" if anno else testo


def quando(t, adesso=None, mesi=None, lingua: "str | None" = None) -> str:
    ""




    with con_lingua(_norma(lingua)):
        if t is None:
            return L("mai", "never")
        adesso = adesso or datetime.now()
        mesi = mesi or calendario()["mesi"]
        giorni = (adesso.date() - t.date()).days
        if giorni == 0:
            return L(f"oggi alle {t:%H:%M}", f"today at {t:%H:%M}")
        if giorni == 1:
            return L(f"ieri alle {t:%H:%M}", f"yesterday at {t:%H:%M}")

        giorno = L(
            f"{'l' + chr(39) if t.day in (8, 11) else 'il '}{t.day} {mesi[t.month - 1]}",
            f"{mesi[t.month - 1]} {t.day}",
        )
        return giorno if t.year == adesso.year else f"{giorno} {t.year}"


def data_breve(t, adesso=None, mesi=None, lingua: "str | None" = None) -> str:
    ""


    with con_lingua(_norma(lingua)):
        if t is None:
            return L("mai", "never")
        adesso = adesso or datetime.now()
        mesi = mesi or calendario()["mesi"]
        giorni = (adesso.date() - t.date()).days
        if giorni == 0:
            return L(f"oggi {t:%H:%M}", f"today {t:%H:%M}")
        if giorni == 1:
            return L("ieri", "yesterday")
        breve = L(f"{t.day} {mesi[t.month - 1][:3]}", f"{mesi[t.month - 1][:3]} {t.day}")
        return breve if t.year == adesso.year else f"{breve} {t.year}"


def data_ora(t, mesi=None, lingua: "str | None" = None) -> str:
    ""


    with con_lingua(_norma(lingua)):
        mesi = mesi or calendario()["mesi_corti"]
    return f"{t.day} {mesi[t.month - 1]} {t:%H:%M}"


def durata(s: "float | None", lingua: "str | None" = None) -> str:
    ""

    if s is None:
        return ""
    s = int(s)
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    if s < 2 * 86400:
        return f"{s // 3600} h {s % 3600 // 60} min" if s % 3600 // 60 else f"{s // 3600} h"
    with con_lingua(_norma(lingua)):
        return L(f"{s // 86400} giorni", f"{s // 86400} days")


def durata_ore(s: "float | None", lingua: "str | None" = None) -> str:
    ""

    if s is None:
        return ""
    s = int(s)
    if s < 3600:
        return durata(s, lingua)
    return f"{s // 3600} h {s % 3600 // 60} min"


def virgolette(testo: str, lingua: "str | None" = None) -> str:
    ""
    with con_lingua(_norma(lingua)):
        a, b = L("«", "“"), L("»", "”")
    return f"{a}{testo}{b}"


def elenco(pezzi: list, lingua: "str | None" = None) -> str:
    ""

    if len(pezzi) < 2:
        return pezzi[0] if pezzi else ""
    with con_lingua(_norma(lingua)):
        return ", ".join(pezzi[:-1]) + L(" e ", " and ") + pezzi[-1]

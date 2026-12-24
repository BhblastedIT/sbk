""






















from __future__ import annotations

import importlib.util
from pathlib import Path


GRUPPI = ("run", "lavori", "mac", "abbonamenti", "app", "altri")


GRUPPI_DELL_APP = ("run", "lavori", "mac", "app")




NOMI_APP = (
    "SBK",
    "SecondBrain",
)

_PAROLE = Path(__file__).resolve().parent.parent / "secondbrain" / "sb_parole.py"

_LINGUA = Path(__file__).resolve().parent.parent / "secondbrain" / "sb_lingua.py"



APERTURE_APP = (
)

TITOLO_MASSIMO = 120


def _uguale(a: str, b: str) -> bool:
    ""
    return "".join(a.split()).casefold() == "".join(b.split()).casefold()


_ESTESI: tuple[str, ...] | None = None

_SIGLA: list[str] = []


def _nomi_estesi() -> tuple[str, ...]:
    ""



    global _ESTESI
    if _ESTESI is None:
        try:
            spec = importlib.util.spec_from_file_location("sb_parole_per_le_notifiche", _PAROLE)
            parole = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(parole)
            sigla = getattr(parole, "APP_IT", {}).get("sigla")
            if isinstance(sigla, str) and sigla.strip():
                _SIGLA.append(sigla.strip())
            nomi = (
                getattr(parole, "APP_IT", {}).get("nome_esteso"),
                getattr(parole, "APP_EN", {}).get("nome_esteso"),
            )
            _ESTESI = tuple(dict.fromkeys(n for n in nomi if isinstance(n, str) and n.strip()))

        except Exception:  # noqa: BLE001
            _ESTESI = ()
    return _ESTESI


_MODULO_LINGUA: list = []


def _virgolette_inglesi() -> bool:
    ""


    try:
        if not _MODULO_LINGUA:
            spec = importlib.util.spec_from_file_location("sb_lingua_per_le_notifiche", _LINGUA)
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
            _MODULO_LINGUA.append(modulo)
        return _MODULO_LINGUA[0].lingua() == "en"

    except Exception:  # noqa: BLE001
        return False


def _e_app(x: str) -> bool:
    return any(_uguale(x, n) for n in (*NOMI_APP, *_nomi_estesi(), *_SIGLA))


def _aperture() -> tuple[str, ...]:
    ""

    _nomi_estesi()
    altre = tuple(a for s in _SIGLA for a in (f"In {s}, ", f"In {s} ", f"{s}: "))
    return tuple(dict.fromkeys((*APERTURE_APP, *altre)))


def _senza_punto(t: str) -> str:
    t = t.rstrip()
    while t.endswith((".", ":")) and not t.endswith("..."):
        t = t[:-1].rstrip()
    return t


def _taglio(t: str, con_virgolette: bool) -> tuple[int | None, bool]:
    ""

    dentro_caporali = 0
    dentro_virgolette = 0
    dentro_parentesi = 0
    for i, c in enumerate(t):


        if c == "«":
            dentro_caporali += 1
        elif c == "»" and dentro_caporali:
            dentro_caporali -= 1
        elif c == "“" and con_virgolette:
            dentro_virgolette += 1
        elif c == "”" and dentro_virgolette:
            dentro_virgolette -= 1
        elif c == "(":
            dentro_parentesi += 1
        elif c == ")" and dentro_parentesi:
            dentro_parentesi -= 1
        elif (
            c == "."
            and not dentro_caporali
            and not dentro_virgolette
            and not dentro_parentesi
            and i + 1 < len(t)
            and t[i + 1] == " "
        ):
            return i, False
    return None, dentro_virgolette > 0


def prima_frase(testo: str) -> tuple[str, str] | None:
    ""





    t = (testo or "").strip()
    if not t:
        return None
    taglio, aperta = _taglio(t, _virgolette_inglesi())

    if taglio is None and aperta:
        taglio, _ = _taglio(t, False)
    frase = t if taglio is None else t[:taglio]
    resto = "" if taglio is None else t[taglio + 1 :].strip()
    frase = _senza_punto(frase)
    if not frase or len(frase) > TITOLO_MASSIMO:
        return None
    return frase, resto


def forma(
    da: str | None,
    titolo: str | None,
    testo: str | None,
    sottotitolo: str | None = None,
    gruppo: str | None = None,
) -> dict:
    ""

    gruppo_ = gruppo if isinstance(gruppo, str) and gruppo in GRUPPI else "altri"
    try:
        da_ = str(da or "").strip()
        titolo_ = str(titolo or "").strip()
        testo_ = str(testo or "").strip()
        sotto_ = str(sottotitolo or "").strip()
        cambi = []

        for apertura in _aperture():
            if testo_.startswith(apertura):
                resto = testo_[len(apertura) :].lstrip()
                testo_ = resto[:1].upper() + resto[1:]
                cambi.append("app-in-testa-al-testo")
                break

        if not titolo_ or (da_ and _uguale(titolo_, da_)) or _e_app(titolo_):
            pf = prima_frase(testo_)
            if pf is not None:
                titolo_, testo_ = pf
                cambi.append("titolo-dal-testo")
            elif not titolo_:
                titolo_ = da_
        titolo_ = _senza_punto(titolo_) or titolo_

        chi = sotto_ or da_
        if chi and (
            (gruppo_ in GRUPPI_DELL_APP and not sotto_)
            or _e_app(chi)
            or _uguale(chi, titolo_)
            or titolo_.casefold().startswith(chi.casefold())
        ):
            cambi.append("sottotitolo-tolto")
            chi = ""

        if testo_ and (_uguale(testo_, titolo_) or _uguale(_senza_punto(testo_), titolo_)):
            testo_ = ""
            cambi.append("testo-uguale-al-titolo")
        return {
            "titolo": titolo_,
            "sottotitolo": chi,
            "testo": testo_,
            "gruppo": gruppo_,
            "cambi": cambi,
        }

    except Exception:  # noqa: BLE001

        def _s(x) -> str:
            try:
                return str(x or "")
            except Exception:  # noqa: BLE001
                return ""

        return {
            "titolo": _s(titolo) or _s(da),
            "sottotitolo": _s(sottotitolo),
            "testo": _s(testo),
            "gruppo": gruppo_,
            "cambi": [],
        }

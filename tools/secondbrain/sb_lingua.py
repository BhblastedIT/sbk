""































































import contextvars
import dataclasses
import functools
import os
import sys

EN: bool = os.environ.get("SB_LINGUA", "it") == "en"


_IT_DALL_AMBIENTE: bool = os.environ.get("SB_LINGUA") == "it"



_EN_ALL_AVVIO: bool = EN


_CHIESTA: "contextvars.ContextVar" = contextvars.ContextVar("sb_lingua_chiesta", default=None)


@functools.cache
def lingua_dell_edizione() -> str:
    ""





    import importlib.util

    percorso = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sb_nome_app.py")
    try:
        spec = importlib.util.spec_from_file_location("sb_nome_app", percorso)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        valore = getattr(modulo, "LINGUA", "it")

    except Exception:  # noqa: BLE001
        return "it"
    return valore if valore in ("it", "en") else "it"


def lingua() -> str:
    ""

    chiesta = _CHIESTA.get()
    if chiesta is not None:
        return chiesta
    if EN != _EN_ALL_AVVIO:
        return "en" if EN else "it"
    adesso = os.environ.get("SB_LINGUA")
    if adesso in ("it", "en"):
        return adesso
    return lingua_dell_edizione()


def inglese() -> bool:
    ""
    return lingua() == "en"


def L(it: str, en: str) -> str:
    ""
    return en if inglese() else it


def F(it: str, en: str) -> str:
    ""

    return en if lingua_dell_edizione() == "en" else it



class con_lingua:
    ""









    def __init__(self, lingua_chiesta: "str | None") -> None:
        if lingua_chiesta not in (None, "it", "en"):
            raise ValueError(
                F(
                    f"con_lingua: lingua {lingua_chiesta!r} non conosciuta (it, en o None)",
                    f"con_lingua: unknown language {lingua_chiesta!r} (it, en or None)",
                )
            )
        self._lingua = lingua_chiesta
        self._gettoni: list = []

    def __enter__(self) -> "str":
        if self._lingua is not None:
            self._gettoni.append(_CHIESTA.set(self._lingua))
        return lingua()

    def __exit__(self, *_eccezione: object) -> bool:
        if self._lingua is not None:
            _CHIESTA.reset(self._gettoni.pop())
        return False


def lingua_dell_app(percorso: "str | None" = None) -> str:
    ""






    import plistlib

    if percorso is None:
        percorso = os.path.join(
            os.path.expanduser("~"), "Library", "Preferences", "local.sbk.secondbrain.plist"
        )
    try:
        with open(percorso, "rb") as fh:
            scelta = plistlib.load(fh).get("lingua")

    except Exception:  # noqa: BLE001
        return lingua_dell_edizione()
    if scelta in ("it", "en"):
        return scelta
    return lingua_dell_edizione()






Coppie = dict


def _indice(scelta: "str | None") -> int:
    ""
    if scelta is None:
        scelta = lingua()
    return 1 if scelta == "en" else 0


def _e_coppia(v: object) -> bool:
    ""
    return type(v) is tuple and len(v) == 2 and isinstance(v[0], str) and isinstance(v[1], str)


def _risolvi(v: object, i: int) -> object:
    ""

    if _e_coppia(v):
        return v[i]
    if isinstance(v, tuple):
        dentro = [_risolvi(x, i) for x in v]
        return type(v)(*dentro) if hasattr(v, "_fields") else type(v)(dentro)
    if isinstance(v, list):
        return [_risolvi(x, i) for x in v]
    if isinstance(v, dict):
        return {k: _risolvi(x, i) for k, x in v.items()}
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        cambi = {f.name: _risolvi(getattr(v, f.name), i) for f in dataclasses.fields(v) if f.init}
        return dataclasses.replace(v, **cambi)
    return v


def scegli(tabella: dict, lingua: "str | None" = None) -> dict:
    ""


    i = _indice(lingua)
    return {k: _risolvi(v, i) for k, v in tabella.items()}


class _Mancanti(dict):
    ""

    def __missing__(self, chiave: str) -> str:
        return "{" + chiave + "}"



_MANCANTI_DETTE: set = set()


def _manca(chiave: str) -> None:
    ""

    if chiave in _MANCANTI_DETTE:
        return
    _MANCANTI_DETTE.add(chiave)
    print(
        F(
            f"sb_lingua: nessuna parola per la chiave {chiave!r}",
            f"sb_lingua: no text for key {chiave!r}",
        ),
        file=sys.stderr,
    )


def t(
    tabella: dict,
    chiave: str,
    lingua: "str | None" = None,
    riserva: "tuple | None" = None,
    **segnaposti: object,
) -> str:
    ""






    if chiave in tabella:
        voce = tabella[chiave]
    else:
        _manca(chiave)
        if riserva is None:
            return ""
        voce = riserva
    testo = _risolvi(voce, _indice(lingua))
    if not isinstance(testo, str):
        return testo
    try:
        return testo.format_map(_Mancanti(segnaposti))

    except (ValueError, IndexError, AttributeError, KeyError, TypeError):
        return testo


def campo(d: dict, nome: str, lingua: "str | None" = None, predefinito: object = None) -> object:
    ""


    it = d.get(nome, predefinito)
    if _indice(lingua) == 1:
        en = d.get(f"{nome}_en")
        pieno = bool(en.strip()) if isinstance(en, str) else bool(en)
        if pieno:
            return en
    return it


def conta(
    tabella: dict,
    chiave: str,
    n: int,
    /,
    lingua: "str | None" = None,
    riserva: "tuple | None" = None,
    segnaposto: str = "n",
    **segnaposti: object,
) -> str:
    ""





    base = chiave[:-2] if chiave.endswith("_n") else chiave
    if n == 1 and f"{base}_uno" in tabella:
        return t(tabella, f"{base}_uno", lingua, **segnaposti)

    import sb_forma

    return t(
        tabella, chiave, lingua, riserva, **{segnaposto: sb_forma.numero(n, lingua), **segnaposti}
    )

""









































from __future__ import annotations

import contextlib
import importlib.util
import os
import re
import sys
import traceback
from pathlib import Path


CARTELLA = ("personal", "features")




CARTELLA_DATI = ("personal", "data")



SALTATI: list[dict] = []


ERRORI = (Exception, SystemExit)


def radice_dati() -> Path:
    ""







    config = sys.modules.get("sbk_config")
    if config is not None and getattr(config, "DATA_ROOT", None) is not None:
        if str(config.DATA_ROOT).strip() not in ("", "."):
            return Path(config.DATA_ROOT)


    valore = (os.environ.get("SBK_DATA_ROOT") or "").strip() or str(Path.home() / ".sbk-data")
    return Path(valore).expanduser()


def cartella() -> Path:
    ""
    return radice_dati().joinpath(*CARTELLA)


def cartella_dati() -> Path:
    ""


    return radice_dati().joinpath(*CARTELLA_DATI)


def personali(schema: str, accanto: Path) -> tuple[list[Path], list[Path]]:
    ""


    dove = cartella()
    if not dove.is_dir():
        return [], []
    nomi = {f.name for f in Path(accanto).glob(schema)}
    suoi = sorted(f for f in dove.glob(schema) if f.is_file())
    return [f for f in suoi if f.name not in nomi], [f for f in suoi if f.name in nomi]


def carica(percorso: Path):
    ""


    percorso = Path(percorso)
    gia = sys.modules.get(percorso.stem)
    if gia is not None and getattr(gia, "__file__", None) == str(percorso):
        return gia
    if str(percorso.parent) not in sys.path:
        sys.path.append(str(percorso.parent))
    spec = importlib.util.spec_from_file_location(percorso.stem, percorso)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[percorso.stem] = modulo
    try:
        spec.loader.exec_module(modulo)
    except BaseException:
        sys.modules.pop(percorso.stem, None)
        raise
    return modulo


def zitto():
    ""


    return contextlib.redirect_stdout(sys.stderr)


def errore(e: BaseException, percorso) -> tuple[str, int | None]:
    ""

    nome = type(e).__name__
    if isinstance(e, SyntaxError):
        testo = e.msg or ""
        riga = e.lineno
    else:
        testo = str(e)
        riga = None
        dove = os.path.abspath(str(percorso))
        for passo in traceback.extract_tb(e.__traceback__):
            if os.path.abspath(passo.filename) == dove:
                riga = passo.lineno
    return (f"{nome}: {testo}" if testo else nome), riga


def guasto(
    percorso,
    modulo: str,
    quando: str,
    e: BaseException | None = None,
    comando: str | None = None,
    altro: str | None = None,
    personale: bool = True,
    **dettagli,
) -> dict:
    ""










    testo, riga = errore(e, percorso) if e is not None else (None, None)
    return {
        "file": str(percorso) if personale else Path(percorso).name,
        "modulo": modulo,
        "quando": quando,
        "errore": testo,
        "riga": riga,
        "comando": comando,
        "altro": altro,
        "personale": personale,
        **dettagli,
    }


def nome_valido(nome) -> bool:
    ""

    return (
        isinstance(nome, str)
        and bool(nome)
        and not any(c.isspace() for c in nome)
        and not nome.startswith("-")
    )


def verbi_del_motore(cartella) -> set[str]:
    ""



    verbi: set[str] = set()
    for nome, schema in (
        ("sb-app.py", r'\bsub\.add_parser\(\s*"([^"]+)"'),
        ("sb-motore.py", r'\bargv\[1:\d*\] == \["([^"]+)"'),
    ):
        try:
            verbi.update(re.findall(schema, (Path(cartella) / nome).read_text(encoding="utf-8")))
        except OSError:
            continue
    return verbi


class _SoloNomi:
    ""


    def __init__(self, nomi: list) -> None:
        self.nomi = nomi

    def comandi_(self, nomi, *_) -> None:
        self.nomi.extend(nomi)

    def campi_stato(self, *_) -> None:
        pass

    def funzione(self, *_) -> None:
        pass


def nomi_presi(accanto: list, cartella) -> dict[str, str]:
    ""




    presi = dict.fromkeys(verbi_del_motore(cartella), "")
    for modulo in accanto:
        nomi: list = []
        for nome_fai, registro in (
            ("registra_veloci", lambda nome, *_: nomi.append(nome)),
            ("registra_app", _SoloNomi(nomi)),
        ):
            fai = getattr(modulo, nome_fai, None)
            try:
                if callable(fai):
                    fai(registro)

            except ERRORI:  # noqa: PERF203
                continue
        for nome in nomi:
            presi.setdefault(nome, Path(getattr(modulo, "__file__", "?")).name)
    return presi

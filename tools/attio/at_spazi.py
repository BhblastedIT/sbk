#!/usr/bin/env python3
""





































from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any



_TOOLS = Path(__file__).resolve().parents[1]
for _cartella in (str(_TOOLS), str(_TOOLS / "secondbrain")):
    if _cartella not in sys.path:
        sys.path.append(_cartella)
import dati_propri
from sb_lingua import F, L  # noqa: F401


VERSIONE = 1



AMBIENTE = "SBK_ATTIO_SPAZI"

SERVIZIO_PORTACHIAVI = "sbk-attio"

PREFISSO_CARTELLA = "attio"


@dataclass(frozen=True)
class Spazio:
    ""

    chiave: str
    nome: str
    nome_a_vista: str
    slug_attio: str
    cartella: str
    portachiavi: str
    variabile_ambiente: str
    marca: str

    @property
    def canale(self) -> str:
        ""
        return self.cartella


def file_elenco() -> Path:
    ""

    altro = os.environ.get(AMBIENTE)
    if altro:
        return Path(altro).expanduser()
    return dati_propri.percorso("attio_spazi.json")


def _riempi(r: dict[str, Any]) -> Spazio:
    chiave = str(r.get("chiave") or "").strip()
    cartella = str(r.get("cartella") or "").strip() or f"{PREFISSO_CARTELLA}-{chiave}"
    nome = str(r.get("nome") or "").strip()
    return Spazio(
        chiave=chiave,
        nome=nome,
        nome_a_vista=str(r.get("nome_a_vista") or "").strip() or nome,
        slug_attio=str(r.get("slug_attio") or "").strip() or chiave,
        cartella=cartella,
        portachiavi=str(r.get("portachiavi") or "").strip() or chiave,
        variabile_ambiente=str(r.get("variabile_ambiente") or "").strip(),
        marca=str(r.get("marca") or "").strip() or cartella,
    )


def leggi(p: Path | None = None) -> dict[str, Any]:
    ""
    p = p or file_elenco()
    if not p.exists():

        forma = json.dumps({"versione": VERSIONE, "spazi": [{"chiave": "...", "nome": "..."}]})
        raise ValueError(
            F(
                f"manca l'elenco degli spazi Attio: scrivi il file {p} con la forma {forma}",
                f"the list of Attio spaces is missing: write the file {p} in the format {forma}",
            )
        )
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        nome, tipo = p.name, type(e).__name__
        raise ValueError(
            F(
                f"l'elenco degli spazi Attio non si legge ({nome}): {tipo}",
                f"the list of Attio spaces cannot be read ({nome}): {tipo}",
            )
        ) from e
    if not isinstance(d, dict) or not isinstance(d.get("spazi"), list):
        raise ValueError(
            F(
                f"l'elenco degli spazi Attio non ha la forma giusta ({p.name})",
                f"the list of Attio spaces is not in the right format ({p.name})",
            )
        )
    return d


def controlla(d: dict[str, Any]) -> list[str]:
    ""

    errori: list[str] = []
    if d.get("versione") != VERSIONE:
        vista = repr(d.get("versione"))
        errori.append(
            F(
                f"versione {vista}, questo modulo legge la {VERSIONE}",
                f"version {vista}, this module reads version {VERSIONE}",
            )
        )
    viste_chiavi: set[str] = set()
    viste_cartelle: set[str] = set()
    for i, r in enumerate(d.get("spazi") or []):
        riga = F(f"riga {i}", f"row {i}")
        if not isinstance(r, dict):
            errori.append(F(f"{riga}: non è un oggetto", f"{riga}: not an object"))
            continue
        s = _riempi(r)
        chiave, cartella = repr(s.chiave), repr(s.cartella)
        if not s.chiave:
            errori.append(F(f"{riga}: manca la chiave", f"{riga}: missing key"))
        if not s.nome:
            errori.append(F(f"{riga}: manca il nome", f"{riga}: missing name"))
        if s.chiave in viste_chiavi:
            errori.append(F(f"{riga}: chiave doppia {chiave}", f"{riga}: duplicate key {chiave}"))
        if s.cartella in viste_cartelle:
            errori.append(
                F(f"{riga}: cartella doppia {cartella}", f"{riga}: duplicate folder {cartella}")
            )
        if not (s.cartella == PREFISSO_CARTELLA or s.cartella.startswith(PREFISSO_CARTELLA + "-")):
            prefisso = repr(PREFISSO_CARTELLA)
            errori.append(
                F(
                    f"{riga}: la cartella {cartella} non comincia con {prefisso}",
                    f"{riga}: the folder {cartella} does not start with {prefisso}",
                )
            )
        if "/" in s.cartella or s.cartella.startswith(".") or ":" in s.cartella:
            errori.append(
                F(
                    f"{riga}: la cartella {cartella} non è un nome semplice",
                    f"{riga}: the folder {cartella} is not a plain name",
                )
            )
        viste_chiavi.add(s.chiave)
        viste_cartelle.add(s.cartella)
    if not viste_chiavi:
        errori.append(F("nessuno spazio", "no spaces"))
    return errori


def spazi(p: Path | None = None) -> list[Spazio]:
    ""

    d = leggi(p)
    errori = controlla(d)
    if errori:
        raise ValueError(
            F("elenco degli spazi Attio non valido: ", "invalid list of Attio spaces: ")
            + "; ".join(errori)
        )
    return [_riempi(r) for r in d["spazi"]]


def per_chiave(chiave: str, elenco: list[Spazio] | None = None) -> Spazio | None:
    return next(
        (s for s in (elenco if elenco is not None else spazi()) if s.chiave == chiave), None
    )


def per_cartella(cartella: str, elenco: list[Spazio] | None = None) -> Spazio | None:
    ""
    return next(
        (s for s in (elenco if elenco is not None else spazi()) if s.cartella == cartella), None
    )


def chiavi(elenco: list[Spazio] | None = None) -> list[str]:
    return [s.chiave for s in (elenco if elenco is not None else spazi())]


def cartelle(elenco: list[Spazio] | None = None) -> list[str]:
    ""
    return [s.cartella for s in (elenco if elenco is not None else spazi())]


def _main(argv: list[str]) -> int:
    try:
        d = leggi()
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    errori = controlla(d)
    if "--controlla" in argv:
        for e in errori:
            print(f"✗ {e}")
        n = len(errori)
        esito = F("valido", "valid") if not errori else F(f"{n} problemi", f"{n} problems")
        print(F("elenco degli spazi Attio: ", "list of Attio spaces: ") + esito)
        return 1 if errori else 0
    if errori:
        print(F("elenco non valido: ", "invalid list: ") + "; ".join(errori), file=sys.stderr)
        return 1
    for s in spazi():
        v = asdict(s)
        chiave, nome, vista = v["chiave"], v["nome"], v["nome_a_vista"]
        cartella, voce, variabile = v["cartella"], v["portachiavi"], v["variabile_ambiente"]
        print(
            F(
                f"{chiave}: «{nome}» a vista «{vista}», cartella {cartella}, ",
                f"{chiave}: “{nome}” shown as “{vista}”, folder {cartella}, ",
            )
            + F("Portachiavi ", "Keychain ")
            + f"{SERVIZIO_PORTACHIAVI}/{voce}"
            + (
                F(f", prima {variabile} dall'ambiente", f", {variabile} from the environment first")
                if variabile
                else ""
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))

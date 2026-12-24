""













from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path


VARIABILE = "SBK_CONTO_LAVORO"

SCHEMA = 1

UNITA = ("file", "messaggio", "task", "pezzo", "documento", "riga", "scheda", "elemento")






TIPI_FERMI = ("canale", "file", "diretta", "casella")

NOME_DIRETTA = "una conversazione diretta"

NOME_CASELLA = "una casella di posta"

NOMI_NEUTRI = {"diretta": NOME_DIRETTA, "casella": NOME_CASELLA}

_RE_ID_TECNICO = re.compile(r"^[A-Z0-9]{4,40}$")



PREFISSI_DIRETTA = ("dm-", "mpdm-")


def e_nome_di_diretta(nome: object) -> bool:
    ""
    return str(nome or "").lower().startswith(PREFISSI_DIRETTA)


def voce_senza_nomi(voce: dict) -> dict:
    ""


    tipo = voce.get("tipo")
    if tipo not in NOMI_NEUTRI and e_nome_di_diretta(voce.get("nome")):
        tipo = "diretta"
    if tipo in NOMI_NEUTRI:
        fuori = {**voce, "tipo": tipo, "nome": NOMI_NEUTRI[tipo]}
        if "id" in fuori and not _RE_ID_TECNICO.match(str(fuori["id"])):
            fuori.pop("id")
        return fuori
    return voce


PERCHE_FERMI = (

    "file_illeggibile",


    "file_illeggibile_senza_canale",
)


@dataclass(frozen=True)
class Conto:
    ""

    unita: str
    fatti: int
    davanti: int | None = None
    invariati: int | None = None
    da_riprendere: int = 0



    richiesti_di_nuovo: int | None = None



    giro_intero: bool = False




    ferme: tuple[dict, ...] = ()



    giorni_chiesti: int | None = None
    tetto_giorni: int | None = None


    nel_margine: int | None = None

    def __post_init__(self) -> None:
        if self.unita not in UNITA:
            raise ValueError(f"unknown unit: {self.unita!r} (known: {', '.join(UNITA)})")
        for nome in ("fatti", "da_riprendere"):
            if getattr(self, nome) < 0:
                raise ValueError(f"{nome} negativo")
        if self.richiesti_di_nuovo is not None and self.richiesti_di_nuovo < 0:
            raise ValueError("richiesti_di_nuovo negativo")
        for nome in ("giorni_chiesti", "tetto_giorni", "nel_margine"):
            valore = getattr(self, nome)
            if valore is not None and (not isinstance(valore, int) or valore < 0):
                raise ValueError(f"{nome} is not a non-negative integer")
        if self.nel_margine is not None and self.nel_margine > (self.richiesti_di_nuovo or 0):
            raise ValueError("nel_margine larger than richiesti_di_nuovo")
        for f in self.ferme:
            if not isinstance(f, dict) or set(f) - {"id"} != {"tipo", "nome", "perche"}:
                raise ValueError(f"stopped entry without the form {{tipo, nome, perche[, id]}}: {f!r}")
            if "id" in f and not _RE_ID_TECNICO.match(str(f["id"])):
                raise ValueError("the id of a stopped entry is a technical id of the source, never a name")
            if f["tipo"] == "diretta" and f["nome"] != NOME_DIRETTA:

                raise ValueError(
                    f"a direct conversation is called only {NOME_DIRETTA!r}, never by its name"
                )
            if f["tipo"] == "casella" and f["nome"] != NOME_CASELLA:

                raise ValueError(
                    f"a mailbox is called only {NOME_CASELLA!r}, never by its name"
                )
            if f["tipo"] != "diretta" and e_nome_di_diretta(f["nome"]):

                raise ValueError(
                    f"an entry {f['tipo']!r} with the name of a direct conversation: it goes with the type «diretta» and the name "
                    f"{NOME_DIRETTA!r}"
                )
            if f["tipo"] not in TIPI_FERMI or f["perche"] not in PERCHE_FERMI:
                raise ValueError(
                    f"stopped entry with unknown words: type {f['tipo']!r} (known: {', '.join(TIPI_FERMI)}), "
                    f"reason {f['perche']!r} (known: {', '.join(PERCHE_FERMI)})"
                )
            if "/" in str(f["nome"]):
                raise ValueError("the name of a stopped entry is not a path")

    @property
    def niente_di_nuovo(self) -> bool:
        ""
        return self.fatti == 0 and self.da_riprendere == 0


def percorso_dato() -> Path | None:
    ""
    valore = os.environ.get(VARIABILE, "").strip()
    return Path(valore) if valore else None


def scrivi(conto: Conto, percorso: Path | None = None) -> Path | None:
    ""




    dove = percorso or percorso_dato()
    if dove is None:
        return None
    dati = {"schema": SCHEMA, **asdict(conto), "niente_di_nuovo": conto.niente_di_nuovo}
    if dati.get("richiesti_di_nuovo") is None:

        dati.pop("richiesti_di_nuovo", None)

    if not dati.get("giro_intero"):
        dati.pop("giro_intero", None)
    if dati.get("ferme"):
        dati["ferme"] = [dict(f) for f in conto.ferme]
    else:
        dati.pop("ferme", None)

    for campo in ("giorni_chiesti", "tetto_giorni", "nel_margine"):
        if dati.get(campo) is None:
            dati.pop(campo, None)
    try:
        dove.parent.mkdir(parents=True, exist_ok=True)
        tmp = dove.with_name(dove.name + ".tmp")
        tmp.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, dove)
    except OSError:
        return None
    return dove


def leggi(percorso: Path, *, non_prima_di: float | None = None) -> dict | None:
    ""




    try:
        if non_prima_di is not None and percorso.stat().st_mtime < non_prima_di:
            return None
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(dati, dict) or not isinstance(dati.get("fatti"), int) or "unita" not in dati:
        return None
    return dati

""









from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

_CARTELLA_TOOLS = str(Path(__file__).resolve().parents[3] / "tools")
if _CARTELLA_TOOLS not in sys.path:
    sys.path.append(_CARTELLA_TOOLS)
import dati_propri  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[2] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

DATA = Path(
    os.environ.get("SBK_DATA")
    or os.environ.get("SBK_DATA_ROOT")
    or Path.home() / ".sbk-data"
).expanduser()
NAME_INDEX = DATA / "plaud" / "pl-name-index.json"
PERSONE = DATA / "knowledge" / "entities" / "person"

OWNER_CANONICO = dati_propri.carica("sb_plaud", "OWNER", "") or F("il proprietario", "the owner")


_NOME_OWNER_BATTESIMO = (dati_propri.carica("sb_plaud", "OWNER", "") or "\x00").split()[0]

OWNER_TOKENS = frozenset(
    {_NOME_OWNER_BATTESIMO, *dati_propri.carica("sb_plaud", "SOPRANNOMI", [], facoltativa=True)}
)


import titolare as _titolare  # noqa: E402

PROV_PLAUD_O_TITOLARE = "Plaud o " + _titolare.T.it.nome


def norm(s: str | None) -> str:
    ""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = s.replace(".", " ").replace("_", " ")
    return re.sub(r"\s+", " ", s).strip().lower()




DIMINUTIVI: dict[str, str] = {
    "peppe": "giuseppe", "peppino": "giuseppe", "pino": "giuseppe", "beppe": "giuseppe", "pippo": "giuseppe",
    "gigi": "luigi", "gino": "luigi",
    "enzo": "vincenzo", "vince": "vincenzo", "vincy": "vincenzo", "lello": "raffaele",
    "gianni": "giovanni", "nanni": "giovanni", "tonino": "antonio", "toni": "antonio", "tony": "antonio",
    "max": "massimiliano", "mimmo": "domenico", "nino": "antonino", "franco": "francesco", "ciccio": "francesco",
    "checco": "francesco", "teo": "matteo", "ste": "stefano", "stefi": "stefania", "fede": "federico",
    "vale": "valentina", "manu": "emanuele", "lele": "emanuele", "gabri": "gabriele", "ricky": "riccardo",
    "dani": "daniele", "andre": "andrea", "ale": "alessandro", "sandro": "alessandro", "michi": "michele",
    "nico": "nicola", "titti": "concetta",
}

DIMINUTIVI.update(dati_propri.carica("sb_plaud", "DIMINUTIVI_PROPRI", {}, facoltativa=True))

M_IN_A = frozenset(
    [
        "andrea",
        "luca",
        "nicola",
        "mattia",
        "elia",
        "enea",
        "tobia",
        "gianluca",
        "battista",
        "giosue",
        "joshua",
        "noa",
        "zaccaria",
        "geremia",
        "isaia",
        "evangelista",
    ]
    + list(dati_propri.carica("sb_plaud", "M_IN_A_IN_PIU", [], facoltativa=True))
)
F_ALTRO = frozenset(
    [
        "beatrice",
        "irene",
        "adele",
        "agnese",
        "alice",
        "clarice",
        "matilde",
        "rachele",
        "ester",
        "noemi",
        "carmen",
        "miriam",
        "ingrid",
        "nives",
        "iris",
        "desiree",
        "berenice",
        "greta",
        "deborah",
        "ruth",
        "elisabeth",
        "elizabeth",
        "sarah",
        "rebecca",
        "michelle",
        "nicole",
        "rachel",
        "esther",
        "kate",
        "jennifer",
        "karen",
        "allison",
    ]
)
M_ALTRO = frozenset(
    [
        "ivan",
        "alex",
        "cristian",
        "christian",
        "brendan",
        "david",
        "sandro",
        "umberto",
        "marcello",
        "valentino",
        "stefano",
        "simone",
        "michele",
        "daniele",
        "emanuele",
        "gabriele",
        "raffaele",
        "giovanni",
        "gianni",
        "luigi",
        "pasquale",
        "carmine",
        "angelo",
        "mario",
        "marco",
        "domenico",
        "vincenzo",
        "giuseppe",
        "antonio",
        "francesco",
        "alessandro",
        "riccardo",
        "pietro",
        "fabio",
        "massimo",
        "roberto",
        "paolo",
        "giorgio",
        "sergio",
        "claudio",
        "carlo",
        "enrico",
        "federico",
        "lorenzo",
        "matteo",
        "davide",
        "giacomo",
        "filippo",
        "tommaso",
        "edoardo",
        "leonardo",
        "emilio",
        "ernesto",
        "felice",
        "ettore",
        "achille",
        "cesare",
        "ercole",
        "giuliano",
        "adriano",
        "john",
        "james",
        "michael",
        "mark",
        "tom",
        "peter",
        "paul",
        "steve",
        "kevin",
        "ryan",
        "sam",
        "ben",
        "dan",
        "josh",
        "nick",
        "chris",
        "matt",
        "adam",
        "omar",
        "ali",
        "ahmed",
        "mohamed",
        "karim",
        "jean",
        "pierre",
        "hans",
        "jan",
        "lars",
        "sven",
        "igor",
        "oleg",
        "dmitri",
        "sergei",
        "yuri",
        "jordan",
    ]
    + list(dati_propri.carica("sb_plaud", "M_ALTRO_IN_PIU", [], facoltativa=True))
)
NOMI_ITALIANI = frozenset(
    [
        "stefano",
        "veronica",
        "vincenzo",
        "umberto",
        "domenico",
        "luca",
        "marco",
        "pietro",
        "mauro",
        "cristian",
        "stefania",
        "alex",
        "marcello",
        "giuseppe",
        "luigi",
        "angelo",
        "mario",
        "riccardo",
        "antonio",
        "sandro",
        "valentino",
        "andrea",
        "francesca",
        "federica",
        "giovanni",
        "simone",
        "alessandro",
        "alessandra",
        "francesco",
        "paolo",
        "roberto",
        "massimo",
        "fabio",
        "giorgio",
        "sergio",
        "claudio",
        "carlo",
        "enrico",
        "federico",
        "lorenzo",
        "matteo",
        "davide",
        "giacomo",
        "filippo",
        "tommaso",
        "edoardo",
        "leonardo",
        "michele",
        "daniele",
        "emanuele",
        "gabriele",
        "raffaele",
        "gianni",
        "pasquale",
        "carmine",
        "anna",
        "maria",
        "giulia",
        "chiara",
        "sara",
        "laura",
        "elena",
        "valentina",
        "martina",
        "silvia",
        "paola",
        "roberta",
        "monica",
        "barbara",
        "cristina",
        "simona",
        "daniela",
        "alessia",
        "ilaria",
        "elisa",
        "serena",
        "giorgia",
        "marta",
        "valeria",
        "claudia",
        "teresa",
        "rosa",
        "carmela",
        "concetta",
        "antonella",
        "manuela",
        "lucia",
        "angela",
        "patrizia",
        "rita",
        "nadia",
        "emma",
        "noemi",
        "beatrice",
        "irene",
        "alice",
        "matilde",
        "nicola",
        "mattia",
        "gianluca",
        "ciro",
        "gennaro",
        "rocco",
        "emilio",
        "ernesto",
        "felice",
        "ettore",
        "giuliano",
        "adriano",
        "maurizio",
        "gaetano",
        "alfonso",
        "biagio",
        "cosimo",
        "nunzio",
        "rosario",
        "sabato",
        "gerardo",
        "aniello",
        "arturo",
        "bruno",
        "corrado",
        "dario",
        "elio",
        "franco",
        "guido",
        "ivan",
        "jacopo",
        "lino",
        "nicolo",
        "orazio",
        "piero",
        "renato",
        "renzo",
        "rino",
        "sebastiano",
        "silvio",
        "tiziano",
        "ugo",
        "vittorio",
        "walter",
        "fabrizio",
        "luciano",
        "flavio",
        "christian",
        "domenica",
        "ludovica",
        "camilla",
        "giovanna",
        "loredana",
        "lorena",
        "mara",
        "marina",
        "michela",
        "nicoletta",
        "ornella",
        "raffaella",
        "sabrina",
        "sonia",
        "tiziana",
        "vanessa",
        "viviana",
        "eleonora",
        "dana",
    ]
    + list(dati_propri.carica("sb_plaud", "NOMI_ITALIANI_IN_PIU", [], facoltativa=True))
)
EXTRA_PERSONA = frozenset(
    [
        "agostino",
        "amedeo",
        "arnaldo",
        "guglielmo",
        "marcantonio",
        "gianmarco",
        "diego",
        "alessio",
        "giulio",
        "annalisa",
        "gaia",
        "giada",
        "mirko",
        "valerio",
        "manuel",
        "anita",
        "victor",
        "william",
        "sean",
        "steve",
        "mark",
        "mary",
        "dimitri",
        "leo",
        "nicole",
        "miriam",
        "brendan",
        "emma",
        "luana",
        "gianpaolo",
        "gianfranco",
        "pierluigi",
        "giancarlo",
        "carla",
        "carolina",
        "franz",
        "jason",
        "robert",
        "richard",
        "george",
        "frank",
        "luis",
        "carlos",
        "pedro",
        "juan",
        "jose",
        "nunzia",
        "assunta",
        "immacolata",
        "filomena",
        "carmen",
        "vito",
        "saverio",
        "ignazio",
        "bartolomeo",
        "benedetto",
        "camillo",
        "cristiano",
        "denis",
        "eugenio",
        "ezio",
        "fausto",
        "ferdinando",
        "fernando",
        "flavia",
        "gilberto",
        "gioele",
        "girolamo",
        "graziano",
        "italo",
        "lucio",
        "luciana",
        "marisa",
        "milena",
        "mirella",
        "natalia",
        "oscar",
        "ottavio",
        "patrick",
        "raimondo",
        "remo",
        "romano",
        "rossella",
        "samuele",
        "santo",
        "santino",
        "severino",
        "silvano",
        "stella",
        "tullio",
        "ivano",
        "dana",
    ]
    + list(dati_propri.carica("sb_plaud", "EXTRA_PERSONA_IN_PIU", [], facoltativa=True))
)

NON_NOMI = frozenset(
    [
        "speaker",
        "rumore",
        "varie",
        "demo",
        "unknown",
        "sconosciuto",
        "misto",
        "voce",
        "partner",
        "partnership",
        "team",
        "ceo",
        "cfo",
        "cto",
        "ufficio",
        "studio",
        "the",
        "and",
        "di",
        "de",
        "da",
        "la",
        "le",
        "lo",
        "il",
        "del",
        "della",
        "dei",
        "per",
        "con",
        "non",
        "che",
    ]
)


def genere_nome(primo: str | None) -> str:
    ""

    t = norm(primo).split()
    if not t:
        return ""
    p = DIMINUTIVI.get(t[0], t[0])
    if p in M_IN_A or p in M_ALTRO:
        return "m"
    if p in F_ALTRO:
        return "f"
    if len(p) >= 3 and p.endswith("a"):
        return "f"
    if len(p) >= 3 and p.endswith("o"):
        return "m"
    return ""


def e_italiano(primo: str | None) -> bool | None:
    t = norm(primo).split()
    if not t:
        return None
    return DIMINUTIVI.get(t[0], t[0]) in NOMI_ITALIANI


def nome_intero(token: str) -> str:
    ""
    n = norm(token)
    return DIMINUTIVI.get(n, alias_kb().get(n, n))


def e_owner(nome: str | None) -> bool:
    n = norm(nome)
    return n in OWNER_TOKENS or n == OWNER_CANONICO or n.startswith(OWNER_CANONICO)


@lru_cache(maxsize=1)
def alias_kb() -> dict[str, str]:
    ""




    if not NAME_INDEX.exists():
        return {}
    try:
        alias = json.loads(NAME_INDEX.read_text()).get("alias") or {}
    except (OSError, json.JSONDecodeError):
        return {}
    base = (
        NOMI_ITALIANI | M_ALTRO | F_ALTRO | M_IN_A | EXTRA_PERSONA | frozenset(DIMINUTIVI.values())
    )
    out: dict[str, str] = {}
    for a, ids in alias.items():
        a = norm(a)
        if (
            " " in a
            or not a.isalpha()
            or len(a) < 3
            or a in NON_NOMI
            or a in base
            or a in DIMINUTIVI
        ):
            continue
        primi = set()
        for pid in ids[:5]:
            p = PERSONE / f"{pid}.json"
            try:


                with p.open(errors="ignore") as fh:
                    testa = fh.read(2000)
            except OSError:
                continue
            m = re.search(r'"canonical_name":\s*"((?:[^"\\]|\\.)*)"', testa)
            t = norm(json.loads(f'"{m.group(1)}"') if m else "").split()
            if t:
                primi.add(t[0])

        primi = {
            f
            for f in primi
            if f in base and f[:2] == a[:2] and len(a) < len(f) and not a.startswith(f)
        }
        if len(primi) == 1:
            out[a] = primi.pop()
    return out


def nomi_persona(etichette: Iterable[str] | None = None, con_alias: bool = True) -> frozenset[str]:
    ""

    base = set(NOMI_ITALIANI | M_ALTRO | F_ALTRO | M_IN_A | EXTRA_PERSONA | OWNER_TOKENS)
    base |= set(DIMINUTIVI) | set(DIMINUTIVI.values())
    if con_alias:
        base |= set(alias_kb())
    for e in etichette or ():
        t = norm(e).split()
        if t and t[0].isalpha() and len(t[0]) >= 3 and t[0] not in NON_NOMI:
            base.add(t[0])
    return frozenset(base - NON_NOMI)


def corrisponde(nome: str, etichetta: str) -> bool:
    ""
    n = norm(nome)
    if not n:
        return False
    if (
        len(n.split()) > 1
    ):
        primo, resto = n.split()[0], set(n.split()[1:])
        toks = norm(etichetta).split()
        if e_owner(n):
            return e_owner(etichetta) or norm(etichetta) == OWNER_CANONICO
        return corrisponde(primo, etichetta) and (len(toks) == 1 or bool(resto & set(toks[1:])))
    if e_owner(etichetta) or norm(etichetta) == OWNER_CANONICO:
        return e_owner(n) or nome_intero(n) == _NOME_OWNER_BATTESIMO
    toks = norm(etichetta).split()
    pieni = {nome_intero(t) for t in toks}
    return n in toks or nome_intero(n) in toks or nome_intero(n) in pieni

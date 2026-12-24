""











































from __future__ import annotations

import datetime as _dt
import fcntl
import importlib.util
import json
import os
import uuid
from collections.abc import Callable, Iterable
from pathlib import Path
from types import ModuleType
from typing import Any

from audio.au_scheda import FONTI, RELATIVI, percorso, radice_dato

VIE = ("app", "chat", "interpretata")

CAMPI = ("id", "quando", "via", "da", "testo", "nome", "scheda", "stesso_di", "fonte", "ritira")

COME = (
    "da_owner",
    "stessa_persona",
    "email",
    "alias",
    "nome_unico",
    "nome_dominante",
    "nessuna_scheda",
    "piu_schede",
    "una_parola",
)

SENZA_SCHEDA = ("nessuna_scheda", "piu_schede", "una_parola")

_TOOLS = Path(__file__).resolve().parents[1]
_XS = _TOOLS / "cross-source" / "xs-l2-plaud-incontri.py"
_KA = _TOOLS / "knowledge_aliases.py"
_A_CAPO_STRANI = {c: f"\\u{c:04x}" for c in (0x85, 0x2028, 0x2029)}


class RigaNonValida(ValueError):
    ""




_MODULI: dict[str, ModuleType] = {}


def _carica(nome: str, p: Path) -> ModuleType:
    if nome not in _MODULI:
        spec = importlib.util.spec_from_file_location(nome, p)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {p}")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _MODULI[nome] = m
    return _MODULI[nome]


def stadio_plaud() -> ModuleType:
    ""
    return _carica("_au_xs_l2_plaud_incontri", _XS)


def norm(s: str | None) -> str:
    return stadio_plaud().norm(s)





def percorso_registro(radice: Path | None = None) -> Path:
    return percorso("identita_owner", radice)


def _adesso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _accoda(p: Path, righe: list[dict]) -> None:
    ""
    p.parent.mkdir(parents=True, exist_ok=True)
    dati = "".join(
        json.dumps(r, ensure_ascii=False).translate(_A_CAPO_STRANI) + "\n" for r in righe
    ).encode()
    while True:
        fd = os.open(p, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                if os.fstat(fd).st_ino != os.stat(p).st_ino:
                    continue
            except FileNotFoundError:
                continue
            fine = os.fstat(fd).st_size
            pezzo = dati
            if fine and os.pread(fd, 1, fine - 1) != b"\n":
                pezzo = b"\n" + pezzo
            resto = memoryview(pezzo)
            while resto:
                resto = resto[os.write(fd, resto) :]
            os.fsync(fd)
            return
        finally:
            os.close(fd)


def _testata(prefisso: str, via: str, da: str, testo: str, quando: str | None) -> dict:
    if via not in VIE:
        raise RigaNonValida(f"'via' «{via}» does not exist, the valid ones are {', '.join(VIE)}")
    if not (testo or "").strip():
        raise RigaNonValida("the owner's text is missing")
    quando = quando or _adesso()
    try:
        _dt.datetime.fromisoformat(quando)
    except ValueError as e:
        raise RigaNonValida(f"'quando' «{quando}» is not a date") from e
    if "T" not in quando:
        raise RigaNonValida("'quando' also needs the time")
    return {"id": f"{prefisso}-{uuid.uuid4().hex[:12]}", "quando": quando, "via": via, "da": da or "", "testo": testo.strip()}


def _controlla(r: dict) -> dict:
    strani = sorted(
        set(r) - {"quando", "via", "da", "testo", "nome", "scheda", "stesso_di", "fonte"}
    )
    if strani:
        raise RigaNonValida(f"fields the register does not know, {', '.join(strani)}")
    nome = (r.get("nome") or "").strip() if isinstance(r.get("nome"), str) else ""
    if not norm(nome):
        raise RigaNonValida("the name is missing")
    scheda = (r.get("scheda") or "").strip() if isinstance(r.get("scheda"), str) else ""
    stesso = (r.get("stesso_di") or "").strip() if isinstance(r.get("stesso_di"), str) else ""
    if bool(scheda) == bool(stesso):
        raise RigaNonValida("a row gives either the card or the same person, one of the two")
    if scheda and not scheda.startswith("person_"):
        raise RigaNonValida(f"«{scheda}» is not a person card")
    if stesso and norm(stesso) == norm(nome):
        raise RigaNonValida("a name is the same person as itself")
    fonte = r.get("fonte") or ""
    if fonte and fonte not in FONTI:
        raise RigaNonValida(f"source «{fonte}» does not exist")
    t = _testata("i", r.get("via") or "", r.get("da") or "", r.get("testo") or "", r.get("quando"))
    out = {**t, "nome": nome}
    out.update({"scheda": scheda} if scheda else {"stesso_di": stesso})
    if fonte:
        out["fonte"] = fonte
    return out


def aggiungi(righe: Iterable[dict], p: Path | None = None) -> list[dict]:
    ""
    pronte = [_controlla(dict(r)) for r in righe]
    if pronte:
        _accoda(p or percorso_registro(), pronte)
    return pronte


def leggi(p: Path | None = None) -> list[dict]:
    ""
    return _leggi(p or percorso_registro())[0]


def _leggi(p: Path) -> tuple[list[dict], int]:
    if not p.exists():
        return [], 0
    out, rotte = [], 0
    for linea in p.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        try:
            r = json.loads(linea)
            if not isinstance(r, dict) or not r.get("id"):
                raise ValueError("row without id")
        except ValueError:
            rotte += 1
            continue
        out.append(r)
    return out, rotte


def _ritirate(righe: list[dict]) -> set[str]:
    ""
    fuori: set[str] = set()
    for r in reversed(righe):
        if r["id"] not in fuori and r.get("ritira"):
            fuori.add(r["ritira"])
    return fuori


def ritira(id_riga: str, *, via: str, testo: str, da: str = "", quando: str | None = None, p: Path | None = None) -> dict:
    ""
    p = p or percorso_registro()
    righe = leggi(p)
    if not any(r["id"] == id_riga for r in righe):
        raise RigaNonValida(f"the register has no row {id_riga}")
    if id_riga in _ritirate(righe):
        raise RigaNonValida(f"row {id_riga} is already withdrawn")
    riga = {**_testata("r", via, da, testo, quando), "ritira": id_riga}
    _accoda(p, [riga])
    return riga


def stato(righe: list[dict] | None = None, p: Path | None = None) -> dict[str, Any]:
    ""






    rotte = 0
    if righe is None:
        righe, rotte = _leggi(p or percorso_registro())
    fuori = _ritirate(righe)
    schede: dict[str, dict] = {}
    padre: dict[str, str] = {}

    def _radice(x: str) -> str:
        padre.setdefault(x, x)
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    vive = 0
    for i, r in enumerate(righe):
        if r["id"] in fuori or r.get("ritira"):
            continue
        n = norm(r.get("nome"))
        if not n:
            continue
        vive += 1
        if r.get("scheda"):
            schede[n] = {
                "scheda": r["scheda"],
                "riga": r["id"],
                "quando": r.get("quando") or "",
                "ordine": i,
            }
            _radice(n)
        elif r.get("stesso_di") and norm(r["stesso_di"]):
            a, b = _radice(n), _radice(norm(r["stesso_di"]))
            if a != b:
                padre[a] = b
    gruppi: dict[str, set[str]] = {}
    for x in list(padre):
        gruppi.setdefault(_radice(x), set()).add(x)
    per_nome = {x: frozenset(g) for g in gruppi.values() for x in g}
    contraddizioni = []
    for g in gruppi.values():
        dette = {schede[x]["scheda"] for x in g if x in schede}
        if len(dette) > 1:
            contraddizioni.append({"nomi": sorted(g), "schede": sorted(dette)})
    return {
        "schede": schede,
        "gruppi": per_nome,
        "contraddizioni": contraddizioni,
        "vive": vive,
        "ritirate": sum(r["id"] in fuori for r in righe),
        "rotte": rotte,
    }


def schede_per_nome(radice: Path | None = None) -> dict[str, str]:
    ""



    st = stato(p=percorso_registro(radice))
    out: dict[str, str] = {}
    for n, gruppo in st["gruppi"].items():
        dette = [st["schede"][x] for x in gruppo if x in st["schede"]]
        if dette:
            out[n] = max(dette, key=lambda d: d["ordine"])["scheda"]
    return out





class Identita:
    ""




    def __init__(self, radice: Path | None = None, *, una_parola_solo_alias: bool = False) -> None:
        self.radice = radice or radice_dato()
        self.una_parola_solo_alias = una_parola_solo_alias
        self._xs = stadio_plaud()
        self._xs.PERSON_DIR = percorso("kb_persone", self.radice)
        self._dir_persone = self._xs.PERSON_DIR

        self.per_nome, self.nomi_kb = (
            self._xs.indice_persone() if self._dir_persone.is_dir() else ({}, {})
        )
        ka = _carica("_au_knowledge_aliases", _KA)
        self._ka = ka
        self._alias_path = self.radice / RELATIVI.get("kb_alias", "knowledge/aliases.json")
        self._store = self._leggi_alias()
        self.canonici = self._canonici()
        self.registro = stato(p=percorso_registro(self.radice))
        self._email: dict[str, set[str]] | None = None

    def _leggi_alias(self) -> dict:
        try:
            d = json.loads(self._alias_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return (d.get("aliases") or {}) if isinstance(d, dict) else {}

    def alias(self, nome: str) -> dict | None:
        ""
        e = self._store.get(self._ka._norm(nome))
        if not e:
            return None
        return {
            "name": e.get("canonical", ""),
            "entity_id": e.get("entity_id", ""),
            "via": "alias-store",
        }

    def _canonici(self) -> dict[str, str]:
        ""
        visti: dict[str, set[str]] = {}
        for v in self._store.values():
            if str(v.get("entity_id", "")).startswith("person_") and v.get("canonical"):
                visti.setdefault(norm(v["canonical"]), set()).add(v["entity_id"])
        return {n: next(iter(p)) for n, p in visti.items() if len(p) == 1}

    def _indice_email(self) -> dict[str, set[str]]:
        ""
        if self._email is None:
            self._email = {}
            for f in self._dir_persone.iterdir() if self._dir_persone.exists() else []:
                if not f.name.endswith(".json") or f.name.startswith("_"):
                    continue
                try:
                    d = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                pid = d.get("entity_id") or ""
                if pid not in self.nomi_kb:
                    continue
                for x in d.get("facts") or []:
                    if x.get("attribute") == "contact.email" and isinstance(x.get("value"), str):
                        self._email.setdefault(x["value"].strip().lower(), set()).add(pid)
        return self._email

    def per_email(self, email: str) -> str | None:
        schede = self._indice_email().get((email or "").strip().lower()) or set()
        return next(iter(schede)) if len(schede) == 1 else None

    def _dal_kb(self, nome: str) -> tuple[str | None, str]:
        ""
        n = norm(nome)
        risolvi: Callable = self._xs.risolvi
        if self.una_parola_solo_alias and len(n.split()) == 1:
            hit = self.alias(nome)
            pid = (
                hit["entity_id"]
                if hit and str(hit.get("entity_id")).startswith("person_")
                else None
            )
            return (pid, "alias") if pid else (None, "una_parola")
        if risolvi(nome, {}, self.alias, None):
            return risolvi(nome, {}, self.alias, None), "alias"
        pid = risolvi(nome, self.per_nome, self.alias, self.canonici)
        quante = len(self.per_nome.get(n) or [])
        if pid:
            if n in self.canonici or quante <= 1:
                return pid, "nome_unico"
            return pid, "nome_dominante"
        return None, ("piu_schede" if quante > 1 else "nessuna_scheda")

    def schede_col_nome(self, nome: str) -> int:
        ""


        return len(self.per_nome.get(norm(nome)) or [])

    def risolvi(self, nome: str, email: str = "") -> dict[str, Any]:
        ""

        n = norm(nome)
        esito = {
            "persona_id": "",
            "come": "nessuna_scheda",
            "nome_kb": "",
            "riga": "",
            "altrimenti": "",
        }
        if not n:
            return esito
        gruppo = self.registro["gruppi"].get(n, frozenset({n}))
        dette = [
            self.registro["schede"][x] | {"nome": x} for x in gruppo if x in self.registro["schede"]
        ]
        if dette:
            s = max(dette, key=lambda d: d["ordine"])
            pid_kb, _ = self._dal_kb(nome)
            esito.update(
                persona_id=s["scheda"],
                come="da_owner" if s["nome"] == n else "stessa_persona",
                riga=s["riga"],
                altrimenti=pid_kb if pid_kb and pid_kb != s["scheda"] else "",
            )
        elif email and (pid := self.per_email(email)):
            esito.update(persona_id=pid, come="email")
        else:
            pid, come = self._dal_kb(nome)
            if pid:
                esito.update(persona_id=pid, come=come)
            elif len(gruppo) > 1:
                altri = {p for x in gruppo - {n} if (p := self._dal_kb(x)[0])}
                if len(altri) == 1:
                    esito.update(persona_id=next(iter(altri)), come="stessa_persona")
                else:
                    esito.update(come="piu_schede" if altri else come)
            else:
                esito.update(come=come)
        esito["nome_kb"] = self.nomi_kb.get(esito["persona_id"], "")
        return esito

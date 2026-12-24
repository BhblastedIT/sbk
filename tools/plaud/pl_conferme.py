#!/usr/bin/env python3
""































from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import sys
import unicodedata
import uuid
from collections.abc import Iterable
from pathlib import Path



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402


_TOOLS = str(Path(__file__).resolve().parents[1])
if _TOOLS not in sys.path:
    sys.path.append(_TOOLS)
import titolare as _titolare  # noqa: E402

VIE = ("app", "chat", "interpretata")

CAMPI = ("nome", "non_e", "non_c_era", "voce_mista", "non_persona", "fondo", "non_so")

ALTRI = ("nota", "fonte", "prova_a_freddo", "sospesa")
NON_PERSONE = ("rumore", "cameriere")


A_CAPO_STRANI = {c: f"\\u{c:04x}" for c in (0x85, 0x2028, 0x2029)}

PAROLE_NON_PERSONA = {
    "rumore": "rumore",
    "rumori": "rumore",
    "rumore di fondo": "rumore",
    "fondo": "rumore",
    "sottofondo": "rumore",
    "voce di fondo": "rumore",
    "voci di fondo": "rumore",
    "tv": "rumore",
    "televisione": "rumore",
    "radio": "rumore",
    "musica": "rumore",
    "cameriere": "cameriere",
    "cameriera": "cameriere",
    "camerieri": "cameriere",
}


class RigaNonValida(ValueError):
    ""


def percorso() -> Path:
    dati = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
    return dati / "plaud" / "quadro" / "conferme-owner.jsonl"


def percorso_libere(conferme: Path | None = None) -> Path:
    ""
    return (conferme or percorso()).with_name("risposte-libere.jsonl")


def norm(s: str | None) -> str:
    ""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = s.replace(".", " ").replace("_", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def non_persona(parola: str | None) -> str | None:
    ""
    n = norm(parola)
    if n in PAROLE_NON_PERSONA:
        return PAROLE_NON_PERSONA[n]
    senza = re.sub(r"^(?:un|una|uno|il|lo|la|i|gli|le|del|della|dei|delle)\s+", "", n)
    return PAROLE_NON_PERSONA.get(senza)





def _accoda(p: Path, righe: list[dict]) -> None:
    ""
    p.parent.mkdir(parents=True, exist_ok=True)
    righe_testo = [json.dumps(r, ensure_ascii=False).translate(A_CAPO_STRANI) for r in righe]
    try:
        dati = "".join(x + "\n" for x in righe_testo).encode()
    except UnicodeEncodeError as e:
        raise RigaNonValida("the text has a character that cannot be written") from e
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
            if fine and os.pread(fd, 1, fine - 1) != b"\n":
                dati = (
                    b"\n" + dati
                )
            resto = memoryview(dati)
            while resto:
                resto = resto[os.write(fd, resto) :]
            os.fsync(fd)
            return
        finally:
            os.close(fd)


def _adesso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _testata(prefisso: str, via: str, da: str, testo: str, quando: str | None) -> dict:
    if via not in VIE:
        raise RigaNonValida(f"via «{via}» does not exist, the valid ones are {', '.join(VIE)}")
    if not (testo or "").strip():
        raise RigaNonValida(F(f"manca il testo {_titolare.T.it.di}", "your text is missing"))
    quando = quando or _adesso()
    try:
        dt.datetime.fromisoformat(quando)
    except ValueError as e:
        raise RigaNonValida(f"'quando' «{quando}» is not a date") from e
    if "T" not in quando:
        raise RigaNonValida("'quando' also needs the time")
    return {
        "id": f"{prefisso}-{uuid.uuid4().hex[:12]}",
        "via": via,
        "da": da or "",
        "quando": quando,
        "testo": testo.strip(),
    }


def _controlla(r: dict) -> dict:
    ""
    ammessi = {"file_id", "slot", "via", "da", "quando", "testo", *CAMPI, *ALTRI}
    strani = sorted(set(r) - ammessi)
    if strani:
        raise RigaNonValida(f"fields the register does not know, {', '.join(strani)}")
    for k in ("file_id", "slot"):
        if not isinstance(r.get(k), str) or not r[k].strip():
            raise RigaNonValida(f"manca {k}")
    c = {k: r[k] for k in CAMPI if r.get(k)}
    for k in ("nome", "non_e", "non_c_era"):
        if k in c and (not isinstance(c[k], str) or not norm(c[k])):
            raise RigaNonValida(f"{k} deve essere un nome")
    if not c:
        raise RigaNonValida("says nothing about the voice")
    if c.get("non_so") and len(c) > 1:
        raise RigaNonValida("«non so» stands alone")
    if c.get("fondo") and c.setdefault("non_persona", "rumore") != "rumore":
        raise RigaNonValida("background voice and waiter together")
    np_ = c.get("non_persona")
    if np_ and np_ not in NON_PERSONE:
        raise RigaNonValida(
            F(
                f"non_persona può essere {' o '.join(NON_PERSONE)}",
                f"non_persona can be {' or '.join(NON_PERSONE)}",
            )
        )
    if np_ == "rumore":
        c["fondo"] = True
    if c.get("nome"):
        if non_persona(c["nome"]):
            raise RigaNonValida(f"«{c['nome']}» is not a person's name, it goes in non_persona")
        if np_:
            raise RigaNonValida("a name and a non-person together")
        if any(norm(c["nome"]) == norm(c.get(k)) for k in ("non_e", "non_c_era")):
            raise RigaNonValida("the same name said and denied in the same row")
    testata = _testata("c", r.get("via") or "", r.get("da") or "", r.get("testo") or "", r.get("quando"))
    out = {"id": testata["id"], "file_id": r["file_id"], "slot": r["slot"], **c}
    if not c.get("nome"):
        out.setdefault("non_e", None)
    out.update({k: r[k] for k in ALTRI if r.get(k)})
    out.update({k: testata[k] for k in ("via", "da", "quando", "testo")})
    if not out.get("fonte"):
        da = f", {out['da']}" if out["da"] else ""
        out["fonte"] = (
            f"{_titolare.T.it.Nome} {out['quando'][:16]} ({out['via']}{da}): «{out['testo']}»"
        )
    return out


def aggiungi(righe: Iterable[dict], p: Path | None = None) -> list[dict]:
    ""
    pronte = [_controlla(dict(r)) for r in righe]
    if pronte:
        _accoda(p or percorso(), pronte)
    return pronte


def ritira(id_riga: str, *, via: str, testo: str, da: str = "", quando: str | None = None, p: Path | None = None) -> dict:
    ""

    p = p or percorso()
    if id_riga.startswith("l-"):
        return _ritira_libera(id_riga, _testata("r", via, da, testo, quando), percorso_libere(p))
    righe = leggi(p)
    bersaglio = next((r for r in righe if r["id"] == id_riga), None)
    if bersaglio is None:
        raise RigaNonValida(f"the register has no row {id_riga}")
    if id_riga in _ritirate(righe):
        raise RigaNonValida(f"row {id_riga} is already withdrawn")
    t = _testata("r", via, da, testo, quando)
    riga = {
        "id": t["id"],
        "file_id": bersaglio["file_id"],
        "slot": bersaglio["slot"],
        "ritira": id_riga,
        "non_e": None,
        **{k: t[k] for k in ("via", "da", "quando", "testo")},
        "fonte": f"{_titolare.T.it.Nome} {t['quando'][:16]} ({via}), ritira {id_riga}: «{t['testo']}»",
    }
    _accoda(p, [riga])
    return riga


def _ritira_libera(id_riga: str, t: dict, f: Path) -> dict:
    righe = _righe_libere(f)
    r = next((x for x in righe if x["id"] == id_riga), None)
    if r is None:
        raise RigaNonValida(f"there is no answer {id_riga}")
    if id_riga in _ritirate(righe):
        raise RigaNonValida(f"answer {id_riga} is already withdrawn")
    riga = {"id": t["id"], "file_id": r.get("file_id") or "", "slot": r.get("slot") or "", "ritira": id_riga, **{k: t[k] for k in ("via", "da", "quando", "testo")}}
    _accoda(f, [riga])
    return riga


def aggiungi_libera(testo: str, *, via: str, da: str = "", file_id: str = "", slot: str = "", quando: str | None = None, p: Path | None = None) -> dict:
    ""

    t = _testata("l", via, da, testo, quando)
    riga = {"id": t["id"], "file_id": file_id, "slot": slot, "stato": "da capire", **{k: t[k] for k in ("via", "da", "quando", "testo")}}
    _accoda(percorso_libere(p), [riga])
    return riga





def _leggi(p: Path) -> tuple[list[dict], int]:
    if not p.exists():
        return [], 0
    out, rotte = [], 0
    for linea in p.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        try:
            r = json.loads(linea)
            if not isinstance(r, dict) or not r.get("file_id") or not r.get("slot"):
                raise ValueError("row without voice")
        except ValueError:
            rotte += 1
            continue
        r.setdefault("id", "v-" + hashlib.sha256(linea.strip().encode()).hexdigest()[:12])
        out.append(r)
    return out, rotte


def leggi(p: Path | None = None) -> list[dict]:
    ""
    return _leggi(p or percorso())[0]


def libere(p: Path | None = None, *, st: dict | None = None) -> list[dict]:
    ""
    capite = (st or stato(p=p))["risposte"]
    return [r for r in tutte_libere(p) if r["id"] not in capite]


def tutte_libere(p: Path | None = None) -> list[dict]:
    ""
    righe = _righe_libere(percorso_libere(p))
    fuori = _ritirate(righe)
    return [r for r in righe if not r.get("ritira") and r["id"] not in fuori]


def _righe_libere(f: Path) -> list[dict]:
    out = []
    for linea in f.read_text(encoding="utf-8").splitlines() if f.exists() else []:
        try:
            r = json.loads(linea)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("id"):
            out.append(r)
    return out


def _ritirate(righe: list[dict]) -> set[str]:
    ""
    fuori: set[str] = set()
    for r in reversed(righe):
        if r["id"] not in fuori and r.get("ritira"):
            fuori.add(r["ritira"])
    return fuori


def _stesso(a: str | None, b: str | None) -> bool:
    ""
    ta, tb = set(norm(a).split()), set(norm(b).split())
    return bool(ta and tb) and (ta <= tb or tb <= ta)


def stato(righe: list[dict] | None = None, p: Path | None = None) -> dict:
    ""








    rotte = 0
    if righe is None:
        righe, rotte = _leggi(p or percorso())
    fuori = _ritirate(righe)
    voci: dict[tuple[str, str], dict] = {}
    assenti: dict[str, dict[str, str]] = {}
    risposte: dict[str, list[str]] = {}
    confermate: set[str] = set()
    contraddizioni: list[str] = []
    vive = 0
    for r in righe:
        if r["id"] in fuori or r.get("ritira"):
            continue
        vive += 1
        fid, slot = r["file_id"], r["slot"]
        v = voci.setdefault(
            (fid, slot),
            {
                "nome": None,
                "non_e": [],
                "voce_mista": False,
                "non_persona": None,
                "fondo": False,
                "non_so": False,
                "sospesa": "",
                "nota": "",
                "quando": "",
                "righe": [],
            },
        )
        v["righe"].append(r["id"])
        v["quando"] = r.get("quando") or v["quando"]
        if r.get("da"):
            risposte.setdefault(r["da"], []).append(r["id"])
        if r.get("sospesa"):
            v["sospesa"] = r["sospesa"]
        if r.get("non_so"):
            v["non_so"] = True
            continue
        confermate.add(fid)
        v["non_so"] = False
        v["nota"] = r.get("nota") or v["nota"]
        nota = (r.get("nota") or "").lower()
        if r.get("voce_mista") or "mista" in nota or "fusa" in nota:
            v["voce_mista"] = True
        nome = r.get("nome") or r.get(
            "nome_vero"
        )
        np_ = r.get("non_persona") or ("rumore" if r.get("fondo") else None)
        if nome and non_persona(nome):
            np_, nome = non_persona(nome), None
        if r.get("non_e"):
            if v["nome"] and _stesso(v["nome"], r["non_e"]):
                v["nome"] = None
            if v["non_persona"] and v["non_persona"] == non_persona(r["non_e"]):
                v["non_persona"], v["fondo"] = None, False
            if norm(r["non_e"]) not in {norm(x) for x in v["non_e"]}:
                v["non_e"].append(r["non_e"])
        if r.get("non_c_era"):
            n = norm(r["non_c_era"])
            assenti.setdefault(fid, {})[n] = r["id"]
            for (f2, s2), w in voci.items():
                if f2 == fid and norm(w["nome"]) == n:
                    w["nome"] = None
                    if n not in {norm(x) for x in w["non_e"]}:
                        w["non_e"].append(r["non_c_era"])
        if np_:
            v["nome"], v["non_persona"], v["fondo"] = None, np_, np_ == "rumore"
        if nome:
            v["nome"], v["non_persona"], v["fondo"] = nome, None, False
            v["non_e"] = [x for x in v["non_e"] if norm(x) != norm(nome)]
    for (fid, slot), v in voci.items():
        if v["nome"] and norm(v["nome"]) in assenti.get(fid, {}):
            contraddizioni.append(
                F(
                    f"{fid[:8]} {slot}, {_titolare.T.it.Nome} ha detto che è {v['nome']} e che {v['nome']} non c'era",
                    f"{fid[:8]} {slot}, {_titolare.T.en.Nome} said it is {v['nome']} and that {v['nome']} was not there",
                )
            )
    return {
        "voci": voci,
        "assenti": assenti,
        "confermate": confermate,
        "risposte": risposte,
        "contraddizioni": contraddizioni,
        "vive": vive,
        "ritirate": sum(r["id"] in fuori for r in righe),
        "rotte": rotte,
    }


def per_voce(righe: list[dict] | None = None, p: Path | None = None) -> dict[tuple[str, str], dict]:
    ""









    st = stato(righe, p)
    out: dict[tuple[str, str], dict] = {}
    for (fid, slot), v in st["voci"].items():
        assenti = sorted(st["assenti"].get(fid, {}))
        if not (v["nome"] or v["non_e"] or v["voce_mista"] or v["non_persona"] or assenti):
            continue
        out[(fid, slot)] = {
            "file_id": fid,
            "slot": slot,
            "nome": v["nome"],
            "non_persona": v["non_persona"],
            "fondo": v["fondo"],
            "voce_mista": v["voce_mista"],
            "nota": v["nota"],
            "non_e": v["non_e"][-1] if v["non_e"] else "",
            "non_e_tutti": list(v["non_e"]),
            "non_c_era": assenti[0] if assenti else "",
            "non_c_era_tutti": assenti,
        }
    return out


def con_risposta(righe: list[dict] | None = None, p: Path | None = None) -> set[str]:
    ""
    return set(stato(righe, p)["confermate"])

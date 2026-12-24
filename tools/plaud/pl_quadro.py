#!/usr/bin/env python3
"""Plaud speaker overview: who speaks in each recording, the minutes still without a name and how solid each name is; writes quadro.json (--print-only only prints)."""



































from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools import titolare as _titolare  # noqa: E402
from tools.plaud.pl_context_emit import emit_all  # noqa: E402





from tools.plaud.pl_write_history import (  # noqa: E402
    rinomine_di_voce,
    scritture_valide,
)
from tools.plaud.pl_write_history import (  # noqa: E402
    scritture_nostre as scritture_nostre_dello_storico,
)
from tools.plaud.regole.nomi import PROV_PLAUD_O_TITOLARE  # noqa: E402

_CARTELLA_TOOLS = str(Path(__file__).resolve().parents[2] / "tools")
if _CARTELLA_TOOLS not in sys.path:
    sys.path.append(_CARTELLA_TOOLS)
import dati_propri  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402


_NOME_PROPRIETARIO = dati_propri.carica("sb_plaud", "NOME_OWNER", "") or F(
    "il proprietario", "the owner"
)
_NOME_PROPRIETARIO_MIN = _NOME_PROPRIETARIO.lower()

_PEZZI_OWNER = dati_propri.carica("sb_plaud", "OWNER", "").split() or ["\x00"]


_ETICHETTA_TITOLARE = (dati_propri.carica("sb_plaud", "OWNER", "") or "owner").split()[0]
_NOME_PROPRIETARIO_PUNTO = _NOME_PROPRIETARIO_MIN.replace(
    " ", "."
)

DATA = Path(
    os.environ.get("SBK_DATA")
    or os.environ.get("SBK_DATA_ROOT")
    or Path.home() / ".sbk-data"
).expanduser()
RAW = DATA / "plaud" / "raw"
QUADRO = DATA / "plaud" / "quadro"
DETTAGLI = DATA / "plaud" / "dettagli"
WRITE_HISTORY = DATA / "plaud" / "write_history.jsonl"
BACKUP_LEDGER = DATA / "plaud" / "backups" / "backup-ledger.jsonl"
NAME_INDEX = DATA / "plaud" / "pl-name-index.json"
CALENDARI = DATA / "calendars"

LUNGHE = DATA / "plaud" / "lunghe" / "registro.jsonl"

NOTA_LUNGHE = "da questo giro le lunghe contano una volta"


NOTA_RIGHE = "da questo giro i minuti senza nome si contano riga per riga"


MINUTI_PERSONA = 0.5

CHIAVE_TITOLARE = "titolare"



PROV_INCERTA = "noi_incerta"

_DA_NON_NOSTRE = ("plaud", "prova")


LUOGO_TELEFONO_RX = re.compile(
    r"telefon|\btel\b|cellulare|whatsapp|chiamata|\bcall\b|^\s*\+?\d[\d\s./-]{7,}", re.I
)
L3 = DATA / "l3" / "nlp"

GENERICO = re.compile(r"^speaker\s*\d+$", re.I)
NON_NOMI = {
    "r",
    "rumore",
    "voce di fondo inutile",
    "varie",
    "demo",
    "speaker",
    "unknown",
    "sconosciuto",
}

OWNER = set(dati_propri.carica("pl_quadro", "OWNER", []))
PAROLE_COMUNI = frozenset(
    [
        "management",
        "software",
        "design",
        "fashion",
        "business",
        "data",
        "product",
        "sales",
        "cloud",
        "digital",
        "tech",
        "app",
        "web",
        "marketing",
        "office",
        "meeting",
        "call",
        "manager",
        "partner",
        "food",
        "beauty",
        "project",
        "progetto",
        "scusa",
        "scusate",
        "senti",
        "guarda",
        "allora",
        "comunque",
        "perfetto",
        "esatto",
        "tesoro",
        "amore",
        "fratello",
        "ragazzo",
        "ragazza",
        "zio",
        "compa",
        "capo",
        "bro",
        "mister",
        "boh",
        "vabbè",
        "dai",
        "forza",
        "buongiorno",
        "buonasera",
        "al",
        "la",
        "il",
        "lo",
        "le",
        "gli",
        "di",
        "de",
        "da",
        "del",
        "della",
        "dei",
        "the",
        "and",
        "per",
        "con",
        "non",
        "che",
        "chi",
        "qua",
        "qui",
        "bravo",
        "tutti",
        "ragazzi",
        "stati",
        "clienti",
        "cliente",
        "uno",
        "una",
        "bella",
        "bello",
        "fine",
        "mamma",
        "papa",
        "numeri",
        "meta",
        "lavoro",
        "fornitori",
        "vale",
        "cose",
        "secondo",
        "hey",
        "super",
        "milano",
        "roma",
        "napoli",
        "top",
        "buono",
        "meglio",
        "google",
        "tiktok",
        "linkedin",
        "instagram",
        "facebook",
        "amazon",
        "apple",
        "marketing",
        "brand",
        "media",
        "social",
        "team",
        "studio",
        "gruppo",
        "italia",
        "ai",
        "prodotti",
        "prodotto",
        "piano",
        "costi",
        "soci",
        "persone",
        "altri",
        "piccoli",
        "now",
        "dale",
        "madonna",
        "mo",
        "so",
        "sa",
        "li",
        "fa",
        "via",
        "casa",
        "amico",
        "amici",
        "signore",
        "signora",
        "dottore",
        "dottor",
        "dott",
        "avvocato",
        "capo",
        "boss",
        "grazie",
        "ciao",
        "prego",
        "okay",
        "ok",
        "yes",
        "sir",
        "mister",
    ]



    + [
        p.lower()
        for p in dati_propri.carica("pl_quadro", "PAROLE_COMUNI_DI_CASA", [], facoltativa=True)
        if isinstance(p, str) and p
    ]
)


OWNER_EMAIL_LOCALI = re.compile(
    r"^("
    + _PEZZI_OWNER[0]
    + r"|s\."
    + _PEZZI_OWNER[-1]
    + r"|"
    + _PEZZI_OWNER[0]
    + r"\."
    + _PEZZI_OWNER[-1]
    + r"|"
    + _PEZZI_OWNER[-1]
    + r")",
    re.I,
)


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = s.replace(".", " ").replace("_", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def classe_etichetta(label: str | None) -> str:
    n = norm(label)
    if not n or GENERICO.match(n):
        return "generico"
    if n in NON_NOMI or n.startswith("misto") or len(n) <= 1:
        return "non-nome"
    if n in OWNER or n.startswith(_NOME_PROPRIETARIO_MIN):
        return "owner"
    return "nome"


def tokens_nome(label: str) -> set[str]:
    return {t for t in norm(label).split() if len(t) >= 3}





def _slot_di(s: dict) -> str:
    ""
    return s.get("original_speaker") or s.get("speaker") or "?"


def _ms(s: dict) -> int:
    ""
    try:
        return max(0, int(s.get("end_time") or 0) - int(s.get("start_time") or 0))
    except (TypeError, ValueError):
        return 0


def _tempo(x) -> int | None:
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def righe_della_voce(segs: list[dict], slot: str) -> list[dict]:
    ""


    per: dict[str, dict] = {}
    for s in segs:
        if not isinstance(s, dict) or _slot_di(s) != slot:
            continue
        et = s.get("speaker") or ""
        x = per.setdefault(
            et, {"etichetta": et, "classe": classe_etichetta(et), "ms": 0, "righe": 0}
        )
        x["ms"] += _ms(s)
        x["righe"] += 1
    out = sorted(per.values(), key=lambda x: (-x["ms"], x["etichetta"]))
    for x in out:
        x["minuti"] = round(x["ms"] / 60000, 1)
    return out


def _pesi_provenienza(
    segs: list[dict], slot: str, storico: dict | None, incerte: dict | None = None
) -> dict[str, Counter]:
    ""





    storico = storico or {}
    incerte = incerte or {}
    di_voce = [w for w in ((storico.get("voce") or {}).get(slot),) if w]
    di_voce += list((incerte.get("voce") or {}).get(slot) or [])
    di_riga = storico.get("righe") or {}
    di_riga_incerte = incerte.get("righe") or {}
    pesi: dict[str, Counter] = defaultdict(Counter)
    for s in segs:
        if not isinstance(s, dict) or _slot_di(s) != slot:
            continue
        et = s.get("speaker") or ""
        da = "plaud"
        if s.get("_prova"):
            da = "prova"
        else:
            chiave = (slot, _tempo(s.get("start_time")), _tempo(s.get("end_time")))
            scelta = None
            for w in (*di_voce, di_riga.get(chiave), di_riga_incerte.get(chiave)):
                if w and norm(w[1]) == norm(et) and (scelta is None or w[0] > scelta[0]):
                    scelta = w
            if scelta:
                da = scelta[2]
        pesi[et][da] += _ms(s) or 1
    return pesi


def provenienze_della_voce(
    segs: list[dict], slot: str, storico: dict | None, incerte: dict | None = None
) -> dict[str, str]:
    ""





    pesi = _pesi_provenienza(segs, slot, storico, incerte)
    return {et: c.most_common(1)[0][0] for et, c in pesi.items()}


def conto_per_riga(
    segs: list[dict], slot: str, storico: dict | None = None, incerte: dict | None = None
) -> dict:
    ""








    righe = righe_della_voce(segs, slot)
    pesi = _pesi_provenienza(segs, slot, storico, incerte)
    tot = sum(x["ms"] for x in righe)
    con = sum(x["ms"] for x in righe if x["classe"] in ("nome", "owner"))
    generici = sum(x["ms"] for x in righe if x["classe"] == "generico")
    per_persona: Counter = Counter()
    for x in righe:
        if x["classe"] in ("nome", "owner"):
            chi = (x["classe"],) if x["classe"] == "owner" else (x["classe"], norm(x["etichetta"]))
            per_persona[chi] += x["ms"]
    out_righe = []
    for x in righe:
        c = pesi.get(x["etichetta"]) or Counter({"plaud": x["ms"]})
        da, ms_da = c.most_common(1)[0]
        out_righe.append(
            {
                "etichetta": x["etichetta"],
                "classe": x["classe"],
                "minuti": x["minuti"],
                "righe": x["righe"],
                "da": da,

                "minuti_da": round(min(ms_da, x["ms"]) / 60000, 1),
            }
        )
    minuti_con_nome = round(con / 60000, 1)
    return {
        "righe_nomi": out_righe,
        "minuti_con_nome": minuti_con_nome,
        "minuti_senza_nome": round(round(tot / 60000, 1) - minuti_con_nome, 1),
        "minuti_generici": round(generici / 60000, 1),
        "persone": sum(1 for ms in per_persona.values() if ms >= MINUTI_PERSONA * 60000),
    }


def etichetta_nostra(
    segs: list[dict],
    slot: str,
    label: str,
    nome_rinomina: str | None,
    storico: dict | None,
    incerte: dict | None = None,
) -> str:
    ""



    if nome_rinomina and norm(nome_rinomina) == norm(label):
        return "rinomina"
    if not storico and not incerte:
        return ""
    da = provenienze_della_voce(segs, slot, storico, incerte).get(label, "plaud")
    if da == PROV_INCERTA:
        return "incerta"
    return "" if da in _DA_NON_NOSTRE else "righe"


def minuti_senza_nome_righe(v: dict) -> float:
    ""

    if "minuti_senza_nome" in v:
        return v["minuti_senza_nome"] or 0.0
    return (v.get("minuti") or 0.0) if v.get("classe") in ("generico", "non-nome") else 0.0





def carica_indice() -> dict[str, dict]:
    return {x["id"]: x for x in json.loads((RAW / "_file_index.json").read_text())}


def mappa_id_json() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for t in RAW.glob("*.txt"):
        try:
            head = t.open(errors="ignore").read(400)
        except OSError:
            continue
        m = re.search(r"# ID:\s*(\S+)", head)
        j = t.with_suffix(".json")
        if m and j.exists():
            out[m.group(1)] = j
    return out


def voci_dello_storico(p: Path | None = None) -> list[dict]:
    ""
    p = p or WRITE_HISTORY
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            w = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(w, dict):
            out.append(w)
    return out


def scritture_nostre() -> dict[str, dict[str, str]]:
    ""

    out: dict[str, dict[str, str]] = defaultdict(dict)
    for _, w in scritture_valide(voci_dello_storico()):

        for slot, op in rinomine_di_voce(w).items():
            out[w.get("file_id", "")][slot] = op["new"]
    return out


def _righe_scritte(w: dict) -> list[tuple[str, int, int, str, str]]:
    ""





    per_slot = w.get("righe_per_slot")
    if not isinstance(per_slot, dict):
        return []
    out = []
    for slot, blocco in per_slot.items():
        if not isinstance(blocco, dict):
            continue
        for r in blocco.get("righe") or []:
            if not isinstance(r, dict):
                continue
            nome = r.get("dopo")
            corsia = str(r.get("perche") or blocco.get("perche") or "noi")
            a, b = _tempo(r.get("start_time")), _tempo(r.get("end_time"))
            if nome and a is not None and b is not None:
                out.append((str(slot), a, b, str(nome), corsia))
    return out


def scritture_nostre_per_riga(p: Path | None = None) -> dict[str, dict]:
    ""







    out: dict[str, dict] = defaultdict(lambda: {"voce": {}, "righe": {}})
    for n, w in scritture_valide(voci_dello_storico(p)):
        if not w.get("file_id"):
            continue
        fid = w["file_id"]
        for slot, a, b, nome, corsia in _righe_scritte(w):
            out[fid]["righe"][(slot, a, b)] = (n, nome, corsia)
        for slot, op in rinomine_di_voce(w).items():
            out[fid]["voce"][slot] = (n, str(op["new"]), str(op.get("perche") or "noi"))
    return out


def scritture_incerte_per_riga(p: Path | None = None) -> dict[str, dict]:
    ""





    out: dict[str, dict] = defaultdict(lambda: {"voce": {}, "righe": {}})
    for n, w, sicura in scritture_nostre_dello_storico(voci_dello_storico(p)):
        if sicura or not w.get("file_id"):
            continue
        fid = w["file_id"]
        for slot, a, b, nome, _ in _righe_scritte(w):
            out[fid]["righe"][(slot, a, b)] = (n, nome, PROV_INCERTA)
        for slot, op in rinomine_di_voce(w).items():
            out[fid]["voce"].setdefault(slot, []).append((n, str(op["new"]), PROV_INCERTA))
    return out


def scritture_senza_storico(nostre: dict) -> list[str]:
    if not BACKUP_LEDGER.exists():
        return []
    ids = set()
    for line in BACKUP_LEDGER.read_text().splitlines():
        try:
            ids.add(json.loads(line).get("file_id"))
        except json.JSONDecodeError:
            continue
    return sorted(i for i in ids if i and i not in nostre)


def conferme_owner() -> dict[tuple[str, str], dict]:

    from tools.plaud import pl_conferme

    return pl_conferme.per_voce(p=QUADRO / "conferme-owner.jsonl")


def risposte_di_owner() -> dict[str, int]:
    ""

    p = QUADRO / "conferme-owner.jsonl"
    righe = []
    for line in p.read_text().splitlines() if p.exists() else []:
        try:
            c = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(c, dict):
            righe.append(c)
    ritirate: set[str] = set()
    for c in reversed(righe):
        if c.get("ritira") and c.get("id") not in ritirate:
            ritirate.add(c["ritira"])
    valide = [
        c for c in righe if c.get("file_id") and not c.get("ritira") and c.get("id") not in ritirate
    ]
    return {"righe": len(valide), "registrazioni": len({c["file_id"] for c in valide})}


def pezzi_delle_lunghe(p: Path | None = None) -> dict[str, list[str | None]]:
    ""




    from tools.plaud.pl_lunghe import leggi_registro

    per: dict[str, dict[int, dict]] = defaultdict(dict)
    for r in leggi_registro(p or LUNGHE).values():
        per[r["orig_id"]][r["k"]] = r
    return {
        o: [
            (pz.get(k) or {}).get("file_id")
            for k in range(1, max(r.get("n") or 0 for r in pz.values()) + 1)
            if (pz.get(k) or {}).get("stato") != "vuota"
        ]
        for o, pz in per.items()
    }


def marca_sostituite(regs: list[dict], pezzi: dict[str, list[str | None]]) -> list[str]:
    ""

    ci_sono = {r["id"] for r in regs}
    a_meta = []
    for r in regs:
        pz = pezzi.get(r["id"])
        if not pz:
            continue
        if all(i in ci_sono for i in pz):
            r["sostituita_da"] = list(pz)
        elif any(i in ci_sono for i in pz):
            a_meta.append(r["id"])
    return a_meta


def nomi_kb() -> tuple[frozenset[str], dict[str, int]]:
    ""

    if not NAME_INDEX.exists():
        return frozenset(), {}
    d = json.loads(NAME_INDEX.read_text())
    full = d.get("full") or {}

    primi: Counter = Counter()
    for k, v in full.items():
        t = norm(k).split()
        if len(t) >= 2 and t[0].isalpha() and len(t[0]) >= 3:
            primi[t[0]] += len(v)
    pool = frozenset(t for t, c in primi.items() if c >= 4 and t not in PAROLE_COMUNI)
    return pool, {norm(k): len(v) for k, v in full.items()}


def carica_eventi() -> list[dict]:
    ""
    import duckdb

    con = duckdb.connect()
    con.execute("set memory_limit='1GB'; set threads=2")
    righe = con.execute(
        "select distinct summary, start_datetime, end_datetime, location, conference_url, attendees "
        f"from read_parquet('{CALENDARI}/*/events.parquet', union_by_name=true) "
        "where length(start_datetime) > 10 and coalesce(status,'') <> 'cancelled'"
    ).fetchall()
    ev = []
    for summary, s, e, loc, conf, att in righe:
        try:
            a = dt.datetime.fromisoformat(s).timestamp()
            b = dt.datetime.fromisoformat(e).timestamp() if e else a + 1800
        except ValueError:
            continue
        if b - a > 12 * 3600 or b <= a:
            continue
        invitati = []
        try:
            for x in json.loads(att or "[]"):
                em = (x.get("email") or "").lower()
                if (
                    not em
                    or OWNER_EMAIL_LOCALI.match(em.split("@")[0])
                    or x.get("status") == "declined"
                ):
                    continue
                if "resource.calendar" in em or em.startswith("group") or "noreply" in em:
                    continue
                invitati.append(em)
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass
        ev.append(
            {
                "a": a,
                "b": b,
                "titolo": summary or "",
                "luogo": (loc or "").strip(),
                "call": bool(conf) or bool(LUOGO_TELEFONO_RX.search(loc or "")),
                "invitati": invitati,
            }
        )
    ev.sort(key=lambda x: x["a"])
    return ev


def eventi_sovrapposti(eventi: list[dict], a: float, b: float, toll: float = 1200) -> list[dict]:
    out = []
    for e in eventi:
        if e["a"] > b + toll:
            break
        if e["b"] >= a - toll and e["a"] <= b + toll:
            out.append(e)
    return out


def chiave_titolo(nome_file: str) -> str:
    ""
    base = Path(nome_file).stem
    data, _, titolo = base.partition("_")
    titolo = re.sub(r"^\d\d-\d\d\s*", "", titolo)
    return data + "|" + re.sub(r"[^a-z0-9]", "", norm(titolo))[:60]


def alias_nomi(id2json: dict[str, Path]) -> dict[str, str]:
    ""

    out: dict[str, str] = {}
    for fid, p in id2json.items():
        out[chiave_titolo(p.name)] = fid
    dop = RAW / "_doppioni"
    sp = dop / "_spostati.jsonl"
    if sp.exists():
        for line in sp.read_text().splitlines():
            try:
                x = json.loads(line)
            except json.JSONDecodeError:
                continue
            for k in ("spostato", "tenuto"):
                if x.get(k) and x.get("id"):
                    out.setdefault(chiave_titolo(x[k] + ".json"), x["id"])
    for t in dop.glob("*.txt") if dop.exists() else []:
        m = re.search(r"# ID:\s*(\S+)", t.open(errors="ignore").read(400))
        if m:
            out.setdefault(chiave_titolo(t.with_suffix(".json").name), m.group(1))
    return out


def abbina_kb(fatti: dict[str, int], alias: dict[str, str]) -> dict[str, int]:
    ""
    import difflib

    per_data: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for k, fid in alias.items():
        per_data[k[:10]].append((k[11:], fid))
    out: Counter = Counter()
    for k, n in fatti.items():
        fid = alias.get(k)
        if not fid:
            cand = per_data.get(k[:10], [])
            best = max(
                cand,
                key=lambda c: difflib.SequenceMatcher(None, c[0], k[11:]).ratio(),
                default=None,
            )
            if best and difflib.SequenceMatcher(None, best[0], k[11:]).ratio() >= 0.55:
                fid = best[1]
            elif len({f for _, f in cand}) == 1:
                fid = cand[0][1]
        if fid:
            out[fid] += n
    return dict(out)


def nel_kb_gratuito() -> dict[str, dict]:
    ""
    p = QUADRO / "nel-kb.json"
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except (OSError, ValueError):
        return {}


def fatti_kb_per_registrazione() -> tuple[dict[str, int], str | None]:
    import duckdb

    con = duckdb.connect()
    con.execute("set memory_limit='1GB'; set threads=2")
    conta: Counter = Counter()
    ultima = None
    for p in ("deep-facts", "relationship-facts"):
        f = L3 / f"{p}.parquet"
        if not f.exists():
            continue
        for sid, n in con.execute(
            f"select source_id, count(*) from read_parquet('{f}') where source_type='plaud' group by 1"
        ).fetchall():
            conta[chiave_titolo(sid or "")] += n
            d = (sid or "")[:10]
            if re.match(r"\d{4}-\d\d-\d\d", d) and (ultima is None or d > ultima) and d < "2100":
                ultima = d
    return dict(conta), ultima


def dettaglio(fid: str) -> dict:
    p = DETTAGLI / f"{fid}.json"
    if p.exists():
        try:
            return json.loads(p.read_text())
        except json.JSONDecodeError:
            return {}
    return {}





def analizza(fid: str, meta: dict, segs: list[dict], ctx: dict) -> dict:
    voci: dict[str, dict] = {}
    for s in segs:
        if not isinstance(s, dict):
            continue
        slot = _slot_di(s)
        ms = _ms(s)
        v = voci.setdefault(slot, {"ms": 0, "etichette": Counter(), "seg": 0})
        v["ms"] += ms
        v["seg"] += 1
        v["etichette"][s.get("speaker") or ""] += ms or 1

    st = (meta.get("st") or 0) / 1000
    durata = float(meta.get("duration_sec") or 0)
    eventi = eventi_sovrapposti(ctx["eventi"], st, st + durata) if st else []
    eventi.sort(
        key=lambda e: (abs(e["a"] - st), e["titolo"])
    )
    piccoli = [e for e in eventi if 0 < len(e["invitati"]) <= 6]
    invitati = sorted({i for e in piccoli for i in e["invitati"]})
    luoghi = sorted(
        {e["luogo"] for e in eventi if e["luogo"] and not e["luogo"].startswith("http")}
    )


    testo_per_voce: dict[str, Counter] = defaultdict(Counter)
    try:
        for ev in emit_all(segs, ctx["pool"]):
            sig = ev.meta.get("signal", "")
            if sig.startswith("S1_"):
                sid, nome = ev.meta.get("target_speaker_id"), ev.meta.get("addressed_name")
            elif sig in ("S2_self_intro",):
                sid, nome = ev.meta.get("speaker_id"), ev.meta.get("self_name")
            elif sig.startswith("S2_owner"):
                sid, nome = ev.meta.get("speaker_id"), _ETICHETTA_TITOLARE
            else:
                continue
            nome = norm(nome)
            if sid and nome and (nome == _ETICHETTA_TITOLARE or nome.split()[0] in ctx["pool"]):
                testo_per_voce[sid][nome] += 1

    except Exception:  # noqa: BLE001
        pass

    nostre = ctx["nostre"].get(fid, {})
    storico_righe = (ctx.get("righe_nostre") or {}).get(fid)
    incerte = (ctx.get("righe_incerte") or {}).get(fid)


    etichette_per_nome: Counter = Counter()
    righe = []
    for slot, v in voci.items():
        label = v["etichette"].most_common(1)[0][0]
        righe.append((slot, v, label))
        if classe_etichetta(label) in ("nome", "owner"):
            etichette_per_nome[norm(label)] += 1

    out_voci = []
    for slot, v, label in righe:
        cl = classe_etichetta(label)
        prove, contro, avvisi = [], [], []
        conf = ctx["conferme"].get((fid, slot))
        if cl in ("nome", "owner"):
            tk = tokens_nome(label)
            if cl == "nome" and any(any(t in inv.split("@")[0] for t in tk) for inv in invitati):
                prove.append("calendario")
            dal_testo = testo_per_voce.get(slot, Counter())
            if any(any(t == n or t in n.split() for t in (tk or {norm(label)})) for n in dal_testo):
                prove.append("testo")
            altri = {n for n in dal_testo if n and not any(t in n.split() for t in tk)}
            if cl == "nome" and sum(dal_testo[n] for n in altri) >= 2 and not prove:
                contro.append("the text calls it by another name")
            if nostre.get(slot) and norm(nostre[slot]) == norm(label):
                prove.append("agents with a quote")
            if (
                cl == "owner"
                and norm(label) == _NOME_PROPRIETARIO_MIN
                and label == _NOME_PROPRIETARIO_PUNTO
            ):
                prove.append("voce (Plaud, proprietario)")
            if cl == "nome" and etichette_per_nome[norm(label)] >= 2:
                contro.append("same name on more than one speaker")
            if cl == "owner" and etichette_per_nome[norm(label)] >= 2:
                avvisi.append(
                    F(
                        f"{_titolare.T.it.nome} su più speaker",
                        f"{_titolare.T.en.Nome} on more than one speaker",
                    )
                )
            if cl == "nome" and ctx["kb_full"].get(norm(label), 0) > 1:
                avvisi.append("name of more than one person in the KB")
            if cl == "nome" and len(tk) <= 1:
                avvisi.append("first name only")
        nome_noto = ""
        if conf and norm(label) in {
            norm(x) for x in conf.get("non_e_tutti") or [conf.get("non_e") or ""] if x
        }:
            livello = "smentito"
        elif conf and conf.get("nome") and cl in ("nome", "owner"):
            livello = "confermato" if norm(conf["nome"]) == norm(label) else "smentito"
        elif conf and conf.get("nome"):
            livello, nome_noto = "senza nome", conf["nome"]
        elif cl == "generico" or cl == "non-nome":
            livello = "senza nome"
        elif contro:
            livello = "sospetto"
        elif len(set(prove)) >= 2:
            livello = "solido"
        elif prove:
            livello = "una prova"
        else:
            livello = "solo nome"
        nostra = etichetta_nostra(segs, slot, label, nostre.get(slot), storico_righe, incerte)
        provenienza = (
            "Owner"
            if conf
            else "noi"
            if nostra in ("rinomina", "righe")
            else PROV_INCERTA
            if nostra == "incerta"
            else PROV_PLAUD_O_TITOLARE
            if cl in ("nome", "owner")
            else "-"
        )
        candidati = (
            [n for n, c in testo_per_voce.get(slot, Counter()).most_common(3)]
            if cl == "generico"
            else []
        )
        voce = {
            "voce": slot,
            "etichetta": label if cl != "generico" else "",
            "classe": cl,
            "minuti": round(v["ms"] / 60000, 1),
            "livello": livello,
            "prove": sorted(set(prove)),
            "contro": contro,
            "avvisi": avvisi,
            "provenienza": provenienza,
            "indizi_testo": candidati,
            "nome_noto": nome_noto,
        }
        if nostra:




            voce["etichetta_nostra"] = nostra
        if len(v["etichette"]) > 1:


            voce.update(conto_per_riga(segs, slot, storico_righe, incerte))
        out_voci.append(voce)
    det = ctx["dettaglio"](fid)
    return {
        "id": fid,
        "titolo": meta.get("filename") or "",
        "data": meta.get("date") or "",
        "inizio": dt.datetime.fromtimestamp(st).isoformat(timespec="minutes") if st else "",
        "durata_min": round(durata / 60, 1),
        "tipo": {
            1: "registratore",
            102: "app",
            101: "audio importato",
            1000: "esempio di Plaud",
        }.get(meta.get("scene"), "altro"),
        "trascritta_da": det.get("piattaforma"),
        "registratore": det.get("dispositivo"),
        "voci": out_voci,
        "una_voce_sola": len(out_voci) == 1 and durata >= 1200,
        "contesto": {
            "eventi": [e["titolo"][:80] for e in eventi[:3]],
            "invitati": len(invitati),
            "luogo": luoghi[:2],
            "call": any(e["call"] for e in eventi),
            "di_persona": any(
                e["luogo"] and not e["luogo"].startswith("http") and not e["call"] for e in eventi
            ),
        },
        "fatti_kb": ctx["fatti"].get(fid, 0),
    }





LIVELLI = ["confermato", "solido", "una prova", "solo nome", "sospetto", "smentito", "senza nome"]


def _letta_con_nome(lettura: dict | None, slot: str) -> bool:
    ""
    v = ((lettura or {}).get("voci") or {}).get(slot) or {}
    return v.get("tipo") in ("persona", "owner") and bool((v.get("nome") or "").strip())


def aggrega(regs: list[dict], extra: dict) -> dict:
    ""

    tutte = regs
    regs = [r for r in tutte if not r.get("sostituita_da")]
    sostituite = [r for r in tutte if r.get("sostituita_da")]
    voci = [(r, v) for r in regs for v in r["voci"]]
    min_tot = sum(v["minuti"] for _, v in voci) or 1
    per_liv = {lv: {"voci": 0, "minuti": 0.0} for lv in LIVELLI}
    for _, v in voci:
        per_liv[v["livello"]]["voci"] += 1
        per_liv[v["livello"]]["minuti"] += v["minuti"]
    for lv in per_liv.values():
        lv["minuti"] = round(lv["minuti"])
    nominate = [v for _, v in voci if v["livello"] != "senza nome"]
    min_nom = sum(v["minuti"] for v in nominate) or 1
    solidi = sum(v["minuti"] for v in nominate if v["livello"] in ("confermato", "solido"))
    sospetti = sum(v["minuti"] for v in nominate if v["livello"] in ("sospetto", "smentito"))

    nominate_tutte = [v for r in tutte for v in r["voci"] if v["livello"] != "senza nome"]
    verificate = [v for v in nominate_tutte if v["livello"] in ("confermato", "smentito")]
    giuste = sum(1 for v in verificate if v["livello"] == "confermato")



    letture = extra.get("letture") or {}
    per_mese: dict[str, dict] = {}
    for r in tutte:
        if r.get("sostituita_da") and not r["fatti_kb"]:
            continue
        m = (r["data"] or "?")[:7]
        pm = per_mese.setdefault(
            m,
            {
                "mese": m,
                "registrazioni": 0,
                "ore": 0.0,
                "minuti_senza_nome": 0.0,
                "minuti": 0.0,
                "senza_nessun_nome": 0,
                "minuti_solidi": 0.0,
                "minuti_letti": 0.0,
                "nel_kb": 0,
                "minuti_senza_nome_righe": 0.0,
            },
        )
        pm["nel_kb"] += 1 if r["fatti_kb"] else 0
        if r.get("sostituita_da"):
            continue
        pm["registrazioni"] += 1
        pm["ore"] += r["durata_min"] / 60
        if all(v["livello"] == "senza nome" for v in r["voci"]):
            pm["senza_nessun_nome"] += 1
        for v in r["voci"]:
            pm["minuti"] += v["minuti"]
            pm["minuti_senza_nome_righe"] += minuti_senza_nome_righe(v)
            if v["livello"] == "senza nome":
                pm["minuti_senza_nome"] += v["minuti"]
                if letture and _letta_con_nome(letture.get(r["id"]), v.get("voce") or ""):
                    pm["minuti_letti"] += v["minuti"]
            if v["livello"] in ("confermato", "solido"):
                pm["minuti_solidi"] += v["minuti"]
    for pm in per_mese.values():
        tot = pm["minuti"] or 1
        pm["ore"] = round(pm["ore"], 1)
        pm["pct_senza_nome"] = round(100 * pm["minuti_senza_nome"] / tot)
        pm["pct_solidi"] = round(100 * pm["minuti_solidi"] / tot)
        pm["pct_letti"] = round(100 * pm["minuti_letti"] / tot)
        pm["pct_senza_nome_righe"] = round(100 * pm["minuti_senza_nome_righe"] / tot)
        for k in (
            "minuti_senza_nome",
            "minuti",
            "minuti_solidi",
            "minuti_letti",
            "minuti_senza_nome_righe",
        ):
            pm[k] = round(pm[k])

    def mancano(r: dict) -> float:
        return sum(v["minuti"] for v in r["voci"] if v["livello"] == "senza nome")

    lista_mancano = sorted(
        (
            {
                "id": r["id"],
                "titolo": r["titolo"],
                "data": r["data"],
                "inizio": r["inizio"],
                "durata_min": r["durata_min"],
                "minuti_senza_nome": round(mancano(r)),
                "voci_senza_nome": sum(1 for v in r["voci"] if v["livello"] == "senza nome"),
                "voci": len(r["voci"]),
                "fatti_kb": r["fatti_kb"],
                "contesto": r["contesto"],
                "tipo": r["tipo"],
                "trascritta_da": r["trascritta_da"],
                "una_voce_sola": r.get("una_voce_sola", False),
                "indizi": sorted({n for v in r["voci"] for n in v["indizi_testo"]})[:6],
            }
            for r in regs
            if mancano(r) > 0
        ),
        key=lambda x: -x["minuti_senza_nome"],
    )

    una_sola = [x for x in lista_mancano if x["una_voce_sola"]]
    con_indizi = [x for x in lista_mancano if x["contesto"]["invitati"] or x["indizi"]]
    fuori_kb = sorted((r for r in regs if not r["fatti_kb"]), key=lambda r: -r["durata_min"])

    gruppi = [
        ("calendar and text", "invitees at that time and a name said in the text"),
        ("small meeting in the calendar", "one or two invitees, few speakers"),
        ("name said in the text", "someone calls the voice by name or introduces themselves"),
        ("split the voices first", "Plaud put everything on a single speaker"),
        ("invitees, large meeting", "on the calendar but with more invitees than speakers"),
        (
            "no clue",
            "nothing on the calendar and no names in the text: the voice, your confirmations or the context are needed",
        ),
    ]
    conta_g = {g: {"voci": 0, "minuti": 0.0} for g, _ in gruppi}
    gruppo_reg: dict[str, int] = {}
    for r in regs:
        c = r["contesto"]
        for v in r["voci"]:
            if v["livello"] != "senza nome":
                continue
            if r.get("una_voce_sola"):
                g = "split the voices first"
            elif c["invitati"] and v["indizi_testo"]:
                g = "calendar and text"
            elif 1 <= c["invitati"] <= 2 and len(r["voci"]) <= 3:
                g = "small meeting in the calendar"
            elif v["indizi_testo"]:
                g = "name said in the text"
            elif c["invitati"]:
                g = "invitees, large meeting"
            else:
                g = "no clue"
            ordine = [x for x, _ in gruppi].index(g)
            gruppo_reg[r["id"]] = min(gruppo_reg.get(r["id"], 99), ordine)
            conta_g[g]["voci"] += 1
            conta_g[g]["minuti"] += v["minuti"]
    for x in lista_mancano:
        x["gruppo"] = gruppi[gruppo_reg[x["id"]]][0] if x["id"] in gruppo_reg else ""
    piano_nomi = [
        {
            "gruppo": g,
            "come": come,
            "voci": conta_g[g]["voci"],
            "ore": round(conta_g[g]["minuti"] / 60),
        }
        for g, come in gruppi
    ]

    return {
        "totali": {
            "registrazioni": len(regs),
            "ore": round(sum(r["durata_min"] for r in regs) / 60),
            "voci": len(voci),
            "minuti_parlato": round(min_tot),
        },
        "nomi": {
            "voci_senza_nome": per_liv["senza nome"]["voci"],
            "minuti_senza_nome": per_liv["senza nome"]["minuti"],
            "pct_minuti_senza_nome": round(100 * per_liv["senza nome"]["minuti"] / min_tot),
            "registrazioni_senza_nessun_nome": sum(
                1 for r in regs if all(v["livello"] == "senza nome" for v in r["voci"])
            ),
            "registrazioni_una_voce_sola": len(una_sola),
            "ore_una_voce_sola": round(sum(x["durata_min"] for x in una_sola) / 60),
            "registrazioni_tutte_nominate": sum(
                1 for r in regs if all(v["livello"] != "senza nome" for v in r["voci"])
            ),
            "voci_owner": sum(1 for _, v in voci if v["classe"] == "owner"),
            "voci_altri": sum(1 for _, v in voci if v["classe"] == "nome"),
            "nomi_scritti_da_noi": sum(1 for _, v in voci if v["provenienza"] == "noi"),

            "nomi_scritti_da_noi_incerti": sum(
                1 for _, v in voci if v["provenienza"] == PROV_INCERTA
            ),
        },
        "nomi_per_riga": _nomi_per_riga(voci, min_tot),
        "solidita": {
            "livelli": per_liv,
            "pct_solidi_sui_nominati": round(100 * solidi / min_nom),
            "pct_sospetti_sui_nominati": round(100 * sospetti / min_nom),
            "come_si_misura": "minutes of speech with a name confirmed by the owner or backed by two independent pieces of evidence, over the minutes that have a name",
        },
        "veridicita": {
            "voci_verificate_da_owner": len(verificate),
            "giuste": giuste,
            "sbagliate": len(verificate) - giuste,
            "pct_misurata": round(100 * giuste / len(verificate)) if verificate else None,
            "copertura_pct": round(100 * len(verificate) / max(1, len(nominate_tutte)), 2),
            "come_si_misura": F(
                f"solo dove {_titolare.T.it.nome} ha detto chi è: giuste sulle verificate. Sotto le 50 verifiche non è una misura, è un segnale.",
                f"only where {_titolare.T.en.nome} said who it is: right among the checked ones. Under 50 checks it is not a measure, it is a signal.",
            ),
        },
        "risposte_di_owner": extra.get("risposte") or {"righe": 0, "registrazioni": 0},
        "lunghe": _lunghe(tutte, sostituite, extra.get("lunghe_a_meta") or []),
        "piano_nomi": piano_nomi,
        "per_mese": [per_mese[k] for k in sorted(per_mese)],
        "mancano": lista_mancano,
        "mancano_con_indizi": len(con_indizi),
        "kb": {
            "registrazioni_con_fatti": sum(1 for r in tutte if r["fatti_kb"]),
            "registrazioni_fuori": len(fuori_kb),
            "ore_fuori": round(sum(r["durata_min"] for r in fuori_kb) / 60),
            "ultima_registrazione_nel_kb": extra.get("ultima_kb"),
            "piu_lunghe_fuori": [
                {
                    "id": r["id"],
                    "titolo": r["titolo"],
                    "data": r["data"],
                    "durata_min": r["durata_min"],
                    "minuti_senza_nome": round(mancano(r)),
                    "contesto": r["contesto"],
                }
                for r in fuori_kb[:40]
            ],
        },
        "contesto": {
            "con_evento": sum(1 for r in regs if r["contesto"]["eventi"]),
            "con_invitati": sum(1 for r in regs if r["contesto"]["invitati"]),
            "con_luogo": sum(1 for r in regs if r["contesto"]["luogo"]),
            "in_call": sum(1 for r in regs if r["contesto"]["call"]),
            "di_persona": sum(1 for r in regs if r["contesto"].get("di_persona")),
            "per_tipo": dict(Counter(r["tipo"] for r in regs)),
            "trascritta_da": dict(Counter(r["trascritta_da"] or "not read" for r in regs)),
        },
        "registro_scritture": {
            "note_con_backup_senza_storico": extra.get("senza_storico", []),
        },
    }


def _piu_persone(v: dict) -> bool:
    ""

    blocchi = (v.get("persone") or 0) + (
        1 if (v.get("minuti_senza_nome") or 0) >= MINUTI_PERSONA else 0
    )
    return blocchi >= 2


def _nomi_per_riga(voci: list[tuple[dict, dict]], min_tot: float) -> dict:
    ""


    senza = sum(minuti_senza_nome_righe(v) for _, v in voci)
    miste = [v for _, v in voci if "righe_nomi" in v]
    return {
        "minuti_senza_nome": round(senza),
        "pct_minuti_senza_nome": round(100 * senza / min_tot),
        "voci_con_piu_etichette": len(miste),
        "voci_con_piu_persone": sum(1 for v in miste if _piu_persone(v)),
        "voci_con_un_nome_per_ognuna": sum(
            1
            for v in miste
            if _piu_persone(v) and (v.get("minuti_senza_nome") or 0) < MINUTI_PERSONA
        ),
        "voci_con_righe_senza_nome": sum(
            1
            for v in miste
            if (v.get("minuti_con_nome") or 0) > 0
            and (v.get("minuti_senza_nome") or 0) >= MINUTI_PERSONA
        ),
        "minuti_col_nome_in_voci_senza_nome": round(
            sum(v.get("minuti_con_nome") or 0 for v in miste if v["livello"] == "senza nome")
        ),
        "minuti_senza_nome_in_voci_col_nome": round(
            sum(v.get("minuti_senza_nome") or 0 for v in miste if v["livello"] != "senza nome")
        ),
        "come_si_conta": "minutes of the lines without a name on Plaud, counted line by line inside each speaker, over the minutes of speech",
    }


def _lunghe(tutte: list[dict], sostituite: list[dict], a_meta: list[str]) -> dict:
    ""

    def senza_nome(rr: list[dict]) -> int:
        voci = [v for r in rr for v in r["voci"]]
        muti = sum(v["minuti"] for v in voci if v["livello"] == "senza nome")
        return round(100 * muti / (sum(v["minuti"] for v in voci) or 1))

    return {
        "sostituite": len(sostituite),
        "ore": round(sum(r["durata_min"] for r in sostituite) / 60),
        "pezzi": sum(len(r["sostituita_da"]) for r in sostituite),
        "ancora_contate": a_meta,
        "con_i_doppi": {"registrazioni": len(tutte), "pct_minuti_senza_nome": senza_nome(tutte)},
        "nota": NOTA_LUNGHE if sostituite else "",
    }


INDIZI = [

    (
        "plaud_etichetta",
        "Label set by Plaud",
        0.55,
        "starting weight, to be tuned on the confirmations",
    ),
    (
        "plaud_voce_tua",
        "Your voice recognized by Plaud",
        0.80,
        "the only voice Plaud still recognizes, if you have the profile",
    ),
    (
        "calendario",
        "Invited to the event at that time",
        0.60,
        "many recordings are not on the calendar or have several invitees",
    ),
    (
        "testo",
        "Name said in the text near that speaker",
        0.70,
        "vocatives and introductions, sometimes on the wrong turn",
    ),
    (
        "agenti",
        "Name found by the agents with the quote",
        0.85,
        "starting threshold",
    ),
    ("voce_nostra", "Voice recognized by us", 0.70, "our own voice registry, still small"),
]


def impara_indizi(regs: list[dict], conferme: dict, nostre_storia: dict) -> list[dict]:
    ""


    per_id = {r["id"]: r for r in regs}
    conta = {k: {"giusti": 0, "sbagliati": 0, "casi": []} for k, *_ in INDIZI}

    def segna(k: str, nome: str, conf: dict, fid: str, slot: str) -> None:
        if not nome:
            return
        if conf.get("non_e"):
            ok = norm(nome) not in {norm(x) for x in conf.get("non_e_tutti") or [conf["non_e"]]}
        else:
            ok = norm(nome) == norm(conf.get("nome"))
        conta[k]["giusti" if ok else "sbagliati"] += 1
        conta[k]["casi"].append({"id": fid, "voce": slot, "diceva": nome, "giusto": ok})

    for (fid, slot), conf in conferme.items():
        r = per_id.get(fid)
        v = next((x for x in (r or {}).get("voci", []) if x["voce"] == slot), None)
        storia = nostre_storia.get((fid, slot), [])
        if storia:
            vecchio = storia[0]["old"]
            if classe_etichetta(vecchio) in ("nome", "owner"):
                segna(
                    "plaud_voce_tua" if vecchio == _NOME_PROPRIETARIO_PUNTO else "plaud_etichetta",
                    vecchio,
                    conf,
                    fid,
                    slot,
                )
            for w in storia:
                segna("agenti", w["new"], conf, fid, slot)
        elif (
            v
            and v["classe"] in ("nome", "owner")
            and v.get("etichetta_nostra") not in ("righe", "incerta")
        ):


            chi = (
                "plaud_voce_tua"
                if v["etichetta"] == _NOME_PROPRIETARIO_PUNTO
                else "plaud_etichetta"
            )
            segna(chi, v["etichetta"], conf, fid, slot)
        if v and v["classe"] in ("nome", "owner"):
            for prova in v.get("prove", []):
                if prova in ("calendario", "testo"):
                    segna(prova, v["etichetta"], conf, fid, slot)
    out = []
    for k, nome, partenza, perche in INDIZI:
        g, b = conta[k]["giusti"], conta[k]["sbagliati"]
        out.append(
            {
                "chiave": k,
                "indizio": nome,
                "partenza": partenza,
                "perche_partenza": perche,
                "giusti": g,
                "sbagliati": b,
                "punteggio": round((g + 2 * partenza) / (g + b + 2), 2),
                "casi": conta[k]["casi"],
            }
        )
    return out


def storia_nostre_scritture() -> dict:
    ""

    out: dict = defaultdict(list)
    for _, w in scritture_valide(voci_dello_storico()):


        for slot, op in rinomine_di_voce(w).items():
            out[(w.get("file_id"), slot)].append({"old": op.get("old"), "new": op.get("new")})
    return out


def leggi_proposte_righe(p: Path) -> dict[str, list[dict]]:
    ""



    out: dict[str, list[dict]] = defaultdict(list)
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            x = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(x, dict)
            and x.get("file_id")
            and x.get("slot")
            and isinstance(x.get("righe"), list)
        ):
            out[x["file_id"]].append(x)
    return dict(out)


def ingressi_del_piano() -> dict:
    ""



    from tools.plaud import pl_verifica

    return {
        "conferme": conferme_owner(),

        "nome_titolare": dati_propri.carica("sb_plaud", "NOME_OWNER", ""),
        "verificati": pl_verifica.nomi_verificati(),

        "alias": dati_propri.carica("r4_voce", "LIB_ALIAS", {}),
    }


def piano_della_prova(proposte: list[dict], ingressi: dict) -> list[dict]:
    ""


    from tools.plaud import pl_scrivi

    piano = pl_scrivi.piano_righe(
        proposte,
        ingressi.get("conferme") or {},
        ingressi.get("nome_titolare") or "",
        ingressi.get("verificati") or {},
        ingressi.get("alias") or {},
    )
    return [r for righe in piano.values() for r in righe]


def sovrapponi(
    segs: list[dict],
    proposte: list[dict],
    conti: Counter | None = None,
    ingressi: dict | None = None,
) -> list[dict]:
    ""





    conti = conti if conti is not None else Counter()
    if ingressi is None:
        ingressi = ingressi_del_piano()
    copia = [dict(s) if isinstance(s, dict) else s for s in segs]
    dove: dict[tuple, list[int]] = defaultdict(list)
    for i, s in enumerate(copia):
        if isinstance(s, dict):
            dove[(_slot_di(s), _tempo(s.get("start_time")), _tempo(s.get("end_time")))].append(i)
    con_nome = 0
    for voce in proposte:
        for r in voce.get("righe") or []:
            if isinstance(r, dict) and r.get("nome"):
                con_nome += 1
            else:
                conti["righe_senza_nome"] += 1
    piano = piano_della_prova(proposte, ingressi)
    if con_nome - len(piano):
        conti["righe_che_la_scrittura_scarta"] += con_nome - len(piano)
    for r in piano:
        trovate = dove.get(
            (r.get("slot"), _tempo(r.get("start_time")), _tempo(r.get("end_time"))), []
        )
        if not trovate:
            conti["righe_non_trovate"] += 1
            continue
        if len(trovate) > 1:
            conti["righe_doppie"] += 1
            continue
        s = copia[trovate[0]]
        if r.get("speaker_ora") is not None and (s.get("speaker") or "") != r["speaker_ora"]:
            conti["righe_con_etichetta_cambiata"] += 1
            continue
        if r.get("segment_uid") and s.get("segment_uid") and r["segment_uid"] != s["segment_uid"]:

            conti["righe_con_segment_uid_diverso"] += 1
            continue
        s["speaker"] = str(r["nome"])
        s["_prova"] = True
        conti["righe_sovrapposte"] += 1
        conti["ms_sovrapposti"] += _ms(s)
    return copia


def calcola(proposte: dict[str, list[dict]] | None = None) -> tuple[dict, list[dict]]:
    ""

    indice = carica_indice()
    id2json = mappa_id_json()
    pool, kb_full = nomi_kb()
    fatti_chiave, ultima_kb = fatti_kb_per_registrazione()
    fatti = abbina_kb(fatti_chiave, alias_nomi(id2json))


    for fid, x in nel_kb_gratuito().items():
        fatti[fid] = fatti.get(fid, 0) + 1 + int(x.get("incontri_sicuri") or 0)
    nostre = scritture_nostre()
    ctx = {
        "eventi": carica_eventi(),
        "pool": pool,
        "kb_full": kb_full,
        "fatti": fatti,
        "nostre": nostre,
        "conferme": conferme_owner(),
        "dettaglio": dettaglio,
        "righe_nostre": scritture_nostre_per_riga(),
        "righe_incerte": scritture_incerte_per_riga(),
    }
    regs = []
    originali: dict[str, dict] = {}
    conti_prova: Counter = Counter()

    conti_per_fid: dict[str, Counter] = {}
    ingressi = ingressi_del_piano() if proposte else None
    for fid, meta in indice.items():
        if meta.get("is_trash") or fid not in id2json:
            continue
        if (meta.get("date") or "") < "2024" or meta.get("scene") == 1000:
            continue
        try:
            segs = json.loads(id2json[fid].read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(segs, list):
            continue
        ctx["json_path"] = str(id2json[fid])
        if proposte and any(x.get("righe") for x in proposte.get(fid, [])):

            originali[fid] = analizza(fid, meta, segs, ctx)
            conti_per_fid[fid] = Counter()
            segs = sovrapponi(segs, proposte[fid], conti_per_fid[fid], ingressi)
        regs.append(analizza(fid, meta, segs, ctx))
    regs.sort(key=lambda r: r["inizio"] or r["data"])
    extra = {
        "ultima_kb": ultima_kb,
        "senza_storico": scritture_senza_storico(nostre),
        "risposte": risposte_di_owner(),
        "lunghe_a_meta": marca_sostituite(regs, pezzi_delle_lunghe()),
        "letture": leggi_json(QUADRO / "letture-cieche.json", {}),
    }


    sostituite = {r["id"] for r in regs if r.get("sostituita_da")}
    for fid, c in conti_per_fid.items():
        if fid in sostituite:
            conti_prova["registrazioni_con_proposte_sostituite"] += 1
            conti_prova.update({f"{k}_su_sostituite": n for k, n in c.items()})
        else:
            conti_prova["registrazioni_con_proposte"] += 1
            conti_prova.update(c)
    agg = aggrega(regs, extra)
    if proposte is not None:
        prima_regs = [
            {
                **originali[r["id"]],
                **({"sostituita_da": r["sostituita_da"]} if r.get("sostituita_da") else {}),
            }
            if r["id"] in originali
            else r
            for r in regs
        ]
        prima = aggrega(prima_regs, extra)
        con_righe = {f for f, xs in proposte.items() if any(x.get("righe") for x in xs)}
        conti_prova["registrazioni_nel_file"] = len(proposte)
        conti_prova["registrazioni_proposte_non_nel_quadro"] = len(
            con_righe - {r["id"] for r in regs}
        )
        agg["prova_righe"] = {
            "conti": dict(conti_prova),
            "prima": {"nomi": prima["nomi"], "nomi_per_riga": prima["nomi_per_riga"]},
            "dopo": {"nomi": agg["nomi"], "nomi_per_riga": agg["nomi_per_riga"]},
        }
    dispositivi_p = DETTAGLI / "_dispositivi.json"
    agg["indizi"] = impara_indizi(regs, ctx["conferme"], storia_nostre_scritture())
    punteggi = {i["chiave"]: i["punteggio"] for i in agg["indizi"]}
    dist: Counter = Counter()
    for r in regs:
        for v in r["voci"]:
            if v["classe"] not in ("nome", "owner"):
                continue
            segnali = []


            if (
                v["provenienza"] in (PROV_PLAUD_O_TITOLARE, "Owner")
                and v["etichetta"]
                and v.get("etichetta_nostra") not in ("righe", "incerta")
            ):
                segnali.append(
                    "plaud_voce_tua"
                    if v["etichetta"] == _NOME_PROPRIETARIO_PUNTO
                    else "plaud_etichetta"
                )
            if v["provenienza"] == "noi":
                segnali.append("agenti")
            segnali += [p for p in v.get("prove", []) if p in ("calendario", "testo")]
            resto = 1.0
            for k in set(segnali):
                resto *= 1 - punteggi.get(k, 0.5)
            v["punteggio"] = round(1 - resto, 2) if segnali else 0.0
            v["indizi"] = sorted(set(segnali))
            fascia = (
                "90% e oltre"
                if v["punteggio"] >= 0.9
                else "70-90%"
                if v["punteggio"] >= 0.7
                else "50-70%"
                if v["punteggio"] >= 0.5
                else "sotto il 50%"
            )
            if not r.get("sostituita_da"):
                dist[fascia] += 1
    agg["fiducia_nomi"] = {
        f: dist.get(f, 0) for f in ("90% e oltre", "70-90%", "50-70%", "sotto il 50%")
    }
    agg["dispositivi"] = json.loads(dispositivi_p.read_text()) if dispositivi_p.exists() else {}
    agg["contesto"]["per_registratore"] = dict(
        Counter(r["registratore"] or "not read" for r in regs if not r.get("sostituita_da"))
    )
    agg["senza_trascrizione"] = sum(
        1 for m in indice.values() if not m.get("has_transcript") and not m.get("is_trash")
    )
    return agg, regs


SIGLE = {
    "needsAction": "did not reply",
    "embeddingKey": "Plaud fingerprint",
    "PLAUD_NOTE": "Plaud Note",
    "a_te": "said to the other person",
    "di_se": "said about self",
    "domanda_coda": "question at the end",
    "domanda_testa": "question at the start",
    "mi_chiamo": "«my name is»",
    "noi_di": "«we at»",
    "presenta_altri": "introduced by another",
    "pronto_iniziale": "«hello» at the start",
    "pronto_sono": "«hello, this is»",
    "owner_si_presenta": F(
        f"{_titolare.T.it.Nome} si presenta", f"{_titolare.T.en.Nome} introduces themselves"
    ),
    "studio_clienti": "firm and clients",
    "titolo_vocativo": "«ma'am», «doctor»",
    "KB": "knowledge base",
    "mpdm": "small group",
    "en": "English",
}
ACUTI = {"se": "sé", "perche": "perché", "ne": "né", "poiche": "poiché", "affinche": "affinché"}
ACCENTI = {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù"}


def pulisci_testo(t: str | None) -> str:
    ""

    t = t or ""
    t = re.sub(
        r"(?<!\w)'(\S[^'\n]{0,58}\S)'(?=[\s,.;)]|$)", r"«\1»", t
    )
    t = re.sub(
        r"\s*\([^)]*(?:\b[a-z]+_[a-z_]+\b|\b[a-z]+[A-Z]\w*|\bS\d_)[^)]*\)", "", t
    )
    t = t.replace("fatti KB", "fatti della base di conoscenza")
    t = re.sub(r"\bdel KB\b", "della base di conoscenza", t)
    t = re.sub(
        r"\b(il|nel|al|dal) KB\b",
        lambda m: (
            {"il": "la", "nel": "nella", "al": "alla", "dal": "dalla"}[m.group(1)]
            + " base di conoscenza"
        ),
        t,
    )
    t = re.sub(r"\s*\((?:tentative|declined|accepted|N|P)\)", "", t)
    t = re.sub(r"\b1-1 invitati\b", "un invitato", t)
    t = re.sub(r"\b(\d+)-oltre\b", r"\1 o più", t)
    for k, v in SIGLE.items():
        t = re.sub(rf"\b{k}\b", v, t)
    t = re.sub(r"\bS\d_\w+\b|\bpl_\w+\b", "", t)
    t = re.sub(
        r"\b(se|perche|ne|poiche|affinche)'(?=[\s,.;:)»]|$)",
        lambda m: ACUTI[m.group(1).lower()],
        t,
        flags=re.I,
    )
    t = t.replace("di sè", "di sé")
    t = re.sub(r"\b(\w*?)([aeiou])'(?=[\s,.;:)»]|$)", lambda m: m.group(1) + ACCENTI[m.group(2)], t)
    t = t.replace(" -> ", " → ").replace("->", "→").replace(">=", "≥").replace("<=", "≤")
    t = re.sub(r"\s*\((?:gruppo piccolo)\)", "", t)
    t = re.sub(r"\s*:\s+", ", ", t)
    t = re.sub(r"_", " ", t)
    return re.sub(r"\s{2,}", " ", t).strip(" ,")


def regole_in_calcolo() -> list[dict]:
    ""


    pesi = leggi_json(QUADRO / "pesi-regole.json", {}).get("pesi_leggibili", {})
    righe: dict[str, dict] = {}
    for fronte in ("r1", "r2", "r3"):
        f = QUADRO / "segnali" / f"{fronte}.jsonl"
        if not f.exists():
            continue
        with f.open() as fh:
            for line in fh:
                try:
                    x = json.loads(line)
                except json.JSONDecodeError:
                    continue
                k = x.get("regola") or ""
                r = righe.get(k)
                if r is None:
                    chiave = f"{fronte.upper()}:{x.get('gruppo')}:{x.get('direzione')}"
                    pw = pesi.get(chiave) or {}
                    r = righe[k] = {
                        "regola": k,
                        "fronte": fronte.upper(),
                        "famiglia": x.get("famiglia", ""),
                        "sottotipo": re.sub(r"\+riportato$", "", x.get("sottotipo", "")),
                        "direzione": x.get("direzione", ""),
                        "tipo": x.get("tipo", ""),
                        "gruppo": x.get("gruppo", ""),
                        "peso": pw.get("presenza"),
                        "voci_addestramento": pw.get("voci_di_addestramento"),
                        "filtro": x.get("direzione") == "esclude" and fronte == "r1",
                        "segnali": 0,
                        "_reg": set(),
                    }
                r["segnali"] += 1
                r["_reg"].add(x.get("file_id"))
    cat = {c["id"]: c for c in leggi_json(QUADRO / "regole-catalogo.json", {}).get("regole", [])}
    out = []
    for r in righe.values():
        r["registrazioni"] = len(r.pop("_reg"))
        c = cat.get(r["regola"])
        r["nome"] = pulisci_testo(c["regola"] if c else r["sottotipo"])
        r["sottotipo"] = pulisci_testo(c["sottotipo"] if c else r["sottotipo"])
        r["famiglia"] = pulisci_testo(r["famiglia"])
        out.append(r)
    return sorted(
        out, key=lambda r: (r["fronte"], r["famiglia"], -(abs(r["peso"] or 0)), r["regola"])
    )


def leggi_json(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return default


def _ha_nota(x: dict, nota: str) -> bool:
    ""
    return nota in str(x.get("nota") or "").split("; ")


def riga_storia(agg: dict, adesso: str, storia: list[dict]) -> dict:
    ""


    riga = {
        "quando": adesso,
        "registrazioni": agg["totali"]["registrazioni"],
        "minuti_parlato": agg["totali"]["minuti_parlato"],
        "pct_minuti_senza_nome": agg["nomi"]["pct_minuti_senza_nome"],
        "voci_senza_nome": agg["nomi"]["voci_senza_nome"],
        "pct_solidi_sui_nominati": agg["solidita"]["pct_solidi_sui_nominati"],
        "pct_sospetti_sui_nominati": agg["solidita"]["pct_sospetti_sui_nominati"],
        "verificate_da_owner": agg["veridicita"]["voci_verificate_da_owner"],
        "registrazioni_fuori_kb": agg["kb"]["registrazioni_fuori"],
        "livelli": {k: v["voci"] for k, v in agg["solidita"]["livelli"].items()},
        "risposte_di_owner": agg["risposte_di_owner"]["righe"],
        "pct_minuti_senza_nome_righe": (agg.get("nomi_per_riga") or {}).get(
            "pct_minuti_senza_nome"
        ),
    }
    note = []
    if agg["lunghe"]["sostituite"] and not any(_ha_nota(x, NOTA_LUNGHE) for x in storia):
        note.append(NOTA_LUNGHE)
        riga["con_i_doppi"] = agg["lunghe"]["con_i_doppi"]
    if (
        storia
        and not any("pct_minuti_senza_nome_righe" in x for x in storia)
        and not any(_ha_nota(x, NOTA_RIGHE) for x in storia)
    ):

        note.append(NOTA_RIGHE)
    if note:
        riga["nota"] = "; ".join(note)
    return riga


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "Plaud speaker overview: who speaks in each recording, the minutes still without a name and how solid each name is; writes quadro.json (--print-only only prints).",
        )
    )
    ap.add_argument(
        "--print-only",
        dest="stampa",
        action="store_true",
        help="compute and print, without writing",
    )
    # Older Italian name, kept as a hidden alias.
    ap.add_argument("--stampa", dest="stampa", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument(
        "--prova",
        metavar="FILE",
        type=Path,
        help="lays the per-line proposals of the file over the labels of the raw files and prints the counts before and after, without writing",
    )
    args = ap.parse_args(argv)
    if args.prova is not None:
        if not args.prova.is_file():

            print(
                F(
                    f"il file delle proposte per riga {args.prova} non c'è, niente calcolato e niente scritto",
                    f"the per-row proposals file {args.prova} does not exist, nothing computed and nothing written",
                ),
                file=sys.stderr,
            )
            return 1
        agg, _ = calcola(leggi_proposte_righe(args.prova))
        print(json.dumps(agg["prova_righe"], ensure_ascii=False, indent=1))
        return 0
    agg, regs = calcola()
    adesso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    quadro = {
        "generato": adesso,
        "obiettivo": leggi_json(QUADRO / "obiettivo.json", {}),
        "perche": leggi_json(QUADRO / "perche.json", {}),
        "metodo": leggi_json(QUADRO / "metodo.json", {}),
        "attivita": leggi_json(QUADRO / "attivita.json", []),
        "regole": {
            "regole": [
                {
                    **r,
                    **{
                        k: pulisci_testo(r.get(k))
                        for k in ("famiglia", "regola", "sottotipo", "stato_perche")
                    },
                }
                for r in leggi_json(QUADRO / "regole-catalogo.json", {}).get("regole", [])
            ]
        },
        "proposte_giudizio": leggi_json(QUADRO / "proposte.json", {}).get("riepilogo", {}),
        "regole_in_calcolo": regole_in_calcolo(),
        **agg,
        "registrazioni": regs,
    }
    if args.stampa:
        print(
            json.dumps(
                {
                    k: agg[k]
                    for k in (
                        "totali",
                        "nomi",
                        "nomi_per_riga",
                        "solidita",
                        "veridicita",
                        "risposte_di_owner",
                        "lunghe",
                        "contesto",
                    )
                },
                ensure_ascii=False,
                indent=1,
            )
        )
        print("kb", {k: v for k, v in agg["kb"].items() if k != "piu_lunghe_fuori"})
        print("missing", len(agg["mancano"]), "of which with clues", agg["mancano_con_indizi"])
        return 0
    QUADRO.mkdir(parents=True, exist_ok=True)
    storia_p = QUADRO / "storia.jsonl"
    storia = (
        [json.loads(x) for x in storia_p.read_text().splitlines() if x.strip()]
        if storia_p.exists()
        else []
    )
    riga = riga_storia(agg, adesso, storia)
    quadro["storia"] = storia + [riga]
    dal = next((x["quando"] for x in quadro["storia"] if _ha_nota(x, NOTA_LUNGHE)), None)
    quadro["lunghe"] = {**agg["lunghe"], "dal": dal}
    tmp = QUADRO / "quadro.json.tmp"
    tmp.write_text(json.dumps(quadro, ensure_ascii=False))
    tmp.replace(QUADRO / "quadro.json")
    with storia_p.open("a") as f:
        f.write(json.dumps(riga, ensure_ascii=False) + "\n")
    print(
        f"quadro written: {agg['totali']['registrazioni']} recordings ({agg['lunghe']['sostituite']} long ones counted "
        f"with their pieces), {agg['nomi']['pct_minuti_senza_nome']}% of the minutes without a name, "
        f"solid {agg['solidita']['pct_solidi_sui_nominati']}% of named minutes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

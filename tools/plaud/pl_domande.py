#!/usr/bin/env python3
""





























from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


from tools import dati_propri as _dati_propri  # noqa: E402
from tools import titolare as _titolare  # noqa: E402
from tools.plaud import pl_conferme as C  # noqa: E402
from tools.plaud import pl_lotto as L  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_forma import virgolette  # noqa: E402
from sb_lingua import F  # noqa: E402


A_VISTA = 20

REGISTRAZIONI_NOTA = 3
OWNER = L.OWNER
MD_MAIN = "03-DOMANDE-SCELTE.md"
RIGA_MD = re.compile(r"^\s*\d+\.\s+(?:\d+-)?([0-9a-f]{8})\s+(.+)$")




_EVENTI_DI_CASA = _dati_propri.carica("pl_domande", "EVENTI_DI_CASA", [], facoltativa=True)
_EVENTI_IN_PIU = "".join(
    f"|{re.escape(x.lower())}"
    for x in (_EVENTI_DI_CASA if isinstance(_EVENTI_DI_CASA, list) else [])
    if isinstance(x, str) and x
)
EVENTO_O_CENA = re.compile(
    r"\b(cena|cene|cenone|dinner|apericena|aperitivo|aperitivi|cocktail|gala|evento celebrativo|networking|fiera|"
    r"convention|summit|forum"
    + _EVENTI_IN_PIU
    + r"|matrimonio|compleanno|festa|party|inaugurazione|benefic\w*)\b",
    re.I,
)

NON_LI = re.compile(
    r"\b(?:prima|dopo|ritorno|rientro|tornando|uscendo|preparare|organizzare)\s+(?:a |da )?"
    r"(?:il |lo |la |i |le |l'|un |una |del |dello |della |dell'|dei |delle |dal |dallo |dalla |dall'|alla |al )?\s*\w+",
    re.I,
)

PROVE_DIRETTE = (
    "R1:calendario-titolo",
    "R1:calendario",
    "R1:email-invito",
    "R1:gemello",
    "R1:titolo",
    "R2:vocativo",
    "R2:presentazione",
    "R3:stessa-voce",
    "R4:libreria",
    "R4:stessa-persona",
    "fisso:stessa_voce_confermata",
)
GIORNO = re.compile(r"(20\d\d-\d\d-\d\d)")


def _json(p: Path, vuoto):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return vuoto


def _id(*pezzi: str) -> str:
    return "d-" + hashlib.sha1("|".join(pezzi).encode()).hexdigest()[:12]


def id_voce(file_id: str, slot: str, proposto: str) -> str:
    return _id("voce", file_id, slot, C.norm(proposto))


def id_registrazione(file_id: str) -> str:
    return _id("registrazione", file_id)


def a_vista(testo: str | None, massimo: int = 0) -> str:
    ""
    t = re.sub(r"\s+", " ", testo or "").strip()
    t = re.sub(r"\s*[—–]\s*", ", ", t)
    t = re.sub(r":(?=\s)", ",", t)
    if massimo and len(t) > massimo:
        t = t[:massimo].rsplit(" ", 1)[0].rstrip(" ,.;(") + "…"
    return t





def carica_letture(quadro: Path) -> dict[str, dict]:
    ""
    out = {}
    for fid, lettura in _json(quadro / "letture-cieche.json", {}).items():
        sorgente = Path(lettura.get("sorgente") or "")
        try:
            grezza = json.loads(sorgente.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            grezza = {}
        note = " ".join(
            f"{v.get('nota_m3') or ''} {v.get('chi_lettore') or ''}"
            for v in lettura["voci"].values()
        )
        cartella = sorgente.parent.parent
        g = GIORNO.search(str(lettura.get("unito_il") or "")) or GIORNO.search(cartella.name)
        out[fid] = {
            "voci": lettura["voci"],
            "domanda": (grezza.get("domanda_per_owner") or "").strip(),
            "dove": grezza.get("dove_e_cosa") or grezza.get("di_cosa_si_parla") or "",
            "giorno": g.group(1) if g else "",
            "cartella": cartella,

            "con_risposte": f"con le risposte {_titolare.T.it.di}" in note
            or f"detta {_titolare.T.it.da}" in note,
        }
    return out


def carica_main(
    quadro: Path, letture: dict[str, dict]
) -> tuple[dict[str, str], list[dict], dict[str, str]]:
    ""
    per_id8 = {fid[:8]: fid for fid in letture}
    dai_md: dict[str, str] = {}
    for cartella in sorted({x["cartella"] for x in letture.values()}):
        p = cartella / MD_MAIN
        if not p.is_file():
            continue
        for linea in p.read_text(encoding="utf-8").splitlines():
            m = RIGA_MD.match(linea)
            if m and m[1] in per_id8:
                dai_md[per_id8[m[1]]] = m[2].strip()
    righe, chiuse = [], {}
    p = quadro / "domande-main.jsonl"
    for linea in p.read_text(encoding="utf-8").splitlines() if p.exists() else []:
        try:
            r = json.loads(linea)
        except ValueError:
            continue
        if not isinstance(r, dict):
            continue
        if r.get("chiusa"):
            chiuse[r.get("file_id") or ""] = str(r["chiusa"])
        elif r.get("file_id") and r.get("domanda"):
            righe.append(r)
    return dai_md, righe, chiuse


class Frasi:
    ""

    def __init__(self) -> None:
        self._mappa: dict[str, Path] | None = None
        self._fid, self._segs = "", []

    def di(self, fid: str, slot: str) -> tuple[str, str]:
        if self._mappa is None:
            self._mappa = L.mappa_json() if L.RAW.exists() else {}
        if fid != self._fid:
            p = self._mappa.get(fid)
            segs = _json(p, []) if p else []
            self._fid, self._segs = fid, [s for s in segs if isinstance(s, dict)]
        return frase_buona(self._segs, slot)


def link_al_minuto(link: str, minuto: str) -> str:
    ""



    m = re.fullmatch(r"(\d+):(\d{2})", minuto or "")
    if not link or not m or "?" in link:
        return link
    ms = (int(m.group(1)) * 60 + int(m.group(2))) * 1000
    return f"{link}?start_time={ms}&end_time={ms + 5000}"


def frase_buona(segs: list[dict], slot: str) -> tuple[str, str]:
    ""

    buoni = []
    for s in segs:
        if (s.get("original_speaker") or s.get("speaker")) != slot:
            continue
        testo = (s.get("content") or "").strip()
        if len(testo.split()) >= 8 and int(s.get("start_time") or 0) >= 30_000:
            buoni.append(s)
            if len(buoni) >= 10:
                break
    if not buoni:
        return L.prima_frase(segs, slot)
    s = max(buoni, key=lambda x: len((x.get("content") or "").split()))
    ms = int(s.get("start_time") or 0)
    return f"{ms // 60000}:{(ms // 1000) % 60:02d}", (s.get("content") or "").strip()[:220]





def scena(r: dict, lettura: dict | None, en: bool = False) -> str:
    ""

    if lettura and lettura["dove"]:
        return a_vista(lettura["dove"], 220)
    c = r.get("contesto") or {}
    pezzi = []
    if c.get("eventi"):
        e_ = " and " if en else " e "
        pezzi.append(
            ("in the calendar " if en else "in calendario ")
            + e_.join(virgolette(e.strip(), "en" if en else "it") for e in c["eventi"][:2])
        )
    if c.get("luogo"):
        pezzi.append(c["luogo"][0])
    if c.get("call"):
        pezzi.append("on a call" if en else "in chiamata")
    elif c.get("di_persona"):
        pezzi.append("in person" if en else "di persona")
    n = len(r.get("voci") or [])
    if en:
        pezzi.append(f"{n} voices" if n != 1 else "one voice only")
    else:
        pezzi.append(f"{n} voci" if n != 1 else "una voce sola")
    return a_vista(", ".join(pezzi), 220)


def evento_o_cena(r: dict, lettura: dict | None, domanda: str = "") -> bool:
    ""

    c = r.get("contesto") or {}
    if lettura and lettura["dove"]:
        pezzi = [lettura["dove"][:90], domanda[:60]]
    else:
        pezzi = [r.get("titolo") or "", *(c.get("eventi") or []), domanda[:60]]
    return any(EVENTO_O_CENA.search(NON_LI.sub(" ", x)) for x in pezzi)


def prova_diretta(v: dict) -> bool:
    if v.get("da_libreria"):
        return True
    for s in (v.get("proposta") or {}).get("spinte") or []:
        g = s.get("gruppo") or ""
        base = g.rsplit(":", 1)[0] if g.count(":") >= 2 else g
        if base in PROVE_DIRETTE and (s.get("contributo") or 0) > 0:
            return True
    return False


def persone_note(regs: dict, st: dict) -> set[str]:
    ""
    dove: dict[str, set[str]] = {}
    for r in regs.values():
        for v in r.get("voci") or []:
            n = C.norm(v.get("etichetta"))
            if v.get("classe") == "nome" and len(n.split()) >= 2:
                dove.setdefault(n, set()).add(r["id"])
    note = {n for n, rr in dove.items() if len(rr) >= REGISTRAZIONI_NOTA}
    return (note | {C.norm(v["nome"]) for v in st["voci"].values() if v["nome"]}) - {OWNER}


def cita_persona_nota(testo: str, note: set[str], st: dict) -> bool:
    ""
    t = " ".join(re.findall(r"[a-z]+", C.norm(testo)))
    if any(f" {n} " in f" {t} " for n in note):
        return True
    parole = {x for x in t.split() if len(x) >= 4}
    nomi = {C.norm(v["nome"]).split()[0] for v in st["voci"].values() if v["nome"]}
    return bool(parole & (nomi - {OWNER.split()[0]}))


def voce_chiusa(st: dict, fid: str, slot: str, proposto: str) -> bool:
    ""
    v = st["voci"].get((fid, slot))
    if not v:
        return False
    no = C.norm(proposto) in {C.norm(x) for x in v["non_e"]}
    return bool(v["nome"] or v["non_persona"] or v["voce_mista"] or no)


def voce_risposta(st: dict, fid: str, slot: str, id_domanda: str, proposto: str) -> bool:
    v = st["voci"].get((fid, slot))
    if not v:
        return False
    if voce_chiusa(st, fid, slot, proposto):
        return True

    if id_domanda in st["risposte"]:
        return True
    di_una_domanda = {i for righe in st["risposte"].values() for i in righe}
    return not set(v["righe"]) <= di_una_domanda


def registrazione_risposta(st: dict, righe: list[dict], fid: str, lettura: dict | None) -> bool:
    ""

    if id_registrazione(fid) in st["risposte"] or (lettura and lettura["con_risposte"]):
        return True
    vive = {i for (f, _), v in st["voci"].items() if f == fid for i in v["righe"]}
    giorno = (lettura or {}).get("giorno") or "9999"
    for r in righe:
        if r["id"] in vive and not r.get("da") and r.get("via") != "app" and not r.get("non_so"):
            if (r.get("quando") or "")[:10] >= giorno:
                return True
    return False





def _base(r: dict, lettura: dict | None) -> dict:
    return {
        "titolo": a_vista(r.get("titolo")),
        "quando": r.get("inizio") or r.get("data") or "",
        "scena": scena(r, lettura),
        "scena_en": scena(r, lettura, en=True),
        "link": f"https://web.plaud.ai/file/{r['id']}",
    }


def _parere_lettore(lettura: dict | None, slot: str) -> tuple[str | None, str | None]:
    ""
    v = (lettura or {}).get("voci", {}).get(slot)
    if not v:
        return None, None
    nome = L.bello(v.get("nome") or v.get("dominante")) or None
    if v["tipo"] == "fondo":
        return "background voice", None
    if v["tipo"] == "misto":
        return f"voce mista, soprattutto {nome}" if nome else "voce mista", None
    if nome and v.get("certezza") in ("sicuro", "probabile"):
        return f"{nome}, {v['certezza']}", nome
    return None, None


def _sciolte(quadro: Path) -> set[str]:
    p = quadro / "verifiche.jsonl"
    if not p.exists():
        return set()
    return {
        json.loads(r)["domanda"] for r in p.read_text(encoding="utf-8").splitlines() if r.strip()
    }


def _lettore_sicuro_concorda(lettura: dict | None, slot: str, nome: str) -> bool:
    v = ((lettura or {}).get("voci") or {}).get(slot) or {}
    return (
        v.get("tipo") in ("persona", "owner")
        and v.get("certezza") == "sicuro"
        and C.norm(v.get("nome")) == C.norm(nome)
    )


def domande_del_modello(proposte: list[dict], regs: dict, letture: dict, st: dict, fuori: Counter) -> list[dict]:
    owner_gia: dict[str, set[str]] = {}
    for v in proposte:
        if v.get("classe") == "owner" or (
            v.get("lane") == "AUTO" and (v.get("proposta") or {}).get("nome") == OWNER
        ):
            owner_gia.setdefault(v["file_id"], set()).add(v["slot"])
    for (f, s), v in st["voci"].items():
        if C.norm(v["nome"]) == OWNER:
            owner_gia.setdefault(f, set()).add(s)
    out = []
    for v in proposte:
        fid, slot, nome = v["file_id"], v["slot"], (v.get("proposta") or {}).get("nome")
        r = regs.get(fid)
        if v.get("lane") != "CONFERMA" or v.get("classe") not in ("generico", "non-nome") or not nome or not r:
            continue
        np_ = v.get("non_persona") or C.non_persona(nome)
        proposto = L.bello(np_ or nome)
        id_ = id_voce(fid, slot, proposto)
        lettura = letture.get(fid)
        e_owner = C.norm(nome) == OWNER
        motivo = None
        if (r.get("durata_min") or 0) >= L.MINUTI_MAX_REGISTRAZIONE or r.get("sostituita_da"):
            motivo = "recording of 3 hours or more"
        elif len(r.get("voci") or []) < 2 or not L.SLOT_OK.match(slot or ""):
            motivo = "single voice or not separated by Plaud"
        elif (v.get("minuti") or 0) < L.MINUTI_MIN_VOCE:
            motivo = "voice under half a minute"
        elif voce_risposta(st, fid, slot, id_, proposto):
            motivo = f"{_titolare.T.it.Nome} ha già risposto"
        elif C.norm(nome) in st["assenti"].get(fid, {}):
            motivo = f"{_titolare.T.it.Nome} ha detto che non c'era"
        elif not e_owner and not np_ and evento_o_cena(r, lettura) and not prova_diretta(v):
            motivo = "unknown person at an event or a dinner"
        elif _lettore_sicuro_concorda(lettura, slot, nome):


            motivo = "lettore sicuro e modello d'accordo"
        if motivo:
            fuori[motivo] += 1
            continue
        dice, nome_lettore = _parere_lettore(lettura, slot)
        letta = (lettura or {}).get("voci", {}).get(slot) or {}
        non_chiude = letta.get("tipo") in ("misto", "fondo")
        scelte: list[str] = []


        if np_ == "rumore":
            genere, testo, testo_en = (
                "rumore",
                "È solo rumore di fondo?",
                "Is it just background noise?",
            )
        elif np_:
            genere, testo, testo_en = "cameriere", "È un cameriere?", "Is it a waiter?"
        elif e_owner:
            genere, testo, testo_en = "sei_tu", "È la tua voce?", "Is it your voice?"
            if owner_gia.get(fid, set()) - {slot}:
                testo = "È la tua voce anche questa? Qui sei già su un'altra voce"
                testo_en = "Is this your voice too? You're already on another voice here"
        else:
            genere, testo, testo_en = "altra_persona", f"È {proposto}?", f"Is it {proposto}?"
            primi = [L.bello(x["nome"]) for x in v["proposta"].get("primi") or []]


            scelte = list(dict.fromkeys([*([nome_lettore] if nome_lettore else []), *primi]))
            scelte = [
                x
                for x in scelte
                if C.norm(x) not in (OWNER, C.norm(proposto)) and not C.non_persona(x)
            ][:3]
        out.append(
            {
                "id": id_,
                "tipo": "voce",
                "genere": genere,
                "file_id": fid,
                "slot": slot,
                "domanda": testo,
                "domanda_en": testo_en,
                "nome_proposto": proposto,
                "scelte": scelte,

                "prova": next(
                    (
                        x.get("prova")
                        for x in (v.get("proposta") or {}).get("spinte") or []
                        if x.get("prova")
                    ),
                    "",
                ),
                **_base(r, lettura),

                "minuti": 0.0
                if non_chiude and genere in ("sei_tu", "altra_persona")
                else round(float(v["minuti"]), 1),
                "minuti_al_massimo": False,
                "voci_aperte": [slot],
                "da": ["modello"],
                "lettore": dice,
                "fiducia": (v.get("proposta") or {}).get("fiducia"),
            }
        )
    return out


def domande_dei_lettori(
    proposte: list[dict], regs: dict, letture: dict, st: dict, fuori: Counter
) -> list[dict]:
    ""


    del_modello = {
        (v["file_id"], v["slot"]): (v.get("proposta") or {}).get("nome") for v in proposte
    }
    out = []
    for fid, lettura in letture.items():
        r = regs.get(fid)
        if not r:
            continue
        voci_reg = {x.get("voce"): x for x in r.get("voci") or []}
        for slot, v in (lettura.get("voci") or {}).items():
            nome = v.get("nome")
            if (
                v.get("tipo") != "persona"
                or v.get("certezza") != "sicuro"
                or not nome
                or C.norm(nome) == OWNER
            ):
                continue
            if del_modello.get((fid, slot)):
                continue
            vr = voci_reg.get(slot) or {}
            if vr.get("classe") not in (None, "generico"):
                continue
            proposto = L.bello(nome)
            id_ = id_voce(fid, slot, proposto)
            motivo = None
            if (r.get("durata_min") or 0) >= L.MINUTI_MAX_REGISTRAZIONE or r.get("sostituita_da"):
                motivo = "registrazione da 3 ore in su, nome di un lettore"
            elif not L.SLOT_OK.match(slot or "") or (vr.get("minuti") or 0) < L.MINUTI_MIN_VOCE:
                motivo = "voce sotto il mezzo minuto o non separata, nome di un lettore"
            elif voce_risposta(st, fid, slot, id_, proposto):
                motivo = f"{_titolare.T.it.Nome} ha già risposto"
            elif C.norm(nome) in st["assenti"].get(fid, {}):
                motivo = f"{_titolare.T.it.Nome} ha detto che non c'era"
            if motivo:
                fuori[motivo] += 1
                continue
            out.append({
                "id": id_, "tipo": "voce", "genere": "altra_persona", "file_id": fid, "slot": slot,
                "domanda": f"È {proposto}?", "domanda_en": f"Is it {proposto}?", "nome_proposto": proposto, "scelte": [],
                "prova": "",
                **_base(r, lettura),
                "minuti": round(float(vr.get("minuti") or 0), 1), "minuti_al_massimo": False, "voci_aperte": [slot],
                "da": ["lettore"], "lettore": f"{proposto}, sicuro", "fiducia": None,
            })
    return out


def voci_aperte(r: dict, lettura: dict | None, st: dict, testo: str) -> list[tuple[str, float]]:
    ""

    citate = {C.norm(x) for x in re.findall(r"«([^»]+)»", testo)}
    out = []
    for v in r.get("voci") or []:
        slot, minuti = v.get("voce") or "", float(v.get("minuti") or 0)
        s = st["voci"].get((r["id"], slot))
        if minuti < L.MINUTI_MIN_VOCE or (s and (s["nome"] or s["non_persona"])):
            continue
        letta = (lettura or {}).get("voci", {}).get(slot)
        citata = {C.norm(slot), C.norm(v.get("etichetta"))} & (citate - {""})
        if citata or (letta and letta["tipo"] == "ignoto") or (lettura is None and not v.get("etichetta")):
            out.append((slot, minuti))
    return sorted(out, key=lambda x: (-x[1], x[0]))


def domande_di_registrazione(regs: dict, letture: dict, st: dict, righe: list[dict], md: dict, chiuse: dict, libere: set, fuori: Counter) -> list[dict]:
    out = []
    note = persone_note(regs, st)
    for fid in sorted(set(md) | {f for f, x in letture.items() if x["domanda"]}):
        r, lettura = regs.get(fid), letture.get(fid)
        if r is None:
            fuori["registrazione che non è nel quadro"] += 1
            continue
        testo = a_vista((lettura or {}).get("domanda") or md.get(fid))
        del_main = fid in md
        id_ = id_registrazione(fid)
        motivo = None
        if (r.get("durata_min") or 0) >= L.MINUTI_MAX_REGISTRAZIONE or r.get("sostituita_da"):
            motivo = "recording of 3 hours or more"
        elif fid in chiuse:
            motivo = "closed by the main session"
        elif registrazione_risposta(st, righe, fid, lettura):
            motivo = f"{_titolare.T.it.Nome} ha già risposto"
        elif id_ in libere:
            motivo = "risposta a parole da capire"
        elif (
            not del_main
            and evento_o_cena(r, lettura, testo)
            and not cita_persona_nota(testo, note, st)
        ):
            motivo = "unknown person at an event or a dinner"
        if motivo:
            fuori[f"{motivo}, question from a reader"] += 1
            continue
        aperte = voci_aperte(r, lettura, st, testo)
        out.append(
            {
                "id": id_,
                "tipo": "registrazione",
                "genere": "main" if del_main else "lettore",
                "file_id": fid,
                "slot": None,
                "domanda": testo,
                "nome_proposto": None,
                "scelte": [],
                **_base(r, lettura),
                "minuti": round(sum(m for _, m in aperte), 1),
                "minuti_al_massimo": True,
                "voci_aperte": [s for s, _ in aperte],
                "da": [
                    *(["main"] if del_main else []),
                    *(["lettore"] if (lettura or {}).get("domanda") else []),
                ],
                "lettore": None,
                "fiducia": None,
            }
        )
    return out


def domande_scritte_dal_main(main: list[dict], regs: dict, letture: dict, st: dict, libere: set, fuori: Counter) -> list[dict]:
    out = []
    for m in main:
        r = regs.get(m["file_id"])
        slot, testo, proposto = m.get("slot"), a_vista(m["domanda"]), m.get("nome_proposto") or ""
        if r is None or (slot and slot not in {v["voce"] for v in r.get("voci") or []}):
            fuori["domanda del main su una voce che non c'è"] += 1
            continue
        id_ = _id("main", r["id"], slot or "", C.norm(testo))
        if (
            id_ in st["risposte"]
            or id_ in libere

            or (slot and voce_chiusa(st, r["id"], slot, proposto))
        ):
            fuori[f"{_titolare.T.it.Nome} ha già risposto, domanda del main"] += 1
            continue
        lettura = letture.get(r["id"])
        aperte = [(s, x) for s, x in voci_aperte(r, lettura, st, testo) if not slot or s == slot]
        if slot and not aperte:
            aperte = [
                (slot, next(float(v.get("minuti") or 0) for v in r["voci"] if v["voce"] == slot))
            ]
        out.append(
            {
                "id": id_,
                "tipo": "voce" if slot else "registrazione",
                "genere": "main",
                "file_id": r["id"],
                "slot": slot,
                "domanda": testo,
                "nome_proposto": proposto or None,
                "scelte": list(m.get("scelte") or []),
                **_base(r, lettura),
                "minuti": round(sum(x for _, x in aperte), 1),
                "minuti_al_massimo": not slot,
                "voci_aperte": [s for s, _ in aperte],
                "da": ["main"],
                "lettore": _parere_lettore(lettura, slot)[0] if slot else None,
                "fiducia": None,
            }
        )
    return out


def valore_per_persona(tutte: list[dict]) -> tuple[dict[str, str], dict[str, float], set[str]]:
    ""

    persona: dict[str, str] = {}
    for d in tutte:
        nome = (d.get("nome_proposto") or "").strip().lower()
        persona[d["id"]] = f"persona:{nome}" if d["genere"] == "altra_persona" and nome else d["id"]
    valore: Counter = Counter()
    for d in tutte:
        valore[persona[d["id"]]] += d["minuti"] or 0
    prima: dict[str, dict] = {}
    for d in sorted(tutte, key=lambda d: (-(d["minuti"] or 0), d["file_id"], d["id"])):
        prima.setdefault(persona[d["id"]], d)
    seconda = {d["id"] for d in tutte if prima[persona[d["id"]]] is not d}
    return persona, valore, seconda


def costruisci(quadro: Path | None = None) -> dict:
    quadro = quadro or L.QUADRO
    q = _json(quadro / "quadro.json", {})
    regs = {r["id"]: r for r in q.get("registrazioni") or []}
    doc = _json(quadro / "proposte.json", {})
    registro = quadro / "conferme-owner.jsonl"
    righe = C.leggi(registro)
    st = C.stato(righe)
    da_capire = C.libere(registro, st=st)
    libere = {x["da"] for x in da_capire if x.get("da")}
    voci_libere = {(x["file_id"], x["slot"]) for x in da_capire if x.get("file_id") and x.get("slot")}

    for x in C.tutte_libere(registro):
        if x.get("da") and x["id"] in st["risposte"]:
            st["risposte"].setdefault(x["da"], []).extend(st["risposte"][x["id"]])
    letture = carica_letture(quadro)
    md, scritte, chiuse = carica_main(quadro, letture)
    fuori: Counter = Counter()
    del_modello = domande_del_modello(doc.get("voci") or [], regs, letture, st, fuori)
    tutte = [d for d in del_modello if d["id"] not in libere and (d["file_id"], d["slot"]) not in voci_libere]
    fuori["risposta a parole da capire"] += len(del_modello) - len(tutte)
    dei_lettori = domande_dei_lettori(doc.get("voci") or [], regs, letture, st, fuori)
    tutte += [
        d
        for d in dei_lettori
        if d["id"] not in libere and (d["file_id"], d["slot"]) not in voci_libere
    ]
    tutte += domande_di_registrazione(regs, letture, st, righe, md, chiuse, libere, fuori)
    tutte += domande_scritte_dal_main(scritte, regs, letture, st, libere, fuori)

    sciolte = _sciolte(quadro)
    if sciolte:
        prima = len(tutte)
        tutte = [d for d in tutte if d["id"] not in sciolte]
        fuori["sciolta da due verifiche"] += prima - len(tutte)





    rango = {"sei_tu": 2, "rumore": 1, "cameriere": 1}


    mese_in_cima = max((str(d.get("quando") or "")[:7] for d in tutte), default="")
    persona, valore, seconda = valore_per_persona(tutte)
    tutte.sort(
        key=lambda d: (

            str(d.get("quando") or "")[:7] != mese_in_cima,
            "main" not in d["da"],
            rango.get(d["genere"], 0),



            d["id"] in seconda,
            -valore[persona[d["id"]]],
            -d["minuti"],
            d["minuti_al_massimo"],
            d["file_id"],
            d["id"],
        )
    )
    for i, d in enumerate(tutte):
        d["a_vista"] = i < A_VISTA or "main" in d["da"]
    frasi = Frasi()
    for d in sorted(tutte, key=lambda d: d["file_id"]):
        di = d["slot"] or (d["voci_aperte"][0] if d["voci_aperte"] else "")
        minuto, frase = frasi.di(d["file_id"], di) if di else ("", "")
        d["minuto"], d["frase"], d["frase_di"] = minuto, frase, di or None
        d["link"] = link_al_minuto(d["link"], minuto)
    per: dict[str, dict] = {}
    for d in tutte:
        x = per.setdefault(d["genere"], {"domande": 0, "minuti": 0.0})
        x["domande"] += 1
        x["minuti"] = round(x["minuti"] + d["minuti"], 1)
    return {
        "versione": 1,
        "generato": max(str(doc.get("generato") or ""), str(q.get("generato") or "")),
        "da": {
            "proposte": doc.get("generato"),
            "quadro": q.get("generato"),
            "conferme": len(righe),
            "letture": len(letture),
        },
        "a_vista": A_VISTA,
        "mese_in_cima": mese_in_cima,
        "totali": {
            "domande": len(tutte),
            "minuti": round(sum(d["minuti"] for d in tutte if d["tipo"] == "voce"), 1),
            "per_genere": {k: per[k] for k in sorted(per)},
        },
        "fuori": {k: fuori[k] for k in sorted(fuori) if fuori[k]},
        "domande": tutte,
    }


def testo_json(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def riassunto(doc: dict, quante: int) -> str:
    t = doc["totali"]
    righe = [f"{t['domande']} questions, data from {doc['generato'][:16]}"]
    righe += [f"  {k:14} {x['domande']:5} questions {x['minuti']:8.0f} minutes" for k, x in t["per_genere"].items()]
    righe.append("fuori")
    righe += [f"  {n:5}  {k}" for k, n in doc["fuori"].items()]
    righe.append(f"le prime {quante}")
    for d in doc["domande"][:quante]:
        righe.append(f"  {d['id']} {d['file_id'][:8]} {d['slot'] or '-':10} {d['minuti']:6.1f} {'+'.join(d['da']):12} {d['domanda'][:90]}")
    altre = [(i, d) for i, d in enumerate(doc["domande"], 1) if "main" in d["da"] and i > quante]
    if altre:
        righe.append("the others chosen by the main")
        righe += [f"  {i:4}° {d['file_id'][:8]} {d['minuti']:6.1f} {d['domanda'][:90]}" for i, d in altre]
    righe.append("impronta " + hashlib.sha256(testo_json(doc).encode()).hexdigest())
    return "\n".join(righe)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "The questions about who speaks in the Plaud recordings: one list, rebuilt at every run in `quadro/domande.json`.",
        )
    )
    ap.add_argument("--prova", action="store_true", help="prints briefly and does not write")
    ap.add_argument("--su", type=Path, help="writes here instead of quadro/domande.json")
    ap.add_argument("--quante", type=int, default=A_VISTA)
    a = ap.parse_args(argv)
    doc = costruisci()
    if a.prova:
        print(riassunto(doc, a.quante))
        if not a.su:
            return 0
    dove = a.su or (L.QUADRO / "domande.json")
    tmp = dove.with_name(dove.name + ".tmp")
    tmp.write_text(testo_json(doc), encoding="utf-8")
    tmp.replace(dove)
    if not a.prova:
        print(f"{doc['totali']['domande']} domande in {dove}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

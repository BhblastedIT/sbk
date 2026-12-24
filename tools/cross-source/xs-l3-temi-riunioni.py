#!/usr/bin/env python3
""


































































from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import itertools
import json
import os
import re
import sqlite3
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

QUI = Path(__file__).resolve().parent
STRUMENTI = QUI.parent
for _p in (QUI, STRUMENTI):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if str(STRUMENTI / "secondbrain") not in sys.path:
    sys.path.append(str(STRUMENTI / "secondbrain"))

import xs_temi_schema as TS  # noqa: E402


STADIO = "l3_temi_riunioni"



VERSIONE_PROMPT = 2











SOGLIA_CORTA = 200


SOGLIA_VUOTA_ROTTA = 3_000

SOGLIA_INTERA = 150_000

FINESTRA = 100_000
SOVRAPPOSIZIONE = 15_000

CONFIDENZA_RIASSUNTO = 0.6

CONFIDENZA_CORTA = 0.5

SOGLIA_RIASSUNTO = 200

MASSIMO_PER_GIRO = 50




ESITO_SENZA_TITOLARE_DI_PRIMA = "senza_titolare"

MASSIMO_TEMI = 60

TOLLERANZA_S = 120.0
TOLLERANZA_BATTUTE = 2

PAROLE_TITOLO = 6




DURATA_MINIMA_S = 60


TOLLERANZA_IMPEGNO_S = 10.0

LINGUA_DEI_TESTI = "English"


FONTI = (
    "plaud",
    "tactiq",
    "whatsapp",
    "slack",
    "slack_dm",
    "attio_notes",
    "attio_call",
    "chatgpt",
    "notion",
    "gdrive",
    "email",
    "voice_memo",
)

FONTE_DEL_REGIME = {
    "plaud": "plaud",
    "tactiq": "tactiq",
    "attio": "attio_call",
    "voicememos": "voice_memo",
    "gdrive": "gdrive",
    "email": "email",
}




PREFISSO_SPAZI_ATTIO = "attio-"

STATI_RIASSUNTO = ("solo_riassunto", "solo_appunti")


SCARICHI_AUDIO = (
    "plaud/raw",
    "tactiq/raw",
    "voice-memos/transcripts",
    "gdrive/gdrive-index.json",
    "attio*/transcripts",
)






DERIVATI_NEGLI_SCARICHI = (
    "plaud/raw/_speaker_analysis.json",
    "plaud/raw/_calendar_crossref.json",
)
LUCCHETTO = ".lucchetto-temi"

TABELLA_DA_RIFARE = "tabella_da_rifare"

NON_ADESSO = 75



ASPETTA_INDICE = "aspetta l'indice della zona Audio"

ISTRUZIONI = f"""Split into topics the transcript of ONE conversation (a meeting, a call, an evening).

Read everything before writing. A topic is a subject the conversation deals with: something is decided, discussed or \
asked.

The right grain is that of someone telling a colleague who was not there about the meeting: they say what was talked \
about, subject by subject. So:
- split by subject, not by time: if a subject comes back later it is the SAME topic, with one more interval;
- an aside (a few lines about something else inside a subject, a joke, a practical question) is not a \
topic: it stays inside the topic it falls in;
- if the lines have times, no interval is shorter than {DURATA_MINIMA_S} seconds: a shorter stretch \
belongs to the topic around it;
- do not break a subject into many pieces of a few minutes, and do not make a container that puts together subjects \
far apart only because they are close in time or the same person deals with them;
- there is no number of topics to reach: the conversation says how many there are. Do not invent any.
Made-up example: in one hour people talk about moving the office for ten minutes, then about the new price list for \
twenty, then go back to the move for five; halfway through the price list someone asks whether the coffee has run out. \
The topics are two: the move, with two intervals, and the price list. The coffee is an aside.
In notes and minutes without times (lines [#n]) the sections of the text are usually the topics, and a topic can sit \
in a single line.

Every line of the transcript starts with the time from the beginning ([mm:ss] or [h:mm:ss]) or, if the source has no \
times, with the number of the turn ([#12]); then the voice label (Speaker 1, Speaker 2...) if the source separates voices.

For each topic an object with:
- "ordine": order number, by the first point where it appears;
- "titolo": two to four words (six at most), generic, without names of people;
- "tipo": "lavoro" (work) or "personale" (personal);
- "delicato": true if it is about someone's health, family, bereavement, relationships, private life or debts. A \
sensitive topic has only a generic title and intervals: empty summary, empty lists;
- "intervalli": list of pairs [start, end] with the times ("mm:ss") or the turn numbers, taken from the lines;
- "riassunto": two to four sentences on what is said, without quoting whole sentences of the people;
- "chi_ne_parla": list of {{"voce": label as it is in the text, "peso": share of the topic said by that voice, from 0 \
to 1}}. Do not guess the names;
- "decisioni": list of {{"testo", "chi", "confidenza": "alta"|"media"|"bassa"}} (high, medium, low): only something \
settled IN THIS conversation by those who are there (something is chosen, approved, established, and nobody stays \
against it). These are not decisions: a proposal or a hypothesis, the strategy or plan that someone describes, \
something decided elsewhere or earlier and only reported here;
- "impegni": list of {{"chi", "che_cosa", "a_chi", "entro", "quando", "confidenza"}}: something someone says they will \
do, or agrees to do when asked. An idea, a “we could”, a “maybe” are not commitments. Even a \
conversation of a few minutes can have some: do not skip them. "chi" and "a_chi" are labels or null, "entro" a date \
YYYY-MM-DD worked out from the date of the conversation (tomorrow, Monday, next week) or null, never \
invented; "quando" the time (or the turn number) at which the commitment is made, inside the intervals of its topic;
- "domande_aperte": list of {{"testo", "chi_la_pone"}}: what is still to be decided or found out;
- "entita": list of {{"nome", "tipo"}}: brands, products, companies, places, tools, figures that are named (tipo: \
persona, organizzazione, prodotto, luogo, cifra, altro);
- "confidenza": from 0 to 1, how sure you are of title and boundaries together; below 0.5 if the text is confused.

Write titles, summaries and texts in {LINGUA_DEI_TESTI}, even if the conversation is in another language.

At the end check: the intervals cover the conversation (the gaps are silences, greetings, noise, and go in \
"fuori_tema"); no topic is doubled.

Answer only with a JSON object: {{"temi": [...], "fuori_tema": [{{"da", "a", "perche"}}]}}."""

ISTRUZIONI_RIASSUNTO = f"""Split into topics the SUMMARY of a conversation (there is no transcript). Each topic is a \
distinct subject the summary names. For each topic the same fields as the reading of a transcript: "ordine", \
"titolo" (two to four words, without names of people), "tipo" ("lavoro" or "personale"), "delicato" (health, family, \
bereavement, relationships, private life, debts: title only, the rest empty), "intervalli" always [], "riassunto" (one \
to three sentences), "chi_ne_parla" [], "decisioni", "impegni" (with "quando" null), "domande_aperte", "entita", \
"confidenza" from 0 to 1. A decision is something settled in that conversation by those who were there, not a plan \
described nor something decided elsewhere; a commitment is something someone says they will do, not an idea. Write in \
{LINGUA_DEI_TESTI}. Answer only with a JSON object: {{"temi": [...], "fuori_tema": []}}."""

ISTRUZIONI_RICUCITURA = f"""A long conversation was read in overlapping windows; each window gave \
its list of topics. Merge the lists: two topics are the same topic when they talk about the same subject, even at \
different points of the conversation (a topic that comes back) or in the shared part of two windows; do not merge \
different subjects only because they are close in time. You do not see the text, only the lists. Every topic of the windows (by "id") goes into one group only; a topic that merges with nothing is a group on \
its own. For each group write a title (two to four words, without names of people) and a summary (two to four sentences) in \
{LINGUA_DEI_TESTI}. Answer only with a JSON object: {{"gruppi": [{{"temi": ["id", ...], "titolo": "...", \
"riassunto": "..."}}]}}."""


def _ora_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def log(riga: str) -> None:
    print(riga, flush=True)


def avviso(riga: str) -> None:
    print(riga, file=sys.stderr, flush=True)





def radice_zona() -> Path:
    ""
    return Path(os.environ.get("SBK_DATA") or Path.home() / ".sbk-data")


def percorso_indice() -> Path:
    return radice_zona() / "audio" / "indice" / "indice.sqlite"


def percorso_scelte() -> Path:
    return radice_zona() / "audio" / "indice" / "scelte.json"


def percorso_risposte() -> Path:
    return TS.percorso(TS.RISPOSTE)


def percorso_segnalibro() -> Path:
    return TS.percorso(TS.SEGNALIBRO)





def ultimo_scarico() -> float:
    ""


    import sorgenti

    base = radice_zona()
    derivati = [base / d for d in DERIVATI_NEGLI_SCARICHI]
    ultima = 0.0
    for rel in SCARICHI_AUDIO:
        for p in base.glob(rel) if "*" in rel else [base / rel]:
            ultima = max(ultima, sorgenti.data_dello_scarico(p, derivati))
    return ultima


def stato_indice() -> tuple[str, str]:
    ""
    p = percorso_indice()
    if not p.exists():
        return (
            "manca",
            "the Audio area index is missing (audio/indice/indice.sqlite): a run of the index is needed",
        )
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
        try:
            tabelle = {
                r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        return "illeggibile", f"the Audio area index cannot be read ({type(e).__name__})"
    if not {"conversazioni", "catture"} <= tabelle:
        return "illeggibile", "the Audio area index does not have the conversation tables"
    quando = p.stat().st_mtime
    scarico = ultimo_scarico()
    if scarico > quando:
        return "vecchio", (
            "the Audio area index is older than the last download of the audio sources: the topics wait for a "
            "run of the index"
        )
    return "ok", ""


def _json(v, vuoto):
    if v is None or v == "":
        return vuoto
    if isinstance(v, list | dict):
        return v
    try:
        x = json.loads(v)
    except (TypeError, ValueError):
        return vuoto
    return x if isinstance(x, type(vuoto)) else vuoto


@dataclass
class Conversazione:
    id: str
    principale: str = ""
    catture: list[str] = field(default_factory=list)
    titolo: str = ""
    inizio: str = ""
    inizio_ts: float | None = None
    durata_s: float | None = None
    episodi_kb: list[str] = field(default_factory=list)
    con_te: str = ""

    righe: dict[str, dict] = field(default_factory=dict)
    pezzi: list[tuple] = field(default_factory=list)

    @property
    def fonte_zona(self) -> str:
        r = self.righe.get(self.principale) or {}
        return str(
            r.get("fonte") or (self.principale.split(":", 1)[0] if ":" in self.principale else "")
        )

    @property
    def fonte(self) -> str:
        z = self.fonte_zona
        if z not in FONTE_DEL_REGIME and z.startswith(PREFISSO_SPAZI_ATTIO):
            return FONTE_DEL_REGIME["attio"]
        return FONTE_DEL_REGIME.get(z, z or "altro")

    @property
    def data(self) -> str:
        return str(self.inizio or "")[:10]

    def firma(self, fuori: set[str]) -> str:
        ""
        parti = [self.id]
        for cid in sorted(self.catture):
            r = self.righe.get(cid) or {}
            parti.append(
                f"{cid}|{r.get('impronta') or ''}|{r.get('stato_fonte') or ''}|{r.get('segno_testo') or ''}|"
                f"{int(cid in fuori)}"
            )
        parti.extend("|".join(str(x) for x in p) for p in self.pezzi)
        return hashlib.sha256("\n".join(parti).encode("utf-8")).hexdigest()[:32]


def conversazioni_dell_indice() -> list[Conversazione]:
    ""
    p = percorso_indice()
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        col_v = {r[1] for r in con.execute("PRAGMA table_info(conversazioni)")}
        col_c = {r[1] for r in con.execute("PRAGMA table_info(catture)")}
        tabelle = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        convs: dict[str, Conversazione] = {}
        for r in con.execute("SELECT * FROM conversazioni"):
            d = dict(r)
            convs[d["id"]] = Conversazione(
                id=d["id"],
                principale=str(d.get("principale") or ""),
                catture=[str(x) for x in _json(d.get("catture"), [])],
                titolo=str(d.get("titolo") or ""),
                inizio=str(d.get("inizio") or ""),
                inizio_ts=d.get("inizio_ts") if "inizio_ts" in col_v else None,
                durata_s=d.get("durata_s"),
                episodi_kb=[str(x) for x in _json(d.get("episodi_kb"), [])],
                con_te=str(d.get("con_te") or "") if "con_te" in col_v else "",
            )
        voluti = [
            c
            for c in (
                "id",
                "fonte",
                "impronta",
                "stato_fonte",
                "riassunto_in",
                "tema",
                "testo_in",
                "conversazione",
                "segno_testo",
            )
            if c in col_c
        ]
        appartiene: dict[str, str] = {}
        if "membri" in tabelle:
            for m in con.execute("SELECT conversazione, cattura FROM membri"):
                appartiene[m[1]] = m[0]
        for r in con.execute(f"SELECT {', '.join(voluti)} FROM catture"):
            d = dict(r)
            cid = d.get("id")
            conv = appartiene.get(cid) or d.get("conversazione")
            if conv in convs:
                convs[conv].righe[cid] = d
                if cid not in convs[conv].catture:
                    convs[conv].catture.append(cid)
        if "pezzi" in tabelle:
            for r in con.execute(
                "SELECT conversazione, ordine, cattura, da_s, a_s, segnato FROM pezzi ORDER BY conversazione, ordine"
            ):
                if r[0] in convs:
                    convs[r[0]].pezzi.append(tuple(r))

        if "allineamenti" in tabelle:
            for r in con.execute(
                "SELECT conversazione, cattura, scarto_s FROM allineamenti ORDER BY conversazione, cattura"
            ):
                if r[0] in convs:
                    convs[r[0]].pezzi.append(("allineamento", *tuple(r)))
    finally:
        con.close()
    return sorted(
        convs.values(),
        key=lambda c: (c.inizio_ts is None, -(c.inizio_ts or 0.0), c.id),
    )


def catture_fuori_dalla_zona() -> set[str]:
    ""



    try:
        d = json.loads(percorso_scelte().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    try:
        import xs_l3_common as C

        acceso = bool(C.SEGNI_FUORI_DALLA_CATENA.get("inutile"))
        motivi = dict(C.INUTILI_FUORI_DALLA_CATENA)

    except Exception:  # noqa: BLE001
        acceso, motivi = True, None
    if not acceso:
        return set()
    fuori = set()
    for c in d.get("inutili") or []:
        if isinstance(c, dict) and c.get("id"):
            if motivi is None or motivi.get(str(c.get("motivo") or "")):
                fuori.add(str(c["id"]))
    return fuori





def _testo_dal_motore(cattura_o_conversazione: str) -> dict:
    ""
    import sb_audio

    return sb_audio.testo(cattura_o_conversazione, per_assistente=True)



LEGGI_TESTO = _testo_dal_motore


def battute_della_conversazione(conv: Conversazione, fuori: set[str]) -> tuple[list[dict], dict]:
    ""

    r = LEGGI_TESTO(conv.id) or {}
    if not (r.get("ok") and r.get("battute")) and conv.principale:
        r = LEGGI_TESTO(conv.principale) or {}
    return battute_per_il_modello(r.get("battute") or [], fuori), r


def battute_per_il_modello(battute: list[dict], fuori: set[str]) -> list[dict]:
    ""

    out = []
    for b in battute:
        if not isinstance(b, dict) or b.get("segnata"):
            continue
        if str(b.get("cattura") or "") in fuori:
            continue
        if not str(b.get("testo") or "").strip():
            continue
        out.append(b)
    return out


def _sciogli_ai_content(testo: str) -> str:
    ""
    s = (testo or "").strip()
    if s.startswith("{"):
        try:
            d = json.loads(s)
        except ValueError:
            return s
        if isinstance(d, dict) and isinstance(d.get("ai_content"), str):
            return d["ai_content"].strip()
    return s


def file_riassunto_plaud(conv: Conversazione, cattura: str | None = None) -> dict | None:
    ""

    for cid in [cattura] if cattura else sorted(conv.catture):
        r = conv.righe.get(cid or "") or {}
        rel = r.get("riassunto_in")
        if not rel or str(r.get("fonte") or "") != "plaud":
            continue
        p = Path(rel) if Path(rel).is_absolute() else radice_zona() / rel
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict):
            return d
    return None


def scaletta_plaud(conv: Conversazione, risposta_testo: dict) -> list[dict]:
    ""

    da = str(risposta_testo.get("testo_da") or risposta_testo.get("cattura") or "")
    if not da or str((conv.righe.get(da) or {}).get("fonte") or "") != "plaud":
        return []
    d = file_riassunto_plaud(conv, da)
    out = []
    for x in (d or {}).get("scaletta") or []:
        if isinstance(x, dict) and isinstance(x.get("da_ms"), int | float) and x.get("tema"):
            out.append(
                {"da_s": float(x["da_ms"]) / 1000.0, "tema": " ".join(str(x["tema"]).split())[:200]}
            )
    return out


def testo_riassunto(conv: Conversazione) -> str:
    ""

    pezzi = []
    for cid in sorted(conv.catture):
        r = conv.righe.get(cid) or {}
        if str(r.get("stato_fonte") or "") in STATI_RIASSUNTO:
            t = LEGGI_TESTO(cid) or {}
            righe = [
                str(b.get("testo") or "").strip()
                for b in t.get("battute") or []
                if isinstance(b, dict)
            ]
            if any(righe):
                pezzi.append("\n".join(x for x in righe if x))
    d = file_riassunto_plaud(conv)
    if d and isinstance(d.get("riassunto"), str):
        s = _sciogli_ai_content(d["riassunto"])
        if s:
            pezzi.append(s)
    return "\n\n".join(pezzi)





def strada_per(caratteri: int, *, ha_parlato: bool, ha_riassunto: bool) -> str | None:
    ""
    if not ha_parlato:
        return "riassunto" if ha_riassunto else None
    if caratteri < SOGLIA_CORTA:
        return "corta"
    if caratteri <= SOGLIA_INTERA:
        return "intera"
    return "finestre"


def finestre(righe: list[str]) -> list[tuple[int, int]]:
    ""

    out = []
    i = 0
    n = len(righe)
    while i < n:
        tot = 0
        j = i
        while j < n and (j == i or tot + len(righe[j]) + 1 <= FINESTRA):
            tot += len(righe[j]) + 1
            j += 1
        out.append((i, j))
        if j >= n:
            break
        indietro = 0
        k = j
        while k > i + 1 and indietro + len(righe[k - 1]) + 1 <= SOVRAPPOSIZIONE:
            indietro += len(righe[k - 1]) + 1
            k -= 1
        i = max(k, i + 1)
    return out


@dataclass
class Richiesta:
    custom_id: str
    system: str
    user: str


def _voci_del_testo(battute: list[dict]) -> list[str]:
    viste = []
    for e in TS.etichette(battute):
        if e and e not in viste:
            viste.append(e)
    return viste


def testa_della_richiesta(conv: Conversazione, battute: list[dict], unita: str) -> str:
    durata = conv.durata_s or 0
    voci = _voci_del_testo(battute)


    quanto = f"duration {int(round(durata / 60))} minutes" if durata > 0 else "duration unknown"
    righe = [
        f"Conversation on {conv.data or 'date unknown'}, {quanto}, "
        f"source {conv.fonte_zona or 'unknown'}.",
        "Voices: " + (", ".join(voci) if voci else "the source does not separate the voices") + ".",
        (
            "Boundaries are written with the times of the lines (mm:ss or h:mm:ss)."
            if unita == "secondi"
            else "The source has no times: boundaries are written with the turn numbers of the lines ([#n] → n)."
        ),
    ]
    return "\n".join(righe)


def testo_scaletta(scaletta: list[dict], base: float) -> str:
    if not scaletta:
        return ""
    righe = [
        "Outline written by the recorder: a hint of the points where the subject changes. They are NOT the topics: a topic "
        "often gathers several items of the outline, and an item can be wrong."
    ]
    for x in scaletta:
        righe.append(f"- [{TS.ora_testo(x['da_s'] - base)}] {x['tema']}")
    return "\n".join(righe)




_OGGETTO = re.compile(r"\{.*\}", re.S)


def json_della_risposta(testo: str) -> dict | None:
    m = _OGGETTO.search(testo or "")
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _limite(battute: list[dict], unita: str) -> float:
    if unita == "battute":
        return float(len(battute))
    base = TS.base_dei_tempi(battute)
    tempi = [float(b["da_s"]) - base for b in battute if isinstance(b.get("da_s"), int | float)]
    fine = [float(b["a_s"]) - base for b in battute if isinstance(b.get("a_s"), int | float)]
    return max(tempi + fine) if (tempi or fine) else 0.0


def temi_della_risposta(
    testo: str,
    *,
    unita: str,
    limite: float,
    con_intervalli: bool = True,
    vuota_rotta: bool = False,
) -> tuple[list[dict], list[dict]] | None:
    ""





    d = json_della_risposta(testo)
    if d is None or not isinstance(d.get("temi"), list):
        return None
    if len(d["temi"]) > MASSIMO_TEMI:
        return None
    if vuota_rotta and not d["temi"]:



        return None
    tolleranza = TOLLERANZA_S if unita == "secondi" else TOLLERANZA_BATTUTE
    temi = []
    incisi: list[tuple[float, dict]] = []
    for t in d["temi"]:
        if not isinstance(t, dict):
            continue
        if not str(t.get("titolo") or "").strip():


            return None
        t = dict(t)
        iv = TS.normalizza_intervalli(t.get("intervalli")) if con_intervalli else []
        for a, b in iv:
            if a > limite + tolleranza or b > limite + tolleranza:
                return None
        iv = [[min(a, limite), min(b, limite)] for a, b in iv]
        if con_intervalli and not iv:
            continue
        impegni = []
        for x in t.get("impegni") or []:
            if isinstance(x, dict):
                x = dict(x)
                x["minuto_s"] = TS.secondi_da_ora(x.get("quando", x.get("minuto_s")))
                impegni.append(x)
        t["impegni"] = impegni
        if unita == "secondi" and con_intervalli:


            puliti = TS.togli_intervalli_corti(iv, DURATA_MINIMA_S)
            if not puliti:
                incisi.append((iv[0][0], t))
                continue
            iv = puliti
        t["intervalli"] = iv
        parole = str(t.get("titolo") or "").split()
        t["titolo"] = " ".join(parole[:PAROLE_TITOLO])
        temi.append(t)
    if con_intervalli and d["temi"] and not temi:
        return None
    for punto, t in incisi:
        _riporta_nel_tema(temi, punto, t)
    fuori = [x for x in d.get("fuori_tema") or [] if isinstance(x, dict)]
    return temi, fuori


def _riporta_nel_tema(temi: list[dict], punto: float, inciso: dict) -> None:
    ""



    if inciso.get("delicato") is True:
        return
    candidati = [t for t in temi if t.get("delicato") is not True and t.get("intervalli")]
    if not candidati:
        return

    def distanza(t: dict) -> float:
        return min(
            0.0 if a <= punto <= b else min(abs(punto - a), abs(punto - b))
            for a, b in t["intervalli"]
        )

    ospite = min(candidati, key=distanza)
    for campo in ("impegni", "decisioni"):
        aggiunti = [x for x in inciso.get(campo) or [] if isinstance(x, dict)]
        if aggiunti:
            ospite[campo] = [*(ospite.get(campo) or []), *aggiunti]


def unisci_finestre(per_finestra: list[list[dict]], gruppi: list[dict] | None) -> list[dict]:
    ""


    per_id = {
        f"f{n}-{k}": t
        for n, temi in enumerate(per_finestra, start=1)
        for k, t in enumerate(temi, start=1)
    }
    usati: set[str] = set()
    uniti = []
    for g in gruppi or []:
        if not isinstance(g, dict):
            continue
        ids = [
            i for i in g.get("temi") or [] if isinstance(i, str) and i in per_id and i not in usati
        ]
        if not ids:
            continue
        usati.update(ids)
        membri = [per_id[i] for i in ids]
        uniti.append(_fondi(membri, g.get("titolo"), g.get("riassunto")))
    for i, t in per_id.items():
        if i not in usati:
            uniti.append(_fondi([t], None, None))
    uniti.sort(key=lambda t: ((t.get("intervalli") or [[1e18]])[0][0], t.get("titolo") or ""))
    for n, t in enumerate(uniti, start=1):
        t["ordine"] = n
    return uniti


def _fondi(membri: list[dict], titolo, riassunto) -> dict:
    iv = []
    for t in membri:
        iv.extend(TS.normalizza_intervalli(t.get("intervalli")))
    delicato = any(t.get("delicato") is True for t in membri)
    personale = all(str(t.get("tipo") or "") == "personale" for t in membri)

    def unici(campo: str, chiave: str) -> list:
        visti, out = set(), []
        for t in membri:
            for x in t.get(campo) or []:
                if not isinstance(x, dict):
                    continue
                k = re.sub(r"\W+", " ", str(x.get(chiave) or "").lower()).strip()
                if k in visti:
                    continue
                visti.add(k)
                out.append(x)
        return out

    voci: dict[str, float] = {}
    for t in membri:
        for x in t.get("chi_ne_parla") or []:
            if isinstance(x, dict) and x.get("voce"):
                v = str(x["voce"])
                voci[v] = max(voci.get(v, 0.0), float(TS._confidenza_numero(x.get("peso"))))
    conf = [float(TS._confidenza_numero(t.get("confidenza"))) for t in membri]
    primo = membri[0]
    return {
        "titolo": " ".join(str(titolo or primo.get("titolo") or "").split()[:PAROLE_TITOLO]),
        "tipo": "personale" if (personale or delicato) else "lavoro",
        "delicato": delicato,
        "intervalli": TS.normalizza_intervalli(iv),
        "riassunto": str(riassunto or primo.get("riassunto") or ""),
        "chi_ne_parla": [{"voce": v, "peso": p} for v, p in sorted(voci.items())],
        "decisioni": unici("decisioni", "testo"),
        "impegni": unici("impegni", "che_cosa"),
        "domande_aperte": unici("domande_aperte", "testo"),
        "entita": unici("entita", "nome"),
        "confidenza": round(sum(conf) / len(conf), 3) if conf else 0.0,
    }





def leggi_segnalibro() -> dict:
    try:
        d = json.loads(percorso_segnalibro().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict) or not isinstance(d.get("conversazioni"), dict):
        d = {"schema": 1, "conversazioni": {}}
    return d


def scrivi_segnalibro(d: dict) -> None:
    TS._scrivi_atomico(
        percorso_segnalibro(), json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    )


def file_risposta(conv_id: str, impronta: str, parte: str) -> Path:
    ""
    return (
        percorso_risposte()
        / TS.nome_file(conv_id)[: -len(".json")]
        / f"{impronta[:16]}-v{VERSIONE_PROMPT}-{parte}.json"
    )


def leggi_risposta_in_cache(conv_id: str, impronta: str, parte: str) -> dict | None:
    try:
        d = json.loads(file_risposta(conv_id, impronta, parte).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def scrivi_risposta_in_cache(conv_id: str, impronta: str, parte: str, d: dict) -> None:
    TS._scrivi_atomico(
        file_risposta(conv_id, impronta, parte), json.dumps(d, ensure_ascii=False, indent=1) + "\n"
    )





@dataclass
class Lavoro:
    ""

    conv: Conversazione
    strada: str
    battute: list[dict]
    impronta: str
    unita: str
    righe: list[str]
    testo_riassunto: str = ""
    scaletta: list[dict] = field(default_factory=list)
    fonte_testo: str = ""
    con_te: bool = False
    finestre: list[tuple[int, int]] = field(default_factory=list)

    firma: str = ""

    @property
    def caratteri(self) -> int:
        return (
            len(self.testo_riassunto)
            if self.strada == "riassunto"
            else sum(len(r) + 1 for r in self.righe)
        )

    def parti(self) -> list[str]:
        if self.strada == "finestre":
            return [f"f{n:02d}" for n in range(1, len(self.finestre) + 1)]
        return [self.strada]


def prepara(conv: Conversazione, fuori: set[str]) -> Lavoro | None:
    ""
    battute, r = battute_della_conversazione(conv, fuori)
    unita = TS.unita_delle_battute(battute)
    righe = TS.righe_con_etichette(battute) if battute else []
    con_te = conv.con_te == "si" or any(b.get("tu") is True for b in battute)
    fonte_testo = str(r.get("fonte") or conv.fonte_zona or "")
    if battute:
        caratteri = sum(len(x) + 1 for x in righe)
        strada = strada_per(caratteri, ha_parlato=True, ha_riassunto=False)
        lav = Lavoro(
            conv=conv,
            strada=strada or "corta",
            battute=battute,
            impronta=TS.impronta_testo(battute),
            unita=unita,
            righe=righe,
            fonte_testo=fonte_testo,
            con_te=con_te,
        )
        if lav.strada in ("intera", "finestre"):
            lav.scaletta = scaletta_plaud(conv, r)
        if lav.strada == "finestre":
            lav.finestre = finestre(righe)
        return lav
    riassunto = testo_riassunto(conv)
    if len(riassunto.strip()) < SOGLIA_RIASSUNTO:
        return None
    return Lavoro(
        conv=conv,
        strada="riassunto",
        battute=[],
        impronta=hashlib.sha256(riassunto.encode("utf-8")).hexdigest(),
        unita="battute",
        righe=[],
        testo_riassunto=riassunto,
        fonte_testo=fonte_testo,
        con_te=con_te,
    )


def richiesta_di(lav: Lavoro, parte: str) -> Richiesta:
    cid = f"temi/{lav.conv.id}/{parte}"
    if lav.strada == "riassunto":
        user = (
            f"Conversation on {lav.conv.data or 'date unknown'}, source {lav.conv.fonte_zona or 'unknown'}.\n\n"
            f"Summary:\n{lav.testo_riassunto}"
        )
        return Richiesta(cid, ISTRUZIONI_RIASSUNTO, user)
    testa = testa_della_richiesta(lav.conv, lav.battute, lav.unita)
    scal = (
        testo_scaletta(lav.scaletta, TS.base_dei_tempi(lav.battute))
        if lav.unita == "secondi"
        else ""
    )
    if lav.strada == "finestre":
        n = int(parte[1:])
        da, a = lav.finestre[n - 1]
        corpo = "\n".join(lav.righe[da:a])
        testa += (
            f"\nThis is window {n} of {len(lav.finestre)} of the transcript: the times are those of the "
            "whole conversation. Write only the topics that appear in this window, with their boundaries inside the "
            "window."
        )
    else:
        corpo = "\n".join(lav.righe)
    user = testa + ("\n\n" + scal if scal else "") + "\n\nTrascrizione:\n" + corpo
    return Richiesta(cid, ISTRUZIONI, user)


def richiesta_ricucitura(lav: Lavoro, per_finestra: list[list[dict]]) -> Richiesta:
    elenco = []
    for n, temi in enumerate(per_finestra, start=1):
        for k, t in enumerate(temi, start=1):
            elenco.append(
                {
                    "id": f"f{n}-{k}",
                    "titolo": t.get("titolo") or "",
                    "tipo": t.get("tipo") or "",
                    "delicato": bool(t.get("delicato") is True),
                    "intervalli": [
                        [TS.ora_testo(a), TS.ora_testo(b)] if lav.unita == "secondi" else [a, b]
                        for a, b in TS.normalizza_intervalli(t.get("intervalli"))
                    ],
                    "riassunto": "" if t.get("delicato") is True else str(t.get("riassunto") or ""),
                }
            )
    user = (
        f"Conversation on {lav.conv.data or 'date unknown'}, {len(per_finestra)} windows.\n\n"
        "Topics of the windows:\n" + json.dumps(elenco, ensure_ascii=False, indent=1)
    )
    return Richiesta(f"temi/{lav.conv.id}/ricucitura", ISTRUZIONI_RICUCITURA, user)


def _copertura(temi: list[dict], lav: Lavoro) -> float:
    iv = TS.normalizza_intervalli([x for t in temi for x in t.get("intervalli") or []])
    if not iv:
        return 0.0
    if lav.unita == "battute":
        tot = float(len(lav.battute))
    else:
        base = TS.base_dei_tempi(lav.battute)
        tempi = [float(b["da_s"]) - base for b in lav.battute]
        tot = (_limite(lav.battute, "secondi") - min(tempi)) if tempi else 0.0
    return round(min(1.0, TS._lunghezza(iv) / tot), 3) if tot > 0 else 0.0


def file_dei_temi(
    lav: Lavoro, temi: list[dict], fuori_tema: list[dict], modello: str, vecchio: dict | None
) -> dict:
    ""
    temi = [dict(t) for t in temi]
    for n, t in enumerate(
        sorted(temi, key=lambda x: ((x.get("intervalli") or [[0]])[0][0])), start=1
    ):
        t["ordine"] = int(t.get("ordine") or n)
        if lav.strada == "riassunto":
            t["confidenza"] = min(
                float(TS._confidenza_numero(t.get("confidenza"))), CONFIDENZA_RIASSUNTO
            )
    temi = [TS.normalizza_tema(t) for t in temi]


    tolleranza = TOLLERANZA_IMPEGNO_S if lav.unita == "secondi" else 0.0
    for t in temi:
        for x in t.get("impegni") or []:
            if not TS.minuto_nel_tema(x.get("minuto_s"), t.get("intervalli") or [], tolleranza):
                x["fuori_dal_tema"] = True
    stessa = vecchio is None or vecchio.get("unita_confini") == lav.unita
    temi = TS.conserva_id(
        lav.conv.id, lav.impronta, temi, (vecchio or {}).get("temi"), stessa_unita=stessa
    )
    vivi = [t for t in temi if not t.get("superato_da")]
    return TS.normalizza_file(
        {
            "conversazione": lav.conv.id,
            "catture": sorted(lav.conv.catture),
            "episodi_kb": lav.conv.episodi_kb,
            "data": lav.conv.data,
            "durata_s": lav.conv.durata_s or 0.0,
            "fonte_testo": lav.fonte_testo,
            "unita_confini": lav.unita,
            "impronta_testo": lav.impronta,
            "versione_prompt": VERSIONE_PROMPT,
            "modello": modello,
            "letto_il": _ora_iso(),
            "strada": lav.strada,
            "copertura": _copertura(vivi, lav),
            "con_te": lav.con_te,

            "voci": TS.voci_delle_etichette(lav.battute),
            "temi": temi,
            "fuori_tema": fuori_tema,
        }
    )


def aggiorna_le_voci(lav: Lavoro) -> bool:
    ""


    vecchio = TS.leggi_file(lav.conv.id)
    if vecchio is None:
        return False
    voci = TS.voci_delle_etichette(lav.battute)
    if vecchio.get("voci") == voci:
        return False
    vecchio["voci"] = voci
    return TS.scrivi_file(vecchio)[1]


def tema_corto(lav: Lavoro) -> list[dict]:
    ""
    frase = ""
    for cid in [lav.conv.principale, *sorted(lav.conv.catture)]:
        t = (lav.conv.righe.get(cid) or {}).get("tema")
        if isinstance(t, str) and t.strip():
            frase = " ".join(t.split())
            break
    titolo = " ".join(str(lav.conv.titolo or "").split()[:PAROLE_TITOLO]) or " ".join(
        frase.split()[:PAROLE_TITOLO]
    )
    if lav.unita == "battute":
        iv = [[1.0, float(len(lav.battute))]]
    else:
        base = TS.base_dei_tempi(lav.battute)
        iv = [[min(float(b["da_s"]) - base for b in lav.battute), _limite(lav.battute, "secondi")]]
    return [
        {
            "ordine": 1,
            "titolo": titolo or "Conversazione",
            "tipo": "lavoro",
            "delicato": False,
            "intervalli": iv,
            "riassunto": frase,
            "confidenza": CONFIDENZA_CORTA,
        }
    ]





@dataclass
class Conti:
    conversazioni: int = 0
    invariate: int = 0
    rifirmate: int = 0
    senza_testo: int = 0
    fuori_pavimento: int = 0
    corte_scritte: int = 0
    scritte: int = 0
    dalla_cache: int = 0
    illeggibili: int = 0
    segnate_illeggibili: int = 0
    restano: int = 0
    non_guardate: int = 0






    senza_titolare: int = 0

    lotti: int = 0
    per_strada: dict = field(default_factory=dict)
    per_fonte: dict = field(default_factory=dict)

    def strada(self, fonte: str, strada: str) -> None:
        self.per_strada[strada] = self.per_strada.get(strada, 0) + 1
        v = self.per_fonte.setdefault(fonte, {})
        v[strada] = v.get(strada, 0) + 1


def _sotto_il_pavimento(conv: Conversazione, pavimento: dict | None) -> bool:
    if not pavimento:
        return False
    soglia = pavimento.get(conv.fonte)
    return bool(soglia) and bool(conv.data) and conv.data < soglia


@contextlib.contextmanager
def lucchetto():
    cartella = TS.percorso(TS.CARTELLA)
    cartella.mkdir(parents=True, exist_ok=True)
    with open(cartella / LUCCHETTO, "a+") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _esecutore():
    import xs_abbonamento

    return xs_abbonamento


def _scrivi_conto(fatti: int, davanti: int, da_riprendere: int) -> None:
    try:
        import conto_lavoro

        conto_lavoro.scrivi(
            conto_lavoro.Conto(
                unita="elemento", fatti=fatti, davanti=davanti, da_riprendere=da_riprendere
            )
        )
    except Exception as e:  # noqa: BLE001
        avviso(f"work count not written ({type(e).__name__})")


def giro(
    *,
    abbonamento: bool = False,
    a_secco: bool = False,
    incrementale: bool = False,
    solo_cache: bool = False,
    massimo: int = MASSIMO_PER_GIRO,
    pavimento: dict | None = None,
    solo: list[str] | None = None,
    tempo_massimo_s: float | None = None,
    json_conto: str | None = None,
    esecutore=None,
    fino_in_fondo: bool = False,
) -> int:
    ""

    avvio = time.monotonic()
    stato, perche = stato_indice()
    if stato != "ok":
        if a_secco:
            log(f"meeting topics (dry run): {perche}")
            if stato in ("manca", "illeggibile"):
                return 0
        else:


            avviso(
                f"meeting topics: {perche}; I am not calling the model, {ASPETTA_INDICE} at the next run"
            )
            return NON_ADESSO
    if a_secco:
        return _giro(
            abbonamento=False,
            a_secco=True,
            incrementale=incrementale,
            solo_cache=True,
            massimo=massimo,
            pavimento=pavimento,
            solo=solo,
            tempo_massimo_s=tempo_massimo_s,
            json_conto=json_conto,
            esecutore=None,
            avvio=avvio,
            fino_in_fondo=fino_in_fondo,
        )
    with lucchetto() as preso:
        if not preso:
            avviso("meeting topics: lock held by another instance, I did not run")
            return NON_ADESSO
        return _giro(
            abbonamento=abbonamento,
            a_secco=False,
            incrementale=incrementale,
            solo_cache=solo_cache or not abbonamento,
            massimo=massimo,
            pavimento=pavimento,
            solo=solo,
            tempo_massimo_s=tempo_massimo_s,
            json_conto=None,
            esecutore=esecutore,
            avvio=avvio,
            fino_in_fondo=fino_in_fondo,
        )


def _giro(
    *,
    abbonamento,
    a_secco,
    incrementale,
    solo_cache,
    massimo,
    pavimento,
    solo,
    tempo_massimo_s,
    json_conto,
    esecutore,
    avvio,
    fino_in_fondo=False,
) -> int:
    conti = Conti()
    convs = conversazioni_dell_indice()
    if solo:
        voluti = set(solo)
        convs = [c for c in convs if c.id in voluti]
        mancano = voluti - {c.id for c in convs}
        for m in sorted(mancano):
            avviso(f"meeting topics: {m} is not in the area index")
    fuori = catture_fuori_dalla_zona()
    seg = leggi_segnalibro()
    voci = seg["conversazioni"]
    massimo = max(1, int(massimo))

    stato = {"cambiati": False, "solo_conta": False}

    def ricorda(conv: Conversazione, firma: str, impronta: str, strada: str, esito: str) -> None:
        voci[conv.id] = {
            "firma": firma,
            "impronta": impronta,
            "versione_prompt": VERSIONE_PROMPT,
            "strada": strada,
            "esito": esito,
            "letto_il": _ora_iso(),


            "soglia_corta": SOGLIA_CORTA,
        }
        if esito == "temi":


            seg[TABELLA_DA_RIFARE] = True

    def da_leggere():
        ""

        for conv in convs:
            conti.conversazioni += 1
            if not conv.catture or all(c in fuori for c in conv.catture):
                conti.senza_testo += 1
                continue
            firma = conv.firma(fuori)
            v = voci.get(conv.id) or {}
            esiste = TS.percorso_file(conv.id).exists()
            stessa_versione = v.get("versione_prompt") == VERSIONE_PROMPT
            if (
                incrementale
                and v.get("firma") == firma
                and stessa_versione
                and not corta_di_un_altra_soglia(v)
                and (esiste or v.get("esito") in ("illeggibile", "senza_testo"))
            ):
                conti.invariate += 1
                continue
            if not esiste and _sotto_il_pavimento(conv, pavimento):
                conti.fuori_pavimento += 1
                continue
            if stato["solo_conta"]:

                conti.non_guardate += 1
                continue
            lav = prepara(conv, fuori)
            if lav is None:
                conti.senza_testo += 1
                if not a_secco:
                    ricorda(conv, firma, "", "", "senza_testo")
                continue
            if (
                stessa_versione
                and v.get("impronta") == lav.impronta


                and v.get("strada") == lav.strada
                and (esiste or v.get("esito") == "illeggibile")
            ):

                conti.rifirmate += 1
                if not a_secco:

                    if esiste and lav.battute:
                        aggiorna_le_voci(lav)
                    ricorda(conv, firma, lav.impronta, lav.strada, v.get("esito") or "temi")
                continue
            if not lav.con_te:




                conti.senza_titolare += 1
            conti.strada(conv.fonte, lav.strada)
            if lav.strada == "corta":
                if not a_secco:
                    vecchio = TS.leggi_file(conv.id)
                    d = file_dei_temi(lav, tema_corto(lav), [], "", vecchio)
                    TS.scrivi_file(d)
                    ricorda(conv, firma, lav.impronta, "corta", "temi")
                    stato["cambiati"] = True
                conti.corte_scritte += 1
                continue
            lav.firma = firma
            yield lav

    if not a_secco and not abbonamento:
        log("without --abbonamento the model is not called: --abbonamento for the real run")
    coda = da_leggere()
    finita = False
    uscita, fermo_riga, esiti = 0, "", []
    secco = {"conversazioni": 0, "richieste": 0, "caratteri": 0, "per_fonte": {}}
    while True:
        if tempo_massimo_s and conti.lotti and time.monotonic() - avvio >= float(tempo_massimo_s):




            uscita = NON_ADESSO
            fermo_riga = (
                f"meeting topics: maximum run time passed, the rest of the backlog at the next run "
                f"({_esecutore().MARCA_TEMPO})"
            )
            break
        lotto = list(itertools.islice(coda, massimo))
        finita = len(lotto) < massimo
        if lotto:
            conti.lotti += 1
            if a_secco:
                _somma_a_secco(secco, lotto)
            else:
                u, riga, es = _chiamate(
                    lotto,
                    conti,
                    ricorda,
                    solo_cache=solo_cache,
                    tempo_massimo_s=tempo_massimo_s,
                    esecutore=esecutore,
                    avvio=avvio,
                )
                esiti.extend(es)




                scrivi_segnalibro(seg)
                if conti.scritte:
                    stato["cambiati"] = True
                if u:
                    uscita, fermo_riga = u, riga
        if finita or uscita or not fino_in_fondo:
            break
        del lotto
    if not finita:

        stato["solo_conta"] = True
        for _ in coda:
            pass
    conti.restano += conti.non_guardate
    if a_secco:
        return _a_secco(conti, secco, pavimento, json_conto, massimo, fino_in_fondo)

    scrivi_segnalibro(seg)
    tabella = TS.percorso(TS.TABELLA)
    if stato["cambiati"] or seg.get(TABELLA_DA_RIFARE) or not tabella.exists():
        _p, righe = TS.appiattisci()
        log(f"topics table redone: {righe} topics")
        seg[TABELLA_DA_RIFARE] = False
        scrivi_segnalibro(seg)
    if esiti:
        with contextlib.suppress(Exception):
            _esecutore().scrivi_misure(STADIO, esiti, avvio=avvio)
    fatti = conti.scritte + conti.corte_scritte
    _scrivi_conto(fatti, conti.conversazioni, conti.restano)
    log(_riga_finale(conti))
    if fermo_riga:
        avviso(fermo_riga)
    return uscita


def corta_di_un_altra_soglia(v: dict) -> bool:
    ""

    return v.get("strada") == "corta" and v.get("soglia_corta") != SOGLIA_CORTA


def _riga_finale(c: Conti) -> str:
    strade = ", ".join(f"{k} {v}" for k, v in sorted(c.per_strada.items())) or "nessuna"
    return (
        f"meeting topics: {c.conversazioni} conversations; {c.invariate} unchanged, {c.rifirmate} with the same "
        f"text, {c.senza_testo} without text, {c.fuori_pavimento} below the floor, "
        f"{c.senza_titolare} read without the owner; paths {strade}; "
        f"{c.corte_scritte} short ones written, {c.scritte} read by the model ({c.dalla_cache} from the cache), "
        f"{c.illeggibili} unreadable answers, {c.segnate_illeggibili} marked unreadable; "
        f"{c.lotti} batches; {c.restano} left for the next run"
    )


def _somma_a_secco(secco: dict, lotto: list[Lavoro]) -> None:
    ""
    for lav in lotto:
        n = len(lav.parti()) + (1 if lav.strada == "finestre" else 0)
        secco["conversazioni"] += 1
        secco["richieste"] += n
        secco["caratteri"] += lav.caratteri
        v = secco["per_fonte"].setdefault(lav.conv.fonte, {"richieste": 0, "caratteri_ingresso": 0})
        v["richieste"] += n
        v["caratteri_ingresso"] += lav.caratteri


def _a_secco(
    conti: Conti, secco: dict, pavimento, json_conto, massimo: int, fino_in_fondo: bool
) -> int:
    per_fonte = secco["per_fonte"]
    log(_riga_finale(conti).replace("meeting topics:", "meeting topics (dry run):"))
    log(
        f"  da leggere col modello in questo giro: {secco['conversazioni']} conversazioni, {secco['richieste']} "
        f"richieste (ricuciture comprese), {secco['caratteri']} caratteri"
    )
    log(
        f"  in batches of {massimo}: {conti.lotti} batches"
        + (
            " in this run, all the way through"
            if fino_in_fondo
            else f" in this run, {conti.non_guardate} conversations are left to the next runs without opening the text"
        )
    )
    for fonte, strade in sorted(conti.per_fonte.items()):
        s = ", ".join(f"{k} {v}" for k, v in sorted(strade.items()))
        r = per_fonte.get(fonte) or {}
        log(
            f"  {fonte}: {s}; richieste {r.get('richieste', 0)}, caratteri {r.get('caratteri_ingresso', 0)}"
        )
    if json_conto:
        import xs_pavimento

        fonti = []
        for f in FONTI:
            r = per_fonte.get(f) or {}
            strade = conti.per_fonte.get(f) or {}
            fonti.append(
                {
                    "fonte": f,
                    "documenti": sum(strade.values()),
                    "da_leggere": sum(v for k, v in strade.items() if k != "corta"),
                    "letti": strade.get("corta", 0),
                    "richieste": r.get("richieste", 0),
                    "caratteri_ingresso": r.get("caratteri_ingresso", 0),
                }
            )
        xs_pavimento.scrivi_conto(json_conto, stadio=STADIO, pavimento=pavimento or {}, fonti=fonti)
    return 0


def _chiamate(da_chiamare, conti, ricorda, *, solo_cache, tempo_massimo_s, esecutore, avvio):
    ""

    per_cid: dict[str, tuple[Lavoro, str]] = {}
    risposte: dict[str, dict[str, dict]] = {}
    richieste: list[Richiesta] = []
    for lav in da_chiamare:
        for parte in lav.parti():
            c = leggi_risposta_in_cache(lav.conv.id, lav.impronta, parte)
            if c is not None:
                risposte.setdefault(lav.conv.id, {})[parte] = c
                continue
            r = richiesta_di(lav, parte)
            per_cid[r.custom_id] = (lav, parte)
            richieste.append(r)

    def chiudi(lav: Lavoro, modello: str = "") -> None:
        ""
        ris = risposte.get(lav.conv.id) or {}
        if lav.strada == "finestre":
            if any(p not in ris for p in lav.parti()) or "ricucitura" not in ris:
                return
            per_finestra = [
                []
                if e_illeggibile(ris[p])
                else list((ris[p].get("risposta") or {}).get("temi") or [])
                for p in lav.parti()
            ]
            gruppi = (
                None
                if e_illeggibile(ris["ricucitura"])
                else (ris["ricucitura"].get("risposta") or {}).get("gruppi")
            )
            if all(e_illeggibile(ris[p]) for p in lav.parti()):
                _segnata(lav)
                return
            if not any(per_finestra):


                avviso(f"meeting topics: no topic in any window ({lav.conv.fonte})")
                conti.segnate_illeggibili += 1
                _segnata(lav)
                return
            temi = unisci_finestre(per_finestra, gruppi)
            fuori_tema = []
            for p in lav.parti():
                fuori_tema.extend((ris[p].get("risposta") or {}).get("fuori_tema") or [])
            modello = modello or str(
                (ris["ricucitura"].get("_risposta") or {}).get("modello") or ""
            )
        else:
            parte = lav.parti()[0]
            if parte not in ris:
                return
            if e_illeggibile(ris[parte]):
                _segnata(lav)
                return
            dato = ris[parte].get("risposta") or {}
            temi = list(dato.get("temi") or [])
            fuori_tema = list(dato.get("fuori_tema") or [])
            modello = modello or str((ris[parte].get("_risposta") or {}).get("modello") or "")
        vecchio = TS.leggi_file(lav.conv.id)
        d = file_dei_temi(lav, temi, fuori_tema, modello, vecchio)
        TS.scrivi_file(d)
        ricorda(lav.conv, lav.firma, lav.impronta, lav.strada, "temi")
        conti.scritte += 1

    def _segnata(lav: Lavoro) -> None:

        ricorda(lav.conv, lav.firma, lav.impronta, lav.strada, "illeggibile")


    def ricucitura_che_manca(lav: Lavoro) -> Richiesta | None:
        ris = risposte.get(lav.conv.id) or {}
        if lav.strada != "finestre" or "ricucitura" in ris:
            return None
        if any(p not in ris for p in lav.parti()):
            return None
        c = leggi_risposta_in_cache(lav.conv.id, lav.impronta, "ricucitura")
        if c is not None:
            ris["ricucitura"] = c
            return None
        per_finestra = [
            [] if e_illeggibile(ris[p]) else list((ris[p].get("risposta") or {}).get("temi") or [])
            for p in lav.parti()
        ]
        if sum(len(x) for x in per_finestra) == 0:

            ris["ricucitura"] = {"risposta": {"gruppi": []}, "_risposta": {"via": "nessuna"}}
            return None
        return richiesta_ricucitura(lav, per_finestra)

    in_attesa = {lav.conv.id for lav in da_chiamare}
    for lav in da_chiamare:
        if not any(cid for cid, (l2, _p) in per_cid.items() if l2 is lav):
            if ricucitura_che_manca(lav) is None and lav.conv.id in in_attesa:
                n_prima = conti.scritte
                chiudi(lav)
                if conti.scritte > n_prima:
                    conti.dalla_cache += 1
                    in_attesa.discard(lav.conv.id)

    if solo_cache:
        conti.restano += len(in_attesa)
        return 0, "", []

    ex = esecutore if esecutore is not None else _esecutore()
    chiave_ill = getattr(ex, "CHIAVE_ILLEGGIBILE", "_illeggibile")
    tentativi = ex.Tentativi(percorso_risposte(), STADIO) if hasattr(ex, "Tentativi") else None
    esiti: list = []
    fermo = {"uscita": 0, "riga": ""}
    mappa_unioni: dict[str, Lavoro] = {}

    def gruppo(cid: str) -> str:
        lav = (per_cid.get(cid) or (mappa_unioni.get(cid), ""))[0]
        return lav.conv.fonte if lav is not None else "?"

    def leggi(lav: Lavoro, parte: str, risposta) -> dict | None:
        testo = getattr(risposta, "testo", "") or ""
        if parte == "ricucitura":
            d = json_della_risposta(testo)
            if d is None or not isinstance(d.get("gruppi"), list):
                return None
            return {"gruppi": d["gruppi"]}
        letto = temi_della_risposta(
            testo,
            unita=lav.unita,
            limite=_limite(lav.battute, lav.unita),
            con_intervalli=lav.strada != "riassunto",





            vuota_rotta=parte == "riassunto"
            or (parte == "intera" and lav.caratteri >= SOGLIA_VUOTA_ROTTA),
        )
        if letto is None:
            return None
        return {"temi": letto[0], "fuori_tema": letto[1]}

    def scrivi(cid: str, risposta) -> bool:
        lav, parte = per_cid.get(cid) or (mappa_unioni.get(cid), "ricucitura")
        if lav is None:
            return False
        dato = leggi(lav, parte, risposta)
        if dato is None:
            conti.illeggibili += 1
            avviso(
                f"meeting topics: unreadable answer ({lav.conv.fonte}, part {parte}), retrying"
            )
            return False
        provenienza = risposta.per_il_file() if hasattr(risposta, "per_il_file") else {}
        c = {"risposta": dato, "_risposta": provenienza}
        scrivi_risposta_in_cache(lav.conv.id, lav.impronta, parte, c)
        risposte.setdefault(lav.conv.id, {})[parte] = c
        if lav.strada != "finestre" or parte == "ricucitura":
            chiudi(lav, str(getattr(risposta, "modello", "") or ""))
            in_attesa.discard(lav.conv.id)
        return True

    def segna(cid: str, blocco: dict) -> bool:
        lav, parte = per_cid.get(cid) or (mappa_unioni.get(cid), "ricucitura")
        if lav is None:
            return False
        c = {chiave_ill: blocco}
        scrivi_risposta_in_cache(lav.conv.id, lav.impronta, parte, c)
        risposte.setdefault(lav.conv.id, {})[parte] = c
        conti.segnate_illeggibili += 1
        if lav.strada != "finestre" or parte == "ricucitura":
            chiudi(lav)
            in_attesa.discard(lav.conv.id)
        return True

    def chiave_tentativi(cid: str) -> str:
        lav, parte = per_cid.get(cid) or (mappa_unioni.get(cid), "ricucitura")
        return f"{TS.nome_file(lav.conv.id)[:-5]}/{lav.impronta[:16]}-v{VERSIONE_PROMPT}-{parte}"

    def esegui(lista) -> bool:
        extra = {"inizio": avvio, "gruppo": gruppo}
        if tempo_massimo_s:
            extra["tempo_massimo_s"] = float(tempo_massimo_s)
        if tentativi is not None:
            extra.update(
                tentativi=tentativi, chiave_tentativi=chiave_tentativi, segna_illeggibile=segna
            )
        try:
            esito = ex.esegui(
                lista, scrivi, stadio=STADIO, modello=ex.MODELLO, paralleli=ex.PARALLELI, **extra
            )
        except ex.NonSiParte as e:
            if getattr(e, "esito", None) is not None:
                esiti.append(e.esito)
            fermo["uscita"], fermo["riga"] = 2, f"the subscription executor does not start: {e}"
            return False
        esiti.append(esito)
        log(esito.riassunto())
        if esito.fermato:
            fermo["uscita"], fermo["riga"] = (esito.uscita or NON_ADESSO), esito.riga_di_fermo()
            return False
        return True

    avanti = True
    if richieste:
        avanti = esegui(richieste)
    if avanti:
        unioni = []
        for lav in da_chiamare:
            r = ricucitura_che_manca(lav)
            if r is not None:
                mappa_unioni[r.custom_id] = lav
                unioni.append(r)
            elif lav.strada == "finestre" and lav.conv.id in in_attesa:
                chiudi(lav)
                in_attesa.discard(lav.conv.id)
        if unioni:
            esegui(unioni)
    conti.restano += len(in_attesa)
    return fermo["uscita"], fermo["riga"], esiti


def e_illeggibile(d: dict) -> bool:  # noqa: N802
    ""
    return isinstance(d, dict) and "_illeggibile" in d





def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="xs-l3-temi-riunioni.py",
        description="Splits the conversations of the Audio area into topics, on the subscriptions.",
    )
    ap.add_argument(
        "--abbonamento", action="store_true", help="calls the model on the subscriptions"
    )
    ap.add_argument(
        "--incremental",
        action="store_true",
        help="skips, without reopening the text, the conversations with the same signature in the index",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="counts by source and by path, no calls and no writes",
    )
    ap.add_argument(
        "--solo-dalla-cache",
        action="store_true",
        help="writes the files from the answers already received, without calls",
    )
    ap.add_argument(
        "--conversazione",
        action="append",
        default=[],
        metavar="c:…",
        help="only this conversation (repeatable), for real-world tests",
    )
    ap.add_argument(
        "--massimo",
        type=int,
        default=MASSIMO_PER_GIRO,
        help=f"conversations with calls per batch (default {MASSIMO_PER_GIRO}), from the most recent",
    )
    ap.add_argument(
        "--tempo-massimo",
        type=float,
        default=None,
        help="after these seconds it launches no new calls and stops cleanly (75), the next run resumes",
    )
    ap.add_argument(
        "--fino-in-fondo",
        action="store_true",
        help="one batch after another until the backlog runs out or the subscription is missing (the chain passes it); "
        "a dry run counts the whole backlog",
    )
    import xs_pavimento

    xs_pavimento.aggiungi_opzioni(ap)
    a = ap.parse_args(argv)
    xs_pavimento.controlla_json(a, ap)
    try:
        pavimento = xs_pavimento.pavimento_da_argomenti(a, FONTI)
    except ValueError as e:
        ap.error(str(e))
    return giro(
        abbonamento=a.abbonamento,
        a_secco=a.dry_run,
        incrementale=a.incremental,
        solo_cache=a.solo_dalla_cache,
        massimo=a.massimo,
        pavimento=pavimento,
        solo=a.conversazione or None,
        tempo_massimo_s=a.tempo_massimo,
        json_conto=a.json,
        fino_in_fondo=a.fino_in_fondo,
    )


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Plaud check batch: pick voices for you to confirm (--new) and record your answer to one of them (--answer N TEXT)."""


































from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import sys
import unicodedata
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools import dati_propri  # noqa: E402
from tools import titolare as _titolare  # noqa: E402
from tools.plaud import pl_conferme as C  # noqa: E402
from tools.plaud.regole.nomi import DIMINUTIVI, PROV_PLAUD_O_TITOLARE, norm  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

DATA = Path(
    os.environ.get("SBK_DATA")
    or os.environ.get("SBK_DATA_ROOT")
    or Path.home() / ".sbk-data"
).expanduser()
RAW = DATA / "plaud" / "raw"
QUADRO = DATA / "plaud" / "quadro"
LOTTO = QUADRO / "lotto-verifiche.json"
CONFERME = QUADRO / "conferme-owner.jsonl"
PROPOSTE = QUADRO / "proposte.json"

OWNER = dati_propri.carica("sb_plaud", "OWNER", "") or F("il proprietario", "the owner")


_NOME_TITOLARE = (dati_propri.carica("sb_plaud", "NOME_OWNER", "").split() or ["the owner"])[0]

MINUTI_MAX_REGISTRAZIONE = 180
MINUTI_MIN_VOCE = 0.5
SLOT_OK = re.compile(r"^Speaker \d+$")


BLOCCHI = [
    ("tua voce", 20, "Is this your voice?"),
    ("seconda voce", 4, "Is this also your voice? You are already on another voice in the recording"),
    ("altre persone", 20, "Who is speaking? Pick 1, 2 or 3, or type the name"),
    ("etichetta Plaud", 6, "Plaud says it is this person. Is that right?"),
]



ALIAS = dati_propri.carica("pl_lotto", "ALIAS", {})




SOPRANNOMI = dati_propri.carica("pl_lotto", "SOPRANNOMI", {})

_SI = r"(?:s[iì]|ok|okay|giusto|esatto|corretto|certo|confermo)"
_NO = r"(?:no|nono)"
_SEP = r"[\s,;]+"
_PRIMA = rf"(?:(?:{_SI}|{_NO}){_SEP})*(?:ma{_SEP})?"
SI = re.compile(
    rf"{_SI}(?:{_SEP}(?:{_SI}|è lui|è lei|proprio lui|proprio lei))*|è lui|è lei|è proprio lui|è proprio lei"
)
SONO_IO = re.compile(rf"(?P<pre>(?:(?:{_SI}|{_NO}){_SEP})*)(?:ma{_SEP})?sono io")
NON_SONO_IO = re.compile(rf"{_PRIMA}non (?:sono io|ero io)")
NON_SO = re.compile(
    r"(?:non so|non lo so|boh|forse|non ricordo|non mi ricordo|non saprei)(?: (?:chi è|chi sia|di chi è))?"
)
NON_CERA = re.compile(
    rf"(?:{_NO}{_SEP})?(?:(?P<chi>[^,;]+?)\s+)?non (?:c'era|era presente|era l[iì])(?: proprio)?"
)
MISTA = re.compile(
    rf"(?:{_NO}{_SEP})?(?:(?:è|sono|ci sono|parlano)\s+)?(?:una\s+)?"
    r"(?:voce mista|mista|misto|pi[uù]'? persone|pi[uù]'? voci|due persone|tre persone|due voci|in due|in tre)"
)
NON_PERSONA = re.compile(
    rf"(?P<pre>(?:(?:{_SI}|{_NO}){_SEP})*)(?P<ma>ma{_SEP})?(?:(?:è|sono)\s+)?(?:solo\s+)?(?P<cosa>[^,;]+)"
)
SCELTA = re.compile(r"(?:la |il |scelta )?([1-9])[)°]?")
NO = re.compile(rf"{_NO}(?:{_SEP}non è(?: lui| lei)?)?|non è lui|non è lei")
NON_E = re.compile(rf"(?:{_NO}{_SEP})?non è (?P<x>[^,;]+)")
E_X = re.compile(rf"(?P<pre>(?:(?:{_SI}|{_NO}){_SEP})*)(?P<ma>ma{_SEP})?è (?P<x>[^,;]+)")
SI_X = re.compile(rf"{_SI}{_SEP}(?P<x>[^,;]+)")



PROVA = {
    "fisso": "is the name the voice already has",
    "R1:calendario-titolo": "their name is in the event title",
    "R1:calendario": "was invited to the event at that time",
    "R1:email-invito": "email invite at that time",
    "R1:gemello": "the call also recorded by Tactiq, Attio or Meet places them on this voice",
    "R1:slack": "Slack messages shortly before",
    "R1:titolo": "the name is in the recording title",
    "R1:wa-chiamata": "WhatsApp call at the same time",
    "R1:wa-messaggi": "WhatsApp messages shortly before or after",
    "R2:vocativo": "is called by name",
    "R2:presentazione": "introduces themselves by name",
    "R2:owner_testo": "your phrases, or someone calls you by name",
    "R2:ruolo_owner": "asks more questions and talks more",
    "R2:file_spezzati": "same conversation split into two files",
    "R3:quota": "talks as much as this person usually does",
    "R3:tema": "their topics are being discussed",
    "R3:rete": "you heard them in the previous 14 days",
    "R3:copresenza": "often appears with the people in this recording",
    "R3:stesso-giorno": "is in another recording from the same day",
    "R3:luogo": "you were in the same city",
    "R3:titolo": "title almost identical to another recording with them",
}


def prova(spinta: dict) -> str:
    g = spinta.get("gruppo") or ""
    return PROVA.get(g if g == "fisso" else g.rsplit(":", 1)[0], "")


def bello(nome: str | None) -> str:
    return " ".join(p.capitalize() for p in (nome or "").split())


def mappa_json() -> dict[str, Path]:
    out = {}
    for t in RAW.glob("*.txt"):
        m = re.search(r"# ID:\s*(\S+)", t.open(errors="ignore").read(400))
        if m and t.with_suffix(".json").exists():
            out[m.group(1)] = t.with_suffix(".json")
    return out


def prima_frase(segs: list[dict], slot: str) -> tuple[str, str]:
    ""
    primo = None
    for s in segs:
        if (s.get("original_speaker") or s.get("speaker")) != slot:
            continue
        testo = (s.get("content") or "").strip()
        if primo is None:
            primo = s
        if len(testo.split()) >= 8:
            primo = s
            break
    if not primo:
        return "", ""
    ms = int(primo.get("start_time") or 0)
    return f"{ms // 60000}:{(ms // 1000) % 60:02d}", (primo.get("content") or "").strip()[:220]


def _scrivi(p: Path, doc: dict) -> None:
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    tmp.replace(p)


def _gia_confermate() -> set[tuple[str, str]]:
    ""
    return set(C.stato(p=CONFERME)["voci"])


def _fascia(f: float, lo: float, hi: float) -> bool:
    return lo <= f < hi


def scegli(
    proposte: list[dict], regs: dict[str, dict], gia: set, quante: int, seme: str
) -> list[tuple[str, dict]]:
    ""
    rnd = random.Random(seme)
    scala = quante / 50

    def ok(v: dict) -> bool:
        r = regs.get(v["file_id"])
        return (
            r is not None
            and (r.get("durata_min") or 0) < MINUTI_MAX_REGISTRAZIONE
            and len(r.get("voci") or []) >= 2
            and SLOT_OK.match(v["slot"] or "") is not None
            and (v.get("minuti") or 0) >= MINUTI_MIN_VOCE
            and (v["file_id"], v["slot"]) not in gia
            and not v.get("confermato_da_owner")
        )

    vv = [v for v in proposte if ok(v) and (v.get("proposta") or {}).get("nome")]
    senza = [v for v in vv if v["classe"] in ("generico", "non-nome")]
    owner_su: dict[str, int] = {}
    for v in proposte:
        if (v.get("proposta") or {}).get("nome") == OWNER or v["classe"] == "owner":
            owner_su[v["file_id"]] = owner_su.get(v["file_id"], 0) + 1

    presi: list[tuple[str, dict]] = []
    visti: set[tuple[str, str]] = set()

    def metti(blocco: str, lista: list[dict], n: int) -> None:
        lista = [v for v in lista if (v["file_id"], v["slot"]) not in visti]
        rnd.shuffle(lista)
        for v in lista[: max(0, round(n))]:
            visti.add((v["file_id"], v["slot"]))
            presi.append((blocco, v))

    f = lambda v: v["proposta"]["fiducia"]  # noqa: E731
    owner = [v for v in senza if v["proposta"]["nome"] == OWNER]
    owner_unico = [v for v in owner if owner_su.get(v["file_id"], 0) <= 1]

    auto_owner = [v for v in owner_unico if v["lane"] == "AUTO"]
    metti("tua voce", auto_owner, min(len(auto_owner), 11 * scala))
    resto = 20 * scala - len(presi)
    for lo, hi in ((0.9, 1.01), (0.8, 0.9), (0.5, 0.8)):
        metti(
            "tua voce",
            [v for v in owner_unico if v["lane"] != "AUTO" and _fascia(f(v), lo, hi)],
            resto / 3,
        )

    metti("seconda voce", [v for v in owner if owner_su.get(v["file_id"], 0) >= 2], 4 * scala)


    altri = [v for v in vv if v["proposta"]["nome"] != OWNER and not v.get("non_persona")]
    n0 = len(presi)
    metti(
        "altre persone",
        [v for v in altri if v["lane"] == "AUTO" and v.get("concorda_con_etichetta") is not True],
        5 * scala,
    )
    altri_senza = [v for v in altri if v["classe"] in ("generico", "non-nome")]
    resto = 20 * scala - (len(presi) - n0)
    for lo, hi, peso in ((0.7, 1.01, 0.47), (0.5, 0.7, 0.33), (0.0, 0.5, 0.2)):
        metti(
            "altre persone",
            [v for v in altri_senza if v["lane"] != "AUTO" and _fascia(f(v), lo, hi)],
            resto * peso,
        )

    metti(
        "etichetta Plaud",
        [
            v
            for v in vv
            if v["classe"] == "nome"
            and v.get("provenienza") == PROV_PLAUD_O_TITOLARE
            and (v.get("minuti") or 0) >= 1
        ],
        6 * scala,
    )
    while (
        len(presi) > quante
    ):
        i = max(i for i, (b, _) in enumerate(presi) if b == "tua voce")
        presi.pop(i)
    return presi


def nuovo(quante: int) -> None:
    q = json.loads((QUADRO / "quadro.json").read_text())
    regs = {r["id"]: r for r in q["registrazioni"]}
    doc = json.loads(PROPOSTE.read_text())
    if LOTTO.exists():
        vecchio = json.loads(LOTTO.read_text())
        LOTTO.with_name(
            f"lotto-verifiche-{(vecchio.get('creato') or 'vecchio')[:10]}-{len(vecchio.get('voci', []))}.json"
        ).write_text(LOTTO.read_text())
    oggi = dt.date.today().isoformat()
    presi = scegli(doc["voci"], regs, _gia_confermate(), quante, oggi)
    id2 = mappa_json()
    domande = {b: d for b, _, d in BLOCCHI}
    ordine = {b: i for i, (b, _, _) in enumerate(BLOCCHI)}
    presi.sort(key=lambda x: (ordine[x[0]], -x[1]["proposta"]["fiducia"]))
    voci = []
    for blocco, v in presi:
        r = regs[v["file_id"]]
        minuto, frase = ("", "")
        if v["file_id"] in id2:
            minuto, frase = prima_frase(json.loads(id2[v["file_id"]].read_text()), v["slot"])
        p = v["proposta"]
        nome = v["etichetta"] if blocco == "etichetta Plaud" else p["nome"]
        scelte = []
        if blocco == "altre persone":
            scelte = [bello(x["nome"]) for x in p.get("primi") or [] if x["nome"] != OWNER][:3]
            if bello(p["nome"]) not in scelte:
                scelte = [bello(p["nome"])] + scelte[:2]
        prove = list(dict.fromkeys(x for x in (prova(sp) for sp in p.get("spinte") or []) if x))[:2]
        voci.append(
            {
                "n": len(voci) + 1,
                "blocco": blocco,
                "domanda": domande[blocco],
                "file_id": v["file_id"],
                "slot": v["slot"],
                "nome_proposto": bello(nome),
                "nome_proposto_norm": p["nome"] if blocco != "etichetta Plaud" else nome,
                "scelte": scelte,
                "fiducia": p["fiducia"],
                "corsia": v["lane"],
                "etichetta_attuale": v.get("etichetta") or "",
                "perche_scelta": f"{blocco}, lane {v['lane'].lower()}, confidence {round(100 * p['fiducia'])}%",
                "prove": [x for x in prove if x],
                "titolo": r["titolo"],
                "inizio": r.get("inizio") or r.get("data"),
                "durata_min": r["durata_min"],
                "minuti_voce": v["minuti"],
                "minuto": minuto,
                "frase": frase,
                "contesto": r.get("contesto") or {},
                "link": f"https://web.plaud.ai/file/{v['file_id']}",
                "risposta": None,
            }
        )
    _scrivi(
        LOTTO,
        {
            "creato": dt.datetime.now().isoformat(timespec="minutes"),
            "da": "judgment proposals",
            "voci": voci,
        },
    )
    from collections import Counter

    print(f"batch of {len(voci)} items in {LOTTO}", dict(Counter(x["blocco"] for x in voci)))





def nomi_noti() -> dict:
    ""

    noti = {}
    for v in C.stato(p=CONFERME)["voci"].values():
        for n in [v["nome"], *v["non_e"]]:
            if n and not C.non_persona(n):
                noti.setdefault(norm(n), n)
    omonimi = set()
    q = QUADRO / "quadro.json"
    if q.exists():
        for r in json.loads(q.read_text()).get("registrazioni") or []:
            for v in r.get("voci") or []:
                n = norm(v.get("etichetta"))
                if v.get("classe") == "nome" and len(n.split()) >= 2:
                    omonimi.add(n)
    return {"noti": noti, "omonimi": omonimi}


def _pezzi(n: str) -> list[str]:
    return [DIMINUTIVI.get(t, t) for t in norm(n).split()]


def _chiama(t: list[str], nome: str) -> bool:
    ""

    if len(t) == 1:
        p = norm(nome).split()
        return bool(p) and t[0] in (p[0], p[-1])
    p = _pezzi(nome)
    return sorted(p) == sorted(t) or (len(t) < len(p) and t in (p[: len(t)], p[-len(t) :]))


def riconosci(x: str, v: dict, nomi: dict | None = None) -> str | None:
    ""

    n = re.sub(r"^(?:il|la|l')\s+", "", norm(x))
    if not n or C.non_persona(n):
        return None
    if n in ALIAS:
        return ALIAS[n]
    nomi = nomi or {}
    mostrati = {norm(m): m for m in (_proposto(v), *(v.get("scelte") or [])) if m}
    altri = {norm(m): bello(m) for m in v.get("candidati") or [] if norm(m)}
    altri |= nomi.get("noti") or {}
    altri |= {norm(m): m for m in (*ALIAS.values(), *SOPRANNOMI.values())}
    tutti = altri | mostrati
    if n in tutti and len(n.split()) >= 2:
        return tutti[n]

    t = n.split() if len(n.split()) == 1 else _pezzi(n)
    trovati = {m for m in tutti if _chiama(t, m)}
    if n in SOPRANNOMI:
        trovati.add(norm(SOPRANNOMI[n]))
    if len(trovati) != 1:
        return None
    solo = trovati.pop()
    if solo not in mostrati and any(o != solo and _chiama(t, o) for o in nomi.get("omonimi") or ()):
        return None
    return tutti[solo]


def _proposto(v: dict) -> str:
    n = norm(v.get("nome_proposto_norm") or v.get("nome_proposto"))
    if n == OWNER:
        return bello(OWNER)
    return v.get("nome_proposto") or bello(v.get("nome_proposto_norm"))


def _pulita(testo: str) -> str:
    testo = unicodedata.normalize("NFC", testo).replace("’", "'")
    t = re.sub(r"\s+", " ", testo).strip().lower()
    t = re.sub(r"(?<![a-zàèéìòù])(?:e'|é)(?=\s)", "è", t)
    return t.strip(" .!?…,;")


def interpreta(v: dict, testo: str, nomi: dict | None = None) -> dict | None:
    ""

    t = _pulita(testo)
    proposto = _proposto(v)
    e_owner = norm(proposto) == OWNER
    if not t:
        return None
    if NON_SO.fullmatch(t):
        return {"non_so": True}
    if "?" in testo:
        return None
    if MISTA.fullmatch(t):
        return {"voce_mista": True}
    if NON_SONO_IO.fullmatch(t):
        return {"non_e": bello(OWNER)}
    if m := SONO_IO.fullmatch(t):
        si, no = re.search(_SI, m["pre"]), re.search(rf"\b{_NO}\b", m["pre"])
        if (si and proposto and not e_owner) or (no and e_owner):
            return None
        return _nome(bello(OWNER), proposto)
    if m := NON_CERA.fullmatch(t):
        chi = (m["chi"] or "").strip()
        chi = proposto if chi in ("", "lui", "lei") else riconosci(chi, v, nomi)
        return {"non_e": chi, "non_c_era": chi} if chi and not C.non_persona(chi) else None
    if m := SCELTA.fullmatch(t):
        i = int(m[1]) - 1
        return _proposta_giusta(v["scelte"][i]) if i < len(v.get("scelte") or []) else None
    if (m := NON_PERSONA.fullmatch(t)) and (cosa := C.non_persona(m["cosa"])):
        si, no = re.search(_SI, m["pre"]), re.search(rf"\b{_NO}\b", m["pre"])
        uguale = C.non_persona(proposto) == cosa
        if (uguale and no) or (not uguale and si and not m["ma"] and proposto):
            return None
        return {"non_persona": cosa, **({"fondo": True} if cosa == "rumore" else {})}
    if SI.fullmatch(t):
        return _proposta_giusta(proposto)
    if NO.fullmatch(t):
        return {"non_e": proposto} if proposto else None
    if m := NON_E.fullmatch(t):
        x = riconosci(m["x"], v, nomi)
        return {"non_e": x} if x else None
    if m := E_X.fullmatch(t):
        x = riconosci(m["x"], v, nomi)
        if not x:
            return None
        si, no = re.search(_SI, m["pre"]), re.search(rf"\b{_NO}\b", m["pre"])
        uguale = norm(x) == norm(proposto)
        if uguale and (no or m["ma"]):
            return None
        if not uguale and si and not m["ma"] and proposto:
            return None
        return _nome(x, proposto)
    if m := SI_X.fullmatch(t):
        x = riconosci(m["x"], v, nomi)
        return _nome(x, proposto) if x and norm(x) == norm(proposto) else None
    if x := riconosci(t, v, nomi):
        return _nome(x, proposto)
    return None


def _proposta_giusta(proposto: str) -> dict | None:
    ""
    if not proposto:
        return None
    cosa = C.non_persona(proposto)
    if cosa:
        return {"non_persona": cosa, **({"fondo": True} if cosa == "rumore" else {})}
    return {"nome": proposto}


def _nome(x: str, proposto: str) -> dict:
    if not proposto or norm(x) == norm(proposto):
        return {"nome": x}
    return {"non_e": proposto, "nome": x}


def risposta(n: int, testo: str) -> dict | None:
    lotto = json.loads(LOTTO.read_text())
    v = next(x for x in lotto["voci"] if x["n"] == n)
    da = f"lotto-{lotto['creato'][:10]}-voce-{n}"
    conf = interpreta(v, testo, nomi_noti())
    if conf is None:
        libera = C.aggiungi_libera(testo, via="chat", da=da, file_id=v["file_id"], slot=v["slot"], p=CONFERME)
        v["risposta"] = testo.strip()
        _scrivi(LOTTO, lotto)
        print(f"I do not understand “{testo}” for item {n}: kept whole, to be understood ({libera['id']})")
        return None
    [riga] = C.aggiungi(
        [
            {
                "file_id": v["file_id"],
                "slot": v["slot"],
                **conf,
                "via": "chat",
                "da": da,
                "testo": testo,
                "fonte": F(
                    f"{_titolare.T.it.Nome}, lotto di verifiche del {lotto['creato'][:10]}, voce {n} ({v.get('blocco', '')}): «{testo.strip()}»",
                    f"{_titolare.T.en.Nome}, verification batch of {lotto['creato'][:10]}, item {n} ({v.get('blocco', '')}): «{testo.strip()}»",
                ),
            }
        ],
        p=CONFERME,
    )
    v["risposta"] = testo.strip()
    _scrivi(LOTTO, lotto)
    print("recorded", riga)
    return riga





def trova_voce(file_id: str, slot: str) -> tuple[str, str]:
    ""
    q = QUADRO / "quadro.json"
    if not q.exists():
        raise C.RigaNonValida("the quadro is not there, I cannot check that the voice exists")
    regs = [r for r in json.loads(q.read_text())["registrazioni"] if r["id"].startswith(file_id)]
    if len(file_id) < 8 or len(regs) != 1:
        raise C.RigaNonValida(f"{len(regs)} recordings start with «{file_id}», one is needed (at least 8 characters)")
    voci = [v["voce"] for v in regs[0].get("voci") or []]
    if slot not in voci:
        raise C.RigaNonValida(
            F(
                f"{regs[0]['id'][:8]} non ha la voce «{slot}», ha {', '.join(voci) or 'nessuna voce'}",
                f"{regs[0]['id'][:8]} has no voice '{slot}', it has {', '.join(voci) or 'no voices'}",
            )
        )
    return regs[0]["id"], slot


def conferma(file_id: str, slot: str, campi: dict, *, fonte: str, testo: str = "", domanda: str = "", via: str = "chat") -> dict:
    fid, slot = trova_voce(file_id, slot)
    detto = testo or " ".join(re.findall(r"«([^»]+)»", fonte)) or fonte
    [riga] = C.aggiungi(
        [{"file_id": fid, "slot": slot, **campi, "via": via, "da": domanda, "testo": detto, "fonte": fonte}],
        p=CONFERME,
    )
    return riga


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "Plaud check batch: pick voices for you to confirm (--new) and record your answer to one of them (--answer N TEXT).",
        )
    )
    ap.add_argument(
        "--new", dest="nuovo", action="store_true", help="pick a new batch of voices to confirm"
    )
    ap.add_argument(
        "--count",
        dest="quante",
        metavar="N",
        type=int,
        default=50,
        help="how many voices in the batch (default 50)",
    )
    ap.add_argument(
        "--answer",
        dest="risposta",
        nargs=2,
        metavar=("N", "TEXT"),
        help="record your answer to voice N of the batch",
    )
    # Older Italian names, kept as hidden aliases.
    ap.add_argument("--nuovo", dest="nuovo", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--quante", dest="quante", type=int, help=argparse.SUPPRESS)
    ap.add_argument("--risposta", dest="risposta", nargs=2, help=argparse.SUPPRESS)
    ap.add_argument("--conferma", nargs=2, metavar=("FILE_ID", "SLOT"))
    ap.add_argument("--nome")
    ap.add_argument("--non-e", dest="non_e")
    ap.add_argument("--non-cera", dest="non_c_era")
    ap.add_argument("--mista", dest="voce_mista", action="store_true")
    ap.add_argument("--fondo", action="store_true")
    ap.add_argument("--cameriere", action="store_true")
    ap.add_argument("--non-so", dest="non_so", action="store_true")
    ap.add_argument("--nota")
    ap.add_argument(
        "--fonte",
        help=F(
            f"da dove viene, con le parole {_titolare.T.it.di} fra «»",
            "where it comes from, with your words in quotes",
        ),
    )
    ap.add_argument(
        "--testo",
        default="",
        help=F(
            f"le parole {_titolare.T.it.di}, se non sono già in --fonte",
            "your words, if they are not already in --fonte",
        ),
    )
    ap.add_argument("--domanda", default="", help="id of the question or of the free answer")
    ap.add_argument("--via", choices=C.VIE, default="chat")
    ap.add_argument("--ritira", metavar="ID_RIGA")
    a = ap.parse_args(argv)
    if a.nuovo:
        nuovo(a.quante)
    if a.risposta:
        try:
            risposta(int(a.risposta[0]), a.risposta[1])
        except C.RigaNonValida as e:
            print(f"refused, {e}. I did not write anything.", file=sys.stderr)
            return 2
    if a.conferma or a.ritira:
        if not a.fonte:
            ap.error("--fonte is needed, where the answer comes from")
        campi = {k: getattr(a, k) for k in ("nome", "non_e", "non_c_era", "voce_mista", "fondo", "non_so", "nota") if getattr(a, k)}
        if a.cameriere:
            campi["non_persona"] = "cameriere"
        if a.non_c_era and not a.non_e:
            campi["non_e"] = a.non_c_era
        try:
            if a.conferma:
                print("registrata", json.dumps(conferma(*a.conferma, campi, fonte=a.fonte, testo=a.testo, domanda=a.domanda, via=a.via), ensure_ascii=False))
            else:
                print("ritirata", json.dumps(C.ritira(a.ritira, via=a.via, testo=a.testo or a.fonte, da=a.domanda, p=CONFERME), ensure_ascii=False))
        except C.RigaNonValida as e:
            print(f"refused, {e}. I did not write anything.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

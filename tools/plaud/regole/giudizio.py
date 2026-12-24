#!/usr/bin/env python3
"""Plaud speaker judgement: combine the R1-R3 rule signals, learned weights and your confirmations into one calibrated name proposal per voice (writes proposte.json)."""




































from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


_MOTORE = str(_REPO / "tools" / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

from tools import titolare as _titolare  # noqa: E402
from tools.plaud.pl_types import (  # noqa: E402
    Candidate,
    Evidence,
    EvidenceDirection,
    EvidenceSource,
    Lane,
    Provenance,
    SpeakerResolution,
)
from tools.plaud.regole.nomi import (  # noqa: E402
    _NOME_OWNER_BATTESIMO,
    PROV_PLAUD_O_TITOLARE,
    OWNER_CANONICO,
    genere_nome,
    nome_intero,
    norm,
)

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
QUADRO = DATA / "plaud" / "quadro"

# Calibration window (YYYY-MM). By default it is derived from the eval records'
# own months (see finestra_cal) so no date range is baked into the code. Override
# any single bound with SBK_CAL_START / SBK_CAL_TRAIN_END / SBK_CAL_TEST_START /
# SBK_CAL_END.
_CAL_ENV = {
    "start": os.environ.get("SBK_CAL_START"),
    "train_end": os.environ.get("SBK_CAL_TRAIN_END"),
    "test_start": os.environ.get("SBK_CAL_TEST_START"),
    "end": os.environ.get("SBK_CAL_END"),
}
SEGNALI = QUADRO / "segnali"
PESI = QUADRO / "pesi-regole.json"
PROPOSTE = QUADRO / "proposte.json"

SOGLIA_AUTO = 0.95
SOGLIA_CHIEDI = 0.50
FORTE = 1.0
PESO_CONFERMA = 10.0
PENALITA_SECONDA_VOCE = math.log(10)



COSTO_NESSUNO = -math.log(0.01)
INF = 1e6

FISSI_PARTENZA = {"etichetta_attuale": 1.0, "stessa_voce_confermata": 1.0}



ESCLUSIONI_DURE = frozenset({"R1-cal-rifiutato", "R1-cal-owner-rifiutato"})

FAMIGLIE_NON_NUOVE = frozenset({"plaud", "owner", ""})




PROV_INCERTA = "noi_incerta"

RUMORE_R3 = ("R3-10", "R3-14", "R3-07", "R3-V")



CLASSE_GRUPPO = {
    "R1:calendario": "calendario",
    "R1:calendario-titolo": "calendario",
    "R1:email-invito": "calendario",
    "R1:email-rifiuto": "calendario",
    "R1:calendario-rifiuto": "calendario",
    "R1:wa-chiamata": "messaggi",
    "R1:wa-messaggi": "messaggi",
    "R1:wa-durante": "messaggi",
    "R1:slack": "messaggi",
    "R1:gemello": "gemello",
    "R1:titolo": "titolo",
    "R3:tema": "incroci",
    "R3:rete": "incroci",
    "R3:stesso-giorno": "incroci",
    "R3:copresenza": "incroci",
    "R3:luogo": "incroci",
    "R3:titolo": "incroci",
    "R3:finestra": "incroci",
    "R3:quota": "",
    "R3:stessa-voce": "voce",
    "fisso:etichetta_attuale": "plaud",
    "fisso:stessa_voce_confermata": "voce",
}


def classe(colonna: str) -> str:
    ""
    fronte, gruppo = colonna.split(":")[:2]
    if fronte == "R2":
        return "testo"
    return CLASSE_GRUPPO.get(f"{fronte}:{gruppo}", f"{fronte}:{gruppo}")


def fronte_di(regola: str) -> str:
    return regola.split("-")[0] if regola[:2] in ("R1", "R2", "R3", "R4") else "R?"





def carica_segnali(cartella: Path = SEGNALI) -> dict[str, dict]:
    ""
    out: dict[str, dict] = defaultdict(
        lambda: {"roster": [], "voce": defaultdict(list), "attr": defaultdict(list)}
    )
    for nome in ("r1.jsonl", "r2.jsonl", "r3.jsonl", "stile.jsonl", "r4.jsonl"):
        p = cartella / nome
        if not p.exists():
            continue
        with p.open() as fh:
            for line in fh:
                try:
                    s = json.loads(line)
                except json.JSONDecodeError:
                    continue
                d = out[s["file_id"]]
                if s.get("tipo") == "attributo":
                    d["attr"][s.get("slot")].append(s)
                elif s.get("slot"):
                    d["voce"][s["slot"]].append(s)
                else:
                    d["roster"].append(s)
    return out


def fronti_presenti(cartella: Path = SEGNALI) -> list[str]:
    return [n[:2].upper() for n in ("r1.jsonl", "r2.jsonl", "r3.jsonl") if (cartella / n).exists()]


def carica_conferme() -> dict[tuple[str, str], dict]:

    from tools.plaud import pl_conferme

    return pl_conferme.per_voce(p=QUADRO / "conferme-owner.jsonl")


def non_e_di(c: dict | None) -> set[str]:
    ""
    c = c or {}
    return {norm(x) for x in c.get("non_e_tutti") or ([c["non_e"]] if c.get("non_e") else [])}


def assenti_da(conferme: dict | None, file_id: str) -> set[str]:
    ""
    return {
        norm(n)
        for (f, _), c in (conferme or {}).items()
        if f == file_id
        for n in c.get("non_c_era_tutti") or ([c["non_c_era"]] if c.get("non_c_era") else [])
    }


def canon_map(etichette: Counter) -> dict[str, str]:
    primo: dict[str, Counter] = defaultdict(Counter)
    for k, c in etichette.items():
        if len(k.split()) >= 2:
            primo[k.split()[0]][k] += c
    out = {}
    for k in etichette:
        if len(k.split()) >= 2:
            out[k] = k
        elif primo.get(k):
            top, n = primo[k].most_common(1)[0]
            if n / sum(primo[k].values()) >= 0.8:
                out[k] = top
    return out


def carica_regs() -> tuple[list[dict], dict[str, str]]:
    q = json.loads((QUADRO / "quadro.json").read_text())
    et = Counter(
        norm(v["etichetta"]) for r in q["registrazioni"] for v in r["voci"] if v["classe"] == "nome"
    )
    cmap = canon_map(et)
    regs = []
    for r in q["registrazioni"]:
        voci = []
        for v in r["voci"]:
            nome = (
                OWNER_CANONICO
                if v["classe"] == "owner"
                else cmap.get(norm(v["etichetta"]), "")
                if v["classe"] == "nome"
                else ""
            )
            voci.append(
                {
                    "slot": v["voce"],
                    "etichetta": v["etichetta"],
                    "classe": v["classe"],
                    "prov": v["provenienza"],
                    "livello": v["livello"],
                    "min": float(v["minuti"]),
                    "nome": nome,
                }
            )
        regs.append({"id": r["id"], "data": r["data"], "titolo": r["titolo"], "voci": voci})
    return regs, cmap





def colonna(s: dict) -> str:
    return f"{fronte_di(s['regola'])}:{s.get('gruppo') or s['regola']}:{s['direzione']}"


def valore(s: dict) -> float:
    f = float(s.get("forza") or 0.0)
    p = s.get("punteggio")
    return f * (float(p) if p is not None else 1.0)


def risolvi_nome(nome: str, pool: set[str], cmap: dict[str, str]) -> list[str]:
    ""

    n = norm(nome)
    if not n:
        return []
    if len(n.split()) >= 2 or n == OWNER_CANONICO:
        return [n]
    if n in (_NOME_OWNER_BATTESIMO, "owner"):
        return [OWNER_CANONICO]
    primo = nome_intero(n)
    m = sorted(p for p in pool if p.split()[0] in (n, primo))
    if m:
        return m
    for k in (n, primo):
        if cmap.get(k):
            return [cmap[k]]
    return []


def candidati(
    reg: dict,
    slot: str,
    sig: dict,
    cmap: dict[str, str],
    *,
    con_etichetta: bool,
    freddo: bool = False,
    conferma: dict | None = None,
    conferme: dict | None = None,
    esclusioni: str = "morbido",
) -> dict[str, dict]:
    ""


    voce = next(v for v in reg["voci"] if v["slot"] == slot)
    righe = [s for s in sig.get("roster", [])] + list(sig.get("voce", {}).get(slot, []))
    attr = list(sig.get("attr", {}).get(slot, [])) + list(sig.get("attr", {}).get(None, []))
    if freddo:
        righe = [s for s in righe if not s["regola"].startswith("R3-01")]
    pool_interi = {
        norm(s["nome"])
        for s in righe
        if s.get("nome")
        and len(norm(s["nome"]).split()) >= 2
        and not s["regola"].startswith(RUMORE_R3)
    }
    out: dict[str, dict] = {}

    def prendi(n: str) -> dict:
        return out.setdefault(n, {"col": {}, "fissi": {}})

    esclusi: set[str] = set()
    contro: list[tuple[str, dict, float]] = []
    for s in righe:

        ns = risolvi_nome(
            s.get("nome") or "", pool_interi, {} if s["regola"].startswith("R2") else cmap
        )
        if s["direzione"] == "esclude":
            if esclusioni == "nessuna":
                continue
            if esclusioni == "duro" or s["regola"] in ESCLUSIONI_DURE:
                esclusi.update(ns)
            else:
                contro.extend((n, s, 1.0 / len(ns)) for n in ns)
            continue
        for n in ns:
            if s["direzione"] == "contro":
                contro.append((n, s, 1.0 / len(ns)))
                continue

            pres, val = 1.0 / len(ns), valore(s) / len(ns)
            c = prendi(n)["col"]
            k = colonna(s)
            if k not in c or val > c[k][1]:
                c[k] = (pres, val, s)
    prendi(OWNER_CANONICO)
    if con_etichetta and voce["nome"]:
        prendi(voce["nome"])["fissi"]["etichetta_attuale"] = 1.0
    genere, genere_s = "", None
    for a in attr:
        at = a.get("attributo") or {}
        if at.get("non_owner") and esclusioni != "nessuna":
            if esclusioni == "duro":
                esclusi.add(OWNER_CANONICO)
            else:
                contro.append((OWNER_CANONICO, a, 1.0))
        if at.get("e_owner"):
            c = prendi(OWNER_CANONICO)["col"]
            k = colonna(a)
            if k not in c or valore(a) > c[k][1]:
                c[k] = (1.0, valore(a), a)
        if at.get("genere") and (genere_s is None or valore(a) > valore(genere_s)):
            genere, genere_s = at["genere"], a
        for altra in at.get("stessa_voce_di") or []:

            c2 = (conferme or {}).get((altra.get("file_id"), altra.get("slot")))
            if c2 and c2.get("nome"):
                prendi(norm(c2["nome"]))["fissi"]["stessa_voce_confermata"] = 1.0
    if genere and esclusioni != "nessuna":
        altro = {n for n in out if genere_nome(n) and genere_nome(n) != genere}
        if esclusioni == "duro":
            esclusi |= altro
        else:
            contro.extend((n, genere_s, 1.0) for n in altro)
    for n, s, quota in contro:
        if n in out:
            k = colonna(s)
            c = out[n]["col"]
            if k not in c or valore(s) * quota > c[k][1]:
                c[k] = (quota, valore(s) * quota, s)
    no = non_e_di(conferma)
    no |= assenti_da(conferme, reg["id"])
    for x in no:
        esclusi.add(x)
        if len(x.split()) == 1:
            esclusi.update(risolvi_nome(x, set(out), {}))
    return {n: v for n, v in out.items() if n not in esclusi}


def colonne_da(cands: list[dict[str, dict]]) -> list[str]:
    cols = set()
    for cs in cands:
        for v in cs.values():
            cols |= set(v["col"])
    return sorted(cols)


def matrice(cs: dict[str, dict], cols: list[str]) -> tuple[list[str], np.ndarray, np.ndarray]:
    ""
    nomi = sorted(cs)
    ix = {c: k for k, c in enumerate(cols)}
    X = np.zeros((len(nomi), 2 * len(cols) + 1), dtype=np.float64)
    F = np.zeros((len(nomi), len(FISSI_PARTENZA)), dtype=np.float64)
    fk = list(FISSI_PARTENZA)
    for r, n in enumerate(nomi):
        for c, (pres, val, _) in cs[n]["col"].items():
            if c in ix:
                X[r, 2 * ix[c]] = pres
                X[r, 2 * ix[c] + 1] = val
        X[r, -1] = 1.0 if n == OWNER_CANONICO else 0.0
        for k, v in cs[n]["fissi"].items():
            F[r, fk.index(k)] = v
    return nomi, X, F





def pesi_iniziali(cols: list[str], forze: dict[str, float]) -> np.ndarray:
    w = np.zeros(2 * len(cols) + 1)
    for k, c in enumerate(cols):
        f = forze.get(c, 0.3)
        w[2 * k] = (-2.0 if c.endswith((":contro", ":esclude")) else 2.0) * f
    return w


def impara(
    esempi: list[tuple[np.ndarray, np.ndarray, int, float]],
    cols: list[str],
    forze: dict[str, float],
    fissi: dict[str, float],
    *,
    lam: float = 1.0,
    passi: int = 600,
    lr: float = 0.05,
) -> tuple[np.ndarray, float]:
    ""
    w0 = pesi_iniziali(cols, forze)
    w = w0.copy()
    b = 0.0
    fv = np.array([fissi.get(k, v) for k, v in FISSI_PARTENZA.items()])
    m_w = np.zeros_like(w)
    v_w = np.zeros_like(w)
    m_b = v_b = 0.0
    if not esempi:
        return w, b
    Xs = (
        np.vstack([e[0] for e in esempi])
        if any(len(e[0]) for e in esempi)
        else np.zeros((0, len(w)))
    )
    Fs = (
        np.vstack([e[1] for e in esempi])
        if any(len(e[1]) for e in esempi)
        else np.zeros((0, len(fv)))
    )
    off = Fs @ fv if len(Fs) else np.zeros(0)
    gruppi = np.repeat(np.arange(len(esempi)), [len(e[0]) for e in esempi])
    inizio = np.concatenate([[0], np.cumsum([len(e[0]) for e in esempi])[:-1]])
    vero_riga = np.zeros(len(Xs))
    vero_nessuno = np.zeros(len(esempi))
    pesi = np.array([e[3] for e in esempi])
    for g, e in enumerate(esempi):
        if e[2] >= 0:
            vero_riga[inizio[g] + e[2]] = 1.0
        else:
            vero_nessuno[g] = 1.0
    for t in range(1, passi + 1):
        z = Xs @ w + off
        mx = np.full(len(esempi), b)
        np.maximum.at(mx, gruppi, z)
        ez = np.exp(z - mx[gruppi])
        en = np.exp(b - mx)
        den = en.copy()
        np.add.at(den, gruppi, ez)
        p = ez / den[gruppi]
        pn = en / den
        gr = (p - vero_riga) * pesi[gruppi]
        g_w = Xs.T @ gr + 2 * lam * (w - w0)
        g_b = float(((pn - vero_nessuno) * pesi).sum())
        m_w = 0.9 * m_w + 0.1 * g_w
        v_w = 0.999 * v_w + 0.001 * g_w**2
        m_b = 0.9 * m_b + 0.1 * g_b
        v_b = 0.999 * v_b + 0.001 * g_b**2
        w -= lr * (m_w / (1 - 0.9**t)) / (np.sqrt(v_w / (1 - 0.999**t)) + 1e-8)
        b -= lr * (m_b / (1 - 0.9**t)) / (math.sqrt(v_b / (1 - 0.999**t)) + 1e-8)
    return w, b


def probabilita(
    X: np.ndarray, F: np.ndarray, w: np.ndarray, b: float, fissi: dict[str, float]
) -> tuple[np.ndarray, float]:
    fv = np.array([fissi.get(k, v) for k, v in FISSI_PARTENZA.items()])
    z = X @ w + (F @ fv if len(F) else 0.0)
    m = max(float(z.max()) if len(z) else b, b)
    ez = np.exp(z - m)
    en = math.exp(b - m)
    den = ez.sum() + en
    return ez / den, en / den





def ungherese(costo: np.ndarray) -> list[int]:
    ""
    n, m = costo.shape
    if n == 0:
        return []
    if n > m:
        raise ValueError("need at least as many columns as rows")
    u = np.zeros(n + 1)
    v = np.zeros(m + 1)
    p = np.zeros(m + 1, dtype=int)
    way = np.zeros(m + 1, dtype=int)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = np.full(m + 1, np.inf)
        usato = np.zeros(m + 1, dtype=bool)
        while True:
            usato[j0] = True
            i0 = p[j0]
            delta = np.inf
            j1 = 0
            for j in range(1, m + 1):
                if not usato[j]:
                    cur = costo[i0 - 1, j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if usato[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    out = [0] * n
    for j in range(1, m + 1):
        if p[j]:
            out[p[j] - 1] = j - 1
    return out


def corta(voce: dict, tot: float) -> bool:
    return voce["min"] < 1.0 or voce["min"] < 0.08 * tot


def assegna(
    voci: list[dict], probs: list[tuple[list[str], np.ndarray, float]], fissati: dict[int, str]
) -> list[str | None]:
    ""

    tot = sum(v["min"] for v in voci) or 1.0
    nomi = sorted({n for ns, _, _ in probs for n in ns} | set(fissati.values()))
    n = len(voci)
    cols = len(nomi) * 2 + n
    C = np.full((n, cols), INF)
    presi = set(
        fissati.values()
    )
    for r, (ns, p, pn) in enumerate(probs):
        if r in fissati:
            C[r, 2 * len(nomi) + r] = (
                0.0
            )
            continue
        pm = dict(zip(ns, p))
        for k, nome in enumerate(nomi):
            if nome in pm and pm[nome] > 0:
                c = -math.log(max(pm[nome], 1e-12))
                if nome not in presi:
                    C[r, k] = c
                if corta(voci[r], tot):
                    C[r, len(nomi) + k] = c + PENALITA_SECONDA_VOCE
        C[r, 2 * len(nomi) + r] = COSTO_NESSUNO
    scelta = ungherese(C)
    out: list[str | None] = []
    for r, j in enumerate(scelta):
        if r in fissati:
            out.append(fissati[r])
        elif C[r, j] >= INF:
            out.append(None)
        elif j < len(nomi):
            out.append(nomi[j])
        elif j < 2 * len(nomi):
            out.append(nomi[j - len(nomi)])
        else:
            out.append(None)
    return out





def spiega(
    cs: dict, nome: str, w: np.ndarray, cols: list[str], fissi: dict[str, float]
) -> tuple[list[dict], list[dict], list[str]]:
    ""
    spinte, frena, classi = [], [], set()
    ix = {c: k for k, c in enumerate(cols)}
    for c, (pres, val, s) in cs[nome]["col"].items():
        if c not in ix:
            continue
        k = ix[c]
        contr = float(w[2 * k] * pres + w[2 * k + 1] * val)
        riga = {
            "regola": s["regola"],
            "gruppo": c,
            "contributo": round(contr, 2),
            "prova": s.get("prova", "")[:200],
        }
        if contr >= 0.3:
            spinte.append(riga)
        elif contr <= -0.3:
            frena.append(riga)
        if contr >= FORTE and classe(c):
            classi.add(classe(c))
    for k, v in cs[nome]["fissi"].items():
        contr = fissi.get(k, FISSI_PARTENZA[k]) * v
        if contr >= 0.3:
            spinte.append(
                {"regola": k, "gruppo": f"fisso:{k}", "contributo": round(contr, 2), "prova": ""}
            )
        if contr >= FORTE:
            classi.add(classe(f"fisso:{k}"))
    spinte.sort(key=lambda x: -x["contributo"])
    frena.sort(key=lambda x: x["contributo"])
    return spinte, frena, sorted(classi)


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def platt(xs: list[float], ys: list[int], passi: int = 3000) -> dict:
    ""
    if len(xs) < 10 or len(set(ys)) < 2:
        return {
            "a": 1.0,
            "b": 0.0,
            "n": len(xs),
            "giuste": int(sum(ys)),
            "nota": "too few cases, identity",
        }
    z = np.array([_logit(x) for x in xs])
    y = np.array(ys, dtype=float)
    a, b = 1.0, 0.0
    for _ in range(passi):
        p = 1 / (1 + np.exp(-(a * z + b)))
        g = p - y
        a -= 0.05 * (float((g * z).mean()) + 1e-3 * (a - 1.0))
        b -= 0.05 * float(g.mean())
    return {"a": round(a, 4), "b": round(b, 4), "n": len(xs), "giuste": int(sum(ys))}


def tipo_nome(nome: str | None) -> str:
    return "owner" if nome == OWNER_CANONICO else "altri"


def tara(p: float, tipo: str, taratura: dict | None) -> float:
    t = (taratura or {}).get(tipo)
    if not t or p <= 0:
        return p
    return 1 / (1 + math.exp(-(t["a"] * _logit(p) + t["b"])))


def corsia(
    fiducia: float, classi: list[str], confermato: bool = False, nome_nuovo: bool = False
) -> str:
    ""

    if confermato:
        return Lane.AUTO.value
    valide = [c for c in classi if c not in FAMIGLIE_NON_NUOVE] if nome_nuovo else classi
    if fiducia >= SOGLIA_AUTO and len(valide) >= 2:
        return Lane.AUTO.value
    if fiducia >= SOGLIA_CHIEDI:
        return Lane.CONFIRM.value
    return Lane.CONTEXT.value





def _corsia_voce(fid, classi, confermato, nome_nuovo, scelto, conf) -> str:
    if not scelto:
        return Lane.CONTEXT.value
    lane = corsia(fid, classi, confermato, nome_nuovo)
    if conf and conf.get("voce_mista") and lane == Lane.AUTO.value:
        return Lane.CONFIRM.value
    return lane


def giudica_registrazione(
    reg: dict,
    sig: dict,
    cmap: dict[str, str],
    pesi: dict,
    conferme: dict,
    *,
    nascondi: set[str] = frozenset(),
    freddo: bool = False,
) -> list[dict]:
    ""

    if pesi.get("owner"):
        return giudica_v2(reg, sig, cmap, pesi, conferme, nascondi=nascondi, freddo=freddo)
    return giudica_v1(reg, sig, cmap, pesi, conferme, nascondi=nascondi, freddo=freddo)


def giudica_v1(
    reg: dict,
    sig: dict,
    cmap: dict[str, str],
    pesi: dict,
    conferme: dict,
    *,
    nascondi: set[str] = frozenset(),
    freddo: bool = False,
) -> list[dict]:
    ""
    cols, w, b, fissi = (
        pesi["colonne"],
        np.array(pesi["w"]),
        float(pesi["b_nessuno"]),
        pesi["fissi"],
    )
    esclusioni = pesi.get("esclusioni", "morbido")
    taratura = pesi.get("taratura")
    voci = reg["voci"]
    css, probs, fissati = [], [], {}
    for r, v in enumerate(voci):
        conf = conferme.get((reg["id"], v["slot"]))
        cs = candidati(
            reg,
            v["slot"],
            sig,
            cmap,
            con_etichetta=v["slot"] not in nascondi and not freddo,
            freddo=freddo,
            conferma=conf,
            conferme=conferme,
            esclusioni=esclusioni,
        )
        if conf and conf.get("nome") and v["slot"] not in nascondi:
            n = norm(conf["nome"])
            if (
                len(n.split()) == 1
            ):
                m = risolvi_nome(n, set(cs), cmap)
                n = m[0] if len(m) == 1 else n
            fissati[r] = n
            cs.setdefault(fissati[r], {"col": {}, "fissi": {}})
        nomi, X, F = matrice(cs, cols)
        p, pn = probabilita(X, F, w, b, fissi) if nomi else (np.zeros(0), 1.0)
        css.append(cs)
        probs.append((nomi, p, pn))
    scelte = assegna(voci, probs, fissati)
    out = []
    for r, v in enumerate(voci):
        nomi, p, pn = probs[r]
        pm = dict(zip(nomi, p.tolist()))
        ordine = sorted(pm, key=lambda n: -pm[n])
        scelto = scelte[r]
        confermato = r in fissati
        grezza = 1.0 if confermato else (pm.get(scelto, 0.0) if scelto else 0.0)
        fid = 1.0 if confermato else tara(grezza, tipo_nome(scelto), taratura)
        altri = [n for n in ordine if n != scelto]
        secondo = altri[0] if altri else None
        fid2 = tara(pm[secondo], tipo_nome(secondo), taratura) if secondo else 0.0
        nome_nuovo = not v["nome"] or v["slot"] in nascondi or freddo
        spinte, frena, classi = spiega(css[r], scelto, w, cols, fissi) if scelto else ([], [], [])
        if confermato:
            classi = sorted(set(classi) | {"owner"})
        attuale = v["nome"] or None
        out.append(
            {
                "file_id": reg["id"],
                "slot": v["slot"],
                "etichetta": v["etichetta"],
                "classe": v["classe"],
                "provenienza": v["prov"],
                "minuti": v["min"],
                "proposta": {
                    "nome": scelto,
                    "fiducia": round(fid, 3),
                    "fiducia_grezza": round(grezza, 3),
                    "nessuno": round(pn, 3),
                    "spinte": spinte[:6],
                    "contro": frena[:4],
                    "secondo": {"nome": secondo, "fiducia": round(fid2, 3)} if secondo else None,
                    "distacco": round(fid - fid2, 3),
                    "famiglie_forti": classi,
                    "candidati": len(nomi),
                    "primi": [{"nome": x, "grezza": round(pm[x], 3)} for x in ordine[:4]],
                    "cambiata_dall_assegnazione": bool(scelto and ordine and scelto != ordine[0]),
                },
                "lane": _corsia_voce(
                    fid,
                    classi,
                    confermato,
                    nome_nuovo,
                    scelto,
                    conferme.get((reg["id"], v["slot"])),
                ),
                "nome_nuovo": nome_nuovo,
                "confermato_da_owner": confermato,
                "concorda_con_etichetta": (attuale == scelto) if attuale else None,
            }
        )
    return out





def _mese_dopo(m: str) -> str:
    """The YYYY-MM month right after m."""
    y, mo = int(m[:4]), int(m[5:7])
    return f"{y + mo // 12:04d}-{mo % 12 + 1:02d}"


def finestra_cal(regs: list[dict]) -> tuple[str, str, str, str]:
    """Return (start, train_end, test_start, end) of the calibration window.

    Unset bounds are derived from the months present in ``regs``, so the split
    follows the owner's own data instead of a baked-in date range: the span runs
    from the first to the last month, train is the earlier ~60% of the distinct
    months and test is the rest. SBK_CAL_* override single bounds.
    """
    mesi = sorted({(r.get("data") or "")[:7] for r in regs if (r.get("data") or "")[:7]})
    if not mesi:
        return (
            _CAL_ENV["start"] or "",
            _CAL_ENV["train_end"] or "",
            _CAL_ENV["test_start"] or "",
            _CAL_ENV["end"] or "",
        )
    if len(mesi) == 1:
        d_train_end, d_test_start = mesi[0], _mese_dopo(mesi[0])
    else:
        k = max(1, min(len(mesi) - 1, round(len(mesi) * 0.6)))
        d_train_end, d_test_start = mesi[k - 1], mesi[k]
    return (
        _CAL_ENV["start"] or mesi[0],
        _CAL_ENV["train_end"] or d_train_end,
        _CAL_ENV["test_start"] or d_test_start,
        _CAL_ENV["end"] or mesi[-1],
    )








TAU_OWNER = 0.3
LAM_OWNER = math.log(3)
COPIE_OWNER = 3
OWNER_GRUPPO_MAX_LO = 1.0
SOGLIA_FONDO_VOCE = 0.6



FAMIGLIE_SOLO_INCROCI = frozenset({"incroci", ""})



CORSIE_SOLO_INCROCI = frozenset({Lane.CONTEXT.value, Lane.CONFIRM.value})
PROVE_OWNER = ("stile", "senza_stile", "lq", "corta")

OWNER_PARTENZA = {
    "beta": {"stile": 2.7817, "senza_stile": -0.0538, "lq": 0.995, "corta": -0.9138},
    "theta0": -2.0965,
}






RUMORE, CAMERIERE = "Rumore", "Cameriere"
ETICHETTE_NON_PERSONA = frozenset({"rumore", "cameriere"})

SERVIZIO_TIPI, SERVIZIO_MAX_MIN = 3, 6.0


RESIDUO_COEF = {"log_min": 0.7247, "log_quota": -0.2699, "log_seg": -0.7394, "parole_seg": -0.3493, "frac_corti": 0.1604,
                "frac_panino": -1.1152, "frac_dom": 0.4197, "log_nvoci": -0.3526, "b": 3.8057}
SOGLIA_RESIDUO = 0.7

FIDUCIA_FONDO = 0.72

FIDUCIA_CAMERIERE = 0.67



LIB_C1, LIB_MARGINE = 0.70, 0.20
FIDUCIA_LIBRERIA = 0.8


def p_residuo(forma: dict | None, minuti: float, tot: float, nvoci: int) -> float | None:
    ""
    if not forma or not forma.get("seg"):
        return None
    seg = forma["seg"]
    x = {"log_min": math.log(minuti + 0.05), "log_quota": math.log(minuti / (tot or 1.0) + 0.005), "log_seg": math.log(seg),
         "parole_seg": forma.get("parole", 0) / seg, "frac_corti": forma.get("corti", 0) / seg,
         "frac_panino": forma.get("panino", 0) / seg, "frac_dom": forma.get("q", 0) / seg, "log_nvoci": math.log(max(nvoci, 1))}
    z = RESIDUO_COEF["b"] + sum(RESIDUO_COEF[k] * v for k, v in x.items())
    return 1.0 / (1.0 + math.exp(-z))


def a_vista(nome: str | None) -> str:
    ""
    return " ".join(
        "'".join(x[:1].upper() + x[1:] for x in p.split("'")) for p in (nome or "").split()
    )


def frase_libreria(nome: str, registrazioni: int | None) -> str:
    ""
    n = registrazioni or 0
    dove = f"altre {n} registrazioni" if n > 1 else "un'altra registrazione"
    return f"la voce è quella di {a_vista(nome)} in {dove}"


def frase_cameriere(tipi: list[str]) -> str:
    ""
    t = [x for x in tipi if x != "altro"]
    elenco = " e ".join([", ".join(t[:-1]), t[-1]] if len(t) > 1 else t)
    return "dice frasi di chi serve al tavolo" + (f", come {elenco}" if elenco else "")


def percento(quota: int, prima: str = "al ", elisa: str = "all'") -> str:
    ""
    return f"{elisa if quota in (8, 11) or 80 <= quota <= 89 else prima}{quota}%"


def non_persona(nome: str | None) -> bool:
    return bool(nome) and norm(nome) in ETICHETTE_NON_PERSONA


def attributi_voce(sig: dict, slot: str) -> dict:
    ""
    out: dict = {}
    for a in sig.get("attr", {}).get(slot, []):
        at = a.get("attributo") or {}
        if a.get("regola") == "R2-40":
            out["stile"], out["stile_p"], out["stile_pezzi"] = (
                at.get("stile_owner"),
                at.get("p"),
                at.get("pezzi"),
            )
        elif a.get("regola") == "R4-voce":
            out.update(at)
        elif a.get("regola") == "R2-41":
            out["servizio"], out["servizio_tipi"] = at.get("servizio"), at.get("tipi")
        elif a.get("regola") == "R2-42":
            out["forma"] = at.get("forma")
    return out


def prove_owner(reg: dict, sig: dict) -> list[dict]:
    ""
    tot = sum(v["min"] for v in reg["voci"]) or 1.0
    out = []
    for v in reg["voci"]:
        av = attributi_voce(sig, v["slot"])
        st = av.get("stile")
        out.append({
            "stile": float(st) if st is not None else 0.0,
            "senza_stile": 0.0 if st is not None else 1.0,
            "lq": math.log(v["min"] / tot + 0.02),
            "corta": 1.0 if corta(v, tot) else 0.0,
            "audio": av.get("owner_logodds"),
            "fondo": float(av.get("fondo") or 0.0),
            "av": av,
        })
    return out


def _no_owner(reg: dict, r: int, prove: list[dict], conferme: dict) -> bool:
    c = conferme.get((reg["id"], reg["voci"][r]["slot"])) or {}
    if any(stesso(n, OWNER_CANONICO) for n in non_e_di(c)):
        return True
    if c.get("fondo"):
        return True
    return prove[r]["fondo"] >= SOGLIA_FONDO_VOCE


def dove_owner(
    prove: list[dict], no: list[bool], modello: dict, assente_detto: bool = False
) -> tuple[list[float], float]:
    ""

    beta, th = modello["beta"], float(modello["theta0"])
    if assente_detto:
        return [0.0] * len(prove), 1.0
    z = []
    for f, x in zip(prove, no):
        if x:
            z.append(-1e9)
        else:
            z.append(
                sum(float(beta.get(k, 0.0)) * f[k] for k in PROVE_OWNER) + float(f["audio"] or 0.0)
            )
    z.append(th)
    z = np.array(z)
    z -= z.max()
    e = np.exp(z)
    p = e / e.sum()
    return [float(x) for x in p[:-1]], float(p[-1])


def complete(regs: list[dict], mesi: tuple[str, str]) -> list[dict]:
    ""
    per = defaultdict(list)
    for i, j in argento(regs):
        per[i].append(j)
    out = []
    for i in per:
        r = regs[i]
        if not (mesi[0] <= r["data"][:7] <= mesi[1]):
            continue
        lunghe = [v for v in r["voci"] if v["min"] >= 1.0]
        if len(lunghe) >= 2 and all(
            v["nome"] and v["prov"] == PROV_PLAUD_O_TITOLARE for v in lunghe
        ):
            out.append(r)
    return out


def impara_owner(regs: list[dict], sigs: dict, mesi: tuple[str, str] = ("2026-07", "2026-10"), lam: float = 0.3,
               passi: int = 1500, lr: float = 0.05) -> dict:
    ""
    dati = []
    for r in complete(regs, mesi):
        pr = prove_owner(r, sigs.get(r["id"], {}))
        veri = [k for k, v in enumerate(r["voci"]) if v["nome"] == OWNER_CANONICO] or [-1]
        X = np.array([[f[k] for k in PROVE_OWNER] for f in pr] + [[0.0] * len(PROVE_OWNER)])
        off = np.array([float(f["audio"] or 0.0) for f in pr] + [0.0])
        dati.append((X, off, veri, len(pr)))
    ks = len(PROVE_OWNER)
    beta, th = np.zeros(ks), 0.0
    m, v = np.zeros(ks + 1), np.zeros(ks + 1)
    for t in range(1, passi + 1):
        g = np.zeros(ks + 1)
        for X, off, veri, n in dati:
            z = X @ beta + off
            z[-1] = th
            z -= z.max()
            p = np.exp(z)
            p /= p.sum()
            idx = [n if i < 0 else i for i in veri]
            q = np.zeros(len(p))
            q[idx] = p[idx] / p[idx].sum()
            d = p - q
            g[:-1] += X.T @ d
            g[-1] += d[-1]
        g /= max(1, len(dati))
        g[:-1] += 2 * lam * beta / max(1, len(dati))
        m = 0.9 * m + 0.1 * g
        v = 0.999 * v + 0.001 * g**2
        step = lr * (m / (1 - 0.9**t)) / (np.sqrt(v / (1 - 0.999**t)) + 1e-8)
        beta -= step[:-1]
        th -= step[-1]
    return {"beta": {k: round(float(x), 4) for k, x in zip(PROVE_OWNER, beta)}, "theta0": round(float(th), 4),
            "addestramento": {"registrazioni_complete": len(dati), "mesi": list(mesi),
                              "senza_owner": sum(1 for d in dati if d[2] == [-1])}}


def gruppi_voci(reg: dict, sig: dict, fuori: set[int]) -> list[list[int]]:
    ""
    slot2i = {v["slot"]: r for r, v in enumerate(reg["voci"])}
    visti: set[int] = set()
    out = []
    for r, v in enumerate(reg["voci"]):
        if r in fuori or r in visti:
            continue
        altri = attributi_voce(sig, v["slot"]).get("stessa_persona") or []
        g = sorted(
            {r}
            | {
                slot2i[s]
                for s in altri
                if s in slot2i and slot2i[s] not in fuori and slot2i[s] not in visti
            }
        )
        visti |= set(g)
        out.append(g)
    return out


def assegna_v2(righe: list[dict], fissati_nomi: set[str]) -> list[str | None]:
    ""

    nomi = sorted({n for rg in righe for n in rg["pv"]} | fissati_nomi)
    N, n = len(nomi), len(righe)
    if not n:
        return []
    K = max(2, COPIE_OWNER)
    C = np.full((n, K * N + n), INF)
    for i, rg in enumerate(righe):
        for j, nome in enumerate(nomi):
            x = rg["pv"].get(nome, 0.0)
            if x <= 0:
                continue
            c = -math.log(max(x, 1e-12))
            if nome == OWNER_CANONICO:
                if rg["q"] < TAU_OWNER:
                    continue
                for k in range(COPIE_OWNER):
                    if k == 0 and nome in fissati_nomi:
                        continue
                    C[i, k * N + j] = c + LAM_OWNER * k
            else:
                if nome not in fissati_nomi:
                    C[i, j] = c
                if rg["corta"]:
                    C[i, N + j] = c + PENALITA_SECONDA_VOCE
        C[i, K * N + i] = COSTO_NESSUNO
    scelta = ungherese(C)
    out: list[str | None] = []
    for i, j in enumerate(scelta):
        out.append(nomi[j % N] if C[i, j] < INF and j < K * N else None)
    return out


def corsia_owner(q: float, av: dict, mista: bool) -> tuple[str, list[str]]:
    ""
    fam = []
    if (av.get("stile_p") or 0) >= 0.9:
        fam.append("testo")
    if (av.get("owner_logodds") or -9) >= 2.0:
        fam.append("voce")
    if q >= SOGLIA_AUTO and len(fam) >= 2 and not mista:
        return Lane.AUTO.value, fam
    if q >= SOGLIA_CHIEDI:
        return Lane.CONFIRM.value, fam
    return Lane.CONTEXT.value, fam


def solo_incroci(classi: list[str]) -> bool:
    ""

    return not (set(classi) - FAMIGLIE_SOLO_INCROCI)


def spiega_owner(f: dict, modello: dict) -> tuple[list[dict], list[dict]]:
    beta = modello["beta"]
    righe = []
    av = f["av"]
    if not f["senza_stile"]:
        righe.append({"regola": "R2-40", "gruppo": "R2:stile:a_favore", "contributo": round(beta["stile"] * f["stile"], 2),
                      "prova": F(f"parla come {_titolare.T.it.nome} nel testo " + percento(round(100 * (av.get("stile_p") or 0))), f"talks like {_titolare.T.en.nome} in the text, {round(100 * (av.get('stile_p') or 0))}%")})
    if f["audio"] is not None:
        righe.append({"regola": "R4-voce", "gruppo": "R4:voce:a_favore", "contributo": round(float(f["audio"]), 2),
                      "prova": F(f"somiglianza con la voce {_titolare.T.it.di} {av.get('owner_coseno')}", f"similarity to {_titolare.T.en.di} voice {av.get('owner_coseno')}")})
    righe.append({"regola": "durata", "gruppo": "durata", "contributo": round(beta["lq"] * f["lq"] + beta["corta"] * f["corta"], 2),
                  "prova": "how much this voice talks in the recording"})
    spinte = sorted([x for x in righe if x["contributo"] >= 0.3], key=lambda x: -x["contributo"])
    contro = sorted([x for x in righe if x["contributo"] <= -0.3], key=lambda x: x["contributo"])
    return spinte, contro


def giudica_v2(
    reg: dict,
    sig: dict,
    cmap: dict[str, str],
    pesi: dict,
    conferme: dict,
    *,
    nascondi: set[str] = frozenset(),
    freddo: bool = False,
) -> list[dict]:
    ""
    cols, w, b, fissi = (
        pesi["colonne"],
        np.array(pesi["w"]),
        float(pesi["b_nessuno"]),
        pesi["fissi"],
    )
    esclusioni = pesi.get("esclusioni", "morbido")
    taratura = pesi.get("taratura")
    modello_owner = pesi.get("owner") or OWNER_PARTENZA
    voci = reg["voci"]
    prove = prove_owner(reg, sig)
    css, altri, fissati = [], [], {}
    for r, v in enumerate(voci):
        conf = conferme.get((reg["id"], v["slot"]))
        cs = candidati(reg, v["slot"], sig, cmap, con_etichetta=v["slot"] not in nascondi and not freddo, freddo=freddo,
                       conferma=conf, conferme=conferme, esclusioni=esclusioni)
        if conf and conf.get("nome") and v["slot"] not in nascondi:
            n = norm(conf["nome"])
            if len(n.split()) == 1:
                m = risolvi_nome(n, set(cs), cmap)
                n = m[0] if len(m) == 1 else n
            fissati[r] = n
            cs.setdefault(n, {"col": {}, "fissi": {}})
        if fissati.get(r) != OWNER_CANONICO:
            cs.pop(OWNER_CANONICO, None)
        nomi, X, F = matrice(cs, cols)
        p, pn = probabilita(X, F, w, b, fissi) if nomi else (np.zeros(0), 1.0)
        css.append(cs)
        pm = dict(zip(nomi, p.tolist()))

        for n, c in (prove[r]["av"].get("voci_note") or {}).items():
            if n in pm:
                pm[n] = (
                    pm[n] * math.exp(-3.11)
                    if c < 0.30
                    else min(0.99, pm[n] * math.exp(2.25))
                    if c >= 0.60
                    else pm[n]
                )
        altri.append(pm)
    fondo_v = {
        r for r in range(len(voci)) if r not in fissati and prove[r]["fondo"] >= SOGLIA_FONDO_VOCE
    }
    gruppi = gruppi_voci(reg, sig, set(fissati) | fondo_v)
    tot = sum(v["min"] for v in voci) or 1.0

    pg, nog = [], []
    for g in gruppi:
        con_st = [prove[r] for r in g if not prove[r]["senza_stile"]]
        minuti = sum(voci[r]["min"] for r in g)
        au = [prove[r]["audio"] for r in g if prove[r]["audio"] is not None]
        pg.append({"stile": max((f["stile"] for f in con_st), default=0.0), "senza_stile": 0.0 if con_st else 1.0,
                   "lq": math.log(minuti / tot + 0.02), "corta": 1.0 if (minuti < 1.0 or minuti < 0.08 * tot) else 0.0,
                   "audio": max(au) if au else None})
        nog.append(any(_no_owner(reg, r, prove, conferme) for r in g))
    qg_l, assente = dove_owner(pg, nog, modello_owner, OWNER_CANONICO in assenti_da(conferme, reg["id"]))
    q = [0.0] * len(voci)
    for g, x in zip(gruppi, qg_l):
        for r in g:
            q[r] = x
    righe = []
    for g in gruppi:
        qg = max(q[r] for r in g)
        pv: dict[str, float] = {}
        for r in g:
            for n, x in altri[r].items():
                pv[n] = max(pv.get(n, 0.0), (1 - q[r]) * x)
        if qg > 0:
            pv[OWNER_CANONICO] = qg
        minuti = sum(voci[r]["min"] for r in g)
        righe.append({"membri": g, "pv": pv, "q": qg, "corta": minuti < 1.0 or minuti < 0.08 * tot})
    scelte_g = assegna_v2(righe, set(fissati.values()))
    scelta: dict[int, str | None] = dict(fissati)
    riga_di: dict[int, dict] = {}
    for rg, nome in zip(righe, scelte_g):
        for r in rg["membri"]:
            scelta[r] = nome
            riga_di[r] = rg



            if (nome == OWNER_CANONICO and len(rg["membri"]) > 1 and r not in fissati
                    and prove[r]["audio"] is not None and prove[r]["audio"] <= OWNER_GRUPPO_MAX_LO):
                scelta[r] = None

    slot2i = {v["slot"]: k for k, v in enumerate(voci)}
    dal_gemello: dict[int, str] = {}
    for r in range(len(voci)):
        if r in fissati or r in fondo_v:
            continue
        for s2 in prove[r]["av"].get("stessa_persona") or []:
            k = slot2i.get(s2)
            if k in fissati:
                scelta[r] = dal_gemello[r] = fissati[k]
                break

    spiegato: dict[int, tuple[list[dict], list[dict], list[str]]] = {}
    for r in range(len(voci)):
        n = scelta.get(r)
        if n and r not in fissati and r not in dal_gemello and n != OWNER_CANONICO:
            membri = riga_di[r]["membri"] if r in riga_di else [r]
            k = next((k for k in membri if n in css[k]), r)
            spiegato[r] = spiega(css[k], n, w, cols, fissi) if n in css[k] else ([], [], [])
    out = []



    presi = {
        n for r, n in scelta.items() if n and not (r in spiegato and solo_incroci(spiegato[r][2]))
    }
    for r, v in enumerate(voci):
        f = prove[r]
        av = f["av"]
        conf = conferme.get((reg["id"], v["slot"]))
        confermato = r in fissati
        tipo = (
            "fondo"
            if r in fondo_v
            else ("mista" if av.get("voce_mista") or (conf or {}).get("voce_mista") else None)
        )
        rg = riga_di.get(r)
        membri = rg["membri"] if rg else [r]
        mista = tipo == "mista" or any(
            attributi_voce(sig, voci[k]["slot"]).get("voce_mista") for k in membri
        )
        nome = scelta.get(r)
        pm = (
            rg["pv"]
            if rg
            else {**{k: (1 - q[r]) * x for k, x in altri[r].items()}, OWNER_CANONICO: q[r]}
        )
        ordine = sorted(pm, key=lambda n: -pm[n])
        if confermato:
            fid, grezza = 1.0, 1.0
        elif r in dal_gemello:
            fid = grezza = 0.8
        elif nome == OWNER_CANONICO:
            fid = grezza = pm.get(OWNER_CANONICO, q[r])
        elif nome:
            grezza = pm.get(nome, 0.0)
            fid = tara(grezza, "altri", taratura)
        else:
            fid = grezza = 0.0
        secondo = next((n for n in ordine if n != nome), None)
        fid2 = (
            (pm[secondo] if secondo == OWNER_CANONICO else tara(pm[secondo], "altri", taratura))
            if secondo
            else 0.0
        )
        nome_nuovo = not v["nome"] or v["slot"] in nascondi or freddo
        ipotesi_tolta = None
        if confermato:
            spinte, frena, classi = (
                spiega(css[r], nome, w, cols, fissi) if nome in css[r] else ([], [], [])
            )
            classi = sorted(set(classi) | {"owner"})
            lane = _corsia_voce(fid, classi, True, nome_nuovo, nome, conf)
        elif r in dal_gemello:
            gem = ", ".join(av.get("stessa_persona") or [])
            spinte = [{"regola": "R4-voce", "gruppo": "R4:stessa-persona:a_favore", "contributo": 2.0,
                       "prova": f"same voice as {gem}, which you confirmed"}]
            frena, classi, lane = [], ["voce"], Lane.CONFIRM.value
        elif nome == OWNER_CANONICO:
            spinte, frena = spiega_owner(f, modello_owner)
            lane, classi = corsia_owner(fid, av, mista)
        elif nome:
            spinte, frena, classi = spiegato[r]
            lane = _corsia_voce(fid, classi, False, nome_nuovo, nome, conf)
            if mista and lane == Lane.AUTO.value:
                lane = Lane.CONFIRM.value
            if lane in CORSIE_SOLO_INCROCI and solo_incroci(classi):


                ipotesi_tolta, nome, fid, spinte, frena = nome, None, 0.0, [], []
                lane = Lane.CONTEXT.value
        else:
            spinte, frena, classi, lane = [], [], [], Lane.CONTEXT.value
        lb = av.get("libreria") or {}
        da_libreria = None
        if (not confermato and not nome and nome_nuovo and r not in fondo_v and q[r] < TAU_OWNER
                and (lb.get("c1") or 0) >= LIB_C1 and lb["c1"] - (lb.get("c2") or 0) >= LIB_MARGINE
                and lb.get("primo") not in presi
                and lb.get("primo") not in non_e_di(conf)
                and lb.get("primo") not in assenti_da(conferme, reg["id"])):
            nome = da_libreria = lb["primo"]
            fid = grezza = FIDUCIA_LIBRERIA
            lane, classi, frena = Lane.CONFIRM.value, ["voce"], []
            spinte = [{"regola": "R4-libreria", "gruppo": "R4:libreria", "contributo": 2.0,
                       "prova": frase_libreria(nome, lb.get("registrazioni"))}]
        if nome:
            presi.add(nome)
        etichetta_np = None


        libera = v["classe"] in ("generico", "non-nome") or v["slot"] in nascondi or freddo
        if not confermato and not nome and nome_nuovo and libera and q[r] < TAU_OWNER:
            serv = av.get("servizio") or 0
            pr_res = p_residuo(av.get("forma"), v["min"], tot, len(voci))
            if (conf or {}).get("fondo"):
                etichetta_np, fid, prova = RUMORE, 1.0, "l'hai detto tu, voce di fondo"
            elif serv >= SERVIZIO_TIPI and v["min"] <= SERVIZIO_MAX_MIN:
                etichetta_np, fid = CAMERIERE, FIDUCIA_CAMERIERE
                prova = frase_cameriere(av.get("servizio_tipi") or [])
            elif r in fondo_v:
                etichetta_np, fid = RUMORE, FIDUCIA_FONDO
                quota = round(100 * prove[r]["fondo"])
                dove = (
                    "tutto il tempo"
                    if quota >= 100
                    else percento(quota, "il ", "l'") + " del tempo"
                )
                prova = f"voce lontana per {dove}"
            elif pr_res is not None and pr_res >= SOGLIA_RESIDUO:
                etichetta_np, fid = RUMORE, round(pr_res, 3)
                prova = "pezzi corti di altre voci, come quelli che chiudevi con «R»"
            if etichetta_np:
                nome, grezza, lane, classi, frena = (
                    etichetta_np,
                    fid,
                    Lane.CONFIRM.value,
                    ["non_persona"],
                    [],
                )
                spinte = [{"regola": "R2-41" if etichetta_np == CAMERIERE else "R4-voce" if r in fondo_v else "R2-42",
                           "gruppo": "non_persona", "contributo": 1.0, "prova": prova}]
        attuale = v["nome"] or None
        out.append({
            "file_id": reg["id"], "slot": v["slot"], "etichetta": v["etichetta"], "classe": v["classe"],
            "provenienza": v["prov"], "minuti": v["min"],
            "proposta": {
                "nome": nome, "fiducia": round(fid, 3), "fiducia_grezza": round(grezza, 3),
                "nessuno": round(1.0 - sum(pm.values()), 3) if pm else 1.0,
                "spinte": spinte[:6], "contro": frena[:4],
                "secondo": {"nome": secondo, "fiducia": round(fid2, 3)} if secondo else None,
                "distacco": round(fid - fid2, 3), "famiglie_forti": classi, "candidati": len(pm),
                "primi": [{"nome": x, "grezza": round(pm[x], 3)} for x in ordine[:4]],
                "cambiata_dall_assegnazione": bool(nome and ordine and nome != ordine[0]),
            },
            "lane": lane, "nome_nuovo": nome_nuovo, "confermato_da_owner": confermato,
            "concorda_con_etichetta": (attuale == nome) if attuale else None,
            "tipo": tipo,
            "non_persona": norm(etichetta_np) if etichetta_np else None,
            "da_libreria": da_libreria, "libreria": lb or None,
            "ipotesi_tolta": ipotesi_tolta,
            "owner": {"q": round(q[r], 3), "assente": round(assente, 3)},
            "gruppo": [voci[k]["slot"] for k in membri] if len(membri) > 1 else None,
            "suono": {k: av[k] for k in ("owner_coseno", "fondo", "telefono", "coerenza", "righe_fondo") if k in av} or None,
            "stile_p": av.get("stile_p"),
        })
    return out





def argento(regs: list[dict]) -> list[tuple[int, int]]:
    ""
    start, _, _, end = finestra_cal(regs)
    return [
        (i, j)
        for i, r in enumerate(regs)
        for j, v in enumerate(r["voci"])
        if v["prov"] == PROV_PLAUD_O_TITOLARE
        and v["nome"]
        and v["classe"] in ("nome", "owner")
        and start <= r["data"][:7] <= end
    ]


def stesso(a: str | None, b: str | None) -> bool:
    ""

    if not a or not b:
        return False
    if a == b:
        return True
    ta, tb = a.split(), b.split()
    if not ta or not tb or ta[0] != tb[0]:
        return False
    return len(ta) == 1 or len(tb) == 1 or ta[-1] == tb[-1]


def riga_del_vero(nomi: list[str], vero: str | None) -> int:
    ""
    if vero in nomi:
        return nomi.index(vero)
    return next((k for k, n in enumerate(nomi) if stesso(n, vero)), -1)


def esempi_da(
    regs,
    voci_idx,
    sigs,
    cmap,
    cols=None,
    freddo=False,
    conferme=None,
    peso=1.0,
    esclusioni="morbido",
) -> tuple[list, list[dict], list[str]]:
    ""
    grezzi = []
    for i, j in voci_idx:
        r = regs[i]
        v = r["voci"][j]
        cs = candidati(
            r,
            v["slot"],
            sigs.get(r["id"], {}),
            cmap,
            con_etichetta=False,
            freddo=freddo,
            esclusioni=esclusioni,
        )
        vero = v["nome"]
        if conferme and conferme.get((r["id"], v["slot"]), {}).get("nome"):
            vero = norm(conferme[(r["id"], v["slot"])]["nome"])
        grezzi.append((cs, vero, peso))
    if cols is None:
        cols = colonne_da([g[0] for g in grezzi])
    es = []
    for cs, vero, pw in grezzi:
        nomi, X, F = matrice(cs, cols)
        t = riga_del_vero(nomi, vero)
        es.append((X, F, t, pw))
    return es, [g[0] for g in grezzi], cols


def forze_da(sigs: dict) -> dict[str, float]:
    f: dict[str, list[float]] = defaultdict(list)
    for d in sigs.values():
        for s in (
            d["roster"]
            + [x for xs in d["voce"].values() for x in xs]
            + [x for xs in d["attr"].values() for x in xs]
        ):
            f[colonna(s)].append(float(s.get("forza") or 0.0))
    return {k: max(v) for k, v in f.items()}


def impara_pesi(
    regs, sigs, cmap, conferme, *, solo_train: bool = True, esclusioni: str = "morbido"
) -> dict:
    cal_start, cal_train_end, _cal_test_start, cal_end = finestra_cal(regs)
    arg = argento(regs)
    tr = [(i, j) for i, j in arg if regs[i]["data"][:7] <= cal_train_end] if solo_train else arg
    es, _, cols = esempi_da(regs, tr, sigs, cmap, esclusioni=esclusioni)
    id2i = {r["id"]: i for i, r in enumerate(regs)}
    oro = []
    for (fid, slot), c in conferme.items():
        if c.get("nome") and fid in id2i:
            j = next((k for k, v in enumerate(regs[id2i[fid]]["voci"]) if v["slot"] == slot), None)
            if j is not None:
                oro.append((id2i[fid], j))
    if oro:
        es_oro, _, _ = esempi_da(
            regs,
            oro,
            sigs,
            cmap,
            cols=cols,
            conferme=conferme,
            peso=PESO_CONFERMA,
            esclusioni=esclusioni,
        )
        es += es_oro
    forze = forze_da(sigs)
    fissi = dict(FISSI_PARTENZA)
    w, b = impara(es, cols, forze, fissi)
    uso = Counter()
    for X, _, _, _ in es:
        for k in range(len(cols)):
            if len(X) and X[:, 2 * k].any():
                uso[cols[k]] += 1
    return {
        "colonne": cols,
        "w": [round(float(x), 5) for x in w],
        "b_nessuno": round(float(b), 5),
        "fissi": fissi,
        "esclusioni": esclusioni,
        "pesi_leggibili": {
            c: {
                "presenza": round(float(w[2 * k]), 3),
                "valore": round(float(w[2 * k + 1]), 3),
                "voci_di_addestramento": uso[c],
            }
            for k, c in enumerate(cols)
        }
        | {"e_owner": {"presenza": round(float(w[-1]), 3)}},
        "addestramento": {
            "voci_argento": len(tr),
            "periodo": f"{cal_start}..{cal_train_end}" if solo_train else f"{cal_start}..{cal_end}",
            "conferme_owner": len(oro),
            "peso_conferme": PESO_CONFERMA,
            "fronti": fronti_presenti(),
        },
    }


FASCE = [
    (0.95, 1.01, "0,95-1"),
    (0.9, 0.95, "0,90-0,95"),
    (0.7, 0.9, "0,70-0,90"),
    (0.5, 0.7, "0,50-0,70"),
    (0.0, 0.5, "sotto 0,50"),
]


def _test(regs) -> dict[int, list[int]]:
    _s, _te, cal_test_start, _e = finestra_cal(regs)
    per_reg: dict[int, list[int]] = defaultdict(list)
    for i, j in argento(regs):
        if regs[i]["data"][:7] >= cal_test_start:
            per_reg[i].append(j)
    return per_reg


def raccogli(regs, sigs, cmap, pesi, per_reg) -> list[dict]:
    ""
    grezzi = {k: v for k, v in pesi.items() if k != "taratura"}
    out = []
    for i, js in per_reg.items():
        r = regs[i]
        sig = sigs.get(r["id"], {})
        fredde = giudica_registrazione(
            r, sig, cmap, grezzi, {}, nascondi={v["slot"] for v in r["voci"]}, freddo=True
        )
        for j in js:
            calda = giudica_registrazione(
                r, sig, cmap, grezzi, {}, nascondi={r["voci"][j]["slot"]}
            )[j]
            for caso, p in (("caldo", calda), ("freddo", fredde[j])):
                vero = r["voci"][j]["nome"]


                n = p["proposta"]["nome"]
                n = (None if non_persona(n) or p.get("da_libreria") else n) or p.get(
                    "ipotesi_tolta"
                )
                out.append(
                    {
                        "caso": caso,
                        "i": i,
                        "nome": n,
                        "tipo": tipo_nome(n),
                        "tipo_vero": tipo_nome(vero),
                        "grezza": p["proposta"]["fiducia_grezza"],
                        "ok": int(stesso(n, vero)),
                        "classi": p["proposta"]["famiglie_forti"],
                    }
                )
    return out


def taratura_da(recs: list[dict]) -> dict:
    t = {}
    for tipo in ("owner", "altri"):
        rr = [x for x in recs if x["nome"] and x["tipo"] == tipo]
        t[tipo] = platt([x["grezza"] for x in rr], [x["ok"] for x in rr])
    return t


def taratura_incrociata(recs: list[dict]) -> None:
    ""
    for meta in (0, 1):
        t = taratura_da([x for x in recs if x["i"] % 2 != meta])
        for x in recs:
            if x["i"] % 2 == meta:
                x["tarata"] = tara(x["grezza"], x["tipo"], t) if x["nome"] else 0.0


def fasce(recs: list[dict], chiave: str) -> dict:
    out: dict = {}
    for tipo in ("owner", "altri"):
        out[tipo] = {}
        for lo, hi, nome in FASCE:
            rr = [x for x in recs if x["nome"] and x["tipo"] == tipo and lo <= x[chiave] < hi]
            out[tipo][nome] = {
                "proposte": len(rr),
                "giuste": sum(x["ok"] for x in rr),
                "pct": round(100 * sum(x["ok"] for x in rr) / len(rr)) if rr else None,
                "fiducia_media": round(100 * float(np.mean([x[chiave] for x in rr])))
                if rr
                else None,
            }
    return out


def top1(recs: list[dict]) -> dict:
    out = {}
    for caso in ("caldo", "freddo"):
        rr = [x for x in recs if x["caso"] == caso]
        out[caso] = {"tutte": [sum(x["ok"] for x in rr), len(rr)]}
        for t in ("owner", "altri"):
            q = [x for x in rr if x["tipo_vero"] == t]
            out[caso][t] = [sum(x["ok"] for x in q), len(q)]
    return out


def nomi_persi(regs, sigs, cmap, per_reg) -> dict:
    ""
    out = {"duro": Counter(), "morbido": Counter()}
    for i, js in per_reg.items():
        r = regs[i]
        for j in js:
            v = r["voci"][j]
            args = (r, v["slot"], sigs.get(r["id"], {}), cmap)
            base = candidati(*args, con_etichetta=False, freddo=True, esclusioni="nessuna")
            if not any(stesso(n, v["nome"]) for n in base):
                continue
            for modo in out:
                cs = candidati(*args, con_etichetta=False, freddo=True, esclusioni=modo)
                if not any(stesso(n, v["nome"]) for n in cs):
                    out[modo][tipo_nome(v["nome"])] += 1
    return {k: {"voci": sum(c.values()), **dict(c)} for k, c in out.items()}


def auto_nomi_nuovi(recs: list[dict], chiave: str) -> dict:
    out = {}
    for caso in ("caldo", "freddo"):
        rr = [
            x
            for x in recs
            if x["caso"] == caso
            and x["nome"]
            and x[chiave] >= SOGLIA_AUTO
            and len([c for c in x["classi"] if c not in FAMIGLIE_NON_NUOVE]) >= 2
        ]
        out[caso] = {
            "auto": len(rr),
            "giuste": sum(x["ok"] for x in rr),
            "di_cui_owner": sum(1 for x in rr if x["tipo"] == "owner"),
        }
    return out


def misura(regs, sigs, cmap, conferme) -> dict:
    ""



    per_reg = _test(regs)
    res: dict = {
        "test_registrazioni": len(per_reg),
        "test_voci": sum(len(v) for v in per_reg.values()),
        "fronti": fronti_presenti(),
    }
    pesi1 = impara_pesi(regs, sigs, cmap, {}, solo_train=True, esclusioni="duro")
    r1 = raccogli(regs, sigs, cmap, pesi1, per_reg)
    pesi2 = impara_pesi(regs, sigs, cmap, {}, solo_train=True, esclusioni="morbido")
    r2 = raccogli(regs, sigs, cmap, pesi2, per_reg)
    taratura_incrociata(r2)
    finale = taratura_da(r2)
    res["giro1"] = {
        "top1": top1(r1),
        "fasce_grezze": fasce(r1, "grezza"),
        "auto_nomi_nuovi": auto_nomi_nuovi(r1, "grezza"),
    }
    res["giro2"] = {
        "top1": top1(r2),
        "fasce_grezze": fasce(r2, "grezza"),
        "fasce_tarate_incrociate": fasce(r2, "tarata"),
        "auto_nomi_nuovi_tarata": auto_nomi_nuovi(r2, "tarata"),
        "taratura_su_tutto_il_test": finale,
    }
    res["nomi_persi_freddo"] = nomi_persi(regs, sigs, cmap, per_reg)
    pesi2["taratura"] = finale
    res["oro"] = misura_oro(regs, sigs, cmap, pesi2, conferme)
    res["pesi_giro2"] = pesi2["pesi_leggibili"]
    return res


def _indipendente(r, j, sigs, cmap, pesi, freddo):
    v = r["voci"][j]
    cs = candidati(
        r,
        v["slot"],
        sigs.get(r["id"], {}),
        cmap,
        con_etichetta=False,
        freddo=freddo,
        esclusioni=pesi.get("esclusioni", "morbido"),
    )
    nomi, X, F = matrice(cs, pesi["colonne"])
    if not nomi:
        return False
    p, pn = probabilita(X, F, np.array(pesi["w"]), pesi["b_nessuno"], pesi["fissi"])
    return stesso(nomi[int(np.argmax(p))], v["nome"])


def misura_oro(regs, sigs, cmap, pesi, conferme) -> list[dict]:
    id2i = {r["id"]: i for i, r in enumerate(regs)}
    out = []
    for (fid, slot), c in conferme.items():
        i = id2i.get(fid)
        if i is None:
            continue
        r = regs[i]
        j = next((k for k, v in enumerate(r["voci"]) if v["slot"] == slot), None)
        if j is None:
            continue
        p = giudica_registrazione(r, sigs.get(fid, {}), cmap, pesi, {}, nascondi={slot})[j]
        riga = {
            "file_id": fid[:8],
            "slot": slot,
            "proposta": p["proposta"]["nome"],
            "fiducia": p["proposta"]["fiducia"],
            "lane": p["lane"],
        }
        cs = candidati(
            r,
            slot,
            sigs.get(fid, {}),
            cmap,
            con_etichetta=False,
            esclusioni=pesi.get("esclusioni", "morbido"),
        )
        nomi, X, F = matrice(cs, pesi["colonne"])
        pr, _ = (
            probabilita(X, F, np.array(pesi["w"]), pesi["b_nessuno"], pesi["fissi"])
            if nomi
            else (np.zeros(0), 1)
        )
        ordine = [nomi[k] for k in np.argsort(-pr)] if nomi else []
        if c.get("nome"):
            riga["vero"] = norm(c["nome"])
            riga["rango"] = next(
                (k + 1 for k, n in enumerate(ordine) if stesso(n, riga["vero"])), None
            )
        else:
            riga["non_e"] = norm(c["non_e"])
            riga["proposto"] = stesso(p["proposta"]["nome"], riga["non_e"])
        out.append(riga)
    return out





def leggi_pesi() -> dict | None:
    if PESI.exists():
        try:
            return json.loads(PESI.read_text())
        except json.JSONDecodeError:
            return None
    return None


def salva_pesi(nuovi: dict, origine: str) -> dict:
    vecchi = leggi_pesi() or {}
    storia = vecchi.get("storia", [])
    versione = (vecchi.get("versione") or 0) + 1
    adesso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    storia.append(
        {
            "versione": versione,
            "quando": adesso,
            "origine": origine,
            **nuovi["addestramento"],
            "esclusioni": nuovi.get("esclusioni"),
            "taratura": nuovi.get("taratura"),
            "pesi_leggibili": nuovi["pesi_leggibili"],
        }
    )
    out = {"versione": versione, "aggiornato": adesso, **nuovi, "storia": storia}
    tmp = PESI.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    tmp.replace(PESI)
    return out


def proposte_tutte(regs, sigs, cmap, pesi, conferme) -> list[dict]:
    out = []
    for r in regs:
        for p in giudica_registrazione(r, sigs.get(r["id"], {}), cmap, pesi, conferme):
            if p["classe"] in ("generico", "non-nome") or p["provenienza"] in (
                PROV_PLAUD_O_TITOLARE,
                "noi",
                PROV_INCERTA,
                "Owner",
                "-",
            ):
                out.append(p)
    return out


def scrivi_proposte(voci: list[dict], pesi: dict) -> Path:
    corsie = Counter(v["lane"] for v in voci)
    senza = [v for v in voci if v["classe"] in ("generico", "non-nome")]
    doc = {
        "generato": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "pesi_versione": pesi.get("versione"),
        "fronti": fronti_presenti(),
        "soglie": {
            "auto": SOGLIA_AUTO,
            "chiedi": SOGLIA_CHIEDI,
            "famiglie_indipendenti_per_auto": 2,
            "spinta_forte_logodds": FORTE,
        },
        "riepilogo": {
            "voci": len(voci),
            "corsie": dict(corsie),
            "senza_nome": len(senza),
            "senza_nome_con_proposta": sum(1 for v in senza if v["proposta"]["nome"]),
            "senza_nome_per_corsia": dict(
                Counter(v["lane"] for v in senza if v["proposta"]["nome"])
            ),
            "nomi_nuovi_in_auto": sum(
                1
                for v in voci
                if v["lane"] == "AUTO" and v.get("nome_nuovo") and not v["confermato_da_owner"]
            ),
            "nome_attuale_diverso_dalla_proposta": sum(
                1 for v in voci if v["concorda_con_etichetta"] is False
            ),
        },
        "voci": voci,
    }
    tmp = PROPOSTE.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False))
    tmp.replace(PROPOSTE)
    return PROPOSTE


VISTA = QUADRO / "modello-vista.json"
VISTA_REGISTRAZIONI = 30


def scrivi_vista(voci: list[dict], regs: list[dict]) -> Path:
    ""

    per: dict[str, list[dict]] = defaultdict(list)
    for v in voci:
        per[v["file_id"]].append(v)
    id2r = {r["id"]: r for r in regs}
    scelte = sorted((r for r in regs if r["id"] in per and sum(v["min"] for v in r["voci"]) >= 3),
                    key=lambda r: r["data"], reverse=True)[:VISTA_REGISTRAZIONI]
    out = []
    for r in scelte:
        vv = sorted(
            per[r["id"]],
            key=lambda v: int(v["slot"].split()[-1]) if v["slot"].split()[-1].isdigit() else 99,
        )
        out.append({"id": r["id"], "data": id2r[r["id"]]["data"], "titolo": id2r[r["id"]]["titolo"],
                    "voci": [{"slot": v["slot"], "minuti": round(v["minuti"], 1), "nome": v["proposta"]["nome"],
                              "lane": v["lane"], "fiducia": v["proposta"]["fiducia"], "tipo": v.get("tipo"),
                              "gruppo": v.get("gruppo"), "owner": v.get("owner"), "suono": v.get("suono"),
                              "stile_p": v.get("stile_p"), "confermato": v["confermato_da_owner"],
                              "perche": [x.get("prova", "") for x in v["proposta"]["spinte"][:2]]}
                             for v in vv]})
    doc = {
        "generato": dt.datetime.now().astimezone().isoformat(timespec="seconds"),

        "con_audio": len({v["file_id"] for v in voci if v.get("suono")}),
        "registrazioni": out,
    }
    tmp = VISTA.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False))
    tmp.replace(VISTA)
    return VISTA




_SORGENTE = {
    "R1": EvidenceSource.CALENDAR,
    "R2": EvidenceSource.TRANSCRIPT_CONTEXT,
    "R3": EvidenceSource.GRAPH_COOCCURRENCE,
}
_PROV = {
    "noi": Provenance.MACHINE_WRITTEN,
    PROV_INCERTA: Provenance.MACHINE_WRITTEN,
    "Owner": Provenance.OWNER_REVIEWED,
    PROV_PLAUD_O_TITOLARE: Provenance.PLAUD_NATIVE,
}


def _sorgente(regola: str, gruppo: str) -> EvidenceSource:
    if "stessa-voce" in gruppo or "stessa_voce" in regola:
        return EvidenceSource.VOICE_EMBEDDING
    if regola == "etichetta_attuale":
        return EvidenceSource.PLAUD_LABEL
    if gruppo.startswith("R1:wa") or gruppo.startswith("R1:slack"):
        return EvidenceSource.GRAPH_COOCCURRENCE
    return _SORGENTE.get(regola[:2], EvidenceSource.KNOWLEDGE_BASE)


def a_risoluzione(p: dict) -> SpeakerResolution:
    ""

    pr = p["proposta"]
    cands = []
    if pr["nome"]:
        ev = [
            Evidence(
                source=EvidenceSource.MANUAL_OVERRIDE
                if p.get("confermato_da_owner")
                else _sorgente(s["regola"], s["gruppo"]),
                claim=f"e' {pr['nome']}",
                weight=float(s["contributo"]),
                direction=EvidenceDirection.SUPPORT,
                quote=s.get("prova", ""),
                meta={"regola": s["regola"], "gruppo": s["gruppo"]},
            )
            for s in pr["spinte"]
        ] + [
            Evidence(
                source=_sorgente(s["regola"], s["gruppo"]),
                claim=f"non e' {pr['nome']}",
                weight=abs(float(s["contributo"])),
                direction=EvidenceDirection.CONTRADICT,
                quote=s.get("prova", ""),
                meta={"regola": s["regola"], "gruppo": s["gruppo"]},
            )
            for s in pr["contro"]
        ]
        cands.append(Candidate(name=pr["nome"], confidence=pr["fiducia"], evidence=ev))
    if pr.get("secondo"):
        cands.append(Candidate(name=pr["secondo"]["nome"], confidence=pr["secondo"]["fiducia"]))
    etichetta = p["etichetta"] if p["classe"] in ("nome", "owner") else None
    auto = p["lane"] == Lane.AUTO.value
    return SpeakerResolution(
        speaker_id=p["slot"],
        candidates=cands,
        posterior=pr["fiducia"],
        contradiction_score=round(max(0.0, 1.0 - pr["distacco"]) if pr["nome"] else 0.0, 3),
        plaud_label=etichetta,
        plaud_disagree=bool(
            etichetta
            and pr["nome"]
            and p["concorda_con_etichetta"] is False
            and pr["fiducia"] >= SOGLIA_CHIEDI
        ),
        lane=Lane(p["lane"]),
        provenance=_PROV.get(p["provenienza"], Provenance.UNKNOWN),
        proposed_name=pr["nome"] if auto else None,
        corroborated=auto,
    )


def risoluzioni(file_id: str, proposte: dict | None = None) -> dict[str, SpeakerResolution]:
    ""
    doc = proposte if proposte is not None else json.loads(PROPOSTE.read_text())
    return {p["slot"]: a_risoluzione(p) for p in doc["voci"] if p["file_id"] == file_id}





def main() -> int:
    ap = argparse.ArgumentParser(
        description=((__doc__ or "").strip().splitlines() or ["Plaud speaker judgement"])[0]
    )
    ap.add_argument(
        "--impara",
        action="store_true",
        help="redo the weights from the labelled training window as a new version",
    )
    ap.add_argument(
        "--misura", action="store_true", help="measure warm/cold/gold and print, without writing"
    )
    args = ap.parse_args()
    regs, cmap = carica_regs()
    sigs = carica_segnali()
    conf = carica_conferme()
    if args.misura:
        print(json.dumps(misura(regs, sigs, cmap, conf), ensure_ascii=False, indent=1))
        return 0
    pesi = leggi_pesi()
    if (
        args.impara
        or not pesi
        or not pesi.get("owner")
        or pesi.get("addestramento", {}).get("fronti") != fronti_presenti()
    ):
        nuovi = impara_pesi(regs, sigs, cmap, conf)
        nuovi["owner"] = impara_owner(regs, sigs)
        nuovi["taratura"] = taratura_da(raccogli(regs, sigs, cmap, nuovi, _test(regs))) | {
            "come": "Platt on the logit of the raw confidence, separated for proposals of you and of other people, on the held-out silver items "
            "of the test window, warm and cold case together"
        }
        pesi = salva_pesi(
            nuovi,
            F(
                f"argento della finestra di addestramento + conferme {_titolare.T.it.di}; esclusioni morbide; fiducia tarata; "
                f"{_titolare.T.it.nome} per registrazione (stile, durata, voce) imparato sulle registrazioni complete lug-ott",
                f"training-window silver + confirmations by {_titolare.T.en.nome}; soft exclusions; calibrated confidence; "
                f"{_titolare.T.en.nome} per recording (style, length, voice) learned on the complete Jul-Oct recordings",
            ),
        )
        print(
            f"weights version {pesi['versione']} ({len(pesi['colonne'])} groups, fronts {pesi['addestramento']['fronti']})"
        )
    voci = proposte_tutte(regs, sigs, cmap, pesi, conf)
    p = scrivi_proposte(voci, pesi)
    scrivi_vista(voci, regs)
    doc = json.loads(p.read_text())
    print(json.dumps(doc["riepilogo"], ensure_ascii=False))
    print(f"written {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

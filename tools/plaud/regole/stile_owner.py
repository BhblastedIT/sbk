#!/usr/bin/env python3
""






















from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools.plaud.regole.nomi import PROV_PLAUD_O_TITOLARE  # noqa: E402
from tools.plaud.regole.r2_testo import registrazioni_valide  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
QUADRO = DATA / "plaud" / "quadro"
USCITA = QUADRO / "segnali" / "stile.jsonl"
META = QUADRO / "stile-meta.json"

REGOLA = "R2-40"
TOK = re.compile(r"[a-zà-ÿ']+|\?")
PEZZO, MIN_PEZZO, MIN_PAROLE, MAX_PEZZI_ADD, MAX_PEZZI_VOTO = 150, 60, 25, 20, 40
RITIRO = 2
PIEGHE = 5
MIN_MS_ADD = 20_000


def parole(testi: list[str]) -> list[str]:
    out: list[str] = []
    for t in testi:
        out.extend(TOK.findall(t.lower().replace("’", "'")))
    return out


def pezzi(testi: list[str], seme: str = "", cap: int | None = MAX_PEZZI_ADD) -> list[str]:
    w = parole(testi)
    ps = [w[i : i + PEZZO] for i in range(0, len(w), PEZZO)]
    ps = [p for p in ps if len(p) >= MIN_PEZZO] or ([w] if len(w) >= MIN_PAROLE else [])
    if cap and len(ps) > cap:
        ps = random.Random(seme).sample(ps, cap)
    return [" ".join(p) for p in ps]


def piega(fid: str) -> int:
    return int(hashlib.sha1(fid.encode()).hexdigest(), 16) % PIEGHE


def etichette() -> tuple[dict[str, dict[str, str]], set[str]]:
    ""

    q = json.loads((QUADRO / "quadro.json").read_text())
    arg: dict[str, dict[str, str]] = {}
    for r in q["registrazioni"]:
        m = {}
        for v in r["voci"]:
            if v["provenienza"] not in (PROV_PLAUD_O_TITOLARE, "Owner") or v["livello"] in (
                "sospetto",
                "smentito",
            ):
                continue
            if v["classe"] == "owner":
                m[v["voce"]] = "owner"
            elif v["classe"] == "nome":
                m[v["voce"]] = "altro"
        if m:
            arg[r["id"]] = m
    from tools.plaud import pl_conferme


    con_oro = pl_conferme.con_risposta(p=QUADRO / "conferme-owner.jsonl")
    return arg, con_oro


def voci() -> list[dict]:
    out = []
    for fid, _meta, p in registrazioni_valide():
        try:
            segs = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(segs, list):
            continue
        per: dict[str, dict] = defaultdict(lambda: {"t": [], "ms": 0})
        for s in segs:
            if not isinstance(s, dict):
                continue
            c = per[s.get("original_speaker") or s.get("speaker") or "?"]
            c["t"].append((s.get("content") or "").strip())
            try:
                c["ms"] += max(0, int(s.get("end_time") or 0) - int(s.get("start_time") or 0))
            except (TypeError, ValueError):
                pass
        for slot, c in per.items():
            out.append({"fid": fid, "slot": slot, "testo": c["t"], "ms": c["ms"]})
    return out


def _modello(X: list[str], y: list[int]):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_df=0.9, sublinear_tf=True, token_pattern=r"[^ ]+",
                          max_features=60000)
    clf = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced").fit(
        vec.fit_transform(X), y
    )
    return vec, clf


def addestra(V: list[dict], esclusa: int | None):
    X, y = [], []
    for v in V:
        if not v.get("lab") or v["in_oro"] or v["ms"] < MIN_MS_ADD:
            continue
        if esclusa is not None and piega(v["fid"]) == esclusa:
            continue
        for p in pezzi(v["testo"], seme=v["fid"] + v["slot"]):
            X.append(p)
            y.append(1 if v["lab"] == "owner" else 0)
    return _modello(X, y)


def vota(vec, clf, v: dict) -> tuple[float, float, int] | None:
    ""
    ps = pezzi(v["testo"], seme=v["fid"] + v["slot"], cap=MAX_PEZZI_VOTO)
    if not ps:
        return None
    d = clf.decision_function(vec.transform(ps))
    return float(np.mean(d)), float(np.sum(d)), len(ps)


def platt(xs: list[float], ys: list[int], passi: int = 4000) -> dict:
    z, y = np.array(xs), np.array(ys, float)
    a, b = 1.0, 0.0
    for _ in range(passi):
        p = 1 / (1 + np.exp(-(a * z + b)))
        g = p - y
        a -= 0.05 * float((g * z).mean())
        b -= 0.05 * float(g.mean())
    return {"a": round(a, 4), "b": round(b, 4), "n": len(xs)}


def calcola() -> dict:

    from sb_lingua import F
    from titolare import T as _T

    arg, con_oro = etichette()
    V = voci()
    for v in V:
        v["lab"] = arg.get(v["fid"], {}).get(v["slot"])
        v["in_oro"] = v["fid"] in con_oro
    punti: dict[tuple[str, str], tuple[float, float, int, str]] = {}
    con_et = {v["fid"] for v in V if v["lab"] and not v["in_oro"]}
    for f in range(PIEGHE):
        vec, clf = addestra(V, f)
        for v in V:
            if v["fid"] in con_et and piega(v["fid"]) == f:
                s = vota(vec, clf, v)
                if s:
                    punti[(v["fid"], v["slot"])] = (*s, "fuori piega")
    vec, clf = addestra(V, None)
    for v in V:
        if v["fid"] not in con_et:
            s = vota(vec, clf, v)
            if s:
                punti[(v["fid"], v["slot"])] = (*s, "modello intero")

    xs, ys = [], []
    for v in V:
        k = (v["fid"], v["slot"])
        if v["lab"] and k in punti and punti[k][3] == "fuori piega":
            xs.append(punti[k][1] / (punti[k][2] + RITIRO))
            ys.append(1 if v["lab"] == "owner" else 0)
    cal = platt(xs, ys)

    per: dict[str, list] = defaultdict(list)
    for v in V:
        k = (v["fid"], v["slot"])
        if v["lab"] and k in punti and punti[k][3] == "fuori piega":
            per[v["fid"]].append((punti[k][0], v["lab"] == "owner"))
    prove = [vv for vv in per.values() if any(s for _, s in vv) and not all(s for _, s in vv)]
    giuste = sum(1 for vv in prove if max(vv)[1])
    USCITA.parent.mkdir(parents=True, exist_ok=True)
    tmp = USCITA.with_suffix(".tmp")
    with tmp.open("w") as fh:
        for (fid, slot), (media, somma, n, fonte) in sorted(punti.items()):
            p = 1 / (1 + math.exp(-(cal["a"] * somma / (n + RITIRO) + cal["b"])))
            fh.write(json.dumps({
                "file_id": fid, "slot": slot, "tipo": "attributo", "regola": REGOLA, "gruppo": "stile",
                "direzione": "a_favore", "forza": 0.0, "punteggio": None,
                "attributo": {"stile_owner": round(media, 4), "p": round(p, 4), "pezzi": n},
                "prova": F(
                f"stile {_T.it.di} nel testo {round(100 * p)}% su {n} pezzi da 150 parole ({fonte})",
                f"{_T.en.Di} style in the text {round(100 * p)}% over {n} chunks of 150 words ({fonte})",
            ),
            }, ensure_ascii=False) + "\n")
    tmp.replace(USCITA)
    meta = {
        "quando": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "voci_con_punteggio": len(punti),
        "voci_di_addestramento": sum(
            1 for v in V if v["lab"] and not v["in_oro"] and v["ms"] >= MIN_MS_ADD
        ),
        "registrazioni_con_conferme_escluse": len(con_oro),
        "taratura": cal,
        "misura_fuori_piega": {"la_voce_piu_da_owner_e_owner": [giuste, len(prove)]},
    }
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    return meta


def main() -> int:
    print(json.dumps(calcola(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

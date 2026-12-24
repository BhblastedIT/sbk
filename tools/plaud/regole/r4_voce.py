#!/usr/bin/env python3
""





























from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools import dati_propri  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[2] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402


from tools import titolare as _titolare  # noqa: E402
from tools.plaud.regole.nomi import PROV_PLAUD_O_TITOLARE  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
PLAUD = DATA / "plaud"
AUDIO = PLAUD / "audio"
IMPRONTE = PLAUD / "embeddings" / "interventi"


TURNI = PLAUD / "embeddings" / "turni"
QUADRO = PLAUD / "quadro"
USCITA = QUADRO / "segnali" / "r4.jsonl"

LIBRERIA_FILE = QUADRO / "libreria.json"


MODELLO_IMPRONTE = "pyannote/wespeaker-voxceleb-resnet34-LM"
VERSIONE_IMPRONTE = 1
REGISTRO = PLAUD / "_speaker_registry.json"
LETTURE = QUADRO / "letture-cieche.json"
OWNER = dati_propri.carica("sb_plaud", "OWNER", "") or F("il proprietario", "the owner")

_PEZZI_OWNER = dati_propri.carica("sb_plaud", "OWNER", "").split() or ["\x00"]
SR = 16000







FASCE_OWNER = [(-1.0, 0.30, -3.5), (0.30, 0.40, -3.5), (0.40, 0.45, -3.0), (0.45, 0.50, -3.0), (0.50, 0.55, -1.9),
             (0.55, 0.60, -1.7), (0.60, 0.70, 2.0), (0.70, 1.01, 3.15)]
SOGLIA_STESSA = 0.70
SOGLIA_MISTA = 0.56

B0, B_LVL, B_LOW = -3.739, -0.695, -2.365
FINESTRA_RIF, LISCIA, MIN_RIF = 60.0, 30.0, 20.0
T_FONDO, T_DUBBIO = 0.9, 0.5
TEL_MID, TEL_LOW = 0.20, 0.15










LIB_MESI_FUORI = ("2026-06", "2026-07", "2026-08")
LIB_OWNER_MAX = 0.50



LIB_ALIAS = dati_propri.carica("r4_voce", "LIB_ALIAS", {})





LIB_CALAMITA_C1 = 0.70
LIB_CALAMITA_VOCI = 10
LIB_CALAMITA_SPORCHE = 0.30
LIB_SPORCA_FONDO, LIB_SPORCA_SECONDI = 0.6, 30.0

LIB_RUBRICA = frozenset(
    {"amica", "amico", "business", "cell", "cellulare", "cfo", "cliente", "collega", "contatto", "ecom", "ecommerce", "fornitore",
     "founder", "lavoro", "legal", "mobile", "numero", "nuova", "nuovo", "nutrizionista", "personale", "pr", "privata",
     "privato", "referente", "ufficio", "work"}
)






LIB_LETTURE = False
LIB_LETTURE_CERTEZZE = ("sicuro", "probabile")
LIB_LETTURE_SECONDI = 30.0
LIB_LETTURE_ORE = 24.0


LIB_LETTURE_FUORI = frozenset(dati_propri.carica("r4_voce", "LIB_LETTURE_FUORI", []))





def trascrizione(file_id: str) -> list[dict] | None:
    from tools.plaud.regole.r2_testo import registrazioni_valide

    for fid, _m, p in registrazioni_valide():
        if fid == file_id:
            return json.loads(p.read_text())
    return None


def decodifica(ogg: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ogg), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.int16)


def scarica(ids: list[str], catena: bool = False) -> tuple[str, str] | None:
    ""



    from tools.plaud import pl_voice_clips as C
    from tools.plaud import pl_write as W

    AUDIO.mkdir(parents=True, exist_ok=True)
    C.CACHE_DIR = AUDIO
    for f in ids:
        if not catena:
            p = C._audio_for(f)
            print(f"{f[:8]} audio {'ok' if p else 'NON scaricato'}")
            continue
        try:
            p, fermo = C.audio_o_fermo(f)

        except Exception as e:  # noqa: BLE001
            fermo = W.plaud_fermo(e)
            if fermo is None:
                raise
            p = None
        print(f"{f[:8]} audio {'ok' if p else 'NON scaricato'}")
        if fermo:
            return fermo


        if p is None and f in C.SENZA_AUDIO_SU_PLAUD:
            print(f"{f[:8]} senza audio su Plaud: le sue voci non si calcolano")
            continue



        if p is None:
            raise W.WriteError(
                f"{f[:8]}: l'audio non è arrivato e Plaud non ha detto perché (risposta, file arrivato a metà)"
            )
    return None


_INF = None


def _inferenza():
    global _INF
    if _INF is None:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import torch
        from pyannote.audio import Inference, Model

        torch.set_num_threads(4)
        _INF = Inference(
            Model.from_pretrained("pyannote/wespeaker-voxceleb-resnet34-LM"), window="whole"
        )
    return _INF


def _testo(v) -> np.ndarray:
    ""
    return np.array(["" if x is None else str(x) for x in v], dtype=str)


def impronte(file_id: str, segs: list[dict], x: np.ndarray) -> dict:
    ""
    p = IMPRONTE / f"{file_id}.npz"
    if p.exists():
        try:
            d = np.load(p)
            return {k: d[k] for k in d.files}
        except ValueError:


            d = np.load(p, allow_pickle=True)
            out = {k: (_testo(d[k]) if d[k].dtype == object else d[k]) for k in d.files}
            np.savez(p, **out)
            return out
    import torch

    inf = _inferenza()
    rows, W = [], []
    for i, s in enumerate(segs):
        a, b = int(s["start_time"]) * SR // 1000, min(int(s["end_time"]) * SR // 1000, len(x))
        if (b - a) / SR < 0.4:
            continue
        if (b - a) / SR > 30:
            m = (a + b) // 2
            a, b = m - 15 * SR, m + 15 * SR
        y = torch.from_numpy(x[a:b].astype(np.float32) / 32768.0).unsqueeze(0)
        with torch.no_grad():
            w = np.asarray(inf({"waveform": y, "sample_rate": SR})).flatten()
        rows.append(
            (
                i,
                s.get("original_speaker") or s.get("speaker"),
                int(s["start_time"]),
                int(s["end_time"]),
            )
        )
        W.append(w / (np.linalg.norm(w) + 1e-9))
    IMPRONTE.mkdir(parents=True, exist_ok=True)
    d = {"idx": np.array([r[0] for r in rows]), "speaker": _testo([r[1] for r in rows]),
         "start": np.array([r[2] for r in rows]), "end": np.array([r[3] for r in rows]),
         "wes": np.stack(W).astype(np.float32) if W else np.zeros((0, 256), np.float32)}
    np.savez(p, **d, modello=np.array(MODELLO_IMPRONTE), versione=np.array(VERSIONE_IMPRONTE))
    return d





def _un(v: np.ndarray) -> np.ndarray:
    return v / (np.linalg.norm(v) + 1e-9)


def centroide(E: np.ndarray, dur: np.ndarray) -> np.ndarray | None:
    m = dur >= 1.0
    if not m.any():
        return None
    w = np.sqrt(np.minimum(dur[m], 10.0))
    return _un((E[m] * w[:, None]).sum(0))


def registro_owner() -> np.ndarray | None:
    if not REGISTRO.exists():
        return None
    reg = json.loads(REGISTRO.read_text())
    vv = []
    for s in reg.get("speakers", []):
        emb = s.get("embeddings")
        if isinstance(emb, str):
            continue
        if _PEZZI_OWNER[-1] in (s.get("speaker_name") or "").lower() and (emb or {}).get("auto"):
            vv.append(_un(np.asarray(emb["auto"], float)))
    return _un(np.mean(vv, 0)) if vv else None


def conferme_nomi() -> dict[str, dict[str, set[str]]]:
    ""
    from tools.plaud import pl_conferme

    out: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))

    for c in pl_conferme.per_voce(p=QUADRO / "conferme-owner.jsonl").values():
        if not c["nome"] or c["voce_mista"]:
            continue
        out[c["nome"].strip().lower()][c["file_id"]].add(c["slot"])
    return out


def conferme_owner() -> dict[str, set[str]]:
    return conferme_nomi().get(OWNER, {})


def impronte_persone(per_reg: dict[str, dict]) -> dict[str, dict[str, np.ndarray]]:
    ""


    out: dict[str, dict[str, np.ndarray]] = {}
    for nome, per_file in conferme_nomi().items():
        if nome == OWNER:
            continue
        for fid, slots in per_file.items():
            d = per_reg.get(fid)
            if d is None:
                continue
            dur = (d["end"] - d["start"]) / 1000
            m = np.isin(d["speaker"], list(slots)) & (dur >= 1.0)
            if m.sum() >= 3:
                out.setdefault(nome, {})[fid] = _un(d["wes"][m].mean(0))
    return out


def nome_libreria(nome: str | None) -> str:
    ""
    from tools.plaud.regole.nomi import norm

    n = norm(nome)
    return LIB_ALIAS.get(n, n)


def di_rubrica(nome: str) -> str | None:
    ""
    return next((t for t in nome.split() if t in LIB_RUBRICA or "&" in t), None)


def smentite_di_owner() -> tuple[set[tuple[str, str, str]], set[tuple[str, str]]]:
    ""


    from tools.plaud import pl_conferme

    smentite: set[tuple[str, str, str]] = set()
    assenti: set[tuple[str, str]] = set()

    for c in pl_conferme.per_voce(p=QUADRO / "conferme-owner.jsonl").values():
        for n in c["non_e_tutti"]:
            smentite.add((c["file_id"], c["slot"], nome_libreria(n)))
        for n in c["non_c_era_tutti"]:
            assenti.add((c["file_id"], nome_libreria(n)))
    return smentite, assenti


def non_persone_di_owner() -> set[tuple[str, str]]:
    ""

    from tools.plaud import pl_conferme

    return {
        (c["file_id"], c["slot"])
        for c in pl_conferme.per_voce(p=QUADRO / "conferme-owner.jsonl").values()
        if c["voce_mista"] or c["non_persona"] or c.get("fondo")
    }


def etichette_libreria(
    fuori: frozenset[str] = frozenset(),
) -> tuple[dict[str, dict[str, set[str]]], dict[str, int]]:
    ""


    out: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    rubrica: dict[str, int] = defaultdict(int)
    smentite, assenti = smentite_di_owner()
    non_persone = non_persone_di_owner()
    q = QUADRO / "quadro.json"
    regs = json.loads(q.read_text()).get("registrazioni", []) if q.exists() else []
    for r in regs:
        if (r.get("data") or "")[:7] in LIB_MESI_FUORI:
            continue
        for v in r.get("voci", []):
            n = nome_libreria(v.get("etichetta"))
            if (v.get("classe") != "nome" or v.get("provenienza") not in (PROV_PLAUD_O_TITOLARE, "Owner")
                    or (v.get("minuti") or 0) < 1 or len(n.split()) < 2):
                continue
            if (r["id"], v["voce"], n) in smentite or (r["id"], n) in assenti:
                continue
            if (r["id"], v["voce"]) in non_persone:
                continue
            if di_rubrica(n):
                rubrica[n] += 1
                continue
            if n not in fuori:
                out[n][r["id"]].add(v["voce"])
    for nome, per_file in conferme_nomi().items():
        n = nome_libreria(nome)
        if n == OWNER or len(n.split()) < 2:
            continue
        for fid, slots in per_file.items():
            out[n][fid] |= slots
    return out, dict(rubrica)


def _non_di_owner(c: np.ndarray | None, owner: np.ndarray | None) -> bool:
    return c is not None and (owner is None or float(c @ owner) < LIB_OWNER_MAX)


def libreria(
    per_reg: dict[str, dict], owner: np.ndarray | None, fuori: frozenset[str] = frozenset()
) -> dict[str, dict[str, np.ndarray]]:
    ""
    out: dict[str, dict[str, np.ndarray]] = {}
    for nome, per_file in etichette_libreria(fuori)[0].items():
        for fid, slots in per_file.items():
            d = per_reg.get(fid)
            if d is None:
                continue
            dur = (d["end"] - d["start"]) / 1000
            m = np.isin(d["speaker"], list(slots)) & (dur >= 1.0)
            if m.sum() < 3:
                continue
            c = centroide(d["wes"][m], dur[m])
            if _non_di_owner(c, owner):
                out.setdefault(nome, {})[fid] = c
    return out


def campioni_tolti(
    per_reg: dict[str, dict], owner: np.ndarray | None, fuori: frozenset[str] = frozenset()
) -> list[dict]:
    ""

    out: list[dict] = []
    smentite, assenti = smentite_di_owner()
    non_persone = non_persone_di_owner()
    q = QUADRO / "quadro.json"
    regs = json.loads(q.read_text()).get("registrazioni", []) if q.exists() else []
    confermati = {
        (f, s) for per in conferme_nomi().values() for f, slots in per.items() for s in slots
    }
    for r in regs:
        if (r.get("data") or "")[:7] in LIB_MESI_FUORI:
            continue
        for v in r.get("voci", []):
            n = nome_libreria(v.get("etichetta"))
            if (v.get("classe") != "nome" or v.get("provenienza") not in (PROV_PLAUD_O_TITOLARE, "Owner")
                    or (v.get("minuti") or 0) < 1 or len(n.split()) < 2):
                continue
            perche = (
                F(f"{_titolare.T.it.Nome} ha detto che non è lui", f"{_titolare.T.en.Nome} said it's not them") if (r["id"], v["voce"], n) in smentite
                else F(f"{_titolare.T.it.Nome} ha detto che non c'era", f"{_titolare.T.en.Nome} said they weren't there") if (r["id"], n) in assenti
                else F(f"{_titolare.T.it.Nome} ha detto voce mista, rumore o fondo", f"{_titolare.T.en.Nome} said it's a mixed voice, noise or background") if (r["id"], v["voce"]) in non_persone
                else f"nome di rubrica per «{di_rubrica(n)}»" if di_rubrica(n)
                else "calamita: attira troppe voci miste o corte" if n in fuori and (r["id"], v["voce"]) not in confermati
                else None
            )
            if perche:
                out.append({"nome": n, "file_id": r["id"], "voce": v["voce"], "perche": perche})
    for nome, per_file in etichette_libreria(fuori)[0].items():
        for fid, slots in per_file.items():
            d = per_reg.get(fid)
            perche = None
            if d is None:
                perche = "audio della registrazione non in cache"
            else:
                dur = (d["end"] - d["start"]) / 1000
                m = np.isin(d["speaker"], list(slots)) & (dur >= 1.0)
                if m.sum() < 3:
                    perche = "fewer than three one-second turns"
                elif not _non_di_owner(centroide(d["wes"][m], dur[m]), owner):
                    perche = f"somiglia alla voce {_titolare.T.it.di}"
            if perche:
                out.append(
                    {
                        "nome": nome,
                        "file_id": fid,
                        "voce": ", ".join(sorted(slots)),
                        "perche": perche,
                    }
                )
    return out


def libreria_letture(
    per_reg: dict[str, dict], owner: np.ndarray | None, lib: dict[str, dict[str, np.ndarray]]
) -> dict[str, dict[str, np.ndarray]]:
    ""

    letture = json.loads(LETTURE.read_text()) if LETTURE.exists() else {}
    smentite, assenti = smentite_di_owner()
    detto = {
        (f, s): nome_libreria(n)
        for n, per in conferme_nomi().items()
        for f, slots in per.items()
        for s in slots
    }
    out: dict[str, dict[str, np.ndarray]] = {}
    for fid, r in letture.items():
        d = per_reg.get(fid)
        if d is None:
            continue
        dur = (d["end"] - d["start"]) / 1000
        buone: dict[str, np.ndarray] = {}
        for slot, v in r.get("voci", {}).items():
            n = nome_libreria(v.get("nome"))
            if (v.get("tipo") != "persona" or v.get("certezza") not in LIB_LETTURE_CERTEZZE or n == OWNER
                    or len(n.split()) < 2 or di_rubrica(n) or n in LIB_LETTURE_FUORI or fid in lib.get(n, {})
                    or (fid, slot, n) in smentite or (fid, n) in assenti
                    or detto.get((fid, slot), n) != n):
                continue
            m = (d["speaker"] == slot) & (dur >= 1.0)
            if m.sum() < 3 or dur[m].sum() < LIB_LETTURE_SECONDI:
                continue
            coer, _ = coerenza(d["wes"][m], dur[m])
            if coer is not None and coer < SOGLIA_MISTA:
                continue
            buone[n] = buone[n] | m if n in buone else m
        for n, m in buone.items():
            c = centroide(d["wes"][m], dur[m])
            if _non_di_owner(c, owner):
                out.setdefault(n, {})[fid] = c
    return out


def inizi_registrazioni() -> dict[str, float]:
    q = QUADRO / "quadro.json"
    regs = json.loads(q.read_text()).get("registrazioni", []) if q.exists() else []
    return {r["id"]: dt.datetime.fromisoformat(r["inizio"]).timestamp() for r in regs if r.get("inizio")}


def confronta_libreria(
    c: np.ndarray,
    fid: str,
    lib: dict[str, dict[str, np.ndarray]],
    letture: dict[str, dict[str, np.ndarray]] | None = None,
    inizi: dict[str, float] | None = None,
) -> dict | None:
    ""

    letture = letture or {}

    def lontana(f2: str) -> bool:
        if not LIB_LETTURE_ORE:
            return True
        t, t2 = (inizi or {}).get(fid), (inizi or {}).get(f2)
        return t is not None and t2 is not None and abs(t - t2) >= LIB_LETTURE_ORE * 3600

    sc = []
    for nome in [*lib, *(n for n in letture if n not in lib)]:
        altre = [v for f2, v in lib.get(nome, {}).items() if f2 != fid]
        altre += [v for f2, v in letture.get(nome, {}).items() if f2 != fid and lontana(f2)]
        if altre:
            sc.append((float(c @ _un(np.mean(altre, 0))), nome, len(altre)))
    if len(sc) < 2:
        return None
    sc.sort(reverse=True)
    return {"primo": sc[0][1], "c1": round(sc[0][0], 3), "c2": round(sc[1][0], 3), "secondo": sc[1][1],
            "registrazioni": sc[0][2]}


def voce_sporca(a: dict) -> bool:
    ""
    return bool(
        a.get("voce_mista")
        or (a.get("fondo") or 0) >= LIB_SPORCA_FONDO
        or (a.get("secondi_con_impronta") or 0) < LIB_SPORCA_SECONDI
    )


def calamite(confronti: list[tuple[dict, dict | None]]) -> dict[str, tuple[int, int]]:
    ""
    attira: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for a, lb in confronti:
        if lb and lb["c1"] >= LIB_CALAMITA_C1:
            attira[lb["primo"]][0] += 1
            attira[lb["primo"]][1] += voce_sporca(a)
    return {n: (v, s) for n, (v, s) in attira.items()
            if v >= LIB_CALAMITA_VOCI and s >= LIB_CALAMITA_SPORCHE * v}


def metti_libreria(
    voci: list[tuple[str, dict, np.ndarray]],
    per_reg: dict[str, dict],
    owner: np.ndarray | None,
    letture: bool | None = None,
) -> dict:
    ""


    letture = LIB_LETTURE if letture is None else letture
    tutta = lib = libreria(per_reg, owner)
    via: dict[str, tuple[int, int, int]] = {}
    passata = 0
    while True:
        passata += 1
        confronti = [confronta_libreria(c, fid, lib) for fid, _a, c in voci]
        trovate = calamite([(a, lb) for (_f, a, _c), lb in zip(voci, confronti, strict=True)])
        nuove = {n: (*x, passata) for n, x in trovate.items() if n not in via}
        if not nuove:
            break
        via |= nuove
        lib = libreria(per_reg, owner, frozenset(via))
    da_letture = libreria_letture(per_reg, owner, lib) if letture else {}
    inizi = inizi_registrazioni() if da_letture else {}
    for (fid, a, c), lb in zip(voci, confronti, strict=True):
        if da_letture:
            lb = confronta_libreria(c, fid, lib, da_letture, inizi)
        a.pop("libreria", None)
        if lb:
            a["libreria"] = lb
    fuori = [
        {"nome": n, "perche": f"calamita, attira {v} voci di cui {s} miste, di fondo o corte (passata {k})",
         "impronte_tolte": len(tutta.get(n, {})) - len(lib.get(n, {})), "impronte_rimaste": len(lib.get(n, {}))}
        for n, (v, s, k) in sorted(via.items(), key=lambda kv: (kv[1][2], -kv[1][0]))
    ]
    fuori += [
        {"nome": n, "perche": f"nome di rubrica per «{di_rubrica(n)}»", "voci_tolte": k}
        for n, k in sorted(etichette_libreria()[1].items())
    ]
    conferme = conferme_nomi()
    voci_di = etichette_libreria(frozenset(via))[0]


    da_conferma = "conferma " + _titolare.T.it.di
    mappa = {
        n: [{"file_id": fid, "voci": sorted((voci_di.get(n) or {}).get(fid) or []),
             "da": da_conferma if fid in (conferme.get(n) or {}) else "etichetta su Plaud"}
            for fid in sorted(lib.get(n) or {})]
        for n in sorted(set(lib))
    }
    mappa_letture = {n: sorted(v) for n, v in sorted(da_letture.items())}
    tolti = campioni_tolti(per_reg, owner, frozenset(via))
    return {"_libreria": {"persone": mappa, "dalle_letture": mappa_letture, "fuori": fuori, "campioni_tolti": tolti},
            "persone_in_libreria": len(set(lib) | set(da_letture)),
            "impronte_in_libreria": sum(len(v) for v in lib.values()) + sum(len(v) for v in da_letture.values()),
            "impronte_dalle_letture": sum(len(v) for v in da_letture.values()),
            "letture_in_libreria": "accese" if letture else "spente",
            "fuori_dalla_libreria": fuori}


def impronta_owner(
    senza: str, per_reg: dict[str, dict], conf: dict[str, set[str]], reg: np.ndarray | None
):
    ""
    E = []
    for fid, slots in conf.items():
        if fid == senza or fid not in per_reg:
            continue
        d = per_reg[fid]
        dur = (d["end"] - d["start"]) / 1000
        for s in slots:
            m = (d["speaker"] == s) & (dur >= 1.0)
            if m.any():
                E.append(d["wes"][m])
    loro = _un(np.concatenate(E).mean(0)) if E else None
    parti = [v for v in (reg, loro) if v is not None]
    return _un(np.mean(parti, 0)) if parti else None


def log_odds_owner(c: float, secondi: float) -> float | None:
    if secondi < 3:
        return None
    lo = next(x for a, b, x in FASCE_OWNER if a <= c < b)
    return lo / 2 if secondi < 10 else lo


def gruppi_stessa(cent: dict[str, np.ndarray]) -> list[list[str]]:
    ""
    slots = sorted(cent)
    gruppi: list[list[str]] = []
    for s in slots:
        for g in gruppi:
            if all(float(cent[s] @ cent[t]) >= SOGLIA_STESSA for t in g):
                g.append(s)
                break
        else:
            gruppi.append([s])
    return [g for g in gruppi if len(g) > 1]


def coerenza(E: np.ndarray, dur: np.ndarray) -> tuple[float | None, int]:
    m = np.where(dur >= 2.0)[0]
    if len(m) < 3:
        return None, len(m)
    tot = E[m].sum(0)
    cs = [float(E[i] @ _un(tot - E[i])) for i in m]
    return float(np.median(cs)), len(m)





def misura_turno(y: np.ndarray) -> dict | None:
    if len(y) < 400 * 20:
        return None
    n = 1 + (len(y) - 400) // 160
    F = y[np.arange(400)[None, :] + 160 * np.arange(n)[:, None]]
    e = 10 * np.log10((F**2).mean(1) + 1e-12)
    sp = F[e >= np.percentile(e, 70)]
    lvl = float(10 * np.log10((10 ** (e[e >= np.percentile(e, 70)] / 10)).mean()))
    S = np.abs(np.fft.rfft(sp * np.hanning(400).astype(np.float32), n=512, axis=1)) ** 2
    fr = np.fft.rfftfreq(512, 1 / SR)
    tot = S[:, (fr >= 80) & (fr <= 4000)].sum() + 1e-20
    return {"lvl": lvl, "low": float(S[:, (fr >= 80) & (fr < 300)].sum() / tot),
            "mid": float(S[:, (fr >= 1000) & (fr < 2500)].sum() / tot)}


def _wq(v: np.ndarray, w: np.ndarray, q: float = 0.5) -> float:
    o = np.argsort(v)
    c = np.cumsum(w[o])
    return float(v[o][np.searchsorted(c, q * c[-1])])


def misure_turni(segs: list[dict], x: np.ndarray) -> list[dict]:
    ""
    out = []
    for s in segs:
        a, b = int(s["start_time"]) * SR // 1000, min(int(s["end_time"]) * SR // 1000, len(x))
        sec = max(0.0, (b - a) / SR)
        m = misura_turno(x[a:b].astype(np.float32) / 32768.0) if sec >= 1.0 else None
        out.append({"t": (a + b) / 2 / SR, "sec": sec, "m": m})
    return out


def turni_in_cache(file_id: str, segs: list[dict]) -> list[dict] | None:
    ""
    p = TURNI / f"{file_id}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    tempi = [[int(s["start_time"]), int(s["end_time"])] for s in segs]
    return d["turni"] if d.get("tempi") == tempi else None


def salva_turni(file_id: str, segs: list[dict], turni: list[dict]) -> None:
    TURNI.mkdir(parents=True, exist_ok=True)
    tempi = [[int(s["start_time"]), int(s["end_time"])] for s in segs]
    tmp = TURNI / f"{file_id}.tmp"
    tmp.write_text(json.dumps({"tempi": tempi, "turni": turni}))
    tmp.replace(TURNI / f"{file_id}.json")


def impronte_in_cache(file_id: str, segs: list[dict]) -> bool:
    ""
    p = IMPRONTE / f"{file_id}.npz"
    if not p.exists():
        return False
    idx = np.load(p)["idx"]
    return not len(idx) or int(idx.max()) < len(segs)


def fondo(segs: list[dict], x: np.ndarray | list[dict]) -> dict[str, dict]:
    ""

    turni = misure_turni(segs, x) if isinstance(x, np.ndarray) else x
    T = []
    for i, (s, tu) in enumerate(zip(segs, turni, strict=True)):
        r = {
            "i": i,
            "slot": s.get("original_speaker") or s.get("speaker") or "",
            "t": tu["t"],
            "sec": tu["sec"],
        }
        m = tu["m"]
        if m:
            r.update(m)
            r["tel"] = m["mid"] >= TEL_MID and m["low"] <= TEL_LOW
        T.append(r)
    L = [r for r in T if "lvl" in r]
    if not L:
        return {}
    t_voce: dict[str, float] = defaultdict(float)
    for r in L:
        if not r["tel"]:
            t_voce[r["slot"]] += r["sec"]
    principali, acc, tot = set(), 0.0, sum(t_voce.values()) or 1.0
    for s, v in sorted(t_voce.items(), key=lambda kv: -kv[1]):
        principali.add(s)
        acc += v
        if acc / tot >= 0.6 or len(principali) >= 3:
            break
    ref = [r for r in L if r["slot"] in principali and not r["tel"]]
    if not ref:
        return {}
    tr = np.array([r["t"] for r in ref])
    lv = np.array([r["lvl"] for r in ref])
    lo = np.array([math.log(r["low"] + 1e-4) for r in ref])
    sc = np.array([r["sec"] for r in ref])
    gl, gb = _wq(lv, sc), _wq(lo, sc)
    for r in L:
        m = (np.abs(tr - r["t"]) <= FINESTRA_RIF) & (np.abs(tr - r["t"]) > 1e-6)
        rl, rb = (_wq(lv[m], sc[m]), _wq(lo[m], sc[m])) if sc[m].sum() >= MIN_RIF else (gl, gb)
        z = B0 + B_LVL * (r["lvl"] - rl) + B_LOW * (math.log(r["low"] + 1e-4) - rb)
        r["p"] = 1 / (1 + math.exp(-z))
    tl = np.array([r["t"] for r in L])
    pl = np.array([r["p"] for r in L])
    wl = np.array([r["sec"] for r in L])
    for r in T:
        m = np.abs(tl - r["t"]) <= LISCIA
        r["p_l"] = float((pl[m] * wl[m]).sum() / wl[m].sum()) if m.any() else 0.0
        r["classe"] = (
            "primo"
            if r.get("tel")
            else ("fondo" if r["p_l"] >= T_FONDO else "dubbio" if r["p_l"] >= T_DUBBIO else "primo")
        )
    i = 0
    while i < len(T):
        if T[i]["classe"] == "primo":
            i += 1
            continue
        j = i
        while j < len(T) and T[j]["classe"] != "primo":
            j += 1
        if any(r["classe"] == "fondo" for r in T[i:j]):
            for r in T[i:j]:
                r["classe"] = "fondo"
        i = j
    out: dict[str, dict] = {}
    for s in {r["slot"] for r in T}:
        rr = [r for r in T if r["slot"] == s]
        tot = sum(r["sec"] for r in rr) or 1e-9
        fr = [r["i"] + 6 for r in rr if r["classe"] == "fondo"]
        out[s] = {"fondo": round(sum(r["sec"] for r in rr if r["classe"] == "fondo") / tot, 3),
                  "dubbio": round(sum(r["sec"] for r in rr if r["classe"] == "dubbio") / tot, 3),
                  "telefono": round(sum(r["sec"] for r in rr if r.get("tel")) / tot, 3),
                  "righe_fondo": [min(fr), max(fr)] if fr else None}
    return out





def audio_di(fid: str, minimo: int | None = None) -> Path | None:
    ""

    from tools.plaud import pl_voice_clips as C

    return C.audio_in_cache(fid, AUDIO, C.MINIMO_IN_CACHE if minimo is None else minimo)


def con_audio() -> list[str]:
    from tools.plaud.pl_voice_clips import ESTENSIONI_AUDIO

    if not AUDIO.exists():
        return []
    return sorted(
        {
            p.name[: -len(p.suffix)]
            for p in AUDIO.iterdir()
            if p.suffix in ESTENSIONI_AUDIO and p.is_file() and p.stat().st_size > 10_000
        }
    )


def con_cache() -> list[str]:
    ""
    turni = {p.stem for p in TURNI.glob("*.json")} if TURNI.exists() else set()
    return (
        sorted(p.stem for p in IMPRONTE.glob("*.npz") if p.stem in turni)
        if IMPRONTE.exists()
        else []
    )


def da_pulire() -> list[tuple[str, int]]:
    ""

    out = []
    for fid in con_audio():
        segs = trascrizione(fid)
        if segs and impronte_in_cache(fid, segs) and turni_in_cache(fid, segs) is not None:
            out.append((fid, audio_di(fid).stat().st_size))
    return out


def pulisci(applica: bool = False) -> dict:
    via = da_pulire()
    if applica:
        for fid, _ in via:
            audio_di(fid).unlink()
    return {"audio_da_togliere" if not applica else "audio_tolti": len(via),
            "gib": round(sum(b for _, b in via) / 2**30, 2), "restano_con_audio": len(con_audio())}


def calcola(ids: list[str] | None = None) -> dict:
    ids = ids or sorted(set(con_audio()) | set(con_cache()))
    conf = conferme_owner()
    reg_owner = registro_owner()
    per_reg, segs_di, fondi = {}, {}, {}
    for fid in ids:
        segs = trascrizione(fid)
        if not segs:
            continue
        turni = turni_in_cache(fid, segs)
        if turni is None or not impronte_in_cache(fid, segs):
            ogg = audio_di(fid, minimo=-1)
            if ogg is None:
                continue
            x = decodifica(ogg)
            per_reg[fid] = impronte(fid, segs, x)
            turni = misure_turni(segs, x)
            salva_turni(fid, segs, turni)
            del x
        else:
            per_reg[fid] = impronte(fid, segs, np.zeros(0, np.int16))
        fondi[fid] = fondo(segs, turni)
        segs_di[fid] = segs
    persone = impronte_persone(per_reg)
    righe = []
    da_confrontare: list[tuple[str, dict, np.ndarray]] = []
    for fid, d in per_reg.items():
        imp = impronta_owner(fid, per_reg, conf, reg_owner)
        dur = (d["end"] - d["start"]) / 1000
        cent, info = {}, {}

        for s in sorted(
            {x.get("original_speaker") or x.get("speaker") or "" for x in segs_di[fid]} - {""}
        ):
            m = d["speaker"] == s
            c = centroide(d["wes"][m], dur[m]) if m.any() else None
            sec = float(dur[m & (dur >= 1.0)].sum()) if m.any() else 0.0
            coer, n2 = coerenza(d["wes"][m], dur[m]) if m.any() else (None, 0)
            a = {
                "secondi_con_impronta": round(sec, 1),
                "coerenza": None if coer is None else round(coer, 3),
            }
            if c is not None:
                cent[s] = c
                if imp is not None:
                    cs = float(c @ imp)
                    a["owner_coseno"] = round(cs, 3)
                    lo = log_odds_owner(cs, sec)
                    if lo is not None:
                        a["owner_logodds"] = lo
            if coer is not None and coer < SOGLIA_MISTA:
                a["voce_mista"] = True
            if c is not None and sec >= 10:
                note = {}
                for nome, per_file in persone.items():
                    altre = [v for f2, v in per_file.items() if f2 != fid]
                    if altre:
                        note[nome] = round(max(float(c @ v) for v in altre), 3)
                if note:
                    a["voci_note"] = note
                if a.get("owner_coseno", 0.0) < LIB_OWNER_MAX:
                    da_confrontare.append((fid, a, c))
            a.update(fondi[fid].get(s, {}))
            info[s] = a
        for g in gruppi_stessa(cent):
            for s in g:
                info[s]["stessa_persona"] = [t for t in g if t != s]
                info[s]["stessa_persona_coseno"] = round(
                    min(float(cent[s] @ cent[t]) for t in g if t != s), 3
                )
        for s, a in info.items():
            prova = []
            if "owner_coseno" in a:
                prova.append(f"somiglianza con la voce {_titolare.T.it.di} {a['owner_coseno']:.2f}")
            if a.get("stessa_persona"):
                prova.append(
                    f"same person as {', '.join(a['stessa_persona'])} ({a['stessa_persona_coseno']:.2f})"
                )
            if a.get("voce_mista"):
                prova.append(f"voce mista (coerenza {a['coerenza']:.2f})")
            if a.get("fondo"):
                prova.append(f"{round(100 * a['fondo'])}% of the time is background voice")
            righe.append({"file_id": fid, "slot": s, "tipo": "attributo", "regola": "R4-voce", "gruppo": "voce",
                          "direzione": "a_favore", "forza": 0.0, "punteggio": None, "attributo": a,
                          "prova": "; ".join(prova) or "impronta vocale calcolata"})

    resoconto = metti_libreria(
        da_confrontare, per_reg, impronta_owner("", per_reg, conf, reg_owner), LIB_LETTURE
    )
    scrivi_libreria(resoconto.pop("_libreria"), resoconto)
    USCITA.parent.mkdir(parents=True, exist_ok=True)
    tmp = USCITA.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe))
    tmp.replace(USCITA)
    return {"registrazioni": len(per_reg), "voci": len(righe), "impronta_registro_plaud": reg_owner is not None,
            "registrazioni_con_voci_di_owner_confermate": len(conf), **resoconto}


def scrivi_libreria(lib: dict, resoconto: dict) -> None:
    ""

    doc = {"scritto": time.strftime("%Y-%m-%dT%H:%M:%S"), "modello": MODELLO_IMPRONTE, "versione": VERSIONE_IMPRONTE,
           **{k: v for k, v in resoconto.items() if k != "fuori_dalla_libreria"}, **lib}
    LIBRERIA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = LIBRERIA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    tmp.replace(LIBRERIA_FILE)


def main() -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "R4 · voice and sound: what the text cannot tell, measured on the recording's audio.",
        )
    )
    ap.add_argument(
        "--scarica",
        nargs="*",
        help="file_id to download first (Plaud 4.0 detail and signed link, read only)",
    )
    ap.add_argument(
        "--pulisci", action="store_true", help="how much audio would be removed, without touching anything"
    )
    ap.add_argument(
        "--applica", action="store_true", help="with --pulisci, really removes the audio already processed"
    )
    ap.add_argument("--dalla-catena", action="store_true",
                    help="launched by the Plaud run in the chain: if Plaud doesn't answer it says so in one line and exits "
                         "75, without computing the voices")
    a = ap.parse_args()
    if a.pulisci:
        print(json.dumps(pulisci(a.applica), ensure_ascii=False))
        return 0
    if a.scarica:


        if fermo := scarica(a.scarica, a.dalla_catena):
            from tools.plaud import pl_write as W

            print(W.riga_plaud_fermo(*fermo), flush=True)
            return W.USCITA_PLAUD_FERMO
    print(json.dumps(calcola(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

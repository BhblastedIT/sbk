#!/usr/bin/env python3
""






















from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools import titolare as _titolare  # noqa: E402
from tools.plaud import pl_conferme as C  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
QUADRO = DATA / "plaud" / "quadro"
RAW = DATA / "plaud" / "raw"
REGISTRO = QUADRO / "verifiche.jsonl"


def _leggi(p: Path, vuoto):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else vuoto


def trascrizioni() -> dict[str, Path]:
    ""
    out = {}
    for t in RAW.glob("*.txt"):
        if t.name.startswith(("_", ".")):
            continue
        with open(t, encoding="utf-8", errors="replace") as fp:
            for _ in range(6):
                riga = fp.readline()
                if riga.startswith("# ID:"):
                    out.setdefault(riga[5:].strip(), t)
                    break
    return out


def gia_sciolte() -> dict[str, dict]:
    ""
    out = {}
    if REGISTRO.exists():
        for r in REGISTRO.read_text(encoding="utf-8").splitlines():
            if r.strip():
                x = json.loads(r)
                out[x["domanda"]] = x
    return out



LAVORO = DATA / "work" / "sbk" / "plaud-speaker"


def gia_verificate(radice: Path | None = None) -> set[str]:
    ""
    radice = radice or LAVORO
    viste: dict[str, set[str]] = defaultdict(set)
    for f in radice.glob("*verifica*/verifiche/*-[AB].json"):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in doc.get("risposte") or []:
            if isinstance(r, dict) and r.get("domanda"):
                viste[r["domanda"]].add(f.stem[-1])
    return {d for d, lati in viste.items() if lati >= {"A", "B"}}


def pacchetti(
    cartella: Path,
    mese: str | None = None,
    quante: int | None = None,
    minuti: float = 0,
    solo: set[str] | None = None,
) -> dict:
    ""

    doc = _leggi(QUADRO / "domande.json", {})
    letture = _leggi(QUADRO / "letture-cieche.json", {})
    fatte = {**gia_sciolte(), **dict.fromkeys(gia_verificate())}
    txt = trascrizioni()
    per: dict[str, list[dict]] = defaultdict(list)
    for d in doc.get("domande") or []:
        if d["id"] in fatte or "main" in (d.get("da") or []):
            continue
        if mese and not str(d.get("quando") or "").startswith(mese):
            continue
        if solo is not None and d["file_id"] not in solo:
            continue
        if (d.get("minuti") or 0) < minuti:
            continue
        per[d["file_id"]].append(d)
    ids = list(per)[:quante] if quante else list(per)
    (cartella / "pacchetti").mkdir(parents=True, exist_ok=True)
    (cartella / "verifiche").mkdir(exist_ok=True)
    scritti, senza = 0, []
    for fid in ids:
        if fid not in txt:
            senza.append(fid)
            continue
        let = letture.get(fid) or {}
        sorgente = let.get("sorgente")
        pk = {
            "file_id": fid,
            "trascrizione": str(txt[fid]),
            "lettura": sorgente if sorgente and Path(sorgente).exists() else None,
            "domande": [{k: d.get(k) for k in ("id", "tipo", "genere", "slot", "domanda", "nome_proposto", "scelte",
                                                "titolo", "quando", "scena", "minuto", "frase")} for d in per[fid]],
        }
        (cartella / "pacchetti" / f"{fid[:8]}.json").write_text(
            json.dumps(pk, ensure_ascii=False, indent=1) + "\n"
        )
        scritti += 1
    return {
        "registrazioni": scritti,
        "domande": sum(len(per[f]) for f in ids if f in txt),
        "senza_trascrizione": senza,
    }


def _chiave(r: dict) -> str:
    ""
    x = r.get("risposta") or {}
    if "voci" in x:
        return "voci:" + "|".join(
            f"{s}={C.norm(n)}" for s, n in sorted((x.get("voci") or {}).items())
        )
    if x.get("dominante"):
        return f"{x.get('slot')}:dominante:{C.norm(x.get('nome'))}"
    if x.get("mista"):
        return f"{x.get('slot')}:mista"
    if x.get("non_persona"):
        return f"{x.get('slot')}:np:{x['non_persona']}"
    return f"{x.get('slot')}:{C.norm(x.get('nome'))}"


def accordo(a: dict | None, b: dict | None) -> bool:
    return bool(
        a and b and a.get("esito") == "sciolta" == b.get("esito")
        and a.get("certezza") == "sicuro" == b.get("certezza") and _chiave(a) == _chiave(b)
    )


def unisci(cartella: Path) -> dict:
    fatte = gia_sciolte()
    conti: Counter = Counter()
    nuove = []
    for pk in sorted((cartella / "pacchetti").glob("*.json")):
        p = json.loads(pk.read_text())
        da = {}
        for lato in "AB":
            f = cartella / "verifiche" / f"{pk.stem}-{lato}.json"
            da[lato] = (
                {r["domanda"]: r for r in (_leggi(f, {}).get("risposte") or [])}
                if f.exists()
                else None
            )
        if da["A"] is None or da["B"] is None:
            conti["pacchetto senza le due verifiche"] += 1
            continue
        for d in p["domande"]:
            a, b = da["A"].get(d["id"]), da["B"].get(d["id"])
            if d["id"] in fatte:
                conti["already resolved"] += 1
            elif accordo(a, b):
                nuove.append({"domanda": d["id"], "file_id": p["file_id"], "slot": d.get("slot"),
                              "risposta": a["risposta"], "prova": [a.get("prova"), b.get("prova")],
                              "cartella": cartella.name})
                conti["resolved by both"] += 1
            else:

                conti["resta per " + _titolare.T.it.nome] += 1
    if nuove:
        with open(REGISTRO, "a", encoding="utf-8") as fp:
            for x in nuove:
                fp.write(json.dumps(x, ensure_ascii=False) + "\n")
    return dict(conti)


def nomi_verificati() -> dict[tuple[str, str], str]:
    ""
    out = {}
    for x in gia_sciolte().values():
        r = x.get("risposta") or {}
        if "voci" in r:
            for s, n in (r.get("voci") or {}).items():
                if n and not C.non_persona(n):
                    out[(x["file_id"], s)] = n
        elif r.get("nome") and r.get("slot") and not r.get("mista") and not r.get("non_persona"):
            out[(x["file_id"], r["slot"])] = r["nome"]
    return out


def dominanti_verificati() -> set[tuple[str, str]]:
    ""


    return {
        (x["file_id"], (x.get("risposta") or {}).get("slot"))
        for x in gia_sciolte().values()
        if (x.get("risposta") or {}).get("dominante") and (x.get("risposta") or {}).get("nome")
    }


def candidati_dominante(
    letture: dict, quadro: list[dict], fatte: set[str], minuti: float = 3
) -> dict[str, list[dict]]:
    ""
    minuti_di = {
        (r["id"], v.get("voce")): v.get("minuti") or 0 for r in quadro for v in r.get("voci") or []
    }
    out: dict[str, list[dict]] = defaultdict(list)
    for fid, let in letture.items():
        for slot, v in (let.get("voci") or {}).items():
            dom = (v.get("dominante") or "").strip()
            did = f"dom-{fid[:8]}-{slot.replace(' ', '')}"
            if (
                v.get("tipo") != "misto"
                or not dom
                or did in fatte
                or minuti_di.get((fid, slot), 0) < minuti
            ):
                continue
            out[fid].append({
                "id": did, "tipo": "dominante", "slot": slot, "nome_proposto": dom,
                "minuto": None, "frase": v.get("chi_lettore") or v.get("nota_m3") or "",
                "domanda": (f"In {slot} is almost all the speech by {dom}? Answer “sciolta” and “sicuro” with "
                            f"{{\"slot\": \"{slot}\", \"nome\": \"{dom}\", \"dominante\": true}} only if the text proves that "
                            "it is them and that the lines of others are very few (less than one in twenty). Otherwise “dubbio”."),
            })
    return out


def pacchetti_dominante(cartella: Path, minuti: float = 3, solo: set[str] | None = None) -> dict:
    ""
    letture = _leggi(QUADRO / "letture-cieche.json", {})
    quadro = (_leggi(QUADRO / "quadro.json", {}) or {}).get("registrazioni") or []
    fatte = set(gia_sciolte()) | set(gia_verificate())
    per = candidati_dominante(letture, quadro, fatte, minuti)
    txt = trascrizioni()
    (cartella / "pacchetti").mkdir(parents=True, exist_ok=True)
    (cartella / "verifiche").mkdir(exist_ok=True)
    scritti, domande, senza = 0, 0, []
    for fid, ds in per.items():
        if solo is not None and fid not in solo:
            continue
        if fid not in txt:
            senza.append(fid)
            continue
        sorgente = (letture.get(fid) or {}).get("sorgente")
        dest = cartella / "pacchetti" / f"{fid[:8]}.json"

        gia = _leggi(dest, {}) if dest.exists() else {}
        visti = {d.get("id") for d in gia.get("domande") or []}
        ds = [*(gia.get("domande") or []), *(d for d in ds if d["id"] not in visti)]
        pk = {"file_id": fid, "trascrizione": str(txt[fid]),
              "lettura": sorgente if sorgente and Path(sorgente).exists() else None, "domande": ds}
        (cartella / "pacchetti" / f"{fid[:8]}.json").write_text(
            json.dumps(pk, ensure_ascii=False, indent=1) + "\n"
        )
        scritti += 1
        domande += len(ds)
    return {"registrazioni": scritti, "domande": domande, "senza_trascrizione": senza}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "The three-way check of the questions before they are asked.",
        )
    )
    ap.add_argument("comando", choices=["pacchetti", "dominanti", "unisci", "stato"])
    ap.add_argument("--cartella", type=Path)
    ap.add_argument("--mese")
    ap.add_argument("--quante", type=int)
    ap.add_argument(
        "--ids",
        type=Path,
        help="a file with one recording id per line, for example the batch's ids.txt",
    )
    ap.add_argument(
        "--minuti", type=float, default=0, help="only the questions on voices of at least this many minutes"
    )
    a = ap.parse_args(argv)
    if a.comando == "dominanti":
        solo = set(a.ids.read_text().split()) if a.ids else None
        print(json.dumps(pacchetti_dominante(a.cartella, a.minuti or 3, solo), ensure_ascii=False))
    elif a.comando == "pacchetti":
        solo = set(a.ids.read_text().split()) if a.ids else None
        print(
            json.dumps(pacchetti(a.cartella, a.mese, a.quante, a.minuti, solo), ensure_ascii=False)
        )
    elif a.comando == "unisci":
        print(json.dumps(unisci(a.cartella), ensure_ascii=False))
    else:
        print(
            json.dumps(
                {"sciolte": len(gia_sciolte()), "nomi": len(nomi_verificati())}, ensure_ascii=False
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

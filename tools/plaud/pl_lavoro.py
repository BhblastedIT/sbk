""

























from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import os
import re
import sys
import unicodedata
from pathlib import Path

_CARTELLA_TOOLS = str(Path(__file__).resolve().parents[2] / "tools")
if _CARTELLA_TOOLS not in sys.path:
    sys.path.append(_CARTELLA_TOOLS)
import dati_propri  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
QUADRO = DATA / "plaud" / "quadro"
OWNER = dati_propri.carica("sb_plaud", "OWNER", "") or F("il proprietario", "the owner")


MINUTI_VOCE = 0.5



MINUTI_MAX_LOTTO = 180


STESSO_MESE = 3
LOTTO = 50

TIPI = (
    "tante persone",
    "niente in calendario",
    "chiamata",
    "evento senza invitati",
    "calendario con invitati",
)

QUOTE = {
    "tante persone": 0.26,
    "niente in calendario": 0.26,
    "chiamata": 0.21,
    "evento senza invitati": 0.17,
    "calendario con invitati": 0.10,
}

CERTEZZE = ("sicuro", "probabile")
STATI = ("nomi su Plaud", "in parte", "letta", "confermata", "da fare", "vuota")


def _leggi(nome: str, vuoto):
    p = QUADRO / nome
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return vuoto


def _scrivi(nome: str, dati) -> None:
    ""
    p = QUADRO / nome
    tmp = p.with_name(f".{nome}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)


def _righe_conferme() -> list[dict]:
    ""
    p = QUADRO / "conferme-owner.jsonl"
    if not p.exists():
        return []
    righe = [json.loads(r) for r in p.read_text(encoding="utf-8").splitlines() if r.strip()]
    ritirate: set[str] = set()
    for r in reversed(righe):
        if r.get("ritira") and r.get("id") not in ritirate:
            ritirate.add(r["ritira"])
    return [
        r for r in righe if r.get("file_id") and not r.get("ritira") and r.get("id") not in ritirate
    ]


def _conferme() -> set[str]:
    ""
    return _pc().con_risposta(p=QUADRO / "conferme-owner.jsonl")


def _pc():
    ""
    try:
        from tools.plaud import pl_conferme
    except ImportError:
        import pl_conferme
    return pl_conferme


def _norm(s: str | None) -> str:
    ""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[._]", " ", s).lower().split())


def risposte_per_voce(righe: list[dict]) -> dict[tuple[str, str], dict]:
    ""

    out: dict[tuple[str, str], dict] = {}
    for r in righe:
        if not r.get("slot") or r.get("non_so"):
            continue
        x = out.setdefault((r["file_id"], r["slot"]), {"nome": "", "fondo": False, "non_e": set()})
        if r.get("nome"):
            x["nome"] = _norm(r["nome"])
            x["non_e"].discard(x["nome"])
            x["fondo"] = False
        if r.get("fondo") or r.get("non_persona"):
            x["nome"], x["fondo"] = "", True
        if r.get("non_e"):
            x["non_e"].add(_norm(r["non_e"]))
            if x["nome"] == _norm(r["non_e"]):
                x["nome"] = ""
    return out


def _risposte_dal_registro() -> dict[tuple[str, str], dict]:
    ""
    out = {}
    for k, c in _pc().per_voce(p=QUADRO / "conferme-owner.jsonl").items():
        out[k] = {"nome": _norm(c["nome"]) if c["nome"] else "", "fondo": bool(c["non_persona"]),
                  "non_e": {_norm(x) for x in c["non_e_tutti"]}}
    return out


def chiusa(r: dict, lettura: dict, risposte: dict[tuple[str, str], dict]) -> bool:
    ""









    for v in r.get("voci") or []:
        if (v.get("minuti") or 0) < MINUTI_VOCE:
            continue
        slot = v.get("voce")
        owner = risposte.get((r["id"], slot)) or {"nome": "", "fondo": False, "non_e": set()}
        if owner["nome"] or owner["fondo"]:
            continue
        letta = (lettura.get("voci") or {}).get(slot) or {}
        if letta.get("tipo") == "fondo":
            continue
        nomi = []
        senza = v.get("minuti_generici") if "minuti_generici" in v else v.get("minuti_senza_nome")
        if v.get("classe") in ("nome", "owner") and (senza or 0) < MINUTI_VOCE:
            nomi.append(v.get("etichetta"))
        if letta.get("tipo") in ("owner", "persona") and letta.get("certezza") in CERTEZZE:
            nomi.append(letta.get("nome"))
        if not any(_norm(n) not in owner["non_e"] for n in nomi):
            return False
    return True


def tipo(r: dict, voci: int) -> str:
    ""
    c = r.get("contesto") or {}
    if voci >= 5:
        return "tante persone"
    if c.get("call") and voci <= 3:
        return "chiamata"
    if not c.get("eventi"):
        return "niente in calendario"
    if not c.get("invitati"):
        return "evento senza invitati"
    return "calendario con invitati"


def stato_registrazioni(
    q: dict, proposte: list[dict], letture: dict, conferme: set[str]
) -> list[dict]:
    ""

    pr: dict[str, dict[str, dict]] = collections.defaultdict(dict)
    for v in proposte:
        pr[v["file_id"]][v["slot"]] = v
    out = []
    for r in q.get("registrazioni") or []:
        fid = r["id"]
        voci = [v for v in r.get("voci") or [] if (v.get("minuti") or 0) >= MINUTI_VOCE]
        senza = [v for v in voci if v.get("classe") not in ("nome", "owner")]
        if fid in letture:
            st = "letta"
        elif fid in conferme:
            st = "confermata"
        elif not voci:
            st = "vuota"
        elif not senza:
            st = "nomi su Plaud"
        elif len(senza) < len(voci):
            st = "in parte"
        else:
            st = "da fare"
        d = 0.0
        for v in senza:
            p = pr[fid].get(v.get("voce"), {})
            if p.get("lane") == "AUTO":
                continue
            d += 1 - float((p.get("proposta") or {}).get("fiducia") or 0)
        out.append(
            {
                "id": fid,
                "data": r.get("data") or "",
                "titolo": r.get("titolo") or "",
                "minuti": r.get("durata_min") or 0,
                "voci": len(voci),
                "senza_nome": len(senza),
                "stato": st,
                "tipo": tipo(r, len(voci)),
                "difficolta": round(d, 2),

                "sostituita": bool(r.get("sostituita_da")) and st not in ("letta", "confermata"),
            }
        )
    return out


def per_mese(righe: list[dict]) -> list[dict]:
    m: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for x in righe:
        if x["data"]:
            m[x["data"][:7]][x["stato"]] += 1
    return [{"mese": k, **{s: m[k].get(s, 0) for s in STATI}} for k in sorted(m)]


def fatica(banco: dict, righe: list[dict]) -> list[dict]:
    ""

    tipi = {x["id"][:8]: x["tipo"] for x in righe}
    c: dict[tuple[str, str], collections.Counter] = collections.defaultdict(collections.Counter)
    for v in ((banco.get("letture") or {}).get("voci")) or []:
        e = v.get("e") or {}
        if e.get("classe") != "nome":
            continue
        chi = "owner" if (v.get("vero") or {}).get("nome") == OWNER else "altri"
        c[(chi, tipi.get(v.get("reg", "")[:8], "?"))][e.get("nome", "astenuto")] += 1
    out = []
    for chi in ("owner", "altri"):
        for t in TIPI:
            n = c.get((chi, t))
            if not n:
                continue
            out.append(
                {
                    "chi": chi,
                    "tipo": t,
                    "giuste": n.get("giusto", 0),
                    "sbagliate": n.get("sbagliato", 0),
                    "senza_nome": n.get("astenuto", 0),
                }
            )
    return out


def _giorno_lettura(x: dict) -> str | None:
    ""
    m = re.match(r"\d{4}-\d\d-\d\d", str(x.get("unito_il") or ""))
    if m:
        return m.group(0)
    m = re.search(r"/(\d{4}-\d\d-\d\d)-", x.get("sorgente") or "")
    return m.group(1) if m else None


def per_giorno(letture: dict, lotti: list[dict]) -> list[dict]:
    ""
    lette = collections.Counter(g for g in (_giorno_lettura(x) for x in letture.values()) if g)
    partite: collections.Counter = collections.Counter()
    for lt in lotti:
        partite[lt["giorno"]] += len(lt["ids"])
    giorni = sorted(set(lette) | set(partite))
    return [{"giorno": g, "lette": lette.get(g, 0), "partite": partite.get(g, 0)} for g in giorni]


def quote(n: int) -> dict[str, int]:
    ""
    q = {t: round(n * k) for t, k in QUOTE.items()}
    while sum(q.values()) > n:
        q[max(q, key=q.get)] -= 1
    while sum(q.values()) < n:
        q[min(q, key=q.get)] += 1
    return q


def lotto(righe: list[dict], n: int = LOTTO, esclusi: set[str] | None = None) -> list[dict]:
    ""
    esclusi = esclusi or set()
    pool = [
        x
        for x in righe
        if x["stato"] in ("da fare", "in parte")
        and x["id"] not in esclusi
        and not x.get("sostituita")
        and (x["minuti"] or 0) <= MINUTI_MAX_LOTTO
    ]
    stesso_mese = max(STESSO_MESE, math.ceil(STESSO_MESE * n / LOTTO))
    scelte: list[dict] = []
    for t, k in quote(n).items():
        mesi: collections.Counter = collections.Counter()
        presi = 0
        for x in sorted(
            (x for x in pool if x["tipo"] == t), key=lambda x: (-x["difficolta"], x["data"])
        ):
            if presi >= k:
                break
            if mesi[x["data"][:7]] >= stesso_mese:
                continue
            mesi[x["data"][:7]] += 1
            scelte.append(x)
            presi += 1
    if len(scelte) < n:
        presi_id = {x["id"] for x in scelte}
        resto = sorted((x for x in pool if x["id"] not in presi_id), key=lambda x: -x["difficolta"])
        scelte += resto[: n - len(scelte)]
    if len(scelte) < n:



        presi_id = {x["id"] for x in scelte}
        plaud = sorted(
            (
                x
                for x in righe
                if x["stato"] == "nomi su Plaud"
                and x["id"] not in esclusi
                and x["id"] not in presi_id
                and not x.get("sostituita")
                and (x["minuti"] or 0) <= MINUTI_MAX_LOTTO
            ),
            key=lambda x: (-x["voci"], x["data"]),
            reverse=False,
        )
        scelte += plaud[: n - len(scelte)]
    return scelte


def _dati() -> dict:
    ""
    q = _leggi("quadro.json", {})
    proposte = (_leggi("proposte.json", {}) or {}).get("voci") or []
    letture = _leggi("letture-cieche.json", {})
    lotti = _leggi("lotti.json", [])
    conferme = _conferme()
    return {
        "quadro": q,
        "letture": letture,
        "lotti": lotti,
        "conferme": conferme,
        "partiti": {i for lt in lotti for i in lt["ids"]},
        "righe": stato_registrazioni(q, proposte, letture, conferme),
    }


def prossimo(n: int = LOTTO, d: dict | None = None) -> list[dict]:
    ""
    d = d or _dati()
    return lotto(d["righe"], n, d["partiti"])


def calcola(oggi: dt.date | None = None) -> dict:
    d = _dati()
    letture, lotti, banco = d["letture"], d["lotti"], _leggi("banco-ultimo.json", {})
    righe = [x for x in d["righe"] if not x["sostituita"]]
    conta = collections.Counter(x["stato"] for x in righe)
    da_fare = [x for x in righe if x["stato"] in ("da fare", "in parte")]
    in_lettura = [
        x
        for x in righe
        if x["id"] in d["partiti"] and x["id"] not in letture and x["id"] not in d["conferme"]
    ]
    per_id = {r["id"]: r for r in d["quadro"].get("registrazioni") or []}
    risposte = _risposte_dal_registro()
    chiuse = [
        x
        for x in righe

        if x["stato"] in ("letta", "confermata")
        and chiusa(per_id[x["id"]], letture.get(x["id"]) or {}, risposte)
    ]

    def minuti(rr: list[dict]) -> int:
        return round(sum(x["minuti"] or 0 for x in rr))

    return {
        "generato": dt.datetime.now().astimezone().isoformat(timespec="minutes")
        if oggi is None
        else oggi.isoformat(),
        "totali": {s: conta.get(s, 0) for s in STATI},
        "in_lettura": len(in_lettura),
        "in_lettura_ids": [x["id"] for x in in_lettura],
        "chiuse": len(chiuse),
        "chiuse_ids": [x["id"] for x in chiuse],
        "minuti": {
            **{s: minuti([x for x in righe if x["stato"] == s]) for s in STATI},
            "in_lettura": minuti(in_lettura),
            "chiuse": minuti(chiuse),
        },


        "su_plaud": {
            "tutte": sum(1 for x in righe if x["voci"] and not x["senza_nome"]),
            "alcune": sum(1 for x in righe if 0 < x["senza_nome"] < x["voci"]),
            "nessuna": sum(1 for x in righe if x["voci"] and x["senza_nome"] == x["voci"]),
        },
        "sostituite": len(d["righe"]) - len(righe),
        "da_fare_per_tipo": {t: sum(1 for x in da_fare if x["tipo"] == t) for t in TIPI},
        "per_mese": per_mese(righe),
        "fatica": fatica(banco, d["righe"]),
        "banco_quando": (banco.get("config") or {}).get("quando") or "",
        "per_giorno": per_giorno(letture, lotti),
        "lotti": [
            {"nome": lt["nome"], "giorno": lt["giorno"], "quante": len(lt["ids"])} for lt in lotti
        ],
        "prossimo_lotto": [
            {k: x[k] for k in ("id", "data", "titolo", "minuti", "voci", "tipo", "difficolta")}
            for x in prossimo(LOTTO, d)
        ],
    }


def perche_non_si_registra(ids: list[str], d: dict) -> list[str]:
    ""
    righe = {x["id"]: x for x in d["righe"]}
    dove = {i: lt["nome"] for lt in d["lotti"] for i in lt["ids"]}
    out = [] if ids else ["the ids file is empty"]
    for i, n in collections.Counter(ids).items():
        if n > 1:
            out.append(f"{i} is written {n} times")
        if i in dove:
            out.append(f"{i} e' gia' nel lotto {dove[i]}")
        if i not in righe:
            out.append(f"{i} non e' nel quadro")
        elif righe[i]["sostituita"]:
            out.append(f"{i} is a long one already cut, its pieces are read")
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description=F(__doc__.split("\n")[0], "The work on the speaker names, in batches.")
    )
    sub = ap.add_subparsers(dest="cmd")
    a_lotto = sub.add_parser("lotto")
    a_lotto.add_argument("--n", type=int, default=50)
    a_reg = sub.add_parser("registra")
    a_reg.add_argument("--ids", required=True, help="file with the full ids separated by spaces")
    a_reg.add_argument("--nome", required=True)
    a = ap.parse_args(argv[1:])
    if a.cmd == "lotto":
        for x in prossimo(a.n):
            print(x["id"], x["data"], round(x["minuti"]), x["tipo"], x["difficolta"], sep="\t")
        return 0
    if a.cmd == "registra":
        d = _dati()
        ids = Path(a.ids).read_text(encoding="utf-8").split()
        if any(lt["nome"] == a.nome for lt in d["lotti"]):
            print(f"the batch {a.nome} already exists", file=sys.stderr)
            return 1
        no = perche_non_si_registra(ids, d)
        if no:
            print(f"{a.nome} not registered:", *no, sep="\n  ", file=sys.stderr)
            return 1
        giorno = dt.date.today().isoformat()
        _scrivi("lotti.json", [*d["lotti"], {"nome": a.nome, "giorno": giorno, "ids": ids}])
        print(f"registrato {a.nome}: {len(ids)} registrazioni")
    out = calcola()
    _scrivi("lavoro.json", out)
    print(f"scritto {QUADRO / 'lavoro.json'}: {out['totali']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

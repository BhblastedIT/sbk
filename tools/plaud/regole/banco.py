#!/usr/bin/env python3
""







































from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from tools.plaud.regole import giudizio as G  # noqa: E402
from tools.plaud.regole.nomi import OWNER_CANONICO, norm  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[2] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

from tools import titolare as _titolare  # noqa: E402

LETTURE = G.QUADRO / "letture-cieche.json"
OWNER = OWNER_CANONICO


TOLTO_DA = (
    "assegnazione",
    "solo_incroci",
    "sotto_tau_owner",
    "ipotesi_diversa",
    "gruppo_di_owner",
    "voce_di_fondo",
)


CONTESA_MIN, CONTESA_NO, CONTESA_SI = 1.0, (0.40, 0.5), (0.60, 0.9)


PIOGGIA_VOCI, PIOGGIA_MEDIANA_MIN, PIOGGIA_COERENZA = 15, 1.5, 0.58


class Ctx:
    def __init__(self, pesi_modo: str, modo: str, v2: bool = True):
        self.G = G
        self.regs, self.cmap = G.carica_regs()
        self.sigs = G.carica_segnali()
        self.conferme = G.carica_conferme()
        self.id2reg = {r["id"]: r for r in self.regs}
        self.pesi_modo = pesi_modo
        self.modo = modo
        self.v2 = v2
        self._pesi: dict = {}
        self._owner = (
            G.impara_owner(self.regs, self.sigs) if v2 else None
        )

    def pesi_per(self, conf_train: dict) -> dict:
        ""
        if self.pesi_modo == "salvati":
            p = dict(G.leggi_pesi())
            if not self.v2:
                p.pop("owner", None)
            return p
        chiave = frozenset(conf_train)
        if chiave not in self._pesi:
            p = G.impara_pesi(self.regs, self.sigs, self.cmap, conf_train)
            if self.v2:
                p["owner"] = self._owner
            p["taratura"] = G.taratura_da(
                G.raccogli(self.regs, self.sigs, self.cmap, p, G._test(self.regs))
            )
            self._pesi[chiave] = p
        return self._pesi[chiave]

    def argomenti_freddo(self, reg: dict) -> dict:
        if self.modo == "freddo":
            return {"nascondi": {v["slot"] for v in reg["voci"]}, "freddo": True}
        return {"nascondi": set(), "freddo": False}


def giudica_oggi(ctx: Ctx, reg: dict, conf_train: dict) -> list[dict]:
    pesi = ctx.pesi_per(conf_train)
    out = []
    for p in G.giudica_registrazione(
        reg, ctx.sigs.get(reg["id"], {}), ctx.cmap, pesi, conf_train, **ctx.argomenti_freddo(reg)
    ):
        pr = p["proposta"]
        out.append(
            {
                "slot": p["slot"],
                "nome": pr["nome"],
                "lane": p["lane"],
                "fiducia": pr["fiducia"],
                "tipo": p.get("tipo"),
                "primi": [x["nome"] for x in pr["primi"]],
                "ipotesi_tolta": p.get("ipotesi_tolta"),
                "q": (p.get("owner") or {}).get("q"),
                "gruppo": p.get("gruppo"),
            }
        )
    return out


def carica_modello(nome: str):
    if nome in ("v1", "v2", "oggi"):
        return None, giudica_oggi
    p = Path(nome).resolve()
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, "prepara", None), mod.giudica





def verita_oro(ctx: Ctx) -> dict[str, dict[str, dict]]:
    ""
    out: dict[str, dict[str, dict]] = defaultdict(dict)
    for (fid, slot), c in ctx.conferme.items():
        nota = (c.get("nota") or "").lower()
        out[fid][slot] = {
            "nome": norm(c["nome"]) if c.get("nome") else None,
            "non_e": norm(c["non_e"]) if c.get("non_e") else None,
            "fondo": bool(c.get("fondo")),
            "misto": "voce mista" in nota or "voce fusa" in nota or bool(c.get("voce_mista")),
        }
    return out


def verita_letture() -> dict[str, dict[str, dict]]:
    d = json.loads(LETTURE.read_text())
    out: dict[str, dict[str, dict]] = {}
    for fid, r in d.items():
        out[fid] = {}
        for slot, v in r["voci"].items():
            forte = v["certezza"] in ("sicuro", "probabile")
            g = {
                "nome": None,
                "non_e": None,
                "fondo": False,
                "misto": False,
                "ignoto": False,
                "debole": not forte,
                "chi": v.get("chi_lettore") or "",
            }
            if v["tipo"] in ("persona", "owner") and forte:
                g["nome"] = v["nome"]
            elif v["tipo"] == "misto":
                g["misto"] = True
                g["dominante"] = v.get("dominante") if forte else None
            elif v["tipo"] == "fondo":
                g["fondo"] = True
            elif v["tipo"] == "ignoto" or (v["tipo"] in ("persona", "owner") and not forte):


                g["ignoto"] = True
                g["non_owner"] = v["tipo"] == "ignoto" and forte
            out[fid][slot] = g
    return out


def verita_argento(ctx: Ctx) -> dict[str, dict[str, dict]]:
    ""

    G = ctx.G
    out: dict[str, dict[str, dict]] = {}
    for i, js in G._test(ctx.regs).items():
        r = ctx.regs[i]
        out[r["id"]] = {
            r["voci"][j]["slot"]: {
                "nome": r["voci"][j]["nome"],
                "non_e": None,
                "fondo": False,
                "misto": False,
            }
            for j in js
        }
    return out


def etichette_a_pioggia(ctx: Ctx) -> dict[str, dict]:
    ""
    per: dict[str, list[dict]] = defaultdict(list)
    for r in ctx.regs:
        sig = ctx.sigs.get(r["id"], {})
        for v in r["voci"]:
            if v["classe"] == "nome":
                co = G.attributi_voce(sig, v["slot"]).get("coerenza")
                per[norm(v["etichetta"])].append({"min": v["min"], "coerenza": co})
    out = {}
    for et, vv in sorted(per.items()):
        cc = [v["coerenza"] for v in vv if v["coerenza"] is not None]
        med = median(v["min"] for v in vv)
        if (
            len(vv) >= PIOGGIA_VOCI
            and med < PIOGGIA_MEDIANA_MIN
            and cc
            and median(cc) < PIOGGIA_COERENZA
        ):
            out[et] = {
                "voci": len(vv),
                "mediana_min": round(med, 2),
                "coerenza": round(median(cc), 3),
            }
    return out





def stesso(a, b) -> bool:
    return G.stesso(a, b)


def perche_tolto(g: dict, p: dict, nome: str | None) -> str | None:
    ""
    primi = p.get("primi") or []
    if not primi or not stesso(primi[0], g["nome"]) or stesso(nome, g["nome"]):
        return None
    if p.get("tipo") == "fondo":
        return "voce_di_fondo"
    if stesso(g["nome"], OWNER) and p.get("q") is not None:
        if p["q"] < G.TAU_OWNER:
            return "sotto_tau_owner"
        if not nome and p.get("gruppo"):
            return "gruppo_di_owner"
    ip = p.get("ipotesi_tolta")
    if ip:
        interi = len(ip.split()) >= 2 and len(g["nome"].split()) >= 2
        return "solo_incroci" if interi and stesso(ip, g["nome"]) else "ipotesi_diversa"
    return "assegnazione"


def contesa(g: dict, minuti: float | None, coseno: float | None, stile: float | None) -> str | None:
    ""
    if coseno is None or stile is None or (minuti or 0) < CONTESA_MIN:
        return None
    if stesso(g.get("nome"), OWNER) and coseno < CONTESA_NO[0] and stile < CONTESA_NO[1]:
        return "the ground truth says it's the owner, voice and style say no"
    if (
        not stesso(g.get("nome") or g.get("dominante"), OWNER)
        and coseno >= CONTESA_SI[0]
        and stile >= CONTESA_SI[1]
    ):
        return "the ground truth says it's not the owner, voice and style say yes"
    return None


def esito_voce(g: dict, p: dict) -> dict:
    ""

    np_ = G.non_persona(p.get("nome"))
    nome = p.get("nome") if np_ or p.get("tipo") not in ("fondo", "misto_senza_nome") else None
    detto = nome if p.get("lane") in ("AUTO", "CONFERMA", "CONFIRM") else None
    e = {"classe": None, "nome": None, "corsia": None}

    def uno(n):
        if g.get("nome") and not g.get("misto"):
            return "giusto" if stesso(n, g["nome"]) else ("astenuto" if not n else "sbagliato")
        if g.get("misto"):
            dom = g.get("nome") or g.get("dominante")
            if not n:
                return "astenuto"
            if G.non_persona(
                n
            ):
                return "altro_nome" if dom else "giusto"
            if dom and stesso(n, dom):
                return "dominante"
            if g.get("non_e") and stesso(n, g["non_e"]):
                return "violato"
            return "altro_nome"
        if g.get("fondo"):
            if not n:
                return "astenuto"
            if G.non_persona(n):
                return "giusto"
            return "violato" if g.get("non_e") and stesso(n, g["non_e"]) else "nome_su_fondo"
        if g.get("non_e"):
            if not n:
                return "astenuto"
            return "violato" if stesso(n, g["non_e"]) else "rispettato"
        return None

    if g.get("nome") and not g.get("misto"):
        e["classe"] = "nome"
    elif g.get("misto"):
        e["classe"] = "misto"
    elif g.get("fondo"):
        e["classe"] = "fondo"
    elif g.get("non_e"):
        e["classe"] = "non_e"
    if e["classe"]:
        e["nome"] = uno(nome)
        e["corsia"] = uno(detto)

    vero_owner = bool(g.get("nome") and stesso(g["nome"], OWNER) and not g.get("misto"))
    non_owner = bool(
        (g.get("nome") and not stesso(g["nome"], OWNER) and not g.get("misto"))
        or (g.get("non_e") and stesso(g["non_e"], OWNER))
        or g.get("fondo")
        or g.get("non_owner")
    )
    e["owner_vero"] = vero_owner
    e["owner_non"] = non_owner
    e["owner_proposto"] = stesso(nome, OWNER)
    e["owner_detto"] = stesso(detto, OWNER)


    primi = p.get("primi") or []
    e["tolto_da"] = perche_tolto(g, p, nome) if e["classe"] == "nome" else None
    e["vero_primo_ma_tolto"] = e["tolto_da"] is not None
    e["vero_fra_candidati"] = bool(
        e["classe"] == "nome" and any(stesso(x, g["nome"]) for x in primi)
    )
    return e


def owner_proposto(righe: list[dict]) -> dict:
    ""
    c: Counter = Counter()
    for r in righe:
        if not r["e"]["owner_proposto"]:
            continue
        g = r["vero"]
        if g.get("misto"):
            domina = stesso(g.get("nome") or g.get("dominante"), OWNER)
            c["miste_domina" if domina else "miste_non_domina"] += 1
        elif g.get("nome"):
            c["pure" if stesso(g["nome"], OWNER) else "altre_persone"] += 1
        elif g.get("ignoto"):
            c["ignote"] += 1
        else:
            c["fondo" if g.get("fondo") else "non_e"] += 1
    chiavi = ("pure", "miste_domina", "miste_non_domina", "ignote", "altre_persone", "fondo", "non_e")
    return {"totale": sum(c.values()), **{k: c[k] for k in chiavi}}


def per_audio(righe: list[dict]) -> dict:
    ""
    out = {}
    for k, si in (("con_audio", True), ("senza_audio", False)):
        rr = [r for r in righe if bool(r.get("audio")) is si]
        nn = Counter(r["e"]["nome"] for r in rr if r["e"]["classe"] == "nome")
        sv = [r for r in rr if r["e"]["owner_vero"]]
        out[k] = {
            "voci": len(rr),
            "registrazioni": len({r.get("reg") for r in rr}),
            "voci_con_nome": sum(nn.values()),
            "giuste": nn["giusto"],
            "sbagliate": nn["sbagliato"],
            "senza_nome": nn["astenuto"],
            "voci_di_owner": len(sv),
            "owner_trovato": sum(r["e"]["owner_proposto"] for r in sv),
        }
    return out


def verita_contesa(righe: list[dict]) -> list[dict]:
    ""
    return [
        {
            "reg": r["reg"],
            "slot": r["slot"],
            "minuti": r["minuti"],
            "verita": r["vero"].get("nome")
            or (
                "mista"
                if r["vero"].get("misto")
                else "fondo"
                if r["vero"].get("fondo")
                else "senza nome"
            ),
            "owner_coseno": r["owner_coseno"],
            "stile_p": r["stile_p"],
            "come": r["contesa"],
        }
        for r in righe
        if r.get("contesa")
    ]


def rumore_a_pioggia(righe: list[dict], pioggia: dict[str, dict]) -> dict:
    ""
    err = [
        r
        for r in righe
        if norm(r["nome"] or "") == "rumore"
        and r["vero"].get("nome")
        and not r["vero"].get("misto")
        and not stesso(r["vero"]["nome"], OWNER)
    ]
    su = Counter(r.get("etichetta") for r in err if r.get("etichetta") in pioggia)
    return {
        "rumore_su_persona": len(err),
        "su_etichetta_a_pioggia": sum(su.values()),
        "per_etichetta": dict(su),
        "etichette": pioggia,
    }


def riassunto(righe: list[dict]) -> dict:
    out: dict = {}
    for classe in ("nome", "non_e", "fondo", "misto"):
        rr = [r for r in righe if r["e"]["classe"] == classe]
        out[classe] = {
            "voci": len(rr),
            "vista_nome": dict(Counter(r["e"]["nome"] for r in rr)),
            "vista_corsia": dict(Counter(r["e"]["corsia"] for r in rr)),
        }
    sv = [r for r in righe if r["e"]["owner_vero"]]
    sn = [r for r in righe if r["e"]["owner_non"]]
    out["owner"] = {
        "voci_di_owner": len(sv),
        "trovato": sum(r["e"]["owner_proposto"] for r in sv),
        "trovato_e_detto": sum(r["e"]["owner_detto"] for r in sv),
        "voci_non_di_owner": len(sn),
        "messo_dove_non_e": sum(r["e"]["owner_proposto"] for r in sn),
        "messo_dove_non_e_e_detto": sum(r["e"]["owner_detto"] for r in sn),
    }
    out["owner_proposto"] = owner_proposto(righe)
    out["audio"] = per_audio(righe)

    out["non_e_violati"] = sum(r["e"]["nome"] == "violato" for r in righe)
    corsie: dict = {}
    for r in righe:
        if not r["e"]["classe"]:
            continue
        c = corsie.setdefault(r["lane"] or "-", Counter())
        c["voci"] += 1
        c[r["e"]["nome"] or "-"] += 1
    out["corsie"] = {k: dict(v) for k, v in sorted(corsie.items())}

    npc: Counter = Counter()
    for r in righe:
        if not G.non_persona(r["nome"]):
            continue
        g = r["vero"]
        if g.get("fondo"):
            k = "fondo"
        elif g.get("misto"):
            k = "misto con chi domina" if (g.get("dominante") or g.get("nome")) else "misto"
        elif g.get("nome"):
            k = "Owner" if stesso(g["nome"], OWNER) else "person with a name"
        elif g.get("ignoto"):
            chi = (g.get("chi") or "").lower()
            k = (
                "unknown, a waiter for the reader"
                if ("camerier" in chi or "personale del" in chi)
                else "ignoto"
            )
        elif g.get("non_e"):
            k = "non e'"
        else:
            k = "altro"
        npc[f"{norm(r['nome'])} su {k}"] += 1
    out["non_persona"] = dict(sorted(npc.items()))
    rn = [r for r in righe if r["e"]["classe"] == "nome"]
    out["assegnazione"] = {
        "voci_con_nome": len(rn),
        "vero_fra_i_primi_4": sum(r["e"]["vero_fra_candidati"] for r in rn),
        "vero_primo_ma_tolto": sum(r["e"]["vero_primo_ma_tolto"] for r in rn),
        "tolto_da": {k: sum(r["e"]["tolto_da"] == k for r in rn) for k in TOLTO_DA},
    }
    return out


def gira(ctx: Ctx, giudica, verita: dict[str, dict[str, dict]], etichetta: str) -> list[dict]:
    righe = []
    for fid in sorted(verita):
        reg = ctx.id2reg.get(fid)
        if not reg:
            print(
                F(
                    f"[{etichetta}] {fid[:8]} non e' nel quadro: salto",
                    f"[{etichetta}] {fid[:8]} is not in the quadro: skipping",
                ),
                file=sys.stderr,
            )
            continue
        conf_train = {k: v for k, v in ctx.conferme.items() if k[0] != fid}
        prop = {p["slot"]: p for p in giudica(ctx, reg, conf_train)}
        for slot, g in verita[fid].items():
            p = prop.get(slot, {"nome": None, "lane": None})
            voce = next((v for v in reg["voci"] if v["slot"] == slot), {})
            minuti = voce.get("min")
            sig = ctx.sigs.get(fid, {})
            av = G.attributi_voce(sig, slot)
            righe.append(
                {
                    "reg": fid[:8],
                    "slot": slot,
                    "minuti": minuti,
                    "vero": g,
                    "nome": p.get("nome"),
                    "lane": p.get("lane"),
                    "tipo": p.get("tipo"),
                    "fiducia": p.get("fiducia"),
                    "primi": (p.get("primi") or [])[:4],
                    "ipotesi_tolta": p.get("ipotesi_tolta"),
                    "etichetta": norm(voce.get("etichetta") or ""),
                    "audio": any(
                        a.get("regola") == "R4-voce" for a in sig.get("attr", {}).get(slot, [])
                    ),
                    "owner_coseno": av.get("owner_coseno"),
                    "stile_p": av.get("stile_p"),
                    "contesa": contesa(g, minuti, av.get("owner_coseno"), av.get("stile_p")),
                    "e": esito_voce(g, p),
                }
            )
    return righe


def stampa(nome: str, s: dict) -> None:


    T = _titolare.T
    print(f"== {nome}")
    for k in ("nome", "non_e", "fondo", "misto"):
        x = s[k]
        if x["voci"]:
            print(
                F(
                    f"  {k:6s} voci {x['voci']:3d} | nome {x['vista_nome']} | corsia {x['vista_corsia']}",
                    f"  {k:6s} voices {x['voci']:3d} | name {x['vista_nome']} | lane {x['vista_corsia']}",
                )
            )
    print(F(f"  non_e violati {s['non_e_violati']}", f"  non_e broken {s['non_e_violati']}"))
    print(F(f"  {T.it.nome.lower():6s} {s['owner']}", f"  {T.en.nome:6s} {s['owner']}"))
    print(
        F(
            f"  {T.it.Nome} proposto {s['owner_proposto']}",
            f"  {T.en.Nome} proposed {s['owner_proposto']}",
        )
    )
    for k in ("con_audio", "senza_audio"):
        print(
            F(
                f"  {k.replace('_', ' ')} {s['audio'][k]}",
                f"  {'with audio' if k == 'con_audio' else 'without audio'} {s['audio'][k]}",
            )
        )
    print(F(f"  corsie {s['corsie']}", f"  lanes {s['corsie']}"))
    print(F(f"  assegn {s['assegnazione']}", f"  assignment {s['assegnazione']}"))
    if s.get("non_persona"):
        print(F(f"  non persona {s['non_persona']}", f"  non-person {s['non_persona']}"))
    if s.get("rumore_a_pioggia"):
        x = s["rumore_a_pioggia"]
        print(
            F(
                f"  Rumore su etichetta a pioggia {x['su_etichetta_a_pioggia']} su {x['rumore_su_persona']} "
                f"{x['per_etichetta']} (non sottratti), etichette {sorted(x['etichette'])}",
                f"  Noise on a scattered label {x['su_etichetta_a_pioggia']} of {x['rumore_su_persona']} "
                f"{x['per_etichetta']} (not subtracted), labels {sorted(x['etichette'])}",
            )
        )
    if "verita_contesa" in s:
        print(
            F(
                f"  verita' contesa {len(s['verita_contesa'])} voci (la verita' non cambia)",
                f"  disputed truth {len(s['verita_contesa'])} voices (the truth does not change)",
            )
        )
        for x in s["verita_contesa"]:
            print(
                F(
                    f"    {x['reg']} {x['slot']} {x['minuti']} min, per il lettore {x['verita']}, coseno "
                    f"{x['owner_coseno']} stile {x['stile_p']}",
                    f"    {x['reg']} {x['slot']} {x['minuti']} min, for the reader {x['verita']}, cosine "
                    f"{x['owner_coseno']} style {x['stile_p']}",
                )
            )


def breve(s: dict | None) -> dict | None:
    ""
    if not s:
        return None
    n, owner = s["nome"], s["owner"]
    detto = {k: v for k, v in n["vista_corsia"].items()}
    return {
        "voci_con_nome": n["voci"],
        "giuste": n["vista_nome"].get("giusto", 0),
        "sbagliate": n["vista_nome"].get("sbagliato", 0),
        "dette_giuste": detto.get("giusto", 0),
        "dette_sbagliate": detto.get("sbagliato", 0) + s["non_e"]["vista_corsia"].get("violato", 0),
        "voci_di_owner": owner["voci_di_owner"],
        "owner_trovato": owner["trovato"],
        "owner_dove_non_e": owner["messo_dove_non_e"],
        "owner_dove_non_e_detto": owner["messo_dove_non_e_e_detto"],
        "fondo": s["fondo"]["voci"],
        "fondo_senza_nome": s["fondo"]["vista_nome"].get("astenuto", 0),
        "non_e_violati": s["non_e_violati"],
    }


def salva_storia(
    modello: str, s_oro: dict, s_let: dict, s_arg: dict | None, quando: str | None = None
) -> Path:
    import datetime as dt

    p = G.QUADRO / "banco-storia.json"
    storia = json.loads(p.read_text()) if p.exists() else []
    storia.append({"quando": quando or dt.datetime.now().astimezone().isoformat(timespec="seconds"), "modello": modello,
                   "oro": breve(s_oro), "letture": breve(s_let), "argento": breve(s_arg)})
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(storia, ensure_ascii=False, indent=1))
    tmp.replace(p)
    return p


def main() -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "Cold measurement bench for the who-speaks model. It writes nothing to Plaud or to the overview.",
        )
    )
    ap.add_argument("--modello", default="v2")
    ap.add_argument("--pesi", choices=("loo", "salvati"), default="loo")
    ap.add_argument("--modo", choices=("freddo", "etichette"), default="freddo")
    ap.add_argument(
        "--argento",
        action="store_true",
        help="adds the third truth (silver Jun-Aug, partial)",
    )
    ap.add_argument("--json", help="writes the voice-by-voice detail in this file")
    ap.add_argument("--storia", action="store_true",
                    help="aggiunge i numeri in ~/.sbk-data/plaud/quadro/banco-storia.json (li legge SecondBrain)")
    a = ap.parse_args()
    ctx = Ctx(a.pesi, a.modo, v2=a.modello != "v1")
    prep, giudica = carica_modello(a.modello)
    if prep:
        prep(ctx)
    oro = gira(ctx, giudica, verita_oro(ctx), "oro")
    let = gira(ctx, giudica, verita_letture(), "letture")
    arg = gira(ctx, giudica, verita_argento(ctx), "argento") if a.argento else []
    s_oro, s_let = riassunto(oro), riassunto(let)
    s_let["verita_contesa"] = verita_contesa(let)
    s_arg = None
    if a.argento:
        s_arg = riassunto(arg)
        s_arg["rumore_a_pioggia"] = rumore_a_pioggia(arg, etichette_a_pioggia(ctx))
    print(
        F(
            f"modello {a.modello} · pesi {a.pesi} · modo {a.modo} · conferme {len(ctx.conferme)} su "
            f"{len({k[0] for k in ctx.conferme})} registrazioni",
            f"model {a.modello} · weights {a.pesi} · mode {a.modo} · confirmations {len(ctx.conferme)} across "
            f"{len({k[0] for k in ctx.conferme})} recordings",
        )
    )
    stampa(
        F(
            f"ORO (conferme {_titolare.T.it.di}, tolte quelle della registrazione)",
            "GOLD (your confirmations, minus those of the recording)",
        ),
        s_oro,
    )
    stampa(
        F(
            "LETTURE CIECHE (seconda verita', separata)",
            "BLIND READINGS (second truth, kept apart)",
        ),
        s_let,
    )
    if a.argento:
        stampa(
            F(
                f"ARGENTO giu-ago (terza verita', di parte: nomi messi da Plaud o {_titolare.T.it.nome})",
                "SILVER Jun-Aug (third truth, partial: names set by Plaud or by you)",
            ),
            s_arg,
        )
    if a.storia:
        salva_storia(a.modello, s_oro, s_let, s_arg)

        (G.QUADRO / "banco-ultimo.json").write_text(
            json.dumps(
                {
                    "config": {
                        **vars(a),
                        "quando": __import__("datetime")
                        .datetime.now()
                        .isoformat(timespec="minutes"),
                    },
                    "letture": {"riassunto": s_let, "voci": let},
                },
                ensure_ascii=False,
                default=str,
            )
        )
    if a.json:
        p = Path(a.json).resolve()
        p.write_text(
            json.dumps(
                {
                    "config": vars(a),
                    "oro": {"riassunto": s_oro, "voci": oro},
                    "letture": {"riassunto": s_let, "voci": let},
                    **({"argento": {"riassunto": s_arg, "voci": arg}} if a.argento else {}),
                },
                ensure_ascii=False,
                indent=1,
                default=str,
            )
        )
        print(F(f"scritto {p}", f"written {p}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

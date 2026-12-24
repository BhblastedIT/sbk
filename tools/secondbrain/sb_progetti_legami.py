#!/usr/bin/env python3
""








































from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys

QUI = os.path.dirname(os.path.abspath(__file__))



if QUI not in sys.path:
    sys.path.insert(0, QUI)



from sb_lingua import Coppie, F, scegli  # noqa: E402
from sb_lingua import lingua as lingua_app


TIPI = ("collega", "scollega", "passo")


VERBI = ("collega", "scollega", "passo", "lavoro", "sessione", "mini", "lega", "ritira-giro")


LEGAMI_PROGETTO = ("dipende_da", "alimenta", "affine", "sostituisce", "nato_da")


LEGAMI_ENTITA = (
    "riguarda",
    "controparte",
    "cliente",
    "partner",
    "fornitore",
    "sponsor",
    "decide",
    "gestisce",
    "ci_lavora",
    "stakeholder",
)


RX_ENTITA = re.compile(r"^[a-z][a-z_]*_[0-9a-z]+$")


RX_CODICE = re.compile(r"^[A-Z]{3}-[1-9]\d*(\.[1-9]\d*){0,2}$")



_PAROLE_LEGAME: Coppie = {
    "dipende_da": (("dipende da", "depends on"), ("blocca", "blocks")),
    "alimenta": (("alimenta", "feeds"), ("è alimentato da", "is fed by")),
    "affine": (("affine a", "related to"), ("affine a", "related to")),
    "sostituisce": (("sostituisce", "replaces"), ("sostituito da", "replaced by")),
    "nato_da": (("nato da", "born from"), ("ha fatto nascere", "gave birth to")),
    "riguarda": (("riguarda", "about"), ("riguarda", "about")),
    "controparte": (("controparte", "counterparty"), ("controparte", "counterparty")),
    "cliente": (("cliente", "client"), ("cliente", "client")),
    "partner": (("partner", "partner"), ("partner", "partner")),
    "fornitore": (("fornitore", "supplier"), ("fornitore", "supplier")),
    "sponsor": (("sponsor", "sponsor"), ("sponsor", "sponsor")),
    "decide": (("decide", "decides"), ("decide", "decides")),
    "gestisce": (("gestisce", "manages"), ("gestisce", "manages")),
    "ci_lavora": (("ci lavora", "works on it"), ("ci lavora", "works on it")),
    "stakeholder": (("stakeholder", "stakeholder"), ("stakeholder", "stakeholder")),
}
PAROLE_LEGAME = {lg: scegli(_PAROLE_LEGAME, lg) for lg in ("it", "en")}


_PAROLE_MINI: Coppie = {
    "progetto": ("Progetto", "Project"),
    "sotto": ("Sotto progetto", "Sub-project"),
    "rif": ("Riferimento", "Reference"),
}
PAROLE_MINI = {lg: scegli(_PAROLE_MINI, lg) for lg in ("it", "en")}


_RISERVATO: Coppie = {"voce": ("un progetto riservato", "a private project")}
RISERVATO = {lg: scegli(_RISERVATO, lg)["voce"] for lg in ("it", "en")}


def _lingua(lingua: str | None = None) -> str:
    v = (lingua or lingua_app()).strip().lower()
    return "en" if v.startswith("en") else "it"





def _sp():
    ""

    m = sys.modules.get("sb_progetti")
    if m is not None:
        return m
    mm = sys.modules.get("__main__")
    if mm is not None and str(getattr(mm, "__file__", "")).endswith("sb_progetti.py"):
        return mm
    if QUI not in sys.path:
        sys.path.insert(0, QUI)
    import sb_progetti  # noqa: PLC0415

    return sb_progetti


def firma(da: str | None, via: str | None, SP) -> str:
    ""


    chi_firma = getattr(SP, "chi_firma", None)
    if callable(chi_firma):
        return chi_firma(da, via, SP.DA_PERSONA)
    if da:
        return da
    if via == getattr(SP, "VIA_APP", "app"):
        return SP.DA_PERSONA
    sid = (os.environ.get("CLAUDE_CODE_SESSION_ID") or "").strip()
    if sid:
        return f"agente sessione {sid[:8]}"
    return SP.DA_PERSONA


def _della_persona(da, SP) -> bool:
    return str(da or "") == SP.DA_PERSONA






def _forte_della_persona(x: dict | None, SP) -> bool:
    ""
    return bool(x) and x.get("forza") == "forte" and _della_persona(x.get("da"), SP)


def _chi_scrive(da, SP) -> str:
    ""
    if _della_persona(da, SP):
        return "persona"
    d = str(da or "")
    if d.startswith("agente sessione") or d.startswith("sessione"):
        return "sessione"
    return "agente"





TIPI_RIGHE = TIPI


def proietta(p: dict, e: dict, P: dict | None = None, SP=None) -> None:
    ""






    persona = getattr(SP, "DA_PERSONA", "la persona") if SP is not None else "la persona"
    c, tipo = e.get("campi") or {}, e.get("tipo")
    collegati = p.setdefault("collegati", [])
    negati = p.setdefault("collegati_negati", [])
    p.setdefault("passi", [])
    if tipo in ("collega", "scollega"):
        coppia = [c.get("verso"), c.get("legame")]
        if not all(coppia):
            return
        collegati[:] = [x for x in collegati if [x["verso"], x["legame"]] != coppia]
        if tipo == "collega":
            collegati.append(
                {
                    "verso": c["verso"],
                    "legame": c["legame"],
                    "forza": "forte" if c.get("forza") == "forte" else "debole",
                    "fonte": c.get("fonte"),
                    "perche": c.get("perche"),
                    "ancora": c.get("ancora"),
                    "da": e.get("da"),
                    "t": e.get("t"),
                    "eid": e.get("eid"),
                }
            )
            if e.get("da") == persona and coppia in negati:
                negati.remove(coppia)
        elif c.get("ritira"):

            if c.get("torna") == "negata":
                if coppia not in negati:
                    negati.append(coppia)
            elif coppia in negati:
                negati.remove(coppia)
        elif e.get("da") == persona and coppia not in negati:
            negati.append(coppia)
    elif tipo == "passo":
        passo = {"eid": e.get("eid"), "t": e.get("t"), "da": e.get("da"), "testo": c.get("testo")}
        for k in ("adesso", "chi", "tappa", "fatta", "fonte"):
            if c.get(k) not in (None, ""):
                passo[k] = c[k]
        p["passi"].append(passo)
        _passo_su_letture(p, e, c)


def proietta_tutto(P: dict, ev: list[dict], SP=None) -> dict:
    ""



    SP = SP or _sp()
    ombre = {pid: {"L": {}} for pid in P}
    toccate: dict[str, set] = {pid: set() for pid in P}
    for p in P.values():
        p["perche_chiavi"] = {}
        p["chi_chiavi"] = {}

    annullati = SP.lotti_annullati(ev) if callable(getattr(SP, "lotti_annullati", None)) else set()
    for e in ev:
        pid, c, tipo = e.get("id"), e.get("campi") or {}, e.get("tipo")
        p = P.get(pid)
        if p is None:
            continue
        if tipo == "legge":
            segno = getattr(SP, "LETTURA_RITIRATA", None)
            for k, v in c.items():
                if segno and isinstance(v, dict) and v.get(segno) is True:
                    ombre[pid]["L"].pop(k, None)
                else:
                    ombre[pid]["L"][k] = v
        elif tipo == "lega":
            if (e.get("lotto") or e.get("eid")) in annullati:
                continue
            for k in c.get("chiavi") or []:
                p["chi_chiavi"][k] = e.get("da")
                if c.get("perche") or c.get("fonte"):
                    voce = {"perche": c.get("perche"), "da": e.get("da"), "t": e.get("t")}


                    if c.get("fonte"):
                        voce["fonte"] = c["fonte"]
                    if e.get("giro"):
                        voce["giro"] = e["giro"]
                    p["perche_chiavi"][k] = voce
        elif tipo in TIPI_RIGHE:
            proietta(ombre[pid], e, P, SP)
            if tipo == "passo":
                if c.get("adesso"):
                    toccate[pid].add("adesso")
                if c.get("tappa") and c.get("fatta"):
                    toccate[pid].add("tappe")
    for pid, p in P.items():
        o = ombre[pid]
        p["collegati"] = o.get("collegati", [])
        p["collegati_negati"] = o.get("collegati_negati", [])
        p["passi"] = o.get("passi", [])
        for k in toccate[pid]:
            if k in o["L"]:
                p.setdefault("L", {})[k] = o["L"][k]
    return P


def _passo_su_letture(p: dict, e: dict, c: dict) -> None:
    L = p.setdefault("L", {})
    fonti = (
        [c["fonte"]]
        if c.get("fonte")
        else [
            F(
                f"passo del registro {str(e.get('eid'))[:8]}",
                f"register step {str(e.get('eid'))[:8]}",
            )
        ]
    )
    if c.get("adesso"):
        chi = str(c.get("chi") or "")
        prima = (L.get("adesso") or {}).get("valore") if isinstance(L.get("adesso"), dict) else None
        altre = [
            x
            for x in (prima if isinstance(prima, list) else [])
            if not (isinstance(x, dict) and str(x.get("chi") or "") == chi)
        ]
        L["adesso"] = {
            "valore": [{"cosa": c["adesso"], "chi": chi}, *altre],
            "letto_il": e.get("t"),
            "fonti": fonti,
            "provenienza": "passo",
        }
    if c.get("tappa") and c.get("fatta"):
        tappe = L.get("tappe")
        valore = tappe.get("valore") if isinstance(tappe, dict) else None
        if not isinstance(valore, list):
            return
        nuove, trovata = [], False
        for t in valore:
            if not trovata and isinstance(t, dict) and _stessa_tappa(c["tappa"], t.get("nome")):
                t = dict(
                    t, stato="fatta", prova=c.get("fonte") or c.get("testo"), presa_il=e.get("t")
                )
                trovata = True
            nuove.append(t)
        if trovata:
            L["tappe"] = dict(tappe, valore=nuove, letto_il=e.get("t"), fonti=fonti)


def _piega(s) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", str(s or "").casefold()).split())


def _stessa_tappa(a, b) -> bool:
    return bool(_piega(a)) and _piega(a) == _piega(b)


def _P(SP, ev: list[dict] | None = None) -> tuple[dict, list[dict]]:
    ev = SP.eventi() if ev is None else ev
    return proietta_tutto(SP.proiezione(ev), ev, SP), ev




_LETTA: dict = {}


def _P_letto(SP) -> dict:
    try:
        f = SP._file()
        st = os.stat(f)
        impronta = (id(SP), f, st.st_mtime_ns, st.st_size)
    except (OSError, AttributeError):
        impronta = None
    if impronta is not None and _LETTA.get("impronta") == impronta:
        return _LETTA["P"]
    P, _ = _P(SP)
    _LETTA.clear()
    if impronta is not None:
        _LETTA.update(impronta=impronta, P=P)
    return P





def codice_di(p: dict) -> str | None:
    ""
    v = p.get("codice")
    if not v:
        s = (p.get("S") or {}).get("codice")
        v = s.get("valore") if isinstance(s, dict) else s
    return str(v) if v and RX_CODICE.match(str(v)) else None


def _contesto(ctx, SP) -> tuple[dict, str, bool]:
    ""

    P = None
    lingua, solo_owner = None, False
    if isinstance(ctx, dict):
        if isinstance(ctx.get("P"), dict):
            P = ctx["P"]
        elif ctx and all(isinstance(v, dict) and "S" in v for v in ctx.values()):
            P = ctx
        lingua = ctx.get("lingua") if isinstance(ctx.get("lingua"), str) else None
        solo_owner = bool(ctx.get("solo_owner")) if P is not ctx else False
    if P is None:
        P = _P_letto(SP)
    elif P and "collegati" not in next(iter(P.values())):
        proietta_tutto(P, SP.eventi(), SP)
    return P, _lingua(lingua), solo_owner


def _kb() -> str | None:
    v = (os.environ.get("SB_KB_ENTITA") or "").strip()
    return os.path.expanduser(v) if v else None


def _scheda_kb(entity_id: str) -> dict | None:
    ""
    base = _kb()
    if not base or not RX_ENTITA.match(entity_id):
        return None
    tipo = entity_id.rsplit("_", 1)[0]
    for cartella in (
        tipo,
        "org" if tipo == "organization" else "organization" if tipo == "org" else tipo,
    ):
        f = os.path.join(base, cartella, f"{entity_id}.json")
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            return d if isinstance(d, dict) else None
        except (OSError, ValueError):
            continue
    return None


def collegati_vista(p: dict, ctx=None, SP=None) -> list[dict]:
    ""


    SP = SP or _sp()
    P, lingua, solo_owner = _contesto(ctx, SP)
    pid = p.get("id")
    if pid not in P:
        return []
    if SP._riservato_su(P, pid) and not solo_owner:
        return []
    parole = PAROLE_LEGAME[lingua]
    kb = _kb()
    out: list[dict] = []

    def da_progetto(q: str) -> dict | None:
        if q not in P:
            return None
        if SP._riservato_su(P, q) and not solo_owner:
            return None
        return {
            "tipo": "progetto",
            "id": q,
            "codice": codice_di(P[q]),
            "nome": P[q].get("nome"),
            "chiuso": SP.stato_s(P[q]).startswith("chiuso:"),
        }

    for x in P[pid].get("collegati") or []:
        tipo, _, valore = str(x["verso"]).partition(":")
        if tipo == "progetto":
            altro = da_progetto(valore)
            if altro is None:
                continue
        elif tipo == "entita":
            anc = x.get("ancora") or {}
            altro = {
                "tipo": "entita",
                "id": valore,
                "nome": anc.get("nome") or valore,
                "tipo_entita": anc.get("tipo") or valore.rsplit("_", 1)[0],
            }
            if kb is not None:
                altro["da_ritrovare"] = _scheda_kb(valore) is None
        else:
            continue
        out.append(
            {
                "verso": "uscita",
                "legame": x["legame"],
                "parola": parole.get(x["legame"], (x["legame"], x["legame"]))[0],
                "chiave_parola": f"legame.{x['legame']}.uscita",
                "forza": x["forza"],
                "fonte": x.get("fonte"),
                "perche": x.get("perche"),
                "chi": _chi_scrive(x.get("da"), SP),
                "t": x.get("t"),
                "altro": altro,
            }
        )
    for q, pq in P.items():
        if q == pid:
            continue
        for x in pq.get("collegati") or []:
            if x["verso"] != f"progetto:{pid}":
                continue
            altro = da_progetto(q)
            if altro is None:
                continue
            out.append(
                {
                    "verso": "entrata",
                    "legame": x["legame"],
                    "parola": parole.get(x["legame"], (x["legame"], x["legame"]))[1],
                    "chiave_parola": f"legame.{x['legame']}.entrata",
                    "forza": x["forza"],
                    "fonte": x.get("fonte"),
                    "perche": x.get("perche"),
                    "chi": _chi_scrive(x.get("da"), SP),
                    "t": x.get("t"),
                    "altro": altro,
                }
            )
    out.sort(key=lambda x: (x["forza"] != "forte", x["verso"], str(x["t"] or "")))
    return out


def passi(p: dict, SP=None) -> list[dict]:
    ""
    SP = SP or _sp()
    if "passi" not in p:
        p = _P_letto(SP).get(p.get("id"), p)
    out = []
    for x in reversed(p.get("passi") or []):
        out.append(
            dict(
                {k: v for k, v in x.items() if k != "eid"}, chi_scrive=_chi_scrive(x.get("da"), SP)
            )
        )
    return out


def _nome_a_vista(P: dict, q: str, lingua: str, SP) -> str:
    return RISERVATO[lingua] if SP._riservato_su(P, q) else str(P[q].get("nome") or "")





def _controlla_annulla_l(ev: list[dict], eid: str | None, pid: str, SP) -> None:
    if not eid:
        return
    riga = next((e for e in ev if e.get("eid") == eid), None)
    lotto = (riga or {}).get("lotto") or eid
    ok = riga is not None and any(
        (e.get("lotto") or e.get("eid")) == lotto
        and e.get("id") == pid
        and e.get("tipo") in TIPI + ("lega",)
        for e in ev
    )
    if not ok:
        raise SP.Errore(
            F(
                "questo gesto non annulla quella riga (un altro progetto o un altro gesto)",
                "this gesture does not undo that row (another project or another gesture)",
            ),
            codice="annulla_non_valido",
        )


def _segna(righe: list[dict], via, gesto, annulla_di) -> None:
    for r in righe:
        if via:
            r["via"] = via
        if gesto:
            r["gesto"] = gesto
        if annulla_di:
            r["annulla_di"] = annulla_di


def _verso_normale(P: dict, verso: str, legame: str, pid: str, SP) -> str:
    tipo, _, valore = str(verso).partition(":")
    if tipo == "progetto":
        if legame not in LEGAMI_PROGETTO:
            raise SP.Errore(
                F(
                    f"fra due progetti il legame è uno di {', '.join(LEGAMI_PROGETTO)}",
                    f"between two projects the link is one of {', '.join(LEGAMI_PROGETTO)}",
                ),
                codice="legame_non_valido",
            )
        q = SP._trova(P, valore)
        if q == pid:
            raise SP.Errore(
                F("un progetto non si collega a se stesso", "a project is not linked to itself"),
                codice="legame_non_valido",
            )
        return f"progetto:{q}"
    if tipo == "entita":
        if legame not in LEGAMI_ENTITA:
            raise SP.Errore(
                F(
                    f"verso una scheda del KB il legame è uno di {', '.join(LEGAMI_ENTITA)}",
                    f"towards a KB card the link is one of {', '.join(LEGAMI_ENTITA)}",
                ),
                codice="legame_non_valido",
            )
        if not RX_ENTITA.match(valore):
            raise SP.Errore(
                F(
                    "una scheda del KB si scrive col suo entity_id, come «entita:person_0000abcd»",
                    "a KB card is written with its entity_id, like “entita:person_0000abcd”",
                ),
                codice="verso_non_valido",
            )
        return f"entita:{valore}"
    raise SP.Errore(
        F(
            "il verso di un legame è «progetto:<id o codice>» oppure «entita:<entity_id>»",
            "the target of a link is “progetto:<id or code>” or “entita:<entity_id>”",
        ),
        codice="verso_non_valido",
    )


def cmd_collega(
    chiave: str,
    verso: str,
    legame: str,
    fonte: str | None,
    *,
    da: str | None = None,
    debole: bool = False,
    forte: bool = False,
    perche: str | None = None,
    nome: str | None = None,
    tipo: str | None = None,
    chiavi: list[str] | None = None,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
    SP=None,
) -> dict:
    ""

    SP = SP or _sp()
    if not str(fonte or "").strip():
        raise SP.Errore(
            F("un legame dice la sua fonte, con --fonte", "a link needs its source, with --fonte"),
            codice="senza_fonte",
        )
    da = firma(da, via, SP)
    persona = _della_persona(da, SP)

    def fai(P, ev):
        proietta_tutto(P, ev, SP)
        pid = SP._trova(P, chiave)
        v = _verso_normale(P, verso, legame, pid, SP)
        _controlla_annulla_l(ev, annulla_di, pid, SP)
        coppia = [v, legame]
        if not persona and coppia in P[pid]["collegati_negati"]:
            raise SP.Errore(
                F(
                    "la persona ha detto che questo legame non c'è",
                    "the person said this link does not exist",
                ),
                codice="negata_dalla_persona",
            )
        forza = "forte" if persona and not debole else "debole"
        prima = next(
            (x for x in P[pid]["collegati"] if x["verso"] == v and x["legame"] == legame), None
        )

        if not persona and _forte_della_persona(prima, SP):
            raise SP.Errore(SP._t("rifiuto.forte_della_persona"), codice="forte_della_persona")
        base = {
            "id": pid,
            "verso": v,
            "legame": legame,
            "forza": forza,
            "prima": {"c_era": prima is not None, "forza": (prima or {}).get("forza")},
        }
        if forte and forza == "debole":
            base["forte_negato"] = F(
                "un legame forte lo scrive solo la persona, quindi è scritto debole",
                "only the person can write a strong link, so it is written as weak",
            )
        if prima is not None and prima["forza"] == forza and prima.get("fonte") == fonte:
            return [], base
        campi = {"verso": v, "legame": legame, "forza": forza, "fonte": fonte}
        if perche:
            campi["perche"] = perche
        if v.startswith("entita:"):
            entita = v.split(":", 1)[1]
            kb = _scheda_kb(entita) or {}
            anc = {
                "nome": nome or kb.get("canonical_name") or kb.get("name"),
                "tipo": tipo or kb.get("entity_type") or entita.rsplit("_", 1)[0],
                "chiavi": list(chiavi or []),
            }
            campi["ancora"] = {k: x for k, x in anc.items() if x}
        righe = [SP.evento("collega", pid, campi, da)]
        _segna(righe, via, gesto, annulla_di)
        if prima is None:
            annulla = ["scollega", pid, v, legame, "--ritira"]
        else:
            annulla = [
                "collega",
                pid,
                v,
                legame,
                "--fonte",
                str(prima.get("fonte") or ""),
                "--debole" if prima["forza"] == "debole" else "--forte",
            ]
        return righe, dict(base, annulla=annulla)

    return _gesto_l("collega", fai, SP, gesto)


def cmd_scollega(
    chiave: str,
    verso: str,
    legame: str,
    *,
    da: str | None = None,
    ritira: bool = False,
    torna: str | None = None,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
    SP=None,
) -> dict:
    ""

    SP = SP or _sp()
    da = firma(da, via, SP)

    def fai(P, ev):
        proietta_tutto(P, ev, SP)
        pid = SP._trova(P, chiave)
        tipo_v, _, valore = str(verso).partition(":")
        v = f"progetto:{SP._trova(P, valore)}" if tipo_v == "progetto" else f"{tipo_v}:{valore}"
        _controlla_annulla_l(ev, annulla_di, pid, SP)
        prima = next(
            (x for x in P[pid]["collegati"] if x["verso"] == v and x["legame"] == legame), None
        )
        negata = [v, legame] in P[pid]["collegati_negati"]

        if not _della_persona(da, SP) and _forte_della_persona(prima, SP):
            raise SP.Errore(SP._t("rifiuto.forte_della_persona"), codice="forte_della_persona")
        base = {"id": pid, "verso": v, "legame": legame, "prima": {"c_era": prima is not None}}
        if prima is None and (negata or ritira) and torna != "negata":
            return [], base
        campi = {"verso": v, "legame": legame}
        if ritira:
            campi["ritira"] = True
            if torna == "negata":
                campi["torna"] = "negata"
        righe = [SP.evento("scollega", pid, campi, da)]
        _segna(righe, via, gesto, annulla_di)
        annulla = None
        if prima is not None:
            annulla = [
                "collega",
                pid,
                v,
                legame,
                "--fonte",
                str(prima.get("fonte") or ""),
                "--debole" if prima["forza"] == "debole" else "--forte",
            ]
        return righe, dict(base, annulla=annulla)

    return _gesto_l("scollega", fai, SP, gesto)


def cmd_passo(
    chiave: str,
    testo: str,
    *,
    adesso: str | None = None,
    chi: str | None = None,
    tappa: str | None = None,
    fatta: bool = False,
    fonte: str | None = None,
    da: str | None = None,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
    SP=None,
) -> dict:
    ""

    SP = SP or _sp()
    if not str(testo or "").strip():
        raise SP.Errore(
            F("un passo dice che cosa è successo", "a step needs to say what happened"),
            codice="passo_vuoto",
        )
    if fatta and not tappa:
        raise SP.Errore(
            F(
                "--fatta vuole il nome della tappa, con --tappa",
                "--fatta needs the stage name, with --tappa",
            ),
            codice="tappa_mancante",
        )
    da = firma(da, via, SP)

    def fai(P, ev):
        proietta_tutto(P, ev, SP)
        pid = SP._trova(P, chiave)
        _controlla_annulla_l(ev, annulla_di, pid, SP)
        campi = {"testo": testo.strip()}
        for k, x in (("adesso", adesso), ("chi", chi), ("tappa", tappa), ("fonte", fonte)):
            if x not in (None, ""):
                campi[k] = x
        if fatta:
            campi["fatta"] = True
        base = {"id": pid, "passo": campi}
        if tappa:
            tappe = (P[pid].get("L") or {}).get("tappe")
            valore = tappe.get("valore") if isinstance(tappe, dict) else None
            base["tappa_trovata"] = any(
                isinstance(t, dict) and _stessa_tappa(tappa, t.get("nome")) for t in valore or []
            )
        righe = [SP.evento("passo", pid, campi, da)]
        _segna(righe, via, gesto, annulla_di)
        return righe, base

    return _gesto_l("passo", fai, SP, gesto)


def _sid(sid: str | None, SP) -> str:
    v = (sid or os.environ.get("CLAUDE_CODE_SESSION_ID") or "").strip()
    if not v:
        raise SP.Errore(
            F(
                "senza --sid e fuori da una sessione di Claude Code non so quale sessione",
                "without --sid and outside a Claude Code session I do not know which session",
            ),
            codice="senza_sessione",
        )
    return v


def cmd_lavoro(
    chiave: str,
    *,
    perche: str | None = None,
    anche: list[str] | None = None,
    sid: str | None = None,
    da: str | None = None,
    via: str | None = None,
    gesto: str | None = None,
    SP=None,
) -> dict:
    ""


    SP = SP or _sp()
    s = _sid(sid, SP)
    k = f"sessione:{s}"
    da = firma(da, via, SP)

    def fai(P, ev):
        proietta_tutto(P, ev, SP)
        pid = SP._trova(P, chiave)
        altri = []
        for c in anche or []:
            q = SP._trova(P, c)
            if q != pid and q not in altri:
                altri.append(q)
        righe: list[dict] = []
        legati: list[dict] = []
        rifiutati: list[dict] = []
        persona = _della_persona(da, SP)

        def vista(q):
            return {
                "id": None if SP._riservato_su(P, q) else q,
                "codice": None if SP._riservato_su(P, q) else codice_di(P[q]),
                "nome": RISERVATO[_lingua()] if SP._riservato_su(P, q) else P[q].get("nome"),
            }

        for q, vuole_forte in [(pid, True), *[(x, False) for x in altri]]:
            p = P[q]
            if not persona and k in p.get("negate_persona", ()):
                rifiutati.append(dict(vista(q), codice_errore="negata_dalla_persona"))
                continue
            forte = vuole_forte
            altrove = SP.forte_su(P, k, fuori_da=q) if forte else []
            if altrove:
                forte = False
            com = SP._com_era(p, k)
            if com == "forte":

                forte = True
            gia = com == ("forte" if forte else "debole")
            perche_prima = (p.get("perche_chiavi") or {}).get(k, {}).get("perche")
            cambia = not gia or bool(perche and perche != perche_prima)
            if cambia:
                campi = {"chiavi": [k], "forti": [k] if forte else []}
                if not forte:
                    campi["deboli"] = [k]
                if perche:
                    campi["perche"] = perche
                righe.append(SP.evento("lega", q, campi, da))
            voce = dict(vista(q), forza="forte" if forte else "debole", cambiato=cambia)
            if vuole_forte and not forte:
                voce["forte_altrove"] = SP._senza_id_interno(altrove)
                voce["nota"] = F(
                    "la sessione lavora già per un altro progetto, quindi è legata debole e lo spostamento lo decide chi "
                    "l'ha legata prima",
                    "the session is already working on another project, so it is linked as weak and the move is decided by whoever "
                    "linked it first",
                )
            legati.append(voce)
        _segna(righe, via, gesto, None)
        return righe, {"id": pid, "sessione": s, "legati": legati, "rifiutati": rifiutati}

    return _gesto_l("lavoro", fai, SP, gesto)


def cmd_sessione(sid: str | None = None, *, calcolo: bool = True, SP=None) -> dict:
    ""

    SP = SP or _sp()
    s = _sid(sid, SP)
    k = f"sessione:{s}"
    P, _ = _P(SP)
    lingua = _lingua()

    def vista(q, forza=None):
        r = SP._riservato_su(P, q)
        out = {
            "id": None if r else q,
            "codice": None if r else codice_di(P[q]),
            "nome": RISERVATO[lingua] if r else P[q].get("nome"),
        }
        if forza:
            out["forza"] = forza
        if not r:
            pc = (P[q].get("perche_chiavi") or {}).get(k)
            if pc:
                out["perche"] = pc.get("perche")
        return out

    scritti = []
    for q, p in P.items():
        if k in p.get("negate", ()):
            continue
        if k in p.get("forti", ()):
            scritti.append(vista(q, "forte"))
        elif k in p.get("chiavi", ()):
            scritti.append(vista(q, "debole"))
    del_registro = SP.progetto_della_sessione(s, P)
    out = {
        "sessione": s,
        "scritto": {
            "progetto": vista(del_registro) if del_registro else None,
            "legami": scritti,
        },
        "calcolato": [],
        "proposta": None,
    }
    if calcolo:
        try:
            _, _, R, _, _ = SP.leggi()
        except SP.Errore as e:
            out["calcolo_guasto"] = str(e)
            R = {"progetti": {}}
        nel_registro = {x["id"] for x in scritti if x["id"]} | {
            q for q in P if k in P[q].get("chiavi", ()) or k in P[q].get("forti", ())
        }
        for q, c in (R.get("progetti") or {}).items():
            sess = c.get("sessioni")
            ids = (
                set(sess)
                if isinstance(sess, dict)
                else {x.get("sessione") or x.get("sid") for x in sess or [] if isinstance(x, dict)}
            )
            if s in ids and q in P and q not in nel_registro:
                out["calcolato"].append(vista(q))
        if not out["scritto"]["progetto"] and out["calcolato"]:

            prima = [x for x in out["calcolato"] if x["id"]]
            if len(prima) == 1:
                out["proposta"] = prima[0]
    return out


def cmd_mini(chiave: str, *, lingua: str | None = None, solo_owner: bool = False, SP=None) -> dict:
    ""




    SP = SP or _sp()
    P, _ = _P(SP)
    pid = SP._trova(P, chiave)
    lg = _lingua(lingua)
    W = PAROLE_MINI[lg]
    if SP._riservato_su(P, pid) and not solo_owner:
        return {
            "data_progetto": "riservato",
            "testo": "",
            "html": '<p class="scheda-progetto" data-progetto="riservato" hidden></p>',
        }
    if not codice_di(P[pid]):
        return {
            "data_progetto": "da-abbinare",
            "testo": "",
            "html": '<p class="scheda-progetto" data-progetto="da-abbinare" hidden></p>',
            "avviso": F(
                "il progetto non ha ancora un codice, quindi la pagina esce da abbinare e senza righe a vista. "
                "Il codice lo dà il giro dei codici, `sb_progetti.py codici --assegna`, poi si rilancia `mini`",
                "the project has no code yet, so the page is marked to be matched and has no visible rows. "
                "The code comes from the code assignment run, `sb_progetti.py codici --assegna`, then `mini` runs again",
            ),
        }
    catena = [pid]
    visti = {pid}
    while P[catena[0]].get("padre") in P and P[catena[0]]["padre"] not in visti:
        catena.insert(0, P[catena[0]]["padre"])
        visti.add(catena[0])
    nomi = [str(P[q].get("nome") or "") for q in catena]
    codice = codice_di(P[pid])
    pezzi_t = [f"{W['progetto']} {nomi[0]}"]
    pezzi_h = [f"{W['progetto']} <b>{html.escape(nomi[0])}</b>"]
    if len(nomi) > 1:
        sotto = " › ".join(nomi[1:])
        pezzi_t.append(f"{W['sotto']} {sotto}")
        pezzi_h.append(f"{W['sotto']} <b>{html.escape(sotto)}</b>")
    pezzi_t.append(f"{W['rif']} {codice}")
    pezzi_h.append(f"{W['rif']} {html.escape(codice)}")
    return {
        "data_progetto": codice,
        "testo": " · ".join(pezzi_t),
        "html": f'<p class="scheda-progetto" data-progetto="{html.escape(codice)}">'
        + " · ".join(pezzi_h)
        + "</p>",
    }


def cmd_lega_perche(
    chiave: str,
    k: str,
    *,
    debole: bool = False,
    perche: str | None = None,
    fonte: str | None = None,
    giro: str | None = None,
    da: str | None = None,
    sposta: bool = False,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
    SP=None,
) -> dict:
    ""







    SP = SP or _sp()
    da = firma(da, via, SP)
    g = {"via": via, "gesto": gesto, "annulla_di": annulla_di}
    perche = str(perche or "").strip() or None
    fonte = str(fonte or "").strip() or None
    giro = str(giro or "").strip() or None
    if giro and not SP.RX_GIRO.match(giro):
        raise SP.Errore(
            F(
                "un id di giro si scrive con lettere, cifre e - _ . :",
                "a run id is written with letters, digits and - _ . :",
            ),
            codice="giro_non_valido",
        )
    if not (perche or fonte or giro):
        return SP.cmd_lega(chiave, k, debole, False, da, sposta=sposta, **g)
    originale = SP.evento

    def con_perche(tipo, pid, campi, *args, **kw):
        if tipo == "lega" and k in (campi.get("chiavi") or []):
            if perche:
                campi = dict(campi, perche=perche)
            if fonte:
                campi = dict(campi, fonte=fonte)
        r = originale(tipo, pid, campi, *args, **kw)
        if giro:
            r["giro"] = giro
        return r

    SP.evento = con_perche
    try:
        return SP.cmd_lega(chiave, k, debole, False, da, sposta=sposta, **g)
    finally:
        SP.evento = originale




DA_RITIRO = "withdrawal by a run (projects engine)"

RIGA_RITIRO = "ritira_giro"


RITIRABILI = ("lega", "slega", "ritira", "legge")
_MANCA = object()


def _forma(p: dict) -> dict:
    ""


    out = {}
    for k, v in p.items():
        if k in ("perche_chiavi", "chi_chiavi"):
            continue
        if isinstance(v, set):
            v = sorted(v)
        out[k] = v
    out["chiavi"] = sorted(p.get("chiavi") or [])
    for k in ("negate", "negate_persona"):
        out[k] = sorted(p.get(k) or ())
    return out


def _riga_verso(SP, pid: str, k: str, stato: str) -> dict:
    ""
    if stato == "forte":
        return SP.evento("lega", pid, {"chiavi": [k], "forti": [k]}, DA_RITIRO)
    campi: dict = {"chiavi": [k]}
    if stato != "assente":
        campi["torna"] = stato
    return SP.evento("ritira", pid, campi, DA_RITIRO)


def cmd_ritira_giro(giro: str, *, da: str | None = None, a_secco: bool = False, SP=None) -> dict:
    ""








    SP = SP or _sp()
    giro = str(giro or "").strip()
    if not SP.RX_GIRO.match(giro):
        raise SP.Errore(
            F(
                "un id di giro si scrive con lettere, cifre e - _ . :",
                "a run id is written with letters, digits and - _ . :",
            ),
            codice="giro_non_valido",
        )
    chiesto_da = firma(da, None, SP)
    with SP._lucchetto():
        ev = SP.eventi()
        del_giro = [e for e in ev if e.get("giro") == giro and e.get("tipo") != RIGA_RITIRO]
        if not del_giro:
            raise SP.Errore(
                F(
                    "nel registro non c'è nessuna riga di questo giro",
                    "the register has no rows from this run",
                ),
                codice="giro_sconosciuto",
            )
        lotti = list(dict.fromkeys(e.get("lotto") or e.get("eid") for e in del_giro))
        annullati = SP.lotti_annullati(ev)
        da_fare = [x for x in lotti if x not in annullati]
        base = {
            "ok": True,
            "fatto": "ritira-giro",
            "giro": giro,
            "lotti": len(lotti),
            "annulla": None,
        }
        if not da_fare:
            return dict(base, cambiato=False, gia_ritirato=True, righe=0)
        altri = sorted({str(e.get("tipo")) for e in del_giro} - set(RITIRABILI))
        if altri:
            raise SP.Errore(
                F(
                    "questo giro ha righe che il ritiro non sa rimettere com'erano",
                    "this run has rows that withdrawing it cannot put back as they were",
                ),
                codice="giro_non_ritirabile",
                tipi=altri,
            )
        P_ora = SP.proiezione(ev)
        P_senza = SP.proiezione([e for e in ev if e.get("giro") != giro])
        chiavi: dict[tuple, None] = {}
        campi: dict[tuple, None] = {}
        for e in del_giro:
            pid, c = e.get("id"), e.get("campi") or {}
            if pid not in P_ora or pid not in P_senza:
                continue
            if e.get("tipo") == "legge":
                for campo in c:
                    campi[(pid, campo)] = None
            else:
                for k in c.get("chiavi") or []:
                    chiavi[(pid, k)] = None
        righe: list[dict] = []
        for pid, k in chiavi:
            voluto, ora = SP._com_era(P_senza[pid], k), SP._com_era(P_ora[pid], k)
            if voluto != ora:
                righe.append(_riga_verso(SP, pid, k, voluto))
        per_lettura: dict[str, dict] = {}
        for pid, campo in campi:
            voluto = P_senza[pid]["L"].get(campo, _MANCA)
            if voluto == P_ora[pid]["L"].get(campo, _MANCA):
                continue
            per_lettura.setdefault(pid, {})[campo] = (
                {SP.LETTURA_RITIRATA: True} if voluto is _MANCA else voluto
            )
        for pid, c in per_lettura.items():
            righe.append(SP.evento("legge", pid, c, DA_RITIRO))
        primo = {}
        for e in del_giro:
            primo.setdefault(e.get("lotto") or e.get("eid"), e)
        for lotto in da_fare:
            e = primo[lotto]
            segno = SP.evento(
                RIGA_RITIRO, e.get("id"), {"giro": giro, "chiesto_da": chiesto_da}, DA_RITIRO
            )
            segno["annulla_di"] = e.get("eid")
            righe.append(segno)
        for r in righe:

            r.pop("giro", None)
            r["ritira_giro"] = giro
        toccati = {pid for pid, _ in chiavi} | {pid for pid, _ in campi}
        P_dopo = SP.proiezione(ev + righe)
        diversi = sorted(
            pid for pid in toccati if _forma(P_dopo.get(pid, {})) != _forma(P_senza.get(pid, {}))
        )
        if diversi:
            raise SP.Errore(
                F(
                    "il ritiro non rimetterebbe il registro com'era senza il giro: non scrivo niente",
                    "withdrawing it would not put the register back as it was without the run: I am not writing "
                    "anything",
                ),
                codice="ritiro_non_esatto",
                progetti=diversi,
            )
        out = dict(
            base,
            cambiato=True,
            righe=len(righe),
            chiavi_rimesse=sum(1 for r in righe if r["tipo"] in ("lega", "ritira")),
            letture_rimesse=sum(len(r["campi"]) for r in righe if r["tipo"] == "legge"),
            progetti=sorted(toccati),
        )
        if a_secco:
            return dict(out, cambiato=False, a_secco=True)
        SP._accoda([righe])
        return out


def _gesto_l(fatto: str, fai, SP, gesto: str | None = None) -> dict:
    ""
    with SP._lucchetto():
        ev = SP.eventi()
        P = SP.proiezione(ev)
        if gesto and any(e.get("gesto") == gesto for e in ev):

            return {
                "ok": True,
                "fatto": fatto,
                "cambiato": False,
                "gia_fatto": True,
                "annulla": None,
            }
        righe, risposta = fai(P, ev)
        if righe:
            SP._accoda([righe])
        out = {"ok": True, "fatto": fatto, "cambiato": bool(righe), "annulla": None}
        out.update(risposta)
        if not righe:
            out["annulla"] = None
        elif out.get("annulla"):
            out["annulla"] = [*out["annulla"], "--annulla-di", righe[0]["eid"]]
        return out





def aggiungi_verbi(sub) -> None:
    ""


    def comuni(s):
        s.add_argument("--da")
        s.add_argument("--via")
        s.add_argument("--gesto")
        s.add_argument("--annulla-di")

    lega = sub.choices.get("lega") if isinstance(getattr(sub, "choices", None), dict) else None
    if lega is None:
        lega = sub.add_parser("lega")
        lega.add_argument("id")
        lega.add_argument("chiave")
        lega.add_argument("--debole", action="store_true")
        lega.add_argument("--sposta", action="store_true")
        comuni(lega)
    for opzione in ("--perche", "--fonte", "--giro"):
        try:
            lega.add_argument(opzione)
        except argparse.ArgumentError:
            pass

    s = sub.add_parser("ritira-giro")
    s.add_argument("giro")
    s.add_argument("--a-secco", action="store_true")
    s.add_argument("--da")

    s = sub.add_parser("collega")
    s.add_argument("id")
    s.add_argument("verso")
    s.add_argument("legame")
    s.add_argument("--fonte")
    s.add_argument("--debole", action="store_true")
    s.add_argument("--forte", action="store_true")
    s.add_argument("--perche")
    s.add_argument("--nome")
    s.add_argument("--tipo")
    s.add_argument("--chiave", action="append", default=[])
    comuni(s)
    s = sub.add_parser("scollega")
    s.add_argument("id")
    s.add_argument("verso")
    s.add_argument("legame")
    s.add_argument("--ritira", action="store_true")
    s.add_argument("--torna")
    comuni(s)
    s = sub.add_parser("passo")
    s.add_argument("id")
    s.add_argument("testo")
    s.add_argument("--adesso")
    s.add_argument("--chi")
    s.add_argument("--tappa")
    s.add_argument("--fatta", action="store_true")
    s.add_argument("--fonte")
    comuni(s)
    s = sub.add_parser("lavoro")
    s.add_argument("id")
    s.add_argument("--perche")
    s.add_argument("--anche", nargs="+", default=[])
    s.add_argument("--sid")
    comuni(s)
    s = sub.add_parser("sessione")
    s.add_argument("--sid")
    s.add_argument("--senza-calcolo", action="store_true")
    s = sub.add_parser("mini")
    s.add_argument("id")
    s.add_argument("--lingua")
    s.add_argument("--solo-owner", action="store_true")


def parser(sub, SP=None) -> None:
    ""
    aggiungi_verbi(sub)


def esegui(a, SP=None) -> dict:
    ""
    SP = SP or _sp()
    if a.verbo == "lega":
        return cmd_lega_perche(
            a.id,
            a.chiave,
            debole=a.debole,
            perche=getattr(a, "perche", None),
            fonte=getattr(a, "fonte", None),
            giro=getattr(a, "giro", None),
            da=firma(getattr(a, "da", None), getattr(a, "via", None), SP),
            sposta=getattr(a, "sposta", False),
            via=getattr(a, "via", None),
            gesto=getattr(a, "gesto", None),
            annulla_di=getattr(a, "annulla_di", None),
            SP=SP,
        )
    g = {
        "via": getattr(a, "via", None),
        "gesto": getattr(a, "gesto", None),
        "da": getattr(a, "da", None),
        "SP": SP,
    }
    if a.verbo == "collega":
        return cmd_collega(
            a.id,
            a.verso,
            a.legame,
            a.fonte,
            debole=a.debole,
            forte=a.forte,
            perche=a.perche,
            nome=a.nome,
            tipo=a.tipo,
            chiavi=a.chiave,
            annulla_di=a.annulla_di,
            **g,
        )
    if a.verbo == "scollega":
        return cmd_scollega(
            a.id, a.verso, a.legame, ritira=a.ritira, torna=a.torna, annulla_di=a.annulla_di, **g
        )
    if a.verbo == "passo":
        return cmd_passo(
            a.id,
            a.testo,
            adesso=a.adesso,
            chi=a.chi,
            tappa=a.tappa,
            fatta=a.fatta,
            fonte=a.fonte,
            annulla_di=a.annulla_di,
            **g,
        )
    if a.verbo == "lavoro":
        return cmd_lavoro(a.id, perche=a.perche, anche=a.anche, sid=a.sid, **g)
    if a.verbo == "sessione":
        return cmd_sessione(a.sid, calcolo=not a.senza_calcolo, SP=SP)
    if a.verbo == "mini":
        return cmd_mini(a.id, lingua=a.lingua, solo_owner=a.solo_owner, SP=SP)
    if a.verbo == "ritira-giro":
        return cmd_ritira_giro(a.giro, da=getattr(a, "da", None), a_secco=a.a_secco, SP=SP)
    raise SP.Errore(F(f"verbo sconosciuto «{a.verbo}»", f"unknown verb “{a.verbo}”"))


def main(argv: list[str] | None = None, SP=None) -> int:
    SP = SP or _sp()
    ap = argparse.ArgumentParser(prog="sb_progetti_legami.py")
    sub = ap.add_subparsers(dest="verbo", required=True)
    aggiungi_verbi(sub)
    a = ap.parse_args(argv)
    try:
        r = esegui(a, SP)
    except SP.Errore as e:
        print(json.dumps(e.come_json(), ensure_ascii=False, default=str))
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=1, allow_nan=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

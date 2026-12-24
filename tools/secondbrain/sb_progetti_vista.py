""























from __future__ import annotations

import os
import re
import sys
from datetime import UTC, date, datetime, timedelta





if os.path.dirname(os.path.realpath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))



from sb_lingua import Coppie, scegli  # noqa: E402
from sb_lingua import lingua as lingua_app




PESI = {"grande": 3, "media": 2, "piccola": 1}

PESO_FIGLIO_SENZA = 3.0

STATI_FATTI = ("fatta", "fatto", "done", "completata", "completato", "finita", "finito")
STATI_IN_CORSO = ("in corso", "in progress", "a metà")

FUORI_DAL_PROGRAMMA = ("annullato", "superato", "unito", "lasciato")

TIPI_MECCANICI = ("task", "commit", "pr", "pagina", "file", "github", "git", "repo")

TASK_IN_ATTESA = ("in_attesa",)
TASK_ASPETTA_TE = ("s-aspetta-te",)

GIORNI_SCADENZA_VICINA = 7

SITUAZIONI = (
    "una_risposta",
    "ti_aspetta",
    "tocca_a_te",
    "fermi_su_te",
    "aspettano_altri",
    "al_lavoro",
    "mossi_24",
    "scadenza_vicina",
    "chiusura_proposta",
    "nessuno_ha_la_mossa",
    "senza_obiettivo_o_tappe",
)



_PAROLE: Coppie = {

    "cammino_titolo": ("Il cammino verso l'obiettivo", "The way to the goal"),
    "cammino_senza_date": (
        "Le tappe sono in ordine, senza date. Il registro non ne ha.",
        "The stages are in order, without dates. The register has none.",
    ),
    "cammino_con_date": (
        "Le date sono quelle scritte nel registro o nelle scadenze dette.",
        "The dates are the ones written in the register or in the stated deadlines.",
    ),
    "cammino_nessuna": (
        "Nessuna tappa scritta. La prossima lettura del progetto le propone.",
        "No stages written. The next reading of the project proposes them.",
    ),
    "cammino_presa_il": ("segnata presa il {giorno}", "marked done on {giorno}"),
    "cammino_entro": ("entro il {giorno}", "by {giorno}"),
    "cammino_oggi": ("oggi", "today"),
    "cammino_obiettivo_manca": ("Obiettivo non ancora scritto", "Goal not written yet"),

    "mosso_12": ("mosso nelle ultime 12 ore", "moved in the last 12 hours"),
    "mosso_24": ("mosso nelle ultime 24 ore", "moved in the last 24 hours"),
    "mosso_no": ("fermo da più di 24 ore", "still for more than 24 hours"),
    "mosso_mai": ("nessuna riga nel registro", "no rows in the register"),
    "mosso_aiuto": ("Si è mosso {ore} ore fa · {cosa}", "It moved {ore} hours ago · {cosa}"),
    "mosso_aiuto_ora": (
        "Si è mosso meno di un'ora fa · {cosa}",
        "It moved less than an hour ago · {cosa}",
    ),
    "mosso_aiuto_uno": ("Si è mosso un'ora fa · {cosa}", "It moved an hour ago · {cosa}"),
    "mosso_tipo_sessione": ("una sessione", "a session"),
    "mosso_tipo_turno": ("una sessione", "a session"),
    "mosso_tipo_detto": ("un tuo gesto", "a gesture of yours"),
    "mosso_tipo_task": ("una task", "a task"),
    "mosso_tipo_commit": ("un commit", "a commit"),
    "mosso_tipo_pr": ("una PR", "a PR"),
    "mosso_tipo_pagina": ("una pagina", "a page"),
    "mosso_tipo_file": ("un file", "a file"),
    "mosso_tipo_cartella": ("un file nella cartella di lavoro", "a file in the work folder"),
    "mosso_tipo_diario": ("il diario delle sessioni", "the session diary"),
    "mosso_tipo_passo": ("un passo scritto da una sessione", "a step written by a session"),
    "mosso_tipo_altro": ("una fonte", "a source"),
    "mosso_tipo_nessuno": ("niente", "nothing"),

    "su_chi_te": ("su di te", "on you"),
    "su_chi_stakeholder": ("su {ruolo}", "on {ruolo}"),
    "su_chi_altri": ("su altri", "on others"),
    "su_chi_lavoro": ("su una sessione al lavoro", "on a session at work"),
    "su_chi_nessuno": ("nessuno ha la prossima mossa", "nobody has the next move"),
    "su_chi_stakeholder_senza_ruolo": ("uno stakeholder", "a stakeholder"),
    "su_chi_fermo_cosa": ("Nessuno ha la prossima mossa.", "Nobody has the next move."),
    "su_chi_chiuso_cosa": ("Il progetto è chiuso.", "The project is closed."),
    "su_chi_pausa_cosa": ("Il progetto è in pausa.", "The project is paused."),
    "su_chi_task_tua": ("la task «{titolo}»", "the task “{titolo}”"),
    "su_chi_task_altri": (
        "la task «{titolo}» aspetta qualcuno",
        "the task “{titolo}” is waiting on someone",
    ),
    "su_chi_dentro_te": (
        "{n} progetti dentro aspettano te",
        "{n} projects inside are waiting on you",
    ),
    "su_chi_dentro_te_uno": ("Un progetto dentro aspetta te", "A project inside is waiting on you"),
    "su_chi_dentro_altri": (
        "{n} progetti dentro aspettano altri",
        "{n} projects inside are waiting on others",
    ),
    "su_chi_dentro_altri_uno": (
        "Un progetto dentro aspetta altri",
        "A project inside is waiting on others",
    ),
    "su_chi_dentro_lavoro": (
        "Una sessione lavora in {n} progetti dentro",
        "A session is working in {n} projects inside",
    ),
    "su_chi_dentro_lavoro_uno": (
        "Una sessione lavora in un progetto dentro",
        "A session is working in a project inside",
    ),

    "taglia_piccolo": ("piccolo", "small"),
    "taglia_medio": ("medio", "medium"),
    "taglia_grande": ("grande", "large"),
    "taglia_da_misurare": ("da misurare", "to be measured"),
    "grandezza_aiuto": (
        "Piccolo, medio e grande sono i tre terzi dei progetti aperti, contando il peso delle tappe e dei progetti dentro.",
        "Small, medium and large are the three thirds of the open projects, counting the weight of the stages and of the projects inside.",
    ),
    "mancano_niente": ("Le tappe scritte sono tutte prese.", "All written stages are done."),
    "mancano_senza_tappe": (
        "Senza tappe scritte non si conta quanto manca.",
        "Without written stages what is left is not counted.",
    ),

    "autonomia_domanda": ("Una risposta da te · {cosa}", "An answer from you · {cosa}"),
    "autonomia_task_tua": ("Una task tua · {cosa}", "A task of yours · {cosa}"),
    "autonomia_altri": ("Aspetta {ruolo} · {cosa}", "Waiting on {ruolo} · {cosa}"),
    "autonomia_task_altri": (
        "Una task aspetta qualcuno · {cosa}",
        "A task is waiting on someone · {cosa}",
    ),
    "autonomia_requisito": ("Serve · {cosa}", "Needs · {cosa}"),
    "autonomia_dipende": ("Dipende da · {cosa}", "Depends on · {cosa}"),
    "autonomia_manca_obiettivo": ("Manca l'obiettivo", "The goal is missing"),
    "autonomia_manca_tappe": ("Mancano le tappe", "The stages are missing"),
    "autonomia_manca_chiuso": ("Manca quando è chiuso", "When it is closed is missing"),
    "autonomia_fonte": ("Non si legge {fonte}", "{fonte} cannot be read"),
    "autonomia_pronto": (
        "Da qui non si vede niente che manca. Una lettura dedicata di che cosa serve non c'è ancora.",
        "Nothing missing can be seen from here. A dedicated reading of what it needs does not exist yet.",
    ),
    "autonomia_letta": ("{cosa}", "{cosa}"),
    "autonomia_perche_domanda": (
        "una sessione ha chiesto e aspetta",
        "a session asked and is waiting",
    ),
    "autonomia_perche_task_tua": ("la prossima mossa è tua", "the next move is yours"),
    "autonomia_perche_altri": ("è un'attesa aperta", "it is an open wait"),
    "autonomia_perche_task_altri": ("la task è in attesa", "the task is waiting"),
    "autonomia_perche_requisito": (
        "letto nei requisiti del progetto",
        "read in the project requirements",
    ),
    "autonomia_perche_dipende": (
        "letto fra le dipendenze del progetto",
        "read in the project dependencies",
    ),
    "autonomia_perche_lettura": ("serve la lettura del progetto", "the project needs a reading"),
    "autonomia_perche_fonte": (
        "quello che viene da lì può essere vecchio",
        "what comes from there may be old",
    ),
    "autonomia_perche_pronto": (
        "calcolato da attese, task e campi letti",
        "worked out from waits, tasks and read fields",
    ),
    "autonomia_perche_letta": ("letto da un agente", "read by an agent"),
    "autonomia_ruolo_altri": ("altri", "others"),

    "riparte_con": ("Riparte se rispondi · {testo}", "Restarts if you answer · {testo}"),

    "sit_una_risposta": ("Ripartono con una risposta", "Restart with one answer"),
    "sit_ti_aspetta": ("Ti aspettano", "Waiting on you"),
    "sit_tocca_a_te": ("Tocca a te", "Your turn"),
    "sit_fermi_su_te": ("Fermi su di te", "Stalled on you"),
    "sit_aspettano_altri": ("Aspettano altri", "Waiting on others"),
    "sit_al_lavoro": ("Una sessione ci lavora", "A session is on it"),
    "sit_mossi_24": ("Mossi nelle 24 ore", "Moved in 24 hours"),
    "sit_scadenza_vicina": ("Scadenza entro 7 giorni", "Due within 7 days"),
    "sit_chiusura_proposta": ("Chiusura proposta", "Closure proposed"),
    "sit_nessuno_ha_la_mossa": ("Nessuno ha la mossa", "Nobody has the move"),
    "sit_senza_obiettivo_o_tappe": ("Senza obiettivo o tappe", "No goal or stages"),
}
PAROLE = {lg: scegli(_PAROLE, lg) for lg in ("it", "en")}

_MESI_COPPIE: Coppie = {
    "voci": [
        ("gen", "Jan"),
        ("feb", "Feb"),
        ("mar", "Mar"),
        ("apr", "Apr"),
        ("mag", "May"),
        ("giu", "Jun"),
        ("lug", "Jul"),
        ("ago", "Aug"),
        ("set", "Sep"),
        ("ott", "Oct"),
        ("nov", "Nov"),
        ("dic", "Dec"),
    ]
}
_MESI = {lg: scegli(_MESI_COPPIE, lg)["voci"] for lg in ("it", "en")}


def parole(lingua: str | None = None) -> dict:
    ""
    lg = lingua or lingua_app()
    lg = "en" if lg == "en" else "it"
    return dict(PAROLE[lg], mesi=_MESI[lg])


def _w(W: dict | None) -> dict:
    ""
    if not W:
        return parole()
    lg = "en" if (W.get("mesi") or [""])[0] == "Jan" else "it"
    return {**parole(lg), **W}


def _f(W: dict, chiave: str, **kw) -> str:
    try:
        return str(W[chiave]).format(**kw)
    except (KeyError, IndexError):
        return str(W.get(chiave, chiave))





def data(v) -> datetime | None:
    ""

    if isinstance(v, dict):
        v = v.get("iso") or v.get("quando") or v.get("data")
    if isinstance(v, datetime):
        d = v
    elif isinstance(v, str) and v.strip():
        s = v.strip().replace("Z", "+00:00")
        try:
            d = datetime.fromisoformat(s)
        except ValueError:
            return None
    else:
        return None
    if d.tzinfo is None:
        d = d.astimezone()
    return d


def _locale(d: datetime, fuso=None) -> datetime:
    return d.astimezone(fuso) if fuso is not None else d.astimezone()


def giorno(v, W: dict, fuso=None) -> str | None:
    ""


    if isinstance(v, str) and len(v.strip()) == 10:
        try:
            g = date.fromisoformat(v.strip())
        except ValueError:
            g = None
        if g is not None:
            return f"{g.day} {W['mesi'][g.month - 1]}"
    d = data(v)
    if d is None:
        return None
    d = _locale(d, fuso)
    return f"{d.day} {W['mesi'][d.month - 1]}"


def quando(v, W: dict, fuso=None) -> str | None:
    ""
    d = data(v)
    if d is None:
        return None
    d = _locale(d, fuso)
    return f"{d.day} {W['mesi'][d.month - 1]} {d:%H:%M}"





def _valore(v):
    return v.get("valore") if isinstance(v, dict) and "valore" in v else v




_INFINITO = float("inf")


def _d(x) -> dict:
    ""
    return x if isinstance(x, dict) else {}


def _l(x) -> list:
    ""
    return list(x) if isinstance(x, list | tuple) else []


def _finito(x) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and x == x and abs(x) != _INFINITO


def _quota(v) -> float:
    ""

    if isinstance(v, bool) or v is None:
        return 0.0
    try:
        q = float(v)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, q)) if _finito(q) else 0.0


def _intero(v) -> int:
    try:
        return int(v or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def _ora(ora) -> datetime:
    ""
    return data(ora) or adesso_utc()


def _testo(x) -> str:
    ""
    if isinstance(x, str):
        return " ".join(x.split())
    if isinstance(x, dict):
        for k in ("testo", "che_cosa", "cosa", "nome", "titolo", "voce", "valore"):
            v = x.get(k)
            if isinstance(v, str) and v.strip():
                return " ".join(v.split())
    return ""


def _lista(v) -> list:
    ""
    v = _valore(v)
    if isinstance(v, dict) and "criteri" in v:
        v = v["criteri"]
    if isinstance(v, str):
        return [v] if v.strip() else []
    if isinstance(v, list):
        return [x for x in v if _testo(x)]
    return []


def _piega(s) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", str(s or "").lower()).split())


def _stato_letto(stato) -> str:
    return " ".join(str(stato or "").lower().split()).rstrip(".!;:, …").strip()


def _peso(v) -> float:
    ""

    if _finito(v) and v > 0:
        return float(v)
    return float(PESI.get(str(v or "").lower().strip(), 1))


def _num(x: float):
    ""
    if not _finito(x):
        return 0
    r = round(float(x), 1)
    return int(r) if r == int(r) else r


def _chiuso(t: dict) -> bool:
    st = _d(t.get("stato"))
    return st.get("chiave") == "chiuso" or str(t.get("stato_s") or "").startswith("chiuso")


def _campo(t: dict, L: dict | None, S: dict | None, campo: str):
    ""
    for d in (S if S is not None else t.get("S"), L if L is not None else t.get("L")):
        c = _d(d).get(campo)
        v = _valore(c)
        if v not in (None, "", [], {}):
            return v
    return None





def _stato_tappa(quota: float, stato_letto: str) -> str:
    if quota >= 1 or stato_letto in STATI_FATTI:
        return "presa"
    if quota > 0 or stato_letto in STATI_IN_CORSO:
        return "avviata"
    return "da_prendere"


def unita(t: dict) -> list[dict]:
    ""


    pc = _d(t.get("percentuale"))
    tappe = [x for x in _l(pc.get("tappe")) if isinstance(x, dict)]
    per_nome = {_piega(x.get("nome")): x for x in tappe}
    parti = [x for x in _l(pc.get("parti")) if isinstance(x, dict)]
    out: list[dict] = []
    if parti and not (pc.get("chiave") == "conto" and tappe):
        for x in parti:
            tipo = x.get("tipo") or ("conto" if "fatti" in x else "tappa")
            quota = _quota(x.get("quota"))
            orig = per_nome.get(_piega(x.get("nome"))) if tipo == "tappa" else None
            st = _stato_letto((orig or {}).get("stato"))
            u = {
                "tipo": "figlio" if tipo == "figlio" else ("tappa" if tipo == "tappa" else "conto"),
                "nome": str(x.get("nome") or ""),
                "peso": _peso(x.get("peso")),
                "quota": round(quota, 3),
                "stato": _stato_tappa(quota, st),
                "prova": bool((orig or {}).get("conta") == "con prova"),
            }
            if x.get("da_misurare"):
                u["da_misurare"] = True
                u["stato"] = "da_prendere"
            if x.get("id"):
                u["id"] = x["id"]
            out.append(u)
        return out
    if tappe and pc.get("chiave") != "programma":
        for x in tappe:
            quota = _quota(x.get("quota"))
            out.append(
                {
                    "tipo": "tappa",
                    "nome": str(x.get("nome") or ""),
                    "peso": _peso(x.get("peso")),
                    "quota": round(quota, 3),
                    "stato": _stato_tappa(quota, _stato_letto(x.get("stato"))),
                    "prova": x.get("conta") == "con prova",
                }
            )
        return out
    pesi = _d(pc.get("pesi_figli"))
    for f in _l(t.get("figli")):
        if not isinstance(f, dict) or f.get("fuori"):
            continue
        v = f.get("valore")
        quota = _quota(v / 100) if _finito(v) else 0.0
        u = {
            "tipo": "figlio",
            "id": f.get("id"),
            "nome": str(f.get("nome") or ""),
            "peso": _peso(pesi.get(f.get("id")) or f.get("peso") or PESO_FIGLIO_SENZA),
            "quota": round(quota, 3),
            "stato": _stato_tappa(quota, ""),
            "prova": False,
        }
        if not _finito(v):
            u["da_misurare"] = True
        out.append(u)
    if not out and tappe:
        for x in tappe:
            quota = _quota(x.get("quota"))
            out.append(
                {
                    "tipo": "tappa",
                    "nome": str(x.get("nome") or ""),
                    "peso": _peso(x.get("peso")),
                    "quota": round(quota, 3),
                    "stato": _stato_tappa(quota, _stato_letto(x.get("stato"))),
                    "prova": x.get("conta") == "con prova",
                }
            )
    return out


def tappe_prese_il(righe, pid: str | None = None) -> dict[str, str]:
    ""



    out: dict[str, tuple] = {}
    for e in _l(righe):
        if not isinstance(e, dict) or (pid is not None and e.get("id") != pid):
            continue
        campi = e.get("campi") or {}
        tp = campi.get("tappe") if isinstance(campi, dict) else None
        d = data(e.get("t"))
        if d is None or not isinstance(tp, dict):
            continue
        for x in _l(_valore(tp)):
            if not isinstance(x, dict) or not x.get("nome"):
                continue
            if _quota(x.get("quota")) >= 1 or _stato_letto(x.get("stato")) in STATI_FATTI:
                k = _piega(x["nome"])
                if k not in out or d < out[k][0]:
                    out[k] = (d, e.get("t"))
    return {k: v[1] for k, v in out.items()}


def scadenze_dette(t: dict, S: dict | None = None) -> list[dict]:
    ""
    S = S if S is not None else t.get("S")
    out = []
    for sc in _l(_valore(_d(S).get("scadenze"))):
        if isinstance(sc, dict) and sc.get("tipo") == "scadenza":
            v = sc.get("data")
            d = data(v)
            if d is not None:

                solo_giorno = isinstance(v, str) and len(v.strip()) == 10
                out.append(
                    {
                        "cosa": sc.get("cosa") or "",
                        "data": v.strip() if solo_giorno else d.isoformat(),
                    }
                )
    return out


def cammino(
    t: dict,
    W: dict | None = None,
    prese_il: dict | None = None,
    scadenze: list | None = None,
    obiettivo: str | None = None,
    fuso=None,
) -> dict:
    ""



    W = _w(W)
    prese_il = prese_il or {}
    scadenze = scadenze if scadenze is not None else scadenze_dette(t)
    tappe = []
    for u in unita(t):
        k = _piega(u["nome"])
        pi = prese_il.get(k) if u["stato"] == "presa" else None
        entro = None
        if u["stato"] != "presa" and k:
            for sc in scadenze:
                c = _piega(sc.get("cosa"))
                if c and (k in c or c in k):
                    entro = sc.get("data")
                    break
        tappe.append(
            {
                "nome": u["nome"],
                "tipo": u["tipo"],
                "stato": u["stato"],
                "peso": _num(u["peso"]),
                "quota": u["quota"],
                "presa_il": giorno(pi, W, fuso) if pi else None,
                "presa_il_iso": pi,
                "entro": giorno(entro, W, fuso) if entro else None,
                "entro_iso": entro,
                "prova": u["prova"],
            }
        )


    prese = [i for i, x in enumerate(tappe) if x["stato"] == "presa"]
    oggi = prese[-1] + 1 if prese else 0
    con_date = any(x["presa_il"] or x["entro"] for x in tappe)
    if obiettivo is None:
        ob = _campo(t, None, None, "obiettivo")
        obiettivo = _testo(ob) if ob else ""
        if not obiettivo:
            obiettivo = _testo(_d(t.get("dove_si_arriva")).get("testo") or "")
    prossima = next((x for x in tappe if x["stato"] != "presa"), None)


    if not tappe:
        nota = W["cammino_nessuna"]
    elif con_date:
        nota = W["cammino_con_date"]
    else:
        nota = None
    return {
        "tappe": tappe,
        "oggi": oggi,
        "obiettivo": obiettivo or W["cammino_obiettivo_manca"],
        "obiettivo_manca": not obiettivo,
        "con_date": con_date,
        "senza_date": bool(tappe) and not con_date,
        "nota": nota,
        "prossima": {"nome": prossima["nome"], "peso": prossima["peso"]} if prossima else None,
        "percentuale": _d(t.get("percentuale")).get("valore"),
    }





def _tipo_mov(e: dict) -> str:
    tipo = str(e.get("tipo") or "").lower()
    if tipo in (
        "sessione", "turno", "detto", "task", "commit", "pr", "pagina", "file", "passo", "cartella", "diario"
    ):
        return tipo
    fonte = str(e.get("fonte") or "").lower()
    for k in ("commit", "pr", "pagina", "task", "cartella", "diario", "file"):
        if k in tipo or k in fonte:
            return k
    return "altro"


def movimento(t: dict, ora: datetime, W: dict | None = None, passi=None, fuso=None) -> dict:
    ""



    W = _w(W)
    ora = _ora(ora)
    cand = []
    uc = _d(t.get("ultima_cosa"))
    d = data(uc.get("quando"))
    if d is not None:
        c = uc.get("cosa")
        cand.append((d, c if isinstance(c, str) else _testo(c), _tipo_mov(uc)))
    for p in _l(passi):
        if not isinstance(p, dict):
            continue
        dp = data(p.get("quando") or p.get("t") or p.get("dal"))
        if dp is not None:
            cand.append((dp, _testo(p) or "", "passo"))
    cand = [c for c in cand if c[0] <= ora + timedelta(minutes=10)]
    if not cand:
        return {
            "finestra": "no",
            "parola": W["mosso_mai"],
            "quando": None,
            "quando_iso": None,
            "cosa": W["mosso_mai"],
            "tipo": "nessuno",
            "tipo_parola": W["mosso_tipo_nessuno"],
            "meccanico": False,
            "da_ore": None,
        }
    d, cosa, tipo = max(cand, key=lambda c: c[0])
    ore = max(0, int((ora - d).total_seconds() // 3600))
    finestra = (
        "12h"
        if ora - d <= timedelta(hours=12)
        else ("24h" if ora - d <= timedelta(hours=24) else "no")
    )
    return {
        "finestra": finestra,
        "parola": W[
            "mosso_12" if finestra == "12h" else "mosso_24" if finestra == "24h" else "mosso_no"
        ],
        "quando": quando(d, W, fuso),
        "quando_iso": d.isoformat(),
        "cosa": cosa,
        "tipo": tipo,
        "tipo_parola": W.get("mosso_tipo_" + tipo) or W["mosso_tipo_altro"],
        "meccanico": tipo in TIPI_MECCANICI,
        "da_ore": ore,

        "aiuto": _f(
            W,
            "mosso_aiuto_ora" if ore < 1 else "mosso_aiuto_uno" if ore == 1 else "mosso_aiuto",
            ore=ore,
            cosa=cosa or W.get("mosso_tipo_" + tipo, ""),
        ),
    }





def _stakeholder(t: dict, L: dict | None, S: dict | None) -> dict[str, str | None]:
    ""
    pe = _campo(t, L, S, "persone")
    out: dict[str, str | None] = {}
    if isinstance(pe, dict):
        for x in _l(pe.get("stakeholder")):
            if isinstance(x, dict) and x.get("chi"):
                out[_piega(x["chi"])] = x.get("ruolo") or None
            elif isinstance(x, str):
                out[_piega(x)] = None
    return out


def _task_aperte(task: dict | None) -> list[dict]:
    return [x for x in _l(_d(task).get("aperte")) if isinstance(x, dict)]


def _chiave_stato_task(x: dict) -> str:
    st = x.get("stato") or {}
    return st.get("chiave") if isinstance(st, dict) else str(st or "")


def task_in_attesa(task: dict | None) -> list[dict]:
    ""
    return [x for x in _task_aperte(task) if _chiave_stato_task(x) in TASK_IN_ATTESA]


def _giorni(dal, ora: datetime) -> int | None:
    d = data(dal)
    return max(0, (ora - d).days) if d is not None else None


def attese_aperte(t: dict) -> list[dict]:
    ""
    if isinstance(t.get("attese_aperte"), list):
        return [a for a in t["attese_aperte"] if isinstance(a, dict)]
    p = _d(t.get("attese")).get("prima")
    return [p] if isinstance(p, dict) else []



CHI_DAI_DENTRO = ("te", "altri", "lavoro")


def su_chi(
    t: dict,
    ora: datetime,
    W: dict | None = None,
    task: dict | None = None,
    L: dict | None = None,
    S: dict | None = None,
    fuso=None,
    dentro: list | None = None,
) -> dict:
    ""









    W = _w(W)
    ora = _ora(ora)
    st = _d(t.get("stato"))
    chiave = st.get("chiave")
    aperte = attese_aperte(t)
    per_te = [a for a in aperte if (a.get("chi") or "te") == "te"]
    di_altri = [a for a in aperte if (a.get("chi") or "te") not in ("te", "il lavoro")]
    sh = _stakeholder(t, L, S)
    dal_altri = st.get("dal") if chiave == "altri" else None

    def esito(chi, cosa, dal=None, ruolo=None):
        d = data(dal)
        return {
            "chi": chi,
            "ruolo": ruolo,
            "dal": giorno(d, W, fuso) if d else None,
            "dal_iso": d.isoformat() if d else None,
            "giorni": _giorni(d, ora) if d else None,
            "cosa": cosa if isinstance(cosa, str) else _testo(cosa),
            "parola": _f(W, "su_chi_" + chi, ruolo=ruolo or W["su_chi_stakeholder_senza_ruolo"]),
        }

    if chiave == "chiuso":
        return esito("nessuno", W["su_chi_chiuso_cosa"], st.get("dal"))
    if per_te and chiave == "attesa":
        return esito("te", _testo(per_te[0]), per_te[0].get("dal") or st.get("dal"))
    if chiave == "pausa":
        return esito("nessuno", W["su_chi_pausa_cosa"], st.get("dal"))
    if di_altri:
        a = di_altri[0]
        ruolo = sh.get(_piega(a.get("chi")))
        if _piega(a.get("chi")) in sh:
            return esito("stakeholder", _testo(a), a.get("dal") or dal_altri, ruolo)
        return esito("altri", _testo(a), a.get("dal") or dal_altri)
    if chiave == "corso":
        return esito("lavoro", st.get("perche") or "", st.get("dal"))
    if t.get("tocca_a_te"):
        tt = _d(t.get("tocca_a_te_task"))
        cosa = (
            _f(W, "su_chi_task_tua", titolo=tt.get("titolo"))
            if tt.get("titolo")
            else _testo(_valore(t.get("adesso")) or "")
        )
        return esito("te", cosa, None)
    ta = task_in_attesa(task)
    if ta:
        return esito(
            "altri", _f(W, "su_chi_task_altri", titolo=ta[0].get("titolo") or ""), dal_altri
        )
    if chiave == "altri":
        return esito("altri", st.get("perche") or "", dal_altri)
    dai_dentro = _chi_dai_dentro(dentro, ora, W, fuso, esito)
    if dai_dentro is not None:
        return dai_dentro
    if chiave == "fermo":
        return esito("nessuno", st.get("perche") or W["su_chi_fermo_cosa"], st.get("dal"))
    if chiave == "nessuno":
        return esito("nessuno", "", None)
    return esito("nessuno", st.get("perche") or W["su_chi_fermo_cosa"], None)


def _chi_dai_dentro(dentro, ora: datetime, W: dict, fuso, esito) -> dict | None:
    ""


    gruppi: dict[str, list[dict]] = {k: [] for k in CHI_DAI_DENTRO}
    visti = set()
    for f in _l(dentro):
        if not isinstance(f, dict) or _chiuso(f):
            continue
        k_id = f.get("id") or id(f)
        if k_id in visti:
            continue
        visti.add(k_id)
        s = su_chi(f, ora, W, fuso=fuso)
        chi = "altri" if s["chi"] == "stakeholder" else s["chi"]
        if chi in gruppi:
            gruppi[chi].append(s)
    for chi in CHI_DAI_DENTRO:
        xs = gruppi[chi]
        if not xs:
            continue
        con_data = [x for x in xs if x.get("dal_iso")]
        dal = min(con_data, key=lambda x: data(x["dal_iso"]))["dal_iso"] if con_data else None
        n = len(xs)
        out = esito(chi, _f(W, f"su_chi_dentro_{chi}" + ("_uno" if n == 1 else ""), n=n), dal)
        out["da_dentro"] = n
        return out
    return None





def punti(t: dict) -> float:
    ""

    return sum(u["peso"] for u in unita(t))


def soglie(testate) -> tuple[float, float] | None:
    ""

    vals = sorted(
        p for t in testate if isinstance(t, dict) and not _chiuso(t) for p in [punti(t)] if p > 0
    )
    if len(vals) < 3:
        return None
    n = len(vals)
    return float(vals[(n - 1) // 3]), float(vals[(2 * (n - 1)) // 3])


def _criteri(t: dict, L: dict | None, S: dict | None) -> list[str]:
    out = []
    for x in _lista(_campo(t, L, S, "quando_chiuso")):
        if isinstance(x, dict) and (
            x.get("fatto") is True or _stato_letto(x.get("stato")) in STATI_FATTI
        ):
            continue
        tx = _testo(x)
        if tx:
            out.append(tx)
    return out


def grandezza(
    t: dict,
    W: dict | None = None,
    tagli: tuple | None = None,
    task: dict | None = None,
    L: dict | None = None,
    S: dict | None = None,
) -> dict:
    ""

    W = _w(W)
    us = unita(t)
    tot = sum(u["peso"] for u in us)
    resta = sum(u["peso"] * (1 - u["quota"]) for u in us if not u.get("da_misurare")) + sum(
        u["peso"] for u in us if u.get("da_misurare")
    )
    if not us:
        taglia = "da_misurare"
    elif tagli is None:
        taglia = "da_misurare" if tot <= 0 else "medio"
    else:
        taglia = "piccolo" if tot <= tagli[0] else ("medio" if tot <= tagli[1] else "grande")
    n_task = _d(_d(task).get("conti")).get("aperte")
    if n_task is None:
        n_task = ((t.get("task") or {}).get("aperte")) if isinstance(t.get("task"), dict) else None
    tappe_rest = [
        {"nome": u["nome"], "peso": _num(u["peso"]), "stato": u["stato"]}
        for u in us
        if u["tipo"] != "figlio" and u["stato"] != "presa"
    ]
    figli_rest = [
        {"nome": u["nome"], "peso": _num(u["peso"]), "stato": u["stato"]}
        for u in us
        if u["tipo"] == "figlio" and u["stato"] != "presa"
    ]
    if not us:
        frase = W["mancano_senza_tappe"]
    elif not tappe_rest and not figli_rest:
        frase = W["mancano_niente"]
    else:
        frase = None
    return {
        "punti": _num(tot),
        "tappe": sum(1 for u in us if u["tipo"] != "figlio"),
        "figli": sum(1 for u in us if u["tipo"] == "figlio"),
        "task": n_task if isinstance(n_task, int) else 0,
        "taglia": taglia,
        "taglia_parola": W["taglia_" + taglia],
        "tagli": [_num(x) for x in tagli] if tagli else None,
        "mancano": {
            "punti": _num(resta),
            "di_punti": _num(tot),
            "tappe": tappe_rest,
            "figli": figli_rest,
            "criteri": _criteri(t, L, S) if (tappe_rest or figli_rest or not us) else [],
            "frase": frase,
        },
    }





def autonomia(
    t: dict,
    W: dict | None = None,
    task: dict | None = None,
    L: dict | None = None,
    S: dict | None = None,
) -> list[dict]:
    ""




    W = _w(W)
    if _chiuso(t):
        return []
    out: list[dict] = []

    def voce(cosa, da, perche, chiave, ruolo=None):
        out.append(
            {
                "cosa": cosa,
                "da": da,
                "ruolo": ruolo,
                "perche": perche,
                "testo": _f(W, chiave, cosa=cosa, ruolo=ruolo or W["autonomia_ruolo_altri"]),
            }
        )

    for x in _lista(_campo(t, L, S, "serve_per_procedere")):
        cosa = _testo(x)
        if not cosa:
            continue
        da = (
            x.get("da")
            if isinstance(x, dict) and x.get("da") in ("te", "ruolo", "altri", "lettura")
            else "lettura"
        )
        voce(cosa, da, (x.get("perche") if isinstance(x, dict) else None) or W["autonomia_perche_letta"],
             "autonomia_letta", x.get("ruolo") if isinstance(x, dict) else None)
    aperte = attese_aperte(t)
    for a in aperte:
        if (a.get("chi") or "te") == "te" and _testo(a):
            voce(_testo(a), "te", W["autonomia_perche_domanda"], "autonomia_domanda")
    tt = _d(t.get("tocca_a_te_task"))
    if t.get("tocca_a_te") and tt.get("titolo"):
        voce(tt["titolo"], "te", W["autonomia_perche_task_tua"], "autonomia_task_tua")
    sh = _stakeholder(t, L, S)
    for a in aperte:
        chi = a.get("chi") or "te"
        if chi in ("te", "il lavoro") or not _testo(a):
            continue
        ruolo = sh.get(_piega(chi)) if _piega(chi) in sh else None
        voce(
            _testo(a),
            "ruolo" if ruolo else "altri",
            W["autonomia_perche_altri"],
            "autonomia_altri",
            ruolo,
        )
    for x in task_in_attesa(task):
        if x.get("titolo"):
            voce(x["titolo"], "altri", W["autonomia_perche_task_altri"], "autonomia_task_altri")
    for x in _lista(_campo(t, L, S, "requisiti")):
        voce(_testo(x), "lettura", W["autonomia_perche_requisito"], "autonomia_requisito")
    for x in _lista(_campo(t, L, S, "dipende_da")):
        voce(_testo(x), "lettura", W["autonomia_perche_dipende"], "autonomia_dipende")
    ob = _campo(t, L, S, "obiettivo") or _d(t.get("dove_si_arriva")).get("testo")
    if not ob:
        voce(
            W["autonomia_manca_obiettivo"],
            "lettura",
            W["autonomia_perche_lettura"],
            "autonomia_letta",
        )
    if not unita(t):
        voce(
            W["autonomia_manca_tappe"], "lettura", W["autonomia_perche_lettura"], "autonomia_letta"
        )
    if not _lista(_campo(t, L, S, "quando_chiuso")):
        voce(
            W["autonomia_manca_chiuso"], "lettura", W["autonomia_perche_lettura"], "autonomia_letta"
        )
    for f in _l(_d(t.get("stato")).get("fonti_mancanti")):
        fonte = _testo(f) if not isinstance(f, str) else f
        if fonte:
            out.append(
                {
                    "cosa": _f(W, "autonomia_fonte", fonte=fonte),
                    "da": "lettura",
                    "ruolo": None,
                    "perche": W["autonomia_perche_fonte"],
                    "testo": _f(W, "autonomia_fonte", fonte=fonte),
                }
            )
    if not out:
        voce(W["autonomia_pronto"], "lettura", W["autonomia_perche_pronto"], "autonomia_letta")
        out[-1]["pronto"] = True
    return out





def riparte_con(t: dict, W: dict | None = None) -> dict | None:
    ""


    W = _w(W)
    st = _d(t.get("stato"))
    a = _d(t.get("attese"))
    prima = a.get("prima")
    if st.get("chiave") != "attesa" or not isinstance(prima, dict):
        return None
    if (prima.get("chi") or "te") != "te":
        return None
    aperte = attese_aperte(t)
    altre = (
        _intero(a.get("altre")) if not isinstance(t.get("attese_aperte"), list) else len(aperte) - 1
    )
    if altre or _intero(a.get("dai_progetti_dentro")):
        return None
    testo = _testo(prima)
    if not testo:
        return None
    return {
        "tipo": "domanda",
        "testo": testo,
        "dal": prima.get("dal"),
        "frase": _f(W, "riparte_con", testo=testo),
    }





def scadenza_vicina(
    t: dict,
    ora: datetime,
    task: dict | None = None,
    S: dict | None = None,
    giorni: int = GIORNI_SCADENZA_VICINA,
) -> str | None:
    ""
    date = [data(s["data"]) for s in scadenze_dette(t, S)]
    for x in _task_aperte(task):
        date.append(data(x.get("scadenza_iso")))
    date = [d for d in date if d is not None and d <= ora + timedelta(days=giorni)]
    return min(date).isoformat() if date else None


def situazioni(
    t: dict,
    vista: dict,
    ora: datetime | None = None,
    task: dict | None = None,
    S: dict | None = None,
) -> list[str]:
    ""

    if _chiuso(t):
        return []
    st = _d(t.get("stato")).get("chiave")
    mov = _d(vista.get("movimento"))
    sc = _d(vista.get("su_chi"))
    out = []
    if vista.get("riparte_con"):
        out.append("una_risposta")
    if st == "attesa":
        out.append("ti_aspetta")
    if t.get("tocca_a_te"):
        out.append("tocca_a_te")
    if sc.get("chi") == "te" and mov.get("finestra") == "no":
        out.append("fermi_su_te")
    if sc.get("chi") in ("altri", "stakeholder"):
        out.append("aspettano_altri")
    if st == "corso":
        out.append("al_lavoro")
    if mov.get("finestra") in ("12h", "24h"):
        out.append("mossi_24")
    if ora is not None and scadenza_vicina(t, ora, task, S):
        out.append("scadenza_vicina")
    if t.get("chiusura_proposta"):
        out.append("chiusura_proposta")
    if st == "fermo" and sc.get("chi") == "nessuno":
        out.append("nessuno_ha_la_mossa")
    cam = _d(vista.get("cammino"))
    if cam.get("obiettivo_manca") or not cam.get("tappe"):
        out.append("senza_obiettivo_o_tappe")
    return out


def conti_situazioni(liste) -> dict[str, int]:
    ""
    out = dict.fromkeys(SITUAZIONI, 0)
    for xs in liste:
        for k in set(xs or ()):
            if k in out:
                out[k] += 1
    return out


def chiave_una_risposta(riga: dict) -> tuple:
    ""

    rc = riga.get("riparte_con")
    d = data(_d(rc).get("dal")) if rc else None
    return (
        rc is None,
        not riga.get("aspetta_te"),
        d.timestamp() if d is not None else float("inf"),
    )





def vista(
    t: dict,
    ora: datetime,
    W: dict | None = None,
    task: dict | None = None,
    L: dict | None = None,
    S: dict | None = None,
    tagli: tuple | None = None,
    passi=None,
    prese_il: dict | None = None,
    fuso=None,
    dentro: list | None = None,
) -> dict:
    ""





    W = _w(W)
    ora = _ora(ora)
    S_ = S if S is not None else t.get("S")
    out = {
        "cammino": cammino(t, W, prese_il=prese_il, scadenze=scadenze_dette(t, S_), fuso=fuso),
        "movimento": movimento(t, ora, W, passi=passi, fuso=fuso),
        "su_chi": su_chi(t, ora, W, task=task, L=L, S=S, fuso=fuso, dentro=dentro),
        "grandezza": grandezza(t, W, tagli=tagli, task=task, L=L, S=S),
        "autonomia": autonomia(t, W, task=task, L=L, S=S),
        "riparte_con": riparte_con(t, W),
    }
    out["situazioni"] = situazioni(t, out, ora, task, S_)
    return out


def adesso_utc() -> datetime:
    ""
    return datetime.now(UTC)

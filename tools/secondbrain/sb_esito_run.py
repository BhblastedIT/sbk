""
















from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

SCHEMA = 1














CALCOLO = 14





STATO_PASSO_SALTATO = "saltato_si_riprova"



STATI_PASSO_CHIUSI = ("fatto", "fallito", "saltato", "interrotto", "riprende", STATO_PASSO_SALTATO)


FASI = ("scarico", "lettura", "unione", "estrazione", "conoscenza", "relazioni", "grafo")

ESITI = ("in_corso", "finito", "incompleto", "fermato", "interrotto", "non_finito", "fallito")

_PEGGIORE = ("finito", "incompleto", "non_finito", "interrotto", "fallito")

ESITO_VECCHIO = {"fallito": "non_finito"}

SALUTE = {
    "in_corso": "in_corso",
    "finito": "ok",
    "fermato": "neutra",
    "incompleto": "attenzione",
    "interrotto": "attenzione",
    "non_finito": "attenzione",
    "fallito": "errore",
}
SIMBOLO = {
    "in_corso": "in_corso",
    "finito": "spunta",
    "fermato": "fermato",
    "incompleto": "attenzione",
    "interrotto": "attenzione",
    "non_finito": "attenzione",
    "fallito": "errore",
}

_DAL_REGISTRO = {
    "ok": "finito",
    "incompleto": "incompleto",
    "fermato": "fermato",
    "interrotto": "interrotto",
    "fallito": "fallito",
    "non_finito": "non_finito",
}





STATI_FONTE_CHIUSA = tuple(s for s in STATI_PASSO_CHIUSI if s not in ("fallito", "interrotto"))
_CHIUSO = STATI_FONTE_CHIUSA


def _dt(iso: str | None) -> datetime | None:
    try:
        return datetime.strptime(str(iso)[:19], "%Y-%m-%dT%H:%M:%S")
    except (TypeError, ValueError):
        return None


def _iso(t: datetime | None) -> str | None:
    return t.strftime("%Y-%m-%dT%H:%M:%S") if t else None


def _secondi(a: str | None, b: str | None) -> int | None:
    ta, tb = _dt(a), _dt(b)
    return round((tb - ta).total_seconds()) if ta and tb else None


def _stessa_cartella(a: str | None, b: str | None) -> bool:
    return bool(a and b) and str(a).rstrip("/") == str(b).rstrip("/")


def _run_legato(giro: dict, runs: list[dict]) -> dict | None:
    ""

    legati = [r for r in runs if _stessa_cartella(r.get("cartella"), giro.get("cartella"))]
    if legati:
        return max(legati, key=lambda r: r.get("inizio") or "")
    if giro.get("rilettura"):
        return next((r for r in runs if r.get("run_id") == giro["rilettura"]), None)
    return None


def _conto_passi(stati: list[str]) -> dict | None:
    ""


    if not stati:
        return None



    return {"chiusi": sum(s == "fatto" for s in stati), "totale": len(stati)}


def _fase_esito(stati: list[str]) -> str:
    if not stati:
        return "da_fare"
    if any(s in ("in_corso", "ritento") for s in stati):
        return "in_corso"
    if any(s == "fallito" for s in stati):
        return "non_chiuso"
    if all(s == "da_fare" for s in stati):
        return "da_fare"
    if all(s == "saltato" for s in stati):
        return "saltato"
    return "fatto"


def _ore_degli_stadi(
    passi: list[dict], base: datetime | None
) -> dict[str, tuple[datetime, datetime | None]]:
    ""

    if base is None:
        return {}
    out: dict[str, tuple[datetime, datetime | None]] = {}
    giorno, prima = base.date(), base.time()
    for p in passi:
        try:
            ora = datetime.strptime(str(p.get("inizio") or ""), "%H:%M:%S").time()
        except ValueError:
            continue
        if ora < prima and (
            datetime.combine(giorno, prima) - datetime.combine(giorno, ora)
        ) > timedelta(hours=1):
            giorno += timedelta(days=1)
        prima = ora
        inizio = datetime.combine(giorno, ora)
        d = p.get("durata_s")
        out[p["id"]] = (inizio, inizio + timedelta(seconds=float(d)) if d is not None else None)
    return out


def step_del_run(catena: list[str], fuori: list[str]) -> dict:
    ""



    fuori_set = set(fuori)
    nel_run = [s for s in catena if s not in fuori_set]
    return {
        "n": len(nel_run),
        "catena": len(catena),
        "fuori": [s for s in catena if s in fuori_set],
        "posizione": {s: i for i, s in enumerate(nel_run, 1)},
    }


def piano_del_diario(
    giro: dict, letto: dict | None, nominati: set[str], piano_di_oggi: list[str]
) -> set[str] | None:
    ""











    oggi = set(piano_di_oggi)
    corsie = [c for c in ((letto or {}).get("corsie") or []) if isinstance(c, dict)]
    elencati = {str(p) for c in corsie for p in (c.get("passi") or [])}
    if elencati & oggi:
        return (elencati | nominati) & oggi
    try:
        n = int(giro.get("passi_inizio") or 0)
    except (TypeError, ValueError):
        n = 0
    if n <= 0 or n == len(oggi):
        return None


    return nominati & oggi if len(nominati) >= n else None


def _tutti_critici(_stadio: str) -> bool:
    ""
    return True


def fatti(
    giro: dict | None,
    letto: dict | None,
    runs: list[dict],
    fonti_del_piano: dict[str, str],
    stadi_rilettura: dict | None,
    diagnosi: Callable[[str], dict | None],
    critici: Callable[[str], bool] | None = None,
    fase_dello_stadio: dict[str, str] | None = None,
    rilettura: dict | None = None,
    step_run: dict | None = None,
    chiusi_prima: dict | None = None,
) -> dict | None:
    ""










    if not giro or not giro.get("inizio"):
        return None
    letto = letto or {}
    passi = {p["id"]: p for p in letto.get("passi") or []}
    run = _run_legato(giro, runs)
    origine = "diario" if run is None else ("terminale" if run.get("da_terminale") else "app")
    tipo = giro.get("tipo") or "full_run"
    finale = giro.get("finale") if tipo == "full_run" else None
    vivo = bool(giro.get("vivo") or (run and run.get("vivo")))


    cp = chiusi_prima if isinstance(chiusi_prima, dict) else {}
    inizio_run = cp.get("inizio") or giro.get("inizio")
    ore_prima_passi: dict = cp.get("passi") or {}
    ore_prima_stadi: dict = cp.get("stadi") or {}







    toccati = {
        n
        for n, p in passi.items()
        if (p.get("stato") or "da_fare") != "da_fare" or p.get("ora") or p.get("tentativi")
    }


    oltre_lo_scarico = bool(toccati & {"backup-kb", finale or ""})
    if ((giro.get("fine") and not vivo) or oltre_lo_scarico) and toccati:
        noti = (
            toccati
            | set(giro.get("non_chiusi_lista") or [])
            | set(giro.get("saltati_al_giro_dopo") or [])
            | set(ore_prima_passi)
        )
        fonti_del_piano = {n: f for n, f in fonti_del_piano.items() if n in noti}



    if not vivo and not giro.get("fine") and toccati:
        piano_run = piano_del_diario(
            giro, letto, toccati | set(ore_prima_passi), list(fonti_del_piano)
        )
        if piano_run is not None:
            fonti_del_piano = {n: f for n, f in fonti_del_piano.items() if n in piano_run}
    stadi_passi = (stadi_rilettura or {}).get("passi") or []
    fuori_run = set((step_run or {}).get("fuori") or [])




    continua = list(
        dict.fromkeys(
            [*((rilettura or {}).get("continua") or []), *(giro.get("step_al_giro_dopo") or [])]
        )
    )
    al_giro_dopo = set(continua) | {s["id"] for s in stadi_passi if s.get("stato") == "riprende"}
    continua_nel_run = [
        s
        for s in dict.fromkeys(
            [*continua, *(s["id"] for s in stadi_passi if s.get("stato") == "riprende")]
        )
        if s not in fuori_run
    ]




    calcolati = (rilettura or {}).get("calcolati") or {}
    if (rilettura or {}).get("soglia_ferma_tutto") or calcolati.get("linea") == "ferma_tutta":
        critici = _tutti_critici


    non_chiusi: list[dict] = []
    visti: set[str] = set()

    def aggiungi(passo: str, tipo_nc: str, linea: str, fonte: str | None = None) -> None:
        if passo in visti:
            return
        visti.add(passo)
        p = passi.get(passo) or {}
        d = p.get("diagnosi") or (diagnosi(passo) if tipo_nc != "lettura" else None) or {}
        non_chiusi.append(
            {
                "passo": passo,
                "fonte": fonte or fonti_del_piano.get(passo) or passo,
                "tipo": tipo_nc,
                "tentativi": p.get("tentativi") or 0,
                "causa_id": d.get("id"),
                "chi": d.get("chi"),
                "linea": linea,
            }
        )

    if not vivo:
        aperti = ("fallito", "interrotto") + (("ritento", "da_fare") if giro.get("fine") else ())
        elenco_fine = list(giro.get("non_chiusi_lista") or [])
        for nome in fonti_del_piano:
            stato = (passi.get(nome) or {}).get("stato")
            if stato in ("fallito", "interrotto") or (nome in elenco_fine and stato in aperti):
                aggiungi(nome, "fonte", "avanti")
        if (passi.get("backup-kb") or {}).get("stato") in ("fallito", "interrotto"):
            aggiungi("backup-kb", "copia", "ferma")
        morti = [
            s for s in (stadi_rilettura or {}).get("passi") or [] if s.get("stato") == "fallito"
        ]
        for s in morti:
            linea = "ferma" if critici is None or critici(s["id"]) else "avanti"
            aggiungi(s["id"], "rilettura", linea)
        if (
            finale
            and not morti
            and (passi.get(finale) or {}).get("stato") in ("fallito", "interrotto")
        ):
            aggiungi(finale, "rilettura", "ferma")

        for nome in elenco_fine:
            if nome not in passi:
                aggiungi(nome, "fonte", "avanti")

        lette_male = list((passi.get(finale) or {}).get("fonti_non_chiuse") or []) if finale else []
        lette_male += [
            f for f in (rilettura or {}).get("fonti_non_chiuse") or [] if f not in lette_male
        ]

        lette_male += [f for f in giro.get("fonti_al_giro_dopo") or [] if f not in lette_male]
        for f in lette_male:
            aggiungi(f"lettura:{f}", "lettura", "avanti", fonte=f)





    saltati: list[dict] = []
    for nome in [
        *(n for n in fonti_del_piano if (passi.get(n) or {}).get("stato") == STATO_PASSO_SALTATO),
        *(giro.get("saltati_al_giro_dopo") or []),
    ]:
        if nome not in visti and all(s["passo"] != nome for s in saltati):
            saltati.append({"passo": nome, "fonte": fonti_del_piano.get(nome) or nome})


    base = giro.get("esito") or "non_finito"
    dal_registro = _DAL_REGISTRO.get((run or {}).get("esito") or "")
    discorda = False


    discorda_verso: str | None = None
    if vivo or base == "in_corso":
        esito = "in_corso"
    elif dal_registro == "interrotto" and (giro.get("fermato") or base == "fermato"):




        esito = "interrotto"
    elif giro.get("fermato") or base == "fermato" or dal_registro == "fermato":
        esito = "fermato"
    elif base in ("interrotto", "non_finito"):
        esito = (
            "fallito"
            if dal_registro == "fallito"
            else ("interrotto" if dal_registro == "interrotto" else base)
        )
    elif dal_registro == "fallito" or (
        critici is not None
        and any(
            n["tipo"] == "rilettura" and n["passo"] != finale and critici(n["passo"])
            for n in non_chiusi
        )
    ):
        esito = "fallito"
    elif non_chiusi or saltati or base == "incompleto":


        esito = "incompleto"


        al_giro_dopo = set(giro.get("fonti_al_giro_dopo") or [])
        veri = [
            n for n in non_chiusi if not (n["tipo"] == "lettura" and n["fonte"] in al_giro_dopo)
        ]
        discorda = (
            dal_registro == "finito"
            and bool(run)
            and (bool(veri) or (not saltati and not non_chiusi))
        )
        discorda_verso = "registro_ok" if discorda else None
    elif dal_registro in ("incompleto", "interrotto", "non_finito"):

        esito = max(("finito", dal_registro), key=_PEGGIORE.index)
        discorda = True
        discorda_verso = "registro_peggio"
    else:
        esito = "finito"


    incompleto_per_continua = False
    if esito == "finito" and continua_nel_run:
        esito = "incompleto"
        incompleto_per_continua = True


    scarico_passi = [passi[n] for n in fonti_del_piano if n in passi]

    def ora_del_passo(p: dict) -> str | None:
        ""

        if p.get("ripreso") and ore_prima_passi.get(p.get("id")):
            return ore_prima_passi[p["id"]]
        return p.get("ora")

    ore_chiuse = [
        ora_del_passo(p)
        for p in scarico_passi
        if ora_del_passo(p) and p.get("stato") in ("fatto", "fallito")
    ]
    fine_scarico = (
        max(ore_chiuse) if ore_chiuse else (giro.get("fine") if tipo == "scarico" else None)
    )
    per_fonte: dict[str, list[str]] = {}
    for nome, fonte in fonti_del_piano.items():
        per_fonte.setdefault(fonte, []).append((passi.get(nome) or {}).get("stato") or "da_fare")
    chiuse = sum(all(s in _CHIUSO for s in stati) for stati in per_fonte.values())
    fonti = {"chiuse": chiuse, "totale": len(per_fonte)}
    if vivo and fine_scarico is None:
        esito_scarico = "in_corso"
    elif chiuse == fonti["totale"]:
        esito_scarico = "fatto"
    elif any(s == "da_fare" for st in per_fonte.values() for s in st) and not giro.get("fine"):
        esito_scarico = "in_corso" if vivo else "non_chiuso"
    else:
        esito_scarico = "non_chiuso"
    fasi = [
        {
            "id": "scarico",
            "inizio": inizio_run,
            "fine": fine_scarico,
            "durata_s": _secondi(inizio_run, fine_scarico),
            "esito": esito_scarico,

            "prima": bool(cp)
            and bool(scarico_passi)
            and all(p.get("ripreso") for p in scarico_passi),



            "conto": {"chiusi": chiuse, "totale": fonti["totale"], "unita": "fonti"}
            if fonti["totale"]
            else None,
        }
    ]
    copia_p = passi.get("backup-kb") or {}
    copia = None
    if copia_p:
        copia = {
            "inizio": fine_scarico,
            "fine": copia_p.get("ora"),
            "durata_s": _secondi(fine_scarico, copia_p.get("ora")),
            "esito": {"fatto": "fatto", "da_fare": "da_fare", "in_corso": "in_corso"}.get(
                copia_p.get("stato") or "", "non_chiuso"
            ),
        }
    fin = passi.get(finale) if finale else None
    inizio_rilettura = None
    if fin and fin.get("ora"):
        t = _dt(fin["ora"])
        dur = fin.get("durata_totale_s") or fin.get("durata_s")
        inizio_rilettura = t - timedelta(seconds=float(dur)) if t and dur else None
    ore = _ore_degli_stadi(stadi_passi, inizio_rilettura or _dt(copia_p.get("ora")))

    def chiuso_prima(s: dict) -> bool:
        ""
        return s.get("stato") == "saltato" and s["id"] in ore_prima_stadi

    for s in stadi_passi:
        if chiuso_prima(s):
            a, b = (list(ore_prima_stadi[s["id"]]) + [None, None])[:2]
            ore[s["id"]] = (_dt(a) or _dt(b), _dt(b))
    fase_di = fase_dello_stadio or {}
    gia_aperta = False
    for fid in FASI[1:]:
        membri = [s for s in stadi_passi if fase_di.get(s["id"]) == fid]
        tempi = [ore[s["id"]] for s in membri if s["id"] in ore and ore[s["id"]][0]]
        inizio = min((a for a, _ in tempi), default=None)
        fine = max((b for _, b in tempi if b), default=None)
        aspettano: list[str] = []
        a_meta = False
        if membri:
            esito_fase = _fase_esito(
                ["fatto" if chiuso_prima(s) else (s.get("stato") or "da_fare") for s in membri]
            )


            aspettano = [s["id"] for s in membri if s["id"] in al_giro_dopo]
            a_meta = bool(aspettano) and esito_fase in ("fatto", "saltato")
            if a_meta:
                esito_fase = "non_chiuso"
        elif stadi_passi:

            esito_fase = "saltato"
        elif fin and fin.get("stato") == "fatto":
            esito_fase = "fatto"
        else:




            aperta = vivo and fin and esito_scarico != "in_corso" and not gia_aperta
            esito_fase = "in_corso" if aperta else "da_fare"
            gia_aperta = gia_aperta or aperta
        fase = {
            "id": fid,
            "inizio": _iso(inizio),
            "fine": _iso(fine),
            "durata_s": round((fine - inizio).total_seconds()) if inizio and fine else None,
            "esito": esito_fase,
        }
        if membri:

            fase["conto"] = _conto_passi(
                ["fatto" if chiuso_prima(s) else (s.get("stato") or "da_fare") for s in membri]
            )
        if aspettano:

            fase["continua"] = aspettano
            if a_meta:
                fase["a_meta"] = True
        if membri and all(chiuso_prima(s) for s in membri):

            fase["prima"] = True
        fasi.append(fase)

    stadi = None
    nel_run = [s for s in stadi_passi if s["id"] not in fuori_run]
    if stadi_passi:
        morti = sum(s.get("stato") == "fallito" for s in nel_run)


        stadi_saltati = sum(
            s.get("stato") == "saltato" and s["id"] not in al_giro_dopo for s in nel_run
        )
        fatti_ = sum(s.get("stato") == "fatto" and s["id"] not in al_giro_dopo for s in nel_run)

        stadi = {"chiusi": fatti_ + (0 if morti else stadi_saltati), "totale": len(nel_run)}
        if step_run and tipo == "full_run":


            stadi = {
                "chiusi": stadi["chiusi"] + (1 if esito_scarico == "fatto" else 0),
                "totale": stadi["totale"] + 1,
                "fuori": len(fuori_run & {s["id"] for s in stadi_passi}),
            }

    da_riprendere = [
        {
            "passo": p["id"],
            "fonte": fonti_del_piano.get(p["id"], p["id"]),
            "parti": list(p["da_riprendere"]),
        }
        for p in scarico_passi
        if p.get("da_riprendere")
    ]
    fine_intera = giro.get("fine_intera") or giro.get("fine")





    fermo_alle = None if (fine_intera or vivo) else ((run or {}).get("fine") or giro.get("inizio"))



    fermato_da = None
    if esito == "fermato":
        fermato_da = (run or {}).get("fermato_da") or (
            "richiesta" if run and not run.get("da_terminale") else "fuori"
        )
    return {
        "schema": SCHEMA,
        "run_id": (run or {}).get("run_id"),
        "origine": origine,
        "cartella": giro.get("cartella"),
        "tipo": tipo,
        "finale": finale,
        "esito": esito,
        "salute": "neutra" if (tipo == "scarico" and esito == "finito") else SALUTE[esito],
        "simbolo": "pallino" if (tipo == "scarico" and esito == "finito") else SIMBOLO[esito],

        "inizio": inizio_run,
        "inizio_ultima": giro.get("inizio") if cp else None,
        "riprese": int(cp.get("riprese") or 0),
        "cartella_origine": cp.get("cartella_origine"),
        "fine": fine_intera,
        "fermo_alle": fermo_alle,
        "fermato_da": fermato_da,
        "durata_s": _secondi(inizio_run, fine_intera),
        "fasi": fasi,
        "copia": copia,
        "fonti": fonti,
        "stadi": stadi,
        "non_chiusi": non_chiusi,

        "saltati": saltati,
        "da_riprendere": da_riprendere,

        "continua": continua,

        "continua_nel_run": continua_nel_run,

        "continua_motivi": {
            s["id"]: str(s.get("motivo") or "")
            for s in (rilettura or {}).get("stadi") or []
            if isinstance(s, dict) and s.get("id") in set(continua_nel_run)
        },
        "incompleto_per_continua": incompleto_per_continua,



        "livelli": [
            _livello(v, {f["id"]: f for f in fasi})
            for v in (rilettura or {}).get("livelli") or []
            if isinstance(v, dict) and v.get("fase")
        ]
        or None,
        "discorda": discorda,
        "discorda_verso": discorda_verso,

        "step_run": step_run,
    }


def _livello(v: dict, fasi: dict[str, dict]) -> dict:
    ""

    f = fasi.get(v.get("fase")) or {}
    prima = bool(f.get("prima"))
    return {
        "fase": v.get("fase"),
        "stato": "chiusa_prima" if prima else v.get("stato"),
        "conteggio": v.get("conteggio") if isinstance(v.get("conteggio"), int) else None,
        "ora_file": v.get("ora_file"),
        **({"fine": f.get("fine")} if prima else {}),
    }


def senza_stadi_ripartiti(fatti_: dict, ripartiti: list[str], quando: str | None = None) -> dict:
    ""






    via = set(ripartiti or [])
    if not via:
        return fatti_
    out = {**fatti_, "continua": [s for s in fatti_.get("continua") or [] if s not in via]}
    nel = list(fatti_.get("continua_nel_run") or [])
    tornati = [s for s in nel if s in via]
    out["continua_nel_run"] = [s for s in nel if s not in via]
    out["continua_motivi"] = {
        k: v for k, v in (fatti_.get("continua_motivi") or {}).items() if k not in via
    }
    if tornati and isinstance(fatti_.get("stadi"), dict):
        out["stadi"] = {**fatti_["stadi"], "chiusi": fatti_["stadi"]["chiusi"] + len(tornati)}
    if tornati and out["continua_nel_run"]:

        out["ripartiti_chiusi"] = {"stadi": tornati, "quando": quando}
    fasi = []
    chiuse_ora: set[str] = set()
    for f in fatti_.get("fasi") or []:
        aspettano = [s for s in f.get("continua") or [] if s not in via]
        n_via = len(f.get("continua") or []) - len(aspettano)
        if n_via and isinstance(f.get("conto"), dict):


            c = f["conto"]
            f = {**f, "conto": {**c, "chiusi": min(c["totale"], c["chiusi"] + n_via)}}
        if f.get("continua") and not aspettano:
            era_a_meta = bool(f.get("a_meta"))
            f = {k: v for k, v in f.items() if k not in ("continua", "a_meta")}
            if era_a_meta:
                f["esito"] = "fatto"
                chiuse_ora.add(f["id"])
                if quando:
                    f["ripartita"] = quando
        elif f.get("continua"):
            f = {**f, "continua": aspettano}
        fasi.append(f)
    out["fasi"] = fasi
    if chiuse_ora and fatti_.get("livelli"):

        out["livelli"] = [
            (
                {**v, "stato": "chiusa_dopo_ripartenza", "ripartita": quando}
                if quando
                else {**v, "stato": "fatto"}
            )
            if v.get("fase") in chiuse_ora and v.get("stato") == "continua"
            else v
            for v in fatti_["livelli"]
        ]
    if fatti_.get("incompleto_per_continua") and not out["continua_nel_run"]:
        out.update(
            esito="finito",
            salute=SALUTE["finito"],
            simbolo=SIMBOLO["finito"],
            incompleto_per_continua=False,
        )
    return out


def con_stadi_ripartiti_in_corso(fatti_: dict, stadi: list[str], quando: str | None) -> dict:
    ""




    gira = [s for s in fatti_.get("continua_nel_run") or [] if s in set(stadi or [])]
    if not gira:
        return fatti_
    out = {**fatti_, "ripartenza_in_corso": {"quando": quando, "stadi": gira}}
    fasi = []
    cambiate: set[str] = set()
    for f in fatti_.get("fasi") or []:
        aspettano = f.get("continua") or []
        if aspettano and f.get("a_meta") and all(s in gira for s in aspettano):
            f = {k: v for k, v in f.items() if k != "a_meta"}
            f["esito"] = "in_corso"
            f["ripartita"] = quando
            cambiate.add(f["id"])
        fasi.append(f)
    out["fasi"] = fasi
    if cambiate and fatti_.get("livelli"):
        out["livelli"] = [
            {**v, "stato": "ripartita_in_corso", "ripartita": quando}
            if v.get("fase") in cambiate and v.get("stato") == "continua"
            else v
            for v in fatti_["livelli"]
        ]
    return out


def con_stadi_caduti(fatti_: dict, cadute: list[dict], *, riparte: bool = False) -> dict:
    ""








    nel = set(fatti_.get("continua_nel_run") or [])
    gruppi = [{**g, "stadi": [x for x in g.get("stadi") or [] if x in nel]} for g in cadute or []]
    gruppi = [g for g in gruppi if g["stadi"]]
    if not gruppi:
        return fatti_
    via = [x for g in gruppi for x in g["stadi"]]
    motivi = {**(fatti_.get("continua_motivi") or {}), **{x: "caduta" for x in via}}
    causa = next(
        (c for c in ("login", "accesso") if any(g.get("causa") == c for g in gruppi)),
        gruppi[-1].get("causa") or "altro",
    )
    return {
        **fatti_,
        "continua_motivi": motivi,
        "ripartenza_caduta": {
            "stadi": via,
            "ora": gruppi[-1].get("ora"),
            "causa": causa,
            "riparte": bool(riparte),
            "gruppi": gruppi,
        },
    }


def ora_della_fine(fatti: dict) -> str | None:
    ""



    return (
        fatti.get("fine")
        or fatti.get("fermo_alle")
        or fatti.get("inizio_ultima")
        or fatti.get("inizio")
    )


def _ora_hh_mm(iso: str | None) -> str:
    ""
    return str(iso or "")[11:16]


def _uno_n(chiave: str, n: int) -> str:
    ""
    return f"{chiave}_1" if n == 1 else f"{chiave}_n"


def _ripreso_vivo(fatti: dict) -> bool:
    ""

    return (
        int(fatti.get("riprese") or 0) > 0
        and bool(fatti.get("inizio_ultima"))
        and fatti.get("inizio_ultima") != fatti.get("inizio")
    )


def _una_o_piu(t: dict, chiave: str, totale) -> str:
    ""
    if totale == 1 and f"{chiave}_1" in t:
        return t[f"{chiave}_1"]
    return t[chiave]


def _elenco(nomi: list[str], t: dict, fino_a: int = 3) -> str:
    if len(nomi) > fino_a:
        return ", ".join(nomi[:fino_a]) + " " + t["e_altri"].format(n=len(nomi) - fino_a)
    if len(nomi) > 1:
        return ", ".join(nomi[:-1]) + f" {t['e']} " + nomi[-1]
    return nomi[0] if nomi else ""


def _fermo_a(t: dict, chiave: str, fermo_a: str, **campi) -> str:
    ""


    if not fermo_a and f"{chiave}_rilettura" in t:
        return t[f"{chiave}_rilettura"].format(**campi)
    return t[chiave].format(stadio=fermo_a or t["nome_rilettura"], **campi)


def _solo_fonti(nc: list[dict]) -> bool:
    ""
    return all(n["tipo"] == "fonte" for n in nc)


def _cosa_non_chiusa(nc: list[dict], t: dict) -> str:
    ""




    conti = {tipo: sum(n["tipo"] == tipo for n in nc) for tipo in ("fonte", "lettura", "copia")}
    conti["rilettura"] = len(nc) - sum(conti.values())
    chiavi = {
        "fonte": "nc_fonti",
        "lettura": "nc_letture",
        "copia": "nc_copia",
        "rilettura": "nc_step",
    }
    pezzi = [
        _una_o_piu(t, chiavi[tipo], quanti).format(n=quanti)
        for tipo, quanti in conti.items()
        if quanti
    ]
    return _elenco(pezzi, t)


def parole(
    fatti: dict | None,
    ripresa: dict | None,
    occupato_da: str | None,
    nome_fonte: Callable[[str], str],
    nome_stadio: Callable[[str], str],
    *,
    quando: Callable[[str | None], str],
    durata: Callable[[float | None], str],
    voce: Callable[[str | None, str], dict | None] | None = None,
    nome_run: str | None = None,
    testi: dict | None = None,
    capsula_testi: dict | None = None,
    saltato_testi: dict | None = None,
    run_unico: dict | None = None,
    riparte_da_solo: bool = False,
    nome_tentativo: str | None = None,
) -> dict | None:
    ""








    if not fatti:
        return None
    if testi is None or capsula_testi is None or saltato_testi is None:
        import sb_parole as P

        testi = testi if testi is not None else P.ESITO_RUN
        capsula_testi = capsula_testi if capsula_testi is not None else P.CAPSULA
        saltato_testi = saltato_testi if saltato_testi is not None else P.PASSO_SALTATO
    t = testi
    esito, tipo = fatti["esito"], fatti["tipo"]




    chi = fatti.get("fermato_da")
    chi_k = (
        f"fermato_{chi}"
        if esito == "fermato" and chi in ("app", "terminale", "richiesta", "fuori")
        else esito
    )
    nc = fatti.get("non_chiusi") or []
    saltati = fatti.get("saltati") or []

    aspettano = list(fatti.get("continua_nel_run") or [])
    solo_aspettano = (
        esito == "incompleto"
        and bool(aspettano)
        and not nc
        and not saltati
        and "successo_continua_n" in t
    )
    motivi = fatti.get("continua_motivi") or {}


    in_corso = fatti.get("ripartenza_in_corso") or {}
    girano = [s for s in aspettano if s in set(in_corso.get("stadi") or [])]

    caduta = fatti.get("ripartenza_caduta") or {}
    caduti = [s for s in aspettano if s in set(caduta.get("stadi") or []) and s not in set(girano)]
    attesa = [s for s in aspettano if s not in set(girano) and s not in set(caduti)]

    per_abbonamento = bool(attesa) and all(motivi.get(s) == "senza_abbonamento" for s in attesa)
    fasi = {f["id"]: f for f in fatti.get("fasi") or []}
    fine_scarico = (fasi.get("scarico") or {}).get("fine")

    q_fine = quando(ora_della_fine(fatti))

    def nome_di(n: dict) -> str:
        if n["tipo"] == "fonte" or n["tipo"] == "lettura":
            return nome_fonte(n["fonte"])
        if n["tipo"] == "copia":
            return t["nome_copia"]
        return nome_stadio(n["passo"])

    nomi = {n["passo"]: nome_di(n) for n in nc}
    st = saltato_testi

    for s in saltati:
        nomi.setdefault(s["passo"], nome_fonte(s["fonte"]))

    def motivo_di(passo: str) -> str:
        return (st.get("motivi") or {}).get(passo) or st["motivo"]


    copia_f = fatti.get("copia") or {}
    if (fasi.get("scarico") or {}).get("esito") != "fatto" and (
        not fine_scarico or copia_f.get("esito") in (None, "da_fare")
    ):

        dove = t["durante_scarico"]
    elif fatti.get("copia") and fatti["copia"].get("esito") != "fatto":
        dove = t["durante_copia"]
    else:
        dove = t["durante_rilettura"]
    fermo_a = next((nomi[n["passo"]] for n in nc if n["tipo"] == "rilettura"), "")


    if esito == "in_corso" and _ripreso_vivo(fatti) and "successo_in_corso_ripreso" in t:


        successo = t["successo_in_corso_ripreso"].format(
            quando=quando(fatti.get("inizio")), quando_ripresa=quando(fatti.get("inizio_ultima"))
        )
    elif esito == "in_corso":
        successo = t["successo_in_corso"].format(quando=quando(fatti.get("inizio")))
    elif tipo == "scarico" and esito == "finito":
        successo = t["successo_scarico"].format(quando=quando(fine_scarico or fatti.get("fine")))
    elif esito == "finito":
        successo = t["successo_finito"].format(quando=q_fine, durata=durata(fatti.get("durata_s")))
    elif esito == "incompleto" and saltati and not nc:

        successo = st["successo_1" if len(saltati) == 1 else "successo_n"].format(
            quando=q_fine, durata=durata(fatti.get("durata_s")), n=len(saltati)
        )
    elif solo_aspettano:

        successo = t[_uno_n("successo_continua", len(aspettano))].format(
            quando=q_fine, durata=durata(fatti.get("durata_s")), n=len(aspettano)
        )
    elif esito == "incompleto" and "successo_incompleto_con" in t and not _solo_fonti(nc):


        successo = t["successo_incompleto_con"].format(
            quando=q_fine, durata=durata(fatti.get("durata_s")), cosa=_cosa_non_chiusa(nc, t)
        )
    elif esito == "incompleto":
        chiave = "successo_incompleto_1" if len(nc) == 1 else "successo_incompleto_n"
        successo = t[chiave].format(
            quando=q_fine, durata=durata(fatti.get("durata_s")), n=len(nc) or 1
        )
    elif esito == "fallito":
        successo = _fermo_a(t, "successo_fallito", fermo_a, quando=q_fine)
    else:
        successo = (t.get(f"successo_{chi_k}") or t[f"successo_{esito}"]).format(
            quando=q_fine, fase=dove
        )


    fonti, stadi = fatti.get("fonti") or {}, fatti.get("stadi")
    manca = ""

    a_fonti, b_fonti = fonti.get("chiuse", 0), fonti.get("totale", 0)
    if esito == "finito" and tipo == "scarico":
        manca = _una_o_piu(t, "manca_scarico", b_fonti).format(a=a_fonti, b=b_fonti)
    elif esito == "finito":
        manca = (
            _una_o_piu(t, "manca_niente", b_fonti).format(
                a=a_fonti, b=b_fonti, c=stadi["chiusi"], d=stadi["totale"]
            )
            if stadi
            else _una_o_piu(t, "manca_niente_fonti", b_fonti).format(a=a_fonti, b=b_fonti)
        )
    elif esito == "fallito":
        manca = t["manca_fallito"]
    elif esito == "incompleto" and len(nc) == 1:
        n = nc[0]
        v = (voce(n.get("causa_id"), n["passo"]) if voce else None) or {}
        if n["tipo"] == "lettura":
            manca = t["manca_lettura"].format(nome=nomi[n["passo"]])
        else:
            manca = (
                _una_o_piu(t, "manca_una", n.get("tentativi") or 1)
                .format(
                    nome=nomi[n["passo"]], n=n.get("tentativi") or 1, causa=v.get("causa") or ""
                )
                .strip()
            )
    elif esito == "incompleto" and nc:
        manca = t["manca_tante"].format(elenco=_elenco([nomi[n["passo"]] for n in nc], t))
    if saltati and esito not in ("in_corso", "fallito"):

        if len(saltati) == 1:
            s = saltati[0]
            detto = st["manca_1"].format(nome=nomi[s["passo"]], motivo=motivo_di(s["passo"]))
        else:
            detto = st["manca_n"].format(elenco=_elenco([nomi[s["passo"]] for s in saltati], t))
        manca = " ".join(x for x in (manca, detto) if x)
    if esito in ("finito", "incompleto") and fatti.get("da_riprendere"):
        cosa = _elenco([nome_fonte(d["fonte"]) for d in fatti["da_riprendere"]], t)
        manca = " ".join(x for x in (manca, t["riprende_dopo"].format(cosa=cosa)) if x)
    if solo_aspettano:


        pezzi = []
        if attesa:
            chiave = "manca_aspetta_abbonamento" if per_abbonamento else "manca_al_giro_dopo"
            pezzi.append(
                t[_uno_n(chiave, len(attesa))].format(
                    elenco=_elenco([nome_stadio(s) for s in attesa], t)
                )
            )
        if girano and "manca_ripartiti_in_corso_n" in t:

            pezzi.append(
                t[_uno_n("manca_ripartiti_in_corso", len(girano))].format(
                    elenco=_elenco([nome_stadio(s) for s in girano], t),
                    ora=_ora_hh_mm(in_corso.get("quando")),
                )
            )
        if caduti and "manca_caduti_n" in t:


            gruppi_c = caduta.get("gruppi") or [
                {"stadi": caduti, "ora": caduta.get("ora"), "causa": caduta.get("causa")}
            ]
            for gr in gruppi_c:
                quali = [x for x in gr["stadi"] if x in set(caduti)]
                if not quali:
                    continue
                perche_c = t.get(f"perche_caduti_{gr.get('causa') or 'altro'}", "")
                pezzi.append(
                    t[
                        _uno_n("manca_caduti" if perche_c else "manca_caduti_senza", len(quali))
                    ].format(
                        elenco=_elenco([nome_stadio(x) for x in quali], t),
                        ora=_ora_hh_mm(gr.get("ora")),
                        perche=perche_c,
                    )
                )
            if any(gr.get("causa") == "login" for gr in gruppi_c):
                pezzi.append(t["caduti_login"])
        chiusi_r = fatti.get("ripartiti_chiusi") or {}
        if chiusi_r.get("stadi") and "manca_ripartiti_chiusi_n" in t:

            pezzi.append(
                t[_uno_n("manca_ripartiti_chiusi", len(chiusi_r["stadi"]))].format(
                    elenco=_elenco([nome_stadio(s) for s in chiusi_r["stadi"]], t),
                    ora=_ora_hh_mm(chiusi_r.get("quando")),
                )
            )
        manca = " ".join(x for x in (manca, *pezzi) if x)
    elif fatti.get("continua"):
        manca = " ".join(x for x in (manca, t["manca_continua"]) if x)
    if fatti.get("discorda"):


        verso = fatti.get("discorda_verso") or (
            "registro_ok" if fatti.get("non_chiusi") else "registro_peggio"
        )
        frase = (
            t.get("discorda_registro_ok", t["discorda"])
            if verso == "registro_ok"
            else t["discorda"]
        )
        manca = " ".join(x for x in (manca, frase) if x)


    azione, da_fare, perche_niente = None, "", ""
    if occupato_da:
        perche_niente = occupato_da
    elif esito == "in_corso":
        pass
    elif esito == "finito" and tipo == "scarico" and run_unico:

        azione = {"tipo": "modo", "arg": "tutto", "etichetta": run_unico["rileggi"]}
    elif esito == "finito" and tipo == "scarico":
        azione = {"tipo": "modo", "arg": "ingest", "etichetta": t["rileggi"]}
    elif esito == "finito":
        da_fare = t["da_fare_niente"]
    elif esito == "incompleto" and saltati and not nc:

        da_fare = st["da_fare"]
    elif solo_aspettano and caduti and not attesa and caduta.get("riparte"):



        chiave_c = {
            "login": "da_fare_caduti_riparte_login",
            "accesso": "da_fare_caduti_riparte_accesso",
        }.get(caduta.get("causa") or "", "da_fare_riparte_da_solo")
        da_fare = t[_uno_n(chiave_c, len(caduti))]
    elif solo_aspettano and caduti and not attesa and not (ripresa and ripresa.get("possibile")):


        chiave_c = (
            "da_fare_caduti_login" if caduta.get("causa") == "login" else "da_fare_al_giro_dopo"
        )
        da_fare = t[_uno_n(chiave_c, len(caduti))]
        azione = (
            {"tipo": "run", "arg": "", "etichetta": run_unico["run"]}
            if run_unico
            else {"tipo": "full", "arg": "", "etichetta": t["run_full"]}
        )
    elif solo_aspettano and not attesa and not caduti:


        pass
    elif (
        solo_aspettano
        and caduti
        and not (caduta.get("riparte") and per_abbonamento and riparte_da_solo)
        and not (ripresa and ripresa.get("possibile"))
    ):


        chiave_c = (
            "da_fare_caduti_login" if caduta.get("causa") == "login" else "da_fare_al_giro_dopo"
        )
        da_fare = t[_uno_n(chiave_c, len(caduti) + len(attesa))]
        azione = (
            {"tipo": "run", "arg": "", "etichetta": run_unico["run"]}
            if run_unico
            else {"tipo": "full", "arg": "", "etichetta": t["run_full"]}
        )
    elif solo_aspettano and per_abbonamento and riparte_da_solo:



        da_fare = t[_uno_n("da_fare_riparte_da_solo", len(attesa) + len(caduti))]
    elif solo_aspettano and not (ripresa and ripresa.get("possibile")):

        da_fare = t[_uno_n("da_fare_al_giro_dopo", len(attesa))]
        azione = (
            {"tipo": "run", "arg": "", "etichetta": run_unico["run"]}
            if run_unico
            else {"tipo": "full", "arg": "", "etichetta": t["run_full"]}
        )
    else:
        uno = nc[0] if len(nc) == 1 else None
        v = (voce(uno.get("causa_id"), uno["passo"]) if (voce and uno) else None) or {}
        if esito == "incompleto" and uno and uno.get("chi") == "tu" and v.get("azione") is not None:
            azione, da_fare = v.get("azione"), v.get("rimedio") or ""
        elif ripresa and ripresa.get("possibile"):
            azione, da_fare = ripresa.get("azione"), ripresa.get("frase") or ""
        elif ripresa:
            azione, perche_niente = ripresa.get("azione"), ripresa.get("perche") or ""
        elif run_unico:

            azione = {"tipo": "run", "arg": "", "etichetta": run_unico["run"]}
            da_fare = t["da_fare_prossimo"]
        else:
            azione = {"tipo": "full", "arg": "", "etichetta": t["run_full"]}
            da_fare = t["da_fare_prossimo"]


    c = capsula_testi
    frase = c["scarico" if tipo == "scarico" else "full_run"].format(
        quando=quando(fatti.get("inizio"))
    )
    if esito == "fallito":
        coda = _fermo_a(t, "capsula_fallito", fermo_a)
    elif esito == "finito":
        coda = c["senza_rilettura"] if tipo == "scarico" else ""
    else:
        coda = c.get(chi_k) or c.get(esito) or c["non_finito"]
    if coda:
        frase = f"{frase}, {coda}"
    nome = nome_run or (t["nome_scarico"] if tipo == "scarico" else t["nome_full_run"])
    chiave_titolo = f"titolo_{'scarico' if (tipo == 'scarico' and esito == 'finito') else esito}"
    if chi_k != esito and f"titolo_{chi_k}" in t:
        chiave_titolo = f"titolo_{chi_k}"

    def titolo_con(n: str) -> str:
        if esito == "fallito":
            return _fermo_a(t, chiave_titolo, fermo_a, nome=n)
        return t[chiave_titolo].format(nome=n, stadio=fermo_a or t["nome_rilettura"])

    titolo = titolo_con(nome)

    di_prima = (
        {"nome_del_tentativo": nome_tentativo, "titolo_del_tentativo": titolo_con(nome_tentativo)}
        if nome_tentativo and nome_tentativo != nome
        else {}
    )



    if not aspettano:
        continua_come = ""
    elif caduti and not attesa:


        continua_come = "caduta_riparte" if caduta.get("riparte") else "caduta"
    elif not attesa:
        continua_come = "in_corso"
    elif caduti and not (caduta.get("riparte") and per_abbonamento and riparte_da_solo):


        continua_come = "prossimo_run"
    elif solo_aspettano and per_abbonamento and riparte_da_solo:
        continua_come = "riparte_da_solo"
    else:
        continua_come = "prossimo_run"
    return {
        "continua_come": continua_come,
        "righe": {"successo": successo, "manca": manca, "da_fare": da_fare, "titolo": titolo},

        "nome": nome,
        "nomi": nomi,
        "azione": azione,

        "niente_da_fare": azione is None and not perche_niente and not solo_aspettano,
        "perche_niente": perche_niente,
        "capsula": {"frase": frase},
        **di_prima,
    }


def esito_run(fatti_: dict | None, parole_: dict | None) -> dict | None:
    ""
    if not fatti_:
        return None

    return {**fatti_, **(parole_ or {}), "vivo": fatti_.get("esito") == "in_corso"}

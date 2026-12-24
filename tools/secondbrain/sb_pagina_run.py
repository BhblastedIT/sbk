""

















from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime

import sb_esito_run as ESITO
import sb_parole as P
from sb_forma import numero
from sb_lingua import L




SCHEMA = 1


FASI_IDS = tuple(f["id"] for f in P.FASI)


_STATI_TRATTO = ("fatto", "non_chiuso", "saltato", "da_fare", "in_corso")


PESO_FUORI = 1.0


_SEGNO_FERMO = {"incompleto": "attenzione", "fallito": "errore"}


def cifra(n: int | float | None) -> str:
    ""
    if n is None:
        return ""
    return numero(n)


def ora(iso: str | float | None) -> str:
    ""
    if iso is None or iso == "":
        return ""
    try:
        if isinstance(iso, int | float):
            t = datetime.fromtimestamp(float(iso))
        else:
            t = datetime.strptime(str(iso)[:19], "%Y-%m-%dT%H:%M:%S")
    except (TypeError, ValueError, OSError):
        return ""
    return f"{t:%H:%M}"


def _momento(iso: str | float | None) -> datetime | None:
    ""
    if iso is None or iso == "":
        return None
    try:
        if isinstance(iso, int | float):
            return datetime.fromtimestamp(float(iso))
        return datetime.strptime(str(iso)[:19], "%Y-%m-%dT%H:%M:%S")
    except (TypeError, ValueError, OSError):
        return None


def giorno_di(iso: str | float | None, adesso: float | None = None, *, corto: bool = False) -> str:
    ""



    t = _momento(iso)
    if t is None:
        return ""
    oggi = datetime.fromtimestamp(time.time() if adesso is None else adesso).date()
    giorni = (t.date() - oggi).days
    if giorni == 0:
        return ""
    if abs(giorni) <= 6:
        if corto:
            return P.GIORNI_CORTI[t.weekday()]
        if giorni == 1:
            return P.GIORNO_VICINO["domani"]
        if giorni == -1:
            return P.GIORNO_VICINO["ieri"]
        return P.GIORNI[t.weekday()]
    if corto:
        return L(f"{t.day} {P.MESI_CORTI[t.month - 1]}", f"{P.MESI_CORTI[t.month - 1]} {t.day}")
    return L(
        f"{'l' + chr(39) if t.day in (8, 11) else 'il '}{t.day} {P.MESI[t.month - 1]}",
        f"{P.MESI[t.month - 1]} {t.day}",
    )


def ora_detta(
    t: dict,
    chiave: str,
    iso: str | float | None,
    adesso: float | None = None,
    *,
    corto: bool = False,
) -> str:
    ""

    giorno = giorno_di(iso, adesso, corto=corto)
    if giorno and f"{chiave}_giorno" in t:
        return t[f"{chiave}_giorno"].format(giorno=giorno, ora=ora(iso))
    return t[chiave].format(ora=ora(iso))


def _epoch(iso: str | None) -> float | None:
    try:
        return datetime.strptime(str(iso)[:19], "%Y-%m-%dT%H:%M:%S").timestamp()
    except (TypeError, ValueError):
        return None






_SEGNO_LIVELLO = {
    "fatto": "ok",
    "fermo": "attenzione",
    "continua": "attenzione",
    "niente_di_nuovo": "ok",
    "fuori": "vuoto",

    "chiusa_prima": "ok",

    "ripartita_in_corso": "attenzione",
    "chiusa_dopo_ripartenza": "ok",
}


def _livelli(esito: dict) -> dict:
    ""

    voci = esito.get("livelli") or []
    if not voci:
        return {}
    t = P.PAGINA_RUN
    nomi = {f["id"]: f["nome"] for f in P.FASI}
    righe = []
    for v in voci:
        stato = str(v.get("stato") or "")
        testo = t.get(f"livello_{stato}", stato)
        if stato == "chiusa_prima" and v.get("fine") and "livello_chiusa_prima" in t:

            testo = ora_detta(t, "livello_chiusa_prima", v["fine"])
        elif stato in ("ripartita_in_corso", "chiusa_dopo_ripartenza") and v.get("ripartita"):

            testo = ora_detta(t, f"livello_{stato}", v["ripartita"])
        elif (
            stato == "continua"
            and esito.get("continua_come") in ("caduta", "caduta_riparte")
            and (esito.get("ripartenza_caduta") or {}).get("ora")
            and "livello_continua_caduta" in t
        ):


            chiave = (
                "livello_continua_caduta_riparte"
                if esito.get("continua_come") == "caduta_riparte"
                else "livello_continua_caduta"
            )
            testo = ora_detta(t, chiave, esito["ripartenza_caduta"]["ora"])
        elif stato == "continua" and esito.get("continua_come") == "riparte_da_solo":


            testo = t.get("livello_continua_riparte", testo)
        n = v.get("conteggio")
        if isinstance(n, int) and stato == "fatto":
            conto = (t["livello_conteggio_1"] if n == 1 else t["livello_conteggio"]).format(
                n=cifra(n)
            )
            testo = f"{testo} · {conto}"
        righe.append(
            {
                "segno": _SEGNO_LIVELLO.get(stato, "vuoto"),
                "etichetta": nomi.get(v.get("fase"), str(v.get("fase"))),
                "testo": testo,
            }
        )
    return {"livelli": righe, "livelli_titolo": t["livelli_titolo"]}


def testa(esito: dict | None) -> dict | None:
    ""
    if not esito or not esito.get("righe"):
        return None
    t = P.PAGINA_RUN
    righe_esito = esito["righe"]
    stato = esito.get("esito")
    fonti, stadi = esito.get("fonti") or {}, esito.get("stadi")

    a_fonti, b_fonti = fonti.get("chiuse", 0), fonti.get("totale", 0)
    if stadi:
        conti = P.una_o_piu(t, "conti_fatti", b_fonti).format(
            a=a_fonti, b=b_fonti, c=stadi["chiusi"], d=stadi["totale"]
        )
    else:
        conti = P.una_o_piu(t, "conti_fatti_fonti", b_fonti).format(a=a_fonti, b=b_fonti)
    righe: list[dict] = []
    if stato == "in_corso":
        pass
    elif stato == "finito":
        righe.append(
            {
                "segno": "ok",
                "etichetta": t["riga_fatto"],
                "testo": righe_esito.get("manca") or conti,
            }
        )
    else:
        righe.append({"segno": "ok", "etichetta": t["riga_fatto"], "testo": conti})
        if righe_esito.get("manca"):
            righe.append(
                {
                    "segno": _SEGNO_FERMO.get(stato or "", "attenzione"),

                    "etichetta": t["riga_fermo"]
                    if stato == "fermato"
                    else t.get("riga_non_chiuso", t["riga_fermo"]),
                    "testo": righe_esito["manca"],
                }
            )
    da_fare = righe_esito.get("da_fare") or esito.get("perche_niente") or ""
    niente = stato == "finito" and esito.get("niente_da_fare") and not esito.get("perche_niente")
    if stato != "in_corso" and not niente and (da_fare or esito.get("azione")):
        righe.append({"segno": "vuoto", "etichetta": t["riga_prossimo"], "testo": da_fare})
    inizio = esito.get("inizio")
    return {
        **_livelli(esito),
        "simbolo": esito.get("simbolo") or "pallino",
        "salute": esito.get("salute") or "neutra",
        "titolo": righe_esito.get("successo") or "",
        "destra": _destra(t, esito.get("nome") or "", inizio, int(esito.get("riprese") or 0))
        if inizio
        else "",
        "righe": righe,
        "azione": esito.get("azione"),
        "perche_niente": esito.get("perche_niente") or "",
        "niente": P.ESITO_RUN["da_fare_niente"] if niente else "",
        "run_id": esito.get("run_id"),
        "vivo": bool(esito.get("vivo")),
    }


def stato_del_run(stato: dict) -> str:
    ""



    run_app = stato.get("run_app") or {}
    if run_app.get("vivo"):
        pausa = (run_app.get("comandi") or {}).get("pausa") or {}
        if pausa.get("in_pausa"):
            return "pausa"
        if pausa.get("richiesta"):
            return "pausa_chiesta"
        return "vivo"
    if (stato.get("da_fuori") or {}).get("attivo"):
        return "vivo"
    if stato.get("modelli_al_giro_dopo") and not stato.get("ripresa"):


        return "modelli_al_giro_dopo"
    if stato.get("ripresa") or (stato.get("esito_run") or {}).get("salute") == "errore":
        return "fermo"
    if _solo_step_al_giro_dopo(stato.get("esito_run")):


        return "continua"
    return ""


def _solo_step_al_giro_dopo(esito: dict | None) -> bool:
    ""

    e = esito or {}
    return (
        e.get("esito") == "incompleto"
        and bool(e.get("continua_nel_run"))
        and not e.get("non_chiusi")
        and not e.get("saltati")
    )


def testa_col_run(t: dict | None, stato_run: str, comandi: dict | None) -> dict | None:
    ""



    if not t:
        return t
    pt = P.PAGINA_RUN
    if stato_run == "pausa":
        titolo = (comandi or {}).get("titolo_pausa") or pt["titolo_in_pausa"]
        return {**t, "simbolo": "pausa", "salute": "neutra", "titolo": titolo, "in_pausa": True}
    if stato_run == "pausa_chiesta":
        titolo = (
            pt["titolo_pausa_chiesta"].format(titolo=t["titolo"])
            if t.get("titolo")
            else pt["titolo_solo_pausa_chiesta"]
        )
        return {**t, "titolo": titolo, "pausa_chiesta": True}
    return t


def coda_di_testa(stato_run: str, esito: dict | None = None) -> str | None:
    ""









    g = P.GENERALE
    if stato_run == "continua":
        e = esito or {}
        if e.get("continua_come") == "in_corso":
            return g["coda_run_vivo"]
        n = len(e.get("continua_nel_run") or [])
        if n and "coda_run_continua_n" in g:
            return g["coda_run_continua_1"] if n == 1 else g["coda_run_continua_n"].format(n=n)
        return g.get("coda_run_continua")
    return {
        "pausa": g["coda_run_pausa"],
        "pausa_chiesta": g["coda_run_vivo"],
        "vivo": g["coda_run_vivo"],
        "fermo": g["coda_run_fermo"],
        "modelli_al_giro_dopo": g["coda_run_modelli_al_giro_dopo"],
    }.get(stato_run)


def _destra(t: dict, nome: str, inizio: str | float, riprese: int = 0) -> str:
    ""




    giorno = giorno_di(inizio)
    if riprese > 0 and "destra_riprese" in t:
        chiave = "destra_riprese_1" if riprese == 1 else "destra_riprese"
        if giorno:
            return t[f"{chiave}_giorno"].format(
                nome=nome, giorno=giorno, ora=ora(inizio), n=riprese
            )
        return t[chiave].format(nome=nome, ora=ora(inizio), n=riprese)
    if giorno and "destra_giorno" in t:
        return t["destra_giorno"].format(nome=nome, giorno=giorno, ora=ora(inizio))
    return t["destra"].format(nome=nome, ora=ora(inizio))





def _durate_fase(
    durate: dict[str, float], fase_di: dict[str, str], nome_di: dict[str, str]
) -> dict[str, float]:
    ""

    out: dict[str, float] = {}
    for sid, fid in fase_di.items():
        d = durate.get(nome_di.get(sid, sid))
        if d is not None and fid != "scarico":
            out[fid] = out.get(fid, 0.0) + float(d)
    l0 = [float(v) for k, v in durate.items() if k.startswith("l0:")]
    if l0:
        out["scarico"] = max(l0)
    return out


def barra(
    esito: dict | None,
    *,
    av: dict | None,
    stadi: list[dict],
    durate: dict[str, float],
    fase_di: dict[str, str],
    nome_di: dict[str, str],
    adesso: float | None = None,
    durata: Callable[[float | None], str],
    in_pausa: bool = False,
) -> dict | None:
    ""

    t = P.PAGINA_RUN
    adesso = time.time() if adesso is None else adesso
    fasi_esito = {f["id"]: f for f in (esito or {}).get("fasi") or []}
    tipiche = _durate_fase(durate, fase_di, nome_di)
    vivo = bool((esito or {}).get("vivo")) or bool(
        av and not av.get("esito") and av.get("tipo") == "giro"
    )
    previ = (av or {}).get("previsione") or {}
    nomi_fase = {f["id"]: f["nome"] for f in P.FASI}
    restano_per_nome = {x["fase"]: x.get("restano_s") for x in previ.get("fasi") or []}



    tagliate = {x["fase"] for x in previ.get("fasi") or [] if x.get("alla_scadenza")}
    dal_ritmo = previ.get("dal_ritmo") or {}
    dopo_il_taglio = False

    cursore: float | None = adesso
    tratti: list[dict] = []
    for fid in FASI_IDS:
        f = fasi_esito.get(fid) or {}
        stato = f.get("esito") if f.get("esito") in _STATI_TRATTO else "da_fare"

        if in_pausa and stato == "in_corso":
            stato = "da_fare"
        peso = f.get("durata_s") or tipiche.get(fid)



        if stato == "saltato":
            peso = PESO_FUORI
        conto = f.get("conto") or {}

        fonti = conto.get("unita") == "fonti"
        totale = conto.get("totale") or 0
        chiusi = min(conto.get("chiusi") or 0, totale)


        parte = None
        if stato == "fatto":
            parte = 1.0
        elif stato in ("in_corso", "non_chiuso") and totale:
            parte = chiusi / totale
        sotto = ""

        note: list[str] = []
        if stato == "fatto":
            sotto = ora(f.get("fine"))

            if sotto and (giorno := giorno_di(f.get("fine"), adesso, corto=True)):
                sotto = t["tratto_ora_giorno"].format(giorno=giorno, ora=sotto)
        elif stato == "non_chiuso" and f.get("a_meta") and "tratto_a_meta" in t:

            sotto = t["tratto_a_meta"]
        elif stato == "non_chiuso" and totale and chiusi < totale and "tratto_non_chiusi" in t:

            chiave = "tratto_fonti_non_chiuse" if fonti else "tratto_non_chiusi"
            sotto = t[chiave].format(n=totale - chiusi, totale=totale)
        elif stato == "non_chiuso":
            sotto = t["tratto_non_chiuso"]
        elif stato == "saltato":
            sotto = t["tratto_fuori"]
        elif vivo and not in_pausa and stato in ("in_corso", "da_fare"):
            resto = (
                previ.get("scarico_s") if fid == "scarico" else restano_per_nome.get(nomi_fase[fid])
            )
            if resto is None and stato == "da_fare":
                resto = tipiche.get(fid)
            fermata: float | None = None
            if cursore is not None and resto is not None:
                cursore += float(resto)
                if nomi_fase[fid] in tagliate and "tratto_si_ferma" in t:

                    sotto = ora_detta(t, "tratto_si_ferma", cursore, adesso, corto=True)
                    fermata = cursore
                    dopo_il_taglio = True
                elif dopo_il_taglio and "tratto_entro" in t:

                    sotto = ora_detta(t, "tratto_entro", cursore, adesso, corto=True)
                    note.append(t["aiuto_entro"])
                else:
                    sotto = ora_detta(t, "tratto_verso", cursore, adesso, corto=True)
            else:
                cursore = None
            if (
                dal_ritmo.get("fermo_dal")
                and dal_ritmo.get("fase") == nomi_fase[fid]
                and "aiuto_fermo" in t
            ):

                giorno = giorno_di(dal_ritmo["fermo_dal"], adesso)
                chiave = "aiuto_fermo_giorno" if giorno else "aiuto_fermo"
                note.append(
                    t[chiave].format(
                        nome=dal_ritmo.get("nome") or "",
                        giorno=giorno,
                        ora=ora(dal_ritmo["fermo_dal"]),
                    )
                )

                poi = dal_ritmo.get("poi") or []
                ferma_lui = _epoch(dal_ritmo.get("fermata")) if dal_ritmo.get("fermata") else None
                c_e_tempo = fermata is None or (ferma_lui is not None and ferma_lui < fermata - 60)
                if poi and c_e_tempo and "aiuto_poi" in t:
                    nomi = (
                        poi[0]
                        if len(poi) == 1
                        else f"{', '.join(poi[:-1])}{L(' e ', ' and ')}{poi[-1]}"
                    )
                    chiave = "aiuto_poi" if fermata is not None else "aiuto_poi_libero"
                    chiave = f"{chiave}_tanti" if len(poi) > 1 else chiave
                    note.append(t[chiave].format(nomi=nomi))
            if (
                dal_ritmo.get("fine")
                and dal_ritmo.get("fase") == nomi_fase[fid]
                and "aiuto_dal_ritmo" in t
            ):


                fine_ritmo = _epoch(dal_ritmo["fine"])


                ferma_lui = (
                    _epoch(dal_ritmo.get("fermata")) if dal_ritmo.get("fermata") else fermata
                )
                oltre = (
                    ferma_lui is not None and fine_ritmo is not None and fine_ritmo > ferma_lui + 60
                )
                giorno = giorno_di(dal_ritmo["fine"], adesso)

                base = "aiuto_dal_ritmo_finora" if dal_ritmo.get("finora") else "aiuto_dal_ritmo"
                chiave = f"{base}_oltre" if oltre else base
                chiave = f"{chiave}_giorno" if giorno else chiave
                note.append(
                    t[chiave].format(
                        nome=dal_ritmo.get("nome") or "", giorno=giorno, ora=ora(dal_ritmo["fine"])
                    )
                )

                poi = dal_ritmo.get("poi") or []


                fermato_in_fondo = (
                    oltre
                    and fermata is not None
                    and ferma_lui is not None
                    and ferma_lui >= fermata - 60
                )
                if poi and not fermato_in_fondo and "aiuto_poi" in t:
                    nomi = (
                        poi[0]
                        if len(poi) == 1
                        else f"{', '.join(poi[:-1])}{L(' e ', ' and ')}{poi[-1]}"
                    )
                    chiave = "aiuto_poi" if fermata is not None else "aiuto_poi_libero"
                    chiave = f"{chiave}_tanti" if len(poi) > 1 else chiave
                    note.append(t[chiave].format(nomi=nomi))
            if fermata is not None:
                note.append(ora_detta(t, "aiuto_scadenza", fermata, adesso))
        if stato == "in_corso" and not sotto and f.get("ripartita") and "tratto_ripartita" in t:

            sotto = ora_detta(t, "tratto_ripartita", f["ripartita"], adesso, corto=True)
        parola = t[f"stato_{stato}"]
        come = (esito or {}).get("continua_come")
        if stato == "non_chiuso" and f.get("a_meta") and "stato_a_meta" in t:

            parola = t.get(
                {
                    "riparte_da_solo": "stato_a_meta_riparte",
                    "prossimo_run": "stato_a_meta_prossimo",

                    "caduta": "stato_a_meta_caduta",
                    "caduta_riparte": "stato_a_meta_caduta_riparte",
                }.get(come or "", "stato_a_meta"),
                t["stato_a_meta"],
            )
        elif stato == "in_corso" and f.get("ripartita") and "stato_ripartita" in t:
            parola = ora_detta(t, "stato_ripartita", f["ripartita"], adesso)
        elif stato == "fatto" and f.get("ripartita") and "stato_fatto_ripartita" in t:

            parola = ora_detta(t, "stato_fatto_ripartita", f["ripartita"], adesso)
        elif stato == "fatto" and f.get("prima") and "stato_fatto_prima" in t:

            parola = t["stato_fatto_prima"]
        aiuto = (
            t["aiuto_tratto_durata"].format(
                nome=nomi_fase[fid], stato=parola, durata=durata(f["durata_s"])
            )


            if f.get("durata_s") and stato != "in_corso"
            else t["aiuto_tratto"].format(nome=nomi_fase[fid], stato=parola)
        )
        if parte is not None and stato != "fatto" and totale and "aiuto_conto" in t:
            chiave = "aiuto_conto_fonti" if fonti else "aiuto_conto"
            aiuto = f"{aiuto} {t[chiave].format(chiusi=chiusi, totale=totale)}"
        if note:
            aiuto = " ".join([aiuto, *note])
        tratti.append(
            {
                "id": fid,
                "nome": nomi_fase[fid],
                "peso": float(peso) if peso else 0.0,
                "stato": stato,
                "parte": parte,
                "sotto": sotto,
                "aiuto": aiuto,
            }
        )

    noti = [x["peso"] for x in tratti if x["peso"] > 0]
    media = sum(noti) / len(noti) if noti else 1.0
    for x in tratti:
        if x["peso"] <= 0:
            x["peso"] = media
    adesso_i = next((i for i, x in enumerate(tratti) if x["stato"] == "in_corso"), None)
    testa_vivo, fine, passo = "", "", ""
    if vivo:

        step_run = (esito or {}).get("step_run") or {}
        passo = passo_vivo(av, stadi, step_run)
        if step_run.get("posizione"):
            nomi_f = {f["id"]: f["nome"] for f in P.FASI}
            stadi = [
                {
                    "id": sid,
                    "posizione": P.ESITO_RUN["posizione_stadio"].format(
                        i=i, n=step_run["n"], fase=nomi_f.get(fase_di.get(sid, ""), "")
                    ),
                }
                for sid, i in step_run["posizione"].items()
            ]
        testa_vivo = posizione_viva(av, stadi)
        fine_prevista = previ.get("fine_prevista")
        if fine_prevista and not in_pausa:

            chiave_fine = "fine_run_scadenza" if previ.get("alla_scadenza") else "fine_run"
            fine = ora_detta(t, chiave_fine, fine_prevista, adesso)
    return {
        "nome": t["barra_nome"],
        "tratti": tratti,
        "adesso": adesso_i,
        "vivo": vivo,
        "testa": testa_vivo,
        "fine": fine,
        "passo": passo,
    }


def _stadio_vivo(av: dict | None, ids: set[str]) -> str | None:
    ""


    if not av:
        return None
    corrente = av.get("corrente") or {}
    if av.get("tipo") != "giro":
        return corrente.get("id")
    dentro = (av.get("dentro") or [None])[0]
    passi = {p["id"]: p for p in av.get("passi") or []}
    c = passi.get(corrente.get("id") or "")
    if c and not c.get("sorgente") and dentro:
        interno = (dentro.get("corrente") or {}).get("id")
        if interno in ids:
            return interno
    return "l0_download"


def passo_vivo(av: dict | None, stadi: list[dict], step_run: dict | None) -> str:
    ""


    sid = _stadio_vivo(av, {s["id"] for s in stadi})
    if not sid:
        return ""
    step_run = step_run or {}
    i = (step_run.get("posizione") or {}).get(sid)
    n = step_run.get("n")
    if not i:
        s = next((s for s in stadi if s.get("id") == sid), None) or {}
        i = s.get("numero_run")
        n = n or sum(1 for s in stadi if s.get("numero_run"))
    if not i or not n:
        return ""
    return P.ESITO_RUN["posizione_passo"].format(i=i, n=n)


def posizione_viva(av: dict | None, stadi: list[dict]) -> str:
    ""

    if not av:
        return ""
    posizione = {s["id"]: s.get("posizione") or "" for s in stadi}
    if av.get("tipo") != "giro":
        corrente = (av.get("corrente") or {}).get("id")
        return posizione.get(corrente or "", "")
    corrente = av.get("corrente") or {}
    dentro = (av.get("dentro") or [None])[0]
    passi = {p["id"]: p for p in av.get("passi") or []}
    c = passi.get(corrente.get("id") or "")
    if c and not c.get("sorgente") and dentro:
        interno = (dentro.get("corrente") or {}).get("id")
        if interno in posizione:
            return posizione[interno]
    if c and not c.get("sorgente"):

        return posizione.get("l0_download", "")
    sorgenti = [p for p in av.get("passi") or [] if p.get("sorgente")]
    fonti_tutte = {p["sorgente"] for p in sorgenti}
    fonti_chiuse = {
        s
        for s in fonti_tutte

        if all(p.get("stato") in ESITO.STATI_FONTE_CHIUSA for p in sorgenti if p["sorgente"] == s)
    }
    base = posizione.get("l0_download", "")
    if not fonti_tutte:
        return base
    conto = P.una_o_piu(P.ESITO_RUN, "denominatore_fonti", len(fonti_tutte)).format(
        a=len(fonti_chiuse), b=len(fonti_tutte)
    )
    return f"{base} · {conto}" if base else conto







_STATO_FONTE_PRIMA = ("fallito", "in_corso", "ritento", "interrotto")


def _stato_fonte(stati: list[str], finito: bool) -> str:
    for s in _STATO_FONTE_PRIMA:
        if s in stati:
            return s
    if stati and all(s in ESITO.STATI_FONTE_CHIUSA for s in stati):
        for s in (ESITO.STATO_PASSO_SALTATO, "saltato", "riprende"):
            if all(x == s for x in stati):
                return s
        return "fatto"

    if not finito and any(s in ESITO.STATI_PASSO_CHIUSI for s in stati):
        return "in_corso"
    return "da_fare"


def fonti_del_giro(av: dict | None) -> list[dict]:
    ""




    if not av or av.get("tipo") != "giro":
        return []
    finito = bool(av.get("fine"))
    ordine: list[str] = []
    per: dict[str, list[dict]] = {}
    for p in av.get("passi") or []:
        s = p.get("sorgente")
        if not s:
            continue
        if s not in per:
            ordine.append(s)
            per[s] = []
        per[s].append(p)
    out: list[dict] = []
    for s in ordine:
        passi = per[s]
        stati = [str(p.get("stato") or "da_fare") for p in passi]
        durate = [
            float(p["durata_totale_s"] if p.get("durata_totale_s") is not None else p["durata_s"])
            for p in passi
            if p.get("durata_totale_s") is not None or p.get("durata_s") is not None
        ]
        ore = [p["ora"] for p in passi if p.get("ora")]
        out.append(
            {
                "id": s,
                "nome": P.nome_fonte(s),
                "stato": _stato_fonte(stati, finito),
                "passi": [p["id"] for p in passi],
                "fatti": sum(1 for x in stati if x in ESITO.STATI_PASSO_CHIUSI),
                "chiusi_bene": sum(1 for x in stati if x in ESITO.STATI_FONTE_CHIUSA),
                "totale": len(passi),
                "durata_s": round(sum(durate), 1) if durate else None,
                "tentativi": max((int(p.get("tentativi") or 0) for p in passi), default=0),
                "ora": max(ore) if ore else None,
                "corrente": next((p["id"] for p in passi if p.get("stato") == "in_corso"), None),
            }
        )
    return out





def corsie(av: dict | None, durate: dict[str, float], adesso: float | None = None) -> dict | None:
    ""


    if not av or not av.get("corsie"):
        return None
    t = P.PAGINA_RUN
    adesso = time.time() if adesso is None else adesso
    passi = {p["id"]: p for p in av.get("passi") or []}
    correnti = {c["id"]: c for c in av.get("correnti") or []}
    voci: list[dict] = []
    for c in av["corsie"]:
        ids = list(c.get("passi") or [])
        nomi = [passi[i]["nome"] for i in ids if i in passi]
        nome = c.get("nome_vista") or c.get("etichetta")
        if not nome:
            nome = (
                nomi[0]
                if len(nomi) == 1
                else (
                    t["corsia_piu"].format(perno=nomi[0], n=len(nomi) - 1)
                    if nomi
                    else str(c.get("nome") or "")
                )
            )
        totale = c.get("totale") or len(ids) or 1
        frazione = c.get("frazione")
        if frazione is None:
            frazione = (c.get("fatti") or 0) / totale
        resto: float | None = 0.0
        for i in ids:
            p = passi.get(i)
            if not p or p.get("stato") in ESITO.STATI_PASSO_CHIUSI:
                continue
            tipica = durate.get(f"l0:{i}")
            if tipica is None:
                resto = None
                break
            gia = 0.0
            dalle = (correnti.get(i) or {}).get("dalle")
            if dalle and i == c.get("corrente"):
                gia = _trascorso(dalle, adesso)
            resto += max(0.0, float(tipica) - gia)
        fine_ts = c.get("fine_stimata")
        fine_epoch = (
            _epoch(fine_ts)
            if isinstance(fine_ts, str)
            else (adesso + resto if resto is not None else None)
        )
        finita = (c.get("fatti") or 0) >= totale and not c.get("corrente")
        corrente_nome = passi.get(c.get("corrente") or "", {}).get("nome")
        if finita:
            adesso_testo = t["corsia_finita"]
        elif corrente_nome and corrente_nome == nome:

            adesso_testo = ""
        elif corrente_nome:
            adesso_testo = t["corsia_adesso"].format(nome=corrente_nome)
        else:
            adesso_testo = t["corsia_attesa"]
        voci.append(
            {
                "id": str(c.get("nome") or nome),
                "nome": nome,
                "frazione": round(float(frazione), 3),
                "adesso": adesso_testo,
                "fine": ""
                if finita or fine_epoch is None
                else ora_detta(t, "corsia_fine", fine_epoch, adesso, corto=True),
                "fine_ts": None if finita else fine_epoch,
                "decide": bool(c.get("decide")),
                "aiuto": t["corsia_aiuto"].format(fatti=c.get("fatti") or 0, totale=totale),
            }
        )
    if not any(v["decide"] for v in voci):
        aperte = [v for v in voci if v["fine_ts"] is not None]
        if aperte:
            max(aperte, key=lambda v: v["fine_ts"])["decide"] = True
    for v in voci:
        if v["decide"]:
            v["aiuto"] = f"{v['aiuto']} {t['corsia_decide']}"
    voci.sort(key=lambda v: not v["decide"])
    insieme = sum(1 for v in voci if v["adesso"] not in (t["corsia_finita"], t["corsia_attesa"]))

    fine_max = max((v["fine_ts"] for v in voci if v["fine_ts"] is not None), default=None)
    for v in voci:
        v.pop("fine_ts", None)
    return {
        "titolo": t["corsie_titolo"],
        "insieme": t["corsie_insieme"].format(n=insieme) if insieme else "",
        "fine": ora_detta(t, "corsie_fine", fine_max, adesso) if fine_max is not None else "",
        "voci": voci,
    }


def _trascorso(dalle: str, adesso: float) -> float:
    ""
    anno = datetime.fromtimestamp(adesso).year
    try:
        t = datetime.strptime(f"{anno}/{dalle}", "%Y/%d/%m %H:%M:%S").timestamp()
    except ValueError:
        return 0.0
    if t > adesso + 86400:
        t = datetime.strptime(f"{anno - 1}/{dalle}", "%Y/%d/%m %H:%M:%S").timestamp()
    return max(0.0, adesso - t)





def _quante_voci(parti: list) -> int:
    ""

    n = 0
    for x in parti:
        testa = str(x).strip().split(" ", 1)[0]
        n += int(testa) if testa.isdigit() and int(testa) > 0 else 1
    return n


def coda_del_passo(p: dict) -> dict | None:
    ""

    t = P.PAGINA_RUN
    lavoro = p.get("lavoro") if isinstance(p.get("lavoro"), dict) else None
    parti_riprendere = list(p.get("da_riprendere") or [])
    ripresi = list(p.get("ripresi") or [])
    pezzi: list[str] = []
    niente = False
    if lavoro:
        da_rip = int(lavoro.get("da_riprendere") or 0)
        if lavoro.get("niente_di_nuovo") or (int(lavoro.get("fatti") or 0) == 0 and da_rip == 0):
            niente = True
        else:
            unita = P.UNITA_LAVORO.get(str(lavoro.get("unita")), P.UNITA_LAVORO["elemento"])
            n = int(lavoro.get("fatti") or 0)
            nome = unita[0] if n == 1 else unita[1]
            participio = unita[2] if n == 1 else unita[3]
            davanti = lavoro.get("davanti")
            if davanti:
                frase = t["lavoro_su"].format(
                    n=cifra(n), m=cifra(davanti), unita=nome, participio=participio
                )
            else:
                frase = t["lavoro_solo"].format(n=cifra(n), unita=nome)
            pezzi.append(" ".join(frase.split()))
    if niente and not parti_riprendere:
        return {"testo": t["niente_di_nuovo"], "niente": True, "aiuto": t["niente_di_nuovo_aiuto"]}
    cosa = P.RIPRESE.get(str(p.get("sorgente") or ""), P.RIPRESE[""])
    if ripresi:
        n = _quante_voci(ripresi)
        pezzi.append(
            t["ripresi"].format(
                n=cifra(n),
                cosa=cosa[0] if n == 1 else cosa[1],
                riprovati=cosa[2] if n == 1 else cosa[3],
            )
        )
    if parti_riprendere:
        n = _quante_voci(parti_riprendere)
        pezzi.append(t["da_riprendere"].format(n=cifra(n), cosa=cosa[0] if n == 1 else cosa[1]))


    aiuto = ""
    riprova = p.get("riprova") if p.get("stato") == "ritento" else None
    if isinstance(riprova, dict) and riprova.get("t") and riprova.get("n"):
        pezzi.append(P.ESITO_RUN["tentativo_di"].format(t=riprova["t"], n=riprova["n"]))
        aiuto = P.ESITO_RUN["ritento_aiuto"].format(t=riprova["t"], n=riprova["n"])
    if not pezzi:
        return None
    return {"testo": " · ".join(pezzi), "niente": False, "aiuto": aiuto}


def code_dei_passi(av: dict | None) -> dict[str, dict]:
    ""
    if not av:
        return {}
    out: dict[str, dict] = {}
    for p in av.get("passi") or []:
        c = coda_del_passo(p)
        if c:
            out[p["id"]] = c
    for dentro in av.get("dentro") or []:
        out.update(code_dei_passi(dentro))
    return out





def stadi_della_pipeline(
    stadi: list[dict],
    esito: dict | None,
    *,
    dipendenti: Callable[[str], list[str]] | None,
    coi_modelli: set[str],
    nome_fonte: Callable[[str], str],
) -> dict[str, dict]:
    ""


    t = P.ESITO_RUN
    nomi = {s["id"]: s.get("nome") or s["id"] for s in stadi}
    fermi: dict[str, str] = {}
    for n in (esito or {}).get("non_chiusi") or []:
        if n.get("tipo") == "rilettura" and dipendenti is not None and n.get("passo") in nomi:
            try:
                for d in dipendenti(n["passo"]):
                    fermi.setdefault(d, n["passo"])
            except KeyError:
                pass
    out: dict[str, dict] = {}
    for s in stadi:
        voce: dict = {"posizione": s.get("posizione") or ""}
        fermo = s.get("fermo_per") or fermi.get(s["id"])
        if fermo and s.get("salute") != "ok":
            nome = nomi.get(fermo, fermo)
            voce["fermo_per"] = t["fermo_per"].format(step=nome)
            voce["fermo_per_aiuto"] = t["fermo_per_aiuto"].format(step=nome)


        fonte = s.get("senza_fonte")
        if fonte:
            nome_f = nome_fonte(fonte)
            voce["senza_fonte"] = t["senza_fonte"].format(fonte=nome_f)
            voce["senza_fonte_aiuto"] = t["senza_fonte_aiuto"].format(fonte=nome_f)
        out[s["id"]] = voce
    return out





def pulsanti(azioni: dict | None) -> dict[str, dict]:
    ""

    if not azioni:
        return {}
    out: dict[str, dict] = {}
    for v in azioni.get("menu") or []:
        voce = {
            "possibile": bool(v.get("possibile", azioni.get("possibile", False))),
            "perche": v.get("perche") if "possibile" in v else azioni.get("perche", ""),
        }
        out.setdefault(v.get("tipo") or "", voce)
        out[v.get("id") or ""] = voce
    return out





def _misure(n: int) -> str:
    t = P.PAGINA_RUN
    if n <= 0:
        return t["foglio_mai"]
    return t["foglio_misura_1"] if n == 1 else t["foglio_misure_n"].format(n=n)


def foglio(
    stima: dict | None,
    *,
    azioni: dict | None,
    fonti_a_mano: list[str],
    doppia_conferma: bool,
    durata: Callable[[float | None], str],
    nome_stadio: Callable[[str], str],
) -> dict | None:
    ""


    t = P.PAGINA_RUN
    azioni = azioni or {}
    menu = azioni.get("menu") or []
    principale = azioni.get("principale")
    tipo = "run" if principale == "run" or any(v.get("id") == "run" for v in menu) else "full"
    stima = stima if isinstance(stima, dict) else None
    righe: list[dict] = []
    tratti: list[dict] = []
    cifra_testa, fine = "", ""
    modelli = (stima or {}).get("modelli") or None
    quota = None
    if (
        modelli
        and modelli.get("quota_pct_min") is not None
        and modelli.get("quota_pct_max") is not None
    ):
        quota = (modelli["quota_pct_min"], modelli["quota_pct_max"])
    abbonamento = (stima or {}).get("abbonamento_libero", True)
    if stima:
        step_di: dict[str, list[dict]] = {}
        for s in stima.get("step") or []:
            step_di.setdefault(s.get("fase") or "", []).append(s)
        for i, f in enumerate(stima.get("fasi") or [], 1):
            sec = f.get("s")
            mai = int(f.get("senza_misura") or 0)


            misure = int(f.get("run_misurati", f.get("misure_min")) or 0)
            nota = ""
            if mai:
                nota = t["foglio_piu_mai_1"] if mai == 1 else t["foglio_piu_mai_n"].format(n=mai)
            sotto = ""
            if f.get("id") == "estrazione" and modelli:
                docs = modelli.get("documenti")
                pezzi = [t["foglio_documenti"].format(n=cifra(docs))] if docs is not None else []
                pezzi.append(
                    t["foglio_quota"].format(a=quota[0], b=quota[1])
                    if quota
                    else t["foglio_quota_mai"]
                )
                sotto = " · ".join(pezzi)
            dettaglio = [
                {
                    "nome": nome_stadio(s.get("id") or "") or s.get("nome") or s.get("id") or "",
                    "durata": durata(s["s"]) if s.get("s") is not None else t["foglio_mai"],
                    "misure": _misure(int(s.get("misure") or 0)) if s.get("s") is not None else "",
                    "aiuto": t["foglio_mai_aiuto"] if s.get("s") is None else "",
                }
                for s in step_di.get(f.get("id") or "", [])
            ]
            righe.append(
                {
                    "numero": i,
                    "id": f.get("id") or "",
                    "nome": f.get("nome") or "",
                    "etichetta": f.get("etichetta") or "",
                    "durata": durata(sec) if sec is not None else t["foglio_mai"],
                    "misure": "" if sec is None or misure >= 3 else _misure(misure),
                    "poche": sec is not None and misure < 3,
                    "aiuto": t["foglio_mai_aiuto"]
                    if sec is None
                    else (t["foglio_poche_aiuto"] if misure < 3 else ""),
                    "nota": nota,
                    "sotto": sotto,
                    "dettaglio": dettaglio,
                }
            )
            tratti.append(
                {
                    "id": f.get("id") or "",
                    "nome": f.get("nome") or "",
                    "peso": float(sec or 0),
                    "stato": "da_fare",
                    "sotto": "",
                    "aiuto": f"{f.get('nome') or ''}, {durata(sec) if sec is not None else t['foglio_mai']}.",
                }
            )
        noti = [x["peso"] for x in tratti if x["peso"] > 0]
        media = sum(noti) / len(noti) if noti else 1.0
        for x in tratti:
            if x["peso"] <= 0:
                x["peso"] = media
        totale = stima.get("totale_s")
        if totale is not None:
            chiave = "foglio_almeno" if stima.get("almeno") else "foglio_circa"
            cifra_testa = t[chiave].format(durata=durata(totale))
            if not abbonamento:
                cifra_testa = f"{cifra_testa}, {t['foglio_senza_modelli']}"
        if stima.get("fine"):


            if not _momento(stima["fine"]):
                fine = t["foglio_fine"].format(ora=stima["fine"])
            elif stima.get("almeno"):

                fine = ""
            elif isinstance(totale, int | float) and totale > 0:

                fine = ora_detta(t, "foglio_fine", time.time() + float(totale))
            else:
                fine = ora_detta(t, "foglio_fine", stima["fine"])
    fuori: list[str] = []
    for x in (stima or {}).get("fuori") or []:
        motivo = x.get("motivo") or ""
        if (
            motivo in ("arretrato", "piu_vecchi", "prima_del_pavimento")
            and x.get("documenti") is not None
        ):
            fuori.append(t["foglio_arretrato"].format(n=cifra(x["documenti"])))
        elif motivo in ("fuori_dal_regime", "salvataggio", "profondi"):


            sid = x.get("id") or ""
            perche = P.STATO_MODELLI_FUORI_PERCHE.get(sid) or P.STATO_MODELLI_FUORI_ALTRO
            nome = nome_stadio(sid) or sid
            fuori.append(
                f"{t['foglio_fuori_stadio'].format(nome=nome)} {perche}" if nome else perche
            )
        else:
            fuori.append(
                t["foglio_fuori_stadio"].format(
                    nome=nome_stadio(x.get("id") or "") or x.get("id") or ""
                )
            )
    if fonti_a_mano:
        nomi = _elenco(fonti_a_mano)
        fuori.append(
            t["foglio_a_mano_1"].format(nomi=nomi)
            if len(fonti_a_mano) == 1
            else t["foglio_a_mano_n"].format(n=len(fonti_a_mano), nomi=nomi)
        )
    messaggio = (
        t["foglio_conferma_messaggio"].format(a=quota[0], b=quota[1])
        if quota
        else t["foglio_conferma_messaggio_senza"]
    )
    return {
        "tipo": tipo,
        "arg": "",
        "titolo": t["foglio_titolo"],
        "sottotitolo": t["foglio_sottotitolo"],
        "cifra": cifra_testa,
        "fine": fine,
        "nessuna_stima": "" if stima else t["foglio_nessuna_stima"],
        "tratti": tratti,
        "righe": righe,
        "fuori_titolo": t["foglio_fuori_titolo"],
        "fuori": fuori,
        "senza_abbonamento": "" if abbonamento else t["foglio_senza_abbonamento"],
        "avvia": t["foglio_avvia"],
        "annulla": t["foglio_annulla"],
        "mostra_step": t["foglio_mostra_step"],
        "nascondi_step": t["foglio_nascondi_step"],
        "doppia_conferma": bool(doppia_conferma),
        "conferma": {
            "titolo": t["foglio_conferma_titolo"],
            "messaggio": messaggio,
            "si": t["foglio_conferma_si"],
        },
    }


def _elenco(nomi: list[str]) -> str:
    e = P.ESITO_RUN["e"]
    if len(nomi) > 1:
        return ", ".join(nomi[:-1]) + f" {e} " + nomi[-1]
    return nomi[0] if nomi else ""


def conti_nomi(step_run: dict | None = None) -> dict[str, dict]:
    ""

    out = {k: {"nome": v[0], "aiuto": v[1]} for k, v in P.CONTI_NOMI.items() if k != "step_run"}
    if step_run and "step_run" in P.CONTI_NOMI:
        nome, aiuto = P.CONTI_NOMI["step_run"]
        n, c, f = step_run["n"], step_run["catena"], len(step_run.get("fuori") or [])

        if not f and getattr(P, "STEP_RUN_AIUTO_TUTTI", ""):
            aiuto = P.STEP_RUN_AIUTO_TUTTI
        out["step_run"] = {"nome": nome, "aiuto": aiuto.format(n=n, m=n - 1, f=f, c=c)}
    return out





def pagina_run(
    stato: dict,
    *,
    av: dict | None,
    durate: dict[str, float],
    fase_di: dict[str, str],
    nome_di: dict[str, str],
    durata: Callable[[float | None], str],
    stima: dict | None = None,
    doppia_conferma: bool = True,
    dipendenti: Callable[[str], list[str]] | None = None,
    coi_modelli: set[str] | None = None,
    adesso: float | None = None,
) -> dict:
    ""
    esito = stato.get("esito_run")
    stadi = stato.get("stadi") or []
    run_app = stato.get("run_app") or {}
    fonti = stato.get("fonti") or []
    a_mano = [f.get("nome") or f.get("id") for f in fonti if f.get("gruppo") == "a_mano"]
    azioni = stato.get("azioni") or {}
    stima_run = stima
    if stima_run is None and isinstance(azioni.get("foglio_run"), dict):
        stima_run = azioni["foglio_run"]

    stato_run = stato_del_run(stato)
    return {
        "schema": SCHEMA,
        "testa": testa_col_run(testa(esito), stato_run, run_app.get("comandi")),
        "barra": barra(
            esito,
            av=av,
            stadi=stadi,
            durate=durate,
            fase_di=fase_di,
            nome_di=nome_di,
            adesso=adesso,
            durata=durata,
            in_pausa=stato_run == "pausa",
        ),
        "corsie": corsie(av, durate, adesso),
        "passi_run_id": run_app.get("run_id") if av else None,
        "passi": code_dei_passi(av),
        "stadi": stadi_della_pipeline(
            stadi,
            esito,
            dipendenti=dipendenti,
            coi_modelli=coi_modelli or {s["id"] for s in stadi if s.get("pagato")},
            nome_fonte=P.nome_fonte,
        ),
        "sottotitolo_pipeline": (stato.get("pipeline") or {}).get("sottotitolo") or "",
        "pulsanti": pulsanti(azioni),
        "foglio": foglio(
            stima_run,
            azioni=azioni,
            fonti_a_mano=a_mano,
            doppia_conferma=doppia_conferma,
            durata=durata,
            nome_stadio=lambda sid: P.nome_stadio(sid, sid) if sid else "",
        ),
        "conti_nomi": conti_nomi((esito or {}).get("step_run")),
    }

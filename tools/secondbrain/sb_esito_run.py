""
















from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

SCHEMA = 1







CALCOLO = 8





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


    scarico_passi = [passi[n] for n in fonti_del_piano if n in passi]
    ore_chiuse = [
        p["ora"] for p in scarico_passi if p.get("ora") and p.get("stato") in ("fatto", "fallito")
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
            "inizio": giro.get("inizio"),
            "fine": fine_scarico,
            "durata_s": _secondi(giro.get("inizio"), fine_scarico),
            "esito": esito_scarico,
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
    stadi_passi = (stadi_rilettura or {}).get("passi") or []
    ore = _ore_degli_stadi(stadi_passi, inizio_rilettura or _dt(copia_p.get("ora")))
    fase_di = fase_dello_stadio or {}
    for fid in FASI[1:]:
        membri = [s for s in stadi_passi if fase_di.get(s["id"]) == fid]
        tempi = [ore[s["id"]] for s in membri if s["id"] in ore]
        inizio = min((a for a, _ in tempi), default=None)
        fine = max((b for _, b in tempi if b), default=None)
        if membri:
            esito_fase = _fase_esito([s.get("stato") or "da_fare" for s in membri])
        elif stadi_passi:

            esito_fase = "saltato"
        elif fin and fin.get("stato") == "fatto":
            esito_fase = "fatto"
        else:
            esito_fase = "in_corso" if vivo and fin else "da_fare"
        fasi.append(
            {
                "id": fid,
                "inizio": _iso(inizio),
                "fine": _iso(fine),
                "durata_s": round((fine - inizio).total_seconds()) if inizio and fine else None,
                "esito": esito_fase,
            }
        )

    stadi = None
    fuori_run = set((step_run or {}).get("fuori") or [])
    nel_run = [s for s in stadi_passi if s["id"] not in fuori_run]
    if stadi_passi:
        morti = sum(s.get("stato") == "fallito" for s in nel_run)

        stadi_saltati = sum(s.get("stato") == "saltato" for s in nel_run)
        fatti_ = sum(s.get("stato") in ("fatto", "riprende") for s in nel_run)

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
        "inizio": giro.get("inizio"),
        "fine": fine_intera,
        "durata_s": _secondi(giro.get("inizio"), fine_intera),
        "fasi": fasi,
        "copia": copia,
        "fonti": fonti,
        "stadi": stadi,
        "non_chiusi": non_chiusi,

        "saltati": saltati,
        "da_riprendere": da_riprendere,

        "continua": list(
            dict.fromkeys(
                [*((rilettura or {}).get("continua") or []), *(giro.get("step_al_giro_dopo") or [])]
            )
        ),


        "livelli": [
            {
                "fase": v.get("fase"),
                "stato": v.get("stato"),
                "conteggio": v.get("conteggio") if isinstance(v.get("conteggio"), int) else None,
                "ora_file": v.get("ora_file"),
            }
            for v in (rilettura or {}).get("livelli") or []
            if isinstance(v, dict) and v.get("fase")
        ]
        or None,
        "discorda": discorda,
        "discorda_verso": discorda_verso,

        "step_run": step_run,
    }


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
    nc = fatti.get("non_chiusi") or []
    saltati = fatti.get("saltati") or []
    fasi = {f["id"]: f for f in fatti.get("fasi") or []}
    fine_scarico = (fasi.get("scarico") or {}).get("fine")
    q_fine = quando(fatti.get("fine") or fatti.get("inizio"))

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


    if esito == "in_corso":
        successo = t["successo_in_corso"].format(quando=quando(fatti.get("inizio")))
    elif tipo == "scarico" and esito == "finito":
        successo = t["successo_scarico"].format(quando=quando(fine_scarico or fatti.get("fine")))
    elif esito == "finito":
        successo = t["successo_finito"].format(quando=q_fine, durata=durata(fatti.get("durata_s")))
    elif esito == "incompleto" and saltati and not nc:

        successo = st["successo_1" if len(saltati) == 1 else "successo_n"].format(
            quando=q_fine, durata=durata(fatti.get("durata_s")), n=len(saltati)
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
        successo = t[f"successo_{esito}"].format(quando=q_fine, fase=dove)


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
    if fatti.get("continua"):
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
        coda = c.get(esito) or c["non_finito"]
    if coda:
        frase = f"{frase}, {coda}"
    nome = nome_run or (t["nome_scarico"] if tipo == "scarico" else t["nome_full_run"])
    chiave_titolo = f"titolo_{'scarico' if (tipo == 'scarico' and esito == 'finito') else esito}"
    if esito == "fallito":
        titolo = _fermo_a(t, chiave_titolo, fermo_a, nome=nome)
    else:
        titolo = t[chiave_titolo].format(nome=nome, stadio=fermo_a or t["nome_rilettura"])
    return {
        "righe": {"successo": successo, "manca": manca, "da_fare": da_fare, "titolo": titolo},

        "nome": nome,
        "nomi": nomi,
        "azione": azione,
        "niente_da_fare": azione is None and not perche_niente,
        "perche_niente": perche_niente,
        "capsula": {"frase": frase},
    }


def esito_run(fatti_: dict | None, parole_: dict | None) -> dict | None:
    ""
    if not fatti_:
        return None

    return {**fatti_, **(parole_ or {}), "vivo": fatti_.get("esito") == "in_corso"}

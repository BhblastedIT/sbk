""


















from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

QUI = Path(__file__).resolve().parent
for _p in (QUI.parent, QUI):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import sb_avvisi as N  # noqa: E402
import sb_parole as P  # noqa: E402
from sb_forma import decimale  # noqa: E402
from sb_lingua import F, L, inglese  # noqa: E402



REGOLE_MEMORIA = {"memoria-fseventsd": "memoria_mac", "memoria-processi": "memoria_mac"}

TIPI = (
    N.TipoAvviso(
        id="lavoro_fallito",
        area="lavori",
        gravita=("errore",),
        dove=("generale", "sezione:lavori", "pillola", "notifica"),
        notifica_da="app",
    ),

    N.TipoAvviso(
        id="lavoro_non_partito",
        area="lavori",
        gravita=("attenzione", "errore"),
        dove=("generale", "sezione:lavori", "pillola"),
        notifica_da="app",
        dove_per_gravita={"errore": ("generale", "sezione:lavori", "pillola", "notifica")},
    ),

    N.TipoAvviso(
        id="lavoro_da_guardare",
        area="lavori",
        gravita=("attenzione",),
        dove=("sezione:lavori",),
    ),



    N.TipoAvviso(
        id="backup_serve_te",
        area="lavori",
        gravita=("attenzione",),
        dove=("generale", "sezione:lavori", "pillola", "notifica"),
        notifica_da="app",
    ),


    N.TipoAvviso(
        id="backup_nota",
        area="lavori",
        gravita=("info", "attenzione"),
        dove=("sezione:lavori",),
    ),
    N.TipoAvviso(
        id="copie_indietro",
        area="mac",
        gravita=("attenzione", "errore"),
        dove=("generale", "sezione:strumenti", "pillola"),
    ),

    N.TipoAvviso(
        id="disco_pieno",
        area="mac",
        gravita=("attenzione", "errore"),
        dove=("generale", "sezione:strumenti", "pillola"),
    ),



    N.TipoAvviso(
        id="memoria_mac",
        area="mac",
        gravita=("attenzione", "errore"),
        dove=("generale", "sezione:strumenti", "pillola"),
        notifica_da="fuori",
        dove_per_gravita={"attenzione": ("sezione:strumenti",)},
    ),

    N.TipoAvviso(
        id="run_non_finito",
        area="dati",
        gravita=("errore",),
        dove=("generale", "sezione:run", "pillola"),
    ),
)


SEZIONE_DI_AREA = {
    "dati": "dati",
    "lavori": "lavori",
    "mac": "strumenti",
    "abbonamenti": "prestiti",
}


AREE = ("dati", "lavori", "mac", "abbonamenti")

TIPO_DA_VOCE_LAVORO = {
    "fallito": "lavoro_fallito",
    "non_partito": "lavoro_non_partito",
    "altro": "lavoro_da_guardare",

    "scelta": "backup_serve_te",
    "nota": "backup_nota",
}


def A(chiave: str, **campi) -> str:
    testo = P.AVVISI.get(chiave, chiave)

    return P.elidi(testo.format(**campi)) if campi else testo


def data_detta(iso: str | None, adesso: datetime | None = None) -> str:
    ""

    t = N._ora(iso)
    if t is None:
        return ""
    t = t.astimezone()
    adesso = adesso or datetime.now().astimezone()
    campi = {"giorno": t.day, "mese": P.MESI[t.month - 1], "ora": f"{t:%H:%M}", "anno": t.year}
    return A("data_anno" if (adesso - t) > timedelta(days=183) else "data", **campi)





def _voci_lavori(contesto: dict) -> list[dict] | None:
    lavori = contesto.get("lavori")
    if not isinstance(lavori, dict) or not lavori.get("letto"):
        return None
    return [v for v in lavori.get("da_guardare") or [] if isinstance(v, dict)]


def emittente_lavori(contesto: dict) -> list[N.Fatto] | None:
    ""

    voci = _voci_lavori(contesto)
    if voci is None:
        return None
    out = []
    for v in voci:
        tipo = TIPO_DA_VOCE_LAVORO.get(v.get("tipo"), "lavoro_da_guardare")
        nome = v.get("nome") or v.get("id") or ""
        dettaglio = (v.get("dettaglio") or "").strip()
        if v.get("stato_backup"):


            out.append(
                N.Fatto(
                    tipo=tipo,
                    oggetto=dict(v.get("oggetto") or {"tipo": "copie", "id": "backup"}),
                    gravita=v.get("salute") if v.get("salute") in N.GRAVITA else "attenzione",
                    titolo=v.get("titolo") or nome,
                    testo=dettaglio,
                    serie=v.get("serie") if isinstance(v.get("serie"), str) else None,
                    azione=dict(v["azione"]) if isinstance(v.get("azione"), dict) else None,
                    nome_oggetto=nome,
                )
            )
            continue
        if tipo == "lavoro_fallito":
            titolo = A("lavoro_fallito", nome=nome)
            if (v.get("di_fila") or 0) > 1 and v.get("dal"):
                prima = A("lavoro_fallito_serie", data=data_detta(v["dal"]), n=v["di_fila"])
            else:
                prima = (
                    A("lavoro_ultimo", data=data_detta(v.get("ultimo"))) if v.get("ultimo") else ""
                )
        elif tipo == "lavoro_non_partito":
            titolo = A("lavoro_non_partito", nome=nome)
            prima = A("lavoro_ultimo", data=data_detta(v.get("ultimo"))) if v.get("ultimo") else ""
        else:
            titolo = v.get("titolo") or nome
            prima = ""
        out.append(
            N.Fatto(
                tipo=tipo,
                oggetto=dict(v.get("oggetto") or {"tipo": "lavori", "id": v.get("id", "")}),
                gravita=v.get("salute") if v.get("salute") in N.GRAVITA else "attenzione",
                titolo=titolo,
                testo=" ".join(x for x in (prima, dettaglio) if x),
                serie=v.get("dal") if tipo == "lavoro_fallito" and v.get("dal") else None,
                azione=dict(v["azione"]) if isinstance(v.get("azione"), dict) else None,
                nome_oggetto=nome,
            )
        )
    return out


def emittente_copie(contesto: dict) -> list[N.Fatto] | None:
    ""

    copie = contesto.get("copie")
    if not isinstance(copie, dict) or not copie:
        return None
    if copie.get("salute") not in ("attenzione", "errore"):
        return []
    detto = any(
        v.get("oggetto") == {"tipo": "copie", "id": "backup"} for v in _voci_lavori(contesto) or []
    )
    if detto:
        return []
    return [
        N.Fatto(
            tipo="copie_indietro",
            oggetto={"tipo": "copie", "id": "backup"},
            gravita=copie["salute"],
            titolo=A("copie_titolo"),
            testo=copie.get("frase") or "",
            azione={"tipo": "copie", "arg": "", "etichetta": A("vedi_copie")},
            nome_oggetto=A("copie_titolo"),
        )
    ]


def emittente_disco(contesto: dict) -> list[N.Fatto] | None:
    ""

    disco = contesto.get("disco")
    if not isinstance(disco, dict) or not disco:
        return None
    if disco.get("salute") not in ("attenzione", "errore") or disco.get("motivo") == "raffica":
        return []
    return [
        N.Fatto(
            tipo="disco_pieno",
            oggetto={"tipo": "strumenti", "id": "disco"},
            gravita=disco["salute"],
            titolo=A("disco_titolo"),
            testo=disco.get("frase") or "",
            azione={"tipo": "strumenti", "arg": "disco", "etichetta": A("vedi")},
            nome_oggetto=A("disco_titolo"),
        )
    ]


def percorso_regole_mac() -> Path:
    import sbk_config

    return Path(sbk_config.DATA_ROOT) / "system" / "regole-mac" / "stato.json"


def _gb_fseventsd(r: dict) -> str | None:
    ""

    p = r.get("pesante")
    try:
        n = round(float(p["gb"]), 1)
    except (TypeError, KeyError, ValueError):
        return None
    s = f"{n:.0f}" if n >= 10 else f"{n:.1f}"
    if s.endswith(".0"):
        return s[:-2]

    return s if n >= 10 else decimale(n, cifre=1)


def _soglia_riavvio(r: dict) -> str | None:
    ""
    try:
        return f"{float(r['riavvio_gb']):g}"
    except (TypeError, KeyError, ValueError):
        return None


def emittente_regole_mac(contesto: dict) -> list[N.Fatto] | None:
    ""
    percorso = contesto.get("regole_mac_percorso") or percorso_regole_mac()
    try:
        stato = json.loads(Path(percorso).read_text(encoding="utf-8"))
        regole = stato.get("regole") if isinstance(stato, dict) else None
    except (OSError, ValueError):
        return None
    if not isinstance(regole, list):
        return None
    out = []
    for r in regole:
        if not isinstance(r, dict) or r.get("esito") != "da guardare":
            continue
        tipo = REGOLE_MEMORIA.get(r.get("chiave"))
        if tipo is None:
            continue




        fs = r.get("chiave") == "memoria-fseventsd"
        non_misurato = (
            fs and bool(r.get("non_misurata")) and r.get("gravita") not in ("attenzione", "errore")
        )
        att = fs and (r.get("gravita") == "attenzione" or non_misurato)
        gravita = "attenzione" if att else "errore"
        if non_misurato:
            titolo, testo = A("fseventsd_non_misurato_titolo"), A("fseventsd_non_misurato_testo")
        elif att:
            titolo, testo = A("fseventsd_attenzione_titolo"), A("fseventsd_attenzione_testo")
        elif fs and _gb_fseventsd(r) is not None:

            titolo = A("fseventsd_errore_titolo")
            testo = A("fseventsd_errore_testo", gb=_gb_fseventsd(r))

            quando = data_detta(r.get("misurata_il")) if r.get("misura_di_prima") else ""
            if quando:
                testo = A("fseventsd_errore_testo_di_prima", gb=_gb_fseventsd(r), data=quando)
            elif (
                r.get("permesso_mancante")
                and _soglia_riavvio(r)

                and hasattr(P, "fseventsd_comando_permesso")
            ):


                testo = A(
                    "fseventsd_permesso_testo",
                    gb=_gb_fseventsd(r),
                    soglia=_soglia_riavvio(r),
                    comando=P.fseventsd_comando_permesso(),
                )
        else:
            titolo, testo = A("memoria_titolo"), A("memoria_testo")
        out.append(
            N.Fatto(
                tipo=tipo,
                oggetto={"tipo": "regola_mac", "id": r["chiave"]},
                gravita=gravita,
                titolo=titolo,
                testo=testo,
                azione={"tipo": "strumenti", "arg": "regole", "etichetta": A("vedi")},
                nome_oggetto=A("tipo_memoria_mac"),
            )
        )
    return out



ESITI_RUN_AVVISO = ("fallito", "interrotto", "non_finito")


def emittente_run(contesto: dict) -> list[N.Fatto] | None:
    ""

    nome_run = contesto.get("nome_run") or (lambda r: r.get("etichetta") or "run")
    esito = contesto.get("esito_run")
    if isinstance(esito, dict) and esito.get("run_id"):
        if esito.get("vivo") or esito.get("esito") not in ESITI_RUN_AVVISO:
            return []
        righe = esito.get("righe") if isinstance(esito.get("righe"), dict) else {}
        nome = esito.get("nome") or next(
            (nome_run(r) for r in contesto.get("runs") or [] if r.get("run_id") == esito["run_id"]),
            "",
        )
        return [_fatto_run(esito["run_id"], nome, righe.get("manca") or "", esito.get("inizio"))]
    runs = contesto.get("runs")
    if not isinstance(runs, list):
        return None
    ultimo = runs[-1] if runs else None
    if not ultimo or ultimo.get("vivo") or ultimo.get("esito") not in ("fallito", "interrotto"):
        return []
    frase = (ultimo.get("frase") or "").strip()
    return [
        _fatto_run(
            ultimo.get("run_id") or "",
            nome_run(ultimo),
            frase[:1].upper() + frase[1:] + ("." if frase and not frase.endswith(".") else ""),
            ultimo.get("inizio"),
        )
    ]


def _fatto_run(run_id: str, nome: str, testo: str, inizio) -> N.Fatto:
    return N.Fatto(
        tipo="run_non_finito",
        oggetto={"tipo": "run", "id": run_id},
        gravita="errore",
        titolo=A("run_titolo", nome=nome or "Run"),
        testo=testo,
        serie=inizio if isinstance(inizio, str) else None,
        azione={"tipo": "apri_run", "arg": run_id, "etichetta": A("vedi")},
        nome_oggetto=nome,
    )


EMITTENTI = (
    ("lavori", emittente_lavori),
    ("copie", emittente_copie),
    ("disco", emittente_disco),
    ("regole_mac", emittente_regole_mac),
    ("run", emittente_run),
)


def dichiara(registro: N.Registro | None = None) -> N.Registro:
    ""
    r = registro or N.REGISTRO
    for t in TIPI:
        r.registra_tipo(t)
    for nome, f in EMITTENTI:
        r.registra_emittente(nome, f)
    return r


dichiara()





def _parole_di_ripiego(voce: dict) -> None:
    ""
    tipo = voce.get("tipo", "")
    if tipo == "emittente_rotto":
        voce["dettaglio_tecnico"] = voce.get("testo") or ""
        voce["titolo"] = A("emittente_rotto_titolo")
        voce["testo"] = A("emittente_rotto_testo")
        voce["nome_oggetto"] = ""
        return
    if tipo == "registro_illeggibile":
        voce["titolo"] = A("registro_illeggibile_titolo")
        voce["testo"] = A("registro_illeggibile_testo")
        voce["nome_oggetto"] = ""
        return
    if not voce.get("titolo"):
        voce["titolo"] = voce.get("nome_oggetto") or A(f"tipo_{tipo}")


def fuso_del_motore() -> str:
    ""
    import sb_cose

    return str(sb_cose.FUSO.key)


def frasi_col_titolare() -> dict:
    ""

    from titolare import T

    t = T
    return {
        "copia_fuori_decide": L(
            f"Una copia su un disco esterno o fuori dal Mac la decide {t.it.nome}.",
            "A copy on an external disk or off the Mac is up to you.",
        ),
        "microfono_concesso": L(f"permesso concesso {t.it.da}", "permission granted by you"),
        "microfono_negato": L(f"permesso negato {t.it.da}", "permission denied by you"),
    }


def parole_app() -> dict:
    ""


    return {
        "avvisi": dict(P.AVVISI),
        "sezioni": {k: dict(v) for k, v in P.SEZIONI.items()},
        "modifiche": dict(P.MODIFICHE),

        "app": {**dict(P.APP), **frasi_col_titolare()},



        "edizione": {**dict(P.EDIZIONE), "fuso": fuso_del_motore()},
    }


def aree(vista: dict, contesto: dict, righe_dati: list[dict] | None) -> list[dict]:
    ""

    out = []
    voci = vista.get("voci") or []
    for area in AREE:


        if f"area_{area}" not in P.AVVISI:
            continue
        mie = [v for v in voci if v.get("area") == area]
        vive = [v for v in mie if v.get("stato") == "aperto" and "generale" in v.get("dove", [])]
        gravita = [v.get("gravita") for v in vive]
        conto = len(vive)
        if area == "dati":
            rosse = [
                r
                for r in righe_dati or []
                if r.get("livello") == "errore" and (r.get("oggetto") or {}).get("tipo") != "run"
            ]
            conto += len(rosse)
            gravita += ["errore"] * bool(rosse)
            livello = (contesto.get("verdetto") or {}).get("livello")
            if livello in ("attenzione", "errore"):
                gravita.append(livello)
        peggiore = max(gravita, key=N._rango, default=None)
        nascosti = sum(v.get("stato") == "nascosto" for v in mie)
        if conto == 0:
            frase = A("cella_dati_ok" if area == "dati" else "cella_ok")
        else:
            frase = A("cella_uno") if conto == 1 else A("cella_tante", n=conto)
        cella = {
            "area": area,
            "sezione": SEZIONE_DI_AREA[area],
            "nome": A(f"area_{area}"),
            "salute": peggiore if peggiore in ("attenzione", "errore") else "ok",
            "conto": conto,
            "nascosti": nascosti,
            "frase": frase,

            "frase_nascosti": (
                getattr(P, "AVVISI_DI_OVERVIEW", {}).get("cella_nascosto_1")
                or A("cella_nascosti", n=1)
                if nascosti == 1
                else A("cella_nascosti", n=nascosti)
            )
            if nascosti
            else "",
        }
        if area == "abbonamenti":
            _con_la_cella_degli_abbonamenti(cella, contesto)
        out.append(cella)
    return out


def _con_la_cella_degli_abbonamenti(cella: dict, contesto: dict) -> None:
    ""



    ab = contesto.get("abbonamenti")
    if callable(ab):
        try:
            ab = ab()

        except Exception:  # noqa: BLE001
            ab = None
    ab = dict(ab) if isinstance(ab, dict) else {}
    if ab.get("letto") and not isinstance(ab.get("conti"), dict):
        righe = [r for r in ab.get("claude") or [] if isinstance(r, dict)]
        ab["conti"] = {
            "fermi": sum(r.get("stato") == "fermo" for r in righe),
            "senza_accesso": sum(r.get("stato") == "senza_accesso" for r in righe),
        }
    try:
        import sb_abbonamenti as AB

        sua = AB.cella(ab)

    except Exception:  # noqa: BLE001
        return
    cella["salute"] = max(
        (cella["salute"], sua.get("salute") or "ok"),
        key=lambda g: N._rango(g) if g in N.GRAVITA else -1,
    )
    fermi = int(sua.get("conto") or 0)
    if cella["conto"] == 0 and sua.get("frase"):
        cella["frase"] = sua["frase"]
    cella["conto"] += fermi
    cella["fermi"] = fermi


def titolo_passato(v: dict) -> str:
    ""


    nome = v.get("nome_oggetto") or ""
    frase = getattr(P, "AVVISI_DI_OVERVIEW", {}).get(f"passato_{v.get('tipo', '')}")
    if frase and ("{nome}" not in frase or nome):
        return frase.format(nome=nome)
    return nome or A(f"tipo_{v.get('tipo', '')}")


def vista_per_app(vista: dict) -> dict:
    ""
    for v in vista.get("voci") or []:
        _parole_di_ripiego(v)
    for v in vista.get("passati") or []:
        if v.get("tipo") in ("emittente_rotto", "registro_illeggibile"):
            v["titolo"] = A(f"{v['tipo']}_titolo")
        else:
            v["titolo"] = titolo_passato(v)
    n = (vista.get("conti") or {}).get("generale", 0)
    vista["testa"] = (
        A("testa_vuota") if n == 0 else A("testa_una") if n == 1 else A("testa_tante", n=n)
    )


    vista["testa_conto"] = (
        A("testa_vuota") if n == 0 else A("testa_una_conto") if n == 1 else A("testa_tante", n=n)
    )
    vista["testa_coda"] = A("testa_coda_a_posto") if n == 1 else ""
    return vista


def campi_stato(
    contesto: dict, *, adesso: datetime | None = None, scrivi: bool | None = None
) -> dict:
    ""





    out: dict = {"parole_app": parole_app()}

    ab = contesto.get("abbonamenti")
    if callable(ab):
        memo: dict = {}

        def una_volta():
            if "v" not in memo and "e" not in memo:
                try:
                    memo["v"] = ab()

                except Exception as e:  # noqa: BLE001
                    memo["e"] = e
            if "e" in memo:
                raise memo["e"]
            return memo["v"]

        contesto = {**contesto, "abbonamenti": una_volta}
    righe_dati: list[dict] | None = None
    try:
        fai = contesto.get("dati_da_sistemare")
        if callable(fai):
            righe_dati, altri = fai()
            out["dati_da_sistemare"] = righe_dati
            out["altri_dati_da_sistemare"] = altri

    except Exception as e:  # noqa: BLE001
        out["dati_da_sistemare_errore"] = f"{type(e).__name__}: {e}"[:200]
    try:
        if scrivi is None:
            scrivi = os.environ.get("SB_AVVISI_SECCO") != "1"
        vista = vista_per_app(N.REGISTRO.raccogli(contesto, adesso=adesso, scrivi=scrivi))
        out["avvisi"] = vista
        out["avvisi_conti"] = vista["conti"]
        out["aree"] = aree(vista, contesto, righe_dati)

    except Exception as e:  # noqa: BLE001
        out["avvisi"] = None
        out["avvisi_errore"] = f"{type(e).__name__}: {e}"[:200]
    return out





def esegui(argv: list[str]) -> dict:
    ""

    if not argv:
        return {"ok": True, **vista_per_app(N.REGISTRO.leggi())}
    gesto, resto = argv[0], argv[1:]
    if gesto in ("nascondi", "mostra", "notificato"):
        if len(resto) != 1:
            return {
                "ok": False,
                "errore": F(f"{gesto} vuole l'id dell'avviso", f"{gesto} needs the notice id"),
            }
        return getattr(N.REGISTRO, gesto)(resto[0])
    if gesto == "storia":
        giorni = 30
        if resto[:1] == ["--giorni"] and len(resto) == 2 and resto[1].isdigit():
            giorni = int(resto[1])
        elif resto:
            return {
                "ok": False,
                "errore": F("storia accetta solo --giorni N", "storia only takes --giorni N"),
            }
        return {"ok": True, "storia": N.REGISTRO.storia(giorni)}
    if gesto == "passati" and not resto:
        return {"ok": True, "passati": vista_per_app(N.REGISTRO.leggi())["passati"]}
    return {"ok": False, "errore": F(f"gesto sconosciuto: {gesto}", f"unknown gesture: {gesto}")}











TIPO_CREDITI_USO = N.TipoAvviso(
    id="crediti_uso_usati",
    area="abbonamenti",
    gravita=("errore",),
    dove=("generale", "sezione:prestiti", "pillola"),
    notifica_da="nessuno",
    base_minima={"misure": 1, "finestra_s": 0},
)


def _pm(chiave: str, **campi) -> str:
    testo = (getattr(P, "STADI_COI_MODELLI", {}) or {}).get(chiave, chiave)
    return testo.format(**campi) if campi else testo


def _quadro_crediti(contesto: dict) -> dict | None:
    ""

    if "crediti_uso" in contesto:
        q = contesto.get("crediti_uso")
        return q if isinstance(q, dict) and q.get("letta") else None
    try:
        import xs_abbonamento

        f = getattr(xs_abbonamento, "crediti_per_account", None)
        q = f() if f is not None else None

    except Exception:  # noqa: BLE001
        return None
    return q if isinstance(q, dict) and q.get("letta") else None


def emittente_crediti_uso(contesto: dict) -> list[N.Fatto] | None:
    ""

    quadro = _quadro_crediti(contesto)
    if quadro is None:
        return None
    out = []
    for a in quadro.get("account") or []:
        if not isinstance(a, dict) or a.get("stato") != "usati" or not a.get("account"):
            continue
        account = str(a["account"])
        quando = a.get("quando") or a.get("primo_uso")
        data = data_detta(quando) if quando else ""
        out.append(
            N.Fatto(
                tipo=TIPO_CREDITI_USO.id,
                oggetto={"tipo": "prestiti", "id": account},
                gravita="errore",
                titolo=_pm("crediti_titolo", account=account),
                testo=_pm("crediti_testo", data=data) if data else _pm("crediti_testo_senza_data"),
                serie=a.get("primo_uso") if isinstance(a.get("primo_uso"), str) else None,
                azione={"tipo": "prestiti", "arg": account, "etichetta": _pm("vedi")},
                base={"misure": 1, "finestra_s": 0, "predice": False},
                nome_oggetto=account,
            )
        )
    return out


N.REGISTRO.registra_tipo(TIPO_CREDITI_USO)
N.REGISTRO.registra_emittente("crediti_uso", emittente_crediti_uso)




TIPO_LAVORO_REMOTO = N.TipoAvviso(
    id="lavoro_remoto_fallito",
    area="lavori",
    gravita=("errore",),
    dove=("generale", "sezione:lavori", "pillola"),
)


def _radice_lavori() -> Path:
    jobs = Path(__file__).resolve().parent.parent / "jobs"
    if str(jobs) not in sys.path:
        sys.path.insert(0, str(jobs))
    import jb_model

    return jb_model.JOBS_ROOT


def emittente_lavori_remoti(contesto: dict) -> list[N.Fatto] | None:
    ""
    radice = contesto.get("radice_lavori") or _radice_lavori()
    try:
        cache = json.loads((Path(radice) / "github-esiti.json").read_text())
    except (OSError, ValueError):
        return None
    eventi = cache.get("eventi") if isinstance(cache, dict) else None
    if not isinstance(eventi, dict):
        return None
    try:
        cat = json.loads((Path(radice) / "catalog.json").read_text())
    except (OSError, ValueError):
        cat = {}
    lingua_it = not inglese()
    lavori = {
        j.get("key"): j
        for j in (cat.get("jobs") or [])
        if isinstance(j, dict) and j.get("where") == "github"
    }
    out = []
    for chiave, evs in sorted(eventi.items()):
        if not str(chiave).startswith("github:") or (lavori.get(chiave) or {}).get("mute"):
            continue
        fini = sorted(
            (
                e
                for e in evs or []
                if isinstance(e, dict) and e.get("phase") == "end" and e.get("at")
            ),
            key=lambda e: e["at"],
        )
        if not fini or fini[-1].get("outcome") != "failed":
            continue
        serie = []
        for e in reversed(fini):
            if e.get("outcome") != "failed":
                break
            serie.append(e)
        dal = serie[-1]["at"]
        j = lavori.get(chiave) or {}
        nome = (
            (j.get("title_it") if lingua_it else "") or j.get("title") or str(chiave).split(":")[-1]
        )
        testo = (
            P.LAVORI["remoto_serie"].format(data=data_detta(dal), n=len(serie))
            if len(serie) > 1
            else P.LAVORI["remoto_testo"].format(data=data_detta(dal))
        )
        out.append(
            N.Fatto(
                tipo="lavoro_remoto_fallito",
                oggetto={"tipo": "lavori", "id": str(chiave)},
                gravita="errore",
                titolo=A("lavoro_fallito", nome=nome),
                testo=testo,
                serie=dal,
                azione={"tipo": "lavori", "arg": str(chiave), "etichetta": A("vedi")},
                nome_oggetto=nome,
            )
        )
    return out


N.registra_tipo(TIPO_LAVORO_REMOTO)
N.registra_emittente("lavori_remoti", emittente_lavori_remoti)







TIPI_ABBONAMENTI = (
    N.TipoAvviso(
        id="abbonamento_senza_accesso",
        area="abbonamenti",
        gravita=("attenzione",),
        dove=("generale", "sezione:prestiti", "pillola"),
        notifica_da="nessuno",
    ),
    N.TipoAvviso(
        id="programmi_senza_abbonamento",
        area="abbonamenti",
        gravita=("errore",),
        dove=("generale", "sezione:prestiti", "pillola"),
        notifica_da="nessuno",
    ),
)


def emittente_abbonamenti(contesto: dict) -> list[N.Fatto] | None:
    ""



    ab = contesto.get("abbonamenti")
    if callable(ab):
        try:
            ab = ab()

        except Exception:  # noqa: BLE001
            return None
    if not isinstance(ab, dict) or not ab.get("letto"):
        return None
    import sb_abbonamenti as AB

    data = data_detta(ab["letto"])
    out = []
    for r in ab.get("claude") or []:
        if r.get("stato") != "senza_accesso":
            continue
        out.append(
            N.Fatto(
                tipo="abbonamento_senza_accesso",
                oggetto={"tipo": "abbonamento", "id": r["id"]},
                gravita="attenzione",
                titolo=AB.W("avviso_non_entra_titolo", nome=r["nome"]),
                testo=AB.W("avviso_non_entra_testo", data=data),
                azione={"tipo": "prestiti", "arg": r["id"], "etichetta": AB.W("vedi_abbonamenti")},
                nome_oggetto=r["nome"],
            )
        )
    if ab.get("programmi_senza_abbonamento"):
        torna = sorted(
            e
            for e in (
                AB.epoca(r.get("libero_alle"))
                for r in ab.get("claude") or []
                if r.get("stato") == "fermo"
            )
            if e is not None
        )
        testo = (
            AB.W("avviso_senza_testo_torna", quando=AB.quando(torna[0]))
            if torna
            else AB.W("avviso_senza_testo", data=data)
        )
        out.append(
            N.Fatto(
                tipo="programmi_senza_abbonamento",
                oggetto={"tipo": "abbonamenti", "id": "programmi"},
                gravita="errore",
                titolo=AB.W("avviso_senza_titolo"),
                testo=testo,
                azione={"tipo": "prestiti", "arg": "", "etichetta": AB.W("vedi_abbonamenti")},
                nome_oggetto=AB.W("avviso_senza_titolo"),
            )
        )
    return out


for _t in TIPI_ABBONAMENTI:
    N.REGISTRO.registra_tipo(_t)
N.REGISTRO.registra_emittente("abbonamenti", emittente_abbonamenti)







TIPO_RESET_SCADE = N.TipoAvviso(
    id="reset_gratis_scade",
    area="abbonamenti",
    gravita=("attenzione",),
    dove=("generale", "sezione:prestiti", "pillola"),
    notifica_da="nessuno",
)


def emittente_reset_che_scadono(contesto: dict) -> list[N.Fatto] | None:
    ""


    ab = contesto.get("abbonamenti")
    if callable(ab):
        try:
            ab = ab()

        except Exception:  # noqa: BLE001
            return None
    if not isinstance(ab, dict) or not ab.get("letto"):
        return None
    import sb_abbonamenti as AB

    out = []
    for g in AB.reset_che_scadono(ab, contesto.get("adesso_s")):
        nomi = [nome for _, nome in g["account"]]
        uno = len(g["account"]) == 1
        titolo = P.una_o_piu(P.ABBONAMENTI, f"reset_scade_{g['tipo']}", g["n"]).format(
            n=g["n"], quando=AB.quando_intero(g["scade"], contesto.get("adesso_s"))
        )
        testo = P.una_o_piu(P.ABBONAMENTI, "reset_scade_testo", g["n"]).format(
            elenco=AB.elenco_nomi(nomi)
        )
        out.append(
            N.Fatto(
                tipo=TIPO_RESET_SCADE.id,
                oggetto={"tipo": "reset_gratis", "id": f"{g['tipo']}-{g['scade']}"},
                gravita="attenzione",
                titolo=titolo,
                testo=testo,
                azione={
                    "tipo": "prestiti",
                    "arg": g["account"][0][0] if uno else "",
                    "etichetta": AB.W("vedi_abbonamenti"),
                },
                nome_oggetto=titolo,
            )
        )
    return out


N.REGISTRO.registra_tipo(TIPO_RESET_SCADE)
N.REGISTRO.registra_emittente("reset_gratis", emittente_reset_che_scadono)



try:
    import sb_notifiche as _NOT_M4

    N.REGISTRO.registra_detti(_NOT_M4.gia_detto)

except Exception:  # noqa: BLE001
    pass




CONTROLLI_SOGLIA_FALLITI = 3

TIPI = TIPI + (
    N.TipoAvviso(
        id="controllo_fermo",
        area="dati",
        gravita=("attenzione",),
        dove=("generale", "sezione:fonti", "pillola"),
        notifica_da="nessuno",
    ),
)


def emittente_controlli(contesto: dict) -> list[N.Fatto] | None:
    ""

    tools = str(Path(__file__).resolve().parents[1])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import impostazioni_pipeline as IMP
    import sorgenti
    from controlli import stato as CST

    imp = contesto.get("controlli_impostazioni") or IMP.leggi()["controlli"]
    if not imp.get("acceso"):
        return []
    out: list[N.Fatto] = []
    for sid in sorgenti.con_controllo():
        d = CST.leggi(sid, dove=contesto.get("controlli_dir"))
        n = int(d.get("falliti_di_fila") or 0)
        if n < CONTROLLI_SOGLIA_FALLITI:
            continue
        motivo = P.CONTROLLI.get(f"motivo_{d.get('errore')}") or P.CONTROLLI.get(
            f"motivo_{d.get('nota')}", P.CONTROLLI["motivo_errore"]
        )
        out.append(
            N.Fatto(
                tipo="controllo_fermo",
                oggetto={"tipo": "fonte", "id": sid},
                gravita="attenzione",
                titolo=P.CONTROLLI["fermo_titolo"].format(
                    di_fonte=P.CONTROLLI_DI_FONTE.get(sid, sid), n=n
                ),
                testo=P.CONTROLLI["fermo_testo"].format(
                    data=data_detta(d.get("serie_dal")), motivo=motivo
                ),
                serie=d.get("serie_dal"),
                azione={"tipo": "fonte", "arg": sid, "etichetta": P.CONTROLLI["vedi"]},
                nome_oggetto=P.nome_fonte(sid),
            )
        )
    return out


EMITTENTI = EMITTENTI + (("controlli", emittente_controlli),)
dichiara()

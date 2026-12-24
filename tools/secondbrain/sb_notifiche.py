""



















from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

QUI = Path(__file__).resolve().parent
UTIL = QUI.parent / "util"
MODIFICHE_FILE = QUI / "modifiche.json"



if str(QUI) not in sys.path:
    sys.path.append(str(QUI))

from sb_forma import calendario  # noqa: E402
from sb_lingua import inglese  # noqa: E402


INTERRUTTORE = {
    "fine_run": "avvisoFine",
    "fase_chiusa": "avvisoFasi",
    "meta_run": "avvisoMeta",
    "step_fermi": "avvisoFasi",
    "avviso": "avvisoLavori",



    "crediti_uso": "avvisoCreditiUso",
}

TIPO_AVVISO_CREDITI = "crediti_uso_usati"


GRUPPO_DELL_AREA = {
    "lavori": "lavori",
    "mac": "mac",
    "dati": "run",
    "abbonamenti": "abbonamenti",
    "app": "app",
}


FINE_RECENTE = timedelta(hours=24)
TIPI_MODIFICA = ("nuovo", "cambiato", "sistemato", "tolto")
CANALI = ("app", "motore")


def _detti():
    ""
    nome = "_sb_notifiche_avvisi_detti"
    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(nome, UTIL / "avvisi_detti.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.modules[nome] = m
    return m


def impronta_di(*parti) -> str:
    return _detti().impronta_di(*parti)


def gia_detto(chiave: str, impronta: str) -> bool:
    ""

    return bool(_detti().gia_detto(chiave, impronta, None))





def _elenco(nomi: list[str], t: dict, fino_a: int = 3) -> str:
    nomi = [n for n in nomi if n]
    if len(nomi) <= 1:
        return nomi[0] if nomi else ""
    if len(nomi) > fino_a:
        return ", ".join(nomi[:fino_a]) + " " + t["e_altri"].format(n=len(nomi) - fino_a)
    return ", ".join(nomi[:-1]) + f" {t['e']} " + nomi[-1]


def _data(iso: str | None) -> datetime | None:
    ""

    return _detti()._data(iso)


def _voce(
    tipo: str,
    id_: str,
    chiave: str,
    impronta: str,
    gruppo: str,
    titolo: str,
    corpo: str,
    *,
    azione: dict | None = None,
    oggetto: dict | None = None,
    togli: list[str] | None = None,
    origine: str = "run",
    sottotitolo: str = "",
) -> dict:
    return {
        "id": id_,
        "chiave": chiave,
        "impronta": impronta,
        "tipo": tipo,
        "gruppo": gruppo,
        "interruttore": INTERRUTTORE[tipo],
        "titolo": titolo,
        "sottotitolo": sottotitolo,
        "corpo": corpo,
        "azione": azione,
        "oggetto": oggetto,
        "togli": list(togli or []),
        "origine": origine,
    }


def _parole_esito() -> dict:
    ""
    import sb_parole as P

    return P.ESITO_RUN


def voci_del_run(
    esito_run: dict | None,
    *,
    nome_fase: Callable[[str], str],
    quando: Callable[[str | None], str],
    voce_errore: Callable[[str | None, str], dict | None] | None = None,
    testi: dict | None = None,
    adesso: datetime | None = None,
    fermati: Callable[[str], int] | None = None,
) -> list[dict]:
    ""




    if not esito_run or not esito_run.get("run_id"):
        return []
    if testi is None:
        import sb_parole as P

        testi = P.NOTIFICHE
    t = testi
    rid = str(esito_run["run_id"])
    id_run, id_fermi = f"run-{rid}", f"run-{rid}-fermi"
    apri = {"tipo": "apri_run", "arg": rid, "etichetta": ""}
    nome = esito_run.get("nome") or ""
    righe = esito_run.get("righe") or {}
    esito = esito_run.get("esito")
    adesso = adesso or datetime.now().astimezone()
    out: list[dict] = []
    if esito and esito != "in_corso":



        fine = _data(
            esito_run.get("fine")
            or esito_run.get("fermo_alle")
            or esito_run.get("inizio_ultima")
            or esito_run.get("inizio")
        )
        if fine is None or adesso - fine <= FINE_RECENTE:
            corpo = " ".join(
                x for x in (righe.get("successo"), righe.get("manca"), righe.get("da_fare")) if x
            )
            titolo = righe.get("titolo") or nome

            prima = str(esito_run.get("nome_del_tentativo") or "")
            titolo_prima = str(esito_run.get("titolo_del_tentativo") or "")
            if esito_run.get("ripartito"):




                chiave = "ripartiti_titolo_tutto" if esito == "finito" else "ripartiti_titolo"
                if chiave in t:
                    titolo = t[chiave].format(nome=nome)
                    titolo_prima = t[chiave].format(nome=prima) if prima else ""
            voce = _voce(
                "fine_run",
                id_run,
                f"{id_run}-fine",
                impronta_di(esito, titolo),
                "run",
                titolo,
                corpo,
                azione=apri,
                togli=[id_fermi],
            )




            if titolo_prima:
                voce["impronte_di_prima"] = [impronta_di(esito, titolo_prima)]
            out.append(voce)
        return out
    stadi = esito_run.get("stadi") or {}
    n, m = int(stadi.get("chiusi") or 0), int(stadi.get("totale") or 0)
    for f in esito_run.get("fasi") or []:




        if f.get("esito") != "fatto" or f.get("prima"):
            continue
        corpo = (
            t["fase_corpo_manca"].format(n=n, m=m, k=m - n)
            if m and n < m
            else (t["fase_corpo"].format(n=n, m=m) if m else "")
        )
        out.append(
            _voce(
                "fase_chiusa",
                id_run,
                f"{id_run}-fase-{f['id']}",
                impronta_di(f["id"]),
                "run",
                t["fase_titolo"].format(fase=nome_fase(f["id"])),
                corpo,
                azione=apri,
            )
        )
    if m and n * 2 >= m and n < m:
        out.append(
            _voce(
                "meta_run",
                id_run,
                f"{id_run}-meta",
                impronta_di("meta"),
                "run",
                t["meta_titolo"].format(run=nome),
                t["meta_corpo"].format(n=n, m=m, quando=quando(esito_run.get("inizio"))),
                azione=apri,
            )
        )
    fermi = esito_run.get("non_chiusi") or []
    if fermi:
        nomi = esito_run.get("nomi") or {}
        chi = [nomi.get(x.get("passo")) or x.get("passo") or "" for x in fermi]
        if len(fermi) == 1:
            v = (
                voce_errore(fermi[0].get("causa_id"), fermi[0].get("passo"))
                if voce_errore
                else None
            ) or {}
            causa = (v.get("causa") or "").strip()
            titolo = t["fermo_titolo_1"].format(step=chi[0])
            corpo = t["fermo_corpo"].format(causa=causa).strip() if causa else t["va_avanti"]


            k = 0
            if fermati is not None and fermi[0].get("tipo") == "rilettura":
                try:
                    k = int(fermati(str(fermi[0].get("passo") or "")) or 0)

                except Exception:  # noqa: BLE001
                    k = 0
            if k > 0:
                frasi = t if "ferma_dipendenti" in t else _parole_esito()
                frase = (frasi.get("ferma_dipendenti_1") if k == 1 else None) or frasi[
                    "ferma_dipendenti"
                ].format(n=k)
                corpo = " ".join(x for x in (causa, frase) if x)
        else:
            titolo = t["fermo_titolo_n"].format(n=len(fermi))
            corpo = t["fermo_corpo_n"].format(elenco=_elenco(chi, t))
        out.append(
            _voce(
                "step_fermi",
                id_fermi,
                id_fermi,
                impronta_di(*sorted(str(x.get("passo")) for x in fermi)),
                "run",
                titolo,
                corpo,
                azione=apri,
            )
        )
    return out


def voci_degli_avvisi(avvisi: dict | None) -> list[dict]:
    ""
    out = []
    for v in (avvisi or {}).get("voci") or []:
        if not v.get("da_notificare") or not v.get("titolo"):
            continue
        out.append(
            _voce(
                "avviso",
                f"avviso-{v['id']}",
                str(v["id"]),
                str(v.get("serie") or ""),
                GRUPPO_DELL_AREA.get(v.get("area"), "altri"),
                str(v["titolo"]),
                str(v.get("testo") or ""),
                azione=v.get("azione"),
                oggetto=v.get("oggetto"),
                origine="avvisi",
            )
        )
    return out


def notifica_crediti_accesa() -> bool:
    ""

    try:
        tools = str(QUI.parent)
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import impostazioni_pipeline as IMP

        return bool(IMP.leggi()["avvisi"]["notifica_crediti_uso"])
    except Exception:  # noqa: BLE001
        return False


def voci_dei_crediti(avvisi: dict | None, *, adesso: datetime | None = None) -> list[dict]:
    ""



    adesso = adesso or datetime.now().astimezone()
    out = []
    for v in (avvisi or {}).get("voci") or []:
        if v.get("tipo") != TIPO_AVVISO_CREDITI or v.get("stato") != "aperto":
            continue
        if v.get("notificato_il") or not v.get("titolo") or not v.get("id"):
            continue
        visto = _data(v.get("primo_visto"))
        if visto is None or adesso - visto > FINE_RECENTE:
            continue
        out.append(
            _voce(
                "crediti_uso",
                f"avviso-{v['id']}",
                str(v["id"]),
                str(v.get("serie") or ""),
                GRUPPO_DELL_AREA.get(v.get("area"), "abbonamenti"),
                str(v["titolo"]),
                str(v.get("testo") or ""),
                azione=v.get("azione"),
                oggetto=v.get("oggetto"),
                origine="avvisi",
            )
        )
    return out


def da_mandare(
    esito_run: dict | None,
    avvisi: dict | None,
    *,
    nome_fase: Callable[[str], str],
    quando: Callable[[str | None], str],
    voce_errore: Callable[[str | None, str], dict | None] | None = None,
    testi: dict | None = None,
    adesso: datetime | None = None,
    detto: Callable[[str, str], bool] | None = None,
    fermati: Callable[[str], int] | None = None,
    crediti: bool | None = None,
) -> list[dict]:
    ""



    detto = detto or gia_detto
    if crediti is None:
        crediti = notifica_crediti_accesa()
    tutte = (
        voci_del_run(
            esito_run,
            nome_fase=nome_fase,
            quando=quando,
            voce_errore=voce_errore,
            testi=testi,
            adesso=adesso,
            fermati=fermati,
        )
        + voci_degli_avvisi(avvisi)
        + (voci_dei_crediti(avvisi, adesso=adesso) if crediti else [])
    )
    out = []
    for v in tutte:


        prima = v.pop("impronte_di_prima", None) or []
        try:
            if detto(v["chiave"], v["impronta"]) or any(detto(v["chiave"], i) for i in prima):
                continue

        except Exception:  # noqa: BLE001
            pass
        out.append(v)
    return out





NOME_NOTIFICHE_APP = "notifiche-app.jsonl"


ESITI_APP = ("mandata", "spenta", "prima-lettura", "non-uscita")

TESTO_MASSIMO = 2000


def file_notifiche_app() -> str:
    ""
    v = os.environ.get("SB_NOTIFICHE_APP", "").strip()
    if v:
        return v
    return os.path.join(os.path.dirname(_detti().percorso()), NOME_NOTIFICHE_APP)


def registra_dette(elenco) -> int:
    ""


    if os.environ.get("SB_AVVISI_SECCO", "") not in ("", "0"):
        return 0
    try:
        ora = datetime.now().astimezone().isoformat(timespec="seconds")
        righe = []
        for x in elenco or []:
            if not isinstance(x, dict) or not x.get("chiave") or not x.get("titolo"):
                continue
            esito = str(x.get("esito") or "")
            righe.append(
                {
                    "tipo": "notifica",
                    "ora": ora,
                    "chiave": str(x["chiave"]),
                    "impronta": str(x.get("impronta") or ""),
                    "voce": str(x.get("tipo") or "")[:40],
                    "gruppo": str(x.get("gruppo") or "")[:40],
                    "titolo": str(x["titolo"])[:TESTO_MASSIMO],
                    "sottotitolo": str(x.get("sottotitolo") or "")[:TESTO_MASSIMO],
                    "corpo": str(x.get("corpo") or "")[:TESTO_MASSIMO],
                    "esito": esito if esito in ESITI_APP else "sconosciuto",
                }
            )
        if not righe:
            return 0
        p = file_notifiche_app()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            for r in righe:
                os.write(fd, (json.dumps(r, ensure_ascii=False) + "\n").encode("utf-8"))
        finally:
            os.close(fd)
        return len(righe)

    except Exception:  # noqa: BLE001
        return 0


def segna_dette(elenco) -> dict:
    ""




    if isinstance(elenco, str):
        elenco = json.loads(elenco)
    if not isinstance(elenco, list):
        return {"ok": False, "errore": "serve un elenco"}
    coppie = [
        (str(x["chiave"]), str(x.get("impronta") or ""))
        for x in elenco
        if isinstance(x, dict) and x.get("chiave")
    ]
    segnate = _detti().segna_molti(coppie)
    registrate = registra_dette(elenco)
    avvisi = [str(x["avviso"]) for x in elenco if isinstance(x, dict) and x.get("avviso")]
    notificati = 0
    if avvisi and os.environ.get("SB_AVVISI_SECCO", "") in ("", "0"):



        if str(QUI.parent) not in sys.path:
            sys.path.insert(0, str(QUI.parent))
        import sb_avvisi as N

        for a in avvisi:
            r = N.REGISTRO.notificato(a)
            notificati += bool(r.get("ok"))
    return {"ok": True, "segnate": segnate, "avvisi": notificati, "registrate": registrate}


def dette(giorni: float = 7) -> dict:
    ""
    return {"ok": True, **_detti().elenco(giorni)}





def leggi_modifiche(percorso: Path | str | None = None) -> list[dict]:
    ""
    p = Path(percorso) if percorso else MODIFICHE_FILE
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    voci = dati.get("voci") if isinstance(dati, dict) else None
    out = []
    posto: dict[str, int] = {}
    for i, v in enumerate(voci or []):
        if not isinstance(v, dict):
            continue
        if not v.get("id") or not _data(v.get("data")) and not _giorno(v.get("data")):
            continue
        if v.get("tipo") not in TIPI_MODIFICA or v.get("canale") not in CANALI:
            continue
        frase = v.get("frase") or {}
        if not isinstance(frase, dict) or not frase.get("it") or not frase.get("en"):
            continue
        out.append(v)
        posto[str(v["id"])] = i


    out.sort(key=lambda v: (str(v["data"]), posto[str(v["id"])]), reverse=True)
    return out


def _giorno(s) -> datetime | None:
    try:
        return datetime.strptime(str(s), "%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def modifiche_per_owner(lingua: str | None = None, percorso: Path | str | None = None) -> dict:
    ""
    import sb_parole as P

    lingua = lingua or ("en" if inglese() else "it")
    t = P.MODIFICHE_EN if lingua == "en" else P.MODIFICHE_IT
    sezioni = getattr(P, "SEZIONI", {})
    voci = []
    for v in leggi_modifiche(percorso):
        sez = str(v.get("sezione") or "")
        voci.append(
            {
                "id": v["id"],
                "data": v["data"],

                "versione": (v.get("versione") or "") if v["canale"] == "app" else "",
                "canale": v["canale"],


                "canale_nome": "",
                "tipo": v["tipo"],
                "tipo_nome": t[f"tipo_{v['tipo']}"],
                "sezione": sez,
                "sezione_nome": (sezioni.get(sez) or {}).get("nome", "")
                if lingua == _lingua_processo()
                else "",
                "frase": v["frase"]["en" if lingua == "en" else "it"],
            }
        )
    return {"ok": True, "attive": voci, "rilasci": _rilasci(voci, t, lingua), "parole": dict(t)}


def _rilasci(voci: list[dict], t: dict, lingua: str) -> list[dict]:
    ""




    gruppi: dict[str, dict] = {}
    for v in voci:
        if v["canale"] != "app":
            giorno = str(v["data"])[:10]
            chiave, titolo, peso = f"giorno:{giorno}", _data_detta(giorno, lingua), 2
        elif v["versione"]:
            chiave, peso = f"versione:{v['versione']}", 0
            titolo = t["versione"].format(
                versione=v["versione"], data=_data_detta(v["data"], lingua)
            )
        else:
            chiave, titolo, peso = "senza_versione", t["senza_versione"], 1
        g = gruppi.setdefault(
            chiave,
            {
                "id": chiave,
                "versione": v["versione"],
                "data": v["data"],
                "titolo": titolo,
                "voci": [],
                "_peso": peso,
            },
        )
        g["voci"].append(v)
        if str(v["data"]) > str(g["data"]):
            g["data"] = v["data"]
    ordine = sorted(
        gruppi.values(),
        key=lambda g: (str(g["data"])[:10], g["_peso"], _numero_versione(g["versione"])),
        reverse=True,
    )
    for g in ordine:
        g.pop("_peso")
    return ordine


def _numero_versione(v: str) -> tuple[int, ...]:
    ""
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)




_MESI = {
    "it": calendario("it")["mesi"],
    "en": calendario("en")["mesi"],
}


def _data_detta(s: str, lingua: str) -> str:
    ""
    g = _giorno(str(s)[:10])
    if g is None:
        return str(s)
    if lingua == "en":
        return f"{_MESI['en'][g.month - 1]} {g.day}, {g.year}"
    return f"{g.day} {_MESI['it'][g.month - 1]} {g.year}"


def _lingua_processo() -> str:
    ""
    return "en" if inglese() else "it"



RIGA_PER = timedelta(days=3)


def _installata_il(versione: str, storia: list[dict] | None) -> str | None:
    ""

    if storia is None:
        try:
            import sb_versioni

            storia = sb_versioni.leggi().get("storia") or []

        except Exception:  # noqa: BLE001
            storia = []
    date = [
        str(e.get("data") or "")
        for e in storia
        if isinstance(e, dict) and str(e.get("versione") or "") == versione and e.get("data")
    ]
    return min(date) if date else None


def modifiche_riga(
    percorso: Path | str | None = None,
    *,
    quando: Callable[[str | None], str] | None = None,
    storia: list[dict] | None = None,
    adesso: datetime | None = None,
    lingua: str | None = None,
) -> dict | None:
    ""



    voci = [v for v in leggi_modifiche(percorso) if v["canale"] == "app" and v.get("versione")]
    if not voci:
        return None
    versione = max((str(v["versione"]) for v in voci), key=_numero_versione)
    stessa = [v for v in voci if str(v["versione"]) == versione]
    installata = _installata_il(versione, storia)
    data = installata or str(stessa[0]["data"])
    adesso = adesso or datetime.now().astimezone()
    quando_ = _data(data) or _giorno(str(data)[:10])
    if quando_ is not None and quando_.tzinfo is None:
        quando_ = quando_.astimezone()
    recente = quando_ is not None and timedelta(0) <= adesso - quando_ <= RIGA_PER
    lingua = lingua or _lingua_processo()
    import sb_parole as P

    t = getattr(P, "MODIFICHE_RIGA_EN" if lingua == "en" else "MODIFICHE_RIGA_IT", {})

    detto = (
        quando(data)
        if (quando and installata)
        else t.get("riga_giorno", "{data}").format(data=_data_detta(str(data)[:10], lingua))
    )
    conto = (
        t.get("riga_conto_1", "")
        if len(stessa) == 1
        else t.get("riga_conto_n", "").format(n=len(stessa))
    )
    frase = t.get("riga", "").format(versione=versione, quando=detto, conto=conto) if t else ""
    return {
        "versione": versione,
        "data": data,
        "conto": len(stessa),
        "ultima": stessa[0]["id"],
        "frase": frase,
        "recente": recente,
    }

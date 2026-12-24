#!/usr/bin/env python3
""








































































from __future__ import annotations

import argparse
import contextlib
import fcntl
import functools
import glob
import importlib.util
import json
import os
import re
import resource
import sys
import unicodedata
import uuid
from datetime import UTC, datetime, timedelta, timezone

QUI = os.path.dirname(os.path.abspath(__file__))




if QUI not in sys.path:
    sys.path.insert(0, QUI)



from sb_lingua import Coppie, F, L, scegli  # noqa: E402
from sb_lingua import lingua as lingua_app


from sb_nomi_edizione import SIGLA as SIGLA_APP  # noqa: E402


PESI = {"grande": 3, "media": 2, "piccola": 1}


PESO_FIGLIO_SENZA = float(PESI["grande"])



PESO_MISURA_SENZA = float(PESI["grande"])

DOMANDE_ANALISI = 8

FASI_DELL_ANALISI = ("immaginato", "analisi iniziale")

IMPOSTAZIONI = {
    "soglia_fermo_giorni": 7,
    "finestra_nuovi_giorni": 7,
    "scadenza_cache_minuti": 60,
}

FORZA = {
    "progetto": 5,
    "sessione": 4,
    "pannello": 4,
    "pagina": 4,
    "task": 4,

    "richiesta": 4,


    "tema": 4,
    "repo": 3,
    "cartella": 3,
}
FORZA_DEBOLE = 1



CHIAVI_DEBOLI_DAVVERO = ("sessione", "tema")


VARIABILE_GIRO = "SB_PROGETTI_GIRO"

RX_GIRO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{3,79}$")


LETTURA_RITIRATA = "ritirata"

TIPO_OGGETTO_TEMA = "tema"

CAMPI_TEMA_A_VISTA = (
    "dove",
    "chiave",
    "titolo",
    "data",
    "quando",
    "intervalli",

    "unita_confini",
    "conversazione",
    "fonte_testo",
    "confermato",
    "superato_da",
)



PERCHE_PROPOSTA = {
    "sessione": "la sessione e' nominata nella scheda",
    "tema": "dal tema di una riunione",
}
PERCHE_PROPOSTA_ALTRO = PERCHE_PROPOSTA["sessione"]

PROVE_DI_SESSIONE = ("cartella", "pannello", "progetto")

QUOTA_RAM = 0.02



QUOTA_SENZA_BUDGET = QUOTA_RAM / 2

TIPI_PROVA = ("file", "pagina", "pr", "commit", "cruscotto", "fine", "frase_di_owner")



PRIORITA = {0: "P0", 1: "P1", 2: "P2", 3: "P3"}

_PRIO_FORMA = re.compile(r"^p?0*([0-3])(?:\.0+)?$")

TIPI_CHIUSURA = ("fatto", "finito-prima", "annullato", "superato", "unito", "lasciato")

FUORI_DAL_PROGRAMMA = ("annullato", "superato", "unito", "lasciato")

CAMPI_DATA = ("data", "quando", "dal", "letto_il")


DA_PERSONA = "la persona"

VIA_APP = "app"



CHIAVI_AMMESSE = ("sessione", "pagina", "cartella", "repo", "pannello", "richiesta", "tema")

CAMPI_APP = (
    "nome",
    "dove_si_arriva",
    "area",
    "padre",
    "riservato",
    "decisioni",
    "scadenze",
    "chiusura_rifiutata",


    "fuori_campione",

    "priorita",


    "alias",
)
CAMPI_LISTA = ("decisioni", "scadenze", "alias")






RX_CODICE = re.compile(r"^[A-Z]{3}-[1-9]\d*(\.[1-9]\d*){0,2}$")

_RX_CODICE_LARGO = re.compile(r"^([A-Z]{3})-(\d+(?:\.\d+){0,2})$")

PREFISSO_SENZA_TAVOLA = "PRJ"

PREFISSO_SENZA_AREA = "ALT"

DA_MOTORE = "motore dei progetti"

SPENTI_DA_TIENI = ("fermo", "lettura", "scadenza")

CAMPI_PRIMA_LETTURA = (
    "tipo",
    "fase",
    "modo",
    "dove_si_arriva",
    "scopo",
    "obiettivo",
    "output_atteso",
    "quando_chiuso",
    "tappe",
    "analisi",
    "adesso",
    "persone",
    "rischi",
    "vincoli",
    "perimetro",
    "documentazione",
    "requisiti",
    "dipende_da",
    "blocca",
    "come_si_lavora",
    "chiusura_letta",

    "alias",
    "parole_chiave",
)




CAMPO_CHE_FA_ENTRARE = "dove_si_arriva"
CAMPI_DI_BASE = ("dove_si_arriva", "scopo")

PASSI_IN_CODA = 10

_TESTI: Coppie = {
    "stato.chiuso": ("chiuso, {tipo}", "closed, {tipo}"),
    "stato.pausa": ("in pausa", "on hold"),
    "stato.attesa": ("ti aspetta", "waiting for you"),
    "stato.non_so": ("non so", "unknown"),
    "stato.corso": ("in corso", "in progress"),
    "stato.fermo": ("fermo da {n} giorni", "stalled for {n} days"),
    "stato.altri": ("in attesa di altri", "waiting for others"),

    "stato.altri_da": ("aspetta {chi} da {n} giorni", "waiting for {chi} for {n} days"),
    "stato.altri_da_uno": ("aspetta {chi} da 1 giorno", "waiting for {chi} for 1 day"),
    "chi.altri": ("altri", "others"),
    "perche.task_attesa": ("{n} task in attesa", "{n} tasks waiting"),
    "perche.task_attesa_uno": ("1 task in attesa", "1 task waiting"),
    "stato.nessuno": ("nessuna sessione al lavoro", "no session on it"),
    "stato.non_partito": ("non ancora partito", "not started yet"),
    "perche.non_partito": ("pianificato dentro «{padre}»", "planned inside “{padre}”"),
    "perche.chiusura": ("chiusura confermata", "closure confirmed"),
    "perche.pausa": ("detto da te", "said by you"),
    "perche.attese": ("{n} attese per te", "{n} waiting for you"),
    "perche.attese_uno": ("1 attesa per te", "1 waiting for you"),
    "perche.al_lavoro": ("al lavoro «{nome}»", "“{nome}” is working on it"),
    "perche.manca": ("manca {fonti}", "missing {fonti}"),
    "perche.fermo": (
        "nessun evento in nessuna fonte del progetto",
        "no event in any source of the project",
    ),
    "perche.fermo_giorni": (
        "nessun evento in nessuna fonte del progetto da {giorni} giorni",
        "no event in any source of the project for {giorni} days",
    ),
    "perche.altri": ("{n} attese di altri", "{n} waiting for others"),
    "perche.altri_uno": ("1 attesa di altri", "1 waiting for others"),
    "perche.nessuno": ("si è mosso di recente", "it moved recently"),
    "perche.passata_dopo": (
        "«{nome}», che ci è passata, ha lavorato dopo",
        "“{nome}” stopped by and worked on it afterwards",
    ),
    "evento.umano": ("ultimo tuo messaggio in «{nome}»", "your last message in “{nome}”"),
    "evento.ultima": ("attività in «{nome}»", "activity in “{nome}”"),
    "evento.turno": ("turno finito in «{nome}»", "turn ended in “{nome}”"),
    "attesa.turno": ("ultimo turno di «{nome}»", "last turn of “{nome}”"),
    "perc.programma": (
        "verso l'obiettivo, dai progetti dentro",
        "toward the goal, from the projects inside",
    ),
    "perc.misto": (
        "verso l'obiettivo, dalle tappe sue e dai progetti dentro",
        "toward the goal, from its own stages and the projects inside",
    ),
    "come.misto": (
        "{tappe} e {figli}, ognuno col suo peso",
        "{tappe} and {figli}, each with its weight",
    ),
    "come.misto_tappe": ("{n} tappe sue", "{n} own stages"),
    "come.misto_tappe_uno": ("1 tappa sua", "1 own stage"),
    "come.misto_figli": ("{n} progetti dentro", "{n} projects inside"),
    "come.misto_figli_uno": ("1 progetto dentro", "1 project inside"),
    "come.misto_fuori": (", {f} chiusi lasciati fuori", ", {f} closed left out"),


    "come.parti": ("{parti}, ognuno col suo peso", "{parti}, each with its weight"),
    "come.parti_tappe": ("{parti}, ognuna col suo peso", "{parti}, each with its weight"),
    "come.parti_e": (" e ", " and "),
    "come.misto_conto": ("il conto {fatti} su {su}", "the count {fatti} of {su}"),
    "come.da_misurare_fuori": (
        ", {n} da misurare lasciati fuori",
        ", {n} not measured yet left out",
    ),
    "come.da_misurare_fuori_uno": (
        ", 1 da misurare lasciato fuori",
        ", 1 not measured yet left out",
    ),
    "perc.conto": ("fatti sul totale", "done out of the total"),
    "perc.misto_conto": (
        "verso l'obiettivo, col conto dei fatti",
        "toward the goal, with the count of what is done",
    ),
    "come.conto": ("{fatti} su {su} contati", "{fatti} of {su} counted"),
    "perc.da_misurare": ("da misurare", "not measured yet"),
    "come.da_misurare": (
        "nessuna tappa e nessun conto scritto, quindi non è uno zero",
        "no stages and no count written yet, so this is not a zero",
    ),

    "perc.tappa_del_padre": ("dalla tappa del programma", "from the programme's stage"),
    "come.tappa_del_padre": (
        "nessuna tappa e nessun conto suoi, vale la tappa «{tappa}» di «{padre}»",
        "no stages or count of its own, so the stage “{tappa}” of “{padre}” counts",
    ),
    "come.programma_da_misurare": (
        "i {n} progetti dentro sono da misurare",
        "the {n} projects inside are not measured yet",
    ),
    "come.programma_da_misurare_uno": (
        "il progetto dentro è da misurare",
        "the project inside is not measured yet",
    ),
    "figlio.da_misurare": (
        "da misurare, lasciato fuori dal numero",
        "not measured yet, left out of the figure",
    ),
    "figlio.suo_numero": (
        "il suo numero, lo stesso della sua scheda",
        "its own figure, the same as on its card",
    ),
    "perc.analisi": ("analisi", "analysis"),
    "perc.obiettivo": ("verso l'obiettivo", "toward the goal"),
    "perc.senza": ("senza tappe", "no stages"),
    "come.programma": (
        "{n} progetti dentro, ognuno col suo peso nel programma",
        "{n} projects inside, each with its weight in the programme",
    ),
    "come.programma_uno": (
        "1 progetto dentro, col suo peso nel programma",
        "1 project inside, with its weight in the programme",
    ),
    "come.programma_fuori": (
        "{n} progetti dentro, ognuno col suo peso nel programma, {f} chiusi lasciati fuori",
        "{n} projects inside, each with its weight in the programme, {f} closed left out",
    ),
    "come.analisi": (
        "{si} domande su {tot} dell'analisi iniziale con risposta",
        "{si} of {tot} questions of the first analysis answered",
    ),
    "come.analisi_uno": (
        "1 domanda su {tot} dell'analisi iniziale con risposta",
        "1 of {tot} questions of the first analysis answered",
    ),
    "perc.analisi_riga": ("analisi {si} su {tot}", "analysis {si} of {tot}"),
    "sessione.senza_nome": (
        "una sessione senza nome del {giorno}",
        "an unnamed session from {giorno}",
    ),
    "sessione.senza_nome_e_data": ("una sessione senza nome", "an unnamed session"),
    "come.senza": (
        "nessuna tappa scritta, 0 finché non si leggono",
        "no stage written, 0 until they are read",
    ),
    "come.tappe": (
        "{n} tappe pesate, {p} con una prova da aprire, {d} senza prova, {s} con una prova che non torna",
        "{n} weighted stages, {p} with a proof you can open, {d} without proof, {s} with a proof that does not hold",
    ),
    "come.tappe_uno": (
        "1 tappa pesata, {p} con una prova da aprire, {d} senza prova, {s} con una prova che non torna",
        "1 weighted stage, {p} with a proof you can open, {d} without proof, {s} with a proof that does not hold",
    ),
    "figlio.cruscotto": (
        "lavori fatti su promessi nel cruscotto",
        "work done out of promised in the dashboard",
    ),
    "figlio.analisi": ("in analisi, contano le sue tappe", "in analysis, its stages count"),
    "figlio.tappe": ("le sue tappe verso l'obiettivo", "its stages toward the goal"),
    "figlio.chiuso": ("chiuso, conta intero", "closed, counts in full"),
    "chiusura.lettura": ("sembra {proposta}", "looks {proposta}"),
    "chiusura.data": (
        "data passata senza un evento dopo «{cosa}»",
        "date passed with no event after “{cosa}”",
    ),
    "chiusura.tappe": ("tutte le tappe fatte", "all stages done"),
    "dsa.nota": ("non l'hai ancora detto", "you have not said it yet"),
    "legame.progetto": ("progetto", "project"),
    "legame.sessione": ("chiave della sessione", "session key"),
    "legame.pannello": ("pannello", "pane"),
    "legame.cartella": ("cartella", "folder"),
    "legame.debole": ("ci è passata", "passed by"),
    "riservato": ("riservato", "private"),
    "perche.e_in_pausa": ("in pausa, detto da te", "on hold, said by you"),
    "detto.nasce": ("creato da te", "created by you"),
    "detto.lega": ("legato da te", "linked by you"),
    "detto.riapri": ("riaperto da te", "reopened by you"),
    "detto.riprendi": ("ripreso da te", "resumed by you"),
    "detto.tieni": ("lasciato aperto da te", "kept open by you"),
    "detto.dove": ("dove si arriva, detto da te", "where it gets to, said by you"),
    "forte_su.riservato": ("un progetto riservato", "a private project"),
    "chi.tu": ("tu", "you"),
    "chi.agente": ("una sessione", "a session"),
    "chi.rilettore": ("una sessione", "a session"),
    "chi.motore": ("in automatico", "automatically"),
    "storia.nato": ("nato", "created"),
    "storia.nato_dentro": ("nato dentro «{padre}»", "created inside “{padre}”"),
    "storia.chiuso": ("chiuso, {tipo}", "closed, {tipo}"),
    "storia.chiuso_in": ("chiuso, {tipo}, in «{nome}»", "closed, {tipo}, into “{nome}”"),
    "storia.resta": ("resta {residuo}", "left {residuo}"),
    "storia.riaperto": ("riaperto", "reopened"),
    "storia.pausa": ("messo in pausa", "put on hold"),
    "storia.ripreso": ("ripreso", "resumed"),
    "storia.tieni": (
        "lasciato aperto, la chiusura proposta non vale più",
        "kept open, the proposed closure no longer applies",
    ),
    "storia.tieni_tolto": ("tolto il «resta aperto»", "“keep open” removed"),
    "storia.nome": ("nome «{valore}»", "name “{valore}”"),
    "storia.dove": ("dove si arriva «{valore}»", "where it gets to “{valore}”"),
    "storia.area": ("area «{valore}»", "area “{valore}”"),
    "storia.padre": ("messo dentro «{valore}»", "moved inside “{valore}”"),
    "storia.padre_tolto": ("tolto dal programma", "taken out of the programme"),
    "storia.riservato": ("reso riservato", "made private"),
    "storia.non_riservato": ("non più riservato", "no longer private"),
    "storia.a_vista": ("messo nella sezione", "added to the section"),
    "storia.fuori": ("tolto dalla sezione", "removed from the section"),
    "storia.campo": ("cambiato {campo}", "changed {campo}"),
    "storia.lega": ("legato {cosa}", "linked {cosa}"),
    "storia.lega_debole": ("legato {cosa}, di passaggio", "linked {cosa}, passing by"),
    "storia.slega": (
        "tolto {cosa}, non è di questo progetto",
        "removed {cosa}, not part of this project",
    ),
    "storia.ritira": ("tolto {cosa}, come prima", "removed {cosa}, as before"),
    "storia.letti": ("aggiornato {campi}", "updated {campi}"),
    "storia.unito_qui": ("unito qui «{nome}»", "“{nome}” merged here"),
    "chiave.sessione": ("una sessione", "a session"),
    "chiave.pagina": ("una pagina", "a page"),
    "chiave.cartella": ("una cartella", "a folder"),
    "chiave.repo": ("una repo", "a repo"),
    "chiave.pannello": ("un pannello", "a pane"),
    "chiave.task": ("una task", "a task"),
    "chiave.tema": ("un tema di una riunione", "a meeting topic"),
    "chiave.altro": ("una cosa", "an item"),
    "chiave.tante": ("{n} cose", "{n} items"),
    "annulla.nato_prova": ("nato per sbaglio", "created by mistake"),
    "rifiuto.forte_della_persona": (
        "questo legame è forte e l'ha scritto la persona, quindi solo la persona lo "
        "abbassa o lo toglie, dalla scheda del progetto nell'app",
        "this link is strong and the person wrote it, so only the person lowers or "
        "removes it, from the project card in the app",
    ),
    "annulla.niente": ("niente", "nothing"),
    "stato.fermo_uno": ("fermo da 1 giorno", "stalled for 1 day"),
    "stato.fermo_senza": ("fermo, nessun evento", "stalled, no events"),
    "stato.pausa_attesa": ("in pausa · ti aspetta", "on hold · waiting for you"),
    "tipo.fatto": ("fatto", "done"),
    "tipo.finito-prima": ("finito prima", "finished early"),
    "tipo.annullato": ("annullato", "cancelled"),
    "tipo.superato": ("superato", "superseded"),
    "tipo.unito": ("unito", "merged"),
    "tipo.lasciato": ("lasciato", "dropped"),
    "storia.campo_tolto": ("tolto {campo}", "removed {campo}"),
    "storia.area_tolta": ("area tolta", "area removed"),
    "storia.dove_tolto": (
        "tolto dove si arriva, torna quello letto",
        "“where it gets to” removed, the read one is back",
    ),
    "storia.nome_di_partenza": (
        "torna il nome di partenza «{valore}»",
        "back to the starting name “{valore}”",
    ),
    "storia.e": (" e ", " and "),
    "campo.generico": ("un campo", "a field"),
    "campo.decisioni": ("le decisioni", "the decisions"),
    "campo.scadenze": ("le scadenze", "the deadlines"),
    "campo.priorita": ("la priorità", "the priority"),
    "storia.priorita": ("priorità {p}", "priority {p}"),
    "storia.priorita_tolta": ("priorità tolta", "priority removed"),
    "task.personale": ("una task personale cambiata", "a personal task changed"),
    "task.cambiata": ("task «{titolo}» cambiata", "task “{titolo}” changed"),
    "task.cambiata_senza": ("una task cambiata", "a task changed"),
    "task.personale_tua": ("una task personale", "a personal task"),
    "task.senza_titolo": ("una task senza titolo", "a task without a title"),
}
TESTI = {lg: scegli(_TESTI, lg) for lg in ("it", "en")}


def _t(chiave: str, **kw) -> str:
    lingua = lingua_app()
    return TESTI[lingua][chiave].format(**kw)


def _tn(chiave: str, n: int, **kw) -> str:
    ""
    lingua = lingua_app()
    if n == 1 and chiave + "_uno" in TESTI[lingua]:
        chiave += "_uno"
    return _t(chiave, n=n, **kw)


def parola_tipo(v) -> str:
    ""

    tipo = re.sub(r"[\s_]+", "-", str(v or "").strip().lower())
    if tipo in TIPI_CHIUSURA:
        return _t(f"tipo.{tipo}")
    return str(v or "").replace("-", " ").replace("_", " ").strip()


@functools.lru_cache(maxsize=2)
def _parole_campi(lingua: str) -> dict:
    ""

    try:
        spec = importlib.util.spec_from_file_location(
            f"sb_progetti_parole_{lingua}", os.path.join(QUI, "sb_progetti_parole.py")
        )
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        tutte = m._EN if lingua == "en" else m._IT
        return dict(tutte.get("campi") or {})

    except Exception:  # noqa: BLE001
        return {}


def parola_campo(k: str) -> str:
    ""
    lingua = lingua_app()
    w = _parole_campi(lingua).get(k)
    if w:
        return w
    if f"campo.{k}" in TESTI[lingua]:
        return _t(f"campo.{k}")
    return _t("campo.generico")



_MESI: Coppie = {
    "voci": (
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
    )
}
MESI = {lg: scegli(_MESI, lg)["voci"] for lg in ("it", "en")}


def nome_sessione(s: dict) -> str:
    ""

    if s.get("nome"):
        return str(s["nome"])
    d = _dt(s.get("prima")) or _dt(s.get("ultima"))
    if d is None:
        return _t("sessione.senza_nome_e_data")
    d = d.astimezone(_fuso())
    lingua = lingua_app()
    testo = _t("sessione.senza_nome", giorno=f"{d.day} {MESI[lingua][d.month - 1]}")

    return re.sub(r"\bdel (8|11) ", r"dell'\1 ", testo) if lingua == "it" else testo


class Errore(Exception):
    ""


    def __init__(self, messaggio: str, codice: str | None = None, **dati):
        super().__init__(messaggio)
        self.codice = codice
        self.dati = dati

    def come_json(self) -> dict:
        out = {"errore": str(self)}
        if self.codice:
            out["codice"] = self.codice
        out.update(self.dati)
        return out





@functools.lru_cache(maxsize=8)
def _zona(nome: str):
    from zoneinfo import ZoneInfo  # noqa: PLC0415

    try:
        return ZoneInfo(nome)
    except Exception:  # noqa: BLE001
        return None


def _fuso():
    ""


    return _fuso_per((os.environ.get("TZ") or "").lstrip(":"))


@functools.lru_cache(maxsize=4)
def _fuso_per(tz: str):
    z = _zona(tz) if tz else None
    if z is None:
        with contextlib.suppress(OSError):
            link = os.path.realpath("/etc/localtime")
            if "zoneinfo/" in link:
                z = _zona(link.split("zoneinfo/", 1)[1])
    return z or datetime.now().astimezone().tzinfo


def adesso() -> datetime:
    ""
    v = (os.environ.get("SB_PROGETTI_ORA") or "").strip()
    if v:
        d, _ = istante(v)
        if d is not None:
            return d
    return datetime.now(UTC)


def iso(d: datetime | None) -> str | None:
    if d is None:
        return None
    return d.astimezone(_fuso()).isoformat(timespec="seconds")


RX_DATA = re.compile(
    r"(?<!\d)(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?:,?\s+(?:alle\s+|ore\s+)?~?(\d{1,2})[:.](\d{2}|\dx))?(?!\d)"
)

RX_OFFSET = re.compile(r"^\s*(?:([+-])(\d{2})(?::?(\d{2}))?(?!\d)|(UTC|GMT)\b|Z\b)")


ZONE_A_PAROLE: list[tuple[re.Pattern, str]] = []


def _zona_a_parole(s: str):
    ""
    for rx, nome in ZONE_A_PAROLE:
        if rx.search(s):
            return _zona(nome)
    return None


def _zona_scritta(s: str, dopo: int):
    ""
    m = RX_OFFSET.match(s[dopo:])
    if m:
        if m.group(1):
            minuti = int(m.group(2)) * 60 + int(m.group(3) or 0)
            return timezone(timedelta(minutes=minuti if m.group(1) == "+" else -minuti))
        return UTC
    return _zona_a_parole(s)


def istante(v, rif: datetime | None = None, futuro: bool = False) -> tuple[datetime | None, dict]:
    ""





    nota = {"precisione": "esatta", "fuso": "dato"}
    nessuna = {"precisione": "nessuna", "fuso": "nessuno"}
    if v is None or v == "":
        return None, nessuna
    if isinstance(v, int | float) and not isinstance(v, bool):
        x = float(v)
        if x > 1e11:
            x /= 1000.0
        try:
            return datetime.fromtimestamp(x, UTC), nota
        except (OverflowError, OSError, ValueError):
            return None, nessuna
    s = str(v).strip()
    if re.fullmatch(r"\d{10,13}(\.\d+)?", s):
        return istante(float(s), rif)
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        d = None
        with contextlib.suppress(ValueError):
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d is None:
            m = re.match(r"^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}(?::\d{2})?))?", s)
            if m:
                with contextlib.suppress(ValueError):
                    d = datetime.fromisoformat(
                        m.group(1) + ("T" + m.group(2) if m.group(2) else "")
                    )
                    z = _zona_scritta(s, m.end())
                    if z is not None:
                        d = d.replace(tzinfo=z)
        if d is not None:
            if d.tzinfo is None:
                d = d.replace(tzinfo=_fuso())
                nota = {
                    "precisione": "esatta" if re.search(r"\d{2}:\d{2}", s) else "giorno",
                    "fuso": "supposto",
                }
            return d.astimezone(UTC), nota
    m = RX_DATA.search(s)
    if not m:
        return None, nessuna
    g, me = int(m.group(1)), int(m.group(2))
    anno = m.group(3)
    if not (1 <= g <= 31 and 1 <= me <= 12):
        return None, nessuna
    ora_, minu = m.group(4), m.group(5)
    precisione = "minuto"
    if ora_ is None:
        h, mi, precisione = 0, 0, "giorno"
    else:
        h = int(ora_)
        if minu.endswith("x"):
            mi, precisione = int(minu[0]) * 10, "decine di minuti"
        else:
            mi = int(minu)
        if h > 23 or mi > 59:
            return None, nessuna
    z = _zona_scritta(s, m.end()) if ora_ is not None else _zona_a_parole(s)
    fuso = "dato" if z is not None else "supposto"
    z = z or _fuso()
    base = (rif or adesso()).astimezone(z)
    try:
        if anno:
            a = int(anno) + (2000 if len(anno) == 2 else 0)
            d = datetime(a, me, g, h, mi, tzinfo=z)
        else:
            anni = (
                (base.year, base.year + 1) if futuro else (base.year - 1, base.year, base.year + 1)
            )
            prove = []
            for a in anni:
                with contextlib.suppress(ValueError):
                    prove.append(datetime(a, me, g, h, mi, tzinfo=z))
            if not prove:
                return None, nessuna
            d = min(prove, key=lambda x: abs((x - base).total_seconds()))
    except ValueError:
        return None, nessuna
    return d.astimezone(UTC), {"precisione": precisione, "fuso": fuso}


def data_registro(v, rif: datetime | None = None, futuro: bool = False) -> dict | None:
    ""
    d, nota = istante(v, rif, futuro)
    if d is None:
        return (
            None
            if v in (None, "")
            else {"iso": None, "originale": str(v), "precisione": "nessuna", "fuso": "nessuno"}
        )
    out = {"iso": iso(d), "precisione": nota["precisione"], "fuso": nota["fuso"]}
    if nota != {"precisione": "esatta", "fuso": "dato"}:
        out["originale"] = str(v)
    return out


def _dt(v) -> datetime | None:
    if isinstance(v, dict):
        v = v.get("iso")
    return istante(v)[0] if v else None





@functools.lru_cache(maxsize=1)
def tetto_byte() -> int:
    ""
    radice_strumenti = os.path.dirname(QUI)
    if radice_strumenti not in sys.path:
        sys.path.append(radice_strumenti)
    try:

        import sbk_resources as risorse  # noqa: PLC0415

        return int(risorse.budget().job_bytes)
    except Exception:  # noqa: BLE001
        try:
            return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") * QUOTA_RAM)
        except (ValueError, OSError, AttributeError):
            return 1 << 62


@functools.lru_cache(maxsize=1)
def _soglia_del_budget() -> int:
    ""

    try:
        return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") * QUOTA_SENZA_BUDGET)
    except (ValueError, OSError, AttributeError):
        return 0


def tetto() -> None:
    ""




    usata = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if usata <= _soglia_del_budget():
        return
    if usata > tetto_byte():
        raise SystemExit(75)





def cartella_dati() -> str:
    v = (os.environ.get("SB_PROGETTI_DIR") or "").strip()
    if v:
        return os.path.expanduser(v)
    if QUI not in sys.path:
        sys.path.insert(0, QUI)
    try:

        import sb_personal  # noqa: PLC0415

        return str(sb_personal.radice_dati() / "progetti")
    except Exception as e:  # noqa: BLE001
        raise Errore(
            F(
                "senza SB_PROGETTI_DIR e senza la radice dei dati del prodotto",
                "without SB_PROGETTI_DIR and without the data root of the product",
            )
        ) from e


def _file() -> str:
    return os.path.join(cartella_dati(), "eventi.jsonl")


def impostazioni() -> dict:
    out = dict(IMPOSTAZIONI)
    with contextlib.suppress(OSError, ValueError):
        with open(os.path.join(cartella_dati(), "impostazioni.json"), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            out.update(
                {k: v for k, v in d.items() if k in IMPOSTAZIONI and isinstance(v, int | float)}
            )
    return out


@contextlib.contextmanager
def _lucchetto():
    os.makedirs(cartella_dati(), exist_ok=True)
    with open(os.path.join(cartella_dati(), ".lucchetto"), "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _fino_al_disco(f) -> None:
    f.flush()
    if hasattr(fcntl, "F_FULLFSYNC"):
        try:
            fcntl.fcntl(f.fileno(), fcntl.F_FULLFSYNC)
            return
        except OSError:
            pass
    os.fsync(f.fileno())


def _accoda(lotti: list[list[dict]]) -> None:
    ""

    with open(_file(), "a+b", buffering=0) as f:
        for righe in lotti:
            if not righe:
                continue
            lotto = uuid.uuid4().hex[:12]
            for r in righe:
                r["lotto"] = lotto
                r["di"] = len(righe)
            testo = "".join(
                json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n" for r in righe
            )
            lunghezza = os.lseek(f.fileno(), 0, os.SEEK_END)
            a_capo = b""
            if lunghezza > 0:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":
                    a_capo = b"\n"
            try:
                f.write(a_capo + testo.encode("utf-8"))
                _fino_al_disco(f)
            except OSError:
                with contextlib.suppress(OSError):
                    os.ftruncate(f.fileno(), lunghezza)
                raise


def _scrivi(righe: list[dict], controlla=None) -> None:
    ""

    _scrivi_lotti([righe], controlla)


def _scrivi_lotti(lotti: list[list[dict]], controlla=None) -> None:
    with _lucchetto():
        if controlla is not None:
            controlla()
        _accoda(lotti)



SALTATE = {"righe_rotte": 0, "lotti_a_meta": 0}


def eventi() -> list[dict]:
    ""
    SALTATE.update(righe_rotte=0, lotti_a_meta=0)
    try:
        with open(_file(), "rb") as f:
            righe = f.read().decode("utf-8", "replace").split("\n")
    except FileNotFoundError:
        return []
    except OSError as e:

        raise Errore(
            F("il registro dei progetti non si legge", "the project register cannot be read"),
            codice="registro_illeggibile",
        ) from e
    out = []
    for r in righe:
        if not r.strip():
            continue
        try:
            e = json.loads(r)
        except (ValueError, RecursionError):
            SALTATE["righe_rotte"] += 1
            continue
        if isinstance(e, dict) and isinstance(e.get("campi", {}), dict):
            out.append(e)
        else:
            SALTATE["righe_rotte"] += 1
    conti: dict[str, int] = {}
    for e in out:
        if e.get("lotto"):
            conti[e["lotto"]] = conti.get(e["lotto"], 0) + 1
    buoni = []
    meta = set()
    for e in out:
        if not e.get("lotto") or conti.get(e["lotto"]) == e.get("di", conti.get(e["lotto"])):
            buoni.append(e)
        else:
            meta.add(e["lotto"])
    SALTATE["lotti_a_meta"] = len(meta)
    return buoni


def tappe_prese_il(ev: list[dict]) -> dict[str, dict[str, str]]:
    ""




    out: dict[str, dict[str, str]] = {}
    for e in ev:
        if e.get("tipo") != "legge" or not e.get("id"):
            continue
        v = (e.get("campi") or {}).get("tappe")
        if v is None:
            continue
        if isinstance(v, dict) and v.get(LETTURA_RITIRATA) is True:

            out.pop(e["id"], None)
            continue
        tappe = _valore(v)
        if not isinstance(tappe, list):
            continue
        prese = out.setdefault(e["id"], {})
        for t in tappe:
            if not isinstance(t, dict):
                continue
            nome = " ".join(str(t.get("nome") or "").split())
            if not nome:
                continue
            q = _frazione(t.get("quota"))
            fatta = (q is not None and q >= 1) or _stato_letto(t.get("stato")) in STATI_FATTI
            if fatta:
                prese.setdefault(nome, e.get("t"))
            else:
                prese.pop(nome, None)
    return {pid: x for pid, x in out.items() if x}


def _gia_nati() -> bool:
    ""
    if any(e.get("tipo") == "nasce" for e in eventi()):
        return True
    try:
        with open(_file(), "rb") as f:
            return b'"nasce"' in f.read()
    except OSError:
        return False


def evento(
    tipo: str,
    pid: str | None,
    campi: dict,
    da: str = "motore dei progetti",
    via: str | None = None,
    gesto: str | None = None,
) -> dict:
    ""

    ora = adesso()
    out = {
        "eid": uuid.uuid4().hex,
        "t": iso(ora),
        "ms": int(ora.timestamp() * 1000),
        "tipo": tipo,
        "id": pid,
        "da": da,
        "campi": campi,
    }
    if via:
        out["via"] = via
    if gesto:
        out["gesto"] = gesto
    giro = giro_acceso()
    if giro:
        out["giro"] = giro
    return out


def giro_acceso() -> str | None:
    ""


    v = (os.environ.get(VARIABILE_GIRO) or "").strip()
    return v if v and RX_GIRO.match(v) else None


def chiavi_scartate(ev: list[dict]) -> set:
    ""

    out: set = set()
    for e in ev:
        ks = (e.get("campi") or {}).get("chiavi") or []
        if e.get("tipo") == "scarta":
            out |= set(ks)
        elif e.get("tipo") == "ripesca":
            out -= set(ks)
    return out


def stato_s(p: dict) -> str:
    ""

    S = p.get("S") or {}
    ch = S.get("chiusura")
    if isinstance(ch, dict) and ch.get("valore"):
        return f"chiuso:{ch['valore']}"
    pa = S.get("in_pausa")
    if isinstance(pa, dict) and pa.get("valore"):
        return "pausa"
    return "aperto"


def stato_detto(p: dict) -> dict | None:
    ""

    S = p.get("S") or {}
    s = stato_s(p)
    if s.startswith("chiuso:"):
        dd = S["chiusura"].get("data")
        return {
            "chiave": "chiuso",
            "tipo": s.split(":", 1)[1],
            "parola": _t("stato.chiuso", tipo=parola_tipo(s.split(":", 1)[1])),
            "dal": dd.get("iso") if isinstance(dd, dict) else dd,
        }
    if s == "pausa":
        dd = S["in_pausa"].get("data")
        return {
            "chiave": "pausa",
            "parola": _t("stato.pausa"),
            "dal": dd.get("iso") if isinstance(dd, dict) else dd,
        }
    return None





DA_DELLA_PERSONA = (DA_PERSONA, "Owner")
_RX_FRASE_DETTA = re.compile(r"«[^«»]*\w[^«»]*»")
_RX_DATA_DETTA = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b"
    r"|\b\d{1,2}\s+(?:gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic|jan|may|jun|jul|aug|sep|oct|dec)",
    re.IGNORECASE,
)


def priorita_detta_ammessa(da, fonte, dall_app: bool = False) -> bool:
    ""




    if dall_app:
        return True
    f = str(fonte or "")
    return str(da or "").strip() in DA_DELLA_PERSONA and bool(
        _RX_FRASE_DETTA.search(f) and _RX_DATA_DETTA.search(f)
    )


def dove_detto_ammesso(da, fonte, dall_app: bool = False, via: str | None = None) -> bool:
    ""








    if via == VIA_APP and str(da or "").strip() == DA_PERSONA:
        return True
    return priorita_detta_ammessa(da, fonte, dall_app)


def scritto_da_agente(da) -> bool:
    ""




    return (
        str(da or "").strip().casefold().startswith(("agente", "agent", "rilettore", "sessione "))
    )



FIRMA_SESSIONE = "agente sessione {sid}"


def firma_di_sessione() -> str | None:
    ""





    sid = (os.environ.get("CLAUDE_CODE_SESSION_ID") or "").strip()
    if not sid or os.environ.get("SB_APP_RUN_UNICO") == "1":
        return None
    if (
        os.environ.get("PYTEST_CURRENT_TEST")
        and os.environ.get("SB_PROGETTI_FIRMA_SESSIONE") != "1"
    ):
        return None
    return FIRMA_SESSIONE.format(sid=sid[:8])


def sessione_che_scrive() -> str | None:
    ""


    if firma_di_sessione() is None:
        return None
    return f"sessione:{(os.environ.get('CLAUDE_CODE_SESSION_ID') or '').strip()}"


def chi_firma(da: str | None, via: str | None, di_partenza: str) -> str:
    ""


    if da:
        return da
    if via == VIA_APP:
        return DA_PERSONA
    return firma_di_sessione() or di_partenza


def proiezione(ev: list[dict]) -> dict[str, dict]:
    ""
    P: dict[str, dict] = {}
    legami = _modulo_legami()
    tipi_legami = _tipi_legami(legami)
    for e in ev:
        pid, c, tipo = e.get("id"), e.get("campi") or {}, e.get("tipo")
        if tipo == "nasce" and pid:


            della_persona = bool(c.get("nome_della_persona")) and not scritto_da_agente(e.get("da"))
            P[pid] = {
                "id": pid,
                "nome": c.get("nome"),
                "nome_della_persona": della_persona,
                "vecchio_id": c.get("vecchio_id"),
                "padre": c.get("padre"),
                "provenienza": c.get("provenienza"),
                "fuori_campione": bool(c.get("fuori_campione")),
                "riservato": bool(c.get("riservato")),
                "nato_il": e.get("t"),

                "nome_nato": c.get("nome"),
                "nome_nato_della_persona": della_persona,

                "codice": None,
                "codici_passati": [],


                "collegati": [],
                "passi": [],
                "S": {},
                "L": {},
                "chiavi": [],
                "forti": set(),
                "non_risolte": [],
            }
            continue
        p = P.get(pid)
        if p is None:
            continue
        if tipo == "dice":
            for k, v in c.items():
                if k == "nome" and isinstance(v, dict):
                    if v.get("valore") in (None, ""):


                        p["nome"] = p["nome_nato"]
                        p["nome_della_persona"] = p["nome_nato_della_persona"]
                    else:
                        p["nome"] = v.get("valore", p["nome"])

                        p["nome_della_persona"] = not scritto_da_agente(e.get("da"))
                elif k == "padre" and isinstance(v, dict):
                    p["padre"] = v.get("valore")
                elif k == "riservato" and isinstance(v, dict):

                    p["riservato"] = bool(v.get("valore"))
                elif k == "fuori_campione" and isinstance(v, dict):


                    p["fuori_campione"] = bool(v.get("valore"))


                    if not p["fuori_campione"] and e.get("t"):
                        p["in_elenco_dal"] = e["t"]
                elif k == "codice" and isinstance(v, dict):


                    nuovo = v.get("valore")

                    if isinstance(nuovo, str) and codice_normale(nuovo):
                        nuovo = codice_normale(nuovo)
                    vecchio = p.get("codice")
                    if vecchio and vecchio != nuovo and vecchio not in p["codici_passati"]:
                        p["codici_passati"].append(vecchio)
                    p["codice"] = nuovo if isinstance(nuovo, str) and nuovo else None

                    if p["codice"] in p["codici_passati"]:
                        p["codici_passati"].remove(p["codice"])
                p["S"][k] = v
        elif tipo == "legge":
            for k, v in c.items():
                if isinstance(v, dict) and v.get(LETTURA_RITIRATA) is True:

                    p["L"].pop(k, None)
                else:
                    p["L"][k] = v
        elif tipo == "lega":
            della_persona = e.get("da") == DA_PERSONA
            for k in c.get("chiavi", []):
                if k not in p["chiavi"]:
                    p["chiavi"].append(k)
                p.setdefault("negate", set()).discard(k)
                if della_persona:
                    p.setdefault("negate_persona", set()).discard(k)
            p["forti"] |= set(c.get("forti", []))

            p["forti"] -= set(c.get("deboli", []))
            for k in c.get("non_risolte", []):
                if k not in p["non_risolte"]:
                    p["non_risolte"].append(k)
        elif tipo == "slega":
            via = set(c.get("chiavi", []))
            p["chiavi"] = [k for k in p["chiavi"] if k not in via]
            p["forti"] -= via

            p.setdefault("negate", set()).update(via)

            if e.get("da") == DA_PERSONA:
                p.setdefault("negate_persona", set()).update(via)
        elif tipo == "ritira":

            via = set(c.get("chiavi", []))
            p["chiavi"] = [k for k in p["chiavi"] if k not in via]
            p["forti"] -= via
            p.setdefault("negate", set()).difference_update(via)
            p.setdefault("negate_persona", set()).difference_update(via)


            torna = c.get("torna")
            if torna == "debole":
                p["chiavi"] += [k for k in c.get("chiavi", []) if k not in p["chiavi"]]
            elif torna in ("negata", "negata-persona"):
                p["negate"] |= via
                if torna == "negata-persona":
                    p["negate_persona"] |= via
        elif legami is not None and tipo in tipi_legami:


            try:
                legami.proietta(p, e, P, _se_stesso())
            except Exception:  # noqa: BLE001
                SALTATE["righe_rotte"] += 1
    return P





@functools.lru_cache(maxsize=1)
def _modulo_legami():
    ""









    if os.environ.get("SB_PROGETTI_SENZA_LEGAMI") == "1":
        return None
    percorso = os.path.join(QUI, "sb_progetti_legami.py")
    if not os.path.exists(percorso):
        return None
    try:
        spec = importlib.util.spec_from_file_location("sb_progetti_legami", percorso)
        m = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(sys.stderr):
            spec.loader.exec_module(m)
        return m
    except (Exception, SystemExit):  # noqa: BLE001
        return None


class _Nucleo:
    ""


    def __getattr__(self, k):
        try:
            return globals()[k]
        except KeyError:
            raise AttributeError(k) from None

    def __setattr__(self, k, v):
        globals()[k] = v


def _se_stesso():
    ""
    m = sys.modules.get(__name__)
    if m is not None and getattr(m, "__dict__", None) is globals():
        return m
    return _Nucleo()


def _tipi_legami(m) -> frozenset:
    return frozenset(getattr(m, "TIPI_RIGHE", ()) or ()) if m is not None else frozenset()


def collegati_vista(p: dict, ctx: dict | None = None) -> list:
    ""
    m = _modulo_legami()
    fai = getattr(m, "collegati_vista", None)
    return fai(p, ctx or {}, _se_stesso()) if callable(fai) else []


def passi(p: dict) -> list:
    ""
    m = _modulo_legami()
    fai = getattr(m, "passi", None)
    return fai(p, _se_stesso()) if callable(fai) else list(p.get("passi") or [])





def _moduli() -> tuple[list, list]:
    ""
    if os.environ.get("SB_PROGETTI_SENZA_MODULI") == "1":
        return [], []
    out, guasti = [], []
    for percorso in sorted(glob.glob(os.path.join(QUI, "sb_progetti_fonti_*.py"))):
        nome = os.path.splitext(os.path.basename(percorso))[0]
        try:
            spec = importlib.util.spec_from_file_location(nome, percorso)
            m = importlib.util.module_from_spec(spec)
            with contextlib.redirect_stdout(sys.stderr):
                spec.loader.exec_module(m)
            out.append(m)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            guasti.append({"fonte": nome, "errore": f"{type(e).__name__}: {e}"})
    return out, guasti


def _vuota() -> dict:
    return {
        k: []
        for k in (
            "sessioni",
            "eventi",
            "attese",
            "chiusure",
            "conti",
            "candidati",
            "oggetti",
            "letti",
            "guasti",
        )
    }


def _norm_url(u: str) -> str | None:
    m = re.search(r"claude\.ai/(?:code/)?artifact/([A-Za-z0-9-]{8,})", u or "")
    return m.group(1) if m else None


def _registro_pagine() -> str:
    base = os.environ.get("SB_PAGINE_BASE") or os.path.join(
        os.path.expanduser("~"), "Library", "Application Support", "SecondBrain", "pagine"
    )
    return os.path.join(base, "registro.jsonl")


def fonte_pagine(ctx: dict) -> dict:
    ""
    out = _vuota()
    p = _registro_pagine()
    try:
        st = os.stat(p)
        with open(p, encoding="utf-8") as f:
            righe = f.read().splitlines()
    except OSError:
        out["guasti"].append(
            {
                "fonte": "pagine",
                "errore": F("registro delle pagine non letto", "page register not read"),
                "tocca": ["pagina"],
            }
        )
        return out
    out["letti"].append(
        {"fonte": "pagine", "file": p, "mtime": iso(datetime.fromtimestamp(st.st_mtime, UTC))}
    )
    saltate = 0
    for r in righe:
        try:
            d = json.loads(r)
        except ValueError:
            saltate += r.strip() != ""
            continue
        if not isinstance(d, dict):
            saltate += 1
            continue
        pid = d.get("id") or _norm_url(d.get("url", ""))
        if not pid:
            continue
        chiavi = [f"pagina:{pid}"]
        vs = d.get("versioni") or []
        if isinstance(vs, list):
            for v in vs:
                pr = v.get("principale") if isinstance(v, dict) else None
                if pr and os.path.isabs(os.path.expanduser(pr)):
                    k = "cartella:" + os.path.dirname(os.path.normpath(os.path.expanduser(pr)))
                    if k not in chiavi:
                        chiavi.append(k)
        titolo = d.get("titolo") or pid
        out["oggetti"].append(
            {
                "tipo": "pagina",
                "titolo": titolo,
                "dove": d.get("url"),
                "chiavi": chiavi,
                "prima": d.get("prima"),
                "ultima": d.get("ultima"),
                "versioni": len(vs) if isinstance(vs, list) else d.get("n_versioni"),
            }
        )
        for i, v in enumerate(vs if isinstance(vs, list) else []):
            if isinstance(v, dict) and v.get("quando"):
                out["eventi"].append(
                    {
                        "quando": v.get("quando"),
                        "cosa": f"versione {i + 1} della pagina «{titolo}»",
                        "fonte": "registro delle pagine",
                        "tipo": "pagina",
                        "chiavi": chiavi,
                    }
                )
        if d.get("prima"):
            out["candidati"].append(
                {
                    "tipo": "pagina nuova",
                    "nome": titolo,
                    "quando": d.get("prima"),
                    "prova": d.get("url"),
                    "chiavi": chiavi,
                }
            )
    if saltate:
        out["letti"].append({"fonte": "pagine", "righe_saltate": saltate})
    return out


def fonte_task(ctx: dict) -> dict:
    ""

    out = _vuota()
    if QUI not in sys.path:
        sys.path.insert(0, QUI)
    try:
        import sb_attivita as A  # noqa: PLC0415

        ev = A._eventi()
        task = A._carica(ev)
        fpath = str(A._file())
    except Exception as e:  # noqa: BLE001
        out["guasti"].append({"fonte": "task", "errore": f"{type(e).__name__}", "tocca": ["task"]})
        return out
    with contextlib.suppress(OSError):
        out["letti"].append(
            {
                "fonte": "task",
                "file": fpath,
                "mtime": iso(datetime.fromtimestamp(os.stat(fpath).st_mtime, UTC)),
            }
        )
    ultimo: dict[str, int] = {}
    tutti: dict[str, int] = {}
    per_giorno: dict[str, int] = {}
    fuori = righe_task_annullate(ev)
    for e in ev:
        ms = e.get("ms")
        if isinstance(ms, int | float) and e.get("id"):
            tutti[e["id"]] = max(tutti.get(e["id"], 0), int(ms))



            if not _solo_progetto(e) and e.get("eid") not in fuori:
                ultimo[e["id"]] = max(ultimo.get(e["id"], 0), int(ms))
            g = datetime.fromtimestamp(ms / 1000, _fuso()).strftime("%Y-%m-%d")
            per_giorno[g] = per_giorno.get(g, 0) + 1
    cache_aree: dict = {}
    for tid, t in task.items():



        if isinstance(t, dict) and t.get("eliminata"):
            continue


        if isinstance(t, dict) and t.get("progetto"):
            chiavi = [f"progetto:{t['progetto']}"]
        else:
            chiavi = [f"task:{tid}"]
        if tid in ultimo:


            if isinstance(t, dict) and _personale(A, t.get("area"), cache_aree):
                cosa = _t("task.personale")
            elif isinstance(t, dict) and t.get("titolo"):

                cosa = _t("task.cambiata", titolo=str(t["titolo"])[:80])
            else:
                cosa = _t("task.cambiata_senza")
            out["eventi"].append(
                {
                    "quando": ultimo[tid],
                    "cosa": cosa,
                    "fonte": "motore delle attivita'",
                    "tipo": "task",
                    "task": tid,
                    "chiavi": chiavi,
                }
            )



    aspetta: dict[str, list] = {}


    in_attesa: dict[str, list] = {}
    try:
        imp_a = A._imp()
        for tid, t in task.items():
            if not isinstance(t, dict) or t.get("eliminata") or not t.get("progetto"):
                continue
            if t.get("stato") == STATO_IN_ATTESA and not A._chiuso(imp_a, t.get("stato")):
                in_attesa.setdefault(t["progetto"], []).append(
                    {
                        "id": tid,
                        "titolo": _t("task.personale")
                        if _personale(A, t.get("area"), cache_aree)
                        else str(t.get("titolo") or _t("task.senza_titolo"))[:120],
                        "dal": iso(datetime.fromtimestamp(tutti[tid] / 1000, UTC))
                        if tid in tutti
                        else None,
                    }
                )
                continue
            if t.get("stato") != STATO_ASPETTA_TE or A._chiuso(imp_a, t.get("stato")):
                continue
            pr = t.get("priorita") if isinstance(t.get("priorita"), int) else 2
            titolo = (
                _t("task.personale_tua")
                if _personale(A, t.get("area"), cache_aree)
                else str(t.get("titolo") or _t("task.senza_titolo"))[:120]
            )
            aspetta.setdefault(t["progetto"], []).append(
                (
                    (pr, t.get("scadenza") is None, str(t.get("scadenza") or "")),
                    {
                        "id": tid,
                        "titolo": titolo,
                        "priorita": f"P{pr}",
                        "scadenza": t.get("scadenza"),
                    },
                )
            )
    except Exception as e:  # noqa: BLE001
        out["guasti"].append({"fonte": "task", "errore": f"{type(e).__name__}", "tocca": ["task"]})
    out["task_aspetta_te"] = {
        pid: [v for _, v in sorted(xs, key=lambda x: (x[0], x[1]["titolo"].lower()))]
        for pid, xs in aspetta.items()
    }
    out["task_in_attesa"] = {
        pid: sorted(xs, key=lambda x: (x["dal"] or "", x["titolo"].lower()))
        for pid, xs in in_attesa.items()
    }
    out["task_per_giorno"] = per_giorno
    out["task_totale"] = len(task)
    out["task_ultimo_evento"] = (
        iso(datetime.fromtimestamp(max(tutti.values()) / 1000, UTC)) if tutti else None
    )
    return out


def _personale(A, area, cache: dict) -> bool:
    ""


    if not area:
        return False
    f = getattr(A, "_area_personale", None)
    if f is None:
        return False
    if "aree" not in cache:
        try:
            cache["aree"] = A._aree() if hasattr(A, "_aree") else None

        except Exception:  # noqa: BLE001
            cache["aree"] = None
    try:
        return bool(f(area, cache["aree"]) if cache["aree"] is not None else f(area))
    except Exception:  # noqa: BLE001
        return True



CAMPI_DEL_PROGETTO = {"progetto", "progetto_ereditato"}


def righe_task_annullate(ev: list[dict]) -> set:
    ""


    eids = {e.get("eid") for e in ev if e.get("eid")}
    bersaglio: dict[str, str] = {}
    for e in ev:
        a = e.get("annulla")
        if isinstance(a, str) and a in eids and e.get("eid"):
            bersaglio[e["eid"]] = a
    annullate: set = set()
    for eid in reversed(list(bersaglio)):
        if eid not in annullate:
            annullate.add(bersaglio[eid])
    return annullate | set(bersaglio)


def _solo_progetto(e: dict) -> bool:
    ""
    if e.get("tipo") != "cambia":
        return False
    campi = e.get("campi")
    return isinstance(campi, dict) and bool(campi) and set(campi) <= CAMPI_DEL_PROGETTO


def raccogli(ctx: dict) -> dict:
    ""
    tot = _vuota()
    tot["moduli"], tot["task_per_giorno"] = [], {}
    funzioni = [("pagine", fonte_pagine), ("task", fonte_task)]
    mods, guasti = _moduli()
    tot["guasti"].extend(guasti)
    for m in mods:
        if hasattr(m, "raccogli"):
            funzioni.append((m.__name__, m.raccogli))
            tot["moduli"].append(m.__name__)
    for nome, f in funzioni:
        try:
            r = f(ctx) or {}
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001
            tot["guasti"].append({"fonte": nome, "errore": f"{type(e).__name__}: {e}"})
            continue
        for k, v in r.items():
            if isinstance(v, list) and k in tot:
                tot[k].extend(v)
            elif k == "task_per_giorno":
                tot["task_per_giorno"] = v
            elif k not in tot:
                tot[k] = v
        tetto()
    return tot




RX_OFFERTA = re.compile(
    r"^(?:se (?:vuoi|preferisci|ti va|ti serve|serve|credi|ti interessa|pensi|lo vuoi|ti torna)|volendo|posso anche|"
    r"if you (?:want|like|prefer)|happy to)\b",
    re.I,
)
RX_ESITO_DI_PARTENZA = re.compile(
    r"\b(?:altrimenti|se no|sennò|se non mi dici|otherwise|if not)\b", re.I
)
RX_RICHIESTA = re.compile(
    r"\b(?:dimmi|dimmelo|mi dici|mi dai|dammi|scegli|decidi|confermi|fammi sapere|rispondimi|"
    r"aspetto (?:ancora )?(?:il|la|un|una|le|i) tu\w*|attendo (?:ancora )?(?:il|la|le|i) tu\w*|"
    r"serve il tuo|serve la tua|mi serve (?:il|la|un|una) tu\w*|il tuo (?:via|sì|ok)|"
    r"la tua (?:scelta|risposta|conferma|decisione)|rest(?:a|ano) apert[oaie] (?:\w+ )?tuoi|tuoi sì|"
    r"parto (?:solo )?se mi|se mi scrivi|finché non mi rispondi|quando mi (?:dai|dici|scrivi)|"
    r"let me know|tell me|should i|do you want|please confirm)\b",
    re.I,
)

FINESTRA_PUNTO = 700
FINESTRA_TURNO = 1500


def _frasi(testo: str) -> list[tuple[int, str]]:
    ""
    t = re.sub(r"`[^`]*`", " ", testo or "")
    t = re.sub(r"https?://\S+", " ", t)
    t = t[-FINESTRA_TURNO:]
    out = []
    for m in re.finditer(r"[^\n.?!…]+(?:[.?!…]+[»”\"')]*)?", t):
        f = " ".join(m.group(0).split()).strip(" -*•>#")
        if len(f) > 2:
            out.append((len(t) - m.start(), f))
    return out


def classifica_turno(testo: str) -> dict:
    ""

    domande, proposte = [], []
    for dist, f in _frasi(testo):
        if RX_OFFERTA.search(f) or RX_ESITO_DI_PARTENZA.search(f):
            proposte.append(f)
        elif RX_RICHIESTA.search(f) or (
            f.rstrip("»”\"') ").endswith("?") and dist <= FINESTRA_PUNTO
        ):
            domande.append(f)
    if domande:
        return {"tipo": "domanda", "frase": domande[-1][:240]}
    if proposte:
        return {"tipo": "proposta", "frase": proposte[-1][:240]}
    return {"tipo": "niente", "frase": None}





def _radice_di(P: dict, pid: str) -> str:
    visti = set()
    while P.get(pid, {}).get("padre") and pid not in visti:
        visti.add(pid)
        pid = P[pid]["padre"]
    return pid


def _antenati(P: dict, pid: str) -> set:
    out, visti = set(), set()
    while P.get(pid, {}).get("padre") and pid not in visti:
        visti.add(pid)
        pid = P[pid]["padre"]
        out.add(pid)
    return out


def _riservato_su(P: dict, pid: str) -> bool:
    ""
    return any(P[x].get("riservato") for x in {pid} | _antenati(P, pid) if x in P)


def _fermo(P: dict, pid: str) -> bool:
    ""
    S = (P.get(pid) or {}).get("S") or {}
    chiusura, pausa = S.get("chiusura"), S.get("in_pausa")
    return bool(
        (isinstance(chiusura, dict) and chiusura.get("valore"))
        or (isinstance(pausa, dict) and pausa.get("valore"))
    )


def progetto_della_sessione(sid: str, P: dict | None = None) -> str | None:
    ""
















    if not sid:
        return None
    P = proiezione(eventi()) if P is None else P
    k = f"sessione:{sid}"
    legati = {
        pid
        for pid, p in P.items()
        if (k in p.get("chiavi", ()) or k in p.get("forti", ())) and k not in p.get("negate", ())
    }
    forti = {pid for pid in legati if k in P[pid].get("forti", ())}
    if not forti:
        return None
    ix = Indice(P)
    sopra = {a for x in legati for a in ix.antenati(x)}


    if any(P[x].get("riservato") for x in legati | sopra if x in P):
        return None
    if len({_radice_di(P, x) for x in forti}) != 1:
        return None
    fondo = ix.piu_in_fondo(forti)
    scelto = fondo[0] if len(fondo) == 1 else _radice_di(P, fondo[0])
    if scelto not in P or any(_fermo(P, x) for x in {scelto} | ix.antenati(scelto)):
        return None
    return scelto


class Indice:
    ""

    def __init__(self, P: dict[str, dict]):
        self.P = P

        self._per_chiave: dict[str, tuple] = {}
        self.esatte: dict[str, set] = {}
        self.coppie: dict[str, set] = {}
        per_cartella: dict[str, set] = {}
        for pid, p in P.items():
            for k in p["chiavi"]:
                tipo, _, val = k.partition(":")
                if tipo == "cartella":
                    per_cartella.setdefault(val.rstrip("/"), set()).add(pid)
                elif tipo == "coppia":
                    self.coppie.setdefault(val, set()).add(pid)
                else:
                    self.esatte.setdefault(k, set()).add(pid)
            self.esatte.setdefault(f"progetto:{pid}", set()).add(pid)

        self.cartelle: dict[str, set] = {}
        for val, pids in per_cartella.items():
            radici = {self.radice(x) for x in pids}
            self.cartelle[val] = radici if len(pids) > 1 and len(radici) == 1 else pids

    def radice(self, pid: str) -> str:
        return _radice_di(self.P, pid)

    def antenati(self, pid: str) -> set:
        out, visti = set(), set()
        while self.P.get(pid, {}).get("padre") and pid not in visti:
            visti.add(pid)
            pid = self.P[pid]["padre"]
            out.add(pid)
        return out

    def _di_chiave(self, k: str) -> tuple:
        ""



        r = self._per_chiave.get(k)
        if r is not None:
            return r
        voci = []

        def metti(pid, tipo, forte_chiave):
            if pid not in self.P:
                return
            f = FORZA.get(tipo, 2) if forte_chiave else FORZA_DEBOLE
            prova = forte_chiave and tipo in PROVE_DI_SESSIONE + ("sessione",)
            voci.append((pid, f, tipo if forte_chiave else "debole", prova))

        tipo, _, val = k.partition(":")
        if tipo == "cartella":
            v = val.rstrip("/")
            pezzi = v.split("/")
            for i in range(len(pezzi), 0, -1):
                pids = self.cartelle.get("/".join(pezzi[:i]))
                if pids:
                    for pid in pids:
                        metti(pid, "cartella", True)
                    break
        elif tipo != "coppia":
            for pid in self.esatte.get(k, ()):

                forte = tipo not in CHIAVI_DEBOLI_DAVVERO or k in self.P[pid]["forti"]
                metti(pid, tipo, forte)
        r = tuple(voci)
        self._per_chiave[k] = r
        return r

    def abbina_dett(self, chiavi: list[str]) -> dict[str, dict]:
        ""


        out: dict[str, dict] = {}
        di_chiave = self._di_chiave
        for k in chiavi or []:
            for pid, f, tipo, prova in di_chiave(k):
                d = out.get(pid)
                if d is None:
                    out[pid] = {"forza": f, "tipi": {tipo}, "prova": prova}
                    continue
                if f > d["forza"]:
                    d["forza"] = f
                d["tipi"].add(tipo)
                if prova:
                    d["prova"] = True
        return out

    def abbina(self, chiavi: list[str]) -> dict[str, int]:
        return {pid: d["forza"] for pid, d in self.abbina_dett(chiavi).items()}

    def coppie_di(self, chiavi: list[str]) -> set:
        out = set()
        for k in chiavi or []:
            tipo, _, val = k.partition(":")
            if tipo == "coppia":
                out |= {self.radice(p) for p in self.coppie.get(val, ())}
        return out

    def piu_in_fondo(self, pids) -> list[str]:
        ""
        pids = set(pids)
        sopra = set()
        for p in pids:
            sopra |= self.antenati(p) & pids
        return sorted(pids - sopra)


def _nome_base(nome: str | None) -> str | None:
    ""

    n = (nome or "").strip()
    if not n:
        return None
    base = re.sub(r"\s*\(.*$", "", n).strip()
    if base == n or len(base.split()) >= 2:
        return base.lower() if len(base) >= 4 else None
    return None


def _progetti_nominati(testo: str, P: dict) -> set:
    t = " " + " ".join((testo or "").lower().split()) + " "
    out = set()
    for pid, p in P.items():
        if p.get("riservato"):
            continue
        b = _nome_base(p.get("nome"))
        if b and re.search(r"(?<![\w])" + re.escape(b) + r"(?![\w])", t):
            out.add(pid)
    return out





def _frazione(q) -> float | None:
    ""
    if q is None:
        return None
    if isinstance(q, int | float) and not isinstance(q, bool):
        x = float(q)
        return max(0.0, min(1.0, x / 100 if x > 1 else x))
    s = str(q).strip().replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:/|su|of)\s*(\d+(?:\.\d+)?)", s)
    if m:
        b = float(m.group(2))
        return max(0.0, min(1.0, float(m.group(1)) / b)) if b else None
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", s)
    if m:
        return max(0.0, min(1.0, float(m.group(1)) / 100))
    with contextlib.suppress(ValueError):
        x = float(s)
        return max(0.0, min(1.0, x / 100 if x > 1 else x))
    return None





RX_NEGA = re.compile(
    r"\b(?:non|not)\s+(?:(?:è|e'|e|sono|ha|hanno|ho|abbiamo|era|erano|is|are|was|were|has|have|been|stato|stata|"
    r"stati|state|ancora|yet|mai|never|still|piu'|più)\s+)*(?:fatt|finit|chius|pront|complet|funzion|partit|andat|"
    r"riuscit|pubblicat|consegnat|risolt|done|finish|ready|work|complet|ship|deliver|merged|live|solved|fixed)\w*"
    r"|\bnon\s+ancora\b|\bnot\s+yet\b|\bancora\s+da\s+fare\b|\bda\s+rifare\b|\bmanca(?:no)?\b|\bmissing\b",
    re.I,
)


def _parole_voce(s: str) -> list[str]:
    return re.findall(r"[a-zà-ù0-9]+(?:\.[0-9]+)?", (s or "").lower())


def stessa_voce(voce: str, nome: str) -> bool:
    ""

    a, b = _parole_voce(voce), _parole_voce(nome)
    if not a or not b:
        return False
    if set(a) == set(b):
        return True
    codice = re.compile(r"^[a-z]{0,3}\d+(?:\.\d+)?$")
    if codice.match(a[0]) and a[0] == b[0]:
        ra, rb = set(a[1:]), set(b[1:])
        return bool(ra | rb) and len(ra & rb) / len(ra | rb) >= 0.5
    return False


def verifica_prova(pv, base: dict) -> dict | None:
    ""
    if not isinstance(pv, dict) or pv.get("tipo") not in TIPI_PROVA:
        return None
    tipo = pv["tipo"]
    out = {"tipo": tipo, "c_e": False, "quota": 0.0, "dove": None}
    if tipo in ("file", "fine"):
        p = os.path.expanduser(str(pv.get("percorso") or pv.get("dove") or ""))
        out["dove"] = p
        out["c_e"] = bool(p) and os.path.exists(p)
    elif tipo == "pagina":
        out["dove"] = pv.get("id")
        out["c_e"] = pv.get("id") in base["pagine"]
    elif tipo == "pr":
        k = f"{str(pv.get('repo') or '').lower()}#{pv.get('numero')}"
        out["dove"], out["stato"] = k, base["pr"].get(k)
        out["c_e"] = base["pr"].get(k) == "MERGED"
    elif tipo == "commit":
        k = f"{str(pv.get('repo') or '').lower()}@{str(pv.get('sha') or '')[:7]}"
        out["dove"] = k
        out["c_e"] = k in base["commit"]
    elif tipo == "cruscotto":
        f = os.path.expanduser(str(pv.get("file") or ""))
        out["dove"] = f
        righe = [
            c
            for c in base["conti"]
            if c.get("fonte") == f and stessa_voce(c.get("voce", ""), pv.get("voce", ""))
        ]
        if righe:
            c = max(righe, key=lambda c: str(c.get("quando") or ""))
            out["c_e"] = bool(c.get("su"))
            out["quota"] = (c.get("fatti") or 0) / c["su"] if c.get("su") else 0.0
            out["conto"] = f"{c.get('fatti')}/{c.get('su')}"
            return out
    elif tipo == "frase_di_owner":
        testo = str(pv.get("testo") or "")
        out["dove"] = pv.get("fonte")
        nega = pv.get("nega") if isinstance(pv.get("nega"), bool) else bool(RX_NEGA.search(testo))
        out["c_e"] = bool(testo) and bool(pv.get("data")) and not nega
    if out["c_e"]:
        q = _frazione(pv.get("quota"))
        out["quota"] = 1.0 if q is None else q

        out["quota_sua"] = q is not None
    return out








STATI_NON_FATTI = {
    "da fare": 0.0,
    "to do": 0.0,
    "todo": 0.0,
    "in corso": 0.0,
    "in progress": 0.0,
    "a metà": 0.0,
}

STATI_IN_CORSO = ("in corso", "in progress", "a metà")


STATI_FATTI = ("fatta", "fatto", "done", "completata", "completato", "finita", "finito")


def _stato_letto(stato) -> str:
    ""

    return " ".join(str(stato or "").lower().split()).rstrip(".!;:, …").strip()


def _tetto_della_tappa(t: dict) -> float | None:
    ""


    stato = _stato_letto(t.get("stato"))
    if stato not in STATI_NON_FATTI:
        return None
    q = _frazione(t.get("quota"))
    return q if q is not None else STATI_NON_FATTI[stato]


def prova_tappa(prova, pagine=None, pr=None) -> dict:
    ""

    base = {"pagine": set(pagine or ()), "pr": dict(pr or {}), "commit": set(), "conti": []}
    v = verifica_prova(prova, base)
    return v if v is not None else {"tipo": "dichiarata", "dove": None, "c_e": None}


RX_ID_VECCHIO = re.compile(r"(?<![\d.])\d+(?:\.\d+)+(?![\d.])")


def _figli_nominati(nome_tappa, figli: list[dict]) -> list:
    ""

    n = " ".join(str(nome_tappa or "").lower().split())
    numeri = set(RX_ID_VECCHIO.findall(n))
    out = []
    for f in figli:
        x = " ".join(str(f.get("nome") or "").lower().split())
        if (f.get("vecchio_id") and str(f["vecchio_id"]) in numeri) or (
            x
            and (
                x == n or (len(x) >= 8 and x in n) or (len(n) >= 8 and n in x) or stessa_voce(n, x)
            )
        ):
            out.append(f.get("id"))
    return out


def _tappe_dei_figli(tappe: list[dict], figli: list[dict]) -> bool:
    ""




    return any(_figli_nominati(t.get("nome"), figli) for t in tappe)


def _tappe_sono_i_figli(tappe: list[dict], figli: list[dict]) -> bool:
    ""


    return bool(tappe) and bool(figli) and all(_figli_nominati(t.get("nome"), figli) for t in tappe)


def _peso_scritto(v) -> float | None:
    ""
    if isinstance(v, bool):
        return None
    if isinstance(v, int | float):
        return float(v) if v > 0 else None
    w = PESI.get(str(v or "").strip().lower())
    return float(w) if w else None


def _pesi_dei_figli(figli: list[dict], dalle_tappe: dict, senza: float) -> dict:
    ""


    propri = {}
    for f in figli:
        w = f.get("peso")
        w = float(w) if isinstance(w, int | float) and not isinstance(w, bool) and w > 0 else None
        propri[f.get("id")] = w if w is not None else dalle_tappe.get(f.get("id"))
    dati = [w for w in propri.values() if w]
    media = sum(dati) / len(dati) if dati else senza
    return {k: (w or media) for k, w in propri.items()}


def _misura_letta(L: dict, misura) -> dict | None:
    ""

    if not misura:
        return None
    fatti, su, da = (tuple(misura) + (None, None, None))[:3]
    if not isinstance(su, int | float) or isinstance(su, bool) or su <= 0:
        return None
    f = fatti if isinstance(fatti, int | float) and not isinstance(fatti, bool) else 0
    m = (L.get("misura") or {}).get("valore") if isinstance(L.get("misura"), dict) else None
    peso = _peso_scritto(m.get("peso")) if isinstance(m, dict) else None
    return {
        "tipo": "misura",
        "nome": _t("come.misto_conto", fatti=_cifra(f), su=_cifra(su)),
        "peso": peso or PESO_MISURA_SENZA,


        "quota": max(0.0, min(1.0, f / su)),
        "fatti": f,
        "su": su,
        "da": da,
    }


def _cifra(x) -> str:
    ""
    return str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)


def _quota_della_tappa(t: dict, base: dict) -> tuple[float, str, dict]:
    ""

    q = _frazione(t.get("quota"))
    if q is None and _stato_letto(t.get("stato")) in STATI_FATTI:
        q = 1.0
    pv = verifica_prova(t.get("prova"), base)
    if pv is None:
        return (q or 0.0), "dichiarata", {"tipo": "dichiarata", "dove": None, "c_e": None}
    if pv["c_e"]:
        quota = pv["quota"]


        qt = _tetto_della_tappa(t)
        if qt is not None and pv["tipo"] != "cruscotto" and not pv.get("quota_sua"):
            quota = min(quota, qt)
        return quota, "con prova", pv
    return 0.0, "prova non soddisfatta", pv


def _dalla_tappa_del_padre(p: dict, P: dict, perc: dict, base: dict) -> dict:
    ""












    senza_misura = perc.get("chiave") == "da_misurare" or (
        perc.get("chiave") == "analisi" and perc.get("verso_obiettivo_dalle_tappe") is None
    )
    if not senza_misura or not p.get("padre") or p["padre"] not in P:
        return perc
    padre = P[p["padre"]]
    tappe = (padre["L"].get("tappe") or {}).get("valore") or []
    io = [{"id": "io", "nome": p.get("nome"), "vecchio_id": p.get("vecchio_id")}]
    for t in tappe if isinstance(tappe, list) else []:
        if isinstance(t, dict) and _figli_nominati(t.get("nome"), io):
            quota, conta, _ = _quota_della_tappa(t, base)
            parte = {"tipo": "tappa", "nome": t.get("nome"), "peso": 1.0, "quota": quota}
            return dict(
                perc,
                valore=round(100 * quota),
                chiave="tappa_del_padre",
                da_misurare=False,
                misto=True,
                parti=[parte],
                di_che_cosa=_t("perc.tappa_del_padre"),
                come=_t(
                    "come.tappa_del_padre", tappa=t.get("nome") or "", padre=padre.get("nome") or ""
                ),
                tappa_del_padre={"nome": t.get("nome"), "conta": conta},
            )
    return perc


def percentuale(p: dict, figli: list[dict], base: dict, da_rileggere: list, misura=None) -> dict:
    ""











    L = p["L"]
    analisi = (L.get("analisi") or {}).get("valore")
    fase = (L.get("fase") or {}).get("valore") if isinstance(L.get("fase"), dict) else None
    tappe_out, num, den, num_p = [], 0.0, 0.0, 0.0
    esatte: dict[int, float] = {}
    in_corso = 0
    tappe = (L.get("tappe") or {}).get("valore") or []
    for t in tappe if isinstance(tappe, list) else []:
        if not isinstance(t, dict):
            continue
        peso = PESI.get(str(t.get("peso", "")).lower(), 1)
        quota, conta, pv = _quota_della_tappa(t, base)
        num += peso * quota
        den += peso
        if conta == "con prova":
            num_p += peso * quota
        st_letto = _stato_letto(t.get("stato"))
        in_corso += st_letto in STATI_IN_CORSO and not quota
        tappe_out.append(
            {
                "nome": t.get("nome"),
                "peso": t.get("peso"),
                "quota": round(quota, 3),
                "conta": conta,
                "prova": pv,
            }
        )


        if st_letto:
            tappe_out[-1]["stato"] = st_letto


        esatte[id(tappe_out[-1])] = quota
    tl = L.get("tappe") or {}
    base_out = {
        "tappe": tappe_out,
        "con_prova": sum(1 for t in tappe_out if t["conta"] == "con prova"),
        "dichiarate": sum(1 for t in tappe_out if t["conta"] == "dichiarata"),


        "in_corso": in_corso,
        "prova_sparita": sum(1 for t in tappe_out if t["conta"] == "prova non soddisfatta"),
        "letto_il": tl.get("letto_il") if isinstance(tl, dict) else None,
        "da_rileggere": "tappe" in da_rileggere,
    }
    tappe_val = round(100 * num / den) if den else None
    base_out["verso_obiettivo_dalle_tappe"] = tappe_val
    base_out["solo_con_prova"] = round(100 * num_p / den) if den else None

    analisi_aperta = isinstance(analisi, dict) and analisi.get("fatta") is False
    si = 0
    if analisi_aperta:
        domande = analisi.get("domande") or []
        si = sum(1 for x in domande if isinstance(x, dict) and x.get("risposta"))
        base_out["analisi"] = _t("perc.analisi_riga", si=si, tot=DOMANDE_ANALISI)
    dentro = [f for f in figli if not f.get("fuori")]
    fuori = len(figli) - len(dentro)

    misurati = [f for f in dentro if f.get("valore") is not None]
    da_misurare = len(dentro) - len(misurati)
    base_out["figli_da_misurare"] = da_misurare









    con_misura = [
        f
        for f in figli
        if not f.get("da_misurare")
        and not f.get("dalla_tappa")
        and (f.get("fuori") or f.get("valore") is not None)
    ]
    specchio = _tappe_sono_i_figli(tappe_out, con_misura)
    dalle_tappe: dict = {}
    proprie = []
    for t in tappe_out:
        ids = _figli_nominati(t.get("nome"), con_misura) if con_misura else []
        if ids:
            t["nel_progetto_dentro"] = True
            w = float(PESI.get(str(t.get("peso", "")).lower(), 1))
            for i in ids:
                dalle_tappe[i] = dalle_tappe.get(i, 0.0) + w / len(ids)
        elif not specchio:
            proprie.append(t)





    vuoti = [
        f
        for f in dentro
        if f not in con_misura and (f.get("valore") is None or f.get("dalla_tappa"))
    ]
    rappresentati: set = set()
    for t in proprie:
        rappresentati.update(_figli_nominati(t.get("nome"), vuoti) if vuoti else [])
    if rappresentati:
        senza = sum(1 for f in vuoti if f.get("id") in rappresentati and f.get("valore") is None)
        da_misurare -= senza
        base_out["figli_da_misurare"] = da_misurare
        if senza:
            base_out["figli_da_misurare_con_tappa"] = senza
        misurati = [f for f in misurati if f.get("id") not in rappresentati]
    parte_misura = _misura_letta(L, misura)
    base_out["misura_nel_numero"] = parte_misura is not None
    if specchio:

        dalle_tappe = {}

    def _coda_fuori(come: str) -> str:
        if fuori:
            come += _t("come.misto_fuori", f=fuori)
        if da_misurare:
            come += _tn("come.da_misurare_fuori", da_misurare)
        return come

    def _da_misurare(come: str) -> dict:
        return dict(
            base_out,
            valore=None,
            chiave="da_misurare",
            di_che_cosa=_t("perc.da_misurare"),
            come=come,
            da_misurare=True,
        )

    if parte_misura is not None and parte_misura["da"] == "conto del cruscotto":


        return dict(
            base_out,
            valore=round(100 * parte_misura["quota"]),
            chiave="conto",
            misto=False,
            parti=[parte_misura],
            di_che_cosa=_t("perc.conto"),
            come=_t(
                "come.conto", fatti=_cifra(parte_misura["fatti"]), su=_cifra(parte_misura["su"])
            ),
        )
    if figli and not proprie and parte_misura is None:


        pesi = _pesi_dei_figli(dentro, dalle_tappe, 1.0)
        n = d = 0.0
        for f in misurati:
            w = pesi.get(f.get("id")) or 1.0
            n += w * f["valore"]
            d += w
        if not d:
            if dentro:
                return dict(
                    _da_misurare(_tn("come.programma_da_misurare", len(dentro))),
                    chiave="da_misurare",
                    di_che_cosa=_t("perc.da_misurare"),
                    da_rileggere=any(f.get("da_rileggere") for f in dentro),
                )
            if not tappe_out:
                return _da_misurare(_t("come.da_misurare"))
        else:
            come = (
                _t("come.programma_fuori", n=len(misurati), f=fuori)
                if fuori
                else _tn("come.programma", len(misurati))
            )
            if da_misurare:
                come += _tn("come.da_misurare_fuori", da_misurare)
            return dict(
                base_out,
                valore=round(n / d),
                chiave="programma",
                di_che_cosa=_t("perc.programma"),
                come=come,
                pesi_figli={k: round(v, 4) for k, v in pesi.items()},
                da_rileggere=any(f.get("da_rileggere") for f in dentro),
            )
    if dentro or (parte_misura is not None and proprie):






        parti = [
            {"tipo": "tappa", "nome": t["nome"], "peso": float(PESI.get(str(t.get("peso", "")).lower(), 1)),
             "quota": esatte.get(id(t), t["quota"])}
            for t in proprie
        ]
        if parte_misura is not None:
            parti.append(parte_misura)
        pesi = _pesi_dei_figli(dentro, dalle_tappe, PESO_FIGLIO_SENZA)
        for f in dentro:
            if f.get("id") in rappresentati:
                continue
            x = {"tipo": "figlio", "id": f.get("id"), "nome": f.get("nome"),
                 "peso": pesi.get(f.get("id")) or PESO_FIGLIO_SENZA,
                 "quota": max(0.0, min(1.0, (f.get("valore") or 0) / 100))}
            if f.get("valore") is None:
                x["da_misurare"] = True
            parti.append(x)
        contano = [x for x in parti if not x.get("da_misurare")]
        tot = sum(x["peso"] for x in contano)
        pezzi = []
        if proprie:
            pezzi.append(_tn("come.misto_tappe", len(proprie)))
        if parte_misura is not None:
            pezzi.append(parte_misura["nome"])
        if misurati:
            pezzi.append(_tn("come.misto_figli", len(misurati)))
        if not tot:
            return dict(_da_misurare(_coda_fuori(_t("come.da_misurare"))), parti=parti, misto=True)
        come = _t(
            "come.parti" if len(pezzi) > 1 or not proprie else "come.parti_tappe",
            parti=", ".join(pezzi[:-1]) + _t("come.parti_e") + pezzi[-1]
            if len(pezzi) > 1
            else pezzi[0],
        )
        con_figli = bool(dentro)
        return dict(
            base_out,
            valore=round(100 * sum(x["peso"] * x["quota"] for x in contano) / tot),
            chiave="programma" if con_figli else "obiettivo",
            misto=True,
            parti=parti,
            di_che_cosa=_t("perc.misto_conto")
            if parte_misura is not None
            else (_t("perc.misto") if proprie else _t("perc.programma")),
            come=_coda_fuori(come),
            da_rileggere=base_out["da_rileggere"] or any(f.get("da_rileggere") for f in dentro),
        )
    if parte_misura is not None and not proprie:

        return dict(
            base_out,
            valore=round(100 * parte_misura["quota"]),
            chiave="conto",
            misto=False,
            parti=[parte_misura],
            di_che_cosa=_t("perc.conto"),
            come=_t(
                "come.conto", fatti=_cifra(parte_misura["fatti"]), su=_cifra(parte_misura["su"])
            ),
        )






    if (
        analisi_aperta
        and tappe_val is None
        and (not isinstance(fase, str) or fase in FASI_DELL_ANALISI)
    ):
        la = L.get("analisi") or {}
        return dict(
            base_out,
            valore=round(100 * si / DOMANDE_ANALISI),
            chiave="analisi",
            di_che_cosa=_t("perc.analisi"),
            come=_t("come.analisi_uno" if si == 1 else "come.analisi", si=si, tot=DOMANDE_ANALISI),
            letto_il=la.get("letto_il"),
            da_rileggere="analisi" in da_rileggere,
        )
    if tappe_val is None:

        return _da_misurare(_coda_fuori(_t("come.da_misurare")))
    return dict(
        base_out,
        valore=tappe_val,
        chiave="obiettivo",
        di_che_cosa=_t("perc.obiettivo"),
        come=_tn(
            "come.tappe",
            len(tappe_out),
            p=base_out["con_prova"],
            d=base_out["dichiarate"],
            s=base_out["prova_sparita"],
        ),
    )


def _conta_su(p: dict, conti: list[dict]) -> tuple[int | None, int | None, str]:
    ""

    righe = [c for c in conti if stessa_voce(c.get("voce", ""), p.get("nome") or "")]
    if righe:
        c = max(righe, key=lambda c: str(c.get("quando") or ""))
        return c.get("fatti"), c.get("su"), "conto del cruscotto"
    m = (p["L"].get("misura") or {}).get("valore") or {}
    return (m.get("fatti"), m.get("su"), "letta") if isinstance(m, dict) else (None, None, "")


def _peso_nel_programma(p: dict):
    v = p["L"].get("peso_nel_programma")
    v = v.get("valore") if isinstance(v, dict) else v
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) and v > 0 else None


def _guasti_per(p: dict, guasti: list[dict]) -> list[str]:
    ""
    tipi = {k.split(":", 1)[0] for k in p["chiavi"]}
    out = []
    for g in guasti:
        tocca = g.get("tocca")
        if tocca is None or (tipi & set(tocca)):
            nome = str(g.get("fonte") or g.get("modulo") or "?")
            if nome not in out:
                out.append(nome)
    return out



CHI_LA_PERSONA = ("te", "tu", "you", "a te", "da te")

FASI_NON_PARTITE = ("in to-do",)


def _piega(s) -> str:
    ""
    t = unicodedata.normalize("NFD", str(s or ""))
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return " ".join(t.lower().split())


@functools.lru_cache(maxsize=1)
def _nomi_della_persona() -> frozenset:
    ""

    radice = os.path.dirname(QUI)
    if radice not in sys.path:
        sys.path.append(radice)
    try:

        import dati_propri  # noqa: PLC0415


        nomi = dati_propri.carica("sb_comandi_progetti", "NOMI_DELLA_PERSONA", [], facoltativa=True)

    except Exception:  # noqa: BLE001
        return frozenset()
    return frozenset(_piega(n) for n in nomi or () if isinstance(n, str) and n.strip())


def e_la_persona(chi) -> bool:
    ""


    if not chi:
        return False
    p = _piega(chi)
    for n in (*CHI_LA_PERSONA, *_nomi_della_persona()):
        if p == n or re.match(re.escape(n) + r"(?![\w'’])", p):
            return True
    return False


def _chi_della_prossima_mossa(p: dict):
    ""
    a = p["L"].get("adesso")
    v = a.get("valore") if isinstance(a, dict) else None
    voci = v if isinstance(v, list) else ([v] if v else [])
    for x in voci:
        if not x:
            continue
        return x.get("chi") if isinstance(x, dict) else None
    return None


def _non_ancora_partito(p: dict, P: dict, ult_lavoro_d) -> bool:
    ""



    padre = P.get(p.get("padre") or "")
    if padre is None:
        return False
    for k in ("chiusura", "in_pausa"):
        v = padre["S"].get(k)
        if isinstance(v, dict) and v.get("valore"):
            return False
    f = p["L"].get("fase")
    if not isinstance(f, dict) or _piega(f.get("valore")) not in FASI_NON_PARTITE:
        return False
    li = _dt(f.get("letto_il"))
    return not (li is not None and ult_lavoro_d is not None and ult_lavoro_d > li)



NON_LAVORO = ("task", "detto")

STATO_ASPETTA_TE = "s-aspetta-te"

STATO_IN_ATTESA = "in_attesa"


def calcola(P: dict, segnali: dict, ora: datetime, imp: dict) -> dict:
    ""
    ix = Indice(P)
    soglia = timedelta(days=imp["soglia_fermo_giorni"])
    finestra = timedelta(days=imp["finestra_nuovi_giorni"])
    C = {
        pid: {
            "sessioni": {},
            "eventi": [],
            "attese": [],
            "proposte": [],
            "vicine": [],
            "oggetti": {},
            "chiusure": [],
            "conti": [],
        }
        for pid in P
    }
    senza_progetto: list[dict] = []
    proposte_senza: list[dict] = []

    sess_per_sid = {}
    forti_di: dict[str, list] = {}
    for s in segnali["sessioni"]:
        sess_per_sid[s["sid"]] = s
        m = ix.abbina_dett(s.get("chiavi", []))
        ks = "sessione:" + str(s["sid"])
        m = {x: d for x, d in m.items() if ks not in P[x].get("negate", ())}
        if not m:
            continue

        esplicite = {x for x in m if ks in P[x]["forti"]}
        if esplicite:
            famiglie_prova = {ix.radice(x) for x in esplicite}
        else:
            famiglie_prova = {ix.radice(x) for x, d in m.items() if d["prova"]}
        for pid, d in m.items():
            forte = (pid in esplicite if esplicite else d["prova"]) and len(famiglie_prova) == 1
            tipo = (
                "progetto"
                if "progetto" in d["tipi"]
                else "pannello"
                if "pannello" in d["tipi"]
                else ("cartella" if "cartella" in d["tipi"] else "sessione")
            )
            if s.get("di_servizio") and not forte:

                C[pid]["servizio_passate"] = C[pid].get("servizio_passate", 0) + 1
                continue
            C[pid]["sessioni"][s["sid"]] = dict(s, forza=d["forza"], forte=forte, tipo_legame=tipo)
            if forte:
                forti_di.setdefault(s["sid"], []).append(pid)

    def legati(chiavi) -> list[str]:
        ""
        return [x for x, f in ix.abbina(chiavi).items() if f > FORZA_DEBOLE]


    for e in segnali["eventi"]:
        d = _dt(e.get("quando"))

        if d is None or d > ora + timedelta(minutes=10):
            continue
        for pid in legati(e.get("chiavi", [])):
            C[pid]["eventi"].append(dict(e, _d=d))

    for sid, pids in forti_di.items():
        s = sess_per_sid[sid]
        nome = nome_sessione(s)
        voci = [
            ("ultimo_umano", "evento.umano", "sessione"),
            ("ultima", "evento.ultima", "sessione"),
        ]
        tu = s.get("turno") or {}
        for chiave, testo, tipo in voci:
            d = _dt(s.get(chiave))
            if d is None or d > ora + timedelta(minutes=10):
                continue
            for pid in pids:
                C[pid]["eventi"].append(
                    {
                        "quando": iso(d),
                        "cosa": _t(testo, nome=nome),
                        "fonte": "sessione",
                        "tipo": tipo,
                        "sessione": sid,
                        "_d": d,
                    }
                )
        d = _dt(tu.get("quando"))
        if d is not None and d <= ora + timedelta(minutes=10):
            for pid in pids:
                C[pid]["eventi"].append(
                    {
                        "quando": iso(d),
                        "cosa": _t("evento.turno", nome=nome),
                        "fonte": tu.get("fonte") or "sessione",
                        "tipo": "turno",
                        "sessione": sid,
                        "_d": d,
                    }
                )

    for o in segnali["oggetti"]:
        if o.get("tipo") == TIPO_OGGETTO_TEMA:



            for pid, d in ix.abbina_dett(o.get("chiavi", [])).items():
                confermato = d["forza"] > FORZA_DEBOLE
                prima = C[pid]["oggetti"].get((o["tipo"], o.get("dove")))
                if prima is None or (confermato and not prima.get("confermato")):
                    C[pid]["oggetti"][(o["tipo"], o.get("dove"))] = dict(o, confermato=confermato)
            continue
        for pid in legati(o.get("chiavi", [])):
            C[pid]["oggetti"][(o["tipo"], o.get("dove"))] = o

        if o["tipo"] == "cartella" and not legati(o.get("chiavi", [])):
            for pid in ix.coppie_di(o.get("chiavi", [])):
                C[pid]["vicine"].append(o.get("dove"))

    for c in segnali["conti"]:
        for pid in legati(c.get("chiavi", [])):
            C[pid]["conti"].append(c)

    for c in segnali["chiusure"]:
        for pid in legati(c.get("chiavi", [])):
            C[pid]["chiusure"].append(c)

    def un_progetto(pids) -> str | None:
        ""

        radici = {ix.radice(x) for x in pids}
        if not pids or len(radici) != 1:
            return None
        fondo = ix.piu_in_fondo(pids)
        return fondo[0] if len(fondo) == 1 else radici.pop()


    for s in segnali["sessioni"]:
        tu = s.get("turno") or {}
        if not s.get("viva") or s.get("di_servizio") or not tu.get("testo"):
            continue
        dal = _dt(tu.get("quando"))
        umano = _dt(s.get("ultimo_umano"))
        if dal is None:
            continue
        risposto = umano is not None and umano > dal

        if s.get("stato") == "busy" and not tu.get("fine") and not risposto:
            continue
        k = classifica_turno(tu["testo"])
        if k["tipo"] == "niente" or (risposto and k["tipo"] != "domanda"):
            continue
        nome = nome_sessione(s)
        a = {
            "tipo": k["tipo"],
            "chi": "te",
            "che_cosa": k["frase"],
            "dal": tu.get("quando"),
            "fonte": _t("attesa.turno", nome=nome),
            "sessione": s["sid"],
            "sessioni_nominate": [s["sid"]],
        }
        pid = un_progetto(forti_di.get(s["sid"], []))
        if pid is None:
            dalla_frase = set(legati(tu.get("chiavi") or [])) | _progetti_nominati(k["frase"], P)
            pid = un_progetto(dalla_frase)
        if pid is None:
            possibili = sorted(
                set(forti_di.get(s["sid"]) or []) | {x for x in C if s["sid"] in C[x]["sessioni"]}
            )
            (senza_progetto if k["tipo"] == "domanda" else proposte_senza).append(
                dict(a, dal=iso(dal), candidati=possibili)
            )
            continue
        (C[pid]["attese"] if k["tipo"] == "domanda" else C[pid]["proposte"]).append(a)

    for a in segnali["attese"]:
        m = {x: f for x, f in ix.abbina(a.get("chiavi", [])).items() if f > FORZA_DEBOLE}
        if not m:
            senza_progetto.append(dict(a, tipo=a.get("tipo", "domanda"), candidati=[]))
            continue
        top = max(m.values())
        pid = un_progetto([x for x, f in m.items() if f == top])
        if pid is None:
            senza_progetto.append(dict(a, tipo=a.get("tipo", "domanda"), candidati=sorted(m)))
            continue
        C[pid]["attese"].append(dict(a, tipo=a.get("tipo", "domanda")))

    base = {
        "pagine": {
            k.split(":", 1)[1]
            for o in segnali["oggetti"]
            if o["tipo"] == "pagina"
            for k in o["chiavi"]
            if k.startswith("pagina:")
        },
        "pr": {},
        "commit": set(),
        "conti": segnali["conti"],
    }
    for e in segnali["eventi"]:
        if e.get("tipo") == "pr" and e.get("pr"):
            if base["pr"].get(e["pr"]) != "MERGED":
                base["pr"][e["pr"]] = e.get("stato")
        if e.get("tipo") == "commit" and e.get("commit"):
            base["commit"].add(e["commit"])

    figli_di: dict[str, list] = {}
    for pid, p in P.items():
        if p.get("padre") in P:
            figli_di.setdefault(p["padre"], []).append(pid)

    out: dict[str, dict] = {}

    def ultima_di(pid, senza_detti=False, solo_lavoro=False):
        ""


        evs = list(C[pid]["eventi"])
        for f in figli_di.get(pid, []):
            evs += C[f]["eventi"]
        if senza_detti:
            evs = [e for e in evs if e.get("tipo") != "detto"]
        if solo_lavoro:
            evs = [e for e in evs if e.get("tipo") not in NON_LAVORO]
        return max(evs, key=lambda e: e["_d"]) if evs else None

    def uno(pid, visti=()):
        if pid in out:
            return out[pid]
        p = P[pid]
        c = C[pid]
        ult = ultima_di(pid)
        ult_d = ult["_d"] if ult else None



        nato = _dt(p.get("nato_il")) if not p.get("vecchio_id") else None
        if nato is not None and nato > ora + timedelta(minutes=10):
            nato = None


        in_elenco = _dt(p.get("in_elenco_dal"))
        if in_elenco is not None and in_elenco > ora + timedelta(minutes=10):
            in_elenco = None
        presenti = [x for x in (ult_d, nato, in_elenco) if x is not None]
        rif_fermo = max(presenti) if presenti else None
        sess = sorted(
            c["sessioni"].values(),
            key=lambda s: (_dt(s.get("prima")) or _dt(s.get("ultima")) or ora),
        )
        forti = [s for s in sess if s.get("forte")]

        aperte, risposte = [], []
        for a in sorted(c["attese"], key=lambda a: _dt(a.get("dal")) or ora):
            dal = _dt(a.get("dal"))
            risposta = None

            for sid in a.get("sessioni_nominate") or []:
                s = sess_per_sid.get(sid)
                u = _dt(s.get("ultimo_umano")) if s else None
                if (
                    u is not None
                    and dal is not None
                    and u > dal
                    and (risposta is None or u > risposta[0])
                ):
                    risposta = (u, nome_sessione(s))
            vista = {
                "chi": a.get("chi", "te"),
                "che_cosa": a.get("che_cosa"),
                "dal": iso(dal) if dal else a.get("dal"),
                "fonte": a.get("fonte"),
                "sessione": a.get("sessione"),
            }
            if risposta and vista["chi"] == "te":
                risposte.append(
                    dict(
                        vista, hai_risposto_il=iso(risposta[0]), dove=risposta[1], da_rileggere=True
                    )
                )
            else:
                aperte.append(vista)
        proposte = [
            {
                "che_cosa": a["che_cosa"],
                "dal": iso(_dt(a.get("dal"))),
                "fonte": a.get("fonte"),
                "sessione": a.get("sessione"),
            }
            for a in c["proposte"]
        ]
        per_te = [a for a in aperte if a["chi"] == "te"]
        dai_figli = sum(
            len([x for x in uno(f, visti + (pid,))["attese"]["aperte"] if x["chi"] == "te"])
            for f in figli_di.get(pid, [])
            if f not in visti
        )
        occupate = [s for s in forti if s.get("viva") and s.get("stato") == "busy"]
        mancano = _guasti_per(p, segnali.get("guasti", []))

        conf = p["S"].get("chiusura")
        pausa = p["S"].get("in_pausa")
        chiuso = isinstance(conf, dict) and bool(conf.get("valore"))
        in_pausa = isinstance(pausa, dict) and bool(pausa.get("valore"))
        ult_fonti = ultima_di(pid, senza_detti=True)
        ult_fonti_d = ult_fonti["_d"] if ult_fonti else None




        task_tua = (segnali.get("task_aspetta_te") or {}).get(pid) or []
        ad = p["L"].get("adesso")
        ad_li = _dt(ad.get("letto_il")) if isinstance(ad, dict) else None
        adesso_fresco = ad_li is not None and not (ult_fonti_d is not None and ult_fonti_d > ad_li)
        da_adesso = adesso_fresco and e_la_persona(_chi_della_prossima_mossa(p))
        tocca_a_te = not chiuso and not in_pausa and (bool(task_tua) or da_adesso)
        tocca_da = None if not tocca_a_te else ("task" if task_tua else "adesso")


        ult_lavoro = ultima_di(pid, senza_detti=True, solo_lavoro=True)
        non_partito = _non_ancora_partito(p, P, ult_lavoro["_d"] if ult_lavoro else None)

        altri_att = [a for a in aperte if a["chi"] not in ("te", "il lavoro")]
        task_att = (segnali.get("task_in_attesa") or {}).get(pid) or []
        if isinstance(conf, dict) and conf.get("valore"):
            dd = conf.get("data")
            stato = {
                "chiave": "chiuso",
                "parola": _t("stato.chiuso", tipo=parola_tipo(conf["valore"])),
                "dal": dd.get("iso") if isinstance(dd, dict) else dd,
                "perche": _t("perche.chiusura"),
            }
        elif isinstance(pausa, dict) and pausa.get("valore") and not per_te:
            dd = pausa.get("data")
            stato = {
                "chiave": "pausa",
                "parola": _t("stato.pausa"),
                "dal": dd.get("iso") if isinstance(dd, dict) else None,
                "perche": _t("perche.pausa"),
            }
        elif per_te:
            perche = _tn("perche.attese", len(per_te))
            if occupate:
                perche += ", " + _t("perche.al_lavoro", nome=nome_sessione(occupate[0]))
            stato = {
                "chiave": "attesa",
                "parola": _t("stato.attesa"),
                "dal": per_te[0]["dal"],
                "perche": perche,
            }


            if isinstance(pausa, dict) and pausa.get("valore"):
                stato["in_pausa"] = True
                stato["perche"] = perche + ", " + _t("perche.e_in_pausa")

                stato["parola"] = _t("stato.pausa_attesa")
        elif mancano:
            stato = {
                "chiave": "non_so",
                "parola": _t("stato.non_so"),
                "dal": None,
                "perche": _t("perche.manca", fonti=", ".join(mancano)),
            }
        elif occupate:
            d = min(_dt(s.get("stato_dal")) or ora for s in occupate)
            stato = {
                "chiave": "corso",
                "parola": _t("stato.corso"),
                "dal": iso(d),
                "perche": _t("perche.al_lavoro", nome=nome_sessione(occupate[0])),
            }
        elif non_partito:



            stato = {
                "chiave": "non_partito",
                "parola": _t("stato.non_partito"),
                "dal": None,
                "perche": _t("perche.non_partito", padre=_nome_per_storia(P, p.get("padre"))),
            }
        elif altri_att or task_att:




            date = [
                d
                for d in [_dt(a["dal"]) for a in altri_att] + [_dt(x["dal"]) for x in task_att]
                if d
            ]
            dal_d = min(date) if date else None
            chi = altri_att[0]["chi"] if altri_att else _t("chi.altri")
            giorni = (ora - dal_d).days if dal_d is not None else None
            oltre = dal_d is not None and ora - dal_d > soglia
            perche = [_tn("perche.altri", len(altri_att))] if altri_att else []
            if task_att:
                perche.append(_tn("perche.task_attesa", len(task_att)))
            stato = {
                "chiave": "altri",
                "parola": _tn("stato.altri_da", giorni, chi=chi) if oltre else _t("stato.altri"),
                "dal": iso(dal_d) if dal_d else (altri_att[0]["dal"] if altri_att else None),
                "perche": ", ".join(perche),
                "chi": chi,
                "giorni": giorni,
                "oltre_la_soglia": oltre,
                "task_in_attesa": task_att,
            }
        elif rif_fermo is None or ora - rif_fermo > soglia:

            stato = {
                "chiave": "fermo",
                "parola": _tn("stato.fermo", (ora - rif_fermo).days)
                if rif_fermo
                else _t("stato.fermo_senza"),
                "dal": iso(rif_fermo),
                "perche": _t("perche.fermo_giorni", giorni=(ora - rif_fermo).days)
                if rif_fermo
                else _t("perche.fermo"),
            }
        else:
            stato = {
                "chiave": "nessuno",
                "parola": _t("stato.nessuno"),
                "dal": iso(ult_d),
                "perche": _t("perche.nessuno"),
            }
        stato["fonti_mancanti"] = mancano

        dopo = [
            (d, s)
            for s in sess
            if not s.get("forte")
            for d in [_dt(s.get("ultima"))]
            if d is not None and (ult_d is None or d > ult_d) and d <= ora + timedelta(minutes=10)
        ]
        if dopo:
            d, s = max(dopo, key=lambda x: x[0])
            stato["ci_e_passata_dopo"] = {
                "sessione": s["sid"],
                "nome": s.get("nome"),
                "quando": iso(d),
                "frase": _t("perche.passata_dopo", nome=nome_sessione(s)),
            }

        da_rileggere = []
        for k, v in p["L"].items():
            li = _dt((v or {}).get("letto_il")) if isinstance(v, dict) else None
            if li is not None and ult_fonti_d is not None and ult_fonti_d > li:
                da_rileggere.append(k)

        conti_ok = list(c["conti"])
        antenato, saliti = p.get("padre"), {pid}
        while antenato in C and antenato not in saliti:
            saliti.add(antenato)
            conti_ok += C[antenato]["conti"]
            antenato = P[antenato].get("padre")
        fatti, su, mda = _conta_su(p, conti_ok)

        figli = []
        for f in figli_di.get(pid, []):
            if f in visti:
                continue
            fo = uno(f, visti + (pid,))
            pf = fo["percentuale"]
            chf = P[f]["S"].get("chiusura")
            tipo_ch = chf.get("valore") if isinstance(chf, dict) else None
            ff, fs = fo["misura"]["fatti"], fo["misura"]["su"]
            if tipo_ch in FUORI_DAL_PROGRAMMA:
                valore, da = None, _t("stato.chiuso", tipo=parola_tipo(tipo_ch))
            elif tipo_ch:
                valore, da = 100, _t("figlio.chiuso")
            elif pf.get("chiave") == "analisi":





                tv = pf.get("verso_obiettivo_dalle_tappe")
                if tv is None:
                    valore, da = None, _t("figlio.da_misurare")
                else:
                    valore, da = tv, _t("figlio.analisi")
            elif pf.get("chiave") == "da_misurare":

                valore, da = None, _t("figlio.da_misurare")
            else:




                valore, da = pf.get("valore"), _t("figlio.suo_numero")
            figli.append(
                {
                    "id": f,
                    "vecchio_id": P[f].get("vecchio_id"),
                    "nome": P[f]["nome"],
                    "valore": valore,
                    "valore_da": da,
                    "fuori": tipo_ch in FUORI_DAL_PROGRAMMA,
                    "peso": _peso_nel_programma(P[f]),
                    "di_che_cosa": pf.get("di_che_cosa"),
                    "fatti": ff,
                    "su": fs,
                    "misura_da": fo["misura"]["da"],
                    "stato": fo["stato"]["parola"],

                    "da_misurare": not tipo_ch and valore is None,

                    "dalla_tappa": not tipo_ch and pf.get("chiave") == "tappa_del_padre",
                    "da_rileggere": bool(pf.get("da_rileggere")) and da == _t("figlio.suo_numero"),
                }
            )
        perc = percentuale(
            p, figli, dict(base, conti=conti_ok), da_rileggere, misura=(fatti, su, mda)
        )

        perc = _dalla_tappa_del_padre(p, P, perc, dict(base, conti=conti_ok))

        segnali_ch = []
        cl = p["L"].get("chiusura_letta")
        if (
            isinstance(cl, dict)
            and isinstance(cl.get("valore"), dict)
            and cl["valore"].get("proposta") not in (None, "", "nessuna")
        ):
            segnali_ch.append(
                {
                    "segnale": _t(
                        "chiusura.lettura", proposta=parola_tipo(cl["valore"].get("proposta"))
                    ),
                    "tipo": "lettura",
                    "quando": cl.get("letto_il"),
                    "prova": cl["valore"].get("prova"),
                    "da_rileggere": "chiusura_letta" in da_rileggere,
                }
            )
        for ch in c["chiusure"]:
            d = _dt(ch.get("quando"))
            if d is None and ch.get("tipo") == "consegna":
                continue
            dopo = [
                e
                for e in c["eventi"]
                if d is not None
                and e["_d"] > d + timedelta(minutes=5)
                and e.get("tipo") not in ("sessione", "turno", "detto")
            ]
            if ch.get("tipo") == "consegna" and (dopo or (d and ora - d < soglia)):
                continue
            segnali_ch.append(
                {
                    "segnale": ch.get("segnale"),
                    "tipo": ch.get("tipo"),
                    "quando": ch.get("quando"),
                    "prova": ch.get("prova"),
                }
            )
        pausa_d = _dt(pausa.get("data")) if in_pausa else None
        for sc in (p["S"].get("scadenze") or {}).get("valore") or []:

            if not isinstance(sc, dict) or sc.get("tipo") != "scadenza":
                continue
            d = _dt(sc.get("data"))

            if (
                d is not None
                and isinstance(sc.get("data"), dict)
                and sc["data"].get("precisione") == "giorno"
            ):
                d = d + timedelta(days=1)


            if pausa_d is not None and d is not None and d <= pausa_d:
                continue
            if d is not None and d < ora and not any(e["_d"] > d for e in c["eventi"]):
                segnali_ch.append(
                    {
                        "segnale": _t("chiusura.data", cosa=sc.get("cosa")),
                        "tipo": "scadenza",
                        "quando": iso(_dt(sc.get("data"))),
                        "prova": sc.get("fonte"),
                    }
                )

        if (
            perc["tappe"]
            and all(t["quota"] >= 1 for t in perc["tappe"])
            and not (
                perc.get("misto")
                and (
                    (perc.get("valore") or 0) < 100
                    or perc.get("figli_da_misurare")
                    or perc.get("figli_da_misurare_con_tappa")
                )
            )
        ):
            segnali_ch.append(

                {"segnale": _t("chiusura.tappe"), "tipo": "tappe", "quando": None, "prova": None}
            )




        rimesso_fermo = (
            stato["chiave"] == "fermo"
            and in_elenco is not None
            and rif_fermo == in_elenco
            and (ult_d is None or ult_d <= in_elenco)
        )


        if stato["chiave"] == "fermo" and not tocca_a_te and not (altri_att or task_att):
            segnali_ch.append(
                {
                    "segnale": stato["perche"],
                    "tipo": "fermo",
                    "quando": stato["dal"],
                    "prova": L("nessun evento", "no events"),
                    "rimesso_a_vista": rimesso_fermo,
                }
            )


        rif = p["S"].get("chiusura_rifiutata")
        rif_d = (
            _dt((rif or {}).get("data")) if isinstance(rif, dict) and rif.get("valore") else None
        )
        if rif_d is not None:
            segnali_ch = [
                s
                for s in segnali_ch
                if s.get("tipo") not in SPENTI_DA_TIENI
                or (_dt(s.get("quando")) is not None and _dt(s.get("quando")) >= rif_d)
            ]
        chiusura = None
        if segnali_ch and not (isinstance(conf, dict) and conf.get("valore")):
            chiusura = {
                "segnali": segnali_ch,
                "percentuale": perc["valore"],
                "di_che_cosa": perc["di_che_cosa"],

                "da_misurare": perc.get("chiave") == "da_misurare",
                "ultima_cosa": _ult(ult),
                "il_si_e_della_persona": True,
                "proposta": proposta_letta(p, P, da_rileggere),

                "rimesso_a_vista": any(
                    s.get("tipo") == "fermo" and s.get("rimesso_a_vista") for s in segnali_ch
                ),
            }
        sessioni_vista = [
            {
                "sessione": s["sid"],
                "nome": s.get("nome"),
                "nome_a_vista": nome_sessione(s),
                "pannello": s.get("titolo_pannello"),
                "viva": bool(s.get("viva")),
                "stato": s.get("stato"),
                "prima": iso(_dt(s.get("prima"))),
                "ultima": iso(_dt(s.get("ultima"))),
                "ultimo_messaggio_tuo": iso(_dt(s.get("ultimo_umano"))),
                "forte": bool(s.get("forte")),
                "di_servizio": bool(s.get("di_servizio")),
                "legame": _t("legame." + s.get("tipo_legame", "sessione")),
                "tipo_legame": s.get("tipo_legame"),
                "come": None if s.get("forte") else _t("legame.debole"),
            }
            for s in sess
        ]
        oggetti = sorted(
            c["oggetti"].values(),
            key=lambda o: _dt(o.get("ultima")) or datetime(1970, 1, 1, tzinfo=UTC),
            reverse=True,
        )
        forti_vista = [s for s in sessioni_vista if s["forte"]]
        o = {
            "stato": stato,
            "tocca_a_te": tocca_a_te,

            "tocca_a_te_da": tocca_da,
            "tocca_a_te_task": task_tua[0] if tocca_a_te and task_tua else None,
            "attese": {
                "prima": per_te[0] if per_te else (aperte[0] if aperte else None),
                "altre": max(0, len(aperte) - 1),
                "aperte": aperte,
                "hai_risposto": risposte,
                "dai_progetti_dentro": dai_figli,
                "proposte_aperte": proposte,
            },
            "ultima_cosa": _ult(ult),
            "sessioni": sessioni_vista,
            "sessioni_vive": sum(1 for s in forti_vista if s["viva"]),
            "sessioni_chiuse": sum(1 for s in forti_vista if not s["viva"]),
            "ci_sono_passate": sum(1 for s in sessioni_vista if not s["forte"]),
            "agenti_di_servizio_passati": c.get("servizio_passate", 0),
            "pagine": [x for x in oggetti if x["tipo"] == "pagina"],
            "cartelle": [x for x in oggetti if x["tipo"] == "cartella"],
            "repo": [x for x in oggetti if x["tipo"] == "repo"],

            "temi": [x for x in oggetti if x["tipo"] == TIPO_OGGETTO_TEMA],
            "percentuale": perc,
            "misura": {"fatti": fatti, "su": su, "da": mda},
            "figli": figli,
            "da_rileggere": sorted(da_rileggere),
            "chiusura_proposta": chiusura,
            "eventi": [
                dict({k: v for k, v in e.items() if k != "_d"}, quando=iso(e["_d"]))
                for e in sorted(c["eventi"], key=lambda e: e["_d"], reverse=True)[:40]
            ],
            "conti": c["conti"],
            "vicine": sorted(c["vicine"]),
        }
        out[pid] = o
        return o

    for pid in P:
        uno(pid)

    scartate: list[dict] = []
    return {
        "progetti": out,
        "da_collegare": da_collegare(
            P, ix, segnali, ora, finestra, set(segnali.get("scartate") or ()), scartate
        ),
        "scartate": scartate,
        "attese_senza_progetto": [_vista_attesa(a, P) for a in senza_progetto],
        "proposte_senza_progetto": [_vista_attesa(a, P) for a in proposte_senza],
        "indice": ix,
    }


def forte_su(P: dict, k: str, fuori_da: str | None = None) -> list[dict]:
    ""

    radice = _radice_di(P, fuori_da) if fuori_da else None
    out = []
    for q, p in P.items():
        if k not in p.get("forti", ()) or k in p.get("negate", ()):
            continue
        if radice is not None and _radice_di(P, q) == radice:
            continue
        riservato = _riservato_su(P, q)
        out.append(
            {
                "id": None if riservato else q,
                "nome": _t("forte_su.riservato") if riservato else p.get("nome"),
                "_id": q,
            }
        )
    return out


def _vista_attesa(a: dict, P: dict) -> dict:
    sid = a.get("sessione")
    return {
        "che_cosa": a.get("che_cosa"),
        "dal": iso(_dt(a.get("dal"))) or a.get("dal"),
        "fonte": a.get("fonte"),
        "sessione": sid,


        "chiave": f"sessione:{sid}" if sid else None,
        "forte_su": [
            {k: v for k, v in x.items() if k != "_id"} for x in forte_su(P, f"sessione:{sid}")
        ]
        if sid
        else [],
        "progetti_possibili": [
            {"id": x, "nome": _t("riservato") if P[x].get("riservato") else P[x]["nome"]}
            for x in a.get("candidati") or []
            if x in P
        ],
    }


def _stessa_cosa(a: str, b: str) -> bool:
    ""
    if a == b:
        return True
    ta, _, va = a.partition(":")
    tb, _, vb = b.partition(":")
    if ta == tb == "cartella":
        va, vb = va.rstrip("/"), vb.rstrip("/")
        return va.startswith(vb + "/") or vb.startswith(va + "/")
    return False


def _perche_della_proposta(p: dict, chiavi: list[str]) -> dict:
    ""

    for k in chiavi:
        if k in p.get("chiavi", ()) and k not in p.get("forti", ()):
            tipo = k.partition(":")[0]
            if tipo in PERCHE_PROPOSTA:
                return {"perche": PERCHE_PROPOSTA[tipo], "tipo_chiave": tipo}
    return {"perche": PERCHE_PROPOSTA_ALTRO, "tipo_chiave": "sessione"}


def da_collegare(
    P: dict,
    ix: Indice,
    segnali: dict,
    ora: datetime,
    finestra: timedelta,
    scartate: set | None = None,
    fuori: list | None = None,
) -> list[dict]:
    ""


    scartate = scartate or set()
    tenuti = []
    for cand in segnali["candidati"]:
        d = _dt(cand.get("quando"))
        if cand.get("sempre") is not True and (d is None or ora - d > finestra):
            continue
        m = ix.abbina_dett(cand.get("chiavi", []))
        if any(x["forza"] > FORZA_DEBOLE for x in m.values()):
            continue
        if scartate & set(cand.get("chiavi", [])):
            if fuori is not None:
                fuori.append(
                    {
                        "tipo": cand.get("tipo"),
                        "nome": cand.get("nome"),
                        "quando": iso(d) if d else cand.get("quando"),
                        "chiavi": sorted(scartate & set(cand.get("chiavi", []))),
                    }
                )
            continue
        tenuti.append((cand, d, m))

    padre = list(range(len(tenuti)))

    def trova(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    chiavi_di = [
        [k for k in c.get("chiavi", []) if not k.startswith("coppia:")] for c, _, _ in tenuti
    ]
    for i in range(len(tenuti)):
        for j in range(i + 1, len(tenuti)):
            if any(_stessa_cosa(a, b) for a in chiavi_di[i] for b in chiavi_di[j]):
                padre[trova(i)] = trova(j)
    gruppi: dict[int, list] = {}
    for i in range(len(tenuti)):
        gruppi.setdefault(trova(i), []).append(i)
    out = []
    for membri in gruppi.values():
        cose = [tenuti[i] for i in membri]

        tipi = ("sessione:", "cartella:", "pagina:")
        cose.sort(
            key=lambda x: min(
                (
                    i
                    for i, t in enumerate(tipi)
                    if any(k.startswith(t) for k in x[0].get("chiavi", []))
                ),
                default=3,
            )
        )
        chiavi = [k for c, _, _ in cose for k in c.get("chiavi", [])]
        deboli = sorted({x for _, _, m in cose for x in m})


        proposta = [
            dict(
                {"id": x, "nome": P[x]["nome"]},
                **_perche_della_proposta(P[x], chiavi),
            )
            for x in deboli
            if not P[x].get("riservato")
        ]
        if not proposta:
            proposta = [
                {"id": x, "nome": P[x]["nome"], "perche": "stessa coppia di cartelle"}
                for x in sorted(ix.coppie_di(chiavi))
                if not P[x].get("riservato")
            ]
        quando = max((d for _, d, _ in cose if d), default=None)
        voce = {

            "chiavi": list(dict.fromkeys(k for k in chiavi if not k.startswith("coppia:"))),
            "tipo": cose[0][0].get("tipo"),
            "nome": cose[0][0].get("nome"),
            "quando": iso(quando) if quando else cose[0][0].get("quando"),
            "prova": cose[0][0].get("prova"),
            "da_confermare": bool(deboli),
            "anche": [
                {"tipo": c.get("tipo"), "nome": c.get("nome"), "prova": c.get("prova")}
                for c, _, _ in cose[1:]
            ]

            + [a for a in cose[0][0].get("anche") or [] if isinstance(a, dict)],
            "proposta": proposta[:3],
        }


        if isinstance(cose[0][0].get("parere"), dict):
            voce["parere"] = cose[0][0]["parere"]
        out.append(voce)
    out.sort(key=lambda x: str(x.get("quando") or ""), reverse=True)
    return out


def _ult(e: dict | None) -> dict | None:
    if not e:
        return None
    return {
        "quando": iso(e["_d"]),
        "cosa": e.get("cosa"),
        "fonte": e.get("fonte"),
        "tipo": e.get("tipo"),
    }


def tipo_chiusura(v) -> str | None:
    ""

    s = re.sub(r"[\s_]+", "-", str(v or "").strip().lower())
    return s if s in TIPI_CHIUSURA else None


def proposta_letta(p: dict, P: dict, da_rileggere=()) -> dict | None:
    ""

    cl = p["L"].get("chiusura_letta")
    v = cl.get("valore") if isinstance(cl, dict) else None
    if not isinstance(v, dict) or v.get("proposta") in (None, "", "nessuna"):
        return None
    sd = v.get("superato_da")
    superato = None
    if sd:
        q = P.get(str(sd)) if isinstance(sd, str) else None
        if q is not None:

            riservato = _riservato_su(P, q["id"])
            superato = {
                "id": None if riservato else q["id"],
                "nome": _t("forte_su.riservato") if riservato else q.get("nome"),
            }
        else:
            superato = {"testo": sd if isinstance(sd, str) else json.dumps(sd, ensure_ascii=False)}
    return {
        "tipo": tipo_chiusura(v.get("proposta")),

        "letta": parola_tipo(v.get("proposta")),
        "residuo": v.get("residuo"),
        "superato_da": superato,
        "da_rileggere": "chiusura_letta" in da_rileggere,
    }


def _valore(v):
    return v.get("valore") if isinstance(v, dict) else v


def _campo_L(p: dict, k: str, rileggere: list) -> dict | None:
    v = p["L"].get(k)
    if not isinstance(v, dict):
        return None
    return {
        "valore": v.get("valore"),
        "letto_il": v.get("letto_il"),
        "fonti": v.get("fonti"),
        "da_rileggere": k in rileggere,
    }


def leggi_priorita(testo) -> int:
    ""

    if isinstance(testo, int) and not isinstance(testo, bool) and testo in PRIORITA:
        return testo
    m = _PRIO_FORMA.match(str(testo or "").strip().casefold())
    if isinstance(testo, bool) or not m or not str(testo).strip().isascii():
        raise Errore(
            F(
                f"la priorità va da P0 a P3, non «{testo}»",
                f"the priority goes from P0 to P3, not “{testo}”",
            ),
            codice="priorita_non_valida",
        )
    return int(m.group(1))


def _valore_priorita(valore: str):
    ""


    if valore is None:
        return None
    t = str(valore).strip()
    if t == "null":
        return None
    if t.startswith('"'):
        with contextlib.suppress(ValueError):
            x = json.loads(t)
            if isinstance(x, str):
                t = x
    return leggi_priorita(t)


def controlla_priorita_letta(v) -> dict:
    ""



    if not isinstance(v, dict):
        raise Errore(
            F(
                "una priorità proposta è un oggetto con «livello» e «perche»",
                "a proposed priority is an object with “livello” and “perche”",
            ),
            codice="priorita_non_valida",
        )
    livello = leggi_priorita(v.get("livello"))
    perche = v.get("perche")
    if not isinstance(perche, str) or not perche.strip():
        raise Errore(
            F("una priorità proposta dice il suo perché", "a proposed priority needs a reason"),
            codice="priorita_non_valida",
        )
    fatto = v.get("fatto")
    fatto = fatto.strip() if isinstance(fatto, str) else None
    if livello == 0 and not fatto:
        raise Errore(
            F(
                "una P0 proposta dice il fatto che ferma tutto (la cosa rotta o la scadenza)",
                "a proposed P0 says the fact that stops everything (the broken thing or the deadline)",
            ),
            codice="p0_senza_fatto",
        )
    return dict(v, livello=livello, perche=perche.strip(), fatto=fatto or None)


def priorita_di(p: dict, rileggere: list | tuple = ()) -> dict | None:
    ""



    s = p["S"].get("priorita")
    detta = None
    if isinstance(s, dict) and s.get("valore") is not None:
        with contextlib.suppress(Errore):
            detta = leggi_priorita(s.get("valore"))
    proposta = None
    letta = p["L"].get("priorita")
    if isinstance(letta, dict):
        with contextlib.suppress(Errore):
            proposta = controlla_priorita_letta(letta.get("valore"))
    if detta is not None:
        dd = s.get("data")
        detta_il = dd.get("iso") if isinstance(dd, dict) else dd
        diversa = None
        if proposta is not None and proposta["livello"] != detta:
            li, di = _dt(letta.get("letto_il")), _dt(detta_il)
            if li is not None and (di is None or li > di):
                diversa = {
                    "livello": proposta["livello"],
                    "perche": proposta["perche"],
                    "fatto": proposta["fatto"],
                    "letto_il": letta.get("letto_il"),
                }
        return {
            "livello": detta,
            "strato": "S",
            "fonte": s.get("fonte"),
            "detta_il": detta_il,
            "proposta_diversa": diversa,
        }
    if proposta is not None:
        return {
            "livello": proposta["livello"],
            "strato": "L",
            "perche": proposta["perche"],
            "fatto": proposta["fatto"],
            "letto_il": letta.get("letto_il"),
            "fonti": letta.get("fonti"),
            "da_rileggere": "priorita" in rileggere,
            "proposta_diversa": None,
        }
    return None


def _ha_testo(v) -> bool:
    ""

    x = _valore(v)
    if isinstance(x, dict):
        x = x.get("testo")
    if isinstance(x, str):
        return bool(x.strip())
    if isinstance(x, list | tuple):
        return bool(x)
    return x is not None


def mancanti_di_base(p: dict) -> list[str]:
    ""


    S, L = p.get("S") or {}, p.get("L") or {}
    return [k for k in CAMPI_DI_BASE if not (_ha_testo(S.get(k)) or _ha_testo(L.get(k)))]


def testata(p: dict, c: dict, P: dict) -> dict:
    ""
    rl = c["da_rileggere"]
    dsa_s = p["S"].get("dove_si_arriva")

    if isinstance(dsa_s, dict) and _valore(dsa_s) not in (None, ""):
        dsa = {
            "testo": _valore(dsa_s),
            "parole_della_persona": True,
            "fonte": dsa_s.get("fonte"),
            "strato": "S",
        }
    else:
        letto = _campo_L(p, "dove_si_arriva", rl)
        if letto:
            dsa = dict(letto, testo=letto["valore"], parole_della_persona=False, strato="L")
        else:
            dsa = {
                "testo": None,
                "parole_della_persona": False,
                "strato": None,
                "nota": _t("dsa.nota"),
            }
    link = []
    for o in c["pagine"]:
        link.append({"etichetta": "Pagina", "titolo": o.get("titolo"), "dove": o.get("dove")})
    for o in c["cartelle"]:
        link.append({"etichetta": "Cartella", "titolo": o.get("titolo"), "dove": o.get("dove")})
    for s in c["sessioni"]:
        if s["forte"]:
            link.append(
                {
                    "etichetta": "Sessione",
                    "titolo": s.get("pannello") or s.get("nome"),
                    "dove": s["sessione"],
                    "viva": s["viva"],
                }
            )
    for o in c["repo"]:
        link.append({"etichetta": "Repo", "titolo": o.get("titolo"), "dove": o.get("dove")})
    for x in _valore(p["L"].get("altri_link")) or []:
        if isinstance(x, dict):
            link.append(dict(x, strato="L"))
    pc = c["percentuale"]
    ch = p["S"].get("chiusura")
    rif = p["S"].get("chiusura_rifiutata")
    return {
        "id": p["id"],
        "vecchio_id": p.get("vecchio_id"),

        "codice": p.get("codice"),
        "codici_passati": list(p.get("codici_passati") or []),
        "nome": p["nome"],
        "nome_della_persona": p["nome_della_persona"],
        "padre": p.get("padre"),


        "stato_s": stato_s(p),
        "chiusura_detta": ch if isinstance(ch, dict) and ch.get("valore") else None,
        "chiusura_rifiutata": rif if isinstance(rif, dict) and rif.get("valore") else None,

        "priorita": priorita_di(p, rl),
        "tipo": _campo_L(p, "tipo", rl),
        "fase": _campo_L(p, "fase", rl),
        "modo": _campo_L(p, "modo", rl),
        "dove_si_arriva": dsa,
        "stato": c["stato"],
        "attese": {
            "prima": c["attese"]["prima"],
            "altre": c["attese"]["altre"],
            "hai_risposto": c["attese"]["hai_risposto"],
            "dai_progetti_dentro": c["attese"]["dai_progetti_dentro"],
            "proposte_aperte": c["attese"]["proposte_aperte"],
        },
        "adesso": _campo_L(p, "adesso", rl),

        "tocca_a_te": bool(c.get("tocca_a_te")),

        "tocca_a_te_da": c.get("tocca_a_te_da"),
        "tocca_a_te_task": c.get("tocca_a_te_task"),
        "percentuale": {
            k: pc.get(k)
            for k in (
                "valore",
                "chiave",
                "di_che_cosa",
                "come",
                "letto_il",
                "da_rileggere",
                "con_prova",
                "dichiarate",

                "in_corso",
                "prova_sparita",
                "solo_con_prova",
                "tappe",
                "analisi",

                "misto",
                "parti",


                "da_misurare",
                "figli_da_misurare",

                "figli_da_misurare_con_tappa",

                "tappa_del_padre",
                "misura_nel_numero",
                "pesi_figli",
                "verso_obiettivo_dalle_tappe",
            )
        },
        "misura": c["misura"],
        "ultima_cosa": c["ultima_cosa"],
        "sessioni": c["sessioni"],
        "sessioni_vive": c["sessioni_vive"],
        "sessioni_chiuse": c["sessioni_chiuse"],
        "ci_sono_passate": c["ci_sono_passate"],
        "agenti_di_servizio_passati": c["agenti_di_servizio_passati"],
        "pagine": [
            {"titolo": o.get("titolo"), "dove": o.get("dove"), "ultima": iso(_dt(o.get("ultima")))}
            for o in c["pagine"]
        ],
        "cartelle": [o.get("dove") for o in c["cartelle"]],


        "temi": [{k: o.get(k) for k in CAMPI_TEMA_A_VISTA} for o in c.get("temi") or []],
        "link": link,
        "chiusura_proposta": c["chiusura_proposta"],
        "figli": c["figli"],
        "da_rileggere": rl,
        "non_collegate": p["non_risolte"],
    }





def _date_dentro(v) -> list[dict]:
    out = []
    if isinstance(v, dict):
        if "iso" in v and "precisione" in v:
            out.append(v)
        for x in v.values():
            out += _date_dentro(x)
    elif isinstance(v, list):
        for x in v:
            out += _date_dentro(x)
    return out


def _date_crude(v, chiave: str | None = None) -> int:
    ""
    if isinstance(v, dict):
        return sum(_date_crude(x, k) for k, x in v.items())
    if isinstance(v, list):
        return sum(_date_crude(x, chiave) for x in v)
    if isinstance(v, str) and chiave in CAMPI_DATA:
        nota = istante(v)[1]
        return 0 if nota == {"precisione": "esatta", "fuso": "dato"} else 1
    return 0


def _date_nel_testo(v) -> int:
    if isinstance(v, dict):
        return sum(_date_nel_testo(x) for k, x in v.items() if k not in CAMPI_DATA)
    if isinstance(v, list):
        return sum(_date_nel_testo(x) for x in v)
    if isinstance(v, str):
        return len(RX_DATA.findall(v))
    return 0


def conti_freschezza(P: dict, R: dict, segnali: dict, ora: datetime, imp: dict) -> dict:
    progetti = R["progetti"]
    vis = {pid for pid, p in P.items() if not p["fuori_campione"] and not p["riservato"]}
    campi_vecchi = sum(len(progetti[x]["da_rileggere"]) for x in vis)
    risposte = sum(len(progetti[x]["attese"]["hai_risposto"]) for x in vis)
    sid_noti = {s["sid"] for s in segnali["sessioni"]}
    non_trovate = []
    for pid in vis:
        p = P[pid]
        for k in p["chiavi"]:
            if k.startswith("sessione:") and k.split(":", 1)[1] not in sid_noti:
                non_trovate.append({"progetto": p["id"], "sessione": k.split(":", 1)[1]})
        for nr in p["non_risolte"]:
            if str(nr).startswith("nome-sessione:"):
                non_trovate.append({"progetto": p["id"], "nome": nr.split(":", 1)[1]})
    legate = {s["sessione"] for c in progetti.values() for s in c["sessioni"]}
    forti = {s["sessione"] for c in progetti.values() for s in c["sessioni"] if s["forte"]}
    vive = [s for s in segnali["sessioni"] if s.get("viva") and not s.get("di_servizio")]
    vive_senza = [s.get("nome") or s["sid"][:8] for s in vive if s["sid"] not in legate]
    vive_deboli = [
        s.get("nome") or s["sid"][:8] for s in vive if s["sid"] in legate and s["sid"] not in forti
    ]
    fermi = [x for x in vis if progetti[x]["stato"]["chiave"] == "fermo"]
    non_so = [x for x in vis if progetti[x]["stato"]["chiave"] == "non_so"]
    chiusure = []
    for pid in vis:
        ch = progetti[pid]["chiusura_proposta"]
        if ch:
            dd = [_dt(s.get("quando")) for s in ch["segnali"] if s.get("quando")]
            dd = [d for d in dd if d]
            chiusure.append(
                {
                    "progetto": pid,
                    "dal": iso(min(dd)) if dd else None,
                    "giorni": (ora - min(dd)).days if dd else None,
                }
            )
    segnate = crude = nel_testo = 0
    for p in P.values():
        for strato in ("S", "L"):
            for v in p[strato].values():
                for d in _date_dentro(v):
                    if d.get("precisione") != "esatta" or d.get("fuso") != "dato":
                        segnate += 1
                crude += _date_crude(v)
                nel_testo += _date_nel_testo(v)
    tpg = segnali.get("task_per_giorno") or {}
    ultimi7 = {(ora - timedelta(days=i)).astimezone(_fuso()).strftime("%Y-%m-%d") for i in range(7)}



    senza_dove, riservati_senza = [], 0
    for pid, p in P.items():
        if stato_s(p).startswith("chiuso:") or CAMPO_CHE_FA_ENTRARE not in mancanti_di_base(p):
            continue
        if _riservato_su(P, pid):
            riservati_senza += 1
        elif pid in vis:
            senza_dove.append(p.get("codice") or pid)
    return {
        "letto_alle": iso(ora),
        "progetti": len(vis),
        "progetti_fuori_campione": sum(
            1 for p in P.values() if p["fuori_campione"] and not p["riservato"]
        ),
        "progetti_riservati": sum(1 for p in P.values() if p["riservato"]),
        "campi_L_piu_vecchi_della_fonte": campi_vecchi,
        "progetti_con_campi_da_rileggere": sum(1 for x in vis if progetti[x]["da_rileggere"]),
        "progetti_senza_descrizione": len(senza_dove),
        "progetti_senza_descrizione_elenco": sorted(senza_dove),
        "riservati_senza_descrizione": riservati_senza,
        "attese_con_risposta_della_persona": risposte,
        "attese_senza_progetto": len(R["attese_senza_progetto"]),
        "sessioni_delle_schede_non_trovate": len(non_trovate),
        "sessioni_delle_schede_non_trovate_elenco": non_trovate,
        "sessioni_vive_senza_progetto": len(vive_senza),
        "sessioni_vive_senza_progetto_elenco": vive_senza,
        "sessioni_vive_solo_deboli": len(vive_deboli),
        "sessioni_vive_solo_deboli_elenco": vive_deboli,
        "cose_nuove_da_collegare": sum(1 for x in R["da_collegare"] if not x["da_confermare"]),
        "cose_legate_solo_per_nome_da_confermare": sum(
            1 for x in R["da_collegare"] if x["da_confermare"]
        ),
        "progetti_senza_eventi_oltre_soglia": len(fermi),
        "progetti_con_stato_non_so": len(non_so),
        "soglia_fermo_giorni": imp["soglia_fermo_giorni"],
        "proposte_di_chiusura_in_attesa": len(chiusure),
        "proposte_di_chiusura_elenco": chiusure,
        "date_incomplete_segnate": segnate,
        "date_incomplete_non_segnate": crude,
        "date_scritte_nel_testo": nel_testo,
        "righe_del_registro_saltate": dict(SALTATE),
        "task_eventi_ultimi_7_giorni": sum(v for g, v in tpg.items() if g in ultimi7),
        "task_ultimo_evento": segnali.get("task_ultimo_evento"),
        "fonti_guaste": segnali.get("guasti", []),
    }





def _ctx(P: dict) -> dict:
    return {
        "chiavi": sorted({k for p in P.values() for k in p["chiavi"]}),


        "chiavi_riservate": sorted(
            {k for pid, p in P.items() if _riservato_su(P, pid) for k in p["chiavi"]}
        ),
        "ora": adesso(),
        "dato": cartella_dati(),
        "impostazioni": impostazioni(),
        "tetto": tetto,
    }



DETTI = {
    "nasce": "detto.nasce",
    "lega": "detto.lega",
}


def lotti_annullati(ev: list[dict]) -> set:
    ""




    lotto_di = {e.get("eid"): e.get("lotto") or e.get("eid") for e in ev if e.get("eid")}
    bersaglio: dict[str, set] = {}
    for e in ev:
        ad = e.get("annulla_di")
        if ad and ad in lotto_di:
            bersaglio.setdefault(e.get("lotto") or e.get("eid"), set()).add(lotto_di[ad])
    annullati: set = set()
    for lotto in reversed(list(bersaglio)):
        if lotto not in annullati:
            annullati |= bersaglio[lotto]
    return annullati | set(bersaglio)


def eventi_della_persona(ev: list[dict]) -> list[dict]:
    ""






    fuori = lotti_annullati(ev)
    out = []
    for e in ev:
        pid, c = e.get("id"), e.get("campi") or {}
        if not pid or e.get("da") != DA_PERSONA or not e.get("t"):
            continue
        if (e.get("lotto") or e.get("eid")) in fuori:
            continue
        cosa = None
        if e.get("tipo") in DETTI:
            cosa = DETTI[e["tipo"]]
        elif e.get("tipo") == "dice":
            ch, pa, ri = c.get("chiusura"), c.get("in_pausa"), c.get("chiusura_rifiutata")
            if isinstance(ch, dict) and not ch.get("valore"):
                cosa = "detto.riapri"
            elif isinstance(pa, dict) and pa.get("valore") is False:
                cosa = "detto.riprendi"
            elif isinstance(ri, dict) and ri.get("valore"):
                cosa = "detto.tieni"
            elif isinstance(c.get("dove_si_arriva"), dict):
                cosa = "detto.dove"
        if cosa:
            out.append(
                {
                    "quando": e["t"],
                    "cosa": _t(cosa),
                    "fonte": "registro dei progetti",
                    "tipo": "detto",
                    "chiavi": [f"progetto:{pid}"],
                }
            )
    return out


def leggi() -> tuple[dict, dict, dict, datetime, dict]:
    ev = eventi()
    P = proiezione(ev)
    ctx = _ctx(P)
    seg = raccogli(ctx)
    seg["eventi"].extend(eventi_della_persona(ev))
    seg["scartate"] = sorted(chiavi_scartate(ev))
    if SALTATE["righe_rotte"] or SALTATE["lotti_a_meta"]:
        seg["guasti"].append(
            {
                "fonte": "registro dei progetti",
                "errore": F(f"righe saltate {SALTATE}", f"rows skipped {SALTATE}"),
                "tocca": [],
            }
        )
    R = calcola(P, seg, ctx["ora"], ctx["impostazioni"])
    return P, seg, R, ctx["ora"], ctx["impostazioni"]


def _visibile(p: dict) -> bool:
    return not p["fuori_campione"] and not p["riservato"]


def _con_forse(t: dict, R: dict, P: dict | None = None) -> dict:
    ""




    P = P or {}
    out = []
    for a in R["attese_senza_progetto"]:
        ids = [q["id"] for q in a["progetti_possibili"]]
        if t["id"] not in ids:
            continue
        if P and len({_radice_di(P, x) for x in ids if x in P}) > 1:
            continue
        out.append({"che_cosa": a["che_cosa"], "dal": a["dal"], "fonte": a["fonte"]})
    t["attese"]["forse_tue"] = out
    return t


def cmd_elenco() -> dict:
    P, seg, R, ora, imp = leggi()
    progetti = [
        _con_forse(testata(P[pid], R["progetti"][pid], P), R, P) for pid in P if _visibile(P[pid])
    ]
    progetti.sort(key=lambda t: (t["padre"] is not None, _ordine_vecchio(t.get("vecchio_id"))))
    return {
        "letto_alle": iso(ora),
        "registro": _file(),
        "moduli": seg.get("moduli", []),
        "fonti_lette": seg.get("letti", []),
        "guasti": seg.get("guasti", []),
        "conti": conti_freschezza(P, R, seg, ora, imp),
        "progetti": progetti,
        "attese_senza_progetto": R["attese_senza_progetto"],
        "proposte_senza_progetto": R["proposte_senza_progetto"],
        "da_collegare": R["da_collegare"],
        "scartate": R.get("scartate", []),
        "chiusure_proposte": [
            {
                "id": pid,
                "nome": P[pid]["nome"],
                "stato_s": stato_s(P[pid]),
                **R["progetti"][pid]["chiusura_proposta"],
            }
            for pid in P
            if R["progetti"][pid]["chiusura_proposta"] and _visibile(P[pid])
        ],
    }


def _ordine_vecchio(v):
    return [int(x) if x.isdigit() else 0 for x in str(v or "0").split(".")]


def codice_normale(v) -> str | None:
    ""

    m = _RX_CODICE_LARGO.match(str(v or "").strip().upper())
    if not m:
        return None
    numeri = [str(int(x)) for x in m.group(2).split(".")]
    c = f"{m.group(1)}-{'.'.join(numeri)}"
    return c if RX_CODICE.match(c) else None


def _trova(P: dict, chiave: str) -> str:
    if chiave in P:
        return chiave
    for pid, p in P.items():
        if str(p.get("vecchio_id")) == chiave:
            return pid


    cod = codice_normale(chiave) or ""
    if RX_CODICE.match(cod):
        for pid, p in P.items():
            if p.get("codice") == cod:
                return pid
        for pid, p in P.items():
            if cod in (p.get("codici_passati") or []):
                return pid

    dati = (
        {"righe_saltate": dict(SALTATE)}
        if SALTATE["righe_rotte"] or SALTATE["lotti_a_meta"]
        else {}
    )
    raise Errore(
        F(f"progetto non trovato «{chiave}»", f"project not found “{chiave}”"),
        codice="non_trovato",
        **dati,
    )





def _codici_dati(P: dict) -> dict[str, str]:
    ""
    out: dict[str, str] = {}
    for pid, p in P.items():
        for c in [*(p.get("codici_passati") or []), p.get("codice")]:
            if isinstance(c, str) and c:
                out.setdefault(c, pid)
    return out


def _piega_lettere(s) -> str:
    ""
    t = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[A-Z]+", t.upper()))


def prefisso_nuovo(nome_area: str, presi: set) -> str:
    ""


    parole = _piega_lettere(nome_area).split()
    if not parole:
        return PREFISSO_SENZA_AREA
    tutte = "".join(parole)
    prove = []
    if len(parole) >= 3:
        prove.append("".join(w[0] for w in parole[:3]))
    prove.append((tutte + "XXX")[:3])
    consonanti = [c for c in tutte[1:] if c not in "AEIOU"]
    for i in range(len(consonanti)):
        for j in range(i + 1, len(consonanti)):
            prove.append(tutte[0] + consonanti[i] + consonanti[j])
    for p in prove:
        if p not in presi:
            return p
    return PREFISSO_SENZA_AREA


def _tavola_prefissi(mods: list) -> dict | None:
    ""

    for m in mods:
        fai = getattr(m, "prefissi_area", None)
        if callable(fai):
            try:
                t = fai()
            except Exception:  # noqa: BLE001
                continue
            if isinstance(t, dict) and isinstance(t.get("aree"), dict):
                return t
    return None


def _area_della_radice(p: dict, t: dict | None, mods: list) -> str | None:
    ""

    detta = _valore((p.get("S") or {}).get("area"))
    if isinstance(detta, str) and detta.strip():
        for m in mods:
            fai = getattr(m, "area_detta", None)
            if callable(fai):
                try:
                    a = fai(detta)
                except Exception:  # noqa: BLE001
                    a = None
                if isinstance(a, dict) and a.get("nome"):
                    return str(a["nome"])
        return detta.strip()
    if t is not None:
        for m in mods:
            fai = getattr(m, "area", None)
            if callable(fai):
                try:
                    a = fai(t)
                except Exception:  # noqa: BLE001
                    a = None
                if isinstance(a, dict) and a.get("nome"):
                    return str(a["nome"])
    return None


def _prefissi_delle_radici(P: dict, R: dict | None, mods: list) -> tuple[dict, dict, list]:
    ""
    tavola = _tavola_prefissi(mods)
    if tavola is None:
        return {pid: PREFISSO_SENZA_TAVOLA for pid in P}, {pid: None for pid in P}, []
    aree_note = {str(k).casefold(): v for k, v in tavola["aree"].items()}
    senza = tavola.get("senza_area") or PREFISSO_SENZA_AREA
    presi = set(aree_note.values()) | {senza}
    nuove: dict[str, str] = {}
    prefissi, aree = {}, {}
    for pid, p in P.items():
        if p.get("padre") in P:
            continue
        t = None
        if R is not None and pid in R.get("progetti", {}):
            try:
                t = testata(p, R["progetti"][pid], P)
            except Exception:  # noqa: BLE001
                t = None
        a = _area_della_radice(p, t, mods)
        aree[pid] = a
        if not a:
            prefissi[pid] = senza
            continue
        k = a.casefold()
        if k in aree_note:
            prefissi[pid] = aree_note[k]
        else:
            if k not in nuove:
                nuove[k] = prefisso_nuovo(a, presi)
                presi.add(nuove[k])
            prefissi[pid] = nuove[k]
    return prefissi, aree, sorted(nuove.items())


def piano_codici(P: dict, prefissi: dict) -> list[tuple[str, str]]:
    ""



    dati = _codici_dati(P)
    codice = {pid: p.get("codice") for pid, p in P.items()}

    def ordine(pid):
        p = P[pid]
        return (_ordine_vecchio(p.get("vecchio_id")), p.get("nato_il") or "", pid)

    def massimo(base: str) -> int:
        n = 0
        rx = re.compile(re.escape(base) + r"(\d+)$")
        for c in dati:
            m = rx.match(c)
            if m:
                n = max(n, int(m.group(1)))
        return n

    out: list[tuple[str, str]] = []
    figli: dict[str | None, list] = {}
    for pid, p in P.items():
        figli.setdefault(p.get("padre") if p.get("padre") in P else None, []).append(pid)
    radici = sorted(figli.get(None, []), key=ordine)
    for pid in radici:
        if codice[pid]:
            continue
        pre = prefissi.get(pid) or PREFISSO_SENZA_AREA
        c = f"{pre}-{massimo(pre + '-') + 1}"
        codice[pid] = c
        dati[c] = pid
        out.append((pid, c))
    coda = list(radici)
    visti = set()
    while coda:
        pid = coda.pop(0)
        if pid in visti:
            continue
        visti.add(pid)
        dentro = sorted(figli.get(pid, []), key=ordine)
        coda.extend(dentro)
        base = codice.get(pid)
        if not base or base.count(".") >= 2:
            continue
        for f in dentro:
            if codice[f]:
                continue
            c = f"{base}.{massimo(base + '.') + 1}"
            codice[f] = c
            dati[c] = f
            out.append((f, c))
    return out


def cmd_codici(assegna: bool, a_secco: bool, da: str = DA_MOTORE) -> dict:
    ""



    mods, _guasti = _moduli()
    P, seg, R, ora, imp = leggi()
    prefissi, aree, nuove = _prefissi_delle_radici(P, R, mods)
    piano = piano_codici(P, prefissi)
    if assegna and not a_secco:

        def controlla():
            nonlocal piano
            Pn = proiezione(eventi())
            piano = piano_codici(Pn, {**{pid: PREFISSO_SENZA_AREA for pid in Pn}, **prefissi})

        with _lucchetto():
            controlla()
            data = _ora_registro()
            righe = [
                evento(
                    "dice",
                    pid,
                    {
                        "codice": {
                            "valore": c,
                            "fonte": F("giro dei codici", "code assignment run"),
                            "data": data,
                        }
                    },
                    da,
                )
                for pid, c in piano
            ]
            if righe:
                _accoda([righe])
        P = proiezione(eventi())
    dopo = {pid: P[pid].get("codice") for pid in P}
    if not assegna or a_secco:
        for pid, c in piano:
            dopo[pid] = c
    tutti = [c for c in dopo.values() if c]
    radici = sorted(
        (pid for pid, p in P.items() if p.get("padre") not in P),
        key=lambda pid: (prefissi.get(pid) or "", _ordine_vecchio(P[pid].get("vecchio_id"))),
    )

    def discendenti(pid):
        n, coda = 0, [pid]
        while coda:
            x = coda.pop()
            fs = [q for q, p in P.items() if p.get("padre") == x]
            n += len(fs)
            coda.extend(fs)
        return n

    gia = {pid for pid, p in P.items() if p.get("codice")}
    return {
        "a_secco": not assegna or a_secco,
        "scritti": 0 if (not assegna or a_secco) else len(piano),
        "progetti": len(P),
        "con_codice": len(tutti),
        "unici": len(set(tutti)) == len(tutti),
        "nella_forma": sum(1 for c in tutti if RX_CODICE.match(c)),
        "nuovi": len(piano),
        "senza_codice": sorted(pid for pid in P if not dopo.get(pid)),
        "aree_nuove": [{"area": a, "prefisso": x} for a, x in nuove],
        "radici": [
            {
                "codice": dopo.get(pid),
                "nuovo": pid not in gia,
                "id": pid,
                "nome": None if _riservato_su(P, pid) else P[pid]["nome"],
                "riservato": _riservato_su(P, pid),
                "area": aree.get(pid),
                "prefisso": prefissi.get(pid),
                "dentro": discendenti(pid),
            }
            for pid in radici
        ],
    }


def cmd_scheda(chiave: str) -> dict:
    P, seg, R, ora, imp = leggi()
    pid = _trova(P, chiave)
    p, c = P[pid], R["progetti"][pid]
    if p["riservato"]:
        return {"id": pid, "riservato": True, "stato": c["stato"], "letto_alle": iso(ora)}
    t = _con_forse(testata(p, c, P), R, P)
    t["S"] = p["S"]
    t["L"] = {
        k: dict(v, da_rileggere=k in c["da_rileggere"]) if isinstance(v, dict) else v
        for k, v in p["L"].items()
    }
    t["chiavi"] = p["chiavi"]
    t["chiavi_della_persona"] = sorted(p["forti"])
    t["attese_aperte"] = c["attese"]["aperte"]
    t["eventi"] = c["eventi"]
    t["conti_cruscotti"] = c["conti"]
    t["provenienza"] = p.get("provenienza")
    t["fuori_campione"] = p["fuori_campione"]
    t["letto_alle"] = iso(ora)
    return t


def _semina(ctx: dict) -> dict:
    mods, guasti = _moduli()
    for m in mods:
        if hasattr(m, "semina"):
            return m.semina(ctx)
    raise Errore(
        F("nessun modulo delle fonti sa fare la semina", "no source module can do the seeding")
        + (F(f" (guasti {guasti})", f" (faults {guasti})") if guasti else "")
    )


def cmd_seme(a_secco: bool) -> dict:
    ""

    if not a_secco and _gia_nati():
        raise Errore(
            F(
                "nel registro ci sono già progetti, la semina non si rifà",
                "the register already has projects, the seeding is not done again",
            )
        )
    P = proiezione(eventi())
    ctx = _ctx(P)
    seme = _semina(ctx)
    lotti = [
        [
            evento(
                "semina",
                None,
                {"origini": seme.get("origini", []), "quanti": len(seme.get("progetti", []))},
            )
        ]
    ]
    nuovi: dict[str, str] = {
        str(s["vecchio_id"]): uuid.uuid4().hex[:10] for s in seme.get("progetti", [])
    }
    for s in seme.get("progetti", []):
        pid = nuovi[str(s["vecchio_id"])]
        padre = (
            nuovi.get(str(s.get("padre_vecchio_id")))
            if s.get("padre_vecchio_id") is not None
            else None
        )
        prov = s.get("provenienza")
        righe = [
            evento(
                "nasce",
                pid,
                {
                    "nome": s.get("nome"),
                    "nome_della_persona": bool(s.get("nome_della_persona")),
                    "vecchio_id": str(s["vecchio_id"]),
                    "padre": padre,
                    "provenienza": prov,
                    "fuori_campione": bool(s.get("fuori_campione")),
                    "riservato": bool(s.get("riservato")),
                },
            )
        ]
        if s.get("S"):
            righe.append(
                evento("dice", pid, {k: dict(v, provenienza=prov) for k, v in s["S"].items()})
            )
        if s.get("L"):
            righe.append(
                evento("legge", pid, {k: dict(v, provenienza=prov) for k, v in s["L"].items()})
            )
        if s.get("chiavi") or s.get("non_risolte"):
            righe.append(
                evento(
                    "lega",
                    pid,
                    {
                        "chiavi": s.get("chiavi", []),
                        "forti": [],
                        "non_risolte": s.get("non_risolte", []),
                        "provenienza": prov,
                    },
                )
            )
        lotti.append(righe)
    progetti = seme.get("progetti", [])
    riassunto = {
        "a_secco": a_secco,
        "progetti": len(progetti),
        "nel_campione": sum(1 for s in progetti if not s.get("fuori_campione")),
        "fuori_campione": sum(
            1 for s in progetti if s.get("fuori_campione") and not s.get("riservato")
        ),
        "riservati": sum(1 for s in progetti if s.get("riservato")),
        "lotti": len(lotti),
        "righe": sum(len(x) for x in lotti),
        "origini": seme.get("origini", []),
        "chiavi": sum(len(s.get("chiavi", [])) for s in progetti),
        "non_risolte": sum(len(s.get("non_risolte", [])) for s in progetti),
        "per_progetto": [
            {
                "vecchio_id": s["vecchio_id"],
                "nome": None if s.get("riservato") else s.get("nome"),
                "padre": s.get("padre_vecchio_id"),
                "fuori_campione": bool(s.get("fuori_campione")),
                "S": sorted(s.get("S", {})),
                "L": sorted(s.get("L", {})),
                "chiavi": len(s.get("chiavi", [])),
                "non_risolte": len(s.get("non_risolte", [])),
            }
            for s in progetti
        ],
    }
    if not a_secco:

        def controlla():
            if _gia_nati():
                raise Errore(
                    F(
                        "nel registro ci sono già progetti, la semina non si rifà",
                        "the register already has projects, the seeding is not done again",
                    )
                )

        _scrivi_lotti(lotti, controlla)
        riassunto["scritto_in"] = _file()
    return riassunto


def cmd_scopri() -> dict:
    P, seg, R, ora, imp = leggi()
    return {
        "letto_alle": iso(ora),
        "da_collegare": R["da_collegare"],
        "attese_senza_progetto": R["attese_senza_progetto"],
        "chiusure_proposte": [
            {
                "id": pid,
                "vecchio_id": P[pid].get("vecchio_id"),
                "nome": P[pid]["nome"],
                **R["progetti"][pid]["chiusura_proposta"],
            }
            for pid in P
            if R["progetti"][pid]["chiusura_proposta"] and _visibile(P[pid])
        ],
        "sessioni_vive_senza_progetto": conti_freschezza(P, R, seg, ora, imp)[
            "sessioni_vive_senza_progetto_elenco"
        ],
    }


def cmd_controllo() -> dict:
    P, seg, R, ora, imp = leggi()
    conti = conti_freschezza(P, R, seg, ora, imp)
    _scrivi(
        [
            evento(
                "controllo",
                None,
                {
                    "conti": {
                        k: v
                        for k, v in conti.items()
                        if not k.endswith("_elenco") and k != "fonti_guaste"
                    }
                },
            )
        ]
    )
    return conti


def cmd_rileggi() -> dict:
    ""







    P, seg, R, ora, imp = leggi()
    coda = []
    for pid, p in P.items():
        if not _visibile(p):
            continue
        c = R["progetti"][pid]
        aperto = not _riservato_su(P, pid) and not stato_s(p).startswith("chiuso:")
        mancanti = mancanti_di_base(p) if aperto else []
        if not c["da_rileggere"] and CAMPO_CHE_FA_ENTRARE not in mancanti:
            continue
        letti = [
            _dt(p["L"][k].get("letto_il"))
            for k in c["da_rileggere"]
            if isinstance(p["L"].get(k), dict)
        ]
        letti = [x for x in letti if x]
        dal = min(letti) if letti else None
        nuove = [e for e in c["eventi"] if dal is None or (_dt(e.get("quando")) or ora) > dal]

        tutti_i_passi = [
            {"quando": x.get("t"), "testo": x.get("testo"), "_d": _dt(x.get("t")) or ora}
            for x in reversed(p.get("passi") or [])
            if x.get("testo")
        ]
        passi_dopo = [
            {"quando": x["quando"], "testo": x["testo"]}
            for x in tutti_i_passi
            if dal is None or x["_d"] > dal
        ][:PASSI_IN_CODA]
        voce = {
            "id": pid,
            "vecchio_id": p.get("vecchio_id"),
            "nome": p["nome"],
            "campi": c["da_rileggere"],
            "mancanti": mancanti,
            "passi": passi_dopo,
            "letto_il_piu_vecchio": iso(dal),
            "fonti_nuove": nuove[:20],
            "pagine": [o.get("dove") for o in c["pagine"]],
            "cartelle": [o.get("dove") for o in c["cartelle"]],
            "sessioni": [s["sessione"] for s in c["sessioni"] if s["forte"]],
            "sessioni_da_confermare": [s["sessione"] for s in c["sessioni"] if not s["forte"]],
            "cartelle_vicine_da_confermare": c["vicine"][:40],
        }
        if CAMPO_CHE_FA_ENTRARE in mancanti:



            voce["fonti_prima_lettura"] = c["eventi"][:20]
            voce["passi_prima_lettura"] = [
                {"quando": x["quando"], "testo": x["testo"]} for x in tutti_i_passi
            ][:PASSI_IN_CODA]
        coda.append(voce)

    coda.sort(key=lambda x: (CAMPO_CHE_FA_ENTRARE not in x["mancanti"], -len(x["campi"])))





    prima = []
    for pid, p in P.items():
        if _riservato_su(P, pid) or stato_s(p).startswith("chiuso:"):
            continue
        if any(isinstance(v, dict) and v.get("letto_il") for v in p["L"].values()):
            continue
        c = R["progetti"][pid]
        prima.append(
            {
                "id": pid,
                "vecchio_id": p.get("vecchio_id"),
                "nome": p["nome"],
                "fuori_campione": p["fuori_campione"],
                "campi": list(CAMPI_PRIMA_LETTURA),
                "fonti": c["eventi"][:20],
                "pagine": [o.get("dove") for o in c["pagine"]],
                "cartelle": [o.get("dove") for o in c["cartelle"]],
                "sessioni": [s["sessione"] for s in c["sessioni"] if s["forte"]],
                "sessioni_da_confermare": [s["sessione"] for s in c["sessioni"] if not s["forte"]],
            }
        )
    prima.sort(key=lambda x: (x["fuori_campione"], _ordine_vecchio(x.get("vecchio_id"))))
    return {
        "letto_alle": iso(ora),
        "progetti": len(coda),
        "coda": coda,
        "prima_lettura": prima,
    }





def _valore_json(v: str):
    try:
        return json.loads(v)
    except ValueError:
        return v



CAMPI_ID = ("padre",)


def _valore_id(v: str):
    ""



    t = str(v if v is not None else "").strip()
    if t in ("", "null"):
        return None
    try:
        x = json.loads(t)
    except ValueError:
        return t
    return x if isinstance(x, str) else t


def _date_complete(v, futuro: bool = False, rif: datetime | None = None):
    ""

    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if k in ("data", "quando", "dal") and isinstance(x, str):
                out[k] = data_registro(x, rif, futuro=futuro or v.get("tipo") == "scadenza")
            else:
                out[k] = _date_complete(x, futuro, rif)
        return out
    if isinstance(v, list):
        return [_date_complete(x, futuro, rif) for x in v]
    return v


def _controlla_tappe(v) -> None:
    if not isinstance(v, list):
        raise Errore(F("le tappe sono una lista", "the stages must be a list"))
    for t in v:
        if not isinstance(t, dict) or not t.get("nome"):
            raise Errore(F("ogni tappa ha almeno un nome", "every stage needs a name"))
        pv = t.get("prova")
        if isinstance(pv, dict) and pv.get("tipo") not in TIPI_PROVA:
            raise Errore(
                F(
                    f"tipo di prova sconosciuto «{pv.get('tipo')}», si usa uno di {', '.join(TIPI_PROVA)}",
                    f"unknown kind of proof “{pv.get('tipo')}”, use one of {', '.join(TIPI_PROVA)}",
                )
            )


def _registro_con(pid_chiave: str) -> tuple[dict, str]:
    P = proiezione(eventi())
    return P, _trova(P, pid_chiave)


def _tipi_di_riga(e: dict) -> set:
    ""

    t, c = e.get("tipo"), e.get("campi") or {}
    out: set = set()
    if t == "nasce":
        out.add("nasce")
    elif t == "dice":
        for k, v in c.items():
            out.add(f"dice:{k}")
            val = v.get("valore") if isinstance(v, dict) else None
            if k == "chiusura":
                out.add("chiudi" if val else "riapri")
            elif k == "in_pausa":
                out.add("pausa" if val else "riprendi")
    elif t in ("lega", "slega", "ritira"):
        out |= {f"legame:{k}" for k in c.get("chiavi") or []}
    elif t in ("scarta", "ripesca"):
        out |= {f"{t}:{k}" for k in c.get("chiavi") or []}
    return out


def _controlla_annulla(ev: list[dict], eid: str, pid, atteso: set) -> None:
    ""



    riga = next((e for e in ev if e.get("eid") == eid), None)
    if riga is None:
        raise Errore(
            F(
                "la riga da annullare non c'è nel registro",
                "the row to undo is not in the register",
            ),
            codice="annulla_non_valido",
        )
    lotto = riga.get("lotto") or eid
    tipi: set = set()
    for e in ev:
        if (e.get("lotto") or e.get("eid")) == lotto and e.get("id") == pid:
            tipi |= _tipi_di_riga(e)
    if not tipi & atteso:
        raise Errore(
            F(
                "questo gesto non annulla quella riga (un altro progetto o un altro gesto)",
                "this gesture does not undo that row (another project or another gesture)",
            ),
            codice="annulla_non_valido",
        )


def _gesto(
    fatto: str,
    fai,
    chiave: str | None = None,
    gesto: str | None = None,
    via=None,
    annulla_di: str | None = None,
    atteso=frozenset(),
):
    ""





    with _lucchetto():
        ev = eventi()
        P = proiezione(ev)
        if gesto:
            prima = [e for e in ev if e.get("gesto") == gesto]
            if prima:
                nato = next((e.get("id") for e in prima if e.get("tipo") == "nasce"), None)
                pid = nato or (_trova(P, chiave) if chiave else None)
                return _con_stato(
                    {
                        "ok": True,
                        "id": pid,
                        "fatto": fatto,
                        "cambiato": False,
                        "gia_fatto": True,
                        "annulla": None,
                    },
                    P,
                )
        righe, risposta = fai(P, ev)
        if annulla_di:

            _controlla_annulla(ev, annulla_di, risposta.get("id"), set(atteso))
        for r in righe:
            if via:
                r["via"] = via
            if gesto:
                r["gesto"] = gesto
            if annulla_di:

                r["annulla_di"] = annulla_di
        if righe:
            _accoda([righe])
        out = {"ok": True, "fatto": fatto, "cambiato": bool(righe), "annulla": None}
        out.update(risposta)
        if not righe:
            out["annulla"] = None
        elif out.get("annulla"):

            out["annulla"] = [*out["annulla"], "--annulla-di", righe[0]["eid"]]
        return _con_stato(out, proiezione(ev + righe) if righe else P)


def _con_stato(out: dict, P: dict) -> dict:
    p = P.get(out.get("id")) if out.get("id") else None
    if p is not None:
        out["stato_s"] = stato_s(p)
        out["stato"] = stato_detto(p)
    return out


def _controlla_era(P: dict, pid: str, era: str | None) -> None:
    ""
    if era is not None and stato_s(P[pid]) != era:
        raise Errore(
            F("il progetto è cambiato intanto", "the project changed in the meantime"),
            codice="cambiato_intanto",
            stato_s=stato_s(P[pid]),
        )


def _chiave_ammessa(k: str) -> None:
    if ":" not in k:
        raise Errore(
            F(
                "una chiave si scrive tipo e valore, come «sessione:<id>»",
                "a key is written as type and value, like “sessione:<id>”",
            ),
            codice="chiave_non_valida",
        )
    if k.split(":", 1)[0] not in CHIAVI_AMMESSE:
        raise Errore(
            F(
                f"una chiave «{k.split(':', 1)[0]}» non si lega con un gesto, si usano {', '.join(CHIAVI_AMMESSE)}",
                f"a key “{k.split(':', 1)[0]}” is not linked with a gesture, use {', '.join(CHIAVI_AMMESSE)}",
            ),
            codice="chiave_non_ammessa",
        )


def _senza_id_interno(xs: list[dict]) -> list[dict]:
    return [{k: v for k, v in x.items() if k != "_id"} for x in xs]


def _ora_registro() -> dict:
    return data_registro(iso(adesso()))


def cmd_nasce(
    nome: str,
    padre: str | None,
    candidati: list[str],
    da: str,
    *,
    area: str | None = None,
    dove: str | None = None,
    provenienza: str | None = None,
    sposta: bool = False,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
    fonti: list[str] | tuple = (),
) -> dict:
    ""







    nome = (nome or "").strip()
    if not nome:
        raise Errore(
            F("un progetto nasce con un nome", "a project is created with a name"),
            codice="nome_vuoto",
        )
    for k in candidati:
        _chiave_ammessa(k)
    fonte = VIA_APP if via == VIA_APP else F("riga di comando", "command line")
    dove = str(dove).strip() if dove is not None and str(dove).strip() else None
    fonti = [str(f) for f in fonti or () if str(f).strip()]
    dove_letto = bool(dove) and not dove_detto_ammesso(da, " ".join(fonti), via=via)
    if dove_letto and not fonti:
        sessione = sessione_che_scrive()
        if not sessione:
            raise Errore(
                F(
                    "un «dove si arriva» che non viene dalla persona è una lettura: scrivi da dove viene, con --fonti",
                    "a “where it gets to” that doesn't come from the person is a reading: say where it comes from, "
                    "with --fonti",
                ),
                codice="dove_senza_fonti",
            )
        fonti = [sessione]

    def fai(P, ev):
        pp = _trova(P, padre) if padre else None
        if pp and via == VIA_APP:
            if _riservato_su(P, pp):
                raise Errore(
                    F(
                        "dentro un progetto riservato non nasce niente dall'app",
                        "nothing is created from the app inside a private project",
                    ),
                    codice="riservato",
                )
            if stato_s(P[pp]).startswith("chiuso:"):
                raise Errore(
                    F("il programma è chiuso", "the programme is closed"), codice="padre_chiuso"
                )
        pid = uuid.uuid4().hex[:10]
        righe = [
            evento(
                "nasce",
                pid,
                {
                    "nome": nome,

                    "nome_della_persona": not scritto_da_agente(da),
                    "padre": pp,
                    "provenienza": provenienza or fonte,
                },
                da,
            )
        ]
        spostate = []
        origini: dict[str, list] = {}
        for k in candidati:
            if not k.startswith("sessione:"):
                continue
            altrove = forte_su(P, k, fuori_da=pp)
            if altrove and not sposta:
                raise Errore(
                    F(
                        "la sessione lavora già per un altro progetto",
                        "the session is already working on another project",
                    ),
                    codice="forte_altrove",
                    chiave=k,
                    forte_su=_senza_id_interno(altrove),
                )
            for x in altrove:
                righe.append(evento("slega", x["_id"], {"chiavi": [k]}, da))
                spostate.append({"chiave": k, "da": x["id"]})
                origini.setdefault(x["_id"], []).append(k)
        if candidati:
            righe.append(evento("lega", pid, {"chiavi": candidati, "forti": candidati}, da))
        if dove_letto:
            righe.append(
                evento(
                    "legge",
                    pid,
                    {
                        "dove_si_arriva": {
                            "valore": dove,
                            "letto_il": iso(adesso()),
                            "fonti": fonti,
                            "provenienza": "lettura",
                        }
                    },
                    da,
                )
            )
        for campo, valore in (("area", area), ("dove_si_arriva", None if dove_letto else dove)):
            if valore and str(valore).strip():
                righe.append(
                    evento(
                        "dice",
                        pid,
                        {
                            campo: {
                                "valore": str(valore).strip(),
                                "fonte": fonte,
                                "data": _ora_registro(),
                            }
                        },
                        da,
                    )
                )
        annulla = [
            "chiudi",
            pid,
            "annullato",
            "--prova",
            _t("annulla.nato_prova"),
            "--residuo",
            _t("annulla.niente"),
            "--era",
            "aperto",
        ]
        if origini:


            prima_origine = next(iter(origini))
            annulla += ["--riporta-in", prima_origine]
            for k in dict.fromkeys(k for ks in origini.values() for k in ks):
                annulla += ["--sposta-chiave", k]
        risposta = {
            "id": pid,
            "nome": nome,
            "padre": pp,
            "chiavi": candidati,
            "spostate": spostate,
            "annulla": annulla,
            "manca_dove": not dove,
        }
        return righe, risposta

    out = _gesto("nasce", fai, None, gesto, via, annulla_di, frozenset())


    if isinstance(out, dict) and not out.get("gia_fatto"):
        out["codice_progetto"] = _codice_alla_nascita(out.get("id"))
    return out


def _codice_alla_nascita(pid: str | None) -> str | None:
    ""


    if not pid:
        return None
    try:
        cmd_codici(True, False, DA_MOTORE)
        return (proiezione(eventi()).get(pid) or {}).get("codice")

    except (Exception, SystemExit) as e:  # noqa: BLE001
        print(
            F(
                f"codice alla nascita rimandato al giro dei codici: {e!r}",
                f"assigning the code at creation was deferred to the code assignment run: {e!r}",
            ),
            file=sys.stderr,
        )
        return None


def _prima_di(p: dict, campo: str):
    ""
    if campo == "nome":
        return p["nome"]
    if campo in ("padre", "riservato", "fuori_campione"):
        return p.get(campo)
    return _valore(p["S"].get(campo))


def cmd_dice(
    chiave: str,
    campo: str,
    valore: str,
    fonte: str,
    data: str | None,
    da: str,
    *,
    aggiungi: bool = False,
    togli: bool = False,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
    dall_app: bool = False,
) -> dict:
    ""


    if campo in ("chiusura", "in_pausa"):
        raise Errore(
            F(
                "la chiusura e la pausa si scrivono coi loro verbi",
                "closure and pause are written with their own verbs",
            ),
            codice="campo_non_ammesso",
        )
    if via == VIA_APP and campo not in CAMPI_APP:
        raise Errore(
            F(
                f"il campo «{campo}» non si scrive dall'app",
                f"the field “{campo}” is not written from the app",
            ),
            codice="campo_non_ammesso",
        )
    if aggiungi and togli:
        raise Errore(
            F("o si aggiunge o si toglie", "either add or remove, not both"),
            codice="valore_non_valido",
        )
    if (aggiungi or togli) and campo not in CAMPI_LISTA:
        raise Errore(
            F(
                f"si aggiunge o si toglie solo in {', '.join(CAMPI_LISTA)}",
                f"adding or removing works only in {', '.join(CAMPI_LISTA)}",
            ),
            codice="campo_non_ammesso",
        )
    if via == VIA_APP and campo in CAMPI_LISTA and not (aggiungi or togli):
        raise Errore(
            F(
                "dall'app decisioni e scadenze si scrivono una voce alla volta",
                "from the app decisions and deadlines are written one item at a time",
            ),
            codice="campo_non_ammesso",
        )
    if campo == "priorita" and not priorita_detta_ammessa(da, fonte, dall_app):



        raise Errore(
            F(
                "la priorità detta la scrive la persona dall'app, o con la sua frase fra «» e la data nella fonte; "
                "un agente la propone con «leggi»",
                "the stated priority is written by the person from the app, or with their sentence between «» and the date in the source; "
                "an agent proposes it with “leggi”",
            ),
            codice="priorita_solo_della_persona",
        )
    if campo == "dove_si_arriva" and not dove_detto_ammesso(da, fonte, dall_app, via):



        raise Errore(
            F(
                "dove si arriva nello strato della persona lo scrive la persona dall'app, o con la sua frase fra «» e la "
                "data nella fonte; un agente lo legge con «leggi», con le fonti",
                "in the person's layer, “where it gets to” is written by the person, from the app or with their "
                "sentence between «» and the date in the source; an agent writes the read version with “leggi”, citing its sources",
            ),
            codice="dove_solo_della_persona",
        )

    if campo == "priorita":
        v = _valore_priorita(valore)
    elif campo in CAMPI_ID:
        v = _valore_id(valore)
    else:
        v = _date_complete(_valore_json(valore))
    if campo == "nome" and v is not None:

        if not isinstance(v, str) or not v.strip():
            raise Errore(F("un progetto ha un nome", "a project needs a name"), codice="nome_vuoto")
        v = v.strip()
    if campo in ("riservato", "fuori_campione") and not isinstance(v, bool):
        raise Errore(
            F(f"«{campo}» vale true o false", f"“{campo}” must be true or false"),
            codice="valore_non_valido",
        )
    if campo == "chiusura_rifiutata" and v is not None and not isinstance(v, bool):
        raise Errore(
            F("«chiusura_rifiutata» vale true o null", "“chiusura_rifiutata” must be true or null"),
            codice="valore_non_valido",
        )
    if campo == "codice":


        if not isinstance(v, str) or not RX_CODICE.match(v.strip().upper()):

            esempio = "ABC-7"
            raise Errore(
                F(
                    f"un codice ha tre lettere, un trattino e un numero senza zeri davanti ({esempio}, {SIGLA_APP}-1.6)",
                    f"a code has three letters, a hyphen and a number without leading zeros ({esempio}, {SIGLA_APP}-1.6)",
                ),
                codice="valore_non_valido",
            )
        v = v.strip().upper()

    def fai(P, ev):
        pid = _trova(P, chiave)
        p = P[pid]
        nuovo = v
        if campo == "codice":
            chi_lo_ha = _codici_dati(P).get(nuovo)
            if chi_lo_ha and chi_lo_ha != pid:
                raise Errore(
                    F(
                        "il codice è già di un altro progetto",
                        "the code already belongs to another project",
                    ),
                    codice="valore_non_valido",
                )
        if campo == "padre":
            if v in (None, ""):
                nuovo = None
            else:
                nuovo = _trova(P, str(v))
                if nuovo == pid or pid in _antenati(P, nuovo):
                    raise Errore(
                        F(
                            "un progetto non va dentro se stesso o un suo figlio",
                            "a project does not go inside itself or one of its children",
                        ),
                        codice="padre_ciclo",
                    )
                if via == VIA_APP and _riservato_su(P, nuovo) and not _riservato_su(P, pid):
                    raise Errore(
                        F(
                            "un progetto riservato non si sceglie dall'app",
                            "a private project is not chosen from the app",
                        ),
                        codice="riservato",
                    )
                if via == VIA_APP and stato_s(P[nuovo]).startswith("chiuso:"):
                    raise Errore(
                        F("il programma è chiuso", "the programme is closed"), codice="padre_chiuso"
                    )
        prima = _prima_di(p, campo)
        if aggiungi or togli:
            lista = list(prima) if isinstance(prima, list) else []
            if aggiungi:
                if nuovo in lista:
                    return [], {"id": pid, "prima": prima}
                scritto = lista + [nuovo]
                annulla = ["dice", pid, campo, json.dumps(nuovo, ensure_ascii=False), "--togli"]
            else:
                if nuovo not in lista:
                    return [], {"id": pid, "prima": prima}
                scritto = list(lista)
                scritto.remove(nuovo)
                annulla = ["dice", pid, campo, json.dumps(nuovo, ensure_ascii=False), "--aggiungi"]
        elif campo == "nome" and nuovo is None:

            if (
                p["nome"] == p["nome_nato"]
                and p["nome_della_persona"] == p["nome_nato_della_persona"]
            ):
                return [], {"id": pid, "prima": prima}
            scritto = None
            annulla = ["dice", pid, campo, json.dumps(prima, ensure_ascii=False)]
        else:
            uguale = nuovo == prima and (campo != "nome" or p["nome_della_persona"])

            if campo == "priorita" and type(nuovo) is not type(prima):
                uguale = False


            if uguale and (
                campo in ("nome", "padre", "riservato", "fuori_campione", "priorita")
                or campo in p["S"]
            ):
                return [], {"id": pid, "prima": prima}
            scritto = nuovo
            if campo == "nome" and not p["nome_della_persona"]:

                annulla = ["dice", pid, campo, "null"]
            else:
                annulla = ["dice", pid, campo, json.dumps(prima, ensure_ascii=False)]
        annulla += ["--fonte", fonte]
        riga = {
            campo: {
                "valore": scritto,
                "fonte": fonte,
                "data": data_registro(data) if data else _ora_registro(),
            }
        }

        if campo == "chiusura_rifiutata" and isinstance(p["S"].get(campo), dict) and prima:
            dd = p["S"][campo].get("data")
            annulla = ["dice", pid, campo, "true", "--fonte", fonte]
            if isinstance(dd, dict) and dd.get("iso"):
                annulla += ["--data", dd["iso"]]
        return [evento("dice", pid, riga, da)], {
            "id": pid,
            "detto": riga,
            "prima": prima,
            "annulla": annulla,
        }

    return _gesto("dice", fai, chiave, gesto, via, annulla_di, {f"dice:{campo}"})


def cmd_chiudi(
    chiave: str,
    tipo: str,
    prova: str,
    residuo: str,
    dentro: str | None,
    da: str,
    *,
    era: str | None = None,
    sposta_chiavi: list[str] | tuple = (),
    spostati: dict | None = None,
    riporta_in: str | None = None,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
) -> dict:
    ""







    if tipo not in TIPI_CHIUSURA:
        raise Errore(
            F(
                f"tipo di chiusura sconosciuto «{tipo}», si usa uno di {', '.join(TIPI_CHIUSURA)}",
                f"unknown kind of closure “{tipo}”, use one of {', '.join(TIPI_CHIUSURA)}",
            ),
            codice="tipo_sconosciuto",
        )
    if tipo == "unito" and not dentro:
        raise Errore(
            F(
                "una chiusura per unione dice in quale progetto, con --in",
                "closing by merging needs the target project, with --in",
            ),
            codice="unito_senza_in",
        )
    if via == VIA_APP and not (residuo or "").strip():
        raise Errore(
            F("la chiusura dice che cosa resta", "the closure needs to say what is left"),
            codice="residuo_vuoto",
        )
    if via == VIA_APP and not (prova or "").strip():
        raise Errore(
            F("la chiusura dice perché", "the closure needs a reason"), codice="prova_vuota"
        )
    if spostati is not None and not isinstance(spostati, dict):
        raise Errore(
            F("«spostati» è un oggetto", "“spostati” is an object"), codice="valore_non_valido"
        )
    if sposta_chiavi and not (dentro or riporta_in):
        raise Errore(
            F(
                "si sposta solo in un progetto detto con --in",
                "you can only move into a project given with --in",
            ),
            codice="sposta_senza_in",
        )

    def fai(P, ev):
        pid = _trova(P, chiave)
        _controlla_era(P, pid, era)
        if stato_s(P[pid]).startswith("chiuso:"):
            raise Errore(
                F(
                    "il progetto è già chiuso, si riapre prima",
                    "the project is already closed, reopen it first",
                ),
                codice="gia_chiuso",
                stato_s=stato_s(P[pid]),
            )
        din = None
        if dentro:
            din = _trova(P, dentro)
            if din == pid:
                raise Errore(
                    F(
                        "un progetto non si unisce in se stesso",
                        "a project is not merged into itself",
                    ),
                    codice="in_se_stesso",
                )
            if pid in _antenati(P, din):
                raise Errore(
                    F(
                        "un progetto non si unisce in un suo figlio",
                        "a project is not merged into one of its children",
                    ),
                    codice="in_un_figlio",
                )
            if stato_s(P[din]).startswith("chiuso:"):
                raise Errore(
                    F("il progetto di arrivo è chiuso", "the target project is closed"),
                    codice="in_chiuso",
                )
            if via == VIA_APP and _riservato_su(P, din) and not _riservato_su(P, pid):
                raise Errore(
                    F(
                        "un progetto riservato non si sceglie dall'app",
                        "a private project is not chosen from the app",
                    ),
                    codice="riservato",
                )
        arrivo = din
        if riporta_in:
            arrivo = _trova(P, riporta_in)
            if arrivo == pid:
                raise Errore(
                    F(
                        "si riporta in un altro progetto",
                        "it can only go back into a different project",
                    ),
                    codice="in_se_stesso",
                )
        righe, mosse = [], []
        for k in sposta_chiavi:
            p = P[pid]
            if k not in p["chiavi"] and k not in p["forti"]:
                continue
            forte = k in p["forti"]
            righe.append(evento("ritira", pid, {"chiavi": [k]}, da))
            righe.append(evento("lega", arrivo, {"chiavi": [k], "forti": [k] if forte else []}, da))
            mosse.append({"chiave": k, "forte": forte})
        sp = dict(spostati or {})
        if mosse:
            sp["chiavi"] = mosse
            if arrivo != din:
                sp["dove"] = arrivo
        val = {
            "valore": tipo,
            "prova": prova,
            "residuo": residuo,
            "in": din,
            "data": _ora_registro(),
        }
        if sp:
            val["spostati"] = sp
        righe.insert(0, evento("dice", pid, {"chiusura": val}, da))
        annulla = ["riapri", pid, "--era", f"chiuso:{tipo}"]
        if mosse:
            annulla.append("--riporta")
        return righe, {"id": pid, "chiuso": val, "annulla": annulla}

    return _gesto("chiudi", fai, chiave, gesto, via, annulla_di, {"riapri", "nasce"})


def cmd_riapri(
    chiave: str,
    perche: str | None,
    da: str,
    *,
    era: str | None = None,
    riporta: bool = False,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
) -> dict:
    ""




    def fai(P, ev):
        pid = _trova(P, chiave)
        _controlla_era(P, pid, era)
        s = stato_s(P[pid])
        if not s.startswith("chiuso:"):
            raise Errore(
                F("il progetto non è chiuso", "the project is not closed"),
                codice="non_chiuso",
                stato_s=s,
            )
        prima = dict(P[pid]["S"]["chiusura"])
        val = {
            "valore": None,
            "riaperto": prima.get("valore"),
            "perche": perche,
            "data": _ora_registro(),
        }
        righe = [evento("dice", pid, {"chiusura": val}, da)]
        sp = prima.get("spostati") if isinstance(prima.get("spostati"), dict) else {}
        riportate = []
        din = prima.get("in")

        sorgente = sp.get("dove") or din
        if riporta and sorgente in P:
            for m in sp.get("chiavi") or []:
                k = m.get("chiave") if isinstance(m, dict) else None
                if not k:
                    continue
                righe.append(evento("ritira", sorgente, {"chiavi": [k]}, da))
                righe.append(
                    evento("lega", pid, {"chiavi": [k], "forti": [k] if m.get("forte") else []}, da)
                )
                riportate.append(k)
        pa = P[pid]["S"].get("in_pausa")
        dopo = "pausa" if isinstance(pa, dict) and pa.get("valore") else "aperto"
        annulla = [
            "chiudi",
            pid,
            str(prima.get("valore")),
            "--prova",
            str(prima.get("prova") or ""),
            "--residuo",
            str(prima.get("residuo") or ""),
        ]
        if din:
            annulla += ["--in", din]
        if riportate and sp.get("dove"):
            annulla += ["--riporta-in", sp["dove"]]
        for k in riportate:
            annulla += ["--sposta-chiave", k]
        resto = {k: v for k, v in sp.items() if k not in ("chiavi", "dove")}
        if resto:
            annulla += ["--spostati", json.dumps(resto, ensure_ascii=False)]
        annulla += ["--era", dopo]
        return righe, {
            "id": pid,
            "prima": prima,
            "spostati": sp or None,
            "riportate": riportate,
            "annulla": annulla,
        }

    return _gesto("riapri", fai, chiave, gesto, via, annulla_di, {"chiudi"})


def cmd_pausa(
    chiave: str,
    in_pausa: bool,
    da: str,
    *,
    era: str | None = None,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
) -> dict:
    ""

    def fai(P, ev):
        pid = _trova(P, chiave)
        _controlla_era(P, pid, era)
        s = stato_s(P[pid])
        if in_pausa and s.startswith("chiuso:"):
            raise Errore(
                F("un progetto chiuso non va in pausa", "a closed project can't be put on hold"),
                codice="chiuso_niente_pausa",
                stato_s=s,
            )
        pa = P[pid]["S"].get("in_pausa")
        if bool(isinstance(pa, dict) and pa.get("valore")) == in_pausa:
            return [], {"id": pid, "in_pausa": in_pausa}
        riga = {"in_pausa": {"valore": in_pausa, "data": _ora_registro()}}
        annulla = (
            ["riprendi", pid, "--era", "pausa"] if in_pausa else ["pausa", pid, "--era", "aperto"]
        )
        return [evento("dice", pid, riga, da)], {
            "id": pid,
            "in_pausa": in_pausa,
            "annulla": annulla,
        }

    atteso = {"riprendi"} if in_pausa else {"pausa"}
    return _gesto("pausa" if in_pausa else "riprendi", fai, chiave, gesto, via, annulla_di, atteso)


def cmd_tieni(
    chiave: str,
    da: str,
    *,
    era: str | None = None,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
) -> dict:
    ""


    def fai(P, ev):
        pid = _trova(P, chiave)
        _controlla_era(P, pid, era)
        p = P[pid]
        if stato_s(p).startswith("chiuso:"):
            raise Errore(
                F("il progetto è già chiuso", "the project is already closed"),
                codice="gia_chiuso",
                stato_s=stato_s(p),
            )
        fonte = VIA_APP if via == VIA_APP else F("riga di comando", "command line")
        vecchio = p["S"].get("chiusura_rifiutata")
        if isinstance(vecchio, dict) and vecchio.get("valore"):
            annulla = ["dice", pid, "chiusura_rifiutata", "true", "--fonte", fonte]
            dd = vecchio.get("data")
            if isinstance(dd, dict) and dd.get("iso"):
                annulla += ["--data", dd["iso"]]
        else:
            annulla = ["dice", pid, "chiusura_rifiutata", "null", "--fonte", fonte]
        riga = {"chiusura_rifiutata": {"valore": True, "fonte": fonte, "data": _ora_registro()}}
        return [evento("dice", pid, riga, da)], {"id": pid, "detto": riga, "annulla": annulla}

    return _gesto("tieni", fai, chiave, gesto, via, annulla_di, {"dice:chiusura_rifiutata"})


def cmd_lega(
    chiave: str,
    k: str,
    debole: bool,
    togli: bool,
    da: str,
    *,
    sposta: bool = False,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
) -> dict:
    ""





    if ":" not in k:
        raise Errore(
            F(
                "una chiave si scrive tipo e valore, come «sessione:<id>»",
                "a key is written as type and value, like “sessione:<id>”",
            ),
            codice="chiave_non_valida",
        )
    if not togli:
        _chiave_ammessa(k)

    def fai(P, ev):
        pid = _trova(P, chiave)
        p = P[pid]
        negata = k in p.get("negate", ())
        c_era = k in p["chiavi"] and not negata
        forte = c_era and k in p["forti"]
        com = _com_era(p, k)
        prima = {
            "c_era": c_era,
            "forte": forte,
            "negata": negata,
            "negata_persona": com == "negata-persona",
        }
        base = {"id": pid, "chiave": k, "tolta": togli, "debole": debole, "prima": prima}
        if togli:
            if negata and not c_era:
                return [], base
            return [evento("slega", pid, {"chiavi": [k]}, da)], dict(
                base, annulla=_verso(pid, k, com)
            )
        if da != DA_PERSONA and k in p.get("negate_persona", ()):
            raise Errore(
                F(
                    "la persona ha detto che non è di questo progetto",
                    "the person said it is not part of this project",
                ),
                codice="negata_dalla_persona",
            )
        if c_era and forte == (not debole):
            return [], base
        righe, da_dove = [], []
        if not debole and k.startswith("sessione:"):
            altrove = forte_su(P, k, fuori_da=pid)
            if altrove and not sposta:
                raise Errore(
                    F(
                        "la sessione lavora già per un altro progetto",
                        "the session is already working on another project",
                    ),
                    codice="forte_altrove",
                    chiave=k,
                    forte_su=_senza_id_interno(altrove),
                )
            for x in altrove:
                righe.append(evento("slega", x["_id"], {"chiavi": [k]}, da))
                da_dove.append(x["_id"])
        campi = {"chiavi": [k], "forti": [] if debole else [k]}
        if debole:
            campi["deboli"] = [k]
        righe.append(evento("lega", pid, campi, da))
        if da_dove:


            annulla = ["ritira", pid, k, "--riporta-in", da_dove[0]]
            if com != "assente":
                annulla += ["--torna", com]
        else:
            annulla = _verso(pid, k, com)
        return righe, dict(
            base,
            spostata_da=[x for x in da_dove if not _riservato_su(P, x)],
            annulla=annulla,
        )

    return _gesto(
        "slega" if togli else "lega", fai, chiave, gesto, via, annulla_di, {f"legame:{k}"}
    )



STATI_CHIAVE = ("assente", "debole", "negata", "negata-persona")


def _com_era(p: dict, k: str) -> str:
    ""
    if k in p.get("negate", ()):
        return "negata-persona" if k in p.get("negate_persona", ()) else "negata"
    if k in p["chiavi"] or k in p["forti"]:
        return "forte" if k in p["forti"] else "debole"
    return "assente"


def _verso(pid: str, k: str, stato: str) -> list[str]:
    ""

    if stato == "forte":
        return ["lega", pid, k]
    if stato == "debole":
        return ["lega", pid, k, "--debole"]
    if stato == "negata-persona":
        return ["slega", pid, k]
    if stato == "negata":
        return ["ritira", pid, k, "--torna", "negata"]
    return ["ritira", pid, k]


def cmd_ritira(
    chiave: str,
    k: str,
    da: str,
    *,
    torna: str | None = None,
    riporta_in: str | None = None,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
) -> dict:
    ""





    if ":" not in k:
        raise Errore(
            F(
                "una chiave si scrive tipo e valore, come «sessione:<id>»",
                "a key is written as type and value, like “sessione:<id>”",
            ),
            codice="chiave_non_valida",
        )
    if torna is not None and torna not in STATI_CHIAVE:
        raise Errore(
            F(
                f"--torna vale uno di {', '.join(STATI_CHIAVE)}",
                f"--torna takes one of {', '.join(STATI_CHIAVE)}",
            ),
            codice="valore_non_valido",
        )
    voluto = torna or "assente"

    def fai(P, ev):
        pid = _trova(P, chiave)
        p = P[pid]
        negata = k in p.get("negate", ())
        c_era = k in p["chiavi"] and not negata
        forte = c_era and k in p["forti"]
        com = _com_era(p, k)
        prima = {
            "c_era": c_era,
            "forte": forte,
            "negata": negata,
            "negata_persona": com == "negata-persona",
        }
        dove = None
        if riporta_in:
            dove = _trova(P, riporta_in)
            if dove == pid:
                raise Errore(
                    F(
                        "si riporta in un altro progetto",
                        "it can only go back into a different project",
                    ),
                    codice="in_se_stesso",
                )
        if com == voluto and not dove:
            return [], {"id": pid, "chiave": k, "prima": prima}
        campi = {"chiavi": [k]}
        if voluto != "assente":
            campi["torna"] = voluto
        righe = [evento("ritira", pid, campi, da)]
        if dove:
            righe.append(evento("lega", dove, {"chiavi": [k], "forti": [k]}, da))

            annulla = ["lega", pid, k, "--sposta"]
        else:
            annulla = _verso(pid, k, com)
        return righe, {
            "id": pid,
            "chiave": k,
            "prima": prima,
            "riportata_in": dove if dove and not _riservato_su(P, dove) else None,
            "annulla": annulla,
        }

    return _gesto("ritira", fai, chiave, gesto, via, annulla_di, {f"legame:{k}"})


def cmd_scarta(
    chiavi: list[str],
    da: str,
    *,
    ripesca: bool = False,
    via: str | None = None,
    gesto: str | None = None,
    annulla_di: str | None = None,
) -> dict:
    ""

    if not chiavi:
        raise Errore(
            F("si scarta almeno una chiave", "discarding needs at least one key"),
            codice="chiave_non_valida",
        )
    for k in chiavi:
        if ":" not in k:
            raise Errore(
                F(
                    "una chiave si scrive tipo e valore, come «sessione:<id>»",
                    "a key is written as type and value, like “sessione:<id>”",
                ),
                codice="chiave_non_valida",
            )

    def fai(P, ev):
        gia = chiavi_scartate(ev)
        da_fare = [k for k in chiavi if (k in gia) == ripesca]
        risposta = {"id": None, "chiavi": list(chiavi)}
        if not da_fare:
            return [], risposta
        tipo = "ripesca" if ripesca else "scarta"
        risposta["annulla"] = ["scarta" if ripesca else "ripesca", *da_fare]
        return [evento(tipo, None, {"chiavi": da_fare}, da)], risposta

    atteso = {f"{'scarta' if ripesca else 'ripesca'}:{k}" for k in chiavi}
    return _gesto("ripesca" if ripesca else "scarta", fai, None, gesto, via, annulla_di, atteso)





def _chi(da) -> str:
    ""

    d = str(da or "")
    if d == DA_PERSONA:
        return _t("chi.tu")
    if d.startswith("rilettore"):
        return _t("chi.rilettore")
    if d.startswith("agente") or d.startswith("agent"):
        return _t("chi.agente")
    if d == "motore dei progetti":
        return _t("chi.motore")
    return d


def _cosa_chiavi(ks: list[str]) -> str:
    if len(ks) == 1:
        tipo = ks[0].split(":", 1)[0]
        lingua = lingua_app()
        return _t(f"chiave.{tipo}" if f"chiave.{tipo}" in TESTI[lingua] else "chiave.altro")
    return _t("chiave.tante", n=len(ks))


def _nome_per_storia(P: dict, pid) -> str:
    if pid not in P:
        return str(pid or "")
    return _t("forte_su.riservato") if _riservato_su(P, pid) else str(P[pid].get("nome") or "")


def _corto(v, n: int = 200) -> str:
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _vuoto(val) -> bool:
    return val is None or val == "" or val == [] or val == {}


def _elenco_parole(ks: list[str]) -> str:
    ""
    parole = list(dict.fromkeys(parola_campo(k) for k in ks))
    if len(parole) <= 1:
        return "".join(parole)
    return ", ".join(parole[:-1]) + _t("storia.e") + parole[-1]


def _testo_dice(k: str, v, P: dict, pid: str | None = None) -> tuple[str, str]:
    ""

    val = _valore(v)
    if k == "chiusura":
        if not val:
            return _t("storia.riaperto"), "stato"
        tipo = parola_tipo(val)
        dove = v.get("in") if isinstance(v, dict) else None
        testo = (
            _t("storia.chiuso_in", tipo=tipo, nome=_nome_per_storia(P, dove))
            if dove
            else _t("storia.chiuso", tipo=tipo)
        )
        res = v.get("residuo") if isinstance(v, dict) else None
        if res:
            testo += " · " + _t("storia.resta", residuo=_corto(res))
        return testo, "stato"
    if k == "in_pausa":
        return _t("storia.pausa" if val else "storia.ripreso"), "stato"
    if k == "chiusura_rifiutata":
        return _t("storia.tieni" if val else "storia.tieni_tolto"), "stato"
    if k == "nome":
        if _vuoto(val):
            nato = (P.get(pid) or {}).get("nome_nato") if pid else None
            return _t("storia.nome_di_partenza", valore=_corto(nato or "")), "detto"
        return _t("storia.nome", valore=_corto(val)), "detto"
    if k == "dove_si_arriva":
        if _vuoto(val):
            return _t("storia.dove_tolto"), "detto"
        return _t("storia.dove", valore=_corto(val)), "detto"
    if k == "area":
        if _vuoto(val):
            return _t("storia.area_tolta"), "detto"
        return _t("storia.area", valore=_corto(val)), "detto"
    if k == "padre":
        if val:
            return _t("storia.padre", valore=_nome_per_storia(P, val)), "detto"
        return _t("storia.padre_tolto"), "detto"
    if k == "riservato":
        return _t("storia.riservato" if val else "storia.non_riservato"), "detto"
    if k == "fuori_campione":
        return _t("storia.fuori" if val else "storia.a_vista"), "detto"
    if k == "priorita":

        with contextlib.suppress(Errore):
            if not _vuoto(val):
                return _t("storia.priorita", p=PRIORITA[leggi_priorita(val)]), "detto"
        return _t("storia.priorita_tolta"), "detto"
    if _vuoto(val):
        return _t("storia.campo_tolto", campo=parola_campo(k)), "detto"
    return _t("storia.campo", campo=parola_campo(k)), "detto"


def storia_registro(chiave: str) -> list[dict]:
    ""




    ev = eventi()
    P = proiezione(ev)
    pid = _trova(P, chiave)
    out: list[dict] = []
    letture: dict[str, dict] = {}

    def voce(e, testo, tipo, **extra):
        v = {
            "quando": e.get("t"),
            "testo": testo,
            "tipo": tipo,
            "chi": _chi(e.get("da")),
            "da": e.get("da"),
            "via": e.get("via"),
        }
        v.update(extra)
        out.append(v)
        return v

    for e in ev:
        tipo, c = e.get("tipo"), e.get("campi") or {}
        if e.get("id") != pid:
            ch = c.get("chiusura") if tipo == "dice" else None
            if (
                isinstance(ch, dict)
                and ch.get("valore")
                and ch.get("in") == pid
                and e.get("id") in P
            ):
                voce(e, _t("storia.unito_qui", nome=_nome_per_storia(P, e["id"])), "stato")
            continue
        if tipo == "nasce":
            padre = c.get("padre")
            testo = (
                _t("storia.nato_dentro", padre=_nome_per_storia(P, padre))
                if padre
                else _t("storia.nato")
            )
            voce(e, testo, "nato")
        elif tipo == "dice":
            for k, v in c.items():
                testo, t = _testo_dice(k, v, P, pid)
                voce(e, testo, t, campo=k)
        elif tipo in ("lega", "slega", "ritira"):
            ks = list(c.get("chiavi") or [])
            if not ks:
                continue
            cosa = _cosa_chiavi(ks)
            if tipo == "lega":
                testo = _t("storia.lega" if c.get("forti") else "storia.lega_debole", cosa=cosa)
            elif tipo == "slega":
                testo = _t("storia.slega", cosa=cosa)
            else:
                testo = _t("storia.ritira", cosa=cosa)
            voce(e, testo, "legame", chiavi=ks)
        elif tipo == "legge":
            lotto = e.get("lotto") or e.get("eid")
            campi = list(c)
            if lotto in letture:
                v = letture[lotto]
                v["campi"] = list(dict.fromkeys(v["campi"] + campi))
                v["testo"] = _t("storia.letti", campi=_elenco_parole(v["campi"]))
            else:
                letture[lotto] = voce(
                    e,
                    _t("storia.letti", campi=_elenco_parole(campi)),
                    "lettura",
                    campi=campi,
                )
    ora = adesso()

    ordinate = sorted(
        enumerate(out), key=lambda x: (_dt(x[1].get("quando")) or ora, x[0]), reverse=True
    )
    return [v for _, v in ordinate]


def cmd_leggi(
    chiave: str, campo: str, valore: str, fonti: list[str], letto_il: str, da: str
) -> dict:
    P, pid = _registro_con(chiave)
    v = _valore_json(valore)
    if campo == "tappe":
        _controlla_tappe(v)
    if campo == "priorita":

        v = controlla_priorita_letta(v)
    li = data_registro(letto_il)
    if not li or not li.get("iso"):
        raise Errore(
            F("--letto-il non si legge come una data", "--letto-il cannot be read as a date")
        )
    if not fonti:
        raise Errore(
            F(
                "una lettura dice le sue fonti, con --fonti",
                "a reading needs its sources, with --fonti",
            )
        )
    riga = {
        campo: {
            "valore": _date_complete(v),
            "letto_il": li["iso"],
            "fonti": fonti,
            "provenienza": "lettura",
        }
    }
    _scrivi([evento("legge", pid, riga, da)])
    return {"id": pid, "letto": riga}


def cmd_riletto(chiave: str, campi: list[str], fonti: list[str], letto_il: str, da: str) -> dict:
    ""
    P, pid = _registro_con(chiave)
    li = data_registro(letto_il)
    if not li or not li.get("iso"):
        raise Errore(
            F("--letto-il non si legge come una data", "--letto-il cannot be read as a date")
        )
    if not fonti:
        raise Errore(
            F(
                "una lettura dice le sue fonti, con --fonti",
                "a reading needs its sources, with --fonti",
            )
        )
    riga, mancano = {}, []
    for campo in campi:
        v = P[pid]["L"].get(campo)
        if not isinstance(v, dict) or "valore" not in v:
            mancano.append(campo)
            continue
        riga[campo] = dict(
            v,
            letto_il=li["iso"],
            fonti=fonti,
            provenienza=F("riletto, non cambia", "read again, unchanged"),
        )
    if riga:
        _scrivi([evento("legge", pid, riga, da)])
    return {"id": pid, "riletti": sorted(riga), "non_trovati": mancano}


def _comuni(s, era: bool = True) -> None:
    ""

    s.add_argument("--da", default=None)
    s.add_argument("--via")
    s.add_argument("--gesto")
    s.add_argument("--annulla-di")
    if era:
        s.add_argument("--era")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="sb_progetti.py")
    sub = ap.add_subparsers(dest="verbo", required=True)
    sub.add_parser("elenco")
    s = sub.add_parser("scheda")
    s.add_argument("id")
    s = sub.add_parser("storia")
    s.add_argument("id")
    s = sub.add_parser("seme")
    s.add_argument("--a-secco", action="store_true")
    sub.add_parser("scopri")
    sub.add_parser("controllo")
    sub.add_parser("rileggi")
    s = sub.add_parser("nasce")
    s.add_argument("nome")
    s.add_argument("--padre")
    s.add_argument("--da-candidato", action="append", default=[])
    s.add_argument("--area")
    s.add_argument("--dove")

    s.add_argument("--fonti", nargs="+", default=[])
    s.add_argument("--provenienza")
    s.add_argument("--sposta", action="store_true")
    _comuni(s, era=False)
    s = sub.add_parser("dice")
    s.add_argument("id")
    s.add_argument("campo")
    s.add_argument("valore")
    s.add_argument("--fonte", required=True)
    s.add_argument("--data")
    s.add_argument("--aggiungi", action="store_true")
    s.add_argument("--togli", action="store_true")
    _comuni(s, era=False)
    s = sub.add_parser("chiudi")
    s.add_argument("id")
    s.add_argument("tipo")
    s.add_argument("--prova", required=True)
    s.add_argument("--residuo", required=True)
    s.add_argument("--in", dest="dentro")
    s.add_argument("--sposta-chiave", action="append", default=[])
    s.add_argument("--spostati")
    s.add_argument("--riporta-in")
    _comuni(s)
    s = sub.add_parser("riapri")
    s.add_argument("id")
    s.add_argument("--perche")
    s.add_argument("--riporta", action="store_true")
    _comuni(s)
    for verbo in ("pausa", "riprendi", "tieni"):
        s = sub.add_parser(verbo)
        s.add_argument("id")
        _comuni(s)
    for verbo in ("lega", "slega"):
        s = sub.add_parser(verbo)
        s.add_argument("id")
        s.add_argument("chiave")
        s.add_argument("--debole", action="store_true")
        s.add_argument("--sposta", action="store_true")
        _comuni(s, era=False)
    s = sub.add_parser("ritira")
    s.add_argument("id")
    s.add_argument("chiave")
    s.add_argument("--torna")
    s.add_argument("--riporta-in")
    _comuni(s, era=False)
    for verbo in ("scarta", "ripesca"):
        s = sub.add_parser(verbo)
        s.add_argument("chiavi", nargs="+")
        _comuni(s, era=False)
    s = sub.add_parser("riletto")
    s.add_argument("id")
    s.add_argument("campi", nargs="+")
    s.add_argument("--fonti", nargs="+", default=[])
    s.add_argument("--letto-il", required=True)
    s.add_argument("--da", default=None)
    s = sub.add_parser("leggi")
    s.add_argument("id")
    s.add_argument("campo")
    s.add_argument("valore")
    s.add_argument("--fonti", nargs="+", default=[])
    s.add_argument("--letto-il", required=True)
    s.add_argument("--da", default=None)

    s = sub.add_parser("codici")
    s.add_argument("--assegna", action="store_true")
    s.add_argument("--a-secco", action="store_true")
    s.add_argument("--da", default=None)

    legami = _modulo_legami()
    verbi_legami: set = set()
    if legami is not None and callable(getattr(legami, "parser", None)):
        try:
            legami.parser(sub, _se_stesso())
            verbi_legami = set(getattr(legami, "VERBI", ()) or ())

        except Exception:  # noqa: BLE001
            verbi_legami = set()
    a = ap.parse_args(argv)
    g = {
        "via": getattr(a, "via", None),
        "gesto": getattr(a, "gesto", None),
        "annulla_di": getattr(a, "annulla_di", None),
    }
    if a.verbo == "codici":

        a.da = a.da or DA_MOTORE
    elif hasattr(a, "da"):

        a.da = chi_firma(
            a.da, g["via"], "agente" if a.verbo in ("leggi", "riletto") else DA_PERSONA
        )
    try:
        if a.verbo in verbi_legami:
            r = legami.esegui(a, _se_stesso())
        elif a.verbo == "codici":
            r = cmd_codici(a.assegna, a.a_secco, a.da)
        elif a.verbo == "elenco":
            r = cmd_elenco()
        elif a.verbo == "scheda":
            r = cmd_scheda(a.id)
        elif a.verbo == "storia":
            r = {"storia": storia_registro(a.id)}
        elif a.verbo == "seme":
            r = cmd_seme(a.a_secco)
        elif a.verbo == "scopri":
            r = cmd_scopri()
        elif a.verbo == "controllo":
            r = cmd_controllo()
        elif a.verbo == "rileggi":
            r = cmd_rileggi()
        elif a.verbo == "nasce":
            r = cmd_nasce(
                a.nome,
                a.padre,
                a.da_candidato,
                a.da,
                area=a.area,
                dove=a.dove,
                provenienza=a.provenienza,
                sposta=a.sposta,
                fonti=a.fonti,
                **g,
            )
        elif a.verbo == "dice":
            r = cmd_dice(
                a.id,
                a.campo,
                a.valore,
                a.fonte,
                a.data,
                a.da,
                aggiungi=a.aggiungi,
                togli=a.togli,
                **g,
            )
        elif a.verbo == "chiudi":
            spostati = _valore_json(a.spostati) if a.spostati else None
            r = cmd_chiudi(
                a.id,
                a.tipo,
                a.prova,
                a.residuo,
                a.dentro,
                a.da,
                era=a.era,
                sposta_chiavi=a.sposta_chiave,
                riporta_in=a.riporta_in,
                spostati=spostati,
                **g,
            )
        elif a.verbo == "riapri":
            r = cmd_riapri(a.id, a.perche, a.da, era=a.era, riporta=a.riporta, **g)
        elif a.verbo in ("pausa", "riprendi"):
            r = cmd_pausa(a.id, a.verbo == "pausa", a.da, era=a.era, **g)
        elif a.verbo == "tieni":
            r = cmd_tieni(a.id, a.da, era=a.era, **g)
        elif a.verbo in ("lega", "slega"):
            r = cmd_lega(a.id, a.chiave, a.debole, a.verbo == "slega", a.da, sposta=a.sposta, **g)
        elif a.verbo == "ritira":
            r = cmd_ritira(a.id, a.chiave, a.da, torna=a.torna, riporta_in=a.riporta_in, **g)
        elif a.verbo in ("scarta", "ripesca"):
            r = cmd_scarta(a.chiavi, a.da, ripesca=a.verbo == "ripesca", **g)
        elif a.verbo == "riletto":
            r = cmd_riletto(a.id, a.campi, a.fonti, a.letto_il, a.da)
        else:
            r = cmd_leggi(a.id, a.campo, a.valore, a.fonti, a.letto_il, a.da)
    except Errore as e:
        print(json.dumps(e.come_json(), ensure_ascii=False, default=str))
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=1, allow_nan=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

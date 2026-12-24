#!/usr/bin/env python3
"""Plaud section of the app: who speaks in your recordings, how solid each name is, which recordings
still need names and which are outside the knowledge base, read from <data root>/plaud/quadro/quadro.json
(written by tools/plaud/pl_quadro.py).

Usage: uv run python tools/secondbrain/sb_plaud.py json   (prints the state the app shows)
"""









from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import sb_forma
from sb_forma import virgolette
from sb_lingua import Coppie, F, L, inglese, scegli

sys.path.append(str(Path(__file__).resolve().parents[1]))
import dati_propri  # noqa: E402
import titolare as _titolare  # noqa: E402


QUADRO = Path(
    os.environ.get("SB_PLAUD_QUADRO")
    or Path(
        os.environ.get("SBK_DATA") or os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data"
    ).expanduser()
    / "plaud"
    / "quadro"
    / "quadro.json"
)


LINK_NOTA = "https://web.plaud.ai/file/{id}"

_MESI: Coppie = {

    "voci": tuple(
        zip(sb_forma.calendario("it")["mesi_corti"], sb_forma.calendario("en")["mesi_corti"])
    )
}
MESI = scegli(_MESI)["voci"]
MESI_EN = scegli(_MESI, "en")["voci"]
_MESI_INTERI: Coppie = {

    "voci": tuple(zip(sb_forma.calendario("it")["mesi"], sb_forma.calendario("en")["mesi"]))
}
MESI_INTERI = scegli(_MESI_INTERI)["voci"]
MESI_INTERI_EN = scegli(_MESI_INTERI, "en")["voci"]


LIVELLI = ("confermato", "solido", "una prova", "solo nome", "sospetto", "smentito", "senza nome")

_TESTI: Coppie = {
    "titolo": ("Plaud", "Plaud"),
    "sottotitolo": (
        "I nomi di chi parla nelle tue registrazioni, quanto sono solidi e da dove si parte a nominare.",
        "The names of who speaks in your recordings, how solid they are and where naming starts.",
    ),

    "modulo_quadro": ("Quadro", "Overview"),
    "modulo_metodo": ("Il metodo", "The method"),
    "modulo_da_nominare": ("Da nominare", "To name"),
    "modulo_fuori": ("Fuori dalla base", "Outside the base"),
    "modulo_perche": ("Perché", "Why"),
    "modulo_attivita": ("Attività", "Activity"),
    "modulo_modello": ("Chi parla", "Who speaks"),
    "aiuto_modulo_modello": (
        "Come il modello decide chi è ogni speaker, i numeri prima e dopo e le ultime registrazioni.",
        "How the model decides who each speaker is, the numbers before and after and the latest recordings.",
    ),
    "aiuto_modulo_quadro": (
        "I numeri del progetto, i livelli di solidità, il mese per mese e i giri di misura.",
        "The project's numbers, the solidity levels, month by month and the measurement rounds.",
    ),
    "aiuto_modulo_metodo": (
        "Come si danno i nomi, passo per passo, con le tue parole di quando l'hai detto.",
        "How names are given, step by step, with your words from when you said it.",
    ),
    "aiuto_modulo_da_nominare": (
        "Le registrazioni con speaker ancora senza nome, dalle più lunghe da nominare.",
        "The recordings with speakers still unnamed, from the longest to name.",
    ),
    "aiuto_modulo_fuori": (
        "Le registrazioni che la base di conoscenza non ha ancora letto.",
        "The recordings the knowledge base has not read yet.",
    ),
    "aiuto_modulo_perche": (
        "Perché Plaud non mette più i nomi, con le prove.",
        "Why Plaud no longer adds names, with the evidence.",
    ),
    "aiuto_modulo_attivita": (
        "Il piano di lavoro del progetto e a che punto è ogni passo.",
        "The project's work plan and how far along each step is.",
    ),

    "obiettivo": ("L'obiettivo", "The goal"),
    "metodo": ("Come ci si arriva", "How you get there"),
    "numeri": ("Dove siamo", "Where we are"),
    "livelli": ("Quanto sono solidi i nomi", "How solid the names are"),
    "aiuto_livelli": (
        "Ogni speaker di una registrazione ha un livello. La barra è fatta dei minuti di parlato.",
        "Every speaker in a recording has a level. The bar is made of the minutes spoken.",
    ),
    "per_mese": ("Mese per mese", "Month by month"),
    "aiuto_per_mese": (
        "Per ogni mese la parte dei minuti senza nome su Plaud, quella con un nome solido e, dei senza nome, quella a cui gli agenti che hanno letto la registrazione hanno dato un nome.",
        "For each month the share of minutes unnamed on Plaud, the share with a solid name and, of the unnamed ones, the share the agents who read the recording gave a name to.",
    ),
    "serie_senza_nome": ("senza nome su Plaud", "unnamed on Plaud"),
    "serie_solidi": ("solidi", "solid"),
    "serie_letti": ("letti dagli agenti", "read by the agents"),
    "indizi": ("Le regole del giudizio", "The judgment rules"),
    "aiuto_indizi": (
        "Ogni indizio parte da un peso deciso prima e si corregge coi casi che hai verificato tu.",
        "Each clue starts from a weight decided beforehand and is corrected by the cases you verified.",
    ),
    "col_indizio": ("Indizio", "Clue"),
    "col_partenza": ("Peso di partenza", "Starting weight"),
    "col_giusti": ("Giusti", "Right"),
    "col_sbagliati": ("Sbagliati", "Wrong"),
    "col_peso": ("Peso di adesso", "Current weight"),
    "fiducia": ("Quanto siamo sicuri dei nomi", "How sure we are of the names"),
    "aiuto_fiducia": (
        "Gli speaker che hanno un nome, divisi per quanto ci fidiamo del nome sommando tutti gli indizi.",
        "The speakers that have a name, split by how much we trust the name summing all the clues.",
    ),
    "storia": ("I giri di misura", "The measurement rounds"),
    "aiuto_storia": (
        "Ogni volta che si rifanno le misure resta una riga. Così si vede se miglioriamo.",
        "Each time the measurements are redone, a row is added. That way you can see whether we're improving.",
    ),
    "col_quando": ("Giro", "Round"),
    "col_senza_nome": ("Senza nome", "Unnamed"),
    "col_solidi": ("Solidi", "Solid"),
    "col_sospetti": ("Sospetti", "Suspect"),
    "col_verificate": ("Verificati da te", "Verified by you"),
    "col_fuori": ("Fuori dalla base", "Outside the base"),

    "metodo_in_breve": ("In breve", "In short"),
    "passi": ("I passi", "The steps"),
    "aiuto_passi": (
        "Ogni passo con le tue parole e le date in cui l'hai detto.",
        "Each step with your words and the dates you said it.",
    ),
    "scoperte": ("Cosa abbiamo scoperto", "What we found"),
    "aiuto_scoperte": (
        "Le cose trovate rileggendo le fonti mentre si ricostruiva il metodo.",
        "The things found re-reading the sources while reconstructing the method.",
    ),

    "da_nominare": ("Da nominare", "To name"),
    "cerca": ("Cerca titolo, evento, parola", "Search title, event, word"),
    "con_indizi": ("Solo con indizi", "Only with clues"),
    "aiuto_con_indizi": (
        "Solo le registrazioni con invitati in calendario o con nomi nel testo, quelle da cui si parte.",
        "Only the recordings with calendar invitees or with names in the text, the ones to start from.",
    ),
    "apri": ("Apri su Plaud", "Open in Plaud"),
    "aiuto_apri": (
        "Apre la nota su Plaud nel browser, con gli speaker da nominare.",
        "Opens the note in Plaud in the browser, with the speakers to name.",
    ),
    "mostra_altre": ("Mostra altre", "Show more"),
    "nessuna": ("Nessuna registrazione con questi filtri.", "No recording with these filters."),
    "nel_testo": ("Nel testo", "In the text"),
    "aiuto_nel_testo": (
        "Nomi propri trovati nel testo della registrazione. Sono indizi da guardare, non conferme.",
        "Proper names found in the recording's text. They are clues to look at, not confirmations.",
    ),
    "senza_contesto": ("Nessun evento in calendario a quell'ora", "No calendar event at that time"),
    "una_voce_sola": (
        "Tutto su uno speaker solo, prima vanno separate le voci",
        "Everything on a single speaker, the voices must be split first",
    ),
    "aiuto_una_voce_sola": (
        "Plaud ha messo tutto il parlato su uno speaker solo. Prima di dare un nome bisogna separare chi "
        "parla.",
        "Plaud put all the speech on a single speaker. Before giving a name you must split who "
    "speaks.",
    ),
    "piano": ("Da dove si parte", "Where to start"),
    "aiuto_piano": (
        "Gli speaker senza nome divisi per le prove che abbiamo, nell'ordine in cui si comincia a nominare.",
        "The unnamed speakers split by the evidence we have, in the order naming begins.",
    ),
    "col_gruppo": ("Gruppo", "Group"),
    "col_come": ("Su cosa ci si basa", "What it's based on"),
    "col_voci": ("Speaker", "Speakers"),
    "col_ore": ("Ore", "Hours"),
    "totale": ("In tutto", "In all"),

    "piu_lunghe_fuori": ("Le più lunghe fuori dalla base", "The longest outside the base"),
    "aiuto_piu_lunghe_fuori": (
        "Le registrazioni più lunghe di cui la base di conoscenza non ha ancora nessun fatto.",
        "The longest recordings the knowledge base has no fact for yet.",
    ),

    "in_breve": ("In breve", "In short"),
    "fatti": ("I fatti", "The facts"),
    "prova": ("Prova", "Evidence"),
    "aperto": ("Cosa resta aperto", "What stays open"),
    "conseguenza": ("Cosa vuol dire", "What it means"),

    "attivita": ("Il piano di lavoro", "The work plan"),
    "aiuto_attivita": (
        "I passi del progetto, con quello che è già fatto e quello che aspetta te.",
        "The project's steps, with what is already done and what is waiting for you.",
    ),

    "modello_in_breve": ("In breve", "In short"),
    "modello_passi": ("Come decide", "How it decides"),
    "aiuto_modello_passi": (
        "L'ordine in cui il modello guarda una registrazione, dalla prova più forte alla più debole.",
        "The order in which the model looks at a recording, from the strongest evidence to the weakest.",
    ),
    "modello_misure": ("Prima e dopo", "Before and after"),
    "aiuto_modello_misure": (
        "Il primo giro di prova fatto sugli stessi speaker e l'ultimo, senza far vedere al modello "
        "le tue risposte su quella registrazione. Dove gli speaker sono cambiati il confronto non si fa.",
        "The first test round done on the same speakers and the last one, without showing the model "
        "your answers on that recording. Where the speakers changed the comparison is not made.",
    ),
    "col_misura": ("Cosa si misura", "What is measured"),
    "col_prima": ("Prima", "Before"),
    "col_dopo": ("Dopo", "After"),
    "modello_registrazioni": ("Le ultime registrazioni", "The latest recordings"),
    "aiuto_modello_registrazioni": (
        "Speaker per speaker il nome che propone, come lo propone e perché. Un clic apre la nota su "
        "Plaud.",
        "Speaker by speaker the name it proposes, how it proposes it and why. A click opens the note in "
        "Plaud.",
    ),
    "modello_limiti": ("Cosa non sa ancora fare", "What it can't do yet"),

    "modulo_lavoro": ("Il lavoro sui nomi", "Naming work"),
    "aiuto_modulo_lavoro": (
        "Quali registrazioni hanno già i nomi, quali sono da fare, dove il modello fa fatica e i giri da 50 al "
        "giorno.",
        "Which recordings already have the names, which are to do, where the model struggles and the rounds of 50 a "
        "day.",
    ),
    "lavoro_mesi": ("Dove siamo, mese per mese", "Where we are, month by month"),
    "aiuto_lavoro_mesi": (
        "Le registrazioni di ogni mese. Con un nome su ogni speaker o solo su alcuni, lette o confermate, "
        "senza nessun nome.",
        "The recordings of each month. With a name on every speaker or only on some, read or confirmed, "
        "with no name at all.",
    ),
    "lavoro_nomi": ("Hanno un nome su ogni speaker", "They have a name on every speaker"),
    "lavoro_in_parte": ("Hanno un nome su alcuni speaker", "They have a name on some speakers"),
    "lavoro_lette": ("Lette o confermate", "Read or confirmed"),
    "lavoro_da_fare": ("Nessun nome", "No name"),
    "lavoro_vuote": ("Vuote", "Empty"),
    "lavoro_fatica": ("Dove il modello fa fatica", "Where the model struggles"),
    "aiuto_lavoro_fatica": (
        "Le voci delle registrazioni lette, divise fra te e le altre persone e per tipo di registrazione. "
        "Giuste, sbagliate e senza nome.",
        "The speakers of the recordings read, split between you and the other people and by type of recording. "
        "Right, wrong and unnamed.",
    ),
    "lavoro_giuste": ("Giuste", "Right"),
    "lavoro_sbagliate": ("Sbagliate", "Wrong"),
    "lavoro_senza_nome": ("Senza nome", "Unnamed"),
    "lavoro_giorni": ("I giri da 50", "The rounds of 50"),
    "aiuto_lavoro_giorni": (
        "Quante registrazioni sono partite e quante sono state lette ogni giorno. La linea è l'obiettivo di 50.",
        "How many recordings started and how many were read each day. The line is the goal of 50.",
    ),
    "lavoro_partite": ("Partite", "Started"),
    "lavoro_chiuse": ("Lette", "Read"),
    "lavoro_prossimo": ("Il prossimo lotto", "The next batch"),
    "aiuto_lavoro_prossimo": (
        "Le registrazioni del prossimo giro, le più difficili di ogni tipo. Un clic apre la nota su Plaud.",
        "The recordings of the next round, the hardest of each type. A click opens the note in Plaud.",
    ),

    "modulo_domande": ("Domande", "Questions"),
    "aiuto_modulo_domande": (
        "Chi parla, dove la tua risposta chiude più minuti. Rispondi con un clic.",
        "Who speaks, where your answer closes the most minutes. Answer with a click.",
    ),
    "domande_si": ("Sì", "Yes"),
    "domande_no": ("No", "No"),
    "domande_altro": ("Un altro nome", "Another name"),
    "domande_rumore": ("Rumore", "Noise"),
    "domande_cameriere": ("Cameriere", "Waiter"),
    "domande_mista": ("Più persone", "Several people"),
    "domande_non_cera": ("Non c'era", "Wasn't there"),
    "domande_non_so": ("Non so", "Don't know"),
    "domande_scrivi": ("Scrivi", "Write"),
    "domande_nome": ("Nome e cognome", "First and last name"),
    "domande_annulla": ("Annulla", "Cancel"),
    "domande_lascia": ("Lascia stare", "Leave it"),
    "domande_vuoto": (
        "Nessuna domanda adesso. Ne arrivano di nuove al prossimo giro di misura.",
        "No question now. New ones arrive at the next measurement round.",
    ),
    "domande_senza_motore": (
        "Le domande non sono ancora arrivate. Riprova con Rileggi.",
        "The questions haven't arrived yet. Try again with Re-read.",
    ),
    "domande_non_so_se_andata": (
        "Non so se è andata. Rileggo le domande.",
        "I don't know if it went through. I'm re-reading the questions.",
    ),
    "domande_non_andata": ("Non è andata. Riprova.", "It didn't go through. Try again."),


    "domande_non_so_riletta": (
        "Non so se è andata. Ho riletto, la domanda è ancora aperta.",
        "I don't know if it went through. I re-read, the question is still open.",
    ),
    "domande_non_so_annulla": (
        "Non so se è andata. Ho riletto, la risposta c'è ancora.",
        "I don't know if it went through. I re-read, the answer is still there.",
    ),
    "domande_in_corso": ("Un momento…", "One moment…"),
    "domande_scritta": ("Risposta scritta.", "Answer written."),
    "domande_tolta": ("Risposta tolta.", "Answer removed."),
    "domande_a_parole": (
        "A questa si risponde a parole, in chat.",
        "This one is answered in words, in chat.",
    ),
    "aiuto_domande_annulla": (
        "Toglie questa risposta, la domanda torna aperta.",
        "Removes this answer, the question goes back to open.",
    ),
    "aiuto_domande_rumore": (
        "Non è una persona al tavolo con te, per esempio il tavolo vicino o la tv.",
        "Not a person at the table with you, for example the next table or the TV.",
    ),
    "aiuto_domande_mista": (
        "In questo speaker parlano più persone.",
        "This speaker is actually several people.",
    ),
    "aiuto_domande_non_cera": (
        "La persona proposta non era in questa registrazione.",
        "The proposed person was not in this recording.",
    ),
    "domande_prossimo_giro": (
        "I numeri si muovono al prossimo giro di misura.",
        "The numbers move at the next measurement round.",
    ),
    "domande_al_minuto": ("al minuto", "at minute"),
    "domande_apri": ("Ascolta su Plaud", "Listen in Plaud"),

    "rileggi": ("Rileggi", "Re-read"),
    "aiuto_rileggi": (
        "Rilegge le misure dei Plaud dall'ultimo giro.",
        "Re-reads the Plaud measures from the last round.",
    ),
}
TESTI = scegli(_TESTI)


_STATI_ATTIVITA: Coppie = {
    "fatto": (("fatto", "done"), ("verde", "verde")),
    "in corso": (("in corso", "in progress"), ("blu", "blu")),
    "da fare": (("da fare", "to do"), ("grigio", "grigio")),
    "aspetta te": (("aspetta te", "waiting for you"), ("arancio", "arancio")),
}
STATI_ATTIVITA = scegli(_STATI_ATTIVITA)

_AIUTO_LIVELLI: Coppie = {
    "confermato": ("Hai detto tu chi è.", "You said who it is."),
    "solido": (
        "Almeno due prove indipendenti, calendario, testo o voce, e nessun segnale contro.",
        "At least two independent pieces of evidence, calendar, text or voice, and no signal against.",
    ),
    "una prova": (
        "Una prova sola e nessun segnale contro.",
        "A single piece of evidence and no signal against.",
    ),
    "solo nome": (
        "Il nome c'è ma nessuna prova lo sostiene.",
        "The name is there but no evidence supports it.",
    ),
    "sospetto": (
        "Almeno un segnale contro, per esempio lo stesso nome su più speaker o il testo che chiama quello speaker "
        "un altro modo.",
        "At least one signal against, for example the same name on several speakers or the text calling that "
    "speaker another way.",
    ),
    "smentito": (
        "Hai detto tu che quello speaker è qualcun altro.",
        "You said that speaker is someone else.",
    ),
    "senza nome": ("Ancora «Speaker 1, 2, 3», nessun nome.", "Still “Speaker 1, 2, 3”, no name."),
}
AIUTO_LIVELLI = scegli(_AIUTO_LIVELLI)

_TIPI: Coppie = {
    "registratore": ("registratore", "recorder"),
    "app": ("dal telefono o dal Mac", "from the phone or Mac"),
    "audio importato": ("audio importato", "imported audio"),
    "esempio di Plaud": ("esempio di Plaud", "Plaud example"),
}
TIPI = scegli(_TIPI)





def _n(x: float | int | None) -> str:
    ""
    return sb_forma.numero(x or 0)


def _pct(x: float | int | None) -> str:
    return f"{_n(x)}%"


def _durata(minuti: float | None) -> str:
    m = round(minuti or 0)
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h {m % 60} min" if m % 60 else f"{m // 60} h"


def _giorno(iso: str | None) -> str:
    ""
    try:
        d = datetime.date.fromisoformat((iso or "")[:10])
    except ValueError:
        return iso or ""
    return d.strftime("%d/%m/%Y")


def _ora(iso: str | None) -> str:
    ""
    if not iso or "T" not in iso:
        return ""
    try:
        t = datetime.datetime.fromisoformat(iso)
    except ValueError:
        return ""
    return f"{t.hour}:{t.minute:02d}"


def _quando_giro(iso: str | None, oggi: datetime.date | None = None) -> str:
    ""
    try:
        t = datetime.datetime.fromisoformat(iso or "")
    except ValueError:
        return iso or ""
    oggi = oggi or datetime.date.today()
    ora = f"{t.hour}:{t.minute:02d}"
    if t.date() == oggi:
        return L(f"oggi alle {ora}", f"today at {ora}")
    if t.date() == oggi - datetime.timedelta(days=1):
        return L(f"ieri alle {ora}", f"yesterday at {ora}")
    return L(f"il {t.day}/{t.month:02d} alle {ora}", f"on {t.day}/{t.month:02d} at {ora}")


def _di_quando(iso: str | None, oggi: datetime.date | None = None) -> str:
    ""
    quando = _quando_giro(iso, oggi)
    return (
        L(f"del {quando[3:]}", f"of {quando[3:]}")
        if quando.startswith("il ")
        else L(f"di {quando}", f"of {quando[3:] if quando.startswith('on ') else quando}")
    )


def _mese(chiave: str, intero: bool = False) -> str:
    ""
    try:
        anno, mese = chiave.split("-")
        i = int(mese) - 1

        if intero:
            return L(f"{MESI_INTERI[i]} {anno}", f"{MESI_INTERI_EN[i]} {anno}")
        return L(f"{MESI[i]} {anno[2:]}", f"{MESI_EN[i]} {anno[2:]}")
    except (ValueError, IndexError):
        return chiave


_TESTA_TITOLO = re.compile(r"^(\d\d)-(\d\d)\s+")


NOMI_GIUSTI = (
    Path(
        os.environ.get("SBK_DATA") or os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data"
    ).expanduser()
    / "plaud"
    / "quadro"
    / "nomi-giusti.json"
)
_VARIANTI: dict[str, str] | None = None


def _nomi_giusti(testo: str | None) -> str:
    ""

    global _VARIANTI
    if _VARIANTI is None:
        _VARIANTI = _json(NOMI_GIUSTI, {}).get("varianti") or {}
    t = testo or ""
    for sbagliato, giusto in _VARIANTI.items():
        for forma in (sbagliato, sbagliato.lower(), sbagliato.upper()):
            t = re.sub(rf"\b{re.escape(forma)}\b", giusto, t)
    return t


def _titolo(titolo: str | None, data: str | None) -> str:
    ""
    t = _nomi_giusti((titolo or "").strip())
    m = _TESTA_TITOLO.match(t)
    if m and data and data[5:7] == m.group(1) and data[8:10] == m.group(2):
        t = t[m.end() :]
    return t or L("Registrazione senza titolo", "Untitled recording")


def _contesto(c: dict | None) -> str:
    ""
    c = c or {}
    pezzi = []
    eventi = []
    for e in c.get("eventi") or []:
        e = (e or "").strip()
        if e and e not in eventi:
            eventi.append(e)
    if eventi:
        dentro = ", ".join(virgolette(e) for e in eventi[:3])
        altri = len(eventi) - 3
        pezzi.append(
            L(f"In calendario {dentro}", f"In calendar {dentro}")
            + (L(f" e altri {altri}", f" and {altri} more") if altri > 0 else "")
        )
    invitati = c.get("invitati") or 0
    if invitati:
        pezzi.append(
            L("1 invitato", "1 invitee")
            if invitati == 1
            else L(f"{invitati} invitati", f"{invitati} invitees")
        )
    luoghi = [x.strip() for x in c.get("luogo") or [] if x and x.strip()]
    if luoghi:
        luogo = luoghi[0]
        pezzi.append(luogo if len(luogo) <= 70 else luogo[:68].rstrip(" ,") + "…")
    if c.get("call"):
        pezzi.append(L("in call", "on a call"))
    return " · ".join(pezzi)


def _link(id_: str) -> str:
    return LINK_NOTA.format(id=id_)



_PUNTEGGI = re.compile(r"\s*\([^()]*(?<![\d.,])(?:0[.,]\d+|1[.,]00?)(?!\d)[^()]*\)")

_DUE_PUNTI = re.compile(r"\s*:(?!(?<=\d:)\d)\s*")


def _pulita(frase: str | None) -> str:
    ""
    return _DUE_PUNTI.sub(", ", _PUNTEGGI.sub("", frase or "")).strip()


def _quante(n: int, una: str, tante: str) -> str:
    return f"1 {una}" if n == 1 else f"{_n(n)} {tante}"





def _json(p: Path, vuoto):
    try:
        x = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return vuoto
    except (OSError, ValueError) as e:
        print(
            F(
                f"sb_plaud: {p.name} non si legge, {type(e).__name__}: {e}",
                f"sb_plaud: {p.name} cannot be read, {type(e).__name__}: {e}",
            ),
            file=sys.stderr,
        )
        return vuoto
    return x if isinstance(x, type(vuoto)) else vuoto


def _letture() -> dict[str, dict]:
    ""
    return {
        k: x["voci"]
        for k, x in _json(LETTURE, {}).items()
        if isinstance(x, dict) and isinstance(x.get("voci"), dict)
    }


def pl_conferme():
    ""
    from titolare import T

    f = Path(__file__).resolve().parents[1] / "plaud" / "pl_conferme.py"
    spec = importlib.util.spec_from_file_location("pl_conferme", f)
    try:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        print(
            F(
                f"sb_plaud: le risposte {T.it.di} non si leggono, {type(e).__name__}: {e}",
                f"sb_plaud: {T.en.di} answers cannot be read, {type(e).__name__}: {e}",
            ),
            file=sys.stderr,
        )
        return None
    return mod


SENZA_RISPOSTE = {"lette": False, "voci": {}, "registrazioni": frozenset(), "assenti": {}, "righe": 0, "su": 0,
                  "domande": {}, "per_id": {}}


def _al_riparo(cosa: str, fa, vuoto):
    ""
    try:
        return fa()
    except Exception as e:
        print(
            F(
                f"sb_plaud: {cosa} non si legge, {type(e).__name__}: {e}",
                f"sb_plaud: {cosa} cannot be read, {type(e).__name__}: {e}",
            ),
            file=sys.stderr,
        )
        return vuoto


def _risposte() -> dict:
    ""

    mod = pl_conferme()
    if mod is None:
        return dict(SENZA_RISPOSTE)
    righe = mod.leggi(CONFERME)
    st = mod.stato(righe)
    return {"lette": True, "voci": st["voci"], "registrazioni": st["confermate"], "assenti": st["assenti"],
            "righe": st["vive"], "su": len({f for f, _ in st["voci"]}), "domande": st["risposte"],
            "per_id": {r["id"]: r for r in righe}}


def _partite() -> set[str]:
    ""
    return {
        i
        for lt in _json(LOTTI, [])
        if isinstance(lt, dict)
        for i in lt.get("ids") or []
        if isinstance(i, str)
    }



STATI_RIGA = {
    "da fare": "grigio",
    "in parte": "grigio",
    "in lettura": "blu",
    "letta": "blu",
    "confermata": "verde",
    "solo pezzi brevi": "grigio",
}
DA_FINIRE = ("da fare", "in parte", "in lettura")


def _stato_riga(
    r: dict, registrazione: dict | None, letture: dict, risposte: dict, partite: set
) -> str:
    ""
    if r["id"] in letture:
        return "letta"
    if r["id"] in risposte["registrazioni"]:
        return "confermata"
    voci = (registrazione or {}).get("voci") or []
    if any("minuti" in v for v in voci):
        voci = [v for v in voci if (v.get("minuti") or 0) >= MINUTI_VOCE]
        tutte, senza = len(voci), sum(1 for v in voci if v.get("classe") not in ("nome", "owner"))
    else:
        tutte, senza = r.get("voci") or 0, r.get("voci_senza_nome") or 0
    if not senza:
        return "solo pezzi brevi"
    if r["id"] in partite:
        return "in lettura"
    return "in parte" if senza < tutte else "da fare"







MODULO_MODELLO_IN_ELENCO = False
VISTA_MODELLO = QUADRO.with_name("modello-vista.json")
LAVORO = QUADRO.with_name("lavoro.json")
LETTURE = QUADRO.with_name("letture-cieche.json")
CONFERME = QUADRO.with_name("conferme-owner.jsonl")
LOTTI = QUADRO.with_name("lotti.json")
ATTIVITA = QUADRO.with_name("attivita.json")
DOMANDE = QUADRO.with_name("domande.json")
TEMI = QUADRO.with_name(
    "temi.json"
)
CONTESTO = QUADRO.with_name(
    "contesto.json"
)
DOMANDE_A_VISTA = 20


ESITI = (
    "si",
    "no",
    "scelta",
    "altro",
    "rumore",
    "cameriere",
    "mista",
    "non-cera",
    "non-so",
    "testo",
)
_DA_CHI: Coppie = {
    "modello": ("dal modello", "the model"),
    "lettore": ("da chi ha letto", "whoever read it"),
    "main": ("dalle domande già scelte", "the questions already chosen"),
}
DA_CHI = scegli(_DA_CHI)
LAVORO_OBIETTIVO = 50

MINUTI_VOCE = 0.5

OWNER = dati_propri.carica("sb_plaud", "OWNER", "")

NOME_OWNER = dati_propri.carica("sb_plaud", "NOME_OWNER", "")
_TIPI_LAVORO: Coppie = {
    "tante persone": ("Tante persone", "Many people"),
    "niente in calendario": ("Niente in calendario", "Nothing in the calendar"),
    "chiamata": ("Chiamate", "Calls"),
    "evento senza invitati": ("Eventi senza invitati", "Events without invitees"),
    "calendario con invitati": ("Eventi con invitati", "Events with invitees"),
}
TIPI_LAVORO = scegli(_TIPI_LAVORO)
STORIA_BANCO = QUADRO.with_name("banco-storia.json")

_MODELLO_IN_BREVE: Coppie = {
    "testo": (
        "Prima trova dove sei tu, dal modo in cui parli e, quando c'è l'audio, dalla tua voce. Poi riunisce gli speaker in cui "
        "Plaud ha diviso una persona, mette da parte le voci di fondo e solo alla fine dà i nomi agli altri. Da solo mette un nome "
        "solo quando due prove diverse dicono la stessa cosa, il resto te lo chiede o lo lascia come ipotesi.",
        "First it finds where you are, from the way you speak and, when there is audio, from your voice. Then it reunites the "
        "speakers Plaud split one person into, sets the background voices aside and only at the end gives the names to the "
        "others. On its own it puts a name only when two different pieces of evidence say the same thing, the rest it asks you "
        "or leaves as a guess.",
    ),
}
MODELLO_IN_BREVE = scegli(_MODELLO_IN_BREVE)["testo"]


_MODELLO_PASSI: Coppie = {
    "voci": [
        (
            (
                "Dove sei tu",
                "Where you are",
            ),
            (
                "In ogni registrazione cerca lo speaker che parla come te, con i tuoi intercalari di sempre, e quello che ha "
                "la tua voce. Se nessuno ti somiglia vuol dire che non parli, come a una serata di un evento.",
                "In every recording it looks for the speaker who talks like you, with the filler words you always use, and the "
                "one with your voice. If no one resembles you, it means you aren't speaking, as can happen at an evening event.",
            ),
        ),
        (
            (
                "La stessa persona su più speaker",
                "The same person on several speakers",
            ),
            (
                "Quando Plaud divide una persona in due o tre speaker, l'impronta della voce li riunisce e prendono lo stesso nome. "
                "Vale anche per te.",
                "When Plaud splits one person into two or three speakers, the voiceprint reunites them and they take the same name. "
                "It applies to you too.",
            ),
        ),
        (
            (
                "Le voci di fondo",
                "The background voices",
            ),
            (
                "Le voci molto più basse di chi è al tavolo con te, che parlano fra loro e non con voi, restano senza nome. Chi è "
                "al telefono invece arriva a banda stretta e resta in primo piano.",
                "The voices much lower than those of the people at the table with you, who talk among themselves and not with you, "
                "stay unnamed. Someone on the phone comes through narrowband instead and stays in the foreground.",
            ),
        ),
        (
            (
                "I nomi degli altri",
                "The names of the others",
            ),
            (
                "Calendario, nomi detti nella conversazione, registrazioni dello stesso giorno. Un nome detto conta solo se è "
                "rivolto a qualcuno, non quando si parla di lui, come «il mio socio Persona Uno».",
                "Calendar, names said in the conversation, recordings from the same day. A name said counts only if it is "
                "addressed to someone, not when they are talked about, like “my partner Persona Uno”.",
            ),
        ),
        (
            (
                "Le persone che conosci già",
                "The people you already know",
            ),
            (
                "Se uno speaker non ha per niente la voce di una persona che mi hai confermato in un'altra registrazione, quel "
                "nome perde forza. Se ha la stessa voce di uno speaker che hai confermato, prende quel nome e te lo chiede.",
                "If a speaker sounds nothing like a person you confirmed to me in another recording, that name loses "
                "strength. If it has the same voice as a speaker you confirmed, it takes that name and asks you.",
            ),
        ),
        (
            (
                "Cosa ti chiede",
                "What it asks you",
            ),
            (
                "Mette un nome da solo soltanto con due prove indipendenti forti, per te il modo di parlare e la voce. Sotto, te "
                "lo chiede. I nomi deboli restano ipotesi e non te li chiede. Se l'unico indizio sono le registrazioni vicine o i "
                "temi simili, come con le persone che incontri a una cena o a un evento, scrive «non so chi è».",
                "It puts a name on its own only with two strong independent pieces of evidence, for you the way of speaking and the "
                "voice. Below that, it asks you. Weak names stay guesses and it does not ask you. If the only clue is "
                "nearby recordings or similar topics, as with the people you meet at a dinner or an event, it writes “I don't "
                "know who it is”.",
            ),
        ),
    ],
}
MODELLO_PASSI = scegli(_MODELLO_PASSI)["voci"]

_MODELLO_LIMITI: Coppie = {
    "voci": [
        (
            "Le ipotesi che restano, con il calendario o un nome detto dietro, sono ancora spesso sbagliate.",
            "The guesses that remain, with the calendar or a name said in the background, are still often wrong.",
        ),
        (
            "Una telefonata in calendario si attacca a tutte le registrazioni che la toccano, anche a quella di dopo dal vivo.",
            "A phone call in the calendar attaches to all the recordings it touches, even the next one in person.",
        ),
        (
            "La voce e il fondo si misurano solo dove c'è l'audio{audio}. Altrove contano il modo di parlare e quanto parla uno "
            "speaker.",
            "The voice and the background are measured only where there is audio{audio}. Elsewhere the way of speaking and how much "
            "a speaker talks count.",
        ),
        (
            "Le altre persone quasi mai le riconosce dal solo testo, e l'elenco dei nomi da cui sceglie va pulito.",
            "It almost never recognizes other people from the text alone, and the list of names it chooses from needs cleaning.",
        ),
    ],
}
MODELLO_LIMITI = scegli(_MODELLO_LIMITI)["voci"]



CORSIE_MODELLO = {
    "AUTO": ("proposto", "contorno"),
    "CONFERMA": ("te lo chiedo", "arancio"),
    "CONTESTO": ("ipotesi", "grigio"),
}


def _nome_voce(n: str | None) -> str:
    if not n:
        return ""
    return (
        L("Tu", "You") if n.lower() == OWNER else " ".join(w[:1].upper() + w[1:] for w in n.split())
    )


def _stessa_persona(a: str | None, b: str | None) -> bool:
    ""
    x, y = (a or "").lower().split(), (b or "").lower().split()
    if x == y:
        return True
    return len(x) > 1 and len(y) > 1 and (x[0], x[-1]) == (y[0], y[-1])


def _confronto(
    x: dict | None, y: dict, su: str | None, buone: str | None, cattive: str | None
) -> str:
    ""
    if not x:
        return ""
    if buone and cattive:

        g0, s0, g1, s1 = x[buone], x[cattive], y[buone], y[cattive]
        if (g0, s0) == (g1, s1):
            return "uguale"
        if g1 >= g0 and s1 <= s0:
            return "meglio"
        if g1 <= g0 and s1 >= s0:
            return "peggio"
        prima, dopo = g0 * (g1 + s1), g1 * (g0 + s0)
    else:
        k = buone or cattive
        prima, dopo = x[k], y[k]
        if su:
            prima, dopo = prima * y[su], dopo * x[su]
        if cattive:
            prima, dopo = dopo, prima
    return "uguale" if prima == dopo else "meglio" if dopo > prima else "peggio"


def _misure_modello(storia: list[dict], oggi: datetime.date | None = None) -> list[dict]:
    ""


    if len(storia) < 2:
        return []
    b = storia[-1]

    def su(x: dict, k: str, tot: str) -> str:
        return L(f"{_n(x[k])} su {_n(x[tot])}", f"{_n(x[k])} of {_n(x[tot])}")

    def dette(x: dict) -> str:
        g, s = x["dette_giuste"], x["dette_sbagliate"]
        return L(
            f"{_n(g)} {'giusta' if g == 1 else 'giuste'}, {_n(s)} {'sbagliata' if s == 1 else 'sbagliate'}",
            f"{_n(g)} {'right' if g == 1 else 'right'}, {_n(s)} {'wrong' if s == 1 else 'wrong'}",
        )

    def dove(x: dict) -> str:
        n, d = x["owner_dove_non_e"], x["owner_dove_non_e_detto"]
        if n == d:
            return _n(n)
        return (
            L(f"{_n(n)}, nessuna chiesta", f"{_n(n)}, none asked")
            if d == 0
            else L(
                f"{_n(n)}, {_n(d)} {'chiesta' if d == 1 else 'chieste'}",
                f"{_n(n)}, {_n(d)} {'asked' if d == 1 else 'asked'}",
            )
        )

    righe = []
    for chi, nome in (("oro", L("sulle tue conferme", "on your confirmations")), ("letture", L("sulle registrazioni lette dagli agenti", "on the recordings read by the agents")),
                      ("argento", L("sullo storico giugno-agosto", "on the June-August history"))):
        y = b.get(chi)
        if not y:
            continue
        stesse = [
            g
            for g in storia[:-1]
            if g.get(chi)
            and all(g[chi].get(k) == y.get(k) for k in ("voci_con_nome", "voci_di_owner"))
        ]
        giro = stesse[0] if stesse else {}
        x = giro.get(chi)

        def riga(
            id_: str, cosa: str, testo, esito: str, x=x, y=y, chi=chi, nome=nome, giro=giro
        ) -> None:
            prima, dopo = (
                (
                    testo(x)
                    if x
                    else L("speaker diversi, non si confronta", "different speakers, no comparison")
                ),
                testo(y),
            )
            if esito == "peggio":
                prima, dopo = L(f"{prima}, adesso {dopo}", f"{prima}, now {dopo}"), ""
            righe.append({"id": f"{chi}_{id_}", "cosa": f"{cosa}, {nome}", "prima": prima, "dopo": dopo, "esito": esito,
                          "prima_del": _quando_giro(giro.get("quando"), oggi) if x else ""})

        riga("giuste", L("Speaker col nome giusto", "Speakers with the right name"), lambda g: su(g, "giuste", "voci_con_nome"),
             _confronto(x, y, "voci_con_nome", "giuste", None))
        if "sbagliate" in y and (not x or "sbagliate" in x):
            riga("sbagliate", L("Speaker con un nome sbagliato, anche fra le ipotesi", "Speakers with a wrong name, even among the guesses"),
                 lambda g: su(g, "sbagliate", "voci_con_nome"), _confronto(x, y, "voci_con_nome", None, "sbagliate"))
        if chi != "argento":
            riga("dette", L("Quello che ti chiede o mette da solo", "What it asks you or sets on its own"), dette,
                 _confronto(x, y, None, "dette_giuste", "dette_sbagliate"))
        riga("owner", L("Tu trovato", "You found"), lambda g: su(g, "owner_trovato", "voci_di_owner"),
             _confronto(x, y, "voci_di_owner", "owner_trovato", None))
        riga(
            "owner_no",
            L("Tu messo su speaker non tuoi", "You put on speakers that aren't yours"),
            dove,
            _confronto(x, y, None, None, "owner_dove_non_e"),
        )
    return righe


def _a_te(prova: str) -> str:
    ""
    testo = prova
    return _pulita(testo)





_PROVE_EN = [
    (r"^la voce è quella di (.+?) in altre (\d+) registrazioni", r"the voice is \1's in \2 other recordings"),
    (r"^la voce è quella di (.+?) in un'altra registrazione", r"the voice is \1's in another recording"),
    (r"^somiglianza con la voce di (.+?) (\d)", r"similarity to \1's voice \2"),
    (r"^somiglianza del trascritto ([\d.,]+) con le sue altre (\d+) registrazioni",
     r"transcript similarity \1 with their other \2 recordings"),
    (r"^voce lontana per tutto il tempo", "far-off voice the whole time"),
    (r"^voce lontana per (?:il |l')(\d+)% del tempo", r"far-off voice for \1% of the time"),
    (r"^pezzi corti di altre voci, come quelli che chiudevi con «R»",
     "short pieces of other voices, like the ones you closed with “R”"),
    (r"^parla nel trascritto (\w+) allineato ", r"speaks in the aligned \1 transcript "),
    (r"parole di questa voce dette da (.+?) nello stesso istante", r"words of this voice said by \1 at the same moment"),
    (r"^chiamata (.+?) a due di durata simile, l'altra voce è ", r"two-person \1 call of similar length, the other voice is "),
    (r"^chiamata (.+?) delle (\d+:\d+)", r"\1 call at \2"),
    (r", durata simile alla registrazione", ", similar length to the recording"),
    (r" \(gruppo\)", " (group)"),
]


def _prova_en(prova: str) -> str:
    ""
    out = prova or ""
    for a, b in _PROVE_EN:
        out = re.sub(a, b, out)
    return _pulita(out)






SOGLIA_TUA_VOCE = 0.70


def _segni(v: dict) -> list[str]:
    out = []
    su = v.get("suono") or {}
    if v.get("tipo") == "fondo":
        out.append(L("voce di fondo", "background voice"))
    elif v.get("tipo") == "mista":
        out.append(L("più persone in questo speaker", "several people in this speaker"))
    if v.get("gruppo"):
        altre = [g for g in v["gruppo"] if g != v.get("slot")]
        out.append(L("stessa persona di ", "same person as ") + L(" e ", " and ").join(altre))
    c = su.get("owner_coseno")
    if c is not None and c >= SOGLIA_TUA_VOCE:
        out.append(L("ha la tua voce", "has your voice"))
    elif c is not None and c >= 0.45:
        out.append(L("voce vicina alla tua", "voice close to yours"))
    if (v.get("stile_p") or 0) >= 0.5:
        out.append(
            L(
                f"parla come te, {round(100 * v['stile_p'])} su 100",
                f"talks like you, {round(100 * v['stile_p'])} out of 100",
            )
        )
    if (su.get("telefono") or 0) >= 0.5:
        out.append(L("al telefono", "on the phone"))
    return out



NON_PERSONE = ("rumore", "cameriere")



CERTEZZE = {"sicuro": ("letto, sicuro", "blu"), "probabile": ("letto, forse", "blu-tenue")}


def _ipotesi_lettore(chi: str | None) -> str:
    ""

    t = " ".join((chi or "").split())
    if (
        not t
        or (OWNER and OWNER in t.lower())
        or re.search(r"\b(e|più|piu|vari|mist|sconosciut|non so|nessun)\b", t.lower().split("(")[0])
    ):
        return ""
    m = re.search(r"probabilmente\s+([A-ZÀ-Ý][\wà-ÿ'’-]+(?:\s+[A-ZÀ-Ý][\wà-ÿ'’-]+)+)", t)
    if m:
        return m.group(1)
    testa = t.split("(")[0].split(",")[0].strip()

    m = re.match(r"[A-ZÀ-Ý][\wà-ÿ'’-]+(\s+[A-ZÀ-Ý][\wà-ÿ'’-]+){0,2}(?=\s|$)", testa)
    return m.group(0) if m else ""


def _perche_non_so(v: dict, owner_altrove: list[str]) -> str:
    ""
    c = (v.get("suono") or {}).get("owner_coseno")
    if (c is None or c < 0.45) and (v.get("stile_p") or 0) < 0.5:
        return ""
    if v.get("tipo") == "mista":
        return L(
            "Potresti essere tu, ma ci sono altre persone nello stesso speaker",
            "It could be you, but there are other people in the same speaker",
        )
    if owner_altrove:
        return L(
            f"Un po' ti somiglia, e qui sei già su {' e '.join(owner_altrove)}",
            f"A bit like you, and here you're already on {' e '.join(owner_altrove)}",
        )
    return L(
        "Un po' ti somiglia, ma da solo non basta per dire che sei tu",
        "A bit like you, but on its own that's not enough to say it's you",
    )


def _voce_modello(
    v: dict,
    lettura: dict | None = None,
    owner: dict | None = None,
    owner_altrove: list[str] | None = None,
    assenti: set[str] | frozenset[str] = frozenset(),
    ritirata: bool = False,
) -> dict:
    ""


    slot = v.get("slot") or ""
    segni = _segni(v)



    perche = [
        L(p, _prova_en(g))
        for g, p in [(g, _a_te(g)) for g in (v.get("perche") or []) if g][:2]
        if not p.startswith(
            (
                "parla come te",
                "somiglianza con la tua voce",
                f"talks like {_titolare.T.en.nome} in the text",
                f"similarity to {_titolare.T.en.di} voice",
            )
        )
    ]
    np_ = (v.get("nome") or "").lower() in NON_PERSONE
    fondo = v.get("tipo") == "fondo" and not np_
    nome = "" if fondo else (v.get("nome") or "")
    if ritirata:
        nome, corsia, tinta = "", "non so chi è", "grigio"
        perche = [
            L(
                "Hai annullato la risposta, il nome si rifà al prossimo giro",
                "You cancelled the answer, the name is redone at the next round",
            )
        ]
    elif v.get("confermato"):
        corsia, tinta = "confermata da te", "verde"
        perche = []
    elif np_:
        corsia, tinta = CORSIE_MODELLO["CONFERMA"]
    elif fondo:
        corsia, tinta = "voce di fondo", "grigio"
    elif not nome:
        corsia, tinta = "non so chi è", "grigio"
    else:
        corsia, tinta = CORSIE_MODELLO.get(v.get("lane") or "", ("ipotesi", "grigio"))

    owner = owner or {}
    esclusi = [*(owner.get("non_e") or []), *assenti]
    if (
        owner.get("voce_mista")
        and L("più persone in questo speaker", "several people in this speaker") not in segni
    ):
        segni.append(L("più persone in questo speaker", "several people in this speaker"))
    letto, certezza = (lettura or {}).get("nome"), (lettura or {}).get("certezza")
    if any(_stessa_persona(letto, e) for e in esclusi):
        letto = None
    if owner.get("nome") or owner.get("non_persona"):
        nome = owner.get("nome") or owner["non_persona"]
        corsia, tinta, perche = "confermata da te", "verde", []
    elif corsia != "confermata da te":

        if any(_stessa_persona(nome, e) for e in esclusi):
            nome, corsia, tinta, perche = "", "non so chi è", "grigio", []


        if (
            letto
            and certezza in CERTEZZE
            and corsia in ("non so chi è", "te lo chiedo", "proposto", "ipotesi")
        ):
            altro = nome if not _stessa_persona(nome, letto) else ""
            nome = letto
            corsia, tinta = CERTEZZE[certezza]

            perche = (
                [L(f"il modello dice {_nome_voce(altro)}", f"the model says {_nome_voce(altro)}")]
                if altro
                else []
            )
        elif (
            not letto
            and corsia == "ipotesi"
            and (chi := _ipotesi_lettore((lettura or {}).get("chi_lettore")))
            and not _stessa_persona(nome, chi)
        ):


            altro = nome
            nome, corsia, tinta = "", "non so chi è", "grigio"
            perche = [L(f"chi ha letto pensa a {chi}", f"the reader thinks of {chi}")] + (
                [L(f"il modello dice {_nome_voce(altro)}", f"the model says {_nome_voce(altro)}")]
                if altro
                else []
            )
        elif letto and certezza in CERTEZZE and not _stessa_persona(nome, letto):
            perche.append(
                L(
                    f"chi ha letto dice {_nome_voce(letto)}, {certezza}",
                    f"the reader says {_nome_voce(letto)}, {certezza}",
                )
            )
        elif letto and not _stessa_persona(nome, letto):
            chi = (
                L("a te", "to you")
                if _nome_voce(letto) == L("Tu", "You")
                else L(f"a {_nome_voce(letto)}", f"to {_nome_voce(letto)}")
            )
            perche.append(
                L(
                    f"chi ha letto pensa {chi}, senza esserne sicuro",
                    f"the reader thinks {chi}, without being sure",
                )
            )
        if (
            corsia == "non so chi è"
            and not letto
            and (chi := _ipotesi_lettore((lettura or {}).get("chi_lettore")))
            and not any(_stessa_persona(chi, e) for e in esclusi)
            and not any(p.startswith(L("chi ha letto", "the reader")) for p in perche)
        ):


            perche.insert(0, L(f"chi ha letto pensa a {chi}", f"the reader thinks of {chi}"))
        if corsia == "ipotesi" and nome:


            perche = [
                L(
                    f"il modello azzarda {_nome_voce(nome)}",
                    f"the model ventures {_nome_voce(nome)}",
                )
            ] + perche
            nome, corsia, tinta = "", "non so chi è", "grigio"
        if corsia == "non so chi è" and (motivo := _perche_non_so(v, owner_altrove or [])):
            perche.insert(0, motivo)
    if corsia == "voce di fondo":
        segni = [
            x for x in segni if x not in ("voce di fondo", "background voice")
        ]
    minuti = (
        L("meno di un minuto", "less than a minute")
        if (v.get("minuti") or 0) < 1
        else _durata(v.get("minuti"))
    )
    return {"id": slot, "speaker": slot, "minuti": minuti, "nome": _nome_voce(nome), "corsia": corsia, "tinta": tinta,
            "perche": " · ".join(perche), "segni": segni, "nome_pieno": _nome_pieno(nome)}







_GRADI_A_VISTA: dict[str, tuple[str, str]] | None = None


def _corsia_a_vista(corsia: str) -> str:
    ""
    global _GRADI_A_VISTA
    if _GRADI_A_VISTA is None:
        try:
            import sb_audio_testi as T

            _GRADI_A_VISTA = {T.TESTI[k][0]: T.TESTI[k] for k in T.GRADI.values() if k in T.TESTI}

        except Exception:  # noqa: BLE001
            _GRADI_A_VISTA = {}
    coppia = _GRADI_A_VISTA.get(corsia)
    if not coppia:
        return corsia

    it, en = coppia
    return L(it, en)


def _nome_pieno(nome: str | None) -> str:
    ""
    if not nome:
        return ""
    return NOME_OWNER if nome.lower() == OWNER else _nome_voce(nome)


def chiave_voce(file_id: str, slot: str) -> str:
    ""
    return f"v-{file_id[:8]}-{slot.replace(' ', '').lower()}"



AZIONI_CON_NOME = ["si", "no", "altro", "non-cera", "mista", "rumore"]
AZIONI_SENZA_NOME = ["io", "altro", "mista", "rumore"]


def _voce_risposta(file_id: str, v: dict, letture: dict, risposte: dict, tu: list[str]) -> dict:
    slot = v.get("slot") or ""
    owner = risposte["voci"].get((file_id, slot)) or {}
    detta = owner.get("nome") or owner.get("non_persona")
    out = _voce_modello(
        v,
        (letture.get(file_id) or {}).get(slot),
        owner,
        [s for s in tu if s != slot],
        set(risposte["assenti"].get(file_id) or {}),
        ritirata=bool(v.get("confermato") and risposte["lette"] and not detta),
    )
    return {**out, **_azioni_voce(file_id, slot, out, risposte)}


def _azioni_voce(file_id: str, slot: str, voce: dict, risposte: dict) -> dict:
    ""

    chiave = chiave_voce(file_id, slot)
    per_id = risposte.get("per_id") or {}
    da_qui = [
        i
        for i in (risposte.get("domande") or {}).get(chiave) or []
        if (per_id.get(i) or {}).get("via") == "app"
    ]
    if not risposte.get("lette"):
        azioni: list[str] = []
    elif voce["corsia"] == "confermata da te":
        azioni = []
    elif voce["nome"]:
        azioni = list(AZIONI_CON_NOME)
    else:
        azioni = list(AZIONI_SENZA_NOME)
    return {"file_id": file_id, "chiave": chiave, "azioni": azioni, "annullabile": bool(da_qui)}


def _siete_in_due(voci: list[dict]) -> None:
    ""


    persone = [
        v
        for v in voci
        if v["corsia"] not in ("voce di fondo",) and v["nome"].lower() not in NON_PERSONE
    ]
    if len(persone) != 2 or any(
        v["nome"] == L("Tu", "You") and v["corsia"] == "confermata da te" for v in voci
    ):
        return
    for a, b in ((persone[0], persone[1]), (persone[1], persone[0])):
        sicuro = b["corsia"] in ("confermata da te", "letto, sicuro")
        if (
            not sicuro
            or not b["nome"]
            or b["nome"] == L("Tu", "You")
            or a["corsia"] == "confermata da te"
        ):
            continue
        if L("più persone in questo speaker", "several people in this speaker") in a["segni"]:
            continue
        if a["nome"] in ("", L("Tu", "You")):
            if not a["nome"]:
                a.update(nome=L("Tu", "You"), nome_pieno=NOME_OWNER, corsia="proposto", tinta="contorno",
                         azioni=list(AZIONI_CON_NOME))
            motivo = L(
                f"siete in due e l'altro è {b['nome']}",
                f"there are two of you and the other is {b['nome']}",
            )
            a["perche"] = " · ".join(
                x
                for x in (motivo, a["perche"])
                if x and not x.startswith(L("Un po' ti somiglia", "A bit like you"))
            )


def _testa(lavoro: dict | None, domande: dict | None) -> dict | None:
    ""

    if not lavoro:
        return None
    t = lavoro.get("totali_registrazioni") or {}
    chiuse = lavoro.get("chiuse_n", 0)
    lette = (t.get("letta") or 0) + (t.get("confermata") or 0)
    pezzi = [
        (
            "chiuse",
            L("con un nome su ogni speaker", "with a name on every speaker"),
            chiuse,
            "forte",
        ),
        (
            "lette",
            L("lette, con qualche nome da dare", "read, with some names still to give"),
            max(0, lette - chiuse),
            "blu",
        ),
        (
            "plaud",
            L("nomi su Plaud, non rilette", "names on Plaud, not re-read"),
            t.get("nomi su Plaud") or 0,
            "grigio",
        ),
        (
            "da_leggere",
            L("ancora da leggere", "still to read"),
            (t.get("in parte") or 0) + (t.get("da fare") or 0),
            "grigio-chiaro",
        ),
        ("vuote", L("senza voci", "no speakers"), t.get("vuota") or 0, "vuoto"),
    ]
    totale = sum(x[2] for x in pezzi)
    aperte = (domande or {}).get("totale") or 0
    giro = min(DOMANDE_A_VISTA, aperte)
    frase = L(
        f"{_quante(chiuse, 'registrazione ha', 'registrazioni hanno')} un nome su ogni speaker, su {_n(totale)}. "
        f"Altre {_n(max(0, lette - chiuse))} sono lette e aspettano qualche nome.",
        f"{_quante(chiuse, 'recording has', 'recordings have')} a name on every speaker, of {_n(totale)}. "
        f"Another {_n(max(0, lette - chiuse))} are read and waiting for some names.",
    )
    return {
        "frase": frase,
        "totale": totale,
        "pezzi": [
            {"id": i, "etichetta": e, "n": n, "cifra": _n(n), "tinta": c} for i, e, n, c in pezzi
        ],
        "domande": giro,
        "domande_frase": (
            L(
                f"{_quante(giro, 'domanda', 'domande')} per te",
                f"{_quante(giro, 'question', 'questions')} for you",
            )
            if giro
            else L("Nessuna domanda per te", "No questions for you")
        ),
        "domande_in_tutto": L(
            f"Ne restano {_n(aperte)}, te ne arrivano {_n(giro)} alla volta",
            f"{_n(aperte)} remain, {_n(giro)} reach you at a time",
        )
        if aperte > giro
        else "",
    }


_GIORNI_SETTIMANA: Coppie = {

    "voci": tuple(zip(sb_forma.calendario("it")["giorni"], sb_forma.calendario("en")["giorni"]))
}
GIORNI_SETTIMANA = scegli(_GIORNI_SETTIMANA)["voci"]
GIORNI_SETTIMANA_EN = scegli(_GIORNI_SETTIMANA, "en")["voci"]


def _quando_registrazione(inizio: str | None, minuti: float | None) -> str:
    ""
    try:
        t = datetime.datetime.fromisoformat(inizio or "")
    except ValueError:
        return ""

    giorno = L(
        f"{GIORNI_SETTIMANA[t.weekday()]} {t.day} {MESI_INTERI[t.month - 1]} {t.year}",
        f"{GIORNI_SETTIMANA_EN[t.weekday()]}, {MESI_INTERI_EN[t.month - 1]} {t.day}, {t.year}",
    )
    giorno = giorno[:1].upper() + giorno[1:]
    if "T" not in (inizio or ""):
        return giorno
    fine = t + datetime.timedelta(minutes=minuti or 0)
    if not minuti or fine.date() != t.date():
        return L(
            f"{giorno}, dalle {t.hour}:{t.minute:02d}", f"{giorno}, from {t.hour}:{t.minute:02d}"
        )
    return L(
        f"{giorno}, dalle {t.hour}:{t.minute:02d} alle {fine.hour}:{fine.minute:02d}",
        f"{giorno}, from {t.hour}:{t.minute:02d} to {fine.hour}:{fine.minute:02d}",
    )


def _riga_giornata(e: dict) -> dict:
    testo = virgolette(e.get("titolo") or "")
    if e.get("luogo"):
        testo += f", {e['luogo']}"
    elif e.get("call"):
        testo += L(", in call", ", on a call")
    return {"ora": e.get("ora") or "", "testo": testo, "durante": bool(e.get("durante"))}


def _ricordo(rq: dict | None, tema: str, ctx: dict | None) -> dict:
    ""

    rq, ctx = rq or {}, ctx or {}
    giornata = [_riga_giornata(e) for e in ctx.get("giornata") or []]
    periodo = ctx.get("periodo") or []
    v = ctx.get("viaggio") or {}
    viaggio = ""
    if v.get("titolo"):
        g = datetime.date.fromisoformat(v["giorno"]) if v.get("giorno") else None
        stesso = g is not None and (rq.get("inizio") or "")[:10] == v["giorno"]
        quando = (
            L(f"alle {v.get('ora')}", f"at {v.get('ora')}")
            if stesso
            else (
                L(
                    f"il {g.day}/{g.month:02d} alle {v.get('ora')}",
                    f"on {g.day}/{g.month:02d} at {v.get('ora')}",
                )
                if g
                else ""
            )
        )
        viaggio = L(
            f"Ultimo spostamento in calendario {quando}, «{v['titolo']}»",
            f"Last trip in the calendar {quando}, “{v['titolo']}”",
        ).replace("  ", " ")
    return {
        "quando": _quando_registrazione(rq.get("inizio"), rq.get("durata_min")),
        "dove": _nomi_giusti(tema),
        "giornata": giornata,
        "periodo": (
            L("In quei giorni ", "In those days ") + ", ".join(virgolette(x) for x in periodo)
        )
        if periodo
        else "",
        "viaggio": viaggio,
    }


def _modello(
    letture: dict, risposte: dict, oggi: datetime.date | None = None, q: dict | None = None
) -> dict | None:
    ""
    try:
        vista = json.loads(VISTA_MODELLO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    storia = _json(STORIA_BANCO, [])
    per_id = {r.get("id"): r for r in (q or {}).get("registrazioni") or []}
    temi = _al_riparo(
        "temi.json",
        lambda: {x["id"]: x.get("tema") or "" for x in _json(TEMI, {}).get("temi") or []},
        {},
    )
    contesti = _al_riparo(
        "contesto.json", lambda: _json(CONTESTO, {}).get("registrazioni") or {}, {}
    )
    regs = []
    for r in vista.get("registrazioni") or []:
        voci = r.get("voci") or []
        tu = [v.get("slot") or "" for v in voci if v.get("nome") == OWNER]
        righe = [_voce_risposta(r["id"], v, letture, risposte, tu) for v in voci]
        _siete_in_due(righe)
        for x in righe:
            x["corsia"] = _corsia_a_vista(x["corsia"])
        regs.append({"id": r["id"], "titolo": _titolo(r.get("titolo"), r.get("data")), "data": _giorno(r.get("data")),
                     "link": _link(r["id"]), "voci": righe,
                     "ricordo": _ricordo(per_id.get(r["id"]), temi.get(r["id"]) or "", contesti.get(r["id"]))})
    audio = vista.get("con_audio")
    quante = (
        L(
            f", oggi su {_quante(audio, 'registrazione', 'registrazioni')}",
            f", today over {_quante(audio, 'recording', 'recordings')}",
        )
        if isinstance(audio, int)
        else ""
    )
    return {"in_breve": MODELLO_IN_BREVE, "aggiornato": L(f"Giudizio {_di_quando(vista.get('generato'), oggi)}", f"Judgment {_di_quando(vista.get('generato'), oggi)}"),
            "passi": [{"n": i + 1, "passo": a, "dettaglio": b} for i, (a, b) in enumerate(MODELLO_PASSI)],
            "misure": _misure_modello(storia, oggi), "limiti": [x.replace("{audio}", quante) for x in MODELLO_LIMITI],
            "registrazioni": regs}


def _in_breve_lavoro(w: dict, fatto: dict, tutte: int, da_fare: int) -> str:
    ""

    t = w.get("totali") or {}
    fatte = (t.get("letta") or 0) + (t.get("confermata") or 0)
    parte = t.get("in parte") or 0
    nomi = L(
        f"{_n(t.get('nomi su Plaud'))} hanno un nome su ogni speaker e {_n(parte)} solo su alcuni",
        f"{_n(t.get('nomi su Plaud'))} have a name on every speaker and {_n(parte)} only on some",
    )
    if not isinstance(w.get("in_lettura"), int) or not isinstance(w.get("chiuse"), int):
        giri = -(-da_fare // LAVORO_OBIETTIVO)
        return L(
            f"Su {_n(tutte)} registrazioni, {nomi}. {_n(fatte)} le abbiamo lette o confermate. Ne restano {_n(da_fare)} da "
            f"finire, cioè {_n(giri)} giri da {LAVORO_OBIETTIVO}.",
            f"Of {_n(tutte)} recordings, {nomi}. {_n(fatte)} we have read or confirmed. {_n(da_fare)} remain to "
            f"finish, that is {_n(giri)} rounds of {LAVORO_OBIETTIVO}.",
        )
    in_lettura, chiuse = w["in_lettura"], w["chiuse"]
    frasi = [
        L(
            f"Su {_n(tutte)} registrazioni ne abbiamo lette o confermate {_n(fatte)}",
            f"Of {_n(tutte)} recordings we have read or confirmed {_n(fatte)}",
        )
        + (
            L(
                f", {_n(fatto['minuti_fatti'])} minuti su {_n(fatto['minuti'])}",
                f", {_n(fatto['minuti_fatti'])} minutes of {_n(fatto['minuti'])}",
            )
            if fatto["minuti"]
            else ""
        )
        + L(
            f". Di quelle lette, {_quante(chiuse, 'è chiusa', 'sono chiuse')}.",
            f". Of the read ones, {_quante(chiuse, 'is closed', 'are closed')}.",
        )
    ]
    if fatto["nomi"]:
        frasi.append(
            L(
                f"Chi le ha lette ha dato un nome a {_n(fatto['nomi'])} speaker che non sei tu, "
                f"{_quante(fatto['persone'], 'persona', 'persone diverse')}.",
                f"Whoever read them gave a name to {_n(fatto['nomi'])} speakers who aren't you, "
                f"{_quante(fatto['persone'], 'person', 'different people')}.",
            )
        )
    resto = max(0, da_fare - in_lettura)
    giri = -(-resto // LAVORO_OBIETTIVO)
    frasi.append(L(f"Ne restano {_n(da_fare)} da finire.", f"{_n(da_fare)} remain to finish."))
    if in_lettura:
        minuti = fatto["minuti_in_lettura"]
        frasi.append(
            L(
                f"{_quante(in_lettura, 'è', 'sono')} in coda o in lettura",
                f"{_quante(in_lettura, 'is', 'are')} queued or being read",
            )
            + (L(f", {_n(minuti)} minuti", f", {_n(minuti)} minutes") if minuti else "")
            + L(
                f", le altre {_n(resto)} vogliono {_quante(giri, 'giro', 'giri')} da {LAVORO_OBIETTIVO}.",
                f", the other {_n(resto)} need {_quante(giri, 'round', 'rounds')} of {LAVORO_OBIETTIVO}.",
            )
        )
    else:
        frasi.append(
            L(
                f"Vogliono {_quante(giri, 'giro', 'giri')} da {LAVORO_OBIETTIVO}.",
                f"They need {_quante(giri, 'round', 'rounds')} of {LAVORO_OBIETTIVO}.",
            )
        )




    sp = w.get("su_plaud")
    if isinstance(sp, dict):
        frasi.append(
            L(
                f"Sull'app di Plaud {_n(sp.get('tutte'))} hanno un nome su ogni speaker e {_n(sp.get('alcune'))} solo su alcuni.",
                f"On the Plaud app {_n(sp.get('tutte'))} have a name on every speaker and {_n(sp.get('alcune'))} only on some.",
            )
        )
    return " ".join(frasi)


def _fatto(q: dict, w: dict, letture: dict, risposte: dict) -> dict:
    ""

    regs = [r for r in q.get("registrazioni") or [] if r.get("id")]
    minuti = {r["id"]: r.get("durata_min") or 0 for r in regs}
    contate = {r["id"] for r in regs if not r.get("sostituita_da")}
    m = w.get("minuti") if isinstance(w.get("minuti"), dict) else {}
    fatte = {i for i in set(letture) | set(risposte["registrazioni"]) if i in minuti}
    partite = (
        {i for i in _partite() if i in contate} - set(letture) - set(risposte["registrazioni"])
    )
    t = w.get("totali") or {}
    nomi = [
        (i, s, v["nome"])
        for i, voci in letture.items()
        for s, v in voci.items()
        if isinstance(v, dict)
        and v.get("nome")
        and v.get("tipo") != "owner"
        and v["nome"].lower() != OWNER
    ]
    voce = {
        (r["id"], v.get("voce")): v.get("minuti") or 0 for r in regs for v in r.get("voci") or []
    }
    return {
        "minuti": round(sum(m.get(k) or 0 for k in t) if m else sum(minuti[i] for i in contate | fatte)),
        "minuti_fatti": round((m.get("letta") or 0) + (m.get("confermata") or 0) if m else sum(minuti[i] for i in fatte)),
        "minuti_in_lettura": round(m["in_lettura"] if "in_lettura" in m else sum(minuti[i] for i in partite)),
        "minuti_chiuse": round(m["chiuse"]) if "chiuse" in m else None,
        "in_lettura": w["in_lettura"] if isinstance(w.get("in_lettura"), int) else len(partite),
        "nomi": len(nomi),
        "persone": len({n.lower() for _, _, n in nomi}),
        "registrazioni_nomi": len({i for i, _, _ in nomi}),
        "minuti_nomi": round(sum(voce.get((i, s), 0) for i, s, _ in nomi)),
    }


def _numeri_fatto(w: dict, fatto: dict) -> list[dict]:
    ""
    t = w.get("totali") or {}
    fatte = (t.get("letta") or 0) + (t.get("confermata") or 0)
    if not (fatte or fatto["in_lettura"]):
        return []
    su = L(f" su {_n(fatto['minuti'])}", f" of {_n(fatto['minuti'])}") if fatto["minuti"] else ""
    out = [
        {"id": "fatte", "cifra": _n(fatte), "parola": L("lette o confermate", "read or confirmed"),
         "aiuto": L(f"{_n(fatto['minuti_fatti'])} minuti di registrazione{su}. Lette da noi, o con almeno una "
                  "tua risposta.", f"{_n(fatto['minuti_fatti'])} minutes of recording{su}. Read by us, or with at least one "
                  "answer from you.")}
    ]
    if isinstance(w.get("chiuse"), int):
        minuti = (
            L(f"{_n(fatto['minuti_chiuse'])} minuti. ", f"{_n(fatto['minuti_chiuse'])} minutes. ")
            if fatto["minuti_chiuse"]
            else ""
        )
        out.append({"id": "chiuse", "cifra": _n(w["chiuse"]), "parola": L("chiuse, fra quelle lette", "closed, among the read ones"),
                    "aiuto": L(f"{minuti}Ogni speaker da mezzo minuto in su ha un nome, è rumore o hai risposto tu.", f"{minuti}Every speaker from half a minute up has a name, is noise or you answered.")})
    out.append({"id": "in_lettura", "cifra": _n(fatto["in_lettura"]), "parola": L("in coda o in lettura", "queued or being read"),
                "aiuto": L(f"{_n(fatto['minuti_in_lettura'])} minuti di registrazione, partite in un giro e non ancora fra le lette.", f"{_n(fatto['minuti_in_lettura'])} minutes of recording, started in a round and not yet among the read ones.")})
    if fatto["nomi"]:
        out.append({"id": "nomi", "cifra": _n(fatto["nomi"]), "parola": L("nomi di altre persone, da chi ha letto", "names of other people, from whoever read them"),
                    "aiuto": L(f"{_quante(fatto['persone'], 'persona', 'persone diverse')} in "
                             f"{_quante(fatto['registrazioni_nomi'], 'registrazione', 'registrazioni')}, "
                             f"{_n(fatto['minuti_nomi'])} minuti di parlato.", f"{_quante(fatto['persone'], 'person', 'different people')} in "
                             f"{_quante(fatto['registrazioni_nomi'], 'recording', 'recordings')}, "
                             f"{_n(fatto['minuti_nomi'])} minutes of speech.")})
    return out


def _frase_mesi(per_mese: list[dict], tutte: int) -> str:
    ""
    anni: dict[str, dict[str, int]] = {}
    for m in per_mese:
        if m["mese"] < "2025-01":
            a = anni.setdefault(m["mese"][:4], {})
            for k, v in m.items():
                if k != "mese":
                    a[k] = a.get(k, 0) + (v or 0)
    frasi = []
    for anno in sorted(anni):
        a = anni[anno]
        n = sum(a.values())
        lette = a.get("letta", 0) + a.get("confermata", 0)
        pezzi = [
            _quante(x, una, tante)
            for x, una, tante in (
                (
                    a.get("nomi su Plaud", 0),
                    L("con un nome su ogni speaker", "with a name on every speaker"),
                    L("con un nome su ogni speaker", "with a name on every speaker"),
                ),
                (
                    a.get("in parte", 0),
                    L("con un nome su alcuni", "with a name on some"),
                    L("con un nome su alcuni", "with a name on some"),
                ),
                (
                    lette,
                    L("letta o confermata", "read or confirmed"),
                    L("lette o confermate", "read or confirmed"),
                ),
                (
                    a.get("da fare", 0),
                    L("senza nessun nome", "with no name"),
                    L("senza nessun nome", "with no name"),
                ),
                (a.get("vuota", 0), L("vuota", "empty"), L("vuote", "empty")),
            )
            if x
        ]
        dette = L(" e ", " and ").join(
            [", ".join(pezzi[:-1]), pezzi[-1]] if len(pezzi) > 1 else pezzi
        )
        frasi.append(
            L(
                f"Nel {anno} ci sono altre {_n(n)} registrazioni, {dette}.",
                f"In {anno} there are another {_n(n)} recordings, {dette}.",
            )
        )
    vuote = sum(m.get("vuota", 0) for m in per_mese if m["mese"] >= "2025-01")
    if vuote:
        frasi.append(
            L(
                f"Dal 2025 le vuote, senza nessuno speaker di almeno mezzo minuto, sono {_n(vuote)}.",
                f"Since 2025 the empty ones, with no speaker of at least half a minute, are {_n(vuote)}.",
            )
            if vuote > 1
            else L(
                "Dal 2025 una è vuota, senza nessuno speaker di almeno mezzo minuto.",
                "Since 2025 one is empty, with no speaker of at least half a minute.",
            )
        )
    senza_data = tutte - sum(v or 0 for m in per_mese for k, v in m.items() if k != "mese")
    if senza_data > 0:
        frasi.append(
            L(
                f"{_quante(senza_data, 'non ha', 'non hanno')} una data.",
                f"{_quante(senza_data, 'has no', 'have no')} date.",
            )
        )
    return " ".join(frasi)


def _mesi_di_fila(primo: str, ultimo: str) -> list[str]:
    a, m = (int(x) for x in primo.split("-"))
    out = []
    while f"{a}-{m:02d}" <= ultimo:
        out.append(f"{a}-{m:02d}")
        a, m = (a, m + 1) if m < 12 else (a + 1, 1)
    return out


def _giorni_di_fila(giorni: list[dict]) -> list[dict]:
    ""
    per = {g["giorno"]: g for g in giorni}
    try:
        primo, ultimo = (datetime.date.fromisoformat(f(per)) for f in (min, max))
    except ValueError:
        return giorni
    di_fila = [
        (primo + datetime.timedelta(days=i)).isoformat() for i in range((ultimo - primo).days + 1)
    ]
    return [per.get(g) or {"giorno": g, "partite": 0, "lette": 0} for g in di_fila]


def _lavoro(
    q: dict, letture: dict, risposte: dict, oggi: datetime.date | None = None
) -> dict | None:
    ""
    try:
        w = json.loads(LAVORO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    t = w.get("totali") or {}
    da_fare = (t.get("da fare") or 0) + (t.get("in parte") or 0)
    tutte = sum(t.values())
    fatto = _fatto(q, w, letture, risposte)
    in_breve = _in_breve_lavoro(w, fatto, tutte, da_fare)
    per_mese = w.get("per_mese") or []
    dal_2025 = {m["mese"]: m for m in per_mese if m["mese"] >= "2025-01"}
    mesi = []

    for mese in _mesi_di_fila(min(dal_2025), max(dal_2025)) if dal_2025 else []:
        m = dal_2025.get(mese) or {}
        lette = m.get("letta", 0) + m.get("confermata", 0)
        vuote = m.get("vuota", 0)
        mesi.append({"id": mese, "etichetta": _mese(mese), "nomi": m.get("nomi su Plaud", 0),
                     "in_parte": m.get("in parte", 0), "lette": lette, "da_fare": m.get("da fare", 0), "vuote": vuote,
                     "aiuto": L(f"{_mese(mese, intero=True).capitalize()}. Un nome su ogni speaker "
                              f"{_n(m.get('nomi su Plaud', 0))}, solo su alcuni {_n(m.get('in parte', 0))}, lette o "
                              f"confermate {_n(lette)}, nessun nome {_n(m.get('da fare', 0))}, vuote {_n(vuote)}.", f"{_mese(mese, intero=True).capitalize()}. A name on every speaker "
                              f"{_n(m.get('nomi su Plaud', 0))}, only on some {_n(m.get('in parte', 0))}, read or "
                              f"confirmed {_n(lette)}, no name {_n(m.get('da fare', 0))}, empty {_n(vuote)}.")})
    fatica = []
    for f in w.get("fatica") or []:
        chi = L("Tu", "You") if f["chi"] == "owner" else L("Le altre persone", "Other people")
        tipo = TIPI_LAVORO.get(f["tipo"], f["tipo"])
        n = f["giuste"] + f["sbagliate"] + f["senza_nome"]
        fatica.append({"id": f"{f['chi']}-{f['tipo']}", "chi": chi, "tipo": tipo, "giuste": f["giuste"],
                       "sbagliate": f["sbagliate"], "senza_nome": f["senza_nome"],
                       "aiuto": L(f"{chi}, {tipo.lower()}. Su {_n(n)} voci giuste {_n(f['giuste'])}, sbagliate "
                                f"{_n(f['sbagliate'])}, senza nome {_n(f['senza_nome'])}.", f"{chi}, {tipo.lower()}. Of {_n(n)} speakers right {_n(f['giuste'])}, wrong "
                                f"{_n(f['sbagliate'])}, no name {_n(f['senza_nome'])}.")})

    def somma(chi: str, k: str) -> int:
        return sum(f[k] for f in w.get("fatica") or [] if f["chi"] == chi)

    frase_fatica = ""
    if fatica:
        ns = somma("owner", "giuste") + somma("owner", "sbagliate") + somma("owner", "senza_nome")
        na = somma("altri", "giuste") + somma("altri", "sbagliate") + somma("altri", "senza_nome")
        frase_fatica = L(
            f"Su di te il modello dà il nome giusto in {_n(somma('owner', 'giuste'))} voci su {_n(ns)}. Sulle altre persone in "
            f"{_n(somma('altri', 'giuste'))} su {_n(na)}, e in {_n(somma('altri', 'senza_nome'))} non dà nessun nome.",
            f"On you the model gives the right name on {_n(somma('owner', 'giuste'))} speakers of {_n(ns)}. On other people on "
            f"{_n(somma('altri', 'giuste'))} of {_n(na)}, and on {_n(somma('altri', 'senza_nome'))} it gives no name.",
        )
    giorni = [{"id": g["giorno"], "etichetta": _giorno(g["giorno"]), "partite": g["partite"], "lette": g["lette"]}
              for g in _giorni_di_fila(w.get("per_giorno") or [])]
    prossimo = [{"id": x["id"], "titolo": _titolo(x.get("titolo"), x.get("data")), "data": _giorno(x.get("data")),
                 "tipo": TIPI_LAVORO.get(x["tipo"], x["tipo"]), "durata": _durata(x.get("minuti")),
                 "voci": x.get("voci") or 0, "link": _link(x["id"])}
                for x in (w.get("prossimo_lotto") or [])[:LAVORO_OBIETTIVO]]
    return {"in_breve": in_breve, "aggiornato": L(f"Conti {_di_quando(w.get('generato'), oggi)}", f"Counts {_di_quando(w.get('generato'), oggi)}"),
            "obiettivo": LAVORO_OBIETTIVO, "da_fare": da_fare, "mesi": mesi, "fatica": fatica, "frase_fatica": frase_fatica,
            "giorni": giorni, "prossimo": prossimo, "fatto": _numeri_fatto(w, fatto),
            "frase_mesi": _frase_mesi(per_mese, tutte),
            "totali_registrazioni": dict(t), "chiuse_n": w.get("chiuse") or 0}


def _senza_nome_per_riga(q: dict) -> dict:
    ""

    npr = q.get("nomi_per_riga")
    return npr if isinstance(npr, dict) and npr.get("pct_minuti_senza_nome") is not None else {}


def _pct_senza_nome_giro(g: dict) -> float | None:
    ""

    x = g.get("pct_minuti_senza_nome_righe")
    return x if x is not None else g.get("pct_minuti_senza_nome")


def _coppia_senza_nome(prima: dict, g: dict) -> tuple[float | None, float | None]:
    ""


    a, b = prima.get("pct_minuti_senza_nome_righe"), g.get("pct_minuti_senza_nome_righe")
    if a is not None and b is not None:
        return a, b
    return prima.get("pct_minuti_senza_nome"), g.get("pct_minuti_senza_nome")




NOTA_RIGHE = "da questo giro i minuti senza nome si contano riga per riga"


def _passaggio_alle_righe(prima: dict, g: dict) -> str:
    ""




    r = g.get("pct_minuti_senza_nome_righe")
    con_nota = NOTA_RIGHE in [p.strip().rstrip(".") for p in str(g.get("nota") or "").split("; ")]
    if not con_nota and not (r is not None and prima.get("pct_minuti_senza_nome_righe") is None):
        return ""
    frasi = [
        L(
            "Da questo giro i minuti senza nome si contano riga per riga.",
            "From this round the unnamed minutes are counted line by line.",
        )
    ]
    a, b = prima.get("pct_minuti_senza_nome"), g.get("pct_minuti_senza_nome")
    if a is not None and b is not None:
        frasi.append(
            L(
                f"Contati come prima sono il {_pct(b)}, erano il {_pct(a)}.",
                f"Counted as before they are {_pct(b)}, were {_pct(a)}.",
            )
            if a != b
            else L(
                f"Contati come prima sono il {_pct(b)}, come nel giro prima.",
                f"Counted as before they are {_pct(b)}, as in the previous round.",
            )
        )
    if r is not None:
        frasi.append(L(f"Riga per riga sono il {_pct(r)}.", f"Line by line they are {_pct(r)}."))
    return " ".join(frasi)


def _parola_piu_persone(n: float | int | None, k: float | int | None) -> str:
    ""


    nn = round(n) if isinstance(n, int | float) and not isinstance(n, bool) else 0
    kk = round(k) if isinstance(k, int | float) and not isinstance(k, bool) else 0
    if kk <= 0:
        if nn == 1:
            return L(
                "speaker con più persone, non ancora con un nome per ognuna",
                "speaker with more than one person, not yet with a name for each person",
            )
        return L(
            "speaker con più persone, nessuno ancora con un nome per ognuna",
            "speakers with more than one person, none yet with a name for each person",
        )
    if nn == 1:
        return L(
            "speaker con più persone, e ognuna ha il suo nome",
            "speaker with more than one person, and each person has a name",
        )
    if kk >= nn:
        return L(
            "speaker con più persone, tutti con un nome per ognuna",
            "speakers with more than one person, all with a name for each person",
        )
    return L(
        f"speaker con più persone, {_n(kk)} con un nome per ognuna",
        f"speakers with more than one person, {_n(kk)} with a name for each person",
    )


def _numeri(q: dict, risposte: dict) -> list[dict]:
    tot = q.get("totali") or {}
    nomi = q.get("nomi") or {}
    npr = _senza_nome_per_riga(q)
    sol = q.get("solidita") or {}
    ver = q.get("veridicita") or {}
    kb = q.get("kb") or {}
    mesi = q.get("per_mese") or []
    dal = (
        L(
            f" dal {_mese(mesi[0]['mese'], intero=True)}",
            f" since {_mese(mesi[0]['mese'], intero=True)}",
        )
        if mesi
        else ""
    )
    giuste, verificate = ver.get("giuste") or 0, ver.get("voci_verificate_da_owner") or 0
    righe, regs = risposte["righe"], risposte["su"]
    classi = {
        (r.get("id"), v.get("voce")): v.get("classe")
        for r in q.get("registrazioni") or []
        for v in r.get("voci") or []
    }
    muti = sum(1 for k in risposte["voci"] if classi.get(k) not in ("nome", "owner", None))
    senza_nome = (
        L(
            f"{_n(muti)} sono su speaker che su Plaud non hanno un nome, per questo i verificati sono meno.",
            f"{_n(muti)} are on speakers that have no name on Plaud, that's why the verified ones are fewer.",
        )
        if muti
        else L(
            "I verificati contano solo gli speaker che su Plaud hanno un nome.",
            "The verified ones count only the speakers that have a name on Plaud.",
        )
    )
    lunghe = (q.get("lunghe") or {}).get("sostituite") or 0
    doppie = ""
    if lunghe:

        doppie = (
            L(
                " Una registrazione lunga già divisa conta con le sue parti.",
                " One long recording already split counts with its parts.",
            )
            if lunghe == 1
            else L(
                f" {_n(lunghe)} registrazioni lunghe già divise contano con le loro parti.",
                f" {_n(lunghe)} long recordings already split count with their parts.",
            )
        )
    return [
        {
            "id": "registrazioni",
            "cifra": _n(tot.get("registrazioni")),
            "parola": L("registrazioni", "recordings"),
            "aiuto": L(
                f"Tutte le registrazioni Plaud lette sul Mac{dal}.{doppie}",
                f"All the Plaud recordings read on the Mac{dal}.{doppie}",
            ),
        },
        {
            "id": "ore",
            "cifra": _n(tot.get("ore")),
            "parola": L("ore registrate", "hours recorded"),

            "aiuto": L(
                f"La durata di tutte le registrazioni. Le voci ne occupano {_n(tot.get('minuti_parlato'))} minuti, il resto "
                "sono pause e silenzi.",
                f"The length of all the recordings. The speakers take up {_n(tot.get('minuti_parlato'))} minutes, the rest "
                "is pauses and silence.",
            ),
        },


        (
            {
                "id": "minuti_senza_nome",
                "cifra": _pct(npr.get("pct_minuti_senza_nome")),
                "parola": L("dei minuti senza nome", "of the minutes unnamed"),
                "aiuto": L(
                    f"{_n(npr.get('minuti_senza_nome'))} minuti su {_n(tot.get('minuti_parlato'))} hanno ancora "
                    "«Speaker 1, 2, 3». Si contano riga per riga, e contano anche le righe senza nome dentro uno "
                    "speaker che ha un nome.",
                    f"{_n(npr.get('minuti_senza_nome'))} minutes of {_n(tot.get('minuti_parlato'))} still have "
                    "“Speaker 1, 2, 3”. They are counted line by line, including the unnamed lines inside a speaker "
                    "that has a name.",
                ),
            }
            if npr
            else {
                "id": "minuti_senza_nome",
                "cifra": _pct(nomi.get("pct_minuti_senza_nome")),
                "parola": L("dei minuti senza nome", "of the minutes unnamed"),
                "aiuto": L(
                    f"{_n(nomi.get('minuti_senza_nome'))} minuti su {_n(tot.get('minuti_parlato'))} hanno ancora "
                    "«Speaker 1, 2, 3».",
                    f"{_n(nomi.get('minuti_senza_nome'))} minutes of {_n(tot.get('minuti_parlato'))} still have "
                    "“Speaker 1, 2, 3”.",
                ),
            }
        ),
        {
            "id": "voci_senza_nome",
            "cifra": _n(nomi.get("voci_senza_nome")),
            "parola": L("speaker senza nome", "unnamed speakers"),
            "aiuto": L(
                f"Gli «Speaker 1, 2, 3» ancora senza nome. Sono {_n(nomi.get('voci_senza_nome'))} su "
                f"{_n(tot.get('voci'))}, e {_n(nomi.get('registrazioni_senza_nessun_nome'))} registrazioni non hanno "
                "nessun nome.",
                f"Speakers still labeled “Speaker 1, 2, 3”, without a name. There are "
                f"{_n(nomi.get('voci_senza_nome'))} of {_n(tot.get('voci'))}, and "
                f"{_n(nomi.get('registrazioni_senza_nessun_nome'))} recordings have no name at all.",
            ),
        },


        *(
            [
                {
                    "id": "speaker_piu_persone",
                    "cifra": _n(npr.get("voci_con_piu_persone")),
                    "parola": _parola_piu_persone(
                        npr.get("voci_con_piu_persone"), npr.get("voci_con_un_nome_per_ognuna")
                    ),
                    "aiuto": L(
                        "Speaker in cui le righe portano i nomi di persone diverse, o un nome e righe senza nome per "
                        "almeno mezzo minuto.",
                        "Speakers whose lines carry the names of different people, or a name and unnamed lines for at "
                        "least half a minute.",
                    ),
                }
            ]
            if npr
            and isinstance(npr.get("voci_con_piu_persone"), int | float)
            and npr["voci_con_piu_persone"] >= 1
            else []
        ),
        {
            "id": "solidi",
            "cifra": _pct(sol.get("pct_solidi_sui_nominati")),
            "parola": L("dei nomi è solido", "of the names is solid"),
            "aiuto": L(
                "Minuti con un nome confermato da te o sostenuto da due prove indipendenti, sui minuti che hanno "
                "un nome.",
                "Minutes with a name confirmed by you or supported by two independent pieces of evidence, out of "
                "the minutes that have a name.",
            ),
        },
        {
            "id": "sospetti",
            "cifra": _pct(sol.get("pct_sospetti_sui_nominati")),
            "parola": L("dei nomi è sospetto", "of the names is suspect"),
            "aiuto": L(
                "Minuti con un nome che ha almeno un segnale contro, o che hai smentito, sui minuti che hanno un "
                "nome.",
                "Minutes with a name that has at least one signal against, or that you denied, out of the minutes "
                "that have a name.",
            ),
        },
        {
            "id": "veridicita",
            "cifra": L(f"{giuste} su {verificate}", f"{giuste} of {verificate}"),
            "parola": L(
                "giusti fra gli speaker che hai verificato", "right among the speakers you verified"
            ),
            "aiuto": L(
                f"Solo dove hai detto tu chi è, {verificate} speaker. Sotto le 50 verifiche è un segnale e non "
                "una misura.",
                f"Only where you said who it is, {verificate} speakers. Below 50 verifications it is a signal and "
                "not a measure.",
            ),
            "segnale": True,
        },
        *(
            [
                {
                    "id": "risposte",
                    "cifra": _n(righe),
                    "parola": L("risposta tua", "your answer")
                    if righe == 1
                    else L("risposte tue", "your answers"),
                    "aiuto": L(
                        f"Hai detto chi è uno speaker, o chi non è, su {_quante(regs, 'registrazione', 'registrazioni')}. "
                        f"{senza_nome}",
                        f"You said who a speaker is, or who it isn't, on {_quante(regs, 'recording', 'recordings')}. "
                        f"{senza_nome}",
                    ),
                }
            ]
            if righe
            else []
        ),
        {
            "id": "fuori_kb",
            "cifra": _n(kb.get("registrazioni_fuori")),
            "parola": L("fuori dalla base di conoscenza", "outside the knowledge base"),
            "aiuto": L(
                f"{_n(kb.get('ore_fuori'))} ore di registrazioni di cui la base di conoscenza non ha fatti. "
                f"L'ultima entrata è del {_giorno(kb.get('ultima_registrazione_nel_kb'))}.",
                f"{_n(kb.get('ore_fuori'))} hours of recordings the knowledge base has no facts for. "
                f"The last entry is from {_giorno(kb.get('ultima_registrazione_nel_kb'))}.",
            ),
        },
    ]


def _indizi(q: dict) -> list[dict]:
    ""
    out = []
    for i, x in enumerate(q.get("indizi") or []):
        giusti, sbagliati = x.get("giusti") or 0, x.get("sbagliati") or 0
        out.append(
            {
                "id": x.get("chiave") or str(i),
                "indizio": x.get("indizio") or "",
                "perche": x.get("perche_partenza") or "",
                "partenza": _pct(100 * (x.get("partenza") or 0)),
                "giusti": _n(giusti),
                "sbagliati": _n(sbagliati),
                "peso": _pct(100 * (x.get("punteggio") or 0)),
                "valore": x.get("punteggio") or 0,
                "verificato": bool(giusti or sbagliati),
            }
        )
    return out


def _fiducia(q: dict) -> list[dict]:
    ""
    f = q.get("fiducia_nomi") or {}
    totale = sum(v or 0 for v in f.values()) or 1
    return [
        {
            "id": str(i),
            "fascia": k,
            "speaker": f"{_n(v)} speaker",
            "frazione": round((v or 0) / totale, 4),
            "livello": i,
        }
        for i, (k, v) in enumerate(f.items())
    ]


def _livelli(q: dict) -> list[dict]:
    lv = (q.get("solidita") or {}).get("livelli") or {}
    totale = sum((lv.get(k) or {}).get("minuti") or 0 for k in LIVELLI) or 1
    out = []
    for k in LIVELLI:
        v = lv.get(k) or {}
        minuti = v.get("minuti") or 0
        voci = v.get("voci") or 0
        out.append(
            {
                "id": k.replace(" ", "_"),
                "nome": k,
                "minuti": minuti,
                "voci": voci,
                "frazione": round(minuti / totale, 4),
                "cifre": f"{_n(minuti)} min · {_n(voci)} speaker",
                "pct": _pct(100 * minuti / totale)
                if minuti / totale >= 0.01 or not minuti
                else L("meno dell'1%", "less than 1%"),
                "aiuto": AIUTO_LIVELLI[k],
            }
        )
    return out


def _mesi(q: dict) -> list[dict]:
    out = []
    for m in q.get("per_mese") or []:

        senza = (
            m.get("pct_senza_nome_righe")
            if m.get("pct_senza_nome_righe") is not None
            else m.get("pct_senza_nome")
        )
        out.append(
            {
                "id": m["mese"],
                "etichetta": _mese(m["mese"]),
                "pct_senza_nome": senza or 0,
                "pct_solidi": m.get("pct_solidi") or 0,
                "pct_letti": m.get("pct_letti") or 0,
                "aiuto": L(
                    f"{_mese(m['mese'], intero=True).capitalize()}. {_n(m.get('registrazioni'))} registrazioni, "
                    f"{_n(m.get('ore'))} ore. Senza nome su Plaud {_pct(senza)} dei minuti, solidi "
                    f"{_pct(m.get('pct_solidi'))}, letti dagli agenti con un nome {_pct(m.get('pct_letti'))}.",
                    f"{_mese(m['mese'], intero=True).capitalize()}. {_n(m.get('registrazioni'))} recordings, "
                    f"{_n(m.get('ore'))} hours. Unnamed on Plaud {_pct(senza)} of the minutes, solid "
                    f"{_pct(m.get('pct_solidi'))}, read by the agents with a name {_pct(m.get('pct_letti'))}.",
                ),
            }
        )
    return out


def _storia(q: dict, oggi: datetime.date | None = None) -> list[dict]:
    giri = list(q.get("storia") or [])
    out = []
    for i, g in enumerate(giri):
        prima = giri[i - 1] if i > 0 else None
        if prima is None:
            confronto = L("Primo giro, il punto di partenza.", "First round, the starting point.")
        else:

            pezzi = []



            apertura = _passaggio_alle_righe(prima, g)
            for chiave, nome in (
                ("pct_minuti_senza_nome", L("i minuti senza nome", "the unnamed minutes")),
                ("pct_solidi_sui_nominati", L("i solidi", "the solid ones")),
                ("pct_sospetti_sui_nominati", L("i sospetti", "the suspect ones")),
            ):


                if chiave == "pct_minuti_senza_nome":
                    if apertura:
                        continue
                    a, b = _coppia_senza_nome(prima, g)
                else:
                    a, b = prima.get(chiave), g.get(chiave)
                if a is not None and b is not None and a != b:
                    pezzi.append(
                        L(
                            f"{nome} sono il {_pct(b)}, erano il {_pct(a)}",
                            f"{nome} are {_pct(b)}, were {_pct(a)}",
                        )
                    )
            a, b = prima.get("verificate_da_owner"), g.get("verificate_da_owner")
            if a is not None and b is not None and a != b:
                pezzi.append(
                    L(
                        f"i verificati da te sono {_n(b)}, erano {_n(a)}",
                        f"the ones verified by you are {_n(b)}, were {_n(a)}",
                    )
                )

            a, b = prima.get("registrazioni_fuori_kb"), g.get("registrazioni_fuori_kb")
            if a is not None and b is not None and a != b:
                pezzi.append(
                    L(
                        f"le registrazioni fuori dalla base sono {_n(b)}, erano {_n(a)}",
                        f"the recordings outside the base are {_n(b)}, were {_n(a)}",
                    )
                )
            if pezzi:
                frasi = [
                    L(
                        f"Rispetto al giro prima {pezzi[0]}.",
                        f"Compared to the previous round {pezzi[0]}.",
                    )
                ] + [x[0].upper() + x[1:] + "." for x in pezzi[1:]]
                confronto = " ".join(frasi)
            else:
                confronto = UGUALE
            if apertura:
                confronto = apertura if confronto == UGUALE else f"{apertura} {confronto}"


        parti = [
            p for p in str(g.get("nota") or "").split("; ") if p.strip().rstrip(".") != NOTA_RIGHE
        ]
        if nota := _pulita("; ".join(parti)).rstrip("."):
            detta = L(
                f"{nota[:1].upper()}{nota[1:]}, quindi il salto è un conto corretto e non lavoro fatto.",
                f"{nota[:1].upper()}{nota[1:]}, so the jump is a corrected count and not work done.",
            )
            confronto = detta if confronto == UGUALE else f"{detta} {confronto}"
        out.append(
            {
                "id": g.get("quando") or str(i),
                "quando": _quando_giro(g.get("quando"), oggi),
                "senza_nome": _pct(_pct_senza_nome_giro(g)),
                "solidi": _pct(g.get("pct_solidi_sui_nominati")),
                "sospetti": _pct(g.get("pct_sospetti_sui_nominati")),
                "verificate": _n(g.get("verificate_da_owner")),
                "fuori": _n(g.get("registrazioni_fuori_kb")),
                "confronto": confronto,
            }
        )

    return list(reversed(out))


_UGUALE: Coppie = {"testo": ("Uguale al giro prima.", "Same as the previous round.")}
UGUALE = scegli(_UGUALE)["testo"]


def _storia_app(q: dict, oggi: datetime.date | None) -> dict:
    storia = _storia(q, oggi)
    tenuti, altri = _storia_breve(storia)
    return {"storia": tenuti, "storia_giri": len(storia), "storia_altri": altri}


def _storia_breve(storia: list[dict]) -> tuple[list[dict], str]:
    ""
    tenuti = [
        g for i, g in enumerate(storia) if i in (0, len(storia) - 1) or g["confronto"] != UGUALE
    ]
    altri = len(storia) - len(tenuti)
    if not altri:
        return tenuti, ""
    return tenuti, L(
        "E un altro giro uguale.", "And one more identical round."
    ) if altri == 1 else L(f"E altri {altri} giri uguali.", f"And {altri} more identical rounds.")


def _riga_registrazione(r: dict, stato_: str) -> dict:
    voci, senza = r.get("voci") or 0, r.get("voci_senza_nome") or 0
    indizi = [x for x in r.get("indizi") or [] if x]
    contesto = r.get("contesto") or {}
    numeri = L(
        f"{_n(r.get('minuti_senza_nome'))} min senza nome · {senza} speaker su {voci}",
        f"{_n(r.get('minuti_senza_nome'))} min unnamed · {senza} speakers of {voci}",
    )
    ora = _ora(r.get("inizio"))
    return {
        "id": r["id"],
        "titolo": _titolo(r.get("titolo"), r.get("data")),
        "data": _giorno(r.get("data")) + (L(f" alle {ora}", f" at {ora}") if ora else ""),
        "giorno": (r.get("data") or "")[:10],
        "durata": _durata(r.get("durata_min")),
        "minuti_senza_nome": round(r.get("minuti_senza_nome") or 0),
        "numeri": numeri,
        "contesto": _contesto(contesto),
        "indizi": ", ".join(indizi),

        "con_indizi": bool(contesto.get("invitati") or indizi),

        "una_voce_sola": bool(r.get("una_voce_sola")),
        "fonte": TIPI.get(r.get("tipo") or "", L("altro", "other")),
        "link": _link(r["id"]),

        "stato": stato_,
        "stato_tinta": STATI_RIGA[stato_],
    }


def _spiega_da_nominare(righe: list[dict], lavoro: dict | None) -> str:
    ""
    conta = {s: sum(1 for r in righe if r["stato"] == s) for s in STATI_RIGA}
    finire = sum(conta[s] for s in DA_FINIRE)
    if finire == len(righe) and not conta["in lettura"]:
        return ""
    frase = L(
        f"Da finire ne {'resta' if finire == 1 else 'restano'} {_n(finire)}",
        f"{_n(finire)} {'remains' if finire == 1 else 'remain'} to finish",
    )
    if lavoro:
        frase += (
            L(", come in «Il lavoro sui nomi»", ", as in “Naming work”")
            if lavoro["da_fare"] == finire
            else L(
                f", «Il lavoro sui nomi» ne conta {_n(lavoro['da_fare'])} perché è di un altro giro",
                f", “Naming work” counts {_n(lavoro['da_fare'])} because it's from another round",
            )
        )
    if conta["in lettura"]:
        frase += L(
            f", e di queste {_quante(conta['in lettura'], 'è in coda o in lettura', 'sono in coda o in lettura')}",
            f", and of these {_quante(conta['in lettura'], 'is queued or being read', 'are queued or being read')}",
        )
    fatte = conta["letta"] + conta["confermata"]
    altre = []
    if fatte:
        altre.append(
            L("1 l'abbiamo già letta o confermata", "1 we've already read or confirmed")
            if fatte == 1
            else L(
                f"{_n(fatte)} le abbiamo già lette o confermate",
                f"{_n(fatte)} we've already read or confirmed",
            )
        )
    if conta["solo pezzi brevi"]:
        altre.append(
            L(
                f"in {_n(conta['solo pezzi brevi'])} restano solo speaker sotto il mezzo minuto",
                f"in {_n(conta['solo pezzi brevi'])} only speakers under half a minute remain",
            )
        )
    return f"{frase}." + (
        L(f" Delle altre, {' e '.join(altre)}.", f" Of the others, {' and '.join(altre)}.")
        if altre
        else ""
    )


def _da_nominare(q: dict, letture: dict, risposte: dict, lavoro: dict | None) -> dict:
    per_id = {r.get("id"): r for r in q.get("registrazioni") or []}
    partite = _partite()
    righe = [
        _riga_registrazione(r, _stato_riga(r, per_id.get(r["id"]), letture, risposte, partite))
        for r in q.get("mancano") or []
        if r.get("id")
    ]

    posto = {"da fare": 0, "in parte": 0, "in lettura": 1}
    righe.sort(key=lambda r: (posto.get(r["stato"], 2), -r["minuti_senza_nome"], r["giorno"]))
    con_indizi = sum(1 for r in righe if r["con_indizi"])
    tot = (q.get("totali") or {}).get("registrazioni") or 0
    c = q.get("contesto") or {}
    nomi = q.get("nomi") or {}
    una_sola = nomi.get("registrazioni_una_voce_sola")
    frase = L(
        f"{_n(len(righe))} registrazioni hanno almeno uno speaker senza nome, {_n(con_indizi)} con un indizio da cui "
        "partire.",
        f"{_n(len(righe))} recordings have at least one unnamed speaker, {_n(con_indizi)} with a clue to start "
        "from.",
    )
    if spiega := _spiega_da_nominare(righe, lavoro):
        frase += f" {spiega}"
    frase += L(
        " In cima quelle da finire con più minuti da nominare.",
        " At the top the ones to finish with the most minutes to name.",
    )
    if una_sola:
        frase += L(
            f" In {_n(una_sola)} registrazioni, {_n(nomi.get('ore_una_voce_sola'))} ore, Plaud ha messo tutto su uno "
            "speaker solo.",
            f" In {_n(una_sola)} recordings, {_n(nomi.get('ore_una_voce_sola'))} hours, Plaud put everything on a "
            "single speaker.",
        )
    gruppi = q.get("piano_nomi") or []
    piano = [
        {
            "id": str(i),
            "gruppo": g.get("gruppo") or "",
            "come": _pulita(g.get("come")),
            "voci": _n(g.get("voci")),
            "ore": _n(g.get("ore")),
        }
        for i, g in enumerate(gruppi)
    ]
    piano_totale = {
        "voci": _n(sum(g.get("voci") or 0 for g in gruppi)),
        "ore": _n(sum(g.get("ore") or 0 for g in gruppi)),
    }
    return {
        "piano": piano,
        "piano_totale": piano_totale,
        "totale": len(righe),
        "da_finire": sum(1 for r in righe if r["stato"] in DA_FINIRE),
        "con_indizi": con_indizi,
        "frase": frase,
        "contesto": L(
            f"Il contesto ricostruito sulle {_n(tot)} registrazioni. {_n(c.get('con_evento'))} hanno un "
            f"evento in calendario a quell'ora, {_n(c.get('con_invitati'))} degli invitati, {_n(c.get('con_luogo'))} un "
            f"luogo, {_n(c.get('in_call'))} erano in call.",
            f"The context reconstructed over the {_n(tot)} recordings. {_n(c.get('con_evento'))} have a "
            f"calendar event at that time, {_n(c.get('con_invitati'))} have invitees, {_n(c.get('con_luogo'))} a "
            f"location, {_n(c.get('in_call'))} were on a call.",
        ),
        "righe": righe,
    }


def _fuori(q: dict) -> dict:
    kb = q.get("kb") or {}
    righe = []
    for r in kb.get("piu_lunghe_fuori") or []:
        if not r.get("id"):
            continue
        righe.append(
            {
                "id": r["id"],
                "titolo": _titolo(r.get("titolo"), r.get("data")),
                "data": _giorno(r.get("data")),
                "durata": _durata(r.get("durata_min")),
                "numeri": L(
                    f"{_n(r.get('minuti_senza_nome'))} min senza nome",
                    f"{_n(r.get('minuti_senza_nome'))} min unnamed",
                ),
                "contesto": _contesto(r.get("contesto")),
                "link": _link(r["id"]),
            }
        )
    return {
        "numeri": [
            {
                "id": "dentro",
                "cifra": _n(kb.get("registrazioni_con_fatti")),
                "parola": L(
                    "registrazioni con fatti nella base", "recordings with facts in the base"
                ),
                "aiuto": L(
                    "Registrazioni da cui la base di conoscenza ha già tirato fuori almeno un fatto.",
                    "Recordings the knowledge base has already pulled at least one fact from.",
                ),
            },
            {
                "id": "fuori",
                "cifra": _n(kb.get("registrazioni_fuori")),
                "parola": L("registrazioni fuori", "recordings outside"),
                "aiuto": L(
                    "Registrazioni di cui la base di conoscenza non ha nessun fatto.",
                    "Recordings the knowledge base has no fact for.",
                ),
            },
            {
                "id": "ore_fuori",
                "cifra": _n(kb.get("ore_fuori")),
                "parola": L("ore fuori", "hours outside"),
                "aiuto": L(
                    "Le ore di registrazione che la base di conoscenza non ha ancora letto.",
                    "The hours of recording the knowledge base has not read yet.",
                ),
            },
            {
                "id": "ultima",
                "cifra": _giorno(kb.get("ultima_registrazione_nel_kb")),
                "parola": L("l'ultima entrata nella base", "the last entry in the base"),
                "aiuto": L(
                    "La registrazione più recente che ha fatti nella base di conoscenza. Quelle dopo restano fuori "
                    "finché non girano gli stadi della base.",
                    "The most recent recording that has facts in the knowledge base. The later ones stay outside "
                    "until the base's stages run.",
                ),
            },
        ],
        "frase": L(
            f"La base di conoscenza ha i fatti di {_n(kb.get('registrazioni_con_fatti'))} registrazioni. Le altre "
            f"{_n(kb.get('registrazioni_fuori'))} restano fuori, e l'ultima entrata è del "
            f"{_giorno(kb.get('ultima_registrazione_nel_kb'))}.",
            f"The knowledge base has the facts of {_n(kb.get('registrazioni_con_fatti'))} recordings. The other "
            f"{_n(kb.get('registrazioni_fuori'))} stay outside, and the last entry is from "
            f"{_giorno(kb.get('ultima_registrazione_nel_kb'))}.",
        ),
        "righe": righe,
    }


def _perche(q: dict) -> dict:
    p = q.get("perche") or {}
    agg = p.get("aggiornato")
    return {
        "aggiornato": L(f"Aggiornato il {_giorno(agg)}", f"Updated on {_giorno(agg)}")
        if agg
        else "",
        "in_breve": p.get("in_breve") or "",
        "fatti": [
            {"cosa": f.get("cosa") or "", "prova": f.get("prova") or ""}
            for f in p.get("fatti") or []
            if f.get("cosa")
        ],
        "aperto": [x for x in p.get("cosa_resta_aperto") or [] if x],
        "conseguenza": p.get("conseguenza") or "",
    }


def _metodo(q: dict) -> dict:
    ""
    m = q.get("metodo") or {}
    passi = []
    for i, x in enumerate(m.get("passi") or []):
        parole = (x.get("parole") or "").strip()

        if parole and not (parole.startswith("«") or (inglese() and parole.startswith("“"))):
            parole = virgolette(parole)
        passi.append(
            {
                "id": str(x.get("n") or i + 1),
                "n": x.get("n") or i + 1,
                "passo": x.get("passo") or "",
                "parole": parole,
                "quando": x.get("quando") or "",
            }
        )
    agg = m.get("aggiornato")
    return {
        "aggiornato": L(f"Aggiornato il {_giorno(agg)}", f"Updated on {_giorno(agg)}")
        if agg
        else "",
        "in_breve": m.get("in_breve") or "",
        "passi": passi,
        "scoperte": [x for x in m.get("scoperte") or [] if x],
    }


def _attivita(q: dict) -> list[dict]:
    out = []
    for a in q.get("attivita") or []:
        stato = (a.get("stato") or "da fare").strip()
        parola, tinta = STATI_ATTIVITA.get(stato, (stato, "grigio"))
        out.append(
            {
                "id": str(a.get("n") or len(out) + 1),
                "n": a.get("n") or len(out) + 1,
                "cosa": a.get("cosa") or "",
                "stato": parola,
                "tinta": tinta,
                "quando": _giorno(a.get("quando")) if a.get("quando") else "",
                "esito": a.get("esito") or "",
            }
        )
    return out


def frase_risposta(riga: dict) -> str:
    ""
    chi = riga.get("slot") or L("lo speaker", "the speaker")

    def e(nome: str | None) -> str:
        return (
            L("sei tu", "is you") if (nome or "").lower() == OWNER else L(f"è {nome}", f"is {nome}")
        )

    if riga.get("non_so"):
        return L(f"Hai detto che non sai chi è {chi}.", f"You said you don't know who {chi} is.")
    if riga.get("non_persona") or riga.get("fondo"):
        return L(
            f"Hai detto che {chi} è {riga.get('non_persona') or 'rumore'}.",
            f"You said {chi} is {riga.get('non_persona') or 'rumore'}.",
        )
    if riga.get("nome"):
        return L(
            f"Hai detto che {chi} {e(riga['nome'])}.", f"You said that {chi} {e(riga['nome'])}."
        )
    if riga.get("voce_mista"):
        return L(
            f"Hai detto che in {chi} ci sono più persone.",
            f"You said there are several people in {chi}.",
        )
    if riga.get("non_c_era"):
        n = riga["non_c_era"]
        return (
            L("Hai detto che non c'eri.", "You said you weren't there.")
            if n.lower() == OWNER
            else L(f"Hai detto che {n} non c'era.", f"You said {n} wasn't there.")
        )
    if riga.get("non_e"):
        return L(
            f"Hai detto che {chi} non {e(riga['non_e'])}.",
            f"You said that {chi} is not {riga['non_e'] if (riga['non_e'] or '').lower() != OWNER else 'you'}.",
        )
    return L(f"Hai risposto su {chi}.", f"You answered about {chi}.")


def esiti_domanda(d: dict, non_persona) -> list[str]:
    ""

    if d.get("tipo") != "voce" or not d.get("slot"):
        return ["testo"]
    proposto = d.get("nome_proposto")
    np_ = non_persona(proposto) if proposto else None
    fuori = set()
    if not proposto:
        fuori |= {"si", "no", "non-cera"}
    if np_:
        fuori |= {"non-cera", np_}
    if not d.get("scelte"):
        fuori.add("scelta")
    fuori.add("testo")
    return [e for e in ESITI if e not in fuori]


def gia_detto(d: dict, voce: dict | None, assenti=(), stesso=_stessa_persona) -> bool:
    ""

    if any(stesso(d.get("nome_proposto"), n) for n in assenti or ()):
        return True
    if not voce:
        return False
    return bool(
        voce.get("nome")
        or voce.get("non_persona")
        or any(stesso(d.get("nome_proposto"), n) for n in voce.get("non_e") or [])
    )


def _motivo_corto(prova: str, massimo: int = 90) -> str:
    ""
    t = prova.split(" · ")[0].strip().rstrip(".")
    if len(t) <= massimo:
        return t
    return t[:massimo].rsplit(" ", 1)[0].rstrip(",;") + "…"


def _domande(risposte: dict, oggi: datetime.date | None = None) -> dict | None:
    ""

    if not DOMANDE.exists() or not risposte["lette"]:
        return None
    doc = _json(DOMANDE, {})
    non_persona = pl_conferme().non_persona
    vista = doc.get("a_vista") if isinstance(doc.get("a_vista"), int) else DOMANDE_A_VISTA
    righe, aperte, nascoste, minuti, chiusi = [], 0, 0, 0.0, 0.0
    for d in doc.get("domande") or []:
        if not (isinstance(d, dict) and d.get("id") and d.get("file_id")):
            continue
        ids = risposte["domande"].get(d["id"]) or []
        if not ids:
            if gia_detto(d, risposte["voci"].get((d["file_id"], d.get("slot"))),
                         risposte["assenti"].get(d["file_id"])):
                chiusi += d.get("minuti") or 0
                continue
            aperte += 1
            minuti += d.get("minuti") or 0

            if aperte > vista and d.get("a_vista") is not True:
                nascoste += 1
                continue
        else:
            chiusi += d.get("minuti") or 0
        ora = _ora(d.get("quando"))
        esiti = esiti_domanda(d, non_persona)
        da = L(" e ", " and ").join(DA_CHI[x] for x in d.get("da") or [] if x in DA_CHI)
        durata = (
            _durata(d.get("minuti"))
            if (d.get("minuti") or 0) >= 1
            else L("meno di un minuto", "less than a minute")
        )
        righe.append({"id": d["id"], "tipo": d.get("tipo") or "voce", "domanda": _pulita(L(d.get("domanda") or "", d.get("domanda_en") or d.get("domanda") or "")),
                      "titolo": _titolo(d.get("titolo"), d.get("quando")),
                      "data": _giorno(d.get("quando")) + (L(f" alle {ora}", f" at {ora}") if ora else ""), "speaker": d.get("slot") or "",
                      "minuti": L(f"chiude {'al massimo ' if d.get('minuti_al_massimo') else ''}{durata}", f"closes {'at most ' if d.get('minuti_al_massimo') else ''}{durata}") if d.get("minuti") else "",
                      "proposto": _nome_voce(d.get("nome_proposto")), "scelte": [_nome_voce(x) for x in d.get("scelte") or []],
                      "scena": _nomi_giusti(L(d.get("scena") or "", d.get("scena_en") or d.get("scena") or "")), "frase": d.get("frase") or "", "minuto": d.get("minuto") or "",

                      "da": (L(f"Viene {da}, {_motivo_corto(_a_te(d['prova']))}.", f"From {da}, {_motivo_corto(_prova_en(d['prova']))}.") if d.get("prova") else "") if da else "",
                      "link": d.get("link") or _link(d["file_id"]), "esiti": esiti,
                      "risposta": {"id": ids[-1], "frase": frase_risposta(risposte["per_id"].get(ids[-1]) or {})} if ids else None})

    in_tutto = (doc.get("totali") or {}).get("minuti")
    if isinstance(in_tutto, int | float):
        minuti = min(minuti, max(0, in_tutto - chiusi))
    frase = TESTI["domande_vuoto"]
    if aperte:
        mese = doc.get("mese_in_cima") or ""
        cima = (
            L(
                f"In cima quelle di {_mese(mese, intero=True)}, poi quelle che chiudono più minuti.",
                f"At the top the ones from {_mese(mese, intero=True)}, then the ones that close the most minutes.",
            )
            if mese
            else L(
                "In cima quelle che ne chiudono di più.", "At the top the ones that close the most."
            )
        )
        frase = L(
            f"{_quante(aperte, 'domanda', 'domande')}, se rispondi a tutte si chiudono fino a {_n(minuti)} minuti di "
            f"parlato. {cima}",
            f"{_quante(aperte, 'question', 'questions')}, if you answer them all up to {_n(minuti)} minutes of "
            f"speech close. {cima}",
        )
    return {"frase": frase, "totale": aperte, "righe": righe,
            "aggiornato": L(f"Domande {_di_quando(doc.get('generato'), oggi)}", f"Questions {_di_quando(doc.get('generato'), oggi)}") if doc.get("generato") else "",
            "altre": "" if not nascoste else L("Un'altra arriva via via che rispondi.", "One more arrives as you answer.") if nascoste == 1
            else L(f"Altre {_n(nascoste)} arrivano via via che rispondi.", f"Another {_n(nascoste)} arrive as you answer.")}


def _attivita_scritta(q: dict) -> str:
    ""

    if not q.get("attivita"):
        return ""
    try:
        quando = datetime.date.fromtimestamp(ATTIVITA.stat().st_mtime)
        uguale = json.loads(ATTIVITA.read_text(encoding="utf-8")) == q["attivita"]
    except (OSError, ValueError):
        return ""
    if uguale:
        return L(
            f"Scritto il {_giorno(quando.isoformat())}", f"Written on {_giorno(quando.isoformat())}"
        )
    return L(
        f"Riscritto il {_giorno(quando.isoformat())}, si vede dal prossimo giro di misura",
        f"Rewritten on {_giorno(quando.isoformat())}, it shows from the next measurement round",
    )


def stato(oggi: datetime.date | None = None, sa: set[str] | frozenset[str] = frozenset()) -> dict:
    ""
    try:
        q = json.loads(QUADRO.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {
            "ok": False,
            "errore": L(
                "Le misure dei Plaud non ci sono ancora. Nascono col primo giro di misura.",
                "The Plaud measures do not exist yet. They are born with the first measurement round.",
            ),
            "testi": TESTI,
        }
    except (OSError, ValueError) as e:

        print(
            F(
                f"sb_plaud: il quadro non si legge, {type(e).__name__}: {e}",
                f"sb_plaud: the overview cannot be read, {type(e).__name__}: {e}",
            ),
            file=sys.stderr,
        )
        return {
            "ok": False,
            "errore": L(
                "Le misure dei Plaud non si leggono. Riprova con Rileggi.",
                "The Plaud measures cannot be read. Try again with Re-read.",
            ),
            "testi": TESTI,
        }
    ob = q.get("obiettivo") or {}
    letture = _letture()
    risposte = _al_riparo("conferme-owner.jsonl", _risposte, dict(SENZA_RISPOSTE))
    lavoro = _al_riparo("lavoro.json", lambda: _lavoro(q, letture, risposte, oggi), None)
    modello = _al_riparo("modello-vista.json", lambda: _modello(letture, risposte, oggi, q), None)
    da_nominare = _da_nominare(q, letture, risposte, lavoro)
    fuori = _fuori(q)
    attivita = _attivita(q)
    scritta = _attivita_scritta(q)
    perche, metodo = _perche(q), _metodo(q)
    domande = None
    if "domande" in sa:
        domande = _al_riparo("domande.json", lambda: _domande(risposte, oggi), None)
    letto = (
        L(
            f"Misure {_di_quando(q.get('generato'), oggi)}",
            f"Measures {_di_quando(q.get('generato'), oggi)}",
        )
        if q.get("generato")
        else ""
    )

    def modulo(id_: str, conteggio: str = "", quando: str = "") -> dict:

        return {"id": id_, "nome": TESTI[f"modulo_{id_}"], "conteggio": conteggio, "aiuto": TESTI[f"aiuto_modulo_{id_}"],
                "letto": quando}

    if "tre" in sa and modello and domande is not None:


        moduli = [
            modulo("modello", quando=modello["aggiornato"]),
            modulo(
                "domande",
                _n(min(DOMANDE_A_VISTA, domande["totale"])) if domande["totale"] else "",
                domande["aggiornato"],
            ),
            modulo("lavoro", quando=(lavoro or {}).get("aggiornato", "")),
        ]
        extra = {
            "testa": _testa(lavoro, domande),
            "dentro_lavoro": ["quadro", "da_nominare", "fuori", "metodo", "perche", "attivita"],
        }
    else:
        extra = {}
    moduli_nove = [
        modulo("quadro", quando=letto),
        modulo("metodo", quando=metodo["aggiornato"]),
        modulo("da_nominare", _n(da_nominare["da_finire"]), letto),
        modulo("fuori", _n((q.get("kb") or {}).get("registrazioni_fuori")), letto),
        modulo("perche", quando=perche["aggiornato"]),
        modulo("attivita", _n(len(attivita)), scritta),
    ]
    if lavoro:
        moduli_nove.append(modulo("lavoro", _n(lavoro["da_fare"]), lavoro["aggiornato"]))
    if modello and (MODULO_MODELLO_IN_ELENCO or "modello" in sa):
        moduli_nove.append(modulo("modello", quando=modello["aggiornato"]))
    if domande:
        moduli_nove.append(modulo("domande", _n(domande["totale"]), domande["aggiornato"]))
    if not extra:
        moduli = moduli_nove
    testi = dict(TESTI)
    if lavoro and lavoro["frase_mesi"]:

        testi["aiuto_lavoro_mesi"] = f"{TESTI['aiuto_lavoro_mesi']} {lavoro['frase_mesi']}"
    return {
        "ok": True,
        "generato": q.get("generato") or "",
        "letto": letto,
        "obiettivo": {
            "frase": ob.get("frase") or "",
            "parole_di_owner": ob.get("parole_di_owner") or "",
            "metodo": ob.get("metodo") or "",
        },
        "moduli": moduli,
        **extra,
        "numeri": _numeri(q, risposte),
        "livelli": _livelli(q),
        "indizi": _indizi(q),
        "fiducia": _fiducia(q),
        "mesi": _mesi(q),
        **_storia_app(q, oggi),
        "da_nominare": da_nominare,
        "fuori": fuori,
        "perche": perche,
        "metodo": metodo,
        "attivita": attivita,
        "attivita_aggiornato": scritta,
        "modello": modello,
        "lavoro": lavoro,
        **({"domande": domande} if domande else {}),
        "testi": testi,
    }


def moduli_annunciati(argv: list[str]) -> set[str]:
    ""
    out: set[str] = set()
    for i, a in enumerate(argv):
        if a == "--sa" and i + 1 < len(argv):
            a = f"--sa={argv[i + 1]}"
        if a.startswith("--sa="):
            out |= {x.strip() for x in a.removeprefix("--sa=").split(",") if x.strip()}
    return out


def per_app(argv: list[str] | None = None) -> dict:
    return stato(sa=moduli_annunciati(argv or []))


def main(argv: list[str]) -> int:
    if argv[1:2] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    if argv[1:2] == ["json"]:
        print(json.dumps(per_app(argv[2:]), ensure_ascii=False))
        return 0
    print("usage: sb_plaud.py json [--sa modello,domande]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

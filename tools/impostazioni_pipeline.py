""
















from __future__ import annotations

import dataclasses
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sbk_config import DATA_ROOT, scrivi_atomico  # noqa: E402






_MOTORE = str(Path(__file__).resolve().parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import Coppie, F, lingua_dell_edizione, scegli


def _sigla_dell_edizione() -> str:
    ""

    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "sb_nome_app", Path(_MOTORE) / "sb_nome_app.py"
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return str(modulo.SIGLA)

    except Exception:  # noqa: BLE001
        return "SB"



_SIGLA = _sigla_dell_edizione()

FILE = DATA_ROOT / "system" / "impostazioni-pipeline.json"


@dataclass(frozen=True)
class Soglia:
    sezione: str
    chiave: str
    nome: str
    unita: str
    partenza: int | bool
    minimo: int | None = None
    massimo: int | None = None
    spiegazione: str = ""



    nome_en: str = ""
    spiegazione_en: str = ""
    unita_en: str = ""
    avanzata: bool = False




    valori_a_parole: tuple = ()


    frase: str = ""
    frase_en: str = ""


    vale: str = ""


    controllo: str = ""

    passo: int | None = None


    dietro: str = ""

    def __post_init__(self) -> None:




        for campo in ("nome", "unita", "spiegazione", "frase"):
            valore = getattr(self, campo)
            if type(valore) is tuple and len(valore) == 2:
                object.__setattr__(self, campo, valore[0])
                if not getattr(self, f"{campo}_en"):
                    object.__setattr__(self, f"{campo}_en", valore[1])





_EN = {
    "drive.giorni": "Only the files changed in the last days, the ones already taken stay. Zero means the whole "
    "history.",
    "drive.max_mb_grandi.nome": "Files up to, in the large shared folders",
    "drive.max_mb_grandi": "The shared folders where contracts and deeds weigh more.",
    "drive.grandi": "the large shared folders",
    "guardiano.solo_pericolo": "On, the guard lets a step work even past its share of memory and stops it only when "
    "the Mac's memory is in danger. Off, it closes the step as soon as it goes past one and a half times its share, even "
    "when the Mac is calm.",
    "plaud.soglia_secondi": "Shorter recordings are not requested.",
    "plaud.minuti_giorno": "How many minutes of audio are requested from Plaud in a day. Set it according to your "
    "Plaud plan.",
    "rumore.dubbi_contano": "On, the scores also count people who write to you without you ever answering, people only "
    "in copy and the colleagues of your contacts. Off, they don't count until you answer. The advice is off.",
    "rumore.massa_conta": "On, a newsletter or a mailing list from someone you have a relationship with counts as a "
    "mail from them. Off, that mail doesn't count and the relationship stays. The advice is off.",
}


_NOME_GRANDI = ("File fino a, nelle cartelle condivise grandi", _EN["drive.max_mb_grandi.nome"])



_SPIEGA_GRANDI = (
    "Le cartelle condivise dove contratti e atti pesano di più.",
    _EN["drive.max_mb_grandi"],
)
_SPIEGA_MINUTI_PLAUD = (
    "Quanti minuti di audio si chiedono a Plaud in un giorno. Regolalo in base al tuo piano Plaud.",
    _EN["plaud.minuti_giorno"],
)

SOGLIE: tuple[Soglia, ...] = (
    Soglia(
        "drive",
        "tetto_ore",
        ("Tempo per tentativo", "Time per attempt"),
        ("ore", "hours"),
        8,
        1,
        24,
        (
            "Quanto può scaricare Drive in un tentativo prima di fermarsi. I tentativi sono tre, e quello dopo riparte "
            "da dove era arrivato.",
            "How long Drive can download in one attempt before it stops. There are three attempts, and the next one "
            "starts again from where the last one got to.",
        ),
    ),
    Soglia(
        "drive",
        "giorni",
        ("File cambiati negli ultimi", "Files changed in the last"),
        ("giorni", "days"),



        16,
        0,
        3650,


        (
            "Solo i file cambiati negli ultimi giorni, quelli già presi restano. Zero vuol dire tutto lo storico.",
            _EN["drive.giorni"],
        ),
    ),
    Soglia(
        "drive",
        "max_mb",
        ("File fino a", "Files up to"),
        "MB",
        15,
        1,
        100,
        (
            "I file più grandi non si scaricano. Alzarla prende più spazio sul disco e più tempo.",
            "Bigger files are not downloaded. Raising it takes more disk space and more time.",
        ),
        unita_en="MB",
    ),

    Soglia(
        "drive",
        "max_mb_grandi",
        _NOME_GRANDI,
        "MB",
        50,
        1,
        200,

        _SPIEGA_GRANDI,
        unita_en="MB",
    ),
    Soglia(
        "drive",
        "media",
        ("Foto, video e audio", "Photos, video and audio"),
        "",
        False,
        spiegazione=(
            "Spento, foto, video e audio di Drive non si scaricano. Acceso si scaricano, entro la dimensione massima.",
            "Off, photos, video and audio from Drive are not downloaded. On, they are downloaded, within the maximum "
            "size.",
        ),
    ),



    Soglia(
        "drive",
        "esportazioni_insieme",
        ("Documenti Google esportati insieme", "Google documents exported together"),
        "",
        1,
        1,
        8,
        (
            "Quanti Docs, Sheets e Slides Drive esporta nello stesso momento. 1 vuol dire uno alla volta, come prima. "
            "Se Google chiede di rallentare, il run torna a uno alla volta da solo.",
            "How many Docs, Sheets and Slides Drive exports at the same time. 1 means one at a time, as before. If "
            "Google asks to slow down, the run goes back to one at a time on its own.",
        ),
        avanzata=True,
    ),



    Soglia(
        "guardiano",
        "solo_pericolo",
        (
            "Ferma uno step solo se il Mac è in pericolo",
            "Stop a step only when the Mac is in danger",
        ),
        "",
        True,

        spiegazione=(
            "Acceso, il guardiano lascia lavorare uno step anche oltre la sua parte di memoria e lo ferma solo quando la "
            "memoria del Mac è in pericolo. Spento, lo chiude appena supera una volta e mezza la sua parte, anche a Mac "
            "tranquillo.",
            _EN["guardiano.solo_pericolo"],
        ),
    ),
    Soglia(
        "guardiano",
        "memoria_minima",
        (
            "Memoria tenuta per uno step a Mac tranquillo",
            "Memory kept for a step when the Mac is calm",
        ),
        "%",
        20,
        2,
        60,
        (
            "Quando la memoria del Mac è tranquilla, uno step della pipeline ha almeno questa parte della RAM, anche se "
            "le altre app ne tengono tanta. macOS comprime quelle ferme per fargli posto. Quando la memoria si scalda "
            "torna la spartizione normale.",
            "When the Mac's memory is calm, a pipeline step gets at least this share of the RAM, even if the other apps "
            "hold a lot. macOS compresses the idle ones to make room. When memory heats up, the normal split comes "
            "back.",
        ),
        unita_en="%",
    ),


    Soglia(
        "plaud",
        "trascrivi",
        ("Ask Plaud for the missing transcriptions", "Ask Plaud for the missing transcripts"),
        "",
        True,
        spiegazione=(
            "Acceso, a ogni giro le registrazioni senza trascrizione si fanno trascrivere a Plaud, come quando clicchi "
            "«Auto generation» nell'app, e si scaricano appena sono pronte. Plaud dà anche il suo titolo e il "
            "riassunto. Spento, restano senza.",
            "On, at every round the recordings with no transcript are sent to Plaud to transcribe, as when you click "
            "“Auto generation” in the app, and they are downloaded as soon as they are ready. Plaud also gives its "
            "title and the summary. Off, they stay without.",
        ),
    ),
    Soglia(
        "plaud",
        "soglia_secondi",
        ("Solo le registrazioni più lunghe di", "Only recordings longer than"),
        ("secondi", "seconds"),
        40,
        0,
        600,


        ("Le registrazioni più corte non si chiedono.", _EN["plaud.soglia_secondi"]),
    ),
    Soglia(
        "plaud",
        "minuti_giorno",
        ("Minutes requested per day", "Minutes requested per day"),
        ("minuti", "minutes"),
        1200,
        0,
        1440,


        _SPIEGA_MINUTI_PLAUD,
    ),



    Soglia(
        "rumore",
        "dubbi_contano",
        ("Chi non ti ha mai sentito conta", "People who never heard back from you count"),
        "",
        True,

        spiegazione=(
            "Acceso, contano nei punteggi anche chi ti scrive senza che tu abbia mai risposto, chi è solo in copia e i "
            "colleghi dei tuoi rapporti. Spento, non contano finché non rispondi. Il consiglio è spento.",
            _EN["rumore.dubbi_contano"],
        ),
    ),
    Soglia(
        "rumore",
        "massa_conta",
        ("Le mail di massa di chi conosci contano", "Mass mail from people you know counts"),
        "",
        True,
        spiegazione=(
            "Acceso, una newsletter o una lista di qualcuno con cui hai un rapporto conta come una sua mail. Spento, "
            "quella mail non conta e il rapporto resta. Il consiglio è spento.",
            _EN["rumore.massa_conta"],
        ),
    ),



    Soglia(
        "lettura",
        "ore_attesa",
        ("I dati nuovi in attesa diventano arancio dopo", "New data waiting turns orange after"),
        ("ore", "hours"),
        24,
        1,
        168,
        (
            "Dopo quante ore i dati nuovi che aspettano la rilettura diventano arancio. Prima restano grigi, con scritto "
            "«Da rileggere».",
            "After how many hours the new data waiting to be re-read turns orange. Before that it stays gray, marked "
            "“To re-read”.",
        ),
    ),






    Soglia(
        "firma",
        "giorni_avviso",
        (
            "Avvisa prima che scada il certificato dell'app",
            "Warn before the app certificate expires",
        ),
        ("giorni", "days"),
        30,
        1,
        365,
        (
            f"Quanti giorni prima della scadenza del certificato che firma {_SIGLA} ti arriva un avviso. L'avviso non "
            f"ferma niente. Quando il certificato scade, {_SIGLA} non si aggiorna più da sola finché nel Portachiavi "
            "non c'è quello nuovo.",
            f"How many days before the certificate that signs {_SIGLA} expires you get a notification. The "
            f"notification stops nothing. When the certificate expires, {_SIGLA} no longer updates itself until the new "
            "one is in the Keychain.",
        ),
    ),



    Soglia(
        "disco",
        "attenzione_pct",
        ("Arancio sotto", "Orange below"),
        "%",
        15,
        1,
        60,
        (
            "Sotto questa parte di disco libero la riga del disco in Da sistemare diventa arancio.",
            "Below this share of free disk, the disk row in To fix turns orange.",
        ),
        unita_en="%",
    ),
    Soglia(
        "disco",
        "errore_pct",
        ("Rosso sotto", "Red below"),
        "%",
        5,
        1,
        30,
        (
            "Sotto questa parte di disco libero la riga diventa rossa e vince il verdetto.",
            "Below this share of free disk, the row turns red and wins the verdict.",
        ),
        unita_en="%",
    ),
    Soglia(
        "disco",
        "autonomia_attenzione_giorni",
        ("Arancio sotto", "Orange below"),
        ("giorni", "days"),
        30,
        1,
        365,
        (
            "Quanti giorni basta lo spazio libero al ritmo dell'ultima settimana. Sotto, arancio. Si dice solo con "
            "almeno un giorno di misure.",
            "How many days the free space lasts at the pace of the last week. Below, orange. It shows only with at "
            "least one day of measurements.",
        ),
    ),
    Soglia(
        "disco",
        "autonomia_errore_giorni",
        ("Rosso sotto", "Red below"),
        ("giorni", "days"),
        7,
        1,
        90,
        ("Sotto, la riga del disco diventa rossa.", "Below, the disk row turns red."),
    ),
    Soglia(
        "disco",
        "raffica_gb_ora",
        ("Calo veloce, arancio sopra", "Fast drop, orange above"),
        ("GB all'ora", "GB per hour"),
        10,
        1,
        500,
        (
            "Se nelle ultime tre ore il disco si svuota piu' in fretta di cosi', la riga diventa arancio anche con tanto "
            "spazio.",
            "If in the last three hours the disk empties faster than this, the row turns orange even with plenty of "
            "space.",
        ),
    ),



    Soglia(
        "linea",
        "ferma_tutto",
        ("Ferma tutta la linea", "Stop the whole line"),
        "",
        False,
        spiegazione=(
            "Spenta, uno step che non chiude ferma solo gli step che leggono quello che scrive, e gli altri vanno "
            "avanti. Accesa, ferma tutti gli step dopo di lui, come prima.",
            "Off, a step that does not close stops only the steps that read what it writes, and the others go on. On, "
            "it stops every step after it, as before.",
        ),
    ),
)





import sorgenti as _sorgenti  # noqa: E402

SEZIONI_NASCOSTE: frozenset[str] = frozenset({"controlli"})


_NOMI_CONTROLLI_DUE: Coppie = {
    "email": ("Posta", "Mail"),
    "calendar": ("Calendario", "Calendar"),
    "slack": ("Slack", "Slack"),
    "clickup": ("ClickUp", "ClickUp"),
}

_NOMI_CONTROLLI = scegli(_NOMI_CONTROLLI_DUE, lingua_dell_edizione())

SOGLIE = SOGLIE + (
    Soglia(
        "controlli",
        "acceso",
        ("Controlli automatici", "Automatic checks"),
        "",
        False,
        spiegazione=(
            f"Mentre {_SIGLA} è aperta guarda se le fonti hanno del nuovo, ogni pochi minuti al ritmo che dici per ogni "
            "fonte, e lo scarica. Spenti di partenza.",
            f"While {_SIGLA} is open it looks for anything new in the sources every few minutes, at the pace you set for "
            "each source, and downloads it. Off to begin with.",
        ),


    ),
    Soglia(
        "controlli",
        "dalle",
        ("Ore del giorno", "Daytime hours"),
        "",
        8,
        0,
        23,
        (
            "L'ora da cui i controlli vanno al ritmo di ogni fonte.",
            "The hour from which the checks go at each source's pace.",
        ),
    ),
    Soglia(
        "controlli",
        "alle",
        ("Alle", "Until"),
        "",
        22,
        1,
        24,
        (
            "L'ora in cui smettono. Fuori da queste ore vale il ritmo della notte.",
            "The hour they stop. Outside these hours the night pace applies.",
        ),
    ),


    Soglia(
        "controlli",
        "di_notte",
        ("Controlli di notte", "Checks at night"),
        ("minuti", "minutes"),
        0,
        0,
        240,
        ("Zero vuol dire mai.", "Zero means never."),
        valori_a_parole=((0, ("mai", "never")),),
    ),
    *(
        Soglia(
            "controlli",
            f"ogni_{_sid}",
            _NOMI_CONTROLLI_DUE.get(_sid, (_sid, _sid)),
            ("minuti", "minutes"),
            _s.frequenza.ogni_minuti,
            _s.frequenza.minimo_minuti,
            240,
            (
                f"Ogni quanti minuti si guarda. Non meno di {_s.frequenza.minimo_minuti}.",
                f"How many minutes between checks. No less than {_s.frequenza.minimo_minuti}.",
            ),
            avanzata=True,
        )
        for _sid, _s in _sorgenti.con_controllo().items()
    ),
)






FONTI_REGIME: tuple[str, ...] = (
    "plaud",
    "tactiq",
    "whatsapp",
    "slack",
    "slack_dm",
    "attio_notes",
    "attio_call",
    "chatgpt",
    "notion",
    "gdrive",
    "email",
    "voice_memo",
)


STADI_REGIME: tuple[str, ...] = (
    "l3_extract",
    "l3_extract_rel",
    "l3_deep_extract",
    "l3_temi_riunioni",
)




_NOMI_STADI = {
    "l3_extract": (
        "Decisioni dai testi",
        "Decisions from the texts",
    ),
    "l3_extract_rel": (
        "Relazioni dai testi",
        "Relationships from the texts",
    ),
    "l3_deep_extract": ("Fatti dai testi", "Facts from the texts"),
    "l3_temi_riunioni": ("Temi delle riunioni", "Meeting topics"),
}
_NOMI_FONTI = {
    "plaud": ("Plaud", "Plaud"),
    "tactiq": ("Tactiq", "Tactiq"),
    "whatsapp": ("WhatsApp", "WhatsApp"),
    "slack": ("Slack", "Slack"),
    "slack_dm": ("Slack, messaggi diretti", "Slack direct messages"),
    "attio_notes": ("Note di Attio", "Attio notes"),
    "attio_call": ("Chiamate di Attio", "Attio calls"),
    "chatgpt": ("ChatGPT", "ChatGPT"),
    "notion": ("Notion", "Notion"),
    "gdrive": ("Google Drive", "Google Drive"),
    "email": ("Email", "Email"),
    "voice_memo": ("Memo vocali", "Voice memos"),
}




SEZIONI_NUOVE: tuple[str, ...] = ("modelli", "run", "controlli", "linea")

NOMI_SEZIONI: dict[str, tuple[str, str]] = {
    "modelli": ("Stadi coi modelli", "Model steps"),
    "run": ("Full run", "Full run"),
    "linea": ("Fermata di linea", "Line stop"),
}


_COME_SOPRA = (
    "Se non lo cambi vale il numero di sopra.",
    "Unless you change it, the number above applies.",
)
_COME_SOPRA_IT = F(*_COME_SOPRA)
_COME_SOPRA_EN = _COME_SOPRA[1]
_COME_SOPRA_PAROLE = ((-1, ("come sopra", "same as above")),)

SOGLIE += (
    Soglia(
        "modelli",
        "mesi",
        ("I modelli leggono gli ultimi", "Models read the last"),
        ("mesi", "months"),
        12,
        0,
        120,
        (
            "I testi più vecchi restano fuori dal run e si contano a parte. 0 vuol dire tutti.",
            "Older texts stay out of the run and are counted on their own. 0 means all of them.",
        ),
    ),
    *(
        Soglia(
            "modelli",
            f"mesi_{stadio}",
            _NOMI_STADI[stadio],
            ("mesi", "months"),
            -1,
            -1,
            120,
            _COME_SOPRA,
            avanzata=True,
            valori_a_parole=_COME_SOPRA_PAROLE,
        )
        for stadio in STADI_REGIME
    ),
    *(
        Soglia(
            "modelli",
            f"mesi_{fonte}",
            _NOMI_FONTI[fonte],
            ("mesi", "months"),
            -1,
            -1,
            120,
            _COME_SOPRA,
            avanzata=True,
            valori_a_parole=_COME_SOPRA_PAROLE,
        )
        for fonte in FONTI_REGIME
    ),
    Soglia(
        "run",
        "doppia_conferma",
        ("Seconda conferma prima del full run", "Second confirmation before the full run"),
        "",
        True,
        spiegazione=(
            "Prima di partire il full run chiede una seconda conferma. Spenta, parte dal foglio.",
            "Before starting, the full run asks a second time. Off, it starts from the sheet.",
        ),
    ),
)



SEZIONI_NUOVE += ("avvisi",)
NOMI_SEZIONI["avvisi"] = ("Notifiche", "Notifications")



NOMI_SEZIONI.update(
    {
        "drive": ("Google Drive", "Google Drive"),
        "guardiano": ("Guardiano della memoria", "Memory guardian"),
        "plaud": ("Plaud", "Plaud"),
        "rumore": ("Rumore", "Noise"),
        "lettura": ("Lettura", "Reading"),


        "firma": ("Certificato dell'app", "App certificate"),
        "disco": ("Disco", "Disk"),
        "controlli": ("Controlli automatici", "Automatic checks"),
    }
)
SOGLIE += (
    Soglia(
        "avvisi",
        "ore_stesso_avviso",
        ("Stesso avviso di nuovo dopo", "Same notification again after"),
        ("ore", "hours"),
        24,
        0,
        720,
        (
            "Un avviso con lo stesso contenuto non torna prima di queste ore, salvo che cambi qualcosa. 0 lo spegne.",
            "A notification with the same content doesn't come back before this many hours, unless something changes. "
            "0 turns this off.",
        ),
        avanzata=True,
    ),
)










CHIAVE_TEMPO_TEMI = "tempo_temi_ore"
_SPIEGA_TEMPO_TEMI = (
    "Quanto possono lavorare i temi delle riunioni in un run. Passato il tempo si fermano fra un gruppo di "
    "conversazioni e l'altro, quello letto resta e il run dopo riprende da lì. 0 vuol dire senza un tempo loro, fino "
    "alla fine del run.",
    "How long the meeting topics can work in one run. When the time is up they stop between one group of "
    "conversations and the next, what was read stays and the next run picks up from there. 0 means no time of their "
    "own, until the end of the run.",
)
SOGLIE += (
    Soglia(
        "modelli",
        CHIAVE_TEMPO_TEMI,
        ("Tempo massimo dei temi per run", "Meeting topics time limit per run"),
        ("ore", "hours"),
        3,
        0,
        24,
        _SPIEGA_TEMPO_TEMI,
        valori_a_parole=((0, ("fino alla fine del run", "until the end of the run")),),
    ),
)







SOGLIE += (
    Soglia(
        "run",
        "riparti_con_abbonamento",
        ("Riparti quando un abbonamento torna libero", "Restart when a subscription is free again"),
        "",

        False,
        spiegazione=(
            "Se gli stadi coi modelli hanno aspettato perché nessun abbonamento era libero, ripartono da soli quando "
            f"uno torna libero, mentre {_SIGLA} è aperta. Al più 3 volte, entro un giorno dalla fine del full run.",
            "If the model steps waited because no subscription was free, they restart on their own when one is free "
            f"again, while {_SIGLA} is open. Up to 3 times, within a day of the end of the full run.",
        ),
    ),




    Soglia(
        "run",
        "di_notte",
        ("Full run di notte", "Night full run"),
        "",
        False,
        spiegazione=(
            "Ogni notte, nelle due ore dall'ora che scegli qui sotto, parte un Full run da solo se il Mac è acceso, in "
            "corrente e nessuno lo usa da mezz'ora, e se stanotte non ne è già partito uno. La notte fra sabato e "
            "domenica salta per il backup. Serve anche il servizio del Mac del giro di notte. Spento di partenza.",
            "Every night, within two hours of the time you choose below, a Full run starts on its own if the Mac is on, "
            "plugged in and nobody has used it for half an hour, and if none has already started tonight. The night "
            "between Saturday and Sunday is skipped for the backup. It also needs the Mac service of the night run. "
            "Off to begin with.",
        ),
    ),
    Soglia(
        "run",
        "notte_dalle",
        ("Di notte dalle", "At night from"),
        "",
        1,
        0,
        5,


        (
            "L'ora da cui il Full run di notte prova a partire. Prova ogni mezz'ora per due ore. Se in quelle due ore "
            "non può partire, quella notte salta e la riga Stanotte nell'Overview dice perché.",
            "The hour from which the night Full run tries to start. It tries every half hour for two hours. If it "
            "can't start within those two hours, that night is skipped and the Last night line in the Overview says "
            "why.",
        ),
    ),
    Soglia(
        "avvisi",
        "notifica_crediti_uso",
        ("Notifica quando si usano i crediti d'uso", "Notify me when usage credits are used"),
        "",
        False,

        spiegazione=(
            "Quando una chiamata della pipeline usa i crediti d'uso di un account arriva anche una notifica del Mac. "
            "L'avviso nell'app c'è in ogni caso.",
            "When a pipeline call uses an account's usage credits, you also get a Mac notification. The alert in the "
            "app shows up either way.",
        ),
    ),
)






SEZIONI_NUOVE += ("scrittura",)
NOMI_SEZIONI["scrittura"] = ("Scrittura dei file", "File writing")
SOGLIE += (
    Soglia(
        "scrittura",
        "riscrivi_uguali",
        ("Riscrivi anche i file uguali", "Rewrite identical files too"),
        "",
        False,
        spiegazione=(
            "Spenta, un file che uscirebbe uguale a quello che c'è resta com'è, con la sua data, e chi lo legge non lo "
            "rilegge per niente. Accesa, i file si riscrivono sempre, come prima.",
            "Off, a file that would come out identical to the one on disk stays as it is, with its date, and whoever "
            "reads it does not read it again for nothing. On, files are always rewritten, as before.",
        ),
        avanzata=True,
    ),
    Soglia(
        "scrittura",
        "copie_mai_cancellate",
        ("Non cancellare le copie vecchie", "Never delete old copies"),
        "",
        False,
        spiegazione=(
            "Ogni file della pipeline tiene le ultime tre copie di prima in .backup. Spenta, le più vecchie si "
            "cancellano, mai quelle fatte a mano né quelle con più righe del file. Accesa, vanno in .backup/vecchie e "
            "restano, e il disco cresce.",
            "Every pipeline file keeps its last three earlier copies in .backup. Off, the older ones are deleted, never "
            "the hand-made ones or those with more rows than the file. On, they go to .backup/vecchie and stay, and the "
            "disk grows.",
        ),
        avanzata=True,
    ),
)





SEZIONI_NUOVE += ("guardia",)
NOMI_SEZIONI["guardia"] = ("Guardia delle scritture", "Write guard")
SOGLIE += (
    Soglia(
        "guardia",
        "colonna_svuotata_pct",
        (
            "Rimetti il file se una colonna perde più del",
            "Undo a step that empties a column by more than",
        ),
        "%",
        1,
        0,
        100,
        (
            "Dopo ogni passo la guardia guarda i file che non devono scendere colonna per colonna. Se una colonna perde "
            "più di questa parte dei suoi valori pieni, il file torna com'era prima del passo e il passo si rifà al giro "
            "dopo. 0 vuol dire che anche un valore solo basta.",
            "After each step the guard checks, column by column, the files that must not shrink. If a column loses more "
            "than this share of its filled values, the file goes back to how it was before the step and the step runs "
            "again next time. 0 means a single value is enough.",
        ),
        unita_en="%",
        avanzata=True,
    ),
)





SEZIONI_NUOVE += ("kb",)
NOMI_SEZIONI["kb"] = ("Schede delle persone", "People cards")
SOGLIE += (
    Soglia(
        "kb",
        "a_mano_con_prova_vince",
        ("Vincono nomi e classi messi a mano", "Names and classes you set by hand win"),
        "",
        True,
        spiegazione=(
            "Acceso, un nome o una classe messi a mano su una persona, con la frase che li prova, restano anche quando "
            "il run trova un altro nome più sicuro. Restano finché qualcuno non li chiude a mano. Spento, il run "
            "rielegge il nome come prima e la correzione dura fino al run dopo.",
            "On, a name or a class set by hand on a person, with the sentence that proves it, stays even when the run "
            "finds another name it is surer of. It stays until someone closes it by hand. Off, the run picks the name "
            "again as before and the fix lasts until the next run.",
        ),
    ),
)






FONTI_SENZA_CONIO_PARTENZA: tuple[str, ...] = ("gdrive",)
SOGLIE += tuple(
    Soglia(
        "kb",
        f"senza_conio_{fonte}",
        _NOMI_FONTI[fonte],
        "",
        fonte in FONTI_SENZA_CONIO_PARTENZA,
        spiegazione=(
            f"Acceso, i testi di {_NOMI_FONTI[fonte][0]} portano fatti solo alle persone e alle aziende che hanno già "
            "una scheda. I nomi nuovi non diventano schede, si contano nella proposta del run e si rileggono al run "
            f"dopo. Spento, da {_NOMI_FONTI[fonte][0]} nascono persone nuove come dalle altre fonti.",
            f"On, texts from {_NOMI_FONTI[fonte][1]} add facts only to people and companies that already have a card. "
            "New names don't become cards, they are counted in the run's proposal and read again at the next run. "
            f"Off, {_NOMI_FONTI[fonte][1]} creates new people like the other sources.",
        ),
    )
    for fonte in FONTI_REGIME
)


def fonti_senza_conio(vigore: dict | None = None) -> list[str]:
    ""
    kb = (vigore or leggi())["kb"]
    return [f for f in FONTI_REGIME if kb.get(f"senza_conio_{f}") is True]











VALE: tuple[str, ...] = ("subito", "entro_15", "step", "run", "scarico", "installazione", "giro")



POSTO_DI_SEZIONE: dict[str, tuple[str, str]] = {
    "avvisi": ("avvisi", ""),
    "firma": ("avvisi", ""),
    "run": ("run", "full"),
    "linea": ("run", "full"),
    "modelli": ("run", "full"),
    "controlli": ("run", "controlli"),
    "drive": ("fonti", "drive"),
    "plaud": ("fonti", "plaud"),
    "rumore": ("fonti", "rilettura"),
    "kb": ("fonti", "rilettura"),
    "lettura": ("fonti", "rilettura"),
    "guardiano": ("mac", "memoria"),
    "disco": ("mac", "disco"),
    "scrittura": ("avanzate", "file"),
    "guardia": ("avanzate", "file"),
}





_RIGA: dict[str, tuple[str, str, str, str, int | None, str]] = {
    "drive.tetto_ore": (
        "Tre tentativi per giro, ognuno riparte da dove era arrivato.",
        "Three attempts per round, each picks up where the last stopped.",
        "scarico",
        "contatore_campo",
        1,
        "",
    ),
    "drive.giorni": (
        "Quelli già presi restano. 0 vuol dire tutto lo storico.",
        "Files already taken stay. 0 means all history.",
        "scarico",
        "contatore_campo",
        7,
        "",
    ),
    "drive.max_mb": (
        "I file più grandi non si scaricano.",
        "Bigger files are skipped.",
        "scarico",
        "contatore_campo",
        1,
        "",
    ),
    "drive.max_mb_grandi": (
        "Lì contratti e atti pesano di più.",
        "Contracts and deeds there weigh more.",
        "scarico",
        "contatore_campo",
        1,
        "",
    ),
    "drive.media": (
        "Entro la dimensione di sopra.",
        "Within the size above.",
        "scarico",
        "interruttore",
        None,
        "",
    ),
    "drive.esportazioni_insieme": (
        "1 vuol dire uno alla volta. Se Google lo chiede rallenta da solo.",
        "1 means one at a time. If Google asks, it slows down on its own.",
        "scarico",
        "contatore_campo",
        1,
        "altro",
    ),
    "guardiano.solo_pericolo": (
        "Spento, uno step si ferma appena usa molta più memoria del previsto.",
        "Off, a step stops as soon as it uses much more memory than planned.",
        "step",
        "interruttore",
        None,
        "",
    ),
    "guardiano.memoria_minima": (
        "La parte della RAM che uno step ha sempre.",
        "Share of the RAM a step always gets.",
        "step",
        "contatore_campo",
        1,
        "",
    ),
    "plaud.trascrivi": (
        "Come quando clicchi Auto generation in Plaud.",
        "As when you click Auto generation in Plaud.",
        "scarico",
        "interruttore",
        None,
        "",
    ),
    "plaud.soglia_secondi": (
        "Le più corte non si mandano.",
        "Shorter ones are not sent.",
        "scarico",
        "contatore_campo",
        5,
        "",
    ),
    "plaud.minuti_giorno": (
        "Lascia spazio alle registrazioni nuove.",
        "Leaves room for the new recordings.",
        "scarico",
        "contatore_campo",
        30,
        "",
    ),
    "rumore.dubbi_contano": (
        "Anche chi è solo in copia e i colleghi dei tuoi rapporti.",
        "Also people only in copy and your contacts' colleagues.",
        "step",
        "interruttore",
        None,
        "",
    ),
    "rumore.massa_conta": (
        "Una newsletter di chi conosci conta come una sua mail.",
        "A newsletter from someone you know counts as their mail.",
        "step",
        "interruttore",
        None,
        "",
    ),
    "lettura.ore_attesa": (
        "Prima restano grigi, con Da rileggere.",
        "Before that it stays gray, marked To re-read.",
        "subito",
        "contatore_campo",
        1,
        "",
    ),
    "firma.giorni_avviso": (
        f"Senza il certificato nuovo {_SIGLA} non si aggiorna più.",
        f"Without the new certificate {_SIGLA} stops updating.",
        "installazione",
        "contatore_campo",
        1,
        "",
    ),
    "disco.attenzione_pct": (
        "La parte di disco libera.",
        "Share of the disk that is free.",
        "subito",
        "contatore_campo",
        1,
        "",
    ),
    "disco.errore_pct": ("", "", "subito", "contatore_campo", 1, ""),
    "disco.autonomia_attenzione_giorni": (
        "Si vede dopo un giorno di misure.",
        "Shows after one day of measures.",
        "subito",
        "contatore_campo",
        1,
        "",
    ),
    "disco.autonomia_errore_giorni": ("", "", "subito", "contatore_campo", 1, ""),
    "disco.raffica_gb_ora": (
        "Nelle ultime tre ore, anche con tanto spazio.",
        "Over the last three hours, even with plenty of space.",
        "subito",
        "contatore_campo",
        1,
        "",
    ),
    "linea.ferma_tutto": (
        "Accesa, uno step che non chiude ferma tutti quelli dopo.",
        "On, a step that fails stops every step after it.",
        "run",
        "interruttore",
        None,
        "",
    ),
    "controlli.acceso": (
        "Scarica il nuovo, anche a finestra chiusa.",
        "Downloads what is new, even with the window closed.",
        "subito",
        "interruttore",
        None,
        "",
    ),
    "controlli.dalle": (
        "Fuori da queste ore vale il ritmo della notte.",
        "Outside these hours the night pace applies.",
        "entro_15",
        "ora",
        1,
        "",
    ),
    "controlli.alle": ("", "", "entro_15", "ora", 1, ""),
    "controlli.di_notte": (
        "Minuti fra un controllo e l'altro, fuori dalle ore del giorno.",
        "Minutes between checks, outside daytime hours.",
        "entro_15",
        "contatore_campo",
        15,
        "",
    ),
    "modelli.mesi": (
        "I più vecchi si contano a parte. 0 vuol dire tutti.",
        "Older texts are counted apart. 0 means all.",
        "step",
        "contatore_campo",
        1,
        "",
    ),
    "run.doppia_conferma": (
        "Chiede di nuovo prima di partire.",
        "Asks again before it starts.",
        "subito",
        "interruttore",
        None,
        "",
    ),
    "run.riparti_con_abbonamento": (
        f"Al più 3 volte entro un giorno, con {_SIGLA} aperta.",
        f"Up to 3 times within a day, while {_SIGLA} is open.",
        "subito",
        "interruttore",
        None,
        "",
    ),
    "run.di_notte": (
        "Se il Mac è acceso, in corrente e fermo. Mai fra sabato e domenica.",
        "If the Mac is on, plugged in and idle. Never between Saturday and Sunday.",
        "subito",
        "interruttore",
        None,
        "",
    ),
    "run.notte_dalle": (
        "Prova ogni mezz'ora per due ore.",
        "Tries every half hour for two hours.",
        "subito",
        "ora",
        1,
        "",
    ),
    "avvisi.ore_stesso_avviso": (
        "0 la manda ogni volta.",
        "0 sends it every time.",
        "subito",
        "contatore_campo",
        1,
        "",
    ),
    "avvisi.notifica_crediti_uso": (
        "L'avviso nell'app c'è comunque.",
        "The alert in the app shows either way.",
        "subito",
        "interruttore",
        None,
        "",
    ),
    "riunioni.giorni_senza_gmail": (
        "0 vuol dire a ogni run. Non si perde posta.",
        "0 means at every run. No mail is lost.",
        "scarico",
        "contatore_campo",
        1,
        "",
    ),
    "scrittura.riscrivi_uguali": (
        "Spenta, un file che uscirebbe uguale tiene la sua data.",
        "Off, a file that would come out the same keeps its date.",
        "step",
        "interruttore",
        None,
        "",
    ),
    "scrittura.copie_mai_cancellate": (
        "Accesa, le copie più vecchie restano e il disco cresce.",
        "On, older copies are kept and the disk grows.",
        "step",
        "interruttore",
        None,
        "",
    ),
    "guardia.colonna_svuotata_pct": (
        "Lo step si rifà al giro dopo. 0 vuol dire un valore solo.",
        "The step runs again next time. 0 means a single value.",
        "run",
        "contatore_campo",
        1,
        "",
    ),
    "kb.a_mano_con_prova_vince": (
        "Con la frase che li prova, finché non li chiudi tu.",
        "With the sentence that proves them, until you close them.",
        "step",
        "interruttore",
        None,
        "",
    ),
}

for _s in SOGLIE:
    if _s.sezione == "controlli" and _s.chiave.startswith("ogni_"):
        _RIGA.setdefault(f"controlli.{_s.chiave}", ("", "", "entro_15", "contatore_campo", 5, ""))

for _k in (*STADI_REGIME, *FONTI_REGIME):
    _RIGA[f"modelli.mesi_{_k}"] = ("", "", "step", "contatore_campo", 1, "stadi_fonti")


for _k in FONTI_REGIME:
    _RIGA[f"kb.senza_conio_{_k}"] = ("", "", "step", "interruttore", None, "")

_RIGA[f"modelli.{CHIAVE_TEMPO_TEMI}"] = (
    "Poi riprendono al run dopo. 0 vuol dire fino alla fine del run.",
    "Then they pick up in the next run. 0 means until the end of the run.",
    "step",
    "contatore_campo",
    1,
    "",
)


def _con_la_riga(s: Soglia) -> Soglia:
    r = _RIGA.get(f"{s.sezione}.{s.chiave}")
    if r is None:
        return s
    frase_it, frase_en, vale, controllo, passo, dietro = r
    return dataclasses.replace(
        s,
        frase=frase_it,
        frase_en=frase_en,
        vale=vale,
        controllo=controllo,
        passo=passo,
        dietro=dietro,
    )


SOGLIE = tuple(_con_la_riga(s) for s in SOGLIE)






_DI_PRIMA: dict[tuple[str, str], dict[str, str]] = {
    ("drive", "giorni"): {
        "nome": "Periodo",
        "nome_en": "Period",


        "spiegazione": "Solo i file cambiati negli ultimi giorni, quelli già presi restano. Adesso vale {valore}. Zero "
        "vuol dire tutto lo storico.",
        "spiegazione_en": "Only the files changed in the last days, the ones already taken stay. Now set to {valore}. "
        "Zero means the whole history.",
    },
    ("guardiano", "solo_pericolo"): {
        "nome": "Ferma solo per pericolo",
        "nome_en": "Stop only when in danger",
    },
    ("guardiano", "memoria_minima"): {
        "nome": "Memoria della pipeline a Mac tranquillo",
        "nome_en": "Pipeline memory when the Mac is calm",
    },
    ("plaud", "soglia_secondi"): {
        "nome": "Durata minima",
        "nome_en": "Minimum length",
    },
    ("lettura", "ore_attesa"): {"nome": "Dati nuovi in attesa", "nome_en": "New data waiting"},
    ("firma", "giorni_avviso"): {
        "nome": "Avviso prima che scada la firma",
        "nome_en": "Warning before the signature expires",
    },
    ("disco", "attenzione_pct"): {
        "nome": "Disco, attenzione sotto",
        "nome_en": "Disk, warning below",
    },
    ("disco", "errore_pct"): {"nome": "Disco, errore sotto", "nome_en": "Disk, error below"},
    ("disco", "autonomia_attenzione_giorni"): {
        "nome": "Giorni di autonomia, attenzione sotto",
        "nome_en": "Days left, warning below",
    },
    ("disco", "autonomia_errore_giorni"): {
        "nome": "Giorni di autonomia, errore sotto",
        "nome_en": "Days left, error below",
    },
    ("disco", "raffica_gb_ora"): {"nome": "Raffica", "nome_en": "Burst"},
    ("controlli", "dalle"): {"nome": "Dalle", "nome_en": "From"},
    ("controlli", "di_notte"): {"nome": "Di notte, ogni", "nome_en": "At night, every"},
    ("modelli", "mesi"): {
        "nome": "Testi letti dai modelli, ultimi",
        "nome_en": "Texts read by the models, from the last",
    },
    ("guardia", "colonna_svuotata_pct"): {
        "nome": "Valori svuotati in una colonna",
        "nome_en": "Values emptied in a column",
    },
    ("kb", "a_mano_con_prova_vince"): {
        "nome": "Nomi e classi dati a mano con una prova vincono",
        "nome_en": "Names and classes set by hand with a proof win",
    },
    **{
        ("modelli", f"mesi_{k}"): {
            "nome": f"{_NOMI_STADI[k][0]}, ultimi",
            "nome_en": f"{_NOMI_STADI[k][1]}, from the last",
        }
        for k in STADI_REGIME
    },
    **{
        ("modelli", f"mesi_{k}"): {
            "nome": f"{_NOMI_FONTI[k][0]}, ultimi",
            "nome_en": f"{_NOMI_FONTI[k][1]}, from the last",
        }
        for k in FONTI_REGIME
    },
}





GRUPPO_DI_SOGLIA: dict[str, str] = {
    "disco.attenzione_pct": "disco_libero",
    "disco.errore_pct": "disco_libero",
    "disco.autonomia_attenzione_giorni": "disco_giorni",
    "disco.autonomia_errore_giorni": "disco_giorni",
    "avvisi.ore_stesso_avviso": "avvisi_ripetizioni",
    "avvisi.notifica_crediti_uso": "avvisi_ripetizioni",
    "firma.giorni_avviso": "avvisi_certificato_blog",
    **{
        f"controlli.{s.chiave}": "controlli_ogni"
        for s in SOGLIE
        if s.sezione == "controlli" and s.chiave.startswith("ogni_")
    },

    **{f"kb.senza_conio_{f}": "kb_senza_conio" for f in FONTI_REGIME},
}


RIGHE_UNITE: tuple[tuple[str, str], ...] = (("controlli.dalle", "controlli.alle"),)


def _mesi_indietro(oggi: datetime, mesi: int) -> str:
    ""
    totale = oggi.year * 12 + (oggi.month - 1) - mesi
    anno, mese = divmod(totale, 12)
    mese += 1
    giorni = (datetime(anno + (mese == 12), mese % 12 + 1, 1) - datetime(anno, mese, 1)).days
    return f"{anno:04d}-{mese:02d}-{min(oggi.day, giorni):02d}"


def mesi_di(stadio: str, fonte: str, vigore: dict | None = None) -> int:
    ""
    m = (vigore or leggi())["modelli"]
    for chiave in (f"mesi_{fonte}", f"mesi_{stadio}"):
        if m.get(chiave, -1) >= 0:
            return m[chiave]
    return m["mesi"]


def _ore_in_secondi(chiave: str, vigore: dict | None = None) -> int | None:
    ""
    ore = (vigore or leggi())["modelli"][chiave]
    return int(ore) * 3600 if ore else None


def tempo_dei_temi_s(vigore: dict | None = None) -> int | None:
    ""

    return _ore_in_secondi(CHIAVE_TEMPO_TEMI, vigore)




def pavimento(stadio: str, oggi: datetime | None = None) -> dict[str, str | None]:
    ""

    oggi = oggi or datetime.now()
    vigore = leggi()
    out: dict[str, str | None] = {}
    for fonte in FONTI_REGIME:
        mesi = mesi_di(stadio, fonte, vigore)
        out[fonte] = _mesi_indietro(oggi, mesi) if mesi > 0 else None
    return out


def argomenti_pavimento(stadio: str, oggi: datetime | None = None) -> list[str]:
    ""

    oggi = oggi or datetime.now()
    vigore = leggi()
    m = vigore["modelli"]
    mesi_stadio = m[f"mesi_{stadio}"] if m.get(f"mesi_{stadio}", -1) >= 0 else m["mesi"]
    dal = _mesi_indietro(oggi, mesi_stadio) if mesi_stadio > 0 else None
    out: list[str] = ["--dal", dal] if dal else []
    for fonte, data in pavimento(stadio, oggi).items():
        if data != dal:
            out += ["--dal-fonte", f"{fonte}={data or 'tutto'}"]
    return out


def _frase_modelli(v: dict) -> str:

    generale = (
        F("tutti i testi", "all the texts")
        if v["mesi"] == 0
        else F(
            f"i testi degli ultimi {v['mesi']} mesi", f"the texts of the last {v['mesi']} months"
        )
    )
    eccezioni = []
    for chiave, mesi in v.items():



        if not chiave.startswith("mesi_") or mesi < 0:
            continue
        nome = chiave.removeprefix("mesi_")


        nome = F(*(_NOMI_STADI.get(nome) or _NOMI_FONTI.get(nome) or (nome, nome)))
        quanti = F("tutti", "all") if mesi == 0 else F(f"gli ultimi {mesi}", f"the last {mesi}")
        eccezioni.append(f"{nome} {quanti}")
    ore = v.get(CHIAVE_TEMPO_TEMI, 0)
    tempo = (
        F(
            f", i temi delle riunioni al più {ore} ore per run",
            f", meeting topics at most {ore} hours per run",
        )
        if ore
        else ""
    )
    return (
        F(f"i modelli leggono {generale}", f"the models read {generale}")
        + (f", {', '.join(eccezioni)}" if eccezioni else "")
        + tempo
    )


_PER_CHIAVE = {(s.sezione, s.chiave): s for s in SOGLIE}


def _valida(s: Soglia, v) -> bool:
    if isinstance(s.partenza, bool):
        return isinstance(v, bool)
    if isinstance(v, bool) or not isinstance(v, int):
        return False
    return (s.minimo is None or v >= s.minimo) and (s.massimo is None or v <= s.massimo)


def ultima() -> Path:
    ""


    return FILE.with_name(f"{FILE.stem}.ultima-scelta.json")


def _leggi_json(percorso: Path) -> dict | None:
    ""
    try:
        d = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _scritto() -> dict:
    ""
    d = _leggi_json(FILE)
    if d is None:
        d = _leggi_json(ultima())
    return d if d is not None else {}


def avviso_del_file() -> str:
    ""


    if _leggi_json(FILE) is not None:
        return ""
    if _leggi_json(ultima()) is not None:
        return F(
            "Il file delle soglie manca o non si legge, valgono le ultime scelte scritte nella copia.",
            "The thresholds file is missing or unreadable, the last choices written in the copy apply.",
        )
    if FILE.exists():
        return F(
            "Il file delle soglie non si legge, valgono i valori di partenza.",
            "The thresholds file can't be read, the default values apply.",
        )
    return ""


def _sezione(scritto: dict, sezione: str) -> dict:
    ""

    v = scritto.get(sezione)
    return v if isinstance(v, dict) else {}


def leggi() -> dict[str, dict]:
    ""
    scritto = _scritto()
    out: dict[str, dict] = {}
    for s in SOGLIE:
        v = _sezione(scritto, s.sezione).get(s.chiave, s.partenza)
        out.setdefault(s.sezione, {})[s.chiave] = v if _valida(s, v) else s.partenza
    return out



DA_CHI: tuple[str, ...] = ("owner", "secondbrain")


def traccia() -> dict[str, dict]:
    ""


    t = _scritto().get("traccia")
    if not isinstance(t, dict):
        return {}
    return {k: v for k, v in t.items() if isinstance(k, str) and isinstance(v, dict)}


def ha_traccia() -> bool:
    ""


    return isinstance(_scritto().get("traccia"), dict)


def imposta(sezione: str, chiave: str, valore, da: str = "") -> tuple[bool, str]:
    ""




    s = _PER_CHIAVE.get((sezione, chiave))
    if s is None:
        return False, F(
            f"Non conosco la soglia {sezione}.{chiave}.", f"Unknown threshold {sezione}.{chiave}."
        )
    if not _valida(s, valore):
        if isinstance(s.partenza, bool):


            return False, F(
                f"{s.nome} è acceso o spento.", f"{s.nome_en or s.nome} can only be on or off."
            )
        return False, F(
            f"{s.nome} va da {s.minimo} a {s.massimo} {s.unita}.",
            f"{s.nome_en or s.nome} must be between {s.minimo} and {s.massimo} {s.unita_en or s.unita}.",
        ).replace("  ", " ")
    scritto = _scritto()

    scritto[sezione] = {**_sezione(scritto, sezione), chiave: valore}
    adesso = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    scritto["aggiornato"] = adesso


    scritto["da"] = _SIGLA

    vecchia = scritto.get("traccia")
    scritto["traccia"] = {
        **(vecchia if isinstance(vecchia, dict) else {}),
        f"{sezione}.{chiave}": {
            "da": da if da in DA_CHI else "",
            "quando": adesso,
            "valore": valore,
        },
    }
    FILE.parent.mkdir(parents=True, exist_ok=True)
    testo = json.dumps(scritto, ensure_ascii=False, indent=1)
    scrivi_atomico(FILE, testo)


    try:
        scrivi_atomico(ultima(), testo)
    except OSError:
        pass
    return True, ""


def descrivi(sezione: str | None = None, *, tutte: bool = False) -> list[dict]:
    ""














    vigore = leggi()
    if tutte:
        tracce = traccia()
        unite: dict[str, dict] = {}
        for a, b in RIGHE_UNITE:
            unite[a] = {"chiave": b.split(".", 1)[1], "prima": True}
            unite[b] = {"chiave": a.split(".", 1)[1], "prima": False}
        return [
            {
                **_come_prima(s, voce, ("nome", "spiegazione")),
                "nome_en": _di_prima(s, "nome_en", voce["valore"], s.nome_en),
                "spiegazione_en": _di_prima(s, "spiegazione_en", voce["valore"], s.spiegazione_en),
                "titolo": s.nome,
                "titolo_en": s.nome_en,
                "come_funziona": s.spiegazione,
                "come_funziona_en": s.spiegazione_en,
                "gruppo": GRUPPO_DI_SOGLIA.get(f"{s.sezione}.{s.chiave}", ""),
                "riga_con": unite.get(f"{s.sezione}.{s.chiave}"),
                "unita_en": s.unita_en,
                "avanzata": s.avanzata,
                "sezione_nome": NOMI_SEZIONI.get(s.sezione, ("", ""))[0],
                "sezione_nome_en": NOMI_SEZIONI.get(s.sezione, ("", ""))[1],
                "valori_a_parole": {str(k): v[0] for k, v in s.valori_a_parole},
                "valori_a_parole_en": {str(k): v[1] for k, v in s.valori_a_parole},
                "frase": s.frase,
                "frase_en": s.frase_en,
                "vale": s.vale,
                "controllo": s.controllo,
                "passo": s.passo,
                "dietro": s.dietro,
                "posto": {
                    "sezione": POSTO_DI_SEZIONE.get(s.sezione, ("", ""))[0],
                    "foglio": POSTO_DI_SEZIONE.get(s.sezione, ("", ""))[1],
                },
                "traccia": tracce.get(f"{s.sezione}.{s.chiave}"),
            }
            for s, voce in zip(SOGLIE, _descrivi(vigore, None), strict=True)
            if sezione is None or s.sezione == sezione
        ]
    return [
        _come_prima(s, voce, ("nome", "spiegazione"))
        for s, voce in zip(SOGLIE, _descrivi(vigore, None), strict=True)
        if (
            sezione is None and s.sezione not in SEZIONI_NUOVE and s.sezione not in SEZIONI_NASCOSTE
        )
        or s.sezione == sezione
    ]


def _di_prima(s: Soglia, campo: str, valore, ripiego: str) -> str:
    ""
    testo = _DI_PRIMA.get((s.sezione, s.chiave), {}).get(campo)
    if testo is None:
        return ripiego
    return testo.replace("{valore}", str(valore))


def _come_prima(s: Soglia, voce: dict, campi: tuple[str, ...]) -> dict:
    ""

    prima = _DI_PRIMA.get((s.sezione, s.chiave), {})
    return {**voce, **{c: _di_prima(s, c, voce["valore"], "") for c in campi if c in prima}}


def _descrivi(vigore: dict, sezione: str | None) -> list[dict]:
    return [
        {
            "sezione": s.sezione,
            "chiave": s.chiave,

            "tipo": "acceso" if isinstance(s.partenza, bool) else "numero",
            "nome": s.nome,
            "unita": s.unita,
            "valore": vigore[s.sezione][s.chiave],
            "partenza": s.partenza,
            "minimo": s.minimo,
            "massimo": s.massimo,
            "spiegazione": s.spiegazione,
            "cambiata": vigore[s.sezione][s.chiave] != s.partenza,
        }
        for s in SOGLIE
        if sezione is None or s.sezione == sezione
    ]


def frase(sezione: str) -> str:
    ""



    v = leggi()[sezione]
    if sezione == "drive":
        if v["giorni"] == 0:
            periodo = F("tutto lo storico", "the whole history")
        elif v["giorni"] % 365 == 0:
            periodo = F(
                f"gli ultimi {v['giorni'] // 365 * 12} mesi",
                f"the last {v['giorni'] // 365 * 12} months",
            )
        else:
            periodo = F(f"gli ultimi {v['giorni']} giorni", f"the last {v['giorni']} days")
        media = (
            F("con foto, video e audio", "with photos, video and audio")
            if v["media"]
            else F("senza foto, video e audio", "without photos, video and audio")
        )
        riga = F(
            f"{v['tetto_ore']} ore per tentativo, {periodo}, file fino a {v['max_mb']} MB "
            f"({v['max_mb_grandi']} nelle cartelle condivise grandi), {media}",
            f"{v['tetto_ore']} hours per attempt, {periodo}, files up to {v['max_mb']} MB "
            f"({v['max_mb_grandi']} in {_EN['drive.grandi']}), {media}",
        )
        return riga
    if sezione == "guardiano":
        modo = (
            F("ferma uno step solo per pericolo", "stops a step only for danger")
            if v["solo_pericolo"]
            else F(
                "ferma uno step oltre una volta e mezza il budget",
                "stops a step beyond one and a half times the budget",
            )
        )
        return F(
            f"{modo}, almeno il {v['memoria_minima']}% della RAM alla pipeline a Mac tranquillo",
            f"{modo}, at least {v['memoria_minima']}% of the RAM to the pipeline when the Mac is calm",
        )
    if sezione == "rumore":
        dubbi = (
            F("contano", "count")
            if v["dubbi_contano"]
            else F("non contano finché non rispondi", "do not count until you reply")
        )
        massa = F("conta", "counts") if v["massa_conta"] else F("non conta", "does not count")
        return F(
            f"il rumore non pesa mai, i casi dubbi {dubbi}, la mail di massa di chi conosci {massa}",
            f"noise never weighs, uncertain cases {dubbi}, bulk email from people you know {massa}",
        )
    if sezione == "lettura":
        return F(
            f"i dati nuovi diventano arancio dopo {v['ore_attesa']} ore senza rilettura",
            f"new data turns orange after {v['ore_attesa']} hours without a re-read",
        )
    if sezione == "firma":
        return F(
            f"l'installatore avvisa {v['giorni_avviso']} giorni prima che scada la firma di {_SIGLA}",
            f"the installer warns {v['giorni_avviso']} days before the {_SIGLA} signature expires",
        )
    if sezione == "plaud":
        if not v["trascrivi"]:
            return F(
                "le trascrizioni che mancano non si chiedono a Plaud",
                "the missing transcriptions are not requested from Plaud",
            )
        return F(
            f"si chiedono a Plaud le trascrizioni che mancano, da {v['soglia_secondi']} secondi in su, "
            f"fino a {v['minuti_giorno']} minuti al giorno",
            f"the missing transcriptions are requested from Plaud, from {v['soglia_secondi']} seconds up, "
            f"up to {v['minuti_giorno']} minutes a day",
        )
    if sezione == "modelli":
        return _frase_modelli(v)
    if sezione == "run":
        return (
            F(
                "il full run chiede una seconda conferma",
                "the full run asks for a second confirmation",
            )
            if v["doppia_conferma"]
            else F("il full run parte dal foglio", "the full run starts from the sheet")
        )
    if sezione == "disco":
        return F(
            f"attenzione sotto il {v['attenzione_pct']}% libero o {v['autonomia_attenzione_giorni']} giorni di autonomia, "
            f"errore sotto il {v['errore_pct']}% o {v['autonomia_errore_giorni']} giorni, raffica oltre "
            f"{v['raffica_gb_ora']} GB all'ora",
            f"warning below {v['attenzione_pct']}% free or {v['autonomia_attenzione_giorni']} days left, "
            f"error below {v['errore_pct']}% or {v['autonomia_errore_giorni']} days, burst over "
            f"{v['raffica_gb_ora']} GB per hour",
        )
    return ", ".join(f"{k} {x}" for k, x in v.items())


def _argomenti_drive(args: tuple[str, ...], d: dict) -> tuple[str, ...]:
    ""
    out: list[str] = []
    salta = False
    for i, a in enumerate(args):
        if salta:
            salta = False
            continue
        if a in ("--days", "--max-size-mb", "--max-size-mb-grandi", "--esportazioni-insieme"):
            salta = i + 1 < len(args)
            continue
        if a == "--include-media":
            continue
        out.append(a)
    out += ["--days", str(d["giorni"]), "--max-size-mb", str(d["max_mb"])]
    out += ["--max-size-mb-grandi", str(d["max_mb_grandi"])]

    if d.get("esportazioni_insieme", 1) > 1:
        out += ["--esportazioni-insieme", str(d["esportazioni_insieme"])]
    if d["media"]:
        out.append("--include-media")
    return tuple(out)


def applica_al_piano(piano) -> list:
    ""
    d = leggi()["drive"]
    out = []
    for p in piano:
        if getattr(p, "sorgente", None) == "gdrive":
            p = dataclasses.replace(
                p, args=_argomenti_drive(tuple(p.args), d), timeout_s=d["tetto_ore"] * 3600
            )
        out.append(p)
    return out


if __name__ == "__main__":

    for r in descrivi():
        segno = F("cambiata", "changed") if r["cambiata"] else F("di partenza", "default")
        print(
            F(
                f"{r['sezione']}.{r['chiave']:<10} {r['valore']!s:>6} {r['unita']:<6} ({segno}, partenza {r['partenza']})",
                f"{r['sezione']}.{r['chiave']:<10} {r['valore']!s:>6} {r['unita']:<6} ({segno}, default {r['partenza']})",
            )
        )

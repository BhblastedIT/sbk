""
































from __future__ import annotations

import datetime
import sys
from pathlib import Path

_QUI = str(Path(__file__).resolve().parent)
_TOOLS = str(Path(__file__).resolve().parents[1])
for _p in (_TOOLS, _QUI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sb_forma  # noqa: E402
from audio import (

    au_libreria as _libreria,  # noqa: E402
)
from audio import (

    au_scheda as _scheda,  # noqa: E402
)


from sb_lingua import Coppie, L, inglese, scegli  # noqa: E402, F401


def _sigla_dell_edizione() -> str:
    ""


    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location("sb_nome_app", Path(_QUI) / "sb_nome_app.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return str(modulo.SIGLA)

    except Exception:  # noqa: BLE001
        return "SB"


_SIGLA = _sigla_dell_edizione()

TESTI: Coppie = {


    "zona_nome": ("Audio", "Audio"),
    "zona_aiuto": (
        "Le tue registrazioni, le call, le riunioni e i memo, da Plaud e dagli altri strumenti, con chi parla in ognuna.",
        "Your recordings, calls, meetings and memos, from Plaud and the other tools, with who speaks in each one.",
    ),
    "zona_aiuto_numero": (
        "Il numero dice quante domande ti aspettano.",
        "The number says how many questions are waiting for you.",
    ),
    "titolo": ("Audio", "Audio"),
    "sottotitolo": (
        "Tutto quello che hai registrato, con qualunque strumento, e chi parla in ogni registrazione.",
        "Everything you recorded, with any tool, and who speaks in each recording.",
    ),

    "vista_tutte": ("Tutte", "All"),
    "vista_chi_parla": ("Chi parla", "Who speaks"),
    "vista_domande": ("Domande", "Questions"),
    "vista_voci": ("Voci", "Voices"),
    "vista_strumenti": ("Strumenti", "Tools"),

    "vista_lavoro": ("Il lavoro sui nomi", "Naming work"),
    "aiuto_vista_tutte": (
        "Tutte le registrazioni, dalla più recente, da ogni strumento.",
        "All recordings, newest first, from every tool.",
    ),
    "aiuto_vista_chi_parla": (
        "Chi parla nelle ultime registrazioni Plaud e quanto siamo sicuri di ogni nome.",
        "Who speaks in the latest Plaud recordings and how sure we are of each name.",
    ),
    "aiuto_vista_domande": (
        "Gli speaker dove una tua risposta dà il nome a più minuti. Rispondi con un clic.",
        "Speakers where one answer from you names the most minutes. Answer with a click.",
    ),
    "aiuto_vista_voci": (
        "Le persone che riconosciamo dalla voce, con le loro impronte, da dove viene ogni impronta e quanta voce abbiamo.",
        "The people we recognize by voice, with their voiceprints, where each voiceprint comes from and how much voice we have.",
    ),
    "aiuto_vista_strumenti": (
        "Da dove arrivano le registrazioni, fino a quando e che cosa dà ogni strumento.",
        "Where the recordings come from, how recent they are and what each tool gives.",
    ),
    "aiuto_vista_lavoro": (
        "Quali registrazioni hanno già i nomi, quali sono da fare e dove il modello fa fatica.",
        "Which recordings already have names, which are still to do and where the model struggles.",
    ),

    "testa_totale": (
        "{n} registrazioni da {k} strumenti, l'ultima {quando}.",
        "{n} recordings from {k} tools, the last one {quando}.",
    ),
    "testa_totale_una_fonte": (
        "{n} registrazioni da {fonte}, l'ultima {quando}.",
        "{n} recordings from {fonte}, the last one {quando}.",
    ),

    "testa_totale_senza_quando": (
        "{n} registrazioni da {k} strumenti.",
        "{n} recordings from {k} tools.",
    ),
    "testa_totale_una_fonte_senza_quando": (
        "{n} registrazioni da {fonte}.",
        "{n} recordings from {fonte}.",
    ),
    "testa_totale_una_fonte_senza_quando_uno": (
        "Una registrazione da {fonte}.",
        "One recording from {fonte}.",
    ),
    "testa_totale_telefono_senza_quando": (
        "{n} registrazioni dal telefono e dai file che hai aggiunto, nessuna con una data certa.",
        "{n} recordings from your phone and the files you added, none with a confirmed date.",
    ),
    "testa_totale_telefono_senza_quando_uno": (
        "Una registrazione dal telefono o da un file che hai aggiunto, senza una data certa.",
        "One recording from your phone or a file you added, without a confirmed date.",
    ),
    "testa_totale_una_fonte_uno": (
        "Una registrazione da {fonte}, {quando}.",
        "One recording from {fonte}, {quando}.",
    ),
    "testa_nomi_plaud": (
        "{m} registrazioni Plaud su {n} hanno un nome su ogni speaker.",
        "{m} Plaud recordings out of {n} have a name on every speaker.",
    ),
    "testa_nomi_piattaforma": (
        "Su queste registrazioni i nomi li scrive lo strumento della call.",
        "On these recordings the names come from the call tool.",
    ),
    "testa_doppie": (
        "{g} registrate da più strumenti, ognuna conta una volta.",
        "{g} recorded by more than one tool, each counted once.",
    ),
    "testa_doppie_uno": (
        "Una registrata da più strumenti, conta una volta.",
        "One recorded by more than one tool, counted once.",
    ),
    "testa_pezzi": (
        "{g} lunghe tagliate in pezzi, ognuna conta una volta.",
        "{g} long ones cut into parts, each counted once.",
    ),
    "testa_pezzi_uno": (
        "Una lunga tagliata in pezzi, conta una volta.",
        "One long one cut into parts, counted once.",
    ),
    "testa_domande": ("{d} domande per te", "{d} questions for you"),
    "testa_domande_uno": ("Una domanda per te", "One question for you"),
    "testa_fonti_ferme": (
        "Da {fonti} niente di nuovo dal {data}.",
        "Nothing new from {fonti} since {data}.",
    ),
    "letto_alle": ("Aggiornato alle {ora}", "Updated at {ora}"),
    "testa_totale_telefono": (
        "{n} registrazioni dal telefono e dai file che hai aggiunto, l'ultima {quando}.",
        "{n} recordings from your phone and the files you added, the last one {quando}.",
    ),
    "testa_totale_telefono_uno": (
        "Una registrazione dal telefono o da un file che hai aggiunto, {quando}.",
        "One recording from your phone or a file you added, {quando}.",
    ),
    "testa_nomi_fonti": (
        "Su {fonti} i nomi li scrive lo strumento.",
        "On {fonti} the names come from the tool.",
    ),
    "testa_file_da_completare_n": ("{n} file da completare", "{n} files to complete"),
    "testa_file_da_completare_uno": ("Un file da completare", "One file to complete"),
    "testa_file_da_portare_n": (
        "{n} file aspettano nella cartella d'ingresso",
        "{n} files are waiting in the drop folder",
    ),
    "testa_file_da_portare_uno": (
        "Un file aspetta nella cartella d'ingresso",
        "One file is waiting in the drop folder",
    ),

    "cerca_segnaposto": (
        "Cerca titoli, persone, temi e parole dette",
        "Search titles, people, topics and what was said",
    ),
    "cerca_nessuno": ("Nessuna registrazione per «{q}».", "No recordings for “{q}”."),

    "elenco_trovate_n": ("{n} registrazioni trovate", "{n} recordings found"),
    "elenco_trovate_uno": ("Una registrazione trovata", "One recording found"),

    "cerca_parlato_non_si_legge": (
        "Nelle parole dette adesso non si cerca. Titoli, persone e temi sì.",
        "What was said can't be searched right now. Titles, people and topics can.",
    ),

    "cerca_trovate_n": ("{n} registrazioni per «{q}»", "{n} recordings for “{q}”"),
    "cerca_trovate_uno": ("Una registrazione per «{q}»", "One recording for “{q}”"),
    "cerca_nel_parlato": (
        "trovato nel parlato, al minuto {minuto}",
        "found in what was said, at minute {minuto}",
    ),

    "cerca_nel_titolo": ("trovato nel titolo", "found in the title"),
    "cerca_fra_le_persone": ("trovato fra chi c'era", "found among the people there"),
    "cerca_nel_tema": ("trovato nel tema", "found in the topic"),
    "filtri": ("Filtri", "Filters"),
    "filtro_strumenti_tutti": ("Tutti gli strumenti", "All tools"),
    "filtro_tipo": ("Tipo", "Type"),
    "filtro_periodo": ("Periodo", "Period"),
    "filtro_persona": ("Con chi", "With whom"),
    "filtro_stato_nomi": ("Nomi", "Names"),
    "filtro_con_domande": ("Solo con domande", "Only with questions"),
    "filtro_piu_strumenti": ("Registrate da più strumenti", "Recorded by more than one tool"),
    "filtro_forse_stessa": ("Forse la stessa", "Maybe the same"),
    "filtro_togli": ("Togli i filtri", "Clear filters"),
    "gruppo_oggi": ("Oggi", "Today"),
    "gruppo_ieri": ("Ieri", "Yesterday"),
    "gruppo_settimana": ("La settimana del {data}", "Week of {data}"),
    "gruppo_oggi_data": ("Oggi, {data}", "Today, {data}"),
    "gruppo_ieri_data": ("Ieri, {data}", "Yesterday, {data}"),

    "gruppo_giorno": ("{data}", "{data}"),
    "azione_mostra_altre": ("Mostra altre", "Show more"),
    "azione_collega": ("Collega uno strumento", "Connect a tool"),

    "segno_domanda": ("domanda per te", "question for you"),
    "segno_da_completare": ("da completare", "to complete"),
    "segno_senza_nome_n": ("+{n} senza nome", "+{n} unnamed"),
    "segno_tua_voce": ("ha la tua voce", "has your voice"),
    "durata_min": ("{n} min", "{n} min"),
    "quando_da_a": ("dalle {ora} alle {fine}", "from {ora} to {fine}"),
    "quando_oggi": ("oggi alle {ora}", "today at {ora}"),
    "quando_ieri": ("ieri alle {ora}", "yesterday at {ora}"),
    "quando_giorno": ("{data} alle {ora}", "{data} at {ora}"),
    "quando_oggi_corto": ("oggi", "today"),
    "quando_ieri_corto": ("ieri", "yesterday"),
    "quando_il": ("il {data}", "on {data}"),
    "gruppo_senza_data": ("Senza data", "No date"),
    "durata_ore": ("{h} h {m} min", "{h} h {m} min"),
    "durata_ore_tonde": ("{h} h", "{h} h"),
    "durata_meno_di_un_minuto": ("meno di un minuto", "less than a minute"),
    "segno_senza_data": ("senza data certa", "date not sure"),
    "segno_voce_mista": ("più persone in questo speaker", "several people in this speaker"),



    "righe_persona": ("{nome} ({durata})", "{nome} ({durata})"),
    "righe_elenco": ("{primi} e {ultimo}", "{primi} and {ultimo}"),
    "righe_anche_uno": (
        "In questo speaker parla anche {nome}, {durata}",
        "{nome} also speaks in this speaker, {durata}",
    ),
    "righe_anche_n": (
        "In questo speaker parlano anche {persone}",
        "{persone} also speak in this speaker",
    ),
    "righe_anche_tu": (
        "In questo speaker parli anche tu, {durata}",
        "You also speak in this speaker, {durata}",
    ),
    "righe_e_senza_nome": (
        "{frase}, e {durata} senza nome",
        "{frase}, and {durata} without a name",
    ),
    "righe_solo_senza_nome": (
        "In questo speaker ci sono anche {durata} senza nome",
        "This speaker also has {durata} without a name",
    ),
    "righe_nome_non_sicuro": (
        "Su Plaud alcune righe di questo speaker portano un nome che non è sicuro, {durata}",
        "On Plaud some lines of this speaker carry a name that isn't confirmed, {durata}",
    ),

    "righe_nomi_non_sicuri": (
        "Su Plaud alcune righe di questo speaker portano nomi che non sono sicuri, {durata}",
        "On Plaud some lines of this speaker carry names that aren't confirmed, {durata}",
    ),

    "nomi_tutti": ("nomi su ogni speaker", "names on every speaker"),
    "nomi_da_finire": ("nomi da finire", "names to finish"),
    "nomi_nessuno": ("nessun nome", "no names"),
    "nomi_non_serve": ("niente da nominare", "nothing to name"),

    "tipo_call": ("Call", "Video call"),
    "tipo_telefonata": ("Telefonata", "Phone call"),
    "tipo_di_persona": ("Di persona", "In person"),
    "tipo_una_voce": ("Una voce", "One voice"),
    "tipo_vocale": ("Vocale", "Voice message"),
    "tipo_non_si_sa": ("Non si sa", "Unknown"),

    "tipo_non_si_sa_testa": (
        "tipo di registrazione non riconosciuto",
        "recording type not recognized",
    ),
    "tipo_forse": ("{tipo}, forse", "{tipo}, maybe"),

    "tipo_perche_detto_da_te": ("l'hai detto tu", "you said so"),
    "tipo_perche_piattaforma_online": (
        "lo dice la piattaforma della riunione",
        "the meeting platform says so",
    ),
    "tipo_perche_appunti_meet": ("ci sono gli appunti di Gemini", "there are Gemini notes"),
    "tipo_perche_gemello_online": (
        "registrata anche dalla piattaforma della call",
        "also recorded by the call platform",
    ),
    "tipo_perche_huddle": ("è un huddle di Slack", "it's a Slack huddle"),
    "tipo_perche_verbale": ("c'è il verbale di una riunione", "there are meeting notes"),
    "tipo_perche_memo": ("è un memo vocale", "it's a voice memo"),
    "tipo_perche_vocale": ("è un messaggio vocale", "it's a voice message"),
    "tipo_perche_dalla_fonte": ("lo dice lo strumento", "the tool says so"),
    "tipo_perche_voce_al_telefono": (
        "una voce arriva dal telefono",
        "one voice comes over the phone",
    ),
    "tipo_perche_una_voce": ("parla una voce sola", "only one voice speaks"),

    "tipo_perche_nome_del_file": (
        "il file si chiama come un vocale di WhatsApp",
        "the file is named like a WhatsApp voice message",
    ),
    "tipo_perche_file_caricato": (
        "è un file caricato, da solo non dice che cosa è successo",
        "it's an uploaded file, on its own it doesn't say what happened",
    ),
    "tipo_perche_nessun_indizio": ("nessun indizio", "nothing points to a type"),

    "con_registratore": ("col registratore Plaud", "with the Plaud recorder"),
    "con_app": ("con l'app Plaud sul telefono o sul Mac", "with the Plaud app on phone or Mac"),
    "con_file_caricato": ("file caricato su Plaud", "file uploaded to Plaud"),
    "con_esempio": ("esempio di Plaud", "Plaud sample"),
    "con_telefono": (
        "dal telefono o da un altro registratore",
        "from the phone or another recorder",
    ),

    "fonte_plaud": ("Plaud", "Plaud"),
    "fonte_tactiq": ("Tactiq", "Tactiq"),
    "fonte_attio": ("Attio", "Attio"),
    "fonte_gemini": ("Appunti di Gemini", "Gemini notes"),
    "fonte_meet": ("Registrazioni di Meet", "Meet recordings"),
    "fonte_memo": ("Memo Vocali", "Voice Memos"),
    "fonte_whatsapp": ("Vocali di WhatsApp", "WhatsApp voice messages"),
    "fonte_slack": ("Clip e huddle di Slack", "Slack clips and huddles"),
    "fonte_posta": ("Verbali arrivati per posta", "Meeting notes by email"),
    "fonte_file": ("File aggiunti", "Added files"),

    "fonte_google_drive": ("Google Drive", "Google Drive"),
    "fonte_account": ("{fonte}, {account}", "{fonte}, {account}"),

    "strumento_da_solo": ("arriva da solo", "comes in on its own"),
    "strumento_a_mano": ("si aggiorna a mano", "updated by hand"),
    "strumento_da_collegare": ("da collegare", "to connect"),
    "strumento_a_parte": ("a parte", "set aside"),
    "strumento_chiuso": ("chiuso, non arriva più niente", "closed, nothing arrives anymore"),
    "strumento_file_aggiunti": ("li aggiungi tu", "you add them"),

    "strumento_dalla_app": ("arrivano dall'app Memo Vocali", "they come from the Voice Memos app"),
    "strumento_dalla_app_il": (
        "arrivano dall'app Memo Vocali, ultima copia il {data}",
        "they come from the Voice Memos app, last copied on {data}",
    ),

    "strumento_da_trascrivere_n": ("{n} memo da trascrivere.", "{n} memos to transcribe."),
    "strumento_da_trascrivere_uno": ("Un memo da trascrivere.", "One memo to transcribe."),

    "strumento_audio_nella_app_n": (
        "{n} memo hanno l'audio solo nell'app Memo Vocali.",
        "{n} memos have their audio only in the Voice Memos app.",
    ),
    "strumento_audio_nella_app_uno": (
        "Un memo ha l'audio solo nell'app Memo Vocali.",
        "One memo has its audio only in the Voice Memos app.",
    ),

    "cattura_audio_nella_app": ("audio rimasto nell'app", "audio left in the app"),
    "strumento_dalla_app_non_letta": (
        "I memo nuovi entrano quando l'aggiornamento parte dal terminale.",
        "New memos come in when the update runs from the terminal.",
    ),
    "strumento_fermo": ("niente di nuovo dal {data}", "nothing new since {data}"),
    "strumento_ultimo_incontro": ("ultimo incontro il {data}", "latest meeting on {data}"),
    "strumento_ultima_registrazione": (
        "ultima registrazione il {data}",
        "latest recording on {data}",
    ),
    "strumento_scaricato": ("scaricato il {data}", "downloaded on {data}"),
    "strumento_registrazioni": ("{n} registrazioni", "{n} recordings"),
    "strumento_registrazioni_uno": ("Una registrazione", "One recording"),
    "strumento_legate": ("{k} anche in un altro strumento", "{k} also in another tool"),

    "strumento_conto_elenco_n": ("{n} nell'elenco", "{n} in the list"),
    "strumento_conto_elenco_uno": ("Una nell'elenco", "One in the list"),
    "strumento_conto_riunioni_n": ("{n} riunioni", "{n} meetings"),
    "strumento_conto_riunioni_uno": ("Una riunione", "One meeting"),
    "strumento_conto_chiamate_n": ("{n} chiamate", "{n} calls"),
    "strumento_conto_chiamate_uno": ("Una chiamata", "One call"),
    "strumento_conto_file_n": ("{n} file", "{n} files"),
    "strumento_conto_file_uno": ("Un file", "One file"),
    "strumento_conto_video_n": ("{n} video", "{n} videos"),
    "strumento_conto_video_uno": ("Un video", "One video"),
    "strumento_conto_memo_n": ("{n} memo", "{n} memos"),
    "strumento_conto_memo_uno": ("Un memo", "One memo"),
    "strumento_come_entra": ("Come entra", "How it comes in"),
    "strumento_cosa_da": ("Che cosa dà", "What it gives"),
    "strumento_cosa_manca": ("Che cosa manca", "What is missing"),
    "strumenti_non_collegati": ("Non collegati", "Not connected"),
    "strumenti_da_collegare": ("Altri strumenti da collegare", "Other tools you can connect"),

    "strumento_altro_account": ("Un altro account di {fonte}", "Another {fonte} account"),
    "strumento_non_letto": ("non ancora letto", "not read yet"),
    "col_strumento": ("Strumento", "Tool"),
    "col_stato": ("Stato", "Status"),
    "col_fino_al": ("L'ultima", "Latest"),
    "col_registrazioni": ("Registrazioni", "Recordings"),


    "col_quante": ("Quante", "How many"),
    "col_audio": ("Audio", "Audio"),
    "col_testo": ("Testo", "Text"),
    "col_voci_separate": ("Voci separate", "Voices split"),
    "col_nomi": ("Nomi", "Names"),
    "strumento_solo_numero": (
        "{n}, senza audio né testo sul Mac. Si contano e basta.",
        "{n}, with no audio or text on the Mac. They are only counted.",
    ),
    "segno_audio": ("audio", "audio"),
    "segno_testo": ("testo", "text"),
    "segno_voci_separate": ("voci separate", "separate voices"),
    "segno_nomi": ("nomi", "names"),
    "valore_si": ("sì", "yes"),
    "valore_in_parte": ("in parte", "partly"),
    "valore_no": ("no", "no"),
    "audio_sul_mac": ("sul Mac", "on the Mac"),
    "audio_su_fonte": ("su {fonte}", "in {fonte}"),
    "manca_audio": ("L'audio resta su {fonte}.", "The audio stays in {fonte}."),

    "manca_audio_mai": ("Con {fonte} l'audio non c'è.", "There's no audio from {fonte}."),
    "manca_testo": ("Il testo non c'è.", "There is no text."),
    "manca_nomi": ("Gli speaker non hanno un nome.", "The speakers have no names."),
    "nomi_da_strumento": ("i nomi li scrive {fonte}", "{fonte} writes the names"),
    "nomi_dal_lavoro": (
        "i nomi li diamo noi, con le tue risposte",
        "we give the names, with your answers",
    ),
    "audio_mai": ("niente audio", "no audio"),
    "file_da_portare": ("{n} file nella cartella d'ingresso", "{n} files in the drop folder"),
    "file_da_portare_uno": ("Un file nella cartella d'ingresso", "One file in the drop folder"),

    "sezione_chi_parla": ("Chi parla", "Who speaks"),
    "sezione_cerano_anche": ("C'erano anche", "Also there"),
    "cerano_anche_n": (
        "C'erano anche {n} persone che non hanno parlato",
        "{n} more people were there and didn't speak",
    ),
    "cerano_anche_uno": (
        "C'era anche una persona che non ha parlato",
        "One more person was there and didn't speak",
    ),
    "sezione_registrata_da": ("Registrata da", "Recorded by"),
    "sezione_trascrizione": ("La trascrizione", "Transcript"),
    "sezione_di_cosa": ("Di cosa si è parlato", "What it was about"),
    "sezione_tue_note": ("Le tue note", "Your notes"),
    "sezione_il_giorno": ("Il giorno", "That day"),
    "aiuto_il_giorno": (
        "Dove eri e che cosa c'era nel calendario quel giorno.",
        "Where you were and what was in your calendar that day.",
    ),
    "giorno_calendario": ("Nel calendario quel giorno", "In the calendar that day"),
    "cerano_anche_da": (
        "{fonte} li mette fra le persone della riunione.",
        "{fonte} lists them among the people in the meeting.",
    ),
    "registrata_voci_da": ("Voci e audio da {fonte}", "Voices and audio from {fonte}"),
    "voce_in_fonte": ("su {fonte} questa voce è {persona}", "in {fonte} this voice is {persona}"),
    "trascrizione_voci_n": ("{n} speaker", "{n} speakers"),
    "trascrizione_voci_uno": ("uno speaker", "one speaker"),
    "cerca_trascrizione": ("Cerca nella trascrizione", "Search the transcript"),
    "azione_mostra_tutto": ("Mostra tutto", "Show all"),
    "azione_di_piu": ("Di più", "More"),
    "aiuto_tue_note": (
        "Le note che hai scritto su {fonte} per questa registrazione.",
        "The notes you wrote in {fonte} on this recording.",
    ),
    "resto_incontro": ("L'incontro", "The meeting"),
    "resto_incontro_dettaglio": (
        "In {app}, col giorno e le persone che hanno parlato.",
        "In {app}, with the day and the people who spoke.",
    ),
    "resto_persone": ("Le persone", "People"),
    "resto_persona_senza_nome": (
        "non in {app} finché non ha un nome",
        "not in {app} until it has a name",
    ),
    "resto_task": ("Task da qui", "Tasks from here"),
    "resto_task_in_attivita": ("in Attività, fatta il {data}", "in Tasks, created on {data}"),
    "sezione_resto": ("Nel resto di {app}", "In the rest of {app}"),
    "resto_incontro_si": ("L'incontro è in {app}.", "The meeting is in {app}."),
    "resto_incontro_no": (
        "L'incontro non è ancora in {app}.",
        "The meeting isn't in {app} yet.",
    ),

    "resto_registrazione": ("La registrazione", "The recording"),
    "resto_registrazione_dettaglio": (
        "In {app}, col giorno e chi ha parlato.",
        "In {app}, with the day and who spoke.",
    ),
    "resto_registrazione_si": (
        "La registrazione è in {app}.",
        "The recording is in {app}.",
    ),
    "resto_registrazione_no": (
        "La registrazione non è in {app}.",
        "The recording isn't in {app}.",
    ),
    "resto_persona_si": ("in {app}", "in {app}"),
    "resto_persona_no": ("non in {app}", "not in {app}"),
    "resto_task_n": ("{n} task nate da qui", "{n} tasks created from here"),
    "resto_task_uno": ("Una task nata da qui", "One task created from here"),
    "resto_task_nessuna": ("Nessuna task nata da qui", "No tasks created from here"),
    "azione_fai_task": ("Fai una task", "Create a task"),
    "esito_task_fatta": ("Task fatta, la trovi in Attività.", "Task created, it's in Tasks."),

    "sezione_temi": ("Temi", "Topics"),
    "temi_n": ("{n} temi", "{n} topics"),
    "temi_uno": ("Un tema", "One topic"),
    "temi_proposti": (
        "Divisi dal modello, da verificare.",
        "Split by the model, still to be checked.",
    ),
    "tema_senza_titolo": ("Tema senza titolo", "Untitled topic"),
    "tema_minuti": ("min {tratti}", "min {tratti}"),
    "tema_battute": ("battute {tratti}", "lines {tratti}"),
    "tema_delicato": (
        "Personale, qui solo il titolo e dove se ne parla.",
        "Personal, only the title and where it comes up.",
    ),
    "tema_decisioni": ("Decisioni", "Decisions"),
    "tema_impegni": ("Impegni", "Commitments"),
    "tema_progetti": ("Progetto", "Project"),

    "tema_proposto": ("proposto", "proposed"),
    "tema_confermato": ("confermato", "confirmed"),
    "tema_progetto_riservato": ("Progetto riservato", "Private project"),
    "impegno_chi_a": ("{chi} a {a_chi}", "{chi} to {a_chi}"),
    "impegno_entro": ("entro il {data}", "by {data}"),
    "impegno_minuto": ("al minuto {ora}", "at {ora}"),
    "impegno_battuta": ("alla battuta {numero}", "at line {numero}"),
    "impegno_descrizione": (
        "Nata da un impegno della registrazione {titolo} del {giorno}, nel tema {tema}, {dove}.",
        "Created from a commitment in the recording {titolo} of {giorno}, in the topic {tema}, {dove}.",
    ),
    "impegno_descrizione_senza_punto": (
        "Nata da un impegno della registrazione {titolo} del {giorno}, nel tema {tema}.",
        "Created from a commitment in the recording {titolo} of {giorno}, in the topic {tema}.",
    ),
    "impegno_task_c_era": (
        "C'era già una task per questo impegno, la trovi in Attività.",
        "There was already a task for this commitment, it's in Tasks.",
    ),
    "gesto_no_impegno_sconosciuto": (
        "Questo impegno non c'è più fra i temi della registrazione.",
        "This commitment is no longer among the recording's topics.",
    ),
    "gesto_no_impegno_task_eliminata": (
        "La task di questo impegno è fra le eliminate, non ne ho fatta un'altra.",
        "The task for this commitment is among the deleted ones, I did not make another.",
    ),
    "azione_apri_fonte": ("Apri su {fonte}", "Open in {fonte}"),
    "aiuto_apri_registrazione": (
        "Apre la registrazione qui, con chi parla e la trascrizione.",
        "Opens the recording here, with who speaks and the transcript.",
    ),
    "azione_pausa": ("Pausa", "Pause"),
    "gesto_non_so": ("Non so se è andata. Rileggo.", "Not sure it went through. Re-reading."),
    "azione_ascolta": ("Ascolta", "Listen"),
    "azione_ascolta_fonte": ("Ascolta su {fonte}", "Listen in {fonte}"),

    "ascolto_apri_su": ("Apri su {dove}", "Open in {dove}"),
    "ascolto_altrove": (
        "L'audio sta su {fonte}. Si ascolta da lì.",
        "The audio is in {fonte}. Listen there.",
    ),

    "testo_altrove": (
        "Il testo sta su {dove}. Si legge da lì.",
        "The text is in {dove}. Read it there.",
    ),

    "ascolto_apri_messaggio": ("Apri il messaggio", "Open the email"),
    "testo_nel_messaggio": (
        "Il testo sta nel messaggio. Si legge da lì.",
        "The text is in the email. Read it there.",
    ),
    "solo_testo": ("Di questa c'è solo il testo.", "Only the text of this one is here."),
    "senza_testo": (
        "Di questa non c'è il testo. Si apre su {fonte}.",
        "There's no text for this one. It opens in {fonte}.",
    ),

    "memo_audio_nella_app": (
        "L'audio è rimasto nell'app Memo Vocali, su questo Mac non è stato scaricato.",
        "The audio stayed in the Voice Memos app, it hasn't been downloaded to this Mac.",
    ),

    "senza_testo_trascrivi": (
        "Di questa non c'è ancora il testo. Si può trascrivere qui.",
        "There's no text for this one yet. You can transcribe it here.",
    ),
    "voci_non_separate": ("Le voci non sono ancora separate.", "The voices aren't split yet."),
    "al_minuto": ("al minuto", "at minute"),
    "tu": ("Tu", "You"),
    "azione_rileggi": ("Rileggi", "Re-read"),

    "riga_anche_da": ("registrata anche da {fonte}", "also recorded by {fonte}"),
    "riga_n_volte": ("registrata {n} volte", "recorded {n} times"),
    "cattura_audio_testo": ("audio e testo", "audio and text"),
    "cattura_solo_testo": ("solo testo", "text only"),
    "cattura_solo_audio": ("solo audio", "audio only"),
    "cattura_testo_da_qui": ("il testo viene da qui", "text shown from here"),
    "segno_forse_stessa": ("forse la stessa", "maybe the same"),
    "forse_stessa": (
        "Forse è la stessa riunione di {fonte} delle {ora}.",
        "Maybe the same meeting as the {fonte} one at {ora}.",
    ),
    "domanda_stessa": ("È la stessa riunione?", "Same meeting?"),
    "azione_unisci": ("Sì, è la stessa", "Yes, same one"),
    "azione_diverse": ("No, sono diverse", "No, they're different"),
    "azione_stacca": ("Stacca", "Detach"),
    "aiuto_stacca": (
        "Non è la stessa riunione. Questa registrazione torna da sola e non si riattacca più da sé.",
        "Not the same meeting. This recording goes back to being on its own and won't be joined again by itself.",
    ),
    "esito_unite": ("Unite.", "Merged."),
    "esito_staccata": ("Staccata.", "Detached."),

    "esito_annullato": ("Annullato.", "Undone."),
    "esito_diverse": ("Va bene, restano separate.", "Okay, they stay separate."),
    "esito_principale": ("Le voci ora vengono da qui.", "The voices now come from this one."),
    "azione_annulla_gesto": ("Annulla", "Undo"),
    "perche_da_te": ("unite da te", "merged by you"),
    "perche_parole": (
        "unite perché dicono le stesse parole",
        "merged because they share the same words",
    ),
    "perche_pezzi": ("pezzi della stessa registrazione lunga", "parts of the same long recording"),

    "perche_orario": ("stessa ora e titolo simile", "same time and similar title"),

    "perche_parlato_in_parte": (
        "qualche parola in comune, non abbastanza per unirle",
        "some words in common, not enough to merge them",
    ),
    "anche_in": (
        "Questa registrazione copre anche «{titolo}».",
        "This recording also covers “{titolo}”.",
    ),


    "anche_in_copre": (
        "Questa registrazione copre anche {cosa}.",
        "This recording also covers {cosa}.",
    ),
    "anche_in_dentro": (
        "Questa registrazione sta dentro {cosa}.",
        "This recording is part of {cosa}.",
    ),
    "anche_in_titolo": ("«{titolo}»", "“{titolo}”"),
    "anche_in_senza_titolo": ("la registrazione di {fonti}", "the {fonti} recording"),
    "azione_principale": ("Usa questa per le voci", "Use this one for the voices"),
    "azione_stacca_fonte": ("Stacca {fonte}", "Detach {fonte}"),
    "forse_stessa_senza_testo": (
        "{fonte} delle {ora}, stessa ora e titolo simile. Non ha il testo, quindi le parole non si possono confrontare.",
        "{fonte} at {ora}, same time and a similar title. It has no text, so the words can't be compared.",
    ),

    "cattura_trascritta": ("trascritta", "transcribed"),
    "cattura_arrivata": ("arrivata, non ancora letta", "arrived, not read yet"),
    "cattura_fallita": ("Plaud non è riuscito a trascriverla", "Plaud couldn't transcribe it"),

    "cattura_vuota": (
        "quasi vuota, meno di un minuto di parlato",
        "almost empty, under a minute of speech",
    ),
    "cattura_sostituita": (
        "tagliata in pezzi, si leggono i pezzi",
        "cut into parts, the parts are read",
    ),
    "cattura_sparita": ("non c'è più su {fonte}", "no longer in {fonte}"),
    "cattura_solo_appunti": ("solo gli appunti, senza trascrizione", "notes only, no transcript"),

    "cattura_nomi_nessuno": ("nessun nome", "no names"),
    "cattura_nomi_in_parte": ("nomi su alcuni speaker", "names on some speakers"),
    "cattura_nomi_chiusa": ("nomi su ogni speaker", "names on every speaker"),
    "cattura_nomi_in_lettura": ("in lettura", "being read"),
    "cattura_nomi_letta": ("letta", "read"),
    "cattura_nomi_confermata": ("confermata da te", "confirmed by you"),
    "cattura_nomi_pezzi_brevi": (
        "restano solo pezzi brevi senza nome",
        "only short bits left unnamed",
    ),
    "cattura_nomi_da_piattaforma": ("nomi da {piattaforma}", "names from {piattaforma}"),
    "cattura_nomi_una_voce": ("una voce sola", "one voice"),

    "inizio_da_fonte": ("da {fonte}", "from {fonte}"),
    "inizio_da_metadati": ("dal file", "from the file"),
    "inizio_da_nome_file": ("dal nome del file", "from the file name"),
    "inizio_da_data_file": (
        "dalla data del file sul Mac, da confermare",
        "from the file date on the Mac, to be confirmed",
    ),
    "inizio_da_mail": ("dalla mail", "from the email"),
    "inizio_da_calendario": ("dal calendario", "from the calendar"),
    "inizio_da_te": ("da te", "from you"),

    "grado_da_te": ("confermata da te", "confirmed by you"),
    "grado_letto_sicuro": ("letto, sicuro", "read, sure"),
    "grado_letto_forse": ("letto, forse", "read, maybe"),
    "grado_proposto": ("proposto", "suggested"),
    "grado_da_chiedere": ("te lo chiedo", "asking you"),
    "grado_non_so": ("non so chi è", "don't know who"),
    "grado_ipotesi": ("ipotesi", "guess"),
    "grado_fondo": ("voce di fondo", "background voice"),
    "grado_piattaforma": ("da {piattaforma}", "from {piattaforma}"),
    "legenda_da_te": ("Verde con la spunta, l'hai detto tu.", "Green with a tick, you said it."),
    "legenda_letto": (
        "Blu, l'ha letto chi ha letto la registrazione. Pieno se è sicuro, tenue se è un forse.",
        "Blue, it comes from reading the recording. Solid when sure, light when it's a maybe.",
    ),
    "legenda_piattaforma": (
        "Blu pieno col nome dello strumento accanto, il nome l'ha scritto lo strumento.",
        "Solid blue with the tool's name next to it, the tool wrote the name.",
    ),
    "legenda_proposto": (
        "Contorno, lo propone il modello da solo.",
        "Outline, the model suggests it on its own.",
    ),
    "legenda_non_so": ("Grigio, non sappiamo chi è.", "Grey, we don't know who it is."),

    "voci_conosciute_n": (
        "{n} persone che riconosciamo dalla voce",
        "{n} people we recognize by voice",
    ),
    "voci_conosciute_uno": (
        "Una persona che riconosciamo dalla voce",
        "One person we recognize by voice",
    ),
    "voci_impronte_n": ("{n} impronte", "{n} voiceprints"),
    "voci_impronte_uno": ("Un'impronta", "One voiceprint"),
    "voci_minuti": ("{minuti} minuti di voce", "{minuti} minutes of voice"),
    "voci_minuti_uno": ("un minuto di voce", "one minute of voice"),
    "voci_minuti_meno_di_uno": ("meno di un minuto di voce", "less than a minute of voice"),
    "voci_giro_del": (
        "Voci del giro del {data}, l'ultimo giro non le ha riscritte.",
        "Voices from the {data} round, the last round didn't rewrite them.",
    ),
    "voci_avviso_mancano": (
        "Le voci non sono ancora state raccolte. Le raccoglie il prossimo giro dei nomi.",
        "The voices haven't been gathered yet. The next naming round gathers them.",
    ),
    "voci_avviso_illeggibili": (
        "Non riesco a leggere le voci adesso.",
        "I can't read the voices right now.",
    ),
    "voci_avviso_forma_nuova": (
        "Il file delle voci è cambiato. Mostro quello che so leggere.",
        "The voices file has changed. I show what I can read.",
    ),
    "voci_avviso_conti": (
        "I conti in alto non tornano con l'elenco. Vale l'elenco.",
        "The counts at the top don't match the list. The list is right.",
    ),
    "voci_avviso_modelli": (
        "Alcune impronte vengono da un modello diverso.",
        "Some voiceprints come from a different model.",
    ),
    "voci_avviso_senza_minuti": (
        "Di alcune impronte non so i minuti.",
        "For some voiceprints the minutes aren't known.",
    ),
    "voci_avviso_modelli_n": (
        "{n} impronte fatte con un altro modello, contate a parte.",
        "{n} voiceprints made with another model, counted apart.",
    ),
    "voci_avviso_senza_minuti_n": (
        "Di {n} impronte non so i minuti.",
        "For {n} voiceprints the minutes aren't known.",
    ),
    "voci_avviso_modelli_uno": (
        "Un'impronta fatta con un altro modello, contata a parte.",
        "One voiceprint made with another model, counted apart.",
    ),
    "voci_avviso_senza_minuti_uno": (
        "Di un'impronta non so i minuti.",
        "For one voiceprint the minutes aren't known.",
    ),
    "voci_tolte_n": ("{n} impronte tolte", "{n} voiceprints removed"),
    "voci_tolte_uno": ("Un'impronta tolta", "One voiceprint removed"),
    "voci_simili": ("Voci che si somigliano, da guardare", "Voices that sound alike, worth a look"),
    "tolta_voce_owner": ("somiglia alla tua voce", "sounds like your voice"),
    "tolta_calamita": ("somiglia a troppe persone", "sounds like too many people"),
    "tolta_senza_audio": (
        "l'audio della registrazione non è sul Mac",
        "the recording's audio isn't on the Mac",
    ),
    "tolta_rubrica": ("è un nome della rubrica", "it's a name from the contact book"),
    "identita_da_te": ("l'hai detto tu", "you said so"),
    "identita_stessa_persona": ("stessa persona di {nome}", "same person as {nome}"),
    "identita_email": ("dall'email", "from the email"),
    "identita_dal_nome": ("dal nome", "from the name"),
    "identita_nessuna": ("non ancora in {app}", "not in {app} yet"),
    "identita_piu": (
        "più persone con questo nome in {app}",
        "more than one person with this name in {app}",
    ),
    "identita_una_parola": (
        "solo un nome, non basta a trovarla",
        "just a first name, not enough to find them",
    ),
    "voci_avviso_senza_giro": (
        "Non so quando è stato l'ultimo giro delle voci.",
        "I don't know when the last voice round was.",
    ),
    "voci_filtro_voce": ("Riconosciute dalla voce", "Recognized by voice"),
    "voci_filtro_tutte": ("Tutte le persone", "All people"),
    "voci_aggiornata": ("Aggiornata il {data}", "Updated {data}"),
    "voci_con_risposta_n": (
        "{n} con almeno una tua risposta",
        "{n} with at least one answer from you",
    ),
    "voci_da_etichetta_n": ("{n} dai nomi scritti su Plaud", "{n} from the names written in Plaud"),
    "voci_una_persona_n": ("{n} già in {app}", "{n} already in {app}"),
    "voci_non_in_second_brain_n": ("{n} non ancora in {app}", "{n} not in {app} yet"),
    "voci_piu_persone_n": (
        "{n} con più persone dello stesso nome in {app}",
        "{n} with more than one person of that name in {app}",
    ),
    "voci_messe_da_parte_n": ("{n} voci messe da parte", "{n} voices set aside"),
    "voci_messe_da_parte_uno": ("Una voce messa da parte", "One voice set aside"),
    "voci_fuori_calamita_n": ("{n} somigliano a troppe persone", "{n} sound like too many people"),
    "voci_fuori_calamita_uno": ("Una somiglia a troppe persone", "One sounds like too many people"),
    "voci_fuori_rubrica_n": ("{n} sono nomi della rubrica", "{n} are names from the contact book"),
    "voci_fuori_rubrica_uno": (
        "Uno è un nome della rubrica",
        "One is a name from the contact book",
    ),
    "voci_cerca": ("Cerca un nome", "Search a name"),
    "col_persona": ("Persona", "Person"),
    "col_minuti_voce": ("Voce, in minuti", "Voice, in minutes"),
    "col_impronte": ("Impronte", "Voiceprints"),
    "col_da_dove": ("Da dove viene il nome", "Where the name comes from"),
    "col_ultima_volta": ("L'ultima volta", "Last time"),
    "ultima_volta": ("l'ultima volta {quando}", "last time {quando}"),
    "voci_la_sua_voce": ("La sua voce", "Their voice"),
    "voci_persona_conti": (
        "confermata da te in {a} registrazioni, dal nome scritto su Plaud in {b}, {c} tolte",
        "confirmed by you in {a} recordings, from the name written in Plaud in {b}, {c} removed",
    ),
    "voci_persona_impronte": (
        "{n} impronte, {minuti} minuti di voce, tutte da registrazioni {fonte}",
        "{n} voiceprints, {minuti} minutes of voice, all from {fonte} recordings",
    ),
    "voci_impronte_da_fonte": ("{fonte}, {m} impronte su {n}", "{fonte}, {m} of {n} voiceprints"),
    "voci_fonti_solo_testo": (
        "{fonti} danno il testo, non l'audio",
        "{fonti} give text, not audio",
    ),
    "voci_aspettano_n": ("{n} speaker aspettano te", "{n} speakers wait for you"),
    "voci_aspettano_uno": ("Uno speaker aspetta te", "One speaker waits for you"),
    "sezione_impronte": ("Le impronte", "The voiceprints"),
    "nome_da_te": ("nome da te", "name from you"),
    "nome_etichetta": ("nome scritto su Plaud", "name written in Plaud"),
    "provenienza_da_te_e_etichetta": ("da te e dai nomi su Plaud", "from you, and names in Plaud"),
    "impronta_tolta": ("tolta", "removed"),
    "aiuto_stessa_persona": (
        "Unisci due nomi che sono la stessa persona.",
        "Join two names that are the same person.",
    ),
    "voci_tua_voce": ("La tua voce", "Your voice"),

    "voci_tua_voce_frase": (
        "La tua voce è in {n} registrazioni, {minuti}.",
        "Your voice is in {n} recordings, {minuti}.",
    ),


    "voci_tua_voce_da": (
        "La tua voce viene da {n} voci del registro di Plaud e da {k} registrazioni in cui hai detto che sei tu.",
        "Your voice comes from {n} voices in the Plaud register and {k} recordings where you said it was you.",
    ),
    "voci_tua_voce_simili_n": (
        "{n} impronte ti somigliano e sono messe da parte, così non finiscono su altre persone",
        "{n} voiceprints sound like you and are set aside, so they don't end up on other people",
    ),
    "voci_tua_voce_simili_uno": (
        "Un'impronta ti somiglia ed è messa da parte, così non finisce su altre persone",
        "One voiceprint sounds like you and is set aside, so it doesn't end up on other people",
    ),
    "voci_messe_da_parte": ("Messe da parte", "Set aside"),
    "voci_sue_registrazioni": ("Le sue registrazioni", "Their recordings"),
    "impronta": ("impronta", "voiceprint"),
    "impronta_da_fonte": ("da {fonte}", "from {fonte}"),
    "provenienza_da_te": ("da te", "from you"),
    "provenienza_etichetta": ("dal nome scritto su Plaud", "from the name written in Plaud"),
    "provenienza_verifica": ("da una verifica a tre", "from a three-way check"),
    "canale_registratore": ("dal registratore", "from the recorder"),
    "canale_telefono": ("al telefono", "on the phone"),
    "canale_call": ("in call", "in a video call"),
    "canale_app": ("dall'app sul telefono", "from the phone app"),
    "riconosciuta": ("riconosciuta dalla voce", "recognized by voice"),
    "voce_calamita": (
        "somiglia a troppe persone, messa da parte",
        "sounds like too many people, set aside",
    ),
    "poca_voce": ("poca voce, si riconosce a fatica", "little voice, hard to recognize"),
    "fatta_con": ("fatta con {modello}", "made with {modello}"),
    "azione_e_lui": ("È {persona}", "It's {persona}"),
    "azione_aggiungi_a": ("Aggiungi a una persona", "Add to a person"),
    "azione_stessa_persona": ("Sono la stessa persona", "Same person"),
    "azione_non_e": ("Non è questa persona", "Not this person"),
    "azione_togli_impronta": ("Togli questa impronta", "Remove this voiceprint"),
    "azione_rimetti": ("Rimetti", "Put back"),

    "azione_aggiungi_file": ("Aggiungi un file", "Add a file"),
    "file_trascina": (
        "Trascina qui un file audio o un trascritto",
        "Drop an audio file or a transcript here",
    ),
    "file_in_corso": ("Sto trascrivendo il file sul Mac.", "Transcribing the file on the Mac."),
    "file_in_coda": (
        "In coda, il Mac adesso è carico. Lo trascrivo appena c'è posto.",
        "Queued, the Mac is busy right now. I'll transcribe it as soon as there's room.",
    ),
    "file_fatto": ("Trascritto sul Mac.", "Transcribed on the Mac."),
    "file_formato": ("Questo formato non si legge.", "This format can't be read."),

    "file_formato_n": (
        "{n} file nella cartella d'ingresso hanno un formato che non si legge",
        "{n} files in the drop folder are in a format that can't be read",
    ),
    "file_formato_uno": (
        "Un file nella cartella d'ingresso ha un formato che non si legge",
        "One file in the drop folder is in a format that can't be read",
    ),
    "file_doppio": (
        "Questo file c'è già, registrato il {data}.",
        "This file is already here, recorded on {data}.",
    ),
    "file_quando": ("Quando è stata registrata?", "When was it recorded?"),
    "aiuto_file_quando": (
        "Serve la data della registrazione, non quella di oggi.",
        "It needs the date of the recording, not today's.",
    ),
    "file_chi_cera": ("Chi c'era?", "Who was there?"),
    "file_da_completare": ("File da completare", "Files to complete"),
    "azione_trascrivi": ("Trascrivi", "Transcribe"),
    "file_trascina_finestra": (
        "Puoi anche trascinare un file su questa finestra",
        "You can also drag a file onto this window",
    ),
    "file_appena_arrivato": ("Appena arrivato", "Just arrived"),
    "file_in_arrivo_n": ("{n} file da aggiungere", "{n} files to add"),
    "file_in_arrivo_uno": ("Un file da aggiungere", "One file to add"),
    "file_rilascia": ("Lascia qui il file", "Drop the file here"),
    "file_dal_file": ("dal file", "from the file"),
    "file_data_dal_file": ("{data} alle {ora}, dal file", "{data} at {ora}, from the file"),
    "file_data_confermata": (
        "{data} alle {ora}, l'hai confermata tu",
        "{data} at {ora}, you confirmed it",
    ),
    "file_cosa_e": ("Che cos'è", "What is it"),
    "file_nomi_facoltativi": ("Nomi, se vuoi", "Names, optional"),
    "file_lingua": ("Lingua", "Language"),
    "file_lingua_da_se": ("la riconosce da sé", "Detect automatically"),
    "file_cosa_avrai": (
        "Avrai il testo e lo potrai riascoltare. Le voci non sono ancora separate.",
        "You'll get the text and you can listen again. The voices aren't split yet.",
    ),
    "file_sul_mac": (
        "Il file è sul Mac, si ascolta qui. Le voci non sono ancora separate.",
        "The file is on the Mac, so you can listen here. The voices aren't split yet.",
    ),
    "azione_aggiungi_trascrivi": ("Aggiungi e trascrivi", "Add and transcribe"),
    "azione_aggiungi_dopo": ("Aggiungi, trascrivi dopo", "Add, transcribe later"),
    "azione_giusta": ("È giusta", "It's right"),
    "azione_altra_data": ("Un'altra data", "Another date"),
    "azione_lascia": ("Lascia così", "Leave it"),
    "azione_riprova": ("Riprova", "Try again"),
    "azione_ferma": ("Ferma", "Stop"),
    "file_entrato": ("Aggiunto.", "Added."),
    "file_non_trovato": ("Il file non si trova più.", "The file can't be found anymore."),
    "file_da_trascrivere": ("da trascrivere", "to transcribe"),
    "file_rimandata": (
        "Rimandata, il Mac è sotto sforzo. Riprovo alle {ora}.",
        "Postponed, the Mac is under strain. I'll try again at {ora}.",
    ),
    "file_non_riuscita": ("Non riuscita, {motivo}.", "Didn't work, {motivo}."),

    "trascrizione_motivo_non_trovato": (
        "il file non si trova più",
        "the file can't be found anymore",
    ),
    "trascrizione_motivo_copia_mancante": (
        "la copia del file sul Mac non c'è più",
        "the copy of the file on the Mac is gone",
    ),
    "trascrizione_motivo_ricetta": (
        "la trascrizione sul Mac non è pronta",
        "transcription isn't set up on the Mac",
    ),
    "trascrizione_motivo_taglio": (
        "l'audio non si è potuto tagliare in pezzi",
        "the audio couldn't be cut into parts",
    ),
    "trascrizione_motivo_audio": ("l'audio non si legge", "the audio can't be read"),
    "trascrizione_motivo_pezzo_lungo": (
        "un pezzo ci ha messo troppo",
        "one part took too long",
    ),
    "trascrizione_motivo_whisper": (
        "la trascrizione sul Mac si è fermata",
        "the transcription on the Mac stopped",
    ),
    "trascrizione_motivo_memoria": (
        "il Mac non aveva memoria libera",
        "the Mac had no free memory",
    ),
    "trascrizione_motivo_altro": ("qualcosa non è andato", "something went wrong"),
    "file_non_serve": (
        "È già un testo, non serve trascriverlo.",
        "It's already text, no need to transcribe it.",
    ),
    "file_pezzo": ("pezzo {n} di {tot}", "part {n} of {tot}"),
    "domande_nomi": ("Domande sui nomi", "Questions about names"),

    "vuoto_zona": (
        "Qui arrivano le tue registrazioni. Collega uno strumento o aggiungi un file.",
        "Your recordings show up here. Connect a tool or add a file.",
    ),
    "vuoto_filtri": (
        "Nessuna registrazione con questi filtri.",
        "No recordings with these filters.",
    ),
    "vuoto_nomi_gia": (
        "Le tue registrazioni hanno già i nomi dallo strumento della call. Qui non c'è niente da nominare.",
        "Your recordings already have names from the call tool. Nothing to name here.",
    ),
    "vuoto_solo_telefono": (
        "Un file trascritto ha il testo e si riascolta qui.",
        "A transcribed file has its text and you can listen to it here.",
    ),
    "file_aspettano_testo_n": (
        "{n} file aspettano il testo",
        "{n} files are waiting for their text",
    ),
    "file_aspettano_testo_uno": ("Un file aspetta il testo", "One file is waiting for its text"),
    "vuoto_domande": (
        "Nessuna domanda adesso. Ne arrivano altre col prossimo giro dei nomi.",
        "No questions right now. More come with the next naming round.",
    ),
    "vuoto_voci": (
        "Ancora nessuna voce conosciuta. Quando dici chi parla in una registrazione, la sua voce entra qui.",
        "No known voices yet. When you say who speaks in a recording, their voice comes in here.",
    ),
    "errore_lettura": (
        "Non riesco a leggere le registrazioni adesso. Riprova con Rileggi.",
        "I can't read the recordings right now. Try again with Re-read.",
    ),
    "errore_fonte": (
        "{fonte} non risponde. Le registrazioni che c'erano restano.",
        "{fonte} isn't answering. The recordings already here stay.",
    ),
    "errore_indice": (
        "Le registrazioni non sono ancora state lette. Il primo giro le mette in fila.",
        "The recordings haven't been read yet. The first round lines them up.",
    ),

    "errore_indice_da_rileggere": (
        "Le registrazioni vanno rilette, il prossimo giro le rimette in fila.",
        "The recordings need to be read again, the next round lines them up.",
    ),

    "gesto_no_cattura_sconosciuta": (
        "Non trovo questa registrazione.",
        "I can't find this recording.",
    ),
    "gesto_no_registrazione_sconosciuta": (
        "Non trovo questa registrazione.",
        "I can't find this recording.",
    ),
    "gesto_no_niente_da_staccare": (
        "È già da sola, non c'è niente da staccare.",
        "It's already on its own, there's nothing to detach.",
    ),
    "gesto_no_pezzi_non_si_staccano": (
        "I pezzi di una registrazione lunga restano insieme.",
        "The parts of a long recording stay together.",
    ),
    "gesto_no_coppia_non_valida": (
        "Servono due registrazioni diverse.",
        "It takes two different recordings.",
    ),
    "gesto_no_cattura_fuori_dalla_registrazione": (
        "Questa non fa parte della registrazione aperta.",
        "This one isn't part of the open recording.",
    ),
    "gesto_no_riga_non_trovata": ("Non trovo che cosa annullare.", "I can't find what to undo."),
    "gesto_no_si_annulla_solo_una_scelta_di_owner": (
        "Si annulla solo quello che hai fatto tu.",
        "You can only undo what you did.",
    ),
    "gesto_no_gia_annullata": ("È già annullato.", "It's already undone."),
    "gesto_no_titolo_vuoto": ("La task ha bisogno di un titolo.", "The task needs a title."),
    "gesto_no_attivita": (
        "La task non si è salvata in Attività.",
        "The task wasn't saved in Tasks.",
    ),
    "gesto_no_nessun_file": ("Non è arrivato nessun file.", "No file came in."),
    "gesto_no_solo_file_aggiunti": (
        "Qui si trascrivono i file che aggiungi tu, i memo vocali e le chiamate con l'audio sul Mac.",
        "Here you can transcribe the files you add, voice memos and calls with their audio on the Mac.",
    ),
    "gesto_no_data_non_valida": ("Questa data non si legge.", "This date can't be read."),
    "gesto_no_data_nel_futuro": (
        "Questa data è nel futuro, serve quella della registrazione.",
        "This date is in the future, use the date of the recording.",
    ),
    "gesto_no_non_pronto": (
        "Questa parte non è ancora pronta sul Mac.",
        "This part isn't ready on the Mac yet.",
    ),
    "gesto_no_gesto_sconosciuto": ("Questo gesto non lo conosco.", "I don't know this gesture."),
    "gesto_no_altro": ("Non è andata, riprova.", "It didn't work, try again."),
    "file_doppio_senza_data": ("Questo file c'è già.", "This file is already here."),

    "indice_aggiorno": ("Aggiorno le registrazioni.", "Updating the recordings."),

    "indice_in_aggiornamento": ("Aggiorno le registrazioni.", "Updating the recordings."),
    "indice_aggiorno_dopo": (
        "Aggiorno le registrazioni appena finisce l'aggiornamento in corso.",
        "I'll update the recordings as soon as the current update ends.",
    ),
    "indice_rifiutato": (
        "Alle {ora} non ho potuto aggiornare, il Mac era sotto sforzo. Riprova tra poco.",
        "At {ora} I couldn't update, the Mac was under strain. Try again shortly.",
    ),

    "azione_scegli_data": ("Scegli la data", "Pick the date"),
    "voci_altre_n": ("Altre {n} persone, cercale per nome", "{n} more people, search by name"),
    "voci_altre_uno": ("Un'altra persona, cercala per nome", "One more person, search by name"),





    "azione_come_sceglie": ("Come sceglie", "How it chooses"),
    "perche_testo_attio": (
        "Testo da Attio, che per le chiamate viene prima.",
        "Text from Attio, which comes first for calls.",
    ),
    "perche_testo_attio_testa": (
        "Testo da Attio. I primi {durata} da Tactiq, perché Attio è entrato dopo.",
        "Text from Attio. The first {durata} from Tactiq, because Attio joined later.",
    ),
    "perche_testo_attio_coda": (
        "Testo da Attio. Gli ultimi {durata} da Tactiq, perché Attio è uscito prima.",
        "Text from Attio. The last {durata} from Tactiq, because Attio left early.",
    ),
    "perche_testo_attio_mezzo": (
        "Testo da Attio. {durata} a metà da Tactiq, quando Attio non c'era.",
        "Text from Attio. {durata} in the middle from Tactiq, while Attio was out.",
    ),
    "perche_testo_tactiq": (
        "Testo da Tactiq, perché Attio non c'era.",
        "Text from Tactiq, because Attio wasn't there.",
    ),
    "perche_testo_plaud_lingua": (

        "Testo da Plaud, perché Tactiq ha scritto in un'altra lingua, tutto o in parte.",
        "Text from Plaud, because Tactiq wrote in another language, all of it or in part.",
    ),
    "perche_testo_plaud_piu_parole": (
        "Testo da Plaud, che qui ha preso più parole di Tactiq.",
        "Text from Plaud, which caught more words than Tactiq here.",
    ),
    "perche_testo_plaud_solo": (
        "Testo da Plaud, l'unico che ha registrato le parole.",
        "Text from Plaud, the only one that recorded the words.",
    ),
    "perche_pezzi_plaud": (
        "{durata} da Plaud, quando la chiamata non veniva trascritta.",
        "{durata} from Plaud, while the call wasn't being transcribed.",
    ),
    "perche_pezzo_segnato": (
        "{durata} da Tactiq in un'altra lingua, l'unico testo di quel tratto.",
        "{durata} from Tactiq in another language, the only text for that stretch.",
    ),
    "perche_testo_di_owner": ("Testo da {fonte}, scelto da te.", "Text from {fonte}, chosen by you."),

    "perche_testo_altro": ("Testo da {fonte}.", "Text from {fonte}."),

    "perche_testo_altro_lingua": (
        "Testo da {fonte}, perché Tactiq ha scritto in un'altra lingua, tutto o in parte.",
        "Text from {fonte}, because Tactiq wrote in another language, all of it or in part.",
    ),
    "perche_voci_parlato": (
        "Voci da {fonte}, perché Plaud ha registrato solo {durata}.",
        "Voices from {fonte}, because Plaud recorded only {durata}.",
    ),
    "perche_voci_di_owner": ("Voci da {fonte}, scelte da te.", "Voices from {fonte}, chosen by you."),
    "perche_voci_da": ("Voci da {fonte}.", "Voices from {fonte}."),
    "perche_voci_e_audio_da": ("Voci e audio da {fonte}.", "Voices and audio from {fonte}."),
    "perche_audio_da": ("Si ascolta da {fonte}.", "Playing from {fonte}."),
    "perche_audio_di_owner": (
        "Audio da {fonte}, scelto da te.",
        "Audio from {fonte}, chosen by you.",
    ),
    "perche_da_confermare": ("Scelta automatica, da guardare.", "Automatic choice, worth a look."),

    "azione_usa_testo": ("Usa questo testo", "Use this text"),
    "azione_usa_audio": ("Usa questo audio", "Use this audio"),
    "azione_torna_automatica": ("Torna alla scelta automatica", "Back to the automatic choice"),
    "aiuto_usa_testo": (
        "Il testo viene tutto da qui, finché non torni alla scelta automatica.",
        "All the text comes from this one, until you go back to the automatic choice.",
    ),
    "aiuto_usa_audio": (
        "Si ascolta da qui, finché non torni alla scelta automatica.",
        "Playback comes from this one, until you go back to the automatic choice.",
    ),
    "esito_testo": ("Il testo ora viene da qui.", "The text now comes from this one."),
    "esito_audio": ("L'audio ora viene da qui.", "The audio now comes from this one."),
    "esito_automatica": ("Di nuovo la scelta automatica.", "Back to the automatic choice."),

    "gesto_no_senza_testo": ("Da qui non c'è testo da usare.", "There's no text here to use."),
    "gesto_no_senza_audio": (
        "Da qui non c'è audio da ascoltare.",
        "There's no audio here to play.",
    ),
    "gesto_no_niente_da_tornare": (
        "Qui non c'è una tua scelta da togliere.",
        "There's no choice of yours to undo here.",
    ),

    "striscia_testo": ("Testo", "Text"),
    "pezzo_di": ("{fonte} {durata}", "{fonte} {durata}"),
    "la_chiamata": ("la chiamata", "the call"),
    "tratto_prima": ("{durata} prima", "{durata} before"),
    "tratto_dopo": ("{durata} dopo", "{durata} after"),
    "segno_voci": ("voci", "voices"),

    "ruolo_pezzi": ("un pezzo del testo", "part of the text"),
    "linguetta_come_scelto": ("Come scelto", "As chosen"),

    "legenda_altra_lingua": ("testo in un'altra lingua", "text in another language"),
    "legenda_fuori_chiamata": ("registrato fuori dalla chiamata", "recorded outside the call"),
    "legenda_forse": ("forse la stessa", "maybe the same"),

    "legenda_non_usata": ("registrato, non usato qui", "recorded, not used here"),

    "solo_tactiq_nessuna_altra": (
        "Nessun altro strumento ha registrato questa chiamata, il testo di Tactiq è l'unico.",
        "No other tool recorded this call, Tactiq's text is the only one.",
    ),
    "solo_tactiq_chi_parla": (
        "Chi parla e quando restano giusti, i nomi vengono dalla piattaforma.",
        "Who speaks and when stay right, the names come from the platform.",
    ),
    "solo_tactiq_ricerca": (
        "La ricerca trova lo stesso queste parole, col segno.",
        "Search still finds these words, with the mark.",
    ),

    "solo_tactiq_senza_audio": (
        "L'audio di questa chiamata non c'è da nessuna parte.",
        "The audio of this call isn't anywhere.",
    ),

    "solo_tactiq_audio_forse": (
        "L'audio forse c'è, su {fonte}, nella registrazione che potrebbe essere la stessa.",
        "The audio may be there, in {fonte}, in the recording that may be the same one.",
    ),
    "solo_tactiq_parole": (
        "Le parole invece sono venute male, in un'altra lingua.",
        "The words came out wrong, in another language.",
    ),
    "solo_tactiq_ricerca_dopo": (
        "Nella ricerca queste righe vengono dopo le altre.",
        "In search these lines come after the others.",
    ),

    "filtro_tutte_parlato": ("Tutte", "All"),
    "filtro_col_parlato": ("Col parlato", "With speech"),
    "filtro_senza_parlato": ("Riassunti e avvisi", "Summaries and notices"),

    "testa_con_te_n": ("{n} con te", "{n} with you"),
    "testa_con_te_uno": ("Una con te", "One with you"),
    "testa_senza_te_n": ("{n} senza di te", "{n} without you"),
    "testa_senza_te_uno": ("Una senza di te", "One without you"),

    "testa_parlato_e_testi": (
        "{n} col parlato e {k} senza, cioè riassunti e avvisi per posta o appunti senza la trascrizione.",
        "{n} with speech and {k} without, that is summaries and notices by email or notes without a transcript.",
    ),

    "testa_catture": (
        "{n} se si conta ogni strumento a parte, da {k} strumenti. Una registrazione può averne più d'uno.",
        "{n} counting each tool on its own, from {k} tools. One recording can have more than one.",
    ),
    "letto_drive": ("{k} Drive letti su {n}", "{k} of {n} Drives read"),
    "letto_audio_attio": (
        "L'audio di {k} chiamate su {n} è sul Mac",
        "The audio of {k} of {n} calls is on the Mac",
    ),
    "strumenti_attio_comprende": (
        "{nomi} sta dentro lo spazio {spazio} di Attio, non ha uno spazio suo.",
        "{nomi} is inside the {spazio} space in Attio, it has no space of its own.",
    ),
    "strumento_fermo_da_allora": ("niente di nuovo da allora", "nothing new since then"),
    "gruppo_google": ("Google", "Google"),
    "testo_tactiq_lingua_solo": (
        "Testo da Tactiq, l'unico che c'è, scritto in un'altra lingua.",
        "Text from Tactiq, the only one there is, written in another language.",
    ),

    "voci_tactiq_meet": (
        "Voci da Tactiq, coi nomi della riunione.",
        "Voices from Tactiq, with the names from the meeting.",
    ),

    "letto_titolo": (
        "Quanto si legge adesso, di tutto quello che hai chiesto",
        "What is read now, of everything you asked for",
    ),

    "regole_senza_parlato": (
        "Riassunti e avvisi per posta e appunti senza la trascrizione vanno in una registrazione in più, mai nel testo",
        "Summaries and notices by email and notes without a transcript go in an extra recording, never in the text",
    ),

    "menu_cattura": ("Che cosa fare con {fonte}", "What to do with {fonte}"),

    "tempo_anche_prima": (
        "{fonte} ha registrato anche {durata} prima",
        "{fonte} also recorded {durata} before",
    ),
    "tempo_anche_dopo": (
        "{fonte} ha registrato anche {durata} dopo la fine",
        "{fonte} also recorded {durata} after the end",
    ),
    "tempo_cominciato_dopo": (
        "{fonte} ha cominciato {durata} dopo",
        "{fonte} started {durata} later",
    ),
    "tempo_fermato_prima": (
        "{fonte} si è fermato {durata} prima della fine",
        "{fonte} stopped {durata} before the end",
    ),
    "tempo_silenzio_fine": (
        "{fonte} ha registrato anche {durata} di silenzio alla fine",
        "{fonte} also recorded {durata} of silence at the end",
    ),
    "tempo_silenzio_inizio": (
        "{fonte} ha registrato {durata} di silenzio all'inizio",
        "{fonte} recorded {durata} of silence at the start",
    ),
    "tempo_orario_spostato": (
        "L'orario di {fonte} era sbagliato di {durata}, qui è messo all'ora delle parole",
        "{fonte}'s time was off by {durata}, here it's placed at the time of the words",
    ),
    "durata_giorni": ("{n} giorni", "{n} days"),
    "durata_giorni_uno": ("un giorno", "one day"),


    "anche_in_contiene": (
        "Dentro questa registrazione c'è anche {cosa}.",
        "This recording also contains {cosa}.",
    ),
    "anche_in_stesso": (
        "Lo stesso parlato è anche in {cosa}.",
        "The same conversation is also in {cosa}.",
    ),
    "anche_in_primi": (
        "I primi {durata} sono anche in {cosa}.",
        "The first {durata} are also in {cosa}.",
    ),
    "anche_in_primi_breve": (
        "Meno di un minuto all'inizio è anche in {cosa}.",
        "Less than a minute at the start is also in {cosa}.",
    ),
    "anche_in_ultimi": (
        "Gli ultimi {durata} sono anche in {cosa}.",
        "The last {durata} are also in {cosa}.",
    ),
    "anche_in_ultimi_breve": (
        "Meno di un minuto alla fine è anche in {cosa}.",
        "Less than a minute at the end is also in {cosa}.",
    ),
    "anche_in_orari": (
        "Ha parti in comune con {cosa}, ma gli orari non coincidono.",
        "It shares parts with {cosa}, but the times don't match.",
    ),


    "forse_lingua": (
        "Forse la stessa. Stessa ora e stesse persone, ma Tactiq ha scritto in un'altra lingua e le parole non si possono "
        "confrontare.",
        "Maybe the same. Same time and same people, but Tactiq wrote in another language, so the words can't be compared.",
    ),
    "forse_corto": (
        "Forse la stessa. Stessa ora e stesse persone, ma c'è troppo poco testo per provarlo.",
        "Maybe the same. Same time and same people, but there's too little text to prove it.",
    ),
    "perche_forse_lingua": (
        "Stessa ora e stesse persone, ma Tactiq ha scritto in un'altra lingua e le parole non si possono confrontare.",
        "Same time and same people, but Tactiq wrote in another language, so the words can't be compared.",
    ),
    "perche_forse_corto": (
        "Stessa ora e stesse persone, ma c'è troppo poco testo per provarlo.",
        "Same time and same people, but there's too little text to prove it.",
    ),
    "perche_stessa_ora": ("stessa ora", "same time"),
    "perche_titolo_stesso_giorno": ("stesso giorno e titolo simile", "same day and similar title"),
    "perche_nomi_nel_tempo": (
        "le stesse persone parlano negli stessi momenti",
        "the same people speak at the same moments",
    ),

    "perche_unite_turni": (
        "Unite da sole. Tactiq ha scritto in un'altra lingua, ma chi parla e quando coincide con {fonte}.",
        "Merged automatically. Tactiq wrote in another language, but who speaks and when matches {fonte}.",
    ),
    "perche_stesso_documento": (
        "unite perché sono lo stesso documento",
        "merged because they're the same document",
    ),
    "perche_titolo_e_giorno": (
        "unite perché hanno lo stesso titolo lo stesso giorno",
        "merged because they have the same title on the same day",
    ),

    "segno_testo_sbagliata": ("testo in un'altra lingua", "text in another language"),
    "segno_testo_in_parte": (
        "testo in parte in un'altra lingua",
        "text partly in another language",
    ),
    "segno_testo_forse": ("testo forse in un'altra lingua", "text maybe in another language"),

    "segno_testo_altra_lingua": ("testo in un'altra lingua", "text in another language"),
    "segno_battuta": ("un'altra lingua", "another language"),
    "cerca_nel_parlato_segnato": (
        "trovato nel parlato, al minuto {minuto}, in un tratto in un'altra lingua",
        "found in what was said, at minute {minuto}, in a stretch in another language",
    ),

    "segno_senza_te": ("senza di te", "without you"),
    "filtro_senza_te": ("Senza di te", "Without you"),
    "filtro_altra_lingua": ("Testo in un'altra lingua", "Text in another language"),
    "segno_solo_riassunto": ("solo il riassunto", "summary only"),
    "segno_solo_avviso": ("solo l'avviso", "notice only"),
    "segno_solo_avviso_senza_te": ("solo l'avviso, senza di te", "notice only, without you"),
    "segno_da_guardare": ("da guardare", "worth a look"),

    "testa_domande_aspettano_n": (
        "{n} domande su chi parla ti aspettano.",
        "{n} questions about who speaks are waiting for you.",
    ),
    "testa_domande_aspettano_uno": (
        "Una domanda su chi parla ti aspetta.",
        "One question about who speaks is waiting for you.",
    ),
    "azione_rispondi": ("Rispondi", "Answer"),
    "testa_perche_somma": (
        "Perché gli strumenti sommano più di {n}",
        "Why the tools add up to more than {n}",
    ),


    "fuso_utc": ("ora UTC{scarto}", "UTC{scarto} time"),

    "cattura_solo_riassunto": ("riassunto, senza parlato", "summary, no speech"),
    "cattura_solo_avviso": ("solo l'avviso, senza testo", "notice only, no text"),
    "fonte_per_posta": ("{fonte}, per posta", "{fonte}, by email"),


    "linguetta_riassunto": ("{fonte}, senza parlato", "{fonte}, no speech"),
    "testo_chat": (
        "Sono i messaggi scritti nella chat della riunione, non il parlato.",
        "These are the messages written in the meeting chat, not the speech.",
    ),
    "solo_riassunto_aperta": (
        "Questo è il riassunto di {strumento}, la registrazione non c'è.",
        "This is the {strumento} summary, there's no recording.",
    ),
    "solo_avviso_altra_persona": (
        "La trascrizione sta nel {strumento} di un'altra persona.",
        "The transcript is in another person's {strumento}.",
    ),
    "solo_avviso_tuo": (
        "La trascrizione sta nel tuo {strumento}.",
        "The transcript is in your {strumento}.",
    ),
    "anche_riassunto": (
        "C'è anche il riassunto di {strumento}.",
        "There's also the {strumento} summary.",
    ),
    "dal_drive_di": ("dal Drive di {persona}", "from {persona}'s Drive"),

    "fonte_trascrizioni_meet": ("Trascrizioni di Meet", "Meet transcripts"),
    "fonte_posta_di": ("Riassunti di {fonte} per posta", "{fonte} summaries by email"),
    "gruppo_registratori": ("Registratori", "Recorders"),
    "gruppo_chiamate": ("Call e riunioni", "Calls and meetings"),
    "gruppo_posta": ("Per posta", "By email"),

    "posta_caselle": ("{k} su {n} caselle lette", "{k} of {n} mailboxes read"),
    "posta_caselle_lette_n": ("{n} caselle lette", "{n} mailboxes read"),
    "posta_caselle_lette_uno": ("Una casella letta", "One mailbox read"),
    "segno_nuovo": ("nuovo", "new"),
    "segno_nuova": ("nuova", "new"),
    "segno_gruppo_nuovo": ("gruppo nuovo", "new group"),
    "strumento_letti_dalle_caselle": ("letti dalle caselle", "read from the mailboxes"),
    "strumento_senza_chiave": (
        "non letto, per questo spazio manca la chiave",
        "not read, this space has no key yet",
    ),
    "strumento_senza_te_n": ("{n} senza di te", "{n} without you"),
    "strumento_senza_te_uno": ("Una senza di te", "One without you"),
    "strumento_altra_lingua_n": (
        "{n} scritte in un'altra lingua",
        "{n} written in another language",
    ),
    "strumento_altra_lingua_uno": (
        "Una scritta in un'altra lingua",
        "One written in another language",
    ),
    "strumento_in_parte_n": ("{n} in parte", "{n} in part"),
    "strumento_in_parte_uno": ("una in parte", "one in part"),

    "strumento_altra_lingua_in_parte_n": (
        "{n} scritte in parte in un'altra lingua",
        "{n} partly written in another language",
    ),
    "strumento_altra_lingua_in_parte_uno": (
        "Una scritta in parte in un'altra lingua",
        "One partly written in another language",
    ),
    "strumento_dai_drive": ("arriva dai Drive", "comes from the Drives"),
    "strumento_conto_documenti_n": ("{n} documenti", "{n} documents"),
    "strumento_conto_documenti_uno": ("Un documento", "One document"),
    "strumento_conto_riassunti_n": ("{n} riassunti", "{n} summaries"),
    "strumento_conto_riassunti_uno": ("Un riassunto", "One summary"),
    "posta_solo_avviso_n": (
        "Altre {n} riunioni hanno solo l'avviso, la trascrizione sta nello strumento di un'altra persona.",
        "{n} more meetings have the notice only, the transcript is in another person's tool.",
    ),
    "posta_solo_avviso_uno": (
        "Un'altra riunione ha solo l'avviso, la trascrizione sta nello strumento di un'altra persona.",
        "One more meeting has the notice only, the transcript is in another person's tool.",
    ),
    "posta_altri_servizi_n": (
        "{n} riassunti da altri servizi.",
        "{n} summaries from other services.",
    ),
    "posta_altri_servizi_uno": (
        "Un riassunto da un altro servizio.",
        "One summary from another service.",
    ),
    "strumenti_non_collegati_e_altri": (
        "Non collegati, e strumenti che puoi collegare",
        "Not connected, and tools you can connect",
    ),
    "azione_come_sceglie_strumenti": (
        "Come sceglie fra gli strumenti",
        "How it chooses between tools",
    ),

    "strumento_audio_in_arrivo_n": (
        "L'audio di {n} chiamate è sul Mac, le altre arrivano al prossimo giro.",
        "The audio of {n} calls is on the Mac, the rest arrives with the next run.",
    ),
    "strumento_audio_in_arrivo_uno": (
        "L'audio di una chiamata è sul Mac, le altre arrivano al prossimo giro.",
        "The audio of one call is on the Mac, the rest arrives with the next run.",
    ),
    "strumento_senza_audio_su_n": (
        "{n} chiamate senza audio su {fonte}.",
        "{n} calls without audio in {fonte}.",
    ),
    "strumento_senza_audio_su_uno": (
        "Una chiamata senza audio su {fonte}.",
        "One call without audio in {fonte}.",
    ),
    "ascolto_viene_da": ("L'audio viene da {fonte}.", "The audio comes from {fonte}."),

    "regole_audio": ("Audio", "Audio"),

    "regole_audio_non_si_leggono": (
        "Le regole della zona Audio non si leggono adesso.",
        "The Audio rules can't be read right now.",
    ),
    "regole_tue_parole_n": ("{n} regole con le tue parole", "{n} rules in your words"),
    "regole_tue_parole_uno": ("Una regola con le tue parole", "One rule in your words"),
    "regole_spente_n": (
        "{n} spente o superate, col perché",
        "{n} turned off or replaced, with the reason",
    ),
    "regole_spente_uno": (
        "Una spenta o superata, col perché",
        "One turned off or replaced, with the reason",
    ),
    "regole_proposte_n": ("{n} proposte", "{n} proposed"),
    "regole_proposte_uno": ("Una proposta", "One proposed"),
    "regole_valori_adesso": (
        "I valori sono quelli in uso adesso.",
        "The values are the ones in use now.",
    ),
    "regole_come_si_sceglie": (
        "Come si sceglie il testo di una chiamata",
        "How the text of a call is chosen",
    ),
    "regole_niente_pesi": (
        "Non c'è una somma di pesi. C'è il tuo ordine, con soglie misurate caso per caso.",
        "There's no sum of weights. There's your order, with thresholds measured case by case.",
    ),
    "regole_ordine_tuo": (
        "Il tuo ordine per il testo di una chiamata",
        "Your order for a call's text",
    ),
    "regole_poi": ("poi", "then"),
    "regole_solo_dentro": ("solo dentro la chiamata", "only inside the call"),
    "regole_minuti_che_mancano": (
        "dà ad Attio i minuti che mancano, a pezzi di almeno {n} min",
        "gives Attio the minutes it misses, in stretches of at least {n} min",
    ),
    "regole_parte_prima": (
        "passa prima di Tactiq con {x} volte le sue parole, da guardare",
        "goes before Tactiq with {x} times its words, worth a look",
    ),
    "regole_tactiq_altra_lingua": ("Tactiq in un'altra lingua", "Tactiq in another language"),
    "regole_riempie_buchi": (
        "dopo ogni testo buono, riempie solo i buchi, col segno",
        "after every good text, fills only the gaps, marked",
    ),
    "regole_memo_e_file": ("Memo e file", "Memos and files"),
    "regole_la_tua_scelta": ("La tua scelta vince", "Your choice wins"),

    "regole_la_tua_scelta_frase": (
        "{testo}, {audio} e {voci} su una registrazione valgono più della regola, finché non scegli {torna}.",
        "{testo}, {audio} and {voci} on a recording beat the rule, until you pick {torna}.",
    ),
    "regole_tue_parole": ("Le tue parole", "Your words"),
    "regole_spente": ("Spente, col perché", "Turned off, with the reason"),
    "regole_soglie": ("Le soglie", "Thresholds"),
    "regola_tua": ("Tua, {data}", "Yours, {data}"),
    "regola_nostra": ("Nostra, {data}", "Ours, {data}"),
    "regola_attiva": ("Attiva", "On"),
    "regola_attiva_da_guardare": ("Attiva, da guardare", "On, worth a look"),
    "regola_spenta": ("Spenta", "Off"),
    "regola_superata": ("Superata", "Replaced"),
    "regola_proposta": ("Proposta", "Proposed"),
    "regola_superata_da": ("Superata da «{regola}»", "Replaced by “{regola}”"),
    "regola_rispettata_si": ("rispettata", "followed"),
    "regola_rispettata_in_parte": ("rispettata in parte", "partly followed"),
    "regola_rispettata_no": ("non ancora rispettata", "not followed yet"),
    "regola_da_riverificare": ("da riverificare", "to check again"),



    "durata_secondi": ("{n} secondi", "{n} seconds"),
    "durata_secondi_uno": ("un secondo", "one second"),
    "nome_meet": ("Meet", "Meet"),
    "soglia_indice_copia_min_caratteri": (
        "due appunti uguali sono copie da {v} caratteri in su",
        "two identical notes are copies from {v} characters up",
    ),
    "soglia_indice_durata_ignota_s": (
        "un appunto senza durata si confronta come se durasse {v}",
        "a note without duration is compared as if it lasted {v}",
    ),
    "soglia_indice_lettori_copie": (
        "si cercano le copie fra {v}",
        "copies are looked for among {v}",
    ),
    "soglia_indice_margine_debole_s": (
        "margine sull'ora poco affidabile, {v}",
        "margin on an unreliable time, {v}",
    ),
    "soglia_indice_ora_debole": ("ora poco affidabile, {v}", "unreliable time, {v}"),
    "soglia_indice_sovrapposizione_min_s": (
        "si confrontano da {v} in comune",
        "compared from {v} of overlap",
    ),
    "soglia_indice_titolo_simile": (
        "titolo simile per almeno il {v}",
        "title alike for at least {v}",
    ),
    "soglia_indice_vicine_s": (
        "senza durata, partite entro {v}",
        "without duration, started within {v}",
    ),
    "soglia_legami_coperta_da_una": (
        "coperta da una riunione per almeno il {v}",
        "covered by one meeting for at least {v}",
    ),
    "soglia_legami_metodi_unione_registrazione": (
        "le unioni per chi parla e quando e per titolo e giorno prendono tutta la registrazione",
        "merges on who speaks when and on title and day take the whole recording",
    ),

    "soglia_legami_metodo_stessa_riunione": (
        "la chat si lega alla sua riunione per cartella o per nome dei file di Meet",
        "the chat is linked to its meeting by folder or by the Meet file names",
    ),
    "soglia_indice_versione_chat_meet": (
        "la regola della chat è alla versione {v}",
        "the chat rule is at version {v}",
    ),
    "soglia_parlato_base_terne_max": (
        "registrazioni di giorni diversi arrivano al più a {v} gruppi di tre parole uguali",
        "recordings on different days reach at most {v} matching groups of three words",
    ),
    "soglia_parlato_finestra_s": (
        "la distanza di tempo si cerca entro {v}",
        "the time shift is searched within {v}",
    ),
    "soglia_parlato_lettere_rara": (
        "una parola rara ha almeno {v} lettere",
        "a rare word has at least {v} letters",
    ),
    "soglia_parlato_max_ripetizioni": (
        "una parola ripetuta più di {v} volte non è rara",
        "a word repeated more than {v} times isn't rare",
    ),
    "soglia_parlato_max_ripetizioni_terna": (
        "tre parole ripetute più di {v} volte non contano",
        "three words repeated more than {v} times don't count",
    ),
    "soglia_parlato_min_rare": ("{v} parole rare in comune", "{v} rare words in common"),
    "soglia_parlato_passo_s": (
        "la distanza si cerca a passi di {v}",
        "the shift is searched in steps of {v}",
    ),
    "soglia_parlato_passo_terne_s": (
        "la distanza delle tre parole si arrotonda a {v}",
        "the shift of three words is rounded to {v}",
    ),
    "soglia_parlato_soglia_terne": (
        "{v} gruppi di tre parole uguali alla stessa distanza",
        "{v} matching groups of three words at the same shift",
    ),
    "soglia_ruoli_allineamenti_buoni": (
        "un altro strumento dà minuti al testo se è messo alla stessa ora col parlato o con chi parla e quando",
        "another tool gives minutes to the text if lined up by speech or by who speaks when",
    ),
    "soglia_ruoli_battuta_max_s": (
        "una battuta senza fine dura al più {v}",
        "a line without an end lasts at most {v}",
    ),
    "soglia_ruoli_copertura_parola": ("«sta dentro» oltre il {v}", "“is part of” beyond {v}"),
    "soglia_ruoli_da_confermare": (
        "i motivi del segno «da guardare»",
        "the reasons for the “worth a look” mark",
    ),
    "soglia_ruoli_fonti_online": ("la chiamata la danno {v}", "the call is given by {v}"),
    "soglia_ruoli_gradi_sicuri": (
        "una persona è sicura se il nome è letto con certezza, viene dalla piattaforma o l'hai confermato tu",
        "a person is sure if the name is read with certainty, comes from the platform or you confirmed it",
    ),
    "soglia_ruoli_nomi_nel_tempo_picco": (
        "chi parla negli stessi momenti, almeno {v} volte più del resto",
        "who speaks at the same moments, at least {v} times more than elsewhere",
    ),
    "soglia_ruoli_nomi_nel_tempo_voti": (
        "e almeno {v} momenti che coincidono",
        "and at least {v} matching moments",
    ),
    "soglia_ruoli_ora_quota_min": (
        "ore sovrapposte per almeno il {v}",
        "times overlapping by at least {v}",
    ),
    "soglia_ruoli_ordine_testo": ("l'ordine per il testo, {v}", "the order for the text, {v}"),
    "soglia_ruoli_ordine_voci": ("l'ordine per le voci, {v}", "the order for the voices, {v}"),
    "soglia_ruoli_parole_in_piu_min": ("almeno {v} parole in più", "at least {v} more words"),
    "soglia_ruoli_parole_minuto": (
        "un minuto conta come parlato con {v} parole",
        "a minute counts as speech with {v} words",
    ),
    "soglia_ruoli_passo_s": (
        "le parole si contano a passi di {v}",
        "words are counted in steps of {v}",
    ),
    "soglia_ruoli_persone_comuni_min": (
        "persone sicure in comune, almeno {v}",
        "sure people in common, at least {v}",
    ),
    "soglia_ruoli_pezzo_comuni_min": (
        "almeno {v} parlati in comune",
        "at least {v} of speech in common",
    ),
    "soglia_ruoli_pezzo_min_minuti": ("un pezzo è di almeno {v}", "a piece is at least {v}"),
    "soglia_ruoli_quota_parlato_voci": (
        "voci fra chi ha almeno il {v} dei minuti parlati",
        "voices among tools with at least {v} of the spoken minutes",
    ),
    "soglia_ruoli_rare_con_terne_min": (
        "oppure tre parole uguali con almeno {v} parole rare",
        "or matching groups of three words with at least {v} rare words",
    ),
    "soglia_ruoli_registratori": ("i registratori, {v}", "recorders, {v}"),
    "soglia_ruoli_riassunto_finita_da_s": (
        "un riassunto arrivato entro {v} dalla fine",
        "a summary arriving within {v} of the end",
    ),
    "soglia_ruoli_segni_dopo": (
        "un Tactiq va dopo ogni testo buono se è in un'altra lingua per intero o forse",
        "a Tactiq goes after every good text if it's in another language entirely or maybe",
    ),

    "soglia_ruoli_segni_dopo_i_sani": (
        "un Tactiq in un'altra lingua solo in parte va dopo i testi sani",
        "a Tactiq in another language only in part goes after the sound texts",
    ),
    "soglia_ruoli_segni_per_turni": (
        "l'unione per chi parla e quando vale per ogni Tactiq col segno della lingua",
        "the merge on who speaks when applies to every Tactiq with the language mark",
    ),
    "soglia_ruoli_senza_parlato_entro_s": (
        "appunti senza parlato, inizio entro {v}",
        "notes without speech, start within {v}",
    ),
    "soglia_ruoli_senza_parlato_persona_entro_s": (
        "una persona in comune entro {v}",
        "one person in common within {v}",
    ),
    "soglia_ruoli_servizi_avviso_per_titolo": (
        "avvisi uniti col titolo esatto, {v}",
        "notices merged by exact title, {v}",
    ),
    "soglia_ruoli_servizi_mai_per_titolo": ("mai per titolo, {v}", "never by title, {v}"),
    "soglia_ruoli_silenzio_riga_s": ("una riga del tempo oltre {v}", "a time line beyond {v}"),
    "soglia_ruoli_soglia_plaud_tactiq": (
        "{v} volte le parole di Tactiq",
        "{v} times Tactiq's words",
    ),
    "soglia_ruoli_stati_senza_parlato": (
        "testi senza parlato, appunti, riassunti e avvisi",
        "texts without speech, notes, summaries and notices",
    ),
    "soglia_ruoli_turni_finestra_s": (
        "chi parla e quando si confronta su {v}",
        "who speaks when is compared over {v}",
    ),
    "soglia_ruoli_turni_lontano_s": (
        "la seconda coincidenza si cerca ad almeno {v} dalla prima",
        "the second match is looked for at least {v} from the first",
    ),
    "soglia_ruoli_turni_passo_s": (
        "chi parla e quando a passi di {v}",
        "who speaks when in steps of {v}",
    ),
    "soglia_ruoli_turni_picco": (
        "la coincidenza migliore almeno {v} volte la seconda",
        "the best match at least {v} times the second",
    ),
    "soglia_ruoli_turni_scarto_max_attio_s": (
        "con Attio al più {v} dall'ora scritta",
        "with Attio at most {v} from the written time",
    ),
    "soglia_ruoli_turni_scarto_max_s": (
        "al più {v} dall'ora scritta",
        "at most {v} from the written time",
    ),
    "soglia_ruoli_turni_voti": ("{v} turni che coincidono", "{v} turns that match"),
    "soglia_scheda_motivo_testo": ("i motivi del testo a vista", "the reasons for the shown text"),
    "soglia_segni_distinte_minime": ("parole diverse sopra il {v}", "distinct words above {v}"),
    "soglia_segni_finestra_s": ("tratti di {v}", "stretches of {v}"),

    "soglia_inutili_parole_quasi_niente": (
        "fino a {v} parole resta fuori dalla ricerca",
        "up to {v} words it stays out of search",
    ),
    "soglia_inutili_fonti": ("si giudica solo su {v}", "judged only on {v}"),
    "soglia_inutili_copertura_pezzi_min": (
        "i pezzi coprono almeno il {v} delle parole",
        "the parts cover at least {v} of the words",
    ),
    "soglia_inutili_margine_pezzi_s": (
        "una battuta conta coperta fino a {v} prima o dopo un pezzo",
        "a line counts as covered up to {v} before or after a part",
    ),
    "soglia_segni_finestre_di_fila": ("{v} tratti di fila", "{v} stretches in a row"),
    "soglia_segni_passo_finestra_s": (
        "i tratti riprovati spostandoli di {v}",
        "stretches tried again shifted by {v}",
    ),
    "soglia_segni_fonti_con_segno": (
        "il segno della lingua solo su {v}",
        "the language mark only on {v}",
    ),
    "soglia_segni_giudizi": ("i giudizi sul testo", "the judgements on the text"),
    "soglia_segni_lingua_letta": ("le lingue che si leggono", "the languages that are read"),
    "soglia_segni_parola": ("come si contano le parole", "how words are counted"),
    "soglia_segni_parole_comuni_en": ("le parole comuni inglesi", "common English words"),
    "soglia_segni_parole_comuni_es": ("le parole comuni spagnole", "common Spanish words"),
    "soglia_segni_parole_comuni_it": ("le parole comuni italiane", "common Italian words"),
    "soglia_segni_parole_minime": (
        "sotto {v} parole non si giudica",
        "under {v} words it isn't judged",
    ),
    "soglia_segni_parole_per_finestra": (
        "un tratto si giudica da {v} parole",
        "a stretch is judged from {v} words",
    ),
    "soglia_segni_parole_per_giudicare": (
        "sotto {v} parole è solo forse",
        "under {v} words it's only a maybe",
    ),
    "soglia_segni_pezzo_distinte": (
        "parole diverse contate su pezzi di {v} parole",
        "distinct words counted on pieces of {v} words",
    ),
    "soglia_segni_quota_inglese_massima": (
        "parole comuni inglesi sotto il {v}",
        "common English words under {v}",
    ),
    "soglia_segni_quota_spagnola_massima": (
        "parole comuni spagnole sotto il {v}",
        "common Spanish words under {v}",
    ),

    "soglia_segni_parole_straniere_minime": (
        "la parte in un'altra lingua si giudica da {v} parole",
        "the part in another language is judged from {v} words",
    ),
    "soglia_segni_battute_di_fila": (
        "un cambio è almeno {v} battute di fila",
        "a change is at least {v} lines in a row",
    ),
    "soglia_segni_quota_inglese_corta": (
        "su una parte corta parole comuni inglesi sotto il {v}",
        "on a short part common English words under {v}",
    ),
    "soglia_segni_parole_al_minuto_massime": (
        "il testo sbagliato va sotto {v} parole al minuto",
        "wrong text runs under {v} words a minute",
    ),
    "soglia_segni_parole_per_battuta_massime": (
        "e ha battute sotto {v} parole",
        "and has lines under {v} words",
    ),

    "soglia_segni_quota_inglese_veloce": (
        "all'inizio anche veloce è sbagliato sotto il {v} di parole comuni",
        "at the start even fast text is wrong under {v} common words",
    ),
    "soglia_segni_parole_per_battuta_veloce": (
        "o con battute fino a {v} parole",
        "or with lines up to {v} words",
    ),
    "soglia_segni_quota_lingua_minima": (
        "una lingua si legge dal {v} di parole comuni",
        "a language is read from {v} common words",
    ),
    "soglia_segni_quota_nessuna_lingua": (
        "sotto il {v} per tutte e due, nessuna lingua",
        "under {v} for both, no language",
    ),
    "soglia_segni_rapporto_lingua": ("e {v} volte quelle dell'altra", "and {v} times the other's"),
    "soglia_segni_segno_del_giudizio": (
        "quali giudizi diventano un segno",
        "which judgements become a mark",
    ),
    "quota_per_cento": ("{n} per cento", "{n} percent"),


    "testo_fatto_da_zona": ("trascritto sul Mac", "transcribed on the Mac"),
    "cattura_trascritta_sul_mac": ("trascritta sul Mac", "transcribed on the Mac"),
    "cattura_senza_testo_da": (
        "{fonte} non ha il testo di questa chiamata",
        "{fonte} has no text for this call",
    ),
    "cattura_fallita_da": (
        "{fonte} non è riuscito a trascriverla",
        "{fonte} couldn't transcribe it",
    ),
    "chiamata_in_corso": (
        "Sto trascrivendo la chiamata sul Mac.",
        "Transcribing the call on the Mac.",
    ),
    "chiamata_in_coda": (
        "In coda, il Mac adesso è carico. La trascrivo appena c'è posto.",
        "Queued, the Mac is busy right now. I'll transcribe it as soon as there's room.",
    ),
    "chiamata_fatta": ("Trascritta sul Mac.", "Transcribed on the Mac."),
    "chiamata_non_serve": (
        "Questa chiamata ha già il testo, non serve trascriverla.",
        "This call already has its text, no need to transcribe it.",
    ),
    "trascrizione_motivo_audio_mancante": (
        "l'audio della chiamata non è sul Mac",
        "the call audio isn't on the Mac",
    ),
    "gesto_no_chiamata_senza_audio": (
        "L'audio di questa chiamata non è ancora sul Mac, si trascrive quando arriva.",
        "This call's audio isn't on the Mac yet, it can be transcribed once it arrives.",
    ),


    "fonte_chat_meet": ("Chat di Meet", "Meet chats"),
    "cattura_solo_chat": ("la chat della riunione, senza parlato", "the meeting chat, no speech"),
    "segno_solo_chat": ("solo la chat", "chat only"),
    "solo_chat_aperta": (
        "Questa è la chat della riunione, la registrazione non c'è.",
        "This is the meeting chat, there's no recording.",
    ),
    "anche_chat": ("C'è anche la chat della riunione.", "There's also the meeting chat."),
    "perche_stessa_riunione": (
        "unite perché sono la stessa riunione di Meet",
        "merged because they're the same Meet meeting",
    ),
    "strumento_conto_chat_n": ("{n} chat", "{n} chats"),
    "strumento_conto_chat_uno": ("Una chat", "One chat"),

    "letto_audio_meet": (
        "L'audio di {k} video di Meet su {n} è sul Mac",
        "The audio of {k} of {n} Meet videos is on the Mac",
    ),
    "strumento_audio_meet_in_arrivo_n": (
        "L'audio di {n} video è sul Mac, gli altri arrivano al prossimo giro.",
        "The audio of {n} videos is on the Mac, the rest arrives with the next run.",
    ),
    "strumento_audio_meet_in_arrivo_uno": (
        "L'audio di un video è sul Mac, gli altri arrivano al prossimo giro.",
        "The audio of one video is on the Mac, the rest arrives with the next run.",
    ),
    "strumento_video_non_su_drive_n": (
        "{n} video non sono più su Drive.",
        "{n} videos are no longer on Drive.",
    ),
    "strumento_video_non_su_drive_uno": (
        "Un video non è più su Drive.",
        "One video is no longer on Drive.",
    ),
    "strumento_video_senza_audio_n": ("{n} video senza audio.", "{n} videos without audio."),
    "strumento_video_senza_audio_uno": ("Un video senza audio.", "One video without audio."),
}


TESTI = {
    k: (it.replace("{app}", _SIGLA), en.replace("{app}", _SIGLA)) for k, (it, en) in TESTI.items()
}


MESI: tuple[tuple[str, str], ...] = tuple(
    zip(sb_forma.calendario("it")["mesi"], sb_forma.calendario("en")["mesi"])
)



GIORNI: tuple[tuple[str, str], ...] = tuple(
    zip(sb_forma.calendario("it")["giorni"], sb_forma.calendario("en")["giorni"])
)






FONTI: dict[tuple[str, str | None], str] = {
    ("plaud", None): "fonte_plaud",
    ("tactiq", None): "fonte_tactiq",
    ("attio", None): "fonte_attio",
    ("gdrive", "appunti_gemini"): "fonte_gemini",
    ("gdrive", "registrazione_meet"): "fonte_meet",

    ("gdrive", "trascrizione_meet"): "fonte_trascrizioni_meet",

    ("gdrive", "chat_meet"): "fonte_chat_meet",
    ("voicememos", None): "fonte_memo",
    ("whatsapp", None): "fonte_whatsapp",
    ("slack", None): "fonte_slack",
    ("email", None): "fonte_posta",
    ("porta", None): "fonte_file",
}


TIPI: dict[str, str] = {
    "riunione_online": "tipo_call",
    "telefonata": "tipo_telefonata",
    "di_persona": "tipo_di_persona",
    "una_voce": "tipo_una_voce",
    "vocale": "tipo_vocale",
    "non_so": "tipo_non_si_sa",
}


TIPO_PERCHE: dict[str, str] = {
    k: f"tipo_perche_{k}"
    for k in (
        "detto_da_te",
        "piattaforma_online",
        "appunti_meet",
        "gemello_online",
        "huddle",
        "verbale",
        "memo",
        "vocale",
        "dalla_fonte",
        "voce_al_telefono",
        "una_voce",
        "nome_del_file",
        "file_caricato",
        "nessun_indizio",
    )
}



COME_REGISTRATA: dict[str, str] = {
    "con_registratore": "con_registratore",
    "con_app": "con_app",
    "con_file_caricato": "con_file_caricato",
    "con_esempio": "con_esempio",
}


GRADI: dict[str, str] = {
    "da_te": "grado_da_te",
    "letto_sicuro": "grado_letto_sicuro",
    "letto_forse": "grado_letto_forse",
    "proposto": "grado_proposto",
    "da_chiedere": "grado_da_chiedere",
    "non_so": "grado_non_so",
    "ipotesi": "grado_ipotesi",
    "fondo": "grado_fondo",
    "piattaforma": "grado_piattaforma",
}



STATI_STRUMENTO: dict[str, str] = {
    "da_sole": "strumento_da_solo",
    "a_mano": "strumento_a_mano",
    "da_collegare": "strumento_da_collegare",
    "a_parte": "strumento_a_parte",
    "chiuse": "strumento_chiuso",
    "inventari": "strumento_da_solo",
    "file_aggiunti": "strumento_file_aggiunti",
    "dalla_app": "strumento_dalla_app",
}


STATI_CATTURA: dict[str, str] = {
    "trascritta": "cattura_trascritta",
    "non_ancora_letta": "cattura_arrivata",
    "fallita": "cattura_fallita",
    "vuota": "cattura_vuota",
    "sostituita": "cattura_sostituita",
    "sparita": "cattura_sparita",
    "solo_appunti": "cattura_solo_appunti",

    "audio_nella_app": "cattura_audio_nella_app",

    "solo_riassunto": "cattura_solo_riassunto",
    "solo_avviso": "cattura_solo_avviso",

    "solo_chat": "cattura_solo_chat",
}


ESITI_PORTA: dict[str, str] = {
    "entrato": "file_entrato",
    "gia_c_era": "file_doppio",
    "formato": "file_formato",
    "non_trovato": "file_non_trovato",
}


STATI_TRASCRIZIONE: dict[str, str] = {
    "da_fare": "file_da_trascrivere",
    "in_coda": "file_in_coda",
    "in_corso": "file_in_corso",
    "rimandata": "file_rimandata",
    "pronta": "file_fatto",
    "non_riuscita": "file_non_riuscita",
    "non_serve": "file_non_serve",
}



STATI_TRASCRIZIONE_CHIAMATA: dict[str, str] = {
    "in_coda": "chiamata_in_coda",
    "in_corso": "chiamata_in_corso",
    "pronta": "chiamata_fatta",
    "non_serve": "chiamata_non_serve",
}



TESTO_FATTO_DA: dict[str, str] = {"zona": "testo_fatto_da_zona"}




PROVENIENZE: dict[str, str] = {
    _libreria.DA_CONFERMA_RUOLO: "provenienza_da_te",
    "etichetta su Plaud": "provenienza_etichetta",
}


STATI_NOMI: dict[str, str] = {
    "tutti": "nomi_tutti",
    "da_finire": "nomi_da_finire",
    "nessuno": "nomi_nessuno",
    "non_serve": "nomi_non_serve",
}



STATI_NOMI_CATTURA: dict[str, str] = {
    "nomi_nessuno": "cattura_nomi_nessuno",
    "nomi_in_parte": "cattura_nomi_in_parte",
    "nomi_chiusa": "cattura_nomi_chiusa",
    "nomi_in_lettura": "cattura_nomi_in_lettura",
    "nomi_letta": "cattura_nomi_letta",
    "nomi_confermata": "cattura_nomi_confermata",
    "nomi_pezzi_brevi": "cattura_nomi_pezzi_brevi",
    "nomi_da_piattaforma": "cattura_nomi_da_piattaforma",
    "nomi_una_voce": "cattura_nomi_una_voce",
}




STATO_NOMI_DA_CATTURA: dict[str, str] = _scheda.STATO_NOMI_DA_CATTURA


DA_VEDERE: dict[str, str] = {
    "voci_senza_nome": "segno_senza_nome_n",
    "domande_aperte": "segno_domanda",
    "forse_la_stessa": "segno_forse_stessa",
    "senza_data": "segno_senza_data",
}


SEGNI_VOCE: dict[str, str] = {
    "mista": "segno_voce_mista",
    "fondo": "grado_fondo",
    "telefono": "canale_telefono",
    "ha_la_tua_voce": "segno_tua_voce",
}


LEGAMI: dict[str, str] = {
    "trovato": "perche_parole",
    "a_mano": "perche_da_te",
    "pezzi": "perche_pezzi",
}


INIZIO_DA: dict[str, str] = {
    "fonte": "inizio_da_fonte",
    "metadati": "inizio_da_metadati",
    "nome_file": "inizio_da_nome_file",
    "data_file": "inizio_da_data_file",
    "mail": "inizio_da_mail",
    "calendario": "inizio_da_calendario",
    "a_mano": "inizio_da_te",
}


AUDIO: dict[str, str] = {
    "sul_mac": "audio_sul_mac",
    "nella_fonte": "audio_su_fonte",
    "mai": "audio_mai",
}


NOMI_FONTE: dict[str, str] = {
    "lavoro_dei_nomi": "nomi_dal_lavoro",
    "piattaforma": "nomi_da_strumento",
    "nessuno": "manca_nomi",
}


AVVISI_VOCI: dict[str, str] = {
    "manca_libreria": "voci_avviso_mancano",
    "libreria_illeggibile": "voci_avviso_illeggibili",
    "forma_nuova": "voci_avviso_forma_nuova",
    "vecchia": "voci_giro_del",
    "conti_non_tornano": "voci_avviso_conti",
    "modelli_diversi": "voci_avviso_modelli",
    "impronte_mancanti": "voci_avviso_senza_minuti",
    "manca_r4": "voci_avviso_senza_giro",
}


IDENTITA_COME: dict[str, str] = {
    "da_owner": "identita_da_te",
    "stessa_persona": "identita_stessa_persona",
    "email": "identita_email",
    "alias": "identita_dal_nome",
    "nome_unico": "identita_dal_nome",
    "nome_dominante": "identita_dal_nome",
    "nessuna_scheda": "identita_nessuna",
    "piu_schede": "identita_piu",
    "una_parola": "identita_una_parola",
}



PERCHE_TOLTA: dict[str, str] = {
    "voce_owner": "tolta_voce_owner",
    "calamita": "tolta_calamita",
    "senza_audio": "tolta_senza_audio",
    "rubrica": "tolta_rubrica",
}




MOTIVI_TESTO: dict[str, str] = {
    "testo_attio": "perche_testo_attio",
    "testo_attio_testa": "perche_testo_attio_testa",
    "testo_attio_coda": "perche_testo_attio_coda",
    "testo_attio_mezzo": "perche_testo_attio_mezzo",
    "testo_tactiq": "perche_testo_tactiq",
    "testo_plaud_lingua": "perche_testo_plaud_lingua",
    "testo_plaud_piu_parole": "perche_testo_plaud_piu_parole",
    "testo_plaud_solo": "perche_testo_plaud_solo",
    "pezzi_plaud": "perche_pezzi_plaud",
    "pezzo_segnato": "perche_pezzo_segnato",
    "testo_di_owner": "perche_testo_di_owner",
    "testo_altro": "perche_testo_altro",
    "testo_altro_lingua": "perche_testo_altro_lingua",
}



MOTIVI_VOCI: dict[str, str] = {
    "voci_parlato": "perche_voci_parlato",
    "voci_di_owner": "perche_voci_di_owner",
}


MOTIVI_AUDIO: dict[str, str] = {
    "audio_da": "perche_audio_da",
    "audio_di_owner": "perche_audio_di_owner",
}



DA_CONFERMARE: dict[str, str] = {
    "non_allineata": "perche_da_confermare",
    "correzione_plaud_tactiq": "perche_da_confermare",
    "pezzo_segnato": "perche_da_confermare",
    "unite_turni": "perche_da_confermare",
}


MOTIVI_CANDIDATO: dict[str, str] = {
    "stessa_ora": "perche_stessa_ora",
    "stessa_ora_titolo_simile": "perche_orario",
    "parlato_in_parte": "perche_parlato_in_parte",
    "testo_tactiq_lingua": "perche_forse_lingua",
    "testo_corto": "perche_forse_corto",
    "titolo_stesso_giorno": "perche_titolo_stesso_giorno",
    "nomi_nel_tempo": "perche_nomi_nel_tempo",
}



METODI_UNIONE: dict[str, str] = {
    "turni": "perche_unite_turni",
    "stesso_documento": "perche_stesso_documento",
    "titolo_e_giorno": "perche_titolo_e_giorno",

    "stessa_riunione": "perche_stessa_riunione",
}



PAROLE_ANCHE_IN: dict[str, str] = {
    "contiene": "anche_in_contiene",
    "dentro": "anche_in_dentro",
    "stesso": "anche_in_stesso",
    "ultimi": "anche_in_ultimi",
    "primi": "anche_in_primi",
    "orari": "anche_in_orari",
}


RIGHE_TEMPO: dict[str, str] = {
    "anche_prima": "tempo_anche_prima",
    "anche_dopo": "tempo_anche_dopo",
    "cominciato_dopo": "tempo_cominciato_dopo",
    "fermato_prima": "tempo_fermato_prima",
    "silenzio_fine": "tempo_silenzio_fine",
    "orario_spostato": "tempo_orario_spostato",
    "silenzio_inizio": "tempo_silenzio_inizio",
}


SEGNI_TESTO: dict[str, str] = {
    "sbagliata": "segno_testo_sbagliata",
    "in_parte": "segno_testo_in_parte",
    "forse": "segno_testo_forse",
}


STATI_REGOLA: dict[str, str] = {
    "attiva": "regola_attiva",
    "spenta": "regola_spenta",
    "superata": "regola_superata",
    "proposta": "regola_proposta",
}




SOGLIE: dict[str, tuple[str, str]] = {
    "au-indice.COPIA_MIN_CARATTERI": ("soglia_indice_copia_min_caratteri", "n"),
    "au-indice.DURATA_IGNOTA_S": ("soglia_indice_durata_ignota_s", "s"),
    "au-indice.LETTORI_COPIE": ("soglia_indice_lettori_copie", "nomi"),
    "au-indice.MARGINE_DEBOLE_S": ("soglia_indice_margine_debole_s", "s"),
    "au-indice.ORA_DEBOLE": ("soglia_indice_ora_debole", "nomi"),
    "au-indice.SOVRAPPOSIZIONE_MIN_S": ("soglia_indice_sovrapposizione_min_s", "s"),
    "au-indice.TITOLO_SIMILE": ("soglia_indice_titolo_simile", "quota"),
    "au-indice.VICINE_S": ("soglia_indice_vicine_s", "s"),
    "au_inutili.COPERTURA_PEZZI_MIN": ("soglia_inutili_copertura_pezzi_min", "quota"),
    "au_inutili.FONTI_TESTO_DELLA_CATENA": ("soglia_inutili_fonti", "nomi"),
    "au_inutili.MARGINE_PEZZI_S": ("soglia_inutili_margine_pezzi_s", "s"),
    "au_inutili.PAROLE_QUASI_NIENTE": ("soglia_inutili_parole_quasi_niente", "n"),
    "au_legami.COPERTA_DA_UNA": ("soglia_legami_coperta_da_una", "quota"),
    "au_legami.METODI_UNIONE_REGISTRAZIONE": ("soglia_legami_metodi_unione_registrazione", ""),
    "au_legami.METODO_STESSA_RIUNIONE": ("soglia_legami_metodo_stessa_riunione", ""),
    "au-indice.VERSIONE_CHAT_MEET": ("soglia_indice_versione_chat_meet", "n"),
    "au_parlato.BASE_TERNE_MAX": ("soglia_parlato_base_terne_max", "n"),
    "au_parlato.FINESTRA_S": ("soglia_parlato_finestra_s", "s"),
    "au_parlato.LETTERE_RARA": ("soglia_parlato_lettere_rara", "n"),
    "au_parlato.MAX_RIPETIZIONI": ("soglia_parlato_max_ripetizioni", "n"),
    "au_parlato.MAX_RIPETIZIONI_TERNA": ("soglia_parlato_max_ripetizioni_terna", "n"),
    "au_parlato.MIN_RARE": ("soglia_parlato_min_rare", "n"),
    "au_parlato.PASSO_S": ("soglia_parlato_passo_s", "s"),
    "au_parlato.PASSO_TERNE_S": ("soglia_parlato_passo_terne_s", "s"),
    "au_parlato.SOGLIA_TERNE": ("soglia_parlato_soglia_terne", "n"),
    "au_ruoli.ALLINEAMENTI_BUONI": ("soglia_ruoli_allineamenti_buoni", ""),
    "au_ruoli.BATTUTA_MAX_S": ("soglia_ruoli_battuta_max_s", "s"),
    "au_ruoli.COPERTURA_PAROLA": ("soglia_ruoli_copertura_parola", "quota"),
    "au_ruoli.DA_CONFERMARE": ("soglia_ruoli_da_confermare", ""),
    "au_ruoli.FONTI_ONLINE": ("soglia_ruoli_fonti_online", "nomi"),
    "au_ruoli.GRADI_SICURI": ("soglia_ruoli_gradi_sicuri", ""),
    "au_ruoli.NOMI_NEL_TEMPO_PICCO": ("soglia_ruoli_nomi_nel_tempo_picco", "x"),
    "au_ruoli.NOMI_NEL_TEMPO_VOTI": ("soglia_ruoli_nomi_nel_tempo_voti", "n"),
    "au_ruoli.ORA_QUOTA_MIN": ("soglia_ruoli_ora_quota_min", "quota"),
    "au_ruoli.ORDINE_TESTO": ("soglia_ruoli_ordine_testo", "nomi"),
    "au_ruoli.ORDINE_VOCI": ("soglia_ruoli_ordine_voci", "nomi"),
    "au_ruoli.PAROLE_IN_PIU_MIN": ("soglia_ruoli_parole_in_piu_min", "n"),
    "au_ruoli.PAROLE_MINUTO": ("soglia_ruoli_parole_minuto", "n"),
    "au_ruoli.PASSO_S": ("soglia_ruoli_passo_s", "s"),
    "au_ruoli.PERSONE_COMUNI_MIN": ("soglia_ruoli_persone_comuni_min", "n"),
    "au_ruoli.PEZZO_COMUNI_MIN": ("soglia_ruoli_pezzo_comuni_min", "min"),
    "au_ruoli.PEZZO_MIN_MINUTI": ("soglia_ruoli_pezzo_min_minuti", "min"),
    "au_ruoli.QUOTA_PARLATO_VOCI": ("soglia_ruoli_quota_parlato_voci", "quota"),
    "au_ruoli.RARE_CON_TERNE_MIN": ("soglia_ruoli_rare_con_terne_min", "n"),
    "au_ruoli.REGISTRATORI": ("soglia_ruoli_registratori", "nomi"),
    "au_ruoli.RIASSUNTO_FINITA_DA_S": ("soglia_ruoli_riassunto_finita_da_s", "s"),
    "au_ruoli.SEGNI_DOPO": ("soglia_ruoli_segni_dopo", ""),
    "au_ruoli.SEGNI_DOPO_I_SANI": ("soglia_ruoli_segni_dopo_i_sani", ""),
    "au_ruoli.SEGNI_PER_TURNI": ("soglia_ruoli_segni_per_turni", ""),
    "au_ruoli.SENZA_PARLATO_ENTRO_S": ("soglia_ruoli_senza_parlato_entro_s", "s"),
    "au_ruoli.SENZA_PARLATO_PERSONA_ENTRO_S": ("soglia_ruoli_senza_parlato_persona_entro_s", "s"),
    "au_ruoli.SERVIZI_AVVISO_PER_TITOLO": ("soglia_ruoli_servizi_avviso_per_titolo", "nomi"),
    "au_ruoli.SERVIZI_MAI_PER_TITOLO": ("soglia_ruoli_servizi_mai_per_titolo", "nomi"),
    "au_ruoli.SILENZIO_RIGA_S": ("soglia_ruoli_silenzio_riga_s", "s"),
    "au_ruoli.SOGLIA_PLAUD_TACTIQ": ("soglia_ruoli_soglia_plaud_tactiq", "x"),
    "au_ruoli.STATI_SENZA_PARLATO": ("soglia_ruoli_stati_senza_parlato", ""),
    "au_ruoli.TURNI_FINESTRA_S": ("soglia_ruoli_turni_finestra_s", "s"),
    "au_ruoli.TURNI_LONTANO_S": ("soglia_ruoli_turni_lontano_s", "s"),
    "au_ruoli.TURNI_PASSO_S": ("soglia_ruoli_turni_passo_s", "s"),
    "au_ruoli.TURNI_PICCO": ("soglia_ruoli_turni_picco", "x"),
    "au_ruoli.TURNI_SCARTO_MAX_ATTIO_S": ("soglia_ruoli_turni_scarto_max_attio_s", "s"),
    "au_ruoli.TURNI_SCARTO_MAX_S": ("soglia_ruoli_turni_scarto_max_s", "s"),
    "au_ruoli.TURNI_VOTI": ("soglia_ruoli_turni_voti", "n"),
    "au_scheda.MOTIVO_TESTO": ("soglia_scheda_motivo_testo", ""),
    "au_segni.DISTINTE_MINIME": ("soglia_segni_distinte_minime", "quota"),
    "au_segni.FINESTRA_S": ("soglia_segni_finestra_s", "s"),
    "au_segni.FINESTRE_DI_FILA": ("soglia_segni_finestre_di_fila", "n"),
    "au_segni.PASSO_FINESTRA_S": ("soglia_segni_passo_finestra_s", "s"),
    "au_segni.FONTI_CON_SEGNO": ("soglia_segni_fonti_con_segno", "nomi"),
    "au_segni.GIUDIZI": ("soglia_segni_giudizi", ""),
    "au_segni.LINGUA_LETTA": ("soglia_segni_lingua_letta", ""),
    "au_segni.PAROLA": ("soglia_segni_parola", ""),
    "au_segni.PAROLE_COMUNI_EN": ("soglia_segni_parole_comuni_en", ""),
    "au_segni.PAROLE_COMUNI_ES": ("soglia_segni_parole_comuni_es", ""),
    "au_segni.PAROLE_COMUNI_IT": ("soglia_segni_parole_comuni_it", ""),
    "au_segni.PAROLE_MINIME": ("soglia_segni_parole_minime", "n"),
    "au_segni.PAROLE_PER_FINESTRA": ("soglia_segni_parole_per_finestra", "n"),
    "au_segni.PAROLE_PER_GIUDICARE": ("soglia_segni_parole_per_giudicare", "n"),
    "au_segni.PEZZO_DISTINTE": ("soglia_segni_pezzo_distinte", "n"),
    "au_segni.QUOTA_INGLESE_MASSIMA": ("soglia_segni_quota_inglese_massima", "quota"),
    "au_segni.QUOTA_SPAGNOLA_MASSIMA": ("soglia_segni_quota_spagnola_massima", "quota"),

    "au_segni.PAROLE_STRANIERE_MINIME": ("soglia_segni_parole_straniere_minime", "n"),
    "au_segni.BATTUTE_DI_FILA": ("soglia_segni_battute_di_fila", "n"),
    "au_segni.QUOTA_INGLESE_CORTA": ("soglia_segni_quota_inglese_corta", "quota"),
    "au_segni.PAROLE_AL_MINUTO_MASSIME": ("soglia_segni_parole_al_minuto_massime", "n"),
    "au_segni.PAROLE_PER_BATTUTA_MASSIME": ("soglia_segni_parole_per_battuta_massime", "n"),

    "au_segni.QUOTA_INGLESE_VELOCE": ("soglia_segni_quota_inglese_veloce", "quota"),
    "au_segni.PAROLE_PER_BATTUTA_VELOCE": ("soglia_segni_parole_per_battuta_veloce", "n"),
    "au_segni.QUOTA_LINGUA_MINIMA": ("soglia_segni_quota_lingua_minima", "quota"),
    "au_segni.QUOTA_NESSUNA_LINGUA": ("soglia_segni_quota_nessuna_lingua", "quota"),
    "au_segni.RAPPORTO_LINGUA": ("soglia_segni_rapporto_lingua", "n"),
    "au_segni.SEGNO_DEL_GIUDIZIO": ("soglia_segni_segno_del_giudizio", ""),
}


NOMI_IN_SOGLIA: dict[str, str] = {
    "plaud": "fonte_plaud",
    "tactiq": "fonte_tactiq",
    "attio": "fonte_attio",
    "gdrive": "fonte_google_drive",
    "gemini": "fonte_gemini",
    "meet": "nome_meet",
    "voicememos": "fonte_memo",
    "memo": "fonte_memo",
    "porta": "fonte_file",
}


RISPETTATA: dict[str, str] = {
    "sì": "regola_rispettata_si",
    "in parte": "regola_rispettata_in_parte",
    "no": "regola_rispettata_no",
    "": "regola_da_riverificare",
}





def testi(lingua: str | None = None) -> dict[str, str]:
    ""

    return scegli(TESTI, lingua)


def t(chiave: str, lingua: str | None = None, **segnaposti: object) -> str:
    ""



    import sb_lingua

    return sb_lingua.t(TESTI, chiave, lingua, **segnaposti)


def conta(chiave: str, n: int, lingua: str | None = None, **segnaposti: object) -> str:
    ""



    import sb_lingua

    return sb_lingua.conta(
        TESTI, chiave, n, lingua, segnaposto=_SEGNAPOSTO_NUMERO.get(chiave, "n"), **segnaposti
    )


def chiave_fonte(fonte: str, canale: str | None = None) -> str | None:
    ""


    if fonte and ":" not in fonte:
        fonte = _scheda.fonte_di(fonte)
    return FONTI.get((fonte, canale)) or FONTI.get((fonte, None))


def chiave_provenienza(da: str) -> str:
    ""
    if _libreria.e_conferma(da):
        return PROVENIENZE[_libreria.DA_CONFERMA_RUOLO]
    return PROVENIENZE.get(da, "")


def stato_nomi(stati_catture: list[str]) -> str | None:
    ""

    return _scheda.stato_nomi_da_cattura(stati_catture) or None


def numero(n: int | float, lingua: str | None = None) -> str:
    ""
    return sb_forma.numero(n, lingua)


def data(giorno: datetime.date, lingua: str | None = None, anno: bool = False) -> str:
    ""
    return sb_forma.data(giorno, lingua, anno)


def giorno_lungo(giorno: datetime.date, lingua: str | None = None, anno: bool = False) -> str:
    ""
    i = 1 if ((lingua == "en") if lingua is not None else inglese()) else 0
    return f"{GIORNI[giorno.weekday()][i]} {data(giorno, lingua, anno)}"


def durata(secondi: float | None, lingua: str | None = None) -> str:
    ""


    if not secondi:
        return ""
    minuti = int(round(secondi / 60))
    if minuti < 1:
        return t("durata_meno_di_un_minuto", lingua)
    if minuti < 60:
        return t("durata_min", lingua, n=minuti)
    ore, resto = divmod(minuti, 60)
    if resto == 0:
        return t("durata_ore_tonde", lingua, h=ore)
    return t("durata_ore", lingua, h=ore, m=resto)


def minuti_di_voce(minuti: float | None, lingua: str | None = None) -> str:
    ""

    if minuti is None:
        return ""
    n = int(round(minuti))
    if n < 1:
        return t("voci_minuti_meno_di_uno", lingua)
    return conta("voci_minuti", n, lingua)


def durata_scarto(secondi: float | None, lingua: str | None = None) -> str:
    ""

    if not secondi:
        return ""
    s = abs(secondi)
    giorni = int(round(s / 86400))
    if giorni >= 1 and s >= 86400 - 1800:
        return conta("durata_giorni", giorni, lingua)
    return durata(s, lingua)


def decimale(x: float, lingua: str | None = None, cifre: int = 2) -> str:
    ""
    return sb_forma.decimale(x, lingua, cifre)


def frase_anche_in(
    parola: str, cosa: str, secondi: float | None = None, lingua: str | None = None
) -> str:
    ""


    chiave = PAROLE_ANCHE_IN.get(parola)
    if chiave is None:
        return t("anche_in_copre", lingua, cosa=cosa)
    if parola in ("primi", "ultimi"):
        if not secondi:
            return t("anche_in_copre", lingua, cosa=cosa)
        if secondi < 30:
            return t(f"{chiave}_breve", lingua, cosa=cosa)
        return t(chiave, lingua, cosa=cosa, durata=durata(secondi, lingua))
    return t(chiave, lingua, cosa=cosa)


def riga_tempo(chiave: str, fonte: str, secondi: float | None, lingua: str | None = None) -> str:
    ""

    parola = RIGHE_TEMPO.get(chiave)
    if parola is None or not secondi:
        return ""
    quanto = (
        durata_scarto(secondi, lingua) if chiave == "orario_spostato" else durata(secondi, lingua)
    )
    return t(parola, lingua, fonte=fonte, durata=quanto)


def frase_altra_lingua(n: int, k: int = 0, lingua: str | None = None) -> str:
    ""

    if n and k:
        return f"{conta('strumento_altra_lingua_n', n, lingua)}, {conta('strumento_in_parte_n', k, lingua)}"
    if n:
        return conta("strumento_altra_lingua_n", n, lingua)
    if k:
        return conta("strumento_altra_lingua_in_parte_n", k, lingua)
    return ""


def frase_la_tua_scelta(lingua: str | None = None) -> str:
    ""

    en = (lingua == "en") if lingua is not None else inglese()
    a, b = ("“", "”") if en else ("«", "»")

    def nome(chiave: str) -> str:
        return f"{a}{t(chiave, lingua)}{b}"

    return t(
        "regole_la_tua_scelta_frase",
        lingua,
        testo=nome("azione_usa_testo"),
        audio=nome("azione_usa_audio"),
        voci=nome("azione_principale"),
        torna=nome("azione_torna_automatica"),
    )


def soglia(nome: str, valore: object = None, lingua: str | None = None) -> str:
    ""


    voce = SOGLIE.get(nome)
    if voce is None:
        return ""
    chiave, modo = voce
    en = (lingua == "en") if lingua is not None else inglese()
    v = ""
    cifra = isinstance(valore, int | float) and not isinstance(valore, bool)
    if modo == "s" and cifra:
        v = conta("durata_secondi", int(valore), lingua) if valore < 60 else durata(valore, lingua)
    elif modo == "min" and cifra:
        v = durata(valore * 60, lingua)
    elif modo == "n" and cifra:
        v = numero(valore, lingua)
    elif modo == "x" and cifra:
        v = decimale(valore, lingua)
    elif modo == "quota" and cifra:
        v = t("quota_per_cento", lingua, n=numero(valore * 100, lingua))
    elif modo == "nomi" and isinstance(valore, list | tuple):
        chiavi = [NOMI_IN_SOGLIA.get(x) or chiave_fonte(str(x)) for x in valore]
        nomi = [t(k, lingua) for k in chiavi if k]
        e = " and " if en else " e "
        v = nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + e + nomi[-1] if nomi else ""
    if modo and not v:
        return ""
    return t(chiave, lingua, v=v)



_SEGNAPOSTO_NUMERO = {
    "testa_doppie": "g",
    "testa_pezzi": "g",
    "testa_domande": "d",
    "strumento_legate": "k",
    "voci_minuti": "minuti",
}


class _Mancanti(dict):
    ""

    def __missing__(self, chiave: str) -> str:
        return "{" + chiave + "}"

""









from __future__ import annotations

import os as _os
import sys as _sys




_CARTELLA = _os.path.dirname(_os.path.abspath(globals().get("__file__") or "sb_parole.py"))
if _CARTELLA not in _sys.path:
    _sys.path.insert(0, _CARTELLA)
from sb_forma import coppie  # noqa: E402
from sb_lingua import Coppie, inglese, scegli  # noqa: E402







def _nome_app():
    ""




    import importlib.util as _iu
    import types as _types
    from pathlib import Path as _Path

    try:
        spec = _iu.spec_from_file_location(
            "sb_nome_app", _Path(__file__).resolve().parent / "sb_nome_app.py"
        )
        modulo = _iu.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        for nome in ("SIGLA", "NOME_ESTESO", "AIUTO_IT", "AIUTO_EN"):
            getattr(modulo, nome)
        return modulo
    except Exception:  # noqa: BLE001 - any failure of the edition file: start again with the short name
        return _types.SimpleNamespace(SIGLA="SB", NOME_ESTESO="SB", AIUTO_IT="SB", AIUTO_EN="SB")


_NOME_APP = _nome_app()

_SIGLA = _NOME_APP.SIGLA


_TERMINALE = getattr(_NOME_APP, "TERMINALE", "") or ""
_SU_TERMINALE = f" su {_TERMINALE}" if _TERMINALE else ""
_IN_TERMINALE = f" in {_TERMINALE}" if _TERMINALE else ""





_SUGLI_ABBONAMENTI = getattr(_NOME_APP, "SPESA", "chiave") == "abbonamenti"


_STADI: Coppie = {
    "l0_download": (
        ("Scarico delle fonti", "Source download"),
        (
            "Porta sul Mac i dati nuovi delle fonti automatiche, una dopo l'altra. Quelle a mano restano fuori.",
            "Brings the new data from the automatic sources onto the Mac, one after another. The manual ones stay out.",
        ),
    ),
    "l1_personio": (
        ("Dipendenti da Personio", "Employees from Personio"),
        (
            "Prepara l'elenco dei dipendenti, che serve a riconoscere i soprannomi su Slack.",
            "Prepares the list of employees, used to recognize nicknames on Slack.",
        ),
    ),
    "l1_personio_assenze": (
        ("Assenze da Personio", "Absences from Personio"),
        (
            "Mette ferie e permessi in una tabella giorno per giorno.",
            "Puts vacations and leaves into a day-by-day table.",
        ),
    ),
    "l1_phase1": (
        ("Lettura delle fonti principali", "Reading the main sources"),
        (
            "Rilegge tredici fonti già scaricate, dalla posta ai memo vocali.",
            "Re-reads thirteen sources already downloaded, from email to voice memos.",
        ),
    ),
    "l1_speaker_analysis": (
        ("Elenco delle registrazioni Plaud", "List of Plaud recordings"),
        (
            "Aggiorna la lista delle registrazioni da leggere.",
            "Updates the list of recordings to read.",
        ),
    ),
    "l1_phase2": (
        ("Lettura di call e registrazioni", "Reading calls and recordings"),
        (
            "Rilegge Tactiq e Plaud, dopo che le persone sono già note.",
            "Re-reads Tactiq and Plaud, after the people are already known.",
        ),
    ),
    "l1_phase3_wa_deep": (
        ("Documenti e foto di WhatsApp", "WhatsApp documents and photos"),
        ("Tira fuori documenti e foto dalle chat.", "Pulls documents and photos out of the chats."),
    ),
    "l2_merge": (
        ("Unione dei contatti", "Merging contacts"),
        (
            "Mette le persone di tutte le fonti in un'unica rubrica.",
            "Puts the people from all sources into a single address book.",
        ),
    ),
    "l2_entity_map_cleanup": (
        ("Pulizia dei collegamenti", "Cleaning up links"),
        (
            "Toglie i collegamenti rimasti senza persona dopo l'unione.",
            "Removes the links left without a person after the merge.",
        ),
    ),
    "l2_duckdb": (
        ("Viste per le domande", "Views for questions"),
        (
            "Prepara il database che interroga i file senza copiarli.",
            "Prepares the database that queries the files without copying them.",
        ),
    ),
    "l2_sqi": (
        ("Qualità del segnale", "Signal quality"),
        (
            "Separa il rumore dal segnale per mittente, canale, registrazione e call.",
            "Separates noise from signal by sender, channel, recording and call.",
        ),
    ),
    "l3_extract": (
        ("Decisioni dai testi", "Decisions from the texts"),
        (
            "Il modello legge i testi e ne tira fuori le decisioni.",
            "The model reads the texts and pulls out the decisions.",
        ),
    ),
    "l3_extract_rel": (
        ("Relazioni dai testi", "Relationships from the texts"),
        (
            "Il modello legge i testi e ne tira fuori chi è legato a chi.",
            "The model reads the texts and pulls out who is connected to whom.",
        ),
    ),
    "l3_deep_extract": (
        ("Fatti dai testi", "Facts from the texts"),
        (
            "Il modello legge i testi più a fondo e ne tira fuori i fatti.",
            "The model reads the texts more deeply and pulls out the facts.",
        ),
    ),
    "l1_inventario": (
        ("Inventario", "Inventory"),
        (
            "Unisce le fonti di inventario in due tabelle, domini e repo.",
            "Merges the inventory sources into two tables, domains and repos.",
        ),
    ),
    "l2_knowledge_extract": (
        ("Fatti nel cervello", "Facts into the brain"),
        (
            "Scrive i fatti nuovi nelle schede di persone e aziende. È l'unico step che porta fatti nuovi.",
            "Writes the new facts into the cards for people and companies. It's the only step that brings new facts.",
        ),
    ),
    "l2_ricorrenze": (
        ("Compleanni e onomastici", "Birthdays and name days"),
        (
            "Mette date di nascita, compleanni e onomastici sulle schede.",
            "Puts dates of birth, birthdays and name days onto the cards.",
        ),
    ),
    "l2_episodes": (
        ("Episodi", "Episodes"),
        (
            "Raggruppa i fatti per documento, cioè per riunione, thread, call o nota.",
            "Groups the facts by document, i.e. by meeting, thread, call or note.",
        ),
    ),
    "l2_calendar_episodes": (
        ("Riunioni dal calendario", "Meetings from the calendar"),
        (
            "Ogni evento del calendario diventa un episodio con i partecipanti.",
            "Each calendar event becomes an episode with the participants.",
        ),
    ),
    "l2_plaud_incontri": (
        ("Incontri dalle registrazioni Plaud", "Meetings from Plaud recordings"),
        (
            "Segna sulla scheda di chi parla in una registrazione Plaud che vi siete incontrati.",
            "Marks on the card of whoever speaks in a Plaud recording that you met.",
        ),
    ),
    "l2_riunioni_incontri": (
        ("Incontri dalle call", "Meetings from calls"),
        (
            "Fa lo stesso con le call di Tactiq, Attio e Gemini, senza contare due volte quelle già registrate.",
            "Does the same with Tactiq, Attio and Gemini calls, without counting twice those already recorded.",
        ),
    ),
    "l2_email_participants": (
        ("Destinatari delle email", "Email recipients"),
        (
            "Aggiunge agli episodi email chi ha ricevuto il messaggio.",
            "Adds to the email episodes whoever received the message.",
        ),
    ),
    "l2_knows": (
        ("Chi ha avuto accesso", "Who had access"),
        (
            "Per ogni persona, gli episodi a cui era presente o che ha ricevuto.",
            "For each person, the episodes they were present at or received.",
        ),
    ),
    "l3_subject_index": (
        ("Indice dei temi", "Topic index"),
        ("Per ogni tema, chi ne ha avuto accesso.", "For each topic, who had access to it."),
    ),
    "l2_attachment_discovery": (
        ("Allegati delle persone principali", "Attachments of the main people"),
        (
            "Trova i file scambiati con le persone principali, in tutte le fonti.",
            "Finds the files exchanged with the main people, across all sources.",
        ),
    ),
    "l2_person_deep_context": (
        ("Profili completi", "Complete profiles"),
        (
            "Per le persone principali mette insieme tutto quello che si sa.",
            "For the main people, pulls together everything that is known.",
        ),
    ),
    "rq_00_weights": (
        ("Peso delle interazioni", "Weight of interactions"),
        (
            "Dà un peso a ogni interazione secondo il tipo.",
            "Gives each interaction a weight by type.",
        ),
    ),
    "rq_01_decay": (
        ("Stato dei rapporti nel tempo", "State of relationships over time"),
        (
            "Dice se un rapporto è attivo, si raffredda, dorme o è finito.",
            "Says whether a relationship is active, cooling, dormant or over.",
        ),
    ),
    "rq_02b_signals": (
        ("Segnali dei rapporti", "Relationship signals"),
        (
            "Raccoglie i segnali di ogni rapporto, una riga per persona.",
            "Gathers the signals of each relationship, one row per person.",
        ),
    ),
    "rq_03_types": (
        ("Tipo di rapporto", "Relationship type"),
        (
            "Dice che rapporto è, per esempio collega, ex dipendente o investitore, con regole fisse e senza mai "
            "chiamare il modello. Chi le regole non riconoscono resta sconosciuto.",
            "Says what kind of relationship it is, for example colleague, former employee or investor, with fixed rules "
            "and never calling the model. Those the rules don't recognize stay unknown.",
        ),
    ),
    "rq_02_scoring": (
        ("Voto dei rapporti", "Relationship score"),
        (
            "Un voto da 1 a 10 per ogni rapporto, con la tendenza e la cerchia.",
            "A score from 1 to 10 for each relationship, with the trend and the circle.",
        ),
    ),
    "rqv4_bridge": (
        ("Un codice per persona", "One code per person"),
        (
            "Riconduce a un codice solo i quattro modi in cui una persona è registrata.",
            "Reduces to a single code the four ways a person is recorded.",
        ),
    ),
    "rqv4_backfill": (
        ("Registro degli eventi", "Event log"),
        (
            "Aggiunge al registro degli eventi le interazioni nuove.",
            "Adds the new interactions to the event log.",
        ),
    ),
    "rqv4_content_quality": (
        ("Profondità delle conversazioni", "Depth of conversations"),
        (
            "Misura quanto sono personali o strategiche le conversazioni con ogni persona.",
            "Measures how personal or strategic the conversations with each person are.",
        ),
    ),
    "rqv4_snapshot": (
        ("Fotografia dei voti", "Snapshot of the scores"),
        (
            "Ricalcola i voti scaduti e salva la fotografia del giorno.",
            "Recomputes the expired scores and saves the day's snapshot.",
        ),
    ),
    "l3_shadow": (
        ("Persone citate", "People mentioned"),
        (
            "Trova chi viene nominato nelle conversazioni ma non è in rubrica.",
            "Finds who is named in conversations but is not in the address book.",
        ),
    ),
    "l3_graph": (
        ("Grafo delle relazioni", "Relationship graph"),
        (
            "La mappa di chi è collegato a chi, con i gruppi e le strade per una presentazione.",
            "The map of who is connected to whom, with the groups and the paths to an introduction.",
        ),
    ),
    "l3_index": (
        ("Indice di ricerca", "Search index"),
        (
            "Prepara la ricerca per significato su posta, call, chat e documenti. Gira sul Mac.",
            "Prepares the semantic search over email, calls, chats and documents. Runs on the Mac.",
        ),
    ),
    "l3_fact_index": (
        ("Indice dei fatti", "Fact index"),
        (
            "Permette domande come «chi lavora sull'AI» sui fatti estratti.",
            "Allows questions like “who works on AI” over the extracted facts.",
        ),
    ),
    "l3_decay": (
        ("Rapporti che si raffreddano", "Relationships that are cooling"),
        (
            "Prepara gli avvisi sui rapporti che si raffreddano più del solito.",
            "Prepares the alerts about relationships cooling more than usual.",
        ),
    ),
    "freshness": (
        ("Freschezza dei dati", "Data freshness"),
        (
            "Il rapporto su quanto sono vecchi i dati di ogni fonte.",
            "The report on how old each source's data is.",
        ),
    ),
    "pipeline_status": (
        ("Stato della pipeline", "Pipeline status"),
        (
            "Fotografa lo stato della pipeline in un file. Nella catena non scrive su Google Sheets.",
            "Snapshots the pipeline status to a file. In the chain it does not write to Google Sheets.",
        ),
    ),
    "l3_calendario_ricorrenze": (
        ("Calendari dei compleanni", "Birthday calendars"),
        (
            "Aggiorna i tuoi due calendari Google, solo con le persone che hai scelto.",
            "Updates your two Google calendars, only with the people you have chosen.",
        ),
    ),

    "audio_prepara": (
        ("Giro delle registrazioni Plaud", "Plaud recordings round"),
        (
            "Rifà il quadro di chi parla nelle registrazioni Plaud e prepara il lotto nuovo da leggere, con le voci.",
            "Rebuilds the board of who speaks in the Plaud recordings and prepares the new batch to read, with the "
            "voices.",
        ),
    ),
    "audio_indice": (
        ("Indice delle registrazioni", "Recordings index"),
        (
            "Raccoglie le registrazioni di tutti gli strumenti e sceglie per ognuna il testo da leggere.",
            "Gathers the recordings from every tool and picks for each one the text to read.",
        ),
    ),
    "plaud_letture": (
        ("Letture di Plaud", "Plaud readings"),
        (
            "Legge le registrazioni del lotto aperto e dice chi parla in ogni voce, una registrazione alla volta, sugli "
            "abbonamenti.",
            "Reads the recordings of the open batch and says who speaks in each voice, one recording at a time, "
            "using your subscriptions.",
        ),
    ),
    "l3_temi_riunioni": (
        ("Temi delle riunioni", "Meeting topics"),
        (
            "Il modello divide ogni riunione nei suoi temi, coi minuti in cui se ne parla.",
            "The model splits every meeting into its topics, with the minutes where each one is discussed.",
        ),
    ),
    "audio_chiudi": (
        ("Chiusura del giro Plaud", "Closing the Plaud round"),
        (
            "Quando il lotto ha tutte le letture le unisce, rifà il quadro e scrive su Plaud i nomi certi.",
            "When the batch has all its readings it merges them, rebuilds the board and writes the certain names on "
            "Plaud.",
        ),
    ),
    "audio_indice_fine": (
        ("Giro finale dell'indice delle registrazioni", "Final pass of the recordings index"),
        (
            "Rifà l'indice delle registrazioni con gli episodi nuovi di questo run e aggiorna la ricerca nei trascritti.",
            "Rebuilds the recordings index with this run's new episodes and updates the search in the transcripts.",
        ),
    ),


    "l2_temi_legami": (
        ("Temi su episodi e fatti", "Topics on episodes and facts"),
        (
            "Mette i temi delle riunioni sugli episodi e lega ogni fatto al tema in cui è stato detto.",
            "Puts the meeting topics on the episodes and links each fact to the topic it was said in.",
        ),
    ),
    "l2_people_universe": (
        ("Tutte le persone nominate", "All the people named"),
        (
            "Mette insieme le persone nominate in tutte le fonti, anche quelle senza un indirizzo.",
            "Gathers the people named in every source, also those without an address.",
        ),
    ),
    "l2_incroci_calendario": (
        ("Registrazioni e appuntamenti", "Recordings and appointments"),
        (
            "Per ogni registrazione Plaud trova l'appuntamento del calendario in cui è stata fatta.",
            "For each Plaud recording it finds the calendar appointment it was made in.",
        ),
    ),
}
STADI: dict[str, tuple[str, str]] = scegli(_STADI)


_FONTI: Coppie = {
    "email": (
        ("Email", "Email"),
        ("La tua posta e le caselle di lavoro", "Your mail and the work mailboxes"),
    ),
    "calendar": (
        ("Calendario", "Calendar"),
        ("Gli appuntamenti, passati e futuri", "Appointments, past and future"),
    ),
    "slack": (("Slack", "Slack"), ("Canali e messaggi diretti", "Channels and direct messages")),
    "whatsapp": (
        ("WhatsApp", "WhatsApp"),
        ("Le chat, dall'export del tuo iPhone", "The chats, from your iPhone export"),
    ),
    "attio": (
        ("Attio", "Attio"),
        (
            "Il CRM, con aziende, deal, note e registrazioni",
            "The CRM, with companies, deals, notes and recordings",
        ),
    ),
    "gdrive": (
        ("Google Drive", "Google Drive"),
        ("I documenti su Drive", "The documents on Drive"),
    ),
    "plaud": (
        ("Plaud", "Plaud"),
        ("Le registrazioni del registratore", "The recordings from the recorder"),
    ),
    "tactiq": (("Tactiq", "Tactiq"), ("Le trascrizioni delle call", "The call transcripts")),
    "notion": (("Notion", "Notion"), ("Le pagine, in sola lettura", "The pages, read-only")),
    "whoop": (("Whoop", "Whoop"), ("Sonno, recupero e sforzo", "Sleep, recovery and strain")),
    "voicememos": (
        ("Memo vocali", "Voice memos"),
        ("I memo vocali del tuo iPhone", "The voice memos from your iPhone"),
    ),
    "linkedin": (
        ("LinkedIn", "LinkedIn"),
        ("Profili e conversazioni", "Profiles and conversations"),
    ),
    "clickup": (
        ("ClickUp", "ClickUp"),
        (
            "I task, chi fa cosa, entro quando, cosa è chiuso",
            "The tasks, who does what, by when, what is closed",
        ),
    ),
    "lemlist": (
        ("lemlist", "lemlist"),
        (
            "Le campagne di outreach, chi è stato invitato e da quale profilo, chi ha accettato o risposto",
            "The outreach campaigns, who was invited and from which profile, who accepted or replied",
        ),
    ),
    "personio": (("Personio", "Personio"), ("L'anagrafica del personale", "The staff directory")),
    "docusign": (("DocuSign", "DocuSign"), ("I contratti firmati", "The signed contracts")),
    "github": (
        ("GitHub", "GitHub"),
        (
            "Le repo, con elenco, cartelle principali e README",
            "The repos, with the list, main folders and README",
        ),
    ),
    "cloudflare": (
        ("Cloudflare", "Cloudflare"),
        (
            "Le zone DNS, i record e chi è il registrar",
            "The DNS zones, the records and who the registrar is",
        ),
    ),
    "spaceship": (
        ("Spaceship", "Spaceship"),
        (
            "I domini, con scadenze, nameserver e record",
            "The domains, with expiry dates, nameservers and records",
        ),
    ),
    "gsc": (
        ("Search Console", "Search Console"),
        (
            "Chi arriva sui siti, e cercando cosa",
            "Who arrives on the sites, and searching for what",
        ),
    ),
    "analytics": (
        ("Google Analytics", "Google Analytics"),
        ("Cosa fa chi arriva sui siti", "What those who arrive on the sites do"),
    ),
    "vercel": (
        ("Vercel", "Vercel"),
        (
            "I siti pubblicati, i domini collegati e i team",
            "The published sites, the connected domains and the teams",
        ),
    ),
    "chatgpt": (
        ("ChatGPT", "ChatGPT"),
        ("Le conversazioni con ChatGPT", "The conversations with ChatGPT"),
    ),
    "manus": (("Manus", "Manus"), ("Le analisi fatte con Manus", "The analyses done with Manus")),
    "telegram": (
        ("Telegram", "Telegram"),
        ("Il tuo Telegram e i tuoi gruppi", "Your Telegram and your groups"),
    ),
    "imessage": (
        ("iMessage", "iMessage"),
        ("iMessage e SMS sul Mac", "iMessage and SMS on the Mac"),
    ),
    "apple_notes": (("Note di Apple", "Apple Notes"), ("Le Note di Apple", "Your Apple Notes")),
    "registrar_altri": (
        ("Altri registrar", "Other registrars"),
        ("I domini che non stanno su Spaceship", "The domains not on Spaceship"),
    ),
    "finanza": (
        ("Conti e carte", "Accounts and cards"),
        ("I tuoi conti in banca e le tue carte", "Your bank accounts and your cards"),
    ),
    "crm_hr_esterni": (
        ("CRM e HR esterni", "External CRM and HR"),
        (
            "Il CRM e gli strumenti di selezione e HR che usi",
            "The CRM and the hiring and HR tools you use",
        ),
    ),
    "rubrica_iphone": (
        ("Rubrica dell'iPhone", "iPhone contacts"),
        ("La rubrica del tuo iPhone", "Your iPhone address book"),
    ),

    "task_manager": (
        ("Task manager aziendale", "Company task manager"),
        (
            "Le task del team, chi fa cosa e quelle assegnate a te",
            "The team's tasks, who does what and the ones assigned to you",
        ),
    ),
    #: SBK's own fonti entries, English only: the Italian is still to be written
    "microsoft365": (
        ("Microsoft 365", "Microsoft 365"),
        ("Your Outlook mail, calendar and contacts", "Your Outlook mail, calendar and contacts"),
    ),
    "imap-caldav": (
        ("IMAP and CalDAV", "IMAP and CalDAV"),
        ("Any mailbox and calendar you reach with an app password", "Any mailbox and calendar you reach with an app password"),
    ),
    "zoom": (
        ("Zoom", "Zoom"),
        ("Your meetings, who was there and the transcripts", "Your meetings, who was there and the transcripts"),
    ),
    "databases": (
        ("Your databases", "Your databases"),
        ("People and events from a database of your own", "People and events from a database of your own"),
    ),
    "teams": (
        ("Microsoft Teams", "Microsoft Teams"),
        ("Your 1:1 and group chats at work", "Your 1:1 and group chats at work"),
    ),
    "contacts": (
        ("Contacts", "Contacts"),
        ("Your address book, from an export or Google Contacts", "Your address book, from an export or Google Contacts"),
    ),
    "hubspot": (
        ("HubSpot", "HubSpot"),
        ("Your CRM contacts, companies, deals, notes and tasks", "Your CRM contacts, companies, deals, notes and tasks"),
    ),
    "pipedrive": (
        ("Pipedrive", "Pipedrive"),
        ("Your CRM persons, deals, activities and notes", "Your CRM persons, deals, activities and notes"),
    ),
    "atlassian": (
        ("Jira and Confluence", "Jira and Confluence"),
        ("Your issues and the pages you wrote", "Your issues and the pages you wrote"),
    ),
    "linear": (
        ("Linear", "Linear"),
        ("Your issues, with status, due dates and comments", "Your issues, with status, due dates and comments"),
    ),
    "fireflies": (
        ("Fireflies", "Fireflies"),
        ("Your meetings, transcripts and action items", "Your meetings, transcripts and action items"),
    ),
    "fathom": (
        ("Fathom", "Fathom"),
        ("Your meetings, summaries and action items", "Your meetings, summaries and action items"),
    ),
    "granola": (
        ("Granola", "Granola"),
        ("Your meeting notes and who was there", "Your meeting notes and who was there"),
    ),
    "ai-history": (
        ("AI history", "AI history"),
        ("What you typed to your AI assistants, to learn how you work", "What you typed to your AI assistants, to learn how you work"),
    ),
}
FONTI: dict[str, tuple[str, str]] = scegli(_FONTI)





_DA_COLLEGARE_SERVE: Coppie = {
    "task_manager": (
        "Per collegarlo crea un token nella pagina Claude Code del task manager e salvalo nel Portachiavi "
        f"del Mac col comando che ti dà un agente{_SU_TERMINALE}, che lo chiede senza mostrarlo.",
        "To connect it, create a token on the task manager's Claude Code page and save it in the "
        f"Mac's Keychain with the command an agent{_IN_TERMINALE} gives you, which asks for it without showing it.",
    ),
}
DA_COLLEGARE_SERVE: dict[str, str] = scegli(_DA_COLLEGARE_SERVE)
_DA_COLLEGARE_COME: Coppie = {
    "task_manager": (
        "Da solo nel full run, appena è collegato. Legge soltanto, non cambia niente sul task manager.",
        "On its own in the full run, once it's connected. It only reads and changes nothing on the "
        "task manager.",
    ),
}
DA_COLLEGARE_COME: dict[str, str] = scegli(_DA_COLLEGARE_COME)


_DA_COLLEGARE_COME_ALTRE: Coppie = {"valore": ("", "It isn't connected yet, so it doesn't update.")}
DA_COLLEGARE_COME_ALTRE = scegli(_DA_COLLEGARE_COME_ALTRE)["valore"]


_COME_A_MANO: Coppie = {
    "whatsapp": (
        "Esporti le chat dall'iPhone, a blocchi, e l'import le porta dentro.",
        "You export the chats from the iPhone, in blocks, and the import brings them in.",
    ),
    "voicememos": (
        "Arrivano dall'app Memo Vocali quando una sessione aggiorna la zona Audio. Non serve copiarli a mano.",
        "They come from the Voice Memos app when a session updates the Audio zone. No need to copy them "
        "by hand.",
    ),
    "linkedin": (
        "Scarichi l'export da LinkedIn. Lo scarico automatico non si usa.",
        "You download the export from LinkedIn. Automatic download is not used.",
    ),
    #: SBK's own come_a_mano entries, English only: the Italian is still to be written
    "ai-history": (
        "You ask for it: SBK reads your Claude Code logs and the AI chat exports you give it.",
        "You ask for it: SBK reads your Claude Code logs and the AI chat exports you give it.",
    ),
    "databases": (
        "You ask for it: SBK runs the read-only queries you declared on your own database.",
        "You ask for it: SBK runs the read-only queries you declared on your own database.",
    ),
    "telegram": (
        "You export your data from Telegram Desktop and the import brings it in.",
        "You export your data from Telegram Desktop and the import brings it in.",
    ),
}
COME_A_MANO: dict[str, str] = scegli(_COME_A_MANO)


_PASSI_A_MANO: Coppie = {


    "whatsapp": (
        "Una chat alla volta, dall'iPhone con Esporta chat, poi AirDrop al Mac e chiedi a Claude di "
        "importarla. Così entra quella chat. L'aggiornamento completo porta tutte le chat insieme e non ha ancora uno "
        "strumento scelto, la scelta è tua.",
        "One chat at a time, from the iPhone with Export chat, then AirDrop to the Mac and ask Claude "
        "to import it. That brings that chat in. The full update brings all the chats together and does not have a "
        "tool chosen yet, the choice is yours.",
    ),
    "voicememos": (
        "Chiedi a Claude di aggiornare la zona Audio. I memo nuovi arrivano dall'app Memo Vocali, senza "
        "copiarli a mano.",
        "Ask Claude to update the Audio zone. New memos come from the Voice Memos app, with no copying "
        "by hand.",
    ),
    "linkedin": (
        "Su linkedin.com chiedi una copia dei tuoi dati, dalle impostazioni sulla privacy. Arriva una mail, "
        "di solito entro 24 ore. Scarica lo zip e chiedi a Claude di importarlo.",
        "On linkedin.com ask for a copy of your data, from the privacy settings. An email arrives, "
        "usually within 24 hours. Download the zip and ask Claude to import it.",
    ),
    #: SBK's own passi_a_mano entries, English only: the Italian is still to be written
    "ai-history": (
        "Ask Claude to read your Claude Code logs. If you used other AI chats, download their exports and ask Claude to import them. Then look at what would be sent to the model, and only if you agree let it write the files on how you work.",
        "Ask Claude to read your Claude Code logs. If you used other AI chats, download their exports and ask Claude to import them. Then look at what would be sent to the model, and only if you agree let it write the files on how you work.",
    ),
    "databases": (
        "Ask Claude to read your databases again. It runs the queries you declared in your SBK settings, read-only, then maps the rows to people and events.",
        "Ask Claude to read your databases again. It runs the queries you declared in your SBK settings, read-only, then maps the rows to people and events.",
    ),
    "telegram": (
        "In Telegram Desktop open Settings, Advanced, Export Telegram data. Tick Personal chats and Private groups, untick Only my messages, choose Machine-readable JSON and export. Then ask Claude to import the folder.",
        "In Telegram Desktop open Settings, Advanced, Export Telegram data. Tick Personal chats and Private groups, untick Only my messages, choose Machine-readable JSON and export. Then ask Claude to import the folder.",
    ),
}
PASSI_A_MANO: dict[str, str] = scegli(_PASSI_A_MANO)



_A_PARTE: Coppie = {
    "whatsapp": (
        "A parte per ora, si collegherà con WhatsApp Business.",
        "Kept aside for now, it will be connected with WhatsApp Business.",
    ),
}
A_PARTE: dict[str, str] = scegli(_A_PARTE)


_TOCCA_A_TE: Coppie = {
    "whatsapp": (
        "Tocca a te, serve un aggiornamento completo.",
        "Your turn, a full update is needed.",
    ),
    "voicememos": (
        "Tocca a te, chiedi a Claude di aggiornare la zona Audio.",
        "Your turn, ask Claude to update the Audio zone.",
    ),
    "linkedin": (
        "Tocca a te, scarica l'export da LinkedIn.",
        "Your turn, download the export from LinkedIn.",
    ),
    #: SBK's own tocca_a_te entries, English only: the Italian is still to be written
    "ai-history": (
        "Your turn, ask Claude to read your AI history again.",
        "Your turn, ask Claude to read your AI history again.",
    ),
    "databases": (
        "Your turn, ask Claude to read your databases again.",
        "Your turn, ask Claude to read your databases again.",
    ),
    "telegram": (
        "Your turn, export your data again from Telegram Desktop.",
        "Your turn, export your data again from Telegram Desktop.",
    ),
}
TOCCA_A_TE: dict[str, str] = scegli(_TOCCA_A_TE)


_PASSI_GIRO: Coppie = {
    "email-allegati": ("Allegati della posta", "Mail attachments"),
    "docusign-pdf": ("DocuSign, i PDF dei contratti", "DocuSign, the contract PDFs"),
    "slack-index": ("Slack, elenco canali", "Slack, channel list"),
    "slack-canali": ("Slack, canali", "Slack, channels"),
    "slack-dm": ("Slack, messaggi diretti", "Slack, direct messages"),
    "backup-kb": ("Copia di sicurezza del cervello", "Backup of the brain"),
    "ingest": ("Rileggi e aggiorna", "Re-read and update"),
    "tutto": ("Rilettura con gli stadi coi modelli", "Re-read with the model steps"),
    #: SBK's own passi_giro entries, English only: the Italian is still to be written
    "contacts-google": (
        "Contacts, Google",
        "Contacts, Google",
    ),
}
PASSI_GIRO: dict[str, str] = scegli(_PASSI_GIRO)

_NATURE: Coppie = {
    "continua": ("arriva di continuo", "arrives continuously"),
    "periodica": ("arriva a ondate", "arrives in waves"),
    "a_richiesta": ("si prende quando serve", "fetched when needed"),
    "chiusa": ("chiusa", "closed"),
    "da_costruire": ("da collegare", "to be connected"),
}
NATURE: dict[str, str] = scegli(_NATURE)


_GRUPPI_FONTI: Coppie = {
    "valore": (
        {
            "id": "a_mano",
            "nome": ("Si aggiornano a mano", "Updated by hand"),
            "nota": ("tocca a te", "your turn"),
            "chiuso": False,
        },
        {
            "id": "da_sole",
            "nome": ("Si scaricano da sole", "Download on their own"),
            "nota": ("nel full run", "in the full run"),
            "chiuso": False,
        },
        {
            "id": "inventari",
            "nome": ("Inventari", "Inventories"),
            "nota": ("nel full run", "in the full run"),
            "chiuso": False,
        },
        {
            "id": "da_collegare",
            "nome": ("Da collegare", "To connect"),
            "nota": ("ancora da costruire", "still to be built"),
            "chiuso": True,
        },
        {
            "id": "chiuse",
            "nome": ("Chiuse", "Closed"),
            "nota": ("non arriva più niente", "nothing arrives anymore"),
            "chiuso": True,
        },
    )
}
GRUPPI_FONTI: tuple[dict, ...] = scegli(_GRUPPI_FONTI)["valore"]



_FASI: Coppie = {
    "valore": (
        {
            "id": "scarico",
            "nome": ("Scarico", "Download"),
            "etichetta": "L0",
            "primo": "l0_download",
            "descrizione": (
                "I dati nuovi arrivano sul Mac, fonte per fonte.",
                "The new data arrives on the Mac, source by source.",
            ),
        },
        {
            "id": "lettura",
            "nome": ("Lettura", "Reading"),
            "etichetta": "L1",
            "primo": "l1_personio",
            "descrizione": (
                "Ogni fonte scaricata diventa una tabella che la pipeline sa leggere.",
                "Each downloaded source becomes a table the pipeline can read.",
            ),
        },
        {
            "id": "unione",
            "nome": ("Unione", "Merge"),
            "etichetta": "L2",
            "primo": "l2_merge",
            "descrizione": (
                "Le persone si riconoscono da una fonte all'altra.",
                "People are recognized from one source to another.",
            ),
        },
        {
            "id": "estrazione",
            "nome": ("Estrazione dai testi", "Extraction from texts"),
            "etichetta": "L3",

            "primo": "plaud_letture",
            "descrizione": (
                "Il modello legge i testi e tira fuori decisioni, relazioni e fatti. Gira sugli abbonamenti, "
                "parte solo se lo decidi tu."
                if _SUGLI_ABBONAMENTI
                else "The model reads the texts and pulls out decisions, relationships and facts. It costs, it starts only if you decide so.",
                "The model reads the texts and pulls out decisions, relationships and facts. It uses your "
                "subscriptions and starts only if you decide so."
                if _SUGLI_ABBONAMENTI
                else "The model reads the texts and pulls out decisions, relationships and facts. It costs, it starts only "
                "if you decide so.",
            ),
        },
        {
            "id": "conoscenza",
            "nome": ("Conoscenza", "Knowledge"),
            "etichetta": "L2 · L3",




            "primo": "audio_chiudi",
            "descrizione": (
                "I fatti nuovi entrano nel cervello, con episodi e profili.",
                "The new facts enter the brain, with episodes and profiles.",
            ),
        },
        {
            "id": "relazioni",
            "nome": ("Relazioni", "Relationships"),

            "etichetta": "",
            "primo": "rq_00_weights",
            "descrizione": (
                "Quanto è forte ogni rapporto e come sta andando.",
                "How strong each relationship is and how it's going.",
            ),
        },
        {
            "id": "grafo",
            "nome": ("Grafo e indici", "Graph and indexes"),
            "etichetta": "L3",
            "primo": "l3_shadow",
            "descrizione": (
                "Il grafo, la ricerca, i controlli finali e i calendari dei compleanni.",
                "The graph, the search, the final checks and the birthday calendars.",
            ),
        },
    )
}
FASI: tuple[dict, ...] = scegli(_FASI)["valore"]


_RUN: Coppie = {
    "full": {
        "nome": "Full run free",
        "frase": (
            "Scarica tutte le fonti e poi rilegge e aggiorna, senza i modelli.",
            "Downloads all the sources and then re-reads and updates, without the models.",
        ),
    },
    "full_completa": {
        "nome": ("Full run completa", "Complete full run"),
        "frase": (
            "Come il free, e in più gli stadi coi modelli che scegli, sugli abbonamenti."
            if _SUGLI_ABBONAMENTI
            else "Come il free, e in più gli stadi a pagamento che scegli, con la spesa prevista.",
            "Like the free one, plus the model steps you choose, using your subscriptions."
            if _SUGLI_ABBONAMENTI
            else "Like the free one, plus the paid steps you choose, with the expected cost.",
        ),
    },
    "l0": {
        "nome": ("Scarica tutte le fonti", "Download all sources"),
        "frase": (
            "Solo lo scarico delle fonti del giro, a corsie come nel full run, senza rileggerle.",
            "Only the source download for the round, in lanes as in the full run, without re-reading them.",
        ),
    },
    "ingest": {
        "nome": ("Rileggi e aggiorna", "Re-read and update"),
        "frase": (
            "Rilegge le fonti già scaricate e le porta fino al cervello, senza i modelli.",
            "Re-reads the sources already downloaded and carries them up to the brain, without the models.",
        ),
    },
    "propaga": {
        "nome": ("Propaga", "Propagate"),
        "frase": (
            "Rifà gli step dopo la lettura. Da solo non porta fatti nuovi.",
            "Redoes the steps after reading. On its own it brings no new facts.",
        ),
    },
    "ricostruisci": {
        "nome": ("Ricostruisci", "Rebuild"),
        "frase": (
            "Come Propaga, ma rifà tutto dall'unione in poi.",
            "Like Propagate, but redoes everything from the merge onward.",
        ),
    },
    "tutto": {
        "nome": ("Tutta la catena coi modelli", "The whole chain with the models"),
        "frase": (
            "Rilegge e fa anche gli stadi coi modelli, sugli abbonamenti. Non scarica le fonti."
            if _SUGLI_ABBONAMENTI
            else "Rilegge e fa anche i tre stadi a pagamento. Non scarica le fonti.",
            "Re-reads and also does the model steps, using your subscriptions. Does not download the sources."
            if _SUGLI_ABBONAMENTI
            else "Re-reads and also does the three paid steps. Does not download the sources.",
        ),
    },
}
RUN: dict[str, dict] = scegli(_RUN)







_VOCABOLARIO: Coppie = {
    "run": {
        "in_corso": {
            "parola": ("in corso", "in progress"),
            "salute": "in_corso",
            "aiuto": ("Sta girando adesso.", "It's running right now."),
        },
        "ok": {
            "titolo": ("finito", "finished"),
            "parola": ("finito", "finished"),
            "salute": "ok",
            "aiuto": ("Ha chiuso tutti i suoi step.", "It closed all of its steps."),
        },
        "incompleto": {
            "titolo": ("finito, incompleto", "finished, incomplete"),
            "parola": ("incompleto", "incomplete"),
            "salute": "attenzione",
            "aiuto": (
                "È arrivato in fondo, ma almeno uno step non ha chiuso.",
                "It reached the end, but at least one step did not close.",
            ),
        },
        "fallito": {
            "titolo": ("non riuscito", "failed"),
            "parola": ("non riuscito", "failed"),
            "salute": "errore",
            "aiuto": (
                "Si è fermato per un errore, gli step dopo non sono partiti.",
                "It stopped on an error, the later steps did not start.",
            ),
        },


        "fermato": {
            "titolo": ("fermato", "stopped"),
            "parola": ("fermato", "stopped"),
            "salute": "neutra",
            "simbolo": "fermato",
            "aiuto": ("Fermato prima della fine.", "Stopped before the end."),
        },
        "interrotto": {
            "titolo": ("interrotto", "interrupted"),
            "parola": ("interrotto", "interrupted"),
            "salute": "attenzione",
            "aiuto": (
                "Si è interrotto senza dire com'è finito, per esempio con un riavvio del Mac. Va rifatto.",
                "It was interrupted without saying how it ended, for example by a Mac restart. It needs to be redone.",
            ),
        },
        "non_partito": {
            "titolo": ("non è partito", "did not start"),
            "parola": ("non partito", "did not start"),
            "salute": "neutra",
            "simbolo": "fermato",
            "aiuto": (
                "Non è partito, girava già un altro run.",
                "It did not start, another run was already running.",
            ),
        },
        "sconosciuto": {
            "titolo": ("finito senza dire come", "finished without saying how"),
            "parola": ("esito sconosciuto", "unknown outcome"),
            "salute": "neutra",
            "simbolo": "non_misurata",
            "aiuto": ("Il registro non dice com'è finito.", "The log does not say how it ended."),
        },
    },
    "passo": {
        "fatto": {
            "parola": ("fatto", "done"),
            "salute": "ok",
            "aiuto": ("Il passo ha chiuso bene.", "The step closed fine."),
        },
        "in_corso": {
            "parola": ("in corso", "in progress"),
            "salute": "in_corso",
            "aiuto": ("Sta girando adesso.", "It's running right now."),
        },
        "ritento": {
            "parola": ("riprova", "retry"),
            "salute": "attenzione",
            "aiuto": (
                "Non ha chiuso, e riprova da solo. I tentativi sono tre.",
                "It did not close, and it retries on its own. There are three attempts.",
            ),
        },
        "fallito": {
            "parola": ("non riuscito", "failed"),
            "salute": "errore",
            "aiuto": (
                "Non ha chiuso nemmeno all'ultimo tentativo. Il run va avanti con gli altri.",
                "It did not close even on the last attempt. The run continues with the others.",
            ),
        },
        "saltato": {
            "parola": ("fuori da questo run", "out of this run"),
            "salute": "neutra",
            "simbolo": "saltato",
            "aiuto": (
                "In questo run non è girato, perché non era cambiato niente o perché non ne fa parte.",
                "It did not run in this run, because nothing had changed or because it is not part of it.",
            ),
        },
        "interrotto": {
            "parola": ("interrotto", "interrupted"),
            "salute": "attenzione",
            "aiuto": (
                "Si è fermato a metà, va rifatto.",
                "It stopped halfway, it needs to be redone.",
            ),
        },
        "da_fare": {
            "parola": ("da fare", "to do"),
            "salute": "neutra",
            "simbolo": "mai",
            "aiuto": ("Deve ancora partire.", "It still has to start."),
        },

        "riprende": {
            "parola": ("riprende al giro dopo", "resumes next run"),
            "salute": "attenzione",
            "simbolo": "fermato",

            "aiuto": (
                "Non ha chiuso in questo run, il perché è accanto. Quello che c'era resta e il giro dopo riprende "
                "da lì.",
                "It didn't close in this run, the reason is next to it. What was there stays and the next "
                "run resumes from there.",
            ),
        },
    },
    "regola": {
        "sì": {
            "parola": ("rispettata", "respected"),
            "salute": "ok",
            "simbolo": "spunta",
            "aiuto": ("Il codice di oggi la rispetta.", "Today's code respects it."),
        },
        "in parte": {
            "parola": ("in parte", "partly"),
            "salute": "attenzione",
            "simbolo": "in_parte",
            "aiuto": (
                "Il codice la rispetta solo in parte, la prova dice cosa manca.",
                "The code respects it only partly, the evidence says what's missing.",
            ),
        },
        "no": {
            "parola": ("non rispettata", "not respected"),
            "salute": "errore",
            "simbolo": "no",
            "aiuto": (
                "Il codice di oggi non la rispetta, la prova dice perché.",
                "Today's code does not respect it, the evidence says why.",
            ),
        },
        "": {
            "parola": ("non verificata", "not verified"),
            "salute": "neutra",
            "simbolo": "non_misurata",
            "aiuto": (
                "Nessuno l'ha verificata sul codice di oggi, oppure la sua prova cita codice che non c'è più.",
                "No one verified it against today's code, or its evidence cites code that no longer exists.",
            ),
        },
    },
    "chi": {
        "app": {"parola": ("Si sistema da qui", "Handled from here"), "salute": "in_corso"},
        "tu": {"parola": ("Tocca a te", "Your turn"), "salute": "attenzione"},
        "claude": {"parola": ("Lo sistema Claude", "Claude handles it"), "salute": "neutra"},
        "nessuno": {"parola": ("Non serve fare niente", "Nothing to do"), "salute": "neutra"},
        "": {"parola": ("Da guardare", "Needs a look"), "salute": "neutra"},
    },
}
VOCABOLARIO: dict[str, dict[str, dict[str, str]]] = scegli(_VOCABOLARIO)



_GUIDA: Coppie = {


    "titolo": (f"Come si legge {_SIGLA}", f"How to read {_SIGLA}"),
    "sottotitolo": (
        "Ogni cosa ha un colore, un simbolo e una parola. Il colore da solo non basta mai.",
        "Everything has a color, a symbol and a word. The color alone is never enough.",
    ),
    "legenda": [
        {
            "parola": ("Fatto", "Done"),
            "salute": "ok",
            "frase": (
                "Verde solo con la prova, uno scarico riuscito o uno step che ha letto i dati di adesso.",
                "Green only with proof, a successful download or a step that read the current data.",
            ),
        },
        {
            "parola": ("Non gira da…", "Hasn't run since…"),
            "salute": "neutra",
            "simbolo": "non_gira",
            "frase": (
                "Grigio, sono arrivati dati nuovi dopo il suo ultimo giro. Dice da quando non gira, e li porta "
                "dentro Rileggi e aggiorna.",
                "Gray, new data arrived after its last round. It says since when it hasn't run, and Re-read and "
                "update brings it in.",
            ),
        },
        {
            "parola": ("Da guardare", "Needs a look"),
            "salute": "attenzione",
            "frase": (
                "Arancio, fermo da più del suo ritmo, o dati nuovi che aspettano da più di un giorno.",
                "Orange, idle for longer than its rhythm, or new data waiting for more than a day.",
            ),
        },
        {
            "parola": ("Non riuscito", "Failed"),
            "salute": "errore",
            "frase": (
                "Rosso, l'ultimo tentativo non è andato. C'è sempre un modo per rifarlo.",
                "Red, the last attempt didn't go through. There's always a way to redo it.",
            ),
        },
        {
            "parola": ("In corso", "In progress"),
            "salute": "in_corso",
            "frase": ("Blu, sta girando adesso.", "Blue, it's running right now."),
        },
        {
            "parola": ("Decidi tu", "You decide"),
            "salute": "neutra",
            "simbolo": "a_pagamento",
            "frase": (
                "La lente, legge i testi col modello sugli abbonamenti e parte solo se lo scegli tu."
                if _SUGLI_ABBONAMENTI
                else "La carta, chiama il modello a consumo e parte solo se lo scegli tu.",
                "The magnifier, it reads the texts with the model using your subscriptions and starts only if you choose it."
                if _SUGLI_ABBONAMENTI
                else "The card, it calls the metered model and starts only if you choose it.",
            ),
        },
        {
            "parola": ("A mano", "By hand"),
            "salute": "neutra",
            "simbolo": "manuale",
            "frase": (
                "La mano, lo porti tu, oppure è fermo perché l'hai deciso tu.",
                "The hand, you bring it, or it's idle because you decided so.",
            ),
        },
    ],






    "sezioni": (
        (
            f"Overview dice che cosa ti chiede attenzione in tutta {_SIGLA} e come sta ogni parte. Attività tiene quello "
            "che hai da fare. Dati "
            "raccoglie il motore dei dati, e in cima scegli la vista. Fiducia dice se puoi fidarti dei dati e cosa sistemare. "
            "Fonti mostra da dove arrivano i dati e quanto sono freschi. Pipeline mostra tutti gli step, fase per fase, con "
            "l'ultima volta di ciascuno. Run segue quello che gira, con le corsie e il registro, anche i run lanciati da un "
            "terminale. Regole dice come scarica ogni fonte e cosa fa ogni step. "
            + (
                "Stadi coi modelli mostra il lavoro che aspetta "
                "gli stadi che chiamano il modello e la quota degli abbonamenti che hanno usato. "
                if _SUGLI_ABBONAMENTI
                else "Spesa e chiave API tiene la stima degli step a pagamento e dice se la tua ANTHROPIC_API_KEY è impostata. "
            )
            + "Audio ha le tue "
            "registrazioni, le call, le riunioni e i memo, con chi parla "
            "in ognuna, Inspiration le cose che salvi perché ti ispirano. Posta ha le regole delle tue caselle, chi resta in "
            "Principale e chi va in un'etichetta. Da firmare raccoglie i contratti che aspettano la tua firma. Pagine sono le "
            "pagine che ti ho preparato. "
            "Stato del Mac mostra la memoria, il disco e le regole del Mac. "
            "Avvisi, regolazioni e permessi stanno nelle Impostazioni."
        ),
        (
            f"Overview says what needs your attention across {_SIGLA} and how each part is doing. Tasks holds what "
            "you have to do. Data gathers the data engine, and at the top you choose the view. "
            "Trust says whether you "
            "can trust the data and what to fix. Sources shows where the data comes from and how fresh it is. Pipeline "
            "shows all the steps, phase by phase, with the last time of each. Run follows what's running, with the lanes "
            "and the log, including runs launched from a terminal. Rules says how each source is downloaded and what each "
            "step does. "
            + (
                "Model steps shows the work waiting for the steps that call the model and "
                "the subscription quota they used. "
                if _SUGLI_ABBONAMENTI
                else "Cost and API key holds the estimate of the paid steps and whether your ANTHROPIC_API_KEY is set. "
            )
            + "Audio has your "
            "recordings, calls, meetings and memos, with who speaks in each one, Inspiration the things you save because "
            "they inspire you. Mail has the rules for your mailboxes, who stays in the Primary inbox and who goes to a label. "
            "To sign collects the contracts waiting for your signature. Pages are the pages I prepared for you. "
            "Mac status shows the memory, the disk and the Mac's rules. Alerts, "
            "adjustments and permissions are in Settings."
        ),
    ),
    "run": (
        "Full run free scarica tutte le fonti, fa una copia del cervello e rilegge senza i modelli. Completa, in "
        "alto a destra, fa lo stesso e in più gli stadi coi modelli che scegli, sugli abbonamenti, con due conferme "
        "prima di partire. Lo scarico va a corsie, base, Slack, ClickUp e Drive insieme, se la memoria del Mac lo permette. Un run "
        "alla volta, e puoi chiudere la finestra, il run va avanti."
        if _SUGLI_ABBONAMENTI
        else "Full run free scarica tutte le fonti, fa una copia del cervello e rilegge senza spendere niente. Completa, in "
        "alto a destra, fa lo stesso e in più gli stadi a pagamento che scegli, con la spesa prevista e due conferme "
        "prima di spendere. Lo scarico va a corsie, base, Slack, ClickUp e Drive insieme, se la memoria del Mac lo permette. "
        "Un run alla volta, e puoi chiudere la finestra, il run va avanti.",
        "Full run free downloads all the sources, makes a copy of the brain and re-reads without the models. "
        "Complete, top right, does the same plus the model steps you choose, using your subscriptions, with two "
        "confirmations before starting. The download goes in lanes, base, Slack, ClickUp and Drive together, if the Mac's memory allows. "
        "One run at a time, and you can close the window, the run keeps going."
        if _SUGLI_ABBONAMENTI
        else "Full run free downloads all the sources, makes a copy of the brain and re-reads at no cost. Complete, top "
        "right, does the same plus the paid steps you choose, with the expected cost and two confirmations before "
        "spending. The download goes in lanes, base, Slack, ClickUp and Drive together, if the Mac's memory allows. "
        "One run at a time, and you can close the window, the run keeps going.",
    ),


    "nota": (
        "Passa il mouse su un simbolo, una parola colorata o un numero e ti dice cosa vuol dire. Cerca qualunque "
        "cosa con ⌘F, anche i comandi. ⌘T apre Attività, ⌘⇧P Pagine, ⌘0 Inspiration. Da ⌘1 a ⌘6 le viste di Dati, ⌘7 Stato "
        "del Mac, ⌘8 Posta, ⌘9 Da firmare.",
        "Hover over a symbol, a colored word or a number and it tells you what it means. Search for anything "
        "with ⌘F, commands too. ⌘T opens Tasks, ⌘⇧P Pages, ⌘0 Inspiration. From ⌘1 to ⌘6 the views of Data, ⌘7 Mac "
        "status, ⌘8 Mail, ⌘9 To sign.",
    ),
}
GUIDA: dict = scegli(_GUIDA)






_CAPSULA: Coppie = {
    "full_run": ("Ultimo full run {quando}", "Last full run {quando}"),
    "scarico": ("Ultimo scarico {quando}", "Last download {quando}"),
    "senza_rilettura": ("senza rilettura", "without re-read"),
    "incompleto": ("incompleto", "incomplete"),
    "non_finito": ("non finito", "not finished"),
    "interrotto": ("interrotto", "interrupted"),
    "fermato": ("fermato", "stopped"),
    "in_corso": ("in corso", "in progress"),
    "mai": ("Nessun full run ancora", "No full run yet"),
    "da_terminale": ("Da un terminale", "From a terminal"),



    "aiuto": (
        "Niente gira adesso. Grigio se l'ultimo full run, scarico e rilettura, è finito, o se dopo lo scarico non è "
        "partita la rilettura. Arancio se è incompleto o non finito. Clic per la sezione Run (⌘J).",
        "Nothing is running now. Gray if the last full run, download and re-read, finished, or if after the "
        "download the re-read did not start. Orange if it's incomplete or not finished. Click for the Run section (⌘J).",
    ),
    "aiuto_mai": (
        "Niente gira adesso, e un full run non c'è ancora stato. Clic per la sezione Run (⌘J).",
        "Nothing is running now, and there hasn't been a full run yet. Click for the Run section (⌘J).",
    ),
    "aiuto_run": (
        "Il run che gira adesso e il passo a cui è arrivato. La linea sotto è la parte di tempo già fatta. Clic "
        "per seguirlo nella sezione Run (⌘J).",
        "The run that's running now and the step it reached. The line below is the share of time already "
        "done. Click to follow it in the Run section (⌘J).",
    ),
    "aiuto_terminale": (
        "Un run partito da un terminale. Clic per seguirlo nella sezione Run (⌘J).",
        "A run started from a terminal. Click to follow it in the Run section (⌘J).",
    ),
}
CAPSULA: dict[str, str] = scegli(_CAPSULA)







_COMPLETA: Coppie = {
    "bottone": ("Completa", "Complete"),
    "aiuto_bottone": (
        "Full run completa, con gli stadi coi modelli sugli abbonamenti. Prima di partire ti chiedo "
        "due conferme."
        if _SUGLI_ABBONAMENTI
        else "Full run completa, a pagamento. Prima di partire ti chiedo due conferme.",
        "Complete full run, with the model steps using your subscriptions. Before starting I ask "
        "you for two confirmations."
        if _SUGLI_ABBONAMENTI
        else "Complete full run, paid. Before starting I ask you for two confirmations.",
    ),
    "aiuto_bottone_stima": (
        "Con tutti gli stadi l'ultimo conto è {cifra}.",
        "With all the steps the last count is {cifra}.",
    ),
    "titolo": ("Full run completa", "Complete full run"),
    "titolo_tutto": ("Tutta la catena coi modelli", "The whole chain with the models"),
    "sottotitolo": (
        "Conferma 1 di 2. Scegli quali stadi coi modelli far girare. Girano sugli abbonamenti e "
        "non si spende niente. Finché non confermi anche il passo 2 non parte niente."
        if _SUGLI_ABBONAMENTI
        else "Conferma 1 di 2. Scegli gli stadi a pagamento. Finché non confermi anche il passo 2 non parte niente e non si "
        "spende niente.",
        "Confirmation 1 of 2. Choose which model steps to run. They use your "
        "subscriptions and nothing is spent. Until you also confirm step 2 nothing starts."
        if _SUGLI_ABBONAMENTI
        else "Confirmation 1 of 2. Choose the paid steps. Until you also confirm step 2 nothing starts and nothing is "
        "spent.",
    ),
    "sottotitolo_tutto": (
        "Conferma 1 di 2. Rilegge le fonti già scaricate e fa gli stadi coi modelli che scegli, "
        "sugli abbonamenti, senza scaricare. Finché non confermi anche il passo 2 non parte niente."
        if _SUGLI_ABBONAMENTI
        else "Conferma 1 di 2. Rilegge le fonti già scaricate e fa gli stadi a pagamento che scegli, senza scaricare. "
        "Finché non confermi anche il passo 2 non parte niente e non si spende niente.",
        "Confirmation 1 of 2. Re-reads the sources already downloaded and runs the model steps "
        "you choose, using your subscriptions, without downloading. Until you also confirm step 2 nothing starts."
        if _SUGLI_ABBONAMENTI
        else "Confirmation 1 of 2. Re-reads the sources already downloaded and runs the paid steps you choose, without "
        "downloading. Until you also confirm step 2 nothing starts and nothing is spent.",
    ),
    "step_a_pagamento": ("Stadi coi modelli", "Model steps"),
    "scegli_tutti": ("Scegli tutti", "Choose all"),
    "togli_tutti": ("Togli tutti", "Clear all"),
    "totale": ("Da leggere, scelti", "To read, chosen"),
    "conteggio": ("{n} stadi su {m}", "{n} of {m} steps"),
    "nessuno_scelto": (
        "Scegli almeno uno stadio, oppure usa il Full run free.",
        "Choose at least one step, or use the Full run free.",
    ),
    "annulla": ("Annulla", "Cancel"),
    "avanti": ("Avanti", "Next"),
    "avanti_senza_stima": ("Avanti", "Next"),
    "ricalcola": ("Conta di nuovo i documenti", "Count the documents again"),
    "aiuto_ricalcola": (
        "Conta di nuovo i documenti da leggere con una prova a secco per stadio, senza chiamare il modello. Può "
        "volerci qualche minuto.",
        "Counts again the documents to read with one dry run per step, without calling the model. It "
        "may take a few minutes.",
    ),
    "cifra": ("{n} documenti", "{n} documents"),
    "zero": ("nessuno", "none"),
    "da_calcolare": ("da contare", "to be counted"),
    "incompleto": ("non tutti contati", "not all counted"),
    "documenti": ("{n} documenti da leggere", "{n} documents to read"),
    "documenti_mai": ("documenti non ancora contati", "documents not yet counted"),
    "fermo_dal": ("fermo dal {data}", "idle since {data}"),
    "mai_fatto": ("mai fatto", "never done"),
    "chiave_nessuna": (
        "La pipeline non usa chiavi API, gira sugli abbonamenti."
        if _SUGLI_ABBONAMENTI
        else "ANTHROPIC_API_KEY non è impostata, quindi gli stadi a pagamento non possono partire. Mettila in .env o "
        "nell'ambiente.",
        "The pipeline uses no API keys, it runs with your subscriptions."
        if _SUGLI_ABBONAMENTI
        else "ANTHROPIC_API_KEY is not set, so the paid steps cannot start. Put it in .env or in the environment.",
    ),
    "chiave_paga": (
        "La chiave «{nome}» resta in archivio, la pipeline non la usa."
        if _SUGLI_ABBONAMENTI
        else "Gli stadi a pagamento usano {nome}.",
        "The key “{nome}” stays in the archive, the pipeline doesn't use it."
        if _SUGLI_ABBONAMENTI
        else "The paid steps use {nome}.",
    ),
    "chiave_riserva": (
        "Anche {riserve} restano in archivio.",
        "{riserve} stay in the archive too.",
    ),
    "chiave_senza_riserva": ("Nessun'altra chiave in archivio.", "No other key in the archive."),
    "stima": ("Conto {quando}.", "Count {quando}."),
    "stima_dopo_run": (
        "Conto {quando}, fatto dopo l'ultimo run.",
        "Count {quando}, made after the last run.",
    ),
    "nota": ("Contare non chiama il modello.", "Counting does not call the model."),
    "nota_scarico": (
        "Conta i documenti già scaricati, e lo scarico di questo run ne aggiunge, quindi il numero vero "
        "può salire.",
        "It counts the documents already downloaded, and this run's download adds more, so the real "
        "number may rise.",
    ),
    "nota_tetto": (
        "Sugli abbonamenti non ci sono lotti né tetti di spesa."
        if _SUGLI_ABBONAMENTI
        else "Nessun lotto parte se costa oltre questa cifra più il {pct}%.",
        "With your subscriptions there are no batches and no spending caps."
        if _SUGLI_ABBONAMENTI
        else "No batch starts if it costs more than this figure plus {pct}%.",
    ),
    "nota_errore": ("{errore} Quella che vedi è {quando}.", "{errore} What you see is {quando}."),
    "nota_in_corso": (
        "In grigio l'ultimo conto, {quando}. Lo rifaccio adesso contando i documenti, senza chiamare il "
        "modello. Può volerci qualche minuto.",
        "In gray the last count, {quando}. I redo it now by counting the documents, without calling "
        "the model. It may take a few minutes.",
    ),
    "nota_in_corso_prima": (
        "Conto i documenti da leggere, senza chiamare il modello. Può volerci qualche minuto.",
        "Counting the documents to read, without calling the model. It may take a few minutes.",
    ),
    "conferma_titolo": ("Avvio gli stadi coi modelli?", "Start the model steps?"),
    "conferma_titolo_senza_stima": ("Avvio gli stadi coi modelli?", "Start the model steps?"),
    "conferma_messaggio": (
        (
            (
                "Conferma 2 di 2. Partono {step}, sugli abbonamenti{chiave}. Non si spende niente"
                "."
            )
            if _SUGLI_ABBONAMENTI
            else "Conferma 2 di 2. Partono {step}, a pagamento{chiave}. Dopo questo clic comincia la spesa."
        ),
        (
            (
                "Confirmation 2 of 2. {step} will start, using your subscriptions{chiave}. Nothing is "
                "spent"
                "."
            )
            if _SUGLI_ABBONAMENTI
            else "Confirmation 2 of 2. {step} will start, paid{chiave}. After this click the spending begins."
        ),
    ),
    "conferma_chiave": (
        "" if _SUGLI_ABBONAMENTI else ", con la chiave «{nome}»",
        "" if _SUGLI_ABBONAMENTI else ", with the key “{nome}”",
    ),
    "conferma_si": ("Sì, avvia", "Yes, start"),
    "conferma_si_senza_stima": ("Sì, avvia", "Yes, start"),
    "e": ("e", "and"),
}
COMPLETA: dict[str, str] = scegli(_COMPLETA)



_MESI: Coppie = {"valore": coppie("mesi")}
MESI = scegli(_MESI)["valore"]



_GIORNI: Coppie = {"valore": coppie("giorni")}
GIORNI = scegli(_GIORNI)["valore"]
_GIORNI_CORTI: Coppie = {"valore": coppie("giorni_corti")}
GIORNI_CORTI = scegli(_GIORNI_CORTI)["valore"]
_MESI_CORTI: Coppie = {"valore": coppie("mesi_corti")}
MESI_CORTI = scegli(_MESI_CORTI)["valore"]
_GIORNO_VICINO: Coppie = {"domani": ("domani", "tomorrow"), "ieri": ("ieri", "yesterday")}
GIORNO_VICINO = scegli(_GIORNO_VICINO)


def nome_stadio(sid: str, tecnico: str) -> str:
    return STADI.get(sid, (tecnico, ""))[0]


def frase_stadio(sid: str) -> str:
    return STADI.get(sid, ("", ""))[1]


def nome_fonte(fid: str) -> str:
    return FONTI.get(fid, (fid, ""))[0]


def descrizione_fonte(fid: str, cosa_e: str = "") -> str:
    return FONTI.get(fid, ("", cosa_e))[1]







_ESITO_RUN: Coppie = {
    "successo_in_corso": ("In corso, partito {quando}.", "In progress, started {quando}."),
    "successo_finito": ("Finito {quando}, dopo {durata}.", "Finished {quando}, after {durata}."),
    "successo_incompleto_1": (
        "Finito {quando}, dopo {durata}, con 1 fonte non chiusa.",
        "Finished {quando}, after {durata}, with 1 source not closed.",
    ),
    "successo_incompleto_n": (
        "Finito {quando}, dopo {durata}, con {n} fonti non chiuse.",
        "Finished {quando}, after {durata}, with {n} sources not closed.",
    ),


    "successo_incompleto_con": (
        "Finito {quando}, dopo {durata}, con {cosa}.",
        "Finished {quando}, after {durata}, with {cosa}.",
    ),
    "nc_fonti": ("{n} fonti non chiuse", "{n} sources not closed"),
    "nc_fonti_1": ("1 fonte non chiusa", "1 source not closed"),
    "nc_letture": ("{n} fonti non lette", "{n} sources not read"),
    "nc_letture_1": ("1 fonte non letta", "1 source not read"),
    "nc_copia": ("la copia del cervello non chiusa", "the brain copy not closed"),
    "nc_step": ("{n} step non chiusi", "{n} steps not closed"),
    "nc_step_1": ("1 step non chiuso", "1 step not closed"),
    "successo_scarico": (
        "Scarico finito {quando}, la rilettura non è partita.",
        "Download finished {quando}, the re-read didn't start.",
    ),
    "successo_fermato": ("Fermato {quando}, durante {fase}.", "Stopped {quando}, during {fase}."),
    "successo_interrotto": (
        "Interrotto {quando}, durante {fase}.",
        "Interrupted {quando}, during {fase}.",
    ),
    "successo_non_finito": (
        "Non finito, l'ultima riga è di {quando}, durante {fase}.",
        "Not finished, the last line is from {quando}, during {fase}.",
    ),
    "successo_fallito": ("Fermo a {stadio} {quando}.", "Stopped at {stadio} {quando}."),
    "durante_scarico": ("lo scarico", "the download"),
    "durante_copia": ("la copia del cervello", "the brain copy"),
    "durante_rilettura": ("la rilettura", "the re-read"),


    "manca_niente": (
        "Tutto chiuso, {a} su {b} fonti e {c} step su {d}.",
        "Everything closed, {a} of {b} sources and {c} of {d} steps.",
    ),
    "manca_niente_1": (
        "Tutto chiuso, {a} su 1 fonte e {c} step su {d}.",
        "Everything closed, {a} of 1 source and {c} of {d} steps.",
    ),
    "manca_niente_fonti": (
        "Tutto chiuso, {a} su {b} fonti.",
        "Everything closed, {a} of {b} sources.",
    ),
    "manca_niente_fonti_1": (
        "Tutto chiuso, {a} su 1 fonte.",
        "Everything closed, {a} of 1 source.",
    ),
    "manca_una": (
        "{nome} non ha chiuso dopo {n} tentativi. {causa}",
        "{nome} didn't close after {n} attempts. {causa}",
    ),
    "manca_una_1": (
        "{nome} non ha chiuso dopo 1 tentativo. {causa}",
        "{nome} didn't close after 1 attempt. {causa}",
    ),
    "manca_lettura": (
        "La lettura di {nome} non ha chiuso, i dati nuovi di {nome} non sono ancora nel cervello.",
        "The read of {nome} didn't close, the new data from {nome} isn't in the brain yet.",
    ),
    "manca_tante": ("Non hanno chiuso {elenco}.", "These didn't close, {elenco}."),
    "manca_continua": (
        "Le altre fonti e gli step che non la leggono sono andati avanti.",
        "The other sources and the steps that don't read it went on.",
    ),
    "manca_fallito": (
        "Gli step dopo non sono partiti, leggono quello che produce.",
        "The steps after it didn't run, they read its output.",
    ),
    "manca_scarico": (
        "{a} su {b} fonti. I dati nuovi non sono ancora nel cervello.",
        "{a} of {b} sources. The new data isn't in the brain yet.",
    ),
    "manca_scarico_1": (
        "{a} su 1 fonte. I dati nuovi non sono ancora nel cervello.",
        "{a} of 1 source. The new data isn't in the brain yet.",
    ),
    "riprende_dopo": (
        "{cosa} si legge per primo al prossimo run.",
        "{cosa} is read first at the next run.",
    ),
    "da_fare_niente": ("Non c'è niente da fare.", "Nothing to do."),
    "da_fare_prossimo": (
        "Il prossimo run rifà quello che manca.",
        "The next run redoes what's missing.",
    ),




    "discorda": (
        "Il registro del run dice che qualcosa non ha chiuso, mentre ogni passo dice di aver chiuso.",
        "The run log says something didn't close, while every step says it closed.",
    ),
    "discorda_registro_ok": (
        "Il registro del run dice che ha finito senza errori, mentre un passo dice di non aver chiuso.",
        "The run log says it finished with no errors, while a step says it didn't close.",
    ),
    "rileggi": ("Rileggi e aggiorna", "Re-read and update"),
    "run_full": "Full run free",
    "nome_full_run": "Full run",
    "nome_scarico": ("Lo scarico", "Download"),
    "nome_copia": ("La copia del cervello", "The brain copy"),
    "nome_rilettura": ("la rilettura", "the re-read"),
    "capsula_fallito": ("fermo a {stadio}", "stopped at {stadio}"),


    "titolo_in_corso": ("{nome} in corso", "{nome} in progress"),
    "titolo_finito": ("{nome} ha finito", "{nome} finished"),
    "titolo_scarico": ("{nome} ha finito, senza rilettura", "{nome} finished, without re-read"),
    "titolo_incompleto": ("{nome} ha finito, esito incompleto", "{nome} finished, incomplete"),
    "titolo_fermato": ("{nome} ha smesso prima della fine", "{nome} stopped before the end"),
    "titolo_interrotto": ("{nome} ha smesso a metà", "{nome} interrupted"),
    "titolo_non_finito": ("{nome} non ha finito", "{nome} didn't finish"),


    "titolo_fallito": ("{nome} si ferma a {stadio}", "{nome} stopped at {stadio}"),


    "titolo_fallito_rilettura": ("{nome} si ferma alla rilettura", "{nome} stopped at the re-read"),
    "successo_fallito_rilettura": (
        "Fermo alla rilettura {quando}.",
        "Stopped at the re-read {quando}.",
    ),
    "capsula_fallito_rilettura": ("fermo alla rilettura", "stopped at the re-read"),
    "e": ("e", "and"),
    "e_altri": ("e altre {n}", "and {n} more"),
    "pipeline_sottotitolo": (
        "{n} step in {m} fasi, nell'ordine in cui girano",
        "{n} steps in {m} phases, in the order they run",
    ),
    "pillola_scarico": ("{a} su {b} scaricate", "{a} of {b} downloaded"),
    "pillola_scarico_1": ("{a} su 1 scaricata", "{a} of 1 downloaded"),
    "nota_fonti": (
        "{n} fonti automatiche aggiornate. {nomi} toccano a te.",
        "{n} automatic sources up to date. {nomi} are up to you.",
    ),
    "posizione_stadio": ("Step {i} di {n} · {fase}", "Step {i} of {n} · {fase}"),
    "posizione_fase_1": ("Fase {fase} · 1 step", "Phase {fase} · 1 step"),
    "posizione_fase_n": ("Fase {fase} · {n} step", "Phase {fase} · {n} steps"),
    "step1_finito": (
        "Tutte le {n} fonti chiuse nell'ultimo run, {quando}.",
        "All {n} sources closed in the last run, {quando}.",
    ),
    "denominatore_fonti": ("{a} su {b} fonti", "{a} of {b} sources"),
    "denominatore_fonti_1": ("{a} su 1 fonte", "{a} of 1 source"),

    "descrizione_scarico": (
        "Porta sul Mac i dati nuovi delle fonti automatiche, più d'una insieme. Le {m} a mano "
        "restano fuori.",
        "Brings the new data from the automatic sources onto the Mac, several at a time. The "
        "{m} manual ones stay out.",
    ),

    "fermo_per": ("fermo per {step}", "stopped by {step}"),
    "fermo_per_aiuto": (
        "Non è partito perché {step} non ha chiuso e questo step legge la sua uscita. Riparte al giro "
        "dopo.",
        "It did not start because {step} did not close and this step reads its output. It runs "
        "again on the next run.",
    ),
    "senza_fonte": ("senza {fonte}", "without {fonte}"),
    "senza_fonte_aiuto": (
        "{fonte} non ha chiuso prima in questo run, quindi i modelli la leggono al giro dopo, intera.",
        "{fonte} did not close earlier in this run, so the models read it on the next run, whole.",
    ),
    "ferma_dipendenti": (
        "Si fermano {n} step che leggono la sua uscita. Il resto va avanti.",
        "It stops {n} steps that read its output. The rest goes on.",
    ),
}
ESITO_RUN: dict[str, str] = scegli(_ESITO_RUN)











import os as _os

























_AVVISI: Coppie = {


    "testa_vuota": ("Nessun avviso adesso.", "No alerts right now."),
    "testa_una": (
        "Una cosa ti chiede attenzione. Il resto è a posto.",
        "One thing needs your attention. The rest is on track.",
    ),
    "testa_tante": ("{n} cose ti chiedono attenzione.", "{n} things need your attention."),
    "gruppo": ("Ti chiede attenzione", "Needs your attention"),
    "altri": ("e altri {n}", "and {n} more"),

    "altri_1": ("e un altro", "and 1 more"),
    "vedi": ("Vedi", "See"),
    "nascondi": ("Nascondi finché non cambia", "Hide until it changes"),
    "nascondi_aiuto": (
        "Torna se peggiora, o se torna a funzionare e poi si rompe di nuovo.",
        "It comes back if it gets worse, or if it works again and then breaks.",
    ),
    "mostra": ("Mostra di nuovo", "Show again"),
    "nascosti": ("Nascosti ({n})", "Hidden ({n})"),
    "passati": ("Avvisi passati ({n})", "Past alerts ({n})"),
    "segno_uno": ("{titolo}. Clic per aprire Overview.", "{titolo}. Click to open Overview."),
    "segno_tanti": ("{n} avvisi. Clic per aprire Overview.", "{n} alerts. Click to open Overview."),
    "dettagli": ("Dettagli", "Details"),
    "nascondi_dettagli": ("Nascondi il dettaglio", "Hide the details"),
    "area_dati": ("Dati", "Data"),
    "area_mac": ("Stato del Mac", "Mac status"),

    "cella_dati_ok": ("a posto", "fine"),
    "cella_ok": ("a posto", "fine"),
    "cella_uno": ("1 da guardare", "1 needs a look"),
    "cella_tante": ("{n} da guardare", "{n} need a look"),
    "cella_nascosti": ("{n} nascosti", "{n} hidden"),
    "data": ("{giorno} {mese} alle {ora}", "{mese} {giorno} at {ora}"),
    "data_anno": ("{giorno} {mese} {anno} alle {ora}", "{mese} {giorno}, {anno} at {ora}"),
    "lavoro_fallito": ("{nome} non riesce", "{nome} is failing"),
    "lavoro_fallito_serie": ("Dal {data}, {n} giri di fila.", "Since {data}, {n} times in a row."),
    "lavoro_ultimo": ("L'ultimo giro è del {data}.", "It last ran on {data}."),

    "lavoro_non_partito": ("{nome}, il giro non è partito", "{nome}, it didn't start"),
    "copie_titolo": ("Copie di sicurezza", "Backups"),
    "vedi_copie": ("Vedi le copie", "See the copies"),
    "disco_titolo": ("Il disco si sta riempiendo", "The disk is filling up"),
    "memoria_titolo": (
        "Un processo sta usando troppa memoria del Mac",
        "A process is using too much of the Mac's memory",
    ),
    "memoria_testo": (
        "Stato del Mac dice quale e che cosa fare.",
        "Mac status says which one and what to do.",
    ),

    "fseventsd_attenzione_titolo": (
        "Il servizio di macOS che segue i file è cresciuto",
        "The macOS file-watching service has grown",
    ),
    "fseventsd_attenzione_testo": (
        "Non ferma la pipeline né i lavori. Stato del Mac dice quanto tiene.",
        "It doesn't stop the pipeline or any job. Mac status says how much it holds.",
    ),

    "fseventsd_non_misurato_titolo": (
        "Il servizio di macOS che segue i file non si è misurato",
        "The macOS file-watching service couldn't be measured",
    ),
    "fseventsd_non_misurato_testo": (
        "Non ferma la pipeline né i lavori. Il prossimo giro riprova da solo.",
        "It doesn't stop the pipeline or any job. The next check will try again on its own.",
    ),

    "fseventsd_errore_titolo": (
        "Il servizio di macOS che segue i file tiene troppa memoria",
        "The macOS file-watching service is holding too much memory",
    ),
    "fseventsd_errore_testo": (
        "Tiene {gb} GB. Si libera riavviando il Mac, oppure senza riavviare con «sudo killall "
        "fseventsd» nel Terminale e la tua password. macOS lo riaccende da solo.",
        "It holds {gb} GB. Restarting the Mac frees it, or, without restarting, run “sudo "
        "killall fseventsd” in Terminal with your password. macOS starts it again on its own.",
    ),


    "fseventsd_errore_testo_di_prima": (
        "Il peso è quello del {data}, {gb} GB. In questo giro non si è riusciti a "
        "misurarlo. Si libera riavviando il Mac, oppure senza riavviare con «sudo killall fseventsd» nel Terminale e la tua "
        "password. macOS lo riaccende da solo.",
        "The size is from {data}, {gb} GB. This check couldn't measure it. Restarting "
        "the Mac frees it, or, without restarting, run “sudo killall fseventsd” in Terminal with your password. macOS "
        "starts it again on its own.",
    ),


    "fseventsd_riavviato_titolo": (
        "Il servizio di macOS che segue i file è stato riavviato",
        "The macOS file-watching service was restarted",
    ),
    "fseventsd_riavviato_testo": (
        "Teneva {prima} GB. È stato riavviato da solo il {data}, e ora ne tiene {dopo}. Se "
        "un'app non vede più i file nuovi, basta riaprirla.",
        "It was holding {prima} GB. It was restarted automatically on {data}, and now it "
        "holds {dopo}. If an app stops seeing new files, just reopen it.",
    ),
    "fseventsd_riavviato_testo_senza_dopo": (
        "Teneva {prima} GB. È stato riavviato da solo il {data}, e macOS lo "
        "riaccende vuoto. Se un'app non vede più i file nuovi, basta riaprirla.",
        "It was holding {prima} GB. It was restarted automatically on {data}, "
        "and macOS starts it again empty. If an app stops seeing new files, just reopen it.",
    ),
    "fseventsd_dopo_meno_di_uno": ("meno di uno", "less than 1 GB"),
    "fseventsd_dopo_gb": "{gb} GB",
    "fseventsd_riavvio_non_riuscito": (
        "Il {data} la regola ha provato a riavviarlo da sola, ma non si è liberato.",
        "On {data} the rule tried to restart it on its own, but it didn't free up.",
    ),

    "fseventsd_riavvio_fallito": (
        "Il {data} la regola ha provato a riavviarlo da sola, ma il comando non è riuscito "
        "e il servizio non è stato riavviato.",
        "On {data} the rule tried to restart it on its own, but the command didn't work "
        "and the service wasn't restarted.",
    ),
    "fseventsd_permesso_testo": (
        "Tiene {gb} GB. Oltre i {soglia} GB la regola lo riavvia da sola, ma le manca il "
        "permesso. Si dà una volta copiando nel Terminale «{comando}» con la tua password. Finché non c'è, si libera "
        "riavviando il Mac, oppure con «sudo killall fseventsd» nel Terminale e la tua password.",
        "It holds {gb} GB. Above {soglia} GB the rule restarts it on its own, but it doesn't "
        "have permission yet. You give it once by pasting “{comando}” into Terminal and entering your password. Until "
        "then, restarting the Mac frees it, or run “sudo killall fseventsd” in Terminal with your password.",
    ),
    "fseventsd_permesso_riga": (
        "Oltre i {soglia} GB la regola lo riavvia da sola, ma le manca il permesso. Si dà una "
        "volta copiando nel Terminale «{comando}» con la tua password.",
        "Above {soglia} GB the rule restarts it on its own, but it doesn't have permission "
        "yet. You give it once by pasting “{comando}” into Terminal and entering your password.",
    ),
    "fseventsd_spiegazione_riparata": (
        "Riparata da sola, il servizio è stato riavviato.",
        "Fixed on its own. The service was restarted.",
    ),


    "run_titolo": ("{nome} non ha finito", "{nome} didn't finish"),
    "emittente_rotto_titolo": (
        "Un controllo degli avvisi non ha risposto",
        "An alert check didn't answer",
    ),
    "emittente_rotto_testo": (
        "Gli altri avvisi si vedono lo stesso.",
        "The other alerts still show.",
    ),
    "registro_illeggibile_titolo": (
        "Il registro degli avvisi non si leggeva",
        "The alerts register couldn't be read",
    ),
    "registro_illeggibile_testo": (
        "L'ho messo da parte com'era e sono ripartito da vuoto. Un avviso nascosto può "
        "tornare una volta.",
        "I set it aside as it was and started again from empty. A hidden alert may come back once.",
    ),
    "tipo_lavoro_fallito": ("Un lavoro che non riesce", "A job that is failing"),
    "tipo_lavoro_non_partito": ("Un lavoro che non è partito", "A job that didn't start"),
    "tipo_lavoro_da_guardare": ("Un lavoro da guardare", "A job that needs a look"),

    "tipo_backup_serve_te": ("Il backup che ha bisogno di te", "The backup that needs you"),
    "tipo_backup_nota": ("Una nota sul backup", "A note on the backup"),
    "tipo_copie_indietro": ("Copie di sicurezza indietro", "Backups behind"),
    "tipo_disco_pieno": ("Il disco si sta riempiendo", "The disk is filling up"),
    "tipo_memoria_mac": ("La memoria del Mac", "The Mac's memory"),
    "tipo_run_non_finito": ("Un run che non è finito", "A run that didn't finish"),
    "tipo_emittente_rotto": (
        "Un controllo degli avvisi che non ha risposto",
        "An alert check that didn't answer",
    ),
    "tipo_registro_illeggibile": (
        "Il registro degli avvisi che non si leggeva",
        "The alerts register that couldn't be read",
    ),
    "dettaglio_spento_aiuto": (
        "Il dettaglio mostra una fonte, uno step o una fase. Aprine uno da Fonti o da Pipeline.",
        "The detail shows a source, a step or a phase. Open one from Sources or Pipeline.",
    ),
}
AVVISI: dict[str, str] = scegli(_AVVISI)




_SEZIONI: Coppie = {
    "generale": {
        "nome": "Overview",
        "aiuto": (
            f"Che cosa ti chiede attenzione in tutta {_SIGLA}, e come sta ogni parte.",
            f"What needs your attention across {_SIGLA}, and how each part is doing.",
        ),
    },
    "cose": {
        "nome": ("Attività", "Tasks"),


        "aiuto": (
            f"Le task che devi fare tu, quelle che tieni qui in {_SIGLA}. Il numero dice quante ne hai davanti adesso "
            "(⌘T).",
            f"The tasks you have to do, the ones you keep here in {_SIGLA}. The number says how many are in front "
            "of you right now (⌘T).",
        ),
    },
    "panoramica": {
        "nome": ("Fiducia", "Trust"),
        "aiuto": (
            "Se puoi fidarti dei dati e cosa c'è da sistemare.",
            "Whether you can trust the data and what needs fixing.",
        ),
    },
    "fonti": {
        "nome": ("Fonti", "Sources"),
        "aiuto": (
            "Da dove arrivano i dati e quanto sono freschi. Il numero dice quante fonti sono da guardare.",
            "Where the data comes from and how fresh it is. The number says how many sources need a look.",
        ),
    },
    "pipeline": {
        "nome": "Pipeline",
        "aiuto": (
            "Tutti gli step, fase per fase, con l'ultima volta di ciascuno. Il numero dice quanti non sono "
            "riusciti.",
            "All the steps, phase by phase, with the last time of each. The number says how many failed.",
        ),
    },
    "run": {
        "nome": "Run",
        "aiuto": (
            "Quello che gira adesso, con le corsie e il registro, e i run di prima.",
            "What is running now, with the lanes and the log, and the earlier runs.",
        ),
    },
    "spesa": {
        "nome": (
            "Stadi coi modelli" if _SUGLI_ABBONAMENTI else "Spesa e chiave API",
            "Model steps" if _SUGLI_ABBONAMENTI else "Cost and API key",
        ),
        "aiuto": (
            "Il lavoro che aspetta gli stadi che chiamano il modello e la quota degli abbonamenti "
            "che hanno usato."
            if _SUGLI_ABBONAMENTI
            else "La stima degli step a pagamento e se la tua ANTHROPIC_API_KEY è impostata.",
            "The work waiting for the steps that call the model and the subscription "
            "quota they used."
            if _SUGLI_ABBONAMENTI
            else "The estimate of the paid steps and whether your ANTHROPIC_API_KEY is set.",
        ),
    },
    "regole": {
        "nome": ("Regole", "Rules"),
        "aiuto": (
            "Come scarica ogni fonte e cosa fa ogni step, con le tue regole e se il codice le rispetta.",
            "How each source downloads and what each step does, with your rules and whether the code "
            "respects them.",
        ),
    },
    "strumenti": {
        "nome": ("Stato del Mac", "Mac status"),


        "aiuto": (
            (
                (
                    "La memoria, il disco e le regole del Mac."
                ),
                (
                    "The Mac's memory, the disk and its rules."
                ),
            )
        ),
    },
    "posta": {
        "nome": ("Posta", "Mail"),
        "aiuto": (
            "Le regole delle tue caselle di posta, chi resta in Principale e chi va in un'etichetta. Da qui "
            "sposti un mittente e porti le regole su Gmail.",
            "The rules of your mailboxes, who stays in Primary and who goes to a label. From here you move "
            "a sender and carry the rules over to Gmail.",
        ),
    },
    "firme": {
        "nome": ("Da firmare", "To sign"),
        "aiuto": (
            "I contratti che aspettano la tua firma, anche se la mail l'hai archiviata. Si aprono da qui.",
            "The contracts waiting for your signature, even if you archived the email. They open from here.",
        ),
    },
    "pagine": {
        "nome": ("Pagine", "Pages"),
        "aiuto": (
            "Le pagine che ti ho preparato, con l'account che serve per aprirle online. Qui dentro si leggono "
            "senza accesso (⇧⌘P).",
            "The pages I prepared for you, with the account needed to open them online. In here they are "
            "read without sign-in (⇧⌘P).",
        ),
    },
    "inspiration": {
        "nome": "Inspiration",
        "aiuto": (
            "Le cose che salvi perché ti ispirano, reel, post e siti, in una bacheca. Si aprono qui, col video "
            "quando c'è (⌘0).",
            "The things you save because they inspire you, reels, posts and sites, on a board. They open "
            "here, with the video when there is one (⌘0).",
        ),
    },
    "plaud": {
        "nome": "Audio",
        "aiuto": (
            "Le tue registrazioni, le call, le riunioni e i memo, da Plaud e dagli altri strumenti, con chi "
            "parla in ognuna. Il numero dice quante domande ti aspettano.",
            "Your recordings, calls, meetings and memos, from Plaud and the other tools, with who speaks in "
            "each one. The number says how many questions are waiting for you.",
        ),
    },
    "dati": {
        "nome": ("Dati", "Data"),
        "aiuto": (
            "Il motore dei dati in un posto solo. Fiducia, fonti, pipeline, run, regole e stadi coi modelli, "
            "ognuno nel suo foglietto. Il numero dice quante cose ci sono da guardare (⌘1).",
            "The data engine in one place. Trust, sources, pipeline, run, rules and model steps, each in its "
            "own sheet. The number says how many things need a look (⌘1).",
        ),
    },
}
SEZIONI: dict[str, dict[str, str]] = scegli(_SEZIONI)











_K1_CORSIE: Coppie = {
    "nome_e_altre": ("{fonte} e altre {n}", "{fonte} and {n} more"),
    "in_fila": ("{prima} e {ultima}", "{prima} and {ultima}"),
    "aiuto": ("Scarica in fila {fonti}.", "Downloads {fonti}, one after another."),
    "sua": ("ha una corsia sua", "has its own lane"),
    "sua_aiuto": (
        "Nel full run scarica accanto alle altre fonti, in una fila sua, se la memoria del Mac lo permette. "
        "Altrimenti aspetta il suo turno.",
        "In the full run it downloads alongside the other sources, in a lane of its own, if the Mac's "
        "memory allows. Otherwise it waits its turn.",
    ),
    "sua_valore": ("sua, accanto alle altre", "its own, alongside the others"),
    "divisa": ("in corsia con altre fonti", "shares a lane"),
    "divisa_aiuto": (
        "Nel full run scarica in fila con {fonti}, accanto alle altre fonti, se la memoria del Mac lo "
        "permette. Altrimenti aspetta il suo turno.",
        "In the full run it downloads in line with {fonti}, alongside the other sources, if the Mac's "
        "memory allows. Otherwise it waits its turn.",
    ),
    "divisa_valore": ("con {fonti}, accanto alle altre", "with {fonti}, alongside the others"),
    "in_fila_valore": ("con le altre fonti, in fila", "with the other sources, in line"),
}
K1_CORSIE: dict[str, str] = scegli(_K1_CORSIE)

_K1_TETTI: Coppie = {
    "etichetta": ("Tempo massimo", "Time limit"),
    "misure": (
        "tre volte il suo giro più lungo degli ultimi {n}",
        "three times its longest of the last {n} runs",
    ),
    "a_mano": ("scelto a mano", "set by hand"),
    "da_te": ("scelto da te", "set by you"),
    "senza_misure": (
        "ancora senza misure, quindi i {durata} standard",
        "no measure yet, so the standard {durata}",
    ),
    "scadenza": ("il tempo che resta al run", "the time left to the run"),
    "scattato": (
        "{step} non ha finito entro il suo limite di {durata}, {base}.",
        "{step} didn't finish within its limit of {durata}, {base}.",
    ),
}
K1_TETTI: dict[str, str] = scegli(_K1_TETTI)



_K1_FRASI: Coppie = {
    "scarico_vecchia": ("una dopo l'altra", "one after another"),
    "scarico_nuova": ("più d'una insieme", "several at a time"),
    "fase1_vecchia": (
        "Rilegge tredici fonti già scaricate",
        "Re-reads thirteen sources already downloaded",
    ),
    "fase1_nuova": (
        "Rilegge le {n} fonti già scaricate",
        "Re-reads the {n} sources already downloaded",
    ),
    "prima_conoscenza": (
        "Questi step stanno prima di Conoscenza, che prende le relazioni e i fatti che scrivono. Le "
        "decisioni le usano i segnali dei rapporti.",
        "These steps come before Knowledge, which takes in the relationships and facts they "
        "write. The decisions go to the relationship signals.",
    ),
    "fase_estrazione": (
        "I modelli leggono i testi nuovi e ne tirano fuori decisioni, relazioni e fatti, sugli "
        "abbonamenti."
        if _SUGLI_ABBONAMENTI
        else "I modelli leggono i testi nuovi e ne tirano fuori decisioni, relazioni e fatti, a pagamento con la tua chiave "
        "API.",
        "The models read the new texts and pull out decisions, relationships and facts, using "
        "your subscriptions."
        if _SUGLI_ABBONAMENTI
        else "The models read the new texts and pull out decisions, relationships and facts, paid with your API key.",
    ),
    "aiuto_estrazione": (
        "Stanno prima di Conoscenza, che prende le relazioni e i fatti che scrivono. In un run "
        "leggono solo i testi "
        "nuovi e si fermano in tempo per lasciare posto agli step dopo.",
        "They come before Knowledge, which takes in the relationships and facts they write. In a "
        "run they read only the "
        "new texts and stop in time to leave room for the steps after.",
    ),
    "etichetta_relazioni": "",
}
K1_FRASI: dict[str, str] = scegli(_K1_FRASI)




STADI = {
    **STADI,
    "l0_download": (
        STADI["l0_download"][0],
        STADI["l0_download"][1].replace(K1_FRASI["scarico_vecchia"], K1_FRASI["scarico_nuova"]),
    ),
}


FASI = [
    {**f, "descrizione": f"{f['descrizione']} {K1_FRASI['prima_conoscenza']}"}
    if f.get("id") == "estrazione" and K1_FRASI["prima_conoscenza"] not in f.get("descrizione", "")
    else f
    for f in FASI
]


def k1_fonti_della_lettura(n: int) -> None:
    ""

    global STADI
    nome, frase = STADI["l1_phase1"]
    STADI = {
        **STADI,
        "l1_phase1": (
            nome,
            frase.replace(K1_FRASI["fase1_vecchia"], K1_FRASI["fase1_nuova"].format(n=n)),
        ),
    }




_K3_IT = not inglese()



_VOCABOLARIO_RITENTO: Coppie = {
    "aiuto": ("Non ha chiuso, e riprova da solo.", "It did not close, and it retries on its own."),
}
VOCABOLARIO["passo"]["ritento"] = {
    **VOCABOLARIO["passo"]["ritento"],
    **scegli(_VOCABOLARIO_RITENTO),
}
_ESITO_RUN_AGGIUNTE: Coppie = {

    "ritento_aiuto": ("Tentativo {t} di {n}.", "Attempt {t} of {n}."),
    "tentativo_di": ("{t} di {n}", "{t} of {n}"),

    "aspetta_step": ("aspetta {step}", "waits for {step}"),

    "fonti_al_giro_dopo": (
        "{elenco} si leggono al giro dopo.",
        "{elenco} are read in the next run.",
    ),
    "fonte_al_giro_dopo": ("{elenco} si legge al giro dopo.", "{elenco} is read in the next run."),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE))


_DA_FUORI: Coppie = {
    "scarico_in_corso": (
        "Da un terminale si sta scaricando {fonte}.",
        "{fonte} is downloading from a terminal.",
    ),
    "scarichi_in_corso": (
        "Da un terminale si stanno scaricando {fonti}.",
        "{fonti} are downloading from a terminal.",
    ),
    "rilettura_aspetta": (
        "La rilettura da sola aspetta che finisca lo scarico di {fonte}, che legge.",
        "The re-read on its own waits for the {fonte} download to finish, since it reads it.",
    ),
    "stadio_aspetta": (
        "Uno step da solo aspetta che finisca lo scarico di {fonte}, che la catena legge.",
        "A single step waits for the {fonte} download to finish, since the pipeline reads it.",
    ),
    "parte_lo_stesso": (
        "Il full run parte lo stesso e prima di rileggere aspetta {fonte}.",
        "The full run starts anyway and waits for {fonte} before re-reading.",
    ),
    "laterale_non_letto": (
        "Il full run parte lo stesso, la catena non legge {fonte}.",
        "The full run starts anyway, the pipeline does not read {fonte}.",
    ),
    "fonte_da_terminale": (
        "La sta scaricando un terminale. L'app la scarica quando quello ha finito.",
        "A terminal is downloading it. The app downloads it when that finishes.",
    ),
    "catena_da_terminale": (
        "Gira la pipeline da un terminale. I pulsanti tornano quando finisce.",
        "The pipeline is running from a terminal. The buttons come back when it finishes.",
    ),


    "fonti_aspettano_terminale": (
        "Gira la pipeline da un terminale, che non lascia il posto alle fonti. Si "
        "scarica quando ha finito.",
        "The pipeline is running from a terminal, which doesn't make room for sources. "
        "It downloads when it's done.",
    ),
}
DA_FUORI: dict[str, str] = scegli(_DA_FUORI)




_K4: Coppie = {
    "run": {
        "nome": "Full run",
        "frase": (
            "Scarica le fonti, le legge, unisce, legge i testi coi modelli e aggiorna il cervello.",
            "Downloads the sources, reads them, merges, reads the texts with the models and updates the brain.",
        ),
    },
    "rileggi": {

        "nome": ("Rileggi e aggiorna", "Re-read and update"),
        "frase": (
            "Rilegge le fonti già scaricate e fa anche gli stadi coi modelli, senza scaricare.",
            "Re-reads the sources already downloaded and also does the model steps, without downloading.",
        ),
    },
}
_K4_IT = scegli(_K4, "it")
_K4_EN = scegli(_K4, "en")
_FOGLIO_RUN: Coppie = {
    "titolo": "Full run",
    "sottotitolo": (
        "Scarica le fonti, le legge, unisce, legge i testi coi modelli e aggiorna il cervello.",
        "Downloads the sources, reads them, merges, reads the texts with the models and updates the brain.",
    ),
    "circa": ("Circa {durata}", "About {durata}"),
    "almeno": ("Almeno {durata}", "At least {durata}"),
    "fine": ("finisce verso le {ora}", "ends around {ora}"),

    "fine_giorno": ("finisce {giorno} verso le {ora}", "ends {giorno} around {ora}"),
    "misure_una": ("1 misura", "1 measure"),
    "misure_tante": ("{n} misure", "{n} measures"),
    "mai_misurato": ("mai misurato", "never measured"),
    "mai_misurato_aiuto": (
        "Mai misurato, il primo run lo misura",
        "Never measured, the first run measures it",
    ),
    "piu_mai": ("più {n} step mai misurato", "plus {n} step never measured"),
    "piu_mai_tanti": ("più {n} step mai misurati", "plus {n} steps never measured"),
    "documenti_uno": ("1 documento", "1 document"),
    "documenti_tanti": ("{n} documenti", "{n} documents"),
    "quota": (
        "{min}-{max}% della settimana di un abbonamento",
        "{min}-{max}% of one subscription's week",
    ),
    "quota_uguale": (
        "circa il {min}% della settimana di un abbonamento",
        "about {min}% of one subscription's week",
    ),
    "quota_mai": ("la quota si misura al primo run", "quota measured on the first run"),
    "fuori_titolo": ("Restano fuori da questo run", "Left out of this run"),
    "piu_vecchi": (
        "{n} testi più vecchi restano fuori. Si leggono a parte, quando lo scegli tu.",
        "{n} older texts stay out. They are read separately, when you choose.",
    ),
    "fuori_regime": (
        "{nome}, che per ora resta fuori dal run.",
        "{nome}, which stays out of the run for now.",
    ),
    "senza_abbonamento_fuori": (
        "{nome}, nessun abbonamento è libero adesso.",
        "{nome}, no subscription is free right now.",
    ),
    "manuali": ("Le {n} fonti a mano, {nomi}.", "The {n} manual sources, {nomi}."),
    "senza_data": (
        "{nome} non ha una data, si legge sempre",
        "{nome} has no date, it is always read",
    ),
    "avvia": ("Avvia il full run", "Start the full run"),
    "annulla": ("Annulla", "Cancel"),
    "conferma_titolo": ("Avvio il full run?", "Start the full run?"),
    "conferma_frase": (
        "It also reads the texts with the models, using your subscriptions{quota}."
        if _SUGLI_ABBONAMENTI
        else "It also reads the texts with the models, paid with your API key.",
        "It also reads the texts with the models, using your subscriptions{quota}."
        if _SUGLI_ABBONAMENTI
        else "It also reads the texts with the models, paid with your API key.",
    ),
    "conferma_si": ("Sì, avvia", "Yes, start"),
    "senza_abbonamento": (
        "Nessun abbonamento è libero adesso. Gli stadi coi modelli aspettano il prossimo run, il resto "
        "va avanti.",
        "No subscription is free right now. The model steps will wait for the next run, the rest goes "
        "on.",
    ),
    "senza_modelli": ("senza gli stadi coi modelli", "without the model steps"),
    "copia": ("Copia di sicurezza del cervello", "Backup of the brain"),
}
FOGLIO_RUN_IT: dict[str, str] = scegli(_FOGLIO_RUN, "it")
FOGLIO_RUN_EN: dict[str, str] = scegli(_FOGLIO_RUN, "en")

STATO_MODELLI_IT: dict[str, dict[str, str]] = {
    "fatto": {"breve": "Fatto", "parola": "Fatto {data}"},
    "continua": {
        "breve": "Continua al prossimo run",
        "parola": "Continua al prossimo run",
        "aiuto_senza_abbonamento": "L'ultimo run, {quando}, non aveva un abbonamento libero. Quello letto resta, il "
        "prossimo run riprende da lì.",
        "aiuto_riprende": "L'ultimo run, {quando}, ha letto fino al suo tempo massimo. Quello letto resta, il prossimo "
        "run riprende da lì.",
    },
    "fuori": {
        "breve": "Fuori",
        "parola": "Fuori da questo run",
        "aiuto": "Per ora resta fuori dal run. Il piano del run dice perché.",
    },
    "errore": {"breve": "Non riuscito", "parola": "Non riuscito {data}"},
    "mai": {"breve": "Mai fatto", "parola": "Mai fatto"},
}
STATO_MODELLI_EN: dict[str, dict[str, str]] = {
    "fatto": {"breve": "Done", "parola": "Done {data}"},
    "continua": {
        "breve": "Continues next run",
        "parola": "Continues next run",
        "aiuto_senza_abbonamento": "The last run, {quando}, had no free subscription. What was read stays, the next "
        "run picks up from there.",
        "aiuto_riprende": "The last run, {quando}, read up to its time limit. What was read stays, the next run picks "
        "up from there.",
    },
    "fuori": {
        "breve": "Left out",
        "parola": "Left out of this run",
        "aiuto": "It stays out of the run for now. The plan of the run says why.",
    },
    "errore": {"breve": "Failed", "parola": "Failed {data}"},
    "mai": {"breve": "Never done", "parola": "Never done"},
}
_FASE_ESTRAZIONE: Coppie = {
    "valore": (
        (
            "The model reads the texts and pulls out decisions, relationships and facts, using your subscriptions."
            if _SUGLI_ABBONAMENTI
            else "The model reads the texts and pulls out decisions, relationships and facts. It costs, it starts only if you decide so.",
            "The model reads the texts and pulls out decisions, relationships and facts, using your subscriptions."
            if _SUGLI_ABBONAMENTI
            else "The model reads the texts and pulls out decisions, relationships and facts. It costs, it starts only if you "
            "decide so.",
        )
    )
}
FASE_ESTRAZIONE_IT = scegli(_FASE_ESTRAZIONE, "it")["valore"]
FASE_ESTRAZIONE_EN = scegli(_FASE_ESTRAZIONE, "en")["valore"]

_LEGENDA_MODELLI: Coppie = {
    "parola": (
        "Coi modelli" if _SUGLI_ABBONAMENTI else "A pagamento",
        "With the models" if _SUGLI_ABBONAMENTI else "Paid",
    ),
    "salute": "neutra",
    "simbolo": "a_pagamento",
    "frase": (
        "The magnifier marks the steps that read the texts with the model. They run with the full run, using your subscriptions."
        if _SUGLI_ABBONAMENTI
        else "The card marks the steps that call the metered model. They start only if you choose them.",
        "The magnifier marks the steps that read the texts with the model. They run with the full run, using "
        "your subscriptions."
        if _SUGLI_ABBONAMENTI
        else "The card marks the steps that call the metered model. They start only if you choose them.",
    ),
}
LEGENDA_MODELLI_IT = scegli(_LEGENDA_MODELLI, "it")
LEGENDA_MODELLI_EN = scegli(_LEGENDA_MODELLI, "en")
_K4_INGLESE = inglese()
FOGLIO_RUN: dict[str, str] = scegli(_FOGLIO_RUN)
STATO_MODELLI: dict[str, dict[str, str]] = STATO_MODELLI_EN if inglese() else STATO_MODELLI_IT




STATO_MODELLI_FUORI_PERCHE: dict[str, str] = {
    "l3_deep_extract": STATO_MODELLI["fuori"]["aiuto"],
}
_STATO_MODELLI_FUORI_ALTRO: Coppie = {
    "valore": (("Per ora resta fuori dal run.", "It stays out of the run for now."))
}
STATO_MODELLI_FUORI_ALTRO = scegli(_STATO_MODELLI_FUORI_ALTRO)["valore"]

RUN = {**RUN, **(scegli(_K4))}
FASI = tuple(
    {
        **f,
        "descrizione": scegli(_FASE_ESTRAZIONE)["valore"],
    }
    if f.get("id") == "estrazione"
    else f
    for f in FASI
)
GUIDA["legenda"] = [
    (scegli(_LEGENDA_MODELLI)) if isinstance(v, dict) and v.get("simbolo") == "a_pagamento" else v
    for v in GUIDA.get("legenda") or []
]



_STADI_COI_MODELLI: Coppie = {

    "sottotitolo": (
        "Gli stadi che chiamano il modello girano sugli abbonamenti e ne usano la quota",
        "The steps that call the model use your subscriptions and their quota",
    ),

    "voci": {
        "lotti": ("Le chiamate", "The calls"),
        "stima": ("Il lavoro previsto", "The expected work"),
        "chiavi": ("Le chiavi API", "API keys"),
    },
    "voci_titolo": ("Coi modelli", "With the models"),

    "coda_0": ("Nessuna chiave è in coda.", "No key is in the queue."),
    "coda_1": (
        "Una chiave è ancora in coda. La pipeline non la può usare.",
        "1 key is still in the queue. The pipeline can't use it.",
    ),
    "coda_n": (
        "{n} chiavi sono ancora in coda. La pipeline non le può usare.",
        "{n} keys are still in the queue. The pipeline can't use them.",
    ),
    "coda_illeggibile": (
        "Il file delle chiavi non si legge, e quante sono in coda non si sa.",
        "The key file can't be read, so how many are in the queue isn't known.",
    ),

    "np_ok": (
        "Niente nella pipeline può pagare. Le chiamate al modello passano dagli abbonamenti.",
        "Nothing in the pipeline can pay. Every model call goes through your subscriptions.",
    ),
    "np_errore": (
        "Qualcosa nella pipeline può pagare, guarda i controlli.",
        "Something in the pipeline can pay, see the checks.",
    ),
    "np_non_letto": (
        "Un controllo non si è potuto fare, gli altri sono a posto.",
        "One check couldn't be done, the others are fine.",
    ),
    "np_nota": (
        "Vale per ogni programma che la pipeline fa partire.",
        "It holds for every program the pipeline starts.",
    ),
    "porta_ok": (
        "Una chiamata a pagamento si apre solo a mano, con una parola scritta apposta, e mai dentro la "
        "pipeline.",
        "A paid call opens only by hand, with a word written on purpose, and never inside the pipeline.",
    ),
    "porta_ingresso": (
        "Un programma chiama il modello senza passare dal controllo delle chiamate a pagamento. Lo "
        "sistemo io.",
        "A program calls the model without going through the check on paid calls. I'll fix it.",
    ),
    "porta_manca": (
        "Il controllo delle chiamate a pagamento non si carica.",
        "The check on paid calls doesn't load.",
    ),
    "catena_ok": (
        "Gli stadi coi modelli girano sugli abbonamenti.",
        "The model steps use your subscriptions.",
    ),
    "catena_no": ("{stadi} non gira sugli abbonamenti.", "{stadi} doesn't use your subscriptions."),
    "catena_manca": ("La catena non si legge.", "The pipeline can't be read."),
    "coda_ok_0": ("Le chiavi API sono tutte in archivio.", "The API keys are all in the archive."),
    "coda_ok_n": (
        "{n} chiavi API sono ancora in coda, ma nessuna strada della catena le usa.",
        "{n} API keys are still in the queue, but no route of the pipeline uses them.",
    ),
    "coda_non_letta": ("Il file delle chiavi non si legge.", "The key file can't be read."),
    "crediti_ok": (
        "Nessun account ha usato i crediti d'uso.",
        "No account has used the usage credits.",
    ),
    "crediti_usati_1": (
        "Un account ha usato i crediti d'uso.",
        "1 account has used the usage credits.",
    ),
    "crediti_usati_n": (
        "{n} account hanno usato i crediti d'uso.",
        "{n} accounts have used the usage credits.",
    ),
    "crediti_non_letti": (
        "Lo stato dei crediti d'uso non si legge ancora.",
        "The state of the usage credits can't be read yet.",
    ),

    "crediti_titolo": ("Crediti d'uso usati su {account}", "Usage credits used on {account}"),
    "crediti_testo": (
        "Il {data} una chiamata della pipeline ha usato i crediti d'uso di questo account, e lo stadio "
        "si è fermato. Accenderli, spegnerli o ricaricarli resta tuo.",
        "On {data} a pipeline call used this account's usage credits, and the step stopped. Turning "
        "them on or off, or topping them up, is up to you.",
    ),
    "crediti_testo_senza_data": (
        "Una chiamata della pipeline ha usato i crediti d'uso di questo account, e lo stadio "
        "si è fermato. Accenderli, spegnerli o ricaricarli resta tuo.",
        "A pipeline call used this account's usage credits, and the step stopped. Turning "
        "them on or off, or topping them up, is up to you.",
    ),
    "crediti_tipo": ("Crediti d'uso", "Usage credits"),
    "vedi": ("Vedi", "See"),

    "quota_misura": (
        "{stadio}, {punti} punti di quota per {documenti} documenti",
        "{stadio}, {punti} quota points for {documenti} documents",
    ),
    "quota_base": (
        "Una misura sola, del 2 dicembre, sulle sole riunioni, con Sonnet e quattro chiamate insieme. Un "
        "punto è l'uno per cento della settimana di un abbonamento.",
        "One measurement, from December 2, on meetings only, with Sonnet and four calls at a time. A "
        "point is one percent of a subscription's week.",
    ),
    "quota_arretrato": (
        "Per l'arretrato non c'è una cifra. Manca la misura dei token, e l'arretrato è quasi tutto "
        "Drive, che le due misure non contano.",
        "There's no figure for the backlog. The token measurement is missing, and the backlog is "
        "almost all Drive, which the two measurements don't cover.",
    ),
}
STADI_COI_MODELLI = scegli(_STADI_COI_MODELLI)












SEZIONI_SOLO_EDIZIONE: dict[str, str] = {}




_PAROLE_DEL_MOTORE = ("sb_progetti_parole.py",)


def _parole_aggiunte() -> list:
    ""

    import glob as _glob
    import importlib.util as _iu

    cartella = _os.path.dirname(_os.path.abspath(globals().get("__file__") or "sb_parole.py"))
    out = []
    del_motore = [_os.path.join(cartella, n) for n in _PAROLE_DEL_MOTORE]
    for percorso in [p for p in del_motore if _os.path.isfile(p)] + sorted(
        _glob.glob(_os.path.join(cartella, "sb_parole_*.py"))
    ):
        nome = _os.path.splitext(_os.path.basename(percorso))[0]
        spec = _iu.spec_from_file_location(nome, percorso)
        modulo = _iu.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        out.append(modulo)
    return out + _parole_personali(cartella)




_PAROLE_GUASTE: list[dict] = []
_PAROLE_SALTATE: list = []

_PAROLE_PERSONALI: list = []


def _parole_personali(cartella: str) -> list:
    ""


    import importlib.util as _iu

    try:
        spec = _iu.spec_from_file_location("sb_personal", _os.path.join(cartella, "sb_personal.py"))
        posto = _iu.module_from_spec(spec)
        spec.loader.exec_module(posto)
        suoi, saltati = posto.personali("sb_parole_*.py", cartella)
    except Exception:  # noqa: BLE001 -- without the personal-folder file, only the modules next to this file

        return []
    _PAROLE_SALTATE.extend(saltati)
    out = []
    for percorso in suoi:
        try:
            #: what the module prints while it loads goes to stderr, not in front of the JSON
            with posto.zitto():
                spec = _iu.spec_from_file_location(percorso.stem, percorso)
                modulo = _iu.module_from_spec(spec)
                spec.loader.exec_module(modulo)
            #: its words are read here, inside the try: a module that declares them wrong (a name in `NOMI` that
            #: isn't there, `SEZIONI` that isn't a dict) is skipped here and doesn't bring the merge down
            for nome in getattr(modulo, "NOMI", ()):
                getattr(modulo, nome)
            dict(getattr(modulo, "SEZIONI", {}))
            dict(getattr(modulo, "SEZIONI_SOLO_EDIZIONE", {}))
            out.append(modulo)
            _PAROLE_PERSONALI.append((modulo, posto))
        except (Exception, SystemExit) as e:  # noqa: BLE001 -- a broken personal module doesn't stop the words

            _PAROLE_GUASTE.append(posto.guasto(percorso, "parole", "carica", e))
    return out


def _con_le_sezioni(sezioni: dict, nuove: dict, prima_di: str | None) -> dict:
    ""
    if not nuove:
        return sezioni
    out: dict = {}
    for k, v in sezioni.items():
        if k == prima_di:
            out.update(nuove)
        out[k] = v
    for k, v in nuove.items():
        out.setdefault(k, v)
    return out


def _unisci_parole_aggiunte() -> None:
    g = globals()
    for modulo in _parole_aggiunte():
        posto = next((p for m, p in _PAROLE_PERSONALI if m is modulo), None)
        if posto is not None:
            _unisci_personale(modulo, posto, g)
            continue
        for nome in getattr(modulo, "NOMI", ()):
            g[nome] = getattr(modulo, nome)
        g["SEZIONI"] = _con_le_sezioni(
            g["SEZIONI"], getattr(modulo, "SEZIONI", {}), getattr(modulo, "SEZIONI_PRIMA_DI", None)
        )
        SEZIONI_SOLO_EDIZIONE.update(getattr(modulo, "SEZIONI_SOLO_EDIZIONE", {}))


def _unisci_personale(modulo, posto, g: dict) -> None:
    ""



    import builtins as _builtins


    nomi_gia = [n for n in getattr(modulo, "NOMI", ()) if n in g or hasattr(_builtins, n)]
    for nome in getattr(modulo, "NOMI", ()):
        if nome not in nomi_gia:
            g[nome] = getattr(modulo, nome)
    sezioni = dict(getattr(modulo, "SEZIONI", {}))
    sezioni_gia = [k for k in sezioni if k in g["SEZIONI"]]

    sue = {k: v for k, v in sezioni.items() if k not in g["SEZIONI"]}
    g["SEZIONI"] = _con_le_sezioni(g["SEZIONI"], sue, getattr(modulo, "SEZIONI_PRIMA_DI", None))
    solo = dict(getattr(modulo, "SEZIONI_SOLO_EDIZIONE", {}))


    righe = [k for k in solo if k not in sue]
    for chiave, riga in solo.items():
        if chiave in sue:
            SEZIONI_SOLO_EDIZIONE.setdefault(chiave, riga)
    if nomi_gia or sezioni_gia or righe:
        _PAROLE_GUASTE.append(
            posto.guasto(
                modulo.__file__, "parole", "parole", nomi=nomi_gia, sezioni=sezioni_gia, righe=righe
            )
        )


_unisci_parole_aggiunte()





_NOTIFICHE: Coppie = {
    "fase_titolo": ("Fase {fase} chiusa", "{fase} phase closed"),
    "fase_corpo": ("{n} step su {m} chiusi finora.", "{n} of {m} steps closed so far."),
    "fase_corpo_manca": (
        "{n} step su {m} chiusi finora, ne mancano {k}.",
        "{n} of {m} steps closed so far, {k} to go.",
    ),
    "meta_titolo": ("{run} è a metà", "{run} is halfway"),
    "meta_corpo": (
        "{n} step su {m} chiusi, partito {quando}.",
        "{n} of {m} steps closed, started {quando}.",
    ),
    "fermo_titolo_1": ("{step} non ha chiuso", "{step} didn't close"),
    "fermo_titolo_n": ("{n} step non hanno chiuso", "{n} steps didn't close"),
    "fermo_corpo": ("{causa} Il run va avanti.", "{causa} The run goes on."),
    "fermo_corpo_n": ("{elenco}. Il run va avanti.", "{elenco}. The run goes on."),
    "va_avanti": ("Il run va avanti.", "The run goes on."),
    "e": ("e", "and"),
    "e_altri": ("e altri {n}", "and {n} more"),
}
NOTIFICHE_IT: dict[str, str] = scegli(_NOTIFICHE, "it")
NOTIFICHE_EN: dict[str, str] = scegli(_NOTIFICHE, "en")


_MODIFICHE: Coppie = {
    "titolo": ("Modifiche", "Changes"),
    "menu": (f"Modifiche in {_SIGLA}…", f"Changes in {_SIGLA}…"),
    "sottotitolo": (
        f"Che cosa è cambiato in {_SIGLA}, dall'ultima versione in giù.",
        f"What changed in {_SIGLA}, newest first.",
    ),
    "nuove": ("Da quando l'hai aperta l'ultima volta", "Since you last opened it"),
    "prima": ("Prima", "Earlier"),
    "vuoto": ("Non ci sono ancora modifiche scritte.", "No changes written yet."),
    "chiudi": ("Chiudi", "Close"),
    "versione": ("Versione {versione}, {data}", "Version {versione}, {data}"),
    "senza_versione": ("Non ancora in una versione", "Not in a version yet"),
    "canale_app": "App",
    "canale_motore": ("Motore", "Engine"),
    "tipo_nuovo": ("Nuovo", "New"),
    "tipo_cambiato": ("Cambiato", "Changed"),
    "tipo_sistemato": ("Sistemato", "Fixed"),
    "tipo_tolto": ("Tolto", "Removed"),
}
MODIFICHE_IT: dict[str, str] = scegli(_MODIFICHE, "it")
MODIFICHE_EN: dict[str, str] = scegli(_MODIFICHE, "en")
NOTIFICHE = NOTIFICHE_EN if inglese() else NOTIFICHE_IT
MODIFICHE = scegli(_MODIFICHE)




_CONTROLLI: Coppie = {
    "riga_niente": ("Controllata alle {ora}, niente di nuovo", "Checked at {ora}, nothing new"),
    "riga_nuovi": ("Controllata alle {ora}, {n} nuovi", "Checked at {ora}, {n} new"),
    "riga_uno": ("Controllata alle {ora}, 1 nuovo", "Checked at {ora}, 1 new"),
    "riga_giorno_niente": (
        "Controllata il {data}, niente di nuovo",
        "Checked on {data}, nothing new",
    ),
    "riga_giorno_nuovi": ("Controllata il {data}, {n} nuovi", "Checked on {data}, {n} new"),
    "riga_giorno_uno": ("Controllata il {data}, 1 nuovo", "Checked on {data}, 1 new"),


    "riga_del_nuovo": (
        "Controllata alle {ora}, c'è del nuovo",
        "Checked at {ora}, there's something new",
    ),
    "riga_giorno_del_nuovo": (
        "Controllata il {data}, c'è del nuovo",
        "Checked on {data}, there's something new",
    ),
    "riga_mai": ("Non ancora controllata", "Not checked yet"),
    "ultimo": ("Ultimo controllo", "Last check"),
    "prossimo": ("Prossimo controllo", "Next check"),
    "letti": (
        "Letti fin dentro i dati, il resto arriva col prossimo full run",
        "Read into the data, the rest comes with the next full run",
    ),
    "sezione": ("Controlli automatici", "Automatic checks"),
    "sezione_aiuto": (
        f"Mentre {_SIGLA} è aperta guarda se posta, calendario, Slack e ClickUp hanno del nuovo, ogni pochi minuti al ritmo di "
        "ogni fonte, e lo scarica.",
        f"While {_SIGLA} is open it looks for anything new in mail, calendar, Slack and ClickUp every few minutes, at each "
        "source's pace, and downloads it.",
    ),
    "interruttore": (f"Controlla mentre {_SIGLA} è aperta", f"Check while {_SIGLA} is open"),


    "dove": (
        f"Girano su questo Mac, mentre {_SIGLA} è aperta, anche con la finestra chiusa.",
        f"They run on this Mac while {_SIGLA} is open, even with the window closed.",
    ),
    "fascia": ("Dalle / alle", "From / until"),
    "notte": ("Di notte, ogni", "At night, every"),
    "mai": ("mai", "never"),
    "minuti": ("minuti", "minutes"),
    "ore": ("ore", "hours"),
    "per_fonte": ("Per fonte", "By source"),
    "spenti": ("Controlli spenti", "Checks off"),
    "coda_accesi": ("controlli accesi, prossimo alle {ora}", "checks on, next at {ora}"),
    "fermo_titolo": (
        "Il controllo {di_fonte} non riesce da {n} volte",
        "The {di_fonte} check has failed {n} times in a row",
    ),
    "fermo_testo": (
        "Non riesce dal {data}, l'ultima volta perché {motivo}.",
        "Failing since {data}, last time because {motivo}.",
    ),
    "vedi": ("Vedi", "See"),
    "nota_niente_di_nuovo": ("niente di nuovo", "nothing new"),
    "nota_nuovi": ("scaricati i nuovi", "new items downloaded"),
    "nota_primo_giro": (
        "primo controllo, segnato il punto di partenza",
        "first check, starting point saved",
    ),
    "nota_aspetta_run": ("in pausa, gira un run", "paused, a run is going"),
    "nota_rilettura": ("in pausa, si rilegge", "paused, data is being reread"),
    "nota_occupata": (
        "in pausa, la fonte si sta già scaricando",
        "paused, the source is already downloading",
    ),
    "nota_memoria": ("in pausa, poca memoria libera", "paused, little free memory"),
    "nota_cursore_scaduto": (
        "il punto di partenza era troppo vecchio, è ripartito dalla data",
        "the starting point was too old, it started again from the date",
    ),
    "nota_accesso_scaduto": ("l'accesso alla fonte è scaduto", "access to the source has expired"),
    "nota_limite": ("la fonte ha detto di rallentare", "the source asked to slow down"),
    "nota_rete": ("in pausa, manca la rete", "paused, no network"),
    "nota_errore": ("non riuscito", "didn't work"),
    "nota_spenti": ("controlli spenti", "checks off"),
    "stato_attivo": ("Acceso", "On"),
    "stato_parziale": ("Acceso, l'ultimo non è riuscito", "On, the last one didn't work"),
    "stato_spento": ("Spento", "Off"),
    "stato_non esiste": ("Nessun controllo", "No check"),
    "motivo_accesso_scaduto": (
        "l'accesso alla fonte è scaduto",
        "access to the source has expired",
    ),
    "motivo_limite": ("la fonte ha chiesto di rallentare", "the source asked to slow down"),
    "motivo_errore": ("la chiamata non è riuscita", "the call didn't work"),
    "motivo_manca_il_cursore": (
        "manca il punto di partenza, lo mette il prossimo full run",
        "the starting point is missing, the next full run sets it",
    ),
    "motivo_scarico_non_chiuso": ("lo scarico non si è chiuso", "the download didn't finish"),
}
CONTROLLI: dict[str, str] = scegli(_CONTROLLI)

_CONTROLLI_DI_FONTE: Coppie = {
    "email": ("della posta", "mail"),
    "calendar": ("del calendario", "calendar"),
    "slack": ("di Slack", "Slack"),
    "clickup": ("di ClickUp", "ClickUp"),
}
CONTROLLI_DI_FONTE: dict[str, str] = scegli(_CONTROLLI_DI_FONTE)

_CONTROLLI_SOGLIE: Coppie = {
    "acceso": (f"Controlla mentre {_SIGLA} è aperta", f"Check while {_SIGLA} is open"),
    "dalle": ("Dalle", "From"),
    "alle": ("Alle", "Until"),
    "di_notte": ("Di notte, ogni", "At night, every"),
    "ogni_email": ("Posta", "Mail"),
    "ogni_calendar": ("Calendario", "Calendar"),
    "ogni_slack": "Slack",
    "ogni_clickup": "ClickUp",
}
CONTROLLI_SOGLIE: dict[str, str] = scegli(_CONTROLLI_SOGLIE)

_FONTI_PAGINA: Coppie = {
    "titolo": ("Fonti", "Sources"),
    "sottotitolo": (
        "{ok} su {vive} aggiornate, {tutte} in tutto",
        "{ok} of {vive} up to date, {tutte} in all",
    ),
}
FONTI_PAGINA: dict[str, str] = scegli(_FONTI_PAGINA)
_AVVISI_TIPO_CONTROLLO_FERMO: Coppie = {
    "valore": ("Un controllo automatico che non riesce", "An automatic check that keeps failing")
}
AVVISI["tipo_controllo_fermo"] = scegli(_AVVISI_TIPO_CONTROLLO_FERMO)["valore"]









_PAGINA_RUN: Coppie = {

    "riga_fatto": ("Fatto", "Done"),
    "riga_fermo": ("Fermo", "Stopped"),
    "riga_prossimo": ("Prossimo run", "Next run"),

    "conti_fatti": ("{a} su {b} fonti, {c} step su {d}.", "{a} of {b} sources, {c} of {d} steps."),
    "conti_fatti_1": ("{a} su 1 fonte, {c} step su {d}.", "{a} of 1 source, {c} of {d} steps."),
    "conti_fatti_fonti": ("{a} su {b} fonti.", "{a} of {b} sources."),
    "conti_fatti_fonti_1": ("{a} su 1 fonte.", "{a} of 1 source."),
    "destra": ("{nome} · dalle {ora}", "{nome} · from {ora}"),
    "destra_giorno": ("{nome} · {giorno}, dalle {ora}", "{nome} · {giorno}, from {ora}"),

    "barra_nome": ("Le sette fasi del run", "The seven phases of the run"),
    "tratto_non_chiuso": ("non chiusa", "not closed"),

    "tratto_non_chiusi": ("{n} su {totale} non chiusi", "{n} of {totale} not closed"),
    "tratto_fonti_non_chiuse": (
        "{n} su {totale} fonti non chiuse",
        "{n} of {totale} sources not closed",
    ),

    "tratto_fuori": ("saltata", "skipped"),
    "tratto_verso": "~{ora}",

    "tratto_verso_giorno": "~{giorno} {ora}",
    "tratto_ora_giorno": "{giorno} {ora}",


    "tratto_si_ferma": ("fino alle {ora}", "until {ora}"),
    "tratto_si_ferma_giorno": ("fino a {giorno} {ora}", "until {giorno} {ora}"),
    "tratto_entro": ("entro le {ora}", "by {ora}"),
    "tratto_entro_giorno": ("entro {giorno} {ora}", "by {giorno} {ora}"),
    "aiuto_scadenza": (
        "La catena ferma gli stadi coi modelli alle {ora}, i testi rimasti vanno al run dopo.",
        "The chain stops the model steps at {ora}, the texts left go to the next run.",
    ),
    "aiuto_scadenza_giorno": (
        "La catena ferma gli stadi coi modelli {giorno} alle {ora}, i testi rimasti vanno al run dopo.",
        "The chain stops the model steps {giorno} at {ora}, the texts left go to the next run.",
    ),

    "aiuto_dal_ritmo": (
        "{nome} al ritmo dell'ultima ora finisce verso le {ora}.",
        "{nome} at the pace of the last hour ends around {ora}.",
    ),
    "aiuto_dal_ritmo_giorno": (
        "{nome} al ritmo dell'ultima ora finisce {giorno} verso le {ora}.",
        "{nome} at the pace of the last hour ends {giorno} around {ora}.",
    ),

    "aiuto_dal_ritmo_oltre": (
        "{nome} al ritmo dell'ultima ora finirebbe verso le {ora}, la catena la ferma prima.",
        "{nome} at the pace of the last hour would end around {ora}, the chain stops it before.",
    ),
    "aiuto_dal_ritmo_oltre_giorno": (
        "{nome} al ritmo dell'ultima ora finirebbe {giorno} verso le {ora}, la catena la ferma prima.",
        "{nome} at the pace of the last hour would end {giorno} around {ora}, the chain stops it before.",
    ),

    "aiuto_dal_ritmo_finora": (
        "{nome} al ritmo tenuto finora finisce verso le {ora}.",
        "{nome} at its pace so far ends around {ora}.",
    ),
    "aiuto_dal_ritmo_finora_giorno": (
        "{nome} al ritmo tenuto finora finisce {giorno} verso le {ora}.",
        "{nome} at its pace so far ends {giorno} around {ora}.",
    ),
    "aiuto_dal_ritmo_finora_oltre": (
        "{nome} al ritmo tenuto finora finirebbe verso le {ora}, la catena la ferma prima.",
        "{nome} at its pace so far would end around {ora}, the chain stops it before.",
    ),
    "aiuto_dal_ritmo_finora_oltre_giorno": (
        "{nome} al ritmo tenuto finora finirebbe {giorno} verso le {ora}, la catena la ferma prima.",
        "{nome} at its pace so far would end {giorno} around {ora}, the chain stops it before.",
    ),
    "aiuto_poi": ("Dopo parte {nomi}, fino alla fermata.", "Then {nomi} starts, until the stop."),

    "aiuto_fermo": (
        "{nome} non riceve risposte dalle {ora}.",
        "{nome} has received no answers since {ora}.",
    ),
    "aiuto_fermo_giorno": (
        "{nome} non riceve risposte dalle {ora}, {giorno}.",
        "{nome} has received no answers since {ora}, {giorno}.",
    ),
    "aiuto_poi_tanti": (
        "Dopo partono {nomi}, fino alla fermata.",
        "Then {nomi} start, until the stop.",
    ),
    "aiuto_poi_libero": ("Dopo parte {nomi}.", "Then {nomi} starts."),
    "aiuto_poi_libero_tanti": ("Dopo partono {nomi}.", "Then {nomi} start."),
    "aiuto_entro": (
        "È l'ora al più tardi, gli stadi coi modelli possono finire prima.",
        "This is the latest time, the model steps can end sooner.",
    ),
    "tratto_adesso": ("adesso", "now"),
    "stato_fatto": ("fatta", "done"),
    "stato_non_chiuso": ("non chiusa", "not closed"),
    "stato_saltato": ("saltata in questo run", "skipped in this run"),
    "stato_da_fare": ("da fare", "to do"),
    "stato_in_corso": ("in corso", "in progress"),
    "aiuto_tratto": "{nome}, {stato}.",
    "aiuto_tratto_durata": "{nome}, {stato}, {durata}.",
    "aiuto_conto": ("{chiusi} su {totale} step chiusi.", "{chiusi} of {totale} steps closed."),
    "aiuto_conto_fonti": (
        "{chiusi} su {totale} fonti chiuse.",
        "{chiusi} of {totale} sources closed.",
    ),
    "fine_run": ("finisce verso le {ora}", "ends around {ora}"),
    "fine_run_giorno": ("finisce {giorno} verso le {ora}", "ends {giorno} around {ora}"),



    "fine_run_scadenza": (
        "finisce entro le {ora}, i testi rimasti vanno al run dopo",
        "ends by {ora}, the texts left go to the next run",
    ),
    "fine_run_scadenza_giorno": (
        "finisce entro {giorno} alle {ora}, i testi rimasti vanno al run dopo",
        "ends by {giorno} at {ora}, the texts left go to the next run",
    ),

    "corsie_titolo": ("Corsie dello scarico", "Download lanes"),
    "corsie_insieme": ("{n} insieme", "{n} together"),
    "corsie_fine": ("lo scarico finisce verso le {ora}", "download ends around {ora}"),
    "corsie_fine_giorno": (
        "lo scarico finisce {giorno} verso le {ora}",
        "download ends {giorno} around {ora}",
    ),
    "corsia_piu": ("{perno} e altre {n}", "{perno} and {n} more"),
    "corsia_adesso": ("adesso {nome}", "now {nome}"),
    "corsia_fine": ("finisce ~{ora}", "ends ~{ora}"),
    "corsia_fine_giorno": ("finisce ~{giorno} {ora}", "ends ~{giorno} {ora}"),
    "corsia_finita": ("finita", "done"),
    "corsia_attesa": ("in attesa", "waiting"),
    "corsia_aiuto": ("{fatti} fatti su {totale}.", "{fatti} of {totale} done."),
    "corsia_decide": (
        "È la corsia più lunga, decide quando finisce lo scarico.",
        "The longest lane, it decides when the download ends.",
    ),

    "niente_di_nuovo": ("niente di nuovo", "nothing new"),
    "niente_di_nuovo_aiuto": (
        "Dal run di prima non è cambiato niente, quindi non ha rifatto il lavoro.",
        "Nothing changed since the last run, so it didn't redo the work.",
    ),
    "lavoro_su": ("{n} {unita} {participio} su {m}", "{n} of {m} {unita} {participio}"),
    "lavoro_solo": "{n} {unita}",
    "da_riprendere": ("{n} {cosa} al prossimo run", "{n} {cosa} for the next run"),
    "ripresi": "{n} {cosa} {riprovati}",

    "foglio_titolo": "Full run",
    "foglio_sottotitolo": (
        "Scarica le fonti, le legge, unisce, legge i testi coi modelli e aggiorna il cervello.",
        "Downloads the sources, reads them, merges, reads the texts with the models and updates "
        "the brain.",
    ),
    "foglio_circa": ("Circa {durata}", "About {durata}"),
    "foglio_almeno": ("Almeno {durata}", "At least {durata}"),
    "foglio_fine": ("finisce verso le {ora}", "ends around {ora}"),
    "foglio_fine_giorno": ("finisce {giorno} verso le {ora}", "ends {giorno} around {ora}"),
    "foglio_misura_1": ("1 misura", "1 measure"),
    "foglio_misure_n": ("{n} misure", "{n} measures"),
    "foglio_mai": ("mai misurato", "never measured"),
    "foglio_mai_aiuto": (
        "Mai misurato, il primo run lo misura.",
        "Never measured, the first run measures it.",
    ),
    "foglio_poche_aiuto": (
        "Meno di tre misure, la cifra può spostarsi.",
        "Fewer than three measures, the figure can move.",
    ),
    "foglio_piu_mai_1": ("più 1 step mai misurato", "plus 1 step never measured"),
    "foglio_piu_mai_n": ("più {n} step mai misurati", "plus {n} steps never measured"),
    "foglio_documenti": ("{n} documenti", "{n} documents"),
    "foglio_quota": (
        "{a}-{b}% della settimana di un abbonamento",
        "{a}-{b}% of one subscription's week",
    ),
    "foglio_quota_mai": ("la quota si misura al primo run", "quota measured on the first run"),
    "foglio_fuori_titolo": ("Restano fuori da questo run", "Left out of this run"),
    "foglio_arretrato": (
        "{n} testi più vecchi restano fuori. Si leggono a parte, quando lo scegli tu.",
        "{n} older texts stay out. They are read separately, when you choose.",
    ),
    "foglio_profondi": (
        "{nome}, che per ora resta fuori dal run.",
        "{nome}, which stays out of the run for now.",
    ),
    "foglio_a_mano_1": ("La fonte a mano, {nomi}.", "The manual source, {nomi}."),
    "foglio_a_mano_n": ("Le {n} fonti a mano, {nomi}.", "The {n} manual sources, {nomi}."),
    "foglio_fuori_stadio": "{nome}.",
    "foglio_senza_abbonamento": (
        "Nessun abbonamento è libero adesso. Gli stadi coi modelli aspettano il prossimo run, il "
        "resto va avanti.",
        "No subscription is free right now. The model steps will wait for the next run, "
        "the rest goes on.",
    ),
    "foglio_senza_modelli": ("senza gli stadi coi modelli", "without the model steps"),
    "foglio_avvia": ("Avvia il full run", "Start the full run"),
    "foglio_annulla": ("Annulla", "Cancel"),
    "foglio_mostra_step": ("Mostra gli step", "Show the steps"),
    "foglio_nascondi_step": ("Nascondi gli step", "Hide the steps"),
    "foglio_conferma_titolo": ("Avvio il full run?", "Start the full run?"),
    "foglio_conferma_messaggio": (
        "Legge anche i testi coi modelli, sugli abbonamenti, circa il {a}-{b}% della "
        "settimana di un abbonamento."
        if _SUGLI_ABBONAMENTI
        else "It also reads the texts with the models, paid with your API key.",
        "It also reads the texts with the models, using your subscriptions, about {a} to "
        "{b}% of one subscription's week."
        if _SUGLI_ABBONAMENTI
        else "It also reads the texts with the models, paid with your API key.",
    ),
    "foglio_conferma_messaggio_senza": (
        "Legge anche i testi coi modelli, sugli abbonamenti."
        if _SUGLI_ABBONAMENTI
        else "It also reads the texts with the models, paid with your API key.",
        "It also reads the texts with the models, using your subscriptions."
        if _SUGLI_ABBONAMENTI
        else "It also reads the texts with the models, paid with your API key.",
    ),
    "foglio_conferma_si": ("Sì, avvia", "Yes, start"),
    "foglio_nessuna_stima": (
        "La stima non c'è ancora. Il primo run misura ogni step.",
        "There is no estimate yet. The first run measures every step.",
    ),
}
PAGINA_RUN: dict[str, str] = scegli(_PAGINA_RUN)


_UNITA_LAVORO: Coppie = {
    "file": ("file", ("file", "files"), ("cambiato", "changed"), ("cambiati", "changed")),
    "messaggio": (
        ("messaggio", "message"),
        ("messaggi", "messages"),
        ("cambiato", "changed"),
        ("cambiati", "changed"),
    ),
    "task": ("task", ("task", "tasks"), ("cambiata", "changed"), ("cambiate", "changed")),
    "pezzo": (
        ("pezzo di testo nuovo", "new text piece"),
        ("pezzi di testo nuovi", "new text pieces"),
        "",
        "",
    ),
    "documento": (
        ("documento", "document"),
        ("documenti", "documents"),
        ("cambiato", "changed"),
        ("cambiati", "changed"),
    ),
    "riga": (("riga", "row"), ("righe", "rows"), ("cambiata", "changed"), ("cambiate", "changed")),
    "scheda": (
        ("scheda", "card"),
        ("schede", "cards"),
        ("cambiata", "changed"),
        ("cambiate", "changed"),
    ),
    "elemento": (
        ("elemento", "item"),
        ("elementi", "items"),
        ("cambiato", "changed"),
        ("cambiati", "changed"),
    ),
}
UNITA_LAVORO: dict[str, tuple[str, str, str, str]] = scegli(_UNITA_LAVORO)


_RIPRESE: Coppie = {
    "gdrive": (
        ("cartella condivisa", "shared folder"),
        ("cartelle condivise", "shared folders"),
        ("riprovata", "retried"),
        ("riprovate", "retried"),
    ),
    "email": (
        ("messaggio", "message"),
        ("messaggi", "messages"),
        ("riprovato", "retried"),
        ("riprovati", "retried"),
    ),
    "": (
        ("elemento", "item"),
        ("elementi", "items"),
        ("riprovato", "retried"),
        ("riprovati", "retried"),
    ),
}
RIPRESE: dict[str, tuple[str, str, str, str]] = scegli(_RIPRESE)


_CONTI_NOMI: Coppie = {
    "stadi": (
        ("Step della catena", "Chain steps"),
        (
            "Gli step che la pipeline fa uno dopo l'altro, dalla lettura al grafo.",
            "The steps the pipeline runs one after another, from reading to the graph.",
        ),
    ),
    "fasi": (
        ("Fasi", "Phases"),
        (
            "I gruppi di step che vedi in Pipeline, nell'ordine in cui girano.",
            "The groups of steps you see in Pipeline, in the order they run.",
        ),
    ),
    "passi_scarico": (
        ("Passi dello scarico", "Download steps"),
        (
            "I passi che portano i dati delle fonti sul Mac, dentro lo step 1.",
            "The steps that bring the sources' data onto the Mac, inside step 1.",
        ),
    ),
    "fonti_scarico": (
        ("Fonti automatiche", "Automatic sources"),
        (
            "Le fonti che lo scarico porta da solo a ogni full run.",
            "The sources the download brings on its own at every full run.",
        ),
    ),
    "fonti_a_mano": (
        ("Fonti a mano", "Manual sources"),
        (
            "Le fonti fuori dallo scarico, che porti tu.",
            "The sources outside the download, which you bring.",
        ),
    ),
    "fonti_a_mano_a_vista": (
        ("Fonti a mano in Fonti", "Manual sources in Sources"),
        (
            "Le fonti che porti tu, come le mostra la pagina Fonti.",
            "The sources you bring yourself, as the Sources page shows them.",
        ),
    ),
    "per_fase": (
        ("Step per fase", "Steps per phase"),
        ("Quanti step ha ogni fase.", "How many steps each phase has."),
    ),
    "corsie": (
        ("Corsie dello scarico", "Download lanes"),
        (
            "Ogni corsia scarica le sue fonti una dopo l'altra, e le corsie vanno insieme.",
            "Each lane downloads its sources one after another, and the lanes run side by side.",
        ),
    ),
}
CONTI_NOMI: dict[str, tuple[str, str]] = scegli(_CONTI_NOMI)








_PAGINE_DATI: Coppie = {
    "modelli_nuovi_titolo": (
        "Testi nuovi, letti nel prossimo full run",
        "New texts, read in the next full run",
    ),
    "modelli_vecchi_titolo": (
        "Testi più vecchi, letti a parte quando lo scegli tu",
        "Older texts, read separately when you choose",
    ),
    "modelli_quota": (
        "Gli stadi coi modelli hanno usato fino al {n}% della settimana di un abbonamento negli ultimi "
        "7 giorni",
        "The model steps used up to {n}% of one subscription's week in the last 7 days",
    ),
    "modelli_quota_apri": ("Apri in {sezione}", "Open in {sezione}"),
    "sezione_controlli": ("Controlli automatici", "Automatic checks"),
    "sezione_modelli": ("Stadi coi modelli", "Model steps"),
    "sezione_run": "Full run",
    "per_fonte": ("Per fonte", "By source"),
}
PAGINE_DATI: dict[str, str] = scegli(_PAGINE_DATI)






_GENERALE: Coppie = {
    "apri_run": ("Apri", "Open"),
    "passato": ("Dal {inizio} al {fine}.", "From {inizio} to {fine}."),
    "era_nascosto": ("Era nascosto.", "It was hidden."),
    "nascosto_il": ("Nascosto il {data}.", "Hidden on {data}."),
    "muto": (
        "Gli avvisi adesso non si leggono. Qui sotto c'è quello che l'app vede da sola.",
        "The alerts can't be read right now. Below is what the app sees on its own.",
    ),
    "nascondi_non_riuscito": (
        "Non sono riuscito a nasconderlo. Riprova fra poco.",
        "I couldn't hide it. Try again in a moment.",
    ),
    "mostra_non_riuscito": (
        "Non sono riuscito a rimetterlo fra gli avvisi. Riprova fra poco.",
        "I couldn't bring it back among the alerts. Try again in a moment.",
    ),
    "aiuto_cella": ("Clic per aprire {sezione}.", "Click to open {sezione}."),
}
GENERALE: dict[str, str] = scegli(_GENERALE)









_PASSO_SALTATO: Coppie = {
    "successo_1": (
        "Finito {quando}, dopo {durata}, con 1 fonte da riprovare al prossimo run.",
        "Finished {quando}, after {durata}, with 1 source to try again at the next run.",
    ),
    "successo_n": (
        "Finito {quando}, dopo {durata}, con {n} fonti da riprovare al prossimo run.",
        "Finished {quando}, after {durata}, with {n} sources to try again at the next run.",
    ),
    "manca_1": (
        "Per {nome} si riprova al prossimo run. {motivo}",
        "{nome} is tried again at the next run. {motivo}",
    ),
    "manca_n": (
        "Per {elenco} si riprova al prossimo run.",
        "{elenco} are tried again at the next run.",
    ),
    "da_fare": (
        "Non c'è niente da fare, ci riprova il prossimo run.",
        "Nothing to do, the next run tries again.",
    ),
    "motivo": (
        "Un altro giro stava usando la stessa fonte.",
        "Another run was using the same source.",
    ),
    "motivi": {
    },
}
PASSO_SALTATO: dict = scegli(_PASSO_SALTATO)
_VOCABOLARIO_SALTATO_SI_RIPROVA: Coppie = {
    "parola": ("saltato, si riprova", "skipped, tries again"),
    "salute": "attenzione",
    "simbolo": "fermato",
    "aiuto": (
        "Il passo non è partito perché un altro giro usava la stessa fonte. Ci riprova il prossimo run.",
        "It didn't start because another run was using the same source. The next run tries again.",
    ),
}
VOCABOLARIO["passo"]["saltato_si_riprova"] = scegli(_VOCABOLARIO_SALTATO_SI_RIPROVA)









_GUARDIE_DEL_RUN: Coppie = {
    "rimesso": (
        "aveva perso {cosa} di quello che c'era prima, rimesso com'era e si rifà al giro dopo",
        "had lost {cosa} of what was there before, put back as it was and redone on the next run",
    ),
    "rimessi": (
        "aveva perso una parte di quello che c'era prima in {n} file, rimessi com'erano e si rifà al giro "
        "dopo",
        "had lost part of what was there before in {n} files, put back as they were and redone on the next "
        "run",
    ),
    "cosa_righe_1": ("1 riga su {prima}", "1 row of {prima}"),
    "cosa_righe_n": ("{n} righe su {prima}", "{n} rows of {prima}"),
    "cosa_voci_1": ("1 voce su {prima}", "1 entry of {prima}"),
    "cosa_voci_n": ("{n} voci su {prima}", "{n} entries of {prima}"),
    "cosa_colonne_1": ("1 colonna", "1 column"),
    "cosa_colonne_n": ("{n} colonne", "{n} columns"),
    "cosa_file_1": ("1 file su {prima}", "1 file of {prima}"),
    "cosa_file_n": ("{n} file su {prima}", "{n} files of {prima}"),
    "cosa_file_spariti_1": "1 file",
    "cosa_file_spariti_n": ("{n} file", "{n} files"),
    "cosa_tutto": ("il file intero", "the whole file"),
    "cosa_parte": ("una parte", "a part"),
    "cosa_e": (" e ", " and "),
    "riprende": ("riprende al giro dopo", "it resumes on the next run"),
    "porta": (
        "avrebbe tolto righe di quello che c'era prima, la scrittura si è fermata e il file è rimasto com'era",
        "would have removed rows of what was there before, the write was stopped and the file stayed as it "
        "was",
    ),
    "porta_riprende": (
        "avrebbe tolto {cosa} di quello che c'era prima, la scrittura si è fermata, il file è "
        "rimasto com'era e si rifà al giro dopo",
        "would have removed {cosa} of what was there before, the write was stopped, the file stayed "
        "as it was and it's redone on the next run",
    ),
    "events": (
        "il registro degli eventi aveva perso righe, rimessa la copia di prima e si rifà al giro dopo",
        "the event log had lost rows, the earlier copy is back and it's redone on the next run",
    ),
    "ripetuta": (
        "perde quello che c'era prima a ogni giro, da {n} giri di fila, si rimette com'era ma lo step va "
        "corretto",
        "loses what was there before on every run, {n} runs in a row, it's put back as it was but the step "
        "needs fixing",
    ),
    "cosa_righe_porta": ("{n} righe su {prima}", "{n} rows of {prima}"),
    "cosa_righe_porta_generico": ("righe", "rows"),
    "rimesso_illeggibile": (
        "aveva lasciato il suo file illeggibile, rimesso com'era e si rifà al giro dopo",
        "had left its file unreadable, put back as it was and redone on the next run",
    ),
    "cosa_svuotate_1": ("i valori di 1 colonna", "the values of 1 column"),
    "cosa_svuotate_n": ("i valori di {n} colonne", "the values of {n} columns"),
    "chiuso_ma": (
        "ha chiuso ma aveva perso righe che non si sono potute rimettere, chi legge il suo lavoro non è "
        "partito",
        "closed but had lost rows that couldn't be put back, the steps that read its work didn't start",
    ),
    "scarico_perdita": (
        "Durante lo scarico il dato di questa fonte ha perso {cosa}.",
        "During the download this source's data lost {cosa}.",
    ),
    "scarico_righe_1": (
        "1 riga in un file, da {prima} a {dopo}",
        "1 row in a file, from {prima} to {dopo}",
    ),
    "scarico_righe_n": (
        "{n} righe in un file, da {prima} a {dopo}",
        "{n} rows in a file, from {prima} to {dopo}",
    ),
    "scarico_colonne_1": ("1 colonna in un file", "1 column in a file"),
    "scarico_colonne_n": ("{n} colonne in un file", "{n} columns in a file"),
    "scarico_file_1": "1 file",
    "scarico_file_n": ("{n} file", "{n} files"),
    "scarico_parte": ("una parte", "a part"),
    "scarico_fuori_regola_1": (
        "Ha chiesto di nuovo 1 {unita} che aveva già, e questa fonte dovrebbe chiedere solo "
        "quello che è nuovo o cambiato.",
        "It asked again for 1 {unita} it already had, and this source should only ask for "
        "what is new or changed.",
    ),
    "scarico_fuori_regola_n": (
        "Ha chiesto di nuovo {n} {unita} che aveva già, e questa fonte dovrebbe chiedere "
        "solo quello che è nuovo o cambiato.",
        "It asked again for {n} {unita} it already had, and this source should only ask for "
        "what is new or changed.",
    ),
    "scarico_fuori_regola_mai_1": (
        "Ha chiesto di nuovo 1 {unita} che aveva già, e questa fonte non dovrebbe "
        "chiedere niente due volte.",
        "It asked again for 1 {unita} it already had, and this source should never ask "
        "for anything twice.",
    ),
    "scarico_fuori_regola_mai_n": (
        "Ha chiesto di nuovo {n} {unita} che aveva già, e questa fonte non dovrebbe "
        "chiedere niente due volte.",
        "It asked again for {n} {unita} it already had, and this source should never ask "
        "for anything twice.",
    ),
    "scarico_fuori_regola_giorno_1": (
        "Ha chiesto di nuovo 1 {unita} che aveva già, e questa fonte rilegge tutto "
        "solo una volta al giorno.",
        "It asked again for 1 {unita} it already had, and this source rereads "
        "everything only once a day.",
    ),
    "scarico_fuori_regola_giorno_n": (
        "Ha chiesto di nuovo {n} {unita} che aveva già, e questa fonte rilegge tutto "
        "solo una volta al giorno.",
        "It asked again for {n} {unita} it already had, and this source rereads "
        "everything only once a day.",
    ),


    "scarico_fuori_regola_tetto_0": (
        "Una parte di questa fonte ha chiesto {giorni} giorni di storia per recuperare "
        "un fermo, oltre il tetto di {tetto} giorni che si concede.",
        "Part of this source asked for {giorni} days of history to recover from a "
        "stop, beyond the {tetto}-day cap it allows itself.",
    ),
    "scarico_fuori_regola_tetto_1": (
        "Una parte di questa fonte ha chiesto {giorni} giorni di storia per recuperare "
        "un fermo, oltre il tetto di {tetto} giorni che si concede. In tutto il giro ha chiesto di nuovo 1 {unita} che "
        "aveva già.",
        "Part of this source asked for {giorni} days of history to recover from a "
        "stop, beyond the {tetto}-day cap it allows itself. Over the whole run it asked again for 1 {unita} it "
        "already had.",
    ),
    "scarico_fuori_regola_tetto_n": (
        "Una parte di questa fonte ha chiesto {giorni} giorni di storia per recuperare "
        "un fermo, oltre il tetto di {tetto} giorni che si concede. In tutto il giro ha chiesto di nuovo {n} {unita} "
        "che aveva già.",
        "Part of this source asked for {giorni} days of history to recover from a "
        "stop, beyond the {tetto}-day cap it allows itself. Over the whole run it asked again for {n} {unita} it "
        "already had.",
    ),
    "ferma_casella_1": (
        "Una casella si è fermata perché il file con la sua posta non si legge. Le altre sono "
        "andate avanti.",
        "A mailbox stopped because the file with its mail can't be read. The others went on.",
    ),
    "ferma_casella_n": (
        "{n} caselle si sono fermate perché il file con la loro posta non si legge. Le altre sono "
        "andate avanti.",
        "{n} mailboxes stopped because the file with their mail can't be read. The others went on.",
    ),
    "ferma_canale_1": (
        "Il canale {nome} si è fermato perché il suo file non si legge. Gli altri sono stati "
        "scaricati.",
        "The channel {nome} stopped because its file can't be read. The others were downloaded.",
    ),
    "ferma_canale_n": (
        "{n} canali si sono fermati perché il loro file non si legge, {nomi}. Gli altri sono stati "
        "scaricati.",
        "{n} channels stopped because their file can't be read, {nomi}. The others were downloaded.",
    ),
    "ferma_diretta_1": (
        "Una conversazione diretta si è fermata perché il suo file non si legge. Le altre sono "
        "state scaricate.",
        "A direct conversation stopped because its file can't be read. The others were downloaded.",
    ),
    "ferma_diretta_n": (
        "{n} conversazioni dirette si sono fermate perché il loro file non si legge. Le altre sono "
        "state scaricate.",
        "{n} direct conversations stopped because their file can't be read. The others were "
        "downloaded.",
    ),
    "ferma_file_1": (
        "Un file di questa fonte non si legge e non si sa di chi è, resta com'è finché non si ripara.",
        "A file of this source can't be read and it isn't known whose it is, it stays as it is until "
        "it's repaired.",
    ),
    "ferma_file_n": (
        "{n} file di questa fonte non si leggono e non si sa di chi sono, restano come sono finché non "
        "si riparano.",
        "{n} files of this source can't be read and it isn't known whose they are, they stay as they "
        "are until they're repaired.",
    ),
    "schede_1": (
        "Dopo la rilettura manca 1 scheda del cervello che c'era nella copia di questo run.",
        "After the reread 1 brain card is missing that was in this run's copy.",
    ),
    "schede_n": (
        "Dopo la rilettura mancano {n} schede del cervello che c'erano nella copia di questo run.",
        "After the reread {n} brain cards are missing that were in this run's copy.",
    ),
}
GUARDIE_DEL_RUN: dict[str, str] = scegli(_GUARDIE_DEL_RUN)


def una_o_piu(parole: dict, chiave: str, totale) -> str:
    ""


    if totale == 1 and f"{chiave}_1" in parole:
        return parole[f"{chiave}_1"]
    return parole[chiave]






import re as _re  # noqa: E402

_ELIDI = _re.compile(r"\b(del|al|dal|nel|sul|Del|Al|Dal|Nel|Sul) (?=(?:1|8|11|8\d|8\d\d)\b)")


def elidi(testo: str) -> str:
    ""
    if inglese():
        return testo
    return _ELIDI.sub(lambda m: m.group(1) + "l'", testo)









_APP: Coppie = {
    "sigla": _NOME_APP.SIGLA,
    "nome_esteso": _NOME_APP.NOME_ESTESO,

    "aiuto": (_NOME_APP.AIUTO_IT, _NOME_APP.AIUTO_EN),

    "versione": ("Versione {versione}", "Version {versione}"),


    "costruita": (", del {quando}", ", built {quando}"),
}
APP_IT: dict[str, str] = scegli(_APP, "it")
APP_EN: dict[str, str] = scegli(_APP, "en")
APP = scegli(_APP)





EDIZIONE: dict[str, str] = {
    k: v
    for k, v in (
        ("spesa", getattr(_NOME_APP, "SPESA", "chiave")),
        ("terminale", getattr(_NOME_APP, "TERMINALE", "")),


        ("programmi_permessi", ", ".join(getattr(_NOME_APP, "PROGRAMMI_PERMESSI", ()))),
    )
    if isinstance(v, str) and v
}


def _chi_misura_i_permessi(e: str) -> str:
    ""


    programmi = EDIZIONE.get("programmi_permessi", "")
    return f"{programmi} {e} {_NOME_APP.SIGLA}" if programmi else _NOME_APP.SIGLA











NOME_NUOVO_ABBONAMENTI = True


if NOME_NUOVO_ABBONAMENTI and "prestiti" in SEZIONI:
    _nome_di_oggi = SEZIONI["prestiti"]["nome"]

    SEZIONI["prestiti"] = {**SEZIONI["prestiti"], "nome": ABBONAMENTI["nome_sezione_proposto"]}  # noqa: F821
    AVVISI["area_abbonamenti"] = SEZIONI["prestiti"]["nome"]
    GUIDA["sezioni"] = GUIDA["sezioni"].replace(_nome_di_oggi, SEZIONI["prestiti"]["nome"])








_PAGINE_DATI_AGGIUNTE_5: Coppie = {
    "mac_sottotitolo": (
        (
            (
                "La memoria, il disco e le regole del Mac."
            ),
            (
                "The Mac's memory, the disk and its rules."
            ),
        )
    ),
    "avvisi_automatismi": (
        "Gli automatismi che ti scrivono ancora stanno in Stato del Mac.",
        "The automations that still write to you are in Mac status.",
    ),
    "soglie_quando": (
        "Drive cambia dal prossimo scarico di Drive, anche lanciato dal terminale. Il guardiano "
        "cambia dal prossimo step, Plaud dal prossimo scarico di Plaud, il rumore e i dati nuovi dalla prossima "
        f"rilettura, l'avviso della firma dalla prossima installazione di {_SIGLA}.",
        "Drive changes from the next Drive download, including one launched from the terminal. "
        "The guardian changes from the next step, Plaud from the next Plaud download, the noise and the new data "
        f"from the next re-read, the signature warning from the next {_SIGLA} install.",
    ),
    "soglie_titolo": ("Regolazioni", "Adjustments"),
}
PAGINE_DATI.update(scegli(_PAGINE_DATI_AGGIUNTE_5))

PAGINE_DATI["modelli_voci_titolo"] = STADI_COI_MODELLI["voci_titolo"]

PAGINE_DATI.update({f"tetto_{k}": v for k, v in K1_TETTI.items()})


PAGINE_DATI["foglio_mostra_step"] = PAGINA_RUN["foglio_mostra_step"]
PAGINE_DATI["foglio_nascondi_step"] = PAGINA_RUN["foglio_nascondi_step"]









_PAGINE_DATI_AGGIUNTE_6: Coppie = {
    "guida_run_unico": (
        f"{RUN['run']['nome']} scarica le fonti, le legge, unisce, legge i testi coi modelli "
        "sugli abbonamenti e aggiorna il cervello. Prima della rilettura fa una copia del cervello. Dalla freccia "
        "accanto gli altri run, "
        f"«{RUN['l0']['nome']}», «{RUN['rileggi']['nome']}», «{RUN['propaga']['nome']}» e "
        f"«{RUN['ricostruisci']['nome']}». Lo scarico va a corsie, base, Slack, ClickUp e Drive insieme, se la "
        "memoria del Mac lo permette. Un run alla volta, e puoi chiudere la finestra, il run va avanti."
        if _SUGLI_ABBONAMENTI
        else f"{RUN['run']['nome']} scarica le fonti, le legge, unisce, legge i testi coi modelli a pagamento e "
        "aggiorna il cervello. Prima della rilettura fa una copia del cervello. Dalla freccia accanto gli altri run, "
        f"«{RUN['l0']['nome']}», «{RUN['rileggi']['nome']}», «{RUN['propaga']['nome']}» e "
        f"«{RUN['ricostruisci']['nome']}». Lo scarico va a corsie, base, Slack, ClickUp e Drive insieme, se la "
        "memoria del Mac lo permette. Un run alla volta, e puoi chiudere la finestra, il run va avanti.",
        f"{RUN['run']['nome']} downloads the sources, reads them, merges, reads the texts with "
        "the models using your subscriptions and updates the brain. Before the re-read it makes a copy of the brain. "
        "The arrow next to it "
        f"has the other runs, “{RUN['l0']['nome']}”, “{RUN['rileggi']['nome']}”, “{RUN['propaga']['nome']}” and "
        f"“{RUN['ricostruisci']['nome']}”. The download runs in lanes, base, Slack, ClickUp and Drive together, if "
        "the Mac's memory allows it. One run at a time, and you can close the window, the run keeps going."
        if _SUGLI_ABBONAMENTI
        else f"{RUN['run']['nome']} downloads the sources, reads them, merges, reads the texts with the paid models "
        "and updates the brain. Before the re-read it makes a copy of the brain. The arrow next to it "
        f"has the other runs, “{RUN['l0']['nome']}”, “{RUN['rileggi']['nome']}”, “{RUN['propaga']['nome']}” and "
        f"“{RUN['ricostruisci']['nome']}”. The download runs in lanes, base, Slack, ClickUp and Drive together, if "
        "the Mac's memory allows it. One run at a time, and you can close the window, the run keeps going.",
    ),
    "tessera_pipeline_aiuto": (
        "Gli step senza i modelli che l'ultima volta hanno chiuso senza errori. Il "
        "cerchio grigio vuol dire che sono arrivati dati nuovi dopo, e la riga sotto dice da quando non girano. "
        "Clic per la Pipeline.",
        "The steps without the models that last time closed without errors. The gray "
        "circle means new data arrived afterward, and the line below says since when they haven't run. Click for "
        "the Pipeline.",
    ),
}
PAGINE_DATI.update(scegli(_PAGINE_DATI_AGGIUNTE_6))





_PAGINE_DATI_RUN_VUOTO_RUN_UNICO: Coppie = {
    "valore": (
        (
            f"Il primo parte da {RUN['run']['nome']}, in alto a destra.",
            f"The first starts from {RUN['run']['nome']}, top right.",
        )
    )
}
PAGINE_DATI["run_vuoto_run_unico"] = scegli(_PAGINE_DATI_RUN_VUOTO_RUN_UNICO)["valore"]





















_PAGINE_DATI_AGGIUNTE_7: Coppie = {
    "fonti_sottotitolo": (
        "{ok} su {n} fonti automatiche aggiornate, {m} a mano, {tutte} in tutto",
        "{ok} of {n} automatic sources up to date, {m} by hand, {tutte} in all",
    ),
    "tessera_fonti_aiuto": (
        "Le fonti automatiche con dati freschi, su quelle che porta lo scarico. Quelle che "
        "porti tu si contano a parte. Clic per vederle una per una.",
        "The automatic sources with fresh data, out of those the download brings. The ones "
        "you bring are counted apart. Click to see them one by one.",
    ),
    "tessera_pipeline_tutti_aiuto": (
        "Gli step della catena che l'ultima volta hanno chiuso senza errori, anche "
        "quelli coi modelli. Il cerchio grigio vuol dire che sono arrivati dati nuovi dopo, e la riga sotto dice "
        "da quando non girano. Clic per la Pipeline.",
        "The steps of the chain that last time closed without errors, the ones "
        "with the models too. The gray circle means new data arrived afterward, and the line below says since "
        "when they haven't run. Click for the Pipeline.",
    ),
    "tessera_modelli_aiuto": (
        "Quanti documenti aspettano gli stadi coi modelli, dall'ultimo conto. Girano "
        "col full run, sugli abbonamenti. Non parte niente da qui. Clic per {nome}."
        if _SUGLI_ABBONAMENTI
        else "Quanti documenti aspettano gli stadi a pagamento, dall'ultimo conto. Girano col full run, a "
        "pagamento con la tua chiave API. Non parte niente da qui. Clic per {nome}.",
        "How many documents wait for the model steps, from the last count. They run "
        "with the full run, using your subscriptions. Nothing starts from here. Click for {nome}."
        if _SUGLI_ABBONAMENTI
        else "How many documents wait for the paid steps, from the last count. They run with the full run, paid "
        "with your API key. Nothing starts from here. Click for {nome}.",
    ),
    "tessera_modelli_aiuto_fuori": (
        "Quanti documenti aspettano i {n} stadi coi modelli, dall'ultimo conto. "
        "{chi_gira} Non parte niente da qui. Clic per {nome}.",
        "How many documents wait for the {n} model steps, from the last count. "
        "{chi_gira} Nothing starts from here. Click for {nome}.",
    ),
    "tessera_modelli_aiuto_fuori_1": (
        "Quanti documenti aspettano lo stadio coi modelli, dall'ultimo conto. "
        "{chi_gira} Non parte niente da qui. Clic per {nome}.",
        "How many documents wait for the model step, from the last count. "
        "{chi_gira} Nothing starts from here. Click for {nome}.",
    ),
    "tessera_modelli_dentro_1": (
        "Uno gira col full run, sugli abbonamenti."
        if _SUGLI_ABBONAMENTI
        else "Uno gira col full run, a pagamento con la tua chiave API.",
        "One of them runs with the full run, using your subscriptions."
        if _SUGLI_ABBONAMENTI
        else "One of them runs with the full run, paid with your API key.",
    ),
    "tessera_modelli_dentro_n": (
        "{dentro} girano col full run, sugli abbonamenti."
        if _SUGLI_ABBONAMENTI
        else "{dentro} girano col full run, a pagamento con la tua chiave API.",
        "{dentro} of them run with the full run, using your subscriptions."
        if _SUGLI_ABBONAMENTI
        else "{dentro} of them run with the full run, paid with your API key.",
    ),
    "tessera_modelli_fuori_1": ("L'altro per ora resta fuori.", "The other one stays out for now."),
    "tessera_modelli_fuori_n": (
        "Gli altri {fuori} per ora restano fuori.",
        "The other {fuori} stay out for now.",
    ),
    "tessera_modelli_nessuno": (
        "Per ora nessuno gira col full run.",
        "None of them runs with the full run for now.",
    ),
    "tessera_modelli_solo_fuori": (
        "Per ora resta fuori dal full run.",
        "It stays out of the full run for now.",
    ),
    "regole_coi_modelli_si": (
        "sì, col full run, sugli abbonamenti"
        if _SUGLI_ABBONAMENTI
        else "sì, solo con la tua conferma della spesa",
        "yes, with the full run, using your subscriptions"
        if _SUGLI_ABBONAMENTI
        else "yes, only with your spend confirmation",
    ),
    "regole_coi_modelli_fuori": (
        "sì, ma per ora resta fuori dal full run",
        "yes, but for now it stays out of the full run",
    ),
    "fonti_mostra": ("Mostra", "Show"),
    "fonti_nascondi": ("Nascondi", "Hide"),
    "fonti_mostra_dettaglio": ("Mostra il dettaglio", "Show the detail"),
    "fonti_dati_del": ("dati del", "data from"),
    "descrizione_scarico_corsie": (
        "Porta sul Mac i dati nuovi delle fonti automatiche, più d'una insieme. "
        "Le {m} a mano restano fuori.",
        "Brings the new data from the automatic sources onto the Mac, several at "
        "a time. The {m} manual ones stay out.",
    ),
}
PAGINE_DATI.update(scegli(_PAGINE_DATI_AGGIUNTE_7))


_APP_IN_INGLESE = inglese()

_PAGINA_RUN_RIGA_NON_CHIUSO: Coppie = {"valore": ("Non chiuso", "Not closed")}
PAGINA_RUN["riga_non_chiuso"] = scegli(_PAGINA_RUN_RIGA_NON_CHIUSO)["valore"]


_PAGINA_RUN_AGGIUNTE_9: Coppie = {
    "livelli_titolo": ("Che cosa ha fatto ogni fase", "What each phase did"),
    "livello_fatto": ("Fatta", "Done"),
    "livello_fermo": ("Ferma", "Stopped"),
    "livello_continua": ("Riprende al prossimo run", "Resumes on the next run"),
    "livello_niente_di_nuovo": ("Niente di nuovo da leggere", "Nothing new to read"),
    "livello_fuori": ("Fuori da questo run", "Out of this run"),
    "livello_conteggio_1": ("1 lavorato in questo run", "1 processed in this run"),
    "livello_conteggio": ("{n} lavorati in questo run", "{n} processed in this run"),
    "fuori_dal_run_1": ("1 fuori dal run", "1 out of the run"),
    "fuori_dal_run_n": ("{n} fuori dal run", "{n} out of the run"),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_9))


_CONTI_NOMI_STEP_RUN: Coppie = {
    "valore": (
        (
            ("Step del run", "Steps in the run"),
            (
                "{n} step, lo scarico e {m} step della catena. Il run lascia fuori {f} dei {c} step.",
                "{n} steps, the download and {m} steps of the chain. The run leaves out {f} of the {c} steps.",
            ),
        )
    )
}
CONTI_NOMI["step_run"] = scegli(_CONTI_NOMI_STEP_RUN)["valore"]




_STEP_RUN_AIUTO_TUTTI: Coppie = {
    "valore": (
        (
            "{n} step, lo scarico e {m} step della catena, tutti nel run.",
            "{n} steps, the download and {m} steps of the chain, all of them in the run.",
        )
    )
}
STEP_RUN_AIUTO_TUTTI = scegli(_STEP_RUN_AIUTO_TUTTI)["valore"]



_MODIFICHE_RIGA: Coppie = {
    "riga": (
        "Aggiornata alla {versione} {quando} · {conto}",
        "Updated to {versione} {quando} · {conto}",
    ),
    "riga_conto_1": ("1 modifica", "1 change"),
    "riga_conto_n": ("{n} modifiche", "{n} changes"),

    "riga_giorno": ("il {data}", "on {data}"),
}
MODIFICHE_RIGA_IT: dict[str, str] = scegli(_MODIFICHE_RIGA, "it")
MODIFICHE_RIGA_EN: dict[str, str] = scegli(_MODIFICHE_RIGA, "en")



_AVVISI_DI_OVERVIEW: Coppie = {
    "cella_nascosto_1": ("1 nascosto", "1 hidden"),
    "passato_lavoro_fallito": ("{nome} non riusciva", "{nome} was failing"),
    "passato_lavoro_non_partito": ("{nome}, il giro non partiva", "{nome}, it wasn't starting"),
    "passato_lavoro_da_guardare": ("{nome} era da guardare", "{nome} needed a look"),
    "passato_lavoro_remoto_fallito": ("{nome} non riusciva", "{nome} was failing"),
    "passato_copie_indietro": ("Le copie di sicurezza erano indietro", "The backups were behind"),
    "passato_backup_serve_te": ("Il backup aveva bisogno di te", "The backup needed you"),
    "passato_backup_nota": ("Il backup aveva una nota", "The backup had a note"),
    "passato_disco_pieno": ("Il disco si stava riempiendo", "The disk was filling up"),
    "passato_memoria_mac": (
        "Un processo usava troppa memoria del Mac",
        "A process was using too much of the Mac's memory",
    ),
    "passato_run_non_finito": ("{nome} non aveva finito", "{nome} didn't finish"),
    "passato_crediti_uso_usati": (
        "{nome} ha usato i crediti d'uso",
        "{nome} used its usage credits",
    ),
    "passato_abbonamento_senza_accesso": (
        "{nome} non riusciva a entrare",
        "{nome} couldn't get in",
    ),
    "passato_programmi_senza_abbonamento": (
        "I programmi erano senza abbonamento",
        "The programs had no subscription",
    ),
    "passato_controllo_fermo": (
        "Il controllo di {nome} non riusciva",
        "The {nome} check was failing",
    ),
}
AVVISI_DI_OVERVIEW_IT: dict[str, str] = scegli(_AVVISI_DI_OVERVIEW, "it")
AVVISI_DI_OVERVIEW_EN: dict[str, str] = scegli(_AVVISI_DI_OVERVIEW, "en")
AVVISI_DI_OVERVIEW = AVVISI_DI_OVERVIEW_EN if inglese() else AVVISI_DI_OVERVIEW_IT



_FOGLIO_RUN_STIMA: Coppie = {
    "nessuna_stima": ("Ancora senza stima", "No estimate yet"),
    "ultimo_run": ("l'ultimo full run è durato {durata}", "the last full run took {durata}"),
}
FOGLIO_RUN_STIMA_IT: dict[str, str] = scegli(_FOGLIO_RUN_STIMA, "it")
FOGLIO_RUN_STIMA_EN: dict[str, str] = scegli(_FOGLIO_RUN_STIMA, "en")
FOGLIO_RUN_STIMA: dict[str, str] = scegli(_FOGLIO_RUN_STIMA)

















_PAGINE_DATI_LINGUA_NOTA: Coppie = {
    "valore": (
        (
            "Con l'app in inglese anche le Regole sono in inglese, e i menu di sistema seguono la lingua del Mac. Quello "
            "che scrivi e salvi tu resta nella lingua in cui è scritto, come le tue parole dietro «Le tue parole» nelle "
            "regole dell'Audio. Le note tecniche nei Dettagli di un errore e quello che scrivono gli agenti sugli spunti di "
            "Inspiration, come lo scope e le domande, restano in italiano.",
            "Rules are in English too, and the system menus follow the Mac's language. What you write and save stays in "
            "the language it was written in, like your words under “Your words” in the Audio rules. The technical notes "
            "in an error's Details and what the agents write on Inspiration items, like the scope and the questions, stay "
            "in Italian.",
        )
    )
}
PAGINE_DATI["lingua_nota"] = scegli(_PAGINE_DATI_LINGUA_NOTA)["valore"]
_STADI_COI_MODELLI_QUOTA_UNITA: Coppie = {
    "valore": (
        "un punto è l'1% della settimana di un abbonamento",
        "a point is 1% of a subscription's week",
    )
}
STADI_COI_MODELLI["quota_unita"] = scegli(_STADI_COI_MODELLI_QUOTA_UNITA)["valore"]






_PAGINE_DATI_AGGIUNTE_8: Coppie = {
    "modelli_documenti": ("{n} documenti", "{n} documents"),
    "modelli_da_contare": ("da contare", "to be counted"),
    "modelli_conto_da_rifare": (
        "L'ultimo conto è di prima che i testi nuovi e i più vecchi si contassero a "
        "parte. Conta di nuovo per dividerli.",
        "The last count is from before new and older texts were counted apart. "
        "Count again to split them.",
    ),
    "tessera_modelli_nota": ("testi nuovi, prossimo full run", "new texts, next full run"),
}
PAGINE_DATI.update(scegli(_PAGINE_DATI_AGGIUNTE_8))


_ESITO_RUN_AGGIUNTE_2: Coppie = {

    "ferma_dipendenti_1": (
        "Si ferma 1 step che legge la sua uscita. Il resto va avanti.",
        "It stops 1 step that reads its output. The rest goes on.",
    ),

    "posizione_fuori": ("Fuori dal run · {fase}", "Out of the run · {fase}"),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_2))











_CONTI_E_QUANDO: Coppie = {
    "nell_ultimo_run": ("nell'ultimo run", "in the last run"),
    "ultimo_tentativo": ("Ultimo tentativo {quando}.", "Last attempt {quando}."),
    "guaste_1": ("1 non riuscita", "1 failed"),
    "guaste_n": ("{n} non riuscite", "{n} failed"),
    "da_guardare_1": ("1 da vedere", "1 to check"),
    "da_guardare_n": ("{n} da vedere", "{n} to check"),
    "scheda_aiuto": (
        "{g} delle {m} cose da sistemare non sono riuscite.",
        "{g} of the {m} things to fix failed.",
    ),
    "scheda_aiuto_una": (
        "1 delle {m} cose da sistemare non è riuscita.",
        "1 of the {m} things to fix failed.",
    ),
    "scheda_aiuto_unica": (
        "L'unica cosa da sistemare non è riuscita.",
        "The one thing to fix failed.",
    ),
    "scheda_aiuto_tutte_2": (
        "Tutte e due le cose da sistemare non sono riuscite.",
        "Both things to fix failed.",
    ),
    "scheda_aiuto_tutte": (
        "Tutte e {m} le cose da sistemare non sono riuscite.",
        "All {m} things to fix failed.",
    ),
    "passi_chiusi_1": ("1 passo chiuso su {n}", "1 of {n} steps closed"),
    "passi_chiusi_n": ("{f} passi chiusi su {n}", "{f} of {n} steps closed"),
    "step_chiusi_1": ("1 step chiuso su {n}", "1 of {n} steps closed"),
    "step_chiusi_n": ("{f} step chiusi su {n}", "{f} of {n} steps closed"),
    "interrotti_1": ("1 interrotto", "1 interrupted"),
    "interrotti_n": ("{i} interrotti", "{i} interrupted"),
    "riga_giro_interrotti": (
        "Scarico, {chiusi}, {interrotti}.",
        "Download, {chiusi}, {interrotti}.",
    ),
    "riga_step_interrotti": "{chiusi}, {interrotti}.",
}
CONTI_E_QUANDO: dict[str, str] = scegli(_CONTI_E_QUANDO)







_RIPARTENZA: Coppie = {
    "spenta": "",
    "niente": "",
    "aspetta_abbonamento": (
        "Gli stadi coi modelli aspettano un abbonamento libero. Ripartono da soli quando uno "
        "torna libero, al più altre {n} volte.",
        "The model steps are waiting for a free subscription. They restart on their own when "
        "one is free again, up to {n} more times.",
    ),
    "aspetta_abbonamento_1": (
        "Gli stadi coi modelli aspettano un abbonamento libero. Ripartono da soli quando uno "
        "torna libero, al più un'altra volta.",
        "The model steps are waiting for a free subscription. They restart on their own "
        "when one is free again, one more time at most.",
    ),
    "aspetta_memoria": (
        "Gli stadi coi modelli aspettano che la memoria del Mac si liberi, poi ripartono da soli.",
        "The model steps are waiting for the Mac's memory to free up, then they restart on their "
        "own.",
    ),
    "aspetta_run_vivo": (
        "Gli stadi coi modelli ripartono da soli quando finisce il run in corso.",
        "The model steps restart on their own when the run in progress finishes.",
    ),
    "aspetta_lancio": (
        "Gli stadi coi modelli non sono ripartiti. Si riprova fra qualche minuto.",
        "The model steps didn't restart. It tries again in a few minutes.",
    ),
    "lanciata": (
        "Un abbonamento è tornato libero e gli stadi coi modelli sono ripartiti alle {ora}.",
        "A subscription is free again and the model steps restarted at {ora}.",
    ),
    "in_corso": (
        "Un abbonamento è tornato libero e gli stadi coi modelli sono ripartiti alle {ora}.",
        "A subscription is free again and the model steps restarted at {ora}.",
    ),
    "finita": (
        "Gli stadi coi modelli sono ripartiti con un abbonamento libero e hanno chiuso.",
        "The model steps restarted with a free subscription and closed.",
    ),
    "tetto": (
        "Gli stadi coi modelli sono ripartiti {tetto} volte e aspettano ancora. Riprendono col prossimo full "
        "run.",
        "The model steps restarted {tetto} times and are still waiting. They pick up with the next full "
        "run.",
    ),
    "scaduta": (
        "Dalla fine del full run è passato più di un giorno. Gli stadi coi modelli riprendono col prossimo.",
        "More than a day has passed since the full run ended. The model steps pick up with the next one.",
    ),
    "fermata": (
        "La ripartenza è stata fermata. Gli stadi coi modelli riprendono col prossimo full run.",
        "The restart was stopped. The model steps pick up with the next full run.",
    ),
    "nome_run": (
        "Full run, ripreso con un abbonamento libero",
        "Full run, resumed with a free subscription",
    ),
}
RIPARTENZA: dict[str, str] = scegli(_RIPARTENZA)


_ESITO_RUN_AGGIUNTE_3: Coppie = {
    "ripartito": (
        "Gli stadi coi modelli sono ripartiti alle {ora} con un abbonamento libero e hanno chiuso.",
        "The model steps restarted at {ora} with a free subscription and closed.",
    ),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_3))
_CAPSULA_AGGIUNTE: Coppie = {

    "ripartito": (
        "stadi coi modelli ripartiti alle {ora} e chiusi",
        "model steps restarted at {ora} and closed",
    ),
}
CAPSULA.update(scegli(_CAPSULA_AGGIUNTE))

_AVVISI_TIPO_RESET_GRATIS_SCADE: Coppie = {
    "valore": (("Un reset gratis che sta per scadere", "A free reset about to expire"))
}
AVVISI["tipo_reset_gratis_scade"] = scegli(_AVVISI_TIPO_RESET_GRATIS_SCADE)["valore"]
_AVVISI_DI_OVERVIEW_PASSATO_RESET_GRATIS_SCADE: Coppie = {
    "valore": (("Dei reset gratis stavano per scadere", "Free resets were about to expire"))
}
AVVISI_DI_OVERVIEW["passato_reset_gratis_scade"] = scegli(
    _AVVISI_DI_OVERVIEW_PASSATO_RESET_GRATIS_SCADE
)["valore"]









_PAGINE_DATI_AGGIUNTE_2: Coppie = {
    "scarico_fonte_mostra": ("Mostra i {n} passi di {nome}", "Show the {n} steps of {nome}"),
    "scarico_fonte_nascondi": ("Nascondi i passi di {nome}", "Hide the steps of {nome}"),
    "regole_da_collegare_coda": (
        "il passo è pronto e non gira finché la fonte non è collegata",
        "the step is ready and doesn't run until the source is connected",
    ),
    "regole_da_collegare_distintivo": ("non gira ancora", "doesn't run yet"),
    "regole_da_collegare_aiuto": (
        "Il suo passo di scarico è pronto. Il full run lo lancia quando la fonte è collegata.",
        "Its download step is ready. The full run starts it once the source is connected.",
    ),
}
PAGINE_DATI.update(scegli(_PAGINE_DATI_AGGIUNTE_2))
PAGINE_DATI["scarico_fonte_chiusi_1"] = CONTI_E_QUANDO["passi_chiusi_1"].replace("{n}", "{totale}")
PAGINE_DATI["scarico_fonte_chiusi_n"] = (
    CONTI_E_QUANDO["passi_chiusi_n"].replace("{n}", "{totale}").replace("{f}", "{fatti}")
)








_PAGINE_DATI_AGGIUNTE_3: Coppie = {
    "abbonamenti_non_si_leggono": (
        "Gli abbonamenti non si leggono. Il motore non ha risposto come doveva.",
        "Subscriptions can't be read. The engine didn't answer as it should.",
    ),
    "run_riga_tentativo": ("{n}° tentativo", "attempt {n}"),
    "run_riga_non_chiuso": ("non chiuso", "not closed"),
}
PAGINE_DATI.update(scegli(_PAGINE_DATI_AGGIUNTE_3))














_RUN_E_STIMA: Coppie = {
    "scarico_testa_intervallo": (
        "da {min} a {max} se nessuna fonte fallisce",
        "from {min} to {max} if no source fails",
    ),
    "scarico_testa_almeno": (
        "almeno {cifra} se nessuna fonte fallisce",
        "at least {cifra} if no source fails",
    ),
    "scarico_storia": (
        "Negli ultimi {n} full run lo scarico è durato da {min} a {max}",
        "In the last {n} full runs the download took from {min} to {max}",
    ),
    "scarico_storia_con_falliti": (
        "Negli ultimi {n} full run una fonte ha fallito fino a {falliti}, e lo "
        "scarico è durato da {min} a {max}",
        "In the last {n} full runs a source failed for up to {falliti}, and the "
        "download took from {min} to {max}",
    ),
    "run_interi_totale_senza_modelli": (
        "gli ultimi {n} full run, senza gli stadi coi modelli, sono durati da {min} a {max}",
        "the last {n} full runs, without the model steps, took from {min} to {max}",
    ),
    "run_interi_totale_ultimo": (
        "gli ultimi {n} full run sono durati da {min} a {max}, l'ultimo {ultimo}",
        "the last {n} full runs took from {min} to {max}, the last one {ultimo}",
    ),
    "run_interi_totale_senza_modelli_ultimo": (
        "gli ultimi {n} full run, senza gli stadi coi modelli, sono "
        "durati da {min} a {max}, l'ultimo {ultimo}",
        "the last {n} full runs, without the model steps, took from {min} "
        "to {max}, the last one {ultimo}",
    ),
    "ultimo_run_senza_modelli": (
        "l'ultimo full run, senza gli stadi coi modelli, è durato {durata}",
        "the last full run, without the model steps, took {durata}",
    ),
    "copia_interrotta": (
        "Scarico finito, copia di sicurezza del cervello interrotta.",
        "Download done, backup of the brain interrupted.",
    ),
    "copia_in_corso": (
        "Copia di sicurezza del cervello in corso, lo scarico è finito.",
        "Backup of the brain in progress, the download is over.",
    ),
    "modelli_letti_0": (
        "Non ha ancora letto un testo in questo step.",
        "It hasn't read a text yet in this step.",
    ),
    "modelli_letti_1": (
        "Ha letto un testo in questo step, alle {ora}.",
        "It has read one text in this step, at {ora}.",
    ),
    "modelli_letti_n": (
        "Ha letto {n} testi in questo step, l'ultimo alle {ora}.",
        "It has read {n} texts in this step, the last at {ora}.",
    ),
    "run_interi_totale": (
        "gli ultimi {n} full run sono durati da {min} a {max}",
        "the last {n} full runs took from {min} to {max}",
    ),
    "run_interi_scarico": (
        "da {min} a {max} negli ultimi {n} full run",
        "from {min} to {max} in the last {n} full runs",
    ),
    "fermato_terminale": ("fermato da un terminale", "stopped from a terminal"),
    "fermato_richiesta": ("fermato su richiesta", "stopped on request"),
}
RUN_E_STIMA: dict[str, str] = scegli(_RUN_E_STIMA)










_PAGINE_DATI_AGGIUNTE_4: Coppie = {
    "modelli_foglio_quota": (
        "Gira sugli abbonamenti, usa la loro quota e può lavorare per ore."
        if _SUGLI_ABBONAMENTI
        else "Gira coi modelli a pagamento, spende dalla tua chiave API e può lavorare per ore.",
        "It runs using your subscriptions, uses their quota and can work for hours."
        if _SUGLI_ABBONAMENTI
        else "It runs with the paid models, spends from your API key and can work for hours.",
    ),
    "run_riga_coi_modelli": (
        "Stadi coi modelli, sugli abbonamenti, {nomi}."
        if _SUGLI_ABBONAMENTI
        else "Stadi a pagamento, {nomi}.",
        "Model steps using your subscriptions, {nomi}."
        if _SUGLI_ABBONAMENTI
        else "Paid steps, {nomi}.",
    ),
    "run_foglio_coi_modelli": (
        "Stadi coi modelli scelti, sugli abbonamenti, {nomi}"
        if _SUGLI_ABBONAMENTI
        else "Stadi a pagamento scelti, {nomi}",
        "Model steps chosen, using your subscriptions, {nomi}"
        if _SUGLI_ABBONAMENTI
        else "Paid steps chosen, {nomi}",
    ),
    "pipeline_coi_modelli_nota": (
        f"Partono con la {RUN['full_completa']['nome']}, sugli abbonamenti, dopo il conto "
        "dei documenti e la tua scelta stadio per stadio."
        if _SUGLI_ABBONAMENTI
        else f"Partono con la {RUN['full_completa']['nome']}, dopo la stima, la tua scelta stadio per stadio e due "
        "conferme.",
        f"They start with the {RUN['full_completa']['nome']}, using your subscriptions, "
        "after the count of the documents and your choice step by step."
        if _SUGLI_ABBONAMENTI
        else f"They start with the {RUN['full_completa']['nome']}, after the estimate, your step-by-step choice and "
        "two confirmations.",
    ),
    "modelli_conto_in_corso": ("Conto i documenti…", "Counting documents…"),
    "modelli_conta_di_nuovo": ("Conta di nuovo", "Count again"),
    "modelli_conto_nota_in_corso": (
        "Conto i documenti da leggere con una prova a secco per stadio, senza chiamare il modello. "
        "Può volerci qualche minuto.",
        "Counting the documents to read with one dry run per step, without calling the model. "
        "It may take a few minutes.",
    ),
    "modelli_conto_nota_nessuno": (
        "Nessun conto ancora. Si fa con una prova a secco per stadio, senza chiamare il modello, "
        "quando la pipeline è ferma.",
        "No count yet. It's done with one dry run per step, without calling the model, when the "
        "pipeline is idle.",
    ),
    "modelli_conto_nota_quando": (
        "Contati {quando}. Il numero cambia con quello che arriva.",
        "Counted {quando}. The number changes with what comes in.",
    ),
    "modelli_archivio_chiavi": ("Archivio delle chiavi API ({n})", "API key archive ({n})"),
    "modelli_da_leggere": ("{n} da leggere", "{n} to read"),
    "modelli_letti": ("{n} letti", "{n} read"),
    "avvisi_titolo": ("Avvisi", "Notifications"),
    "avvisi_permesso_negato": (
        f"macOS blocca gli avvisi di {_SIGLA}",
        f"macOS is blocking {_SIGLA}'s notifications",
    ),
    "avvisi_permesso_negato_come": (
        f"Si riaccendono in Impostazioni di Sistema, Notifiche, {_SIGLA}.",
        f"They are re-enabled in System Settings, Notifications, {_SIGLA}.",
    ),
    "avvisi_permesso_da_chiedere": (
        "macOS non ha ancora dato il permesso",
        "macOS has not granted permission yet",
    ),
    "avvisi_permesso_da_chiedere_come": (
        "Senza, gli avvisi non arrivano. Se non lo dai adesso, lo chiede il primo "
        "avviso di un run.",
        "Without it, notifications do not arrive. If you do not grant it now, the "
        "first run alert will ask for it.",
    ),
    "soglia_torna_a": ("Torna a {valore}", "Back to {valore}"),
    "soglia_acceso": ("acceso", "on"),
    "soglia_spento": ("spento", "off"),
    "soglia_tutto_lo_storico": ("tutto lo storico", "all history"),
    "soglia_ultimi_giorni": ("ultimi {n} giorni", "last {n} days"),
    "guardiano_titolo": ("Guardiano della memoria", "Memory guardian"),
    "guardiano_numeri_mancanti": (
        "Alcuni numeri non li ho trovati nel codice, quindi qui mancano.",
        "Some numbers were not found in the code, so they are missing here.",
    ),
    "guardiano_uno_step": ("uno step", "a step"),
    "guardiano_per_quota": ("per quota", "for quota"),
    "guardiano_per_pericolo": ("per pericolo", "for danger"),
    "pressione_non_si_misura": (
        "La pressione non si misura adesso.",
        "Pressure cannot be measured right now.",
    ),
    "pressione_ok": (
        "Pressione al {pct}%, il Mac è tranquillo.",
        "Pressure at {pct}%, the Mac is calm.",
    ),
    "pressione_elevated": (
        "Pressione al {pct}%, il Mac lavora ma regge.",
        "Pressure at {pct}%, the Mac is working but holding.",
    ),
    "pressione_warn": (
        "Pressione al {pct}%, gli step nuovi aspettano.",
        "Pressure at {pct}%, new steps wait.",
    ),
    "pressione_critical": (
        "Pressione al {pct}%, il Mac è in pericolo.",
        "Pressure at {pct}%, the Mac is in danger.",
    ),
    "pressione_altro": ("Pressione al {pct}%.", "Pressure at {pct}%."),
    "budget_nessun_lavoro": ("nessun lavoro della pipeline registrato", "no pipeline job recorded"),
    "budget_un_lavoro": ("un lavoro registrato", "one job recorded"),
    "budget_lavori": ("{n} lavori registrati", "{n} jobs recorded"),
    "budget_frase": (
        "Adesso uno step può prendere circa {gb} GB, {lavori}.",
        "A step can now take about {gb} GB, {lavori}.",
    ),
    "interventi_mai": ("Non è mai dovuto intervenire", "It never had to step in"),
    "interventi_n": (
        "È intervenuto {tot} volte, {quota} per quota e {pericolo} per pericolo",
        "It stepped in {tot} times, {quota} for quota and {pericolo} for danger",
    ),
    "interventi_1_quota": ("È intervenuto una volta, per quota", "It stepped in once, for quota"),
    "interventi_1_pericolo": (
        "È intervenuto una volta, per pericolo",
        "It stepped in once, for danger",
    ),
    "permessi_titolo": ("Permessi di macOS", "macOS permissions"),
    "permessi_tutti_dati": ("tutti dati", "all granted"),
    "permessi_mancano": ("ne mancano {n}", "{n} missing"),
    "permessi_nessuna_misura": (
        "Non ci sono ancora misure. Si prendono a ogni installazione di "
        f"{_chi_misura_i_permessi('e')}.",
        f"No measurements yet. They are taken at each install of {_chi_misura_i_permessi('and')}.",
    ),
    "permessi_misura_tutti": ("Tutti dati", "All granted"),
    "permessi_misura_mancano": ("Ne mancano {n}", "{n} missing"),
    "permessi_misurati": ("misurati {quando}", "measured {quando}"),
    "permesso_dato": ("dato", "granted"),
    "permesso_negato": ("negato", "denied"),
    "permesso_da_dare": ("da dare", "to grant"),
    "permesso_manca": ("manca", "missing"),
    "permesso_non_dato_scelta": ("non dato, scelta tua", "not granted, your choice"),
    "permesso_non_dato": ("non dato", "not granted"),
    "permesso_non_si_legge": ("non si legge", "cannot be read"),
    "regole_mac_titolo": ("Regole del Mac", "Mac rules"),
    "regole_mac_tutte_a_posto": ("tutte a posto", "all fine"),
    "regole_mac_da_guardare": ("{n} da guardare", "{n} to check"),
    "regole_mac_riparate": (
        "Riparato da sole negli ultimi sette giorni",
        "Fixed on their own in the last seven days",
    ),
    "regole_mac_piede": (
        "Si controllano da sole ogni dieci minuti. Quello che si può disfare lo riparano da sole, "
        "il resto resta qui finché non è a posto.",
        "The rules check the Mac every ten minutes. They fix whatever can be undone on their own, and the "
        "rest stays here until it's fixed.",
    ),
    "regole_mac_vecchia": (
        "L'ultimo giro è di più di un'ora fa.",
        "The last check is more than an hour old.",
    ),
    "disco_titolo": ("Spazio sul disco", "Disk space"),
    "disco_liberi": ("{libero} GB liberi su {totale}", "{libero} GB free of {totale}"),
    "disco_ritmo_dopo": (
        "Il ritmo si sa dopo mezz'ora di misure con l'app aperta.",
        "The rate is known after half an hour of measurements with the app open.",
    ),
}
PAGINE_DATI.update(scegli(_PAGINE_DATI_AGGIUNTE_4))










_GENERALE_AGGIUNTE: Coppie = {
    "cella_run_vivo": ("si stanno aggiornando", "updating"),
    "cella_run_pausa": ("in pausa col run", "paused with the run"),
    "step_adesso_da": ("Adesso {nome}, da {durata}", "Now {nome}, for {durata}"),
    "step_adesso": ("Adesso {nome}", "Now {nome}"),
    "si_ferma_dopo": ("Si ferma dopo questo step", "It stops after this step"),
    "coda_run_vivo": (
        "I dati si stanno aggiornando col run.",
        "The data is being updated by the run.",
    ),
    "coda_run_pausa": ("Il run è in pausa.", "The run is paused."),
    "coda_run_fermo": ("Il run si è fermato a metà.", "The run stopped halfway."),

    "coda_run_modelli_al_giro_dopo": (
        "Gli stadi coi modelli aspettano il giro dopo, perché uno stadio prima è stato rimesso.",
        "The model steps wait for the next run, because an earlier step was put back.",
    ),
    "aperto": ("aperto", "open"),
    "chiuso": ("chiuso", "closed"),
    "run_in_pausa": ("In pausa", "Paused"),
}
GENERALE.update(scegli(_GENERALE_AGGIUNTE))


_AVVISI_AGGIUNTE: Coppie = {
    "testa_una_conto": ("Una cosa ti chiede attenzione.", "One thing needs your attention."),
    "testa_coda_a_posto": ("Il resto è a posto.", "The rest is on track."),
}
AVVISI.update(scegli(_AVVISI_AGGIUNTE))



_PAGINA_RUN_AGGIUNTE: Coppie = {
    "titolo_in_pausa": ("Il run è in pausa.", "The run is paused."),
    "titolo_pausa_chiesta": (
        "{titolo} Si ferma dopo questo step.",
        "{titolo} It stops after this step.",
    ),
    "titolo_solo_pausa_chiesta": ("Si ferma dopo questo step.", "It stops after this step."),
    "togli_pausa": ("Annulla la pausa", "Cancel the pause"),
    "togli_pausa_aiuto": (
        "Il run va avanti senza fermarsi dopo lo step in corso.",
        "The run keeps going without stopping after the current step.",
    ),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE))
_ESITO_RUN_AGGIUNTE_4: Coppie = {"posizione_passo": ("Step {i} di {n}", "Step {i} of {n}")}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_4))









_ESITO_RUN_AGGIUNTE_5: Coppie = {
    "successo_continua_1": (
        "Finito {quando}, dopo {durata}, con 1 step ancora da finire.",
        "Finished {quando}, after {durata}, with 1 step still to finish.",
    ),
    "successo_continua_n": (
        "Finito {quando}, dopo {durata}, con {n} step ancora da finire.",
        "Finished {quando}, after {durata}, with {n} steps still to finish.",
    ),
    "manca_aspetta_abbonamento_1": (
        "{elenco} aspetta un abbonamento libero, quello che ha letto resta.",
        "{elenco} is waiting for a free subscription, what it read is kept.",
    ),
    "manca_aspetta_abbonamento_n": (
        "{elenco} aspettano un abbonamento libero, quello che hanno letto resta.",
        "{elenco} are waiting for a free subscription, what they read is kept.",
    ),
    "manca_al_giro_dopo_1": (
        "{elenco} riprende al prossimo run, da dove è arrivato.",
        "{elenco} picks up on the next run, from where it got to.",
    ),
    "manca_al_giro_dopo_n": (
        "{elenco} riprendono al prossimo run, da dove sono arrivati.",
        "{elenco} pick up on the next run, from where they got to.",
    ),
    "da_fare_riparte_da_solo_1": (
        "Riparte da solo quando un abbonamento torna libero.",
        "It restarts on its own when a subscription is free again.",
    ),
    "da_fare_riparte_da_solo_n": (
        "Ripartono da soli quando un abbonamento torna libero.",
        "They restart on their own when a subscription is free again.",
    ),
    "da_fare_al_giro_dopo_1": ("Riprende col prossimo run.", "It picks up with the next run."),
    "da_fare_al_giro_dopo_n": ("Riprendono col prossimo run.", "They pick up with the next run."),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_5))




_PAGINA_RUN_AGGIUNTE_2: Coppie = {
    "destra_riprese_1": (
        "{nome} · dalle {ora}, ripreso una volta",
        "{nome} · from {ora}, resumed once",
    ),
    "destra_riprese_1_giorno": (
        "{nome} · {giorno}, dalle {ora}, ripreso una volta",
        "{nome} · {giorno}, from {ora}, resumed once",
    ),
    "destra_riprese": (
        "{nome} · dalle {ora}, ripreso {n} volte",
        "{nome} · from {ora}, resumed {n} times",
    ),
    "destra_riprese_giorno": (
        "{nome} · {giorno}, dalle {ora}, ripreso {n} volte",
        "{nome} · {giorno}, from {ora}, resumed {n} times",
    ),
    "tratto_a_meta": ("a metà", "halfway"),
    "stato_a_meta": ("a metà, il resto riprende più avanti", "halfway, the rest picks up later"),
    "stato_fatto_prima": (
        "chiusa in un tentativo di prima di questo run",
        "closed in an earlier attempt of this run",
    ),
    "livello_chiusa_prima": (
        "Chiusa in un tentativo di prima, alle {ora}",
        "Closed in an earlier attempt, at {ora}",
    ),
    "livello_chiusa_prima_giorno": (
        "Chiusa in un tentativo di prima, {giorno} alle {ora}",
        "Closed in an earlier attempt, {giorno} at {ora}",
    ),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_2))


_GENERALE_AGGIUNTE_2: Coppie = {
    "coda_run_continua": (
        "Alcuni step dell'ultimo run devono ancora finire.",
        "Some steps of the last run still have to finish.",
    )
}
GENERALE.update(scegli(_GENERALE_AGGIUNTE_2))











_ESITO_RUN_AGGIUNTE_6: Coppie = {
    "manca_ripartiti_in_corso_1": (
        "{elenco} sta girando di nuovo dalle {ora}, con un abbonamento libero.",
        "{elenco} is running again since {ora}, on a free subscription.",
    ),
    "manca_ripartiti_in_corso_n": (
        "{elenco} stanno girando di nuovo dalle {ora}, con un abbonamento libero.",
        "{elenco} are running again since {ora}, on a free subscription.",
    ),
    "manca_ripartiti_chiusi_1": (
        "{elenco} ha chiuso con la ripartenza delle {ora}.",
        "{elenco} closed with the restart at {ora}.",
    ),
    "manca_ripartiti_chiusi_n": (
        "{elenco} hanno chiuso con la ripartenza delle {ora}.",
        "{elenco} closed with the restart at {ora}.",
    ),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_6))
_PAGINA_RUN_AGGIUNTE_3: Coppie = {
    "livello_continua_riparte": (
        "Aspetta un abbonamento libero, riparte da sola",
        "Waiting for a free subscription, restarts on its own",
    ),
    "livello_ripartita_in_corso": (
        "Ripartita alle {ora}, sta girando",
        "Restarted at {ora}, running",
    ),
    "livello_ripartita_in_corso_giorno": (
        "Ripartita {giorno} alle {ora}, sta girando",
        "Restarted {giorno} at {ora}, running",
    ),
    "livello_chiusa_dopo_ripartenza": (
        "Chiusa con la ripartenza delle {ora}",
        "Closed with the restart at {ora}",
    ),
    "livello_chiusa_dopo_ripartenza_giorno": (
        "Chiusa con la ripartenza, {giorno} alle {ora}",
        "Closed with the restart, {giorno} at {ora}",
    ),
    "tratto_ripartita": ("dalle {ora}", "from {ora}"),
    "tratto_ripartita_giorno": ("{giorno} dalle {ora}", "{giorno} from {ora}"),
    "stato_ripartita": ("ripartita alle {ora}, sta girando", "restarted at {ora}, running"),
    "stato_ripartita_giorno": (
        "ripartita {giorno} alle {ora}, sta girando",
        "restarted {giorno} at {ora}, running",
    ),
    "stato_a_meta_riparte": (
        "a metà, il resto riparte da solo quando un abbonamento torna libero",
        "halfway, the rest restarts on its own when a subscription is free again",
    ),
    "stato_a_meta_prossimo": (
        "a metà, il resto riprende col prossimo run",
        "halfway, the rest picks up with the next run",
    ),
    "stato_fatto_ripartita": (
        "chiusa con la ripartenza delle {ora}",
        "closed with the restart at {ora}",
    ),
    "stato_fatto_ripartita_giorno": (
        "chiusa con la ripartenza, {giorno} alle {ora}",
        "closed with the restart, {giorno} at {ora}",
    ),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_3))













_ESITO_RUN_AGGIUNTE_12: Coppie = {
    "manca_caduti_1": (
        "{elenco} ha smesso alle {ora}, {perche}.",
        "{elenco} stopped at {ora}, {perche}.",
    ),
    "manca_caduti_n": (
        "{elenco} hanno smesso alle {ora}, {perche}.",
        "{elenco} stopped at {ora}, {perche}.",
    ),
    "manca_caduti_senza_1": ("{elenco} ha smesso alle {ora}.", "{elenco} stopped at {ora}."),
    "manca_caduti_senza_n": ("{elenco} hanno smesso alle {ora}.", "{elenco} stopped at {ora}."),
    "perche_caduti_login": (
        "Claude non entrava nell'abbonamento",
        "Claude couldn't get into the subscription",
    ),
    "perche_caduti_accesso": (
        "Claude non entrava nell'abbonamento",
        "Claude couldn't get into the subscription",
    ),
    "perche_caduti_guasti": (
        "troppe chiamate al modello fallite di fila",
        "too many model calls failed in a row",
    ),
    "caduti_login": (
        "Un abbonamento aveva il login scaduto.",
        "A subscription's login had expired.",
    ),
    "da_fare_caduti_login_1": (
        "Riprende col prossimo run, dopo il nuovo login.",
        "It picks up with the next run, after the new login.",
    ),
    "da_fare_caduti_login_n": (
        "Riprendono col prossimo run, dopo il nuovo login.",
        "They pick up with the next run, after the new login.",
    ),
    "da_fare_caduti_riparte_login_1": (
        "Riparte da solo quando il login torna buono.",
        "It restarts on its own once the login works again.",
    ),
    "da_fare_caduti_riparte_login_n": (
        "Ripartono da soli quando il login torna buono.",
        "They restart on their own once the login works again.",
    ),
    "da_fare_caduti_riparte_accesso_1": (
        "Riparte da solo quando Claude torna a entrare nell'abbonamento.",
        "It restarts on its own once Claude can get into the subscription again.",
    ),
    "da_fare_caduti_riparte_accesso_n": (
        "Ripartono da soli quando Claude torna a entrare nell'abbonamento.",
        "They restart on their own once Claude can get into the subscription again.",
    ),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_12))
_PAGINA_RUN_AGGIUNTE_10: Coppie = {
    "livello_continua_caduta": (
        "Ferma alle {ora}, riprende col prossimo run",
        "Stopped at {ora}, picks up with the next run",
    ),
    "livello_continua_caduta_giorno": (
        "Ferma {giorno} alle {ora}, riprende col prossimo run",
        "Stopped {giorno} at {ora}, picks up with the next run",
    ),
    "stato_a_meta_caduta": (
        "a metà, il resto si è fermato e riprende col prossimo run",
        "halfway, the rest stopped and picks up with the next run",
    ),
    "livello_continua_caduta_riparte": (
        "Ferma alle {ora}, riparte da sola",
        "Stopped at {ora}, restarts on its own",
    ),
    "livello_continua_caduta_riparte_giorno": (
        "Ferma {giorno} alle {ora}, riparte da sola",
        "Stopped {giorno} at {ora}, restarts on its own",
    ),
    "stato_a_meta_caduta_riparte": (
        "a metà, il resto si è fermato e riparte da solo",
        "halfway, the rest stopped and restarts on its own",
    ),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_10))
_CAPSULA_AGGIUNTE_2: Coppie = {
    "ultima_volta_ripreso_1": (
        "L'ultimo {nome} è partito {quando} ed è durato {durata}, ripreso una volta.",
        "The last {nome} started {quando} and took {durata}, resumed once.",
    ),
    "ultima_volta_ripreso": (
        "L'ultimo {nome} è partito {quando} ed è durato {durata}, ripreso {n} volte.",
        "The last {nome} started {quando} and took {durata}, resumed {n} times.",
    ),
    "ultima_volta_ripreso_senza_fine": (
        "L'ultimo {nome} è partito {quando}, è stato ripreso e non ha la riga di fine.",
        "The last {nome} started {quando}, was resumed and has no end line.",
    ),
}
CAPSULA.update(scegli(_CAPSULA_AGGIUNTE_2))
_GENERALE_AGGIUNTE_3: Coppie = {
    "coda_run_continua_1": (
        "Uno step dell'ultimo run deve ancora finire.",
        "One step of the last run still has to finish.",
    ),
    "coda_run_continua_n": (
        "{n} step dell'ultimo run devono ancora finire.",
        "{n} steps of the last run still have to finish.",
    ),
}
GENERALE.update(scegli(_GENERALE_AGGIUNTE_3))







_GENERALE_AGGIUNTE_4: Coppie = {
    "titolo_ti_aspettano": ("Ti aspettano", "Waiting for you"),
    "titolo_come_sta": ("Come sta ogni parte", "How each part is doing"),
    "tessera_cose": ("{n} davanti a te", "{n} in front of you"),
    "tessera_cose_zero": ("Nessuna davanti a te", "None in front of you"),
    "tessera_firme": ("{n} contratti", "{n} contracts"),
    "tessera_firme_1": ("1 contratto", "1 contract"),
    "tessera_firme_zero": ("Niente da firmare", "Nothing to sign"),
    "tessera_firme_non_letto": ("Non ancora letto", "Not read yet"),
    "tessera_posta": ("{n} cambi", "{n} changes"),
    "tessera_posta_1": ("1 cambio", "1 change"),
    "tessera_posta_nota": ("da portare su Gmail", "to push to Gmail"),
    "tessera_posta_guardare": ("{m} caselle da guardare", "{m} mailboxes to check"),
    "tessera_posta_guardare_1": ("1 casella da guardare", "1 mailbox to check"),
    "tessera_posta_zero": ("Gmail ha le regole dell'elenco", "Gmail matches the list"),
    "tessera_inspiration": ("{n} aspettano te", "{n} waiting for you"),
    "tessera_inspiration_1": ("1 aspetta te", "1 waiting for you"),
    "tessera_inspiration_zero": ("Nessuno spunto ti aspetta", "None waiting for you"),
    "tessera_audio": ("{n} domande per te", "{n} questions for you"),
    "tessera_audio_1": ("1 domanda per te", "1 question for you"),
    "tessera_audio_zero": ("Nessuna domanda per te", "No questions for you"),
    "figura_corsia": ("Ultimi 7 giorni", "Last 7 days"),
    "figura_vuota": ("Nessun avviso in 7 giorni", "No alerts in 7 days"),
    "figura_solo_nascosti": ("Solo avvisi nascosti in 7 giorni", "Only hidden alerts in 7 days"),
}
GENERALE.update(scegli(_GENERALE_AGGIUNTE_4))








_ESITO_RUN_AGGIUNTE_7: Coppie = {
    "successo_in_corso_ripreso": (
        "In corso, partito {quando}. Questa ripresa è partita {quando_ripresa}.",
        "In progress, started {quando}. This attempt started {quando_ripresa}.",
    )
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_7))
_PAGINA_RUN_AGGIUNTE_4: Coppie = {
    "catena_riprese_1": ("ripreso una volta", "resumed once"),
    "catena_riprese_n": ("ripreso {n} volte", "resumed {n} times"),
    "catena_frase_1": (
        "ripreso una volta, questa ripresa è partita {quando_ripresa}",
        "resumed once, this attempt started {quando_ripresa}",
    ),
    "catena_frase_n": (
        "ripreso {n} volte, questa ripresa è partita {quando_ripresa}",
        "resumed {n} times, this attempt started {quando_ripresa}",
    ),
    "catena_cruscotto_1": (
        "Ripreso una volta. Passi e fine prevista sono quelli di questa ripresa, partita "
        "{quando_ripresa}.",
        "Resumed once. Steps and expected end are for this attempt, started {quando_ripresa}.",
    ),
    "catena_cruscotto_n": (
        "Ripreso {n} volte. Passi e fine prevista sono quelli di questa ripresa, partita "
        "{quando_ripresa}.",
        "Resumed {n} times. Steps and expected end are for this attempt, started {quando_ripresa}.",
    ),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_4))





_RIPARTENZA_AGGIUNTE: Coppie = {
    "tessera_titolo": ("Stadi coi modelli di nuovo in corso", "Model steps running again"),
    "tessera_nota": ("ripartiti {quando}", "restarted {quando}"),
    "tessera_aiuto": (
        "Un abbonamento è tornato libero e gli stadi coi modelli sono ripartiti {quando}. Stanno "
        "girando di nuovo, il full run è già finito. Clic per la sezione Run.",
        "A subscription is free again and the model steps restarted {quando}. They are running again, "
        "the full run itself has ended. Click for the Run section.",
    ),
}
RIPARTENZA.update(scegli(_RIPARTENZA_AGGIUNTE))





_PAGINA_RUN_AGGIUNTE_5: Coppie = {
    "via_incompleto": (
        "Mentre eri via {nome} ha finito {quando}, esito incompleto.",
        "While you were away {nome} finished {quando}, incomplete.",
    ),
    "via_fallito": (
        "Mentre eri via {nome} ha smesso {quando} senza finire.",
        "While you were away {nome} stopped {quando} without finishing.",
    ),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_5))





_PAGINA_RUN_AGGIUNTE_6: Coppie = {
    "via_tentativo_fermato": (
        "Mentre eri via {nome} è stato fermato {quando}.",
        "While you were away {nome} was stopped {quando}.",
    ),
    "via_tentativo_interrotto": (
        "Mentre eri via {nome} ha smesso a metà {quando}.",
        "While you were away {nome} was interrupted {quando}.",
    ),
    "via_ripreso_gira": (
        "Poi è ripreso, questa ripresa è partita {quando_ripresa} e sta girando.",
        "Then it was resumed, this attempt started {quando_ripresa} and is running.",
    ),
    "via_ripreso": ("Poi è ripreso {quando_ripresa}.", "Then it was resumed {quando_ripresa}."),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_6))



_ESITO_RUN_AGGIUNTE_8: Coppie = {
    "racconto_continua_1": (
        "Ha chiuso con 1 step ancora da finire, {elenco}.",
        "It closed with 1 step still to finish, {elenco}.",
    ),
    "racconto_continua_n": (
        "Ha chiuso con {n} step ancora da finire, {elenco}.",
        "It closed with {n} steps still to finish, {elenco}.",
    ),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_8))





_ESITO_RUN_AGGIUNTE_9: Coppie = {
    "registro_riavvio": ("il Mac si è riavviato", "the Mac restarted"),
    "registro_senza_fine": (
        "il registro non dice com'è finito",
        "the log doesn't say how it ended",
    ),
    "registro_non_chiuso_1": ("{elenco} non ha chiuso", "{elenco} didn't close"),
    "registro_non_chiusi_n": ("non hanno chiuso {elenco}", "these didn't close, {elenco}"),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_9))








_VOCABOLARIO_RUN_AGGIUNTE: Coppie = {
    "fermato_terminale": {
        "titolo": ("fermato da un terminale", "stopped from a terminal"),
        "parola": ("fermato da un terminale", "stopped from a terminal"),
        "salute": "neutra",
        "simbolo": "fermato",
        "aiuto": (
            "Fermato prima della fine da un terminale.",
            "Stopped before the end from a terminal.",
        ),
    },
    "fermato_richiesta": {
        "titolo": ("fermato su richiesta", "stopped on request"),
        "parola": ("fermato su richiesta", "stopped on request"),
        "salute": "neutra",
        "simbolo": "fermato",
        "aiuto": (
            "Fermato prima della fine su richiesta. Il registro non dice da dove è arrivata.",
            "Stopped before the end on request. The log doesn't say where the request came from.",
        ),
    },
    "fermato_fuori": {
        "titolo": ("fermato fuori dall'app", "stopped outside the app"),
        "parola": ("fermato fuori dall'app", "stopped outside the app"),
        "salute": "neutra",
        "simbolo": "fermato",
        "aiuto": (
            "Partito fuori dall'app e fermato prima della fine.",
            "Started outside the app and stopped before the end.",
        ),
    },
}
VOCABOLARIO["run"].update(scegli(_VOCABOLARIO_RUN_AGGIUNTE))
_CAPSULA_AGGIUNTE_3: Coppie = {
    "fermato_terminale": ("fermato da un terminale", "stopped from a terminal"),
    "fermato_richiesta": ("fermato su richiesta", "stopped on request"),
    "fermato_fuori": ("fermato fuori dall'app", "stopped outside the app"),
}
CAPSULA.update(scegli(_CAPSULA_AGGIUNTE_3))








_ESITO_RUN_AGGIUNTE_10: Coppie = {
    "successo_fermato_terminale": (
        "Fermato da un terminale {quando}, durante {fase}.",
        "Stopped from a terminal {quando}, during {fase}.",
    ),
    "successo_fermato_richiesta": (
        "Fermato su richiesta {quando}, durante {fase}.",
        "Stopped on request {quando}, during {fase}.",
    ),
    "successo_fermato_fuori": (
        "Fermato fuori dall'app {quando}, durante {fase}.",
        "Stopped outside the app {quando}, during {fase}.",
    ),
    "titolo_fermato_terminale": (
        "Un terminale ha fermato {nome}",
        "{nome} stopped from a terminal",
    ),
    "titolo_fermato_richiesta": ("{nome} ha smesso su richiesta", "{nome} stopped on request"),
    "titolo_fermato_fuori": (
        "{nome} ha smesso prima della fine, fuori dall'app",
        "{nome} stopped outside the app",
    ),
    "registro_segnale": ("chiuso da fuori, non dall'app", "closed from outside, not from the app"),
    "racconto_segnale": (
        "Interrotto, chiuso da fuori e non dall'app.",
        "Interrupted, closed from outside and not from the app.",
    ),
    "registro_errore": ("si è fermato per un errore", "it stopped because of an error"),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_10))
_PAGINA_RUN_AGGIUNTE_7: Coppie = {
    "via_tentativo_fermato_terminale": (
        "Mentre eri via {nome} è stato fermato da un terminale {quando}.",
        "While you were away {nome} was stopped from a terminal {quando}.",
    ),
    "via_tentativo_fermato_richiesta": (
        "Mentre eri via {nome} è stato fermato su richiesta {quando}.",
        "While you were away {nome} was stopped on request {quando}.",
    ),
    "via_tentativo_fermato_fuori": (
        "Mentre eri via {nome} è stato fermato fuori dall'app {quando}.",
        "While you were away {nome} was stopped outside the app {quando}.",
    ),
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_7))






_VOCABOLARIO_RUN_AGGIUNTE_2: Coppie = {
    "fermato_app": {
        "titolo": ("fermato da te", "stopped by you"),
        "parola": ("fermato da te", "stopped by you"),
        "salute": "neutra",
        "simbolo": "fermato",
        "aiuto": (
            "Fermato prima della fine con Ferma, dall'app.",
            "Stopped before the end with Stop, from the app.",
        ),
    },
}
VOCABOLARIO["run"].update(scegli(_VOCABOLARIO_RUN_AGGIUNTE_2))
_CAPSULA_AGGIUNTE_4: Coppie = {"fermato_app": ("fermato da te", "stopped by you")}
CAPSULA.update(scegli(_CAPSULA_AGGIUNTE_4))
_ESITO_RUN_AGGIUNTE_11: Coppie = {
    "successo_fermato_app": (
        "Fermato da te {quando}, durante {fase}.",
        "Stopped by you {quando}, during {fase}.",
    ),
    "titolo_fermato_app": ("Hai fermato {nome}", "{nome} stopped by you"),
}
ESITO_RUN.update(scegli(_ESITO_RUN_AGGIUNTE_11))
_PAGINA_RUN_AGGIUNTE_8: Coppie = {
    "via_tentativo_fermato_app": (
        "Mentre eri via {nome} è stato fermato da te {quando}.",
        "While you were away {nome} was stopped by you {quando}.",
    )
}
PAGINA_RUN.update(scegli(_PAGINA_RUN_AGGIUNTE_8))
_RIPARTENZA_AGGIUNTE_2: Coppie = {
    "fermata_app": (
        "Hai fermato la ripartenza. Gli stadi coi modelli riprendono col prossimo full run.",
        "You stopped the restart. The model steps pick up with the next full run.",
    )
}
RIPARTENZA.update(scegli(_RIPARTENZA_AGGIUNTE_2))




_NOTIFICHE_AGGIUNTE: Coppie = {
    "ripartiti_titolo_tutto": (
        "Gli stadi coi modelli ripartiti hanno finito, {nome} ha chiuso ogni step",
        "The restarted model steps finished, {nome} closed every step",
    ),
    "ripartiti_titolo": (
        "Gli stadi coi modelli ripartiti hanno finito, {nome} ha ancora step da finire",
        "The restarted model steps finished, {nome} still has steps to finish",
    ),
}
NOTIFICHE_EN.update(scegli(_NOTIFICHE_AGGIUNTE, "en"))
NOTIFICHE_IT.update(scegli(_NOTIFICHE_AGGIUNTE, "it"))





_DECIMALE_FSEVENTSD = "." if inglese() else ","


def fseventsd_gb(x) -> str:
    ""
    n = round(float(x), 1)
    s = f"{n:.0f}" if n >= 10 else f"{n:.1f}"
    if s.endswith(".0"):
        s = s[:-2]
    return s.replace(".", _DECIMALE_FSEVENTSD)


def _fseventsd_data(iso) -> str:
    from datetime import datetime

    t = datetime.fromisoformat(str(iso)).astimezone()
    return AVVISI["data"].format(giorno=t.day, mese=MESI[t.month - 1], ora=f"{t:%H:%M}")


def fseventsd_riavviato(u: dict) -> tuple:
    ""


    prima = fseventsd_gb(u["prima_gb"])
    data = _fseventsd_data(u["ora"])
    dopo = u.get("dopo_gb")
    if type(dopo) in (int, float):
        detto = (
            AVVISI["fseventsd_dopo_meno_di_uno"]
            if dopo < 1
            else AVVISI["fseventsd_dopo_gb"].format(gb=fseventsd_gb(dopo))
        )
        testo = AVVISI["fseventsd_riavviato_testo"].format(prima=prima, data=data, dopo=detto)
    else:
        testo = AVVISI["fseventsd_riavviato_testo_senza_dopo"].format(prima=prima, data=data)
    return AVVISI["fseventsd_riavviato_titolo"], testo


def fseventsd_riga_riavvio(u: dict) -> str:
    ""

    if u.get("esito") == "riparata":
        return fseventsd_riavviato(u)[1]
    if u.get("esito") == "fallito":
        return AVVISI["fseventsd_riavvio_fallito"].format(data=_fseventsd_data(u["ora"]))
    return AVVISI["fseventsd_riavvio_non_riuscito"].format(data=_fseventsd_data(u["ora"]))










_STATO_MAC: Coppie = {
    "sottotitolo": (
        "Come sta il Mac, adesso e negli ultimi giorni.",
        "How the Mac is doing, now and over the last days.",
    ),
    "foglio_dashboard": "Dashboard",
    "foglio_memoria": ("Memoria", "Memory"),
    "foglio_disco": ("Disco", "Disk"),
    "foglio_regole": ("Regole del Mac", "Mac rules"),
    "figura_24h": ("24 ore", "24 hours"),
    "figura_7g": ("7 giorni", "7 days"),
    "figura_titolo": ("La memoria, ultime 24 ore", "Memory, last 24 hours"),
    "figura_titolo_7g": ("La memoria, ultimi 7 giorni", "Memory, last 7 days"),
    "che_cosa_e_successo": ("Che cosa è successo", "What happened"),
    "chi_usa_adesso": ("Chi usa più memoria adesso", "Using the most memory now"),
    "chi_usa_tutti": ("Chi usa la memoria adesso", "Using memory now"),
    "tutto": ("Tutto", "All of it"),
    "da_migliorare_titolo": ("Da migliorare", "Worth improving"),
    "memoria_7g_titolo": ("Ultimi 7 giorni", "Last 7 days"),
    "fermi_titolo": ("Trattenuti e fatto da solo", "Held back and done on its own"),
    "fatto_da_solo_titolo": ("Fatto da solo", "Done on its own"),
    "piu_vecchi_titolo": ("Più vecchi, sul Mac di prima", "Older, on the previous Mac"),
    "come_si_tiene": ("Come si tiene al sicuro la memoria", "How memory is kept safe"),
    "disco_storia_titolo": ("Spazio libero, ultimi 7 giorni", "Free space, last 7 days"),
    "disco_chi_riempie": ("Chi lo riempie", "What fills it"),
    "disco_chi_manca": ("Non si misura ancora dal vivo", "Not measured live yet"),
    "disco_come_si_guarda": ("Come si guarda lo spazio", "How disk space is watched"),
    "regole_scelta_titolo": ("Aspettano una tua scelta", "Waiting for your choice"),
    "regole_sistemate_titolo": ("Sistemate da sole", "Fixed on their own"),
    "regole_striscia_titolo": ("Ultimi 7 giorni, regola per regola", "Last 7 days, rule by rule"),
    "regole_come_funzionano": ("Come funzionano le regole", "How the rules work"),
    "nessun_dato": ("Nessun dato", "No data"),
    "stessa_scala": ("stessa scala", "same scale"),
    "legenda_memoria": ("Memoria, su 100", "Memory, of 100"),
    "legenda_compressa": ("Memoria compressa, GB", "Compressed memory, GB"),
    "verdetto_bene": (
        "Il Mac sta bene. Non devi fare niente.",
        "The Mac is fine. Nothing for you to do.",
    ),
    "verdetto_bene_corto": ("Il Mac sta bene.", "The Mac is fine."),
    "verdetto_sforzo": (
        "Il Mac lavora sotto sforzo. I lavori partono ancora.",
        "The Mac is working hard. Jobs still start.",
    ),
    "verdetto_attesa": (
        "I lavori nuovi aspettano, la memoria è a {n} su 100.",
        "New jobs are waiting, memory is at {n} of 100.",
    ),
    "verdetto_critica": (
        "La memoria è a {n} su 100. I lavori in corso restano in pausa finché non scende.",
        "Memory is at {n} of 100. Running jobs stay paused until it drops.",
    ),
    "verdetto_non_misurata": ("La memoria adesso non si legge.", "Memory can't be read right now."),
    "chiede_disco_percento": (
        "Il disco libero è sceso a {pct} su 100.",
        "Free disk space is down to {pct} of 100.",
    ),
    "chiede_disco_autonomia": (
        "Al ritmo degli ultimi 7 giorni il disco basta per circa {giorni} giorni.",
        "At the pace of the last 7 days the disk lasts about {giorni} days.",
    ),
    "chiede_disco_ore": (
        "Al ritmo delle ultime ore il disco finisce fra circa {ore} ore.",
        "At the pace of the last hours the disk runs out in about {ore} hours.",
    ),
    "non_si_sa_regole": (
        "Le regole del Mac non girano da più di un'ora.",
        "The Mac rules haven't run for over an hour.",
    ),
    "non_si_sa_memoria": ("La memoria adesso non si legge.", "Memory can't be read right now."),
    "numero_memoria_titolo": ("Memoria", "Memory"),
    "numero_memoria_valore": ("{n} su 100", "{n} of 100"),
    "numero_memoria_nota": ("{gb} GB compressi", "{gb} GB compressed"),
    "numero_fermi_titolo": ("Trattenuti per la memoria", "Held back for memory"),
    "numero_fermi_nota": ("in 7 giorni", "in 7 days"),
    "numero_disco_titolo": ("Disco", "Disk"),
    "numero_disco_valore": ("{gb} GB liberi", "{gb} GB free"),
    "numero_disco_nota": ("giù di {gb} GB al giorno", "down {gb} GB a day"),
    "numero_disco_nota_ferma": ("in 7 giorni non scende", "not going down in 7 days"),
    "numero_disco_nota_senza": ("il ritmo si sa dopo un giorno", "pace known after a day"),
    "numero_regole_titolo": ("Regole del Mac", "Mac rules"),
    "numero_regole_valore": ("{ok} su {n} a posto", "{ok} of {n} fine"),
    "numero_regole_nota_n": ("{n} sono una tua scelta", "{n} are your choice"),
    "numero_regole_nota_1": ("1 è una tua scelta", "1 is your choice"),
    "numero_regole_nota_tutte": ("tutte a posto", "all fine"),
    "scelte_tue_n": ("{n} scelte sono tue, nessuna urgente", "{n} choices are yours, none urgent"),
    "scelte_tue_1": ("1 scelta è tua, non urgente", "1 choice is yours, not urgent"),
    "massimo_24h": ("Massimo nelle 24 ore {n} alle {ora}", "Peak in 24 hours {n} at {ora}"),
    "nessuna_lettura": ("Nessuna lettura dalle {ora}", "No reading since {ora}"),
    "soglia_sforzo": ("sopra {n} sotto sforzo", "working hard above {n}"),
    "soglia_attesa": ("sopra {n} i lavori nuovi aspettano", "new jobs wait above {n}"),
    "soglia_muro": ("il Mac si riavvia da solo", "the Mac restarts by itself"),
    "segno_servizio_da_solo": ("riavviato da solo", "restarted on its own"),
    "segno_servizio_frase": ("{ora} · servizio dei file {parola}", "{ora} · file service {parola}"),
    "segno_servizio_frase_gb": (
        "{ora} · servizio dei file {parola} · da {prima} a {dopo}",
        "{ora} · file service {parola} · from {prima} to {dopo}",
    ),
    "segno_fermo": ("trattenuto", "held back"),
    "fermi_frase": (
        "Trattenuti per la memoria · {n} in 7 giorni",
        "Held back for memory · {n} in 7 days",
    ),
    "fermi_vuota": (
        "Niente trattenuto per la memoria in 7 giorni",
        "Nothing held back for memory in 7 days",
    ),
    "fermo_ceduto": ("{cosa} ha ceduto il posto", "{cosa} paused to free memory"),
    "fermo_fermato": (
        "La memoria troppo alta ha fermato {cosa}",
        "{cosa} was stopped, memory was too high",
    ),
    "fermo_oltre": (
        "Il Mac ha fermato {cosa} perché usava più memoria di quella che gli era stata data",
        "{cosa} was stopped for using more memory than it was given",
    ),
    "fermo_memoria": ("memoria {n} su 100", "memory {n} of 100"),
    "passo_generico": ("un passo della pipeline", "a pipeline stage"),
    "lettura_fonte": ("la lettura di {fonte}", "reading {fonte}"),
    "fermi_ultimo": ("L'ultimo è del {data}", "The last one was on {data}"),
    "successo_vuoto": (
        "Niente negli ultimi 7 giorni. L'ultima cosa è del {data}.",
        "Nothing in the last 7 days. The last thing was on {data}.",
    ),
    "successo_vuoto_mai": ("Niente negli ultimi 7 giorni.", "Nothing in the last 7 days."),
    "chi_da_solo": ("da solo", "on its own"),
    "chi_per_la_memoria": ("per la memoria", "for memory"),
    "servizio_riavviato_da_solo": (
        "Servizio dei file riavviato da solo",
        "File service restarted on its own",
    ),
    "servizio_non_liberato": (
        "Il riavvio del servizio dei file non ha liberato memoria",
        "The file service restart didn't free memory",
    ),
    "servizio_fallito": (
        "Il riavvio del servizio dei file non è riuscito",
        "The file service restart didn't work",
    ),
    "servizio_regola": (
        "Il servizio dei file si riavvia da solo sopra i {gb} GB.",
        "The file service restarts on its own above {gb} GB.",
    ),
    "servizio_vuoto": ("Non è ancora servito", "Not needed yet"),
    "riparazione_ricerca": (
        "Una cartella con dentro la copia di un'app è uscita dalla ricerca",
        "A folder holding a copy of an app was taken out of search",
    ),
    "riparazione_rimessa": (
        "Una cartella è stata rimessa fuori dalla ricerca",
        "A folder was taken out of search again",
    ),
    "sessioni_nome": ("Sessioni di Claude ({n})", "Claude sessions ({n})"),
    "sessioni_frase": (
        "{n} aperte · {peso} · {media} in media l'una",
        "{n} open · {peso} · {media} each on average",
    ),
    "servizio_nome": ("Servizio dei file", "File service"),
    "servizio_peso_frase": (
        "Si riavvia da solo sopra i {gb} GB",
        "Restarts on its own above {gb} GB",
    ),
    "lavoro_macos": ("Un servizio di macOS", "A macOS service"),
    "alle": ("alle {ora}", "as of {ora}"),
    "migliorare_vuoto": (
        "Niente da migliorare in 7 giorni. Guardati memoria, disco e lavori trattenuti alle {ora}.",
        "Nothing to improve in 7 days. Checked memory, disk and held-back jobs at {ora}.",
    ),
    "migliorare_disco": (
        "Il disco perde circa {gb} GB al giorno. A questo ritmo basta per {giorni} giorni.",
        "The disk is losing about {gb} GB a day. At this pace it lasts {giorni} days.",
    ),
    "migliorare_fermo": (
        "Il {data} alle {ora} il Mac ha trattenuto {cosa} con la memoria a {n} su 100. La memoria non lo chiedeva.",
        "{cosa} was held back on {data} at {ora} with memory at {n} of 100. Memory didn't call for it.",
    ),
    "chi_noi": ("Lo facciamo noi", "We do it"),
    "disco_frase": ("{libero} GB liberi su {totale}", "{libero} GB free of {totale}"),
    "disco_ritmo": (
        "In 7 giorni, giù di {gb} GB al giorno. A questo ritmo, circa {giorni} giorni.",
        "In 7 days, down {gb} GB a day. At this pace, about {giorni} days.",
    ),
    "disco_ritmo_senza_giorni": (
        "In 7 giorni, giù di {gb} GB al giorno.",
        "In 7 days, down {gb} GB a day.",
    ),
    "disco_non_scende": ("In 7 giorni non scende.", "Not going down in 7 days."),
    "disco_buchi": ("Misurato solo ad app aperta", "Measured only while the app is open"),
    "regole_vecchia": ("L'ultimo controllo è di più di un'ora fa", "Last check over an hour ago"),
    "regole_conto": ("Regole del Mac · {ok} su {n} a posto", "Mac rules · {ok} of {n} fine"),
    "regole_dal": ("dal {data}", "since {data}"),
    "regole_dal_almeno": ("almeno dal {data}", "since at least {data}"),
    "regole_scelta": ("Scelta tua", "Your choice"),
    "regole_sistemate_vuoto": (
        "Nessuna in 7 giorni. L'ultima il {data}.",
        "None in 7 days. The last on {data}.",
    ),
    "regole_sistemate_mai": ("Nessuna in 7 giorni.", "None in 7 days."),
    "striscia_inizio": ("la registrazione comincia il {data}", "record starts {data}"),
    "celle_nessun_dato": ("nessun dato", "no data"),
    "celle_a_posto": ("a posto", "fine"),
    "celle_riparata": ("riparata da sola", "fixed on its own"),
    "celle_da_guardare": ("da guardare", "to look at"),
    "celle_errore": ("errore", "error"),
    "regole_sempre_n": ("{n} regole sempre a posto in 7 giorni", "{n} rules always fine in 7 days"),
    "regole_sempre_1": ("1 regola sempre a posto in 7 giorni", "1 rule always fine in 7 days"),
    "memoria_7g_frase": (
        "Sopra {soglia} per {durata} in 7 giorni",
        "Above {soglia} for {durata} in 7 days",
    ),
    "memoria_7g_mai": ("Mai sopra {soglia} in 7 giorni", "Never above {soglia} in 7 days"),
    "swap_frase": (
        "Swap {adesso} GB adesso, al massimo {massimo} GB in 7 giorni",
        "Swap {adesso} GB now, at most {massimo} GB in 7 days",
    ),
    "durata_ore_min": ("{h} ore e {m} minuti", "{h} h {m} min"),
    "durata_ore": ("{h} ore", "{h} h"),
    "durata_min": ("{m} minuti", "{m} min"),
    "legenda_fermo": (
        "Fascia grigia, lì il numero della memoria non si è aggiornato",
        "Grey band, the memory number didn't update there",
    ),
    "fermo_adesso": (
        "La memoria segna {n} su 100 e non si aggiorna dalle {ora}.",
        "Memory reads {n} of 100 and hasn't updated since {ora}.",
    ),
    "verdetto_fermo_giu": (
        "La memoria compressa è scesa a {gb} GB.",
        "Compressed memory is down to {gb} GB.",
    ),
    "verdetto_fermo_pari": (
        "La memoria compressa è a {gb} GB.",
        "Compressed memory is at {gb} GB.",
    ),
    "numero_disco_nota_non_letta": ("ritmo non letto", "pace not read"),
    "scelte_tue_n_semplice": ("{n} scelte sono tue", "{n} choices are yours"),
    "scelte_tue_1_semplice": ("1 scelta è tua", "1 choice is yours"),
    "segno_servizio_non_registrato": (
        "riavviato, non dalla sua regola",
        "restarted, not by its rule",
    ),
    "fermi_non_letti": ("Trattenuti per la memoria · non letto", "Held back for memory · not read"),
    "fermo_non_partito": (
        "{cosa} · lavoro non partito, trattenuto per la memoria",
        "{cosa} didn't start, held back for memory",
    ),
    "fermo_soglia_cambiata": (
        "la soglia era {allora} allora, oggi è {oggi}, quindi non si giudica",
        "the limit was {allora} then, it is {oggi} now, so it isn't judged",
    ),
    "lavoro_a_orario": ("Un lavoro a orario", "A scheduled job"),
    "successo_non_letto": ("Non tutto si è potuto leggere.", "Not everything could be read."),
    "chi_non_registrato": ("non registrato", "not recorded"),
    "servizio_riavviato_non_registrato": (
        "Servizio dei file riavviato, non dalla sua regola",
        "File service restarted, not by its rule",
    ),
    "sessioni_nome_senza": ("Sessioni di Claude", "Claude sessions"),
    "lavoro_app_generico": ("Un'app", "An app"),
    "lavoro_script_generico": ("Uno script", "A script"),
    "lavoro_programma_generico": ("Un programma", "A program"),
    "lavoro_nostro_script": ("Un nostro script", "One of our scripts"),
    "migliorare_vuoto_senza_fermi": (
        "Niente da migliorare in 7 giorni. Guardati memoria e disco alle {ora}, i lavori trattenuti non si sono letti.",
        "Nothing to improve in 7 days. Checked memory and disk at {ora}, held-back jobs not read.",
    ),
    "migliorare_non_partito": (
        "Il {data} alle {ora} non è partito un lavoro a orario, {cosa}, con la memoria a {n} su 100. La memoria non lo chiedeva.",
        "{cosa} didn't start on {data} at {ora} with memory at {n} of 100. Memory didn't call for it.",
    ),
    "regole_sempre_n_dal": (
        "{n} regole sempre a posto dal {data}",
        "{n} rules always fine since {data}",
    ),
    "regole_sempre_1_dal": (
        "1 regola sempre a posto dal {data}",
        "1 rule always fine since {data}",
    ),
    "memoria_7g_frase_fermo": (
        "Sopra {soglia} per {durata} in 7 giorni, {fermo} col numero che non si aggiornava",
        "Above {soglia} for {durata} in 7 days, {fermo} of it with the number not updating",
    ),
    "non_letto": ("Non letto", "Not read"),
    "non_letto_telemetria": (
        "La storia della memoria non si legge.",
        "The memory history could not be read.",
    ),
    "non_letto_fermi": (
        "I lavori trattenuti non si leggono tutti.",
        "Held-back jobs could not all be read.",
    ),
    "non_letto_regole": ("Le regole del Mac non si leggono.", "The Mac rules could not be read."),
    "non_letto_giri": (
        "La registrazione delle regole del Mac non si legge.",
        "The record of the Mac rules could not be read.",
    ),
    "non_letto_registro": (
        "Quello che le regole del Mac hanno fatto da sole non si legge.",
        "What the Mac rules did on their own could not be read.",
    ),
    "non_letto_sessioni": (
        "Il peso delle sessioni non si legge.",
        "The weight of the sessions could not be read.",
    ),
    "non_letto_disco": ("La storia del disco non si legge.", "The disk history could not be read."),


    "vicino_disco": (
        "Il prossimo da tenere d'occhio è il disco, circa {giorni} giorni a questo ritmo. Compare qui sotto i {soglia} giorni.",
        "Next to watch is the disk, about {giorni} days at this pace. It shows up here under {soglia} days.",
    ),
    "sessioni_frase_albero": (
        "{n} aperte · {peso}, {albero} con quello che hanno lanciato",
        "{n} open · {peso}, {albero} with what they launched",
    ),
    "sessioni_frase_anello": (
        "{n} aperte · {peso} con quello che hanno lanciato",
        "{n} open · {peso} with what they launched",
    ),
    "resto_nome": ("Tutto il resto", "Everything else"),
    "resto_frase": (
        "Tutto il resto · {peso} · altre app, macOS e quello che le sessioni hanno lanciato",
        "Everything else · {peso} · other apps, macOS and what the sessions launched",
    ),
    "resto_frase_senza_sessioni": (
        "Tutto il resto · {peso} · altre app e macOS",
        "Everything else · {peso} · other apps and macOS",
    ),
    "peso_gb": "{n} GB",
    "peso_minimo": ("meno di 0,1 GB", "under 0.1 GB"),
    "peso_circa": ("circa {n} GB", "about {n} GB"),
    "segno_ceduto": ("in pausa", "paused"),
    "segno_fermato": ("fermato", "stopped"),
    "segno_non_partito": ("non partito", "didn't start"),
    "passo_in_frase": ("il passo {nome}", "the {nome} stage"),
    "segno_servizio_non_registrato_gb": (
        "riavviato, non dalla regola dei {gb} GB",
        "restarted, not by the {gb} GB rule",
    ),
    "servizio_riavviato_non_registrato_gb": (
        "Servizio dei file riavviato, non dalla regola dei {gb} GB",
        "File service restarted, not by the {gb} GB rule",
    ),
    "non_aggiornato": (
        "Stato del Mac non aggiornato. Ultima lettura alle {ora}.",
        "Mac status not updated. Last read at {ora}.",
    ),
    "non_risponde": (
        "Lo stato del Mac non ha risposto entro un minuto.",
        "Mac status didn't answer within a minute.",
    ),
    "stato_non_si_legge": (
        "Lo stato del Mac adesso non si legge.",
        "Mac status can't be read right now.",
    ),
    "non_si_legge_verdetto": (
        "Come sta il Mac adesso non si legge.",
        "How the Mac is doing can't be read right now.",
    ),
    "non_si_legge_figura": (
        "La memoria delle ultime 24 ore adesso non si legge.",
        "Memory over the last 24 hours can't be read right now.",
    ),
    "non_si_legge_successo": (
        "Che cosa è successo adesso non si legge.",
        "What happened can't be read right now.",
    ),
    "non_si_legge_chi_pesa": (
        "Chi usa la memoria adesso non si legge.",
        "What is using memory can't be read right now.",
    ),
    "non_si_legge_da_migliorare": (
        "Che cosa migliorare adesso non si legge.",
        "What's worth improving can't be read right now.",
    ),
    "memoria_figure_mancano": (
        "La memoria degli ultimi giorni adesso non si può mostrare.",
        "Memory over the last days can't be shown right now.",
    ),
    "disco_figura_manca": (
        "Il grafico del disco adesso non si può disegnare.",
        "The disk chart can't be drawn right now.",
    ),
    "servizio_regola_titolo": ("La regola del servizio dei file", "File service rule"),
    "corsia_ceduto": ("Hanno ceduto il posto alla memoria", "Paused to free memory"),
    "corsia_fermato": ("Fermati, memoria troppo alta", "Stopped, memory too high"),
    "corsia_oltre": ("Fermati, più memoria di quella data", "Stopped, more memory than given"),
    "corsia_non_partito": ("Lavori a orario non partiti", "Scheduled jobs that didn't start"),
    "corsia_riavvio": (
        "Servizio dei file, riavviato non dalla regola dei {gb} GB",
        "File service, restarted not by the {gb} GB rule",
    ),
    "corsia_riavvio_senza": (
        "Servizio dei file, riavviato non dalla sua regola",
        "File service, restarted not by its rule",
    ),
    "legenda_serviva": ("la memoria lo richiedeva", "memory called for it"),
    "legenda_non_serviva": ("la memoria non lo richiedeva", "memory didn't call for it"),
    "legenda_non_giudicato": (
        "non giudicato su una soglia della memoria",
        "not judged on a memory limit",
    ),
    "legenda_riavvio": (
        "un riavvio del servizio dei file, non un lavoro trattenuto",
        "a file service restart, not a held-back job",
    ),
    "legenda_numero_fermo": ("numero che non si aggiorna", "number not updating"),
    "legenda_di_cui_fermo": (
        "di cui col numero che non si aggiornava",
        "of which with the number not updating",
    ),
    "massimo_n": ("massimo {n}", "peak {n}"),
    "disco_soglia_attenzione": ("da guardare sotto il {n}% libero", "worth a look below {n}% free"),
    "disco_soglia_errore": ("critico sotto il {n}% libero", "critical below {n}% free"),
    "ore_senza_dato_n": ("Nessun dato per {n} ore", "No data for {n} h"),
    "ore_senza_dato_1": ("Nessun dato per 1 ora", "No data for 1 h"),
    "giorni_circa_n": ("circa {n} giorni", "about {n} days"),
    "giorni_circa_1": ("circa 1 giorno", "about 1 day"),
    "disco_soglie_frase": (
        "Il disco è da guardare sotto il {a}% libero, o quando al ritmo degli ultimi 7 giorni restano meno di {ga} giorni. È critico sotto il {e}% libero, o con meno di {ge} giorni. Le soglie si cambiano nelle Impostazioni.",
        "The disk is worth a look below {a}% free, or when at the pace of the last 7 days fewer than {ga} days are left. It is critical below {e}% free, or with fewer than {ge} days. The thresholds are changed in Settings.",
    ),
    "disco_soglie_frase_senza_giorni": (
        "Il disco è da guardare sotto il {a}% libero ed è critico sotto il {e}% libero. Le soglie si cambiano nelle Impostazioni.",
        "The disk is worth a look below {a}% free and is critical below {e}% free. The thresholds are changed in Settings.",
    ),
    "disco_ritmo_ore_n": (
        "Nelle ultime tre ore è sceso di circa {gb} GB l'ora, su {n} misure.",
        "In the last three hours it went down about {gb} GB an hour, over {n} readings.",
    ),
    "disco_ritmo_ore_1": (
        "Nelle ultime tre ore è sceso di circa {gb} GB l'ora, su 1 misura.",
        "In the last three hours it went down about {gb} GB an hour, over 1 reading.",
    ),
    "disco_ritmo_ore_senza_n": (
        "Nelle ultime tre ore è sceso di circa {gb} GB l'ora.",
        "In the last three hours it went down about {gb} GB an hour.",
    ),
    "durata_ora_1": ("1 ora", "1 h"),
    "durata_ora_1_min": ("1 ora e {m} minuti", "1 h {m} min"),
    "durata_ore_1min": ("{h} ore e 1 minuto", "{h} h 1 min"),
    "durata_ora_1_1min": ("1 ora e 1 minuto", "1 h 1 min"),
    "durata_min_1": ("1 minuto", "1 min"),
    "disco_ritmo_1": (
        "In 7 giorni, giù di {gb} GB al giorno. A questo ritmo, circa 1 giorno.",
        "In 7 days, down {gb} GB a day. At this pace, about 1 day.",
    ),
    "chiede_disco_autonomia_1": (
        "Al ritmo degli ultimi 7 giorni il disco basta per circa 1 giorno.",
        "At the pace of the last 7 days the disk lasts about 1 day.",
    ),
    "chiede_disco_ore_1": (
        "Al ritmo delle ultime ore il disco finisce fra circa 1 ora.",
        "At the pace of the last hours the disk runs out in about 1 hour.",
    ),
    "migliorare_disco_1": (
        "Il disco perde circa {gb} GB al giorno. A questo ritmo basta per 1 giorno.",
        "The disk is losing about {gb} GB a day. At this pace it lasts 1 day.",
    ),
    "migliorare_non_partito_generico": (
        "Il {data} alle {ora} non è partito un lavoro a orario con la memoria a {n} su 100. La memoria non lo chiedeva.",
        "A scheduled job didn't start on {data} at {ora} with memory at {n} of 100. Memory didn't call for it.",
    ),



    "foglio_pulizia": ("Pulizia", "Cleanup"),
    "pulizia_sottotitolo": (
        "Quello che resta da sistemare sul Mac, preso dalle tue attività. Il clic apre la task.",
        "What is left to sort out on the Mac, taken from your to-dos. Click one to open it.",
    ),
    "pulizia_valore_n": ("{n} da fare", "{n} to do"),
    "pulizia_valore_0": ("Tutto a posto", "All clear"),
    "pulizia_conto_chiave": ("{n} chiavi da cambiare", "{n} keys to change"),
    "pulizia_conto_chiave_1": ("1 chiave da cambiare", "1 key to change"),
    "pulizia_conto_spazio": ("{n} da pulire", "{n} to clean up"),
    "pulizia_conto_spazio_1": ("1 da pulire", "1 to clean up"),
    "pulizia_vecchia_oggi": ("La più vecchia è di oggi.", "The oldest is from today."),
    "pulizia_vecchia_1": (
        "La più vecchia aspetta da 1 giorno.",
        "The oldest has been waiting 1 day.",
    ),
    "pulizia_vecchia_n": (
        "La più vecchia aspetta da {n} giorni.",
        "The oldest has been waiting {n} days.",
    ),
    "pulizia_aspetta_oggi": ("aggiunta oggi", "added today"),
    "pulizia_aspetta_1": ("aspetta da 1 giorno", "waiting 1 day"),
    "pulizia_aspetta_n": ("aspetta da {n} giorni", "waiting {n} days"),
    "pulizia_gruppo_chiave": ("Chiavi da cambiare", "Keys to change"),
    "pulizia_gruppo_spazio": ("Da pulire", "To clean up"),
    "pulizia_vuoto_chiave": ("Nessuna chiave da cambiare.", "No keys to change."),
    "pulizia_vuoto_spazio": ("Niente da pulire.", "Nothing to clean up."),
    "pulizia_chiuse_titolo": ("Chiuse negli ultimi 7 giorni", "Closed in the last 7 days"),
    "pulizia_chiusa": "{stato} · {data}",
    "pulizia_chiusa_senza_stato": ("chiusa", "closed"),
    "pulizia_vuoto": ("Nessuna task per la pulizia del Mac.", "No cleanup tasks for the Mac."),
    "pulizia_figura_titolo": ("Da quanto aspettano", "How long they've been waiting"),
    "pulizia_figura_asse": ("giorni di attesa", "days waiting"),
    "pulizia_figura_nota": (
        "Un punto per task, il colore dice la priorità.",
        "One dot per task, the color shows the priority.",
    ),
    "pulizia_apri": ("Apri la task", "Open the task"),
    "non_letto_pulizia": (
        "Le task della pulizia non si leggono.",
        "Cleanup tasks could not be read.",
    ),
}
STATO_MAC_IT: dict[str, str] = scegli(_STATO_MAC, "it")
STATO_MAC_EN: dict[str, str] = scegli(_STATO_MAC, "en")
STATO_MAC: dict[str, str] = scegli(_STATO_MAC)









_IMPOSTAZIONI: Coppie = {
    "sezione_generali": ("Generali", "General"),
    "sezione_avvisi": ("Avvisi", "Notifications"),
    "sezione_attivita": ("Attività", "Tasks"),
    "sezione_inspiration": "Inspiration",
    "sezione_run": ("Run", "Runs"),
    "sezione_fonti": ("Fonti", "Sources"),
    "sezione_mac": "Mac",
    "sezione_permessi": ("Permessi", "Permissions"),
    "sezione_avanzate": ("Avanzate", "Advanced"),
    "foglio_full": "Full run",
    "foglio_controlli": ("Controlli automatici", "Automatic checks"),
    "foglio_drive": "Google Drive",
    "foglio_plaud": "Plaud",
    "foglio_rilettura": ("Rilettura", "Re-reading"),
    "foglio_memoria": ("Memoria", "Memory"),
    "foglio_disco": ("Disco", "Disk"),
    "foglio_cambiate": ("Cambiate", "Changed"),
    "foglio_file": ("File", "Files"),
    "vale_subito": ("Subito", "Now"),

    "vale_entro_15": ("Entro 15 min", "Within 15 min"),
    "vale_frase_entro_15": (
        "I controlli lo prendono al prossimo risveglio, entro 15 minuti.",
        "The checks pick it up when they next wake, within 15 minutes.",
    ),
    "vale_step": ("Prossimo step", "Next step"),
    "vale_run": ("Prossimo run", "Next run"),
    "vale_scarico": ("Prossimo scarico", "Next download"),
    "vale_installazione": ("Prossima installazione", "Next install"),
    "vale_giro": ("Prossimo giro", "Next round"),
    "vale_frase_subito": ("Vale appena la cambi.", "It applies as soon as you change it."),
    "vale_frase_step": (
        "Vale dal prossimo step, anche nel run che sta girando.",
        "It applies from the next step, even in a run that is already going.",
    ),
    "vale_frase_run": ("Vale dal prossimo run.", "It applies from the next run."),
    "vale_frase_scarico": (
        "Vale dal prossimo scarico di questa fonte, anche lanciato dal terminale.",
        "It applies from the next download of this source, including one launched from the terminal.",
    ),
    "vale_frase_installazione": (
        "Vale alla prossima installazione dell'app.",
        "It applies at the next install of the app.",
    ),

    "vale_frase_giro": (
        "Vale dal prossimo giro del blog.",
        "It applies from the blog's next round.",
    ),
    "clic_stadi_fonti": ("Per stadio e per fonte", "By step and source"),
    "clic_altro": ("Altro", "More"),
    "come_sopra": (
        "Se non li cambi vale il numero di sopra.",
        "Unless you change them, the number above applies.",
    ),
    "disco_libero": ("Spazio libero", "Free space"),
    "disco_giorni": (
        "Giorni che restano al ritmo della settimana",
        "Days left at this week's pace",
    ),
    "controlli_ogni": ("Ogni fonte, ogni", "Each source, every"),

    "kb_senza_conio": (
        "Fonti che non fanno nascere persone nuove",
        "Sources that don't create new people",
    ),

    "avvisi_ripetizioni": ("Ripetizioni e crediti", "Repeats and credits"),
    "avvisi_certificato_blog": ("Certificato e blog", "Certificate and blog"),

    "ore_fra": ("alle", "to"),

    "ore_davanti": ("dalle", "from"),

    "torna_a": ("Torna a {valore}", "Back to {valore}"),
    "torna_alle": ("Torna alle {ora}", "Back to {ora}"),
    "torna_all": ("Torna all'{ora}", "Back to {ora}"),
    "torna_acceso": ("Torna ad acceso", "Back to on"),
    "torna_spento": ("Torna a spento", "Back to off"),
    "torna_come_sopra": ("Torna ai mesi di sopra", "Back to the months above"),
    "torna_controlli_di_notte": ("Torna a nessun controllo di notte", "Back to no checks at night"),
    "cambiate_vuota": ("Tutto è al valore di partenza.", "Everything is at its starting value."),
    "traccia_chi": ("Cambiata da {chi} {quando} alle {ora}", "Changed by {chi} {quando} at {ora}"),
    "traccia_senza_chi": ("Cambiata {quando} alle {ora}", "Changed {quando} at {ora}"),
    "traccia_te": ("te", "you"),

    "traccia_agente": ("un agente", "an agent"),

    "traccia_prima": ("Cambiata prima, non si sa quando.", "Changed earlier, when is not known."),
    "oggi": ("oggi", "today"),
    "ieri": ("ieri", "yesterday"),
    "effetto_subito": ("Già in uso.", "Already in use."),
    "effetto_disco": ("Già in uso in Stato del Mac.", "Already in use in Mac status."),
    "aspetta_step": ("Aspetta il prossimo step.", "Waiting for the next step."),
    "aspetta_run": ("Aspetta il prossimo run.", "Waiting for the next run."),
    "aspetta_scarico": ("Aspetta il prossimo scarico.", "Waiting for the next download."),
    "aspetta_installazione": (
        "Aspetta la prossima installazione.",
        "Waiting for the next install.",
    ),
    "aspetta_giro": ("Aspetta il prossimo giro.", "Waiting for the next round."),
    "aspetta_controllo": ("Aspetta il prossimo controllo.", "Waiting for the next check."),
    "letta_scarico": (
        "Letta dallo scarico partito {quando} alle {ora}.",
        "Read by the download started {quando} at {ora}.",
    ),
    "dopo_run": (
        "Un run è partito {quando} alle {ora}, dopo il cambio.",
        "A run started {quando} at {ora}, after the change.",
    ),
    "dopo_scarico": (
        "Uno scarico è partito {quando} alle {ora}, dopo il cambio.",
        "A download started {quando} at {ora}, after the change.",
    ),
    "dopo_installazione": (
        "L'app è stata installata {quando} alle {ora}, dopo il cambio.",
        "The app was installed {quando} at {ora}, after the change.",
    ),
    "dopo_giro": (
        "La mail di riepilogo è partita {quando} alle {ora}, dopo il cambio.",
        "The summary mail went out {quando} at {ora}, after the change.",
    ),
    "ultimo_controllo": ("Ultimo controllo {quando} alle {ora}.", "Last check {quando} at {ora}."),
    "rifiuto_fra": ("Fra {min} e {max} {unita}.", "Between {min} and {max} {unita}."),
    "rifiuto_fra_senza_unita": ("Fra {min} e {max}.", "Between {min} and {max}."),
    "rifiuto_fra_o_come_sopra": (
        "Fra {min} e {max} {unita}, o come sopra.",
        "Between {min} and {max} {unita}, or same as above.",
    ),
    "rifiuto_acceso": ("Acceso o spento.", "On or off."),
    "errore_sconosciuta": ("Questa impostazione non c'è.", "This setting doesn't exist."),
    "cartella_senza_motore": (
        f"In questa cartella non c'è il motore di {_NOME_APP.SIGLA}. Non è cambiato niente.",
        f"This folder doesn't have {_NOME_APP.SIGLA}'s engine. Nothing changed.",
    ),
    "cartella_torna": (
        "Torna alla cartella trovata all'avvio",
        "Back to the folder found at start",
    ),
}
IMPOSTAZIONI_IT: dict[str, str] = scegli(_IMPOSTAZIONI, "it")
IMPOSTAZIONI_EN: dict[str, str] = scegli(_IMPOSTAZIONI, "en")
IMPOSTAZIONI: dict[str, str] = scegli(_IMPOSTAZIONI)











_PERMESSI: Coppie = {

    "nome_accessibilita": ("Accessibilità", "Accessibility"),
    "nome_schermo": ("Registrazione schermo", "Screen Recording"),
    "nome_input": ("Monitoraggio input", "Input Monitoring"),
    "nome_eventi": ("Invio eventi", "Send events"),


    "nome_avvisi": ("Notifiche", "Notifications"),
    "nome_microfono": ("Microfono", "Microphone"),
    "nome_disco": ("Accesso completo al disco", "Full Disk Access"),
    "nome_chrome_js": (
        "JavaScript da eventi Apple in Chrome",
        "JavaScript from Apple Events in Chrome",
    ),

    "nome_chrome_js_breve": ("JavaScript da eventi Apple", "JavaScript from Apple Events"),
    "nome_chrome_profilo": ("Profilo «{nome}»", "Profile «{nome}»"),
    "nome_portachiavi": ("Portachiavi sbloccato", "Keychain unlocked"),
    "nome_portachiavi_servizi": (
        "Chiavi dei servizi nel Portachiavi",
        "Service keys in the Keychain",
    ),
    "nome_automazione": ("Automazione › {target}", "Automation › {target}"),
    "nome_app_chrome": "Chrome",

    "serve_accessibilita": (
        "Così gli agenti possono fare clic e scrivere nelle altre app.",
        "So the agents can click and type in other apps.",
    ),
    "serve_schermo": (
        "Così gli agenti possono fotografare lo schermo per le prove e le istantanee.",
        "So the agents can take pictures of the screen for checks and snapshots.",
    ),
    "serve_input": (
        "Così gli agenti possono sentire tastiera e mouse.",
        "So the agents can read the keyboard and mouse.",
    ),
    "serve_eventi": (
        "Così gli agenti possono mandare tasti e clic alle altre app.",
        "So the agents can send keys and clicks to other apps.",
    ),
    "serve_avvisi": (
        "Così {app} ti avvisa quando un run finisce, una fase chiude o un automatismo non riesce.",
        "So {app} tells you when a run ends, a phase closes or an automation fails.",
    ),
    "serve_microfono": (
        "Così puoi rispondere a voce sugli spunti e dettare le task.",
        "So you can answer Inspiration items by voice and dictate tasks.",
    ),
    "serve_disco": (
        "Per leggere Mail, Messaggi, Safari e le cartelle protette. Oggi nessuno script lo usa.",
        "To read Mail, Messages, Safari and the protected folders. No script uses it today.",
    ),
    "serve_chrome_js": (
        "Così gli scarichi leggono le schede di DocuSign, Tactiq e Plaud.",
        "So the downloads can read the DocuSign, Tactiq and Plaud tabs.",
    ),
    "serve_chrome_profilo": (
        "Serve solo nel profilo dove apri DocuSign, Tactiq e Plaud.",
        "Needed only in the profile where you open DocuSign, Tactiq and Plaud.",
    ),
    "serve_portachiavi": (
        "Così i servizi leggono le loro chiavi senza chiederti la password.",
        "So the services read their keys without asking for your password.",
    ),
    "serve_portachiavi_servizi": (
        "Le chiavi che i servizi leggono.",
        "The keys the services read.",
    ),
    "serve_ae_chrome": (
        "Così gli agenti leggono le pagine di DocuSign, Tactiq e Plaud in Chrome e ricollegano gli "
        "abbonamenti.",
        "So the agents can read DocuSign, Tactiq and Plaud pages in Chrome and reconnect the "
        "subscriptions.",
    ),
    "serve_ae_systemevents": (
        "Così gli agenti portano Chrome davanti e fanno i clic del ricollegamento.",
        "So the agents can bring Chrome forward and click to reconnect the subscriptions.",
    ),
    "serve_ae_finder": (
        "Così gli script aprono cartelle e file.",
        "So the scripts can open folders and files.",
    ),
    "serve_ae_app": (
        "Così {target} si chiude e si riapre quando la aggiorniamo.",
        "So {target} can be quit and reopened when we update it.",
    ),
    "serve_ae_se_stessa": (
        "Così l'aggiornamento dall'app chiude {app} e apre la versione nuova.",
        "So updating from the app can quit {app} and open the new version.",
    ),

    "se_manca_accessibilita": (
        "Senza, il ricollegamento degli abbonamenti si ferma.",
        "Without it reconnecting the subscriptions stops.",
    ),
    "se_manca_schermo": (
        "Senza, le foto dello schermo si fermano.",
        "Without it the screen pictures stop.",
    ),
    "se_manca_input": "",
    "se_manca_eventi": ("Senza, i clic si fermano.", "Without it the clicks stop."),
    "se_manca_avvisi": (
        "Senza, gli avvisi non arrivano.",
        "Without it notifications don't arrive.",
    ),
    "se_manca_microfono": (
        "Senza, la registrazione non parte.",
        "Without it recording doesn't start.",
    ),
    "se_manca_disco": "",
    "se_manca_chrome_js": (
        "Senza, gli scarichi di DocuSign, Tactiq e Plaud non leggono le pagine.",
        "Without it the DocuSign, Tactiq and Plaud downloads can't read the pages.",
    ),
    "se_manca_chrome_profilo": "",
    "se_manca_portachiavi": (
        "Senza, i servizi non leggono le loro chiavi.",
        "Without it the services can't read their keys.",
    ),
    "se_manca_portachiavi_servizi": (
        "Senza, i servizi che le usano si fermano.",
        "Without them the services that use them stop.",
    ),
    "se_manca_ae_chrome": (
        "Senza, gli scarichi da Chrome e il ricollegamento si fermano.",
        "Without it the Chrome downloads and reconnecting stop.",
    ),
    "se_manca_ae_systemevents": (
        "Senza, i clic del ricollegamento si fermano.",
        "Without it the reconnecting clicks stop.",
    ),
    "se_manca_ae_finder": "",
    "se_manca_ae_app": (
        "Senza, l'aggiornamento non chiude l'app.",
        "Without it updating doesn't quit the app.",
    ),
    "se_manca_ae_se_stessa": (
        "Senza, l'aggiornamento non chiude l'app.",
        "Without it updating doesn't quit the app.",
    ),

    "pannello_accessibilita": ("Accessibilità", "Accessibility"),
    "pannello_eventi": ("Accessibilità", "Accessibility"),
    "pannello_schermo": ("Registrazione schermo", "Screen Recording"),
    "pannello_input": ("Monitoraggio input", "Input Monitoring"),
    "pannello_automazione": ("Automazione", "Automation"),
    "pannello_microfono": ("Microfono", "Microphone"),
    "pannello_disco": ("Accesso completo al disco", "Full Disk Access"),
    "pannello_avvisi": ("Notifiche", "Notifications"),
    "pulsante": ("Apri {pannello}", "Open {pannello}"),
    "percorso_avvisi": (
        "Impostazioni di Sistema › Notifiche › {app}, accendi Consenti notifiche",
        "System Settings › Notifications › {app}, turn on Allow notifications",
    ),
    "percorso_microfono": (
        "Privacy e sicurezza › Microfono, accendi {app}",
        "Privacy & Security › Microphone, turn on {app}",
    ),
    "percorso_accessibilita": (
        "Privacy e sicurezza › Accessibilità, accendi {app}",
        "Privacy & Security › Accessibility, turn on {app}",
    ),
    "percorso_eventi": (
        "Privacy e sicurezza › Accessibilità, accendi {app}",
        "Privacy & Security › Accessibility, turn on {app}",
    ),
    "percorso_schermo": (
        "Privacy e sicurezza › Registrazione schermo e audio di sistema, accendi {app}",
        "Privacy & Security › Screen & System Audio Recording, turn on {app}",
    ),
    "percorso_input": (
        "Privacy e sicurezza › Monitoraggio input, accendi {app}",
        "Privacy & Security › Input Monitoring, turn on {app}",
    ),
    "percorso_automazione": (
        "Privacy e sicurezza › Automazione › {app}, accendi {target}",
        "Privacy & Security › Automation › {app}, turn on {target}",
    ),
    "percorso_disco": (
        "Privacy e sicurezza › Accesso completo al disco, {app}",
        "Privacy & Security › Full Disk Access, {app}",
    ),
    "percorso_chrome_js": (
        "In Chrome, Vista › Sviluppatore › Consenti JavaScript da eventi Apple",
        "In Chrome, View › Developer › Allow JavaScript from Apple Events",
    ),
    "piu": (
        "Se {app} non è nell'elenco, premi + e sceglila in Applicazioni.",
        "If {app} isn't in the list, press + and choose it in Applications.",
    ),

    "stato_dato": ("attivo", "on"),
    "stato_dato_scelta": ("attivo, scelta tua", "on, your choice"),
    "stato_manca": ("spento", "off"),
    "stato_negato": ("negato", "denied"),
    "stato_da_dare": ("mai chiesto", "never asked"),
    "stato_non_misurabile": ("non si controlla adesso", "can't be checked now"),
    "stato_non_misurabile_da_qui": ("non si controlla da qui", "not checked from here"),
    "stato_non_si_legge": ("non si legge", "can't be read"),

    "stato_si_misura_nell_app": ("controllo…", "checking…"),
    "stato_scelta_tua": ("non attivo, scelta tua", "not on, your choice"),
    "stato_da_riaprire": ("da riaprire", "to reopen"),

    "stato_app_da_controllare": ("Ancora da controllare", "Not checked yet"),


    "app_da_attivare": ("{n} da attivare", "{n} to turn on"),
    "app_niente_da_attivare": ("Niente da attivare", "Nothing to turn on"),
    "sottotitolo": ("Che cosa macOS lascia fare a {app}.", "What macOS lets {app} do."),
    "sottotitolo_e": ("e", "and"),
    "non_serve": ("a {app} non serve", "not needed by {app}"),
    "solo_con_system_events": (
        "si controlla solo con System Events aperto",
        "checked only while System Events is open",
    ),

    "stesso_interruttore": (
        "stesso interruttore dell'Accessibilità",
        "same switch as Accessibility",
    ),

    "si_carica": ("Controllo i permessi…", "Checking permissions…"),
    "tutti": (
        "I permessi ci sono tutti. Non devi fare niente.",
        "All permissions are on. Nothing for you to do.",
    ),
    "controllati": ("Controllati alle {ora}.", "Checked {ora}."),
    "app_alle": ("{app} alle {ora}.", "{app} as of {ora}."),
    "verdetto_n": (
        "{n} permessi da attivare, uno alla volta.",
        "{n} permissions to turn on, one at a time.",
    ),
    "verdetto_1": ("1 permesso da attivare.", "1 permission to turn on."),
    "prossimo": ("Prossimo · {posizione} di {di}", "Next · {posizione} of {di}"),
    "titolo_guida": "{app} · {nome}",
    "salta": ("Salta, è una mia scelta", "Skip, my choice"),
    "aspetto": ("Ti aspetto in Impostazioni di Sistema.", "Waiting for you in System Settings."),
    "ricontrolla": ("Ricontrolla", "Check again"),
    "controllo": ("Controllo…", "Checking…"),
    "attivo_accessibilita": ("Accessibilità attiva per {app}.", "Accessibility is on for {app}."),
    "attivo_schermo": (
        "Registrazione schermo attiva per {app}.",
        "Screen Recording is on for {app}.",
    ),
    "attivo_input": ("Monitoraggio input attivo per {app}.", "Input Monitoring is on for {app}."),
    "attivo_eventi": ("Invio eventi attivo per {app}.", "Send events is on for {app}."),
    "attivo_avvisi": ("Notifiche attive per {app}.", "Notifications are on for {app}."),
    "attivo_microfono": ("Microfono attivo per {app}.", "Microphone is on for {app}."),
    "attivo_automazione": (
        "Automazione di {target} attiva per {app}.",
        "Automation of {target} is on for {app}.",
    ),
    "attivo_chrome_js": (
        "JavaScript da eventi Apple attivo in Chrome.",
        "JavaScript from Apple Events is on in Chrome.",
    ),
    "attivo_disco": (
        "Accesso completo al disco attivo per {app}.",
        "Full Disk Access is on for {app}.",
    ),
    "ancora_spento": (
        "Ancora spento. Hai acceso {app} nell'elenco?",
        "Still off. Did you turn on {app} in the list?",
    ),
    "ancora_spento_chrome": (
        "Ancora spento. L'hai spuntato nel menu di Chrome?",
        "Still off. Did you tick it in the Chrome menu?",
    ),
    "lo_controlla_minuto": (
        "Questo lo controlla {app}. Compare qui entro un minuto.",
        "{app} checks this itself. It shows here within a minute.",
    ),
    "lo_controlla_dopo": (
        "Questo lo controlla {app}. Compare qui al suo prossimo aggiornamento.",
        "{app} checks this itself. It shows here at its next update.",
    ),


    "lo_ricontrolla_aggiornando": (
        "{app} lo ricontrolla quando si aggiorna. Fino ad allora qui vedi l'ultimo controllo.",
        "{app} rechecks this when it is updated. Until then this page shows the last check.",
    ),
    "vale_dopo_riaprire": (
        "Attivo. Vale dopo che chiudi e riapri {app}.",
        "On. It works after you quit and reopen {app}.",
    ),
    "rimetti": ("Rimettilo fra i da fare", "Put it back"),
    "al_giorno": ("al {data}", "as of {data}"),
    "non_controllato_dal": ("Non controllato dal {data}", "Not checked since {data}"),
    "oggi_n": ("Oggi ne hai attivati {n}.", "You turned on {n} today."),
    "oggi_1": ("Oggi ne hai attivato 1.", "You turned on 1 today."),
    "nessun_permesso": (
        "{app} non ha bisogno di permessi speciali",
        "{app} needs no special permission",
    ),
    "vedi_tutti": ("Vedi tutti i permessi ›", "See all permissions ›"),
    "tutti_i_permessi": ("Tutti i permessi", "All permissions"),

    "errore_strumento": (
        "Lo strumento dei permessi non si legge.",
        "The permissions tool can't be read.",
    ),
    "errore_app": (
        "Fra i permessi non c'è l'app {app}.",
        "There's no app called {app} among the permissions.",
    ),
    "errore_voce": (
        "Fra i permessi di {app} non c'è {voce}.",
        "{app} has no permission called {voce}.",
    ),
    "errore_azione": ("Non conosco l'azione {azione}.", "There's no action called {azione}."),
}
PERMESSI_IT: dict[str, str] = scegli(_PERMESSI, "it")
PERMESSI_EN: dict[str, str] = scegli(_PERMESSI, "en")
PERMESSI: dict[str, str] = scegli(_PERMESSI)





_NOTTE: Coppie = {
    "nome_run": ("Full run di notte", "Night full run"),
    "titolo": ("Stanotte", "Last night"),
    "riga_partito": (
        "Partito alle {inizio}, ancora in corso.",
        "Started at {inizio}, still running.",
    ),
    "riga_chiuso": (
        "Partito alle {inizio}, finito alle {fine}.",
        "Started at {inizio}, finished at {fine}.",
    ),
    "riga_chiuso_male": (
        "Partito alle {inizio}, finito alle {fine} senza chiudere tutto.",
        "Started at {inizio}, finished at {fine} without closing everything.",
    ),
    "riga_fermato": (
        "Partito alle {inizio}, fermato alle {fine}.",
        "Started at {inizio}, stopped at {fine}.",
    ),
    "riga_interrotto": (
        "Partito alle {inizio}, interrotto prima della fine.",
        "Started at {inizio}, cut off before the end.",
    ),
    "riga_non_partito": ("Non partito. {motivo}", "Didn't start. {motivo}"),
    "riga_aspetta": (
        "Non ancora partito. {motivo} Riprova fra mezz'ora.",
        "Not started yet. {motivo} It tries again in half an hour.",
    ),
    "manca_servizio": (
        "Acceso, ma manca il servizio del Mac che lo fa partire.",
        "On, but the Mac service that starts it is missing.",
    ),
    "motivo_fuori_orario": ("Fuori dalle ore della notte.", "Outside the night hours."),
    "motivo_nessun_passaggio": (
        "Nelle ore della notte il Mac dormiva o era spento.",
        "During the night hours the Mac was asleep or off.",
    ),
    "motivo_domenica": (
        "La notte fra sabato e domenica salta per il backup.",
        "The night between Saturday and Sunday is skipped for the backup.",
    ),
    "motivo_run_recente": (
        "Un Full run era finito da poco.",
        "A Full run had finished shortly before.",
    ),
    "motivo_occupato": ("Girava già qualcosa ({chi}).", "Something was already running ({chi})."),
    "motivo_mac_in_uso": ("Il Mac era in uso.", "The Mac was in use."),
    "motivo_memoria": ("La memoria del Mac era troppo piena.", "The Mac's memory was too full."),
    "motivo_batteria": ("Il Mac andava a batteria.", "The Mac was on battery."),
    "motivo_lancio": ("Il lancio non è riuscito.", "The launch didn't work."),
    "motivo_registro": (
        "Il registro dei run non si leggeva, e senza non si sa se un run è già partito.",
        "The run log couldn't be read, and without it there is no telling whether a run already started.",
    ),
    "motivo_gia_fatto": ("Stanotte è già partito.", "It already started tonight."),
    "motivo_spento": ("", ""),
    "chi_backup": ("il backup", "the backup"),
    "chi_run": ("un run", "a run"),
    "chi_controlli": ("un giro dei controlli", "a round of checks"),
}


NOTTE_IT: dict[str, str] = scegli(_NOTTE, "it")
NOTTE_EN: dict[str, str] = scegli(_NOTTE, "en")
NOTTE: dict[str, str] = scegli(_NOTTE)

""















from __future__ import annotations

import os as _os
import sys as _sys




_CARTELLA = _os.path.dirname(_os.path.abspath(globals().get("__file__") or "sb_progetti_parole.py"))
if _CARTELLA not in _sys.path:
    _sys.path.insert(0, _CARTELLA)
from sb_lingua import Coppie, inglese, scegli  # noqa: E402



from sb_nomi_edizione import TER  # noqa: E402


NOMI = ("PROGETTI",)


_PAROLE_PAGINA: Coppie = {
    "titolo": ("Progetti", "Projects"),
    "sottotitolo": (
        "A che punto è ogni progetto e chi aspetta chi.",
        "Where each project stands and who is waiting for whom.",
    ),
    "letto_alle": ("aggiornato alle {ora}", "updated at {ora}"),
    "letto_il": ("aggiornato il {giorno} alle {ora}", "updated on {giorno} at {ora}"),
    "in_lettura": ("sto aggiornando", "updating"),
    "non_riletto": (
        "L'aggiornamento di adesso non è riuscito. Restano i dati aggiornati {quando}.",
        "This update did not work. The data updated {quando} stays on screen.",
    ),
    "quando_alle": ("alle {ora}", "at {ora}"),
    "quando_il": ("il {giorno} alle {ora}", "on {giorno} at {ora}"),
    "rileggi": ("Aggiorna", "Refresh"),
    "rileggi_aiuto": ("Aggiorna adesso tutti i progetti.", "Refreshes every project now."),
    "vuoto": ("Nessun progetto nel registro.", "No projects in the register."),
    "scegli": (
        "Un clic su un progetto apre qui la sua testata. Due clic aprono la scheda intera.",
        "One click on a project opens its header here. Two clicks open the full card.",
    ),
    "errore": (
        "I progetti non si leggono. Il motore non ha risposto come doveva.",
        "The projects can't be read. The engine did not respond as it should.",
    ),
    "errore_memoria": (
        "Il Mac è carico e il motore dei progetti si è fermato per non pesare. Si riprova alla prossima lettura.",
        "The Mac is busy and the projects engine stopped so as not to weigh on it. It tries again at the next reading.",
    ),
    "errore_motore": (
        "Il motore dei progetti si è fermato su un errore. Il dettaglio è nel log dell'app.",
        "The projects engine stopped on an error. The details are in the app log.",
    ),
    "guasti_una": (
        "Non ha risposto {fonti}, quello che viene da lì può essere vecchio.",
        "{fonti} did not answer, what comes from there may be old.",
    ),
    "guasti_n": (
        "Non hanno risposto {fonti}, quello che viene da lì può essere vecchio.",
        "{fonti} did not answer, what comes from there may be old.",
    ),
    "e": ("e", "and"),
    "fonte_altra": ("un'altra fonte", "another source"),
    "fonti": {
        "gh": "GitHub",
        "GitHub": "GitHub",
        "pannelli": (f"i pannelli {TER.it.di}", f"the {TER.en.davanti} panes"),
        "controllore": ("il controllore delle sessioni", "the session controller"),
        "sessioni": ("le sessioni", "the sessions"),
        "transcript": ("le conversazioni delle sessioni", "the session conversations"),
        "cartelle di lavoro": ("le cartelle di lavoro", "the work folders"),
        "richieste": ("il registro delle richieste", "the register of requests"),
        "diario": ("il diario delle sessioni", "the session diary"),
        "spunti": ("gli spunti di Inspiration", "the Inspiration ideas"),
        "pagine": ("il registro delle pagine", "the register of pages"),
        "task": ("le task", "the tasks"),
        "registro dei progetti": ("il registro dei progetti", "the register of projects"),
    },
    "aiuto_numero_zero": ("Nessun progetto ti aspetta.", "No project is waiting for you."),
    "aiuto_numero_uno": ("1 progetto ti aspetta.", "1 project is waiting for you."),
    "aiuto_numero_n": ("{n} progetti ti aspettano.", "{n} projects are waiting for you."),
    "area_altri": ("Altri", "Other"),
    "progetti_uno": ("un progetto", "one project"),
    "progetti_n": ("{n} progetti", "{n} projects"),

    "domande_senza_progetto": ("Domande senza progetto", "Questions without a project"),
    "domande_senza_progetto_aiuto": (
        "Domande che ti aspettano da sessioni non ancora legate a un progetto.",
        "Questions waiting for you from sessions not yet linked to a project.",
    ),
    "domande_una": ("una domanda", "one question"),
    "domande_n": ("{n} domande", "{n} questions"),
    "domanda_dalla_sessione": ("dalla sessione «{nome}»", "from the session “{nome}”"),

    "domande_riservate_una": ("una domanda riservata", "one private question"),
    "domande_riservate_n": ("{n} domande riservate", "{n} private questions"),
    "aspetta_te_uno": ("uno ti aspetta", "one is waiting for you"),
    "aspettano_te_n": ("{n} ti aspettano", "{n} waiting for you"),
    "tipo_progetto": ("progetto", "project"),
    "tipo_programma": ("programma", "programme"),
    "tipo_fronte": ("fronte, va avanti sempre", "front, it always goes on"),
    "tipo_figlio": ("progetto del programma", "project of the programme"),
    "dentro": ("dentro {nome}", "inside {nome}"),
    "programma_uno": ("programma · un progetto", "programme · one project"),
    "programma_n": ("programma · {n} progetti", "programme · {n} projects"),
    "dove": ("Dove si deve arrivare", "Where it has to get to"),
    "parole_tue": ("parole tue", "your words"),
    "alla_scoperta": ("si parte alla scoperta", "starting by exploring"),
    "dal": ("dal {quando}", "since {quando}"),
    "aspetta_te": ("Ti aspetta", "Waiting for you"),
    "aspetta": ("Aspetta {chi}", "Waiting for {chi}"),
    "aspetta_dentro_uno": (
        "ti aspetta dai progetti dentro",
        "waiting for you in the projects inside",
    ),

    "aspetta_dentro_un_progetto": (
        "ti aspetta da un progetto dentro",
        "waiting for you in one project inside",
    ),
    "aspetta_dentro_n": (
        "ti aspetta da {n} progetti dentro",
        "waiting for you in {n} projects inside",
    ),
    "dentro_riga": ("ti aspetta da «{nome}»", "waiting for you in “{nome}”"),


    "progetti_dentro_uno": (
        "{n} progetti, uno dentro un programma",
        "{n} projects, one inside a programme",
    ),
    "progetti_dentro_n": (
        "{n} progetti, {d} dentro i programmi",
        "{n} projects, {d} inside programmes",
    ),

    "conta_tutti_uno": ("un progetto", "one project"),
    "conta_tutti_n": (
        "{n} progetti, anche quelli dentro i programmi",
        "{n} projects, including those inside programmes",
    ),

    "dentro_riga_tanti": ("ti aspetta da {nomi}", "waiting for you in {nomi}"),
    "dentro_altri_uno": ("e un altro", "and one more"),
    "dentro_altri_n": ("e altri {n}", "and {n} more"),

    "testata_scopo": ("Scopo", "Purpose"),
    "testata_obiettivo": ("Obiettivo", "Goal"),
    "testata_esce": ("Che cosa esce", "What comes out"),
    "testata_chiuso": ("Quando è chiuso", "When it is closed"),
    "obiettivo_manca": ("Obiettivo non ancora scritto", "No goal written yet"),
    "esce_altre_una": ("e un'altra nella scheda intera", "and one more in the full card"),
    "esce_altre_n": ("e altre {n} nella scheda intera", "and {n} more in the full card"),
    "chiuso_altri_uno": ("e un altro nella scheda intera", "and one more in the full card"),
    "chiuso_altri_n": ("e altri {n} nella scheda intera", "and {n} more in the full card"),
    "forse_te": ("Forse ti aspetta", "Maybe waiting for you"),
    "forse_nota": (
        "da una sessione non ancora confermata come di questo progetto",
        "from a session not yet confirmed as part of this project",
    ),
    "proposta": ("Proposta aperta", "Open offer"),
    "altre_una": ("un'altra attesa nella scheda intera", "one more wait in the full card"),
    "altre_n": ("altre {n} attese nella scheda intera", "{n} more waits in the full card"),
    "hai_risposto": ("Hai risposto il {quando}", "You answered on {quando}"),
    "ultima": ("Ultima cosa", "Last thing"),
    "chi": ("Ci lavorano", "Working on it"),
    "chi_nessuno": ("nessuna sessione al lavoro adesso", "no session working right now"),
    "chiuse": ("Sessioni chiuse", "Closed sessions"),
    "chiuse_altre_una": ("e un'altra", "and one more"),
    "chiuse_altre_n": ("e altre {n}", "and {n} more"),
    "sessione_chiusa": ("chiusa", "closed"),
    "passate_una": ("ci è passata una sessione", "one session passed by"),
    "passate_n": ("ci sono passate {n} sessioni", "{n} sessions passed by"),
    "tappe_dichiarate": (
        "tappe date per fatte, nessuna con una prova da aprire",
        "stages marked done, none with a proof you can open",
    ),

    "da_misurare": ("da misurare", "not measured yet"),
    "da_misurare_sotto": ("senza tappe né conto", "no stages or count"),
    "fuori_da_misurare": ("{n} da misurare fuori", "{n} not measured yet, left out"),
    "fuori_da_misurare_uno": ("1 da misurare fuori", "1 not measured yet, left out"),
    "leg_da_misurare": ("da misurare", "not measured yet"),
    "tappe_fatte_uno": ("1 tappa fatta su {n}", "1 stage done out of {n}"),
    "tappe_fatte_n": ("{f} tappe fatte su {n}", "{f} stages done out of {n}"),
    "rileggere_una": ("una voce della scheda da aggiornare", "one item of the card to update"),
    "rileggere_n": ("{n} voci della scheda da aggiornare", "{n} items of the card to update"),
    "chiusura": ("Chiusura proposta", "Proposed closure"),
    "chiusura_vale": ("resta aperto finché non lo chiudi tu", "it stays open until you close it"),
    "dal_diario": ("dal diario", "from the diary"),
    "link_altri_uno": ("un altro link nella scheda intera", "one more link in the full card"),
    "link_altri_n": ("altri {n} link nella scheda intera", "{n} more links in the full card"),
    "apri_scheda": ("Apri la scheda intera", "Open the full card"),
    "torna": ("Torna ai progetti", "Back to projects"),
    "scheda_in_lettura": ("apro la scheda intera", "opening the full card"),
    "scheda_errore": (
        "La scheda di questo progetto non si legge adesso.",
        "The card of this project can't be read right now.",
    ),
    "non_trovato": (
        "Questo progetto non c'è nel registro dei progetti.",
        "This project is not in the register of projects.",
    ),
    "letto_il_campo": ("aggiornato il {giorno}", "updated on {giorno}"),
    "da_rileggere": ("da rileggere", "to read again"),
    "proposto": ("proposto", "proposed"),

    "voci_proposte_nota": (
        "letto nelle fonti, non ancora detto da te",
        "read in the sources, not yet said by you",
    ),
    "uso": (
        "uso progetti [scheda <id> | storia <id> | contesto <id> | sessione <id> | indice | "
        "cerca <testo> | chiudi | riapri | pausa | riprendi | tieni | lega | slega | ritira | nasce | dice | scarta | "
        "ripesca]",
        "usage progetti [scheda <id> | storia <id> | contesto <id> | sessione <id> | indice | "
        "cerca <testo> | chiudi | riapri | pausa | riprendi | tieni | lega | slega | ritira | nasce | dice | scarta | "
        "ripesca]",
    ),

    "gruppo_chiusi": ("Chiusi", "Closed"),
    "gruppo_riservati": ("Progetti riservati", "Private projects"),
    "riservato_dettagli": (
        "riservato, i dettagli sono nella scheda intera",
        "private, the details are in the full card",
    ),
    "tipo_chiusura_fatto": ("fatto", "done"),
    "tipo_chiusura_finito_prima": ("finito prima", "finished early"),
    "tipo_chiusura_annullato": ("annullato", "cancelled"),
    "tipo_chiusura_superato": ("superato o assorbito", "superseded or absorbed"),
    "tipo_chiusura_unito": ("unito in un altro", "merged into another"),
    "tipo_chiusura_lasciato": ("lasciato", "dropped"),

    "misura_testo": ("{f} fatti su {n}", "{f} done out of {n}"),
    "misura_testo_unita": ("{f} su {n} {unita}", "{f} of {n} {unita}"),

    "misura_da_letta": ("letta da un agente", "read by an agent"),
    "misura_da_cruscotto": ("dal conto del cruscotto", "from the dashboard count"),

    "tocca_a_te": ("tocca a te", "your turn"),
    "fuori_dall_elenco": ("non ancora nell'elenco", "not in the list yet"),
    "sessione_riservata": ("una sessione riservata", "a private session"),

    "storia_versione": (
        "versione {n} della pagina «{titolo}»",
        "version {n} of the page “{titolo}”",
    ),
    "storia_versioni": (
        "versioni dalla {a} alla {b} della pagina «{titolo}»",
        "versions {a} to {b} of the page “{titolo}”",
    ),
    "storia_sessione": ("lavoro nella sessione «{nome}»", "work in the session “{nome}”"),
    "storia_sessione_senza": ("lavoro in una sessione", "work in a session"),

    "cosa_sessione_nome": ("sessione col nome dato da te", "session with the name you gave it"),
    "cosa_cartella_consegne": ("cartella di lavoro", "work folder"),
    "cosa_pagina_nuova": ("pagina nuova", "new page"),
    "cosa_richiesta_nuova": ("richiesta nuova", "new request"),
    "cosa_richiesta": ("richiesta", "request"),


    "cosa_tema": ("tema di una riunione", "meeting topic"),
    "prova_tema": ("dalla riunione", "from the meeting"),
    "prova_tema_minuti": ("dalla riunione, minuti {testo}", "from the meeting, minutes {testo}"),
    "prova_tema_battute": ("dalla riunione, battute {testo}", "from the meeting, lines {testo}"),
    "vista_anche_uno": ("vista anche in un altro posto", "also seen in one other place"),
    "perche_nominata": ("la sessione è nominata nella scheda", "the session is named in the card"),
    "perche_coppia": ("stessa coppia di cartelle", "same pair of folders"),
    "perche_tema": ("dal tema di una riunione", "from a meeting topic"),
    "perche_sessione_pagina": (
        "è il progetto della sua sessione",
        "it is the project of its session",
    ),

    "parere_nuovo": ("forse un progetto nuovo, «{nome}»", "maybe a new project, “{nome}”"),
    "parere_nuovo_senza_nome": ("forse un progetto nuovo", "maybe a new project"),
    "parere_nessuno": (
        "nessun progetto adatto fra quelli che ci sono",
        "no fitting project among the existing ones",
    ),
    "parere_troppi": (
        "tocca troppi progetti per sceglierne uno",
        "it touches too many projects to pick one",
    ),

    "esito_chiudi": ("Chiuso «{nome}», {tipo}.", "Closed “{nome}”, {tipo}."),
    "esito_riapri": ("Riaperto «{nome}».", "Reopened “{nome}”."),
    "esito_pausa": ("«{nome}» in pausa.", "“{nome}” paused."),
    "esito_riprendi": ("«{nome}» ripreso.", "“{nome}” picked up again."),
    "esito_tieni": ("«{nome}» resta aperto.", "“{nome}” stays open."),
    "esito_lega": ("Legato a «{nome}».", "Linked to “{nome}”."),
    "esito_lega_debole": ("Legato anche a «{nome}».", "Also linked to “{nome}”."),
    "esito_slega": ("Tolto da «{nome}».", "Removed from “{nome}”."),
    "esito_ritira": (
        "Il legame con «{nome}» torna com'era.",
        "The link with “{nome}” is back as it was.",
    ),
    "esito_nasce": ("Nato «{nome}».", "Created “{nome}”."),
    "esito_dice": ("Scritto in «{nome}».", "Written in “{nome}”."),


    "esito_priorita": ("«{nome}» ora è {p}.", "“{nome}” is now {p}."),
    "esito_priorita_tolta": (
        "«{nome}» torna alla priorità proposta, {p}.",
        "“{nome}” goes back to the proposed priority, {p}.",
    ),
    "esito_priorita_nessuna": ("«{nome}» ora è senza priorità.", "“{nome}” now has no priority."),
    "priorita_progetto_0": ("P0, emergenza", "P0, emergency"),
    "priorita_progetto_1": ("P1, alta", "P1, high"),
    "priorita_progetto_2": ("P2, media", "P2, medium"),
    "priorita_progetto_3": ("P3, bassa", "P3, low"),
    "priorita_parola_0": ("emergenza", "emergency"),
    "priorita_parola_1": ("alta", "high"),
    "priorita_parola_2": ("media", "medium"),
    "priorita_parola_3": ("bassa", "low"),

    "priorita_menu_titolo": ("Priorità", "Priority"),
    "forma_elenco": ("Elenco", "List"),
    "forma_sequenza": ("Prima e dopo", "Before and after"),
    "priorita_progetto_senza": ("senza priorità", "no priority"),
    "priorita_progetto_proposta": ("proposta", "proposed"),
    "priorita_progetto_aiuto": (
        "P0 è un'emergenza, lasci tutto e fai solo quella. P1 alta, P2 media, P3 bassa.",
        "P0 is an emergency, you drop everything and do only that. P1 high, P2 medium, P3 low.",
    ),
    "priorita_progetto_p0_dentro": ("dentro c'è una P0, «{nome}»", "a P0 inside, “{nome}”"),
    "priorita_progetto_p0_dentro_tanti": ("dentro ci sono {n} P0", "{n} P0s inside"),
    "priorita_progetto_p0_task_una": ("una task P0", "one P0 task"),
    "priorita_progetto_p0_task_n": ("{n} task P0", "{n} P0 tasks"),
    "ordine_priorita": ("Priorità", "Priority"),
    "ordine_priorita_aiuto": (
        "Prima le P0, poi P1, P2 e P3. A pari priorità prima quello che ti aspetta, poi quello "
        "che tocca a te, poi la scadenza più vicina. Quelli in pausa stanno in fondo.",
        "P0 first, then P1, P2 and P3. With the same priority, first what is waiting for you, then "
        "what is your turn, then the nearest deadline. Those on hold go to the bottom.",
    ),

    "ordine_tocca": ("Prima chi ti aspetta", "Waiting for you first"),
    "ordine_tocca_aiuto": (
        "Prima quelli che ti aspettano, poi quelli che toccano a te, poi per priorità.",
        "First those waiting for you, then those where it is your turn, then by priority.",
    ),
    "ordine_scadenza": ("Prima le scadenze vicine", "Nearest deadline first"),
    "ordine_scadenza_aiuto": (
        "Prima la scadenza più vicina, da oggi in avanti. Le task già scadute non contano qui.",
        "The nearest deadline first, from today on. Tasks already overdue do not count here.",
    ),
    "ordine_ultima": ("Prima i mossi di recente", "Recently moved first"),
    "ordine_ultima_aiuto": ("Prima quelli mossi più di recente.", "The most recently moved first."),

    "ordine_avanzamento_meno": ("Prima i più indietro", "Least done first"),
    "ordine_avanzamento_meno_aiuto": (
        "Prima quelli più lontani dall'obiettivo, quelli da misurare in fondo. A pari "
        "punto, per priorità.",
        "Furthest from the goal first, those not measured yet at the bottom. At the same "
        "point, by priority.",
    ),
    "ordine_avanzamento_piu": ("Prima i più avanti", "Most done first"),
    "ordine_avanzamento_piu_aiuto": (
        "Prima quelli più vicini all'obiettivo, quelli da misurare in fondo. A pari "
        "punto, per priorità.",
        "Closest to the goal first, those not measured yet at the bottom. At the same point, "
        "by priority.",
    ),
    "ordine_nome": ("Nome", "Name"),
    "ordine_nome_aiuto": ("In ordine di nome.", "By name."),

    "ordine_menu": ("Ordine · {ordine}", "Order · {ordine}"),
    "ordine_menu_aiuto": (
        "Come mettere in fila i progetti. La scelta resta anche quando riapri l'app.",
        "How to line up the projects. The choice stays when you reopen the app.",
    ),
    "raggruppa_aree": ("Raggruppa per area", "Group by area"),
    "raggruppa_aree_aiuto": (
        "Spento, una lista sola per tutte le aree, così le P0 di ogni area stanno in cima. Finché "
        "non scegli, con l'ordine Priorità è spento e con gli altri acceso.",
        "Off, a single list for all the areas, so the P0s of every area are at the top. Until you "
        "choose, it is off with the Priority order and on with the others.",
    ),
    "altro_menu": ("Altro", "More"),
    "mostra_menu": ("Mostra · {filtro}", "Show · {filtro}"),
    "filtro_priorita_da_confermare": ("Priorità da confermare", "Priorities to confirm"),

    "in_padre": ("in «{nome}»", "in “{nome}”"),

    "priorita_conferma": ("Conferma {p}", "Confirm {p}"),
    "priorita_menu_togli": ("Nessuna priorità", "No priority"),
    "priorita_perche": ("Perché {p} · {perche}", "Why {p} · {perche}"),

    "priorita_tua_aiuto": (
        "{voce}, detta da te{quando}. Un clic per cambiarla, oppure i tasti 0, 1, 2, 3.",
        "{voce}, set by you{quando}. One click to change it, or the keys 0, 1, 2, 3.",
    ),
    "priorita_proposta_aiuto": (
        "{voce}, proposta{quando} e non ancora detta da te. Un clic per confermarla o cambiarla.",
        "{voce}, proposed{quando} and not yet set by you. One click to confirm or change it.",
    ),
    "priorita_quando": (" il {quando}", " on {quando}"),

    "priorita_diversa_aiuto": (
        "Dopo la tua scelta è stata proposta {p} · {perche}",
        "After your choice {p} was proposed · {perche}",
    ),
    "priorita_nessuna_aiuto": (
        "Nessuna priorità. Un clic per darla, oppure i tasti 0, 1, 2, 3.",
        "No priority. One click to give it, or the keys 0, 1, 2, 3.",
    ),
    "p0_dentro_chip": ("dentro", "inside"),

    "figura_p0_dentro_aiuto": (
        "compresi i progetti con una P0 dentro",
        "including the projects with a P0 inside",
    ),
    "da_misurare_corto": ("da misurare", "to measure"),

    "tappe_in_corso": ("{n} tappe avviate", "{n} stages started"),
    "tappe_in_corso_uno": ("1 tappa avviata", "1 stage started"),
    "tappe_in_corso_aiuto": (
        "Tappe avviate che il numero non conta ancora. Dicono che il lavoro c'è, non quanto ne "
        "manca.",
        "Stages started that the number does not count yet. They say the work is there, not how "
        "much is left.",
    ),
    "esito_scarta": (
        "Non torna più fra le cose da collegare.",
        "It will not come back among the things to link.",
    ),
    "esito_ripesca": ("Torna fra le cose da collegare.", "It is back among the things to link."),
    "esito_niente": ("Era già così, non ho scritto niente.", "It was already so, nothing written."),
    "esito_gia_fatto": (
        "Questo gesto era già scritto, non l'ho rifatto.",
        "This gesture was already written, not done again.",
    ),

    "errore_gesto": (
        "Il gesto non è passato. Il dettaglio è nel log dell'app.",
        "The gesture did not go through. The details are in the app log.",
    ),
    "errore_non_letto": (
        "Il registro dei progetti ha righe che non si leggono, il progetto potrebbe esserci. Non ho "
        "scritto niente.",
        "The register of projects has lines that can't be read, the project may be there. Nothing "
        "written.",
    ),
    "errore_registro_illeggibile": (
        "Il registro dei progetti non si legge adesso. Non ho scritto niente.",
        "The register of projects can't be read right now. Nothing written.",
    ),
    "errore_cambiato_intanto": (
        "Il progetto è cambiato mentre lo guardavi. Rileggi e rifai il gesto.",
        "The project changed while you were looking at it. Read again and redo the gesture.",
    ),
    "errore_gia_chiuso": (
        "Il progetto è già chiuso. Per chiuderlo in un altro modo si riapre e si richiude.",
        "The project is already closed. To close it another way, reopen it and close it again.",
    ),
    "errore_non_chiuso": (
        "Il progetto non è chiuso, non c'è niente da riaprire.",
        "The project is not closed, there is nothing to reopen.",
    ),
    "errore_chiuso_niente_pausa": (
        "Un progetto chiuso non va in pausa. Si riapre prima.",
        "A closed project is not paused. Reopen it first.",
    ),
    "errore_tipo_sconosciuto": (
        "Questo modo di chiudere non c'è.",
        "This way of closing does not exist.",
    ),
    "errore_unito_senza_in": (
        "Per unirlo serve il progetto in cui va.",
        "To merge it, the project it goes into is needed.",
    ),
    "errore_sposta_senza_in": (
        "Per spostare il lavoro serve il progetto in cui va.",
        "To move the work, the project it goes into is needed.",
    ),
    "errore_in_se_stesso": (
        "Un progetto non si unisce in se stesso.",
        "A project is not merged into itself.",
    ),
    "errore_in_un_figlio": (
        "Un progetto non va in un progetto che sta dentro di lui.",
        "A project does not go into a project that is inside it.",
    ),
    "errore_in_chiuso": ("Il progetto in cui va è chiuso.", "The project it goes into is closed."),
    "errore_residuo_vuoto": (
        "Scrivi che cosa resta, anche solo «niente».",
        "Write what is left, even just “nothing”.",
    ),
    "errore_prova_vuota": ("Scrivi perché lo chiudi.", "Write why you close it."),
    "errore_riservato": (
        "Un progetto riservato non si sceglie da qui.",
        "A private project can't be chosen from here.",
    ),
    "errore_padre_chiuso": ("Il programma scelto è chiuso.", "The chosen programme is closed."),
    "errore_padre_ciclo": (
        "Un progetto non va dentro se stesso o dentro un progetto che sta dentro di lui.",
        "A project does not go inside itself or inside a project that is inside it.",
    ),
    "errore_nome_vuoto": ("Il progetto ha bisogno di un nome.", "The project needs a name."),
    "errore_campo_non_ammesso": (
        "Questo campo non si scrive da qui.",
        "This field is not written from here.",
    ),
    "errore_valore_non_valido": (
        "Il valore non va bene per questo campo.",
        "The value is not right for this field.",
    ),
    "errore_chiave_non_valida": (
        "Questa cosa non si lega a un progetto.",
        "This thing is not linked to a project.",
    ),
    "errore_chiave_non_ammessa": (
        "Questa cosa non si lega a un progetto da qui. Una task cambia progetto in Attività.",
        "This thing is not linked to a project from here. A task changes project in Tasks.",
    ),
    "errore_forte_altrove": (
        "La sessione lavora già per {nomi}. Spostala o lasciala dov'è.",
        "The session is already working on {nomi}. Move it or leave it where it is.",
    ),
    "errore_negata_dalla_persona": (
        "Avevi tolto questa cosa dal progetto, resta tolta.",
        "You had removed this from the project, it stays removed.",
    ),

    "errore_annulla_non_valido": (
        "Questo annulla non torna con il gesto che dovrebbe togliere, non ho scritto niente.",
        "This undo does not match the gesture it should remove, nothing written.",
    ),
    "errore_priorita_non_valida": (
        "La priorità va da P0 a P3.",
        "The priority goes from P0 to P3.",
    ),
    "errore_priorita_solo_della_persona": (
        "La priorità la scegli solo tu, le altre restano proposte.",
        "Only you choose the priority, the others stay proposals.",
    ),

    "errore_dove_solo_della_persona": (
        "Dove si arriva lo scrivi tu, le altre frasi restano lette.",
        "Only you write where it gets to, the other sentences stay read.",
    ),
    "errore_dove_senza_fonti": (
        "Una frase letta su dove si arriva dice da dove viene, non ho scritto niente.",
        "A read sentence on where it gets to says where it comes from, nothing written.",
    ),
    "errore_p0_senza_fatto": (
        "Una P0 proposta deve dire il fatto che ferma tutto, la cosa rotta o la scadenza.",
        "A proposed P0 must say the fact that stops everything, the broken thing or the deadline.",
    ),

    "sez_panoramica": ("Panoramica", "Overview"),
    "sez_tappe": ("Tappe", "Stages"),
    "sez_persone": ("Persone e decisioni", "People and decisions"),
    "sez_materiali": ("Materiali", "Materials"),
    "sez_dettagli": ("Dettagli", "Details"),
    "sez_dentro": ("Progetti dentro", "Projects inside"),

    "carta_scopo": ("Scopo", "Purpose"),
    "carta_obiettivo": ("Obiettivo", "Goal"),
    "carta_output": ("Output atteso", "Expected output"),
    "carta_chiuso": ("Quando è chiuso", "When it is closed"),
    "carta_analisi": ("L'analisi, le otto domande", "The first analysis, eight questions"),
    "carta_dividere": ("Da dividere", "To split"),
    "carta_adesso": ("Che cosa si fa adesso", "What is being done now"),
    "carta_tappe": ("Le tappe verso l'obiettivo", "The stages toward the goal"),
    "carta_persone": ("Persone", "People"),
    "carta_decisioni": ("Decisioni prese", "Decisions taken"),
    "carta_scadenze": ("Scadenze", "Deadlines"),
    "carta_documentazione": ("Documentazione", "Documentation"),
    "carta_requisiti": ("Requisiti", "Requirements"),
    "carta_pagine": ("Pagine", "Pages"),
    "carta_sessioni": ("Sessioni", "Sessions"),
    "carta_cartelle": ("Cartelle", "Folders"),
    "carta_link": ("Altri link", "Other links"),
    "carta_repo": ("Repo", "Repos"),

    "carta_riunioni": ("Dalle riunioni", "From meetings"),
    "tema_minuti": ("minuti {testo}", "minutes {testo}"),
    "tema_battute": ("battute {testo}", "lines {testo}"),
    "tema_superato": ("sostituito da una rilettura", "replaced by a later reading"),
    "tema_senza_titolo": ("Tema senza titolo", "Untitled topic"),
    "carta_perimetro": ("Perimetro", "Scope"),
    "carta_vincoli": ("Vincoli", "Constraints"),
    "carta_rischi": ("Rischi", "Risks"),
    "carta_come": ("Come si lavora qui", "How work is done here"),
    "carta_dipende": ("Dipende da", "Depends on"),
    "carta_blocca": ("Blocca", "Blocks"),
    "carta_fonti": ("Fonti lette", "Sources read"),
    "carta_dentro": ("I progetti del programma", "The projects of the programme"),
    "carta_ordine": ("Chi viene prima di chi", "What comes before what"),
    "carta_ordine_nota": (
        "una linea va da un progetto a quello che lo aspetta",
        "a line goes from a project to the one waiting for it",
    ),
    "carta_attese": ("Chi aspetta chi", "Who is waiting for whom"),
    "carta_rileggere": ("Da aggiornare", "To update"),
    "rileggere_nota": (
        "nel progetto sono successe cose nuove dopo",
        "new things happened in the project since",
    ),

    "sponsor": "Sponsor",
    "chi_decide": ("Chi decide", "Who decides"),
    "chi_gestisce": ("Chi lo gestisce", "Who runs it"),
    "ci_lavorano": ("Ci lavorano", "Working on it"),
    "stakeholder": ("Altri coinvolti", "Others involved"),
    "dentro_perimetro": ("dentro", "in"),
    "fuori_perimetro": ("fuori", "out"),
    "strada": ("strada · {testo}", "way out · {testo}"),
    "tappa_fatta": ("fatta", "done"),
    "tappa_meta": ("a metà", "half way"),
    "tappa_da_fare": ("da fare", "to do"),

    "tappa_avviata": ("avviata", "started"),
    "tappa_con_prova": ("con prova", "with proof"),
    "tappa_dichiarata": ("dichiarata", "declared"),
    "tappa_esterna": ("dipende da altri", "depends on others"),
    "peso_grande": ("tappa grande", "big stage"),
    "peso_media": ("tappa media", "medium stage"),
    "peso_piccola": ("tappa piccola", "small stage"),
    "peso_figlio": ("peso {peso} nel programma", "weight {peso} in the programme"),
    "sessione_viva": ("viva", "live"),
    "sessione_debole": ("ci è passata", "passed by"),
    "analisi_si": ("con risposta", "answered"),
    "analisi_no": ("senza risposta", "not answered"),

    "link_Pagina": ("Pagina", "Page"),
    "link_Cartella": ("Cartella", "Folder"),
    "link_Sessione": ("Sessione", "Session"),
    "link_Repo": "Repo",
    "link_PR": "PR",
    "link_Task": "Task",

    "fasi": [
        ("immaginato", "imagined"),
        ("analisi iniziale", "analysis"),
        ("in to-do", "to do"),
        ("in corso", "in progress"),
        ("verifica", "review"),
        ("chiuso", "closed"),
    ],
    "fasi_corte": [
        ("immaginato", "imagined"),
        ("analisi", "analysis"),
        ("to-do", "to do"),
        ("in corso", "in progress"),
        ("verifica", "review"),
        ("chiuso", "closed"),
    ],

    "campi": {
        "tipo": ("il tipo", "the type"),
        "fase": ("la fase", "the phase"),
        "modo": ("il modo", "the way"),
        "adesso": ("che cosa si fa adesso", "what is being done now"),
        "tappe": ("le tappe", "the stages"),
        "analisi": ("l'analisi", "the analysis"),
        "scopo": ("lo scopo", "the purpose"),
        "obiettivo": ("l'obiettivo", "the goal"),
        "output_atteso": ("l'output atteso", "the expected output"),
        "requisiti": ("i requisiti", "the requirements"),
        "perimetro": ("il perimetro", "the scope"),
        "vincoli": ("i vincoli", "the constraints"),
        "rischi": ("i rischi", "the risks"),
        "persone": ("le persone", "the people"),
        "quando_chiuso": ("quando è chiuso", "when it is closed"),
        "dipende_da": ("da che cosa dipende", "what it depends on"),
        "blocca": ("che cosa blocca", "what it blocks"),
        "documentazione": ("la documentazione", "the documentation"),
        "brief_iniziale": ("il brief iniziale", "the first brief"),
        "come_inizia": ("come inizia", "how it starts"),
        "come_si_lavora": ("come si lavora", "how work is done"),
        "divisione": ("la divisione", "the split"),
        "dove_si_arriva": ("dove si arriva", "where it gets to"),
        "altri_link": ("i link", "the links"),
        "chiusura_letta": ("la chiusura", "the closure"),
        "priorita": ("la priorità", "the priority"),
    },
    "mesi": [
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
    ],
}
_IT: dict = scegli(_PAROLE_PAGINA, "it")

_EN: dict = scegli(_PAROLE_PAGINA, "en")








_PAROLE_SEZIONE: Coppie = {
    "adesso": ("Adesso", "Now"),
    "adesso_altre": ("e altre {n}", "and {n} more"),
    "aggiungi": ("Aggiungi", "Add"),
    "anche_in": ("Anche in «{a}»", "Also in “{a}”"),
    "andato_in": ("il lavoro è andato in «{nome}» ›", "the work went to “{nome}” ›"),
    "annulla": ("Annulla", "Undo"),
    "annulla_aiuto": (
        "Annulla l'ultimo gesto (⌘Z quando non stai scrivendo in un campo)",
        "Undo the last gesture (⌘Z when you are not typing in a field)",
    ),
    "annulla_foglio": ("Annulla", "Cancel"),
    "annullato": ("Annullato.", "Undone."),
    "apri_figli": ("Mostra i progetti dentro", "Show the projects inside"),
    "apri_in_attivita": ("Apri in Attività ›", "Open in Tasks ›"),
    "apri_progetto": ("Apri il progetto «{nome}»", "Open the project “{nome}”"),
    "apri_quello": ("Apri quello", "Open that one"),
    "area_scegli": ("scegli", "choose"),
    "area_tutte": ("Tutte le aree", "All areas"),
    "area_tutte_corto": ("Tutte le aree", "All areas"),
    "area_una": "Area {nome}",
    "arrivo_in_parole": ("detto solo a parole", "named in words only"),
    "aspetta_programma": ("Aspettano il programma", "Wait for the programme"),
    "aspetta_programma_aiuto": (
        "Restano aperti, i segnali di oggi non li ripropongono.",
        "They stay open, today's signals won't propose them again.",
    ),
    "aspetta_programma_uno": ("Aspetta", "Wait"),
    "cerca": (
        "Cerca fra i {n} progetti, anche dentro i programmi",
        "Search the {n} projects, also inside programmes",
    ),
    "che_cosa_non_fatto": ("Che cosa non è fatto", "What is not done"),
    "chiudere_titolo": ("✖ Chiudere «{nome}»", "✖ Close “{nome}”"),
    "chiudi_domanda": (
        "Questo progetto ha una domanda che ti aspetta. Chiuso, non conta più.",
        "This project has a question waiting for you. Once closed, it no longer counts.",
    ),
    "chiudi_il_progetto": ("✖ Chiudi il progetto", "✖ Close the project"),
    "chiudi_pannello": ("Chiudi il pannello", "Close the panel"),
    "chiudi_riga": ("Togli questa riga", "Remove this line"),
    "chiudi_scelta": ("✖ Chiudi", "✖ Close"),
    "chiudi_scelta_aiuto": (
        "Un clic segna la chiusura come «{tipo}», la freccina sceglie un altro tipo.",
        "One click marks the closure as “{tipo}”, the arrow picks another type.",
    ),
    "chiudi_tutti": ("✖ Chiudi tutti", "✖ Close all"),
    "chiuso": ("Chiuso.", "Closed."),
    "chiusura_rifiutata": (
        "Hai detto che resta aperto{quando}. I segnali di prima non lo ripropongono.",
        "You said it stays open{quando}. The earlier signals don't propose it again.",
    ),
    "collegare_conto": (
        "da collegare, {n} con un progetto proposto",
        "to link, {n} with a proposed project",
    ),
    "collegare_intro": (
        "Cose nate di recente senza un progetto. Un clic le lega.",
        "Things created recently without a project. One click links them.",
    ),
    "collegare_non_arriva": (
        "Le cose da collegare non arrivano ancora dal motore.",
        "The things to link don't come from the engine yet.",
    ),
    "collegare_vuoto": ("Nessuna cosa nuova da collegare.", "Nothing new to link."),
    "come_si_chiude": ("Come si chiude", "How it closes"),
    "conferma_lo_stesso": ("Confermala lo stesso", "Confirm it anyway"),
    "conferma_scelte": ("Conferma le {n} scelte", "Confirm the {n} choices"),
    "corsia_altre": ("Altro", "Other"),
    "corsia_analisi": ("In analisi", "In analysis"),
    "corsia_analisi_aiuto": (
        "Si sa che cosa si vuole, non ancora come ci si arriva.",
        "It is known what is wanted, not yet how to get there.",
    ),
    "corsia_fermi": ("Fermi, da decidere", "Stalled, to decide"),
    "corsia_fermi_aiuto": (
        "Avevano dei fatti, poi più niente. Chiudi, lasci fermo o riprendi con una task.",
        "They had facts, then nothing more. Close, leave stalled or pick up with a task.",
    ),
    "corsia_finiti": ("Finiti, da confermare", "Finished, to confirm"),
    "corsia_finiti_aiuto": (
        "Sembrano finiti, superati o uniti. Restano aperti finché non li chiudi.",
        "They look finished, superseded or merged. They stay open until you close them.",
    ),
    "corsia_mai": (
        "Più {n} progetti dentro un programma non ancora partiti, in grigio chiaro nella barra.",
        "Plus {n} projects inside a programme not started yet, light grey in the bar.",
    ),
    "corsia_mai_uno": (
        "Più un progetto dentro un programma non ancora partito, in grigio chiaro nella barra.",
        "Plus one project inside a programme not started yet, light grey in the bar.",
    ),
    "corsia_pagine": ("Pagine", "Pages"),
    "corsia_registro": ("Registro", "Register"),
    "corsia_repo": ("Codice", "Code"),
    "corsia_sessioni": ("Sessioni", "Sessions"),
    "corsia_task": ("Task", "Tasks"),
    "cose_nuove": ("Cose nuove · {n}", "New things · {n}"),
    "crea": ("Crea", "Create"),
    "crea_lo_stesso": ("Crea lo stesso", "Create anyway"),
    "da_chi": ("Da chi è assorbito", "Absorbed by"),
    "da_confermare": ("da confermare", "to confirm"),
    "da_confermare_aiuto": (
        "Sembra da chiudere. Resta aperto finché non lo chiudi tu.",
        "It looks ready to close. It stays open until you close it.",
    ),
    "da_confermare_chip": ("✖ da confermare", "✖ to confirm"),
    "dash_aspetta_uno": ("Quello che ti aspetta {dove}.", "The one waiting for you {dove}."),
    "dash_aspettano": ("ti aspettano", "are waiting for you"),
    "dash_aspettano_dove": (
        "Fra quelli che aspettano te, {analisi} in analisi e {chiusure} con la chiusura proposta stanno nelle corsie.",
        "Of those waiting for you, {analisi} in analysis and {chiusure} with a closure proposed are in the lanes.",
    ),
    "dash_aspettano_dove_un_punto": (
        "Fra quelli che aspettano te, {analisi} in analisi e {chiusure} con la chiusura proposta stanno nelle corsie.",
        "Of those waiting for you, {analisi} in analysis and {chiusure} with a closure proposed are in the lanes.",
    ),
    "dash_dove_analisi": ("è in analisi", "is in analysis"),
    "dash_dove_chiusura": ("ha una chiusura proposta", "has a closure proposed"),
    "dash_dove_punto": ("è un punto della figura", "is a dot in the figure"),
    "dash_figura": (
        "Quanto manca all'obiettivo, un punto per progetto",
        "How far to the goal, one dot per project",
    ),
    "dash_figura_nota": (
        "I progetti in analisi ({analisi}) e quelli con la chiusura proposta ({chiusure}) stanno nelle corsie qui sotto.",
        "The projects in analysis ({analisi}) and those with a closure proposed ({chiusure}) are in the lanes below.",
    ),
    "dash_figura_nota_uno": (
        "I progetti in analisi ({analisi}) e quelli con la chiusura proposta ({chiusure}) stanno nelle corsie qui sotto.",
        "The projects in analysis ({analisi}) and those with a closure proposed ({chiusure}) are in the lanes below.",
    ),
    "dash_numero": (
        "progetti in tutto · {righe} nell'elenco e {dentro} dentro i programmi",
        "projects in all · {righe} in the list and {dentro} inside programmes",
    ),
    "dash_numero_solo": ("progetti in tutto", "projects in all"),

    "dash_numero_parti": (
        "{righe} nell'elenco e {dentro} dentro i programmi",
        "{righe} in the list and {dentro} inside programmes",
    ),
    "decidere_fermi": ("Fermi · {n}", "Stalled · {n}"),
    "decidere_finiti": ("Sembrano finiti · {n}", "Look finished · {n}"),
    "decidere_intro": (
        "Qui chiudi i progetti che sembrano finiti o che sono fermi, e vedi dove va il loro lavoro. Prima della tua scelta non si chiude niente.",
        "Here you close the projects that look finished or that are stalled, and see where their work goes. Nothing closes before your choice.",
    ),
    "decidere_mai": ("Non ancora partiti · {n}", "Not started yet · {n}"),
    "decidere_nessuno": ("nessuno", "none"),
    "decidere_non_arriva": (
        "Le chiusure proposte non arrivano ancora dal motore.",
        "The proposed closures don't come from the engine yet.",
    ),
    "decidere_nota": (
        "Ogni scelta si ribalta dalla scheda.",
        "Each choice can be reversed from the card.",
    ),
    "decidere_vuoto": ("Nessuna chiusura proposta adesso.", "No closure proposed right now."),
    "decise_su": ("decise su {n}", "decided out of {n}"),
    "dentro_link": ("dentro «{nome}» ›", "inside “{nome}” ›"),
    "dentro_nome": ("dentro «{nome}»", "inside “{nome}”"),
    "di_quale": ("Di quale progetto è", "Which project is it"),
    "domande_in_collegare": (
        "{n} domande ti aspettano senza un progetto · in Da collegare ›",
        "{n} questions wait for you without a project · in To link ›",
    ),
    "domande_in_collegare_una": (
        "Una domanda ti aspetta senza un progetto · in Da collegare ›",
        "One question waits for you without a project · in To link ›",
    ),
    "doppione": ("C'è già «{nome}». È quello?", "“{nome}” already exists. Is it that one?"),
    "dove_analisi": ("in analisi", "in analysis"),
    "dove_aperti": ("aperti", "open"),
    "dove_fermi": ("fermi", "stalled"),
    "dove_finiti": ("sembrano finiti", "look finished"),

    "dove_finiti_link": ("sembrano finiti, da confermare", "look finished, to confirm"),
    "dove_fermi_link": ("fermi, da decidere", "stalled, to decide"),
    "dove_mai": ("dentro i programmi, non ancora partiti", "inside programmes, not started yet"),
    "dove_stanno": ("Dove stanno tutti i progetti", "Where all the projects are"),
    "dove_totale": (
        "= {n}, tutti i progetti, anche quelli dentro i programmi",
        "= {n}, all the projects, including those inside programmes",
    ),
    "e_altre": ("e altre {n}", "and {n} more"),
    "e_altri": ("e altri {n}", "and {n} more"),

    "e_altri_uno": ("e un altro", "and 1 more"),
    "ereditata": ("dalla sessione", "from the session"),
    "fermo": ("fermo", "stalled"),
    "fig_dove": ("Dove va il lavoro", "Where the work goes"),
    "fig_fermi": (
        "Fermi e non ancora partiti, senza arrivo",
        "Stalled and not started yet, no destination",
    ),
    "fig_finiti": ("Sembrano finiti · {n}", "Look finished · {n}"),
    "fig_mai": ("{n} non ancora partiti", "{n} not started yet"),
    "figli_aperti": ("I {n} progetti dentro ancora aperti", "The {n} projects inside still open"),
    "figli_fatti": (
        "Dentro il programma {chiusi} chiusi e {fuori} tirati fuori.",
        "Inside the programme {chiusi} closed and {fuori} taken out.",
    ),
    "figli_non_passati": (
        "{n} non sono passati, si rifanno dalla loro scheda.",
        "{n} did not go through, redo them from their card.",
    ),
    "figlio_chiudi": ("chiudi anche lui", "close it too"),
    "figlio_dentro": ("lascialo dentro", "leave it inside"),
    "figlio_dentro_aiuto": (
        "Chiuso il programma, un progetto lasciato dentro non si vede più dall'elenco.",
        "Once the programme is closed, a project left inside no longer shows in the list.",
    ),
    "figlio_fuori": ("tiralo fuori", "take it out"),
    "filtro_aspettano": ("Ti aspettano", "Waiting for you"),
    "filtro_situazione_tutti": (
        "{n} in tutto, anche dentro i programmi",
        "{n} in all, also inside programmes",
    ),
    "filtro_chiusura_proposta": ("Con una chiusura proposta", "With a closure proposed"),
    "filtro_lavoro": ("In corso", "In progress"),
    "filtro_nomi": ("Nomi tuoi", "Your names"),
    "filtro_programmi": ("Programmi", "Programmes"),
    "filtro_tutti": ("Tutti", "All"),
    "forte_su": ("La sessione è già di «{da}».", "The session already belongs to “{da}”."),
    "genere_cartella": ("cartella di lavoro", "work folder"),
    "genere_pagina": ("pagina nuova", "new page"),
    "genere_richiesta": ("richiesta nuova", "new request"),
    "genere_sessione": ("sessione col nome dato da te", "session with a name you gave"),
    "genere_tema": ("tema di una riunione", "meeting topic"),
    "gesto_chiudi": ("✖ Chiudi…", "✖ Close…"),
    "gesto_errore": (
        "Il gesto non è passato. Il motore non ha risposto come doveva.",
        "The gesture did not go through. The engine did not respond as it should.",
    ),
    "gesto_fatto": ("Fatto.", "Done."),
    "gesto_lega": ("Lega…", "Link…"),
    "gesto_lega_aiuto": (
        "Lega a questo progetto una sessione, una pagina o una cartella nuova.",
        "Links a new session, page or folder to this project.",
    ),
    "gesto_pausa": ("Pausa", "Pause"),
    "gesto_pausa_aiuto": (
        "Lo metti in pausa. Non si propone più di chiuderlo per fermo, e si riprende con un clic.",
        "You pause it. It is no longer proposed for closing as stalled, and it resumes with one click.",
    ),
    "gesto_riapri": ("Riapri", "Reopen"),
    "gesto_riprendi": ("Riprendi", "Resume"),
    "gesto_scaduto": (
        "Il motore non ha risposto in tempo. Rileggo, se il gesto è passato si vede nella riga.",
        "The engine did not answer in time. Reading again, if the gesture went through the row shows it.",
    ),
    "in_quale": ("In quale progetto", "Into which project"),
    "la_prova": ("La prova", "The proof"),
    "lascia_fermo": ("Lascia fermo", "Leave stalled"),
    "lascia_fermo_aiuto": (
        "Lo mette in pausa. Non si propone più di chiuderlo, si riprende con un clic.",
        "Pauses it. It is no longer proposed for closing, it resumes with one click.",
    ),
    "le_fonti_dicono": ("sembra {tipo}", "looks {tipo}"),
    "le_tue_parole": ("Le tue parole", "Your words"),
    "leg_aspettano": ("ti aspettano", "waiting for you"),
    "leg_fase": (
        "le fasi, immaginato, analisi, to-do, in corso, verifica, chiuso",
        "the phases, imagined, analysis, to do, in progress, review, closed",
    ),
    "leg_lavoro": ("in corso", "in progress"),
    "leg_lavoro_uno": ("in corso", "in progress"),
    "leg_linee": (
        "linea piena = proposta sicura · tratteggiata = da confermare",
        "solid line = sure proposal · dashed = to confirm",
    ),
    "leg_nella_sezione": ("progetto nella sezione", "project in the section"),
    "leg_nessuno": ("nessuna sessione al lavoro", "no session on it"),
    "leg_nessuno_uno": ("nessuna sessione al lavoro", "no session on it"),
    "leg_nome": ("nome scritto pieno = nome dato da te", "name in bold = a name you gave"),
    "leg_non_sezione": ("progetto non ancora nella sezione", "project not yet in the section"),
    "leg_programma": ("programma, coi suoi progetti dentro", "programme, with its projects inside"),
    "leg_tappa_da_fare": ("da fare", "to do"),
    "leg_tappa_dichiarata": ("tappa fatta, senza prova", "stage done, no proof"),
    "leg_tappa_esterna": ("dipende da altri", "depends on others"),
    "leg_tappa_prova": ("tappa fatta con la prova", "stage done with proof"),
    "lega_a": ("Lega a «{nome}»", "Link to “{nome}”"),
    "lega_cerca": ("Cerca fra le cose da legare", "Search the things to link"),
    "lega_cose": ("Da collegare", "To link"),
    "lega_domande": ("Domande senza progetto", "Questions without a project"),
    "lega_niente": ("Niente da legare adesso", "Nothing to link right now"),
    "lega_qui": ("Lega qui", "Link here"),
    "legato": ("Legato a «{nome}».", "Linked to “{nome}”."),
    "legato_a": ("Legato a {tipo} «{nome}»", "Linked to {tipo} “{nome}”"),
    "mai_aiuto": (
        "Sono i progetti futuri del programma, non ancora cominciati. Una scelta vale per tutti.",
        "They are the programme's future projects, not started yet. One choice applies to all.",
    ),
    "mai_nota_destra": ("non ancora cominciati", "not started yet"),
    "mai_titolo": (
        "{n} dentro «{programma}», non ancora partiti",
        "{n} inside “{programma}”, not started yet",
    ),
    "mostra_chiusi": ("Mostra i chiusi · {n}", "Show the closed · {n}"),
    "n_dentro": ("{n} dentro", "{n} inside"),
    "nato": ("Nato «{nome}».", "Created “{nome}”."),
    "nessun_programma": ("nessuno", "none"),
    "nessun_proposto": ("nessun progetto proposto", "no project proposed"),
    "nessuno_assorbe_chiaro": ("nessuno, il lavoro si chiude qui", "none, the work closes here"),
    "non_di_questo": ("Non è di questo progetto", "Not part of this project"),


    "e_di_questo": ("È di questo progetto", "Part of this project"),
    "apri_riunione_aiuto": (
        "Apre la riunione nella zona Audio",
        "Opens the meeting in the Audio area",
    ),
    "non_nella_sezione": ("non ancora nella sezione", "not yet in the section"),
    "non_progetto": ("Non è un progetto", "Not a project"),
    "non_progetto_aiuto": (
        "Non torna fra le cose da collegare.",
        "It won't come back among the things to link.",
    ),
    "non_so": ("Non so", "Don't know"),
    "nuova_task_qui": ("Nuova task qui", "New task here"),
    "nuovo_area": "Area",
    "nuovo_da_qui": ("Nuovo progetto da qui", "New project from here"),
    "nuovo_dentro": ("Dentro a un progetto", "Inside a project"),
    "nuovo_dove": (
        "Dove si deve arrivare (se lo sai già)",
        "Where it has to get to (if you know already)",
    ),
    "nuovo_nome": ("Nome, con le tue parole", "Name, in your words"),
    "nuovo_progetto": ("Nuovo progetto", "New project"),
    "nuovo_progetto_aiuto": (
        "Fa nascere un progetto, col nome che scrivi tu.",
        "Creates a project, with the name you write.",
    ),
    "nuovo_progetto_piu": ("+ Nuovo progetto", "+ New project"),
    "nuovo_titolo": ("Nuovo progetto", "New project"),
    "passa_di_la": ("passa di là ›", "moves over ›"),
    "perche_ultima": ("Perché e ultima cosa", "Why and last thing"),

    "perche_ultima_tappe": ("Perché e tappe", "Why and stages"),
    "decidere_in_ordine": ("In ordine di priorità", "In priority order"),
    "priorita_progetto_tua": ("detta da te", "set by you"),
    "priorita": ("priorità {p}", "priority {p}"),
    "progetto_a_vista": ("nella sezione", "in the section"),
    "progetto_senza_nome": ("un progetto", "a project"),
    "programma_leg_ics": ("✖ = chiusura proposta", "✖ = closure proposed"),
    "programma_leg_linea": (
        "linea = va da un progetto a quello che lo aspetta",
        "line = from a project to the one waiting for it",
    ),
    "programma_leg_mai": (
        "bordo tratteggiato = non ancora partito",
        "dashed border = not started yet",
    ),
    "programma_leg_pallino": ("pallino = stato, come nell'elenco", "dot = status, as in the list"),
    "programma_nota_ritorno": ("Un clic apre il progetto.", "One click opens the project."),
    "proposti": ("Proposti", "Proposed"),
    "prova_col_programma": (
        "chiuso insieme al programma «{nome}»",
        "closed together with the programme “{nome}”",
    ),
    "prova_decidere": (
        "scelta tua nella vista Da decidere, {ora}",
        "your choice in the To decide view, {ora}",
    ),
    "residuo_decidere": (
        "le tappe non fatte restano scritte nella scheda",
        "the steps not done stay written in the card",
    ),
    "residuo_niente": ("niente", "nothing"),
    "resta_aperto": ("Resta aperto", "Keep open"),
    "resta_aperto_aiuto": (
        "I segnali di oggi non lo ripropongono, un fatto nuovo sì.",
        "Today's signals won't propose it again, a new fact will.",
    ),
    "resta_passa": (
        "Che cosa resta qui e che cosa passa a «{nome}»",
        "What stays here and what moves to “{nome}”",
    ),
    "resta_qui": ("resta qui", "stays here"),
    "resterebbe": ("Che cosa resterebbe", "What would remain"),
    "riapri_testo": (
        "Torna come prima della chiusura. Lo stato si aggiorna subito dopo.",
        "It goes back to how it was before closing. The status updates right after.",
    ),
    "riapri_titolo": ("Riaprire «{nome}»?", "Reopen “{nome}”?"),
    "riep_chiudi": ("chiudi", "close"),
    "riep_non_so": ("non so", "don't know"),
    "riep_pausa": ("lascia fermo", "leave stalled"),
    "riep_riprendi": ("riprendi con una task", "pick up with a task"),
    "riep_tieni": ("resta aperto", "keep open"),
    "righe_elenco": ("Filtra le {n} righe", "Filter the {n} rows"),
    "rimetti": ("Rimetti", "Put back"),
    "ripescato": (
        "«{nome}» è di nuovo fra le cose da collegare.",
        "“{nome}” is back among the things to link.",
    ),
    "riporta_chiuse": ("{n} task da riaprire", "{n} tasks to reopen"),
    "riporta_sessioni": ("{n} sessioni tornano qui", "{n} sessions come back here"),
    "riporta_task": ("{n} task tornano qui", "{n} tasks come back here"),
    "riporta_titolo": (
        "Riporta qui quello che la chiusura aveva spostato",
        "Bring back what the closure had moved",
    ),
    "riprendi_aiuto": (
        "Nasce una task per riprendere il progetto, nella tua lista di Attività.",
        "Creates a task to pick the project up again, in your Tasks list.",
    ),
    "riprendi_decidere": ("Riprendi con una task", "Pick up with a task"),
    "scartate": ("Scartate · {n}", "Discarded · {n}"),
    "scartato": (
        "«{nome}» non torna fra le cose da collegare.",
        "“{nome}” will not come back among the things to link.",
    ),
    "scegli_progetto": ("Scegli un progetto", "Choose a project"),
    "scelte_scritte": ("Scritte {n} scelte.", "{n} choices written."),
    "scelte_segnate": ("Hai segnato {riepilogo}.", "You marked {riepilogo}."),
    "scritto_alle": ("scritto alle {ora}, aggiorno", "written at {ora}, updating"),
    "sessione_senza_nome": ("una sessione senza nome", "a session without a name"),
    "sessioni_vanno": (
        "Le sessioni che ci lavorano vanno in «{nome}»",
        "The sessions working on it go to “{nome}”",
    ),
    "sez_storia": ("Storia", "History"),
    "sez_task": ("Task", "Tasks"),
    "si_chiude": ("✖ si chiude", "✖ closes"),
    "si_chiude_qui": ("si chiude qui", "closes here"),
    "si_chiude_qui_sotto": (
        "il lavoro non passa a un altro progetto",
        "the work does not move to another project",
    ),
    "si_riapre": (
        "Si riapre dalla scheda, con «Riapri». Niente si cancella.",
        "It reopens from the card, with “Reopen”. Nothing is deleted.",
    ),
    "sparite_aiuto": (
        "Un aggiornamento ha tolto queste carte, il progetto si è mosso. La scelta resta segnata e si scrive solo se la confermi lo stesso.",
        "An update removed these cards, the project moved. The choice stays marked and is written only if you confirm it anyway.",
    ),
    "sparite_titolo": ("Non più proposte", "No longer proposed"),
    "sposta_da": ("Sposta la sessione da «{da}» a «{a}»", "Move the session from “{da}” to “{a}”"),
    "sto_scrivendo": ("sto scrivendo", "writing"),
    "storia_gruppo": ("{n} fatti · {primo}", "{n} facts · {primo}"),
    "storia_non_arriva": (
        "La storia di questo progetto non arriva ancora dal motore.",
        "This project's history doesn't come from the engine yet.",
    ),
    "storia_nota": (
        "Un punto per fatto, dal più vecchio a sinistra al più nuovo a destra.",
        "One dot per fact, from the oldest on the left to the newest on the right.",
    ),
    "storia_titolo": ("Gli ultimi {n} fatti del progetto", "The project's last {n} facts"),
    "storia_vuota": ("Nessun fatto ancora.", "No facts yet."),
    "tappe_del_progetto": ("Le tappe del progetto", "The project's stages"),
    "task_aperte": ("{n} aperte ›", "{n} open ›"),
    "task_aperte_foglio": ("Le {n} task aperte del progetto", "The project's {n} open tasks"),
    "task_conto": (
        "aperte su {tot} task in questo progetto",
        "open out of {tot} tasks in this project",
    ),
    "task_fatta": ("Segna fatta", "Mark done"),
    "task_fatte": ("Fatte · {n}", "Done · {n}"),
    "task_in_lettura": ("apro le task del progetto", "opening the project's tasks"),
    "task_link": ("Task", "Tasks"),
    "task_nata": ("Task «{titolo}» nel progetto.", "Task “{titolo}” in the project."),
    "task_nessuna": ("Nessuna task aperta in questo progetto.", "No open tasks in this project."),
    "task_nessuna_aperta": (
        "Le task del progetto · nessuna aperta",
        "The project's tasks · none open",
    ),
    "task_non_arrivano": (
        "Le task di questo progetto non arrivano ancora dal motore. Si vedono in Attività, filtrate sul progetto.",
        "This project's tasks don't come from the engine yet. They can be seen in Tasks, filtered on the project.",
    ),
    "task_non_contano": (
        "Le task non contano nella percentuale, che guarda le tappe.",
        "Tasks don't count in the percentage, which looks at the stages.",
    ),
    "task_non_nata": (
        "La task per riprendere «{nome}» non è nata.",
        "The task to pick up “{nome}” was not created.",
    ),
    "task_non_passate": (
        "Le task non sono passate. {errore}",
        "The tasks did not go through. {errore}",
    ),
    "task_non_riportate": (
        "Le task non sono tornate. {errore}",
        "The tasks did not come back. {errore}",
    ),
    "task_non_serve": ("non servono più", "no longer needed"),
    "task_passate": ("Anche le task, {n} su {n}.", "The tasks too, {n} of {n}."),
    "task_personali_fuori": (
        "Più {n} task personali. Restano come sono, le decidi in Attività.",
        "Plus {n} personal tasks. They stay as they are, you decide them in Tasks.",
    ),
    "task_restano": ("restano qui, aperte", "stay here, open"),
    "task_restano_chiusi": (
        "{n} task aperte restano nei progetti chiusi. Per spostarle chiudi dal foglio ✖ del progetto.",
        "{n} open tasks stay in the closed projects. To move them close from the project's ✖ sheet.",
    ),
    "task_riapri": ("Riapri la task", "Reopen the task"),
    "task_riportate": ("Riportate {n} task.", "{n} tasks brought back."),
    "task_riprendere": ("Riprendere «{nome}»", "Pick up “{nome}” again"),
    "task_vanno": ("vanno in «{nome}»", "go to “{nome}”"),
    "togli_scelta": ("Togli la scelta", "Clear the choice"),
    "togli_scelte": ("Togli le scelte", "Clear the choices"),
    "torna_al_progetto": ("Torna alla scheda del progetto", "Back to the project card"),
    "torna_attivita": ("Attività", "Tasks"),
    "torna_progetti": ("Progetti", "Projects"),
    "tutti_in_decidere": ("Tutti in Da decidere ›", "All in To decide ›"),
    "tutti_progetti": ("Tutti i progetti", "All projects"),
    "ultima_il": ("ultima cosa {quando}", "last thing {quando}"),
    "uno_per_uno": ("Scegli uno per uno", "Choose one by one"),
    "va_in": ("il lavoro va in", "the work goes to"),
    "va_in_freccia": ("→ va in «{nome}»", "→ goes to “{nome}”"),
    "vedi_in_attivita": ("Le sue task in Attività", "Its tasks in Tasks"),
    "vedi_in_attivita_filtrate": (
        "Vedi in Attività, filtrate su questo progetto ›",
        "See in Tasks, filtered on this project ›",
    ),
    "vista_anche": ("vista anche in altri {n} posti", "also seen in {n} other places"),
    "vista_avanzamento": ("Avanzamento", "Progress"),
    "vista_collegare": ("Da collegare {n}", "To link {n}"),
    "vista_decidere": ("Da decidere {n}", "To decide {n}"),
    "vuoto_filtri": ("Nessun progetto passa questi filtri.", "No project passes these filters."),

    "apri_scheda_corto": ("Apri la scheda ›", "Open the card ›"),
    "carte_programma": ("I progetti del programma in elenco", "The programme's projects as a list"),
    "cerca_aiuto": (
        "Cerca anche nei nomi di prima, nelle pagine, nelle cartelle, nelle task e nelle aziende legate. "
        "Regge accenti, spazi, numeri ed errori di battitura.",
        "Also looks in earlier names, pages, folders, tasks and linked companies. Handles accents, "
        "spaces, numbers and typos.",
    ),
    "cerca_tutti": ("Cerca fra i {n} progetti", "Search the {n} projects"),
    "cercati_altri": ("Fuori dall'elenco o chiusi · {n}", "Not in the list or closed · {n}"),
    "collegare_figura": (
        "Dove andrebbero le cose con un progetto proposto",
        "Where the things with a proposed project would go",
    ),
    "corsia_mai_corta": (
        "di cui {n} da decidere, dentro un programma",
        "of which {n} to decide, inside a programme",
    ),
    "cosa_riassunto_aiuto": ("Un clic mostra che cosa è", "One click shows what it is"),
    "cosa_senza_riassunto": (
        "Di questa sessione non c'è ancora un riassunto.",
        "No summary of this session yet.",
    ),
    "cose_del_genere": ("{genere} senza proposta · {n}", "{genere} without a proposal · {n}"),
    "dash_ti_aspetta": ("ti aspetta", "is waiting for you"),
    "dash_ti_aspettano": ("ti aspettano", "are waiting for you"),
    "dash_tocca": ("tocca a te", "your turn"),
    "dash_tocca_aiuto": (
        "I progetti dove la cosa da fare adesso tocca a te. Un clic li filtra nell'elenco.",
        "The projects where the thing to do now is yours. One click filters them in the list.",
    ),
    "dash_tocca_uno": ("tocca a te", "your turn"),

    "dash_tocca_aiuto_tutti": (
        "Contando anche i progetti dentro i programmi sono {n}.",
        "Counting the projects inside programmes too, there are {n}.",
    ),
    "decidere_conto": ("progetti da decidere", "projects to decide"),
    "decise_su_corto": ("{d} decisi su {n}", "{d} of {n} decided"),
    "dove_non_partiti": (
        "dentro i programmi, non ancora partiti",
        "inside programmes, not started yet",
    ),
    "fig_dove_titolo": ("Dove va il lavoro dei finiti", "Where the finished projects' work goes"),
    "filtro_chiusura_elenco": ("Chiusura proposta, nell'elenco", "Closure proposed, in the list"),
    "filtro_tocca": ("Tocca a te", "Your turn"),
    "generi_cartelle": ("Cartelle", "Folders"),
    "generi_cartelle_uno": ("Cartella", "Folder"),
    "generi_pagine": ("Pagine", "Pages"),
    "generi_pagine_uno": ("Pagina", "Page"),
    "generi_richieste": ("Richieste", "Requests"),
    "generi_richieste_uno": ("Richiesta", "Request"),
    "generi_sessioni": ("Sessioni", "Sessions"),
    "generi_sessioni_uno": ("Sessione", "Session"),
    "generi_temi": ("Temi di riunioni", "Meeting topics"),
    "generi_temi_uno": ("Tema di una riunione", "Meeting topic"),
    "leg_altri": ("aspettano altri", "waiting for others"),
    "leg_altri_uno": ("aspetta altri", "waiting for others"),
    "leg_analisi": ("in analisi", "in analysis"),
    "leg_chiusura": ("chiusura proposta", "closure proposed"),
    "leg_fermo": ("fermi", "stalled"),
    "leg_fermo_uno": ("fermo", "stalled"),
    "leg_ti_aspetta": ("ti aspettano", "waiting for you"),
    "leg_ti_aspetta_uno": ("ti aspetta", "waiting for you"),
    "leg_tocca": ("tocca a te", "your turn"),
    "leg_tocca_uno": ("tocca a te", "your turn"),
    "legenda_aiuto": (
        "Che cosa vogliono dire le barre e i pallini delle righe",
        "What the bars and dots of the rows mean",
    ),
    "q_da_scegliere": ("da scegliere", "to choose"),
    "q_fermi": ("Fermi", "Stalled"),
    "q_finiti": ("Sembrano finiti", "Look finished"),
    "q_mai": ("Non ancora partiti, dentro «{nome}»", "Not started yet, inside “{nome}”"),
    "riga_task": ("{n} task aperte", "{n} open tasks"),
    "riga_task_una": ("1 task aperta", "1 open task"),
    "scegli_cerca": ("Cerca un progetto", "Search for a project"),
    "scegli_niente": ("Nessun progetto trovato", "No project found"),
    "senza_proposta": (
        "{n} senza un progetto proposto, per genere",
        "{n} without a proposed project, by kind",
    ),
    "torna_collegare": ("Da collegare", "To link"),
    "torna_decidere": ("Da decidere", "To decide"),
    "tutte_le_cose": ("Mostra tutte", "Show all"),
    "cerca_fra_tutti": ("Cerca per nome, codice o azienda", "Search by name, code or company"),
    "scelta_annullata": ("Annullata la scelta su «{nome}».", "Choice on “{nome}” undone."),
    "task_con_scelte": ("Con le task, {n}.", "With the tasks, {n}."),
    "scritte_adesso": ("Scritte adesso", "Just written"),
    "scritte_adesso_aiuto": (
        "Ogni scelta si annulla da sola",
        "Each choice can be undone on its own",
    ),
    "task_carta": ("Le sue {n} task aperte", "Its {n} open tasks"),
    "task_carta_aiuto": (
        "Si scrive con «Conferma». Le task delle aree personali restano dove sono.",
        "Written with “Confirm”. Tasks of personal areas stay where they are.",
    ),
    "task_carta_non_serve": ("non servono più", "are no longer needed"),
    "task_carta_restano": ("restano nel progetto", "stay in the project"),
    "task_carta_sposta": ("vanno in «{nome}»", "go to “{nome}”"),
    "task_carta_una": ("La sua task aperta", "Its open task"),
    "task_anche": ("Anche le task, {n}.", "The tasks too, {n}."),
    "task_aperta_foglio": ("La task aperta del progetto", "The project's open task"),
    "task_personali_restano": (
        "Le task personali restano come sono.",
        "Personal tasks stay as they are.",
    ),
    "task_restano_scegli": (
        "{n} task aperte restano nei progetti che chiudi. Sulla carta puoi dire che non servono più o spostarle.",
        "{n} open tasks stay in the projects you close. On the card you can mark them no longer needed or move them.",
    ),


    "scritta_chiudi": ("progetto chiuso", "project closed"),
    "scritta_chiudi_tipo": ("progetto chiuso, {tipo}", "project closed, {tipo}"),
    "scritta_tieni": ("progetto tenuto aperto", "project kept open"),
    "scritta_pausa": ("progetto in pausa", "project paused"),
    "scritta_riprendi": ("progetto ripreso con una task", "project picked up with a task"),

    "task_tocca": ("la task «{titolo}»", "the task “{titolo}”"),

    "gesto_aggiungi": ("Aggiungi…", "Add…"),
    "gesto_aggiungi_aiuto": (
        "Aggiunge a questo progetto task senza progetto, sessioni, pagine, cartelle e repo.",
        "Adds tasks without a project, sessions, pages, folders and repos to this project.",
    ),
    "aggiungi_titolo": ("Aggiungi a «{nome}»", "Add to “{nome}”"),

    "aggiungi_titolo_nato": (
        "«{nome}» è nato · aggiungi le sue task, sessioni e pagine",
        "“{nome}” is created · add its tasks, sessions and pages",
    ),

    "chiudere_priorita": ("priorità {voce}, detta da te", "{voce} priority, set by you"),
    "aggiungi_cerca": (
        "Cerca una task, una sessione, una pagina, una cartella o un repo",
        "Search for a task, a session, a page, a folder or a repo",
    ),
    "aggiungi_gruppo_task": ("Task senza progetto", "Tasks without a project"),
    "aggiungi_gruppo_sessioni": ("Sessioni", "Sessions"),
    "aggiungi_gruppo_pagine": ("Pagine", "Pages"),
    "aggiungi_gruppo_cartelle": ("Cartelle", "Folders"),
    "aggiungi_gruppo_repo": ("Repo", "Repos"),
    "aggiungi_gruppo_conta": "{nome} · {n}",
    "aggiungi_scegli_cartella": ("Scegli una cartella sul Mac…", "Choose a folder on the Mac…"),
    "aggiungi_conta": ("Aggiungi {n}", "Add {n}"),
    "aggiungi_dopo": ("Lo faccio dopo", "Later"),
    "aggiungi_altre": ("e altre {n}", "and {n} more"),
    "aggiungi_vuoto": ("Niente da aggiungere con questo nome.", "Nothing to add with this name."),
    "aggiungi_somiglia": ("Somigliano a «{nome}»", "Similar to “{nome}”"),

    "aggiungi_altre_task": ("Le altre task senza progetto", "The other tasks without a project"),
    "aggiungi_altre_sessioni": ("Le altre sessioni", "The other sessions"),
    "aggiungi_altre_pagine": ("Le altre pagine", "The other pages"),
    "aggiungi_altre_cartelle": ("Le altre cartelle", "The other folders"),
    "aggiungi_altre_repo": ("Gli altri repo", "The other repos"),

    "esce_conta_uno": ("1 cosa", "1 thing"),
    "esce_conta": ("{n} cose", "{n} things"),
    "chiuso_conta_uno": ("1 condizione", "1 condition"),
    "chiuso_conta": ("{n} condizioni", "{n} conditions"),

    "voce_altre": ("e altre {n} ›", "and {n} more ›"),
    "voce_meno": ("mostra meno", "show less"),
    "aggiungi_gia_qui": ("già qui", "already here"),
    "aggiungi_in": ("in «{nome}»", "in “{nome}”"),
    "aggiunte_task": ("{n} task", "{n} tasks"),
    "aggiunte_task_uno": "1 task",
    "aggiunte_sessioni": ("{n} sessioni", "{n} sessions"),
    "aggiunte_sessioni_uno": ("1 sessione", "1 session"),
    "aggiunte_pagine": ("{n} pagine", "{n} pages"),
    "aggiunte_pagine_uno": ("1 pagina", "1 page"),
    "aggiunte_cartelle": ("{n} cartelle", "{n} folders"),
    "aggiunte_cartelle_uno": ("1 cartella", "1 folder"),
    "aggiunte_repo": ("{n} repo", "{n} repos"),
    "aggiunte_repo_uno": "1 repo",
    "esito_aggiungi": ("{cose} ora sono in «{nome}».", "{cose} are now in “{nome}”."),
    "esito_aggiungi_uno": ("{cose} ora è in «{nome}».", "{cose} is now in “{nome}”."),
    "ricerca_vuota": (
        "Nessun progetto trovato con «{testo}». Ho guardato nomi di oggi e di prima, codici, pagine, "
        "cartelle, task e aziende legate.",
        "No project found for “{testo}”. Looked at current and earlier names, codes, pages, folders, "
        "tasks and linked companies.",
    ),
    "crea_nome": ("Crea «{testo}»", "Create “{testo}”"),
    "metti_in_elenco": ("Mettilo nell'elenco", "Show in the list"),
    "metti_in_elenco_aiuto": (
        "Lo mostra fra i progetti dell'elenco. Si toglie con Annulla.",
        "Shows it among the projects in the list. Undo takes it out again.",
    ),
    "esito_in_elenco": ("«{nome}» ora è nell'elenco.", "“{nome}” is now in the list."),
    "rinomina": ("Rinomina…", "Rename…"),
    "rinomina_titolo": ("Rinomina «{nome}»", "Rename “{nome}”"),
    "rinomina_campo": ("Nome nuovo, con le tue parole", "New name, in your words"),
    "esito_rinomina": ("Ora si chiama «{nome}».", "Now it is called “{nome}”."),
    "sposta_dentro": ("Sposta dentro un altro progetto…", "Move inside another project…"),
    "sposta_dentro_titolo": (
        "Sposta «{nome}» dentro un altro progetto",
        "Move “{nome}” inside another project",
    ),
    "esito_sposta_dentro": (
        "«{nome}» ora è dentro «{padre}».",
        "“{nome}” is now inside “{padre}”.",
    ),
    "sposta_fuori": ("Togli dal progetto «{padre}»", "Take out of “{padre}”"),
    "task_sfuse_titolo": ("Le task senza progetto, per area", "Tasks without a project, by area"),
    "task_sfuse_conta": ("{n} task senza progetto ›", "{n} tasks without a project ›"),
    "task_sfuse_conta_uno": ("1 task senza progetto ›", "1 task without a project ›"),
    "task_sfuse_senza_area": ("senza area", "no area"),
    "task_sfuse_vuoto": ("Ogni task aperta ha un progetto.", "Every open task has a project."),
    "mettile_in_progetto": ("Mettile in un progetto", "Put them in a project"),
    "mettile_conta": ("Mettine {n} in un progetto", "Put {n} in a project"),
    "nuovo_con_task": ("Nuovo progetto con queste task", "New project with these tasks"),
    "aggiungi_non_letto": (
        "Adesso non si legge che cosa si può aggiungere.",
        "What can be added can't be read right now.",
    ),
    "task_non_messe": (
        "Le task non sono entrate in «{nome}».",
        "The tasks did not go into “{nome}”.",
    ),
    "aggiungi_anche_qui": ("Anche qui", "Also here"),
    "aggiungi_sposta_da": ("Sposta da «{nome}»", "Move from “{nome}”"),
    "rinomina_conferma": ("Rinomina", "Rename"),
    "sposta_conferma": ("Sposta", "Move"),

    "decidere_rimessi": ("Tornati nell'elenco e fermi · {n}", "Back in the list and stalled · {n}"),
    "rimessi_titolo": (
        "{n} tornati nell'elenco, fermi da allora",
        "{n} back in the list, stalled since then",
    ),
    "rimessi_titolo_uno": (
        "Uno tornato nell'elenco, fermo da allora",
        "One back in the list, stalled since then",
    ),
    "rimessi_aiuto": (
        "Sono tornati nell'elenco e da allora non si sono mossi. Una scelta vale per tutti, e si cambia progetto per progetto dalla scheda.",
        "They came back into the list and have not moved since then. One choice applies to all of them, and you can change each one from its card.",
    ),
    "q_rimessi": ("Tornati nell'elenco, fermi", "Back in the list, stalled"),
    "rimessi_pausa": ("Mettili in pausa", "Pause them"),
    "rimessi_pausa_aiuto": (
        "Non si propone più di chiuderli, e ognuno si riprende con un clic.",
        "They are no longer proposed for closing, and each one resumes with one click.",
    ),
    "rimessi_restano": ("Restano aperti", "Keep them open"),
    "rimessi_restano_aiuto": (
        "I segnali di oggi non li ripropongono, un fatto nuovo sì.",
        "Today's signals won't propose them again, a new fact will.",
    ),

    "aggiungi_altre_uno": ("e un'altra", "and 1 more"),
    "collegare_totale": ("da collegare", "to link"),
    "collegare_parte_cose": (
        "{n} nuove, {p} con un progetto proposto",
        "{n} new, {p} with a proposed project",
    ),
    "collegare_parte_cose_uno": (
        "una nuova, {p} con un progetto proposto",
        "1 new, {p} with a proposed project",
    ),
    "collegare_parte_domande": ("{n} domande senza progetto", "{n} questions without a project"),
    "collegare_parte_domande_uno": ("una domanda senza progetto", "1 question without a project"),
    "collegare_parte_task": ("{n} task senza progetto", "{n} tasks without a project"),
    "collegare_parte_task_uno": ("una task senza progetto", "1 task without a project"),
}
_IT_SEZIONE = scegli(_PAROLE_SEZIONE, "it")

_EN_SEZIONE = scegli(_PAROLE_SEZIONE, "en")





_PAROLE_EVO: Coppie = {

    "panoramica_in_alto": (
        "Scopo, obiettivo, che cosa esce e quando è chiuso stanno in alto.",
        "Purpose, goal, what comes out and when it is closed are at the top.",
    ),
    "codice_aiuto": (
        "Il codice del progetto, lo stesso nei comandi, nelle pagine e nella ricerca.",
        "The project code, the same in commands, pages and search.",
    ),

    "carta_cammino": ("Il cammino verso l'obiettivo", "The way to the goal"),
    "cammino_oggi": ("oggi", "today"),
    "cammino_obiettivo": ("Obiettivo · {testo}", "Goal · {testo}"),
    "cammino_senza_date": (
        "Le tappe sono in ordine, senza date. Il registro non ne ha.",
        "The stages are in order, without dates. The register has none.",
    ),
    "cammino_presa_il": ("segnata presa il {giorno}", "marked done on {giorno}"),
    "cammino_entro": ("entro il {giorno}", "by {giorno}"),
    "cammino_nessuna": (
        "Nessuna tappa scritta. La prossima lettura del progetto le propone.",
        "No stages written. The next reading of the project proposes them.",
    ),
    "cammino_presa": ("presa", "done"),
    "cammino_avviata": ("avviata", "started"),
    "cammino_da_prendere": ("da prendere", "to do"),
    "cammino_con_prova": ("con la prova", "with proof"),
    "prossima_tappa": ("Prossima tappa · {nome}", "Next stage · {nome}"),

    "carta_movimento": ("Si è mosso", "Has it moved"),
    "mosso_12": ("mosso nelle ultime 12 ore", "moved in the last 12 hours"),
    "mosso_24": ("mosso nelle ultime 24 ore", "moved in the last 24 hours"),
    "mosso_no": ("Nessun movimento nelle ultime 24 ore", "No movement in the last 24 hours"),
    "mosso_12_testa": ("Mosso nelle ultime 12 ore", "Moved in the last 12 hours"),
    "mosso_24_testa": ("Mosso nelle ultime 24 ore", "Moved in the last 24 hours"),
    "mosso_ora": ("mosso da poco", "moved just now"),
    "mosso_ore_fa": ("mosso {n} h fa", "moved {n} h ago"),
    "mosso_aiuto": ("Si è mosso {ore} ore fa · {cosa}", "It moved {ore} hours ago · {cosa}"),
    "mosso_ultima": ("Ultima cosa · {cosa}", "Last thing · {cosa}"),
    "movimento_nessuno": (
        "Nessuna cosa scritta nel registro o nelle fonti.",
        "Nothing written in the register or in the sources.",
    ),
    "movimento_tipi": {
        "sessione": ("una sessione", "a session"),
        "task": ("una task", "a task"),
        "pagina": ("una pagina", "a page"),
        "codice": ("il codice", "the code"),
        "registro": ("il registro dei progetti", "the project register"),
        "passo": ("un passo scritto", "a written step"),
        "detto": ("una cosa detta da te", "something you said"),
        "cartella": ("una cartella", "a folder"),
        "posta": ("la posta", "the mail"),
        "altro": ("un'altra fonte", "another source"),
    },

    "carta_stallo": ("Su chi è fermo", "Who it is stalled on"),
    "su_chi_te": ("su di te", "on you"),
    "su_chi_stakeholder": ("su {ruolo}", "on {ruolo}"),
    "su_chi_altri": ("su altri", "on others"),
    "su_chi_lavoro": ("su una sessione al lavoro", "on a session at work"),
    "su_chi_nessuno": ("nessuno ha la prossima mossa", "nobody has the next move"),
    "fermo_su": ("Fermo {su} dal {dal}", "Stalled {su} since {dal}"),
    "fermo_su_senza_data": ("Fermo {su}", "Stalled {su}"),
    "fermo_nessuno": ("Fermo dal {dal} · {nessuno}", "Stalled since {dal} · {nessuno}"),

    "fermo_nessuno_senza_data": ("Nessuno ha la prossima mossa", "Nobody has the next move"),
    "fermo_giorni": ("da {n} giorni", "for {n} days"),
    "fermo_giorni_uno": ("da 1 giorno", "for 1 day"),
    "stato_altri_da": ("aspetta {chi} da {n} giorni", "waiting for {chi} for {n} days"),

    "carta_grandezza": ("Quanto è grande e quanto manca", "How big it is and what is left"),
    "grandezza_riga": ("{taglia} · {punti} punti di lavoro", "{taglia} · {punti} work points"),
    "grandezza_conti": (
        "{tappe} tappe, {figli} progetti dentro, {task} task aperte",
        "{tappe} stages, {figli} projects inside, {task} open tasks",
    ),

    "grandezza_tappe": ("{n} tappe", "{n} stages"),
    "grandezza_tappe_uno": ("1 tappa", "1 stage"),
    "grandezza_figli": ("{n} progetti dentro", "{n} projects inside"),
    "grandezza_figli_uno": ("1 progetto dentro", "1 project inside"),
    "grandezza_task": ("{n} task aperte", "{n} open tasks"),
    "grandezza_task_uno": ("1 task aperta", "1 open task"),
    "grandezza_aiuto": (
        "I punti sono la somma dei pesi delle tappe (piccola 1, media 2, grande 3) e dei progetti dentro. "
        "Le soglie vengono dai progetti del registro. Le task si contano accanto.",
        "Points are the sum of the stage weights (small 1, medium 2, large 3) and of the projects inside. "
        "The thresholds come from the projects in the register. Tasks are counted alongside.",
    ),
    "taglia_piccolo": ("piccolo", "small"),
    "taglia_medio": ("medio", "medium"),
    "taglia_grande": ("grande", "large"),
    "taglia_molto_grande": ("molto grande", "very large"),
    "taglia_non_misurabile": (
        "da misurare, nessuna tappa scritta",
        "to measure, no stages written",
    ),
    "mancano_riga": (
        "Mancano {n} tappe su {tot} ({punti} punti su {totale})",
        "{n} of {tot} stages left ({punti} of {totale} points)",
    ),
    "mancano_figli": ("Restano {n} progetti dentro su {tot}", "{n} of {tot} projects inside left"),
    "mancano_task": ("{n} task aperte", "{n} open tasks"),
    "mancano_task_uno": ("1 task aperta", "1 open task"),
    "mancano_criteri": ("Da segnare per la chiusura · {testo}", "To mark for closing · {testo}"),
    "mancano_niente": ("Le tappe scritte sono tutte prese.", "All written stages are done."),

    "carta_autonomia": (
        "Che cosa serve per andare avanti in autonomia",
        "What it needs to move forward on its own",
    ),
    "autonomia_da_te": ("da te", "from you"),
    "autonomia_da_ruolo": ("da {ruolo}", "from {ruolo}"),
    "autonomia_da_altri": ("da altri", "from others"),
    "autonomia_lettura": ("serve la lettura del progetto", "the project needs a reading"),
    "autonomia_pronto": (
        "Da qui non si vede niente che manca. Una lettura dedicata di che cosa serve non c'è "
        "ancora.",
        "Nothing missing can be seen from here. A dedicated reading of what it needs does not "
        "exist yet.",
    ),
    "autonomia_onesta": (
        "La lettura dedicata non c'è ancora. Qui sotto quello che il motore vede.",
        "The dedicated reading is not there yet. Below is what the engine sees.",
    ),

    "carta_utili": ("Altre cose utili", "Other useful things"),
    "utili_aiuto": (
        "Sono proposte calcolate dal motore, non scritte da te.",
        "These are proposals worked out by the engine, not written by you.",
    ),
    "utili_scadenza": ("Prossima scadenza · {giorno}", "Next due date · {giorno}"),
    "utili_decisione": ("Ultima decisione tua · {testo}", "Your last decision · {testo}"),
    "utili_sessione": ("Ultima sessione al lavoro · {nome}", "Last session at work · {nome}"),
    "utili_task_tue": ("Task tue aperte · {n}", "Your open tasks · {n}"),
    "utili_sessioni": ("Sessioni passate di qui · {n}", "Sessions that passed through · {n}"),

    "carta_collegamenti": ("Collegamenti", "Links"),
    "collegato_forte": ("forte", "strong"),
    "collegato_debole": ("debole", "weak"),
    "collegato_proposto": ("proposto", "proposed"),
    "collegato_fonte": ("da {fonte}", "from {fonte}"),
    "legami": {
        "dipende_da": ("dipende da", "depends on"),
        "alimenta": ("alimenta", "feeds"),
        "affine": ("affine a", "close to"),
        "sostituisce": ("sostituisce", "replaces"),
        "nato_da": ("nato da", "born from"),
        "riguarda": ("riguarda", "concerns"),
        "controparte": ("controparte", "counterpart"),
        "cliente": ("cliente", "client"),
        "partner": "partner",
        "fornitore": ("fornitore", "supplier"),
        "sponsor": "sponsor",
        "decide": ("decide", "decides"),
        "gestisce": ("gestisce", "manages"),
        "ci_lavora": ("ci lavora", "works on it"),
        "stakeholder": "stakeholder",
    },
    "tipi_entita": {
        "person": ("persona", "person"),
        "persona": ("persona", "person"),
        "org": ("azienda", "company"),
        "organization": ("azienda", "company"),
    },

    "riparte_con": ("Riparte se rispondi · {testo}", "Restarts if you answer · {testo}"),
    "ordine_una_risposta": (
        "Prima quelli che ripartono con una risposta",
        "First the ones that restart with one answer",
    ),
    "ordine_una_risposta_aiuto": (
        "In cima i progetti fermi su una sola domanda per te.",
        "At the top the projects stopped on a single question for you.",
    ),
    "situazioni": {
        "una_risposta": ("Ripartono con una risposta", "Restart with one answer"),
        "fermi_te": ("Fermi su di te", "Stalled on you"),
        "fermi_altri": ("Fermi su altri", "Stalled on others"),
        "mossi_24": ("Mossi nelle 24 ore", "Moved in 24 hours"),
        "mossi_12": ("Mossi nelle 12 ore", "Moved in 12 hours"),
        "senza_obiettivo": ("Senza obiettivo o tappe", "No goal or stages"),
        "scadenza": ("Scadenza entro 7 giorni", "Due within 7 days"),
        "tocca_a_te": ("Tocca a te", "Your move"),
        "aspetta_altri": ("Aspettano altri", "Waiting for others"),
        "al_lavoro": ("Al lavoro", "At work"),
        "non_partito": ("Non partiti", "Not started"),
        "chiusura": ("Chiusura proposta", "Closing proposed"),
        "fermo": ("Fermi", "Stalled"),
        "nessuno": ("Nessuno al lavoro", "Nobody at work"),
    },
    "filtro_una_risposta": ("Ripartono con una risposta", "Restart with one answer"),
    "filtro_fermi_te": ("Fermi su di te", "Stalled on you"),
    "filtro_fermi_altri": ("Aspettano altri", "Waiting on others"),
    "filtro_mossi": ("Mossi nelle 24 ore", "Moved in 24 hours"),
    "filtro_senza_obiettivo": ("Senza obiettivo o tappe", "No goal or stages"),
    "filtro_scadenza": ("Scadenza entro 7 giorni", "Due within 7 days"),
    "filtro_altri": ("Altre situazioni", "Other situations"),

    "nodo_task": "☑ {n}",
    "nodo_task_aiuto": ("{n} task aperte, {t} tue", "{n} open tasks, {t} yours"),
    "programma_leg_task": (
        "☑ = task aperte, in arancio se ce n'è una tua",
        "☑ = open tasks, orange if one is yours",
    ),

    "gesto_sessione": ("Lavora su questo…", "Work on this…"),
    "gesto_sessione_aiuto": (
        "Apre una sessione col contesto del progetto e le tue istruzioni, già legata al progetto.",
        "Opens a session with the project's context and your instructions, already linked to the "
        "project.",
    ),
    "foglio_sessione_titolo": ("Una sessione su «{nome}»", "A session on “{nome}”"),
    "foglio_sessione_contesto": (
        "Quello che la sessione legge per primo",
        "What the session reads first",
    ),
    "foglio_sessione_campo": ("Che cosa deve fare", "What it should do"),
    "foglio_sessione_proposte": ("Proposte dal progetto", "Proposed by the project"),
    "foglio_sessione_apri": ("Apri la sessione", "Open the session"),
    "sessione_aperta": (
        f"Ho aperto la sessione «{{titolo}}» {TER.it.dentro}, è legata al progetto.",
        f"I opened the session “{{titolo}}” in {TER.en.nome}, it is linked to the project.",
    ),
    "sessione_non_aperta": (
        "La sessione non si è aperta. Il progetto non è cambiato.",
        "The session did not open. The project did not change.",
    ),
    "sessione_forse": (
        f"{TER.it.Nome} non ha risposto in tempo. La sessione forse è aperta, guarda {TER.it.dentro} prima di riprovare.",
        f"{TER.en.Nome} did not answer in time. The session may be open, check {TER.en.nome} before trying again.",
    ),
    "sessione_non_c_e": (
        "Il modulo che apre le sessioni non c'è in questa versione.",
        "The part that opens sessions is not in this version.",
    ),
    "sessione_istruzioni_vuote": (
        "Scrivi che cosa deve fare la sessione.",
        "Write what the session should do.",
    ),

    "contesto_titolo": ("Contesto del progetto «{nome}»", "Context of the project “{nome}”"),
    "contesto_codice": ("Codice · {codice}", "Code · {codice}"),
    "contesto_obiettivo": ("Obiettivo", "Goal"),
    "contesto_dove": ("Dove si arriva", "Where it gets to"),
    "contesto_cammino": ("Il cammino", "The way"),
    "contesto_mancano": ("Che cosa manca", "What is left"),
    "contesto_autonomia": ("Che cosa serve per andare avanti", "What it needs to go on"),
    "contesto_attese": ("Chi aspetta chi", "Who waits for whom"),
    "contesto_ultime": ("Le ultime cose", "The latest things"),
    "contesto_legati": ("Pagine e cartelle legate", "Linked pages and folders"),
    "contesto_collegati": ("Collegamenti", "Links"),
    "contesto_come_aggiornare": (
        "Come si aggiorna il progetto mentre lavori",
        "How to update the project while you work",
    ),
    "contesto_comandi": (
        "Legati al progetto con il verbo lavoro e il codice, e scrivi ogni passo fatto con il verbo passo.",
        "Link yourself to the project with the verb lavoro and the code, and write every step done with "
        "the verb passo.",
    ),

    "come_sessione_scritta": (
        "chiave scritta dalla sessione il {giorno}",
        "key written by the session on {giorno}",
    ),
    "come_cartella_primo": (
        "la cartella del progetto nel primo messaggio",
        "the project folder in the first message",
    ),
    "come_pannello": ("pannello aperto dal progetto", "pane opened from the project"),
    "storia_passo": ("{chi} ha segnato un passo · {testo}", "{chi} marked a step · {testo}"),
    "storia_passo_sessione": (
        "la sessione {nome} ha scritto la prossima mossa",
        "the session {nome} wrote the next step",
    ),
    "storia_collega": ("{chi} ha collegato «{verso}»", "{chi} linked “{verso}”"),
    "storia_scollega": (
        "{chi} ha tolto il collegamento con «{verso}»",
        "{chi} removed the link with “{verso}”",
    ),

    "mini_scheda": ("Progetto · Sotto progetto · Codice", "Project · Subproject · Code"),
    "mini_avviso": (
        "La pagina non dice ancora a quale progetto appartiene. Si abbina con il comando qui sotto e si "
        "scrive in testa.",
        "The page doesn't say which project it belongs to yet. Link it with the command below and add it at "
        "the top.",
    ),
    "mini_da_abbinare": ("da abbinare", "to match"),

    "ricerca_parziale": ("Con una parte delle parole", "Matching some of the words"),
    "perche_nome_passato": ("Si chiamava «{nome}»", "Previously called “{nome}”"),
    "perche_alias": ("Detto anche «{alias}»", "Also called “{alias}”"),
    "perche_codice": ("Codice {codice}", "Code {codice}"),
    "perche_campo": ("Nella voce «{voce}»", "Under “{voce}”"),
    "perche_pagina": ("Nella pagina «{titolo}»", "In the page “{titolo}”"),
    "perche_cartella": ("Nella cartella «{cartella}»", "In the folder “{cartella}”"),
    "perche_task": ("Nella task «{titolo}»", "In the task “{titolo}”"),
    "perche_azienda": ("Legato all'azienda «{nome}»", "Linked to the company “{nome}”"),
    "perche_persona": ("Legato alla persona «{nome}»", "Linked to the person “{nome}”"),
    "perche_progetto": ("Legato al progetto «{nome}»", "Linked to the project “{nome}”"),
    "perche_padre": ("Dentro «{nome}»", "Inside “{nome}”"),
    "perche_sinonimo": (
        "«{cercato}» è vicino a «{trovato}»",
        "“{cercato}” is close to “{trovato}”",
    ),
    "perche_errore": (
        "Scritto «{cercato}», trovato «{trovato}»",
        "Typed “{cercato}”, found “{trovato}”",
    ),
    "perche_suono": ("Suona come «{trovato}»", "Sounds like “{trovato}”"),
    "perche_cifre": (
        "Scritto «{cercato}», letto come «{letto}»",
        "Typed “{cercato}”, read as “{letto}”",
    ),
    "perche_vicine": (
        "Le parole «{cercato}» vicine in «{dove}»",
        "The words “{cercato}” together in “{dove}”",
    ),
    "indice_non_c_e": (
        "L'indice della ricerca non c'è in questa versione. Si cerca solo nel nome.",
        "The search index is not in this version. Only the name is searched.",
    ),
    "cammino_stato_avviata": ("avviata", "started"),
    "cammino_stato_da_prendere": ("da prendere", "to do"),
    "cammino_stato_presa": ("presa", "done"),
    "collegamenti_altri": ("e altri {n}", "and {n} more"),
    "collegamenti_debole": ("legame debole", "weak link"),
    "collegamenti_leg_debole": ("a tratti = legame debole", "dashed = weak link"),
    "collegamenti_leg_forte": ("linea piena = legame forte", "solid line = strong link"),
    "grandezza_punti": ("{fatti} punti fatti su {tot}", "{fatti} points done of {tot}"),
    "sessione_proposta_adesso": ("Porta avanti «{cosa}»", "Move “{cosa}” forward"),
    "sessione_proposta_aggiorna": (
        "Aggiorna la scheda con quello che è cambiato",
        "Update the card with what has changed",
    ),
    "sessione_proposta_passo": (
        "Rileggi il progetto e fai il passo dopo",
        "Read the project again and take the next step",
    ),
}
_IT_EVO = scegli(_PAROLE_EVO, "it")
_EN_EVO = scegli(_PAROLE_EVO, "en")
_IT_SEZIONE.update(_IT_EVO)
_EN_SEZIONE.update(_EN_EVO)


def _parole_della_vista() -> dict:
    ""

    try:
        import importlib.util as _u  # noqa: PLC0415

        spec = _u.spec_from_file_location(
            "_sb_progetti_vista_parole",
            _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "sb_progetti_vista.py"),
        )
        m = _u.module_from_spec(spec)
        spec.loader.exec_module(m)
        return dict(getattr(m, "PAROLE", {}) or {})

    except Exception:  # noqa: BLE001
        return {}


_VISTA = _parole_della_vista()
for _k, _v in (_VISTA.get("it") or {}).items():
    _IT_SEZIONE.setdefault(_k, _v)
for _k, _v in (_VISTA.get("en") or {}).items():
    _EN_SEZIONE.setdefault(_k, _v)

_IT.update(_IT_SEZIONE)
_EN.update(_EN_SEZIONE)



PROGETTI: dict = _EN if inglese() else _IT


_SEZIONI: Coppie = {
    "progetti": (
        {
            "nome": ("Progetti", "Projects"),
            "aiuto": (
                "I tuoi progetti, a che punto è ognuno e che cosa ti aspetta. Il numero dice quanti aspettano "
                "una tua risposta.",
                "Your projects, where each one stands and what is waiting for you. The number says how many "
                "are waiting for your answer.",
            ),
        }
    )
}
SEZIONI: dict[str, dict[str, str]] = scegli(_SEZIONI)
SEZIONI_PRIMA_DI = "cose"

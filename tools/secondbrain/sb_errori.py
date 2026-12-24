#!/usr/bin/env python3
"""Catalogue of known pipeline errors: match a step's log to a known error and say what to do.

Usage:
  sb_errori.py catalogo                  print every known error as JSON
  sb_errori.py passo RUN_FOLDER STEP     diagnose one step of a run folder
  sb_errori.py rilettura LOG             diagnose the log of a reread
"""
























from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path



if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_lingua import Coppie, F, scegli  # noqa: E402


if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
from titolare import T  # noqa: E402


def _edizione():
    ""


    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "sb_nome_app", Path(__file__).resolve().parent / "sb_nome_app.py"
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return str(modulo.SIGLA), str(getattr(modulo, "TERMINALE", "") or "")

    except Exception:  # noqa: BLE001
        return "SB", ""


_SIGLA, _TERMINALE = _edizione()

_SU_TERMINALE = f" su {_TERMINALE}" if _TERMINALE else ""
_IN_TERMINALE = f" in {_TERMINALE}" if _TERMINALE else ""





_AZIONI: Coppie = {
    "riprova": {
        "tipo": "l0",
        "arg": "{sorgente}",
        "etichetta": ("Riprova", "Retry"),
        "comando": "uv run python tools/secondbrain/sb-app.py lancia l0 {sorgente}",
    },
    "riprendi_drive": {
        "tipo": "l0",
        "arg": "gdrive",
        "etichetta": ("Riprendi Drive", "Resume Drive"),
        "comando": "uv run python tools/secondbrain/sb-app.py lancia l0 gdrive",
    },
    "rileggi": {
        "tipo": "modo",
        "arg": "ingest",
        "etichetta": ("Rileggi e aggiorna", "Re-read and update"),
        "comando": "uv run python tools/secondbrain/sb-app.py lancia modo ingest",
    },
    "full_free": {
        "tipo": "full",
        "arg": "",
        "etichetta": "Full run free",
        "comando": "uv run python tools/secondbrain/sb-app.py lancia full",
    },
    "full_completa": {
        "tipo": "full_completa",
        "arg": "",
        "etichetta": ("Rifai la stima", "Redo the estimate"),

        "comando": "uv run python tools/secondbrain/sb-app.py stima",
        "nuova": True,
    },
    "fonti_a_mano": {
        "tipo": "come_si_fa",
        "arg": "a_mano",
        "etichetta": ("Come si fa", "How to do it"),
        "comando": "",
    },
    "pulisci_lock": {
        "tipo": "pulisci_lock",
        "arg": "",
        "etichetta": ("Togli i blocchi rimasti", "Remove the leftover locks"),

        "comando": "uv run python tools/util/sb-pipeline-ctl.py cleanup",
        "nuova": True,
    },
    "apri_plaud": {
        "tipo": "apri_app",
        "arg": "Plaud",
        "etichetta": ("Apri Plaud", "Open Plaud"),
        "comando": "open -a Plaud",
        "nuova": True,
    },
    "apri_tactiq": {
        "tipo": "apri_pagina",
        "arg": "https://app.tactiq.io/",
        "etichetta": ("Apri Tactiq", "Open Tactiq"),
        "comando": "open https://app.tactiq.io/",
        "nuova": True,
    },
    "consenso_docusign": {
        "tipo": "consenso_docusign",
        "arg": "",
        "etichetta": ("Apri il consenso", "Open the consent"),

        "comando": (
            "uv run python tools/docusign/ds-l0-api.py --consent-url, poi si apre l'indirizzo",
            "uv run python tools/docusign/ds-l0-api.py --consent-url, then the address opens",
        ),
        "nuova": True,
    },
    "copia_per_claude": {
        "tipo": "copia_per_claude",
        "arg": "",




        "etichetta": (f"Apri agente{_SU_TERMINALE}", f"Open agent{_IN_TERMINALE}"),
        "comando": "",
        "nuova": True,
    },
}


AZIONI: dict[str, dict] = scegli(_AZIONI)


CHI = ("app", "tu", "claude", "nessuno")

GRAVITA = ("errore", "avviso", "nota")


@dataclass(frozen=True)
class Voce:
    ""

    id: str
    passi: tuple[str, ...]

    firme: tuple[str, ...]
    causa: str
    rimedio: str
    azione: str | None = None
    chi: str = "app"

    rc: tuple[int, ...] = ()
    gravita: str = "errore"

    peso: int = 50

    ritenta: bool = False

    anche_con_rc_0: bool = False

    visto: tuple[str, ...] = ()

    nota: str = ""
    _rx: re.Pattern | None = field(default=None, compare=False, repr=False)

    def __post_init__(self) -> None:


        firme = (*self.firme, *FIRME_IN_INGLESE.get(self.id, ()))
        if firme:
            object.__setattr__(self, "_rx", re.compile("|".join(f"(?:{f})" for f in firme)))


_CODA = "system/failure-queue.json"

_NOTA_ACCESSO_SCADUTO = (
    "Each account has its own login: redo the mail login with tools/email/em-l0-auth.py <etichetta>, Drive with "
    "tools/gdrive/gd-l0-auth.py --account <etichetta>, and the calendar asks for it on its own with "
    "tools/calendar/ca-l0-download.py --account <etichetta>."
)






FIRME_IN_INGLESE: dict[str, tuple[str, ...]] = {
    # the run diary of SBK writes a stopped attempt INTERRUPTED (INTERROTTO in older diaries)
    "fermato-dal-log": (r"^INTERRUPTED$",),
    "decadimento-illeggibile": (r"Decay state unreadable",),
    "memoria-guardiano": (r"TERMINATED by the memory guardian", r"KILLED by the memory guardian"),
    "recuperato-dopo-memoria": (r"CLOSED on attempt \d+", r"recovered from the line stop"),
    "memoria-cede": (r"GIVES WAY FOR MEMORY", r"Exit 75: gives way for memory"),
    "porta-chiusa": (r"GATE CLOSED",),
    "lock-tenuto": (r"LOCK HELD",),
    "stadio-tetto-di-tempo": (r"TIMEOUT after",),
    "qualita-peggiorata": (r"ratchet baseline NOT updated",),
    "schede-sparite": (r"ENTITIES VANISHED from the brain",),
    "fonti-a-mano-indietro": (r"L0 beyond its own pace",),
    "modelli-fermi-dopo-una-perdita-rimessa": (
        r"\(cancello_spesa\) — before did not close everything: [^;,]*skipped \(perdita_rimessa\)",
    ),
    "perdita-ripetuta": (r"at every run: a fix is needed",),
    "fermata-di-linea": (r"does NOT start: line stopped", r"LINE STOP"),
    "events-db-sceso": (
        r"events\.db: rows went down after the backfill \([^)]*\): put back the copy(?!.*could not be kept)"
        r"(?!.*stayed ahead)",
    ),
    "events-db-rimesso-prima-del-backfill": (
        r"events\.db: rows went down before the backfill compared with its copy \([^)]*\): "
        r"(?:put back from the copy the rows that were missing|put back the copy, the db was not there)"
        r"(?!.*stayed ahead)",
    ),
    "events-db-copia-intera-prima-del-backfill": (
        r"events\.db: rows went down before the backfill compared with its copy \([^)]*\): put back the full copy"
        r"(?!.*stayed ahead)",
    ),
    "events-db-sotto-la-copia": (
        r"events\.db: rows went down (?:before the backfill compared with its copy|after the backfill) \([^)]*\), "
        r"and it was not possible to put back either the missing rows or the full copy",
    ),
    "events-db-copia-piu-vecchia": (
        r"events\.db: rows went down after the backfill \([^)]*\), and the copy is older than the registry"
        r"(?!.*stayed ahead)",
    ),
    "events-db-copie-accanto": (r"copies of the event registry kept alongside: \d+",),
    "events-db-versione-non-tenuta": (
        r"events\.db: rows went down (?:after|before) the backfill(?!.*stayed ahead)[^(]*\([^)]*\): "
        r"put back the copy.*could not be kept",
    ),
    "events-db-segno-avanti": (
        r"events\.db: rows went down (?:after|before) the backfill.*(?:put back the copy|put back from the copy).*"
        r"the mark of where the step had got to stayed ahead",
    ),
    "events-db-non-rimesso": (
        r"events\.db: rows went down after the backfill .* and the copy is not put back",
        r"rows of events\.db went down .* and the copy is not put back",
    ),
    "guardia-rimette": (
        r"RESUMES AT THE NEXT RUN \(exit -?\d+\) after [\d.]+ s: "
        r".*(put back as it was|put back the copy from before|put back from the copy from before|GATE CLOSED)",
    ),
    "perdite-da-rimettere-a-mano": (
        r"losses to put back by hand",
        r"left \S+ with .*(vanished|fewer|there was no copy to put back)",
    ),
    "versioni-messe-da-parte": (
        r"versions set aside: (?!.*could not be set aside).*went down while",
    ),
    "versioni-non-messe-da-parte": (
        r"versions set aside: (?!the marks of ).*could not be set aside",
    ),
    "segni-non-rimessi": (r"the marks of .+ were not put back",),
    "attio-chiave": (r"Attio key for .* missing",),
    "attio-elenco-troncato": (r"cap of \d+ pages reached", r"meetings not scanned"),
    "posta-file-illeggibile": (r"messages\.parquet can't be read \(\w+\): the mailbox stops",),
    "drive-elenco-illeggibile": (r"Drive stops instead of downloading everything again",),
    "drive-cartelle-da-riprendere-ritmo": (r"To resume for Google's rate limit: ",),
    "drive-cartelle-da-riprendere-errore": (r"To resume after a Google error: ",),
    "slack-canali-file-illeggibile": (r"channels stopped by an unreadable file",),
    "github-accesso": (r"Access goes through `gh`",),
    "scarico-fuori-regola": (r"^riscarico · OUT OF RULE",),
}















_CAUSE_E_RIMEDI: Coppie = {
    "plaud-accesso-scaduto": (
        (
            "L'accesso a Plaud è scaduto e non si rinnova da solo.",
            "The access to Plaud has expired and does not renew on its own.",
        ),
        (
            "Apri l'app Plaud sul Mac e fai l'accesso, poi riprova. Il resto lo fa il giro.",
            "Open the Plaud app on the Mac and sign in, then retry. The run does the rest.",
        ),
    ),
    "plaud-app-non-leggibile": (
        (
            "I dati di accesso dell'app Plaud sul Mac non si leggono, di solito perché l'app non ha un accesso valido.",
            "The Plaud app's login data on the Mac can't be read, usually because the app has no valid sign-in.",
        ),
        (
            "Apri l'app Plaud sul Mac e fai l'accesso, poi riprova.",
            "Open the Plaud app on the Mac and sign in, then retry.",
        ),
    ),
    "plaud-lista-rifiutata": (
        (
            "Plaud ha rifiutato la richiesta della lista delle registrazioni.",
            "Plaud refused the request for the list of recordings.",
        ),
        (
            "Riprova. Se succede ancora, apri l'app Plaud e rifai l'accesso.",
            "Retry. If it happens again, open the Plaud app and sign in again.",
        ),
    ),
    "plaud-lista-vuota": (
        (
            "Plaud ha dato una lista vuota, e di solito vuol dire che l'accesso è scaduto.",
            "Plaud returned an empty list, which usually means the sign-in has expired.",
        ),
        (
            "Riprova. Se la lista resta vuota, apri l'app Plaud e rifai l'accesso.",
            "Retry. If the list stays empty, open the Plaud app and sign in again.",
        ),
    ),
    "plaud-modo-vecchio": (
        (
            "Lo scarico di Plaud è partito nel modo vecchio, che legge da una scheda di Chrome.",
            "The Plaud download started in the old way, which reads from a Chrome tab.",
        ),
        (
            "Il giro usa il modo diretto, senza Chrome. Se lo vedi, lo correggo io.",
            "The run uses the direct way, without Chrome. If you see this, I'll fix it.",
        ),
    ),
    "tactiq-accesso": (
        ("Tactiq non trova il tuo accesso in Chrome.", "Tactiq can't find your sign-in in Chrome."),
        (
            "Apri Tactiq in Chrome, fai l'accesso, poi riprova.",
            "Open Tactiq in Chrome, sign in, then retry.",
        ),
    ),
    "tactiq-modo-vecchio": (
        (
            "Lo scarico di Tactiq è partito nel modo vecchio, che chiede una scheda di Chrome aperta.",
            "The Tactiq download started in the old way, which needs a Chrome tab open.",
        ),
        (
            "Il giro usa il modo diretto, senza Chrome. Se lo vedi, lo correggo io.",
            "The run uses the direct way, without Chrome. If you see this, I'll fix it.",
        ),
    ),
    "docusign-chiavi-mancanti": (
        ("Mancano sul Mac le chiavi di DocuSign.", "The DocuSign keys are missing on the Mac."),
        (
            "Riprovare non serve. Vanno rimesse nel Portachiavi, le preparo io e ti chiedo solo quello che manca.",
            "Retrying won't help. They need to go back in the Keychain, I'll set them up and only ask you for what's missing.",
        ),
    ),
    "docusign-consenso": (
        (
            "DocuSign aspetta il tuo consenso per l'app che legge i contratti.",
            "DocuSign is waiting for your consent for the app that reads the contracts.",
        ),
        (
            "Apri la pagina del consenso, accetta, poi riprova.",
            "Open the consent page, accept, then retry.",
        ),
    ),
    "docusign-accesso-rifiutato": (
        ("DocuSign ha rifiutato l'accesso dell'app.", "DocuSign refused the app's access."),
        (
            "Riprovare non serve. Controllo io chiavi e permessi.",
            "Retrying won't help. I'll check the keys and permissions.",
        ),
    ),
    "google-accesso-scaduto": (
        (
            "L'accesso a Google di un account è scaduto.",
            "The Google sign-in of an account has expired.",
        ),
        (
            "Va rifatto l'accesso di quell'account, è un minuto nel browser. Ti guido io.",
            "That account needs to sign in again, it's a minute in the browser. I'll guide you.",
        ),
    ),
    "slack-accesso": (
        ("Slack non riconosce più il collegamento.", "Slack no longer recognizes the connection."),
        (
            "Va ricollegato Slack con il tuo account. Ti guido io.",
            "Slack needs to be reconnected with your account. I'll guide you.",
        ),
    ),
    "attio-chiave": (
        ("Manca la chiave di Attio sul Mac.", "The Attio key is missing on the Mac."),
        (
            "Serve la chiave dalle impostazioni di Attio. Ti dico io dove si prende e dove va messa.",
            "The key from Attio's settings is needed. I'll tell you where to get it and where it goes.",
        ),
    ),
    "clickup-chiave": (
        ("ClickUp non accetta la chiave del Mac.", "ClickUp doesn't accept the Mac's key."),
        (
            "Serve una chiave nuova dalle impostazioni di ClickUp. Ti dico io dove va.",
            "A new key from ClickUp's settings is needed. I'll tell you where it goes.",
        ),
    ),
    "personio-accesso": (
        (
            "Personio non accetta le credenziali del Mac.",
            "Personio doesn't accept the Mac's credentials.",
        ),
        (
            "Vanno rifatte nelle impostazioni di Personio. Ti dico io quali servono.",
            "They need to be redone in Personio's settings. I'll tell you which ones are needed.",
        ),
    ),
    "whoop-accesso": (
        ("Manca l'accesso a Whoop.", "The Whoop sign-in is missing."),
        (
            "Va rifatto l'accesso a Whoop dal browser. Ti guido io.",
            "Whoop needs to sign in again from the browser. I'll guide you.",
        ),
    ),
    "notion-chiave": (
        ("Manca la chiave di Notion sul Mac.", "The Notion key is missing on the Mac."),
        (
            "Notion è archiviato. Se ti serve ancora, la rimetto io.",
            "Notion is archived. If you still need it, I'll put it back.",
        ),
    ),
    "github-accesso": (
        (
            "Il collegamento con GitHub dal Mac non risponde.",
            "The GitHub connection from the Mac isn't responding.",
        ),
        (
            "Va rifatto l'accesso a GitHub sul Mac, è un minuto. Ti guido io.",
            "GitHub needs to sign in again on the Mac, it's a minute. I'll guide you.",
        ),
    ),
    "portachiavi-in-attesa": (
        (
            "Il Portachiavi del Mac chiede il tuo permesso e il passo è rimasto ad aspettare.",
            "The Mac's Keychain is asking for your permission and the step stayed waiting.",
        ),
        (
            "Guarda se c'è una finestra del Portachiavi aperta, consenti, poi riprova.",
            "Check whether a Keychain window is open, allow it, then retry.",
        ),
    ),
    "credito-finito": (
        (
            "Il credito delle chiamate al modello è finito.",
            "The credit for the model calls has run out.",
        ),


        (
            "Le chiamate al modello passano dagli abbonamenti. Se compare, una strada a consumo è stata aperta a mano, "
            "guarda chi.",
            "The model calls go through the subscriptions. If this shows up, a pay-per-use route was opened by hand, check which.",
        ),
    ),
    "porta-consumo-chiusa": (
        (
            "Uno step ha provato a chiamare il modello con una chiave a pagamento ed è stato bloccato. Non ha speso niente.",
            "A step tried to call the model with a paid key and was blocked. Nothing was spent.",
        ),
        ("Lo tolgo io.", "I'll remove it."),
    ),
    "rilettura-chiave-modello": (
        (
            "Manca la chiave per gli step a pagamento, e la rilettura con la spesa non è partita.",
            "The key for the paid steps is missing, and the reread with spending didn't start.",
        ),


        (
            "I tre stadi girano sugli abbonamenti e la chiave non serve, non c'è niente da fare.",
            "The three steps run on your subscriptions and the key isn't needed, there's nothing to do.",
        ),
    ),
    "rilettura-coda-illeggibile": (
        (
            "Il registro degli errori della pipeline non si legge, e senza non si può dire com'è andata.",
            "The pipeline's error log can't be read, and without it there's no way to tell how it went.",
        ),
        ("Lo sistemo io, poi rilanci.", "I'll fix it, then you run it again."),
    ),
    "rilettura-senza-consenso": (
        (
            "Gli step a pagamento non avevano il tuo via libera e sono rimasti fuori.",
            "The paid steps didn't have your go-ahead and were left out.",
        ),

        (
            "I tre stadi girano sugli abbonamenti dentro il Full run, senza spesa da confermare.",
            "The three steps run on your subscriptions inside the Full run, with no spending to confirm.",
        ),
    ),
    "rilettura-gia-in-corso": (
        (
            "Un'altra rilettura o un altro run stava già girando, e questa non è partita.",
            "Another reread or another run was already going, and this one didn't start.",
        ),
        (
            "Aspetta che finisca. Se non gira niente e resta bloccata, togli i blocchi rimasti.",
            "Wait for it to finish. If nothing is running and it stays stuck, remove the leftover locks.",
        ),
    ),
    "stadio-senza-il-suo-file": (
        (
            "Uno step ha detto di aver finito ma non ha scritto il suo file, e la rilettura non lo conta come chiuso.",
            "A step said it had finished but didn't write its file, and the reread doesn't count it as closed.",
        ),
        ("Lo guardo io, poi rileggi.", "I'll look at it, then you reread."),
    ),
    "memoria-guardiano": (
        (
            "Lo step chiedeva più memoria di quella libera e il guardiano l'ha fermato per proteggere il Mac.",
            "The step was asking for more memory than was free and the guard stopped it to protect the Mac.",
        ),
        (
            "La pipeline riprova da sola fino a tre volte. Se non basta, chiudi le app pesanti, per esempio Chrome con "
            "molte schede, e rileggi.",
            "The pipeline retries on its own up to three times. If that's not enough, close the heavy apps, for example Chrome with many tabs, and reread.",
        ),
    ),
    "parquet-relazioni-rovinato": (
        (
            "Il file delle relazioni estratte è rovinato, e gli step che lo usano si sono fermati per non sporcare il "
            "cervello.",
            "The file of the extracted relationships is corrupted, and the steps that use it stopped so as not to dirty the brain.",
        ),
        (
            "Riprovare non serve. Lo riparo io, poi rilanci.",
            "Retrying won't help. I'll repair it, then you run it again.",
        ),
    ),
    "copia-del-cervello-prima-di-rileggere": (
        (
            "Prima di cambiare il cervello serve una copia recente, e non sono riuscito a farla. La rilettura si è "
            "fermata prima di toccarlo.",
            "Before changing the brain a recent copy is needed, and I couldn't make one. The reread stopped before touching it.",
        ),
        (
            "Di solito è lo spazio sul disco. Lo controllo io, poi riprendi da dove si è fermata.",
            "It's usually the disk space. I'll check it, then you pick up where it stopped.",
        ),
    ),
    "fonte-non-indicizzata": (
        (
            "L'indice di ricerca non è riuscito a leggere una fonte. Le altre sono a posto e la rilettura è andata "
            "avanti.",
            "The search index couldn't read one source. The others are fine and the reread went on.",
        ),
        (
            "Al prossimo giro la riprova da sola. Se resta ferma, la guardo io.",
            "On the next run it retries on its own. If it stays stuck, I'll look at it.",
        ),
    ),
    "conio-rosso": (
        (
            "L'estrazione dei fatti avrebbe creato troppe schede di persone composte, cioè con più persone nello "
            "stesso nome, e si è fermata prima di scriverle. Il cervello è com'era e i dati nuovi si rileggono al "
            "prossimo run.",
            "The fact extraction would have created too many composite people cards, with more than one person in "
            "the same name, and stopped before writing them. The brain is as it was and the new data is read again "
            "at the next run.",
        ),
        (
            "Decidi tu se accettare. Ti preparo il confronto con i nomi d'esempio.",
            "You decide whether to accept. I'll prepare the comparison with example names for you.",
        ),
    ),
    "conii-al-deposito": (
        (
            "Questo giro ha messo da parte dei nomi invece di farli diventare persone, perché sembravano aziende, gruppi di "
            "nomi o ruoli. I loro fatti non sono nel cervello, stanno nel deposito e non si perdono.",
            "This run set some names aside instead of turning them into people, because they looked like companies, "
            "groups of names or roles. Their facts are not in the brain, they are in the deposit and are not lost.",
        ),
        (
            "Non devi fare niente adesso. Se vuoi, li guardo io e ti propongo quali riprendere.",
            "You don't need to do anything now. If you like, I'll look at them and suggest which to take back.",
        ),
    ),
    "database-file-vuoto": (
        (
            "Un file di dati vuoto bloccava la preparazione del database.",
            "An empty data file was blocking the database preparation.",
        ),
        (
            "Riprovare non serve. Lo tolgo io dal percorso, con il tuo via libera.",
            "Retrying won't help. I'll take it out of the path, with your go-ahead.",
        ),
    ),
    "schema-dati-cambiato": (
        (
            "Un file di dati non ha più la forma che lo step si aspetta.",
            "A data file no longer has the shape the step expects.",
        ),
        (
            "Riprovare non serve. È un difetto del codice, lo guardo io.",
            "Retrying won't help. It's a code defect, I'll look at it.",
        ),
    ),
    "orchestratore-rotto": (
        (
            "La pipeline stessa si è fermata per un difetto del suo codice.",
            "The pipeline itself stopped on a defect in its own code.",
        ),
        ("Riprovare non serve. Lo correggo io.", "Retrying won't help. I'll fix it."),
    ),
    "stadio-tetto-di-tempo": (
        (
            "Uno step non ha finito nel tempo massimo.",
            "A step didn't finish within the time limit.",
        ),
        (
            "Rileggi. Se si ripete, il tempo massimo va alzato e lo faccio io.",
            "Reread. If it repeats, the time limit needs raising and I'll do it.",
        ),
    ),
    "fermata-di-linea": (
        (
            "Uno step prima non ha chiuso, e quelli che usano il suo lavoro non sono partiti per non lavorare su dati a metà.",
            "An earlier step didn't close, and the ones that use its work didn't start so as not to work on half-done "
            "data.",
        ),
        (
            "Si sistema lo step che si è fermato, poi si rilegge. Quelli già chiusi non si perdono.",
            "The step that stopped gets fixed, then you reread. The ones already closed aren't lost.",
        ),
    ),
    "rilettura-incompleta": (
        (
            "La rilettura ha chiuso senza fare tutti gli step.",
            "The reread closed without doing all the steps.",
        ),
        (
            "Rileggi. Se resta incompleta, guardo io quali step mancano e perché.",
            "Reread. If it stays incomplete, I'll look at which steps are missing and why.",
        ),
    ),
    "lavoro-rimasto-appeso": (
        (
            "Alla fine sono rimasti dei blocchi di step già morti.",
            "At the end some locks of already-dead steps were left behind.",
        ),
        (
            "Toglili con un tocco, non ferma niente di vivo.",
            "Remove them with one tap, it stops nothing that's alive.",
        ),
    ),
    "qualita-peggiorata": (
        (
            "Una misura di qualità del cervello è andata oltre il suo margine, di solito schede di persone che sono in "
            "realtà gruppi o uffici.",
            "A quality measure of the brain went past its margin, usually people cards that are actually groups or offices.",
        ),
        (
            "Non devi firmare niente. La riparo io togliendo quelle schede dal cervello, e la misura torna a posto da sola.",
            "You don't have to sign anything. I'll repair it by taking those cards out of the brain, and the measure goes back to normal on its own.",
        ),
    ),
    "schede-sparite": (
        (
            "Delle schede sono uscite dal cervello senza che nessuno l'abbia deciso, a volte è un file rotto messo da parte.",
            "Some cards left the brain without anyone deciding so, sometimes it's a broken file set aside.",
        ),
        (
            "Non devi fare niente. Le cerco io e le rimetto al loro posto, o dico chi le ha tolte e perché.",
            "You don't have to do anything. I'll look for them and put them back, or say who removed them and why.",
        ),
    ),
    "cervello-fermo": (
        (
            "Il cervello non riceve fatti nuovi da troppi giorni.",
            "The brain hasn't received new facts for too many days.",
        ),
        ("Rileggi e aggiorna, senza spesa.", "Reread and update, with no spending."),
    ),
    "fonti-a-mano-indietro": (
        (
            "Alcune fonti che porti tu sono indietro.",
            "Some sources you bring in yourself are behind.",
        ),
        (
            "Le trovi fra le fonti da portare a mano, con i passi da fare.",
            "You'll find them among the sources to bring in by hand, with the steps to follow.",
        ),
    ),
    "recuperato-dopo-memoria": (
        (
            "Uno step si era fermato per la memoria e al tentativo dopo ha chiuso.",
            "A step had stopped for memory and closed on the next attempt.",
        ),
        ("Non serve fare niente.", "Nothing to do."),
    ),
    "fonti-mai-costruite": (
        (
            "Alcune fonti sono dichiarate e non ancora collegate.",
            "Some sources are declared and not yet connected.",
        ),
        (
            "Non serve fare niente adesso, sono nell'elenco delle fonti da collegare.",
            "Nothing to do for now, they're in the list of sources to connect.",
        ),
    ),
    "copia-cervello-fallita": (
        (
            "La copia di sicurezza del cervello non è riuscita, e senza copia la rilettura non parte.",
            "The safety copy of the brain failed, and without a copy the reread doesn't start.",
        ),
        (
            "Di solito è lo spazio sul disco. Lo controllo io, poi si rifà.",
            "It's usually the disk space. I'll check it, then it gets redone.",
        ),
    ),
    "calendario-account-non-collegato": (
        (
            "Un account del calendario non si è collegato. Gli altri sono stati scaricati.",
            "A calendar account didn't connect. The others were downloaded.",
        ),
        (
            "Va rifatto il collegamento di quell'account. Ti guido io.",
            "That account's connection needs redoing. I'll guide you.",
        ),
    ),
    "calendario-account-senza-eventi": (
        (
            "Un account senza eventi mandava in errore il riepilogo e fermava gli account dopo.",
            "An account with no events was breaking the summary and stopping the accounts after it.",
        ),
        (
            "Era un difetto del codice, corretto il 5 ottobre. Se lo rivedi, lo correggo io.",
            "It was a code defect, fixed on 5 October. If you see it again, I'll fix it.",
        ),
    ),
    "email-messaggi-mancanti": (
        ("Alcuni messaggi non sono arrivati.", "Some messages didn't arrive."),
        (
            "Riprova, il giro scarica solo quelli che mancano.",
            "Retry, the run downloads only the ones that are missing.",
        ),
    ),
    "drive-cartelle-da-riprendere-ritmo": (
        (
            "Google ha chiesto di rallentare su alcune cartelle condivise di Drive.",
            "Google asked to slow down on some shared Drive folders.",
        ),
        (
            "Il resto è scaricato, quelle cartelle si riprendono al prossimo run.",
            "Everything else is downloaded, those folders are picked up in the next run.",
        ),
    ),
    "drive-cartelle-da-riprendere-errore": (
        (
            "Alcune cartelle condivise di Drive non si sono potute leggere, Google ha risposto con un errore suo.",
            "Some shared Drive folders couldn't be read, Google replied with an error of its own.",
        ),
        (
            "Il resto è scaricato, quelle cartelle si riprovano al prossimo run.",
            "Everything else is downloaded, those folders are tried again in the next run.",
        ),
    ),
    "slack-elenco-canali-mancante": (
        (
            "Manca l'elenco dei canali di Slack, che si fa per primo.",
            "The list of Slack channels is missing, and it's done first.",
        ),
        (
            "Riprova Slack, l'elenco si rifà prima dei canali.",
            "Retry Slack, the list gets rebuilt before the channels.",
        ),
    ),
    "slack-regola-esclusioni": (
        (
            "L'elenco dei canali escludeva chat fuori dalla regola che hai dato, e si è fermato per non sbagliare.",
            "The channel list was excluding chats outside the rule you gave, and it stopped so as not to get it wrong.",
        ),
        ("Riprovare non serve. Lo controllo io.", "Retrying won't help. I'll check it."),
    ),
    "slack-senza-conversazioni": (
        (
            "Slack non ha dato nessun canale, di solito per i permessi del collegamento.",
            "Slack returned no channels, usually because of the connection's permissions.",
        ),
        ("Riprovare non serve. Lo guardo io.", "Retrying won't help. I'll look at it."),
    ),
    "slack-dm-interrotti": (
        (
            "Alcune chat dirette si sono interrotte a metà e non sono state salvate.",
            "Some direct chats broke off halfway and weren't saved.",
        ),
        ("Riprova, riprendono da dove erano.", "Retry, they pick up where they were."),
    ),
    "slack-elenco-persone": (
        (
            "Slack non dà l'elenco delle persone di alcuni workspace. Succede dal 5 settembre e dipende da Slack.",
            "Slack isn't giving the list of people for some workspaces. It's been happening since 5 September and depends on Slack.",
        ),
        (
            "Non serve fare niente, i messaggi arrivano lo stesso.",
            "Nothing to do, the messages arrive anyway.",
        ),
    ),
    "slack-canali-non-raggiungibili": (
        (
            "Alcuni canali non si raggiungono più, cancellati o senza accesso.",
            "Some channels can't be reached anymore, deleted or without access.",
        ),
        ("Non serve fare niente, si saltano.", "Nothing to do, they get skipped."),
    ),
    "attio-elenco-troncato": (
        ("Attio ha dato un elenco a metà.", "Attio returned a half-done list."),
        (
            "Riprova. Se succede ancora, è un limite del codice e lo alzo io.",
            "Retry. If it happens again, it's a code limit and I'll raise it.",
        ),
    ),
    "attio-registrazione-cancellata": (
        (
            "Qualche registrazione risulta cancellata in Attio.",
            "Some recordings show as deleted in Attio.",
        ),
        ("Non serve fare niente.", "Nothing to do."),
    ),
    "clickup-membri": (
        (
            "ClickUp non dava l'elenco dei membri, l'indirizzo era cambiato.",
            "ClickUp wasn't giving the list of members, the address had changed.",
        ),
        (
            "Corretto il 5 settembre. Se lo rivedi, lo correggo io.",
            "Fixed on 5 September. If you see it again, I'll fix it.",
        ),
    ),
    "clickup-errori": (
        (
            "ClickUp ha chiuso con errori su alcune parti.",
            "ClickUp finished with errors on some parts.",
        ),
        (
            "Riprova, il giro riprende solo quello che è cambiato.",
            "Retry, the run picks up only what has changed.",
        ),
    ),
    "personio-report-archiviati": (
        (
            "Alcuni report di Personio sono archiviati e non si aggiornano da soli.",
            "Some Personio reports are archived and don't update on their own.",
        ),
        (
            "Se ti servono, aprili sul sito di Personio e aggiornali. Il resto di Personio arriva lo stesso.",
            "If you need them, open them on the Personio site and update them. The rest of Personio arrives anyway.",
        ),
    ),
    "personio-selezione-fuori-piano": (
        (
            "La parte della selezione del personale non è nel piano Personio.",
            "The recruiting part isn't in the Personio plan.",
        ),
        ("Non serve fare niente.", "Nothing to do."),
    ),
    "whoop-dati-a-meta": (
        ("Whoop non ha dato una parte dei dati.", "Whoop didn't give part of the data."),
        ("Riprova.", "Retry."),
    ),
    "notion-commenti": (
        (
            "Notion non lascia leggere i commenti. Notion è archiviato.",
            "Notion won't let the comments be read. Notion is archived.",
        ),
        ("Non serve fare niente.", "Nothing to do."),
    ),
    "tactiq-risposta-errata": (
        ("Tactiq ha risposto con un errore.", "Tactiq replied with an error."),
        (
            "Riprova. Se succede ancora, lo guardo io.",
            "Retry. If it happens again, I'll look at it.",
        ),
    ),
    "file-in-errore": (
        ("Alcune registrazioni non sono state scaricate.", "Some recordings weren't downloaded."),
        (
            "Riprova, il giro prende solo quelle che mancano.",
            "Retry, the run takes only the ones that are missing.",
        ),
    ),
    "drive-tetto-di-tempo": (
        (
            "Google Drive non ha finito nel tempo massimo del passo.",
            "Google Drive didn't finish within the step's time limit.",
        ),
        (
            "Riprendi Drive da solo. Rilegge l'elenco e salta i file già presi.",
            "Drive resumes on its own. It rereads the list and skips the files already taken.",
        ),
    ),
    "drive-cartella-non-letta": (
        (
            "Una cartella condivisa di Drive non si è potuta leggere, Google ha risposto con un errore suo.",
            "A shared Drive folder couldn't be read, Google replied with an error of its own.",
        ),
        (
            "Riprendi Drive da solo, quella cartella si rilegge.",
            "Drive resumes on its own, that folder gets reread.",
        ),
    ),
    "drive-account-non-collegato": (
        (
            "Un account di Drive non si è collegato. Gli altri sono stati scaricati.",
            "A Drive account didn't connect. The others were downloaded.",
        ),
        ("Riprovare non serve. Lo guardo io.", "Retrying won't help. I'll look at it."),
    ),
    "drive-file-non-scaricabili": (
        (
            "Alcuni file di Drive non si possono scaricare, troppo grandi da esportare o non scaricabili.",
            "Some Drive files can't be downloaded, too big to export or not downloadable.",
        ),
        ("Non serve fare niente, si saltano.", "Nothing to do, they get skipped."),
    ),
    "disco-pieno": (
        ("Il disco del Mac è pieno.", "The Mac's disk is full."),
        (
            "Serve spazio libero. Ti dico io cosa si può togliere senza perdere niente, poi riprova.",
            "Free space is needed. I'll tell you what can be removed without losing anything, then retry.",
        ),
    ),
    "comando-scritto-male": (
        (
            "Il comando del passo era scritto male e lo script non è nemmeno partito.",
            "The step's command was written wrong and the script didn't even start.",
        ),
        (
            "Non dipende dai dati né dagli accessi. È un difetto del giro, lo correggo io.",
            "It doesn't depend on the data or the sign-ins. It's a defect in the run, I'll fix it.",
        ),
    ),
    "memoria-cede": (
        (
            "Lo step si è fermato da solo perché la memoria del Mac era in pericolo.",
            "The step stopped on its own because the Mac's memory was at risk.",
        ),
        (
            "Riprova da solo appena il Mac ha spazio. Se succede spesso, chiudi le app pesanti.",
            "It retries on its own as soon as the Mac has room. If it happens often, close the heavy apps.",
        ),
    ),
    "scarico-senza-memoria": (
        (
            "Lo scarico non è partito perché in quel momento il Mac non aveva abbastanza memoria libera.",
            "The download didn't start because the Mac didn't have enough free memory at that moment.",
        ),
        (
            "Il giro aspetta due minuti e riprova da solo. Se non basta, lo scarico riparte al giro dopo. "
            "Non c'è niente da togliere.",
            "The run waits two minutes and retries on its own. If that's not enough, the download starts again at "
            "the next run. There's nothing to remove.",
        ),
    ),
    "lock-tenuto": (
        (
            "Un'altra copia dello stesso passo stava già girando.",
            "Another copy of the same step was already running.",
        ),
        (
            "Il giro aspetta due minuti e riprova da solo. Se si ripete senza che giri niente, togli i blocchi rimasti.",
            "The run waits two minutes and retries on its own. If it repeats with nothing running, remove the leftover locks.",
        ),
    ),
    "lock-tenuto-codice": (
        (
            "Un'altra copia dello stesso passo stava già girando.",
            "Another copy of the same step was already running.",
        ),
        (
            "Il giro aspetta due minuti e riprova da solo. Se si ripete senza che giri niente, togli i blocchi rimasti.",
            "The run waits two minutes and retries on its own. If it repeats with nothing running, remove the leftover locks.",
        ),
    ),
    "rete-assente": (
        (
            "Il Mac non raggiungeva il servizio, la rete era giù.",
            "The Mac couldn't reach the service, the network was down.",
        ),
        ("Controlla la connessione e riprova.", "Check the connection and retry."),
    ),
    "servizio-errore-suo": (
        (
            "Il servizio ha risposto con un errore suo.",
            "The service replied with an error of its own.",
        ),
        (
            "Di solito passa da solo. Riprova fra qualche minuto.",
            "It usually clears on its own. Retry in a few minutes.",
        ),
    ),
    "rete-lenta": (
        (
            "Il servizio rispondeva piano o chiedeva di rallentare.",
            "The service was responding slowly or asking to slow down.",
        ),
        ("Riprova fra un po'.", "Retry in a while."),
    ),
    "tetto-di-tempo": (
        (
            "Il passo non ha finito nel tempo massimo e il giro l'ha fermato.",
            "The step didn't finish within the time limit and the run stopped it.",
        ),
        (
            "Riprova. Se succede ancora, il tempo massimo va alzato e lo faccio io.",
            "Retry. If it happens again, the time limit needs raising and I'll do it.",
        ),
    ),
    "fermato": (
        ("Il passo è stato fermato prima della fine.", "The step was stopped before the end."),
        (
            "Quando vuoi riprendi. I passi già chiusi non si rifanno.",
            "Resume when you want. The steps already closed aren't redone.",
        ),
    ),
    "fermato-dal-log": (
        ("Il passo è stato fermato prima della fine.", "The step was stopped before the end."),
        (
            "Quando vuoi riprendi. I passi già chiusi non si rifanno.",
            "Resume when you want. The steps already closed aren't redone.",
        ),
    ),
    "permesso-macos": (
        (
            "Il Mac non dà il permesso di leggere quei file al programma che ha lanciato il passo.",
            "The Mac isn't giving the program that launched the step permission to read those files.",
        ),
        (
            "Il permesso si dà una volta, in Impostazioni di Sistema, Privacy e sicurezza, Accesso completo al disco. Lì va "
            f"acceso {_SIGLA}, o il terminale se il giro parte da lì. Poi si riprova.",
            f"The permission is given once, in System Settings, Privacy & Security, Full Disk Access. There you turn on {_SIGLA}, or the terminal if the run starts from there. Then you retry.",
        ),
    ),
    "errore-del-codice": (
        (
            "Il passo si è fermato per un errore del programma.",
            "The step stopped on a program error.",
        ),
        ("Riprovare non serve. Lo guardo io.", "Retrying won't help. I'll look at it."),
    ),

    "porta-chiusa": (
        (
            "Uno step avrebbe tolto righe di quello che c'era prima, e la scrittura si è fermata. Il file è rimasto "
            "com'era.",
            "A step would have removed rows of what was there before, and the write was stopped. The file stayed as "
            "it was.",
        ),
        (
            "Non si è perso niente e non serve riprovare, si fermerebbe uguale. Va corretto lo step, lo guardo io.",
            "Nothing was lost and retrying won't help, it would stop the same way. The step needs fixing, I'll look at "
            "it.",
        ),
    ),
    "decadimento-illeggibile": (
        (
            "Lo stato dei rapporti che si raffreddano non si legge, e lo step si è fermato per non ripartire da zero.",
            "The state of the relationships that are cooling can't be read, and the step stopped so as not to start from zero.",
        ),



        (
            "La rilettura lo rilancia da sola qualche volta, e ogni volta si ferma allo stesso punto finché non torna una "
            "copia buona dello stato. La rimetto io, dalle sue copie o dal backup, poi lo step riparte da lì.",
            "The reread relaunches it on its own a few times, and each time it stops at the same point until a good "
            "copy of the state is back. I'll put it back, from its copies or from the backup, then the step starts "
            "again from there.",
        ),
    ),
    "events-db-sceso": (
        (
            "Il registro degli eventi aveva perso righe dopo lo step che lo aggiorna. È già rimessa la copia di prima, e "
            "la versione che lo step aveva lasciato, se c'era, è tenuta da parte. Anche il segno di dove era arrivato lo "
            "step è tornato con la copia, o è tolto se la copia non aveva il suo, così al giro dopo lo step rifà dalle sue "
            "fonti le righe nuove.",
            "The event log had lost rows after the step that updates it. The earlier copy is already back, and the "
            "version the step had left, if there was one, is kept aside. The mark of where the step had got to also "
            "came back with the copy, or was removed if the copy didn't have its own, so on the next run the step "
            "redoes the new rows from its sources.",
        ),
        (
            "Non si è perso niente. Se lo step si ferma di nuovo allo stesso punto va corretto, lo guardo io.",
            "Nothing was lost. If the step stops again at the same point it needs fixing, I'll look at it.",
        ),
    ),
    "events-db-rimesso-prima-del-backfill": (
        (
            "Prima dello step che lo aggiorna il registro degli eventi aveva meno righe della sua copia. Sono già rimesse "
            "dalla copia le righe che mancavano, e quelle che il registro aveva in più sono rimaste. La versione di prima è "
            "tenuta da parte se si è potuta tenere, e le sue righe sono comunque tutte nel registro. Anche il segno di dove "
            "era arrivato lo step è tornato con la copia, o è tolto se la copia non aveva il suo, così lo step rifà dalle "
            "sue fonti le righe che mancano.",
            "Before the step that updates it, the event log had fewer rows than its copy. The rows that were missing "
            "are already back from the copy, and the ones the log had in addition stayed. The earlier version is kept "
            "aside if it could be kept, and its rows are all in the log anyway. The mark of where the step had got to "
            "also came back with the copy, or was removed if the copy didn't have its own, so the step redoes the "
            "missing rows from its sources.",
        ),
        ("Guardo io da dove viene il calo.", "I'll look at where the drop comes from."),
    ),
    "events-db-copia-intera-prima-del-backfill": (
        (
            "Prima dello step che lo aggiorna il registro degli eventi aveva meno righe della sua copia, e le righe che "
            "mancavano non si sono potute rimettere una per una. È rimessa la copia intera. Le righe che il registro aveva "
            "in più della copia stanno nella versione con meno righe, tenuta da parte, oppure non ci sono più se quella "
            "versione non si è potuta tenere, e i dettagli dicono quale dei due. Anche il segno di dove era arrivato lo "
            "step è tornato con la copia, o è tolto se la copia non aveva il suo.",
            "Before the step that updates it, the event log had fewer rows than its copy, and the missing rows "
            "couldn't be put back one by one. The whole copy is back. The rows the log had in addition to the copy "
            "are in the version with fewer rows, kept aside, or they are gone if that version couldn't be kept, and "
            "the details say which. The mark of where the step had got to also came back with the copy, or was "
            "removed if the copy didn't have its own.",
        ),
        (
            "Rimetto io nel registro le righe in più dalla versione tenuta da parte, se c'è.",
            "I'll put the extra rows back into the log from the version kept aside, if there is one.",
        ),
    ),
    "events-db-sotto-la-copia": (
        (
            "Il registro degli eventi aveva meno righe della sua copia, prima o dopo lo step che lo aggiorna, e non si sono "
            "potute rimettere né le righe che mancavano né la copia intera. I dettagli dicono perché, per esempio un altro "
            "programma che teneva il registro occupato, e allora la copia non si mette sopra per non togliere quello che "
            "scriveva. Per questo giro il registro ha meno righe della sua copia o di prima dello step. La copia resta "
            "com'era, e al giro dopo si "
            "riprova a rimetterla. Il segno di dove era arrivato lo step è tolto, così lo step rilegge tutte le fonti, e se "
            "non si è potuto togliere i dettagli lo dicono.",
            "The event log had fewer rows than its copy, before or after the step that updates it, and neither the "
            "missing rows nor the whole copy could be put back. The details say why, for example another program that "
            "was keeping the log busy, and then the copy doesn't go on top so as not to remove what it was writing. "
            "For this run the log has fewer rows than its copy or than before the step. The copy stays as it was, and "
            "on the next run it tries again to put it back. The mark of where the step had got to was removed, so the "
            "step reads all the sources again, and if it couldn't be removed the details say so.",
        ),
        ("Guardo io perché la copia non si rimette.", "I'll look at why the copy doesn't go back."),
    ),
    "events-db-copia-piu-vecchia": (
        (
            "Il registro degli eventi aveva perso righe dopo lo step che lo aggiorna, e la sua copia era più vecchia del "
            "registro, perché prima dello step non si era potuta riscrivere. Dalla copia sono tornate solo le righe che "
            "mancavano e le altre sono rimaste, così la copia non ha tolto le righe più nuove. Se la fusione non è "
            "riuscita, o il registro non si leggeva, è tornata la copia intera, e le righe più nuove stanno nella versione "
            "tenuta da parte. Le righe che "
            "la copia non ha e che lo step ha perso non tornano da lei, e i dettagli dicono se ne mancano. Anche il segno di "
            "dove era arrivato lo step è tornato con la copia, o è tolto se la copia non aveva il suo.",
            "The event log had lost rows after the step that updates it, and its copy was older than the log, because "
            "before the step it couldn't be rewritten. Only the missing rows came back from the copy and the others "
            "stayed, so the copy didn't remove the newest rows. If the merge didn't work, or the log couldn't be read, "
            "the whole copy came back, and the newest rows are in the version kept aside. Rows the copy doesn't have and "
            "that the step lost don't "
            "come back from it, and the details say if any are missing. The mark of where the step had got to also "
            "came back with the copy, or was removed if the copy didn't have its own.",
        ),
        (
            "Guardo io se mancano righe e le rimetto dalle versioni tenute da parte.",
            "I'll check whether rows are missing and put them back from the versions kept aside.",
        ),
    ),
    "events-db-copie-accanto": (
        (
            "Accanto al registro degli eventi ci sono più di due copie, tenute quando il deposito del run non riusciva. "
            "Ognuna pesa quasi quanto il registro, e nessuna si cancella da sola. Il conto e il peso sono nei dettagli.",
            "Next to the event log there are more than two copies, kept when the run's storage didn't work. Each one "
            "weighs almost as much as the log, and none is deleted on its own. The count and the size are in the "
            "details.",
        ),
        (
            "Se vuoi le guardo io e ti dico quali si possono togliere. Si tolgono solo col tuo sì.",
            "If you want I'll look at them and tell you which can be removed. They're removed only with your yes.",
        ),
    ),
    "events-db-versione-non-tenuta": (
        (
            "Il registro degli eventi aveva perso righe rispetto alla sua copia. È già rimessa la copia, con tutte le righe "
            "che c'erano. La versione con meno righe non si è potuta tenere. Le righe nuove che lo step ci aveva aggiunto "
            "le rifà al giro dopo dalle sue fonti, perché anche il segno di dove era arrivato è tornato con la copia o è "
            "tolto.",
            "The event log had lost rows compared with its copy. The copy is already back, with all the rows that "
            "were there. The version with fewer rows couldn't be kept. The step redoes the new rows it had added on "
            "the next run, from its sources, because the mark of where it had got to also came back with the copy or "
            "was removed.",
        ),
        (
            "Guardo io perché la versione non si è potuta tenere.",
            "I'll look at why the version couldn't be kept.",
        ),
    ),
    "events-db-segno-avanti": (
        (
            "Il registro degli eventi aveva perso righe e sono già tornate dalla sua copia, ma il segno di dove era "
            "arrivato lo step non è tornato indietro con lei. Le righe nuove che lo step aveva aggiunto rientrano solo quando cambia "
            "la fonte da cui vengono.",
            "The event log had lost rows and they are already back from its copy, but the mark of where the step had "
            "got to didn't go back with it. The new rows the step had added come back in only when the source they come from "
            "changes.",
        ),
        (
            "Rimetto io il segno com'era con la copia, così al giro dopo lo step le rifà.",
            "I'll put the mark back as it was with the copy, so on the next run the step redoes them.",
        ),
    ),
    "segni-non-rimessi": (
        (
            "Uno step aveva perso una parte di quello che c'era prima ed è stato rimesso com'era, ma il suo segno di "
            "lettura no, perché la versione del segno non si è potuta mettere da parte. Il segno resta avanti, e il giro "
            "dopo crederebbe già letto quello che lo step non ha fatto entrare.",
            "A step had lost part of what was there before and was put back as it was, but its reading mark wasn't, "
            "because the mark's version couldn't be set aside. The mark stays ahead, and the next run would take as "
            "already read what the step didn't let in.",
        ),
        (
            "Rimetto io il segno dalla copia del run, poi lo step si rifà.",
            "I'll put the mark back from the run's copy, then the step is redone.",
        ),
    ),
    "events-db-non-rimesso": (
        (
            "Il registro degli eventi aveva perso righe e la copia di prima non si è potuta rimettere.",
            "The event log had lost rows and the earlier copy couldn't be put back.",
        ),

        (
            "La rilettura rifà lo step da sola, ma finché non torna la copia buona chi usa il registro resta fermo. La "
            "rimetto io dalla copia buona, poi si rilegge.",
            "The reread redoes the step on its own, but until the good copy is back the steps that use the log stay "
            "stopped. I'll put it back from the good copy, then it gets reread.",
        ),
    ),
    "guardia-rimette": (
        (
            "Uno step avrebbe perso una parte di quello che c'era prima, e il file è rimasto com'era o è stato rimesso "
            "com'era prima dello step. Quando è stato rimesso, la versione che lo step aveva lasciato, se non l'aveva tolto, "
            "è messa da parte. Se in quei minuti avevi corretto tu quel file, la tua modifica sta in quella versione.",
            "A step would have lost part of what was there before, and the file stayed as it was or was put back as "
            "it was before the step. When it was put back, the version the step had left, unless it had removed it, "
            "is set aside. If you had corrected that file by hand during those minutes, your change is in that "
            "version.",
        ),
        (
            "Lo step si rifà al giro dopo. Se avevi corretto quel file mentre il run girava, guarda la versione messa da "
            "parte, il comando per aprirla è nei dettagli.",
            "The step is redone on the next run. If you had corrected that file while the run was going, look at the "
            "version set aside, the command to open it is in the details.",
        ),
    ),
    "versioni-messe-da-parte": (
        (
            "Un file è sceso mentre girava uno step che non lo rimette da solo, perché non è suo o perché lo correggi tu. "
            "Può essere una modifica fatta a mano o da un'altra sessione. Non l'ho toccato, la versione di prima è messa "
            "da parte e non si è perso niente.",
            "A file shrank while a step was running that doesn't put it back on its own, because it isn't its file or "
            "because you correct it. It can be a change made by hand or by another session. I didn't touch it, the "
            "earlier version is set aside and nothing was lost.",
        ),
        (
            "Le confronto io e tengo quella giusta. Se la scelta è tua te lo chiedo.",
            "I'll compare them and keep the right one. If the choice is yours I'll ask you.",
        ),
    ),
    "versioni-non-messe-da-parte": (
        (
            "Un file è sceso mentre girava uno step, e la guardia non è riuscita a metterne da parte una versione. Il file "
            "è rimasto com'era dopo lo step, oppure non c'è più se lo step l'ha tolto.",
            "A file shrank while a step was running, and the guard couldn't set one of its versions aside. The file "
            "stayed as it was after the step, or it's gone if the step removed it.",
        ),
        (
            "Cerco io la versione di prima nelle copie del run e nel backup, e la rimetto se serve.",
            "I'll look for the earlier version in the run's copies and in the backup, and put it back if needed.",
        ),
    ),
    "modelli-fermi-dopo-una-perdita-rimessa": (
        (
            "Gli stadi coi modelli aspettano il giro dopo, perché uno stadio prima è stato rimesso. Partono solo quando "
            "tutto quello che sta prima ha chiuso.",
            "The model steps wait for the next run, because an earlier step was put back. They start only when "
            "everything before them has closed.",
        ),
        (
            "Partono al giro dopo se lo stadio rimesso chiude. Se la perdita si ripete lo dice il suo avviso.",
            "They start on the next run if the step that was put back closes. If the loss repeats its own warning "
            "says so.",
        ),
    ),
    "perdita-ripetuta": (
        (
            "Uno step perde una parte di quello che c'era prima a ogni giro. Ogni volta si rimette com'era, ma lo step "
            "non va avanti.",
            "A step loses part of what was there before on every run. Each time it's put back as it was, but the "
            "step doesn't move forward.",
        ),
        (
            "Riprovare non serve, perderebbe di nuovo. Va corretto lo step, lo faccio io.",
            "Retrying won't help, it would lose it again. The step needs fixing, I'll do it.",
        ),
    ),
    "guardia-spenta": (
        (
            "La protezione che rimette com'erano i file scesi non ha funzionato in questo run, e quegli step non erano "
            "guardati.",
            "The protection that puts shrunk files back as they were didn't work in this run, and those steps weren't "
            "guarded.",
        ),
        (
            "Va rimessa in funzione. La guardo io e controllo che non si sia perso niente.",
            "It needs to work again. I'll look at it and check that nothing was lost.",
        ),
    ),
    "perdite-da-rimettere-a-mano": (
        (
            "Dopo uno step mancano delle schede del cervello o delle righe che c'erano prima. Non si rimettono da sole, "
            "per scelta.",
            "After a step some brain cards or rows that were there before are missing. They don't go back on their "
            "own, by choice.",
        ),
        (
            "Le rimetto io dalla copia del cervello, una per una, oppure ti dico chi le ha tolte e perché.",
            "I'll put them back from the brain copy, one by one, or tell you who removed them and why.",
        ),
    ),
    "posta-file-illeggibile": (
        (
            "Una casella si è fermata perché il file con la posta già scaricata non si legge. Le altre caselle sono "
            "andate avanti.",
            "A mailbox stopped because the file with the mail already downloaded can't be read. The other mailboxes "
            "went on.",
        ),


        (
            "Il giro la rilancia da solo fino a tre volte, e ogni volta si ferma sullo stesso file. Va riparato quel file, "
            "lo faccio io, poi il giro dopo riprende la casella da dove era.",
            "The run relaunches it on its own up to three times, and each time it stops on the same file. That file "
            "needs repairing, I'll do it, then the next run picks the mailbox up where it was.",
        ),
    ),
    "drive-elenco-illeggibile": (
        (
            "Drive si è fermato perché l'elenco dei file già scaricati non si legge.",
            "Drive stopped because the list of files already downloaded can't be read.",
        ),
        (
            "Il giro lo rilancia da solo fino a tre volte, e ogni volta si ferma sullo stesso elenco. Va riparato "
            "l'elenco, lo faccio io, poi il giro dopo riprende Drive senza riscaricare tutto.",
            "The run relaunches it on its own up to three times, and each time it stops on the same list. The list "
            "needs repairing, I'll do it, then the next run picks Drive up without downloading everything again.",
        ),
    ),
    "whoop-file-illeggibile": (
        (
            "Una parte dei dati di Whoop si è fermata perché il file con la sua storia non si legge.",
            "Part of the Whoop data stopped because the file with its history can't be read.",
        ),
        (
            "Il giro lo rilancia da solo fino a tre volte, e ogni volta si ferma sullo stesso file. Va riparato quel file, "
            "lo faccio io, poi il giro dopo riprende.",
            "The run relaunches it on its own up to three times, and each time it stops on the same file. That file "
            "needs repairing, I'll do it, then the next run picks it up.",
        ),
    ),
    "posta-caselle-ferme": (
        (
            "Una o più caselle si sono fermate perché il file con la posta già scaricata non si legge. Le altre caselle "
            "sono andate avanti.",
            "One or more mailboxes stopped because the file with the mail already downloaded can't be read. The "
            "other mailboxes went on.",
        ),
        (
            "Riprovare non serve, si fermerebbero uguale. Va riparato il file di quelle caselle, lo faccio io, poi il giro "
            "dopo le riprende da dove erano.",
            "Retrying won't help, they would stop the same way. Those mailboxes' file needs repairing, I'll do it, "
            "then the next run picks them up where they were.",
        ),
    ),
    "slack-canali-file-illeggibile": (
        (
            "Alcuni canali di Slack si sono fermati perché il loro file non si legge. Gli altri canali sono stati "
            "scaricati.",
            "Some Slack channels stopped because their file can't be read. The other channels were downloaded.",
        ),
        (
            "Riprovare non serve, si fermerebbero uguale. Va riparato il file di quei canali, lo faccio io, poi "
            "riprendono dal loro ultimo messaggio.",
            "Retrying won't help, they would stop the same way. Those channels' file needs repairing, I'll do it, then "
            "they pick up from their last message.",
        ),
    ),
    "schede-non-controllate": (
        (
            "Dopo la rilettura le schede del cervello non si sono potute controllare, il controllo si è rotto.",
            "After the reread the brain cards couldn't be checked, the check broke.",
        ),
        (
            "Va rimesso in funzione. Lo guardo io e controllo che non manchi nessuna scheda.",
            "It needs to work again. I'll look at it and check that no card is missing.",
        ),
    ),
    "scarico-fonte-ferma": (
        (
            "Una parte di questa fonte si è fermata perché il suo file non si legge. Il resto è stato scaricato.",
            "Part of this source stopped because its file can't be read. The rest was downloaded.",
        ),
        (
            "Riprovare non serve, si fermerebbe uguale. Va riparato quel file, lo faccio io, poi il giro dopo riprende da "
            "dove era.",
            "Retrying won't help, it would stop the same way. That file needs repairing, I'll do it, then the next run "
            "picks up where it was.",
        ),
    ),
    "scarico-perdita": (
        (
            "Durante lo scarico il dato di una fonte ha perso una parte di quello che c'era prima.",
            "During the download a source's data lost part of what was there before.",
        ),
        (
            "Allo scarico niente si rimette da solo. Lo guardo io e, se serve, rimetto la copia di prima.",
            "Nothing goes back on its own during the download. I'll look at it and, if needed, put back the earlier "
            "copy.",
        ),
    ),
    "scarico-fuori-regola": (
        (
            "Una fonte ha chiesto di nuovo cose che aveva già.",
            "A source asked again for things it already had.",
        ),
        (
            "Non si perde niente, è solo lavoro in più. Lo guardo io.",
            "Nothing is lost, it's only extra work. I'll look at it.",
        ),
    ),
    "schede-sparite-dopo-il-run": (
        (
            "Dopo la rilettura mancano delle schede del cervello che c'erano nella copia di questo run.",
            "After the reread some brain cards are missing that were in this run's copy.",
        ),
        (
            "Non si rimettono da sole, per scelta. Le rimetto io dalla copia del run, una per una, oppure ti dico chi le "
            "ha tolte e perché.",
            "They don't go back on their own, by choice. I'll put them back from the run's copy, one by one, or tell "
            "you who removed them and why.",
        ),
    ),
    "sconosciuto": (
        (
            "Il passo si è fermato e non riconosco il motivo.",
            "The step stopped and I don't recognize the reason.",
        ),
        (
            f"Riprova una volta. Se si ferma di nuovo, dal dettaglio apri l'agente{_SU_TERMINALE}.",
            f"Retry once. If it stops again, open the agent{_IN_TERMINALE} from the detail.",
        ),
    ),
}

_CR = scegli(_CAUSE_E_RIMEDI)



_CR_EN = {k: v for k, v in scegli(_CAUSE_E_RIMEDI, "en").items() if k != "sconosciuto"}


_NOTA_ATTIO_CHIAVE = "tools/attio/at-l0-download.py:90-116 (Portachiavi sbk-attio/<workspace>)."



_FIRMA_ESCLUSI_FUORI = r"channels excluded outside the clients' workspace"



CATALOGO: tuple[Voce, ...] = (

    Voce(
        "plaud-accesso-scaduto",
        ("plaud",),
        (
            rf"serve login desktop {T.it.di}",
            r"refresh UT fallito",
            r"exchange WT fallito",
            r"nessun URT disponibile",
            r"contesto incompleto: manca",
        ),
        *_CR["plaud-accesso-scaduto"],
        azione="apri_plaud",
        chi="tu",
        peso=90,
        nota="Message from tools/plaud/pl_auth_refresh.py:287-298. Token status without values: "
        "uv run python tools/plaud/pl_auth_refresh.py --status",
    ),
    Voce(
        "plaud-app-non-leggibile",
        ("plaud",),
        (
            r"authToken decryption fail",
            r"Ciphertext does not appear to be encrypted",
            r"encryption\.json non trovato",
            r"Plaud Safe Storage",
            r"Electron wrapper fail",
            r"store decifrato vuoto",
            r"store assente",
        ),
        *_CR["plaud-app-non-leggibile"],
        azione="apri_plaud",
        chi="tu",
        peso=85,
        nota="tools/plaud/pl-l0-download.py:86-151 (via Electron) e pl_auth_refresh.py:86-131.",
    ),
    Voce(
        "plaud-lista-rifiutata",
        ("plaud",),
        (r"lista file Plaud rifiutata dal server",),
        *_CR["plaud-lista-rifiutata"],
        azione="riprova",
        peso=80,
        ritenta=True,
    ),
    Voce(
        "plaud-lista-vuota",
        ("plaud",),
        (r"^\s*0 file trovati\s*$",),
        *_CR["plaud-lista-vuota"],
        azione="riprova",
        peso=75,
        ritenta=True,
        anche_con_rc_0=True,
    ),
    Voce(
        "plaud-modo-vecchio",
        ("plaud",),

        (r"Nessun tab Plaud aperto", r"MODE: AppleScript", r"\['osascript'"),
        *_CR["plaud-modo-vecchio"],
        azione="copia_per_claude",
        chi="claude",
        peso=80,
        nota="Without --direct the script runs JavaScript in Plaud's Chrome tab (pl-l0-download.py:287-294, "
        "header at line 490). "
        "The run's PIANO passes --direct (xs-l0-refresh.py:104).",
    ),
    Voce(
        "tactiq-accesso",
        ("tactiq",),
        (
            r"token Firebase assente o scaduto",
            r"Impossibile ottenere il token Firebase",
            r"Impossibile estrarre refresh token",
            r"Firebase refresh failed",
            r"ERRORE token",
        ),
        *_CR["tactiq-accesso"],
        azione="apri_tactiq",
        chi="tu",
        peso=90,
        nota="tools/tactiq/tq-l0-download.py:218-276 and 552-556 (exit 2, permanent error).",
    ),
    Voce(
        "tactiq-modo-vecchio",
        ("tactiq",),
        (r"Nessun tab Tactiq", r"AppleScript error"),
        *_CR["tactiq-modo-vecchio"],
        azione="copia_per_claude",
        chi="claude",
        peso=80,
        nota="tools/tactiq/tq-l0-download.py:83-87. The PIANO passes --direct (xs-l0-refresh.py:105).",
    ),
    Voce(
        "docusign-chiavi-mancanti",
        ("docusign",),
        (r"manca `(integration-key|user-id)`",),
        *_CR["docusign-chiavi-mancanti"],
        azione="copia_per_claude",
        chi="claude",
        peso=90,
    ),
    Voce(
        "docusign-consenso",
        ("docusign",),
        (r"consenso non ancora dato", r"consent_required"),
        *_CR["docusign-consenso"],
        azione="consenso_docusign",
        chi="tu",
        peso=90,
        nota="tools/docusign/ds-l0-api.py:179-184.",
    ),
    Voce(
        "docusign-accesso-rifiutato",
        ("docusign",),
        (
            r"token rifiutato \(HTTP",
            r"chiave privata RSA non trovata",
            r"account-id non tra quelli dell'utente",
            r"userinfo senza account",
        ),
        *_CR["docusign-accesso-rifiutato"],
        azione="copia_per_claude",
        chi="claude",
        peso=85,
        nota="tools/docusign/ds-l0-api.py:117-121, 185, 203-211.",
    ),
    Voce(
        "google-accesso-scaduto",
        (
            "email",
            "calendar",
            "gdrive",
        ),
        (
            r"invalid_grant",
            r"Token has been expired or revoked",
            r"No refresh_token found for",
            r"No calendar token for",
            r"RefreshError",
        ),
        *_CR["google-accesso-scaduto"],
        azione="copia_per_claude",
        chi="tu",
        peso=84,
        nota=_NOTA_ACCESSO_SCADUTO,
    ),
    Voce(
        "slack-accesso",
        ("slack",),
        (
            r"auth\.test failed",
            r"No Slack (user )?token",
            r"invalid_auth",
            r"token_revoked",
            r"not_authed",
            r"account_inactive",
        ),
        *_CR["slack-accesso"],
        azione="copia_per_claude",
        chi="tu",
        peso=85,
        nota="tools/slack/sl-l0-download.py:1091-1107, sl-l0-download-dm.py:701-721, sl-l0-channel-index.py:559.",
    ),
    Voce(
        "attio-chiave",
        ("attio",),
        (r"ATTIO_API_KEY not found", r"Chiave Attio per .* assente"),
        *_CR["attio-chiave"],
        azione="copia_per_claude",
        chi="tu",
        peso=85,
        nota=_NOTA_ATTIO_CHIAVE,
    ),
    Voce(
        "clickup-chiave",
        ("clickup",),
        (
            r"CLICKUP_API_KEY env var not set",
            r"No spaces found\. Check API key",
            r"Auth error \d+ for",
        ),
        *_CR["clickup-chiave"],
        azione="copia_per_claude",
        chi="tu",
        peso=85,
        nota="tools/clickup/cu-l0-backup.py:94, 266-268, 904-905.",
    ),
    Voce(
        "personio-accesso",
        ("personio",),
        (
            r"No Personio credentials found",
            r"Authentication failed",
            r"Authentication error \(401\)",
        ),
        *_CR["personio-accesso"],
        azione="copia_per_claude",
        chi="tu",
        peso=85,
        nota="tools/personio/pe-l0-download.py:139-143, 164-165, 213-214.",
    ),
    Voce(
        "whoop-accesso",
        ("whoop",),
        (r"No WHOOP access token", r"Run wp-l0-auth\.py first"),
        *_CR["whoop-accesso"],
        azione="copia_per_claude",
        chi="tu",
        peso=85,
        nota="tools/whoop/wp-l0-download.py:67-72. An expired token renews itself (lines 147-150).",
    ),
    Voce(
        "notion-chiave",
        ("notion",),
        (r"NOTION_TOKEN env var not set",),
        *_CR["notion-chiave"],
        azione="copia_per_claude",
        chi="claude",
        peso=85,
        nota="tools/notion/no-l0-download.py:35-37.",
    ),
    Voce(
        "github-accesso",
        ("github",),
        (r"L'accesso passa da `gh`", r"gh auth"),
        *_CR["github-accesso"],
        azione="copia_per_claude",
        chi="tu",
        peso=85,
        nota="tools/github/gh-l0-inventory.py:66-72, 207-210. Verifica: gh auth status.",
    ),
    Voce(
        "portachiavi-in-attesa",
        ("*",),
        (
            r"Keychain in attesa di autorizzazione",
            r"User interaction is not allowed",
            r"errSecInteractionNotAllowed",
        ),
        *_CR["portachiavi-in-attesa"],
        azione="riprova",
        chi="tu",
        peso=78,
    ),
    Voce(
        "credito-finito",
        (
            "rilettura",
            "l3_extract",
            "l3_extract_rel",
            "l3_deep_extract",

            "plaud_letture",
            "l3_temi_riunioni",
            "rq_03_types",
        ),
        (r"credit balance is too low", r"Quota exhausted"),
        *_CR["credito-finito"],
        azione="copia_per_claude",
        chi="tu",
        peso=90,
    ),


    Voce(
        "porta-consumo-chiusa",
        ("rilettura",),
        (r"PORTA A CONSUMO CHIUSA",),
        *_CR["porta-consumo-chiusa"],
        azione="copia_per_claude",
        chi="claude",
        peso=92,
        nota="The line comes from the gate of the metered calls, which this release does not ship yet: in SBK it "
        "does not appear.",
    ),

    Voce(
        "rilettura-chiave-modello",
        ("rilettura",),

        (r"ANTHROPIC_API_KEY assente", r"nessuna chiave del modello"),
        *_CR["rilettura-chiave-modello"],
        azione=None,
        chi="tu",
        peso=90,
        nota="tools/cross-source/xs-pipeline-run.py:2305-2310 e 3573-3576.",
    ),


    Voce(
        "rilettura-coda-illeggibile",
        ("rilettura",),
        (r"la coda dei falliti non e' leggibile", r"ESITO NON VERIFICABILE"),
        *_CR["rilettura-coda-illeggibile"],
        azione="copia_per_claude",
        chi="claude",
        peso=90,
        nota="tools/cross-source/xs-pipeline-run.py:2557-2562 e 3577-3583. Coda in system/failure-queue.json.",
    ),
    Voce(
        "rilettura-senza-consenso",
        ("rilettura",),
        (r"non posso chiedere il consenso", r"Spesa NON autorizzata"),
        *_CR["rilettura-senza-consenso"],
        azione=None,
        chi="tu",
        gravita="avviso",
        peso=20,
        nota="tools/cross-source/xs-pipeline-run.py:3585-3610.",
    ),
    Voce(
        "rilettura-gia-in-corso",
        ("rilettura",),
        (r"Non partita: lock attivo", r"Non partita: gira gia'", r"Collaudo non partito"),
        *_CR["rilettura-gia-in-corso"],
        azione="pulisci_lock",
        chi="app",
        peso=75,
        ritenta=True,
    ),
    Voce(
        "stadio-senza-il-suo-file",
        ("rilettura",),
        (
            r"ha chiuso senza scrivere .*: non conta come chiuso",
            r"step chiusi senza scrivere il loro file",
        ),
        *_CR["stadio-senza-il-suo-file"],
        azione="copia_per_claude",
        chi="claude",
        peso=74,
    ),
    Voce(
        "memoria-guardiano",
        ("rilettura",),
        (
            r"TERMINATO dal guardiano memoria",
            r"UCCISO dal guardiano memoria",
            r"oltre il budget \(",
            r"Guardiano memoria: (budget|pressione)",
            r"macchina critica \(segments",
        ),
        *_CR["memoria-guardiano"],
        azione="rileggi",
        chi="tu",
        peso=70,
        ritenta=True,
        nota="Guardian in tools/cross-source/xs-pipeline-run.py:1418-1570; attempts per class at line 1579 "
        "(budget 3, pressure 4). What is heavy right now: uv run python tools/util/sb-pipeline-ctl.py status",
    ),
    Voce(
        "parquet-relazioni-rovinato",
        ("rilettura",),
        (
            r"precondizione «parquet_relazioni_sano» FALSA",
            r"relationship-facts\.parquet MONCO",
            r"GATE 0b",
        ),
        *_CR["parquet-relazioni-rovinato"],
        azione="copia_per_claude",
        chi="claude",
        peso=86,
        nota="Precondizione in tools/cross-source/xs-pipeline-run.py:2328-2332.",
    ),
    Voce(
        "copia-del-cervello-prima-di-rileggere",
        ("rilettura",),
        (r"precondizione «tar_dello_store» FALSA", r"copia del cervello non riuscita"),
        *_CR["copia-del-cervello-prima-di-rileggere"],
        azione="copia_per_claude",
        chi="claude",
        peso=88,
    ),
    Voce(
        "fonte-non-indicizzata",
        ("rilettura",),
        (r"indice di ricerca: \S+ non indicizzata",),
        *_CR["fonte-non-indicizzata"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=58,
        ritenta=True,
    ),
    Voce(
        "conio-rosso",
        ("rilettura",),
        (r"GATE DEL CONIO ROSSO",),
        *_CR["conio-rosso"],
        azione="copia_per_claude",
        chi="tu",
        peso=86,
    ),
    Voce(
        "conii-al-deposito",
        ("rilettura",),
        (r"conii fermati al deposito in questo giro",),
        *_CR["conii-al-deposito"],
        azione="copia_per_claude",
        chi="tu",
        gravita="avviso",
        peso=14,
    ),
    Voce(
        "database-file-vuoto",
        ("rilettura",),
        (r"Need at least one non-root column", r"Failed to read Parquet file"),
        *_CR["database-file-vuoto"],
        azione="copia_per_claude",
        chi="claude",
        peso=82,
    ),
    Voce(
        "schema-dati-cambiato",
        ("rilettura",),
        (
            r"No match for FieldRef",
            r"ArrowInvalid",
            r"ArrowTypeError",
            r"missing \d+ required positional argument",
            r"unhashable type",
            r"The truth value of an array",
        ),
        *_CR["schema-dati-cambiato"],
        azione="copia_per_claude",
        chi="claude",
        peso=76,
    ),
    Voce(
        "orchestratore-rotto",
        ("rilettura",),

        (r'^\s*File ".*xs-pipeline-run\.py", line \d+, in ', r"^KeyError: 'L[0-9] "),
        *_CR["orchestratore-rotto"],
        azione="copia_per_claude",
        chi="claude",
        peso=88,
    ),
    Voce(
        "stadio-tetto-di-tempo",
        ("rilettura",),
        (r"TIMEOUT dopo", r"Timeout after \d+s"),
        *_CR["stadio-tetto-di-tempo"],
        azione="rileggi",
        chi="app",
        peso=60,
        ritenta=True,
        nota=(
            "Each stage's cap is computed by `tetto_di` in xs-pipeline-run.py (single rule in tools/tetti.py), the cap "
            'of an L1 script by `tetto_l1`, the written number by `_timeout_step`. The visible sentence is K1_TETTI["scattato"] '
            "in sb_parole, filled in by `_causa_del_tetto` with the lines “Timeout di questo step” and “TIMEOUT after”."
        ),
    ),
    Voce(
        "fermata-di-linea",
        ("rilettura",),
        (r"NON parte: linea ferma", r"FERMATA DI LINEA"),

        *_CR["fermata-di-linea"],
        azione="rileggi",
        chi="app",
        peso=30,
        nota="tools/cross-source/xs-pipeline-run.py:2836-2864 (_esegui).",
    ),
    Voce(
        "rilettura-incompleta",
        ("rilettura",),
        (r"Pipeline INCOMPLETA .*(saltati:|spariti)",),
        *_CR["rilettura-incompleta"],
        azione="rileggi",
        chi="app",
        peso=25,
        ritenta=True,
    ),
    Voce(
        "lavoro-rimasto-appeso",
        ("rilettura",),

        (r"lock stale \(processo morto", r"NON pulito .*lock stale"),
        *_CR["lavoro-rimasto-appeso"],
        azione="pulisci_lock",
        chi="app",
        gravita="avviso",
        peso=18,
        nota="tools/cross-source/xs-pipeline-run.py:1358-1385 (closing check).",
    ),
    Voce(
        "qualita-peggiorata",
        ("rilettura",),
        (r"ratchet PEGGIORATI", r"base del ratchet NON aggiornata"),



        *_CR["qualita-peggiorata"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=17,
    ),
    Voce(
        "schede-sparite",
        ("rilettura",),
        (r"ENTITA' SPARITE dal cervello",),



        *_CR["schede-sparite"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=18,
    ),
    Voce(
        "cervello-fermo",
        ("rilettura",),
        (r"Il knowledge store non riceve dati da",),
        *_CR["cervello-fermo"],
        azione="rileggi",
        chi="app",
        gravita="avviso",
        peso=16,
    ),
    Voce(
        "fonti-a-mano-indietro",
        ("rilettura",),
        (r"L0 oltre il proprio ritmo",),
        *_CR["fonti-a-mano-indietro"],
        azione="fonti_a_mano",
        chi="tu",
        gravita="avviso",
        peso=12,
    ),
    Voce(
        "recuperato-dopo-memoria",
        ("rilettura",),
        (r"CHIUSO al tentativo \d+", r"recuperati dalla fermata di linea"),
        *_CR["recuperato-dopo-memoria"],
        chi="nessuno",
        gravita="nota",
        peso=5,
    ),
    Voce(
        "fonti-mai-costruite",
        ("rilettura",),
        (r"sorgenti dichiarate e mai costruite",),
        *_CR["fonti-mai-costruite"],
        chi="nessuno",
        gravita="nota",
        peso=3,
    ),





    Voce(
        "porta-chiusa",
        ("rilettura",),
        (r"PORTA CHIUSA",),
        *_CR["porta-chiusa"],
        azione="copia_per_claude",
        chi="claude",
        peso=89,
        nota="The write gate (MARCA_PORTA_CHIUSA in tools/sbk_config.py, safe_write_parquet with non_scende) "
        "and the “GATE CLOSED” line of run_script in tools/cross-source/xs-pipeline-run.py. The four saves that "
        "merge: save_facts, save_decisions, save_action_items, save_financial_mentions.",
    ),
    Voce(
        "decadimento-illeggibile",
        ("rilettura",),
        (r"Stato del decadimento illeggibile",),
        *_CR["decadimento-illeggibile"],
        azione="copia_per_claude",
        chi="claude",
        peso=88,
    ),
    Voce(
        "events-db-sceso",
        ("rilettura",),


        (
            r"events\.db: righe scese dopo il backfill \([^)]*\): rimessa la copia(?!.*non si è potuta tenere)"
            r"(?!.*è rimasto avanti)",
        ),





        *_CR["events-db-sceso"],
        azione="copia_per_claude",
        chi="claude",
        peso=87,
        nota="tools/cross-source/xs-pipeline-run.py, _ripristina_events_se_piu_piccolo: rows counted per table "
        "before and after rqv4_backfill, copy with the sqlite API. The backfill version is in the run guard's store "
        "(python3 tools/guardia_scritture.py messe-da-parte) or next to the db, "
        "rq/events.db.backfill-<ora>.",
    ),
    Voce(
        "events-db-rimesso-prima-del-backfill",
        ("rilettura",),





        (
            r"events\.db: righe scese prima del backfill rispetto alla sua copia \([^)]*\): "
            r"(?:rimesse dalla copia le righe che mancavano|rimessa la copia, il db non c'era)"
            r"(?!.*è rimasto avanti)",
        ),




        *_CR["events-db-rimesso-prima-del-backfill"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=86,
        nota="tools/cross-source/xs-pipeline-run.py, _copia_bak_events and _fondi_da_bak: from rq/events.db.bak "
        "the missing rows come back, table by table, in one transaction (INSERT OR IGNORE on the key, EXCEPT where there is "
        "none), then .bak is rewritten with the merged db. The earlier version is in the run guard's store (python3 "
        "tools/guardia_scritture.py messe-da-parte) or copied next to the db, rq/events.db.prima-del-backfill-<ora>.",
    ),
    Voce(
        "events-db-copia-intera-prima-del-backfill",
        ("rilettura",),



        (
            r"events\.db: righe scese prima del backfill rispetto alla sua copia \([^)]*\): rimessa la copia intera"
            r"(?!.*è rimasto avanti)",
        ),
        *_CR["events-db-copia-intera-prima-del-backfill"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=87,
        nota="tools/cross-source/xs-pipeline-run.py, _rimetti_prima_del_backfill: the line says why the merge did not "
        "work. The version with fewer rows is in the run guard's store (python3 "
        "tools/guardia_scritture.py messe-da-parte) or next to the db, rq/events.db.prima-del-backfill-<ora>; its extra rows "
        "are put back with ATTACH and INSERT OR IGNORE, as _fondi_da_bak does.",
    ),
    Voce(
        "events-db-sotto-la-copia",
        ("rilettura",),





        (
            r"events\.db: righe scese (?:prima del backfill rispetto alla sua copia|dopo il backfill) \([^)]*\), e non "
            r"si sono potute rimettere né le righe che mancavano né la copia intera",
        ),
        *_CR["events-db-sotto-la-copia"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=90,
    ),
    Voce(
        "events-db-copia-piu-vecchia",
        ("rilettura",),




        (
            r"events\.db: righe scese dopo il backfill \([^)]*\), e la copia è più vecchia del registro"
            r"(?!.*è rimasto avanti)",
        ),
        *_CR["events-db-copia-piu-vecchia"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=88,
    ),
    Voce(
        "events-db-copie-accanto",
        ("rilettura",),


        (r"copie del registro degli eventi tenute accanto: \d+",),
        *_CR["events-db-copie-accanto"],
        chi="tu",
        gravita="avviso",
        peso=20,
        nota="tools/cross-source/xs-pipeline-run.py, _avvisa_copie_accanto: rq/events.db.<backfill|prima-del-backfill>-"
        "<ora> (with the -wal and the -shm) and rq/.backfill-watermarks.json.<backfill|prima-del-backfill|avanti>-<ora>. They are "
        "in the safety copies level of the backup (sb_livelli.COPIA_SICUREZZA).",
    ),
    Voce(
        "events-db-versione-non-tenuta",
        ("rilettura",),




        (

            r"events\.db: righe scese (?:dopo il|prima del) backfill(?!.*è rimasto avanti)[^(]*\([^)]*\): "
            r"rimessa la copia(?! intera).*non si è potuta tenere",
        ),


        *_CR["events-db-versione-non-tenuta"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=88,
        nota="tools/cross-source/xs-pipeline-run.py, _tieni_da_parte_events: neither the guard's store nor the name "
        "next to the db worked (the line says why). The backfill mark (rq/.backfill-watermarks.json) goes back "
        "to the one of its copy next to .bak (rq/events.db.bak.segno.json), or is removed if the copy is missing or doesn't match "
        ".bak (_rimetti_segno, J1): the rows added by the backfill are redone at the next run.",
    ),
    Voce(
        "events-db-segno-avanti",
        ("rilettura",),



        (

            r"events\.db: righe scese (?:dopo il|prima del) backfill.*(?:rimessa la copia|rimesse dalla copia).*"
            r"il segno di dove era arrivato lo step è rimasto avanti",
        ),

        *_CR["events-db-segno-avanti"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=89,
        nota="tools/cross-source/xs-pipeline-run.py, _rimetti_segno: the backfill mark "
        "(rq/.backfill-watermarks.json) was neither rewritten nor moved alongside (the diary line says "
        "why). The right mark is the one in rq/events.db.bak.segno.json, if its rows are those of .bak; if "
        "not, the mark is removed by writing {} and the backfill redoes all the sources.",
    ),
    Voce(
        "events-db-non-rimesso",
        ("rilettura",),

        (
            r"events\.db: righe scese dopo il backfill .* e la copia non si rimette",
            r"righe di events\.db scese .* e la copia non si rimette",
        ),
        *_CR["events-db-non-rimesso"],
        azione="copia_per_claude",
        chi="claude",
        peso=91,
        nota="tools/cross-source/xs-pipeline-run.py, _ripristina_events_se_piu_piccolo: the line says which copy is "
        "the good one.",
    ),
    Voce(
        "guardia-rimette",
        ("rilettura",),


        (
            r"RIPRENDE AL GIRO DOPO \(exit -?\d+\) dopo [\d.]+ s: "

            r".*(rimess[oi] com'er[ao]|rimessa la copia di prima|rimesse dalla copia di prima|PORTA CHIUSA)",
        ),





        *_CR["guardia-rimette"],
        chi="nessuno",
        gravita="avviso",
        peso=19,
        nota="The versions set aside in the last run can be seen with python3 tools/guardia_scritture.py messe-da-parte "
        "--apri (it lists them and opens the folder). The write guard (tools/guardia_scritture.py, Guardia.dopo) "
        "inside _esegui of tools/cross-source/xs-pipeline-run.py: reason perdita_rimessa, the stage does not count among the "
        "facts.",
    ),
    Voce(
        "perdita-ripetuta",
        ("rilettura",),
        (r"a ogni giro: serve una correzione",),
        *_CR["perdita-ripetuta"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=24,
        nota="frase_perdita_ripetuta and perdite_di_fila of tools/cross-source/xs-pipeline-run.py (F1): from the second "
        "run in a row with the same stage and the same file, count in system/perdite-di-fila.json.",
    ),
    Voce(
        "guardia-spenta",
        ("rilettura",),
        (r"guardia spenta",),
        *_CR["guardia-spenta"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=26,
        nota="AVVISO_GUARDIA_SPENTA of tools/cross-source/xs-pipeline-run.py (F1): the guard did not start or "
        "broke on a stage; the warning makes the reread INCOMPLETE.",
    ),
    Voce(
        "perdite-da-rimettere-a-mano",
        ("rilettura",),
        (
            r"perdite da rimettere a mano",
            r"ha lasciato \S+ con .*(spariti|in meno|non c'era una copia da rimettere)",
        ),
        *_CR["perdite-da-rimettere-a-mano"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=21,
        nota="The write guard on the folders (knowledge/, episodes, relationship cards) and on the databases "
        "without a safety net of their own: it lists and does not put back. events.db after the backfill is judged by its own net and is not counted here "
        "(G1). By hand: uv run python tools/util/sb-kb-ripara.py --entita <id> --apply",
    ),
    Voce(
        "versioni-messe-da-parte",
        ("rilettura",),




        (
            r"versioni messe da parte: (?!.*non si è potut[ao] mettere da parte).*è sceso mentre girava",
        ),


        *_CR["versioni-messe-da-parte"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=22,
        nota="The write guard (tools/guardia_scritture.py, Guardia.dopo): the versions are in "
        "<cartella del run>/guardia/messe-da-parte/<ora>-<stadio>/prima and /dopo, the list in messe-da-parte.tsv. To "
        "see them: python3 tools/guardia_scritture.py messe-da-parte --apri.",
    ),
    Voce(
        "versioni-non-messe-da-parte",
        ("rilettura",),



        (r"versioni messe da parte: (?!i segni di ).*non si è potut[ao] mettere da parte",),

        *_CR["versioni-non-messe-da-parte"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=25,
        nota="Guardia.dopo and _due_versioni of tools/guardia_scritture.py: the store in <cartella del run>/guardia/"
        "messe-da-parte was not written (disk full, permissions). The copies taken before the stage are in "
        "<cartella del run>/guardia/<stadio>/.",
    ),
    Voce(
        "segni-non-rimessi",
        ("rilettura",),


        (r"i segni di .+ non sono stati rimessi",),
        *_CR["segni-non-rimessi"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=26,
        nota="Guardia.rimetti_segni of tools/guardia_scritture.py: the copies of the marks taken before the stage are "
        "in <cartella del run>/guardia/<stadio>/.",
    ),
    Voce(
        "modelli-fermi-dopo-una-perdita-rimessa",
        ("rilettura",),


        (r"\(cancello_spesa\) — prima non ha chiuso tutto: [^;,]*saltato \(perdita_rimessa\)",),


        *_CR["modelli-fermi-dopo-una-perdita-rimessa"],
        chi="nessuno",
        gravita="avviso",
        peso=20,
    ),

    Voce(
        "copia-cervello-fallita",
        ("backup-kb",),
        (),
        *_CR["copia-cervello-fallita"],
        azione="copia_per_claude",
        chi="claude",
        rc=(1,),
        peso=70,
    ),

    Voce(
        "calendario-account-non-collegato",
        ("calendar",),
        (
            r"Auth failed for",
            r"identita' non verificabile",
            r"il servizio e' di .*, atteso",
            r"calendarList fallita",
            r"Client secret not found",
        ),
        *_CR["calendario-account-non-collegato"],
        azione="copia_per_claude",
        chi="tu",
        peso=72,
        nota="tools/calendar/ca-l0-download.py:121, 388, 410-413, 504.",
    ),
    Voce(
        "calendario-account-senza-eventi",
        ("calendar",),
        (r"KeyError: 'start_datetime'",),
        *_CR["calendario-account-senza-eventi"],
        azione="copia_per_claude",
        chi="claude",
        peso=74,
    ),
    Voce(
        "email-messaggi-mancanti",
        ("email",),
        (r"errori=[1-9]", r"pull NON completo", r"caselle con errori \(niente marca\)"),
        *_CR["email-messaggi-mancanti"],
        azione="riprova",
        peso=50,
        ritenta=True,
    ),
    Voce(
        "slack-elenco-canali-mancante",
        ("slack-canali",),
        (r"Indice canali assente", r"Indice canali illeggibile"),
        *_CR["slack-elenco-canali-mancante"],
        azione="riprova",
        peso=72,
        ritenta=True,
        nota="tools/slack/sl-l0-download.py:171-179 (uscita 2).",
    ),
    Voce(
        "slack-regola-esclusioni",
        ("slack-index",),
        (_FIRMA_ESCLUSI_FUORI, r"escluso fuori regola"),
        *_CR["slack-regola-esclusioni"],
        azione="copia_per_claude",
        chi="claude",
        peso=80,
        nota="tools/slack/sl-l0-channel-index.py:660-673 (uscita 2).",
    ),
    Voce(
        "slack-senza-conversazioni",
        ("slack-canali",),
        (r"No conversations found",),
        *_CR["slack-senza-conversazioni"],
        azione="copia_per_claude",
        chi="claude",
        peso=70,
        nota="tools/slack/sl-l0-download.py:1169-1173.",
    ),
    Voce(
        "slack-dm-interrotti",
        ("slack-dm",),
        (r"DM con storia interrotta", r"storia interrotta a meta'"),
        *_CR["slack-dm-interrotti"],
        azione="riprova",
        peso=55,
        ritenta=True,
    ),
    Voce(
        "slack-elenco-persone",
        ("slack-canali", "slack-index"),
        (r"users\.list error: internal_error", r"users\.list failed at page"),
        *_CR["slack-elenco-persone"],
        chi="nessuno",
        gravita="avviso",
        peso=15,
        nota="tools/slack/sl-l0-download.py:276, 412-418.",
    ),
    Voce(
        "slack-canali-non-raggiungibili",
        ("slack-canali", "slack-dm"),
        (r"error: (channel_not_found|team_access_not_granted)",),
        *_CR["slack-canali-non-raggiungibili"],
        chi="nessuno",
        gravita="avviso",
        peso=14,
    ),
    Voce(
        "attio-elenco-troncato",
        ("attio",),
        (r"MAX_PAGES", r"tetto di \d+ pagine raggiunto", r"meeting non scansionati"),
        *_CR["attio-elenco-troncato"],
        azione="riprova",
        peso=60,
        ritenta=True,
        nota="tools/attio/at-l0-download.py:213-411, 1006-1033.",
    ),
    Voce(
        "attio-registrazione-cancellata",
        ("attio",),
        (r'"transcript_404": [1-9]',),
        *_CR["attio-registrazione-cancellata"],
        chi="nessuno",
        gravita="nota",
        peso=4,
    ),
    Voce(
        "clickup-membri",
        ("clickup",),
        (r"Failed to download members", r"Not found \(404\): /team/\d+/member"),
        *_CR["clickup-membri"],
        azione="copia_per_claude",
        chi="claude",
        peso=72,
        nota="tools/clickup/cu-l0-backup.py:359.",
    ),
    Voce(
        "clickup-errori",
        ("clickup",),
        (r"^ERRORS \(\d+\)", r"Error processing space"),
        *_CR["clickup-errori"],
        azione="riprova",
        peso=40,
        ritenta=True,
        nota="tools/clickup/cu-l0-backup.py:791-797, 927-936, 967-969.",
    ),
    Voce(
        "personio-report-archiviati",
        ("personio",),
        (r"Report is archived and not up to date",),
        *_CR["personio-report-archiviati"],
        chi="tu",
        gravita="avviso",
        peso=16,
        nota="tools/personio/pe-l0-download.py:1035.",
    ),
    Voce(
        "personio-selezione-fuori-piano",
        ("personio",),
        (r"/v2/recruiting/\S+: HTTP 40[34]",),
        *_CR["personio-selezione-fuori-piano"],
        chi="nessuno",
        gravita="nota",
        peso=3,
    ),
    Voce(
        "whoop-dati-a-meta",
        ("whoop",),
        (r"endpoint falliti", r"whoop \w+: HTTP \d+", r"whoop \w+: richiesta fallita"),
        *_CR["whoop-dati-a-meta"],
        azione="riprova",
        peso=45,
        ritenta=True,
        nota="tools/whoop/wp-l0-download.py:139-154, 262-270.",
    ),
    Voce(
        "notion-commenti",
        ("notion",),
        (r"Forbidden: /comments",),
        *_CR["notion-commenti"],
        chi="nessuno",
        gravita="nota",
        peso=3,
    ),
    Voce(
        "tactiq-risposta-errata",
        ("tactiq",),
        (r"Tactiq GraphQL error", r"GraphQL HTTP \d+"),
        *_CR["tactiq-risposta-errata"],
        azione="riprova",
        peso=55,
        ritenta=True,
        nota="tools/tactiq/tq-l0-download.py:308-316, 389-391, 442-444.",
    ),
    Voce(
        "file-in-errore",
        ("plaud", "tactiq"),
        (r"file in errore . run NON completo", r"meeting in errore . run NON completo"),
        *_CR["file-in-errore"],
        azione="riprova",
        peso=45,
        ritenta=True,
        nota="tools/plaud/pl-l0-download.py:669-671, tools/tactiq/tq-l0-download.py:791-793.",
    ),
    Voce(
        "drive-tetto-di-tempo",
        ("gdrive",),
        (),
        *_CR["drive-tetto-di-tempo"],
        azione="riprendi_drive",
        chi="app",
        rc=(124,),
        peso=66,
        ritenta=True,
    ),
    Voce(
        "drive-cartella-non-letta",
        ("gdrive",),
        (r"Cannot access ", r"Shared Drive non lette"),
        *_CR["drive-cartella-non-letta"],
        azione="riprendi_drive",
        peso=60,
        ritenta=True,
    ),


    Voce(
        "drive-cartelle-da-riprendere-ritmo",
        ("gdrive",),
        (r"Da riprendere per il ritmo di Google: ",),
        *_CR["drive-cartelle-da-riprendere-ritmo"],
        chi="nessuno",
        gravita="avviso",
        peso=20,
        nota="tools/gdrive/gd-l0-download.py, main: a rate 403 still there after the five waits of the retries. "
        "The line “Da riprendere per il ritmo di Google” only says how many there are. The names are in the “Cannot access” lines "
        "written above in the same log, one per shared folder.",
    ),
    Voce(
        "drive-cartelle-da-riprendere-errore",
        ("gdrive",),
        (r"Da riprendere dopo un errore di Google: ",),
        *_CR["drive-cartelle-da-riprendere-errore"],
        chi="app",
        gravita="avviso",
        peso=21,
        nota="tools/gdrive/gd-l0-download.py, main: an error other than the rate (permission, 5xx after the retries). If "
        "it comes back the same for several runs it is a permission. The log line is written by the chain (P1).",
    ),
    Voce(
        "drive-account-non-collegato",
        ("gdrive",),
        (
            r": nessuna credenziale$",
            r"Connection failed for",
            r"il servizio e' di .*, atteso",
            r"Nessun account in emails/accounts\.json",
        ),
        *_CR["drive-account-non-collegato"],
        azione="copia_per_claude",
        chi="claude",
        peso=72,
        nota="tools/gdrive/gd-l0-download.py:741-771.",
    ),
    Voce(
        "drive-file-non-scaricabili",
        ("gdrive",),
        (
            r'reason "(exportSizeLimitExceeded|fileNotDownloadable)"',
            r"Giving up on .* after 3 attempts",
            r"Download failed for ",
            r"Export failed for ",
        ),
        *_CR["drive-file-non-scaricabili"],
        chi="nessuno",
        gravita="nota",
        peso=4,
    ),




    Voce(
        "posta-file-illeggibile",
        (
            "email",
        ),
        (r"messages\.parquet non si legge \(\w+\): la casella si ferma",),
        *_CR["posta-file-illeggibile"],
        azione="copia_per_claude",
        chi="claude",
        peso=88,
    ),
    Voce(
        "posta-caselle-ferme",


        (
            "email",
        ),
        (r"caselle ferme per un file illeggibile: \d+",),
        *_CR["posta-caselle-ferme"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=60,
    ),
    Voce(
        "drive-elenco-illeggibile",
        ("gdrive",),
        (r"Drive si ferma invece di riscaricare tutto",),
        *_CR["drive-elenco-illeggibile"],
        azione="copia_per_claude",
        chi="claude",
        peso=88,
        nota="IndiceIllegibile of tools/gdrive/gd-l0-download.py (_leggi_indice_generale), exit 1.",
    ),
    Voce(
        "whoop-file-illeggibile",
        ("whoop",),

        (
            r"(?:non si legge \(\w+\): l'endpoint si ferma|can't be read \(\w+\): the endpoint stops)",
        ),
        *_CR["whoop-file-illeggibile"],
        azione="copia_per_claude",
        chi="claude",
        peso=88,
        nota="save_raw of tools/whoop/wp-l0-download.py: the endpoint stops, the others go on, exit 1.",
    ),
    Voce(
        "slack-canali-file-illeggibile",
        ("slack-canali",),
        (r"canali fermi per un file illeggibile",),
        *_CR["slack-canali-file-illeggibile"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=60,
        nota="CanaleIllegibile of tools/slack/sl-l0-download.py: the step exits 0 on purpose, so as not to repeat the "
        "30-day window of all the channels. The “⛔ channels stopped” line names the files.",
    ),





    Voce(
        "scarico-fonte-ferma",
        ("diario",),
        (r"^fonte-ferma · ",),
        *_CR["scarico-fonte-ferma"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=62,
        nota="The “fonte-ferma” lines of the diary (righe_fonte_ferma of tools/da_riprendere.py, F2), one per stopped item "
        "of the work count, with the name the source gives it and never a path. Today Slack and the mail write them "
        "(G2). A direct conversation (type “diretta”, U2) and a mailbox (type “casella”, G2) have no "
        "name either here or in the diary: the neutral name and the technical id.",
    ),
    Voce(
        "scarico-perdita",
        ("diario",),
        (r"^perdita · ",),
        *_CR["scarico-perdita"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=40,
        nota="The download guard (_guardia_dopo_il_passo of tools/cross-source/xs-l0-refresh.py, "
        "perdite_scarico of tools/guardia_scritture.py): “perdita” line in the diary. The earlier copy, if the file "
        "goes through the write gate, is in its .backup/.",
    ),
    Voce(
        "scarico-fuori-regola",
        ("diario",),
        (r"^riscarico · FUORI REGOLA",),
        *_CR["scarico-fuori-regola"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=30,
        nota="riga_del_riscarico of tools/da_riprendere.py against the re-download declared in tools/sorgenti.py. The "
        "“senza conto”, “non contato” and “come la sorgente dichiara” lines are not shown.",
    ),
    Voce(
        "schede-sparite-dopo-il-run",
        ("diario",),
        (r"^\d+ schede · ",),
        *_CR["schede-sparite-dopo-il-run"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=22,
        nota="schede_sparite of tools/secondbrain/sb-full.py after the reread: the full list is in "
        "schede-sparite.tsv in the run folder, the command to put one back in the diary line.",
    ),
    Voce(
        "schede-non-controllate",
        ("diario",),
        (r"^non controllate · guardia spenta",),
        *_CR["schede-non-controllate"],
        azione="copia_per_claude",
        chi="claude",
        gravita="avviso",
        peso=23,
        nota="schede_sparite of tools/secondbrain/sb-full.py inside a try (F1): the line “schede-sparite · non "
        "controllate · guardia spenta: <errore>” and the run still reaches the FINE line.",
    ),

    Voce(
        "disco-pieno",
        ("*",),
        (r"No space left on device", r"\[Errno 28\]", r"Insufficient free space"),
        *_CR["disco-pieno"],
        azione="copia_per_claude",
        chi="tu",
        peso=92,
    ),
    Voce(
        "comando-scritto-male",
        ("*",),
        (
            r"^usage: \S+",
            r"error: the following arguments are required",
            r"error: argument --",
            r"error: unrecognized arguments",
            r"can't open file '.*\.py ",
        ),
        *_CR["comando-scritto-male"],
        azione="copia_per_claude",
        chi="claude",
        peso=72,
        visto=(
        ),
    ),
    Voce(
        "memoria-cede",
        ("rilettura",),
        (r"CEDE IL POSTO PER LA MEMORIA", r"Exit 75: cede il posto per la memoria"),
        *_CR["memoria-cede"],
        chi="nessuno",
        gravita="avviso",
        peso=65,
        ritenta=True,
    ),
    Voce(
        "scarico-senza-memoria",
        ("*",),
        (r"nessun posto in memoria adesso",),
        *_CR["scarico-senza-memoria"],
        chi="nessuno",
        rc=(75,),
        peso=66,
        ritenta=True,
        visto=(
        ),
    ),
    Voce(
        "lock-tenuto",
        ("*",),
        (r"Another instance is running", r"LOCK TENUTO", r"Exit 75: lock tenuto"),
        *_CR["lock-tenuto"],
        azione="pulisci_lock",
        chi="app",
        peso=55,
        ritenta=True,
        nota="Uscita 75 = riprova (tools/cross-source/xs-l0-refresh.py:237-238).",
    ),
    Voce(
        "lock-tenuto-codice",
        ("*",),
        (),
        *_CR["lock-tenuto-codice"],
        azione="pulisci_lock",
        chi="app",
        rc=(75,),
        peso=54,
        ritenta=True,
    ),
    Voce(
        "rete-assente",
        ("*",),
        (
            r"NameResolutionError",
            r"nodename nor servname",
            r"Failed to resolve",
            r"Temporary failure in name resolution",
            r"Network is unreachable",
            r"No route to host",
        ),
        *_CR["rete-assente"],
        azione="riprova",
        peso=62,
        ritenta=True,
    ),
    Voce(
        "servizio-errore-suo",
        ("*",),
        (
            r"HttpError 5\d\d",
            r"\bHTTP 5\d\d\b",
            r"Server error 5\d\d",
            r"Service Unavailable",
            r"Bad Gateway",
        ),
        *_CR["servizio-errore-suo"],
        azione="riprova",
        peso=40,
        ritenta=True,
    ),
    Voce(
        "rete-lenta",
        ("*",),
        (
            r"Operation timed out",
            r"handshake operation timed out",
            r"read operation timed out",
            r"Read timed out",
            r"Rate limit non superato",
            r"Too Many Requests",
        ),
        *_CR["rete-lenta"],
        azione="riprova",
        peso=35,
        ritenta=True,
    ),
    Voce(
        "tetto-di-tempo",
        ("*",),
        (),
        *_CR["tetto-di-tempo"],
        azione="riprova",
        rc=(124,),
        peso=30,
        ritenta=True,
        nota="124 is written by the run when the cap runs out (tools/cross-source/xs-l0-refresh.py:173-195).",
    ),
    Voce(
        "fermato",
        ("*",),
        (),
        *_CR["fermato"],
        azione="riprova",
        rc=(-15, -2, -9, 130, 143),
        peso=20,
        ritenta=True,
        nota="An exit from a signal (SIGTERM, SIGINT, SIGKILL) without the memory guardian: a stop by the keeper or "
        "by hand. In the run diary a stopped attempt is written INTERROTTO.",
    ),
    Voce(
        "fermato-dal-log",
        ("*",),
        (r"^INTERROTTO$", r"^KeyboardInterrupt"),
        *_CR["fermato-dal-log"],
        azione="riprova",
        peso=19,
        ritenta=True,
    ),
    Voce(
        "permesso-macos",
        ("*",),
        (r"Operation not permitted", r"PermissionError: \[Errno 1\]"),
        *_CR["permesso-macos"],
        azione="copia_per_claude",
        chi="tu",
        peso=60,
    ),
    Voce(
        "errore-del-codice",
        ("*",),
        (
            r"^Traceback \(most recent call last\)",
            r"^[\w.]*(Error|Exception): ",
            r"Failed: \S+ \([\d.]+s\) . \w+",
        ),
        *_CR["errore-del-codice"],
        azione="copia_per_claude",
        chi="claude",
        peso=10,
    ),
)


PER_ID: dict[str, Voce] = {v.id: v for v in CATALOGO}


SCONOSCIUTO = Voce(
    "sconosciuto",
    ("*",),
    (),
    *_CR["sconosciuto"],
    azione="riprova",
    peso=0,
    ritenta=True,
)




PASSI_GIRO: tuple[str, ...] = (
    "calendar",
    "email",
    "email-allegati",
    "microsoft365",
    "imap-caldav",
    "teams",
    "contacts-google",
    "slack-index",
    "slack-canali",
    "slack-dm",
    "attio",
    "attio-audio",
    "hubspot",
    "pipedrive",
    "clickup",
    "atlassian",
    "linear",
    "personio",
    "whoop",
    "plaud",

    "plaud-note",
    "plaud-riassunti",
    "tactiq",
    "zoom",
    "fireflies",
    "fathom",
    "granola",
    "docusign",
    "docusign-pdf",
    "inv-github",
    "inv-gsc",
    "inv-analytics",

    "memo-trascrivi",
    "gdrive",
)



PASSI_DA_COLLEGARE: tuple[str, ...] = (
)


_SORGENTE_DEL_PASSO: dict[str, str] = {

    "memo-trascrivi": "voicememos",
    # a step whose whole name is a source id with a dash in it (not "<source>-<part>")
    "imap-caldav": "imap-caldav",
}

PASSI_DOPO: tuple[str, ...] = ("backup-kb", "ingest", "tutto")


def sorgente_del_passo(passo: str) -> str:
    ""
    if passo in _SORGENTE_DEL_PASSO:
        return _SORGENTE_DEL_PASSO[passo]
    if passo.startswith("inv-"):
        return passo[4:]
    return passo.split("-")[0]


def famiglia_del_passo(passo: str) -> str:
    ""
    if passo in PASSI_GIRO or passo in PASSI_DA_COLLEGARE or passo.startswith("inv-"):
        return "giro"
    if passo == "backup-kb":
        return "copia"
    return "rilettura"


def _chiavi(passo: str) -> set[str]:
    famiglia = famiglia_del_passo(passo)
    chiavi = {passo, "*"}
    if famiglia == "giro":
        chiavi.add(sorgente_del_passo(passo))
    elif famiglia == "rilettura":
        chiavi.add("rilettura")
    return chiavi




# Start of one attempt in a step log: "── attempt N", or "── tentativo N" in older logs.
_MARCA_TENTATIVO = ("── attempt ", "── tentativo ")


_PULIZIA = (
    (re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]*"), "<jwt>"),
    (re.compile(r"eyJ[A-Za-z0-9_\-\.]{6,}"), "<jwt>"),
    (re.compile(r"(?i)(bearer\s+)[^\s)\"']{6,}"), r"\1<x>"),
    (re.compile(r"xox[abposr]-[A-Za-z0-9\-]+"), "<slack-token>"),
    (re.compile(r"(gh[pousr]_|github_pat_)[A-Za-z0-9_]+"), "<gh-token>"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{10,}"), "<sk-key>"),
    (
        re.compile(
            r"(?i)(token|key|secret|password|cookie|authorization|api[_-]?key)(\s*[=:]\s*)([\"']?)[^\s\"',;}]{8,}"
        ),
        r"\1\2\3<x>",
    ),
    (re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "<email>"),
    (re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"), "<long>"),
)










_RADICI_CASA = r"(?:/(?:Users|private|var|tmp|Volumes|home)/|~/)"
_CARTELLA_DEL_PERCORSO = r"(?:[^\s/,;()]+|[^\s/.,;()]+(?: [^\s/.,;()]+)+)/"
_ULTIMO_DEL_PERCORSO = (
    r"(?:[^\s/,;()]+(?: [^\s/,;()]+){0,8}?\.[A-Za-z0-9]{1,8}(?=$|[\s,;:)'\"\]])|[^\s/,;()]*)"
)
_RE_PERCORSO_CASA = re.compile(
    rf"(?<![\w.~:/]){_RADICI_CASA}(?:{_CARTELLA_DEL_PERCORSO})*{_ULTIMO_DEL_PERCORSO}"
)




_RE_CASELLA_RELATIVA = re.compile(
    r"(?<![\w/.@-])(?:emails/|calendars/)?"
    r"(?!(?:l\d|enriched|processed|knowledge|rq|system)/)[^\s/:,;()]+/"
    r"(?P<file>messages|events|cancellati)\.parquet"
)

_RE_PREFISSO_CASELLA = re.compile(
    r"^(?P<ora>\s*(?:\S+ \S+\s+)?)(?:\[[^\]]+\]|[^\s:\[\]]+:) ⛔ (?=(?:il file di )?una casella)"
)

_RE_ELENCO_CASELLE = re.compile(r"(caselle ferme per un file illeggibile: \d+) \([^)]*\)")

_RE_ELENCO_CANALI = re.compile(
    r"((?:canali fermi per un file illeggibile|channels stopped by an unreadable file): \d+) \((?P<nomi>[^)]*)\)"
)



_NOME_DI_CASELLA = r"[\w.@+-]+(?:/[\w.@+-]+)?"
_RE_ELENCO_NOMI = re.compile(
    r"(?P<testa>(?:caselle|Account) con errori \(niente marca\)|fallite|non fatte per la rete): "
    rf"(?!nessuna\b|\d+\b)(?P<elenco>{_NOME_DI_CASELLA}(?:, {_NOME_DI_CASELLA})*)(?=\s*(?:·|,? *$|\.|;))"
)


_RE_ELENCO_PER_CASELLA = re.compile(
    r"(?P<testa>(?:senza testo \(spam escluso\)|con messaggi mancanti|lotti illeggibili messi da parte|anomale): )"
    r"(?!nessuna\b)(?P<elenco>[^·\n]+)"
)
_RE_NOME_IN_ELENCO = re.compile(rf"(?:^|(?<=, )){_NOME_DI_CASELLA}(?= \d| \()")



_RE_NOME_IN_TESTA = re.compile(
    r"(?<!\S)(?=[^\s:]*[a-z])[\w.@+-]+: "
    r"(?=ERR \w|⛔|calendarList fallita|nessun token|\d+ mail salvate|\d+ ids su server|calendari\.json non "
    r"scritto)"
)


_RE_NOME_FRA_QUADRE = re.compile(
    r"\[(?=[^\]\s/]*[A-Za-z])[^\]\s/]+\](?= (?:righe:|⛔|"
    r"rete assente|\d+ messaggi in errore))"
)

_RE_NOME_DOPO_FOR = re.compile(
    r"(?P<testa>Auth failed for|No refresh_token found for|No calendar token for|Authorizing calendar access for|"
    r"Calendar token stored for|identita' non verificabile per) '?[^\s:']+'?"
)

_RE_NOME_DEL_CALENDARIO = re.compile(r"(?<==== )[\w.@+-]+(?= \(| ===|\s*$)")

_RE_CONVERSAZIONE_DIRETTA = re.compile(r"(?P<testa>\[\d+/\d+\] )[^()\n]+? (?=\(D[A-Z0-9]+\))")


def _al_posto_del_percorso(m: re.Match) -> str:
    p = m.group(0)
    nome = p.rstrip("/").rsplit("/", 1)[-1]

    file_di = F("il file di ", "the file of ") if "." in nome else ""
    if (
        "/emails/" in p
        or nome == "messages.parquet"
    ):
        return F(f"{file_di}una casella", f"{file_di}a mailbox")
    if "/calendars/" in p or nome in ("events.parquet", "cancellati.parquet"):
        return F(f"{file_di}un calendario", f"{file_di}a calendar")
    if nome.startswith(("dm-", "mpdm-")):
        return F("una conversazione diretta", "a direct conversation")
    if " " in nome:

        return F("un file", "a file")

    return nome or F("un file sul Mac", "a file on the Mac")


def _al_posto_della_casella(m: re.Match) -> str:

    if m["file"] in ("events", "cancellati"):
        return F("il file di un calendario", "the file of a calendar")
    return F("il file di una casella", "the file of a mailbox")


def _al_posto_dell_elenco(m: re.Match) -> str:
    n = len(m["elenco"].split(", "))
    return f"{m['testa']}: {n}"





_NOMI_LETTI: dict[tuple, re.Pattern | None] = {}



_NON_CASELLE = frozenset(
    {
        "processed",
        "extracted-attachments",
    }
)





_FORMA_DI_CASELLA = re.compile(r"[@._-]")






_ESTENSIONI_DOPO_IL_NOME = (
    "json",
    "jsonl",
    "ndjson",
    "parquet",
    "bak",
    "db",
    "sqlite",
    "csv",
    "tsv",
    "txt",
    "log",
    "eml",
    "ics",
    "html",
    "xml",
    "pdf",
    "yaml",
    "yml",
    "toml",
    "pkl",
    "pickle",
    "gz",
    "tar",
    "tmp",
    "lock",
    "wal",
    "shm",
    "parziale",
    "partial",
)





_PRIMA_DEL_NOME = ("cal-", "calendar-", "email-", "imap-idle-", "token_", "token-")
_DOPO_IL_NOME = ("_token", "-token")


def _nomi_delle_caselle() -> re.Pattern | None:
    radice = Path(os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data")
    posta, calendari = radice / "emails", radice / "calendars"
    cartelle = (
        posta,
        calendari,
    )

    def data(p: Path) -> float:
        try:
            return p.stat().st_mtime
        except OSError:
            return 0.0

    chiave = (str(radice), *(data(c) for c in cartelle))
    if chiave in _NOMI_LETTI:
        return _NOMI_LETTI[chiave]
    nomi: set[str] = set()
    for c in cartelle:
        try:
            nomi.update(d.name for d in c.iterdir() if d.is_dir() and not d.name.startswith("."))
        except OSError:
            continue
    try:
        nomi.update(json.loads((posta / "accounts.json").read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        pass
    nomi = {
        n
        for n in nomi
        if isinstance(n, str)
        and len(n) >= 4
        and n not in _NON_CASELLE
        and _FORMA_DI_CASELLA.search(n)
    }



    estensioni = "|".join(_ESTENSIONI_DOPO_IL_NOME)



    prima = (
        r"(?:(?<![\w.@-])"
        + "".join(rf"|(?<=(?<![\w.@-]){re.escape(p)})" for p in _PRIMA_DEL_NOME)
        + ")"
    )
    coda = "|".join(re.escape(c) for c in _DOPO_IL_NOME)
    nomi_rx = "|".join(re.escape(n) for n in sorted(nomi, key=len, reverse=True))
    rx = (
        re.compile(
            prima
            + "(?:"
            + nomi_rx
            + rf")(?=(?:{coda})(?![\w@-]|\.(?!(?:{estensioni})(?![\w-]))\w))|"
            + prima
            + "(?:"
            + nomi_rx
            + rf")(?![\w@-]|\.(?!(?:{estensioni})(?![\w-]))\w)",
            re.IGNORECASE,
        )
        if nomi
        else None
    )
    _NOMI_LETTI.clear()
    _NOMI_LETTI[chiave] = rx
    return rx


def _canali_senza_dirette(m: re.Match) -> str:
    nomi = [n.strip() for n in m["nomi"].split(",")]
    tenuti = [
        F("una conversazione diretta", "a direct conversation")
        if n.startswith(("dm-", "mpdm-"))
        else n
        for n in nomi
        if n
    ]
    return f"{m.group(1)} ({', '.join(tenuti)})"


def senza_nomi_delle_caselle(riga: str) -> str:
    ""









    riga = _RE_PERCORSO_CASA.sub(_al_posto_del_percorso, riga)
    riga = _RE_CASELLA_RELATIVA.sub(_al_posto_della_casella, riga)
    riga = _RE_PREFISSO_CASELLA.sub(lambda m: f"{m['ora']}⛔ ", riga)
    riga = _RE_ELENCO_CASELLE.sub(r"\1", riga)
    riga = _RE_ELENCO_CANALI.sub(_canali_senza_dirette, riga)
    riga = _RE_ELENCO_NOMI.sub(_al_posto_dell_elenco, riga)
    riga = _RE_ELENCO_PER_CASELLA.sub(
        lambda m: m["testa"] + _RE_NOME_IN_ELENCO.sub(F("una casella", "a mailbox"), m["elenco"]),
        riga,
    )
    riga = _RE_NOME_IN_TESTA.sub(F("una casella: ", "a mailbox: "), riga)
    riga = _RE_NOME_FRA_QUADRE.sub(F("[una casella]", "[a mailbox]"), riga)
    riga = _RE_NOME_DOPO_FOR.sub(
        lambda m: F(f"{m['testa']} un account", f"{m['testa']} an account"), riga
    )
    riga = _RE_NOME_DEL_CALENDARIO.sub(F("un account", "an account"), riga)
    riga = _RE_CONVERSAZIONE_DIRETTA.sub(
        lambda m: F(
            f"{m['testa']}una conversazione diretta ", f"{m['testa']}a direct conversation "
        ),
        riga,
    )
    if rx := _nomi_delle_caselle():
        riga = rx.sub(F("una casella", "a mailbox"), riga)
    return riga


def pulisci(riga: str) -> str:
    ""
    for rx, sost in _PULIZIA:
        riga = rx.sub(sost, riga)
    return riga[:300]




_PULIZIA_REGISTRO = tuple(x for x in _PULIZIA if x[1] != "<email>")


def pulisci_registro(riga: str) -> str:
    ""
    for rx, sost in _PULIZIA_REGISTRO:
        riga = rx.sub(sost, riga)
    return riga


def _righe(righe: list[str] | str) -> list[str]:
    return righe.splitlines() if isinstance(righe, str) else list(righe)


def ultimo_tentativo(righe: list[str]) -> list[str]:
    ""
    inizi = [i for i, r in enumerate(righe) if r.startswith(_MARCA_TENTATIVO)]
    return righe[inizi[-1] :] if inizi else righe


def _coda(percorso: Path, byte: int = 2 << 20) -> list[str]:
    ""
    try:
        with percorso.open("rb") as f:
            f.seek(0, 2)
            dim = f.tell()
            f.seek(max(0, dim - byte))
            testo = f.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    righe = testo.splitlines()
    return righe[1:] if dim > byte else righe





def _risolvi_azione(nome: str | None, sorgente: str) -> dict | None:
    if not nome:
        return None
    a = dict(AZIONI[nome])
    a["arg"] = a["arg"].replace("{sorgente}", sorgente)
    a["comando"] = a["comando"].replace("{sorgente}", sorgente)
    a["id"] = nome
    return a



_NOMI_ABBONAMENTI = ("Abbonamenti prestati", "Lent subscriptions")


def _col_nome_della_sezione(testo: str) -> str:
    ""

    if not any(n in testo for n in _NOMI_ABBONAMENTI):
        return testo
    try:
        if str(Path(__file__).resolve().parent) not in sys.path:
            sys.path.append(str(Path(__file__).resolve().parent))
        import sb_parole

        nome = sb_parole.SEZIONI["prestiti"]["nome"]

    except Exception:  # noqa: BLE001
        return testo
    for n in _NOMI_ABBONAMENTI:
        testo = testo.replace(n, nome)
    return testo


def _uscita(voce: Voce, passo: str, riga: str | None, rc: int | None) -> dict:
    famiglia = famiglia_del_passo(passo)
    sorgente = sorgente_del_passo(passo) if famiglia == "giro" else ""
    azione = voce.azione
    if azione == "riprova" and famiglia != "giro":

        azione = "rileggi"
    return {
        "id": voce.id,
        "passo": passo,
        "sorgente": sorgente,
        "causa": voce.causa,
        "rimedio": _col_nome_della_sezione(voce.rimedio),
        "azione": _risolvi_azione(azione, sorgente),
        "chi": voce.chi,
        "ritenta": voce.ritenta,
        "gravita": voce.gravita,

        "riga": pulisci(senza_nomi_delle_caselle(riga)) if riga else None,
        "rc": rc,
        "nota": voce.nota,
    }


def _trovate(
    passo: str, righe: list[str], rc: int | None, solo: frozenset[str] | None = None
) -> list[tuple[Voce, str | None]]:
    chiavi = _chiavi(passo)
    righe = ultimo_tentativo(righe)
    fuori = []
    for voce in CATALOGO:
        if not chiavi & set(voce.passi) or (solo is not None and voce.id not in solo):
            continue
        if voce.rc and rc not in voce.rc:
            continue
        if rc == 0 and voce.gravita == "errore" and not voce.anche_con_rc_0:
            continue
        if voce._rx is None:

            if voce.rc:
                fuori.append((voce, None))
            continue
        riga = next((r for r in righe if voce._rx.search(r)), None)
        if riga is not None:
            fuori.append((voce, riga))
    fuori.sort(key=lambda t: (GRAVITA.index(t[0].gravita), -t[0].peso))
    return fuori


def tutte_le_diagnosi(passo: str, righe: list[str] | str, rc: int | None = None) -> list[dict]:
    ""
    return [_uscita(v, passo, r, rc) for v, r in _trovate(passo, _righe(righe), rc)]


def diagnosi_errore(passo: str, righe: list[str] | str, rc: int | None = None) -> dict | None:
    ""






    trovate = [t for t in _trovate(passo, _righe(righe), rc) if t[0].gravita == "errore"]
    if trovate:
        voce, riga = trovate[0]
        return _uscita(voce, passo, riga, rc)
    if rc not in (None, 0):
        return _uscita(SCONOSCIUTO, passo, None, rc)
    return None





def _ultimo_esito(esiti: Path, passo: str) -> tuple[int | None, bool]:
    ""
    rc, chiuso_male = None, False
    for r in _coda(esiti, 1 << 20):
        campi = r.split("\t")
        if len(campi) < 3 or campi[1] != passo:
            continue
        # "attempt.N", or "tent.N" in older diaries
        if campi[2].startswith(("attempt.", "tent.")) and len(campi) > 3:
            valore = campi[3].removeprefix("rc=")
            rc = (
                -15
                if valore in ("INTERRUPTED", "INTERROTTO")  # older diaries: INTERROTTO
                else int(valore)
                if valore.lstrip("-").isdigit()
                else rc
            )
            chiuso_male = False
        elif campi[2].startswith(("NOT CLOSED", "NON CHIUSO")):
            chiuso_male = True
        elif passo == "backup-kb" and campi[2].startswith("rc="):
            valore = campi[2].removeprefix("rc=")
            rc = int(valore) if valore.lstrip("-").isdigit() else rc
    return rc, chiuso_male




_MEMO: dict[tuple, dict] = {}


def _firma_file(p: Path) -> tuple:
    try:
        st = p.stat()
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return (None, None)


def esame_del_passo(cartella: Path, passo: str) -> dict:
    ""





    cartella = Path(cartella)
    esiti, log = cartella / "esiti.tsv", cartella / "log" / f"{passo}.log"
    chiave = (str(cartella), passo, _firma_file(esiti), _firma_file(log))
    if chiave in _MEMO:
        return _MEMO[chiave]
    rc, _ = _ultimo_esito(esiti, passo)
    righe = _coda(log)

    dal_diario = avvisi_dal_diario(passo, _righe_del_passo(esiti, passo))
    if passo in ("ingest", "tutto"):

        stadi = diagnosi_della_rilettura(ultimo_tentativo(righe))
        morti = [s for s in stadi if s["diagnosi"]["gravita"] == "errore"]
        diagnosi = {**morti[0]["diagnosi"], "stadio": morti[0]["stadio"]} if morti else None
        if diagnosi is None and rc not in (None, 0, 2):
            diagnosi = diagnosi_errore(passo, righe, rc)
        avvisi = [s["diagnosi"] for s in stadi if s["diagnosi"]["gravita"] == "avviso"]
    else:
        if rc == -15:
            righe = [*righe, "INTERRUPTED"]
        diagnosi = diagnosi_errore(passo, righe, rc)
        avvisi = (
            [d for d in tutte_le_diagnosi(passo, righe, 0) if d["gravita"] == "avviso"]
            if rc == 0
            else []
        )
    if diagnosi:

        diagnosi = {**diagnosi, "log": str(log)}
    via = {x for a in dal_diario for x in _SOSTITUISCE.get(a["id"], ())}
    avvisi = [a for a in avvisi if a["id"] not in via]
    gia = {a["id"] for a in avvisi}
    avvisi = [*avvisi, *(a for a in dal_diario if a["id"] not in gia)]
    esame = {"diagnosi": diagnosi, "avvisi": avvisi}
    if len(_MEMO) > 512:
        _MEMO.clear()
    _MEMO[chiave] = esame
    return esame


def diagnosi_del_passo(cartella: Path, passo: str) -> dict | None:
    ""
    return esame_del_passo(cartella, passo)["diagnosi"]






RIGHE_DEL_DIARIO: tuple[str, ...] = ("perdita", "riscarico", "fonte-ferma")
_DAL_DIARIO = (
    "scarico-fonte-ferma",
    "scarico-perdita",
    "scarico-fuori-regola",
    "schede-sparite-dopo-il-run",
    "schede-non-controllate",
)



_SOSTITUISCE: dict[str, tuple[str, ...]] = {
    "scarico-fonte-ferma": ("slack-canali-file-illeggibile", "posta-caselle-ferme")
}


_RE_PERSI_FILE = re.compile(
    r"(?P<n>\d+) (?:file del dato non ci sono più|files of the data are no longer there)"
)
_RE_PERSE_RIGHE = re.compile(
    r"(?:ha|has) (?P<n>\d+) (?:righe in meno|rows fewer) \((?P<prima>\d+) → (?P<dopo>\d+)\)"
)
_RE_PERSE_COLONNE = re.compile(r"ha perso (?P<n>\d+) colonne")




_RE_FUORI_REGOLA = re.compile(
    r"FUORI REGOLA: (?P<n>\d+) (?P<unita>\S+) gia' presenti chiesti di nuovo"
    r"(?:, e la sorgente dichiara «(?P<dich>[^»]+)»| fuori dal giro intero del giorno"
    r"| in (?P<giorni>\d+) giorni, oltre il tetto di (?P<tetto>\d+) giorni)"
)

_RE_FUORI_REGOLA_EN = re.compile(
    r"OUT OF RULE: (?P<n>\d+) (?P<unita>\S+) already present requested again"
    r"(?:, and the source declares «(?P<dich>[^»]+)»| outside the full run of the day"
    r"| in (?P<giorni>\d+) days, over the cap of (?P<tetto>\d+) days)"
)
_RE_SCHEDE = re.compile(r"^(?P<n>\d+) schede · ")

_RE_FONTE_FERMA = re.compile(r"^fonte-ferma · (?P<voce>\{.*\})\s*$")


def riga_del_diario(campi: list[str]) -> str:
    ""
    return " · ".join(c.strip() for c in campi[2:])


def _parole(nome: str):
    ""
    try:
        if str(Path(__file__).resolve().parent) not in sys.path:
            sys.path.append(str(Path(__file__).resolve().parent))
        import sb_parole

        return getattr(sb_parole, nome)
    except Exception:  # noqa: BLE001
        return None


def _una_o_piu(W: dict, chiave: str, n: int, **campi) -> str:
    return W[f"{chiave}_1" if n == 1 else f"{chiave}_n"].format(n=n, **campi)


def _fermi(righe: list[str]) -> list[dict]:
    ""
    fuori: list[dict] = []
    for riga in righe:
        if m := _RE_FONTE_FERMA.search(riga):
            try:
                v = json.loads(m["voce"])
            except ValueError:
                continue
            if isinstance(v, dict) and v not in fuori:
                fuori.append(v)
    return fuori


def _causa_fonte_ferma(righe: list[str], W: dict) -> str | None:
    ""



    fermi = _fermi(righe)
    canali = [str(v.get("nome")) for v in fermi if v.get("tipo") == "canale"]
    dirette = [
        v for v in fermi if v.get("tipo") == "diretta" and v.get("perche") == "file_illeggibile"
    ]


    caselle = [v for v in fermi if v.get("tipo") == "casella"]
    file = [v for v in fermi if v.get("tipo") != "canale" and v not in dirette and v not in caselle]
    pezzi = []
    if len(canali) == 1:
        pezzi.append(W["ferma_canale_1"].format(nome=canali[0]))
    elif canali:
        pezzi.append(W["ferma_canale_n"].format(n=len(canali), nomi=", ".join(canali[:10])))
    if dirette:
        pezzi.append(_una_o_piu(W, "ferma_diretta", len(dirette)))
    if caselle:
        pezzi.append(_una_o_piu(W, "ferma_casella", len(caselle)))
    if file:
        pezzi.append(_una_o_piu(W, "ferma_file", len(file)))
    return " ".join(pezzi) or None


def _causa_dal_diario(voce_id: str, riga: str, righe: list[str] | None = None) -> str | None:
    ""

    W = _parole("GUARDIE_DEL_RUN")
    if not W:
        return None
    if voce_id == "scarico-fonte-ferma":
        return _causa_fonte_ferma(righe or [riga], W)
    if voce_id == "scarico-perdita":
        pezzi = []
        if m := _RE_PERSI_FILE.search(riga):
            pezzi.append(_una_o_piu(W, "scarico_file", int(m["n"])))
        if m := _RE_PERSE_RIGHE.search(riga):
            pezzi.append(
                _una_o_piu(W, "scarico_righe", int(m["n"]), prima=m["prima"], dopo=m["dopo"])
            )
        if m := _RE_PERSE_COLONNE.search(riga):
            pezzi.append(_una_o_piu(W, "scarico_colonne", int(m["n"])))
        return W["scarico_perdita"].format(cosa=W["cosa_e"].join(pezzi) or W["scarico_parte"])
    if voce_id == "scarico-fuori-regola" and (
        m := _RE_FUORI_REGOLA.search(riga) or _RE_FUORI_REGOLA_EN.search(riga)
    ):
        n = int(m["n"])
        unita = (_parole("UNITA_LAVORO") or {}).get(m["unita"])
        nome = (unita[0] if n == 1 else unita[1]) if unita else m["unita"]
        if m["tetto"]:
            campi = {"unita": nome, "giorni": m["giorni"], "tetto": m["tetto"]}
            if n == 0:
                return W["scarico_fuori_regola_tetto_0"].format(n=n, **campi)
            return _una_o_piu(W, "scarico_fuori_regola_tetto", n, **campi)
        chiave = (
            "scarico_fuori_regola_mai"
            if m["dich"] == "mai"
            else "scarico_fuori_regola"
            if m["dich"]
            else "scarico_fuori_regola_giorno"
        )
        return _una_o_piu(W, chiave, n, unita=nome)
    if voce_id == "schede-sparite-dopo-il-run" and (m := _RE_SCHEDE.search(riga)):
        return _una_o_piu(W, "schede", int(m["n"]))
    return None


def avvisi_dal_diario(passo: str, righe: list[list[str]]) -> list[dict]:
    ""



    per_voce: dict[str, list[str]] = {}
    for campi in righe:
        if len(campi) < 3:
            continue
        riga = riga_del_diario(campi)
        for vid in _DAL_DIARIO:
            voce = PER_ID.get(vid)
            if voce is not None and voce._rx is not None and voce._rx.search(riga):
                per_voce.setdefault(vid, []).append(riga)
                break
    fuori: list[dict] = []
    for vid in _DAL_DIARIO:
        if vid not in per_voce:
            continue
        prima = per_voce[vid][0]
        d = _uscita(PER_ID[vid], passo, prima, None)
        if causa := _causa_dal_diario(vid, prima, per_voce[vid]):
            d["causa"] = causa
        fuori.append(d)
    return fuori


def _righe_del_passo(esiti: Path, passo: str) -> list[list[str]]:
    ""
    fuori = []
    for r in reversed(_coda(esiti, 1 << 20)):
        campi = r.split("\t")
        if len(campi) > 3 and campi[1] == passo and campi[2] in RIGHE_DEL_DIARIO:
            fuori.append(campi)
    return fuori


def avvisi_del_run(cartella: Path) -> list[dict]:
    ""

    righe = [
        r.split("\t")
        for r in reversed(_coda(Path(cartella) / "esiti.tsv", 1 << 20))
        if r.split("\t")[1:2] == ["schede-sparite"]
    ]

    return [
        {"stadio": "schede-sparite", "diagnosi": d}
        for d in avvisi_dal_diario("schede-sparite", righe[:1])
    ]






CODA_DEI_FALLITI = Path(
    os.environ.get("SBK_CODA_FALLITI")
    or Path(os.environ.get("SBK_DATA_ROOT", str(Path.home() / ".sbk-data")))
    / "system"
    / "failure-queue.json"
)
_RE_RC_CODA = re.compile(r"(?:sys\.exit\(|Exit )(-?\d+)")


def _rc_dalla_coda(voce: dict) -> int:
    messaggio = str(voce.get("error_message") or "")
    if voce.get("error_type") == "timeout" or messaggio.startswith("Timeout after"):
        return 124
    if m := _RE_RC_CODA.search(messaggio):
        return int(m.group(1))
    return 1


def diagnosi_dalla_coda(
    sorgente: str, dal: str | None = None, coda: Path | None = None
) -> dict | None:
    ""





    try:
        voci = json.loads((coda or CODA_DEI_FALLITI).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    sue = [
        v
        for v in voci
        if isinstance(v, dict)
        and v.get("status") != "resolved"
        and (
            v.get("source") == sorgente
            or str(v.get("script_name", "")).startswith(f"l0-{sorgente}-")
        )


        and (v.get("stage") == "l0" or str(v.get("script_name", "")).startswith("l0-"))
        and (dal is None or str(v.get("timestamp", "")) >= dal)
    ]
    if not sue:
        return None
    ultima = max(sue, key=lambda v: str(v.get("timestamp", "")))
    righe = [
        str(ultima.get("error_message") or ""),
        f"{ultima.get('error_type')}: {ultima.get('error_message')}",
    ]
    d = diagnosi_errore(sorgente, righe, _rc_dalla_coda(ultima))
    return d and {
        **d,
        "quando_utc": str(ultima.get("timestamp", ""))[:19],
        "da": "failed queue",
    }




_ORA = r"^(?P<ora>\d\d:\d\d:\d\d) \w+ +"
_RE_RUNNING = re.compile(_ORA + r"RUNNING: (?P<nome>.+?)(?: \(.*\))?\s*$")
_RE_OK = re.compile(_ORA + r"OK in [\d.]+s")
_RE_FAILED = re.compile(_ORA + r"FAILED \(exit (?P<rc>-?\d+)\)")

_RE_TIMEOUT = re.compile(_ORA + r"TIMEOUT (?:dopo|after)")
_RE_LOCK = re.compile(_ORA + r"LOCK (?:TENUTO|HELD)")


_RE_PORTA = re.compile(_ORA + r"(?:PORTA CHIUSA|GATE CLOSED) \(exit (?P<rc>-?\d+)\)")


_RE_RIPRENDE = re.compile(
    _ORA
    + r"(?:RIPRENDE AL GIRO DOPO|FERMO PER L'ABBONAMENTO|RESUMES AT THE NEXT RUN) \(exit -?\d+\)"
)


_RE_CHIUSO_MA = re.compile(
    _ORA + r"⛔ (?:FERMATA DI LINEA: .+? ha chiuso ma |LINE STOP: .+? closed but )"
)

_RE_L1_START = re.compile(_ORA + r"Starting (?P<nome>[\w-]+): ")
_RE_L1_FINE = re.compile(
    _ORA
    + r"\[(?P<nome>[\w-]+)\] (?P<cosa>OK$|FAILED \(exit (?P<rc>-?\d+)\)|TIMEOUT (?:dopo|after))"
)
_RE_ESITO = re.compile(r"(?:Outcome|Esito): (?P<esito>.+)$")


def rc_del_run(righe: list[str] | str) -> int | None:
    """Exit code of the run from its last outcome line: 1 failed, 2 incomplete, 0 complete,
    None when the log has no outcome line. Reads the English outcome and the older Italian one."""
    esito = next((m["esito"] for r in reversed(_righe(righe)) if (m := _RE_ESITO.search(r))), "")
    if not esito:
        return None
    if any(x in esito for x in ("FAILED", "NOT VERIFIABLE", "FALLITA")):
        return 1
    if any(x in esito for x in ("INCOMPLETE", "INCOMPLETA")):
        return 2
    return 0


DEL_RUN = frozenset(
    {
        "rilettura-chiave-modello",
        "rilettura-coda-illeggibile",
        "rilettura-senza-consenso",
        "rilettura-gia-in-corso",
        "stadio-senza-il-suo-file",
        "parquet-relazioni-rovinato",
        "copia-del-cervello-prima-di-rileggere",
        "fonte-non-indicizzata",
        "lavoro-rimasto-appeso",
        "qualita-peggiorata",
        "schede-sparite",
        "cervello-fermo",
        "fonti-a-mano-indietro",
        "fonti-mai-costruite",
        "recuperato-dopo-memoria",
        "orchestratore-rotto",
        "rilettura-incompleta",
        "disco-pieno",


        "guardia-rimette",
        "perdite-da-rimettere-a-mano",
        "perdita-ripetuta",
        "guardia-spenta",


        "versioni-messe-da-parte",
        "modelli-fermi-dopo-una-perdita-rimessa",

        "versioni-non-messe-da-parte",


        "segni-non-rimessi",
        "events-db-rimesso-prima-del-backfill",
        "events-db-versione-non-tenuta",

        "events-db-segno-avanti",


        "events-db-copia-intera-prima-del-backfill",
        "events-db-sotto-la-copia",
        "events-db-copie-accanto",

        "events-db-copia-piu-vecchia",
    }
)


_COPRE = {"perdita-ripetuta": "guardia-rimette"}


_SALTATI_SPIEGATI = {"perdita_rimessa": {"guardia-rimette", "perdita-ripetuta"}}
# the runner of SBK writes "skipped: … , warnings: N"; "saltati: … , avvisi: N" in older logs
_RE_SALTATI = re.compile(
    r"(?:saltati|skipped): (?P<elenco>.+?)(?:, (?:avvisi|warnings): \d+)?(?: \(exit -?\d+\))?\s*$"
)
_RE_MOTIVO = re.compile(r"(?:^|, )[a-z][a-z0-9_]* \((?P<motivo>[a-z_]+)\)")





_RE_CANCELLO = re.compile(
    r"\(cancello_spesa\) — (?:prima non ha chiuso tutto|before did not close everything): "
    r"(?P<problemi>.+?)(?=, [a-z][a-z0-9_]* \(|$)"
)
_RE_PROBLEMA_RIMESSO = re.compile(r".+ (?:saltato|skipped) \(perdita_rimessa\)")


def _cancello_solo_per_perdite(esito: str) -> bool:
    ""


    if not (m := _RE_SALTATI.search(esito)):
        return False
    cancelli = [c["problemi"] for c in _RE_CANCELLO.finditer(m["elenco"])]
    return bool(cancelli) and all(
        _RE_PROBLEMA_RIMESSO.fullmatch(p.strip()) for c in cancelli for p in c.split("; ")
    )


def _incompleta_spiegata(esito: str, trovate: set[str]) -> bool:
    ""


    if any(x in esito for x in ("sources not closed", "fonti non chiuse")) or not (
        m := _RE_SALTATI.search(esito)
    ):
        return False
    motivi = [x["motivo"] for x in _RE_MOTIVO.finditer(m["elenco"])]
    spiegati = dict(_SALTATI_SPIEGATI)
    if _cancello_solo_per_perdite(esito):
        spiegati["cancello_spesa"] = {"modelli-fermi-dopo-una-perdita-rimessa"}
    return bool(motivi) and all(spiegati.get(x, set()) & trovate for x in motivi)




_RE_TETTO = re.compile(
    _ORA + r"\s*(?:Timeout di questo step|Timeout of this step): [\d.]+ h \((?P<base>.*)\)\s*$"
)

_RE_TETTO_SECONDI = re.compile(_ORA + r"\s*TIMEOUT (?:dopo|after) (?P<s>\d+) s")
_RE_BASE_MISURE = re.compile(r"(?:la piu' lunga di|the longest of) (?P<n>\d+) (?:misure|measures)")



NOMI_DEGLI_STADI: dict[str, str] = {}


def _parole_k1():
    ""
    try:
        if str(Path(__file__).resolve().parent) not in sys.path:
            sys.path.append(str(Path(__file__).resolve().parent))
        import sb_parole

        return sb_parole.K1_TETTI
    except Exception:  # noqa: BLE001
        return None


def _durata_tetto(secondi: int) -> str:
    ""
    s = int(secondi)
    return f"{s // 3600} h {s % 3600 // 60:02d} min" if s >= 3600 else f"{max(1, s // 60)} min"


def _causa_del_tetto(nome: str, righe: list[str], nomi: dict[str, str] | None = None) -> str | None:
    ""


    W = _parole_k1()
    base = secondi = None
    for r in righe:
        if m := _RE_TETTO.match(r):
            base = m["base"].strip()
        elif m := _RE_TETTO_SECONDI.match(r):
            secondi = int(m["s"])
    if W is None or base is None or secondi is None:
        return None
    durata = _durata_tetto(secondi)
    if m := _RE_BASE_MISURE.search(base):

        if base.startswith(("il numero di oggi", "today's number")):
            parola = W["a_mano"]
        else:
            parola = W["misure"].format(n=int(m["n"]))
    elif base in ("il numero di oggi, nessuna misura", "today's number, no measure"):
        parola = W["senza_misure"].format(durata=durata)
    elif base.startswith(
        (
            "il numero di oggi",
            "tetto della lettura L1",
            "minimo dichiarato",
            "si ferma da solo",
            "today's number",
            "cap of the L1 reading",
            "declared minimum",
            "stops on its own",
        )
    ):
        parola = W["a_mano"]
    elif base.startswith(
        ("il tempo che resta prima della scadenza", "the time left before the run deadline")
    ):
        parola = W["scadenza"]
    else:
        return None
    vista = (nomi or NOMI_DEGLI_STADI).get(nome) or NOMI_DEGLI_STADI.get(nome) or nome
    return W["scattato"].format(step=vista, durata=durata, base=parola)


def diagnosi_della_rilettura(
    righe: list[str] | str, nomi: dict[str, str] | None = None
) -> list[dict]:
    ""






    righe = _righe(righe)
    blocchi: dict[str, list[str]] = {}
    ordine: list[str] = []
    corrente = None
    for r in righe:
        if m := _RE_RUNNING.match(r):
            corrente = m["nome"].strip()
        elif m := _RE_L1_START.match(r):
            corrente = f"l1:{m['nome']}"
        elif (m := _RE_L1_FINE.match(r)) and f"l1:{m['nome']}" in blocchi:

            corrente = f"l1:{m['nome']}"
            blocchi[corrente].append(r)
            continue
        else:
            if corrente is not None:
                blocchi[corrente].append(r)
            continue
        if corrente not in blocchi:
            ordine.append(corrente)

        blocchi[corrente] = [r]
    fuori = []
    for nome in ordine:
        rc = None
        for r in blocchi[nome]:
            if m := _RE_L1_FINE.match(r):
                rc = 0 if m["cosa"] == "OK" else int(m["rc"]) if m["rc"] else 124
            elif m := (_RE_FAILED.match(r) or _RE_PORTA.match(r)):
                rc = int(m["rc"])
            elif _RE_TIMEOUT.match(r):
                rc = 124
            elif _RE_LOCK.match(r):
                rc = 75
            elif _RE_OK.match(r) or _RE_RIPRENDE.match(r):
                rc = 0
            elif _RE_CHIUSO_MA.match(r):
                rc = 1
        if rc not in (None, 0):
            d = diagnosi_errore(nome, blocchi[nome], rc)
            if d and d.get("id") == "stadio-tetto-di-tempo":
                causa = _causa_del_tetto(nome, blocchi[nome], nomi)
                if causa:
                    d = {**d, "causa": causa}
            if d:
                fuori.append({"stadio": nome, "diagnosi": d})
    esito = next((m["esito"] for r in reversed(righe) if (m := _RE_ESITO.search(r))), "")
    rc_run = rc_del_run(righe)
    gia = {f["diagnosi"]["id"] for f in fuori}
    del_run = _trovate("ingest", righe, rc_run, solo=DEL_RUN)
    if not _cancello_solo_per_perdite(esito):

        del_run = [(v, r) for v, r in del_run if v.id != "modelli-fermi-dopo-una-perdita-rimessa"]
    trovate = {v.id for v, _ in del_run}
    coperte = {_COPRE[x] for x in trovate if x in _COPRE}
    for voce, riga in del_run:
        if voce.id == "rilettura-incompleta" and _incompleta_spiegata(esito, trovate):
            continue
        if voce.id in coperte:
            continue
        if voce.id not in gia:
            gia.add(voce.id)
            fuori.append({"stadio": "ingest", "diagnosi": _uscita(voce, "ingest", riga, rc_run)})
    return fuori





def catalogo_json() -> list[dict]:
    ""
    fuori = []
    for v in (*CATALOGO, SCONOSCIUTO):
        fuori.append(
            {
                "id": v.id,
                "passi": list(v.passi),
                "firme": list(v.firme),
                "rc": list(v.rc),
                "gravita": v.gravita,
                "peso": v.peso,
                "causa": v.causa,
                "rimedio": _col_nome_della_sezione(v.rimedio),
                "chi": v.chi,
                "ritenta": v.ritenta,
                "anche_con_rc_0": v.anche_con_rc_0,
                "azione": dict(AZIONI[v.azione], id=v.azione) if v.azione else None,
                "visto": list(v.visto),
                "nota": v.nota,
            }
        )
    return fuori


def main(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] == "catalogo":
        print(json.dumps(catalogo_json(), ensure_ascii=False, indent=2))
        return 0
    if len(argv) == 3 and argv[0] == "passo":
        print(json.dumps(diagnosi_del_passo(Path(argv[1]), argv[2]), ensure_ascii=False, indent=2))
        return 0
    if len(argv) == 2 and argv[0] == "rilettura":
        righe = _coda(Path(argv[1]))
        print(json.dumps(diagnosi_della_rilettura(righe), ensure_ascii=False, indent=2))
        return 0
    print((__doc__ or "").strip())
    return 0 if argv[:1] in (["-h"], ["--help"]) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
""










































from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path



try:
    _QUI = str(Path(__file__).resolve().parent)
except NameError:
    _QUI = ""
if _QUI and _QUI not in sys.path:
    sys.path.append(_QUI)
from titolare import T  # noqa: E402




from sb_lingua import F  # noqa: E402


@dataclass(frozen=True)
class Sorgente:
    id: str
    cosa_e: str
    natura: str
    genere: str



    ritmo_giorni: int | None = None
    chiusa_il: str = ""
    perche: str = ""
    note: str = ""

    come_si_aggiorna: str = ""









    dato_in: tuple[str, ...] = ()









    stadi_l1: tuple[tuple[str, str], ...] = ()






    l1: str = ""


    da_sola: bool = False

    controllo: Controllo | None = None

    frequenza: Frequenza | None = None






    riscarico: str = ""


@dataclass(frozen=True)
class Controllo:
    ""






    tipo: str
    passi: tuple[str, ...]
    leggi_dopo: bool = True


@dataclass(frozen=True)
class Frequenza:
    ""




    ogni_minuti: int
    minimo_minuti: int
    di_notte: bool = False



_SCARICO_POSTA = "tools/email/em-l0-download.py --all"
_NOTA_POSTA = (
    "each mailbox is a Google login of whoever installs (tools/email/em-l0-auth.py <etichetta>), "
    "listed in emails/accounts.json; the data is the messages.parquet of each mailbox"
)
_NOTA_DRIVE = (
    "each account is a Google login of whoever installs (tools/gdrive/gd-l0-auth.py --account "
    "<etichetta>). Full history with --days 0; then incremental, unchanged files are skipped"
)




_DI_QUESTA_INSTALLAZIONE: dict[tuple[str, str], str] = {}


def _qui(sorgente: str, campo: str, prodotto: str) -> str:
    ""
    return _DI_QUESTA_INSTALLAZIONE.get((sorgente, campo), prodotto)



_VIVE = [
    Sorgente(
        "email",
        F(f"la posta {T.it.di} e delle caselle di lavoro", "your mailboxes"),
        "continua",
        "comunicazione",
        3,
        come_si_aggiorna=_SCARICO_POSTA,
        l1="tools/email/em-l1-enrich.py",

        stadi_l1=(
            ("email_allegati", "tools/email/em-l1-allegati.py"),
        ),
        note=_NOTA_POSTA,
    ),
    Sorgente(
        "calendar",
        "appointments, past and future",
        "continua",
        "comunicazione",
        3,
        come_si_aggiorna="tools/calendar/ca-l0-download.py",
        l1="tools/calendar/ca-l1-extract.py",
    ),
    # microsoft365 and imap-caldav write into the mail and calendar slots above
    # (emails/<label>/, calendars/<label>/), so their L1 is the kernel's em-l1-enrich.py and
    # ca-l1-extract.py. Never list ("email", ...) or ("calendar", ...) in their stadi_l1: those
    # stage names would then belong to them and the email and calendar sources would break.
    Sorgente(
        "microsoft365",
        "your Outlook mail, calendar and contacts (Microsoft 365 or Outlook.com)",
        "continua",
        "comunicazione",
        3,
        come_si_aggiorna="tools/microsoft365/ms-l0-download.py --all",
        l1="tools/email/em-l1-enrich.py",
        dato_in=("*/state.json",),
        note="personal access only: your own app registration (public client, no secret), "
        "your own read scopes User.Read, Mail.Read, Calendars.Read, Contacts.Read and "
        "offline_access; sign in once per mailbox with tools/microsoft365/ms-l0-auth.py "
        "--account <label>. Writes into the existing slots: emails/<label>/messages.parquet "
        "(read by em-l1-enrich), calendars/<label>/events.parquet (read by ca-l1-extract) and "
        "the microsoft365:<label> rows of contacts/contacts.parquet (read by "
        "xs-l1-contacts-enrich, which runs outside the runner). Mail is incremental per folder "
        "(Graph delta); the calendar re-reads a moving window. Tested with a mocked Graph only",
    ),
    Sorgente(
        "imap-caldav",
        "any IMAP mailbox and CalDAV or ICS calendar, with your own app password",
        "continua",
        "comunicazione",
        3,
        come_si_aggiorna="tools/imap-caldav/ic-l0-download.py",
        l1="tools/email/em-l1-enrich.py",
        dato_in=("state/*.json", "state/*-uids.parquet", "raw/*/objects.parquet"),
        note="personal access only: an app-specific password (iCloud, Fastmail, Yahoo, any IMAP "
        "host), a CalDAV app password or a calendar link; Outlook.com through your own app "
        "registration (IMAP.AccessAsUser.All for your own mailbox, device code). Writes into the existing "
        "mail and calendar slots, read by em-l1-enrich.py (stage email) and ca-l1-extract.py "
        "(stage calendar). Incremental by UIDVALIDITY + UID and CONDSTORE MODSEQ on IMAP, by "
        "ctag + ETag on CalDAV, by ETag on ICS. Tested with mocked servers only",
    ),
    Sorgente(
        "teams",
        "your Microsoft Teams 1:1 and group chats (work or school account)",
        "continua",
        "comunicazione",
        3,
        come_si_aggiorna="tools/teams/tm-l0-download.py --all",
        l1="tools/teams/tm-l1-enrich.py",
        dato_in=("raw/*/state.json",),
        note="personal access only: the microsoft365 plugin's own app registration (public "
        "client, no secret) and stored sign-in (sbk-microsoft365/<label>), plus the per-user "
        "scope Chat.Read (your own account), which needs no admin consent; sign in with tools/teams/tm-l0-auth.py. "
        "Work or school accounts only (Graph does not serve chats to personal accounts). Channel "
        "messages and meeting transcripts need admin consent and are not read. Writes the generic "
        "intake contract (plugin-contacts / plugin-interactions, read by "
        "tools/cross-source/plugin_intake.py): chat members reach the contact merge and the "
        "person facts; one interaction per chat and day, kind message, status done, so never a "
        "commitment. Incremental per chat on lastModifiedDateTime minus teams.overlap_minutes. "
        "Tested with a mocked Graph only",
    ),
    Sorgente(
        "contacts",
        "your address book: a vCard or CSV export, and Google Contacts through the People API",
        "periodica",
        "comunicazione",
        30,
        come_si_aggiorna="tools/contacts/ct-l0-download.py --all  # Google Contacts; exports "
        "you make: tools/contacts/ct-l0-import.py <file.vcf|file.csv|folder> --label <label>",
        l1="tools/contacts/ct-l1-enrich.py",
        dato_in=("raw/imports/*/manifest.json", "raw/google/*/state.json"),
        note="personal access only: your own exports (macOS/iCloud/iPhone/Google vCard, Google or "
        "Outlook CSV) and, optionally, your own Google app (Desktop OAuth client of "
        "tools/google_oauth.py) with the single scope contacts.readonly, the people/me context, "
        "READ_SOURCE_TYPE_CONTACT only; login in the Keychain sbk-gcontacts/<label>. Writes the "
        "contacts:import:<label> / contacts:google:<label> rows of contacts/contacts.parquet (the "
        "address-book slot read by xs-l1-contacts-enrich) and then runs that kernel step itself. "
        "Google is incremental with the People API sync token (7-day life, then a full read). "
        "Tested with synthetic files and a mocked People API only",
    ),
    Sorgente(
        "slack",
        "channels and direct messages",
        "continua",
        "comunicazione",
        3,
        come_si_aggiorna="tools/slack/sl-l0-channel-index.py && tools/slack/sl-l0-download.py",
        l1="tools/slack/sl-l1-enrich.py",
        note=_qui(
            "slack",
            "note",
            "the workspace your personal Slack app is installed in, read with your user token: the channels you are in, your DMs and group DMs. DMs run with tools/slack/sl-l0-download-dm.py",
        ),
    ),
    Sorgente(
        "whatsapp",
        "your chats, exported from the phone",
        "a_richiesta",
        "comunicazione",
        30,
        come_si_aggiorna="tools/whatsapp/wa-l0l3-full.py --skip-analysis  # chat exports (.zip/.txt) "
        "from whatsapp/raw, other folders with --zip-dir; a bulk text export: "
        "tools/whatsapp/wa-l0-import-history.py --text-dir <folder>",
        l1="tools/whatsapp/wa-l1-enrich.py",
        note=_qui(
            "whatsapp",
            "note",
            "on request: you export the chats from your phone (iPhone or Android, Export chat) and SBK imports the files. That bulk export then import is the path the author uses and tested. Live reading of WhatsApp is not set up, so nothing arrives on its own: the 30 days are only a reminder to export again. The extras that pull documents and photos out of the chats are not set up or tested by the author and run only with xs-pipeline-run.py --ingest --whatsapp-extras",
        ),
        dato_in=("_ricevute-import.jsonl",),
    ),
    Sorgente(
        "telegram",
        "your Telegram chats, exported from Telegram Desktop",
        "a_richiesta",
        "comunicazione",
        30,
        come_si_aggiorna="tools/telegram/tg-l0-import.py <export folder>  # with no folder: "
        "<data root>/telegram/exports/",
        l1="tools/telegram/tg-l1-enrich.py",
        dato_in=("raw/state.json", "raw/chats/*.json"),
        note="on request: you export your data from Telegram Desktop (Settings > Advanced > Export "
        "Telegram data, format Machine-readable JSON) and SBK imports result.json from a local "
        "folder. No Telegram login, no API id, nothing sent anywhere. Personal chats and private "
        "groups by default (telegram.chat_types); groups carry the other members' messages only if "
        "the export was made with 'Only my messages' unticked (Telegram ticks it by default, and "
        "groups you left always hold only your messages). Merged by message id, an export already "
        "imported is skipped. Writes the generic intake contract (plugin-contacts / "
        "plugin-interactions, read by tools/cross-source/plugin_intake.py): the people you chat "
        "with (phone from the export's contacts list) reach the contact merge and the person "
        "facts; one interaction per chat and day (kind=message, status done) and one per promise "
        "found in a message (open for telegram.promise_open_days, then closed). The 30 days are "
        "only a reminder to export again. Tested with hand-made exports only",
    ),
    Sorgente(
        "attio",
        "the CRM: companies, deals, notes, recordings",
        "continua",
        "lavoro",
        7,
        come_si_aggiorna="tools/attio/at-l0-download.py",
        l1="tools/attio/at-l1-enrich.py",
        note=_qui(
            "attio",
            "note",
            "supports multiple workspaces, each in its own folder (attio/ for the primary one, attio-<label>/ for each one in attio.extra_workspaces). Recorded calls are stored one file per recording, with an inventory in call-recordings.parquet and a receipt in _coverage.json; L1 and L3 read every configured workspace",
        ),
    ),
    Sorgente(
        "hubspot",
        "your HubSpot CRM: contacts, companies, deals, notes and tasks",
        "continua",
        "lavoro",
        7,
        come_si_aggiorna="tools/hubspot/hs-l0-download.py",
        l1="tools/hubspot/hs-l1-enrich.py",
        dato_in=("state.json", "raw/*.json"),
        note="personal access only: your own user-level OAuth app (developer platform 2026.09, "
        "isUserLevel true, private distribution) built from tools/hubspot/hubspot-project and "
        "installed by you with hs-l0-auth.py; HubSpot limits its token to what your user can see, "
        "and a token reported as account-level is refused. Read-only scopes. By default only the "
        "records you own (hubspot.only_mine). Writes the generic intake (plugin-contacts / "
        "plugin-interactions, read by tools/cross-source/plugin_intake.py): deals as kind record "
        "with due = close date and status open|done|closed, notes as message, tasks as issue with "
        "due and status open|done; due dates only on items you own. Incremental per object type "
        "on the modified date minus hubspot.overlap_hours. Tested with a mocked API only",
    ),
    Sorgente(
        "pipedrive",
        "the CRM: organizations, persons, deals, activities and notes you can see",
        "continua",
        "lavoro",
        7,
        come_si_aggiorna="tools/pipedrive/pd-l0-download.py",
        l1="tools/pipedrive/pd-l1-enrich.py",
        dato_in=("state.json", "raw/*.json"),
        note="personal access only: your own personal API token (Settings, Personal preferences, "
        "API), or a private OAuth app you register yourself with read-only scopes; GET calls only. "
        "An admin can turn off API use for your permission set. Every call spends the company's "
        "shared daily API budget: max_requests_per_run caps one run. Incremental by update_time "
        "(one hour of overlap); deleted deals of the last 30 days are dropped, other deletions "
        "only with --full. Writes the generic intake contract (plugin-contacts / "
        "plugin-interactions): deals as record with status, activities with due date and done "
        "status, notes as record; scope 'mine' by default. Tested with a mocked API only",
    ),
    Sorgente(
        "gdrive",
        "the documents on Drive",
        "continua",
        "lavoro",
        7,
        come_si_aggiorna="tools/gdrive/gd-l0-download.py --mode full-sync",
        l1="tools/gdrive/gd-l1-enrich.py",
        note=_NOTA_DRIVE,
    ),
    Sorgente(
        "plaud",
        "the recorder's recordings",
        "continua",
        "comunicazione",
        7,
        come_si_aggiorna="tools/plaud/pl-l0-download.py",
        l1="tools/plaud/pl-l1-enrich.py",
    ),
    Sorgente(
        "tactiq",
        "call transcripts",
        "continua",
        "comunicazione",
        14,
        come_si_aggiorna="tools/tactiq/tq-l0-download.py",
        l1="tools/tactiq/tq-l1-enrich.py",
        note=F(
            "fallback di Attio per le trascrizioni: Attio ha la precedenza. Anche i meeting "
            f"condivisi con {T.it.nome} (default dal 27/09/2026)",
            "transcript fallback behind Attio, which takes precedence; also covers meetings shared with the account",
        ),
    ),
    Sorgente(
        "zoom",
        "your Zoom meetings: participants and cloud-recording transcripts",
        "continua",
        "comunicazione",
        7,
        come_si_aggiorna="tools/zoom/zm-l0-download.py",
        l1="tools/zoom/zm-l1-enrich.py",
        dato_in=("raw/state.json", "raw/meetings/*.json"),
        note="personal access only: your own user-managed Zoom app with PKCE, user-level scopes, "
        "the `me` context. Reads meetings you host that have a cloud recording (Pro plan or "
        "higher), their participant lists and the audio-transcript VTT; --include-unrecorded adds "
        "past scheduled meetings without a recording. Writes the generic intake contract "
        "(plugin-contacts / plugin-interactions, read by tools/cross-source/plugin_intake.py): "
        "people reach the contact merge and the person facts; meetings are written as done, so "
        "they are never commitments, and the transcript text is not read by the kernel yet. "
        "Incremental on the last completed day minus zoom.overlap_days. Tested with a mocked API only",
    ),
    Sorgente(
        "fireflies",
        "your Fireflies meetings: transcripts, participants, summaries and action items",
        "continua",
        "comunicazione",
        7,
        come_si_aggiorna="tools/fireflies/ff-l0-download.py",
        l1="tools/fireflies/ff-l1-enrich.py",
        dato_in=("raw/state.json", "raw/meetings/*.json"),
        note="personal access only: the API key of your own Fireflies account (Integrations -> "
        "Fireflies API), GraphQL queries only, meetings where you are organizer or participant "
        "(transcripts(user_id: <you>)) or, with only_organized, the ones you organized. Writes "
        "the generic intake contract (plugin-contacts / plugin-interactions, read by "
        "tools/cross-source/plugin_intake.py): people reach the contact merge and the person "
        "facts; meetings are written as done; action items whose owner is you are open "
        "commitments (Fireflies has no done state for them). Incremental on the last completed "
        "run minus fireflies.overlap_days; stops cleanly at the daily quota (Free 500/day). "
        "Tested with a mocked API only",
    ),
    Sorgente(
        "fathom",
        "your Fathom meetings: invitees, summaries, transcripts and action items",
        "continua",
        "comunicazione",
        7,
        come_si_aggiorna="tools/fathom/fa-l0-download.py",
        l1="tools/fathom/fa-l1-enrich.py",
        dato_in=("raw/state.json", "raw/meetings/*.json"),
        note="personal access only: your own Fathom API key (X-Api-Key), one read-only endpoint "
        "(GET /meetings). By default only the meetings you recorded (recorded_by[] = "
        "fathom.recorded_by or own_emails); --all-visible adds those shared with you or your team. "
        "Writes the generic intake contract (plugin-contacts / plugin-interactions, read by "
        "tools/cross-source/plugin_intake.py): people reach the contact merge and the person facts; "
        "meetings are written as done; an open action item assigned to you becomes a commitment. "
        "Incremental on the last completed run minus fathom.overlap_days (14). "
        "Tested with a mocked API only",
    ),
    Sorgente(
        "granola",
        "your Granola meeting notes: summaries, private notes, transcripts, attendees",
        "continua",
        "comunicazione",
        7,
        come_si_aggiorna="tools/granola/gr-l0-download.py  # free plan, the CSV export you "
        "download: tools/granola/gr-l0-import-csv.py <file.csv>",
        l1="tools/granola/gr-l1-enrich.py",
        dato_in=("raw/state.json", "raw/notes/*.json"),
        note="personal access only: a personal Granola API key (Business plan, Personal notes "
        "scope, Bearer on public-api.granola.ai/v1, GET only), or on the free plan the CSV export "
        "of your own notes imported from a local file (gr-l0-import-csv.py). Never workspace API "
        "keys or admin controls. Writes the generic intake contract (plugin-contacts / "
        "plugin-interactions, read by tools/cross-source/plugin_intake.py): attendees and "
        "calendar invitees reach the contact merge and the person facts; notes are written as "
        "done (kind=meeting, the summary, private notes and transcript in text), so they are "
        "never commitments, and the text is not read by the kernel yet. Incremental on "
        "updated_after = start of the last complete run minus granola.overlap_days. "
        "Tested with a mocked API and a hand-made CSV only",
    ),
    Sorgente(
        "notion",
        "the pages, read-only",
        "chiusa",
        "lavoro",
        perche=_qui(
            "notion",
            "perche",
            "decommissioned as a source: the downloader no longer runs and is not maintained, but pages already fetched remain and are still read.",
        ),
        l1="tools/notion/no-l1-enrich.py",
        note="deprecated source",
    ),
    Sorgente(
        "whoop",
        "sleep, recovery, strain",
        "continua",
        "personale",
        7,
        come_si_aggiorna="tools/whoop/wp-l0-download.py",
        l1="tools/whoop/wp-l1-process.py",
        note=_qui(
            "whoop",
            "note",
            "sleep, recovery and strain metrics pulled via an API token; used to correlate physiological state with what happened over time.",
        ),
    ),
    Sorgente(
        "voicememos",
        "the phone's voice memos",
        "spot",
        "personale",
        None,
        come_si_aggiorna="tools/voice-memos/vm-l0-transcribe.py",
        l1="tools/voice-memos/vm-l1-enrich.py",
        note=_qui(
            "voicememos",
            "note",
            "treated as spot: freshness in days is not meaningful, because a memo is recorded only when there is something to record.",
        ),
    ),
    Sorgente(
        "linkedin",
        "profiles and conversations",
        "a_richiesta",
        "lavoro",
        30,
        come_si_aggiorna="tools/linkedin/li-l0-import-export.py",



        dato_in=("raw/export-*.parquet",),
        l1="tools/linkedin/li-l1-enrich.py",
        note=_qui(
            "linkedin",
            "note",
            "⚠️ respect provider rate limits. The safe path goes through a CRM connector. It has a lane in the knowledge extract, but with minting of new entities disabled by default (configurable): it enriches people already known and leaves new ones out.",
        ),
    ),
    Sorgente(
        "databases",
        "people and events from your own database (SQLite, PostgreSQL, MySQL)",
        "a_richiesta",
        "lavoro",
        30,
        come_si_aggiorna="tools/databases/db-l0-download.py",
        dato_in=("raw/*.parquet", "state.json"),
        l1="tools/databases/db-l1-enrich.py",
        note="your own database, read with SELECT/WITH queries you declare in sbk.config.json "
        "(databases.sources) and a column map to the generic intake; the connection string "
        "stays in the Keychain (sbk-databases/<connection>) or in SBK_DB_URL_<NAME>. "
        "Incremental per source when it declares cursor + key. Read by the kernel through the "
        "generic intake (tools/cross-source/plugin_intake.py). PostgreSQL and MySQL need an "
        "optional driver you add yourself (uv add 'psycopg[binary]>=3.2' or "
        "uv add 'pymysql>=1.1') or the duckdb driver",
    ),
    Sorgente(
        "ai-history",
        "what you typed to AI assistants: Claude Code logs, ChatGPT, Claude.ai and Manus exports",
        "a_richiesta",
        "personale",
        30,
        come_si_aggiorna="tools/ai-history/ai-l0-claude-code.py  # your Claude Code logs; "
        "exports you downloaded: tools/ai-history/ai-l0-import-export.py <export.zip|folder>",
        dato_in=("messages.jsonl",),
        l1="tools/ai-history/ai-l3-how-you-work.py",
        note="on request, never in the full run. The two readers are local (nothing leaves "
        "the machine) and keep only what you typed, with secrets redacted. The reader of "
        "messages.jsonl is ai-l3-how-you-work.py: its step 1 is local; its step 2 sends a "
        "sample to a model only with --yes (--dry-run shows what would go) and writes your "
        "identity files in sbk/identity/, which git ignores",
    ),
    Sorgente(
        "clickup",
        "tasks: who does what, by when, and what is closed",
        "continua",
        "lavoro",
        7,
        come_si_aggiorna="tools/clickup/cu-l0-backup.py",
        l1="tools/clickup/cu-l1-enrich.py",
        note=_qui(
            "clickup",
            "note",
            "the task system. The backup feeds an L1 stage and a lane in the knowledge extract that produces `commitment` entities in the store. Supports multiple workspaces.",
        ),
    ),
    Sorgente(
        "atlassian",
        "Jira issues you created, are assigned or watch, and Confluence pages you created or edited",
        "continua",
        "lavoro",
        7,
        come_si_aggiorna="tools/atlassian/as-l0-download.py",
        l1="tools/atlassian/as-l1-enrich.py",
        dato_in=("state.json", "raw/issues.json", "raw/pages.json"),
        note="personal access only: your own Atlassian API token (with or without scopes) and the "
        "email of your account, basic auth, GET calls only, Atlassian Cloud sites only. A scoped "
        "token goes through api.atlassian.com/ex/<product>/<cloud id>. Incremental: Jira by "
        "relative JQL minutes since the last run plus one hour, Confluence by lastmodified from "
        "the day before; --full drops what no longer matches. Writes the generic intake contract "
        "(plugin-contacts / plugin-interactions): issues with due date and status open|done, "
        "pages as record. Tested with a mocked API only",
    ),
    Sorgente(
        "linear",
        "your Linear issues: assigned, created, subscribed, with status, due dates and comments",
        "continua",
        "lavoro",
        7,
        come_si_aggiorna="tools/linear/ln-l0-download.py",
        l1="tools/linear/ln-l1-enrich.py",
        dato_in=("state.json", "raw/issues.json", "raw/comments.json"),
        note="personal access only: your own personal API key (Settings > Account > Security & "
        "Access, Read permission is enough), one workspace per key; admins can turn member keys "
        "off. GraphQL queries only, mutations refused in the client. Writes the generic intake "
        "(plugin-contacts / plugin-interactions, read by tools/cross-source/plugin_intake.py): "
        "issues as kind issue with owner_role assignee|author|other, status open|done|cancelled|"
        "closed, due only when the issue is yours; comments as message, done. Incremental on "
        "updatedAt minus linear.overlap_hours; open issues that left your filter are re-read by "
        "id. Tested with a mocked API only",
    ),
    Sorgente(
        "personio",
        "the personnel records",
        "periodica",
        "lavoro",





        7,
        come_si_aggiorna="tools/personio/pe-l0-download.py",
        l1="tools/personio/pe-l1-enrich.py",
        stadi_l1=(("personio_assenze", "tools/personio/pe-l2-absences-daily.py"),),
        note=(
            "an organisation HR source: its credentials need Personio admin rights, so it is "
            "for a company that gives you them, not a personal app. It changes when someone "
            "joins or leaves. Downloads several targets (people records, absences in days and "
            "in hours, balances, contract history, documents, compensation, org chart); "
            "attendance records are not included"
        ),
    ),
    Sorgente(
        "docusign",
        "signed contracts",
        "periodica",
        "lavoro",
        30,


        come_si_aggiorna="tools/docusign/ds-l0-api.py",
        l1="tools/docusign/ds-l1-enrich.py",

        stadi_l1=(("docusign_pdf", "tools/docusign/ds-l1-pdf.py"),),
        note=_qui(
            "docusign",
            "note",
            "a contracts source: it changes when something is signed. Fetched via API for the primary account; related accounts share the same integration key but require their own user's consent. Freemium accounts have no API access",
        ),
    ),
]



# Closed sources: known to the code but not run. Each says where its data goes instead.
_CHIUSE = [
    Sorgente(
        "chatgpt",
        "ChatGPT conversations (older reader)",
        "chiusa",
        "lavoro",
        perche=_qui(
            "chatgpt",
            "perche",
            "replaced by the ai-history source, which imports your ChatGPT export.",
        ),
        note="tools/chatgpt/cg-l1-enrich.py still classifies a conversations.json you put in "
        "<data root>/chatgpt/; to run it, move this entry into the active list",
    ),
    Sorgente(
        "manus",
        "analyses made with Manus",
        "chiusa",
        "lavoro",
        perche="not a pipeline source: import your Manus export through the ai-history source.",
    ),
]







_INVENTARIO = [
    Sorgente(
        "github",
        "repositories (list, top-level folders, README), the people you work with, your issues, "
        "pull requests and reviews",
        "periodica",
        "inventario",
        7,
        come_si_aggiorna="tools/github/gh-l0-download.py  # inventory only: "
        "tools/github/gh-l0-inventory.py",
        l1="tools/cross-source/xs-l1-inventario.py",
        stadi_l1=(("github_intake", "tools/github/gh-l1-enrich.py"),),
        dato_in=("repos.json", "state.json"),
        note=_qui(
            "github",
            "note",
            "personal access only: your own fine-grained or classic personal access token, GET calls only. Inventory: not every file, the list plus top-level folders and README (github.trees or --trees), incremental on `pushed_at`. Work: issues and PRs where you are author or assignee, open PRs where your review is requested by name, PRs you reviewed, searched from the last run minus one day; collaborators only of repositories where you can push. gh-l1-enrich.py writes the generic intake contract (plugin-contacts / plugin-interactions). Tested with a mocked API only",
        ),
    ),
    Sorgente(
        "gsc",
        "Search Console: whether anyone reaches the sites, and what they searched for",
        "periodica",
        "inventario",
        30,
        come_si_aggiorna="tools/gsc/gs-l0-inventory.py",
        l1="tools/cross-source/xs-l1-inventario.py",
        note=_qui(
            "gsc",
            "note",
            "the verified properties. ⚠️ the data lags by two to three days: the window stops a few days back, otherwise the most recent days look like a drop.",
        ),
    ),
    Sorgente(
        "analytics",
        "GA4: what visitors do on the sites, not just how many arrive",
        "periodica",
        "inventario",
        30,
        come_si_aggiorna="tools/analytics/ga-l0-inventory.py",
        l1="tools/cross-source/xs-l1-inventario.py",
        note=_qui(
            "analytics",
            "note",
            "⚠️ covers only the properties that carry a GA4 tag, fewer than Search Console. The gap matters: coverage questions go to GSC, GA4 only counts where a tag was installed.",
        ),
    ),
]


# Sources you plan to connect but have no script for yet: add a Sorgente(..., "da_costruire", ...)
# here and the pipeline dry run lists it as "declared but never built". Empty in a fresh install.
_DA_COSTRUIRE: list[Sorgente] = []

SORGENTI: dict[str, Sorgente] = {s.id: s for s in (*_VIVE, *_INVENTARIO, *_CHIUSE, *_DA_COSTRUIRE)}











_DA_SOLE_P5: tuple[str, ...] = (
    "calendar",
    "email",
    "personio",
    "whoop",
    "plaud",
    "tactiq",
    "docusign",
    "github",
    "gsc",
    "analytics",
)




_CONTROLLI_P5: dict[str, tuple[Controllo, Frequenza]] = {
    "calendar": (Controllo("calendario", ("calendar",)), Frequenza(15, 5)),
    "slack": (Controllo("slack", ("slack-canali", "slack-dm")), Frequenza(15, 10)),
}
for _sid in {*_DA_SOLE_P5, *_CONTROLLI_P5}:
    _c, _f = _CONTROLLI_P5.get(_sid, (None, None))
    SORGENTI[_sid] = replace(
        SORGENTI[_sid], da_sola=_sid in _DA_SOLE_P5, controllo=_c, frequenza=_f
    )
del _sid, _c, _f





CARTELLA_L0_DIVERSA: dict[str, str] = {
    "email": "emails",
    "calendar": "calendars",
    "voicememos": "voice-memos",
}


def cartella_l0(sorgente_id: str) -> str:
    ""
    base = sorgente_di(sorgente_id)
    return CARTELLA_L0_DIVERSA.get(base, base)










_DATO_E_RISCARICO: dict[str, tuple[tuple[str, ...] | None, str, str]] = {




    "email": (
        (
            "*/messages.parquet",
        ),
        "cambiati",
        "",
    ),
    "calendar": (
        ("*/events.parquet", "*/cancellati.parquet"),
        "cambiati",
        "dato_in: the events and the deleted ones of each mailbox; calendari.json, sync-tokens.json and stato-giro.json are "
        "run state and made it look fresh",
    ),
    "slack": (("conversations/**/*.json", "dm/**/*.json"), "finestra 30 giorni", ""),
    "whatsapp": (None, "mai", ""),
    "attio": (("*.parquet", "*-raw.json", "transcripts/*.json", "audio/*.m4a"), "inventario", ""),
    "gdrive": (("*/**/*",), "cambiati", ""),
    "plaud": (
        ("raw/*.json", "raw/*.txt"),
        "cambiati",
        "dato_in: the recordings downloaded into raw/; quadro/ belongs to the Audio zone and processed/ to the reading",
    ),
    "tactiq": (("raw/*.json", "raw/*.txt"), "mai", ""),


    "whoop": (("raw/*.json",), "finestra 30 giorni", ""),
    "voicememos": (("*.m4a", "sistema/*.m4a", "sistema/*.qta", "transcripts/*.json"), "mai", ""),
    "linkedin": (None, "mai", ""),
    "clickup": (("backup*/spaces/**/*.json", "backup*/docs/*.json"), "cambiati", ""),
    "personio": (("*.json",), "inventario", ""),


    "docusign": (
        ("contracts-metadata.json", "raw/*.json", "pdf/*.pdf"),
        "cambiati e intero una volta al giorno",
        "",
    ),
    "github": (("repos.json", "alberi/*.json"), "inventario", ""),
    "gsc": (("property.json", "performance/*.json"), "finestra 28 giorni", ""),
    "analytics": (("property.json", "performance/*.json"), "finestra 28 giorni", ""),
}
for _sid, (_dato, _ris, _perche) in _DATO_E_RISCARICO.items():
    _s = SORGENTI[_sid]
    SORGENTI[_sid] = replace(
        _s,
        dato_in=_s.dato_in if _dato is None else _dato,
        riscarico=_ris,
        note=_s.note or _perche,
    )
del _sid, _dato, _ris, _perche, _s




RISCARICO_VALIDO = (
    r"mai|cambiati|cambiati e intero una volta al giorno|inventario|finestra \d+ giorni"
)


def finestra_giorni(s: Sorgente) -> int | None:
    ""
    import re

    m = re.fullmatch(r"finestra (\d+) giorni", s.riscarico)
    return int(m.group(1)) if m else None








TETTO_FINESTRA_ALLARGATA: dict[str, int] = {"whoop": 60}


def tetto_finestra_allargata(sorgente_id: str) -> int | None:
    ""
    return TETTO_FINESTRA_ALLARGATA.get(sorgente_id)


def controlla_dichiarazioni(registro: dict[str, Sorgente] | None = None) -> list[str]:
    ""





    import os
    import re
    import sys




    if os.path.join(os.path.dirname(os.path.abspath(__file__)), "secondbrain") not in sys.path:
        sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "secondbrain"))
    from sb_lingua import F

    reg = SORGENTI if registro is None else registro
    problemi = []
    for sid, s in reg.items():
        if s.natura in ("chiusa", "da_costruire"):
            continue
        if not s.dato_in:
            problemi.append(
                F(
                    f"{sid}: sorgente viva senza dato_in (dove sta il dato vero, dentro la cartella L0)",
                    f"{sid}: live source without dato_in (where the real data is, inside the L0 folder)",
                )
            )
        if not re.fullmatch(RISCARICO_VALIDO, s.riscarico or ""):
            problemi.append(
                F(
                    f"{sid}: riscarico {s.riscarico!r} non valido (mai, cambiati, cambiati e intero una volta al giorno, "
                    "inventario, finestra N giorni)",
                    f"{sid}: riscarico {s.riscarico!r} not valid (mai, cambiati, cambiati e intero una volta al giorno, "
                    "inventario, finestra N giorni)",
                )
            )


    for sid, tetto in TETTO_FINESTRA_ALLARGATA.items():
        s = reg.get(sid)
        if s is None:
            continue
        giorni = finestra_giorni(s)
        if giorni is None:
            problemi.append(
                F(
                    f"{sid}: tetto della finestra allargata {tetto} ma la sorgente non dichiara una finestra",
                    f"{sid}: widened window cap {tetto} but the source does not declare a window",
                )
            )
        elif not isinstance(tetto, int) or tetto <= giorni:
            problemi.append(
                F(
                    f"{sid}: tetto della finestra allargata {tetto!r} non piu' largo della finestra di {giorni} giorni",
                    f"{sid}: widened window cap {tetto!r} not wider than the {giorni}-day window",
                )
            )
    return problemi


def file_del_dato(radice, modelli) -> list:
    ""




    from pathlib import Path

    radice = Path(radice)
    if not radice.exists():
        return []
    visti = {}
    for m in modelli:
        for f in radice.glob(m):
            parti = f.relative_to(radice).parts
            if any(x.startswith(".") or x == "processed" for x in parti[:-1]) or parti[
                -1
            ].startswith("."):
                continue
            if f.is_file():
                visti[str(f)] = f
    return list(visti.values())


def data_dello_scarico(percorso, derivati=()) -> float:
    ""








    import os
    from pathlib import Path

    p = Path(percorso)
    fuori = {str(Path(d)) for d in derivati}
    try:
        if not p.is_dir():
            return p.stat().st_mtime
    except OSError:
        return 0.0
    ultima = 0.0
    try:
        with os.scandir(p) as voci:
            for e in voci:
                if e.name.startswith(".") or e.path in fuori:
                    continue
                try:
                    ultima = max(ultima, e.stat().st_mtime)
                except OSError:
                    continue
    except OSError:
        return 0.0
    return ultima


def da_sole() -> frozenset[str]:
    ""
    return frozenset(k for k, v in SORGENTI.items() if v.da_sola)


def con_controllo() -> dict[str, Sorgente]:
    ""
    return {k: v for k, v in attive().items() if v.controllo and v.frequenza}


def attive() -> dict[str, Sorgente]:
    ""
    return {k: v for k, v in SORGENTI.items() if v.natura not in ("chiusa", "da_costruire")}


def chiuse() -> dict[str, Sorgente]:
    return {k: v for k, v in SORGENTI.items() if v.natura == "chiusa"}


def da_costruire() -> dict[str, Sorgente]:
    return {k: v for k, v in SORGENTI.items() if v.natura == "da_costruire"}




STADI_L1: dict[str, str] = {
    stadio: sid for sid, s in SORGENTI.items() for stadio, _script in s.stadi_l1
}


def sorgente_di(id_o_stadio: str) -> str:
    ""




    return STADI_L1.get(id_o_stadio, id_o_stadio)











DATO_DEI_LETTORI: dict[str, tuple[tuple[str, ...], str]] = {
    "email": (
        ("*/messages.parquet",),
        "one mailbox per folder; filtered-messages.parquet at the top is a stale derivative",
    ),
    "email_allegati": (
        ("*/allegati/indice.parquet",),
        "the attachment index for each mailbox, written by em-l0-allegati.py",
    ),
}


def dato_di(id_o_stadio: str) -> tuple[str, ...]:
    ""
    if id_o_stadio in DATO_DEI_LETTORI:
        return DATO_DEI_LETTORI[id_o_stadio][0]
    s = SORGENTI.get(sorgente_di(id_o_stadio))
    return s.dato_in if s else ()


def giudizio(sorgente_id: str, giorni: float | None) -> tuple[str, str]:
    ""




    import os
    import sys


    if os.path.join(os.path.dirname(os.path.abspath(__file__)), "secondbrain") not in sys.path:
        sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "secondbrain"))
    from sb_lingua import F

    s = SORGENTI.get(sorgente_di(sorgente_id))
    if s is None:
        return "ignota", (
            F(
                f"{sorgente_id}: non e' nel registro delle sorgenti. "
                "O e' nuova e va dichiarata in `tools/sorgenti.py`, o non dovrebbe esserci.",
                f"{sorgente_id}: not in the sources register. "
                "Either it is new and must be declared in `tools/sorgenti.py`, or it should not be there.",
            )
        )
    if s.natura == "chiusa":
        quando_it = f" il {s.chiusa_il}" if s.chiusa_il else ""
        quando_en = f" on {s.chiusa_il}" if s.chiusa_il else ""
        return "chiusa", F(
            f"{sorgente_id}: chiusa{quando_it} — {s.perche.split('.')[0]}.",
            f"{sorgente_id}: closed{quando_en} — {s.perche.split('.')[0]}.",
        )
    if s.natura == "da_costruire":
        return "da_costruire", F(
            f"{sorgente_id}: dichiarata ma mai costruita — {s.cosa_e}.",
            f"{sorgente_id}: declared but never built — {s.cosa_e}.",
        )
    if s.natura == "spot":

        eta = (
            F(f"{giorni:.1f} giorni", f"{giorni:.1f} days")
            if giorni is not None
            else F("eta' non misurabile", "age not measurable")
        )
        return "ok", F(
            f"{sorgente_id}: spot, {eta} — per questa sorgente i giorni non contano.",
            f"{sorgente_id}: spot, {eta} — days do not matter for this source.",
        )
    if giorni is None:
        return "ignota", F(
            f"{sorgente_id}: eta' non misurabile.", f"{sorgente_id}: age not measurable."
        )
    soglia = s.ritmo_giorni or 7
    if giorni > soglia:
        return "attenzione", (
            F(
                f"{sorgente_id}: {giorni:.0f} giorni senza dato nuovo, e per una sorgente "
                f"{s.natura} il silenzio smette di essere normale dopo {soglia}.",
                f"{sorgente_id}: {giorni:.0f} days without new data, and for a "
                f"{s.natura} source the silence stops being normal after {soglia}.",
            )
        )
    return "ok", F(f"{sorgente_id}: {giorni:.1f} giorni.", f"{sorgente_id}: {giorni:.1f} days.")


__all__ = [
    "CARTELLA_L0_DIVERSA",
    "RISCARICO_VALIDO",
    "SORGENTI",
    "STADI_L1",
    "Controllo",
    "Frequenza",
    "Sorgente",
    "attive",
    "cartella_l0",
    "chiuse",
    "con_controllo",
    "controlla_dichiarazioni",
    "da_costruire",
    "da_sole",
    "file_del_dato",
    "finestra_giorni",
    "giudizio",
    "sorgente_di",
]

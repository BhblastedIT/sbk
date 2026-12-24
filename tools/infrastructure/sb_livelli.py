#!/usr/bin/env python3
"""Backup level of every file in the data root, and the rule that gives it."""




































from __future__ import annotations

import argparse
import json
import os
import re
import stat as st
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path

HOME = Path.home()


_RADICE_REPO = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.environ.get("SBK_DATA_ROOT", HOME / ".sbk-data"))
WORK = DATA_ROOT / "work"
STATO = DATA_ROOT / "state" / "backup"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dati_propri  # noqa: E402





_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402
from titolare import T  # noqa: E402


REGISTRO_PLACE = dati_propri.percorso("sb_place_registry.json")
REGISTRO_SORGENTI = Path(__file__).resolve().parents[1] / "sorgenti.py"
# the repo is wherever you cloned it, found from where this file sits (tools/infrastructure/)
REPO = Path(__file__).resolve().parents[2]
# Claude Code's folder; CLAUDE_CONFIG_DIR moves it
CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude").expanduser()

_TITOLARE = "the owner"




MOTIVO_SOLO_PACKAGE = F(
    "cartella col solo package.json o next.config, senza .git",
    "folder with only package.json or next.config, without .git",
)
MOTIVO_POCHI = F("repo senza remoto con pochi commit", "repo without a remote with few commits")
MOTIVO_BUILD = F("cartella di build tolta per nome", "build folder removed by name")






PERIMETRO: dict = {
    "versione": "solo-non-online-1",
    "da": None,
    "motivi": [MOTIVO_SOLO_PACKAGE, MOTIVO_POCHI, MOTIVO_BUILD],
}

MIB = 2**20
GIB = 2**30
GIORNO = 86400
APERTO_GIORNI = 7
ROSSO_RADICE_ORE = 72

PROVVISORIA_L1 = 1 * GIB
PROVVISORIA_ROSSO = 10 * GIB


@dataclass(frozen=True)
class Esito:
    livello: int
    regola: str
    solo_usb: bool = False
    delicato: bool = False



    abbassabile: bool = False

    copia: bool = False



DIR_BUILD_SEMPRE = frozenset(
    {".build", "DerivedData", ".svelte-kit", ".parcel-cache", ".output", ".astro", "ModuleCache"}
)

DIR_ESCLUSE = (
    frozenset(
        {
            "node_modules",
            ".venv",
            ".next",
            ".turbo",
            "__pycache__",
            ".backup",
            "pgdata",
            "dist",
            "__MACOSX",
            "secrets",
        }
    )
    | DIR_BUILD_SEMPRE
)



DIR_ESCLUSE_PRIMA = DIR_ESCLUSE - DIR_BUILD_SEMPRE




DIR_BUILD_SE_IGNORATE = frozenset({"build", "out", "target", "coverage"})
FILE_ESCLUSI = frozenset({".DS_Store"})
SUFFISSI_ESCLUSI = (".tmp", ".lock", ".parziale")



CARTELLE_ILLEGGIBILI: list[str] = []


def _cartella_illeggibile(e: OSError) -> None:
    ""
    if not isinstance(e, FileNotFoundError):
        CARTELLE_ILLEGGIBILI.append(str(getattr(e, "filename", "") or e))










BANCO_PARTI_MIN = 4


def banchi_ricostruibili() -> tuple[Path, ...]:
    ""

    voci = dati_propri.carica("sb_livelli", "BANCHI_RICOSTRUIBILI", [], facoltativa=True)
    out: list[Path] = []
    for v in voci if isinstance(voci, list) else []:
        if not isinstance(v, str) or not v.strip():
            continue
        p = Path(v.strip())
        if p.is_absolute() or ".." in p.parts or len(p.parts) < BANCO_PARTI_MIN:
            continue
        if p.parts[0] != "work":
            continue
        out.append(DATA_ROOT / p)
    return tuple(out)


def illeggibile_atteso(percorso: Path, modo: int, banchi: tuple[Path, ...]) -> bool:
    ""


    if not banchi or not st.S_ISREG(modo):
        return False
    if modo & (st.S_IRUSR | st.S_IRGRP | st.S_IROTH):
        return False
    p = Path(percorso)
    return any(_dentro(p, b) for b in banchi)







PASSO_OGNI = 500
_PASSO: list = [None, 0]


def _passo(n: int = 1, subito: bool = False) -> None:
    ""

    richiamo = _PASSO[0]
    if richiamo is None:
        return
    _PASSO[1] += n
    if not subito and _PASSO[1] < PASSO_OGNI:
        return
    _PASSO[1] = 0
    try:
        richiamo()

    except Exception:  # noqa: BLE001
        pass






_CARTELLA_LEGALE = "legal"
_MOTIVO_LEGALE = F("documenti legali", "legal documents")


RADICI: dict[str, tuple[int | str, str, bool, bool]] = {

    "knowledge": (
        1,
        F(
            "il KB: fatti pagati e decisioni di fusione, non si ricostruisce",
            "the KB: paid facts and merge decisions, not reconstructible",
        ),
        False,
        False,
    ),
    "docs": (
        1,
        F(
            "documenti consegnati, git locale senza remoto",
            "delivered documents, local git without remote",
        ),
        False,
        False,
    ),
    "enriched": (
        1,
        F(
            "decisioni di risoluzione delle entita' (anche manuali)",
            "entity resolution decisions (including manual)",
        ),
        False,
        False,
    ),
    "rq": (
        1,
        F(
            "scelte e configurazioni di punteggio; events.db e' derivato ma piccolo",
            "scoring choices and configs; events.db is derived but small",
        ),
        False,
        False,
    ),
    "l3": (
        "l3",
        F(
            "risposte pagate in nlp/ (L1), il resto derivato (L2), vectordb fuori",
            "paid responses in nlp/ (L1), the rest derived (L2), vectordb excluded",
        ),
        False,
        False,
    ),
    "manual-ingestion": (1, F("fatti inseriti a mano", "facts entered by hand"), False, False),
    "meetings": (
        1,
        F(
            "riassunti fatti con l'API, si rifanno solo ripagando",
            "summaries made with the API, redone only by paying again",
        ),
        False,
        False,
    ),
    "person-context": (
        1,
        F("contesto per persona fatto con un modello", "per-person context made with a model"),
        False,
        False,
    ),
    "commitments": (
        1,
        F(
            "consolidamento degli impegni con un modello",
            "consolidation of commitments with a model",
        ),
        False,
        False,
    ),
    "system": (1, F("registro della spesa API", "API spend log"), False, False),
    "jobs": (1, F("esiti dei lavori", "job results"), False, False),
    "security": (1, F("registro delle iniezioni", "injections log"), False, False),
    "chat-uploads": (
        1,
        F(f"file caricati {T.it.da} nella chat", f"files uploaded to the chat by {T.en.nome}"),
        False,
        False,
    ),
    "content": (1, F("idee e testi", "ideas and texts"), False, False),
    "common": (1, F("configurazioni condivise", "shared configurations"), False, False),
    "conversations": (1, F("indici delle conversazioni", "conversation indexes"), False, False),
    "decisions": (1, F("decisioni", "decisions"), False, False),
    "signals": (1, F("segnali", "signals"), False, False),
    "insights": (1, F("analisi", "analyses"), False, False),
    "entity-triage": (1, F("triage delle entita'", "entity triage"), False, False),
    "scripts": (1, F("script fuori da git", "scripts outside git"), False, False),
    "alerts": (
        1,
        F(
            "storico piccolo, si rigenera solo com'e' oggi",
            "small history, regenerated only as it is today",
        ),
        False,
        False,
    ),
    "briefs": (1, F("storico piccolo", "small history"), False, False),
    "briefings": (1, F("storico piccolo", "small history"), False, False),
    "state": (
        1,
        F(
            "stato del backup e dei follow-up, assegnazioni dei progetti",
            "backup and follow-up state, project assignments",
        ),
        False,
        False,
    ),

    "whatsapp": (
        1,
        F(
            "export e database dell'iPhone, solo dal telefono",
            "iPhone export and database, only from the phone",
        ),
        True,
        False,
    ),
    "contacts": (
        1,
        F("rubrica e media del telefono", "address book and media from the phone"),
        True,
        False,
    ),
    "voice-memos": (1, F("memo vocali del telefono", "voice memos from the phone"), True, False),
    "clinical": (
        1,
        F(
            f"dati sanitari: fuori dal Mac solo cifrati e solo sul disco (regola {T.it.di})",
            f"health data: off the Mac only encrypted and only on the disk ({T.en.di} rule)",
        ),
        True,
        True,
    ),
    _CARTELLA_LEGALE: (1, _MOTIVO_LEGALE, True, False),
    "chatgpt": (
        1,
        F("sorgente chiusa, non si riscarica", "closed source, not re-downloadable"),
        False,
        False,
    ),
    "manus": (1, F("sorgente chiusa", "closed source"), False, False),
    "linkedin": (
        1,
        F("scraping vietato, solo export manuale", "scraping forbidden, manual export only"),
        True,
        False,
    ),
    "attio": (
        1,
        F(
            "coda unica: registrazioni cancellate in Attio esistono solo qui",
            "sole copy: recordings deleted in Attio exist only here",
        ),
        True,
        False,
    ),
    "slack": (
        1,
        F(
            "coda unica: i workspace gratuiti perdono lo storico oltre l'anno",
            "sole copy: free workspaces lose history beyond a year",
        ),
        True,
        False,
    ),
    "docusign": (
        1,
        F(
            "coda unica: buste che l'API non restituisce",
            "sole copy: envelopes the API does not return",
        ),
        True,
        False,
    ),
    "plaud": (
        1,
        F(
            "registri costruiti qui (voci, impronte), piccoli",
            "registries built here (voices, fingerprints), small",
        ),
        True,
        False,
    ),


    "audio": (
        1,
        f"links between recordings and choices of {_TITOLARE}, files added by {_TITOLARE}: born here",
        True,
        False,
    ),

    "video-analyses": (3, F("analisi di un video", "analysis of a video"), False, False),

    "gdrive": (
        2,
        F(
            "si riscarica (ma i file cancellati sul Drive dopo il download restano solo qui)",
            "re-downloadable (but files deleted on the Drive after download remain only here)",
        ),
        False,
        False,
    ),
    "emails": (
        2,
        F(
            "si riscarica (downloader additivo: i messaggi cancellati sul server restano qui)",
            "re-downloadable (additive downloader: messages deleted on the server remain here)",
        ),
        True,
        False,
    ),
    "tactiq": (
        2,
        F("si riscarica, accesso fragile", "re-downloadable, fragile access"),
        True,
        False,
    ),
    "clickup": (
        2,
        F(
            "si riscarica (le task cancellate restano qui)",
            "re-downloadable (deleted tasks remain here)",
        ),
        False,
        False,
    ),

    "attivita": (
        1,
        F(
            f"le task {T.it.di}, nate qui: non si riscaricano da nessuna parte",
            f"{T.en.di} tasks, born here: not re-downloadable from anywhere",
        ),
        True,
        False,
    ),


    "progetti": (
        1,
        F(
            f"il registro dei progetti, parole {T.it.di} e letture datate: nati qui, non si riscaricano",
            f"the projects register, {T.en.di} words and dated readings: born here, not re-downloadable",
        ),
        True,
        False,
    ),
    "notion": (
        1,
        F("sorgente chiusa, non si riscarica", "closed source, not re-downloadable"),
        False,
        False,
    ),
    "personio": (
        2,
        F("si riscarica (contiene retribuzioni)", "re-downloadable (contains salaries)"),
        True,
        False,
    ),
    "calendars": (2, F("si riscarica", "re-downloadable"), False, False),
    "lemlist": (
        2,
        F(
            "si riscarica dal team lemlist in sola lettura (lead e attività: dati di persone)",
            "re-downloaded from the lemlist team read-only (leads and activities: personal data)",
        ),
        True,
        False,
    ),


    "task_manager": (
        2,
        F(
            "si riscarica dal task manager aziendale in sola lettura (task e persone del team)",
            "re-downloaded from the company task manager read-only (tasks and people of the team)",
        ),
        True,
        False,
    ),
    "whoop": (2, F("si riscarica", "re-downloadable"), True, False),
    "github": (2, F("inventario", "inventory"), False, False),
    "gsc": (2, F("inventario", "inventory"), False, False),
    "analytics": (2, F("inventario", "inventory"), False, False),
    "anthropic": (2, F("export dalla console", "export from the console"), False, False),
    "exports": (2, F("derivati L2, gratis", "L2 derivatives, free"), False, False),
    "cross-source": (2, F("derivati, gratis", "derivatives, free"), False, False),
    "inventory": (2, F("derivati", "derivatives"), False, False),
    "l1-checkpoints": (
        2,
        F(
            "watermark: senza, il giro dopo e' completo",
            "watermark: without it, the next run is full",
        ),
        False,
        False,
    ),

    "backups-knowledge": (
        3,
        "KB tars before the re-read (brain copy of xs-l0-refresh), read by sb-kb-ripara",
        False,
        False,
    ),
    "backups-compaction": (
        3,
        F(
            "tar del KB prima della compattazione, letti da sb-kb-ripara",
            "KB tar before the compaction, read by sb-kb-ripara",
        ),
        False,
        False,
    ),
    "backups-reanchor": (
        3,
        F(
            "tar del KB prima del riancoraggio, letti da sb-kb-ripara",
            "KB tar before the re-anchoring, read by sb-kb-ripara",
        ),
        False,
        False,
    ),

    "cache": (4, F("indici di comodo, gratis", "convenience indexes, free"), False, False),
    "logs": (4, F("effimeri", "ephemeral"), False, False),
    "events": (4, F("effimeri", "ephemeral"), False, False),
    "locks": (4, "lock", False, False),
    ".locks": (4, "lock", False, False),
    "runtime": (4, "lease", False, False),
    "tmp-ignore": (4, F("temporanei", "temporary"), False, False),
    "browser": (
        4,
        F(
            "sessioni dei browser: si rifanno col login, mai fuori dal Mac (E3)",
            "browser sessions: redone with login, never off the Mac",
        ),
        True,
        False,
    ),
    "apple-health": (1, "health data from the phone", True, False),
    "investments": (1, "investment documents", True, False),
    "noise-audit": (1, "noise audit", False, False),
    "work": (
        "work",
        F("lavoro delle sessioni: regole per file", "session work: rules for each file"),
        False,
        False,
    ),
}

RADICI_SCHEMA: list[tuple[re.Pattern, int, str]] = [
    (
        re.compile(r"^(l0-sweep|l0-update|full-refresh)-?.*$"),
        4,
        F("log e pid di giri vecchi della pipeline", "logs and pids of old pipeline runs"),
    ),
]

PROTETTI: dict[str, int] = {
    "knowledge": 1,
    "docs": 1,
    "whatsapp": 1,
    "clinical": 1,
    _CARTELLA_LEGALE: 1,
    "attio": 1,
    "slack": 1,
    "docusign": 1,
    "backups-knowledge": 3,
    "backups-compaction": 3,
    "backups-reanchor": 3,
}





RIGA_SPAZIO_ATTIO: tuple[int, str, bool, bool] = (
    1,
    F(
        "coda unica: registrazioni cancellate in Attio esistono solo qui",
        "sole copy: recordings deleted in Attio exist only here",
    ),
    True,
    False,
)

RX_SPAZIO_ATTIO = re.compile(r"^attio-[a-z0-9][a-z0-9-]*$")


def cartelle_spazi_attio(base: Path | None = None) -> list[str]:
    ""


    import importlib.util

    f = Path(__file__).resolve().parents[1] / "attio" / "at_spazi.py"
    try:
        spec = importlib.util.spec_from_file_location("_at_spazi_livelli", f)
        if spec is None or spec.loader is None:
            raise ImportError(str(f))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_at_spazi_livelli"] = mod
        spec.loader.exec_module(mod)
        dall_elenco = list(mod.cartelle())

    except Exception:  # noqa: BLE001
        dall_elenco = []
    finally:
        sys.modules.pop("_at_spazi_livelli", None)
    try:
        sul_disco = sorted(
            v.name for v in os.scandir(base or DATA_ROOT) if RX_SPAZIO_ATTIO.match(v.name)
        )
    except OSError:
        sul_disco = []
    return list(dict.fromkeys(["attio", *dall_elenco, *sul_disco]))


def e_spazio_attio(nome: str) -> bool:
    ""
    return nome in CARTELLE_ATTIO or bool(RX_SPAZIO_ATTIO.match(nome))


def _righe_degli_spazi_attio() -> frozenset[str]:
    ""

    cc = cartelle_spazi_attio()
    for c in cc:
        RADICI.setdefault(c, RIGA_SPAZIO_ATTIO)
        PROTETTI.setdefault(c, 1)
    return frozenset(cc)



CARTELLE_ATTIO: frozenset[str] = _righe_degli_spazi_attio()

FILE_RADICE_LOG = re.compile(r"\.log(\.\d+)?$")






LUCCHETTO_DI_PROCESSO = re.compile(r"\.pid$")






COPIA_SICUREZZA = re.compile(
    r"\.bak($|[.\-_])|\.good-|\.pre-fix|\.partial-|\.(?:backfill|prima-del-backfill|avanti)-\d{8}-\d{6}"
)


NOMI_DELICATI = re.compile(
    r"clinical|medic|legal|litig|financ|tax|identity|passport|whatsapp|slack|contacts|"
    r"browser|credential|secret|token|cookie",
    re.I,
)



TESTO = {".md", ".txt"}
CODICE = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".sh", ".sql"}
DATI = {".json", ".jsonl", ".tsv", ".csv", ".xml", ".eml", ".yaml", ".yml", ".toml", ".srt", ".vtt"}
UFFICIO = {
    ".docx",
    ".xlsx",
    ".pptx",
    ".doc",
    ".xls",
    ".ppt",
    ".key",
    ".numbers",
    ".pages",
    ".odt",
    ".ods",
}
MEDIA = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".avif",
    ".gif",
    ".heic",
    ".tif",
    ".tiff",
    ".psd",
    ".mp4",
    ".mov",
    ".webm",
    ".m4v",
    ".wav",
    ".m4a",
    ".mp3",
    ".opus",
    ".ogg",
    ".aac",
    ".flac",
    ".audio",
}
AUDIO_ORIG = {".audio", ".m4a", ".mp3", ".opus", ".ogg", ".aac", ".mp4", ".mov", ".webm"}
ARCHIVIO = {".zip", ".gz", ".tgz", ".tar", ".bundle", ".7z"}

SEG_RITORNO = re.compile(
    r"^(backup.*|snapshot.*|.*-prima(-.*)?|prima|pre-.*|foto-live|backup-live.*|copia-congelata|archivio|originali)$",
    re.I,
)
FILE_RITORNO = re.compile(r"(\.prima-|\.bak$|\.bak[-.]|live-backup|-prima\.)", re.I)
SEG_CONSEGNA = re.compile(
    r"^(deliverables?|consegna(-.*)?|finale?|final[-_].*|invio.*|pubblicato|rilascio|approvat[ei]|scelte)$",
    re.I,
)
SEG_GREZZO = re.compile(r"^(raw|grezz[oi]|_?scarti|tmp.*|scratch.*|cache|_l2|web2|pkg)$", re.I)
# work-folder segments; extend from user config if needed
SEG_LAVORO = re.compile(
    r"^(schermate|screenshots?|shots|scatti.*|gate|sweeps?|prove|.*-prove|test-results|playwright-report|e2e.*|trace.*|"
    r"round\d+|batch\d+|esiti.*|verifica|build|statico.*|_anteprime|anteprime|frames?|riprova.*|uscite|"
    r"consegne|lavoro|agents|teams|phase\d+|task\d+)$"
)




INPUT_OWNER_SEG = re.compile(r"^(owner-refs|from-owner|owner-input)$", re.I)


INPUT_OWNER_FILE = re.compile(
    r"(OWNER-ANSWERS|OWNER-DECISIONS|REQUEST|FOR-OWNER|OWNER-INPUT|^RISPOSTE\.json$|^DOMANDE\.json$)",
    re.I,
)
SINTESI = re.compile(r"(SINTESI|RESOCONTO|ESITO|REPORT|STATO|RIEPILOGO|CONSEGNA|FOR-OWNER)", re.I)

_SEG_RIFERIMENTI = "owner-refs"
_SEG_SCHERMATE = "owner-input"
PROFILO_BROWSER = {"Local State", "Cookies", "Login Data", "Preferences", "Web Data"}
SALVATAGGIO = re.compile(r"(scratchpad|bundle|backup|salvat|prima|rami)", re.I)
IMG_SEG = re.compile(
    r"^(immagini.*|images?|img|foto.*|lotto.*|jobs?|generazion.*|generat.*|gen-.*|approvat[ei]|scelte|render.*|varianti.*)$",
    re.I,
)
GENERATORE = re.compile(
    r"^(genera|lancia)[_-]?.*\.(py|sh|mjs|js)$|^(prompt\.txt|codex\.log|job\.json)$"
)


COPIA_REPO_PRIMA = {"package.json", "next.config.js", "next.config.mjs", "next.config.ts"}
# force offline-only backup for finance folders; extend via user config
FINANZE_PERSONALI = re.compile(r"(^|/)personal-finance(/|$)", re.I)




NOME_DOSSIER = re.compile(r"^\d{4}-\d{2}-\d{2}-")
COPIA_DATO_MIN = 3


def _registro_place() -> dict:
    try:
        return json.loads(REGISTRO_PLACE.read_text())
    except FileNotFoundError:
        # No places registry is the normal case in SBK: every project counts as sensitive, without a warning per run.
        return {}
    except (OSError, ValueError) as e:
        print(
            F(
                f"sb_livelli: registro dei posti non letto ({type(e).__name__}), ogni progetto e' delicato",
                f"sb_livelli: places registry not read ({type(e).__name__}), every project is sensitive",
            ),
            file=sys.stderr,
        )
        return {}


def progetto_delicato(org: str, progetto: str, reg: dict | None = None) -> bool:
    ""
    reg = reg if reg is not None else _registro_place()
    for o in reg.get("organizations", []):
        if o.get("slug") == org:
            return bool(o.get("sensitive")) or progetto in set(o.get("sensitive_projects", []))
    return True


def _leggi_marcatore(cartella: Path) -> dict | None:
    ""
    f = cartella / ".livello"
    try:
        righe = f.read_text().splitlines()
    except OSError:
        return None
    out = {}
    for r in righe:
        if ":" in r:
            k, v = r.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _prova_definitiva(cartella: Path, definitiva: str) -> bool:
    ""


    if not definitiva.strip():
        return False
    p = Path(definitiva).expanduser()
    candidati = [p] if p.is_absolute() else [DATA_ROOT / p, cartella / p]
    dentro = cartella.resolve()
    for c in candidati:
        try:
            c = c.resolve()
        except OSError:
            continue
        if c.exists() and c != dentro and dentro not in c.parents:
            return True
    return False


def _marcatore_valido(cartella: Path, m: dict, oggi: str) -> tuple[dict | None, str]:
    ""
    if m.get("livello", "") not in {"1", "2", "3", "4"}:
        return None, F(
            "marcatore senza un livello fra 1 e 4: non vale",
            "marker without a level between 1 and 4: invalid",
        )
    fino = m.get("fino-al", "")
    if fino and fino < oggi:
        return None, F(
            f"marcatore scaduto il {fino}: non vale piu'",
            f"marker expired on {fino}: no longer valid",
        )
    pronto = {
        **m,
        "livello": int(m["livello"]),
        "_prova": _prova_definitiva(cartella, m.get("definitiva-in", "")),
    }
    return pronto, F("marcatore del livello", "marker for the level")


def _applica_marcatore(es: Esito, m: dict) -> Esito:
    ""



    voluto, motivo = m["livello"], m.get("motivo", "")
    if voluto < es.livello:
        return replace(
            es,
            livello=voluto,
            regola=F(
                f"{es.regola}; alzato dal marcatore: {motivo}",
                f"{es.regola}; raised by the marker: {motivo}",
            ),
        )
    if voluto == es.livello:
        return es
    ok_owner = bool(m.get("ok-owner", "").strip())
    if not (es.abbassabile or ok_owner):
        return replace(es, regola=f"{es.regola}; the marker does not lower it without ok-owner")
    liv = voluto
    if liv == 4 and ((es.delicato and not ok_owner) or not m.get("_prova")):
        liv = 3
    if liv <= es.livello:
        return replace(
            es,
            regola=F(
                f"{es.regola}; il marcatore chiede {voluto} ma manca la prova o l'ok {T.it.di}",
                f"{es.regola}; the marker asks for {voluto} but the proof or the ok from {T.en.nome} is missing",
            ),
        )
    return replace(
        es, livello=liv, regola=F(f"marcatore .livello: {motivo}", f"marker .livello: {motivo}")
    )


@dataclass
class _Contesto:
    ""

    delicato: bool = False
    solo_usb_forzato: bool = False
    aperto: bool = True
    sintesi: bool = False
    copia_repo: bool = False


    copia_prima: bool = False
    repo_unico: bool = False

    repo_pochi: bool = False

    repo_git: str | None = None
    profilo: bool = False
    generata: bool = False
    cartella_immagini_gen: bool = False
    marcatore: dict | None = None

    originale: str | None = None

    minimo: int | None = None
    destinazioni: str | None = None
    motivo_progetto: str = ""


def _info_dossier(dossier: Path, ora: float) -> tuple[bool, bool]:
    ""



    try:
        nomi = os.listdir(dossier)
    except OSError:
        return True, False
    sintesi = any(
        SINTESI.search(n) for n in nomi if n.lower().endswith((".md", ".txt", ".html", ".pdf"))
    )
    ultimo = 0.0
    for dp, dn, fn in os.walk(dossier):
        _passo()
        dn[:] = [d for d in dn if d not in DIR_ESCLUSE_PRIMA]
        for f in fn[:200]:
            _passo()
            if f == ".livello":
                continue
            try:
                ultimo = max(ultimo, os.lstat(os.path.join(dp, f)).st_mtime)
            except OSError:
                continue
        if ora - ultimo < APERTO_GIORNI * GIORNO:
            return True, sintesi
    return (ora - ultimo) < APERTO_GIORNI * GIORNO, sintesi


_INDICE_VIVO: dict[str, dict[str, set[str]]] = {}


def _indice_vivo() -> dict[str, set[str]]:
    ""
    chiave = str(WORK)
    if chiave not in _INDICE_VIVO:
        idx: dict[str, set[str]] = defaultdict(set)
        for org in _nomi(WORK, (), 0):
            for prog in _nomi(WORK / org, (), 0):
                _passo()
                pp = WORK / org / prog
                if pp.is_dir() and not pp.is_symlink():
                    for d in _nomi(pp, (), 0):
                        if NOME_DOSSIER.match(d):
                            idx[d].add(str(pp))
        _INDICE_VIVO[chiave] = idx
    return _INDICE_VIVO[chiave]


def _indice_sotto() -> dict[str, set[str]]:
    ""

    chiave = "sotto:" + str(WORK)
    if chiave not in _INDICE_VIVO:
        idx: dict[str, set[str]] = defaultdict(set)
        for org in _nomi(WORK, (), 0):
            for prog in _nomi(WORK / org, (), 0):
                _passo()
                pp = WORK / org / prog
                if pp.is_dir() and not pp.is_symlink():
                    for d in _nomi(pp, (), 0):
                        if (
                            not NOME_DOSSIER.match(d)
                            and (pp / d).is_dir()
                            and not (pp / d).is_symlink()
                        ):
                            idx[d].add(str(pp / d))
        _INDICE_VIVO[chiave] = idx
    return _INDICE_VIVO[chiave]


def _originale_copia(dn: list[str], dossier: Path, seg: str | None = None) -> str | None:
    ""


    nomi = [d for d in dn if NOME_DOSSIER.match(d)]
    if len(nomi) >= COPIA_DATO_MIN:
        idx = _indice_vivo()
        voti: dict[str, int] = defaultdict(int)
        for n in nomi:
            for prog in idx.get(n, ()):
                voti[prog] += 1

        primi = sorted(voti.items(), key=lambda kv: -kv[1])
        if (
            primi
            and primi[0][1] >= COPIA_DATO_MIN
            and not (len(primi) > 1 and primi[1][1] == primi[0][1])
        ):
            return primi[0][0]
    if seg and len(dn) >= COPIA_DATO_MIN:
        qui = set(dn)
        for c in sorted(_indice_sotto().get(seg, ())):
            _passo()
            if _dentro(Path(os.path.realpath(c)), Path(os.path.realpath(dossier))):
                continue
            try:
                if len(qui & set(os.listdir(c))) >= COPIA_DATO_MIN:
                    return c
            except OSError:
                continue
    return None


def _copia_provata(originale: str, s: os.stat_result, dossier: Path) -> bool:
    ""
    try:
        t = os.lstat(originale)
    except OSError:
        return False
    if not st.S_ISREG(t.st_mode) or t.st_size != s.st_size or int(t.st_mtime) != int(s.st_mtime):
        return False
    return not _dentro(Path(os.path.realpath(originale)), Path(os.path.realpath(dossier)))



REPO_UNICO_MIN = 5


def _env_git() -> dict:
    ""

    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    for k in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_PREFIX",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_NAMESPACE",
    ):
        env.pop(k, None)
    return env


def _stato_repo(cartella: str) -> str:
    ""











    if (Path(cartella) / ".git" / "objects" / "info" / "alternates").is_file():
        return "copia"
    cfg = Path(cartella) / ".git" / "config"
    try:
        if not cfg.is_file() or "[remote " in cfg.read_text(errors="ignore"):
            return "copia"
    except OSError:
        return "copia"
    import subprocess



    _passo(subito=True)
    try:
        r = subprocess.run(
            ["git", "-C", cartella, "rev-list", "--all", "--count"],
            capture_output=True,
            text=True,
            timeout=60,
            env=_env_git(),
        )
        n = int(r.stdout.strip() or 0)
        return "unico" if n >= REPO_UNICO_MIN else "pochi"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "copia"
    finally:
        _passo(subito=True)


def _repo_senza_remoto(cartella: str) -> bool:
    ""
    return _stato_repo(cartella) == "unico"











LASCIANO: dict[tuple[int, str, bool, int, bool, str, str, str], list[int]] = {}


def _giorno_del_file(s: os.stat_result) -> float:
    ""
    return max(s.st_mtime, s.st_ctime)


def _lascia(prima: Esito, ora: Esito | None, motivo: str, size: int, quando: float) -> None:
    ""

    if ora is not None and (ora.livello, ora.regola, ora.solo_usb) == (
        prima.livello,
        prima.regola,
        prima.solo_usb,
    ):
        return
    giorno = time.strftime("%Y-%m-%d", time.localtime(quando))
    k = (
        prima.livello,
        prima.regola,
        prima.solo_usb,
        ora.livello if ora is not None else 0,
        bool(ora is not None and ora.solo_usb),
        motivo,
        giorno,
        ora.regola if ora is not None else "",
    )
    c = LASCIANO.setdefault(k, [0, 0])
    c[0] += 1
    c[1] += size


def lasciano_del_livello(livello: int, per_drive: bool = False) -> list[dict]:
    ""







    righe: dict[tuple[str, str, str, str, bool, bool], list[int]] = {}
    for (lp, rp, up, lo, uo, motivo, giorno, ro), (n, b) in LASCIANO.items():
        prima_qui = lp == livello and not (per_drive and up)
        ora_qui = lo == livello and not (per_drive and uo)
        if not (prima_qui or ora_qui):
            continue
        esce, entra = (not ora_qui, False) if prima_qui else (False, True)
        c = righe.setdefault((rp, ro, motivo, giorno, esce, entra), [0, 0])
        c[0] += n
        c[1] += b
    return [
        {
            "regola": r,
            "regola_oggi": ro,
            "motivo": m,
            "giorno": g,
            "esce": e,
            **({"entra": True} if en else {}),
            "file": n,
            "byte": b,
        }
        for (r, ro, m, g, e, en), (n, b) in sorted(righe.items())
    ]


def _ctx_prima(ctx: _Contesto) -> _Contesto:
    ""
    return replace(ctx, copia_repo=ctx.copia_prima, repo_pochi=False)


def _repo_proprio_dentro(cartella: str) -> bool:
    ""



    negata: list[bool] = []

    def _errore(e: OSError) -> None:
        if not isinstance(e, FileNotFoundError):
            negata.append(True)

    for dp, dn, fn in os.walk(cartella, followlinks=False, onerror=_errore):
        _passo()
        if (".git" in dn or ".git" in fn) and _stato_repo(dp) in ("unico", "pochi"):
            return True
        dn[:] = [
            d
            for d in dn
            if d != ".git"
            and d not in DIR_ESCLUSE_PRIMA
            and not os.path.islink(os.path.join(dp, d))
        ]
    return bool(negata)


def _pesa_tolta(
    cartella: Path, dossier: Path, ctx: _Contesto, originale: str | None, oggi: str
) -> None:
    ""




    contesti: dict[str, _Contesto] = {}
    for dp, dn, fn in os.walk(cartella, followlinks=False):
        _passo()
        c = contesti.pop(dp, ctx)
        dn[:] = [
            d
            for d in sorted(dn)
            if d not in DIR_ESCLUSE_PRIMA and not os.path.islink(os.path.join(dp, d))
        ]
        nomi = set(fn)

        stato_marcatore = ""
        if ".livello" in nomi:
            m = _leggi_marcatore(Path(dp))
            if m is not None:
                pronto, stato_marcatore = _marcatore_valido(Path(dp), m, oggi)
                if pronto:
                    c = replace(c, marcatore=pronto)
        git_qui = ".git" in dn or ".git" in nomi
        if (git_qui or nomi & COPIA_REPO_PRIMA) and not c.repo_unico:
            if git_qui and _stato_repo(dp) == "unico":
                c = replace(c, repo_unico=True)
            else:
                c = replace(c, copia_prima=True)
        for d in dn:
            contesti[os.path.join(dp, d)] = c
        cp = _ctx_prima(c)
        for f in fn:
            _passo()
            if f in FILE_ESCLUSI or f.endswith(SUFFISSI_ESCLUSI):
                continue
            p = os.path.join(dp, f)
            try:
                s = os.lstat(p)
            except OSError:
                continue
            if not st.S_ISREG(s.st_mode):
                continue
            if f == ".livello":

                _lascia(
                    Esito(
                        1,
                        stato_marcatore or F("marcatore del livello", "marker for the level"),
                        delicato=c.delicato,
                    ),
                    None,
                    MOTIVO_BUILD,
                    s.st_size,
                    _giorno_del_file(s),
                )
                continue
            if (
                originale
                and not (c.marcatore and c.marcatore["livello"] < 4)
                and _copia_provata(
                    os.path.join(originale, os.path.relpath(p, cartella)), s, dossier
                )
            ):
                continue
            es = classifica_work(os.path.relpath(p, dossier), s.st_size, f, nomi, cp)
            _lascia(es, None, MOTIVO_BUILD, s.st_size, _giorno_del_file(s))


def _pesa_tolta_fuori(
    cartella: str,
    esito_di: Callable[[str, os.stat_result], Esito | None],
    escludi: frozenset[str] = frozenset(),
) -> None:
    ""

    for dp, dn, fn in os.walk(cartella, followlinks=False):
        _passo()
        dn[:] = [
            d
            for d in dn
            if d not in DIR_ESCLUSE_PRIMA
            and d not in escludi
            and not os.path.islink(os.path.join(dp, d))
        ]
        for f in fn:
            _passo()
            if f in FILE_ESCLUSI or f.endswith(SUFFISSI_ESCLUSI):
                continue
            p = os.path.join(dp, f)
            try:
                s = os.lstat(p)
            except OSError:
                continue
            if not st.S_ISREG(s.st_mode):
                continue
            es = esito_di(p, s)
            if es is not None:
                _lascia(es, None, MOTIVO_BUILD, s.st_size, _giorno_del_file(s))


def _regola_sul_nome(motivo: str, nome: str) -> bool:
    ""

    m = motivo.strip()
    if m.startswith("!"):
        return False
    while m.startswith("**/"):
        m = m[3:]
    return m.lstrip("/").rstrip("/") == nome


def _con_git_dentro(cartella: str) -> bool:
    ""

    negata: list[bool] = []
    for dp, dn, fn in os.walk(cartella, followlinks=False, onerror=lambda _e: negata.append(True)):
        _passo()
        if ".git" in dn or ".git" in fn:
            return True
    return bool(negata)


def _build_ignorate(repo: str, cartelle: list[str]) -> set[str]:
    ""



    import subprocess

    env = _env_git()


    rel = {c: os.path.relpath(c, repo) for c in cartelle}
    _passo(subito=True)
    try:
        r = subprocess.run(
            ["git", "-C", repo, "check-ignore", "-v", "-z", "--stdin"],
            input="\0".join(rel.values()) + "\0",
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
        )

        if r.returncode != 0:
            return set()

        campi = r.stdout.split("\0")
        regola_di = {
            os.path.normpath(campi[i + 3]): campi[i + 2] for i in range(0, len(campi) - 3, 4)
        }
        fuori: set[str] = set()
        for c, rc in rel.items():
            regola = regola_di.get(os.path.normpath(rc))
            if (
                regola is None
                or rc.startswith("..")
                or not _regola_sul_nome(regola, os.path.basename(c))
            ):
                continue
            t = subprocess.run(
                ["git", "-C", repo, "ls-files", "-z", "--", rc],
                capture_output=True,
                text=True,
                timeout=60,
                env=env,
            )
            if t.returncode == 0 and not t.stdout and not _con_git_dentro(c):
                fuori.add(c)
        return fuori
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return set()
    finally:
        _passo(subito=True)


def classifica_work(rel: str, size: int, nome: str, fratelli: set[str], ctx: _Contesto) -> Esito:
    ""
    es = _regole_work(rel, size, nome, fratelli, ctx)
    if ctx.profilo or es.copia:


        return es
    if ctx.marcatore:
        es = _applica_marcatore(es, ctx.marcatore)
    if ctx.minimo is not None and es.livello > ctx.minimo:
        es = replace(
            es,
            livello=ctx.minimo,
            regola=F(
                f"{es.regola}; alzato dal progetto: {ctx.motivo_progetto}",
                f"{es.regola}; raised by the project: {ctx.motivo_progetto}",
            ),
        )
    if ctx.destinazioni == "tutte" and es.solo_usb and not ctx.solo_usb_forzato:
        regola = es.regola.replace(F(": solo sul disco", ": disk only"), "")
        es = replace(
            es,
            regola=F(
                f"{regola}; su tutte le destinazioni per il progetto",
                f"{regola}; to all destinations for the project",
            ),
            solo_usb=False,
        )
    elif ctx.destinazioni == "usb" and not es.solo_usb:
        es = replace(
            es,
            regola=F(
                f"{es.regola}; solo sul disco per il progetto",
                f"{es.regola}; disk only for the project",
            ),
            solo_usb=True,
        )
    return es


def _regole_work(rel: str, size: int, nome: str, fratelli: set[str], ctx: _Contesto) -> Esito:
    ""



    segs = rel.split("/")[:-1]
    ext = os.path.splitext(nome)[1].lower()
    deli = ctx.delicato

    def e(
        liv: int, regola: str, usb: bool = False, abbassabile: bool = False, copia: bool = False
    ) -> Esito:
        return Esito(
            liv,
            regola,
            solo_usb=usb or ctx.solo_usb_forzato,
            delicato=deli,
            abbassabile=abbassabile,
            copia=copia,
        )

    if ctx.profilo:
        return e(
            4,
            F(
                "sessione di browser: si rifa' col login, mai fuori dal Mac",
                "browser session: redone with login, never off the Mac",
            ),
        )
    if ctx.repo_unico:
        if size > 50 * MIB and ".git" not in segs:
            return e(
                3, F("file grande in un repo senza remoto", "large file in a repo without remote")
            )
        return e(
            1, F("repo git senza remoto: codice unico", "git repo without remote: unique code")
        )
    if "congelate" in segs and size <= 5 * MIB:
        return e(1, F("consegna congelata di un agente", "frozen delivery from an agent"))
    if any(INPUT_OWNER_SEG.match(x) for x in segs) or INPUT_OWNER_FILE.search(nome):
        return e(
            1 if size <= 100 * MIB else 3,
            F(f"input o decisione {T.it.di}", f"input or decision from {T.en.nome}"),
        )
    if any(SEG_RITORNO.match(x) for x in segs) or FILE_RITORNO.search(nome):
        if ctx.aperto:
            return e(
                1,
                F(
                    "punto di ritorno di un dossier aperto (stato di prima)",
                    "rollback point of an open dossier (prior state)",
                ),
            )
        return e(3, F("punto di ritorno (stato di prima)", "rollback point (prior state)"))
    if ctx.repo_pochi:

        return e(
            3,
            F(
                "repo senza remoto con pochi commit: non e' una copia",
                "repo without a remote with few commits: not a copy",
            ),
            usb=True,
        )
    if ctx.copia_repo:

        return e(
            3,
            F(
                "copia di repo: solo sul disco finche' un marcatore non la dichiara copia",
                "repo copy: disk only until a marker declares it a copy",
            ),
            usb=True,
            abbassabile=True,
        )
    if ctx.generata and ext in MEDIA:
        return e(
            3, F("media generato (generatore accanto)", "generated media (generator alongside)")
        )
    if ext == ".wav" and any(os.path.splitext(nome)[0] + x in fratelli for x in AUDIO_ORIG):
        return e(
            4,
            F(
                "audio decodificato: l'originale e' accanto",
                "decoded audio: the original is alongside",
            ),
            copia=True,
        )
    grezzo = any(SEG_GREZZO.match(x) for x in segs)
    if not grezzo:
        if ext in TESTO and size <= 2 * MIB:
            return e(1, F("testo del dossier", "dossier text"))
        if ext in CODICE and size <= MIB:
            return e(1, F("codice scritto per il dossier", "code written for the dossier"))
        if ext in DATI and size <= 5 * MIB and not segs:
            return e(
                1, F("registro o tabella in radice del dossier", "log or table at the dossier root")
            )
    lavoro = grezzo or any(SEG_LAVORO.match(x) for x in segs)
    consegna = any(SEG_CONSEGNA.match(x) for x in segs)
    if ext in UFFICIO and size <= 50 * MIB and (consegna or not lavoro):
        return e(1, F("documento d'ufficio", "office document"))
    if ext in ARCHIVIO and SALVATAGGIO.search(nome):
        return e(3, F("archivio messo da parte", "archive set aside"), abbassabile=True)
    if consegna:
        return e(3, F("consegna", "delivery"), abbassabile=True)
    if lavoro:


        if deli:
            motivo = F(
                "lavorazione di un progetto delicato: solo sul disco",
                "work on a sensitive project: disk only",
            )
        elif ctx.aperto:
            motivo = F(
                "lavorazione di un dossier aperto: solo sul disco",
                "work on an open dossier: disk only",
            )
        elif not ctx.sintesi:
            motivo = F(
                "lavorazione di un dossier senza sintesi: solo sul disco",
                "work on a dossier without a summary: disk only",
            )
        else:
            motivo = F(
                "lavorazione di un dossier chiuso senza marcatore: solo sul disco",
                "work on a closed dossier without a marker: disk only",
            )
        return e(3, motivo, usb=True, abbassabile=True)
    return e(3, F("non riconosciuto: si tiene", "unrecognized: kept"), abbassabile=True)


def livello_radice(nome: str) -> tuple[int | str, str, bool, bool] | None:
    if nome in RADICI:
        return RADICI[nome]
    if RX_SPAZIO_ATTIO.match(nome):

        return RIGA_SPAZIO_ATTIO
    for rx, liv, motivo in RADICI_SCHEMA:
        if rx.match(nome):
            return (liv, motivo, False, False)
    return None


def _esito_radice(nome: str, rel_in_radice: str) -> Esito | None:
    ""
    r = livello_radice(nome)
    if r is None:
        return None
    liv, motivo, deli, usb = r
    if liv == "l3":
        if rel_in_radice.startswith(("vectordb/", "logs/")):
            return Esito(
                4,
                F(
                    "l3: indice vettoriale o log, si ricostruisce",
                    "l3: vector index or log, rebuilt",
                ),
            )
        if rel_in_radice.startswith("nlp/"):
            if FILE_RADICE_LOG.search(rel_in_radice):
                return Esito(4, "log")
            if COPIA_SICUREZZA.search(os.path.basename(rel_in_radice)):
                return Esito(
                    3, F("copia di sicurezza delle risposte pagate", "backup of the paid responses")
                )
            return Esito(
                1, F("risposte pagate dell'estrazione", "paid responses of the extraction")
            )
        return Esito(2, F("derivato di l3", "l3 derivative"))
    assert isinstance(liv, int)
    if nome == "progetti" and rel_in_radice.startswith("cache/"):
        return Esito(
            4,
            F(
                "progetti: cache delle teste e delle code dei transcript e di GitHub, si rifà da sola",
                "projects: cache of the heads and tails of the transcripts and of GitHub, it rebuilds itself",
            ),
        )
    if nome == "plaud" and rel_in_radice.startswith("audio/"):


        return Esito(
            2,
            F(
                "audio di Plaud: il server lo tiene, r4_voce.py --scarica lo riprende",
                "Plaud audio: the server keeps it, r4_voce.py --scarica takes it back",
            ),
            solo_usb=True,
        )
    if e_spazio_attio(nome) and rel_in_radice.startswith("audio/"):




        if rel_in_radice.startswith("audio/.in-arrivo/"):
            return Esito(
                4,
                F(
                    "audio di Attio in arrivo: copia di passaggio, si rifà",
                    "incoming Attio audio: transit copy, it is redone",
                ),
                delicato=deli,
            )
        if not rel_in_radice.startswith("audio/solo-qui/"):
            return Esito(
                2,
                F(
                    "audio di Attio: Attio lo tiene, lo scarico lo riprende",
                    "Attio audio: Attio keeps it, the download takes it back",
                ),
                solo_usb=True,
                delicato=deli,
            )
    if (
        nome == "voice-memos"
        and rel_in_radice.startswith("sistema/")
        and not rel_in_radice.startswith(("sistema/prima/", "sistema/tolti/"))
        and os.path.splitext(rel_in_radice)[1].lower() in (".m4a", ".qta")
    ):





        return Esito(
            2,
            F(
                "memo vocali copiati dalla app Memo Vocali: la app e iCloud li tengono, il giro dell'indice li ricopia",
                "voice memos copied from the Voice Memos app: the app and iCloud keep them, the index run copies them again",
            ),
            solo_usb=True,
            delicato=deli,
        )
    if nome == "audio" and rel_in_radice.startswith("trascrivi/"):


        return Esito(
            4,
            F(
                "audio: pezzi di lavoro della trascrizione, si rifanno",
                "audio: work pieces of the transcription, they are redone",
            ),
            delicato=deli,
        )
    if nome == "audio" and rel_in_radice.startswith(("indice/", "porta/da-portare/")):


        return Esito(
            4,
            F(
                "audio: indice che si rifà, o copie in attesa di entrare",
                "audio: index that is redone, or copies waiting to come in",
            ),
            delicato=deli,
        )
    if FILE_RADICE_LOG.search(rel_in_radice) and liv < 4:
        return Esito(4, "log", solo_usb=usb, delicato=deli)
    if COPIA_SICUREZZA.search(os.path.basename(rel_in_radice)) and liv < 3:
        return Esito(
            3,
            F(f"copia di sicurezza ({motivo})", f"backup ({motivo})"),
            solo_usb=usb,
            delicato=deli,
        )
    return Esito(liv, motivo, solo_usb=usb, delicato=deli)


def _come_link(es: Esito) -> Esito:
    ""
    return replace(
        es,
        regola=F(
            f"collegamento simbolico ({es.regola}): si registra, non si segue",
            f"symbolic link ({es.regola}): recorded, not followed",
        ),
    )


def _albero(
    radice: str, escludi: frozenset[str] = frozenset(), tolte: list[str] | None = None
) -> Iterator[tuple[str, os.stat_result]]:
    ""


    for dp, dn, fn in os.walk(radice, followlinks=False, onerror=_cartella_illeggibile):
        _passo()
        tieni = []
        for d in sorted(dn):
            if d in DIR_ESCLUSE or d in escludi:
                build = (
                    d in DIR_BUILD_SEMPRE
                    and d not in escludi
                    and not os.path.islink(os.path.join(dp, d))
                )

                if build and _repo_proprio_dentro(os.path.join(dp, d)):
                    tieni.append(d)
                    continue
                if build and tolte is not None:
                    tolte.append(os.path.join(dp, d))
                continue
            p = os.path.join(dp, d)
            if os.path.islink(p):
                try:
                    yield p, os.lstat(p)
                except OSError:
                    pass
            else:
                tieni.append(d)
        dn[:] = tieni
        for f in sorted(fn):
            _passo()
            if f in FILE_ESCLUSI or f.endswith(SUFFISSI_ESCLUSI):
                continue
            p = os.path.join(dp, f)
            try:
                s = os.lstat(p)
            except OSError:
                continue
            if st.S_ISREG(s.st_mode) or st.S_ISLNK(s.st_mode):
                yield p, s


def _peso(path: str, tetto: int | None = None) -> int:
    ""
    tetto = tetto or PROVVISORIA_ROSSO
    tot = 0
    for _p, s in _albero(path):
        if st.S_ISREG(s.st_mode):
            tot += s.st_size
            if tot > tetto:
                break
    return tot


def _esito_provvisorio(peso: int) -> Esito:

    if peso <= PROVVISORIA_L1:
        return Esito(
            1,
            F(
                "radice nuova senza livello: provvisoria in L1 (fino a 1 GiB)",
                "new root without a level: provisional in L1 (up to 1 GiB)",
            ),
            delicato=True,
        )
    return Esito(
        2,
        F(
            "radice nuova senza livello oltre 1 GiB: provvisoria in L2",
            "new root without a level over 1 GiB: provisional in L2",
        ),
        delicato=True,
    )


def _cammina_radice(nome: str, path: str) -> Iterator[tuple[Path, int, Esito]]:
    ""
    provvisorio = _esito_provvisorio(_peso(path)) if livello_radice(nome) is None else None
    tolte: list[str] = []
    for p, s in _albero(path, tolte=tolte):
        es = provvisorio or _esito_radice(nome, os.path.relpath(p, path))
        assert es is not None
        if st.S_ISLNK(s.st_mode):
            yield Path(p), 0, _come_link(es)
        else:
            yield Path(p), s.st_size, es
    for t in tolte:
        _pesa_tolta_fuori(
            t, lambda q, _s: provvisorio or _esito_radice(nome, os.path.relpath(q, path))
        )


def cammina(
    base: Path | None = None, ora: float | None = None
) -> Iterator[tuple[Path, int, Esito]]:
    ""
    base = base or DATA_ROOT
    ora = ora or time.time()
    reg = _registro_place()
    progetti = _assegnazioni_progetti(base)
    try:
        voci = sorted(os.listdir(base))
    except OSError:
        return
    for nome in voci:
        yield from _voce_radice(base / nome, ora, reg, progetti)


def _voce_radice(
    p: Path, ora: float, reg: dict, progetti: dict, solo: tuple[str, ...] = ()
) -> Iterator[tuple[Path, int, Esito]]:
    ""
    if p.is_symlink():
        yield p, 0, _come_link(Esito(1, F("voce in radice", "entry at the root")))
    elif p.is_file():
        if p.name in FILE_ESCLUSI or p.name.endswith(SUFFISSI_ESCLUSI):
            return
        if LUCCHETTO_DI_PROCESSO.search(p.name):
            return
        if FILE_RADICE_LOG.search(p.name):
            es = Esito(4, "log")
        elif COPIA_SICUREZZA.search(p.name):
            es = Esito(
                3, F("copia di sicurezza di un file in radice", "backup of a file at the root")
            )
        else:
            es = Esito(1, F("file in radice", "file at the root"))
        yield p, p.stat().st_size, es
    elif p.is_dir() and p.name not in DIR_ESCLUSE:
        if p.name == "work":
            yield from _cammina_work(p, ora, reg, progetti, solo)
        else:
            yield from _cammina_radice(p.name, str(p))


def _contesto_progetto(org: str, prog: str, reg: dict, progetti: dict) -> _Contesto:
    ""
    ctx = _Contesto(
        delicato=progetto_delicato(org, prog, reg) or bool(NOMI_DELICATI.search(f"{org}/{prog}")),
        solo_usb_forzato=bool(FINANZE_PERSONALI.match(f"{org}/{prog}")),
    )
    assegnato = progetti.get(f"{org}/{prog}") or {}
    if "minimo" in assegnato:
        ctx.minimo = int(assegnato["minimo"])
    ctx.destinazioni = assegnato.get("destinazioni")
    ctx.motivo_progetto = assegnato.get("perche", "")
    return ctx


def _contesto_dossier(ctx_progetto: _Contesto, dossier: Path, ora: float) -> _Contesto:
    aperto, sintesi = _info_dossier(dossier, ora)
    delicato = ctx_progetto.delicato or bool(NOMI_DELICATI.search(dossier.name))
    return replace(ctx_progetto, aperto=aperto, sintesi=sintesi, delicato=delicato)


def _nomi(cartella: Path, solo: tuple[str, ...], i: int) -> list[str]:
    ""
    _passo()
    if len(solo) > i:
        p = cartella / solo[i]
        return [solo[i]] if p.exists() or p.is_symlink() else []
    try:
        return sorted(os.listdir(cartella))
    except NotADirectoryError:
        return []
    except OSError as e:
        _cartella_illeggibile(e)
        return []


def _cammina_work(
    work: Path, ora: float, reg: dict, progetti: dict, solo: tuple[str, ...] = ()
) -> Iterator[tuple[Path, int, Esito]]:
    ""
    for org in _nomi(work, solo, 0):
        po = work / org
        if po.is_symlink() or not po.is_dir():
            yield from _fuori_dossier(po, _Contesto(delicato=True), ora)
            continue
        for prog in _nomi(po, solo, 1):
            pp = po / prog
            if pp.is_symlink() or not pp.is_dir():
                ctx_org = _Contesto(
                    delicato=progetto_delicato(org, "", reg) or bool(NOMI_DELICATI.search(org))
                )
                yield from _fuori_dossier(pp, ctx_org, ora)
                continue
            ctx_prog = _contesto_progetto(org, prog, reg, progetti)
            for dossier in _nomi(pp, solo, 2):
                pd = pp / dossier
                if pd.is_symlink() or not pd.is_dir():
                    yield from _fuori_dossier(pd, ctx_prog, ora)
                    continue
                yield from _cammina_dossier(pd, _contesto_dossier(ctx_prog, pd, ora), ora)


def _fuori_dossier(p: Path, ctx: _Contesto, ora: float) -> Iterator[tuple[Path, int, Esito]]:
    ""
    if p.name in FILE_ESCLUSI or p.name.endswith(SUFFISSI_ESCLUSI):
        return
    try:
        s = p.lstat()
    except OSError:
        return
    c = replace(ctx, aperto=ora - s.st_mtime < APERTO_GIORNI * GIORNO, sintesi=False)
    if st.S_ISLNK(s.st_mode):
        yield p, 0, _come_link(classifica_work(p.name, 0, p.name, set(), c))
    elif st.S_ISREG(s.st_mode):
        yield p, s.st_size, classifica_work(p.name, s.st_size, p.name, set(), c)


def _cammina_dossier(
    dossier: Path, ctx0: _Contesto, ora: float
) -> Iterator[tuple[Path, int, Esito]]:
    oggi = time.strftime("%Y-%m-%d", time.localtime(ora))
    contesti: dict[str, _Contesto] = {str(dossier): ctx0}
    for dp, dn, fn in os.walk(dossier, followlinks=False, onerror=_cartella_illeggibile):
        _passo()
        ctx = contesti.pop(dp, None) or ctx0
        collegate = [d for d in dn if os.path.islink(os.path.join(dp, d))]


        candidate = [d for d in dn if d in DIR_BUILD_SEMPRE and d not in collegate]
        tenute = {d for d in candidate if _repo_proprio_dentro(os.path.join(dp, d))}
        tolte_build = [d for d in candidate if d not in tenute]
        dn[:] = [
            d for d in sorted(dn) if (d not in DIR_ESCLUSE or d in tenute) and d not in collegate
        ]
        nomi = set(fn)

        stato_marcatore = ""
        if ".livello" in nomi:
            m = _leggi_marcatore(Path(dp))
            if m is not None:
                pronto, stato_marcatore = _marcatore_valido(Path(dp), m, oggi)
                if pronto:
                    ctx = replace(ctx, marcatore=pronto)


        copia_qui = ".git" in dn or ".git" in nomi
        stato = _stato_repo(dp) if copia_qui else ""
        repo_unico = ctx.repo_unico or stato == "unico"
        repo_pochi = ctx.repo_pochi or stato == "pochi"


        copia_prima = ctx.copia_prima or (
            (copia_qui or bool(nomi & COPIA_REPO_PRIMA)) and not repo_unico
        )
        repo_git = dp if copia_qui else ctx.repo_git
        build_qui = [d for d in dn if d in DIR_BUILD_SE_IGNORATE]
        if build_qui and repo_git and ".git" not in Path(dp).parts:
            fuori = _build_ignorate(repo_git, [os.path.join(dp, d) for d in build_qui])
            dn[:] = [d for d in dn if os.path.join(dp, d) not in fuori]
            tolte_build += [os.path.basename(x) for x in sorted(fuori)]
        profilo = (
            ctx.profilo
            or len(nomi & PROFILO_BROWSER) >= 2
            or ("Default" in dn and "Local State" in nomi)
        )
        gen_qui = any(GENERATORE.match(x) for x in nomi)
        seg = os.path.basename(dp)
        generata = (
            gen_qui or ctx.cartella_immagini_gen or (ctx.generata and bool(IMG_SEG.match(seg)))
        )
        originale = ctx.originale or (None if profilo else _originale_copia(dn, dossier, seg))
        ctx_qui = replace(
            ctx,
            originale=originale,
            copia_repo=ctx.copia_repo or stato == "copia",
            copia_prima=copia_prima,
            repo_unico=repo_unico,
            repo_pochi=repo_pochi,
            repo_git=repo_git,
            profilo=profilo,
            generata=generata,
            cartella_immagini_gen=generata and (not gen_qui or bool(IMG_SEG.match(seg))),
        )
        for d in tolte_build:
            _pesa_tolta(
                Path(dp, d),
                dossier,
                ctx_qui,
                os.path.join(originale, d) if originale else None,
                oggi,
            )
        for d in dn:
            contesti[os.path.join(dp, d)] = (
                replace(ctx_qui, originale=os.path.join(originale, d)) if originale else ctx_qui
            )
        rel_dir = os.path.relpath(dp, dossier)
        rel_dir = "" if rel_dir == "." else rel_dir
        for d in collegate:
            if d in DIR_ESCLUSE:
                continue
            rel = (rel_dir + "/" if rel_dir else "") + d
            yield Path(dp, d), 0, _come_link(classifica_work(rel, 0, d, nomi, ctx_qui))
        for f in sorted(fn):
            _passo()
            if f in FILE_ESCLUSI or f.endswith(SUFFISSI_ESCLUSI):
                continue
            p = os.path.join(dp, f)
            try:
                s = os.lstat(p)
            except OSError:
                continue
            if f == ".livello":

                yield (
                    Path(p),
                    s.st_size,
                    Esito(
                        1,
                        stato_marcatore or F("marcatore del livello", "marker for the level"),
                        delicato=ctx.delicato,
                    ),
                )
                continue
            rel = (rel_dir + "/" if rel_dir else "") + f
            if (
                originale
                and not (
                    ctx_qui.marcatore and ctx_qui.marcatore["livello"] < 4
                )
                and st.S_ISREG(s.st_mode)
                and _copia_provata(os.path.join(originale, f), s, dossier)
            ):
                q = os.path.relpath(os.path.join(originale, f), DATA_ROOT)
                yield (
                    Path(p),
                    s.st_size,
                    Esito(
                        4,
                        F(
                            f"copia provata del dato vivo (uguale a {q})",
                            f"tested copy of the live data (equal to {q})",
                        ),
                        delicato=ctx.delicato,
                        copia=True,
                    ),
                )
                continue
            if st.S_ISLNK(s.st_mode):
                yield Path(p), 0, _come_link(classifica_work(rel, 0, f, nomi, ctx_qui))
            elif st.S_ISREG(s.st_mode):
                es = classifica_work(rel, s.st_size, f, nomi, ctx_qui)
                if ctx_qui.copia_prima and not ctx_qui.copia_repo:

                    _lascia(
                        classifica_work(rel, s.st_size, f, nomi, _ctx_prima(ctx_qui)),
                        es,
                        MOTIVO_POCHI if ctx_qui.repo_pochi else MOTIVO_SOLO_PACKAGE,
                        s.st_size,
                        _giorno_del_file(s),
                    )
                yield Path(p), s.st_size, es


def _assegnazioni_progetti(base: Path | None = None) -> dict:
    ""
    try:
        return json.loads(((base or DATA_ROOT) / "state" / "backup" / "progetti.json").read_text())
    except (OSError, ValueError):
        return {}



@dataclass(frozen=True)
class Fuori:
    ""

    nome: str
    base: Path
    livello: int
    motivo: str
    delicato: bool = False
    solo_usb: bool = False

    file: tuple[str, ...] = ()

    cartelle: tuple[str, ...] = ()

    escludi: frozenset[str] = frozenset()

    recenti_giorni: int | None = None


    salta: frozenset[str] = frozenset()


    salta_dove: int = 0




    a_mano: bool = False


# Claude Code names a project's folder after its path, every character that is not a letter or a
# digit turned into "-"
PROGETTO_CLAUDE = CLAUDE_HOME / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(REPO))
SUBAGENTI_GIORNI = 60
FUORI: list[Fuori] = [
    Fuori(
        "memoria-claude",
        PROGETTO_CLAUDE / "memory",
        1,
        F("memoria persistente di Claude", "Claude's persistent memory"),
        delicato=True,
        cartelle=(".",),
    ),
    Fuori(
        "sessioni-claude",
        PROGETTO_CLAUDE,
        1,
        F(
            "sessioni principali: la storia delle decisioni",
            "main sessions: the history of decisions",
        ),
        delicato=True,
        file=("*.jsonl", "*/custom-title.json"),
    ),
    Fuori(
        "workflow-claude",
        PROGETTO_CLAUDE,
        1,
        F(
            "script e stato dei workflow delle sessioni (E1, E6 R11)",
            "scripts and state of the sessions' workflows",
        ),
        delicato=True,
        cartelle=("*/workflows",),
    ),
    Fuori(
        "subagenti-claude",
        PROGETTO_CLAUDE,
        3,
        F(
            "transcript dei sub-agenti e dei workflow con i .meta.json, ultimi 60 giorni (decisione D5)",
            "transcripts of sub-agents and workflows with the .meta.json, last 60 days",
        ),
        delicato=True,
        solo_usb=True,
        cartelle=("*/subagents",),
        recenti_giorni=SUBAGENTI_GIORNI,
    ),
    Fuori(
        "risultati-strumenti",
        PROGETTO_CLAUDE,
        3,
        F(
            "uscite lunghe degli strumenti a cui i transcript rimandano, ultimi 60 giorni (E6 punto cieco 4)",
            "long tool outputs the transcripts point to, last 60 days",
        ),
        delicato=True,
        solo_usb=True,
        cartelle=("*/tool-results",),
        recenti_giorni=SUBAGENTI_GIORNI,
    ),
    Fuori(
        "regole-claude",
        CLAUDE_HOME,
        1,
        F(
            "regole, impostazioni, hook, skill personali e riga di stato di Claude",
            "rules, settings, hooks, personal skills and status line of Claude",
        ),
        file=("CLAUDE.md", "settings.json", "keybindings.json", "status-line.sh"),
        cartelle=("hooks", "skills"),

        escludi=frozenset({".trash", "synced"}),
    ),
    Fuori(
        "prompt-claude",
        CLAUDE_HOME,
        1,
        f"the prompts written by {_TITOLARE} in all the sessions",
        delicato=True,
        file=("history.jsonl",),
    ),
    Fuori(
        "storia-file-claude",
        CLAUDE_HOME / "file-history",
        3,
        F(
            "versioni di prima dei file modificati dalle sessioni, ultimi 60 giorni",
            "prior versions of files changed by the sessions, last 60 days",
        ),
        delicato=True,
        solo_usb=True,
        cartelle=(".",),
        recenti_giorni=SUBAGENTI_GIORNI,
    ),
    Fuori(
        "repo-sbk",
        REPO / "sbk",
        1,
        F(
            "contesto del repo (identita' e archivio; i diari sono un collegamento che il backup non segue: il loro posto vero e' quello a cui punta il collegamento sbk/context)",
            "repo context (identity and archive; the diaries are a link the backup does not follow: their real place is where the sbk/context link points)",
        ),
        cartelle=(".",),
    ),


    Fuori(
        "memoria-claude-altri",
        CLAUDE_HOME / "projects",
        1,
        F(
            "memoria persistente di Claude degli altri progetti: quello che le sessioni hanno imparato, non si rifa'",
            "Claude's persistent memory of the other projects: what the sessions have learned, it cannot be redone",
        ),
        delicato=True,
        cartelle=("*/memory",),
        salta=frozenset({PROGETTO_CLAUDE.name}),
    ),
    Fuori(
        "sessioni-claude-altri",
        CLAUDE_HOME / "projects",
        3,
        F(
            "sessioni principali degli altri progetti: la storia delle loro decisioni, che Claude cancella dopo i giorni di pulizia",
            "main sessions of the other projects: the history of their decisions, which Claude deletes after the cleanup days",
        ),
        delicato=True,
        solo_usb=True,
        file=("*/*.jsonl",),
        salta=frozenset({PROGETTO_CLAUDE.name}),
    ),
    Fuori(
        "allegati-claude",
        CLAUDE_HOME,
        1,
        f"files that {_TITOLARE} attaches to the sessions (photos, audio, texts): their own input, not stored elsewhere",
        delicato=True,
        cartelle=("uploads",),
    ),



    Fuori(
        "pagine",
        HOME / "Library" / "Application Support" / "SBK" / "pagine",
        1,
        f"the pages made for {_TITOLARE}: register, publications and copies on the Mac of each page, not stored elsewhere",
        delicato=True,
        cartelle=(".",),
    ),
]

# Your ~/Downloads folder goes into the backup only when you ask for it in sbk.config.json
# ("backup": {"include_downloads": true}). Off by default: it is your folder, not SBK's.
DOWNLOADS = Fuori(
    "downloads",
    HOME / "Downloads",
    3,
    "your Downloads folder, included because backup.include_downloads is true; a folder protected by"
    " macOS, the copy is made by a person and never by the run (a_mano)",
    delicato=True,
    solo_usb=True,
    cartelle=(".",),
    a_mano=True,
)


def downloads_nel_backup() -> bool:
    """True only when sbk.config.json has "backup": {"include_downloads": true}."""
    tools = str(Path(__file__).resolve().parents[1])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    try:
        from sbk_config import user_cfg
    except Exception:  # noqa: BLE001 -- without the config the folder stays out
        return False
    return user_cfg("backup.include_downloads", False) is True


if downloads_nel_backup():
    FUORI.append(DOWNLOADS)

def _uno_fuori(
    f: Fuori, p: str, es: Esito, ora: float, s: os.stat_result | None = None
) -> Iterator[tuple[str, Path, int, Esito]]:
    if s is None:
        _passo()
        if os.path.basename(p) in FILE_ESCLUSI:
            return
        try:
            s = os.lstat(p)
        except OSError:
            return
    if f.recenti_giorni is not None and ora - s.st_mtime > f.recenti_giorni * GIORNO:
        return
    if st.S_ISLNK(s.st_mode):
        yield f.nome, Path(p), 0, _come_link(es)
    elif st.S_ISREG(s.st_mode):
        yield f.nome, Path(p), s.st_size, es


def _saltata(f: Fuori, p: Path) -> bool:
    ""
    if not f.salta:
        return False
    try:
        return p.relative_to(f.base).parts[f.salta_dove] in f.salta
    except (ValueError, IndexError):
        return False


def cammina_fuori(
    ora: float | None = None, fonti: list[Fuori] | None = None, a_mano: bool = False
) -> Iterator[tuple[str, Path, int, Esito]]:
    ""


    ora = ora or time.time()
    for f in FUORI if fonti is None else fonti:
        if f.a_mano and not a_mano:
            continue
        if not f.base.is_dir():
            continue
        es = Esito(f.livello, f.motivo, solo_usb=f.solo_usb, delicato=f.delicato)
        for pat in f.file:
            for p in sorted(f.base.glob(pat)):
                if _saltata(f, p):
                    continue
                yield from _uno_fuori(f, str(p), es, ora)
        for pat in f.cartelle:
            for r in [f.base] if pat == "." else sorted(f.base.glob(pat)):
                if r.is_symlink() or not r.is_dir() or _saltata(f, r):
                    continue
                tolte: list[str] = []
                for p, s in _albero(str(r), f.escludi, tolte):
                    yield from _uno_fuori(f, p, es, ora, s)
                for t in tolte:
                    _pesa_tolta_fuori(
                        t,
                        lambda _q, s2, f=f, es=es: (
                            es
                            if f.recenti_giorni is None
                            or ora - s2.st_mtime <= f.recenti_giorni * GIORNO
                            else None
                        ),
                        f.escludi,
                    )



def _sorgenti_chiuse() -> list[str] | None:
    ""
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location("_sorgenti_livelli", REGISTRO_SORGENTI)
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_sorgenti_livelli"] = mod
        spec.loader.exec_module(mod)

    except Exception:  # noqa: BLE001
        return None
    finally:
        sys.modules.pop("_sorgenti_livelli", None)
    ids = []
    for nome in dir(mod):
        val = getattr(mod, nome)
        if isinstance(val, list):
            ids += [x.id for x in val if getattr(x, "natura", "") == "chiusa" and hasattr(x, "id")]
    return sorted(set(ids))


def _radici_della_sorgente(sid: str) -> list[str]:
    nomi = {sid, sid + "s", sid.replace("_", "-"), sid.replace("_", "-") + "s"}
    return sorted(n for n in nomi if n in RADICI)


def controlla(base: Path | None = None, ora: float | None = None) -> tuple[list[str], list[str]]:
    ""
    base = base or DATA_ROOT
    ora = ora or time.time()
    rossi: list[str] = []
    gialli: list[str] = []
    for nome, minimo in PROTETTI.items():
        r = livello_radice(nome)
        if r is None:
            rossi.append(
                F(
                    f"protetto {nome} senza riga nel registro",
                    f"protected {nome} without a row in the registry",
                )
            )
        elif isinstance(r[0], int) and r[0] > minimo:
            rossi.append(
                F(
                    f"protetto {nome} a livello {r[0]}, sotto il suo minimo {minimo}",
                    f"protected {nome} at level {r[0]}, below its minimum {minimo}",
                )
            )
    for nome, (liv, motivo, _d, _u) in RADICI.items():
        if liv not in (1, 2, 3, 4, "work", "l3"):
            rossi.append(
                F(f"{nome}: livello inesistente {liv!r}", f"{nome}: nonexistent level {liv!r}")
            )
        if liv == 4 and not motivo.strip():
            rossi.append(F(f"{nome}: esclusa senza motivo", f"{nome}: excluded without a reason"))
    for f in FUORI:
        if f.livello not in (1, 2, 3, 4) or not f.motivo.strip():
            rossi.append(
                F(
                    f"sorgente fuori {f.nome}: livello {f.livello!r} o motivo mancante",
                    f"outside source {f.nome}: level {f.livello!r} or missing reason",
                )
            )
    chiuse = _sorgenti_chiuse()
    if chiuse is None:
        gialli.append(
            F(
                f"registro delle sorgenti illeggibile ({REGISTRO_SORGENTI}): chiuse non controllate",
                f"sources registry unreadable ({REGISTRO_SORGENTI}): closed ones not checked",
            )
        )
    else:
        for sid in chiuse:
            for nome in _radici_della_sorgente(sid):
                liv = RADICI[nome][0]
                if liv != 1:
                    rossi.append(
                        F(
                            f"sorgente chiusa {sid}: la radice {nome} e' a livello {liv}, una chiusa sta in L1",
                            f"closed source {sid}: root {nome} is at level {liv}, a closed one belongs in L1",
                        )
                    )
    rossi_p, gialli_p = _controlla_assegnazioni(base)
    rossi += rossi_p
    gialli += gialli_p
    if not base.exists():
        gialli.append(
            F(
                f"{base} non esiste su questa macchina: controllo saltato",
                f"{base} does not exist on this machine: check skipped",
            )
        )
        return rossi, gialli
    try:
        voci = [v for v in os.scandir(base) if v.is_dir() and not v.is_symlink()]
    except OSError as e:
        return rossi + [F(f"{base} non si legge: {e}", f"{base} cannot be read: {e}")], gialli
    for v in voci:
        if v.name in DIR_ESCLUSE or livello_radice(v.name) is not None:
            continue
        try:
            nata = v.stat().st_birthtime
        except (OSError, AttributeError):
            nata = v.stat().st_ctime
        ore = (ora - nata) / 3600
        peso = _peso(v.path)
        es = _esito_provvisorio(peso)
        if peso > PROVVISORIA_ROSSO:
            rossi.append(
                F(
                    f"cartella nuova senza livello oltre {PROVVISORIA_ROSSO // GIB} GiB: {v.name} (intanto L{es.livello})",
                    f"new folder without a level over {PROVVISORIA_ROSSO // GIB} GiB: {v.name} (meanwhile L{es.livello})",
                )
            )
            continue
        msg = F(
            f"cartella nuova senza livello: {v.name} (nata {ore:.0f} ore fa, {peso / GIB:.1f} GiB, intanto L{es.livello} provvisoria)",
            f"new folder without a level: {v.name} (born {ore:.0f} hours ago, {peso / GIB:.1f} GiB, meanwhile L{es.livello} provisional)",
        )
        (rossi if ore > ROSSO_RADICE_ORE else gialli).append(msg)
    return rossi, gialli


def _controlla_assegnazioni(base: Path) -> tuple[list[str], list[str]]:
    ""
    f = base / "state" / "backup" / "progetti.json"
    if not f.exists():
        return [], []
    try:
        progetti = json.loads(f.read_text())
    except (OSError, ValueError) as e:
        return [
            F(
                f"assegnazioni dei progetti illeggibili ({f}): {e}",
                f"project assignments unreadable ({f}): {e}",
            )
        ], []
    rossi, gialli = [], []
    for chiave, a in progetti.items():
        if not isinstance(a, dict):
            rossi.append(
                F(
                    f"assegnazione {chiave}: non e' un oggetto",
                    f"assignment {chiave}: not an object",
                )
            )
            continue
        if "minimo" in a and a["minimo"] not in (1, 2, 3):
            rossi.append(
                F(
                    f"assegnazione {chiave}: pavimento {a['minimo']!r}, va da 1 a 3",
                    f"assignment {chiave}: floor {a['minimo']!r}, it must be 1 to 3",
                )
            )
        if a.get("destinazioni") not in (None, "tutte", "usb"):
            rossi.append(
                F(
                    f"assegnazione {chiave}: destinazioni {a['destinazioni']!r} (tutte o usb)",
                    f"assignment {chiave}: destinations {a['destinazioni']!r} (“tutte” or “usb”)",
                )
            )
        if not str(a.get("perche", "")).strip():
            rossi.append(
                F(f"assegnazione {chiave}: senza perche'", f"assignment {chiave}: without a reason")
            )
        if not (base / "work" / chiave).is_dir():
            gialli.append(
                F(
                    f"assegnazione {chiave}: il progetto non c'e' in work/",
                    f"assignment {chiave}: the project is not in work/",
                )
            )
    return rossi, gialli


def sabota() -> bool:
    ""


    import tempfile

    presi: list[tuple[str, bool]] = []
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        (base / "knowledge").mkdir()
        rossi, _ = controlla(base)
        presi.append((F("pulito senza rossi", "clean with no reds"), not rossi))
        nuova = base / "cartella-nuova"
        nuova.mkdir()
        r_vecchia, _g = controlla(base, ora=time.time() + 100 * 3600)
        presi.append(
            (
                F("radice nuova vecchia in rosso", "new root past the time limit in red"),
                any("cartella-nuova" in x for x in r_vecchia),
            )
        )
        r_appena, g_appena = controlla(base)
        presi.append(
            (
                F("radice nuova appena nata in giallo", "new root just born in yellow"),
                not any("cartella-nuova" in x for x in r_appena)
                and any("cartella-nuova" in x for x in g_appena),
            )
        )
        (base / "state" / "backup").mkdir(parents=True)
        (base / "state" / "backup" / "progetti.json").write_text(
            json.dumps({"x/y": {"minimo": 4, "perche": "test"}})
        )
        presi.append(
            (
                F("pavimento 4 in rosso", "floor 4 in red"),
                any("x/y" in x for x in controlla(base)[0]),
            )
        )
    salvo = dict(RADICI)
    try:
        RADICI["attio"] = (4, F("spostata per sbaglio", "moved by mistake"), True, False)
        presi.append(
            (
                F("protetto abbassato", "protected root lowered"),
                any("attio" in x for x in controlla()[0]),
            )
        )
        RADICI["attio"] = salvo["attio"]
        RADICI["finta"] = (7, F("livello che non esiste", "nonexistent level"), False, False)
        presi.append(
            (
                F("livello inesistente", "nonexistent level"),
                any("finta" in x for x in controlla()[0]),
            )
        )
        del RADICI["finta"]
        RADICI["finta4"] = (4, " ", False, False)
        presi.append(
            (
                F("esclusa senza motivo", "excluded without a reason"),
                any("finta4" in x for x in controlla()[0]),
            )
        )
        del RADICI["finta4"]
        RADICI["chatgpt"] = (
            2,
            F("chiusa abbassata per sbaglio", "closed one lowered by mistake"),
            False,
            False,
        )
        presi.append(
            (
                F("chiusa fuori da L1", "closed source outside L1"),
                any("chatgpt" in x for x in controlla()[0]),
            )
        )
    finally:
        RADICI.clear()
        RADICI.update(salvo)

    wa = _esito_radice("whatsapp", "x/chat.db")
    presi.append(
        (
            F("whatsapp delicato e anche sul Drive", "whatsapp sensitive and also on the Drive"),
            bool(wa and wa.delicato and not wa.solo_usb),
        )
    )
    cl = _esito_radice("clinical", "x.pdf")
    presi.append(
        (F("clinica solo sul disco", "clinical data on disk only"), bool(cl and cl.solo_usb))
    )

    ctx = _Contesto(aperto=False, sintesi=True)
    presi.append(
        (
            F(f"input {T.it.di} mai a 4", f"input from {T.en.nome} never at 4"),
            classifica_work(
                f"fase2/{_SEG_RIFERIMENTI}/foto.png", 10, "foto.png", set(), ctx
            ).livello
            < 4,
        )
    )
    presi.append(
        (
            F("punto di ritorno mai a 4", "rollback point never at 4"),
            classifica_work("fase4/TL2/backup-live-01-01/x.json", 10, "x.json", set(), ctx).livello
            < 4,
        )
    )
    presi.append(
        (
            F("non riconosciuto mai a 4", "unrecognized never at 4"),
            classifica_work(
                "teams/A1/strano.bin", 10, "strano.bin", set(), _Contesto(aperto=True)
            ).livello
            < 4,
        )
    )

    senza_prova = {"livello": 4, "motivo": "test", "_prova": False}
    con_prova = {"livello": 4, "motivo": "test", "_prova": True}
    lav = "verifica/x.png"
    presi.append(
        (
            F("marcatore senza prova", "marker without proof"),
            classifica_work(lav, 10, "x.png", set(), replace(ctx, marcatore=senza_prova)).livello
            == 3,
        )
    )
    presi.append(
        (
            F("marcatore con prova", "marker with proof"),
            classifica_work(lav, 10, "x.png", set(), replace(ctx, marcatore=con_prova)).livello
            == 4,
        )
    )
    presi.append(
        (
            F(f"marcatore e input {T.it.di}", f"marker and input from {T.en.nome}"),
            classifica_work(
                f"{_SEG_RIFERIMENTI}/x.png", 10, "x.png", set(), replace(ctx, marcatore=con_prova)
            ).livello
            == 1,
        )
    )
    presi.append(
        (
            F("marcatore e delicato", "marker and sensitive"),
            classifica_work(
                lav, 10, "x.png", set(), replace(ctx, delicato=True, marcatore=con_prova)
            ).livello
            == 3,
        )
    )
    presi.append(
        (
            F("definitiva vuota non e' una prova", "empty final is not a proof"),
            not _prova_definitiva(Path("/"), ""),
        )
    )

    browser = replace(ctx, profilo=True, minimo=3, destinazioni="tutte")
    presi.append(
        (
            F("browser fuori anche col pavimento", "browser stays out even with the project floor"),
            classifica_work("p/Cookies", 10, "Cookies", set(), browser).livello == 4,
        )
    )

    with tempfile.TemporaryDirectory() as d:
        vivo, cop = Path(d) / "vivo.mp4", Path(d) / "copia.mp4"
        vivo.write_bytes(b"x" * 10)
        cop.write_bytes(b"x" * 10)
        os.utime(cop, (vivo.stat().st_atime, vivo.stat().st_mtime))
        dossier = Path(d) / "dossier"
        dossier.mkdir()
        presi.append(
            (
                F("copia uguale provata", "identical copy proven"),
                _copia_provata(str(vivo), cop.stat(), dossier),
            )
        )
        cop.write_bytes(b"y" * 11)
        presi.append(
            (
                F("copia diversa non provata", "different copy not proven"),
                not _copia_provata(str(vivo), cop.stat(), dossier),
            )
        )
        presi.append(
            (
                F("originale assente non prova", "a missing original proves nothing"),
                not _copia_provata(str(vivo) + ".no", cop.stat(), dossier),
            )
        )
        dentro = dossier / "x.mp4"
        dentro.write_bytes(b"y" * 11)
        os.utime(dentro, (cop.stat().st_atime, cop.stat().st_mtime))
        presi.append(
            (
                F(
                    "originale dentro il dossier non prova",
                    "an original inside the dossier proves nothing",
                ),
                not _copia_provata(str(dentro), cop.stat(), dossier),
            )
        )

    chiuso = _Contesto(aperto=False)
    presi.append(
        (
            f"replies of {_TITOLARE} in Inspiration in the daily folder",
            classifica_work(
                "archivio/lavorazione/x/RISPOSTE.json", 10, "RISPOSTE.json", set(), chiuso
            ).livello
            == 1,
        )
    )
    presi.append(
        (
            f"screenshots of {_TITOLARE} in the daily folder",
            classifica_work(f"{_SEG_SCHERMATE}/a.png", 10, "a.png", set(), chiuso).livello == 1,
        )
    )
    with tempfile.TemporaryDirectory() as d:
        g = Path(d) / ".git"
        (g / "objects" / "info").mkdir(parents=True)
        (g / "config").write_text("[core]\n")
        (g / "objects" / "info" / "alternates").write_text("/altro/repo/.git/objects\n")
        presi.append(
            (
                F(
                    "copia di repo con alternates non e' codice unico",
                    "repo copy with alternates is not unique code",
                ),
                not _repo_senza_remoto(d),
            )
        )

    with tempfile.TemporaryDirectory() as d:
        dossier = Path(d) / "2026-01-01-prova"
        for rel in ("sito/package.json", "sito/app.js", ".build/x.o", "build/build.py"):
            (dossier / rel).parent.mkdir(parents=True, exist_ok=True)
            (dossier / rel).write_text("x")
        esiti = {
            os.path.relpath(p, dossier): e
            for p, _s, e in _cammina_dossier(dossier, _Contesto(aperto=False, sintesi=True), 0.0)
        }
        presi.append(
            (
                F(
                    "package.json da solo non e' copia di repo",
                    "package.json alone is not a repo copy",
                ),
                bool(esiti)
                and not any(
                    e.regola.startswith(F("copia di repo", "repo copy")) for e in esiti.values()
                )
                and esiti.get("sito/app.js", Esito(4, "")).livello == 1,
            )
        )
        presi.append(
            (F(".build fuori ovunque", ".build left out everywhere"), ".build/x.o" not in esiti)
        )
        presi.append(
            (
                F("build fuori da un repo resta", "build outside a repo stays"),
                "build/build.py" in esiti,
            )
        )

        motivi = {k[5] for k in LASCIANO if k[0] == 3 or k[3] == 0}
        presi.append(
            (
                F(
                    "i byte che lasciano la copia di repo e le build tolte si contano",
                    "the bytes that leave the repo copy and the removed builds are counted",
                ),
                MOTIVO_SOLO_PACKAGE in motivi and MOTIVO_BUILD in motivi,
            )
        )

        vecchio = time.time() - 30 * GIORNO
        for p in dossier.rglob("*"):
            if p.is_file() and ".build" not in p.parts:
                os.utime(p, (vecchio, vecchio))
        presi.append(
            (
                F(
                    "una build che cambia tiene il dossier aperto",
                    "a build that changes keeps the dossier open",
                ),
                _info_dossier(dossier, time.time())[0],
            )
        )

    presi.append(
        (
            F(
                "build ignorata solo per la regola sul suo nome",
                "build ignored only by the rule on its name",
            ),
            _regola_sul_nome("**/build/", "build")
            and not _regola_sul_nome("runs/", "build")
            and not _regola_sul_nome("*", "build")
            and not _regola_sul_nome("!build", "build"),
        )
    )
    presi.append(
        (
            F(
                "repo senza remoto con pochi commit non scende col marcatore",
                "repo without a remote with few commits is not lowered by the marker",
            ),
            classifica_work(
                "src/a.py", 10, "a.py", set(), replace(ctx, repo_pochi=True, marcatore=con_prova)
            ).livello
            == 3,
        )
    )
    mancati = [nome for nome, ok in presi if not ok]
    for nome in mancati:
        print(F(f"   guasto non visto: {nome}", f"   undetected fault: {nome}"))
    return not mancati



def collaudo(base: Path | None = None) -> tuple[int, list[str]]:
    ""
    base = base or DATA_ROOT
    f = base / "state" / "backup" / "collaudo.json"
    try:
        casi = json.loads(f.read_text())["casi"]
    except (OSError, ValueError, KeyError):
        return 0, [F(f"elenco dei casi assente: {f}", f"list of cases missing: {f}")]
    errori = []
    controllati = 0
    for caso in casi:
        cartella = base / "work" / caso["percorso"]
        if not cartella.exists():
            errori.append(
                F(
                    f"caso sparito dal disco: {caso['percorso']}",
                    f"case vanished from disk: {caso['percorso']}",
                )
            )
            continue
        controllati += 1
        quattro = [
            str(p)
            for p, _s, e in cammina_cartella(cartella, base)
            if e.livello >= 4 and _conta_nel_caso(p, caso)
        ]
        if quattro:
            errori.append(
                F(
                    f"{caso['percorso']}: {len(quattro)} file a livello 4, es. {quattro[0]}",
                    f"{caso['percorso']}: {len(quattro)} files at level 4, e.g. {quattro[0]}",
                )
            )
    return controllati, errori


def _conta_nel_caso(p: Path, caso: dict) -> bool:
    filtro = caso.get("solo_estensioni")
    return not filtro or p.suffix.lower() in filtro


def _dentro(p: Path, cartella: Path) -> bool:
    return p == cartella or str(p).startswith(str(cartella).rstrip(os.sep) + os.sep)


def cammina_cartella(cartella: Path, base: Path | None = None) -> Iterator[tuple[Path, int, Esito]]:
    ""


    base = base or DATA_ROOT
    ora = time.time()
    voluta = Path(os.path.abspath(cartella.expanduser()))
    try:
        rel = voluta.resolve().relative_to(base.resolve())
    except ValueError:

        a_mano = any(
            f.a_mano and (_dentro(voluta, f.base) or _dentro(f.base, voluta)) for f in FUORI
        )
        for _n, p, s, e in cammina_fuori(ora, a_mano=a_mano):
            if _dentro(p, voluta):
                yield p, s, e
        return
    if not rel.parts:
        yield from cammina(base, ora)
        return
    dentro = base / rel
    solo = rel.parts[1:4] if rel.parts[0] == "work" else ()
    for p, s, e in _voce_radice(
        base / rel.parts[0], ora, _registro_place(), _assegnazioni_progetti(base), solo
    ):
        if _dentro(p, dentro):
            yield p, s, e


def esito_di(percorso: Path) -> Esito | None:
    ""


    voluto = Path(os.path.abspath(percorso.expanduser()))
    for p, _s, e in cammina_cartella(voluto):
        if p == voluto:
            return e
    return None


def elenco(
    livello: int,
    destinazione: str,
    ora: float | None = None,
    al_passo: Callable[[], None] | None = None,
    a_mano: bool = False,
) -> Iterator[tuple[str, Path, int, Esito]]:
    ""









    if destinazione not in ("disco", "drive"):
        raise ValueError(
            F(
                f"destinazione {destinazione!r}: disco o drive",
                f"destination {destinazione!r}: disco or drive",
            )
        )
    ora = ora or time.time()
    prima = list(_PASSO)
    if al_passo is not None:
        _PASSO[:] = [al_passo, 0]

    LASCIANO.clear()
    try:
        for p, s, e in cammina(DATA_ROOT, ora):
            if e.livello == livello and not (destinazione == "drive" and e.solo_usb):
                yield "sbk-data", p, s, e
        for nome, p, s, e in cammina_fuori(ora, a_mano=a_mano):
            if e.livello == livello and not (destinazione == "drive" and e.solo_usb):
                yield nome, p, s, e
    finally:
        _PASSO[:] = prima


def assegna(progetto: str, minimo: int | None, destinazioni: str | None, perche: str) -> dict:
    ""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9-]*", progetto):
        frase = F(
            f"progetto {progetto!r}: serve <organizzazione>/<progetto>, come le cartelle di work/",
            f"project {progetto!r}: it needs <organization>/<project>, like the folders in work/",
        )
        raise ValueError(frase)
    if not (WORK / progetto).is_dir():
        raise ValueError(F(f"{WORK / progetto} non esiste", f"{WORK / progetto} does not exist"))
    if minimo is not None and minimo not in (1, 2, 3):
        raise ValueError(
            F(
                "il pavimento va da 1 a 3 (a 4 non c'e' pavimento)",
                "the floor is 1 to 3 (there is no floor at 4)",
            )
        )
    if destinazioni not in (None, "tutte", "usb"):
        raise ValueError(F("destinazioni: tutte o usb", "destinations: “tutte” or “usb”"))
    if not perche.strip():
        raise ValueError(
            F("serve il perche', in una frase", "a reason is required, in one sentence")
        )
    progetti = _assegnazioni_progetti(STATO.parent.parent)
    voce = dict(progetti.get(progetto, {}))
    if minimo is not None:
        voce["minimo"] = minimo
    if destinazioni is not None:
        voce["destinazioni"] = destinazioni
    voce["perche"] = perche.strip()
    voce["data"] = time.strftime("%Y-%m-%d")
    progetti[progetto] = voce
    STATO.mkdir(parents=True, exist_ok=True)
    tmp = STATO / "progetti.json.parziale"
    tmp.write_text(json.dumps(progetti, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, STATO / "progetti.json")
    return voce


def main() -> int:
    ap = argparse.ArgumentParser(
        description=((__doc__ or "").strip().splitlines() or ["Backup level of every file in the data root"])[0]
    )
    # English values on the command line; the code keeps its own (disco/drive, tutte/usb).
    dest_value = {"disk": "disco", "disco": "disco", "drive": "drive"}
    dests_value = {"all": "tutte", "tutte": "tutte", "usb": "usb"}
    ap.add_argument(
        "--check", dest="controlla", action="store_true", help="the rules: every data-root folder has a level"
    )
    ap.add_argument(
        "--self-test", dest="sabota", action="store_true", help="plant faults and prove --check sees them"
    )
    ap.add_argument("--where", dest="dove", type=Path, metavar="PATH", help="level and rule for a file or a folder")
    ap.add_argument(
        "--summary", dest="riepilogo", action="store_true", help="size per level and per source"
    )
    ap.add_argument("--test", dest="collaudo", action="store_true", help="the rules against known cases")
    ap.add_argument(
        "--list", dest="elenco", type=int, choices=(1, 2, 3), help="paths of one level, one per line"
    )
    ap.add_argument(
        "--destination",
        dest="destinazione",
        type=lambda v: dest_value.get(v, v),
        choices=("disco", "drive"),
        metavar="{disk,drive}",
        default="disco",
        help="with --list: disk (everything) or drive (leaves out USB-only files)",
    )
    ap.add_argument("-0", dest="nul", action="store_true", help="with --list: separated by NUL")
    ap.add_argument(
        "--assign", dest="assegna", metavar="ORG/PROJECT", help="give a work project its own backup rule"
    )
    ap.add_argument("--floor", dest="minimo", type=int, metavar="N", help="with --assign: the lowest level, 1 to 3")
    ap.add_argument(
        "--destinations",
        dest="destinazioni",
        type=lambda v: dests_value.get(v, v),
        choices=("tutte", "usb"),
        metavar="{all,usb}",
        help="with --assign: all destinations, or USB only",
    )
    ap.add_argument("--reason", dest="perche", default="", metavar="TEXT", help="with --assign: why, in one sentence")
    # Older Italian names, kept as hidden aliases.
    ap.add_argument("--controlla", dest="controlla", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--sabota", dest="sabota", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--dove", dest="dove", type=Path, help=argparse.SUPPRESS)
    ap.add_argument("--riepilogo", dest="riepilogo", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--collaudo", dest="collaudo", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--elenco", dest="elenco", type=int, choices=(1, 2, 3), help=argparse.SUPPRESS)
    ap.add_argument(
        "--destinazione",
        dest="destinazione",
        type=lambda v: dest_value.get(v, v),
        choices=("disco", "drive"),
        help=argparse.SUPPRESS,
    )
    ap.add_argument("--assegna", dest="assegna", help=argparse.SUPPRESS)
    ap.add_argument("--minimo", dest="minimo", type=int, help=argparse.SUPPRESS)
    ap.add_argument(
        "--destinazioni",
        dest="destinazioni",
        type=lambda v: dests_value.get(v, v),
        choices=("tutte", "usb"),
        help=argparse.SUPPRESS,
    )
    ap.add_argument("--perche", dest="perche", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.assegna:
        try:
            voce = assegna(args.assegna, args.minimo, args.destinazioni, args.perche)
        except ValueError as e:
            print(f"⛔ {e}")
            return 2
        print(f"✅ {args.assegna}: {json.dumps(voce, ensure_ascii=False)}")
        return 0
    if args.elenco:
        fine = "\0" if args.nul else "\n"
        for _n, p, _s, _e in elenco(args.elenco, args.destinazione):
            sys.stdout.write(f"{p}{fine}")
        return 0
    if args.sabota:
        ok = sabota()
        print(
            F(
                "✅ il guardiano dei livelli vede i guasti piantati",
                "✅ the levels guardian sees the planted faults",
            )
            if ok
            else F(
                "⛔ il guardiano dei livelli NON vede un guasto",
                "⛔ the levels guardian does NOT see a fault",
            )
        )
        if not ok:
            return 1
    if args.controlla or not any((args.sabota, args.dove, args.riepilogo, args.collaudo)):
        rossi, gialli = controlla()
        for g in gialli:
            print(f"🟡 {g}")
        for r in rossi:
            print(f"🔴 {r}")
        if rossi:
            print(
                F(
                    "   aggiungi la riga in RADICI di tools/infrastructure/sb_livelli.py (livello e motivo)",
                    "   add the row to RADICI in tools/infrastructure/sb_livelli.py (level and reason)",
                )
            )
            return 2
        print(
            F(
                f"✅ livelli del backup: {len(RADICI)} radici nel registro, nessun rosso",
                f"✅ backup levels: {len(RADICI)} roots in the registry, no reds",
            )
        )
    if args.dove:
        voluta = Path(os.path.abspath(args.dove.expanduser()))
        conta = defaultdict(lambda: [0, 0])
        esempio: dict[tuple, Path] = {}
        LASCIANO.clear()
        for p, s, e in cammina_cartella(args.dove):
            k = (e.livello, e.regola, e.solo_usb)
            conta[k][0] += s
            conta[k][1] += 1
            esempio.setdefault(k, p)
        for (liv, regola, usb), (b, n) in sorted(
            conta.items(), key=lambda kv: (kv[0][0], -kv[1][0])
        ):
            es = F(
                f"es. {esempio[(liv, regola, usb)].name}",
                f"e.g. {esempio[(liv, regola, usb)].name}",
            )
            print(
                F(
                    f"L{liv}{' usb' if usb else '    '} {b / GIB:7.2f} GiB {n:7d} file  {regola}  ({es})",
                    f"L{liv}{' usb' if usb else '    '} {b / GIB:7.2f} GiB {n:7d} files  {regola}  ({es})",
                )
            )


        per_motivo: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
        for (lp, rp, _up, lo, _uo, motivo, _g, _ro), (n, b) in LASCIANO.items():
            per_motivo[(lp, rp, lo, motivo)][0] += n
            per_motivo[(lp, rp, lo, motivo)][1] += b
        for (lp, rp, lo, motivo), (n, b) in sorted(per_motivo.items(), key=lambda kv: -kv[1][1]):
            print(
                F(
                    f"lascia L{lp}→{'fuori' if lo == 0 else f'L{lo}'} {b / GIB:7.2f} GiB {n:7d} file  {rp}  ({motivo})",
                    f"leaves L{lp}→{'out' if lo == 0 else f'L{lo}'} {b / GIB:7.2f} GiB {n:7d} files  {rp}  ({motivo})",
                )
            )
    if args.collaudo:
        n, errori = collaudo()
        for e in errori:
            print(f"⛔ {e}")
        print(
            F(
                f"collaudo: {n} casi controllati, {len(errori)} errori",
                f"test: {n} cases checked, {len(errori)} errors",
            )
        )
        if errori:
            return 1
    if args.riepilogo:
        tot = defaultdict(lambda: [0, 0])
        per_fonte = defaultdict(lambda: [0, 0])
        speciali = defaultdict(int)
        for _p, s, e in cammina():
            tot[(e.livello, e.solo_usb)][0] += s
            tot[(e.livello, e.solo_usb)][1] += 1
            per_fonte[("sbk-data", e.livello)][0] += s
            per_fonte[("sbk-data", e.livello)][1] += 1
            if e.regola.startswith(F("collegamento simbolico", "symbolic link")):
                speciali[F("collegamenti simbolici", "symbolic links")] += 1
            elif e.regola.startswith(F("marcatore", "marker")):
                speciali[e.regola] += 1
            elif e.regola.startswith(F("radice nuova", "new root")):
                speciali[
                    F("file in radici nuove senza livello", "files in new roots without a level")
                ] += 1
        for n, _p, s, e in cammina_fuori():
            tot[(e.livello, e.solo_usb)][0] += s
            tot[(e.livello, e.solo_usb)][1] += 1
            per_fonte[(n, e.livello)][0] += s
            per_fonte[(n, e.livello)][1] += 1
        for (liv, usb), (b, n) in sorted(tot.items()):
            print(
                F(
                    f"L{liv}{' solo disco USB' if usb else ''}: {b / GIB:.1f} GiB, {n} file",
                    f"L{liv}{' USB disk only' if usb else ''}: {b / GIB:.1f} GiB, {n} files",
                )
            )
        print(F("per sorgente:", "by source:"))
        for (fonte, liv), (b, n) in sorted(per_fonte.items()):
            print(
                F(
                    f"  {fonte:<22} L{liv} {b / GIB:7.2f} GiB {n:8d} file",
                    f"  {fonte:<22} L{liv} {b / GIB:7.2f} GiB {n:8d} files",
                )
            )
        for k, n in sorted(speciali.items()):
            print(f"  {k}: {n}")
        for f in FUORI:
            if f.a_mano:
                print(
                    F(
                        f"  {f.nome:<22} L{f.livello} non contata: il giro non la apre, si copia a mano",
                        f"  {f.nome:<22} L{f.livello} not counted: the run does not open it, it is copied by hand",
                    )
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())

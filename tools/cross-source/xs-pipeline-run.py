#!/usr/bin/env python3
"""Pipeline runner: runs the L1, L2 and L3 stages in order with checkpoints, change detection, a failure queue and
metrics. --ingest rereads the sources on disk up to the knowledge base without paid stages, --propagate and
--rebuild run L2+L3 only, --all runs the whole chain and asks before any paid stage (--allow-spend or
SBK_ALLOW_SPEND gives consent up front). --dry-run prints the plan.
"""

















from __future__ import annotations

import argparse
import json
import logging
import os
import re
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import copia_ferma  # noqa: E402

from sbk_config import (
    DATA_ROOT,
    ENABLED_SOURCES,
    ENRICHED_DIR,
    KB_SILENZIO_GIORNI,
    KNOWLEDGE_LAST_EXTRACTION_FILE,
    MARCA_PORTA_CHIUSA,
    RIGA_INVARIATO,
    VARIABILE_FILE_ATTESI,
    acquire_pid_lock,
    kb_giorni_di_silenzio,
    release_pid_lock,
    safe_write_json,
    source_enabled,
    source_listed,
)

log = logging.getLogger("sbk-pipeline")


# L1 stages that belong to a source with another name (for enabled_sources).
_FONTE_DELLO_STADIO = {
    "personio_assenze": "personio",
    "email_allegati": "email",
    "docusign_pdf": "docusign",
    "wa_extract_docs": "whatsapp",
    "wa_extract_photos": "whatsapp",
    "l1_speaker_analysis": "plaud",
    "plaud_speakers": "plaud",
    "github_intake": "github",
}

# Plugins that write into the kernel's mail and calendar slots: listing one of them in
# enabled_sources also keeps the email and calendar stages (these two only, not
# email_allegati, which reads Gmail mailboxes) that read their files.
_ANCHE_PER = {
    "email": ("microsoft365", "imap-caldav"),
    "calendar": ("microsoft365", "imap-caldav"),
}


# Sources whose L1 runs only when enabled_sources names them: an empty list does not switch
# them on. chatgpt is closed in the registry (replaced by the ai-history source); its L1 stays
# for whoever imported a ChatGPT export and lists "chatgpt".
_SOLO_SE_ELENCATE = frozenset({"chatgpt"})


def _solo_abilitate(scripts: dict, saltate: set[str]) -> dict:
    """Keep the L1 stages of the sources in sbk.config.json enabled_sources.

    Empty or missing enabled_sources = every stage (the behaviour before the
    field was read), except the sources in _SOLO_SE_ELENCATE, which need to be
    listed. The names left out go into `saltate`, for the log.
    """
    tenute = {}
    for k, v in scripts.items():
        fonte = _FONTE_DELLO_STADIO.get(k, k)
        if fonte in _SOLO_SE_ELENCATE:
            tenuta = source_listed(fonte)
        else:
            tenuta = source_enabled(fonte) or any(
                source_enabled(p) for p in _ANCHE_PER.get(k, ())
            )
        if tenuta:
            tenute[k] = v
        else:
            saltate.add(_FONTE_DELLO_STADIO.get(k, k))
    return tenute


def _fasi_fuori_elenco(
    prima: dict[str, set[str]], pre: dict, base: dict, dep: dict, wa: dict
) -> list[str]:
    """The L1 phase ids that had scripts but kept none because of enabled_sources."""
    fuori: list[str] = []
    for chiave, fase in (("personio", "l1_personio"), ("personio_assenze", "l1_personio_assenze")):
        if chiave in prima["pre"] and chiave not in pre:
            fuori.append(fase)
    if prima["base"] and not base:
        fuori.append("l1_phase1")
    if "plaud" in prima["dep"] and "plaud" not in dep:
        fuori.append("l1_speaker_analysis")
    if prima["dep"] and not dep:
        fuori.append("l1_phase2")
    if prima.get("wa") and not wa:
        fuori.append("l1_phase3_wa_deep")
    return fuori


def _non_ancora_scaricata(stadio: str) -> bool:
    """True when the source of this L1 stage has no folder under the data root yet."""
    return not _l0_dir(_FONTE_DELLO_STADIO.get(stadio, stadio)).exists()


def _togli_mai_scaricate(scripts: dict) -> tuple[dict, list[str]]:
    """Split off the L1 stages whose source was never downloaded or imported (no folder)."""
    via = sorted(k for k in scripts if _non_ancora_scaricata(k))
    return {k: v for k, v in scripts.items() if k not in via}, via


def _rubrica_con_persone() -> bool:
    """True when contacts-merged.parquet exists and has at least one row.

    A book with 0 rows (a first install whose sources only enrich people, LinkedIn alone for
    example) counts as no book: the stages after the merge have nobody to read.
    """
    path = ENRICHED_DIR / "contacts-merged.parquet"
    if not path.exists():
        return False
    try:
        import pyarrow.parquet as pq

        return pq.ParquetFile(path).metadata.num_rows > 0
    except Exception:  # noqa: BLE001 — unreadable: the stages after the merge say why
        return True



SCRIPTS = {
    "l2_merge": _THIS_DIR / "xs-l2-merge.py",
    "l2_entity_map_cleanup": _THIS_DIR / "xs-l2-entity-map-cleanup.py",


    "l2_people_universe": _THIS_DIR / "xs-l2-people-universe.py",
    "l2_entity_resolve": _THIS_DIR / "xs-l2-entity-resolve.py",
    "l2_entity_boost": _THIS_DIR / "xs-l2-entity-boost.py",
    "l2_duckdb": _THIS_DIR / "xs-l2-duckdb-setup.py",
    "l2_sqi": _THIS_DIR / "xs-l2-signal-quality.py",
    "l2_attachment_discovery": _THIS_DIR / "xs-l2-attachment-discovery.py",
    "l2_person_deep_context": _THIS_DIR / "xs-l2-person-deep-context.py",


    "l1_inventario": _THIS_DIR / "xs-l1-inventario.py",
    "l2_knowledge_extract": _THIS_DIR / "xs-l2-knowledge-extract.py",


    "l2_ricorrenze": _THIS_DIR / "xs-l2-birthdays.py",
    "l3_calendario_ricorrenze": _THIS_DIR / "xs-l3-birthday-calendar.py",




    "l2_episodes": _THIS_DIR / "xs-l2-episodes.py",
    "l2_calendar_episodes": _THIS_DIR / "xs-l2-calendar-episodes.py",


    "l2_plaud_incontri": _THIS_DIR / "xs-l2-plaud-incontri.py",


    "l2_riunioni_incontri": _THIS_DIR / "xs-l2-riunioni-incontri.py",


    "l2_temi_legami": _THIS_DIR / "xs-l2-temi-legami.py",
    "l2_email_participants": _THIS_DIR / "xs-l2-email-participants.py",
    "l2_knows": _THIS_DIR / "xs-l2-knows.py",
    "l3_subject_index": _THIS_DIR / "xs-l3-knows-query.py",
    "l3_extract": _THIS_DIR / "xs-l3-extract.py",
    "l3_extract_rel": _THIS_DIR / "xs-l3-extract-relationships.py",
    "l3_shadow": _THIS_DIR / "xs-l3-shadow-extract.py",
    "l3_graph": _THIS_DIR / "xs-l3-graph.py",
    "l3_fact_index": _THIS_DIR / "xs-l3-fact-index.py",
    "l3_index": _THIS_DIR / "xs-l3-index.py",
    "l3_decay": _THIS_DIR / "xs-l3-decay.py",
    "l3_deep_extract": _THIS_DIR / "xs-l3-deep-extract.py",
    "freshness": _THIS_DIR / "xs-util-freshness.py",
    "pipeline_status": _THIS_DIR / "xs-util-pipeline-status.py",

    "rq_00_weights": _THIS_DIR / "rq-00-weight-interactions.py",


    "l1_speaker_analysis": _TOOLS_DIR / "plaud" / "pl-analyze-speakers.py",

    "l1_personio": _TOOLS_DIR / "personio" / "pe-l1-enrich.py",
    "l1_personio_assenze": _TOOLS_DIR / "personio" / "pe-l2-absences-daily.py",





    "rq_01_decay": _THIS_DIR / "rq-01-decay-engine.py",
    "rq_02b_signals": _THIS_DIR / "rq-02b-extract-signals.py",
    "rq_03_types": _THIS_DIR / "rq-03-type-detection.py",
    "rq_02_scoring": _THIS_DIR / "rq-02-scoring.py",

    "rqv4_bridge": _THIS_DIR / "rq_entity_bridge.py",
    "rqv4_backfill": _THIS_DIR / "rq-05-backfill-events.py",
    "rqv4_content_quality": _THIS_DIR / "rq-06-backfill-content-quality.py",
    "rqv4_snapshot": _THIS_DIR / "rq-daily-snapshot.py",




    "audio_prepara": _TOOLS_DIR / "plaud" / "pl_giro.py",
    "audio_indice": _TOOLS_DIR / "audio" / "au-indice.py",
    "plaud_letture": _TOOLS_DIR / "plaud" / "pl_letture_stadio.py",
    "audio_chiudi": _TOOLS_DIR / "plaud" / "pl_giro.py",
    "audio_indice_fine": _TOOLS_DIR / "audio" / "au-indice.py",


    "l2_incroci_calendario": _TOOLS_DIR / "plaud" / "pl_incroci_calendario.py",

    "l3_temi_riunioni": _THIS_DIR / "xs-l3-temi-riunioni.py",
}



























L1_SCRIPTS_PRE = {
    "personio": _TOOLS_DIR / "personio" / "pe-l1-enrich.py",
    "personio_assenze": _TOOLS_DIR / "personio" / "pe-l2-absences-daily.py",
}


L1_SCRIPTS_BASE = {
    "email": _TOOLS_DIR / "email" / "em-l1-enrich.py",

    "email_allegati": _TOOLS_DIR / "email" / "em-l1-allegati.py",

    "calendar": _TOOLS_DIR / "calendar" / "ca-l1-extract.py",
    "attio": _TOOLS_DIR / "attio" / "at-l1-enrich.py",



    "clickup": _TOOLS_DIR / "clickup" / "cu-l1-enrich.py",




    "whoop": _TOOLS_DIR / "whoop" / "wp-l1-process.py",



    "slack": _TOOLS_DIR / "slack" / "sl-l1-enrich.py",
    "notion": _TOOLS_DIR / "notion" / "no-l1-enrich.py",
    "gdrive": _TOOLS_DIR / "gdrive" / "gd-l1-enrich.py",
    "linkedin": _TOOLS_DIR / "linkedin" / "li-l1-enrich.py",
    "docusign": _TOOLS_DIR / "docusign" / "ds-l1-enrich.py",

    "docusign_pdf": _TOOLS_DIR / "docusign" / "ds-l1-pdf.py",
    "chatgpt": _TOOLS_DIR / "chatgpt" / "cg-l1-enrich.py",
    "whatsapp": _TOOLS_DIR / "whatsapp" / "wa-l1-enrich.py",
    "voicememos": _TOOLS_DIR / "voice-memos" / "vm-l1-enrich.py",
    # plugins that write the generic intake (<data root>/<plugin>/processed/plugin-*.parquet,
    # read by plugin_intake.py in l2_merge and l2_knowledge_extract)
    "zoom": _TOOLS_DIR / "zoom" / "zm-l1-enrich.py",
    "github_intake": _TOOLS_DIR / "github" / "gh-l1-enrich.py",
    "databases": _TOOLS_DIR / "databases" / "db-l1-enrich.py",
    "hubspot": _TOOLS_DIR / "hubspot" / "hs-l1-enrich.py",
    "pipedrive": _TOOLS_DIR / "pipedrive" / "pd-l1-enrich.py",
    "fireflies": _TOOLS_DIR / "fireflies" / "ff-l1-enrich.py",
    "fathom": _TOOLS_DIR / "fathom" / "fa-l1-enrich.py",
    "granola": _TOOLS_DIR / "granola" / "gr-l1-enrich.py",
    "telegram": _TOOLS_DIR / "telegram" / "tg-l1-enrich.py",
    "teams": _TOOLS_DIR / "teams" / "tm-l1-enrich.py",
    "atlassian": _TOOLS_DIR / "atlassian" / "as-l1-enrich.py",
    "linear": _TOOLS_DIR / "linear" / "ln-l1-enrich.py",
    # the address-book plugin writes the kernel's slot contacts/contacts.parquet and then runs
    # the kernel step xs-l1-contacts-enrich.py itself (contacts-iphone.parquet, read by l2_merge)
    "contacts": _TOOLS_DIR / "contacts" / "ct-l1-enrich.py",
}




L1_SCRIPTS_DEPENDENT = {
    "tactiq": _TOOLS_DIR / "tactiq" / "tq-l1-enrich.py",
    "plaud": _TOOLS_DIR / "plaud" / "pl-l1-enrich.py",
}


# WhatsApp extras: documents and photos pulled out of the exported chats. Not set up or tested by
# the author, so they never run in a default --ingest or --all: only with --whatsapp-extras.
L1_SCRIPTS_WA_DEEP = {
    "wa_extract_docs": _TOOLS_DIR / "whatsapp" / "wa-l1-extract-docs.py",
    "wa_extract_photos": _TOOLS_DIR / "whatsapp" / "wa-l1-extract-photos.py",
}

# Stages of tipo "a_richiesta" that this run switched on (filled by main() from the flags).
STADI_A_RICHIESTA_ACCESI: set[str] = set()






L1_SCRIPTS_SPEAKERS = {
    "plaud_speakers": _TOOLS_DIR / "plaud" / "pl-analyze-speakers.py",
}







L1_INCREMENTAL = {
    "email",
    "email_allegati",
    "docusign_pdf",
    "calendar",
    "slack",
    "gdrive",
    "linkedin",
    "plaud",
    "whatsapp",
}


def argomenti_l1(name: str) -> list[str]:
    ""

    extra = ["--incremental"] if name in L1_INCREMENTAL else []
    if name == "plaud":
        extra.insert(0, "full")
    return extra

























STEP_TIMEOUT_DEFAULT_S = 30 * 60
















L1_PHASE_TIMEOUT_S = 3600






L1_TIMEOUT_OVERRIDE_S: dict[str, int] = {
    "gdrive": 3 * 3600,
}


def _durate_lavorate() -> dict[str, list[float]]:
    ""


    global _DURATE_LAVORATE
    if _DURATE_LAVORATE is None:
        try:
            import stima_run


            questo = sys.modules[__name__]

            _DURATE_LAVORATE = stima_run.durate_in_liste(
                lavorate=True,
                nomi=stima_run.nomi_del_catalogo(questo),
                letture=stima_run.letture_del_catalogo(questo),
            )
        except Exception:  # noqa: BLE001
            _DURATE_LAVORATE = {}
    return _DURATE_LAVORATE


_DURATE_LAVORATE: dict[str, list[float]] | None = None


def tetto_di(
    passo, durate: dict[str, list[float]] | None = None, *, scadenza_s: float | None = None
):
    ""




    import tetti

    durate = _durate_lavorate() if durate is None else durate
    return tetti.regola(
        STEP_TIMEOUT_DEFAULT_S,
        durate.get(passo.id, []),
        minimo_s=passo.tetto_minimo_s,
        perche=passo.tetto_perche,
        scadenza_s=scadenza_s,
    )


def tetto_l1(name: str, durate: dict[str, list[float]] | None = None):
    ""

    import tetti

    durate = _durate_lavorate() if durate is None else durate
    return tetti.regola(
        L1_TIMEOUT_OVERRIDE_S.get(name, L1_PHASE_TIMEOUT_S), durate.get(f"l1:{name}", [])
    )


def _timeout_step(name: str) -> int:
    ""
    passo = next((p for p in CATENA if p.nome == name), None)
    if passo is None:
        return STEP_TIMEOUT_DEFAULT_S
    return tetto_di(passo).secondi



PIPELINE_CHECKPOINT = DATA_ROOT / "l3" / "pipeline-checkpoint.json"





L1_ESITO_FILE = DATA_ROOT / "system" / "l1-ultimo-esito.json"



CANCELLO_SPESA_FILE = DATA_ROOT / "system" / "cancello-spesa.json"




L1_FINGERPRINT_OWNER = "orchestrator"

L1_FINGERPRINT_SOURCES = ("email", "slack", "attio")


class _IntakePiuRecente:
    """The newest plugin intake file (<data root>/*/processed/plugin-*.parquet).

    WATCHED_FILES holds one path per channel, while the generic intake is one pair of
    files per plugin: this stands in for a Path (exists, stat) and looks at the files
    each time it is asked, so a plugin that rewrites its intake files marks l2_merge and
    l2_knowledge_extract to redo in a --propagate run.
    """

    def _piu_recente(self) -> Path | None:
        import plugin_intake

        files = plugin_intake.contact_files(DATA_ROOT) + plugin_intake.interaction_files(
            DATA_ROOT
        )
        tempi = []
        for f in files:
            try:
                tempi.append((f.stat().st_mtime, f))
            except OSError:
                continue
        return max(tempi)[1] if tempi else None

    def exists(self) -> bool:
        return self._piu_recente() is not None

    def stat(self):
        f = self._piu_recente()
        if f is None:
            raise FileNotFoundError(str(DATA_ROOT / "*" / "processed" / "plugin-*.parquet"))
        return f.stat()

    def __str__(self) -> str:
        return str(DATA_ROOT / "*" / "processed" / "plugin-*.parquet")


WATCHED_FILES = {
    "contacts_merged": ENRICHED_DIR / "contacts-merged.parquet",
    "entity_map": ENRICHED_DIR / "entity-map.json",
    "interactions": ENRICHED_DIR / "interactions.parquet",
    "relationship_facts": DATA_ROOT / "l3" / "nlp" / "relationship-facts.parquet",
    "plugin_intake": _IntakePiuRecente(),
    # the address book the kernel step xs-l1-contacts-enrich.py writes (run by the contacts
    # plugin's L1, or by hand after microsoft365 filled the slot)
    "contacts_iphone": DATA_ROOT / "contacts" / "processed" / "contacts-iphone.parquet",


    "deep_facts": DATA_ROOT / "l3" / "nlp" / "deep-facts.parquet",
}





















WATCHED_CONSUMERS: dict[str, tuple[str, ...]] = {
    "contacts_merged": ("l3_graph", "l3_index", "l2_knowledge_extract"),
    "entity_map": ("l2_merge",),
    "interactions": ("l2_merge",),


    "relationship_facts": ("l3_fact_index", "l2_knowledge_extract"),
    "deep_facts": ("l2_knowledge_extract",),
    "plugin_intake": ("l2_merge", "l2_knowledge_extract"),
    "contacts_iphone": ("l2_merge",),
}




CANALI_EXTRA_CONSUMERS: dict[str, tuple[str, ...]] = {
    "l1_fingerprints": ("l2_merge",),
}


def canali_consumatori() -> dict[str, tuple[str, ...]]:
    ""
    return {**WATCHED_CONSUMERS, **CANALI_EXTRA_CONSUMERS}


def stadi_da_rifare(changes: dict[str, bool]) -> dict[str, bool]:
    ""
















    rifare: dict[str, bool] = {}
    for canale, consumatori in canali_consumatori().items():
        if changes.get(canale):
            for stadio in consumatori:
                rifare[stadio] = True
    return rifare







STADI_AUDIO = ("audio_prepara", "audio_indice", "audio_chiudi", "audio_indice_fine")



_INGRESSI_INDICE_AUDIO = (
    "plaud/raw",
    "tactiq/raw",
    "voice-memos/transcripts",
    "gdrive/gdrive-index.json",
    "attio*/transcripts",
    "plaud/quadro/quadro.json",
    "plaud/quadro/letture-cieche.json",
    "audio/legami.jsonl",
    "audio/identita-owner.jsonl",
)
_INGRESSI_QUADRO_PLAUD = (
    "plaud/raw",
    "plaud/note-owner",
    "plaud/riassunti",
    "plaud/quadro/conferme-owner.jsonl",
    "plaud/quadro/risposte-libere.jsonl",
    "audio/identita-owner.jsonl",
)


def derivati_negli_scarichi() -> tuple[str, ...]:
    ""



    return tuple(
        sorted(
            rel
            for a in ARTEFATTI.values()
            if a.dentro_l0_di
            for rel in (a.percorso, *a.altri)
            if "*" not in rel
        )
    )


def _piu_recente(radice: Path, relativi: tuple[str, ...]) -> float:
    ""




    derivati = [radice / d for d in derivati_negli_scarichi()]
    ultima = 0.0
    for rel in relativi:
        for p in radice.glob(rel) if "*" in rel else [radice / rel]:
            ultima = max(ultima, _registro_l0.data_dello_scarico(p, derivati))
    return ultima


def _lotti_da_chiudere(radice: Path) -> list[str]:
    ""


    fuori = []
    for g in sorted((radice / "plaud" / "lotti").glob("*/giro.json")):
        try:
            giro = json.loads(g.read_text(encoding="utf-8"))
            passi = giro.get("passi") or {}
        except (OSError, ValueError, AttributeError):
            continue
        stato = {k: (v or {}).get("stato") for k, v in passi.items() if isinstance(v, dict)}
        if (stato.get("pronto") == "fatto" and stato.get("rigenera") != "fatto") or giro.get(
            "scrittura_su_plaud"
        ) == "rimandata":
            fuori.append(g.parent.name)
    return fuori


def novita_audio(radice: Path | None = None) -> dict[str, str]:
    ""

    radice = Path(radice or DATA_ROOT)
    fuori: dict[str, str] = {}
    quadro = _piu_recente(radice, ("plaud/quadro/quadro.json",))
    if not quadro or _piu_recente(radice, _INGRESSI_QUADRO_PLAUD) > quadro:
        fuori["audio_prepara"] = "Plaud download or answers newer than the overview"
    scelte = _piu_recente(radice, ("audio/indice/scelte.json",))
    if not scelte or _piu_recente(radice, _INGRESSI_INDICE_AUDIO) > scelte:
        fuori["audio_indice"] = "captures or links newer than the area index"
    elif "audio_prepara" in fuori:
        fuori["audio_indice"] = "the Plaud run redoes the overview in this run"
    if lotti := _lotti_da_chiudere(radice):
        fuori["audio_chiudi"] = f"lotti da chiudere: {', '.join(lotti)}"
    if "audio_indice" in fuori or "audio_chiudi" in fuori:
        fuori["audio_indice_fine"] = "the area index changes in this run"
    return fuori





















MODI = ("propaga", "ricostruisci", "ingest", "tutto")

# The English flag of each command. The internal names above stay; the Italian --<modo> is kept
# as a hidden alias so older scripts, the app and the monitor keep working.
FLAG_MODO = {
    "propaga": "--propagate",
    "ricostruisci": "--rebuild",
    "ingest": "--ingest",
    "tutto": "--all",
}
MODO_DA_FLAG = {**{v: k for k, v in FLAG_MODO.items()}, **{f"--{k}": k for k in FLAG_MODO}}

# English labels for the skip reasons and the preconditions, for what the run prints. The codes
# themselves stay (they are read back from the logs).
MOTIVI_EN = {
    "invariato": "unchanged",
    "ripreso": "resumed",
    "fuori_dal_singolo": "outside this single run",
    "non_scelto": "not chosen",
    "precondizione": "precondition",
    "cancello_spesa": "spending gate",
    "fermata_di_linea": "line stop",
    "a_monte": "upstream failed",
    "non_elencata": "not in enabled_sources",
    "niente_da_leggere": "nothing to read yet",
    "motivo_non_dichiarato": "no reason declared",
}
PRECONDIZIONI_EN = {
    "chiave_api": "model API key",
    "consenso_spesa": "spending consent",
    "tar_dello_store": "brain copy",
    "parquet_relazioni_sano": "relationship facts file intact",
    "pressione_memoria": "memory pressure",
    "contacts_merged_del_run_precedente": "contacts of the previous run",
    "eta_l0": "age of the downloads",
}


def _sentinella(valore: str) -> str:
    """--sentinels block|shadow (older Italian values blocco|ombra are accepted)."""
    return {"block": "blocco", "shadow": "ombra"}.get(valore, valore)



_AIUTO_MODI = {
    "propaga": (
        "L2+L3 incremental: propagates the snapshot already on disk. "
        "Does NOT read the sources (neither L0 nor L1): if L1 is idle, it brings no new fact"
    ),
    "ricostruisci": (
        "L2+L3 with all stages forced. Like --propagate: never L1, never L0, never paid stages"
    ),
    "ingest": (
        "L1+L2+L3 FREE: rereads the sources already on disk and carries them up to the KB. "
        "The paid stages stay out and the plan NAMES them as excluded"
    ),
    "tutto": (
        "The WHOLE chain in data order, paid stages included. "
        "Asks for spending consent; never spends on its own, never skips silently"
    ),
}







def normalizza_modo(mode: str) -> str | None:
    ""
    m = str(mode or "").strip().lower()
    return m if m in MODI else None



































# "non_elencata": an L1 phase whose sources enabled_sources does not list (nothing to read).
# "niente_da_leggere": the stage's input was never produced because there is nothing yet (a first
# install: RQ-00 found no interactions, so it wrote no weights for the stages after it).
MOTIVI_SALTO_INNOCUI = (
    "invariato",
    "ripreso",
    "fuori_dal_singolo",
    "fuori_dal_regime",
    "non_elencata",
    "niente_da_leggere",
)




TIPO_MODELLI = "abbonamento"
TIPI_COI_MODELLI = (TIPO_MODELLI, "pagato")




MARCA_MODELLI = "[PAID]"

OPZIONE_ABBONAMENTO = "--abbonamento"


MARCA_NESSUN_ABBONAMENTO = "nessun abbonamento da prestare"


MARCA_ESECUTORE_NON_PARTE = "esecutore sugli abbonamenti non parte"
DETTAGLIO_SENZA_ABBONAMENTO = (
    "nessun abbonamento da prestare adesso: quello letto resta, il giro dopo riprende"
)




MARCA_TEMPO_ABBONAMENTO = "tempo massimo del giro raggiunto, riprende al giro dopo"
DETTAGLIO_TEMPO_ABBONAMENTO = (
    "maximum run time reached: what was read stays, the next run resumes from there"
)




MARCA_GUASTI_ABBONAMENTO = "troppe chiamate fallite di fila"
DETTAGLIO_GUASTI_ABBONAMENTO = "troppe chiamate al modello fallite di fila, riprova al giro dopo"
DETTAGLIO_ESECUTORE_NON_PARTE = (
    "the subscription executor does not start (the stage says why in the log): "
    "it is retried when the configuration changes"
)



MARCA_CREDITI_USO = "crediti d'uso dell'account"





MARCHE_IN_INGLESE = {
    MARCA_NESSUN_ABBONAMENTO: "no subscription to lend",
    MARCA_ESECUTORE_NON_PARTE: "subscription executor does not start",
    MARCA_TEMPO_ABBONAMENTO: "maximum run time reached, it resumes on the next run",
    MARCA_GUASTI_ABBONAMENTO: "too many calls failed in a row",
    MARCA_CREDITI_USO: "account's usage credits",
}






MARCA_ASPETTA_INDICE_AUDIO = "aspetta l'indice della zona audio"
DETTAGLIO_ASPETTA_INDICE_AUDIO = "the Audio area index is not up to date: the topics wait for its run and resume at the next run"
MARCHE_IN_INGLESE[MARCA_ASPETTA_INDICE_AUDIO] = "waits for the audio area index"


def _ha_marca(testo: str, marca: str) -> bool:
    ""
    return marca in testo or MARCHE_IN_INGLESE.get(marca, marca) in testo





DETTAGLIO_DOPO_I_CREDITI = (
    "a model stage of this run used the account's usage credits: "
    "no other starts in this run, retried when the configuration changes"
)




_TITOLARE = "the owner"
_TITOLARE_INIZIO = "The owner"
_SENZA_ABBONAMENTO = (
    "no subscription to lend right now (all at their limit, above the tools threshold or reserved): the stages "
    "with models do not start, the rest of the chain does. What to do: nothing, the next run retries them."
)
_COME_GIRANO = (
    "  The stages with models run on the subscriptions (%s, no spend) and start only if everything that comes "
    "before has closed, download and reading of every source included, nothing skipped. Without a subscription to lend they "
    "stop cleanly: what was read stays and the next run resumes."
)
_FERMO_PRIME = ""
_PERCHE_TETTO_KE = "three times the duration of a successful full run"
_PERCHE_TETTO_GRAFO = "three times the duration of a measured ingest, compressed Mac and one thread"
_PERCHE_TETTO_INDICE = "24 hours: one run of the index almost filled the previous cap"


@dataclass(frozen=True)
class Salto:
    ""






    id: str
    motivo: str
    dettaglio: str = ""

    @property
    def innocuo(self) -> bool:
        return self.motivo in MOTIVI_SALTO_INNOCUI

    def __str__(self) -> str:
        coda = f" — {self.dettaglio}" if self.dettaglio else ""
        return f"{self.id} ({self.motivo}){coda}"







TIPI_ARTEFATTO = ("file", "cartella", "tabella_duckdb", "tabella_lance", "esterno")


@dataclass(frozen=True)
class Artefatto:
    ""






















    id: str
    percorso: str
    tipo: str = "file"

    altri: tuple[str, ...] = ()
    l0_di: str = ""
    dentro_l0_di: str = ""
    fuori_catena: str = ""
    modo: str = ""
    deposito: str = ""
    chiave: tuple[tuple[str, tuple[str, ...]], ...] = ()
    voci_dentro: bool = False
    delle_persone: str = ""
    nome_e_identita: bool = False

    def __post_init__(self) -> None:
        if self.tipo not in TIPI_ARTEFATTO:
            raise ValueError(f"artifact {self.id}: unknown type {self.tipo!r}")


ARTEFATTI: dict[str, Artefatto] = {
    a.id: a
    for a in (

        Artefatto("l0", "*", "cartella", l0_di="*", modo="cresce"),
        Artefatto("l0_posta", "emails/*/messages.parquet", l0_di="email", modo="cresce"),
        Artefatto("l0_calendari", "calendars/*/events.parquet", l0_di="calendar", modo="cresce"),
        Artefatto("l0_personio", "personio/*.json", l0_di="personio", modo="stato"),
        Artefatto("l0_plaud", "plaud/raw", "cartella", l0_di="plaud", modo="cresce"),
        Artefatto("l0_tactiq", "tactiq/raw", "cartella", l0_di="tactiq", modo="cresce"),
        Artefatto(
            "l0_inventario",
            "spaceship/domini.json",
            altri=(
                "cloudflare/zone.json",
                "vercel/inventario.json",
                "gsc/property.json",
                "analytics/property.json",
                "github/repos.json",
            ),
            l0_di="inventario",
            modo="stato",
        ),



        Artefatto(
            "prime_150",
            "rq/top-150-people.json",
            fuori_catena=f"nobody rebuilds it (WATCHED_FILES{_FERMO_PRIME})",
            modo="rifatto",
        ),
        Artefatto(
            "allegati_whatsapp",
            "whatsapp/attachments-index.json",
            fuori_catena="only the manual WhatsApp import redoes it (WATCHED_FILES)",
            modo="rifatto",
        ),



        Artefatto(
            "rubrica_iphone",
            "contacts/processed/contacts-iphone.parquet",
            fuori_catena="tools/cross-source/xs-l1-contacts-enrich.py, outside the L1 reading",
            modo="rifatto",
        ),






        Artefatto(
            "promesse_persone",
            "person-context",
            "cartella",
            fuori_catena="tools/cross-source/xs-context-enricher.py, by hand and pay-per-use, it is not switched back on",
            modo="rifatto",
        ),







        Artefatto(
            "risposte_audio",
            "plaud/quadro/conferme-owner.jsonl",
            altri=(
                "plaud/quadro/risposte-libere.jsonl",
                "plaud/quadro/verifiche.jsonl",
                "plaud/quadro/domande-main.jsonl",
                "plaud/quadro/attivita.json",
                "plaud/quadro/perche.json",
                "plaud/quadro/obiettivo.json",
                "plaud/quadro/metodo.json",
                "audio/identita-owner.jsonl",
            ),
            fuori_catena="people's answers and notes, from the app or from a session",
            modo="a_mano",
        ),

        Artefatto(
            "quadro_plaud",
            "plaud/quadro/quadro.json",
            altri=(
                "plaud/quadro/segnali",
                "plaud/quadro/cache",
                "plaud/quadro/gemelli.jsonl",
                "plaud/quadro/stile-meta.json",
                "plaud/quadro/proposte.json",
                "plaud/quadro/modello-vista.json",
                "plaud/quadro/pesi-regole.json",
                "plaud/quadro/regole-catalogo.json",
                "plaud/quadro/lavoro.json",
                "plaud/quadro/contesto.json",
                "plaud/quadro/nomi-giusti.json",
                "plaud/quadro/temi.json",
                "plaud/quadro/libreria.json",
                "plaud/quadro/banco-ultimo.json",
                "plaud/quadro/pagina",
            ),
            modo="rifatto",
        ),

        Artefatto("domande_plaud", "plaud/quadro/domande.json", modo="stato"),

        Artefatto(
            "storia_plaud",
            "plaud/quadro/storia.jsonl",
            altri=("plaud/quadro/banco-storia.json",),
            modo="cresce",
        ),


        Artefatto(
            "lotti_plaud",
            "plaud/quadro/lotti.json",
            altri=("plaud/quadro/lotti-storico", "plaud/lotti"),
            modo="storia",
        ),


        Artefatto(
            "stato_letture_plaud",
            "plaud/.tentativi-letture",
            altri=("plaud/.lucchetto-letture-stadio",),
            modo="stato",
        ),


        Artefatto(
            "letture_plaud",
            "plaud/quadro/letture-cieche.json",
            modo="cresce",
            deposito="deposito_letture_plaud",
        ),
        Artefatto(
            "deposito_letture_plaud",
            "plaud/quadro/letture-cieche-storico",
            "cartella",
            modo="storia",
        ),

        Artefatto(
            "voci_plaud",
            "plaud/embeddings/interventi",
            "cartella",
            altri=("plaud/embeddings/turni", "plaud/audio"),
            modo="rifatto",
        ),

        Artefatto("plaud_nel_kb", "plaud/quadro/nel-kb.json", modo="rifatto"),

        Artefatto("scritture_plaud", "plaud/write_history.jsonl", modo="storia"),


        Artefatto(
            "nomi_su_plaud",
            "speaker names on the Plaud recordings",
            "esterno",
            modo="stato",
        ),


        Artefatto(
            "l0_plaud_note",
            "plaud/riassunti",
            "cartella",
            altri=("plaud/note-owner",),
            l0_di="plaud",
            modo="cresce",
        ),


        Artefatto(
            "legami_audio",
            "audio/legami.jsonl",
            modo="storia",
            delle_persone="people merge and split the recordings from the Audio area",
        ),


        Artefatto("indice_audio", "audio/indice", "cartella", modo="rifatto"),


        Artefatto(
            "memo_di_sistema",
            "voice-memos/sistema",
            "cartella",
            dentro_l0_di="voicememos",
            modo="cresce",
        ),
        Artefatto(
            "correzioni_rq",
            "rq/entity-overrides.json",
            altri=("rq/non-person-blocklist.json",),
            fuori_catena="scritte a mano",
            modo="a_mano",
        ),

        Artefatto(
            "l1_personio",
            "personio/processed/employees.parquet",
            altri=(
                "personio/processed/employments.parquet",
                "personio/processed/contacts-personio.parquet",
                "personio/processed/org-chart.json",
            ),
            modo="rifatto",
        ),
        Artefatto("l1_assenze", "personio/processed/absences-daily.parquet", modo="rifatto"),
        Artefatto(
            "l1_fonti",
            "*/processed",
            "cartella",
            altri=(
                "enriched/contacts.parquet",
                "enriched/interactions.parquet",
                "enriched/contacts-calendar.parquet",
                "enriched/interactions-calendar.parquet",
            ),
            modo="rifatto",
        ),
        Artefatto(
            "l1_speaker", "plaud/raw/_speaker_analysis.json", dentro_l0_di="plaud", modo="rifatto"
        ),


        Artefatto(
            "incroci_calendario",
            "plaud/raw/_calendar_crossref.json",
            dentro_l0_di="plaud",
            modo="rifatto",
        ),



        Artefatto("indice_qualita_plaud", "plaud/processed/_quality_index.json", modo="rifatto"),
        Artefatto("inventario", "inventory/*.parquet", modo="stato"),

        Artefatto(
            "contatti_uniti",
            "enriched/contacts-merged.parquet",
            altri=("exports/relationship-scores.parquet", "exports/contacts-summary.json"),
            modo="rifatto",
        ),


        Artefatto(
            "mappa_entita", "enriched/entity-map.json", modo="cresce", deposito="mappa_entita_tolte"
        ),
        Artefatto("mappa_entita_tolte", "enriched/entity-map-tolte.jsonl", modo="storia"),
        Artefatto("viste_duckdb", "sbk.duckdb", "tabella_duckdb", modo="rifatto"),
        Artefatto("qualita_segnali", "enriched/signal-quality-index.json", modo="rifatto"),


        Artefatto("universo_persone", "enriched/people-universe.parquet", modo="rifatto"),





        Artefatto(
            "fatti_decisioni",
            "l3/nlp/decisions.parquet",
            altri=("l3/nlp/action-items.parquet", "l3/nlp/financial-mentions.parquet"),
            modo="cresce",
            chiave=(
                ("l3/nlp/decisions.parquet", ("meeting_id", "decision_text")),
                ("l3/nlp/action-items.parquet", ("meeting_id", "action_text")),
                ("l3/nlp/financial-mentions.parquet", ("meeting_id", "amount", "entity", "type")),
            ),
        ),
        Artefatto(
            "fatti_relazioni",
            "l3/nlp/relationship-facts.parquet",
            modo="cresce",
            chiave=(("l3/nlp/relationship-facts.parquet", ("fact_id",)),),
        ),



        Artefatto(
            "segnalibro_decisioni",
            "l1-checkpoints/l3-extract-input-mtime.json",
            altri=("l1-checkpoints/l3-extract-pavimento.json",),
            modo="stato",
        ),
        Artefatto(
            "segnalibro_relazioni",
            "l1-checkpoints/l3-extract-rel-input-mtime.json",
            altri=("l1-checkpoints/l3-extract-rel-pavimento.json",),
            modo="stato",
        ),


        Artefatto(
            "fatti_profondi",
            "l3/nlp/deep-facts.parquet",
            modo="cresce",
            deposito="deposito_fatti_profondi",
        ),



        Artefatto("impronte_fatti_profondi", "l3/nlp/deep-facts-impronte.json", modo="stato"),
        Artefatto(
            "deposito_fatti_profondi", "l3/nlp/deep-facts-deposito", "cartella", modo="storia"
        ),
        Artefatto(
            "deposito_risposte_profonde",
            "l3/nlp/deep-responses-deposito",
            "cartella",
            modo="storia",
        ),


        Artefatto(
            "segnalibro_fatti_profondi",
            "l1-checkpoints/l3-deep-extract-input-mtime.json",
            modo="stato",
        ),
        Artefatto("misure_modelli", "system/misure-modelli.jsonl", modo="storia"),



        Artefatto(
            "temi_riunioni",
            "l3/temi",
            "cartella",
            modo="cresce",
            nome_e_identita=True,
            deposito="deposito_temi",
        ),
        Artefatto("deposito_temi", "l3/temi-deposito", "cartella", modo="storia"),


        Artefatto("risposte_temi", "l3/temi-risposte", "cartella", modo="cresce"),
        Artefatto("segnalibro_temi", "l1-checkpoints/l3-temi-riunioni.json", modo="stato"),

        Artefatto("tabella_temi", "l3/nlp/meeting-themes.parquet", modo="rifatto"),



        Artefatto("fatti_per_tema", "l3/nlp/facts-by-theme.parquet", modo="rifatto"),


        Artefatto("segnalibro_temi_legami", "l1-checkpoints/l2-temi-legami.json", modo="stato"),

        Artefatto(
            "kb",
            "knowledge/entities",
            "cartella",
            altri=("knowledge/facts", "knowledge/meta/last-extraction.json"),
            modo="cresce",
        ),
        Artefatto("ricorrenze", "knowledge/meta/ricorrenze.json", modo="rifatto"),


        Artefatto(
            "ricorrenze_verificate",
            "knowledge/meta/ricorrenze-verificate.json",
            modo="storia",
            voci_dentro=True,



            delle_persone=f"{_TITOLARE_INIZIO} moves people between verified and excluded "
            "and corrects the dates from the calendar",
        ),



        Artefatto("episodi", "knowledge/episodes", "cartella", modo="cresce", nome_e_identita=True),
        Artefatto("chi_sa", "knowledge/epistemic/knows.parquet", modo="rifatto"),
        Artefatto("indice_temi", "knowledge/epistemic/subject_index.parquet", modo="rifatto"),
        Artefatto("allegati_persona", "enriched/person-attachments-index.json", modo="rifatto"),
        Artefatto("contesto_persona", "enriched/person-deep-context", "cartella", modo="rifatto"),

        Artefatto("rq_pesi", "rq/interaction-weights.parquet", modo="rifatto"),
        Artefatto("rq_decadimento", "rq/decay-state.parquet", modo="rifatto"),
        Artefatto("rq_segnali", "rq/signals.parquet", modo="rifatto"),
        Artefatto("rq_tipi", "rq/relationship-types.parquet", modo="rifatto"),
        Artefatto(
            "rq_punteggi",
            "rq/composite-scores.parquet",
            altri=("rq/composite-scores-v2.parquet", "rq/composite-scores-v3.parquet"),
            modo="rifatto",
        ),

        Artefatto("schede_rapporti", "knowledge/relationships", "cartella", modo="cresce"),
        Artefatto("rq_ponte", "rq/entity-bridge.json", modo="rifatto"),
        Artefatto("rq_eventi", "rq/events.db", modo="storia"),



        Artefatto("rq_segno_backfill", "rq/.backfill-watermarks.json", modo="stato"),






        Artefatto("contatti_ombra", "l3/nlp/shadow-contacts.parquet", modo="rifatto"),
        Artefatto(
            "grafo_rete",
            "l3/graph",
            "cartella",
            altri=("exports/network-graph.json",),
            modo="rifatto",
        ),
        Artefatto("indice_ricerca", "l3/vectordb", "tabella_lance", modo="rifatto"),
        Artefatto("indice_fatti", "l3/fact-index.json", modo="rifatto"),
        Artefatto("decadimento_l3", "l3/decay", "cartella", modo="storia"),


        Artefatto(
            "freschezza",
            "data-freshness.html",
            fuori_catena="xs-util-freshness.py --html, by hand: it opens the browser, the chain does not pass it",
            modo="rifatto",
        ),
        Artefatto("stato_pipeline", "pipeline-status.json", modo="stato"),
        Artefatto(
            "calendari_google", "calendari Google Compleanni e Onomastici", "esterno", modo="stato"
        ),
    )
}


@dataclass(frozen=True)
class Passo:
    ""

    id: str
    nome: str
    strato: str
    tipo: str = "ricorrente"
    consuma: tuple[str, ...] = ()
    produce: tuple[str, ...] = ()

    perche_fuori: str = ""

    precondizioni: tuple[str, ...] = field(default_factory=tuple)





    legge: tuple[str, ...] | None = None
    scrive: tuple[str, ...] | None = None

    fase: str = ""

    fonti_l0: tuple[str, ...] = ()

    lettura_di_fonte: bool = False

    critico: bool = False



    tetto_minimo_s: int | None = None
    tetto_perche: str = ""

    fuori_dal_regime: str = ""

    @property
    def script(self) -> Path | None:
        ""
        return SCRIPTS.get(self.id)

    @property
    def coi_modelli(self) -> bool:
        ""
        return self.tipo in TIPI_COI_MODELLI

    def nel_perimetro(self, modo: str) -> bool:
        ""




        if self.tipo == "fuori_ciclo":
            return False
        if self.tipo == "a_richiesta":
            return modo in ("ingest", "tutto") and self.id in STADI_A_RICHIESTA_ACCESI
        if self.coi_modelli:
            return modo == "tutto"
        if self.strato == "L1":
            return modo in ("ingest", "tutto")
        return True



_NOME_INVENTARIO = "L1 Inventory (domains, repos)"


def _a_mano() -> str:
    """The sources you export or run by hand, read from the registry (natura a_richiesta or spot).

    The same list the L0 refresh prints as manual (xs-l0-refresh.py MANUALI): it does not download them.
    """
    try:
        import sorgenti as _reg

        ids = sorted(k for k, v in _reg.SORGENTI.items() if v.natura in ("a_richiesta", "spot"))
    except Exception:  # noqa: BLE001 — a broken registry must not break the plan text
        ids = []
    return ", ".join(ids) if ids else "the sources you export or run by hand"


SORGENTI_A_MANO = _a_mano()










CATENA: tuple[Passo, ...] = (
    Passo(
        id="l0_download",
        nome="L0 download",
        strato="L0",
        tipo="fuori_ciclo",
        produce=("file L0 su disco",),
        perche_fuori=(
            "the download has its own run, tools/cross-source/xs-l0-refresh.py "
            f"(--then-ingest = full run). These stay manual, you export or run them yourself: "
            f"{SORGENTI_A_MANO}. The pipeline does not launch it: it REPORTS its age"
        ),
        precondizioni=("eta_l0",),
        legge=(),
        scrive=(
            "l0",
            "l0_posta",
            "l0_calendari",
            "l0_personio",
            "l0_plaud",
            "l0_tactiq",
            "l0_inventario",
        ),
        fase="scarico",
    ),
    Passo(
        id="l1_personio",
        nome="L1 Personio (nickname map producer)",
        strato="L1",
        consuma=("file L0 su disco",),
        produce=("personio employees.parquet",),
        perche_fuori="does not read the sources: no new fact comes in from here",
        precondizioni=("pressione_memoria",),
        legge=("l0_personio",),
        scrive=("l1_personio",),
        fase="lettura",
        fonti_l0=("personio",),
        lettura_di_fonte=True,
    ),
    Passo(
        id="l1_personio_assenze",
        nome="L1 Personio absences (daily + hourly)",
        strato="L1",
        consuma=("personio absences-raw.json", "personio absence-periods-raw.json"),
        produce=("personio absences-daily.parquet",),
        perche_fuori="does not read the sources: no new fact comes in from here",
        precondizioni=("pressione_memoria",),
        legge=("l0_personio",),
        scrive=("l1_assenze",),
        fase="lettura",
        fonti_l0=("personio_assenze",),
        lettura_di_fonte=True,
    ),
    Passo(
        id="l1_phase1",
        nome="L1 phase 1 (base sources)",
        strato="L1",
        consuma=("file L0 su disco",),
        produce=("parquet per-sorgente", "interactions.parquet"),
        perche_fuori="does not read the sources: no new fact comes in from here",
        precondizioni=("pressione_memoria",),
        legge=("l0", "l1_personio"),
        scrive=("l1_fonti",),
        fase="lettura",
        lettura_di_fonte=True,
    ),
    Passo(
        id="l1_speaker_analysis",
        nome="L1 Plaud speaker list (producer)",
        strato="L1",
        consuma=("file L0 su disco",),
        produce=("plaud _speaker_analysis.json",),
        perche_fuori="does not read the sources: only regenerates the list, no new fact",
        precondizioni=("pressione_memoria",),
        legge=("l0_plaud",),
        scrive=("l1_speaker",),
        fase="lettura",
        fonti_l0=("plaud",),
        lettura_di_fonte=True,
    ),
    Passo(
        id="l1_phase2",
        nome="L1 phase 2 (tactiq + plaud)",
        strato="L1",
        consuma=("contacts-merged.parquet (of the PREVIOUS run)", "plaud _speaker_analysis.json"),
        produce=("tactiq/plaud L1",),
        perche_fuori="does not read the sources: no new fact comes in from here",
        precondizioni=("pressione_memoria", "contacts_merged_del_run_precedente"),
        legge=(
            "l0_tactiq",
            "l0_plaud",
            "l1_fonti",
            "l1_speaker",
            "contatti_uniti",
            "incroci_calendario",
        ),
        scrive=("l1_fonti", "indice_qualita_plaud"),
        fase="lettura",
        fonti_l0=("tactiq", "plaud"),
        lettura_di_fonte=True,
    ),
    Passo(
        id="l1_phase3_wa_deep",
        nome="L1 phase 3 (WhatsApp extras: docs + photos)",
        strato="L1",
        tipo="a_richiesta",
        consuma=("whatsapp L1",),
        produce=("whatsapp documents/photos",),
        perche_fuori=(
            "WhatsApp extras (documents and photos), not set up or tested by the author: "
            "they run only when you add --whatsapp-extras to --ingest or --all"
        ),
        precondizioni=("pressione_memoria",),
        legge=("l1_fonti", "allegati_whatsapp"),
        scrive=("l1_fonti",),
        fase="lettura",
        fonti_l0=("whatsapp",),
        lettura_di_fonte=True,
    ),


    Passo(
        id="l1_inventario",
        nome=_NOME_INVENTARIO,
        strato="L2",
        consuma=(

            "gsc/property.json",
            "analytics/property.json",
            "github/repos.json",
        ),
        produce=(
            "inventory/domini.parquet",
            "inventory/repo.parquet",
        ),




        legge=("l0_inventario", "l0"),
        scrive=("inventario",),
        fase="lettura",
        lettura_di_fonte=True,
    ),






    Passo(
        id="audio_prepara",
        nome="Audio · giro di Plaud fino a pronto",
        strato="L2",
        consuma=("plaud/raw, Plaud notes and summaries", "people's answers"),
        produce=("Plaud overview", "open batch in plaud/lotti", "item fingerprints"),
        legge=(
            "l0_plaud",
            "l0_plaud_note",
            "l0_calendari",
            "kb",
            "risposte_audio",
            "letture_plaud",
            "lotti_plaud",
            "plaud_nel_kb",
        ),
        scrive=("quadro_plaud", "domande_plaud", "storia_plaud", "lotti_plaud", "voci_plaud"),
        fase="lettura",


        tetto_minimo_s=14400,
        tetto_perche="four hours: the items of a batch took up to 8,080 s over 37 measured runs, and a batch "
        "of the chain reaches 50 recordings",
    ),
    Passo(
        id="audio_indice",
        nome="Audio · indice della zona (scelte per i modelli)",
        strato="L2",
        consuma=("the captures of all the audio tools", "Plaud overview", "area links"),
        produce=("audio/indice (scelte.json)",),
        legge=(
            "l0",
            "quadro_plaud",
            "letture_plaud",
            "lotti_plaud",
            "risposte_audio",
            "legami_audio",
            "memo_di_sistema",
            "episodi",
            "kb",
        ),
        scrive=("indice_audio", "legami_audio"),
        fase="lettura",
    ),






    Passo(
        id="l2_incroci_calendario",
        nome="L2 Incrocio Plaud e calendario",
        strato="L2",
        consuma=("plaud/quadro/quadro.json", "calendars/*/events.parquet", "plaud/raw/*.txt"),
        produce=("plaud/raw/_calendar_crossref.json",),
        precondizioni=("pressione_memoria",),
        legge=("l0_calendari", "l0_plaud", "quadro_plaud"),
        scrive=("incroci_calendario",),
        fase="lettura",
    ),
    Passo(
        id="l2_merge",
        nome="L2 Merge",
        strato="L2",
        consuma=("parquet per-sorgente", "entity-map.json", "interactions.parquet"),
        produce=("contacts-merged.parquet",),
        legge=("l1_fonti", "l1_personio", "mappa_entita", "incroci_calendario", "rubrica_iphone"),
        scrive=("contatti_uniti",),
        fase="unione",
        critico=True,
    ),
    Passo(
        id="l2_entity_map_cleanup",
        nome="L2 Entity Map Cleanup",
        strato="L2",
        consuma=("contacts-merged.parquet",),
        produce=("entity-map.json",),
        legge=("contatti_uniti", "mappa_entita"),

        scrive=("mappa_entita", "mappa_entita_tolte"),
        fase="unione",
    ),




    Passo(
        id="l2_people_universe",
        nome="L2 People Universe",
        strato="L2",
        consuma=(
            "contacts-merged.parquet",
            "the people from Attio, Personio, Plaud, Tactiq, Slack, LinkedIn, DocuSign",
        ),
        produce=("people-universe.parquet",),
        precondizioni=("pressione_memoria",),
        legge=(
            "contatti_uniti",
            "mappa_entita",
            "l1_fonti",
            "l1_personio",
            "l0",
            "l0_tactiq",
            "grafo_rete",
            "fatti_relazioni",
        ),
        scrive=("universo_persone",),
        fase="unione",
    ),
    Passo(
        id="l2_duckdb",
        nome="L2 DuckDB Views",
        strato="L2",
        consuma=("contacts-merged.parquet",),
        scrive=("viste_duckdb",),
        fase="unione",
    ),
    Passo(
        id="l2_sqi",
        nome="L2 Signal Quality Index",
        strato="L2",
        legge=("l0", "l0_posta", "l1_fonti"),
        scrive=("qualita_segnali",),
        fase="unione",
    ),




    Passo(
        id="plaud_letture",
        nome="Letture di Plaud",
        strato="L2",
        tipo="abbonamento",
        consuma=("open Plaud batch (packages and people)", "trascrizioni Plaud"),
        produce=("blind readings of the batch",),
        perche_fuori="calls the model on the subscriptions, hours of work: runs only inside --all",
        precondizioni=("abbonamento",),
        legge=("lotti_plaud", "l0_plaud", "quadro_plaud", "risposte_audio", "letture_plaud"),
        scrive=("lotti_plaud", "stato_letture_plaud", "misure_modelli"),
        fase="estrazione",

        tetto_minimo_s=93600,
        tetto_perche="26 hours, above the maximum time of the subscription executor (24 hours) with two hours for the "
        "chiamate in volo",
    ),





    Passo(
        id="l3_extract",
        nome="L3 Extract",
        strato="L3",
        tipo="pagato",



        produce=("decisions.parquet",),
        perche_fuori="paid (model calls): needs --all and spending consent",
        precondizioni=("chiave_api", "consenso_spesa"),
        legge=(
            "l0",
            "l1_fonti",
            "contatti_uniti",
            "l0_posta",

            "indice_audio",
        ),
        scrive=("fatti_decisioni", "segnalibro_decisioni", "misure_modelli"),
        fase="estrazione",
    ),
    Passo(
        id="l3_extract_rel",
        nome="L3 Extract Relationships",
        strato="L3",
        tipo="pagato",
        produce=("relationship-facts.parquet",),
        perche_fuori="paid (model calls): needs --all and spending consent",
        precondizioni=("chiave_api", "consenso_spesa"),
        legge=(
            "l0",
            "l0_posta",
            "l1_fonti",
            "contatti_uniti",

            "indice_audio",
        ),
        scrive=("fatti_relazioni", "segnalibro_relazioni", "misure_modelli"),
        fase="estrazione",
    ),
    Passo(
        id="l3_deep_extract",
        nome="L3 Deep Extract",
        strato="L3",
        tipo="pagato",
        produce=("deep-facts.parquet",),
        perche_fuori="paid (model calls): needs --all and spending consent",
        precondizioni=("chiave_api", "consenso_spesa"),
        legge=(
            "l0",
            "l0_posta",
            "l1_fonti",
            "contatti_uniti",

            "indice_audio",
        ),
        scrive=(
            "fatti_profondi",
            "impronte_fatti_profondi",
            "deposito_fatti_profondi",
            "deposito_risposte_profonde",
            "segnalibro_fatti_profondi",
            "misure_modelli",
        ),
        fase="estrazione",




    ),




    Passo(
        id="l3_temi_riunioni",
        nome="L3 Temi delle riunioni",
        strato="L3",
        tipo="abbonamento",
        consuma=("conversations of the Audio area", "text as chosen by the area"),
        produce=("meeting topics", "meeting-themes.parquet"),
        perche_fuori="calls the model on the subscriptions, hours of work: runs only inside --all",
        precondizioni=("abbonamento",),
        legge=("indice_audio", "quadro_plaud", "legami_audio", "l0", "l0_plaud", "l0_plaud_note"),
        scrive=(
            "temi_riunioni",
            "deposito_temi",
            "risposte_temi",
            "segnalibro_temi",
            "tabella_temi",
            "misure_modelli",
        ),
        fase="estrazione",
        tetto_minimo_s=93600,
        tetto_perche="26 hours, above the maximum time of the subscription executor (24 hours) with two hours for the "
        "chiamate in volo",
    ),




    Passo(
        id="audio_chiudi",
        nome="Audio · chiusura del giro di Plaud",
        strato="L2",
        consuma=("readings of the open batch", "Plaud overview"),
        produce=("letture unite", "Plaud overview redone", "nomi certi su Plaud"),
        legge=(
            "lotti_plaud",
            "quadro_plaud",
            "letture_plaud",
            "risposte_audio",
            "l0_plaud",
            "l0_plaud_note",
            "l0_calendari",
            "plaud_nel_kb",
            "kb",
        ),
        scrive=(
            "lotti_plaud",
            "quadro_plaud",
            "domande_plaud",
            "storia_plaud",
            "letture_plaud",
            "deposito_letture_plaud",
            "voci_plaud",
            "scritture_plaud",
            "nomi_su_plaud",
        ),

        fase="conoscenza",

        tetto_minimo_s=3600,
        tetto_perche="one hour: the regeneration of the Plaud run took up to 1,681 s on the measured batches",
    ),
    Passo(
        id="l2_knowledge_extract",
        nome="L2 Knowledge Extract",
        strato="L2",
        consuma=(
            "contacts-merged.parquet",
            "relationship-facts.parquet",
            "deep-facts.parquet",
        ),
        produce=("knowledge store",),


        precondizioni=("parquet_relazioni_sano", "tar_dello_store"),
        legge=(
            "contatti_uniti",
            "fatti_relazioni",
            "fatti_profondi",
            "l0_personio",
            "l1_fonti",
            "l1_personio",
            "indice_qualita_plaud",
            "kb",
        ),
        scrive=("kb",),
        fase="conoscenza",
        tetto_minimo_s=16797,


        tetto_perche=_PERCHE_TETTO_KE,
    ),


    Passo(
        id="l2_ricorrenze",
        nome="L2 Birthdays, birth and name days",
        strato="L2",
        consuma=("knowledge store", "ricorrenze-verificate.json"),
        produce=("knowledge store", "ricorrenze.json"),
        precondizioni=("tar_dello_store",),
        legge=("kb", "ricorrenze_verificate"),
        scrive=("kb", "ricorrenze"),
        fase="conoscenza",
    ),




    Passo(
        id="l2_episodes",
        nome="L2 Episodes",
        strato="L2",
        consuma=("relationship-facts.parquet", "deep-facts.parquet"),
        produce=("knowledge/episodes", "knowledge store"),



        precondizioni=("parquet_relazioni_sano", "tar_dello_store"),

        legge=("fatti_relazioni", "fatti_profondi", "quadro_plaud", "episodi", "kb"),
        scrive=("episodi", "kb"),
        fase="conoscenza",
    ),
    Passo(
        id="l2_calendar_episodes",
        nome="L2 Episodes from calendar",
        strato="L2",
        consuma=("knowledge/episodes",),
        produce=("knowledge/episodes",),
        legge=("l0_calendari", "episodi", "kb"),
        scrive=("episodi", "kb"),
        fase="conoscenza",
    ),
    Passo(
        id="l2_plaud_incontri",
        nome="L2 Incontri da Plaud",
        strato="L2",
        consuma=("plaud/quadro (names of who speaks, readings)", "knowledge/episodes"),
        produce=("knowledge/episodes", "knowledge store"),

        precondizioni=("tar_dello_store",),



        legge=("quadro_plaud", "letture_plaud", "risposte_audio", "episodi", "kb"),
        scrive=("episodi", "kb", "plaud_nel_kb"),
        fase="conoscenza",
    ),
    Passo(
        id="l2_riunioni_incontri",
        nome="L2 Incontri da Tactiq, Attio e Gemini",
        strato="L2",
        consuma=(
            "tactiq/raw, attio/call-recordings, Gemini notes (readers of the audio zone)",
            "plaud/quadro/gemelli.jsonl",


            "audio/legami.jsonl, audio/identita-owner.jsonl",
            "knowledge/episodes",
        ),
        produce=("knowledge/episodes", "knowledge store"),

        precondizioni=("tar_dello_store",),
        legge=(
            "quadro_plaud",
            "legami_audio",
            "risposte_audio",
            "l0",
            "l1_fonti",
            "episodi",
            "kb",
            "l0_tactiq",
        ),
        scrive=("episodi", "kb"),
        fase="conoscenza",
    ),





    Passo(
        id="l2_temi_legami",
        nome="L2 Temi su episodi e fatti",
        strato="L2",
        consuma=(
            "meeting topics",
            "items of the Audio area index",
            "deep-facts.parquet",
            "knowledge/episodes",
        ),
        produce=("knowledge/episodes", "facts-by-theme.parquet", "names on the topic items"),
        precondizioni=("tar_dello_store",),
        legge=(
            "temi_riunioni",
            "indice_audio",
            "fatti_profondi",
            "episodi",
            "fatti_per_tema",
            "segnalibro_temi_legami",
        ),
        scrive=(
            "temi_riunioni",
            "deposito_temi",
            "tabella_temi",
            "episodi",
            "fatti_per_tema",
            "segnalibro_temi_legami",
        ),
        fase="conoscenza",
    ),
    Passo(
        id="l2_email_participants",
        nome="L2 Email participants",
        strato="L2",
        consuma=("knowledge/episodes", "messages.parquet"),
        produce=("knowledge/episodes",),
        legge=("episodi", "l0_posta", "l1_fonti", "kb"),
        scrive=("episodi", "kb"),
        fase="conoscenza",
    ),
    Passo(
        id="l2_knows",
        nome="L2 KNOWS (who had access)",
        strato="L2",
        consuma=("knowledge/episodes",),
        produce=("knows.parquet",),
        legge=("episodi",),
        scrive=("chi_sa",),
        fase="conoscenza",
    ),
    Passo(
        id="l3_subject_index",
        nome="L3 Subject index",
        strato="L3",
        consuma=("knowledge/episodes",),
        produce=("subject_index.parquet",),



        legge=("chi_sa", "episodi", "kb"),
        scrive=("indice_temi",),
        fase="conoscenza",
    ),
    Passo(
        id="l2_attachment_discovery",
        nome="L2 Attachment Discovery",
        strato="L2",
        legge=(
            "contatti_uniti",
            "mappa_entita",
            "rq_punteggi",
            "l0",
            "l1_fonti",
            "l0_posta",
            "allegati_whatsapp",
        ),
        scrive=("allegati_persona",),
        fase="conoscenza",
    ),
    Passo(
        id="l2_person_deep_context",
        nome="L2 Person Deep Context",
        strato="L2",
        legge=(
            "contatti_uniti",
            "rq_punteggi",
            "fatti_relazioni",
            "fatti_profondi",
            "mappa_entita",



            "l1_fonti",
        ),
        scrive=("contesto_persona",),
        fase="conoscenza",
    ),
    Passo(
        id="rq_00_weights",
        nome="RQ-00 Weights",
        strato="RQ",
        legge=("l0_posta", "l0_calendari", "l1_fonti", "qualita_segnali", "contatti_uniti"),
        scrive=("rq_pesi",),
        fase="relazioni",
    ),
    Passo(
        id="rq_01_decay",
        nome="RQ-01 Decay",
        strato="RQ",
        legge=("rq_pesi", "l1_personio"),
        scrive=("rq_decadimento",),
        fase="relazioni",
    ),
    Passo(
        id="rq_02b_signals",
        nome="RQ-02b Signals",
        strato="RQ",
        legge=(
            "contatti_uniti",
            "fatti_decisioni",
            "l0_posta",
            "l1_personio",
            "fatti_relazioni",
            "rq_pesi",

            "promesse_persone",
        ),
        scrive=("rq_segnali",),
        fase="relazioni",
    ),
    Passo(
        id="rq_03_types",
        nome="RQ-03 Types",
        strato="RQ",
        legge=(
            "rq_punteggi",
            "contatti_uniti",
            "rq_ponte",
            "l1_fonti",
            "l0_posta",
            "l1_personio",
        ),
        scrive=("rq_tipi", "schede_rapporti"),
        fase="relazioni",
    ),
    Passo(
        id="rq_02_scoring",
        nome="RQ-02 Scoring",
        strato="RQ",
        legge=(
            "rq_pesi",
            "rq_decadimento",
            "rq_segnali",
            "rq_tipi",
            "contatti_uniti",
            "l1_personio",
            "l0_posta",
            "l0_calendari",
            "l1_fonti",
        ),
        scrive=("rq_punteggi", "schede_rapporti"),
        fase="relazioni",
    ),
    Passo(
        id="rqv4_bridge",
        nome="RQV4 Entity Bridge",
        strato="RQ",
        legge=("mappa_entita", "contatti_uniti", "universo_persone", "kb", "correzioni_rq"),
        scrive=("rq_ponte",),
        fase="relazioni",
    ),
    Passo(
        id="rqv4_backfill",
        nome="RQV4 Event Backfill",
        strato="RQ",
        legge=(
            "l0_posta",
            "l1_fonti",
            "contatti_uniti",
            "correzioni_rq",
            "universo_persone",
            "mappa_entita",
            "rq_ponte",
        ),


        scrive=("rq_eventi", "rq_segno_backfill"),
        fase="relazioni",
    ),
    Passo(
        id="rqv4_content_quality",
        nome="RQV4 Content Quality",
        strato="RQ",
        legge=(
            "fatti_relazioni",
            "fatti_profondi",
            "rq_segnali",
            "rq_ponte",
            "rq_eventi",
            "contatti_uniti",
            "l1_fonti",
            "indice_qualita_plaud",
        ),
        scrive=("rq_eventi",),
        fase="relazioni",
    ),
    Passo(
        id="rqv4_snapshot",
        nome="RQV4 Score Snapshot",
        strato="RQ",
        legge=(
            "rq_eventi",
            "correzioni_rq",
            "contatti_uniti",
            "rq_segnali",
            "rq_tipi",
            "rq_punteggi",
        ),


        scrive=("rq_eventi",),
        fase="relazioni",
    ),
    Passo(
        id="l3_shadow",
        nome="L3 Shadow Extract",
        strato="L3",
        legge=(
            "universo_persone",
            "mappa_entita",
            "contatti_uniti",
            "l1_fonti",
            "l0_tactiq",
            "l0_plaud",
            "fatti_relazioni",
            "rubrica_iphone",
        ),
        scrive=("contatti_ombra",),
        fase="grafo",
    ),
    Passo(
        id="l3_graph",
        nome="L3 Graph",
        strato="L3",


        consuma=(
            "contacts-merged.parquet",
            "interactions.parquet",
            "relationship-facts.parquet",
            "deep-facts.parquet",
            "shadow-contacts.parquet",
            "entity-map.json",
        ),
        produce=("network-graph",),
        precondizioni=("pressione_memoria",),
        legge=(
            "contatti_uniti",
            "l1_fonti",
            "fatti_relazioni",
            "fatti_profondi",
            "contatti_ombra",
            "mappa_entita",
        ),
        scrive=("grafo_rete",),
        fase="grafo",



        tetto_minimo_s=2043,
        tetto_perche=_PERCHE_TETTO_GRAFO,
    ),
    Passo(
        id="l3_index",
        nome="L3 Index",
        strato="L3",
        consuma=("contacts-merged.parquet",),
        precondizioni=("pressione_memoria",),
        scrive=("indice_ricerca",),
        fase="grafo",



        tetto_minimo_s=86400,
        tetto_perche=_PERCHE_TETTO_INDICE,
    ),
    Passo(
        id="l3_fact_index",
        nome="L3 Fact Index",
        strato="L3",
        consuma=("relationship-facts.parquet",),
        precondizioni=("parquet_relazioni_sano",),
        legge=("fatti_relazioni",),
        scrive=("indice_fatti",),
        fase="grafo",
    ),
    Passo(
        id="l3_decay",
        nome="L3 Decay",
        strato="L3",
        legge=("contatti_uniti", "l1_fonti"),
        scrive=("decadimento_l3",),
        fase="grafo",
    ),
    Passo(
        id="freshness",
        nome="Freshness",
        strato="L3",

        scrive=(),
        fase="grafo",
    ),
    Passo(
        id="pipeline_status",
        nome="Pipeline Status",
        strato="L3",
        scrive=("stato_pipeline",),
        fase="grafo",
    ),

    Passo(
        id="l3_calendario_ricorrenze",
        nome="L3 Birthday and Name-day Calendars",
        strato="L3",
        consuma=("ricorrenze.json",),
        produce=("calendari Google Compleanni e Onomastici",),
        legge=("ricorrenze", "ricorrenze_verificate"),
        scrive=("calendari_google", "ricorrenze_verificate"),
        fase="grafo",
    ),




    Passo(
        id="audio_indice_fine",
        nome="Audio · indice della zona (giro intero, in fondo)",
        strato="L3",
        consuma=("the captures of all the audio tools", "episodes of the run", "area links"),
        produce=("audio/indice", "ricerca nei trascritti"),
        legge=(
            "l0",
            "quadro_plaud",
            "letture_plaud",
            "lotti_plaud",
            "risposte_audio",
            "legami_audio",
            "memo_di_sistema",
            "episodi",
            "kb",
        ),
        scrive=("indice_audio", "legami_audio", "memo_di_sistema"),
        fase="grafo",
    ),
)

# Stages that need the module of the steps on subscriptions, which this release does not ship yet: declared out of
# the run, so a run here does not report them as missing.
_FUORI_DAL_KIT = frozenset(
    {
        "plaud_letture",
        "l3_temi_riunioni",
    }
)
CATENA = tuple(
    replace(p, fuori_dal_regime="needs the subscription module, left out of this release")
    if p.id in _FUORI_DAL_KIT and not p.fuori_dal_regime
    else p
    for p in CATENA
)

CATENA_PER_ID: dict[str, Passo] = {p.id: p for p in CATENA}

CATENA_TOTALE = len(CATENA)




FUORI_CATENA: dict[str, str] = {
    "l2_entity_resolve": (
        "identity resolution with rules and Splink: launched by hand, the chain uses the map it leaves"
    ),
    "l2_entity_boost": "entity boost from the local NER: out of the chain with the NER (since 05/09/2026)",
}




LEGGONO_TUTTO: dict[str, str] = {
    "l2_duckdb": "makes a view for every parquet under DATA_ROOT (find_all_parquets of xs-l2-duckdb-setup.py)",
    "l3_index": "indexes download, reading, contacts and cards of almost every source (xs-l3-index.py)",
    "freshness": "looks at the date of every file of every layer for the report (xs-util-freshness.py)",
    "pipeline_status": "counts rows and dates of every layer for the status (xs-util-pipeline-status.py)",
}


def stadio_di_lettura(fonte: str) -> str | None:
    ""


    if fonte in L1_SCRIPTS_BASE:
        return "l1_phase1"
    if fonte in L1_SCRIPTS_DEPENDENT:
        return "l1_phase2"
    for p in CATENA:
        if fonte in p.fonti_l0 and p.lettura_di_fonte:
            return p.id
    return None


def _prima_e_dopo() -> dict[str, int]:
    return {p.id: i for i, p in enumerate(CATENA)}


def grafo() -> dict[str, set[str]]:
    ""





    posto = _prima_e_dopo()
    archi: dict[str, set[str]] = {p.id: set() for p in CATENA}
    for p in CATENA:
        for q in CATENA[posto[p.id] + 1 :]:
            if p.scrive is None or q.legge is None or set(p.scrive) & set(q.legge):
                archi[p.id].add(q.id)
    return archi


def dipendenti(stadio: str) -> list[str]:
    ""




    posto = _prima_e_dopo()
    if stadio not in posto:
        raise KeyError(f"unknown stage: {stadio}")
    if CATENA_PER_ID[stadio].critico:
        return [p.id for p in CATENA[posto[stadio] + 1 :]]
    archi = grafo()
    visti: set[str] = set()
    da_fare = [stadio]
    while da_fare:
        for q in archi[da_fare.pop()]:
            if q not in visti:
                visti.add(q)
                da_fare.append(q)
    return sorted(visti, key=posto.__getitem__)


def conteggi() -> dict:
    ""




    from collections import Counter

    per_fase = Counter(p.fase for p in CATENA)
    per_modo = {m: len(perimetro(m)) for m in ("tutto", "ingest", "propaga", "ricostruisci")}
    letture_l1 = sorted(
        {
            *L1_SCRIPTS_PRE,
            *L1_SCRIPTS_BASE,
            *L1_SCRIPTS_SPEAKERS,
            *L1_SCRIPTS_DEPENDENT,
            *L1_SCRIPTS_WA_DEEP,
        }
    )
    fuori = {
        "stadi": len(CATENA),
        "per_strato": dict(Counter(p.strato for p in CATENA)),
        "per_fase": {f: per_fase[f] for f in dict.fromkeys(p.fase for p in CATENA)},
        "fasi": len(per_fase),
        "per_modo": per_modo,
        "coi_modelli": [p.id for p in CATENA if p.coi_modelli],
        "letture_l1": letture_l1,
        "senza_dichiarazioni": [p.id for p in CATENA if p.legge is None or p.scrive is None],
        "fonti_scarico": None,
        "fonti_a_mano": None,
        "passi_scarico": None,
        "corsie": None,
    }
    try:
        l0r = _giro_dello_scarico()
        fuori["fonti_scarico"] = len({p.sorgente for p in l0r.PIANO})
        fuori["passi_scarico"] = len(l0r.PIANO)
        fuori["fonti_a_mano"] = sorted(l0r.MANUALI)
        fuori["corsie"] = (
            dict(Counter(getattr(p, "corsia", "") or "" for p in l0r.PIANO))
            if any(hasattr(p, "corsia") for p in l0r.PIANO)
            else None
        )

    except Exception as e:  # noqa: BLE001
        fuori["errore_scarico"] = f"{type(e).__name__}: {e}"
    return fuori


def _giro_dello_scarico():
    ""
    gia = sys.modules.get("xs_l0_refresh")
    if gia is not None:
        return gia
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "xs_l0_refresh", Path(__file__).resolve().parent / "xs-l0-refresh.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l0_refresh"] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop("xs_l0_refresh", None)
        raise
    return mod


def controlla(catena: list | None = None, artefatti: dict | None = None) -> list[str]:
    ""







    import guardia_scritture as GS

    CATENA_ = CATENA if catena is None else catena
    ARTEFATTI_ = ARTEFATTI if artefatti is None else artefatti
    problemi: list[str] = []
    for a in ARTEFATTI_.values():
        if not a.modo:
            problemi.append(
                f"artifact {a.id} without a mode: write how it can be rewritten ({', '.join(GS.MODI)})"
            )
        elif a.modo not in GS.MODI:
            problemi.append(f"artifact {a.id}: unknown mode {a.modo!r}")
        if a.deposito:
            dep = ARTEFATTI_.get(a.deposito)
            if dep is None or dep.modo != "storia":
                problemi.append(
                    f"artifact {a.id}: the store {a.deposito} must be a history artifact"
                )

        for percorso, colonne in a.chiave:
            if percorso not in (a.percorso, *a.altri) or not percorso.endswith(".parquet"):
                problemi.append(
                    f"artifact {a.id}: the key is on {percorso}, which is not one of its parquets"
                )
            elif a.modo not in GS.CHE_NON_SCENDONO:
                problemi.append(
                    f"artifact {a.id}: a key is needed only by those that do not go down ({', '.join(GS.CHE_NON_SCENDONO)})"
                )
            elif not colonne or not all(isinstance(c, str) and c for c in colonne):
                problemi.append(f"artifact {a.id}: the key of {percorso} has no columns")
    scritti = {a for p in CATENA_ for a in (p.scrive or ())}
    for p in CATENA_:
        for a in (*(p.legge or ()), *(p.scrive or ())):
            if a not in ARTEFATTI_:
                problemi.append(f"{p.id}: unknown artifact {a}")
        for a in p.scrive or ():
            art = ARTEFATTI_.get(a)
            if art and art.modo == "a_mano":
                problemi.append(
                    f"{p.id} writes {a}, which is written by hand: the chain only reads it"
                )
        for a in p.legge or ():
            art = ARTEFATTI_.get(a)
            if art and a not in scritti and not art.l0_di and not art.fuori_catena:
                problemi.append(f"{p.id} reads {a}, which nobody writes")
        if p.script is not None and not p.script.exists():
            problemi.append(f"{p.id}: script assente {p.script}")
        if (p.tetto_minimo_s is None) != (not p.tetto_perche):
            problemi.append(f"{p.id}: cap and reason go together")
    try:
        cartella = str(Path(__file__).resolve().parents[1] / "secondbrain")
        if cartella not in sys.path:
            sys.path.insert(0, cartella)
        from sb_parole import FASI

        fasi = {f["id"] for f in FASI}
        problemi += [f"{p.id}: unknown phase {p.fase!r}" for p in CATENA_ if p.fase not in fasi]
    except ImportError as e:
        problemi.append(f"sb_parole cannot be loaded: {e}")
    return problemi


def sabota_catalogo() -> list[str]:
    ""




    from dataclasses import replace

    base = len(controlla())
    mancati = []
    primo = next(iter(ARTEFATTI))
    scrittore = next(p for p in CATENA if p.scrive)
    guasti = {
        "artefatto_senza_modo": ({**ARTEFATTI, primo: replace(ARTEFATTI[primo], modo="")}, CATENA),
        "modo_sconosciuto": ({**ARTEFATTI, primo: replace(ARTEFATTI[primo], modo="forse")}, CATENA),
        "stadio_che_scrive_a_mano": (
            ARTEFATTI,
            [
                replace(p, scrive=(*p.scrive, "correzioni_rq")) if p is scrittore else p
                for p in CATENA
            ],
        ),
        "deposito_che_non_e_storia": (
            {**ARTEFATTI, primo: replace(ARTEFATTI[primo], deposito="contatti_uniti")},
            CATENA,
        ),

        "chiave_su_un_file_non_suo": (
            {
                **ARTEFATTI,
                "fatti_relazioni": replace(
                    ARTEFATTI["fatti_relazioni"], chiave=(("l3/nlp/altro.parquet", ("fact_id",)),)
                ),
            },
            CATENA,
        ),
    }
    for nome, (artefatti, catena) in guasti.items():
        if len(controlla(catena, artefatti)) <= base:
            mancati.append(nome)
    return mancati


def perimetro(modo: str) -> list[Passo]:
    ""
    return [p for p in CATENA if p.nel_perimetro(modo)]


def fuori_perimetro(modo: str) -> list[Passo]:
    ""
    return [p for p in CATENA if not p.nel_perimetro(modo)]


def righe_perimetro(modo: str) -> list[str]:
    ""




    dentro = perimetro(modo)
    fuori = fuori_perimetro(modo)
    righe = [f"Perimeter: {len(dentro)} stages of {CATENA_TOTALE} in the complete chain."]
    if fuori:
        voci = []
        for p in fuori:
            marca = f" {MARCA_MODELLI}" if p.coi_modelli else ""
            voci.append(f"{p.id}{marca}")
        righe.append("Outside this command: " + " · ".join(voci))


        visti = set()
        for p in fuori:
            if p.perche_fuori and p.perche_fuori not in visti:
                visti.add(p.perche_fuori)
                righe.append(f"  - {p.perche_fuori}")
    return righe


def _load_checkpoint() -> dict:
    ""
    if PIPELINE_CHECKPOINT.exists():
        try:
            return json.loads(PIPELINE_CHECKPOINT.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_checkpoint(stages_run: list[str], *, solo: set[str] | None = None):
    ""


















    precedente = _load_checkpoint()
    mtimes = dict(precedente.get("mtimes", {}))
    girati = set(stages_run)
    non_consumati = []
    for name, path in WATCHED_FILES.items():
        if solo is not None and name not in solo:
            continue
        consumatori = WATCHED_CONSUMERS.get(name)
        if consumatori is None:


            non_consumati.append(f"{name} (no declared consumer)")
            continue
        if not set(consumatori) <= girati:
            mancanti = ", ".join(sorted(set(consumatori) - girati))
            non_consumati.append(f"{name} (missing: {mancanti})")
            continue
        if path.exists():
            mtimes[name] = path.stat().st_mtime

    checkpoint = {
        "timestamp": datetime.now(UTC).isoformat(),
        "mtimes": mtimes,
        "stages_run": stages_run,
    }
    safe_write_json(PIPELINE_CHECKPOINT, checkpoint)
    if non_consumati:
        log.info(
            "  Checkpoint: NOT consumed (left to do next run) — %s",
            " · ".join(non_consumati),
        )




    if solo is None:
        _save_l1_fingerprints(girati)


def _save_l1_fingerprints(girati: set[str]) -> None:
    ""





    if "l2_merge" not in girati:
        return
    try:
        from l1_checkpoint import L1Checkpoint

        for source in L1_FINGERPRINT_SOURCES:
            L1Checkpoint(source, owner=L1_FINGERPRINT_OWNER).save()

    except Exception as e:  # noqa: BLE001
        log.warning("Orchestrator L1 fingerprints not saved: %s", e)


def detect_changes() -> dict[str, bool]:
    ""




    checkpoint = _load_checkpoint()
    prev_mtimes = checkpoint.get("mtimes", {})

    changes = {}
    for name, path in WATCHED_FILES.items():
        if not path.exists():
            changes[name] = False
            continue
        current_mtime = path.stat().st_mtime
        prev_mtime = prev_mtimes.get(name, 0)
        changes[name] = current_mtime > prev_mtime







    try:
        from l1_checkpoint import L1Checkpoint

        l1_any_changed = False
        for source in L1_FINGERPRINT_SOURCES:
            ckpt = L1Checkpoint(source, owner=L1_FINGERPRINT_OWNER)
            if ckpt.has_output_changed():
                l1_any_changed = True
                break

        changes["l1_fingerprints"] = l1_any_changed
    except ImportError:
        log.debug("l1_checkpoint not available, skipping L1 fingerprint check")

    return changes


def _log_metrics(
    name: str, script_path: Path, status: str, elapsed: float, exit_code: int | None
) -> None:
    ""






    contesto = _CONTESTO_MISURE.get(name, {})
    stadio_id = contesto.get("stadio_id")
    try:
        from monitoring.pipeline_metrics import log_pipeline_run


        stem = script_path.stem
        stage = "unknown"
        for s in ("l0", "l1", "l2", "l3"):
            if f"-{s}-" in stem:
                stage = s
                break

        log_pipeline_run(
            script=stem,
            stage=stage,
            source=name,
            status=status,
            duration_s=elapsed,
            exit_code=exit_code,

            caller=_CHIAMANTE,
            stadio_id=stadio_id,
            lavoro=contesto.get("lavoro"),
            seg_ratio_inizio=contesto.get("seg_ratio_inizio"),
            seg_ratio_fine=_seg_ratio_adesso() if stadio_id else None,


            run_id=_run_id_delle_misure(),
            modo=_MODO_DEL_RUN,
        )
    except Exception:
        pass




_MODO_DEL_RUN: str | None = None

_RUN_ID_DEL_PROCESSO = f"{datetime.now():%Y%m%d-%H%M%S}-catena-{os.getpid()}"


def _run_id_delle_misure() -> str:
    ""
    return os.environ.get("SBK_RUN_ID") or _RUN_ID_DEL_PROCESSO





_CONTESTO_MISURE: dict[str, dict] = {}


def _seg_ratio_adesso() -> float | None:
    ""

    try:
        from pipeline_decorator import _seg_ratio
    except Exception:  # noqa: BLE001
        return None
    return _seg_ratio()




VARIABILE_CONTO_LAVORO = "SBK_CONTO_LAVORO"
VARIABILE_STADIO_ID = "SBK_STADIO_ID"


def _file_conto_lavoro(stadio_id: str) -> Path:
    ""


    nome = re.sub(r"[^A-Za-z0-9_.-]+", "_", stadio_id) + ".json"
    run_dir, run_id = os.environ.get("SBK_RUN_DIR"), os.environ.get("SBK_RUN_ID")
    if run_dir and run_id:
        return Path(run_dir) / f"{run_id}.lavoro" / nome
    return DATA_ROOT / "system" / "conto-lavoro" / nome


def _stadio_id_di(name: str) -> str | None:
    ""

    for p in CATENA:
        if p.nome == name:
            return p.id
    letture = (
        L1_SCRIPTS_PRE,
        L1_SCRIPTS_BASE,
        L1_SCRIPTS_DEPENDENT,
        L1_SCRIPTS_WA_DEEP,
        L1_SCRIPTS_SPEAKERS,
    )
    if any(name in gruppo for gruppo in letture):
        return f"l1:{name}"
    return None


def _ambiente_dello_stadio(stadio_id: str | None) -> dict | None:
    ""

    if not stadio_id:
        return None
    env = dict(os.environ)
    env[VARIABILE_CONTO_LAVORO] = str(_file_conto_lavoro(stadio_id))
    env[VARIABILE_STADIO_ID] = stadio_id


    env.pop(VARIABILE_FILE_ATTESI, None)
    if stadio_id in FILE_ATTESI:
        env[VARIABILE_FILE_ATTESI] = os.pathsep.join(str(f) for f in FILE_ATTESI[stadio_id])
    return env


def _riga_del_lavoro(conto: dict | None) -> str:
    ""
    if not conto:
        return ""
    unita = conto.get("unita", "")
    if conto.get("niente_di_nuovo"):
        davanti = conto.get("davanti")
        return (
            f"[lavoro] nothing new ({davanti} {unita} checked)"
            if davanti
            else "[lavoro] nothing new"
        )
    parti = [f"{conto['fatti']} {unita} rifatti"]
    if conto.get("davanti") is not None:
        parti[0] += f" su {conto['davanti']}"
    if conto.get("invariati") is not None:
        parti.append(f"{conto['invariati']} uguali")
    if conto.get("da_riprendere"):
        parti.append(f"{conto['da_riprendere']} at the next run")
    return "[lavoro] " + ", ".join(parti)


def _conto_del_tentativo(stadio_id: str | None, t0: float) -> dict | None:
    ""
    if not stadio_id:
        return None
    try:
        from conto_lavoro import leggi

        return leggi(_file_conto_lavoro(stadio_id), non_prima_di=t0)
    except Exception:  # noqa: BLE001
        return None




_LOG_DEL_RUN = ""


_SEGNALI_DA_FUORI = (-signal.SIGTERM, -signal.SIGINT, -signal.SIGKILL, -signal.SIGHUP)


def _stop_chiesto_dall_app() -> bool:
    ""


    run_dir, run_id = os.environ.get("SBK_RUN_DIR"), os.environ.get("SBK_RUN_ID")
    return bool(run_dir and run_id and (Path(run_dir) / f"{run_id}.ferma").exists())


def _dlq_add_failure(
    name: str,
    script_path: Path,
    error_msg: str,
    error_type: str,
    stderr: str = "",
    extra: dict | None = None,
) -> None:
    ""




    try:
        from pipeline_dlq import add_failure, ultime_righe

        stem = script_path.stem if hasattr(script_path, "stem") else str(script_path)
        stage = "unknown"
        for s in ("l0", "l1", "l2", "l3", "rq"):
            if f"-{s}-" in stem or stem.startswith(f"{s}_") or stem.startswith(f"{s}-"):
                stage = s
                break
        perche = ultime_righe(stderr) if stderr else ""
        add_failure(
            script=stem,
            source=name,
            stage=stage,
            error_message=f"{error_msg}: {perche}" if perche else error_msg,
            error_type=error_type,
            extra={"log": _LOG_DEL_RUN, **(extra or {})},
        )
        log.info(f"  DLQ: failure recorded for {stem}")
    except Exception as dlq_err:
        log.debug(f"  DLQ unavailable: {dlq_err}")



_RE_NOME_DECORATORE = re.compile(r"""@pipeline_step\(\s*name\s*=\s*["']([^"']+)["']""")


def _nomi_in_coda(script_path: Path) -> set[str]:
    ""


    stem = script_path.stem if hasattr(script_path, "stem") else str(script_path)
    try:
        testo = Path(script_path).read_text(encoding="utf-8")
    except (OSError, TypeError, ValueError):
        return {stem}
    return {stem, *_RE_NOME_DECORATORE.findall(testo)}


def _script_della_fonte(fonte: str) -> Path:
    ""
    letture = {
        **L1_SCRIPTS_PRE,
        **L1_SCRIPTS_BASE,
        **L1_SCRIPTS_SPEAKERS,
        **L1_SCRIPTS_DEPENDENT,
        **L1_SCRIPTS_WA_DEEP,
    }
    return letture.get(fonte) or SCRIPTS.get(fonte) or Path(fonte)


def _dlq_marca_recuperati(name: str, script_path: Path, dal_iso: str, tentativo: int) -> int:
    ""





    try:
        from pipeline_dlq import get_all_failures, mark_resolved, si_chiude_da_sola

        nomi = _nomi_in_coda(script_path)
        nota = f"recovered from the line stop: '{name}' closed on attempt {tentativo}"
        marcate = 0
        for v in get_all_failures(include_resolved=False):
            if v.get("script_name") not in nomi:
                continue
            if str(v.get("timestamp") or "") < dal_iso:
                continue



            if not si_chiude_da_sola(v):
                continue
            if mark_resolved(str(v.get("id")), note=nota):
                marcate += 1
        return marcate
    except Exception as dlq_err:  # noqa: BLE001
        log.debug(f"  DLQ not readable for recovery: {dlq_err}")
        return 0


def _dlq_chiudi_superate(name: str, script_path: Path, dal_iso: str) -> int:
    ""





    try:
        from pipeline_dlq import chiudi_superate

        run = os.environ.get("SBK_CODA_RUN", "")
        nota = f"closed: '{name}' closed on {datetime.now():%d/%m/%Y %H:%M}" + (
            f" (run {run})" if run else ""
        )
        return chiudi_superate(_nomi_in_coda(script_path), nota, prima_di=dal_iso)
    except Exception as dlq_err:  # noqa: BLE001
        log.debug(f"  DLQ not readable for closing: {dlq_err}")
        return 0










def _marcatori_stderr() -> tuple[str, ...]:
    base = ("CRITICAL", "ERROR", "WARNING", "⛔", "⚠️")
    try:
        from conio import MARCATORE

        return (*base, MARCATORE)

    except Exception:  # noqa: BLE001
        return base





STDERR_CODA = 10
STDERR_MAX = 40


def _mostra_stderr(nome: str, testo: str, fallito: bool) -> None:
    ""














    righe = [r for r in (testo or "").strip().split("\n") if r.strip()]
    if not righe:
        return
    if fallito:
        for r in righe[-STDERR_CODA:]:
            log.error(f"  stderr: {r}")
        return
    marcatori = _marcatori_stderr()
    scelte, viste = [], set()
    for r in righe[-STDERR_CODA:] + [x for x in righe if any(m in x for m in marcatori)]:
        if r not in viste:
            viste.add(r)
            scelte.append(r)
    for r in scelte[:STDERR_MAX]:
        grave = any(m in r for m in marcatori)
        (log.warning if grave else log.info)(f"  stderr: {r}")
    if len(scelte) > STDERR_MAX:
        log.warning("  stderr: ...and %d more lines not printed", len(scelte) - STDERR_MAX)


def _chiave_step(nome: str) -> str:
    ""

    return re.sub(r"[^a-z0-9]+", "_", str(nome or "").lower()).strip("_")


def _dlq_falliti_dal(inizio_iso: str, *, con_stato: bool = False):
    ""




























    try:
        from pipeline_dlq import get_all_failures

        voci = get_all_failures(include_resolved=True)
    except Exception as e:  # noqa: BLE001





        log.error(
            "  ⛔ Failure queue NOT readable (%s): the outcome of this run is not "
            "verifiable. What to do: uv run python tools/util/sb-pipeline-ctl.py status",
            e,
        )
        return ([], [], False) if con_stato else []
    fuori, recuperati, visti, visti_rec = [], [], set(), set()
    mio = os.environ.get("SBK_CODA_RUN", "")
    estranei: list[str] = []
    for v in voci:
        quando = str(v.get("timestamp") or "")
        if not quando or quando < inizio_iso:
            continue
        if mio and v.get("run") != mio:
            if v.get("status") != "resolved":
                estranei.append(
                    f"{v.get('script_name')} ({v.get('id')}, run {v.get('run') or '-'})"
                )
            continue
        chiave = str(v.get("script_name") or "")
        if chiave.startswith("xs-"):
            chiave = chiave[3:]




        if v.get("status") == "resolved":
            if chiave not in visti_rec:
                visti_rec.add(chiave)
                recuperati.append(v)
            continue
        if chiave in visti:
            continue
        visti.add(chiave)
        fuori.append(v)
    if estranei:
        log.warning(
            "  Failure queue: %d entries written by other processes while this run was going, they do not count: %s",
            len(estranei),
            ", ".join(estranei[:10]),
        )
    return (fuori, recuperati, True) if con_stato else fuori


def _riepilogo(
    stages_run: list,
    errors: list,
    avvisi: list,
    t_inizio_iso: str,
    elapsed: float,
    *,
    modo: str = "propaga",
    salti: list | None = None,
    piano: list[str] | None = None,
    fonti_non_chiuse: list[str] | None = None,
) -> dict:
    ""


























    morti, recuperati, coda_leggibile = _dlq_falliti_dal(t_inizio_iso, con_stato=True)
    salti = list(salti or [])
    fonti = list(dict.fromkeys(fonti_non_chiuse or []))
    nomi_fonti = {_chiave_step(f) for f in fonti} | {
        _chiave_step(n) for f in fonti for n in _nomi_in_coda(_script_della_fonte(f))
    }

    def _di_una_fonte(v: dict) -> bool:
        nome = str(v.get("script_name") or "")
        return bool({_chiave_step(v.get("source")), _chiave_step(nome)} & nomi_fonti)

    morti_fonti = [v for v in morti if _di_una_fonte(v)]
    morti = [v for v in morti if not _di_una_fonte(v)]
    chiavi_coda = {_chiave_step(v.get("source")) for v in morti}
    chiavi_coda |= {_chiave_step(v.get("script_name")) for v in morti}
    solo_a_mano = [
        e
        for e in errors
        if _chiave_step(e) not in chiavi_coda and _chiave_step(e) not in nomi_fonti
    ]


    falliti = list(
        dict.fromkeys([str(v.get("source") or v.get("script_name")) for v in morti] + solo_a_mano)
    )

    intestazione, codice = esito(
        piano=list(piano if piano is not None else stages_run),
        eseguiti=list(stages_run),
        saltati=salti,
        morti=falliti,
        avvisi=list(avvisi),
        coda_leggibile=coda_leggibile,
        modo=modo,
        fonti_non_chiuse=fonti,
    )

    log.info(f"\n=== {intestazione} ===")
    for riga in righe_perimetro(modo):
        log.info("  %s", riga)
    log.info(f"  Stages run: {', '.join(stages_run) or '(none)'}")
    if salti:
        log.info("  Skipped (declared): %s", " · ".join(str(s) for s in salti))
    if falliti:
        log.error("  Errors (%d, from the failure queue): %s", len(falliti), ", ".join(falliti))
        for v in morti:
            log.error(
                "    - %s (%s) — %s: %s",
                v.get("source"),
                v.get("script_name"),
                v.get("error_type"),
                str(v.get("error_message") or "")[:120],
            )
        if len(errors) != len(falliti):
            log.error(
                "  ⚠️  the hand-written count said %d, the queue has %d: "
                "the steps marked «non-critical, continuing» were not making it into the summary",
                len(errors),
                len(falliti),
            )
        if solo_a_mano:
            log.error(
                "  ⚠️  seen by the orchestrator but NOT in the queue (not recorded): %s",
                ", ".join(solo_a_mano),
            )
    if fonti:
        log.error(
            "  ⛔ Sources not closed (%d), only they stopped and the chain went on: %s",
            len(fonti),
            ", ".join(fonti),
        )
        for v in morti_fonti:
            log.error(
                "    - %s (%s) — %s: %s",
                v.get("source"),
                v.get("script_name"),
                v.get("error_type"),
                str(v.get("error_message") or "")[:120],
            )
    if recuperati:
        log.warning(
            "  🔁 recovered from the line stop (%d) — died and then CLOSED, "
            "they do not count among the failures:",
            len(recuperati),
        )
        for v in recuperati:
            log.warning(
                "    - %s (%s) — %s: %s → %s",
                v.get("source"),
                v.get("script_name"),
                v.get("error_type"),
                str(v.get("error_message") or "")[:80],
                v.get("resolution_note") or "resolved (see queue)",
            )
    incompleti, qualita = _di_qualita(avvisi)
    incompleti, note_stato = _note_di_stato(incompleti)
    if incompleti:


        log.error("  ⛔ completed_with_warnings (%d):", len(incompleti))
        for riga in incompleti:
            log.error("     - %s", riga)
    if qualita:


        log.error("  ⛔ KB quality to check (%d):", len(qualita))
        for riga in qualita:
            log.error("     - %s", riga)
    if note_stato:

        log.warning(
            "  ○ how sources and machine were (%d), they do not make the reread incomplete:",
            len(note_stato),
        )
        for riga in note_stato:
            log.warning("     - %s", riga)
    log.info(f"  Elapsed: {elapsed:.1f}s ({elapsed / 60:.1f}m)")

    return {
        "stages_run": stages_run,
        "errors": falliti,
        "fonti_non_chiuse": fonti,
        "errors_annotati": errors,
        "recuperati": [str(v.get("source") or v.get("script_name")) for v in recuperati],
        "avvisi": avvisi,
        "elapsed": elapsed,
        "salti": [str(s) for s in salti],
        "intestazione": intestazione,
        "exit_code": codice,
        "coda_leggibile": coda_leggibile,
        "modo": modo,
    }


def _closure_check() -> None:
    ""




    ctl = _TOOLS_DIR / "util" / "sb-pipeline-ctl.py"
    if not ctl.exists():
        return
    try:


        cmd = [sys.executable, str(ctl), "check", "--ignora-pid", str(os.getpid())]



        if marca := os.environ.get("SBK_CODA_RUN", ""):
            cmd += ["--del-run", marca]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        for line in (r.stdout or "").strip().splitlines():
            log.info(line)
        if r.returncode != 0:
            log.warning(
                "Closure check: residues remain (see above). "
                "To clean up stale locks: uv run python tools/util/sb-pipeline-ctl.py cleanup"
            )
    except (subprocess.SubprocessError, OSError) as e:
        log.warning("Closure check not performed: %s", e)






FILE_ATTESI: dict[str, tuple[Path, ...]] = {
    "l2_merge": (ENRICHED_DIR / "contacts-merged.parquet",),
    "l2_duckdb": (DATA_ROOT / "sbk.duckdb",),
    "l2_sqi": (ENRICHED_DIR / "signal-quality-index.json",),
    "rq_00_weights": (DATA_ROOT / "rq" / "interaction-weights.parquet",),
    "rq_01_decay": (DATA_ROOT / "rq" / "decay-state.parquet",),
}

_RE_NIENTE_DA_FARE = re.compile(
    r"unchanged|invariat|skipp|up[- ]to[- ]date|nothing (to|new)|niente da|already|no changes", re.I
)

_RE_ERRORE = re.compile(r"\bERROR\b|\bCRITICAL\b|Traceback")

_CONTROLLI_DEL_RUN: dict[str, list[str]] = {"senza_file": [], "veloci": [], "con_errori": []}
_DURATE_TIPICHE: dict[str, float] | None = None


def _durata_tipica(name: str) -> float | None:
    ""
    global _DURATE_TIPICHE
    if _DURATE_TIPICHE is None:
        durate: dict[str, list[float]] = {}
        try:
            with (DATA_ROOT / "system" / "pipeline-metrics.jsonl").open(encoding="utf-8") as fh:
                for riga in fh:
                    try:
                        d = json.loads(riga)
                    except ValueError:
                        continue
                    if d.get("caller") == "orchestrator" and d.get("status") == "completed":
                        if isinstance(d.get("duration_s"), int | float):
                            durate.setdefault(str(d.get("source")), []).append(
                                float(d["duration_s"])
                            )
        except OSError:
            pass
        import statistics

        _DURATE_TIPICHE = {n: statistics.median(v) for n, v in durate.items() if len(v) >= 3}
    return _DURATE_TIPICHE.get(name)


def _scritto_o_invariato(f: Path, t0: float, invariati: list[str]) -> bool:
    ""

    if not f.exists() or f.stat().st_size == 0:
        return False
    return f.stat().st_mtime >= t0 - 1 or any(str(f) in r for r in invariati)


def _controlla_lo_stadio(name: str, t0: float, elapsed: float, result) -> None:
    ""
    uscita = f"{result.stdout or ''}\n{result.stderr or ''}"
    righe = uscita.splitlines()
    invariati = [r for r in righe if RIGA_INVARIATO in r]
    niente_da_fare = bool(
        _RE_NIENTE_DA_FARE.search("\n".join(r for r in righe if RIGA_INVARIATO not in r))
    )
    pid = next((p.id for p in CATENA if p.nome == name), None)
    if pid in FILE_ATTESI and not niente_da_fare:
        mancano = [f.name for f in FILE_ATTESI[pid] if not _scritto_o_invariato(f, t0, invariati)]
        if mancano:
            _CONTROLLI_DEL_RUN["senza_file"].append(f"{name} ({', '.join(mancano)})")
            log.error(
                "  ⛔ %s closed without writing %s: it does not count as closed",
                name,
                ", ".join(mancano),
            )
    tipica = _durata_tipica(name)
    if tipica and tipica >= 30 and elapsed < tipica / 10 and not niente_da_fare:
        _CONTROLLI_DEL_RUN["veloci"].append(
            f"{name}|{elapsed:.1f} s against {tipica:.0f} s usually"
        )
        log.warning("  ⚠️  %s closed in %.1f s, it usually takes %.0f s", name, elapsed, tipica)
    errori = sum(1 for r in (result.stderr or "").splitlines() if _RE_ERRORE.search(r))
    if errori:
        _CONTROLLI_DEL_RUN["con_errori"].append(f"{name}|{errori}")


def _wait_and_budget(step_name: str):
    ""




    try:
        from sbk_resources import (
            SEG_WARN,
            SEG_YIELD,
            budget,
            check_interval,
            pressure,
            shared_state,
        )
        from sbk_resources import wait_for_headroom as _attesa_di_sbk_resources
    except ImportError:
        return None

    def wait_for_headroom(**argomenti):


        return _aspetta_spazio(_attesa_di_sbk_resources, **argomenti)

    st = shared_state()
    log.info("  [resources] %s", st)

    p = pressure()
    if p.should_pause:
        log.warning("  [resources] pressure %s — waiting for space before '%s'", p, step_name)

        if not wait_for_headroom(timeout_s=900, poll_s=max(5.0, check_interval(p.seg_ratio))):





            while (adesso := pressure()).seg_ratio >= SEG_YIELD:
                log.warning(
                    "  [resources] the machine is over the threshold (%s): '%s' waits, under load it does not start",
                    adesso,
                    step_name,
                )
                _aspetta_pausa(step_name)
                wait_for_headroom(
                    threshold=SEG_YIELD,
                    timeout_s=900,
                    poll_s=max(5.0, check_interval(adesso.seg_ratio)),
                )
            if pressure().seg_ratio >= SEG_WARN:
                log.error(
                    "  [resources] still under pressure after 15 min: proceeding with reduced budget"
                )
    b = budget()
    log.info("  [resources] %s", b)
    return b



_GUARDIA_OGNI_S = 5

_PONTE_S = 15



_SOGLIE_NON_LETTE_DETTO = False


def _guardiano_solo_pericolo() -> bool:
    ""

    global _SOGLIE_NON_LETTE_DETTO
    try:
        import impostazioni_pipeline

        return bool(impostazioni_pipeline.leggi()["guardiano"]["solo_pericolo"])
    except Exception as e:  # noqa: BLE001
        if not _SOGLIE_NON_LETTE_DETTO:
            _SOGLIE_NON_LETTE_DETTO = True
            log.error(
                "  ⛔ guardian thresholds not read (%s): the old rule applies, it stops even for quota on a calm Mac",
                e,
            )
        return False











_CHIUSURA = {"attive": 0, "contate": 0, "stop": False, "rimanda": 0}

_SEGNALI_COME_CTRL_C = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)






_FETTA_STOP_S = 0.5


def _come_un_ctrl_c(_sig, _frame) -> None:
    ""




    _CHIUSURA["stop"] = True
    if _CHIUSURA["attive"]:
        _CHIUSURA["contate"] += 1
        return
    if _CHIUSURA["rimanda"]:
        return
    raise KeyboardInterrupt


def _stop_chiesto() -> bool:
    ""
    return _CHIUSURA["stop"] and not os.environ.get("SBK_RUN_ID")


def _aspetta_o_fermati(secondi: float) -> None:
    ""





    if os.environ.get("SBK_RUN_ID"):
        time.sleep(secondi)
        return
    fine = time.monotonic() + secondi
    resta = secondi
    while resta > 0:
        if _stop_chiesto():
            raise KeyboardInterrupt
        fetta = min(resta, _FETTA_STOP_S)
        time.sleep(fetta)


        resta = min(resta - fetta, fine - time.monotonic())


def _aspetta_spazio(wait_for_headroom, *, timeout_s: float, poll_s: float, **soglia) -> bool:
    ""



    import threading

    if threading.current_thread() is threading.main_thread() or os.environ.get("SBK_RUN_ID"):
        return wait_for_headroom(timeout_s=timeout_s, poll_s=poll_s, **soglia)
    fine = time.monotonic() + timeout_s
    while True:


        if wait_for_headroom(poll_s=0, timeout_s=0, **soglia):
            return True
        if time.monotonic() >= fine:
            return False
        _aspetta_o_fermati(poll_s)


def _comunica_o_fermati(proc, timeout: float):
    ""




    fine = time.monotonic() + timeout
    while True:
        try:
            return proc.communicate(timeout=min(fine - time.monotonic(), _FETTA_STOP_S))
        except subprocess.TimeoutExpired:
            if time.monotonic() >= fine:
                raise
            if _stop_chiesto():
                raise KeyboardInterrupt from None


def _prendi_segnali_da_fuori() -> tuple[str, ...]:
    ""













    import threading


    if os.environ.get("SBK_RUN_ID") or threading.current_thread() is not threading.main_thread():
        return ()
    presi = []
    for sig in _SEGNALI_COME_CTRL_C:
        attuale = signal.getsignal(sig)
        if sig == signal.SIGINT and attuale is not signal.default_int_handler:
            continue
        if sig == signal.SIGHUP and attuale == signal.SIG_IGN:
            continue
        signal.signal(sig, _come_un_ctrl_c)
        presi.append(sig.name)
    return tuple(presi)


def _run_guarded(cmd: list[str], *, timeout: int, budget, name: str):
    ""

















    env = _CONTESTO_MISURE.get(name, {}).get("env")
    if budget is None:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)

    import threading

    from sbk_resources import SEG_CRITICAL, pressure, tree_footprint



    state = {"peak": 0, "killed": None, "chiudo": False}
    stop = threading.Event()
    nel_principale = threading.current_thread() is threading.main_thread()


    dall_app = bool(os.environ.get("SBK_RUN_ID"))
    conta = nel_principale and not dall_app

    def _al_gruppo(sig) -> bool:
        ""
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return False
        except PermissionError:
            try:
                os.kill(proc.pid, sig)
            except ProcessLookupError:
                return False
        return True

    def _gruppo_vivo() -> bool:
        proc.poll()
        return _al_gruppo(0)

    def _fino_a(sigs: tuple) -> None:
        ""






        for sig, wait_s in sigs:
            if not _al_gruppo(sig):
                return
            deadline = time.time() + wait_s
            while True:
                try:
                    if time.time() >= deadline or not _gruppo_vivo():
                        break
                    time.sleep(0.5)
                except KeyboardInterrupt:
                    if dall_app:
                        raise
                    _CHIUSURA["contate"] += 1

    def _terminate(reason: str):
        ""
        state["killed"] = reason
        _fino_a(((signal.SIGCONT, 0), (signal.SIGTERM, 10), (signal.SIGKILL, 0)))

    def _inoltra_interruzione():
        ""





        if os.environ.get("SBK_RUN_ID"):

            stop.set()
            return


        state["chiudo"] = True
        _fino_a(
            (
                (signal.SIGCONT, 0),
                (signal.SIGINT, 10),
                (signal.SIGTERM, 10),
                (signal.SIGKILL, 5),
            )
        )

    def _guard():
        soft = budget.job_bytes
        hard = int(budget.job_bytes * 1.5)
        frozen_at = None
        frozen_why = None



        solo_pericolo = _guardiano_solo_pericolo()
        if solo_pericolo:
            log.info(
                "  [resources] '%s': the guardian stops it only if the machine is in danger (configuration choice)",
                name,
            )


        avvisato = 0

        al_chiudo = None
        while not stop.wait(_GUARDIA_OGNI_S):
            if proc.poll() is not None:
                return
            fp = tree_footprint(proc.pid)
            state["peak"] = max(state["peak"], fp)
            seg = pressure().seg_ratio

            if state["chiudo"]:








                if al_chiudo is None:
                    al_chiudo = fp
                elif fp > al_chiudo and (seg >= SEG_CRITICAL or (fp > hard and not solo_pericolo)):
                    log.error(
                        "  [resources] '%s' is still growing while closing (%.1f GB, %.1f at the start) with the Mac in danger or "
                        "over the limit — SIGKILL now",
                        name,
                        fp / 1024**3,
                        al_chiudo / 1024**3,
                    )
                    _al_gruppo(signal.SIGKILL)
                    return
                if frozen_at is not None:
                    _al_gruppo(signal.SIGCONT)
                    frozen_at, frozen_why = None, None
                continue

            if frozen_at is None:

                if fp > hard and not solo_pericolo:
                    log.error(
                        "  [resources] '%s' over budget (%.1f GB > %.1f GB) — FREEZING",
                        name,
                        fp / 1024**3,
                        hard / 1024**3,
                    )
                    if not _al_gruppo(signal.SIGSTOP):
                        return
                    frozen_at, frozen_why = time.time(), "footprint"
                elif seg >= SEG_CRITICAL:
                    log.error(
                        "  [resources] critical machine (segments %.0f%%) — FREEZING '%s'",
                        seg * 100,
                        name,
                    )
                    if not _al_gruppo(signal.SIGSTOP):
                        return
                    frozen_at, frozen_why = time.time(), "pressione"
                elif fp > soft and fp >= avvisato + 512 * 1024**2:
                    avvisato = fp
                    log.warning(
                        "  [resources] '%s' at %.1f GB (budget %.1f GB)",
                        name,
                        fp / 1024**3,
                        soft / 1024**3,
                    )
                continue


            waited = time.time() - frozen_at
            if frozen_why == "footprint":




                if waited > _PONTE_S:
                    log.error(
                        "  [resources] '%s' stays over budget — TERMINATING (peak %.1f GB)",
                        name,
                        state["peak"] / 1024**3,
                    )
                    _terminate("budget")
                    return
            else:




                if seg < SEG_CRITICAL * 0.9:
                    log.warning("  [resources] pressure back to normal — resuming '%s'", name)
                    if not _al_gruppo(signal.SIGCONT):
                        return
                    frozen_at, frozen_why = None, None
                elif waited > _PONTE_S:
                    log.error(
                        "  [resources] pressure not back within %d s — TERMINATING '%s'",
                        _PONTE_S,
                        name,
                    )
                    _terminate("pressione")
                    return










    if _stop_chiesto():
        raise KeyboardInterrupt
    if conta:
        _CHIUSURA["rimanda"] += 1
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
            env=env,
        )
    except BaseException as guasto:
        if conta:
            _CHIUSURA["rimanda"] -= 1


        if _stop_chiesto() and not isinstance(guasto, KeyboardInterrupt):
            raise KeyboardInterrupt from guasto
        raise
    try:
        if conta:
            _CHIUSURA["rimanda"] -= 1





        if _stop_chiesto():
            raise KeyboardInterrupt
        t = threading.Thread(target=_guard, daemon=True)
        t.start()



        if dall_app:
            out, err = proc.communicate(timeout=timeout)
        else:
            out, err = _comunica_o_fermati(proc, timeout)
    except subprocess.TimeoutExpired:














        if conta:
            _CHIUSURA["attive"] += 1
        contate = _CHIUSURA["contate"]
        try:
            if dall_app:
                stop.set()
            else:
                state["chiudo"] = True
            log.error("  [resources] '%s' over the timeout — TERMINATING the process", name)
            _terminate("timeout")
            try:
                proc.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                log.error("  [resources] '%s' does not close even after KILL", name)
        finally:
            if conta:
                _CHIUSURA["attive"] -= 1
            stop.set()
        if _CHIUSURA["contate"] > contate:
            log.warning(
                "  [resources] '%s': %d interruptions during the closing for the timeout, counted: the run stops",
                name,
                _CHIUSURA["contate"] - contate,
            )
            raise KeyboardInterrupt from None
        raise
    except BaseException:





        if conta:
            _CHIUSURA["attive"] += 1
        contate = _CHIUSURA["contate"]
        try:
            _inoltra_interruzione()
        finally:
            if conta:
                _CHIUSURA["attive"] -= 1
            stop.set()
        if _CHIUSURA["contate"] > contate:
            log.warning(
                "  [resources] '%s': %d signals during the closing, counted: the ladder has reached the end",
                name,
                _CHIUSURA["contate"] - contate,
            )
        raise
    finally:
        stop.set()

    if state["peak"]:
        log.info("  [resources] peak '%s': %.2f GB", name, state["peak"] / 1024**3)
    if state["killed"]:
        log.error("  [resources] '%s' TERMINATED by the memory guardian", name)

    cp = subprocess.CompletedProcess(cmd, proc.returncode, out, err)


    cp.guard_kill = state["killed"]

    cp.picco = state["peak"]
    return cp







# What the log prints for each class (the codes above stay internal).
CLASSI_EN = {
    "memoria_pressione": "memory pressure",
    "memoria_budget": "memory budget",
    "lock": "lock held",
    "timeout": "timeout",
    "fallito": "failed",
    "errore": "error",
    "configurazione": "setup missing, not retried",
}
# A stage exits with this code when it cannot run on this machine as it is set up (sysexits EX_CONFIG).
EXIT_CONFIGURAZIONE = 78

_FERMATA_TENTATIVI = {
    "memoria_pressione": 4,
    "memoria_budget": 3,
    "lock": 5,
    "timeout": 2,
    "fallito": 2,
    "errore": 2,
    # exit 78 (EX_CONFIG): something is missing that a retry cannot bring (e.g. no embedding model offline)
    "configurazione": 1,


    "abbonamento": 1,

    "abbonamento_non_parte": 1,

    "abbonamento_tempo": 1,

    "abbonamento_guasti": 1,


    "porta_chiusa": 1,


    "aspetta_indice": 1,
}


_ULTIMA_CLASSE: dict[str, str] = {}

_FERMI_PER_CREDITI: set[str] = set()

_RIMANDI: dict[str, list[str]] = {}


_PERSONE: dict[str, list[str]] = {}
_FERMATA_ATTESA_S = {
    "memoria_pressione": 30,
    "memoria_budget": 30,
    "lock": 120,
    "timeout": 60,
    "fallito": 30,
    "errore": 30,



    "abbonamento": 0,
    "abbonamento_non_parte": 0,
    "abbonamento_tempo": 0,
    "abbonamento_guasti": 0,
    "porta_chiusa": 0,
    "aspetta_indice": 0,
    # SBK's class for a missing or wrong configuration: one attempt, no wait
    "configurazione": 0,
}


_ULTIMI_TENTATIVI: dict[str, tuple[int, int]] = {}


_ULTIMA_PORTA: dict[str, dict] = {}


_RE_PORTA = re.compile(
    re.escape(MARCA_PORTA_CHIUSA)
    + r": (?P<file>\S+) (?:perderebbe|would lose) (?P<perse>\d+) (?:righe su|rows out of) (?P<tot>\d+)"
)


def _porta_dall_uscita(testo: str, exit_code) -> dict:
    ""
    m = _RE_PORTA.search(testo or "")
    if not m:
        return {"file": "", "perse": None, "tot": None, "exit": exit_code}
    return {
        "file": m["file"],
        "perse": int(m["perse"]),
        "tot": int(m["tot"]),
        "exit": exit_code,
    }


def run_script(
    name: str,
    script_path: Path,
    extra_args: list[str] | None = None,
    expected_output: Path | None = None,
    *,
    timeout_s: int | None = None,
) -> bool:
    ""







    if not script_path.exists():
        log.error(f"Script not found: {script_path}")
        return False

    _ULTIMI_TENTATIVI.pop(name, None)
    _ULTIMA_PORTA.pop(name, None)
    _RIMANDI.pop(name, None)

    _PERSONE.pop(name, None)
    _FERMI_PER_CREDITI.discard(name)
    classe = ""
    dal_iso = datetime.now(UTC).isoformat()
    for tentativo in range(1, max(_FERMATA_TENTATIVI.values()) + 1):


        if _stop_chiesto():
            raise KeyboardInterrupt
        ok, classe = _run_script_una_volta(
            name, script_path, extra_args, expected_output, timeout_s=timeout_s
        )
        _ULTIMA_CLASSE[name] = "" if ok else classe
        _ULTIMI_TENTATIVI[name] = (
            tentativo,
            tentativo if ok else _FERMATA_TENTATIVI.get(classe, 2),
        )
        if ok:
            if tentativo > 1:


                marcate = _dlq_marca_recuperati(name, script_path, dal_iso, tentativo)
                log.warning(
                    "  🔁 retry: '%s' CLOSED on attempt %d — %d queue entries marked as recovered",
                    name,
                    tentativo,
                    marcate,
                )
            chiuse = _dlq_chiudi_superate(name, script_path, dal_iso)
            if chiuse:
                log.info(
                    "  failure queue: %d old entries of '%s' closed with the note", chiuse, name
                )
            return True
        consentiti = _FERMATA_TENTATIVI.get(classe, 2)
        if tentativo >= consentiti:
            log.error(
                "  ⛔ '%s' did not close after %d attempts (class: %s)",
                name,
                tentativo,
                CLASSI_EN.get(classe, classe),
            )
            return False
        attesa = _FERMATA_ATTESA_S.get(classe, 30)
        log.warning(
            "  🔁 retry: '%s' died (%s) — attempt %d/%d in %d s",
            name,
            CLASSI_EN.get(classe, classe),
            tentativo + 1,
            consentiti,
            attesa,
        )
        _aspetta_o_fermati(attesa)
    return False


def _senza_abbonamento(result) -> bool:
    ""


    testo = f"{getattr(result, 'stdout', '') or ''}\n{getattr(result, 'stderr', '') or ''}".lower()
    return _ha_marca(testo, MARCA_NESSUN_ABBONAMENTO)


def _fermo_per_tempo(result) -> bool:
    ""


    testo = f"{getattr(result, 'stdout', '') or ''}\n{getattr(result, 'stderr', '') or ''}".lower()
    return _ha_marca(testo, MARCA_TEMPO_ABBONAMENTO)


def _fermo_per_guasti(result) -> bool:
    ""

    testo = f"{getattr(result, 'stdout', '') or ''}\n{getattr(result, 'stderr', '') or ''}".lower()
    return _ha_marca(testo, MARCA_GUASTI_ABBONAMENTO)


def _aspetta_l_indice_audio(result) -> bool:
    ""

    testo = f"{getattr(result, 'stdout', '') or ''}\n{getattr(result, 'stderr', '') or ''}".lower()
    return _ha_marca(testo, MARCA_ASPETTA_INDICE_AUDIO)


def _esecutore_non_parte(result) -> bool:
    ""
    testo = f"{getattr(result, 'stdout', '') or ''}\n{getattr(result, 'stderr', '') or ''}".lower()
    return _ha_marca(testo, MARCA_ESECUTORE_NON_PARTE)


def _fermo_per_crediti(result) -> bool:
    ""
    testo = f"{getattr(result, 'stdout', '') or ''}\n{getattr(result, 'stderr', '') or ''}".lower()
    return _ha_marca(testo, MARCA_CREDITI_USO)


def _cede_per_memoria(result) -> bool:
    ""


    testo = f"{getattr(result, 'stdout', '') or ''}\n{getattr(result, 'stderr', '') or ''}".lower()
    if "another instance" in testo or "lock" in testo:
        return False
    return "memoria" in testo or "pressione" in testo or "memory" in testo


def _run_script_una_volta(
    name: str,
    script_path: Path,
    extra_args: list[str] | None = None,
    expected_output: Path | None = None,
    *,
    timeout_s: int | None = None,
) -> tuple[bool, str]:
    ""
    cmd = [sys.executable, str(script_path)]
    if extra_args:
        cmd.extend(extra_args)

    log.info(f"\n{'=' * 60}")
    log.info(f"RUNNING: {name} ({script_path.name} {' '.join(extra_args or [])})")
    log.info(f"{'=' * 60}")






    _budget = _wait_and_budget(name)




    if timeout_s is not None and any(p.nome == name and p.coi_modelli for p in CATENA):

        log.info(
            "  Timeout di questo step: %.1f h (il tempo dato allo stadio piu' il margine per chiudere)",
            timeout_s / 3600,
        )
    elif timeout_s is not None:

        try:
            t_l1 = tetto_l1(name)
            base_l1 = f": {t_l1.base}" if t_l1.secondi == timeout_s else ""

        except Exception:  # noqa: BLE001
            base_l1 = ""
        log.info(
            "  Timeout di questo step: %.1f h (tetto della lettura L1%s)", timeout_s / 3600, base_l1
        )
    else:
        passo = next((p for p in CATENA if p.nome == name), None)
        if passo is None:
            timeout_s = STEP_TIMEOUT_DEFAULT_S
            log.info("  Timeout di questo step: %.1f h (il numero di oggi)", timeout_s / 3600)
        else:
            tetto = tetto_di(passo)
            timeout_s = tetto.secondi
            log.info("  Timeout di questo step: %.1f h (%s)", timeout_s / 3600, tetto.base)





    posto = _registra_nel_budget(name, _budget)
    t0 = time.time()
    status = "completed"
    exit_code = None


    stadio_id = _stadio_id_di(name)
    _CONTESTO_MISURE[name] = {
        "stadio_id": stadio_id,
        "seg_ratio_inizio": _seg_ratio_adesso() if stadio_id else None,

        "env": _ambiente_dello_stadio(stadio_id),
    }
    try:
        result = _run_guarded(cmd, timeout=timeout_s, budget=_budget, name=name)
        elapsed = time.time() - t0
        exit_code = result.returncode
        _CONTESTO_MISURE[name]["lavoro"] = _conto_del_tentativo(stadio_id, t0)


        if result.stdout:
            for line in result.stdout.strip().split("\n")[-20:]:
                log.info(f"  {line}")
        if result.returncode == EXIT_LOCK_ATTIVO and _senza_abbonamento(result):



            log.warning(
                "  FERMO PER L'ABBONAMENTO (exit 75) dopo %.1f s: nessun abbonamento da prestare, quello letto "
                "resta e il giro dopo riprende",
                elapsed,
            )
            _mostra_stderr(name, result.stderr, fallito=False)
            _log_metrics(name, script_path, "senza_abbonamento", elapsed, exit_code)
            return False, "abbonamento"
        if result.returncode == EXIT_LOCK_ATTIVO and _fermo_per_tempo(result):


            log.warning(
                "  RIPRENDE AL GIRO DOPO (exit 75) dopo %.1f s: %s",
                elapsed,
                DETTAGLIO_TEMPO_ABBONAMENTO,
            )
            _mostra_stderr(name, result.stderr, fallito=False)
            _log_metrics(name, script_path, "riprende", elapsed, exit_code)
            return False, "abbonamento_tempo"
        if result.returncode == EXIT_LOCK_ATTIVO and _aspetta_l_indice_audio(result):



            log.warning(
                "  RIPRENDE AL GIRO DOPO (exit 75) dopo %.1f s: %s",
                elapsed,
                DETTAGLIO_ASPETTA_INDICE_AUDIO,
            )
            _mostra_stderr(name, result.stderr, fallito=False)
            _log_metrics(name, script_path, "riprende", elapsed, exit_code)
            return False, "aspetta_indice"
        if result.returncode == 1 and _fermo_per_guasti(result):


            log.warning(
                "  RIPRENDE AL GIRO DOPO (exit 1) dopo %.1f s: %s",
                elapsed,
                DETTAGLIO_GUASTI_ABBONAMENTO,
            )
            _mostra_stderr(name, result.stderr, fallito=False)
            _log_metrics(name, script_path, "riprende", elapsed, exit_code)
            return False, "abbonamento_guasti"
        if result.returncode == 2 and _esecutore_non_parte(result):
            log.error(
                "  THE SUBSCRIPTION EXECUTOR DOES NOT START (exit 2) after %.1f s: the reason is in the log below",
                elapsed,
            )
            _mostra_stderr(name, result.stderr, fallito=True)
            _log_metrics(name, script_path, "esecutore_non_parte", elapsed, exit_code)
            if _fermo_per_crediti(result):
                _FERMI_PER_CREDITI.add(name)
            return False, "abbonamento_non_parte"
        if result.returncode == EXIT_LOCK_ATTIVO and _cede_per_memoria(result):




            log.warning(
                "  YIELDS ITS SLOT FOR MEMORY (exit 75) after %.1f s: retry when the Mac has space",
                elapsed,
            )
            _mostra_stderr(name, result.stderr, fallito=True)
            _log_metrics(name, script_path, "yield_memoria", elapsed, exit_code)
            _dlq_add_failure(
                name,
                script_path,
                "Exit 75: yields its slot for memory",
                "memory_yield",
                stderr=result.stderr,
            )
            return False, "memoria_pressione"
        if result.returncode == EXIT_LOCK_ATTIVO:



            log.error(
                "  LOCK HELD by another instance (exit 75) after %.1f s: the stage did NOT run",
                elapsed,
            )
            _mostra_stderr(name, result.stderr, fallito=True)
            _log_metrics(name, script_path, "lock", elapsed, exit_code)
            _dlq_add_failure(
                name, script_path, "Exit 75: lock held", "lock_tenuto", stderr=result.stderr
            )
            return False, "lock"
        if result.returncode != 0:
            ucciso = getattr(result, "guard_kill", None)
            if ucciso in ("budget", "pressione"):
                log.error("  KILLED by the memory guardian (%s) in %.1fs", ucciso, elapsed)
                _mostra_stderr(name, result.stderr, fallito=True)
                _log_metrics(name, script_path, f"killed_{ucciso}", elapsed, exit_code)
                picco = (getattr(result, "picco", 0) or 0) / 1024**3


                _dlq_add_failure(
                    name,
                    script_path,
                    f"Memory guardian: {ucciso} (peak {picco:.1f} GB)",
                    "memory_kill",
                )
                return False, f"memoria_{ucciso}"
            if MARCA_PORTA_CHIUSA in f"{result.stdout or ''}\n{result.stderr or ''}":





                _ULTIMA_PORTA[name] = _porta_dall_uscita(
                    f"{result.stdout or ''}\n{result.stderr or ''}", exit_code
                )
                log.error(
                    "  GATE CLOSED (exit %s) after %.1f s: the file did not go down, it stayed as it was",
                    exit_code,
                    elapsed,
                )
                _mostra_stderr(name, result.stderr, fallito=True)
                _log_metrics(name, script_path, "porta_chiusa", elapsed, exit_code)
                return False, "porta_chiusa"
            log.error(f"  FAILED (exit {result.returncode}) in {elapsed:.1f}s")
            _mostra_stderr(name, result.stderr, fallito=True)
            status = "failed"
            _log_metrics(name, script_path, status, elapsed, exit_code)
            if result.returncode in _SEGNALI_DA_FUORI:



                chiesto = _stop_chiesto_dall_app()
                _dlq_add_failure(
                    name,
                    script_path,
                    f"Exit {result.returncode}: signal {-result.returncode} from outside "
                    "(not the guardian, not the time cap)",
                    "fermato",
                    stderr=result.stderr,
                    extra={
                        "status": "resolved",
                        "resolved_at": datetime.now(UTC).isoformat(),


                        "resolution_note": "stopped on request from the app",
                    }
                    if chiesto
                    else None,
                )
                return False, "fallito"
            if result.returncode == EXIT_CONFIGURAZIONE:
                # Deterministic: the same run fails the same way, so it is not retried.
                _dlq_add_failure(
                    name,
                    script_path,
                    f"Exit {result.returncode}: setup missing (not retried)",
                    "script_failure",
                    stderr=result.stderr,
                )
                return False, "configurazione"
            try:
                from conio import MARCATORE as conio

            except Exception:  # noqa: BLE001
                conio = ""
            _dlq_add_failure(
                name,
                script_path,
                f"Exit {result.returncode}",
                "gate_conio" if conio and conio in (result.stderr or "") else "script_failure",
                stderr=result.stderr,
            )
            return False, "fallito"

        log.info(f"  OK in {elapsed:.1f}s")
        if riga := _riga_del_lavoro(_CONTESTO_MISURE[name].get("lavoro")):
            log.info("  %s", riga)
        try:
            _controlla_lo_stadio(name, t0, elapsed, result)

        except Exception as e:  # noqa: BLE001
            log.warning("  end-of-stage checks not done: %s", e)

        _RIMANDI[name] = righe_rimandate(f"{result.stdout or ''}\n{result.stderr or ''}")

        _PERSONE[name] = righe_persona(f"{result.stdout or ''}\n{result.stderr or ''}")





        _mostra_stderr(name, result.stderr, fallito=False)


        if expected_output and expected_output.exists():
            if expected_output.stat().st_size == 0:
                log.warning("  WARNING: %s produced empty output file: %s", name, expected_output)
        elif expected_output:
            log.warning("  WARNING: %s exited 0 but output file missing: %s", name, expected_output)

        _log_metrics(name, script_path, status, elapsed, exit_code)
        return True, ""

    except subprocess.TimeoutExpired:
        elapsed = time.time() - t0


        log.error("  TIMEOUT after %.0f s (%.1f h)", timeout_s, timeout_s / 3600)
        _log_metrics(name, script_path, "timeout", elapsed, -2)
        _dlq_add_failure(name, script_path, f"Timeout after {timeout_s}s", "timeout")
        return False, "timeout"
    except Exception as e:
        elapsed = time.time() - t0
        log.error(f"  ERROR: {e}")
        _log_metrics(name, script_path, "error", elapsed, -1)
        _dlq_add_failure(name, script_path, str(e)[:500], type(e).__name__)
        return False, "errore"
    finally:
        if posto is not None:
            posto.release()


def _registra_nel_budget(name: str, budget):
    ""
    if budget is None:
        return None
    try:
        from sbk_resources import Lease

        frac = budget.job_bytes / budget.total_ram
        posto = Lease(f"pipeline:{name}", need_frac=frac, klass="pipeline")
        posto.registra(frac)
        return posto

    except Exception as e:  # noqa: BLE001
        log.warning("  [resources] slot in shared budget not registered: %s", e)
        return None


def _quando_ultima_estrazione() -> str:
    ""





    try:
        d = json.loads(KNOWLEDGE_LAST_EXTRACTION_FILE.read_text(encoding="utf-8"))
        return str(d.get("last_extraction", ""))
    except (OSError, ValueError, TypeError):
        return ""


def _allarme_silenzio_kb() -> None:
    ""






    giorni = kb_giorni_di_silenzio()
    if giorni is None and not KNOWLEDGE_LAST_EXTRACTION_FILE.parents[1].exists():
        # A fresh install: no knowledge folder at all yet, so there is no silence to report.
        log.info("  KB: not built yet (nothing downloaded or read so far).")
        return
    if giorni is None:
        log.error(
            "  ⛔ I don't know when the KB last received data (%s missing or unreadable).",
            KNOWLEDGE_LAST_EXTRACTION_FILE,
        )
        return
    if giorni >= KB_SILENZIO_GIORNI:
        log.error(
            "  ⛔ The knowledge store has not received data for %.0f days (threshold %d). "
            "Ingestion idle. What to do: "
            "uv run python tools/cross-source/xs-pipeline-run.py --ingest "
            "(free, rereads the sources already on disk) or --all (includes the "
            "paid stages, asks for consent).",
            giorni,
            KB_SILENZIO_GIORNI,
        )
    else:
        log.info("  KB: last extraction %.1f days ago.", giorni)


def _gate_estrazione_passata(prima: str, stage_ok: bool) -> list[str]:
    ""












    dopo = _quando_ultima_estrazione()
    if not stage_ok:
        return []
    if not dopo:
        riga = (
            "Knowledge extract exited 0 but last-extraction.json is missing or unreadable: "
            "it is NOT proven that the KB received anything"
        )
        log.error("  ⛔ %s", riga)
        return [riga]
    if dopo == prima:
        riga = (
            f"Knowledge extract exited 0 but last-extraction.json did not advance "
            f"(stuck at {dopo}): the KB received nothing in this run"
        )
        log.error("  ⛔ %s", riga)
        return [riga]
    log.info("  ✅ Extraction recorded: last-extraction.json now says %s", dopo)
    return []








AVVISO_QUALITA = "ratchet PEGGIORATI"


def _di_qualita(avvisi: list) -> tuple[list[str], list[str]]:
    ""
    qualita = [str(a) for a in avvisi if str(a).startswith(AVVISO_QUALITA)]
    return [a for a in avvisi if not str(a).startswith(AVVISO_QUALITA)], qualita














NOTA_VOTI_VECCHI = "quality scores from an earlier run for"

NOTA_VELOCI = "steps closed in under a tenth of their usual time"

NOTA_ERRORI = "steps closed with error lines"
NOTA_MAI_COSTRUITE = "sources declared but never built"
NOTA_MAI_RILETTE = "sources downloaded and never reread"
NOTA_L0_INDIETRO = "L0 behind its own schedule"
NOTA_L0_NON_MISURABILE = "L0 not measurable for"
NOTA_FUORI_REGISTRO = "sources the pipeline runs but the registry does not know"
# Start of each status note -> the short label of the run summary (" · sources to connect: 2").
NOTE_FONTI = {
    NOTA_MAI_COSTRUITE: "sources to connect",
    NOTA_MAI_RILETTE: "sources downloaded and never reread",
    NOTA_L0_INDIETRO: "sources behind",
    NOTA_L0_NON_MISURABILE: "unmeasurable sources",
    NOTA_FUORI_REGISTRO: "sources outside the registry",
    NOTA_VOTI_VECCHI: "sources with old quality scores",
    NOTA_VELOCI: "steps too fast",
    NOTA_ERRORI: "steps closed with errors in the registry",
}
# The same notes as older versions wrote them (Italian), still recognised when old run logs are read.
NOTE_FONTI_VECCHIE = {
    "sorgenti dichiarate e mai costruite": "sources to connect",
    "sorgenti che si scaricano ma nessuno rilegge": "sources downloaded and never reread",
    "L0 oltre il proprio ritmo": "sources behind",
    "L0 non misurabile per": "unmeasurable sources",
    "sorgenti che la pipeline lancia ma il registro non conosce": "sources outside the registry",
    "voti di qualita' del giro prima per": "sources with old quality scores",
    "step chiusi in meno di un decimo del solito": "steps too fast",
    "step chiusi con righe di errore": "steps closed with errors in the registry",
}





NOTA_RIMANDATI = "parts postponed to the next run"
NOTE_FONTI[NOTA_RIMANDATI] = "parti rimandate"
PREFISSI_RIMANDATO = ("rimandato al giro dopo:", "postponed to the next run:")
_RE_LOTTO_ASPETTA = re.compile(r"\bil lotto \S+ aspetta \d+ letture\b")


def righe_rimandate(testo: str) -> list[str]:
    ""

    fuori: list[str] = []
    for riga in (testo or "").splitlines():
        riga = riga.strip()
        prefisso = next((p for p in PREFISSI_RIMANDATO if riga.lower().startswith(p)), None)
        if prefisso:
            fuori.append(riga[len(prefisso) :].strip())
        elif m := _RE_LOTTO_ASPETTA.search(riga):
            fuori.append(m.group(0))
    return list(dict.fromkeys(x for x in fuori if x))







NOTA_PERSONA = "cose che aspettano una persona"
NOTE_FONTI[NOTA_PERSONA] = "cose che aspettano una persona"



NOTA_DEPOSITO = "conii fermati al deposito in questo giro"
NOTE_FONTI[NOTA_DEPOSITO] = "conii al deposito"
PREFISSI_PERSONA = ("aspetta una persona:", "waiting for a person:")


def righe_persona(testo: str) -> list[str]:
    ""

    fuori: list[str] = []
    for riga in (testo or "").splitlines():
        riga = riga.strip()
        prefisso = next((p for p in PREFISSI_PERSONA if riga.lower().startswith(p)), None)
        if prefisso:
            fuori.append(riga[len(prefisso) :].strip())
    return list(dict.fromkeys(x for x in fuori if x))


def righe_unite(per_stadio: dict[str, list[str]]) -> dict[str, list[str]]:
    ""




    unite: dict[str, list[str]] = {}
    for pid, righe in per_stadio.items():
        for r in righe:
            stadi = unite.setdefault(r, [])
            if pid not in stadi:
                stadi.append(pid)
    return unite


def nota_unita(nota: str, per_stadio: dict[str, list[str]]) -> str:
    ""

    return f"{nota}: {', '.join(per_stadio)} — " + "; ".join(
        f"{', '.join(stadi)}: {frase}" for frase, stadi in righe_unite(per_stadio).items()
    )


@dataclass(frozen=True)
class FuoriDalRun:
    ""


    chiave: str
    cosa: str
    perche: str





FUORI_DAL_RUN: tuple[FuoriDalRun, ...] = (
    FuoriDalRun(
        "taglio_lunghe",
        "cutting recordings of three hours and more (tools/plaud/pl_lunghe.py)",
        "stays manual, because it uploads new pieces to Plaud and a write like that is decided by hand",
    ),
    FuoriDalRun(
        "meet_senza_testo",
        "Meet videos without text",
        "the run does not download or transcribe them, only those that already have a text come in",
    ),
    FuoriDalRun(
        "pulizia_catena",
        "cleaning the chain of wrong or useless texts (tools/audio/au-catena-pulizia.py)",
        "stays manual, because it sets aside rows already written in the search, in the facts and in the KB",
    ),
    FuoriDalRun(
        "voci_solo_plaud",
        "separate voices and readings of who speaks for the tools other than Plaud",
        "Tactiq, Attio, Gemini, Meet, memos and mail keep the names of their own platform",
    ),
)


AVVISO_PRIMA = "before starting"
# Prefix written by older versions, still recognised when old run logs are read.
AVVISI_PRIMA_VECCHI = ("prima di partire",)


def _note_di_stato(avvisi: list) -> tuple[list, list[str]]:
    ""
    inizi = (*NOTE_FONTI, *NOTE_FONTI_VECCHIE, AVVISO_PRIMA, *AVVISI_PRIMA_VECCHI)
    note = [str(a) for a in avvisi if str(a).startswith(inizi)]
    return [a for a in avvisi if not str(a).startswith(inizi)], note


def _nota_qualita_dei_segnali() -> str:
    ""




    try:
        meta = json.loads((ENRICHED_DIR / "signal-quality-index.json").read_text(encoding="utf-8"))
        mancanti = meta.get("_meta", {}).get("fonti_mancanti") or {}
    except (OSError, ValueError, AttributeError):
        return ""
    if not isinstance(mancanti, dict) or not mancanti:
        return ""
    fonti = sorted(mancanti)
    return f"{NOTA_VOTI_VECCHI}: {', '.join(fonti)} — " + "; ".join(
        f"{f} {mancanti[f]}" for f in fonti
    )


def _fonti_non_indicizzate() -> dict[str, str]:
    ""
    try:
        d = json.loads(FONTI_NON_INDICIZZATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    fonti = d.get("fonti") if isinstance(d, dict) else None
    return {str(k): str(v) for k, v in fonti.items()} if isinstance(fonti, dict) else {}




_RE_VOCE_UNITA = re.compile(r"(?:^|; )[a-z0-9_]+(?:, [a-z0-9_]+)*: ")


def _coda_note(note: list[str]) -> str:
    ""



    etichette = {**NOTE_FONTI_VECCHIE, **NOTE_FONTI}
    pezzi = []
    for nota in note:
        inizio = next((k for k in etichette if nota.startswith(k)), None)
        if inizio == NOTA_DEPOSITO:

            m = re.match(r"\s*:?\s*(\d+)", nota[len(inizio) :])
            pezzi.append(f" · {NOTE_FONTI[inizio]}: {m.group(1) if m else '?'}")
        elif inizio in (NOTA_PERSONA, NOTA_RIMANDATI) and " — " in nota:
            voci = nota.split(" — ", 1)[1]
            pezzi.append(f" · {NOTE_FONTI[inizio]}: {len(_RE_VOCE_UNITA.findall(voci))}")
        elif inizio:
            elenco = nota[len(inizio) :].lstrip(": ").split(" (", 1)[0].split(" — ", 1)[0]
            n = len([x for x in elenco.split(",") if x.strip()])
            pezzi.append(f" · {etichette[inizio]}: {n}")
    prima = sum(1 for nota in note if nota.startswith((AVVISO_PRIMA, *AVVISI_PRIMA_VECCHI)))
    if prima:
        pezzi.append(f" · pre-start notes: {prima}")
    return "".join(pezzi)


def _avvisi_estrazione() -> list[str]:
    ""














    try:
        d = json.loads(KNOWLEDGE_LAST_EXTRACTION_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as e:
        return [f"extraction safeguards NOT read ({type(e).__name__})"]
    st = (d.get("stats") or {}) if isinstance(d, dict) else {}
    fuori = []

    conio = st.get("conio") or {}
    if conio.get("rosso"):
        fuori.append("CONIO GATE RED: " + str(conio.get("perche") or ""))
    try:
        dep_righe, dep_fatti = (
            int(st.get("depositate_righe") or 0),
            int(st.get("depositati_fatti") or 0),
        )
    except (TypeError, ValueError):
        dep_righe = dep_fatti = 0
    if dep_righe:
        fuori.append(
            f"{NOTA_DEPOSITO}: {dep_righe} rows with {dep_fatti} facts, in knowledge/deposito/fatti.jsonl. They are not in the "
            "brain and no stage rereads them on its own: uv run python tools/deposito.py --riepilogo "
            "~/.sbk-data/knowledge/deposito/fatti.jsonl"
        )
    for riga in fuori:
        if riga.startswith(NOTA_DEPOSITO):
            log.warning("  ○ %s", riga)
        else:
            log.error("  ⛔ %s", riga)
    return fuori


def _avviso_l1_non_aggiornato(mode: str) -> None:
    ""














    log.info("\n=== ⚠️  This command does NOT update the sources ===")
    log.info(
        "  %s rebuilds L2+L3 from what L1 has ALREADY written to disk. "
        "No new email, chat, call or CRM record enters from here.",
        FLAG_MODO.get(mode, mode),
    )
    interactions = WATCHED_FILES.get("interactions")
    if interactions is not None and interactions.exists():
        eta_h = (time.time() - interactions.stat().st_mtime) / 3600
        log.info(
            "  Last L1 data on disk (%s): %.0f days ago (%.0f h).",
            interactions.name,
            eta_h / 24,
            eta_h,
        )
    log.info(
        "  To reread the sources from the L0 files already on disk: "
        "uv run python tools/cross-source/xs-pipeline-run.py --ingest "
        "(or --all, which also includes the paid stages)."
    )













import sorgenti as _registro_l0  # noqa: E402

L0_CARTELLA_DIVERSA = _registro_l0.CARTELLA_L0_DIVERSA


L0_MAX_FILE_SCANSIONATI = 4000


def _l0_dir(sorgente: str) -> Path:



    import sorgenti as _reg

    base = _reg.sorgente_di(sorgente)
    return DATA_ROOT / L0_CARTELLA_DIVERSA.get(base, base)
















NON_E_DATO = (
    "*.log",
    "*_summary.json",
    "*-summary.json",
    "*summary*.json",
    "*-index.json",
    "*index.json",
    "accounts.json",
    "*checkpoint*",
    "*-config.json",
    "*-cache.json",
    "*-partial.json",
    "*-to-scrape.json",
    "*.bak",
    "*.backup*",


    "*.sqlite-shm",
    "*.sqlite-wal",
    "*.sqlite-journal",
)


def _e_dato(f: Path) -> bool:
    from fnmatch import fnmatch

    return not any(fnmatch(f.name, m) for m in NON_E_DATO)


def _mtime_piu_recente(radice: Path, *, salta: tuple[str, ...] = ("processed",)) -> float | None:
    ""




    if not radice.exists():
        return None
    piu_recente = None
    visti = 0
    pile = [radice]
    while pile and visti < L0_MAX_FILE_SCANSIONATI:
        cur = pile.pop()
        try:
            for e in os.scandir(cur):
                if visti >= L0_MAX_FILE_SCANSIONATI:
                    break
                if e.is_dir(follow_symlinks=False):
                    if e.name not in salta and not e.name.startswith("."):
                        pile.append(Path(e.path))
                    continue
                visti += 1
                if not _e_dato(Path(e.path)):
                    continue
                try:
                    m = e.stat().st_mtime
                except OSError:
                    continue
                if piu_recente is None or m > piu_recente:
                    piu_recente = m
        except OSError:
            continue
    return piu_recente


def eta_l0() -> dict[str, float | None]:
    ""





    import sorgenti as _reg










    sorgenti = sorted({*L1_SCRIPTS_PRE, *L1_SCRIPTS_BASE, *L1_SCRIPTS_DEPENDENT, *_reg.attive()})
    if ENABLED_SOURCES:
        # enabled_sources set: the age of the sources it lists only (empty = every source).
        sorgenti = sorted(_solo_abilitate(dict.fromkeys(sorgenti), set()))
    misure = {s: _eta_di(s, _reg) for s in sorgenti}
    if "attio" in misure:
        misure["attio"] = _eta_attio(misure["attio"])
    return misure


def _spazi_attio() -> list[str]:
    ""



    try:
        if str(_TOOLS_DIR / "attio") not in sys.path:
            sys.path.insert(0, str(_TOOLS_DIR / "attio"))
        import at_spazi

        cartelle = [s.cartella for s in at_spazi.spazi()]
    except Exception as e:  # noqa: BLE001 - the age is still given, with the main folder only
        log.debug("Attio spaces not read (%s): only attio/ is measured", e)
        cartelle = []
    return ["attio", *[c for c in cartelle if c != "attio"]]


def eta_spazi_attio() -> dict[str, float | None]:
    ""




    import sorgenti as _reg

    modelli = _reg.dato_di("attio")
    fuori: dict[str, float | None] = {}
    for cartella in _spazi_attio():
        radice = DATA_ROOT / cartella
        tempi = [f.stat().st_mtime for f in _reg.file_del_dato(radice, modelli) if _e_dato(f)]
        fuori[cartella] = max(tempi) if tempi else None
    return fuori


def _eta_attio(principale: float | None) -> float | None:
    ""




    try:
        spazi = eta_spazi_attio()
    except Exception as e:  # noqa: BLE001 - the measure stays at the main folder
        log.debug("age of the Attio spaces not measured (%s)", e)
        return principale
    con_dato = [m for m in spazi.values() if m is not None]
    return min(con_dato) if con_dato else principale


def _eta_di(sorgente: str, reg) -> float | None:
    ""

















    radice = _l0_dir(sorgente)
    modelli = reg.dato_di(sorgente)
    if not modelli:
        return _mtime_piu_recente(radice)
    if not radice.exists():
        return None


    import sorgenti as _reg_file

    tempi = [f.stat().st_mtime for f in _reg_file.file_del_dato(radice, modelli) if _e_dato(f)]



    return max(tempi) if tempi else None


def _stampa_spazi_attio(ora: float) -> list[str]:
    ""

    try:
        spazi = eta_spazi_attio()
    except Exception as e:  # noqa: BLE001 - the Attio row above stays
        log.debug("age of the Attio spaces not measured (%s)", e)
        return []
    if len(spazi) < 2:
        return []
    senza = []
    for cartella, m in spazi.items():
        if m is None:
            senza.append(f"attio ({cartella})")
            log.warning(
                "    · %-20s no data file (space never downloaded or without a key)", cartella
            )
            continue
        quando = datetime.fromtimestamp(m, UTC).astimezone().strftime("%Y-%m-%d %H:%M")
        log.info("    · %-20s %s  (%.1f days ago)", cartella, quando, (ora - m) / 86400)
    return senza


def _stampa_eta_l0() -> list[str]:
    ""








    import sorgenti as _reg

    misure = eta_l0()
    ora = time.time()
    note = []
    log.info("\n=== L0 age (the KB will reach THIS date, not today) ===")
    assenti, vecchie, fuori_registro = [], [], []
    for sorgente, m in sorted(misure.items()):
        giorni = None if m is None else (ora - m) / 86400
        livello, frase = _reg.giudizio(sorgente, giorni)
        if livello == "chiusa":
            log.info("  %s", frase)
            continue
        if m is None and _non_ancora_scaricata(sorgente):
            # No folder under the data root: never downloaded or imported. Not an age problem.
            log.info("  %-12s not downloaded yet", sorgente)
            continue
        if livello == "ignota":
            (fuori_registro if sorgente not in _reg.SORGENTI else assenti).append(sorgente)
            log.warning("  ⚠️  %s", frase)
            continue
        if m is None:


            log.info("  %s", frase)
            continue

        quando = datetime.fromtimestamp(m, UTC).astimezone().strftime("%Y-%m-%d %H:%M")
        riga = f"  {sorgente:<12} {quando}  ({giorni:.1f} days ago)"
        if livello == "attenzione":
            vecchie.append(f"{sorgente} {giorni:.0f}g")
            log.warning("%s  ⚠️  %s", riga, frase.split(": ", 1)[1])
        else:
            log.info(riga)
        if sorgente == "attio":
            assenti.extend(_stampa_spazi_attio(ora))







    solo_l0 = sorted(k for k, v in _reg.attive().items() if not v.l1)
    if solo_l0:
        log.warning(
            "  ◐ downloaded but never reread (%d): %s — the data piles up and no one opens it",
            len(solo_l0),
            ", ".join(solo_l0),
        )
        note.append(f"{NOTA_MAI_RILETTE}: " + ", ".join(solo_l0))

    mancanti = _reg.da_costruire()
    if mancanti:
        log.warning(
            "  ○ declared but never built (%d): %s",
            len(mancanti),
            ", ".join(sorted(mancanti)),
        )
        note.append(
            f"{NOTA_MAI_COSTRUITE}: {', '.join(sorted(mancanti))} "
            "(list and reason in tools/sorgenti.py)"
        )

    if vecchie:
        note.append(f"{NOTA_L0_INDIETRO}: " + ", ".join(vecchie))
    if assenti:
        note.append(f"{NOTA_L0_NON_MISURABILE}: " + ", ".join(assenti))
    if fuori_registro:
        note.append(
            f"{NOTA_FUORI_REGISTRO}: "
            + ", ".join(fuori_registro)
            + " — declare them in tools/sorgenti.py"
        )
    log.info(
        "  The L0 download is NOT orchestrated from here: to update it "
        "`tools/cross-source/xs-l0-refresh.py` (all sources, `--only` for some)."
    )
    return note














SOGLIA_VUOTI_RELAZIONI = 0.05
RELAZIONI_PARQUET = DATA_ROOT / "l3" / "nlp" / "relationship-facts.parquet"

REGISTRO_RIPARAZIONI = DATA_ROOT / "l3" / "meta" / "riparazioni.json"


CURA_RIGENERA = "uv run python tools/cross-source/xs-l3-rigenera-relazioni.py --scrivi"


CURA_COPIA = "uv run python tools/cross-source/xs-l0-refresh.py --brain-copy"


GIORNI_RETE = 7

FONTI_NON_INDICIZZATE = DATA_ROOT / "l3" / "vectordb" / "fonti-non-indicizzate.json"


def registro_riparazioni() -> dict:
    ""
    try:
        d = json.loads(REGISTRO_RIPARAZIONI.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def salute_parquet_relazioni(percorso: Path | None = None) -> dict:
    ""





    percorso = percorso or RELAZIONI_PARQUET
    esito = {
        "percorso": str(percorso),
        "righe": 0,
        "vuoti": None,
        "schema_version": None,
        "sano": True,
        "perche": "",
    }
    if not percorso.exists():


        esito["perche"] = "parquet missing (not yet extracted)"
        return esito
    try:
        import pyarrow.parquet as pq

        tab = pq.read_table(percorso, columns=["predicate", "object"])
        righe = tab.num_rows
        esito["righe"] = righe
        if righe:
            vuoti = 0
            pred = tab.column("predicate").to_pylist()
            obj = tab.column("object").to_pylist()
            for p, o in zip(pred, obj, strict=False):
                if not str(p or "").strip() or not str(o or "").strip():
                    vuoti += 1
            esito["vuoti"] = vuoti / righe
    except Exception as e:  # noqa: BLE001 — misura opzionale, mai fatale
        esito["perche"] = f"symptom NOT measured ({type(e).__name__}: {e})"
        return esito

    try:
        from sbk_config import leggi_sidecar_schema

        esito["schema_version"] = leggi_sidecar_schema(percorso)
    except Exception:  # noqa: BLE001
        esito["schema_version"] = None

    quota = esito["vuoti"]
    if quota is not None and quota > SOGLIA_VUOTI_RELAZIONI:
        fatta = registro_riparazioni().get("rigenera-relazioni")
        esito["sano"] = False
        esito["perche"] = (
            f"{quota:.1%} of the {esito['righe']} rows have empty `predicate` or `object` "
            f"(threshold {SOGLIA_VUOTI_RELAZIONI:.0%}). "
            + (
                f"The registry says the regeneration was already done on {fatta.get('quando')} "
                f"and the symptom did NOT clear: open the case, do not rerun blindly."
                if fatta
                else f"One-shot repair NEVER run. The cure is: {CURA_RIGENERA}"
            )
        )
    return esito


def _chiave_api_presente() -> bool:
    """True when ANTHROPIC_API_KEY is in the environment or in the .env of the repo."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return True
    try:
        from dotenv import load_dotenv

        load_dotenv(_TOOLS_DIR.parent / ".env", override=False)
    except Exception:  # noqa: BLE001
        return False
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _store_da_proteggere() -> bool:
    """True if <data root>/knowledge holds at least one file (same test as backup_kb)."""
    kb = DATA_ROOT / "knowledge"
    try:
        return kb.is_dir() and any(p.is_file() for p in kb.rglob("*"))
    except OSError:
        return True


def _tar_dello_store() -> tuple[float | None, str]:
    ""




    try:
        import importlib.util

        perc = _TOOLS_DIR / "util" / "sb-kb-ripara.py"
        spec = importlib.util.spec_from_file_location("sb_kb_ripara_per_pipeline", perc)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        tar = m.tar_piu_recente()
    except Exception as e:  # noqa: BLE001
        return None, f"store tar not verifiable ({type(e).__name__})"
    if tar is None:
        return None, "no store tar found"
    return tar.stat().st_mtime, str(tar)


def _ultima_scrittura_del_cervello() -> float | None:
    ""


    radice = DATA_ROOT / "knowledge"
    if not radice.is_dir():
        return None
    ultima = radice.stat().st_mtime
    for cartella, dirs, files in os.walk(radice):
        for nome in (*dirs, *files):
            try:
                t = os.lstat(os.path.join(cartella, nome)).st_mtime
            except OSError:
                continue
            if t > ultima:
                ultima = t
    return ultima


def _fai_la_copia_del_cervello() -> bool:
    ""



    log.warning(
        "  ⚠️  the brain copy is old or missing: making it now, before changing it"
    )
    t0 = time.time()
    try:
        r = subprocess.run(
            [
                sys.executable,
                str(_TOOLS_DIR / "cross-source" / "xs-l0-refresh.py"),
                "--brain-copy",
                "--dir",
                str(DATA_ROOT / "logs" / "copie-del-cervello"),
            ],
            capture_output=True,
            text=True,
            timeout=3600,
        )
    except (OSError, subprocess.SubprocessError) as e:
        log.error("  ⛔ brain copy failed: %s", e)
        return False
    quando, dove = _tar_dello_store()
    buona = r.returncode == 0 and quando is not None
    buona = buona and (time.time() - quando) / 86400 <= GIORNI_RETE
    if buona:
        log.info("  brain copy done in %.0f s: %s", time.time() - t0, dove)
    else:
        coda = (r.stdout + r.stderr).strip()[-300:]
        log.error("  ⛔ brain copy failed (exit %s): %s", r.returncode, coda)
    return buona





def _abbonamento_disponibile(stadio: str | None = None) -> bool:
    ""






    try:
        import xs_abbonamento

        return bool(xs_abbonamento.disponibile(xs_abbonamento.MODELLO, stadio=stadio))

    except Exception as e:  # noqa: BLE001
        log.warning("  subscription: the executor cannot be read (%s)", type(e).__name__)
        return False











def _ricava_ingressi_fermi() -> dict[str, tuple[tuple[Path, str], ...]]:
    fuori: dict[str, tuple[tuple[Path, str], ...]] = {}
    for p in CATENA:
        voci: list[tuple[Path, str]] = []
        for aid in p.legge or ():
            a = ARTEFATTI.get(aid)
            if a is None or not a.fuori_catena or a.modo == "a_mano":
                continue
            if a.tipo not in ("file", "cartella"):
                continue
            voci.extend(
                (DATA_ROOT / rel, a.fuori_catena)
                for rel in (a.percorso, *a.altri)
                if "*" not in rel
            )
        if voci:
            fuori[p.id] = tuple(voci)
    return fuori


INGRESSI_FERMI: dict[str, tuple[tuple[Path, str], ...]] = _ricava_ingressi_fermi()
GIORNI_INGRESSO_FERMO = 30


def _ingressi_fermi(dentro: list) -> list[str]:
    ""




    fermi: dict[Path, tuple[str, set[str]]] = {}
    mancanti: dict[Path, tuple[str, set[str]]] = {}
    for p in dentro:
        for f, chi in INGRESSI_FERMI.get(p.id, ()):
            if not f.exists():
                mancanti.setdefault(f, (chi, set()))[1].add(p.nome)
            elif (time.time() - f.stat().st_mtime) / 86400 > GIORNI_INGRESSO_FERMO:
                fermi.setdefault(f, (chi, set()))[1].add(p.nome)
    return [
        f"input idle since {datetime.fromtimestamp(f.stat().st_mtime):%d/%m/%Y}, {chi}: "
        f"{f.name}, read by {', '.join(sorted(stadi))}"
        for f, (chi, stadi) in sorted(fermi.items())
    ] + [
        f"missing input, {chi}: {f.name}, read by {', '.join(sorted(stadi))}"
        for f, (chi, stadi) in sorted(mancanti.items())
    ]


def precondizioni(modo: str) -> tuple[dict[str, str], list[str]]:
    ""











    dentro = perimetro(modo)
    richieste = {c for p in dentro for c in p.precondizioni}
    blocchi: dict[str, str] = {}
    avvisi: list[str] = _ingressi_fermi(dentro)






    stadi_coi_modelli = [
        p.id for p in dentro if "abbonamento" in p.precondizioni and not p.fuori_dal_regime
    ]
    if stadi_coi_modelli and not any(_abbonamento_disponibile(s) for s in stadi_coi_modelli):
        blocchi["abbonamento"] = _SENZA_ABBONAMENTO

    if "chiave_api" in richieste and not _chiave_api_presente():
        blocchi["chiave_api"] = (
            "no model key, ANTHROPIC_API_KEY is not set: the paid stages cannot start. "
            "What to do: put it in .env (or in the environment) and rerun, or use "
            "--ingest to declare that you accept a free run."
        )

    # Phase 2 reads tactiq and plaud: with enabled_sources listing neither, it does not run.
    # A source never downloaded (no folder under the data root) is not read either.
    if (
        "contacts_merged_del_run_precedente" in richieste
        and _togli_mai_scaricate(_solo_abilitate(dict(L1_SCRIPTS_DEPENDENT), set()))[0]
    ):
        cm = WATCHED_FILES.get("contacts_merged")
        if cm is None or not cm.exists():
            avvisi.append(
                "L1 phase 2 (tactiq/plaud) starts without contacts-merged.parquet: "
                "it is the L2 output of the PREVIOUS run (cross-run circularity, not a bug). "
                "On the very first run it uses the calendar+email fallback; from the second it will be full."
            )
        else:
            giorni = (time.time() - cm.stat().st_mtime) / 86400
            if giorni > 14:
                avvisi.append(
                    f"contacts-merged.parquet is {giorni:.0f} days old: L1 phase 2 "
                    "will resolve participants against an old address book."
                )

    if "parquet_relazioni_sano" in richieste:
        salute = salute_parquet_relazioni()
        if not salute["sano"]:
            blocchi["parquet_relazioni_sano"] = (
                f"relationship-facts.parquet TRUNCATED — {salute['perche']}"
            )
        elif salute["schema_version"] is None and salute["righe"]:
            avvisi.append(
                "relationship-facts.parquet without schema sidecar: version unknown, "
                "i.e. written before the writer declared it. "
                f"Symptom measured now: {salute['vuoti']:.2%} empty of {salute['righe']} rows "
                "(below threshold: proceeding)."
            )

    if "tar_dello_store" in richieste and not _store_da_proteggere():
        # A new install: no knowledge store yet, so there is nothing to copy before the
        # first Knowledge Extract builds it.
        log.info("  brain copy not needed: no knowledge store yet (the first run builds it)")
    elif "tar_dello_store" in richieste:
        quando, dove = _tar_dello_store()
        if quando is None:
            blocchi["tar_dello_store"] = (
                f"store safety net: {dove}. What to do: {CURA_COPIA}"
            )
        else:
            giorni = (time.time() - quando) / 86400
            if giorni > GIORNI_RETE:
                blocchi["tar_dello_store"] = (
                    f"the most recent store tar is {giorni:.0f} days old ({dove}), over {GIORNI_RETE}: "
                    f"before changing the brain a new copy is needed. What to do: {CURA_COPIA}"
                )
            elif (ultima := _ultima_scrittura_del_cervello()) is not None and ultima > quando:





                blocchi["tar_dello_store"] = (
                    f"the most recent copy of the brain ({dove}, {datetime.fromtimestamp(quando):%d/%m %H:%M}) is "
                    f"older than the last write of the brain ({datetime.fromtimestamp(ultima):%d/%m %H:%M}): "
                    f"without a copy from now the writes of this run cannot be told apart from those before. "
                    f"What to do: {CURA_COPIA}"
                )

    if "pressione_memoria" in richieste:
        try:
            from sbk_resources import SEG_YIELD, pressure

            p = pressure()
            if p.seg_ratio >= SEG_YIELD:
                avvisi.append(
                    f"the machine is already under pressure (segments {p.seg_ratio:.0%}): "
                    "the guardian will make the stages wait, the run will take longer. "
                    "uv run python tools/util/sb-pipeline-ctl.py status"
                )
        except Exception:  # noqa: BLE001
            avvisi.append("memory pressure not measurable (sbk_resources not importable)")

    return blocchi, avvisi


def coda_dei_falliti_leggibile() -> bool:
    ""




    try:
        from pipeline_dlq import get_all_failures

        get_all_failures(include_resolved=True)
        return True
    except Exception as e:  # noqa: BLE001
        log.error("  ⛔ Failure queue not readable: %s", e)
        return False












VARIABILE_CONSENSO = "SBK_ALLOW_SPEND"
# Older Italian name of the same variable, still read.
VARIABILE_CONSENSO_VECCHIA = "SBK_CONSENTI_SPESA"



VARIABILE_SPESA_STADI = "SBK_SPESA_STADI"



ARGOMENTI_ABBONAMENTO: dict[str, list[str]] = {
    "l3_extract": [OPZIONE_ABBONAMENTO, "--all-sources", "--incremental"],
    "l3_extract_rel": [OPZIONE_ABBONAMENTO, "--incremental"],
    "l3_deep_extract": [OPZIONE_ABBONAMENTO, "--incremental"],




    "l3_temi_riunioni": [OPZIONE_ABBONAMENTO, "--incremental", "--fino-in-fondo"],
}











def _conosce(pid: str, opzione: str) -> bool:
    ""







    script = SCRIPTS.get(pid)
    try:
        testo = script.read_text(encoding="utf-8") if script else ""
    except OSError:
        return False
    if f'"{opzione}"' in testo:
        return True
    return (
        "aggiungi_opzioni(" in testo
        and "xs_pavimento" in testo
        and opzione in _opzioni_del_pavimento()
    )


def _opzioni_del_pavimento() -> frozenset[str]:
    ""
    global _OPZIONI_DEL_PAVIMENTO
    if _OPZIONI_DEL_PAVIMENTO is None:
        try:
            import xs_pavimento

            prova = argparse.ArgumentParser(add_help=False)
            xs_pavimento.aggiungi_opzioni(prova)
            _OPZIONI_DEL_PAVIMENTO = frozenset(s for a in prova._actions for s in a.option_strings)

        except Exception as e:  # noqa: BLE001
            log.error("  ⛔ the date floor module (xs_pavimento) cannot be loaded: %s", e)
            return frozenset()
    return _OPZIONI_DEL_PAVIMENTO


_OPZIONI_DEL_PAVIMENTO: frozenset[str] | None = None


def _impostazioni():
    if str(_TOOLS_DIR) not in sys.path:
        sys.path.insert(0, str(_TOOLS_DIR))
    import impostazioni_pipeline

    return impostazioni_pipeline


def argomenti_pavimento(pid: str, oggi: datetime | None = None) -> list[str]:
    ""
    try:
        return _impostazioni().argomenti_pavimento(pid, oggi)

    except Exception as e:  # noqa: BLE001
        log.warning("  floor of %s not read (%s): the stage reads all texts", pid, e)
        return []


def argomenti_dello_stadio(pid: str, oggi: datetime | None = None) -> list[str]:
    ""
    return [*ARGOMENTI_ABBONAMENTO[pid], *argomenti_pavimento(pid, oggi)]


def frase_pavimento(pid: str, oggi: datetime | None = None) -> str:
    ""
    try:
        imp = _impostazioni()
        date = imp.pavimento(pid, oggi)
    except Exception:  # noqa: BLE001
        return "date floor not read: it reads all the texts"

    def detta(d: str | None) -> str:
        return "all texts" if d is None else f"dal {d[8:10]}/{d[5:7]}/{d[:4]}"

    conta: dict[str | None, int] = {}
    for d in date.values():
        conta[d] = conta.get(d, 0) + 1
    comune = max(conta, key=lambda d: conta[d]) if conta else None
    altre = [
        f"{imp._NOMI_FONTI.get(f, (f,))[0]} {detta(d)}" for f, d in date.items() if d != comune
    ]
    return ", ".join([detta(comune), *altre])


def _spesa_scelta(pid: str) -> bool:
    ""
    scelti = os.environ.get(VARIABILE_SPESA_STADI)
    if scelti is None:
        return True
    return pid in {s.strip() for s in scelti.split(",") if s.strip()}


def _consenso_dichiarato(consenti_flag: bool) -> bool:
    ""
    variabile = next(
        (v for v in (VARIABILE_CONSENSO, VARIABILE_CONSENSO_VECCHIA) if os.environ.get(v, "").strip()),
        VARIABILE_CONSENSO,
    )
    valore = os.environ.get(variabile, "").strip().lower()
    return consenti_flag or valore in ("1", "si", "sì", "yes", "true")


# The paid stages (tipo "pagato", the model API key of whoever installs) and their arguments.
ARGOMENTI_PAGATI: dict[str, list[str]] = {
    "l3_extract": ["--batch-api", "--all-sources", "--incremental"],
    "l3_extract_rel": ["--batch-api", "--incremental"],
    "l3_deep_extract": ["--batch-api", "--incremental"],
}


def stima_spesa(passi: list[str], *, timeout_s: int = 600) -> list[str]:
    """For each paid stage, the count of pending documents from its own --dry-run (no paid call)."""
    righe = []
    for pid in passi:
        argomenti = ARGOMENTI_PAGATI.get(pid)
        script = SCRIPTS.get(pid) if argomenti else None
        if script is None or not script.exists():
            righe.append(f"  {pid}: estimate not available (script missing)")
            continue
        try:
            r = subprocess.run(
                [sys.executable, str(script), "--dry-run", *argomenti],
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            testo = ((r.stdout or "") + "\n" + (r.stderr or "")).strip().splitlines()
            utili = [x for x in testo if re.search(r"\d", x)][-6:]
            if utili:
                righe.append(f"  {pid}:")
                righe.extend(f"     {x.strip()[:160]}" for x in utili)
            else:
                righe.append(f"  {pid}: the count produced no numbers (exit {r.returncode})")
        except subprocess.TimeoutExpired:
            righe.append(f"  {pid}: estimate NOT available (the count exceeded {timeout_s}s)")
        except Exception as e:  # noqa: BLE001
            righe.append(f"  {pid}: estimate NOT available ({type(e).__name__})")
    return righe


def consenso_spesa(passi: list[str], *, consenti_flag: bool, salta_stima: bool = False) -> bool:
    """Spending consent for the paid stages: --allow-spend or SBK_ALLOW_SPEND, or the question on a tty."""
    variabile = next(
        (v for v in (VARIABILE_CONSENSO, VARIABILE_CONSENSO_VECCHIA) if os.environ.get(v, "").strip()),
        VARIABILE_CONSENSO,
    )
    if consenti_flag or os.environ.get(variabile, "").strip().lower() in (
        "1",
        "si",
        "sì",
        "yes",
        "true",
    ):
        log.warning(
            "  Spending consent DECLARED (%s): the paid stages will start — %s",
            "--allow-spend" if consenti_flag else variabile,
            ", ".join(passi),
        )
        return True

    if not sys.stdin.isatty():
        return False

    log.info("\n=== PAID stages in this run ===")
    log.info("  %s", ", ".join(passi))
    if salta_stima:
        log.info("  (estimate of pending documents skipped on request)")
    else:
        log.info("  Counting pending documents (no paid call)...")
        for riga in stima_spesa(passi):
            log.info("%s", riga)
    log.info(
        "  The cost is not written here: it depends on the documents above and on current "
        "prices."
    )
    try:
        risposta = input("\nAuthorize spending for these stages? [yes/NO] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return risposta in ("s", "si", "sì", "y", "yes")


def conta_documenti(passi: list[str], *, timeout_s: int = 600) -> list[str]:
    ""





    righe = []
    for pid in passi:

        argomenti = argomenti_dello_stadio(pid) if pid in ARGOMENTI_ABBONAMENTO else None
        script = SCRIPTS.get(pid) if argomenti else None
        if script is None or not script.exists():
            righe.append(f"  {pid}: count not available (script missing)")
            continue
        try:
            r = subprocess.run(
                [sys.executable, str(script), "--dry-run", *argomenti],
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            testo = (r.stdout or "").strip().splitlines()
            utili = [x for x in testo if re.search(r"\d", x)][-6:]
            if utili:
                righe.append(f"  {pid}:")
                righe.extend(f"     {x.strip()[:160]}" for x in utili)
            else:
                righe.append(f"  {pid}: the count produced no numbers (exit {r.returncode})")
        except subprocess.TimeoutExpired:
            righe.append(f"  {pid}: count NOT available (it went over {timeout_s}s)")
        except Exception as e:  # noqa: BLE001
            righe.append(f"  {pid}: count NOT available ({type(e).__name__})")
    return righe





EXIT_LOCK_ATTIVO = 75
EXIT_INCOMPLETO = 2
EXIT_FALLITO = 1


def esito(
    *,
    piano: list[str],
    eseguiti: list[str],
    saltati: list,
    morti: list[str],
    avvisi: list[str],
    coda_leggibile: bool,
    modo: str,
    fonti_non_chiuse: list[str] | None = None,
) -> tuple[str, int]:
    ""






























    n_piano = len(perimetro(modo))
    fonti = sorted(set(fonti_non_chiuse or []))
    coda_fonti = f", sources not closed: {', '.join(fonti)}" if fonti else ""






    avvisi, qualita = _di_qualita(avvisi)
    coda_qualita = f" · quality to check: {len(qualita)}" if qualita else ""
    avvisi, note_stato = _note_di_stato(avvisi)
    coda_qualita += _coda_note(note_stato)



    salti = [s if isinstance(s, Salto) else Salto(str(s), "motivo_non_dichiarato") for s in saltati]


    # a stage that did not close and let the chain go on is declared: it is in "sources not closed"
    dichiarati = set(eseguiti) | {s.id for s in salti} | set(morti) | set(fonti)
    fantasmi = [x for x in piano if x not in dichiarati]
    gravi = [s for s in salti if not s.innocuo]
    innocui = [s for s in salti if s.innocuo]

    def _coda_innocui() -> str:
        if not innocui:
            return ""
        conta: dict[str, int] = {}
        for s in innocui:
            conta[s.motivo] = conta.get(s.motivo, 0) + 1
        parole = {**MOTIVI_EN, "ripreso": "resumed from the stopped run", "fuori_dal_regime": "out of the run"}
        return " (" + ", ".join(f"{n} {parole.get(m, m)}" for m, n in conta.items()) + ")"

    if not coda_leggibile:
        return (
            f"Pipeline OUTCOME NOT VERIFIABLE — failure queue unreadable "
            f"({len(eseguiti)}/{n_piano} stages run, the dead cannot be counted)",
            EXIT_FALLITO,
        )
    if morti:
        return (
            f"Pipeline FAILED — dead: {', '.join(sorted(morti))} "
            f"({len(eseguiti)}/{n_piano} run){coda_fonti}",
            EXIT_FALLITO,
        )
    if fantasmi:
        return (
            f"Pipeline INCOMPLETE — {len(eseguiti)}/{n_piano}, "
            f"stages vanished without being declared: {', '.join(fantasmi)}{coda_fonti}",
            EXIT_INCOMPLETO,
        )
    if gravi or avvisi or fonti:
        pezzi = [f"Pipeline INCOMPLETE — {len(eseguiti)}/{n_piano}{_coda_innocui()}{coda_qualita}"]
        if fonti:
            pezzi.append("sources not closed: " + ", ".join(fonti))
        if gravi:
            pezzi.append("skipped: " + ", ".join(str(s) for s in sorted(gravi, key=lambda x: x.id)))
        if avvisi:
            pezzi.append(f"warnings: {len(avvisi)}")
        return (", ".join(pezzi), EXIT_INCOMPLETO)
    return (f"Pipeline Complete — {len(eseguiti)}/{n_piano}{_coda_innocui()}{coda_qualita}", 0)


def _aspetta_pausa(prima_di: str) -> None:
    ""





    run_dir, run_id = os.environ.get("SBK_RUN_DIR"), os.environ.get("SBK_RUN_ID")
    if not run_dir or not run_id:
        return
    f = Path(run_dir) / f"{run_id}.pausa"
    if not f.exists():
        return
    t0 = time.time()
    log.warning("⏸ PAUSE before %s: resumes when the app removes it", prima_di)
    while f.exists():
        time.sleep(2)
    log.warning("▶ RESUME after %d s, before %s", int(time.time() - t0), prima_di)













def stadi_prima_della_spesa() -> list[Passo]:
    ""

    primo = next(i for i, p in enumerate(CATENA) if p.coi_modelli and not p.fuori_dal_regime)
    return [
        p
        for p in CATENA[:primo]
        if p.tipo != "fuori_ciclo"
        and not p.fuori_dal_regime
        and (p.tipo != "a_richiesta" or p.id in STADI_A_RICHIESTA_ACCESI)
    ]


def leggi_esito_l1() -> dict | None:
    ""
    try:
        d = json.loads(L1_ESITO_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def leggi_cancello() -> dict | None:
    ""
    try:
        d = json.loads(CANCELLO_SPESA_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _scrivi_stato(percorso: Path, stato: dict) -> None:
    ""

    try:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        safe_write_json(percorso, stato)
    except OSError as e:
        log.error("  ⛔ %s not written (%s): the next run will find it old", percorso.name, e)






SCHEMA_CANCELLO = 2


def stato_del_cancello(
    modo: str, problemi: list[str], escluse: dict[str, str] | None = None
) -> dict:
    ""
    return {
        "schema": SCHEMA_CANCELLO,
        "quando": datetime.now(UTC).isoformat(),
        "modo": modo,
        "aperto": not problemi,
        "problemi": list(problemi),
        "escluse": dict(escluse or {}),
    }


def problemi_cancello_salvato(stato: dict | None) -> list[str]:
    ""
    if not stato:
        return [
            "no run has yet closed the chain before the paid steps, so it cannot be verified"
        ]
    problemi = [str(p) for p in stato.get("problemi") or []]
    if stato.get("aperto") is True and not problemi:
        return []
    quando = str(stato.get("quando") or "?")[:16]
    return [f"the last run ({quando}) did not close everything: {p}" for p in problemi] or [
        f"the last run ({quando}) left the gate closed"
    ]


def cancello_spesa(
    *,
    modo: str,
    eseguiti: list[str],
    salti: list[Salto],
    morti: list[str],
    fonti_non_chiuse: list[str] | None = None,
    lettura_filtrata: list[str] | None = None,
    scarico_non_chiuso: list[str] | None = None,
    esito_l1: dict | None = None,
) -> list[str]:
    ""






    problemi = [f"download of {s} not closed" for s in scarico_non_chiuso or []]
    problemi += [f"read of {f} not closed" for f in fonti_non_chiuse or []]
    if lettura_filtrata:
        problemi.append(f"read of only {', '.join(lettura_filtrata)} (--only)")
    per_id = {s.id: s for s in salti}
    nel_perimetro = {p.id for p in perimetro(modo)}
    lettura_ripresa = False
    for p in stadi_prima_della_spesa():
        if p.id in (fonti_non_chiuse or []):
            continue
        if p.id not in nel_perimetro:
            problemi.append(f"{p.nome} outside {FLAG_MODO[modo]}")
        elif p.id in eseguiti:
            continue
        elif p.id in morti:
            problemi.append(f"{p.nome} did not close")
        elif (s := per_id.get(p.id)) is None:
            problemi.append(f"{p.nome} did not start")
        elif s.motivo == "ripreso":
            lettura_ripresa = lettura_ripresa or p.strato == "L1"
        elif s.motivo == "non_elencata":
            continue
        else:
            problemi.append(f"{p.nome} skipped ({s.motivo})")
    if lettura_ripresa:
        if not esito_l1:
            problemi.append("the read of the stopped run did not leave its outcome")
        else:
            problemi += [
                f"read of {f} not closed in the stopped run"
                for f in esito_l1.get("fonti_non_chiuse") or []
            ]
            if esito_l1.get("filtro"):
                problemi.append(
                    f"the read of the stopped run was of only {', '.join(esito_l1['filtro'])}"
                )
    return problemi










ESITO_RILETTURA_FILE = DATA_ROOT / "system" / __import__("esito_rilettura").NOME_FILE_SISTEMA

VARIABILE_ESITO_FILE = "SBK_ESITO_FILE"



OPZIONE_TEMPO_MASSIMO = "--tempo-massimo"



MARGINE_CHIUSURA_S = 2 * 3600
DETTAGLIO_SCADENZA = "run time over: what was read stays, the next run resumes"


def leggi_scadenza(testo: str | None) -> float | None:
    ""
    if not testo:
        return None
    try:
        return float(testo)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(testo).timestamp()
    except ValueError:
        return None




def chiusi_del_tentativo_prima(
    percorso: str | None, modo: str
) -> tuple[frozenset[str] | None, bool]:
    ""






    if not percorso:
        return None, False
    import esito_rilettura as ER

    esito = ER.leggi(Path(percorso))
    if esito is None:
        return None, False
    chiusi = esito.chiusi
    fasi_l1 = {p.id for p in perimetro(modo) if p.strato == "L1"}
    if not fasi_l1 <= chiusi:
        log.warning(
            "  ⚠️  --chiusi-da: the reading of the previous attempt had not closed all of it, everything is re-read and redone"
        )
        return None, False
    if ferme := letture_ferme_del_tentativo_prima(percorso):
        log.warning(
            "  ⚠️  --chiusi-da: the reading of %s had not closed, it stays for the next run: only what is missing is redone",
            ", ".join(ferme),
        )
    return chiusi, True


def letture_ferme_del_tentativo_prima(percorso: str | None) -> list[str]:
    ""

    if not percorso:
        return []
    import esito_rilettura as ER

    esito = ER.leggi(Path(percorso))
    if esito is None:
        return []
    return [
        f for f in esito.fonti_non_chiuse if not f.startswith("indice ") and f not in CATENA_PER_ID
    ]


def _soglia_ferma_tutto() -> bool:
    ""
    try:
        import impostazioni_pipeline as _imp

        return bool(_imp.leggi().get("linea", {}).get("ferma_tutto", False))

    except Exception:  # noqa: BLE001
        return False


def _accetta_tempo_massimo(script: Path) -> bool:
    ""
    try:
        return OPZIONE_TEMPO_MASSIMO in script.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def durate_misurate() -> dict[str, float]:
    ""



    import statistics

    return {k: float(statistics.median(v)) for k, v in _durate_lavorate().items() if v}


def durate_per_la_riserva() -> dict[str, float]:
    ""



    import tetti

    return {k: float(max(v[-tetti.ULTIME :])) for k, v in _durate_lavorate().items() if v}




RISERVA_SENZA_MISURA_S = STEP_TIMEOUT_DEFAULT_S




INTERRUTTORE_DELLO_STADIO: dict[str, tuple[str, str]] = {}


def spento_nelle_impostazioni(pid: str) -> bool:
    ""

    dove = INTERRUTTORE_DELLO_STADIO.get(pid)
    if not dove:
        return False
    try:
        return _impostazioni().leggi().get(dove[0], {}).get(dove[1]) is not True

    except Exception:  # noqa: BLE001
        return True


def riserva_per(pid: str, durate: dict[str, float]) -> float:
    ""


    if spento_nelle_impostazioni(pid):
        return 0.0
    proprio = tetto_per_run_s(pid)
    if proprio:
        return float(proprio)
    return float(durate.get(pid, RISERVA_SENZA_MISURA_S))


def tempo_per_lo_stadio(
    pid: str,
    piano: list[str],
    scadenza: float,
    adesso: float,
    durate: dict[str, float] | None = None,
) -> float:
    ""


    durate = durate_per_la_riserva() if durate is None else durate
    posto = {p.id: i for i, p in enumerate(CATENA)}
    dopo = [q for q in piano if posto.get(q, -1) > posto.get(pid, len(CATENA))]
    senza = [
        q
        for q in dopo
        if q not in durate and not tetto_per_run_s(q) and not spento_nelle_impostazioni(q)
    ]
    if senza:
        log.info(
            "  ⏱ without a measured duration, %d s each: %s",
            RISERVA_SENZA_MISURA_S,
            ", ".join(senza),
        )
    return scadenza - adesso - sum(riserva_per(q, durate) for q in dopo)








TEMPO_PER_RUN: dict[str, str] = {"l3_temi_riunioni": "tempo_dei_temi_s"}


def tetto_per_run_s(pid: str) -> int | None:
    ""

    nome = TEMPO_PER_RUN.get(pid)
    if not nome:
        return None
    try:
        return getattr(_impostazioni(), nome)()

    except Exception as e:  # noqa: BLE001
        log.warning("  time per run of %s not read (%s): the run time applies", pid, e)
        return None


def esito_degli_stadi(
    modo: str,
    *,
    eseguiti: list[str],
    morti: list[str],
    salti: list[Salto],
    fonti_ferme: list[str],
    per_colpa_di: dict[str, str],
    durate: dict[str, float],
) -> list:
    ""




    import esito_rilettura as ER

    per_id = {}
    for s in salti:
        per_id.setdefault(s.id, s)
    a_monte_di = {"l2_merge fallito": "l2_merge"}
    voci = []
    for p in perimetro(modo):
        fatti, consentiti = _ULTIMI_TENTATIVI.get(p.nome, (0, 0))
        base = {
            "tentativi": fatti,
            "tentativi_max": consentiti,
            "durata_s": round(durate.get(p.id, 0.0), 1),
            "critico": p.critico,
        }
        if p.id in morti:
            voci.append(ER.EsitoStadio(p.id, "morto", **base))
        elif p.id in eseguiti:
            voci.append(ER.EsitoStadio(p.id, "chiuso", **base))
        elif p.id in fonti_ferme:
            voci.append(ER.EsitoStadio(p.id, "saltato", motivo="fonte_non_chiusa", **base))
        elif (s := per_id.get(p.id)) is not None:
            if s.motivo in ER.MOTIVI_DEL_FERMO:
                colpa = per_colpa_di.get(p.id) or a_monte_di.get(s.dettaglio, "")
                if not colpa and s.dettaglio.startswith("rq-00 morto"):
                    colpa = "rq_00_weights"
                voci.append(
                    ER.EsitoStadio(p.id, "fermo", s.motivo, s.dettaglio, per_colpa_di=colpa, **base)
                )
            else:
                voci.append(ER.EsitoStadio(p.id, "saltato", s.motivo, s.dettaglio, **base))
        else:
            voci.append(
                ER.EsitoStadio(
                    p.id, "saltato", "motivo_non_dichiarato", "not passed anywhere", **base
                )
            )
    return voci


def _ora_del_percorso(relativo: str) -> tuple[str | None, str]:
    ""
    if "*" in relativo:
        trovati = list(DATA_ROOT.glob(relativo))[:500]
    else:
        trovati = [DATA_ROOT / relativo]
    tempi = []
    for f in trovati:
        try:
            tempi.append(f.stat().st_mtime)
        except OSError:
            continue
    if not tempi:
        return None, relativo
    return datetime.fromtimestamp(max(tempi)).astimezone().isoformat(timespec="seconds"), relativo


def livelli_della_rilettura(stadi: list, *, dal: float | None = None) -> list[dict]:
    ""






    import conto_lavoro
    import esito_rilettura as ER

    per_id = {s.id: s for s in stadi}
    ordine: list[str] = []
    for p in CATENA:
        if p.fase and p.fase != "scarico" and p.fase not in ordine:
            ordine.append(p.fase)
    out = []
    for fase in ordine:
        della = [per_id[p.id] for p in CATENA if p.fase == fase and p.id in per_id]
        voce: dict = {
            "fase": fase,
            "stadi": [s.id for s in della],
            "stato": "fuori",
            "file": None,
            "ora_file": None,
            "conteggio": None,
        }
        if della:
            stati = {s.stato for s in della}
            if stati & {"morto", "fermo"}:
                voce["stato"] = "fermo"
            elif any(s.stato == "saltato" and s.motivo in ER.MOTIVI_CHE_RIPARTONO for s in della):
                voce["stato"] = "continua"
            elif "chiuso" not in stati:
                voce["stato"] = "niente_di_nuovo"
            else:
                voce["stato"] = "fatto"
            chiusi = [s.id for s in della if s.stato == "chiuso"]
            if chiusi:
                scrive = CATENA_PER_ID[chiusi[-1]].scrive or ()
                art = next((ARTEFATTI[a] for a in scrive if a in ARTEFATTI), None)
                if art is not None and art.tipo in ("file", "cartella"):
                    voce["ora_file"], voce["file"] = _ora_del_percorso(art.percorso)
            somma = None
            for s in della:
                conto = conto_lavoro.leggi(_file_conto_lavoro(s.id), non_prima_di=dal)
                if conto and isinstance(conto.get("fatti"), int):
                    somma = (somma or 0) + conto["fatti"]
            voce["conteggio"] = somma
        out.append(voce)
    return out


def scrivi_esito_rilettura(
    result: dict,
    *,
    modo: str,
    codice: int,
    inizio: str,
    log_del_run: str = "",
    destinazioni: list[Path] | None = None,
) -> list[Path]:
    ""


    import esito_rilettura as ER

    stadi = result.get("esito_stadi") or []
    esito = ER.EsitoRilettura(
        schema=ER.SCHEMA,
        modo=modo,
        exit_code=codice,
        intestazione=str(result.get("intestazione") or ""),
        inizio=inizio,
        fine=datetime.now().astimezone().isoformat(timespec="seconds"),
        stadi=tuple(stadi),
        fonti_non_chiuse=tuple(result.get("fonti_non_chiuse") or ()),
        coda_leggibile=bool(result.get("coda_leggibile", True)),
        soglia_ferma_tutto=bool(result.get("soglia_ferma_tutto")),
        pid=os.getpid(),
        scadenza=result.get("scadenza"),
        livelli=tuple(result.get("livelli") or ()),
        aspetta_una_persona=tuple(result.get("aspetta_una_persona") or ()),
    )
    if destinazioni is None:
        destinazioni = []
        if log_del_run:
            destinazioni.append(ER.percorso_accanto(Path(log_del_run)))
        if dove := os.environ.get(VARIABILE_ESITO_FILE):
            destinazioni.append(Path(dove))
        destinazioni.append(ESITO_RILETTURA_FILE)
    scritti = []
    for dest in dict.fromkeys(destinazioni):
        try:
            ER.scrivi(dest, esito)
            scritti.append(dest)
        except OSError as e:
            log.error("  ⛔ outcome file %s not written (%s): the «Esito:» line counts", dest, e)
    return scritti








MOTIVO_PERDITA_RIMESSA = "perdita_rimessa"


AVVISO_DA_RIMETTERE = "perdite da rimettere a mano"

NOTA_NON_DICHIARATE = "undeclared writes"
NOTE_FONTI[NOTA_NON_DICHIARATE] = "undeclared writes"


AVVISO_GUARDIA_SPENTA = "guardia spenta"


AVVISO_PERDITA_RIPETUTA = "loss that repeats"

FILE_PERDITE_DI_FILA = Path("system") / "perdite-di-fila.json"




AVVISO_MESSE_DA_PARTE = "versioni messe da parte"




RETE_DI_EVENTS = ("rq/events.db", "rq/.backfill-watermarks.json")


def perdite_di_fila(pid: str, file: list[str]) -> dict[str, int]:
    ""




    p = DATA_ROOT / FILE_PERDITE_DI_FILA
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            d = {}
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError) as e:
        log.warning("  ⚠️  count of the losses in a row not read (%s): it starts again from zero", e)
        d = {}
    prima = d.get(pid) if isinstance(d.get(pid), dict) else {}
    ora = datetime.now().astimezone().isoformat(timespec="seconds")
    nuovo: dict[str, dict] = {}
    for f in dict.fromkeys(file):
        v = prima.get(f) if isinstance(prima.get(f), dict) else {}
        giri = v.get("giri") if isinstance(v.get("giri"), int) else 0
        nuovo[f] = {"giri": giri + 1, "dal": v.get("dal") or ora, "ultimo": ora}
    if nuovo == prima or (not nuovo and pid not in d):
        return {f: v["giri"] for f, v in nuovo.items()}
    if nuovo:
        d[pid] = nuovo
    else:
        d.pop(pid, None)
    try:
        safe_write_json(p, d, indent=2)
    except OSError as e:
        log.warning("  ⚠️  count of the losses in a row not written (%s)", e)
    return {f: v["giri"] for f, v in nuovo.items()}





COPIE_DOPPIE_IN = "copie doppie in "


def frase_perdita_ripetuta(nome: str, file: str, giri: int) -> str:
    ""
    if file.startswith(COPIE_DOPPIE_IN):
        return f"{nome} toglie {file} a ogni giro: serve una correzione ({giri} giri di fila)"
    return f"{nome} perde {file} a ogni giro: serve una correzione ({giri} giri di fila)"


def voci_della_guardia() -> list:
    ""

    import guardia_scritture as GS

    return [
        GS.Voce(
            a.id,
            (a.percorso, *a.altri),
            a.modo,
            a.deposito,
            di_altri=bool(a.l0_di or a.fuori_catena),
            chiavi=a.chiave,
            voci_dentro=a.voci_dentro,
            delle_persone=bool(a.delle_persone),
            nome_e_identita=a.nome_e_identita,
        )
        for a in ARTEFATTI.values()
        if a.tipo != "esterno" and a.percorso != "*"
    ]


def cartella_della_guardia() -> Path:
    ""


    esito = os.environ.get("SBK_ESITO_FILE")
    if esito:
        return Path(esito).parent.parent / "guardia"
    return DATA_ROOT / "system" / "guardia-stadi" / datetime.now().strftime("%Y%m%d-%H%M%S")


def run_pipeline(
    mode: str = "auto",
    dry_run: bool = False,
    l1_gia_girato: bool = False,
    *,
    consenso_paid: bool = False,
    t_inizio_iso: str | None = None,
    stadi_gia_eseguiti: list[str] | None = None,
    avvisi_iniziali: list[str] | None = None,
    riprendi_da: str | None = None,
    solo_stadio: str | None = None,
    fonti_non_chiuse: list[str] | None = None,
    lettura_filtrata: list[str] | None = None,
    scarico_non_chiuso: list[str] | None = None,
    fasi_fuori_elenco: list[str] | None = None,
    niente_scaricato: bool = False,
    chiusi_da: frozenset[str] | None = None,
    scadenza: float | None = None,
) -> dict:
    ""




























    t_start = time.time()




    t_inizio_iso = t_inizio_iso or datetime.now(UTC).isoformat()

    modo = normalizza_modo(mode)

    global _MODO_DEL_RUN  # noqa: PLW0603
    _MODO_DEL_RUN = modo
    if modo is None:
        log.error("Unknown mode: %r (expected: %s)", mode, ", ".join(MODI))
        return {
            "stages_run": [],
            "stages_skipped": [],
            "errors": [f"unknown mode: {mode}"],
            "elapsed": 0,
            "exit_code": EXIT_FALLITO,
            "intestazione": f"Pipeline FAILED — unknown mode: {mode}",
        }

    stages_run: list[str] = list(stadi_gia_eseguiti or [])
    errors: list[str] = []
    avvisi: list[str] = list(avvisi_iniziali or [])
    salti: list[Salto] = []

    fonti_ferme: list[str] = list(fonti_non_chiuse or [])
    for trovati in _CONTROLLI_DEL_RUN.values():
        trovati.clear()


    log.info("\n=== Perimeter of %s ===", FLAG_MODO.get(modo, modo))
    for riga in righe_perimetro(modo):
        log.info("  %s", riga)

    if modo in ("propaga", "ricostruisci") and not l1_gia_girato:
        _avviso_l1_non_aggiornato(modo)




    blocchi_pre, avvisi_pre = precondizioni(modo)


    avvisi.extend(f"{AVVISO_PRIMA}: {a}" for a in avvisi_pre)
    for riga in avvisi_pre:
        log.warning("  ⚠️  %s", riga)


    def _bloccato(passo: Passo) -> str:
        ""
        for c in passo.precondizioni:
            if c in blocchi_pre:
                return f"{PRECONDIZIONI_EN.get(c, c)}: {blocchi_pre[c]}"
        return ""


    if modo == "propaga":
        changes = detect_changes()
        log.info("\n=== Change Detection ===")
        for name, changed in changes.items():
            log.info("  %s: %s", name, "CHANGED" if changed else "unchanged")




        rifare = stadi_da_rifare(changes)
        run_merge = bool(rifare.get("l2_merge"))
        run_graph = run_merge or bool(rifare.get("l3_graph"))




        run_kb = run_merge or bool(rifare.get("l2_knowledge_extract"))
        run_index = run_merge or bool(rifare.get("l3_index"))
        run_fact_index = run_graph or bool(rifare.get("l3_fact_index"))
        merge_incremental = not changes.get("entity_map", False)




        index_incremental = True
        graph_incremental = True
        decay_incremental = True
        tutto_invariato = not any(changes.values())
    else:


        run_merge = run_graph = run_index = run_fact_index = run_kb = True
        merge_incremental = False
        index_incremental = True
        graph_incremental = False
        decay_incremental = False
        tutto_invariato = False




    decisione: dict[str, bool] = {}
    motivo_salto: dict[str, tuple[str, str]] = {}

    def _decidi(passo: Passo, gira: bool, motivo: str = "invariato", dettaglio: str = "") -> None:
        blocco = _bloccato(passo)




        if gira and blocco and passo.coi_modelli:
            gira, motivo, dettaglio = False, "precondizione", blocco
            if blocco.startswith("abbonamento:"):


                motivo = "senza_abbonamento"
        decisione[passo.id] = gira
        if not gira:
            motivo_salto[passo.id] = (motivo, dettaglio)


    audio_nuovo: dict[str, str] | None = None

    ids_perimetro = [p.id for p in perimetro(modo)]
    ripresi = (
        set(ids_perimetro[: ids_perimetro.index(riprendi_da)])
        if riprendi_da in ids_perimetro
        else set()
    )
    for passo in perimetro(modo):
        if passo.fuori_dal_regime:


            _decidi(passo, False, "fuori_dal_regime", passo.fuori_dal_regime)
            continue
        if passo.id in ripresi:
            _decidi(
                passo, False, "ripreso", f"closed in the stopped run, resuming from {riprendi_da}"
            )
            continue
        if chiusi_da and passo.id in chiusi_da:

            _decidi(passo, False, "ripreso", "closed in the previous attempt")
            continue
        if solo_stadio:


            if passo.id != solo_stadio:
                _decidi(passo, False, "fuori_dal_singolo", f"single-stage run {solo_stadio}")
            elif passo.tipo == "pagato":
                _decidi(
                    passo,
                    consenso_paid or dry_run,
                    "non_autorizzato",
                    "spending not authorized: --allow-spend",
                )
            else:
                _decidi(passo, True)
            continue
        if niente_scaricato and passo.strato != "L1":
            # A first install with nothing downloaded or imported yet: nothing to merge or build.
            _decidi(passo, False, "niente_da_leggere", "nothing downloaded or imported yet")
            continue
        if passo.strato == "L1":






            gia = set(stadi_gia_eseguiti or [])
            if passo.id not in gia and passo.id in (fasi_fuori_elenco or ()):
                _decidi(
                    passo,
                    False,
                    "non_elencata",
                    "none of its sources is in enabled_sources (sbk.config.json)",
                )
            else:
                _decidi(
                    passo,
                    passo.id in gia,
                    "a_monte",
                    "this L1 phase was not run in this run",
                )
        elif passo.tipo == "pagato":
            if consenso_paid and not _spesa_scelta(passo.id):
                _decidi(passo, False, "non_scelto", "paid step not chosen for this run")
            else:
                _decidi(
                    passo,
                    consenso_paid or dry_run,
                    "non_autorizzato",
                    "spending not authorized: --allow-spend, or answer «yes» to the question",
                )
        elif passo.coi_modelli:





            if not _spesa_scelta(passo.id):
                _decidi(passo, False, "non_scelto", "model stage not chosen for this run")
            else:
                _decidi(passo, True)
        elif (
            passo.id == "l1_inventario"
            and ENABLED_SOURCES
            and not any(source_enabled(s) for s in ("github", "gsc", "analytics"))
        ):
            # The inventory reads only github, gsc and analytics: none of them is listed.
            _decidi(
                passo,
                False,
                "non_elencata",
                "none of github, gsc, analytics is in enabled_sources (sbk.config.json)",
            )
        elif passo.id in ("l2_merge", "l2_entity_map_cleanup"):
            _decidi(passo, run_merge, "invariato", "no L1 input changed")
        elif passo.id == "l2_knowledge_extract":
            _decidi(passo, run_kb, "invariato", "contacts-merged already seen by the KB")
        elif passo.id == "l2_ricorrenze":
            _decidi(passo, run_kb, "invariato", "KB not changed in this run")
        elif passo.id == "l3_graph":
            _decidi(passo, run_graph, "invariato", "no input changed")
        elif passo.id == "l3_index":
            _decidi(passo, run_index, "invariato", "no input changed")
        elif passo.id == "l3_fact_index":
            _decidi(passo, run_fact_index, "invariato", "no input changed")
        elif passo.id == "l3_shadow":
            _decidi(passo, run_graph, "invariato", "no input changed")
        elif passo.strato == "RQ":
            _decidi(passo, run_kb or modo != "propaga", "invariato", "no merge in this run")
        elif passo.id in STADI_AUDIO and modo == "propaga":

            if audio_nuovo is None:
                audio_nuovo = novita_audio()
            _decidi(
                passo, passo.id in audio_nuovo, "invariato", "nothing new for the Audio area"
            )
        else:
            _decidi(passo, True)

    if tutto_invariato and not solo_stadio:


        for passo in perimetro(modo):
            if passo.id in STADI_AUDIO and decisione.get(passo.id):
                continue
            decisione[passo.id] = False
            motivo_salto.setdefault(passo.id, ("invariato", "no data changed"))
        log.info("\nAll data unchanged — nothing to propagate")
        if any(decisione.get(s) for s in STADI_AUDIO):
            log.info("  (the Audio area has something new: its stages run anyway)")

    piano = [pid for pid, gira in decisione.items() if gira]
    salti = [Salto(pid, *motivo_salto[pid]) for pid, gira in decisione.items() if not gira]





    if "tar_dello_store" in blocchi_pre and any(
        "tar_dello_store" in CATENA_PER_ID[pid].precondizioni for pid in piano
    ):
        if dry_run:
            nota = f"{AVVISO_PRIMA}: the brain copy is old or missing, the real run makes it before starting"
            avvisi.append(nota)
            log.warning("  ⚠️  %s", nota)
            del blocchi_pre["tar_dello_store"]
        elif _fai_la_copia_del_cervello():
            del blocchi_pre["tar_dello_store"]
    for nome, messaggio in blocchi_pre.items():
        log.error("  ⛔ precondition «%s» FALSE — %s", PRECONDIZIONI_EN.get(nome, nome), messaggio)


    log.info("\n=== Pipeline Plan (%s) ===", FLAG_MODO.get(modo, modo))
    for passo in perimetro(modo):
        marca = " [PAID]" if passo.tipo == "pagato" else (f" {MARCA_MODELLI}" if passo.coi_modelli else "")
        if passo.tipo == "pagato" and dry_run and not consenso_paid:
            marca += " — spending consent will be ASKED before starting"
        if decisione.get(passo.id) and (blocco := _bloccato(passo)):
            log.info("  ⛔ %s%s — STOPS THE LINE (precondition): %s", passo.nome, marca, blocco)
        elif decisione.get(passo.id):
            log.info("  ✓ %s%s", passo.nome, marca)

            if passo.coi_modelli and passo.id in ARGOMENTI_ABBONAMENTO:

                log.info("      texts read: %s", frase_pavimento(passo.id))
        else:
            m, d = motivo_salto.get(passo.id, ("motivo_non_dichiarato", ""))
            log.info(
                "  – %s%s — SKIPPED (%s)%s", passo.nome, marca, MOTIVI_EN.get(m, m), f": {d}" if d else ""
            )
    log.info(
        "  Total: %d stages to run of %d in the perimeter.", len(piano), len(perimetro(modo))
    )
    if any(p.tipo == "pagato" for p in perimetro(modo)):
        log.info(
            "  The paid steps start only if everything before them has closed, download and read of "
            "every source included, nothing skipped (project decision)."
        )
    if any(p.tipo == TIPO_MODELLI and not p.fuori_dal_regime for p in perimetro(modo)):
        log.info(_COME_GIRANO, OPZIONE_ABBONAMENTO)
        if "abbonamento" not in blocchi_pre:
            log.info(
                "  There is now a subscription to lend (checked again before every model stage)."
            )

    if dry_run:


        log.info("\n=== DRY RUN — no script run ===")
        return {
            "stages_run": [],
            "stages_planned": piano,
            "stages_skipped": [str(s) for s in salti],
            "salti": [str(s) for s in salti],
            "errors": [],
            "avvisi": avvisi,
            "elapsed": time.time() - t_start,
            "dry_run": True,
            "l1_aggiornato": l1_gia_girato,
            "modo": modo,
            "exit_code": 0,
            "intestazione": f"DRY RUN {FLAG_MODO[modo]} — {len(piano)}/{len(perimetro(modo))} stages",
        }

    ids_prima_della_spesa = {p.id for p in stadi_prima_della_spesa()}



    fermi: dict[str, str] = {}
    per_colpa_di: dict[str, str] = {}
    ferma_tutto = _soglia_ferma_tutto()
    durate: dict[str, float] = {}

    guardia = None

    guardia_spenta: list[str] = []
    try:
        import guardia_scritture as _GS

        guardia = _GS.Guardia(DATA_ROOT, voci_della_guardia(), cartella_della_guardia())
        _usa_cartella_guardia(guardia.cartella_copie)

    except Exception as e:  # noqa: BLE001
        log.warning("  ⚠️  write guard not started: %s", e)
        guardia_spenta.append(f"not started ({type(e).__name__}: {e})")
    scritture_non_dichiarate: list[str] = []

    rimandati: dict[str, list[str]] = {}

    aspettano: dict[str, list[str]] = {}

    def _chiudi() -> dict:
        ""
        _save_checkpoint(stages_run)

        if rimandati:
            avvisi.append(nota_unita(NOTA_RIMANDATI, rimandati))
        if aspettano:
            avvisi.append(nota_unita(NOTA_PERSONA, aspettano))


        if senza := _CONTROLLI_DEL_RUN["senza_file"]:
            avvisi.append("steps closed without writing their file: " + ", ".join(senza))
        if scritture_non_dichiarate:
            avvisi.append(
                f"{NOTA_NON_DICHIARATE}: " + ", ".join(dict.fromkeys(scritture_non_dichiarate))
            )
        if guardia_spenta:
            avvisi.append(f"{AVVISO_GUARDIA_SPENTA}: " + ", ".join(dict.fromkeys(guardia_spenta)))
        for chiave, nota in (("veloci", NOTA_VELOCI), ("con_errori", NOTA_ERRORI)):
            if trovati := _CONTROLLI_DEL_RUN[chiave]:
                nomi = ", ".join(t.split("|", 1)[0] for t in trovati)
                avvisi.append(
                    f"{nota}: {nomi} — " + "; ".join(t.replace("|", " ") for t in trovati)
                )
        if solo_stadio in ids_prima_della_spesa and (
            solo_stadio in errors or solo_stadio in fonti_ferme
        ):


            _scrivi_stato(
                CANCELLO_SPESA_FILE,
                stato_del_cancello(
                    modo, [f"{CATENA_PER_ID[solo_stadio].nome} rerun alone did not close"]
                ),
            )
        return {
            **_riepilogo(
                stages_run,
                errors,
                avvisi,
                t_inizio_iso,
                time.time() - t_start,
                modo=modo,
                salti=salti,
                piano=piano,
                fonti_non_chiuse=fonti_ferme,
            ),
            "stages_skipped": [str(s) for s in salti],
            "l1_aggiornato": l1_gia_girato,

            "esito_stadi": esito_degli_stadi(
                modo,
                eseguiti=stages_run,
                morti=errors,
                salti=salti,
                fonti_ferme=fonti_ferme,
                per_colpa_di=per_colpa_di,
                durate=durate,
            ),
            "soglia_ferma_tutto": ferma_tutto,
            "scadenza": datetime.fromtimestamp(scadenza).astimezone().isoformat(timespec="seconds")
            if scadenza is not None
            else None,


            "aspetta_una_persona": [
                {"stadio": stadi[0], "testo": t} for t, stadi in righe_unite(aspettano).items()
            ],
        }

    if not piano:
        return _chiudi()



    tocca_il_prima = not solo_stadio and bool(ids_prima_della_spesa & set(piano))
    if tocca_il_prima:
        _scrivi_stato(
            CANCELLO_SPESA_FILE,
            stato_del_cancello(
                modo, ["the run started at this time did not reach the paid steps"]
            ),
        )





    fermata: dict[str, str] = {}

    crediti_usati: dict[str, str] = {}

    def _ferma_a_valle(pid: str, chi: str) -> None:
        ""

        posto = [p.id for p in CATENA]
        if ferma_tutto or CATENA_PER_ID[pid].critico:
            valle = posto[posto.index(pid) + 1 :]
        else:
            valle = dipendenti(pid)
        for q in valle:
            if q not in fermi:
                fermi[q] = chi
                per_colpa_di[q] = pid

    def _guardia_prima(passo):
        ""
        if guardia is None:
            return None
        try:
            return guardia.prima(passo.id, passo.scrive or ())

        except Exception as e:  # noqa: BLE001
            log.warning("  ⚠️  write guard not taken before %s: %s", passo.nome, e)
            guardia_spenta.append(f"{passo.nome} ({type(e).__name__}: {e})")
            return None

    def _guardia_segni(passo, foto, con_rete=()) -> list[str]:
        ""

        if guardia is None or foto is None:
            return []
        try:
            import guardia_scritture as _GS

            tenute = _GS.Esito()
            segni = guardia.rimetti_segni(foto, passo.scrive or (), tenute, con_rete=con_rete)
            if tenute.depositi:

                log.info(
                    "  🗄 set aside in the guard's store (%s): %s",
                    guardia.cartella_copie,
                    ", ".join(tenute.depositi),
                )
            return segni
        except Exception as e:  # noqa: BLE001
            log.warning("  ⚠️  marks of %s not put back: %s", passo.nome, e)
            guardia_spenta.append(f"{passo.nome} ({type(e).__name__}: {e})")
            return []

    def _guardia_dopo(passo, foto, con_rete=()) -> tuple[str, list[str], list[str]]:
        ""




        if guardia is None or foto is None:
            return "", [], []
        try:
            g = guardia.dopo(foto, passo.scrive or (), passo.nome, con_rete=con_rete)
        except Exception as e:  # noqa: BLE001
            log.warning("  ⚠️  write guard not checked after %s: %s", passo.nome, e)
            guardia_spenta.append(f"{passo.nome} ({type(e).__name__}: {e})")
            return "", [], []
        log.info(
            "  🛡 write guard of %s: %.2f s before, %.2f s after",
            passo.nome,
            foto.secondi,
            g.secondi,
        )
        for r in g.non_dichiarate:
            log.warning("  ⚠️  undeclared write: %s", r)
        scritture_non_dichiarate.extend(g.non_dichiarate)
        for r in g.da_rimettere_a_mano:
            log.error("  ⛔ %s", r)
            avvisi.append(f"{AVVISO_DA_RIMETTERE}: {r}")
        for r in g.messe_da_parte:

            log.warning("  ⚠️  %s: %s", AVVISO_MESSE_DA_PARTE, r)
            avvisi.append(f"{AVVISO_MESSE_DA_PARTE}: {r}")
        for r in g.alla_sua_rete:
            log.info("  🛡 %s", r)
        for r in g.doppioni_tolti:

            log.info("  🛡 %s", r)
        if g.depositi:
            log.info(
                "  🗄 set aside in the guard's store (%s): %s",
                guardia.cartella_copie,
                ", ".join(g.depositi),
            )
        if g.segni_rimessi:
            log.warning(
                "  ↩ the stage's markers were put back too, so the next run redoes it: %s",
                ", ".join(g.segni_rimessi),
            )


        return (
            "; ".join(g.rimesse),
            list(g.file_rimessi),
            [*g.cartelle_perse, *(f"{COPIE_DOPPIE_IN}{c}" for c in g.cartelle_con_doppioni)],
        )

    def _file_dichiarato(passo, nome_file: str) -> str:
        ""
        for aid in passo.scrive or ():
            a = ARTEFATTI.get(aid)
            if a is None:
                continue
            for rel in (a.percorso, *a.altri):
                if Path(rel).name == nome_file:
                    return rel
        return nome_file

    def _esegui(
        pid: str,
        args: list[str] | None = None,
        *,
        critico: bool = False,
        ferma_la_linea: bool = True,
        controllo_dopo=None,
        rete: tuple[str, ...] = (),
    ) -> bool:
        ""








        passo = CATENA_PER_ID[pid]
        if pid in fermi:
            fermata["chi"] = fermi[pid]
            salti.append(Salto(pid, "fermata_di_linea", fermata["chi"]))
            log.warning("  ⛔ %s does NOT start: line stopped (%s)", passo.nome, fermata["chi"])
            return False
        if blocco := _bloccato(passo):


            salti.append(Salto(pid, "precondizione", blocco))
            _ferma_a_valle(pid, f"{passo.nome}: precondition false")
            log.error(
                "⛔ LINE STOP: %s does not start, precondition false — %s", passo.nome, blocco
            )
            return False
        script = SCRIPTS.get(pid)
        if script is None or not script.exists():
            salti.append(Salto(pid, "precondizione", f"script missing: {script}"))
            log.warning("  ⚠️  %s SKIPPED: script missing (%s)", passo.nome, script)
            return False
        _aspetta_pausa(passo.nome)
        if passo.coi_modelli and crediti_usati:


            salti.append(Salto(pid, "precondizione", DETTAGLIO_DOPO_I_CREDITI))
            log.warning(
                "  ⚠️  %s does NOT start: %s (%s)",
                passo.nome,
                DETTAGLIO_DOPO_I_CREDITI,
                crediti_usati["chi"],
            )
            return False
        if passo.tipo == TIPO_MODELLI and not _abbonamento_disponibile(pid):



            salti.append(Salto(pid, "senza_abbonamento", DETTAGLIO_SENZA_ABBONAMENTO))
            log.warning("  ⚠️  %s does NOT start: %s", passo.nome, DETTAGLIO_SENZA_ABBONAMENTO)
            return False
        tetto_stadio: int | None = None

        proprio = tetto_per_run_s(pid) if passo.coi_modelli else None
        if passo.coi_modelli and (scadenza is not None or proprio):


            resta = (
                tempo_per_lo_stadio(pid, piano, scadenza, time.time())
                if scadenza is not None
                else None
            )
            if resta is not None and resta <= 0:
                salti.append(Salto(pid, "riprende", DETTAGLIO_SCADENZA))
                log.warning("  ⚠️  %s does NOT start: %s", passo.nome, DETTAGLIO_SCADENZA)
                return False

            dato = int(min(x for x in (resta, proprio) if x is not None))
            if proprio and dato == int(proprio):
                log.info("  ⏱ %s: its time per run, %d s (settings)", passo.nome, dato)
            if _accetta_tempo_massimo(script):
                args = [*(args or []), OPZIONE_TEMPO_MASSIMO, str(dato)]



                tetto_catena = tetto_di(passo).secondi
                tetto_stadio = max(tetto_catena, dato + MARGINE_CHIUSURA_S)
                log.info(
                    "  ⏱ %s: time given to the stage %d s, chain cap %d s (before %d s)",
                    passo.nome,
                    dato,
                    tetto_stadio,
                    tetto_catena,
                )
            log.info("  ⏱ %s: %d s at most, then resumes at the next round", passo.nome, dato)
        foto = _guardia_prima(passo)
        t0 = time.time()
        ok = (
            run_script(passo.nome, script, args, timeout_s=tetto_stadio)
            if tetto_stadio is not None
            else run_script(passo.nome, script, args)
        )
        durate[pid] = time.time() - t0

        rimessa, file_rimessi, cartelle_perse = _guardia_dopo(
            passo, foto, rete if controllo_dopo else ()
        )
        classe = _ULTIMA_CLASSE.get(passo.nome, "")
        uscita = 0
        if not ok and classe == "porta_chiusa":



            porta = _ULTIMA_PORTA.get(passo.nome) or {}
            rel = _file_dichiarato(passo, porta.get("file") or "")
            uscita = porta.get("exit", 1)
            perse = (
                f"{porta['perse']} rows of {porta['tot']}"
                if porta.get("perse") is not None
                else "righe"
            )
            frase = (
                f"{passo.nome} wanted to leave {rel or 'its file'} with {perse} fewer: GATE CLOSED, "
                "the file stayed as it was"
            )
            segni = _guardia_segni(passo, foto, rete if controllo_dopo else ())
            if segni:
                log.warning(
                    "  ↩ the stage's markers were put back too, so the next run redoes it: %s",
                    ", ".join(segni),
                )
            rimessa = "; ".join(x for x in (frase, rimessa) if x)
            file_rimessi = [rel or passo.id, *file_rimessi]
            ok = True
        if controllo_dopo is not None:



            esito_proprio = controllo_dopo()
            if esito_proprio and esito_proprio[0] == "rimessa":
                rimessa = "; ".join(x for x in (rimessa, esito_proprio[1]) if x)
                file_rimessi.append(esito_proprio[2])
            elif esito_proprio and esito_proprio[0] == "persa" and ok:
                errors.append(pid)
                _ferma_a_valle(pid, f"{passo.nome}: {esito_proprio[1]}")
                log.error(
                    "⛔ LINE STOP: %s closed but %s: the stages that read its output do not start",
                    passo.nome,
                    esito_proprio[1],
                )
                return False
        if ok and rimessa:


            dettaglio = f"{rimessa}. Redone at the next run"


            giri = perdite_di_fila(pid, [*file_rimessi, *cartelle_perse])
            ripetute = [frase_perdita_ripetuta(passo.nome, f, n) for f, n in giri.items() if n >= 2]
            if ripetute:
                testa = "; ".join(ripetute)
                avvisi.append(f"{AVVISO_PERDITA_RIPETUTA}: {testa}")
                dettaglio = f"{testa}. {dettaglio}"
            salti.append(Salto(pid, MOTIVO_PERDITA_RIMESSA, dettaglio))


            log.error(
                "  RIPRENDE AL GIRO DOPO (exit %s) dopo %.1f s: %s", uscita, durate[pid], dettaglio
            )
            return True
        if ok:
            stages_run.append(pid)
            if rimandi := _RIMANDI.get(passo.nome):

                rimandati[pid] = list(rimandi)
                for r in rimandi:
                    log.warning("  ⏭ %s, postponed to the next run: %s", passo.nome, r)
            if persone := _PERSONE.get(passo.nome):

                aspettano[pid] = list(persone)
                for r in persone:
                    log.warning("  ✋ %s, waiting for a person: %s", passo.nome, r)




            giri = perdite_di_fila(pid, cartelle_perse)
            ripetute = [frase_perdita_ripetuta(passo.nome, f, n) for f, n in giri.items() if n >= 2]
            if ripetute:
                testa = "; ".join(ripetute)
                avvisi.append(f"{AVVISO_PERDITA_RIPETUTA}: {testa}")
                log.warning("  ⚠️  %s: %s", AVVISO_PERDITA_RIPETUTA, testa)
        elif passo.coi_modelli and classe in (
            "abbonamento",
            "abbonamento_non_parte",
            "abbonamento_tempo",
            "abbonamento_guasti",
            "aspetta_indice",
        ):




            motivo, dettaglio = {
                "abbonamento": ("senza_abbonamento", DETTAGLIO_SENZA_ABBONAMENTO),
                "abbonamento_tempo": ("riprende", DETTAGLIO_TEMPO_ABBONAMENTO),
                "abbonamento_guasti": ("riprende", DETTAGLIO_GUASTI_ABBONAMENTO),
                "aspetta_indice": ("riprende", DETTAGLIO_ASPETTA_INDICE_AUDIO),
            }.get(classe, ("precondizione", DETTAGLIO_ESECUTORE_NON_PARTE))
            salti.append(Salto(pid, motivo, dettaglio))
            log.warning("  ⚠️  %s fermo: %s. La catena va avanti.", passo.nome, dettaglio)
            if classe == "abbonamento_non_parte" and passo.nome in _FERMI_PER_CREDITI:
                crediti_usati["chi"] = passo.nome
                log.error(
                    "  ⛔ %s used the usage credits: no other model stage starts in this run",
                    passo.nome,
                )
        elif not ferma_la_linea and passo.coi_modelli:



            fonti_ferme.append(pid)
            log.error(
                "⛔ %s did not close after the attempts: it stops, the chain goes on and the next run resumes it.",
                passo.nome,
            )
        elif not ferma_la_linea:
            fonti_ferme.append(pid)
            log.error(
                "⛔ %s did not close after the attempts: it stops, the chain goes on "
                "(the paid steps do not).",
                passo.nome,
            )
        else:
            errors.append(pid)
            _ferma_a_valle(pid, f"{passo.nome} did not close")
            log.error(
                "⛔ LINE STOP: %s did not close after the attempts — the stages "
                "that read its output do not start, the others go on (it resumes from the journal).",
                passo.nome,
            )
        return ok

    def _salta_a_valle(motivo: str, dettaglio: str) -> None:
        ""


        # fonti_ferme: stages that ran, did not close and let the chain go on (already reported)
        fatti = set(stages_run) | set(errors) | set(fonti_ferme) | {s.id for s in salti}
        for pid in piano:
            if pid not in fatti:
                salti.append(Salto(pid, motivo, dettaglio))





    if decisione.get("l1_inventario"):
        titolo_inventario = "\n=== Inventory (domains, repos) ==="
        log.info(titolo_inventario)
        _esegui("l1_inventario", ferma_la_linea=False)






    if decisione.get("audio_prepara"):
        log.info("\n=== Audio area: Plaud run until ready ===")
        _esegui("audio_prepara", ["--dalla-catena", "--fino", "pronto"], ferma_la_linea=False)
    if decisione.get("audio_indice"):
        log.info("\n=== Audio area: index (choices for the model stages) ===")
        _esegui(
            "audio_indice",
            ["--dalla-catena", "--senza-cerca", "--senza-memo"],
            ferma_la_linea=False,
        )


    if decisione.get("l2_incroci_calendario"):
        _esegui("l2_incroci_calendario", ferma_la_linea=False)


    if decisione.get("l2_merge"):
        if not _esegui("l2_merge", ["--incremental"] if merge_incremental else [], critico=True):
            _salta_a_valle("a_monte", "l2_merge failed")
            return _chiudi()
        if not _rubrica_con_persone():
            # The merge closed with nothing to merge, or with an empty book (a first install with
            # no source that starts a contact): every stage after it reads the merged book, so
            # none has anything to do.
            log.info("  no one in the merged book yet: the stages after the merge have nothing to read")
            _salta_a_valle("niente_da_leggere", "no source that starts a contact has data yet")
            return _chiudi()


    if decisione.get("l2_entity_map_cleanup"):



        _esegui("l2_entity_map_cleanup")



        _save_checkpoint(stages_run, solo={"entity_map"})
        log.info("  Intermediate checkpoint saved (entity-map mtime recorded)")



    if decisione.get("l2_people_universe"):
        argomenti_universo = ["--force"] if modo == "ricostruisci" else []
        _esegui("l2_people_universe", argomenti_universo, ferma_la_linea=False)

    if decisione.get("l2_duckdb"):
        _esegui("l2_duckdb")
    if decisione.get("l2_sqi") and _esegui("l2_sqi"):


        if nota := _nota_qualita_dei_segnali():
            avvisi.append(nota)
            log.warning("  ⚠️  %s", nota)











    pagati_nel_piano = [p.id for p in CATENA if p.coi_modelli and decisione.get(p.id)]
    if pagati_nel_piano or tocca_il_prima:
        if solo_stadio:
            problemi = problemi_cancello_salvato(leggi_cancello())
        else:
            problemi = cancello_spesa(
                modo=modo,
                eseguiti=stages_run,
                salti=salti,
                morti=errors,
                fonti_non_chiuse=fonti_ferme,
                lettura_filtrata=lettura_filtrata,
                scarico_non_chiuso=scarico_non_chiuso,
                esito_l1=leggi_esito_l1() if riprendi_da or chiusi_da else None,
            )
            _scrivi_stato(CANCELLO_SPESA_FILE, stato_del_cancello(modo, problemi))
        if pagati_nel_piano and problemi:
            dettaglio = "before did not close everything: " + "; ".join(problemi)
            log.error("\n=== ⛔ Paid steps STOPPED, the gate is closed ===")
            for riga in problemi:
                log.error("  - %s", riga)
            for pid in pagati_nel_piano:
                decisione[pid] = False
                salti.append(Salto(pid, "cancello_spesa", dettaglio))
        elif pagati_nel_piano:
            log.info("\n=== Spending gate open: everything before has closed ===")

    paid_eseguiti = []
    if any(decisione.get(p.id) for p in CATENA if p.tipo == "pagato"):
        log.info("\n=== PAID stages (consent given) ===")
        for pid in ("l3_extract", "l3_extract_rel", "l3_deep_extract"):
            if decisione.get(pid) and _esegui(pid, ARGOMENTI_PAGATI[pid]):
                paid_eseguiti.append(pid)
        log.info("  Paid stages succeeded: %s", ", ".join(paid_eseguiti) or "(none)")

    coi_modelli_eseguiti = []
    if any(decisione.get(p.id) for p in CATENA if p.tipo == TIPO_MODELLI):
        log.info("\n=== Stadi coi modelli, sugli abbonamenti (%s) ===", OPZIONE_ABBONAMENTO)







        if decisione.get("plaud_letture") and _esegui(
            "plaud_letture", [OPZIONE_ABBONAMENTO], ferma_la_linea=False
        ):
            coi_modelli_eseguiti.append("plaud_letture")

        for pid in ("l3_temi_riunioni",):

            if decisione.get(pid) and _esegui(pid, argomenti_dello_stadio(pid)):
                coi_modelli_eseguiti.append(pid)
        log.info("  Stadi coi modelli chiusi: %s", ", ".join(coi_modelli_eseguiti) or "(nessuno)")





    if decisione.get("audio_chiudi"):
        log.info("\n=== Audio area: closing the Plaud run ===")
        _esegui("audio_chiudi", ["--dalla-catena", "--da", "chiudi"], ferma_la_linea=False)


    if decisione.get("l2_knowledge_extract"):
        _kb_prima = _quando_ultima_estrazione()



        ok = _esegui("l2_knowledge_extract", [] if modo == "ricostruisci" else ["--incremental"])
        avvisi.extend(_gate_estrazione_passata(_kb_prima, ok))





        if _quando_ultima_estrazione() != _kb_prima:
            avvisi.extend(_avvisi_estrazione())
    if decisione.get("l2_ricorrenze"):
        log.info("\n=== Birthdays, birth and name days on the cards ===")
        _esegui("l2_ricorrenze", ["--apply"])






    if decisione.get("l2_episodes"):
        log.info("\n=== Episodes (documents) ===")
        _esegui("l2_episodes", ["--apply"])
    if decisione.get("l2_calendar_episodes"):
        _esegui("l2_calendar_episodes", ["--apply"])
    if decisione.get("l2_plaud_incontri"):
        _esegui("l2_plaud_incontri", ["--apply"])
    if decisione.get("l2_riunioni_incontri"):
        _esegui("l2_riunioni_incontri", ["--apply"])

    if decisione.get("l2_temi_legami"):
        _esegui("l2_temi_legami", ["--apply"])
    if decisione.get("l2_email_participants"):
        _esegui("l2_email_participants", ["--apply"])
    if decisione.get("l2_knows"):
        _esegui("l2_knows", ["--apply"])
    if decisione.get("l3_subject_index"):
        _esegui("l3_subject_index", ["build-index"])

    if decisione.get("l2_attachment_discovery"):
        _esegui("l2_attachment_discovery")
    if decisione.get("l2_person_deep_context"):
        _esegui("l2_person_deep_context")






    rq_ids = [p.id for p in CATENA if p.strato == "RQ"]
    if any(decisione.get(pid) for pid in rq_ids):
        log.info("\n=== RQ + RQ V4 (Relationship Quality) ===")







    _rq_a_valle_di_00 = {"rq_01_decay", "rq_02b_signals", "rq_02_scoring"}
    rq_00_morto = False
    rq_00_vuoto = False
    for pid in rq_ids:
        if not decisione.get(pid):
            continue
        if rq_00_morto and pid in _rq_a_valle_di_00:
            salti.append(Salto(pid, "a_monte", "rq-00 dead: interaction-weights stale"))
            continue
        if rq_00_vuoto and pid in _rq_a_valle_di_00:
            log.info("  %s: no interactions weighed yet, nothing to read", pid)
            salti.append(Salto(pid, "niente_da_leggere", "rq-00 found no interactions yet"))
            continue
        extra: list[str] = []
        if pid == "rq_03_types":
            extra = ["--rules-only"]
        if pid == "rqv4_backfill":



            extra = ["--incremental"]
            _copia_bak_events()





        ok = _esegui(
            pid,
            extra,
            controllo_dopo=_controllo_events if pid == "rqv4_backfill" else None,
            rete=RETE_DI_EVENTS if pid == "rqv4_backfill" else (),
        )
        if pid == "rq_00_weights" and not ok:
            rq_00_morto = True
        if pid == "rq_00_weights" and ok and not (DATA_ROOT / "rq" / "interaction-weights.parquet").exists():
            rq_00_vuoto = True  # a first install: nothing to weigh yet (RQ-00 wrote no weights)




    forza = ["--force"] if modo == "ricostruisci" else []
    if decisione.get("l3_shadow"):
        _esegui("l3_shadow", forza)






    if decisione.get("l3_graph"):
        _esegui("l3_graph", ["--incremental"] if graph_incremental else [])
    # The stages after the search index do not read it: when it does not close (on a first run
    # without network the local embedding model cannot be downloaded) it stops alone, and the run
    # says so, but the chain goes on.
    if decisione.get("l3_index") and _esegui(
        "l3_index", ["--incremental"] if index_incremental else [], ferma_la_linea=False
    ):




        for src, perche in sorted(_fonti_non_indicizzate().items()):
            fonti_ferme.append(f"index {src}")
            log.error("  ⛔ search index: %s not indexed (%s)", src, perche)

    if decisione.get("l3_fact_index"):
        _esegui("l3_fact_index", forza)
    if decisione.get("l3_decay"):
        _esegui("l3_decay", ["--incremental"] if decay_incremental else [])
    if decisione.get("freshness"):
        _esegui("freshness")
    if decisione.get("pipeline_status"):
        _esegui("pipeline_status", ["--json-only"])
    if decisione.get("l3_calendario_ricorrenze"):
        log.info("\n=== Birthday and Name-day Calendars ===")
        _esegui("l3_calendario_ricorrenze", ["--apply"])


    if decisione.get("audio_indice_fine"):
        log.info("\n=== Zona Audio: indice, giro intero ===")
        _esegui("audio_indice_fine", ["--dalla-catena"], ferma_la_linea=False)




    _salta_a_valle("motivo_non_dichiarato", "planned and never run")

    return _chiudi()




_CONTI_EVENTS_PRIMA: dict[str, int] | None = None


def _conta_righe_events(db) -> dict[str, int]:
    ""
    import sqlite3

    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        tabelle = [
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tabelle}
    finally:
        con.close()



_CODICI_OCCUPATO = (5, 6)


def _copia_sqlite(da, a) -> None:
    ""






    import sqlite3

    tetto = ATTESA_SCRITTURA_EVENTS_S
    src = sqlite3.connect(f"file:{da}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(a, timeout=tetto)
        try:
            inizio = time.monotonic()

            def fino_al_tetto(stato: int, _resto: int, _pagine: int) -> None:
                if stato in _CODICI_OCCUPATO and time.monotonic() - inizio >= tetto:
                    raise sqlite3.OperationalError(f"database is locked (oltre {tetto} s)")

            src.backup(dst, progress=fino_al_tetto)
        finally:
            dst.close()
    finally:
        src.close()




_ACCANTO_SQLITE = ("-wal", "-shm")


def _tieni_da_parte_events(
    events_db: Path, stadio: str, versione: str, nome: str, rel: str = "rq/events.db"
) -> tuple[str, str]:
    ""







    perche: list[str] = []
    try:
        import guardia_scritture as _GS

        tenuta = _GS.deposita(
            _CARTELLA_GUARDIA or cartella_della_guardia(),
            events_db,
            stadio,
            versione,
            rel,
            accanto=_ACCANTO_SQLITE,
        )
        if tenuta is not None:
            return "deposito", str(tenuta)
        perche.append("store: the db does not exist")

    except Exception as exc:  # noqa: BLE001
        perche.append(f"deposito: {exc}")
    dest, perche_nome = _rinomina_accanto(events_db, nome)
    if dest:
        return "accanto", dest
    perche.append(perche_nome)
    return "", "; ".join(perche)


def _rinomina_accanto(events_db: Path, nome: str) -> tuple[str, str]:
    ""


    dest = events_db.with_name(f"{events_db.name}.{nome}-{time.strftime('%Y%m%d-%H%M%S')}")
    n = 1
    while dest.exists():
        dest = events_db.with_name(f"{events_db.name}.{nome}-{time.strftime('%Y%m%d-%H%M%S')}-{n}")
        n += 1
    fatti: list[tuple[Path, Path]] = []
    try:

        for s in ("", *_ACCANTO_SQLITE):
            da = Path(f"{events_db}{s}")
            if s and not da.exists():
                continue
            os.rename(da, Path(f"{dest}{s}"))
            fatti.append((da, Path(f"{dest}{s}")))
        return str(dest), ""
    except OSError as exc:
        for da, a in reversed(fatti):
            try:
                os.rename(a, da)
            except OSError:
                pass
        return "", f"nome accanto: {exc}"


def _rimetti_al_posto(come: str, dove: str, events_db: Path) -> None:
    ""

    if come != "accanto":
        return
    for s in ("", *_ACCANTO_SQLITE):
        a = Path(f"{dove}{s}")
        if a.exists():
            try:
                os.replace(a, Path(f"{events_db}{s}"))
            except OSError as exc:
                log.error(
                    "  ⛔ events.db: the version kept aside does not go back to its place (%s): it is %s",
                    exc,
                    a,
                )


def _dove_tenuta(come: str, dove: str, chi: str) -> str:
    ""

    if come == "deposito":
        return f"the version {chi} is set aside in {dove}"
    if come == "accanto":
        return f"the version {chi} is kept next to the db, in {dove}"
    if come == "copiata":
        return f"the version {chi} is copied next to the db, in {dove}"
    return f"the version {chi} could not be kept ({dove})"








FRASE_FUSIONE = "the missing rows were put back from the copy, the others stayed"





ATTESA_SCRITTURA_EVENTS_S = 60
FRASE_OCCUPATO = (
    "because another program kept the registry busy for more than {s} seconds, and the copy on top would have removed what "
    "it was writing"
)


def _occupato(exc: BaseException) -> bool:
    ""
    import sqlite3

    testo = str(exc).lower()
    return isinstance(exc, sqlite3.OperationalError) and ("locked" in testo or "busy" in testo)


def _lucchetto_di_un_altro(events_db: Path) -> str:
    ""





    import sqlite3

    if not events_db.exists():
        return ""
    tetto = ATTESA_SCRITTURA_EVENTS_S
    try:
        con = sqlite3.connect(_uri(events_db), uri=True, isolation_level=None, timeout=tetto)

    except Exception:  # noqa: BLE001
        return ""
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute("ROLLBACK")

    except Exception as exc:  # noqa: BLE001
        return (str(exc) or type(exc).__name__) if _occupato(exc) else ""
    finally:
        con.close()
    return ""


def _uri(p) -> str:
    ""
    from urllib.parse import quote

    return "file:" + quote(str(p))


def _q(nome: str) -> str:
    ""
    return '"' + nome.replace('"', '""') + '"'


def _fondi_da_bak(events_db: Path, bak: Path) -> dict[str, int]:
    ""











    import sqlite3

    con = sqlite3.connect(
        _uri(events_db), uri=True, timeout=ATTESA_SCRITTURA_EVENTS_S, isolation_level=None
    )
    try:
        con.execute("ATTACH DATABASE ? AS copia", (_uri(bak) + "?mode=ro",))
        con.execute("BEGIN IMMEDIATE")
        try:
            nel_db = {
                r[0] for r in con.execute("SELECT name FROM main.sqlite_master WHERE type='table'")
            }
            conti_bak: dict[str, int] = {}
            for t, sql in con.execute(
                "SELECT name, sql FROM copia.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall():
                q = _q(t)
                if t not in nel_db:
                    con.execute(sql)
                    for (isql,) in con.execute(
                        "SELECT sql FROM copia.sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL",
                        (t,),
                    ).fetchall():
                        con.execute(isql)
                col_copia = [r[1] for r in con.execute(f"PRAGMA copia.table_info({q})")]
                info_db = con.execute(f"PRAGMA main.table_info({q})").fetchall()
                nomi_db = {r[1] for r in info_db}
                cols = [c for c in col_copia if c in nomi_db]
                pk = [r for r in info_db if r[5]]
                alias = (
                    pk[0][1]
                    if len(pk) == 1
                    and str(pk[0][2]).strip().upper() == "INTEGER"
                    and pk[0][1] in cols
                    else None
                )

                chiavi = [
                    [c[2] for c in con.execute(f"PRAGMA main.index_info({_q(r[1])})")]
                    for r in con.execute(f"PRAGMA main.index_list({q})").fetchall()
                    if r[2]
                ]
                tutte = ", ".join(_q(c) for c in cols)
                if alias or chiavi:
                    con.execute(
                        f"INSERT OR IGNORE INTO main.{q} ({tutte}) SELECT {tutte} FROM copia.{q}"
                    )
                    resto = [c for c in cols if c != alias] if alias else []
                    if resto:





                        senza_id = ", ".join(_q(c) for c in resto)
                        diverse = " OR ".join(f"b.{_q(c)} IS NOT m.{_q(c)}" for c in resto)
                        gia = "".join(
                            " AND NOT EXISTS (SELECT 1 FROM main."
                            + q
                            + " u WHERE "
                            + " AND ".join(f"u.{_q(c)} = b.{_q(c)}" for c in k)
                            + ")"
                            for k in chiavi
                            if all(c in cols for c in k)
                        )
                        cand = f"_l1_candidate_{len(conti_bak)}"
                        con.execute(
                            f"CREATE TEMP TABLE {_q(cand)} AS SELECT "
                            + ", ".join(f"b.{_q(c)} AS {_q(c)}" for c in resto)
                            + f" FROM copia.{q} b JOIN main.{q} m ON m.{_q(alias)} = b.{_q(alias)} "
                            f"WHERE ({diverse}){gia}"
                        )
                        if con.execute(f"SELECT COUNT(*) FROM temp.{_q(cand)}").fetchone()[0]:
                            con.execute(
                                f"INSERT OR IGNORE INTO main.{q} ({senza_id}) SELECT {senza_id} FROM "
                                f"temp.{_q(cand)} EXCEPT SELECT {senza_id} FROM main.{q}"
                            )
                elif cols:
                    con.execute(
                        f"INSERT INTO main.{q} ({tutte}) SELECT {tutte} FROM copia.{q} "
                        f"EXCEPT SELECT {tutte} FROM main.{q}"
                    )
                conti_bak[t] = con.execute(f"SELECT COUNT(*) FROM copia.{q}").fetchone()[0]
            conti = {
                r[0]: con.execute(f"SELECT COUNT(*) FROM main.{_q(r[0])}").fetchone()[0]
                for r in con.execute(
                    "SELECT name FROM main.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
            }
            sotto = {t: (n, conti.get(t, 0)) for t, n in conti_bak.items() if conti.get(t, 0) < n}
            if sotto:
                raise RuntimeError(
                    "after the merge they stay below the copy "
                    + ", ".join(f"{t} {a} -> {b}" for t, (a, b) in sorted(sotto.items()))
                )
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise
        return conti
    finally:
        try:
            con.execute("DETACH DATABASE copia")

        except Exception:  # noqa: BLE001
            pass
        con.close()


def _tieni_copia_events(events_db: Path, versione: str, nome: str) -> tuple[str, str]:
    ""




    perche: list[str] = []
    try:
        import guardia_scritture as _GS

        tenuta = _GS.deposita(
            _CARTELLA_GUARDIA or cartella_della_guardia(),
            events_db,
            "rqv4_backfill",
            versione,
            "rq/events.db",
            accanto=_ACCANTO_SQLITE,
        )
        if tenuta is not None:
            return "deposito", str(tenuta)
        perche.append("store: the db does not exist")

    except Exception as exc:  # noqa: BLE001
        perche.append(f"deposito: {exc}")
    dest = events_db.with_name(f"{events_db.name}.{nome}-{time.strftime('%Y%m%d-%H%M%S')}")
    n = 1
    while dest.exists():
        dest = events_db.with_name(f"{events_db.name}.{nome}-{time.strftime('%Y%m%d-%H%M%S')}-{n}")
        n += 1
    tmp = events_db.with_name(f"{events_db.name}.{nome}.parziale")
    try:
        _copia_sqlite(events_db, tmp)
        os.replace(tmp, dest)
        return "copiata", str(dest)

    except Exception as exc:  # noqa: BLE001
        perche.append(f"copia accanto: {exc}")
    return "", "; ".join(perche)


def _rimetti_prima_del_backfill(
    events_db: Path,
    bak: Path,
    conti_bak: dict[str, int],
    conti_db: dict[str, int] | None,
    descr: str,
) -> dict[str, int] | None:
    ""




















    global _CONTI_EVENTS_PRIMA, _COPIA_PIU_VECCHIA
    c_era = events_db.exists()
    come, dove, perche_fusione = "", "", ""
    occupato = False
    if c_era and conti_db is not None:
        come, dove = _tieni_copia_events(events_db, "prima", "prima-del-backfill")
        try:
            conti = _fondi_da_bak(events_db, bak)

        except Exception as exc:  # noqa: BLE001
            perche_fusione = str(exc) or type(exc).__name__
            occupato = _occupato(exc)
        else:
            _CONTI_EVENTS_PRIMA = dict(conti)


            segno = _rimetti_segno("prima", "prima-del-backfill")
            tenuta = _dove_tenuta(come, dove, "from before")
            log.error(
                "  ⛔ events.db: righe scese prima del backfill rispetto alla sua copia (%s): %s; %s%s%s",
                descr,
                FRASE_FUSIONE,
                tenuta,
                "" if come else ", and its rows are all in the registry",
                f"; {segno}" if segno else "",
            )
            return conti
    elif c_era:
        perche_fusione = "the db cannot be read"



        dove, _perche_nome = _rinomina_accanto(events_db, "prima-del-backfill")
        if dove:
            come = "accanto"
    if not occupato:

        lucchetto = _lucchetto_di_un_altro(events_db)
        if lucchetto:
            occupato = True
            perche_fusione = f"{perche_fusione}; {lucchetto}" if perche_fusione else lucchetto
    if occupato:


        _CONTI_EVENTS_PRIMA = dict(conti_db) if conti_db is not None else None

        _COPIA_PIU_VECCHIA = _CONTI_EVENTS_PRIMA is not None and bak.exists()
        segno = _rimetti_segno("prima", "prima-del-backfill", togli=True)
        log.error(
            "  ⛔ events.db: righe scese prima del backfill rispetto alla sua copia (%s), e non si sono potute "
            "put back either the missing rows or the full copy, %s (%s). The registry stays with fewer rows than its "
            "copy, which is not rewritten and stays for the next run; %s; %s",
            descr,
            FRASE_OCCUPATO.format(s=ATTESA_SCRITTURA_EVENTS_S),
            perche_fusione,
            segno or FRASE_SEGNO_TOLTO_ADESSO,
            _dove_tenuta(come, dove, "from before"),
        )
        return None
    if c_era and not come:
        come, dove = _tieni_da_parte_events(
            events_db, "rqv4_backfill", "prima", "prima-del-backfill"
        )
    try:
        _copia_sqlite(bak, events_db)

    except Exception as exc_copia:  # noqa: BLE001
        _rimetti_al_posto(come, dove, events_db)
        _CONTI_EVENTS_PRIMA = (
            dict(conti_db) if conti_db is not None and events_db.exists() else None
        )


        _COPIA_PIU_VECCHIA = _CONTI_EVENTS_PRIMA is not None and bak.exists()

        segno = _rimetti_segno("prima", "prima-del-backfill", togli=True)
        log.error(
            "  ⛔ events.db: righe scese prima del backfill rispetto alla sua copia (%s), e non si sono potute "
            "put back either the missing rows or the full copy%s (%s%s). The registry stays with fewer rows than its "
            "copy, which is not rewritten and stays for the next run; %s",
            descr,

            ", " + FRASE_OCCUPATO.format(s=ATTESA_SCRITTURA_EVENTS_S)
            if _occupato(exc_copia)
            else "",
            f"{perche_fusione}; " if perche_fusione else "",
            exc_copia,
            segno or FRASE_SEGNO_TOLTO_ADESSO,
        )
        return None
    _CONTI_EVENTS_PRIMA = dict(conti_bak)
    segno = _rimetti_segno("prima", "prima-del-backfill")
    if not c_era:
        log.error(
            "  ⛔ events.db: righe scese prima del backfill rispetto alla sua copia (%s): rimessa la copia, il db non "
            "not there%s",
            descr,
            f"; {segno}" if segno else "",
        )
        return None



    if come:
        dove_righe = (
            "the rows the registry had beyond the copy, if there were any, are in the smaller version, and "
            + _dove_tenuta(come, dove, "smaller")
        )
    else:
        dove_righe = (
            "the smaller version could not be kept, and with it the rows the registry had beyond the "
            f"copia, se ce n'erano ({dove})"
        )
    log.error(
        "  ⛔ events.db: righe scese prima del backfill rispetto alla sua copia (%s): rimessa la copia intera; %s; "
        "the rows could not be merged (%s)%s",
        descr,
        dove_righe,
        perche_fusione,
        f"; {segno}" if segno else "",
    )
    return None







_RE_COPIA_ACCANTO = re.compile(
    r"^(?:events\.db|\.backfill-watermarks\.json)\.(?:backfill|prima-del-backfill|avanti)-\d{8}-\d{6}(?:-\d+)?$"
)
SOGLIA_COPIE_ACCANTO = 2

_COPIE_ACCANTO_DETTE: int | None = None


def _copie_accanto() -> tuple[int, int]:
    ""
    n = peso = 0
    try:
        voci = list((DATA_ROOT / "rq").iterdir())
    except OSError:
        return 0, 0
    for p in voci:
        base = p.name
        for s in _ACCANTO_SQLITE:
            if base.endswith(s):
                base = base[: -len(s)]
                break
        if not _RE_COPIA_ACCANTO.match(base):
            continue
        try:
            peso += p.stat().st_size
        except OSError:
            continue
        if base == p.name:
            n += 1
    return n, peso


def _peso_leggibile(byte: int) -> str:
    if byte >= 1_000_000_000:
        return f"{byte / 1e9:.1f} GB".replace(".", ",")
    return f"{byte / 1e6:.0f} MB"


def _avvisa_copie_accanto() -> None:
    ""

    global _COPIE_ACCANTO_DETTE
    n, peso = _copie_accanto()
    if n <= SOGLIA_COPIE_ACCANTO or n == _COPIE_ACCANTO_DETTE:
        return
    _COPIE_ACCANTO_DETTE = n
    log.warning(
        "  ⚠️  copie del registro degli eventi tenute accanto: %d, %s in tutto. Nessuna si cancella da sola, si "
        f"removed only with the approval of {_TITOLARE}",
        n,
        _peso_leggibile(peso),
    )










SEGNO_BACKFILL = Path("rq") / ".backfill-watermarks.json"
COPIA_SEGNO_BACKFILL = Path("rq") / "events.db.bak.segno.json"


FRASE_SEGNO_TORNATO = (
    "the mark of where the step had got to came back with the copy, and at the next run the step redoes from its sources the "
    "new rows"
)
FRASE_SEGNO_TOLTO = (
    "the mark of where the step had got to is removed, because the copy did not have its own, and at the next run the step rereads "
    "all the sources"
)
FRASE_SEGNO_AVANTI = (
    "il segno di dove era arrivato lo step è rimasto avanti, e le righe nuove rientrano solo quando cambia la fonte da "
    "cui vengono"
)
FRASE_SEGNO_NON_TENUTO = "the replaced mark could not be set aside"

FRASE_SEGNO_TOLTO_ADESSO = (
    "the mark of where the step had got to is removed, so in this run the step rereads "
    "all the sources"
)


FRASE_SEGNO_TOLTO_DOPO_LO_STEP = "the mark of where the step had got to is removed, so at the next run the step rereads all the sources"


def _leggi_segno(p: Path) -> dict | None:
    ""

    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _scrivi_json(p: Path, dati) -> None:
    ""



    tmp = p.with_name(f".{p.name}.parziale")
    tmp.write_text(json.dumps(dati, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def _scrivi_copia_segno(bak: Path) -> None:
    ""



    try:
        righe = _conta_righe_events(bak)
        segno = _leggi_segno(DATA_ROOT / SEGNO_BACKFILL)
        _scrivi_json(DATA_ROOT / COPIA_SEGNO_BACKFILL, {"righe": righe, "segno": segno})

    except Exception as exc:  # noqa: BLE001
        log.warning(
            "  ⚠️  the copy of the backfill mark was not written next to events.db.bak (%s): if the net puts back "
            ".bak, the mark is removed and the backfill redoes all the sources",
            exc,
        )


def _segno_della_copia() -> dict | None:
    ""
    try:
        d = json.loads((DATA_ROOT / COPIA_SEGNO_BACKFILL).read_text(encoding="utf-8"))
        righe, segno = d.get("righe"), d.get("segno")
        if not isinstance(righe, dict) or not (segno is None or isinstance(segno, dict)):
            return None

        if righe != _conta_righe_events(DATA_ROOT / "rq" / "events.db.bak"):
            return None
        return segno or {}

    except Exception:  # noqa: BLE001
        return None


def _rimetti_segno(versione: str, nome: str, togli: bool = False) -> str:
    ""








    segno_p = DATA_ROOT / SEGNO_BACKFILL
    voluto = None if togli else _segno_della_copia()
    tolto = voluto is None
    voluto = voluto or {}
    adesso = _leggi_segno(segno_p)
    if (adesso or {}) == voluto:
        return ""
    tenuto = adesso is None
    if adesso is not None:
        come, dove = _tieni_da_parte_events(
            segno_p, "rqv4_backfill", versione, nome, rel=str(SEGNO_BACKFILL)
        )
        tenuto = bool(come)
        log.info("  🗄 backfill mark, %s", _dove_tenuta(come, dove, "sostituita"))
    try:
        _scrivi_json(segno_p, voluto)
    except OSError as exc:
        log.error("  ⛔ the backfill mark is not rewritten (%s)", exc)
        if segno_p.exists():

            fuori = segno_p.with_name(f"{segno_p.name}.avanti-{time.strftime('%Y%m%d-%H%M%S')}")
            try:
                os.replace(segno_p, fuori)
                tenuto = True
            except OSError as exc2:
                log.error("  ⛔ the backfill mark stays ahead (%s)", exc2)
                return FRASE_SEGNO_AVANTI
        tolto = True

    tolto_adesso = (
        FRASE_SEGNO_TOLTO_DOPO_LO_STEP if versione == "dopo" else FRASE_SEGNO_TOLTO_ADESSO
    )
    frase = (tolto_adesso if togli else FRASE_SEGNO_TOLTO) if tolto else FRASE_SEGNO_TORNATO
    return frase if tenuto else f"{frase}, {FRASE_SEGNO_NON_TENUTO}"


def _copia_bak_events() -> None:
    ""



















    global _CONTI_EVENTS_PRIMA, _COPIE_ACCANTO_DETTE, _COPIA_PIU_VECCHIA
    _CONTI_EVENTS_PRIMA = None
    _COPIE_ACCANTO_DETTE = None
    _COPIA_PIU_VECCHIA = False
    try:
        _copia_bak_events_e_rete()
    finally:
        _avvisa_copie_accanto()


def _copia_bak_events_e_rete() -> None:
    ""
    global _CONTI_EVENTS_PRIMA, _COPIA_PIU_VECCHIA
    events_db = DATA_ROOT / "rq" / "events.db"
    bak = DATA_ROOT / "rq" / "events.db.bak"
    conti_bak: dict[str, int] | None = None
    if bak.exists():
        try:
            conti_bak = _conta_righe_events(bak)

        except Exception as exc:  # noqa: BLE001
            log.warning("  events.db.bak cannot be read (%s): it is not compared and not put back", exc)
    if not events_db.exists() and not conti_bak:
        return
    try:
        conti_db = _conta_righe_events(events_db) if events_db.exists() else {}
    except Exception as exc:  # noqa: BLE001
        log.warning("  events.db cannot be read before the backfill (%s)", exc)
        conti_db = None
    scese = (
        {
            t: (n, (conti_db or {}).get(t, 0))
            for t, n in conti_bak.items()
            if (conti_db or {}).get(t, 0) < n
        }
        if conti_bak
        else {}
    )
    if scese or (conti_db is None and conti_bak):
        descr = (
            ", ".join(f"{t} {a} -> {b}" for t, (a, b) in sorted(scese.items()))
            or "the db cannot be read"
        )


        fusi = _rimetti_prima_del_backfill(events_db, bak, conti_bak or {}, conti_db, descr)
        if fusi is None:
            return


        conti_db = fusi
    if conti_db is None or not events_db.exists():
        return
    tmp = bak.with_name(bak.name + ".parziale")
    try:
        conti = conti_db
        _copia_sqlite(events_db, tmp)
        os.replace(tmp, bak)

        _scrivi_copia_segno(bak)
        _CONTI_EVENTS_PRIMA = conti
        log.info(
            "  events.db -> events.db.bak with the sqlite backup API, rows: %s",
            ", ".join(f"{k} {v}" for k, v in sorted(conti.items())),
        )
    except Exception as exc:  # noqa: BLE001



        if _CONTI_EVENTS_PRIMA is not None and bak.exists():
            _COPIA_PIU_VECCHIA = True
            cosa = (
                "the copy is there but it is older than the registry, and after the backfill only the rows that "
                "are missing come back from it, the newer ones stay"
            )
        elif bak.exists():
            cosa = (
                "the copy is there but it is older than the registry, and in this run the rows after the backfill are not "
                "compared with it"
            )
        else:
            cosa = "without a copy in this run the rows after the backfill are not compared and not put back"
        log.warning("  ⚠️  events.db.bak was not rewritten (%s), %s", exc, cosa)


def _ripristina_events_se_piu_piccolo() -> bool | None:
    ""




    global _EVENTS_ULTIMO
    _EVENTS_ULTIMO = {}
    prima = _CONTI_EVENTS_PRIMA
    if prima is None:
        return None
    events_db = DATA_ROOT / "rq" / "events.db"
    bak = DATA_ROOT / "rq" / "events.db.bak"
    leggibile = events_db.exists()
    try:
        dopo = _conta_righe_events(events_db) if events_db.exists() else {}

    except Exception as exc:  # noqa: BLE001
        log.error("  events.db cannot be read after the backfill (%s)", exc)
        dopo = {}
        leggibile = False
    scese = {t: (n, dopo.get(t, 0)) for t, n in prima.items() if dopo.get(t, 0) < n}
    if not scese:
        log.info(
            "  events.db after the backfill, rows: %s",
            ", ".join(f"{k} {v}" for k, v in sorted(dopo.items())),
        )
        return True
    descr = ", ".join(f"{t} {a} -> {b}" for t, (a, b) in sorted(scese.items()))
    if leggibile and _COPIA_PIU_VECCHIA:


        return _fondi_dopo_il_backfill(events_db, bak, prima, descr)









    c_era = events_db.exists()


    lucchetto = _lucchetto_di_un_altro(events_db) if c_era else ""
    if lucchetto:
        return _non_scrive_sopra_dopo_il_backfill(descr, lucchetto, "", "", _COPIA_PIU_VECCHIA)
    come, dove = (
        _tieni_da_parte_events(events_db, "rqv4_backfill", "dopo", "backfill")
        if c_era
        else ("", "")
    )
    try:
        _copia_sqlite(bak, events_db)
    except Exception as exc:  # noqa: BLE001
        _rimetti_al_posto(come, dove, events_db)
        _EVENTS_ULTIMO = {"scese": descr, "rimessa": False}
        if _occupato(exc) and c_era:

            return _non_scrive_sopra_dopo_il_backfill(
                descr, str(exc), come, dove, _COPIA_PIU_VECCHIA
            )
        log.error(
            "  ⛔ events.db: rows went down after the backfill (%s) and the copy is not put back (%s): the good copy is %s",
            descr,
            exc,
            bak,
        )
        return False


    segno = _rimetti_segno("dopo", "backfill")
    _EVENTS_ULTIMO = {
        "scese": descr,
        "rimessa": True,
        "tenuta": come if c_era else "tolto",
        "segno": segno,

        "vecchia": _COPIA_PIU_VECCHIA,
    }
    log.error(
        "  ⛔ events.db: rows went down after the backfill (%s)%s, %s, redone at the next run%s",
        descr,


        f", {FRASE_COPIA_PIU_VECCHIA}; full copy put back, because the registry "
        + ("could not be read" if c_era else "mancava")
        if _COPIA_PIU_VECCHIA
        else ": put back the copy from before",
        _dove_tenuta(come, dove, "of the backfill")
        if c_era
        else "the backfill had removed it and there was no version of it to keep",
        f"; {segno}" if segno else "",
    )

    if come == "accanto":
        _avvisa_copie_accanto()
    return False




FRASE_COPIA_PIU_VECCHIA = "e la copia è più vecchia del registro"


def _non_scrive_sopra_dopo_il_backfill(
    descr: str, perche: str, come: str, dove: str, vecchia: bool
) -> bool:
    ""





    global _EVENTS_ULTIMO
    segno = _rimetti_segno("dopo", "backfill", togli=True)
    _EVENTS_ULTIMO = {"scese": descr, "rimessa": False, "occupato": True}

    tenuta = come in ("deposito", "copiata")
    log.error(
        "  ⛔ events.db: rows went down after the backfill (%s), and it was not possible to put back either the missing rows "
        "or the full copy, %s (%s). The registry stays with fewer rows than before the step, %s; %s%s",
        descr,
        FRASE_OCCUPATO.format(s=ATTESA_SCRITTURA_EVENTS_S),
        perche,
        "the copy is older than the registry and stays for the next run"
        if vecchia
        else "the copy stays as it was for the next run",
        segno or FRASE_SEGNO_TOLTO_DOPO_LO_STEP,
        f"; {_dove_tenuta(come, dove, 'del backfill')}" if tenuta else "",
    )
    if come == "copiata":
        _avvisa_copie_accanto()
    return False


def _fondi_dopo_il_backfill(events_db: Path, bak: Path, prima: dict[str, int], descr: str) -> bool:
    ""
























    global _EVENTS_ULTIMO
    come, dove = _tieni_copia_events(events_db, "dopo", "backfill")
    testa = f"  ⛔ events.db: rows went down after the backfill ({descr}), "
    try:
        fusi = _fondi_da_bak(events_db, bak)

    except Exception as exc:  # noqa: BLE001
        perche = str(exc) or type(exc).__name__
        if _occupato(exc):
            segno = _rimetti_segno("dopo", "backfill", togli=True)
            _EVENTS_ULTIMO = {"scese": descr, "rimessa": False, "occupato": True}
            log.error(
                "%sand it was not possible to put back either the missing rows or the full copy, %s (%s). The registry "
                "stays with fewer rows than before the step, the copy is older than the registry and stays for the next "
                "run; %s; %s",
                testa,
                FRASE_OCCUPATO.format(s=ATTESA_SCRITTURA_EVENTS_S),
                perche,
                segno or FRASE_SEGNO_TOLTO_DOPO_LO_STEP,
                _dove_tenuta(come, dove, "of the backfill"),
            )
            if come == "copiata":
                _avvisa_copie_accanto()
            return False


        lucchetto = _lucchetto_di_un_altro(events_db)
        if lucchetto:
            return _non_scrive_sopra_dopo_il_backfill(
                descr, f"{perche}; {lucchetto}", come, dove, True
            )
        if not come:
            come, dove = _tieni_da_parte_events(events_db, "rqv4_backfill", "dopo", "backfill")
        try:
            _copia_sqlite(bak, events_db)
        except Exception as exc_copia:  # noqa: BLE001
            _rimetti_al_posto(come, dove, events_db)
            _EVENTS_ULTIMO = {"scese": descr, "rimessa": False}
            if _occupato(exc_copia):

                return _non_scrive_sopra_dopo_il_backfill(
                    descr, f"{perche}; {exc_copia}", come, dove, True
                )
            log.error(
                "  ⛔ events.db: rows went down after the backfill (%s) and the copy is not put back (%s; %s): the good copy is "
                "%s",
                descr,
                perche,
                exc_copia,
                bak,
            )
            return False
        segno = _rimetti_segno("dopo", "backfill")
        _EVENTS_ULTIMO = {
            "scese": descr,
            "rimessa": True,
            "tenuta": come,
            "segno": segno,
            "vecchia": True,
        }
        dove_righe = (
            "the newest rows of the copy are in the version of the backfill, and "
            + _dove_tenuta(come, dove, "of the backfill")
            if come
            else "the version of the backfill could not be kept, and with it the newest rows of the copy "
            f"({dove})"
        )
        log.error(
            "%s%s; full copy put back; %s; the rows could not be merged (%s); redone at the next run%s",
            testa,
            FRASE_COPIA_PIU_VECCHIA,
            dove_righe,
            perche,
            f"; {segno}" if segno else "",
        )
        if come in ("accanto", "copiata"):
            _avvisa_copie_accanto()
        return False
    sotto = {t: (n, fusi.get(t, 0)) for t, n in prima.items() if fusi.get(t, 0) < n}
    segno = _rimetti_segno("dopo", "backfill")
    _EVENTS_ULTIMO = {
        "scese": descr,
        "rimessa": True,
        "tenuta": come or "",
        "segno": segno,
        "fusa": True,
    }
    log.error(
        "%s%s; %s%s; %s, si rifa' al giro dopo%s",
        testa,
        FRASE_COPIA_PIU_VECCHIA,
        FRASE_FUSIONE,
        "; they stay below the count from before the step "
        + ", ".join(f"{t} {a} -> {b}" for t, (a, b) in sorted(sotto.items()))
        + ", rows the copy does not have"
        if sotto
        else "",
        _dove_tenuta(come, dove, "of the backfill")
        if come
        else "the version of the backfill could not be kept, and its rows are all in the registry",
        f"; {segno}" if segno else "",
    )
    if come == "copiata":
        _avvisa_copie_accanto()
    return False






_COPIA_PIU_VECCHIA = False


_EVENTS_ULTIMO: dict = {}


_CARTELLA_GUARDIA: Path | None = None


def _usa_cartella_guardia(cartella: Path | None) -> None:
    ""
    global _CARTELLA_GUARDIA
    _CARTELLA_GUARDIA = Path(cartella) if cartella else None


def _controllo_events() -> tuple | None:
    ""


    if _ripristina_events_se_piu_piccolo() is not False:
        return None
    scese = _EVENTS_ULTIMO.get("scese", "")
    if _EVENTS_ULTIMO.get("occupato"):




        return None
    if _EVENTS_ULTIMO.get("rimessa"):

        tenuta = {
            "deposito": "the version of the backfill is set aside",
            "accanto": "the version of the backfill is kept next to the db",
            "copiata": "the version of the backfill is copied next to the db",
            "tolto": "the backfill had removed it",
        }.get(_EVENTS_ULTIMO.get("tenuta", ""), "the version of the backfill could not be kept")

        segno = _EVENTS_ULTIMO.get("segno") or ""
        if _EVENTS_ULTIMO.get("fusa"):

            cosa = (
                "the missing rows were put back from the copy from before the stage, the others stayed, and the copy "
                "is older than the registry"
            )
            if not _EVENTS_ULTIMO.get("tenuta"):
                tenuta += ", and its rows are all in the registry"
        elif _EVENTS_ULTIMO.get("vecchia"):
            cosa = "copy from before the stage put back, which is older than the registry"
        else:
            cosa = "put back the copy from before the stage"
        return (
            "rimessa",
            f"rows of events.db went down ({scese}): {cosa}, {tenuta}"
            + (f", {segno}" if segno else ""),
            "rq/events.db",
        )
    return ("persa", f"rows of events.db went down ({scese}) and the copy is not put back")


def _l1_in_fila() -> bool:
    ""



    return os.environ.get("SBK_L1_SEQUENZIALE", "1") != "0"



ATTESA_LUCCHETTO_S = 2.0


class LetturaNonAdesso(Exception):
    ""


def _corsie():
    ""
    sys.path.insert(0, str(_TOOLS_DIR / "secondbrain"))
    import sb_corsie

    return sb_corsie



class lucchetto_della_lettura:  # noqa: N801
    ""





    def __init__(self, name: str, fermati=None) -> None:
        self.name, self.fermati, self.fd = name, fermati, None

    def __enter__(self):
        import sorgenti
        import un_run_alla_volta

        C = _corsie()
        if un_run_alla_volta.tenuto(C.LOCK_RILETTURA):
            return self
        percorso = C.lock_fonte(sorgenti.sorgente_di(self.name))
        detto = False
        while (fd := C._prendi(percorso, aspetta=False)) is None:
            if self.fermati is not None and self.fermati():
                raise LetturaNonAdesso(self.name)
            if not detto:
                log.info(
                    f"  [{self.name}] the source is being downloaded: the reading waits for it to finish"
                )
                detto = True
            time.sleep(ATTESA_LUCCHETTO_S)
        self.fd = fd
        return self

    def __exit__(self, *_exc) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None



_CHIAMANTE = "orchestrator"


def catena_viva() -> list[str]:
    ""
    import un_run_alla_volta

    chi = un_run_alla_volta.chi_gira(app=False, locks=("pipeline-run",))
    if un_run_alla_volta.tenuto(_corsie().LOCK_RILETTURA):
        chi.append("la rilettura")
    return chi


def lettura_corta(fonte: str) -> int:
    ""



    global _CHIAMANTE
    script = L1_SCRIPTS_BASE.get(fonte)
    if script is None:
        log.error("--lettura-corta %s: no base reading for this source", fonte)
        return 2
    chi = catena_viva()
    if chi:
        log.error(
            "--lettura-corta %s: %s is already running, that one re-reads the source (exit %d)",
            fonte,
            ", ".join(chi),
            EXIT_LOCK_ATTIVO,
        )
        return EXIT_LOCK_ATTIVO
    _CHIAMANTE = "controllo"
    try:
        with lucchetto_della_lettura(fonte, fermati=lambda: bool(catena_viva())):
            ok = run_script(
                fonte,
                script,
                argomenti_l1(fonte),


                timeout_s=tetto_l1(fonte).secondi,
            )
    except LetturaNonAdesso:
        log.error(
            "--lettura-corta %s: a chain started while I was waiting for the source (exit %d)",
            fonte,
            EXIT_LOCK_ATTIVO,
        )
        return EXIT_LOCK_ATTIVO
    return 0 if ok else EXIT_FALLITO


def run_l1_pipeline(
    sources: list[str] | None = None,
    dry_run: bool = False,
    profile: bool = False,
    whatsapp_extras: bool = False,
) -> dict:
    """Run the L1 phases. Phase 3 (the WhatsApp extras) runs only with whatsapp_extras=True."""












    t_start = time.time()
    errors = []
    phases_run = []


    pre_scripts = dict(L1_SCRIPTS_PRE)
    base_scripts = dict(L1_SCRIPTS_BASE)
    dep_scripts = dict(L1_SCRIPTS_DEPENDENT)

    if sources:
        pre_scripts = {k: v for k, v in pre_scripts.items() if k in sources}
        base_scripts = {k: v for k, v in base_scripts.items() if k in sources}
        dep_scripts = {k: v for k, v in dep_scripts.items() if k in sources}


    pre_scripts = {k: v for k, v in pre_scripts.items() if v.exists()}
    base_scripts = {k: v for k, v in base_scripts.items() if v.exists()}
    dep_scripts = {k: v for k, v in dep_scripts.items() if v.exists()}

    # sbk.config.json enabled_sources: only the sources you connected
    saltate: set[str] = set()
    prima = {"pre": set(pre_scripts), "base": set(base_scripts), "dep": set(dep_scripts)}
    pre_scripts = _solo_abilitate(pre_scripts, saltate)
    base_scripts = _solo_abilitate(base_scripts, saltate)
    dep_scripts = _solo_abilitate(dep_scripts, saltate)
    # The WhatsApp extras are not set up or tested by the author: only with --whatsapp-extras.
    wa_deep: dict = {}
    if whatsapp_extras:
        wa_deep = {k: v for k, v in L1_SCRIPTS_WA_DEEP.items() if v.exists()}
        if sources:
            wa_deep = {k: v for k, v in wa_deep.items() if k in sources or "whatsapp" in sources}
        prima["wa"] = set(wa_deep)
        wa_deep = _solo_abilitate(wa_deep, saltate)
    # The L1 phases left with no script only because enabled_sources does not list their
    # sources: the plan reports them as "not in enabled_sources", not as a phase that failed.
    fuori_elenco = _fasi_fuori_elenco(prima, pre_scripts, base_scripts, dep_scripts, wa_deep)
    if saltate:
        log.info(
            "enabled_sources (sbk.config.json): L1 skipped for %s, not listed",
            ", ".join(sorted(saltate)),
        )

    all_scripts = {**pre_scripts, **base_scripts, **dep_scripts}
    if not all_scripts:
        log.warning("No L1 scripts to run (check --only filter, enabled_sources or missing files)")
        return {
            "phases_run": [],
            "errors": [],
            "elapsed": 0,
            "l1_aggiornato": False,
            "fasi_fuori_elenco": fuori_elenco,
        }

    # A source with no folder under the data root yet was never downloaded or imported:
    # nothing to read, so its L1 is skipped at once, without attempts and without a failure.
    mai: dict[str, list[str]] = {}
    pre_scripts, mai["pre"] = _togli_mai_scaricate(pre_scripts)
    base_scripts, mai["base"] = _togli_mai_scaricate(base_scripts)
    dep_scripts, mai["dep"] = _togli_mai_scaricate(dep_scripts)
    wa_deep, mai["wa"] = _togli_mai_scaricate(wa_deep)
    mai_tutte = sorted({k for v in mai.values() for k in v})
    # Nothing at all to read: every source this run would read was never downloaded or imported,
    # and no merged book exists from an earlier run. The stages after L1 then have nothing to do.
    niente_scaricato = bool(mai_tutte) and not (
        pre_scripts or base_scripts or dep_scripts or wa_deep
    )
    niente_scaricato = niente_scaricato and not _rubrica_con_persone()
    if mai_tutte:
        log.info(
            "  not downloaded yet, skipped (no folder under the data root): %s",
            ", ".join(mai_tutte),
        )

    par = "one at a time" if _l1_in_fila() else "parallel"
    log.info("\n=== L1 Pipeline Plan ===")
    if pre_scripts:
        log.info(f"  Phase 1-pre (sequential): {', '.join(sorted(pre_scripts))}")
    if base_scripts:
        log.info(f"  Phase 1 ({par}): {', '.join(sorted(base_scripts))}")
    speakers = {k: v for k, v in L1_SCRIPTS_SPEAKERS.items() if v.exists()}
    if "plaud" in dep_scripts and speakers:
        log.info(f"  Phase 2-pre (speaker list): {', '.join(sorted(speakers))}")
    if dep_scripts:
        log.info(f"  Phase 2 ({par}, after Phase 1): {', '.join(sorted(dep_scripts))}")
    if wa_deep:
        log.info(
            f"  Phase 3 (WhatsApp extras, --whatsapp-extras, {par}): {', '.join(sorted(wa_deep))}"
        )
    elif not whatsapp_extras:
        log.info("  Phase 3 (WhatsApp extras): not run, add --whatsapp-extras to ask for it")

    if dry_run:
        log.info("\n=== DRY RUN — no L1 scripts executed ===")
        return {
            "phases_run": [],
            "phases_planned": [
                *([{"phase": "1-pre", "scripts": sorted(pre_scripts)}] if pre_scripts else []),
                {"phase": 1, "scripts": sorted(base_scripts)},
                *(
                    [{"phase": "2-pre", "scripts": sorted(speakers)}]
                    if ("plaud" in dep_scripts and speakers)
                    else []
                ),
                {"phase": 2, "scripts": sorted(dep_scripts)},
                *([{"phase": 3, "scripts": sorted(wa_deep)}] if wa_deep else []),
            ],
            "errors": [],
            "elapsed": time.time() - t_start,
            "dry_run": True,
            "l1_aggiornato": True,
            "fasi_fuori_elenco": fuori_elenco,
            "niente_scaricato": niente_scaricato,
        }

    def _run_l1_phase(scripts: dict[str, Path], phase_name: str) -> list[str]:
        ""






        if not scripts:
            return []






        sequenziale = _l1_in_fila()
        modo = "one at a time (SBK_L1_SEQUENZIALE=1)" if sequenziale else "in parallel"

        log.info(f"\n{'=' * 60}")
        log.info(f"L1 {phase_name}: running {len(scripts)} scripts {modo}")
        log.info(f"{'=' * 60}")
        t_phase = time.time()

        def _leggi(name: str, script_path: Path) -> bool:
            if sequenziale:
                _aspetta_pausa(name)



            try:
                with lucchetto_della_lettura(name, fermati=_stop_chiesto):
                    return run_script(
                        name,
                        script_path,
                        argomenti_l1(name),

                        timeout_s=tetto_l1(name).secondi,
                    )
            except LetturaNonAdesso:
                raise KeyboardInterrupt from None

        if sequenziale:
            esiti = {name: _leggi(name, script_path) for name, script_path in scripts.items()}
        else:

            from concurrent.futures import ThreadPoolExecutor, wait






            fuori_app = not os.environ.get("SBK_RUN_ID")
            with ThreadPoolExecutor(max_workers=len(scripts)) as pool:
                futuri = {}
                try:
                    for name, p in scripts.items():
                        futuri[name] = pool.submit(_leggi, name, p)
                    esiti = {name: f.result() for name, f in futuri.items()}
                except KeyboardInterrupt:
                    if fuori_app:
                        _CHIUSURA["attive"] += 1
                        _CHIUSURA["stop"] = True
                    try:
                        if fuori_app:
                            wait(futuri.values())
                    finally:
                        if fuori_app:
                            _CHIUSURA["attive"] -= 1
                    raise

        phase_errors = [name for name, ok in esiti.items() if not ok]
        for name in phase_errors:
            log.error(f"  [{name}] NOT CLOSED after the attempts: the source stops, the chain does not")

        phase_elapsed = time.time() - t_phase
        ok_count = len(scripts) - len(phase_errors)
        log.info(f"  {phase_name} completed: {ok_count}/{len(scripts)} OK in {phase_elapsed:.1f}s")

        if profile:
            log.info(f"  [profile] {phase_name}: {phase_elapsed:.1f}s")

        return phase_errors







    if pre_scripts or mai["pre"]:
        pre1_errors = _run_l1_phase(pre_scripts, "Phase 1-pre (personio)")
        errors.extend(pre1_errors)
        phases_run.append("l1_personio")
        if "personio_assenze" in pre_scripts or "personio_assenze" in mai["pre"]:
            phases_run.append("l1_personio_assenze")


    if base_scripts or mai["base"]:
        phase1_errors = _run_l1_phase(base_scripts, "Phase 1 (base)")
        errors.extend(phase1_errors)
        phases_run.append("l1_phase1")






    speakers = {k: v for k, v in L1_SCRIPTS_SPEAKERS.items() if v.exists()}
    if "plaud" in dep_scripts and speakers:
        pre_errors = _run_l1_phase(speakers, "Phase 2-pre (speaker list)")
        errors.extend(pre_errors)
        phases_run.append("l1_speaker_analysis")
    elif "plaud" in mai["dep"]:
        phases_run.append("l1_speaker_analysis")  # no Plaud folder yet: nothing to analyse


    if dep_scripts or mai["dep"]:
        phase2_errors = _run_l1_phase(dep_scripts, "Phase 2 (dependent)")
        errors.extend(phase2_errors)
        phases_run.append("l1_phase2")


    if wa_deep or mai["wa"]:
        # The phase name stays "Phase 3 (WA deep)": the macOS app reads it from the log.
        phase3_errors = _run_l1_phase(wa_deep, "Phase 3 (WA deep)")
        errors.extend(phase3_errors)
        phases_run.append("l1_phase3_wa_deep")

    elapsed = time.time() - t_start






    _speakers_girati = L1_SCRIPTS_SPEAKERS if "plaud" in dep_scripts else {}
    girati = sum(
        len(s) for s in (pre_scripts, base_scripts, dep_scripts, wa_deep, _speakers_girati)
    )
    if errors:
        log.error(
            "\n=== L1 INCOMPLETE — %d/%d sources OK in %.1fs, dead: %s ===",
            girati - len(errors),
            girati,
            elapsed,
            ", ".join(sorted(errors)),
        )
    else:
        log.info("\n=== L1 Complete — %d/%d sources in %.1fs ===", girati, girati, elapsed)

    if profile:
        log.info(f"  [profile] Total L1: {elapsed:.1f}s")



    _scrivi_stato(
        L1_ESITO_FILE,
        {
            "quando": datetime.now(UTC).isoformat(),
            "fasi": phases_run,
            "fonti_non_chiuse": sorted(errors),
            "filtro": sorted(sources) if sources else None,
        },
    )

    return {
        "phases_run": phases_run,
        "errors": errors,
        "filtro": sorted(sources) if sources else None,
        "elapsed": elapsed,
        "l1_aggiornato": True,
        "fasi_fuori_elenco": fuori_elenco,
        "niente_scaricato": niente_scaricato,
    }





def _modo_da_argomenti(args, parser: argparse.ArgumentParser) -> str:
    ""
    scelti: list[tuple[str, str]] = []
    for modo in MODI:
        if getattr(args, modo, False):
            scelti.append((f"{FLAG_MODO[modo]}", modo))

    if not scelti:
        parser.error(
            "A command is required. The four, from the most complete to the lightest:\n"
            "  --all        the WHOLE chain, paid stages included (asks for consent)\n"
            "  --ingest     L1+L2+L3 free: rereads the sources already on disk\n"
            "  --rebuild    L2+L3 rebuilt from scratch, except search index and event log which\n"
            "               update (never L1, never L0, never paid)\n"
            "  --propagate  L2+L3 incremental: propagates the snapshot already on disk\n"
            "None of the four downloads L0: the download is tools/cross-source/xs-l0-refresh.py."
        )
    if len({m for _, m in scelti}) > 1:
        parser.error(
            "One command at a time: you asked for " + ", ".join(n for n, _ in scelti) + ". "
            "The four perimeters are mutually exclusive by construction."
        )
    return scelti[0][1]


def _guardia_flag_ignorati(args, modo: str, parser: argparse.ArgumentParser) -> None:
    ""












    if args.only and modo not in ("ingest", "tutto"):
        parser.error(
            f"--only filters the L1 sources, and {FLAG_MODO[modo]} does not launch L1: the filter would have "
            "no effect. What to do: --ingest --only <sources> (or --all --only ...)."
        )
    if getattr(args, "scarico_non_chiuso", None) and modo not in ("ingest", "tutto"):
        parser.error(
            f"--download-not-closed applies with --ingest or --all, after a download: {FLAG_MODO[modo]} is not a run."
        )
    if getattr(args, "riprendi_da", None):
        ids = [p.id for p in perimetro(modo)]
        if modo not in ("ingest", "tutto"):
            parser.error(f"--resume-from applies with --ingest or --all, not with {FLAG_MODO[modo]}.")
        if args.riprendi_da not in ids:
            parser.error(f"--resume-from {args.riprendi_da}: it is not a stage of {FLAG_MODO[modo]}.")
        if CATENA_PER_ID[args.riprendi_da].strato == "L1" or args.only:
            parser.error(
                "--resume-from restarts after L1: an L1 stopped halfway is redone whole with --ingest."
            )
    if getattr(args, "solo_stadio", None):
        passo_solo = CATENA_PER_ID.get(args.solo_stadio)
        if modo not in ("propaga", "ricostruisci", "tutto"):
            parser.error(
                f"--single-stage applies with --propagate, --rebuild or --all, not with {FLAG_MODO[modo]}."
            )
        if passo_solo is None or args.solo_stadio not in [p.id for p in perimetro(modo)]:
            parser.error(f"--single-stage {args.solo_stadio}: it is not a stage of {FLAG_MODO[modo]}.")
        if passo_solo.strato == "L1":
            parser.error(
                "--single-stage does not apply to L1: the L1 phases are reread with --ingest (--only <sources>)."
            )
        if passo_solo.tipo == "pagato" and (modo != "tutto" or not args.consenti_spesa):
            parser.error("--single-stage: a paid stage is launched only with --all --allow-spend.")
        if passo_solo.coi_modelli and modo != "tutto":
            parser.error("--single-stage: a model stage is launched only with --all.")
        if getattr(args, "riprendi_da", None) or args.only:
            parser.error("--single-stage does not combine with --resume-from or --only.")
    if getattr(args, "chiusi_da", None):

        if modo not in ("ingest", "tutto"):
            parser.error(f"--chiusi-da works with --ingest or --all, not with --{modo}.")
        if args.only or getattr(args, "solo_stadio", None) or getattr(args, "riprendi_da", None):
            parser.error("--chiusi-da cannot be combined with --only, --solo-stadio or --riprendi-da.")
        import esito_rilettura as _er

        if _er.leggi(Path(args.chiusi_da)) is None:
            parser.error(
                f"--chiusi-da {args.chiusi_da}: the outcome file cannot be read. Without it, the attempt rereads everything."
            )
    if getattr(args, "scadenza", None) and leggi_scadenza(args.scadenza) is None:
        parser.error(
            f"--scadenza {args.scadenza}: it is not a time (ISO 8601, e.g. 2026-12-04T13:20:00+01:00, or epoch seconds)."
        )
    if args.profile and modo not in ("ingest", "tutto"):
        parser.error(
            f"--profile measures the L1 phase timings, and {FLAG_MODO[modo]} does not launch L1. "
            "What to do: --ingest --profile."
        )
    if getattr(args, "whatsapp_extras", False) and modo not in ("ingest", "tutto"):
        parser.error(
            f"--whatsapp-extras runs an L1 phase, and {FLAG_MODO[modo]} does not launch L1. "
            "What to do: --ingest --whatsapp-extras (or --all --whatsapp-extras)."
        )
    if args.consenti_spesa and not any(p.tipo == "pagato" for p in perimetro(modo)):
        parser.error(
            f"--allow-spend authorizes the paid stages, and {FLAG_MODO[modo]} has none "
            "in its perimeter. What to do: --all --allow-spend (or drop the flag)."
        )


def main():


    _prendi_segnali_da_fuori()
    parser = argparse.ArgumentParser(
        description="SBK Smart Pipeline Orchestrator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
The four commands, from the most complete to the lightest:

  xs-pipeline-run.py --all         the WHOLE chain: L1 -> L2 -> the PAID
                                   stages -> knowledge extract -> RQ -> L3.
                                   Asks for spending consent; without a tty it
                                   requires --allow-spend and does not start.
  xs-pipeline-run.py --ingest      L1+L2+L3 free: rereads the sources
                                   already on disk. The paid ones stay out, and the
                                   plan NAMES them as excluded.
  xs-pipeline-run.py --rebuild     L2+L3 rebuilt from scratch: facts without incremental,
                                   cited people and fact index forced.
                                   The search index and the event log
                                   update, they are not thrown away.
  xs-pipeline-run.py --propagate   L2+L3 incremental (the lightest).
  ... --dry-run                    the plan without executing, PAID included.

⚠️ NONE of the four downloads L0: the download is the run
   tools/cross-source/xs-l0-refresh.py (--then-ingest for the full run), and
   these stay manual (you export or run them yourself): {a_mano}.
   What the pipeline guarantees is to REPORT how old L0 is.

The WhatsApp extras (documents and photos pulled out of the exported chats) are not set
up or tested by the author: they run only with --whatsapp-extras, never by default.

⚠️ --propagate and --rebuild do NOT reread the sources: if L1 is idle
   they rebuild an old snapshot — and now they say so to your face.

The cost of the paid stages is not written here: it is computed from the pending
documents at the time of the question. A figure in a help is false a month later.
        """.replace("{a_mano}", SORGENTI_A_MANO),
    )
    for modo in MODI:
        parser.add_argument(FLAG_MODO[modo], dest=modo, action="store_true", help=_AIUTO_MODI[modo])
        if FLAG_MODO[modo] != f"--{modo}":
            parser.add_argument(f"--{modo}", dest=modo, action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--dry-run", action="store_true", help="Show the plan without executing")
    parser.add_argument(
        "--allow-spend",
        dest="consenti_spesa",
        action="store_true",
        help=(
            "Authorize the paid stages of --all NON-interactively. "
            f"Equivalent: {VARIABILE_CONSENSO}=1. Needed because the pipeline also runs "
            "from launchd and the monitor, where an input() would block it forever"
        ),
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Debug logging")
    parser.add_argument(
        "--only",
        type=str,
        default=None,
        help="L1 sources to process, comma-separated (with --ingest / --all)",
    )
    parser.add_argument("--profile", action="store_true", help="Time per L1 phase")
    parser.add_argument(
        "--whatsapp-extras",
        action="store_true",
        help=(
            "With --ingest or --all: also run the WhatsApp extras that pull documents and photos "
            "out of the exported chats (wa-l1-extract-docs.py, wa-l1-extract-photos.py, local only). "
            "Not set up or tested by the author, so they are off unless you add this flag"
        ),
    )
    parser.add_argument(
        "--single-stage",
        dest="solo_stadio",
        default=None,
        metavar="STEP_ID",
        help=(
            "With --propagate, --rebuild or --all: a chain run with ONE single stage, with its chain "
            "arguments, its preconditions and the pipeline lock. The other stages are declared out. "
            "A paid stage only with --all --allow-spend"
        ),
    )
    parser.add_argument(
        "--download-not-closed",
        dest="scarico_non_chiuso",
        default=None,
        metavar="SOURCES",
        help=(
            "With --ingest or --all: the sources whose download did not close in the run, comma-separated (the "
            "run passes them, xs-l0-refresh.py). The free chain runs, the paid steps do not"
        ),
    )
    parser.add_argument(
        "--resume-from",
        dest="riprendi_da",
        default=None,
        metavar="STEP_ID",
        help=(
            "With --ingest or --all: restarts from this stage. L1 and the stages before it closed in the "
            "stopped run and are declared skipped (resumed). Only if nothing has been re-downloaded since"
        ),
    )
    parser.add_argument(
        "--chiusi-da",
        default=None,
        metavar="FILE",
        help=(
            "With --ingest or --all: the outcome file of the previous attempt (<modo>.esito.json). The stages that closed there "
            "are declared skipped (ripreso) and are not redone, only the broken branch is redone. The reading is skipped "
            "only if it had closed whole, otherwise the attempt re-reads it all. sb-full.py passes it from the second "
            "tentativo"
        ),
    )
    parser.add_argument(
        "--scadenza",
        default=None,
        metavar="ORA",
        help=(
            "The time (ISO 8601 or epoch seconds) by which the re-read must reach the brain. Every model "
            "stage takes the time left, minus the measured durations of the stages after it; if none is left, it resumes "
            "at the next run. sb-full.py passes it, start of the attempt plus the cap"
        ),
    )
    parser.add_argument(
        "--sentinels",
        dest="sentinelle",
        type=_sentinella,
        choices=("blocco", "ombra"),
        metavar="{block,shadow}",
        default="blocco",
        help=(
            "Mode of the four conio sentinels (registry, unknown, relation, "
            "organization) "
            "for knowledge-extract. Default `block`: they used to be born "
            "in `shadow` mode and the orchestrator never turned them on (they counted, they did not block). "
            "An environment variable SBK_REGISTRO/IGNOTO/RELAZIONE already set wins."
        ),
    )
    parser.add_argument(
        "--step",
        dest="solo",
        type=str,
        default=None,
        metavar="STEP_ID",
        help=(
            "Runs ONE single stage of the CHAIN under the memory guardian and timeout "
            "(test, 0.7 review v2). E.g.: --step rq_00_weights. "
            "The ids: xs-pipeline-run.py --step list"
        ),
    )
    parser.add_argument(
        "--step-args",
        dest="solo_args",
        metavar="ARGS",
        type=str,
        default="",
        help="Extra arguments for the --step step (single string, split on spaces)",
    )
    # Older Italian names, kept as hidden aliases (same destinations as the English flags).
    parser.add_argument("--consenti-spesa", dest="consenti_spesa", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--solo-stadio", dest="solo_stadio", help=argparse.SUPPRESS)
    parser.add_argument("--scarico-non-chiuso", dest="scarico_non_chiuso", help=argparse.SUPPRESS)
    parser.add_argument("--riprendi-da", dest="riprendi_da", help=argparse.SUPPRESS)
    parser.add_argument(
        "--sentinelle", dest="sentinelle", type=_sentinella, choices=("blocco", "ombra"), help=argparse.SUPPRESS
    )
    parser.add_argument("--solo", dest="solo", type=str, help=argparse.SUPPRESS)
    parser.add_argument("--solo-args", dest="solo_args", type=str, help=argparse.SUPPRESS)
    parser.add_argument(
        "--lettura-corta",
        default=None,
        metavar="FONTE",
        help=(
            "Only the reading of a source up to its table, after a download of an automatic check. "
            "No chain lock: exits 75 if a chain or the re-read is already running"
        ),
    )
    args = parser.parse_args()
    if args.lettura_corta:
        insieme = [m for m in MODI if getattr(args, m, False)]
        if insieme or args.only or args.solo_stadio or args.solo:
            parser.error("--lettura-corta goes on its own: no modes, --only, --solo-stadio or --solo")
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S"
        )
        sys.exit(lettura_corta(args.lettura_corta))




    for _var in (
        "SBK_REGISTRO",
        "SBK_IGNOTO",
        "SBK_RELAZIONE",
        "SBK_ORGANIZZAZIONE",
        "SBK_ARCHIVIO",
    ):
        os.environ.setdefault(_var, args.sentinelle)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    if riga_codice := copia_ferma.riga_del_diario():
        log.info("impostazioni · %s · %s", *riga_codice)





    if args.solo:
        if args.solo in ("list", "elenco"):
            for pz in CATENA:
                seg = " (paid)" if pz.tipo == "pagato" else (f" {MARCA_MODELLI}" if pz.coi_modelli else "")
                print(f"  {pz.id:24s} {pz.nome}{seg}")
            return
        passo = next((pz for pz in CATENA if pz.id == args.solo), None)
        if passo is None:
            log.error("--step %s: unknown id (list: --step list)", args.solo)
            sys.exit(2)
        script = SCRIPTS.get(passo.id)
        if script is None or not script.exists():
            log.error("--step %s: stage without a direct executable script", args.solo)
            sys.exit(2)
        if passo.tipo == "pagato" and not args.consenti_spesa:
            log.error(
                "--step %s is a PAID stage: needs an explicit --allow-spend",
                args.solo,
            )
            sys.exit(2)
        extra = args.solo_args.split() if args.solo_args else []
        if passo.tipo == TIPO_MODELLI:



            vietati = [a for a in extra if a in ("--batch-api", "--batch")]
            if vietati:
                log.error(
                    "--solo %s: %s is the API-key route, archived since 1/12/2026. The chain launches "
                    "the model stages only on the subscriptions (%s).",
                    args.solo,
                    " ".join(vietati),
                    OPZIONE_ABBONAMENTO,
                )
                sys.exit(2)
            if OPZIONE_ABBONAMENTO not in extra:
                extra = [OPZIONE_ABBONAMENTO, *extra]
        if not acquire_pid_lock("pipeline-run", logger=log):
            log.error(
                "=== Test not started: another pipeline run holds the lock (exit %d) ===",
                EXIT_LOCK_ATTIVO,
            )
            sys.exit(EXIT_LOCK_ATTIVO)
        log.info("── GUARDED TEST: %s (%s) ──", passo.nome, script.name)
        ok = run_script(passo.nome, script, extra)
        log.info("── outcome: %s ──", "OK" if ok else "FAILED")
        sys.exit(0 if ok else 1)

    modo = _modo_da_argomenti(args, parser)
    _guardia_flag_ignorati(args, modo, parser)
    if getattr(args, "whatsapp_extras", False):
        STADI_A_RICHIESTA_ACCESI.add("l1_phase3_wa_deep")






    consenso = False
    if not args.dry_run:
        blocchi, _ = precondizioni(modo)
        if "chiave_api" in blocchi:
            log.error("⛔ Not starting: %s", blocchi["chiave_api"])
            sys.exit(EXIT_FALLITO)
        if not coda_dei_falliti_leggibile():
            log.error(
                "⛔ Not starting: the failure queue is not readable, so the outcome of this "
                "run would not be verifiable. What to do: "
                "uv run python tools/util/sb-pipeline-ctl.py status"
            )
            sys.exit(EXIT_FALLITO)

    if modo == "tutto" and not args.dry_run:
        passi_paid = [p.id for p in CATENA if p.tipo == "pagato"]
        consenso = consenso_spesa(passi_paid, consenti_flag=args.consenti_spesa)
        if not consenso and not sys.stdin.isatty():
            log.error(
                "⛔ --all includes %d paid stages and this run is not interactive: "
                "I cannot ask for consent, and a default that spends does not exist.\n"
                "   Two honest options:\n"
                "     1) add --allow-spend (or export %s=1) to authorize;\n"
                "     2) use --ingest to declare that you accept a FREE run, "
                "with the paid stages named as excluded.",
                len(passi_paid),
                VARIABILE_CONSENSO,
            )
            sys.exit(EXIT_FALLITO)
        if not consenso:
            log.warning(
                "⚠️  Spending NOT authorized: the paid stages will be declared skipped "
                "and the run will close INCOMPLETE (exit %d). The rest of the chain runs anyway.",
                EXIT_INCOMPLETO,
            )

    if not args.dry_run and not os.environ.get("SBK_RUN_ID"):
        import un_run_alla_volta

        giro = os.environ.get("SBK_GIRO_PID", "")
        chi = un_run_alla_volta.chi_gira(
            locks=("l0-refresh",),
            salta=frozenset({int(giro)}) if giro.isdigit() else frozenset(),
        )
        if chi:
            log.error(
                "=== Not started: %s is already running — one run at a time (lock held), retry when it "
                "finishes (exit %d) ===",
                ", ".join(chi),
                EXIT_LOCK_ATTIVO,
            )
            sys.exit(EXIT_LOCK_ATTIVO)
    if not args.dry_run and not acquire_pid_lock("pipeline-run", logger=log):




        log.error(
            "=== Not started: lock active — another pipeline run is going ===\n"
            "  It is not a success and it is not a failure: it is «retry» (exit %d).\n"
            "  What to do: uv run python tools/util/sb-pipeline-ctl.py status",
            EXIT_LOCK_ATTIVO,
        )
        sys.exit(EXIT_LOCK_ATTIVO)


    diario = None
    if not args.dry_run:
        import un_run_alla_volta as _diario_run

        diario = _diario_run.diario_inizio("rilettura")




    global _LOG_DEL_RUN
    ambiente_prima = {v: os.environ.get(v) for v in ("SBK_CODA_RUN", "SBK_PASSO_LOG")}
    if not args.dry_run:
        run_dir, run_id = os.environ.get("SBK_RUN_DIR"), os.environ.get("SBK_RUN_ID")
        _LOG_DEL_RUN = os.environ.pop("SBK_PASSO_LOG", "") or (
            str(Path(run_dir) / f"{run_id}.log") if run_dir and run_id else ""
        )
        os.environ["SBK_CODA_RUN"] = (
            run_id or f"pipeline-{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}"
        )
    try:
        codice = _main_inner(args, modo=modo, consenso=consenso)
    finally:
        if not args.dry_run:
            release_pid_lock("pipeline-run")
            _LOG_DEL_RUN = ""
            for variabile, valore in ambiente_prima.items():
                if valore is None:
                    os.environ.pop(variabile, None)
                else:
                    os.environ[variabile] = valore
    if diario:
        _diario_run.diario_fine(diario, codice)
    sys.exit(codice)


def _main_inner(args, *, modo: str, consenso: bool) -> int:
    ""








    t_inizio_iso = datetime.now(UTC).isoformat()

    global _MODO_DEL_RUN  # noqa: PLW0603
    _MODO_DEL_RUN = modo
    avvisi_iniziali: list[str] = []
    stadi_l1: list[str] = []

    fonti_l1_ferme: list[str] = []
    filtro_l1: list[str] | None = None
    fasi_fuori_elenco: list[str] = []
    niente_scaricato = False
    scarico_ko = [
        s.strip() for s in (getattr(args, "scarico_non_chiuso", None) or "").split(",") if s.strip()
    ]
    if scarico_ko:
        log.warning(
            "⚠️  Download not closed in the run: %s. The free chain runs, the paid steps do not.",
            ", ".join(scarico_ko),
        )


    chiusi_da, l1_chiusa = chiusi_del_tentativo_prima(getattr(args, "chiusi_da", None), modo)
    if modo in ("ingest", "tutto"):


        avvisi_iniziali.extend(_stampa_eta_l0())
        if getattr(args, "solo_stadio", None):
            log.info("\n=== Single-stage run %s: L1 is not reread ===", args.solo_stadio)
        elif getattr(args, "riprendi_da", None):
            log.info(
                "\n=== Resume from %s: L1 closed in the stopped run, not reread ===",
                args.riprendi_da,
            )
        elif l1_chiusa:
            log.info(
                "\n=== New attempt: the L1 closed in the previous attempt, it is not re-read; "
                "si rifanno %s ===",
                "the stages that had not closed",
            )

            fonti_l1_ferme = letture_ferme_del_tentativo_prima(getattr(args, "chiusi_da", None))
        else:
            only_sources = [s.strip() for s in args.only.split(",")] if args.only else None
            l1 = run_l1_pipeline(
                sources=only_sources,
                dry_run=args.dry_run,
                profile=args.profile,
                whatsapp_extras="l1_phase3_wa_deep" in STADI_A_RICHIESTA_ACCESI,
            )
            stadi_l1 = list(l1.get("phases_run") or [])
            fonti_l1_ferme = list(l1.get("errors") or [])
            filtro_l1 = only_sources
            fasi_fuori_elenco = list(l1.get("fasi_fuori_elenco") or [])
            niente_scaricato = bool(l1.get("niente_scaricato"))
        if args.dry_run:
            stadi_l1 = [
                f
                for f in (
                    "l1_personio",
                    "l1_personio_assenze",
                    "l1_phase1",
                    "l1_speaker_analysis",
                    "l1_phase2",
                    *(
                        ["l1_phase3_wa_deep"]
                        if "l1_phase3_wa_deep" in STADI_A_RICHIESTA_ACCESI
                        else []
                    ),
                )
                if f not in fasi_fuori_elenco
            ]

    result = run_pipeline(
        mode=modo,
        dry_run=args.dry_run,
        l1_gia_girato=modo in ("ingest", "tutto"),
        consenso_paid=consenso,
        t_inizio_iso=t_inizio_iso,
        stadi_gia_eseguiti=stadi_l1,
        avvisi_iniziali=avvisi_iniziali,
        riprendi_da=getattr(args, "riprendi_da", None),
        solo_stadio=getattr(args, "solo_stadio", None),
        fonti_non_chiuse=fonti_l1_ferme,
        lettura_filtrata=filtro_l1,
        scarico_non_chiuso=scarico_ko,
        fasi_fuori_elenco=fasi_fuori_elenco,
        niente_scaricato=niente_scaricato,
        chiusi_da=chiusi_da,
        scadenza=leggi_scadenza(getattr(args, "scadenza", None)),
    )

    if args.dry_run:
        log.info("\n=== %s ===", result.get("intestazione", "DRY RUN"))
        return 0






    _closure_check()





    _allarme_silenzio_kb()

    codice = int(result.get("exit_code", EXIT_FALLITO if result.get("errors") else 0))


    try:
        result["livelli"] = livelli_della_rilettura(
            result.get("esito_stadi") or [],
            dal=datetime.fromisoformat(t_inizio_iso).timestamp(),
        )

    except Exception as e:  # noqa: BLE001
        log.warning("  per-level proof not computed: %s", e)
    scrivi_esito_rilettura(
        result, modo=modo, codice=codice, inizio=t_inizio_iso, log_del_run=_LOG_DEL_RUN
    )
    log.info("Outcome: %s (exit %d)", result.get("intestazione", "?"), codice)
    return codice


if __name__ == "__main__":



    copia_ferma.rilancia(
        __file__, sys.argv[1:], a_secco=(*copia_ferma.A_SECCO, "elenco", "list", "--lettura-corta")
    )
    main()

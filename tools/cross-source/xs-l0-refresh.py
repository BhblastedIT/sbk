#!/usr/bin/env python3
"""L0 refresh: downloads every connected source in the registry (tools/sorgenti.py) one after the other, with a
diary per run that a later run resumes from; --dry-run prints the plan, --check only checks that every live source
is in the plan, --then-ingest runs the ingest afterwards. When enabled_sources (sbk.config.json) is set, only the
sources it lists are planned; empty = every source.
"""


from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import dati_propri  # noqa: E402
import esito_rilettura as ER  # noqa: E402
import sorgenti  # noqa: E402

from sbk_config import DATA_ROOT, ENABLED_SOURCES, source_enabled, source_listed  # noqa: E402



if str(ROOT / "tools" / "secondbrain") not in sys.path:
    sys.path.append(str(ROOT / "tools" / "secondbrain"))
import copia_ferma  # noqa: E402
from sb_lingua import F


PY = copia_ferma.py_del_run()


@dataclass(frozen=True)
class Passo:
    sorgente: str
    nome: str
    args: tuple[str, ...]
    timeout_s: int = 3600


    corsia: str = "base"




CORSIE: tuple[str, ...] = ("base", "drive", "slack", "clickup")








PASSI_DA_COLLEGARE: tuple[Passo, ...] = (
)


def _collegati(passi: tuple[Passo, ...]) -> tuple[Passo, ...]:
    ""
    return tuple(
        p
        for p in passi
        if getattr(sorgenti.SORGENTI.get(p.sorgente), "natura", "da_costruire") != "da_costruire"
    )



SCARICO_POSTA: tuple[str, ...] = ("tools/email/em-l0-download.py", "--all")






PIANO: tuple[Passo, ...] = (



    Passo("calendar", "calendar", ("tools/calendar/ca-l0-download.py",)),
    # every mailbox you signed in with tools/email/em-l0-auth.py <label>
    Passo("email", "email", SCARICO_POSTA, 4 * 3600),

    Passo("email", "email-allegati", ("tools/email/em-l0-allegati.py",), 3 * 3600),
    # every mailbox you signed in with tools/microsoft365/ms-l0-auth.py --account <label>
    # and listed in microsoft365.accounts (sbk.config.json)
    Passo(
        "microsoft365", "microsoft365", ("tools/microsoft365/ms-l0-download.py", "--all"), 4 * 3600
    ),
    # every account in imap_caldav.accounts (sbk.config.json)
    Passo("imap-caldav", "imap-caldav", ("tools/imap-caldav/ic-l0-download.py",), 4 * 3600),
    # every label in teams.accounts, signed in with tools/teams/tm-l0-auth.py --account <label>
    Passo("teams", "teams", ("tools/teams/tm-l0-download.py", "--all"), 2 * 3600),
    # every label in contacts.google_accounts; none listed = nothing to do (exit 0). The exports
    # you make are imported by hand with tools/contacts/ct-l0-import.py
    Passo("contacts", "contacts-google", ("tools/contacts/ct-l0-download.py", "--all"), 1800),
    Passo("slack", "slack-index", ("tools/slack/sl-l0-channel-index.py",), corsia="slack"),
    Passo(
        "slack",
        "slack-canali",
        ("tools/slack/sl-l0-download.py", "--refresh-channels"),
        4 * 3600,
        corsia="slack",
    ),
    Passo("slack", "slack-dm", ("tools/slack/sl-l0-download-dm.py",), corsia="slack"),
    Passo(
        "attio",
        "attio",
        ("tools/attio/at-l0-download.py", "--workspace", "tutti", "--retry-stubs"),
        2 * 3600,
        corsia="slack",
    ),




    Passo(
        "attio",
        "attio-audio",
        (
            "tools/attio/at-l0-download.py",
            "--workspace",
            "tutti",
            "--only",
            "audio",
            "--fino-a",
            "9000",
        ),
        3 * 3600,
        corsia="slack",
    ),
    Passo("hubspot", "hubspot", ("tools/hubspot/hs-l0-download.py",), 2 * 3600),
    # a run that reaches pipedrive.max_requests_per_run stops and the next run continues
    Passo("pipedrive", "pipedrive", ("tools/pipedrive/pd-l0-download.py", "--quiet"), 1800),
    Passo(
        "clickup",
        "clickup",
        ("tools/clickup/cu-l0-backup.py", "--team", "tutti", "--incremental"),
        8 * 3600,
        corsia="clickup",
    ),
    Passo("personio", "personio", ("tools/personio/pe-l0-download.py",), corsia="slack"),


    Passo(
        "whoop", "whoop", ("tools/whoop/wp-l0-download.py", "--days", "30"), 1800, corsia="slack"
    ),


    Passo(
        "plaud", "plaud", ("tools/plaud/pl-l0-download.py", "--direct"), 2 * 3600, corsia="slack"
    ),
    Passo("atlassian", "atlassian", ("tools/atlassian/as-l0-download.py", "--quiet"), 1800),
    Passo("linear", "linear", ("tools/linear/ln-l0-download.py", "--quiet"), 1800),


    Passo("zoom", "zoom", ("tools/zoom/zm-l0-download.py",), 2 * 3600),
    Passo("fireflies", "fireflies", ("tools/fireflies/ff-l0-download.py",), 2 * 3600),
    Passo("fathom", "fathom", ("tools/fathom/fa-l0-download.py",), 2 * 3600),
    # the API route (personal key, Business plan); the free plan's CSV export is imported by hand
    Passo("granola", "granola", ("tools/granola/gr-l0-download.py",), 2 * 3600),


    Passo("plaud", "plaud-note", ("tools/plaud/pl_note_owner.py",), 1800, corsia="slack"),
    Passo("plaud", "plaud-riassunti", ("tools/plaud/pl_riassunti.py",), 1800, corsia="slack"),
    Passo(
        "tactiq",
        "tactiq",
        ("tools/tactiq/tq-l0-download.py", "--direct"),
        2 * 3600,
        corsia="slack",
    ),


    Passo("docusign", "docusign", ("tools/docusign/ds-l0-api.py", "--incremental"), corsia="slack"),

    Passo("docusign", "docusign-pdf", ("tools/docusign/ds-l0-pdf.py",), 2 * 3600, corsia="slack"),
    # repositories (repos.json, read by the inventory L1), collaborators, issues, PRs and
    # reviews; folders and README too when github.trees is true in sbk.config.json
    Passo("github", "inv-github", ("tools/github/gh-l0-download.py",), 1800, corsia="slack"),
    Passo("gsc", "inv-gsc", ("tools/gsc/gs-l0-inventory.py",), 1800),
    Passo("analytics", "inv-analytics", ("tools/analytics/ga-l0-inventory.py",), 1800),




    Passo("voicememos", "memo-trascrivi", ("tools/voice-memos/vm-l0-transcribe.py",), 2 * 3600),



    Passo(
        "gdrive",
        "gdrive",
        ("tools/gdrive/gd-l0-download.py", "--mode", "full-sync", "--days", "0"),
        8 * 3600,
        corsia="drive",
    ),
)


# Downloads that read a login session of an app or a browser on this Mac. They are planned and
# run only when the source is written in enabled_sources (sbk.config.json): an empty list does
# not switch them on. The text says exactly what each one reads.
SESSIONE: dict[str, str] = {
    "plaud": "reads the session token of the Plaud desktop app on this Mac "
    "(tools/plaud/pl_auth_refresh.py; a copy in <data root>/secrets/plaud-wt.json)",
    "tactiq": "reads the Tactiq refresh token from Chrome's storage for app.tactiq.io "
    "(Chrome IndexedDB; a copy in the Keychain entry sbk-tactiq/refresh-token)",
}


def solo_se_elencate(piano: list[Passo]) -> tuple[list[Passo], list[str]]:
    """Drop the session-based downloads whose source is not in enabled_sources."""
    fuori = sorted(
        {p.sorgente for p in piano if p.sorgente in SESSIONE and not source_listed(p.sorgente)}
    )
    return [p for p in piano if p.sorgente not in fuori], fuori


def solo_abilitate(piano: list[Passo]) -> tuple[list[Passo], list[str]]:
    """When enabled_sources is set, drop the downloads of the sources it does not list.

    An empty or missing enabled_sources keeps every download (as before the field was read),
    except the session-based ones, which solo_se_elencate() handles.
    """
    if not ENABLED_SOURCES:
        return piano, []
    fuori = sorted({p.sorgente for p in piano if not source_enabled(p.sorgente)})
    return [p for p in piano if p.sorgente not in fuori], fuori


def _con_i_collegati(piano: tuple[Passo, ...]) -> tuple[Passo, ...]:
    ""


    i = next((i for i, p in enumerate(piano) if p.sorgente == _COLLEGATI_PRIMA_DI), len(piano))
    return (*piano[:i], *_collegati(PASSI_DA_COLLEGARE), *piano[i:])



_COLLEGATI_PRIMA_DI = "gdrive"



PIANO = _con_i_collegati(PIANO)


MANUALI: dict[str, str] = {
    "whatsapp": "L0 = chat exports you make on the phone (imported by wa-l0l3-full.py, or wa-l0-import-history.py for a bulk text export)",
    "voicememos": "L0 = the copy is made by the index run of the Audio zone (tools/audio/au_memo_sistema.py) in "
    "voice-memos/sistema/ when whoever launches it has full disk access (TCC); otherwise the manual copy remains "
    "of the .m4a files in voice-memos/",
    "linkedin": "no bulk automation (rate-limit / ToS risk): manual export only",
    "ai-history": "on request: you run ai-l0-claude-code.py and import your AI chat exports; "
    "the identity step that calls a model needs your --yes, so it never runs in the full run",
    "databases": "on request: it runs the queries you declared in sbk.config.json against your own "
    "database; run db-l0-download.py (then db-l1-enrich.py) when you want it read",
    "telegram": "L0 = the data export you make in Telegram Desktop (Machine-readable JSON), imported "
    "by tg-l0-import.py <export folder>; nothing to download",
}




ARGOMENTI_DELLA_FINESTRA: tuple[str, ...] = ("--days", "--giorni", "--finestra-thread")


def _partenza_nello_script(script: Path) -> tuple[int | None, str]:
    ""


    import ast

    try:
        albero = ast.parse(script.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return None, ""
    costanti = {
        t.id: n.value.value
        for n in albero.body
        if isinstance(n, ast.Assign | ast.AnnAssign)
        and isinstance(n.value, ast.Constant)
        and isinstance(n.value.value, int)
        for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
        if isinstance(t, ast.Name)
    }
    for nodo in ast.walk(albero):
        if not (
            isinstance(nodo, ast.Call)
            and isinstance(nodo.func, ast.Attribute)
            and nodo.func.attr == "add_argument"
            and nodo.args
            and isinstance(nodo.args[0], ast.Constant)
            and nodo.args[0].value in ARGOMENTI_DELLA_FINESTRA
        ):
            continue
        for k in nodo.keywords:
            if k.arg != "default":
                continue
            if isinstance(k.value, ast.Constant) and isinstance(k.value.value, int):
                return k.value.value, f"{nodo.args[0].value} as the starting value in the script"
            if isinstance(k.value, ast.Name) and k.value.id in costanti:
                return costanti[k.value.id], f"{nodo.args[0].value} as the starting value in the script"
    return None, ""


def finestra_del_passo(passo: Passo) -> tuple[int | None, str]:
    ""

    args = list(passo.args)
    for i, a in enumerate(args):
        for arg in ARGOMENTI_DELLA_FINESTRA:
            valore = args[i + 1] if a == arg and i + 1 < len(args) else None
            if a.startswith(arg + "="):
                valore = a.split("=", 1)[1]
            if valore is not None:
                try:
                    return int(valore), f"{arg} {valore} nel PIANO"
                except ValueError:
                    return None, f"{arg} {valore!r} in the PIANO, not a number"
    if not args:
        return None, ""
    return _partenza_nello_script(ROOT / args[0])


def finestre_fuori_dal_piano(piano=None, registro=None) -> list[str]:
    ""



    piano = PIANO if piano is None else piano
    registro = sorgenti.SORGENTI if registro is None else registro
    problemi: list[str] = []
    for sid, s in registro.items():
        giorni = sorgenti.finestra_giorni(s)
        if giorni is None or s.natura in ("chiusa", "da_costruire"):
            continue
        passi = [p for p in piano if p.sorgente == sid]
        con_finestra = [(p, *finestra_del_passo(p)) for p in passi]
        con_finestra = [(p, n, da) for p, n, da in con_finestra if n is not None or da]
        if not con_finestra:
            problemi.append(
                f"{sid}: dichiara «finestra {giorni} giorni» ma nessun suo passo del PIANO dice una finestra "
                f"({', '.join(ARGOMENTI_DELLA_FINESTRA)})"
            )
        for p, n, da in con_finestra:
            if n != giorni:
                problemi.append(
                    f"{sid}: dichiara «finestra {giorni} giorni», il passo {p.nome} ne chiede {n} ({da})"
                )
    return problemi


def controlla_copertura() -> list[str]:
    ""
    nel_piano = {p.sorgente for p in PIANO}
    return sorted(
        sid
        for sid, s in sorgenti.SORGENTI.items()
        if s.natura in ("continua", "periodica", "a_richiesta", "spot")
        and sid not in nel_piano
        and sid not in MANUALI
    )





def corsie_in_piu(piano=None) -> dict[str, tuple[str, ...]]:
    ""



    fuori: dict[str, list[str]] = {}
    for p in PIANO if piano is None else piano:
        c = getattr(p, "corsia", "base") or "base"
        if c != "base":
            fuori.setdefault(c, []).append(p.nome)
    return {c: tuple(n) for c, n in fuori.items()}


def durate_misurate(*, lavorate: bool = True) -> dict[str, list[float]]:
    ""

    try:
        import stima_run


        return stima_run.durate_in_liste(lavorate=lavorate)
    except Exception:  # noqa: BLE001
        return {}


def tetto_del_passo(passo, durate: dict[str, list[float]] | None = None):
    ""





    import tetti

    if passo.sorgente == "gdrive":
        return tetti.Tetto(
            secondi=int(passo.timeout_s),
            da="soglia",
            misure=0,
            piu_lunga_s=None,
            base="the “Time per attempt” threshold in Settings",
        )
    return tetti.regola(
        int(passo.timeout_s),
        (durate or {}).get(f"l0:{passo.nome}", []),
        fino_a_s=tetti.fino_a(passo.args),
    )


def piano_in_vigore(piano=None, *, durate: dict[str, list[float]] | None = None) -> list:
    ""





    from dataclasses import replace

    import impostazioni_pipeline

    piano = impostazioni_pipeline.applica_al_piano(list(PIANO if piano is None else piano))
    durate = durate_misurate() if durate is None else durate
    return [replace(p, timeout_s=tetto_del_passo(p, durate).secondi) for p in piano]


def _durata(s: float) -> str:
    ""
    s = int(round(s))
    return f"{s // 3600} h {s % 3600 // 60:02d} min" if s >= 3600 else f"{s // 60} min"


def _sb_corsie():
    ""
    import importlib.util

    nome = "sb_corsie"
    corsie_mod = sys.modules.get(nome)
    if corsie_mod is None:
        spec = importlib.util.spec_from_file_location(
            nome, ROOT / "tools" / "secondbrain" / "sb_corsie.py"
        )
        corsie_mod = importlib.util.module_from_spec(spec)
        sys.modules[nome] = corsie_mod
        spec.loader.exec_module(corsie_mod)
    return corsie_mod


def piano_a_secco(piano: list, durate_tetti: dict, durate_stima: dict) -> list[str]:
    ""

    import statistics

    corsie_mod = _sb_corsie()

    righe = [f"{'passo':18} {'corsia':8} {'tetto':>12}  da dove viene"]
    for p in piano:
        t = tetto_del_passo(p, durate_tetti)
        righe.append(
            f"{p.nome:18} {getattr(p, 'corsia', 'base'):8} {_durata(t.secondi):>12}  {t.base}"
        )
    for sid, perche in MANUALI.items():
        righe.append(f"{'(a mano) ' + sid:28} outside the run: {perche}")

    for p in PASSI_DA_COLLEGARE:
        if p not in _collegati(PASSI_DA_COLLEGARE):
            righe.append(
                f"{'(da collegare) ' + p.nome:28} outside the run until the source is connected"
            )

    righe.append("")
    righe.append(f"{'corsia':8} {'passi':>5} {'somma stimata':>14}  nome a vista")
    base, extra = corsie_mod.corsie_del_piano(piano)
    somme: dict[str, float | None] = {}
    for c, passi in [("base", base), *extra.items()]:
        valori = []
        for p in passi:
            mis = durate_stima.get(f"l0:{p.nome}") or []
            valori.append(statistics.median(mis[-5:]) if mis else None)
        somma = (
            sum(v for v in valori if v is not None) if any(v is not None for v in valori) else None
        )
        somme[c] = somma
        manca = sum(1 for v in valori if v is None)
        nota = f" ({manca} steps without a measurement)" if manca and somma is not None else ""
        righe.append(
            f"{c:8} {len(passi):5d} {(_durata(somma) if somma is not None else 'nessuna misura'):>14}  "
            f"{corsie_mod.nome_vista(passi)}{nota}"
        )
    con_misura = {c: s for c, s in somme.items() if s is not None}
    if con_misura:
        lunga = max(con_misura, key=con_misura.__getitem__)
        righe.append(
            f"the longest lane: {lunga}, {_durata(con_misura[lunga])} (computed, not measured)"
        )
    for r in corsie_mod.controlla_corsie(piano, durate_stima):
        righe.append(f"controllo: {r}")
    return righe


def _cartella_di_default() -> Path:
    # The callers create it (mkdir parents=True).
    return (
        DATA_ROOT / "work" / "sbk" / "pipeline-fullrun" / f"{datetime.now():%Y-%m-%d}-l0-refresh"
    )


# Words of the run diary (esiti.tsv) and of the attempt header of a step log. Diaries and logs
# written before these English words used "INIZIO", "FINE", "tent.N", "── tentativo N",
# "solo L0" and "poi-ingest"/"poi-tutto": the readers (sb_ripresa, sb_errori, sb-app) accept both.
DIARIO_INIZIO = "START"
DIARIO_FINE = "END"
DIARIO_SOLO_L0 = "L0 only"
DIARIO_POI_INGEST = "then-ingest"
DIARIO_POI_TUTTO = "then-all"
# Status words of a diary row. Older diaries wrote FERMATO, INTERROTTO, NON PARTITO, "non partita" and
# "ripreso": the readers accept both (sb_ripresa SEGNI_*, sb_errori, sb-app).
DIARIO_FERMATO = "STOPPED"  # END row of a run stopped on request
DIARIO_INTERROTTO = "INTERRUPTED"  # an attempt cut off before its exit code
DIARIO_NON_PARTITO = "NOT STARTED"  # END row of a download that another process already holds
DIARIO_NON_PARTITA = "not started"  # a lane that could not start
DIARIO_RIPRESO = "resumed"  # a step closed in the run being resumed


def tentativo_campo(n: int) -> str:
    """The attempt field of a diary row: "attempt.N" ("tent.N" in older diaries)."""
    return f"attempt.{n}"


def tentativo_testa(n: int, comando: list[str]) -> str:
    """The line that opens one attempt in a step log: "── attempt N · dd/mm HH:MM:SS · <command>"."""
    return f"── attempt {n} · {datetime.now():%d/%m %H:%M:%S} · {' '.join(comando)}\n"


def _campo_del_diario(campo: object) -> str:
    ""


    testo = str(campo)
    if not any(c in testo for c in "\r\n\t"):
        return testo
    return copia_ferma.una_riga(testo)


def _esito(esiti: Path, *campi: object) -> None:
    with esiti.open("a", encoding="utf-8") as f:
        f.write(
            "\t".join([datetime.now().strftime("%d/%m %H:%M:%S"), *map(_campo_del_diario, campi)])
            + "\n"
        )





FONTE_DEL_PASSO: dict[str, str] = {
    "gdrive": "gdrive",
    "clickup": "",
}



PREFISSO_SALTATO = "saltato: "

RIGA_DIARIO_SALTATO = "saltato"
CAMPO_FINE_SALTATI = "saltati, si riprova al giro dopo: "


def file_conto(cartella: Path, nome: str) -> Path:
    ""
    return cartella / "lavoro" / f"{nome}.json"


def ambiente_del_passo(cartella: Path | None, nome: str) -> dict[str, str]:
    ""

    if cartella is None:
        return {}
    import conto_lavoro

    return {conto_lavoro.VARIABILE: str(file_conto(cartella, nome))}


def saltato_nel_log(log: Path, inizio: int) -> str:
    ""
    try:
        testo = log.read_bytes()[inizio:].decode("utf-8", errors="replace")
    except OSError:
        return ""
    righe = [r.strip() for r in testo.splitlines() if r.strip().startswith(PREFISSO_SALTATO)]
    return righe[-1].removeprefix(PREFISSO_SALTATO).strip() if righe else ""


def passi_saltati(esiti: Path) -> list[str]:
    ""
    try:
        righe = esiti.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    campi = [r.split("\t") for r in righe if r.strip()]
    inizi = [
        i for i, c in enumerate(campi) if len(c) > 1 and c[1].startswith((DIARIO_INIZIO, "INIZIO"))
    ]
    blocco = campi[inizi[-1] :] if inizi else campi
    return list(dict.fromkeys(c[1] for c in blocco if len(c) > 2 and c[2] == RIGA_DIARIO_SALTATO))


def campi_fine_saltati(esiti: Path) -> list[str]:
    ""
    saltati = passi_saltati(esiti)
    return [CAMPO_FINE_SALTATI + ", ".join(saltati)] if saltati else []





_FOTO_DEL_PASSO: dict[tuple[str, str], dict] = {}

_FILE_DI_PASSAGGIO = ("*.tmp", "*.parziale", "*.part", "*.lock", "*.in-arrivo")


def _sorgente_del_passo(nome: str):
    sid = next((p.sorgente for p in (*PIANO, *PASSI_DA_COLLEGARE) if p.nome == nome), "")
    return sorgenti.SORGENTI.get(sid)







_MESSI_DA_PARTE: dict[str, dict[str, str]] = {"calendar": {"events.parquet": "cancellati.parquet"}}


def prima_del_passo(cartella: Path, nome: str) -> None:
    ""

    try:
        s = _sorgente_del_passo(nome)
        if s is None or not s.dato_in:
            return
        import guardia_scritture as GS

        _FOTO_DEL_PASSO[(str(cartella), nome)] = GS.fotografa_scarico(
            DATA_ROOT / sorgenti.cartella_l0(s.id), s.dato_in, _FILE_DI_PASSAGGIO
        )

    except Exception:  # noqa: BLE001
        pass


def _guardia_dopo_il_passo(esiti: Path, nome: str, cartella: Path) -> None:
    ""



    prima = _FOTO_DEL_PASSO.pop((str(cartella), nome), None)
    if prima is None:
        return
    s = _sorgente_del_passo(nome)
    import guardia_scritture as GS

    dopo = GS.fotografa_scarico(
        DATA_ROOT / sorgenti.cartella_l0(s.id), s.dato_in, _FILE_DI_PASSAGGIO
    )
    for riga in GS.perdite_scarico(prima, dopo, _MESSI_DA_PARTE.get(s.id)):
        _esito(esiti, nome, "perdita", f"{s.id}: {riga}")
        print(f"⛔ {nome}: the data of {s.id} lost something, {riga}", file=sys.stderr)


def dopo_il_passo(esiti: Path, nome: str, cartella: Path, non_prima_di: float | None) -> None:
    ""


    try:
        import da_riprendere

        s = _sorgente_del_passo(nome)
        da_riprendere.dopo_il_passo(
            esiti,
            nome,
            FONTE_DEL_PASSO.get(nome, ""),
            file_conto=file_conto(cartella, nome),
            non_prima_di=non_prima_di,
            riscarico=s.riscarico if s is not None else "",
        )
    except Exception:  # noqa: BLE001
        pass
    try:
        _guardia_dopo_il_passo(esiti, nome, cartella)
    except Exception:  # noqa: BLE001
        pass


def _lancia(
    cmd: list[str],
    f,
    timeout_s: int,
    *,
    ambiente: dict[str, str] | None = None,
) -> int:
    ""






    proc = subprocess.Popen(
        cmd,
        cwd=ROOT,
        stdout=f,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env={
            **os.environ,
            "SBK_PASSO_LOG": str(getattr(f, "name", "")),
            **(ambiente or {}),
        },
    )
    try:
        return proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            try:
                proc.wait(timeout=60)
                break
            except subprocess.TimeoutExpired:
                continue
        return 124









def _ingest_chiuso(log: Path, inizio: int, non_prima_di: float | None = None) -> bool:
    ""
    return ER.ingest_chiuso(log, inizio, non_prima_di=non_prima_di)


def fonti_non_chiuse(log: Path, inizio: int, non_prima_di: float | None = None) -> str:
    ""

    return ER.fonti_non_chiuse(log, inizio, non_prima_di=non_prima_di)



_RE_FONTI_NON_CHIUSE = ER._RE_FONTI_NON_CHIUSE


def _con_ripresa(cmd: list[str], stadio: str) -> list[str]:
    ""
    fuori = {i for i, x in enumerate(cmd) if x == "--riprendi-da"}
    fuori |= {i + 1 for i in fuori}
    return [x for i, x in enumerate(cmd) if i not in fuori] + ["--riprendi-da", stadio]


def _senza_ripresa(cmd: list[str]) -> list[str]:
    ""
    fuori = {i for i, x in enumerate(cmd) if x in ("--riprendi-da", "--chiusi-da")}
    fuori |= {i + 1 for i in fuori}
    return [x for i, x in enumerate(cmd) if i not in fuori]


def _sa_chiusi_da(cmd: list[str]) -> bool:
    ""
    script = next((Path(x) for x in cmd if x.endswith("xs-pipeline-run.py")), None)
    if script is None:
        return False
    if not script.is_absolute():
        script = ROOT / script
    try:
        return "--chiusi-da" in script.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def _precondizione_falsa(log: Path, inizio: int, non_prima_di: float | None = None) -> str:
    ""




    return ER.precondizione_falsa(log, inizio, non_prima_di=non_prima_di)


def esegui(
    nome: str,
    cmd: list[str],
    timeout_s: int,
    cartella: Path,
    rc_ok: tuple[int, ...] = (0,),
    riprendi: Callable[[Path], str | None] | None = None,
) -> bool:
    ""








    log = cartella / "log" / f"{nome}.log"
    esiti = cartella / "esiti.tsv"


    rilettura = 2 in rc_ok
    ambiente = (
        {"SBK_ESITO_FILE": str(ER.percorso_accanto(log))}
        if rilettura
        else ambiente_del_passo(cartella, nome)
    )
    inizio_passo = time.time()
    if not rilettura:
        prima_del_passo(cartella, nome)
    try:
        return _tentativi(nome, cmd, timeout_s, log, esiti, rc_ok, riprendi, ambiente)
    finally:

        if not rilettura:
            dopo_il_passo(esiti, nome, cartella, inizio_passo)


def _tentativi(
    nome: str,
    cmd: list[str],
    timeout_s: int,
    log: Path,
    esiti: Path,
    rc_ok: tuple[int, ...],
    riprendi: Callable[[Path], str | None] | None,
    ambiente: dict[str, str],
) -> bool:
    ""






    rilettura = 2 in rc_ok
    esito = None
    copia_prima = log.with_name(f"{nome}.chiusi-da.json")
    for tentativo in (1, 2, 3):
        comando = cmd
        if (
            rilettura
            and tentativo > 1
            and esito is not None
            and esito.dal_file
            and _sa_chiusi_da(cmd)
        ):
            ER.scrivi(copia_prima, esito)
            comando = _senza_ripresa(cmd) + ["--chiusi-da", str(copia_prima)]
            _esito(esiti, nome, "resume", f"{tentativo_campo(tentativo)} from the broken branches")
        elif riprendi and tentativo > 1:
            try:
                stadio = riprendi(log)

            except Exception as e:  # noqa: BLE001
                stadio = None
                _esito(esiti, nome, "resume not computed", f"{type(e).__name__}: {e}")
            if stadio:
                comando = _con_ripresa(cmd, stadio)
                _esito(esiti, nome, "resume", f"{tentativo_campo(tentativo)} from {stadio}")
        t0 = time.time()
        inizio = log.stat().st_size if log.exists() else 0
        with log.open("a", encoding="utf-8") as f:
            f.write(tentativo_testa(tentativo, comando))
            f.flush()
            rc = _lancia(comando, f, timeout_s, ambiente=ambiente)
        nota = ""
        if rc == 2 and 2 in rc_ok and not _ingest_chiuso(log, inizio, non_prima_di=t0):
            nota = "rc 2 but the outcome is not only warnings (stages vanished or serious skips)"
        colonna: tuple[str, ...] = ()
        if rilettura:
            esito = ER.del_tentativo(log, inizio, non_prima_di=t0)
            colonna = (ER.colonna(esito),)
        _esito(
            esiti,
            nome,
            tentativo_campo(tentativo),
            f"rc={rc}",
            f"{int(time.time() - t0)}s",
            nota,
            *colonna,
        )
        if rc in rc_ok and not nota:
            if rc == 2 and (ferme := fonti_non_chiuse(log, inizio, non_prima_di=t0)):
                _esito(esiti, nome, "sources not closed", ferme)
            return True
        if rc == 75 and (perche := saltato_nel_log(log, inizio)):



            _esito(esiti, nome, RIGA_DIARIO_SALTATO, perche)
            return True
        if rc == 2 and (fermo := _precondizione_falsa(log, inizio, non_prima_di=t0)):
            _esito(
                esiti,
                nome,
                f"NOT CLOSED AFTER {tentativo} ATTEMPT{'' if tentativo == 1 else 'S'}",
                f"false precondition on {fermo}, not retrying: the fix is in the log",
            )
            return False
        if rilettura and esito is not None and esito.solo_cancello:


            _esito(
                esiti,
                nome,
                f"NOT CLOSED AFTER {tentativo} ATTEMPT{'' if tentativo == 1 else 'S'}",
                "cancello chiuso, prima non ha chiuso tutto: non si riprova",
            )
            return False
        if tentativo < 3:
            time.sleep(120 if rc == 75 else 60)
    _esito(esiti, nome, "NOT CLOSED AFTER 3 ATTEMPTS")
    return False




TETTO_RILETTURA_S = 24 * 3600


def ripresa_della_rilettura(modo: str) -> Callable[[Path], str | None]:
    ""




    import importlib.util

    def _carica(nome: str, percorso: Path):
        spec = importlib.util.spec_from_file_location(nome, percorso)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nome] = mod
        spec.loader.exec_module(mod)
        return mod

    orchestratore = ROOT / "tools" / "cross-source" / "xs-pipeline-run.py"

    def _stadio(log: Path) -> str | None:
        ripresa = sys.modules.get("sb_ripresa") or _carica(
            "sb_ripresa", ROOT / "tools" / "secondbrain" / "sb_ripresa.py"
        )
        if not ripresa.orchestratore_sa_riprendere(orchestratore):
            return None
        xpr = _carica("xs_pipeline_run_per_la_ripresa", orchestratore)
        catena = [(p.id, p.nome) for p in xpr.perimetro(modo) if p.strato != "L1"]
        return ripresa.punto_di_ripresa(log, catena)

    return _stadio


# The brain copies (tars of <data root>/knowledge) live under the data root, next to the other
# KB tars that tools/util/sb-kb-ripara.py reads.
COPIE_KB = DATA_ROOT / "backups-knowledge"
COPIE_DEL_CERVELLO = COPIE_KB



SUFFISSO_ELENCO = ".elenco.tsv.gz"


ULTIMA_COPIA: Path | None = None


def elenco_del_cervello(radice: Path) -> bytes:
    ""

    righe: list[str] = []
    base = radice.parent
    for cartella, _dirs, files in os.walk(radice):
        for nome in files:
            p = os.path.join(cartella, nome)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            righe.append(f"{os.path.relpath(p, base)}\t{st.st_size}\t{st.st_mtime_ns}")
    righe.sort()
    return ("\n".join(righe) + "\n").encode("utf-8")


def elenco_della_copia(tar: Path) -> Path:
    return tar.with_name(tar.name + SUFFISSO_ELENCO)


def leggi_elenco(tar: Path) -> bytes | None:
    ""
    import gzip

    try:
        return gzip.decompress(elenco_della_copia(tar).read_bytes())
    except (OSError, EOFError, ValueError):
        return None


def copia_uguale(elenco: bytes, copie: Path | None = None) -> Path | None:
    ""
    copie = copie or COPIE_DEL_CERVELLO
    tar = [t for t in copie.glob("knowledge-*.tar.gz")] if copie.exists() else []
    if not tar:
        return None
    ultima = max(tar, key=lambda p: p.stat().st_mtime)
    return ultima if leggi_elenco(ultima) == elenco else None


def _scrivi_elenco(tar: Path, elenco: bytes) -> bool:
    ""

    import gzip

    dest = elenco_della_copia(tar)
    parziale = dest.with_name(dest.name + ".parziale")
    try:
        parziale.write_bytes(gzip.compress(elenco))
        os.replace(parziale, dest)
        return True
    except OSError:
        return False


def knowledge_da_proteggere() -> bool:
    """True if <data root>/knowledge holds at least one file (a store to protect)."""
    kb = DATA_ROOT / "knowledge"
    try:
        return kb.is_dir() and any(p.is_file() for p in kb.rglob("*"))
    except OSError:
        return True


def backup_kb(cartella: Path) -> bool:
    """Tar <data root>/knowledge into <data root>/backups-knowledge before the re-read.

    A missing or empty knowledge folder (a new install) is nothing to protect: no tar,
    True. A failed or interrupted copy never leaves its .parziale file behind.
    """
    global ULTIMA_COPIA
    ULTIMA_COPIA = None
    esiti = cartella / "esiti.tsv"
    if not knowledge_da_proteggere():
        _esito(esiti, "backup-kb", "rc=0", "nothing to protect: no knowledge store yet")
        return True
    dest = COPIE_DEL_CERVELLO / f"knowledge-{datetime.now():%Y%m%d-%H%M}-pre-ingest.tar.gz"
    if dest.exists():


        dest = dest.with_name(f"knowledge-{datetime.now():%Y%m%d-%H%M%S}-pre-ingest.tar.gz")
    try:
        elenco = elenco_del_cervello(DATA_ROOT / "knowledge")
    except OSError:
        elenco = None
    if elenco is not None and (uguale := copia_uguale(elenco, dest.parent)) is not None:
        try:
            adesso = time.time()
            os.utime(uguale, (adesso, adesso))
            os.utime(elenco_della_copia(uguale), (adesso, adesso))
            ULTIMA_COPIA = uguale
            _esito(esiti, "backup-kb", "rc=0", f"riusa {uguale.name}")
            return True
        except OSError:
            pass



    parziale = dest.with_name(dest.name + ".parziale")
    ok = False
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(parziale, "w:gz") as tar:
            tar.add(DATA_ROOT / "knowledge", arcname="knowledge")
        ok = subprocess.run(["gzip", "-t", str(parziale)], timeout=1800).returncode == 0
        if ok:
            os.replace(parziale, dest)
    except (OSError, subprocess.SubprocessError, tarfile.TarError):
        ok = False
    except BaseException:
        parziale.unlink(missing_ok=True)
        _esito(esiti, "backup-kb", "INTERRUPTED", f"half copy {parziale.name} removed")
        raise
    if not ok:
        parziale.unlink(missing_ok=True)
    if ok:
        ULTIMA_COPIA = dest
        if elenco is not None:
            _scrivi_elenco(dest, elenco)
    _esito(esiti, "backup-kb", "rc=0" if ok else "rc=1", dest.name)
    return ok





DESCRIZIONE = F(
    "Il giro L0: scarica tutte le sorgenti vive, una dopo l'altra, e (a richiesta) prosegue con backup KB e --ingest.",
    "The L0 round: downloads every live source, one after the other, and (on request) goes on with the KB backup and "
    "--ingest.",
)


def main() -> int:
    ap = argparse.ArgumentParser(
        description=(
            "L0 refresh: runs the download (L0) of every enabled source in the registry, one after the "
            "other, and writes a diary of the outcomes. With --then-ingest it then rereads them "
            "(xs-pipeline-run.py --ingest). When enabled_sources in sbk.config.json lists "
            "sources, only those are downloaded (empty = every source). The downloads that read "
            "an app or browser session (plaud, tactiq) run only when enabled_sources lists them."
        )
    )
    ap.add_argument("--dry-run", action="store_true", help="print the plan and do not run")
    ap.add_argument(
        "--check", action="store_true", dest="controlla", help="only the registry coverage check"
    )
    ap.add_argument(
        "--self-test",
        action="store_true",
        dest="sabota",
        help="prove the coverage check sees a fake source",
    )
    ap.add_argument(
        "--only", default="", dest="solo", metavar="SOURCES", help="sources separated by commas (registry ids)"
    )
    ap.add_argument(
        "--then-ingest",
        action="store_true",
        dest="poi_ingest",
        help="after L0: KB backup and xs-pipeline-run.py --ingest",
    )
    ap.add_argument("--dir", type=Path, help="diary folder (default: the data root's run folder)")
    ap.add_argument(
        "--brain-copy",
        action="store_true",
        dest="copia_del_cervello",
        help="only the KB copy into <data root>/backups-knowledge, the safety net the re-read "
        "requires before changing it (nothing to copy on a new install)",
    )
    # Older Italian names, kept as hidden aliases.
    ap.add_argument("--controlla", action="store_true", dest="controlla", help=argparse.SUPPRESS)
    ap.add_argument("--sabota", action="store_true", dest="sabota", help=argparse.SUPPRESS)
    ap.add_argument("--solo", dest="solo", help=argparse.SUPPRESS)
    ap.add_argument("--poi-ingest", action="store_true", dest="poi_ingest", help=argparse.SUPPRESS)
    ap.add_argument(
        "--copia-del-cervello", action="store_true", dest="copia_del_cervello", help=argparse.SUPPRESS
    )
    args = ap.parse_args()

    if args.copia_del_cervello:



        cartella = args.dir or _cartella_di_default()
        cartella.mkdir(parents=True, exist_ok=True)
        vuoto = not knowledge_da_proteggere()
        ok = backup_kb(cartella)
        print(
            (
                "✅ brain copy: nothing to protect yet (no knowledge store), diary "
                if ok and vuoto
                else "✅ brain copy done, diary "
                if ok
                else "⛔ brain copy FAILED, diary "
            )
            + str(cartella / "esiti.tsv")
        )
        return 0 if ok else 1

    if args.sabota:
        from dataclasses import replace


        sorgenti.SORGENTI["__finta__"] = replace(sorgenti.SORGENTI["whoop"], id="__finta__")
        visto = controlla_copertura() == ["__finta__"]
        del sorgenti.SORGENTI["__finta__"]

        finte = {
            "__senza_dato__": replace(sorgenti.SORGENTI["whoop"], id="__senza_dato__", dato_in=()),
            "__riscarico__": replace(
                sorgenti.SORGENTI["whoop"], id="__riscarico__", riscarico="a volte"
            ),
        }
        visti_dich = len(sorgenti.controlla_dichiarazioni(finte)) == 2

        finestra_finta = {
            "whoop": replace(sorgenti.SORGENTI["whoop"], riscarico="finestra 7 giorni")
        }
        vista_finestra = any(
            "whoop" in r and "ne chiede 30" in r
            for r in finestre_fuori_dal_piano(registro=finestra_finta)
        )
        print(
            "✅ the check sees the fake source"
            if visto
            else "⛔ the check does NOT see the fake source"
        )
        print(
            "✅ the check sees the two wrong declarations (dato_in, riscarico)"
            if visti_dich
            else "⛔ the check does NOT see the wrong declarations (dato_in, riscarico)"
        )
        print(
            "✅ the check sees the declared window different from the PIANO one"
            if vista_finestra
            else "⛔ the check does NOT see the declared window different from the PIANO one"
        )
        return 0 if visto and visti_dich and vista_finestra else 1

    mancanti = controlla_copertura()
    if mancanti:
        print(f"⛔ live sources outside the run and not declared manual: {', '.join(mancanti)}")
        print(
            "   add them to PIANO or MANUALI (with the reason) in tools/cross-source/xs-l0-refresh.py"
        )
        return 2
    if args.controlla:


        if dich := sorgenti.controlla_dichiarazioni():
            for d in dich:
                print(f"⛔ {d}")
            print(
                "   write dato_in and riscarico of the source in tools/sorgenti.py (_DATO_E_RISCARICO)"
            )
            return 2
        if fuori := finestre_fuori_dal_piano():
            for d in fuori:
                print(f"⛔ {d}")
            print(
                "   the window declared in tools/sorgenti.py (_DATO_E_RISCARICO) and the one of the step in the PIANO "
                "must say the same days: change one or the other"
            )
            return 2
        print(
            f"✅ coverage: {len({p.sorgente for p in PIANO})} sources in the run, {len(MANUALI)} declared manual"
        )
        return 0

    solo = {s.strip() for s in args.solo.split(",") if s.strip()}
    ignote = solo - {p.sorgente for p in PIANO}
    if ignote:
        print(f"sources not in the plan: {', '.join(sorted(ignote))}")
        return 2
    piano = [p for p in PIANO if not solo or p.sorgente in solo]
    # Session-based downloads (Plaud app, Tactiq in Chrome): only when enabled_sources lists them,
    # also with --only.
    piano, sessione_fuori = solo_se_elencate(piano)
    # enabled_sources set: only the sources it lists (also with --only). Empty = every source.
    piano, non_abilitate = solo_abilitate(piano)



    durate_tetti = durate_misurate()
    piano = piano_in_vigore(piano, durate=durate_tetti)

    if args.dry_run:

        crudo = [p for p in PIANO if not solo or p.sorgente in solo]
        crudo, _ = solo_se_elencate(crudo)
        crudo, _ = solo_abilitate(crudo)
        import impostazioni_pipeline

        for riga in piano_a_secco(
            impostazioni_pipeline.applica_al_piano(crudo),
            durate_tetti,


            _sb_corsie().durate_della_stima(),
        ):
            print(riga)
        for sid in sessione_fuori:
            print(
                f"{'(not run) ' + sid:16}           {SESSIONE[sid]}: it runs only when "
                f'"{sid}" is in enabled_sources (sbk.config.json)'
            )
        for sid in non_abilitate:
            print(f"{'(not run) ' + sid:16}           not in enabled_sources (sbk.config.json)")
        if args.poi_ingest:
            print(
                "then: KB backup, xs-pipeline-run.py --ingest (SBK_L1_SEQUENZIALE=1, paid stages left out)"
            )
        return 0



    import un_run_alla_volta

    from sbk_config import acquire_pid_lock

    if not os.environ.get("SBK_RUN_ID") and (chi := un_run_alla_volta.chi_gira()):
        print(
            f"⛔ not starting: {', '.join(chi)} already running. One run at a time: retry when it has finished (lock held)."
        )
        return 75
    if not acquire_pid_lock("l0-refresh"):
        print(
            "⛔ not starting: another download run holds the l0-refresh lock. Retry when it has finished."
        )
        return 75

    os.environ["SBK_GIRO_PID"] = str(os.getpid())


    if shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])

    cartella = args.dir or _cartella_di_default()
    (cartella / "log").mkdir(parents=True, exist_ok=True)
    esiti = cartella / "esiti.tsv"


    diario = un_run_alla_volta.diario_inizio("giro", cartella=str(cartella))
    _esito(
        esiti,
        DIARIO_INIZIO,
        f"{len(piano)} steps",
        DIARIO_POI_INGEST if args.poi_ingest else DIARIO_SOLO_L0,
    )

    if riga_codice := copia_ferma.riga_del_diario():
        _esito(esiti, "impostazioni", *riga_codice)
    for sid, perche in MANUALI.items():
        _esito(esiti, f"manual:{sid}", "outside the run", perche)
    for sid in sessione_fuori:
        _esito(esiti, f"session:{sid}", "not run, not in enabled_sources", SESSIONE[sid])
    for sid in non_abilitate:
        _esito(esiti, f"not-enabled:{sid}", "not run, not in enabled_sources")

    non_chiusi = [
        p.nome for p in piano if not esegui(p.nome, [*PY, *p.args], p.timeout_s, cartella)
    ]

    if args.poi_ingest:
        if not backup_kb(cartella):
            non_chiusi.append("backup-kb")
            _esito(esiti, "ingest", "NOT LAUNCHED: KB backup failed")
        else:
            os.environ["SBK_L1_SEQUENZIALE"] = "1"
            rilettura = [*PY, "tools/cross-source/xs-pipeline-run.py", "--ingest"]
            if non_chiusi:

                rilettura += ["--scarico-non-chiuso", ",".join(non_chiusi)]

            if not esegui(
                "ingest",
                rilettura,
                TETTO_RILETTURA_S,
                cartella,
                rc_ok=(0, 2),
                riprendi=ripresa_della_rilettura("ingest"),
            ):
                non_chiusi.append("ingest")

    _esito(
        esiti,
        DIARIO_FINE,
        "not closed: " + (", ".join(non_chiusi) or "none"),
        *campi_fine_saltati(esiti),
    )
    print(f"diary: {esiti}")
    rc = 1 if non_chiusi else 0
    un_run_alla_volta.diario_fine(diario, rc)
    return rc


if __name__ == "__main__":


    copia_ferma.rilancia(
        __file__,
        sys.argv[1:],
        a_secco=(
            *copia_ferma.A_SECCO,
            "--controlla",
            "--sabota",
            "--copia-del-cervello",
            "--check",
            "--self-test",
            "--brain-copy",
        ),
    )
    sys.exit(main())

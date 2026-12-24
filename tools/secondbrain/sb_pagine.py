#!/usr/bin/env python3
"""Pages section of the app: the pages (artifacts) you publish from Claude Code sessions.

It finds the publish events in your Claude Code session logs (~/.claude/projects), keeps a registry with the
versions of each page and a local copy of each, under ~/Library/Application Support/SBK/pagine
(SB_PAGINE_BASE overrides it).

Usage: sb_pagine.py registra < hook.json        record one publish event (from a Claude Code hook)
       sb_pagine.py ricostruisci [--tutto] [--senza-copie]   rebuild the registry from the session logs
       sb_pagine.py json [--rileggi]           print the state the app shows
"""






























from __future__ import annotations

import datetime
import fcntl
import hashlib
import json
import mmap
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata


if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_forma import calendario  # noqa: E402
from sb_lingua import Coppie, F, L, scegli  # noqa: E402
from sb_nomi_edizione import SIGLA as SIGLA_APP  # noqa: E402


_TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TOOLS not in sys.path:
    sys.path.append(_TOOLS)
import dati_propri  # noqa: E402

HOME = os.path.expanduser("~")

_CARTELLA_APP = SIGLA_APP
BASE = os.environ.get("SB_PAGINE_BASE") or os.path.join(
    HOME, "Library", "Application Support", _CARTELLA_APP, "pagine"
)
REGISTRO = os.path.join(BASE, "registro.jsonl")
EVENTI = os.path.join(BASE, "eventi.jsonl")
SCANSIONE = os.path.join(BASE, "scansione.json")
ERRORI = os.path.join(BASE, "errori.log")
LOCK = os.path.join(BASE, ".lock")

PROGETTI = os.path.join(HOME, ".claude", "projects")


CARTELLA_ABBONAMENTI = ""


def _nel_router(nome: str) -> str:
    ""
    return os.path.join(CARTELLA_ABBONAMENTI, nome) if CARTELLA_ABBONAMENTI else ""




LIVE_HISTORY = LIVE_SESSIONS = PANE_MAP = PRESTITI = PRESTITI_STORIA = ""
NOMI = os.environ.get("SB_PAGINE_NOMI") or ""
LOG_SPOSTAMENTI: tuple[str, ...] = ()


SNAPSHOT = os.environ.get("SB_PAGINE_SNAPSHOT") or ""


SLOT_PANNELLI = ""




DATI = os.environ.get("SBK_DATA_ROOT") or os.path.join(HOME, ".sbk-data")

SCELTE_DIR = os.environ.get("SB_PAGINE_SCELTE") or (
    os.path.join(BASE, "scelte")
    if os.environ.get("SB_PAGINE_BASE")
    else os.path.join(DATI, "system", "pagine")
)
SCELTE = os.path.join(SCELTE_DIR, "scelte.json")
SCELTE_STORIA = os.path.join(SCELTE_DIR, "scelte-storia.jsonl")
SCELTE_LOCK = os.path.join(SCELTE_DIR, ".lock")


NOMI_POSTI = os.path.join(SCELTE_DIR, "nomi.json")
SCHEMA_SCELTE = 1

TAG_MAX = 40


ORGANIZZAZIONI = os.environ.get("SB_PAGINE_ORGANIZZAZIONI") or str(
    dati_propri.percorso("sb_place_registry.json")
)

RX_POSTO = re.compile(r"/\.sbk-data/(?:work|docs)/([a-z0-9][a-z0-9-]*)/([^/]+)/")

RX_PASSAGGIO = re.compile(r"^/(?:private/)?tmp/claude-")




# Every page is on the Claude account you are signed in with: SBK does not track several
# accounts. A registry row without an account is shown as this one.
ACCOUNT_PRINCIPALE = "own"

TOLLERANZA_LETTURE = 30

TETTO_FILE = 20 * 1024 * 1024
TETTO_PAGINA = 300 * 1024 * 1024

VERSIONE_LETTORE = 3






RICOSTRUZIONE_OGNI_SEC = 600





VIVI_SEC = 3 * 86400
GIRO_INTERO_OGNI_SEC = 86400

FORMATO_SCANSIONE = 2



CODA_MIGRAZIONE = 2 * 1024 * 1024

PENDENTE_MAX_SEC = 2 * 86400
LOCK_RICOSTRUZIONE = os.path.join(BASE, ".ricostruzione.lock")
LOG_RICOSTRUZIONE = os.path.join(BASE, "ricostruzione.log")

UTC = datetime.timezone.utc  # noqa: UP017


RX_PUBBLICATO = re.compile(
    r"Published (?P<path>.+?) at (?P<url>https://claude\.ai/(?:code/)?artifact/(?P<id>[A-Za-z0-9-]+))"
    r"(?: \(Version (?P<n>\d+), version id (?P<vid>[0-9A-Za-z-]+)\))?"
)



RX_CREATO_DA_TIPO = re.compile(
    r"Created a new Artifact at (?P<url>https://claude\.ai/(?:code/)?artifact/(?P<id>[A-Za-z0-9-]+))"
    r"(?: \(version (?P<vid>[0-9A-Za-z-]+)\))?"
)
RX_GALLERIA = re.compile(
    r"^- \((?P<chi>[^)]*)\) (?P<titolo>.+?) — (?P<url>https://claude\.ai/(?:code/)?artifact/(?P<id>[A-Za-z0-9-]+))"
    r"(?: — updated (?P<data>\d{4}-\d\d-\d\d))?",
    re.M,
)
RX_URL = re.compile(r"https://claude\.ai/(?:code/)?artifact/(?P<id>[A-Za-z0-9-]+)")



MARCHE_FILE = (b'"name":"Artifact","input":', b'"name":"mcp__claude-artifacts__')
STRUMENTI_PUBBLICA = {
    "mcp__claude-artifacts__publish_files",
    "mcp__claude-artifacts__publish_version",
    "mcp__claude-artifacts__edit_version",
}


MESI = calendario("it")["mesi"]

MESI_EN = calendario("en")["mesi"]


def _mese(n: int, breve: bool = False) -> str:
    ""
    nome = L(MESI[n - 1], MESI_EN[n - 1])
    return nome[:3] if breve else nome



_TESTI: Coppie = {
    "titolo": ("Pagine", "Pages"),

    "conto": ("{n} pagine", "{n} pages"),
    "conto_1": ("1 pagina", "1 page"),
    "sottotitolo": (
        "Le pagine che ti ho preparato, tutte in un posto. Qui dentro si leggono senza accesso, online con l'account scritto su ognuna.",
        "The pages I prepared for you, all in one place. In here they read without sign-in, online with your Claude account.",
    ),
    "per_data": ("Per data", "By date"),
    "per_account": ("Per account", "By account"),
    "aiuto_vista": (
        "Raggruppa le pagine per quando sono state fatte o per l'account che serve per aprirle online.",
        "Groups the pages by when they were made or by the account needed to open them online.",
    ),
    "cerca": ("Cerca una pagina", "Search a page"),
    "apri_qui": ("Apri qui", "Open here"),
    "aiuto_apri_qui": (
        "La copia salvata sul Mac, senza bisogno di accesso.",
        "The copy saved on the Mac, no sign-in needed.",
    ),
    "apri_online": ("Apri online", "Open online"),
    "aiuto_apri_online": (
        "Nel browser. Online la pagina si apre solo con l'account scritto accanto.",
        "In the browser. Online the page opens only with the account written next to it.",
    ),
    "copia_link": ("Copia link", "Copy link"),
    "aiuto_copia_link": ("Mette il link negli appunti.", "Copies the link to the clipboard."),
    "copiato": ("Link copiato", "Link copied"),
    "torna": ("Tutte le pagine", "All pages"),
    "rileggi": ("Rileggi", "Re-read"),
    "aiuto_rileggi": (
        "Rilegge l'elenco e cerca le pagine fatte dalle sessioni più vecchie, che non le registrano da sole. Le pagine nuove entrano da sole appena le pubblico.",
        "Re-reads the list and looks for pages made by older sessions, which do not register them on their own. New pages come in by themselves as soon as I publish them.",
    ),
    "nessuna": ("Nessuna pagina ancora.", "No pages yet."),
    "nessuna_trovata": ("Nessuna pagina con queste parole.", "No page with these words."),
    "senza_copia": (
        "Nessuna copia sul Mac, si apre solo online.",
        "No copy on the Mac, it opens only online.",
    ),





    "sul_principale": ("sul tuo account principale", "on your Claude account"),


    "sul_principale_nome": ("sul tuo {nome}", "on your {nome} account"),
    "aiuto_account": (
        "L'account con cui la pagina è stata pubblicata. Online si apre solo da lì.",
        "The account the page was published with. Online it opens only from there.",
    ),
    "aiuto_certezza": (
        "Come so su quale account sta la pagina.",
        "How I know which account the page is on.",
    ),

    "raggruppa": ("Raggruppa", "Group"),
    "per_progetto": ("Per progetto", "By project"),
    "senza_progetto": ("Senza progetto", "No project"),
    "nascondi_prove": ("Nascondi le prove", "Hide the tests"),
    "aiuto_prove": (
        "Le pagine fatte per provare qualcosa. Restano tutte, qui si nascondono soltanto.",
        "The pages made to test something. They all stay, here they are only hidden.",
    ),
    "su_altri": ("{n} su altri account", "{n} on other accounts"),
    "aiuto_su_altri": (
        "Le pagine che online si aprono solo con un altro account. Clic per vedere solo quelle, un altro clic per tornare a tutte.",
        "The pages that online open only with another account. Click to see only those, click again to go back to all.",
    ),
    "senza_account": ("{n} senza account noto", "{n} with no known account"),
    "aiuto_senza_account": (
        "Le pagine di cui non si sa più con quale account sono state fatte. Clic per vedere solo quelle, un altro clic per tornare a tutte.",
        "The pages where the account they were made with is no longer known. Click to see only those, click again to go back to all.",
    ),
    "tutte": ("Tutte le pagine", "All pages"),
    "nessuna_qui": (
        "Nessuna pagina ancora. Quando ne pubblico una compare qui da sola.",
        "No pages yet. When I publish one it shows up here on its own.",
    ),
    "scegli": ("Scegli una pagina a sinistra.", "Choose a page on the left."),
    "versione_di": ("versione {k} di {n}", "version {k} of {n}"),
    "aiuto_versioni": (
        "La stessa pagina pubblicata più volte o su più account. Quella in cima è la giusta, le altre online si aprono solo con l'account scritto accanto.",
        "The same page published several times or on several accounts. The one at the top is the right one, the others online open only with the account written next to them.",
    ),
    "mostra_finder": ("Mostra nel Finder", "Show in Finder"),
    "versioni": ("Versioni", "Versions"),
    "errore_rilettura": (
        "Non riesco a rileggere le pagine. Quello che vedi è delle {ora}.",
        "I can't re-read the pages. What you see is from {ora}.",
    ),

    "errore_rilettura_senza_ora": (
        "Non riesco a rileggere le pagine. Quello che vedi è l'ultima copia salvata.",
        "I can't re-read the pages. What you see is the last saved copy.",
    ),
    "riprova": ("Riprova", "Retry"),

    "aiuto_vista_posto": (
        "Raggruppa le pagine per quando sono state fatte, per organizzazione e progetto, o per l'account che serve per aprirle online.",
        "Groups the pages by when they were made, by organization and project, or by the account needed to open them online.",
    ),
    "fissate": ("Fissate", "Pinned"),
    "fissa": ("Fissa in alto", "Pin to top"),
    "sfissa": ("Togli dalle fissate", "Unpin"),
    "nascondi": ("Togli dalla vista", "Hide from the list"),
    "mostra": ("Rimetti in vista", "Show in the list"),
    "nascoste": ("{n} tolte dalla vista", "{n} hidden"),
    "nascosta_riga": ("Tolta dalla vista", "Hidden"),
    "aiuto_nascoste": (
        "Le pagine che hai tolto dalla vista. Restano tutte, clic per vedere solo quelle, un altro clic per tornare a tutte.",
        "The pages you hid. They all stay, click to see only those, click again to go back to all.",
    ),
    "tag": ("Tag", "Tags"),
    "tutti_i_tag": ("Tutti i tag", "All tags"),
    "nuovo_tag": ("Nuovo tag…", "New tag…"),
    "nome_tag": ("Nome del tag", "Tag name"),
    "aggiungi": ("Aggiungi", "Add"),
    "annulla": ("Annulla", "Cancel"),
    "aiuto_tag": (
        "Mostra solo le pagine con questo tag. Un altro clic per vederle tutte.",
        "Shows only the pages with this tag. Click again to see them all.",
    ),
    "aiuto_menu_tag": (
        "I tuoi tag. Le pagine li tengono anche quando l'elenco si ricostruisce.",
        "Your tags. The pages keep them even when the list is rebuilt.",
    ),
    "solo_filtro": ("Solo {nome}", "Only {nome}"),
    "aiuto_solo_filtro": (
        "C'è un filtro acceso, per questo l'elenco è più corto. Clic sulla crocetta per vedere tutte le pagine.",
        "A filter is on, that's why the list is shorter. Click the cross to see all the pages.",
    ),
    "pagina_sparita": (
        "Questa pagina non c'è più nell'elenco.",
        "This page is no longer in the list.",
    ),
    "tag_non_valido": (
        "Il nome di un tag va da 1 a 40 caratteri, su una riga sola.",
        "A tag name is 1 to 40 characters, on a single line.",
    ),
    "scelta_non_salvata": (
        "La scelta non è stata salvata. L'elenco è come prima.",
        "The choice wasn't saved. The list is as before.",
    ),
    "scelte_nuove": (
        "Le tue scelte sono state salvate da una versione più nuova dell'app. Qui si leggono e non si cambiano.",
        "Your choices were saved by a newer version of the app. Here they can be read, not changed.",
    ),
    "posto_galleria": (
        "Vista solo nell'elenco di claude.ai, mai pubblicata da qui.",
        "Seen only in the claude.ai list, never published from here.",
    ),
    "posto_passaggio": (
        "Fatta in una cartella di passaggio di una sessione, senza progetto.",
        "Made in a session's scratch folder, with no project.",
    ),
    "posto_altro": (
        "Il file da cui è nata non dice il progetto.",
        "The file it came from doesn't say the project.",
    ),

    "org_chiusa": ("chiusa", "closed"),
    "aiuto_org_chiusa": (
        "Organizzazione chiusa. Clic per aprirla.",
        "Organization closed. Click to open it.",
    ),

    "ferme": ("Ferme", "Stalled"),
    "ferme_n": ("{n} ferme", "{n} stalled"),
    "aiuto_ferme": (
        "Le pagine che non si muovono da più di {giorni} giorni, senza progetto o col progetto fermo. Clic per vedere solo quelle, un altro clic per tornare a tutte.",
        "The pages that haven't moved for more than {giorni} days, with no project or with a stalled project. Click to see only those, click again to go back to all.",
    ),
    "parte_senza": ("Senza progetto", "No project"),
    "parte_fermo": ("Col progetto fermo", "With a stalled project"),
    "ferme_in_lettura": (
        "Cerco le pagine ferme nei progetti.",
        "Looking for stalled pages in the projects.",
    ),
    "ferme_non_lette": (
        "Le pagine ferme non si leggono adesso.",
        "The stalled pages can't be read right now.",
    ),
    "nessuna_ferma": ("Nessuna pagina ferma.", "No stalled pages."),
    "ferma_altri": ("e altri {n}", "and {n} more"),
    "proposta_riga": ("Si potrebbe legare a {verso}", "Could go under {verso}"),
    "chiudi_pagina": ("Chiudi, era di servizio", "Close, it was a one-off"),
    "riapri_pagina": ("Riapri", "Reopen"),
    "nessun_progetto_pagina": ("Senza progetto, va bene così", "No project, that's fine"),
    "chiusa_riga": ("Chiusa", "Closed"),
    "senza_apposta_riga": ("Senza progetto apposta", "No project on purpose"),
    "aiuto_chiusa": (
        "Una pagina chiusa o senza progetto apposta non torna fra le ferme. Si riapre col tasto destro.",
        "A closed page, or one with no project on purpose, doesn't come back among the stalled ones. Reopen it with a right click.",
    ),
    "perche_non_valido": (
        "Il perché sta su una riga sola, fino a 200 caratteri.",
        "The reason fits on a single line, up to 200 characters.",
    ),
    "proposta_non_valida": (
        "Una proposta dice il progetto su una riga sola, fino a 120 caratteri.",
        "A suggestion names the project on a single line, up to 120 characters.",
    ),
}
TESTI = scegli(_TESTI)





RACCOLTE = {
    "inspiration": {


        "nome": "Inspiration",

        "cartelle": ("/inspiration/",),
        "nomi": ("inspiration.html",),
    }
}


def _raccolta(r: dict) -> str:
    for nome, regola in RACCOLTE.items():
        for v in r.get("versioni") or []:
            p = str(v.get("principale") or "")
            if any(c in p for c in regola["cartelle"]) or os.path.basename(p) in regola["nomi"]:
                return nome
    return ""


def _famiglie(registro: list) -> dict:
    ""



    g = _Gruppi()
    legami: dict = {}
    for r in registro:
        g.trova(r["id"])
        raccolta = _raccolta(r)
        if raccolta:
            legami.setdefault(("raccolta", raccolta), []).append(r["id"])
        titolo = str(r.get("titolo") or "").strip().lower()
        for v in r.get("versioni") or []:
            if v.get("principale") and titolo:
                legami.setdefault(("file", os.path.realpath(v["principale"]), titolo), []).append(
                    r["id"]
                )


    candidate: dict = {}
    for r in registro:
        titolo = str(r.get("titolo") or "").strip().lower()
        if not titolo or not r.get("copia"):
            continue
        copia = os.path.join(BASE, r["copia"])
        try:
            candidate.setdefault((titolo, os.path.getsize(copia)), []).append((r["id"], copia))
        except OSError:
            continue
    for (titolo, _dim), voci in candidate.items():
        if len(voci) < 2:
            continue
        for pid, copia in voci:
            impronta = _impronta_file(copia)
            if impronta:
                legami.setdefault(("uguale", titolo, impronta), []).append(pid)
    for ids in legami.values():
        for x in ids[1:]:
            g.unisci(ids[0], x)
    return {r["id"]: g.trova(r["id"]) for r in registro}


def _impronta_file(percorso: str) -> str:
    ""
    try:
        h = hashlib.md5(usedforsecurity=False)
        with open(percorso, "rb") as fh:
            for pezzo in iter(lambda: fh.read(1 << 20), b""):
                h.update(pezzo)
        return h.hexdigest()
    except Exception:
        return ""


def _prova(r: dict) -> bool:
    ""

    return (r.get("progetto") or "").strip().lower() == "prova" or str(
        r.get("titolo") or ""
    ).strip().lower().startswith("prova")





def _errore(msg: str) -> None:
    ""
    try:
        os.makedirs(BASE, exist_ok=True)
        with open(ERRORI, "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.datetime.now().astimezone():%Y-%m-%d %H:%M:%S} {msg[:2000]}\n")
    except Exception:
        pass


def _leggi_json(percorso: str, vuoto):
    try:
        with open(percorso, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return vuoto


def _scrivi_json(percorso: str, dati) -> None:
    tmp = percorso + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(dati, fh, ensure_ascii=False)
    os.replace(tmp, percorso)


def _leggi_jsonl(percorso: str) -> list:
    out = []
    try:
        with open(percorso, encoding="utf-8") as fh:
            for riga in fh:
                riga = riga.strip()
                if not riga:
                    continue
                try:
                    out.append(json.loads(riga))
                except Exception:
                    continue
    except FileNotFoundError:
        pass
    return out


def _scrivi_jsonl(percorso: str, righe: list) -> None:
    tmp = percorso + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        for r in righe:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, percorso)


class _Lucchetto:
    ""

    def __enter__(self):
        os.makedirs(BASE, exist_ok=True)
        self.fh = open(LOCK, "a")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        try:
            fcntl.flock(self.fh, fcntl.LOCK_UN)
        finally:
            self.fh.close()


def _iso(epoch: float | None) -> str | None:
    if epoch is None:
        return None
    return datetime.datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _epoch(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        return datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _epoch_da_vid(vid: str | None) -> float | None:
    ""
    m = re.match(r"^(\d{10})-", vid or "")
    return float(m.group(1)) if m else None


def _testo(contenuto) -> str:
    ""
    if contenuto is None:
        return ""
    if isinstance(contenuto, str):
        return contenuto
    if isinstance(contenuto, list):
        parti = []
        for x in contenuto:
            if isinstance(x, dict):
                if isinstance(x.get("text"), str):
                    parti.append(x["text"])
            elif isinstance(x, str):
                parti.append(x)
        return "\n".join(parti)
    if isinstance(contenuto, dict):
        for k in ("text", "content", "result", "output"):
            if k in contenuto:
                return _testo(contenuto[k])
        return json.dumps(contenuto, ensure_ascii=False)
    return str(contenuto)





def _files_pubblicati(inp: dict, cwd: str | None) -> dict:
    ""
    out = {}
    if not isinstance(inp, dict):
        return out
    radice = inp.get("root") or ""
    if radice and not os.path.isabs(radice) and cwd:
        radice = os.path.join(cwd, radice)
    base = radice or cwd or ""

    def assoluto(p: str) -> str:
        p = os.path.expanduser(p)
        return p if os.path.isabs(p) else os.path.join(base, p)

    files = inp.get("files")
    if isinstance(files, dict):
        for pub, src in files.items():
            if src is None:
                out[str(pub)] = None
            elif isinstance(src, str):
                out[str(pub)] = assoluto(src)
            elif isinstance(src, dict) and isinstance(src.get("from"), str):
                out[str(pub)] = assoluto(src["from"])
    elif isinstance(files, list):
        for f in files:
            if isinstance(f, dict):
                src = f.get("path") or f.get("from")
                pub = f.get("as") or f.get("path")
                if isinstance(src, str) and isinstance(pub, str):
                    out[pub if not os.path.isabs(pub) else os.path.basename(pub)] = assoluto(src)
            elif isinstance(f, str):
                out[f] = assoluto(f)
    return out


def _evento_pubblica(
    nome: str, inp: dict, testo: str, quando: float | None, sid: str, cwd: str | None, fonte: str
) -> dict | None:
    ""

    inp = inp if isinstance(inp, dict) else {}
    if nome == "Artifact":
        if (inp.get("action") or "publish") != "publish" or inp.get("asset"):
            return None
        m = RX_PUBBLICATO.search(testo or "")
        if not m and inp.get("type_url"):
            c = RX_CREATO_DA_TIPO.search(testo or "")
            if c:
                vid = c.group("vid") or ""
                quando = _epoch_da_vid(vid) or quando
                return {
                    "tipo": "pubblica",
                    "chiave": f"p:{c.group('id')}:{vid or _iso(quando)}",
                    "id": c.group("id"),
                    "url": c.group("url"),
                    "versione": 1,
                    "vid": vid,
                    "quando": _iso(quando),
                    "sessione": sid,
                    "cwd": cwd,
                    "principale": inp.get("file_path") or "",
                    "files": _files_pubblicati(inp, cwd),
                    "titolo_input": inp.get("title") or inp.get("label") or "",
                    "descrizione": inp.get("description") or "",
                    "fonte": fonte,
                }
        if not m:
            return _pubblicazione_strutturata(inp, testo, quando, sid, cwd, fonte)
        principale = m.group("path").strip()
        if inp.get("file_path"):
            principale = os.path.expanduser(str(inp["file_path"]))
            if not os.path.isabs(principale) and cwd:
                principale = os.path.join(cwd, principale)
        vid = m.group("vid") or ""
        quando = _epoch_da_vid(vid) or quando
        return {
            "tipo": "pubblica",
            "chiave": f"p:{m.group('id')}:{vid or _iso(quando)}",
            "id": m.group("id"),
            "url": m.group("url"),
            "versione": int(m.group("n")) if m.group("n") else None,
            "vid": vid,
            "quando": _iso(quando),
            "sessione": sid,
            "cwd": cwd,
            "principale": principale,
            "files": _files_pubblicati(inp, cwd),
            "titolo_input": inp.get("title") or inp.get("label") or "",
            "descrizione": inp.get("description") or "",
            "fonte": fonte,
        }
    if nome in STRUMENTI_PUBBLICA:
        try:
            dati, _ = json.JSONDecoder().raw_decode((testo or "").lstrip())
        except Exception:
            return None
        if not isinstance(dati, dict) or not isinstance(dati.get("url"), str):
            return None
        m = RX_URL.search(dati["url"])
        if not m:
            return None
        vid = str(dati.get("version") or "")
        quando = _epoch(dati.get("updated_at")) or quando or _epoch_da_vid(vid)
        files = _files_pubblicati(inp, cwd)
        principale = files.get("index.html") or next((v for v in files.values() if v), None)
        return {
            "tipo": "pubblica",
            "chiave": f"p:{m.group('id')}:{vid or _iso(quando)}",
            "id": m.group("id"),
            "url": dati["url"],
            "versione": int(dati.get("seq") or 0) or None,
            "vid": vid,
            "quando": _iso(quando),
            "sessione": sid,
            "cwd": cwd,
            "principale": principale,
            "files": files,
            "titolo_input": dati.get("title") or inp.get("title") or "",
            "descrizione": inp.get("description") or "",
            "fonte": fonte,
        }
    return None


def _pubblicazione_strutturata(
    inp: dict, testo: str, quando: float | None, sid: str, cwd: str | None, fonte: str
) -> dict | None:
    ""

    try:
        dati = json.loads(testo or "")
    except Exception:
        return None
    if not isinstance(dati, dict):
        return None
    url = next(
        (
            v
            for k, v in dati.items()
            if k in ("url", "artifactUrl", "artifact_url") and isinstance(v, str)
        ),
        "",
    )
    m = RX_URL.search(url)
    if not m:
        return None
    vid = str(next((dati[k] for k in ("versionId", "version_id", "vid") if dati.get(k)), "") or "")


    versione = dati.get("version")
    if not vid and isinstance(versione, str) and _epoch_da_vid(versione):
        vid = versione



    if not vid and re.search(
        r"(?i)refused|nothing was published|not found|denied|error", testo or ""
    ):
        return None
    n = next(
        (
            dati[k]
            for k in ("seq", "version")
            if isinstance(dati.get(k), int) and not isinstance(dati.get(k), bool)
        ),
        None,
    )
    quando = _epoch_da_vid(vid) or quando
    principale = os.path.expanduser(str(inp.get("file_path") or "")) or None
    if principale and not os.path.isabs(principale) and cwd:
        principale = os.path.join(cwd, principale)
    return {
        "tipo": "pubblica",
        "chiave": f"p:{m.group('id')}:{vid or _iso(quando)}",
        "id": m.group("id"),
        "url": url,
        "versione": n,
        "vid": vid,
        "quando": _iso(quando),
        "sessione": sid,
        "cwd": cwd,
        "principale": principale,
        "files": _files_pubblicati(inp, cwd),
        "titolo_input": inp.get("title") or inp.get("label") or "",
        "descrizione": inp.get("description") or "",
        "fonte": fonte,
    }


def _evento_galleria(
    nome: str, inp: dict, testo: str, quando: float | None, sid: str, cwd: str | None, fonte: str
) -> dict | None:
    ""
    inp = inp if isinstance(inp, dict) else {}
    if nome != "Artifact" or inp.get("action") != "list":
        return None
    if (inp.get("scope") or "mine") not in ("mine", "all"):
        return None
    titoli = {}
    for m in RX_GALLERIA.finditer(testo or ""):
        if m.group("chi").strip().lower() == "mine":
            titoli[m.group("id")] = {
                "titolo": m.group("titolo").strip(),
                "url": m.group("url"),
                "aggiornata": m.group("data") or "",
            }
    if not titoli:
        return None
    impronta = hashlib.sha1(",".join(sorted(titoli)).encode()).hexdigest()[:10]
    return {
        "tipo": "galleria",
        "chiave": f"g:{sid}:{_iso(quando)}:{impronta}",
        "quando": _iso(quando),
        "sessione": sid,
        "cwd": cwd,
        "pagine": titoli,
        "fonte": fonte,
    }












_SICURO = (
    "Online la pagina si apre con questo account.",
    "The page opens online with this account.",
)
_PROBABILE = (
    "Probabilmente questo account. Se online la pagina non si apre, prova gli altri.",
    "Probably this account. If the page doesn't open online, try the others.",
)
COME = {

    "prestito": ("caricata in prestito su {account}", "uploaded with {account}, on loan"),
    "sessione_al_momento": _SICURO,
    "ultima_lettura": _PROBABILE,
    "cambi_terminale": _PROBABILE,
    "abbonamento_in_uso": _SICURO,
    "abbonamento_del_terminale": _SICURO,
    "galleria_in_uso": _SICURO,
    "galleria_vista": (
        "Sta nella galleria di questo account. {sotto}",
        "It's in this account's gallery. {sotto}",
    ),
    "stessa_galleria": (
        "sta nella stessa galleria di «{titolo}»",
        "it's in the same gallery as “{titolo}”",
    ),
}




DOPO_LA_GALLERIA = {
    _SICURO: (
        "Online la pagina si apre con lo stesso account.",
        "The page opens online with the same account.",
    ),
    _PROBABILE: (
        "Probabilmente è quello giusto. Se online la pagina non si apre, prova gli altri.",
        "Probably the right one. If the page doesn't open online, try the others.",
    ),
}


COME_PRIMA = {
    "sessione_al_momento": (
        "letto dalla sessione nel momento della pubblicazione",
        "read from the session at publish time",
    ),
    "ultima_lettura": (
        "ultima lettura della sessione prima della pubblicazione",
        "last read of the session before publishing",
    ),
    "cambi_terminale": (
        "ricostruito dai cambi di abbonamento del terminale",
        "rebuilt from the terminal's subscription changes",
    ),
    "abbonamento_in_uso": (
        "letto dall'abbonamento in uso alla pubblicazione",
        "read from the subscription in use at publish time",
    ),
    "abbonamento_del_terminale": (
        "dall'abbonamento assegnato al terminale alla pubblicazione",
        "from the subscription assigned to the terminal at publish time",
    ),
    "galleria_in_uso": (
        "letto dall'abbonamento in uso quando la galleria è stata vista",
        "read from the subscription in use when the gallery was viewed",
    ),
    "galleria_vista": (
        "la galleria di quell'account vista da una sessione, {sotto}",
        "that account's gallery viewed from a session, {sotto}",
    ),
}




COME_DEL_4_12 = {
    "sessione_al_momento": (
        "Account sicuro, online la pagina si apre con questo.",
        "This account for sure, the page opens online with it.",
    ),
    "ultima_lettura": (
        "Probabilmente questo account. Se online non si apre, prova gli altri.",
        "Probably this account. If it doesn't open online, try the others.",
    ),
}


def _frase_come(chiave: str, dati: dict | None = None, titoli: dict | None = None) -> str:
    ""
    modelli = COME.get(chiave or "")
    if not modelli:
        return ""
    dati = dati if isinstance(dati, dict) else {}
    pid = str(dati.get("pagina") or "")
    sotto_k = str(dati.get("sotto") or "")
    corta = DOPO_LA_GALLERIA.get(COME.get(sotto_k)) if chiave == "galleria_vista" else None

    valori = {
        "{account}": str(dati.get("account") or ""),

        "{sotto}": L(corta[0], corta[1])
        if corta
        else _frase_come(sotto_k, dati.get("sotto_dati"), titoli),
        "{titolo}": str((titoli or {}).get(pid) or dati.get("titolo") or pid),
    }

    def riempi(modello: str) -> str:
        for segno, valore in valori.items():
            modello = modello.replace(segno, valore)
        return modello

    return L(riempi(modelli[0]), riempi(modelli[1]))


def _chiave_da_frase(frase: str) -> tuple[str, dict]:
    ""

    s = str(frase or "").strip()
    if not s:
        return "", {}

    voci = [*COME.items(), *COME_PRIMA.items(), *COME_DEL_4_12.items()]

    voci += [
        (next(k for k, v in COME.items() if v == modelli), corta)
        for modelli, corta in DOPO_LA_GALLERIA.items()
    ]
    for chiave, modelli in voci:
        for modello in modelli:
            if "{" not in modello:
                if s == modello:
                    return chiave, {}
                continue
            testa, resto = modello.split("{", 1)
            nome, coda = resto.split("}", 1)
            if s.startswith(testa) and s.endswith(coda) and len(s) >= len(testa) + len(coda):
                mezzo = s[len(testa) : len(s) - len(coda)] if coda else s[len(testa) :]
                if nome == "sotto":
                    sotto, sotto_dati = _chiave_da_frase(mezzo)
                    return chiave, {"sotto": sotto, "sotto_dati": sotto_dati}
                return chiave, {nome: mezzo}
    return "", {}





class Storia:
    """Which account a page was published with. SBK reads only your own Claude account, so
    it never knows another one: every page is on the account you are signed in with."""

    def account(self, sid: str, t: float | None) -> tuple[str | None, str, str]:
        ""

        acct, certezza, chiave, dati = self.account_chiave(sid, t)
        return acct, certezza, _frase_come(chiave, dati)

    def account_chiave(self, sid: str, t: float | None) -> tuple[str | None, str, str, dict]:
        ""
        return None, "non_noto", "", {}







def _sessione_del_file(percorso: str) -> str:
    parti = percorso.split(os.sep)
    if "subagents" in parti:
        i = parti.index("subagents")
        if i > 0:
            return parti[i - 1]
    return os.path.splitext(os.path.basename(percorso))[0]


def _eventi_dal_file(
    percorso: str, da: int = 0, pendenti: dict | None = None
) -> tuple[list, int, dict]:
    ""



    eventi = []
    usi: dict[str, list] = dict(pendenti or {})
    sid_file = _sessione_del_file(percorso)
    letto = da
    with open(percorso, "rb") as fh:
        fh.seek(da)
        for grezza in fh:
            if not grezza.endswith(b"\n"):
                break
            letto += len(grezza)
            if b"rtifact" not in grezza:
                continue
            try:
                o = json.loads(grezza)
            except Exception:
                continue
            if not isinstance(o, dict):
                continue
            msg = o.get("message")
            blocchi = msg.get("content") if isinstance(msg, dict) else None
            if not isinstance(blocchi, list):
                continue
            ts = _epoch(o.get("timestamp"))
            sid = o.get("sessionId") or sid_file
            cwd = o.get("cwd")
            for b in blocchi:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    nome = b.get("name") or ""
                    if nome == "Artifact" or nome in STRUMENTI_PUBBLICA:
                        usi[b.get("id")] = [nome, b.get("input") or {}, ts, sid, cwd]
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in usi:
                    nome, inp, ts_uso, sid_uso, cwd_uso = usi.pop(b["tool_use_id"])
                    if b.get("is_error"):
                        continue
                    testo = _testo(b.get("content"))
                    quando = ts or ts_uso
                    for fabbrica in (_evento_pubblica, _evento_galleria):
                        e = fabbrica(
                            nome, inp, testo, quando, sid_uso or sid, cwd_uso or cwd, "transcript"
                        )
                        if e:
                            e["transcript"] = percorso
                            eventi.append(e)

    ultima = max([u[2] for u in usi.values() if isinstance(u[2], (int, float))] or [0])  # noqa: UP038 py3.9
    usi = {
        k: u
        for k, u in usi.items()
        if not isinstance(u[2], (int, float)) or ultima - u[2] < PENDENTE_MAX_SEC  # noqa: UP038
    }
    return eventi, letto, usi


def _transcript():
    for radice, _cartelle, file in os.walk(PROGETTI):
        for nome in file:
            if nome.endswith(".jsonl"):
                yield os.path.join(radice, nome)


def _giro_completo() -> tuple[dict, list]:
    ""

    cartelle: dict[str, int] = {}
    file: list[str] = []
    pila = [PROGETTI]
    while pila:
        d = pila.pop()
        try:
            m = os.stat(d).st_mtime_ns
            voci = list(os.scandir(d))
        except OSError:
            continue
        cartelle[d] = m
        for e in voci:
            if e.is_dir(follow_symlinks=False):
                pila.append(e.path)
            elif e.name.endswith(".jsonl"):
                file.append(e.path)
    return cartelle, file


def _giro_veloce(prima: dict, noti: list) -> tuple[dict, list, set, int]:
    ""


    cartelle: dict[str, int] = {}
    da_elencare: list[str] = []
    for d, m in prima.items():
        try:
            ora_m = os.stat(d).st_mtime_ns
        except OSError:
            continue
        cartelle[d] = ora_m
        if ora_m != m:
            da_elencare.append(d)
    if PROGETTI not in cartelle and os.path.isdir(PROGETTI):
        cartelle[PROGETTI] = os.stat(PROGETTI).st_mtime_ns
        da_elencare.append(PROGETTI)
    elencate: dict[str, set] = {}
    while da_elencare:
        d = da_elencare.pop()
        try:
            voci = list(os.scandir(d))
        except OSError:
            cartelle.pop(d, None)
            continue
        nomi = set()
        for e in voci:
            if e.is_dir(follow_symlinks=False):
                if e.path not in cartelle:

                    try:
                        cartelle[e.path] = os.stat(e.path).st_mtime_ns
                    except OSError:
                        continue
                    da_elencare.append(e.path)
            elif e.name.endswith(".jsonl"):
                nomi.add(e.path)
        elencate[d] = nomi
    file: list[str] = []
    for p in noti:
        d = os.path.dirname(p)
        if d not in cartelle or (d in elencate and p not in elencate[d]):
            continue
        file.append(p)
    gia = set(file)
    nuovi = {p for nomi in elencate.values() for p in nomi if p not in gia}
    file.extend(sorted(nuovi))
    return cartelle, file, nuovi, len(elencate)


def _voce(v) -> dict | None:
    ""

    if not isinstance(v, list) or len(v) < 3:
        return None
    return {
        "misura": v[0],
        "data": v[1],
        "ha": bool(v[2]),
        "letto": v[3] if len(v) > 3 and isinstance(v[3], int) else None,
        "ino": v[4] if len(v) > 4 and isinstance(v[4], int) else None,
        "pendenti": v[5] if len(v) > 5 and isinstance(v[5], dict) else {},
    }


def _inizio_riga(fh, pos: int) -> int:
    ""
    if pos <= 0:
        return 0
    fh.seek(pos - 1)
    return pos - 1 + len(fh.readline())


def scansiona(tutto: bool = False, ora: float | None = None) -> tuple[list, dict]:
    ""




    ora = time.time() if ora is None else ora
    cache = {} if tutto else _leggi_json(SCANSIONE, {})
    stessa_versione = cache.get("_versione") == VERSIONE_LETTORE
    cartelle_prima = cache.get("_cartelle") if cache.get("_formato") == FORMATO_SCANSIONE else None
    giro_intero_prima = cache.get("_giro_intero")
    intero = (
        tutto
        or not stessa_versione
        or not isinstance(cartelle_prima, dict)
        or not isinstance(giro_intero_prima, (int, float))  # noqa: UP038 py3.9
        or ora - giro_intero_prima > GIRO_INTERO_OGNI_SEC
    )
    noti = [k for k in cache if not k.startswith("_")]
    if intero:
        cartelle, file = _giro_completo()
        nuovi: set = set()
        elencate = len(cartelle)
    else:
        cartelle, file, nuovi, elencate = _giro_veloce(cartelle_prima, noti)
    nuova: dict = {
        "_versione": VERSIONE_LETTORE,
        "_formato": FORMATO_SCANSIONE,
        "_cartelle": cartelle,
        "_giro_intero": ora if intero else giro_intero_prima,
    }
    eventi: list = []
    conti = {
        "transcript": len(file),
        "guardati": 0,
        "letti": 0,
        "con_artifact": 0,
        "saltati": 0,
        "da_capo": 0,
        "byte_letti": 0,
        "cartelle_elencate": elencate,
        "giro_intero": intero,
    }
    riletti: list[str] = []
    da_capo: list[str] = []
    for p in file:
        grezza = cache.get(p)
        if (
            not intero
            and p not in nuovi
            and isinstance(grezza, list)
            and len(grezza) >= 3
            and isinstance(grezza[1], int)
            and ora - grezza[1] / 1e9 > VIVI_SEC
        ):

            nuova[p] = grezza
            conti["saltati"] += 1
            continue
        v = _voce(grezza)
        conti["guardati"] += 1
        try:
            st = os.stat(p)
        except OSError:
            continue
        misura, data, ino = st.st_size, st.st_mtime_ns, st.st_ino
        if (
            v is not None
            and v["misura"] == misura
            and v["data"] == data
            and v["ino"] in (None, ino)
            and (stessa_versione or not v["ha"])
        ):
            nuova[p] = cache[p]
            conti["saltati"] += 1
            continue
        if (
            v is None
            or (v["ino"] is not None and v["ino"] != ino)
            or misura < (v["letto"] if v["letto"] is not None else v["misura"])
            or (not stessa_versione and v["ha"])
        ):

            da, pendenti, ha = 0, {}, False
            da_capo.append(p)
            conti["da_capo"] += 1
        else:
            da, pendenti, ha = v["letto"], v["pendenti"], v["ha"]
        riletti.append(p)
        conti["letti"] += 1
        letto = da
        try:
            with open(p, "rb") as fh:
                if da is None:

                    da = _inizio_riga(fh, max(0, v["misura"] - CODA_MIGRAZIONE))
                    letto = da
                if misura > da:
                    with mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                        dentro = bool(pendenti) or any(mm.find(m, da) != -1 for m in MARCHE_FILE)
                        if not dentro:

                            letto = max(da, mm.rfind(b"\n", da) + 1)
            if misura > da and dentro:
                nuovi_eventi, letto, pendenti = _eventi_dal_file(p, da, pendenti)
                eventi.extend(nuovi_eventi)
                ha = True
                conti["con_artifact"] += 1
            conti["byte_letti"] += max(0, misura - da)
        except (OSError, ValueError) as e:
            _errore(F(f"scansione {p}: {e!r}", f"scan {p}: {e!r}"))
            continue
        except Exception as e:
            _errore(F(f"scansione {p}: {e!r}", f"scan {p}: {e!r}"))
        riga = [misura, data, ha, letto, ino]
        if pendenti:
            riga.append(pendenti)
        nuova[p] = riga
    return eventi, {"cache": nuova, "conti": conti, "riletti": riletti, "da_capo": da_capo}




_RANGO = {"certo": 2, "storico": 1, "non_noto": 0}


def _id_versione(v: dict) -> str:
    ""

    return str(v.get("vid") or v.get("quando") or "")



GEMELLE_S = 30


def _unisci_gemelle(eventi: list) -> list:
    ""

    con_id: dict[str, list] = {}
    for e in eventi:
        if e.get("tipo") == "pubblica" and e.get("vid") and e.get("id"):
            con_id.setdefault(e["id"], []).append(e)
    tenuti = []
    for e in eventi:
        if e.get("tipo") == "pubblica" and not e.get("vid") and e.get("id") in con_id:
            t = _epoch(e.get("quando"))
            vicine = [
                x
                for x in con_id[e["id"]]
                if t is not None
                and _epoch(x.get("quando")) is not None
                and abs(_epoch(x.get("quando")) - t) <= GEMELLE_S
            ]
            if vicine:
                x = min(vicine, key=lambda x: abs(_epoch(x.get("quando")) - t))
                for campo, valore in e.items():
                    if (
                        campo != "chiave"
                        and x.get(campo) in (None, "", {}, [])
                        and valore not in (None, "", {}, [])
                    ):
                        x[campo] = valore
                if e.get("slot"):
                    x["slot"] = x.get("slot") or e["slot"]
                continue
        tenuti.append(e)
    return tenuti


def _unisci_eventi(vecchi: list, nuovi: list) -> list:
    ""
    per_chiave = {}
    for e in vecchi + nuovi:
        k = e.get("chiave")
        if not k:
            continue
        prima = per_chiave.get(k)
        if prima is None:
            per_chiave[k] = e
            continue
        unito = dict(prima)
        for campo, valore in e.items():
            if unito.get(campo) in (None, "", {}, []) and valore not in (None, "", {}, []):
                unito[campo] = valore
        if prima.get("slot") or e.get("slot"):
            unito["slot"] = prima.get("slot") or e.get("slot")
        per_chiave[k] = unito
    return sorted(
        _unisci_gemelle(list(per_chiave.values())),
        key=lambda e: (e.get("quando") or "", e.get("chiave")),
    )


def _titolo_dal_nome(percorso: str | None) -> str:
    ""
    if not percorso:
        return ""
    nome = os.path.splitext(os.path.basename(percorso))[0]
    nome = re.sub(r"[-_]+", " ", nome).strip()
    return nome[:1].upper() + nome[1:] if nome else ""


def _giorno_iso(giorno: str) -> str | None:
    ""
    return f"{giorno}T12:00:00Z" if re.match(r"^\d{4}-\d\d-\d\d$", giorno or "") else None


def _titolo_html(percorso: str | None) -> str:
    if not percorso:
        return ""
    try:
        with open(percorso, "rb") as fh:
            testa = fh.read(65536).decode("utf-8", errors="replace")
    except OSError:
        return ""
    m = re.search(r"<title[^>]*>(.*?)</title>", testa, re.S | re.I)
    if not m:
        return ""
    t = re.sub(r"\s+", " ", m.group(1)).strip()
    return (
        t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#39;", "'")
    )[:160]




_SEGNI_PROGETTO = ("/.worktrees/", "/worktrees/", "/workspaces/", "/Projects/")


def _progetto(cwd: str | None) -> str:
    ""
    if not cwd:
        return ""
    p = cwd.rstrip("/")
    for segno in _SEGNI_PROGETTO:
        if segno in p:
            nome = p.split(segno, 1)[1].split("/")[0]
            break
    else:
        nome = os.path.basename(p)
    if nome.startswith("SBK"):
        return "SBK"
    return nome


class _Gruppi:
    ""

    def __init__(self) -> None:
        self.padre: dict[str, str] = {}

    def trova(self, x: str) -> str:
        self.padre.setdefault(x, x)
        while self.padre[x] != x:
            self.padre[x] = self.padre[self.padre[x]]
            x = self.padre[x]
        return x

    def unisci(self, a: str, b: str) -> None:
        ra, rb = self.trova(a), self.trova(b)
        if ra != rb:
            self.padre[rb] = ra


def componi_registro(eventi: list, storia: Storia | None) -> list:
    ""
    pagine: dict[str, dict] = {}
    gallerie = []
    for e in eventi:
        if e.get("tipo") == "pubblica" and e.get("id"):
            p = pagine.setdefault(e["id"], {"id": e["id"], "url": e.get("url"), "versioni": []})
            p["url"] = e.get("url") or p["url"]
            t = _epoch(e.get("quando"))
            if e.get("slot", {}).get("account"):
                acct, certezza = e["slot"]["account"], "certo"

                come_k = e["slot"].get("come_chiave")
                come_d: dict = {}
                if not come_k:
                    come_k, come_d = _chiave_da_frase(e["slot"].get("come") or "")
                come = _frase_come(come_k, come_d) or e["slot"].get("come") or ""
            elif storia is not None:
                acct, certezza, come_k, come_d = storia.account_chiave(e.get("sessione") or "", t)
                come = _frase_come(come_k, come_d)
            else:
                acct, certezza, come, come_k, come_d = None, "non_noto", "", "", {}
            p["versioni"].append(
                {
                    "n": e.get("versione"),
                    "vid": e.get("vid"),
                    "quando": e.get("quando"),
                    "sessione": e.get("sessione"),
                    "cwd": e.get("cwd"),
                    "principale": e.get("principale"),
                    "files": e.get("files") or {},
                    "titolo_input": e.get("titolo_input") or "",
                    "descrizione": e.get("descrizione") or "",
                    "account": acct,
                    "certezza": certezza,
                    "come": come,
                    "come_chiave": come_k if acct else "",
                    "come_dati": come_d if acct else {},
                    "fonte": e.get("fonte"),
                }
            )
        elif e.get("tipo") == "galleria":
            t = _epoch(e.get("quando"))
            if e.get("slot", {}).get("account"):
                acct, certezza, come_k, come_d = (
                    e["slot"]["account"],
                    "certo",
                    "galleria_in_uso",
                    {},
                )
            elif storia is not None:
                acct, certezza, come_k, come_d = storia.account_chiave(e.get("sessione") or "", t)
            else:
                acct, certezza, come_k, come_d = None, "non_noto", "", {}
            gallerie.append((e, acct, certezza, (come_k, come_d)))
            for pid, info in (e.get("pagine") or {}).items():
                p = pagine.setdefault(pid, {"id": pid, "url": info.get("url"), "versioni": []})
                p.setdefault("titoli_galleria", []).append(
                    (e.get("quando") or "", info.get("titolo"))
                )
                if info.get("aggiornata"):
                    p.setdefault("aggiornate", []).append(info["aggiornata"])

    gruppi = _Gruppi()
    for e, *_ in gallerie:
        ids = list((e.get("pagine") or {}).keys())
        for x in ids[1:]:
            gruppi.unisci(ids[0], x)


    titoli: dict[str, str] = {}
    for pid, p in pagine.items():
        p["versioni"].sort(key=lambda v: (v.get("quando") or "", v.get("n") or 0))
        vers = p["versioni"]
        ultima = vers[-1] if vers else {}
        prima = vers[0] if vers else {}
        titoli_gal = sorted(p.get("titoli_galleria") or [])
        p["_titoli_gal"] = titoli_gal
        titoli[pid] = (
            (titoli_gal[-1][1] if titoli_gal else "")
            or _titolo_html(ultima.get("principale"))
            or ultima.get("titolo_input")
            or prima.get("titolo_input")
            or _titolo_dal_nome(ultima.get("principale") or prima.get("principale"))
            or pid
        )


    prove_gruppo: dict[str, list] = {}
    for e, acct, certezza, (sotto_k, sotto_d) in gallerie:
        ids = list((e.get("pagine") or {}).keys())
        if acct and ids:
            dati = {"sotto": sotto_k, "sotto_dati": sotto_d}
            prove_gruppo.setdefault(gruppi.trova(ids[0]), []).append(
                (
                    _RANGO[certezza],
                    acct,
                    _frase_come("galleria_vista", dati),
                    None,
                    "galleria_vista",
                    dati,
                )
            )
    for pid, p in pagine.items():
        v0 = p["versioni"][0] if p["versioni"] else None
        if v0 and v0.get("account"):
            dati = {"pagina": pid, "titolo": titoli[pid]}
            prove_gruppo.setdefault(gruppi.trova(pid), []).append(
                (
                    _RANGO[v0["certezza"]],
                    v0["account"],
                    _frase_come("stessa_galleria", dati),
                    pid,
                    "stessa_galleria",
                    dati,
                )
            )

    out = []
    for pid, p in pagine.items():
        vers = p["versioni"]
        prima = vers[0] if vers else {}
        ultima = vers[-1] if vers else {}
        titoli_gal = p["_titoli_gal"]

        acct = prima.get("account")
        certezza = prima.get("certezza") or "non_noto"
        come = prima.get("come") or ""
        come_k, come_d = prima.get("come_chiave") or "", prima.get("come_dati") or {}
        if not acct:
            for v in vers[1:]:
                if v.get("account"):
                    acct, certezza, come = v["account"], v["certezza"], v["come"]
                    come_k, come_d = v.get("come_chiave") or "", v.get("come_dati") or {}
                    break

        prove = [x for x in prove_gruppo.get(gruppi.trova(pid), []) if x[3] != pid]
        certi = {x[1] for x in prove if x[0] == 2}
        if len(certi) == 1 and _RANGO.get(certezza, 0) < 2:
            a = next(iter(certi))
            if acct in (None, a):
                motivo = next(x for x in prove if x[0] == 2 and x[1] == a)
                acct, certezza, come, come_k, come_d = a, "certo", motivo[2], motivo[4], motivo[5]
        elif len(certi) > 1:
            p["conflitto"] = sorted(certi)
        if not acct and prove:
            r, a, c, _ref, c_k, c_d = max(prove, key=lambda x: x[0])
            acct, certezza, come, come_k, come_d = a, ("storico" if r < 2 else "certo"), c, c_k, c_d
        sid = ultima.get("sessione") or prima.get("sessione") or ""
        nome_sess = None
        riga = {
            "id": pid,
            "url": p.get("url") or f"https://claude.ai/artifact/{pid}",
            "titolo": titoli[pid],
            "descrizione": ultima.get("descrizione") or prima.get("descrizione") or "",
            "progetto": _progetto(ultima.get("cwd") or prima.get("cwd")),
            "conversazione": nome_sess or "",
            "sessione": sid,
            "account": acct,
            "certezza": certezza if acct else "non_noto",
            "come": come if acct else "",
            "come_chiave": come_k if acct else "",
            "come_dati": come_d if acct else {},

            "prima": prima.get("quando")
            or _giorno_iso(min(p.get("aggiornate") or [""]))
            or (titoli_gal[0][0] if titoli_gal else None),
            "ultima": ultima.get("quando")
            or _giorno_iso(max(p.get("aggiornate") or [""]))
            or (titoli_gal[-1][0] if titoli_gal else None),
            "n_versioni": len(vers),
            "versioni": vers,
            "solo_galleria": not vers,
        }
        if p.get("conflitto"):
            riga["conflitto"] = p["conflitto"]
        out.append(riga)
    out.sort(key=lambda r: r.get("ultima") or "", reverse=True)
    return out





def _stato_dei_file(versioni: list) -> tuple[str | None, dict]:
    ""
    files: dict[str, str | None] = {}
    principale = None
    for v in versioni:
        for pub, src in (v.get("files") or {}).items():
            files[pub] = src
        if v.get("principale"):
            principale = v["principale"]
    return principale, {k: v for k, v in files.items() if v}


def _scheletro(contenuto: bytes) -> bytes:
    ""
    testa = contenuto[:2048].lstrip().lower()
    if testa.startswith(b"<!doctype") or testa.startswith(b"<html"):
        return contenuto
    return (
        b'<!doctype html>\n<html lang="it">\n<head>\n<meta charset="utf-8">\n'
        b'<meta name="viewport" content="width=device-width, initial-scale=1">\n</head>\n<body>\n'
        + contenuto
        + b"\n</body>\n</html>\n"
    )


def copia_pagina(riga: dict, ultimo_uso: dict) -> dict:
    ""

    vers = riga.get("versioni") or []
    if not vers:
        return {}
    principale, files = _stato_dei_file(vers)
    ultima = vers[-1]
    if not principale:
        return {}
    cartella = os.path.join(BASE, riga["id"])
    meta_p = os.path.join(cartella, "copia.json")
    meta = _leggi_json(meta_p, {})
    pagina_locale = os.path.join(cartella, "_pagina.html")
    if meta.get("versione_id", meta.get("vid")) == _id_versione(ultima) and os.path.exists(
        pagina_locale
    ):
        return {k: meta.get(k) for k in ("copia", "copia_vid", "copia_quando", "copia_dopo")}

    def nostro(src: str) -> bool:
        u = ultimo_uso.get(os.path.realpath(src))
        return u is None or u == riga["id"]

    if not os.path.isfile(principale) or not nostro(principale):
        return {}
    try:
        if os.path.getsize(principale) > TETTO_FILE:
            return {}
        os.makedirs(cartella, exist_ok=True)
        with open(principale, "rb") as fh:
            grezzo = fh.read()
        nome = os.path.basename(principale)
        with open(os.path.join(cartella, nome), "wb") as fh:
            fh.write(grezzo)
        with open(pagina_locale, "wb") as fh:
            fh.write(_scheletro(grezzo))
        totale = len(grezzo)
        for pub, src in files.items():
            if not src or not os.path.isfile(src) or not nostro(src):
                continue
            rel = os.path.normpath(pub).lstrip("/")
            if rel.startswith(".."):
                continue
            dim = os.path.getsize(src)
            if dim > TETTO_FILE or totale + dim > TETTO_PAGINA:
                continue
            dest = os.path.join(cartella, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(src, dest)
            totale += dim
        mtime = os.path.getmtime(principale)
        pubblicata = _epoch(ultima.get("quando")) or 0
        campi = {
            "copia": os.path.relpath(pagina_locale, BASE),
            "copia_vid": ultima.get("vid"),
            "copia_quando": _iso(time.time()),

            "copia_dopo": bool(pubblicata and mtime > pubblicata + 120),
        }
        _scrivi_json(
            meta_p, {"vid": ultima.get("vid"), "versione_id": _id_versione(ultima), **campi}
        )
        return campi
    except Exception as e:
        _errore(F(f"copia {riga.get('id')}: {e!r}", f"copy {riga.get('id')}: {e!r}"))
        return {}


def _ultimo_uso(registro: list) -> dict:
    ""
    usi = []
    for r in registro:
        for v in r.get("versioni") or []:
            for src in [v.get("principale"), *(v.get("files") or {}).values()]:
                if src:
                    usi.append((v.get("quando") or "", os.path.realpath(src), r["id"]))
    out = {}
    for _q, src, pid in sorted(usi):
        out[src] = pid
    return out


def _applica_copie(registro: list) -> None:
    usi = _ultimo_uso(registro)
    for r in registro:
        r.update(copia_pagina(r, usi))
        if not r.get("copia"):
            locale = os.path.join(BASE, r["id"], "_pagina.html")
            meta = _leggi_json(os.path.join(BASE, r["id"], "copia.json"), {})
            if os.path.exists(locale) and meta:

                r.update({k: meta.get(k) for k in ("copia", "copia_vid", "copia_quando")})
                r["copia_vecchia"] = meta.get("versione_id", meta.get("vid")) != _id_versione(
                    (r.get("versioni") or [{}])[-1]
                )





def ricostruisci(tutto: bool = False, copie: bool = True) -> dict:
    t0 = time.time()
    nuovi, scan = scansiona(tutto=tutto)
    da_capo = set(scan["da_capo"])
    with _Lucchetto():



        vecchi = [e for e in _leggi_jsonl(EVENTI) if e.get("transcript") not in da_capo]
        eventi = _unisci_eventi(vecchi, nuovi)
        _scrivi_jsonl(EVENTI, eventi)
        registro = componi_registro(eventi, Storia())
        if copie:
            _applica_copie(registro)
        _scrivi_jsonl(REGISTRO, registro)
        _scrivi_json(SCANSIONE, scan["cache"])
    conti_cert: dict[str, int] = {}
    conti_acct: dict[str, int] = {}
    for r in registro:
        conti_cert[r["certezza"]] = conti_cert.get(r["certezza"], 0) + 1
        conti_acct[r.get("account") or F("non noto", "unknown")] = (
            conti_acct.get(r.get("account") or F("non noto", "unknown"), 0) + 1
        )
    return {
        "ok": True,
        "secondi": round(time.time() - t0, 1),
        "scansione": scan["conti"],
        "eventi_nuovi": len(nuovi),
        "eventi": len(eventi),
        "pagine": len(registro),
        "per_certezza": conti_cert,
        "per_account": dict(sorted(conti_acct.items(), key=lambda x: -x[1])),
        "con_copia": sum(1 for r in registro if r.get("copia")),
        "solo_galleria": sum(1 for r in registro if r.get("solo_galleria")),
        "conflitti": [r["id"] for r in registro if r.get("conflitto")],
    }


def ricostruisci_in_sottofondo(
    ora: float | None = None, minimo: float = RICOSTRUZIONE_OGNI_SEC
) -> bool:
    ""

    ora = time.time() if ora is None else ora
    try:
        if ora - os.path.getmtime(SCANSIONE) < minimo:
            return False
    except OSError:
        pass
    try:
        os.makedirs(BASE, exist_ok=True)
        with open(LOG_RICOSTRUZIONE, "a") as log:
            subprocess.Popen(
                ["/usr/bin/python3", os.path.abspath(__file__), "ricostruisci-staccata"],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
                close_fds=True,
            )
        return True
    except Exception as e:
        _errore(F(f"ricostruzione in sottofondo: {e!r}", f"background rebuild: {e!r}"))
        return False


def _ricostruisci_staccata() -> int:
    ""
    os.makedirs(BASE, exist_ok=True)
    with open(LOCK_RICOSTRUZIONE, "a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0
        try:
            out = ricostruisci(copie=True)
            scan = out.get("scansione") or {}
            dettaglio = ""
            if scan:
                dettaglio = F(
                    f", {'giro intero' if scan.get('giro_intero') else 'giro veloce'}, "
                    f"{scan.get('guardati', 0)} file guardati, {scan.get('letti', 0)} letti, "
                    f"{round(scan.get('byte_letti', 0) / 1e6, 1)} MB",
                    f", {'full scan' if scan.get('giro_intero') else 'quick scan'}, "
                    f"{scan.get('guardati', 0)} files looked at, {scan.get('letti', 0)} read, "
                    f"{round(scan.get('byte_letti', 0) / 1e6, 1)} MB",
                )
            print(
                F(
                    f"{time.strftime('%Y-%m-%d %H:%M:%S')} ricostruzione: {out['pagine']} pagine, "
                    f"{out['eventi_nuovi']} eventi nuovi, {out['secondi']} s{dettaglio}",
                    f"{time.strftime('%Y-%m-%d %H:%M:%S')} rebuild: {out['pagine']} pages, "
                    f"{out['eventi_nuovi']} new events, {out['secondi']} s{dettaglio}",
                ),
                flush=True,
            )
        except Exception as e:
            _errore(F(f"ricostruzione staccata: {e!r}", f"detached rebuild: {e!r}"))
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)
    return 0


def registra(grezzo: str) -> None:
    ""
    try:
        d = json.loads(grezzo)
    except Exception:
        return
    if not isinstance(d, dict):
        return
    nome = d.get("tool_name") or ""
    if nome != "Artifact" and nome not in STRUMENTI_PUBBLICA:
        return
    inp = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    testo = _testo(d.get("tool_response"))
    sid = d.get("session_id") or ""
    cwd = d.get("cwd") or None
    ora = time.time()
    e = _evento_pubblica(nome, inp, testo, ora, sid, cwd, "hook") or _evento_galleria(
        nome, inp, testo, ora, sid, cwd, "hook"
    )
    if not e:
        return
    with _Lucchetto():
        eventi = _unisci_eventi(_leggi_jsonl(EVENTI), [e])
        _scrivi_jsonl(EVENTI, eventi)

        vecchio = {r["id"]: r for r in _leggi_jsonl(REGISTRO)}
        nuovo = componi_registro(eventi, None)
        toccati = {e["id"]} if e.get("tipo") == "pubblica" else set((e.get("pagine") or {}).keys())
        for r in nuovo:
            v = vecchio.get(r["id"])
            if r["id"] not in toccati and v:
                continue
            if v and _RANGO.get(v.get("certezza"), 0) > _RANGO.get(r.get("certezza"), 0):
                for k in ("account", "certezza", "come", "come_chiave", "come_dati"):
                    r[k] = v.get(k)
            if e.get("tipo") == "pubblica" and r["id"] == e["id"]:
                r.update(copia_pagina(r, _ultimo_uso(nuovo)))
            else:
                for k in ("copia", "copia_vid", "copia_quando", "copia_dopo", "copia_vecchia"):
                    if v and v.get(k) is not None:
                        r[k] = v[k]
            vecchio[r["id"]] = r
        righe = sorted(vecchio.values(), key=lambda r: r.get("ultima") or "", reverse=True)
        _scrivi_jsonl(REGISTRO, righe)





def _locale(iso: str | None) -> datetime.datetime | None:
    t = _epoch(iso)
    return datetime.datetime.fromtimestamp(t).astimezone() if t is not None else None


def _quando_testo(d: datetime.datetime | None) -> str:
    if not d:
        return ""
    oggi = datetime.datetime.now().astimezone().date()
    g = d.date()
    if g == oggi:
        return L(f"oggi alle {d:%H:%M}", f"today at {d:%H:%M}")
    if g == oggi - datetime.timedelta(days=1):
        return L(f"ieri alle {d:%H:%M}", f"yesterday at {d:%H:%M}")
    art = f"l'{g.day}" if g.day in (1, 8, 11) else f"il {g.day}"
    return L(f"{art} {MESI[g.month - 1]}", f"{MESI_EN[g.month - 1]} {g.day}")


def _gruppo_data(d: datetime.datetime | None) -> tuple[int, str]:
    if not d:
        return 9, L("Senza data", "No date")
    giorni = (datetime.datetime.now().astimezone().date() - d.date()).days
    if giorni <= 0:
        return 0, L("Oggi", "Today")
    if giorni == 1:
        return 1, L("Ieri", "Yesterday")
    if giorni < 7:
        return 2, L("Questa settimana", "This week")
    if giorni < 31:
        return 3, L("Questo mese", "This month")
    return 4, L("Prima", "Earlier")


def _del(d: datetime.datetime | None) -> str:
    ""
    if not d:
        return L("senza data", "no date")
    giorni = (datetime.datetime.now().astimezone().date() - d.date()).days
    if giorni == 0:
        return L(f"di oggi alle {d:%H:%M}", f"from today at {d:%H:%M}")
    if giorni == 1:
        return L(f"di ieri alle {d:%H:%M}", f"from yesterday at {d:%H:%M}")
    art = "dell'" if d.day in (8, 11) else "del "
    return L(
        f"{art}{d.day} {MESI[d.month - 1]} alle {d:%H:%M}",
        f"from {MESI_EN[d.month - 1]} {d.day} at {d:%H:%M}",
    )


def _metti_famiglie(pagine: list, famiglia_di: dict) -> None:
    ""


    gruppi: dict[str, list] = {}
    for p in pagine:
        gruppi.setdefault(famiglia_di.get(p["id"], p["id"]), []).append(p)
    for membri in gruppi.values():
        capo = max(membri, key=lambda p: (p["principale"], p["quando"]))
        for p in membri:
            p["famiglia"] = capo["id"] if len(membri) > 1 else ""
            p["capofamiglia"] = p is capo
            p["versioni_famiglia"] = []
        contano = len(membri) if len(membri) > 1 else capo["versioni"]
        if len(membri) > 1:
            capo["versioni_famiglia"] = [
                {
                    "id": p["id"],
                    "url": p["url"],
                    "titolo": p["titolo"],
                    "quando": p["quando"],
                    "account": p["account"],
                    "principale": p["principale"],
                    "copia": p["copia"],
                    "frase": L(f"Versione {_del(p['_d'])}, ", f"Version {_del(p['_d'])}, ")
                    + (
                        sul_principale()
                        if p["principale"]
                        else (p["dove"] or L("account non noto", "unknown account"))
                    ),
                }
                for p in sorted(membri, key=lambda p: p["quando"], reverse=True)
            ]

            if capo["raccolta"]:
                capo["titolo"] = RACCOLTE[capo["raccolta"]]["nome"]
        for p in membri:
            n = contano if p is capo else p["versioni"]
            p["contesto"] = ", ".join(
                p["_contesto"] + ([L(f"{n} versioni", f"{n} versions")] if n > 1 else [])
            )

            coda = ([L(f"{n} versioni", f"{n} versions")] if n > 1 else []) + (
                [p["dove"]] if p["dove"] else []
            )
            p["riga"] = " · ".join(p["_breve"] + coda)

            p["_coda_riga"] = coda



            p["testa"] = " · ".join(p["_contesto"] + [p["dove"] or sul_principale()])
    for p in pagine:
        for k in ("_contesto", "_breve", "_d"):
            p.pop(k, None)


def _quando_breve(d: datetime.datetime | None) -> str:
    ""
    if not d:
        return ""
    oggi = datetime.datetime.now().astimezone().date()
    if d.date() == oggi:
        return f"{d:%H:%M}"
    if d.date() == oggi - datetime.timedelta(days=1):
        return L(f"ieri {d:%H:%M}", f"yesterday {d:%H:%M}")
    breve = L(f"{d.day} {MESI[d.month - 1][:3]}", f"{MESI_EN[d.month - 1][:3]} {d.day}")
    return breve if d.year == oggi.year else f"{breve} {d.year}"


def _solo_online(chi: str) -> str:
    ""
    return L(
        f"Questa pagina si apre solo online, con {chi or 'il tuo account Claude'}.",
        f"This page opens only online, with {chi or 'your Claude account'}.",
    )


def _frase_certezza(certezza: str, come: str) -> str:
    return ""










NOMI_PARTENZA = {
    "organizzazioni": {
        "personal": {"it": "Personale", "en": "Personal"},
    },
    "progetti": {},



    "account": {
    },
}

ORDINE_IN_FONDO = 99999




VERBI = (
    "fissa",
    "sfissa",
    "nascondi",
    "mostra",
    "tag",
    "togli-tag",
    "chiudi",
    "riapri",
    "nessun-progetto",
    "proponi",
)

PERCHE_MAX = 200
VERSO_MAX = 120


STATI_FERMI = ("fermo", "pausa")
_CACHE: dict = {}


def _organizzazioni() -> tuple[dict, dict]:
    ""

    if "organizzazioni" in _CACHE:
        return _CACHE["organizzazioni"]
    nomi: dict = {}
    repo: dict = {}
    d = _leggi_json(ORGANIZZAZIONI, None)
    voci = d.get("organizations") if isinstance(d, dict) else None
    if not isinstance(voci, list):
        _errore(
            F(
                f"registro delle organizzazioni illeggibile: {ORGANIZZAZIONI}",
                f"organizations register unreadable: {ORGANIZZAZIONI}",
            )
        )
        voci = []
    for o in voci:
        if not isinstance(o, dict) or not isinstance(o.get("slug"), str) or not o["slug"]:
            continue
        slug = o["slug"]
        names = [n for n in o.get("names") or [] if isinstance(n, str) and n]
        nomi[slug] = names[0] if names else ""
        for x in list(o.get("repos") or []) + names:
            if isinstance(x, str) and x:
                repo.setdefault(os.path.basename(x.rstrip("/")).lower(), slug)
    _CACHE["organizzazioni"] = (nomi, repo)
    return nomi, repo


def _nomi_posti() -> dict:
    ""

    if "nomi_posti" not in _CACHE:
        d = _leggi_json(NOMI_POSTI, None)
        uniti = {k: dict(v) for k, v in NOMI_PARTENZA.items()}
        if isinstance(d, dict):
            for k, v in d.items():
                if isinstance(v, dict) and isinstance(uniti.get(k), dict):
                    uniti[k].update(v)
                else:
                    uniti[k] = v
        _CACHE["nomi_posti"] = uniti
    return _CACHE["nomi_posti"]


def _in_lingua(v) -> str:
    ""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return str(L(v.get("it") or v.get("en") or "", v.get("en") or v.get("it") or ""))
    return ""


def nome_account_principale() -> str:
    ""

    nomi = _nomi_posti().get("account")
    if not ACCOUNT_PRINCIPALE or not isinstance(nomi, dict):
        return ""
    return _in_lingua(nomi.get(ACCOUNT_PRINCIPALE)).strip()


def sul_principale() -> str:
    ""
    nome = nome_account_principale()
    return TESTI["sul_principale_nome"].format(nome=nome) if nome else TESTI["sul_principale"]


def _leggibile(nome: str) -> str:
    ""
    s = re.sub(r"[-_]+", " ", str(nome or "")).strip()
    return s[:1].upper() + s[1:] if s[:1].islower() else s


def _nome_organizzazione(slug: str) -> str:
    ""
    if not slug:
        return ""
    n = _in_lingua((_nomi_posti().get("organizzazioni") or {}).get(slug))
    if n:
        return n
    n = _organizzazioni()[0].get(slug) or ""
    return n[:1].upper() + n[1:] if n and n == n.lower() else n


def _nome_progetto(slug: str, progetto: str) -> str:
    ""
    if not progetto:
        return ""
    n = _in_lingua((_nomi_posti().get("progetti") or {}).get(f"{slug}/{progetto}"))
    return n or _leggibile(progetto)


def _posto_dal_percorso(r: dict, conosciute: set) -> tuple[str, str] | None:
    ""

    for v in reversed(r.get("versioni") or []):
        for p in [v.get("principale"), *(v.get("files") or {}).values()]:
            m = RX_POSTO.search(p) if isinstance(p, str) else None
            if m and m.group(1) in conosciute:
                return m.group(1), m.group(2)
    return None


def _posto_dalla_cartella(r: dict, repo: dict) -> tuple[str, str] | None:
    ""

    for v in reversed(r.get("versioni") or []):
        nome = _progetto(v.get("cwd"))
        if not nome or nome == "SBK":
            continue
        slug = repo.get(nome.lower())
        if slug:
            return slug, nome
    return None


def _perche_senza_posto(r: dict) -> str:
    if r.get("solo_galleria") or not r.get("versioni"):
        return "galleria"
    for v in r.get("versioni") or []:
        if RX_PASSAGGIO.match(str(v.get("principale") or "")):
            return "passaggio"
    return "altro"


def _posti(registro: list) -> dict:
    ""

    nomi_reg, repo = _organizzazioni()
    conosciute = set(nomi_reg) | set(_nomi_posti().get("organizzazioni") or {})
    out: dict = {}
    per_sessione: dict = {}
    for r in registro:
        p = _posto_dal_percorso(r, conosciute)
        if p:
            out[r["id"]] = {"org": p[0], "progetto": p[1], "da": "percorso", "perche": ""}
            for v in r.get("versioni") or []:
                if v.get("sessione"):
                    conti = per_sessione.setdefault(v["sessione"], {})
                    conti[p] = conti.get(p, 0) + 1
    for r in registro:
        if r["id"] in out:
            continue
        conti: dict = {}
        for v in r.get("versioni") or []:
            for p, n in (per_sessione.get(v.get("sessione") or "") or {}).items():
                conti[p] = conti.get(p, 0) + n
        if conti:
            p = max(conti.items(), key=lambda x: (x[1], x[0]))[0]
            out[r["id"]] = {"org": p[0], "progetto": p[1], "da": "sessione", "perche": ""}
            continue
        p = _posto_dalla_cartella(r, repo)
        if p:
            out[r["id"]] = {"org": p[0], "progetto": p[1], "da": "cartella", "perche": ""}
            continue
        out[r["id"]] = {"org": "", "progetto": "", "da": "", "perche": _perche_senza_posto(r)}
    return out


def _gruppo_tempo(d, oggi: datetime.date | None = None) -> tuple[int, str]:
    ""



    if d is None:
        return ORDINE_IN_FONDO, L("Senza data", "No date")
    oggi = oggi or datetime.datetime.now().astimezone().date()
    g = d.date() if isinstance(d, datetime.datetime) else d
    giorni = (oggi - g).days
    if giorni <= 0:
        return 0, L("Oggi", "Today")
    if giorni == 1:
        return 1, L("Ieri", "Yesterday")
    lunedi = oggi - datetime.timedelta(days=oggi.weekday())
    if g >= lunedi:
        return (oggi - lunedi).days, L("Questa settimana", "This week")
    if g >= lunedi - datetime.timedelta(days=7):
        return (oggi - lunedi).days + 7, L("La settimana scorsa", "Last week")
    primo_mese_prima = (oggi.replace(day=1) - datetime.timedelta(days=1)).replace(day=1)
    if g >= primo_mese_prima:
        lun = g - datetime.timedelta(days=g.weekday())
        return (oggi - lun).days, L(
            f"Settimana del {lun.day} {MESI[lun.month - 1]}",
            f"Week of {MESI_EN[lun.month - 1]} {lun.day}",
        )
    nome = _mese(g.month)
    nome = nome[:1].upper() + nome[1:]
    if g.year != oggi.year:
        nome = f"{nome} {g.year}"
    return (oggi - g.replace(day=1)).days, nome


class _LucchettoScelte:
    ""

    def __enter__(self):
        os.makedirs(SCELTE_DIR, exist_ok=True)
        self.fh = open(SCELTE_LOCK, "a")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        try:
            fcntl.flock(self.fh, fcntl.LOCK_UN)
        finally:
            self.fh.close()


def _scelte_vuote() -> dict:
    return {"schema": SCHEMA_SCELTE, "aggiornato": None, "pagine": {}}


def _scelte_valide(d) -> bool:
    return (
        isinstance(d, dict)
        and isinstance(d.get("schema"), int)
        and isinstance(d.get("pagine"), dict)
        and all(isinstance(v, dict) for v in d["pagine"].values())
    )


def _scelte_dalla_storia() -> dict:
    ""
    d = _scelte_vuote()
    for riga in _leggi_jsonl(SCELTE_STORIA):
        pid = riga.get("id") if isinstance(riga, dict) else None
        if not isinstance(pid, str) or not pid:
            continue
        dopo = riga.get("dopo")
        if isinstance(dopo, dict) and dopo:
            d["pagine"][pid] = dopo
        else:
            d["pagine"].pop(pid, None)
        d["aggiornato"] = riga.get("ora")
    return d


def _leggi_scelte(dentro: bool = False) -> tuple[dict, str]:
    ""


    if not os.path.exists(SCELTE):
        return _scelte_vuote(), ""
    d = _leggi_json(SCELTE, None)
    if _scelte_valide(d):
        return d, ("nuovo" if d["schema"] > SCHEMA_SCELTE else "")

    def ripara() -> dict:
        if _scelte_valide(_leggi_json(SCELTE, None)) or not os.path.exists(SCELTE):
            return _leggi_json(SCELTE, None) or _scelte_vuote()
        rotto = f"{SCELTE}.rotto-{datetime.datetime.now():%Y%m%d-%H%M%S}"
        os.replace(SCELTE, rotto)
        nuove = _scelte_dalla_storia()
        _scrivi_json(SCELTE, nuove)
        _errore(
            F(
                f"scelte delle pagine illeggibili: tenute in {os.path.basename(rotto)}, rifatte dalla storia",
                f"page choices unreadable: kept in {os.path.basename(rotto)}, rebuilt from the history",
            )
        )
        return nuove

    try:
        if dentro:
            return ripara(), ""
        with _LucchettoScelte():
            return ripara(), ""
    except Exception as e:
        _errore(F(f"scelte delle pagine: {e!r}", f"page choices: {e!r}"))
        return _scelte_dalla_storia(), ""


def _nome_tag(valore) -> str | None:
    ""

    s = unicodedata.normalize("NFC", str(valore or "")).strip()
    if not 1 <= len(s) <= TAG_MAX:
        return None
    if any(unicodedata.category(c).startswith("C") for c in s):
        return None
    return s


def _scelte_famiglia(scelte: dict, membri: list) -> dict:
    ""


    tag: list = []
    visti: set = set()
    ultimo = ("", "")
    chiusa = ("", None)
    nessun = False
    proposta: tuple = ("", None)
    for pid in membri:
        v = (scelte.get("pagine") or {}).get(pid) or {}
        for t in v.get("tag") or []:
            if isinstance(t, str) and t.casefold() not in visti:
                visti.add(t.casefold())
                tag.append(t)
        for chi in ("fissata", "nascosta"):
            if v.get(chi):
                ora = str(v.get(f"{chi}_il") or "")
                if ora >= ultimo[0]:
                    ultimo = (ora, chi)
        if v.get("chiusa"):
            ora = str(v.get("chiusa_il") or "")
            if chiusa[1] is None or ora >= chiusa[0]:
                chiusa = (ora, str(v.get("chiusa_perche") or ""))
        nessun = nessun or bool(v.get("nessun_progetto"))
        pr = v.get("proposta")
        if isinstance(pr, dict) and pr.get("verso"):
            ora = str(pr.get("il") or "")
            if proposta[1] is None or ora >= proposta[0]:
                proposta = (ora, pr)
    return {
        "fissata": ultimo[1] == "fissata",
        "nascosta": ultimo[1] == "nascosta",
        "tag": tag,
        "chiusa": chiusa[1] is not None,
        "chiusa_perche": chiusa[1] or "",
        "nessun_progetto": nessun,
        "proposta": proposta[1],
    }


def _una_riga(valore, massimo: int) -> str | None:
    ""

    s = unicodedata.normalize("NFC", str(valore or "")).strip()
    if len(s) > massimo or any(unicodedata.category(c).startswith("C") for c in s):
        return None
    return s


def _applica_gesto(
    scelte: dict,
    membri: list,
    pid: str,
    verbo: str,
    valore: str,
    ora: str,
    altro: dict | None = None,
) -> dict:
    ""


    pagine = scelte.setdefault("pagine", {})
    prima = {m: json.loads(json.dumps(pagine.get(m) or {})) for m in membri}

    def voce(m: str) -> dict:
        return pagine.setdefault(m, {})

    if verbo == "fissa":
        voce(pid).update({"fissata": True, "fissata_il": ora})
        for m in membri:
            voce(m).pop("nascosta", None)
            voce(m).pop("nascosta_il", None)
    elif verbo == "nascondi":
        voce(pid).update({"nascosta": True, "nascosta_il": ora})
        for m in membri:
            voce(m).pop("fissata", None)
            voce(m).pop("fissata_il", None)
    elif verbo == "sfissa":
        for m in membri:
            voce(m).pop("fissata", None)
            voce(m).pop("fissata_il", None)
    elif verbo == "mostra":
        for m in membri:
            voce(m).pop("nascosta", None)
            voce(m).pop("nascosta_il", None)
    elif verbo == "tag":
        noti = {
            t.casefold(): t
            for v in pagine.values()
            for t in (v.get("tag") or [])
            if isinstance(t, str)
        }
        nome = noti.get(valore.casefold(), valore)
        famiglia = _scelte_famiglia(scelte, membri)["tag"]
        if nome.casefold() not in {t.casefold() for t in famiglia}:
            voce(pid)["tag"] = [*(voce(pid).get("tag") or []), nome]
    elif verbo == "togli-tag":
        for m in membri:
            resto = [t for t in voce(m).get("tag") or [] if t.casefold() != valore.casefold()]
            if resto:
                voce(m)["tag"] = resto
            else:
                voce(m).pop("tag", None)
    elif verbo == "chiudi":
        voce(pid).update({"chiusa": True, "chiusa_il": ora, "chiusa_perche": valore})
    elif verbo == "nessun-progetto":
        voce(pid).update({"nessun_progetto": True, "nessun_progetto_il": ora})
    elif verbo == "riapri":
        for m in membri:
            for k in (
                "chiusa",
                "chiusa_il",
                "chiusa_perche",
                "nessun_progetto",
                "nessun_progetto_il",
            ):
                voce(m).pop(k, None)
    elif verbo == "proponi":
        altro = altro or {}
        voce(pid)["proposta"] = {
            "verso": valore,
            "perche": altro.get("perche") or "",
            "fonte": altro.get("fonte") or "",
            "il": ora,
        }
    cambi = {}
    for m in membri:
        if not pagine.get(m):
            pagine.pop(m, None)
        dopo = pagine.get(m) or {}
        if dopo != prima[m]:
            cambi[m] = (prima[m], dopo)
    return cambi


def esegui(argv: list) -> dict:
    ""


    verbo = argv[0] if argv else ""
    pid = argv[1] if len(argv) > 1 else ""
    esito = {"ok": False, "gesto": verbo, "id": pid, "frase": ""}
    valore = ""
    altro: dict = {}
    if verbo == "ferme":


        try:
            f = ferme()
            esito["ok"] = True
        except Exception as e:
            _errore(F(f"pagine ferme: {e!r}", f"stalled pages: {e!r}"))
            f = None
            esito["frase"] = TESTI["ferme_non_lette"]
        return {**stato(), "esito": esito, **({"ferme": f} if f is not None else {})}
    if verbo not in VERBI:
        esito["frase"] = TESTI["scelta_non_salvata"]
        return {**stato(), "esito": esito}
    if verbo in ("tag", "togli-tag"):
        valore = _nome_tag(argv[2] if len(argv) > 2 else "") or ""
        if not valore:
            esito["frase"] = TESTI["tag_non_valido"]
            return {**stato(), "esito": esito}
    if verbo == "chiudi":
        v = _una_riga(argv[2] if len(argv) > 2 else "", PERCHE_MAX)
        if v is None:
            esito["frase"] = TESTI["perche_non_valido"]
            return {**stato(), "esito": esito}
        valore = v
    if verbo == "proponi":
        parti = [
            _una_riga(argv[k] if len(argv) > k else "", m)
            for k, m in ((2, VERSO_MAX), (3, PERCHE_MAX), (4, PERCHE_MAX))
        ]
        if not parti[0] or parti[1] is None or parti[2] is None:
            esito["frase"] = TESTI["proposta_non_valida"]
            return {**stato(), "esito": esito}
        valore, altro = parti[0], {"perche": parti[1], "fonte": parti[2]}
    registro = _leggi_jsonl(REGISTRO)
    if not any(r.get("id") == pid for r in registro):
        esito["frase"] = TESTI["pagina_sparita"]
        return {**stato(), "esito": esito}
    try:
        with _LucchettoScelte():
            scelte, come_sono = _leggi_scelte(dentro=True)
            if come_sono == "nuovo":
                esito["frase"] = TESTI["scelte_nuove"]
                return {**stato(), "esito": esito}
            famiglia_di = _famiglie(registro)
            membri = [r["id"] for r in registro if famiglia_di.get(r["id"]) == famiglia_di.get(pid)]
            ora = _iso(time.time())
            cambi = _applica_gesto(scelte, membri, pid, verbo, valore, ora, altro)
            if cambi:
                scelte["schema"] = SCHEMA_SCELTE
                scelte["aggiornato"] = ora
                os.makedirs(SCELTE_DIR, exist_ok=True)
                with open(SCELTE_STORIA, "a", encoding="utf-8") as fh:
                    for m, (prima, dopo) in cambi.items():
                        riga = {
                            "ora": ora,
                            "gesto": verbo,
                            "id": m,
                            "valore": valore,
                            "prima": prima,
                            "dopo": dopo,
                        }
                        fh.write(json.dumps(riga, ensure_ascii=False) + "\n")
                _scrivi_json(SCELTE, scelte)
            esito["ok"] = True
    except Exception as e:
        _errore(F(f"gesto {verbo} {pid}: {e!r}", f"gesture {verbo} {pid}: {e!r}"))
        esito["frase"] = TESTI["scelta_non_salvata"]
    return {**stato(), "esito": esito}


def _metti_posti_e_scelte(pagine: list, registro: list, famiglia_di: dict) -> dict:
    ""

    testa: dict = {"organizzazioni": [], "tag_noti": [], "nascoste": 0}
    try:
        posti = _posti(registro)
    except Exception as e:
        _errore(F(f"posti delle pagine: {e!r}", f"page places: {e!r}"))
        posti = {}
    try:
        scelte, _ = _leggi_scelte()
    except Exception as e:
        _errore(F(f"scelte delle pagine: {e!r}", f"page choices: {e!r}"))
        scelte = _scelte_vuote()
    membri: dict = {}
    for p in pagine:
        membri.setdefault(famiglia_di.get(p["id"], p["id"]), []).append(p["id"])
    frasi_perche = {
        "galleria": TESTI["posto_galleria"],
        "passaggio": TESTI["posto_passaggio"],
        "altro": TESTI["posto_altro"],
    }
    for p in pagine:
        posto = posti.get(p["id"]) or {"org": "", "progetto": "", "da": "", "perche": ""}
        p["organizzazione"] = posto["org"]
        p["nome_organizzazione"] = _nome_organizzazione(posto["org"])
        p["progetto_posto"] = posto["progetto"]
        p["nome_progetto"] = _nome_progetto(posto["org"], posto["progetto"])
        p["posto_da"] = posto["da"]
        p["posto_perche"] = posto["perche"]
        p["posto_frase"] = frasi_perche.get(posto["perche"], "")
        p.update(_scelte_famiglia(scelte, membri.get(famiglia_di.get(p["id"], p["id"]), [p["id"]])))
    capi = [p for p in pagine if p.get("capofamiglia") is not False]
    a_vista = [p for p in capi if not p["nascosta"]]
    testa["nascoste"] = sum(1 for p in capi if p["nascosta"])
    conti_tag: dict = {}
    for p in a_vista:
        for t in p["tag"]:
            conti_tag[t] = conti_tag.get(t, 0) + 1
    testa["tag_noti"] = [
        {"nome": t, "pagine": n}
        for t, n in sorted(conti_tag.items(), key=lambda x: (-x[1], x[0].casefold()))
    ]
    organizzazioni: dict = {}
    for p in a_vista:
        if not p["organizzazione"]:
            continue
        o = organizzazioni.setdefault(
            p["organizzazione"],
            {
                "id": p["organizzazione"],
                "nome": p["nome_organizzazione"],
                "pagine": 0,
                "progetti": {},
                "_q": "",
            },
        )
        o["pagine"] += 1
        o["_q"] = max(o["_q"], p["quando"] or "")
        pr = o["progetti"].setdefault(
            p["progetto_posto"],
            {"id": p["progetto_posto"], "nome": p["nome_progetto"], "pagine": 0, "_q": ""},
        )
        pr["pagine"] += 1
        pr["_q"] = max(pr["_q"], p["quando"] or "")
    ordinate = sorted(organizzazioni.values(), key=lambda o: (o["_q"], o["nome"]), reverse=True)
    for o in ordinate:
        progetti = sorted(o["progetti"].values(), key=lambda x: (x["_q"], x["nome"]), reverse=True)
        for pr in progetti:
            pr.pop("_q", None)
        o["progetti"] = progetti
        o.pop("_q", None)
    testa["organizzazioni"] = ordinate
    return testa










def _progetti_delle_pagine() -> tuple[dict, dict]:
    ""


    import sb_progetti as SP

    P, _seg, R, ora, imp = SP.leggi()
    out: dict = {}
    for pid, p in P.items():
        c = (R.get("progetti") or {}).get(pid) or {}
        st = c.get("stato") or {}
        voce = {
            "id": pid,
            "codice": str(p.get("codice") or ""),
            "nome": str(p.get("nome") or ""),
            "stato": str(st.get("chiave") or ""),
            "parola": str(st.get("parola") or ""),
            "visibile": bool(SP._visibile(p)),
        }
        for o in c.get("pagine") or []:
            u = str(o.get("dove") or "")
            for k in {u, SP._norm_url(u) or ""} - {""}:
                if all(x["id"] != pid for x in out.get(k, [])):
                    out.setdefault(k, []).append(voce)
    return out, {"soglia_giorni": imp.get("soglia_fermo_giorni", 7), "ora": ora}


def _riga_ferma(parte: str, progetti: list, proposta) -> str:
    ""

    if parte == "progetto_fermo" and progetti:
        primo = progetti[0]
        nome = " ".join(x for x in (primo["codice"], primo["nome"]) if x)
        riga = " · ".join(x for x in (nome, primo["parola"]) if x)
        if len(progetti) > 1:
            riga += " " + TESTI["ferma_altri"].format(n=len(progetti) - 1)
        return riga
    if isinstance(proposta, dict) and proposta.get("verso"):
        return TESTI["proposta_riga"].format(verso=proposta["verso"])
    return ""


def ferme(
    soglia_giorni: int | None = None,
    progetti_di=None,
    ora: datetime.datetime | None = None,
) -> dict:
    ""






    registro = _leggi_jsonl(REGISTRO)
    if progetti_di is None:
        legami, info = _progetti_delle_pagine()
    else:
        legami, info = progetti_di()
    soglia = int(soglia_giorni if soglia_giorni is not None else info.get("soglia_giorni") or 7)
    adesso = ora or info.get("ora") or datetime.datetime.now(UTC)
    t_adesso = adesso.timestamp()
    scelte, _ = _leggi_scelte()
    famiglia_di = _famiglie(registro)
    membri: dict = {}
    for r in registro:
        membri.setdefault(famiglia_di.get(r["id"], r["id"]), []).append(r)

    def progetti_di_riga(r: dict) -> list:
        out = []
        for k in (r.get("url") or "", r.get("id") or ""):
            for x in legami.get(k, []) if k else []:
                if all(y["id"] != x["id"] for y in out):
                    out.append(x)
        return out

    per_famiglia: dict = {}
    for capo, rs in membri.items():
        progetti: list = []
        for r in rs:
            for x in progetti_di_riga(r):
                if all(y["id"] != x["id"] for y in progetti):
                    progetti.append(x)
        ultime = [t for t in (_epoch(r.get("ultima")) for r in rs) if t is not None]
        per_famiglia[capo] = {
            "progetti": progetti,
            "ultima": max(ultime) if ultime else None,
            "scelte": _scelte_famiglia(scelte, [r["id"] for r in rs]),
        }
    conti = {
        k: 0
        for k in (
            "chiuse",
            "nessun_progetto",
            "recenti",
            "col_progetto_in_corso",
            "col_progetto_chiuso",
            "solo_riservati",
            "senza_progetto",
            "col_progetto_fermo",
        )
    }
    parti: dict = {"senza": [], "progetto_fermo": []}
    per_pagina: dict = {}
    for r in registro:
        f = per_famiglia[famiglia_di.get(r["id"], r["id"])]
        sc = f["scelte"]
        visibili = [x for x in f["progetti"] if x["visibile"]]
        giorni = int((t_adesso - f["ultima"]) // 86400) if f["ultima"] is not None else None
        if sc["chiusa"]:
            conti["chiuse"] += 1
            continue
        if sc["nessun_progetto"] and not visibili:
            conti["nessun_progetto"] += 1
            continue
        if giorni is not None and giorni <= soglia:
            conti["recenti"] += 1
            continue
        if f["progetti"] and not visibili:
            conti["solo_riservati"] += 1
            continue
        if visibili:
            vivi = [x for x in visibili if x["stato"] not in STATI_FERMI and x["stato"] != "chiuso"]
            fermi = [x for x in visibili if x["stato"] in STATI_FERMI]
            if vivi:
                conti["col_progetto_in_corso"] += 1
                continue
            if not fermi:
                conti["col_progetto_chiuso"] += 1
                continue
            parte, progetti = "progetto_fermo", fermi
            conti["col_progetto_fermo"] += 1
        else:
            parte, progetti = "senza", []
            conti["senza_progetto"] += 1
        voce = {
            "id": r["id"],
            "titolo": r.get("titolo") or r["id"],
            "ultima": r.get("ultima") or "",
            "giorni": giorni,
            "progetti": [
                {k: x[k] for k in ("id", "codice", "nome", "stato", "parola")} for x in progetti
            ],
            "proposta": sc["proposta"],
            "riga": _riga_ferma(parte, progetti, sc["proposta"]),
        }
        parti[parte].append(voce)
        per_pagina[r["id"]] = {"parte": parte, "riga": voce["riga"], "giorni": giorni}
    for v in parti.values():
        v.sort(
            key=lambda x: (
                x["giorni"] is None,
                x["giorni"] if x["giorni"] is not None else 0,
                x["titolo"],
            )
        )
    return {
        "soglia_giorni": soglia,
        "denominatore": len(registro),
        "conti": conti,
        "senza": parti["senza"],
        "progetto_fermo": parti["progetto_fermo"],
        "per_pagina": per_pagina,
    }


def stato() -> dict:
    ""
    registro = _leggi_jsonl(REGISTRO)
    conti: dict[str, dict] = {}
    pagine = []
    per_account: dict[str, int] = {}
    titoli = {r.get("id"): r.get("titolo") or "" for r in registro}
    for r in registro:
        acct = r.get("account") or ACCOUNT_PRINCIPALE
        info = conti.get(acct or "", {})
        email = info.get("email") or ""
        d = _locale(r.get("ultima"))
        ordine, gruppo = _gruppo_data(d)
        tempo = _gruppo_tempo(d)
        come_k, come_d = r.get("come_chiave") or "", r.get("come_dati") or {}
        if not come_k and r.get("come"):

            come_k, come_d = _chiave_da_frase(r.get("come") or "")
        copia = os.path.join(BASE, r["copia"]) if r.get("copia") else None
        if copia and not os.path.exists(copia):
            copia = None
        principale = acct == ACCOUNT_PRINCIPALE
        if principale:
            frase_account = L("Online con il tuo account Claude", "Online with your Claude account")
        elif email:
            frase_account = L(f"Online con {email}", f"Online with {email}")
        else:
            frase_account = L(f"Online con l'account {acct}", f"Online with the account {acct}")
        vers = r.get("versioni") or []
        n_copia = next(
            (v.get("n") for v in vers if v.get("vid") and v.get("vid") == r.get("copia_vid")), None
        )
        n_online = vers[-1].get("n") if vers else None
        if copia and r.get("copia_vecchia") and n_copia and n_online:
            frase_copia = L(
                f"Questa è la copia della versione {n_copia}. Online c'è la {n_online}.",
                f"This is the copy of version {n_copia}. Online there is {n_online}.",
            )
        elif copia and r.get("copia_vecchia"):
            frase_copia = L(
                "La copia sul Mac è di una versione di prima.",
                "The copy on the Mac is of an earlier version.",
            )
        elif copia and r.get("copia_dopo"):
            frase_copia = L(
                "La copia sul Mac può essere più nuova di quella online.",
                "The copy on the Mac may be newer than the online one.",
            )
        elif copia:
            frase_copia = ""
        else:
            frase_copia = TESTI["senza_copia"]
        contesto = [x for x in (r.get("conversazione") or r.get("progetto"), _quando_testo(d)) if x]
        chiave_acct = acct or ""
        per_account[chiave_acct] = per_account.get(chiave_acct, 0) + 1

        if principale:
            dove = ""
        elif acct:
            dove = L(f"su {email or acct}", f"on {email or acct}")
        else:
            dove = L("account non noto", "unknown account")
        pagine.append(
            {
                "id": r["id"],
                "url": r.get("url") or "",
                "titolo": r.get("titolo") or r["id"],
                "contesto": ", ".join(contesto),
                "descrizione": r.get("descrizione") or "",
                "quando": r.get("ultima") or "",
                "gruppo_data": gruppo,
                "ordine_data": ordine,
                "account": chiave_acct,
                "email": email,
                "frase_account": frase_account,
                "principale": principale,
                "certezza": r.get("certezza") or "non_noto",
                "frase_certezza": _frase_certezza(r.get("certezza") or "", r.get("come") or ""),
                "come": r.get("come") or "",
                "copia": copia,
                "frase_copia": frase_copia,
                "versioni": r.get("n_versioni") or 0,
                "raccolta": _raccolta(r),
                "giusta": False,
                "progetto": r.get("progetto") or "",
                "prova": _prova(r),
                "dove": dove,

                "copia_vecchia": bool(copia and r.get("copia_vecchia")),
                "solo_online": "" if copia else _solo_online("" if principale else email or acct),
                "_contesto": contesto,
                "_breve": [
                    x for x in (r.get("conversazione") or r.get("progetto"), _quando_breve(d)) if x
                ],
                "_d": d,


                "gruppo_tempo": tempo[1],
                "ordine_tempo": tempo[0],
                "come_chiave": come_k,
                "come_dati": come_d,
                "frase_come": _frase_come(come_k, come_d, titoli) if acct else "",
                "_primo": r.get("conversazione") or r.get("progetto") or "",
                "_ora_breve": _quando_breve(d),
            }
        )

    for nome in RACCOLTE:
        voci = [p for p in pagine if p["raccolta"] == nome]
        if voci:
            max(voci, key=lambda p: (p["principale"], p["quando"]))["giusta"] = True
    famiglia_di = _famiglie(registro)
    _metti_famiglie(pagine, famiglia_di)
    testa = _metti_posti_e_scelte(pagine, registro, famiglia_di)
    for p in pagine:
        posto = (
            f"{p['nome_organizzazione']} › {p['nome_progetto']}"
            if p.get("nome_organizzazione") and p.get("nome_progetto")
            else p.get("_primo") or ""
        )
        p["riga_con_posto"] = " · ".join(
            [x for x in (posto, p.get("_ora_breve")) if x] + (p.get("_coda_riga") or [])
        )
        for k in ("_primo", "_ora_breve", "_coda_riga"):
            p.pop(k, None)
    account = []

    for acct, quante in sorted(
        per_account.items(), key=lambda x: (x[0] != ACCOUNT_PRINCIPALE, not x[0], -x[1], x[0])
    ):
        info = conti.get(acct, {})
        email = info.get("email") or ""
        if not acct:
            titolo = L("Account non noto", "Account unknown")
        elif acct == ACCOUNT_PRINCIPALE:



            sul = sul_principale()
            titolo = sul[:1].upper() + sul[1:]
        else:
            titolo = L(f"Su {email or acct}", f"On {email or acct}")
        account.append({"id": acct, "titolo": titolo, "email": email, "pagine": quante})
    n = len(pagine)
    k = len([a for a in per_account if a])
    if n == 0:
        verdetto = TESTI["nessuna"]
    elif n == 1:
        verdetto = L("Una pagina.", "One page.")
    else:
        verdetto = (
            L(f"{n} pagine su {k} account.", f"{n} pages on {k} accounts.")
            if k > 1
            else L(
                f"{n} pagine, tutte sullo stesso account.", f"{n} pages, all on the same account."
            )
        )
    altri = sum(1 for p in pagine if p["account"] and not p["principale"])
    ignoti = sum(1 for p in pagine if not p["account"])
    con_copia = sum(1 for p in pagine if p["copia"])
    frasi = []
    if altri == 1:
        frasi.append(
            L(
                "Una sta su un altro account, online si apre solo con quello scritto accanto.",
                "One is on another account, online it opens only with the one written next to it.",
            )
        )
    elif altri > 1:
        frasi.append(
            L(
                f"{altri} stanno su altri account, online si aprono solo con quello scritto accanto.",
                f"{altri} are on other accounts, online they open only with the one written next to them.",
            )
        )
    if ignoti == 1:
        frasi.append(
            L(
                "Di una non si sa più con quale account è stata fatta.",
                "For one it's no longer known which account it was made with.",
            )
        )
    elif ignoti > 1:
        frasi.append(
            L(
                f"Di {ignoti} non si sa più con quale account sono state fatte.",
                f"For {ignoti} it's no longer known which account they were made with.",
            )
        )
    if n and con_copia == n:
        frasi.append(
            L(
                "Tutte hanno la copia sul Mac e si leggono qui senza accesso.",
                "All have the copy on the Mac and read here without sign-in.",
            )
        )
    elif con_copia == 1:
        frasi.append(
            L(
                "Una ha la copia sul Mac e si legge qui senza accesso.",
                "One has the copy on the Mac and reads here without sign-in.",
            )
        )
    elif con_copia:
        frasi.append(
            L(
                f"{con_copia} hanno la copia sul Mac e si leggono qui senza accesso.",
                f"{con_copia} have the copy on the Mac and read here without sign-in.",
            )
        )
    spiegazione = " ".join(frasi)
    try:
        letto = datetime.datetime.fromtimestamp(os.path.getmtime(REGISTRO)).astimezone()
        letto_testo = L(
            f"Registro aggiornato {_quando_testo(letto)}.",
            f"Registry updated {_quando_testo(letto)}.",
        )
        if letto.date() != datetime.datetime.now().astimezone().date():
            letto_testo = L(
                f"Registro aggiornato {_quando_testo(letto)} alle {letto:%H:%M}.",
                f"Registry updated {_quando_testo(letto)} at {letto:%H:%M}.",
            )
    except OSError:
        letto_testo = L("Il registro non c'è ancora.", "The registry isn't there yet.")
    return {
        "ok": True,
        "verdetto": verdetto,
        "spiegazione": spiegazione,
        "letto": letto_testo,
        "pagine": pagine,
        "account": account,
        "errori": [],


        "testi": {
            **{k: v for k, v in TESTI.items() if k != "sul_principale_nome"},
            "sul_principale": sul_principale(),
        },

        **testa,


        "cartella": BASE,
        "registro": REGISTRO,
    }


def per_app(rileggi: bool = False) -> dict:
    ""

    if rileggi:
        ricostruisci_in_sottofondo(minimo=0)
    return stato()


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd in ("-h", "--help"):
        print(__doc__)
        return 0
    if cmd == "registra":
        try:
            registra(sys.stdin.read(5 * 1024 * 1024))
        except Exception as e:
            _errore(f"registra: {e!r}")
        return 0
    if cmd == "ricostruisci":
        out = ricostruisci(tutto="--tutto" in argv, copie="--senza-copie" not in argv)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if cmd == "ricostruisci-staccata":
        return _ricostruisci_staccata()
    if cmd == "json":
        print(json.dumps(per_app("--rileggi" in argv), ensure_ascii=False))
        return 0
    if cmd == "gesto":
        argv = [unicodedata.normalize("NFC", a) for a in argv]
        print(json.dumps(esegui(argv[2:]), ensure_ascii=False, default=str))
        return 0
    if cmd == "ferme":

        soglia = None
        if "--soglia" in argv:
            k = argv.index("--soglia")
            soglia = int(argv[k + 1]) if k + 1 < len(argv) and argv[k + 1].isdigit() else None
            if soglia is None:
                print(
                    F(
                        "uso: sb_pagine.py ferme [--soglia <giorni>]",
                        "usage: sb_pagine.py ferme [--soglia <days>]",
                    ),
                    file=sys.stderr,
                )
                return 2
        print(json.dumps(ferme(soglia), ensure_ascii=False, default=str))
        return 0
    print(
        F(
            "uso: sb_pagine.py registra < hook.json | ricostruisci [--tutto] [--senza-copie] | json [--rileggi]"
            " | gesto <verbo> <id> [valore] | gesto chiudi <id> [perché] | gesto proponi <id> <verso> [perché] [fonte]"
            " | ferme [--soglia <giorni>]",
            "usage: sb_pagine.py registra < hook.json | ricostruisci [--tutto] [--senza-copie] | json [--rileggi]"
            " | gesto <verb> <id> [value] | gesto chiudi <id> [reason] | gesto proponi <id> <direction> [reason] [source]"
            " | ferme [--soglia <days>]",
        ),
        file=sys.stderr,
    )
    return 2



if __name__ == "__main__":
    sys.exit(main(sys.argv))

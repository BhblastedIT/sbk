#!/usr/bin/env python3
"""Engine of the SBK macOS app: each subcommand (status, runs, settings, mail, signatures, search and the rest) prints one JSON answer for the app."""




























































from __future__ import annotations

import argparse
import ctypes
import fcntl
import functools
import importlib.util
import json
import os
import re
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
for _p in (TOOLS, TOOLS / "cross-source", TOOLS / "util", TOOLS / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import copia_ferma  # noqa: E402
import dati_propri  # noqa: E402
import diario_giro as DG  # noqa: E402
import impostazioni_pipeline as IMP  # noqa: E402
import sb_errori as ERR  # noqa: E402
import sb_forma  # noqa: E402
import sb_impronta as SBI  # noqa: E402
import sb_parole as P  # noqa: E402
import sb_ripresa as RIPRESA  # noqa: E402
import sb_versioni as SBV  # noqa: E402
import sorgenti  # noqa: E402
from sb_lingua import Coppie, F, L, scegli  # noqa: E402

import sbk_config  # noqa: E402
from sbk_config import DATA_ROOT  # noqa: E402


CONTRATTO = 2
PY = ["uv", "run", "python"]
SYSTEM = DATA_ROOT / "system"
RUNS = SYSTEM / "secondbrain-app-runs.jsonl"
FULLRUN = DATA_ROOT / "work" / "sbk" / "pipeline-fullrun"


FONTI_RUNS = SYSTEM / "secondbrain-app-fonti.jsonl"
SCARICHI = DATA_ROOT / "work" / "sbk" / "pipeline-scarichi"
MODI = ("tutto", "ingest", "propaga", "ricostruisci")






AMBIENTE_RUN = {"PYTHONUNBUFFERED": "1", "SBK_L1_SEQUENZIALE": "1", "LANG": "en_US.UTF-8"}


# Run diary markers (esiti.tsv): the English words, and the Italian ones of diaries written
# before them (INIZIO, FINE, tent.N, solo L0, poi-tutto).
# Run diary markers (esiti.tsv): the English words, and the Italian ones of diaries written
# before them (INIZIO, FINE, tent.N, solo L0, poi-tutto).
_INIZIO = ("START", "INIZIO")
_FINE = ("END", "FINE")
_TENTATIVO = ("attempt.", "tent.")
_SOLO_L0 = ("L0 only", "solo L0")
_POI_TUTTO = ("then-all", "poi-tutto")
_FERMATO = ("STOPPED", "FERMATO")
_INTERROTTO = ("INTERRUPTED", "INTERROTTO")
_NON_PARTITA = ("not started", "non partita")
_RIPRESO = ("resumed", "ripreso")


def _campi_dg(campi: list[str] | None) -> list[str] | None:
    """A run diary line with the English words SBK wrote (END, STOPPED, «not closed: », «none») turned into the
    Italian ones `diario_giro` reads, so the diaries written before and after read the same."""
    if not campi:
        return campi
    fuori = list(campi)
    if len(fuori) > 1 and fuori[1] in _FINE:
        fuori[1] = DG.FINE
    if len(fuori) > 2 and fuori[2] in _FERMATO:
        fuori[2] = DG.FERMATO
    for i, c in enumerate(fuori):
        if c.startswith("not closed: "):
            valore = c.removeprefix("not closed: ").strip()
            fuori[i] = DG.PREFISSO_NON_CHIUSI + (DG.NESSUNO if valore == "none" else valore)
    return fuori


def _non_chiusi_scritti(campi: list[str] | None) -> str:
    """The «not closed» field of an end line, in the words of its diary: «none» in the English diaries of SBK,
    «nessuno» in the Italian ones; empty when the line has no such field."""
    letta = DG.leggi_fine(_campi_dg(campi))
    if letta.con_elenco and any(c.startswith("not closed: ") for c in campi or []):
        return ", ".join(letta.non_chiusi) or "none"
    return letta.campo_di_prima()


class _DueForme:
    ""








    __slots__ = ("_forme",)

    def __init__(
        self, tabella: dict, prima: str = "", chiave: str = "valore", flags: int = 0
    ) -> None:
        propria = scegli(tabella)[chiave]
        altre = [scegli(tabella, x)[chiave] for x in ("it", "en")]
        forme = [propria, *(x for x in dict.fromkeys(altre) if x != propria)]
        self._forme = tuple(re.compile(prima + x, flags) for x in forme)

    @property
    def pattern(self) -> str:
        return self._forme[0].pattern

    def match(self, testo: str, *args):
        return next((m for r in self._forme if (m := r.match(testo, *args))), None)

    def search(self, testo: str, *args):
        return next((m for r in self._forme if (m := r.search(testo, *args))), None)

    def fullmatch(self, testo: str, *args):
        return next((m for r in self._forme if (m := r.fullmatch(testo, *args))), None)

    def findall(self, testo: str, *args) -> list:
        return next((t for r in self._forme if (t := r.findall(testo, *args))), [])

    def finditer(self, testo: str, *args):
        for r in self._forme:
            trovati = list(r.finditer(testo, *args))
            if trovati:
                return iter(trovati)
        return iter(())


def _carica(nome: str, percorso: Path):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)

    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


XPR = _carica("xs_pipeline_run", TOOLS / "cross-source" / "xs-pipeline-run.py")
L0R = _carica("xs_l0_refresh", TOOLS / "cross-source" / "xs-l0-refresh.py")

CORSIE = _carica("sb_corsie", ROOT / "tools" / "secondbrain" / "sb_corsie.py")
CTL = _carica("sb_pipeline_ctl", TOOLS / "util" / "sb-pipeline-ctl.py")

ERR.NOMI_DEGLI_STADI.update({p.nome: P.nome_stadio(p.id, p.nome) for p in XPR.CATENA})





def _locale_da_utc(ts: str | None) -> str | None:
    ""



    if not ts:
        return ts
    try:
        t = datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)
    except ValueError:
        return ts
    return t.astimezone().strftime("%Y-%m-%dT%H:%M:%S")


def _dt(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.strptime(str(ts)[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None


def _iso(t: float | None) -> str | None:
    return datetime.fromtimestamp(t).strftime("%Y-%m-%dT%H:%M:%S") if t else None


def quando(ts: str | None, adesso: datetime | None = None) -> str:
    ""



    return sb_forma.quando(_dt(ts), adesso or datetime.now(), P.MESI)


def _giorni_fa(ts: str | None, adesso: datetime | None = None) -> int | None:
    ""



    t = _dt(ts)
    if t is None:
        return None
    return ((adesso or datetime.now()).date() - t.date()).days


def _con_articolo(ts: str | None) -> tuple[str, str] | None:
    ""



    g, t = _giorni_fa(ts), _dt(ts)
    if g is None or t is None or g in (0, 1):
        return None
    q = quando(ts)
    articolo = "l'" if t.day in (8, 11) else "il "
    return articolo, L(q[len(articolo) :], q)


def _dal(ts: str | None) -> str:
    ""
    if a := _con_articolo(ts):
        return L("dall'" if a[0] == "l'" else "dal ", "since ") + a[1]
    return L("da ", "since ") + quando(ts)


def _dal_breve(ts: str | None) -> str:
    ""
    breve, t, g = data_breve(ts), _dt(ts), _giorni_fa(ts)
    if t is None or g in (0, 1):
        return L("da ", "since ") + breve
    return (L("dall'", "since ") if t.day in (8, 11) else L("dal ", "since ")) + breve


def data_breve(ts: str | None, adesso: datetime | None = None) -> str:
    ""
    return sb_forma.data_breve(_dt(ts), adesso or datetime.now(), P.MESI)


def durata(s: float | None) -> str:
    ""
    return sb_forma.durata(s)


def _giorni_da(ts: str | None) -> float | None:
    t = _dt(ts)
    return (datetime.now() - t).total_seconds() / 86400 if t else None


def _piu_recente(*ts: str | None) -> str | None:
    vere = [t for t in ts if t]
    return max(vere) if vere else None


def _piu_vecchia(*ts: str | None) -> str | None:
    vere = [t for t in ts if t]
    return min(vere) if vere else None











VERSIONE_CACHE = 3

ETA_SCADENZA_S = 600





SCARICATORI = {
    "l0-calendar-download": ("calendar", "calendar"),
    "l0-slack-channel-index": ("slack", "slack-index"),
    "l0-slack-download": ("slack", "slack-canali"),
    "l0-slack-download-dm": ("slack", "slack-dm"),
    "l0-attio-download": ("attio", "attio"),
    "l0-personio-download": ("personio", "personio"),
    "l0-notion-download": ("notion", "notion"),
    "l0-plaud-download": ("plaud", "plaud"),
    "l0-tactiq-download": ("tactiq", "tactiq"),
    "l0-gdrive-download": ("gdrive", "gdrive"),
}

L1_NOMI = {
    "whatsapp": ("wa-l1",),
    "plaud": ("pl-l1",),
    "voicememos": ("vm-l1",),
    "linkedin": ("li-l1",),
    "chatgpt": ("cg-l1",),
}








INVENTARIO_L1 = XPR._NOME_INVENTARIO
INVENTARIO_L1_ANCHE = ("L1 Inventory (domains, repos)",)


L1_USCITA = {
    "calendar": DATA_ROOT / "enriched" / "contacts-calendar.parquet",
    "attio": DATA_ROOT / "attio" / "processed" / "contacts-attio.parquet",
    "whoop": DATA_ROOT / "whoop" / "processed" / "daily.parquet",
    "clickup": DATA_ROOT / "clickup" / "processed" / "tasks.parquet",
}

USCITA_ASSENZE = DATA_ROOT / "personio" / "processed" / "absences-daily.parquet"
USCITA_VOCI_PLAUD = DATA_ROOT / "plaud" / "raw" / "_speaker_analysis.json"





USCITA_DALLA_CATENA: dict[Path, str] = {
    L1_USCITA["calendar"]: "calendar",
    L1_USCITA["attio"]: "attio",
    L1_USCITA["whoop"]: "whoop",
    L1_USCITA["clickup"]: "clickup",
    USCITA_ASSENZE: "personio_assenze",
    USCITA_VOCI_PLAUD: "plaud_speakers",
}



_MEMBRI_L1_TESTO: Coppie = {
    "absences": ("Assenze", "Absences"),
    "calendar": ("Calendario", "Calendar"),
    "docusign_pdfs": ("PDF di DocuSign", "DocuSign PDFs"),
    "mail_attachments": ("Allegati della posta", "Mail attachments"),
    "voice_memos": ("Memo vocali", "Voice memos"),
    "documents": ("Documenti", "Documents"),
    "photos": ("Foto", "Photos"),
}
MEMBRI_L1: dict[str, tuple[tuple[str, tuple[str, ...], Path | None], ...]] = {
    "l1_personio": (("Personio", ("personio-l1",), None),),
    "l1_personio_assenze": (
        (
            scegli(_MEMBRI_L1_TESTO)["absences"],
            ("personio_assenze", "personio-assenze"),
            USCITA_ASSENZE,
        ),
    ),
    "l1_phase1": (
        ("Attio", ("attio-l1",), L1_USCITA["attio"]),
        (scegli(_MEMBRI_L1_TESTO)["calendar"], ("calendar-l1",), L1_USCITA["calendar"]),
        ("ChatGPT", ("cg-l1",), None),
        ("ClickUp", (), L1_USCITA["clickup"]),
        ("DocuSign", ("docusign-l1",), None),

        (scegli(_MEMBRI_L1_TESTO)["docusign_pdfs"], ("docusign-pdf-l1",), None),
        ("Email", ("email-l1",), None),

        (scegli(_MEMBRI_L1_TESTO)["mail_attachments"], ("email-allegati-l1",), None),
        ("Google Drive", ("gdrive-l1",), None),
        ("LinkedIn", ("li-l1",), None),
        ("Notion", ("notion-l1",), None),
        ("Slack", ("slack-l1",), None),
        (scegli(_MEMBRI_L1_TESTO)["voice_memos"], ("vm-l1",), None),
        ("WhatsApp", ("wa-l1",), None),
        ("Whoop", (), L1_USCITA["whoop"]),
    ),
    "l1_speaker_analysis": (
        (
            "Plaud",
            ("plaud-speakers", "pl-speakers"),
            USCITA_VOCI_PLAUD,
        ),
    ),
    "l1_phase2": (("Plaud", ("pl-l1",), None), ("Tactiq", ("tactiq-l1",), None)),
    "l1_phase3_wa_deep": (
        (scegli(_MEMBRI_L1_TESTO)["documents"], ("wa-l1-docs",), None),
        (scegli(_MEMBRI_L1_TESTO)["photos"], ("whatsapp",), None),
    ),
}


CACHE_PAGATA = {
    "l3_extract": DATA_ROOT / "l3" / "nlp" / "batch-responses",
    "l3_extract_rel": DATA_ROOT / "l3" / "nlp" / "relationship-responses",
    "l3_deep_extract": DATA_ROOT / "l3" / "nlp" / "deep-responses",
}





_PEZZO = re.compile(r"^(.+)_chunk_\d+\.json$")
_RISPOSTA_VERA = {
    "l3_extract_rel": lambda nome, con_pezzi: _PEZZO.match(nome) is not None,
    "l3_extract": lambda nome, con_pezzi: nome.endswith(".json")
    and (_PEZZO.match(nome) is not None or nome.removesuffix(".json") not in con_pezzi),
}
RIPARAZIONI = {"l3_extract_rel": DATA_ROOT / "l3" / "nlp" / "relationship-facts.parquet.meta.json"}


def _esito_riga(d: dict) -> str:
    ""
    stato = d.get("status", "")
    if stato in ("success", "completed"):
        return "ok"
    if stato in ("exited", "dry_run"):
        return "senza_lavoro"






    if stato in (
        "lock",
        "yield_memoria",
        "non_adesso",
        "senza_abbonamento",
        "esecutore_non_parte",
        "riprende",
    ):
        return "non_partito"
    return "errore"


def _prova_di_lavoro(d: dict) -> bool:
    ""




    if _esito_riga(d) in ("senza_lavoro", "non_partito"):
        return False
    return not (d.get("stage") == "l0" and (d.get("duration_s") or 0) < 1.0)


class Indice:
    ""






    DURATE_TENUTE = 30
    SCARICHI_TENUTI = 60

    def __init__(self) -> None:
        self.seq = 0
        self.vince: dict[str, list] = {}
        self.durate: dict[str, list[float]] = {}

        self.scarichi: dict[str, list[str]] = {}

    def _metti(self, chiave: str, v: list) -> None:
        cur = self.vince.get(chiave)
        if cur is None or (v[0], v[1]) >= (cur[0], cur[1]):
            self.vince[chiave] = v

    def aggiungi(self, d: dict, ora_utc: str, seq: int | None = None) -> None:
        self.seq = self.seq + 1 if seq is None else seq
        v = [ora_utc, self.seq, d]
        stadio, fonte = d.get("stage"), str(d.get("source", ""))
        esito = _esito_riga(d)
        prova = _prova_di_lavoro(d)
        if stadio == "l0":
            sid, passo = None, None
            if d.get("caller") == "giro-l0":
                sid, passo = fonte, d.get("passo") or fonte
            elif d.get("script") in SCARICATORI:
                sid, passo = SCARICATORI[d["script"]]
                if sid != fonte:
                    sid = None
                else:


                    d.setdefault("passo", passo)
            if sid:
                if esito != "senza_lavoro":
                    self._metti(f"l0t|{sid}|{passo}", v)
                if esito == "ok" and prova:
                    self._metti(f"l0ok|{sid}|{passo}", v)
                    lista = self.scarichi.setdefault(sid, [])
                    lista.append(ora_utc)
                    del lista[: -self.SCARICHI_TENUTI]

                    if (
                        d.get("caller") == "giro-l0"
                        and isinstance(d.get("duration_s"), int | float)

                        and not str(d.get("cartella", "")).endswith("-controlli")
                    ):
                        chiave = f"l0:{passo}"
                        self.durate.setdefault(chiave, []).append(float(d["duration_s"]))
                        del self.durate[chiave][: -self.DURATE_TENUTE]
        elif prova:
            self._metti(f"src|{stadio}|{fonte}", v)
        if d.get("caller") == "orchestrator":
            self._metti(f"orch|{fonte}", v)
            if esito == "ok":
                self._metti(f"orchok|{fonte}", v)
                if isinstance(d.get("duration_s"), int | float):
                    self.durate.setdefault(fonte, []).append(float(d["duration_s"]))
                    del self.durate[fonte][: -self.DURATE_TENUTE]

    def righe(self) -> list[list]:
        ""
        uniche = {v[1]: v for v in self.vince.values()}
        return [uniche[s] for s in sorted(uniche)]

    def ricarica(
        self,
        righe: list[list],
        seq: int,
        durate: dict[str, list[float]],
        scarichi: dict[str, list[str]] | None = None,
    ) -> None:
        for ora, posizione, d in righe:
            self.aggiungi(d, ora, posizione)
        self.seq = seq

        self.durate = {k: list(v) for k, v in durate.items()}

        self.scarichi = {k: list(v) for k, v in (scarichi or {}).items()}

    def ultima(self, chiave: str) -> dict | None:
        v = self.vince.get(chiave)
        if v is None:
            return None
        d = v[2]

        return d if d.get("caller") == "giro-l0" else {**d, "ts": _locale_da_utc(d.get("ts"))}

    def durate_tipiche(self) -> dict[str, float]:
        ""
        return {n: statistics.median(v) for n, v in self.durate.items() if v}


def _file_vivo() -> Path:
    return SYSTEM / "pipeline-metrics.jsonl"


def _file_cache() -> Path:

    return SYSTEM / "secondbrain-app-cache.json"


def _leggi_metrics(idx: Indice, testo: bytes) -> None:
    for riga in testo.splitlines():
        try:
            d = json.loads(riga)
        except ValueError:
            continue
        if isinstance(d, dict):
            idx.aggiungi(d, str(d.get("ts", "")))


def _indice(cache: dict) -> Indice:
    ""
    vivo = _file_vivo()
    archivi = [f for f in sorted(SYSTEM.glob("pipeline-metrics*.jsonl")) if f != vivo]
    firma = [
        VERSIONE_CACHE,
        Path(__file__).stat().st_mtime_ns,
        [[f.name, f.stat().st_size, f.stat().st_mtime_ns] for f in archivi],
    ]
    if cache.get("firma") != firma:
        tutto = Indice()
        for f in archivi:
            _leggi_metrics(tutto, f.read_bytes())
        cache.clear()
        cache.update(
            firma=firma,
            archivi=tutto.righe(),
            n_archivi=tutto.seq,
            durate=tutto.durate,
            scarichi=tutto.scarichi,
        )

    idx = Indice()
    st = vivo.stat() if vivo.exists() else None
    v = cache.get("vivo") or {}
    if st and v.get("ino") == st.st_ino and v.get("letti", 0) <= st.st_size:
        idx.ricarica(v["righe"], v["seq"], v.get("durate", {}), v.get("scarichi", {}))
        inizio = v["letti"]
    else:

        idx.ricarica(
            cache.get("archivi", []),
            cache.get("n_archivi", 0),
            cache.get("durate", {}),
            cache.get("scarichi", {}),
        )
        inizio = 0
    if st:
        with vivo.open("rb") as fh:
            fh.seek(inizio)
            nuovo = fh.read()

        fine = nuovo.rfind(b"\n") + 1
        _leggi_metrics(idx, nuovo[:fine])
        cache["vivo"] = {
            "ino": st.st_ino,
            "letti": inizio + fine,
            "seq": idx.seq,
            "righe": idx.righe(),


            "durate": {k: list(v) for k, v in idx.durate.items()},
            "scarichi": {k: list(v) for k, v in idx.scarichi.items()},
        }
    for d in _diari_l0():

        ora = datetime.strptime(d["ts"], "%Y-%m-%dT%H:%M:%S").astimezone(UTC)
        idx.aggiungi(d, ora.strftime("%Y-%m-%dT%H:%M:%S"))
    return idx


def _carica_cache() -> tuple[dict, str]:
    try:
        testo = _file_cache().read_text(encoding="utf-8")
        return json.loads(testo), testo
    except (OSError, ValueError):
        return {}, ""


def _in_secco() -> bool:
    ""



    return os.environ.get("SB_AVVISI_SECCO", "") not in ("", "0")


def _radici_vere() -> tuple[Path, ...]:
    ""

    return (Path(DATA_ROOT), Path.home() / ".sbk-data")


def _secco_sul_vero(percorso) -> bool:
    ""

    if not _in_secco():
        return False
    try:
        p = Path(percorso).resolve()
    except (OSError, TypeError):
        return True
    for radice in _radici_vere():
        try:
            p.relative_to(Path(radice).resolve())
            return True
        except (ValueError, OSError):
            continue
    return False


def _salva_cache(cache: dict, prima: str) -> None:
    testo = json.dumps(cache, ensure_ascii=False)
    if testo == prima or _in_secco():
        return

    tmp = _file_cache().with_name(f"{_file_cache().name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(testo, encoding="utf-8")
        os.replace(tmp, _file_cache())
    except OSError:
        tmp.unlink(missing_ok=True)


def _diari_l0() -> list[dict]:
    ""





    nome_a_fonte = {p.nome: p.sorgente for p in L0R.PIANO}
    righe = []

    for diario in [*FULLRUN.glob("*/esiti.tsv"), *SCARICHI.glob("*/esiti.tsv")]:
        try:
            testo = diario.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for r in testo:
            campi = r.split("\t")
            if (
                len(campi) < 4
                or not campi[2].startswith(_TENTATIVO)
                or campi[1] not in nome_a_fonte
            ):
                continue


            ts = SR.ora_del_diario(diario.parent.name, campi[0])
            if ts is None:
                continue
            rc = campi[3].removeprefix("rc=")
            if not rc.lstrip("-").isdigit():

                continue
            durata_s = campi[4].removesuffix("s") if len(campi) > 4 else ""
            righe.append(
                {
                    "ts": ts.strftime("%Y-%m-%dT%H:%M:%S"),
                    "stage": "l0",
                    "source": nome_a_fonte[campi[1]],
                    "passo": campi[1],
                    "status": "success" if rc == "0" else "failure",
                    "duration_s": float(durata_s) if durata_s.isdigit() else None,
                    "caller": "giro-l0",

                    "cartella": str(diario.parent),
                    "rc": int(rc),
                }
            )
    return righe








RICEVUTE: dict[str, str] = {}

NON_DATO_EXTRA = frozenset({"_speaker_analysis.json"})
_E_DATO_DELLA_PIPELINE = XPR._e_dato


def _e_dato_senza_l1(f: Path) -> bool:
    return f.name not in NON_DATO_EXTRA and _E_DATO_DELLA_PIPELINE(f)



XPR._e_dato = _e_dato_senza_l1


def _eta_fonte(sid: str) -> float | None:
    if sid == "whatsapp":
        return whatsapp_import(XPR._l0_dir(sid))["eta"]
    if sid in RICEVUTE:
        f = XPR._l0_dir(sid) / RICEVUTE[sid]
        return f.stat().st_mtime if f.exists() else None
    try:
        return XPR._eta_di(sid, sorgenti)
    except Exception:  # noqa: BLE001, a source without an L0 folder must not take down the state
        return None




ETA_RILANCIO_S = 60


def _file_eta() -> Path:


    return SYSTEM / "secondbrain-eta.json"


def _lucchetto_eta() -> Path:
    return SYSTEM / ".secondbrain-eta.lock"


def _misura_eta() -> dict:
    return {

        "valori": {sid: _eta_fonte(sid) for sid in sorgenti.SORGENTI if sid != "whatsapp"},


        "spesa": {pid: _ultima_spesa(pid) for pid in CACHE_PAGATA},
        "quando": time.time(),
    }


def _scrivi_eta(e: dict) -> None:
    if _in_secco():

        return
    f = _file_eta()
    tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        tmp.unlink(missing_ok=True)


def _misura_eta_in_sottofondo(cache: dict) -> bool:
    ""


    if _in_secco():
        return False
    if time.time() - cache.get("eta_lanciata", 0) < ETA_RILANCIO_S:
        return False
    try:
        with _lucchetto_eta().open("a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fh, fcntl.LOCK_UN)
    except OSError:
        return False
    lanciatore = ROOT / "tools" / "secondbrain" / "sb-motore.py"
    try:
        subprocess.Popen(
            [sys.executable, str(lanciatore if lanciatore.exists() else Path(__file__)), "eta"],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    except OSError:
        return False
    cache["eta_lanciata"] = time.time()
    return True


def cmd_eta() -> dict:
    ""
    t0 = time.perf_counter()
    with _lucchetto_eta().open("a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return {"ok": True, "gia_in_corso": True}
        try:
            _scrivi_eta(_misura_eta())
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)
    return {"ok": True, "secondi": round(time.perf_counter() - t0, 2)}


def _eta_tutte(cache: dict, in_corso: list[dict], fresco: bool) -> dict[str, float | None]:
    ""









    vivi = sorted(p["pid"] for p in in_corso)
    try:
        e = json.loads(_file_eta().read_text(encoding="utf-8"))
    except (OSError, ValueError):

        e = cache.get("eta") or {}
    finito = bool(set(cache.get("eta_pid", e.get("pid", []))) - set(vivi))
    cache["eta_pid"] = vivi
    if "valori" not in e:
        e = _misura_eta()
        _scrivi_eta(e)
    elif fresco or finito or time.time() - e.get("quando", 0) > ETA_SCADENZA_S:
        _misura_eta_in_sottofondo(cache)
    cache["eta"] = {k: e.get(k) for k in ("valori", "spesa", "quando")}
    return e["valori"]














WA_RICEVUTE = "_ricevute-import.jsonl"


WA_SOGLIA_CHAT = 200
WA_SOGLIA_QUOTA = 0.5

WA_STESSO_CARICO_S = 2 * 3600



WA_STESSO_DUMP_S = 3600

WA_INTERROTTO_S = 2 * 3600

_WA_TMP = re.compile(r"whatsapp_extract_[A-Za-z0-9_]+")


def _wa_epoch(ts) -> float | None:
    ""



    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts)).timestamp()
    except ValueError:
        try:
            return datetime.strptime(str(ts)[:19], "%Y-%m-%dT%H:%M:%S").timestamp()
        except ValueError:
            return None


def _wa_e_completo(viste: int, chat_prima: int | None) -> bool:
    if viste >= WA_SOGLIA_CHAT:
        return True
    return bool(viste) and (not chat_prima or viste >= WA_SOGLIA_QUOTA * chat_prima)


def _wa_somma(valori) -> int | None:
    veri = [v for v in valori if isinstance(v, int)]
    return sum(veri) if veri else None


def _wa_dai_file(radice: Path) -> dict:
    ""










    chats = radice / "chats"
    out: dict = {"indice": None, "completi": [], "chat": []}
    try:
        st = (chats / "chats-index.json").stat()
    except OSError:
        return out
    out["indice"] = {"mtime": st.st_mtime, "leggibile": False, "chat": None}
    try:
        voci = json.loads((chats / "chats-index.json").read_text(encoding="utf-8")).get("chats")
    except (OSError, ValueError, AttributeError):
        return out
    if not isinstance(voci, list):
        return out
    out["indice"].update(leggibile=True, chat=len(voci))
    giri: dict[str, list[float]] = {}
    dump: list[tuple[float, float | None]] = []
    for v in voci:
        if not isinstance(v, dict):
            continue
        nome = v.get("sanitized_name") or Path(str(v.get("output_file") or "")).stem
        try:
            m = (chats / f"{nome}.json").stat().st_mtime if nome else None
        except OSError:
            m = None
        if m is None:
            continue

        tmp = _WA_TMP.search(str(v.get("source_file") or "").split(";")[-1])
        sp = str(v.get("source_path") or "")
        if tmp:
            if v.get("source_file_size_bytes"):
                giri.setdefault(tmp.group(0), []).append(m)
        elif not sp or sp.lower().endswith(".txt"):
            dump.append((m, _wa_epoch(v.get("date_end"))))
    n = len(voci)

    for inizio, scritte in sorted((min(t), len(t)) for t in giri.values()):
        ultimo = out["chat"][-1] if out["chat"] else None
        if ultimo and inizio - ultimo["fine"] <= WA_STESSO_CARICO_S:
            ultimo.update(fine=inizio, scritte=ultimo["scritte"] + scritte, giri=ultimo["giri"] + 1)
        else:
            out["chat"].append(
                {"fine": inizio, "dati": None, "scritte": scritte, "giri": 1, "fonte": "file"}
            )

    out["completi"] = [c for c in out["chat"] if _wa_e_completo(c["scritte"], n)]
    out["chat"] = [c for c in out["chat"] if not _wa_e_completo(c["scritte"], n)]
    sessioni: list[dict] = []
    for m, fine_dati in sorted(dump, key=lambda x: x[0]):
        if not sessioni or m - sessioni[-1]["fine"] > WA_STESSO_DUMP_S:
            sessioni.append({"fine": m, "scritte": 0, "date": []})
        s = sessioni[-1]
        s["fine"] = m
        s["scritte"] += 1
        if fine_dati is not None:
            s["date"].append(fine_dati)
    for s in sessioni:
        if _wa_e_completo(s["scritte"], n):

            buone = [d for d in s["date"] if d <= s["fine"]]
            out["completi"].append(
                {
                    "fine": s["fine"],
                    "dati": max(buone) if buone else None,
                    "scritte": s["scritte"],
                    "giri": None,
                    "fonte": "file",
                }
            )
    return out


def _wa_dalle_ricevute(radice: Path, adesso: float) -> dict:
    ""
    out: dict = {"completi": [], "chat": [], "in_corso": None, "interrotto": None, "primo": None}
    try:
        righe = (radice / WA_RICEVUTE).read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    inizi: dict[str, dict] = {}
    fini: dict[str, dict] = {}
    for n, r in enumerate(righe):
        try:
            d = json.loads(r)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("v") != 1 or not d.get("id"):
            continue
        t = _wa_epoch(d.get("ora"))
        if t is None:
            continue

        d["_t"], d["_n"] = t, n
        # Receipts say start/end (older ones inizio/fine): both are read.
        if d.get("evento") in ("start", "inizio"):
            inizi[d["id"]] = d
        elif d.get("evento") in ("fine", "end"):
            fini[d["id"]] = d
    tutte = [*inizi.values(), *fini.values()]
    if not tutte:
        return out
    out["primo"] = min(d["_t"] for d in tutte)
    for d in fini.values():
        if d.get("esito") != "ok":
            continue
        dati = _wa_epoch(d.get("dati_fino_al"))
        corsa = {
            "fine": d["_t"],
            "riga": d["_n"],

            "dati": min(dati, d["_t"]) if dati is not None else None,
            "scritte": (d.get("nuove") or 0) + (d.get("aggiornate") or 0),
            "viste": d.get("viste"),
            "nuove": d.get("nuove"),
            "aggiornate": d.get("aggiornate"),
            "uguali": d.get("uguali"),
            "giri": 1,
            "fonte": "ricevuta",
        }
        out["completi" if d.get("tipo") in ("completo", "complete") else "chat"].append(corsa)
    ultimo_ok = max((d["_t"] for d in fini.values() if d.get("esito") == "ok"), default=0.0)
    aperti = [d for k, d in inizi.items() if k not in fini and d["_t"] > ultimo_ok]
    falliti = [d for d in fini.values() if d.get("esito") != "ok" and d["_t"] > ultimo_ok]
    for d in sorted(aperti, key=lambda x: x["_t"]):
        if adesso - d["_t"] <= WA_INTERROTTO_S:
            out["in_corso"] = {"dal": d["_t"], "script": d.get("script")}
        else:
            out["interrotto"] = {
                "quando": d["_t"],
                "script": d.get("script"),
                "esito": "senza fine",
            }
    for d in falliti:
        if out["interrotto"] is None or d["_t"] > out["interrotto"]["quando"]:
            out["interrotto"] = {"quando": d["_t"], "script": d.get("script"), "esito": "errore"}
    return out


def _wa_firma(radice: Path) -> list:
    ""



    try:
        st = (radice / "chats" / "chats-index.json").stat()
        indice = [st.st_mtime_ns, st.st_size]
    except OSError:
        indice = None
    return [VERSIONE_CACHE, Path(__file__).stat().st_mtime_ns, indice]


def whatsapp_import(radice: Path, adesso: float | None = None, cache: dict | None = None) -> dict:
    ""





    adesso = time.time() if adesso is None else adesso
    ric = _wa_dalle_ricevute(radice, adesso)
    if cache is not None:
        firma = _wa_firma(radice)
        c = cache.get("whatsapp_file") or {}
        if c.get("firma") != firma:
            c = {"firma": firma, "valore": _wa_dai_file(radice)}
            cache["whatsapp_file"] = c
        fil = c["valore"]
    else:
        fil = _wa_dai_file(radice)
    taglio = ric["primo"]

    def di_prima(c: dict) -> bool:
        return taglio is None or c["fine"] < taglio

    completi = ric["completi"] + [c for c in fil["completi"] if di_prima(c)]
    chat = ric["chat"] + [c for c in fil["chat"] if di_prima(c)]

    def ordine(c: dict) -> tuple[float, int]:

        return c["fine"], c.get("riga", -1)


    decide = max(completi, key=lambda c: (c["dati"] or c["fine"], *ordine(c)), default=None)

    def piu_fresca(c: dict) -> bool:
        ""

        if decide is None:
            return True
        if decide["dati"] is not None:
            return c["fine"] > decide["dati"]
        return ordine(c) > ordine(decide)

    carico = None
    if chat:
        chat.sort(key=ordine)
        ultimo = chat[-1]
        stesso = [c for c in chat if ultimo["fine"] - c["fine"] <= WA_STESSO_CARICO_S]
        carico = {
            "quando": _iso(ultimo["fine"]),
            "chat": sum(c["scritte"] for c in stesso),
            "nuove": _wa_somma(c.get("nuove") for c in stesso),
            "aggiornate": _wa_somma(c.get("aggiornate") for c in stesso),
            "uguali": _wa_somma(c.get("uguali") for c in stesso),
            "giri": sum(c["giri"] for c in stesso),

            "dati_fino_al": _iso(max((c["dati"] for c in chat if c.get("dati")), default=None)),
            "dopo_il_completo": piu_fresca(ultimo),
            "fonte": "ricevuta" if any(c["fonte"] == "ricevuta" for c in stesso) else "file",
        }
    indice = fil["indice"]
    fini = [c["fine"] for c in completi + chat] + ([indice["mtime"]] if indice else [])
    fonti_usate = {c["fonte"] for c in completi + chat}
    if fonti_usate == {"ricevuta"}:
        da_dove = L("ricevute degli import", "import receipts")
    elif fonti_usate == {"file"}:
        da_dove = L(
            "indice e date delle chat, prima delle ricevute",
            "chat index and dates, before the receipts",
        )
    elif fonti_usate:
        da_dove = L(
            "ricevute degli import e, per quelli di prima, indice e date delle chat",
            "import receipts and, for the earlier ones, chat index and dates",
        )
    else:
        da_dove = L("nessuna traccia di un import", "no trace of an import")
    return {
        "eta": (decide["dati"] or decide["fine"]) if decide else None,
        "completo": {
            "quando": _iso(decide["fine"]),
            "dati_fino_al": _iso(decide["dati"] or decide["fine"]),
            "chat": decide.get("viste") or decide["scritte"],
            "fonte": decide["fonte"],
        }
        if decide
        else None,
        "chat": carico,
        "ultimo_import": _iso(max(fini)) if fini else None,
        "in_corso": {"dal": _iso(ric["in_corso"]["dal"])} if ric["in_corso"] else None,
        "interrotto": {
            "quando": _iso(ric["interrotto"]["quando"]),
            "esito": ric["interrotto"]["esito"],
        }
        if ric["interrotto"]
        else None,
        "indice": {
            "quando": _iso(indice["mtime"]),
            "chat": indice["chat"],
            "leggibile": indice["leggibile"],
        }
        if indice
        else None,
        "da_dove": da_dove,
    }


def _wa_fino(ts: str | None) -> str:
    ""


    if a := _con_articolo(ts):
        return L(f"fino all'{a[1]}" if a[0] == "l'" else f"fino al {a[1]}", f"until {a[1]}")
    q = quando(ts)
    return L(f"fino a {q}", f"until {q}")


def _wa_riga(wa: dict, ritmo: int | None, giorni: float | None) -> tuple[str, str, str]:
    ""
    if wa.get("in_corso"):
        return (
            "in_corso",
            L("Import in corso", "Import in progress"),
            L(
                f"È partito {quando(wa['in_corso']['dal'])}.",
                f"It started {quando(wa['in_corso']['dal'])}.",
            ),
        )
    if wa.get("interrotto"):
        return (
            "errore",
            L("Import fermato a metà", "Import stopped halfway"),
            L(
                f"L'import partito {quando(wa['interrotto']['quando'])} non è arrivato alla fine. "
                "Chiedi a Claude di rifarlo.",
                f"The import that started {quando(wa['interrotto']['quando'])} didn't reach the end. Ask Claude to redo it.",
            ),
        )
    c, k = wa.get("completo"), wa.get("chat")
    frasi = [
        L(
            f"L'ultimo aggiornamento completo ha i dati {_wa_fino(c['dati_fino_al'])}.",
            f"The last complete update has data {_wa_fino(c['dati_fino_al'])}.",
        )
        if c
        else L("Non trovo un aggiornamento completo.", "No complete update found.")
    ]
    if k and k["dopo_il_completo"]:
        apri = L("Dopo hai", "After that you") if c else L("L'ultima volta hai", "Last time you")
        if k["chat"]:
            quante = (
                L("una chat", "one chat")
                if k["chat"] == 1
                else L(f"{k['chat']} chat", f"{k['chat']} chats")
            )
            frasi.append(
                L(
                    f"{apri} caricato {quante}, {quando(k['quando'])}.",
                    f"{apri} loaded {quante}, {quando(k['quando'])}.",
                )
            )
        elif k.get("uguali"):
            quante = (
                L("una chat", "one chat")
                if k["uguali"] == 1
                else L(f"{k['uguali']} chat", f"{k['uguali']} chats")
            )
            frasi.append(
                L(
                    f"{apri} ricaricato {quante}, {quando(k['quando'])}, senza messaggi nuovi.",
                    f"{apri} reloaded {quante}, {quando(k['quando'])}, with no new messages.",
                )
            )
    if giorni is None:
        return "neutra", L("Non misurata", "Not measured"), " ".join(frasi)
    if ritmo and giorni > ritmo:
        frasi.append(P.TOCCA_A_TE.get("whatsapp", L("Tocca a te.", "Your turn.")))
        return (
            "neutra",
            L(
                f"Da portare, indietro di {giorni:.0f} giorni",
                f"To bring in, {giorni:.0f} days behind",
            ),
            " ".join(frasi),
        )
    return "ok", L("A mano, aggiornata", "Manual, up to date"), " ".join(frasi)





def _ultimo_giro_l0() -> dict | None:
    ""





    diari = sorted(FULLRUN.glob("*/esiti.tsv"), key=lambda p: p.stat().st_mtime)
    if not diari:
        return None

    def campo(r: str, i: int) -> str:
        return (r.split("\t") + ["", "", ""])[i]




    def passi(d) -> int | None:
        for r in reversed(d.read_text(encoding="utf-8", errors="replace").splitlines()):
            if campo(r, 1).startswith(_INIZIO):
                m = re.match(r"(\d+) (?:passi|steps)", campo(r, 2))
                return int(m.group(1)) if m else None
        return None

    soglia = 0.8 * len(ERR.PASSI_GIRO)
    interi = [d for d in diari if (passi(d) is None or passi(d) >= soglia)]
    diario = interi[-1] if interi else diari[-1]
    parziale = diari[-1] if diari[-1] != diario else None
    righe = diario.read_text(encoding="utf-8", errors="replace").splitlines()

    inizi = [i for i, r in enumerate(righe) if campo(r, 1).startswith(_INIZIO)]
    blocco = righe[inizi[-1] :] if inizi else righe
    fine = next(
        (r for r in reversed(blocco) if campo(r, 1).startswith((*_FINE, "FULL RUN CONCLUSO"))), None
    )
    log_vivo = max(
        (diario.parent / "log").glob("*.log"), key=lambda p: p.stat().st_mtime, default=None
    )

    def iso(r: str | None) -> str | None:
        if not r:
            return None


        ts = SR.ora_del_diario(diario.parent.name, campo(r, 0))
        return ts.strftime("%Y-%m-%dT%H:%M:%S") if ts else None

    testa = blocco[0] if inizi else ""

    codice = next(
        (
            campo(r, 3).split(" ", 1)[0]
            for r in blocco
            if campo(r, 1) == "impostazioni"
            and campo(r, 2) == "codice"
            and re.fullmatch(r"[0-9a-f]{7,40}", campo(r, 3).split(" ", 1)[0])
        ),
        None,
    )



    letta = DG.leggi_fine(_campi_dg(fine.split("\t")) if fine else None)
    return {
        "cartella": str(diario.parent),
        "inizio": iso(testa) if inizi else None,


        "passi_inizio": passi(diario),
        "fine": iso(fine),
        "codice": codice,
        "non_chiusi": _non_chiusi_scritti(fine.split("\t")) if fine else None,

        "non_chiusi_lista": list(letta.non_chiusi) if fine else None,

        **_giro_dopo(fine.split("\t") if fine else None),
        "fermato": letta.fermato,
        "poi_ingest": not any(s in testa for s in _SOLO_L0),

        "finale": "tutto" if any(s in testa for s in _POI_TUTTO) else "ingest",
        "passo_in_corso": log_vivo.stem if (fine is None and log_vivo) else None,
        "ultimo_segno_s": round(time.time() - log_vivo.stat().st_mtime) if log_vivo else None,
        "aggiornato": _iso(diario.stat().st_mtime),
        "parziale_dopo": {
            "cartella": str(parziale.parent),
            "aggiornato": _iso(parziale.stat().st_mtime),
        }
        if parziale
        else None,
    }



_FONTI_AL_GIRO_DOPO = "fonti al giro dopo: "
_STEP_AL_GIRO_DOPO = "step al giro dopo: "


def _giro_dopo(campi: list[str] | None) -> dict:
    ""


    out = {"fonti_al_giro_dopo": [], "step_al_giro_dopo": [], "saltati_al_giro_dopo": []}
    saltati = getattr(L0R, "CAMPO_FINE_SALTATI", None)
    for c in campi or []:
        if saltati and c.startswith(saltati):
            out["saltati_al_giro_dopo"] = list(DG.elenco(c.removeprefix(saltati)))
        elif c.startswith(_FONTI_AL_GIRO_DOPO):
            out["fonti_al_giro_dopo"] = list(DG.elenco(c.removeprefix(_FONTI_AL_GIRO_DOPO)))
        elif c.startswith(_STEP_AL_GIRO_DOPO):
            out["step_al_giro_dopo"] = list(DG.elenco(c.removeprefix(_STEP_AL_GIRO_DOPO)))
    return out


def _non_chiusi_del_giro(giro: dict | None) -> list[str]:
    ""

    if not giro:
        return []
    if giro.get("non_chiusi_lista") is not None:
        return list(giro["non_chiusi_lista"])
    scritti = giro.get("non_chiusi") or ""
    return list(DG.elenco("" if scritti in _NESSUNO else scritti))



FULL_IN_DUE_PEZZI_S = 30 * 60


def _giro_intero(giro: dict, runs: list[dict]) -> dict:
    ""






    inizio, fine = giro.get("inizio"), giro.get("fine")
    nome, fine_intera, esito = "full run", fine, None


    tipo = "full_run"
    rilettura = None
    if not giro.get("poi_ingest") and fine:
        limite = _dt(fine) + timedelta(seconds=FULL_IN_DUE_PEZZI_S)
        rilettura = next(
            (
                r
                for r in runs
                if " --ingest" in (r.get("comando") or "")
                and "--solo" not in (r.get("comando") or "")
                and _dt(r.get("inizio"))
                and _dt(fine) <= _dt(r["inizio"]) <= limite
            ),
            None,
        )
        if rilettura is None:
            nome, tipo = L("scarico", "download"), "scarico"
    if giro.get("vivo") or (rilettura and rilettura.get("vivo")):
        esito = "in_corso"
    elif rilettura is not None:
        fine_intera = rilettura.get("fine")
        esito = {
            "ok": "finito",
            "incompleto": "incompleto",
            "fermato": "fermato",
            "interrotto": "interrotto",
        }.get(rilettura.get("esito") or "", "non_finito")
    elif not fine:
        esito = "non_finito"
    elif giro.get("fermato"):
        esito = "fermato"
    elif _non_chiusi_del_giro(giro):
        esito = "incompleto"
    else:
        esito = "finito"
    parole = {
        "in_corso": ("in_corso", L("in corso", "in progress")),
        "finito": ("ok", L("finito", "finished")),
        "incompleto": ("attenzione", L("incompleto", "incomplete")),
        "fermato": ("neutra", L("fermato", "stopped")),
        "interrotto": ("attenzione", L("interrotto", "interrupted")),
        "non_finito": ("attenzione", L("non finito", "not finished")),
    }
    salute, parola = parole[esito]
    durata_s = (_dt(fine_intera) - _dt(inizio)).total_seconds() if inizio and fine_intera else None
    titolo = (
        L("Ultimo full run", "Last full run")
        if tipo == "full_run"
        else L("Ultimo scarico", "Last download")
    )
    if rilettura is not None and fine and fine_intera:
        pezzi = (_dt(fine) - _dt(inizio)).total_seconds()
        ultima = L(
            f"L'ultima volta, {quando(inizio)}, lo scarico è durato {durata(pezzi)} "
            f"e la rilettura {durata(rilettura.get('durata_s'))}.",
            f"Last time, {quando(inizio)}, the download took {durata(pezzi)} and the re-read {durata(rilettura.get('durata_s'))}.",
        )
    elif durata_s is not None:
        ultima = L(
            f"L'ultimo {nome} è partito {quando(inizio)} ed è durato {durata(durata_s)}.",
            f"The last {nome} started {quando(inizio)} and took {durata(durata_s)}.",
        )
    else:
        ultima = L(
            f"L'ultimo {nome} è partito {quando(inizio)} e non ha la riga di fine.",
            f"The last {nome} started {quando(inizio)} and has no end line.",
        )
    return {
        "nome": nome,
        "tipo": tipo,
        "esito": esito,
        "salute": salute,
        "parola": parola,
        "fine_intera": fine_intera,
        "durata_s": durata_s,
        "rilettura": rilettura.get("run_id") if rilettura else None,

        "frase": L(
            f"ultimo {nome} {quando(inizio)}, {parola}", f"last {nome} {quando(inizio)}, {parola}"
        ),
        "titolo": titolo,
        "nota": f"{parola}, {durata(durata_s)}" if durata_s is not None else parola,
        "ultima_volta": ultima,
    }


def _capsula(giro: dict | None, esito_run: dict | None = None) -> dict:
    ""





    t = P.CAPSULA
    comuni = {k: t[k] for k in ("aiuto_run", "aiuto_terminale", "da_terminale")}
    if not giro or not giro.get("inizio"):
        return {
            "simbolo": "mai",
            "salute": "neutra",
            "frase": t["mai"],
            "aiuto": t["aiuto_mai"],
            **comuni,
        }
    esito = giro.get("esito") or "finito"


    scarico = (
        giro.get("tipo") or ("scarico" if giro.get("nome") == "scarico" else "full_run")
    ) == "scarico"
    frase = t["scarico" if scarico else "full_run"].format(quando=quando(giro["inizio"]))
    if esito == "finito":
        simbolo, salute, coda = (
            ("pallino", "neutra", "senza_rilettura") if scarico else ("spunta", "ok", None)
        )
    elif esito == "fermato":
        simbolo, salute, coda = "fermato", "neutra", "fermato"
    elif esito == "in_corso":
        simbolo, salute, coda = "in_corso", "in_corso", "in_corso"
    else:

        simbolo, salute = "attenzione", "attenzione"
        coda = esito if esito in t else "non_finito"
    if coda:
        frase = f"{frase}, {t[coda]}"
    aiuto = " ".join(x for x in (giro.get("ultima_volta"), t["aiuto"]) if x)
    out = {"simbolo": simbolo, "salute": salute, "frase": frase, "aiuto": aiuto, **comuni}
    if esito_run:



        out.update(
            simbolo=esito_run["simbolo"],
            salute=esito_run["salute"],
            frase=esito_run["capsula"]["frase"],
            run_id=esito_run.get("run_id"),
            azione={
                "tipo": "apri_run",
                "arg": esito_run.get("run_id") or "",
                "etichetta": L("Vedi", "See"),
            },
        )
    return out




SALUTI = ("ok", "neutra", "in_corso", "attenzione", "errore")


def _peggiore(*saluti: str) -> str:
    return max(saluti, key=SALUTI.index) if saluti else "neutra"


def _gruppo_fonte(sid: str, s) -> str:
    if s.natura == "chiusa":
        return "chiuse"

    if s.natura == "da_costruire" or sid in P.A_PARTE:
        return "da_collegare"
    if sid in L0R.MANUALI:
        return "a_mano"
    if s.genere == "inventario":
        return "inventari"
    return "da_sole"


def _entra_in(sid: str, s) -> str | None:
    ""
    if s.genere == "inventario":
        return "l1_inventario"
    if sid == "ai-history":  # feeds the identity files, not an L1 stage
        return None
    return {"plaud": "l1_phase2", "tactiq": "l1_phase2", "personio": "l1_personio"}.get(
        sid, "l1_phase1"
    )


def _con_l_uscita(idx: Indice, ts: str | None, uscita: Path | None) -> str | None:
    ""







    if uscita is None or not uscita.exists():
        return ts
    u = _iso(uscita.stat().st_mtime)
    ts = _piu_vecchia(ts, u) if ts else u
    nome = USCITA_DALLA_CATENA.get(uscita)
    riga = idx.ultima(f"orchok|{nome}") if nome else None
    if riga and riga.get("ts") and (not ts or riga["ts"] > ts):
        ts = riga["ts"]
    return ts


def _l1_fonte(idx: Indice, sid: str, s) -> str | None:
    ""
    if s.genere == "inventario":
        trovate = [idx.ultima(f"orchok|{n}") for n in (INVENTARIO_L1, *INVENTARIO_L1_ANCHE)]
        return _piu_recente(*(d["ts"] for d in trovate if d))
    righe = [idx.ultima(f"src|l1|{n}") for n in L1_NOMI.get(sid, (f"{sid}-l1",))]
    ts = _piu_recente(*(d["ts"] for d in righe if d))
    return _con_l_uscita(idx, ts, L1_USCITA.get(sid))








DATO_VERO: dict = {}


def _dato_vero(sid: str) -> float | None:
    ""
    ore = [
        f.stat().st_mtime
        for schema in DATO_VERO.get(sid, ())
        for f in DATA_ROOT.glob(schema)
        if f.is_file() and not f.name.startswith(".")
    ]
    return max(ore) if ore else None


def _attesa_lettura(dato: str | None, lettura: str | None, scarichi: list[str]) -> str | None:
    ""





    if not dato or not lettura or dato <= lettura:
        return None
    dopo = [t for t in (_locale_da_utc(x) for x in scarichi) if t and t > lettura]
    return min([*dopo, dato])


def _in_fila(nomi: list[str]) -> str:
    ""
    if len(nomi) < 2:
        return "".join(nomi)
    return L(f"{', '.join(nomi[:-1])} e {nomi[-1]}", f"{', '.join(nomi[:-1])} and {nomi[-1]}")


@functools.cache
def _tetto_fonte(sid: str) -> int:
    ""

    return max((p.timeout_s for p in L0R.piano_in_vigore() if p.sorgente == sid), default=0)


_AZIONE_SCARICA_TESTO: Coppie = {"valore": ("Scarica adesso", "Download now")}


def _azione_scarica(sid: str, etichetta: str = scegli(_AZIONE_SCARICA_TESTO)["valore"]) -> dict:
    ""






    azione = {
        "tipo": "da_sola" if sid in CORSIE.LEGGERE else "l0",
        "arg": sid,
        "etichetta": etichetta,
    }
    tetto = _tetto_fonte(sid)
    if azione["tipo"] == "l0" and tetto > 3600:
        azione |= {
            "lungo": True,
            "nome": L(f"Scarica {P.nome_fonte(sid)}", f"Download {P.nome_fonte(sid)}"),
            "frase": L(
                "Finché scarica non parte nessun altro run, e i file nuovi prendono spazio sul disco.",
                "While it downloads no other run starts, and the new files take up disk space.",
            ),
            "step": L(
                f"può durare fino a {round(tetto / 3600)} ore a tentativo, e i tentativi sono tre",
                f"can take up to {round(tetto / 3600)} hours per attempt, and there are three attempts",
            ),
        }
    return azione


def _diagnosi_fonte(ultimo_t: dict, sid: str) -> dict | None:
    ""

    if ultimo_t.get("cartella"):
        return ERR.diagnosi_del_passo(Path(ultimo_t["cartella"]), ultimo_t.get("passo") or sid)
    try:

        locale = datetime.strptime(ultimo_t["ts"][:19], "%Y-%m-%dT%H:%M:%S").astimezone(UTC)
        dal = (locale - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S")
    except (KeyError, TypeError, ValueError):
        dal = None
    return ERR.diagnosi_dalla_coda(sid, dal)


def _azione_da_diagnosi(diagnosi: dict | None, sid: str) -> dict | None:
    ""


    if not diagnosi:
        return _azione_scarica(sid, L("Riprova", "Retry"))
    a = diagnosi.get("azione")
    if a and a["tipo"] == "l0" and a["arg"]:

        return _azione_scarica(a["arg"], a["etichetta"])
    return {"tipo": a["tipo"], "arg": a["arg"], "etichetta": a["etichetta"]} if a else None


def _vuota_non_rotta(ok_passo: dict, scaricata: str | None, ritmo: int, sid: str) -> bool:
    ""


    t = _dt(scaricata)
    if t is None or (datetime.now() - t).total_seconds() / 86400 > ritmo:
        return False
    ultimo = max((d for d in ok_passo.values() if d), key=lambda d: d["ts"], default=None)
    if ultimo and ultimo.get("cartella"):
        esame = ERR.esame_del_passo(Path(ultimo["cartella"]), ultimo.get("passo") or sid)
        if esame["avvisi"] or esame["diagnosi"]:
            return False
    return True


def fonti(
    idx: Indice, eta: dict[str, float | None], in_scarico: set[str], wa: dict | None = None
) -> list[dict]:
    ""



    out = []
    piano = list(L0R.PIANO)
    for sid, s in sorgenti.SORGENTI.items():
        gruppo = _gruppo_fonte(sid, s)
        passi = [p.nome for p in piano if p.sorgente == sid]
        dato = _iso(eta.get(sid))
        giorni = (time.time() - eta[sid]) / 86400 if eta.get(sid) else None
        ok_passo = {p: idx.ultima(f"l0ok|{sid}|{p}") for p in passi}
        tent_passo = {p: idx.ultima(f"l0t|{sid}|{p}") for p in passi}

        scaricata = (
            _piu_vecchia(*(d["ts"] for d in ok_passo.values() if d))
            if all(ok_passo.values())
            else None
        )
        senza_traccia = [p for p, d in ok_passo.items() if d is None]
        tentativi = [d for d in tent_passo.values() if d]
        ultimo_t = max(tentativi, key=lambda d: d["ts"]) if tentativi else None
        lettura = (
            _l1_fonte(idx, sid, s)
            if gruppo not in ("chiuse", "da_collegare") or sid in P.A_PARTE
            else None
        )
        da_leggere = (
            _attesa_lettura(dato, lettura, idx.scarichi.get(sid, []))
            if gruppo in ("da_sole", "inventari", "a_mano")
            else None
        )
        ritmo = s.ritmo_giorni
        nome = P.nome_fonte(sid)
        motivo = ""
        azione = None
        diagnosi = None
        vuota = False
        if gruppo == "chiuse":
            salute, parola = "neutra", L("Chiusa", "Closed")
            chiusa = _dt(f"{s.chiusa_il}T00:00:00") if s.chiusa_il else None
            motivo = L(
                f"Chiusa {quando(_iso(chiusa.timestamp())) if chiusa else ''}.",
                f"Closed {quando(_iso(chiusa.timestamp())) if chiusa else ''}.",
            ).replace(" .", ".")
        elif sid in P.A_PARTE:
            salute, parola = "neutra", L("A parte", "Set apart")
            motivo = P.A_PARTE[sid]
            if sid == "whatsapp" and wa:


                fino = _piu_recente(
                    (wa.get("completo") or {}).get("dati_fino_al"),
                    (wa.get("chat") or {}).get("dati_fino_al"),
                )
                if fino:
                    motivo += L(
                        f" Le chat ci sono {_wa_fino(fino)}",
                        f" The chats are there {_wa_fino(fino)}",
                    )
                    motivo += (
                        L(f", lette {quando(lettura)}.", f", read {quando(lettura)}.")
                        if lettura
                        else "."
                    )
        elif gruppo == "da_collegare":
            salute, parola = "neutra", L("Da collegare", "To connect")
            motivo = L("Dovrebbe esserci e non c'è ancora.", "It should be there and isn't yet.")

            motivo = P.DA_COLLEGARE_SERVE.get(sid) or motivo
        elif gruppo == "a_mano":
            if sid == "whatsapp" and wa is not None:
                salute, parola, motivo = _wa_riga(wa, ritmo, giorni)
            elif giorni is None:
                salute, parola, motivo = (
                    "neutra",
                    L("Non misurata", "Not measured"),
                    L("Non trovo la data del dato.", "Cannot find the data date."),
                )
            elif ritmo and giorni > ritmo:
                salute, parola = (
                    "neutra",
                    L(
                        f"Da portare, indietro di {giorni:.0f} giorni",
                        f"To bring in, {giorni:.0f} days behind",
                    ),
                )
                motivo = L(
                    f"Indietro di {giorni:.0f} giorni, la soglia è {ritmo}. {P.TOCCA_A_TE.get(sid, '')}",
                    f"Behind by {giorni:.0f} days, the threshold is {ritmo}. {P.TOCCA_A_TE.get(sid, '')}",
                ).strip()
            elif not ritmo:


                salute, parola = (
                    "neutra",
                    L(
                        f"A mano, ultimo dato {data_breve(dato)}",
                        f"Manual, last data {data_breve(dato)}",
                    ),
                )
                motivo = L(
                    f"Da qui non si vede se ce ne sono di nuovi. L'ultimo dato è {quando(dato)}.",
                    f"From here you can't tell if there are new ones. The last data is {quando(dato)}.",
                )
            else:
                salute, parola = "ok", L("A mano, aggiornata", "Manual, up to date")
            azione = {
                "tipo": "come_si_fa",
                "arg": sid,
                "etichetta": L("Come si fa", "How to do it"),
            }


            if sid == "voicememos" and (memo := _memo_da_trascrivere()):
                if _trascrizione_viva():
                    salute, parola = "in_corso", L("Si stanno trascrivendo", "Being transcribed")
                    motivo = L(
                        f"Whisper sta trascrivendo {_memo_n(memo)} sul Mac.",
                        f"Whisper is transcribing {_memo_n(memo)} on the Mac.",
                    )
                else:
                    salute, parola = (
                        "attenzione",
                        L(f"{_memo_n(memo)} da trascrivere", f"{_memo_n(memo)} to transcribe"),
                    )
                    motivo = L(
                        f"Nella cartella ci sono {_memo_n(memo)} senza trascrizione, e la pipeline non li legge "
                        "finché non sono trascritti. Li trascrive Whisper sul Mac, senza spesa.",
                        f"In the folder there are {_memo_n(memo)} without a transcript, and the pipeline doesn't read them until they're transcribed. Whisper transcribes them on the Mac, at no cost.",
                    )
                    azione = {
                        "tipo": "trascrivi_memo",
                        "arg": sid,
                        "etichetta": L(f"Trascrivi {_memo_n(memo)}", f"Transcribe {_memo_n(memo)}"),
                    }
        else:
            fallito = (
                ultimo_t is not None
                and _esito_riga(ultimo_t) == "errore"
                and not (ok_passo.get(ultimo_t.get("passo") or sid) or {}).get("ts", "")
                > ultimo_t["ts"]
            )





            fermi = [
                (p, d)
                for p, d in tent_passo.items()
                if d
                and _esito_riga(d) == "errore"
                and not (ok_passo.get(p) or {}).get("ts", "") > d["ts"]
            ]
            if set(passi) & in_scarico:
                salute, parola = "in_corso", L("In scarico", "Downloading")
            elif fermi and not fallito:
                passo_f, riga_f = max(fermi, key=lambda x: x[1]["ts"])
                salute, parola = "attenzione", L("Un passo non scarica", "A step isn't downloading")
                motivo = L(
                    f"Il passo {P.PASSI_GIRO.get(passo_f, passo_f)} non è riuscito {quando(riga_f['ts'])}, "
                    "il resto della fonte sì.",
                    f"Step {P.PASSI_GIRO.get(passo_f, passo_f)} failed {quando(riga_f['ts'])}, the rest of the source succeeded.",
                )
                diagnosi = _diagnosi_fonte(riga_f, sid)
                if diagnosi:
                    motivo = f"{motivo} {diagnosi['causa']} {diagnosi['rimedio']}"
            elif fallito:
                salute, parola = "errore", L("Non scarica", "Not downloading")
                motivo = L(
                    f"L'ultimo tentativo è fallito {quando(ultimo_t['ts'])}.",
                    f"The last attempt failed {quando(ultimo_t['ts'])}.",
                )

                diagnosi = _diagnosi_fonte(ultimo_t, sid)
                if diagnosi:
                    motivo = f"{diagnosi['causa']} {diagnosi['rimedio']}"
            elif giorni is None:
                salute, parola, motivo = (
                    "neutra",
                    L("Non misurata", "Not measured"),
                    L("Non trovo la data del dato.", "Cannot find the data date."),
                )
            elif ritmo and giorni > ritmo and _vuota_non_rotta(ok_passo, scaricata, ritmo, sid):

                salute, parola, vuota = "neutra", L("Niente di nuovo", "Nothing new"), True
                motivo = L(
                    f"Scaricata {quando(scaricata)}, ma l'ultimo dato è di {giorni:.0f} giorni fa. "
                    "La fonte risponde, semplicemente non è arrivato niente.",
                    f"Downloaded {quando(scaricata)}, but the last data is {giorni:.0f} days old. The source responds, there simply was nothing new.",
                )
            elif ritmo and giorni > ritmo:
                salute, parola = (
                    "attenzione",
                    L(f"Indietro di {giorni:.0f} giorni", f"Behind by {giorni:.0f} days"),
                )
                motivo = L(
                    f"Nessun dato nuovo da {giorni:.0f} giorni, la soglia è {ritmo}.",
                    f"No new data for {giorni:.0f} days, the threshold is {ritmo}.",
                )
            else:
                salute, parola = "ok", L("Aggiornata", "Up to date")
            azione = _azione_scarica(sid)
        import sb_lingua

        if gruppo in ("a_mano",):
            come = P.COME_A_MANO.get(sid, L("A mano.", "By hand."))
        elif gruppo in ("da_sole", "inventari"):
            numero = next((i for i, p in enumerate(piano, 1) if p.sorgente == sid), None)
            come = (
                L(
                    f"Da sola, nel full run. È lo scarico {numero} di {len(piano)}.",
                    f"On its own, in the full run. It's download {numero} of {len(piano)}.",
                )
                if numero
                else L("Da sola.", "On its own.")
            )
        elif gruppo == "chiuse":
            come = (s.perche if not sb_lingua.inglese() else "") or L("Chiusa.", "Closed.")
        else:




            come = P.DA_COLLEGARE_COME.get(sid) or (
                (getattr(P, "DA_COLLEGARE_COME_ALTRE", "") or s.cosa_e)
                if sb_lingua.inglese()
                else (s.note or s.cosa_e)
            )
        entra = _entra_in(sid, s) if gruppo not in ("chiuse", "da_collegare") else None
        out.append(
            {
                "id": sid,
                "nome": nome,
                "descrizione": P.descrizione_fonte(sid, s.cosa_e),
                "gruppo": gruppo,
                "natura": P.NATURE.get(s.natura, s.natura),
                "salute": salute,
                "parola": parola,
                "motivo": motivo,

                "vuota": vuota,
                "dato_del": dato,
                "giorni": round(giorni, 2) if giorni is not None else None,
                "scaricata": scaricata,
                "passi_senza_traccia": senza_traccia,
                "ultimo_tentativo": {
                    "quando": ultimo_t["ts"],
                    "esito": _esito_riga(ultimo_t),
                    "passo": ultimo_t.get("passo"),
                }
                if ultimo_t
                else None,
                "lettura": lettura,

                "da_leggere": da_leggere,
                "soglia": L(f"un dato nuovo entro {ritmo} giorni", f"new data within {ritmo} days")
                if ritmo and gruppo not in ("chiuse",)
                else "",
                "ritmo_giorni": ritmo,
                "come_si_aggiorna": come,
                "passi_a_mano": P.PASSI_A_MANO.get(sid) if gruppo == "a_mano" else None,
                "entra_in": {"id": entra, "nome": P.nome_stadio(entra, entra)} if entra else None,
                "azione": azione,
                "diagnosi": diagnosi,
                **(
                    {"import_whatsapp": {k: v for k, v in wa.items() if k != "eta"}}
                    if sid == "whatsapp" and wa
                    else {}
                ),
                "dettagli": {
                    "id": sid,
                    "passi": passi,
                    "da_dove": wa.get(
                        "da_dove", L("indice e date delle chat", "chat index and dates")
                    )
                    if sid == "whatsapp" and wa
                    else L("ricevuta dell'import", "import receipt")
                    if sid in RICEVUTE
                    else L("file più recente della cartella", "most recent file in the folder"),
                },
            }
        )
    return out





def _output_di(pid: str) -> tuple[Path, ...]:
    nlp = DATA_ROOT / "l3" / "nlp"
    meta = DATA_ROOT / "knowledge" / "meta"
    return {
        "l2_entity_map_cleanup": (DATA_ROOT / "enriched" / "entity-map.json",),
        "l2_ricorrenze": (meta / "ricorrenze-stadio.json",),
        "l3_calendario_ricorrenze": (meta / "ricorrenze-calendario-stadio.json",),
        "l3_extract": (nlp / "decisions.parquet", nlp / "entities.parquet"),
        "l3_extract_rel": (nlp / "relationship-facts.parquet",),
        "l3_deep_extract": (nlp / "deep-facts.parquet",),
    }.get(pid, ())


def _da_file(*percorsi: Path) -> dict:
    ""
    esistenti = [p for p in percorsi if p.exists()]
    if not esistenti:
        return {
            "quando": None,
            "esito": "mai",
            "durata_s": None,
            "fonte": L("nessun file prodotto", "no file produced"),
        }
    p = max(esistenti, key=lambda x: x.stat().st_mtime)
    return {
        "quando": _iso(p.stat().st_mtime),
        "esito": "ok",
        "durata_s": None,
        "fonte": L(
            f"dalla data del file che produce ({p.name})",
            f"from the date of the file it produces ({p.name})",
        ),
    }


def _riassunto(d: dict | None, fonte: str) -> dict:
    if d is None:
        return {"quando": None, "esito": "mai", "durata_s": None, "fonte": fonte}
    esito = _esito_riga(d)
    return {
        "quando": d.get("ts"),
        "esito": "ok" if esito == "ok" else "errore",
        "durata_s": d.get("duration_s"),
        "fonte": fonte,
    }


def _checkpoint() -> tuple[str | None, set[str]]:
    ""
    try:
        d = json.loads(XPR.PIPELINE_CHECKPOINT.read_text())
    except (OSError, ValueError):
        return None, set()
    quando_fine = _locale_da_utc(str(d.get("timestamp", ""))[:19]) or None
    return quando_fine, set(d.get("stages_run", []))


def _ultimo_file_pagato(cache: Path) -> float:
    ""



    with os.scandir(cache) as voci:
        firma = [cache.stat().st_mtime] + sorted(v.stat().st_mtime for v in voci if v.is_dir())
    memo_p = SYSTEM / "secondbrain-spesa-cache.json"
    try:
        memo = json.loads(memo_p.read_text())
    except (OSError, ValueError):
        memo = {}
    voce = memo.get(str(cache)) or {}
    if voce.get("firma") == firma and isinstance(voce.get("t"), int | float):
        return voce["t"]
    t = 0.0
    for radice, _, files in os.walk(cache):
        for f in files:
            try:
                t = max(t, os.stat(os.path.join(radice, f)).st_mtime)
            except OSError:
                continue
    t = t or cache.stat().st_mtime
    memo[str(cache)] = {"firma": firma, "t": t}
    if _secco_sul_vero(memo_p):
        return t
    try:
        tmp = memo_p.with_suffix(".tmp")
        tmp.write_text(json.dumps(memo))
        os.replace(tmp, memo_p)
    except OSError:
        pass
    return t


def _ultima_spesa(pid: str) -> dict:
    ""
    cache = CACHE_PAGATA[pid]
    if not cache.exists():
        return {
            "quando": None,
            "esito": "mai",
            "durata_s": None,
            "fonte": L("nessuna risposta del modello su disco", "no model response on disk"),
        }
    t = _ultimo_file_pagato(cache)
    ultimo = {
        "quando": _iso(t),
        "esito": "ok",
        "durata_s": None,
        "fonte": L(
            "dall'ultima risposta del modello salvata", "from the last saved model response"
        ),
    }
    meta = RIPARAZIONI.get(pid)
    if meta is not None and meta.exists():
        try:
            if json.loads(meta.read_text()).get("riparazione"):
                ultimo["nota"] = L(
                    f"Il file è stato riscritto {quando(_iso(meta.stat().st_mtime))} da una riparazione, senza il modello.",
                    f"The file was rewritten {quando(_iso(meta.stat().st_mtime))} by a repair, without the model.",
                )
        except (OSError, ValueError):
            pass
    return ultimo


def _membri(idx: Indice, pid: str) -> dict:
    ""
    date: dict[str, str | None] = {}
    for nome, nomi, uscita in MEMBRI_L1[pid]:
        ts = _piu_recente(*(d["ts"] for d in (idx.ultima(f"src|l1|{n}") for n in nomi) if d))
        date[nome] = _con_l_uscita(idx, ts, uscita)
    mancano = sorted(n for n, t in date.items() if t is None)
    vecchia = _piu_vecchia(*date.values())
    if vecchia is None:
        return {
            "quando": None,
            "esito": "mai",
            "durata_s": None,
            "fonte": L("nessuna traccia della lettura", "no trace of the read"),
            "membri": date,
        }
    ultimo = {
        "quando": vecchia,
        "esito": "ok",
        "durata_s": None,
        "fonte": L(
            "dal membro più indietro della lettura", "from the most-behind member of the read"
        ),
        "membri": date,
    }
    if mancano:
        ultimo["nota"] = L("Senza traccia: ", "No trace: ") + ", ".join(mancano) + "."
    return ultimo


def _ultimo_stadio(
    idx: Indice,
    p,
    giro: dict | None,
    fine_run: str | None,
    girati: set[str],
    spesa: dict[str, dict] | None = None,
) -> dict:
    if p.id == "l0_download":
        if giro is None:
            return {
                "quando": None,
                "esito": "mai",
                "durata_s": None,
                "fonte": L("nessun giro di scarico", "no download run"),
            }
        if giro.get("fine"):
            non_chiusi = ", ".join(_non_chiusi_del_giro(giro))
            esito = "incompleto" if non_chiusi else "ok"
            ultimo = {
                "quando": giro["fine"],
                "esito": esito,
                "durata_s": None,
                "fonte": L("dal diario dello scarico", "from the download log"),
            }
            if esito == "incompleto":
                ultimo["nota"] = L(f"Non chiusi {non_chiusi}.", f"Not closed {non_chiusi}.")
            return ultimo
        return {
            "quando": giro.get("inizio"),
            "esito": "senza_fine",
            "durata_s": None,
            "fonte": L(
                "dal diario dello scarico, senza la riga di fine",
                "from the download log, without the end line",
            ),
        }
    if p.id in MEMBRI_L1:
        return _membri(idx, p.id)
    if p.coi_modelli and p.id in CACHE_PAGATA:
        return (spesa or {}).get(p.id) or _ultima_spesa(p.id)
    d = idx.ultima(f"orch|{p.nome}")
    ultimo = _riassunto(d, L("dal registro della pipeline", "from the pipeline log"))
    if d is not None and _esito_riga(d) != "ok":
        ok = idx.ultima(f"orchok|{p.nome}")
        ultimo["ultimo_ok"] = ok["ts"] if ok else None
    if d is None and p.id == "l2_entity_map_cleanup" and p.id in girati:
        merge = idx.ultima("orchok|L2 Merge")
        if merge:


            return {
                "quando": merge["ts"],
                "esito": "ok",
                "durata_s": None,
                "fonte": L(
                    "insieme all'Unione dei contatti, nell'ultimo run",
                    "together with the contacts merge, in the last run",
                ),
            }
    if d is None and p.id in girati and fine_run:
        return {
            "quando": fine_run,
            "esito": "ok",
            "durata_s": None,
            "fonte": L(
                "dalla fine dell'ultimo run della pipeline", "from the end of the last pipeline run"
            ),
        }
    if d is None and _output_di(p.id):
        return _da_file(*_output_di(p.id))
    return ultimo




LEGGE_ANCHE = {
    "l1_speaker_analysis": ("plaud",),
    "l1_personio_assenze": ("personio",),
    "l1_phase3_wa_deep": ("whatsapp",),
}


def _della_lettura(pid: str) -> bool:
    ""
    return pid.startswith("l1_")


def _ore_da(ts: str | None) -> float | None:
    giorni = _giorni_da(ts)
    return giorni * 24 if giorni is not None else None


def _da_quanto(ts: str | None, adesso: datetime | None = None) -> str:
    ""

    t = _dt(ts)
    if t is None:
        return ""
    ore = max(0.0, ((adesso or datetime.now()) - t).total_seconds() / 3600)
    if ore < 1:
        return L("da meno di un'ora", "for less than an hour")
    if ore < 24:
        return (
            L("da un'ora", "for an hour")
            if int(ore) == 1
            else L(f"da {int(ore)} ore", f"for {int(ore)} hours")
        )
    giorni = int(ore // 24)
    return (
        L("da un giorno", "for a day")
        if giorni == 1
        else L(f"da {giorni} giorni", f"for {giorni} days")
    )


def _attesa_in_parole(ore: float) -> str:
    ""
    if ore < 48:
        n = max(1, round(ore))
        return L("da un'ora", "for an hour") if n == 1 else L(f"da {n} ore", f"for {n} hours")
    return L(f"da {round(ore / 24)} giorni", f"for {round(ore / 24)} days")


def stadi(
    idx: Indice,
    giro: dict | None,
    fonti_out: list[dict] | None = None,
    correnti: dict[str, str] | None = None,
    spesa: dict[str, dict] | None = None,
    soglia_ore: float = 24,
) -> list[dict]:
    ""









    correnti = correnti or {}
    fonti_out = fonti_out or []
    fine_run, girati = _checkpoint()
    ultimi = {p.id: _ultimo_stadio(idx, p, giro, fine_run, girati, spesa) for p in XPR.CATENA}

    def nuove_di(pid: str) -> list[dict]:
        ids = {f["id"] for f in fonti_out if (f.get("entra_in") or {}).get("id") == pid}
        ids |= set(LEGGE_ANCHE.get(pid, ()))
        return [f for f in fonti_out if f["id"] in ids and f.get("da_leggere")]

    nuove = {p.id: nuove_di(p.id) for p in XPR.CATENA if _della_lettura(p.id)}
    nomi_nuove = sorted({f["nome"] for v in nuove.values() for f in v})

    lettura_piu_nuova = _piu_recente(
        *(
            t
            for pid, u in ultimi.items()
            if _della_lettura(pid)
            for t in [u.get("quando"), *(u.get("membri") or {}).values()]
        )
    )
    out = []
    for i, p in enumerate(XPR.CATENA, 1):
        ultimo = ultimi[p.id]
        q = ultimo["quando"]
        perche = perche_aiuto = ""
        fonti_nuove: list[str] = []
        if correnti.get(p.id) == "in_corso" or (
            p.id == "l0_download" and giro and giro.get("vivo")
        ):
            stato, salute, parola, breve = (
                "in_corso",
                "in_corso",
                L("In corso", "In progress"),
                L("In corso", "In progress"),
            )
        elif p.coi_modelli:


            cm = _stato_coi_modelli(idx, p, ultimo)
            stato, salute, parola, breve = cm["stato"], cm["salute"], cm["parola"], cm["breve"]
            perche_aiuto, q = cm["aiuto"], cm["quando"]
        elif ultimo["esito"] == "errore":
            stato, salute, breve = "errore", "errore", L("Non riuscito", "Failed")
            parola = L(f"Non riuscito {data_breve(q)}", f"Failed {data_breve(q)}")
        elif ultimo["esito"] == "incompleto":
            stato, salute, breve = "incompleto", "attenzione", L("Incompleto", "Incomplete")
            parola = L(f"Incompleto {data_breve(q)}", f"Incomplete {data_breve(q)}")
        elif q is None:
            stato, salute, parola, breve = (
                "mai",
                "neutra",
                L("Mai fatto", "Never done"),
                L("Mai fatto", "Never done"),
            )
        elif _della_lettura(p.id) and nuove.get(p.id):
            mie = nuove[p.id]
            da = min(f["da_leggere"] for f in mie)
            ore = _ore_da(da) or 0.0


            stato, breve = (
                "da_rileggere",
                L(f"Non gira {_da_quanto(q)}", f"Not run {_da_quanto(q)}"),
            )
            salute = "attenzione" if ore >= soglia_ore else "neutra"
            parola = L(
                f"Non gira {_da_quanto(q)}, l'ultima volta {quando(q)}",
                f"Not run {_da_quanto(q)}, last time {quando(q)}",
            )
            fonti_nuove = [f["nome"] for f in mie]
            verbo = L("ha", "has") if len(mie) == 1 else L("hanno", "have")
            perche = L(
                f"{_in_fila(fonti_nuove)} {verbo} dati nuovi, arrivati {quando(da)}. "
                f"L'ultima lettura è stata {quando(q)}.",
                f"{_in_fila(fonti_nuove)} {verbo} new data, arrived {quando(da)}. The last read was {quando(q)}.",
            )

            ril = _rilettura()
            perche_aiuto = L(
                f"{_in_fila(fonti_nuove)} {verbo} dati nuovi, arrivati {quando(da)}. "
                f"Li legge {ril['nome']}{ril['coda']}.",
                f"{_in_fila(fonti_nuove)} {verbo} new data, arrived {quando(da)}. {ril['nome']} reads it{ril['coda']}.",
            )
        elif (
            p.id != "l0_download"
            and not _della_lettura(p.id)
            and (nomi_nuove or (lettura_piu_nuova and q < lettura_piu_nuova))
        ):
            stato, salute = "aspetta", "neutra"
            breve = L(f"Non gira {_da_quanto(q)}", f"Not run {_da_quanto(q)}")
            parola = L(
                f"Non gira {_da_quanto(q)}, l'ultima volta {quando(q)}",
                f"Not run {_da_quanto(q)}, last time {quando(q)}",
            )
            perche = (
                L(
                    f"I dati nuovi di {_in_fila(nomi_nuove)} arrivano qui dopo Rileggi e aggiorna.",
                    f"The new data from {_in_fila(nomi_nuove)} arrives here after Re-read and update.",
                )
                if nomi_nuove
                else L(
                    "La lettura è girata dopo questo step. Lo rimette al passo Rileggi e aggiorna.",
                    "The read ran after this step. Re-read and update brings it back in step.",
                )
            )
        else:
            stato, salute, breve = "fatto", "ok", L("Fatto", "Done")
            parola = L(f"Fatto {data_breve(q)}", f"Done {data_breve(q)}")
        aiuto = _aiuto_stadio(stato, parola, perche_aiuto or perche, q)
        da_solo = _da_solo(p)
        if stato == "aspetta" and da_solo.get("possibile"):

            da_solo = {
                **da_solo,
                "frase": L(
                    "Rifarlo adesso non porta i dati nuovi, prima serve Rileggi e aggiorna. ",
                    "Redoing it now doesn't bring the new data, Re-read and update is needed first. ",
                )
                + da_solo["frase"],
            }
        out.append(
            {
                "id": p.id,
                "numero": i,
                "nome": P.nome_stadio(p.id, p.nome),
                "nome_tecnico": p.nome,
                "frase": P.frase_stadio(p.id),
                "strato": p.strato,
                "tipo": p.tipo,

                "pagato": p.coi_modelli,
                "abbonamento": p.coi_modelli,

                "coi_modelli": p.coi_modelli,
                "ultimo": ultimo,
                "salute": salute,
                "parola": parola,

                "parola_breve": breve,

                "stato": stato,
                "data": data_breve(q) if q else "",

                "da_quanto": _da_quanto(q),
                "aiuto": aiuto,
                "perche": perche,
                "fonti_nuove": fonti_nuove,
                "gira_con": [
                    P.RUN[m]["nome"]
                    for m in ("run", "full", "full_completa", *MODI)
                    if _nel_run(p, m)
                ],


                "gira_con_run_unico": [
                    P.RUN[m]["nome"] for m in VOCI_RUN_UNICO if _nel_run_unico(p, m)
                ],
                "consuma": list(p.consuma),
                "produce": list(p.produce),
                "da_solo": da_solo,
            }
        )
    return out


def _aiuto_fonte(f: dict) -> str:
    ""

    gruppo = f.get("gruppo")
    pezzi = [f"{f['parola']}."]
    if gruppo == "chiuse":
        return L(
            f"{f['parola']}. Da questa fonte non arriva più niente, e non è un ritardo.",
            f"{f['parola']}. Nothing more comes from this source, and it's not a delay.",
        )
    if gruppo == "da_collegare":
        return L(
            f"{f['parola']}. È fra le fonti da collegare, oggi non si scarica.",
            f"{f['parola']}. It's among the sources to connect, it doesn't download today.",
        )
    if f.get("dato_del"):
        pezzi.append(
            L(
                f"L'ultimo dato è {quando(f['dato_del'])}.",
                f"The last data is {quando(f['dato_del'])}.",
            )
        )
    if gruppo == "a_mano":

        if f.get("motivo"):
            return " ".join([*pezzi[1:], f["motivo"].rstrip(".") + "."])
        pezzi.append(
            L(
                "Si aggiorna a mano, tocca a te. Nel dettaglio trovi come si fa.",
                "It's updated by hand, your turn. The detail shows how.",
            )
        )
    elif f.get("soglia"):
        pezzi.append(
            L(
                f"Si scarica nel full run, e diventa indietro se non arriva {f['soglia']}.",
                f"It downloads in the full run, and falls behind if {f['soglia']} doesn't arrive.",
            )
        )
    if f.get("motivo"):
        pezzi.append(f["motivo"].rstrip(".") + ".")
    if f.get("da_leggere"):
        pezzi.append(
            L(
                f"Ha dati nuovi arrivati {quando(f['da_leggere'])} e non ancora letti. Li legge Rileggi e aggiorna.",
                f"It has new data that arrived {quando(f['da_leggere'])} and not yet read. Re-read and update reads it.",
            )
        )
    return " ".join(pezzi)


def _aiuto_stadio(stato: str, parola: str, perche: str, q: str | None) -> str:
    ""

    if stato == "in_corso":
        return L("Sta girando adesso.", "Running now.")
    if stato in ("continua", "fuori"):

        return perche or parola
    if stato == "mai":
        return L("Non è mai girato.", "It has never run.")
    if stato == "errore":
        return L(
            f"L'ultimo giro, {quando(q)}, non è riuscito. Nel dettaglio trovi perché e come si rifà.",
            f"The last run, {quando(q)}, failed. The detail shows why and how to redo it.",
        )
    if stato == "incompleto":
        return L(
            f"L'ultimo giro, {quando(q)}, non ha chiuso tutto. Nel dettaglio trovi cosa manca.",
            f"The last run, {quando(q)}, didn't close everything. The detail shows what's missing.",
        )
    if stato in ("da_rileggere", "aspetta"):
        return f"{parola}. {perche}".strip()
    return L(
        f"Fatto {quando(q)}, ed è al passo con i dati.",
        f"Done {quando(q)}, and in step with the data.",
    )


def _nel_run(p, run: str) -> bool:
    if run == "run":

        return (p.id == "l0_download" or p.nel_perimetro("tutto")) and not getattr(
            p, "fuori_dal_regime", ""
        )
    if run == "full":
        return p.id == "l0_download" or p.nel_perimetro("ingest")
    if run == "full_completa":
        return p.id == "l0_download" or p.nel_perimetro("tutto")
    return p.nel_perimetro(run)





VOCI_RUN_UNICO = ("run", "l0", "rileggi", "propaga", "ricostruisci")


def _nel_run_unico(p, run: str) -> bool:
    ""

    if getattr(p, "fuori_dal_regime", ""):
        return False
    if run == "l0":
        return p.id == "l0_download"
    if run == "rileggi":

        return p.nel_perimetro("tutto")
    return _nel_run(p, run)


def _da_solo(p) -> dict:
    ""


    if p.id == "l0_download":
        return {
            "possibile": True,
            "perche": "",
            "frase": L(
                "Scarica tutte le fonti, senza rileggerle.",
                "Downloads all sources, without re-reading them.",
            ),
            "azione": {
                "tipo": "l0",
                "arg": "",
                "etichetta": L("Scarica tutte le fonti", "Download all sources"),
            },
        }
    if p.strato == "L1":

        ril = _rilettura()
        return {
            "possibile": False,
            "perche": L(
                f"Gli step della lettura si rifanno insieme, fonte per fonte, con {ril['nome']}.",
                f"The read steps are redone together, source by source, with {ril['nome']}.",
            ),
            "frase": "",
            "azione": ril["azione"],
        }
    frase = L(
        "Gira come dentro la catena, con le stesse istruzioni e lo stesso lucchetto. Per quel tempo non parte "
        "nessun altro run. Gli altri step non si toccano.",
        "Runs as inside the chain, with the same instructions and the same lock. During that time no other "
        "run starts. The other steps are untouched.",
    )
    if p.coi_modelli:
        frase += " It's paid, so it only starts when you confirm the spend twice."
    return {
        "possibile": True,
        "perche": "",
        "frase": frase,
        "azione": {
            "tipo": "stadio",
            "arg": p.id,
            "etichetta": L("Rifai solo questo step…", "Redo only this step…"),
        },
    }


@functools.cache
def _fase_dello_stadio() -> dict[str, str]:
    ""
    primi = {f["primo"]: f["id"] for f in P.FASI}
    out, corrente = {}, P.FASI[0]["id"]
    for p in XPR.CATENA:
        corrente = primi.get(p.id, corrente)
        out[p.id] = corrente
    return out


def _aiuto_fase(stato: str, frase: str, perche: str, n: int, vecchia: str | None) -> str:
    ""
    if stato == "scarico":
        return L(
            f"Fonti {frase}. Le altre le trovi in Fonti, ognuna con il suo motivo.",
            f"Sources {frase}. The others are in Sources, each with its reason.",
        )
    if stato == "continua":

        return perche or frase
    if stato == "in_corso":
        return L(
            f"Sta girando adesso, {frase.removeprefix('in corso, ')}.",
            f"Running now, {frase.removeprefix('in progress, ')}.",
        )
    if stato == "aspetta":
        return L(
            f"Questa fase non gira {_da_quanto(vecchia)}, l'ultima volta {quando(vecchia)}. {perche}",
            f"This phase hasn't run {_da_quanto(vecchia)}, last time {quando(vecchia)}. {perche}",
        ).strip()
    if stato in ("da_rileggere", "errore", "incompleto") and perche:
        return perche
    if stato in ("errore", "incompleto"):
        return L(
            f"{frase.capitalize()}. Nel dettaglio di ogni step trovi perché.",
            f"{frase.capitalize()}. The detail of each step shows why.",
        )
    return L(
        f"Gli step di questa fase sono al passo con i dati, l'ultimo giro {quando(vecchia)}.",
        f"The steps of this phase are in step with the data, the last run {quando(vecchia)}.",
    )


def fasi(stadi_out: list[dict], fonti_out: list[dict]) -> list[dict]:
    ""

    primi = {f["primo"]: f for f in P.FASI}
    gruppi: list[tuple[dict, list[dict]]] = []
    for s in stadi_out:
        if s["id"] in primi or not gruppi:
            gruppi.append((primi.get(s["id"], P.FASI[0]), []))
        gruppi[-1][1].append(s)
    out = []
    for fase, membri in gruppi:
        n = len(membri)
        saluti = [s["salute"] for s in membri]
        salute = _peggiore(*saluti)

        date_ok = [
            s["ultimo"]["quando"]
            for s in membri
            if s["ultimo"]["quando"] and s.get("stato") != "fuori"
        ]
        vecchia = min(date_ok) if date_ok else None
        pagata = all(s["pagato"] for s in membri)
        stati = [s.get("stato") for s in membri]
        perche, azione = "", None

        stato_fase = "fatti"
        if fase["id"] == "scarico":
            vive = [f for f in fonti_out if f["gruppo"] in ("a_mano", "da_sole", "inventari")]
            aggiornate = sum(f["salute"] in ("ok", "in_corso") for f in vive)
            frase = L(
                f"{aggiornate} su {len(vive)} aggiornate", f"{aggiornate} of {len(vive)} up to date"
            )
            stato_fase = "scarico"
            if salute == "in_corso":
                frase = L("in corso · ", "in progress · ") + frase
        elif pagata and salute != "in_corso":

            frase, stato_fase, perche = _fase_coi_modelli(membri)
        elif salute == "in_corso":
            fatti = sum(s["salute"] == "ok" for s in membri)
            frase, stato_fase = (
                L(f"in corso, {fatti} su {n} fatti", f"in progress, {fatti} of {n} done"),
                "in_corso",
            )
        elif salute == "errore":
            frase, stato_fase = (
                L(
                    f"{saluti.count('errore')} non riusciti su {n}",
                    f"{saluti.count('errore')} failed of {n}",
                ),
                "errore",
            )
        elif "incompleto" in stati:
            k = stati.count("incompleto")
            frase = (
                L("incompleti", "incomplete")
                if k == n
                else L(f"{k} su {n} incompleti", f"{k} of {n} incomplete")
            )
            stato_fase = "incompleto"
        elif "da_rileggere" in stati:

            k = stati.count("da_rileggere")
            frase = (
                L("dati nuovi da leggere", "new data to read")
                if k == n
                else L(f"{k} su {n} con dati nuovi", f"{k} of {n} with new data")
            )
            stato_fase = "da_rileggere"
            nomi = sorted({nome for s in membri for nome in s.get("fonti_nuove") or []})
            verbo = L("ha", "has") if len(nomi) == 1 else L("hanno", "have")

            ril = _rilettura()
            perche = L(
                f"{_in_fila(nomi)} {verbo} dati nuovi non ancora letti. "
                f"Li porta dentro {ril['nome']}{ril['coda']}.",
                f"{_in_fila(nomi)} {verbo} new data not yet read. {ril['nome']} brings it in{ril['coda']}.",
            )
            azione = ril["azione"]
        elif "aspetta" in stati:

            frase, stato_fase = (
                L(f"non gira {_da_quanto(vecchia)}", f"not run {_da_quanto(vecchia)}"),
                "aspetta",
            )
            perche = next((s["perche"] for s in membri if s.get("stato") == "aspetta"), "")
        else:
            k = saluti.count("ok")
            frase = L("fatti", "done") if k == n else L(f"{k} su {n} fatti", f"{k} of {n} done")
        out.append(
            {
                "id": fase["id"],
                "nome": fase["nome"],
                "etichetta": fase["etichetta"],
                "descrizione": fase["descrizione"],
                "pagata": pagata,
                "stadi": [s["id"] for s in membri],

                "salute": "neutra" if pagata and salute not in ("in_corso", "errore") else salute,
                "frase": frase,
                "stato": stato_fase,

                "perche": perche,
                "azione": azione,
                "aiuto": _aiuto_fase(stato_fase, frase, perche, n, vecchia),
                "quando": vecchia,
                "data": data_breve(vecchia) if vecchia else L("mai", "never"),
            }
        )
    return out








LOCK_RUN = SYSTEM / "secondbrain-run.lock"
SB_RUN = ROOT / "tools" / "secondbrain" / "sb-run.py"

LOCKS_PIPELINE = ("pipeline-run", "l0-refresh")


def _adesso() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _lock_tenuto(percorso: Path) -> bool:
    ""

    if not percorso.exists():
        return False
    richiesta = struct.pack("qqihh", 0, 0, 0, fcntl.F_WRLCK, os.SEEK_SET)
    try:
        with percorso.open("rb") as fh:
            risposta = fcntl.fcntl(fh, fcntl.F_GETLK, richiesta)
    except OSError:
        return False
    return struct.unpack("qqihh", risposta)[3] != fcntl.F_UNLCK


def _gira_dall_app() -> dict | None:
    ""
    if not _lock_tenuto(LOCK_RUN):
        return None
    try:
        return json.loads(LOCK_RUN.read_text(encoding="utf-8") or "{}")
    except (OSError, ValueError):
        return {}


def _avvio_processo(pid: int) -> str:
    ""
    try:
        return subprocess.run(
            ["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return ""


def _avvio_del_mac() -> float | None:
    ""
    try:
        out = subprocess.run(
            ["sysctl", "-n", "kern.boottime"], capture_output=True, text=True, timeout=5
        ).stdout
        return float(re.search(r"sec = (\d+)", out).group(1))
    except (subprocess.SubprocessError, OSError, AttributeError):
        return None


_LIBC = ctypes.CDLL("/usr/lib/libSystem.dylib", use_errno=True)


def _marcato(pid: int, marca: bytes) -> bool:
    ""
    mib = (ctypes.c_int * 3)(1, 49, pid)
    size = ctypes.c_size_t(0)
    if _LIBC.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or not size.value:
        return False
    buf = ctypes.create_string_buffer(size.value)
    if _LIBC.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
        return False
    return marca in buf.raw[: size.value]


def _coda(percorso: Path, byte: int = 65536) -> list[str]:
    try:
        with percorso.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - byte))
            return fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []


# The runner and sb-run.py write English. The Italian words are still accepted, so logs written
# by older versions keep reading the same way.
# "Nothing left open" in the run diary: "none" now, "nessuno" in older diaries.
_NESSUNO = ("", "none", "nessuno")
_RE_FINE = re.compile(r"^── (?:exit|(?:end|fine) .*?· exit) (-?\d+)")
_RE_ESITO_MODO = re.compile(r"(?:Outcome|Esito): (.+?) \(exit (-?\d+)\)\s*$")
_RE_ESITO_SOLO = re.compile(r"── (?:outcome|esito): (OK|FAILED|FALLITO) ──")


_RE_CONTO_ESITO = re.compile(r"(\d+)/(\d+)")
_RE_MORTI = re.compile(r"(?:dead|morti): ([^(]+)")
# Words of the outcome line that mean "something did not close" (English first, then the old Italian).
_ESITO_SALTATI = ("skipped:", "saltati:")
_ESITO_MORTI = ("dead:", "morti")
_ESITO_NON_PULITO = (
    "sources not closed",
    "fonti non chiuse",
    "vanished",
    "spariti",
    *_ESITO_SALTATI,
    *_ESITO_MORTI,
)


def _racconto(esito: dict, comando: str, righe: list[str]) -> str:
    ""





    frase = esito.get("frase") or ""
    conto = _RE_CONTO_ESITO.search(frase)
    chiusi, totale = (int(conto[1]), int(conto[2])) if conto else (None, None)
    comando = _comando_interno(comando)
    i = comando.split().index("--solo-stadio") if "--solo-stadio" in comando.split() else -1
    stadio = comando.split()[i + 1] if 0 <= i < len(comando.split()) - 1 else None
    if esito["esito"] == "ok":
        if stadio:
            return L(
                f"Ha rifatto {P.nome_stadio(stadio, stadio)}.",
                f"It redid {P.nome_stadio(stadio, stadio)}.",
            )



        dopo = list(esito.get("step_al_giro_dopo") or [])
        if dopo:
            nomi = [P.nome_stadio(s, s) for s in dopo]
            chiave = "racconto_continua_1" if len(dopo) == 1 else "racconto_continua_n"
            return P.ESITO_RUN[chiave].format(n=len(dopo), elenco=_in_fila(nomi))
        if not totale:
            return L("È finito bene.", "It finished cleanly.")

        n = _fonti_da_collegare(frase, righe)
        coda = (
            L(
                f" {n} fonti non sono ancora collegate, non c'è niente da rifare.",
                f" {n} sources are not connected yet, nothing to redo.",
            )
            if n
            else ""
        )
        return L(f"Ha chiuso tutti i {totale} step.{coda}", f"It closed all {totale} steps.{coda}")
    if esito["esito"] == "incompleto":
        if chiusi is not None and chiusi == totale:


            return L(
                f"Ha chiuso tutti i {totale} step, ma un controllo sul risultato non torna.",
                f"It closed all {totale} steps, but a check on the result doesn't add up.",
            )
        if chiusi is not None:
            return L(
                f"Ha chiuso {chiusi} step su {totale}.", f"It closed {chiusi} of {totale} steps."
            )
        return L("Qualche passo non si è chiuso.", "Some step didn't close.")
    if esito["esito"] == "fallito":
        if m := _RE_MORTI.search(frase):
            per_nome = {p.nome: p.id for p in XPR.CATENA}
            nomi = [
                P.nome_stadio(per_nome.get(x.strip(), x.strip()), x.strip())
                for x in m[1].split(",")
                if x.strip()
            ]
            return L(
                f"Si è fermato a {_in_fila(nomi)}, gli step dopo non sono partiti.",
                f"It stopped at {_in_fila(nomi)}, the steps after didn't start.",
            )
        return L("Non è finito.", "It didn't finish.")
    if esito["esito"] == "fermato":
        return L("Fermato prima della fine.", "Stopped before the end.")
    if esito["esito"] == "non_partito":
        return L(
            "Non è partito, stava già girando un altro run.",
            "It didn't start, another run was already going.",
        )
    if esito["esito"] == "interrotto":


        if esito.get("motivo_tipo") == "riavvio" or (
            not esito.get("motivo_tipo") and ("riavviato" in frase or "restarted" in frase)
        ):
            return L("Interrotto, il Mac si è riavviato.", "Interrupted, the Mac restarted.")


        rc = esito.get("rc")
        if isinstance(rc, int) and (rc < 0 or rc in (130, 143)):
            return P.ESITO_RUN["racconto_segnale"]
        return L(
            "Interrotto, il registro non dice com'è finito.",
            "Interrupted, the log doesn't say how it ended.",
        )
    return ""


def _esito_dal_log(r: dict) -> dict:
    ""

    righe = _coda(Path(r["log"]))
    esito = _esito_grezzo(r, righe)
    racconto = _racconto(esito, r.get("comando", ""), righe)
    fuori = {
        **esito,
        "frase": _frase_a_vista(esito, r, racconto, righe),
        "frase_registro": esito.get("frase"),
        "racconto": racconto,
    }

    chi = _chi_ha_fermato(r, esito)
    if chi:
        fuori["fermato_da"] = chi
    return fuori




CHI_FERMA = ("app", "terminale", "richiesta", "fuori")


def _frase_fermato(r: dict) -> str:
    ""





    chi = _chi_della_riga(r)
    if chi == "app":
        return P.CAPSULA["fermato_app"]
    if chi == "terminale":
        return P.RUN_E_STIMA["fermato_terminale"]
    return P.RUN_E_STIMA["fermato_richiesta"]


def _chi_della_riga(r: dict) -> str:
    ""








    chiesto = r.get("chiesto_da")
    if chiesto == "app" and r.get("regola") in REGOLE_DELLA_FERMATA:
        return "app"
    if chiesto == "terminale" or "da un terminale" in str(r.get("fermato") or ""):
        return "terminale"
    return "richiesta"


def _chi_ha_fermato(r: dict, esito: dict) -> str | None:
    ""



    if esito.get("esito") != "fermato":
        return None
    if r.get("da_terminale"):
        return "fuori"
    return _chi_della_riga(r)


def _nome_del_passo(x: str) -> str:
    ""

    if x in P.PASSI_GIRO:
        return P.PASSI_GIRO[x]
    if x in P.FONTI:
        return P.nome_fonte(x)
    return _nome_dello_stadio(x)


def _nomi_non_chiusi(campo: str) -> str:
    ""

    nomi = [_nome_del_passo(x.strip()) for x in campo.split(",") if x.strip()]
    if not nomi:
        return ""
    chiave = "registro_non_chiuso_1" if len(nomi) == 1 else "registro_non_chiusi_n"
    return P.ESITO_RUN[chiave].format(elenco=ESITO._elenco(nomi, P.ESITO_RUN))


def _frase_a_vista(esito: dict, r: dict, racconto: str, righe: list[str]) -> str:
    ""









    frase = esito.get("frase") or ""
    k = esito.get("esito")
    if k == "fermato" and r.get("fermato"):
        return _frase_fermato(r)
    if k == "interrotto" and esito.get("rc") is None and r.get("motivo"):
        motivo = str(r["motivo"])
        tipo = r.get("motivo_tipo") or (
            "riavvio" if ("riavviato" in motivo or "restarted" in motivo) else "custode"
        )
        return P.ESITO_RUN["registro_riavvio" if tipo == "riavvio" else "registro_senza_fine"]
    comando = _comando_interno(r.get("comando", ""))
    if "xs-l0-refresh.py" in comando or "sb-full.py" in comando:
        fine = _fine_giro(Path(r.get("cartella", "")))


        if fine and fine not in _NESSUNO and (k, esito.get("rc")) in (("ok", 0), ("incompleto", 1)):
            return _nomi_non_chiusi(fine) or frase
        return frase
    dal_log = next(
        (
            m.group(1)
            for riga in reversed(righe)
            if (m := _RE_ESITO_MODO.search(riga) or _RE_ESITO_SOLO.search(riga))
        ),
        "",
    )
    if dal_log and frase == dal_log and racconto:
        return racconto
    return frase


def _esito_grezzo(r: dict, righe: list[str]) -> dict:
    rc = None
    for riga in reversed(righe):
        m = _RE_FINE.match(riga)
        if m:
            rc = int(m.group(1))
            break
    frase = ""
    for riga in reversed(righe):
        m = _RE_ESITO_MODO.search(riga) or _RE_ESITO_SOLO.search(riga)
        if m:
            frase = m.group(1)
            break
    comando = _comando_interno(r.get("comando", ""))
    giro = "xs-l0-refresh.py" in comando or "sb-full.py" in comando
    if giro:
        fine = _fine_giro(Path(r.get("cartella", "")))
        if fine:
            frase = (
                L(f"restano da chiudere {fine}", f"{fine} left to close")
                if fine not in _NESSUNO
                else L("tutte le fonti del giro chiuse", "all run sources closed")
            )
    if r.get("fermato"):
        return {
            "esito": "fermato",
            "frase": L(f"fermato ({r['fermato']})", f"stopped ({r['fermato']})"),
            "rc": rc,
        }
    if rc is None:
        return {
            "esito": "interrotto",
            "frase": r.get("motivo") or L("nessuna riga di fine nel log", "no end line in the log"),
            "rc": None,

            "motivo_tipo": r.get("motivo_tipo"),
        }
    if rc == 0:
        uscita = {"esito": "ok", "frase": frase or L("chiuso", "closed"), "rc": 0}
        if giro and r.get("cartella"):


            dopo = _step_al_giro_dopo_del_giro(Path(r.get("cartella", "")))
            if dopo:
                uscita["step_al_giro_dopo"] = dopo
        return uscita
    if rc == 75:
        return {
            "esito": "non_partito",
            "frase": L(
                "la pipeline era gia' occupata da un altro run e non ha girato",
                "the pipeline was already busy with another run and did not run",
            ),
            "rc": 75,
        }
    if rc < 0 or rc in (130, 143):


        return {"esito": "interrotto", "frase": P.ESITO_RUN["registro_segnale"], "rc": rc}
    if "--solo-stadio" in comando and rc == 2:


        if not any(x in frase for x in (*_ESITO_SALTATI, *_ESITO_MORTI)):
            return {"esito": "ok", "frase": frase, "rc": 2}
        return {
            "esito": "non_partito",
            "frase": frase or L("lo step non e' partito", "the step did not start"),
            "rc": 2,
        }
    argv = comando.split()
    if ("--solo" in argv or "--only" in argv) and "xs-pipeline-run.py" in comando and rc == 2:
        return {
            "esito": "non_partito",
            "frase": frase or L("stadio non lanciabile da solo", "stage not launchable on its own"),
            "rc": 2,
        }
    if giro and rc == 2:
        return {
            "esito": "non_partito",
            "frase": L(
                "il giro non e' partito (copertura o fonte sconosciuta)",
                "the run did not start (coverage or unknown source)",
            ),
            "rc": 2,
        }
    if giro and rc == 1:
        return {
            "esito": "incompleto",
            "frase": frase or L("qualche passo non chiuso", "some step not closed"),
            "rc": 1,
        }
    if rc == 2:


        if _solo_note_di_stato(frase, righe):
            return {"esito": "ok", "frase": frase, "rc": 2}
        return {"esito": "incompleto", "frase": frase or L("INCOMPLETA", "INCOMPLETE"), "rc": 2}


    return {"esito": "fallito", "frase": frase or P.ESITO_RUN["registro_errore"], "rc": rc}


_RE_AVVISI_ESITO = re.compile(r", (?:avvisi|warnings): (\d+)")


_RE_INNOCUI_TESTO: Coppie = {
    "valore": (
        r"(\d+) (?:invariati|ripresi dal run fermato|fuori da questo run singolo)",
        r"(\d+) (?:unchanged|resumed from the stopped run|out of this single run"
        r"|invariati|ripresi dal run fermato|fuori da questo run singolo)",
    )
}
_RE_INNOCUI = _DueForme(_RE_INNOCUI_TESTO)


def _solo_note_di_stato(frase: str, righe: list[str]) -> bool:
    ""




    conto, avvisi = _RE_CONTO_ESITO.search(frase), _RE_AVVISI_ESITO.search(frase)
    if not conto or not avvisi or any(x in frase for x in _ESITO_NON_PULITO):
        return False
    if int(conto[1]) + sum(int(n) for n in _RE_INNOCUI.findall(frase)) != int(conto[2]):
        return False
    n, inizi = int(avvisi[1]), (
        *XPR.NOTE_FONTI,
        *getattr(XPR, "NOTE_FONTI_VECCHIE", ()),
        XPR.AVVISO_PRIMA,
        *getattr(XPR, "AVVISI_PRIMA_VECCHI", ()),
    )
    for i in range(len(righe) - 1, -1, -1):
        if "completed_with_warnings" in righe[i]:
            sotto = [r.split(" - ", 1)[-1] for r in righe[i + 1 : i + 1 + n]]
            return len(sotto) == n and all(r.startswith(inizi) for r in sotto)
    return False


def _fonti_da_collegare(frase: str, righe: list[str]) -> int:
    ""
    if m := re.search(r"(?:fonti da collegare|sources to connect): (\d+)", frase):
        return int(m[1])

    mai, segno = next(
        ((r, s) for r in reversed(righe) for s in ("mai costruite", "never built") if s in r),
        ("", ""),
    )
    elenco = mai.split(segno, 1)[-1].split(":", 1)[-1].split(" (", 1)[0] if mai else ""
    return len([x for x in elenco.split(",") if x.strip()]) if mai else 0


def _fine_giro(cartella: Path) -> str | None:
    ""
    diario = cartella / "esiti.tsv"
    for riga in reversed(_coda(diario, 16384)):
        campi = riga.split("\t")
        if len(campi) >= 3 and DG.e_fine(campi[1]):



            return _non_chiusi_scritti(campi)
    return None


def _step_al_giro_dopo_del_giro(cartella: Path) -> list[str]:
    ""

    diario = cartella / "esiti.tsv"
    if not diario.is_file():
        return []
    for riga in reversed(_coda(diario, 16384)):
        campi = riga.split("\t")
        if len(campi) >= 3 and DG.e_fine(campi[1]):
            return list(_giro_dopo(campi)["step_al_giro_dopo"])
    return []


def _chiusura_orfana(r: dict) -> dict:
    ""

    log = Path(r["log"])
    if any(_RE_FINE.match(x) for x in _coda(log, 4096)):
        quando = datetime.fromtimestamp(log.stat().st_mtime).strftime("%Y-%m-%dT%H:%M:%S")
        return {"fine": quando}
    battito = log.with_suffix(".battito")
    ultimo = next((p.stat().st_mtime for p in (battito, log) if p.exists()), None)
    avvio_mac = _avvio_del_mac()
    try:
        inizio = datetime.strptime(r["inizio"], "%Y-%m-%dT%H:%M:%S").timestamp()
    except (KeyError, ValueError):
        inizio = 0.0
    if avvio_mac and avvio_mac > inizio:
        motivo_tipo = "riavvio"
        motivo = L(
            f"il Mac si e' riavviato ({datetime.fromtimestamp(avvio_mac):%d/%m %H:%M})",
            f"the Mac restarted ({datetime.fromtimestamp(avvio_mac):%d/%m %H:%M})",
        )
    else:
        motivo_tipo = "custode"
        motivo = L(
            "il custode del run si e' chiuso senza scrivere la fine",
            "the run keeper closed without writing the end",
        )
    quando = datetime.fromtimestamp(ultimo).strftime("%Y-%m-%dT%H:%M:%S") if ultimo else _adesso()

    rimasti = rimasti_del_run(r["run_id"])

    return {
        "fine": quando,
        "esito": "interrotto",
        "motivo": motivo,
        "motivo_tipo": motivo_tipo,
        "rimasti": rimasti,
    }


def _runs() -> list[dict]:
    if not RUNS.exists():
        return []
    per_id: dict[str, dict] = {}
    for riga in RUNS.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(riga)
        except ValueError:
            continue
        per_id.setdefault(d["run_id"], {}).update(d)


    runs = sorted(
        (d for d in per_id.values() if "log" in d and "inizio" in d), key=lambda d: d["inizio"]
    )
    vivo_id = (_gira_dall_app() or {}).get("run_id")
    chiusure = []
    for r in runs:



        r.pop("fermato_da", None)
        r["vivo"] = r.get("fine") is None and r["run_id"] == vivo_id
        if r.get("fine") is None and not r["vivo"]:
            c = _chiusura_orfana(r)
            r.update(c)
            chiusure.append({"run_id": r["run_id"], **c})
        if not r["vivo"]:
            r.update({k: v for k, v in _esito_dal_log(r).items() if k not in r or k == "frase"})
    if chiusure:
        with RUNS.open("a", encoding="utf-8") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            for c in chiusure:
                fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    return runs






DIARIO_TERMINALE = SYSTEM / "runs-da-terminale.jsonl"
_SCRIPT_TERMINALE = {
    "giro": "tools/cross-source/xs-l0-refresh.py",
    "rilettura": "tools/cross-source/xs-pipeline-run.py",
}


def _pid_di(pid, script: str) -> bool:
    ""
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError, TypeError):
        return False
    try:
        comando = subprocess.run(
            ["ps", "-o", "command=", "-p", str(int(pid))], capture_output=True, text=True, timeout=5
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return True
    return Path(script).name in comando


def _esito_terminale(tipo: str, rc, cartella: str | None) -> tuple[str, str]:
    ""
    if rc is None:
        return "interrotto", L("si è chiuso senza scrivere come", "it closed without writing how")
    if rc == 75:
        return "non_partito", L(
            "non è partito, girava già un altro run",
            "it didn't start, another run was already going",
        )
    if rc in (130, 143) or rc < 0:
        return "fermato", L("fermato", "stopped")
    if tipo == "giro":
        if rc == 0:
            return "ok", L("tutte le fonti chiuse", "all sources closed")


        fine = next(
            (
                DG.leggi_fine(_campi_dg(r.split("\t")))
                for r in reversed(_coda(Path(cartella or "") / "esiti.tsv", 8192))
                if DG.e_fine((r.split("\t") + [""])[1])
            ),
            DG.Fine(),
        )

        quali = ESITO._elenco([_nome_del_passo(x) for x in fine.non_chiusi], P.ESITO_RUN)
        return "incompleto", L(
            f"con fonti non chiuse, {quali}", f"with sources not closed, {quali}"
        ) if quali else L("con fonti non chiuse", "with sources not closed")
    if rc == 0:
        return "ok", L("finita", "finished")
    if rc == 2:
        return "incompleto", L("finita, incompleta", "finished, incomplete")


    return "fallito", L("si è fermata con un errore", "it stopped with an error")


def _runs_da_terminale() -> list[dict]:
    ""

    if not DIARIO_TERMINALE.exists():
        return []
    per_id: dict[str, dict] = {}
    for riga in DIARIO_TERMINALE.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(riga)
        except ValueError:
            continue
        if d.get("run_id"):
            per_id.setdefault(d["run_id"], {}).update(d)

    cartella_del_giro = {
        str(d.get("pid")): d.get("cartella") for d in per_id.values() if d.get("tipo") == "giro"
    }
    out = []
    for d in per_id.values():
        tipo = d.get("tipo", "")
        if tipo not in _SCRIPT_TERMINALE or "inizio" not in d:
            continue
        if tipo == "giro" and d.get("cartella"):
            log = str(Path(d["cartella"]) / "esiti.tsv")
        elif cartella_del_giro.get(str(d.get("giro_pid"))):
            log = str(Path(cartella_del_giro[str(d.get("giro_pid"))]) / "log" / "ingest.log")
        else:

            log = str(DIARIO_TERMINALE.with_name(f"{d['run_id']}.log"))
        if d.get("fine") is None and _pid_di(d.get("pid"), _SCRIPT_TERMINALE[tipo]):
            continue
        esito, frase = _esito_terminale(tipo, d.get("rc"), d.get("cartella"))
        riga = {
            "run_id": d["run_id"],
            "etichetta": f"terminale-{tipo}",
            "comando": " ".join([_SCRIPT_TERMINALE[tipo], *d.get("argomenti", [])]),
            "pid": d.get("pid"),
            "log": log,
            "cartella": d.get("cartella"),
            "inizio": d["inizio"],
            "fine": d.get("fine"),
            "esito": esito,
            "frase": frase,
            "rc": d.get("rc"),
            "vivo": False,
            "da_terminale": True,
        }
        if esito == "fermato":



            riga["fermato_da"] = _chi_ha_fermato(riga, {"esito": esito})
            riga["racconto"] = _racconto({"esito": esito, "frase": frase}, riga["comando"], [])
        if tipo == "giro" and esito == "ok" and d.get("cartella"):




            dopo = _step_al_giro_dopo_del_giro(Path(d["cartella"]))
            if dopo:
                riga["step_al_giro_dopo"] = dopo
                riga["racconto"] = _racconto(
                    {"esito": esito, "frase": frase, "step_al_giro_dopo": dopo}, riga["comando"], []
                )
        out.append(riga)
    return out






_SOLO_LETTURA = {
    "--dry-run",
    "--controlla",
    "--check",
    "--sabota",
    "--self-test",
    "--help",
    "-h",
    "elenco",
    "list",
    "--json-only",
}


_CATENE = re.compile(r"full-run[\w.-]*\.sh|xs-l0-refresh\.py|xs-pipeline-run\.py|wa-l0l3-full\.py")
_INTERPRETI = ("python", "zsh", "bash", "sh", "dash")


def _eseguito(argv: list[str]) -> str | None:
    ""

    if not argv or not Path(argv[0]).name.lower().startswith(_INTERPRETI):
        return None
    for t in argv[1:]:
        if t == "-c":
            return None
        if not t.startswith("-"):
            return Path(t).name
    return None


def _processi_pipeline() -> list[dict]:
    ""







    vivo = _gira_dall_app() or {}
    marche = [f"SBK_RUN_ID={vivo['run_id']}".encode()] if vivo.get("run_id") else []

    marche += [f"SBK_RUN_ID={d['run_id']}".encode() for d in _scarichi_soli() if d["vivo"]]


    marche.append(b"SBK_RUN_ID=controlli-")
    try:
        out = subprocess.run(
            ["ps", "-axo", "pid=,etime=,command="], capture_output=True, text=True, timeout=15
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return []
    io = os.getpid()
    vivi = []
    for riga in out.splitlines():
        parti = riga.split(None, 2)
        if len(parti) < 3 or not parti[0].isdigit() or int(parti[0]) == io:
            continue
        argv = parti[2].split()
        nome = _eseguito(argv)
        if (
            not nome
            or nome.startswith(("sb-app", "sb-run", "xs-util-"))

            or nome in ("xs-l3-search.py", "sb-cerca.py")
            or _SOLO_LETTURA & set(argv)
        ):
            continue
        script = nome.endswith(".py") and (
            nome.startswith(("xs-", "rq")) or "-l0-" in nome or "-l1-" in nome
        )
        if not (script or _CATENE.fullmatch(nome)):
            continue
        pid = int(parti[0])
        if any(_marcato(pid, m) for m in marche):
            continue
        vivi.append(
            {
                "pid": pid,
                "etime": parti[1],
                "script": nome,
                "footprint": CTL.phys_footprint(pid) or 0,
            }
        )
    return vivi




NOMI_SCRIPT = {
}


def _nome_script(script: str) -> str:
    ""

    if script in NOMI_SCRIPT:
        it, en = NOMI_SCRIPT[script]
        return L(it, en)
    for p in L0R.PIANO:
        if any(str(a).endswith("/" + script) or a == script for a in p.args):
            nome = P.nome_fonte(p.sorgente)
            if nome:
                return L(f"lo scarico di {nome}", f"the {nome} download")
    return L(f"un passo della pipeline ({script})", f"a pipeline step ({script})")


def _occupato_da_fuori() -> list[str]:
    motivi = [
        L(f"lock «{n}» tenuto", f"lock «{n}» held")
        for n in LOCKS_PIPELINE
        if _lock_tenuto(DATA_ROOT / ".locks" / f"{n}.lock")
    ]
    motivi += [
        L(
            f"{p['script']} (pid {p['pid']}, da {p['etime']})",
            f"{p['script']} (pid {p['pid']}, running for {p['etime']})",
        )
        for p in _processi_pipeline()
    ]
    return motivi







_OPZIONI_INTERNE = {
    "--all": "--tutto",
    "--propagate": "--propaga",
    "--rebuild": "--ricostruisci",
    "--then-ingest": "--poi-ingest",
    "--single-stage": "--solo-stadio",
    "--allow-spend": "--consenti-spesa",
}


def _comando_interno(comando: str) -> str:
    """A command typed with the English flags, rewritten with the internal names the app reads."""
    return " ".join(
        "--solo" if a == "--only" else _OPZIONI_INTERNE.get(a, a) for a in comando.split()
    )


def _era_run_unico(cartella: Path, giri: int = 4) -> bool:
    ""




    g = RIPRESA.leggi_giro(cartella, [])
    if not g.trovato or g.modo != "tutto":
        return False
    if (g.spesa or "tutti") == "tutti":
        return True
    vecchio = next(
        (c.split(" ", 1)[1] for c in g.testa or [] if c.startswith("riprende ") and " " in c),
        None,
    )
    return bool(vecchio and giri > 0 and _era_run_unico(cartella.parent / vecchio, giri - 1))


def _nome_run(r: dict) -> str:
    comando = _comando_interno(r.get("comando", ""))
    if "--solo-stadio" in comando:
        argv = comando.split()
        sid = (
            argv[argv.index("--solo-stadio") + 1]
            if argv.index("--solo-stadio") + 1 < len(argv)
            else ""
        )
        passo = XPR.CATENA_PER_ID.get(sid)
        return L(
            f"Solo {P.nome_stadio(sid, passo.nome if passo else sid)}",
            f"Only {P.nome_stadio(sid, passo.nome if passo else sid)}",
        )
    if "--poi-ingest" in comando:
        return P.RUN["full"]["nome"]
    if "xs-l0-refresh.py" in comando or ("sb-full.py" in comando and "--solo-scarico" in comando):
        argv = comando.split()
        if "--solo" in argv and argv.index("--solo") + 1 < len(argv):
            return L(
                f"Scarico di {P.nome_fonte(argv[argv.index('--solo') + 1])}",
                f"Download of {P.nome_fonte(argv[argv.index('--solo') + 1])}",
            )
        return P.RUN["l0"]["nome"]
    if "sb-full.py" in comando and "--dopo-abbonamento" in comando:

        return P.RIPARTENZA["nome_run"]
    if "sb-full.py" in comando:
        nome = P.RUN["full_completa" if "--modo tutto" in comando else "full"]["nome"]
        if "--modo tutto" in comando and r.get("etichetta") == "full-run":

            nome = P.RUN["run"]["nome"]
        if "--modo tutto" in comando and r.get("etichetta") == ETICHETTA_NOTTE:


            nome = P.NOTTE["nome_run"]
        if "--modo tutto" in comando and "--riprendi" in comando and "run" in P.RUN:


            argv = comando.split()
            i = argv.index("--riprendi") + 1
            if i < len(argv) and _era_run_unico(Path(argv[i])):
                nome = P.RUN["run"]["nome"]
        return L(f"{nome}, ripresa", f"{nome}, resumed") if "--riprendi" in comando else nome
    for m in MODI:
        if f"--{m}" in comando:
            return P.RUN[m]["nome"]
    return r.get("etichetta", "run")


def _riga_avanzamento(av: dict | None, scarico_prima: bool = False) -> str:
    ""
    if not av:
        return ""
    passi = av.get("passi") or []

    fatti = sum(p["stato"] in ESITO.STATI_PASSO_CHIUSI for p in passi)
    c = av.get("corrente")
    if av.get("tipo") == "giro":
        if av.get("pausa"):
            pausa = av["pausa"]
            return RIPRESA.frase_in_pausa(
                [_fonte_del_passo(p) for p in pausa["prima_di"]],
                pausa["dal"],
                [_fonte_del_passo(p) for p in pausa.get("attivi") or []],
            )
        dentro = (av.get("dentro") or [None])[0]
        if c and c.get("id") in ("ingest", "tutto") and dentro:

            riga = _riga_avanzamento(dentro, scarico_prima=True)


            fase = _fase_dello_stadio().get(((dentro or {}).get("corrente") or {}).get("id") or "")
            nome_fase = next((f["nome"] for f in P.FASI if f["id"] == fase), None)
            prima = f"{nome_fase}, " if nome_fase else L("Lettura, ", "Read, ")
            return prima + riga[:1].lower() + riga[1:]
        if c:
            sorgente = next((p.get("sorgente") for p in passi if p["id"] == c.get("id")), None)
            nome = P.nome_fonte(sorgente) if sorgente else c["nome"]
            return L(
                f"Scarico {fatti + 1} di {len(passi)}, adesso {nome}.",
                f"Download {fatti + 1} of {len(passi)}, now {nome}.",
            )


        interrotti = sum(p["stato"] == "interrotto" for p in passi)


        dello_scarico = [p for p in passi if p["id"] not in ("backup-kb", "ingest", "tutto")]
        if (
            interrotti
            and {p["id"] for p in passi if p["stato"] == "interrotto"} == {"backup-kb"}
            and dello_scarico
            and all(p["stato"] in ESITO.STATI_PASSO_CHIUSI for p in dello_scarico)
        ):
            return P.RUN_E_STIMA["copia_interrotta"]
        if interrotti:
            return _riga_con_interrotti("passi", fatti - interrotti, len(passi), interrotti)


        if not av.get("fine") and _fase_del_run(av)[0] == "copia":
            return P.RUN_E_STIMA["copia_in_corso"]
        return L(
            f"Scarico, {fatti} passi su {len(passi)}.", f"Download, {fatti} steps of {len(passi)}."
        )

    fuori = set(_step_del_run()["fuori"])
    nel_run = [p for p in passi if p.get("id") not in fuori]
    fatti = sum(p["stato"] in ESITO.STATI_PASSO_CHIUSI for p in nel_run) + (
        1 if scarico_prima else 0
    )
    n = len(nel_run) + (1 if scarico_prima else 0)
    if c:
        riga = L(
            f"Step {fatti + 1} di {n}, adesso {P.nome_stadio(c['id'], c['nome'])}",
            f"Step {fatti + 1} of {n}, now {P.nome_stadio(c['id'], c['nome'])}",
        )

        return riga + (
            L(f", da {durata(c['da_s'])}.", f", for {durata(c['da_s'])}.")
            if c.get("da_s") is not None
            else "."
        )

    interrotti = sum(p["stato"] == "interrotto" for p in nel_run)
    if interrotti:
        return _riga_con_interrotti("step", fatti - interrotti, n, interrotti)
    return L(f"{fatti} step su {n}.", f"{fatti} steps of {n}.")


def _riga_con_interrotti(cosa: str, chiusi: int, n: int, interrotti: int) -> str:
    ""

    t = P.CONTI_E_QUANDO
    parte_chiusi = t[f"{cosa}_chiusi_1" if chiusi == 1 else f"{cosa}_chiusi_n"].format(
        f=chiusi, n=n
    )
    parte_interrotti = t["interrotti_1" if interrotti == 1 else "interrotti_n"].format(i=interrotti)
    riga = t["riga_giro_interrotti" if cosa == "passi" else "riga_step_interrotti"].format(
        chiusi=parte_chiusi, interrotti=parte_interrotti
    )
    return riga[:1].upper() + riga[1:]


def verdetto(
    fonti_out: list[dict],
    stadi_out: list[dict],
    runs: list[dict],
    occupato: bool = False,
    spazio: dict | None = None,
    soglia_ore: float = 24,
    *,
    nome_run: Callable[[dict], str] | None = None,
) -> dict:
    ""









    per_id = {s["id"]: s for s in stadi_out}
    ke = per_id.get("l2_knowledge_extract", {}).get("ultimo", {})
    ke_q = ke.get("quando") if ke.get("esito") == "ok" else ke.get("ultimo_ok")
    automatiche = [f for f in fonti_out if f["gruppo"] in ("da_sole", "inventari")]
    scaricate = _piu_recente(*(f["scaricata"] for f in automatiche))
    orologi = L(
        f"Fonti scaricate {quando(scaricate)}. Conoscenza aggiornata {quando(ke_q)}.",
        f"Sources downloaded {quando(scaricate)}. Knowledge updated {quando(ke_q)}.",
    )

    def v(
        livello: str,
        titolo: str,
        frase: str = "",
        azione: dict | None = None,
        oggetto: dict | None = None,
    ) -> dict:
        if (
            occupato
            and azione
            and azione["tipo"] in ("l0", "modo", "run", "full", "full_completa", "pulisci_lock")
        ):
            azione = None
        return {
            "livello": livello,
            "titolo": titolo,
            "frase": frase,
            "orologi": orologi,

            "scaricate": scaricate,
            "nel_cervello": ke_q,
            "azione": azione,
            "oggetto": oggetto,
        }

    if spazio and spazio.get("salute") == "errore":
        return v(
            "errore",
            L("Il disco è quasi pieno.", "The disk is almost full."),
            spazio.get("frase", ""),
            {"tipo": "strumenti", "arg": "disco", "etichetta": L("Vedi il disco", "See the disk")},
            {"tipo": "strumenti", "id": "disco"},
        )
    ultimo = runs[-1] if runs else None
    if ultimo and not ultimo.get("vivo") and ultimo.get("esito") in ("fallito", "interrotto"):
        return v(
            "errore",
            L("L'ultimo run non è finito.", "The last run didn't finish."),

            f"{(nome_run or _nome_run)(ultimo)}, {ultimo.get('frase') or ultimo.get('esito')}.",
            {"tipo": "apri_run", "arg": ultimo["run_id"], "etichetta": L("Vedi", "See")},
            {"tipo": "run", "id": ultimo["run_id"]},
        )
    rotte = [f for f in automatiche if f["salute"] == "errore"]
    if rotte:


        tentato = _piu_recente(*((f.get("ultimo_tentativo") or {}).get("quando") for f in rotte))
        quando_tentato = (
            " " + P.CONTI_E_QUANDO["ultimo_tentativo"].format(quando=quando(tentato))
            if tentato
            else ""
        )
        if len(rotte) == 1:
            f = rotte[0]
            return v(
                "errore",
                L(f"{f['nome']} non scarica.", f"{f['nome']} isn't downloading."),
                (f["motivo"] + quando_tentato).strip(),
                _azione_da_diagnosi(f.get("diagnosi"), f["id"]),
                {"tipo": "fonte", "id": f["id"]},
            )
        return v(
            "errore",
            L(f"{len(rotte)} fonti non scaricano.", f"{len(rotte)} sources aren't downloading."),
            ", ".join(f["nome"] for f in rotte) + "." + quando_tentato,
        )
    # A stage whose last attempt failed (also in a run started from the terminal, which is not in `runs`):
    # the data is not in step, whatever the clocks say.
    falliti = [s for s in stadi_out if s.get("salute") == "errore"]
    if falliti:
        s = falliti[0]
        frase = f"Last attempt {quando((s.get('ultimo') or {}).get('quando'))}."
        if len(falliti) > 1:
            frase += f" Also failed: {', '.join(x['nome'] for x in falliti[1:])}."
        return v(
            "errore",
            f"{s['nome']} failed in the last run.",
            frase,
            (s.get("da_solo") or {}).get("azione"),
            {"tipo": "stadio", "id": s["id"]},
        )
    giorni_ke = _giorni_da(ke_q)
    soglia_ke = getattr(sbk_config, "KB_SILENZIO_GIORNI", 7)
    if giorni_ke is not None and giorni_ke > soglia_ke:
        return v(
            "errore",
            L(
                f"La conoscenza è ferma da {giorni_ke:.0f} giorni.",
                f"The knowledge has been idle for {giorni_ke:.0f} days.",
            ),
            L("Serve un full run.", "A full run is needed."),
        )
    indietro = [f for f in automatiche if f["salute"] == "attenzione"]
    if indietro:
        f = indietro[0]
        frase = L(
            f"Di solito ne arrivano entro {f['ritmo_giorni']} giorni.",
            f"Usually they arrive within {f['ritmo_giorni']} days.",
        )
        if len(indietro) > 1:
            frase += L(
                f" Indietro anche {', '.join(x['nome'] for x in indietro[1:])}.",
                f" Also behind: {', '.join(x['nome'] for x in indietro[1:])}.",
            )
        return v(
            "attenzione",
            L(
                f"{f['nome']} non porta dati nuovi da {f['giorni']:.0f} giorni.",
                f"{f['nome']} has brought no new data for {f['giorni']:.0f} days.",
            ),
            frase,
            _azione_scarica(f["id"]),
            {"tipo": "fonte", "id": f["id"]},
        )

    ril = _rilettura()
    rileggi = ril["azione"]
    nuove = [f for f in fonti_out if f.get("da_leggere")]
    if nuove:
        ore = _ore_da(min(f["da_leggere"] for f in nuove)) or 0.0
        nomi = _in_fila([f["nome"] for f in nuove])
        verbo = L("ha", "has") if len(nuove) == 1 else L("hanno", "have")
        frase = L(
            f"{nomi} {verbo} dati nuovi. Li porta dentro {ril['nome']}{ril['coda']}.",
            f"{nomi} {verbo} new data. {ril['nome']} brings it in{ril['coda']}.",
        )
        if ore >= soglia_ore:
            return v(
                "attenzione",
                L(
                    f"I dati nuovi aspettano {_attesa_in_parole(ore)}.",
                    f"The new data has been waiting {_attesa_in_parole(ore)}.",
                ),
                frase,
                rileggi,
                {"tipo": "fase", "id": "lettura"},
            )
        return v(
            "neutra",
            L("Ci sono dati nuovi da rileggere.", "There is new data to re-read."),
            frase,
            rileggi,
            {"tipo": "fase", "id": "lettura"},
        )

    letta = _piu_recente(*(s["ultimo"].get("quando") for s in stadi_out if _della_lettura(s["id"])))
    if letta and ke_q and letta > ke_q:
        return v(
            "neutra",
            L(
                "Ci sono dati letti che non sono ancora nel cervello.",
                "There is read data not yet in the brain.",
            ),
            L(
                f"Li porta dentro {ril['nome']}{ril['coda']}.",
                f"{ril['nome']} brings it in{ril['coda']}.",
            ),
            rileggi,
            {"tipo": "fase", "id": "conoscenza"},
        )
    if not ke_q:
        # A fresh install: never read into the brain, so nothing can be "in step" yet. A source counts as
        # connected when it has any data: downloaded, imported by hand (WhatsApp, Telegram...) or already read.
        if not any(f.get(k) for f in fonti_out for k in ("scaricata", "dato_del", "lettura")):
            return v(
                "neutra",
                "Nothing is connected yet.",
                "Connect a source and download or import it (docs/CONNECTING.md), "
                "then Re-read and update builds the knowledge.",
            )
        return v(
            "neutra",
            "The knowledge is not built yet.",
            "Re-read and update builds it from what you downloaded, at no cost.",
            rileggi,
            {"tipo": "fase", "id": "conoscenza"},
        )
    return v("ok", L("I dati sono al passo.", "The data is in step."))








_FUORI_DAL_RUN = {
    "terminale": (":!tools/secondbrain",),
    "app": tuple(
        f":!tools/secondbrain/{x}"
        for x in (
            "app",
            "regole",
            "sb-app.py",
            "installa.py",
            "sb_parole.py",
            "sb_errori.py",

            "sb_parole_*.py",
            "sb_comandi_*.py",

            "sb_progetti_comandi.py",
            "sb_progetti_parole.py",
            "sb_nome_app.py",

        )
    ),
}





_DEL_RUN_IN_SECONDBRAIN = (
    "sb_personal.py",
    "sb_lingua.py",
    "sb_corsie.py",
    "sb_ripresa.py",
    "sb_nome_app.py",
    "sb_forma.py",
)



APP_CONOSCE_FRASE_CODICE = "SB_APP_FRASE_CODICE"


def _app_conosce_frase_codice() -> bool:
    if os.environ.get(APP_CONOSCE_FRASE_CODICE) == "1":
        return True
    return not os.environ.get("SB_LINGUA")


def _esclusi_dal_run(chi: str) -> tuple[str, ...]:
    ""

    if chi != "terminale":
        return _FUORI_DAL_RUN.get(chi, ())
    try:
        voci = sorted(p.name for p in (ROOT / "tools" / "secondbrain").iterdir())
    except OSError:
        return _FUORI_DAL_RUN["terminale"]
    return tuple(f":!tools/secondbrain/{x}" for x in voci if x not in _DEL_RUN_IN_SECONDBRAIN)


def _cambi_dopo_il_codice(inizio: str | None, chi: str, codice: str) -> dict | None:
    ""

    try:
        r = subprocess.run(
            [
                "git",
                "log",
                f"{codice}..HEAD",
                "--format=%h%x09%ct%x09%s",
                "--",
                "tools",
                *_esclusi_dal_run(chi),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    commit = []
    for riga in r.stdout.splitlines():
        h, ct, msg = (riga.split("\t", 2) + ["", ""])[:3]
        commit.append(
            {"hash": h, "quando": _iso(float(ct)) if ct.isdigit() else None, "messaggio": msg}
        )
    if not commit:
        return None
    t0 = _dt(inizio) if inizio else None
    if t0 is None:
        ora = L("di partenza", "it started from")
    elif t0.date() == datetime.now().date():
        ora = L(f"delle {t0:%H:%M}", f"of {t0:%H:%M}")
    else:


        art = "dell'" if t0.day in (1, 8, 11) else "del "
        ora = L(f"{art}{t0.day}/{t0:%m} alle {t0:%H:%M}", f"of {t0.day}/{t0:%m} at {t0:%H:%M}")
    n = len(commit)

    frase = L(
        f"Il run gira dal codice {ora}, "
        + ("una modifica arrivata dopo entra" if n == 1 else f"{n} modifiche arrivate dopo entrano")
        + " dal prossimo run o dalla ripresa.",
        f"The run uses the code {ora}, "
        + (
            "one change made since then comes in"
            if n == 1
            else f"{n} changes made since then come in"
        )
        + " with the next run or the resume.",
    )
    ultimo = max(c["quando"] or "" for c in commit)
    return {"commit": commit, "file": [], "ultimo": ultimo, "frase": frase, "codice": codice}


def _codice_del_run_app(run_app: dict | None) -> str | None:
    ""


    run_app = run_app or {}
    return run_app.get("codice") if run_app.get("copia") else None


def _cambi_del_run_app(run_app: dict) -> dict | None:
    ""



    if run_app.get("codice") and not run_app.get("copia"):
        return None
    return cambi_durante(run_app["inizio"], "app", _codice_del_run_app(run_app))


def _giro_vivo_per_se(giro: dict) -> bool:
    ""



    if DIARIO_TERMINALE.exists():
        try:
            righe = DIARIO_TERMINALE.read_text(encoding="utf-8").splitlines()
        except OSError:
            righe = []
        per_id: dict[str, dict] = {}
        for riga in righe:
            try:
                d = json.loads(riga)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("run_id"):
                per_id.setdefault(d["run_id"], {}).update(d)
        for d in per_id.values():
            if (
                d.get("tipo") == "giro"
                and d.get("fine") is None
                and d.get("cartella")
                and Path(d["cartella"]) == Path(giro.get("cartella") or "/")
                and _pid_di(d.get("pid"), _SCRIPT_TERMINALE["giro"])
            ):
                return True
    codice = giro.get("codice")
    return bool(codice) and bool(copia_ferma._processi_con_lo_sha({codice}))


def _codice_del_giro(giro: dict | None) -> str | None:
    ""


    giro = giro or {}
    if not giro.get("codice") or not giro.get("vivo"):
        return None
    return giro["codice"] if _giro_vivo_per_se(giro) else None


def cambi_durante(inizio: str | None, chi: str, codice: str | None = None) -> dict | None:
    if codice:

        if not _app_conosce_frase_codice():
            return None
        return _cambi_dopo_il_codice(inizio, chi, codice)
    if not inizio:
        return None
    t0 = _dt(inizio)
    if t0 is None:
        return None
    escludi = _esclusi_dal_run(chi)
    commit, file_ = [], []
    try:
        r = subprocess.run(
            [
                "git",
                "log",
                f"--since={inizio[:19]}",
                "--format=%h%x09%ct%x09%s",
                "--",
                "tools",
                *escludi,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        for riga in r.stdout.splitlines():
            h, ct, msg = (riga.split("\t", 2) + ["", ""])[:3]
            commit.append(
                {"hash": h, "quando": _iso(float(ct)) if ct.isdigit() else None, "messaggio": msg}
            )
        s = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain", "--", "tools", *escludi],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        for riga in s.stdout.splitlines():
            percorso = riga[3:].strip().split(" -> ")[-1]
            f = ROOT / percorso
            if (
                f.is_file()
                and f.suffix in (".py", ".sh", ".json")
                and f.stat().st_mtime > t0.timestamp()
            ):
                file_.append(
                    {"file": percorso, "quando": _iso(f.stat().st_mtime), "salvato": False}
                )
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not commit and not file_:
        return None
    ultimo = max([c["quando"] or "" for c in commit] + [f["quando"] for f in file_])
    return {"commit": commit, "file": file_, "ultimo": ultimo}






COPIE_DIR = Path.home() / "Backups" / "sbk"
REGISTRO_COPIE = DATA_ROOT / "logs" / "backup-stderr.log"
SERVIZIO_COPIE = "com.sbk.backup"
_RE_SPAZIO_COPIE = re.compile(r"ratio: ([\d.]+) GB free, need ([\d.]+) GB")

_RE_SPAZIO_REGISTRO = re.compile(r"([\d.]+) GiB free, guard needs ([\d.]+) GiB")




_NOMI_COPIE: Coppie = {
    "l1": ("Il necessario", "The essentials"),
    "completo": ("Copia completa", "Full copy"),
    "l2": ("Sorgenti", "Sources"),



    "l3": ("Gli extra", "The extras"),
}
NOMI_COPIE = scegli(_NOMI_COPIE)


def _giudice_copie():
    ""

    cartella = str(TOOLS / "infrastructure")
    if cartella not in sys.path:
        sys.path.insert(0, cartella)
    import sb_backup_giudice

    return sb_backup_giudice


def giudizio_copie(righe: list[dict] | None) -> dict | None:
    ""


    try:
        G = _giudice_copie()
        riga = next((r for r in righe or [] if r.get("key") == SERVIZIO_COPIE), None) or {}
        eventi = G.leggi_eventi()
        return G.giudica(
            datetime.now().astimezone(),
            G.leggi_copie(COPIE_DIR, eventi),
            eventi,
            in_corso=riga.get("outcome") == "running",
            non_partito=bool(riga) and _non_partito(riga) and riga.get("outcome") != "running",
            fermo_dal=_con_fuso(riga.get("fermo_dal")) if riga.get("fermo_dal") else None,
            cartella=COPIE_DIR,
        )

    except Exception:  # noqa: BLE001
        return None


def _ultime_copie() -> dict[str, tuple[datetime, str]]:
    ""
    out: dict[str, tuple[datetime, str]] = {}
    for m in COPIE_DIR.glob("sbk-*.manifest.json") if COPIE_DIR.exists() else []:
        try:
            d = json.loads(m.read_text(encoding="utf-8"))
            t = datetime.fromisoformat(d["timestamp"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if d.get("verificato") is False:
            continue
        nome = m.name.removesuffix(".manifest.json")
        tipo = f"l{d['livello']}" if "livello" in d else ("completo" if "-full-" in nome else None)
        t = t.astimezone().replace(tzinfo=None) if t.tzinfo else t
        if tipo and (tipo not in out or t > out[tipo][0]):
            out[tipo] = (t, nome)
    return out


def _archivi_fatti() -> list[datetime]:
    ""

    out: list[datetime] = []
    for m in COPIE_DIR.glob("sbk-*.manifest.json") if COPIE_DIR.exists() else []:
        try:
            d = json.loads(m.read_text(encoding="utf-8"))
            t = datetime.fromisoformat(d["timestamp"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if d.get("verificato") is False:
            continue
        out.append(t if t.tzinfo else t.astimezone())
    return out


def _con_fuso(ts: str | None) -> datetime | None:
    ""
    try:
        t = datetime.fromisoformat(ts or "")
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def _esito_launchctl(servizio: str) -> int | None:
    ""



    if os.environ.get("SB_LAUNCHCTL_MUTO"):
        return None
    try:
        r = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=10)
        for riga in r.stdout.splitlines():
            pezzi = riga.split("\t")
            if len(pezzi) == 3 and pezzi[2] == servizio and pezzi[1].lstrip("-").isdigit():
                return int(pezzi[1]) or None
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return None


def _giro_della_domenica(righe: list[dict] | None = None, giudizio: dict | None = None) -> dict:
    ""






    if giudizio is not None:
        g = giudizio.get("giro") or {}
        problema = giudizio.get("stato") in ("serve_te", "danno")
        return {
            "esito": 1 if problema else 0,
            "frase": (giudizio.get("frase") or "") if problema else "",
            "quando": g.get("fine") or g.get("inizio"),
        }
    riga = next((r for r in righe or [] if r.get("key") == SERVIZIO_COPIE), None)
    non_partito = False
    if riga is not None:
        esito = _esito_da_riga(riga)
        non_partito = _non_partito(riga) and riga.get("outcome") != "failed"
    else:
        esito = 1 if _esito_launchctl(SERVIZIO_COPIE) else None
    frase, quando_err = "", None
    try:
        righe = REGISTRO_COPIE.read_text(encoding="utf-8", errors="replace").splitlines()
        errore = next((x for x in reversed(righe) if "[ERROR]" in x), "")
        quando_err = _iso(REGISTRO_COPIE.stat().st_mtime)
        m = _RE_SPAZIO_COPIE.search(errore)

        if riga is not None and riga.get("outcome") == "failed":
            if m2 := _RE_SPAZIO_REGISTRO.search(riga.get("detail") or ""):
                m, quando_err = m2, riga.get("last_run") or quando_err
        if m:

            libero, serve = (float(m.group(i)) * 1024**3 / 1e9 for i in (1, 2))


            try:

                restano = shutil.disk_usage(DATA_ROOT).free / 1e9
                oggi = L(f", oggi ne restano {restano:.0f}", f", {restano:.0f} left today")
            except OSError:
                oggi = ""

            giorno = quando(quando_err) if quando_err else ""
            vecchio = (g := _giorni_fa(quando_err)) is not None and g not in (0, 1)
            frase = (
                L(
                    f"{giorno[:1].upper()}{giorno[1:]} mancava spazio, servivano {serve:.0f} GB liberi e ce n'erano "
                    f"{libero:.0f}{oggi}.",
                    f"On {giorno} space was missing, {serve:.0f} GB free were needed and there were {libero:.0f}{oggi}.",
                )
                if vecchio
                else L(
                    f"Manca spazio sul disco, servono {serve:.0f} GB e ce ne sono {libero:.0f}{oggi}.",
                    f"The disk is out of space, {serve:.0f} GB needed and {libero:.0f} available{oggi}.",
                )
            )
        elif errore:

            frase = L("L'ultimo giro non è riuscito.", "The last run did not work.")
    except OSError:
        pass
    if non_partito:

        frase = L("L'ultimo giro non è partito.", "The last run didn't start.")
    if riga is not None and riga.get("last_run"):
        quando_err = riga["last_run"]
    return {"esito": esito, "frase": frase if esito not in (0, None) else "", "quando": quando_err}


def copie_di_sicurezza(righe: list[dict] | None = None) -> dict:
    ""



    if righe is None:
        righe = _righe_registro(None)
    ultime = _ultime_copie()
    giudizio = giudizio_copie(righe)
    try:
        soglia = _giudice_copie().GIORNI_DANNO
    except Exception:  # noqa: BLE001
        soglia = _costante(TOOLS / "util" / "sb-now.py", "BACKUP_ROSSO_GIORNI") or 8
    livelli = [
        {
            "tipo": tipo,
            "nome": NOMI_COPIE.get(tipo, tipo),
            "quando": t.strftime("%Y-%m-%dT%H:%M:%S"),
            "giorni": round((datetime.now() - t).total_seconds() / 86400, 1),
        }
        for tipo, (t, _) in sorted(
            ultime.items(),
            key=lambda kv: list(NOMI_COPIE).index(kv[0]) if kv[0] in NOMI_COPIE else 9,
        )
    ]
    l1 = max((ultime[k][0] for k in ("l1", "completo") if k in ultime), default=None)
    giorni_l1 = (datetime.now() - l1).total_seconds() / 86400 if l1 else None


    completa = ultime["completo"][0] if "completo" in ultime else None
    tipo_ultima = (
        None if l1 is None else ("completo" if completa is not None and completa >= l1 else "l1")
    )
    giro = _giro_della_domenica(righe, giudizio)

    if l1 is None:
        salute, frase = "errore", L("Non trovo nessuna copia del backup.", "No backup copy found.")
    elif giorni_l1 > soglia:
        salute = "errore"



        if tipo_ultima == "completo" or (completa is not None and completa.date() == l1.date()):
            giorni_c = (datetime.now() - (completa or l1)).total_seconds() / 86400
            frase = L(
                f"L'ultima copia completa del backup è di {giorni_c:.0f} giorni fa.",
                f"The last full backup copy is {giorni_c:.0f} days old.",
            )
        elif completa is not None:
            giorni_c = (datetime.now() - completa).total_seconds() / 86400
            frase = L(
                f"L'ultima copia completa del backup è di {giorni_c:.0f} giorni fa, poi {giorni_l1:.0f} "
                "giorni fa una copia del solo necessario.",
                f"The last full backup copy is {giorni_c:.0f} days ago, then {giorni_l1:.0f} days ago a copy of just the essentials.",
            )
        else:
            frase = L(
                f"L'ultima copia del backup è di {giorni_l1:.0f} giorni fa e ha solo il necessario.",
                f"The last backup copy is {giorni_l1:.0f} days old and has only the essentials.",
            )
    elif giro["frase"]:
        salute, frase = (
            "attenzione",
            L(
                f"Il giro della domenica non riesce. {giro['frase']}",
                f"The Sunday run is failing. {giro['frase']}",
            ),
        )
    else:
        salute, frase = "ok", L("Le copie sono recenti.", "The copies are recent.")
    if giudizio is not None:


        salute, frase = giudizio["salute"], giudizio["frase"]
    else:
        frase = L(
            f"{frase} Tutte stanno su questo Mac, nessuna fuori.",
            f"{frase} All are on this Mac, none off-site.",
        )
    return {
        "livelli": livelli,
        "giro_settimanale": giro,
        "fuori_dal_mac": False,
        "soglia_giorni": soglia,
        "salute": salute,
        "frase": frase,

        "giudizio": giudizio,
        "nota_breve": (giudizio or {}).get("nota_breve"),

        "ultima": l1.strftime("%Y-%m-%dT%H:%M:%S") if l1 else None,

        "ultima_tipo": tipo_ultima,
        "ultima_completa": completa.strftime("%Y-%m-%dT%H:%M:%S") if completa else None,
    }


def _frase_ultima_copia(copie: dict, lungo: bool = True) -> str:
    ""






    ultima, tipo, completa = (
        copie.get("ultima"),
        copie.get("ultima_tipo"),
        copie.get("ultima_completa"),
    )
    if not ultima:
        return L("Non c'è nessuna copia buona.", "There is no good copy.")
    solo_mac = lungo and not copie.get("fuori_dal_mac")
    if tipo == "l1" and completa and completa[:10] == ultima[:10]:
        tipo, ultima = "completo", completa
    if tipo == "completo":
        return L(
            f"L'ultima copia completa è {_del(ultima)}", f"The last full copy is {_del(ultima)}"
        ) + (L(" e sta solo su questo Mac.", " and is only on this Mac.") if solo_mac else ".")
    if tipo == "l1" and completa:
        poi = (
            L(
                f"poi {quando(ultima)} una copia del solo necessario",
                f"then {quando(ultima)} a copy of just the essentials",
            )
            if lungo
            else L(
                f"poi {quando(ultima)} una del solo necessario",
                f"then {quando(ultima)} one of just the essentials",
            )
        )
        return L(
            f"L'ultima copia completa è {_del(completa)}, {poi}.",
            f"The last full copy is {_del(completa)}, {poi}.",
        ) + (L(" Nessuna sta fuori da questo Mac.", " None is off this Mac.") if solo_mac else "")
    if tipo == "l1":
        return L(
            f"L'ultima copia è {_del(ultima)} e ha solo il necessario.",
            f"The last copy is {_del(ultima)} and has only the essentials.",
        ) + (L(" Nessuna sta fuori da questo Mac.", " None is off this Mac.") if solo_mac else "")
    return L(f"L'ultima copia buona è {_del(ultima)}", f"The last good copy is {_del(ultima)}") + (
        L(" e sta solo su questo Mac.", " and is only on this Mac.") if solo_mac else "."
    )









JOBS_DIR = TOOLS / "jobs"


LAVORI_TTL_S = 300





NOMI_LAVORI = {
    "com.sbk.backup": L("Il backup", "The backup"),
    "com.sbk.score-snapshot": L(
        "La foto notturna dei voti delle relazioni", "The nightly snapshot of relationship scores"
    ),
}


def _tabella_propria(valore) -> dict[str, str]:
    ""

    if not isinstance(valore, dict):
        return {}
    return {str(k): str(v) for k, v in valore.items()}


NOMI_LAVORI.update(
    _tabella_propria(dati_propri.carica("sb_app", "NOMI_LAVORI", {}, facoltativa=True))
)


_CAUSE_LAVORI: Coppie = {
    "valore": (
        ("not enough free disk", ("manca spazio sul disco", "out of disk space")),
    )
}
CAUSE_LAVORI = scegli(_CAUSE_LAVORI)["valore"]
_RIUSCITI = ("ok", "nothing")
_GIORNI_SETTIMANA_COPPIE: Coppie = {

    "valore": tuple(zip(sb_forma.calendario("it")["giorni"], sb_forma.calendario("en")["giorni"]))
}
_GIORNI_SETTIMANA = scegli(_GIORNI_SETTIMANA_COPPIE)["valore"]
_CAMPI_RIGA = (
    "key",
    "title",
    "outcome",
    "punctuality",
    "attention",
    "why",
    "detail",
    "last_run",
    "began_at",
    "history",
    "calendar",
    "schedule",
    "loaded",

    "previous_due",

    "fermo_dal",
)


def _jb_status():
    if str(JOBS_DIR) not in sys.path:
        sys.path.insert(0, str(JOBS_DIR))
    import jb_status

    return jb_status


def _firma_registro() -> str:
    ""
    try:
        cartella = _jb_status().JOBS_ROOT
        files = sorted(cartella.glob("events-*.jsonl"))[-2:]
        return "|".join(f"{f.name}:{f.stat().st_mtime_ns}" for f in files)
    except Exception:  # noqa: BLE001 -- without a registry there is no signature, it is recomputed
        return ""


def _serie_fallita(job: str, eventi: list[dict], archivi: list[datetime] | None = None) -> dict:
    ""












    fini, inizio, per_pid = [], None, {}
    for e in eventi:
        if e.get("job") != job or "[manuale]" in (e.get("detail") or ""):
            continue
        pid = e.get("pid")
        if e.get("phase") == "start":
            inizio = e.get("at")
            if pid is not None:
                per_pid[pid] = e.get("at")
        elif e.get("phase") == "end":
            da = per_pid.pop(pid, None) if pid is not None else inizio
            inizio = None
            if e.get("detail") != "dry run":
                fini.append((da, e))

    def fallita(inizio: str | None, e: dict) -> bool:
        if e.get("outcome") == "failed":
            return True
        if archivi is None or e.get("outcome") != "unknown":
            return False
        da, a = _con_fuso(inizio), _con_fuso(e.get("at"))
        if da is None or a is None:
            return False
        if any(da <= t <= a + timedelta(minutes=5) for t in archivi):
            return False
        return any(t < da for t in archivi)

    di_fila, dal = 0, None
    for inizio, e in reversed(fini):
        if not fallita(inizio, e):
            break
        di_fila += 1
        dal = e.get("at")
    return {"di_fila": di_fila, "dal": dal}


def _righe_registro(cache: dict | None) -> list[dict] | None:
    ""


    firma = _firma_registro()


    try:
        firma = f"{firma}|{_jb_status().jb_catalog.firma_scoperta()}" if firma else firma

    except Exception:  # noqa: BLE001
        pass
    tenuto = (cache or {}).get("lavori") or {}
    if (
        tenuto.get("firma") == firma
        and firma
        and time.time() - float(tenuto.get("quando") or 0) < LAVORI_TTL_S
    ):
        return tenuto.get("righe")
    try:
        jb = _jb_status()








        quadro = getattr(jb, "quadro", None)
        st = quadro(rete=False, scrivi=False) if callable(quadro) else jb.compute(rete=False)


        eventi = jb.read_events(months=12)

    except Exception:  # noqa: BLE001
        return None
    if st.get("error"):
        return None


    try:
        archivi = _archivi_fatti()

    except Exception:  # noqa: BLE001
        archivi = None
    righe = [
        {
            **{k: r.get(k) for k in _CAMPI_RIGA},
            **_serie_fallita(
                r.get("key", ""), eventi, archivi if r.get("key") == SERVIZIO_COPIE else None
            ),
        }
        for r in st.get("jobs", [])
        if r.get("where", "local") == "local"
    ]
    if cache is not None:
        cache["lavori"] = {"firma": firma, "quando": time.time(), "righe": righe}
    return righe


def _esito_da_riga(riga: dict) -> int | None:
    ""
    if riga.get("outcome") == "failed" or _non_partito(riga):
        return 1
    if riga.get("outcome") in _RIUSCITI:
        return 0
    return None


def _non_partito(riga: dict) -> bool:
    return riga.get("punctuality") in ("stale", "missed")


def _causa_lavoro(detail: str) -> str | None:
    d = (detail or "").lower()
    return next((it for en, it in CAUSE_LAVORI if en in d), None)


def _minuscola(nome: str) -> str:
    return nome[:1].lower() + nome[1:]


def _del(ts: str | None) -> str:
    ""
    if a := _con_articolo(ts):
        return L("dell'" if a[0] == "l'" else "del ", "of ") + a[1]
    return L("di ", "of ") + quando(ts)


def _giorno_fisso(calendario: list[dict] | None) -> int | None:
    ""

    giorni = {v.get("Weekday") for v in calendario or [] if isinstance(v, dict)}
    if len(giorni) != 1 or None in giorni:
        return None
    w = giorni.pop()
    return 6 if w in (0, 7) else w - 1


def _della(calendario: list[dict] | None) -> str:
    ""
    g = _giorno_fisso(calendario)
    if g is None:
        return ""
    return L(
        f" {'della' if g == 6 else 'del'} {_GIORNI_SETTIMANA[g]}", f" on {_GIORNI_SETTIMANA[g]}"
    )


def _ultimo_previsto(riga: dict) -> datetime | None:


    dovuto = riga.get("previous_due")
    if isinstance(dovuto, str) and dovuto:
        try:
            return datetime.fromisoformat(dovuto).astimezone().replace(tzinfo=None)
        except ValueError:
            pass
    try:
        _jb_status()
        from jb_catalog import prev_fire

        t = prev_fire(riga.get("calendar") or [])
    except Exception:  # noqa: BLE001
        return None
    return t.astimezone().replace(tzinfo=None) if t and t.tzinfo else t




TIPO_VOCE_BACKUP = {
    "danno": "fallito",
    "serve_te": "scelta",
    "nota_nostra": "nota",
    "in_corso": "nota",
}
SALUTE_VOCE_BACKUP = {
    "danno": "errore",
    "serve_te": "attenzione",
    "nota_nostra": "info",
    "in_corso": "info",
}


def _voce_backup(riga: dict, giudizio: dict) -> dict | None:
    ""


    stato = giudizio.get("stato")
    if stato == "a_posto" or (stato == "in_corso" and not giudizio.get("parte_fallita")):
        return None
    tipo = TIPO_VOCE_BACKUP.get(stato, "scelta")
    salute = SALUTE_VOCE_BACKUP.get(stato, "attenzione")
    nome = NOMI_LAVORI.get(SERVIZIO_COPIE, riga.get("title") or SERVIZIO_COPIE)
    titolo, frase = giudizio.get("titolo") or nome, giudizio.get("frase") or ""
    return {
        "id": SERVIZIO_COPIE,
        "nome": nome,
        "tipo": tipo,
        "salute": salute,
        "titolo": titolo,
        "dettaglio": frase,
        "frase": frase,
        "ultimo": (giudizio.get("giro") or {}).get("fine") or riga.get("last_run"),
        "di_fila": 0,
        "dal": None,
        "serie": giudizio.get("serie"),
        "stato_backup": stato,

        "notifica": bool(giudizio.get("notifica")),
        "chiave_avviso": f"{SERVIZIO_COPIE}@{giudizio.get('chiave_fatto') or ''}@{stato}",
        "avviso": {"titolo": titolo, "testo": frase},
        "oggetto": {"tipo": "copie", "id": "backup"},
        "azione": {"tipo": "copie", "arg": "", "etichetta": L("Vedi", "See")},
    }


def _voce_lavoro(riga: dict, copie: dict | None) -> dict:
    ""




    chiave = riga.get("key") or ""
    if chiave == SERVIZIO_COPIE and copie is not None and copie.get("giudizio"):
        voce = _voce_backup(riga, copie["giudizio"])
        if voce is not None:
            return voce
    nome = NOMI_LAVORI.get(chiave, riga.get("title") or chiave)
    backup = chiave == SERVIZIO_COPIE
    causa = _causa_lavoro(riga.get("detail") or "")
    fallito = riga.get("outcome") == "failed"
    tipo = "fallito" if fallito else ("non_partito" if _non_partito(riga) else "altro")
    if tipo == "fallito":
        if (riga.get("di_fila") or 0) > 1 and riga.get("dal"):
            titolo = L(
                f"{nome}{_della(riga.get('calendar'))} non riesce {_dal(riga['dal'])}",
                f"{nome}{_della(riga.get('calendar'))} fails {_dal(riga['dal'])}",
            )
        else:
            titolo = L(
                f"{nome}{_della(riga.get('calendar'))} non è riuscito {quando(riga.get('last_run'))}",
                f"{nome}{_della(riga.get('calendar'))} failed {quando(riga.get('last_run'))}",
            )
        salute = "errore"
    elif tipo == "non_partito":
        previsto = _ultimo_previsto(riga)
        g = _giorno_fisso(riga.get("calendar"))
        if previsto and g is not None and (datetime.now() - previsto).days < 7:
            titolo = L(
                f"{nome} di {_GIORNI_SETTIMANA[g]} non è partito",
                f"{nome} on {_GIORNI_SETTIMANA[g]} didn't start",
            )
        elif previsto:
            titolo = L(
                f"{nome} non è partito {quando(previsto.strftime('%Y-%m-%dT%H:%M:%S'))}",
                f"{nome} didn't start {quando(previsto.strftime('%Y-%m-%dT%H:%M:%S'))}",
            )
        else:
            titolo = L(f"{nome} non è partito", f"{nome} didn't start")
        causa = None
        salute = "errore" if backup else "attenzione"
    else:
        perche = riga.get("why") or ""
        if not riga.get("loaded"):
            titolo = L(
                f"{nome} non è caricato, non partirà da solo",
                f"{nome} isn't loaded, it won't start on its own",
            )
        elif perche.startswith("loaded, but its plist is gone"):
            titolo = L(
                f"{nome} non ha più il suo file ma parte lo stesso fino al riavvio",
                f"{nome} no longer has its file but still starts until reboot",
            )
        elif perche.startswith("its log moved"):
            titolo = L(
                f"{nome} ha girato senza dire com'è andato",
                f"{nome} ran without saying how it went",
            )
        else:

            titolo = L(f"{nome} è da guardare nella sezione Lavori", f"{nome} needs a look in Jobs")
        causa = None
        salute = "attenzione"
    dettaglio = []
    if causa:
        dettaglio.append(causa[:1].upper() + causa[1:] + ".")

    avviso_titolo = f"{nome} " + {
        "fallito": L("non è riuscito", "failed"),
        "non_partito": L("non è partito", "didn't start"),
    }.get(tipo, L("è da guardare", "needs a look"))
    avviso_testo = list(dettaglio)
    if backup and copie is not None and copie.get("ultima"):
        avviso_testo.append(_frase_ultima_copia(copie, lungo=False))
    if backup and copie is not None:


        dettaglio.append(_frase_ultima_copia(copie, lungo=tipo == "fallito"))
    frase = titolo + (f", {causa}." if causa else ".")
    resto = [d for d in dettaglio if not causa or not d.lower().startswith(causa[:12].lower())]
    frase = " ".join([frase, *resto]).strip()
    return {
        "id": chiave,
        "nome": nome,
        "tipo": tipo,
        "salute": salute,
        "titolo": titolo,
        "dettaglio": " ".join(dettaglio),
        "frase": frase,
        "ultimo": riga.get("last_run"),
        "di_fila": riga.get("di_fila") or 0,
        "dal": riga.get("dal"),

        "chiave_avviso": f"{chiave}@{riga.get('last_run') or ''}@{tipo}",
        "avviso": {"titolo": avviso_titolo, "testo": " ".join(avviso_testo) or titolo + "."},
        "oggetto": {"tipo": "copie", "id": "backup"}
        if backup
        else {"tipo": "lavori", "id": chiave},
        "azione": {
            "tipo": "copie" if backup else "lavori",


            "arg": "" if backup else chiave,
            "etichetta": L("Vedi", "See"),
        },
    }


def lavori_automatici(righe: list[dict] | None, copie: dict | None = None) -> dict:
    ""

    if righe is None:
        return {
            "letto": False,
            "salute": "neutra",
            "frase": "",
            "da_guardare": [],
            "non_collegati": [],
        }
    da_guardare, non_collegati = [], []
    giudizio = (copie or {}).get("giudizio")
    for r in righe:
        if r.get("key") == SERVIZIO_COPIE and giudizio:


            voce = _voce_backup(r, giudizio)
            if voce is not None:
                da_guardare.append(voce)
            continue
        generico = (r.get("why") or "").startswith("not wired up yet")
        if generico and r.get("outcome") != "failed":
            non_collegati.append(r.get("key") or "")
            continue
        if r.get("attention"):
            da_guardare.append(_voce_lavoro(r, copie))

    da_guardare.sort(key=lambda v: (v["salute"] != "errore", v["id"] != SERVIZIO_COPIE, v["id"]))
    errori = [v for v in da_guardare if v["salute"] == "errore"]
    if len(errori) == 1:
        frase = errori[0]["frase"]
    elif errori:
        quanti = {2: L("Due", "Two"), 3: L("Tre", "Three"), 4: L("Quattro", "Four")}.get(
            len(errori), str(len(errori))
        )
        frase = L(
            f"{quanti} automatismi non sono riusciti, {_in_fila([_minuscola(v['nome']) for v in errori])}.",
            f"{quanti} automations failed, {_in_fila([_minuscola(v['nome']) for v in errori])}.",
        )
    else:
        frase = ""

    salute = (
        "errore"
        if errori
        else ("attenzione" if any(v["salute"] != "info" for v in da_guardare) else "ok")
    )
    return {
        "letto": True,
        "salute": salute,
        "frase": frase,
        "da_guardare": da_guardare,
        "non_collegati": non_collegati,
    }


def conti_trust(stato: dict, guaste_tutte: int | None = None) -> dict:
    ""











    dati = stato.get("dati_da_sistemare")
    if isinstance(dati, dict):
        dati = dati.get("valore")
    if isinstance(dati, list):
        righe, altri = dati, stato.get("altri_dati_da_sistemare") or 0
    else:
        righe, altri = stato.get("da_sistemare") or [], stato.get("altri_da_sistemare") or 0
    t = P.CONTI_E_QUANDO
    lista = len(righe) + int(altri or 0)
    guaste = sum(1 for r in righe if isinstance(r, dict) and r.get("livello") == "errore")
    if isinstance(guaste_tutte, int) and guaste <= guaste_tutte <= lista:
        guaste = guaste_tutte
    altre = lista - guaste

    def conto(chiave: str, n: int) -> str:
        return t[f"{chiave}_1"] if n == 1 else t[f"{chiave}_n"].format(n=n)

    frase = ""
    if guaste and altre:
        frase = f"{conto('guaste', guaste)}, {conto('da_guardare', altre)}"
    aiuto = ""
    if guaste:

        if guaste == lista:
            chiave = {1: "scheda_aiuto_unica", 2: "scheda_aiuto_tutte_2"}.get(
                lista, "scheda_aiuto_tutte"
            )
        else:
            chiave = "scheda_aiuto_una" if guaste == 1 else "scheda_aiuto"
        aiuto = t[chiave].format(g=guaste, m=lista)
        aiuto = aiuto[:1].upper() + aiuto[1:]
    return {
        "scheda": guaste,
        "lista": lista,
        "guaste": guaste,
        "da_guardare": altre,
        "lista_frase": frase,
        "scheda_aiuto": aiuto,
    }


def da_sistemare(
    fonti_out: list[dict],
    stadi_out: list[dict],
    verdetto_out: dict,
    runs: list[dict],
    occupato: bool,
    copie: dict | None = None,
    spazio: dict | None = None,
    soglia_ore: float = 24,
    verifiche: dict | None = None,
    lavori: dict | None = None,
    *,
    conta: dict | None = None,
    nome_run: Callable[[dict], str] | None = None,
) -> tuple[list[dict], int]:
    ""

    righe: list[dict] = []

    def riga(livello, titolo, frase, oggetto, azione=None) -> None:
        if occupato and azione and azione["tipo"] in ("l0", "modo", "full", "pulisci_lock"):
            azione = None
        righe.append(
            {
                "livello": livello,
                "titolo": titolo,
                "frase": frase,
                "oggetto": oggetto,
                "azione": azione,
            }
        )

    ultimo = runs[-1] if runs else None
    if ultimo and not ultimo.get("vivo") and ultimo.get("esito") in ("fallito", "interrotto"):
        riga(
            "errore",


            L(
                f"{(nome_run or _nome_run)(ultimo)} non ha finito",
                f"{(nome_run or _nome_run)(ultimo)} didn't finish",
            ),
            (ultimo.get("frase") or "").capitalize() + ".",
            {"tipo": "run", "id": ultimo["run_id"]},
            {"tipo": "apri_run", "arg": ultimo["run_id"], "etichetta": L("Vedi", "See")},
        )


    for v in (lavori or {}).get("da_guardare", []):
        if v["salute"] == "errore":
            riga("errore", v["titolo"], v["dettaglio"], v["oggetto"], v["azione"])
    for f in fonti_out:
        if f["gruppo"] in ("da_sole", "inventari") and f["salute"] == "errore":
            riga(
                "errore",
                L(f"{f['nome']} non scarica", f"{f['nome']} isn't downloading"),
                f["motivo"],
                {"tipo": "fonte", "id": f["id"]},
                _azione_da_diagnosi(f.get("diagnosi"), f["id"]),
            )

    for f in fonti_out:
        if f["gruppo"] == "a_mano" and f["salute"] == "errore":
            riga(
                "errore",
                f"{f['nome']}, {f['parola'].lower()}",
                f["motivo"],
                {"tipo": "fonte", "id": f["id"]},
                {
                    "tipo": "come_si_fa",
                    "arg": f["id"],
                    "etichetta": L("Come si fa", "How to do it"),
                },
            )
    for s in stadi_out:
        if s["salute"] == "errore":
            riga(
                "errore",
                L(f"{s['nome']} non è riuscito", f"{s['nome']} failed"),
                L(
                    f"Ultimo tentativo {quando(s['ultimo']['quando'])}.",
                    f"Last attempt {quando(s['ultimo']['quando'])}.",
                ),
                {"tipo": "stadio", "id": s["id"]},
                s["da_solo"]["azione"],
            )


    giorni_ke = _giorni_da(verdetto_out.get("nel_cervello"))
    soglia_ke = getattr(sbk_config, "KB_SILENZIO_GIORNI", 7)
    if (
        giorni_ke is not None
        and giorni_ke > soglia_ke
        and "conoscenza" not in (verdetto_out.get("titolo") or "").lower()
    ):
        riga(
            "errore",
            L(
                f"La conoscenza è ferma da {giorni_ke:.0f} giorni",
                f"Knowledge has been idle for {giorni_ke:.0f} days",
            ),
            L(
                "Serve un full run, dopo aver sistemato le fonti che non scaricano.",
                "A full run is needed, after fixing the sources that don't download.",
            ),
            {"tipo": "stadio", "id": "l2_knowledge_extract"},
            None,
        )
    for f in fonti_out:
        if f["gruppo"] in ("da_sole", "inventari") and f["salute"] == "attenzione":
            riga(
                "attenzione",
                f"{f['nome']}, {f['parola'].lower()}",
                f["motivo"],
                {"tipo": "fonte", "id": f["id"]},
                _azione_scarica(f["id"]),
            )

    if spazio and spazio.get("salute") in ("errore", "attenzione"):
        riga(
            spazio["salute"],
            L("Il disco si sta riempiendo", "The disk is filling up"),
            spazio["frase"],
            {"tipo": "strumenti", "id": "disco"},
            {"tipo": "strumenti", "arg": "disco", "etichetta": L("Vedi", "See")},
        )

    gia_detto = any(r["oggetto"] == {"tipo": "copie", "id": "backup"} for r in righe)
    if copie and copie.get("salute") in ("errore", "attenzione") and not gia_detto:
        riga(
            copie["salute"],
            L("Copie di sicurezza", "Backups"),
            copie["frase"],
            {"tipo": "copie", "id": "backup"},
            {"tipo": "copie", "arg": "", "etichetta": L("Vedi le copie", "See the copies")},
        )


    nuove = [f for f in fonti_out if f.get("da_leggere")]
    ore = _ore_da(min(f["da_leggere"] for f in nuove)) if nuove else None
    if ore is not None and ore >= soglia_ore:

        ril = _rilettura()
        riga(
            "attenzione",
            L(
                f"Dati nuovi da rileggere {_attesa_in_parole(ore)}",
                f"New data to re-read {_attesa_in_parole(ore)}",
            ),
            L(
                f"{_in_fila([f['nome'] for f in nuove])}. Li porta dentro {ril['nome']}{ril['coda']}.",
                f"{_in_fila([f['nome'] for f in nuove])}. {ril['nome']} brings it in{ril['coda']}.",
            ),
            {"tipo": "fase", "id": "lettura"},
            ril["azione"],
        )
    da_portare = [
        f
        for f in fonti_out
        if f["gruppo"] == "a_mano" and f["parola"].startswith(L("Da portare", "To bring in"))
    ]
    if len(da_portare) == 1:
        f = da_portare[0]
        riga(
            "neutra",
            L(
                f"{f['nome']}, indietro di {f['giorni']:.0f} giorni",
                f"{f['nome']}, {f['giorni']:.0f} days behind",
            ),
            P.TOCCA_A_TE.get(f["id"], L("Tocca a te.", "Your turn.")),
            {"tipo": "fonte", "id": f["id"]},
            {"tipo": "come_si_fa", "arg": f["id"], "etichetta": L("Come si fa", "How to do it")},
        )
    elif da_portare:

        quanti = {2: L("Due", "Two"), 3: L("Tre", "Three"), 4: L("Quattro", "Four")}.get(
            len(da_portare), str(len(da_portare))
        )
        elenco = ", ".join(
            L(f"{f['nome']} da {f['giorni']:.0f}", f"{f['nome']} {f['giorni']:.0f}")
            + (L(" giorni", " days behind") if i == 0 else "")
            for i, f in enumerate(da_portare)
        )
        riga(
            "neutra",
            L(f"{quanti} fonti da portare a mano", f"{quanti} sources to bring in by hand"),
            L(f"{elenco}. Tocca a te.", f"{elenco}. Your turn."),
            {"tipo": "gruppo", "id": "a_mano"},
            {"tipo": "come_si_fa", "arg": "a_mano", "etichetta": L("Come si fa", "How to do it")},
        )


    if verifiche and verifiche.get("con_peso"):
        n = verifiche["con_peso"]
        riga(
            "neutra",
            L(
                f"{_cifra(n)} {'contatto' if n == 1 else 'contatti'} da verificare",
                f"{_cifra(n)} {'contact' if n == 1 else 'contacts'} to verify",
            ),
            L(
                "L'unione non li aggancia per nome finché non dici chi sono. In cima quelli con più messaggi.",
                "The merge doesn't link them by name until you say who they are. The ones with the most messages are at the top.",
            ),
            {"tipo": "stadio", "id": "l2_merge"},
            {"tipo": "verifiche", "arg": "", "etichetta": L("Verifica", "Verify")},
        )


    vecchi = _riga_testi_vecchi()
    if vecchi:
        riga(
            "neutra",
            vecchi[0],
            vecchi[1],
            {"tipo": "fase", "id": "estrazione"},
            {"tipo": "stima", "arg": "", "etichetta": L("Vedi il lavoro", "See the work")},
        )

    if verdetto_out.get("oggetto"):
        righe = [r for r in righe if r["oggetto"] != verdetto_out["oggetto"]]
    if conta is not None:
        conta["guaste"] = sum(1 for r in righe if r.get("livello") == "errore")
    return righe[:5], max(0, len(righe) - 5)





def azioni(occupato_da: str | None, giro: dict | None) -> dict:
    ""
    piano = list(L0R.PIANO)
    automatiche = sorted({p.sorgente for p in piano})
    menu = [
        {
            "id": "full",
            "tipo": "full",
            "arg": "",
            **P.RUN["full"],
            "step": _step_n(1 + len(XPR.perimetro("ingest"))),
            "spesa": False,
        },
        {
            "id": "full_completa",
            "tipo": "full_completa",
            "arg": "",
            **P.RUN["full_completa"],
            "step": _step_n(1 + len(XPR.perimetro("tutto"))),
            "spesa": True,
        },
        {
            "id": "l0",
            "tipo": "l0",
            "arg": "",
            **P.RUN["l0"],
            "step": L(f"{len(automatiche)} fonti", f"{len(automatiche)} sources"),
            "spesa": False,
        },
    ]
    for m in ("ingest", "propaga", "ricostruisci", "tutto"):
        menu.append(
            {
                "id": m,
                "tipo": "modo",
                "arg": m,
                **P.RUN[m],
                "step": _step_n(len(XPR.perimetro(m))),
                "spesa": m == "tutto",
            }
        )
    fuori_pagati = [P.nome_stadio(p.id, p.nome) for p in XPR.CATENA if p.coi_modelli]
    ultima = (giro or {}).get("ultima_volta") or ""
    if not ultima and giro and giro.get("inizio"):
        if giro.get("fine"):
            d = (_dt(giro["fine"]) - _dt(giro["inizio"])).total_seconds()
            ultima = L(
                f"L'ultimo full run è partito {quando(giro['inizio'])} ed è durato {durata(d)}.",
                f"The last full run started {quando(giro['inizio'])} and took {durata(d)}.",
            )
        else:
            ultima = L(
                f"L'ultimo full run è partito {quando(giro['inizio'])} e non ha la riga di fine.",
                f"The last full run started {quando(giro['inizio'])} and has no end line.",
            )
    return {
        "possibile": occupato_da is None,
        "perche": occupato_da or "",
        "menu": menu,
        "conferma_full": {
            "passi": [
                {

                    "titolo": L(
                        f"Scarica {len(automatiche)} fonti, alcune insieme",
                        f"Downloads {len(automatiche)} sources, some together",
                    ),
                    "frase": L(
                        "Slack, ClickUp e Google Drive in corsie loro, le altre in fila, se la memoria lo permette. "
                        "Ogni scarico ha 3 tentativi.",
                        "Slack, ClickUp and Google Drive in their own lanes, the others in line, if memory allows. "
                        "Each download has 3 attempts.",
                    ),
                },
                {
                    "titolo": L(
                        "Fa una copia di sicurezza del cervello", "Makes a backup of the brain"
                    ),
                    "frase": L(
                        "Prima di toccarlo, e controlla che la copia si apra.",
                        "Before touching it, and checks the copy opens.",
                    ),
                },
                {
                    "titolo": L("Rilegge e aggiorna", "Re-reads and updates"),
                    "frase": L(
                        f"{len(XPR.perimetro('ingest'))} step senza i modelli, dalla lettura agli indici.",
                        f"{len(XPR.perimetro('ingest'))} steps without the models, from the read to the indexes.",
                    ),
                },
            ],
            "fuori": [
                f"The {len(fuori_pagati)} paid steps, {', '.join(fuori_pagati)}. You choose them one by one in the Full run complete.",
                L(
                    f"Le {len(L0R.MANUALI)} fonti a mano, {', '.join(P.nome_fonte(s) for s in L0R.MANUALI)}.",
                    f"The {len(L0R.MANUALI)} manual sources, {', '.join(P.nome_fonte(s) for s in L0R.MANUALI)}.",
                ),
            ],
            "ultima_volta": ultima,
        },
    }





def _testa_del_repo() -> str:
    ""

    try:
        testa = (ROOT / ".git" / "HEAD").read_text(encoding="utf-8").strip()
        if testa.startswith("ref: "):
            return (ROOT / ".git" / testa.removeprefix("ref: ")).read_text(encoding="utf-8").strip()
        return testa
    except OSError:
        return ""


def _impronta(cache: dict, fresco: bool) -> dict:
    ""



    imp = cache.get("impronta") or {}
    testa = _testa_del_repo()
    if (
        fresco
        or time.time() - imp.get("quando", 0) > ETA_SCADENZA_S
        or (testa and testa != imp.get("testa"))
        or "contenuto" not in imp
    ):

        def git(*args: str) -> str:
            try:
                return subprocess.run(
                    ["git", "--no-optional-locks", *args],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    timeout=5,
                ).stdout.strip()
            except (subprocess.SubprocessError, OSError):
                return ""

        imp = {
            "motore": git("rev-parse", "--short", "HEAD"),
            "app": git("log", "-1", "--format=%h", "--", "tools/secondbrain/app"),


            "contenuto": SBI.contenuto_app(ROOT / "tools" / "secondbrain" / "app"),
            "quando": time.time(),
            "testa": testa,
        }
        try:
            imp["versione"] = SBV.corrente()
        except Exception:
            imp["versione"] = ""
        cache["impronta"] = imp
    return {
        "motore": imp.get("motore", ""),
        "app": imp.get("app", ""),
        "contenuto": imp.get("contenuto", ""),
        "versione": imp.get("versione", ""),
    }




from collections.abc import Callable  # noqa: E402

import sb_esito_run as ESITO  # noqa: E402


def _mtime(p: Path) -> float | None:
    try:
        return p.stat().st_mtime
    except OSError:
        return None


def _critici() -> Callable[[str], bool] | None:
    ""

    if not any(hasattr(p, "critico") for p in XPR.CATENA):
        return None
    return lambda sid: bool(getattr(XPR.CATENA_PER_ID.get(sid), "critico", False))


def _step_n(n: int) -> str:
    ""

    return L(f"{n} step", f"{n} step" if n == 1 else f"{n} steps")


def _step_del_run() -> dict:
    ""

    return ESITO.step_del_run(
        [p.id for p in XPR.CATENA],
        # an on-request stage that is off stays out of the run like a stage out of the run
        [
            p.id
            for p in XPR.CATENA
            if getattr(p, "fuori_dal_regime", "")
            or (p.tipo == "a_richiesta" and p.id not in XPR.STADI_A_RICHIESTA_ACCESI)
        ],
    )


def _esito_run_fatti(giro: dict | None, runs_tutti: list[dict], cache: dict) -> dict | None:
    ""

    if not giro or not giro.get("inizio"):
        return None
    cartella = Path(giro["cartella"])
    finale = giro.get("finale", "ingest")
    impronta = [
        str(cartella),
        _mtime(cartella / "esiti.tsv"),
        _mtime(cartella / "log" / f"{finale}.log"),
        _mtime(RUNS),
        _mtime(DIARIO_TERMINALE),
        bool(giro.get("vivo")),
        giro.get("esito"),
        giro.get("rilettura"),
    ]
    vecchio = cache.get("esito_run_fatti") or {}
    if vecchio.get("impronta") == impronta and vecchio.get("calcolo") == ESITO.CALCOLO:
        return vecchio.get("fatti")
    letto = _leggi_giro(cartella, None, giro.get("poi_ingest", True), finale)
    log_finale = cartella / "log" / f"{finale}.log"
    stadi_rilettura = (
        _leggi_orchestratore(_coda(log_finale, 1 << 21), finale, None)
        if log_finale.exists()
        else None
    )
    rilettura = None
    try:

        rilettura = json.loads(
            (cartella / "log" / f"{finale}.esito.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        rilettura = None
    fatti = ESITO.fatti(
        giro,
        letto,
        runs_tutti,
        {p.nome: p.sorgente for p in L0R.PIANO},
        stadi_rilettura,
        lambda passo: ERR.esame_del_passo(cartella, passo)["diagnosi"],
        _critici(),
        _fase_dello_stadio(),
        rilettura if isinstance(rilettura, dict) else None,
        step_run=_step_del_run(),
        chiusi_prima=_chiusi_prima(cartella, letto, stadi_rilettura),
    )
    cache["esito_run_fatti"] = {"impronta": impronta, "calcolo": ESITO.CALCOLO, "fatti": fatti}
    return fatti



_TETTO_CATENA = 50


def _testa_del_diario(cartella: Path) -> list[str] | None:
    ""
    try:
        righe = (cartella / "esiti.tsv").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for r in reversed(righe):
        campi = r.split("\t")
        if len(campi) > 1 and campi[1].startswith(_INIZIO):
            return campi
    return None


def _ripreso_da(cartella: Path) -> Path | None:
    ""


    campi = _testa_del_diario(cartella)
    if not campi or len(campi) < 5 or not campi[4].startswith("riprende "):
        return None
    nome = campi[4].removeprefix("riprende ").strip()
    if not nome:
        return None
    p = Path(nome)
    return p if p.is_absolute() else cartella.parent / nome


def _catena_delle_riprese(cartella: Path) -> list[Path]:
    ""


    catena = [cartella]
    visti = {cartella.resolve()}
    c = cartella
    while len(catena) < _TETTO_CATENA:
        prima = _ripreso_da(c)
        if prima is None or not (prima / "esiti.tsv").exists() or prima.resolve() in visti:
            break
        catena.insert(0, prima)
        visti.add(prima.resolve())
        c = prima
    return catena


def _rilettura_ripresa(cartella: Path) -> bool:
    ""

    try:
        righe = (cartella / "esiti.tsv").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    return any(
        (c := r.split("\t"))[1:2] == ["ripresa"] and len(c) > 2 and c[2].startswith("rilettura da")
        for r in righe
    )


def _chiusi_prima(cartella: Path, letto: dict, stadi_rilettura: dict | None) -> dict | None:
    ""




    catena = _catena_delle_riprese(cartella)
    if len(catena) < 2:
        return None
    testa = _testa_del_diario(catena[0])
    ts = SR.ora_del_diario(catena[0].name, testa[0]) if testa else None
    passi_cercati = {p["id"] for p in letto.get("passi") or [] if p.get("ripreso")}
    stadi_cercati = {
        s["id"]
        for s in (stadi_rilettura or {}).get("passi") or []
        if s.get("stato") == "saltato" and "ripreso" in str(s.get("nota") or "")
    }
    passi_ore: dict[str, str] = {}
    stadi_ore: dict[str, list[str | None]] = {}
    for prima in reversed(catena[:-1]):
        if not (passi_cercati - set(passi_ore)) and not (stadi_cercati - set(stadi_ore)):
            break
        letto_p = _leggi_giro(prima, None, True, "tutto")
        for p in letto_p.get("passi") or []:
            if (
                p["id"] in passi_cercati
                and p["id"] not in passi_ore
                and p.get("stato") == "fatto"
                and not p.get("ripreso")
                and p.get("ora")
            ):
                passi_ore[p["id"]] = p["ora"]
        log = prima / "log" / "tutto.log"
        if (stadi_cercati - set(stadi_ore)) and log.exists() and not _rilettura_ripresa(prima):
            sr = _leggi_orchestratore(_coda(log, 1 << 21), "tutto", None)
            copia = next((p for p in letto_p.get("passi") or [] if p["id"] == "backup-kb"), {})
            ore = ESITO._ore_degli_stadi(sr.get("passi") or [], _dt(copia.get("ora")))
            for s in sr.get("passi") or []:
                a, b = ore.get(s["id"], (None, None))
                if (
                    s["id"] in stadi_cercati
                    and s["id"] not in stadi_ore
                    and s["stato"] == "fatto"
                    and b
                ):
                    stadi_ore[s["id"]] = [ESITO._iso(a), ESITO._iso(b)]
    return {
        "inizio": ts.strftime("%Y-%m-%dT%H:%M:%S") if ts else None,
        "riprese": len(catena) - 1,
        "cartella_origine": str(catena[0]),
        "passi": passi_ore,
        "stadi": stadi_ore,
    }


def _riparte_da_solo(fatti: dict, adesso: datetime | None = None) -> bool:
    ""



    try:
        if not IMP.leggi()["run"]["riparti_con_abbonamento"]:
            return False
    except (KeyError, TypeError):
        return False
    fine = _dt(fatti.get("fine"))
    adesso = adesso or datetime.now()
    if fine is None or (adesso - fine).total_seconds() > RIPRESA.RIPARTENZA_ENTRO_S:
        return False
    lanci = _lanci_dello_sguardo(fatti)



    if lanci and lanci[-1].get("cartella"):
        g = RIPRESA.leggi_giro(Path(lanci[-1]["cartella"]), [], "tutto")
        if g.fermato:
            return False
    return len(lanci) < RIPRESA.RIPARTENZA_TETTO


def _appena_lanciato(lancio: dict, adesso: float | None = None) -> bool:
    ""
    adesso = time.time() if adesso is None else adesso
    lanciato = RIPRESA._epoca(lancio.get("quando"))
    return (
        lanciato is not None
        and -RIPRESA._OROLOGIO_S <= adesso - lanciato < RIPRESA.RIPARTENZA_PARTENZA_S
    )


def _lanci_dello_sguardo(fatti: dict) -> list[dict]:
    ""


    mem = RIPRESA._leggi_memoria(FILE_RIPARTENZA)
    lanci = mem.get("lanci") if mem.get("origine") == str(fatti.get("cartella") or "") else []
    return [x for x in lanci or [] if isinstance(x, dict)]


def _lancio_gira(lancio: dict, runs: list[dict] | tuple = (), adesso: float | None = None) -> bool:
    ""



    vivo = any(
        r.get("vivo")
        and (
            (lancio.get("run_id") and r.get("run_id") == lancio["run_id"])
            or ESITO._stessa_cartella(r.get("cartella"), str(lancio.get("cartella") or ""))
        )
        for r in runs or ()
    )
    return vivo or _appena_lanciato(lancio, adesso)


def _rilancia_lo_sguardo(fatti: dict, runs: list[dict] | tuple = ()) -> list[str]:
    ""




    if not _riparte_da_solo(fatti):
        return []
    lanci = [x for x in _lanci_dello_sguardo(fatti) if x.get("cartella")]
    da = Path(str(fatti.get("cartella") or ""))
    if lanci:
        g = RIPRESA.leggi_giro(Path(lanci[-1]["cartella"]), [], "tutto")
        if g.fine:

            da = Path(lanci[-1]["cartella"])
        elif _lancio_gira(lanci[-1], runs):


            return []
        else:


            da = RIPRESA._ultimo_finito(lanci[:-1], da)
    try:
        return list(RIPRESA.stadi_in_attesa(da))


    except Exception:  # noqa: BLE001
        return []


def _nome_dello_stadio(sid: str) -> str:
    if sid in P.PASSI_GIRO:
        return P.PASSI_GIRO[sid]
    p = XPR.CATENA_PER_ID.get(sid)
    return P.nome_stadio(sid, p.nome if p else sid)


def _voce_esito(causa_id: str | None, passo: str) -> dict | None:
    ""
    voce = ERR.PER_ID.get(causa_id or "")
    if voce is None:
        return None
    d = ERR._uscita(voce, passo, None, None)
    return {
        "causa": d["causa"],
        "rimedio": d["rimedio"],
        "azione": _azione_da_diagnosi(d, d.get("sorgente") or passo),
    }


def _esito_run(
    fatti: dict | None, runs_tutti: list[dict], ripresa: dict | None, occupato_da: str | None
) -> dict | None:
    ""
    if not fatti:
        return None


    try:
        rip = _ripartenza_del_run(fatti, runs_tutti)

    except Exception:  # noqa: BLE001
        rip = None
    ripartito = None
    if rip and rip["stato"] == "chiusa":


        ripartito = {"quando": rip["quando"], "ora": rip["ora"], "stadi": rip["chiusi"]}

        fatti = ESITO.senza_stadi_ripartiti(fatti, ripartito["stadi"], quando=rip["quando"])
    elif rip and rip["stato"] == "chiusa_a_meta":



        fatti = ESITO.senza_stadi_ripartiti(
            fatti, rip["chiusi"], quando=rip.get("quando_chiusi") or rip["quando"]
        )
    elif rip and rip["stato"] in ("caduta", "in_corso", "fermata"):



        if rip["chiusi"]:
            fatti = ESITO.senza_stadi_ripartiti(
                fatti, rip["chiusi"], quando=rip.get("quando_chiusi") or rip["quando"]
            )
        if rip["stato"] == "in_corso":

            fatti = ESITO.con_stadi_ripartiti_in_corso(fatti, rip["stadi"], rip["quando"])


    if rip and rip.get("cadute"):


        rilancia = set(_rilancia_lo_sguardo(fatti, runs_tutti))
        fatti = ESITO.con_stadi_caduti(
            fatti,
            rip["cadute"],
            riparte=bool(rilancia) and all(x in rilancia for x in rip["caduti"]),
        )
    run = next((r for r in runs_tutti if r.get("run_id") == fatti.get("run_id")), None)
    tentativo = run
    if fatti.get("cartella_origine"):


        origine = next(
            (
                r
                for r in runs_tutti
                if ESITO._stessa_cartella(r.get("cartella"), fatti["cartella_origine"])
            ),
            None,
        )
        run = origine or run
    parole = ESITO.parole(
        fatti,
        ripresa,
        occupato_da,
        P.nome_fonte,
        _nome_dello_stadio,
        quando=quando,
        durata=durata,
        voce=_voce_esito,
        nome_run=_nome_run(run) if run else None,

        run_unico={"run": P.RUN["run"]["nome"], "rileggi": P.RUN["rileggi"]["nome"]}
        if _app_conosce_run_unico() and "run" in P.RUN and "rileggi" in P.RUN
        else None,



        riparte_da_solo=_rilanciati_tutti(fatti, runs_tutti),



        nome_tentativo=_nome_run(tentativo) if tentativo else None,
    )
    if ripartito and parole:
        parole = _con_la_ripartenza(parole, ripartito)
    return ESITO.esito_run(fatti, parole)


def _rilanciati_tutti(fatti: dict, runs: list[dict] | tuple = ()) -> bool:
    ""
    motivi = fatti.get("continua_motivi") or {}
    aspettano = [
        x
        for x in fatti.get("continua_nel_run") or []
        if motivi.get(x) == RIPRESA.MOTIVO_SENZA_ABBONAMENTO
    ]
    if not aspettano:
        return False
    rilancia = set(_rilancia_lo_sguardo(fatti, runs))
    return all(x in rilancia for x in aspettano)


def _ripartenza_chiusa(fatti: dict) -> dict | None:
    ""




    rip = _ripartenza_del_run(fatti)
    if not rip or rip["stato"] != "chiusa":
        return None
    return {k: rip[k] for k in ("quando", "ora", "stadi")}


def _esito_del_lancio(cartella: Path):
    ""
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import esito_rilettura as ER

    return ER.leggi(ER.percorso_accanto(Path(cartella) / "log" / "tutto.log"))


def _motivi_dei_caduti() -> frozenset[str]:
    ""

    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import esito_rilettura as ER

    return ER.MOTIVI_CHE_RIPARTONO - {RIPRESA.MOTIVO_SENZA_ABBONAMENTO}



_MARCA_LOGIN = "not logged in"



_RIGHE_DEL_FERMO: dict[tuple, list[str]] = {}


def _righe_del_fermo(log: Path, segno: str) -> list[str]:
    ""

    try:
        st = log.stat()
    except OSError:
        return []
    chiave = (str(log), st.st_mtime_ns, st.st_size, segno)
    if chiave not in _RIGHE_DEL_FERMO:
        righe: list[str] = []
        try:
            with log.open(encoding="utf-8", errors="replace") as f:
                righe = [r.lower() for r in f if segno in r.lower()]
        except OSError:
            pass
        if len(_RIGHE_DEL_FERMO) > 32:
            _RIGHE_DEL_FERMO.clear()
        _RIGHE_DEL_FERMO[chiave] = righe
    return _RIGHE_DEL_FERMO[chiave]


def _perche_caduta(cartella: Path, dettagli: list[str] | tuple = ()) -> str:
    ""







    try:
        import xs_abbonamento as XAB

        guasti, accesso = f"{XAB.MARCA_GUASTI} (".lower(), XAB.MARCA_ACCESSO.lower()
    except (ImportError, AttributeError):


        return "altro"


    righe = _righe_del_fermo(Path(cartella) / "log" / "tutto.log", guasti)
    if any(_MARCA_LOGIN in r for r in righe):
        return "login"


    di_accesso = getattr(XAB, "guasto_di_accesso", None)
    if any(accesso in r or (di_accesso is not None and di_accesso(r)) for r in righe):
        return "accesso"
    if righe or any("fallite di fila" in str(d) for d in dettagli):
        return "guasti"
    return "altro"


_RE_DOPO_ABBONAMENTO = re.compile(r"--dopo-abbonamento\s+(\S+)")


def _attesa_senza_guasti(cartella: Path) -> list[str]:
    ""

    try:
        return list(RIPRESA.stadi_in_attesa(cartella))
    except Exception:  # noqa: BLE001
        return []


def _con_i_lanci_a_mano(lanci: list[dict], origine: Path, runs: list[dict] | tuple) -> list[dict]:
    ""





    note = {str(origine), *(str(Path(x["cartella"])) for x in lanci)}
    aggiunti: list[dict] = []
    cambiato = True
    while cambiato:
        cambiato = False
        for r in runs or ():
            if r.get("etichetta") != "full-run-ripartenza" or not r.get("cartella"):
                continue
            c = str(Path(r["cartella"]))
            m = _RE_DOPO_ABBONAMENTO.search(str(r.get("comando") or ""))
            if c in note or not m or str(Path(m.group(1))) not in note:
                continue
            note.add(c)
            cambiato = True
            aggiunti.append(
                {
                    "quando": str(r.get("inizio") or ""),
                    "cartella": c,
                    "run_id": r.get("run_id"),
                    "stadi": _attesa_senza_guasti(Path(m.group(1))),
                    "a_mano": True,
                }
            )
    if not aggiunti:
        return lanci
    return sorted([*lanci, *aggiunti], key=lambda x: RIPRESA._epoca(x.get("quando")) or 0)


def _ripartenza_del_run(
    fatti: dict, runs_tutti: list[dict] | tuple = (), adesso: float | None = None
) -> dict | None:
    ""


















    if (
        fatti.get("tipo") != "full_run"
        or fatti.get("finale") != "tutto"
        or not fatti.get("cartella")
    ):
        return None
    mem = RIPRESA._leggi_memoria(FILE_RIPARTENZA)
    if mem.get("origine") != str(Path(fatti["cartella"])):
        return None
    lanci = [x for x in mem.get("lanci") or [] if isinstance(x, dict) and x.get("cartella")]
    lanci = _con_i_lanci_a_mano(lanci, Path(fatti["cartella"]), runs_tutti)




    while (
        lanci
        and RIPRESA.leggi_giro(Path(lanci[-1]["cartella"]), [], "tutto").senza_fine
        and not _lancio_gira(lanci[-1], runs_tutti, adesso)
    ):
        lanci = lanci[:-1]
    if not lanci:
        return None



    com_e: dict[str, tuple[str, dict, str, str]] = {}
    motivi_caduti = _motivi_dei_caduti()
    for x in lanci:
        cartella_x = Path(x["cartella"])
        quando_x = str(x.get("quando") or "")
        e = _esito_del_lancio(cartella_x)
        if e is None:


            g_x = RIPRESA.leggi_giro(cartella_x, [], "tutto")
            if g_x.senza_fine or g_x.fermato:
                continue
            esito_x = "chiuso" if g_x.finale_chiuso else "caduto"
            for sid in x.get("stadi") or []:
                com_e[sid] = (esito_x, x, _ora_dal_diario(g_x, quando_x), "")
            continue
        per_id = {r.id: r for r in e.stadi}
        for sid in x.get("stadi") or []:
            r = per_id.get(sid)
            if r is None:
                continue
            if r.stato == "chiuso" or r.motivo == "ripreso":

                esito_x = "chiuso"
            elif r.motivo == RIPRESA.MOTIVO_SENZA_ABBONAMENTO:
                esito_x = "attesa"
            elif r.stato in ("morto", "fermo") or r.motivo in motivi_caduti:
                esito_x = "caduto"
            else:

                continue
            ora_x = str(e.fine or "") or _ora_dal_diario(
                RIPRESA.leggi_giro(cartella_x, [], "tutto"), quando_x
            )
            com_e[sid] = (esito_x, x, ora_x, r.dettaglio)
    stadi_tutti = list(dict.fromkeys(s for x in lanci for s in x.get("stadi") or []))
    chiusi = [sid for sid in stadi_tutti if com_e.get(sid, ("",))[0] == "chiuso"]
    caduti = [sid for sid in stadi_tutti if com_e.get(sid, ("",))[0] == "caduto"]
    in_attesa = [sid for sid in stadi_tutti if com_e.get(sid, ("",))[0] == "attesa"]

    def ora_dei_chiusi(quali: list[str]) -> str:

        return max(
            (str(com_e[sid][1].get("quando") or "") for sid in quali),
            key=lambda q: RIPRESA._epoca(q) or 0,
            default="",
        )

    def cadute_di(quali: list[str]) -> list[dict]:

        gruppi: dict[str, dict] = {}
        for sid in quali:
            _, x, ora_x, dettaglio = com_e[sid]
            c = str(Path(x["cartella"]))
            gr = gruppi.setdefault(c, {"stadi": [], "ora": ora_x, "cartella": c, "dettagli": []})
            gr["stadi"].append(sid)
            gr["dettagli"].append(dettaglio)
        out = []
        for gr in sorted(gruppi.values(), key=lambda y: RIPRESA._epoca(y["ora"]) or 0):
            out.append(
                {
                    "stadi": gr["stadi"],
                    "ora": gr["ora"],
                    "causa": _perche_caduta(Path(gr["cartella"]), gr["dettagli"]),
                }
            )
        return out

    ultima = Path(lanci[-1]["cartella"])
    g = RIPRESA.leggi_giro(ultima, [], "tutto")
    quando = str(lanci[-1].get("quando") or "")
    base = {
        "quando": quando,
        "ora": quando[11:16],
        "stadi": stadi_tutti,
        "chiusi": chiusi,
        "quando_chiusi": ora_dei_chiusi(chiusi),
        "aspettano": [],
        "caduti": [],
        "cadute": [],
    }
    if g.senza_fine:

        stadi_ora = list(lanci[-1].get("stadi") or [])
        chiusi_ora = [x for x in chiusi if x not in stadi_ora]
        caduti_prima = [x for x in caduti if x not in stadi_ora]

        return {
            **base,
            "stato": "in_corso",
            "stadi": stadi_ora,
            "chiusi": chiusi_ora,
            "quando_chiusi": ora_dei_chiusi(chiusi_ora),
            "caduti": caduti_prima,
            "cadute": cadute_di(caduti_prima),
        }
    if g.fermato:


        return {
            **base,
            "stato": "fermata",
            "fermata_da": _chi_ha_fermato_il_lancio(lanci[-1].get("run_id")),
            "caduti": caduti,
            "cadute": cadute_di(caduti),
        }
    try:
        attesa = RIPRESA.stadi_in_attesa(ultima)

    except Exception:  # noqa: BLE001
        attesa = []
    if caduti:
        cadute = cadute_di(caduti)
        return {
            **base,
            "stato": "caduta",
            "caduti": caduti,
            "cadute": cadute,
            "aspettano": [
                x
                for x in dict.fromkeys([*in_attesa, *attesa])
                if x not in chiusi and x not in caduti
            ],

            "caduta_ora": cadute[-1]["ora"],
            "causa": next(
                (c for c in ("login", "accesso") if any(gr["causa"] == c for gr in cadute)),
                cadute[-1]["causa"],
            ),
        }
    if not g.finale_chiuso:
        if chiusi:
            return {
                **base,
                "stato": "chiusa_a_meta",
                "aspettano": [x for x in attesa if x not in chiusi],
            }
        return None


    senza_notizie = [x for x in stadi_tutti if x not in com_e]
    base["chiusi"] = chiusi + [
        x
        for x in dict.fromkeys([*(lanci[-1].get("stadi") or []), *senza_notizie])
        if x not in attesa and x not in chiusi and x not in in_attesa
    ]

    attesa = list(dict.fromkeys([*attesa, *(x for x in in_attesa if x not in base["chiusi"])]))
    if not attesa:
        return {**base, "stato": "chiusa"}
    if base["chiusi"]:
        base["quando_chiusi"] = ora_dei_chiusi([x for x in base["chiusi"] if x in com_e]) or quando
        return {**base, "stato": "chiusa_a_meta", "aspettano": list(attesa)}
    return None


def _ora_dal_diario(g, quando: str) -> str:
    ""


    try:
        giorno, ora_ = str(g.fine[0]).split()
        dd, mm = giorno.split("/")
        anno = int(quando[:4]) + (1 if int(mm) < int(quando[5:7]) else 0)
        return f"{anno}-{mm}-{dd}T{ora_}"
    except (TypeError, ValueError, IndexError, AttributeError):
        return ""


def _con_la_ripartenza(parole: dict, ripartito: dict) -> dict:
    ""

    frase = P.ESITO_RUN["ripartito"].format(ora=ripartito["ora"])
    righe = dict(parole.get("righe") or {})
    righe["manca"] = " ".join(x for x in (righe.get("manca"), frase) if x)
    capsula = dict(parole.get("capsula") or {})
    coda = P.CAPSULA["ripartito"].format(ora=ripartito["ora"])
    capsula["frase"] = (
        f"{capsula['frase']}, {coda}" if capsula.get("frase") else coda[:1].upper() + coda[1:]
    )
    return {
        **parole,
        "righe": righe,
        "capsula": capsula,
        "ripartito": {**ripartito, "frase": frase},
    }


def _esito_nello_scarico(st: list[dict], fatti: dict | None) -> None:
    ""

    if not fatti:
        return
    s = next((x for x in st if x["id"] == "l0_download"), None)
    scarico = next((f for f in fatti.get("fasi") or [] if f["id"] == "scarico"), None)
    if s is None or scarico is None or not scarico.get("fine"):
        return



    passato = scarico.get("esito") in ("fatto", "non_chiuso") and any(
        (f.get("esito") or "da_fare") != "da_fare" for f in (fatti.get("fasi") or [])[1:]
    )
    if s["stato"] == "in_corso" and not passato:
        return
    q = scarico["fine"]
    tutte = fatti["fonti"]["chiuse"] == fatti["fonti"]["totale"]
    s["ultimo"] = {
        **s["ultimo"],
        "quando": q,
        "esito": "ok" if tutte else "incompleto",
        "durata_s": scarico.get("durata_s"),
    }
    s["ultimo"].pop("nota", None)
    if tutte:
        s.update(
            stato="fatto",
            salute="ok",
            parola_breve=L("Fatto", "Done"),
            parola=L(f"Fatto {data_breve(q)}", f"Done {data_breve(q)}"),
        )
    else:
        s.update(
            stato="incompleto",
            salute="attenzione",
            parola_breve=L("Incompleto", "Incomplete"),
            parola=L(f"Incompleto {data_breve(q)}", f"Incomplete {data_breve(q)}"),
        )
    s["data"] = data_breve(q)
    s["da_quanto"] = _da_quanto(q)


def _conti_pipeline() -> dict:
    ""






    conti = None
    conteggi = getattr(XPR, "conteggi", None)
    if callable(conteggi):
        try:
            conti = conteggi()
        except Exception:  # noqa: BLE001
            conti = None
    if not isinstance(conti, dict):
        per_fase = {f["id"]: 0 for f in P.FASI}
        for fid in _fase_dello_stadio().values():
            per_fase[fid] = per_fase.get(fid, 0) + 1
        conti = {
            "stadi": len(XPR.CATENA),
            "fasi": len(P.FASI),
            "passi_scarico": len(L0R.PIANO),
            "fonti_scarico": len({p.sorgente for p in L0R.PIANO}),
            "fonti_a_mano": sorted(L0R.MANUALI),
            "per_fase": per_fase,
        }
    return {
        **conti,
        "fonti_a_mano_a_vista": sorted(
            sid
            for sid in L0R.MANUALI
            if sid in sorgenti.SORGENTI and _gruppo_fonte(sid, sorgenti.SORGENTI[sid]) == "a_mano"
        ),
    }


def _campione_data() -> str:
    ""

    adesso = datetime.now()
    prove = [
        adesso.replace(hour=23, minute=59),
        adesso - timedelta(days=1),
        adesso.replace(month=9, day=28) if adesso.month != 9 else adesso.replace(month=5, day=28),
    ]
    return max((data_breve(t.strftime("%Y-%m-%dT%H:%M:%S"), adesso) for t in prove), key=len)


def _conto_fonti(fo: list[dict]) -> dict:
    ""

    automatiche = [f for f in fo if f.get("gruppo") in ("da_sole", "inventari")]
    return {
        "aggiornate": sum(1 for f in automatiche if f.get("salute") in ("ok", "in_corso")),
        "automatiche": len(automatiche),
        "a_mano": sum(1 for f in fo if f.get("gruppo") == "a_mano"),
    }


def _tessera_pipeline(st: list[dict], totale: int) -> dict:
    ""


    chiusi = [
        s
        for s in st
        if (s.get("stato") or ("fatto" if s.get("salute") == "ok" else ""))
        in ("fatto", "aspetta", "da_rileggere")
    ]
    fermi = [s for s in st if s.get("stato") in ("aspetta", "da_rileggere")]
    da_quanto = next((s.get("da_quanto") for s in fermi if s.get("da_quanto")), "")
    return {"chiusi": len(chiusi), "totale": totale, "fermi": len(fermi), "da_quanto": da_quanto}


def _come_lavora(st: list[dict]) -> dict:
    ""


    import sb_lingua

    try:
        testi = {
            s["id"]: s
            for s in _leggi_regole("stadi").get("stadi", [])
            if isinstance(s, dict) and "id" in s
        }
    except Exception:  # noqa: BLE001
        return {}
    out: dict[str, dict] = {}
    for s in st:
        t = testi.get(s["id"])
        if not t:
            continue
        voce = {}
        for campo in ("incrementale", "se_fallisce"):
            testo = _testo(t.get(f"{campo}_en")) if sb_lingua.inglese() else _testo(t.get(campo))
            voce[campo] = testo.strip()
        out[s["id"]] = voce
    return out


def _pipeline_dal_motore(
    st: list[dict], fa: list[dict], fo: list[dict], esito: dict | None
) -> dict:
    ""


    t = P.ESITO_RUN
    nomi_fase = {f["id"]: f["nome"] for f in P.FASI}
    fase_di = _fase_dello_stadio()


    step_run = _step_del_run()
    for s in st:
        fase = nomi_fase.get(fase_di.get(s["id"]), "")
        i = step_run["posizione"].get(s["id"])
        s["posizione"] = (
            t["posizione_stadio"].format(i=i, n=step_run["n"], fase=fase)
            if i
            else t["posizione_fuori"].format(fase=fase)
        )


        s["numero_run"] = int(i) if i else None



    nomi_stadi = {s["id"]: s.get("nome") or s["id"] for s in st}
    fermi: dict[str, str] = {}
    dipendenti = getattr(XPR, "dipendenti", None)
    for nc in (esito or {}).get("non_chiusi") or []:
        if nc.get("tipo") == "rilettura" and callable(dipendenti) and nc.get("passo") in nomi_stadi:
            try:
                for d in dipendenti(nc["passo"]):
                    fermi.setdefault(d, nc["passo"])
            except KeyError:
                pass
    for s in st:
        fermo = s.get("fermo_per") or fermi.get(s["id"])
        if fermo and s.get("salute") != "ok":
            s["parola_breve"] = t["aspetta_step"].format(step=nomi_stadi.get(fermo, fermo))
    a_mano = [f for f in fo if f.get("gruppo") == "a_mano"]
    automatiche = [f for f in fo if f.get("gruppo") in ("da_sole", "inventari")]
    s1 = next((s for s in st if s["id"] == "l0_download"), None)
    if s1 is not None:


        s1["frase"] = P.PAGINE_DATI["descrizione_scarico_corsie"].format(m=len(a_mano))
        if esito:
            s1["azione_proposta"] = esito.get("azione")
            s1["ultimo"] = {**s1["ultimo"], "nota": esito["righe"]["manca"]}
            if esito.get("esito") == "finito" and esito.get("tipo") == "full_run":
                scarico = next((f for f in esito["fasi"] if f["id"] == "scarico"), {})
                s1["ultimo"]["nota"] = t["step1_finito"].format(
                    n=esito["fonti"]["totale"], quando=quando(scarico.get("fine"))
                )
    for f in fa:

        if f.get("id") == "relazioni":
            f["etichetta"] = P.K1_FRASI["etichetta_relazioni"]
        k = len(f.get("stadi") or [])
        f["posizione"] = t["posizione_fase_1" if k == 1 else "posizione_fase_n"].format(
            fase=f.get("etichetta") or f.get("nome"), n=k
        )
        if f["id"] != "scarico":
            continue
        aggiornate = sum(x["salute"] in ("ok", "in_corso") for x in automatiche)
        nomi = ESITO._elenco([x["nome"] for x in a_mano], t) if a_mano else ""
        f["nota_fonti"] = t["nota_fonti"].format(n=aggiornate, nomi=nomi) if nomi else ""
        if esito and f.get("salute") != "in_corso":
            fonti_esito = esito["fonti"]


            f["frase"] = (
                P.una_o_piu(t, "pillola_scarico", fonti_esito["totale"]).format(
                    a=fonti_esito["chiuse"], b=fonti_esito["totale"]
                )
                + " "
                + P.CONTI_E_QUANDO["nell_ultimo_run"]
            )
            esito_scarico = next((x["esito"] for x in esito["fasi"] if x["id"] == "scarico"), None)
            f["salute"] = {"fatto": "ok", "in_corso": "in_corso"}.get(
                esito_scarico or "", "attenzione"
            )
    conti = _conti_pipeline()
    scarico = next((f for f in fa if f["id"] == "scarico"), {})
    sottotitolo = t["pipeline_sottotitolo"].format(
        n=conti.get("stadi", len(st)), m=conti.get("fasi", len(fa))
    )


    k_fuori = len(step_run["fuori"])
    if k_fuori:
        sottotitolo += " · " + (
            P.PAGINA_RUN["fuori_dal_run_1"]
            if k_fuori == 1
            else P.PAGINA_RUN["fuori_dal_run_n"].format(n=k_fuori)
        )
    return {
        "sottotitolo": sottotitolo,
        "conti": conti,
        "campione_data": _campione_data(),


        "nota_fonti": scarico.get("nota_fonti", ""),
        "fonti": _conto_fonti(fo),
        "tessera_pipeline": _tessera_pipeline(st, conti.get("stadi", len(st))),
        "come_lavora": _come_lavora(st),
    }


def _allinea_giro(giro: dict, esito: dict) -> None:
    ""

    _giro_dalla_prima_partenza(giro, esito)
    vecchio = ESITO.ESITO_VECCHIO.get(esito["esito"], esito["esito"])
    if vecchio == giro.get("esito"):
        return
    parole = {
        "in_corso": L("in corso", "in progress"),
        "finito": L("finito", "finished"),
        "incompleto": L("incompleto", "incomplete"),
        "fermato": L("fermato", "stopped"),
        "interrotto": L("interrotto", "interrupted"),
        "non_finito": L("non finito", "not finished"),
    }
    parola = parole[vecchio]
    nome = giro.get("nome") or ""
    giro.update(
        esito=vecchio,
        salute=ESITO.SALUTE.get(vecchio, "attenzione"),
        parola=parola,
        frase=L(
            f"ultimo {nome} {quando(giro.get('inizio'))}, {parola}",
            f"last {nome} {quando(giro.get('inizio'))}, {parola}",
        ),
        nota=f"{parola}, {durata(giro.get('durata_s'))}"
        if giro.get("durata_s") is not None
        else parola,
    )


def _giro_dalla_prima_partenza(giro: dict, esito: dict) -> None:
    ""








    riprese = int(esito.get("riprese") or 0)
    if riprese <= 0 or not esito.get("inizio"):
        return
    if "inizio_ultima" not in giro:
        giro["inizio_ultima"] = giro.get("inizio")
    if giro.get("vivo") or esito.get("esito") == "in_corso":
        giro["catena"] = _catena_del_run(esito["inizio"], giro["inizio_ultima"], riprese)
    nome = giro.get("nome") or ""
    durata_s = esito.get("durata_s")
    giro.update(inizio=esito["inizio"], riprese=riprese, durata_s=durata_s)
    parola = giro.get("parola") or ""
    giro["frase"] = L(
        f"ultimo {nome} {quando(giro['inizio'])}, {parola}",
        f"last {nome} {quando(giro['inizio'])}, {parola}",
    )
    giro["nota"] = f"{parola}, {durata(durata_s)}" if durata_s is not None else parola
    c = P.CAPSULA
    if durata_s is None:
        giro["ultima_volta"] = c["ultima_volta_ripreso_senza_fine"].format(
            nome=nome, quando=quando(giro["inizio"])
        )
    else:
        giro["ultima_volta"] = c[
            "ultima_volta_ripreso_1" if riprese == 1 else "ultima_volta_ripreso"
        ].format(nome=nome, quando=quando(giro["inizio"]), durata=durata(durata_s), n=riprese)


def _catena_del_run(inizio: str, inizio_ripresa: str | None, riprese: int) -> dict:
    ""




    if riprese <= 0 or not inizio_ripresa or inizio_ripresa == inizio:
        return {
            "inizio": inizio,
            "inizio_ripresa": None,
            "riprese": 0,
            "riprese_parola": "",
            "frase": "",
            "cruscotto": "",
        }
    t = P.PAGINA_RUN
    uno_n = "_1" if riprese == 1 else "_n"
    q = quando(inizio_ripresa)
    return {
        "inizio": inizio,
        "inizio_ripresa": inizio_ripresa,
        "riprese": riprese,
        "riprese_parola": t[f"catena_riprese{uno_n}"].format(n=riprese),
        "frase": t[f"catena_frase{uno_n}"].format(n=riprese, quando_ripresa=q),
        "cruscotto": t[f"catena_cruscotto{uno_n}"].format(n=riprese, quando_ripresa=q),
    }


def _inizio_del_tentativo(giro: dict | None) -> str | None:
    ""


    g = giro or {}
    return (g.get("inizio_ultima") if g.get("vivo") else None) or g.get("inizio")


def _catena_del_run_app(run_app: dict | None, esito: dict | None) -> dict | None:
    ""



    if not run_app:
        return None
    e = esito or {}
    suo = e.get("run_id") == run_app.get("run_id") or (
        bool(e.get("cartella"))
        and bool(run_app.get("cartella"))
        and ESITO._stessa_cartella(run_app.get("cartella"), e.get("cartella"))
    )
    riprese = int(e.get("riprese") or 0) if suo else 0
    if suo and riprese > 0 and e.get("inizio"):


        return {
            **_catena_del_run(e["inizio"], run_app.get("inizio"), riprese),
            "nome": e.get("nome") or "",
        }
    return _catena_del_run(run_app.get("inizio"), None, 0)


def _catena_della_testa(r: dict, esito: dict | None) -> dict | None:
    ""





    e = esito or {}
    riprese = int(e.get("riprese") or 0)
    if (
        riprese <= 0
        or not e.get("inizio")
        or not r.get("run_id")
        or r.get("run_id") != e.get("run_id")
    ):
        return None
    return {
        **_catena_del_run(e["inizio"], r.get("inizio"), riprese),
        "nome": e.get("nome") or "",
        "durata_s": e.get("durata_s"),
    }


def _stato_a_vista_della_riga(r: dict, esito: dict | None) -> dict | None:
    ""













    e = esito or {}
    if not r.get("run_id") or r.get("vivo"):
        return None
    if r.get("esito") == "fermato" and r.get("fermato_da") in CHI_FERMA:





        return {"esito": f"fermato_{r['fermato_da']}"}
    if r.get("esito") != "ok":
        return None
    if r.get("run_id") == e.get("run_id"):
        if (
            e.get("vivo")
            or e.get("esito") == "in_corso"
            or e.get("salute") not in ("attenzione", "errore")
        ):
            return None
        chiave = "fallito" if e.get("salute") == "errore" else "incompleto"
        righe = e.get("righe") or {}
        nome, dettaglio = (
            e.get("nome") or _nome_run(r),
            righe.get("manca") or righe.get("successo") or "",
        )
    elif r.get("step_al_giro_dopo"):
        chiave, nome, dettaglio = "incompleto", _nome_run(r), r.get("racconto") or ""
    else:
        return None
    return {
        "esito": chiave,
        "via": P.PAGINA_RUN[f"via_{chiave}"].format(
            nome=nome, quando=quando(r.get("fine") or e.get("fine"))
        ),
        "dettaglio": dettaglio,
    }


def _nome_come_la_testa(r: dict | None, fatti: dict | None, runs_tutti: list[dict]) -> str:
    ""




    if not r:
        return ""
    f = fatti or {}
    suo = bool(r.get("run_id")) and r.get("run_id") == f.get("run_id")
    if not suo and f.get("cartella") and r.get("cartella"):
        suo = ESITO._stessa_cartella(r.get("cartella"), f.get("cartella"))
    if suo and f.get("cartella_origine"):
        origine = next(
            (
                x
                for x in runs_tutti
                if ESITO._stessa_cartella(x.get("cartella"), f["cartella_origine"])
            ),
            None,
        )
        if origine:
            return _nome_run(origine)
    return _nome_run(r)


def _cartelle_della_catena_della_testa(esito: dict | None) -> set[str]:
    ""

    e = esito or {}
    if int(e.get("riprese") or 0) <= 0 or not e.get("cartella"):
        return set()
    try:
        return {str(p.resolve()) for p in _catena_delle_riprese(Path(e["cartella"]))}
    except OSError:
        return set()


def _nella_catena(r: dict, catena: set[str]) -> bool:
    try:
        return bool(r.get("cartella")) and str(Path(r["cartella"]).resolve()) in catena
    except OSError:
        return False


def _via_del_tentativo_ripreso(
    r: dict, esito: dict | None, catena: set[str], runs_tutti: list[dict]
) -> str:
    ""







    e = esito or {}
    if (
        not catena
        or r.get("vivo")
        or not r.get("fine")
        or r.get("run_id") == e.get("run_id")
        or r.get("esito") in (None, "ok")
        or not _nella_catena(r, catena)
    ):
        return ""
    t = P.PAGINA_RUN
    gira = bool(e.get("vivo")) or e.get("esito") == "in_corso"
    if gira:
        ripresa = e.get("inizio_ultima")
    else:
        dopo = sorted(
            x.get("inizio") or ""
            for x in runs_tutti
            if (x.get("inizio") or "") > (r.get("inizio") or "") and _nella_catena(x, catena)
        )
        ripresa = dopo[0] if dopo else None
    if not ripresa or ripresa <= (r.get("inizio") or ""):
        return ""
    chiave = {
        "fermato": "via_tentativo_fermato",
        "interrotto": "via_tentativo_interrotto",
        "incompleto": "via_incompleto",
    }.get(r.get("esito"), "via_fallito")
    if chiave == "via_tentativo_fermato" and r.get("fermato_da") in CHI_FERMA:


        chiave = f"via_tentativo_fermato_{r['fermato_da']}"
    nome = e.get("nome") or _nome_run(r)
    prima = t[chiave].format(nome=nome, quando=quando(r.get("fine")))
    poi = t["via_ripreso_gira" if gira else "via_ripreso"].format(quando_ripresa=quando(ripresa))
    return f"{prima} {poi}"


def _runs_a_vista(runs_tutti: list[dict], esito: dict | None) -> list[dict]:
    ""



    out = []
    catena_testa = _cartelle_della_catena_della_testa(esito)
    for r in sorted(runs_tutti, key=lambda r: r["inizio"])[-30:]:
        riga = {
            **r,
            "nome": _nome_run(r)
            + (L(", da terminale", ", from terminal") if r.get("da_terminale") else ""),
        }
        catena = _catena_della_testa(r, esito)
        if catena:
            riga["catena"] = catena
        via = _via_del_tentativo_ripreso(r, esito, catena_testa, runs_tutti)
        if via:
            riga["via_ripreso"] = via
        stato_a_vista = _stato_a_vista_della_riga(r, esito)
        if stato_a_vista:
            riga["stato_a_vista"] = stato_a_vista
        ripartito = (esito or {}).get("ripartito") or {}
        if (
            r.get("step_al_giro_dopo")
            and r.get("run_id") == (esito or {}).get("run_id")
            and ripartito.get("frase")
            and riga.get("racconto")
        ):


            riga["racconto"] = f"{riga['racconto']} {ripartito['frase']}"
        chiusi_r = (esito or {}).get("ripartiti_chiusi") or {}
        if (
            r.get("step_al_giro_dopo")
            and r.get("run_id") == (esito or {}).get("run_id")
            and not ripartito.get("frase")
            and chiusi_r.get("stadi")
            and riga.get("racconto")
        ):




            n = len(chiusi_r["stadi"])
            frase = P.ESITO_RUN[
                "manca_ripartiti_chiusi_1" if n == 1 else "manca_ripartiti_chiusi_n"
            ].format(
                elenco=ESITO._elenco(
                    [_nome_dello_stadio(s) for s in chiusi_r["stadi"]], P.ESITO_RUN
                ),
                ora=ESITO._ora_hh_mm(chiusi_r.get("quando")),
            )
            riga["racconto"] = f"{riga['racconto']} {frase}"
        out.append(riga)
    return out


def _tessera_del_run_app(run_app: dict | None) -> dict:
    ""



    comando = (run_app or {}).get("comando") or ""
    if "sb-full.py" not in comando or "--dopo-abbonamento" not in comando:
        return {}
    t = P.RIPARTENZA
    q = quando(run_app.get("inizio"))
    return {
        "titolo_tessera": t["tessera_titolo"],
        "nota_tessera": t["tessera_nota"].format(quando=q),


        "aiuto_tessera": t["tessera_aiuto"].format(quando=q),
    }




try:
    P.k1_fonti_della_lettura(sum(1 for v in XPR.L1_SCRIPTS_BASE.values() if Path(v).exists()))

except Exception:  # noqa: BLE001
    pass


def k1_tetti(durate: dict | None = None) -> dict[str, dict]:
    ""


    if durate is None:
        durate = L0R.durate_misurate()
    fuori: dict[str, dict] = {}

    def _metti(chiave, t):
        fuori[chiave] = {
            "secondi": t.secondi,
            "da": t.da,
            "misure": t.misure,
            "piu_lunga_s": t.piu_lunga_s,
        }

    for p in IMP.applica_al_piano(list(L0R.PIANO)):
        _metti(f"l0:{p.nome}", L0R.tetto_del_passo(p, durate))
    for p in XPR.CATENA:
        _metti(p.id, XPR.tetto_di(p, durate))
    return fuori


def k1_campi(stato: dict) -> None:
    ""


    lavorate = L0R.durate_misurate()


    della_stima = CORSIE.durate_della_stima()
    piano = L0R.piano_in_vigore(durate=lavorate)
    for av in (
        ((stato.get("run_app") or {}).get("avanzamento")),
        ((stato.get("da_fuori") or {}).get("giro")),
    ):
        if isinstance(av, dict):
            CORSIE.arricchisci_avanzamento(av, piano, della_stima)
    stato["tetti"] = k1_tetti(lavorate)













import un_run_alla_volta as _U  # noqa: E402

LOCKS_PIPELINE = _U.LOCKS_PIPELINE

_K3_ASPETTANO_LO_SCARICO = ("modo", "stadio")

_K3_ULTIMI: list[dict] = []
_K3_NOMI_LOCK = {
    "pipeline-run": ("a re-read of the pipeline", "a pipeline re-read"),
    "l0-refresh": ("the download run", "the download run"),
}


def _k3_processi_tutti() -> list[dict]:
    ""
    vivo = _gira_dall_app() or {}
    marche = [f"SBK_RUN_ID={vivo['run_id']}".encode()] if vivo.get("run_id") else []
    marche += [f"SBK_RUN_ID={d['run_id']}".encode() for d in _scarichi_soli() if d["vivo"]]

    marche.append(b"SBK_RUN_ID=controlli-")
    vivi = _U.processi_vivi(salta=lambda pid: any(_marcato(pid, m) for m in marche))
    return [
        {
            "pid": p.pid,
            "etime": p.etime,
            "script": p.script,
            "footprint": CTL.phys_footprint(p.pid) or 0,
            "genere": p.genere,
            "fonte": p.fonte,
            "letto_dalla_catena": p.letto_dalla_catena,
        }
        for p in vivi
    ]


def _k3_processi_pipeline() -> list[dict]:
    ""

    tutti = _k3_processi_tutti()
    _K3_ULTIMI[:] = tutti
    return [p for p in tutti if p["genere"] == "catena"]


_processi_pipeline = _k3_processi_pipeline


def _k3_scarichi_vivi() -> list[dict]:
    ""

    if _processi_pipeline is not _k3_processi_pipeline:
        return []
    return [p for p in _K3_ULTIMI if p["genere"] in ("scarico", "laterale")]


def _k3_fonti_lette_in_scarico(scarichi: list[dict] | None = None) -> list[str]:
    ""
    vivi = _k3_scarichi_vivi() if scarichi is None else scarichi
    fonti = {p["fonte"] for p in vivi if p.get("fonte") and p.get("letto_dalla_catena", True)}
    ordine = {p.sorgente: i for i, p in enumerate(L0R.PIANO)}
    return sorted(fonti, key=lambda f: (ordine.get(f, len(ordine)), f))


def _k3_nome_fonte(fonte: str) -> str:
    return P.nome_fonte(fonte) or fonte


def _k3_elenco(nomi: list[str]) -> str:
    if len(nomi) <= 1:
        return "".join(nomi)
    return ", ".join(nomi[:-1]) + L(" e ", " and ") + nomi[-1]


_eta_tutte_k3_prima = _eta_tutte


def _eta_tutte(cache: dict, in_corso: list[dict], fresco: bool) -> dict[str, float | None]:
    ""

    tutti = _K3_ULTIMI if _processi_pipeline is _k3_processi_pipeline else in_corso
    return _eta_tutte_k3_prima(cache, tutti or in_corso, fresco)


def _occupato_da_fuori() -> list[str]:
    ""



    coppie = [
        _K3_NOMI_LOCK.get(n, ("a pipeline run", "a pipeline run"))
        for n in LOCKS_PIPELINE
        if _lock_tenuto(DATA_ROOT / ".locks" / f"{n}.lock")
    ]
    motivi = [L(it, en) for it, en in coppie]
    for p in _processi_pipeline():
        nome = _nome_script(p["script"])
        if nome not in motivi:
            motivi.append(nome)
    return motivi


def _k3_vieta(tipo: str) -> str | None:
    ""
    if tipo not in _K3_ASPETTANO_LO_SCARICO:
        return None
    if not _K3_ULTIMI or _processi_pipeline is not _k3_processi_pipeline:
        _processi_pipeline()
    fonti = _k3_fonti_lette_in_scarico()
    if not fonti:
        return None
    chiave = "rilettura_aspetta" if tipo == "modo" else "stadio_aspetta"
    return P.DA_FUORI[chiave].format(fonte=_k3_elenco([_k3_nome_fonte(f) for f in fonti]))


def _k3_campi_dello_stato(stato: dict) -> None:
    ""

    scarichi = _k3_scarichi_vivi()
    voci = []
    for p in scarichi:
        nome = _k3_nome_fonte(p["fonte"]) if p.get("fonte") else _nome_script(p["script"])
        letta = p.get("letto_dalla_catena", True)
        voci.append(
            {
                "fonte": p.get("fonte"),
                "nome": nome,
                "genere": p["genere"],
                "letta_dalla_catena": letta,
                "da_s": _secondi_etime(p["etime"]),
                "frase": P.DA_FUORI["parte_lo_stesso" if letta else "laterale_non_letto"].format(
                    fonte=nome
                ),
            }
        )
    da_fuori = stato.setdefault("da_fuori", {})
    da_fuori["scarichi"] = voci
    nomi = [v["nome"] for v in voci]
    da_fuori["frase_scarichi"] = (
        ""
        if not voci or da_fuori.get("attivo")
        else (
            P.DA_FUORI["scarico_in_corso"].format(fonte=nomi[0])
            if len(nomi) == 1
            else P.DA_FUORI["scarichi_in_corso"].format(fonti=_k3_elenco(nomi))
        )
    )
    azioni_ = stato.get("azioni") or {}
    fonti_lette = _k3_fonti_lette_in_scarico(scarichi)
    for voce in azioni_.get("menu") or []:
        if not azioni_.get("possibile", True):
            voce["possibile"], voce["perche"] = False, azioni_.get("perche") or None
            continue
        perche = None
        if fonti_lette and voce.get("tipo") in _K3_ASPETTANO_LO_SCARICO:
            chiave = "rilettura_aspetta" if voce.get("tipo") == "modo" else "stadio_aspetta"
            perche = P.DA_FUORI[chiave].format(
                fonte=_k3_elenco([_k3_nome_fonte(f) for f in fonti_lette])
            )
        voce["possibile"], voce["perche"] = perche is None, perche





import stima_run as SR  # noqa: E402


_K4_CONTINUA = ("senza_abbonamento", "riprende")


def _k4_numero(n: int) -> str:
    ""
    return sb_forma.numero(n)


def _stato_coi_modelli(idx: Indice, p, ultimo: dict) -> dict:
    ""





    parole = P.STATO_MODELLI
    q = ultimo.get("quando")
    if getattr(p, "fuori_dal_regime", ""):
        v = parole["fuori"]
        return {
            "stato": "fuori",
            "salute": "neutra",
            "parola": v["parola"],
            "breve": v["breve"],

            "aiuto": getattr(P, "STATO_MODELLI_FUORI_PERCHE", {}).get(
                getattr(p, "id", ""), getattr(P, "STATO_MODELLI_FUORI_ALTRO", v["aiuto"])
            ),
            "quando": q,
        }
    d = idx.ultima(f"orch|{p.nome}")
    if d is not None and d.get("status") in _K4_CONTINUA:
        v = parole["continua"]
        chiave = (
            "aiuto_senza_abbonamento"
            if d.get("status") == "senza_abbonamento"
            else "aiuto_riprende"
        )
        return {
            "stato": "continua",
            "salute": "neutra",
            "parola": v["parola"],
            "breve": v["breve"],
            "aiuto": v[chiave].format(quando=quando(d.get("ts"))),
            "quando": q or d.get("ts"),
        }
    if d is not None and _esito_riga(d) == "errore":
        t = d.get("ts")
        v = parole["errore"]
        return {
            "stato": "errore",
            "salute": "errore",
            "parola": v["parola"].format(data=data_breve(t)),
            "breve": v["breve"],
            "aiuto": "",
            "quando": t,
        }
    t = q or (d.get("ts") if d is not None and _esito_riga(d) == "ok" else None)
    if t is None:
        v = parole["mai"]
        return {
            "stato": "mai",
            "salute": "neutra",
            "parola": v["parola"],
            "breve": v["breve"],
            "aiuto": "",
            "quando": None,
        }
    v = parole["fatto"]
    return {
        "stato": "fatto",
        "salute": "ok",
        "parola": v["parola"].format(data=data_breve(t)),
        "breve": v["breve"],
        "aiuto": "",
        "quando": t,
    }


def _fase_coi_modelli(membri: list[dict]) -> tuple[str, str, str]:
    ""
    n = len(membri)
    stati = [s.get("stato") for s in membri]
    fuori = stati.count("fuori")
    coda = L(f", {fuori} fuori dal run", f", {fuori} left out of the run") if fuori else ""
    if "errore" in stati:
        k = stati.count("errore")
        return L(f"{k} non riusciti su {n}", f"{k} failed of {n}") + coda, "errore", ""
    if "continua" in stati:
        perche = next(s.get("aiuto") or "" for s in membri if s.get("stato") == "continua")
        return P.STATO_MODELLI["continua"]["breve"].lower() + coda, "continua", perche
    fatti = stati.count("fatto")
    if fatti == 0:
        return L("mai fatti", "never done") + coda, "mai", ""
    if fatti == n - fuori:

        return L("fatti", "done") + coda, "fatti", ""
    return L(f"{fatti} su {n - fuori} fatti", f"{fatti} of {n - fuori} done") + coda, "fatti", ""


def _stima_salvata_del_run() -> dict | None:
    ""
    try:
        d = json.loads(_file_stima().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    run = d.get("run") if isinstance(d, dict) else None
    if not (isinstance(run, dict) and run.get("modo") == "tutto"):
        return None


    fuori_oggi = {p.id for p in XPR.CATENA if getattr(p, "fuori_dal_regime", "")}
    if isinstance(run.get("fuori"), list):
        run["fuori"] = [
            x
            for x in run["fuori"]
            if not (
                isinstance(x, dict)
                and x.get("motivo") == "fuori_dal_regime"
                and x.get("id") not in fuori_oggi
            )
        ]
    return run


def _riga_testi_vecchi() -> tuple[str, str] | None:
    ""


    n = (_modelli_del_conto() or {}).get("fuori_pavimento")
    if not isinstance(n, int) or n <= 0:
        return None
    try:
        mesi = int(IMP.leggi()["modelli"]["mesi"])
    except (KeyError, TypeError, ValueError):
        mesi = 0
    frase = (
        L(
            f"I modelli leggono nel run i testi degli ultimi {mesi} mesi. Si cambia in Strumenti.",
            f"In the run the models read the texts of the last {mesi} months. It changes in Tools.",
        )
        if mesi
        else ""
    )
    return L(
        f"{_k4_numero(n)} testi più vecchi, letti a parte",
        f"{_k4_numero(n)} older texts, read on their own",
    ), frase


def _nota_misure(misure: int | None, senza: int = 0) -> str:
    ""
    fr = P.FOGLIO_RUN
    if senza and not misure:
        return fr["mai_misurato"]
    nota = ""
    if misure is not None and 0 < misure < SR.POCHE_MISURE:
        nota = fr["misure_una"] if misure == 1 else fr["misure_tante"].format(n=misure)
    if senza:
        piu = (fr["piu_mai"] if senza == 1 else fr["piu_mai_tanti"]).format(n=senza)
        nota = f"{nota}, {piu}" if nota else piu
    return nota


def _quota_modelli(modelli: dict) -> str:
    fr = P.FOGLIO_RUN
    lo, hi = modelli.get("punti_min"), modelli.get("punti_max")
    if lo is None or hi is None:
        return fr["quota_mai"]
    lo_t, hi_t = (f"{x:.0f}" if x >= 1 else f"{x:.1f}" for x in (lo, hi))
    if lo_t == hi_t:
        return fr["quota_uguale"].format(min=lo_t)
    return fr["quota"].format(min=lo_t, max=hi_t)


def foglio_run(run: dict | None, da_contare: bool, adesso: datetime | None = None) -> dict:
    ""

    fr = P.FOGLIO_RUN
    adesso = adesso or datetime.now()
    run = run or {}
    totale = float(run.get("totale_s") or 0.0)
    almeno = bool(run.get("almeno"))

    cifra = (
        (fr["almeno"] if almeno else fr["circa"]).format(durata=durata(totale))
        if totale > 0
        else P.FOGLIO_RUN_STIMA["nessuna_stima"]
    )
    fine_ora = (
        None if almeno or not totale else (adesso + timedelta(seconds=totale)).strftime("%H:%M")
    )

    ultimo = run.get("ultimo_run") if isinstance(run.get("ultimo_run"), dict) else None
    ultimo_s = (
        float(ultimo["s"])
        if ultimo and isinstance(ultimo.get("s"), int | float) and ultimo["s"] > totale
        else None
    )

    ultimo_frase = (
        (
            P.RUN_E_STIMA["ultimo_run_senza_modelli"]
            if ultimo.get("forma") == "ingest"
            else P.FOGLIO_RUN_STIMA["ultimo_run"]
        ).format(durata=durata(ultimo_s))
        if ultimo and ultimo_s is not None
        else ""
    )

    interi = run.get("run_interi") if isinstance(run.get("run_interi"), dict) else None
    interi_frase, scarico_nota = "", ""
    if interi and all(isinstance(interi.get(k), int | float) for k in ("min_s", "max_s")):


        chiave = (
            "run_interi_totale_senza_modelli"
            if interi.get("senza_modelli")
            else "run_interi_totale"
        )
        valori = {
            "n": interi.get("runs"),
            "min": durata(interi["min_s"]),
            "max": durata(interi["max_s"]),
        }


        if ultimo_s is not None and interi["min_s"] <= ultimo_s <= interi["max_s"]:
            interi_frase = P.RUN_E_STIMA[f"{chiave}_ultimo"].format(
                ultimo=durata(ultimo_s), **valori
            )
            ultimo_frase = ""
        else:
            interi_frase = P.RUN_E_STIMA[chiave].format(**valori)
    sc = next(
        (s for s in run.get("step") or [] if isinstance(s, dict) and s.get("id") == "l0_download"),
        {},
    )
    if (
        interi
        and isinstance(sc.get("min_s"), int | float)
        and isinstance(sc.get("max_s"), int | float)
    ):
        n_min_max = {
            "n": interi.get("runs"),
            "min": durata(sc["min_s"]),
            "max": durata(sc["max_s"]),
        }
        falliti = sc.get("falliti_max_s")
        if sc.get("da_dove") not in ("senza_falliti", "senza_falliti_almeno"):
            scarico_nota = P.RUN_E_STIMA["run_interi_scarico"].format(**n_min_max)
        else:



            if sc.get("da_dove") == "senza_falliti" and all(
                isinstance(sc.get(k), int | float)
                for k in ("senza_falliti_min_s", "senza_falliti_max_s")
            ):
                testa = P.RUN_E_STIMA["scarico_testa_intervallo"].format(
                    min=durata(sc["senza_falliti_min_s"]), max=durata(sc["senza_falliti_max_s"])
                )
            else:
                testa = P.RUN_E_STIMA["scarico_testa_almeno"].format(cifra=durata(sc.get("s")))
            storia = (
                P.RUN_E_STIMA["scarico_storia_con_falliti"].format(
                    falliti=durata(falliti), **n_min_max
                )
                if isinstance(falliti, int | float) and falliti > 0
                else P.RUN_E_STIMA["scarico_storia"].format(**n_min_max)
            )
            scarico_nota = f"{testa}. {storia}"
    nomi_fasi = {f["id"]: f for f in P.FASI}
    sue = {f.get("id"): f for f in run.get("fasi") or [] if isinstance(f, dict)}
    passi_l0 = {p.nome: p for p in L0R.PIANO}
    step_del_run = {s.get("id"): s for s in run.get("step") or [] if isinstance(s, dict)}
    fasi_out = []
    for i, f in enumerate(P.FASI, 1):
        sua = sue.get(f["id"]) or {}
        s = float(sua.get("s") or 0.0)
        senza = int(sua.get("senza_misura") or 0)

        misure = sua.get("run_misurati", sua.get("misure_min"))
        if f["id"] == "scarico":
            righe = []
            for c in (run.get("scarico") or {}).get("corsie") or []:
                for pp in c.get("per_passo") or []:
                    passo = passi_l0.get(pp.get("passo"))
                    righe.append(
                        {
                            "id": pp.get("passo"),
                            "nome": P.nome_fonte(passo.sorgente) if passo else pp.get("passo"),
                            "durata": durata(pp.get("s")),
                            "nota": _nota_misure(
                                pp.get("misure"), 0 if pp.get("s") is not None else 1
                            ),
                        }
                    )
            copia = (run.get("scarico") or {}).get("copia_s")
            righe.append(
                {
                    "id": "copia",
                    "nome": fr["copia"],
                    "durata": durata(copia),
                    "nota": "" if copia is not None else fr["mai_misurato"],
                }
            )
        else:
            righe = []
            for sid in sua.get("step") or []:
                st = step_del_run.get(sid) or {}
                passo = XPR.CATENA_PER_ID.get(sid)
                righe.append(
                    {
                        "id": sid,
                        "nome": P.nome_stadio(sid, passo.nome if passo else sid),
                        "durata": durata(st.get("s")),
                        "nota": _nota_misure(st.get("misure"), 0 if st.get("s") is not None else 1),
                    }
                )
        fasi_out.append(
            {
                "id": f["id"],
                "numero": i,
                "nome": nomi_fasi[f["id"]]["nome"],

                "etichetta": P.K1_FRASI["etichetta_relazioni"]
                if f["id"] == "relazioni"
                else nomi_fasi[f["id"]]["etichetta"],
                "durata": durata(s) if s or not senza else "",
                "s": round(s, 1),
                "nota": (scarico_nota if f["id"] == "scarico" else "")
                or _nota_misure(misure, senza),
                "poco_misurata": misure is not None and 0 < misure < SR.POCHE_MISURE,
                "senza_misura": senza,
                "step": righe,
            }
        )
    somma = sum(f["s"] for f in fasi_out)
    barra = [{"id": f["id"], "quota": round(f["s"] / somma, 4) if somma else 0.0} for f in fasi_out]
    m = run.get("modelli")
    modelli = None
    if isinstance(m, dict):
        n = int(m.get("documenti") or 0)
        modelli = {
            "documenti": fr["documenti_uno"]
            if n == 1
            else fr["documenti_tanti"].format(n=_k4_numero(n)),
            "quota": _quota_modelli(m),
            "n_documenti": n,
            "punti_min": m.get("punti_min"),
            "punti_max": m.get("punti_max"),
        }
    fuori = []
    vecchi = (m or {}).get("fuori_pavimento") if isinstance(m, dict) else None
    if isinstance(vecchi, int) and vecchi > 0:
        fuori.append({"tipo": "piu_vecchi", "testo": fr["piu_vecchi"].format(n=_k4_numero(vecchi))})
    for x in run.get("fuori") or []:
        nome = P.nome_stadio(x.get("id"), x.get("id"))
        if x.get("motivo") == "fuori_dal_regime":
            fuori.append(
                {
                    "tipo": "fuori_regime",
                    "id": x.get("id"),
                    "testo": fr["fuori_regime"].format(nome=nome),
                }
            )
        elif x.get("motivo") == "senza_abbonamento":
            fuori.append(
                {
                    "tipo": "senza_abbonamento",
                    "id": x.get("id"),
                    "testo": fr["senza_abbonamento_fuori"].format(nome=nome),
                }
            )


    manuali = [P.nome_fonte(s) for s in _conti_pipeline()["fonti_a_mano_a_vista"]]
    if manuali:
        fuori.append(
            {
                "tipo": "manuali",
                "testo": fr["manuali"].format(n=len(manuali), nomi=_in_fila(manuali)),
            }
        )
    try:
        doppia = bool(IMP.leggi()["run"]["doppia_conferma"])
    except (KeyError, TypeError):
        doppia = True
    quota = f", {modelli['quota']}" if modelli and modelli["punti_min"] is not None else ""
    return {
        "titolo": fr["titolo"],
        "sottotitolo": fr["sottotitolo"],
        "cifra": cifra,
        "almeno": almeno,
        "fine": " · ".join(
            x
            for x in (

                _fine_del_foglio(fr, adesso, totale) if fine_ora else "",
                ultimo_frase,
                interi_frase,
            )
            if x
        ),
        "fine_ora": fine_ora,
        "totale_s": round(totale, 1),
        "barra": barra,
        "fasi": fasi_out,
        "modelli": modelli,
        "fuori_titolo": fr["fuori_titolo"],
        "fuori": fuori,
        "senza_abbonamento": fr["senza_abbonamento"]
        if run.get("abbonamento_libero") is False
        else "",
        "doppia_conferma": doppia,
        "conferma": {
            "titolo": fr["conferma_titolo"],
            "frase": fr["conferma_frase"].format(quota=quota),
            "si": fr["conferma_si"],
            "annulla": fr["annulla"],
        },
        "avvia": fr["avvia"],
        "annulla": fr["annulla"],
        "quando": run.get("quando"),
        "da_contare": da_contare,
    }


def _fine_del_foglio(fr: dict, adesso: datetime, totale: float) -> str:
    ""
    import sb_pagina_run as SPR

    fine = (adesso + timedelta(seconds=totale)).timestamp()
    return SPR.ora_detta(fr, "fine", fine, adesso.timestamp())


def _stima_del_run_per_il_foglio() -> tuple[dict | None, bool]:
    ""

    salvata = _stima_salvata_del_run()
    if salvata is not None:
        return salvata, False
    try:
        return SR.stima_prima("tutto", abbonamento_libero=True, catena=XPR), True

    except Exception:  # noqa: BLE001
        return None, True


def _run_della_stima(stadi_stima: list[dict]) -> dict | None:
    ""
    conti = {s["id"]: s["conto"] for s in stadi_stima if isinstance(s.get("conto"), dict)}
    try:
        return SR.stima_prima("tutto", conti=conti, catena=XPR)

    except Exception:  # noqa: BLE001
        return None




_STIMA_GREZZA_DEL_FOGLIO: dict = {}







APP_CONOSCE_RUN_UNICO = "SB_APP_RUN_UNICO"


def _app_conosce_run_unico() -> bool:
    if os.environ.get(APP_CONOSCE_RUN_UNICO) == "1":
        return True
    return not os.environ.get("SB_LINGUA")


def _rilettura() -> dict:
    ""




    # An edition that pays the steps with the models with one key (SBK) re-reads without the models: re-reading the
    # whole chain would spend, and the re-read is told as free.
    if _app_conosce_run_unico() and "rileggi" in P.RUN and P.EDIZIONE.get("spesa") != "chiave":
        nome = P.RUN["rileggi"]["nome"]
        return {
            "azione": {"tipo": "modo", "arg": "tutto", "etichetta": nome},
            "nome": nome,
            "coda": "",
        }
    nome = L("Rileggi e aggiorna", "Re-read and update")
    return {
        "azione": {"tipo": "modo", "arg": "ingest", "etichetta": nome},
        "nome": nome,
        "coda": L(", senza i modelli", ", without the models"),
    }


def _voci_del_run(az: dict) -> None:
    ""

    if not _app_conosce_run_unico():
        return
    menu = list(az.get("menu") or [])

    conto = _step_del_run()
    fuori = set(conto["fuori"])
    voce_run = {
        "id": "run",
        "tipo": "run",
        "arg": "",
        **P.RUN["run"],
        "step": _step_n(conto["n"]),
        "spesa": False,
    }
    voce_rileggi = {
        "id": "rileggi",
        "tipo": "modo",
        "arg": "ingest" if P.EDIZIONE.get("spesa") == "chiave" else "tutto",
        **P.RUN["rileggi"],
        "step": _step_n(sum(p.id not in fuori for p in XPR.perimetro("tutto"))),
        "spesa": False,
    }
    dopo_l0 = next((i + 1 for i, v in enumerate(menu) if v.get("id") == "l0"), len(menu))
    menu.insert(dopo_l0, voce_rileggi)
    az["menu"] = [voce_run, *menu]
    az["principale"] = "run"
    run, da_contare = _stima_del_run_per_il_foglio()

    _STIMA_GREZZA_DEL_FOGLIO["run"] = run
    az["foglio_run"] = foglio_run(run, da_contare)




_PASSO_DELLO_SCARICO = {"drive": "gdrive", "plaud": "plaud", "riunioni": "email-riunioni"}



_SEZIONI_NEL_DIARIO = ("drive",)



_FUORI_DALLA_FRASE_DEL_DIARIO = ("drive.esportazioni_insieme",)



_ULTIMO_GIRO_DI_SEZIONE: dict = {}


def _giorno_della_traccia(d: datetime) -> str:
    ""

    W = P.IMPOSTAZIONI
    oggi = datetime.now().date()
    if d.date() == oggi:
        return W["oggi"]
    if d.date() == oggi - timedelta(days=1):
        return W["ieri"]
    mese = P.MESI[d.month - 1]
    art = "l'" if d.day in (8, 11) else "il "
    giorno = L(f"{art}{d.day}{'°' if d.day == 1 else ''} {mese}", f"on {mese} {d.day}")
    return giorno if d.year == oggi.year else L(f"{giorno} {d.year}", f"{giorno}, {d.year}")


def _inizi_dei_run(dal: datetime) -> list[dict]:
    ""



    out: list[dict] = []
    try:
        diari = [p for p in FULLRUN.glob("*/esiti.tsv") if p.stat().st_mtime >= dal.timestamp()]
    except OSError:
        return out
    for p in diari:
        try:
            righe = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        m = re.match(r"(\d{4})-\d\d-\d\d", p.parent.name)
        anno = int(m.group(1)) if m else datetime.fromtimestamp(p.stat().st_mtime).year
        corrente: dict | None = None
        for r in righe:
            c = r.split("\t") + ["", "", "", ""]
            try:
                quando = datetime.strptime(f"{anno}/{c[0]}", "%Y/%d/%m %H:%M:%S")
            except ValueError:
                continue
            if c[1] in _INIZIO:
                corrente = {"quando": quando, "dopo": c[3], "impostazioni": {}, "passi": set()}
                out.append(corrente)
            elif corrente is not None and c[1] == "impostazioni":
                corrente["impostazioni"][c[2]] = c[3]
            elif corrente is not None:
                corrente["passi"].add(c[1])
    return sorted((x for x in out if x["quando"] >= dal), key=lambda x: x["quando"])


def _ultimo_controllo(chiave: str) -> datetime | None:
    ""

    from controlli import stato as CST

    fonti = [chiave.removeprefix("ogni_")] if chiave.startswith("ogni_") else None
    if fonti is None:
        fonti = [s.chiave.removeprefix("ogni_") for s in IMP.SOGLIE if s.chiave.startswith("ogni_")]
    ore = []
    for sid in fonti:
        try:
            d = json.loads((CST.cartella() / f"{sid}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue

        if isinstance(d, dict) and (t := _ora_locale(d.get("ultimo_giro"))) is not None:
            ore.append(t)
    return max(ore, default=None)


def _ora_locale(ts) -> datetime | None:
    ""


    try:
        t = datetime.fromisoformat(str(ts or ""))
    except ValueError:
        return None
    return t.astimezone().replace(tzinfo=None) if t.tzinfo else t


def _installata_alle() -> datetime | None:
    ""






    try:
        ore = [t for e in SBV._registro_vivo() if (t := _ora_locale(e.get("data"))) is not None]

    except Exception:  # noqa: BLE001
        return None
    return max(ore, default=None)


def _effetto(v: dict, quando: datetime, inizi: list[dict]) -> tuple[str, str]:
    ""


    W = P.IMPOSTAZIONI
    sezione, chiave, vale = v["sezione"], v["chiave"], v.get("vale")

    def detta(chiave_frase: str, t: datetime) -> str:
        return W[chiave_frase].format(quando=_giorno_della_traccia(t), ora=f"{t:%H:%M}")

    if vale == "subito":
        if sezione == "disco":
            return W["effetto_disco"], "disco"
        return W["effetto_subito"], ""
    if vale == "entro_15":

        t = _ultimo_controllo(chiave)
        return (detta("ultimo_controllo", t) if t and t > quando else W["aspetta_controllo"]), ""
    if vale == "installazione":
        t = _installata_alle()
        return (
            detta("dopo_installazione", t) if t and t > quando else W["aspetta_installazione"]
        ), ""
    if vale == "giro":
        leggi_giro = _ULTIMO_GIRO_DI_SEZIONE.get(sezione)
        t = leggi_giro() if leggi_giro else None
        return (detta("dopo_giro", t) if t and t > quando else W["aspetta_giro"]), ""
    if vale not in ("run", "step", "scarico"):
        return "", ""
    if vale == "scarico":
        passo = _PASSO_DELLO_SCARICO.get(sezione)
        validi = [
            x
            for x in inizi
            if x["quando"] > quando and (sezione in x["impostazioni"] or passo in x["passi"])
        ]
        nome = "scarico"
    else:
        validi = [
            x for x in inizi if x["quando"] > quando and x["dopo"].startswith(("poi-", "then-"))
        ]
        if sezione == "modelli":
            validi = [x for x in validi if x["dopo"] in _POI_TUTTO]
        nome = "run"
    if not validi:
        return W[f"aspetta_{vale}"], ""
    ultimo = validi[-1]



    if (
        sezione in _SEZIONI_NEL_DIARIO
        and f"{sezione}.{chiave}" not in _FUORI_DALLA_FRASE_DEL_DIARIO
        and ultimo["impostazioni"].get(sezione) == IMP.frase(sezione)
    ):
        return detta(f"letta_{nome}", ultimo["quando"]), ""
    return detta(f"dopo_{nome}", ultimo["quando"]), ""


def _traccia_valida(v: dict) -> datetime | None:
    ""

    t = v.get("traccia")
    if not isinstance(t, dict) or "valore" not in t:
        return None
    if t["valore"] != v["valore"] or type(t["valore"]) is not type(v["valore"]):
        return None
    return _dt(t.get("quando"))


def _soglie_tutte() -> list[dict]:
    ""












    W = P.IMPOSTAZIONI
    voci = IMP.descrivi(tutte=True)
    quando_di = {id(v): _traccia_valida(v) for v in voci}
    prima = min((q for q in quando_di.values() if q is not None), default=None)
    inizi = _inizi_dei_run(prima) if prima is not None else []
    for v in voci:
        sid, foglio = v["posto"]["sezione"], v["posto"]["foglio"]
        v["posto"] = {
            **v["posto"],
            "sezione_nome": W.get(f"sezione_{sid}", ""),
            "foglio_nome": W.get(f"foglio_{foglio}", "") if foglio else "",
            "dietro_nome": W.get(f"clic_{v['dietro']}", "") if v["dietro"] else "",
        }
        v["vale_parola"] = W.get(f"vale_{v['vale']}", "")
        v["vale_frase"] = W.get(f"vale_frase_{v['vale']}", "")
        v["frase"] = L(v["frase"], v["frase_en"] or v["frase"])
        v["torna_a"] = _torna_a(v)
        if v["riga_con"]:
            v["riga_con"] = {**v["riga_con"], "parola": W["ore_fra"], "davanti": W["ore_davanti"]}
        q = quando_di[id(v)]
        if q is not None:
            chi = {"owner": W["traccia_te"], "secondbrain": W["traccia_agente"]}.get(
                str(v["traccia"].get("da") or "")
            )
            giorno = _giorno_della_traccia(q)
            v["da_chi_quando"] = (
                W["traccia_chi"].format(chi=chi, quando=giorno, ora=f"{q:%H:%M}")
                if chi
                else W["traccia_senza_chi"].format(quando=giorno, ora=f"{q:%H:%M}")
            )
            v["effetto"], v["effetto_salto"] = _effetto(v, q, inizi)
        else:



            v["da_chi_quando"] = W["traccia_prima"] if v["cambiata"] else ""
            v["effetto"], v["effetto_salto"] = "", ""
    return voci


def _torna_a(v: dict) -> str:
    ""


    W = P.IMPOSTAZIONI
    p = v["partenza"]
    if v["tipo"] == "acceso":
        return W["torna_acceso"] if p else W["torna_spento"]
    parole = L(v["valori_a_parole"], v["valori_a_parole_en"] or v["valori_a_parole"])
    if str(p) in parole:
        propria = W.get(f"torna_{v['sezione']}_{v['chiave']}")
        if propria:
            return propria
        if p == -1:
            return W["torna_come_sopra"]
        return W["torna_a"].format(valore=parole[str(p)])
    if v["controllo"] == "ora":
        return W["torna_all" if p in (1, 11) else "torna_alle"].format(ora=f"{p}:00")
    unita = L(v["unita"], v["unita_en"] or v["unita"])
    if not unita:
        return W["torna_a"].format(valore=p)
    return W["torna_a"].format(valore=f"{p}{unita}" if v["unita"] == "%" else f"{p} {unita}")


def cmd_stima_run() -> dict:
    ""


    out = cmd_stima()
    stima = out.get("stima") or {}
    return {
        **out,
        "run": stima.get("run"),
        "foglio_run": foglio_run(stima.get("run"), stima.get("run") is None),
    }





def _pm(chiave: str, **campi) -> str:
    ""
    testo = (getattr(P, "STADI_COI_MODELLI", {}) or {}).get(chiave, chiave)
    return testo.format(**campi) if campi else testo




def _prova_catena() -> dict:
    ""


    try:
        coi_modelli = [p for p in XPR.CATENA if p.coi_modelli]
        tipo = XPR.TIPO_MODELLI
    except Exception:  # noqa: BLE001
        return {"id": "catena", "ok": None, "frase": _pm("catena_manca")}

    def sugli_abbonamenti(p) -> bool:
        if getattr(p, "tipo", "") != tipo:
            return False
        try:
            return "xs_abbonamento" in Path(p.script).read_text(encoding="utf-8", errors="replace")
        except (OSError, TypeError):
            return False

    fuori = [P.nome_stadio(p.id, p.nome) for p in coi_modelli if not sugli_abbonamenti(p)]
    if fuori:
        return {"id": "catena", "ok": False, "frase": _pm("catena_no", stadi=", ".join(fuori))}
    return {"id": "catena", "ok": True, "frase": _pm("catena_ok")}


def _conti_chiavi() -> dict | None:
    """SBK pays the steps with the models with one key, ANTHROPIC_API_KEY: there is no queue of keys to count."""
    return None


def _prova_coda(conti: dict | None) -> dict:
    ""

    if not conti or not conti.get("leggibile"):
        return {"id": "coda", "ok": None, "frase": _pm("coda_non_letta")}
    n = int(conti.get("coda") or 0)
    return {
        "id": "coda",
        "ok": True,
        "frase": _pm("coda_ok_0") if n == 0 else _pm("coda_ok_n", n=n),
    }


def crediti_d_uso() -> dict | None:
    ""

    try:
        import xs_abbonamento

        f = getattr(xs_abbonamento, "crediti_per_account", None)
        file_della_storia_prestiti = _storia_prestiti()
        if f is None or file_della_storia_prestiti is None:
            return None
        quadro = f(file_della_storia_prestiti)
    except Exception:  # noqa: BLE001
        return None
    return quadro if isinstance(quadro, dict) and quadro.get("letta") else None


def _prova_crediti(quadro: dict | None) -> dict:
    if quadro is None:
        return {"id": "crediti", "ok": None, "frase": _pm("crediti_non_letti")}
    usati = [
        a for a in quadro.get("account") or [] if isinstance(a, dict) and a.get("stato") == "usati"
    ]
    if not usati:
        return {"id": "crediti", "ok": True, "frase": _pm("crediti_ok")}
    n = len(usati)
    return {
        "id": "crediti",
        "ok": False,
        "frase": _pm("crediti_usati_1") if n == 1 else _pm("crediti_usati_n", n=n),
    }


def _spesa_con_la_chiave() -> dict:
    """What pays in an edition that pays with one key (SBK): the steps with the models, with ANTHROPIC_API_KEY,
    each run only after your confirmation of the spend and under the cap from the estimate. No proof on a queue of
    keys or on the credits of subscriptions: they belong to the subscriptions road."""
    chiave = _chiavi()[0]
    if chiave["presente"]:
        frase = (
            f"The steps with the models pay with {chiave['nome']}, set in {chiave['origine']}: every run that "
            "uses them asks for your confirmation of the spend and stops at the cap from the estimate."
        )
    else:
        frase = f"{chiave['nome']} isn't set: the steps with the models don't run, nothing pays."
    return {
        "stato": "ok",
        "frase": frase,
        "ultima_lettura": datetime.now().astimezone().isoformat(timespec="seconds"),
        "nota": "Nothing spends without your confirmation, and never more than the cap.",
        "prove": [{"id": "chiave", "ok": True, "frase": frase}],
    }


def niente_paga(
    conti: dict | None = None, crediti: dict | None = None, *, letti: bool = False
) -> dict:
    ""



    if P.EDIZIONE.get("spesa") == "chiave":
        return _spesa_con_la_chiave()
    if not letti:
        conti, crediti = _conti_chiavi(), crediti_d_uso()
    prove = [_prova_catena(), _prova_coda(conti), _prova_crediti(crediti)]
    if any(p["ok"] is False for p in prove):
        stato = "errore"
    elif any(p["ok"] is None for p in prove):
        stato = "non_letto"
    else:
        stato = "ok"
    frase = {"ok": "np_ok", "errore": "np_errore", "non_letto": "np_non_letto"}[stato]
    return {
        "stato": stato,
        "frase": _pm(frase),
        "ultima_lettura": datetime.now().astimezone().isoformat(timespec="seconds"),
        "nota": _pm("np_nota"),
        "prove": prove,
    }


def frase_coda_chiavi(conti: dict | None) -> str:
    ""
    if not conti or not conti.get("leggibile"):
        return _pm("coda_illeggibile")
    n = int(conti.get("coda") or 0)
    return _pm("coda_0") if n == 0 else _pm("coda_1") if n == 1 else _pm("coda_n", n=n)




MISURE_QUOTA = (
    {"stadio": "l3_extract_rel", "documenti": 192, "punti": 7, "data": "2026-12-02"},
    {"stadio": "l3_extract", "documenti": 222, "punti": 5, "data": "2026-12-02"},
)


def misure_quota() -> dict:
    ""
    misure = []
    for m in MISURE_QUOTA:
        nome = P.nome_stadio(m["stadio"], m["stadio"])
        misure.append(
            {
                **m,
                "misure": 1,
                "solo": "riunioni",
                "modello": "sonnet",
                "in_parallelo": 4,
                "documenti_per_punto": round(m["documenti"] / m["punti"]),
                "frase": _pm(
                    "quota_misura", stadio=nome, punti=m["punti"], documenti=m["documenti"]
                ),
            }
        )
    return {
        "misure": misure,
        "base": _pm("quota_base"),

        "unita": _pm("quota_unita"),
        "arretrato_punti": None,
        "arretrato_frase": _pm("quota_arretrato"),
    }


def _abbonamenti_m1(out: dict, crediti: dict | None = None) -> dict:
    ""


    conti = _conti_chiavi()
    out = dict(out)
    out["chiavi_archivio"] = [
        {"nome": n, "origine": None, "presente": None}
        for n in (conti or {}).get("nomi_archivio") or []
    ]
    out["chiavi_conti"] = conti
    out["chiavi_coda_frase"] = frase_coda_chiavi(conti)
    out["parole_chiavi"] = dict(_pm_tutte())
    out["sottotitolo"] = _pm("sottotitolo")
    out["niente_paga"] = niente_paga(conti, crediti, letti=True)
    out["misure_quota"] = misure_quota()

    out["coda_chiavi"] = {
        "n": int(conti.get("coda") or 0) if conti and conti.get("leggibile") else None,
        "frase": out["chiavi_coda_frase"],
    }
    tetto = (out.get("quota") or {}).get("settimana_tetto") or {}
    out["quota_settimana_catena"] = {"massimo_pct": tetto.get("massimo_pct")}




    letta = bool((out.get("quota") or {}).get("letta"))
    out["quota_catena_riga"] = {
        "pct": tetto.get("somma_pct"),
        "frase": (tetto.get("riga_model_steps") or None) if letta else None,
    }
    vecchi = _testi_vecchi()
    if vecchi:
        out["vecchi"] = vecchi


    out["conto_modelli"] = _conto_modelli()
    return out


def _vecchi_da_leggere(modelli: dict) -> int | None:
    ""

    n = modelli.get("fuori_pavimento_da_leggere")
    if not isinstance(n, int):
        n = modelli.get("fuori_pavimento")
    return n if isinstance(n, int) else None


def _conto_modelli() -> dict:
    ""



    try:
        modelli = _modelli_del_conto()

    except Exception:  # noqa: BLE001
        modelli = None
    if not isinstance(modelli, dict):
        return {"nuovi": None, "vecchi": None, "col_pavimento": False, **_tessera_modelli(None)}
    nuovi = modelli.get("documenti")
    nuovi = nuovi if isinstance(nuovi, int) else None
    return {
        "nuovi": nuovi,
        "vecchi": _vecchi_da_leggere(modelli),
        "col_pavimento": True,
        **_tessera_modelli(nuovi),
    }


def _modelli_del_conto() -> dict | None:
    ""





    run = _stima_salvata_del_run() or {}
    if isinstance(run.get("modelli"), dict):
        return run["modelli"]
    try:
        d = json.loads(_file_stima().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    fuori = _fuori_dal_run()

    nel_run = [
        p.id for p in XPR.CATENA if p.coi_modelli and p.id not in fuori and p.id in STIMA_ARGOMENTI
    ]
    conti = {
        s.get("id"): s.get("conto")
        for s in d.get("stadi") or []
        if isinstance(s, dict) and isinstance(s.get("conto"), dict)
    }
    if not nel_run or any(pid not in conti for pid in nel_run):
        return None
    totali = [conti[pid].get("totale") or {} for pid in nel_run]
    if any(
        not isinstance(t.get("da_leggere"), int) or not isinstance(t.get("fuori_pavimento"), int)
        for t in totali
    ):
        return None
    out = {
        "documenti": sum(t["da_leggere"] for t in totali),
        "fuori_pavimento": sum(t["fuori_pavimento"] for t in totali),
        "da_dove": "conti_degli_stadi",
    }
    if all(isinstance(t.get("fuori_pavimento_da_leggere"), int) for t in totali):
        out["fuori_pavimento_da_leggere"] = sum(t["fuori_pavimento_da_leggere"] for t in totali)
    return out


def _tessera_modelli(nuovi: int | None) -> dict:
    ""


    if nuovi is None:
        return {"tessera": P.PAGINE_DATI["modelli_da_contare"], "tessera_nota": ""}
    return {"tessera": _cifra(nuovi), "tessera_nota": P.PAGINE_DATI["tessera_modelli_nota"]}


def _testi_vecchi() -> dict | None:
    ""


    try:
        riga = _riga_testi_vecchi()
        n = _vecchi_da_leggere(_modelli_del_conto() or {})

    except Exception:  # noqa: BLE001
        return None
    if not riga or not isinstance(n, int):
        return None
    return {"documenti": n, "titolo": riga[0], "frase": riga[1]}


def _pm_tutte() -> dict:
    d = getattr(P, "STADI_COI_MODELLI", {}) or {}
    return {
        k: d[k]
        for k in ("voci", "voci_titolo", "coda_0", "coda_1", "coda_n", "coda_illeggibile")
        if k in d
    }


def _abbonamenti_claude() -> dict:
    ""



    return _funzione_estesa("abbonamenti_claude")()


def _crediti_per_account():
    ""
    try:
        import xs_abbonamento

        return xs_abbonamento.CreditiPerAccount()
    except Exception:  # noqa: BLE001
        return None


class _Estensioni:
    """The registry of what the command modules add to the engine: their commands, their fields of the state and the
    functions the engine asks for by name. This file never names those modules: it finds them next to itself
    (`sb_comandi_<name>.py`) and in the personal folder of whoever installs (`sb_personal.py`), and calls their
    `registra_app(registro)`. Without a module its commands say they aren't there, and the rest works the same."""

    def __init__(self) -> None:
        #: command name -> (aggiungi, esegui): `aggiungi(sub)` writes its verbs in argparse, once per group;
        #: `esegui(args, app)` returns the answer, or (answer, exit code)
        self.comandi: dict[str, tuple[Callable, Callable]] = {}
        #: the command groups in the order they register: (aggiungi, names, module file, personal); `di` says who
        #: declared each name, as the guasto does
        self.gruppi: list[tuple[Callable, tuple[str, ...], str, bool]] = []
        self.di: dict[str, str] = {}
        #: `fai(stato, app)`: adds its fields, never over the ones already there. In the real registry each entry of
        #: `campi` is (fai, personal, file): for a personal module the engine enforces the contract
        self.campi: list[Callable] = []
        self.funzioni: dict[str, Callable] = {}
        #: the modules next to this file that loaded, and the names a personal module can't take (read only if needed)
        self.accanto: list = []
        self.presi: dict[str, str] | None = None
        #: the skipped modules (`sb_personal.guasto`), with the whole file and error: the missing command says them,
        #: and the personal ones also the state (`personali_saltati`)
        self.guasti: list[dict] = []

    def comandi_(self, nomi: tuple[str, ...], aggiungi: Callable, esegui: Callable) -> None:
        self.gruppi.append((aggiungi, tuple(nomi), "", False))
        for nome in nomi:
            self.comandi[nome] = (aggiungi, esegui)

    def unisci(self, altro: _Estensioni, f: Path, personale: bool) -> None:
        """What a module registered in its trial registry, now that it reached the end. A command group with a name a
        module before it already declared doesn't get in, and it's said: the first one counts."""
        if personale:
            self._unisci_personale(altro, f)
            return
        for aggiungi, nomi, _, _ in altro.gruppi:
            preso = next((n for n in nomi if n in self.comandi), None)
            if preso is not None:
                self.guasti.append(
                    _guasto(f, "doppio", personale, comando=preso, altro=self.di.get(preso))
                )
                continue
            self.gruppi.append((aggiungi, nomi, str(f), personale))
            for nome in nomi:
                self.comandi[nome] = altro.comandi[nome]
                self.di[nome] = str(f) if personale else f.name
        self.campi += [(fai, False, f.name) for fai in altro.campi]
        self.funzioni.update(altro.funzioni)

    def _unisci_personale(self, altro: _Estensioni, f: Path) -> None:
        """What a personal module registered. Commands: if even one of its names is already taken (by the engine or a
        module next to this file in either of the two paths, `sb_personal.nomi_presi`; by a personal module before it)
        or is empty or has spaces, none of its groups gets in, as on the quick path. Functions: one a module before
        already gave stays. State fields: `_campi_delle_estensioni` enforces them."""
        import sb_personal

        nomi = [n for _, gruppo_nomi, _, _ in altro.gruppi for n in gruppo_nomi]
        if nomi:
            if self.presi is None:
                self.presi = sb_personal.nomi_presi(self.accanto, Path(__file__).resolve().parent)
            fuori = [
                [n, None if not sb_personal.nome_valido(n) else self.presi.get(n, self.di.get(n))]
                for n in nomi
                if not sb_personal.nome_valido(n) or n in self.presi or n in self.comandi
            ]
            if fuori:
                self.guasti.append(_guasto(f, "preso", True, presi=fuori, fuori=nomi, via="app"))
            else:
                for aggiungi, gruppo_nomi, _, _ in altro.gruppi:
                    self.gruppi.append((aggiungi, gruppo_nomi, str(f), True))
                    for nome in gruppo_nomi:
                        self.comandi[nome] = altro.comandi[nome]
                        self.di[nome] = str(f)
        self.campi += [(fai, True, str(f)) for fai in altro.campi]
        gia = [n for n in altro.funzioni if n in self.funzioni]
        for nome, fai in altro.funzioni.items():
            self.funzioni.setdefault(nome, fai)
        if gia:
            self.guasti.append(_guasto(f, "funzione", True, nomi=gia))

    def scrivi_in(self, sub) -> None:
        """The verbs of the groups in argparse, after the engine's own. A group that declares a verb already there (the
        engine's, or written by a group before it) isn't written; one that breaks while writing its verbs is taken out
        of argparse as it was. In both cases its commands aren't there, the guasto says it and the other commands
        answer: before, argparse fell for every command, `stato` included."""
        motore = set(sub.choices)
        for gruppo in list(self.gruppi):
            aggiungi, nomi, f, personale = gruppo
            preso = next((n for n in nomi if n in sub.choices), None)
            if preso is not None:
                chi = "" if preso in motore else self.di.get(preso)
                self._salta(gruppo, "preso", presi=[[preso, chi]], fuori=list(nomi), via="app")
                continue
            prima, azioni = set(sub.choices), list(sub._choices_actions)
            try:
                with _zitto(personale):
                    aggiungi(sub)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                for nome in set(sub.choices) - prima:
                    del sub.choices[nome]
                sub._choices_actions[:] = azioni
                self._salta(gruppo, "aggiungi", e=e)

    def _salta(self, gruppo: tuple, quando: str, **altro) -> None:
        aggiungi, nomi, f, personale = gruppo
        self.gruppi.remove(gruppo)
        for nome in nomi:
            if self.comandi.get(nome, (None,))[0] is aggiungi:
                del self.comandi[nome]
        self.guasti.append(_guasto(Path(f), quando, personale, **altro))

    def campi_stato(self, fai: Callable) -> None:
        self.campi.append(fai)

    def funzione(self, nome: str, fai: Callable) -> None:
        self.funzioni[nome] = fai





_COMANDI_DEL_MOTORE = ("sb_progetti_comandi.py",)


@functools.lru_cache(maxsize=1)
def _estensioni() -> _Estensioni:
    ""


    reg = _Estensioni()
    qui = Path(__file__).resolve().parent
    if str(qui) not in sys.path:
        sys.path.insert(0, str(qui))
    try:
        import sb_personal

        suoi, saltati = sb_personal.personali("sb_comandi_*.py", qui)
    except Exception:  # noqa: BLE001 -- without the personal-folder file, only the modules next to this file
        suoi, saltati = [], []
    del_motore = [qui / n for n in _COMANDI_DEL_MOTORE if (qui / n).is_file()]
    for f in del_motore + sorted(qui.glob("sb_comandi_*.py")) + suoi:
        personale = f.parent != qui
        #: the module registers in a trial registry, which gets in only if it reaches the end; a personal one prints
        #: on stderr, not in front of the JSON. The guasto says whether it broke loading or registering
        prova = _Estensioni()
        with _zitto(personale):
            try:
                modulo = sb_personal.carica(f) if personale else importlib.import_module(f.stem)
            except (Exception, SystemExit) as e:  # noqa: BLE001 -- the missing command says it, not the engine
                reg.guasti.append(_guasto(f, "carica", personale, e=e))
                continue
            if not personale:
                reg.accanto.append(modulo)
            try:
                fai = getattr(modulo, "registra_app", None)
                if callable(fai):
                    fai(prova)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                reg.guasti.append(_guasto(f, "registra", personale, e=e))
                continue
        reg.unisci(prova, f, personale)
    for f in saltati:
        reg.guasti.append(_guasto(f, "nome", True))
    for f in getattr(P, "_PAROLE_SALTATE", []):
        reg.guasti.append(_guasto(f, "nome", True, modulo="parole"))
    reg.guasti += getattr(P, "_PAROLE_GUASTE", [])
    #: and the ones the quick engine (sb-motore.py) skipped before, in the same process
    reg.guasti += list(getattr(sys.modules.get("sb_personal"), "SALTATI", []))
    return reg


def _zitto(personale: bool):
    """While a personal module loads and registers, what it prints goes to stderr (`sb_personal.zitto`); for a module
    next to this file nothing changes."""
    if not personale:
        import contextlib

        return contextlib.nullcontext()
    import sb_personal

    return sb_personal.zitto()


def _guasto(f: Path, quando: str, personale: bool, modulo: str = "comandi", **altro) -> dict:
    """A skipped module, in the shape of `sb_personal.guasto`; without that file, the error type."""
    try:
        import sb_personal

        return sb_personal.guasto(f, modulo, quando, personale=personale, **altro)
    except ImportError:
        e = altro.get("e")
        return {
            "file": Path(f).name,
            "modulo": modulo,
            "quando": quando,
            "errore": type(e).__name__,
        }


def _guasto_in_parole(g: dict) -> tuple[str, str]:
    ""


    if g.get("modulo") == "parole":
        chi = L("il modulo delle parole", "the words module")
    else:
        chi = L("il modulo dei comandi", "the command module")
    errore = g.get("errore") or ""
    if g.get("riga"):
        errore += L(f" (riga {g['riga']})", f" (line {g['riga']})")
    comando, quando = g.get("comando"), g.get("quando")
    if quando == "nome":
        perche = L(
            "ha il nome di un modulo del motore, cambiagli nome",
            "has the name of an engine module, rename it",
        )
    elif quando == "preso":

        presi_it, presi_en = [], []
        for nome, di_chi in g.get("presi") or []:
            if di_chi is None:
                presi_it.append(f"«{nome}», an empty name, one with spaces or one starting with a dash")
                presi_en.append(
                    f"«{nome}», an empty name, one with spaces or one starting with a dash"
                )
            elif di_chi == "":
                presi_it.append(f"«{nome}», the engine's")
                presi_en.append(f"«{nome}», the engine's")
            else:
                presi_it.append(f"«{nome}», di {di_chi}")
                presi_en.append(f"«{nome}», already in {di_chi}")
        fuori = ", ".join(f"«{n}»" for n in g.get("fuori") or [])

        if g.get("via") == "veloce":
            qui_it, qui_en = "in the engine's quick answer", "in the engine's quick answer"
            la_it, la_en = "among the app's commands", "among the app's commands"
        else:
            qui_it, qui_en = "among the app's commands", "among the app's commands"
            la_it, la_en = "in the engine's quick answer", "in the engine's quick answer"
        perche = L(
            f"dichiara comandi che non può prendere ({'; '.join(presi_it)}): {qui_it} non entra nessuno dei comandi "
            f"che dichiara insieme ({fuori}), i suoi comandi {la_it} non cambiano per questo. Cambia quei nomi",
            f"declares commands it can't take ({'; '.join(presi_en)}): {qui_en} none of the commands it declares "
            f"with them is added ({fuori}), its commands {la_en} don't change because of this. Rename them",
        )
    elif quando == "campi":
        campi = ", ".join(f"«{n}»" for n in g.get("campi") or [])
        perche = L(
            f"ha provato a cambiare campi dello stato che ci sono già ({campi}): restano com'erano, i suoi campi "
            "nuovi entrano",
            f"tried to change fields of the state that are already there ({campi}): they stay as they were, its "
            "new fields are added",
        )
    elif quando == "campi_rotto":
        perche = L(
            f"si rompe mentre aggiunge i suoi campi allo stato: {errore}. Lo stato resta com'era",
            f"breaks while adding its fields to the state: {errore}. The state stays as it was",
        )
    elif quando == "campi_motore":
        campi = ", ".join(f"«{n}»" for n in g.get("campi") or [])
        perche = L(
            f"scrive campi che lo stato riceve dal motore ({campi}): non entrano, quei campi li scrive il motore",
            f"writes fields the state gets from the engine ({campi}): they're not added, the engine writes them",
        )
    elif quando == "parole":
        nomi = [f"«{n}»" for n in g.get("nomi") or []]
        nomi_it = nomi + [f"la sezione «{s}»" for s in g.get("sezioni") or []]
        nomi_en = nomi + [f"the section «{s}»" for s in g.get("sezioni") or []]
        pezzi_it, pezzi_en = [], []
        if nomi_it:
            pezzi_it.append(
                f"declares words that are already there ({', '.join(nomi_it)}): the ones before stay"
            )
            pezzi_en.append(
                f"declares words that are already there ({', '.join(nomi_en)}): the ones before stay"
            )

        righe = g.get("righe") or []
        if righe:
            pezzi_it.append(
                "gives the extra help line to sections it didn't add ("
                + ", ".join(f"la sezione «{s}»" for s in righe)
                + "): that line is not added"
            )
            pezzi_en.append(
                "gives the extra help line to sections it didn't add ("
                + ", ".join(f"the section «{s}»" for s in righe)
                + "): that line isn't added"
            )
        perche = L(
            "; ".join(pezzi_it) + ". Le sue parole nuove entrano",
            "; ".join(pezzi_en) + ". Its new words are added",
        )
    elif quando == "funzione":
        nomi = ", ".join(f"«{n}»" for n in g.get("nomi") or [])
        perche = L(
            f"ridà funzioni che un modulo prima ha già dato ({nomi}): vale quella di prima, cambia quei nomi",
            f"gives again functions that a module before already gave ({nomi}): the first one counts, rename them",
        )
    elif quando == "doppio":
        perche = L(
            f"dichiara il comando «{comando}», che {g.get('altro') or 'un altro modulo'} ha già dichiarato: vale il "
            "primo, cambiagli nome",
            f"declares the command «{comando}», already declared by {g.get('altro') or 'another module'}: the first "
            "one counts, rename it",
        )
    elif quando == "registra":
        perche = L(
            f"si rompe mentre registra i suoi comandi: {errore}",
            f"breaks while registering its commands: {errore}",
        )
    elif quando == "aggiungi":
        perche = L(
            f"si rompe mentre scrive i suoi comandi nel motore: {errore}",
            f"breaks while adding its commands to the engine: {errore}",
        )
    else:
        perche = L(f"non si carica: {errore}", f"doesn't load: {errore}")
    return f"{chi} {g.get('file')}", perche


def _guasti_detti() -> list[dict]:
    """The skipped modules, each only once (the quick engine and the full engine can find the same one), in the order
    they were found."""
    visti: set[str] = set()
    out = []
    for g in _estensioni().guasti:
        chiave = json.dumps(g, sort_keys=True, default=str)
        if chiave not in visti:
            visti.add(chiave)
            out.append(g)
    return out


def _personali_saltati() -> list[dict]:
    """The `personali_saltati` field of the state: the personal modules skipped, with the file, the module type and
    why in words, so the app can show them. Empty without personal modules skipped."""
    out = []
    for g in _guasti_detti():
        if g.get("personale"):
            _, perche = _guasto_in_parole(g)
            out.append({"file": g.get("file"), "modulo": g.get("modulo"), "perche": perche})
    return out


def _funzione_estesa(nome: str) -> Callable:
    ""
    fai = _estensioni().funzioni.get(nome)
    if fai is None:
        raise LookupError(
            L(
                f"«{nome}» non c'è in questa edizione dell'app.",
                f"«{nome}» isn't in this edition of the app.",
            )
        )
    return fai


def _campi_delle_estensioni(stato: dict) -> None:
    """The fields of the state from the command modules, only added. If one raises, the state still goes out and the
    error name stays in `estensioni_errore`."""
    app = sys.modules[__name__]
    for fai, personale, f in _estensioni().campi:
        if personale:
            _campi_personali(stato, app, fai, f)
            continue
        try:
            fai(stato, app)
        except Exception as e:  # noqa: BLE001
            stato.setdefault("estensioni_errore", type(e).__name__)


def _campi_personali(stato: dict, app, fai: Callable, f: str) -> None:
    ""



    import copy

    def uguale(a, b) -> bool:
        return a == b or json.dumps(a, sort_keys=True, default=str) == json.dumps(
            b, sort_keys=True, default=str
        )

    try:
        prova = copy.deepcopy(stato)
        with _zitto(True):
            fai(prova, app)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        stato.setdefault("estensioni_errore", type(e).__name__)

        _estensioni().guasti.append(_guasto(Path(f), "campi_rotto", True, e=e))
        return
    cambiati = [k for k in stato if k not in prova or not uguale(prova[k], stato[k])]


    _CAMPI_RINVIATI.append((f, {k: v for k, v in prova.items() if k not in stato}))
    if cambiati:
        _estensioni().guasti.append(_guasto(Path(f), "campi", True, campi=cambiati))


#: the new fields of personal modules, waiting for the end of the state: (module file, fields)
_CAMPI_RINVIATI: list = []

#: the fields a part of the engine writes together with another, whose failure leaves only `<other>_errore`:
#: `controlli_per_stato` writes `controlli`, `fonti_pagina` and `scarichi_controlli`, and when it breaks only
#: `controlli_errore` stays
_CAMPI_DELLO_STESSO_PEZZO = {"fonti_pagina": "controlli", "scarichi_controlli": "controlli"}


def _campi_rinviati(stato: dict) -> None:
    """At the end of the state, the new fields of personal modules. One the engine wrote after the modules (already
    there), `personali_saltati` or a `…_errore` field of the engine doesn't get in, and it's said: before, a module
    could write `personali_saltati` itself, or a field the engine adds only if it's missing."""
    while _CAMPI_RINVIATI:
        f, nuovi = _CAMPI_RINVIATI.pop(0)
        #: and a field missing because its part of the engine broke: if the state has `<field>_errore` (or the error
        #: of the part that writes it, `_CAMPI_DELLO_STESSO_PEZZO`), the field is the engine's
        presi = [
            k
            for k in nuovi
            if k in stato
            or k == "personali_saltati"
            or str(k).endswith("_errore")
            or f"{_CAMPI_DELLO_STESSO_PEZZO.get(k, k)}_errore" in stato
        ]
        for chiave, valore in nuovi.items():
            if chiave not in presi:
                stato[chiave] = valore
        if presi:
            _estensioni().guasti.append(_guasto(Path(f), "campi_motore", True, campi=presi))


def _comando_che_manca(nome: str) -> int:
    ""



    frase = L(
        f"Il comando «{nome}» non c'è in questa edizione dell'app.",
        f"The command «{nome}» isn't in this edition of the app.",
    )

    guasti = _guasti_detti()
    if guasti:
        frase += " " + L("Moduli saltati: ", "Skipped modules: ")
        frase += "; ".join(" ".join(_guasto_in_parole(g)) for g in guasti)
    print(json.dumps({"ok": False, "errore": frase, "comando": nome}, ensure_ascii=False))
    print(f"sb-app.py: {frase}", file=sys.stderr)
    return 2


def _sezioni_solo_edizione(stato: dict) -> None:
    ""





    righe = getattr(P, "SEZIONI_SOLO_EDIZIONE", None) or {}
    parole = stato.get("parole_app")
    if not righe or not isinstance(parole, dict):
        return
    parole.setdefault("sezioni_solo", dict(righe))
    sezioni = parole.get("sezioni")
    if not isinstance(sezioni, dict):
        return
    for chiave, riga in righe.items():
        voce = sezioni.get(chiave)
        if not isinstance(voce, dict) or not isinstance(voce.get("aiuto"), str):
            continue
        if not voce["aiuto"].endswith(riga):
            voce["aiuto"] = f"{voce['aiuto']}\n{riga}" if voce["aiuto"] else riga


def quota_della_catena_unica(
    adesso: datetime | None = None, ogni_riga: Callable[[dict], None] | None = None
) -> dict:
    ""




    fai = _estensioni().funzioni.get("quota_della_catena")
    if fai is None:
        return {}
    return fai(adesso, tuple(p.id for p in XPR.CATENA if p.coi_modelli), ogni_riga)


def _nome_della_fase(fid: str) -> str:
    ""
    return next((f["nome"] for f in P.FASI if f.get("id") == fid), fid)


def _quanti_fermati(stadio: str) -> int:
    ""

    dipendenti = getattr(XPR, "dipendenti", None)
    if not callable(dipendenti):
        return 0
    try:
        fuori = set(_step_del_run()["fuori"])
        return sum(1 for d in dipendenti(stadio) if d not in fuori)
    except KeyError:
        return 0


def campi_notifiche(stato: dict) -> dict:
    ""

    out: dict = {}
    try:
        import sb_notifiche as NOT

        out["notifiche"] = NOT.da_mandare(
            stato.get("esito_run"),
            stato.get("avvisi"),
            nome_fase=_nome_della_fase,
            quando=quando,
            voce_errore=_voce_esito,
            fermati=_quanti_fermati,
        )
    except Exception as e:  # noqa: BLE001
        out["notifiche"] = []
        out["notifiche_errore"] = type(e).__name__
    try:
        import sb_notifiche as NOT

        out["modifiche_riga"] = NOT.modifiche_riga(quando=quando)
    except Exception:  # noqa: BLE001
        out["modifiche_riga"] = None
    return out


def notifiche_del_run(run: dict, runs: list[dict], runs_terminale: list[dict]) -> list[dict]:
    ""




    if not run.get("vivo"):
        return []
    giro = _ultimo_giro_l0()
    if not giro:
        return []
    stessa = Path(run.get("cartella") or "/") == Path(giro["cartella"])
    recente = (giro.get("ultimo_segno_s") or 10**9) < 15 * 60
    giro["vivo"] = giro["fine"] is None and (stessa or recente)
    giro.update(_giro_intero(giro, runs))
    cache, _ = _carica_cache()
    tutti = [*runs, *runs_terminale]
    fatti = _esito_run_fatti(giro, tutti, cache)
    if not fatti or fatti.get("run_id") != run.get("run_id"):
        return []
    import sb_notifiche as NOT

    voci = NOT.da_mandare(
        _esito_run(fatti, tutti, None, None),
        None,
        nome_fase=_nome_della_fase,
        quando=quando,
        voce_errore=_voce_esito,
        fermati=_quanti_fermati,
    )
    return [v for v in voci if v.get("tipo") != "fine_run"]


def comando_notifiche(gesto: list[str]) -> dict:
    ""
    import sb_notifiche as NOT

    if not gesto:
        return NOT.dette()
    if gesto[0] == "dette" and len(gesto) == 2:
        try:
            return NOT.segna_dette(gesto[1])
        except ValueError:
            return {"ok": False, "errore": L("json non valido", "invalid JSON")}
    return {
        "ok": False,
        "errore": L("uso: notifiche [dette '<json>']", "usage: notifiche [dette '<json>']"),
    }






def _riga_controllo(scheda: dict, adesso: datetime) -> str:
    ""
    t = scheda.get("ultima_lettura")
    if not t:


        return P.CONTROLLI["spenti" if scheda.get("stato") == "spento" else "riga_mai"]
    quando = datetime.strptime(t, "%Y-%m-%dT%H:%M:%S")
    n = int(scheda.get("nuovi") or 0) if scheda.get("nota") == "nuovi" else 0

    coda = "niente" if not n else "del_nuovo"
    if quando.date() == adesso.date():
        return P.CONTROLLI[f"riga_{coda}"].format(ora=f"{quando:%H:%M}", n=n)
    data = f"{quando.day} {P.MESI[quando.month - 1]} {quando:%H:%M}"
    return P.CONTROLLI[f"riga_giorno_{coda}"].format(data=data, n=n)


def _ora_controllo(t: str | None, adesso: datetime) -> str | None:
    ""
    try:
        quando = datetime.strptime(t or "", "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None
    if quando.date() == adesso.date():
        return f"{quando:%H:%M}"
    return f"{quando.day} {P.MESI[quando.month - 1]} {quando:%H:%M}"


def _dettaglio_controllo(scheda: dict, adesso: datetime) -> dict:
    ""

    spento = scheda.get("stato") == "spento"
    ultimo = (
        _ora_controllo(scheda.get("ultima_lettura"), adesso)
        or P.CONTROLLI["spenti" if spento else "riga_mai"]
    )
    prossimo = (
        P.CONTROLLI["spenti"]
        if spento
        else _ora_controllo(
            max(scheda.get("prossimo") or "", adesso.strftime("%Y-%m-%dT%H:%M:%S")), adesso
        )
    )
    coppie = [{"etichetta": P.CONTROLLI["ultimo"], "valore": ultimo}]
    if prossimo:
        coppie.append({"etichetta": P.CONTROLLI["prossimo"], "valore": prossimo})
    s = sorgenti.SORGENTI.get(scheda.get("fonte") or "")
    legge = bool(s and s.controllo and getattr(s.controllo, "leggi_dopo", False))
    return {"dettaglio": coppie, "fin_dove": P.CONTROLLI["letti"] if legge else ""}


def controlli_per_stato(fo: list[dict], adesso: datetime | None = None) -> dict:
    ""

    from controlli import giro as CGI
    from controlli import stato as CST

    adesso = adesso or datetime.now()
    imp = IMP.leggi()["controlli"]
    schede = []
    for sid in sorgenti.con_controllo():
        s = CST.scheda(sid, imp, adesso)
        s["riga"] = _riga_controllo(s, adesso)
        if s.get("stato") != "non esiste":
            s.update(_dettaglio_controllo(s, adesso))
        s["parola_stato"] = P.CONTROLLI.get(f"stato_{s['stato']}", "")
        s["parola_nota"] = P.CONTROLLI.get(f"nota_{s.get('nota')}", "") if s.get("nota") else ""
        schede.append(s)
    sveglia = CST.sveglia(schede, imp, adesso)
    per_id = {s["fonte"]: s for s in schede}
    for f in fo:
        f["controllo"] = per_id.get(f.get("id"))


    import sb_lingua

    gemelli = (
        {r["chiave"]: r for r in IMP.descrivi("controlli", tutte=True)}
        if sb_lingua.inglese()
        else {}
    )
    impostazioni = [
        {
            **r,
            "nome": P.CONTROLLI_SOGLIE.get(r["chiave"], r["nome"]),
            **(
                {
                    "spiegazione": gemelli[r["chiave"]].get("spiegazione_en") or r["spiegazione"],
                    "unita": gemelli[r["chiave"]].get("unita_en") or r["unita"],
                }
                if r["chiave"] in gemelli
                else {}
            ),
        }
        for r in IMP.descrivi("controlli")
    ]


    conto = _conto_fonti(fo)
    sottotitolo = P.PAGINE_DATI["fonti_sottotitolo"].format(
        ok=conto["aggiornate"], n=conto["automatiche"], m=conto["a_mano"], tutte=len(fo)
    )
    prossimi = sorted(s["prossimo"] for s in schede if s.get("prossimo"))
    if imp.get("acceso") and prossimi:

        sottotitolo += ", " + P.CONTROLLI["coda_accesi"].format(
            ora=max(prossimi[0], adesso.strftime("%Y-%m-%dT%H:%M:%S"))[11:16]
        )
    return {
        "controlli": {
            "acceso": bool(imp.get("acceso")),
            "sveglia": sveglia,
            "fonti": schede,
            "impostazioni": impostazioni,
            "parole": dict(P.CONTROLLI),
        },
        "scarichi_controlli": CGI.ultimi_giri(),
        "fonti_pagina": {"titolo": P.FONTI_PAGINA["titolo"], "sottotitolo": sottotitolo},
    }


def cmd_controlli(gesto: list[str]) -> dict:
    ""
    from controlli import giro as CGI

    g = gesto[0] if gesto else "stato"
    if g in ("accendi", "spegni"):
        return cmd_imposta("controlli", "acceso", "true" if g == "accendi" else "false")
    if g == "giro":
        una = gesto[1] if len(gesto) > 1 else None
        if not IMP.leggi()["controlli"].get("acceso"):
            return {"ok": False, "errore": P.CONTROLLI["spenti"]}
        return CGI.lancia(una=una)
    if g == "stato":
        return {"ok": True, **controlli_per_stato(fonti_per_controlli())}
    return {"ok": False, "errore": L(f"Non conosco «{g}».", f"I don't know «{g}».")}


def fonti_per_controlli() -> list[dict]:
    ""
    return [{"id": sid} for sid in sorgenti.SORGENTI]


def _stima_del_run() -> dict | None:
    ""
    try:
        dati = json.loads(_file_stima().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    run = dati.get("run") if isinstance(dati, dict) else None
    return run if isinstance(run, dict) else None


def _pagina_run_campo(stato: dict, av: dict | None, durate: dict[str, float]) -> dict:
    ""


    import sb_pagina_run as SPR

    doppia = (IMP.leggi().get("run") or {}).get("doppia_conferma", True)
    dipendenti = getattr(XPR, "dipendenti", None)
    return SPR.pagina_run(
        stato,
        av=av,
        durate=durate,
        fase_di=_fase_dello_stadio(),
        nome_di={p.id: p.nome for p in XPR.CATENA},
        durata=durata,
        stima=_stima_per_la_pagina_run(
            _STIMA_GREZZA_DEL_FOGLIO["run"]
            if "run" in _STIMA_GREZZA_DEL_FOGLIO
            else _stima_del_run()
        ),
        doppia_conferma=bool(doppia),
        dipendenti=dipendenti if callable(dipendenti) else None,
    )


def _stima_per_la_pagina_run(run: dict | None) -> dict | None:
    ""



    if not isinstance(run, dict):
        return None
    nomi = {f["id"]: f for f in P.FASI}
    fasi = [
        {
            **f,
            "nome": f.get("nome") or (nomi.get(f.get("id")) or {}).get("nome", ""),
            "etichetta": f.get("etichetta") or (nomi.get(f.get("id")) or {}).get("etichetta", ""),

            "s": None
            if not f.get("s") and f.get("senza_misura") and not f.get("misure_min")
            else f.get("s"),
        }
        for f in run.get("fasi") or []
        if isinstance(f, dict)
    ]
    modelli = run.get("modelli")
    if isinstance(modelli, dict) and modelli:
        modelli = {
            **modelli,
            "quota_pct_min": modelli.get("quota_pct_min", modelli.get("punti_min")),
            "quota_pct_max": modelli.get("quota_pct_max", modelli.get("punti_max")),
        }
    return {**run, "fasi": fasi, "modelli": modelli}


def cmd_coda_passi(run_id: str) -> dict:
    ""

    import sb_pagina_run as SPR

    run = next((r for r in [*_runs(), *_runs_da_terminale()] if r["run_id"] == run_id), None)
    if run is None:
        return {"ok": False, "errore": L(f"run sconosciuto: {run_id}", f"unknown run: {run_id}")}
    return {"ok": True, "run_id": run_id, "passi": SPR.code_dei_passi(avanzamento(run))}


def _coda_della_testa(stato: dict) -> None:
    ""


    import sb_pagina_run as SPR

    avvisi = stato.get("avvisi")
    if not isinstance(avvisi, dict) or "testa_conto" not in avvisi:
        return
    coda = SPR.coda_di_testa(SPR.stato_del_run(stato), stato.get("esito_run"))
    if coda is not None:
        avvisi["testa_coda"] = coda


def _s2_parole_pagine_dati(stato: dict) -> None:
    ""



    parole = stato.get("parole_app")
    if isinstance(parole, dict):
        parole["pagine_dati"] = dict(P.PAGINE_DATI)


        coi = [p for p in XPR.CATENA if p.coi_modelli]
        dentro = [p for p in coi if not getattr(p, "fuori_dal_regime", "")]
        if len(dentro) < len(coi) and "tessera_modelli_aiuto_fuori" in P.PAGINE_DATI:

            t = P.PAGINE_DATI
            n, d = len(coi), len(dentro)
            if n == 1:
                chi_gira = t["tessera_modelli_solo_fuori"]
            elif d == 0:
                chi_gira = t["tessera_modelli_nessuno"]
            else:
                fuori = n - d
                chi_gira = " ".join(
                    (
                        t["tessera_modelli_dentro_1"]
                        if d == 1
                        else t["tessera_modelli_dentro_n"].replace("{dentro}", str(d)),
                        t["tessera_modelli_fuori_1"]
                        if fuori == 1
                        else t["tessera_modelli_fuori_n"].replace("{fuori}", str(fuori)),
                    )
                )
            modello = t[
                "tessera_modelli_aiuto_fuori_1" if n == 1 else "tessera_modelli_aiuto_fuori"
            ]
            parole["pagine_dati"]["tessera_modelli_aiuto"] = modello.replace("{n}", str(n)).replace(
                "{chi_gira}", chi_gira
            )


def _pagina_generale(stato: dict) -> dict:
    ""






    G = P.GENERALE
    try:
        import sb_avvisi_fonti as AVF

        data = AVF.data_detta

    except Exception:  # noqa: BLE001
        data = lambda iso: ""  # noqa: E731
    out: dict = {"schema": 1}
    cap = stato.get("capsula") if isinstance(stato.get("capsula"), dict) else {}
    esito = stato.get("esito_run") if isinstance(stato.get("esito_run"), dict) else {}
    righe = esito.get("righe") if isinstance(esito.get("righe"), dict) else {}
    if cap.get("frase"):
        azione = cap.get("azione") if isinstance(cap.get("azione"), dict) else {}
        out["ultimo_run"] = {
            "titolo": cap["frase"],
            "testo": " ".join(
                str(righe[k]).strip() for k in ("successo", "manca", "da_fare") if righe.get(k)
            ),
            "salute": cap.get("salute") or "neutra",
            "simbolo": cap.get("simbolo") or "",

            "azione": {
                "tipo": "apri_run",
                "arg": str(azione.get("arg") or ""),
                "etichetta": G["apri_run"],
            },
        }
    avvisi = stato.get("avvisi")
    if not isinstance(avvisi, dict):
        out["muto"] = G["muto"]
        return out
    passati = {}
    for p in avvisi.get("passati") or []:
        if not isinstance(p, dict) or not p.get("id"):
            continue
        inizio, fine = data(p.get("primo_visto") or p.get("serie")), data(p.get("chiuso_il"))
        testo = G["passato"].format(inizio=inizio, fine=fine) if inizio and fine else ""
        if p.get("era_nascosto"):
            testo = " ".join(x for x in (testo, G["era_nascosto"]) if x)
        passati[p["id"]] = testo
    nascosti = {}
    for v in avvisi.get("voci") or []:
        if isinstance(v, dict) and v.get("id") and v.get("stato") == "nascosto":
            quando = data(v.get("nascosto_il"))
            nascosti[v["id"]] = G["nascosto_il"].format(data=quando) if quando else ""
    out["passati"] = passati
    out["nascosti"] = nascosti
    return out


def _aggiungi_generale(stato: dict) -> None:
    ""

    try:
        if "pagina_generale" not in stato:
            stato["pagina_generale"] = _pagina_generale(stato)

    except Exception as e:  # noqa: BLE001
        stato["pagina_generale_errore"] = type(e).__name__
    try:
        parole = stato.setdefault("parole_app", {})
        if isinstance(parole, dict) and "generale" not in parole:
            parole["generale"] = dict(P.GENERALE)
    except Exception as e:  # noqa: BLE001
        stato["pagina_generale_errore"] = type(e).__name__


def _n1_parole_app(stato: dict) -> None:
    ""

    parole = stato.setdefault("parole_app", {})
    if isinstance(parole, dict) and "app" not in parole:
        parole["app"] = dict(P.APP)


    if isinstance(parole, dict) and "sezioni" not in parole:
        parole["sezioni"] = {k: dict(v) for k, v in P.SEZIONI.items()}


    if isinstance(parole, dict) and "edizione" not in parole:
        parole["edizione"] = dict(P.EDIZIONE)


def cmd_stato(fresco: bool = False) -> dict:
    t0 = time.perf_counter()
    cache, prima = _carica_cache()
    idx = _indice(cache)
    in_corso = _processi_pipeline()
    eta = _eta_tutte(cache, in_corso, fresco)
    for sid in DATO_VERO:
        if (vero := _dato_vero(sid)) is not None:
            eta[sid] = vero

    wa = whatsapp_import(XPR._l0_dir("whatsapp"), cache=cache)
    eta = {**eta, "whatsapp": wa["eta"]}
    impronta = _impronta(cache, fresco)



    chiavi = _chiavi()

    registro = _righe_registro(cache)
    _salva_cache(cache, prima)

    runs = _runs()
    run_app = next((r for r in reversed(runs) if r["vivo"]), None)
    av = avanzamento(run_app) if run_app else None
    giro = _ultimo_giro_l0()
    giro_app = bool(
        run_app and giro and Path(run_app.get("cartella") or "/") == Path(giro["cartella"])
    )
    if giro:
        recente = (giro.get("ultimo_segno_s") or 10**9) < 15 * 60
        giro["vivo"] = giro["fine"] is None and (giro_app or bool(in_corso) or recente)
        giro.update(_giro_intero(giro, runs))


    runs_terminale = _runs_da_terminale()
    esito_errore = None
    try:
        prima_esito = json.dumps(cache, ensure_ascii=False)
        fatti_esito = _esito_run_fatti(giro, [*runs, *runs_terminale], cache)
        _salva_cache(cache, prima_esito)
    except Exception as e:  # noqa: BLE001
        fatti_esito, esito_errore = None, type(e).__name__

    def nome_testa(r: dict) -> str:
        ""

        return _nome_come_la_testa(r, fatti_esito, [*runs, *runs_terminale])

    in_scarico: set[str] = set()
    correnti: dict[str, str] = {}
    if av and av.get("tipo") == "giro":
        if av.get("corrente"):
            in_scarico.add(av["corrente"]["id"])
        dentro = (av.get("dentro") or [None])[0]
        if dentro:
            correnti = {p["id"]: p["stato"] for p in dentro["passi"]}
        else:
            correnti = {"l0_download": "in_corso"}
    elif av:
        correnti = {p["id"]: p["stato"] for p in av["passi"]}
    elif giro and giro["vivo"] and giro.get("passo_in_corso"):
        in_scarico.add(giro["passo_in_corso"])
    scarichi = _scarichi_soli()
    sole = {d["sorgente"] for d in scarichi if d["vivo"]}
    in_scarico |= {p.nome for p in L0R.PIANO if p.sorgente in sole}

    fo = fonti(idx, eta, in_scarico, wa)
    for f in fo:
        f["aiuto"] = _aiuto_fonte(f)

    soglia_ore = IMP.leggi()["lettura"]["ore_attesa"]
    st = stadi(idx, giro, fo, correnti, (cache.get("eta") or {}).get("spesa"), soglia_ore)
    try:
        _esito_nello_scarico(st, fatti_esito)
    except Exception as e:  # noqa: BLE001
        esito_errore = esito_errore or type(e).__name__
    fa = fasi(st, fo)

    da_fuori = {"attivo": False, "processi": in_corso, "giro": None, "frase": ""}
    if not run_app and (in_corso or (giro and giro["vivo"])):
        da_fuori["attivo"] = True
        if giro and giro["vivo"]:
            da_fuori["giro"] = _leggi_giro(
                Path(giro["cartella"]),
                None,
                giro.get("poi_ingest", True),
                giro.get("finale", "ingest"),
            )
            passo = giro.get("passo_in_corso")
            nome = P.nome_fonte(
                next((p.sorgente for p in L0R.PIANO if p.nome == passo), passo or "")
            )
            segno = giro.get("ultimo_segno_s")
            chi = ((da_fuori["giro"] or {}).get("corrente") or {}).get("al_lavoro")


            da_fuori["frase"] = L(
                f"Adesso {nome or 'lo scarico'}.", f"Now {nome or 'the download'}."
            ) + (
                (
                    L(
                        f" Lavora {chi}, senza righe nuove da {durata(segno)}.",
                        f" Working {chi}, no new lines for {durata(segno)}.",
                    )
                    if chi
                    else L(
                        f" Nessuna riga nuova da {durata(segno)}.",
                        f" No new lines for {durata(segno)}.",
                    )
                )
                if segno is not None and segno > 15 * 60
                else ""
            )
        elif in_corso:
            p = max(in_corso, key=lambda x: _secondi_etime(x["etime"]))
            da_fuori["cosa"] = _nome_script(p["script"])
            da_fuori["frase"] = L(
                f"Adesso {da_fuori['cosa']}, da {durata(_secondi_etime(p['etime']))}.",
                f"Now {da_fuori['cosa']}, for {durata(_secondi_etime(p['etime']))}.",
            )

    occupato_da = None
    if run_app:


        occupato_da = L(
            f"Un run alla volta. Sta già girando {nome_testa(run_app)}.",
            f"One run at a time. {nome_testa(run_app)} is already running.",
        )
    elif da_fuori["attivo"] and da_fuori.get("cosa"):

        occupato_da = L(
            f"Un run alla volta. Sta già girando {da_fuori['cosa']}, partito da un terminale. "
            "I pulsanti tornano attivi quando finisce.",
            f"One run at a time. {da_fuori['cosa'][:1].upper() + da_fuori['cosa'][1:]} is already running, started from a terminal. "
            "The buttons come back when it finishes.",
        )
    elif da_fuori["attivo"]:
        occupato_da = L(
            "Un run alla volta. Sta già girando un run lanciato da un terminale.",
            "One run at a time. A run launched from a terminal is already going.",
        )

    ripresa = ripresa_possibile(runs, giro, occupato_da)
    esito_run = None
    pipeline = None
    try:
        esito_run = _esito_run(fatti_esito, [*runs, *runs_terminale], ripresa, occupato_da)
        if esito_run and giro:
            _allinea_giro(giro, esito_run)
    except Exception as e:  # noqa: BLE001
        esito_run, esito_errore = None, esito_errore or type(e).__name__

    catena_app = _catena_del_run_app(run_app, esito_run)
    try:
        pipeline = _pipeline_dal_motore(st, fa, fo, esito_run)
    except Exception as e:  # noqa: BLE001
        esito_errore = esito_errore or type(e).__name__
    copie = copie_di_sicurezza(registro)
    lavori = lavori_automatici(registro, copie)
    spazio = spazio_disco()
    ver = verdetto(fo, st, runs, occupato_da is not None, spazio, soglia_ore, nome_run=nome_testa)
    da_verificare = riassunto_verifiche()

    guaste_stato: dict = {}
    guaste_dati: dict = {}
    righe, altri = da_sistemare(
        fo,
        st,
        ver,
        runs,
        occupato_da is not None,
        copie,
        spazio,
        soglia_ore,
        da_verificare,
        lavori,
        conta=guaste_stato,
        nome_run=nome_testa,
    )
    try:
        pressione = CTL.pressure()
        memoria = {"livello": getattr(pressione, "level", None) or str(pressione)}
        if isinstance(getattr(pressione, "seg_ratio", None), int | float):

            memoria["pressione_pct"] = round(pressione.seg_ratio * 100)


        import sbk_resources as _SR

        memoria["soglia_ok_pct"] = round(_SR.SEG_OK * 100)
        memoria["soglia_rischio_pct"] = round(_SR.SEG_WARN * 100)
    except Exception as e:  # noqa: BLE001
        memoria = {
            "livello": L(f"non misurata ({type(e).__name__})", f"not measured ({type(e).__name__})")
        }
    try:
        disco = shutil.disk_usage(DATA_ROOT)

        memoria["disco_libero_gb"] = round(disco.free / 1e9)
        memoria["disco_totale_gb"] = round(disco.total / 1e9)
    except OSError:
        pass
    durate_tipiche = idx.durate_tipiche()
    if av is not None:
        av["previsione"] = previsione(av, durate_tipiche, inizio=run_app.get("inizio"))
    if da_fuori.get("giro"):
        da_fuori["giro"]["previsione"] = previsione(da_fuori["giro"], durate_tipiche)
    stato = {
        "contratto": CONTRATTO,
        "impronta": impronta,
        "generato": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "verdetto": ver,
        "da_sistemare": righe,
        "altri_da_sistemare": altri,
        "fasi": fa,
        "stadi": st,
        "fonti": fo,
        "gruppi_fonti": list(P.GRUPPI_FONTI),
        "run_app": {
            **run_app,
            "nome": _nome_run(run_app),
            "avanzamento": av,
            "riga": _riga_avanzamento(av),

            "comandi": comandi_del_run(run_app, av),


            "catena": catena_app,

            **_tessera_del_run_app(run_app),
        }
        if run_app
        else None,
        "da_fuori": da_fuori,
        "ultimo_full_run": giro,

        "capsula": _capsula(giro, esito_run),

        "completa": P.COMPLETA,



        "codice_cambiato": _cambi_del_run_app(run_app)
        if run_app
        else (
            cambi_durante(_inizio_del_tentativo(giro), "terminale", _codice_del_giro(giro))
            if da_fuori["attivo"]
            else None
        ),

        "vocabolario": P.VOCABOLARIO,
        "guida": P.GUIDA,

        "runs": _runs_a_vista([*runs, *runs_terminale], esito_run),
        "azioni": azioni(occupato_da, giro),
        "sonno": sonno_e_corrente(),
        "memoria": memoria,
        "chiavi": chiavi,

        "scarichi_soli": scarichi,
        "da_sola": _da_sola_tutte(in_corso, run_app, scarichi),

        "stima": cmd_stima(solo_ultima=True).get("stima"),

        "fuori_stima": fuori_dalla_stima(),

        "copie": copie,

        "lavori": lavori,
        "disco": spazio,

        "ripresa": ripresa,


        "modelli_al_giro_dopo": ripresa is None and modelli_al_giro_dopo(runs),

        **({"lotti_in_sospeso": lotti_in_sospeso(eta)} if _A_LOTTI else {}),

        "verifiche": da_verificare,

        "esito_run": esito_run,

        "pipeline": pipeline,
    }
    if esito_errore:
        stato["esito_run_errore"] = esito_errore


    try:
        import sb_avvisi_fonti as AVF

        campi = AVF.campi_stato(
            {
                "lavori": lavori,
                "copie": copie,
                "disco": spazio,
                "runs": runs,
                "esito_run": esito_run,
                "verdetto": ver,

                "nome_run": nome_testa,

                "abbonamenti": _abbonamenti_claude,

                "crediti_uso": crediti_d_uso(),


                "dati_da_sistemare": lambda: da_sistemare(
                    fo,
                    st,
                    ver,
                    runs,
                    occupato_da is not None,
                    None,
                    None,
                    soglia_ore,
                    da_verificare,
                    None,
                    conta=guaste_dati,
                    nome_run=nome_testa,
                ),
            }
        )
        stato.update({k: v for k, v in (campi or {}).items() if k not in stato})
    except Exception as e:  # noqa: BLE001
        if not isinstance(e, ImportError):
            stato["avvisi_errore"] = type(e).__name__




    try:
        dati = stato.get("dati_da_sistemare")
        if isinstance(dati, dict):
            dati = dati.get("valore")
        stato["conti_trust"] = conti_trust(
            stato,
            (guaste_dati if isinstance(dati, list) else guaste_stato).get("guaste"),
        )
    except Exception as e:  # noqa: BLE001
        stato["conti_trust_errore"] = type(e).__name__
    try:
        k1_campi(stato)

    except Exception as e:  # noqa: BLE001
        stato["k1_errore"] = type(e).__name__


    try:
        _k3_campi_dello_stato(stato)
    except Exception as e:  # noqa: BLE001
        stato["da_fuori_errore"] = type(e).__name__



    try:
        _voci_del_run(stato["azioni"])
        if av is not None or da_fuori.get("giro"):

            durate_k4 = {
                **durate_tipiche,
                **SR.durate_per_previsione(),
                **_durate_dei_modelli_dal_foglio(),
            }
            if av is not None:
                av["previsione"] = previsione(av, durate_k4, inizio=run_app.get("inizio"))
            if da_fuori.get("giro"):
                da_fuori["giro"]["previsione"] = previsione(da_fuori["giro"], durate_k4)
    except Exception as e:  # noqa: BLE001
        stato["run_errore"] = type(e).__name__




    _campi_delle_estensioni(stato)


    stato.update(campi_notifiche(stato))


    try:
        stato.update({k: v for k, v in controlli_per_stato(fo).items() if k not in stato})
    except Exception as e:  # noqa: BLE001
        stato["controlli_errore"] = type(e).__name__

    try:
        if "pagina_run" not in stato:
            stato["pagina_run"] = _pagina_run_campo(stato, av, durate_tipiche)
    except Exception as e:  # noqa: BLE001

        stato["pagina_run_errore"] = type(e).__name__



    try:
        _coda_della_testa(stato)

    except Exception as e:  # noqa: BLE001
        stato["testa_coda_errore"] = type(e).__name__

    try:
        _s2_parole_pagine_dati(stato)

    except Exception:  # noqa: BLE001
        pass


    _aggiungi_generale(stato)

    try:
        _n1_parole_app(stato)

    except Exception:  # noqa: BLE001
        pass



    try:
        _sezioni_solo_edizione(stato)
    except Exception as e:  # noqa: BLE001
        stato["sezioni_solo_errore"] = type(e).__name__




    try:
        campo = stato.get("abbonamenti")
        if not isinstance(campo, dict):
            campo = stato["abbonamenti"] = {}
        campo["conto_modelli"] = _conto_modelli()

    except Exception as e:  # noqa: BLE001
        stato["abbonamenti_errore"] = type(e).__name__




    try:
        stato["ripartenza"] = ripartenza_abbonamento(giro, occupato_da)
    except Exception as e:  # noqa: BLE001
        stato["ripartenza_errore"] = type(e).__name__



    try:
        notte = stanotte()
        if notte is not None:
            stato["stanotte"] = notte
    except Exception as e:  # noqa: BLE001
        stato["stanotte_errore"] = type(e).__name__


    stato["tempo_ms"] = round((time.perf_counter() - t0) * 1000)





    try:
        _campi_rinviati(stato)
        saltati = _personali_saltati()
        if saltati:
            stato["personali_saltati"] = saltati
    except Exception as e:  # noqa: BLE001
        stato["personali_saltati_errore"] = type(e).__name__
    return stato



FILE_RIPARTENZA = SYSTEM / "ripartenza-abbonamento.json"


def _abbonamento_libero(stadio: str) -> bool:
    ""

    import xs_abbonamento

    return bool(xs_abbonamento.disponibile(xs_abbonamento.MODELLO, stadio=stadio))


def cmd_riparti_a_mano(arg: str) -> dict:
    ""









    if not arg:
        return {
            "ok": False,
            "errore": L(
                "Serve la cartella del run da cui ripartire.",
                "The folder of the run to restart from is needed.",
            ),
        }
    cartella = Path(arg).expanduser().resolve()
    if not (cartella / "esiti.tsv").exists():
        return {
            "ok": False,
            "errore": L(
                "Non trovo il diario del run da cui ripartire.",
                "Can't find the log of the run to restart from.",
            ),
        }
    attesa = RIPRESA.stadi_in_attesa(cartella)
    if not attesa:
        return {
            "ok": False,
            "errore": L(
                "In quel run nessuno step aspettava un abbonamento.",
                "In that run no step was waiting for a subscription.",
            ),
        }
    if not _abbonamento_libero(attesa[0]):
        return {
            "ok": False,
            "errore": L(
                "Adesso non c'è un abbonamento da prestare a quello step.",
                "Right now there is no subscription to lend to that step.",
            ),
        }
    out = cmd_lancia("riparti_abbonamento", str(cartella))

    if out.get("ok") and os.environ.get("SB_RIPARTENZA_SECCA") != "1":
        RIPRESA.segna_lancio_a_mano(
            FILE_RIPARTENZA, out.get("cartella"), out.get("run_id"), attesa, da=cartella
        )
    return out


def ripartenza_abbonamento(giro: dict | None, occupato_da: str | None) -> dict:
    ""




    origine = fine = None
    if (
        giro
        and giro.get("fine")
        and not giro.get("vivo")
        and not giro.get("fermato")
        and giro.get("finale") == "tutto"
    ):
        origine, fine = Path(giro["cartella"]), giro["fine"]
    secca = os.environ.get("SB_RIPARTENZA_SECCA") == "1"

    def libero(stadio: str) -> bool:
        return _abbonamento_libero(stadio)

    def memoria_ok() -> bool:
        import sbk_resources as _SR

        return _SR.pressure().seg_ratio < _SR.SEG_ADMIT_MAX

    def lancia(o: Path) -> dict:
        if secca:
            return {"ok": False, "errore": "a secco"}
        return cmd_lancia("riparti_abbonamento", str(o))

    return RIPRESA.guarda_ripartenza(
        acceso=bool(IMP.leggi()["run"]["riparti_con_abbonamento"]),
        origine=origine,
        fine_origine=fine,
        run_vivo=occupato_da is not None,
        file_stato=None if secca else FILE_RIPARTENZA,
        libero=libero,
        memoria_ok=memoria_ok,
        lancia=lancia,
        chi_ha_fermato=_chi_ha_fermato_il_lancio,
    )


def _chi_ha_fermato_il_lancio(run_id: str | None) -> str:
    ""


    riga: dict = {}
    if run_id and RUNS.exists():
        for testo in RUNS.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(testo)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("run_id") == run_id:
                riga.update(d)
    return _chi_della_riga(riga)













ETICHETTA_NOTTE = "full-run-notte"


NOTTE_FINESTRA_MIN = 120
NOTTE_TOLLERANZA_MIN = 15

NOTTE_RUN_RECENTE_S = 6 * 3600

NOTTE_FERMO_S = 30 * 60

NOTTE_RIPROVA = ("occupato", "mac_in_uso", "memoria", "batteria", "lancio", "registro")

NOTTE_SERVIZIO = "com.sbk.full-run-di-notte"


NOTTE_MOTIVI_NORMALI = ("domenica", "run_recente")


def _notte_dir() -> Path:
    ""
    return SYSTEM / "notte"


def _minuti_dalle(adesso: datetime, dalle: int) -> int:
    return adesso.hour * 60 + adesso.minute - dalle * 60


def notte_fuori_orario(adesso: datetime, dalle: int) -> str | None:
    ""
    m = _minuti_dalle(adesso, dalle)
    if m < 0:
        return "prima"
    if m > NOTTE_FINESTRA_MIN + NOTTE_TOLLERANZA_MIN:
        return "dopo"
    return None


def notte_ultimo_passaggio(adesso: datetime, dalle: int) -> bool:
    ""
    return _minuti_dalle(adesso, dalle) >= NOTTE_FINESTRA_MIN


def notte_gia_registrata(notti: list[dict], notte: str) -> dict | None:
    ""
    return next((n for n in reversed(notti) if n.get("notte") == notte), None)


def _data_locale(testo) -> datetime | None:
    ""
    try:
        t = datetime.fromisoformat(str(testo))
    except (TypeError, ValueError):
        return None
    return t.astimezone().replace(tzinfo=None) if t.tzinfo else t


def notte_run_recente(righe: list[dict], adesso: datetime) -> dict | None:
    ""


    for r in reversed(righe):
        comando = str(r.get("comando") or "")
        if "sb-full.py" not in comando or "--solo-scarico" in comando:
            continue
        if "--dopo-abbonamento" in comando:
            continue
        t = _data_locale(r.get("fine") or r.get("inizio"))
        if t is not None and 0 <= (adesso - t).total_seconds() < NOTTE_RUN_RECENTE_S:
            return r
    return None


def notte_domenica(adesso: datetime) -> bool:
    ""


    return adesso.weekday() == 6


def notte_occupato(chi: list[str]) -> bool:
    ""

    return bool(chi)


def notte_mac_in_uso(fermo_s: float | None) -> bool:
    ""

    return fermo_s is not None and fermo_s < NOTTE_FERMO_S


def notte_memoria(seg: float | None, soglia: float) -> bool:
    ""

    return seg is None or seg >= soglia


def notte_batteria(in_corrente: bool | None) -> bool:
    ""
    return in_corrente is False


def _notte_chi_gira() -> list[str]:
    ""

    chi: list[str] = []
    locks = DATA_ROOT / ".locks"
    if (
        _lock_tenuto(LOCK_RUN)
        or any(_lock_tenuto(locks / f"{n}.lock") for n in LOCKS_PIPELINE)
        or _lock_tenuto(CORSIE.LOCK_RILETTURA)
    ):
        chi.append("run")
    else:
        try:
            if _occupato_da_fuori():
                chi.append("run")
        except Exception:  # noqa: BLE001 -- without the process list the locks stay
            pass
    controlli = Path(os.environ.get("SBK_CONTROLLI_LOCK") or locks / "controlli.lock")
    if _lock_tenuto(controlli):
        chi.append("controlli")

    if _lock_tenuto(locks / "sb-backup.lock"):
        chi.append("backup")
    return chi


def _notte_fermo_s() -> float | None:
    ""
    try:
        testo = subprocess.run(
            ["ioreg", "-c", "IOHIDSystem", "-d", "4", "-r"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    m = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', testo)
    return int(m.group(1)) / 1e9 if m else None


def _notte_pressione() -> tuple[float | None, float]:
    ""
    import sbk_resources as _SR

    try:
        return _SR.pressure().seg_ratio, _SR.SEG_ADMIT_MAX
    except Exception:  # noqa: BLE001
        return None, _SR.SEG_ADMIT_MAX


def _notte_in_corrente() -> bool | None:
    ""
    try:
        b = subprocess.run(
            ["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    if "AC Power" in b:
        return True
    if "Battery Power" in b:
        return False
    return None


def _notte_righe_runs() -> list[dict] | None:
    ""



    per_id: dict[str, dict] = {}
    try:
        testo_intero = RUNS.read_text(encoding="utf-8", errors="replace") if RUNS.exists() else ""
    except OSError:
        return None
    if testo_intero:
        for testo in testo_intero.splitlines():
            try:
                d = json.loads(testo)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("run_id"):
                per_id.setdefault(d["run_id"], {}).update(d)
    return sorted((d for d in per_id.values() if d.get("inizio")), key=lambda d: str(d["inizio"]))


def _notte_leggi_notti() -> list[dict]:
    f = _notte_dir() / "notti.jsonl"
    out: list[dict] = []
    if f.exists():
        for testo in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                d = json.loads(testo)
            except ValueError:
                continue
            if isinstance(d, dict):
                out.append(d)
    return out


def _notte_leggi_stato() -> dict | None:
    try:
        d = json.loads((_notte_dir() / "stato.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def decidi_notte(
    adesso: datetime,
    *,
    acceso: Callable[[], bool],
    dalle: Callable[[], int],
    notti: Callable[[], list[dict]],
    runs: Callable[[], list[dict] | None],
    chi_gira: Callable[[], list[str]],
    fermo_s: Callable[[], float | None],
    pressione: Callable[[], tuple[float | None, float]],
    in_corrente: Callable[[], bool | None],
    stato_prima: Callable[[], dict | None],
    lancia: Callable[[], dict],
) -> dict:
    ""





    if not acceso():
        return {"esito": "spento", "motivo": "spento"}
    d = dalle()
    notte = adesso.date().isoformat()
    quando = adesso.isoformat(timespec="seconds")
    fuori = notte_fuori_orario(adesso, d)
    if fuori:
        out = {"esito": "fuori_orario", "motivo": "fuori_orario", "notte": notte, "quando": quando}
        if fuori == "dopo" and notte_gia_registrata(notti(), notte) is None:


            prima = stato_prima() or {}
            motivo = (
                prima.get("motivo")
                if prima.get("notte") == notte and prima.get("esito") == "riprova"
                else "nessun_passaggio"
            )
            out["riga"] = {
                "notte": notte,
                "quando": quando,
                "esito": "non_partito",
                "motivo": motivo,
            }
            if motivo == "occupato" and prima.get("chi"):
                out["riga"]["chi"] = prima["chi"]
        return out
    gia = notte_gia_registrata(notti(), notte)
    if gia is not None:
        return {"esito": "gia_fatto", "motivo": "gia_fatto", "notte": notte, "quando": quando}

    def chiudi(motivo: str, **in_piu) -> dict:
        riga = {
            "notte": notte,
            "quando": quando,
            "esito": "non_partito",
            "motivo": motivo,
            **in_piu,
        }
        return {**riga, "riga": riga}

    def riprova(motivo: str, **in_piu) -> dict:
        if notte_ultimo_passaggio(adesso, d):
            return chiudi(motivo, **in_piu)
        return {"esito": "riprova", "motivo": motivo, "notte": notte, "quando": quando, **in_piu}

    righe_runs = runs()
    recente = notte_run_recente(righe_runs, adesso) if righe_runs is not None else None
    if recente is not None:
        return chiudi("run_recente", run_id=recente.get("run_id"))
    if notte_domenica(adesso):
        return chiudi("domenica")
    if righe_runs is None:


        return riprova("registro")
    chi = chi_gira()
    if notte_occupato(chi):
        return riprova("occupato", chi=chi)
    if notte_mac_in_uso(fermo_s()):
        return riprova("mac_in_uso")
    seg, soglia = pressione()
    if notte_memoria(seg, soglia):
        return riprova("memoria", seg=seg)
    if notte_batteria(in_corrente()):
        return riprova("batteria")
    try:
        out = lancia() or {}
    except Exception as e:  # noqa: BLE001 -- (correction KD, D-S3) a launch that falls over is a launch that did not succeed
        return riprova("lancio", errore=type(e).__name__)
    if out.get("a_secco"):
        return {"esito": "partirebbe", "motivo": "", "notte": notte, "quando": quando}
    if not out.get("ok"):
        return riprova("lancio", errore=str(out.get("errore") or "")[:200])
    riga = {
        "notte": notte,
        "quando": quando,
        "esito": "partito",
        "motivo": "",
        "run_id": out.get("run_id"),
        "cartella": out.get("cartella"),
        "inizio": out.get("inizio"),
    }
    return {**riga, "riga": riga}


def _frase_notte_motivo(motivo: str, chi: list[str] | None = None) -> str:
    ""
    t = P.NOTTE
    frase = t.get(f"motivo_{motivo}", "")
    if motivo == "occupato":
        nomi = [t.get(f"chi_{c}", c) for c in (chi or [])] or [t["chi_run"]]
        frase = frase.format(chi=", ".join(nomi))
    return frase


def cmd_notte(adesso: datetime | None = None) -> dict:
    ""
    adesso = adesso or datetime.now()
    secca = os.environ.get("SB_NOTTE_SECCA") == "1"

    def lancia() -> dict:
        if secca:
            return {"a_secco": True}
        return cmd_lancia("run_notte", "")

    out = decidi_notte(
        adesso,
        acceso=lambda: bool(IMP.leggi()["run"]["di_notte"]),
        dalle=lambda: int(IMP.leggi()["run"]["notte_dalle"]),
        notti=_notte_leggi_notti,
        runs=_notte_righe_runs,
        chi_gira=_notte_chi_gira,
        fermo_s=_notte_fermo_s,
        pressione=_notte_pressione,
        in_corrente=_notte_in_corrente,
        stato_prima=_notte_leggi_stato,
        lancia=lancia,
    )
    if out["esito"] == "spento":
        return {"ok": True, **out}
    out["frase"] = _frase_notte_motivo(out.get("motivo") or "", out.get("chi"))
    if secca:
        return {"ok": True, "a_secco": True, **out}
    scrivi_notte(out)
    return {"ok": True, **out}


def scrivi_notte(out: dict) -> None:
    ""





    cartella = _notte_dir()
    riga = out.get("riga")
    if out["esito"] not in ("fuori_orario", "gia_fatto"):
        cartella.mkdir(parents=True, exist_ok=True)
        stato = {k: v for k, v in out.items() if k != "riga"}
        import tempfile

        fd, nome = tempfile.mkstemp(prefix="stato.json.", suffix=".tmp", dir=cartella)
        tmp = Path(nome)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(stato, ensure_ascii=False, indent=1))
            tmp.replace(cartella / "stato.json")
        finally:

            tmp.unlink(missing_ok=True)
    if riga:
        cartella.mkdir(parents=True, exist_ok=True)
        with (cartella / "notti.jsonl").open("a+", encoding="utf-8", errors="replace") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            fh.seek(0)
            gia: list[str] = []
            for testo in fh.read().splitlines():
                try:
                    d = json.loads(testo)
                except ValueError:
                    continue
                if isinstance(d, dict) and d.get("notte") == riga.get("notte"):
                    gia.append(str(d.get("esito") or ""))



            if gia and (riga.get("esito") != "partito" or "partito" in gia):
                return
            fh.write(json.dumps(riga, ensure_ascii=False) + "\n")


def _ora_breve(testo) -> str:
    t = _data_locale(testo)
    return f"{t:%H:%M}" if t else ""


def esito_run_notturno(riga_run: dict | None, vivo_id: str | None = None) -> str:
    ""


    if not riga_run:
        return "interrotto"
    if riga_run.get("fine") is None:
        return "in_corso" if vivo_id and riga_run.get("run_id") == vivo_id else "interrotto"
    if riga_run.get("esito") == "non_partito":
        return "non_partito"

    if riga_run.get("esito") == "interrotto":
        return "interrotto"
    if riga_run.get("fermato"):
        return "fermato"
    return "chiuso" if riga_run.get("rc") == 0 else "chiuso_male"


def stanotte(adesso: datetime | None = None) -> dict | None:
    ""

    out = _stanotte(adesso or datetime.now())
    if out is not None:
        out["salute"] = salute_stanotte(out)
    return out


def salute_stanotte(s: dict) -> str:
    ""


    esito = s.get("esito")
    if esito == "partito":
        return {"chiuso": "ok", "fermato": "ok", "in_corso": "in_corso"}.get(
            str(s.get("esito_run")), "attenzione"
        )
    if esito == "aspetta":
        return "in_corso"
    if esito == "non_partito" and s.get("motivo") in NOTTE_MOTIVI_NORMALI:
        return "ok"
    return "attenzione"


def _stanotte(adesso: datetime) -> dict | None:
    soglie = IMP.leggi()["run"]
    acceso = bool(soglie["di_notte"])
    oggi = adesso.date()


    passata = acceso and notte_fuori_orario(adesso, int(soglie["notte_dalle"])) == "dopo"
    recenti = (
        {oggi.isoformat()}
        if passata
        else {oggi.isoformat(), (oggi - timedelta(days=1)).isoformat()}
    )

    per_notte = {n.get("notte"): n for n in _notte_leggi_notti() if n.get("notte") in recenti}
    ultima = per_notte[max(per_notte)] if per_notte else None
    servizio = (Path.home() / "Library" / "LaunchAgents" / f"{NOTTE_SERVIZIO}.plist").exists()
    t = P.NOTTE
    out = {"titolo": t["titolo"], "acceso": acceso, "servizio": servizio}




    stato = _notte_leggi_stato() or {}
    sospesa = (
        stato
        if acceso
        and stato.get("esito") == "riprova"
        and stato.get("notte") in recenti
        and stato.get("notte") not in per_notte
        and (ultima is None or str(stato["notte"]) > str(ultima.get("notte")))
        else None
    )
    if sospesa is not None:
        motivo = _frase_notte_motivo(sospesa.get("motivo") or "", sospesa.get("chi"))
        chiusa = sospesa["notte"] != oggi.isoformat() or (
            notte_fuori_orario(adesso, int(soglie["notte_dalle"])) == "dopo"
        )
        out.update(
            {
                "notte": sospesa["notte"],
                "esito": "non_partito" if chiusa else "aspetta",
                "motivo": sospesa.get("motivo"),
            }
        )
        out["frase"] = (
            t["riga_non_partito"].format(motivo=motivo).strip()
            if chiusa
            else t["riga_aspetta"].format(motivo=motivo)
        )
        return out
    if ultima is not None:
        out.update(
            {
                "notte": ultima.get("notte"),
                "esito": ultima.get("esito"),
                "motivo": ultima.get("motivo"),
            }
        )
        if ultima.get("esito") == "partito":
            riga_run = next(
                (r for r in (_notte_righe_runs() or []) if r.get("run_id") == ultima.get("run_id")),
                None,
            )
            com = esito_run_notturno(riga_run, (_gira_dall_app() or {}).get("run_id"))
            inizio = _ora_breve((riga_run or {}).get("inizio") or ultima.get("inizio"))
            fine = _ora_breve((riga_run or {}).get("fine"))
            chiave = "riga_partito" if com == "in_corso" else f"riga_{com}"
            out.update(
                {"run_id": ultima.get("run_id"), "esito_run": com, "inizio": inizio, "fine": fine}
            )

            out["frase"] = (
                t.get(chiave, t["riga_chiuso_male"])
                .format(inizio=inizio, fine=fine, motivo="")
                .strip()
            )
        else:
            motivo = _frase_notte_motivo(ultima.get("motivo") or "", ultima.get("chi"))
            out["frase"] = t["riga_non_partito"].format(motivo=motivo).strip()
        return out
    if acceso and not servizio:
        out.update({"esito": "manca_servizio", "frase": t["manca_servizio"]})
        return out
    if passata and _notte_attesa(oggi, int(soglie["notte_dalle"])):


        out.update(
            {"notte": oggi.isoformat(), "esito": "non_partito", "motivo": "nessun_passaggio"}
        )
        out["frase"] = (
            t["riga_non_partito"].format(motivo=_frase_notte_motivo("nessun_passaggio")).strip()
        )
        return out
    return None


def _notte_attesa(giorno, dalle: int) -> bool:
    ""


    voce = IMP.traccia().get("run.di_notte") or {}
    quando = _data_locale(voce.get("quando")) if voce.get("valore") is True else None
    return quando is None or quando <= datetime.combine(giorno, datetime.min.time()) + timedelta(
        hours=dalle
    )





CHIAVE_API = "ANTHROPIC_API_KEY"
_RIGA_CHIAVE_API = re.compile(r"\s*(?:export\s+)?ANTHROPIC_API_KEY\s*=\s*(.*?)\s*$")


def _dove_chiave_api(env_file: Path | None = None) -> str | None:
    """Where ANTHROPIC_API_KEY is set: "the environment", ".env", or None. Never returns the value."""
    if os.environ.get(CHIAVE_API):
        return "the environment"
    f = env_file or ROOT / ".env"
    try:
        righe = f.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for r in righe:
        m = _RIGA_CHIAVE_API.match(r)
        if m and m.group(1).strip("\"'"):
            return ".env"
    return None


def _chiavi(env_file: Path | None = None) -> list[dict]:
    """The one key the paid steps use, for the app: its name, where it is set, whether it is there.

    One entry, never a queue: the paid steps use ANTHROPIC_API_KEY from the environment or .env.
    """
    dove = _dove_chiave_api(env_file)
    return [
        {
            "nome": CHIAVE_API,
            "origine": dove,
            "presente": dove is not None,
            "di_turno": True,
            "paga": dove is not None,
            "ultimo_uso": None,
            "errore": None,
            "errore_quando": None,
        }
    ]


def _secondi_etime(etime: str) -> int:
    ""
    giorni, _, resto = etime.rpartition("-")
    parti = [int(x) for x in resto.split(":") if x.isdigit()]
    while len(parti) < 3:
        parti.insert(0, 0)
    h, m, s = parti[-3:]
    return (int(giorni) if giorni.isdigit() else 0) * 86400 + h * 3600 + m * 60 + s


def _comando(
    tipo: str, arg: str, cartella: Path | None = None, consenti_spesa: bool = False
) -> tuple[list[str], str]:
    # SBK pays the steps with the models with the key of whoever installs: every launch that runs them asks for the
    # confirmation of the spend (`--consenti-spesa`), as before T1
    dove = ["--dir", str(cartella)] if cartella else []
    if tipo == "run":
        if not consenti_spesa:
            raise ValueError("The full run spends: your confirmation is required.")
        return [*PY, "tools/secondbrain/sb-full.py", "--modo", "tutto", "--consenti-spesa", *dove], "full-run"
    if tipo == "run_notte":
        if not consenti_spesa:
            raise ValueError("The night full run spends: your confirmation is required.")
        return [
            *PY,
            "tools/secondbrain/sb-full.py",
            "--modo",
            "tutto",
            "--consenti-spesa",
            *dove,
        ], ETICHETTA_NOTTE
    if tipo == "full":

        return [*PY, "tools/secondbrain/sb-full.py", "--modo", "ingest", *dove], "full-run"
    if tipo == "full_completa":
        if not consenti_spesa:
            raise ValueError("The full run complete spends: your confirmation is required.")
        cmd = [*PY, "tools/secondbrain/sb-full.py", "--modo", "tutto", "--consenti-spesa", *dove]
        return cmd, "full-run-completo"
    if tipo == "l0":


        cmd = [*PY, "tools/secondbrain/sb-full.py", "--solo-scarico"]
        if arg:
            if arg not in {p.sorgente for p in L0R.PIANO}:
                raise ValueError(
                    L(
                        f"«{arg}» non e' nel giro L0 (manuale o sconosciuta)",
                        f"«{arg}» is not in the L0 run (manual or unknown)",
                    )
                )
            cmd += ["--solo", arg]
        return [*cmd, *dove], f"l0-{arg or 'tutte'}"
    if tipo == "modo":
        if arg not in MODI:
            raise ValueError(L(f"modo sconosciuto: {arg}", f"unknown mode: {arg}"))

        cmd = [*PY, "tools/cross-source/xs-pipeline-run.py", f"--{arg}"]
        if arg == "tutto":
            if not consenti_spesa:
                raise ValueError("--tutto contains paid stages: your confirmation is required")
            cmd.append("--consenti-spesa")
        return cmd, f"modo-{arg}"
    if tipo == "riprendi":


        vecchio = RIPRESA.leggi_giro(Path(arg), [p.nome for p in L0R.PIANO])
        if not vecchio.trovato:
            raise ValueError(
                L(
                    "Non trovo il diario del run da riprendere.",
                    "Can't find the log of the run to resume.",
                )
            )
        if vecchio.modo is None:
            raise ValueError(
                L(
                    "Quel run scaricava soltanto: si rifà con Scarica le fonti.",
                    "That run only downloaded: redo it with Download the sources.",
                )
            )
        cmd = [*PY, "tools/secondbrain/sb-full.py", "--modo", vecchio.modo]
        if vecchio.modo == "tutto":
            if not consenti_spesa:
                raise ValueError("The run to resume spends money: it needs your confirmation.")
            cmd.append("--consenti-spesa")
        return [*cmd, "--riprendi", str(arg), *dove], "full-run-ripreso"
    if tipo == "riparti_abbonamento":
        if not consenti_spesa:
            raise ValueError("Restarting the paid steps spends: your confirmation is required.")
        cmd = [
            *PY,
            "tools/secondbrain/sb-full.py",
            "--modo",
            "tutto",
            "--consenti-spesa",
            "--dopo-abbonamento",
            str(arg),
        ]
        return [*cmd, *dove], RIPRESA.ETICHETTA_RIPARTENZA
    if tipo == "stadio":
        passo = XPR.CATENA_PER_ID.get(arg)
        if passo is None:
            raise ValueError(L(f"stadio sconosciuto: {arg}", f"unknown stage: {arg}"))
        if passo.id == "l0_download":
            return _comando("l0", "", cartella)
        if passo.strato == "L1":
            raise ValueError(
                L(
                    "Gli step della lettura si rifanno insieme, fonte per fonte, con Rileggi e aggiorna.",
                    "The read steps are redone together, source by source, with Re-read and update.",
                )
            )


        cmd = [*PY, "tools/cross-source/xs-pipeline-run.py"]
        if passo.coi_modelli:
            if not consenti_spesa:
                raise ValueError("This step is paid: your confirmation of the spend is required.")
            cmd += ["--tutto", "--consenti-spesa"]
        else:
            cmd.append("--propagate")
        return [*cmd, "--solo-stadio", passo.id], f"stadio-{passo.id}"
    raise ValueError(L(f"tipo sconosciuto: {tipo}", f"unknown type: {tipo}"))


def _cartella_run(etichetta: str) -> Path:
    # The caller creates it (mkdir parents=True).
    return FULLRUN / f"{datetime.now():%Y-%m-%d}-app-{etichetta}"







def _codice_al_clic() -> str:
    ""


    try:
        return copia_ferma.sha_da_fermare(ROOT) or ""
    except Exception:  # noqa: BLE001
        return ""


def cmd_lancia(
    tipo: str, arg: str, spesa: list[str] | None = None, consenti_spesa: bool = False
) -> dict:
    codice = _codice_al_clic()


    if perche := _k3_vieta(tipo):
        return {"ok": False, "errore": perche}
    try:
        prova, etichetta = _comando(tipo, arg, consenti_spesa=consenti_spesa)
    except ValueError as e:
        return {"ok": False, "errore": str(e)}
    sole = _sole_in_mezzo(prova)
    if sole:
        return {
            "ok": False,
            "errore": L(
                f"Si sta scaricando da sola {sole}. Questo run si lancia quando ha finito. "
                "Il full run invece parte subito e aspetta lui quella fonte.",
                f"{sole} is downloading on its own. This run launches when it's done. The full run instead starts right away and waits for that source.",
            ),
        }



    spende = tipo in ("full_completa", "run", "run_notte", "riparti_abbonamento") or (
        tipo == "modo" and arg == "tutto"
    )
    if tipo in ("run", "run_notte", "riparti_abbonamento"):
        spesa = None
    if tipo == "stadio" and getattr(XPR.CATENA_PER_ID.get(arg), "coi_modelli", False):

        spende, spesa = True, [arg]

    run_unico_ripreso = False
    if tipo == "riprendi":
        vecchio = RIPRESA.leggi_giro(Path(arg), [p.nome for p in L0R.PIANO])
        spende = vecchio.modo == "tutto"



        run_unico_ripreso = spende and (
            vecchio.spesa is None or (vecchio.spesa == "tutti" and _app_conosce_run_unico())
        )
        if spende and spesa is None:

            scelti = vecchio.spesa or "tutti"
            tutti = [p.id for p in XPR.CATENA if p.coi_modelli]
            spesa = tutti if scelti == "tutti" else [s for s in scelti.split(",") if s]
    pagati = [p.id for p in XPR.CATENA if p.coi_modelli]
    extra: dict[str, str] = {}
    if spesa is not None:
        ignoti = sorted(set(spesa) - set(pagati))
        if ignoti:
            return {
                "ok": False,
                "errore": L(
                    f"stadi coi modelli sconosciuti: {', '.join(ignoti)}",
                    f"unknown steps with the models: {', '.join(ignoti)}",
                ),
            }
        if spende and not spesa:
            return {
                "ok": False,
                "errore": L(
                    "Scegli almeno uno degli stadi coi modelli, oppure usa il full run free.",
                    "Choose at least one of the steps with the models, or use the full run free.",
                ),
            }

        extra["SBK_SPESA_STADI"] = ",".join(pid for pid in pagati if pid in spesa)
    SYSTEM.mkdir(parents=True, exist_ok=True)



    lock = LOCK_RUN.open("a+")
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            chi = _gira_dall_app() or {}
            return {
                "ok": False,
                "errore": L(
                    f"gira gia' {chi.get('etichetta', 'un run')}, lanciato da qui. Un run alla volta.",
                    f"{chi.get('etichetta', 'a run')} is already running, launched from here. One run at a time.",
                ),
            }
        altri = _occupato_da_fuori()
        if altri:
            return {
                "ok": False,
                "errore": L(
                    f"sta gia' girando la pipeline da un'altra parte ({', '.join(altri[:4])}). "
                    "Un run alla volta.",
                    f"the pipeline is already running somewhere else ({', '.join(altri[:4])}). One run at a time.",
                ),
            }
        adesso = datetime.now()
        run_id = f"{adesso:%Y%m%d-%H%M%S}-{etichetta}"
        cartella = _cartella_run(f"{etichetta}-{adesso:%H%M%S}")
        cartella.mkdir(parents=True, exist_ok=True)
        cmd, _ = _comando(tipo, arg, cartella, consenti_spesa)
        log = cartella / f"{run_id}.log"
        voce = {
            "run_id": run_id,
            "etichetta": etichetta,
            "comando": " ".join(cmd),
            "log": str(log),
            "cartella": str(cartella),
            "inizio": adesso.strftime("%Y-%m-%dT%H:%M:%S"),
            "fine": None,
        }
        if codice:

            voce["codice"] = codice
        if spende:






            voce["coi_modelli"] = extra.get("SBK_SPESA_STADI", ",".join(pagati)).split(",")
            if tipo in ("run", "run_notte", "riparti_abbonamento") or run_unico_ripreso:




                fuori_dal_run = {
                    p.id for p in XPR.CATENA if p.coi_modelli and getattr(p, "fuori_dal_regime", "")
                }
                voce["coi_modelli"] = [x for x in voce["coi_modelli"] if x not in fuori_dal_run]
            # SBK pays them with the key: the chosen paid steps, and the cap from the estimate
            voce["via"] = "chiave"
            voce["spesa"] = list(voce["coi_modelli"])
            tetto = tetto_spesa(voce["spesa"])
            if tetto is not None:
                extra["SBK_BATCH_MAX_USD"] = f"{tetto:.2f}"
                voce["tetto_usd"] = tetto


        lock.seek(0)
        lock.truncate()
        lock.write(json.dumps({"run_id": run_id, "etichetta": etichetta}))
        lock.flush()
        with RUNS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(voce, ensure_ascii=False) + "\n")


        proc = subprocess.Popen(
            [sys.executable, str(SB_RUN), run_id, str(cartella), "--", *cmd],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            pass_fds=(lock.fileno(),),

            env=dict(
                os.environ,
                **AMBIENTE_RUN,
                **extra,
                SBK_RUN_LOCK_FD=str(lock.fileno()),
                SBK_RUN_REGISTRO=str(RUNS),
                SBK_RUN_LOCK=str(LOCK_RUN),
                SBK_RUN_CODICE=codice,
            ),
        )
        tenuto = {
            "run_id": run_id,
            "etichetta": etichetta,
            "custode_pid": proc.pid,
            "custode_avvio": _avvio_processo(proc.pid),
        }
        lock.seek(0)
        lock.truncate()
        lock.write(json.dumps(tenuto))
        lock.flush()
        return {"ok": True, **voce, "pid": proc.pid, "vivo": True}
    finally:

        lock.close()





_ESEGUIBILI_DELL_APP = (
    f"/{P.APP_IT['sigla']}.app/Contents/MacOS/",
    "/SecondBrain.app/Contents/MacOS/",
)






REGOLA_DELLA_FERMATA = "padre-o-nonno"
REGOLE_DELLA_FERMATA = frozenset({REGOLA_DELLA_FERMATA})


_SCRIPT_DEL_MOTORE = ("sb-motore.py", "sb-app.py")


def _padre_e_comando(pid: int) -> tuple[int, str] | None:
    ""

    r = subprocess.run(
        ["ps", "-o", "ppid=,comm=", "-p", str(pid)],
        capture_output=True,
        text=True,
        timeout=5,
    )
    campi = r.stdout.strip().split(None, 1)
    if r.returncode != 0 or len(campi) != 2 or not campi[0].isdigit():
        return None
    return int(campi[0]), campi[1]


def _e_l_app(comando: str) -> bool:
    return any(e in comando for e in _ESEGUIBILI_DELL_APP)


def _antenato_e_l_app() -> bool | None:
    ""








    try:
        if Path(sys.argv[0] if sys.argv else "").name not in _SCRIPT_DEL_MOTORE:
            return False
        padre = os.getppid()
        if padre <= 1:
            return False
        uno = _padre_e_comando(padre)
        if uno is None:
            return None
        nonno, comando = uno
        if _e_l_app(comando):
            return True
        if Path(comando).name != "uv" or nonno <= 1:
            return False
        due = _padre_e_comando(nonno)
        if due is None:
            return None
        return _e_l_app(due[1])

    except Exception:  # noqa: BLE001
        return None


def _richiesta_di_fermata() -> str:
    ""












    app = _antenato_e_l_app()
    if app:
        chi = "app"
    elif app is False:
        chi = "terminale"
    elif os.environ.get(APP_CONOSCE_RUN_UNICO) == "1" or os.environ.get("SB_LINGUA"):
        chi = ""
    else:
        chi = "terminale"
    return f"{_adesso()}\t{chi}\t{REGOLA_DELLA_FERMATA}"


def cmd_ferma(run_id: str, forza: bool = False) -> dict:
    ""

    run = next((r for r in _runs() if r["run_id"] == run_id), None)
    if run is None:
        return {"ok": False, "errore": L(f"run sconosciuto: {run_id}", f"unknown run: {run_id}")}
    if not run["vivo"]:
        return {"ok": False, "errore": L("il run non e' vivo", "the run isn't alive")}
    Path(run["log"]).with_suffix(".ferma").write_text(_richiesta_di_fermata())
    if forza:
        tenuto = _gira_dall_app() or {}
        pid = tenuto.get("custode_pid")
        if not (
            tenuto.get("run_id") == run_id
            and pid
            and _avvio_processo(pid) == tenuto.get("custode_avvio")
        ):
            return {
                "ok": False,
                "errore": L(
                    "il custode non corrisponde, nessun segnale mandato",
                    "the keeper doesn't match, no signal sent",
                ),
            }
        os.kill(pid, signal.SIGTERM)
    return {"ok": True, "richiesto": True}









def _fonte_del_passo(nome: str) -> str:
    ""

    sorgente = next((p.sorgente for p in L0R.PIANO if p.nome == nome), None)
    return P.nome_fonte(sorgente) if sorgente else P.PASSI_GIRO.get(nome, nome)


def cmd_pausa(run_id: str) -> dict:
    ""
    run = next((r for r in _runs() if r["run_id"] == run_id), None)
    if run is None:
        return {"ok": False, "errore": L(f"run sconosciuto: {run_id}", f"unknown run: {run_id}")}
    if not run["vivo"]:
        return {"ok": False, "errore": L("il run non e' vivo", "the run isn't alive")}
    if "sb-full.py" not in run.get("comando", ""):
        return {"ok": False, "errore": RIPRESA.PAUSA["non_full"]}
    Path(run["log"]).with_suffix(".pausa").write_text(_adesso())
    return {"ok": True, "richiesta": True}


def cmd_continua(run_id: str) -> dict:
    ""
    run = next((r for r in _runs() if r["run_id"] == run_id), None)
    if run is None:
        return {"ok": False, "errore": L(f"run sconosciuto: {run_id}", f"unknown run: {run_id}")}
    Path(run["log"]).with_suffix(".pausa").unlink(missing_ok=True)
    return {"ok": True}


def _fase_del_run(av: dict | None) -> tuple[str, dict | None]:
    ""
    if not av or av.get("tipo") != "giro":
        return "altro", None
    correnti = av.get("correnti") or ([av["corrente"]] if av.get("corrente") else [])
    if av.get("pausa") and not correnti:
        return "in_pausa", None
    ids = {c["id"] for c in correnti}
    if ids & {"ingest", "tutto"}:
        if ((av.get("dentro") or [None])[0] or {}).get("pausa"):
            return "in_pausa", None
        dentro = ((av.get("dentro") or [None])[0] or {}).get("corrente")
        if dentro and dentro.get("pagato"):
            return ("pagato_attesa" if dentro.get("lotti_salvati") else "pagato_invio"), dentro
        return "rilettura", dentro
    if "backup-kb" in ids:
        return "copia", None
    if ids:
        return "scarico", None
    aperto = next((p for p in av.get("passi", []) if p["stato"] in ("da_fare", "ritento")), None)
    if aperto is None:
        return "altro", None
    if aperto["id"] in ("ingest", "tutto"):
        return "rilettura", None
    return ("copia" if aperto["id"] == "backup-kb" else "scarico"), None



_L1_DIZIONARI = (
    "L1_SCRIPTS_PRE",
    "L1_SCRIPTS_BASE",
    "L1_SCRIPTS_DEPENDENT",
    "L1_SCRIPTS_WA_DEEP",
    "L1_SCRIPTS_SPEAKERS",
)


def _chi_dal_nome(script: str) -> str:
    ""
    for nome_dict in _L1_DIZIONARI:
        for fonte, percorso in (getattr(XPR, nome_dict, None) or {}).items():
            if Path(str(percorso)).name == script:
                return L(
                    f"la lettura di {P.nome_fonte(fonte)}", f"the read of {P.nome_fonte(fonte)}"
                )
    for sid, percorso in (getattr(XPR, "SCRIPTS", None) or {}).items():
        if Path(str(percorso)).name == script:
            return P.nome_stadio(sid, sid)
    return script


def _pipeline_al_lavoro(run_id: str | None = None) -> str | None:
    ""





    marca = f"SBK_RUN_ID={run_id}".encode() if run_id else None
    try:
        out = subprocess.run(
            ["ps", "-axo", "pid=,%cpu=,command="], capture_output=True, text=True, timeout=15
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    io = os.getpid()
    piu_attivo: tuple[float, str | None] = (0.0, None)
    for riga in out.splitlines():
        parti = riga.split(None, 2)
        if len(parti) < 3 or not parti[0].isdigit() or int(parti[0]) == io:
            continue
        try:
            cpu = float(parti[1].replace(",", "."))
        except ValueError:
            continue
        nome = _eseguito(parti[2].split())
        if not nome or not nome.endswith(".py") or nome.startswith(("sb-app", "sb-run")):
            continue
        if not (nome.startswith(("xs-", "rq")) or any(f"-l{n}-" in nome for n in "0123")):
            continue
        if cpu < 2.0 or cpu <= piu_attivo[0]:
            continue
        if marca is not None:
            try:
                if not _custode().marcato(int(parti[0]), marca):
                    continue

            except Exception:  # noqa: BLE001
                return None
        if cpu >= 2.0 and cpu > piu_attivo[0]:
            piu_attivo = (cpu, nome)
    return _chi_dal_nome(piu_attivo[1]) if piu_attivo[1] else None








_AL_LAVORO_MIN = 0.005


_PUNTO_INDICE = DATA_ROOT / "l3" / "vectordb" / "index-checkpoint.json"


def _secondi_cpu(testo: str) -> float | None:
    ""
    giorni = 0
    if "-" in testo:
        g, testo = testo.split("-", 1)
        giorni = int(g) if g.strip().isdigit() else 0
    try:
        parti = [float(x) for x in testo.strip().split(":")]
    except ValueError:
        return None
    s = 0.0
    for x in parti:
        s = s * 60 + x
    return s + giorni * 86400


def _cpu_dello_step(run_id: str) -> tuple[float, str] | None:
    ""




    marca = f"SBK_RUN_ID={run_id}".encode()
    try:
        out = subprocess.run(
            ["ps", "-axo", "pid=,time=,command="], capture_output=True, text=True, timeout=15
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    io = os.getpid()
    totale, nome = 0.0, None
    for riga in out.splitlines():
        parti = riga.split(None, 2)
        if len(parti) < 3 or not parti[0].isdigit() or int(parti[0]) == io:
            continue
        script = _eseguito(parti[2].split())
        if not script or not script.endswith(".py"):
            continue
        if script.startswith(("sb-", "xs-pipeline-run", "xs-l0-refresh")):
            continue
        try:
            if not _custode().marcato(int(parti[0]), marca):
                continue
        except Exception:  # noqa: BLE001 -- the keeper is another file: an error of its own doesn't break the state
            return None
        s = _secondi_cpu(parti[1])
        if s is not None:
            totale += s
            nome = nome or script
    return (totale, nome) if nome else None


def _step_al_lavoro(run_id: str, adesso: float) -> str | None:
    ""




    ora = _cpu_dello_step(run_id)
    if ora is None:
        return None
    cpu, script = ora
    f = SYSTEM / "secondbrain-app-processore.json"
    try:
        prima = json.loads(f.read_text()).get(run_id) or {}
    except (OSError, ValueError, AttributeError):
        prima = {}
    passato = adesso - float(prima.get("t") or 0)
    if prima.get("script") != script or not 2 <= passato <= 15 * 60:

        time.sleep(1.0)
        dopo = _cpu_dello_step(run_id)
        if dopo is None or dopo[1] != script:
            return None
        prima, passato, adesso, cpu = {"cpu": cpu}, 1.0, adesso + 1.0, dopo[0]
    try:
        if _secco_sul_vero(f):
            raise OSError("secco")
        tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({run_id: {"t": adesso, "cpu": cpu, "script": script}}))
        os.replace(tmp, f)
    except OSError:
        pass
    lavora = (cpu - float(prima.get("cpu") or 0)) / passato >= _AL_LAVORO_MIN
    return _chi_dal_nome(script) if lavora else None


def _partito(dalle: str | None, adesso: float) -> float | None:
    ""

    if not dalle:
        return None
    try:
        h, m, s = (int(x) for x in dalle.strip().split(":"))
        t = datetime.fromtimestamp(adesso).replace(hour=h, minute=m, second=s, microsecond=0)
    except ValueError:
        return None
    if t.timestamp() > adesso + 60:
        t -= timedelta(days=1)
    return t.timestamp()


def _ts_utc(testo) -> float | None:
    try:
        t = datetime.fromisoformat(str(testo))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).timestamp()


def _avanzamento_indice(partito: float) -> dict | None:
    ""



    try:
        punto = json.loads(_PUNTO_INDICE.read_text())
        salvato = _PUNTO_INDICE.stat().st_mtime
    except (OSError, ValueError):
        return None
    if not isinstance(punto, dict):
        return None
    if salvato < partito:
        return {
            "frase": L(
                "Prepara i pezzi da calcolare, non ha ancora salvato niente in questo run.",
                "Preparing the pieces to compute, it hasn't saved anything yet in this run.",
            )
        }
    pezzi, fonti = 0, 0
    for fonte, v in punto.items():
        if fonte.startswith("_") or not isinstance(v, dict):
            continue
        chiusa, parziale = _ts_utc(v.get("timestamp")), _ts_utc(v.get("partial_timestamp"))
        if chiusa and chiusa >= partito:
            fonti += 1
            pezzi += int(v.get("count") or 0)
        elif parziale and parziale >= partito:
            pezzi += int(v.get("partial_count") or 0)
    ora = datetime.fromtimestamp(salvato).strftime("%H:%M")
    quante = L("una fonte", "one source") if fonti == 1 else L(f"{fonti} fonti", f"{fonti} sources")
    numero = sb_forma.numero(pezzi)
    return {
        "salvato": _iso(salvato),
        "salvato_ts": salvato,
        "pezzi": pezzi,
        "fonti": fonti,
        "frase": L(
            f"Ha già calcolato {numero} pezzi in {quante}, l'ultimo salvataggio alle {ora}.",
            f"It has already computed {numero} pieces in {quante}, the last save at {ora}.",
        ),
    }


def _tempi_delle_risposte(stadio: str, da: float) -> tuple[list[float], float]:
    ""

    cartella = CACHE_PAGATA.get(stadio)
    vera = _RISPOSTA_VERA.get(stadio)
    tempi: list[float] = []
    salvato = 0.0
    if cartella is not None and cartella.exists():
        for radice, _, files in os.walk(cartella):

            con_pezzi = {m.group(1) for f in files if (m := _PEZZO.match(f))}
            for f in files:
                try:
                    t = os.stat(os.path.join(radice, f)).st_mtime
                except OSError:
                    continue
                if t < da:
                    continue
                salvato = max(salvato, t)
                if vera is not None and not vera(f, con_pezzi):
                    continue
                tempi.append(t)
    tempi.sort()
    return tempi, salvato


def _avanzamento_modelli(stadio: str, partito: float) -> dict:
    ""












    tempi, salvato = _tempi_delle_risposte(stadio, partito)
    n = len(tempi)
    ultimo = tempi[-1] if tempi else 0.0
    parole = P.RUN_E_STIMA
    if not n:
        out = {"letti": 0, "frase": parole["modelli_letti_0"]}
        if salvato:
            out["salvato_ts"] = salvato
        return out
    ora = datetime.fromtimestamp(ultimo).strftime("%H:%M")
    return {
        "letti": n,
        "ultimo": _iso(ultimo),
        "salvato_ts": max(ultimo, salvato),
        "frase": (
            parole["modelli_letti_1"].format(ora=ora)
            if n == 1
            else parole["modelli_letti_n"].format(n=_k4_numero(n), ora=ora)
        ),
    }



_SONDE = {
    "l3_index": _avanzamento_indice,
    **{sid: functools.partial(_avanzamento_modelli, sid) for sid in CACHE_PAGATA},
}


def _segni_dello_step(
    av: dict | None, run_id: str | None, registro: Path | None, adesso: float | None = None
) -> None:
    ""

    c = (av or {}).get("corrente")
    if not c or av.get("tipo") != "stadi":
        return
    adesso = time.time() if adesso is None else adesso
    partito = _partito(c.get("dalle"), adesso)
    if partito is None:
        return
    c["partito"] = _iso(partito)
    c["da_s"] = round(adesso - partito)
    sonda = _SONDE.get(c["id"])
    dove = sonda(partito) if sonda else None
    if dove:
        c["avanzamento"] = {k: v for k, v in dove.items() if k != "salvato_ts"}
    segni = [partito, dove.get("salvato_ts") if dove else None]
    try:
        segni.append(registro.stat().st_mtime if registro else None)
    except OSError:
        pass
    c["ultimo_segno_s"] = round(adesso - max(x for x in segni if x))
    c["al_lavoro"] = _step_al_lavoro(run_id, adesso) if run_id else None
    frase = (dove or {}).get("frase") or ""
    if c["al_lavoro"]:
        c["come_va"] = L(f"Lavora. {frase}", f"Working. {frase}").strip()
    elif c["ultimo_segno_s"] > 15 * 60:
        c["come_va"] = L(
            f"Nessun segno da {durata(c['ultimo_segno_s'])} e il processore è fermo. {frase}",
            f"No sign for {durata(c['ultimo_segno_s'])} and the processor is idle. {frase}",
        ).strip()
    else:
        c["come_va"] = frase

    c["zitto"] = not c["al_lavoro"] and c["ultimo_segno_s"] > 15 * 60


def _nome_in_pausa(nome: str) -> str:
    ""

    if nome in P.STADI:
        return P.nome_stadio(nome, nome)
    return P.nome_fonte(nome)


def _tools_del_run(run: dict | None = None) -> Path:
    ""


    if run is None:
        vivo = (_gira_dall_app() or {}).get("run_id")
        run = _voce_del_run(vivo) if vivo else None
    copia = (run or {}).get("copia")
    if copia and (Path(copia) / "tools").is_dir():
        return Path(copia) / "tools"
    return TOOLS


def _voce_del_run(run_id: str) -> dict:
    ""
    voce: dict = {}
    try:
        righe = RUNS.read_text(encoding="utf-8").splitlines() if RUNS.exists() else []
    except OSError:
        return {}
    for riga in righe:
        if run_id not in riga:
            continue
        try:
            d = json.loads(riga)
        except ValueError:
            continue
        if d.get("run_id") == run_id:
            voce.update(d)
    return voce


def comandi_del_run(run: dict, av: dict | None) -> dict:
    ""
    full = "sb-full.py" in run.get("comando", "")
    fase, _stadio = _fase_del_run(av)
    in_pausa = fase == "in_pausa"
    richiesta = Path(run["log"]).with_suffix(".pausa").exists() or bool((av or {}).get("pausa"))
    if not full:
        pausa = {"possibile": False, "perche": RIPRESA.PAUSA["non_full"]}
    elif in_pausa or richiesta:
        pausa = {"possibile": False, "perche": "", "richiesta": richiesta, "in_pausa": in_pausa}
    elif fase in ("pagato_invio", "pagato_attesa"):
        pausa = {"possibile": False, "perche": RIPRESA.PAUSA["pagato"]}
    elif fase == "rilettura" and not RIPRESA.orchestratore_sa_la_pausa(

        _tools_del_run(run) / "cross-source" / "xs-pipeline-run.py"
    ):
        pausa = {"possibile": False, "perche": RIPRESA.PAUSA["rilettura"]}
    elif fase == "rilettura":
        pausa = {"possibile": True, "frase": RIPRESA.PAUSA["rilettura_con_gancio"]}
    else:
        pausa = {
            "possibile": True,
            "frase": RIPRESA.PAUSA["copia" if fase == "copia" else "scarico"],
        }
    conseguenze = RIPRESA.FERMA.get(fase, "")
    if fase == "scarico" and any(c.get("id") == "gdrive" for c in (av or {}).get("correnti") or []):
        conseguenze += " " + RIPRESA.FERMA["drive"]
    out = {
        "fase": fase,
        "pausa": pausa,


        "continua": {"possibile": in_pausa},
        "ferma": {"frase": conseguenze},
        "frase": "",
    }


    if richiesta and not in_pausa:
        out["togli_pausa"] = {
            "possibile": True,
            "etichetta": P.PAGINA_RUN["togli_pausa"],
            "aiuto": P.PAGINA_RUN["togli_pausa_aiuto"],
        }
    pausa_dentro = ((av or {}).get("dentro") or [None])[0] or {}
    if pausa_dentro.get("pausa"):
        out["frase"] = RIPRESA.frase_in_pausa(
            [_nome_in_pausa(pausa_dentro["pausa"]["prima_di"])],
            pausa_dentro["pausa"]["dal"],
        )

        out["titolo_pausa"] = RIPRESA.frase_in_pausa(
            [_nome_in_pausa(pausa_dentro["pausa"]["prima_di"])],
            pausa_dentro["pausa"]["dal"],
            invito=False,
        )
    elif av and av.get("pausa"):
        out["frase"] = RIPRESA.frase_in_pausa(
            [_fonte_del_passo(p) for p in av["pausa"]["prima_di"]],
            av["pausa"]["dal"],
            [_fonte_del_passo(p) for p in av["pausa"].get("attivi") or []],
        )
        if in_pausa:
            out["titolo_pausa"] = RIPRESA.frase_in_pausa(
                [_fonte_del_passo(p) for p in av["pausa"]["prima_di"]],
                av["pausa"]["dal"],
                invito=False,
            )
    elif richiesta:
        out["frase"] = L(
            "Pausa chiesta, arriva quando finiscono i passi in corso.",
            "Pause requested, it arrives when the steps in progress finish.",
        )
    return out


def modelli_al_giro_dopo(runs: list[dict]) -> bool:
    ""




    runs = [r for r in runs if r.get("etichetta") != RIPRESA.ETICHETTA_RIPARTENZA]
    ultimo = runs[-1] if runs else None
    if not ultimo or ultimo.get("vivo") or "sb-full.py" not in ultimo.get("comando", ""):
        return False
    cartella = Path(ultimo.get("cartella") or Path(ultimo["log"]).parent)
    vecchio = RIPRESA.leggi_giro(cartella, [p.nome for p in L0R.PIANO])
    return bool(
        vecchio.trovato and vecchio.modelli_al_giro_dopo and not vecchio.da_rifare(list(L0R.PIANO))
    )


def ripresa_possibile(runs: list[dict], giro: dict | None, occupato_da: str | None) -> dict | None:
    ""


    runs = [r for r in runs if r.get("etichetta") != RIPRESA.ETICHETTA_RIPARTENZA]
    ultimo = runs[-1] if runs else None
    candidato = None

    da_solo = False
    if (
        ultimo
        and not ultimo.get("vivo")
        and "sb-full.py" in ultimo.get("comando", "")
        and ultimo.get("esito") in ("fermato", "interrotto", "incompleto", "fallito")
    ):
        candidato = (Path(ultimo.get("cartella") or Path(ultimo["log"]).parent), ultimo.get("fine"))
        da_solo = ultimo.get("esito") != "fermato"
    elif (
        giro
        and not giro.get("vivo")
        and giro.get("poi_ingest")
        and (giro.get("fine") is None or giro.get("fermato") or _non_chiusi_del_giro(giro))
    ):
        candidato = (Path(giro["cartella"]), giro.get("fine") or giro.get("aggiornato"))
        da_solo = not giro.get("fermato")
    if candidato is None:
        return None
    cartella, quando_fine = candidato
    vecchio = RIPRESA.leggi_giro(cartella, [p.nome for p in L0R.PIANO])
    if not vecchio.trovato or vecchio.modo is None:
        return None
    dove = RIPRESA.da_dove_si_riprende(vecchio, list(L0R.PIANO), vecchio.modo)
    if dove["niente_da_fare"]:
        return None
    giorni = _giorni_da(quando_fine)
    perche = occupato_da or (
        L(
            "Il run sembra ancora vivo, ha scritto da poco e non ha la riga di fine.",
            "The run seems still alive, it wrote recently and has no end line.",
        )
        if vecchio.forse_vivo()
        else ""
    )
    frase = RIPRESA.frase_ripresa(
        len(dove["salta"]),
        [_fonte_del_passo(n) for n in dove["rifa"]],
        dove["rilettura"],
        quando(quando_fine),
        giorni * 24 if giorni is not None else None,
        da_solo=da_solo,
    )
    if vecchio.modo == "tutto" and not _era_run_unico(cartella):


        frase += " It's a Full run complete, it restarts with the paid steps you had chosen."
    return {
        "cartella": str(cartella),
        "modo": vecchio.modo,
        "spende": vecchio.modo == "tutto",
        "coi_modelli": vecchio.modo == "tutto",
        "spesa": vecchio.spesa,
        "salta": dove["salta"],
        "rifa": dove["rifa"],
        "possibile": not perche,
        "perche": perche,
        "frase": frase,
        "azione": {
            "tipo": "riprendi",
            "arg": str(cartella),
            "etichetta": L("Riprendi da dove eri", "Resume where you left off"),
        },
    }


def lotti_in_sospeso(eta: dict[str, float | None]) -> list[dict]:
    ""





    out = []
    if not _A_LOTTI:
        return out
    dati = max((t for t in eta.values() if t), default=None)
    for pid, f in _STATO_LOTTI.items():
        if not f.exists():
            continue
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            out.append({"id": pid, "nome": P.nome_stadio(pid, pid), "leggibile": False})
            continue
        inviati = d.get("submitted_at")
        out.append(
            {
                "id": pid,
                "nome": P.nome_stadio(pid, pid),
                "leggibile": True,
                "lotti": len(d.get("batch_ids") or []),
                "inviati": _iso(inviati),


                "dati_nuovi_dopo": bool(inviati and dati and dati > inviati),
            }
        )
    return out




_R_ORA = r"^(?P<ora>\d\d:\d\d:\d\d) \w+ +"
_RE_RUNNING = re.compile(
    _R_ORA + r"RUNNING: (?P<nome>.+?)(?: \((?P<script>[^ )]+\.py)[^)]*\))?\s*$"
)
_RE_OK = re.compile(_R_ORA + r"OK in (?P<s>[\d.]+)s")



_RE_TEMPO_DATO_TESTO: Coppie = {
    "valore": (
        r"⏱ (?P<nome>.+?): (?P<s>\d+) s al piu', poi riprende al giro dopo",
        r"⏱ (?P<nome>.+?): (?P<s>\d+) s (?:at most, then resumes at the next round"
        r"|al piu', poi riprende al giro dopo)",
    )
}
_RE_TEMPO_DATO = _DueForme(_RE_TEMPO_DATO_TESTO)


_RE_SCADENZA = re.compile(r"xs-pipeline-run\.py .*--scadenza (?P<quando>\S+)")
_RE_FAILED = re.compile(_R_ORA + r"FAILED \(exit (?P<rc>-?\d+)\) in (?P<s>[\d.]+)s")
_RE_TIMEOUT_TESTO: Coppie = {"valore": (r"TIMEOUT dopo", r"TIMEOUT (?:after|dopo)")}
_RE_TIMEOUT = _DueForme(_RE_TIMEOUT_TESTO, _R_ORA)
_RE_LOCK_TESTO: Coppie = {"valore": (r"LOCK TENUTO", r"LOCK (?:HELD|TENUTO)")}
_RE_LOCK = _DueForme(_RE_LOCK_TESTO, _R_ORA)




_RE_RIPRENDE_TESTO: Coppie = {
    "valore": (
        r"(?:FERMO PER L'ABBONAMENTO|RIPRENDE AL GIRO DOPO) \(exit -?\d+\) dopo [\d.]+ s: (?P<perche>.+?)\s*$",
        r"(?:FERMO PER L'ABBONAMENTO|RIPRENDE AL GIRO DOPO|RESUMES AT THE NEXT RUN) \(exit -?\d+\) (?:dopo|after) "
        r"[\d.]+ s: (?P<perche>.+?)\s*$",
    )
}
_RE_RIPRENDE = _DueForme(_RE_RIPRENDE_TESTO, _R_ORA)


_RE_PORTA_TESTO: Coppie = {
    "valore": (r"PORTA CHIUSA \(exit -?\d+\)", r"(?:PORTA CHIUSA|GATE CLOSED) \(exit -?\d+\)")
}
_RE_PORTA = _DueForme(_RE_PORTA_TESTO, _R_ORA)


_RE_CHIUSO_MA_TESTO: Coppie = {
    "valore": (
        r"⛔ FERMATA DI LINEA: (?P<nome>.+?) ha chiuso ma ",
        r"⛔ (?:FERMATA DI LINEA|LINE STOP): (?P<nome>.+?) (?:ha chiuso ma|closed but) ",
    )
}
_RE_CHIUSO_MA = _DueForme(_RE_CHIUSO_MA_TESTO, _R_ORA)
_RE_GUARDIA_TESTO: Coppie = {
    "valore": (
        r"\[risorse\] '(?P<nome>.+?)' (?P<cosa>oltre il budget .*|resta oltre budget .*|pressione .*)",
        r"\[(?:resources|risorse)\] '(?P<nome>.+?)' (?P<cosa>over budget .*|stays over budget .*"
        r"|pressure .*|oltre il budget .*|resta oltre budget .*|pressione .*)",
    )
}
_RE_GUARDIA = _DueForme(_RE_GUARDIA_TESTO, _R_ORA)
_RE_RIPROVA_TESTO: Coppie = {
    "valore": (
        r"🔁 fermata di linea: '(?P<nome>.+?)' morto \((?P<classe>\w+)\) — tentativo (?P<t>\d+)/(?P<n>\d+)",
        r"🔁 (?:retry|line stop|fermata di linea): '(?P<nome>.+?)' (?:died|morto) \((?P<classe>[^)]+)\) — "
        r"(?:attempt|tentativo) (?P<t>\d+)/(?P<n>\d+)",
    )
}
_RE_RIPROVA = _DueForme(_RE_RIPROVA_TESTO, _R_ORA)
_RE_MORTO_TESTO: Coppie = {
    "valore": (
        r"⛔ '(?P<nome>.+?)' non ha chiuso dopo",
        r"⛔ '(?P<nome>.+?)' (?:did not close after|non ha chiuso dopo)",
    )
}
_RE_MORTO = _DueForme(_RE_MORTO_TESTO, _R_ORA)
_RE_LINEA_TESTO: Coppie = {
    "valore": (
        r"⛔ (?P<nome>.+?) NON parte: linea ferma",
        r"⛔ (?P<nome>.+?) (?:does NOT start: line stopped|NON parte: linea ferma)",
    )
}
_RE_LINEA = _DueForme(_RE_LINEA_TESTO, _R_ORA)






_RE_NON_PARTE_TESTO: Coppie = {
    "valore": (
        r"⚠️?\s+(?P<nome>.+?) NON parte: (?P<perche>.+?)\s*$",
        r"⚠️?\s+(?P<nome>.+?) (?:does NOT start|NON parte): (?P<perche>.+?)\s*$",
    )
}
_RE_NON_PARTE = _DueForme(_RE_NON_PARTE_TESTO, _R_ORA)




_RE_CANCELLO_TESTO: Coppie = {
    "valore": (
        r"^=== ⛔ Stadi coi modelli FERMI",
        r"^=== ⛔ (?:Model stages STOPPED|Stadi coi modelli FERMI)",
    )
}
_RE_CANCELLO = _DueForme(_RE_CANCELLO_TESTO)
_RE_PRECONDIZIONE_TESTO: Coppie = {
    "valore": (
        r"⛔ FERMATA DI LINEA: (?P<nome>.+?) non parte, precondizione falsa",
        r"⛔ (?:LINE STOP|FERMATA DI LINEA): (?P<nome>.+?) (?:does not start, precondition false"
        r"|non parte, precondizione falsa)",
    )
}
_RE_PRECONDIZIONE = _DueForme(_RE_PRECONDIZIONE_TESTO, _R_ORA)

_RE_PAUSA_ORCH_TESTO: Coppie = {
    "valore": (
        r"⏸ PAUSA prima di (?P<nome>.+?): ",
        r"⏸ (?:PAUSE before|PAUSA prima di) (?P<nome>.+?): ",
    )
}
_RE_PAUSA_ORCH = _DueForme(_RE_PAUSA_ORCH_TESTO, _R_ORA)
_RE_RIPRESA_ORCH_TESTO: Coppie = {
    "valore": (r"▶ RIPRESA dopo", r"▶ (?:RESUME|RIPRESA) (?:after|dopo)")
}
_RE_RIPRESA_ORCH = _DueForme(_RE_RIPRESA_ORCH_TESTO, _R_ORA)
_RE_PIANO_TESTO: Coppie = {
    "valore": (

        # the engine writes the skip line in English: the Italian form reads both words too
        r"(?P<segno>[✓–]) (?P<nome>.+?)(?: \[(?:PAID|abbonamento)\].*?)?"
        r"(?: — (?:SALTATO|SKIPPED) \((?P<motivo>[^)]+)\).*)?$",
        r"(?P<segno>[✓–]) (?P<nome>.+?)(?: \[(?:PAID|abbonamento)\].*?)?"
        r"(?: — (?:SKIPPED|SALTATO) \((?P<motivo>[^)]+)\).*)?$",
    )
}
_RE_PIANO = _DueForme(_RE_PIANO_TESTO, _R_ORA)
_RE_FASE_L1 = re.compile(_R_ORA + r"L1 (?P<fase>Phase [^:]+): running (?P<n>\d+) scripts")
_RE_FASE_L1_FINE = re.compile(
    _R_ORA + r"(?P<fase>Phase .+?) completed: (?P<ok>\d+)/(?P<n>\d+) OK(?: in (?P<s>[\d.]+)s)?"
)
_RE_L1_NON_CHIUSA_TESTO: Coppie = {
    "valore": (
        r"\[(?P<nome>.+?)\] NON CHIUSO dopo i tentativi",
        r"\[(?P<nome>.+?)\] (?:NOT CLOSED after the attempts|NON CHIUSO dopo i tentativi)",
    )
}
_RE_L1_NON_CHIUSA = _DueForme(_RE_L1_NON_CHIUSA_TESTO, _R_ORA)
_FASI_L1 = {
    "Phase 1-pre (personio)": ("l1_personio", "l1_personio_assenze"),
    "Phase 1 (base)": ("l1_phase1",),
    "Phase 2-pre (speaker list)": ("l1_speaker_analysis",),
    "Phase 2 (dependent)": ("l1_phase2",),
    "Phase 3 (WA deep)": ("l1_phase3_wa_deep",),
}

_LETTURE_CON_STADIO = {"personio": "l1_personio", "personio_assenze": "l1_personio_assenze"}




_A_LOTTI = not P._SUGLI_ABBONAMENTI



_STATO_LOTTI = {
    "l3_extract": DATA_ROOT / "l3" / "nlp" / "batch-responses" / "batch-state-extract.json",
    "l3_extract_rel": DATA_ROOT
    / "l3"
    / "nlp"
    / "relationship-responses"
    / "batch-state-extract-rel.json",
    "l3_deep_extract": DATA_ROOT
    / "l3"
    / "nlp"
    / "deep-responses"
    / "batch-state-deep-extract.json",
}





_RE_FALLITE_DI_FILA_TESTO: Coppie = {
    "valore": (r"fallite di fila", r"failed in a row|fallite di fila")
}
_RE_FALLITE_DI_FILA = _DueForme(_RE_FALLITE_DI_FILA_TESTO)
_RE_TEMPO_MASSIMO_TESTO: Coppie = {"valore": (r"tempo massimo", r"maximum run time|tempo massimo")}
_RE_TEMPO_MASSIMO = _DueForme(_RE_TEMPO_MASSIMO_TESTO)
_RE_ABBONAMENTO_TESTO: Coppie = {"valore": (r"abbonamento", r"no subscription|abbonamento")}
_RE_ABBONAMENTO = _DueForme(_RE_ABBONAMENTO_TESTO)
_RE_RIMESS_TESTO: Coppie = {"valore": (r"rimess", r"put back|rimess")}
_RE_RIMESS = _DueForme(_RE_RIMESS_TESTO)


def _perche_riprende(perche: str) -> str:
    ""

    p = perche.lower()
    if _RE_FALLITE_DI_FILA.search(p):
        return L(
            "troppe chiamate al modello fallite di fila, riprova al giro dopo",
            "too many model calls failed in a row, it retries on the next run",
        )
    if _RE_TEMPO_MASSIMO.search(p):
        return L(
            "tempo massimo del giro raggiunto, riprende al giro dopo",
            "maximum run time reached, it resumes on the next run",
        )
    if _RE_ABBONAMENTO.search(p):
        return L(
            "nessun abbonamento da prestare, riprende al giro dopo",
            "no subscription to lend, it resumes on the next run",
        )
    W = P.GUARDIE_DEL_RUN


    if giri := _RE_RIPETUTA.findall(perche):
        return W["ripetuta"].format(n=max(int(x) for x in giri))
    if m := _RE_PORTA_RIPRENDE.search(perche):
        cosa = (
            W["cosa_righe_porta"].format(n=m["n"], prima=m["prima"])
            if m["n"]
            else W["cosa_righe_porta_generico"]
        )
        return W["porta_riprende"].format(cosa=cosa)
    if "events.db" in p:
        return W["events"]
    if _RE_RIMESS.search(p):
        return _perche_della_guardia(perche, W)


    return W["riprende"]






_RE_RIMESSA_TESTO: Coppie = {
    "valore": (
        r"aveva lasciato \S+ con (?P<cosa>.+?): rimess",
        r"(?:had left|aveva lasciato) \S+ (?:with|con) (?P<cosa>.+?): (?:put back|rimess)",
    )
}
_RE_RIMESSA = _DueForme(_RE_RIMESSA_TESTO)

_RE_RIPETUTA_TESTO: Coppie = {
    "valore": (
        r"a ogni giro: serve una correzione \((\d+) giri di fila\)",
        r"(?:at every run: a fix is needed|a ogni giro: serve una correzione) \((\d+) (?:runs in a row"
        r"|giri di fila)\)",
    )
}
_RE_RIPETUTA = _DueForme(_RE_RIPETUTA_TESTO)


_RE_PORTA_RIPRENDE_TESTO: Coppie = {
    "valore": (
        r"voleva lasciare .+? con (?:(?P<n>\d+) righe su (?P<prima>\d+)|righe) in meno: PORTA CHIUSA",
        r"(?:wanted to leave|voleva lasciare) .+? (?:with|con) (?:(?P<n>\d+) (?:rows of|righe su) (?P<prima>\d+)"
        r"|rows|righe) (?:fewer|in meno): (?:PORTA CHIUSA|GATE CLOSED)",
    )
}
_RE_PORTA_RIPRENDE = _DueForme(_RE_PORTA_RIPRENDE_TESTO)
_RE_COSA_CHIAVI_TESTO: Coppie = {
    "valore": (
        r"(?P<n>\d+) chiavi perse \((?P<prima>\d+) → ",
        r"(?P<n>\d+) (?:keys lost|chiavi perse) \((?P<prima>\d+) → ",
    )
}
_RE_COSA_CHIAVI = _DueForme(_RE_COSA_CHIAVI_TESTO)
_RE_COSA_RIGHE_TESTO: Coppie = {
    "valore": (
        r"(?P<n>\d+) righe in meno \((?P<prima>\d+) → ",
        r"(?P<n>\d+) (?:rows fewer|righe in meno) \((?P<prima>\d+) → ",
    )
}
_RE_COSA_RIGHE = _DueForme(_RE_COSA_RIGHE_TESTO)
_RE_COSA_COLONNE = re.compile(r"(?P<n>\d+) colonne perse")
_RE_COSA_VOCI_SEZIONE_TESTO: Coppie = {
    "valore": (
        r"(?P<n>\d+) voci in meno nella sezione \S+ \((?P<prima>\d+) → ",
        r"(?P<n>\d+) (?:voci|entries) (?:in meno nella|fewer in the) (?:sezione|section) \S+ \((?P<prima>\d+) → ",
    )
}
_RE_COSA_VOCI_SEZIONE = _DueForme(_RE_COSA_VOCI_SEZIONE_TESTO)
_RE_COSA_SVUOTATE_TESTO: Coppie = {
    "valore": (
        r"(?P<n>\d+) colonne con valori svuotati",
        r"(?P<n>\d+) (?:columns with emptied values|colonne con valori svuotati)",
    )
}
_RE_COSA_SVUOTATE = _DueForme(_RE_COSA_SVUOTATE_TESTO)
_RE_COSA_FILE_TESTO: Coppie = {
    "valore": (
        r"(?P<n>\d+) file in meno \((?P<prima>\d+) → ",
        r"(?P<n>\d+) (?:files fewer|file in meno) \((?P<prima>\d+) → ",
    )
}
_RE_COSA_FILE = _DueForme(_RE_COSA_FILE_TESTO)
_RE_COSA_SPARITI = re.compile(r"(?P<n>\d+) file spariti")


_RE_COSA_SPARITA_TESTO: Coppie = {"valore": (r"non c'è più", r"non c'è più|is no longer there")}
_RE_COSA_SPARITA = _DueForme(_RE_COSA_SPARITA_TESTO)
_RE_COSA_ILLEGGIBILE_TESTO: Coppie = {
    "valore": (r"non si legge", r"non si legge|can no longer be read")
}
_RE_COSA_ILLEGGIBILE = _DueForme(_RE_COSA_ILLEGGIBILE_TESTO)


def _cosa_della_guardia(cosa: str, W: dict) -> str:
    ""

    def una(chiave: str, n: int, **campi) -> str:
        return W[f"{chiave}_1" if n == 1 else f"{chiave}_n"].format(n=n, **campi)


    if _RE_COSA_SPARITA.fullmatch(cosa.strip()):
        return W["cosa_tutto"]
    pezzi = []
    for rx, chiave in (
        (_RE_COSA_CHIAVI, "cosa_voci"),

        (_RE_COSA_VOCI_SEZIONE, "cosa_voci"),
        (_RE_COSA_RIGHE, "cosa_righe"),
        (_RE_COSA_FILE, "cosa_file"),
    ):
        if m := rx.search(cosa):
            pezzi.append(una(chiave, int(m["n"]), prima=m["prima"]))
            break
    if not pezzi and (m := _RE_COSA_SPARITI.search(cosa)):
        pezzi.append(una("cosa_file_spariti", int(m["n"])))
    if m := _RE_COSA_COLONNE.search(cosa):
        pezzi.append(una("cosa_colonne", int(m["n"])))

    if m := _RE_COSA_SVUOTATE.search(cosa):
        pezzi.append(una("cosa_svuotate", int(m["n"])))
    return W["cosa_e"].join(pezzi) or W["cosa_parte"]


def _perche_della_guardia(perche: str, W: dict) -> str:
    ""
    cose = [m["cosa"] for m in _RE_RIMESSA.finditer(perche)]
    if len(cose) > 1:
        return W["rimessi"].format(n=len(cose))
    if cose and _RE_COSA_ILLEGGIBILE.match(cose[0]):

        return W["rimesso_illeggibile"]
    return W["rimesso"].format(cosa=_cosa_della_guardia(cose[0] if cose else "", W))


def _dall_ultimo_tentativo(righe: list[str]) -> list[str]:
    ""




    inizi = [i for i, r in enumerate(righe) if r.startswith(("── tentativo ", "── attempt "))]
    return righe[inizi[-1] :] if inizi else righe




_RE_PERSONA = re.compile(
    _R_ORA + r"✋ (?P<nome>.+?), (?:aspetta una persona|waiting for a person): (?P<testo>.+?)\s*$"
)




_RE_RIMANDO_DEL_PASSO = re.compile(
    r"(?:rimandato al giro dopo|postponed to the next run):\s*(?P<cosa>\S.*?)\s*$", re.IGNORECASE
)


def _rimandi_del_passo(cartella: Path, passo: str) -> list[dict]:
    ""

    cose: list[str] = []
    for riga in _coda(cartella / "log" / f"{passo}.log", 1 << 16):
        if (m := _RE_RIMANDO_DEL_PASSO.search(riga)) and m["cosa"] not in cose:
            cose.append(m["cosa"])
    return [
        {
            "id": f"rimandato-{i}",
            "passo": passo,
            "causa": L(f"Rimandato al giro dopo, {cosa}.", f"Postponed to the next run, {cosa}."),
            "rimedio": L(
                "Lo riprende il giro dopo, non serve fare niente.",
                "The next run picks it up, nothing to do.",
            ),
            "chi": "nessuno",
            "gravita": "nota",
        }
        for i, cosa in enumerate(cose, 1)
    ]


def _note_del_run(righe: list[str], passi: dict) -> list[dict]:
    ""





    per_nome = {p.nome: p.id for p in XPR.CATENA}
    note: list[dict] = []
    viste: set[str] = set()
    for riga in righe:
        if not (m := _RE_PERSONA.match(riga)) or m["testo"] in viste:
            continue
        viste.add(m["testo"])
        note.append(
            {
                "stadio": per_nome.get(m["nome"].strip(), m["nome"].strip()),
                "diagnosi": {
                    "id": f"aspetta-una-persona-{len(viste)}",
                    "causa": m["testo"],
                    "rimedio": L(
                        "Il run non lo fa da solo, serve una persona.",
                        "The run does not do it alone, a person is needed.",
                    ),
                    "chi": "tu",
                    "gravita": "avviso",
                },
            }
        )
    if any(pid in passi for pid in XPR.STADI_AUDIO):


        parole = {
            "taglio_lunghe": L(
                "Il taglio delle registrazioni da tre ore in su resta a mano, perché carica pezzi nuovi su Plaud.",
                "Cutting recordings of three hours or more stays manual, because it uploads new pieces to Plaud.",
            ),
            "meet_senza_testo": L(
                "I video di Meet senza testo restano fuori, il run non li scarica e non li trascrive.",
                "Meet videos without a text stay out, the run does not download or transcribe them.",
            ),
            "pulizia_catena": L(
                "La pulizia della catena dai testi sbagliati o inutili resta a mano.",
                "Cleaning the chain of wrong or useless texts stays manual.",
            ),
            "voci_solo_plaud": L(
                "Voci separate e letture di chi parla ci sono solo per Plaud, gli altri strumenti tengono i nomi della "
                "loro piattaforma.",
                "Separate voices and readings of who speaks exist only for Plaud, the other tools keep the names of "
                "their platform.",
            ),
        }
        for f in XPR.FUORI_DAL_RUN:
            note.append(
                {
                    "stadio": "ingest",
                    "diagnosi": {
                        "id": f"fuori-dal-run-{f.chiave}",
                        "causa": parole.get(f.chiave) or f"{f.cosa}, {f.perche}",
                        "rimedio": L(
                            "Il run non lo fa, resta fuori di proposito.",
                            "The run does not do it, it stays out on purpose.",
                        ),
                        "chi": "nessuno",
                        "gravita": "nota",
                    },
                }
            )
    return note


def _leggi_orchestratore(
    righe: list[str], modo: str | None, solo: str | None, tipiche: dict[str, float] | None = None
) -> dict:
    ""

    if solo:
        catena = [XPR.CATENA_PER_ID[solo]]
    else:
        catena = list(XPR.perimetro(modo or "propaga"))
    per_nome = {p.nome: p.id for p in XPR.CATENA}

    passi = {
        p.id: {
            "id": p.id,
            "nome": p.nome,
            "stato": "da_fare",
            "pagato": p.coi_modelli,
            "fase": _fase_dello_stadio().get(p.id),
        }
        for p in catena
    }
    eventi, corrente, esito = [], None, None
    pausa = None


    fase_l1 = None
    tempo_dato: dict[str, int] = {}
    scadenza = None



    senza_girare: set[str] = set()




    piano_del_run: list[str] = []
    nel_piano = False
    for riga in righe:
        if "=== Pipeline Plan" in riga:
            nel_piano, piano_del_run = True, []
        elif nel_piano:
            if "Totale:" in riga or "Total:" in riga or "===" in riga:
                nel_piano = False
            else:
                piano_del_run.append(riga)
        if riga.startswith(("── tentativo ", "── attempt ")):
            for pid in senza_girare:
                if passi[pid]["stato"] in ("saltato", "riprende"):
                    passi[pid]["stato"] = "da_fare"
                    passi[pid].pop("nota", None)
            senza_girare.clear()

        if m := _RE_SCADENZA.search(riga):
            scadenza = m["quando"]
            continue
        if m := _RE_TEMPO_DATO.search(riga):
            tempo_dato[per_nome.get(m["nome"].strip(), "")] = int(m["s"])
            continue
        if m := _RE_PAUSA_ORCH.match(riga):
            pausa = {
                "dal": m["ora"],
                "prima_di": per_nome.get(m["nome"].strip(), m["nome"].strip()),
            }
            continue
        if _RE_RIPRESA_ORCH.match(riga):
            pausa = None
            continue
        if m := _RE_FASE_L1.match(riga):
            pids = [pid for pid in _FASI_L1.get(m["fase"].strip(), ()) if pid in passi]

            if len(pids) == 1:
                passi[pids[0]].update(stato="in_corso", inizio=m["ora"])
                corrente = pids[0]
            fase_l1 = None
            if len(pids) == 1 and int(m["n"]) > 1:
                fase_l1 = {"n": int(m["n"]), "chiuse": 0, "non_chiuse": []}
                passi[pids[0]]["nota"] = L(
                    f"0 letture chiuse su {m['n']}", f"0 reads closed of {m['n']}"
                )
        elif m := _RE_FASE_L1_FINE.match(riga):
            pids = [pid for pid in _FASI_L1.get(m["fase"].strip(), ()) if pid in passi]
            for pid in pids:
                ok = m["ok"] == m["n"]
                nota = L(f"{m['ok']}/{m['n']} sorgenti", f"{m['ok']}/{m['n']} sources")
                if fase_l1 and fase_l1["non_chiuse"]:
                    nota += L(", non chiuse: ", ", not closed: ") + ", ".join(fase_l1["non_chiuse"])
                passi[pid].update(stato="fatto" if ok else "fallito", nota=nota)
                if len(pids) == 1 and m["s"]:
                    passi[pid]["durata_s"] = float(m["s"])
            fase_l1 = None
        elif m := _RE_PIANO.match(riga):
            pid = per_nome.get(m["nome"].strip())
            if pid in passi and m["segno"] == "–":
                passi[pid].update(stato="saltato", nota=m["motivo"] or "")
        elif m := _RE_RUNNING.match(riga):
            nome = m["nome"].strip()
            pid = per_nome.get(nome) or _LETTURE_CON_STADIO.get(nome)
            if fase_l1 and pid is None and corrente in passi:
                passi[corrente]["nota"] = L(
                    f"{fase_l1['chiuse']} letture chiuse su {fase_l1['n']}, adesso {nome}",
                    f"{fase_l1['chiuse']} reads closed of {fase_l1['n']}, now {nome}",
                )
                continue
            if corrente and corrente != pid and passi[corrente]["stato"] == "ritento":
                passi[corrente]["stato"] = (
                    "fallito"
                )
            if pid in passi:
                tentativo = passi[pid].get("tentativo", 0) + 1
                passi[pid].update(stato="in_corso", inizio=m["ora"], tentativo=tentativo)
                corrente = pid
        elif fase_l1 and corrente in passi and (m := _RE_OK.match(riga)):
            fase_l1["chiuse"] += 1
            passi[corrente]["nota"] = L(
                f"{fase_l1['chiuse']} letture chiuse su {fase_l1['n']}",
                f"{fase_l1['chiuse']} reads closed of {fase_l1['n']}",
            )
        elif fase_l1 and (m := _RE_L1_NON_CHIUSA.match(riga)):
            fase_l1["non_chiuse"].append(m["nome"])
        elif fase_l1 and (
            _RE_FAILED.match(riga) or _RE_TIMEOUT.match(riga) or _RE_LOCK.match(riga)
        ):

            pass
        elif corrente and (m := _RE_RIPRENDE.match(riga)):
            passi[corrente].update(stato="riprende", nota=_perche_riprende(m["perche"]))
        elif corrente and _RE_PORTA.match(riga):
            passi[corrente].update(stato="ritento", nota=P.GUARDIE_DEL_RUN["porta"])
        elif m := _RE_CHIUSO_MA.match(riga):
            pid = per_nome.get(m["nome"].strip())
            if pid in passi:
                passi[pid].update(stato="fallito", nota=P.GUARDIE_DEL_RUN["chiuso_ma"])
        elif corrente and (m := _RE_OK.match(riga)):
            passi[corrente].update(stato="fatto", durata_s=float(m["s"]))
        elif corrente and (m := _RE_FAILED.match(riga)):
            passi[corrente].update(stato="ritento", nota=f"exit {m['rc']}", durata_s=float(m["s"]))
        elif corrente and _RE_TIMEOUT.match(riga):
            passi[corrente].update(
                stato="ritento", nota=L("oltre il tetto di tempo", "over the time cap")
            )
        elif corrente and _RE_LOCK.match(riga):
            passi[corrente].update(
                stato="ritento",
                nota=L("lock tenuto da un'altra istanza", "lock held by another instance"),
            )
        elif m := _RE_GUARDIA.match(riga):
            eventi.append(
                L(
                    f"{m['ora']} guardiano memoria su {m['nome']}: {m['cosa']}",
                    f"{m['ora']} memory guard on {m['nome']}: {m['cosa']}",
                )
            )
        elif m := _RE_RIPROVA.match(riga):
            eventi.append(
                L(
                    f"{m['ora']} {m['nome']}: riprova {m['t']} di {m['n']} ({m['classe']})",
                    f"{m['ora']} {m['nome']}: retry {m['t']} of {m['n']} ({m['classe']})",
                )
            )


            pid = per_nome.get(m["nome"].strip())
            if pid in passi:
                passi[pid]["riprova"] = {"t": int(m["t"]), "n": int(m["n"])}
        elif m := _RE_MORTO.match(riga):
            pid = per_nome.get(m["nome"])


            if pid in passi and passi[pid]["stato"] != "riprende":
                passi[pid]["stato"] = "fallito"
        elif m := _RE_LINEA.match(riga):
            pid = per_nome.get(m["nome"])
            if pid in passi:
                passi[pid].update(
                    stato="saltato", nota=L("linea ferma a monte", "line stopped upstream")
                )

                senza_girare.add(pid)
        elif m := _RE_NON_PARTE.match(riga):
            pid = per_nome.get(m["nome"].strip())
            if pid in passi:
                perche = m["perche"].lower()
                if "crediti d'uso" in perche:
                    passi[pid].update(
                        stato="saltato",
                        nota=L(
                            "non parte, un altro stadio coi modelli ha usato i crediti d'uso",
                            "does not start, another model step used the usage credits",
                        ),
                    )
                elif "tempo del run" in perche:
                    passi[pid].update(
                        stato="riprende",
                        nota=L(
                            "tempo del run finito, riprende al giro dopo",
                            "run time is over, resumes next run",
                        ),
                    )
                else:
                    passi[pid].update(stato="riprende", nota=_perche_riprende(m["perche"]))
                senza_girare.add(pid)
        elif _RE_CANCELLO.match(riga):
            for pid, p in passi.items():
                if p["stato"] == "da_fare" and getattr(
                    XPR.CATENA_PER_ID.get(pid), "coi_modelli", False
                ):
                    p.update(
                        stato="saltato",
                        nota=L(
                            "non parte, prima deve chiudere tutto",
                            "does not start, everything must close first",
                        ),
                    )
                    senza_girare.add(pid)
        elif m := _RE_PRECONDIZIONE.match(riga):
            pid = per_nome.get(m["nome"].strip())
            if pid in passi:
                passi[pid].update(
                    stato="saltato",
                    nota=L(
                        "non parte, gli manca qualcosa dagli step prima",
                        "does not start, something from the earlier steps is missing",
                    ),
                )
                senza_girare.add(pid)
        elif m := (_RE_ESITO_MODO.search(riga) or _RE_ESITO_SOLO.search(riga)):
            esito = m.group(1)
    if esito:

        for p in passi.values():
            if p["stato"] in ("in_corso", "ritento"):
                p["stato"] = "fallito"
            elif p["stato"] == "da_fare":
                p.update(
                    stato="saltato",
                    nota=p.get("nota") or L("non partito in questo run", "not started in this run"),
                )
        corrente = None
    if piano_del_run:

        testo_piano = "\n".join(piano_del_run)
        for pid in [pid for pid, p in passi.items() if p["nome"] not in testo_piano]:
            del passi[pid]
    lista = list(passi.values())


    fuori = set(_step_del_run()["fuori"]) & set(passi)
    nel_run = [p for p in lista if p["id"] not in fuori]
    fatti = sum(1 for p in nel_run if p["stato"] in ESITO.STATI_PASSO_CHIUSI)
    denominatore = L(f"{fatti} su {len(nel_run)}", f"{fatti} of {len(nel_run)}")
    if fuori:
        t_x1 = P.PAGINA_RUN
        denominatore += " · " + (
            t_x1["fuori_dal_run_1"]
            if len(fuori) == 1
            else t_x1["fuori_dal_run_n"].format(n=len(fuori))
        )
    out = {
        "tipo": "stadi",
        "passi": lista,
        "eventi": eventi[-20:],
        "denominatore": denominatore,
        "esito": esito,
    }


    if esito or any(p["stato"] in ("fallito", "ritento") for p in lista):
        del_run = []
        for s in ERR.diagnosi_della_rilettura(righe):
            pid = per_nome.get(s["stadio"])
            if pid in passi and passi[pid]["stato"] in ("fallito", "ritento"):
                passi[pid]["diagnosi"] = s["diagnosi"]
            elif pid not in passi:
                del_run.append(s)
        if del_run:
            out["diagnosi_run"] = del_run


    if esito and (note := _note_del_run(righe, passi)):
        out["diagnosi_run"] = [*out.get("diagnosi_run", []), *note]
    if pausa and not esito:
        out["pausa"] = pausa
    if scadenza and not esito:
        out["scadenza"] = scadenza
    if corrente and passi[corrente]["stato"] in ("in_corso", "ritento"):
        p = passi[corrente]
        tipiche = tipiche or {}
        out["corrente"] = {
            "id": corrente,
            "nome": p["nome"],
            "dalle": p.get("inizio"),
            "di_solito_s": tipiche.get(p["nome"]),

            "tetto_s": None if corrente.startswith("l1_") else XPR._timeout_step(p["nome"]),
            "tentativo": p.get("tentativo", 1),
        }
        if tempo_dato.get(corrente):
            out["corrente"]["tempo_dato_s"] = tempo_dato[corrente]
        if _A_LOTTI and corrente in _STATO_LOTTI and _STATO_LOTTI[corrente].exists():




            out["corrente"]["pagato"] = True
            out["corrente"]["lotti_salvati"] = True
    return out


def _leggi_giro(
    cartella: Path,
    solo: str | None,
    poi_ingest: bool,
    finale: str = "ingest",
    run_id: str | None = None,
) -> dict:
    ""



    piano = [p for p in L0R.PIANO if not solo or p.sorgente in solo.split(",")]
    passi = {
        p.nome: {
            "id": p.nome,

            "nome": P.PASSI_GIRO.get(p.nome) or P.nome_fonte(p.sorgente),
            "sorgente": p.sorgente,
            "stato": "da_fare",
            "tentativi": 0,

            "fase": "scarico",
        }
        for p in piano
    }
    if poi_ingest:
        passi["backup-kb"] = {
            "id": "backup-kb",
            "nome": P.PASSI_GIRO["backup-kb"],
            "stato": "da_fare",
            "tentativi": 0,
        }
        passi[finale] = {
            "id": finale,
            "nome": P.PASSI_GIRO[finale],
            "stato": "da_fare",
            "tentativi": 0,
        }
    fine = None

    pause: dict[str, str] = {}

    corsie: dict[str, list[str]] = {}
    non_partite: list[str] = []



    def ora_di(campo: str) -> str | None:
        ts = SR.ora_del_diario(cartella.name, campo)
        return ts.strftime("%Y-%m-%dT%H:%M:%S") if ts else None

    righe_fine: list[list[str]] = []
    for riga in _coda(cartella / "esiti.tsv", 1 << 20):
        campi = riga.split("\t")
        if len(campi) < 3:
            continue
        nome = campi[1]
        if DG.e_riga_di_fine(_campi_dg(campi)):
            righe_fine.append(_campi_dg(campi))
        if nome in passi:



            if campi[2] == "da riprendere":
                passi[nome]["da_riprendere"] = [
                    x.strip()
                    for x in (campi[3] if len(campi) > 3 else "").split(" · ")
                    if x.strip()
                ]
                continue
            if campi[2] == "ripresi":
                passi[nome]["ripresi"] = [
                    x.strip()
                    for x in (campi[3] if len(campi) > 3 else "").split(" · ")
                    if x.strip()
                ]
                continue
            if campi[2] == "lavoro":
                try:
                    passi[nome]["lavoro"] = json.loads(campi[3]) if len(campi) > 3 else None
                except ValueError:
                    passi[nome]["lavoro"] = None
                continue
            if campi[2] in ("fonti non chiuse", "sources not closed"):

                passi[nome]["fonti_non_chiuse"] = [
                    x.strip() for x in (campi[3] if len(campi) > 3 else "").split(",") if x.strip()
                ]
                continue
            if (
                campi[2].startswith(_TENTATIVO)
                or campi[2] in (*_RIPRESO, "rc=0", *_INTERROTTO)
                or (
                    campi[2].startswith(
                        ("NON CHIUSO", "NON LANCIATO", "NOT CLOSED", "NOT LAUNCHED", "rc=")
                    )
                )
            ):
                passi[nome]["ora"] = ora_di(campi[0])
            if campi[2].startswith(_TENTATIVO) and len(campi) > 4:
                try:
                    passi[nome]["durata_totale_s"] = passi[nome].get(
                        "durata_totale_s", 0.0
                    ) + float(campi[4].rstrip("s") or 0)
                except ValueError:
                    pass
        if nome.startswith("corsia:"):
            corsia = nome.split(":", 1)[1]
            if campi[2] in _NON_PARTITA:
                non_partite.append(corsia)
            else:
                corsie[corsia] = [s.strip() for s in campi[2].split(",") if s.strip()]
            continue
        if nome in _FINE:
            fine = campi[2]
        elif nome == "PAUSA":
            prima = (
                campi[3].removeprefix("prima di ").removeprefix("before ") if len(campi) > 3 else ""
            )
            if campi[2] in ("in pausa", "paused"):
                pause[prima] = campi[0]
            else:
                pause.pop(prima, None)
        elif nome in passi and campi[2] in _RIPRESO:

            passi[nome].update(stato="fatto", ripreso=True, nota=campi[3] if len(campi) > 3 else "")
        elif nome in passi and campi[2].startswith(_TENTATIVO):
            rc = campi[3].removeprefix("rc=") if len(campi) > 3 else ""
            p = passi[nome]
            p["tentativi"] = int(campi[2].split(".", 1)[1])
            durata = campi[4].rstrip("s") if len(campi) > 4 else ""
            if rc in _INTERROTTO:
                p.update(stato="interrotto", durata_s=float(durata or 0))
                continue
            ok = rc == "0" or (nome == finale and rc == "2" and not (len(campi) > 5 and campi[5]))
            p.update(stato="fatto" if ok else "ritento", rc=rc, durata_s=float(durata or 0))
        elif nome in passi and campi[2].startswith(("NON CHIUSO DOPO", "NOT CLOSED AFTER")):
            passi[nome]["stato"] = "fallito"
        elif nome in passi and campi[2] == L0R.RIGA_DIARIO_SALTATO:



            passi[nome].update(
                stato=ESITO.STATO_PASSO_SALTATO,
                nota=(P.PASSO_SALTATO["motivi"].get(nome) or P.PASSO_SALTATO["motivo"]),
            )
        elif nome == "backup-kb" and "backup-kb" in passi:

            passi[nome]["stato"] = {
                "rc=0": "fatto",
                "INTERRUPTED": "interrotto",
                "INTERROTTO": "interrotto",
            }.get(campi[2], "fallito")
        elif (
            nome == finale
            and finale in passi
            and campi[2].startswith(("NON LANCIATO", "NOT LAUNCHED"))
        ):
            passi[nome].update(stato="saltato", nota=campi[2])
    lista = list(passi.values())
    aperti = ("da_fare", "ritento")


    correnti: list[tuple[str | None, dict]] = []
    if fine is None:
        for corsia, ids in corsie.items():
            cur = next((passi[i] for i in ids if i in passi and passi[i]["stato"] in aperti), None)
            if cur:
                correnti.append((corsia, cur))
        if not correnti:
            cur = next((p for p in lista if p["stato"] in aperti), None)
            if cur:
                correnti.append((None, cur))
    out = {"tipo": "giro", "passi": lista, "fine": fine}

    letta = DG.leggi_fine(righe_fine[-1] if righe_fine else None)
    out["fine_letta"] = {
        "presente": letta.presente,
        "fermato": letta.fermato,
        "non_chiusi": list(letta.non_chiusi),
        "ora": ora_di(letta.ora) if letta.ora else None,
        **_giro_dopo(righe_fine[-1] if righe_fine else None),
    }
    for p in lista:
        p.setdefault("da_riprendere", [])
        p.setdefault("ripresi", [])
        p.setdefault("lavoro", None)
        if p.get("durata_totale_s") is None and p.get("durata_s") is not None:
            p["durata_totale_s"] = p["durata_s"]


    per_fonte: dict[str, list[str]] = {}
    for p in lista:
        if p.get("sorgente"):
            per_fonte.setdefault(p["sorgente"], []).append(p["stato"])


    chiuse = sum(all(s in ESITO.STATI_FONTE_CHIUSA for s in stati) for stati in per_fonte.values())
    out["denominatore"] = P.una_o_piu(P.ESITO_RUN, "denominatore_fonti", len(per_fonte)).format(
        a=chiuse, b=len(per_fonte)
    )
    descritti = []
    for corsia, cur in correnti:
        log = cartella / "log" / f"{cur['id']}.log"

        if not log.exists() or cur["id"] in pause:
            continue
        cur["stato"] = "in_corso"
        testa = [x for x in _coda(log, 1 << 16) if x.startswith(("── tentativo ", "── attempt "))]
        dalle = testa[-1].split(" · ")[1] if testa else None
        descritti.append(
            {
                "id": cur["id"],
                "nome": cur["nome"],
                "corsia": corsia,
                "dalle": dalle,

                "da_s": round(_trascorso(dalle, time.time())) if dalle else None,
                "tentativo": cur["tentativi"] + 1,

                "ultimo_segno_s": round(time.time() - log.stat().st_mtime),
            }
        )


    if any(d["ultimo_segno_s"] > 15 * 60 for d in descritti):
        chi = _pipeline_al_lavoro(run_id)
        for d in descritti:
            if d["ultimo_segno_s"] > 15 * 60:
                d["al_lavoro"] = chi
    if descritti:

        out["corrente"] = min(descritti, key=lambda d: d.get("dalle") or "99")
        out["correnti"] = descritti
        if out["corrente"]["id"] == finale:
            righe = _dall_ultimo_tentativo(_coda(cartella / "log" / f"{finale}.log", 1 << 21))

            out["dentro"] = [_leggi_orchestratore(righe, finale, None)]


    in_corso = {d["id"] for d in descritti}
    for p in lista:

        if p["id"] in in_corso or p["stato"] in (
            "da_fare",
            "interrotto",
            "saltato",
            ESITO.STATO_PASSO_SALTATO,
        ):
            continue
        esame = ERR.esame_del_passo(cartella, p["id"])
        if esame["diagnosi"]:
            p["diagnosi"] = esame["diagnosi"]
        if esame["avvisi"]:
            p["avvisi"] = esame["avvisi"]



        if p["stato"] == "fatto" and (rimandi := _rimandi_del_passo(cartella, p["id"])):
            p["avvisi"] = [*p.get("avvisi", []), *rimandi]


    del_run = ERR.avvisi_del_run(cartella)



    fin = passi.get(finale) if poi_ingest else None
    if fin and fin["id"] not in in_corso and fin["stato"] in ("fatto", "fallito", "ritento"):
        if righe_fin := _coda(cartella / "log" / f"{finale}.log", 1 << 21):
            catena = {p["id"]: p for p in _leggi_orchestratore(righe_fin, finale, None)["passi"]}
            del_run = [*del_run, *_note_del_run(righe_fin, catena)]
    if del_run:
        out["diagnosi_run"] = del_run
    if corsie:
        out["corsie"] = [
            {
                "nome": corsia,
                "passi": ids,
                "fatti": sum(
                    1 for i in ids if i in passi and passi[i]["stato"] in ESITO.STATI_PASSO_CHIUSI
                ),
                "totale": len(ids),
                "corrente": next((d["id"] for d in descritti if d["corsia"] == corsia), None),
            }
            for corsia, ids in corsie.items()
        ]
        out["corsie_non_partite"] = non_partite
    if pause and fine is None:

        out["pausa"] = {
            "dal": min(pause.values()),
            "prima_di": sorted(pause),
            "attivi": [d["id"] for d in descritti],
        }

    import sb_pagina_run as SPR

    out["fonti"] = SPR.fonti_del_giro(out)
    return out



_CHIUSI = ESITO.STATI_PASSO_CHIUSI


def _secondi_dall_iso(iso: str | None, adesso: float) -> float | None:
    ""
    try:
        return max(0.0, adesso - datetime.strptime(str(iso)[:19], "%Y-%m-%dT%H:%M:%S").timestamp())
    except (TypeError, ValueError):
        return None


def _trascorso(dalle: str | None, adesso: float) -> float:
    ""
    if not dalle:
        return 0.0
    anno = datetime.fromtimestamp(adesso).year
    try:
        t = datetime.strptime(f"{anno}/{dalle}", "%Y/%d/%m %H:%M:%S").timestamp()
    except ValueError:
        return 0.0
    if t > adesso + 86400:

        t = datetime.strptime(f"{anno - 1}/{dalle}", "%Y/%d/%m %H:%M:%S").timestamp()
    return max(0.0, adesso - t)


def previsione(
    av: dict | None,
    durate: dict[str, float],
    adesso: float | None = None,
    inizio: str | None = None,
) -> dict | None:
    ""






    if not av:
        return None
    adesso = time.time() if adesso is None else adesso
    senza: list[str] = []
    mai_misurati: list[str] = []



    oltre: list[dict] = []
    dopo: float | None = None
    scarico = None
    passi = {p["id"]: p for p in av.get("passi", [])}
    finale = None
    if av.get("tipo") == "giro":
        correnti = {c["id"]: c for c in av.get("correnti") or []}
        if not correnti and av.get("corrente"):
            correnti = {av["corrente"]["id"]: av["corrente"]}
        ids_l0 = [p["id"] for p in av.get("passi", []) if p.get("sorgente")]
        corsie = [c["passi"] for c in av.get("corsie") or []] or [ids_l0]
        resti: list[float | None] = []
        for ids in corsie:
            resto: float | None = 0.0
            for i in ids:
                p = passi.get(i)
                if not p or p["stato"] in _CHIUSI:
                    continue
                tipica = durate.get(f"l0:{i}")
                if tipica is None:
                    senza.append(p["nome"])
                    resto = None
                    continue
                gia = _trascorso((correnti.get(i) or {}).get("dalle"), adesso)
                if gia > _oltre_il_solito(tipica):
                    oltre.append(
                        {"nome": p["nome"], "da_s": round(gia), "di_solito_s": round(tipica)}
                    )
                    resto = None
                    continue
                if resto is not None:
                    resto += max(0.0, tipica - gia)
            resti.append(resto)
        scarico = (
            None
            if any(r is None for r in resti)
            else max((r for r in resti if r is not None), default=0.0)
        )



        intero = durate.get("l0_download")
        aperti = [p for p in av.get("passi", []) if p.get("sorgente") and p["stato"] not in _CHIUSI]
        gia_run = _secondi_dall_iso(inizio, adesso)
        if (
            scarico is not None
            and intero
            and aperti
            and gia_run is not None
            and not any(p.get("ripreso") for p in av.get("passi", []))
        ):
            scarico = max(scarico, float(intero) - gia_run)
        finale = next((passi[i] for i in ("tutto", "ingest") if i in passi), None)
        dentro = (av.get("dentro") or [None])[0]
    else:
        dentro = av
    rilettura = None
    dal_vero = False

    modelli_per_fase: dict[str, float] = {}
    alla_scadenza = False




    tagliate: set[str] = set()
    dal_ritmo: dict | None = None

    fermi: list[dict] = []


    per_fase: dict[str, float | None] = {}
    fase_di = _fase_dello_stadio()
    modo = (finale or {}).get("id")
    if (finale is None and av.get("tipo") != "giro") or (finale and finale["stato"] not in _CHIUSI):
        fatti = {p["id"] for p in (dentro or {}).get("passi", []) if p.get("stato") in _CHIUSI}
        perimetro = (
            XPR.perimetro(modo)
            if modo in MODI
            else [
                XPR.CATENA_PER_ID[p["id"]]
                for p in (dentro or {}).get("passi", [])
                if p["id"] in XPR.CATENA_PER_ID
            ]
        )
        corrente = (dentro or {}).get("corrente") or {}
        rilettura, dopo = 0.0, 0.0
        della_catena = _durate_della_catena(corrente)










        ids_catena = [s.id for s in perimetro]
        stato_di = {p["id"]: p.get("stato") for p in (dentro or {}).get("passi", [])}
        al_turno = ("in_corso", "ritento", "fatto", "fallito", "riprende")
        partiti = [i for i, sid in enumerate(ids_catena) if stato_di.get(sid) in al_turno]
        passati = set(ids_catena[: max(partiti)]) if partiti else set()
        for s in perimetro:
            if s.id in fatti or s.id in passati:
                continue
            fase = fase_di.get(s.id, "")
            per_fase.setdefault(fase, 0.0)
            tipica = durate.get(s.nome)
            if not s.coi_modelli and s.id in della_catena:
                tipica = della_catena[s.id]

            if s.coi_modelli and s.id == corrente.get("id") and corrente.get("da_s") is not None:
                dal_passo = _resto_dal_passo(s.id, corrente)
                if dal_passo is not None:
                    dal_vero = True
                    dal_ritmo = {
                        "stadio": s.id,
                        "nome": P.nome_stadio(s.id, s.nome),
                        "fase": fase,
                        "restano_s": dal_passo,

                        "finora": bool(_ritmo_dal_passo(s.id, corrente).get("finora")),
                    }
                    dato = corrente.get("tempo_dato_s")
                    if dato:


                        tetto = max(0.0, float(dato) - float(corrente["da_s"]))


                        dal_ritmo["fermata_s"] = tetto
                        if dal_passo > tetto:
                            dal_passo, alla_scadenza = tetto, True
                            tagliate.add(fase)
                    else:
                        modelli_per_fase[fase] = modelli_per_fase.get(fase, 0.0) + dal_passo
                    if rilettura is not None:
                        rilettura += dal_passo
                    if per_fase[fase] is not None:
                        per_fase[fase] += dal_passo
                    continue
                fermo = _fermo_dal(s.id, corrente)
                if fermo is not None:
                    dal_ritmo = {
                        "stadio": s.id,
                        "nome": P.nome_stadio(s.id, s.nome),
                        "fase": fase,
                        "fermo_dal": fermo,
                    }
                    dato = corrente.get("tempo_dato_s")
                    if dato:


                        tetto = max(0.0, float(dato) - float(corrente["da_s"]))
                        dal_ritmo["fermata_s"] = tetto
                        alla_scadenza = True
                        tagliate.add(fase)
                        if rilettura is not None:
                            rilettura += tetto
                        if per_fase[fase] is not None:
                            per_fase[fase] += tetto
                    elif isinstance(dentro, dict) and XPR.leggi_scadenza(dentro.get("scadenza")):


                        resto = max(0.0, XPR.leggi_scadenza(dentro.get("scadenza")) - adesso)

                        dal_ritmo["fermata_s"] = resto
                        alla_scadenza = True
                        tagliate.add(fase)
                        modelli_per_fase[fase] = modelli_per_fase.get(fase, 0.0) + resto
                        if rilettura is not None:
                            rilettura += resto
                        if per_fase[fase] is not None:
                            per_fase[fase] += resto
                    else:

                        fermi.append(dal_ritmo)
                        rilettura = None
                        per_fase[fase] = None
                    continue
            if s.id == corrente.get("id") and corrente.get("da_s") is not None and tipica:

                gia = float(corrente["da_s"])
                if gia > _oltre_il_solito(tipica):
                    oltre.append(
                        {
                            "nome": P.nome_stadio(s.id, s.nome),
                            "da_s": round(gia),
                            "di_solito_s": round(tipica),
                        }
                    )
                    rilettura = None
                    per_fase[fase] = None
                    continue
                tipica = max(0.0, tipica - gia)

                if s.coi_modelli and corrente.get("tempo_dato_s"):
                    tetto = max(0.0, float(corrente["tempo_dato_s"]) - gia)
                    if tipica > tetto:
                        tipica, alla_scadenza = tetto, True
                        tagliate.add(fase)
            elif tipica is not None:
                dopo += tipica
            if tipica is None:
                if s.coi_modelli:
                    senza.append(P.nome_stadio(s.id, s.nome))
                    rilettura = None
                    per_fase[fase] = None
                else:

                    mai_misurati.append(P.nome_stadio(s.id, s.nome))
                continue
            if s.coi_modelli and not (s.id == corrente.get("id") and corrente.get("tempo_dato_s")):
                modelli_per_fase[fase] = modelli_per_fase.get(fase, 0.0) + tipica
            if rilettura is not None:
                rilettura += tipica
            if per_fase[fase] is not None:
                per_fase[fase] += tipica
        if dal_ritmo is not None:



            ids = [s.id for s in perimetro]
            dopo_di_lui = (
                ids[ids.index(dal_ritmo["stadio"]) + 1 :] if dal_ritmo["stadio"] in ids else []
            )
            dal_ritmo["poi"] = [
                P.nome_stadio(s.id, s.nome)
                for s in perimetro
                if s.id in dopo_di_lui
                and s.coi_modelli
                and s.id not in fatti
                and fase_di.get(s.id, "") == dal_ritmo["fase"]
            ]




    limite = (
        XPR.leggi_scadenza((dentro or {}).get("scadenza")) if isinstance(dentro, dict) else None
    )
    if limite is not None and rilettura is not None and rilettura > max(0.0, limite - adesso):
        da_togliere = rilettura - max(0.0, limite - adesso)
        for f, dei_modelli in modelli_per_fase.items():
            tolto = min(dei_modelli, da_togliere, per_fase.get(f) or 0.0)
            if tolto > 0:
                per_fase[f] -= tolto
                rilettura -= tolto
                da_togliere -= tolto
                alla_scadenza = True
                tagliate.add(f)
    noti = [x for x in (scarico, rilettura) if x is not None]
    completa = not senza and not oltre and not fermi
    restano = sum(noti) if noti and completa else None


    passato = _secondi_dall_iso(inizio, adesso)
    frazione = (
        round(passato / (passato + restano), 3)
        if restano is not None and passato is not None and passato + restano > 0
        else None
    )
    nomi_fase = {f["id"]: f["nome"] for f in P.FASI}
    out = {
        "scarico_s": round(scarico) if scarico is not None else None,
        "rilettura_s": round(rilettura) if rilettura is not None else None,
        "restano_s": round(restano) if restano is not None else None,
        "fine_prevista": _iso(adesso + restano) if restano is not None else None,
        "senza_stima": sorted(set(senza)),
        "come": L(
            "dal passo a cui legge adesso e dalle durate tipiche dei giri passati",
            "from the pace it is reading at now and the typical durations of past runs",
        )
        if dal_vero
        else L("dalle durate tipiche dei giri passati", "from the typical durations of past runs"),
        "frazione_tempo": frazione,
        "fasi": [
            {
                "fase": nomi_fase.get(f, f),
                "restano_s": round(r) if r is not None else None,

                "alla_scadenza": f in tagliate,
            }
            for f, r in per_fase.items()
        ],
    }
    if dal_ritmo is not None:


        out["dal_ritmo"] = {
            "stadio": dal_ritmo["stadio"],
            "nome": dal_ritmo["nome"],
            "fase": nomi_fase.get(dal_ritmo["fase"], dal_ritmo["fase"]),
            "poi": dal_ritmo.get("poi") or [],
        }
        if dal_ritmo.get("restano_s") is not None:
            out["dal_ritmo"]["restano_s"] = round(dal_ritmo["restano_s"])
            if dal_ritmo.get("finora"):
                out["dal_ritmo"]["finora"] = True
            out["dal_ritmo"]["fine"] = _iso(adesso + dal_ritmo["restano_s"])
        if dal_ritmo.get("fermo_dal") is not None:

            out["dal_ritmo"]["fermo_dal"] = _iso(dal_ritmo["fermo_dal"])
        if dal_ritmo.get("fermata_s") is not None:
            out["dal_ritmo"]["fermata"] = _iso(adesso + dal_ritmo["fermata_s"])
    if alla_scadenza and restano is not None:

        out["alla_scadenza"] = True
    if mai_misurati:

        out["mai_misurati"] = sorted(set(mai_misurati))
        out["frase_mai_misurati"] = L(
            f"{_in_fila(sorted(set(mai_misurati)))} non ha ancora una durata misurata e resta fuori dal conto.",
            f"{_in_fila(sorted(set(mai_misurati)))} has no measured duration yet and stays out of the count.",
        )
    if oltre:
        o = oltre[0]
        frase = L(
            f"Fine non prevedibile. {o['nome']} gira da {durata(o['da_s'])}, di solito dura "
            f"{durata(o['di_solito_s'])}.",
            f"End not predictable. {o['nome']} has been running for {durata(o['da_s'])}, usually takes {durata(o['di_solito_s'])}.",
        )
        if dopo and not senza:
            frase += L(
                f" Gli step dopo di solito durano {durata(dopo)}.",
                f" The steps after usually take {durata(dopo)}.",
            )
        if senza:
            frase += L(
                f" Anche {' e '.join(sorted(set(senza)))} non ha ancora una durata misurata.",
                f" {' and '.join(sorted(set(senza)))} doesn't have a measured duration yet either.",
            )
        out["oltre_il_solito"] = oltre
        out["frase"] = frase
    elif fermi:
        f0 = fermi[0]
        import sb_pagina_run as SPR

        quando = datetime.fromtimestamp(f0["fermo_dal"]).strftime("%H:%M")

        if giorno := SPR.giorno_di(f0["fermo_dal"], adesso):
            quando = f"{quando}, {giorno}"
        out["frase"] = L(
            f"Fine non prevedibile. {f0['nome']} non riceve risposte dalle {quando}.",
            f"End not predictable. {f0['nome']} has received no answers since {quando}.",
        )
    return out



_PASSO_LETTI_MIN = 50
_PASSO_SECONDI_MIN = 600


def _durate_della_catena(corrente: dict) -> dict[str, float]:
    ""




    passo = XPR.CATENA_PER_ID.get(str(corrente.get("id") or ""))
    if passo is None or not passo.coi_modelli or not corrente.get("tempo_dato_s"):
        return {}
    try:
        return {k: float(v) for k, v in XPR.durate_misurate().items()}

    except Exception:  # noqa: BLE001
        return {}


def _conto_dello_stadio(stadio: str) -> tuple[int, float] | None:
    ""

    try:
        d = json.loads(_file_stima().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    stadi = d.get("stadi") if isinstance(d, dict) else None
    for x in stadi if isinstance(stadi, list) else []:
        if not isinstance(x, dict) or x.get("id") != stadio:
            continue
        conto = x.get("conto") if isinstance(x.get("conto"), dict) else {}
        try:
            dal = datetime.fromisoformat(str(conto.get("quando"))).timestamp()
        except (TypeError, ValueError):
            return None
        n = x.get("richieste")
        return (n, dal) if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None
    return None



_RITMO_FINESTRA_S = 3600




_RITMO_ULTIMO: dict = {}


def _ritmo_dal_passo(stadio: str, corrente: dict, adesso: float | None = None) -> dict:
    ""








    adesso = time.time() if adesso is None else adesso
    u = _RITMO_ULTIMO
    if (
        u.get("corrente") is corrente
        and u.get("stadio") == stadio
        and abs(adesso - u["adesso"]) < 5
    ):
        return u["valore"]
    try:
        valore = _ritmo_letto(stadio, corrente, adesso)

    except Exception as e:  # noqa: BLE001

        print(
            F(
                f"ritmo di {stadio} non calcolato: {type(e).__name__}: {e}",
                f"pace of {stadio} not computed: {type(e).__name__}: {e}",
            ),
            file=sys.stderr,
        )
        valore = {}
    _RITMO_ULTIMO.clear()
    _RITMO_ULTIMO.update(corrente=corrente, stadio=stadio, adesso=adesso, valore=valore)
    return valore


def _ritmo_letto(stadio: str, corrente: dict, adesso: float) -> dict:
    ""
    gia = float(corrente.get("da_s") or 0)
    letti = int((corrente.get("avanzamento") or {}).get("letti") or 0)

    if gia < _PASSO_SECONDI_MIN or "avanzamento" not in corrente:
        return {}
    partito = adesso - gia
    conto = _conto_dello_stadio(stadio)
    dal = min(conto[1], partito) if conto is not None else partito
    tempi, salvato = _tempi_delle_risposte(stadio, dal)
    del_passo = [t for t in tempi if t >= partito]



    if (
        gia >= _RITMO_FINESTRA_S
        and not any(t >= adesso - _RITMO_FINESTRA_S for t in del_passo)
        and salvato < adesso - _RITMO_FINESTRA_S
    ):
        return {"fermo_dal": del_passo[-1] if del_passo else partito}
    if conto is None or letti < _PASSO_LETTI_MIN or not del_passo:
        return {}
    richieste, dal_conto = conto
    mancano = richieste - sum(t >= dal_conto for t in tempi)
    if mancano <= 0:
        return {}
    primo = del_passo[0]
    if adesso - primo >= _RITMO_FINESTRA_S:
        nell_ora = sum(t >= adesso - _RITMO_FINESTRA_S for t in del_passo)
        if not nell_ora:


            return {}
        return {"resto": mancano * _RITMO_FINESTRA_S / nell_ora}
    if len(del_passo) >= _PASSO_LETTI_MIN:

        return {"resto": mancano * max(adesso - primo, 1.0) / len(del_passo), "finora": True}
    return {}


def _resto_dal_passo(stadio: str, corrente: dict) -> float | None:
    ""





    return _ritmo_dal_passo(stadio, corrente).get("resto")


def _fermo_dal(stadio: str, corrente: dict) -> float | None:
    ""

    return _ritmo_dal_passo(stadio, corrente).get("fermo_dal")


def _oltre_il_solito(tipica: float) -> float:
    ""
    return tipica * 1.5 + 60


def _durate_dei_modelli_dal_foglio() -> dict[str, float]:
    ""



    run = _stima_salvata_del_run() or {}
    out: dict[str, float] = {}
    for s in run.get("step") or []:
        if not isinstance(s, dict) or not isinstance(s.get("s"), int | float):
            continue
        passo = XPR.CATENA_PER_ID.get(str(s.get("id") or ""))
        if passo is None or not passo.coi_modelli:
            continue
        out[passo.id] = float(s["s"])
        out[passo.nome] = float(s["s"])
    return out


def _durate_per_previsione() -> dict[str, float]:
    ""
    cache, _testo = _carica_cache()

    durate: dict[str, list[float]] = {
        k: list(v)
        for k, v in ((cache.get("vivo") or {}).get("durate") or cache.get("durate") or {}).items()
    }
    for d in _diari_l0():
        if d["status"] == "success" and isinstance(d.get("duration_s"), int | float):
            durate.setdefault(f"l0:{d['passo']}", []).append(float(d["duration_s"]))
    mediane = {k: statistics.median(v[-Indice.DURATE_TENUTE :]) for k, v in durate.items() if v}

    try:
        return {**mediane, **SR.durate_per_previsione(), **_durate_dei_modelli_dal_foglio()}
    except Exception:  # noqa: BLE001
        return mediane



_SENZA_FONTI = "-"


def avanzamento(run: dict) -> dict:
    ""

    comando = _comando_interno(run.get("comando", ""))
    argv = comando.split()
    solo = (
        argv[argv.index("--solo") + 1]
        if "--solo" in argv and argv.index("--solo") + 1 < len(argv)
        else None
    )
    if "sb-full.py" in comando and "--solo-scarico" in comando:
        out = _leggi_giro(
            Path(run.get("cartella") or Path(run["log"]).parent),
            solo,
            False,
            run_id=run.get("run_id"),
        )
    elif "sb-full.py" in comando and "--dopo-abbonamento" in comando:


        out = _leggi_giro(
            Path(run.get("cartella") or Path(run["log"]).parent),
            _SENZA_FONTI,
            True,
            "tutto",
            run_id=run.get("run_id"),
        )
    elif "sb-full.py" in comando:
        finale = "tutto" if "--modo tutto" in comando else "ingest"
        out = _leggi_giro(
            Path(run.get("cartella") or Path(run["log"]).parent),
            None,
            True,
            finale,
            run_id=run.get("run_id"),
        )
    elif "xs-l0-refresh.py" in comando:
        out = _leggi_giro(
            Path(run.get("cartella") or Path(run["log"]).parent),
            solo,
            "--poi-ingest" in argv,
            run_id=run.get("run_id"),
        )
    else:
        modo = next((m for m in MODI if f"--{m}" in argv), None)


        i = argv.index("--solo-stadio") if "--solo-stadio" in argv else -1
        stadio = argv[i + 1] if 0 <= i < len(argv) - 1 else None
        if stadio not in XPR.CATENA_PER_ID:
            stadio = None
        out = _leggi_orchestratore(_coda(Path(run["log"]), 1 << 21), modo, stadio or solo)
    if run.get("vivo"):

        if out.get("tipo") == "stadi":
            _segni_dello_step(out, run.get("run_id"), Path(run["log"]))
        elif out.get("dentro"):
            finale = (out.get("corrente") or {}).get("id")
            cartella = Path(run.get("cartella") or Path(run["log"]).parent)
            _segni_dello_step(
                out["dentro"][0], run.get("run_id"), cartella / "log" / f"{finale}.log"
            )
    battito = Path(run["log"]).with_suffix(".battito")
    if battito.exists():
        try:
            b = json.loads(battito.read_text())
            out["custode"] = {
                "battito_s": round(time.time() - battito.stat().st_mtime),
                "dormito_s": b.get("dormito_s"),
            }
        except (OSError, ValueError):
            pass
    return out





def sonno_e_corrente() -> dict:
    ""

    out = {
        "coperchio": L("non misurato", "not measured"),
        "alimentazione": L("non misurata", "not measured"),
        "carica": None,
    }
    try:
        g = subprocess.run(["pmset", "-g"], capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"SleepDisabled\s+(\d)", g)
        out["coperchio"] = (
            L("sveglio", "awake") if m and m.group(1) == "1" else L("dorme", "asleep")
        )
        b = subprocess.run(
            ["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5
        ).stdout
        out["alimentazione"] = L("rete", "mains") if "AC Power" in b else L("batteria", "battery")
        if m := re.search(r"(\d+)%", b):
            out["carica"] = int(m.group(1))
    except (subprocess.SubprocessError, OSError):
        pass
    return out





def _custode():
    ""
    return sys.modules.get("sb_run") or _carica("sb_run", SB_RUN)


def rimasti_del_run(run_id: str) -> list[int]:
    ""
    return sorted(_custode().albero(None, f"SBK_RUN_ID={run_id}".encode()))


def cmd_pulisci(run_id: str) -> dict:
    ""

    run = next((r for r in _runs() if r["run_id"] == run_id), None)
    if run is None or run["vivo"]:
        return {
            "ok": False,
            "errore": L("si puliscono solo i run finiti", "only finished runs can be cleaned"),
        }
    vivi = _custode().ferma_albero(f"SBK_RUN_ID={run_id}".encode())
    return {"ok": not vivi, "rimasti": vivi}


def cmd_run(run_id: str) -> dict:
    ""


    runs, runs_terminale = _runs(), _runs_da_terminale()
    run = next((r for r in [*runs, *runs_terminale] if r["run_id"] == run_id), None)
    if run is None:
        return {"ok": False, "errore": L(f"run sconosciuto: {run_id}", f"unknown run: {run_id}")}
    av = avanzamento(run)
    if run.get("vivo"):
        av["previsione"] = previsione(av, _durate_per_previsione(), inizio=run.get("inizio"))
    out = {
        "ok": True,
        "run": {**run, "nome": _nome_run(run)},
        "avanzamento": av,
        "riga": _riga_avanzamento(av),
        "comandi": comandi_del_run(run, av) if run.get("vivo") else None,
    }


    if run.get("vivo"):
        try:
            out["notifiche"] = notifiche_del_run(run, runs, runs_terminale)
        except Exception as e:  # noqa: BLE001
            out["notifiche_errore"] = type(e).__name__
    return out


def cmd_log(run_id: str, n: int) -> dict:
    run = next(
        (r for r in [*_runs(), *_scarichi_soli(), *_runs_da_terminale()] if r["run_id"] == run_id),
        None,
    )
    if run is None:
        return {"ok": False, "errore": L(f"run sconosciuto: {run_id}", f"unknown run: {run_id}")}
    try:
        testo = Path(run["log"]).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as e:
        if run.get("da_terminale"):
            return {
                "ok": True,
                "vivo": False,
                "righe": [
                    L(
                        "Lanciata da un terminale. Il registro sta dove l'ha scritto chi l'ha lanciata.",
                        "Launched from a terminal. The log is where whoever launched it wrote it.",
                    )
                ],
            }
        return {"ok": False, "errore": str(e)}
    return {"ok": True, "vivo": run["vivo"], "righe": [ERR.pulisci_registro(r) for r in testo[-n:]]}





#: the dry runs of the three paid steps, with the flags the run uses with the key (SBK): they print the documents and
#: the expected cost of the batch
STIMA_ARGOMENTI = {
    "l3_extract": ["--dry-run", "--all-sources", "--incremental", "--batch-api"],
    "l3_extract_rel": ["--dry-run", "--incremental", "--batch-api"],
    "l3_deep_extract": ["--dry-run", "--incremental", "--batch-api"],
}




STIMA_ALTRI: dict[str, list[str]] = {}


def stadi_della_stima() -> list[str]:
    ""

    return [
        p.id
        for p in XPR.CATENA
        if p.coi_modelli and (p.id in STIMA_ARGOMENTI or p.id in STIMA_ALTRI)
    ]




_RE_DOCUMENTI = {
    "l3_extract": (re.compile(r"Batch progress: \d+/\d+ processed, (\d+) remaining"),),
    "l3_extract_rel": (re.compile(r"New to process:\s+([\d,]+)"),),
    "l3_deep_extract": (re.compile(r"New to process:\s+([\d,]+)"),),
}

_RE_LETTI = {
    "l3_extract": (re.compile(r"Batch progress: (\d+)/\d+ processed"),),
    "l3_extract_rel": (re.compile(r"^Cached:\s+([\d,]+)"),),
    "l3_deep_extract": (re.compile(r"^Cached \(pass 1\):\s+([\d,]+)"),),
}

_RE_RICHIESTE = {
    "l3_extract": (re.compile(r"^Requests:\s+([\d,]+)"),),
    "l3_extract_rel": (re.compile(r"^Requests:\s+([\d,]+)"),),
    "l3_deep_extract": (re.compile(r"^Est\. chunks:\s+([\d,]+)"),),
}

_RE_NIENTE_DA_LEGGERE: dict[str, re.Pattern] = {}



STIMA_ALTRI["plaud_letture"] = ["--dry-run", "--abbonamento"]
_RE_DOCUMENTI["plaud_letture"] = (
    re.compile(r"letture di Plaud: \d+ in coda, (\d+) in questo giro"),
)
_RE_RICHIESTE["plaud_letture"] = _RE_DOCUMENTI["plaud_letture"]


_NOTE_STIMA_ALMENO: Coppie = {
    "plaud_letture": (
        "Almeno: nessun lotto aperto, contate le registrazioni che il giro di Plaud mette nel lotto nuovo dentro il "
        "run, più quelle che lo scarico porta.",
        "At least: no open batch, counted the recordings the Plaud run puts in the new batch during the run, plus "
        "those the download brings.",
    ),
}
NOTE_STIMA_ALMENO = scegli(_NOTE_STIMA_ALMENO)


_RE_DOCUMENTI["l3_temi_riunioni"] = (
    re.compile(r"da leggere col modello in questo giro: (\d+) conversazioni"),
)
_RE_RICHIESTE["l3_temi_riunioni"] = (
    re.compile(r"da leggere col modello in questo giro: \d+ conversazioni, (\d+) richieste"),
)


_RE_DOLLARI = {
    "l3_extract": (re.compile(r"Est\. batch cost: \$([\d.]+)"),),
    "l3_extract_rel": (re.compile(r"Est\. batch cost: \$([\d.]+)"),),
    "l3_deep_extract": (re.compile(r"Est\. total cost:\s+\$([\d.]+)"),),
}
_RE_RESTANTI_EXTRACT = re.compile(r"Batch progress: \d+/\d+ processed, (\d+) remaining")


def _dollari_veri(pid: str, righe: list[str]) -> float | None:
    """The expected cost of a paid step from its dry run, in dollars; None when the dry run doesn't print it."""
    if pid not in _RE_DOLLARI:
        return None
    if pid == "l3_extract":
        restanti = _primo((_RE_RESTANTI_EXTRACT,), righe)
        if restanti is not None and int(restanti) == 0:
            return 0.0
    dollari = _primo(_RE_DOLLARI[pid], righe)
    return float(dollari) if dollari is not None else None


def _file_stima() -> Path:
    return SYSTEM / "secondbrain-app-stima.json"


def _primo(regole: tuple[re.Pattern, ...], righe: list[str]) -> str | None:
    for rx in regole:
        for r in righe:
            if m := rx.search(r.strip()):
                return m.group(1)
    return None


def _intero_o_none(x: str | None) -> int | None:
    try:
        return int(str(x).replace(",", "").replace(".", "")) if x is not None else None
    except ValueError:
        return None


def _costante(file: Path, nome: str):
    ""
    import ast

    try:
        for nodo in ast.parse(file.read_text(encoding="utf-8")).body:
            if isinstance(nodo, ast.Assign) and any(
                getattr(x, "id", None) == nome for x in nodo.targets
            ):
                return ast.literal_eval(nodo.value)
    except (OSError, ValueError, SyntaxError):
        return None
    return None



_RE_INGRESSI_UGUALI = re.compile(r"(?i)Inputs unchanged")


_NOTE_STIMA: Coppie = {
    "l3_extract": (
        "Contati i documenti ancora senza risposta, pezzi dei testi lunghi compresi.",
        "Counted the documents still without a response, including the pieces of long transcripts.",
    ),
    "l3_extract_rel": (
        "Contati i documenti ancora senza risposta, tutti i pezzi dei testi lunghi.",
        "Counted the documents still without a response, all the pieces of the long transcripts.",
    ),
    "l3_deep_extract": (
        "Contati i testi lunghi con un pezzo ancora senza risposta, più l'unione dei pezzi.",
        "Counted the long texts with a piece still without a response, plus the merge of the pieces.",
    ),

    "plaud_letture": (
        "Contate le registrazioni del lotto aperto di Plaud ancora senza lettura, una chiamata per registrazione.",
        "Counted the recordings of the open Plaud batch still without a reading, one call per recording.",
    ),
    "l3_temi_riunioni": (
        "Contate le riunioni da dividere in temi in questo giro, al più 50, con le chiamate per le riunioni lunghe.",
        "Counted the meetings to split into topics in this run, at most 50, with the calls for the long meetings.",
    ),
}
NOTE_STIMA = scegli(_NOTE_STIMA)
_NOTA_INGRESSI_UGUALI: Coppie = {
    "valore": (
        "Gli ingressi sono quelli dell'ultimo giro vero, lo step si salterebbe e non c'è niente da leggere.",
        "The inputs are those of the last real run, the step would be skipped and there is nothing to read.",
    )
}
NOTA_INGRESSI_UGUALI = scegli(_NOTA_INGRESSI_UGUALI)["valore"]



_COME_ABBONAMENTO: Coppie = {
    "valore": (
        "contando i documenti, sugli abbonamenti, senza spesa",
        "counting the documents, using your subscriptions, at no cost",
    )
}
COME_ABBONAMENTO = scegli(_COME_ABBONAMENTO)["valore"]
#: how the estimate counts in SBK, which pays the steps with the models with one key
COME_CHIAVE = "Sonnet with the Batch API, at half price, with Anthropic's metered API key"


def _stima_di(pid: str, timeout_s: int = 600) -> dict:
    ""

    script = XPR.SCRIPTS.get(pid)
    nome = P.nome_stadio(pid, pid)
    if script is None or not Path(script).exists():
        return {"id": pid, "nome": nome, "errore": L("manca lo script", "the script is missing")}



    # with the key (SBK): the dry run of the batch the run sends, which also prints the cost
    argomenti = (
        list(STIMA_ARGOMENTI[pid])
        if pid in STIMA_ARGOMENTI
        else list(STIMA_ALTRI[pid])
        if pid in STIMA_ALTRI
        else ["--dry-run", *XPR.argomenti_dello_stadio(pid)]
    )
    conto_json = None
    if XPR._conosce(pid, "--json"):
        SYSTEM.mkdir(parents=True, exist_ok=True)
        conto_json = SYSTEM / f"secondbrain-app-conto-{pid}.{os.getpid()}.json"
        argomenti += ["--json", str(conto_json)]
    try:
        r = subprocess.run(
            [sys.executable, str(script), *argomenti],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            env=dict(os.environ, **AMBIENTE_RUN),
        )
    except subprocess.TimeoutExpired:
        return {
            "id": pid,
            "nome": nome,
            "errore": L(
                f"il conteggio ha superato {timeout_s // 60} minuti",
                f"the count exceeded {timeout_s // 60} minutes",
            ),
        }
    righe = (r.stdout or "").splitlines()

    errori = (getattr(r, "stderr", "") or "").splitlines()
    uguali = any(_RE_INGRESSI_UGUALI.search(x) for x in [*righe, *errori])
    conto = SR.leggi_conto(conto_json) if conto_json is not None else None
    if conto_json is not None:
        conto_json.unlink(missing_ok=True)
    dollari = _dollari_veri(pid, righe)
    con_dollari = {"dollari": dollari} if dollari is not None else {}
    if conto is not None:
        t = conto["totale"]
        return {
            "id": pid,
            "nome": nome,
            **con_dollari,
            "documenti": t["da_leggere"],
            "letti": t["letti"],
            "richieste": t["richieste"],
            "nota": NOTA_INGRESSI_UGUALI
            if conto["incrementale_invariato"]
            else (
                NOTE_STIMA_ALMENO.get(pid, "") if conto.get("almeno") else NOTE_STIMA.get(pid, "")
            ),
            "ingressi_uguali": bool(conto["incrementale_invariato"]),
            "almeno": bool(conto.get("almeno")),

            "conto": conto,
        }
    documenti = _intero_o_none(_primo(_RE_DOCUMENTI[pid], righe))
    if documenti is None and uguali:
        documenti = 0
    niente = _RE_NIENTE_DA_LEGGERE.get(pid)
    if documenti is None and niente is not None and any(niente.search(x) for x in righe):
        documenti = 0
    if documenti is None:
        return {
            "id": pid,
            "nome": nome,
            "errore": L(
                f"il conteggio non ha dato i documenti (uscita {r.returncode})",
                f"the count did not give the documents (exit {r.returncode})",
            ),
        }
    return {
        "id": pid,
        "nome": nome,
        **con_dollari,
        "documenti": documenti,
        "letti": _intero_o_none(_primo(_RE_LETTI.get(pid, ()), righe)),
        "richieste": _intero_o_none(_primo(_RE_RICHIESTE[pid], righe)),
        "nota": NOTA_INGRESSI_UGUALI if uguali else NOTE_STIMA.get(pid, ""),

        "ingressi_uguali": uguali,
    }


def _note_nella_lingua(stima: dict) -> dict:
    ""

    for s in stima.get("stadi") or []:
        if not isinstance(s, dict) or s.get("documenti") is None:
            continue
        if "nota" not in s and "ingressi_uguali" not in s:

            continue
        uguali = s.get("ingressi_uguali")
        if uguali is None:


            uguali = bool(re.search(r"(?i)ingressi|inputs", str(s.get("nota") or "")))
        s["nota"] = (
            NOTA_INGRESSI_UGUALI
            if uguali
            else (NOTE_STIMA_ALMENO if s.get("almeno") else NOTE_STIMA).get(s.get("id"), "")
        )
    stima["come"] = COME_CHIAVE
    return stima


def fuori_dalla_stima() -> list[str]:
    ""


    return []






def _stima_sugli_abbonamenti(stima: dict | None) -> dict | None:
    """The saved estimate as the app reads it. SBK pays with the key: the dollars of each step stay, the total is
    their sum when every step has one, with the margin of the spending cap."""
    if not isinstance(stima, dict):
        return None
    stima = {**stima, "stadi": [s for s in stima.get("stadi") or [] if isinstance(s, dict)]}
    cifre = [s.get("dollari") for s in stima["stadi"]]
    stima["totale"] = (
        round(sum(cifre), 2) if cifre and all(isinstance(x, int | float) for x in cifre) else None
    )
    try:
        stima["margine_tetto_pct"] = margine_tetto()
    except Exception:  # noqa: BLE001
        stima.pop("margine_tetto_pct", None)
    stima["fuori"] = fuori_dalla_stima()

    conti = [s.get("documenti") for s in stima.get("stadi") or [] if isinstance(s, dict)]
    if stima.get("documenti") is None and conti and all(isinstance(n, int) for n in conti):
        stima["documenti"] = sum(conti)
    return _note_nella_lingua(stima)


def margine_tetto() -> int:
    """How much a paid batch can exceed the estimate, in percent (the setting `spesa.margine_tetto`, 25 without it)."""
    try:
        return int(IMP.leggi()["spesa"]["margine_tetto"])
    except (KeyError, TypeError, ValueError):
        return 25


def tetto_spesa(scelti: list[str]) -> float | None:
    """The spending cap of a run with the key, from the last estimate of the chosen paid steps and the margin; None
    without an estimate in dollars for each of them."""
    try:
        stima = json.loads(_file_stima().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    cifre = {s.get("id"): s.get("dollari") for s in stima.get("stadi") or [] if isinstance(s, dict)}
    if not scelti or any(not isinstance(cifre.get(pid), int | float) for pid in scelti):
        return None
    totale = sum(float(cifre[pid]) for pid in scelti)
    return round(max(1.0, totale * (1 + margine_tetto() / 100)), 2)


def cmd_stima(solo_ultima: bool = False) -> dict:
    ""






    try:
        ultima = json.loads(_file_stima().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ultima = None
    ultima = _stima_sugli_abbonamenti(ultima)
    if solo_ultima:
        return {"ok": ultima is not None, "stima": ultima}
    if _gira_dall_app() or _occupato_da_fuori():
        return {
            "ok": False,
            "errore": L(
                "Gira già la pipeline, il conto aspetta che finisca.",
                "The pipeline is already running, the count waits for it to finish.",
            ),
            "stima": ultima,
        }



    import fcntl

    SYSTEM.mkdir(parents=True, exist_ok=True)
    with open(SYSTEM / "secondbrain-app-stima.lock", "a") as lucchetto:
        try:
            fcntl.flock(lucchetto, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            da = _adesso()
            fcntl.flock(lucchetto, fcntl.LOCK_EX)
            try:
                appena = json.loads(_file_stima().read_text(encoding="utf-8"))
            except (OSError, ValueError):
                appena = None
            if isinstance(appena, dict) and str(appena.get("quando") or "") >= da:
                return {"ok": True, "stima": _stima_sugli_abbonamenti(appena), "errore": ""}
        return _stima_adesso()


def _stima_adesso() -> dict:
    ""

    stadi_stima = [_stima_di(pid) for pid in stadi_della_stima()]
    completa = all(s.get("documenti") is not None for s in stadi_stima)






    salva = all(
        s.get("documenti") is not None
        for s in stadi_stima
        if s.get("id") not in _fuori_dal_run() and s.get("id") in STIMA_ARGOMENTI
    )
    con_dollari = all(isinstance(s.get("dollari"), int | float) for s in stadi_stima)
    stima = {
        "quando": _adesso(),
        "via": "chiave",
        "stadi": stadi_stima,
        "totale": round(sum(s["dollari"] for s in stadi_stima), 2) if stadi_stima and con_dollari else None,
        "documenti": sum(s.get("documenti") or 0 for s in stadi_stima) if completa else None,
        "come": COME_CHIAVE,
        "margine_tetto_pct": margine_tetto(),
        "fuori": fuori_dalla_stima(),

        "run": _run_della_stima(stadi_stima),
    }
    if salva:
        SYSTEM.mkdir(parents=True, exist_ok=True)
        tmp = _file_stima().with_name(f"{_file_stima().name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(stima, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, _file_stima())
    return {
        "ok": salva,
        "stima": stima,
        "errore": "" if salva else L("Il conto non è completo.", "The count is not complete."),
    }


def _fuori_dal_run() -> set[str]:
    ""
    return {p.id for p in XPR.CATENA if p.coi_modelli and getattr(p, "fuori_dal_regime", "")}






PREFISSO_STRUMENTO_CATENA = "pipeline-"



_PROVE_STRUMENTO = ("prova", "verifica-")
_PROVE_AUDIT = ("prova", "verifica-")


def _storia_prestiti() -> Path | None:
    ""


    file_della_storia_prestiti = None
    return file_della_storia_prestiti


def _vuota_quota() -> dict:
    return {"prestiti": 0, "chiamate": 0, "token": 0, "minuti": 0.0, "account": 0, "errori": 0}


def quota_della_catena(
    adesso: datetime | None = None, ogni_riga: Callable[[dict], None] | None = None
) -> dict:
    ""



    return quota_della_catena_unica(adesso, ogni_riga)


def cmd_abbonamenti() -> dict:
    ""



    stima = cmd_stima(solo_ultima=True).get("stima") or {}
    per_id = {s.get("id"): s for s in stima.get("stadi") or [] if isinstance(s, dict)}

    crediti = _crediti_per_account()
    quota = quota_della_catena(ogni_riga=crediti.aggiungi if crediti is not None else None)
    stadi_out = []
    for p in XPR.CATENA:
        if not p.coi_modelli:
            continue
        s = per_id.get(p.id) or {}
        da_leggere, letti = s.get("documenti"), s.get("letti")
        ultimo = _ultima_spesa(p.id) if p.id in CACHE_PAGATA else {}
        q = (quota.get("stadi") or {}).get(p.id) or {}
        stadi_out.append(
            {
                "id": p.id,
                "nome": P.nome_stadio(p.id, p.nome),
                "frase": P.frase_stadio(p.id),
                "da_leggere": da_leggere,
                "letti": letti,
                "richieste": s.get("richieste"),
                "fatto_frazione": (
                    round(letti / (letti + da_leggere), 3)
                    if isinstance(letti, int)
                    and isinstance(da_leggere, int)
                    and letti + da_leggere > 0
                    else None
                ),
                "nota": s.get("nota") or "",
                "errore": s.get("errore") or "",
                "ultima_lettura": ultimo.get("quando"),
                "quota_settimana": q.get("settimana"),
                "quota_sempre": q.get("sempre"),
            }
        )
    out = {
        "ok": True,
        "conto_quando": stima.get("quando"),
        "conto_come": stima.get("come") or COME_ABBONAMENTO,
        "stadi": stadi_out,
        "quota": quota,
    }


    quadro = crediti.quadro(letta=bool(quota.get("letta"))) if crediti is not None else None
    return _abbonamenti_m1(out, quadro if quadro and quadro.get("letta") else None)






_LASCIANO_IL_POSTO = re.compile(r"sb-full\.py(?!.*--in-fila)")
_RE_NO = re.compile(r"⛔ (.+)")

_PERCHE_75_COPPIE: Coppie = {
    "valore": (
        (
            "memoria",
            (
                "Non c'era memoria libera per un altro lavoro. Riprova più tardi.",
                "There was no free memory for another job. Try again later.",
            ),
        ),
        (
            "rileggendo",
            (
                "Il full run stava rileggendo i dati. Riprova quando ha finito.",
                "The full run was re-reading the data. Try again when it's done.",
            ),
        ),
        (
            "scaricando",
            (
                "La stava già scaricando il full run o un altro processo.",
                "The full run or another process was already downloading it.",
            ),
        ),
    )
}
_PERCHE_75 = scegli(_PERCHE_75_COPPIE)["valore"]





TRASCRIVI_MEMO = ("tools/voice-memos/vm-l0-transcribe.py",)
ETICHETTA_TRASCRIZIONE = "trascrizione-memo"


def _memo_da_trascrivere() -> int:
    ""
    try:
        sys.path.insert(0, str(TOOLS / "voice-memos"))
        import vm_nomi

        return len(
            vm_nomi.da_trascrivere(
                sbk_config.VOICE_MEMOS_DIR, sbk_config.VOICE_MEMOS_TRANSCRIPTS_DIR
            )
        )
    except Exception:  # noqa: BLE001
        return 0


def _memo_n(n: int) -> str:
    return L("un memo", "one memo") if n == 1 else L(f"{n} memo", f"{n} memos")


def _trascrizione_viva() -> bool:
    return any(d["vivo"] and d.get("etichetta") == ETICHETTA_TRASCRIZIONE for d in _scarichi_soli())


def cmd_trascrivi_memo() -> dict:
    ""





    from sbk_resources import SEG_ADMIT_MAX, pressure


    codice = _codice_al_clic()
    if not _memo_da_trascrivere():
        return {
            "ok": False,
            "errore": L("Non ci sono memo da trascrivere.", "There are no memos to transcribe."),
        }
    try:
        if pressure().seg_ratio >= SEG_ADMIT_MAX:
            return {
                "ok": False,
                "errore": L(
                    "Il Mac adesso non ha memoria libera per Whisper. Riprova fra poco.",
                    "The Mac has no free memory for Whisper right now. Try again shortly.",
                ),
            }
    except Exception:  # noqa: BLE001
        pass
    SYSTEM.mkdir(parents=True, exist_ok=True)
    percorso_lock = _lock_fonte_app(ETICHETTA_TRASCRIZIONE)
    lock = percorso_lock.open("a+")
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {
                "ok": False,
                "errore": L(
                    "La trascrizione sta già girando.", "The transcription is already running."
                ),
            }
        adesso = datetime.now()
        run_id = f"{adesso:%Y%m%d-%H%M%S}-{ETICHETTA_TRASCRIZIONE}"
        cartella = _cartella_scarico("voicememos", adesso)
        cartella.mkdir(parents=True, exist_ok=True)
        cmd = [*PY, *TRASCRIVI_MEMO]
        voce = {
            "run_id": run_id,
            "sorgente": "voicememos",
            "etichetta": ETICHETTA_TRASCRIZIONE,
            "comando": " ".join(cmd),
            "log": str(cartella / f"{run_id}.log"),
            "cartella": str(cartella),
            "inizio": adesso.strftime("%Y-%m-%dT%H:%M:%S"),
            "fine": None,
        }
        if codice:
            voce["codice"] = codice
        lock.seek(0)
        lock.truncate()
        lock.write(json.dumps({"run_id": run_id}))
        lock.flush()
        with FONTI_RUNS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(voce, ensure_ascii=False) + "\n")
        proc = subprocess.Popen(
            [sys.executable, str(SB_RUN), run_id, str(cartella), "--", *cmd],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            pass_fds=(lock.fileno(),),
            env=dict(
                os.environ,
                **AMBIENTE_RUN,
                SBK_RUN_LOCK_FD=str(lock.fileno()),
                SBK_RUN_REGISTRO=str(FONTI_RUNS),
                SBK_RUN_LOCK=str(percorso_lock),
                SBK_RUN_CODICE=codice,
            ),
        )
        return {
            "ok": True,
            **voce,
            "nome": L("Memo vocali, la trascrizione", "Voice memos, the transcription"),
            "pid": proc.pid,
            "vivo": True,
        }
    finally:
        lock.close()


def _lock_fonte_app(sid: str) -> Path:
    return SYSTEM / f"secondbrain-fonte-{sid}.lock"


def _comando_fonte(sid: str, cartella: Path) -> list[str]:
    return [*PY, "tools/secondbrain/sb_corsie.py", "--fonte", sid, "--dir", str(cartella)]


def _cartella_scarico(sid: str, adesso: datetime) -> Path:
    ""
    # The callers create it (mkdir parents=True).
    return SCARICHI / f"{adesso:%Y-%m-%d}-{sid}-{adesso:%H%M%S}"


def _vivo_scarico(d: dict) -> bool:
    ""
    percorso = _lock_fonte_app(d.get("sorgente", ""))
    if not _lock_tenuto(percorso):
        return False
    try:
        return json.loads(percorso.read_text(encoding="utf-8") or "{}").get("run_id") == d["run_id"]
    except (OSError, ValueError):
        return False


def _esito_scarico(d: dict) -> dict:
    ""
    trascrizione = d.get("etichetta") == ETICHETTA_TRASCRIZIONE
    if d["vivo"]:
        return {
            "esito": "in_corso",
            "frase": L("si stanno trascrivendo", "being transcribed")
            if trascrizione
            else L("si sta scaricando", "downloading"),
        }
    if d.get("fermato"):



        return {"esito": "fermato", "frase": _frase_fermato(d)}
    rc = d.get("rc")
    if d.get("fine") is None or rc is None:
        return {
            "esito": "interrotto",
            "frase": L("si è chiuso senza scrivere la fine", "it closed without writing the end"),
        }
    no = next(
        (m.group(1) for r in reversed(_coda(Path(d["log"]), 4096)) if (m := _RE_NO.search(r))), ""
    )
    if rc == 0:
        return {
            "esito": "ok",
            "frase": L("trascritti", "transcribed")
            if trascrizione
            else L("scaricata", "downloaded"),
        }
    if rc == 75:
        frase = next(
            (f for chiave, f in _PERCHE_75 if chiave in no),
            L("Adesso non si poteva.", "It wasn't possible right now."),
        )
        return {"esito": "non_partito", "frase": frase}
    if rc in (130, 143) or rc < 0:
        return {"esito": "fermato", "frase": L("fermato", "stopped")}
    if rc == 1 and _fine_giro(Path(d.get("cartella", ""))):
        return {
            "esito": "incompleto",
            "frase": L("non chiusa dopo tre tentativi", "not closed after three attempts"),
        }
    if rc == 2:
        return {
            "esito": "non_partito",
            "frase": no
            or L(
                "non è una fonte che si scarica da sola", "not a source that downloads on its own"
            ),
        }
    return {
        "esito": "fallito",

        "frase": L(
            "si è fermato con un errore, il registro dice dove",
            "it stopped with an error, the log says where",
        ),
    }


def _scarichi_soli() -> list[dict]:
    ""
    if not FONTI_RUNS.exists():
        return []
    per_id: dict[str, dict] = {}
    for riga in FONTI_RUNS.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(riga)
        except ValueError:
            continue
        if d.get("run_id"):
            per_id.setdefault(d["run_id"], {}).update(d)
    out = []
    for d in sorted(
        (d for d in per_id.values() if "inizio" in d and "log" in d), key=lambda d: d["inizio"]
    ):
        d["vivo"] = d.get("fine") is None and _vivo_scarico(d)
        d["nome"] = (
            L("Memo vocali, la trascrizione", "Voice memos, the transcription")
            if d.get("etichetta") == ETICHETTA_TRASCRIZIONE
            else L(
                f"{P.nome_fonte(d.get('sorgente', ''))} da sola",
                f"{P.nome_fonte(d.get('sorgente', ''))} on its own",
            )
        )
        d.update(_esito_scarico(d))




        d.pop("fermato_da", None)
        d.pop("stato_a_vista", None)
        if d["esito"] == "fermato" and d.get("fermato"):
            d["fermato_da"] = _chi_ha_fermato(d, d)
            d["stato_a_vista"] = {"esito": f"fermato_{d['fermato_da']}"}
        out.append(d)
    return out[-20:]


def _sole_in_mezzo(cmd: list[str]) -> str:
    ""

    comando = " ".join(cmd)
    if _LASCIANO_IL_POSTO.search(comando):
        return ""
    sole = [d["sorgente"] for d in _scarichi_soli() if d["vivo"]]
    if "--solo" in cmd and "xs-l0-refresh.py" in comando:
        sole = [s for s in sole if s == cmd[cmd.index("--solo") + 1]]
    return ", ".join(P.nome_fonte(s) for s in sole)


def _posto_per_le_fonti(in_corso: list[dict], run_app: dict | None) -> str:
    ""
    if _lock_tenuto(CORSIE.LOCK_RILETTURA):
        return L(
            "Il full run sta copiando e rileggendo il cervello. La fonte si scarica quando ha finito.",
            "The full run is copying and re-reading the brain. The source downloads when it's done.",
        )
    if run_app and not _LASCIANO_IL_POSTO.search(run_app.get("comando", "")):
        return L(
            f"Gira «{_nome_run(run_app)}», che non lascia il posto alle fonti. Si scarica quando ha finito.",
            f"“{_nome_run(run_app)}” is running and doesn't make room for sources. It downloads when it's done.",
        )
    if in_corso:


        return P.DA_FUORI["fonti_aspettano_terminale"]
    return ""


def _da_sola_tutte(
    in_corso: list[dict], run_app: dict | None, scarichi: list[dict]
) -> dict[str, dict]:
    ""
    comune = _posto_per_le_fonti(in_corso, run_app)
    sole = {d["sorgente"] for d in scarichi if d["vivo"]}
    out = {}
    for sid in sorted(CORSIE.LEGGERE):
        if sid in sole or _lock_tenuto(_lock_fonte_app(sid)):
            perche = L("La sta già scaricando da sola.", "It's already downloading on its own.")
        elif _lock_tenuto(CORSIE.lock_fonte(sid)):
            perche = L(
                "La sta scaricando il full run adesso.", "The full run is downloading it now."
            )
        else:
            perche = comune
        out[sid] = {"possibile": not perche, "perche": perche}

    for sid in _k3_fonti_lette_in_scarico() + [
        p["fonte"] for p in _k3_scarichi_vivi() if p.get("fonte")
    ]:
        if sid in out and out[sid]["possibile"]:
            out[sid] = {"possibile": False, "perche": P.DA_FUORI["fonte_da_terminale"]}
    return out


def si_scarica_da_sola(sid: str) -> dict:
    ""
    if sid not in CORSIE.LEGGERE:
        return {
            "possibile": False,
            "perche": L(
                "Questa fonte si scarica nel full run, o da sola quando non gira niente.",
                "This source downloads in the full run, or on its own when nothing is running.",
            ),
        }
    run_app = next((r for r in reversed(_runs()) if r["vivo"]), None)
    return _da_sola_tutte(_processi_pipeline(), run_app, _scarichi_soli())[sid]


def cmd_scarica_fonte(sid: str) -> dict:
    ""



    codice = _codice_al_clic()
    possibile = si_scarica_da_sola(sid)
    if not possibile["possibile"]:
        return {"ok": False, "errore": possibile["perche"]}
    SYSTEM.mkdir(parents=True, exist_ok=True)
    percorso_lock = _lock_fonte_app(sid)
    lock = percorso_lock.open("a+")
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {
                "ok": False,
                "errore": L(
                    "La sta già scaricando da sola.", "It's already downloading on its own."
                ),
            }
        adesso = datetime.now()
        run_id = f"{adesso:%Y%m%d-%H%M%S}-fonte-{sid}"
        cartella = _cartella_scarico(sid, adesso)
        cartella.mkdir(parents=True, exist_ok=True)
        cmd = _comando_fonte(sid, cartella)
        voce = {
            "run_id": run_id,
            "sorgente": sid,
            "etichetta": f"fonte-{sid}",
            "comando": " ".join(cmd),
            "log": str(cartella / f"{run_id}.log"),
            "cartella": str(cartella),
            "inizio": adesso.strftime("%Y-%m-%dT%H:%M:%S"),
            "fine": None,
        }
        if codice:
            voce["codice"] = codice

        lock.seek(0)
        lock.truncate()
        lock.write(json.dumps({"run_id": run_id}))
        lock.flush()
        with FONTI_RUNS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(voce, ensure_ascii=False) + "\n")
        proc = subprocess.Popen(
            [sys.executable, str(SB_RUN), run_id, str(cartella), "--", *cmd],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            pass_fds=(lock.fileno(),),
            env=dict(
                os.environ,
                **AMBIENTE_RUN,
                SBK_RUN_LOCK_FD=str(lock.fileno()),
                SBK_RUN_REGISTRO=str(FONTI_RUNS),
                SBK_RUN_LOCK=str(percorso_lock),
                SBK_RUN_CODICE=codice,
            ),
        )
        return {
            "ok": True,
            **voce,
            "nome": L(f"{P.nome_fonte(sid)} da sola", f"{P.nome_fonte(sid)} on its own"),
            "pid": proc.pid,
            "vivo": True,
        }
    finally:

        lock.close()


def cmd_ferma_fonte(run_id: str) -> dict:
    ""
    voce = next((d for d in _scarichi_soli() if d["run_id"] == run_id), None)
    if voce is None or not voce["vivo"]:
        return {"ok": False, "errore": L("lo scarico non è vivo", "the download isn't alive")}
    (Path(voce["cartella"]) / f"{run_id}.ferma").write_text(_richiesta_di_fermata())
    return {"ok": True, "richiesto": True}


def cmd_aggiorna() -> dict:
    ""


    cartella = DATA_ROOT / "logs"
    cartella.mkdir(parents=True, exist_ok=True)
    log = cartella / f"secondbrain-aggiornamento-{datetime.now():%Y%m%d-%H%M%S}.log"
    with log.open("w", encoding="utf-8") as f:
        subprocess.Popen(
            [*PY, "tools/secondbrain/installa.py", "--update"],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    return {"ok": True, "log": str(log)}


def cmd_rollback(versione: str) -> dict:
    ""

    cartella = DATA_ROOT / "logs"
    cartella.mkdir(parents=True, exist_ok=True)
    log = cartella / f"secondbrain-aggiornamento-{datetime.now():%Y%m%d-%H%M%S}.log"
    with log.open("w", encoding="utf-8") as f:
        subprocess.Popen(
            [*PY, "tools/secondbrain/installa.py", "--roll-back-to", versione],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    return {"ok": True, "log": str(log)}


def cmd_pulisci_lock() -> dict:
    ""


    if _gira_dall_app() or _occupato_da_fuori():
        return {
            "ok": False,
            "perche": L(
                "Gira un run, i suoi blocchi sono vivi e non si toccano.",
                "A run is going, its locks are alive and must not be touched.",
            ),
        }
    r = subprocess.run(
        [*PY, "tools/util/sb-pipeline-ctl.py", "cleanup"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    tolti = sum(1 for x in r.stdout.splitlines() if "→ rimosso" in x or "→ removed" in x)
    return {"ok": True, "tolti": tolti, "dettaglio": r.stdout[-2000:]}


def cmd_consenso_docusign() -> dict:
    ""

    r = subprocess.run(
        [*PY, "tools/docusign/ds-l0-api.py", "--consent-url"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    url = next((x.strip() for x in r.stdout.splitlines() if x.strip().startswith("https://")), "")
    if not url:
        return {
            "ok": False,
            "perche": L(
                "DocuSign non ha dato l'indirizzo del consenso.",
                "DocuSign didn't give the consent URL.",
            ),
        }
    return {"ok": True, "url": url}









REGOLE = ROOT / "tools" / "secondbrain" / "regole"




FILE_DELLE_REGOLE = ("fonti", "stadi", "generali", "audio")


FILE_DELLA_PAGINA_REGOLE = tuple(n for n in FILE_DELLE_REGOLE if n != "audio")

TENTATIVI_L0 = 3
ESITI_REGOLA = ("sì", "in parte", "no")


def _leggi_regole(nome: str) -> dict:
    try:
        return json.loads((REGOLE / f"{nome}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _testo(v) -> str:
    ""
    if v is None:
        return ""
    if isinstance(v, list | tuple):
        return " · ".join(_testo(x) for x in v if x not in (None, ""))
    return str(v)


def _elenco(v) -> list[str]:
    if v in (None, ""):
        return []
    if isinstance(v, list | tuple):
        return [_testo(x) for x in v if x not in (None, "")]
    return [_testo(v)]



_VOCI_SPESA: Coppie = {
    "lotti": ("Come paga", "How it pays"),
    "stima": ("Il costo previsto", "The expected cost"),
    "consenso": ("La tua conferma", "Your confirmation"),

    "scelta": ("Quando gira", "When it runs"),
    "chiavi": ("Le chiavi", "The keys"),

    "cancello": ("Prima deve chiudere tutto", "It must close everything first"),
}
VOCI_SPESA = scegli(_VOCI_SPESA)


VOCI_SPESA.update((getattr(P, "STADI_COI_MODELLI", {}) or {}).get("voci") or {})


def _spesa(v) -> list[dict]:
    if not isinstance(v, dict):
        return [{"voce": L("Spesa", "Spend"), "testo": _testo(v)}] if v else []

    return [
        {"voce": VOCI_SPESA.get(k, k), "testo": _testo_lingua(v, k)}
        for k, x in v.items()
        if x and not k.endswith("_en")
    ]



_RE_RIF_PROVA = re.compile(
    r"(?<![\w/.~-])((?:tools|tests|docs|sbk|\.claude)/[\w./@-]*?"
    r"\.(?:py|jsonl|json|md|sh|yaml|yml|toml|swift|mjs|js|tsv|txt))(?![\w])"
    r"(?::(\d+)(?:-(\d+))?)?(?:\s*«([^»]{4,})»)?"
)



_RE_RIF_SENZA_FILE = re.compile(r"(?<![\w/.~:-]):(\d+)(?:-(\d+))?\s*«([^»]{4,})»")



_RE_ALTRO_FILE = re.compile(
    r"/|\b[\w-]+\.(?:py|jsonl|json|md|sh|yaml|yml|toml|swift|mjs|js|tsv|txt|parquet|csv|html|plist)\b"
)
_TRATTO_SENZA_FILE = 160


def _citazioni(testo: str) -> list[tuple[str, str | None, str | None, str | None, int, int]]:
    ""



    testo = testo or ""
    trovate: list[tuple[int, int, str | None, str | None, str | None, str | None, int, int]] = []
    for m in _RE_RIF_PROVA.finditer(testo):
        rel, riga, fine, pezzo = m.groups()
        da, fino = (m.start(2), m.end(3) if fine else m.end(2)) if riga else (m.end(1), m.end(1))
        trovate.append((m.start(), m.end(), rel, riga, fine, pezzo, da, fino))
    for m in _RE_RIF_SENZA_FILE.finditer(testo):
        riga, fine, pezzo = m.groups()
        trovate.append(
            (
                m.start(),
                m.end(),
                None,
                riga,
                fine,
                pezzo,
                m.start(1),
                m.end(2) if fine else m.end(1),
            )
        )
    trovate.sort(key=lambda x: x[0])
    out: list[tuple[str, str | None, str | None, str | None, int, int]] = []
    ultimo: str | None = None
    fine_prima = 0
    for inizio, termine, rel, riga, fine, pezzo, da, fino in trovate:
        if rel is None:
            tratto = testo[fine_prima:inizio]
            if ultimo is None or len(tratto) > _TRATTO_SENZA_FILE or _RE_ALTRO_FILE.search(tratto):

                ultimo = None
                fine_prima = termine
                continue
            rel = ultimo
        ultimo = rel
        fine_prima = termine
        out.append((rel, riga, fine, pezzo, da, fino))
    return out


@functools.lru_cache(maxsize=256)
def _codice_di_oggi(rel: str) -> tuple[int, str] | None:
    ""



    if os.environ.get("SB_DIARI_CHIUSI") and rel.startswith("sbk/context/"):
        return None
    try:
        testo = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


    righe = testo.count("\n") + (1 if testo and not testo.endswith("\n") else 0)
    return righe, " ".join(testo.split())


@functools.lru_cache(maxsize=256)
def _righe_di_inizio(rel: str) -> tuple[str, tuple[int, ...]] | None:
    ""
    if _codice_di_oggi(rel) is None:
        return None
    try:
        testo = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    inizi = [0]
    inizi.extend(i + 1 for i, c in enumerate(testo) if c == "\n")
    return testo, tuple(inizi)


@functools.lru_cache(maxsize=256)
def _senza_spazi(rel: str) -> str:
    ""
    codice = _codice_di_oggi(rel)
    return "" if codice is None else codice[1].replace(" ", "")


@functools.lru_cache(maxsize=4096)
def _righe_del_pezzo(rel: str, pezzo: str) -> tuple[int, ...]:
    ""




    import bisect

    letto = _righe_di_inizio(rel)
    parole = pezzo.split()
    if letto is None or not parole:
        return ()
    testo, inizi = letto


    trovati: list[int] = []
    if " ".join(parole) in _codice_di_oggi(rel)[1]:
        cerca = re.compile(r"\s+".join(re.escape(p) for p in parole))
        trovati = [m.start() for m in cerca.finditer(testo)]
    elif "".join(parole) in _senza_spazi(rel):



        pezzi: list[str] = []
        for i, parola in enumerate(parole):
            if i:
                attaccate = (parole[i - 1][-1].isalnum() or parole[i - 1][-1] == "_") and (
                    parola[0].isalnum() or parola[0] == "_"
                )
                pezzi.append(r"\s+" if attaccate else r"\s*")
            for j, c in enumerate(parola):
                if j:
                    dentro = (parola[j - 1].isalnum() or parola[j - 1] == "_") and (
                        c.isalnum() or c == "_"
                    )
                    pezzi.append("" if dentro else r"\s*")
                pezzi.append(re.escape(c))
        cerca = re.compile("".join(pezzi))
        trovati = [m.start() for m in cerca.finditer(testo)]
    return tuple(sorted({bisect.bisect_right(inizi, p) for p in trovati}))


def _riga_di_oggi(rel: str, pezzo: str, scritta: int) -> int | None:
    ""

    righe = _righe_del_pezzo(rel, pezzo)
    if not righe:
        return None
    return min(righe, key=lambda r: (abs(r - scritta), r))


def _prova_da_riverificare(*testi: str) -> list[str]:
    ""





    rotte: list[str] = []
    for testo in testi:
        for rel, riga, _, pezzo, _, _ in _citazioni(testo or ""):
            if "*" in rel:
                continue



            if os.environ.get("SB_DIARI_CHIUSI") and rel.startswith("sbk/context/"):
                continue
            codice = _codice_di_oggi(rel)
            if codice is None:
                rotte.append(L(f"il file {rel}", f"the file {rel}"))
                continue
            righe, unito = codice
            intero = bool(pezzo) and "…" not in pezzo and "..." not in pezzo
            trovato = intero and (
                " ".join(pezzo.split()) in unito or bool(_righe_del_pezzo(rel, pezzo))
            )

            if riga and int(riga) > righe and not trovato:
                rotte.append(
                    L(
                        f"la riga {riga} di {rel}, che ne ha {righe}",
                        f"line {riga} of {rel}, which has {righe}",
                    )
                )
            if intero and not trovato:
                rotte.append(f"«{pezzo}» in {rel}")
    return list(dict.fromkeys(rotte))


def _con_le_righe_di_oggi(testo: str) -> str:
    ""









    testo = testo or ""
    pezzi: list[str] = []
    fin_qui = len(testo)
    for rel, riga, fine, pezzo, da, fino in reversed(_citazioni(testo)):
        if not riga or not pezzo or "…" in pezzo or "..." in pezzo or "*" in rel:
            continue
        if os.environ.get("SB_DIARI_CHIUSI") and rel.startswith("sbk/context/"):
            continue
        prima, ultima = int(riga), int(fine or riga)
        if ultima < prima:
            continue
        righe = _righe_del_pezzo(rel, pezzo)
        dentro = [r for r in righe if prima <= r <= ultima]
        if not righe or (dentro and len(righe) == 1):
            continue
        if dentro:


            nuove = riga if not fine else f"{riga}-{fine}"
            altre = [r for r in righe if r not in dentro]
        else:
            oggi = min(righe, key=lambda r: (abs(r - prima), r))
            nuove = str(oggi) if not fine else f"{oggi}-{oggi + ultima - prima}"
            altre = [r for r in righe if r != oggi]
        if altre:
            mostrate = ", ".join(str(r) for r in altre[:2])
            resto = len(altre) - 2
            nuove += (
                L(f" (anche {mostrate})", f" (also {mostrate})")
                if resto <= 0
                else L(
                    f" (anche {mostrate} e altri {resto} punti)",
                    f" (also {mostrate} and {resto} more places)",
                )
            )
        pezzi.append(testo[fino:fin_qui])
        pezzi.append(nuove)
        fin_qui = da
    pezzi.append(testo[:fin_qui])
    return "".join(reversed(pezzi))


def _segnata(a_vista: str, *controllati: str) -> tuple[str, list[str]]:
    ""




    rotte = _prova_da_riverificare(*(controllati or (a_vista,)))
    testo = _con_le_righe_di_oggi(a_vista)
    if rotte:
        testo = L(
            f"Da riverificare, nel codice di oggi non c'è più {'; '.join(rotte)}. {testo}",
            f"To re-verify, in today's code there is no longer {'; '.join(rotte)}. {testo}",
        )
    return testo, rotte


def _prove_di_oggi(t: dict, campo: str = "prove") -> list[str]:
    ""







    import sb_lingua

    it, en = t.get(campo), t.get(f"{campo}_en")
    if sb_lingua.inglese() and isinstance(en, list) and isinstance(it, list) and len(en) == len(it):
        coppie = [
            (_testo(e), _testo(i)) for e, i in zip(en, it, strict=True) if e not in (None, "")
        ]
        return [_segnata(e, i)[0] for e, i in coppie]
    return [_segnata(p)[0] for p in _elenco_lingua(t, campo)]


def _nota_di_oggi(t: dict) -> str:
    ""
    return _segnata(_testo_lingua(t, "note"), _testo(t.get("note")))[0]


def _testo_lingua(t: dict, campo: str) -> str:
    ""

    import sb_lingua

    if sb_lingua.inglese():
        en = _testo(t.get(f"{campo}_en"))
        if en.strip():
            return en
    return _testo(t.get(campo))


def _elenco_lingua(t: dict, campo: str) -> list[str]:
    ""

    import sb_lingua

    if sb_lingua.inglese():
        en, it = t.get(f"{campo}_en"), t.get(campo)
        if isinstance(en, list) and isinstance(it, list) and len(en) == len(it):
            return _elenco(en)
    return _elenco(t.get(campo))





CAMPI_EN_STADI: tuple[str, ...] = (
    "cosa_fa",
    "incrementale",
    "memoria",
    "se_fallisce",
    "dipende_da",
    "chi_lo_usa",
    "note",
    "script",
    "argomenti",
)
ELENCHI_EN_STADI: tuple[str, ...] = ("legge", "scrive", "prove")
CAMPI_EN_REGOLA: tuple[str, ...] = ("regola", "perche", "prova", "fonte")


def campi_senza_inglese(
    elementi: list[dict],
    chiave: str,
    campi: tuple[str, ...],
    elenchi: tuple[str, ...] = (),
) -> list[str]:
    ""







    def pieno(v) -> bool:
        return isinstance(v, str) and bool(v.strip())

    def solo_percorsi(v) -> bool:


        return isinstance(v, str) and not re.sub(r"[\w./-]+\.(?:py|sh)\b|[,\s]", "", v)

    out = []
    for x in elementi:
        xid = x.get(chiave)
        out += [
            f"{xid}.{c}"
            for c in campi
            if pieno(x.get(c))
            and not pieno(x.get(f"{c}_en"))
            and not (c == "script" and solo_percorsi(x.get(c)))
        ]
        for c in elenchi:
            it, en = x.get(c), x.get(f"{c}_en")
            if it and not (
                isinstance(en, list) and len(en) == len(it) and all(pieno(v) for v in en)
            ):
                out.append(f"{xid}.{c}")
        spesa = x.get("spesa") if isinstance(x.get("spesa"), dict) else {}
        out += [
            f"{xid}.spesa.{k}"
            for k, v in spesa.items()
            if not k.endswith("_en") and pieno(v) and not pieno(spesa.get(f"{k}_en"))
        ]
        for i, r in enumerate(x.get("regole_di_owner", [])):
            out += [
                f"{xid}[{i}].{c}"
                for c in CAMPI_EN_REGOLA
                if pieno(r.get(c)) and not pieno(r.get(f"{c}_en"))
            ]
    return out




CAMPI_EN_FONTI: tuple[str, ...] = ("cosa_scarica", "incrementale", "note")
ELENCHI_EN_FONTI: tuple[str, ...] = ("cosa_salta", "limiti", "dove_scrive", "prove")


def _regola(r: dict) -> dict:
    ""




    esito = _testo(r.get("rispettata")).strip().lower()

    dove = _testo(r.get("dove_nel_codice"))
    prova, rotte = _segnata(_testo_lingua(r, "prova"), _testo(r.get("prova")), dove)
    if rotte:
        esito = ""

    dove = _con_le_righe_di_oggi(dove)
    return {
        "id": _testo(r.get("id")),
        "regola": _testo_lingua(r, "regola"),
        "perche": _testo_lingua(r, "perche"),
        "quando": _testo(r.get("quando")),

        "fonte": _testo_lingua(r, "fonte"),
        "rispettata": esito if esito in ESITI_REGOLA else "",
        "prova": prova,
        "dove_nel_codice": dove,
        "da_riverificare": rotte,
    }


def _conta_regole(regole: list[dict]) -> dict[str, int]:
    conto = dict.fromkeys(ESITI_REGOLA, 0)
    for r in regole:
        if r.get("rispettata") in conto:
            conto[r["rispettata"]] += 1
    return conto




SENZA_TETTO: frozenset[str] = frozenset()


def _tetto_stadio(p) -> int | None:
    ""
    if p.tipo == "fuori_ciclo" or p.id in SENZA_TETTO:
        return None
    if p.strato == "L1":
        return XPR.L1_PHASE_TIMEOUT_S
    return XPR._timeout_step(p.nome)










STATI_AUDIO = ("attiva", "spenta", "superata", "proposta")
DI_CHI_AUDIO = ("owner", "nostra")

_NON_LETTERALE = object()


@functools.lru_cache(maxsize=32)
def _costanti_di(rel: str) -> dict | None:
    ""

    import ast

    try:
        albero = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return None
    out: dict = {}
    for n in albero.body:
        if isinstance(n, ast.Assign):
            nomi, valore = [x.id for x in n.targets if isinstance(x, ast.Name)], n.value
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.value:
            nomi, valore = [n.target.id], n.value
        else:
            continue
        for nome in nomi:
            if nome.isupper() and not nome.startswith("_"):
                try:
                    out[nome] = ast.literal_eval(valore)
                except (ValueError, TypeError, SyntaxError):
                    out[nome] = _NON_LETTERALE
    return out


def _forma_valore(v):
    ""
    if isinstance(v, re.Pattern):
        return v.pattern
    if isinstance(v, frozenset | set):
        return sorted((_forma_valore(x) for x in v), key=str)
    if isinstance(v, tuple | list):
        return [_forma_valore(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _forma_valore(x) for k, x in v.items()}
    if v is None or isinstance(v, bool | int | float | str):
        return v
    return str(v)


def _valore_costante(moduli: dict, nome: str):
    ""

    modulo, _, costante = str(nome).partition(".")
    rel = moduli.get(modulo)
    if not rel:
        return None
    v = (_costanti_di(rel) or {}).get(costante, _NON_LETTERALE)
    if v is _NON_LETTERALE:
        parti = Path(rel).with_suffix("").parts[1:]
        if not parti or not all(p.isidentifier() for p in parti):
            return None
        try:
            v = getattr(importlib.import_module(".".join(parti)), costante)

        except Exception:  # noqa: BLE001
            return None
    return _forma_valore(v)


def _ora_con_fuso(q) -> bool:
    try:
        return datetime.fromisoformat(str(q)).tzinfo is not None
    except ValueError:
        return False


def _superata_da(v: dict) -> list[str]:
    ""
    return [x.strip() for x in str(v.get("superata_da") or "").split(",") if x.strip()]


def problemi_regole_audio(t: dict | None = None) -> list[str]:
    ""







    from titolare import T

    t = t if t is not None else _leggi_regole("audio")
    voci = t.get("voci") or []
    if not voci:
        return [
            L(
                "il registro della zona Audio manca o non ha regole",
                "the Audio area register is missing or has no rules",
            )
        ]
    problemi: list[str] = []
    moduli = t.get("moduli") or {}
    costanti = {m: _costanti_di(rel) for m, rel in moduli.items()}
    problemi += [
        L(f"audio, il modulo {m} non si legge", f"audio, the module {m} cannot be read")
        for m, c in costanti.items()
        if c is None
    ]
    gruppi = {g.get("id") for g in t.get("gruppi", [])}
    ids = [v.get("id") for v in voci]
    problemi += [
        L(f"audio {x} scritta due volte", f"audio {x} written twice")
        for x in sorted({x for x in ids if ids.count(x) > 1}, key=str)
    ]
    nominate: dict[str, set[str]] = {m: set() for m in moduli}
    for v in voci:
        dove = f"audio {v.get('id')}"
        for campo, ammessi in (
            ("gruppo", gruppi),
            ("stato", STATI_AUDIO),
            ("di_chi", DI_CHI_AUDIO),
            ("rispettata", ESITI_REGOLA),
        ):
            if v.get(campo) not in ammessi:
                problemi.append(
                    L(
                        f"{dove}, {campo} sconosciuto ({v.get(campo)!r})",
                        f"{dove}, unknown {campo} ({v.get(campo)!r})",
                    )
                )
        for campo in ("regola", "perche"):
            x = v.get(campo)
            if not isinstance(x, dict) or not x.get("it") or not x.get("en"):
                problemi.append(
                    L(
                        f"{dove}, {campo} senza italiano e inglese",
                        f"{dove}, {campo} without Italian and English",
                    )
                )
        if v.get("di_chi") == "owner":
            parole = v.get("parole_di_owner") or []
            if not parole:
                problemi.append(
                    L(
                        f"{dove}, {T.it.di} senza le sue parole",
                        f"{dove}, attributed to {T.en.nome} but with no quotes",
                    )
                )
            for p in parole:
                if not (p.get("testo") and p.get("dove") and _ora_con_fuso(p.get("quando"))):
                    problemi.append(
                        L(
                            f"{dove}, una parola {T.it.di} senza testo, giorno e ora col fuso o dove si ritrova",
                            f"{dove}, a quote from {T.en.nome} without text, day and time with zone or where it is",
                        )
                    )
        elif v.get("di_chi") == "nostra":
            s = v.get("scelta_nostra") or {}
            if not s.get("chi") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s.get("quando", ""))):
                problemi.append(
                    L(
                        f"{dove}, scelta nostra senza chi e quando",
                        f"{dove}, our choice without who and when",
                    )
                )
        sopra = _superata_da(v)
        if v.get("stato") == "superata" and not sopra:
            problemi.append(
                L(f"{dove}, superata senza chi la supera", f"{dove}, replaced without by what")
            )
        problemi += [
            L(
                f"{dove}, superata da {x}, che non è una regola",
                f"{dove}, replaced by {x}, which is not a rule",
            )
            for x in sopra
            if x not in ids
        ]
        if v.get("stato") == "spenta" and not v.get("perche_stato"):
            problemi.append(L(f"{dove}, spenta senza il perché", f"{dove}, off without the reason"))
        for nome in [*(v.get("soglie") or []), *([v["versione"]] if v.get("versione") else [])]:
            modulo, _, costante = str(nome).partition(".")
            if modulo not in moduli:
                problemi.append(
                    L(
                        f"{dove} nomina {nome}, ma {modulo} non è fra i moduli del registro",
                        f"{dove} names {nome}, but {modulo} is not among the register's modules",
                    )
                )
            elif costanti[modulo] is not None and costante not in costanti[modulo]:
                problemi.append(
                    L(
                        f"{dove} nomina {nome}, che nel modulo non c'è",
                        f"{dove} names {nome}, which is not in the module",
                    )
                )
            else:
                nominate[modulo].add(costante)
        if not v.get("dove_nel_codice") or not v.get("prova"):
            problemi.append(
                L(f"{dove}, senza dove nel codice o prova", f"{dove}, without code place or proof")
            )
        rotte = _prova_da_riverificare(_testo(v.get("prova")), _testo(v.get("dove_nel_codice")))
        if rotte:
            problemi.append(
                L(
                    f"{dove}, nel codice di oggi non c'è più {'; '.join(rotte)}",
                    f"{dove}, today's code no longer has {'; '.join(rotte)}",
                )
            )
        for campo in ("regola", "perche", "perche_stato"):
            x = v.get(campo)
            if isinstance(x, dict):
                for lingua in ("it", "en"):
                    problemi += problemi_di_parole(f"{dove}, {campo} {lingua}", x.get(lingua, ""))
    for m in t.get("moduli_con_tutte_le_costanti") or []:
        if m not in moduli:
            problemi.append(
                L(
                    f"audio, {m} va controllato intero ma non è fra i moduli",
                    f"audio, {m} is not among the modules",
                )
            )
            continue
        problemi += [
            L(
                f"audio, la soglia {m}.{nome} non è nominata da nessuna regola del registro",
                f"audio, the threshold {m}.{nome} is not named by any rule of the register",
            )
            for nome in sorted(set(costanti[m] or {}) - nominate[m] - {"VERSIONE"})
        ]
    for lingua in ("it", "en"):
        problemi += problemi_di_parole(
            f"audio, come {lingua}", (t.get("come") or {}).get(lingua, "")
        )
        for g in t.get("gruppi", []):
            problemi += problemi_di_parole(
                f"audio, gruppo {g.get('id')} {lingua}", (g.get("nome") or {}).get(lingua, "")
            )
    return problemi


def avvisi_regole_audio(t: dict | None, prima: dict | None) -> list[str]:
    ""



    from collections import Counter

    from titolare import T

    if prima is None:
        return []
    t = t if t is not None else _leggi_regole("audio")

    def parole(d: dict):
        for v in d.get("voci") or []:
            for p in v.get("parole_di_owner") or []:
                yield v.get("id"), str(p.get("testo") or "")



    al_posto = Counter(parole(prima))
    dette = Counter(testo for _, testo in parole(prima))
    fuori_posto = []
    for vid, testo in parole(t):
        if al_posto[(vid, testo)] > 0:
            al_posto[(vid, testo)] -= 1
            dette[testo] -= 1
        else:
            fuori_posto.append((vid, testo))
    avvisi: list[str] = []
    for vid, testo in fuori_posto:
        if dette[testo] > 0:
            dette[testo] -= 1
            continue


        if testo and not _fonte_in_forma(testo):


            avvisi.append(
                L(
                    f"audio {vid}, una parola {T.it.di} nuova già a data ma col testo dopo il canale (il commit passa): "
                    f"il testo si toglie e resta «{FORMA_FONTE_DATA}»",
                    f"audio {vid}, a new quote from {T.en.nome}, already dated but with text after the channel "
                    f"(the commit goes through): drop the text and keep “{FORMA_FONTE_DATA_EN}”",
                )
                if _RE_COMINCIA_A_DATA.match(testo.strip())
                else L(
                    f"audio {vid}, una parola {T.it.di} nuova col testo scritto nel registro (il commit passa): al "
                    f"posto del testo si scrive «{FORMA_FONTE_DATA}»",
                    f"audio {vid}, a new quote from {T.en.nome} with its text written in the register (the commit goes "
                    f"through): instead of the text write “{FORMA_FONTE_DATA_EN}”",
                )
            )
    return avvisi


def _regole_audio() -> dict:
    ""

    t = _leggi_regole("audio")
    moduli = t.get("moduli") or {}
    voci = []
    for v in t.get("voci", []):
        esito = _testo(v.get("rispettata")).strip().lower()
        prova = _testo(v.get("prova"))
        prova, rotte = _segnata(prova, prova, _testo(v.get("dove_nel_codice")))
        if rotte:
            esito = ""
        voci.append(
            {
                **v,
                "rispettata": esito if esito in ESITI_REGOLA else "",
                "prova": prova,

                "dove_nel_codice": _con_le_righe_di_oggi(v["dove_nel_codice"])
                if isinstance(v.get("dove_nel_codice"), str)
                else v.get("dove_nel_codice"),
                "da_riverificare": rotte,
                "superata_da": _superata_da(v),
                "soglie_lette": [
                    {"nome": n, "valore": _valore_costante(moduli, n)}
                    for n in v.get("soglie") or []
                ],
                "versione_letta": _valore_costante(moduli, v["versione"])
                if v.get("versione")
                else None,
            }
        )
    stati = dict.fromkeys(STATI_AUDIO, 0)
    for v in voci:
        if v.get("stato") in stati:
            stati[v["stato"]] += 1
    return {
        "versione": t.get("versione"),
        "verificate": t.get("verificate"),
        "come": t.get("come", {}),
        "gruppi": t.get("gruppi", []),
        "voci": voci,
        "conteggio": _conta_regole(voci),
        "per_stato": stati,
        "versioni": {m: _valore_costante(moduli, f"{m}.VERSIONE") for m in moduli},
    }


def _comando_a_vista(args) -> str:
    ""

    args = list(args or ())
    if not args:
        return " ".join(PY)
    opzioni = [a for a in args[1:] if a.startswith("--") and "=" not in a]
    return " ".join([*PY, args[0], *opzioni])


def _coi_modelli_frase(p) -> str | None:
    ""
    if not _app_conosce_run_unico():
        return None
    if not p.coi_modelli:
        return "no"
    fuori = bool(getattr(p, "fuori_dal_regime", ""))
    return P.PAGINE_DATI["regole_coi_modelli_fuori" if fuori else "regole_coi_modelli_si"]


def cmd_regole() -> dict:

    testi = {n: _leggi_regole(n) for n in FILE_DELLA_PAGINA_REGOLE}
    testi_f, testi_s, testi_g = testi["fonti"], testi["stadi"], testi["generali"]
    per_fonte = {f["sorgente"]: f for f in testi_f.get("fonti", [])}
    per_stadio = {s["id"]: s for s in testi_s.get("stadi", [])}
    passi_di: dict[str, list] = {}


    piano = L0R.piano_in_vigore()
    for p in piano:
        passi_di.setdefault(p.sorgente, []).append(p)


    da_collegare = set()
    for p in L0R.piano_in_vigore(
        [p for p in getattr(L0R, "PASSI_DA_COLLEGARE", ()) if p not in L0R.PIANO]
    ):
        passi_di.setdefault(p.sorgente, []).append(p)
        da_collegare.add(p.sorgente)
    corsia_di = {nome: c for c, nomi in CORSIE.CORSIE_IN_PIU.items() for nome in nomi}
    corsia_di |= {
        p.nome: p.corsia
        for sid in da_collegare
        for p in passi_di[sid]
        if getattr(p, "corsia", "base") != "base"
    }

    fonti_out = []

    chiuse = [
        sid
        for sid in per_fonte
        if sid not in passi_di
        and sid not in L0R.MANUALI
        and getattr(sorgenti.SORGENTI.get(sid), "natura", "") == "chiusa"
    ]
    for sid in [*passi_di, *L0R.MANUALI, *chiuse]:
        reg = sorgenti.SORGENTI.get(sid)
        passi = passi_di.get(sid, [])
        t = per_fonte.get(sid, {})
        regole = [_regola(r) for r in t.get("regole_di_owner", [])]
        fonti_out.append(
            {
                "id": sid,
                "nome": P.nome_fonte(sid),
                "a_mano": sid in L0R.MANUALI,
                "chiusa": sid in chiuse,

                "da_collegare": sid in da_collegare,
                "come_a_mano": P.COME_A_MANO.get(sid, ""),
                "natura": P.NATURE.get(reg.natura, reg.natura) if reg else "",
                "ritmo_giorni": reg.ritmo_giorni if reg else None,
                "passi": [
                    {
                        "nome": P.PASSI_GIRO.get(p.nome, P.nome_fonte(sid)),
                        "tetto_s": p.timeout_s,


                        "comando": _comando_a_vista(p.args),
                    }
                    for p in passi
                ],
                "tentativi": TENTATIVI_L0 if passi else 0,
                "corsia": next(
                    (corsia_di[p.nome] for p in passi if p.nome in corsia_di),
                    "base" if passi else "",
                ),
                "leggera": sid in CORSIE.LEGGERE,

                "corsia_vista": CORSIE.corsia_vista(sid, piano),
                "cosa_scarica": _testo_lingua(t, "cosa_scarica"),
                "incrementale": _testo_lingua(t, "incrementale"),

                "cosa_salta": _elenco_lingua(t, "cosa_salta"),
                "limiti": _elenco_lingua(t, "limiti"),
                "dove_scrive": _elenco_lingua(t, "dove_scrive"),
                "regole_di_owner": regole,
                "conteggio": _conta_regole(regole),
                "errori": _elenco(t.get("errori_catalogo")),
                "prove": _prove_di_oggi(t),
                "note": _nota_di_oggi(t),
                "con_regole": bool(t),
            }
        )

    stadi_out = []
    for numero, p in enumerate(XPR.CATENA, start=1):
        t = per_stadio.get(p.id, {})
        regole = [_regola(r) for r in t.get("regole_di_owner", [])]
        stadi_out.append(
            {
                "id": p.id,
                "numero": numero,
                "nome": P.nome_stadio(p.id, p.nome),
                "nome_tecnico": p.nome,
                "frase": P.frase_stadio(p.id),
                "strato": p.strato,

                "pagato": p.coi_modelli,
                "abbonamento": p.coi_modelli,


                "coi_modelli_frase": _coi_modelli_frase(p),
                "fuori_ciclo": p.tipo == "fuori_ciclo",
                "perimetri": [P.RUN[m]["nome"] for m in MODI if p.nel_perimetro(m)],
                "tetto_s": _tetto_stadio(p),

                "script": _testo_lingua(t, "script"),
                "argomenti": _testo_lingua(t, "argomenti"),
                "cosa_fa": _testo_lingua(t, "cosa_fa"),
                "incrementale": _testo_lingua(t, "incrementale"),
                "memoria": _testo_lingua(t, "memoria"),
                "se_fallisce": _testo_lingua(t, "se_fallisce"),
                "legge": _elenco_lingua(t, "legge"),
                "scrive": _elenco_lingua(t, "scrive"),
                "dipende_da": _testo_lingua(t, "dipende_da"),
                "chi_lo_usa": _testo_lingua(t, "chi_lo_usa"),
                "spesa": _spesa(t.get("spesa")),
                "regole_di_owner": regole,
                "conteggio": _conta_regole(regole),
                "prove": _prove_di_oggi(t),
                "note": _nota_di_oggi(t),
                "con_regole": bool(t),
            }
        )


    generali = [_regola(g) for g in testi_g.get("generali", [])]
    tutte = [r for x in (*fonti_out, *stadi_out) for r in x["regole_di_owner"]] + generali
    return {
        "ok": True,
        "contratto": CONTRATTO,
        "verificate": testi_f.get("verificate") or testi_s.get("verificate"),

        "ricontrollate": testi_f.get("ricontrollate") or testi_s.get("ricontrollate"),
        "come": testi_f.get("come") or testi_s.get("come", ""),
        "generali": generali,
        "fonti": fonti_out,
        "stadi": stadi_out,
        "senza_regole": {
            "fonti": [f["id"] for f in fonti_out if not f["con_regole"]],
            "stadi": [s["id"] for s in stadi_out if not s["con_regole"]],
        },
        "conteggio": _conta_regole(tutte),


        "audio": _regole_audio(),
    }





_VIETATI_PER_OWNER_COPPIE: Coppie = {
    "valore": (
        (
            re.compile(r"\b[\w-]+\.(py|json|parquet|jsonl|sh|md)\b"),
            ("un nome di file", "a file name"),
        ),
        (re.compile(r"(?<![\w-])--[a-z]"), ("un'opzione", "an option")),
        (re.compile(r"~/|/Users/"), ("un percorso", "a path")),
    )
}
_VIETATI_PER_OWNER = scegli(_VIETATI_PER_OWNER_COPPIE)["valore"]

# Optional writing-style rules, loaded from user config; empty by default so the
# product ships with no personal writing style. Each entry is (compiled_regex, label).
_REGOLE_STILE: tuple[tuple[re.Pattern, str], ...] = ()


def problemi_di_parole(dove: str, testo) -> list[str]:
    ""
    from titolare import T

    out = []
    for rx, cosa in (*_VIETATI_PER_OWNER, *_REGOLE_STILE):
        if m := rx.search(str(testo)):
            out.append(
                L(
                    f"{dove} ha {cosa} nelle parole per {T.it.nome} («{m.group(0)}»)",
                    f"{dove} has {cosa} in the words for {T.en.nome} (“{m.group(0)}”)",
                )
            )
    return out


def _stringhe(v):
    ""
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _stringhe(x)
    elif isinstance(v, list | tuple):
        for x in v:
            yield from _stringhe(x)


def problemi_parole_motore(parole: list[tuple[str, str]] | None = None) -> list[str]:
    ""
    elenco = parole if parole is not None else parole_del_motore()
    return [x for dove, testo in elenco for x in problemi_di_parole(dove, testo)]



PAROLE_NUOVE_DEL_MOTORE: tuple[str, ...] = (
    "ABBONAMENTI",

    "STATO_MAC",

    "APP",
    "CONTI_NOMI",
    "CONTROLLI",
    "CONTROLLI_DI_FONTE",
    "CONTROLLI_SOGLIE",

    "DA_COLLEGARE_COME",
    "DA_COLLEGARE_SERVE",
    "DA_FUORI",

    "EDIZIONE",
    "ESITO_RUN",
    "FOGLIO_RUN",

    "FOGLIO_RUN_STIMA",
    "FONTI_PAGINA",
    "GENERALE",

    "GIORNI",
    "GIORNI_CORTI",
    "GIORNO_VICINO",

    "GUARDIE_DEL_RUN",

    "IMPOSTAZIONI",

    "PERMESSI",
    "K1_CORSIE",
    "K1_FRASI",
    "K1_TETTI",
    "LAVORI",
    "LAVORI_GIORNI",
    "MESI",
    "MESI_CORTI",
    "MODIFICHE",
    "NOTIFICHE",
    "PAGINA_RUN",
    "PAGINE_DATI",

    "PASSO_SALTATO",

    "PROGETTI",

    "RIPARTENZA",
    "RIPRESE",

    "RUN_E_STIMA",
    "STADI_COI_MODELLI",
    "STATO_MODELLI",

    "STATO_MODELLI_FUORI_PERCHE",
    "UNITA_LAVORO",

    "AVVISI_DI_OVERVIEW",

    "CONTI_E_QUANDO",

    "SEZIONI_SOLO_EDIZIONE",

    "NOTTE",
)


def parole_del_motore() -> list[tuple[str, str]]:
    ""

    out = []
    for nome in (
        "STADI",
        "FONTI",
        "COME_A_MANO",
        "PASSI_A_MANO",
        "A_PARTE",
        "TOCCA_A_TE",
        "PASSI_GIRO",
        "NATURE",
    ):
        for k, v in getattr(P, nome).items():
            out += [(f"sb_parole.{nome}[{k}]", x) for x in _stringhe(v)]
    for nome in ("GRUPPI_FONTI", "FASI"):
        for i, v in enumerate(getattr(P, nome)):
            out += [(f"sb_parole.{nome}[{i}]", x) for x in _stringhe(v)]
    for k, v in P.RUN.items():
        out += [(f"sb_parole.RUN[{k}]", x) for x in _stringhe(v)]
    for gruppo, voci in P.VOCABOLARIO.items():
        for k, v in voci.items():
            out += [
                (f"sb_parole.VOCABOLARIO[{gruppo}][{k}].{campo}", v.get(campo, ""))
                for campo in ("parola", "aiuto", "titolo")
            ]
    out += [(f"sb_parole.GUIDA[{k}]", x) for k, v in P.GUIDA.items() for x in _stringhe(v)]

    for nome in ("CAPSULA", "COMPLETA"):
        out += [(f"sb_parole.{nome}[{k}]", v) for k, v in getattr(P, nome).items()]

    out += [(f"sb_parole.AVVISI[{k}]", v) for k, v in P.AVVISI.items()]
    out += [(f"sb_parole.SEZIONI[{k}]", x) for k, v in P.SEZIONI.items() for x in _stringhe(v)]


    for nome in PAROLE_NUOVE_DEL_MOTORE:

        v = getattr(P, nome, None)
        if v is None:
            continue
        voci = v.items() if isinstance(v, dict) else enumerate(v)
        for k, x in voci:
            out += [(f"sb_parole.{nome}[{k}]", t) for t in _stringhe(x)]
    import sb_inspiration
    import sb_pagine

    out += [(f"sb_pagine.TESTI[{k}]", v) for k, v in sb_pagine.TESTI.items()]

    for nome in ("TESTI", "FRASI"):
        out += [
            (f"sb_inspiration.{nome}[{k}]", v) for k, v in getattr(sb_inspiration, nome).items()
        ]
    for s in sb_inspiration.SCHEDE:
        out += [(f"sb_inspiration.SCHEDE[{s['id']}].{c}", s[c]) for c in ("nome", "aiuto", "vuota")]
    for k, v in sb_inspiration.TIPI.items():
        out += [(f"sb_inspiration.TIPI[{k}]", v[0]), (f"sb_inspiration.TIPI[{k}].segno", v[3])]
    for voce in (*ERR.CATALOGO, ERR.SCONOSCIUTO):
        out += [
            (f"sb_errori {voce.id}.causa", voce.causa),
            (f"sb_errori {voce.id}.rimedio", voce.rimedio),
        ]
    for k, v in RIPRESA.FERMA.items():
        out += [(f"sb_ripresa.FERMA[{k}]", x) for x in _stringhe(v)]

    out += [(f"AUTOMATISMI[{k}]", v) for k, v in AUTOMATISMI.items()]
    return out


def problemi_regole(testi: dict | None = None) -> list[str]:
    ""







    t = testi if testi is not None else {n: _leggi_regole(n) for n in FILE_DELLE_REGOLE}
    fonti = t.get("fonti", {}).get("fonti", [])
    stadi = t.get("stadi", {}).get("stadi", [])
    generali = t.get("generali", {}).get("generali", [])
    problemi: list[str] = []


    chiuse = {sid for sid, s in sorgenti.SORGENTI.items() if s.natura == "chiusa"}
    for cosa, attesi, ammessi, scritti in (
        (
            L("fonte", "source"),

            {p.sorgente for p in (*L0R.PIANO, *getattr(L0R, "PASSI_DA_COLLEGARE", ()))}
            | set(L0R.MANUALI),
            chiuse,
            [f.get("sorgente") for f in fonti],
        ),
        (L("stadio", "stage"), {p.id for p in XPR.CATENA}, set(), [s.get("id") for s in stadi]),
    ):
        problemi += [
            L(f"{cosa} {x} scritto due volte", f"{cosa} {x} written twice")
            for x in sorted({x for x in scritti if scritti.count(x) > 1})
        ]
        problemi += [
            L(f"{cosa} {x} senza regole", f"{cosa} {x} without rules")
            for x in sorted(attesi - set(scritti))
        ]
        problemi += [
            L(f"{cosa} {x} ha regole ma non c'è più", f"{cosa} {x} has rules but no longer exists")
            for x in sorted(set(scritti) - attesi - ammessi, key=str)
        ]

    regole = [
        *(
            (L(f"fonte {f.get('sorgente')}", f"source {f.get('sorgente')}"), r)
            for f in fonti
            for r in f.get("regole_di_owner", [])
        ),
        *(
            (L(f"stadio {s.get('id')}", f"stage {s.get('id')}"), r)
            for s in stadi
            for r in s.get("regole_di_owner", [])
        ),
        *((L(f"generale {g.get('id')}", f"general {g.get('id')}"), g) for g in generali),
    ]
    for dove, r in regole:
        manca = [
            nome
            for nome, c in (
                (L("il testo", "the text"), r.get("regola")),
                (L("l'esito", "the outcome"), r.get("rispettata") in ESITI_REGOLA),
                (
                    L("la data", "the date"),
                    re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("quando", ""))),
                ),
                (L("la fonte", "the source"), r.get("fonte")),
                (L("la prova", "the proof"), r.get("prova") or r.get("dove_nel_codice")),
            )
            if not c
        ]
        if manca:
            problemi.append(
                L(
                    f"{dove}, una regola senza {', '.join(manca)}",
                    f"{dove}, a rule without {', '.join(manca)}",
                )
            )

    parole = [
        *(
            (f"{f.get('sorgente')}.{c}", f.get(c, ""))
            for f in fonti
            for c in (
                "cosa_scarica",
                "incrementale",
                "cosa_scarica_en",
                "incrementale_en",
                "note_en",
            )
        ),
        *(
            (f"{f.get('sorgente')}.{c}[{i}]", v)
            for f in fonti
            for c in ("cosa_salta", "limiti")
            for i, v in enumerate(f.get(c, []))
        ),
        *(
            (f"{s.get('id')}.{c}", s.get(c, ""))
            for s in stadi
            for c in ("cosa_fa", "incrementale", "memoria", "se_fallisce")
            for c in (c, f"{c}_en")
        ),
        *(
            (f"{s.get('id')}.{c}", s.get(c, ""))
            for s in stadi
            for c in ("note_en", "dipende_da_en", "chi_lo_usa_en")
        ),
        *(
            (L(f"{dove}, la regola", f"{dove}, the rule"), r.get("regola", ""))
            for dove, r in regole
        ),
        *(
            (L(f"{dove}, il perché", f"{dove}, the reason"), r.get("perche", ""))
            for dove, r in regole
        ),

        *(
            (f"{dove}, {c}", r.get(c, ""))
            for dove, r in regole
            for c in ("regola_en", "perche_en", "prova_en")
        ),
    ]
    for dove, testo in parole:
        problemi += problemi_di_parole(dove, testo)


    problemi += [
        L(f"stadio {x} senza l'inglese", f"stage {x} without English")
        for x in campi_senza_inglese(stadi, "id", CAMPI_EN_STADI, ELENCHI_EN_STADI)
    ]


    problemi += [
        L(f"fonte {x} senza l'inglese", f"source {x} without English")
        for x in campi_senza_inglese(fonti, "sorgente", CAMPI_EN_FONTI, ELENCHI_EN_FONTI)
    ]
    for f in fonti:
        for c in ("cosa_salta_en", "limiti_en"):
            for i, v in enumerate(f.get(c) or []):
                problemi += problemi_di_parole(f"{f.get('sorgente')}.{c}[{i}]", v)
        for i, r in enumerate(f.get("regole_di_owner", [])):
            problemi += problemi_di_parole(
                f"{f.get('sorgente')}[{i}].fonte_en", r.get("fonte_en", "")
            )



    problemi += [
        L(f"generale {x} senza l'inglese", f"general {x} without English")
        for x in campi_senza_inglese(generali, "id", CAMPI_EN_REGOLA)
    ]
    for g in generali:
        problemi += problemi_di_parole(
            L(f"generale {g.get('id')}, fonte_en", f"general {g.get('id')}, fonte_en"),
            g.get("fonte_en", ""),
        )


    giro = (_tools_del_run() / "cross-source" / "xs-l0-refresh.py").read_text(encoding="utf-8")
    if f"for tentativo in {tuple(range(1, TENTATIVI_L0 + 1))}" not in giro:
        problemi.append(
            L(
                f"i tentativi del giro non sono più {TENTATIVI_L0}: TENTATIVI_L0 va allineato al codice",
                f"the run's attempts are no longer {TENTATIVI_L0}: TENTATIVI_L0 must be aligned with the code",
            )
        )
    problemi += problemi_regole_audio(t.get("audio"))



    problemi += [L(f"catalogo della catena, {p}", f"chain catalog, {p}") for p in XPR.controlla()]
    return problemi






















_RE_CITAZIONE = re.compile(r"«[^»]+»|“[^”]+”|„[^“”]+[“”]|‘[^’]+’|‹[^›]+›|<<[^>]+>>|\"[^\"]+\"")

_FORMA_FONTE_DATA: Coppie = {"valore": ("AAAA-MM-GG · canale", "YYYY-MM-DD · channel")}
FORMA_FONTE_DATA = scegli(_FORMA_FONTE_DATA, "it")["valore"]


FORMA_FONTE_DATA_EN = scegli(_FORMA_FONTE_DATA, "en")["valore"]












_RE_FONTE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}(?:\s*·| · [^«»“”„‘‹›<>\"\n]{1,30})?")
_RE_APOSTROFI_A_CITAZIONE = re.compile(r"(?:^|\s)['’][^'’]+['’](?=$|\s|[.,;!?])")
_RE_COMINCIA_A_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")






_RE_CAMPO_FONTE = re.compile(r"fonte(?:_[a-z]{2})?")
_RE_FONTE_CHIAVE = re.compile(r"dati_propri:[\w.-]+:[\w.-]+")


def _fonte_in_forma(testo: str) -> bool:
    ""
    t = (testo or "").strip()
    if _RE_FONTE_CHIAVE.fullmatch(t):
        return True
    return bool(_RE_FONTE_DATA.fullmatch(t)) and not _RE_APOSTROFI_A_CITAZIONE.search(t)


def _regole_dell_ultimo_commit(
    radice: Path | None = None, regole: Path | None = None
) -> tuple[dict | None, str]:
    ""








    radice = radice or ROOT
    regole = regole or REGOLE
    try:
        rel = regole.resolve().relative_to(radice.resolve()).as_posix()
    except ValueError:
        return None, L(
            "la cartella delle regole non sta nel repo", "the rules folder is not in the repo"
        )

    def git(*a: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(radice), *a], capture_output=True, text=True, timeout=30
        )

    try:
        if git("rev-parse", "--verify", "-q", "HEAD").returncode != 0:
            return None, L(
                "nessun ultimo commit (repo senza commit, o fuori da git)",
                "no last commit (a repo without commits, or outside git)",
            )
        prima: dict = {}
        trovati = 0
        for nome in FILE_DELLE_REGOLE:
            r = git("show", f"HEAD:{rel}/{nome}.json")
            trovati += r.returncode == 0
            try:
                prima[nome] = json.loads(r.stdout) if r.returncode == 0 else {}
            except ValueError:
                prima[nome] = {}
    except (OSError, subprocess.SubprocessError) as e:
        return None, L(
            f"git non risponde ({type(e).__name__})", f"git does not answer ({type(e).__name__})"
        )
    if not trovati:
        return None, L(
            f"nessuno dei {len(FILE_DELLE_REGOLE)} file delle regole nell'ultimo commit ({rel})",
            f"none of the {len(FILE_DELLE_REGOLE)} rule files in the last commit ({rel})",
        )
    return prima, ""


def _avviso_fonte(dove: str, nuove: int, a_data: bool) -> str:
    ""


    if a_data and nuove > 1:
        return L(
            f"{dove}, la fonte è già a data ma porta {nuove} citazioni fra virgolette nuove (il commit passa): le "
            f"citazioni si tolgono e resta «{FORMA_FONTE_DATA}»",
            f"{dove}, the source is already dated but carries {nuove} new quotes (the commit goes through): drop the "
            f"quotes and keep “{FORMA_FONTE_DATA_EN}”",
        )
    if a_data:
        return L(
            f"{dove}, la fonte è già a data ma porta una citazione fra virgolette nuova (il commit passa): la "
            f"citazione si toglie e resta «{FORMA_FONTE_DATA}»",
            f"{dove}, the source is already dated but carries a new quote (the commit goes through): drop the quote "
            f"and keep “{FORMA_FONTE_DATA_EN}”",
        )
    if nuove > 1:
        return L(
            f"{dove}, la fonte porta {nuove} citazioni fra virgolette nuove (il commit passa): la fonte di una "
            f"regola si scrive «{FORMA_FONTE_DATA}»",
            f"{dove}, the source carries {nuove} new quotes (the commit goes through): a rule's source is written "
            f"“{FORMA_FONTE_DATA_EN}”",
        )
    return L(
        f"{dove}, la fonte porta una citazione fra virgolette nuova (il commit passa): la fonte di una regola si "
        f"scrive «{FORMA_FONTE_DATA}»",
        f"{dove}, the source carries a new quote (the commit goes through): a rule's source is written "
        f"“{FORMA_FONTE_DATA_EN}”",
    )


def avvisi_regole(testi: dict | None = None, prima: dict | None = None) -> list[str]:
    ""





    from collections import Counter

    from titolare import T

    t = testi if testi is not None else {n: _leggi_regole(n) for n in FILE_DELLE_REGOLE}
    if prima is None:
        prima, perche = _regole_dell_ultimo_commit()
        if prima is None:
            return [
                L(
                    f"non ho potuto guardare le fonti delle regole nuove: {perche}",
                    f"I could not look at the sources of the new rules: {perche}",
                )
            ]

    def regole(d: dict):
        ""

        for f in d.get("fonti", {}).get("fonti", []):
            for i, r in enumerate(f.get("regole_di_owner", []), 1):
                yield L(f"fonte {f.get('sorgente')}", f"source {f.get('sorgente')}"), i, r
        for s in d.get("stadi", {}).get("stadi", []):
            for i, r in enumerate(s.get("regole_di_owner", []), 1):
                yield L(f"stadio {s.get('id')}", f"stage {s.get('id')}"), i, r
        for g in d.get("generali", {}).get("generali", []):
            yield L(f"generale {g.get('id')}", f"general {g.get('id')}"), None, g

    def campi(r: dict) -> list[str]:
        ""


        return sorted(k for k in r if isinstance(k, str) and _RE_CAMPO_FONTE.fullmatch(k))

    def citazioni(r: dict) -> list[str]:
        return [c for campo in campi(r) for c in _RE_CITAZIONE.findall(str(r.get(campo) or ""))]

    def coppia(r: dict) -> tuple:

        return tuple((k, str(r.get(k))) for k in campi(r) if r.get(k))

    gia = Counter(c for _, _, r in regole(prima) for c in citazioni(r))



    al_posto = Counter((dove, coppia(r)) for dove, _, r in regole(prima))
    coppie = Counter(coppia(r) for _, _, r in regole(prima))
    fuori_posto, altre = [], []
    for dove, chi, r in regole(t):
        if al_posto[(dove, coppia(r))] > 0:
            al_posto[(dove, coppia(r))] -= 1
            coppie[coppia(r)] -= 1
            gia.subtract(citazioni(r))
        else:
            fuori_posto.append((dove, chi, r))
    for dove, chi, r in fuori_posto:
        if coppie[coppia(r)] > 0:
            coppie[coppia(r)] -= 1
            gia.subtract(citazioni(r))
        else:
            altre.append((dove, chi, r))
    avvisi: list[str] = []
    for dove, chi, r in altre:


        per_lingua = []

        a_data = False
        for campo in campi(r):
            nuove_qui = 0
            for c in _RE_CITAZIONE.findall(str(r.get(campo) or "")):
                if gia[c] > 0:
                    gia[c] -= 1
                else:
                    nuove_qui += 1
            per_lingua.append(nuove_qui)
            a_data = a_data or bool(
                nuove_qui and _RE_COMINCIA_A_DATA.match(str(r.get(campo) or "").strip())
            )
        nuove = max(per_lingua, default=0)
        if nuove:

            dove = dove if chi is None else L(f"{dove}, regola {chi}", f"{dove}, rule {chi}")
            avvisi.append(_avviso_fonte(dove, nuove, a_data))

    try:
        return avvisi + avvisi_regole_audio(t.get("audio"), prima.get("audio"))

    except Exception as e:  # noqa: BLE001
        return avvisi + [
            L(
                f"non ho potuto guardare le parole {T.it.di} nuove del registro Audio: una forma che non so leggere "
                f"({type(e).__name__})",
                f"I could not look at {T.en.di} new quotes in the Audio register: a shape I cannot read "
                f"({type(e).__name__})",
            )
        ]




_PAROLE_PIANTATE = "The service reads rules.json in ~/data, try again."



def _sabota_regole() -> list[str]:
    ""
    vere = {n: _leggi_regole(n) for n in FILE_DELLE_REGOLE}

    def copia():
        return json.loads(json.dumps(vere))

    def stadio_tolto(t):
        t["stadi"]["stadi"].pop()

    def fonte_doppia(t):
        t["fonti"]["fonti"].append(t["fonti"]["fonti"][0])

    def regola_senza_esito(t):
        next(s for s in t["stadi"]["stadi"] if s.get("regole_di_owner"))["regole_di_owner"][0][
            "rispettata"
        ] = "forse"

    def file_nelle_parole(t):
        t["fonti"]["fonti"][0]["cosa_scarica"] += " Lo scrive in index.json"



    def soglia_non_nominata(t):
        a = t["audio"]
        interi = set(a.get("moduli_con_tutte_le_costanti") or [])
        nome = next(
            (s for v in a["voci"] for s in v.get("soglie") or [] if s.split(".")[0] in interi),
            None,
        )
        for v in a["voci"]:
            v["soglie"] = [s for s in v.get("soglie") or [] if s != nome]

    def soglia_che_non_esiste(t):
        t["audio"]["voci"][0].setdefault("soglie", []).append("au_ruoli.SOGLIA_CHE_NON_ESISTE")

    def parola_di_owner_senza_ora(t):
        v = next((v for v in t["audio"]["voci"] if v.get("parole_di_owner")), None)
        if v:
            v["parole_di_owner"][0]["quando"] = "2026-02-26"

    def superata_da_nessuna(t):
        t["audio"]["voci"][0].update(stato="superata", superata_da="regola-che-non-esiste")


    def fonte_senza_inglese(t):
        t["fonti"]["fonti"][0].pop("cosa_scarica_en", None)


    def generale_senza_inglese(t):
        t["generali"]["generali"][0].pop("perche_en", None)

    mancati = []
    guasti = (
        stadio_tolto,
        fonte_doppia,
        regola_senza_esito,
        file_nelle_parole,
        soglia_non_nominata,
        soglia_che_non_esiste,
        parola_di_owner_senza_ora,
        superata_da_nessuna,
        fonte_senza_inglese,
        generale_senza_inglese,
    )
    for guasto in guasti:
        t = copia()
        guasto(t)
        if len(problemi_regole(t)) <= len(problemi_regole(vere)):
            mancati.append(guasto.__name__)




    def fonte_con_citazione_nuova(t):
        r = next(s for s in t["stadi"]["stadi"] if s.get("regole_di_owner"))["regole_di_owner"][0]
        r["fonte"] = str(r.get("fonte") or "") + " «una frase piantata dal sabotaggio»"

    def fonte_en_con_citazione_nuova(t):
        t["generali"]["generali"][0]["fonte_en"] = "“a sentence planted by the sabotage”"

    def parola_di_owner_nuova(t):
        v = next((v for v in t["audio"]["voci"] if v.get("parole_di_owner")), None)
        if v:
            v["parole_di_owner"].append({**v["parole_di_owner"][0], "testo": "una frase piantata"})

    avvisi_piantati = (fonte_con_citazione_nuova, fonte_en_con_citazione_nuova, parola_di_owner_nuova)
    if avvisi_regole(vere, vere):
        mancati.append("avvisi_senza_niente_di_nuovo")
    for guasto in avvisi_piantati:
        t = copia()
        guasto(t)
        if not avvisi_regole(t, vere):
            mancati.append(guasto.__name__)

    t = copia()
    v = next((v for v in t["audio"]["voci"] if v.get("parole_di_owner")), None)
    if v:
        v["parole_di_owner"].append(
            {**v["parole_di_owner"][0], "testo": "dati_propri:regole-testi:prova-1"}
        )
        if avvisi_regole(t, vere):
            mancati.append("chiave_dei_dati_propri_avvisata")

    if len(problemi_parole_motore([("sb_errori finto.causa", _PAROLE_PIANTATE)])) < 2:
        mancati.append("parole_del_motore")

    del_catalogo = XPR.sabota_catalogo()
    mancati += [f"catalogo_{g}" for g in del_catalogo]





    _sabota_regole.avvisi = len(avvisi_piantati) + 1
    _sabota_regole.piantati = len(guasti) + 1 + 5 + _sabota_regole.avvisi
    return mancati


def _avvisi_difesi() -> list[str]:
    ""


    try:
        return avvisi_regole()

    except Exception as e:  # noqa: BLE001
        return [
            L(
                f"non ho potuto guardare le fonti delle regole nuove: un file delle regole dell'ultimo commit ha una "
                f"forma che non so leggere ({type(e).__name__})",
                f"I could not look at the sources of the new rules: a rules file of the last commit has a shape I "
                f"cannot read ({type(e).__name__})",
            )
        ]


def cmd_avvisi_regole() -> int:
    ""



    try:
        avvisi = _avvisi_difesi()

    except Exception as e:  # noqa: BLE001
        avvisi = [f"I could not look at the sources of the new rules ({type(e).__name__})"]
    for a in avvisi:
        try:
            print(f"⚠ {a}")

        except Exception:  # noqa: BLE001
            break
    return 0


def cmd_controlla_regole(sabota: bool) -> int:

    import sb_frasi_tradotte as FRASI

    problemi = problemi_regole() + problemi_parole_motore() + FRASI.problemi()
    for p in problemi:
        print(f"✗ {p}")

    for a in _avvisi_difesi():
        print(f"⚠ {a}")
    mancati = _sabota_regole() if sabota else []
    if sabota:
        mancati += [f"frase_tradotta_{g}" for g in FRASI.sabota()]
    for g in mancati:
        print(
            L(
                f"✗ la guardia non vede il guasto piantato «{g}»",
                f"✗ the guard does not see the planted fault “{g}”",
            )
        )
    if not problemi and not mancati:
        audio = len(_leggi_regole("audio").get("voci") or [])
        piantati = getattr(_sabota_regole, "piantati", 0) + len(FRASI.SABOTAGGI)
        print(
            L(
                f"regole della sezione Regole a posto: {len(L0R.PIANO)} passi del giro, {len(XPR.CATENA)} stadi, "
                f"{len(parole_del_motore())} parole del motore, {audio} regole della zona Audio",
                f"rules of the Rules section are fine, {len(L0R.PIANO)} run steps, {len(XPR.CATENA)} stages, {len(parole_del_motore())} engine words, {audio} Audio area rules",
            )
            + (
                L(f", {piantati} guasti piantati visti", f", {piantati} planted faults seen")
                if sabota
                else ""
            )
        )
    return 1 if problemi or mancati else 0





DISCO_STORIA = SYSTEM / "secondbrain-disco.jsonl"





def _storia_disco(storia: list[dict], adesso: float) -> list[dict]:
    ""
    tenute: list[dict] = []
    ore_viste: set[int] = set()
    for s in storia:
        eta = adesso - s["t"]
        if eta <= 3 * 3600:
            tenute.append(s)
        elif eta <= 7 * 86400 and int(s["t"] // 3600) not in ore_viste:
            ore_viste.add(int(s["t"] // 3600))
            tenute.append(s)
    return tenute


def spazio_disco(adesso: float | None = None, uso=None) -> dict:
    ""
    adesso = adesso or time.time()
    try:
        u = uso or shutil.disk_usage(DATA_ROOT)
    except OSError:
        return {}
    try:
        storia = [
            json.loads(r)
            for r in DISCO_STORIA.read_text(encoding="utf-8").splitlines()
            if r.strip()
        ]
    except (OSError, ValueError):
        storia = []
    if not storia or adesso - storia[-1]["t"] >= 600:
        storia = _storia_disco([*storia, {"t": round(adesso), "libero": u.free}], adesso)

        try:
            if _secco_sul_vero(DISCO_STORIA):
                raise OSError("secco")
            sbk_config.scrivi_atomico(
                DISCO_STORIA, "\n".join(json.dumps(s) for s in storia) + "\n"
            )
        except OSError:
            pass
    recenti = [s for s in storia if adesso - s["t"] <= 3 * 3600]
    ritmo = None
    if recenti and adesso - recenti[0]["t"] >= 1800:
        ritmo = (recenti[0]["libero"] - u.free) / 1e9 / ((adesso - recenti[0]["t"]) / 3600)
    libero = u.free / 1e9
    pct = 100 * u.free / u.total if u.total else 100.0
    ore = libero / ritmo if ritmo and ritmo > 0.2 else None

    giorni = None
    vecchie = [s for s in storia if 86400 <= adesso - s["t"] <= 7 * 86400]
    if vecchie:
        al_giorno = (vecchie[0]["libero"] - u.free) / 1e9 / ((adesso - vecchie[0]["t"]) / 86400)
        if al_giorno > 0:
            giorni = libero / al_giorno
    s_ = IMP.leggi()["disco"]
    if (
        pct < s_["errore_pct"]
        or (giorni is not None and giorni < s_["autonomia_errore_giorni"])
        or (ore is not None and ore < 6)
    ):
        salute = "errore"
    elif (
        pct < s_["attenzione_pct"]
        or (giorni is not None and giorni < s_["autonomia_attenzione_giorni"])
        or (ritmo is not None and ritmo > s_["raffica_gb_ora"])
        or (ore is not None and ore < 24)
    ):
        salute = "attenzione"
    else:
        salute = "ok"


    motivo = None
    if salute != "ok":
        soglia_pct, soglia_giorni, ore_limite = (
            (s_["errore_pct"], s_["autonomia_errore_giorni"], 6)
            if salute == "errore"
            else (s_["attenzione_pct"], s_["autonomia_attenzione_giorni"], 24)
        )
        if pct < soglia_pct:
            motivo = "percento"
        elif giorni is not None and giorni < soglia_giorni:
            motivo = "autonomia"
        elif ore is not None and ore < ore_limite:
            motivo = "ore"
        else:
            motivo = "raffica"
    frase = L(
        f"Restano {libero:.0f} GB su {u.total / 1e9:.0f}.",
        f"{libero:.0f} GB left out of {u.total / 1e9:.0f}.",
    )
    if ritmo is not None and ritmo > 0.2:



        minuti = round((adesso - recenti[0]["t"]) / 60)
        frase += L(
            f" Negli ultimi {minuti} minuti ne sono spariti circa {ritmo:.0f} all'ora",
            f" In the last {minuti} minutes about {ritmo:.0f} disappeared per hour",
        )
        frase += (
            L(
                f", a questo ritmo finisce fra {durata(ore * 3600)}.",
                f", at this rate it runs out in {durata(ore * 3600)}.",
            )
            if ore is not None and ore < 24
            else "."
        )
    if giorni is not None:
        frase += L(
            f" Al ritmo della settimana bastano per circa {giorni:.0f} giorni.",
            f" At this week's pace they last about {giorni:.0f} days.",
        )
    if salute != "ok" and motivo != "raffica":
        frase += L(
            " Un disco pieno ferma i run e toglie al Mac lo spazio che gli serve per la memoria.",
            " A full disk stops runs and takes from the Mac the space it needs for memory.",
        )
    return {
        "libero_gb": round(libero),
        "totale_gb": round(u.total / 1e9),
        "ritmo_gb_ora": round(ritmo, 1) if ritmo is not None else None,
        "ore_alla_fine": round(ore, 1) if ore is not None else None,
        "percento_libero": round(pct, 1),
        "giorni_autonomia": round(giorni, 1) if giorni is not None else None,
        "salute": salute,
        "frase": frase,

        "motivo": motivo,
    }





def cmd_impostazioni() -> dict:
    ""

    return {
        "ok": True,
        "contratto": CONTRATTO,
        "soglie": IMP.descrivi(),
        "soglie_tutte": _soglie_tutte(),

        "parole": dict(P.IMPOSTAZIONI),
    }



_ACCESO = ("1", "true", "si", "sì", "acceso", "on")
_SPENTO = ("0", "false", "no", "spento", "off")


def _rifiuto_della_soglia(s) -> str:
    ""

    W = P.IMPOSTAZIONI
    if isinstance(s.partenza, bool):
        return W["rifiuto_acceso"]

    if s.minimo == -1 and -1 in dict(s.valori_a_parole):
        return W["rifiuto_fra_o_come_sopra"].format(
            min=0, max=s.massimo, unita=L(s.unita, s.unita_en or s.unita)
        )

    if s.unita in ("", "%"):
        return W["rifiuto_fra_senza_unita"].format(min=s.minimo, max=f"{s.massimo}{s.unita}")
    return W["rifiuto_fra"].format(
        min=s.minimo, max=s.massimo, unita=L(s.unita, s.unita_en or s.unita)
    )


def cmd_imposta(sezione: str, chiave: str, valore: str, da: str = "") -> dict:
    ""




    s = next((x for x in IMP.SOGLIE if (x.sezione, x.chiave) == (sezione, chiave)), None)
    if s is None:

        return {"ok": False, "errore": P.IMPOSTAZIONI["errore_sconosciuta"]}
    if isinstance(s.partenza, bool):

        testo = valore.strip().lower()
        if testo in _ACCESO:
            v: int | bool = True
        elif testo in _SPENTO:
            v = False
        else:
            return {"ok": False, "errore": _rifiuto_della_soglia(s)}
    else:
        try:
            v = int(valore)
        except ValueError:
            return {"ok": False, "errore": _rifiuto_della_soglia(s)}
    ok, perche = IMP.imposta(sezione, chiave, v, da=da)
    return {
        "ok": ok,
        "errore": (_rifiuto_della_soglia(s) if perche else None),
        "soglie": IMP.descrivi(),
        "soglie_tutte": _soglie_tutte(),
        "parole": dict(P.IMPOSTAZIONI),
    }



_RE_DRIVE_TENTATIVO_TESTO: Coppie = {
    "valore": (
        r"^── tentativo (\d+) · (\d\d/\d\d \d\d:\d\d:\d\d)",
        r"^── (?:attempt|tentativo) (\d+) · (\d\d/\d\d \d\d:\d\d:\d\d)",
    )
}
_RE_DRIVE_TENTATIVO = _DueForme(_RE_DRIVE_TENTATIVO_TESTO)
_RE_DRIVE_CASELLA = re.compile(r"INFO Account: (\S+)")
_RE_DRIVE_TROVATE = re.compile(r"\] Found (\d+) Shared Drives")
_RE_DRIVE_CARTELLA = re.compile(r"--- Shared Drive: (.+?) ---")
_RE_DRIVE_CERCA = re.compile(r"Searching files (shared with me|modified in last)")
_RE_DRIVE_FILE_TESTO: Coppie = {
    "valore": (
        r"\[(\d+)/(\d+)\] Processing\.\.\. \((\d+) downloaded, (\d+) invariati, (\d+) skipped\)",
        r"\[(\d+)/(\d+)\] Processing\.\.\. \((\d+) downloaded, (\d+) (?:unchanged|invariati), (\d+) skipped\)",
    )
}
_RE_DRIVE_FILE = _DueForme(_RE_DRIVE_FILE_TESTO)
_RE_DRIVE_FATTO_TESTO: Coppie = {
    "valore": (
        r"\] Done: (\d+) downloaded, (\d+) invariati, (\d+) skipped",
        r"\] Done: (\d+) downloaded, (\d+) (?:unchanged|invariati), (\d+) skipped",
    )
}
_RE_DRIVE_FATTO = _DueForme(_RE_DRIVE_FATTO_TESTO)
_RE_DRIVE_INDICE = re.compile(r"Master index: (\d+) total files tracked")


def _caselle_drive() -> list[str]:
    ""
    try:
        return list(
            json.loads((sbk_config.EMAILS_DIR / "accounts.json").read_text(encoding="utf-8"))
        )
    except (OSError, ValueError):
        return []


def _registro_drive() -> Path | None:
    ""
    return max(FULLRUN.glob("*/log/gdrive.log"), key=lambda p: p.stat().st_mtime, default=None)


def avanzamento_drive(righe: list[str], caselle: list[str]) -> dict | None:
    ""



    inizi = [i for i, r in enumerate(righe) if _RE_DRIVE_TENTATIVO.match(r)]
    if not inizi:
        return None
    m = _RE_DRIVE_TENTATIVO.match(righe[inizi[-1]])
    out: dict = {
        "tentativo": int(m.group(1)),
        "dalle": m.group(2),
        "casella": None,
        "caselle_prima": 0,
        "caselle_tot": len(caselle),
        "sezione": None,


        "cartelle_condivise": False,
        "condivisi_con_te": False,
        "cartella": None,
        "cartella_n": 0,
        "cartelle_tot": None,
        "file_i": None,
        "file_n": None,
        "scaricati": 0,
        "invariati": 0,
        "saltati": 0,
        "indice": None,
    }
    for r in righe[inizi[-1] + 1 :]:
        if mc := _RE_DRIVE_CASELLA.search(r):
            out.update(
                casella=mc.group(1), sezione=None, cartella=None, cartella_n=0, cartelle_tot=None
            )
            out.update(cartelle_condivise=False, condivisi_con_te=False)
            out["caselle_prima"] = (
                caselle.index(mc.group(1)) if mc.group(1) in caselle else out["caselle_prima"]
            )
            out.update(file_i=None, file_n=None)
        elif mt := _RE_DRIVE_TROVATE.search(r):
            out["cartelle_tot"] = int(mt.group(1))
        elif mk := _RE_DRIVE_CARTELLA.search(r):
            out.update(
                sezione=L("cartelle condivise", "shared drives"),
                cartelle_condivise=True,
                condivisi_con_te=False,
                cartella=mk.group(1).strip(),
                file_i=None,
                file_n=None,
            )
            out["cartella_n"] += 1
        elif ms := _RE_DRIVE_CERCA.search(r):
            sezione = (
                L("condivisi con te", "shared with you")
                if ms.group(1) == "shared with me"
                else L("i tuoi file", "your files")
            )
            out.update(sezione=sezione, cartella=None, file_i=None, file_n=None)
            out.update(cartelle_condivise=False, condivisi_con_te=ms.group(1) == "shared with me")
        elif mf := _RE_DRIVE_FILE.search(r):
            out.update(file_i=int(mf.group(1)), file_n=int(mf.group(2)))
        elif md := _RE_DRIVE_FATTO.search(r):
            out["scaricati"] += int(md.group(1))
            out["invariati"] += int(md.group(2))
            out["saltati"] += int(md.group(3))
        elif mi := _RE_DRIVE_INDICE.search(r):
            out["indice"] = int(mi.group(1))
    return out


def cmd_drive() -> dict:
    ""
    testi = {f["sorgente"]: f for f in _leggi_regole("fonti").get("fonti", [])}.get("gdrive", {})
    caselle = _caselle_drive()
    log = _registro_drive()
    av = None
    vivo = False
    if log is not None:
        righe = log.read_text(encoding="utf-8", errors="replace").splitlines()
        av = avanzamento_drive(righe, caselle)
        segno = time.time() - log.stat().st_mtime
        vivo = segno < 300 and bool(_processi_pipeline_vivi("gd-l0-download.py"))
        if av is not None:
            av["vivo"] = vivo
            av["ultimo_segno_s"] = round(segno)
            av["registro"] = str(log)
    return {
        "ok": True,
        "contratto": CONTRATTO,
        "soglie": IMP.descrivi("drive"),
        "frase": IMP.frase("drive"),
        "tentativi": TENTATIVI_L0,
        "caselle": caselle,
        "incrementale": _testo(testi.get("incrementale")),
        "cosa_salta": _elenco(testi.get("cosa_salta")),
        "avanzamento": av,
    }


def _processi_pipeline_vivi(script: str) -> list[int]:
    ""

    return _U.pid_vivi(script)




_RE_GUARDIANO_TESTO: Coppie = {
    "valore": (
        r"elif waited > _PONTE_S:\n\s+log\.error\(\n\s+\"  \[risorse\] pressione non rientra",
        r"elif waited > _PONTE_S:\n\s+log\.error\(\n\s+\"  \[(?:resources|risorse)\] "
        r"(?:pressure not back|pressione non rientra)",
    )
}
_RE_GUARDIANO = {
    "attesa_s": re.compile(r"wait_for_headroom\(timeout_s=(\d+)"),

    "attesa_senza_tetto": re.compile(r"while \(adesso := pressure\(\)\)\.seg_ratio >= SEG_YIELD:"),
    "fattore": re.compile(r"job_bytes \* ([\d.]+)\)\s*#\s*intervento"),


    "ponte_s": re.compile(r"^_PONTE_S = (\d+)", re.M),
    "rientro_frazione": re.compile(r"if seg < SEG_CRITICAL \* ([\d.]+):"),
    "pericolo_ponte": _DueForme(_RE_GUARDIANO_TESTO),
    "passo_s": re.compile(r"^_GUARDIA_OGNI_S = (\d+)", re.M),
}


def _numeri_guardiano() -> dict:
    try:

        testo = (_tools_del_run() / "cross-source" / "xs-pipeline-run.py").read_text(
            encoding="utf-8"
        )
    except OSError:
        return {}
    out: dict = {}
    for k, rx in _RE_GUARDIANO.items():
        m = rx.search(testo)
        if not m:
            out[k] = None
        elif k in ("attesa_senza_tetto", "pericolo_ponte"):
            out[k] = True
        else:
            out[k] = float(m.group(1)) if k in ("fattore", "rientro_frazione") else int(m.group(1))
    return out


def _il(pct: int) -> str:
    ""
    return L("l'", "") if str(pct).startswith("8") or pct == 11 else L("il ", "")



_SOGLIE_PRESSIONE: Coppie = {
    "valore": (
        ("SEG_OK", ("Sotto, tutto a piena velocità.", "Below, everything at full speed.")),
        ("SEG_ADMIT_MAX", ("Sopra, non partono lavori nuovi.", "Above, no new jobs start.")),
        (
            "SEG_WARN",
            (
                "Sopra, gli step aspettano prima di partire, fino a un quarto d'ora.",
                "Above, steps wait before starting, up to fifteen minutes.",
            ),
        ),
        (
            "SEG_YIELD",
            (
                "Sopra, gli step non partono finché non scende, e chi sa farlo salva il punto e cede il posto.",
                "Above, steps don't start until it drops, and those that can save their place and yield it.",
            ),
        ),
        (
            "SEG_CRITICAL",
            (
                "Sopra, il guardiano congela gli step e li chiude se non rientra subito.",
                "Above, the guard freezes steps and closes them if it doesn't drop right away.",
            ),
        ),
        ("SEG_PANIC", ("Il muro del riavvio.", "The restart wall.")),
    )
}
SOGLIE_PRESSIONE = scegli(_SOGLIE_PRESSIONE)["valore"]


def guardiano() -> dict:
    ""




    import sbk_resources as R

    prima = R.SOLA_LETTURA
    if _secco_sul_vero(R.DEMAND_HISTORY) or _secco_sul_vero(R.LEASE_DIR):
        R.SOLA_LETTURA = True
    try:
        return _guardiano_letto()
    finally:
        R.SOLA_LETTURA = prima


def _guardiano_letto() -> dict:
    ""

    import pipeline_dlq
    import sbk_resources as R

    try:
        p = R.pressure()
        pressione = {
            "pct": round(p.seg_ratio * 100),
            "livello": p.level,
            "grado": R.level_for(p.seg_ratio),
        }
    except Exception as e:  # noqa: BLE001
        pressione = {
            "pct": None,
            "livello": L(
                f"non misurata ({type(e).__name__})", f"not measured ({type(e).__name__})"
            ),
            "grado": None,
        }
    try:
        b = R.budget()
        st = R.shared_state()
        budget_job = {
            "job_gb": round(b.job_bytes / 1024**3, 1),
            "lavori": st.n_leases,
            "pool_pct": round(st.pool_frac * 100),
        }
    except Exception:  # noqa: BLE001
        budget_job = None
    soglie = [
        {"nome": n, "pct": round(getattr(R, n) * 100), "cosa": cosa}
        for n, cosa in SOGLIE_PRESSIONE
        if isinstance(getattr(R, n, None), int | float)
    ]
    n = _numeri_guardiano()
    scelta = IMP.leggi()["guardiano"]
    regole = []
    if n.get("attesa_s") and n.get("attesa_senza_tetto"):
        warn, resa = round(R.SEG_WARN * 100), round(R.SEG_YIELD * 100)
        regole.append(
            L(
                f"Prima di ogni step, se la memoria è sotto pressione, aspetta fino a {n['attesa_s'] // 60} minuti. "
                f"Se la pressione resta sopra {_il(resa)}{resa}% aspetta finché non scende, fra {_il(warn)}{warn}% e "
                f"{_il(resa)}{resa}% parte con un budget ridotto.",
                f"Before each step, if memory is under pressure, it waits up to {n['attesa_s'] // 60} minutes. If pressure stays above {_il(resa)}{resa}% it waits until it drops, between {_il(warn)}{warn}% and {_il(resa)}{resa}% it starts with a reduced budget.",
            )
        )
    elif n.get("attesa_s"):
        regole.append(
            L(
                f"Prima di ogni step, se la memoria è sotto pressione, aspetta fino a {n['attesa_s'] // 60} minuti. "
                "Poi lo step parte lo stesso, con un budget ridotto.",
                f"Before each step, if memory is under pressure, it waits up to {n['attesa_s'] // 60} minutes. Then the step starts anyway, with a reduced budget.",
            )
        )
    if scelta["solo_pericolo"]:
        regole.append(
            L(
                "Se uno step supera il suo budget lo lascia lavorare e lo scrive nel registro. Lo ferma solo quando il "
                "Mac arriva alla soglia critica.",
                "If a step exceeds its budget it lets it work and writes it to the log. It stops it only when the "
                "Mac reaches the critical threshold.",
            )
        )
    elif n.get("fattore") and n.get("ponte_s"):
        regole.append(
            L(
                f"Se uno step supera di {str(n['fattore']).replace('.', ',')} volte il suo budget, lo congela e dopo "
                f"{n['ponte_s']} secondi lo chiude, anche quando il resto del Mac è tranquillo.",
                f"If a step exceeds its budget by {n['fattore']} times, it freezes it and after {n['ponte_s']} seconds closes it, even when the rest of the Mac is calm.",
            )
        )
    if scelta["memoria_minima"] and getattr(R, "SEG_OK", None):
        gb = R.total_ram_bytes() * scelta["memoria_minima"] / 100 / 1024**3
        regole.append(
            L(
                f"Con la memoria sotto il {round(R.SEG_OK * 100)}%, uno step ha almeno il {scelta['memoria_minima']}% "
                f"della RAM, circa {round(gb)} GB, anche se le altre app ne tengono tanta.",
                f"With memory below {round(R.SEG_OK * 100)}%, a step gets at least {scelta['memoria_minima']}% of RAM, about {round(gb)} GB, even if the other apps hold a lot.",
            )
        )
    if n.get("pericolo_ponte") and n.get("ponte_s"):
        regole.append(
            L(
                "Se il Mac arriva alla soglia critica, congela lo step. Lo riprende appena la pressione rientra, e se in "
                f"{n['ponte_s']} secondi non rientra lo chiude e lo riprova quando c'è spazio.",
                f"If the Mac reaches the critical threshold, it freezes the step. It resumes it as soon as pressure drops, and if it doesn't drop within {n['ponte_s']} seconds it closes it and retries when there's space.",
            )
        )
    if n.get("passo_s"):
        regole.append(
            L(
                f"Guarda la memoria dello step ogni {n['passo_s']} secondi.",
                f"It checks the step's memory every {n['passo_s']} seconds.",
            )
        )
    interventi = []
    try:
        for f in pipeline_dlq.get_all_failures(include_resolved=True):
            if f.get("error_type") != "memory_kill":
                continue
            msg = f.get("error_message") or ""
            interventi.append(
                {

                    "quando": _locale_da_utc(f.get("timestamp")),
                    "step": f.get("source") or f.get("script_name"),
                    "perche": "quota"
                    if "budget" in msg
                    else ("pericolo" if "pressione" in msg else msg),
                }
            )
    except Exception:  # noqa: BLE001
        pass
    interventi.sort(key=lambda x: x["quando"] or "", reverse=True)
    proposta_solo_pericolo = L(
        "Ferma uno step solo quando il Mac è in pericolo. Si cambia dalle regolazioni qui sopra.",
        "A step is stopped only when memory is at risk. Change this in the settings above.",
    )
    proposta_anche_tranquillo = L(
        "Adesso chiude uno step anche a Mac tranquillo, quando supera una volta e mezza il budget. Per fermarlo "
        "solo quando il Mac è in pericolo, si cambia dalle regolazioni qui sopra.",
        "A step is also stopped on an idle machine when it exceeds 1.5x the budget. "
        "Switch to risk-only in the settings above.",
    )
    return {
        "pressione": pressione,
        "soglie": soglie,
        "budget": budget_job,
        "regole": regole,
        "numeri_letti": all(v is not None for v in n.values()) and bool(n),
        "interventi": interventi[:20],
        "per_quota": sum(1 for x in interventi if x["perche"] == "quota"),
        "per_pericolo": sum(1 for x in interventi if x["perche"] == "pericolo"),
        "proposta": proposta_solo_pericolo
        if scelta["solo_pericolo"]
        else proposta_anche_tranquillo,
        "deciso": bool(scelta["solo_pericolo"]),
    }




_AUTOMATISMI: Coppie = {
    "com.sbk.daily-briefing": (
        "Il briefing su Slack dal lunedì al venerdì alle 8.",
        "The Slack briefing Mon-Fri at 8.",
    ),
    "com.sbk.brief": (
        "Il brief di prima.",
        "The earlier brief.",
    ),


    "com.sbk.backup": (
        "Fa le copie di sicurezza del dato, cifrate, e dopo ogni giro ne riapre una parte per vedere "
        "che si leggono.",
        "Makes the encrypted backup copies of the data, and after each round reopens part of them to check they can be read.",
    ),
    "com.sbk.score-snapshot": (
        "Fotografa di notte i voti delle relazioni, per la rilettura.",
        "It snapshots the relationship scores at night, for the re-read.",
    ),
    "com.sbk.promemoria": (
        "Portava le attività nei Promemoria di Apple, per vederle dal telefono.",
        "It brought the tasks into Apple Reminders, to see them from the phone.",
    ),




    "com.sbk.full-run-di-notte": (
        "Ogni notte, nelle due ore dall'ora scelta nelle soglie del Full run, prova ogni mezz'ora a far partire un Full "
        "run da solo, se il Mac è acceso, in corrente e fermo e non gira già niente. Si accende e si spegne solo "
        "dall'interruttore Full run di notte nelle soglie del Full run. Com'è andata lo dice la riga Stanotte "
        "nell'Overview.",
        "Every night, within two hours of the time chosen in the Full run settings, it tries every half hour to start a "
        "Full run on its own, if the Mac is on, plugged in and idle and nothing else is running. It is switched on and "
        "off only from the Night full run switch in the Full run settings. The Last night line in the Overview says "
        "how it went.",
    ),
}
AUTOMATISMI = scegli(_AUTOMATISMI)
#: the job that watches a mailbox for the reply to a tracked thread (tools/email/em-followup-watch.py)
AUTOMATISMI.setdefault("com.sbk.followup-watch", "Watches a mailbox for a reply to a tracked thread.")


AUTOMATISMI.update(
    _tabella_propria(dati_propri.carica("sb_app", "AUTOMATISMI", {}, facoltativa=True))
)




_FAMIGLIE_NOSTRE = (
    "com.sbk.",
    *(
        str(p)
        for p in (dati_propri.carica("sb_app", "FAMIGLIE", [], facoltativa=True) or [])
        if isinstance(p, str) and p
    ),
)


def automatismi_senza_descrizione(cartella: Path | None = None) -> list[str]:
    ""




    if not cartella and os.environ.get("SBK_LAUNCH_AGENTS"):
        cartella = Path(os.environ["SBK_LAUNCH_AGENTS"])
    cartella = cartella or Path.home() / "Library" / "LaunchAgents"
    nomi = set()
    try:
        for f in cartella.glob("*.plist*"):
            nome = f.name.split(".plist")[0]
            if nome.startswith(_FAMIGLIE_NOSTRE):
                nomi.add(nome)
    except OSError:
        return []
    return sorted(n for n in nomi if n not in AUTOMATISMI)


_GIORNI_COPPIE: Coppie = {

    "valore": tuple(
        zip(
            sb_forma.calendario("it")["giorni"][-1:] + sb_forma.calendario("it")["giorni"][:-1],
            sb_forma.calendario("en")["giorni"][-1:] + sb_forma.calendario("en")["giorni"][:-1],
        )
    )
}
_GIORNI = scegli(_GIORNI_COPPIE)["valore"]


def _quando_parte(plist: dict) -> str:
    ""
    if plist.get("KeepAlive"):
        return L("sempre acceso", "always on")
    if iv := plist.get("StartInterval"):
        return (
            L(f"ogni {iv // 60} minuti", f"every {iv // 60} minutes")
            if iv >= 60
            else L(f"ogni {iv} secondi", f"every {iv} seconds")
        )
    cal = plist.get("StartCalendarInterval")
    if cal:
        voci = cal if isinstance(cal, list) else [cal]
        ore = sorted({f"{v.get('Hour', 0):02d}:{v.get('Minute', 0):02d}" for v in voci})
        giorni = sorted({v["Weekday"] for v in voci if "Weekday" in v})
        if "Month" in voci[0] or "Day" in voci[0]:
            return L(
                f"il {voci[0].get('Day', 1)}/{voci[0].get('Month', 1)} alle {ore[0]}",
                f"on {voci[0].get('Day', 1)}/{voci[0].get('Month', 1)} at {ore[0]}",
            )
        if giorni == [1, 2, 3, 4, 5]:
            return L(f"dal lunedì al venerdì alle {', '.join(ore)}", f"Mon-Fri at {', '.join(ore)}")
        if giorni:
            return L(
                f"{', '.join(_GIORNI[g % 7] for g in giorni)} alle {', '.join(ore)}",
                f"{', '.join(_GIORNI[g % 7] for g in giorni)} at {', '.join(ore)}",
            )
        return L(f"ogni giorno alle {', '.join(ore)}", f"every day at {', '.join(ore)}")
    if plist.get("RunAtLoad"):
        return L("all'accensione", "at startup")
    return ""


def _parola_registro(riga: dict | None) -> str | None:
    ""
    if riga is None:
        return None
    if (riga.get("why") or "").startswith("not wired up yet") and riga.get("outcome") != "failed":
        return L("non dice come finisce", "doesn't say how it ends")
    esito, ultimo = riga.get("outcome"), riga.get("last_run")
    if esito == "failed":
        causa = _causa_lavoro(riga.get("detail") or "")
        return L(
            f"l'ultimo giro non è riuscito {quando(ultimo)}",
            f"the last run failed {quando(ultimo)}",
        ) + (f", {causa}" if causa else "")
    if _non_partito(riga):
        return (
            L(
                f"l'ultimo giro è {quando(ultimo)}, poi non è più partito",
                f"the last run was {quando(ultimo)}, then it stopped starting",
            )
            if ultimo
            else L("non è mai partito", "it never started")
        )
    if esito in _RIUSCITI and ultimo:
        return L(f"l'ultimo giro è andato {quando(ultimo)}", f"the last run went {quando(ultimo)}")
    return None


def automatismi(righe: list[dict] | None = None) -> list[dict]:
    ""



    import plistlib

    per_chiave = {r.get("key"): r for r in righe or []}

    vivi: dict[str, tuple[str, str]] = {}


    muto = bool(os.environ.get("SB_LAUNCHCTL_MUTO"))
    try:
        if muto:
            raise OSError
        r = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=10)
        for riga in r.stdout.splitlines()[1:]:
            parti = riga.split("\t")
            if len(parti) == 3:
                vivi[parti[2]] = (parti[0], parti[1])
    except (OSError, subprocess.SubprocessError):
        pass
    out = []
    cartella = Path.home() / "Library" / "LaunchAgents"


    if os.environ.get("SBK_LAUNCH_AGENTS"):
        cartella = Path(os.environ["SBK_LAUNCH_AGENTS"])
    _jb_status()
    import jb_model

    for f in sorted(cartella.glob("*.plist*")):



        nome, stato = jb_model.stato_dal_nome(f.name)
        if not nome or not nome.startswith(_FAMIGLIE_NOSTRE):
            continue
        spento_il = None
        if stato in ("off", "done"):
            dal_nome = jb_model.data_dal_nome(f.name)
            try:
                spento_il = (
                    dal_nome.replace("-", "")
                    if dal_nome
                    else datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y%m%d")
                )
            except OSError:
                spento_il = None
        try:
            pl = plistlib.loads(f.read_bytes())
        except Exception:  # noqa: BLE001
            pl = {}
        pid, rc = vivi.get(nome, ("", ""))
        out.append(
            {
                "nome": nome,

                "cosa": AUTOMATISMI.get(nome, "").replace(
                    "{ora_blog}", str(IMP.leggi().get("blog", {}).get("ora_riepilogo", ""))
                ),
                "quando": _quando_parte(pl),
                "caricato": nome in vivi,
                "gira_adesso": pid not in ("", "-"),
                "ultimo_esito": int(rc) if rc.lstrip("-").isdigit() else None,
                "registro": _parola_registro(per_chiave.get(nome)),
                "spento_il": spento_il,
            }
        )

    return sorted(out, key=lambda a: (not a["caricato"], a["nome"]))


def cmd_strumenti() -> dict:
    ""

    cache, prima = _carica_cache()
    registro = _righe_registro(cache)
    _salva_cache(cache, prima)
    return {
        "ok": True,
        "contratto": CONTRATTO,
        "guardiano": guardiano(),
        "automatismi": automatismi(registro),
        "permessi": permessi(),
        "regole_mac": regole_mac(),
    }








PERMESSI_TOOL = TOOLS / "infrastructure" / "sb-permessi.py"
PERMESSI_OGNI_SEC = 600

PERMESSI_VECCHIA_SEC = 7 * 24 * 3600



NOMI_APP_PERMESSI = (P.APP_IT["sigla"], "SecondBrain")


def _ora_misura(quando: str | None) -> float:
    ""
    try:
        return datetime.fromisoformat(quando or "").timestamp()
    except ValueError:
        return 0.0


def _permessi_modulo():
    spec = importlib.util.spec_from_file_location("sb_permessi_tool", PERMESSI_TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def permessi() -> dict:
    ""

    try:
        mod = _permessi_modulo()
    except Exception as e:  # noqa: BLE001
        return {
            "misure": [],
            "mancano": 0,
            "errore": L(
                f"Lo strumento dei permessi non si legge ({type(e).__name__}).",
                f"The permissions tool can't be read ({type(e).__name__}).",
            ),
        }
    try:
        _p, nome, _x = mod.responsabile()
        fatto = Path(mod.CARTELLA) / f"{mod._chiave_file(nome)}.json"



        if nome in NOMI_APP_PERMESSI and (
            not fatto.exists() or time.time() - fatto.stat().st_mtime > PERMESSI_OGNI_SEC
        ):
            mod.scrivi(mod.misura())
    except Exception:  # noqa: BLE001
        pass
    misure = []



    app_di_owner = set(
        getattr(
            mod,
            "APP_DI_OWNER",
            (
                *NOMI_APP_PERMESSI,
            ),
        )
    )
    for m in mod.leggi():
        if (m.get("responsabile") or "") not in app_di_owner:
            continue
        try:
            quando = datetime.fromisoformat(m.get("quando") or "")
            eta = time.time() - quando.timestamp()
        except ValueError:
            eta = None
        if eta is not None and eta > PERMESSI_VECCHIA_SEC:
            continue
        man = mod.mancano(m)
        misure.append(
            {
                "responsabile": m.get("responsabile") or "?",
                "quando": m.get("quando"),
                "vecchia": eta is None,
                "mancano": len(man),
                "gruppi": [
                    {
                        "id": g.get("id") or "",
                        "titolo": g.get("titolo") or "",
                        "voci": [
                            {
                                "id": v.get("id") or "",
                                "nome": v.get("nome") or "",
                                "stato": v.get("stato") or "",
                                "serve": v.get("serve") or "",
                                "scelta": bool(v.get("scelta")),
                            }
                            for v in g.get("voci") or []
                        ],
                    }
                    for g in m.get("gruppi") or []
                ],
            }
        )


    di_ora = [x["quando"] or "" for x in misure if x["responsabile"] == NOMI_APP_PERMESSI[0]]
    if di_ora:
        misure = [
            x
            for x in misure
            if not (
                x["responsabile"] in NOMI_APP_PERMESSI[1:]
                and _ora_misura(x["quando"]) <= max(_ora_misura(q) for q in di_ora)
            )
        ]

    ordine = {
        **dict.fromkeys(NOMI_APP_PERMESSI, 1),
    }
    misure.sort(key=lambda x: (ordine.get(x["responsabile"], 2), x["responsabile"]))
    return {"misure": misure, "mancano": sum(x["mancano"] for x in misure if not x["vecchia"])}








REGOLE_MAC_DIR = Path(DATA_ROOT) / "system" / "regole-mac"

if os.environ.get("SB_REGOLE_MAC_DIR"):
    REGOLE_MAC_DIR = Path(os.environ["SB_REGOLE_MAC_DIR"])


def _giorno_en(q: datetime, ora: bool = False) -> str:
    ""


    mesi = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    giorno = f"{mesi[q.month - 1]} {q.day}"
    return f"{giorno} at {q:%H:%M}" if ora else giorno


def _con_perche_en(frase: str, voce: dict) -> str:
    ""


    perche = str(voce.get("perche_en") or "").strip()
    return f"{frase} {perche[:1].upper()}{perche[1:]}." if perche else frase



REGOLE_MAC_VECCHIA_SEC = 3600

REGOLE_MAC_GIORNI = 7


def _regole_mac_vuote(errore: str) -> dict:
    return {
        "scritto": None,
        "vecchia": True,
        "regole": [],
        "da_guardare": 0,
        "riparate": [],
        "errore": errore,
    }


def _riparate_di_recente(adesso: float) -> list[str]:
    ""
    righe: list[str] = []


    viste: set[str] = set()
    try:
        testo = (REGOLE_MAC_DIR / "registro.jsonl").read_text(encoding="utf-8")
    except OSError:
        return righe
    for riga in reversed(testo.splitlines()):
        try:
            r = json.loads(riga)
            if not isinstance(r, dict):
                continue
            quando = datetime.fromisoformat(r.get("ora") or "").timestamp()
        except (ValueError, TypeError):
            continue
        if adesso - quando > REGOLE_MAC_GIORNI * 86400:
            break
        cartella = str(r.get("cartella") or "")
        if not cartella or cartella in viste:
            continue
        viste.add(cartella)
        cosa = r.get("cosa")
        if cosa not in (
            "tolta da Spotlight",
            "sto per togliere",
            "rimessa fuori dalla ricerca",
            "sto per rimettere fuori dalla ricerca",
            "uscita dall'elenco col Mac acceso",
        ):
            continue
        giorno = datetime.fromtimestamp(quando).strftime("%d/%m %H:%M")
        giorno_en = _giorno_en(datetime.fromisoformat(r.get("ora")), ora=True)
        voce = Path(str(r.get("per") or "")).name
        corta = cartella.replace(str(Path.home()), "~")
        if cosa == "rimessa fuori dalla ricerca":

            righe.append(
                L(
                    f"{giorno}, rimessa fuori dalla ricerca {corta}, era sparita dall'elenco.",
                    f"{giorno_en}, {corta} taken out of search again after it dropped off the list.",
                )
            )
        elif cosa == "uscita dall'elenco col Mac acceso":
            righe.append(
                L(
                    f"{giorno}, {corta} è uscita dall'elenco senza un riavvio, l'ha tolta qualcuno. La regola la lascia così.",
                    f"{giorno_en}, {corta} left the list without a restart, so someone removed it. The rule leaves it as is.",
                )
            )
        elif cosa == "sto per rimettere fuori dalla ricerca":
            righe.append(
                L(
                    f"{giorno}, il giro si è fermato mentre rimetteva fuori dalla ricerca {corta}, va controllato.",
                    f"{giorno_en}, the check stopped while taking {corta} out of search again. It needs a look.",
                )
            )
        elif cosa == "tolta da Spotlight":
            righe.append(
                L(
                    f"{giorno}, tolta dalla ricerca {corta}, portava «{voce}».",
                    f"{giorno_en}, removed {corta} from search, the folder that held “{voce}”.",
                )
            )
        else:
            righe.append(
                L(
                    f"{giorno}, il giro si è fermato mentre toglieva dalla ricerca {corta}: va controllato.",
                    f"{giorno_en}, the check stopped while removing {corta} from search. It needs a look.",
                )
            )
    return righe


def _spiegazione_regola_mac(esito: str, chiave: str = "") -> str:
    ""

    if esito == "a posto":
        return L("A posto.", "Fine.")
    if esito == "riparata" and chiave == "memoria-fseventsd":

        return P.AVVISI["fseventsd_spiegazione_riparata"]
    if esito == "riparata":
        return L(
            "Riparata da sola: quello che si vedeva sta uscendo dalla ricerca.",
            "Fixed on its own. What showed up is being removed from search.",
        )
    return L(
        "Da guardare: la regola non può ripararla da sola.",
        "Needs a look. The rule can't fix this on its own.",
    )


def regole_mac() -> dict:
    ""
    try:
        s = json.loads((REGOLE_MAC_DIR / "stato.json").read_text(encoding="utf-8"))
        if not isinstance(s, dict):
            raise ValueError("not an object")
    except FileNotFoundError:
        return _regole_mac_vuote(
            L(
                "Le regole del Mac non hanno ancora fatto un giro.",
                "The Mac rules have not run yet.",
            )
        )
    except Exception as e:  # noqa: BLE001
        return _regole_mac_vuote(
            L(
                f"Lo stato delle regole del Mac non si legge ({type(e).__name__}).",
                f"The Mac rules status can't be read ({type(e).__name__}).",
            )
        )
    adesso = time.time()
    try:
        eta = adesso - datetime.fromisoformat(s.get("scritto") or "").timestamp()
    except (ValueError, TypeError):
        eta = None

    def corto(percorso: str) -> str:
        return (percorso or "").replace(str(Path.home()), "~")

    regole = []
    for r in s.get("regole") or []:
        if not isinstance(r, dict):
            continue
        try:
            righe = _righe_regola_mac(r, corto)
        except Exception:  # noqa: BLE001

            righe = [
                L("Lo stato di questa regola non si legge.", "This rule's status can't be read.")
            ]
        regole.append(
            {
                "chiave": str(r.get("chiave") or ""),
                "nome": str(r.get("nome") or ""),
                "perche": str(r.get("perche") or ""),
                "esito": str(r.get("esito") or ""),
                "righe": righe,

                "nome_en": str(r["nome_en"]) if r.get("nome_en") else None,
                "perche_en": str(r["perche_en"]) if r.get("perche_en") else None,

                "spiegazione": _spiegazione_regola_mac(
                    str(r.get("esito") or ""), str(r.get("chiave") or "")
                ),
            }
        )
    try:
        da_guardare = int(s.get("da_guardare") or 0)
    except (TypeError, ValueError):
        da_guardare = sum(1 for g in regole if g["esito"] == "da guardare")
    return {
        "scritto": s.get("scritto") if isinstance(s.get("scritto"), str) else None,
        "vecchia": eta is None or eta > REGOLE_MAC_VECCHIA_SEC,
        "regole": regole,
        "da_guardare": da_guardare,
        "riparate": _riparate_di_recente(adesso),
        "errore": None,
    }


def _righe_regola_mac(r: dict, corto) -> list[str]:
    ""
    righe: list[str] = []
    if r.get("in_uscita"):
        n = len(r["in_uscita"])
        righe.append(
            L(
                f"{n} voci stanno uscendo dalla vista delle app, la ricerca sta svuotando il suo indice.",
                f"{n} items are on their way out of the app list while search clears its index.",
            )
        )
    if r.get("rimandate"):

        n = len(r["rimandate"])
        righe.append(
            L(
                f"{n} voci si tolgono dalla vista al prossimo giro, questo era già lungo.",
                f"{n} items will leave the app list at the next check, because this one already ran long.",
            )
        )
    for x in r.get("restano") or []:


        chi = (
            corto(x.get("voce") or "")
            if r.get("chiave") == "finte-app"
            else Path(x.get("voce") or "").name
        )
        righe.append(
            L(
                f"Resta «{chi}», {x.get('perche') or ''}.",
                _con_perche_en(f"“{chi}” is still in the app list.", x),
            )
        )
    if r.get("chiave") == "finte-app":

        n = len(r.get("tolte_dal_registro") or [])
        if n:
            righe.append(
                L(
                    f"{n} file col divieto tolti dalle app.",
                    f"{n} crossed-out files removed from the app list.",
                )
            )
        if r.get("pannello_riacceso"):
            righe.append(
                L(
                    "Il pannello di ricerca di macOS li teneva in memoria, è stato chiuso e macOS l'ha riaperto da solo.",
                    "The macOS search panel was keeping them in memory, so it was closed, and macOS reopened it on its own.",
                )
            )
    for d in r.get("doppie") or []:

        copie = [corto(c) for c in d.get("copie") or []]
        righe.append(
            L(
                f"Stessa app due volte, {' e '.join(copie)}. Quale tenere lo decidi tu.",
                f"The same app is here twice, {' and '.join(copie)}. Which one to keep is up to you.",
            )
        )
    el = r.get("elenco") if isinstance(r.get("elenco"), dict) else {}

    for c in el.get("rimesse") or []:
        righe.append(
            L(
                f"{corto(c)} era sparita dall'elenco delle cartelle che la ricerca non guarda, rimessa da sola.",
                f"{corto(c)} had dropped off the list of folders search skips and was put back on its own.",
            )
        )
    for c in el.get("da_rimettere") or []:
        righe.append(
            L(
                f"{corto(c)} manca nell'elenco delle cartelle che la ricerca non guarda, il prossimo giro la rimette.",
                f"{corto(c)} is missing from the list of folders search skips, and the next check will put it back.",
            )
        )
    for x in el.get("non_rimesse") or []:
        righe.append(
            L(
                f"{corto(x.get('cartella') or '')} manca nell'elenco delle cartelle che la ricerca non guarda e non si è "
                "riusciti a rimetterla.",
                f"{corto(x.get('cartella') or '')} is missing from the list of folders search skips and couldn't be put "
                "back.",
            )
        )
    for x in r.get("non_partono") or []:
        righe.append(
            L(
                f"«{Path(x.get('voce') or '').stem}» non parte, {x.get('perche') or ''}.",
                _con_perche_en(f"“{Path(x.get('voce') or '').stem}” doesn't open.", x),
            )
        )
    for x in r.get("aiutanti") or []:

        righe.append(
            L(
                f"«{Path(x.get('voce') or '').stem}» si vede fra le app ma è un aiutante che lavora in sottofondo, con un "
                "clic non si apre niente ed è normale.",
                f"“{Path(x.get('voce') or '').stem}” shows up among your apps, but it's a helper that runs in the "
                "background. Clicking it opens nothing, and that's normal.",
            )
        )
    t = r.get("tabella_piena")
    if isinstance(t, dict) and not isinstance(r.get("pesante"), dict):

        try:
            q = datetime.fromisoformat(str(t.get("dal")))
            quando_it = f" on {q.strftime('%d/%m')} at {q.strftime('%H:%M')}"
            quando_en = f" on {_giorno_en(q, ora=True)}"
        except ValueError:
            quando_it = quando_en = ""


        att = r.get("gravita") == "attenzione"
        righe.append(
            L(
                ("Non ferma la pipeline né i lavori. " if att else "")
                + f"fseventsd ha riempito la sua tabella{quando_it}, e da qui può gonfiarsi senza "
                "fermarsi. Conviene riaccenderlo adesso che costa poco, riavviando il Mac oppure senza riavviare con "
                "«sudo killall fseventsd» nel Terminale e la tua password. macOS lo riaccende da solo.",
                ("It doesn't stop the pipeline or any job. " if att else "")
                + f"fseventsd has filled its table{quando_en}, and from here it can swell without "
                "stopping. It's worth restarting it now, while it's cheap. Restart the Mac, or run “sudo killall "
                "fseventsd” in Terminal with your password, which needs no restart. macOS starts it again on its own.",
            )
        )
    if r.get("chiave") == "chrome-bolla-permessi":
        righe += _righe_chrome_bolla(r)
    if r.get("chiave") == "memoria-processi":
        righe += _righe_memoria_processi(r)
    if r.get("chiave") == "avvio-dopo-riavvio":
        righe += _righe_avvio_dopo_riavvio(r)
    if r.get("chiave") in _RIGHE_REGOLE_NUOVE:
        righe += _RIGHE_REGOLE_NUOVE[r["chiave"]](r)
    p = r.get("pesante")
    if isinstance(p, dict):


        def gb(x, sep: str) -> str:
            n = round(float(x), 1)
            s = f"{n:.0f}" if n >= 10 else f"{n:.1f}"
            return s[:-2] if s.endswith(".0") else s.replace(".", sep)

        quanto_it = f"{gb(p.get('gb'), ',')} GB of memory"
        quanto_en = f"{gb(p.get('gb'), '.')} GB of memory"
        c = p.get("compressi_gb")
        if c is not None and float(c) >= 0.05:
            quanto_it += f", {gb(c, ',')} compressi"
            quanto_en += f", {gb(c, '.')} compressed"
        try:
            dal = datetime.fromisoformat(str(p.get("dal"))).strftime("%d/%m")
            dal_en = _giorno_en(datetime.fromisoformat(str(p.get("dal"))))
        except ValueError:
            dal = dal_en = None
        if r.get("gravita") == "attenzione":


            righe.append(
                L(
                    f"Adesso tiene {quanto_it}{f', ed è acceso dal {dal}' if dal else ''}. Non ferma la pipeline né i "
                    "lavori, il gesto per liberarlo serve solo se sale ancora.",
                    f"Right now it holds {quanto_en}{f', running since {dal_en}' if dal_en else ''}. It doesn't stop the "
                    "pipeline or any job, and freeing it is only needed if it keeps growing.",
                )
            )
        else:
            righe.append(
                L(
                    f"Adesso tiene {quanto_it}{f', ed è acceso dal {dal}' if dal else ''}. Si libera riavviando il Mac, "
                    "oppure senza riavviare con «sudo killall fseventsd» nel Terminale e la tua password. macOS lo "
                    "riaccende da solo.",
                    f"Right now it holds {quanto_en}{f', running since {dal_en}' if dal_en else ''}. Restarting the Mac frees "
                    "it, or, without restarting, run “sudo killall fseventsd” in Terminal with your password. macOS starts it "
                    "again on its own.",
                )
            )
    if r.get("chiave") == "memoria-fseventsd":


        u = r.get("ultimo_riavvio")
        try:
            eta = time.time() - datetime.fromisoformat(str(u.get("ora"))).timestamp()
            if eta <= REGOLE_MAC_GIORNI * 86400 and u.get("esito") in (
                "riparata",
                "non riparata",
                "fallito",
            ):
                righe.append(P.fseventsd_riga_riavvio(u))
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        if (
            r.get("permesso_mancante")
            and r.get("riavvio_gb") is not None
            and hasattr(P, "fseventsd_comando_permesso")
        ):
            righe.append(
                P.AVVISI["fseventsd_permesso_riga"].format(
                    soglia=f"{float(r['riavvio_gb']):g}", comando=P.fseventsd_comando_permesso()
                )
            )
    if r.get("non_misurata"):


        try:
            q = (
                datetime.fromisoformat(str(r.get("misurata_il")))
                if r.get("misura_di_prima")
                else None
            )
        except ValueError:
            q = None
        righe.append(
            L(
                f"In questo giro non si è riusciti a misurarlo, il peso è quello del {q.strftime('%d/%m')} alle "
                f"{q.strftime('%H:%M')}. Il prossimo giro riprova da solo.",
                f"This check couldn't measure it, so the size is from {_giorno_en(q, ora=True)}. The next one will "
                "try again on its own.",
            )
            if q
            else L(
                "In questo giro non si è riusciti a misurarlo, il prossimo riprova da solo.",
                "This check couldn't measure it. The next one will try again on its own.",
            )
        )
    if r.get("esito") == "da guardare" and r.get("dal"):

        try:
            q = datetime.fromisoformat(str(r["dal"]))
            almeno = bool(r.get("dal_almeno"))

            righe.append(
                L(
                    f"Da guardare {'almeno ' if almeno else ''}dal {q.strftime('%d/%m')} alle {q.strftime('%H:%M')}.",
                    f"Needs a look since {'at least ' if almeno else ''}{_giorno_en(q, ora=True)}.",
                )
            )
        except ValueError:
            pass
    return righe


def _avviso_perso(r: dict) -> list[str]:
    if r.get("avviso_perso"):
        return [L("L'avviso non è arrivato sullo schermo.", "The alert never showed up on screen.")]
    return []


def _righe_aggiornamento_macos(r: dict) -> list[str]:
    ""

    pronti = [x for x in r.get("pronti") or [] if isinstance(x, dict) and x.get("nome")]
    if r.get("esito") != "da guardare" or not pronti:
        return []
    nome = str(pronti[-1]["nome"])
    return [
        L(
            f"{nome} è pronto e l'installazione automatica degli aggiornamenti di macOS è accesa, quindi macOS può "
            "riavviare il Mac da solo per installarlo. La scelta sta in System Settings › General › Software Update › "
            "Automatic Updates.",
            f"{nome} is ready and automatic installation of macOS updates is on, so macOS can restart the Mac on its "
            "own to install it. The choice is in System Settings › General › Software Update › Automatic Updates.",
        )
    ] + _avviso_perso(r)




_NOMI_PORTE_EN = {
    "tailscaled": "remote access to the Mac (Tailscale)",
    "Una sessione di Claude Code": "a Claude Code session",
    "una sessione di Claude Code": "a Claude Code session",
}


def _maiuscola(testo: str) -> str:
    return testo[:1].upper() + testo[1:]


def _righe_porte_aperte(r: dict) -> list[str]:
    ""



    per_nome: dict = {}
    for x in r.get("aperte") or []:
        if isinstance(x, dict) and x.get("nome"):
            per_nome.setdefault(
                (str(x["nome"]), str(x.get("programma") or ""), str(x.get("nome_en") or "")), []
            ).append(x.get("porta"))
    righe = []
    for (nome, programma, nome_en), porte in per_nome.items():
        nome_en = _maiuscola(
            nome_en or _NOMI_PORTE_EN.get(programma) or _NOMI_PORTE_EN.get(nome) or nome
        )
        nome = _maiuscola(nome)
        try:
            porte = [str(p) for p in sorted(set(int(p) for p in porte))]
        except (TypeError, ValueError):
            porte = [str(p) for p in porte]
        if len(porte) == 1:
            it = f"{nome} has port {porte[0]} reachable from the whole network the Mac is on."
            en = f"{nome_en} has port {porte[0]} reachable from the whole network the Mac is on."
        else:
            elenco_it = ", ".join(porte[:-1]) + " e " + porte[-1]
            elenco_en = ", ".join(porte[:-1]) + " and " + porte[-1]
            it = f"{nome} has ports {elenco_it} reachable from the whole network the Mac is on."
            en = f"{nome_en} has ports {elenco_en} reachable from the whole network the Mac is on."
        righe.append(L(it, en))
    if righe:
        righe.append(
            L(
                "Chiuderle o lasciarle aperte si decide nel programma che le ha aperte.",
                "You can close them or leave them open from the app that opened them.",
            )
        )
    return righe + _avviso_perso(r)


def _righe_chiusi_da_macos(r: dict) -> list[str]:
    ""

    righe = []
    for c in r.get("chiusure") or []:
        try:
            q = datetime.fromisoformat(str((c or {}).get("ora")))
        except ValueError:
            continue
        righe.append(
            L(
                f"Il {q.strftime('%d/%m')} alle {q.strftime('%H:%M')} macOS ha chiuso dei programmi per fare spazio in "
                "memoria.",
                f"On {_giorno_en(q, ora=True)} macOS closed some apps to free up memory.",
            )
        )
    return righe + _avviso_perso(r)





_RIGHE_REGOLE_NUOVE = {
    "aggiornamento-macos": _righe_aggiornamento_macos,
    "porte-aperte": _righe_porte_aperte,
    "chiusi-da-macos": _righe_chiusi_da_macos,
}


def _righe_memoria_processi(r: dict) -> list[str]:
    ""


    righe = []

    def gb(x, sep: str) -> str:
        try:
            n = float(x)
        except (TypeError, ValueError):
            return "?"
        s = f"{n:.0f}" if n >= 10 else f"{n:.1f}"
        return s.replace(".", sep)

    for x in r.get("pesanti") or []:
        if not isinstance(x, dict) or not x.get("testo"):
            continue
        try:
            q = float(x.get("quota"))

            quota = "more than all" if q >= 1 else f"{q:.0%}"
        except (TypeError, ValueError):
            quota = "?"
        nome = x.get("nome")
        tipo = x.get("tipo")
        if tipo == "app":
            chi_en = x.get("app") or "An app"
        elif tipo == "sessione-intera":
            chi_en = f"The {x.get('comandi')} open commands of one Claude session"
        elif tipo == "sessione":
            chi_en = (
                f"The job “{nome}” of a Claude session" if nome else "A job of a Claude session"
            )
        else:
            chi_en = f"The program “{nome}”" if nome else "A program that started on its own"
        verbo = "hold" if tipo == "sessione-intera" else "holds"
        righe.append(
            L(
                str(x["testo"]),
                f"{chi_en} {verbo} {gb(x.get('gb'), '.')} GB, {quota} of the Mac's RAM. Nothing is closed "
                "automatically.",
            )
        )
        if x.get("avviso_non_partito"):
            righe.append(
                L(
                    "L'avviso per questo lavoro non è arrivato sullo schermo.",
                    "The alert for this job never showed up on screen.",
                )
            )
    f = r.get("salita_forte")
    if isinstance(f, dict) and f.get("testo"):
        righe.append(
            L(
                str(f["testo"]),
                "The Mac's memory is rising fast and no single job takes a quarter of the RAM. Nothing is closed "
                "automatically.",
            )
        )
    return righe


def _righe_avvio_dopo_riavvio(r: dict) -> list[str]:
    ""


    if r.get("stato") != "fermato":
        return []


    try:
        q = datetime.fromisoformat(str(r.get("avvio_ora")))
        quando_it = f" on {q.strftime('%d/%m')}, at the {q.strftime('%H:%M')} login,"
        quando_en = f" on {_giorno_en(q)}, at the {q.strftime('%H:%M')} login,"
    except ValueError:
        quando_it = quando_en = ""
    righe = [
        L(
            f"Dopo il riavvio{quando_it} il lavoro che riapre app e sessioni si è fermato prima di finire.",
            f"After the restart{quando_en} the job that reopens apps and sessions stopped before the end.",
        )
    ]


    vecchio = r.get("visti_alla_prima") is True
    if vecchio:

        righe.append(
            L(
                "È successo prima che ci fosse questa regola, per questo nessun avviso. Il prossimo riavvio lo rifà da "
                "capo.",
                "It happened before this rule existed, so there was no alert. The next restart runs it again from the "
                "start.",
            )
        )
        return righe
    tutte = False
    try:
        vive, tot = int(r.get("vive")), int(r.get("in_fotografia"))
        tutte = vive >= tot

        if vive == 1:
            it = f"Right now 1 session of {tot} from before the restart is running."
        else:
            it = f"Right now {vive} sessions of {tot} from before the restart are running."
        if tot == 1:
            en = "Right now the one session from before the restart " + (
                "is running." if vive == 1 else "is not running."
            )
        else:
            en = f"Right now {vive} of the {tot} sessions from before the restart " + (
                "is running." if vive == 1 else "are running."
            )
        righe.append(L(it, en))
    except (TypeError, ValueError):
        pass
    if tutte:

        righe.append(
            L(
                "Il messaggio alle sessioni che lavoravano e i collegamenti del Remote Control possono essere rimasti "
                "indietro. Per rifarli chiedi a una sessione di rilanciare l'avvio dopo il riavvio.",
                "The message to the sessions that were working and the Remote Control links may have been left "
                "behind. To redo them, ask a session to run the startup after the restart again.",
            )
        )
    else:
        righe.append(
            L(
                "Per riprendere quello che manca chiedi a una sessione di rilanciare l'avvio dopo il riavvio.",
                "To pick up what's missing, ask a session to run the startup after the restart again.",
            )
        )
    if r.get("avviso_perso"):
        righe.append(
            L(
                "L'avviso non è arrivato sullo schermo.",
                "The alert never showed up on screen.",
            )
        )
    return righe


def _righe_chrome_bolla(r: dict) -> list[str]:
    ""


    versione = str(r.get("installata") or "").split(".")[0]
    if r.get("corretta"):
        return [
            L(
                f"Chrome {versione} ha la correzione di Google, la finestrella dei permessi non lo fa più chiudere.",
                f"Chrome {versione} has Google's fix, the permission popup no longer makes it quit.",
            )
        ]
    righe = []
    if r.get("da_riavviare"):
        righe.append(
            L(
                "La versione corretta di Chrome è già scaricata, ma Chrome gira ancora con quella di prima. Apri "
                "Chrome › About Google Chrome e premi Relaunch, le schede si riaprono da sole.",
                "The fixed version of Chrome is already downloaded, but Chrome is still running the previous one. "
                "Open Chrome › About Google Chrome and press Relaunch, your tabs reopen on their own.",
            )
        )
        if r.get("riavvio_perso"):

            righe.append(
                L(
                    "L'avviso che dice di riavviare Chrome non è arrivato sullo schermo.",
                    "The alert asking to relaunch Chrome did not reach the screen.",
                )
            )

    ci_sono = any(isinstance(c, dict) for c in r.get("cadute") or [])
    if ci_sono and (
        r.get("avviso_perso") or str(r.get("avviso") or "").startswith("non consegnato")
    ):
        righe.append(
            L(
                "L'avviso dell'ultima chiusura non è arrivato sullo schermo.",
                "The alert for the last time it quit did not reach the screen.",
            )
        )
    cadute = [c for c in r.get("cadute") or [] if isinstance(c, dict)]
    if not cadute:
        return righe
    try:
        q = datetime.fromisoformat(str(cadute[-1].get("ora")))
        quando_it = f", the last one on {q.strftime('%d/%m')} at {q.strftime('%H:%M')}"
        quando_en = f", the last one on {_giorno_en(q, ora=True)}"
    except ValueError:
        quando_it = quando_en = ""
    giorni = r.get("giorni") if isinstance(r.get("giorni"), int) else 7
    n = len(cadute)
    volte_it = "once" if n == 1 else f"{n} volte"
    volte_en = "once" if n == 1 else f"{n} times"

    if r.get("da_riavviare"):
        fine_it = fine_en = ""
    elif r.get("corretta_uscita"):
        fine_it = " Chrome 160 is out and fixes it, to get it open Chrome › About Google Chrome and press Relaunch."
        fine_en = " Chrome 160 is out and fixes it, to get it open Chrome › About Google Chrome and press Relaunch."
    else:
        fine_it = " Chrome 160 fixes it on its own."
        fine_en = " Chrome 160 fixes it on its own."


    return [
        L(
            f"Negli ultimi {giorni} giorni Chrome si è chiuso {volte_it} su una finestrella che chiedeva un "
            f"permesso{quando_it}. Se dopo Allow la finestrella ricompare, chiudila con la X o ricarica la pagina, "
            "senza premere Allow una seconda volta. Su Maps usa il pulsante tondo della posizione sulla mappa e non "
            "la riga Use precise location." + fine_it,
            f"In the last {giorni} days Chrome quit {volte_en} on a popup asking for a permission{quando_en}. If the "
            "popup comes back after Allow, close it with the X or reload the page, without pressing Allow a second "
            "time. On Maps use the round location button on the map and not the Use precise location row."
            + fine_en,
        ),
        *righe,
    ]























CERCA = ROOT / "tools" / "util" / "sb-cerca.py"
_RE_RISULTATO = re.compile(r"^(\d+)\. \[([^\]]+)\] (\S+) \(score: ([\d.]+)\)$")

_NOMI_FRAMMENTI_TESTO: Coppie = {
    "calendar": ("Calendario", "Calendar"),
    "voice_memos": ("Memo vocali", "Voice memos"),
    "brain": ("Cervello", "Brain"),
    "work_sessions": ("Sessioni di lavoro", "Work sessions"),
}
NOMI_FRAMMENTI = (
    ("email", "Email"),
    ("gmail", "Email"),
    ("slack", "Slack"),
    ("wa", "WhatsApp"),
    ("whatsapp", "WhatsApp"),
    ("plaud", "Plaud"),
    ("tactiq", "Tactiq"),
    ("attio", "Attio"),
    ("gdrive", "Google Drive"),
    ("calendar", scegli(_NOMI_FRAMMENTI_TESTO)["calendar"]),
    ("clickup", "ClickUp"),
    ("notion", "Notion"),
    ("linkedin", "LinkedIn"),
    ("voice", scegli(_NOMI_FRAMMENTI_TESTO)["voice_memos"]),
    ("kb", scegli(_NOMI_FRAMMENTI_TESTO)["brain"]),
    ("entity", scegli(_NOMI_FRAMMENTI_TESTO)["brain"]),
    ("chatgpt", "ChatGPT"),
    ("manus", "Manus"),
    ("docusign", "DocuSign"),
    ("personio", "Personio"),
    ("session", scegli(_NOMI_FRAMMENTI_TESTO)["work_sessions"]),
)


def _nome_frammento(tipo: str) -> str:
    return next((nome for pref, nome in NOMI_FRAMMENTI if tipo.startswith(pref)), tipo)


def leggi_risultati(testo: str) -> list[dict]:
    ""
    out: list[dict] = []
    for riga in testo.splitlines():
        if m := _RE_RISULTATO.match(riga.strip()):
            out.append(
                {
                    "fonte": m.group(2),
                    "nome_fonte": _nome_frammento(m.group(2)),
                    "data": m.group(3) if m.group(3) != "n/a" else "",
                    "punteggio": float(m.group(4)),
                    "contesto": "",
                    "testo": "",
                }
            )
        elif out and riga.startswith("   Context: "):
            out[-1]["contesto"] = riga.removeprefix("   Context: ").strip()
        elif out and riga.startswith("   ") and riga.strip():
            out[-1]["testo"] = (out[-1]["testo"] + " " + riga.strip()).strip()
    return out





MISURA_CERCA = SYSTEM / "cerca-memoria.json"

CERCA_PASSO_S = 0.5
CERCA_TETTO_S = 240


def _bisogno_cerca() -> float:
    ""

    from sbk_resources import total_ram_bytes

    try:
        picco = int(json.loads(MISURA_CERCA.read_text(encoding="utf-8")).get("picco_byte") or 0)
    except (OSError, ValueError, AttributeError, TypeError):
        picco = 0
    if picco <= 0:
        return 0.02
    return max(0.01, picco * 1.25 / total_ram_bytes())


def _scrivi_misura_cerca(picco: int, secondi: float) -> None:
    if picco <= 0:
        return
    try:
        MISURA_CERCA.parent.mkdir(parents=True, exist_ok=True)
        tmp = MISURA_CERCA.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"picco_byte": picco, "secondi": round(secondi, 1), "quando": _adesso()}),
            encoding="utf-8",
        )
        os.replace(tmp, MISURA_CERCA)
    except OSError:
        pass


def _posto_per_cercare():
    ""



    from sbk_resources import SEG_OK, Lease, pressure

    lz = Lease("app-cerca", need_frac=_bisogno_cerca(), klass="ricerca")
    try:
        if lz.acquire():
            return True, lz
    except OSError:
        pass
    try:
        return pressure().seg_ratio < SEG_OK, None
    except Exception:  # noqa: BLE001
        return False, None


def _gb(byte: int) -> str:
    return sb_forma.decimale(byte / 1024**3, cifre=1)


def cmd_cerca(
    domanda: str, fonte: str | None = None, dal: str | None = None, quanti: int = 12
) -> dict:
    domanda = domanda.strip()
    if not domanda or len(domanda) > 300:
        return {
            "ok": False,
            "errore": L(
                "Scrivi una domanda, al massimo qualche riga.",
                "Write a question, a few lines at most.",
            ),
        }
    from sbk_resources import SEG_YIELD, pressure, tree_footprint

    entra, lz = _posto_per_cercare()
    if not entra:
        try:
            picco = int(json.loads(MISURA_CERCA.read_text(encoding="utf-8")).get("picco_byte") or 0)
        except (OSError, ValueError, AttributeError, TypeError):
            picco = 0
        quanto = (
            L(f", che prende circa {_gb(picco)} GB", f", which takes about {_gb(picco)} GB")
            if picco > 0
            else ""
        )
        return {
            "ok": False,
            "errore": L(
                f"Il Mac adesso non ha memoria libera per la ricerca{quanto}. Riprova fra poco.",
                f"The Mac has no free memory for the search right now{quanto}. Try again shortly.",
            ),
        }
    cmd = [*PY, str(CERCA), domanda, "--grezzo", "--quanti", str(max(1, min(int(quanti), 30)))]
    if fonte:
        cmd += ["--fonte", fonte]
    if dal:
        cmd += ["--dal", dal]
    t0 = time.time()
    picco = 0
    fermata = None
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        while True:
            try:
                out, _ = proc.communicate(timeout=CERCA_PASSO_S)
                break
            except subprocess.TimeoutExpired:

                picco = max(picco, tree_footprint(proc.pid))
                try:
                    pieno = pressure().seg_ratio >= SEG_YIELD
                except Exception:  # noqa: BLE001
                    pieno = False
                if pieno:
                    fermata = "memoria"
                elif time.time() - t0 > CERCA_TETTO_S:
                    fermata = "tempo"
                else:
                    continue
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except (ProcessLookupError, PermissionError):
                    pass
                try:
                    proc.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.communicate()
                out = ""
                break
    finally:
        if lz is not None:
            lz.release()
    secondi = time.time() - t0
    _scrivi_misura_cerca(picco, secondi)
    if fermata == "memoria":
        return {
            "ok": False,
            "errore": L(
                "Ho fermato la ricerca perché il Mac stava finendo la memoria. Riprova con meno lavori aperti.",
                "I stopped the search because the Mac was running out of memory. Try again with fewer jobs open.",
            ),
        }
    if fermata == "tempo":
        return {
            "ok": False,
            "errore": L(
                "La ricerca ha superato quattro minuti.", "The search exceeded four minutes."
            ),
        }
    risultati = leggi_risultati(out or "")
    if proc.returncode != 0 and not risultati:
        return {
            "ok": False,
            "errore": L(
                "La ricerca non è riuscita. L'indice dei dati può essere in aggiornamento.",
                "The search failed. The data index may be updating.",
            ),
        }
    return {"ok": True, "risultati": risultati, "secondi": round(secondi)}





DA_VERIFICARE = DATA_ROOT / "enriched" / "merge-da-verificare.jsonl"
VERIFICHE = DATA_ROOT / "system" / "merge-verifiche.json"
_NOMI_FONTE_VERIFICA: Coppie = {
    "linkedin": "LinkedIn",
    "slack": "Slack",
    "whatsapp": "WhatsApp",
    "docusign": "DocuSign",
    "iphone": ("Rubrica del telefono", "Phone contacts"),
    "notion": "Notion",
    "chatgpt": "ChatGPT",
}
NOMI_FONTE_VERIFICA = scegli(_NOMI_FONTE_VERIFICA)


def _cifra(n: int) -> str:
    ""
    return sb_forma.numero(n)


def _intero(v) -> int:
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


def _peso_caso(c: dict) -> int:
    ""
    s = c.get("segnali") or {}
    return (
        _intero(s.get("messaggi")) + 10 * _intero(s.get("contratti")) + _intero(s.get("menzioni"))
    )


def _dettagli_caso(c: dict) -> str:
    ""
    s = c.get("segnali") or {}
    pezzi = []
    for chiave, parola in (
        ("messaggi", L("messaggi", "messages")),
        ("contratti", L("contratti", "contracts")),
        ("menzioni", L("menzioni", "mentions")),
    ):
        n = _intero(s.get(chiave))
        if n:
            pezzi.append(
                L(
                    f"{_cifra(n)} {parola if n != 1 else parola[:-1] + 'o'}",
                    f"{_cifra(n)} {parola if n != 1 else parola[:-1]}",
                )
            )
    for chiave in ("ruolo", "azienda", "telefono"):
        if str(s.get(chiave) or "").strip():
            pezzi.append(str(s[chiave]).strip())
    return " · ".join(pezzi)


def _risposte_verifiche() -> list[dict]:
    try:
        righe = json.loads(VERIFICHE.read_text(encoding="utf-8")).get("verifiche", [])
    except (OSError, ValueError, AttributeError):
        return []
    return [r for r in righe if isinstance(r, dict)] if isinstance(righe, list) else []


def _casi_da_verificare() -> tuple[list[dict], str | None]:
    ""
    try:
        righe = DA_VERIFICARE.read_text(encoding="utf-8").splitlines()
        quando_file = _iso(DA_VERIFICARE.stat().st_mtime)
    except OSError:
        return [], None
    risposte = {(r.get("fonte"), r.get("chiave")) for r in _risposte_verifiche()}
    casi = []
    for riga in righe:
        try:
            c = json.loads(riga)
        except ValueError:
            continue
        if not isinstance(c, dict) or (c.get("fonte"), c.get("chiave")) in risposte:
            continue
        casi.append(c)
    casi.sort(key=lambda c: (-_peso_caso(c), -float(c.get("punteggio") or 0)))
    return casi, quando_file


def riassunto_verifiche() -> dict | None:
    ""
    casi, quando_file = _casi_da_verificare()
    if quando_file is None:
        return None
    con_peso = sum(1 for c in casi if _peso_caso(c) > 0)
    if not casi:
        frase = L(
            "Nessun contatto da verificare. L'unione aggancia per nome solo quando è sicura.",
            "No contacts to verify. The merge links by name only when it's sure.",
        )
    else:
        frase = L(
            f"{_cifra(len(casi))} agganci per nome messi da parte dall'unione {quando(quando_file)}, "
            f"{_cifra(con_peso)} con messaggi, contratti o menzioni. Finché non rispondi non si applicano.",
            f"{_cifra(len(casi))} name links set aside by the merge {quando(quando_file)}, {_cifra(con_peso)} with messages, contracts or mentions. They don't apply until you respond.",
        )
    return {"totale": len(casi), "con_peso": con_peso, "quando": quando_file, "frase": frase}


def cmd_verifiche(quanti: int = 150) -> dict:
    ""
    casi, quando_file = _casi_da_verificare()
    if quando_file is None:
        return {
            "ok": True,
            "totale": 0,
            "con_peso": 0,
            "casi": [],
            "quando": None,
            "frase": L(
                "L'unione dei contatti non ha ancora scritto i casi da verificare. Arrivano col prossimo giro.",
                "The contacts merge hasn't written the cases to verify yet. They arrive with the next run.",
            ),
        }
    fuori = []
    for c in casi[:quanti]:
        fuori.append(
            {
                "id": f"{c.get('fonte')}|{c.get('chiave')}",
                "fonte": str(c.get("fonte") or ""),
                "nome_fonte": NOMI_FONTE_VERIFICA.get(c.get("fonte"), str(c.get("fonte") or "")),
                "chiave": str(c.get("chiave") or ""),
                "nome": str(c.get("nome") or ""),
                "candidati": [
                    {"email": str(x.get("email") or ""), "nome": str(x.get("nome") or "")}
                    for x in c.get("candidati") or []
                    if isinstance(x, dict)
                ],
                "altri_candidati": _intero(c.get("altri_candidati")),
                "motivo": str(c.get("motivo") or "")[:1].upper() + str(c.get("motivo") or "")[1:],
                "dettagli": _dettagli_caso(c),
                "peso": _peso_caso(c),
            }
        )
    return {
        "ok": True,
        "totale": len(casi),
        "con_peso": sum(1 for c in casi if _peso_caso(c) > 0),
        "casi": fuori,
        "quando": quando_file,
        "frase": None,
    }


def cmd_verifica(fonte: str, chiave: str, esito: str, emails: list[str]) -> dict:
    ""

    emails = [e.strip().lower() for e in emails if "@" in e]
    if (
        esito not in ("si", "no")
        or not fonte
        or not chiave
        or not emails
        or (esito == "si" and len(emails) != 1)
    ):
        return {"ok": False, "errore": L("Risposta non valida.", "Invalid response.")}
    righe = _risposte_verifiche()
    adesso = _iso(time.time())
    righe += [
        {"fonte": fonte, "chiave": chiave, "email": e, "esito": esito, "quando": adesso}
        for e in emails
    ]
    VERIFICHE.parent.mkdir(parents=True, exist_ok=True)
    tmp = VERIFICHE.with_name(VERIFICHE.name + ".tmp")
    tmp.write_text(
        json.dumps({"versione": 1, "verifiche": righe}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    tmp.replace(VERIFICHE)
    return {"ok": True, "risposte": len(righe)}


def cmd_verifica_annulla() -> dict:
    ""
    righe = _risposte_verifiche()
    if not righe:
        return {
            "ok": False,
            "errore": L("Non c'è una risposta da annullare.", "There is no response to undo."),
        }
    ultima = righe[-1]
    stessa = (ultima.get("fonte"), ultima.get("chiave"), ultima.get("quando"))
    while (
        righe
        and (righe[-1].get("fonte"), righe[-1].get("chiave"), righe[-1].get("quando")) == stessa
    ):
        righe.pop()
    tmp = VERIFICHE.with_name(VERIFICHE.name + ".tmp")
    tmp.write_text(
        json.dumps({"versione": 1, "verifiche": righe}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    tmp.replace(VERIFICHE)
    return {"ok": True, "risposte": len(righe)}
















def comando_lavori() -> dict:
    ""





    jobs_dir = ROOT / "tools" / "jobs"
    if str(jobs_dir) not in sys.path:
        sys.path.insert(0, str(jobs_dir))
    try:
        import jb_model

        if jb_model.STATUS.exists():

            stato = json.loads(jb_model.STATUS.read_text())
        else:
            import jb_status


            stato = jb_status.compute(rete=False)

    except Exception as e:  # noqa: BLE001
        return {"ok": False, "errore": f"lavori: {e}"}
    if isinstance(stato, dict) and stato.get("error"):

        return {"ok": False, "errore": stato["error"], **stato}
    return {"ok": True, **stato}


def comando_lavori_refresh() -> dict:
    ""






    jobs_dir = ROOT / "tools" / "jobs"
    if str(jobs_dir) not in sys.path:
        sys.path.insert(0, str(jobs_dir))
    casa = os.path.expanduser("~")




    tieni = (
        "SB_LINGUA",
        "SB_AVVISI_SECCO",
        "SB_LAVORI_SECCO",
        "SBK_JOBS_ROOT",
        "SBK_LAUNCH_AGENTS",


        "SB_LAUNCHCTL_MUTO",
    )
    pulito = {
        "HOME": casa,
        "USER": os.environ.get("USER", ""),
        "PATH": f"{casa}/.local/bin:/opt/homebrew/bin:/usr/bin:/bin",
        "LANG": "en_US.UTF-8",
        **{k: os.environ[k] for k in tieni if k in os.environ},
    }
    ambiente_prima = dict(os.environ)
    os.environ.clear()
    os.environ.update(pulito)
    try:
        import jb_catalog
        import jb_status

        if not jb_status.secco():
            jb_catalog.write()
        st = jb_status.quadro(max_eta_s=0, rete=True, github_max_eta_s=0)

    except Exception as e:  # noqa: BLE001
        return {"ok": False, "errore": f"lavori: {type(e).__name__}: {e}"[:300]}
    finally:
        os.environ.clear()
        os.environ.update(ambiente_prima)
    if isinstance(st, dict) and st.get("error"):
        return {"ok": False, "errore": st["error"], **st}
    if jb_status.secco():
        return {"ok": True, **st}
    return comando_lavori()


def comando_lavori_declare(chiave: str, campo: str, valore: str) -> dict:
    ""






    import unicodedata

    chiave = unicodedata.normalize("NFC", chiave).strip()
    campo = unicodedata.normalize("NFC", campo).strip()
    valore = unicodedata.normalize("NFC", valore).strip()
    if not chiave or not campo:
        return {
            "ok": False,
            "errore": L("Servono una chiave e un campo.", "A key and a field are required."),
        }
    jobs_dir = ROOT / "tools" / "jobs"
    if str(jobs_dir) not in sys.path:
        sys.path.insert(0, str(jobs_dir))
    try:
        import jb_model

        file = jb_model.OVERLAY
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "errore": f"lavori-declare: {e}"}
    tutto: dict = {}
    if file.exists():
        try:
            tutto = json.loads(file.read_text())
            if not isinstance(tutto, dict):
                tutto = {}
        except (OSError, ValueError):

            return {
                "ok": False,
                "errore": L(
                    "declared.json illeggibile, non ho salvato niente.",
                    "declared.json can't be read, nothing was saved.",
                ),
            }
    mio = dict(tutto.get(chiave) or {}) if isinstance(tutto.get(chiave), dict) else {}
    attuale = str(mio.get(campo, "")).strip()
    if attuale == valore:
        return {"ok": True, "invariato": True}
    if valore:
        mio[campo] = valore
    else:
        mio.pop(campo, None)
    if mio:
        tutto[chiave] = mio
    else:
        tutto.pop(chiave, None)
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        tmp = file.with_suffix(file.suffix + ".tmp")
        tmp.write_text(
            json.dumps(tutto, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )
        os.replace(tmp, file)
    except OSError as e:
        return {
            "ok": False,
            "errore": L(f"Non ho salvato declared.json: {e}", f"declared.json wasn't saved: {e}"),
        }
    return {"ok": True, "chiave": chiave, "campo": campo}


def main() -> int:


    ap = argparse.ArgumentParser(description="".join((__doc__ or "").splitlines()[:1]))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stato").add_argument("--fresco", action="store_true")

    sub.add_parser("eta")
    sub.add_parser("aggiorna")
    sub.add_parser("rollback").add_argument("versione")
    sub.add_parser("scarica-fonte").add_argument("fonte")
    sub.add_parser("trascrivi-memo")
    sub.add_parser("ferma-fonte").add_argument("run_id")
    la = sub.add_parser(
        "lancia",
        help=L(
            "lancia un run sotto il custode e lo scrive nel registro",
            "starts a run under the keeper and writes it in the register",
        ),
    )
    la.add_argument(
        "tipo",
        choices=(
            "run",
            "full",
            "full_completa",
            "l0",
            "modo",
            "stadio",
            "riprendi",
            "riparti_abbonamento",
        ),
        help=L(
            "run: il Full run (scarico, copia del cervello, rilettura --tutto coi modelli); "
            "full: lo stesso senza i modelli; full_completa: lo stesso con gli stadi coi modelli scelti (--spesa), "
            "e queste due sono le voci di prima, che restano per l'app installata; l0 [fonte]: solo lo scarico; "
            "modo <modo>: una rilettura di xs-pipeline-run.py; "
            "stadio <id>: uno stadio solo; riprendi <cartella>: un run fermato, dai passi che non aveva chiuso; "
            "riparti_abbonamento <cartella>: gli step coi modelli che in quel run aspettavano un abbonamento, "
            "senza scarico",
            "run: the Full run (download, brain copy, --tutto re-read with the models); "
            "full: the same without the models; full_completa: the same with the chosen model steps (--spesa), "
            "and these two are the older entries, kept for the installed app; l0 [source]: download only; "
            "modo <mode>: one xs-pipeline-run.py re-read; "
            "stadio <id>: a single step; riprendi <folder>: a stopped run, from the steps it had not closed; "
            "riparti_abbonamento <folder>: the model steps that in that run were waiting for a subscription, "
            "no download",
        ),
    )
    la.add_argument(
        "arg",
        nargs="?",
        default="",
        help=L(
            "la fonte, il modo, l'id dello stadio o la cartella, secondo il tipo",
            "the source, the mode, the step id or the folder, depending on the type",
        ),
    )


    la.add_argument("--consenti-spesa", action="store_true")
    la.add_argument("--spesa", default=None, help="chosen paid steps, ids separated by commas")

    sub.add_parser(
        "notte",
        help=L(
            "un passaggio del Full run di notte: se l'interruttore è acceso e le condizioni ci sono, lancia il run; "
            "con --stato il dato della riga Stanotte, senza lanciare",
            "one pass of the night Full run: if the switch is on and the conditions hold, it starts the run; with "
            "--stato the data of the Last night line, without starting anything",
        ),
    ).add_argument(
        "--stato",
        action="store_true",
        help=L(
            "solo il dato della riga Stanotte, senza lanciare e senza scrivere",
            "only the data of the Last night line, without starting or writing anything",
        ),
    )
    sub.add_parser("pausa").add_argument("run_id")
    sub.add_parser("continua").add_argument("run_id")
    fe = sub.add_parser("ferma")
    fe.add_argument("run_id")
    fe.add_argument("--forza", action="store_true")
    ru = sub.add_parser("run")
    ru.add_argument("run_id")
    pu = sub.add_parser("pulisci")
    pu.add_argument("run_id")
    lo = sub.add_parser("log")
    lo.add_argument("run_id")
    lo.add_argument("--righe", type=int, default=400)
    sub.add_parser("stima").add_argument("--ultima", action="store_true")

    sub.add_parser("abbonamenti")
    sub.add_parser("pulisci-lock")
    sub.add_parser("consenso-docusign")
    sub.add_parser("impostazioni")
    im = sub.add_parser("imposta")
    im.add_argument("sezione")
    im.add_argument("chiave")
    im.add_argument("valore")

    im.add_argument("--da", choices=IMP.DA_CHI, default="")
    sub.add_parser("drive")
    sub.add_parser("strumenti")

    sub.add_parser("stato-mac")

    pa = sub.add_parser("primo-avvio")
    pa.add_argument("gesto", choices=("stato", "a-secco", "salva"))
    pa.add_argument("--da", default="")
    pa.add_argument("--sostituisci", action="store_true")

    sub.add_parser("posta")
    ps = sub.add_parser("posta-sposta")
    ps.add_argument("casella")
    ps.add_argument("mittente")
    ps.add_argument("categoria")
    ps.add_argument("--perche", required=True)
    sub.add_parser("posta-applica")

    pc = sub.add_parser("posta-conto")
    pc.add_argument("--rileggi", action="store_true")
    pn = sub.add_parser("posta-nuovo")
    pn.add_argument("casella")
    pn.add_argument("mittente")
    pn.add_argument("categoria")
    pn.add_argument("--perche", required=True)

    fi = sub.add_parser("firme")
    fi.add_argument("--rileggi", action="store_true")
    fe = sub.add_parser("firme-escludi")
    fe.add_argument("busta")
    fe.add_argument("titolo")
    fe.add_argument("--perche", required=True)
    fr = sub.add_parser("firme-riammetti")
    fr.add_argument("busta")


    sub.add_parser("pagine").add_argument("--rileggi", action="store_true")

    sub.add_parser("inspiration")

    sub.add_parser(
        "avvisi",
        help=L(
            "il registro degli avvisi: senza gesto la vista; nascondi, mostra, notificato <id>; "
            "storia [--giorni N]; passati",
            "the alerts register: with no gesture, the view; nascondi, mostra, notificato <id>; "
            "storia [--giorni N]; passati",
        ),
    ).add_argument("gesto", nargs=argparse.REMAINDER)




    sub.add_parser(
        "stima-run",
        help=L(
            "rifà i conti a secco degli stadi coi modelli e la stima del run (ogni fase e il totale) e la salva",
            "redoes the dry counts of the model steps and the estimate of the run (each phase and the total) and saves it",
        ),
    )


    sub.add_parser(
        "consumo",
        help=L(
            "se qualcosa nella pipeline puo' pagare: le quattro prove (porta, catena, coda delle chiavi, crediti d'uso) "
            "e lo stato",
            "whether anything in the pipeline can pay: the four checks (gate, chain, key queue, usage credits) and the "
            "state",
        ),
    )


    sub.add_parser(
        "notifiche",
        help=L(
            "le notifiche dette negli ultimi 7 giorni; dette '<json>' le segna come dette",
            "the notifications told in the last 7 days; dette '<json>' marks them as told",
        ),
    ).add_argument("gesto", nargs=argparse.REMAINDER)
    sub.add_parser(
        "modifiche",
        help=L(
            "le novità dell'app scritte per chi la usa",
            "the app changes written for whoever uses it",
        ),
    )

    sub.add_parser(
        "controlli",
        help=L(
            "i controlli automatici delle fonti: stato (senza gesto), giro [fonte] solo se accesi, accendi, spegni. "
            "Nascono spenti",
            "the automatic source checks: stato (with no gesture), giro [source] only when on, accendi, "
            "spegni. They start off",
        ),
    ).add_argument("gesto", nargs="*")


    sub.add_parser(
        "coda-passi",
        help=L(
            "la coda della riga di ogni passo di un run, anche finito o partito da un terminale",
            "the tail of each step line of a run, also finished or started from a terminal",
        ),
    ).add_argument(
        "run_id", help=L("l'id del run, come lo dà lo stato", "the run id, as the state gives it")
    )

    re_ = sub.add_parser("regole")
    re_.add_argument(
        "--controlla",
        action="store_true",
        help=L(
            "guardia del pre-commit, esce 1 se manca qualcosa",
            "pre-commit guard, exits 1 if something is missing",
        ),
    )
    re_.add_argument(
        "--sabota",
        action="store_true",
        help=L(
            "con --controlla, prova che i guasti piantati si vedono",
            "with --controlla, proves the planted faults are seen",
        ),
    )

    re_.add_argument(
        "--avvisi",
        action="store_true",
        help=L(
            "solo gli avvisi sulle fonti delle regole nuove, esce sempre 0",
            "only the warnings on the sources of new rules, always exits 0",
        ),
    )
    sub.add_parser("verifiche").add_argument("--quanti", type=int, default=150)
    ve = sub.add_parser("verifica")
    ve.add_argument("fonte")
    ve.add_argument("chiave")
    ve.add_argument("esito", choices=("si", "no"))
    ve.add_argument("emails", nargs="+")
    sub.add_parser("verifica-annulla")
    ce = sub.add_parser("cerca")
    ce.add_argument("domanda")
    ce.add_argument("--fonte", default=None)
    ce.add_argument("--dal", default=None)
    ce.add_argument("--quanti", type=int, default=12)



    _estensioni().scrivi_in(sub)

    for voce in sub._choices_actions:
        sub.choices[voce.dest].description = sub.choices[voce.dest].description or voce.help



    errore_di_argparse = ap.error

    def _errore(messaggio: str):
        primo = sys.argv[1] if len(sys.argv) > 1 else ""
        if primo and not primo.startswith("-") and primo not in sub.choices:
            raise SystemExit(_comando_che_manca(primo))
        errore_di_argparse(messaggio)

    ap.error = _errore
    args = ap.parse_args()

    esteso = _estensioni().comandi.get(args.cmd)
    if esteso is not None:
        out = esteso[1](args, sys.modules[__name__])
        if isinstance(out, tuple):
            out, codice = out
            print(json.dumps(out, ensure_ascii=False, default=str))
            return codice
    elif args.cmd == "stato":
        out = cmd_stato(args.fresco)
    elif args.cmd == "eta":
        out = cmd_eta()
    elif args.cmd == "aggiorna":
        out = cmd_aggiorna()
    elif args.cmd == "rollback":
        out = cmd_rollback(args.versione)
    elif args.cmd == "scarica-fonte":
        out = cmd_scarica_fonte(args.fonte)
    elif args.cmd == "trascrivi-memo":
        out = cmd_trascrivi_memo()
    elif args.cmd == "ferma-fonte":
        out = cmd_ferma_fonte(args.run_id)
    elif args.cmd == "lancia":
        spesa = [s for s in args.spesa.split(",") if s] if args.spesa is not None else None
        if args.tipo == "riparti_abbonamento":
            out = cmd_riparti_a_mano(args.arg)
        else:
            out = cmd_lancia(args.tipo, args.arg, spesa, args.consenti_spesa)
    elif args.cmd == "notte":
        out = {"ok": True, "stanotte": stanotte()} if args.stato else cmd_notte()
    elif args.cmd == "pausa":
        out = cmd_pausa(args.run_id)
    elif args.cmd == "continua":
        out = cmd_continua(args.run_id)
    elif args.cmd == "ferma":
        out = cmd_ferma(args.run_id, args.forza)
    elif args.cmd == "run":
        out = cmd_run(args.run_id)
    elif args.cmd == "pulisci":
        out = cmd_pulisci(args.run_id)
    elif args.cmd == "log":
        out = cmd_log(args.run_id, args.righe)
    elif args.cmd == "pulisci-lock":
        out = cmd_pulisci_lock()
    elif args.cmd == "consenso-docusign":
        out = cmd_consenso_docusign()
    elif args.cmd == "impostazioni":
        out = cmd_impostazioni()
    elif args.cmd == "imposta":
        out = cmd_imposta(args.sezione, args.chiave, args.valore, da=args.da)
    elif args.cmd == "drive":
        out = cmd_drive()
    elif args.cmd == "strumenti":
        out = cmd_strumenti()
    elif args.cmd == "stato-mac":

        import sb_stato_mac

        return sb_stato_mac.rispondi()
    elif args.cmd == "primo-avvio":
        import sb_primo_avvio

        out = sb_primo_avvio.esegui(args.gesto, args.da or None, args.sostituisci)
    elif args.cmd.startswith("posta"):
        import sb_posta

        if args.cmd == "posta":
            out = sb_posta.stato()
        elif args.cmd == "posta-sposta":
            out = sb_posta.sposta(args.casella, args.mittente, args.categoria, args.perche)
        elif args.cmd == "posta-conto":
            out = sb_posta.conto(rileggi=args.rileggi)
        elif args.cmd == "posta-nuovo":
            out = sb_posta.conferma_nuovo(args.casella, args.mittente, args.categoria, args.perche)
        else:
            out = sb_posta.applica()
    elif args.cmd.startswith("firme"):
        import sb_firme

        if args.cmd == "firme":
            out = sb_firme.stato(rileggi=args.rileggi)
        elif args.cmd == "firme-escludi":
            out = sb_firme.escludi(args.busta, args.titolo, args.perche)
        else:
            out = sb_firme.riammetti(args.busta)
    elif args.cmd == "pagine":
        import sb_pagine



        out = sb_pagine.per_app(args.rileggi)
    elif args.cmd == "inspiration":
        import sb_inspiration

        out = sb_inspiration.per_app()
    elif args.cmd == "avvisi":
        import sb_avvisi_fonti

        out = sb_avvisi_fonti.esegui(args.gesto)
    elif args.cmd == "stima-run":
        out = cmd_stima_run()

    elif args.cmd == "consumo":
        out = {"ok": True, **niente_paga()}



    elif args.cmd == "notifiche":
        out = comando_notifiche(args.gesto)
    elif args.cmd == "modifiche":
        import sb_notifiche

        out = sb_notifiche.modifiche_per_owner()

    elif args.cmd == "controlli":
        out = cmd_controlli(args.gesto)

    elif args.cmd == "coda-passi":
        out = cmd_coda_passi(args.run_id)

    elif args.cmd == "regole" and args.avvisi:
        return cmd_avvisi_regole()
    elif args.cmd == "regole" and args.controlla:
        return cmd_controlla_regole(args.sabota)
    elif args.cmd == "regole":
        out = cmd_regole()
    elif args.cmd == "cerca":
        out = cmd_cerca(args.domanda, args.fonte, args.dal, args.quanti)
    elif args.cmd == "verifiche":
        out = cmd_verifiche(args.quanti)
    elif args.cmd == "verifica":
        out = cmd_verifica(args.fonte, args.chiave, args.esito, args.emails)
    elif args.cmd == "verifica-annulla":
        out = cmd_verifica_annulla()
    elif args.cmd == "abbonamenti":
        out = cmd_abbonamenti()
    else:
        out = cmd_stima(args.ultima)
    print(json.dumps(out, ensure_ascii=False, default=str))
    return 0 if out.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())

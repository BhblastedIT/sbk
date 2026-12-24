#!/usr/bin/env python3
""


















































































































from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import fcntl
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
import pkgutil
import re
import resource
import sqlite3
import sys
import time
from collections import OrderedDict
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType
from typing import Any

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


_MOTORE = str(TOOLS / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)

from audio import au_cerca as C  # noqa: E402
from audio import au_legami as G  # noqa: E402
from audio import au_parlato as P  # noqa: E402
from audio import au_scheda as S  # noqa: E402
from sb_lingua import F  # noqa: E402











VERSIONE_SCHEMA = 4


SCHEMI_LEGGIBILI = (3, 4)
EXIT_BUSY = 75


RIMANDATO = F("rimandato al giro dopo:", "postponed to the next run:")



ORA_DEBOLE = ("attio",)


MARGINE_DEBOLE_S = 2700


COPIA_MIN_CARATTERI = 200


LETTORI_COPIE = ("gemini", "memo")



SOVRAPPOSIZIONE_MIN_S = 60








PICCO_GIRO = 2.5 * 1024**3

VICINE_S = 300

TITOLO_SIMILE = 0.6

DURATA_IGNOTA_S = 1800



VERSIONE_CHAT_MEET = 1


ORDINE_CANALI_CHAT = ("registrazione_meet", "trascrizione_meet", "appunti_gemini")

_RX_PAROLA_DI_MEET = re.compile(
    r"\s*[–_-]\s*(Transcript chat|Chat|Recording|Registrazione|Grabación|Transcript|Trascrizione|Transcripción|"
    r"Transcription|Notes by Gemini|Appunti di Gemini|Notas de Gemini|Notas do Gemini|Notizen von Gemini|"
    r"Notes de Gemini)\s*$",
    re.I,
)
_RX_ESTENSIONE = re.compile(r"\.[A-Za-z0-9]{2,4}\s*$")


def nome_di_riunione(nome: str) -> str:
    ""



    MT = _modulo_opzionale("lettori.meet")
    n = _RX_ESTENSIONE.sub("", (nome or "").strip())
    n = _RX_PAROLA_DI_MEET.sub("", n)
    if MT is None or not (
        MT.RX_DATA.search(n) or MT.RX_DATA_VECCHIA.search(n) or MT.RX_DATA_TRATTINI.search(n)
    ):
        return ""
    return re.sub(r"\s+", " ", n.replace("–", "-")).strip().lower()


def _cartella_di_riunione(cartella: str) -> bool:
    ""

    MT = _modulo_opzionale("lettori.meet")
    if MT is None or not cartella:
        return False
    pezzi = [x.strip() for x in re.split(r"[/\\]", cartella) if x.strip()]
    return bool(pezzi) and pezzi[-1] not in MT.CARTELLE_MEET and MT.in_cartella_meet(cartella)


_SCHEMA = """
CREATE TABLE catture (
    id TEXT PRIMARY KEY, fonte TEXT, canale TEXT, record_kb TEXT, chiave_gemelli TEXT, come_registrata TEXT, tipo TEXT,
    tipo_grado TEXT, inizio TEXT, inizio_da TEXT, durata_s REAL, titolo TEXT, titolo_da_owner INTEGER, lingua TEXT,
    audio TEXT, audio_in TEXT, testo_in TEXT, tempi TEXT, voci_separate INTEGER, n_voci INTEGER, presenti TEXT,
    riassunto_in TEXT, tema TEXT, link_fuori TEXT, episodio_kb TEXT, episodio_esiste INTEGER, plaud TEXT,
    domande_a_vista INTEGER, stato_nomi TEXT, stato_fonte TEXT, stato TEXT, impronta TEXT, visto_il TEXT,
    conversazione TEXT, lettore TEXT, inizio_ts REAL, passi TEXT
);
CREATE TABLE voci (
    cattura_id TEXT, voce TEXT, minuti REAL, nome TEXT, persona_id TEXT, grado TEXT, grado_da TEXT, segni TEXT,
    domanda TEXT, domanda_a_vista INTEGER, nomi_righe TEXT, PRIMARY KEY (cattura_id, voce)
);
CREATE TABLE conversazioni (
    id TEXT PRIMARY KEY, principale TEXT, catture TEXT, legame TEXT, titolo TEXT, titolo_da TEXT, inizio TEXT,
    inizio_da TEXT, durata_s REAL, tipo TEXT, tipo_grado TEXT, lingua TEXT, fonti TEXT, persone TEXT, audio TEXT,
    stato_nomi TEXT, da_vedere TEXT, candidati TEXT, anche_in TEXT, episodi_kb TEXT,
    inizio_ts REAL, n_catture INTEGER, n_voci INTEGER
);
CREATE TABLE membri (conversazione TEXT, cattura TEXT PRIMARY KEY, ruolo TEXT, motivo TEXT, legame_id TEXT);
CREATE TABLE candidati (a TEXT, b TEXT, conversazione_a TEXT, conversazione_b TEXT, punteggio REAL, motivo TEXT,
    PRIMARY KEY (a, b));
CREATE TABLE anche_in (cattura TEXT, conversazione TEXT, motivo TEXT, in_comune_s REAL, legame_id TEXT,
    parola TEXT, parola_s REAL, PRIMARY KEY (cattura, conversazione));
CREATE TABLE persone (chiave TEXT, persona_id TEXT, nome TEXT, conversazione TEXT, grado TEXT, da TEXT, inizio_ts REAL,
    PRIMARY KEY (chiave, conversazione));
CREATE TABLE prove (a TEXT, b TEXT, impronta_a TEXT, impronta_b TEXT, parole_rare INTEGER, scarto_s REAL,
    passa INTEGER, versione INTEGER, quando TEXT, terne INTEGER, metodo TEXT, scarto_terne REAL, PRIMARY KEY (a, b));
CREATE TABLE allineamenti (conversazione TEXT, cattura TEXT, verso TEXT, scarto_s REAL, come TEXT, terne INTEGER,
    PRIMARY KEY (conversazione, cattura));
CREATE TABLE pezzi (conversazione TEXT, ordine INTEGER, cattura TEXT, da_s REAL, a_s REAL, motivo TEXT,
    segnato INTEGER, PRIMARY KEY (conversazione, ordine));
CREATE TABLE righe_tempo (conversazione TEXT, cattura TEXT, chiave TEXT, secondi REAL,
    PRIMARY KEY (conversazione, cattura, chiave));
CREATE TABLE libreria (parte TEXT, ordine INTEGER, dati TEXT);
CREATE TABLE drive (parte TEXT, chiave TEXT, dati TEXT);
CREATE TABLE fuori (chiave TEXT PRIMARY KEY, dati TEXT);
CREATE TABLE esiti (lettore TEXT, fonte TEXT, ok INTEGER, records INTEGER, degraded INTEGER, errors TEXT, detail TEXT,
    nuove INTEGER, cambiate INTEGER, uguali INTEGER, sparite INTEGER, doppioni INTEGER, saltate TEXT, secondi REAL);
CREATE TABLE giro (inizio TEXT, fine TEXT, secondi REAL, versione_schema INTEGER, versione_parlato INTEGER,
    legami_fino_a INTEGER, gemelli INTEGER, trovati_nuovi INTEGER, prove_fatte INTEGER, catture INTEGER,
    conversazioni INTEGER, errori TEXT, picco_rss INTEGER, smentiti_nuovi INTEGER, porta_fino_a INTEGER,
    versione_ruoli INTEGER, versione_segni INTEGER, scelte INTEGER, unite_turni INTEGER,
    testi_senza_parlato INTEGER);
CREATE TABLE meta (chiave TEXT PRIMARY KEY, valore TEXT);
CREATE INDEX pezzi_conv ON pezzi(conversazione);
CREATE INDEX righe_tempo_conv ON righe_tempo(conversazione);
CREATE INDEX catture_inizio ON catture(inizio_ts);
CREATE INDEX catture_fonte ON catture(fonte);
CREATE INDEX catture_conv ON catture(conversazione);
CREATE INDEX conv_inizio ON conversazioni(inizio_ts);
CREATE INDEX membri_conv ON membri(conversazione);
CREATE INDEX persone_pid ON persone(persona_id);
CREATE INDEX persone_conv ON persone(conversazione);
CREATE INDEX voci_cattura ON voci(cattura_id);
"""

_CAMPI_CATTURA = [f.name for f in dataclasses.fields(S.Cattura)]
_CAMPI_VOCE = [f.name for f in dataclasses.fields(S.Voce)]
_CAMPI_CONV = [f.name for f in dataclasses.fields(S.Conversazione)]
_ESITO = [f.name for f in dataclasses.fields(S.Esito)]


_TABELLE_SCHEDA = (("catture", S.Cattura), ("voci", S.Voce), ("conversazioni", S.Conversazione))


def _tipo_sql(tipo: Any) -> str:
    ""
    t = str(tipo)
    if t.startswith(("list", "dict")) or "list[" in t or "dict[" in t:
        return "TEXT"
    if t.startswith(("bool", "int")):
        return "INTEGER"
    if t.startswith("float"):
        return "REAL"
    return "TEXT"


def _colonne_dalla_scheda(con: sqlite3.Connection) -> None:
    ""

    for tabella, classe in _TABELLE_SCHEDA:
        ci_sono = {r[1] for r in con.execute(f"PRAGMA table_info({tabella})")}
        for f in dataclasses.fields(classe):
            if f.name not in ci_sono:
                con.execute(f'ALTER TABLE {tabella} ADD COLUMN "{f.name}" {_tipo_sql(f.type)}')


def _campi_json(classe: type) -> set[str]:
    return {f.name for f in dataclasses.fields(classe) if _tipo_sql(f.type) == "TEXT" and (
        str(f.type).startswith(("list", "dict")) or "list[" in str(f.type) or "dict[" in str(f.type))}


def _campi_bool(classe: type) -> set[str]:
    return {f.name for f in dataclasses.fields(classe) if str(f.type).startswith("bool")}


def _da_riga(classe: type, d: dict[str, Any]) -> Any:
    ""
    fuori = dict(d)
    for k in _campi_json(classe):
        v = fuori.get(k)
        if isinstance(v, str):
            try:
                fuori[k] = json.loads(v) if v else None
            except ValueError:
                fuori[k] = None
            if fuori[k] is None:
                fuori.pop(k)
    for k in _campi_bool(classe):
        if fuori.get(k) is not None:
            fuori[k] = bool(fuori[k])
    return S.da_dict(classe, fuori)


def _nomi_righe_della(v: dict) -> list:
    ""
    x = v.get("nomi_righe")
    if isinstance(x, str):
        try:
            x = json.loads(x) if x else []
        except ValueError:
            return []
    return x if isinstance(x, list) else []



FONTE_GEMELLO = {"Tactiq": "tactiq", "Attio": "attio", "Google Meet": "gdrive", "Gemini": "gdrive"}


def _adesso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _ts(iso: str) -> float | None:
    if not iso:
        return None
    try:
        d = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    if d.tzinfo is None:
        d = d.astimezone()
    return d.timestamp()


def _j(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def _valore(v: Any) -> Any:
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, list | dict):
        return _j(v)
    return v





def scopri_lettori() -> tuple[list[ModuleType], list[str]]:
    ""

    errori: list[str] = []
    try:
        pacchetto = importlib.import_module("audio.lettori")
    except ImportError as e:
        return [], [f"readers not importable: {e!r}"[:300]]
    fuori = []
    for info in sorted(pkgutil.iter_modules(pacchetto.__path__), key=lambda i: i.name):
        if info.name.startswith("_"):
            continue
        try:
            m = importlib.import_module(f"audio.lettori.{info.name}")

        except Exception as e:  # noqa: BLE001
            errori.append(f"reader {info.name} not importable: {e!r}"[:300])
            continue
        if hasattr(m, "DICHIARA") and hasattr(m, "elenca"):
            fuori.append(m)
    return fuori, errori


def _nome(m: ModuleType) -> str:
    return m.__name__.rsplit(".", 1)[-1]


def _modulo_opzionale(nome: str) -> ModuleType | None:
    try:
        return importlib.import_module(f"audio.{nome}")

    except Exception:  # noqa: BLE001
        return None


def _meeting_graph() -> ModuleType | None:
    ""
    nome = "au_meeting_graph"
    if nome in sys.modules:
        return sys.modules[nome]
    p = TOOLS / "cross-source" / "meeting_graph.py"
    try:
        spec = importlib.util.spec_from_file_location(nome, p)
        m = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        sys.modules[nome] = m
        spec.loader.exec_module(m)  # type: ignore[union-attr]
        return m
    except Exception:  # noqa: BLE001
        sys.modules.pop(nome, None)
        return None





def _lucchetto(radice: Path) -> int | None:
    ""
    p = S.percorso("indice_lucchetto", radice)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    os.ftruncate(fd, 0)
    os.write(fd, f"{os.getpid()} {_adesso()}\n".encode())
    return fd


def giro_in_corso(radice: Path | None = None) -> bool:
    ""
    p = S.percorso("indice_lucchetto", radice)
    if not p.exists():
        return False
    fd = os.open(p, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False





def _prima(radice: Path) -> dict[str, Any]:
    ""
    p = S.percorso("indice", radice)
    vuoto: dict[str, Any] = {"impronte": {}, "visto": {}, "righe": {}, "prove": {}}
    if not p.exists():
        return vuoto
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        for r in con.execute("SELECT * FROM catture"):
            d = dict(r)
            vuoto["impronte"][d["id"]] = d.get("impronta") or ""
            vuoto["visto"][d["id"]] = d.get("visto_il") or ""
            vuoto["righe"][d["id"]] = d
        for r in con.execute("SELECT * FROM prove"):
            d = dict(r)
            vuoto["prove"][(d["a"], d["b"])] = d
        con.close()
    except sqlite3.Error:
        return {"impronte": {}, "visto": {}, "righe": {}, "prove": {}}
    return vuoto


def _chiuse(radice: Path) -> set[str]:
    ""

    try:
        d = json.loads(S.percorso("plaud_lavoro", radice).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {str(x) for x in (d.get("chiuse_ids") or [])} if isinstance(d, dict) else set()


def _nome_file(cid: str) -> str:
    ""

    nome = cid.split(":", 1)[-1].rsplit("/", 1)[-1]
    return re.sub(r"__[A-Za-z0-9_-]{6,}(?=\.\w+$)", "", nome).lower()



_CAMPI_SEGNI = (
    "lingua_letta",
    "segno_testo",
    "segni_testo",
    "versione_segni",
    "minuti_parlati",
    "parlato_da_s",
    "parlato_a_s",
)


def _segni_di(SG: ModuleType, fonte: str, battute: list[S.Battuta]) -> dict[str, Any]:
    ""


    try:
        r = SG.giudica(fonte, battute).a_scheda()
    except Exception:  # noqa: BLE001
        return {}
    return {k: (_j(v) if isinstance(v, dict | list) else v) for k, v in r.items()}


def _tratti_segnati(segni_testo: Any, base: float) -> list[tuple[float, float]]:
    ""

    d = segni_testo if isinstance(segni_testo, dict) else {}
    fuori = []
    for x in d.get("finestre_segnate") or d.get("finestre") or []:
        try:
            a, b = float(x[0]), float(x[1])
        except (TypeError, ValueError, IndexError):
            continue
        fuori.append((base + a, base + b))
    return fuori






_TRADUCI_RIGHE = {
    "prima": "anche_prima",
    "dopo": "anche_dopo",
    "comincia_dopo": "cominciato_dopo",
    "si_ferma_prima": "fermato_prima",
}
_TRADUCI_DA_CONFERMARE = {"unite_per_turni": "unite_turni"}


_SOLO_SUE = S.FONTI_SOLO_TUE


def _come_dict(x: Any) -> dict[str, Any]:
    ""
    if dataclasses.is_dataclass(x):
        return S.a_dict(x)
    return dict(x) if isinstance(x, dict) else {}


def _allineamenti_di(ru: Any) -> dict[str, tuple[float | None, str]]:
    ""


    al = getattr(ru, "allineamenti", None) or {}
    fuori: dict[str, tuple[float | None, str]] = {}
    if isinstance(al, dict):
        for cid, (sc, come) in al.items():
            fuori[cid] = (sc, come)
    else:
        for a in al:
            d = _come_dict(a)
            sc = d.get("scarto_s")
            fuori[d.get("cattura", "")] = (
                (-float(sc) if sc is not None else None),
                d.get("come") or "",
            )
    if getattr(ru, "testo_da", ""):
        fuori[ru.testo_da] = (0.0, "partenza")
    return fuori


def _con_te(catture: list[S.Cattura], nomi_voci: Iterable[str] = (), owner: str = "") -> str:
    ""


    valori = [getattr(c, "con_te", "") or "" for c in catture]
    owner = (owner or "").strip().lower()
    if (
        "si" in valori
        or any(
            c.fonte in _SOLO_SUE and not getattr(c, "di_altri", False) and c.stato != "sparita"
            for c in catture
        )
        or (owner and any((n or "").strip().lower() == owner for n in nomi_voci))
    ):
        return "si"
    if valori and all(v == "no" for v in valori):
        return "no"
    return ""


def _nome_proprietario() -> str:
    ""

    try:
        import dati_propri

        return (dati_propri.carica("sb_plaud", "OWNER", "") or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def _fuso_del_titolare() -> str:
    ""
    import titolare

    return titolare.fuso() or "UTC"


def _giorno(ts: float | None) -> str:
    ""

    if ts is None:
        return ""
    try:
        from zoneinfo import ZoneInfo

        return dt.datetime.fromtimestamp(ts, ZoneInfo(_fuso_del_titolare())).date().isoformat()
    except Exception:  # noqa: BLE001
        return dt.datetime.fromtimestamp(ts).date().isoformat()


def _chiave_documento(v: dict[str, Any]) -> str:
    ""


    doc = v.get("id_documento") or ""
    if not doc and v.get("fonte") == "tactiq":
        doc = v.get("chiave_gemelli") or ""
    return doc


def _metodi_senza_parole() -> tuple[str, ...]:
    ""


    t = getattr(G, "METODI_SENZA_PAROLE", None)
    if t:
        return tuple(t)
    nuovi = (
        getattr(G, "METODO_TURNI", "turni"),
        getattr(G, "METODO_STESSO_DOCUMENTO", "stesso_documento"),
        getattr(G, "METODO_TITOLO_E_GIORNO", "titolo_e_giorno"),
    )
    return (*G.METODI_COPIA, *nuovi)


def _prova_completa(vecchia: dict | None) -> bool:
    ""

    if vecchia is None or vecchia.get("terne") is None:
        return False
    t = int(vecchia["terne"])
    return t < P.SOGLIA_TERNE or vecchia.get("scarto_terne") is not None


def _prende_testo_in(m: ModuleType) -> bool:
    ""
    try:
        return "testo_in" in inspect.signature(m.testo).parameters
    except (TypeError, ValueError, AttributeError):
        return False





class _Giro:
    ""

    def __init__(self, radice: Path, con: sqlite3.Connection, prima: dict[str, Any]) -> None:
        self.radice = radice
        self.con = con
        self.prima = prima
        self.oggi = dt.date.today().isoformat()
        self.breve: dict[
            str, dict[str, Any]
        ] = {}
        self.lettore_di: dict[str, ModuleType] = {}
        self.errori: list[str] = []
        self.identita = None

        self.chiuse: set[str] = _chiuse(radice)

        self._battute: OrderedDict[str, list[tuple[float, str, str]]] = OrderedDict()
        self.smentiti_nuovi = 0
        self.terne_fatte = 0

        self.non_valide: set[tuple[str, str]] = set()

        self.gemelli_forse: set[tuple[str, str]] = set()

        self.provate_ora: set[tuple[str, str]] = set()

        self._terne_viste: dict[tuple[str, str], int] = {}


        self.scarti: dict[tuple[str, str], tuple[float, int]] = {}
        self._grafo: dict[str, list[tuple[str, float]]] | None = None

        self.turni_scarti: dict[tuple[str, str], float] = {}
        self.metodo_di: dict[str, str] = {}
        self.parole_anche: dict[tuple[str, str], str] = {}

        self.forse_extra: list[tuple[str, str, str, int]] = []

        self._sicure: dict[str, set[str]] | None = None
        self._per_ora: list[tuple[float, str]] | None = None

        self.scelte: list[dict[str, Any]] = []

        self.ruolo_testo: dict[str, str] = {}

        self.owner = _nome_proprietario()

        self.unite_turni = 0
        self.testi_senza_parlato = 0


    def leggi_lettore(self, m: ModuleType) -> None:
        nome = _nome(m)
        t0 = time.monotonic()
        mie: list[str] = []
        esito = S.Esito(fonte=str(getattr(m, "DICHIARA", {}).get("fonte", nome)))
        voci: list[tuple] = []
        try:
            for x in m.elenca(dict(self.prima["impronte"]), radice=self.radice):
                if isinstance(x, S.Cattura):
                    self._cattura(x, m)
                    mie.append(x.id)
                elif isinstance(x, S.Voce):
                    voci.append(self._voce(x))
                elif isinstance(x, S.Esito):
                    esito = x
                if len(voci) >= 500:
                    self._scrivi_voci(voci)

        except Exception as e:  # noqa: BLE001
            esito.ok = False
            esito.errors.append(f"the reader {nome} stopped: {e!r}"[:300])
            self.errori.append(f"{nome}: {e!r}"[:300])
        self._scrivi_voci(voci)
        if not esito.ok or esito.degraded:

            for cid in mie:
                self.con.execute(
                    "UPDATE catture SET impronta = ? WHERE id = ?",
                    (self.prima["impronte"].get(cid, ""), cid),
                )
                self.breve[cid]["impronta"] = self.prima["impronte"].get(cid, "")
        d = S.a_dict(esito)
        self.con.execute(
            f"INSERT INTO esiti (lettore, {', '.join(_ESITO)}, secondi) VALUES (?, {', '.join('?' * len(_ESITO))}, ?)",
            [nome, *(_valore(d[k]) for k in _ESITO), round(time.monotonic() - t0, 3)],
        )
        self.con.commit()

    def _risolvi(self, nome: str, email: str = "") -> str:
        ""
        if not (nome or email) or self.identita is None:
            return ""
        try:
            r = (self.identita.risolvi(nome, email) if email else self.identita.risolvi(nome)) or {}
        except Exception:  # noqa: BLE001
            return ""
        return str(r.get("persona_id") or r.get("id") or "") if isinstance(r, dict) else ""

    def _cattura(self, c: S.Cattura, m: ModuleType) -> None:
        c.visto_il = self.prima["visto"].get(c.id) or c.visto_il or self.oggi
        if c.fonte == "plaud" and S.cattura_di(c.id).split(":", 1)[-1] in self.chiuse:
            c.stato_nomi = "nomi_chiusa"
        for pr in c.presenti:
            if isinstance(pr, S.Presente) and not pr.persona_id and pr.da != "calendario":
                pr.persona_id = self._risolvi(pr.nome, pr.email)
        d = S.a_dict(c)
        valori = [_valore(d[k]) for k in _CAMPI_CATTURA]
        ts = _ts(c.inizio)
        self.con.execute(
            f"INSERT OR REPLACE INTO catture ({', '.join(_CAMPI_CATTURA)}, lettore, inizio_ts) "
            f"VALUES ({', '.join('?' * len(_CAMPI_CATTURA))}, ?, ?)",
            [*valori, _nome(m), ts],
        )
        self.breve[c.id] = {
            "fonte": c.fonte,
            "durata": c.durata_s,
            "ts": ts,
            "titolo": c.titolo,
            "lettore": _nome(m),
            "impronta": c.impronta,



            "tempi": "nessuno" if c.stato_fonte in S.STATI_SENZA_RUOLO else c.tempi,
            "pezzi": list((c.plaud or {}).get("sostituita_da") or []),
            "stato_fonte": c.stato_fonte,
            "testo_in": c.testo_in,
            "inizio_da": c.inizio_da,

            "canale": c.canale,
            "record_kb": c.record_kb,
            "chiave_gemelli": c.chiave_gemelli,
            "id_documento": getattr(c, "id_documento", "") or "",
            "con_te": getattr(c, "con_te", "") or "",
            "di_altri": bool(getattr(c, "di_altri", False)),
            "segno": "",
        }
        self.lettore_di[c.id] = m

    def _voce(self, v: S.Voce) -> tuple:
        if not v.persona_id and v.nome and v.grado not in ("ipotesi", "non_so", "fondo"):
            v.persona_id = self._risolvi(v.nome)
        d = S.a_dict(v)
        return tuple(_valore(d[k]) for k in _CAMPI_VOCE)

    def _scrivi_voci(self, voci: list[tuple]) -> None:
        if voci:
            self.con.executemany(
                f"INSERT OR REPLACE INTO voci ({', '.join(_CAMPI_VOCE)}) VALUES ({', '.join('?' * len(_CAMPI_VOCE))})",
                voci,
            )
            voci.clear()


    def sparite(self, righe: list[dict]) -> int:
        n = 0
        for cid in sorted(G.nominate(righe) - set(self.breve)):
            vecchia = self.prima["righe"].get(cid)
            if vecchia:
                d = {k: vecchia.get(k) for k in _CAMPI_CATTURA}
                d["stato"] = "sparita"
                lettore, ts = vecchia.get("lettore") or "", vecchia.get("inizio_ts")
            else:
                d = {
                    k: _valore(v)
                    for k, v in S.a_dict(S.Cattura(id=cid, fonte=S.fonte_di(cid))).items()
                }
                d["stato"], d["visto_il"] = "sparita", self.oggi
                lettore, ts = "", None
            self.con.execute(
                f"INSERT OR REPLACE INTO catture ({', '.join(_CAMPI_CATTURA)}, lettore, inizio_ts) "
                f"VALUES ({', '.join('?' * len(_CAMPI_CATTURA))}, ?, ?)",
                [*(d.get(k) for k in _CAMPI_CATTURA), lettore, ts],
            )
            self.breve[cid] = {
                "fonte": d.get("fonte") or S.fonte_di(cid),
                "durata": d.get("durata_s"),
                "ts": ts,
                "titolo": d.get("titolo") or "",
                "lettore": lettore,
                "impronta": d.get("impronta") or "",
                "tempi": "nessuno",
                "pezzi": [],
                "sparita": True,
                "stato_fonte": d.get("stato_fonte") or "",
                "testo_in": "",
                "inizio_da": d.get("inizio_da") or "",
                "canale": d.get("canale") or "",
                "record_kb": d.get("record_kb") or "",
                "chiave_gemelli": d.get("chiave_gemelli") or "",
                "id_documento": d.get("id_documento") or "",
                "con_te": d.get("con_te") or "",
                "di_altri": bool(d.get("di_altri")),
                "segno": d.get("segno_testo") or "",
            }
            n += 1
        return n


    def segni_e_passi(self) -> int:
        ""



        R = _modulo_opzionale("au_ruoli")
        SG = _modulo_opzionale("au_segni")
        if R is None:
            self.errori.append("ruoli: au_ruoli is missing, no signs or roles in this round")
            return 0
        v_segni = int(getattr(SG, "VERSIONE", 0) or 0) if SG is not None else 0
        colonne = {r[1] for r in self.con.execute("PRAGMA table_info(catture)")}
        lette = 0
        for cid, v in sorted(self.breve.items()):
            if v.get("sparita") or v["tempi"] == "nessuno":
                continue
            vecchia = self.prima["righe"].get(cid) or {}
            attesa = v_segni
            if (
                vecchia.get("passi") is not None
                and v["impronta"]
                and vecchia.get("impronta") == v["impronta"]
                and vecchia.get("inizio_ts") == v["ts"]
                and int(vecchia.get("versione_segni") or 0) == attesa
            ):
                agg = {k: vecchia.get(k) for k in _CAMPI_SEGNI if k in colonne}
                agg["passi"] = vecchia.get("passi")
                v["segno"] = vecchia.get("segno_testo") or ""
            else:
                try:
                    bb = self.testo_lettore(cid)

                except Exception:  # noqa: BLE001
                    bb = []
                lette += 1
                base = v["ts"] or 0.0
                passi = R.passi_da_battute(
                    [(b.da_s, b.a_s, b.testo) for b in bb if isinstance(b, S.Battuta)], base
                )
                estremi = R.parlato_estremi(passi)
                agg = {
                    "passi": _j({str(k): round(x, 2) for k, x in sorted(passi.items())}),
                    "minuti_parlati": R.minuti_parlati(passi) if passi else None,
                    "parlato_da_s": round(estremi[0] - base, 1) if estremi else None,
                    "parlato_a_s": round(estremi[1] - base, 1) if estremi else None,
                }
                if SG is not None and hasattr(SG, "giudica"):

                    agg |= _segni_di(SG, v["fonte"], bb)
                    agg["versione_segni"] = v_segni
                v["segno"] = agg.get("segno_testo") or ""
            agg = {k: x for k, x in agg.items() if k in colonne}
            if agg:
                self.con.execute(
                    f"UPDATE catture SET {', '.join(f'{k} = ?' for k in agg)} WHERE id = ?",
                    [*agg.values(), cid],
                )
        self.con.commit()
        return lette

    def testo_lettore(self, cid: str) -> list[S.Battuta]:
        ""


        v = self.breve.get(cid) or {}
        m = self.lettore_di.get(cid)
        if m is None or not hasattr(m, "testo"):
            return []
        if v.get("testo_in") and _prende_testo_in(m):
            return list(m.testo(cid, radice=self.radice, testo_in=v["testo_in"]) or [])
        return list(m.testo(cid, radice=self.radice) or [])


    def battute(self, cid: str) -> list[tuple[float, str, str]]:
        ""


        if cid in self._battute:
            self._battute.move_to_end(cid)
            return self._battute[cid]
        v = self.breve.get(cid) or {}
        m = self.lettore_di.get(cid)
        fuori: list[tuple[float, str, str]] = []

        if (
            m is not None
            and hasattr(m, "testo")
            and not v.get("sparita")
            and v.get("stato_fonte") not in S.STATI_SENZA_RUOLO
        ):
            try:
                if v.get("testo_in") and _prende_testo_in(m):
                    bb = m.testo(cid, radice=self.radice, testo_in=v["testo_in"])
                else:
                    bb = m.testo(cid, radice=self.radice)

            except Exception:  # noqa: BLE001
                bb = []
            t0 = v.get("ts") or 0.0
            fuori = sorted(
                (t0 + float(b.da_s), b.voce or "", b.testo or "")
                for b in bb or []
                if getattr(b, "da_s", None) is not None
            )
        self._battute[cid] = fuori
        if len(self._battute) > 32:
            self._battute.popitem(last=False)
        return fuori

    def _debole(self, cid: str) -> bool:
        return (self.breve.get(cid) or {}).get("fonte") in ORA_DEBOLE

    def _intervallo(self, cid: str) -> tuple[float, float] | None:
        ""
        v = self.breve.get(cid) or {}
        if v.get("ts") is None or v.get("inizio_da") in S.INIZIO_DEBOLE:
            return None
        m = MARGINE_DEBOLE_S if v.get("fonte") in ORA_DEBOLE else 0
        return v["ts"] - m, v["ts"] + (v.get("durata") or DURATA_IGNOTA_S) + m

    def si_toccano(self, a: str, b: str) -> bool:
        ""




        ia, ib = self._intervallo(a), self._intervallo(b)
        if ia is None or ib is None:
            return True
        if P.si_sovrappongono(ia[0], ia[1], ib[0], ib[1]):
            return True
        return self._terne_di(a, b) >= P.SOGLIA_TERNE

    def copertura(self, u: str, altre: list[str]) -> float:
        ""




        def _arco(x: str) -> tuple[float, float] | None:
            v = self.breve.get(x) or {}
            if v.get("ts") is None or not v.get("durata"):
                return None
            return v["ts"], v["ts"] + v["durata"]

        iu = _arco(u)
        if iu is None or iu[1] <= iu[0]:
            return 0.0
        pezzi = sorted((max(iu[0], t[0]), min(iu[1], t[1])) for t in (_arco(x) for x in altre) if t)
        coperto, fine = 0.0, iu[0]
        for a, b in pezzi:
            a = max(a, fine)
            if b > a:
                coperto += b - a
                fine = b
        return coperto / (iu[1] - iu[0])

    def _terne_di(self, a: str, b: str) -> int:
        ""
        k = G.coppia(a, b)
        if k in self._terne_viste:
            return self._terne_viste[k]
        r = self.con.execute("SELECT terne FROM prove WHERE a = ? AND b = ?", k).fetchone()
        if r is not None and r[0] is not None:
            t = int(r[0])
        else:
            t = P.terne_comuni(self.battute(k[0]), self.battute(k[1]))
            self.terne_fatte += 1
        self._terne_viste[k] = t
        return t

    def _cache_prova(self, k: tuple[str, str]) -> dict | None:
        ""
        ia, ib = self.breve[k[0]]["impronta"], self.breve[k[1]]["impronta"]
        vecchia = self.prima["prove"].get(k)
        if (
            vecchia
            and ia
            and ib
            and vecchia.get("impronta_a") == ia
            and vecchia.get("impronta_b") == ib
            and vecchia.get("versione") == P.VERSIONE
        ):
            return vecchia
        return None

    def terne_coppia(self, a: str, b: str, rare: int, scarto: Any, metodo: str) -> tuple[int, bool]:
        ""

        k = G.coppia(a, b)
        vecchia = self._cache_prova(k)
        if _prova_completa(vecchia):
            t, adesso = int(vecchia["terne"]), False
            sc = vecchia.get("scarto_terne")
        else:
            t, sc = P.terne_e_scarto(self.battute(k[0]), self.battute(k[1]))
            adesso = True
        self._prova(
            k[0],
            k[1],
            self.breve[k[0]]["impronta"],
            self.breve[k[1]]["impronta"],
            rare,
            scarto,
            (vecchia or {}).get("quando") if not adesso else _adesso(),
            t,
            metodo,
            sc,
        )
        self.provate_ora.add(k)
        return t, adesso


    def gemelli(self, righe: list[dict], legami: Path) -> tuple[int, int, bool]:
        ""


        p = S.percorso("plaud_gemelli", self.radice)
        if not p.exists():
            return 0, 0, False
        r1 = S.percorso("plaud_r1_ultimo_giro", self.radice)
        fresco = not r1.exists() or p.stat().st_mtime >= r1.stat().st_mtime - 60
        per_chiave: dict[tuple[str, str], list[str]] = {}
        for r in self.con.execute(
            "SELECT id, fonte, chiave_gemelli FROM catture WHERE chiave_gemelli != ''"
        ):
            per_chiave.setdefault((r[1], r[2]), []).append(r[0])
        lette, nuove = 0, []
        with p.open(encoding="utf-8") as f:
            for testo in f:
                try:
                    g = json.loads(testo)
                except json.JSONDecodeError:
                    continue
                lette += 1
                a = f"plaud:{g.get('file_id')}"
                fonte = FONTE_GEMELLO.get(str(g.get("fonte")), str(g.get("fonte") or "").lower())


                gemelli_b = per_chiave.get((fonte, str(g.get("id_gemello"))), [])
                for copia in g.get("copie") or []:
                    for x in per_chiave.get((fonte, str(copia)), []):
                        for b in gemelli_b:
                            if x == b or G.ha_righe(righe, b, x) or G.ha_righe(nuove, b, x):
                                continue
                            prova = {"metodo": G.METODO_COPIA_PLAUD, "versione": P.VERSIONE, "parole_rare": 0,
                                     "scarto_s": None, "in_comune_s": None}
                            nuove.append(
                                G.nuova_riga(
                                    "trovato", a=b, b=x, da="abbinatore", via="giro", prova=prova
                                )
                            )
                if a not in self.breve or int(g.get("parole_rare") or 0) < P.MIN_RARE:
                    continue
                for b in per_chiave.get((fonte, str(g.get("id_gemello"))), []):
                    rare = int(g.get("parole_rare") or 0)
                    if g.get("sicura") is False:


                        k = G.coppia(a, b)
                        self.gemelli_forse.add(k)
                        if k not in self.provate_ora:
                            self._prova(k[0], k[1], self.breve[k[0]]["impronta"], self.breve[k[1]]["impronta"],
                                        rare, g.get("scarto_s"), _adesso(), None, "gemelli_plaud")
                            self.provate_ora.add(k)
                        continue
                    if G.ha_righe(righe, a, b) or G.ha_righe(nuove, a, b):
                        continue
                    terne, adesso = self.terne_coppia(
                        a, b, rare, g.get("scarto_s"), "gemelli_plaud"
                    )
                    self.terne_fatte += int(adesso)
                    if not P.passa_tutto(rare, terne):
                        continue
                    prova = {
                        "metodo": "gemelli_plaud",
                        "versione": P.VERSIONE,
                        "parole_rare": rare,
                        "scarto_s": g.get("scarto_s"),
                        "in_comune_s": None,
                        "terne": terne,
                        "soglia_terne": P.SOGLIA_TERNE,
                    }
                    nuove.append(
                        G.nuova_riga("trovato", a=a, b=b, da="abbinatore", via="giro", prova=prova)
                    )
        if nuove:
            G.accoda(nuove, legami)
        self.con.commit()
        return lette, len(nuove), fresco


    def riprova(self, righe: list[dict], legami: Path) -> int:
        ""


        no = G.smentiti(righe)
        decise = G.decisioni(righe)
        da_fare = []
        for r in righe:
            if r.get("tipo") != "trovato" or r["id"] in no:
                continue
            prova = r.get("prova") or {}
            if prova.get("metodo") in _metodi_senza_parole():


                continue
            if int(prova.get("versione") or 0) >= 2:
                continue
            a, b = r.get("a", ""), r.get("b", "")
            k = G.coppia(a, b)
            if a not in self.breve or b not in self.breve:
                continue
            if k in decise and decise[k].tipo != "trovato":
                continue
            if k in self.gemelli_forse:
                self.non_valide.add(
                    k
                )
                continue
            prima = min(t for t in (self.breve[a]["ts"], self.breve[b]["ts"], 0.0) if t is not None)
            da_fare.append((prima, k, r, prova))
        nuove = []
        for _t, k, r, prova in sorted(da_fare, key=lambda x: (x[0], x[1])):
            terne, adesso = self.terne_coppia(
                k[0], k[1], int(prova.get("parole_rare") or 0), prova.get("scarto_s"), "riprova"
            )
            self.terne_fatte += int(adesso)
            if terne < 0:
                self.non_valide.add(k)
            elif terne < P.SOGLIA_TERNE:
                nuove.append(
                    G.nuova_riga(
                        "smentito",
                        rif=r["id"],
                        da="abbinatore",
                        via="giro",
                        prova={
                            "metodo": "terne",
                            "versione": P.VERSIONE,
                            "terne": terne,
                            "soglia": P.SOGLIA_TERNE,
                        },
                    )
                )
        if nuove:
            G.accoda(nuove, legami)
        self.smentiti_nuovi += len(nuove)
        self.con.commit()
        return len(nuove)


    def _famiglie(self) -> dict[str, str]:
        ""
        fam: dict[str, str] = {}
        for cid, v in self.breve.items():
            for p in v["pezzi"]:
                fam[f"plaud:{p}" if ":" not in str(p) else str(p)] = cid
                fam[cid] = cid
        return fam

    def coppie_da_provare(self) -> list[tuple[str, str]]:
        ""


        conte = sorted(
            (*iv, cid)
            for cid, v in self.breve.items()
            if not v.get("sparita") and v["tempi"] != "nessuno" and (iv := self._intervallo(cid))
        )
        fam = self._famiglie()
        fuori = []
        for i, (a0, a1, a) in enumerate(conte):
            for b0, b1, b in conte[i + 1 :]:
                if b0 > a1:
                    break
                if fam.get(a) is not None and fam.get(a) == fam.get(b):
                    continue
                if min(a1, b1) - max(a0, b0) >= SOVRAPPOSIZIONE_MIN_S:
                    fuori.append(G.coppia(a, b))
        return fuori

    def coppie_dei_soci(self, righe: list[dict]) -> list[tuple[str, str]]:
        ""




        fam = self._famiglie()
        soci: dict[str, set[str]] = {}
        for (a, b), d in G.decisioni(righe).items():
            if d.tipo in ("trovato", "unite") and a in self.breve and b in self.breve:
                soci.setdefault(a, set()).add(b)
                soci.setdefault(b, set()).add(a)
        fuori: set[tuple[str, str]] = set()
        for ss in soci.values():
            el = sorted(
                x
                for x in ss
                if not self.breve[x].get("sparita") and self.breve[x]["tempi"] != "nessuno"
            )
            for i, x in enumerate(el):
                for y in el[i + 1 :]:
                    if fam.get(x) is not None and fam.get(x) == fam.get(y):
                        continue
                    fuori.add(G.coppia(x, y))
        return sorted(fuori)

    def abbina(
        self,
        righe: list[dict],
        legami: Path,
        coppie: Iterable[tuple[str, str]] | None = None,
        metodo: str = "parlato_comune",
    ) -> tuple[int, int]:
        ""



        con_righe = {
            G.coppia(r["a"], r["b"])
            for r in righe
            if r.get("tipo") in ("trovato", "unite", "separate") and r.get("a") and r.get("b")
        }
        fatte, nuove = 0, []
        for a, b in self.coppie_da_provare() if coppie is None else coppie:
            if (a, b) in con_righe or (a, b) in self.provate_ora:
                continue
            ia, ib = self.breve[a]["impronta"], self.breve[b]["impronta"]
            vecchia = self._cache_prova((a, b))


            if _prova_completa(vecchia):
                self._prova(
                    a,
                    b,
                    ia,
                    ib,
                    vecchia["parole_rare"],
                    vecchia["scarto_s"],
                    vecchia["quando"],
                    vecchia.get("terne"),
                    vecchia.get("metodo") or metodo,
                    vecchia.get("scarto_terne"),
                )
                self.provate_ora.add((a, b))
                continue
            ba, bb = self.battute(a), self.battute(b)
            if not ba or not bb:
                continue
            finestra = None if (self._debole(a) or self._debole(b)) else P.FINESTRA_S
            prova = P.parlato_comune(P.da_battute(ba), P.da_battute(bb), finestra=finestra)

            terne, sc = P.terne_e_scarto(ba, bb)
            self.terne_fatte += 1
            fatte += 1
            self._prova(
                a, b, ia, ib, prova.parole_rare, prova.scarto_s, _adesso(), terne, metodo, sc
            )
            self.provate_ora.add((a, b))
            if P.passa_tutto(prova.parole_rare, terne):
                d = prova.a_dict() | {
                    "metodo": metodo,
                    "terne": terne,
                    "soglia_terne": P.SOGLIA_TERNE,
                }
                if finestra is None:
                    d["senza_finestra"] = True
                nuove.append(
                    G.nuova_riga("trovato", a=a, b=b, da="abbinatore", via="giro", prova=d)
                )
        if nuove:
            G.accoda(nuove, legami)
        self.con.commit()
        return fatte, len(nuove)

    def copie(self, righe: list[dict], legami: Path) -> int:
        ""


        per_testo: dict[str, list[str]] = {}
        per_file: dict[tuple[str, int], list[str]] = {}
        for cid, v in self.breve.items():
            if v["lettore"] not in LETTORI_COPIE or v.get("sparita"):
                continue
            if v.get("ts") is not None:

                per_file.setdefault((_nome_file(cid), int(v["ts"] // 60)), []).append(cid)
            m = self.lettore_di.get(cid)
            if m is None or not hasattr(m, "testo"):
                continue
            try:
                bb = m.testo(cid, radice=self.radice) or []
            except Exception:  # noqa: BLE001
                continue
            testo = " ".join(" ".join((b.testo or "").lower().split()) for b in bb).strip()
            if len(testo) < COPIA_MIN_CARATTERI:
                continue
            per_testo.setdefault(hashlib.sha1(testo.encode()).hexdigest(), []).append(cid)
        con_righe = {
            G.coppia(r["a"], r["b"])
            for r in righe
            if r.get("tipo") in ("trovato", "unite", "separate") and r.get("a") and r.get("b")
        }
        nuove = []
        gia: set[tuple[str, str]] = set()
        for metodo, gruppi in ((G.METODO_COPIA, per_testo), (G.METODO_STESSO_FILE, per_file)):
            for ids in gruppi.values():
                ids.sort()
                for b in ids[1:]:
                    k = G.coppia(ids[0], b)
                    if k in con_righe or k in gia:
                        continue
                    gia.add(k)
                    prova = {
                        "metodo": metodo,
                        "versione": P.VERSIONE,
                        "parole_rare": 0,
                        "scarto_s": None,
                        "in_comune_s": None,
                    }
                    nuove.append(
                        G.nuova_riga(
                            "trovato", a=ids[0], b=b, da="abbinatore", via="giro", prova=prova
                        )
                    )
        if nuove:
            G.accoda(nuove, legami)
        return len(nuove)

    def _prova(
        self,
        a: str,
        b: str,
        ia: str,
        ib: str,
        n: int,
        scarto: Any,
        quando: str | None,
        terne: int | None = None,
        metodo: str = "parlato_comune",
        scarto_terne: float | None = None,
    ) -> None:
        self.con.execute(
            "INSERT OR REPLACE INTO prove (a, b, impronta_a, impronta_b, parole_rare, scarto_s, passa, versione, "
            "quando, terne, metodo, scarto_terne) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                a,
                b,
                ia,
                ib,
                int(n or 0),
                scarto,
                int(P.passa_tutto(int(n or 0), terne)),
                P.VERSIONE,
                quando or _adesso(),
                terne,
                metodo,
                scarto_terne,
            ),
        )
        if terne is not None and terne >= 0:
            self._terne_viste[G.coppia(a, b)] = int(terne)
        if scarto_terne is not None:
            self.scarti[G.coppia(a, b)] = (float(scarto_terne), int(terne or 0))
            self._grafo = None


    def persone_sicure(self, cid: str) -> set[str]:
        ""

        if self._sicure is None:
            R = _modulo_opzionale("au_ruoli")
            self._sicure = {}
            if R is None or not hasattr(R, "persone_sicure"):
                return set()
            per: dict[str, list[tuple[str, str, str]]] = {}
            for c, nome, pid, grado in self.con.execute(
                "SELECT cattura_id, nome, persona_id, grado FROM voci"
            ):
                per.setdefault(c, []).append((pid or "", nome or "", grado or ""))
            for c, presenti in self.con.execute("SELECT id, presenti FROM catture"):
                for pr in json.loads(presenti or "[]"):
                    da = (pr or {}).get("da")
                    if da == "calendario":
                        continue
                    grado = "piattaforma" if da == "piattaforma" else "non_so"
                    per.setdefault(c, []).append(
                        (pr.get("persona_id") or "", pr.get("nome") or "", grado)
                    )
            self._sicure = {c: R.persone_sicure(pp, self.owner) for c, pp in per.items()}
        return set(self._sicure.get(cid, set()))

    def _nomi_voci(self, cid: str) -> dict[str, str]:
        ""
        return {
            r[0]: r[1]
            for r in self.con.execute(
                "SELECT voce, nome FROM voci WHERE cattura_id = ? AND nome != '' "
                "AND grado NOT IN ('ipotesi', 'non_so', 'fondo')",
                (cid,),
            )
        }

    def turni_di(self, cid: str, R: ModuleType) -> list[tuple[float, str]]:
        ""

        fonte = (self.breve.get(cid) or {}).get("fonte")
        return R.turni_da_battute(
            self.battute(cid), self._nomi_voci(cid), fonte in getattr(R, "FONTI_ONLINE", ())
        )

    def _vicine(self, ts: float | None, prima_s: float, dopo_s: float) -> list[str]:
        ""
        if ts is None:
            return []
        if self._per_ora is None:
            self._per_ora = sorted(
                (v["ts"], cid)
                for cid, v in self.breve.items()
                if v["ts"] is not None and not v.get("sparita")
            )
        import bisect

        i = bisect.bisect_left(self._per_ora, (ts - prima_s, ""))
        fuori = []
        while i < len(self._per_ora) and self._per_ora[i][0] <= ts + dopo_s:
            fuori.append(self._per_ora[i][1])
            i += 1
        return fuori

    def unioni_turni(self, righe: list[dict], legami: Path) -> int:
        ""







        R = _modulo_opzionale("au_ruoli")
        if R is None or not hasattr(R, "prova_tactiq_segnato"):
            return 0

        decise = G.decisioni(righe)
        con_righe = set(decise)
        senza_parole = set(_metodi_senza_parole())
        metodo_turni = getattr(G, "METODO_TURNI", "turni")
        no = G.smentiti(righe)
        con_turni = {
            G.coppia(r["a"], r["b"])
            for r in righe
            if r.get("tipo") == "trovato"
            and r["id"] not in no
            and (r.get("prova") or {}).get("metodo") == metodo_turni
        }




        conv_di: dict[str, str] | None = None

        def _da_provare(k: tuple[str, str]) -> bool:
            nonlocal conv_di
            if k not in con_righe:
                return True
            d = decise.get(k)
            if d is None or d.tipo != "trovato" or k in con_turni:
                return False
            if (d.riga.get("prova") or {}).get("metodo") in senza_parole:
                return False
            if conv_di is None:
                gruppi, _ = self._gruppi(righe)
                conv_di = {c: g.principale for g in gruppi for c in g.catture}
            return conv_di.get(k[0], k[0]) != conv_di.get(k[1], k[1])

        nuove = []
        segnati = sorted(
            cid
            for cid, v in self.breve.items()
            if v["fonte"] == "tactiq"
            and not v.get("sparita")
            and v.get("segno") in getattr(R, "SEGNI_PER_TURNI", ())
        )
        for t in segnati:
            vt = self.breve[t]
            it = self._intervallo(t)
            if it is None:
                continue
            pt = self.persone_sicure(t)
            tt = None
            for x in self._vicine(vt["ts"], 86400, (vt["durata"] or DURATA_IGNOTA_S) + 86400):
                if x == t or not _da_provare(G.coppia(t, x)):
                    continue
                gia_decisa = G.coppia(t, x) in con_righe
                vx = self.breve[x]
                if vx["tempi"] == "nessuno" or vx.get("sparita"):
                    continue
                q = R.quota_ora(it, self._intervallo(x))
                if q < R.ORA_QUOTA_MIN:
                    continue
                if tt is None:
                    tt = self.turni_di(t, R)
                comuni = len(pt & self.persone_sicure(x))
                turni = R.allinea_turni(tt, self.turni_di(x, R))
                esito, prova = R.prova_tactiq_segnato(
                    segno=vt["segno"],
                    quota=q,
                    persone_comuni=comuni,
                    turni=turni,
                    fonte_altra=vx["fonte"],
                )
                if esito == "unite":

                    nuove.append(
                        G.nuova_riga("trovato", a=t, b=x, da="abbinatore", via="giro", prova=prova)
                    )
                    con_righe.add(G.coppia(t, x))
                    con_turni.add(G.coppia(t, x))
                elif esito == "forse" and not gia_decisa:
                    self.forse_extra.append((t, x, "testo_tactiq_lingua", 2))
        if nuove:
            G.accoda(nuove, legami)
        self.unite_turni += len(nuove)
        return len(nuove)

    def _e_senza_parlato(self, cid: str) -> bool:
        ""

        v = self.breve.get(cid) or {}
        if v.get("sparita"):
            return False
        sf = v.get("stato_fonte") or ""

        if sf in ("solo_appunti", "solo_riassunto", "solo_avviso", *S.STATI_SENZA_RUOLO):
            return True
        return (
            v.get("fonte") == "gdrive" and v.get("canale") != "registrazione_meet" and sf == "vuota"
        )

    def senza_parlato(self, righe: list[dict], legami: Path) -> int:
        ""





        R = _modulo_opzionale("au_ruoli")
        if R is None or not hasattr(R, "decidi_senza_parlato"):
            return 0
        con_righe = {
            G.coppia(r["a"], r["b"])
            for r in righe
            if r.get("tipo") in ("trovato", "unite", "separate") and r.get("a") and r.get("b")
        }
        metodo_doc = getattr(G, "METODO_STESSO_DOCUMENTO", "stesso_documento")
        nuove: list[dict] = []

        def _riga(a: str, b: str, metodo: str, **valori: Any) -> None:
            k = G.coppia(a, b)
            if a == b or k in con_righe:
                return
            con_righe.add(k)
            prova = {"metodo": metodo, "versione": R.VERSIONE, "parole_rare": 0, "scarto_s": None,
                     "in_comune_s": None, **valori}
            nuove.append(
                G.nuova_riga("trovato", a=k[0], b=k[1], da="abbinatore", via="giro", prova=prova)
            )



        per_doc: dict[str, list[str]] = {}
        for cid, v in self.breve.items():
            doc = _chiave_documento(v)
            if doc and not v.get("sparita"):
                per_doc.setdefault(doc, []).append(cid)
        for ids in per_doc.values():
            ids.sort()
            for b in ids[1:]:
                _riga(ids[0], b, metodo_doc)


        legate = self.chat_della_riunione(righe + nuove, _riga)

        senza = sorted(
            cid for cid in self.breve if self._e_senza_parlato(cid) and cid not in legate
        )
        if senza:
            gruppi, _ = self._gruppi(righe + nuove)
            conv_di = {c: S.id_conversazione(g.principale) for g in gruppi for c in g.catture}
            for cid in senza:
                v = self.breve[cid]
                tipo = {"solo_riassunto": "riassunto", "solo_avviso": "avviso"}.get(
                    v.get("stato_fonte") or "", "appunti"
                )
                testo = R.SenzaParlato(
                    id=cid,
                    tipo=tipo,
                    titolo=v.get("titolo") or "",
                    inizio_s=v["ts"],
                    giorno=_giorno(v["ts"]),
                    servizio=(v.get("canale") or "") if v.get("fonte") == "email" else "",
                    id_documento=_chiave_documento(v),
                    persone=self.persone_sicure(cid),
                )
                trovate = []
                for x in self._vicine(v["ts"], 2 * 86400, 2 * 86400):
                    vx = self.breve[x]
                    if x == cid or conv_di.get(x) == conv_di.get(cid) or self._e_senza_parlato(x):
                        continue
                    trovate.append(
                        R.Trovata(
                            cattura=x,
                            registrazione=conv_di.get(x, x),
                            titolo=vx.get("titolo") or "",
                            inizio_s=vx["ts"],
                            fine_s=(vx["ts"] + vx["durata"])
                            if vx["ts"] is not None and vx["durata"]
                            else None,
                            giorno=_giorno(vx["ts"]),
                            id_documento=_chiave_documento(vx),
                            persone=self.persone_sicure(x),
                        )
                    )
                for d in R.decidi_senza_parlato(testo, trovate, titolo_simile=self._titolo_simile):
                    if d.esito == "unite":
                        valori = {"titolo": R.titolo_pulito(testo.titolo), "giorno": testo.giorno}
                        _riga(
                            cid, d.cattura, d.metodo, **({} if d.metodo == metodo_doc else valori)
                        )
                    elif d.esito == "forse" and G.coppia(cid, d.cattura) not in con_righe:
                        self.forse_extra.append((cid, d.cattura, d.motivo, 1))
        if nuove:
            G.accoda(nuove, legami)
        self.testi_senza_parlato += len(nuove)
        return len(nuove)

    def _titolo_simile(self, a: str, b: str) -> bool:
        mg = _meeting_graph()
        return bool(mg) and mg.compute_title_similarity(a or "", b or "") >= TITOLO_SIMILE

    def _nomi_drive(self) -> dict[str, tuple[str, str, str]]:
        ""


        MT = _modulo_opzionale("lettori.meet")
        if MT is None:
            return {}
        fuori: dict[str, tuple[str, str, str]] = {}
        try:
            utili = MT.voci_drive(self.radice) or {}
        except Exception:  # noqa: BLE001

            utili = {}
        for v in utili.get("meet") or []:
            if v.get("id"):
                fuori[v["id"]] = (
                    v.get("nome") or "",
                    v.get("casella") or "",
                    v.get("cartella") or "",
                )
        for parte in ("gemini", "trascrizioni", "chat"):
            for v in (utili.get(parte) or {}).values():
                if isinstance(v, dict) and v.get("id"):
                    fuori[v["id"]] = (
                        v.get("nome") or "",
                        v.get("casella") or "",
                        v.get("cartella") or "",
                    )
        return fuori

    def chat_della_riunione(self, righe: list[dict], riga: Any) -> set[str]:
        ""








        chat = sorted(
            cid
            for cid, v in self.breve.items()
            if v.get("stato_fonte") in S.STATI_SENZA_RUOLO and not v.get("sparita")
        )
        if not chat:
            return set()
        metodo = getattr(G, "METODO_STESSA_RIUNIONE", "stessa_riunione")
        nominate = {
            x
            for r in righe
            if r.get("tipo") in ("trovato", "unite", "separate")
            for x in (r.get("a"), r.get("b"))
            if x
        }
        nomi = self._nomi_drive()
        per_nome: dict[str, list[str]] = {}
        per_cartella: dict[tuple[str, str], list[str]] = {}
        for cid, v in self.breve.items():
            doc = v.get("id_documento") or ""
            if (
                not doc
                or v.get("sparita")
                or v.get("fonte") != "gdrive"
                or v.get("stato_fonte") in S.STATI_SENZA_RUOLO
                or doc not in nomi
            ):
                continue
            nome, di, cartella = nomi[doc]
            if b := nome_di_riunione(nome):
                per_nome.setdefault(b, []).append(cid)
            if _cartella_di_riunione(cartella):
                per_cartella.setdefault((di, cartella), []).append(cid)
        legate: set[str] = set()
        for cid in chat:
            if cid in nominate:
                legate.add(cid)
                continue
            v = self.breve[cid]
            nome, di, cartella = nomi.get(v.get("id_documento") or "", ("", "", ""))
            come, trovate = "", []
            if _cartella_di_riunione(cartella) and v.get("ts") is not None:
                giorno = _giorno(v["ts"])
                trovate = [
                    x
                    for x in per_cartella.get((di, cartella), [])
                    if _giorno(self.breve[x].get("ts")) == giorno
                ]
                come = "cartella"
            if not trovate and (b := nome_di_riunione(nome)):
                trovate, come = per_nome.get(b, []), "nome"
            if not trovate:
                continue
            scelta = min(
                trovate,
                key=lambda x: (
                    ORDINE_CANALI_CHAT.index(self.breve[x].get("canale"))
                    if self.breve[x].get("canale") in ORDINE_CANALI_CHAT
                    else len(ORDINE_CANALI_CHAT),
                    x,
                ),
            )
            riga(cid, scelta, metodo, come=come, versione=VERSIONE_CHAT_MEET)
            legate.add(cid)
        return legate

    def _grafo_scarti(self) -> dict[str, list[tuple[str, float]]]:
        ""

        if self._grafo is None:
            g: dict[str, list[tuple[str, float]]] = {}
            for (a, b), (sc, t) in self.scarti.items():
                if t >= P.SOGLIA_TERNE:
                    g.setdefault(a, []).append((b, sc))
                    g.setdefault(b, []).append((a, -sc))
            self._grafo = g
        return self._grafo

    def allinea(self, rif: str, c: str, membri: Iterable[str]) -> tuple[float | None, str]:
        ""



        dentro = set(membri)
        grafo = self._grafo_scarti()
        off = {rif: 0.0}
        coda = [rif]
        while coda:
            x = coda.pop(0)
            for y, sc in grafo.get(x, ()):
                if y in dentro and y not in off:
                    off[y] = off[x] + sc
                    coda.append(y)
        if c in off:
            return round(off[c], 1), "parlato"
        k = G.coppia(rif, c)
        if k in self.turni_scarti:
            sc = self.turni_scarti[k]
            return (sc if k[0] == rif else -sc), "turni"
        br, bc = self.battute(rif), self.battute(c)
        t, sc = P.terne_e_scarto(br, bc)
        if sc is not None and t >= P.SOGLIA_TERNE:
            self.scarti[k] = ((sc if k[0] == rif else -sc), t)
            self._grafo = None
            return round(sc, 1), "parlato"
        R = _modulo_opzionale("au_ruoli")
        if R is not None and hasattr(R, "scarto_parlato") and br and bc:
            sc2, come = R.scarto_parlato(P.da_battute(br), P.da_battute(bc), br, bc)
            if come == "parlato":
                return float(sc2), "parlato"
        return None, "ora_scritta"


    def _gruppi(self, righe: list[dict]) -> tuple[list[G.Gruppo], list[G.Anche]]:
        ""



        def _principale(ids: list[str]) -> str:
            return S.principale_fra(
                [
                    S.Cattura(
                        id=x,
                        fonte=self.breve[x]["fonte"],
                        durata_s=self.breve[x]["durata"],
                        stato_fonte=self.breve[x].get("stato_fonte") or "trascritta",
                    )
                    for x in ids
                ]
            ).id

        pezzi = {
            cid: [f"plaud:{p}" if ":" not in str(p) else str(p) for p in v["pezzi"]]
            for cid, v in self.breve.items()
            if v["pezzi"]
        }
        return G.gruppi(
            self.breve,
            righe,
            principale=_principale,
            pezzi=pezzi,
            si_toccano=self.si_toccano,
            non_valide=self.non_valide,
            copertura=self.copertura,
            **self._opzioni_gruppi(righe),
        )

    def _arco(self, cid: str) -> tuple[float, float] | None:
        ""
        v = self.breve.get(cid) or {}
        if v.get("ts") is None or not v.get("durata") or v.get("inizio_da") in S.INIZIO_DEBOLE:
            return None
        return v["ts"], v["ts"] + v["durata"]

    def _archi(self, gruppi: list[G.Gruppo]) -> dict[str, tuple[float, float]]:
        ""
        fuori = {}
        for g in gruppi:
            aa = [a for a in (self._arco(c) for c in g.catture) if a]
            if aa:
                fuori[S.id_conversazione(g.principale)] = (
                    min(a for a, _ in aa),
                    max(b for _, b in aa),
                )
        return fuori

    def _opzioni_gruppi(self, righe: list[dict]) -> dict[str, Any]:
        try:
            nomi = set(inspect.signature(G.gruppi).parameters)
        except (TypeError, ValueError):
            return {}
        R = _modulo_opzionale("au_ruoli")
        online = tuple(getattr(R, "FONTI_ONLINE", ())) if R is not None else ()
        fuori: dict[str, Any] = {}
        if "online" in nomi and online:
            fuori["online"] = lambda c: (self.breve.get(c) or {}).get("fonte") in online
        if "persone" in nomi and R is not None:
            fuori["persone"] = self.persone_sicure
        if "gruppi_provati" in nomi:
            fuori["gruppi_provati"] = True
        if "senza_parlato" in nomi:


            fuori["senza_parlato"] = self._e_senza_parlato
        if "bocciate" in nomi:
            no = G.smentiti(righe)
            bocciate = {
                G.coppia(r["a"], r["b"])
                for r in righe
                if r.get("tipo") == "trovato" and r["id"] in no
            }
            bocciate |= {
                (r[0], r[1])
                for r in self.con.execute("SELECT a, b FROM prove WHERE passa = 0 AND terne >= 0")
            }


            valide = {k for k, d in G.decisioni(righe).items() if d.tipo in ("trovato", "unite")}
            fuori["bocciate"] = {k for k in bocciate if G.coppia(*k) not in valide}
        return fuori

    def registrazioni(self, righe: list[dict]) -> int:
        gruppi, anche = self._gruppi(righe)
        conv_di: dict[str, str] = {}
        for g in gruppi:
            cid = S.id_conversazione(g.principale)
            for c in g.catture:
                conv_di[c] = cid

        metodo_turni = getattr(G, "METODO_TURNI", "turni")
        for r in righe:
            if r.get("tipo") != "trovato":
                continue
            prova = r.get("prova") or {}
            self.metodo_di[r["id"]] = str(prova.get("metodo") or "")
            if prova.get("metodo") == metodo_turni and prova.get("scarto_s") is not None:
                k = G.coppia(r["a"], r["b"])
                sc = float(prova["scarto_s"])
                self.turni_scarti[k] = sc if k[0] == r["a"] else -sc


        archi = self._archi(gruppi)
        R = _modulo_opzionale("au_ruoli")
        for x in anche:
            conv = S.id_conversazione(x.principale_del_gruppo)
            parola, comune = "", None
            ia = self._arco(x.cattura)
            if R is not None and hasattr(R, "parola_copre") and ia and conv in archi:
                parola, comune = R.parola_copre(ia, archi[conv])
                if parola not in getattr(S, "PAROLA_ANCHE_IN", (parola,)):
                    parola = ""
            self.parole_anche[(x.cattura, conv)] = parola
            self.con.execute(
                "INSERT OR REPLACE INTO anche_in (cattura, conversazione, motivo, in_comune_s, legame_id, parola, "
                "parola_s) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    x.cattura,
                    conv,
                    x.motivo,
                    x.in_comune_s,
                    x.legame_id,
                    parola,
                    round(comune, 1) if comune and parola in ("ultimi", "primi") else None,
                ),
            )
        candidati = self._candidati(conv_di, righe)
        tipi = _modulo_opzionale("au_tipi")
        for g in gruppi:
            self._registrazione(g, conv_di, anche, candidati, tipi)
        self.con.commit()
        return len(gruppi)

    def _candidati(
        self, conv_di: dict[str, str], righe: list[dict]
    ) -> dict[str, list[S.Candidato]]:
        ""



        mg = _meeting_graph()
        decise = G.decisioni(righe)
        provate = {(r[0], r[1]) for r in self.con.execute("SELECT a, b FROM prove")}

        divise = {
            G.coppia(conv_di.get(k[0], ""), conv_di.get(k[1], ""))
            for k, d in decise.items()
            if d.tipo == "separate"
        }

        def _titolo_durata(va: dict, vb: dict) -> tuple[float, float]:
            titolo = (
                mg.compute_title_similarity(va["titolo"] or "", vb["titolo"] or "") if mg else 0.0
            )
            durata = (
                mg.compute_duration_alignment(va["durata"] or 0, vb["durata"] or 0) if mg else 0.5
            )
            return titolo, durata

        fuori: dict[str, list[S.Candidato]] = {}

        migliori: dict[tuple[str, str], tuple[int, float, str, str, str]] = {}

        def _metti(a: str, b: str, punteggio: float, motivo: str, priorita: int) -> None:
            ca, cb = conv_di.get(a, ""), conv_di.get(b, "")
            if not ca or not cb or ca == cb:
                return
            kc = G.coppia(ca, cb)
            if kc in divise:
                return
            k = G.coppia(a, b)
            nuovo = (priorita, punteggio, k[0], k[1], motivo)
            if kc not in migliori or nuovo[:2] > migliori[kc][:2]:
                migliori[kc] = nuovo





        for r in self.con.execute(
            "SELECT a, b, terne FROM prove WHERE passa = 0 AND (parole_rare >= ? OR terne > ?)",
            (P.MIN_RARE, P.BASE_TERNE_MAX),
        ).fetchall():
            a, b, terne = r[0], r[1], r[2]
            if a not in self.breve or b not in self.breve:
                continue
            d = decise.get((a, b))
            if d is not None and d.tipo in ("unite", "separate"):
                continue
            titolo, durata = _titolo_durata(self.breve[a], self.breve[b])
            punteggio = round(0.6 * titolo + 0.4 * durata, 3)
            if terne is not None and 0 <= terne <= P.BASE_TERNE_MAX:
                if titolo >= TITOLO_SIMILE:
                    _metti(a, b, punteggio, "stessa_ora_titolo_simile", 0)
                continue
            _metti(a, b, punteggio, "parlato_in_parte", 1)


        elenco = sorted(
            (v["ts"], cid)
            for cid, v in self.breve.items()
            if v["ts"] is not None and not v.get("sparita")
        )
        for i, (ta, a) in enumerate(elenco):
            va = self.breve[a]
            fine_a = ta + max(va["durata"] or 0, VICINE_S)
            for tb, b in elenco[i + 1 :]:
                if tb > fine_a:
                    break
                vb = self.breve[b]
                k = G.coppia(a, b)
                if va["lettore"] == vb["lettore"] or conv_di.get(a) == conv_di.get(b):
                    continue
                if "mail" in (va.get("inizio_da"), vb.get("inizio_da")):
                    continue
                if k in decise or k in provate:
                    continue
                titolo, durata = _titolo_durata(va, vb)
                if va["durata"] and vb["durata"]:
                    if not P.si_sovrappongono(ta, ta + va["durata"], tb, tb + vb["durata"]):
                        continue
                    motivo = "stessa_ora_titolo_simile" if titolo >= TITOLO_SIMILE else "stessa_ora"
                else:
                    if abs(tb - ta) > VICINE_S or titolo < TITOLO_SIMILE:
                        continue
                    motivo = "stessa_ora_titolo_simile"
                _metti(a, b, round(0.6 * titolo + 0.4 * durata, 3), motivo, 0)


        for a, b, motivo, prio in self.forse_extra:
            if a not in self.breve or b not in self.breve:
                continue
            d = decise.get(G.coppia(a, b))
            if d is not None and d.tipo in ("unite", "separate"):
                continue
            if motivo not in S.MOTIVO_CANDIDATO:
                continue
            titolo, durata = _titolo_durata(self.breve[a], self.breve[b])
            _metti(a, b, round(0.6 * titolo + 0.4 * durata, 3), motivo, prio)
        for _prio, punteggio, a, b, motivo in migliori.values():
            ca, cb = conv_di.get(a, ""), conv_di.get(b, "")
            self.con.execute(
                "INSERT OR REPLACE INTO candidati VALUES (?, ?, ?, ?, ?, ?)",
                (a, b, ca, cb, punteggio, motivo),
            )
            fuori.setdefault(ca, []).append(S.Candidato(b, motivo, punteggio))
            fuori.setdefault(cb, []).append(S.Candidato(a, motivo, punteggio))
        return fuori

    def _registrazione(
        self,
        g: G.Gruppo,
        conv_di: dict[str, str],
        anche: list[G.Anche],
        candidati: dict[str, list[S.Candidato]],
        tipi: ModuleType | None,
    ) -> None:
        cid = S.id_conversazione(g.principale)
        self.con.row_factory = sqlite3.Row
        catture = []
        passi_di: dict[str, dict[int, float]] = {}
        for r in self.con.execute(
            f"SELECT * FROM catture WHERE id IN ({', '.join('?' * len(g.catture))})", g.catture
        ):

            d = dict(r)
            catture.append(_da_riga(S.Cattura, d))
            try:
                passi_di[d["id"]] = {
                    int(k): float(x) for k, x in json.loads(d.get("passi") or "{}").items()
                }
            except (TypeError, ValueError):
                passi_di[d["id"]] = {}
        voci = [
            dict(r)
            for r in self.con.execute(
                f"SELECT * FROM voci WHERE cattura_id IN ({', '.join('?' * len(g.catture))})",
                g.catture,
            )
        ]
        self.con.row_factory = None
        titolo, titolo_da = S.titolo_fra(catture)
        inizio, inizio_da = S.inizio_fra(catture)
        per_cattura: dict[str, list[S.Voce]] = {}
        for v in voci:
            per_cattura.setdefault(v["cattura_id"], []).append(
                S.da_dict(
                    S.Voce,
                    {
                        **v,
                        "segni": json.loads(v["segni"] or "[]"),
                        "nomi_righe": _nomi_righe_della(v),
                    },
                )
            )
        tipo, tipo_grado = self._tipo(catture, tipi, per_cattura)

        estremi = [
            (t, t + c.durata_s) for c in catture if (t := _ts(c.inizio)) is not None and c.durata_s
        ]



        voci_da = g.voci_da if g.voci_da in g.membri else g.principale
        ru = self._ruoli(g, catture, passi_di)
        if ru is not None and ru.voci_da in g.membri:
            voci_da = ru.voci_da
        principale = next((c for c in catture if c.id == voci_da), catture[0])
        durata = (
            (max(f for _, f in estremi) - min(i for i, _ in estremi))
            if estremi
            else principale.durata_s
        )
        persone = self._persone(cid, catture, voci, _ts(inizio))
        voci_p = [v for v in voci if v["cattura_id"] == voci_da]
        da_vedere = []


        if any(S.voce_senza_nome(v["grado"], v["minuti"], _nomi_righe_della(v)) for v in voci_p):
            da_vedere.append("voci_senza_nome")


        if any((c.domande_a_vista or 0) > 0 for c in catture) or any(
            v.get("domanda_a_vista") for v in voci
        ):
            da_vedere.append("domande_aperte")
        cand = candidati.get(cid, [])
        if cand:
            da_vedere.append("forse_la_stessa")
        if not inizio or inizio_da in S.INIZIO_DEBOLE:
            da_vedere.append("senza_data")
        audio = min(
            (c.audio for c in catture), key=lambda a: S.AUDIO.index(a) if a in S.AUDIO else 9
        )
        campi_ruoli = self._campi_ruoli(g, catture, passi_di, ru)
        campi_ruoli["con_te"] = _con_te(catture, [v.get("nome") or "" for v in voci], self.owner)

        conv_d = dict(  # noqa: C408
            id=cid,
            principale=voci_da,
            catture=g.catture,
            legame=g.legame,
            titolo=titolo,
            titolo_da=titolo_da,
            inizio=inizio,
            inizio_da=inizio_da,
            durata_s=durata,
            tipo=tipo,
            tipo_grado=tipo_grado,
            lingua=principale.lingua or next((c.lingua for c in catture if c.lingua), ""),
            fonti=sorted({c.fonte for c in catture}),
            persone=persone,
            audio=audio,

            stato_nomi=S.stato_nomi_da_cattura(
                c.stato_nomi
                for c in catture
                if c.stato_fonte != "sostituita"
                or all(x.stato_fonte == "sostituita" for x in catture)
            ),
            da_vedere=da_vedere,
            candidati=cand,
            anche_in=[
                S.da_dict(
                    S.AncheIn,
                    {
                        "conversazione": S.id_conversazione(x.principale_del_gruppo),
                        "motivo": x.motivo,
                        "in_comune_s": x.in_comune_s,
                        "parola": self.parole_anche.get(
                            (x.cattura, S.id_conversazione(x.principale_del_gruppo)), ""
                        ),
                    },
                )
                for x in anche
                if x.cattura in g.membri
            ],
            episodi_kb=[c.episodio_kb for c in catture if c.episodio_kb],
        )
        conv_d |= campi_ruoli
        conv = S.da_dict(S.Conversazione, conv_d)
        d = S.a_dict(conv)
        self.con.execute(
            f"INSERT INTO conversazioni ({', '.join(_CAMPI_CONV)}, inizio_ts, n_catture, n_voci) "
            f"VALUES ({', '.join('?' * len(_CAMPI_CONV))}, ?, ?, ?)",
            [*(_valore(d[k]) for k in _CAMPI_CONV), _ts(inizio), len(g.catture), len(voci_p)],
        )
        self._tabelle_ruoli(cid, campi_ruoli)
        self._scelta(cid, catture, passi_di, ru, campi_ruoli)
        for c in g.catture:
            motivo, lid = g.membri[c]
            ruolo = "principale" if c == voci_da else "membro"
            self.con.execute(
                "INSERT OR REPLACE INTO membri VALUES (?, ?, ?, ?, ?)", (cid, c, ruolo, motivo, lid)
            )
            self.con.execute("UPDATE catture SET conversazione = ? WHERE id = ?", (cid, c))


    def _segnali(self, R: ModuleType, c: S.Cattura, passi: dict[int, float]) -> Any:
        ""
        ts = _ts(c.inizio)
        return R.Segnali(
            id=c.id,
            fonte=c.fonte,
            stato_fonte=c.stato_fonte,
            audio=c.audio,
            durata_s=c.durata_s,
            inizio_s=ts,
            passi=passi,
            segno=getattr(c, "segno_testo", "") or "",
            tratti_segnati=_tratti_segnati(getattr(c, "segni_testo", {}), ts or 0.0),
        )

    def _ruoli(
        self, g: G.Gruppo, catture: list[S.Cattura], passi_di: dict[str, dict[int, float]]
    ) -> Any | None:
        ""


        R = _modulo_opzionale("au_ruoli")
        if R is None or not hasattr(R, "ruoli"):
            return None
        metodo_turni = getattr(G, "METODO_TURNI", "turni")
        dentro = list(g.catture)
        per_turni = any(self.metodo_di.get(lid) == metodo_turni for _m, lid in g.membri.values())
        try:
            nomi = set(inspect.signature(R.ruoli).parameters)
        except (TypeError, ValueError):
            nomi = set()

        turni_kw = {k: per_turni for k in ("unite_turni", "unite_per_turni") if k in nomi}
        try:

            return R.ruoli(
                [self._segnali(R, c, passi_di.get(c.id, {})) for c in S.con_ruolo(catture)],
                lambda rif, x: self.allinea(rif, x, dentro),
                scelta_voci=g.scelta if g.scelta in g.membri else "",
                scelta_testo=getattr(g, "testo_scelto", "") or "",
                scelta_audio=getattr(g, "audio_scelto", "") or "",
                **turni_kw,
            )

        except Exception as e:  # noqa: BLE001
            self.errori.append(f"ruoli {g.principale}: {e!r}"[:300])
            return None

    def _campi_ruoli(
        self,
        g: G.Gruppo,
        catture: list[S.Cattura],
        passi_di: dict[str, dict[int, float]],
        ru: Any | None,
    ) -> dict[str, Any]:
        ""
        fuori: dict[str, Any] = {"con_te": _con_te(catture)}
        R = _modulo_opzionale("au_ruoli")
        if ru is None or R is None:
            return fuori
        di_owner_voci = bool(g.scelta and g.scelta in g.membri)
        di_owner_audio = bool(getattr(g, "audio_scelto", ""))
        buoni = tuple(getattr(R, "ALLINEAMENTI_BUONI", ("parlato", "turni")))
        da_confermare = [_TRADUCI_DA_CONFERMARE.get(k, k) for k in ru.ruoli_da_confermare]
        fuori |= {
            "testo_da": ru.testo_da,
            "testo_pezzi": [
                S.a_dict(p) if dataclasses.is_dataclass(p) else dict(p) for p in ru.testo_pezzi
            ],
            "testo_motivo": ru.testo_motivo,
            "testo_scelto_da": ru.testo_scelto_da,
            "voci_motivo": "voci_di_owner" if di_owner_voci else ru.voci_motivo,
            "audio_da": ru.audio_da,
            "audio_motivo": "audio_di_owner"
            if di_owner_audio
            else ("audio_da" if ru.audio_da and ru.audio_da != ru.testo_da else ""),
            "audio_scelto_da": "owner" if di_owner_audio else ("regola" if ru.audio_da else ""),
            "durata_parlato_s": round(ru.durata_parlato_s, 1) if ru.durata_parlato_s else None,
            "durata_da": ru.durata_da,
            "ruoli_da_confermare": [
                k for k in da_confermare if k in getattr(S, "DA_CONFERMARE_RUOLI", da_confermare)
            ],
            "versione_ruoli": ru.versione_ruoli,
        }
        allineate = _allineamenti_di(ru)

        al = [
            {
                "cattura": cid,
                "verso": ru.testo_da,
                "scarto_s": (-sc if sc is not None else None),
                "come": come,
            }
            for cid, (sc, come) in sorted(allineate.items())
        ]
        fuori["_allineamenti_tabella"] = al
        fuori["allineamenti"] = [
            {**a, "come": "ora_scritta" if a["come"] not in buoni else a["come"]}
            for a in al
            if a["come"] != "partenza"
        ]

        righe = []
        if getattr(ru, "righe_tempo", None) is not None:
            grezze = [_come_dict(x) for x in ru.righe_tempo]
            grezze = [(x.get("cattura"), x.get("chiave"), x.get("secondi")) for x in grezze]
        elif hasattr(R, "righe_tempo"):
            scarti = {
                cid: sc for cid, (sc, come) in allineate.items() if come in (*buoni, "partenza")
            }
            segnali = [self._segnali(R, c, passi_di.get(c.id, {})) for c in catture]
            grezze = [tuple(_come_dict(x).values())[:3] if not isinstance(x, tuple) else x
                      for x in R.righe_tempo(segnali, scarti)]
        else:
            grezze = []
        for cattura, chiave, secondi in grezze:
            chiave = (
                chiave
                if chiave in getattr(S, "RIGHE_TEMPO", ())
                else _TRADUCI_RIGHE.get(chiave, "")
            )
            if chiave in getattr(S, "RIGHE_TEMPO", ()) and secondi is not None:
                righe.append(
                    {"cattura": cattura, "chiave": chiave, "secondi": round(float(secondi), 1)}
                )
        fonte_di = {c.id: c.fonte for c in catture}
        for cattura, (sc, come) in sorted(allineate.items()):
            if come in buoni and sc is not None and abs(sc) > MARGINE_DEBOLE_S:

                chi = ru.testo_da if fonte_di.get(ru.testo_da) in ORA_DEBOLE else cattura
                if "orario_spostato" in getattr(S, "RIGHE_TEMPO", ()):
                    righe.append(
                        {"cattura": chi, "chiave": "orario_spostato", "secondi": round(abs(sc), 1)}
                    )
        fuori["righe_tempo"] = righe
        return fuori

    def _tabelle_ruoli(self, cid: str, campi: dict[str, Any]) -> None:
        ""
        for a in campi.get("_allineamenti_tabella") or []:
            k = G.coppia(a["verso"], a["cattura"])
            terne = (self.scarti.get(k) or (None, None))[1]
            self.con.execute(
                "INSERT OR REPLACE INTO allineamenti VALUES (?, ?, ?, ?, ?, ?)",
                (cid, a["cattura"], a["verso"], a["scarto_s"], a["come"], terne),
            )
        for i, p in enumerate(campi.get("testo_pezzi") or []):
            self.con.execute(
                "INSERT OR REPLACE INTO pezzi VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    cid,
                    i,
                    p.get("cattura"),
                    p.get("da_s"),
                    p.get("a_s"),
                    p.get("motivo"),
                    int(bool(p.get("segnato"))),
                ),
            )
        for r in campi.get("righe_tempo") or []:
            self.con.execute(
                "INSERT OR REPLACE INTO righe_tempo VALUES (?, ?, ?, ?)",
                (cid, r["cattura"], r["chiave"], r["secondi"]),
            )

    def _scelta(
        self,
        cid: str,
        catture: list[S.Cattura],
        passi_di: dict[str, dict[int, float]],
        ru: Any | None,
        campi: dict[str, Any],
    ) -> None:
        ""







        R = _modulo_opzionale("au_ruoli")
        if ru is None or R is None:
            return
        for c in catture:
            if c.id == ru.testo_da or (not ru.testo_da and len(catture) == 1):
                self.ruolo_testo[c.id] = "sola"
            else:
                self.ruolo_testo[c.id] = "resta"
        if not ru.testo_da:
            return
        senza = set(getattr(R, "STATI_SENZA_PARLATO", ()))
        con_testo = [
            c
            for c in catture
            if passi_di.get(c.id) and c.stato_fonte not in senza and c.stato_fonte != "sostituita"
        ]
        if len(con_testo) < 2:
            return
        pezzi = campi.get("testo_pezzi") or []
        base = next((c for c in catture if c.id == ru.testo_da), None)
        base_s = _ts(base.inizio) if base is not None else None
        buoni = tuple(getattr(R, "ALLINEAMENTI_BUONI", ("parlato", "turni")))
        voce_catture = []
        for c in sorted(con_testo, key=lambda c: c.id):
            suoi = [[p.get("da_s"), p.get("a_s")] for p in pezzi if p.get("cattura") == c.id]
            if c.id == ru.testo_da:
                ruolo = "partenza"
            elif suoi:
                ruolo = "pezzi"
            else:
                sc, come = _allineamenti_di(ru).get(c.id, (None, ""))
                ruolo = "resta"
                if come in buoni and sc is not None and base_s is not None:
                    minuti: dict[int, float] = {}
                    for k, v in passi_di[c.id].items():
                        t = k * R.PASSO_S - sc - base_s
                        minuti[int(t // 60)] = minuti.get(int(t // 60), 0.0) + v
                    parlati = [m for m, v in minuti.items() if v >= R.PAROLE_MINUTO]
                    if parlati and all(
                        any(
                            (p.get("da_s") or 0) <= m * 60 + 30 < (p.get("a_s") or 0) for p in pezzi
                        )
                        for m in parlati
                    ):
                        ruolo = "coperta"
            self.ruolo_testo[c.id] = ruolo
            voce_catture.append(
                {
                    "id": c.id,
                    "fonte": c.fonte,
                    "chiave_catena": c.chiave_gemelli if c.fonte == "tactiq" else c.record_kb,
                    "testo_in": c.testo_in,
                    "ruolo": ruolo,
                    "pezzi": suoi,
                    "segno": getattr(c, "segno_testo", "") or "",
                    "minuti_parlati": getattr(c, "minuti_parlati", None),
                }
            )
        self.scelte.append(
            {
                "id": cid,
                "testo_da": ru.testo_da,
                "testo_motivo": ru.testo_motivo,
                "scelto_da": ru.testo_scelto_da,
                "da_confermare": campi.get("ruoli_da_confermare") or [],
                "catture": voce_catture,
            }
        )

    def _tipo(
        self,
        catture: list[S.Cattura],
        tipi: ModuleType | None,
        voci_per_cattura: dict[str, list[S.Voce]] | None = None,
    ) -> tuple[str, str]:
        ""

        if tipi is not None and hasattr(tipi, "tipo_di"):
            try:
                t, g = tipi.tipo_di(catture, voci_per_cattura or {})
                if t in S.TIPI:
                    return t, (g if t != "non_so" else "")
            except Exception:  # noqa: BLE001
                pass
        con_tipo = [c for c in catture if c.tipo in S.TIPI and c.tipo != "non_so"]
        if not con_tipo:
            return "non_so", ""
        c = min(
            con_tipo,
            key=lambda c: S.TIPO_GRADI.index(c.tipo_grado) if c.tipo_grado in S.TIPO_GRADI else 9,
        )
        return c.tipo, c.tipo_grado

    def _persone(
        self, cid: str, catture: list[S.Cattura], voci: list[dict], ts: float | None
    ) -> list[S.PersonaConv]:
        ""
        per: dict[str, dict[str, str]] = {}

        def _metti(pid: str, nome: str, grado: str, da: str) -> None:
            if not pid and not nome:
                return
            k = pid or f"nome:{nome}"
            prima = per.get(k)
            if prima is None:
                per[k] = {"persona_id": pid, "nome": nome, "grado": grado, "da": da}
            else:
                prima["grado"] = S.grado_migliore(prima["grado"], grado)
                if da == "voce":
                    prima["da"] = "voce"

        def _voce_messa(v: dict) -> bool:
            return v["grado"] not in ("ipotesi", "non_so", "fondo") and bool(
                v["nome"] or v["persona_id"]
            )

        for v in voci:
            if _voce_messa(v):
                _metti(v["persona_id"] or "", v["nome"] or "", v["grado"], "voce")





        for v in voci:
            if v["grado"] == "fondo":
                continue
            nome_voce = (v["nome"] or "") if _voce_messa(v) else ""
            for p in S.persone_di_righe(_nomi_righe_della(v))[0]:
                if p["grado"] not in S.GRADI_SICURI_RIGA:
                    continue
                if nome_voce and (
                    S.stessa_persona(p["nome"], nome_voce)
                    or (
                        self.owner
                        and S.stessa_persona(p["nome"], self.owner)
                        and S.stessa_persona(nome_voce, self.owner)
                    )
                ):



                    uguale = S.chiave_nome(p["nome"]) == S.chiave_nome(nome_voce)
                    _metti(
                        v["persona_id"] or "",
                        nome_voce,
                        p["grado"] if uguale else v["grado"],
                        "riga",
                    )
                    continue
                _metti(self._risolvi(p["nome"]), p["nome"], p["grado"], "riga")
        for c in catture:
            for pr in c.presenti:
                if pr.da == "calendario":
                    continue
                grado = "piattaforma" if pr.da == "piattaforma" else "non_so"
                _metti(pr.persona_id, pr.nome, grado, "presente")
        fuori = []
        for k, p in sorted(per.items()):
            self.con.execute(
                "INSERT OR REPLACE INTO persone VALUES (?, ?, ?, ?, ?, ?, ?)",
                (k, p["persona_id"], p["nome"], cid, p["grado"], p["da"], ts),
            )
            fuori.append(S.PersonaConv(p["persona_id"], p["nome"], p["grado"]))
        return fuori


    def libreria(self) -> None:
        m = _modulo_opzionale("au_libreria")
        if m is None or not hasattr(m, "righe"):
            self.errori.append("libreria: au_libreria is missing")
            return
        try:
            r = m.righe(self.radice, identita=self.identita)
        except Exception as e:  # noqa: BLE001
            self.errori.append(f"libreria: {e!r}"[:300])
            return

        for parte in ("testa", "persone", "campioni", "tolti", "tua_voce"):
            v = r.get(parte)
            if v is None:
                continue
            elenco = [v] if isinstance(v, dict) else list(v or [])
            self.con.executemany(
                "INSERT INTO libreria VALUES (?, ?, ?)",
                [(parte, i, _j(x)) for i, x in enumerate(elenco)],
            )
        self.con.commit()

    def drive(self) -> None:
        meet = _modulo_opzionale("lettori.meet")
        if meet is None or not hasattr(meet, "voci_drive"):
            return
        try:
            v = meet.voci_drive(self.radice) or {}
        except Exception as e:  # noqa: BLE001
            self.errori.append(f"drive: {e!r}"[:300])
            return
        for parte, cont in v.items():
            if isinstance(cont, dict):
                righe = [(parte, str(k), _j(x)) for k, x in cont.items()]
            elif isinstance(cont, list):
                righe = [
                    (parte, str((x or {}).get("id", i)) if isinstance(x, dict) else str(i), _j(x))
                    for i, x in enumerate(cont)
                ]
            else:
                continue
            self.con.executemany("INSERT INTO drive VALUES (?, ?, ?)", righe)
        self.con.commit()

    def fuori(self) -> None:
        m = _modulo_opzionale("au_strumenti")
        if m is None or not hasattr(m, "conta_fuori"):
            return
        try:
            v = m.conta_fuori(self.radice) or {}
        except Exception as e:  # noqa: BLE001
            self.errori.append(f"fuori: {e!r}"[:300])
            return
        self.con.executemany(
            "INSERT OR REPLACE INTO fuori VALUES (?, ?)", [(str(k), _j(x)) for k, x in v.items()]
        )
        self.con.commit()


def costruisci(
    radice: Path | None = None,
    *,
    lettori: Iterable[ModuleType] | None = None,
    abbinatore: bool = True,
    cerca: bool = True,
    extra: bool = True,
    identita: Any = None,
    memo: bool = True,
) -> dict[str, Any]:
    ""


    radice = radice or S.radice_dato()
    t0, inizio = time.monotonic(), _adesso()
    fd = _lucchetto(radice)
    if fd is None:
        return {"ok": False, "gia_in_corso": True}
    try:
        return _costruisci(radice, lettori, abbinatore, cerca, extra, identita, t0, inizio, memo)
    finally:
        os.close(fd)


def _costruisci(
    radice: Path,
    lettori: Iterable[ModuleType] | None,
    abbinatore: bool,
    cerca: bool,
    extra: bool,
    identita: Any,
    t0: float,
    inizio: str,
    memo: bool = True,
) -> dict[str, Any]:
    indice = S.percorso("indice", radice)
    tmp = indice.with_name(indice.name + ".tmp")
    legami = S.percorso("legami", radice)
    prima = _prima(radice)
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.executescript(_SCHEMA)
    _colonne_dalla_scheda(con)
    giro = _Giro(radice, con, prima)
    if identita is None:
        m = _modulo_opzionale("au_identita")
        if m is not None and hasattr(m, "Identita"):
            try:
                identita = m.Identita(radice)
            except Exception as e:  # noqa: BLE001
                giro.errori.append(f"identita: {e!r}"[:300])
    giro.identita = identita


    memo_sistema = _memo_sistema(radice) if lettori is None and memo else None
    if lettori is None:
        lettori, errori = scopri_lettori()
        giro.errori += errori
    for m in lettori:
        giro.leggi_lettore(m)


    porta = _modulo_opzionale("au_porta")
    try:
        porta_fino_a = int(porta.misura_registro(radice)) if porta is not None else None

    except Exception:  # noqa: BLE001
        porta_fino_a = None

    righe, _ = G.leggi(legami)
    giro.sparite(righe)

    giro.segni_e_passi()

    n_gem, trovati_gem, _fresco = giro.gemelli(righe, legami)

    righe, _ = G.leggi(legami)
    giro.riprova(righe, legami)
    fatte = trovati = copie = 0
    if abbinatore:

        righe, _ = G.leggi(legami)
        copie = giro.copie(righe, legami)
        righe, _ = G.leggi(legami)
        fatte, trovati = giro.abbina(righe, legami)

        righe, _ = G.leggi(legami)
        f2, t2 = giro.abbina(righe, legami, coppie=giro.coppie_dei_soci(righe), metodo="soci")
        fatte, trovati = fatte + f2, trovati + t2


        righe, _ = G.leggi(legami)
        giro.unioni_turni(righe, legami)
        righe, _ = G.leggi(legami)
        giro.senza_parlato(righe, legami)
    righe, fino_a = G.leggi(legami)
    n_conv = giro.registrazioni(righe)
    if extra:
        giro.libreria()
        giro.drive()
        giro.fuori()
    n_catture = con.execute("SELECT count(*) FROM catture").fetchone()[0]
    picco = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    riga_giro = {
        "inizio": inizio,
        "fine": _adesso(),
        "secondi": round(time.monotonic() - t0, 3),
        "versione_schema": VERSIONE_SCHEMA,
        "versione_parlato": P.VERSIONE,
        "legami_fino_a": fino_a,
        "gemelli": n_gem,
        "trovati_nuovi": trovati_gem + trovati + copie,
        "prove_fatte": fatte,
        "catture": n_catture,
        "conversazioni": n_conv,
        "errori": _j(giro.errori),
        "picco_rss": picco,
        "smentiti_nuovi": giro.smentiti_nuovi,
        "porta_fino_a": porta_fino_a,
        "versione_ruoli": int(getattr(_modulo_opzionale("au_ruoli"), "VERSIONE", 0) or 0),
        "versione_segni": int(getattr(_modulo_opzionale("au_segni"), "VERSIONE", 0) or 0),
        "scelte": len(giro.scelte),
        "unite_turni": giro.unite_turni,
        "testi_senza_parlato": giro.testi_senza_parlato,
    }
    con.execute(
        f"INSERT INTO giro ({', '.join(riga_giro)}) VALUES ({', '.join('?' * len(riga_giro))})",
        list(riga_giro.values()),
    )
    con.execute("INSERT INTO meta VALUES ('versione_schema', ?)", (str(VERSIONE_SCHEMA),))
    con.commit()
    catture_cerca = [
        (r[0], r[1] or "")
        for r in con.execute("SELECT id, impronta FROM catture WHERE stato = 'presente'")
    ]
    segni_cerca = _segni_per_cerca(con, giro.ruolo_testo)

    segnate = _segnate(con, giro.ruolo_testo, radice)
    inutili, versione_inutili = _inutili(con, giro)
    con.close()
    os.replace(tmp, indice)

    S.percorso("indice_rifiutato", radice).unlink(missing_ok=True)

    _scrivi_scelte(
        radice,
        giro.scelte,
        riga_giro,
        segnate=segnate,
        inutili=inutili,
        versione_inutili=versione_inutili,
    )

    conti_cerca: dict[str, Any] = {}
    if cerca:

        def _testo(cid: str) -> list[S.Battuta]:
            return giro.testo_lettore(cid)



        try:
            prende_segni = "segni" in inspect.signature(C.aggiorna).parameters
        except (TypeError, ValueError):
            prende_segni = False
        kw = {"segni": segni_cerca} if prende_segni else {}
        conti_cerca = C.aggiorna(catture_cerca, _testo, radice=radice, **kw)
    return {
        "ok": True,
        "gia_in_corso": False,
        "catture": n_catture,
        "conversazioni": n_conv,
        "gemelli_letti": n_gem,
        "trovati_nuovi": trovati_gem + trovati + copie,
        "prove_fatte": fatte,
        "smentiti_nuovi": giro.smentiti_nuovi,
        "terne_fatte": giro.terne_fatte,
        "cerca": conti_cerca,
        "errori": giro.errori,
        "secondi": round(time.monotonic() - t0, 3),
        "memo_sistema": memo_sistema,
    }


def _segni_per_cerca(
    con: sqlite3.Connection, ruolo_testo: dict[str, str]
) -> dict[str, dict[str, Any]]:
    ""


    R = _modulo_opzionale("au_ruoli")
    interi = tuple(getattr(R, "SEGNI_DOPO", ())) if R is not None else ()
    colonne = {r[1] for r in con.execute("PRAGMA table_info(catture)")}
    fuori: dict[str, dict[str, Any]] = {}
    if not {"segno_testo", "segni_testo"} <= colonne:
        return {cid: {"ruolo_testo": r} for cid, r in ruolo_testo.items()}
    for cid, segno, segni in con.execute(
        "SELECT id, segno_testo, segni_testo FROM catture WHERE stato = 'presente'"
    ):
        try:
            d = json.loads(segni or "{}")
        except ValueError:
            d = {}
        fuori[cid] = {
            "segno": segno or "",
            "intera": bool(segno) and segno in interi,
            "tratti": (d.get("finestre") or []) if segno == "in_parte" else [],
            "ruolo_testo": ruolo_testo.get(cid, ""),
        }
    return fuori


def _zero_del_grezzo(radice: Path, fonte: str, testo_in: str, inizio_ts: Any) -> float | None:
    ""


    if fonte == "tactiq" and testo_in:
        try:
            d = json.loads((radice / testo_in).read_text(encoding="utf-8"))
            zero = float(d.get("created") or 0) / 1000 if isinstance(d, dict) else 0.0
            if zero:
                return zero
        except (OSError, ValueError, TypeError):
            pass
    try:
        return float(inizio_ts) if inizio_ts is not None else None
    except (TypeError, ValueError):
        return None


def _tratti_del_segno(segni: dict[str, Any]) -> list[list[float]]:
    ""

    tratti = segni.get("tratti")
    if not isinstance(tratti, list):
        tratti = segni.get("finestre") or []
    fuori = []
    for t in tratti:
        try:
            da, a = float(t[0]), float(t[1])
        except (TypeError, ValueError, IndexError):
            continue
        if a > da:
            fuori.append([da, a])
    return fuori


def _segnate(
    con: sqlite3.Connection, ruolo_testo: dict[str, str], radice: Path
) -> list[dict[str, Any]]:
    ""



    colonne = {r[1] for r in con.execute("PRAGMA table_info(catture)")}
    if not {"segno_testo", "segni_testo"} <= colonne:
        return []
    fuori: list[dict[str, Any]] = []
    cur = con.cursor()
    cur.row_factory = None
    for cid, fonte, chiave_g, record_kb, testo_in, conv, inizio_ts, segno, segni in cur.execute(
        "SELECT id, fonte, chiave_gemelli, record_kb, testo_in, conversazione, inizio_ts, segno_testo, segni_testo "
        "FROM catture WHERE stato = 'presente' AND segno_testo IS NOT NULL AND segno_testo != '' ORDER BY id"
    ):
        try:
            d = json.loads(segni or "{}")
        except ValueError:
            d = {}
        tratti = _tratti_del_segno(d if isinstance(d, dict) else {}) if segno == "in_parte" else []
        zero = (
            _zero_del_grezzo(radice, str(fonte or ""), str(testo_in or ""), inizio_ts)
            if tratti
            else None
        )
        fuori.append(
            {
                "id": cid,
                "fonte": fonte or "",
                "chiave_catena": (chiave_g if fonte == "tactiq" else record_kb) or "",
                "testo_in": testo_in or "",
                "registrazione": conv or "",
                "segno": segno,
                "ruolo_testo": ruolo_testo.get(cid, ""),
                "tratti": tratti,
                "zero_s": zero,
                "tratti_ora": [[round(zero + a, 3), round(zero + b, 3)] for a, b in tratti]
                if zero is not None
                else [],
            }
        )
    return fuori


def _inutili(con: sqlite3.Connection, giro: Any) -> tuple[list[dict[str, Any]], int]:
    ""






    IN = _modulo_opzionale("au_inutili")
    if IN is None or not callable(getattr(IN, "inutili", None)):
        return [], 0
    versione = int(getattr(IN, "VERSIONE", 0) or 0)
    try:
        col_testo = len(inspect.signature(IN.inutili).parameters) >= 2
    except (TypeError, ValueError):
        col_testo = False
    fonti = set(getattr(IN, "FONTI_TESTO_DELLA_CATENA", ()) or ())
    cur = con.cursor()
    cur.row_factory = sqlite3.Row
    catture: list[Any] = []
    righe: dict[str, dict[str, Any]] = {}
    for r in cur.execute("SELECT * FROM catture WHERE stato = 'presente' ORDER BY id"):
        d = dict(r)
        if fonti and d.get("fonte") not in fonti:
            continue
        try:
            catture.append(_da_riga(S.Cattura, d))

        except Exception:  # noqa: BLE001
            continue
        righe[d["id"]] = d

    def _coppie():
        for c in catture:
            try:
                battute = giro.testo_lettore(c.id)

            except Exception:  # noqa: BLE001
                continue
            yield c, battute

    try:
        motivi = (
            IN.inutili(catture, giro.testo_lettore) if col_testo else IN.inutili(list(_coppie()))
        ) or {}

    except Exception as e:  # noqa: BLE001
        giro.errori.append(f"au_inutili: {type(e).__name__}")
        return [], versione
    fuori = []
    for cid in sorted(motivi):
        d = righe.get(cid)
        if d is None or not motivi[cid]:
            continue
        fonte = d.get("fonte") or ""
        fuori.append(
            {
                "id": cid,
                "fonte": fonte,
                "chiave_catena": (
                    d.get("chiave_gemelli") if fonte == "tactiq" else d.get("record_kb")
                )
                or "",
                "testo_in": d.get("testo_in") or "",
                "registrazione": d.get("conversazione") or "",
                "motivo": str(motivi[cid]),
            }
        )
    return fuori, versione




VERSIONE_SCELTE = 2


def _scrivi_scelte(
    radice: Path,
    scelte: list[dict[str, Any]],
    riga_giro: dict[str, Any],
    *,
    segnate: list[dict[str, Any]] | None = None,
    inutili: list[dict[str, Any]] | None = None,
    versione_inutili: int = 0,
) -> None:
    ""






    p = S.percorso("scelte", radice)
    d = {
        "versione": VERSIONE_SCELTE,
        "giro": riga_giro.get("fine") or _adesso(),
        "versione_ruoli": riga_giro.get("versione_ruoli") or 0,
        "versione_segni": riga_giro.get("versione_segni") or 0,
        "registrazioni": sorted(scelte, key=lambda r: r["id"]),
        "segnate": sorted(segnate or [], key=lambda r: r["id"]),
        "inutili": sorted(inutili or [], key=lambda r: r["id"]),
        "versione_inutili": int(versione_inutili or 0),
    }
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        return


def _memo_sistema(radice: Path) -> dict[str, Any]:
    ""
    try:
        m = importlib.import_module("audio.au_memo_sistema")
        return m.copia(radice)

    except Exception as e:  # noqa: BLE001
        return {"ok": False, "letta": False, "perche": "errore", "errori": [type(e).__name__],
                "frase": "The Voice Memos copy stopped on an error, the round goes on."}




ASPETTA_PERSONA = F("aspetta una persona:", "waiting for a person:")


def riga_memo_senza_accesso(memo: dict[str, Any] | None, radice: Path | None = None) -> str | None:
    ""



    if not isinstance(memo, dict) or memo.get("perche") != "permesso":
        return None
    try:
        m = importlib.import_module("audio.au_memo_sistema")
        nel_dato = sum(
            1
            for v in m.leggi_elenco(radice or S.radice_dato()).values()
            if v.get("nella_app", True)
        )

    except Exception:  # noqa: BLE001
        nel_dato = 0
    frase = F(
        "i Memo Vocali della app non si copiano senza l'accesso completo al disco: quelli registrati dopo l'ultima copia "
        "restano fuori dal dato e senza testo (da qui non si contano; nel dato ce ne sono {n}). Si copiano con `{c}` da "
        "un terminale che ha l'accesso completo al disco",
        "the Voice Memos of the app are not copied without Full Disk Access: the ones recorded after the last copy stay "
        "out of the data and without text (they cannot be counted from here; the data has {n}). They are copied with "
        "`{c}` from a terminal with Full Disk Access",
    ).format(n=nel_dato, c="uv run python tools/audio/au_memo_sistema.py")
    return f"{ASPETTA_PERSONA} {frase}"


def stato(radice: Path | None = None) -> dict[str, Any]:
    ""
    radice = radice or S.radice_dato()
    p = S.percorso("indice", radice)
    fuori: dict[str, Any] = {"c_e": p.exists(), "in_corso": giro_in_corso(radice), "giro": None}
    if p.exists():
        try:
            con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
            con.row_factory = sqlite3.Row
            r = con.execute("SELECT * FROM giro ORDER BY fine DESC LIMIT 1").fetchone()
            fuori["giro"] = dict(r) if r else None
            con.close()
        except sqlite3.Error as e:
            fuori["errore"] = repr(e)
    r = rifiutato(radice)
    if r is not None:
        fuori["rifiutato"] = r
    return fuori


class _PostoDelPadre:
    ""

    def release(self) -> None:
        return None


def posto(padre: bool = False) -> Any | None:
    ""








    from sbk_resources import SEG_OK, Lease, posto_del_padre, pressure, total_ram_bytes

    serve = max(0.01, PICCO_GIRO * 1.25 / total_ram_bytes())
    if padre:
        gia = posto_del_padre()
        if gia >= serve:
            return _PostoDelPadre()
        serve = max(0.01, serve - gia)
    lz = Lease("au-indice", need_frac=serve)
    if lz.acquire():
        return lz
    if pressure().seg_ratio < SEG_OK:
        lz.registra(lz.need_frac)
        return lz
    return None


def scrivi_rifiuto(radice: Path | None = None, perche: str = "nessun_posto") -> dict[str, Any]:
    ""


    radice = radice or S.radice_dato()
    d: dict[str, Any] = {"quando": _adesso(), "perche": perche, "pid": os.getpid()}
    try:
        from sbk_resources import SEG_OK, pressure

        d["pressione"] = round(float(pressure().seg_ratio), 3)
        d["soglia"] = round(float(SEG_OK), 3)

    except Exception:  # noqa: BLE001
        pass
    p = S.percorso("indice_rifiutato", radice)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        return d
    return d


def rifiutato(radice: Path | None = None) -> dict[str, Any] | None:
    ""
    try:
        d = json.loads(S.percorso("indice_rifiutato", radice).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "The index of the Recordings area: every capture from every tool, grouped into recordings.",
        )
    )
    ap.add_argument(
        "--tutto",
        action="store_true",
        help="the whole round (it is also the behavior without options)",
    )
    ap.add_argument("--stato", action="store_true", help="the last round and whether a round is running")
    ap.add_argument("--senza-abbinatore", action="store_true", help="does not try the shared speech")
    ap.add_argument(
        "--senza-cerca", action="store_true", help="does not update the search in the transcripts"
    )
    ap.add_argument(
        "--senza-extra", action="store_true", help="no library, Drive or outside counts"
    )
    ap.add_argument(
        "--senza-memo", action="store_true", help="does not copy the memos of the Voice Memos app"
    )
    ap.add_argument(
        "--dalla-catena",
        action="store_true",
        help="launched by a stage of the chain: with no room in memory or with another run in progress it exits 0 and says "
        "“postponed to the next run”",
    )
    a = ap.parse_args(argv)
    if a.stato:
        print(json.dumps(stato(), ensure_ascii=False, indent=1))
        return 0

    lz = posto(padre=a.dalla_catena)
    if lz is None:
        traccia = scrivi_rifiuto()
        print(
            json.dumps(
                {"ok": False, "occupato": True, "perche": "nessun_posto", "traccia": traccia}
            )
        )




        if a.dalla_catena:
            print(RIMANDATO, F("indice della zona Audio (memoria)", "Audio area index (memory)"))
            return 0
        print(
            F(
                "non c'è posto in memoria per il giro dell'indice adesso: si rilancia più tardi",
                "no room in memory for the index run now: it runs again later",
            ),
            file=sys.stderr,
        )
        return EXIT_BUSY
    try:
        esito = costruisci(
            abbinatore=not a.senza_abbinatore,
            cerca=not a.senza_cerca,
            extra=not a.senza_extra,
            memo=not a.senza_memo,
        )
    finally:
        lz.release()
    print(json.dumps(esito, ensure_ascii=False))
    if a.dalla_catena and (riga := riga_memo_senza_accesso(esito.get("memo_sistema"))):
        print(riga)
    if esito.get("gia_in_corso"):


        if a.dalla_catena:
            print(RIMANDATO, F("indice della zona Audio (un altro giro è in corso)",
                               "Audio area index (another run is in progress)"))
        else:
            print(
                F(
                    "un altro giro dell'indice è in corso: questo non ha costruito niente",
                    "another index run is in progress: this one built nothing",
                ),
                file=sys.stderr,
            )
        return 0
    return 0 if esito.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())

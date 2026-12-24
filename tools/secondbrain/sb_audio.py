#!/usr/bin/env python3
""












































from __future__ import annotations

import datetime
import fcntl
import importlib
import importlib.util
import inspect
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

QUI = Path(__file__).resolve().parent
TOOLS = QUI.parent
for _p in (str(QUI), str(TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dati_propri  # noqa: E402
import sb_audio_testi as T  # noqa: E402


import sb_forma  # noqa: E402
from audio import au_scheda as S  # noqa: E402
from sb_lingua import F, L  # noqa: E402


VERSIONE_RISPOSTA = 1

VISTE_AUDIO = ("tutte", "voci", "strumenti")

VISTE = (
    ("tutte", "audio", "tutte"),
    ("modello", "plaud", "chi_parla"),
    ("domande", "plaud", "domande"),
    ("voci", "audio", "voci"),
    ("strumenti", "audio", "strumenti"),
    ("lavoro", "plaud", "lavoro"),
)

QUANTE = 50
QUANTE_MAX = 500

GRADI_CERTI = ("da_te", "letto_sicuro", "piattaforma")

ORDINE_SEGNO = ("domande_aperte", "voci_senza_nome", "forse_la_stessa", "senza_data")


_JSON = {
    "presenti",
    "plaud",
    "segni",
    "fonti",
    "da_vedere",
    "episodi_kb",
    "prova",
    "voci",
    "conti",
    "sa_dare",
    "manca",
    "catture",
    "persone",
    "candidati",
    "anche_in",
    "dati",
    "errors",
    "saltate",
    "errori",

    "testo_pezzi",
    "ruoli_da_confermare",
    "allineamenti",
    "righe_tempo",
    "segni_testo",
    "visto_da",

    "nomi_righe",
}

_JSON_DIZ = {"plaud", "prova", "conti", "sa_dare", "dati", "segni_testo"}


OWNER = (dati_propri.carica("sb_plaud", "OWNER", "") or "").strip().lower()


class Errore(Exception):
    ""

    def __init__(self, chiave: str, **dettagli: Any) -> None:
        super().__init__(chiave)
        self.chiave = chiave
        self.dettagli = dettagli





def _p(chiave: str, it: str, en: str, **kw: Any) -> str:
    ""



    if "strumento" in kw and "fonte" not in kw:
        kw["fonte"] = kw["strumento"]
    elif "fonte" in kw and "strumento" not in kw:
        kw["strumento"] = kw["fonte"]
    if chiave in T.TESTI:
        return T.t(chiave, **kw)
    return L(it, en).format_map(T._Mancanti(kw))


def _conta_p(chiave: str, n: int, it: str, en: str, it_uno: str, en_uno: str, **kw: Any) -> str:
    ""
    if "strumento" in kw and "fonte" not in kw:
        kw["fonte"] = kw["strumento"]
    if chiave in T.TESTI:
        return T.conta(chiave, n, **kw)
    if n == 1:
        return L(it_uno, en_uno).format_map(T._Mancanti(kw))
    return L(it, en).format_map(T._Mancanti({"n": sb_forma.numero(n), **kw}))


def _parola_fonte(fonte: str, canale: str = "") -> str:
    chiave = T.chiave_fonte(fonte, canale or None)
    return T.t(chiave) if chiave else fonte


def _dove_si_apre(fonte: str, canale: str = "") -> str:
    ""


    if fonte == "gdrive":
        return _p("fonte_google_drive", "Google Drive", "Google Drive")
    return _parola_fonte(fonte, canale)



_CANALI_NEL_DATO: dict[str, set[str]] | None = None


def _account(fonte: str, spazio: str = "") -> str:
    ""



    fonte, spazio = fonte or "", spazio or ""
    if "-" in fonte and not spazio:
        fonte, spazio = fonte.split("-", 1)[0], fonte
    if not spazio.startswith(f"{fonte}-"):
        return ""
    if _CANALI_NEL_DATO is not None and len(_CANALI_NEL_DATO.get(fonte) or ()) < 2:
        return ""

    nome = _nome_spazio(spazio) if fonte == "attio" else ""
    if nome:
        return nome
    acc = spazio[len(fonte) + 1 :]
    return acc[:1].upper() + acc[1:]


def _spazi_attio() -> list[Any]:
    ""

    global _SPAZI_LETTI
    try:
        from attio import at_spazi

        f = at_spazi.file_elenco()
        chiave = (str(f), f.stat().st_mtime)
        if _SPAZI_LETTI is None or _SPAZI_LETTI[0] != chiave:
            _SPAZI_LETTI = (chiave, list(at_spazi.spazi(f)))
        return list(_SPAZI_LETTI[1])

    except Exception:  # noqa: BLE001
        return []



_SPAZI_LETTI: tuple[tuple[str, float], list[Any]] | None = None


def _nome_spazio(canale: str) -> str:
    ""
    return next((s.nome_a_vista for s in _spazi_attio() if s.cartella == canale), "")


def _fonte(fonte: str, canale: str = "", spazio: str = "") -> dict:
    ""

    if fonte == "email" and (canale or spazio):


        nome = _nome_servizio(canale or spazio)
        if nome:
            return {"fonte": fonte, "canale": canale or spazio,
                    "parola": _p("fonte_per_posta", "{fonte}, per posta", "{fonte}, by email", fonte=nome)}
    parola = _parola_fonte(fonte, canale)
    acc = _account(fonte, spazio)
    if acc:

        return {"fonte": fonte, "canale": canale or "", "account": acc,
                "parola": _p("fonte_account", "{fonte}, {account}", "{fonte}, {account}", fonte=parola, account=acc)}
    return {"fonte": fonte, "canale": canale or "", "parola": parola}


def _parola_tipo(tipo: str, grado: str = "") -> str:
    chiave = T.TIPI.get(tipo) or {"di_persona": "tipo_di_persona"}.get(tipo) or "tipo_non_si_sa"
    p = T.t(chiave)
    return T.t("tipo_forse", tipo=p) if grado == "letto_forse" and tipo != "non_so" else p


def _parola_grado(grado: str, piattaforma: str = "") -> str:
    chiave = T.GRADI.get(grado)
    if not chiave:
        return ""
    return T.t(chiave, piattaforma=piattaforma) if grado == "piattaforma" else T.t(chiave)


def _stato_fonte_vista(c: dict) -> str:
    ""



    sf = c.get("stato_fonte") or "trascritta"
    if (
        (c.get("fonte") or S.fonte_di(c.get("id") or "")) == "voicememos"
        and c.get("audio") == "nella_fonte"
        and sf == "non_ancora_letta"
    ):
        return "audio_nella_app"
    return sf


def _parola_stato_cattura(stato_fonte: str, stato: str = "presente", fonte: str = "") -> str:
    if stato == "sparita":
        return T.t("cattura_sparita", fonte=fonte)
    chiave = T.STATI_CATTURA.get(stato_fonte) or {"non_ancora_letta": "cattura_arrivata"}.get(
        stato_fonte
    )
    return T.t(chiave) if chiave else ""


def _parola_stato_chiamata(c: dict, fonte: str, fonte_parola: str) -> str:
    ""


    if (c.get("stato") or "presente") == "sparita" or fonte == "plaud":
        return ""
    sf = c.get("stato_fonte") or ""
    if (c.get("testo_fatto_da") or "") == "zona" and sf == "trascritta":
        return T.t("cattura_trascritta_sul_mac")
    if fonte == "attio" and sf in ("vuota", "fallita"):
        return T.t("cattura_senza_testo_da", fonte=fonte_parola)
    if sf == "fallita" and fonte_parola:
        return T.t("cattura_fallita_da", fonte=fonte_parola)
    return ""


def _parola_segno(segno: str, n: int = 0) -> str:
    ""

    chiave = (getattr(T, "DA_VEDERE", None) or {}).get(segno)
    if chiave and chiave in T.TESTI:
        return T.conta(chiave, max(1, n)) if chiave.endswith("_n") else T.t(chiave)
    return T.t("segno_forse_stessa") if segno == "forse_la_stessa" else ""


def _parola_stato_nomi(stato: str) -> str:
    chiave = T.STATI_NOMI.get(stato or "")
    return T.t(chiave) if chiave else ""





def _dt(iso: str) -> datetime.datetime | None:
    ""



    if not iso:
        return None
    try:
        return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None


def _dt_locale(iso: str) -> datetime.datetime | None:
    ""

    d = _dt(iso)
    return d.astimezone() if (d is not None and d.tzinfo) else d


def _oggi(oggi: datetime.date | None, d: datetime.datetime | None = None) -> datetime.date:
    ""

    if oggi:
        return oggi
    if d is not None and d.tzinfo is not None:
        return datetime.datetime.now(d.tzinfo).date()
    return datetime.date.today()





FUSO_CON_NOME = None


def _scarto(d: datetime.datetime) -> str:
    ""
    o = d.utcoffset()
    if o is None:
        return ""
    minuti = int(o.total_seconds() // 60)
    segno = "+" if minuti >= 0 else "-"
    h, m = divmod(abs(minuti), 60)
    return f"{segno}{h:02d}:{m:02d}"


def _fuso_diverso(d: datetime.datetime | None) -> bool:
    ""
    if d is None or d.tzinfo is None:
        return False
    return d.utcoffset() != datetime.datetime.now().astimezone().utcoffset()


def _parola_fuso(d: datetime.datetime | None) -> str:
    ""

    if not _fuso_diverso(d):
        return ""
    assert d is not None

    if FUSO_CON_NOME:
        zona, chiave, it, en = FUSO_CON_NOME
        try:
            from zoneinfo import ZoneInfo

            if d.astimezone(ZoneInfo(zona)).utcoffset() == d.utcoffset():
                return _p(chiave, it, en)

        except Exception:  # noqa: BLE001
            pass
    return _p("fuso_utc", "ora UTC{scarto}", "UTC{scarto} time", scarto=_scarto(d))


def _ora_giorno(iso: str) -> dict:
    ""

    d = _dt(iso)
    if d is None:
        return {"ora": "", "giorno": "", "fuso": ""}
    return {"ora": _ora(d), "giorno": d.date().isoformat(), "fuso": _scarto(d)}


def _ora(d: datetime.datetime) -> str:
    ""
    return f"{d.hour:02d}:{d.minute:02d}"


def _quando(iso: str, oggi: datetime.date | None = None) -> str:
    ""
    d = _dt(iso)
    if d is None:
        return ""
    o = _oggi(oggi, d)
    if d.date() == o:
        return _p("quando_oggi", "oggi alle {ora}", "today at {ora}", ora=_ora(d))
    if d.date() == o - datetime.timedelta(days=1):
        return _p("quando_ieri", "ieri alle {ora}", "yesterday at {ora}", ora=_ora(d))
    giorno = sb_forma.data(d.date(), anno=d.year != o.year)
    return _p("quando_giorno", "{data} alle {ora}", "{data} at {ora}", data=giorno, ora=_ora(d))


def _quando_corto(iso: str, oggi: datetime.date | None = None) -> str:
    ""
    d = _dt(iso)
    if d is None:
        return ""
    o = _oggi(oggi, d)
    if d.date() == o:
        return _p("quando_oggi_corto", "oggi", "today")
    if d.date() == o - datetime.timedelta(days=1):
        return _p("quando_ieri_corto", "ieri", "yesterday")
    return _p(
        "quando_il", "il {data}", "on {data}", data=sb_forma.data(d.date(), anno=d.year != o.year)
    )


def _gruppo(iso: str, oggi: datetime.date | None = None) -> str:
    ""

    d = _dt(iso)
    if d is None:
        return _p("gruppo_senza_data", "Senza data", "No date")
    o = _oggi(oggi, d)
    giorno = T.giorno_lungo(d.date(), anno=d.year != o.year)
    if d.date() == o:
        testa = T.t("gruppo_oggi_data", data=giorno)
    elif d.date() == o - datetime.timedelta(days=1):
        testa = T.t("gruppo_ieri_data", data=giorno)
    else:
        testa = _p("gruppo_giorno", "{data}", "{data}", data=giorno[:1].upper() + giorno[1:])

    fuso = _parola_fuso(d)
    return f"{testa} · {fuso}" if fuso else testa


def _debole(inizio_da: str) -> bool:
    ""
    return (inizio_da or "") in S.INIZIO_DEBOLE


def _quando_debole(iso: str) -> str:
    ""
    d = _dt(iso)
    if d is None:
        return ""
    return T.t(
        "file_data_dal_file",
        data=sb_forma.data(d.date(), anno=d.year != datetime.date.today().year),
        ora=_ora(d),
    )


def _durata(secondi: float | None) -> str:
    ""
    return T.durata(secondi)





def radice() -> Path:
    return S.radice_dato()


def _versione_costruttore() -> int | None:
    ""

    try:
        testo = (TOOLS / "audio" / "au-indice.py").read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"^VERSIONE_SCHEMA\s*=\s*(\d+)", testo, re.M)
    return int(m.group(1)) if m else None


def _schemi_leggibili() -> set[str]:
    ""



    attesa = _versione_costruttore()
    if attesa is None:
        return set()
    try:
        testo = (TOOLS / "audio" / "au-indice.py").read_text(encoding="utf-8")
    except OSError:
        return {str(attesa)}
    m = re.search(r"^SCHEMI_LEGGIBILI\s*=\s*\(([\d,\s]*)\)", testo, re.M)
    leggibili = {x.strip() for x in (m.group(1).split(",") if m else []) if x.strip()}
    return leggibili | {str(attesa)}


def _apri_indice() -> sqlite3.Connection | None:
    ""


    p = S.percorso("indice")
    if not p.exists():
        return None
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        tabelle = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "meta" in tabelle:
            r = con.execute("SELECT valore FROM meta WHERE chiave = 'versione_schema'").fetchone()
            leggibili = _schemi_leggibili()
            if leggibili and r is not None and str(r[0]) not in leggibili:
                con.close()
                return None
    except sqlite3.DatabaseError:
        return None
    return con


def _decodifica(riga: sqlite3.Row | dict) -> dict:
    out = dict(riga)
    for k, v in out.items():
        if k in _JSON and isinstance(v, str):
            try:
                out[k] = json.loads(v) if v else ({} if k in _JSON_DIZ else [])
            except ValueError:
                out[k] = {} if k in _JSON_DIZ else []
    for k in (
        "voci_separate",
        "titolo_da_owner",
        "episodio_esiste",
        "passa",
        "ok",
        "degraded",
        "di_altri",
        "segnato",
    ):
        if k in out and isinstance(out[k], int) and not isinstance(out[k], bool):
            out[k] = bool(out[k])
    return out


def _strumento(fonte: str, canale: str = "") -> tuple[str, str]:
    ""



    fonte = "attio" if (fonte or "").startswith("attio-") else (fonte or "")
    return (fonte, (canale or "") if fonte == "gdrive" else "")



_SQL_STRUMENTO = (
    "(CASE WHEN c.fonte LIKE 'attio-%' THEN 'attio' ELSE c.fonte END) || '|' || "
    "(CASE WHEN c.fonte = 'gdrive' THEN COALESCE(c.canale,'') ELSE '' END)"
)


def _lavoro_plaud() -> dict | None:
    ""
    p = (
        S.percorso("plaud_lavoro")
        if "plaud_lavoro" in S.RELATIVI
        else S.percorso("plaud_quadro_dir") / "lavoro.json"
    )
    try:
        w = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return w if isinstance(w, dict) else None


def _nomi_plaud(su_indice: int, con_nomi_indice: int) -> dict:
    ""



    w = _lavoro_plaud()
    if w is not None and isinstance(w.get("totali"), dict):
        t = w["totali"]
        chiuse = w.get("chiuse")
        chiuse = chiuse if isinstance(chiuse, int) else len(w.get("chiuse_ids") or [])
        lette = (t.get("letta") or 0) + (t.get("confermata") or 0)
        su = (
            chiuse
            + max(0, lette - chiuse)
            + (t.get("nomi su Plaud") or 0)
            + (t.get("in parte") or 0)
            + (t.get("da fare") or 0)
            + (t.get("vuota") or 0)
        )
        return {"su": su, "con_nomi": chiuse, "da_finire": max(0, lette - chiuse), "da": "lavoro"}
    return {"su": su_indice, "con_nomi": con_nomi_indice, "da": "indice"}


class Indice:
    ""




    def __init__(self, con: sqlite3.Connection) -> None:
        self.con = con
        self.tabelle = {
            r[0]
            for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")
        }
        self._colonne: dict[str, set[str]] = {}
        global _CANALI_NEL_DATO
        if "catture" in self.tabelle:
            canali: dict[str, set[str]] = {}
            try:
                for f, c in con.execute("SELECT DISTINCT fonte, COALESCE(canale,'') FROM catture"):
                    canali.setdefault(f or "", set()).add(c)
            except sqlite3.DatabaseError:
                canali = {}
            _CANALI_NEL_DATO = canali

    def colonne(self, tabella: str) -> set[str]:
        if tabella not in self._colonne:
            self._colonne[tabella] = (
                {r[1] for r in self.con.execute(f"PRAGMA table_info({tabella})")}
                if tabella in self.tabelle
                else set()
            )
        return self._colonne[tabella]

    def righe(self, sql: str, args: tuple | list = ()) -> list[dict]:
        return [_decodifica(r) for r in self.con.execute(sql, tuple(args))]

    def una(self, sql: str, args: tuple | list = ()) -> dict | None:
        r = self.con.execute(sql, tuple(args)).fetchone()
        return _decodifica(r) if r is not None else None

    def giro(self) -> dict:
        if "giro" not in self.tabelle:
            return {}
        ordine = "fine" if "fine" in self.colonne("giro") else "rowid"
        return self.una(f"SELECT * FROM giro ORDER BY {ordine} DESC LIMIT 1") or {}



    def sql_altra_lingua(self) -> str:
        ""


        if "segno_testo" not in self.colonne("catture") or "testo_da" not in self.colonne(
            "conversazioni"
        ):
            return "0"
        pezzi = (
            "EXISTS (SELECT 1 FROM pezzi pz WHERE pz.conversazione = v.id AND pz.segnato = 1) OR "
            if "pezzi" in self.tabelle
            else ""
        )
        return (
            f"({pezzi}EXISTS (SELECT 1 FROM catture ct WHERE ct.id = v.testo_da "
            "AND COALESCE(ct.segno_testo,'') != ''))"
        )

    def sql_senza_parlato(self, quale: str) -> str:
        ""




        senza = "('solo_riassunto','solo_avviso','solo_appunti','solo_chat')"
        membri = (
            "SELECT 1 FROM membri m JOIN catture c ON c.id = m.cattura WHERE m.conversazione = v.id"
        )
        if quale == "parlato":
            return f"EXISTS ({membri} AND COALESCE(c.stato_fonte,'') NOT IN {senza})"
        if quale == "tutti":
            return f"(NOT EXISTS ({membri} AND COALESCE(c.stato_fonte,'') NOT IN {senza}) AND EXISTS ({membri}))"
        insieme = {
            "riassunto": (
                "('solo_riassunto','solo_avviso','solo_appunti','solo_chat')",
                "solo_riassunto",
            ),
            "avviso": ("('solo_avviso')", "solo_avviso"),
        }.get(quale)
        if insieme is None:
            return "0"
        ammessi, almeno = insieme
        membri = (
            "SELECT 1 FROM membri m JOIN catture c ON c.id = m.cattura WHERE m.conversazione = v.id"
        )
        return (
            f"(NOT EXISTS ({membri} AND COALESCE(c.stato_fonte,'') NOT IN {ammessi}) "
            f"AND EXISTS ({membri} AND c.stato_fonte = '{almeno}'))"
        )

    def _filtri(self, f: dict) -> tuple[str, list]:
        dove, args = [], []
        if f.get("con_te") and "con_te" in self.colonne("conversazioni"):

            dove.append("COALESCE(v.con_te,'') = ?")
            args.append(f["con_te"])
        if f.get("segno_testo"):
            dove.append(self.sql_altra_lingua())
        if f.get("senza_parlato"):
            dove.append(self.sql_senza_parlato(str(f["senza_parlato"])))
        if f.get("fonte"):
            q = "SELECT 1 FROM membri m JOIN catture c ON c.id = m.cattura WHERE m.conversazione = v.id AND c.fonte = ?"
            args.append(f["fonte"])
            if f.get("canale"):
                q += " AND c.canale = ?"
                args.append(f["canale"])
            dove.append(f"EXISTS ({q})")
        if f.get("tipo"):
            dove.append("v.tipo = ?")
            args.append(f["tipo"])
        if f.get("stato_nomi"):
            dove.append("v.stato_nomi = ?")
            args.append(f["stato_nomi"])
        if f.get("da_vedere"):
            dove.append("v.da_vedere LIKE ?")
            args.append(f'%"{f["da_vedere"]}"%')
        if f.get("persona"):

            dove.append(
                "EXISTS (SELECT 1 FROM persone p WHERE p.conversazione = v.id AND (p.persona_id = ? OR p.chiave = ?))"
            )
            args.extend([f["persona"], f["persona"]])
        if f.get("piu_strumenti"):

            dove.append(
                f"(SELECT COUNT(DISTINCT {_SQL_STRUMENTO}) FROM membri m JOIN catture c ON c.id = m.cattura "
                "WHERE m.conversazione = v.id) > 1"
            )
        if f.get("ids") is not None:
            ids = list(f["ids"])
            if not ids:
                dove.append("0")
            else:
                dove.append(f"v.id IN ({','.join('?' * len(ids))})")
                args.extend(ids)
        return (" AND ".join(dove) or "1"), args

    def conversazioni(
        self, f: dict, prima_di: str = "", quante: int = QUANTE
    ) -> tuple[list[dict], int]:
        ""


        dove, args = self._filtri(f)
        totale = self.con.execute(
            f"SELECT COUNT(*) FROM conversazioni v WHERE {dove}", args
        ).fetchone()[0]
        ts = "COALESCE(v.inizio_ts, 0)" if "inizio_ts" in self.colonne("conversazioni") else "0"

        deboli = ",".join(f"'{x}'" for x in S.INIZIO_DEBOLE if x.replace("_", "").isalnum())
        senza = "(v.inizio_ts IS NULL)" if ts != "0" else "1"
        if ts != "0" and deboli and "inizio_da" in self.colonne("conversazioni"):
            senza = f"(v.inizio_ts IS NULL OR COALESCE(v.inizio_da,'') IN ({deboli}))"
        pag, pargs = "1", []
        if prima_di:
            quando, _, cid = prima_di.partition("|")
            try:
                q = float(quando) if quando else None
            except ValueError:
                q = None
            if q is None:
                pag, pargs = f"({senza} AND v.id < ?)", [cid]
            else:
                pag, pargs = f"({senza} OR ({ts} < ? OR ({ts} = ? AND v.id < ?)))", [q, q, cid]

        righe = self.righe(
            f"SELECT v.* FROM conversazioni v WHERE {dove} AND {pag} "
            f"ORDER BY {senza} ASC, CASE WHEN {senza} THEN 0 ELSE {ts} END DESC, v.id DESC LIMIT ?",
            [*args, *pargs, quante + 1],
        )
        return righe, totale

    def conversazione(self, cid: str) -> dict | None:
        return self.una("SELECT * FROM conversazioni WHERE id = ?", (cid,))

    def conversazione_di(self, cattura_id: str) -> str | None:
        sql = (
            "SELECT conversazione FROM catture WHERE id = ?"
            if "conversazione" in self.colonne("catture")
            else "SELECT conversazione FROM membri WHERE cattura = ?"
        )
        r = self.con.execute(sql, (cattura_id,)).fetchone()
        return r[0] if r and r[0] else None

    def conversazioni_di(self, cattura_ids: list[str]) -> dict[str, str]:
        ""
        out: dict[str, str] = {}
        ids = list(dict.fromkeys(cattura_ids))
        col = "catture" if "conversazione" in self.colonne("catture") else "membri"
        chiave = "id" if col == "catture" else "cattura"
        for i in range(0, len(ids), 500):
            pezzo = ids[i : i + 500]
            for cid, conv in self.con.execute(
                f"SELECT {chiave}, conversazione FROM {col} WHERE {chiave} IN ({','.join('?' * len(pezzo))})",
                pezzo,
            ):
                if conv:
                    out[cid] = conv
        return out

    def cattura_di_episodio(self, episodio: str) -> str | None:
        if "episodio_kb" not in self.colonne("catture"):
            return None
        r = self.con.execute(
            "SELECT id FROM catture WHERE episodio_kb = ? LIMIT 1", (episodio,)
        ).fetchone()
        return r[0] if r else None

    def membri(self, conv_ids: list[str]) -> list[dict]:
        if not conv_ids:
            return []
        return self.righe(
            f"SELECT * FROM membri WHERE conversazione IN ({','.join('?' * len(conv_ids))})",
            conv_ids,
        )

    def catture(self, ids: list[str]) -> dict[str, dict]:
        if not ids:
            return {}
        return {
            r["id"]: r
            for r in self.righe(
                f"SELECT * FROM catture WHERE id IN ({','.join('?' * len(ids))})", ids
            )
        }

    def voci(self, cattura_ids: list[str]) -> list[dict]:
        if not cattura_ids or "voci" not in self.tabelle:
            return []
        return self.righe(
            f"SELECT * FROM voci WHERE cattura_id IN ({','.join('?' * len(cattura_ids))})",
            cattura_ids,
        )

    def persone(self, conv_ids: list[str]) -> list[dict]:
        if not conv_ids or "persone" not in self.tabelle:
            return []
        return self.righe(
            f"SELECT * FROM persone WHERE conversazione IN ({','.join('?' * len(conv_ids))})",
            conv_ids,
        )

    def candidati(self, conv_id: str, catture: list[str]) -> list[dict]:
        if "candidati" not in self.tabelle:
            return []
        col = self.colonne("candidati")
        if "conversazione" in col:
            return self.righe("SELECT * FROM candidati WHERE conversazione = ?", (conv_id,))
        if {"a", "b"} <= col and catture:
            segni = ",".join("?" * len(catture))
            righe = self.righe(
                f"SELECT * FROM candidati WHERE a IN ({segni}) OR b IN ({segni})",
                [*catture, *catture],
            )
            for r in righe:
                r["cattura"] = r["b"] if r["a"] in catture else r["a"]
            return righe
        return []

    def anche_in(self, catture: list[str]) -> list[dict]:
        if "anche_in" not in self.tabelle or not catture:
            return []
        return self.righe(
            f"SELECT * FROM anche_in WHERE cattura IN ({','.join('?' * len(catture))})", catture
        )



    def strumenti_per_registrazione(self) -> dict[str, set[tuple[str, str]]]:
        ""

        out: dict[str, set[tuple[str, str]]] = {}
        for conv, fonte, canale in self.con.execute(
            "SELECT m.conversazione, c.fonte, COALESCE(c.canale,'') FROM membri m JOIN catture c ON c.id = m.cattura"
        ):
            out.setdefault(conv, set()).add(_strumento(fonte, canale))
        return out

    def conti(self) -> dict:
        totale = self.con.execute("SELECT COUNT(*) FROM conversazioni").fetchone()[0]
        per_reg = self.strumenti_per_registrazione()


        doppie = sum(1 for s in per_reg.values() if len(s) > 1)
        pezzi = (
            self.con.execute(
                "SELECT COUNT(*) FROM conversazioni WHERE legame = 'pezzi'"
            ).fetchone()[0]
            if "legame" in self.colonne("conversazioni")
            else 0
        )
        per: dict[tuple[str, str], dict] = {}
        for conv, strumenti in per_reg.items():
            for s in strumenti:
                u = per.setdefault(s, {"fonte": s[0], "canale": s[1], "registrazioni": 0, "sole": 0,
                                       "catture": 0, "ultima": "", "legate": 0})
                u["registrazioni"] += (
                    1
                )
                if len(strumenti) == 1:
                    u["sole"] += 1
        deboli = list(S.INIZIO_DEBOLE)
        segni = ",".join("?" * len(deboli))
        for conv, fonte, canale, inizio, inizio_da in self.con.execute(
            "SELECT m.conversazione, c.fonte, COALESCE(c.canale,''), COALESCE(c.inizio,''), COALESCE(c.inizio_da,'') "
            "FROM membri m JOIN catture c ON c.id = m.cattura"
        ):
            u = per.get(_strumento(fonte, canale))
            if u is None:
                continue
            u["catture"] += 1
            if len(per_reg.get(conv) or ()) > 1:
                u["legate"] += 1
            if inizio and inizio_da not in deboli:
                u["ultima"] = max(u["ultima"], inizio)

        ultima = (
            self.con.execute(
                "SELECT MAX(COALESCE(inizio,'')) FROM conversazioni "
                f"WHERE COALESCE(inizio_da,'') NOT IN ({segni})",
                deboli,
            ).fetchone()[0]
            if "inizio_da" in self.colonne("conversazioni")
            else self.con.execute("SELECT MAX(COALESCE(inizio,'')) FROM conversazioni").fetchone()[
                0
            ]
        ) or ""
        plaud = self.con.execute(
            "SELECT COUNT(*), SUM(CASE WHEN v.stato_nomi = 'tutti' THEN 1 ELSE 0 END) FROM conversazioni v WHERE EXISTS "
            "(SELECT 1 FROM membri m JOIN catture c ON c.id = m.cattura WHERE m.conversazione = v.id AND c.fonte = 'plaud')"
        ).fetchone()
        filtri = {
            "tipi": self.righe(
                "SELECT tipo, COUNT(*) AS registrazioni FROM conversazioni GROUP BY tipo ORDER BY registrazioni DESC"
            ),
            "stati_nomi": self.righe(
                "SELECT stato_nomi AS stato, COUNT(*) AS registrazioni FROM conversazioni "
                "WHERE COALESCE(stato_nomi,'') != '' GROUP BY stato_nomi"
            ),
            "forse_la_stessa": self.con.execute(
                "SELECT COUNT(*) FROM conversazioni WHERE da_vedere LIKE '%\"forse_la_stessa\"%'"
            ).fetchone()[0],
            "con_domande": self.con.execute(
                "SELECT COUNT(*) FROM conversazioni WHERE da_vedere LIKE '%\"domande_aperte\"%'"
            ).fetchone()[0],
        }


        filtri["senza_di_te"] = (
            self.con.execute(
                "SELECT COUNT(*) FROM conversazioni WHERE COALESCE(con_te,'') = 'no'"
            ).fetchone()[0]
            if "con_te" in self.colonne("conversazioni")
            else 0
        )
        filtri["con_te_si"] = (
            self.con.execute(
                "SELECT COUNT(*) FROM conversazioni WHERE COALESCE(con_te,'') = 'si'"
            ).fetchone()[0]
            if "con_te" in self.colonne("conversazioni")
            else 0
        )
        filtri["testo_altra_lingua"] = self.con.execute(
            f"SELECT COUNT(*) FROM conversazioni v WHERE {self.sql_altra_lingua()}"
        ).fetchone()[0]
        for quale in ("riassunto", "avviso"):
            filtri[f"solo_{quale}"] = self.con.execute(
                f"SELECT COUNT(*) FROM conversazioni v WHERE {self.sql_senza_parlato(quale)}"
            ).fetchone()[0]

        filtri["senza_parlato"] = self.con.execute(
            f"SELECT COUNT(*) FROM conversazioni v WHERE {self.sql_senza_parlato('tutti')}"
        ).fetchone()[0]
        filtri["col_parlato"] = totale - filtri["senza_parlato"]

        aspettano = self.con.execute(
            "SELECT COUNT(*) FROM catture WHERE fonte IN ('voicememos','porta') AND "
            "(COALESCE(stato_fonte,'') = 'non_ancora_letta' OR COALESCE(tempi,'nessuno') = 'nessuno')"
        ).fetchone()[0]
        return {"totale": totale, "doppie": doppie, "pezzi": pezzi, "per_fonte": list(per.values()), "ultima": ultima,
                "aspettano_testo": aspettano,
                "plaud": _nomi_plaud(plaud[0] or 0, plaud[1] or 0), "filtri": filtri}

    def persone_indice(self, quante: int | None = 200) -> list[dict]:
        ""

        if "persone" not in self.tabelle:
            return []
        limite = "" if quante is None else " LIMIT ?"
        return self.righe(
            "SELECT p.chiave AS chiave, MAX(COALESCE(p.persona_id,'')) AS persona_id, MAX(COALESCE(p.nome,'')) AS nome, "
            "COUNT(DISTINCT p.conversazione) AS registrazioni FROM persone p GROUP BY p.chiave "
            f"ORDER BY registrazioni DESC, nome, chiave{limite}",
            () if quante is None else (quante,),
        )

    def fonti_per_chiave(self) -> dict[str, list[tuple[str, str]]]:
        ""
        if "persone" not in self.tabelle:
            return {}
        out: dict[str, list[tuple[str, str]]] = {}
        for chiave, fonte, canale in self.con.execute(
            "SELECT DISTINCT p.chiave, c.fonte, COALESCE(c.canale,'') FROM persone p "
            "JOIN catture c ON c.conversazione = p.conversazione ORDER BY 1, 2, 3"
        ):
            out.setdefault(chiave, []).append((fonte, canale))
        return out

    def fonti_di_persona(self, chiave: str) -> list[tuple[str, str]]:
        return [
            (r[0], r[1] or "")
            for r in self.con.execute(
                "SELECT DISTINCT c.fonte, c.canale FROM persone p JOIN catture c ON c.conversazione = p.conversazione "
                "WHERE p.chiave = ?",
                (chiave,),
            )
        ]

    def libreria(self) -> dict[str, list[dict]]:
        ""

        if "libreria" not in self.tabelle:
            return {}
        out: dict[str, list[dict]] = {}
        for r in self.righe("SELECT parte, ordine, dati FROM libreria ORDER BY parte, ordine"):
            if isinstance(r.get("dati"), dict):
                out.setdefault(r["parte"], []).append(r["dati"])
        return out

    def fuori(self) -> dict[str, Any]:
        ""
        if "fuori" not in self.tabelle:
            return {}
        return {r["chiave"]: r.get("dati") for r in self.righe("SELECT chiave, dati FROM fuori")}

    def catture_per_conti(self) -> tuple[list[dict], set[str]]:
        ""



        presenti = {r[1] for r in self.con.execute("PRAGMA table_info(catture)")}
        volute = (
            "id",
            "fonte",
            "canale",
            "inizio",
            "inizio_da",
            "stato",
            "stato_fonte",
            "tempi",
            "audio",

            "con_te",
            "segno_testo",
            "di_altri",
        )
        colonne = ", ".join(c for c in volute if c in presenti)
        righe = [dict(r) for r in self.con.execute(f"SELECT {colonne} FROM catture")]

        per_reg = self.strumenti_per_registrazione()
        legate = {
            r[0]
            for r in self.con.execute("SELECT cattura, conversazione FROM membri")
            if len(per_reg.get(r[1]) or ()) > 1
        }
        return righe, legate

    def esiti(self) -> dict[str, dict]:
        ""

        if "esiti" not in self.tabelle:
            return {}
        out: dict[str, dict] = {}
        for r in self.righe("SELECT * FROM esiti"):
            f = r.get("lettore") or r.get("fonte") or ""
            d = out.setdefault(
                f, {"nuove": 0, "cambiate": 0, "uguali": 0, "sparite": 0, "saltate": 0}
            )
            for k in ("nuove", "cambiate", "uguali", "sparite"):
                d[k] += int(r.get(k) or 0)
            d["saltate"] += len(r.get("saltate") or [])
        return out





def _e_owner(nome: str) -> bool:
    n = (nome or "").strip().lower()
    return bool(n) and (n == OWNER or n == T.t("tu").lower())




GRAFIE_OWNER = frozenset(
    S.chiave_nome(x)
    for x in dati_propri.carica("pl_quadro", "OWNER", [], facoltativa=True) or []
    if isinstance(x, str)
)


def _e_owner_etichetta(etichetta: str) -> bool:
    ""




    if not isinstance(etichetta, str):
        return False
    n = S.chiave_nome(etichetta)
    if not n:
        return False
    if n in GRAFIE_OWNER:
        return True
    pieno = S.chiave_nome(OWNER)
    return bool(pieno) and (n.startswith(pieno) or n == pieno.split()[0])


def _persone_riga(persone: list[dict], voci: list[dict]) -> tuple[list[dict], bool, int]:
    ""


    certe, tu, visti = [], False, set()
    for p in sorted(
        persone, key=lambda x: S.GRADI.index(x["grado"]) if x.get("grado") in S.GRADI else 99
    ):
        nome = p.get("nome") or ""
        if _e_owner(nome):
            tu = True
            continue
        if p.get("grado") in GRADI_CERTI and (p.get("persona_id") or nome) not in visti:
            visti.add(p.get("persona_id") or nome)
            certe.append(
                {"nome": nome, "persona_id": p.get("persona_id") or "", "grado": p["grado"]}
            )
    for v in voci:
        if _e_owner(v.get("nome") or ""):
            tu = True
    senza = sum(
        1
        for v in voci
        if v.get("grado") not in ("fondo",)
        and (
            (not v.get("nome") and (v.get("minuti") or 0) >= 0.5)
            or (
                v.get("nome")
                and S.persone_di_righe(v.get("nomi_righe") or [])[1] >= S.MINUTI_PERSONA_RIGA
            )
        )
    )
    return certe, tu, senza



GRADI_SENZA_NOME = S.GRADI_SENZA_NOME


def _senza_nome_segno(voci: list[dict]) -> int:
    ""

    return sum(
        1
        for v in voci
        if S.voce_senza_nome(v.get("grado") or "", v.get("minuti"), v.get("nomi_righe") or [])
    )


def _catture_delle_voci(principale: str, membri: list[dict], catture: dict[str, dict]) -> list[str]:
    ""

    pezzi = [
        m["cattura"]
        for m in membri
        if m.get("motivo") == "pezzi"
        and (catture.get(m["cattura"]) or {}).get("stato_fonte") != "sostituita"
    ]
    p = catture.get(principale) or {}
    motivo_p = next((m.get("motivo") for m in membri if m["cattura"] == principale), "")
    if pezzi and (p.get("stato_fonte") == "sostituita" or motivo_p == "pezzi"):
        return sorted(pezzi, key=lambda c: ((catture.get(c) or {}).get("inizio") or "", c))
    return [principale] if principale else []




ORDINE_SEGNO_TESTO = ("sbagliata", "in_parte", "forse")


SEGNI_RIGA = {
    "testo_altra_lingua": (
        "segno_testo_sbagliata",
        "testo in un'altra lingua",
        "text in another language",
    ),
    "senza_di_te": ("segno_senza_te", "senza di te", "without you"),
    "solo_riassunto": ("segno_solo_riassunto", "solo il riassunto", "summary only"),
    "solo_avviso": ("segno_solo_avviso", "solo l'avviso", "notice only"),

    "solo_chat": ("segno_solo_chat", "solo la chat", "chat only"),
}

PAROLE_SEGNO_TESTO = {
    "sbagliata": ("segno_testo_sbagliata", "testo in un'altra lingua", "text in another language"),
    "in_parte": (
        "segno_testo_in_parte",
        "in parte in un'altra lingua",
        "partly in another language",
    ),
    "forse": ("segno_testo_forse", "forse in un'altra lingua", "maybe in another language"),
}


STATI_SENZA_PARLATO = ("solo_riassunto", "solo_avviso", "solo_appunti", "solo_chat")


def _parola_segno_testo(segno: str) -> str:
    voce = PAROLE_SEGNO_TESTO.get(segno or "")
    return _p(*voce) if voce else ""


def _peggiore(segni: list[str]) -> str:
    return next((s for s in ORDINE_SEGNO_TESTO if s in segni), "")


def _testo_altra_lingua(v: dict, catture: dict[str, dict]) -> bool:
    ""

    if any(isinstance(p, dict) and p.get("segnato") for p in v.get("testo_pezzi") or []):
        return True
    return bool((catture.get(v.get("testo_da") or "") or {}).get("segno_testo"))


def _senza_parlato_di(membri: list[dict], catture: dict[str, dict]) -> str:
    ""
    stati = [(catture.get(m["cattura"]) or {}).get("stato_fonte") or "" for m in membri]
    if not stati or any(s not in STATI_SENZA_PARLATO for s in stati):
        return ""
    if all(s == "solo_avviso" for s in stati):
        return "solo_avviso"
    if all(s == "solo_chat" for s in stati):
        return "solo_chat"
    return "solo_riassunto" if "solo_riassunto" in stati else ""


def _segni_riga(v: dict, membri: list[dict], catture: dict[str, dict]) -> list[dict]:
    chiavi = []
    if _testo_altra_lingua(v, catture):
        chiavi.append("testo_altra_lingua")
    if (v.get("con_te") or "") == "no":
        chiavi.append("senza_di_te")
    sp = _senza_parlato_di(membri, catture)
    if sp:
        chiavi.append(sp)
    return [{"chiave": k, "parola": _p(*SEGNI_RIGA[k])} for k in chiavi]


def _riga(v: dict, membri: list[dict], catture: dict[str, dict], persone: list[dict], voci: list[dict],
          oggi: datetime.date | None) -> dict:
    fonti, viste = [], {}
    for m in sorted(membri, key=lambda m: (m.get("ruolo") != "principale", m.get("cattura") or "")):
        c = catture.get(m["cattura"]) or {}
        fonte = c.get("fonte") or S.fonte_di(m["cattura"])


        canale = (c.get("canale") or "") if fonte in ("gdrive", "email") else ""
        acc = _account(fonte, c.get("canale") or "")
        chiave = (fonte, canale, acc)
        if chiave not in viste:
            viste[chiave] = len(fonti)
            fonti.append({**_fonte(fonte, canale, c.get("canale") or ""), "_segni": []})
        if c.get("segno_testo"):
            fonti[viste[chiave]]["_segni"].append(c["segno_testo"])
    for f in fonti:

        f["segno"] = _peggiore(f.pop("_segni"))
        f["segno_parola"] = _parola_segno_testo(f["segno"])
    certe, tu, senza = _persone_riga(persone, voci)
    da_vedere = [k for k in (v.get("da_vedere") or []) if k in S.DA_VEDERE]
    principale = catture.get(v.get("principale") or "") or {}


    debole = _debole(v.get("inizio_da") or "")
    inizio_vero = "" if debole else (v.get("inizio") or "")
    segno = next((k for k in ORDINE_SEGNO if k in da_vedere), "")
    riga = {
        "id": v["id"],
        "titolo": v.get("titolo") or "",
        "titolo_da": v.get("titolo_da") or "",
        "inizio": v.get("inizio") or "",
        "inizio_da": v.get("inizio_da") or "",
        "quando": _quando(inizio_vero, oggi),
        "gruppo": _gruppo(inizio_vero, oggi),
        "durata_s": v.get("durata_s"),
        "durata": _durata(v.get("durata_s")),


        "durata_parlato_s": v.get("durata_parlato_s"),
        "durata_da": v.get("durata_da") or "",
        "durata_parlato": _durata(v.get("durata_parlato_s"))
        if (v.get("durata_da") == "parlato" and v.get("durata_parlato_s"))
        else "",
        "tipo": v.get("tipo") or "non_so",
        "tipo_grado": v.get("tipo_grado") or "",
        "tipo_parola": _parola_tipo(v.get("tipo") or "non_so", v.get("tipo_grado") or ""),
        "persone": certe,
        "tu": tu,
        "senza_nome": senza,
        "fonti": fonti,
        "legame": v.get("legame") or "sola",
        "audio": v.get("audio") or "mai",
        "stato_nomi": v.get("stato_nomi") or "",
        "stato_nomi_parola": _parola_stato_nomi(v.get("stato_nomi") or ""),
        "da_vedere": da_vedere,
        "segno": segno,
        "segno_parola": _parola_segno(segno, _senza_nome_segno(voci) or senza),


        "stato_fonte": _stato_fonte_vista(principale) if principale else "trascritta",

        "con_te": v.get("con_te") or "",
        "segni_riga": _segni_riga(v, membri, catture),

        **_ora_giorno(inizio_vero),
    }
    if debole and v.get("inizio"):
        riga["quando_debole"] = _quando_debole(v["inizio"])
    return riga


def _righe(ix: Indice, convs: list[dict], oggi: datetime.date | None) -> list[dict]:
    ids = [v["id"] for v in convs]
    membri = ix.membri(ids)
    per_conv: dict[str, list[dict]] = {}
    for m in membri:
        per_conv.setdefault(m["conversazione"], []).append(m)
    catture = ix.catture(sorted({m["cattura"] for m in membri}))
    voci_per: dict[str, list[dict]] = {}
    for vo in ix.voci(list(catture)):
        voci_per.setdefault(vo["cattura_id"], []).append(vo)
    pers_per: dict[str, list[dict]] = {}
    for p in ix.persone(ids):
        pers_per.setdefault(p["conversazione"], []).append(p)
    out = []
    for v in convs:
        mm = per_conv.get(v["id"]) or [
            {"cattura": v.get("principale") or S.cattura_di(v["id"]), "ruolo": "principale"}
        ]

        voci = [
            x
            for c in _catture_delle_voci(v.get("principale") or "", mm, catture)
            for x in voci_per.get(c, [])
        ]
        out.append(_riga(v, mm, catture, pers_per.get(v["id"], []), voci, oggi))
    return out


def _anche_in(ix: Indice, catture: list[str], oggi: datetime.date | None = None) -> list[dict]:
    ""




    righe_ai = ix.anche_in(catture)
    ids = list(
        dict.fromkeys(a.get("conversazione") or "" for a in righe_ai if a.get("conversazione"))
    )
    convs = [c for c in (ix.conversazione(i) for i in ids) if c]
    per_id = {r["id"]: r for r in _righe(ix, convs, oggi)} if convs else {}
    out: list[dict] = []
    visti: set[tuple[str, bool]] = set()
    for a in righe_ai:
        rid, motivo = a.get("conversazione") or "", a.get("motivo") or ""
        r = per_id.get(rid)
        dentro = motivo == "dentro"
        if r is None or (rid, dentro) in visti:
            continue
        visti.add((rid, dentro))
        fonti = ", ".join(
            dict.fromkeys(f["parola"] for f in r.get("fonti") or [] if f.get("parola"))
        )
        titolo = (r.get("titolo") or "").strip()
        pezzi = [
            _p("anche_in_titolo", "«{titolo}»", "“{titolo}”", titolo=titolo)
            if titolo
            else _p(
                "anche_in_senza_titolo",
                "la registrazione di {fonti}",
                "the {fonti} recording",
                fonti=fonti,
            ),
            fonti if titolo else "",
            r.get("quando") or "",
        ]
        cosa = ", ".join(p for p in pezzi if p)
        parola = a.get("parola") or ""
        parola_s = a.get("parola_s")
        voce = PAROLE_ANCHE_IN.get(parola)
        if voce and hasattr(T, "frase_anche_in"):


            frase = T.frase_anche_in(parola, cosa, parola_s)
        elif voce and (parola not in ("ultimi", "primi") or parola_s):
            frase = _p(*voce, cosa=cosa, durata=_durata(parola_s) if parola_s else "")
        else:
            frase = (
                _p("anche_in_dentro", "Questa registrazione sta dentro {cosa}.", "This recording is part of {cosa}.",
                   cosa=cosa)
                if dentro
                else _p("anche_in_copre", "Questa registrazione copre anche {cosa}.",
                        "This recording also covers {cosa}.", cosa=cosa)
            )
        out.append({"registrazione": rid, "motivo": motivo, "titolo": titolo, "fonti": fonti,
                    "quando": r.get("quando") or "", "in_comune_s": a.get("in_comune_s"), "frase": frase,
                    "parola": parola, "parola_s": parola_s})
    return out




PAROLE_ANCHE_IN = {
    "contiene": ("anche_in_contiene", "Dentro questa registrazione c'è anche {cosa}.",
                 "This recording also contains {cosa}."),
    "dentro": ("anche_in_dentro", "Questa registrazione sta dentro {cosa}.", "This recording is part of {cosa}."),
    "stesso": ("anche_in_stesso", "Lo stesso parlato è anche in {cosa}.", "The same conversation is also in {cosa}."),
    "ultimi": ("anche_in_ultimi", "Gli ultimi {durata} sono anche in {cosa}.", "The last {durata} are also in {cosa}."),
    "primi": ("anche_in_primi", "I primi {durata} sono anche in {cosa}.", "The first {durata} are also in {cosa}."),
    "orari": ("anche_in_orari", "Ha parti in comune con {cosa}, ma gli orari non coincidono.",
              "It shares parts with {cosa}, but the times don't match."),
}





def _moduli(
    conti: dict | None, plaud_c_e: bool, voci_n: int | None, strumenti_n: int | None
) -> list[dict]:
    out = []
    for vid, verbo, chiave in VISTE:
        if verbo == "plaud" and not plaud_c_e:
            continue
        if vid == "voci" and not voci_n:
            continue
        conteggio = ""
        if vid == "tutte" and conti and conti["totale"]:
            conteggio = sb_forma.numero(conti["totale"])
        elif vid == "voci" and voci_n:
            conteggio = sb_forma.numero(voci_n)
        elif vid == "strumenti" and strumenti_n:
            conteggio = sb_forma.numero(strumenti_n)
        out.append({"id": vid, "verbo": verbo, "nome": T.t(f"vista_{chiave}"), "aiuto": T.t(f"aiuto_vista_{chiave}"),
                    "conteggio": conteggio})
    return out


def _per_fonte(conti: dict) -> list[dict]:
    ""


    uniti: dict[tuple[str, str], dict] = {}
    for r in conti["per_fonte"]:
        fonte, canale = _strumento(r["fonte"], r["canale"])
        uniti[(fonte, canale)] = {**_fonte(fonte, canale), "registrazioni": r["registrazioni"],
                                  "sole": r.get("sole") or 0, "_ultima": r.get("ultima") or "",
                                  "_legate": r.get("legate") or 0, "_catture": r.get("catture") or 0}
    ordine = ("plaud", "tactiq", "attio", "gdrive", "voicememos", "porta")
    return sorted(
        uniti.values(),
        key=lambda u: (ordine.index(u["fonte"]) if u["fonte"] in ordine else 99, u["canale"]),
    )


def _testa(
    conti: dict, per_fonte: list[dict], da_completare: int, oggi: datetime.date | None
) -> dict:
    n, k = conti["totale"], len(per_fonte)
    quando = _quando_corto(conti["ultima"], oggi)
    solo_telefono = bool(per_fonte) and {u["fonte"] for u in per_fonte} <= {"voicememos", "porta"}
    if not n:
        frase = T.t("vuoto_zona")
    elif not quando:

        frase = _frase_testa_senza_quando(n, k, solo_telefono, per_fonte)
    elif solo_telefono and "testa_totale_telefono" in T.TESTI:

        frase = T.conta("testa_totale_telefono", n, quando=quando)
    elif k == 1:
        frase = T.conta("testa_totale_una_fonte", n, fonte=per_fonte[0]["parola"], quando=quando)
    else:
        frase = T.t("testa_totale", n=sb_forma.numero(n), k=k, quando=quando)
    out = {
        "registrazioni": n,
        "strumenti": k,
        "ultima": conti["ultima"],
        "frase": frase,
        "per_fonte": [
            {x: u[x] for x in ("fonte", "canale", "parola", "registrazioni", "sole")}
            for u in per_fonte
        ],
        "doppie": conti["doppie"],
        "frase_doppie": T.conta("testa_doppie", conti["doppie"]) if conti["doppie"] else "",
        "file_da_completare": da_completare,
        "fonti_ferme": "",
    }


    fl = conti.get("filtri") or {}
    senza = int(fl.get("senza_parlato") or 0)
    out["col_parlato"] = n - senza
    out["senza_parlato"] = senza
    out["frase_parlato"] = (
        _p("testa_parlato_e_testi",
           "{n} col parlato e {k} solo testi, riassunti e avvisi per posta o appunti.",
           "{n} with speech and {k} texts only, summaries and notices by email or notes.",
           n=sb_forma.numero(n - senza), k=sb_forma.numero(senza))
        if senza
        else ""
    )


    per_catture = [{x: u[x] for x in ("fonte", "canale", "parola")} | {"catture": int(u.get("_catture") or 0)}
                   for u in per_fonte]
    tot_catture = sum(x["catture"] for x in per_catture)
    out["catture"] = tot_catture
    out["catture_per_fonte"] = per_catture
    out["frase_catture"] = (
        _p("testa_catture", "{n} da {k} strumenti, una registrazione può averne più d'uno",
           "{n} from {k} tools, a recording can have more than one", n=sb_forma.numero(tot_catture), k=k)
        if tot_catture
        else ""
    )
    out["con_te"] = int(fl.get("con_te_si") or 0)
    out["senza_di_te"] = int(fl.get("senza_di_te") or 0)
    if conti.get("pezzi"):

        out["pezzi"] = conti["pezzi"]
        out["frase_pezzi"] = T.conta("testa_pezzi", conti["pezzi"])
    if conti["plaud"]["su"]:

        m, su = conti["plaud"]["con_nomi"], conti["plaud"]["su"]
        out["nomi_plaud"] = {
            "con_nomi": m,
            "su": su,
            "frase": T.t("testa_nomi_plaud", m=sb_forma.numero(m), n=sb_forma.numero(su)),
        }
        if "da_finire" in conti["plaud"]:
            out["nomi_plaud"]["da_finire"] = conti["plaud"]["da_finire"]
    fonti = {u["fonte"] for u in per_fonte}
    if n and fonti and fonti <= {"tactiq", "attio", "gdrive"}:
        out["frase_nomi"] = T.t("testa_nomi_piattaforma")
    elif n and fonti and fonti <= {"voicememos", "porta"}:

        aspettano = conti.get("aspettano_testo") or 0
        if aspettano:
            out["aspettano_testo"] = aspettano
            out["frase_nomi"] = T.conta("file_aspettano_testo_n", aspettano)
        else:
            out["frase_nomi"] = T.t("vuoto_solo_telefono")
        out["voci_non_separate"] = T.t("voci_non_separate")
    return out


def _frase_testa_senza_quando(n: int, k: int, solo_telefono: bool, per_fonte: list[dict]) -> str:
    ""

    if solo_telefono:
        return _conta_p("testa_totale_telefono_senza_quando", n,
                        "{n} registrazioni dal telefono e dai file che hai aggiunto, nessuna con una data sicura.",
                        "{n} recordings from your phone and the files you added, none with a sure date.",
                        "Una registrazione dal telefono o da un file che hai aggiunto, senza una data sicura.",
                        "One recording from your phone or a file you added, without a sure date.")
    if k == 1:
        return _conta_p("testa_totale_una_fonte_senza_quando", n, "{n} registrazioni da {fonte}.",
                        "{n} recordings from {fonte}.", "Una registrazione da {fonte}.", "One recording from {fonte}.",
                        fonte=per_fonte[0]["parola"])
    return _p("testa_totale_senza_quando", "{n} registrazioni da {k} strumenti.", "{n} recordings from {k} tools.",
              n=sb_forma.numero(n), k=k)


def _filtri_possibili(conti: dict, per_fonte: list[dict]) -> dict:
    f = conti["filtri"]
    return {
        "fonti": [
            {x: u[x] for x in ("fonte", "canale", "parola", "registrazioni")} for u in per_fonte
        ],
        "tipi": [
            {
                "tipo": r["tipo"] or "non_so",
                "parola": _parola_tipo(r["tipo"] or "non_so"),
                "registrazioni": r["registrazioni"],
            }
            for r in f["tipi"]
        ],
        "stati_nomi": [
            {
                "stato": r["stato"],
                "parola": _parola_stato_nomi(r["stato"]),
                "registrazioni": r["registrazioni"],
            }
            for r in f["stati_nomi"]
        ],
        "forse_la_stessa": f["forse_la_stessa"],
        "piu_strumenti": conti["doppie"],
        "con_domande": f["con_domande"],

        "senza_di_te": f.get("senza_di_te", 0),
        "testo_altra_lingua": f.get("testo_altra_lingua", 0),
        "solo_riassunto": f.get("solo_riassunto", 0),
        "solo_avviso": f.get("solo_avviso", 0),
        "col_parlato": f.get("col_parlato", conti["totale"]),
        "senza_parlato": f.get("senza_parlato", 0),
    }


def _file_da_completare(ix: Indice) -> list[dict]:
    ""
    deboli = ",".join("?" * len(S.INIZIO_DEBOLE))
    righe = ix.righe(
        "SELECT * FROM catture WHERE fonte = 'porta' AND (COALESCE(inizio,'') = '' "
        f"OR COALESCE(inizio_da,'') IN ({deboli})) ORDER BY id",
        list(S.INIZIO_DEBOLE),
    )
    out = []
    for c in righe:
        p = c.get("plaud") if isinstance(c.get("plaud"), dict) else {}
        riga = {
            "id": c["id"],
            "registrazione": S.id_conversazione(ix.conversazione_di(c["id"]) or c["id"]),
            "nome_origine": c.get("titolo") or p.get("nome_origine") or "",
            "arrivato": c.get("visto_il") or "",
            "manca": ["data"],
            "frase": T.t("file_quando"),
            "aiuto": T.t("aiuto_file_quando"),
            "ascolta": _percorso_intero(c.get("audio_in") or ""),
            "fonte": _fonte("porta"),
        }

        if c.get("inizio") and _debole(c.get("inizio_da") or ""):
            riga["data_debole"] = c["inizio"]
            riga["frase_data_debole"] = _quando_debole(c["inizio"])
        out.append(riga)
    return out


def _percorso_intero(relativo: str) -> str:
    ""
    if not relativo:
        return ""
    p = Path(relativo)
    return str(p if p.is_absolute() else radice() / p)


def _stato_indice(ix: Indice | None) -> dict:
    ""
    if ix is None:
        return {
            "aggiornato": "",
            "in_aggiornamento": _aggiornamento_in_corso(),
            "da_rileggere": True,
            "frase": "",
        }
    g = ix.giro()
    fine = g.get("fine") or g.get("quando") or ""
    d = _dt_locale(fine)
    fino_a = g.get("legami_fino_a")
    legami = S.percorso("legami")
    nuovi = isinstance(fino_a, int) and legami.exists() and legami.stat().st_size > fino_a

    ingressi = S.percorso("porta_ingressi")
    porta_fino_a = g.get("porta_fino_a")
    try:
        if isinstance(porta_fino_a, int):


            nuovi = nuovi or (ingressi.exists() and ingressi.stat().st_size > porta_fino_a)
        else:


            nuovi = nuovi or bool(
                d and ingressi.exists() and ingressi.stat().st_mtime > d.timestamp() + 1
            )
    except OSError:
        pass
    out = {
        "aggiornato": fine,
        "in_aggiornamento": _aggiornamento_in_corso(),
        "da_rileggere": bool(nuovi),
        "frase": T.t("letto_alle", ora=_ora(d)) if d else "",
    }
    rifiuto = _giro_rifiutato(d)
    if rifiuto:
        out["rifiutato"] = rifiuto
    return out


def _giro_rifiutato(fine_ultimo: datetime.datetime | None) -> dict | None:
    ""




    cartella = S.percorso("indice_dir")
    nome = S.RELATIVI.get("indice_rifiutato")
    rifiuti = [radice() / nome] if nome else []
    rifiuti.append(cartella / "giro-rifiutato.json")
    con_uscita = [cartella / "ultimo-esito.json", S.percorso("indice_ultimo_lancio")]
    for p in [*rifiuti, *con_uscita]:
        try:
            e = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(e, dict):
            continue
        if p not in rifiuti:
            if "uscita" not in e:
                continue
            if e.get("uscita") not in (75, "75"):
                return None
        quando = _dt_locale(str(e.get("quando") or e.get("fine") or ""))
        if quando is None or (fine_ultimo is not None and quando <= fine_ultimo):
            return None
        return {"quando": e.get("quando") or e.get("fine"),
                "frase": _p("indice_rifiutato", "Alle {ora} non ho aggiornato, il Mac era sotto sforzo. Riprova tra poco.",
                            "At {ora} I couldn't update, the Mac was under strain. Try again shortly.", ora=_ora(quando))}
    return None


def _giro_in_corso() -> bool:
    ""

    p = S.percorso("indice_lucchetto")
    if not p.exists():
        return False
    try:
        fd = os.open(p, os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False




VITA_LANCIO_MAX_S = 1800 + 900


def _aggiornamento_in_corso() -> bool:
    ""


    if _giro_in_corso():
        return True
    try:
        d = json.loads(S.percorso("indice_ultimo_lancio").read_text(encoding="utf-8"))
        os.kill(int(d["pid"]), 0)
    except (OSError, ValueError, TypeError, KeyError):
        return False
    q = _dt_locale(str(d.get("quando") or "")) if isinstance(d, dict) else None
    if q is None:
        return False
    eta = (
        datetime.datetime.now().astimezone() - (q if q.tzinfo else q.astimezone())
    ).total_seconds()
    return eta <= VITA_LANCIO_MAX_S


def _plaud_c_e() -> bool:
    ""
    return S.percorso("plaud_quadro").exists()


def _al_riparo(cosa: str, fa: Any, vuoto: Any, errori: list[str]) -> Any:
    ""
    try:
        return fa()
    except Exception as e:  # noqa: BLE001
        errori.append(f"{cosa}: {type(e).__name__}")
        return vuoto


def _senza_indice(generato: str) -> dict:

    c_e = S.percorso("indice").exists()
    frase = (
        _p("errore_indice_da_rileggere", "Le registrazioni vanno rilette, il prossimo giro le rimette in fila.",
           "The recordings need to be read again, the next round lines them up.")
        if c_e
        else T.t("errore_indice")
    )
    return {
        "ok": False,
        "versione_risposta": VERSIONE_RISPOSTA,
        "generato": generato,
        "indice": _stato_indice(None),
        "errore": "errore_indice",
        "frase": frase,
        "rileggi": True,
        "moduli": _moduli(None, False, None, None),
        "testi": T.testi(),
    }


def stato(sa: set[str] | None = None, oggi: datetime.date | None = None) -> dict:
    ""

    sa = set(sa or ())
    generato = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    con = _apri_indice()
    if con is None:
        return _senza_indice(generato)
    try:
        return _stato(con, sa, oggi, generato)
    except sqlite3.DatabaseError:

        return _senza_indice(generato)
    finally:
        con.close()


def _stato(
    con: sqlite3.Connection, sa: set[str], oggi: datetime.date | None, generato: str
) -> dict:
    ix = Indice(con)
    if not {"conversazioni", "membri", "catture"} <= ix.tabelle:
        return _senza_indice(generato)
    errori: list[str] = []
    conti = ix.conti()
    per_fonte = _per_fonte(conti)
    da_completare = _al_riparo("file da completare", lambda: _file_da_completare(ix), [], errori)

    voci = _al_riparo("voci", lambda: _voci(ix), None, errori)
    voci_n = (voci or {}).get("libreria", {}).get("persone") if voci else None
    risposta: dict[str, Any] = {
        "ok": True,
        "versione_risposta": VERSIONE_RISPOSTA,
        "generato": generato,
        "indice": _stato_indice(ix),
        "moduli": _moduli(conti, _plaud_c_e(), voci_n, len(per_fonte)),
        "testa": _testa(conti, per_fonte, len(da_completare), oggi),
    }
    if "tutte" in sa:
        risposta["tutte"] = _al_riparo(
            "tutte", lambda: _pagina(ix, {}, "", QUANTE, oggi, conti, per_fonte), None, errori
        )
    if "voci" in sa and voci:
        risposta["voci"] = voci
    if "strumenti" in sa:
        risposta["strumenti"] = _al_riparo(
            "strumenti", lambda: _strumenti(ix, per_fonte), None, errori
        )
    risposta["file_da_completare"] = da_completare
    if errori:
        risposta["pezzi_non_letti"] = errori
    risposta["testi"] = T.testi()
    return risposta


def _pagina(ix: Indice, filtri: dict, prima_di: str, quante: int, oggi: datetime.date | None,
            conti: dict | None = None, per_fonte: list[dict] | None = None) -> dict:
    convs, totale = ix.conversazioni(filtri, prima_di, quante)
    altre = len(convs) > quante
    convs = convs[:quante]
    righe = _righe(ix, convs, oggi)
    ultima = convs[-1] if convs else None
    out = {
        "registrazioni": righe,
        "altre": altre,
        "cursore": (
            f"{'' if (ultima.get('inizio_ts') is None or _debole(ultima.get('inizio_da') or '')) else repr(float(ultima['inizio_ts']))}"
            f"|{ultima['id']}"
            if (altre and ultima)
            else ""
        ),
        "totale": totale,
    }
    if conti is not None and per_fonte is not None:
        out["filtri_possibili"] = _filtri_possibili(conti, per_fonte)
    return out





def _cerca_parlato(q: str, errori: list[str] | None = None) -> list[dict]:
    ""


    if not S.percorso("cerca").exists():
        return []
    try:
        au_cerca = importlib.import_module("audio.au_cerca")
    except ImportError:
        return []
    tutte = getattr(au_cerca, "cerca_catture", None)
    try:
        if tutte is not None:
            esito = tutte(q)
            righe = esito.get("catture") if isinstance(esito, dict) else esito
        else:
            esito = au_cerca.cerca(q, quante=1_000_000)
            righe = esito.get("risultati") if isinstance(esito, dict) else esito

    except Exception as e:  # noqa: BLE001
        if errori is not None:
            errori.append(f"ricerca nei trascritti: {type(e).__name__}")
        return []
    if isinstance(esito, dict) and esito.get("ok") is False and errori is not None:
        errori.append(f"ricerca nei trascritti: {esito.get('errore') or 'non_si_legge'}")
    out = []
    for r in righe or []:
        r = r if isinstance(r, dict) else S.a_dict(r)
        cid = r.get("cattura_id") or r.get("cattura") or ""
        if cid:
            out.append(
                {
                    "cattura": cid,
                    "secondo": r.get("da_s"),

                    "brano": (r.get("frammento") or "").replace("[", "").replace("]", ""),


                    "segnata": bool(r.get("segnata")),
                    "segno": r.get("segno") or "",
                    "scelta": r.get("scelta") is not False,
                    "ruolo_testo": r.get("ruolo_testo") or "",
                }
            )
    return out



_DOVE_TROVATO = {
    "titolo": ("cerca_nel_titolo", "trovato nel titolo", "found in the title"),
    "persone": ("cerca_fra_le_persone", "trovato fra chi c'era", "found among the people"),
    "tema": ("cerca_nel_tema", "trovato nel tema", "found in the topic"),
}


def _trovato_fuori_dal_parlato(ix: Indice, conv: str, dove: str, simile: str) -> dict:
    ""

    chiave, it, en = _DOVE_TROVATO[dove]
    brano = ""
    if dove == "tema":
        r = ix.con.execute(
            "SELECT c.tema FROM membri m JOIN catture c ON c.id = m.cattura WHERE m.conversazione = ? AND c.tema LIKE ? "
            "LIMIT 1",
            (conv, simile),
        ).fetchone()
        brano = (r[0] or "") if r else ""
    return {
        "dove": dove,
        "cattura": "",
        "secondo": None,
        "minuto": "",
        "frase": _p(chiave, it, en),
        "brano": brano,
    }


def elenco(
    filtri: dict,
    prima_di: str = "",
    quante: int = QUANTE,
    oggi: datetime.date | None = None,
    per_assistente: bool = False,
) -> dict:
    ""


    generato = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    quante = max(1, min(int(quante or QUANTE), QUANTE_MAX))
    tutti = {
        k: filtri.get(k, "")
        for k in ("fonte", "canale", "tipo", "persona", "stato_nomi", "q", "da_vedere", "con_te",
                  "senza_parlato")
    }
    tutti["piu_strumenti"] = bool(filtri.get("piu_strumenti"))
    tutti["segno_testo"] = bool(filtri.get("segno_testo"))
    tutti["prima_di"] = prima_di
    tutti["quante"] = quante
    con = _apri_indice()
    if con is None:
        return _senza_indice(generato)
    try:
        ix = Indice(con)
        f = dict(filtri)
        trovati: dict[str, dict] = {}
        errori: list[str] = []
        q = (f.pop("q", "") or "").strip()
        per_dove: dict[str, set[str]] = {}
        simile = ""
        if q:


            simile = f"%{q}%"
            per_dove["titolo"] = {r[0] for r in con.execute(
                "SELECT v.id FROM conversazioni v WHERE v.titolo LIKE ? OR EXISTS (SELECT 1 FROM membri m JOIN catture c "
                "ON c.id = m.cattura WHERE m.conversazione = v.id AND c.titolo LIKE ?)", (simile, simile))}
            if "nome" in ix.colonne("persone"):
                per_dove["persone"] = {r[0] for r in con.execute(
                    "SELECT DISTINCT conversazione FROM persone WHERE nome LIKE ?", (simile,))}
            if "tema" in ix.colonne("catture"):
                per_dove["tema"] = {r[0] for r in con.execute(
                    "SELECT DISTINCT m.conversazione FROM membri m JOIN catture c ON c.id = m.cattura "
                    "WHERE c.tema LIKE ?", (simile,))}
            ids = set().union(*per_dove.values())
            parlato = _cerca_parlato(q, errori)
            conv_di = ix.conversazioni_di([t["cattura"] for t in parlato])
            for t in parlato:
                conv = conv_di.get(t["cattura"])
                if conv and conv not in trovati:
                    trovati[conv] = t
                    ids.add(conv)
            f["ids"] = sorted(ids)
        pagina = _pagina(ix, f, prima_di, quante, oggi)
        oscura = _oscura() if (per_assistente and trovati) else None
        for r in pagina["registrazioni"]:
            t = trovati.get(r["id"])
            if t:
                sec = t.get("secondo")
                minuto = str(int(sec // 60)) if isinstance(sec, int | float) else ""
                brano = oscura(t["brano"]) if oscura else t["brano"]
                segnata = bool(t.get("segnata"))
                r["trovato"] = {"dove": "parlato", "cattura": t["cattura"], "secondo": sec, "minuto": minuto,


                                "frase": (_p("cerca_nel_parlato_segnato",
                                             "trovato nel parlato, al minuto {minuto}, in un tratto in un'altra lingua",
                                             "found in what was said, at minute {minuto}, in a stretch in another language",
                                             minuto=minuto)
                                          if segnata else T.t("cerca_nel_parlato", minuto=minuto)),
                                "brano": brano,
                                "segnata": segnata, "segno": t.get("segno") or "",
                                "scelta": t.get("scelta", True) is not False, "ruolo_testo": t.get("ruolo_testo") or "",
                                "frase_segno": (_p("segno_battuta", "un'altra lingua", "another language")
                                                if segnata else "")}
            elif q:
                dove = next(
                    (d for d in ("titolo", "persone", "tema") if r["id"] in per_dove.get(d, ())), ""
                )
                if dove:
                    r["trovato"] = _trovato_fuori_dal_parlato(ix, r["id"], dove, simile)
                    if per_assistente and r["trovato"]["brano"]:
                        r["trovato"]["brano"] = (oscura or _oscura())(r["trovato"]["brano"])
        out = {"ok": True, "versione_risposta": VERSIONE_RISPOSTA, "generato": generato, "filtri": tutti,
               **pagina, "testi": T.testi()}
        if q:
            n = pagina["totale"]
            out["cerca"] = {
                "q": q,
                "totale": n,
                "frase": (
                    _conta_p("cerca_trovate_n", n, "{n} registrazioni per «{q}»", "{n} recordings for “{q}”",
                             "Una registrazione per «{q}»", "One recording for “{q}”", q=q)
                    if n
                    else T.t("cerca_nessuno", q=q)
                ),
            }
        if q and any(e.startswith("ricerca nei trascritti") for e in errori):

            out["cerca"]["errore"] = "ricerca_non_si_legge"
            out["cerca"]["frase_errore"] = _p("cerca_parlato_non_si_legge",
                                              "Nelle parole dette adesso non si cerca. Titoli, persone e temi sì.",
                                              "Spoken words can't be searched right now. Titles, people and topics can.")
        if errori:
            out["pezzi_non_letti"] = errori
        return out
    except sqlite3.DatabaseError:
        return _senza_indice(generato)
    finally:
        con.close()





def _legami_recenti(fino_a: int | None) -> list[dict]:
    ""
    p = S.percorso("legami")
    if not isinstance(fino_a, int) or not p.exists() or p.stat().st_size <= fino_a:
        return []
    out = []
    with open(p, "rb") as f:
        f.seek(fino_a)
        for riga in f.read().decode("utf-8", "replace").splitlines():
            try:
                r = json.loads(riga)
            except ValueError:
                continue
            if isinstance(r, dict):
                out.append(r)
    return out


def _sb_plaud() -> Any | None:
    ""


    try:
        spec = importlib.util.spec_from_file_location("sb_plaud_per_audio", QUI / "sb_plaud.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return mod

    except Exception:  # noqa: BLE001
        return None


def _gesti_voce(fid: str, slot: str, nome: str, grado: str, sbp: Any, risposte: dict) -> dict:
    ""

    voce = {"corsia": "confermata da te" if grado == "da_te" else "", "nome": nome}
    a = sbp._azioni_voce(fid, slot, voce, risposte)
    return {"file_id": fid, "chiave": a["chiave"], "gesti_voce": list(a["azioni"]),
            "annullabile": bool(a["annullabile"])}


def _parola_segno_voce(segno: str) -> str:
    ""
    chiave = T.SEGNI_VOCE.get(segno)
    return T.t(chiave) if chiave and chiave in T.TESTI else ""


def _nome_altrove(v: dict, altre: list[dict], catture: dict[str, dict]) -> dict | None:
    ""

    pid, nome = v.get("persona_id") or "", (v.get("nome") or "").strip().lower()
    if not (pid or nome):
        return None
    for a in altre:
        if a["cattura_id"] == v["cattura_id"]:
            continue
        if (pid and a.get("persona_id") == pid) or (
            nome and (a.get("nome") or "").strip().lower() == nome
        ):
            c = catture.get(a["cattura_id"]) or {}
            fonte, canale = c.get("fonte") or S.fonte_di(a["cattura_id"]), c.get("canale") or ""
            parola = _parola_fonte(fonte, canale if fonte == "gdrive" else "")
            persona = T.t("tu") if _e_owner(a.get("nome") or "") else (a.get("nome") or "")
            return {"cattura": a["cattura_id"], "fonte": fonte, "parola": parola, "nome": persona,
                    "frase": T.t("voce_in_fonte", fonte=parola, persona=persona)}
    return None


def _righe_a_vista(v: dict, piattaforma: str = "") -> tuple[list[dict], float, list[str]]:
    ""








    righe = v.get("nomi_righe") or []
    if not isinstance(righe, list) or not righe:
        return [], 0.0, []
    persone, senza = S.persone_di_righe(righe)
    nome_voce = v.get("nome") if isinstance(v.get("nome"), str) else ""
    voce_tu = _e_owner(nome_voce) or _e_owner_etichetta(nome_voce)
    fuori: list[dict] = []
    for p in persone:
        tu = _e_owner_etichetta(p["nome"])
        if (tu and voce_tu) or (not tu and not voce_tu and S.stessa_persona(p["nome"], nome_voce)):
            continue
        fuori.append({"nome": T.t("tu") if tu else p["nome"], "tu": tu, "minuti": p["minuti"],
                      "grado": p["grado"], "grado_parola": _parola_grado(p["grado"], piattaforma)})
    sicure = [p for p in fuori if p["grado"] in S.GRADI_SICURI_RIGA]
    frasi: list[str] = []
    tua = round(sum(p["minuti"] for p in sicure if p["tu"]), 1)
    if tua:
        frasi.append(T.t("righe_anche_tu", durata=T.durata(tua * 60)))
    altri = [p for p in sicure if not p["tu"]]
    if len(altri) == 1:
        frasi.append(
            T.t("righe_anche_uno", nome=altri[0]["nome"], durata=T.durata(altri[0]["minuti"] * 60))
        )
    elif altri:
        elenco = [
            T.t("righe_persona", nome=p["nome"], durata=T.durata(p["minuti"] * 60)) for p in altri
        ]
        frasi.append(
            T.t(
                "righe_anche_n",
                persone=T.t("righe_elenco", primi=", ".join(elenco[:-1]), ultimo=elenco[-1]),
            )
        )
    if senza >= S.MINUTI_PERSONA_RIGA:
        durata = T.durata(senza * 60)
        if frasi:
            frasi[-1] = T.t("righe_e_senza_nome", frase=frasi[-1], durata=durata)
        else:
            frasi.append(T.t("righe_solo_senza_nome", durata=durata))
    non_sicure = [p for p in fuori if p["grado"] not in S.GRADI_SICURI_RIGA]
    incerti = round(sum(p["minuti"] for p in non_sicure), 1)
    if incerti >= S.MINUTI_PERSONA_RIGA:

        diversi = len({S.chiave_nome(p["nome"]) for p in non_sicure})
        chiave = "righe_nomi_non_sicuri" if diversi > 1 else "righe_nome_non_sicuro"
        frasi.append(T.t(chiave, durata=T.durata(incerti * 60)))
    return fuori, senza, frasi


def _chi_parla(principale: str, voci: list[dict], catture: dict[str, dict],
               altre: list[dict] | None = None) -> list[dict]:
    ""

    out = []
    c = catture.get(principale) or {}
    piattaforma = _parola_fonte(c.get("fonte") or "", c.get("canale") or "")
    plaud = c.get("fonte") == "plaud" or any(
        (catture.get(v["cattura_id"]) or {}).get("fonte") == "plaud" for v in voci
    )
    pezzo = {cid: i + 1 for i, cid in enumerate(dict.fromkeys(v["cattura_id"] for v in voci))}
    sbp = _sb_plaud() if (plaud and voci) else None
    risposte: dict = {}
    if sbp is not None:
        try:
            risposte = sbp._risposte()

        except Exception:  # noqa: BLE001
            sbp = None
    for v in voci:


        n = v.get("nome") if isinstance(v.get("nome"), str) else ""
        tu = _e_owner(n) or _e_owner_etichetta(n)
        chiavi = [s for s in (v.get("segni") or []) if s in S.SEGNI_VOCE]
        cv = catture.get(v["cattura_id"]) or c
        di_plaud = (cv.get("fonte") or S.fonte_di(v["cattura_id"])) == "plaud"
        riga = {
            "cattura": v["cattura_id"],
            "voce": v.get("voce") or "",
            "nome": T.t("tu") if tu else (v.get("nome") or ""),
            "tu": tu,
            "persona_id": v.get("persona_id") or "",
            "minuti": v.get("minuti"),
            "grado": v.get("grado") or "non_so",
            "grado_da": v.get("grado_da") or "",
            "grado_parola": _parola_grado(v.get("grado") or "non_so", piattaforma),

            "segni": [p for p in (_parola_segno_voce(s) for s in chiavi) if p],
            "segni_chiavi": chiavi,
            "domanda": v.get("domanda") or "",

            "azioni": "plaud" if di_plaud else "",
        }



        persone_r, senza_r, frasi_r = _righe_a_vista(v, piattaforma)
        if persone_r or frasi_r:
            riga["persone_righe"] = persone_r
            riga["minuti_senza_nome_righe"] = senza_r
            riga["righe_frasi"] = frasi_r
            segni = riga["segni"]


            if any(p["grado"] in S.GRADI_SICURI_RIGA for p in persone_r):
                mista = _parola_segno_voce("mista")
                segni = [s for s in segni if s != mista]
            riga["segni"] = [*segni, *frasi_r]
        if len(pezzo) > 1:
            riga["pezzo"] = pezzo[v["cattura_id"]]
        if di_plaud and altre:
            altrove = _nome_altrove(v, altre, catture)
            if altrove:
                riga["nome_altrove"] = altrove
        if sbp is not None and di_plaud:
            fid = S.cattura_di(v["cattura_id"]).split(":", 1)[1]
            try:
                riga.update(
                    _gesti_voce(
                        fid, riga["voce"], v.get("nome") or "", riga["grado"], sbp, risposte
                    )
                )
            except Exception:  # noqa: BLE001
                pass
        out.append(riga)
    return sorted(out, key=lambda x: -(x["minuti"] or 0))




CHIAMATE_DA_TRASCRIVERE = {"attio": None, "gdrive": "registrazione_meet"}


def _chiamata_da_trascrivere(c: dict) -> bool:
    ""

    fonte = c.get("fonte") or S.fonte_di(c.get("id") or "")
    if fonte not in CHIAMATE_DA_TRASCRIVERE:
        return False
    canale = CHIAMATE_DA_TRASCRIVERE[fonte]
    if canale and (c.get("canale") or "") != canale:
        return False
    if (c.get("testo_fatto_da") or "") == "zona":
        return True
    return c.get("audio") == "sul_mac" and not _ha_testo(c)


def _trascrizione(c: dict) -> dict | None:
    ""


    if (c.get("fonte") or S.fonte_di(c["id"])) not in ("porta", "voicememos") and not (
        _chiamata_da_trascrivere(c)
    ):
        return None
    if _stato_fonte_vista(c) == "audio_nella_app":


        return None
    try:
        au_trascrivi = importlib.import_module("audio.au_trascrivi")
        s = au_trascrivi.stato(c["id"], radice=radice())

    except Exception:  # noqa: BLE001
        return None
    if not isinstance(s, dict) or not s.get("stato") or s.get("errore"):
        return None
    stato_t = s["stato"]
    chiave = T.STATI_TRASCRIZIONE.get(stato_t)
    if _chiamata_da_trascrivere(c):

        chiave = T.STATI_TRASCRIZIONE_CHIAMATA.get(stato_t, chiave)
    ora = _dt_locale(s.get("riprova_alle") or "")
    motivo = s.get("motivo") or ""
    parola = (
        T.t(chiave, ora=_ora(ora) if ora else "", motivo=_parola_motivo(motivo))
        if chiave and chiave in T.TESTI
        else ""
    )
    out = {"stato": stato_t, "parola": parola}
    if isinstance(s.get("pezzo"), int) and isinstance(s.get("pezzi"), int) and s["pezzi"] > 1:
        out.update(
            pezzo=s["pezzo"],
            di=s["pezzi"],
            frase_pezzo=T.t("file_pezzo", n=s["pezzo"], tot=s["pezzi"]),
        )
    if motivo:
        out["motivo"] = motivo
    if ora:
        out["riprova_alle"] = s["riprova_alle"]
    return out


def _parola_motivo(motivo: str) -> str:
    ""
    chiave = f"trascrizione_motivo_{motivo}" if motivo else ""
    if chiave in T.TESTI:
        return T.t(chiave)
    return (
        _p("trascrizione_motivo_altro", "qualcosa non è andato", "something went wrong")
        if motivo
        else ""
    )


def _cattura_aperta(c: dict, m: dict, legame: dict | None) -> dict:
    motivo = m.get("motivo") or ""
    perche = {"trovato": "perche_parole", "a_mano": "perche_da_te", "pezzi": "perche_pezzi"}.get(
        motivo
    )
    fonte = c.get("fonte") or S.fonte_di(c["id"])
    canale = c.get("canale") or ""
    ruolo = m.get("ruolo") or "membro"
    trascrizione = _trascrizione(c)
    out = {
        "id": c["id"],
        **_fonte(fonte, canale if fonte == "gdrive" else "", canale),
        "titolo": c.get("titolo") or "",
        "ruolo": ruolo,
        "motivo": motivo,
        "perche_parola": T.t(perche) if perche else "",
        "come_registrata": c.get("come_registrata") or "",
        "come_registrata_parola": T.t(c["come_registrata"])
        if c.get("come_registrata") in T.TESTI
        else "",
        "inizio": c.get("inizio") or "",
        "durata_s": c.get("durata_s"),
        "audio": c.get("audio") or "mai",
        "tempi": c.get("tempi") or "nessuno",
        "voci_separate": bool(c.get("voci_separate")),
        "stato_fonte": c.get("stato_fonte") or "trascritta",
        "stato_parola": _parola_stato_chiamata(c, fonte, _parola_fonte(fonte, canale))
        or _parola_stato_cattura(
            _stato_fonte_vista(c),
            c.get("stato") or "presente",
            _parola_fonte(fonte, canale),
        ),

        "testo_fatto_da": c.get("testo_fatto_da") or "",
        "testo_fatto_da_parola": T.t(T.TESTO_FATTO_DA[c["testo_fatto_da"]])
        if (c.get("testo_fatto_da") or "") in T.TESTO_FATTO_DA
        else "",
        "link_fuori": c.get("link_fuori") or "",


        "tema": "" if (c.get("segno_testo") or "") in _segni_interi() else (c.get("tema") or ""),
        "episodio_kb": c.get("episodio_kb") or "",
        "legame": legame,
        "gesti": _gesti_cattura(c, ruolo, motivo, trascrizione),
    }
    if trascrizione:
        out["trascrizione"] = trascrizione
    return out


def _gesti_cattura(c: dict, ruolo: str, motivo: str, trascrizione: dict | None) -> list[str]:
    ""





    gesti = (
        ["stacca", "principale"]
        if (ruolo != "principale" and motivo in ("trovato", "a_mano"))
        else []
    )
    stato_t = (trascrizione or {}).get("stato") or ""
    file_o_memo = (
        (c.get("fonte") or S.fonte_di(c["id"])) in ("porta", "voicememos")
        and c.get("audio") == "sul_mac"
        and (
            c.get("stato_fonte") == "non_ancora_letta" or (c.get("tempi") or "nessuno") == "nessuno"
        )
    )
    chiamata = (
        _chiamata_da_trascrivere(c)
        and (c.get("testo_fatto_da") or "") != "zona"
        and trascrizione is not None
    )
    if (file_o_memo or chiamata) and stato_t not in ("in_coda", "in_corso", "pronta", "non_serve"):
        gesti.append("trascrivi")
    return gesti


def _non_e_un_incontro(tipo: str, catture: list[dict]) -> bool:
    ""

    fonti = {c.get("fonte") or S.fonte_di(c.get("id") or "") for c in catture}
    return tipo == "una_voce" or bool(fonti) and fonti <= {"voicememos", "porta"}


def _resto(catture: list[dict], persone: list[dict], conv_id: str, tipo: str = "") -> dict:
    ""

    episodi = [
        (c.get("episodio_kb"), c.get("episodio_esiste")) for c in catture if c.get("episodio_kb")
    ]
    esiste = any(e for _, e in episodi)
    radice_parola = "resto_registrazione" if _non_e_un_incontro(tipo, catture) else "resto_incontro"
    incontro = {
        "episodio": next((e for e, x in episodi if x), episodi[0][0] if episodi else ""),
        "esiste": bool(esiste),
        "frase": T.t(f"{radice_parola}_si" if esiste else f"{radice_parola}_no"),
        "titolo": T.t(radice_parola),

        "etichetta": T.t(radice_parola),
        "dettaglio": _p(f"{radice_parola}_dettaglio", "", ""),
    }
    cartella = S.percorso("kb_persone")
    gente, visti = [], set()
    for p in persone:
        pid = p.get("persona_id") or ""
        if not pid or pid in visti or _e_owner(p.get("nome") or ""):
            continue
        visti.add(pid)
        nel = (cartella / f"{pid}.json").exists()
        gente.append({"nome": p.get("nome") or "", "persona_id": pid, "nel_kb": nel,
                      "frase": T.t("resto_persona_si" if nel else "resto_persona_no")})
    task = _task_nate(conv_id, [c.get("id") or "" for c in catture])
    n = len(task)
    frase = T.t("resto_task_nessuna") if n == 0 else T.conta("resto_task_n", n)
    return {
        "incontro": incontro,
        "persone": gente,
        "task": {"n": n, "frase": frase, "elenco": task},
    }


def _sb_attivita() -> Any:
    ""


    spec = importlib.util.spec_from_file_location("sb_attivita_per_audio", QUI / "sb_attivita.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    mod.CARTELLA = Path(os.environ.get("SB_ATTIVITA_DIR") or (radice() / "attivita"))
    return mod



ORIGINE_FONTE = "audio"


def _cercati(conv_id: str, catture: list[str] | None = None) -> list[str]:
    ""

    return list(
        dict.fromkeys(
            [conv_id, *(f(c) for c in catture or [] if c for f in (S.id_conversazione, str))]
        )
    )


def _task_nate(conv_id: str, catture: list[str] | None = None) -> list[dict]:
    ""



    cercati = _cercati(conv_id, catture)
    try:
        att = _sb_attivita()
        eventi = att._eventi()
        ids = list(
            dict.fromkeys(i for x in cercati for i in att._con_origine(eventi, ORIGINE_FONTE, x))
        )
        ids += [
            i for ii in _ids_degli_impegni(eventi, cercati).values() for i in ii if i not in ids
        ]
        if not ids:
            return []
        tutte = att._carica_di(ids, eventi)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for i in ids:
        t = tutte.get(i)
        if t and not t.get("eliminata"):
            out.append({"id": i, "titolo": t.get("titolo") or "", "stato": t.get("stato") or ""})
    return out






ORIGINE_IMPEGNI = "impegni"
SEGNO_IMPEGNO = "~"

GESTO_IMPEGNO = "fai_task"


ORIGINE_ID_MAX = 200


def impronta_della_registrazione(conv_id: str) -> str:
    ""
    import hashlib  # noqa: PLC0415

    return "c#" + hashlib.sha256(conv_id.encode("utf-8")).hexdigest()[:32]


def origine_dell_impegno(conv_id: str, impegno: str) -> str:
    ""


    ident = f"{conv_id}{SEGNO_IMPEGNO}{impegno}"
    if len(ident) <= ORIGINE_ID_MAX:
        return ident
    return f"{impronta_della_registrazione(conv_id)}{SEGNO_IMPEGNO}{impegno}"


def _ids_degli_impegni(eventi: list[dict], cercati: list[str]) -> dict[str, list[str]]:
    ""


    prefissi = tuple(x + SEGNO_IMPEGNO for x in cercati if x) + tuple(
        impronta_della_registrazione(x) + SEGNO_IMPEGNO for x in cercati if x
    )
    out: dict[str, list[str]] = {}
    if not prefissi:
        return out
    for e in eventi:
        if e.get("tipo") != "crea" or not isinstance(e.get("id"), str):
            continue
        o = (e.get("campi") or {}).get("origine") if isinstance(e.get("campi"), dict) else None
        if not isinstance(o, dict) or o.get("fonte") != ORIGINE_IMPEGNI:
            continue
        ident = o.get("id")
        if isinstance(ident, str) and ident.startswith(prefissi):
            imp = ident.rsplit(SEGNO_IMPEGNO, 1)[1]
            out.setdefault(imp, []).append(e["id"])
    return out


def _task_degli_impegni(conv_id: str, catture: list[str]) -> dict[str, dict]:
    ""

    try:
        att = _sb_attivita()
        eventi = att._eventi()
        per_impegno = _ids_degli_impegni(eventi, _cercati(conv_id, catture))
        if not per_impegno:
            return {}
        tutte = att._carica_di([i for ii in per_impegno.values() for i in ii], eventi)
    except Exception:  # noqa: BLE001
        return {}
    out: dict[str, dict] = {}
    for imp, ids in per_impegno.items():
        vive = [tutte[i] for i in ids if i in tutte and not tutte[i].get("eliminata")]
        if vive:
            t = vive[-1]
            out[imp] = {
                "id": t["id"],
                "titolo": t.get("titolo") or "",
                "stato": t.get("stato") or "",
            }
        elif any(i in tutte for i in ids):
            out[imp] = {"eliminata": True}
    return out


def _schema_temi() -> Any | None:
    ""

    m = sys.modules.get("xs_temi_schema")
    if m is not None:
        return m
    try:
        spec = importlib.util.spec_from_file_location(
            "xs_temi_schema", TOOLS / "cross-source" / "xs_temi_schema.py"
        )
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001
        return None
    sys.modules["xs_temi_schema"] = m
    return m


def file_dei_temi(conv_id: str, catture: list[str] | None = None) -> dict | None:
    ""


    X = _schema_temi()
    if X is None:
        return None
    for cid in _cercati(conv_id, catture):
        if not cid.startswith("c:"):
            continue
        d = X.leggi_file(cid, radice())
        if d is not None:
            return d
    return None


def _riservati_nell_app() -> bool:
    ""

    try:
        import sb_progetti_comandi  # noqa: PLC0415 only when a topic touches a reserved one

        return bool(sb_progetti_comandi._riservati_nell_app())
    except Exception:  # noqa: BLE001
        return False


def progetti_dei_temi(tema_ids: list[str]) -> dict[str, list[dict]]:
    ""




    if not tema_ids:
        return {}
    try:
        import sb_progetti as SP  # noqa: PLC0415 only when the recording has topics

        P = SP.proiezione(SP.eventi())
        ix = SP.Indice(P)
    except Exception:  # noqa: BLE001 a register that cannot be read does not stop the card
        return {}
    nell_app: bool | None = None
    out: dict[str, list[dict]] = {}
    for tid in tema_ids:
        voci = []
        for pid, d in ix.abbina_dett([f"tema:{tid}"]).items():
            confermato = d.get("forza", 0) > SP.FORZA_DEBOLE
            riservato = bool(SP._riservato_su(P, pid))
            if riservato:
                if nell_app is None:
                    nell_app = _riservati_nell_app()
                if not nell_app:
                    voci.append({"id": "", "nome": T.t("tema_progetto_riservato"),
                                 "confermato": confermato, "riservato": True})
                    continue
            voci.append({"id": pid, "nome": str((P.get(pid) or {}).get("nome") or pid),
                         "confermato": confermato, "riservato": riservato})
        for v in voci:
            v["parola"] = T.t("tema_confermato" if v["confermato"] else "tema_proposto")
        voci.sort(key=lambda v: (not v["confermato"], v["nome"].lower()))
        out[tid] = voci
    return out


def progetto_della_task(progetti: list[dict]) -> str | None:
    ""

    confermati = [p for p in progetti if p.get("confermato") and p.get("id")]
    return confermati[0]["id"] if len(confermati) == 1 else None


def _giorno_iso(v: Any) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def _tratti(intervalli: list, unita: str) -> str:
    ""
    pezzi = []
    for x in intervalli or []:
        if not isinstance(x, list | tuple) or len(x) != 2:
            continue
        try:
            a, b = float(x[0]), float(x[1])
        except (TypeError, ValueError):
            continue
        if unita == "battute":
            da, fino = int(a), int(b)
        else:
            da, fino = int(a // 60), int(-(-b // 60))
        pezzi.append(str(da) if da == fino else f"{da}-{fino}")
    if not pezzi:
        return ""
    return T.t("tema_battute" if unita == "battute" else "tema_minuti", tratti=", ".join(pezzi))


def _dove_dell_impegno(minuto: Any, unita: str) -> str:
    ""
    try:
        n = float(minuto)
    except (TypeError, ValueError):
        return ""
    if unita == "battute":
        return T.t("impegno_battuta", numero=str(int(n)))
    return T.t("impegno_minuto", ora=_ora_battuta(n))


def _nome_di_chi(chi: str, nomi: dict[str, str]) -> str:
    ""
    chi = (chi or "").strip()
    nome = nomi.get(chi) or chi
    if nome and (_e_owner(nome) or _e_owner_etichetta(nome)):
        return T.t("tu")
    return nome


def _impegno_a_vista(i: dict, unita: str, nomi: dict[str, str], task: dict | None) -> dict:
    chi = _nome_di_chi(i.get("chi") or "", nomi)
    a_chi = _nome_di_chi(i.get("a_chi") or "", nomi)
    entro = _giorno_iso(i.get("entro"))
    dove = _dove_dell_impegno(i.get("minuto_s"), unita)
    nota = [x for x in (
        T.t("impegno_chi_a", chi=chi, a_chi=a_chi) if chi and a_chi else chi,
        T.t("impegno_entro", data=sb_forma.data(entro, anno=True)) if entro else "",
        dove,
    ) if x]
    out = {
        "id": i.get("impegno_id") or "",
        "che_cosa": i.get("che_cosa") or "",
        "chi": chi,
        "a_chi": a_chi,
        "entro": entro.isoformat() if entro else "",
        "minuto_s": i.get("minuto_s"),
        "dove": dove,
        "confidenza": i.get("confidenza") or "",
        "nota": " · ".join(nota),
        "gesto": "",
    }
    if task and task.get("id"):
        out["task"] = task
    elif not (task or {}).get("eliminata") and out["id"]:
        out["gesto"] = GESTO_IMPEGNO
    return out


def temi_a_vista(conv_id: str, catture: list[str] | None = None) -> dict | None:
    ""




    d = file_dei_temi(conv_id, catture)
    if d is None:
        return None
    unita = d.get("unita_confini") or "secondi"
    vivi = [t for t in d.get("temi") or [] if not t.get("superato_da")]
    vivi.sort(key=lambda t: (t.get("ordine") or 0, (t.get("intervalli") or [[0]])[0][0]))
    di_lavoro = [t["tema_id"] for t in vivi if not t.get("delicato") and t.get("tema_id")]
    progetti = progetti_dei_temi(di_lavoro)
    con_impegni = any(t.get("impegni") for t in vivi if not t.get("delicato"))
    task = _task_degli_impegni(conv_id, list(catture or [])) if con_impegni else {}
    elenco = []
    for t in vivi:
        riga = {
            "id": t.get("tema_id") or "",
            "titolo": t.get("titolo") or T.t("tema_senza_titolo"),
            "tratti": _tratti(t.get("intervalli") or [], unita),
            "da_s": (t.get("intervalli") or [[None]])[0][0],
            "delicato": bool(t.get("delicato")),
        }
        if t.get("delicato"):

            riga.update({"tipo": "personale", "riassunto": "", "decisioni": [], "impegni": [],
                         "progetti": [], "nota": T.t("tema_delicato")})
            elenco.append(riga)
            continue
        nomi = {
            (v.get("voce") or "").strip(): (v.get("nome") or "").strip()
            for v in t.get("chi_ne_parla") or []
            if (v.get("voce") or "").strip() and (v.get("nome") or "").strip()
        }
        riga.update({
            "tipo": t.get("tipo") or "",
            "riassunto": t.get("riassunto") or "",
            "decisioni": [
                {"testo": x.get("testo") or "", "chi": _nome_di_chi(x.get("chi") or "", nomi)}
                for x in t.get("decisioni") or [] if x.get("testo")
            ],
            "impegni": [
                _impegno_a_vista(i, unita, nomi, task.get(i.get("impegno_id") or ""))
                for i in t.get("impegni") or [] if i.get("che_cosa")
            ],
            "progetti": progetti.get(t.get("tema_id") or "", []),
            "nota": "",
        })
        elenco.append(riga)
    return {
        "n": len(elenco),
        "frase": T.conta("temi_n", len(elenco)),
        "avviso": T.t("temi_proposti"),
        "unita": unita,
        "letto_il": d.get("letto_il") or "",
        "elenco": elenco,
    }


def _risolvi(ix: Indice, ident: str) -> str | None:
    ""
    ident = (ident or "").strip()
    if not ident:
        return None
    if ident.startswith("ep_"):
        cid = ix.cattura_di_episodio(ident)
        return ix.conversazione_di(cid) if cid else None
    if ix.conversazione(ident):
        return ident
    cattura = S.cattura_di(ident)
    return ix.conversazione_di(cattura)







FRASI_PERCHE = {
    "testo_attio": ("perche_testo_attio", "Testo da Attio, che per le chiamate viene prima.",
                    "Text from Attio, which comes first for calls."),
    "testo_attio_testa": ("perche_testo_attio_testa",
                          "Testo da Attio. I primi {durata} da Tactiq, perché Attio è entrato dopo.",
                          "Text from Attio. The first {durata} from Tactiq, because Attio joined later."),
    "testo_attio_coda": ("perche_testo_attio_coda",
                         "Testo da Attio. Gli ultimi {durata} da Tactiq, perché Attio è uscito prima.",
                         "Text from Attio. The last {durata} from Tactiq, because Attio left early."),
    "testo_attio_mezzo": ("perche_testo_attio_mezzo", "Testo da Attio. {durata} a metà da Tactiq, quando Attio non c'era.",
                          "Text from Attio. {durata} in the middle from Tactiq, while Attio was out."),
    "testo_tactiq": ("perche_testo_tactiq", "Testo da Tactiq, perché Attio non c'era.",
                     "Text from Tactiq, because Attio wasn't there."),
    "testo_plaud_lingua": ("perche_testo_plaud_lingua", "Testo da Plaud, perché Tactiq ha scritto in un'altra lingua.",
                           "Text from Plaud, because Tactiq wrote in another language."),
    "testo_plaud_piu_parole": ("perche_testo_plaud_piu_parole", "Testo da Plaud, che qui ha preso più parole di Tactiq.",
                               "Text from Plaud, which caught more words than Tactiq here."),
    "testo_plaud_solo": ("perche_testo_plaud_solo", "Testo da Plaud, l'unico che ha registrato le parole.",
                         "Text from Plaud, the only one that recorded the words."),
    "testo_di_owner": ("perche_testo_di_owner", "Testo da {fonte}, scelto da te.", "Text from {fonte}, chosen by you."),
    "testo_altro": ("perche_testo_altro", "Testo da {fonte}.", "Text from {fonte}."),
    "testo_altro_lingua": ("perche_testo_altro_lingua",
                           "Testo da {fonte}, perché Tactiq ha scritto in un'altra lingua, tutto o in parte.",
                           "Text from {fonte}, because Tactiq wrote in another language, all of it or in part."),

    "testo_tactiq_lingua_solo": ("testo_tactiq_lingua_solo", "Testo da Tactiq, l'unico che c'è, scritto in un'altra lingua.",
                                 "Text from Tactiq, the only one there is, written in another language."),
    "voci_tactiq_meet": ("voci_tactiq_meet", "Voci da Tactiq, coi nomi della riunione.",
                         "Voices from Tactiq, with the names from the meeting."),
    "pezzi_plaud": ("perche_pezzi_plaud", "{durata} da Plaud, quando la chiamata non veniva trascritta.",
                    "{durata} from Plaud, while the call wasn't being transcribed."),
    "pezzo_segnato": ("perche_pezzo_segnato", "{durata} da Tactiq in un'altra lingua, l'unico testo di quel tratto.",
                      "{durata} from Tactiq in another language, the only text for that stretch."),
    "voci_parlato": ("perche_voci_parlato", "Voci da {fonte}, perché Plaud ha registrato solo {durata}.",
                     "Voices from {fonte}, because Plaud recorded only {durata}."),
    "voci_di_owner": ("perche_voci_di_owner", "Voci da {fonte}, scelte da te.", "Voices from {fonte}, chosen by you."),
    "audio_da": ("perche_audio_da", "Si ascolta da {fonte}.", "Playing from {fonte}."),
    "audio_di_owner": ("perche_audio_di_owner", "Audio da {fonte}, scelto da te.", "Audio from {fonte}, chosen by you."),
}

FRASI_RIGHE_TEMPO = {
    "anche_prima": ("tempo_anche_prima", "{fonte} ha registrato anche {durata} prima",
                    "{fonte} also recorded {durata} before"),
    "anche_dopo": ("tempo_anche_dopo", "{fonte} ha registrato anche {durata} dopo la fine",
                   "{fonte} also recorded {durata} after the end"),
    "cominciato_dopo": ("tempo_cominciato_dopo", "{fonte} ha cominciato {durata} dopo", "{fonte} started {durata} later"),
    "fermato_prima": ("tempo_fermato_prima", "{fonte} si è fermato {durata} prima della fine",
                      "{fonte} stopped {durata} before the end"),
    "silenzio_inizio": ("tempo_silenzio_inizio", "{fonte} ha registrato {durata} di silenzio all'inizio",
                        "{fonte} recorded {durata} of silence at the start"),
    "silenzio_fine": ("tempo_silenzio_fine", "{fonte} ha registrato anche {durata} di silenzio alla fine",
                      "{fonte} also recorded {durata} of silence at the end"),
    "orario_spostato": ("tempo_orario_spostato",
                        "L'orario di {fonte} era sbagliato di {durata}, qui è messo all'ora delle parole",
                        "{fonte}'s time was off by {durata}, here it's placed at the time of the words"),
}


FRASI_CANDIDATO = {
    "testo_tactiq_lingua": ("perche_forse_lingua",
                            "Stessa ora e stesse persone, ma Tactiq ha scritto in un'altra lingua e le parole non si "
                            "possono confrontare.",
                            "Same time and same people, but Tactiq wrote in another language, so the words can't be "
                            "compared."),
    "testo_corto": ("perche_forse_corto", "Stessa ora e stesse persone, ma c'è troppo poco testo per provarlo.",
                    "Same time and same people, but there's too little text to prove it."),
    "titolo_stesso_giorno": ("perche_titolo_stesso_giorno", "stesso giorno e titolo simile", "same day and similar title"),
    "stessa_ora": ("perche_stessa_ora", "stessa ora", "same time"),
    "nomi_nel_tempo": ("perche_nomi_nel_tempo", "le stesse persone parlano negli stessi momenti",
                       "the same people speak at the same moments"),
}

FRASI_CANDIDATO_INTERE = {
    "testo_tactiq_lingua": ("forse_lingua",
                            "Forse la stessa. Stessa ora e stesse persone, ma Tactiq ha scritto in un'altra lingua e le "
                            "parole non si possono confrontare.",
                            "Maybe the same. Same time and same people, but Tactiq wrote in another language, so the "
                            "words can't be compared."),
    "testo_corto": ("forse_corto", "Forse la stessa. Stessa ora e stesse persone, ma c'è troppo poco testo per provarlo.",
                    "Maybe the same. Same time and same people, but there's too little text to prove it."),
}

PAROLE_RUOLO = {
    "testo": ("segno_testo", "testo", "text"),
    "pezzi": ("ruolo_pezzi", "un pezzo del testo", "part of the text"),
    "voci": ("segno_voci", "voci", "voices"),
    "audio": ("segno_audio", "audio", "audio"),
}

TIPI_SCELTA_DI_OWNER = ("testo", "audio", "principale")


def _righe_legami() -> list[dict]:
    ""
    righe: list[dict] = []
    try:
        with open(S.percorso("legami"), encoding="utf-8") as f:
            for riga in f:
                try:
                    r = json.loads(riga)
                except ValueError:
                    continue
                if isinstance(r, dict):
                    righe.append(r)
    except OSError:
        return []
    return righe


def _scelte_di_owner(righe: list[dict], catture: list[str]) -> list[dict]:
    ""

    ritirate = {r.get("rif") for r in righe if r.get("tipo") == "ritira"}
    per_tipo: dict[str, dict] = {}
    for r in righe:
        if (
            r.get("tipo") in TIPI_SCELTA_DI_OWNER
            and r.get("da") == "owner"
            and r.get("id") not in ritirate
            and r.get("cattura") in catture
        ):
            per_tipo[r["tipo"]] = r
    return [
        {"tipo": t, "cattura": per_tipo[t]["cattura"], "riga": per_tipo[t].get("id") or ""}
        for t in TIPI_SCELTA_DI_OWNER
        if t in per_tipo
    ]


def _minuti(secondi: float | None) -> int:
    try:
        return int(round(float(secondi or 0) / 60))
    except (TypeError, ValueError):
        return 0


def _ruoli_di(v: dict, catture: dict[str, dict], recenti: list[dict]) -> dict:
    ""


    r = {
        "testo_da": v.get("testo_da") or "",
        "testo_pezzi": [p for p in (v.get("testo_pezzi") or []) if isinstance(p, dict)],
        "testo_motivo": v.get("testo_motivo") or "",
        "testo_scelto_da": v.get("testo_scelto_da") or "",
        "voci_da": v.get("principale") or "",
        "voci_motivo": v.get("voci_motivo") or "",
        "audio_da": v.get("audio_da") or "",
        "audio_motivo": v.get("audio_motivo") or "",
        "audio_scelto_da": v.get("audio_scelto_da") or "",
        "da_confermare": [x for x in (v.get("ruoli_da_confermare") or []) if isinstance(x, str)],
    }
    ritirate = {x.get("rif") for x in recenti if x.get("tipo") == "ritira"}
    for x in recenti:
        if x.get("da") != "owner" or x.get("id") in ritirate or x.get("cattura") not in catture:
            continue
        if x.get("tipo") == "testo":
            r.update(
                testo_da=x["cattura"],
                testo_pezzi=[],
                testo_motivo="testo_di_owner",
                testo_scelto_da="owner",
            )
        elif x.get("tipo") == "audio":
            r.update(audio_da=x["cattura"], audio_motivo="audio_di_owner", audio_scelto_da="owner")
    return r


def _parola_di(cid: str, catture: dict[str, dict]) -> str:
    c = catture.get(cid) or {}
    fonte = c.get("fonte") or S.fonte_di(cid)
    canale = c.get("canale") or ""
    return _parola_strumento(fonte, canale)


def _parola_strumento(fonte: str, canale: str) -> str:
    ""
    if fonte == "email" and canale:
        nome = _nome_servizio(canale)
        if nome:
            return nome
    return _parola_fonte(fonte, canale if fonte == "gdrive" else "")


def _nome_servizio(chiave: str) -> str:
    try:
        from audio import au_servizi

        s = au_servizi.PER_CHIAVE.get(chiave)
        return s.nome if s is not None else ""
    except Exception:  # noqa: BLE001
        return ""


def _pezzi_a_vista(r: dict, catture: dict[str, dict]) -> list[dict]:
    ""












    out = []
    testo_da = r.get("testo_da") or ""
    partenza = catture.get(testo_da) or {}
    limiti = [
        (0.0, partenza.get("durata_s")),
        (partenza.get("parlato_da_s"), partenza.get("parlato_a_s")),
    ]
    for p in r["testo_pezzi"]:
        cid = p.get("cattura") or ""
        c = catture.get(cid) or {}
        fonte = c.get("fonte") or S.fonte_di(cid)
        canale = c.get("canale") or ""
        da0, a0 = p.get("da_s"), p.get("a_s")
        da, a = float(da0 or 0), float(a0 or 0)
        if cid == testo_da:
            for lo, hi in limiti:
                if isinstance(lo, int | float) and isinstance(hi, int | float) and hi > lo:
                    da, a = max(da, float(lo)), min(a, float(hi))
        a = max(a, da)
        secondi = a - da
        minuti = _minuti(secondi)
        parola = _parola_strumento(fonte, canale)
        out.append({
            "cattura": cid,
            **_fonte(fonte, canale if fonte == "gdrive" else "", canale),
            "parola": parola,
            "da_s": round(da, 3) if da0 is not None else None,
            "a_s": round(a, 3) if a0 is not None else None,
            "da_s_indice": da0,
            "a_s_indice": a0,
            "minuti": minuti,
            "motivo": p.get("motivo") or "",
            "segnato": bool(p.get("segnato")),
            "secondi": secondi,
            "etichetta": _p("pezzo_di", "{fonte} {durata}", "{fonte} {durata}", fonte=parola,
                            durata=_durata(secondi)),
        })
    return out


def _frasi_perche(r: dict, catture: dict[str, dict], pezzi: list[dict]) -> list[dict]:
    ""
    out: list[dict] = []

    def frase(chiave: str, **kw: Any) -> None:
        voce = FRASI_PERCHE.get(chiave)
        if voce:
            out.append({"chiave": chiave, "frase": _p(*voce, **kw)})

    def secondi(pp: list[dict]) -> float:

        return sum(
            float(p["secondi"])
            if isinstance(p.get("secondi"), int | float)
            else float(p.get("a_s") or 0) - float(p.get("da_s") or 0)
            for p in pp
        )

    altri = [p for p in pezzi if p["cattura"] != r["testo_da"]]
    motivo = r["testo_motivo"]
    solo = _solo_tactiq_altra_lingua(r, catture)
    if solo:

        frase("testo_tactiq_lingua_solo")
        if r["voci_da"] == r["testo_da"] and not r["voci_motivo"]:
            frase("voci_tactiq_meet")
    elif motivo in ("testo_attio_testa", "testo_attio_coda", "testo_attio_mezzo"):
        quale = motivo.rsplit("_", 1)[1]
        s = secondi([p for p in altri if p["motivo"] == quale]) or secondi(altri)
        frase(motivo, durata=_durata(s), fonte=_parola_di(r["testo_da"], catture))
    elif motivo:
        frase(motivo, fonte=_parola_di(r["testo_da"], catture))
    plaud = secondi([p for p in altri if p["fonte"] == "plaud" and not p["segnato"]])
    if plaud:
        frase("pezzi_plaud", durata=_durata(plaud))
    segnati = secondi([p for p in altri if p["segnato"]])
    if segnati:
        frase("pezzo_segnato", durata=_durata(segnati))
    if r["voci_motivo"]:
        plaud_min = max(
            (
                int(c.get("minuti_parlati") or 0)
                for c in catture.values()
                if c.get("fonte") == "plaud"
            ),
            default=0,
        )
        frase(
            r["voci_motivo"],
            fonte=_parola_di(r["voci_da"], catture),
            durata=_durata(plaud_min * 60),
        )
    if r["audio_motivo"]:
        frase(r["audio_motivo"], fonte=_parola_di(r["audio_da"], catture))
    return out


def _solo_tactiq_altra_lingua(r: dict, catture: dict[str, dict]) -> bool:
    ""

    p = catture.get(r.get("testo_da") or "") or {}
    if (p.get("fonte") or S.fonte_di(r.get("testo_da") or "")) != "tactiq" or not p.get(
        "segno_testo"
    ):
        return False
    return not any(_ha_testo(c) for cid, c in catture.items() if cid != r["testo_da"])


def _riquadro_solo_tactiq(r: dict, catture: dict[str, dict], candidati: list[dict]) -> list[dict]:
    ""



    if not _solo_tactiq_altra_lingua(r, catture):
        return []
    if (catture.get(r["testo_da"]) or {}).get("segno_testo") != "sbagliata":
        return []
    voci = []
    if not candidati:
        voci.append(("solo_tactiq_nessuna_altra", "Nessun altro strumento ha registrato questa chiamata, il testo di "
                     "Tactiq è l'unico.", "No other tool recorded this call, Tactiq's text is the only one."))
    forse_con_audio = next(
        (cd for cd in candidati if (cd.get("audio") or "") in ("sul_mac", "nella_fonte")), None
    )
    if not any(c.get("audio") in ("sul_mac", "nella_fonte") for c in catture.values()):
        if forse_con_audio is not None:

            voci.append(("solo_tactiq_audio_forse", "L'audio forse c'è, su {fonte}, nella registrazione che potrebbe essere "
                         "la stessa.", "The audio may be there, in {fonte}, in the recording that may be the same one.",
                         forse_con_audio.get("parola") or ""))
        else:
            voci.append(("solo_tactiq_senza_audio", "L'audio di questa chiamata non c'è da nessuna parte.",
                         "The audio of this call isn't anywhere."))
    voci.append(("solo_tactiq_chi_parla", "Chi parla e quando restano giusti, i nomi vengono dalla piattaforma.",
                 "Who speaks and when stay right, the names come from the platform."))
    voci.append(("solo_tactiq_parole", "Le parole invece sono venute male, in un'altra lingua.",
                 "The words came out wrong, in another language."))
    voci.append(("solo_tactiq_ricerca_dopo", "Nella ricerca queste righe vengono dopo le altre.",
                 "In search these lines come after the others."))
    return [
        {"chiave": v[0], "frase": _p(v[0], v[1], v[2], fonte=v[3] if len(v) > 3 else "")}
        for v in voci
    ]


def _perche(r: dict, catture: dict[str, dict], pezzi: list[dict], scelte: list[dict]) -> dict:
    ""
    frasi = _frasi_perche(r, catture, pezzi)
    da_conf = list(r["da_confermare"])
    return {
        "testo_da": r["testo_da"],
        "testo_motivo": r["testo_motivo"],
        "testo_scelto_da": r["testo_scelto_da"],
        "voci_da": r["voci_da"],
        "voci_motivo": r["voci_motivo"],
        "audio_da": r["audio_da"],
        "audio_motivo": r["audio_motivo"],
        "audio_scelto_da": r["audio_scelto_da"],
        "da_confermare": da_conf,
        "sicura": not da_conf,
        "frasi": frasi,
        "frase": " ".join(f["frase"] for f in frasi),
        "frase_da_confermare": _p("perche_da_confermare", "Scelta automatica, da guardare.",
                                  "Automatic choice, worth a look.") if da_conf else "",
        "come_sceglie": _p("azione_come_sceglie", "Come sceglie", "How it chooses"),
        "scelte_di_owner": scelte,

        "caso": (
            "solo_tactiq_altra_lingua"
            if _solo_tactiq_altra_lingua(r, catture)
            and (catture.get(r["testo_da"]) or {}).get("segno_testo") == "sbagliata"
            and not any(c.get("audio") in ("sul_mac", "nella_fonte") for c in catture.values())
            else ""
        ),


        "unione": "",
        "torna_automatica": _p("azione_torna_automatica", "Torna alla scelta automatica",
                               "Back to the automatic choice") if scelte else "",
        "gesti": ["automatica"] if scelte else [],
    }


def _ha_testo(c: dict) -> bool:
    ""
    if (c.get("stato_fonte") or "") in STATI_SENZA_PARLATO:
        return False

    return (c.get("tempi") or "nessuno") != "nessuno" or (
        (c.get("stato_fonte") or "") == "trascritta" and bool(c.get("testo_in"))
    )


def _arricchisci_catture(aperte: list[dict], catture: dict[str, dict], r: dict, pezzi: list[dict],
                         allineamenti: dict[str, tuple[float | None, str]], legami: dict[str, dict]) -> None:
    ""

    da_pezzi = {p["cattura"] for p in pezzi if p["cattura"] != r["testo_da"]}
    composto = len({p["cattura"] for p in pezzi}) > 1
    con_audio = [cid for cid, c in catture.items() if c.get("audio") in ("sul_mac", "nella_fonte")]
    for a in aperte:
        c = catture.get(a["id"]) or {}
        segno = c.get("segno_testo") or ""
        segni = c.get("segni_testo") if isinstance(c.get("segni_testo"), dict) else {}
        ruoli = [
            k
            for k, si in (
                ("testo", a["id"] == r["testo_da"]),
                ("pezzi", a["id"] in da_pezzi),
                (
                    "voci",
                    a["id"] == r["voci_da"]
                    and (c.get("stato_fonte") or "") not in STATI_SENZA_PARLATO,
                ),
                ("audio", a["id"] == r["audio_da"]),
            )
            if si
        ]
        scarto, come = allineamenti.get(a["id"], (None, ""))
        a.update({
            "segno_testo": segno,
            "segno_parola": _parola_segno_testo(segno),
            "finestre_segnate": list(segni.get("finestre") or []) if segno == "in_parte" else [],
            "lingua_letta": c.get("lingua_letta") or "",
            "minuti_parlati": c.get("minuti_parlati"),
            "parlato_da_s": c.get("parlato_da_s"),
            "parlato_a_s": c.get("parlato_a_s"),
            "scarto_s": scarto,
            "allineata": come,
            "ruoli": ruoli,
            "ruoli_parola": " · ".join(_p(*PAROLE_RUOLO[k]) for k in ruoli),
            "con_te": c.get("con_te") or "",
            "senza_parlato": (c.get("stato_fonte") or "") in STATI_SENZA_PARLATO,
            "di_altri": bool(c.get("di_altri")),
        })


        gesti = []
        if (
            _ha_testo(c)
            and (a["id"] != r["testo_da"] or composto)
            and not (a["id"] == r["testo_da"] and r["testo_scelto_da"] == "owner")
        ):
            gesti.append("usa_testo")
        if len(con_audio) > 1 and a["id"] in con_audio and a["id"] != r["audio_da"]:
            gesti.append("usa_audio")
        a["gesti_ruoli"] = gesti
        metodo = (legami.get(a["id"]) or {}).get("metodo") or ""
        voce_metodo = {
            "turni": ("perche_unite_turni",
                      "Unite da sole. Tactiq ha scritto in un'altra lingua, ma chi parla e quando coincide con {fonte}.",
                      "Merged automatically. Tactiq wrote in another language, but who speaks and when matches {fonte}."),
            "stesso_documento": ("perche_stesso_documento", "unite perché sono lo stesso documento",
                                 "merged because they're the same document"),
            "titolo_e_giorno": ("perche_titolo_e_giorno", "unite perché hanno lo stesso titolo lo stesso giorno",
                                "merged because they have the same title on the same day"),

            "stessa_riunione": ("perche_stessa_riunione", "unite perché sono la stessa riunione di Meet",
                                "merged because they're the same Meet meeting"),
        }.get(metodo)
        if voce_metodo:
            altra = (legami.get(a["id"]) or {}).get("altra") or ""
            a["perche_parola"] = _p(
                *voce_metodo, strumento=_parola_di(altra, catture) if altra else ""
            )


def _righe_tempo(ix: Indice, conv_id: str, v: dict, catture: dict[str, dict]) -> list[dict]:
    ""

    righe: list[dict] = []
    if "righe_tempo" in ix.tabelle:
        righe = ix.righe(
            "SELECT cattura, chiave, secondi FROM righe_tempo WHERE conversazione = ? ORDER BY cattura, chiave",
            (conv_id,),
        )
    if not righe:
        righe = [x for x in (v.get("righe_tempo") or []) if isinstance(x, dict)]
    out = []
    for x in righe:
        voce = FRASI_RIGHE_TEMPO.get(x.get("chiave") or "")
        cid = x.get("cattura") or ""
        if not voce or cid not in catture:
            continue
        c = catture[cid]
        parola = _parola_di(cid, catture)
        out.append({
            "cattura": cid,
            "fonte": c.get("fonte") or S.fonte_di(cid),
            "parola": parola,
            "chiave": x["chiave"],
            "secondi": x.get("secondi"),

            "frase": (
                T.riga_tempo(x["chiave"], parola, x.get("secondi"))
                if hasattr(T, "riga_tempo")
                else _p(*voce, fonte=parola, durata=_durata(x.get("secondi")))
            ),
        })
    return out


def _allineamenti(ix: Indice, conv_id: str, v: dict) -> dict[str, tuple[float | None, str]]:
    ""

    out: dict[str, tuple[float | None, str]] = {}
    if "allineamenti" in ix.tabelle:
        for x in ix.righe(
            "SELECT cattura, scarto_s, come FROM allineamenti WHERE conversazione = ?", (conv_id,)
        ):
            out[x["cattura"]] = (x.get("scarto_s"), x.get("come") or "")
    if not out:
        for x in v.get("allineamenti") or []:
            if isinstance(x, dict) and x.get("cattura"):
                out[x["cattura"]] = (x.get("scarto_s"), x.get("come") or "")
        if v.get("testo_da"):
            out.setdefault(v["testo_da"], (0.0, "partenza"))
    return out


def _riassunti(catture: dict[str, dict]) -> list[dict]:
    ""

    senza = [c for c in catture.values() if (c.get("stato_fonte") or "") in STATI_SENZA_PARLATO]
    solo = len(senza) == len(catture)
    out = []
    for c in sorted(senza, key=lambda x: x.get("id") or ""):
        parola = _parola_di(c["id"], catture)
        sf = c.get("stato_fonte") or ""
        if sf == "solo_chat":

            frase = (
                _p("solo_chat_aperta", "Questa è la chat della riunione, la registrazione non c'è.",
                   "This is the meeting chat, there's no recording.")
                if solo
                else _p("anche_chat", "C'è anche la chat della riunione.", "There's also the meeting chat.")
            )
        elif not solo:
            frase = _p(
                "anche_riassunto",
                "C'è anche il riassunto di {fonte}.",
                "There's also the {fonte} summary.",
                strumento=parola,
            )
        elif sf == "solo_avviso" and (c.get("con_te") or "") == "si":
            frase = _p(
                "solo_avviso_tuo",
                "La trascrizione sta nel tuo {fonte}.",
                "The transcript is in your {fonte}.",
                strumento=parola,
            )
        elif sf == "solo_avviso":
            frase = _p(
                "solo_avviso_altra_persona",
                "La trascrizione sta nel {fonte} di un'altra persona.",
                "The transcript is in another person's {strumento}.",
                strumento=parola,
            )
        else:
            frase = _p(
                "solo_riassunto_aperta",
                "Questo è il riassunto di {fonte}, la registrazione non c'è.",
                "This is the {strumento} summary, there's no recording.",
                strumento=parola,
            )
        out.append({"cattura": c["id"], **_fonte(c.get("fonte") or S.fonte_di(c["id"]), "", c.get("canale") or ""),
                    "parola": parola, "stato_fonte": sf, "frase": frase})
    return out


def _frasi_candidato(motivo: str) -> tuple[str, str]:
    ""
    if motivo == "parlato_in_parte":
        f = _p("perche_parlato_in_parte", "qualche parola in comune, non abbastanza per unirle",
               "some words in common, not enough to merge them")
        return f, f
    voce = FRASI_CANDIDATO.get(motivo)
    if voce is None:
        f = T.t("perche_orario")
        return f, f
    coda = _p(*voce)
    intera = FRASI_CANDIDATO_INTERE.get(motivo)
    return coda, (_p(*intera) if intera else coda)


def _trascrizione_aperta(conv_id: str, principale: str, con_testo: list[str], ruoli: dict, pezzi: list[dict],
                        aperte: list[dict], ascolto: dict) -> dict:
    ""


    testo_da = ruoli.get("testo_da") or ""
    composto = len({p["cattura"] for p in pezzi}) > 1
    scelto = conv_id if composto else ""



    chat = [
        a["id"]
        for a in aperte
        if (a.get("stato_fonte") or "") == "solo_chat" and a["id"] not in con_testo
    ]
    return {


        "da": principale if principale in con_testo else (con_testo[0] if con_testo else ""),
        "scelte": [*con_testo, *chat],
        "chat": chat,
        "testo_da": testo_da if testo_da in con_testo else "",
        "scelto": scelto,
        "etichetta_scelto": _p("linguetta_come_scelto", "Come scelto", "As chosen"),


        "frase_senza_testo": _frase_senza_testo(aperte, ascolto),
    }


def apri(ident: str, oggi: datetime.date | None = None) -> dict:
    generato = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    con = _apri_indice()
    if con is None:
        return _senza_indice(generato)
    try:
        ix = Indice(con)
        conv_id = _risolvi(ix, ident)
        v = ix.conversazione(conv_id) if conv_id else None
        if v is None:
            return {"ok": False, "versione_risposta": VERSIONE_RISPOSTA, "generato": generato,
                    "errore": "non_trovata", "frase": T.t("errore_lettura"), "testi": T.testi()}
        membri = ix.membri([conv_id])
        recenti = _legami_recenti(ix.giro().get("legami_fino_a"))
        staccate = _staccate_da_poco(recenti, [m["cattura"] for m in membri])
        membri = [m for m in membri if m["cattura"] not in staccate]
        catture = ix.catture([m["cattura"] for m in membri])
        principale = v.get("principale") or ""
        tutte_le_voci = ix.voci(list(catture))
        da_voci = _catture_delle_voci(principale, membri, catture)
        voci = sorted(
            (x for x in tutte_le_voci if x["cattura_id"] in da_voci),
            key=lambda x: (da_voci.index(x["cattura_id"]), x.get("voce") or ""),
        )
        persone = ix.persone([conv_id])
        riga = _riga(v, membri, catture, persone, voci, oggi)
        legami_righe = _legami_per_cattura(membri)
        aperte = [
            _cattura_aperta(catture[m["cattura"]], m, legami_righe.get(m["cattura"]))
            for m in sorted(membri, key=lambda m: (m.get("ruolo") != "principale", m["cattura"]))
            if m["cattura"] in catture
        ]

        nomi_voci = {(x.get("nome") or "").lower() for x in voci}


        cerano, giorno = [], []
        for c in catture.values():
            dal_calendario = 0
            for p in c.get("presenti") or []:
                if not isinstance(p, dict):
                    continue
                nome = p.get("nome") or ""
                if p.get("da") == "calendario":
                    dal_calendario += 1
                elif nome and nome.lower() not in nomi_voci and not _e_owner(nome):
                    cerano.append({"nome": nome, "persona_id": p.get("persona_id") or "",
                                   "da": p.get("da") or "", "fonte": c.get("fonte") or ""})
            contesto = (
                (c.get("plaud") or {}).get("contesto") if isinstance(c.get("plaud"), dict) else None
            )
            eventi = [e for e in ((contesto or {}).get("eventi") or []) if isinstance(e, str)]
            invitati = int((contesto or {}).get("invitati") or dal_calendario or 0)
            for ev in eventi:
                giorno.append({"titolo": ev, "invitati": invitati, "da": "calendario"})
            if dal_calendario and not eventi:
                giorno.append({"titolo": "", "invitati": dal_calendario, "da": "calendario"})
        candidati = []
        diverse = _diverse_di_owner()
        for cd in ix.candidati(conv_id, list(catture)):
            altra = cd.get("cattura") or ""
            cc = ix.catture([altra]).get(altra) or {}
            fonte = cc.get("fonte") or S.fonte_di(altra)
            altra_conv = ix.conversazione_di(altra) or ""


            di_la = (
                {altra} | {m["cattura"] for m in ix.membri([altra_conv])} if altra_conv else {altra}
            )
            if diverse and any(frozenset((x, y)) in diverse for x in catture for y in di_la):
                continue

            frase_cd, frase_intera = _frasi_candidato(cd.get("motivo") or "")
            candidati.append({
                "cattura": altra,
                "registrazione": S.id_conversazione(ix.conversazione_di(altra) or altra),
                **_fonte(
                    fonte,
                    (cc.get("canale") or "") if fonte == "gdrive" else "",
                    cc.get("canale") or "",
                ),
                "titolo": cc.get("titolo") or "",
                "inizio": cc.get("inizio") or "",
                "motivo": cd.get("motivo") or "",

                "frase": frase_cd,
                "frase_intera": frase_intera,
                "punteggio": cd.get("punteggio"),
                "gesti": ["unisci", "diverse"],

                "audio": cc.get("audio") or "mai",
            })
        anche = _anche_in(ix, list(catture), oggi)



        con_testo = [
            c["id"]
            for c in aperte
            if (c.get("stato_fonte") or "") not in STATI_SENZA_PARLATO
            and (
                c["tempi"] != "nessuno"
                or (
                    (c.get("trascrizione") or {}).get("stato") == "pronta"
                    and (c.get("fonte") or S.fonte_di(c["id"])) in ("porta", "voicememos")
                )
            )
        ]

        ruoli = _ruoli_di(v, catture, recenti)
        if not ruoli["voci_da"]:
            ruoli["voci_da"] = principale
        pezzi = _pezzi_a_vista(ruoli, catture)
        scelte = _scelte_di_owner(_righe_legami(), list(catture))
        _arricchisci_catture(
            aperte, catture, ruoli, pezzi, _allineamenti(ix, conv_id, v), legami_righe
        )


        pc = catture.get(ruoli["audio_da"]) or catture.get(principale) or {}
        ascolto = _ascolto(pc)
        registrazione = {
            **{
                k: riga[k]
                for k in (
                    "id",
                    "titolo",
                    "titolo_da",
                    "inizio",
                    "inizio_da",
                    "quando",
                    "durata_s",
                    "durata",
                    "tipo",
                    "tipo_grado",
                    "tipo_parola",
                    "stato_nomi",
                    "stato_nomi_parola",
                    "da_vedere",
                    "legame",
                    "audio",
                )
            },
            "principale": principale,
            "chi_parla": _chi_parla(principale, voci, catture, tutte_le_voci),
            "cerano_anche": cerano,
            "il_giorno": giorno,
            "catture": aperte,
            "candidati": candidati,
            "anche_in": anche,
            "trascrizione": _trascrizione_aperta(
                conv_id, principale, con_testo, ruoli, pezzi, aperte, ascolto
            ),
            "ascolto": {**ascolto, "cattura": pc.get("id") or ""},

            "perche": {
                **_perche(ruoli, catture, pezzi, scelte),
                "riquadro": _riquadro_solo_tactiq(ruoli, catture, candidati),


                "unione": next(
                    (
                        a["perche_parola"]
                        for a in aperte
                        if (a.get("legame") or {}).get("metodo")
                        in ("turni", "stesso_documento", "titolo_e_giorno", "stessa_riunione")
                        and a.get("perche_parola")
                    ),
                    "",
                ),
            },
            "testo_pezzi": pezzi,
            "testo_partenza_inizio": (catture.get(ruoli["testo_da"]) or {}).get("inizio") or "",
            "righe_tempo": _righe_tempo(ix, conv_id, v, catture),
            "riassunti": _riassunti(catture),
            "con_te": v.get("con_te") or "",
            "durata_parlato_s": riga.get("durata_parlato_s"),
            "durata_da": riga.get("durata_da") or "",
            "durata_parlato": riga.get("durata_parlato") or "",
            "ora": riga.get("ora") or "",
            "giorno": riga.get("giorno") or "",
            "fuso": riga.get("fuso") or "",
            "fuso_parola": _parola_fuso(_dt(riga.get("inizio") or "")) if riga.get("ora") else "",
            "voci_separate": bool((catture.get(principale) or {}).get("voci_separate")),
            "resto": _resto(list(catture.values()), persone, conv_id, v.get("tipo") or ""),
            "gesti": ["fai_task", "rileggi"],


            "indice": _stato_indice(ix),
        }
        if (riga.get("tipo") or "non_so") == "non_so":

            registrazione["tipo_parola"] = _p(
                "tipo_non_si_sa_testa",
                "tipo di registrazione non riconosciuto",
                "recording type not recognized",
            )
        if staccate:
            registrazione["staccate_da_poco"] = sorted(staccate)

        temi = temi_a_vista(conv_id, list(catture))
        if temi is not None:
            registrazione["temi"] = temi
        return {"ok": True, "versione_risposta": VERSIONE_RISPOSTA, "generato": generato,
                "registrazione": registrazione, "indice": registrazione["indice"], "testi": T.testi()}
    except sqlite3.DatabaseError:
        return _senza_indice(generato)
    finally:
        con.close()



CON_AUDIO = ("sul_mac", "nella_fonte")


def _ascolto(pc: dict) -> dict:
    ""








    fonte, canale = pc.get("fonte") or "", pc.get("canale") or ""
    ha_audio = pc.get("audio") in CON_AUDIO
    if pc.get("audio") == "sul_mac" and pc.get("audio_in"):

        return {"dove": "sul_mac", "fonte": fonte, "link": "", "file": _percorso_intero(pc["audio_in"]),
                "frase": T.t("azione_ascolta"), "frase_altrove": "", "azione": "ascolta", "ha_audio": True}
    if pc.get("link_fuori"):
        dove = _dove_si_apre(fonte, canale)
        if ha_audio:
            frase = T.t("azione_ascolta_fonte", fonte=_parola_fonte(fonte, canale))

            altrove = T.t("ascolto_altrove", fonte=dove)
            if fonte == "gdrive":

                frase = _p("ascolto_apri_su", "Apri su {dove}", "Open in {dove}", dove=dove)
            azione = "ascolta"
        elif fonte == "email":

            frase = _p("ascolto_apri_messaggio", "Apri il messaggio", "Open the email")
            altrove = _p("testo_nel_messaggio", "Il testo sta nel messaggio. Si legge da lì.",
                         "The text is in the email. Read it there.")
            azione = "apri"
        else:

            frase = _p("ascolto_apri_su", "Apri su {dove}", "Open in {dove}", dove=dove)
            altrove = _p("testo_altrove", "Il testo sta su {dove}. Si legge da lì.",
                         "The text is in {dove}. Read it there.", dove=dove)
            azione = "apri"
        return {"dove": "fonte", "fonte": fonte, "link": pc["link_fuori"], "file": "", "frase": frase,
                "frase_altrove": altrove, "azione": azione, "ha_audio": ha_audio}
    return {"dove": "", "fonte": "", "link": "", "file": "", "frase": "", "frase_altrove": "", "azione": "",
            "ha_audio": ha_audio}


def _diverse_di_owner() -> set[frozenset]:
    ""

    p = S.percorso("legami")
    righe: list[dict] = []
    try:
        with open(p, encoding="utf-8") as f:
            for riga in f:
                try:
                    r = json.loads(riga)
                except ValueError:
                    continue
                if isinstance(r, dict):
                    righe.append(r)
    except OSError:
        return set()
    ritirate = {r.get("rif") for r in righe if r.get("tipo") == "ritira"}
    return {
        frozenset((r["a"], r["b"]))
        for r in righe
        if r.get("tipo") == "separate"
        and r.get("da") == "owner"
        and r.get("id") not in ritirate
        and r.get("a")
        and r.get("b")
    }


def _staccate_da_poco(recenti: list[dict], catture: list[str]) -> set[str]:
    ""
    ritirate = {r.get("rif") for r in recenti if r.get("tipo") == "ritira"}
    out = set()
    for r in recenti:
        if r.get("tipo") == "separate" and r.get("id") not in ritirate and r.get("da") == "owner":
            a, b = r.get("a"), r.get("b")
            if a in catture and b in catture:
                out.add(a)
    return out


def _legami_per_cattura(membri: list[dict]) -> dict[str, dict]:
    ""
    ids = {m.get("legame_id") for m in membri if m.get("legame_id")}
    out: dict[str, dict] = {}
    if not ids:
        return out
    p = S.percorso("legami")
    righe: dict[str, dict] = {}
    try:
        with open(p, encoding="utf-8") as f:
            for riga in f:
                try:
                    r = json.loads(riga)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("id") in ids:
                    righe[r["id"]] = r
    except OSError:
        return out
    for m in membri:
        r = righe.get(m.get("legame_id") or "")
        if r:
            out[m["cattura"]] = {"riga": r["id"], "tipo": r.get("tipo") or "",
                                 "parole_rare": (r.get("prova") or {}).get("parole_rare"),
                                 "quando": r.get("quando") or "", "da": r.get("da") or "",


                                 "metodo": (r.get("prova") or {}).get("metodo") or "",
                                 "altra": r.get("b") if r.get("a") == m["cattura"] else (r.get("a") or "")}
    return out






LETTORI = {
    "plaud": ("plaud",),
    "tactiq": ("tactiq",),
    "attio": ("attio",),
    "gdrive": ("gemini", "meet"),
    "voicememos": ("memo",),
    "porta": ("porta", "testo"),

    "email": ("posta",),
}


def _lettori_di(fonte: str) -> tuple[str, ...]:
    ""

    if fonte in LETTORI or not fonte or ":" in fonte:
        return LETTORI.get(fonte, ())
    return LETTORI.get(S.fonte_di(fonte), ())


def _modulo_lettore(nome: str) -> Any | None:
    if not nome or not nome.replace("_", "").isalnum():
        return None
    try:
        return importlib.import_module(f"audio.lettori.{nome}")

    except Exception:  # noqa: BLE001
        return None


def _lettore(cattura_id: str, nome: str = "") -> Any | None:
    ""
    if nome:
        return _modulo_lettore(nome)
    prefisso = cattura_id.split(":", 1)[0]

    for n in LETTORI.get(prefisso) or LETTORI.get(S.fonte_di(cattura_id), ()):
        mod = _modulo_lettore(n)
        e_mia = getattr(mod, "e_mia", None) if mod else None
        if mod is not None and (e_mia is None or e_mia(cattura_id)):
            return mod
    return None


def _oscura() -> Any:
    ""
    spec = importlib.util.spec_from_file_location("sb_cerca_oscura", TOOLS / "util" / "sb-cerca.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod.oscura




def _segni_interi() -> tuple[str, ...]:
    try:
        from audio import au_ruoli

        return tuple(au_ruoli.SEGNI_DOPO)
    except Exception:  # noqa: BLE001
        return ("sbagliata", "forse")


def _segnata_fn(c: dict) -> Any:
    ""

    segno = c.get("segno_testo") or ""
    if not segno:
        return lambda _da: False
    if segno in _segni_interi():
        return lambda _da: True
    segni = c.get("segni_testo") if isinstance(c.get("segni_testo"), dict) else {}
    finestre = []
    for x in segni.get("finestre") or []:
        try:
            finestre.append((float(x[0]), float(x[1])))
        except (TypeError, ValueError, IndexError):
            continue

    def dentro(da: Any) -> bool:
        try:
            t = float(da)
        except (TypeError, ValueError):
            return False
        return any(a <= t < b for a, b in finestre)

    return dentro


def _leggi_battute(cattura_id: str, c: dict) -> tuple[list[dict], str]:
    ""
    mod = _lettore(cattura_id, c.get("lettore") or "")
    if mod is None or not hasattr(mod, "testo"):
        return [], "senza_lettore"
    testo_in = c.get("testo_in") or ""
    try:


        if testo_in and "testo_in" in inspect.signature(mod.testo).parameters:
            battute = mod.testo(cattura_id, radice=radice(), testo_in=testo_in)
        else:
            battute = mod.testo(cattura_id, radice=radice())

    except Exception as e:  # noqa: BLE001
        return [], f"lettura: {type(e).__name__}"
    return [b if isinstance(b, dict) else S.a_dict(b) for b in battute or []], ""


def _ora_battuta(secondi: float) -> str:
    ""
    s = int(round(max(0.0, secondi)))
    return (
        f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"
        if s >= 3600
        else f"{s // 60:02d}:{s % 60:02d}"
    )


def _metti_ore(battute: list[dict], stimate: set[str] | frozenset[str] = frozenset()) -> None:
    ""





    tempi = [b["da_s"] for b in battute if isinstance(b.get("da_s"), int | float)]
    base = min(0.0, min(tempi)) if tempi else 0.0
    for b in battute:
        t = b.get("da_s")
        b["ora"] = _ora_battuta(float(t) - base) if isinstance(t, int | float) else ""
        b["ora_stimata"] = isinstance(t, int | float) and (b.get("cattura") or "") in stimate


def _nome_di_riga_a_vista(d: dict, v: dict | None) -> str:
    ""










    di_riga = d.get("nome") if isinstance(d.get("nome"), str) else ""
    di_riga = di_riga.strip()
    if not di_riga or not isinstance(v, dict) or v.get("grado") == "fondo":
        return ""
    nome_voce = v.get("nome") if isinstance(v.get("nome"), str) else ""
    riga_tu = _e_owner_etichetta(di_riga)
    voce_tu = _e_owner(nome_voce) or _e_owner_etichetta(nome_voce)
    if (riga_tu and voce_tu) or (
        not riga_tu and not voce_tu and S.stessa_persona(di_riga, nome_voce)
    ):
        return nome_voce if v.get("grado") in S.GRADI_SICURI_RIGA else ""
    tutte = [x for x in (v.get("nomi_righe") or []) if isinstance(x, dict)]
    k = S.chiave_nome(di_riga)
    if any(isinstance(x.get("etichetta"), str) and x["etichetta"].strip() for x in tutte):

        stesse = [x for x in tutte if S.chiave_nome(str(x.get("etichetta") or "")) == k]
    else:

        stesse = [
            x
            for x in tutte
            if isinstance(x.get("nome"), str)
            and x["nome"].strip()
            and (_e_owner_etichetta(x["nome"]) if riga_tu else S.chiave_nome(x["nome"]) == k)
        ]
    if not stesse or not all(
        isinstance(x.get("nome"), str)
        and x["nome"].strip()
        and x.get("grado") in S.GRADI_SICURI_RIGA
        for x in stesse
    ):
        return ""
    nome = stesse[0]["nome"].strip()


    nominate = {
        S.chiave_nome(p["nome"])
        for p in S.persone_di_righe(tutte)[0]
        if p["grado"] in S.GRADI_SICURI_RIGA
    }
    return nome if S.chiave_nome(nome) in nominate else ""


def _voci_per_riga(voci: list[dict]) -> dict[tuple[str, str], dict]:
    ""
    return {(v.get("cattura_id") or "", v.get("voce") or ""): v for v in voci}


def _battuta_a_vista(d: dict, oscura: Any, cattura: str, segnata: bool, da_s: Any = None) -> dict:



    di_riga = d.get("nome") if isinstance(d.get("nome"), str) else ""
    di_riga = di_riga.strip()
    chi = di_riga or (d.get("voce") or "")
    tu = _e_owner_etichetta(chi) if di_riga else _e_owner(chi)
    t = d.get("testo") or ""
    return {"voce": d.get("voce") or "", "nome": T.t("tu") if tu else chi, "tu": tu,
            "da_s": d.get("da_s") if da_s is None else da_s, "a_s": d.get("a_s"),
            "testo": oscura(t) if oscura else t,

            "cattura": cattura, "segnata": bool(segnata)}


def testo(cattura_id: str, per_assistente: bool = False) -> dict:
    ""

    cattura_id = (cattura_id or "").strip()
    if cattura_id.startswith("c:"):
        return _testo_scelto(cattura_id, per_assistente)
    base = {"ok": False, "versione_risposta": VERSIONE_RISPOSTA, "cattura": cattura_id}
    fonte = S.fonte_di(cattura_id) if ":" in cattura_id else ""
    canale = ""
    tempi, voci_sep = "nessuno", False
    c: dict = {}

    voci_c: dict[tuple[str, str], dict] = {}
    con = _apri_indice()
    if con is not None:
        try:
            ix = Indice(con)
            c = ix.catture([cattura_id]).get(cattura_id) or {}
            fonte = c.get("fonte") or fonte
            canale = c.get("canale") or ""
            tempi = c.get("tempi") or tempi
            voci_sep = bool(c.get("voci_separate"))
            voci_c = _voci_per_riga(ix.voci([cattura_id]))
        except sqlite3.DatabaseError:
            c = {}
        finally:
            con.close()
    vista = _fonte(fonte, canale if fonte == "gdrive" else "", canale)
    battute, errore = _leggi_battute(cattura_id, c)
    if errore == "senza_lettore":
        return {**base, **vista, "errore": "senza_lettore", "battute": [], "testi": T.testi(),
                "frase": T.t("senza_testo", fonte=_dove_si_apre(fonte, canale))}
    if errore:
        return {**base, **vista, "errore": errore, "battute": [],
                "frase": T.t("errore_lettura"), "testi": T.testi()}
    oscura = _oscura() if per_assistente else None
    segnata = _segnata_fn(c)
    out = [
        _battuta_a_vista(
            {**d, "nome": _nome_di_riga_a_vista(d, voci_c.get((cattura_id, d.get("voce") or "")))},
            oscura,
            cattura_id,
            segnata(d.get("da_s")),
        )
        for d in battute
    ]
    _metti_ore(out, stimate={cattura_id} if tempi == "ogni_tanto" else set())
    segno = c.get("segno_testo") or ""
    return {
        "ok": True,
        "versione_risposta": VERSIONE_RISPOSTA,
        "cattura": cattura_id,
        **vista,
        "tempi": tempi,
        "voci_separate": voci_sep,
        "battute": out,
        "da_file": True,


        "frase": (
            _p(
                "testo_chat",
                "Sono i messaggi scritti nella chat della riunione, non il parlato.",
                "These are the messages written in the meeting chat, not the speech.",
            )
            if out and (c.get("stato_fonte") or "") == "solo_chat"
            else ("" if out else T.t("manca_testo"))
        ),
        "chat": (c.get("stato_fonte") or "") == "solo_chat",
        "segno_testo": segno,
        "segno_parola": _parola_segno_testo(segno),
        "parola_battuta_segnata": _p("segno_battuta", "un'altra lingua", "another language"),
        "testi": T.testi(),
    }


def _ts(c: dict) -> float | None:
    ""
    if isinstance(c.get("inizio_ts"), int | float):
        return float(c["inizio_ts"])
    d = _dt(c.get("inizio") or "")
    return d.timestamp() if d is not None else None


def _testo_scelto(conv_id: str, per_assistente: bool = False) -> dict:
    ""



    base = {"ok": False, "versione_risposta": VERSIONE_RISPOSTA, "cattura": conv_id}
    con = _apri_indice()
    if con is None:
        return {
            **base,
            "errore": "senza_indice",
            "battute": [],
            "frase": T.t("errore_indice"),
            "testi": T.testi(),
        }
    try:
        ix = Indice(con)
        v = ix.conversazione(conv_id)
        if v is None:
            return {**base, "errore": "non_trovata", "battute": [], "frase": T.t("errore_lettura"),
                    "testi": T.testi()}
        catture = ix.catture([m["cattura"] for m in ix.membri([conv_id])])
        ruoli = _ruoli_di(v, catture, _legami_recenti(ix.giro().get("legami_fino_a")))
        allineamenti = _allineamenti(ix, conv_id, v)

        voci_c = _voci_per_riga(ix.voci(list(catture)))
    except sqlite3.DatabaseError:
        return {
            **base,
            "errore": "senza_indice",
            "battute": [],
            "frase": T.t("errore_indice"),
            "testi": T.testi(),
        }
    finally:
        con.close()
    pezzi = ruoli["testo_pezzi"] or (
        [
            {
                "cattura": ruoli["testo_da"],
                "da_s": None,
                "a_s": None,
                "motivo": "partenza",
                "segnato": False,
            }
        ]
        if ruoli["testo_da"]
        else []
    )
    partenza = catture.get(ruoli["testo_da"]) or {}
    zero = _ts(partenza)
    oscura = _oscura() if per_assistente else None
    lette: dict[str, list[dict]] = {}
    out: list[dict] = []
    errori: list[str] = []
    solo_una = len({p.get("cattura") for p in pezzi}) == 1
    for p in pezzi:
        cid = p.get("cattura") or ""
        c = catture.get(cid)
        if c is None:
            continue
        if cid not in lette:
            lette[cid], err = _leggi_battute(cid, c)
            if err:
                errori.append(f"{cid}: {err}")
        segnata = _segnata_fn(c)
        inizio = _ts(c)
        scarto = (allineamenti.get(cid) or (None, ""))[0] or 0.0
        da, a = p.get("da_s"), p.get("a_s")
        for grezza in lette[cid]:
            d = {
                **grezza,
                "nome": _nome_di_riga_a_vista(grezza, voci_c.get((cid, grezza.get("voce") or ""))),
            }
            t0 = d.get("da_s")
            if not isinstance(t0, int | float) or inizio is None or zero is None:
                if solo_una:
                    out.append(
                        _battuta_a_vista(d, oscura, cid, segnata(t0) or bool(p.get("segnato")))
                    )
                continue
            t = inizio + float(t0) + float(scarto) - zero
            if (da is None or t >= float(da)) and (a is None or t < float(a)):
                b = _battuta_a_vista(
                    d, oscura, cid, segnata(t0) or bool(p.get("segnato")), da_s=round(t, 3)
                )
                out.append(b)
    out.sort(
        key=lambda b: (b["da_s"] is None, b["da_s"] if isinstance(b["da_s"], int | float) else 0)
    )
    _metti_ore(
        out, stimate={cid for cid in lette if (catture.get(cid) or {}).get("tempi") == "ogni_tanto"}
    )
    fonti = {cid: _parola_di(cid, catture) for cid in lette}
    for b in out:
        b["parola"] = fonti.get(b["cattura"], "")
        b["fonte"] = (catture.get(b["cattura"]) or {}).get("fonte") or S.fonte_di(b["cattura"])
    risposta = {
        "ok": True,
        "versione_risposta": VERSIONE_RISPOSTA,
        "cattura": conv_id,
        "scelto": True,
        "testo_da": ruoli["testo_da"],
        "fonte": partenza.get("fonte") or "",
        "canale": "",
        "parola": _p("linguetta_come_scelto", "Come scelto", "As chosen"),
        "tempi": partenza.get("tempi") or "nessuno",
        "voci_separate": any(bool(c.get("voci_separate")) for c in catture.values()),
        "battute": out,
        "da_file": True,
        "frase": "" if out else T.t("manca_testo"),
        "parola_battuta_segnata": _p("segno_battuta", "un'altra lingua", "another language"),
        "testi": T.testi(),
    }
    if errori:
        risposta["pezzi_non_letti"] = errori
    return risposta






LETTORE_DI_CANALE = {
    "appunti_gemini": "gemini",
    "registrazione_meet": "meet",
    "trascrizione_meet": "gemini",

    "chat_meet": "meet",
}


def _esiti_di(esiti: dict[str, dict], fonte: str, canale: str) -> dict:
    ""
    if fonte == "gdrive":
        return esiti.get(LETTORE_DI_CANALE.get(canale or "", "")) or {}
    lettore = (_lettori_di(fonte) or (fonte,))[0]
    return esiti.get(lettore) or esiti.get(fonte) or {}




UNITA_STRUMENTO = {
    ("plaud", ""): "elenco",
    ("tactiq", ""): "riunioni",
    ("attio", ""): "chiamate",
    ("gdrive", "appunti_gemini"): "file",
    ("gdrive", "registrazione_meet"): "video",
    ("voicememos", ""): "memo",
    ("porta", ""): "file",

    ("gdrive", "trascrizione_meet"): "documenti",
    ("email", ""): "riunioni",

    ("gdrive", "chat_meet"): "chat",
}
_UNITA_RISERVA = {
    "chat": ("{n} chat", "{n} chats", "Una chat", "One chat"),
    "documenti": ("{n} documenti", "{n} documents", "Un documento", "One document"),
    "elenco": ("{n} nell'elenco", "{n} in the list", "Una nell'elenco", "One in the list"),
    "riunioni": ("{n} riunioni", "{n} meetings", "Una riunione", "One meeting"),
    "chiamate": ("{n} chiamate", "{n} calls", "Una chiamata", "One call"),
    "file": ("{n} file", "{n} files", "Un file", "One file"),
    "video": ("{n} video", "{n} videos", "Un video", "One video"),
    "memo": ("{n} memo", "{n} memos", "Un memo", "One memo"),
}


def _frase_numero_strumento(fonte: str, canale: str, n: int) -> tuple[str, str]:
    ""
    unita = UNITA_STRUMENTO.get(_strumento(fonte, canale), "file")
    it, en, it1, en1 = _UNITA_RISERVA[unita]
    return unita, _conta_p(f"strumento_conto_{unita}_n", n, it, en, it1, en1)


def _segni_strumento(dichiara: dict) -> dict:
    ""
    sa = dichiara.get("sa_dare") or {}
    return {
        "audio": {"sul_mac": "si", "nella_fonte": "su_fonte"}.get(sa.get("audio"), "no"),
        "testo": "si" if sa.get("testo") else "no",
        "voci_separate": "si" if sa.get("voci_separate") else "no",
        "nomi": {"piattaforma": "si", "lavoro_dei_nomi": "in_parte"}.get(sa.get("nomi"), "no"),
    }


def _dichiara(fonte: str, canale: str) -> dict:
    for nome in _lettori_di(fonte):
        mod = _modulo_lettore(nome)
        d = getattr(mod, "DICHIARA", None) if mod else None
        if isinstance(d, dict) and (not canale or canale in (d.get("canali") or [canale])):
            return d
    return {}


def _au_strumenti() -> Any | None:
    try:
        return importlib.import_module("audio.au_strumenti")

    except Exception:  # noqa: BLE001
        return None


def _schede_o2(ix: Indice) -> dict | None:
    ""

    au = _au_strumenti()
    if au is None or not hasattr(au, "schede") or not hasattr(au, "conti"):
        return None
    try:
        righe, legate = ix.catture_per_conti()
        fuori = {k: v for k, v in ix.fuori().items() if isinstance(v, dict)}
        out = au.schede(au.conti(righe, legate), fuori, radice=radice())
        return out if isinstance(out, dict) else None

    except Exception:  # noqa: BLE001
        return None


def _scheda(fonte: str, canale: str, parola: str, stato: str, ultimo: str, n: int, legate: int, segni: dict,
            manca: list[str], fermo: bool, conti_giro: dict) -> dict:
    chiave_stato = T.STATI_STRUMENTO.get(stato) or {"file_aggiunti": "strumento_file_aggiunti"}.get(
        stato
    )
    ultima = _dt(ultimo)

    chiave_ultimo = (
        "strumento_ultima_registrazione"
        if fonte in ("voicememos", "porta") and "strumento_ultima_registrazione" in T.TESTI
        else "strumento_ultimo_incontro"
    )

    manca = [
        "manca_audio_mai"
        if (m == "manca_audio" and segni.get("audio") == "no" and "manca_audio_mai" in T.TESTI)
        else m
        for m in manca
    ]
    unita, frase_numero = _frase_numero_strumento(fonte, canale, n)
    return {
        "fonte": fonte,
        "canale": canale,
        "parola": parola,
        "stato": stato,
        "stato_parola": T.t(chiave_stato) if chiave_stato else "",
        "fermo": fermo,

        "frase_fermo": _p(
            "strumento_fermo_da_allora", "niente di nuovo da allora", "nothing new since then"
        )
        if (fermo and ultima)
        else "",
        "ultimo_incontro": ultima.date().isoformat() if ultima else "",
        "frase_ultimo": T.t(chiave_ultimo, data=sb_forma.data(ultima.date())) if ultima else "",

        "registrazioni": n,
        "numero": n,
        "unita": unita,
        "frase_registrazioni": frase_numero,
        "legate": legate,
        "frase_legate": T.conta("strumento_legate", legate) if legate else "",
        "segni": segni,
        "manca": manca,
        "manca_frasi": [T.t(m, fonte=parola) for m in manca if m in T.TESTI],
        "conti_giro": conti_giro,
    }


def _frase_senza_testo(aperte: list[dict], ascolto: dict) -> str:
    ""


    prima = aperte[0] if aperte else {}
    if (
        (prima.get("fonte") or "") == "voicememos"
        and prima.get("audio") == "nella_fonte"
        and "memo_audio_nella_app" in T.TESTI
    ):

        return T.t("memo_audio_nella_app")
    if (
        ascolto.get("dove") == "sul_mac"
        and "trascrivi" in (prima.get("gesti") or [])
        and "senza_testo_trascrivi" in T.TESTI
    ):
        return T.t("senza_testo_trascrivi")
    if ascolto.get("azione") == "apri" and ascolto.get("frase_altrove"):


        return ascolto["frase_altrove"]
    return T.t(
        "senza_testo",
        fonte=_dove_si_apre(prima.get("fonte") or "", prima.get("canale") or ""),
    )


def _parola_copia_app(c: dict) -> str:
    ""


    if "strumento_dalla_app_il" not in T.TESTI:
        return ""
    d = _dt(str(c.get("aggiornato") or ""))
    if d is None:
        parola = T.t("strumento_dalla_app")
    else:
        locale = d.astimezone()
        parola = T.t(
            "strumento_dalla_app_il",
            data=sb_forma.data(locale.date(), anno=locale.year != datetime.date.today().year),
        )
    if c.get("non_letta") and "strumento_dalla_app_non_letta" in T.TESTI:
        parola += ". " + T.t("strumento_dalla_app_non_letta")
    return parola


def _riga_chat_meet(collegati: list[dict], per_fonte: list[dict], esiti: dict[str, dict]) -> None:
    ""



    if any((c.get("fonte"), c.get("canale")) == ("gdrive", "chat_meet") for c in collegati):
        return
    u = next(
        (x for x in per_fonte if (x.get("fonte"), x.get("canale")) == ("gdrive", "chat_meet")), None
    )
    if not u:
        return
    n = int(u.get("_catture") or u.get("registrazioni") or 0)
    if not n:
        return
    segni = {"audio": "no", "testo": "si", "voci_separate": "no", "nomi": "no"}
    scheda = _scheda("gdrive", "chat_meet", _parola_fonte("gdrive", "chat_meet"), "da_sole", u.get("_ultima") or "",
                     n, int(u.get("_legate") or 0), segni, ["manca_audio"], False,
                     _esiti_di(esiti, "gdrive", "chat_meet"))
    _scheda_nuova(scheda, {"id": "chat_meet", "gruppo": "google"})
    collegati.append(scheda)


def _strumenti(ix: Indice, per_fonte: list[dict]) -> dict:
    ""


    esiti = ix.esiti()
    o2 = _schede_o2(ix)
    collegati, non_collegati, da_collegare = [], [], []
    posta: dict | None = None
    if o2 is not None:
        for s in o2.get("strumenti") or []:
            fonte, canale = s.get("fonte") or "", s.get("canale") or ""
            parola = _parola_scheda(s, fonte, canale)
            scheda = _scheda(fonte, canale, parola, s.get("stato") or "", s.get("ultimo_incontro") or "",
                             int(s.get("catture") or 0), int(s.get("legate") or 0), dict(s.get("sa_dare") or {}),
                             list(s.get("manca") or []), bool(s.get("ferma")), _esiti_di(esiti, fonte, canale))
            scheda.update({k: s[k] for k in ("come_entra", "ultimo_arrivo", "passo") if k in s})
            _scheda_nuova(scheda, s)
            if isinstance(s.get("copia_app"), dict):


                scheda["stato_parola"] = _parola_copia_app(s["copia_app"]) or scheda["stato_parola"]
            if isinstance(s.get("audio_nella_app"), int) and s["audio_nella_app"] > 0:

                if "strumento_audio_nella_app_n" in T.TESTI:
                    scheda["manca_frasi"] = [
                        *scheda["manca_frasi"],
                        T.conta("strumento_audio_nella_app_n", s["audio_nella_app"]),
                    ]
            if isinstance(s.get("da_trascrivere"), int) and s["da_trascrivere"] > 0:

                if "strumento_da_trascrivere_n" in T.TESTI:
                    scheda["manca_frasi"] = [
                        *scheda["manca_frasi"],
                        T.conta("strumento_da_trascrivere_n", s["da_trascrivere"]),
                    ]
            if s.get("ultimo_incontro_debole"):
                scheda["ultimo_incontro_debole"] = True
            collegati.append(scheda)
        for r in o2.get("solo_numero") or []:
            n = int(
                (r.get("clip") or 0) + (r.get("huddle") or 0) + (r.get("verbali") or 0)
                or r.get("numero")
                or 0
            )
            if n:
                f = {"slack": "slack", "posta": "email"}.get(r.get("id") or "", r.get("id") or "")
                non_collegati.append(
                    {
                        **_fonte(f, ""),
                        "numero": n,
                        "frase": T.t("strumento_solo_numero", n=sb_forma.numero(n)),
                    }
                )
        _riga_chat_meet(collegati, per_fonte, esiti)
        grezzi = o2.get("da_collegare")
        if grezzi is None:
            grezzi = o2.get("non_collegati") or []
        da_collegare = [_da_collegare(x) for x in grezzi if isinstance(x, dict)]
        posta = o2.get("posta") if isinstance(o2.get("posta"), dict) else None
    else:
        for u in per_fonte:
            fonte, canale = u["fonte"], u["canale"]
            segni = _segni_strumento(_dichiara(fonte, canale))
            manca = [m for m, si in (("manca_audio", segni.get("audio") != "si"), ("manca_testo", segni.get("testo") == "no"),
                                     ("manca_nomi", segni.get("nomi") == "no")) if si]
            collegati.append(_scheda(fonte, canale, u["parola"], "file_aggiunti" if fonte == "porta" else "",
                                     u.get("_ultima") or "", u.get("_catture") or u["registrazioni"], u.get("_legate") or 0,
                                     segni, manca, False, _esiti_di(esiti, fonte, canale)))
    porta = _da_portare()
    da_portare = porta["quanti"]
    out = {
        "collegati": collegati,
        "non_collegati": non_collegati,
        "da_portare": da_portare,

        "frase_da_portare": T.conta("file_da_portare", da_portare) if da_portare else "",
        "cartella_da_portare": str(S.percorso("porta_da_portare")),
        "voci_non_separate": T.t("voci_non_separate"),
    }
    if porta.get("formato"):

        out["da_portare_formato"] = porta["formato"]
        out["frase_formato"] = _conta_p("file_formato_n", porta["formato"],
                                        "{n} file nella cartella d'ingresso non si leggono, il formato non va",
                                        "{n} files in the drop folder can't be read, the format isn't supported",
                                        "Un file nella cartella d'ingresso non si legge, il formato non va",
                                        "One file in the drop folder can't be read, the format isn't supported")
    if da_collegare:
        out["da_collegare"] = da_collegare
    if posta:
        out["posta"] = _posta_a_vista(posta)
    if o2 is not None and isinstance(o2.get("letto"), dict):


        chiamate = sum(int(c.get("numero") or 0) for c in collegati if c.get("fonte") == "attio")

        video = sum(
            int(c.get("numero") or 0)
            for c in collegati
            if (c.get("fonte"), c.get("canale")) == ("gdrive", "registrazione_meet")
        )
        out["letto"] = _letto_a_vista(
            o2["letto"], chiamate_attio=chiamate or None, video_meet=video or None
        )




    nota = [
        _nella_lingua(c["nota_a_vista"])
        if c.get("nota_a_vista")
        else _p("strumenti_attio_comprende", "{nomi} sta dentro lo spazio {spazio} di Attio, non ha uno spazio suo.",
                "{nomi} is inside the {spazio} space in Attio, it has no space of its own.",
                nomi=", ".join(c["comprende"]), spazio=c.get("nome_a_vista") or "")
        for c in collegati
        if c.get("comprende") or c.get("nota_a_vista")
    ]
    out["nota_attio"] = " ".join(nota)
    return out


def _frase_senza_casella(n: Any) -> str:
    ""

    frase = ""
    return frase


def _letto_a_vista(
    x: dict, chiamate_attio: int | None = None, video_meet: int | None = None
) -> list[dict]:
    ""


    out = []
    misure = [
        ("drive", ("letti", "totale")),
        ("caselle", ("lette", "totale")),
        ("audio_attio", ("sul_mac", "totale")),
    ]

    meet = x.get("audio_meet") or {}
    if isinstance(meet.get("totale"), int) and meet["totale"] > 0:
        misure.append(("audio_meet", ("sul_mac", "totale")))
    for chiave, (a, b) in misure:
        v = x.get(chiave) or {}
        letti, totale = v.get(a), v.get(b)
        letti = letti if isinstance(letti, int) else None
        totale = totale if isinstance(totale, int) and totale else None
        if (
            chiave == "audio_attio"
            and chiamate_attio
            and (totale is None or chiamate_attio > totale)
        ):

            totale = chiamate_attio
        if chiave == "audio_meet" and video_meet and (totale is None or video_meet > totale):

            totale = video_meet
        frase = ""
        if letti is not None:
            if chiave == "drive":
                frase = (
                    _p("letto_drive", "{k} Drive letti su {n}", "{k} of {n} Drives read", k=sb_forma.numero(letti),
                       n=sb_forma.numero(totale))
                    if totale
                    else _conta_p("letto_drive_senza_totale_n", letti, "{n} Drive letti", "{n} Drives read",
                                  "Un Drive letto", "One Drive read")
                )
            elif chiave == "caselle":
                frase = (
                    _p("posta_caselle", "{k} caselle lette su {n}", "{k} of {n} mailboxes read", k=sb_forma.numero(letti),
                       n=sb_forma.numero(totale))
                    if totale
                    else _conta_p("posta_caselle_lette_n", letti, "{n} caselle lette", "{n} mailboxes read",
                                  "Una casella letta", "One mailbox read")
                )
                frase += _frase_senza_casella(v.get("senza_casella"))
            elif totale and chiave == "audio_meet":
                frase = _p("letto_audio_meet", "L'audio di {k} video di Meet su {n} è sul Mac",
                           "The audio of {k} of {n} Meet videos is on the Mac", k=sb_forma.numero(letti), n=sb_forma.numero(totale))
            elif totale:
                frase = _p("letto_audio_attio", "L'audio di {k} chiamate su {n} è sul Mac",
                           "The audio of {k} of {n} calls is on the Mac", k=sb_forma.numero(letti), n=sb_forma.numero(totale))
        out.append({"chiave": chiave, "letti": letti, "totale": totale, "frase": frase})
    return out



PAROLE_GRUPPO = {
    "registratori": ("gruppo_registratori", "Registratori", "Recorders"),
    "chiamate": ("gruppo_chiamate", "Chiamate e riunioni", "Calls and meetings"),
    "google": ("gruppo_google", "Google", "Google"),
    "posta": ("gruppo_posta", "Per posta", "By email"),
}


def _parola_scheda(s: dict, fonte: str, canale: str) -> str:
    ""


    if fonte == "email" and s.get("nome_servizio"):
        return _p("fonte_posta_di", "Riassunti di {strumento} per posta", "{strumento} summaries by email",
                  strumento=s["nome_servizio"])
    if fonte == "attio" and s.get("nome_a_vista"):
        return _p("fonte_account", "{fonte}, {account}", "{fonte}, {account}", fonte=_parola_fonte("attio"),
                  account=s["nome_a_vista"])
    if s.get("nome") in T.TESTI:
        return T.t(s["nome"])
    if s.get("nome") == "fonte_trascrizioni_meet":
        return _p("fonte_trascrizioni_meet", "Trascrizioni di Meet", "Meet transcripts")
    return _parola_fonte(fonte, canale)


def _scheda_nuova(scheda: dict, s: dict) -> None:
    ""
    scheda["id"] = s.get("id") or ""
    gruppo = s.get("gruppo") or ""
    scheda["gruppo"] = gruppo
    scheda["gruppo_parola"] = _p(*PAROLE_GRUPPO[gruppo]) if gruppo in PAROLE_GRUPPO else ""
    scheda["spazio"] = s.get("spazio") or ""
    scheda["senza_chiave"] = bool(s.get("senza_chiave"))
    scheda["mai_letto"] = bool(s.get("mai_letto"))
    scheda["nome_a_vista"] = s.get("nome_a_vista") or ""
    scheda["comprende"] = list(s.get("comprende") or [])
    scheda["nota_a_vista"] = dict(s.get("nota_a_vista") or {})
    scheda["audio_nella_fonte"] = (
        s.get("audio_nella_fonte") if isinstance(s.get("audio_nella_fonte"), int) else None
    )
    scheda["frase_senza_chiave"] = (
        _p("strumento_senza_chiave", "non letto, per questo spazio manca la chiave",
           "not read, this space has no key yet")
        if scheda["senza_chiave"]

        else (_p("strumento_non_letto", "non ancora letto", "not read yet") if scheda["mai_letto"] else "")
    )
    n = int(s.get("senza_di_te") or 0)
    scheda["senza_di_te"] = n
    scheda["frase_senza_di_te"] = (
        _conta_p("strumento_senza_te_n", n, "{n} senza di te", "{n} without you", "Una senza di te", "One without you")
        if n
        else ""
    )
    a, k = int(s.get("altra_lingua") or 0), int(s.get("in_parte") or 0)
    scheda["altra_lingua"], scheda["in_parte"] = a, k

    scheda["frase_altra_lingua"] = (
        (
            T.frase_altra_lingua(a, k)
            if hasattr(T, "frase_altra_lingua")
            else _p("strumento_altra_lingua_n", "{n} scritte in un'altra lingua, {k} in parte",
                    "{n} written in another language, {k} in part", n=sb_forma.numero(a), k=sb_forma.numero(k))
        )
        if (a or k)
        else ""
    )
    d = int(s.get("di_altri") or 0)
    scheda["di_altri"] = d
    scheda["frase_di_altri"] = ""
    sul_mac, da_prendere = s.get("audio_sul_mac"), s.get("audio_da_prendere")
    scheda["audio_sul_mac"] = sul_mac if isinstance(sul_mac, int) else None
    scheda["audio_da_prendere"] = da_prendere if isinstance(da_prendere, int) else None
    scheda["senza_video"] = int(s.get("senza_video") or 0)
    frase_audio = ""
    if scheda.get("fonte") == "attio" and isinstance(sul_mac, int) and sul_mac:

        if da_prendere:
            frase_audio = _conta_p("strumento_audio_in_arrivo_n", sul_mac,
                                   "L'audio di {n} chiamate è sul Mac, le altre arrivano al prossimo giro.",
                                   "The audio of {n} calls is on the Mac, the rest arrives with the next run.",
                                   "L'audio di una chiamata è sul Mac, le altre arrivano al prossimo giro.",
                                   "The audio of one call is on the Mac, the rest arrives with the next run.")
        elif scheda["senza_video"]:
            frase_audio = _conta_p("strumento_senza_audio_su_n", scheda["senza_video"],
                                   "{n} chiamate senza audio su {fonte}.", "{n} calls without audio in {fonte}.",
                                   "Una chiamata senza audio su {fonte}.", "One call without audio in {fonte}.",
                                   fonte=_parola_fonte("attio"))


    scheda["non_piu_su_drive"] = int(s.get("non_piu_su_drive") or 0)
    scheda["senza_audio"] = int(s.get("senza_audio") or 0)
    e_meet = s.get("id") == "meet" or (scheda.get("fonte"), scheda.get("canale")) == (
        "gdrive",
        "registrazione_meet",
    )
    if e_meet and isinstance(sul_mac, int) and sul_mac:
        frasi = []
        if da_prendere:
            frasi.append(_conta_p("strumento_audio_meet_in_arrivo_n", sul_mac,
                                  "L'audio di {n} video è sul Mac, gli altri arrivano al prossimo giro.",
                                  "The audio of {n} videos is on the Mac, the rest arrives with the next run.",
                                  "L'audio di un video è sul Mac, gli altri arrivano al prossimo giro.",
                                  "The audio of one video is on the Mac, the rest arrives with the next run."))
        if scheda["non_piu_su_drive"]:
            frasi.append(_conta_p("strumento_video_non_su_drive_n", scheda["non_piu_su_drive"],
                                  "{n} video non sono più su Drive.", "{n} videos are no longer on Drive.",
                                  "Un video non è più su Drive.", "One video is no longer on Drive."))



        nella_fonte = s.get("audio_nella_fonte")
        mai = (
            int(scheda.get("numero") or 0) - sul_mac - nella_fonte
            if isinstance(nella_fonte, int)
            else 0
        )
        senza = max(scheda["senza_audio"], mai - scheda["non_piu_su_drive"])
        if senza > 0:
            frasi.append(_conta_p("strumento_video_senza_audio_n", senza,
                                  "{n} video senza audio.", "{n} videos without audio.", "Un video senza audio.",
                                  "One video without audio."))
        frase_audio = " ".join(frasi)
    scheda["frase_audio"] = frase_audio
    if scheda.get("fonte") == "email":
        scheda["servizio"] = s.get("servizio") or scheda.get("canale") or ""
        scheda["riassunti"] = int(s.get("riassunti") or 0)
        scheda["avvisi"] = int(s.get("avvisi") or 0)
    if scheda["senza_chiave"] or scheda["mai_letto"]:


        scheda.update(
            stato="non_letto",
            stato_parola="",
            senza_conto=True,
            frase_registrazioni="",
            frase_ultimo="",
            frase_fermo="",
            fermo=False,
            frase_legate="",
            manca=[],
            manca_frasi=[],
        )
    else:
        scheda["senza_conto"] = False

    scheda["frase_sotto"] = next(
        (f for f in (scheda["frase_senza_chiave"], scheda["frase_senza_di_te"], scheda["frase_altra_lingua"],
                     frase_audio, scheda["frase_di_altri"]) if f),
        "",
    )


def _posta_a_vista(p: dict) -> dict:
    ""
    lette, caselle = int(p.get("caselle_lette") or 0), p.get("caselle")
    avvisi = int(p.get("avvisi") or 0)
    return {
        "caselle_lette": lette,
        "caselle": caselle if isinstance(caselle, int) else None,
        "riassunti": int(p.get("riassunti") or 0),
        "avvisi": avvisi,
        "servizi": int(p.get("servizi") or 0),
        "frase_gruppo": (
            _p("posta_caselle", "{k} caselle lette su {n}", "{k} of {n} mailboxes read", k=sb_forma.numero(lette),
               n=sb_forma.numero(caselle))
            if isinstance(caselle, int)
            else _conta_p("posta_caselle_lette_n", lette, "{n} caselle lette", "{n} mailboxes read", "Una casella letta",
                          "One mailbox read")
        ) + _frase_senza_casella(p.get("senza_casella")),
        "frase_avvisi": (
            _conta_p("posta_solo_avviso_n", avvisi,
                     "Altre {n} riunioni hanno solo l'avviso, la trascrizione sta nello strumento di un'altra persona.",
                     "{n} more meetings have the notice only, the transcript is in another person's tool.",
                     "Un'altra riunione ha solo l'avviso, la trascrizione sta nello strumento di un'altra persona.",
                     "One more meeting has the notice only, the transcript is in another person's tool.")
            if avvisi
            else ""
        ),
    }


def _da_collegare(x: dict) -> dict:
    ""

    nome = x.get("nome") or ""
    parola = (
        T.t(nome) if nome in T.TESTI else _parola_fonte(x.get("fonte") or "", x.get("canale") or "")
    )
    come = x.get("come_entra") or ""
    if x.get("altro_account"):
        frase = _p(
            "strumento_altro_account",
            "Un altro account di {fonte}",
            "Another {fonte} account",
            fonte=parola,
        )
    else:
        frase = T.t("strumento_a_mano" if come == "a_mano" else "strumento_da_solo")
    return {
        "id": x.get("id") or "",
        "fonte": x.get("fonte") or "",
        "canale": x.get("canale") or "",
        "parola": parola,
        "frase": frase,
        "come_entra": come,
        "altro_account": bool(x.get("altro_account")),
        "segni": dict(x.get("sa_dare") or {}),
        "stato": "da_collegare",
        "stato_parola": T.t("strumento_da_collegare"),
    }


def _da_portare() -> dict:
    ""

    try:
        au_porta = importlib.import_module("audio.au_porta")
        d = au_porta.da_portare()
        if isinstance(d, dict):
            return {
                "quanti": int(d.get("quanti", d.get("n")) or 0),
                "formato": int(d.get("formato") or 0),
            }
        return {"quanti": int(d or 0), "formato": 0}

    except Exception:  # noqa: BLE001
        cartella = S.percorso("porta_da_portare")
        if not cartella.is_dir():
            return {"quanti": 0, "formato": 0}
        return {
            "quanti": sum(
                1
                for p in cartella.iterdir()
                if p.is_file() and not p.name.startswith(".") and not p.name.endswith(".icloud")
            ),
            "formato": 0,
        }


def _nome_persona(p: dict) -> str:
    ""

    return p.get("nome_kb") or " ".join(
        w[:1].upper() + w[1:] for w in (p.get("chiave") or "").split()
    )


def _voci(ix: Indice) -> dict | None:
    ""


    lib = ix.libreria()
    testa = (lib.get("testa") or [{}])[0]
    persone_righe = lib.get("persone") or []
    if not persone_righe:
        return None
    per_persona: dict[str, list[dict]] = {}
    for c in lib.get("campioni") or []:
        per_persona.setdefault(c.get("persona") or "", []).append(c)
    tolti_per: dict[str, list[dict]] = {}
    for t in lib.get("tolti") or []:
        tolti_per.setdefault(t.get("persona") or "", []).append(t)
    cartella = S.percorso("kb_persone")
    persone, fuori, impronte_tot = [], [], 0


    in_libreria = {
        p.get("chiave") or "" for p in persone_righe if p.get("stato") in (None, "", "in_libreria")
    }
    fuori_chiavi: set[str] = set()
    for p in persone_righe:
        chiave = p.get("chiave") or ""
        if p.get("stato") == "fuori":
            if chiave in in_libreria:
                continue
            fuori_chiavi.add(chiave)
            tolte = [_tolta(t) for t in tolti_per.get(chiave) or []]
            fuori.append({"nome": _nome_persona(p), "perche": _perche_tolta(p.get("famiglia"), p.get("perche")),
                          "perche_plaud": p.get("perche") or "", "famiglia": p.get("famiglia") or "",
                          "impronte_tolte": p.get("impronte_tolte") or p.get("voci_tolte") or len(tolte),
                          "tolte": tolte})
            continue
        if p.get("stato") not in (None, "", "in_libreria"):
            continue
        el = per_persona.get(chiave) or []
        minuti = p.get("minuti")
        if minuti is None:
            minuti = round(sum((c.get("secondi") or 0) for c in el) / 60, 1)
        impronte_tot += len(el)
        pid = p.get("persona_id") or ""
        date = sorted(str(c.get("data"))[:10] for c in el if c.get("data"))
        persona = {
            "nome": _nome_persona(p),
            "chiave": chiave,
            "persona_id": pid,
            "nel_kb": bool(pid) and (cartella / f"{pid}.json").exists(),

            "piu_schede": bool(p.get("piu_schede")) or p.get("come_trovata") == "piu_schede",

            "schede_col_nome": p.get("schede_col_nome"),
            "impronte": len(el),
            "frase_impronte": T.conta("voci_impronte_n", len(el)),
            "minuti": minuti,
            "frase_minuti": T.minuti_di_voce(minuti),
            "da_te": bool(p.get("da_owner")),
            "poca_voce": bool(p.get("poca_voce")),
            "registrazioni": p.get("registrazioni") or len({c.get("file_id") for c in el}),
            "impronte_elenco": [_impronta(c) for c in el],
            "tolte": [_tolta(t) for t in tolti_per.get(chiave) or []],
        }
        if date and _giorno_a_parole(date[-1]):

            persona["ultima"] = date[-1]
            persona["frase_ultima"] = _giorno_a_parole(date[-1])
        persone.append(persona)
    in_lib = {p["persona_id"] for p in persone if p["persona_id"]} | {p["chiave"] for p in persone}


    senza_persona = [
        {"nome": _nome_persona({"chiave": k}), "chiave": k, "tolte": [_tolta(t) for t in tt]}
        for k, tt in sorted(tolti_per.items())
        if k not in in_libreria and k not in fuori_chiavi
    ]
    solo_nome = []
    fonti_per = ix.fonti_per_chiave()
    for r in ix.persone_indice(None):
        pid = r.get("persona_id") or ""
        if (
            (pid and pid in in_lib)
            or (r.get("nome") or "").lower() in in_lib
            or _e_owner(r.get("nome") or "")
        ):
            continue
        solo_nome.append({
            "nome": r.get("nome") or "",
            "chiave": r.get("chiave") or "",
            "persona_id": pid,
            "nel_kb": bool(pid) and (cartella / f"{pid}.json").exists(),
            "registrazioni": r["registrazioni"],
            "fonti": [_fonte(*s) for s in dict.fromkeys(_strumento(f, c) for f, c in fonti_per.get(r.get("chiave") or "", []))],
        })
    modello = testa.get("modello") or ""
    vecchia = bool(testa.get("vecchia"))
    giro = _dt_locale(testa.get("giro_r4") or "")
    out = {
        "libreria": {
            "scritto": testa.get("scritto") or "",
            "modello": modello,
            "versione": testa.get("versione"),
            "vecchia": vecchia,
            "frase_giro": T.t("voci_giro_del", data=sb_forma.data(giro.date()))
            if (vecchia and giro)
            else "",
            "persone": len(persone),
            "frase_persone": T.conta("voci_conosciute_n", len(persone)),
            "impronte": impronte_tot,
            "frase_impronte": T.conta("voci_impronte_n", impronte_tot),


            "fatta_con": "",
        },
        "persone": sorted(persone, key=lambda p: -(p["minuti"] or 0)),
        "fuori": fuori,
        "solo_nome": solo_nome,
    }
    if senza_persona:
        out["tolte_senza_persona"] = senza_persona
    tua = _tua_voce(ix, lib.get("tolti") or [], (lib.get("tua_voce") or [{}])[0])
    if tua:
        out["tua_voce"] = tua
    return out


def _perche_tolta(famiglia: str | None, perche: str | None) -> str:
    ""


    chiave = T.PERCHE_TOLTA.get(famiglia or "")
    if chiave and chiave in T.TESTI:
        return T.t(chiave)
    return perche or ""


def _tolta(t: dict) -> dict:
    ""
    return {"file_id": t.get("file_id") or "", "voce": t.get("voce") or "", "cattura": t.get("cattura_id") or "",
            "perche": _perche_tolta(t.get("famiglia"), t.get("perche")), "perche_plaud": t.get("perche") or "",
            "famiglia": t.get("famiglia") or ""}


def _tua_voce(ix: Indice, tolti: list[dict], da_libreria: dict | None = None) -> dict | None:
    ""




    if not OWNER or "voci" not in ix.tabelle:
        return None
    righe = ix.con.execute(
        "SELECT c.fonte, COALESCE(c.canale,''), c.conversazione, v.grado, v.minuti FROM voci v "
        "JOIN catture c ON c.id = v.cattura_id WHERE lower(trim(v.nome)) = ?",
        (OWNER,),
    ).fetchall()
    if not righe:
        return None
    da = _tua_voce_da(da_libreria or {}, ix)
    registrazioni = {r[2] for r in righe if r[2]}
    minuti = round(sum(r[4] or 0 for r in righe), 1)
    per_grado: dict[str, int] = {}
    per_strumento: dict[tuple[str, str], set[str]] = {}
    for fonte, canale, conv, grado, _m in righe:
        per_grado[grado or "non_so"] = per_grado.get(grado or "non_so", 0) + 1
        per_strumento.setdefault(_strumento(fonte, canale), set()).add(conv)
    simili = sum(1 for t in tolti if t.get("famiglia") == "voce_owner")
    return {
        **da,
        "titolo": T.t("voci_tua_voce"),
        "registrazioni": len(registrazioni),
        "voci": len(righe),
        "minuti": minuti,
        "frase": _p("voci_tua_voce_frase", "La tua voce è in {n} registrazioni, {minuti}.",
                    "Your voice is in {n} recordings, {minuti}.", n=sb_forma.numero(len(registrazioni)),
                    minuti=T.minuti_di_voce(minuti)),
        "per_grado": [{"grado": g, "parola": _parola_grado(g, ""), "voci": n}
                      for g, n in sorted(per_grado.items(), key=lambda x: -x[1])],
        "per_strumento": [{**_fonte(f, c), "registrazioni": len(s)}
                          for (f, c), s in sorted(per_strumento.items(), key=lambda x: -len(x[1]))],
        "impronte_simili_tolte": simili,
        "frase_simili": (
            _conta_p("voci_tua_voce_simili_n", simili,
                     "{n} impronte ti somigliano e sono messe da parte, così non finiscono su altre persone",
                     "{n} voiceprints sound like you and are set aside, so they don't end up on other people",
                     "Un'impronta ti somiglia ed è messa da parte, così non finisce su altre persone",
                     "One voiceprint sounds like you and is set aside, so it doesn't end up on other people")
            if simili
            else ""
        ),
    }


def _tua_voce_da(lib: dict, ix: Indice) -> dict:
    ""

    if not isinstance(lib, dict) or not lib.get("c_e"):
        return {}
    n = int(lib.get("registro_plaud") or 0)
    conferme = [r for r in (lib.get("registrazioni_confermate") or []) if isinstance(r, dict)]
    k = len(conferme)
    conv = ix.conversazioni_di([r["cattura_id"] for r in conferme if r.get("cattura_id")])
    return {
        "registro_plaud": n,
        "registro_aggiornato": lib.get("registro_aggiornato") or "",
        "voci_confermate": int(lib.get("voci_confermate") or 0),
        "registrazioni_confermate": [
            {
                "cattura": r.get("cattura_id") or "",
                "registrazione": conv.get(r.get("cattura_id") or "") or "",
                "file_id": r.get("file_id") or "",
                "titolo": r.get("titolo") or "",
                "inizio": r.get("data") or "",
                "giorno": _giorno_a_parole(r.get("data") or ""),
                "voci": r.get("voci") or [],
            }
            for r in conferme
        ],
        "frase_da": _p(
            "voci_tua_voce_da",
            "La tua voce viene da {n} voci del registro di Plaud e da {k} registrazioni in cui hai detto che sei tu.",
            "Your voice comes from {n} voices in the Plaud register and {k} recordings where you said it was you.",
            n=sb_forma.numero(n),
            k=sb_forma.numero(k),
        ),
    }


def _impronta(c: dict) -> dict:
    ""
    da = c.get("da") or ""
    fid = c.get("file_id") or ""
    prov = T.chiave_provenienza(da)
    fonte = c.get("fonte") or "plaud"
    canale = {"con_registratore": "canale_registratore", "con_app": "canale_app"}.get(
        c.get("come_registrata") or "", ""
    )
    cattura = c.get("cattura_id") or (f"plaud:{fid}" if fid else "")
    return {
        "file_id": fid,
        "cattura": cattura,
        "registrazione": S.id_conversazione(cattura) if cattura else "",
        "voci": c.get("voci") or [],
        "da": da,
        "provenienza": prov,
        "provenienza_parola": T.t(prov) if prov else "",
        **_fonte(fonte),
        "da_fonte": T.t("impronta_da_fonte", fonte=_parola_fonte(fonte)),
        "canale_voce": canale,
        "canale_parola": T.t(canale) if canale else "",
        "titolo": c.get("titolo") or "",
        "inizio": c.get("data") or "",
        "giorno": _giorno_a_parole(c.get("data") or ""),
        "minuti": round((c.get("secondi") or 0) / 60, 1),
    }


def _giorno_a_parole(iso: str) -> str:
    ""

    try:
        g = datetime.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ""
    return sb_forma.data(g, anno=g.year != datetime.date.today().year)





def _registro_regole() -> dict:
    ""


    spec = importlib.util.spec_from_file_location("sb_app_per_audio", QUI / "sb-app.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod._regole_audio()


def _nella_lingua(x: Any) -> str:
    ""
    if isinstance(x, dict):
        return L(str(x.get("it") or ""), str(x.get("en") or x.get("it") or ""))
    return str(x or "")


def _giorno_di(quando: Any) -> str:
    ""
    try:
        g = datetime.date.fromisoformat(str(quando or "")[:10])
    except ValueError:
        return ""
    return sb_forma.data(g, anno=g.year != datetime.date.today().year)


def _voce_regola(v: dict, per_id: dict[str, dict]) -> dict:
    ""



    stato = v.get("stato") or ""
    chiave_stato = (getattr(T, "STATI_REGOLA", None) or {}).get(stato)
    if v.get("di_chi") == "owner":
        quando = max((str(p.get("quando") or "") for p in v.get("parole_di_owner") or [] if isinstance(p, dict)),
                     default="")
        di_chi = _p("regola_tua", "Tua, {data}", "Yours, {data}", data=_giorno_di(quando))
    else:
        di_chi = _p("regola_nostra", "Nostra, {data}", "Ours, {data}",
                    data=_giorno_di((v.get("scelta_nostra") or {}).get("quando")))
    soglia = getattr(T, "soglia", None)
    soglie = [
        {**s, "parola": soglia(s.get("nome") or "", s.get("valore")) if soglia else ""}
        for s in v.get("soglie_lette") or []
        if isinstance(s, dict)
    ]
    superata = [
        _p("regola_superata_da", "Superata da «{regola}»", "Replaced by “{regola}”",
           regola=_nella_lingua((per_id.get(x) or {}).get("regola")))
        for x in v.get("superata_da") or []
        if x in per_id
    ]
    rispettata = (getattr(T, "RISPETTATA", None) or {}).get(v.get("rispettata") or "")
    return {
        **v,
        "soglie_lette": soglie,
        "regola_parola": _nella_lingua(v.get("regola")),
        "perche_parola": _nella_lingua(v.get("perche")),
        "stato_parola": T.t(chiave_stato) if chiave_stato in T.TESTI else "",
        "di_chi_frase": di_chi,
        "perche_stato_parola": _nella_lingua(v.get("perche_stato")),
        "superata_da_parola": superata,
        "rispettata_parola": T.t(rispettata) if rispettata in T.TESTI else "",
    }


def _disegno_regole() -> dict:
    ""

    try:
        from audio import au_ruoli

    except Exception:  # noqa: BLE001
        return {}

    nomi = getattr(T, "NOMI_IN_SOGLIA", None) or {}
    ordine = [
        {"fonte": f, "parola": T.t(nomi[f]) if nomi.get(f) in T.TESTI else _parola_fonte(f)}
        for f in au_ruoli.ORDINE_TESTO
    ]
    decimale = getattr(T, "decimale", None)
    x = decimale(au_ruoli.SOGLIA_PLAUD_TACTIQ) if decimale else str(au_ruoli.SOGLIA_PLAUD_TACTIQ)
    scelta = getattr(T, "frase_la_tua_scelta", None)
    return {
        "titolo": _p("regole_come_si_sceglie", "Come si sceglie il testo di una chiamata", "How the text of a call is chosen"),
        "sotto": _p("regole_niente_pesi", "Non c'è una somma di pesi. C'è il tuo ordine, con soglie misurate caso per caso.",
                    "There's no sum of weights. There's your order, with thresholds measured case by case."),
        "ordine_tuo": _p("regole_ordine_tuo", "Il tuo ordine per il testo di una chiamata", "Your order for a call's text"),
        "poi": _p("regole_poi", "poi", "then"),
        "ordine": ordine,
        "frase_pezzi": _p("regole_minuti_che_mancano", "dà ad Attio i minuti che mancano, a pezzi di almeno {n} min",
                          "gives Attio the minutes it misses, in stretches of at least {n} min",
                          n=sb_forma.numero(au_ruoli.PEZZO_MIN_MINUTI)),
        "frase_plaud": _p("regole_parte_prima", "passa prima di Tactiq con {x} volte le sue parole, da guardare",
                          "goes before Tactiq with {x} times its words, worth a look", x=x),
        "frase_solo_dentro": _p("regole_solo_dentro", "solo dentro la chiamata", "only inside the call"),
        "nome_tactiq_lingua": _p("regole_tactiq_altra_lingua", "Tactiq in un'altra lingua", "Tactiq in another language"),
        "frase_tactiq_lingua": _p("regole_riempie_buchi", "dopo ogni testo buono, riempie solo i buchi, col segno",
                                  "after every good text, fills only the gaps, marked"),
        "memo_e_file": _p("regole_memo_e_file", "Memo e file", "Memos and files"),
        "la_tua_scelta": _p("regole_la_tua_scelta", "La tua scelta vince", "Your choice wins"),
        "frase_gesto": scelta() if scelta else "",
        "valori": {"pezzo_min_minuti": au_ruoli.PEZZO_MIN_MINUTI, "soglia_plaud_tactiq": au_ruoli.SOGLIA_PLAUD_TACTIQ,
                   "ordine_testo": list(au_ruoli.ORDINE_TESTO)},
    }


def regole() -> dict:
    ""

    generato = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        reg = _registro_regole()

    except Exception as e:  # noqa: BLE001
        return {"ok": False, "versione_risposta": VERSIONE_RISPOSTA, "generato": generato,
                "errore": f"regole: {type(e).__name__}", "frase": T.t("errore_lettura"), "testi": T.testi()}
    voci = [v for v in reg.get("voci") or [] if isinstance(v, dict)]
    per_id = {v.get("id"): v for v in voci}
    tue = sum(1 for v in voci if v.get("di_chi") == "owner")
    spente = sum(1 for v in voci if v.get("stato") in ("spenta", "superata"))
    proposte = sum(1 for v in voci if v.get("stato") == "proposta")
    pezzi = [
        _conta_p("regole_tue_parole_n", tue, "{n} regole con le tue parole", "{n} rules in your words",
                 "Una regola con le tue parole", "One rule in your words"),
        _conta_p("regole_spente_n", spente, "{n} spente o superate, col perché", "{n} turned off or replaced, with the reason",
                 "Una spenta o superata, col perché", "One turned off or replaced, with the reason"),
    ]
    if proposte:
        pezzi.append(
            _conta_p(
                "regole_proposte_n",
                proposte,
                "{n} proposte",
                "{n} proposed",
                "Una proposta",
                "One proposed",
            )
        )
    audio = {
        **reg,
        "voci": [_voce_regola(v, per_id) for v in voci],
        "gruppi": [{**g, "nome_parola": _nella_lingua(g.get("nome"))} for g in reg.get("gruppi") or [] if isinstance(g, dict)],
        "come_parola": _nella_lingua(reg.get("come")),
    }
    return {
        "ok": True,
        "versione_risposta": VERSIONE_RISPOSTA,
        "generato": generato,
        "audio": audio,
        "conti": {"tue": tue, "spente_o_superate": spente, "proposte": proposte, "voci": len(voci)},
        "frase_testa": ", ".join(pezzi)
        + ". "
        + _p(
            "regole_valori_adesso",
            "I valori sono quelli in uso adesso.",
            "The values are the ones in use now.",
        ),
        "disegno": _disegno_regole(),
        "testi": T.testi(),
    }







AIUTO = (__doc__ or "").partition("## Comandi")[2]



OPZIONI_SENZA_VALORE = ("piu-strumenti", "per-assistente", "aiuto", "trascrivi", "segno-testo")


def _argomenti(argv: list[str]) -> tuple[list[str], dict[str, str | bool]]:
    pos, opz = [], {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            nome, uguale, valore = a[2:].partition("=")
            if uguale:
                opz[nome] = valore
            elif (
                i + 1 < len(argv)
                and not argv[i + 1].startswith("--")
                and nome not in OPZIONI_SENZA_VALORE
            ):
                opz[nome] = argv[i + 1]
                i += 1
            else:
                opz[nome] = True
        else:
            pos.append(a)
        i += 1
    return pos, opz


def viste_annunciate(opz: dict) -> set[str]:
    sa = opz.get("sa")
    if not isinstance(sa, str):
        return set()
    return {x.strip() for x in sa.split(",") if x.strip() in VISTE_AUDIO}


def esegui(argv: list[str]) -> dict:
    ""
    pos, opz = _argomenti(argv)
    if opz.get("aiuto") or (pos[:1] == ["aiuto"]):
        return {"ok": True, "aiuto": AIUTO.strip("\n"), "verbi": ["", "elenco", "apri", "testo", "regole"],
                "gesti": F("sb_audio_azioni.py (dall'app)", "sb_audio_azioni.py (from the app)")}
    verbo = pos[0] if pos else ""
    if not verbo:
        return stato(viste_annunciate(opz))
    if verbo == "elenco":
        filtri = {
            "fonte": opz.get("fonte") or "", "canale": opz.get("canale") or "", "tipo": opz.get("tipo") or "",
            "persona": opz.get("persona") or "", "stato_nomi": opz.get("stato-nomi") or "",
            "da_vedere": opz.get("da-vedere") or "", "q": opz.get("q") or "",
            "piu_strumenti": bool(opz.get("piu-strumenti")),

            "con_te": opz.get("con-te") or "", "segno_testo": bool(opz.get("segno-testo")),

            "senza_parlato": opz.get("senza-parlato")
            or {"si": "parlato", "no": "tutti"}.get(str(opz.get("parlato") or ""), ""),
        }
        filtri = {k: (v if isinstance(v, str | bool) else "") for k, v in filtri.items()}
        try:
            quante = int(opz.get("quante") or QUANTE)
        except (TypeError, ValueError):
            quante = QUANTE
        return elenco(
            filtri,
            str(opz.get("prima-di") or ""),
            quante,
            per_assistente=bool(opz.get("per-assistente")),
        )
    if verbo == "apri":
        return apri(pos[1] if len(pos) > 1 else "")
    if verbo == "testo":
        return testo(pos[1] if len(pos) > 1 else "", per_assistente=bool(opz.get("per-assistente")))
    if verbo == "regole":
        return regole()
    return {"ok": False, "versione_risposta": VERSIONE_RISPOSTA, "errore": "verbo_sconosciuto", "verbo": verbo,
            "frase": T.t("errore_lettura")}


def main(argv: list[str]) -> int:
    print(json.dumps(esegui(argv), ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

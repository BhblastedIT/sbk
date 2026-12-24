""









































from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
import unicodedata
from collections.abc import Callable, Iterable
from pathlib import Path

try:
    from . import au_scheda as S
except ImportError:  # pragma: no cover
    import au_scheda as S  # type: ignore[no-redef]


VERSIONE = 2



RUOLI_SCELTI = ("sola", "partenza", "pezzi")



ERRORE = "ricerca_non_si_legge"


FRAMMENTO_PRIMA = 5
FRAMMENTO_DOPO = 7


_BLOCCO_ROWID = 500

_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS battute USING fts5(
    testo, cattura_id UNINDEXED, voce UNINDEXED, da_s UNINDEXED, segnata UNINDEXED,
    tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TABLE IF NOT EXISTS fatte (cattura_id TEXT PRIMARY KEY, impronta TEXT, n_battute INTEGER, segno TEXT,
    tratti TEXT, ruolo_testo TEXT, scelta INTEGER, primo_rowid INTEGER, ultimo_rowid INTEGER);
CREATE TABLE IF NOT EXISTS meta (chiave TEXT PRIMARY KEY, valore TEXT);
"""


_SERVONO = {"battute": {"segnata"}, "fatte": {"scelta", "primo_rowid", "ultimo_rowid"}}

_PAROLA = re.compile(r"\w+", re.UNICODE)


def percorso_cerca(radice: Path | None = None) -> Path:
    return S.percorso("cerca", radice)


def _colonne(con: sqlite3.Connection, tabella: str) -> set[str]:
    return {r[1] for r in con.execute(f"PRAGMA table_info({tabella})")}


def _va_rifatta(path: Path) -> bool:
    ""
    if not path.exists():
        return False
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            return any(not cols <= _colonne(con, t) for t, cols in _SERVONO.items())
        finally:
            con.close()
    except sqlite3.DatabaseError:
        return True


def apri_scrittura(path: Path) -> sqlite3.Connection:
    ""

    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(_SCHEMA)
    return con


def _togli_battute(
    con: sqlite3.Connection, cid: str, da: object, a: object, n: object = None
) -> None:
    ""


    if n == 0 and da is None:
        return
    if da is not None and a is not None:
        con.execute("DELETE FROM battute WHERE rowid BETWEEN ? AND ?", (da, a))
    else:
        con.execute("DELETE FROM battute WHERE cattura_id = ?", (cid,))


def _tratti_di(s: dict) -> tuple[bool, list[tuple[float, float]]]:
    ""
    tratti = []
    for x in s.get("tratti") or []:
        try:
            tratti.append((float(x[0]), float(x[1])))
        except (TypeError, ValueError, IndexError):
            continue
    return bool(s.get("intera")), tratti


def _segnata(intera: bool, tratti: list[tuple[float, float]], da_s: object) -> int:
    if intera:
        return 1
    try:
        t = float(da_s)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0
    return int(any(a <= t < b for a, b in tratti))


def _chiave_segni(s: dict) -> str:
    ""
    intera, tratti = _tratti_di(s)
    return json.dumps([str(s.get("segno") or ""), intera, tratti])


def aggiorna(
    catture: Iterable[tuple[str, str]],
    testo_di: Callable[[str], list[S.Battuta]],
    *,
    radice: Path | None = None,
    path: Path | None = None,
    blocco: int = 200,
    segni: dict[str, dict] | None = None,
) -> dict:
    ""












    p = path or percorso_cerca(radice)
    da_capo = _va_rifatta(p)
    dove = p.with_name(p.name + ".nuova") if da_capo else p
    if da_capo:
        dove.unlink(missing_ok=True)
    con = apri_scrittura(dove)
    segni = segni or {}
    conti = {
        "nuove": 0,
        "cambiate": 0,
        "uguali": 0,
        "tolte": 0,
        "saltate": 0,
        "battute": 0,
        "risegnate": 0,
        "da_capo": int(da_capo),
    }
    try:
        prima = {
            r[0]: (r[1], r[2], r[3], r[4], r[5], r[6])
            for r in con.execute(
                "SELECT cattura_id, impronta, segno, tratti, primo_rowid, ultimo_rowid, n_battute FROM fatte"
            )
        }
        prossimo = (
            int(
                (
                    con.execute("SELECT rowid FROM battute ORDER BY rowid DESC LIMIT 1").fetchone()
                    or (0,)
                )[0]
            )
            + 1
        )
        ora = dict(catture)
        for cid in set(prima) - set(ora):
            _togli_battute(con, cid, prima[cid][3], prima[cid][4], prima[cid][5])
            con.execute("DELETE FROM fatte WHERE cattura_id = ?", (cid,))
            conti["tolte"] += 1
        fatte = 0
        for cid, impronta in sorted(ora.items()):
            s = segni.get(cid) or {}
            intera, tratti = _tratti_di(s)
            ruolo = str(s.get("ruolo_testo") or "")
            campi_fatte = (
                str(s.get("segno") or ""),
                _chiave_segni(s),
                ruolo,
                (1 if ruolo in RUOLI_SCELTI else 0) if ruolo else None,
            )
            vecchia = prima.get(cid)
            if vecchia is not None and vecchia[0] == impronta and impronta:
                conti["uguali"] += 1
                if vecchia[2] != campi_fatte[1] and vecchia[5] != 0:

                    if vecchia[3] is not None and vecchia[4] is not None:
                        salvate = con.execute(
                            "SELECT rowid, da_s FROM battute WHERE rowid BETWEEN ? AND ?",
                            (vecchia[3], vecchia[4]),
                        ).fetchall()
                    else:
                        salvate = con.execute(
                            "SELECT rowid, da_s FROM battute WHERE cattura_id = ?", (cid,)
                        ).fetchall()
                    for rowid, da_s in salvate:
                        con.execute(
                            "UPDATE battute SET segnata = ? WHERE rowid = ?",
                            (_segnata(intera, tratti, da_s), rowid),
                        )
                    conti["risegnate"] += 1
                con.execute(
                    "UPDATE fatte SET segno = ?, tratti = ?, ruolo_testo = ?, scelta = ? WHERE cattura_id = ?",
                    (*campi_fatte, cid),
                )
                continue
            try:
                battute = testo_di(cid)

            except Exception:  # noqa: BLE001
                conti["saltate"] += 1
                continue
            if (
                vecchia is not None
            ):
                _togli_battute(con, cid, vecchia[3], vecchia[4], vecchia[5])
            buone = [
                b for b in battute or [] if isinstance(b, S.Battuta) and (b.testo or "").strip()
            ]

            righe = [
                (prossimo + i, b.testo, cid, b.voce, b.da_s, _segnata(intera, tratti, b.da_s))
                for i, b in enumerate(buone)
            ]
            con.executemany(
                "INSERT INTO battute (rowid, testo, cattura_id, voce, da_s, segnata) VALUES (?, ?, ?, ?, ?, ?)",
                righe,
            )
            primo, ultimo = (prossimo, prossimo + len(righe) - 1) if righe else (None, None)
            prossimo += len(righe)
            con.execute(
                "INSERT OR REPLACE INTO fatte (cattura_id, impronta, n_battute, segno, tratti, ruolo_testo, scelta, "
                "primo_rowid, ultimo_rowid) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (cid, impronta, len(righe), *campi_fatte, primo, ultimo),
            )
            conti["cambiate" if cid in prima else "nuove"] += 1
            conti["battute"] += len(righe)
            fatte += 1
            if fatte % blocco == 0:
                con.commit()
        adesso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        con.executemany(
            "INSERT OR REPLACE INTO meta (chiave, valore) VALUES (?, ?)",
            [("versione", str(VERSIONE)), ("aggiornato", adesso)],
        )
        con.commit()
    finally:
        con.close()
    if da_capo:

        os.replace(dove, p)
    return conti


def domanda_fts(testo: str) -> str:
    ""

    parole = _PAROLA.findall(testo or "")
    if not parole:
        return ""
    pezzi = [f'"{w}"' for w in parole[:-1]]
    pezzi.append(f'"{parole[-1]}"*')
    return " ".join(pezzi)


def cerca(
    testo: str,
    *,
    quante: int = 50,
    radice: Path | None = None,
    path: Path | None = None,
) -> dict:
    ""



    p = path or percorso_cerca(radice)
    d = domanda_fts(testo)
    fuori = {"ok": True, "domanda": testo, "risultati": [], "catture": [], "c_e": p.exists()}
    if not d or not p.exists():
        return fuori
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            if "segnata" in _colonne(con, "battute") and "scelta" in _colonne(con, "fatte"):
                righe = con.execute(
                    "SELECT battute.cattura_id, voce, da_s, snippet(battute, 0, '[', ']', '…', 12), "
                    "COALESCE(segnata, 0), COALESCE(fatte.segno, ''), COALESCE(fatte.scelta, 1), "
                    "COALESCE(fatte.ruolo_testo, '') "
                    "FROM battute LEFT JOIN fatte ON fatte.cattura_id = battute.cattura_id "
                    "WHERE battute MATCH ? "
                    "ORDER BY COALESCE(segnata, 0), COALESCE(fatte.scelta, 1) DESC, rank LIMIT ?",
                    (d, int(quante)),
                ).fetchall()
            else:
                righe = [
                    (*r, 0, "", 1, "")
                    for r in con.execute(
                        "SELECT cattura_id, voce, da_s, snippet(battute, 0, '[', ']', '…', 12) "
                        "FROM battute WHERE battute MATCH ? ORDER BY rank LIMIT ?",
                        (d, int(quante)),
                    )
                ]
        finally:
            con.close()
    except (
        sqlite3.DatabaseError
    ):
        fuori["ok"] = False
        fuori["errore"] = ERRORE
        return fuori
    viste: list[str] = []
    for cid, voce, da_s, frammento, segnata, segno, scelta, ruolo in righe:
        fuori["risultati"].append(
            {
                "cattura_id": cid,
                "voce": voce,
                "da_s": da_s,
                "frammento": frammento,
                "segnata": bool(segnata),
                "segno": segno,
                "scelta": bool(scelta),
                "ruolo_testo": ruolo,
            }
        )
        if cid not in viste:
            viste.append(cid)
    fuori["catture"] = viste
    return fuori


def _piana(parola: str) -> str:
    ""
    scomposta = unicodedata.normalize("NFKD", parola.casefold())
    return "".join(c for c in scomposta if not unicodedata.combining(c))


def frammento(testo: str, domanda: str) -> str:
    ""


    parole = [_piana(w) for w in _PAROLA.findall(domanda or "")]
    if not parole or not testo:
        return testo or ""
    intere, inizio = set(parole[:-1]), parole[-1]

    def trovata(w: str) -> bool:
        p = _piana(w)
        return p in intere or p.startswith(inizio)

    pezzi = list(_PAROLA.finditer(testo))
    if not pezzi:
        return testo

    prima = next((i for i, m in enumerate(pezzi) if trovata(m.group())), 0)
    da = max(0, prima - FRAMMENTO_PRIMA)
    a = min(len(pezzi) - 1, prima + FRAMMENTO_DOPO)
    out: list[str] = ["…" if da > 0 else ""]
    pos = pezzi[da].start()
    for m in pezzi[da : a + 1]:
        out.append(testo[pos : m.start()])
        out.append(f"[{m.group()}]" if trovata(m.group()) else m.group())
        pos = m.end()
    out.append("…" if a < len(pezzi) - 1 else testo[pos:])
    return "".join(out).strip()


def cerca_catture(
    testo: str,
    *,
    radice: Path | None = None,
    path: Path | None = None,
) -> dict:
    ""














    p = path or percorso_cerca(radice)
    d = domanda_fts(testo)
    fuori: dict = {"ok": True, "domanda": testo, "c_e": p.exists(), "totale": 0, "catture": []}
    if not d or not p.exists():
        return fuori
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            nuova = "segnata" in _colonne(con, "battute") and "scelta" in _colonne(con, "fatte")
            info: dict[str, tuple[str, int, str]] = {}
            if nuova:
                info = {
                    r[0]: (r[1] or "", 1 if r[2] is None else int(r[2]), r[3] or "")
                    for r in con.execute("SELECT cattura_id, segno, scelta, ruolo_testo FROM fatte")
                }
                domanda = "SELECT rowid, cattura_id, rank, COALESCE(segnata, 0) FROM battute WHERE battute MATCH ?"
            else:
                domanda = "SELECT rowid, cattura_id, rank, 0 FROM battute WHERE battute MATCH ?"
            migliore: dict[str, list] = {}
            for rowid, cid, rank, segnata in con.execute(domanda, (d,)):
                m = migliore.get(cid)
                if m is None:
                    migliore[cid] = [rowid, rank, 1, int(segnata)]
                else:
                    m[2] += 1

                    if (int(segnata), rank) < (m[3], m[1]):
                        m[0], m[1], m[3] = rowid, rank, int(segnata)
            ordine = sorted(
                migliore.items(),
                key=lambda kv: (kv[1][3], -(info.get(kv[0], ("", 1, ""))[1]), kv[1][1], kv[0]),
            )
            rowids = [m[0] for _, m in ordine]
            battuta: dict[int, tuple] = {}
            for i in range(0, len(rowids), _BLOCCO_ROWID):
                pezzo = rowids[i : i + _BLOCCO_ROWID]
                segni = ",".join("?" * len(pezzo))
                for rowid, t, voce, da_s in con.execute(
                    f"SELECT rowid, testo, voce, da_s FROM battute WHERE rowid IN ({segni})", pezzo
                ):
                    battuta[rowid] = (t, voce, da_s)
        finally:
            con.close()
    except sqlite3.DatabaseError:
        fuori["ok"] = False
        fuori["errore"] = ERRORE
        return fuori
    for cid, (rowid, _rank, n, segnata) in ordine:
        t, voce, da_s = battuta.get(rowid, ("", "", None))
        segno, scelta, ruolo = info.get(cid, ("", 1, ""))
        fuori["catture"].append(
            {
                "cattura_id": cid,
                "voce": voce,
                "da_s": da_s,
                "frammento": frammento(t, testo),
                "battute": n,
                "segnata": bool(segnata),
                "segno": segno,
                "scelta": bool(scelta),
                "ruolo_testo": ruolo,
            }
        )
    fuori["totale"] = len(fuori["catture"])
    return fuori

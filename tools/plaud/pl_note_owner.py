#!/usr/bin/env python3
""



































from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))





_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

from tools import dati_propri  # noqa: E402
from tools import titolare as _titolare  # noqa: E402
from tools.plaud import pl_v4  # noqa: E402

_RADICE = os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data"
DATA = Path(os.environ.get("SBK_DATA") or _RADICE)
OUT = DATA / "plaud" / "note-owner"


CONTROLLATE = "_controllate.json"

RIASSUNTI = DATA / "plaud" / "riassunti"






MIGRAZIONE = dati_propri.carica("pl_note", "MIGRAZIONE", "", facoltativa=True)
if not isinstance(MIGRAZIONE, str):
    MIGRAZIONE = ""


NOTE_V4 = "MARK_MEMO"
PUNTI_V4 = "HIGHLIGHTS"

AVVOLTE_IN = ("mark_memo", "source_content")

PAUSA = 0.4

SENZA_TESTO = ("highlighted", "available after transcription")


def minuto(ms: int | float) -> str:
    s = int((ms or 0) // 1000)
    return (
        f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"
    )


def note_da(mark_memo: list, high_light: list) -> list[dict]:
    ""
    plaud = {
        h.get("timestamp"): (h.get("title") or "").strip()
        for h in high_light or []
        if isinstance(h, dict)
    }
    out = []
    for m in mark_memo or []:
        if not isinstance(m, dict) or m.get("is_user_deleted"):
            continue
        ms = m.get("timestamp") or 0
        testo = (m.get("mark_content") or "").strip()

        vuota = m.get("mark_type") != 3 or not testo or any(p in testo.lower() for p in SENZA_TESTO)
        out.append({
            "ms": ms,
            "minuto": minuto(ms),
            "tipo": "segno" if vuota else "nota",
            "testo": "" if vuota else testo,
            "scritta_da_owner": not vuota,
            "plaud_dice": _senza_segnaposto(
                (plaud.get(ms) or ("" if not vuota else testo)) if plaud.get(ms) != testo or vuota else ""),
        })
    return sorted(out, key=lambda x: x["ms"])


def _senza_segnaposto(testo: str) -> str:
    ""

    return "" if any(p in testo.lower() for p in SENZA_TESTO) else testo


def elenco_da(grezzo) -> list:
    ""

    if isinstance(grezzo, list):
        return grezzo
    if isinstance(grezzo, dict):
        for k in AVVOLTE_IN:
            if isinstance(grezzo.get(k), list):
                return grezzo[k]
    return []


def punti_da(mark_memo: list) -> list:
    ""

    return [
        {"timestamp": m.get("timestamp"), "title": m["title"]}
        for m in mark_memo or []
        if isinstance(m, dict) and isinstance(m.get("title"), str) and m["title"].strip()
    ]


def punti_di_prima(path: Path, punti: list) -> list:
    ""



    try:
        prima = json.loads(path.read_text()).get("note") or []
    except (OSError, json.JSONDecodeError, AttributeError):
        return punti
    nuovi = {x.get("timestamp") for x in punti if isinstance(x, dict)}
    vecchi = [
        {"timestamp": n.get("ms"), "title": n["plaud_dice"]}
        for n in prima
        if isinstance(n, dict) and n.get("plaud_dice") and n.get("ms") not in nuovi
    ]
    return [*punti, *vecchi]


def _scarica(url: str, scarica=pl_v4.scarica_url) -> list | None:
    ""

    try:
        grezzo = json.loads(scarica(url).decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return None
    if isinstance(grezzo, list) or (
        isinstance(grezzo, dict) and any(isinstance(grezzo.get(k), list) for k in AVVOLTE_IN)
    ):
        return elenco_da(grezzo)
    return None


class Plaud(pl_v4.Plaud4):
    ""


    def __init__(self, pausa: float = PAUSA, **kw) -> None:
        super().__init__(pausa=pausa, **kw)

    def scarica(self, url: str) -> bytes:
        return pl_v4.scarica_url(url, opener=self._opener)

    def elenco(self) -> list[dict]:
        ""

        try:
            return super().elenco()
        except pl_v4.ElencoRifiutato as e:
            raise RuntimeError(
                f"lista file Plaud rifiutata dal server: status={e.status} msg={e.msg!r}"
            ) from e

    def dettaglio(self, identificativo: str) -> dict:
        ""
        if identificativo.startswith(pl_v4.PREFISSI):
            return pl_v4.dettaglio(self._get_rinnovando, identificativo)
        return super().dettaglio(identificativo)

    def dettaglio_se_c_e(self, file_id_v4: str) -> dict | None:
        ""

        d = self._get_rinnovando(pl_v4.DETTAGLIO.format(urllib.parse.quote(file_id_v4)))
        if d.get("status") in pl_v4.NON_TROVATA:
            return None
        return pl_v4.dettaglio(lambda _path: d, file_id_v4)


def versione_di(voce: dict) -> int | None:
    ""

    v = voce.get("version_ms")
    return v // 1000 if isinstance(v, int) and not isinstance(v, bool) else None


def _versione_salvata(path: Path):
    try:
        return json.loads(path.read_text()).get("version")
    except (OSError, json.JSONDecodeError, AttributeError):
        return None


def _scrivi(dest: Path, dato) -> None:
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(dato, ensure_ascii=False, indent=1))
    tmp.replace(dest)


def seme_controllate(out: Path | None = None, riassunti: Path | None = None) -> dict[str, int]:
    ""


    out, riassunti = out or OUT, riassunti or RIASSUNTI
    seme: dict[str, int] = {}
    for p in riassunti.glob("*.json") if riassunti.exists() else []:
        try:
            d = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(d, dict) or not isinstance(d.get("version"), int):
            continue
        if str(d.get("letto") or "9") >= MIGRAZIONE or (out / f"{p.stem}.json").exists():
            continue
        seme[p.stem] = d["version"]
    return seme


def leggi_controllate(out: Path | None = None) -> dict[str, int]:
    ""
    out = out or OUT
    path = out / CONTROLLATE
    if not path.exists():
        return seme_controllate(out)
    try:
        d = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return d if isinstance(d, dict) else {}



SENZA_MEMO = "senza_memo"
ILLEGGIBILE = "illeggibile"


def note_della_voce(p: Plaud, voce: dict) -> tuple[list, list] | str | None:
    ""


    dati = p.dettaglio_se_c_e(voce["file_id"])
    if dati is None:
        return None
    o = pl_v4.oggetto(dati, NOTE_V4)
    if not o or not o.get("content_url"):
        return SENZA_MEMO
    mm = _scarica(o["content_url"], p.scarica)
    if mm is None:
        return ILLEGGIBILE
    h = pl_v4.oggetto(dati, PUNTI_V4)
    hl = (
        (_scarica(h["content_url"], p.scarica) or [])
        if h and h.get("content_url")
        else punti_da(mm)
    )
    return mm, hl


def aggiorna(pausa: float = PAUSA, p: Plaud | None = None, out: Path | None = None) -> dict:
    out = out or OUT
    out.mkdir(parents=True, exist_ok=True)
    p = p or Plaud(pausa=pausa)


    voci = p.elenco()
    controllate = leggi_controllate(out)
    prima = dict(controllate)
    con = letti = invariati = tenute = 0
    try:
        for voce in voci:
            fid = pl_v4.id32(voce["file_id"])
            dest = out / f"{fid}.json"
            versione = versione_di(voce)
            if dest.exists() and _versione_salvata(dest) == versione:
                invariati += 1
                con += 1
                continue
            if not dest.exists() and versione is not None and controllate.get(fid) == versione:
                continue
            trovate = note_della_voce(p, voce)
            if trovate is None:

                continue
            if trovate in (SENZA_MEMO, ILLEGGIBILE):
                if dest.exists():


                    tenute += 1
                    con += 1
                elif trovate == SENZA_MEMO and versione is not None:
                    controllate[fid] = versione

                continue
            mm, hl = trovate
            if not mm and not dest.exists():

                if versione is not None:
                    controllate[fid] = versione
                continue
            doc = {"id": fid, "letto": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": versione,
                   "titolo": voce.get("name"), "note": note_da(mm, punti_di_prima(dest, hl))}
            _scrivi(dest, doc)
            controllate.pop(fid, None)
            letti += 1
            con += 1
    finally:


        if controllate != prima or not (out / CONTROLLATE).exists():
            _scrivi(out / CONTROLLATE, controllate)
    return {
        "registrazioni_con_note": con,
        "lette_ora": letti,
        "invariate": invariati,
        "tenute_senza_memo": tenute,
    }


def note_di(file_id: str) -> list[dict]:
    ""
    p = OUT / f"{file_id}.json"
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text()).get("note") or []
    except json.JSONDecodeError:
        return []


def main() -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "The notes you put on recordings from the Plaud app (“marks”), kept locally.",
        )
    )


    aiuto = "prints the saved notes, newest first"
    ap.add_argument("--show", dest="mostra", action="store_true", help=aiuto)
    a = ap.parse_args()
    if a.mostra:
        for f in sorted(OUT.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            if f.name.startswith("_"):
                continue
            d = json.loads(f.read_text())
            print(f"{d['id'][:8]} · {d.get('titolo') or ''}")
            for n in d["note"]:
                print(f"   {n['minuto']:>8}  {n['tipo']:<5} {n['testo'] or n['plaud_dice']}")
        return 0
    r = aggiorna()
    print(
        F(
            f"note {_titolare.T.it.di}: {r['registrazioni_con_note']} registrazioni con note, lette ora {r['lette_ora']}, "
            f"invariate {r['invariate']}",
            f"{_titolare.T.en.Di} notes: {r['registrazioni_con_note']} recordings with notes, read now {r['lette_ora']}, "
            f"unchanged {r['invariate']}",
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

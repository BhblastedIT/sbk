""































from __future__ import annotations

import argparse
import bisect
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path





_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402


MARGINE = dt.timedelta(minutes=15)

MAX_EVENTO = dt.timedelta(hours=12)

ALTA_COPERTURA, ALTA_INIZIO = 0.5, dt.timedelta(minutes=10)
MEDIA_COPERTURA = 0.25
USCITA = "_calendar_crossref.json"


def radice() -> Path:
    ""
    r = os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data"
    return Path(os.environ.get("SBK_DATA") or r)


def _locale(s: str) -> dt.datetime | None:
    ""
    try:
        t = dt.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None
    if t.tzinfo is not None:
        t = t.astimezone().replace(tzinfo=None)
    return t


def file_grezzi(raw: Path) -> dict[str, str]:
    ""
    out: dict[str, str] = {}
    for t in sorted(raw.glob("*.txt")):
        try:
            with t.open(errors="ignore") as h:
                testa = h.read(400)
        except OSError:
            continue
        m = re.search(r"# ID:\s*(\S+)", testa)
        if m and t.with_suffix(".json").exists():
            out[m.group(1)] = t.stem
    return out


def _invitati(valore) -> list[str]:
    ""
    if not valore:
        return []
    try:
        elenco = json.loads(valore) if isinstance(valore, str) else list(valore)
    except (TypeError, ValueError):
        return []
    out: list[str] = []
    for a in elenco:
        if isinstance(a, dict):
            email = str(a.get("email") or "").strip().lower()
            if str(a.get("status") or "").lower() == "declined":
                continue
        else:
            email = str(a or "").strip().lower()
        if "@" in email and email not in out:
            out.append(email)
    return out


def carica_appuntamenti(cartella: Path) -> list[dict]:
    ""

    import pyarrow.parquet as pq

    colonne = ("summary", "start_datetime", "end_datetime", "attendees", "status", "self_status")
    per_chiave: dict[tuple[str, dt.datetime], dict] = {}
    for f in sorted(cartella.glob("*/events.parquet")):
        nomi = set(pq.read_schema(f).names)
        if not {"summary", "start_datetime"} <= nomi:
            continue
        t = pq.read_table(f, columns=[c for c in colonne if c in nomi]).to_pylist()
        for r in t:
            if (
                str(r.get("status") or "") == "cancelled"
                or str(r.get("self_status") or "") == "declined"
            ):
                continue
            titolo = " ".join(str(r.get("summary") or "").split())
            s = str(r.get("start_datetime") or "")
            if not titolo or len(s) <= 10:
                continue
            a = _locale(s)
            if a is None:
                continue
            b = _locale(str(r.get("end_datetime") or "")) or a + dt.timedelta(minutes=30)
            if b <= a:
                b = a + dt.timedelta(minutes=30)
            if b - a > MAX_EVENTO:
                continue
            k = (titolo.lower(), a)
            x = per_chiave.setdefault(
                k,
                {
                    "titolo": titolo,
                    "a": a,
                    "b": b,
                    "inizio": s,
                    "calendario": f.parent.name,
                    "invitati": [],
                },
            )
            for e in _invitati(r.get("attendees")):
                if e not in x["invitati"]:
                    x["invitati"].append(e)
    return sorted(per_chiave.values(), key=lambda x: (x["a"], x["titolo"]))


def _fiducia(inizio: dt.datetime, fine: dt.datetime, e: dict) -> tuple[str, float]:
    ""

    sopra = (min(fine, e["b"]) - max(inizio, e["a"])).total_seconds()
    corta = min((fine - inizio).total_seconds(), (e["b"] - e["a"]).total_seconds()) or 1.0
    parte = max(0.0, sopra) / corta
    if parte >= ALTA_COPERTURA and abs(e["a"] - inizio) <= ALTA_INIZIO:
        return "high", parte
    if parte >= MEDIA_COPERTURA:
        return "medium", parte
    return "low", parte


def incrocia(registrazioni: list[dict], appuntamenti: list[dict], grezzi: dict[str, str]) -> dict:
    ""
    voci: list[dict] = []
    contate = 0
    inizi = [e["a"] for e in appuntamenti]
    for r in registrazioni:
        if not r.get("id") or r.get("sostituita_da"):
            continue
        inizio = _locale(str(r.get("inizio") or ""))
        if inizio is None:
            continue
        contate += 1
        fine = inizio + dt.timedelta(minutes=max(1.0, float(r.get("durata_min") or 0)))
        candidati = []

        da = bisect.bisect_left(inizi, inizio - MARGINE - MAX_EVENTO)
        for e in appuntamenti[da:]:
            if e["a"] > fine + MARGINE:
                break
            if e["b"] < inizio - MARGINE:
                continue
            fid, parte = _fiducia(inizio, fine, e)
            candidati.append((parte, len(e["invitati"]), e, fid))
        if not candidati:
            continue
        candidati.sort(key=lambda x: (-x[0], -x[1], x[2]["a"], x[2]["titolo"]))
        _, _, e, fid = candidati[0]
        voce = {
            "plaud_id": r["id"],
            "plaud_filename": grezzi.get(r["id"]) or str(r.get("titolo") or ""),
            "plaud_date": inizio.date().isoformat(),
            "plaud_duration_sec": round(float(r.get("durata_min") or 0) * 60.0, 1),
            "calendar_event": e["titolo"],
            "calendar_source": e["calendario"],
            "calendar_date": e["a"].date().isoformat(),
            "calendar_start": e["inizio"],
            "attendees": list(e["invitati"]),
            "match_confidence": fid,
        }
        if len(candidati) > 1:
            voce["alternative_matches"] = [
                {
                    "calendar_event": x["titolo"],
                    "calendar_start": x["inizio"],
                    "match_confidence": f,
                }
                for _, _, x, f in candidati[1:4]
            ]
        voci.append(voce)
    per_fiducia = {
        k: sum(1 for v in voci if v["match_confidence"] == k) for k in ("high", "medium", "low")
    }
    return {
        "come": "For each recording in the Plaud overview, the appointment with a time that overlaps it (15 minutes "
        "of margin) in the local calendars, with the guests who did not decline. Rebuilt by "
        "tools/plaud/pl_incroci_calendario.py, without models.",
        "total_plaud_files": contate,
        "matched": len(voci),
        "unmatched": contate - len(voci),
        "confidence_breakdown": per_fiducia,
        "matches": voci,
    }


def scrivi(doc: dict, dest: Path) -> None:
    ""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, dest)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "The cross-reference between Plaud recordings and calendar appointments, rebuilt every run without models.",
        )
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help=F("stampa i conti e non scrive", "prints the counts and does not write"),
    )
    a = ap.parse_args(argv)
    r = radice()


    if not (r / "plaud" / "quadro" / "quadro.json").exists():
        print(
            F(
                "pl_incroci_calendario: niente da incrociare, nessun quadro di Plaud",
                "pl_incroci_calendario: nothing to cross-reference, no Plaud board",
            )
        )
        return 0
    try:
        quadro = json.loads((r / "plaud" / "quadro" / "quadro.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(
            F(
                f"pl_incroci_calendario: il quadro di Plaud non si legge, {type(e).__name__}: {e}",
                f"pl_incroci_calendario: the Plaud board cannot be read, {type(e).__name__}: {e}",
            ),
            file=sys.stderr,
        )
        return 1
    appuntamenti = carica_appuntamenti(r / "calendars")
    grezzi = file_grezzi(r / "plaud" / "raw")
    doc = incrocia(quadro.get("registrazioni") or [], appuntamenti, grezzi)
    cb = doc["confidence_breakdown"]
    print(
        F(
            f"pl_incroci_calendario: {doc['matched']} registrazioni su {doc['total_plaud_files']} con un appuntamento "
            f"(alta {cb['high']}, media {cb['medium']}, bassa {cb['low']}); {len(appuntamenti)} appuntamenti con "
            f"orario, {len(grezzi)} file grezzi",
            f"pl_incroci_calendario: {doc['matched']} recordings out of {doc['total_plaud_files']} with an appointment "
            f"(high {cb['high']}, medium {cb['medium']}, low {cb['low']}); {len(appuntamenti)} timed appointments, "
            f"{len(grezzi)} raw files",
        )
    )
    if a.dry_run:
        return 0
    scrivi(doc, r / "plaud" / "raw" / USCITA)
    return 0


if __name__ == "__main__":
    sys.exit(main())

""

















from __future__ import annotations

import argparse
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

_RADICE = os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data"
DATA = Path(os.environ.get("SBK_DATA") or _RADICE)
QUADRO = DATA / "plaud" / "quadro"
CALENDARI = DATA / "calendars"
USCITA = "contesto.json"


PERIODO_NO = re.compile(
    r"birthday|compleann|\bokrs?\b|performance review|\bcycle\b|calibration|^\s*office\s*$|^\s*home\s*$",
    re.I,
)
VIAGGIO = re.compile(
    r"^\s*(trip|train|treno|volo|flight|viaggio|transfer|partenza|rientro)\b", re.I
)

LUOGO_CALL = re.compile(
    r"https?://|meet\.google|zoom\.us|teams\.microsoft|telefon|\btel\b|cellulare|whatsapp|chiamata|\bcall\b|"
    r"^\s*\+?\d[\d\s./-]{7,}",
    re.I,
)
MAX_GIORNATA = 6
MAX_PERIODO_GIORNI = 10


def _locale(s: str) -> dt.datetime | None:
    ""
    try:
        t = dt.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None
    if t.tzinfo is not None:
        t = t.astimezone().replace(tzinfo=None)
    return t


def _corto(s: str, n: int = 80) -> str:
    s = " ".join((s or "").split()).strip(" ,;")
    return s if len(s) <= n else s[: n - 1].rstrip(" ,;") + "…"


def _titolo_viaggio(s: str) -> str:
    ""
    return _corto(s.split(",")[0], 70)


def carica_eventi(cartella: Path = CALENDARI) -> tuple[list[dict], list[dict]]:
    ""

    import duckdb

    if not list(cartella.glob("*/events.parquet")):
        return [], []
    con = duckdb.connect()
    con.execute("set memory_limit='1GB'; set threads=2")
    righe = con.execute(
        "select distinct summary, start_datetime, end_datetime, coalesce(location,''), coalesce(conference_url,'') <> '' "
        f"from read_parquet('{cartella}/*/events.parquet', union_by_name=true) "
        "where coalesce(status,'') <> 'cancelled' and coalesce(self_status,'') <> 'declined'"
    ).fetchall()
    con.close()
    orari: dict[tuple, dict] = {}
    interi: dict[tuple, dict] = {}
    for titolo, s, e, luogo, conf in righe:
        titolo = " ".join((titolo or "").split())
        if not titolo or not s:
            continue
        if len(s) <= 10:
            try:
                a, b = dt.date.fromisoformat(s[:10]), dt.date.fromisoformat((e or s)[:10])
            except ValueError:
                continue
            if b <= a:
                b = a + dt.timedelta(days=1)
            if (b - a).days > MAX_PERIODO_GIORNI or PERIODO_NO.search(titolo):
                continue
            interi.setdefault((titolo.lower(), a), {"titolo": titolo, "da": a, "a": b})
            continue
        a, b = _locale(s), _locale(e) if e else None
        if a is None:
            continue
        if b is None or b <= a:
            b = a + dt.timedelta(minutes=30)
        if b - a > dt.timedelta(hours=12):
            continue
        call = bool(conf) or bool(LUOGO_CALL.search(luogo))
        luogo = "" if LUOGO_CALL.search(luogo) else _corto(luogo, 70)
        k = (titolo.lower(), a)
        x = orari.setdefault(k, {"titolo": titolo, "a": a, "b": b, "luogo": luogo, "call": call})
        x["luogo"] = x["luogo"] or luogo
        x["call"] = x["call"] or call
    return sorted(orari.values(), key=lambda x: x["a"]), sorted(
        interi.values(), key=lambda x: x["da"]
    )


def contesto_di(inizio: dt.datetime, minuti: float, orari: list[dict], interi: list[dict]) -> dict:
    ""
    fine = inizio + dt.timedelta(minutes=max(1.0, minuti or 0))
    giorno = inizio.date()
    del_giorno = [e for e in orari if e["a"].date() == giorno]
    tenuti = []
    for e in del_giorno:
        durante = e["a"] <= fine + dt.timedelta(minutes=15) and e["b"] >= inizio - dt.timedelta(
            minutes=15
        )
        if durante or e["luogo"] or e["call"]:
            tenuti.append((e, durante))
    if len(tenuti) > MAX_GIORNATA:

        vicino = sorted(tenuti, key=lambda x: (not x[1], abs((x[0]["a"] - inizio).total_seconds())))
        tenuti = sorted(vicino[:MAX_GIORNATA], key=lambda x: x[0]["a"])
    giornata = [
        {
            "ora": e["a"].strftime("%H:%M"),
            "fine": e["b"].strftime("%H:%M"),
            "titolo": _corto(e["titolo"]),
            "luogo": e["luogo"],
            "call": e["call"],
            "durante": durante,
        }
        for e, durante in tenuti
    ]
    periodo = []
    for e in interi:
        if e["da"] <= giorno < e["a"] and _corto(e["titolo"]) not in periodo:
            periodo.append(_corto(e["titolo"]))
    viaggio = None
    for e in reversed(orari):
        if e["a"] > inizio:
            continue
        if inizio - e["a"] > dt.timedelta(days=3):
            break
        if VIAGGIO.search(e["titolo"]):
            viaggio = {"giorno": e["a"].date().isoformat(), "ora": e["a"].strftime("%H:%M"),
                       "titolo": _titolo_viaggio(e["titolo"])}
            break
    return {"giornata": giornata, "periodo": periodo[:4], "viaggio": viaggio}


def raccogli(quadro: dict, orari: list[dict], interi: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for r in quadro.get("registrazioni") or []:
        inizio = _locale(r.get("inizio") or "")
        if not r.get("id") or inizio is None:
            continue
        out[r["id"]] = contesto_di(inizio, r.get("durata_min") or 0, orari, interi)
    con = sum(1 for x in out.values() if x["giornata"] or x["periodo"] or x["viaggio"])
    return {
        "come": "For each recording, that day's commitments with a place or a call, the all-day periods and "
        "the last trip in the three days before, from the local calendars.",
        "totali": {"registrazioni": len(out), "con_contesto": con},
        "registrazioni": dict(sorted(out.items())),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "Where you were and what was on your calendar when you recorded: the context of each recording, to help remember it.",
        )
    )


    aiuto = "prints the counts and does not write"
    ap.add_argument("--dry-run", dest="prova", action="store_true", help=aiuto)
    a = ap.parse_args(argv)
    try:
        quadro = json.loads((QUADRO / "quadro.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(
            F(
                f"pl_contesto: il quadro non si legge, {type(e).__name__}: {e}",
                f"pl_contesto: quadro.json cannot be read, {type(e).__name__}: {e}",
            ),
            file=sys.stderr,
        )
        return 1
    orari, interi = carica_eventi()
    doc = raccogli(quadro, orari, interi)
    t = doc["totali"]
    print(f"pl_contesto: {t['con_contesto']} recordings out of {t['registrazioni']} with something from the calendar "
          f"({len(orari)} timed events, {len(interi)} all-day)")
    if a.prova:
        return 0
    dest = QUADRO / USCITA
    tmp = dest.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())

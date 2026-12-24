#!/usr/bin/env python3
""























from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools.plaud import pl_v4  # noqa: E402
from tools.plaud.pl_note_owner import Plaud, minuto, versione_di  # noqa: E402



_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

DATA = Path(os.environ.get("SBK_DATA", Path.home() / ".sbk-data"))
OUT = DATA / "plaud" / "riassunti"

RIASSUNTO_V4 = pl_v4.RIASSUNTO
SCALETTA_V4 = pl_v4.SCHEMA

PAUSA = 0.4


def scaletta_da(grezza: list) -> list[dict]:
    ""
    out = []
    for x in grezza or []:
        if not isinstance(x, dict) or not str(x.get("topic") or "").strip():
            continue
        da = int(x.get("start_time") or 0)
        out.append(
            {
                "da_ms": da,
                "a_ms": int(x.get("end_time") or 0),
                "minuto": minuto(da),
                "tema": str(x["topic"]).strip(),
            }
        )
    return sorted(out, key=lambda y: y["da_ms"])


def elenco(p: Plaud) -> list[dict]:
    ""


    return [v for v in p.elenco() if pl_v4.trascritta(v)]


def riassunto_e_scaletta(p: Plaud, voce: dict) -> tuple[str, list[dict]] | None:
    ""

    dati = p.dettaglio_se_c_e(voce["file_id"])
    if dati is None:
        return None
    testo = lambda o: p.scarica(o["content_url"]).decode("utf-8", "replace")  # noqa: E731
    o = pl_v4.oggetto(dati, RIASSUNTO_V4)
    riassunto = testo(o) if o and o.get("content_url") else ""
    o = pl_v4.oggetto(dati, SCALETTA_V4)
    try:
        scaletta = scaletta_da(json.loads(testo(o))) if o and o.get("content_url") else []
    except json.JSONDecodeError:
        scaletta = []
    return riassunto, scaletta


def aggiorna(
    massimo: int | None = None,
    pausa: float = PAUSA,
    p: Plaud | None = None,
    out: Path | None = None,
) -> dict:
    out = out or OUT
    out.mkdir(parents=True, exist_ok=True)
    p = p or Plaud(pausa=pausa)
    tutte = elenco(p)
    letti = invariati = senza = 0
    for f in tutte:
        if massimo is not None and letti >= massimo:
            break
        fid = pl_v4.id32(f["file_id"])
        dest = out / f"{fid}.json"
        versione = versione_di(f)
        if dest.exists():
            try:
                if json.loads(dest.read_text()).get("version") == versione:
                    invariati += 1
                    continue
            except json.JSONDecodeError:
                pass
        letti_ora = riassunto_e_scaletta(p, f)
        if letti_ora is None:
            continue
        riassunto, scaletta = letti_ora
        if not riassunto and not scaletta:
            senza += 1
        doc = {"id": fid, "letto": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": versione,
               "titolo": f.get("name"), "riassunto": riassunto.strip(), "scaletta": scaletta}
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
        tmp.replace(dest)
        letti += 1
    return {
        "trascritte_su_plaud": len(tutte),
        "lette_ora": letti,
        "invariate": invariati,
        "senza_riassunto_ne_scaletta": senza,
    }


def di(file_id: str) -> dict:
    ""
    p = OUT / f"{file_id}.json"
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except json.JSONDecodeError:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "The summaries and outlines Plaud has already written for each recording, kept locally.",
        )
    )
    ap.add_argument("--massimo", type=int)
    a = ap.parse_args()
    print(json.dumps(aggiorna(a.massimo), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

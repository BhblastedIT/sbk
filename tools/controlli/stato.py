""









from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sorgenti  # noqa: E402
from controlli import FALLITE, NON_CONTANO  # noqa: E402

from sbk_config import DATA_ROOT, scrivi_atomico  # noqa: E402

FORMATO = "%Y-%m-%dT%H:%M:%S"


SVEGLIA_MASSIMA_MIN = 15

STATI = ("attivo", "parziale", "spento", "non esiste")


def cartella() -> Path:
    return Path(os.environ.get("SBK_CONTROLLI_DIR") or DATA_ROOT / "system" / "controlli")


def registro_giri() -> Path:
    ""
    return cartella() / "giri.jsonl"


def lucchetto_giri() -> Path:
    ""
    return Path(os.environ.get("SBK_CONTROLLI_LOCK") or DATA_ROOT / ".locks" / "controlli.lock")


def _file(sid: str) -> Path:
    return cartella() / f"{sid}.json"


def leggi(sid: str, *, adesso: datetime | None = None, dove: Path | None = None) -> dict:
    ""
    f = Path(dove) / f"{sid}.json" if dove else _file(sid)
    try:
        testo = f.read_text(encoding="utf-8")
    except OSError:
        return {}
    try:
        d = json.loads(testo)
        if isinstance(d, dict):
            return d
    except ValueError:
        pass
    ora = (adesso or datetime.now()).strftime("%Y%m%d-%H%M%S")
    try:
        f.rename(f.with_name(f"{f.name}.rotto-{ora}"))
    except OSError:
        pass
    return {}


def scrivi(sid: str, d: dict) -> None:
    cartella().mkdir(parents=True, exist_ok=True)
    scrivi_atomico(_file(sid), json.dumps(d, ensure_ascii=False, indent=1))


def _data(s: str | None) -> datetime | None:
    try:
        return datetime.strptime(s or "", FORMATO)
    except ValueError:
        return None


def dopo_il_giro(prima: dict, *, nota: str, adesso: datetime, cursore: dict | None = None,
                 nuovi: int = 0, rc_scarico: int | None = None, conti: dict | None = None,
                 errore: str = "") -> dict:
    ""





    d = dict(prima)
    d["ultimo_giro"] = adesso.strftime(FORMATO)
    d["nota"] = nota
    d["nuovi"] = nuovi
    d["rc_scarico"] = rc_scarico
    d["conti"] = dict(conti or {})

    d["errore"] = errore or None
    fallito = nota in FALLITE or (
        nota in ("nuovi", "cursore_scaduto") and rc_scarico not in (0, None)
    )
    if nota in NON_CONTANO or (
        nota in ("nuovi", "cursore_scaduto") and rc_scarico in (75, 69, 130)
    ):
        return d
    if fallito:
        d["falliti_di_fila"] = int(prima.get("falliti_di_fila") or 0) + 1
        d["serie_dal"] = prima.get("serie_dal") or d["ultimo_giro"]
        return d
    d["ultima_lettura"] = d["ultimo_giro"]
    if cursore is not None:
        d["cursore"] = cursore
    d["falliti_di_fila"] = 0
    d["serie_dal"] = None
    return d


def minuti_per(sid: str, imp: dict, ora: datetime) -> int:
    ""

    dalle, alle = int(imp.get("dalle", 8)), int(imp.get("alle", 22))
    if dalle <= ora.hour < alle:
        s = sorgenti.SORGENTI[sid].frequenza
        return int(imp.get(f"ogni_{sid}") or (s.ogni_minuti if s else 0))
    return int(imp.get("di_notte") or 0)


def prossimo(sid: str, d: dict, imp: dict, adesso: datetime) -> datetime | None:
    ""

    if not imp.get("acceso"):
        return None
    base = _data(d.get("ultimo_giro"))
    if base is None:
        if minuti_per(sid, imp, adesso) != 0:
            return adesso

        base = adesso
    passo = minuti_per(sid, imp, base)
    candidato = base + timedelta(minutes=passo) if passo else None
    dalle = int(imp.get("dalle", 8))
    if candidato is not None and minuti_per(sid, imp, candidato) == 0:
        candidato = None
    if candidato is None:

        mattina = base.replace(hour=dalle, minute=0, second=0, microsecond=0)
        if mattina <= base:
            mattina += timedelta(days=1)
        candidato = mattina
    return candidato


def scheda(sid: str, imp: dict, adesso: datetime) -> dict:
    ""
    s = sorgenti.SORGENTI.get(sid)
    if s is None or not s.controllo or not s.frequenza:
        return {"fonte": sid, "stato": "non esiste"}
    d = leggi(sid, adesso=adesso)
    p = prossimo(sid, d, imp, adesso)
    if not imp.get("acceso"):
        st = "spento"
    elif int(d.get("falliti_di_fila") or 0) > 0:
        st = "parziale"
    else:
        st = "attivo"
    return {
        "fonte": sid,
        "stato": st,
        "ultimo_giro": d.get("ultimo_giro"),
        "ultima_lettura": d.get("ultima_lettura"),
        "nota": d.get("nota"),
        "nuovi": int(d.get("nuovi") or 0),
        "falliti_di_fila": int(d.get("falliti_di_fila") or 0),
        "serie_dal": d.get("serie_dal"),
        "prossimo": p.strftime(FORMATO) if p else None,
        "ogni_minuti": minuti_per(sid, imp, adesso),
    }


def file_attesa() -> Path:
    ""

    return cartella() / "attesa.json"


def scrivi_attesa(fino: datetime, perche: str) -> None:
    cartella().mkdir(parents=True, exist_ok=True)
    scrivi_atomico(file_attesa(), json.dumps({"fino": fino.strftime(FORMATO), "perche": perche}))


def leggi_attesa(adesso: datetime) -> datetime | None:
    ""
    try:
        d = json.loads(file_attesa().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    fino = _data(d.get("fino")) if isinstance(d, dict) else None
    return fino if fino is not None and fino > adesso else None


def sveglia(schede: list[dict], imp: dict, adesso: datetime) -> str | None:
    ""


    if not imp.get("acceso"):
        return None
    tetto = adesso + timedelta(minutes=SVEGLIA_MASSIMA_MIN)
    prossimi = [_data(x.get("prossimo")) for x in schede if x.get("prossimo")]
    prima = min([p for p in prossimi if p is not None] + [tetto])
    attesa = leggi_attesa(adesso)
    if attesa is not None:
        prima = max(prima, min(attesa, tetto))
    return max(prima, adesso).strftime(FORMATO)


def da_fare(imp: dict, adesso: datetime, *, una: str | None = None) -> list[str]:
    ""
    fonti = sorgenti.con_controllo()
    if una is not None:
        return [una] if una in fonti else []
    out = []
    for sid in fonti:
        p = prossimo(sid, leggi(sid, adesso=adesso), imp, adesso)
        if p is not None and p <= adesso:
            out.append(sid)
    return out

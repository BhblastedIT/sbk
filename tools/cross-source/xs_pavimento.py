""





















from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from pathlib import Path


CAMPO = "date_pavimento"

TUTTO = "tutto"
SCHEMA_CONTO = 1
SCHEMA_PAVIMENTO = 1

CAMPI_CONTO = (
    "documenti",
    "fuori_pavimento",
    "fuori_pavimento_da_leggere",
    "senza_data",
    "letti",
    "da_leggere",
    "richieste",
    "caratteri_ingresso",
)

VARIABILI_DELLA_CATENA = ("SBK_STADIO_ID", "SBK_CODA_RUN")

SCHEMA_CANCELLO_CON_ESCLUSE = 2

_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


def radice() -> Path:
    ""
    return Path(os.environ.get("SBK_DATA_ROOT", str(Path.home() / ".sbk-data")))





def aggiungi_opzioni(parser) -> None:
    ""
    parser.add_argument(
        "--dal",
        default=None,
        metavar="YYYY-MM-DD",
        help="The floor for all sources: a document dated before this one generates no requests. "
        "Without it, the stage reads everything",
    )
    parser.add_argument(
        "--dal-fonte",
        action="append",
        default=[],
        metavar="FONTE=YYYY-MM-DD|tutto",
        help="The floor of one source (repeatable), wins over --dal; «tutto» reads it whole",
    )
    parser.add_argument(
        "--json",
        default=None,
        metavar="PERCORSO",
        help="With --dry-run: writes the dry count as JSON (documents, below the floor, read, to read, "
        "requests, characters) to this file",
    )


def _data_valida(testo: str) -> str:
    m = _ISO.match(testo.strip())
    if not m or len(testo.strip()) != 10:
        raise ValueError(f"invalid date: {testo!r} (YYYY-MM-DD needed)")
    date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return testo.strip()


def pavimento_da_argomenti(args, fonti: Iterable[str]) -> dict[str, str | None]:
    ""

    fonti = list(fonti)
    base = _data_valida(args.dal) if getattr(args, "dal", None) else None
    pav: dict[str, str | None] = dict.fromkeys(fonti, base)
    for voce in getattr(args, "dal_fonte", None) or []:
        if "=" not in voce:
            raise ValueError(f"--dal-fonte {voce!r}: FONTE=YYYY-MM-DD or FONTE={TUTTO} needed")
        fonte, valore = (x.strip() for x in voce.split("=", 1))
        if fonte not in pav:
            raise ValueError(
                f"--dal-fonte: unknown source {fonte!r} (there are: {', '.join(fonti)})"
            )
        pav[fonte] = None if valore == TUTTO else _data_valida(valore)
    return pav


def controlla_json(args, parser) -> None:
    ""
    if getattr(args, "json", None) and not getattr(args, "dry_run", False):
        parser.error("--json only works with --dry-run")





def data_iso(valore) -> str:
    ""

    if valore is None:
        return ""
    if isinstance(valore, float) and math.isnan(valore):
        return ""
    if hasattr(valore, "to_pydatetime"):
        try:
            valore = valore.to_pydatetime()
        except (ValueError, TypeError):
            return ""
        if valore is None or str(valore) == "NaT":
            return ""
    if isinstance(valore, datetime):
        if valore.tzinfo is not None:
            valore = valore.astimezone(UTC)
        return valore.strftime("%Y-%m-%d")
    if isinstance(valore, date):
        return valore.strftime("%Y-%m-%d")
    if isinstance(valore, bool):
        return ""
    if isinstance(valore, (int, float)):  # noqa: UP038
        return _da_epoca(float(valore))
    testo = str(valore).strip()
    if not testo or testo in ("NaT", "nan", "None"):
        return ""
    m = _ISO.match(testo)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime("%Y-%m-%d")
        except ValueError:
            return ""
    try:
        return _da_epoca(float(testo))
    except ValueError:
        return ""


def _da_epoca(x: float) -> str:
    if not math.isfinite(x) or x <= 0:
        return ""
    if x > 1e11:
        x /= 1000.0
    try:
        return datetime.fromtimestamp(x, tz=UTC).strftime("%Y-%m-%d")
    except (OverflowError, OSError, ValueError):
        return ""


def data_del_documento(doc: dict) -> str:
    ""
    return data_iso(doc.get(CAMPO)) or data_iso(doc.get("date"))


def sotto_il_pavimento(doc: dict, pavimento: dict[str, str | None]) -> bool:
    ""
    soglia = pavimento.get(str(doc.get("source") or ""))
    if not soglia:
        return False
    d = data_del_documento(doc)
    return bool(d) and d < soglia


def dividi(docs: list[dict], pavimento: dict[str, str | None]) -> tuple[list[dict], list[dict]]:
    ""
    dentro: list[dict] = []
    fuori: list[dict] = []
    for d in docs:
        (fuori if sotto_il_pavimento(d, pavimento) else dentro).append(d)
    return dentro, fuori


def con_pavimento(pavimento: dict[str, str | None]) -> bool:
    return any(pavimento.values())


def riga_di_log(pavimento: dict[str, str | None], fuori: int) -> str:
    ""
    date_ = sorted({v for v in pavimento.values() if v})
    return f"Floor {', '.join(date_) or 'nessuno'}: {fuori} documents below, without requests"





def file_pavimento(nome: str) -> Path:
    ""
    return radice() / "l1-checkpoints" / f"{nome}-pavimento.json"


def pavimento_salvato(nome: str) -> dict[str, str | None] | None:
    ""
    try:
        dati = json.loads(file_pavimento(nome).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pav = dati.get("pavimento") if isinstance(dati, dict) else None
    if not isinstance(pav, dict):
        return None
    return {str(k): (data_iso(v) or None) for k, v in pav.items()}


def salva_pavimento(nome: str, pavimento: dict[str, str | None]) -> Path:
    ""
    p = file_pavimento(nome)
    p.parent.mkdir(parents=True, exist_ok=True)
    nuovo = p.with_name(p.name + ".nuovo")
    nuovo.write_text(
        json.dumps({"schema": SCHEMA_PAVIMENTO, "pavimento": dict(pavimento)}, indent=1),
        encoding="utf-8",
    )
    os.replace(nuovo, p)
    return p


def checkpoint_vale(
    salvato: dict[str, str | None] | None, oggi: dict[str, str | None], fonti: Iterable[str]
) -> bool:
    ""


    if salvato is None:
        return True
    for f in fonti:
        s = salvato.get(f)
        if not s:
            continue
        o = oggi.get(f)
        if not o or o < s:
            return False
    return True





def caratteri_richiesta(richiesta) -> int:
    ""
    sistema = getattr(richiesta, "system", None)
    if sistema is None:
        sistema = getattr(richiesta, "system_prompt", "")
    utente = getattr(richiesta, "user", None)
    if utente is None:
        utente = getattr(richiesta, "user_content", "")
    return len(str(sistema or "")) + len(str(utente or ""))


def conta(
    fonti: Iterable[str],
    dentro: list[dict],
    fuori: list[dict],
    letto: Callable[[dict], bool],
    richieste: Iterable[tuple[object, dict]],
) -> list[dict]:
    ""






    per: dict[str, dict] = {f: dict.fromkeys(CAMPI_CONTO, 0) for f in fonti}

    def voce(doc: dict) -> dict:
        return per.setdefault(str(doc.get("source") or ""), dict.fromkeys(CAMPI_CONTO, 0))

    for d in fuori:
        v = voce(d)
        v["documenti"] += 1
        if letto(d):
            v["letti"] += 1
        else:
            v["fuori_pavimento"] += 1
            v["fuori_pavimento_da_leggere"] += 1
    for d in dentro:
        v = voce(d)
        v["documenti"] += 1
        v["letti" if letto(d) else "da_leggere"] += 1
        if not data_del_documento(d):
            v["senza_data"] += 1
    for richiesta, d in richieste:
        v = voce(d)
        v["richieste"] += 1
        v["caratteri_ingresso"] += caratteri_richiesta(richiesta)
    return [{"fonte": f, **v} for f, v in per.items()]


def conto_vuoto(fonti: Iterable[str]) -> list[dict]:
    return [{"fonte": f, **dict.fromkeys(CAMPI_CONTO, 0)} for f in fonti]


def scrivi_conto(
    percorso: str | Path,
    *,
    stadio: str,
    pavimento: dict[str, str | None],
    fonti: list[dict],
    incrementale_invariato: bool = False,
    quando: datetime | None = None,
) -> dict:
    ""
    totale = dict.fromkeys(CAMPI_CONTO, 0)
    for v in fonti:
        for k in CAMPI_CONTO:
            totale[k] += int(v.get(k) or 0)
    conto = {
        "schema": SCHEMA_CONTO,
        "stadio": stadio,
        "quando": (quando or datetime.now().astimezone()).isoformat(timespec="seconds"),
        "pavimento": dict(pavimento),
        "incrementale_invariato": bool(incrementale_invariato),
        "fonti": [
            {"fonte": v["fonte"], **{k: int(v.get(k) or 0) for k in CAMPI_CONTO}} for v in fonti
        ],
        "totale": totale,
    }
    p = Path(percorso)
    p.parent.mkdir(parents=True, exist_ok=True)
    nuovo = p.with_name(p.name + ".nuovo")
    nuovo.write_text(json.dumps(conto, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(nuovo, p)
    return conto





def lanciato_dalla_catena(env: dict | None = None) -> bool:
    env = os.environ if env is None else env
    return any(env.get(v) for v in VARIABILI_DELLA_CATENA)


def file_cancello() -> Path:
    ""
    return radice() / "system" / "cancello-spesa.json"


def escluse_dal_cancello(percorso: Path | None = None, env: dict | None = None) -> dict[str, str]:
    ""


    if lanciato_dalla_catena(env):
        return {}
    try:
        dati = json.loads((percorso or file_cancello()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(dati, dict) or dati.get("schema") != SCHEMA_CANCELLO_CON_ESCLUSE:
        return {}
    escluse = dati.get("escluse")
    if isinstance(escluse, dict):
        return {str(k): str(v or "") for k, v in escluse.items()}
    if isinstance(escluse, list):
        return {str(k): "" for k in escluse}
    return {}

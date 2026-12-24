#!/usr/bin/env python3
""































from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
_CROSS_SOURCE_DIR = _TOOLS_DIR / "cross-source"
for _p in (_TOOLS_DIR, _CROSS_SOURCE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scadenza import normalize_deadline

from sbk_config import COMMITMENTS_STATE_FILE, DEEP_FACTS_FILE, safe_write_json

log = logging.getLogger("commitment-tracker")



CATEGORIA = "commitment"

APERTO = "aperto"
STATI = (APERTO, "mantenuto", "mancato", "lasciato")

COLONNE = (
    "fact_id",
    "category",
    "subcategory",
    "subject",
    "counterparty",
    "object",
    "timeline",
    "source_type",
    "source_date",
)
COLONNE_VERIFICA = ("subject_person_id", "context")

COLONNE_SUCCESSIVI = (
    "fact_id",
    "category",
    "subject",
    "subject_person_id",
    "predicate",
    "object",
    "context",
    "source_date",
)

CHIAVI_SCADENZA = (
    "fact_id",
    "chi",
    "a_chi",
    "cosa",
    "scadenza",
    "tipo",
    "fonte",
    "data_fonte",
    "stato",
)

STADIO_VERIFICA = "impegni-verifica"

FATTI_SUCCESSIVI_MAX = 10

FIDUCIA_MINIMA = 0.6

BYTE_PER_RIGA = 1024


TETTO_RIGHE_PER_PEZZO = 50_000

PORTATE = {"righe": 0}

_DATA_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")





def _righe_per_lotto() -> int:
    ""

    try:
        import sbk_resources as R
    except ImportError:
        return TETTO_RIGHE_PER_PEZZO
    prima = R.SOLA_LETTURA
    R.SOLA_LETTURA = True
    try:
        n = int(R.budget().batch_rows(bytes_per_row=BYTE_PER_RIGA))
    except Exception as e:  # noqa: BLE001 — a budget that cannot be read does not stop the reading
        log.debug("budget not read (%s)", type(e).__name__)
        return TETTO_RIGHE_PER_PEZZO
    finally:
        R.SOLA_LETTURA = prima
    return max(1, min(n, TETTO_RIGHE_PER_PEZZO))


def _colonna_testo(lotto, nome: str, *, minuscola: bool = False):
    ""

    import pyarrow as pa
    import pyarrow.compute as pc

    i = lotto.schema.get_field_index(nome)
    if i < 0:
        return None
    col = lotto.column(i)
    if pa.types.is_dictionary(col.type):
        col = col.dictionary_decode()
    if not (pa.types.is_string(col.type) or pa.types.is_large_string(col.type)):
        col = col.cast(pa.string())
    col = pc.utf8_trim_whitespace(col)
    return pc.utf8_lower(col) if minuscola else col


def _solo_impegni(lotto):
    ""
    import pyarrow as pa
    import pyarrow.compute as pc

    col = _colonna_testo(lotto, "category", minuscola=True)
    if col is None:
        return pa.array([False] * lotto.num_rows, type=pa.bool_())
    return pc.equal(col, CATEGORIA)


def _pezzi(colonne, *, file: Path | None = None, filtro=None):
    ""

    import pyarrow.parquet as pq

    f = file or DEEP_FACTS_FILE
    if not f.exists():
        log.warning("deep-facts is missing (%s)", f)
        return
    pf = pq.ParquetFile(f)
    presenti = set(pf.schema_arrow.names)
    da_leggere = [c for c in colonne if c in presenti]
    mancanti = [c for c in colonne if c not in presenti]
    for lotto in pf.iter_batches(columns=da_leggere, batch_size=_righe_per_lotto()):
        if filtro is not None:
            lotto = lotto.filter(filtro(lotto))
            if not lotto.num_rows:
                continue
        righe = lotto.to_pylist()
        PORTATE["righe"] += len(righe)
        for r in righe:
            for c in mancanti:
                r[c] = ""
        yield righe


def _testo(v) -> str:
    return "" if v is None else str(v).strip()


def _scadenza_della_riga(r: dict) -> str | None:
    ""





    data_fonte = _testo(r.get("source_date"))
    s = normalize_deadline(_testo(r.get("timeline")), data_fonte)
    if s and _DATA_ISO.fullmatch(data_fonte[:10]) and s < data_fonte[:10]:
        return None
    return s


def leggi_impegni(*, colonne_in_piu: tuple = ()) -> dict[str, dict]:
    ""

    impegni: dict[str, dict] = {}
    for righe in _pezzi(COLONNE + tuple(colonne_in_piu), filtro=_solo_impegni):
        for r in righe:
            if _testo(r.get("category")).lower() != CATEGORIA:
                continue
            fid = _testo(r.get("fact_id"))
            if not fid:
                continue
            r["_scadenza"] = _scadenza_della_riga(r)
            prima = impegni.get(fid)
            if prima is None or (not prima["_scadenza"] and r["_scadenza"]):
                impegni[fid] = r
    return impegni





def leggi_stato() -> dict[str, dict]:
    ""
    if not COMMITMENTS_STATE_FILE.exists():
        return {}
    dati = json.loads(COMMITMENTS_STATE_FILE.read_text(encoding="utf-8"))
    if not isinstance(dati, dict):
        raise ValueError(f"{COMMITMENTS_STATE_FILE} is not an object by fact_id")
    return dati


def _ora() -> str:
    return datetime.now(UTC).isoformat()


def _voce(stato: dict, fid: str) -> dict:
    ""
    v = stato.get(fid)
    if v is None:
        v = {
            "stato": APERTO,
            "aggiornato": _ora(),
            "notificato_prima": False,
            "notificato_scadenza": False,
            "verificato": None,
            "prova": None,
        }
        stato[fid] = v
    return v


def scrivi_stato(stato: dict[str, dict]) -> None:
    safe_write_json(COMMITMENTS_STATE_FILE, stato, backup=True)


@contextmanager
def _lucchetto():
    ""

    import fcntl

    COMMITMENTS_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    dove = COMMITMENTS_STATE_FILE.with_name(COMMITMENTS_STATE_FILE.name + ".lucchetto")
    with open(dove, "a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)




CAMPI_DELLA_SCELTA = ("stato", "aggiornato", "prova", "verificato")


def _impronta(voce: dict | None) -> tuple | None:
    ""
    if voce is None:
        return None
    return tuple(voce.get(c) for c in CAMPI_DELLA_SCELTA)


def applica(
    modifiche: dict[str, dict],
    *,
    solo_se: dict[str, tuple | None] | None = None,
    saltati: list[str] | None = None,
) -> dict[str, dict]:
    ""






    with _lucchetto():
        stato = leggi_stato()
        if not modifiche:
            return stato
        scritti = 0
        for fid, campi in modifiche.items():
            if solo_se is not None and _impronta(stato.get(fid)) != solo_se.get(fid):
                if saltati is not None:
                    saltati.append(fid)
                continue
            _voce(stato, fid).update(campi)
            scritti += 1
        if scritti:
            scrivi_stato(stato)
        return stato


def _stato_di(stato: dict, fid: str) -> str:
    return (stato.get(fid) or {}).get("stato") or APERTO





def _voce_di_scadenza(fid: str, r: dict, stato_impegno: str) -> dict:
    return {
        "fact_id": fid,
        "chi": _testo(r.get("subject")),
        "a_chi": _testo(r.get("counterparty")),
        "cosa": _testo(r.get("object")),
        "scadenza": r["_scadenza"],
        "tipo": _testo(r.get("subcategory")),
        "fonte": _testo(r.get("source_type")),
        "data_fonte": _testo(r.get("source_date"))[:10],
        "stato": stato_impegno,
    }


def scadenze(giorni: int, *, oggi: date | None = None) -> list[dict]:
    ""

    return _scadenze_fra(leggi_impegni(), leggi_stato(), giorni, oggi)


def _scadenze_fra(impegni: dict, stato: dict, giorni: int, oggi: date | None) -> list[dict]:
    giorni = max(0, int(giorni))
    oggi = oggi or date.today()
    da = (oggi - timedelta(days=giorni)).isoformat()
    a = (oggi + timedelta(days=giorni)).isoformat()
    fuori = []
    for fid, r in impegni.items():
        s = r["_scadenza"]
        if not s or not (da <= s <= a):
            continue
        st = _stato_di(stato, fid)
        if st != APERTO:
            continue
        fuori.append(_voce_di_scadenza(fid, r, st))
    fuori.sort(key=lambda v: (v["scadenza"], v["fact_id"]))
    return fuori





def _riga_impegno(v: dict) -> str:
    a_chi = f" → {v['a_chi']}" if v["a_chi"] else ""
    return f"  {v['scadenza']}  {v['chi']}{a_chi}, {v['cosa'][:100]}"


def rapporto(giorni: int, *, oggi: date | None = None) -> str:
    ""
    impegni = leggi_impegni()
    stato = leggi_stato()
    per_stato = Counter(_stato_di(stato, fid) for fid in impegni)
    per_tipo = Counter(_testo(r.get("subcategory")) or "no type" for r in impegni.values())
    per_fonte = Counter(_testo(r.get("source_type")) or "no source" for r in impegni.values())
    con_scadenza = sum(1 for r in impegni.values() if r["_scadenza"])
    con_a_chi = sum(1 for r in impegni.values() if _testo(r.get("counterparty")))
    righe = [
        f"Commitments made in conversations {len(impegni)}, with a deadline {con_scadenza}, "
        f"with “to whom” {con_a_chi}",
        "By status",
    ]
    righe += [f"  {s} {n}" for s, n in per_stato.most_common()]
    righe.append("By type")
    righe += [f"  {t} {n}" for t, n in per_tipo.most_common()]
    righe.append("By source")
    righe += [f"  {f} {n}" for f, n in per_fonte.most_common()]
    vicine = _scadenze_fra(impegni, stato, giorni, oggi)
    righe.append(f"Open deadlines between {giorni} days ago and {giorni} days from now, {len(vicine)}")
    righe += [_riga_impegno(v) for v in vicine]
    return "\n".join(righe)





def segna(fact_id: str, nuovo: str, prova: str | None = None) -> dict:
    ""
    if nuovo not in STATI:
        raise ValueError(f"unknown status “{nuovo}”, use one of {', '.join(STATI)}")
    if fact_id not in leggi_impegni():
        raise ValueError(f"no commitment with fact_id {fact_id} in deep-facts")
    campi = {"stato": nuovo, "aggiornato": _ora()}
    if prova:
        campi["prova"] = prova
    return applica({fact_id: campi})[fact_id]




SISTEMA_VERIFICA = """Given a promise and the later facts about the same person, determine whether the promise was
kept.

Answer ONLY with JSON:
{"verdict": "KEPT" | "LIKELY_KEPT" | "NO_EVIDENCE" | "BROKEN", "confidence": 0.0-1.0, "evidence": "breve descrizione"}

Rules:
- KEPT: clear evidence that the action was completed
- LIKELY_KEPT: strong hints but no explicit confirmation
- NO_EVIDENCE: no relevant fact found
- BROKEN: explicit evidence that the promise was not kept"""


def _testo_utente(r: dict, successivi: list[str]) -> str:
    return (
        "Promise\n"
        f"- Who: {_testo(r.get('subject')) or '?'}\n"
        f"- To whom: {_testo(r.get('counterparty')) or '?'}\n"
        f"- What: {_testo(r.get('object'))}\n"
        f"- Deadline: {r.get('_scadenza') or 'N/A'}\n"
        f"- Original context: {_testo(r.get('context'))[:300]}\n\n"
        "Later facts\n" + "\n".join(f"- {f}" for f in successivi)
    )


def fatti_successivi(candidati: dict[str, dict]) -> dict[str, list[str]]:
    ""

    per_id: dict[str, list[str]] = {}
    per_nome: dict[str, list[str]] = {}
    for fid, r in candidati.items():
        pid = _testo(r.get("subject_person_id"))
        if pid:
            per_id.setdefault(pid, []).append(fid)
        else:
            per_nome.setdefault(_testo(r.get("subject")).lower(), []).append(fid)
    fuori: dict[str, list[str]] = {fid: [] for fid in candidati}
    if not candidati:
        return fuori

    def della_stessa_persona(lotto):
        ""
        import pyarrow as pa
        import pyarrow.compute as pc

        maschera = pa.array([False] * lotto.num_rows, type=pa.bool_())
        for nome, chiavi, minuscola in (
            ("subject_person_id", per_id, False),
            ("subject", per_nome, True),
        ):
            col = _colonna_testo(lotto, nome, minuscola=minuscola)
            if col is None or not chiavi:
                continue
            dentro = pc.is_in(col, value_set=pa.array(sorted(chiavi), type=pa.string()))
            maschera = pc.or_kleene(maschera, pc.fill_null(dentro, False))
        return maschera

    for righe in _pezzi(COLONNE_SUCCESSIVI, filtro=della_stessa_persona):
        for r in righe:
            pid = _testo(r.get("subject_person_id"))
            chi = per_id.get(pid, []) if pid else []
            chi = chi + per_nome.get(_testo(r.get("subject")).lower(), [])
            if not chi:
                continue
            data = _testo(r.get("source_date"))[:10]
            testo = _testo(r.get("context")) or (
                f"{_testo(r.get('predicate'))} {_testo(r.get('object'))}".strip()
            )
            if not testo:
                continue
            for fid in chi:
                c = candidati[fid]
                if _testo(r.get("fact_id")) == fid or len(fuori[fid]) >= FATTI_SUCCESSIVI_MAX:
                    continue
                if data and data > _testo(c.get("source_date"))[:10]:
                    fuori[fid].append(f"[{_testo(r.get('category'))}] {testo[:300]}")
    return fuori


def _leggi_verdetto(testo: str) -> dict:
    t = testo.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    inizio, fine = t.find("{"), t.rfind("}")
    if inizio < 0 or fine < inizio:
        raise ValueError("no JSON object in the answer")
    d = json.loads(t[inizio : fine + 1])
    if not isinstance(d, dict):
        raise ValueError("the answer is not an object")
    return d


def verifica(
    *,
    quanti: int = 20,
    fact_ids: list[str] | None = None,
    a_secco: bool = False,
    oggi: date | None = None,
) -> dict:
    ""



    oggi_iso = (oggi or date.today()).isoformat()
    esito = {
        "candidati": 0,
        "mantenuti": 0,
        "mancati": 0,
        "senza_prova": 0,
        "errori": 0,
        "scelti_a_mano": 0,
    }
    impegni = leggi_impegni(colonne_in_piu=COLONNE_VERIFICA)

    def scegli(stato: dict) -> list[str]:
        if fact_ids:
            return [fid for fid in fact_ids if fid in impegni]
        fuori = [
            fid
            for fid, r in impegni.items()
            if r["_scadenza"]
            and r["_scadenza"] < oggi_iso
            and _stato_di(stato, fid) == APERTO
            and not (stato.get(fid) or {}).get("verificato")
        ]
        fuori.sort(key=lambda fid: impegni[fid]["_scadenza"], reverse=True)
        return fuori[: max(0, quanti)]

    if a_secco:
        scelti = scegli(leggi_stato())
        esito["candidati"] = len(scelti)
        esito["a_secco"] = scelti
        return esito






    with _lucchetto():
        stato = leggi_stato()
        scelti = scegli(stato)
        nuove = [fid for fid in scelti if fid not in stato]
        for fid in nuove:
            _voce(stato, fid)
        if nuove:
            scrivi_stato(stato)
        letti = {fid: _impronta(stato[fid]) for fid in scelti}
    esito["candidati"] = len(scelti)
    esito["a_secco"] = []
    if not scelti:
        return esito

    from xs_anthropic_client import get_client

    client = get_client()
    candidati = {fid: impegni[fid] for fid in scelti}
    successivi = fatti_successivi(candidati)


    modifiche: dict[str, dict] = {}

    conto_di: dict[str, str] = {}

    def decidi(fid: str, d: dict) -> None:
        verdetto = str(d.get("verdict", "NO_EVIDENCE"))
        try:
            fiducia = float(d.get("confidence", 0) or 0)
        except (TypeError, ValueError):
            fiducia = 0.0
        prova = str(d.get("evidence", "") or "")
        quando = _ora()
        campi = {"verificato": quando, "prova": f"modello {verdetto} {fiducia:.2f}, {prova}"}
        if verdetto in ("KEPT", "LIKELY_KEPT") and fiducia >= FIDUCIA_MINIMA:
            campi.update(stato="mantenuto", aggiornato=quando)
            conto_di[fid] = "mantenuti"
        elif verdetto == "BROKEN" and fiducia >= FIDUCIA_MINIMA:
            campi.update(stato="mancato", aggiornato=quando)
            conto_di[fid] = "mancati"
        else:
            conto_di[fid] = "senza_prova"
        esito[conto_di[fid]] += 1
        modifiche[fid] = campi

    try:
        for fid in scelti:
            r = candidati[fid]
            if not successivi[fid]:
                modifiche[fid] = {
                    "verificato": _ora(),
                    "prova": "no later fact about the same person",
                }
                conto_di[fid] = "senza_prova"
                esito["senza_prova"] += 1
                continue
            testo_utente = _testo_utente(r, successivi[fid])
            log.info(
                "Sending commitment %s (%d characters: who, to whom, what, deadline, up to 300 characters of "
                "the original context, up to 10 later facts) to Claude through the Anthropic API with your "
                "ANTHROPIC_API_KEY to check it",
                fid,
                len(SISTEMA_VERIFICA) + len(testo_utente),
            )
            try:
                response = client.messages.create(
                    model="claude-haiku-4-5-20251001",
                    max_tokens=200,
                    temperature=0.0,
                    system=SISTEMA_VERIFICA,
                    messages=[{"role": "user", "content": testo_utente}],
                )
                d = _leggi_verdetto(response.content[0].text)
            except Exception as e:  # noqa: BLE001 -- one failed call does not stop the others
                esito["errori"] += 1
                log.error("check of %s failed (%s)", fid, type(e).__name__)
                continue
            decidi(fid, d)
    finally:
        saltati: list[str] = []
        applica(modifiche, solo_se=letti, saltati=saltati)
        esito["scelti_a_mano"] = len(saltati)
        for fid in saltati:
            esito[conto_di[fid]] -= 1
            log.info("%s chosen by hand during the check, the choice stays", fid)
    return esito





def _testo_digest(scadute: list[dict], in_arrivo: list[dict]) -> str:
    righe = []
    for titolo, gruppo, parola in (
        (":red_circle: *{n} commitments overdue*", scadute, "overdue since"),
        (":warning: *{n} commitments due soon*", in_arrivo, "due on"),
    ):
        if not gruppo:
            continue
        righe.append(titolo.format(n=len(gruppo)))
        for v in gruppo[:5]:
            a_chi = f" → {v['a_chi']}" if v["a_chi"] else ""
            righe.append(f"  • {v['chi']}{a_chi}, {v['cosa'][:120]} ({parola} {v['scadenza']})")
        if len(gruppo) > 5:
            righe.append(f"  _and {len(gruppo) - 5} more_")
    return "\n".join(righe)


def digest_slack(giorni: int = 1, *, a_secco: bool = False, oggi: date | None = None) -> dict:
    ""




    oggi = oggi or date.today()
    oggi_iso = oggi.isoformat()
    stato = leggi_stato()
    voci = scadenze(giorni, oggi=oggi)
    scadute = [
        v
        for v in voci
        if v["scadenza"] < oggi_iso
        and not (stato.get(v["fact_id"]) or {}).get("notificato_scadenza")
    ]
    in_arrivo = [
        v
        for v in voci
        if v["scadenza"] >= oggi_iso and not (stato.get(v["fact_id"]) or {}).get("notificato_prima")
    ]
    testo = _testo_digest(scadute, in_arrivo)
    esito = {"scadute": len(scadute), "in_arrivo": len(in_arrivo), "mandato": False, "testo": testo}
    if not testo or a_secco:
        return esito
    from monitoring.slack_alerter import alert_custom

    if not alert_custom(title="Impegni in scadenza", body=testo, alert_key=f"impegni:{oggi_iso}"):
        return esito

    modifiche: dict[str, dict] = {}
    for v in scadute:
        modifiche.setdefault(v["fact_id"], {})["notificato_scadenza"] = True
    for v in in_arrivo:
        modifiche.setdefault(v["fact_id"], {})["notificato_prima"] = True
    applica(modifiche)
    esito["mandato"] = True
    return esito





def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="The commitments tool, all on request")
    azione = p.add_mutually_exclusive_group(required=True)
    azione.add_argument("--stats", action="store_true", help="the report, with the upcoming deadlines")
    azione.add_argument("--deadlines", "--scadenze", dest="scadenze", type=int, metavar="DAYS", help="only the upcoming deadlines")
    azione.add_argument(
        "--mark", "--segna", dest="segna", nargs=2, metavar=("FACT_ID", "STATUS"), help="change the status"
    )
    azione.add_argument(
        "--verify",
        "--verifica",
        dest="verifica",
        action="store_true",
        help="Check overdue commitments with Claude: sends each one (who, to whom, what, deadline, its "
        "context) with up to 10 later facts through the Anthropic API with your ANTHROPIC_API_KEY. "
        "Only with this flag; --dry-run sends nothing",
    )
    azione.add_argument("--digest-slack", action="store_true", help="sends the digest to Slack")
    p.add_argument("--days", "--giorni", dest="giorni", type=int, default=None, help="the window of the deadlines")
    p.add_argument("--proof", "--prova", dest="prova", default=None, help="with --mark, why the status changes")
    p.add_argument(
        "--how-many", "--quanti", dest="quanti", type=int, default=20, help="with --verify, how many commitments at most"
    )
    p.add_argument(
        "--fact-id", action="append", default=None, help="with --verify, one chosen commitment"
    )
    p.add_argument(
        "--dry-run", "--a-secco", dest="a_secco", action="store_true", help="with --verify and --digest-slack, it does not write"
    )
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
    )

    if args.stats:
        print(rapporto(7 if args.giorni is None else args.giorni))
        return 0
    if args.scadenze is not None:
        voci = scadenze(args.scadenze)
        print(
            f"Open deadlines between {args.scadenze} days ago and {args.scadenze} days from now, {len(voci)}"
        )
        for v in voci:
            print(_riga_impegno(v))
        return 0
    if args.segna:
        fid, nuovo = args.segna
        try:
            segna(fid, nuovo, args.prova)
        except ValueError as e:
            print(e)
            return 2
        print(f"{fid} is now {nuovo}")
        return 0
    if args.verifica:
        esito = verifica(quanti=args.quanti, fact_ids=args.fact_id, a_secco=args.a_secco)
        if args.a_secco:
            print("[DRY RUN] Nothing was sent to a model")
        print(
            f"Check, candidates {esito['candidati']}, kept {esito['mantenuti']}, missed {esito['mancati']}, "
            f"no evidence {esito['senza_prova']}, errors {esito['errori']}, "
            f"left as chosen by hand {esito['scelti_a_mano']}"
        )
        for fid in esito.get("a_secco") or ():
            print(f"  {fid}")
        return 0
    if args.digest_slack:
        esito = digest_slack(1 if args.giorni is None else args.giorni, a_secco=args.a_secco)
        if not esito["testo"]:
            print("Nothing to send")
        elif args.a_secco:
            print(esito["testo"])
        else:
            print("Digest sent" if esito["mandato"] else "Digest not sent")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())

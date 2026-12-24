""




















































from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import fields
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

from audio import au_scheda as S
from audio import au_servizi as SV

FONTE = "email"

VERSIONE = 1

DICHIARA: dict[str, Any] = {
    "fonte": FONTE,
    "canali": list(SV.chiavi()),
    "sa_dare": {
        "inizio": True,
        "durata": False,
        "audio": "mai",
        "testo": True,
        "tempi": "nessuno",
        "voci_separate": False,
        "nomi": "nessuno",
        "presenti": False,
        "riassunto": True,
        "link_fuori": True,
        "lingua": False,
    },
    "legge": [
        S.RELATIVI["emails"] + "/*/messages.parquet",
        S.RELATIVI["caselle_proprietario"],
    ],
    "pesante": True,
}




RIGHE_PARLATO_MIN = 15

PAROLE_PARLATO_MIN = 500

PAROLE_RIASSUNTO_MIN = 80

TITOLETTI_RIASSUNTO_MIN = 2

DISTANZA_ARRIVI_S = 3 * 3600


CLASSI = ("parlato", "riassunto", "avviso", "altro")

_TITOLETTI = re.compile(
    r"(?im)^\W{0,4}(summary|riepilogo|riassunto|overview|panoramica|action items|azioni|next steps|"
    r"passaggi successivi|prossimi passi|key points|punti chiave|outline|decisions|decisioni|details|"
    r"dettagli|takeaways|topics|argomenti|chapters|capitoli|key takeaways|keywords|parole chiave|"
    r"meeting notes|note della riunione|suggested next steps|passaggi successivi suggeriti|"
    r"questions|domande|highlights|attendees|partecipanti)\b"
)
_CHI_PARLA = re.compile(
    r"(?m)^\s*(?:\[?\(?\d{1,2}:\d{2}(?::\d{2})?\)?\]?\s*[-–]?\s*)?[A-ZÀ-Ý][\w'’.\-]+"
    r"(?: [A-ZÀ-Ý][\w'’.\-]+){0,3}\s*:\s+\S"
)
_SONDE = {
    k: re.compile(v, re.I)
    for k, v in {
        "summary": r"summary|riepilogo|riassunto|recap|overview|panoramica",
        "action_items": r"action items|next steps|passaggi successivi|prossimi passi|azioni",
        "outline": r"outline|chapters|capitoli",
        "transcript": r"transcri|trascri",
        "recording": r"recording|registrazione",
        "ready": r"\bready\b|è pront|e' pront",
        "joined": r"is taking notes|sta prendendo appunti|notetaker|joined your",
        "marketing": r"upgrade|trial|pricing|webinar|discount|offerta|% off|new feature|introducing|announc|newsletter",
    }.items()
}


def classe(corpo: str, s: SV.Servizio | None = None, links: list[str] | None = None) -> str:
    ""

    b = corpo or ""
    parole = len(b.split())
    k = {n: bool(r.search(b)) for n, r in _SONDE.items()}
    titoletti = {m.lower() for m in _TITOLETTI.findall(b)}
    ha_link = bool(s and SV.link_del_servizio(s, [*(links or []), *_url(b)])[0])


    if len(_CHI_PARLA.findall(b)) >= RIGHE_PARLATO_MIN and parole >= PAROLE_PARLATO_MIN:
        return "parlato"
    if (
        (k["summary"] or k["outline"] or len(titoletti) >= TITOLETTI_RIASSUNTO_MIN)
        and k["action_items"]
        and parole >= PAROLE_RIASSUNTO_MIN
    ):
        return "riassunto"
    if k["recording"] or k["transcript"] or k["ready"] or k["joined"] or ha_link:
        if k["marketing"] and not (k["recording"] or k["transcript"]):
            return "altro"
        return "avviso"
    return "altro"


_RX_URL = re.compile(r"https?://[^\s)\]>\"'<]+")


def _url(testo: str) -> list[str]:
    return _RX_URL.findall(testo or "")





def caselle_di_owner(radice: Path) -> dict[str, str]:
    ""
    try:
        d = json.loads(S.percorso("caselle_proprietario", radice).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    return {
        str(k): str(v.get("email") or "").strip().lower()
        for k, v in d.items()
        if isinstance(v, dict) and v.get("email")
    }


def file_della_posta(radice: Path) -> list[tuple[Path, str]]:
    ""

    out: list[tuple[Path, str]] = []
    owner = caselle_di_owner(radice)
    base = S.percorso("emails", radice)
    if base.is_dir():
        for f in sorted(base.glob("*/messages.parquet")):
            out.append((f, owner.get(f.parent.name) or f.parent.name.lower()))
    return out


def _rx_mittenti() -> str:
    ""

    pezzi = []
    for s in SV.servizi(riunioni=True):
        for m in s.mittenti:
            pezzi.append(re.escape(m) if "@" in m else r"[@.]" + re.escape(m))
    return r"(" + "|".join(pezzi) + r")\s*>?\s*$"





def _arrivo(v: Any) -> dt.datetime | None:
    if v is None:
        return None


    if hasattr(v, "to_pydatetime"):
        if v != v:
            return None
        return _arrivo(v.to_pydatetime())
    if isinstance(v, dt.datetime):
        return v if v.tzinfo else v.replace(tzinfo=dt.UTC)
    s = str(v).strip()
    if not s:
        return None
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        try:
            d = parsedate_to_datetime(s)
        except (TypeError, ValueError, IndexError, OverflowError):
            return None
    return d if d.tzinfo else d.replace(tzinfo=dt.UTC)


def _links(v: Any) -> list[str]:
    if not v:
        return []
    try:
        x = json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return []
    return [str(u) for u in x if isinstance(u, str)] if isinstance(x, list) else []


def messaggi(radice: Path, conti: dict[str, int] | None = None) -> Iterator[dict]:
    ""

    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    c = conti if conti is not None else {}
    rx = _rx_mittenti()
    visti: set[tuple[str, str]] = set()
    for f, casella in file_della_posta(radice):
        c["file"] = c.get("file", 0) + 1
        try:
            nomi = pq.read_schema(f).names
            if not {"id", "from_addr"} <= set(nomi):
                continue
            pf = pq.ParquetFile(f)
            scelti: set[str] = set()
            for lotto in pf.iter_batches(columns=["id", "from_addr"], batch_size=50_000):
                da = pc.utf8_lower(pc.cast(lotto.column("from_addr"), pa.string()))
                m = pc.fill_null(pc.match_substring_regex(da, rx), False)
                if pc.sum(m).as_py():
                    scelti.update(str(x) for x in pc.filter(lotto.column("id"), m).to_pylist())
            scelti = {i for i in scelti if (casella, i) not in visti}
            if not scelti:
                continue
            col = [
                x
                for x in ("id", "from_addr", "subject", "date", "body_text", "link_json")
                if x in nomi
            ]
            insieme = pa.array(sorted(scelti), pa.string())


            inizio = 0
            for lotto in pf.iter_batches(columns=col, batch_size=5_000):
                m = pc.is_in(pc.cast(lotto.column("id"), pa.string()), value_set=insieme)
                quante = lotto.num_rows
                if not pc.sum(m).as_py():
                    inizio += quante
                    continue
                pos = pc.indices_nonzero(pc.fill_null(m, False)).to_pylist()
                trovate = pa.Table.from_batches([lotto]).filter(m).to_pylist()
                for riga_nel_lotto, r in zip(pos, trovate, strict=True):
                    chiave = (casella, str(r.get("id")))
                    if chiave in visti:
                        c["doppi"] = c.get("doppi", 0) + 1
                        continue
                    oggetto = str(r.get("subject") or "")
                    sv = SV.servizio_di(str(r.get("from_addr") or ""), oggetto)
                    s = SV.PER_CHIAVE.get(sv)
                    if s is None or not s.riunioni:
                        continue
                    visti.add(chiave)
                    c["righe_servizi"] = c.get("righe_servizi", 0) + 1
                    corpo = str(r.get("body_text") or "")


                    links = list(dict.fromkeys([*_links(r.get("link_json")), *_url(corpo)]))
                    yield {
                        "casella": casella,
                        "id": str(r.get("id")),
                        "file": f,
                        "servizio": sv,
                        "classe": classe(corpo, s, links),
                        "arrivo": _arrivo(r.get("date")),
                        "oggetto": oggetto,
                        "parole": len(corpo.split()),
                        "links": links,
                        "riga": inizio + riga_nel_lotto,
                    }
                inizio += quante
                del lotto
        except (OSError, ValueError, pa.ArrowException) as e:
            c["non_letti"] = c.get("non_letti", 0) + 1
            c.setdefault("_errori", []).append(f"{f.parent.name}: {type(e).__name__}")  # type: ignore[union-attr]
            continue






_MAI = dt.datetime.min.replace(tzinfo=dt.UTC)


def _gruppi_d_arrivo(righe: list[dict]) -> list[list[dict]]:
    ""

    ordinate = sorted(righe, key=lambda r: (r["arrivo"] or _MAI, r["casella"], r["id"]))
    gruppi: list[list[dict]] = []
    prima: dt.datetime | None = None
    for r in ordinate:
        a = r["arrivo"]
        if gruppi and (
            a is None or prima is None or (a - prima).total_seconds() <= DISTANZA_ARRIVI_S
        ):
            gruppi[-1].append(r)
        else:
            gruppi.append([r])
        if a is not None:
            prima = a
    return gruppi


_CAMPI = {f.name for f in fields(S.Cattura)}


def _peso(f: Path) -> int:
    ""
    try:
        return f.stat().st_size
    except OSError:
        return 0


def _rel(f: Path, radice: Path) -> str:
    try:
        return str(f.relative_to(radice))
    except ValueError:
        return str(f)


def cattura_di(
    servizio: str,
    titolo_chiave: str,
    giorno: str,
    gruppo: int,
    righe: list[dict],
    radice: Path,
    di_owner: set[str],
) -> S.Cattura | None:
    ""
    buone = [r for r in righe if r["classe"] in ("parlato", "riassunto", "avviso")]
    if not buone:
        return None
    s = SV.PER_CHIAVE[servizio]
    chiave = "|".join((servizio, titolo_chiave, giorno, str(gruppo)))
    cid = S.id_cattura(FONTE, f"{servizio}/{hashlib.sha1(chiave.encode()).hexdigest()[:16]}")
    classi = {r["classe"] for r in buone}
    con_testo = [r for r in buone if r["classe"] in ("parlato", "riassunto")]
    migliore = (

        max(con_testo, key=lambda r: (r["parole"], -_peso(r["file"]), r["casella"], r["id"]))
        if con_testo
        else None
    )
    stato = (
        "trascritta"
        if "parlato" in classi
        else ("solo_riassunto" if "riassunto" in classi else "solo_avviso")
    )
    arrivi = [r["arrivo"] for r in buone if r["arrivo"] is not None]
    primo = min(arrivi) if arrivi else None

    da_titolo = migliore or min(buone, key=lambda r: (r["arrivo"] or _MAI, r["casella"], r["id"]))
    titolo, _ = SV.titolo_e_giorno(s, da_titolo["oggetto"], da_titolo["arrivo"])
    link, id_doc = "", ""
    for r in sorted(buone, key=lambda r: (-r["parole"], r["casella"], r["id"])):
        link, id_doc = SV.link_del_servizio(s, r["links"])
        if link:
            break
    visto = sorted({r["casella"] for r in buone})
    con_te = "si" if any(v in di_owner for v in visto) else "no"
    dove = (
        f"{_rel(migliore['file'], radice)}#{migliore['id']}@{migliore['riga']}" if migliore else ""
    )
    campi: dict[str, Any] = {
        "id": cid,
        "fonte": FONTE,
        "canale": servizio,
        "tipo": "riunione_online",
        "tipo_grado": "letto_sicuro",
        "inizio": primo.astimezone().isoformat(timespec="seconds") if primo else "",
        "inizio_da": "mail" if primo else "",
        "durata_s": None,
        "titolo": titolo,
        "audio": "mai",
        "testo_in": dove,
        "riassunto_in": dove,
        "tempi": "nessuno",
        "voci_separate": False,
        "link_fuori": link,
        "stato_fonte": stato,

        "visto_da": visto,
        "con_te": con_te,
        "di_altri": con_te == "no",
        "id_documento": id_doc,
    }
    c = S.Cattura(**{k: v for k, v in campi.items() if k in _CAMPI})
    c.impronta = hashlib.sha256(
        json.dumps(
            [S.a_dict(c), VERSIONE, SV.VERSIONE, sorted((r["casella"], r["id"]) for r in buone)],
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        ).encode()
    ).hexdigest()[:20]
    return c


def catture(radice: Path, conti: dict[str, Any] | None = None) -> list[S.Cattura]:
    ""
    c = conti if conti is not None else {}
    per_chiave: dict[tuple[str, str, str], list[dict]] = {}
    per_classe: dict[str, int] = {}
    for r in messaggi(radice, c):
        per_classe[r["classe"]] = per_classe.get(r["classe"], 0) + 1
        s = SV.PER_CHIAVE[r["servizio"]]
        _, giorno = SV.titolo_e_giorno(s, r["oggetto"], r["arrivo"])
        tk = SV.titolo_chiave(s, r["oggetto"]) or f"messaggio {r['casella']} {r['id']}"
        per_chiave.setdefault((r["servizio"], tk, giorno), []).append(r)
    c["per_classe"] = per_classe
    di_owner = set(caselle_di_owner(radice).values())
    out: list[S.Cattura] = []
    for (sv, tk, giorno), righe in per_chiave.items():
        for g, gruppo in enumerate(_gruppi_d_arrivo(righe)):
            x = cattura_di(sv, tk, giorno, g, gruppo, radice, di_owner)
            if x is not None:
                out.append(x)
    out.sort(key=lambda x: x.id)
    return out


def elenca(
    impronte_prima: dict[str, str] | None = None, *, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""
    r = radice or S.radice_dato()
    prima = {k: v for k, v in (impronte_prima or {}).items() if S.fonte_di(k) == FONTE}
    esito = S.Esito(fonte=FONTE)
    conti: dict[str, Any] = {}
    try:
        tutte = catture(r, conti)
    except ImportError as e:
        esito.ok = False
        esito.errors.append(f"mail cannot be read: {e!r}"[:300])
        esito.sparite = len(prima)
        yield esito
        return
    for c in tutte:
        vecchia = prima.pop(c.id, None)
        if vecchia is None:
            esito.nuove += 1
        elif vecchia == c.impronta:
            esito.uguali += 1
        else:
            esito.cambiate += 1
        esito.records += 1
        yield c
    esito.sparite = len(prima)
    esito.doppioni = int(conti.get("righe_servizi", 0)) - esito.records
    for e in conti.get("_errori", []):
        esito.saltate.append(
            S.Saltata(chiave=e.split(":", 1)[0], perche=e.split(":", 1)[-1].strip())
        )
    if conti.get("non_letti"):
        esito.degraded = True
    pc = conti.get("per_classe") or {}
    esito.detail = (
        f"{esito.records} meetings from mail: {pc.get('riassunto', 0)} summaries, {pc.get('avviso', 0)} notices, "
        f"{pc.get('parlato', 0)} with speech, {pc.get('altro', 0)} non-verbal messages; "
        f"{conti.get('file', 0)} mailboxes read"
    )
    yield esito







QUOTA_RAM_DUCKDB = 0.01


MEMO_TESTI = 2048


LETTURE: dict[str, int] = {}

_CON: Any = None
_MEMO: dict[tuple[str, int, int, str], str] = {}


def _dove(testo_in: str, radice: Path) -> tuple[Path, str, int | None] | None:
    ""
    f, _, resto = (testo_in or "").rpartition("#")
    mid, chiocciola, riga = resto.rpartition("@")
    if not chiocciola or not riga.isdigit():
        mid, riga = resto, ""
    if not f or not mid:
        return None
    p = Path(f)
    return (p if p.is_absolute() else radice / p), mid, (int(riga) if riga else None)


def _conta(strada: str) -> None:
    LETTURE[strada] = LETTURE.get(strada, 0) + 1


def _connessione() -> Any:
    ""
    global _CON
    if _CON is None:
        import duckdb

        con = duckdb.connect()


        con.execute(f"SET memory_limit = '{QUOTA_RAM_DUCKDB * 100:g}%'")
        con.execute("SET threads = 1")
        _CON = con
    return _CON


def _sql_file(f: Path) -> str:
    return "'" + str(f).replace("'", "''") + "'"


def _corpo_da_riga(f: Path, mid: str, riga: int) -> str | None:
    ""
    _conta("riga")
    r = (
        _connessione()
        .execute(
            f"SELECT id, body_text FROM read_parquet({_sql_file(f)}, file_row_number = true) "
            "WHERE file_row_number = ?",
            [riga],
        )
        .fetchone()
    )
    if r is None or str(r[0]) != mid:
        return None
    return str(r[1] or "")


def _corpo_per_id(f: Path, mid: str) -> str:
    try:
        _connessione()
    except ImportError:

        import pyarrow.parquet as pq

        _conta("intera")
        t = pq.read_table(f, columns=["id", "body_text"], filters=[("id", "==", mid)])
        righe = t.column("body_text").to_pylist() if t.num_rows else []
        return str(righe[0] or "") if righe else ""
    _conta("id")
    r = (
        _connessione()
        .execute(f"SELECT body_text FROM read_parquet({_sql_file(f)}) WHERE id = ? LIMIT 1", [mid])
        .fetchone()
    )
    return str(r[0] or "") if r else ""


def _corpo(f: Path, mid: str, riga: int | None = None) -> str:
    ""
    try:
        st = f.stat()
    except OSError:
        return ""
    chiave = (str(f), st.st_mtime_ns, st.st_size, mid)
    if chiave in _MEMO:
        _conta("memoria")
        _MEMO[chiave] = _MEMO.pop(chiave)
        return _MEMO[chiave]
    try:
        testo = None
        if riga is not None:
            try:
                testo = _corpo_da_riga(f, mid, riga)

            except Exception:  # noqa: BLE001
                testo = None
        if testo is None:
            testo = _corpo_per_id(f, mid)

    except Exception:  # noqa: BLE001
        return ""
    _MEMO[chiave] = testo
    while len(_MEMO) > MEMO_TESTI:
        _MEMO.pop(next(iter(_MEMO)))
    return testo


def testo(
    cattura_id: str, *, radice: Path | None = None, testo_in: str = "", cerca: bool = False
) -> list[S.Battuta]:
    ""






    r = radice or S.radice_dato()
    if not testo_in and cerca:
        c = next((x for x in catture(r) if x.id == cattura_id), None)
        testo_in = c.testo_in if c else ""
    d = _dove(testo_in, r)
    if d is None:
        return []
    corpo = _corpo(*d)
    return [S.Battuta(voce="", testo=x.strip()) for x in corpo.splitlines() if x.strip()]


def parole(
    cattura_id: str, *, radice: Path | None = None, testo_in: str = ""
) -> list[tuple[float, str, str]]:
    ""
    return []

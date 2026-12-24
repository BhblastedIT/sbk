""










































from __future__ import annotations

import datetime as dt
import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from audio import au_scheda as S
from audio.lettori import minuti_da_inizi

FONTE = "tactiq"

DICHIARA: dict[str, Any] = {
    "fonte": FONTE,
    "canali": ["tactiq"],
    "sa_dare": {
        "inizio": True,
        "durata": True,
        "audio": "mai",
        "testo": True,
        "tempi": "solo_inizio",
        "voci_separate": True,
        "nomi": "piattaforma",
        "presenti": True,
        "riassunto": False,
        "link_fuori": False,
        "lingua": True,
    },
    "legge": ["tactiq/processed/meetings.parquet", "tactiq/raw/*.json"],
    "pesante": False,
}


ONLINE = ("GOOGLE_MEET", "MS_TEAMS", "ZOOM")

CARICATO = "UPLOADED_AUDIO"

COLONNE = (
    "meeting_id",
    "title",
    "created_ms",
    "duration_s",
    "platform",
    "language",
    "participants",
    "speakers",
    "speaker_count",
    "total_blocks",
    "source_file",
)


def _json(p: Path, vuoto: Any) -> Any:
    try:
        x = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vuoto
    return x if isinstance(x, type(vuoto)) else vuoto


def _ora(ms: Any) -> str:
    try:
        return (
            dt.datetime.fromtimestamp(float(ms) / 1000).astimezone().isoformat(timespec="seconds")
            if ms
            else ""
        )
    except (OverflowError, OSError, TypeError, ValueError):
        return ""


def _impronta(*pezzi: Any) -> str:
    return hashlib.sha256(
        json.dumps(pezzi, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()[:20]


def _nomi(testo: Any) -> list[str]:
    ""
    out: list[str] = []
    for n in str(testo or "").split(","):
        n = " ".join(n.split())
        if n and n not in out:
            out.append(n)
    return out


def _anni(radice: Path) -> list[Path]:
    d = S.percorso("kb_episodi", radice)
    try:
        return sorted(p for p in d.iterdir() if p.is_dir())
    except OSError:
        return []


def episodio(record_kb: str, anni: list[Path]) -> tuple[str, bool | None]:
    ""
    if not record_kb:
        return "", None
    ep = "ep_" + hashlib.sha256(f"tactiq|{record_kb}".encode()).hexdigest()[:16]
    return ep, (any((a / f"{ep}.json").exists() for a in anni) if anni else None)


def righe(radice: Path) -> tuple[list[dict], str]:
    ""

    mp = S.percorso("tactiq_meetings", radice)
    if mp.exists():
        import pyarrow.parquet as pq

        schema = pq.read_schema(mp)
        cols = [c for c in COLONNE if c in schema.names]
        return pq.read_table(mp, columns=cols).to_pylist(), "parquet"
    raw = S.percorso("tactiq_raw", radice)
    out = []
    for p in sorted(raw.glob("*.json")) if raw.exists() else []:
        if p.name.startswith(("_", ".")):
            continue
        d = _json(p, {})
        if not d.get("id"):
            continue
        blocchi = [
            b for b in (d.get("transcript") or {}).get("blocks") or [] if not b.get("isDeleted")
        ]
        parlanti = []
        for b in blocchi:
            n = b.get("speakerName") or ""
            if n and n not in parlanti:
                parlanti.append(n)
        out.append(
            {
                "meeting_id": d["id"],
                "title": d.get("title") or "",
                "created_ms": d.get("created"),
                "duration_s": d.get("duration"),
                "platform": d.get("platform") or "",
                "language": d.get("languageCode") or "",
                "participants": ", ".join(
                    x.get("name") or "" for x in d.get("participants") or [] if isinstance(x, dict)
                ),
                "speakers": ", ".join(parlanti),
                "speaker_count": len(parlanti),
                "total_blocks": len(blocchi),
                "source_file": p.name,
            }
        )
    return out, ("grezzi" if out else "")


def elenca(
    impronte_prima: dict[str, str] | None = None, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""
    radice = radice or S.radice_dato()
    prima = {k: v for k, v in (impronte_prima or {}).items() if S.fonte_di(k) == FONTE}
    esito = S.Esito(fonte=FONTE)
    try:
        elenco, da_dove = righe(radice)
    except Exception as e:
        esito.ok = False
        esito.errors.append(f"meetings.parquet cannot be read: {type(e).__name__}: {e}")
        esito.sparite = len(prima)
        yield esito
        return
    raw = S.percorso("tactiq_raw", radice)
    per_id: dict[str, list[dict]] = {}
    for r in elenco:
        if r.get("meeting_id"):
            per_id.setdefault(str(r["meeting_id"]), []).append(r)
    anni = _anni(radice)
    for mid, gruppo in per_id.items():
        if len(gruppo) > 1:
            esito.doppioni += len(gruppo) - 1


            gruppo.sort(
                key=lambda r: (
                    bool(episodio(Path(str(r.get("source_file") or "")).stem, anni)[1]),
                    int(
                        (S.impronta_file(raw / (r.get("source_file") or "")) or "0:0").split(":")[0]
                    ),
                ),
                reverse=True,
            )
        try:
            cattura, voci = _cattura(mid, gruppo[0], radice, raw, anni)
        except Exception as e:
            esito.saltate.append(S.Saltata(chiave=mid, perche=f"{type(e).__name__}: {e}"))
            continue
        vecchia = prima.pop(cattura.id, None)
        if vecchia is None:
            esito.nuove += 1
        elif vecchia == cattura.impronta:
            esito.uguali += 1
        else:
            esito.cambiate += 1
        esito.records += 1
        yield cattura
        yield from voci
    esito.sparite = len(prima)
    esito.detail = (
        f"{esito.records} Tactiq meetings, read from the {da_dove}"
        if da_dove
        else "no Tactiq meeting"
    )
    yield esito


def _cattura(
    mid: str, r: dict, radice: Path, raw: Path, anni: list[Path]
) -> tuple[S.Cattura, list[S.Voce]]:
    cid = S.id_cattura(FONTE, mid)
    grezzo = str(r.get("source_file") or "")
    stem = Path(grezzo).stem if grezzo else ""
    file = raw / grezzo if grezzo else None
    c_testo = file is not None and file.exists()
    piattaforma = str(r.get("platform") or "")
    if piattaforma in ONLINE:
        tipo, grado, come = "riunione_online", "letto_sicuro", ""
    elif piattaforma == CARICATO:
        tipo, grado, come = "non_so", "", "con_file_caricato"
    else:
        tipo, grado, come = "", "", ""
    ep, esiste = episodio(stem, anni)
    inizio = _ora(r.get("created_ms"))
    durata = r.get("duration_s")

    d = _json(file, {}) if c_testo else {}
    blocchi = _blocchi(d)
    minuti: dict[str, float] = {}
    presenti = _nomi(r.get("participants"))
    chat: list[str] = []
    if d:
        parlati = [b for b in blocchi if not _e_chat(b)]
        minuti = minuti_da_inizi(
            ((b.get("timestamp") or 0) / 1000, _nome(b), b.get("transcript") or "")
            for b in parlati
            if _nome(b)
        )
        parlanti = list(minuti)
        dal_grezzo = [
            " ".join(str(x.get("name") or "").split())
            for x in d.get("participants") or []
            if isinstance(x, dict)
        ]
        if any(dal_grezzo):
            presenti = list(dict.fromkeys(n for n in dal_grezzo if n))

        chat = [
            n
            for n in dict.fromkeys(_nome(b) for b in blocchi if _e_chat(b))
            if n and n not in minuti and n not in presenti
        ]
    else:
        parlanti = _nomi(r.get("speakers"))



    durata_s = (
        float(durata) if durata is not None else None
    )
    zero = durata_dallo_zero(d, r.get("created_ms"))
    if zero is not None:
        durata_s = zero
    c = S.Cattura(
        id=cid,
        fonte=FONTE,
        canale="tactiq",
        record_kb=stem,
        chiave_gemelli=mid,
        come_registrata=come,
        tipo=tipo,
        tipo_grado=grado,
        inizio=inizio,
        inizio_da="fonte" if inizio else "",
        durata_s=durata_s,
        titolo=str(r.get("title") or ""),
        lingua=str(r.get("language") or ""),
        audio="mai",
        testo_in=str(file.relative_to(radice)) if c_testo else "",
        tempi="solo_inizio" if c_testo else "nessuno",
        voci_separate=bool(parlanti),
        n_voci=len(parlanti),
        presenti=[S.Presente(nome=n, da="piattaforma") for n in presenti]
        + [S.Presente(nome=n, da="chat") for n in chat],
        episodio_kb=ep,
        episodio_esiste=esiste,
        stato_nomi="nomi_da_piattaforma" if parlanti else "",
        stato_fonte="vuota"
        if (not (r.get("total_blocks") or 0) and "total_blocks" in r) or (blocchi and not parlanti)
        else "trascritta",
    )
    voci = [
        S.Voce(
            cattura_id=cid,
            voce=n,
            minuti=minuti.get(n),
            nome=n,
            grado="piattaforma",
            grado_da="piattaforma",
        )
        for n in parlanti
    ]
    c.impronta = _impronta(
        S.a_dict(c), [S.a_dict(v) for v in voci], S.impronta_file(file) if file else ""
    )
    return c, voci


def durata_dallo_zero(d: dict, created_ms: Any = None) -> float | None:
    ""



    zero = d.get("created") or created_ms
    try:
        zero_s = float(zero) / 1000
    except (TypeError, ValueError):
        return None
    tempi = [
        float(b["timestamp"]) / 1000
        for b in _parlati(d)
        if isinstance(b.get("timestamp"), int | float)
    ]
    if not zero_s or not tempi:
        return None
    fine = max(tempi) - zero_s
    return round(fine, 3) if fine > 0 else None


def _grezzo(cattura_id: str, radice: Path, testo_in: str = "") -> tuple[dict, float]:
    ""
    if testo_in:
        d = _json(radice / testo_in, {})
        return d, float(d.get("created") or 0) / 1000
    mid = S.cattura_di(cattura_id).split(":", 1)[-1]
    raw = S.percorso("tactiq_raw", radice)
    elenco, _ = righe(radice)
    for r in elenco:
        if str(r.get("meeting_id")) == mid and r.get("source_file"):
            d = _json(raw / str(r["source_file"]), {})
            if d:
                return d, float(d.get("created") or 0) / 1000
    return {}, 0.0


def _blocchi(d: dict) -> list[dict]:
    ""
    return [
        b
        for b in (d.get("transcript") or {}).get("blocks") or []
        if isinstance(b, dict) and not b.get("isDeleted") and (b.get("transcript") or "").strip()
    ]


def _e_chat(b: dict) -> bool:
    ""
    return b.get("type") == "chat"


def _nome(b: dict) -> str:
    return " ".join(str(b.get("speakerName") or "").split())


def _parlati(d: dict) -> list[dict]:
    ""
    return [b for b in _blocchi(d) if not _e_chat(b)]


def parole(
    cattura_id: str, radice: Path | None = None, testo_in: str = ""
) -> list[tuple[float, str, str]]:
    ""

    from audio import au_parlato

    d, _ = _grezzo(cattura_id, radice or S.radice_dato(), testo_in)
    return au_parlato.da_battute(
        ((b.get("timestamp") or 0) / 1000, _nome(b), b.get("transcript") or "") for b in _parlati(d)
    )


def testo(cattura_id: str, radice: Path | None = None, testo_in: str = "") -> list[S.Battuta]:
    ""

    d, st = _grezzo(cattura_id, radice or S.radice_dato(), testo_in)
    return [
        S.Battuta(
            voce=_nome(b),
            testo=(b.get("transcript") or "").strip(),
            da_s=max(0.0, (b.get("timestamp") or 0) / 1000 - st)
            if st and b.get("timestamp")
            else None,
        )
        for b in _parlati(d)
    ]

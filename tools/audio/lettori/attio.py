""









































































from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from audio import au_scheda as S
from audio.lettori import in_minuti



_MOTORE = str(Path(__file__).resolve().parents[2] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

FONTE = "attio"


def canali() -> list[str]:
    ""
    return list(S.canali_di(FONTE))



SPAZI = {c: c.replace("-", "_") for c in canali()}


def _legge(elenco: list[str]) -> list[str]:
    fuori: list[str] = []
    for c in elenco:
        fuori += [
            f"{c}/call-recordings.parquet",
            f"{c}/meetings.parquet",
            f"{c}/transcripts/*.json",
            f"{c}/audio/*",
            f"{c}/audio/solo-qui/*",
            f"audio/trascritte/{c}/*.json",
        ]
    return fuori + [S.RELATIVI["caselle_proprietario"]]


DICHIARA: dict[str, Any] = {
    "fonte": FONTE,
    "canali": list(SPAZI),
    "sa_dare": {
        "inizio": True,
        "durata": True,


        "audio": "nella_fonte",
        "testo": True,
        "tempi": "inizio_e_fine",
        "voci_separate": True,
        "nomi": "piattaforma",
        "presenti": True,
        "riassunto": False,
        "link_fuori": True,
        "lingua": False,
    },
    "legge": _legge(list(SPAZI)),
    "pesante": False,
}

AUDIO_DIR = "audio"
SOLO_QUI = "solo-qui"

AUDIO_SENZA_VIDEO = "senza_video"



STATO_DA_ATTIO = {"complete": "trascritta", "empty_in_attio": "vuota", "transcript_404": "fallita"}

REGISTRAZIONI = "call-recordings.parquet"
RIUNIONI = "meetings.parquet"
TRASCRIZIONI = "transcripts"


def _cartella(spazio: str, radice: Path) -> Path:
    ""
    return radice / S.cartella_canale(spazio)


def _vuoto(x: Any) -> bool:
    if x is None:
        return True
    if isinstance(x, float) and x != x:
        return True
    return isinstance(x, str) and not x.strip()


def _falso(x: Any) -> bool:
    ""
    return not _vuoto(x) and not bool(x)


def _file_audio(cartella: Path) -> dict[str, Path]:
    ""

    fuori: dict[str, Path] = {}
    for d in (cartella / AUDIO_DIR / SOLO_QUI, cartella / AUDIO_DIR):
        try:
            elenco = sorted(d.iterdir())
        except OSError:
            continue
        for p in elenco:
            if p.is_file() and not p.name.startswith(".") and ".part." not in p.name:
                fuori[p.stem] = p
    return fuori


def _trascritta(spazio: str, rid: str, radice: Path) -> Path:
    ""
    return S.percorso("zona_trascritte", radice) / spazio / f"{rid}.json"


_PROPRIETARIO: dict[str, tuple[frozenset[str], frozenset[str]]] = {}


def proprietario(radice: Path) -> tuple[frozenset[str], frozenset[str]]:
    ""

    chiave = str(radice)
    if chiave in _PROPRIETARIO:
        return _PROPRIETARIO[chiave]
    caselle: set[str] = set()
    d = _json(S.percorso("caselle_proprietario", radice), {})
    for v in d.values():
        e = (v or {}).get("email") if isinstance(v, dict) else None
        if isinstance(e, str) and "@" in e:
            caselle.add(e.strip().lower())
    nomi: set[str] = set()
    try:
        import dati_propri

        for k in ("OWNER", "NOME_OWNER"):
            n = dati_propri.carica("sb_plaud", k, "")
            if isinstance(n, str) and n.strip():
                nomi.add(" ".join(n.lower().split()))

    except Exception:  # noqa: BLE001
        pass
    _PROPRIETARIO[chiave] = (frozenset(caselle), frozenset(nomi))
    return _PROPRIETARIO[chiave]


def con_te(
    presenti: list[S.Presente], parlanti: list[str], caselle: frozenset[str], nomi: frozenset[str]
) -> str:
    ""
    for p in presenti:
        if (p.email or "").strip().lower() in caselle and p.risposta != "declined":
            return "si"
    if any(" ".join(x.lower().split()) in nomi for x in parlanti if x):
        return "si"
    if caselle and (presenti or any(parlanti)):
        return "no"
    return ""


def _presenti(riunione: dict | None) -> list[S.Presente]:
    ""

    riunione = riunione or {}
    pj = riunione.get("participants_json")
    if isinstance(pj, str) and pj.strip():
        try:
            elenco = json.loads(pj)
        except ValueError:
            elenco = None
        if isinstance(elenco, list):
            fuori = []
            for x in elenco:
                if not isinstance(x, dict):
                    continue
                risposta = str(x.get("status") or "")
                fuori.append(
                    S.Presente(
                        email=str(x.get("email_address") or ""),
                        nome=str(x.get("name") or ""),
                        da="calendario",
                        risposta=risposta if risposta in S.RISPOSTA_INVITO else "",
                        organizza=bool(x.get("is_organizer")),
                    )
                )
            return fuori
    return [
        S.Presente(email=e.strip(), da="calendario")
        for e in str(riunione.get("participants") or "").split("|||")
        if e.strip()
    ]


def _json(p: Path, vuoto: Any) -> Any:
    try:
        x = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vuoto
    return x if isinstance(x, type(vuoto)) else vuoto


def _istante(s: Any) -> dt.datetime | None:
    try:
        d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.UTC)


def _impronta(*pezzi: Any) -> str:
    return hashlib.sha256(
        json.dumps(pezzi, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()[:20]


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
    ep = "ep_" + hashlib.sha256(f"attio_call|{record_kb}".encode()).hexdigest()[:16]
    return ep, (any((a / f"{ep}.json").exists() for a in anni) if anni else None)


def inizio_di(r: dict, riunione: dict | None) -> tuple[dt.datetime | None, str]:
    ""
    creata = _istante(r.get("created_at"))
    evento = _istante((riunione or {}).get("start_dt"))
    if creata and evento:
        return (evento, "calendario") if evento > creata else (creata, "fonte")
    if creata:
        return creata, "fonte"
    if evento:
        return evento, "calendario"
    data = _istante(r.get("meeting_date"))
    return (data, "calendario") if data else (None, "")


def _parquet(p: Path, colonne: tuple[str, ...]) -> list[dict]:
    import pyarrow.parquet as pq

    schema = pq.read_schema(p)
    return pq.read_table(p, columns=[c for c in colonne if c in schema.names]).to_pylist()


def registrazioni(spazio: str, radice: Path) -> list[dict]:
    ""
    p = _cartella(spazio, radice) / REGISTRAZIONI
    if not p.exists():
        return []
    return _parquet(
        p,
        ("recording_id", "meeting_id", "meeting_title", "meeting_date", "created_at", "status", "web_url", "file",
         "n_segments", "transcript_status", "in_attio", "non_piu_su_attio_dal", "da_file", "audio_file",
         "audio_stato", "audio_durata_s"),
    )


def _riunioni(spazio: str, radice: Path, servono: set[str]) -> dict[str, dict]:
    p = _cartella(spazio, radice) / RIUNIONI
    if not p.exists() or not servono:
        return {}
    return {
        r["meeting_id"]: r
        for r in _parquet(
            p, ("meeting_id", "start_dt", "end_dt", "participants", "participants_json")
        )
        if r.get("meeting_id") in servono
    }


def _segmenti(d: dict) -> list[dict]:
    return [s for s in d.get("segments") or [] if isinstance(s, dict)]


def _fine_parlato(segmenti: list[dict]) -> float | None:
    ""
    fine = None
    for s in segmenti:
        try:
            b = float(s.get("end") or 0)
        except (TypeError, ValueError):
            continue
        if b > 0 and (fine is None or b > fine):
            fine = b
    return fine


def elenca(
    impronte_prima: dict[str, str] | None = None, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""
    radice = radice or S.radice_dato()
    prima = {k: v for k, v in (impronte_prima or {}).items() if S.fonte_di(k) == FONTE}
    esito = S.Esito(fonte=FONTE)
    anni = _anni(radice)
    per_spazio: dict[str, int] = {}
    tuo = proprietario(radice)
    for spazio in canali():
        try:
            regs = registrazioni(spazio, radice)
            riunioni = _riunioni(
                spazio, radice, {str(r.get("meeting_id")) for r in regs if r.get("meeting_id")}
            )
            audio = _file_audio(_cartella(spazio, radice)) if regs else {}
        except Exception as e:
            esito.ok = False
            esito.errors.append(
                F(
                    f"{spazio}: i parquet non si leggono, {type(e).__name__}: {e}",
                    f"{spazio}: the parquet files cannot be read, {type(e).__name__}: {e}",
                )
            )
            continue
        visti: set[str] = set()
        for r in regs:
            rid = str(r.get("recording_id") or "")
            if not rid:
                continue
            if rid in visti:
                esito.doppioni += 1
                continue
            visti.add(rid)
            try:
                cattura, voci = _cattura(
                    spazio, rid, r, riunioni.get(str(r.get("meeting_id"))), radice, anni,
                    audio=audio, tuo=tuo,
                )
            except Exception as e:
                esito.saltate.append(
                    S.Saltata(chiave=f"{spazio}/{rid}", perche=f"{type(e).__name__}: {e}")
                )
                continue
            vecchia = prima.pop(cattura.id, None)
            if vecchia is None:
                esito.nuove += 1
            elif vecchia == cattura.impronta:
                esito.uguali += 1
            else:
                esito.cambiate += 1
            esito.records += 1
            per_spazio[spazio] = per_spazio.get(spazio, 0) + 1
            yield cattura
            yield from voci
    esito.sparite = len(prima)
    esito.detail = ", ".join(
        F(f"{n} chiamate in {s}", f"{n} calls in {s}") for s, n in per_spazio.items()
    ) or F("nessuna chiamata Attio", "no Attio calls")
    yield esito


def _cattura(
    spazio: str,
    rid: str,
    r: dict,
    riunione: dict | None,
    radice: Path,
    anni: list[Path],
    *,
    audio: dict[str, Path] | None = None,
    tuo: tuple[frozenset[str], frozenset[str]] | None = None,
) -> tuple[S.Cattura, list[S.Voce]]:
    cid = S.id_cattura(spazio, rid)
    mid = str(r.get("meeting_id") or "")
    nome_file = str(r.get("file") or "")
    file = _cartella(spazio, radice) / TRASCRIZIONI / nome_file if nome_file else None
    d = _json(file, {}) if file is not None else {}
    segmenti = _segmenti(d)

    nostro = _trascritta(spazio, rid, radice)
    testo_fatto_da = ""
    if not segmenti and nostro.exists():
        dn = _json(nostro, {})
        if _segmenti(dn):
            file, d, segmenti, testo_fatto_da = nostro, dn, _segmenti(dn), "zona"
    inizio, inizio_da = inizio_di(r, riunione)
    durata = _fine_parlato(segmenti)
    if durata is None and riunione:
        a, b = _istante(riunione.get("start_dt")), _istante(riunione.get("end_dt"))
        if a and b and b > a:
            durata = (b - a).total_seconds()

    secondi: dict[str, float] = {}
    for s in segmenti:
        chi = str(s.get("speaker") or "").strip()
        if not chi:
            continue
        try:
            secondi[chi] = secondi.get(chi, 0.0) + max(
                0.0, float(s.get("end") or 0) - float(s.get("start") or 0)
            )
        except (TypeError, ValueError):
            secondi.setdefault(chi, 0.0)
    stato = STATO_DA_ATTIO.get(str(r.get("transcript_status") or ""), "trascritta")
    if stato == "trascritta" and not segmenti:
        stato = "vuota"
    if testo_fatto_da:
        stato = "trascritta"
    ep, esiste = episodio(mid, anni)
    presenti = _presenti(riunione)

    in_attio = not _falso(r.get("in_attio"))
    a = None
    nome_audio = r.get("audio_file")
    if audio:
        a = audio.get(Path(str(nome_audio)).stem) if not _vuoto(nome_audio) else None
        a = a or audio.get(rid)
    link = str(r.get("web_url") or "") if in_attio else ""
    if a is not None:
        dove, audio_in = "sul_mac", str(a.relative_to(radice))
    elif in_attio and r.get("audio_stato") != AUDIO_SENZA_VIDEO:
        dove, audio_in = "nella_fonte", ""
    else:
        dove, audio_in = "mai", ""
    caselle, nomi = tuo if tuo is not None else proprietario(radice)
    c = S.Cattura(
        id=cid,
        fonte=FONTE,
        canale=spazio,
        record_kb=mid,
        chiave_gemelli=f"{spazio}/{nome_file}" if nome_file else "",
        inizio=inizio.astimezone().isoformat(timespec="seconds") if inizio else "",
        inizio_da=inizio_da if inizio else "",
        durata_s=durata,
        titolo=str(r.get("meeting_title") or ""),
        audio=dove,
        audio_in=audio_in,
        testo_in=str(file.relative_to(radice)) if file is not None and file.exists() else "",
        tempi="inizio_e_fine" if segmenti else "nessuno",
        voci_separate=bool(secondi) and not testo_fatto_da,
        n_voci=sum(1 for x in secondi.values() if x >= 30) if not testo_fatto_da else None,
        presenti=presenti,
        link_fuori=link,
        episodio_kb=ep,
        episodio_esiste=esiste,
        stato_nomi="nomi_da_piattaforma" if secondi and not testo_fatto_da else "",
        stato_fonte=stato,
        lingua=str(d.get("lingua") or "") if testo_fatto_da else "",
        con_te=con_te(presenti, list(secondi), caselle, nomi),
        nella_fonte_fino_al="" if in_attio else str(r.get("non_piu_su_attio_dal") or ""),
        testo_fatto_da=testo_fatto_da,
    )
    voci = (
        []
        if testo_fatto_da
        else [
            S.Voce(
                cattura_id=cid,
                voce=chi,
                minuti=in_minuti(s),
                nome=chi,
                grado="piattaforma",
                grado_da="piattaforma",
            )
            for chi, s in secondi.items()
        ]
    )
    c.impronta = _impronta(
        S.a_dict(c),
        [S.a_dict(v) for v in voci],
        S.impronta_file(file) if file else "",
        S.impronta_file(a) if a is not None else "",
    )
    return c, voci


def audio_di(cattura_id: str, *, radice: Path | None = None) -> tuple[Path, float | None] | None:
    ""

    r = radice or S.radice_dato()
    cid = S.cattura_di(cattura_id)
    spazio, _, rid = cid.partition(":")
    if S.fonte_di(cid) != FONTE or not rid or spazio not in canali():
        return None
    riga = next((x for x in registrazioni(spazio, r) if str(x.get("recording_id")) == rid), None)
    nome = (riga or {}).get("audio_file")
    audio = _file_audio(_cartella(spazio, r))
    p = (audio.get(Path(str(nome)).stem) if not _vuoto(nome) else None) or audio.get(rid)
    if p is None:
        return None
    try:
        durata = float((riga or {}).get("audio_durata_s"))
    except (TypeError, ValueError):
        durata = None
    return p, (durata if durata and durata == durata else None)


def _trascrizione(cattura_id: str, radice: Path, testo_in: str = "") -> tuple[dict, float]:
    ""
    cid = S.cattura_di(cattura_id)
    spazio, _, rid = cid.partition(":")
    if S.fonte_di(cid) != FONTE or spazio not in canali():
        return {}, 0.0

    riga: dict = next(
        (r for r in registrazioni(spazio, radice) if str(r.get("recording_id")) == rid), {}
    )
    if testo_in:
        d = _json(radice / testo_in, {})
    elif riga.get("file"):
        d = _json(_cartella(spazio, radice) / TRASCRIZIONI / str(riga["file"]), {})
    else:
        d = {}
    if not _segmenti(d) and not testo_in:

        nostro = _json(_trascritta(spazio, rid, radice), {})
        d = nostro if _segmenti(nostro) else d
    if not d:
        return {}, 0.0
    mid = str(riga.get("meeting_id") or "")
    riunione = _riunioni(spazio, radice, {mid}).get(mid) if mid else None
    inizio, _ = inizio_di(
        {**riga, "meeting_date": riga.get("meeting_date") or d.get("meeting_date")}, riunione
    )
    return d, inizio.timestamp() if inizio else 0.0


def parole(
    cattura_id: str, radice: Path | None = None, testo_in: str = ""
) -> list[tuple[float, str, str]]:
    ""
    from audio import au_parlato

    d, st = _trascrizione(cattura_id, radice or S.radice_dato(), testo_in)
    if not st:
        return []
    return au_parlato.da_battute(
        (st + float(s.get("start") or 0), str(s.get("speaker") or ""), str(s.get("text") or ""))
        for s in _segmenti(d)
    )


def _trascrizioni_mod() -> Any | None:
    ""
    f = Path(__file__).resolve().parents[2] / "cross-source" / "trascrizioni.py"
    try:
        spec = importlib.util.spec_from_file_location("trascrizioni", f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def testo(cattura_id: str, radice: Path | None = None, testo_in: str = "") -> list[S.Battuta]:
    ""

    d, _ = _trascrizione(cattura_id, radice or S.radice_dato(), testo_in)
    out: list[S.Battuta] = []
    segmenti = _segmenti(d)
    if segmenti:
        for s in segmenti:
            chi = str(s.get("speaker") or "")
            parola = str(s.get("text") or "").strip()
            if not parola:
                continue
            try:
                a, b = float(s.get("start") or 0), float(s.get("end") or 0)
            except (TypeError, ValueError):
                a = b = None
            if out and chi and out[-1].voce == chi:
                out[-1].testo += " " + parola
                if b is not None:
                    out[-1].a_s = b
            else:
                out.append(S.Battuta(voce=chi, testo=parola, da_s=a, a_s=b))
        return out
    grezzo = str(d.get("raw_transcript") or d.get("text") or "")
    if not grezzo:
        return []
    mod = _trascrizioni_mod()
    turni = mod.turni(grezzo) if mod is not None else [("", grezzo)]
    return [S.Battuta(voce=chi or "", testo=frase) for chi, frase in turni if frase]

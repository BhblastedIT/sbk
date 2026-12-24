""








































































from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Iterator
from dataclasses import fields
from pathlib import Path
from typing import Any

from audio import au_scheda as S



CARTELLA_AUDIO = "audio"
FILE_RICEVUTE = "_ricevute.jsonl"

CARTELLA_IN_ARRIVO = ".in-arrivo"

RICEVUTE_SENZA_AUDIO = ("non_su_drive", "senza_audio")

CANALE_VIDEO = "registrazione_meet"

CANALE_CHAT = "chat_meet"
STATO_CHAT = "solo_chat"

DICHIARA: dict[str, Any] = {
    "fonte": "gdrive",
    "canali": [CANALE_VIDEO, CANALE_CHAT],
    "sa_dare": {
        "inizio": True,
        "durata": False,
        "audio": "nella_fonte",
        "testo": False,
        "tempi": "nessuno",
        "voci_separate": False,
        "nomi": "nessuno",
        "presenti": False,
        "riassunto": False,
        "link_fuori": True,
        "lingua": False,
    },
    "legge": [
        S.RELATIVI["gdrive_indice"],
        f"{S.RELATIVI['zona_trascritte']}/{CANALE_VIDEO}/*.json",
    ],
    "pesante": True,
}




FUSI = {
    "CEST": 2,
    "CET": 1,
    "IST": 1,
    "BST": 1,
    "GMT": 0,
    "UTC": 0,
    "EST": -5,
    "EDT": -4,
    "CST": -6,
    "CDT": -5,
    "PST": -8,
    "PDT": -7,
}


RX_DATA = re.compile(
    r"(\d{4})[_/](\d{2})[_/](\d{2}) (\d{2})[_:](\d{2}) ([A-Z]{2,5})(?:([_+-])(\d{2})[_:](\d{2}))?"
)

_RX_REGISTRAZIONE = re.compile(r"[–-]\s*(Recording|Registrazione)(\.[A-Za-z0-9]{2,4})?\s*$")

RX_DATA_TRATTINI = re.compile(r"(\d{4})-(\d{2})-(\d{2})-(\d{2})-(\d{2})-([A-Z]{2,5})(?=[-_. ]|$)")

_RX_REGISTRAZIONE_TRATTINI = re.compile(
    r"\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-[A-Z]{2,5}-(Recording|Registrazione)\b"
)


RX_DATA_VECCHIA = re.compile(
    r"[(_](\d{4})-(\d{2})-(\d{2}) (\d{1,2})[:_](\d{2}) GMT(?:([+_-])(\d{1,2})(?:[:_]?(\d{2}))?)?[)_]"
)
CARTELLA_MEET = "Meet Recordings"


CARTELLE_MEET = ("Google Meet", "Legacy Meet Recordings", CARTELLA_MEET)

DOCUMENTO = "application/vnd.google-apps.document"

_RX_PAROLA_TRASCRIZIONE = re.compile(r"Transcript|Trascrizione|Transcripción|Transcription", re.I)

_RX_SUFFISSO_MEET = re.compile(
    r"\s*[–_-]\s*(Notes by Gemini|Appunti di Gemini|Notas de Gemini|Notas do Gemini|Notizen von Gemini|"
    r"Notes de Gemini|Transcript|Trascrizione|Transcripción|Transcription|Recording|Registrazione|Grabación)"
    r"\s*(\.[A-Za-z0-9]{2,4})?\s*$",
    re.I,
)





_CACHE: dict[tuple[str, str], dict[str, Any]] = {}


def _e_meet(v: dict) -> bool:
    if not str(v.get("mimeType") or "").startswith("video/"):
        return False
    nome = str(v.get("name") or "")
    return bool(
        _RX_REGISTRAZIONE.search(nome)
        or _RX_REGISTRAZIONE_TRATTINI.search(nome)
        or RX_DATA.search(nome)
        or CARTELLA_MEET in str(v.get("folder_path") or "")
    )


def in_cartella_meet(cartella: str) -> bool:
    ""

    pezzi = [x.strip() for x in re.split(r"[/\\]", cartella)]
    return any(x in CARTELLE_MEET for x in pezzi)


def forma_di_meet(nome: str) -> bool:
    ""

    return bool(
        RX_DATA.search(nome)
        or RX_DATA_TRATTINI.search(nome)
        or RX_DATA_VECCHIA.search(nome)
        or _RX_SUFFISSO_MEET.search(nome)
    )


def tipo_testo(nome: str, cartella: str = "") -> str:
    ""






    if "Gemini" in nome:
        return "appunti"
    if _RX_PAROLA_TRASCRIZIONE.search(nome) and (
        RX_DATA.search(nome) or RX_DATA_VECCHIA.search(nome) or in_cartella_meet(cartella)
    ):
        return "trascrizione"
    return ""


def imposta(c: S.Cattura, **campi: Any) -> S.Cattura:
    ""

    nomi = {f.name for f in fields(S.Cattura)}
    for k, v in campi.items():
        if k in nomi:
            setattr(c, k, v)
    return c


def caselle_owner(radice: Path | None = None) -> dict[str, str]:
    ""

    try:
        p = S.percorso("caselle_proprietario", radice)
        d = json.loads(p.read_text(encoding="utf-8"))
    except (KeyError, OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    return {
        str(v.get("email") or "").lower(): str(k)
        for k, v in d.items()
        if isinstance(v, dict) and v.get("email")
    }




def _relativo_a(p: str, base: Path) -> str:
    ""
    try:
        return Path(p).relative_to(base).as_posix()
    except ValueError:
        return ""


def voci_drive(radice: Path | None = None) -> dict[str, Any]:
    ""




    r = radice or S.radice_dato()
    f = S.percorso("gdrive_indice", r)
    chiave = (str(f), S.impronta_file(f))
    if chiave in _CACHE:
        return _CACHE[chiave]
    gdrive = S.percorso("gdrive", r)
    utili: dict[str, Any] = {
        "gemini": {},
        "meet": [],
        "trascrizioni": {},
        "memoria": [],


        "chat": {},
        "voci": 0,
        "letto": chiave[1],
    }
    if f.exists():
        voci = json.loads(f.read_text(encoding="utf-8"))
        utili["voci"] = len(voci) if isinstance(voci, list) else 0
        for v in voci if isinstance(voci, list) else ():
            if not isinstance(v, dict):
                continue
            nome = str(v.get("name") or "")
            info = {
                "id": str(v.get("id") or ""),
                "link": str(v.get("webViewLink") or ""),
                "creato": str(v.get("createdTime") or ""),
                "casella": str(v.get("account") or ""),

                "nome": nome,
                "cartella": str(v.get("folder_path") or ""),
            }
            if (
                str(v.get("mimeType") or "").startswith("text/")
                and in_cartella_meet(info["cartella"])
                and v.get("local_path")
                and info["id"]
            ):
                rel = _relativo_a(str(v["local_path"]), gdrive)
                if rel:
                    utili["chat"][info["id"]] = {**info, "rel": rel}
            tipo = (
                tipo_testo(nome, str(v.get("folder_path") or ""))
                if v.get("mimeType") == DOCUMENTO
                else ""
            )
            if tipo == "trascrizione" and v.get("local_path"):
                rel = _relativo_a(str(v["local_path"]), gdrive)
                if rel:
                    utili["trascrizioni"][rel] = info
            if tipo and v.get("tolto_il"):
                utili["memoria"].append(
                    {
                        **info,
                        "nome": nome,
                        "tipo": tipo,
                        "tolto_il": str(v.get("tolto_il") or ""),
                        "rel": _relativo_a(str(v.get("local_path") or ""), gdrive)
                        if v.get("local_path")
                        else "",
                    }
                )
            if "Gemini" in nome and v.get("local_path"):
                rel = _relativo_a(str(v["local_path"]), gdrive)
                if rel:
                    utili["gemini"][rel] = info
            elif _e_meet(v):
                utili["meet"].append(
                    {
                        "id": str(v.get("id") or ""),
                        "nome": nome,
                        "peso": int(v.get("size") or 0),
                        "creato": str(v.get("createdTime") or ""),
                        "cartella": str(v.get("folder_path") or ""),
                        "link": str(v.get("webViewLink") or ""),
                        "casella": str(v.get("account") or ""),
                    }
                )
        del voci
    _CACHE.clear()
    _CACHE[chiave] = utili
    return utili





def inizio_dal_nome(nome: str) -> tuple[str, str]:
    ""


    m = RX_DATA.search(nome)
    if m:
        y, mo, g, hh, mi, fuso, segno, oo, mm = m.groups()
    elif m := RX_DATA_TRATTINI.search(nome):
        y, mo, g, hh, mi, fuso = m.groups()
        segno = oo = mm = None
    elif m := RX_DATA_VECCHIA.search(nome):
        y, mo, g, hh, mi, segno, oo, mm = m.groups()
        fuso = "GMT"
        if oo is not None:
            mm = mm or "0"
        titolo = nome[: m.start()].rstrip(" -_–(").strip()
        return _quando(y, mo, g, hh, mi, fuso, segno, oo, mm, titolo)
    else:
        return "", nome.strip()
    titolo = nome[: m.start()].rstrip(" -_–").strip()
    return _quando(y, mo, g, hh, mi, fuso, segno, oo, mm, titolo)


def _quando(
    y: str,
    mo: str,
    g: str,
    hh: str,
    mi: str,
    fuso: str,
    segno: str | None,
    oo: str | None,
    mm: str | None,
    titolo: str,
) -> tuple[str, str]:
    ""
    if oo is not None:
        ore = int(oo) + int(mm or 0) / 60
        scarto = -ore if segno == "-" else ore
    elif fuso in FUSI:
        scarto = FUSI[fuso]
    else:
        return "", titolo
    try:
        quando = dt.datetime(
            int(y),
            int(mo),
            int(g),
            int(hh),
            int(mi),
            tzinfo=dt.timezone(dt.timedelta(hours=scarto)),
        )
    except (ValueError, OverflowError):

        return "", titolo
    return quando.isoformat(), titolo


def _iso_drive(s: str) -> str:
    ""
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).isoformat()
    except (TypeError, ValueError):
        return ""





def e_mia(cattura_id: str) -> bool:
    ""
    fonte, _, resto = cattura_id.partition(":")
    return fonte == "gdrive" and bool(resto) and "/" not in resto and not resto.endswith(".md")


def _cattura(v: dict, audio: dict[str, Any] | None = None) -> S.Cattura:
    ""

    inizio, titolo = inizio_dal_nome(v["nome"])
    inizio_da = "fonte" if inizio else ""
    if not inizio and (c := _iso_drive(v["creato"])):
        inizio, inizio_da = c, "metadati"
    titolo = _RX_REGISTRAZIONE.sub("", titolo).rstrip(" -_–").strip()
    a = audio or {}
    impronta = f"{v['creato']}:{v['peso']}"
    if a.get("impronta"):

        impronta += f":{a['impronta']}"
    trascritta = bool(a.get("testo_in"))
    c = S.Cattura(
        id=S.id_cattura("gdrive", v["id"]),
        fonte="gdrive",
        canale=CANALE_VIDEO,
        tipo="riunione_online",
        tipo_grado="letto_sicuro",
        inizio=inizio,
        inizio_da=inizio_da,
        titolo=titolo,
        durata_s=a.get("durata_s"),
        audio=a.get("audio") or "nella_fonte",
        audio_in=a.get("audio_in") or "",
        testo_in=a.get("testo_in") or "",
        tempi="inizio_e_fine" if trascritta else "nessuno",
        lingua=a.get("lingua") or "",
        link_fuori=v["link"],

        stato_fonte="trascritta" if trascritta else "non_ancora_letta",
        impronta=impronta,
    )
    if trascritta:
        imposta(c, testo_fatto_da="zona")


    di_altri = bool(v.get("di_altri"))
    return imposta(
        c,
        id_documento=v["id"],
        visto_da=list(dict.fromkeys(x for x in [v.get("casella"), *v.get("anche_da", [])] if x)),
        di_altri=di_altri,
        con_te="no" if di_altri else "si",
    )




def _preferenza(v: dict) -> tuple:
    ""


    return (
        bool(v.get("di_altri")),
        CARTELLA_MEET not in v["cartella"],
        bool(re.search(r"\.[A-Za-z0-9]{2,4}\s*$", v["nome"])),
        v["creato"] or "~",
        v["id"],
    )


def copie(video: list[dict]) -> set[str]:
    ""


    gruppi: dict[tuple[str, int], list[dict]] = {}
    for v in video:
        if not v["id"] or v["peso"] <= 0:
            continue
        inizio, _ = inizio_dal_nome(v["nome"])
        if inizio:
            gruppi.setdefault((inizio[:16], v["peso"]), []).append(v)
    fuori: set[str] = set()
    for g in gruppi.values():
        if len({v["id"] for v in g}) > 1:
            tieni = min(g, key=_preferenza)["id"]
            fuori |= {v["id"] for v in g if v["id"] != tieni}
    return fuori







def ricevute_audio(radice: Path | None = None) -> dict[str, dict]:
    ""

    fuori: dict[str, dict] = {}
    return fuori


def file_audio(radice: Path | None = None) -> dict[str, Path]:
    ""

    fuori: dict[str, Path] = {}
    return fuori


def trascritta_dalla_zona(video_id: str, radice: Path | None = None) -> Path:
    ""

    return (
        S.percorso("zona_trascritte", radice or S.radice_dato()) / CANALE_VIDEO / f"{video_id}.json"
    )


def _json_file(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _segmenti(d: dict) -> list[dict]:
    return [s for s in d.get("segments") or [] if isinstance(s, dict)]


def _durata(x: Any) -> float | None:
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return f if f > 0 and f == f else None


def stato_audio(
    video_id: str,
    radice: Path | None = None,
    *,
    file: dict[str, Path] | None = None,
    ricevute: dict[str, dict] | None = None,
) -> dict[str, Any]:
    ""


    r = radice or S.radice_dato()
    file = file_audio(r) if file is None else file
    ricevute = ricevute_audio(r) if ricevute is None else ricevute
    ric = ricevute.get(video_id) or {}
    p = file.get(video_id)
    fuori: dict[str, Any] = {"audio": "nella_fonte", "audio_in": "", "durata_s": None}
    pezzi: list[str] = []
    if p is not None:
        fuori["audio"] = "sul_mac"
        fuori["audio_in"] = p.relative_to(r).as_posix()
        if ric.get("stato") == "sul_disco":
            fuori["durata_s"] = _durata(ric.get("durata_s"))
        pezzi.append(S.impronta_file(p))
    elif str(ric.get("stato") or "") in RICEVUTE_SENZA_AUDIO:
        fuori["audio"] = "mai"
    t = trascritta_dalla_zona(video_id, r)
    if t.is_file():
        d = _json_file(t)
        if any(str(s.get("text") or "").strip() for s in _segmenti(d)):
            fuori["testo_in"] = t.relative_to(r).as_posix()
            fuori["lingua"] = str(d.get("lingua") or "")
            if fuori["durata_s"] is None:
                fuori["durata_s"] = _durata(d.get("durata_s"))
            pezzi.append(S.impronta_file(t))
    fuori["impronta"] = ":".join(pezzi)
    return fuori


def audio_di(cattura_id: str, *, radice: Path | None = None) -> tuple[Path, float | None] | None:
    ""

    r = radice or S.radice_dato()
    cid = S.cattura_di(cattura_id)
    if not e_mia(cid):
        return None
    vid = cid.split(":", 1)[1]
    p = file_audio(r).get(vid)
    if p is None:
        return None
    ric = ricevute_audio(r).get(vid) or {}
    return p, (_durata(ric.get("durata_s")) if ric.get("stato") == "sul_disco" else None)





RX_TEMPO_CHAT = re.compile(
    r"^(\d{1,2}):(\d{2}):(\d{2}(?:\.\d+)?),(\d{1,2}):(\d{2}):(\d{2}(?:\.\d+)?)$"
)

_RX_CODA_CHAT = re.compile(r"\s*[–_-]\s*(Transcript chat|Chat)\s*(\.[A-Za-z0-9]{2,4})?\s*$", re.I)

_RX_ESTENSIONE = re.compile(r"\.[A-Za-z0-9]{2,4}\s*$")


def _secondi(hh: str, mm: str, ss: str) -> float:
    return int(hh) * 3600 + int(mm) * 60 + float(ss)


def leggi_chat(testo_file: str) -> list[S.Battuta] | None:
    ""


    fuori: list[S.Battuta] = []
    righe: list[str] = []
    tempi = False
    for grezza in testo_file.lstrip("﻿").splitlines():
        riga = grezza.strip()
        m = RX_TEMPO_CHAT.match(riga)
        if m:
            tempi = True
            if fuori:
                fuori[-1].testo = "\n".join(righe).strip()
            righe = []
            fuori.append(
                S.Battuta(
                    voce="", testo="", da_s=_secondi(*m.groups()[:3]), a_s=_secondi(*m.groups()[3:])
                )
            )
            continue
        if not fuori or (not righe and not riga):
            continue
        if not righe and not fuori[-1].voce:
            chi, sep, resto = grezza.partition(": ")
            if sep and chi.strip():
                fuori[-1].voce = chi.strip()
                righe.append(resto.rstrip())
                continue
        righe.append(grezza.rstrip())
    if not tempi:
        return None
    if fuori:
        fuori[-1].testo = "\n".join(righe).strip()
    return fuori


def titolo_chat(nome: str) -> tuple[str, str]:
    ""

    inizio, titolo = inizio_dal_nome(nome)
    titolo = _RX_CODA_CHAT.sub("", titolo)
    if not inizio:
        titolo = _RX_ESTENSIONE.sub("", titolo)
        titolo = _RX_CODA_CHAT.sub("", titolo)
    return inizio, titolo.rstrip(" -_–").strip()


def _nome_owner() -> str:
    ""

    try:
        import dati_propri

        return (dati_propri.carica("sb_plaud", "OWNER", "") or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def chat_da_leggere(righe: dict[str, dict], utili: dict[str, Any], radice: Path) -> list[dict]:
    ""







    di_owner = utili.get("chat") or {}

    def _di_owner(fid: str) -> str:
        rel = (di_owner.get(fid) or {}).get("rel") or ""
        p = f"{S.RELATIVI['gdrive']}/{rel}" if rel else ""
        return p if p and (radice / p).is_file() else ""

    fuori: list[dict] = []
    visti: set[str] = set()
    for r in sorted(righe.values(), key=lambda x: str(x.get("id") or "")):
        if r.get("tipo") != "chat" or not r.get("id"):
            continue
        fid = str(r["id"])
        percorso = str(r.get("percorso") or "")
        if not (percorso and (radice / percorso).is_file()):
            percorso = _di_owner(fid)
        di_owner_r = bool(r.get("di_owner"))
        fuori.append(
            {
                "id": fid,
                "nome": str(r.get("nome") or ""),
                "mime": str(r.get("mime") or ""),
                "creato": str(r.get("creato") or ""),
                "link": str(r.get("link") or ""),
                "casella": str(r.get("casella_owner") or "")
                if di_owner_r
                else str(r.get("proprietario") or "").lower(),
                "anche_da": [str(x).lower() for x in (r.get("scorciatoie_di") or []) if x],
                "di_altri": not di_owner_r,
                "percorso": percorso,
            }
        )
        visti.add(fid)
    for fid, v in sorted(di_owner.items()):
        if fid in visti:
            continue
        fuori.append(
            {
                "id": fid,
                "nome": str(v.get("nome") or ""),
                "mime": "",
                "creato": str(v.get("creato") or ""),
                "link": str(v.get("link") or ""),
                "casella": str(v.get("casella") or ""),
                "anche_da": [],
                "di_altri": False,
                "percorso": _di_owner(fid),
            }
        )
    return fuori




def _cattura_chat(v: dict, battute: list[S.Battuta], radice: Path, owner: str = "") -> S.Cattura:
    inizio, titolo = titolo_chat(v["nome"])
    inizio_da = "fonte" if inizio else ""
    if not inizio and (c := _iso_drive(v["creato"])):
        inizio, inizio_da = c, "metadati"
    di_altri = bool(v.get("di_altri"))
    owner = (owner or "").strip().lower()
    scrive_owner = bool(owner) and any((b.voce or "").strip().lower() == owner for b in battute)
    c = S.Cattura(
        id=S.id_cattura("gdrive", v["id"]),
        fonte="gdrive",
        canale=CANALE_CHAT,
        tipo="riunione_online",
        tipo_grado="letto_sicuro",
        inizio=inizio,
        inizio_da=inizio_da,
        titolo=titolo,
        audio="mai",
        testo_in=v["percorso"],
        tempi="solo_inizio",
        link_fuori=v["link"],
        stato_fonte=STATO_CHAT,
        impronta=S.impronta_file(radice / v["percorso"]),
    )
    return imposta(
        c,
        id_documento=v["id"],
        visto_da=list(dict.fromkeys(x for x in [v.get("casella"), *v.get("anche_da", [])] if x)),
        di_altri=di_altri,
        con_te="si" if (not di_altri or scrive_owner) else "no",
    )


def elenca(
    impronte_prima: dict[str, str] | None = None, *, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""



    r = radice or S.radice_dato()

    prima = {k: v for k, v in (impronte_prima or {}).items() if e_mia(k)}
    esito = S.Esito(fonte="gdrive", detail=f"{CANALE_VIDEO},{CANALE_CHAT}")
    try:
        utili = voci_drive(radice)
    except (OSError, ValueError) as e:
        esito.ok = False
        esito.errors.append(f"Drive index not read: {e!r}"[:300])
        yield esito
        return
    visti: set[str] = set()

    def _conta(c: S.Cattura) -> None:
        if c.id not in prima:
            esito.nuove += 1
        elif prima[c.id] == c.impronta:
            esito.uguali += 1
        else:
            esito.cambiate += 1
        esito.records += 1

    righe: dict[str, dict] = {}
    video: list[dict] | None = None
    if video is None:
        video = list(utili["meet"])
    doppie = copie(video)

    file = file_audio(r)
    ricevute = ricevute_audio(r)
    for v in video:
        if not v["id"]:
            esito.saltate.append(S.Saltata(chiave=v["nome"][:60], perche="without id"))
            continue
        if v["id"] in visti or v["id"] in doppie:
            esito.doppioni += 1
            continue
        visti.add(v["id"])
        c = _cattura(v, stato_audio(v["id"], r, file=file, ricevute=ricevute))
        _conta(c)
        yield c

    owner = _nome_owner()
    for v in chat_da_leggere(righe, utili, r):
        if v["id"] in visti:
            esito.doppioni += 1
            continue
        if not v["percorso"]:
            esito.saltate.append(S.Saltata(chiave=v["id"][:12], perche="chat with no file on the Mac"))
            continue
        try:
            battute = leggi_chat((r / v["percorso"]).read_text(encoding="utf-8", errors="replace"))
        except OSError as e:
            esito.saltate.append(
                S.Saltata(chiave=v["id"][:12], perche=f"chat not read: {type(e).__name__}")
            )
            continue
        if battute is None:
            esito.saltate.append(S.Saltata(chiave=v["id"][:12], perche="not a Meet chat"))
            continue
        visti.add(v["id"])
        c = _cattura_chat(v, battute, r, owner)
        _conta(c)
        yield c
    esito.sparite = len(set(prima) - {S.id_cattura("gdrive", i) for i in visti})
    yield esito


def _inizio_video(video_id: str, radice: Path) -> float | None:
    ""

    try:
        utili = voci_drive(radice)
    except (OSError, ValueError):
        return None
    v = next((x for x in utili["meet"] if x["id"] == video_id), None)
    if v is None:
        return None
    inizio, _ = inizio_dal_nome(v["nome"])
    inizio = inizio or _iso_drive(v["creato"])
    try:
        return dt.datetime.fromisoformat(inizio).timestamp() if inizio else None
    except ValueError:
        return None


def _testo_in_di(cattura_id: str, radice: Path, testo_in: str) -> str:
    ""


    if testo_in:
        return testo_in
    cid = S.cattura_di(cattura_id)
    if not e_mia(cid):
        return ""
    fid = cid.split(":", 1)[1]
    t = trascritta_dalla_zona(fid, radice)
    if t.is_file():
        return t.relative_to(radice).as_posix()
    return ""


def _battute_trascritte(d: dict) -> list[S.Battuta]:
    ""

    out: list[S.Battuta] = []
    for s in _segmenti(d):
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


def parole(
    cattura_id: str, *, radice: Path | None = None, testo_in: str = ""
) -> list[tuple[float, str, str]]:
    ""

    r = radice or S.radice_dato()
    t = _testo_in_di(cattura_id, r, testo_in)
    if not t or not t.endswith(".json"):
        return []
    d = _json_file(r / t)
    st = _inizio_video(S.cattura_di(cattura_id).split(":", 1)[-1], r)
    if not d or st is None:
        return []
    from audio import au_parlato

    return au_parlato.da_battute(
        (st + float(s.get("start") or 0), str(s.get("speaker") or ""), str(s.get("text") or ""))
        for s in _segmenti(d)
    )


def testo(cattura_id: str, *, radice: Path | None = None, testo_in: str = "") -> list[S.Battuta]:
    ""

    r = radice or S.radice_dato()
    t = _testo_in_di(cattura_id, r, testo_in)
    if not t:
        return []
    p = r / t
    if t.endswith(".json"):
        return _battute_trascritte(_json_file(p))
    try:
        return leggi_chat(p.read_text(encoding="utf-8", errors="replace")) or []
    except OSError:
        return []

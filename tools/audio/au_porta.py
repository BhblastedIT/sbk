""



































from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from audio import au_scheda as S
from audio.lettori import memo
from audio.lettori import testo as T


FORMATI_AUDIO = (
    ".m4a",

    ".qta",
    ".mp3",
    ".aac",
    ".wav",
    ".ogg",
    ".opus",
    ".webm",
    ".caf",
    ".aiff",
    ".aif",
    ".flac",
    ".mp4",
    ".mov",
    ".m4v",
)
FORMATI_TESTO = T.ESTENSIONI

ESITI = ("entrato", "gia_c_era", "formato", "non_trovato")

IN_ARRIVO_S = 10.0

FUTURO_TOLLERANZA_S = 120.0
_BLOCCO = 1 << 20

_RX_WHATSAPP = re.compile(r"-AUDIO-(\d{4})-(\d{2})-(\d{2})-(\d{2})-(\d{2})-(\d{2})")
_RX_TELEGRAM = re.compile(r"@(\d{2})-(\d{2})-(\d{4})_(\d{2})-(\d{2})-(\d{2})")


_RX_DATA_ORA = re.compile(
    r"(\d{4})-(\d{2})-(\d{2})(?:[ _T]| at )(\d{2})[_.:-](\d{2})[_.:-](\d{2})", re.IGNORECASE
)
_RX_COMPATTA = re.compile(r"(?<!\d)(\d{4})(\d{2})(\d{2})[_-](\d{2})(\d{2})(\d{2})(?!\d)")
_RX_SONY = re.compile(r"^(\d{2})(\d{2})(\d{2})_(\d{2})(\d{2})(?:_\d+)?$")

_RX_ANDROID_WA = re.compile(r"(?<![A-Za-z])(?:PTT|AUD)-(\d{4})(\d{2})(\d{2})-WA\d+", re.IGNORECASE)





def _registro(radice: Path) -> Path:
    return S.percorso("porta_ingressi", radice)


def righe(radice: Path | None = None) -> list[dict]:
    ""
    f = _registro(radice or S.radice_dato())
    if not f.is_file():
        return []
    out = []
    for r in f.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(r)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("id"):
            out.append(d)
    return out


def stato_ingressi(radice: Path | None = None) -> dict[str, dict]:
    ""

    out: dict[str, dict] = {}
    for r in righe(radice):
        if r.get("esito") == "entrato" and r["id"] not in out:
            out[r["id"]] = dict(r)
        elif r.get("esito") == "aggiornato" and r["id"] in out:
            out[r["id"]].update({k: v for k, v in r.items() if k not in ("id", "esito", "quando")})
    return out


def misura_registro(radice: Path | None = None) -> int:
    ""



    try:
        return _registro(radice or S.radice_dato()).stat().st_size
    except OSError:
        return 0


def scrivi_riga(riga: dict, radice: Path | None = None) -> bool:
    ""
    f = _registro(radice or S.radice_dato())
    f.parent.mkdir(parents=True, exist_ok=True)
    testo_riga = json.dumps(riga, ensure_ascii=False, sort_keys=False)
    with open(f, "a", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            fh.write(testo_riga + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)
    return testo_riga in f.read_text(encoding="utf-8").splitlines()


def aggiorna(cattura_id: str, campi: dict, radice: Path | None = None) -> bool:
    ""
    riga = {"id": cattura_id, "esito": "aggiornato", "quando": _adesso(), **campi}
    return scrivi_riga(riga, radice)





def _adesso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def impronta_audio(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while b := fh.read(_BLOCCO):
            h.update(b)
    return h.hexdigest()


def impronta_testo(p: Path) -> str:
    return hashlib.sha256(
        T.testo_normalizzato(p.read_text(encoding="utf-8-sig", errors="replace")).encode("utf-8")
    ).hexdigest()


def durata_audio(p: Path) -> float | None:
    ""
    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    try:
        r = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                str(p),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return round(float((r.stdout or "").strip()), 1)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def leggi_nome(nome: str) -> tuple[str, bool]:
    ""








    ora = True
    if m := _RX_WHATSAPP.search(nome):
        g = [int(x) for x in m.groups()]
    elif m := _RX_TELEGRAM.search(nome):
        d, mo, y, hh, mi, ss = (int(x) for x in m.groups())
        g = [y, mo, d, hh, mi, ss]
    elif m := _RX_DATA_ORA.search(nome):
        g = [int(x) for x in m.groups()]
    elif m := _RX_ANDROID_WA.search(nome):
        g = [int(x) for x in m.groups()] + [0, 0, 0]
        ora = False
    elif m := _RX_COMPATTA.search(nome):
        g = [int(x) for x in m.groups()]
    elif m := _RX_SONY.match(nome):
        y, mo, d, hh, mi = (int(x) for x in m.groups())
        g = [2000 + y, mo, d, hh, mi, 0]
    else:
        return "", False
    try:
        return dt.datetime(*g).astimezone().isoformat(), ora
    except ValueError:
        return "", False


def data_dal_nome(nome: str) -> str:
    ""
    return leggi_nome(nome)[0]




_RX_VOCALE_WA = (
    _RX_WHATSAPP,
    re.compile(r"^WhatsApp Audio \d{4}-\d{2}-\d{2} at ", re.IGNORECASE),
    re.compile(r"(?<![A-Za-z])PTT-\d{8}-WA\d+", re.IGNORECASE),
)


def vocale_whatsapp(nome: str) -> bool:
    ""

    return any(rx.search(nome) for rx in _RX_VOCALE_WA)


def _gemello(p: Path) -> dict:
    ""
    g = p.with_name(p.stem + ".json")
    if g == p or not g.is_file():
        return {}
    try:
        d = json.loads(g.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _iso(s: Any) -> str:
    try:
        d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return ""
    return (d if d.tzinfo else d.astimezone()).isoformat()


def nel_futuro(iso: str, *, adesso: dt.datetime | None = None) -> bool:
    ""
    try:
        d = dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    d = d if d.tzinfo else d.astimezone()
    ora = adesso or dt.datetime.now().astimezone()
    return (d - ora).total_seconds() > FUTURO_TOLLERANZA_S


def data_del_file(p: Path, audio: bool, gemello: dict | None = None) -> tuple[str, str]:
    ""


    if gemello and (g := _iso(gemello.get("inizio"))) and not nel_futuro(g):
        return g, "a_mano"
    if audio and (ct := memo.creation_time(p)) and not nel_futuro(ct):
        return ct, "metadati"
    if (dn := data_dal_nome(p.stem)) and not nel_futuro(dn):
        return dn, "nome_file"
    try:
        return dt.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat(
            timespec="seconds"
        ), "data_file"
    except OSError:
        return "", ""





def _relativo(p: Path, radice: Path) -> str:
    try:
        return p.resolve().relative_to(radice.resolve()).as_posix()
    except ValueError:
        return ""


def _uno(p: Path, radice: Path, gia: dict[str, dict]) -> dict:
    ""
    nome = p.name
    if not p.is_file() or p.name.endswith(".icloud"):
        return {"id": "", "esito": "non_trovato", "nome_origine": nome}
    est = p.suffix.lower()
    if est not in FORMATI_AUDIO and est not in FORMATI_TESTO:
        return {"id": "", "esito": "formato", "nome_origine": nome}
    audio = est in FORMATI_AUDIO
    try:
        h = impronta_audio(p) if audio else impronta_testo(p)
    except OSError:
        return {"id": "", "esito": "non_trovato", "nome_origine": nome}
    cid = S.id_cattura("porta", h)
    canale = "file" if audio else "testo"
    origine = _relativo(p, S.percorso("porta_da_portare", radice))
    base = {
        "id": cid,
        "impronta": f"sha256:{h}",
        "nome_origine": nome,
        "origine": origine,
        "origine_impronta": S.impronta_file(p),
        "arrivato": _adesso(),
        "canale": canale,
    }
    if cid in gia:
        prima = gia[cid]
        scrivi_riga({**base, "esito": "gia_c_era", "copia": ""}, radice)
        return {
            "id": cid,
            "esito": "gia_c_era",
            "nome_origine": nome,
            "prima": prima.get("arrivato", ""),
            "inizio": prima.get("inizio", ""),
            "trascrizione": prima.get("trascrizione", ""),
        }
    cartella = S.percorso("porta_file", radice)
    cartella.mkdir(parents=True, exist_ok=True)
    copia = cartella / f"{h}{est}"
    if not (copia.is_file() and copia.stat().st_size == p.stat().st_size):
        tmp = copia.with_name(copia.name + ".copia")
        shutil.copyfile(p, tmp)
        os.replace(tmp, copia)
    gemello = _gemello(p)
    inizio, inizio_da = data_del_file(p, audio, gemello)
    letto = None if audio else T.leggi(copia)
    riga = {
        **base,
        "esito": "entrato",
        "copia": copia.relative_to(radice).as_posix(),
        "inizio": inizio,
        "inizio_da": inizio_da,
        "durata_s": durata_audio(copia) if audio else (letto or {}).get("durata_s"),
        "titolo": str(gemello.get("titolo") or p.stem),
        "trascrizione": "da_fare" if audio else "non_serve",
        "testo_in": "" if audio else copia.relative_to(radice).as_posix(),
        "lingua": str(gemello.get("lingua") or ""),
        "dimensione": copia.stat().st_size,
    }
    for k in ("tipo", "presenti", "strumento"):
        if gemello.get(k):
            riga[k] = gemello[k]
    if inizio_da == "nome_file" and not leggi_nome(p.stem)[1]:

        riga["ora_dal_nome"] = False
    registrata = scrivi_riga(riga, radice)
    gia[cid] = riga
    return {
        "id": cid,
        "esito": "entrato",
        "nome_origine": nome,
        "inizio": inizio,
        "inizio_da": inizio_da,
        "trascrizione": riga["trascrizione"],
        "registrata": registrata,
    }


def aggiungi(percorsi: list[str | Path], *, radice: Path | None = None) -> list[dict]:
    ""

    r = radice or S.radice_dato()
    gia = stato_ingressi(r)
    return [_uno(Path(x).expanduser(), r, gia) for x in percorsi]


def _in_cartella(radice: Path) -> tuple[list[Path], int, int]:
    ""
    cart = S.percorso("porta_da_portare", radice)
    if not cart.is_dir():
        return [], 0, 0
    portati = {
        (x.get("origine"), x.get("origine_impronta")) for x in righe(radice) if x.get("origine")
    }
    pronti: list[Path] = []
    in_arrivo = formato = 0
    adesso = time.time()
    for p in sorted(cart.iterdir()):
        if not p.is_file() or p.name.startswith(".") or p.name.endswith(".icloud"):
            continue
        est = p.suffix.lower()
        if est == ".json" and any(
            p.with_suffix(e).is_file() for e in (*FORMATI_AUDIO, *FORMATI_TESTO)
        ):
            continue
        if (p.name, S.impronta_file(p)) in portati:
            continue
        if est not in FORMATI_AUDIO and est not in FORMATI_TESTO:
            formato += 1
            continue
        try:
            if adesso - p.stat().st_mtime < IN_ARRIVO_S:
                in_arrivo += 1
                continue
        except OSError:
            continue
        pronti.append(p)
    return pronti, in_arrivo, formato


def da_portare(radice: Path | None = None) -> dict:
    ""

    pronti, in_arrivo, formato = _in_cartella(radice or S.radice_dato())
    return {
        "n": len(pronti),
        "quanti": len(pronti),
        "file": [p.name for p in pronti],
        "in_arrivo": in_arrivo,
        "formato": formato,
    }


def porta_dentro(radice: Path | None = None) -> list[dict]:
    ""
    r = radice or S.radice_dato()
    pronti, _, _ = _in_cartella(r)
    return aggiungi(pronti, radice=r)


def completa(cattura_id: str, *, inizio: str, radice: Path | None = None) -> dict:
    ""


    r = radice or S.radice_dato()
    if cattura_id not in stato_ingressi(r):
        return {"ok": False, "errore": "non_trovato"}
    quando = _iso(inizio)
    if not quando:
        return {"ok": False, "errore": "data"}
    if nel_futuro(quando):
        return {"ok": False, "errore": "data", "perche": "futuro"}
    registrata = aggiorna(cattura_id, {"inizio": quando, "inizio_da": "a_mano"}, r)
    return {"ok": True, "registrata": registrata, "inizio": quando}

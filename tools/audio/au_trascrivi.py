#!/usr/bin/env python3
""

























































from __future__ import annotations

import datetime as dt
import fcntl
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)

from audio import au_porta  # noqa: E402
from audio import au_scheda as S  # noqa: E402
from sb_lingua import F  # noqa: E402



PEZZO_S = float(os.environ.get("SB_AUDIO_PEZZO_S") or 600)

PEZZO_MINIMO_S = 60.0

INTERVALLO_S = float(os.environ.get("SB_AUDIO_INTERVALLO_S") or 600)
TENTATIVI = 7
STATI = ("da_fare", "in_coda", "in_corso", "rimandata", "pronta", "non_riuscita", "non_serve")

TAGLIO_TIMEOUT_S = 300

LAVORO = ".lavoro"
STATO = "stato.json"
FATTO = "fatto.json"

FONTI_CHIAMATA = ("attio", "gdrive")
CANALE_MEET = "registrazione_meet"

CHIAVE_CHIAMATA = re.compile(r"[A-Za-z0-9_-]+")


def ricetta_percorso(radice: Path | None = None) -> Path:
    ""

    for k in ("SB_AUDIO_TRASCRIVI", "SB_ATTIVITA_TRASCRIVI"):
        if os.environ.get(k):
            return Path(os.environ[k])
    r = radice or S.radice_dato()

    return r / "audio" / "trascrivi-audio.py"


def carica_ricetta(radice: Path | None = None) -> Any:
    ""
    f = ricetta_percorso(radice)
    spec = importlib.util.spec_from_file_location("trascrivi_audio_zona", f)
    if spec is None or spec.loader is None or not f.is_file():
        raise FileNotFoundError(str(f))
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
    except SystemExit as e:
        raise FileNotFoundError(str(e)) from None
    return m





def pezzi(durata_s: float | None, lungo: float = PEZZO_S) -> list[tuple[float, float | None]]:
    ""
    if not durata_s or durata_s <= lungo + PEZZO_MINIMO_S:
        return [(0.0, None)]
    n = math.ceil(durata_s / lungo)
    out = [(i * lungo, min(lungo, durata_s - i * lungo)) for i in range(n)]
    if len(out) > 1 and (out[-1][1] or 0) < PEZZO_MINIMO_S:
        ultimo = out.pop()
        da, lung = out[-1]
        out[-1] = (da, (lung or 0) + (ultimo[1] or 0))
    return out


def battute_whisper(cartella: Path) -> list[S.Battuta]:
    ""
    f = cartella / "trascrizione.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        d = {}
    out = []
    for s in d.get("transcription") or [] if isinstance(d, dict) else []:
        o = s.get("offsets") or {}
        t = str(s.get("text") or "").strip()
        if t and "from" in o:
            out.append(
                S.Battuta(
                    voce="", testo=t, da_s=o["from"] / 1000, a_s=o.get("to", o["from"]) / 1000
                )
            )
    if not out and (cartella / "trascrizione.txt").is_file():
        t = " ".join((cartella / "trascrizione.txt").read_text(errors="replace").split())
        if t:
            out.append(S.Battuta(voce="", testo=t, da_s=0.0))
    return out


def ricomponi(per_pezzo: list[tuple[float, list[S.Battuta]]]) -> list[S.Battuta]:
    ""
    out = []
    for scarto, battute in per_pezzo:
        for b in battute:
            out.append(
                S.Battuta(
                    voce=b.voce,
                    testo=b.testo,
                    da_s=None if b.da_s is None else round(scarto + b.da_s, 2),
                    a_s=None if b.a_s is None else round(scarto + b.a_s, 2),
                )
            )
    return out


def _hms(s: float | None) -> str:
    ""
    ms = round(max(0.0, s or 0.0) * 1000)
    return f"{ms // 3_600_000:02d}:{ms // 60_000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def forma_memo(
    battute: list[S.Battuta],
    *,
    file: str,
    slug: str,
    durata: float | None,
    lingua: str,
    modello: str,
    pezzi: int,
) -> dict:
    ""


    if not durata:
        durata = max((b.a_s or b.da_s or 0.0 for b in battute), default=0.0)
    segmenti = [
        {
            "start": _hms(b.da_s),
            "end": _hms(b.a_s if b.a_s is not None else b.da_s),
            "text": b.testo,
        }
        for b in battute
    ]
    return {
        "filename": file,
        "slug": slug,
        "duration_seconds": durata,
        "duration_minutes": round(durata / 60, 1),
        "segments": segmenti,
        "raw_transcript": "\n".join(b.testo for b in battute),
        "lingua": lingua,
        "modello": modello,
        "pezzi": pezzi,
        "da": "au_trascrivi",
    }


def forma_chiamata(
    battute: list[S.Battuta], *, durata: float | None, lingua: str, modello: str, pezzi: int
) -> dict:
    ""


    return {
        "segments": [
            {
                "speaker": "",
                "text": b.testo,
                "start": b.da_s,
                "end": b.a_s if b.a_s is not None else b.da_s,
            }
            for b in battute
        ],
        "raw_transcript": "\n".join(b.testo for b in battute),
        "lingua": lingua,
        "modello": modello,
        "pezzi": pezzi,
        "durata_s": durata,
        "da": "au_trascrivi",
    }


def _riletta_chiamata(f: Path) -> bool:
    ""
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and bool(d.get("segments"))


def _riletta(f: Path) -> bool:
    ""
    try:
        return isinstance(json.loads(f.read_text(encoding="utf-8")).get("segments"), list)
    except (OSError, ValueError, AttributeError):
        return False


def taglia(audio: Path, cartella: Path, da: float, lungo: float | None) -> Path:
    ""
    if lungo is None and da == 0:
        return audio
    cartella.mkdir(parents=True, exist_ok=True)
    fuori = cartella / "taglio.wav"
    if fuori.is_file() and fuori.stat().st_size >= 1000:
        return fuori

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    cmd = [ffmpeg, "-y", "-v", "error", "-ss", f"{da:.3f}"]
    if lungo is not None:
        cmd += ["-t", f"{lungo:.3f}"]
    cmd += ["-i", str(audio), "-vn", "-ac", "1", "-ar", "16000", str(fuori)]
    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=TAGLIO_TIMEOUT_S,
        preexec_fn=lambda: os.nice(10),
    )
    if r.returncode != 0 or not fuori.is_file():
        raise RuntimeError((r.stderr or "ffmpeg did not cut the piece").strip()[-300:])
    return fuori





def _impronta(cattura_id: str) -> str:
    fonte, _, h = cattura_id.partition(":")
    if fonte != "porta" or not h or not all(c in "0123456789abcdef" for c in h):
        raise ValueError(f"not an added file: {cattura_id!r}")
    return h


def e_memo(cattura_id: str) -> bool:
    ""
    return cattura_id.partition(":")[0] == "voicememos"


def _slug_memo(cattura_id: str) -> str:
    from audio.lettori import memo

    fonte, _, slug = cattura_id.partition(":")
    if fonte != "voicememos" or not slug or slug != memo.slugify(slug):
        raise ValueError(f"not a memo: {cattura_id!r}")
    return slug


def e_chiamata(cattura_id: str) -> bool:
    ""
    return S.fonte_di(cattura_id) in FONTI_CHIAMATA


def chiave_chiamata(cattura_id: str) -> tuple[str, str]:
    ""


    prefisso, _, chiave = cattura_id.partition(":")
    fonte = S.fonte_di(cattura_id)
    if fonte not in FONTI_CHIAMATA or not CHIAVE_CHIAMATA.fullmatch(chiave or ""):
        raise ValueError(f"not a call: {cattura_id!r}")
    if fonte == "gdrive":
        return CANALE_MEET, chiave
    return S.cartella_canale(prefisso), chiave


def trascritta(cattura_id: str, radice: Path | None = None) -> Path:
    ""
    canale, chiave = chiave_chiamata(cattura_id)
    return S.percorso("zona_trascritte", radice or S.radice_dato()) / canale / f"{chiave}.json"


def audio_chiamata(cattura_id: str, radice: Path | None = None) -> tuple[Path, float | None] | None:
    ""


    r = radice or S.radice_dato()
    try:
        if S.fonte_di(cattura_id) == "attio":
            from audio.lettori import attio as lettore
        else:
            from audio.lettori import meet as lettore
    except ImportError:
        return None
    dai = getattr(lettore, "audio_di", None)
    if dai is None:
        return None
    try:
        trovato = dai(cattura_id, radice=r)

    except Exception:  # noqa: BLE001
        return None
    if not trovato or not Path(trovato[0]).is_file():
        return None
    return Path(trovato[0]), trovato[1]


def testo_della_fonte(cattura_id: str, radice: Path | None = None) -> bool:
    ""

    if S.fonte_di(cattura_id) != "attio":
        return False
    from audio.lettori import attio

    spazio, rid = chiave_chiamata(cattura_id)
    r = radice or S.radice_dato()
    try:
        riga = next(
            (x for x in attio.registrazioni(spazio, r) if str(x.get("recording_id")) == rid), None
        )

    except Exception:  # noqa: BLE001
        return False
    nome = str((riga or {}).get("file") or "")
    if not nome:
        return False
    d = attio._json(r / S.cartella_canale(spazio) / attio.TRASCRIZIONI / nome, {})
    return bool(attio._segmenti(d))


def cartella_lavoro(cattura_id: str, radice: Path | None = None) -> Path:
    ""

    r = radice or S.radice_dato()
    if e_memo(cattura_id):
        return S.percorso("memo_lavoro", r) / f"{_slug_memo(cattura_id)}{LAVORO}"
    if e_chiamata(cattura_id):
        canale, chiave = chiave_chiamata(cattura_id)
        return S.percorso("zona_trascrivi", r) / canale / f"{chiave}{LAVORO}"
    return S.percorso("porta_file", r) / f"{_impronta(cattura_id)}{LAVORO}"


def trascrizione_memo(cattura_id: str, radice: Path | None = None) -> Path:
    ""

    return (
        S.percorso("voicememos_trascrizioni", radice or S.radice_dato())
        / f"{_slug_memo(cattura_id)}.json"
    )


def _adesso() -> dt.datetime:
    return dt.datetime.now().astimezone()


def _scrivi_json(f: Path, d: Any) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, f)


def _segna(lavoro: Path, **campi: Any) -> dict:
    campi.setdefault("pid", os.getpid())
    campi["quando"] = _adesso().isoformat(timespec="seconds")
    _scrivi_json(lavoro / STATO, campi)
    return campi


def _vivo(pid: Any) -> bool:
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError, TypeError):
        return False
    return True


def stato(cattura_id: str, *, radice: Path | None = None) -> dict:
    ""

    r = radice or S.radice_dato()
    if e_memo(cattura_id):
        try:
            if trascrizione_memo(cattura_id, r).is_file():
                return {"stato": "pronta"}
        except ValueError:
            return {"stato": "da_fare", "errore": "non_trovato"}
        return _stato_lavoro(cattura_id, r)
    if e_chiamata(cattura_id):


        try:
            if _riletta_chiamata(trascritta(cattura_id, r)):
                return {"stato": "pronta"}
        except ValueError:
            return {"stato": "da_fare", "errore": "non_trovato"}
        return _stato_lavoro(cattura_id, r)
    riga = au_porta.stato_ingressi(r).get(cattura_id)
    if riga is None:
        return {"stato": "da_fare", "errore": "non_trovato"}
    if (riga.get("canale") or "file") == "testo" or riga.get("trascrizione") == "non_serve":
        return {"stato": "non_serve"}
    if riga.get("trascrizione") == "pronta":
        return {"stato": "pronta", "lingua": riga.get("lingua", "")}
    return _stato_lavoro(cattura_id, r)


def _stato_lavoro(cattura_id: str, r: Path) -> dict:
    ""
    try:
        d = json.loads((cartella_lavoro(cattura_id, r) / STATO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"stato": "da_fare"}
    if d.get("stato") in ("in_coda", "in_corso", "rimandata") and not _vivo(d.get("pid")):

        return {**d, "stato": "da_fare", "interrotta": True}
    return d


def _whisper_libero(m: Any) -> bool | None:
    ""
    f = getattr(getattr(m, "sc", None), "LUCCHETTO_WHISPER", None)
    if not f:
        return None
    try:
        with open(f, "a") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            fcntl.flock(fh, fcntl.LOCK_UN)
            return True
    except OSError:
        return None





def trascrivi(
    cattura_id: str,
    *,
    radice: Path | None = None,
    ricetta: Any = None,
    lungo: float = PEZZO_S,
    intervallo_s: float = INTERVALLO_S,
    tentativi: int = TENTATIVI,
    taglia_pezzo: Callable[[Path, Path, float, float | None], Path] = taglia,
) -> dict:
    ""



    r = radice or S.radice_dato()
    memo_vocale = e_memo(cattura_id)
    chiamata = e_chiamata(cattura_id)
    try:
        lavoro = cartella_lavoro(cattura_id, r)
    except ValueError:
        return {"stato": "non_riuscita", "motivo": "non_trovato"}
    if chiamata:

        if _riletta_chiamata(trascritta(cattura_id, r)):
            return {"stato": "pronta", "gia": True}
        if testo_della_fonte(cattura_id, r):
            return {"stato": "non_serve"}
        trovato = audio_chiamata(cattura_id, r)
        if trovato is None:
            return _segna(lavoro, stato="non_riuscita", motivo="audio_mancante")
        copia, durata_nota = trovato
        riga = {"lingua": "", "durata_s": durata_nota}
    elif memo_vocale:

        from audio.lettori import memo

        if trascrizione_memo(cattura_id, r).is_file():
            return {"stato": "pronta", "gia": True}
        trovato = memo.audio_di(cattura_id, radice=r)
        if trovato is None:
            return _segna(lavoro, stato="non_riuscita", motivo="copia_mancante")
        copia, durata_nota = trovato
        riga: dict = {"lingua": "", "durata_s": durata_nota}
    else:
        riga = au_porta.stato_ingressi(r).get(cattura_id)
        if riga is None:
            return {"stato": "non_riuscita", "motivo": "non_trovato"}
        if (riga.get("canale") or "file") == "testo":
            return {"stato": "non_serve"}
        if riga.get("trascrizione") == "pronta":
            return {"stato": "pronta", "gia": True}
        copia = r / str(riga.get("copia") or "")
        if not riga.get("copia") or not copia.is_file():
            return _segna(lavoro, stato="non_riuscita", motivo="copia_mancante")
    lavoro.mkdir(parents=True, exist_ok=True)
    with open(lavoro / ".lucchetto", "w") as chiave:
        try:
            fcntl.flock(chiave, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"stato": "in_corso", "gia": True}
        try:
            m = ricetta if ricetta is not None else carica_ricetta(r)

        except Exception as e:  # noqa: BLE001
            return _segna(lavoro, stato="non_riuscita", motivo="ricetta", dettaglio=repr(e)[:300])
        lingua = str(riga.get("lingua") or "") or "auto"

        if hasattr(m, "LINGUA_OWNER"):
            m.LINGUA_OWNER = lingua
        durata = riga.get("durata_s")
        if not durata:
            try:
                durata = m.durata(copia)

            except Exception:  # noqa: BLE001
                durata = None
        piano = pezzi(durata, lungo)
        per_pezzo: list[tuple[float, list[S.Battuta]]] = []
        lingue: list[str] = []
        modelli: list[str] = []
        for i, (da, lung) in enumerate(piano, start=1):
            pd = lavoro / f"pezzo-{i:03d}"
            fatto = pd / FATTO
            if fatto.is_file():
                d = json.loads(fatto.read_text(encoding="utf-8"))
                per_pezzo.append((da, [S.da_dict(S.Battuta, b) for b in d.get("battute") or []]))
                lingue.append(d.get("lingua") or "")
                modelli.append(d.get("modello") or "")
                continue
            try:
                taglio = taglia_pezzo(copia, pd, da, lung)
            except Exception as e:  # noqa: BLE001
                return _segna(
                    lavoro,
                    stato="non_riuscita",
                    motivo="taglio",
                    dettaglio=str(e)[:300],
                    pezzo=i,
                    pezzi=len(piano),
                )
            esito: dict = {}
            for tentativo in range(1, tentativi + 1):
                libero = _whisper_libero(m)
                _segna(
                    lavoro,
                    stato="in_coda" if libero is False else "in_corso",
                    pezzo=i,
                    pezzi=len(piano),
                    tentativo=tentativo,
                )
                pd.mkdir(parents=True, exist_ok=True)
                wav, err = m.wav_di(taglio, pd)
                if not wav:
                    return _segna(
                        lavoro,
                        stato="non_riuscita",
                        motivo="audio",
                        dettaglio=str(err)[:300],
                        pezzo=i,
                        pezzi=len(piano),
                    )
                try:
                    esito = m.whisper(wav, pd, intervallo_s)
                except Exception as e:  # noqa: BLE001
                    esito = {"esito": f"errore {e!r}"}
                e = str((esito or {}).get("esito") or "")
                if e == "ok":
                    break
                if "oltre il tempo" in e:

                    return _segna(
                        lavoro,
                        stato="non_riuscita",
                        motivo="pezzo_lungo",
                        dettaglio=e[:300],
                        pezzo=i,
                        pezzi=len(piano),
                    )
                if e.startswith("rimandata") or (esito or {}).get("riprova"):
                    if tentativo == tentativi:
                        break
                    quando = _adesso() + dt.timedelta(seconds=intervallo_s)
                    _segna(
                        lavoro,
                        stato="in_coda" if "whisper al lavoro" in e else "rimandata",
                        pezzo=i,
                        pezzi=len(piano),
                        tentativo=tentativo,
                        riprova_alle=quando.isoformat(timespec="minutes"),
                        dettaglio=e[:200],
                    )


                    if not e.startswith("rimandata"):
                        time.sleep(intervallo_s)
                    continue
                return _segna(
                    lavoro,
                    stato="non_riuscita",
                    motivo="whisper",
                    dettaglio=e[:300],
                    pezzo=i,
                    pezzi=len(piano),
                )
            if str(esito.get("esito") or "") != "ok":
                return _segna(
                    lavoro,
                    stato="non_riuscita",
                    motivo="memoria",
                    dettaglio=str(esito.get("esito") or "")[:300],
                    pezzo=i,
                    pezzi=len(piano),
                )
            battute = battute_whisper(pd)
            _scrivi_json(
                fatto,
                {
                    "battute": [S.a_dict(b) for b in battute],
                    "lingua": esito.get("lingua") or "",
                    "modello": esito.get("modello") or "",
                    "secondi": esito.get("secondi"),
                    "picco_mb": esito.get("picco_mb"),
                    "da_s": da,
                    "durata_s": lung,
                },
            )
            per_pezzo.append((da, battute))
            lingue.append(esito.get("lingua") or "")
            modelli.append(esito.get("modello") or "")
        battute = ricomponi(per_pezzo)
        lingua_vista = max(set(x for x in lingue if x), key=lingue.count, default="") or (
            lingua if lingua != "auto" else ""
        )
        if chiamata:
            uscita = trascritta(cattura_id, r)
            _scrivi_json(
                uscita,
                forma_chiamata(
                    battute,
                    durata=durata,
                    lingua=lingua_vista,
                    modello=",".join(sorted(set(x for x in modelli if x))),
                    pezzi=len(piano),
                ),
            )
            return _segna(
                lavoro,
                stato="pronta",
                pezzi=len(piano),
                lingua=lingua_vista,
                registrata=_riletta_chiamata(uscita),
            )
        if memo_vocale:
            uscita = trascrizione_memo(cattura_id, r)
            _scrivi_json(
                uscita,
                forma_memo(
                    battute,
                    file=memo.nome_leggibile(cattura_id, copia, radice=r),
                    slug=_slug_memo(cattura_id),
                    durata=durata,
                    lingua=lingua_vista,
                    modello=",".join(sorted(set(x for x in modelli if x))),
                    pezzi=len(piano),
                ),
            )
            return _segna(
                lavoro,
                stato="pronta",
                pezzi=len(piano),
                lingua=lingua_vista,
                registrata=_riletta(uscita),
            )
        uscita = S.percorso("porta_file", r) / f"{_impronta(cattura_id)}.json"
        _scrivi_json(
            uscita,
            {
                "battute": [S.a_dict(b) for b in battute],
                "lingua": lingua_vista,
                "pezzi": len(piano),
                "modello": ",".join(sorted(set(x for x in modelli if x))),
            },
        )
        registrata = au_porta.aggiorna(
            cattura_id,
            {
                "trascrizione": "pronta",
                "testo_in": uscita.relative_to(r).as_posix(),
                "lingua": lingua_vista,
            },
            r,
        )
        return _segna(
            lavoro, stato="pronta", pezzi=len(piano), lingua=lingua_vista, registrata=registrata
        )


def lancia(cattura_id: str, *, radice: Path | None = None) -> int:
    ""

    r = radice or S.radice_dato()
    s = stato(cattura_id, radice=r)
    if s.get("stato") in ("pronta", "non_serve") or s.get("errore"):
        return 0
    if s.get("stato") in ("in_coda", "in_corso", "rimandata") and _vivo(s.get("pid")):
        return int(s["pid"])
    lavoro = cartella_lavoro(cattura_id, r)
    lavoro.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "SBK_DATA": str(r)}
    with open(lavoro / "lavoro.log", "a") as log:
        p = subprocess.Popen(
            [sys.executable, "-B", str(Path(__file__).resolve()), cattura_id],
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            cwd=str(Path(__file__).resolve().parents[2]),
            env=env,
        )
    _segna(lavoro, stato="in_coda", pid=p.pid)
    return p.pid


def stati(*, radice: Path | None = None) -> dict[str, dict]:
    ""




    r = radice or S.radice_dato()
    out: dict[str, dict] = {}
    for cid, riga in au_porta.stato_ingressi(r).items():
        if (riga.get("canale") or "file") == "testo" or riga.get("trascrizione") == "non_serve":
            continue
        if riga.get("trascrizione") == "pronta":
            out[cid] = {"stato": "pronta", "lingua": riga.get("lingua", "")}
            continue
        try:
            d = json.loads((cartella_lavoro(cid, r) / STATO).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            out[cid] = {"stato": "da_fare"}
            continue
        if d.get("stato") in ("in_coda", "in_corso", "rimandata") and not _vivo(d.get("pid")):
            d = {**d, "stato": "da_fare", "interrotta": True}
        out[cid] = d
    return out


def lancia_indice(*, radice: Path | None = None, gesto: str = "trascrizione") -> int:
    ""




    r = radice or S.radice_dato()
    cartella = S.percorso("indice_dir", r)
    try:
        cartella.mkdir(parents=True, exist_ok=True)
        with open(cartella / "ultimo-giro.txt", "w") as log:
            p = subprocess.Popen(
                [sys.executable, "-B", str(Path(__file__).resolve().parent / "au-indice.py")],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
                cwd=str(Path(__file__).resolve().parents[2]),
                env={**os.environ, "SBK_DATA": str(r)},
            )
        _scrivi_json(
            S.percorso("indice_ultimo_lancio", r),
            {
                "quando": _adesso().isoformat(timespec="seconds"),
                "pid": p.pid,
                "gesto": gesto,
                "modo": "staccato",
            },
        )
    except OSError:
        return 0
    return p.pid


def main(argv: list[str], *, dopo_pronta: Callable[[], int] | None = None) -> int:
    if len(argv) == 2 and argv[0] == "--stato":
        print(json.dumps(stato(argv[1]), ensure_ascii=False))
        return 0
    if len(argv) != 1 or argv[0].startswith("-"):
        print(
            F(
                (__doc__ or "").partition("## Come si lancia")[2].strip(),
                "The Transcribe action does not wait: `lancia(cattura_id)` starts this file as a detached process "
                "(like Activities) and returns the pid; the engine reads `stato(cattura_id)`. From the terminal:\n\n"
                "    .venv/bin/python -B tools/audio/au_trascrivi.py <cattura_id>          transcribes (waits for "
                "its turn)\n"
                "    .venv/bin/python -B tools/audio/au_trascrivi.py --stato <cattura_id>  the status, as JSON\n\n"
                "Voices are not separated: whisper writes everybody's text in a row.",
            ),
            file=sys.stderr,
        )
        return 2
    esito = trascrivi(argv[0])
    if esito.get("stato") == "pronta" and not esito.get("gia"):

        esito["giro_indice"] = (dopo_pronta or lancia_indice)()
    print(json.dumps(esito, ensure_ascii=False))
    return 0 if esito.get("stato") in ("pronta", "non_serve") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

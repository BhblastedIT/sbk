""

















































from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from audio import au_parlato
from audio import au_scheda as S

DICHIARA: dict[str, Any] = {
    "fonte": "voicememos",
    "canali": ["voicememos"],
    "sa_dare": {
        "inizio": True,
        "durata": True,
        "audio": "sul_mac",
        "testo": True,
        "tempi": "inizio_e_fine",
        "voci_separate": False,
        "nomi": "nessuno",
        "presenti": False,
        "riassunto": False,
        "link_fuori": False,
        "lingua": False,
    },
    "legge": [
        "voice-memos/*.m4a",
        "voice-memos/*.qta",
        "voice-memos/transcripts/*.json",
        "voice-memos/sistema/elenco.json",
        "voice-memos/sistema/*.m4a",
        "voice-memos/sistema/*.qta",
    ],
    "pesante": False,
}


ESTENSIONI = (".m4a", ".qta")
TRASCRIZIONI = "transcripts"

PREFISSO_SISTEMA = "sistema-"

D56_CON_TITOLO_S = 1.0


D68_FINESTRA_S = 0.45


D68_SECONDI = 60
D68_HZ = 8000
D68_SOGLIA = 0.9
_RX_ID_SISTEMA = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{7,63}$")
_RX_TEMPO = re.compile(r"^(\d+):(\d{2}):(\d{2}(?:\.\d+)?)$")

_SLUGIFY = None


def slugify(nome: str) -> str:
    ""

    global _SLUGIFY
    if _SLUGIFY is None:
        f = Path(__file__).resolve().parents[2] / "voice-memos" / "vm_nomi.py"
        spec = importlib.util.spec_from_file_location("vm_nomi_zona_audio", f)
        if spec is None or spec.loader is None:
            raise ImportError(str(f))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _SLUGIFY = m.slugify
    return _SLUGIFY(nome)


def metadati(p: Path) -> tuple[str, float | None]:
    ""

    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    try:
        r = subprocess.run(
            [
                ffprobe,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_entries",
                "format=duration:format_tags=creation_time",
                str(p),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return "", None
    try:
        f = json.loads(r.stdout or "{}").get("format", {})
    except ValueError:
        return "", None
    durata = None
    try:
        durata = float(f.get("duration")) if f.get("duration") is not None else None
    except (TypeError, ValueError):
        durata = None
    ct = (f.get("tags") or {}).get("creation_time") or ""
    try:
        return (
            dt.datetime.fromisoformat(ct.replace("Z", "+00:00")).isoformat() if ct else ""
        ), durata
    except (ValueError, AttributeError):
        return "", durata


def creation_time(p: Path) -> str:
    ""
    return metadati(p)[0]


def tag_titolo(p: Path) -> str:
    ""

    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    try:
        r = subprocess.run(
            [
                ffprobe,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_entries",
                "format_tags=title",
                str(p),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return str(
            ((json.loads(r.stdout or "{}").get("format") or {}).get("tags") or {}).get("title")
            or ""
        )
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return ""


def data_dal_nome(nome: str) -> str:
    ""


    from audio import au_porta

    return au_porta.data_dal_nome(nome)



MARGINE_COPIA_S = 2.0


def creata_alla_copia(ct: str, durata: float | None, mtime: float) -> bool:
    ""


    if not ct or durata is None:
        return False
    try:
        inizio = dt.datetime.fromisoformat(ct).timestamp()
    except ValueError:
        return False
    return inizio + durata > mtime + MARGINE_COPIA_S


def _secondi(t: Any) -> float | None:
    ""
    if isinstance(t, int | float):
        return float(t)
    m = _RX_TEMPO.match(str(t or "").strip())
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _cartella(radice: Path) -> Path:
    return S.percorso("voicememos", radice)


def _memo(radice: Path) -> list[Path]:
    c = _cartella(radice)
    if not c.is_dir():
        return []
    return sorted(p for p in c.iterdir() if p.is_file() and p.suffix.lower() in ESTENSIONI)


def _leggi_trascrizione(f: Path) -> dict | None:
    if not f.is_file():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    return d if isinstance(d, dict) else None


def _battute(d: dict | None) -> list[S.Battuta]:
    out = []
    for s in (d or {}).get("segments") or []:
        if isinstance(s, dict) and str(s.get("text") or "").strip():
            out.append(
                S.Battuta(
                    voce="",
                    testo=str(s["text"]).strip(),
                    da_s=_secondi(s.get("start")),
                    a_s=_secondi(s.get("end")),
                )
            )
    return out



MARGINE_SOVRAPPOSTI_S = 30.0


_META: dict[tuple[str, str], dict[Path, tuple[str, float | None, float | None]]] = {}


def _metadati_tutti(radice: Path) -> dict[Path, tuple[str, float | None, float | None]]:
    memo = _memo(radice)
    chiave = (str(radice), "|".join(f"{p.name}:{S.impronta_file(p)}" for p in memo))
    if chiave not in _META:
        out = {}
        for p in memo:
            ct, durata = metadati(p)
            try:
                mtime: float | None = p.stat().st_mtime
            except OSError:
                mtime = None
            out[p] = (ct, durata, mtime)
        _META.clear()
        _META[chiave] = out
    return _META[chiave]


def ore_della_copia(meta: dict[Path, tuple[str, float | None, float | None]]) -> set[Path]:
    ""




    fuori = {
        p
        for p, (ct, durata, mtime) in meta.items()
        if mtime is not None and creata_alla_copia(ct, durata, mtime)
    }
    fila = sorted(
        (dt.datetime.fromisoformat(ct).timestamp(), durata, p)
        for p, (ct, durata, _m) in meta.items()
        if ct and durata is not None
    )
    for (t0, d0, p0), (t1, _d1, p1) in zip(fila, fila[1:], strict=False):
        if t1 < t0 + d0 - MARGINE_SOVRAPPOSTI_S:
            fuori |= {p0, p1}
    return fuori


def _inizio(p: Path, radice: Path) -> tuple[str, str]:
    ""
    meta = _metadati_tutti(radice)
    ct, _durata, mtime = meta.get(p) or (*metadati(p), None)
    if mtime is None:
        try:
            mtime = p.stat().st_mtime
        except OSError:
            mtime = None
    if ct and p not in ore_della_copia(meta):
        return ct, "metadati"
    if dn := data_dal_nome(p.stem):
        return dn, "nome_file"
    if mtime is None:
        return "", ""
    return dt.datetime.fromtimestamp(mtime).astimezone().isoformat(timespec="seconds"), "data_file"





def slug_sistema(uid: str) -> str:
    ""
    return slugify(f"sistema {uid}")


def leggi_sistema(radice: Path) -> tuple[list[dict[str, Any]], str]:
    ""


    f = S.percorso("voicememos_elenco", radice)
    if not f.is_file():
        return [], ""
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [], f"system memo list: {type(e).__name__}"
    voci = d.get("memo") if isinstance(d, dict) else None
    if not isinstance(voci, list):
        return [], "system memo list: shape"
    cartella = S.percorso("voicememos_sistema", radice)
    out = []
    for e in voci:
        if not isinstance(e, dict):
            continue
        uid, nome = str(e.get("id") or ""), str(e.get("file") or "")

        parti = Path(nome).parts
        if (
            not _RX_ID_SISTEMA.fullmatch(uid)
            or not (len(parti) == 1 or (len(parti) == 2 and parti[0] == "tolti"))
            or Path(nome).suffix.lower() not in ESTENSIONI
        ):
            continue
        p = cartella / nome
        if p.is_file():
            out.append({**e, "_percorso": p, "_slug": slug_sistema(uid)})
    return out, ""


def _norma(t: Any) -> str:
    return " ".join(str(t or "").split()).casefold()


def _durata(v: Any) -> float | None:
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else None


def gemelli(
    mano: dict[Any, tuple[set[str], float | None]],
    sistema: list[dict[str, Any]],
    dubbi: set[Any] | None = None,
    prova: Any = None,
) -> dict[Any, str]:
    ""








    dubbi = set() if dubbi is None else dubbi
    trovati: dict[Any, str] = {}
    for k, (titoli, durata) in mano.items():
        if durata is None:
            continue
        nomi = {_norma(t) for t in titoli} - {""}
        con_titolo = [
            s
            for s in sistema
            if (ds := _durata(s.get("durata_s"))) is not None
            and abs(durata - ds) <= D56_CON_TITOLO_S
            and nomi & ({_norma(s.get("titolo")), _norma(s.get("etichetta"))} - {""})
        ]
        if len(con_titolo) == 1:
            trovati[k] = str(con_titolo[0]["id"])
            continue
        if con_titolo:
            dubbi.add(k)
            continue
        vicini = [
            s
            for s in sistema
            if (ds := _durata(s.get("durata_s"))) is not None
            and 0.0 <= durata - ds <= D68_FINESTRA_S
        ]
        if not vicini or prova is None:
            continue
        passati = [s for s in vicini if prova(k, s) is True]
        if len(passati) == 1:
            trovati[k] = str(passati[0]["id"])
        elif passati:
            dubbi.add(k)
    quante: dict[str, int] = {}
    for v in trovati.values():
        quante[v] = quante.get(v, 0) + 1
    dubbi.update(k for k, v in trovati.items() if quante[v] > 1)
    return {k: v for k, v in trovati.items() if quante[v] == 1}


def conta_gemelli(radice: Path, sistema: list[dict[str, Any]]) -> dict[str, int]:
    ""

    mano = _memo(radice)
    dubbi: set[Path] = set()
    coppie = _gemelli_mano(radice, mano, sistema, dubbi)
    return {
        "copie_a_mano": len(mano),
        "coppie": len(coppie),
        "copie_a_mano_senza_gemello": len(mano) - len(coppie),
        "dubbi": len(dubbi),
        "senza_durata": sum(1 for p in mano if _durata_mano(p, radice) is None),
    }




D62_DURATA_S = 0.05



VARIABILE_PROVE = "SB_MEMO_PROVE"

_PROVE: dict[str, dict[str, float]] = {}

_PROVE_NUOVE: dict[str, dict[str, float]] = {}


def _ffmpeg() -> str | None:
    f = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    return f if Path(f).is_file() else None


def prova_audio_disponibile() -> str:
    ""
    if _ffmpeg() is None:
        return "ffmpeg missing"
    try:
        import numpy  # noqa: F401
    except ImportError:
        return "numpy missing"
    return ""


def onda(p: Path) -> Any:
    ""

    import numpy as np

    ffmpeg = _ffmpeg()
    if ffmpeg is None:
        return None
    try:
        r = subprocess.run(
            [ffmpeg, "-v", "quiet", "-i", str(p), "-map", "0:a:0", "-t", str(D68_SECONDI), "-ac", "1",
             "-ar", str(D68_HZ), "-f", "s16le", "-"],
            capture_output=True,
            timeout=300,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or len(r.stdout) < 2 * D68_HZ:
        return None
    return np.frombuffer(r.stdout[: len(r.stdout) // 2 * 2], dtype=np.int16).astype(np.float32)


def correlazione(a: Path, b: Path) -> float | None:
    ""

    if prova_audio_disponibile():
        return None
    import numpy as np

    x, y = onda(a), onda(b)
    if x is None or y is None:
        return None
    n = min(len(x), len(y))
    x, y = x[:n], y[:n]
    if float(x.std()) == 0.0 or float(y.std()) == 0.0:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def percorso_prove(radice: Path) -> Path:
    ""
    if os.environ.get(VARIABILE_PROVE):
        return Path(os.environ[VARIABILE_PROVE])
    return S.percorso("voicememos_prove", radice)


def _chiave_prova(a: Path, b: Path) -> str:
    ""


    return "|".join(sorted(S.impronta_file(p) for p in (a, b)))


def _prove(radice: Path) -> dict[str, float]:
    k = str(radice)
    if k not in _PROVE:
        try:
            d = json.loads(percorso_prove(radice).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        voci = d.get("prove") if isinstance(d, dict) else None
        _PROVE[k] = {
            str(x): float(v) for x, v in (voci or {}).items() if isinstance(v, int | float)
        }
    return _PROVE[k]


def correlazione_tenuta(a: Path, b: Path, radice: Path) -> float | None:
    ""
    k = _chiave_prova(a, b)
    prove = _prove(radice)
    if k in prove:
        return prove[k]
    v = correlazione(a, b)
    if v is not None:
        prove[k] = v
        _PROVE_NUOVE.setdefault(str(radice), {})[k] = v
    return v


def scrivi_prove(radice: Path) -> int:
    ""


    nuove = _PROVE_NUOVE.pop(str(radice), {})
    if not nuove:
        return 0
    f = percorso_prove(radice)
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    prove = dict((d.get("prove") or {}) if isinstance(d, dict) else {})
    prima = len(prove)
    prove.update(nuove)
    if len(prove) == prima and all(prove.get(k) == v for k, v in nuove.items()):
        return 0
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp")
    tmp.write_text(
        json.dumps({"versione": 1, "secondi": D68_SECONDI, "hz": D68_HZ, "prove": prove}, indent=1)
        + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, f)
    return len(prove) - prima


def _testo_mano(p: Path, radice: Path) -> str:
    try:
        d = _leggi_trascrizione(_cartella(radice) / TRASCRIZIONI / f"{slugify(p.stem)}.json")
    except (OSError, ValueError, UnicodeError):
        return ""
    return "\n".join(b.testo for b in _battute(d))


def stessa_copia(a: Path, b: Path, radice: Path) -> bool:
    ""




    da, db = _durata_mano(a, radice), _durata_mano(b, radice)
    if da is None or db is None or abs(da - db) > D62_DURATA_S:
        return False
    ta, tb = _testo_mano(a, radice), _testo_mano(b, radice)
    if ta and tb:
        return ta == tb
    v = correlazione_tenuta(a, b, radice)
    return v is not None and v >= D68_SOGLIA


def copie_uguali(mano: list[Path], radice: Path) -> list[list[Path]]:
    ""
    capo = {p: p for p in mano}

    def radice_di(p: Path) -> Path:
        while capo[p] != p:
            p = capo[p]
        return p

    for i, a in enumerate(mano):
        for b in mano[i + 1 :]:
            if radice_di(a) != radice_di(b) and stessa_copia(a, b, radice):
                capo[radice_di(b)] = radice_di(a)
    gruppi: dict[Path, list[Path]] = {}
    for p in mano:
        gruppi.setdefault(radice_di(p), []).append(p)
    return list(gruppi.values())


def _gemelli_mano(
    radice: Path, mano: list[Path], sistema: list[dict[str, Any]], dubbi: set[Path] | None = None
) -> dict[Path, str]:
    ""


    dati: dict[tuple[Path, ...], tuple[set[str], float | None]] = {}
    for g in copie_uguali(mano, radice):
        titoli = {t for p in g for t in (p.stem, _titolo_tag(p))}
        durata = next((d for p in g if (d := _durata_mano(p, radice)) is not None), None)
        dati[tuple(g)] = (titoli, durata)
    cartella = S.percorso("voicememos_sistema", radice)

    def prova(g: tuple[Path, ...], s: dict[str, Any]) -> bool | None:

        p = s.get("_percorso") or cartella / str(s.get("file") or "")
        if s.get("audio_intero") is False or not Path(p).is_file():
            return None
        v = correlazione_tenuta(g[0], Path(p), radice)
        return None if v is None else v >= D68_SOGLIA

    dubbi_g: set[tuple[Path, ...]] = set()
    trovati = gemelli(dati, sistema, dubbi_g, prova if not prova_audio_disponibile() else None)
    if dubbi is not None:
        dubbi.update(p for g in dubbi_g for p in g)
    return {p: v for g, v in trovati.items() for p in g}



_GEMELLI: dict[tuple[str, str], dict[Path, str]] = {}

_TITOLI: dict[str, str] = {}


def _durata_mano(p: Path, radice: Path) -> float | None:
    ""
    durata = (_metadati_tutti(radice).get(p) or ("", None, None))[1]
    if durata is not None:
        return durata
    try:
        d = _leggi_trascrizione(_cartella(radice) / TRASCRIZIONI / f"{slugify(p.stem)}.json")
    except (OSError, ValueError, UnicodeError):
        return None
    return _durata((d or {}).get("duration_seconds"))


def _titolo_tag(p: Path) -> str:
    k = f"{p}:{S.impronta_file(p)}"
    if k not in _TITOLI:
        _TITOLI[k] = tag_titolo(p)
    return _TITOLI[k]


def gemelli_del_dato(radice: Path, sistema: list[dict[str, Any]]) -> dict[Path, str]:
    ""
    if not sistema:
        return {}
    mano = _memo(radice)
    chiave = (
        str(radice),
        S.impronta_file(S.percorso("voicememos_elenco", radice))
        + "|"
        + "|".join(f"{p.name}:{S.impronta_file(p)}" for p in mano),
    )
    if chiave not in _GEMELLI:
        coppie = _gemelli_mano(radice, mano, sistema)
        _GEMELLI.clear()
        _GEMELLI[chiave] = coppie
    return _GEMELLI[chiave]


def _trascrizione_file(slug: str, radice: Path) -> Path:
    return S.percorso("voicememos_trascrizioni", radice) / f"{slug}.json"


def _cattura(p: Path, radice: Path, gemello: dict[str, Any] | None = None) -> S.Cattura:
    ""
    slug = slugify(p.stem)
    f = _cartella(radice) / TRASCRIZIONI / f"{slug}.json"
    d = _leggi_trascrizione(f)
    durata = _durata((d or {}).get("duration_seconds"))
    impronta = f"{S.impronta_file(p)}|{S.impronta_file(f)}"
    if gemello is not None and gemello.get("inizio"):
        inizio, inizio_da = str(gemello["inizio"]), "metadati"
        if durata is None:
            durata = _durata(gemello.get("durata_s"))
        impronta += f"|sistema:{gemello['id']}:{gemello['inizio']}"
    else:
        inizio, inizio_da = _inizio(p, radice)
    return S.Cattura(
        id=S.id_cattura("voicememos", slug),
        fonte="voicememos",
        canale="voicememos",
        inizio=inizio,
        inizio_da=inizio_da,
        durata_s=durata,
        titolo=p.stem,
        audio="sul_mac",
        audio_in=p.relative_to(radice).as_posix(),
        testo_in=f.relative_to(radice).as_posix() if d is not None else "",
        tempi="inizio_e_fine" if d is not None else "nessuno",
        voci_separate=False,
        n_voci=1 if d is not None and _battute(d) else None,
        stato_fonte="trascritta" if d is not None else "non_ancora_letta",

        impronta=impronta,
    )


def audio_intero(e: dict[str, Any]) -> bool:
    ""

    return e.get("audio_intero") is not False


def _cattura_sistema(e: dict[str, Any], radice: Path) -> S.Cattura:
    ""



    p: Path = e["_percorso"]
    slug = e["_slug"]
    f = _trascrizione_file(slug, radice)
    d = _leggi_trascrizione(f)
    inizio = str(e.get("inizio") or "")
    intero = audio_intero(e)
    firma = json.dumps(
        [inizio, e.get("durata_s"), e.get("titolo"), bool(e.get("nella_app", True)), intero],
        ensure_ascii=False,
    )
    return S.Cattura(
        id=S.id_cattura("voicememos", slug),
        fonte="voicememos",
        canale="voicememos",
        inizio=inizio,
        inizio_da="metadati" if inizio else "",
        durata_s=_durata(e.get("durata_s")),
        titolo=str(e.get("titolo") or ""),
        audio="sul_mac" if intero else "nella_fonte",
        audio_in=p.relative_to(radice).as_posix() if intero else "",
        testo_in=f.relative_to(radice).as_posix() if d is not None else "",
        tempi="inizio_e_fine" if d is not None else "nessuno",
        voci_separate=False,
        n_voci=1 if d is not None and _battute(d) else None,
        stato_fonte="trascritta" if d is not None else "non_ancora_letta",

        impronta=f"{S.impronta_file(p)}|{S.impronta_file(f)}|{hashlib.sha1(firma.encode()).hexdigest()[:12]}",
    )


def nome_leggibile(cattura_id: str, audio: Path, *, radice: Path | None = None) -> str:
    ""



    slug = cattura_id.partition(":")[2]
    if slug.startswith(PREFISSO_SISTEMA):
        sistema, _ = leggi_sistema(radice or S.radice_dato())
        e = next((x for x in sistema if x["_slug"] == slug), None)
        titolo = " ".join(str((e or {}).get("titolo") or "").replace("/", "-").split()).strip(". ")
        if titolo:
            return f"{titolo}{audio.suffix}"
    return audio.name


def audio_di(cattura_id: str, *, radice: Path | None = None) -> tuple[Path, float | None] | None:
    ""

    r = radice or S.radice_dato()
    fonte, _, slug = cattura_id.partition(":")
    if fonte != "voicememos" or not slug or slug != slugify(slug):
        return None
    if slug.startswith(PREFISSO_SISTEMA):
        sistema, _ = leggi_sistema(r)
        e = next((x for x in sistema if x["_slug"] == slug), None)
        if e is not None:

            return (e["_percorso"], _durata(e.get("durata_s"))) if audio_intero(e) else None
    p = next((m for m in _memo(r) if slugify(m.stem) == slug), None)
    if p is None:
        return None
    return p, None





def elenca(
    impronte_prima: dict[str, str] | None = None, *, radice: Path | None = None
) -> Iterator[S.Cattura | S.Voce | S.Esito]:
    ""



    r = radice or S.radice_dato()
    prima = {k: v for k, v in (impronte_prima or {}).items() if k.startswith("voicememos:")}
    esito = S.Esito(fonte="voicememos")
    visti: set[str] = set()
    sistema, errore = leggi_sistema(r)
    if errore:
        esito.errors.append(errore)
        esito.degraded = True
    per_id = {str(e["id"]): e for e in sistema}
    try:
        gem = gemelli_del_dato(r, sistema)
    except (OSError, ValueError) as e:
        esito.errors.append(f"system memo twins: {type(e).__name__}")
        gem = {}
    if sistema and (perche := prova_audio_disponibile()):

        esito.detail = f"system memo without the audio proof, {perche}"

    def _conta(c: S.Cattura) -> bool:
        if c.id in visti:

            esito.doppioni += 1
            return False
        visti.add(c.id)
        if c.id not in prima:
            esito.nuove += 1
        elif prima[c.id] == c.impronta:
            esito.uguali += 1
        else:
            esito.cambiate += 1
        esito.records += 1
        return True

    for p in _memo(r):
        try:
            c = _cattura(p, r, per_id.get(gem.get(p, "")))
        except (OSError, ValueError, UnicodeError) as e:
            esito.saltate.append(S.Saltata(chiave=p.name, perche=repr(e)[:200]))
            continue
        if _conta(c):
            yield c
    coperti = set(gem.values())
    for e in sistema:
        if str(e["id"]) in coperti:
            continue
        try:
            c = _cattura_sistema(e, r)
        except (OSError, ValueError, UnicodeError) as x:
            esito.saltate.append(S.Saltata(chiave=f"sistema/{e['file']}", perche=repr(x)[:200]))
            continue
        if _conta(c):
            yield c
    esito.sparite = len(set(prima) - visti)
    yield esito


def _trascrizione_di(cattura_id: str, radice: Path) -> dict | None:
    fonte, _, slug = cattura_id.partition(":")
    if fonte != "voicememos" or not slug or slug != slugify(slug):
        return None
    try:
        return _leggi_trascrizione(_cartella(radice) / TRASCRIZIONI / f"{slug}.json")
    except (OSError, ValueError):
        return None


def testo(cattura_id: str, *, radice: Path | None = None) -> list[S.Battuta]:
    ""
    return _battute(_trascrizione_di(cattura_id, radice or S.radice_dato()))


def parole(cattura_id: str, *, radice: Path | None = None) -> list[tuple[float, str, str]]:
    ""
    r = radice or S.radice_dato()
    battute = testo(cattura_id, radice=r)
    if not battute:
        return []
    slug = cattura_id.split(":", 1)[1]
    sistema, _ = leggi_sistema(r)
    p = next((m for m in _memo(r) if slugify(m.stem) == slug), None)
    if p is not None:
        gemello = next(
            (e for e in sistema if str(e["id"]) == gemelli_del_dato(r, sistema).get(p)), None
        )
        if gemello is not None and gemello.get("inizio"):
            inizio, inizio_da = str(gemello["inizio"]), "metadati"
        else:
            inizio, inizio_da = _inizio(p, r)
    else:
        e = next((x for x in sistema if x["_slug"] == slug), None)
        if e is None:
            return []
        inizio, inizio_da = str(e.get("inizio") or ""), "metadati"
    if not inizio or inizio_da in S.INIZIO_DEBOLE:
        return []
    t0 = dt.datetime.fromisoformat(inizio).timestamp()
    return au_parlato.da_battute((t0 + (b.da_s or 0.0), b.voce, b.testo) for b in battute)

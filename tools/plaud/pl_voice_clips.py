#!/usr/bin/env python3
"""Short audio clips of each unnamed voice, so you can listen and give it a name.

Writes one .m4a per voice of the naming queue (pl_baptism_queue) into <data root>/plaud/voice-clips/.
Needs ffmpeg.
"""





















from __future__ import annotations

import argparse
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
_REPO_DIR = _TOOLS_DIR.parent
if str(_REPO_DIR) not in sys.path:
    sys.path.insert(0, str(_REPO_DIR))

_MOTORE = str(_TOOLS_DIR / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402
from sbk_config import DATA_ROOT  # noqa: E402

RAW_DIR = DATA_ROOT / "plaud" / "raw"
EMB_DIR = DATA_ROOT / "plaud" / "embeddings"
OUT_DIR = DATA_ROOT / "plaud" / "voice-clips"
CACHE_DIR = Path(os.environ.get("SBK_SCRATCH", str(OUT_DIR / "_cache")))

MIN_SEG_S = 6.0
MAX_SEG_S = 25.0
CLIPS_PER_VOICE = 3


def _segments_of(date: str, label: str) -> list[tuple[float, float, str]]:
    ""
    for p in RAW_DIR.glob(f"{date}_*.json"):
        try:
            segs = json.loads(p.read_text())
        except Exception:
            continue
        if not isinstance(segs, list):
            continue
        labels_here = {str(s.get("speaker") or "").strip() for s in segs if isinstance(s, dict)}
        if label not in labels_here:
            continue
        out = []
        for s in segs:
            if not isinstance(s, dict) or str(s.get("speaker") or "").strip() != label:
                continue
            st, en = s.get("start_time"), s.get("end_time")
            if isinstance(st, int | float) and isinstance(en, int | float) and en > st:
                out.append((st / 1000.0, en / 1000.0, str(s.get("content") or "")[:80]))
        out.sort(key=lambda t: -(t[1] - t[0]))
        return out
    return []


def _audio_for(fid: str) -> Path | None:
    ""
    return audio_o_fermo(fid)[0]





ESTENSIONI_AUDIO = (".ogg", ".opus", ".mp3")

MINIMO_IN_CACHE = 10_000

PAUSA_PLAUD_S = 2.5
TEMPO_SCARICO_S = 600

PEZZO = 1 << 20


SENZA_AUDIO_SU_PLAUD: set[str] = set()


def audio_in_cache(
    fid: str, cartella: Path | None = None, minimo: int = MINIMO_IN_CACHE
) -> Path | None:
    ""

    cartella = CACHE_DIR if cartella is None else cartella
    for est in ESTENSIONI_AUDIO:
        p = cartella / f"{fid}{est}"
        if p.exists() and p.stat().st_size > minimo:
            return p
    return None







OPUS_PACCHETTO = 80
OPUS_TESTA = 0xB8

OPUS_CAMPIONI = 960
OPUS_PER_PAGINA = 50


def _crc_ogg_tabella() -> list[int]:
    t = []
    for i in range(256):
        r = i << 24
        for _ in range(8):
            r = ((r << 1) ^ 0x04C11DB7) if r & 0x80000000 else (r << 1)
        t.append(r & 0xFFFFFFFF)
    return t


_CRC_OGG = _crc_ogg_tabella()


def _crc_ogg(dati: bytes) -> int:
    c = 0
    for b in dati:
        c = ((c << 8) ^ _CRC_OGG[((c >> 24) & 0xFF) ^ b]) & 0xFFFFFFFF
    return c


def _pagina_ogg(pacchetti: list[bytes], granulo: int, seq: int, tipo: int) -> bytes:
    segmenti = b"".join(b"\xff" * (len(p) // 255) + bytes([len(p) % 255]) for p in pacchetti)
    testa = (
        struct.pack("<4sBBqIIIB", b"OggS", 0, tipo, granulo, 0x50AD, seq, 0, len(segmenti))
        + segmenti
    )
    corpo = b"".join(pacchetti)
    c = _crc_ogg(testa + corpo)
    return testa[:22] + struct.pack("<I", c) + testa[26:] + corpo


def e_opus_grezzo(dati: bytes) -> bool:
    ""

    if not dati or dati[:4] == b"OggS" or len(dati) % OPUS_PACCHETTO:
        return False
    return all(dati[i] == OPUS_TESTA for i in range(0, len(dati), OPUS_PACCHETTO))


def ogg_da_opus_grezzo(dati: bytes) -> bytes:
    ""

    pacchetti = [dati[i : i + OPUS_PACCHETTO] for i in range(0, len(dati), OPUS_PACCHETTO)]
    head = b"OpusHead" + struct.pack("<BBHIhB", 1, 1, 0, 16000, 0, 0)
    tags = b"OpusTags" + struct.pack("<I", 5) + b"plaud" + struct.pack("<I", 0)
    out = bytearray(_pagina_ogg([head], 0, 0, 0x02) + _pagina_ogg([tags], 0, 1, 0x00))
    granulo = 0
    for n, i in enumerate(range(0, len(pacchetti), OPUS_PER_PAGINA)):
        gruppo = pacchetti[i : i + OPUS_PER_PAGINA]
        granulo += OPUS_CAMPIONI * len(gruppo)
        out += _pagina_ogg(
            gruppo, granulo, n + 2, 0x04 if i + OPUS_PER_PAGINA >= len(pacchetti) else 0x00
        )
    return bytes(out)


def metti_in_ogg(p: Path) -> bool:
    ""

    dati = p.read_bytes()
    if not e_opus_grezzo(dati):
        return False
    tmp = p.with_name(p.name + ".ogg-in-corso")
    tmp.write_bytes(ogg_da_opus_grezzo(dati))
    os.replace(tmp, p)
    return True


def client_plaud():
    ""
    from tools.plaud import pl_v4

    return pl_v4.Plaud4(pausa=PAUSA_PLAUD_S)


def apri_link(req, timeout: int):
    ""
    import urllib.request

    return urllib.request.urlopen(req, timeout=timeout)


def _senza_link(testo: str, url: str) -> str:
    ""
    testo = str(testo)
    for pezzo in (url, url.split("?", 1)[-1] if "?" in url else ""):
        if pezzo:
            testo = testo.replace(pezzo, "<link>")
    return testo


def _scarica_dal_link(
    fid: str, url: str, dest: Path, attesi: int | None
) -> tuple[bool, tuple[str, str] | None]:
    ""


    import http.client
    import ssl
    import urllib.error
    import urllib.request

    from tools.plaud.pl_write import RETE, SERVIZIO

    tmp = dest.with_name(dest.name + ".part")
    n = 0

    dichiarati = None
    try:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with apri_link(req, timeout=TEMPO_SCARICO_S) as r, open(tmp, "wb") as f:
                lunghezza = str((getattr(r, "headers", None) or {}).get("Content-Length") or "")
                dichiarati = int(lunghezza) if lunghezza.isdigit() else None
                while True:
                    b = r.read(PEZZO)
                    if not b:
                        break
                    f.write(b)
                    n += len(b)

        except urllib.error.HTTPError as e:
            print(f"  download fallito {fid[:8]}…: HTTP {e.code}")
            return False, (SERVIZIO, f"deposito HTTP {e.code}")

        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            http.client.HTTPException,
            ssl.SSLError,
        ) as e:
            print(f"  download fallito {fid[:8]}…: {type(e).__name__}")
            return False, (RETE, f"{type(e).__name__}: {_senza_link(e, url)[:120]}")



        except Exception as e:  # noqa: BLE001
            numero = getattr(e, "errno", None)
            raise RuntimeError(
                f"audio of {fid[:8]}…: {type(e).__name__}"
                + (f" (errno {numero})" if numero else "")
            ) from None
        if isinstance(attesi, int) and attesi > 0 and n != attesi:
            print(f"  download fallito {fid[:8]}…: arrivati {n} byte su {attesi}, buttato")
            return False, None

        if dichiarati and n != dichiarati:
            print(
                f"  download failed {fid[:8]}…: {n} bytes arrived out of {dichiarati} of the store, thrown away"
            )
            return False, None
        if n == 0:
            print(f"  download failed {fid[:8]}…: empty file, thrown away")
            return False, None
        tmp.replace(dest)
        return True, None
    finally:
        if tmp.exists():
            tmp.unlink()


def audio_o_fermo(fid: str) -> tuple[Path | None, tuple[str, str] | None]:
    ""












    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = audio_in_cache(fid)
    if cached is not None:

        metti_in_ogg(cached)
        return cached, None
    from tools.plaud import pl_v4
    from tools.plaud.pl_auth_refresh import AuthError
    from tools.plaud.pl_write import plaud_fermo_risposta

    plaud = client_plaud()

    ultima: dict = {}
    get_vero = getattr(plaud, "get", None)
    if get_vero is not None:

        def get(path, timeout=60):
            d = get_vero(path, timeout)
            ultima.clear()
            ultima.update(d if isinstance(d, dict) else {})
            return d

        plaud.get = get
    try:
        a = plaud.audio(fid)
    except pl_v4.ErroreV4 as e:
        fermo = plaud_fermo_risposta(ultima)
        if fermo:
            print(f"  audio not requested for {fid[:8]}…: Plaud refuses the account ({fermo[1][:40]})")
            return None, fermo


        if ultima.get("status") in pl_v4.NON_TROVATA:
            SENZA_AUDIO_SU_PLAUD.add(fid)
            print(f"  {fid[:8]}…: the recording is no longer on Plaud")
            return None, None
        if ultima.get("status") == pl_v4.TOKEN_SCADUTO:
            raise AuthError(
                f"Plaud 4.0 refuses access even after the renewal (status {pl_v4.TOKEN_SCADUTO}) for {fid[:8]}"
            ) from e
        raise
    if a is None:
        SENZA_AUDIO_SU_PLAUD.add(fid)
        print(f"  {fid[:8]}…: on Plaud the recording has no audio")
        return None, None
    est = a.get("estensione") if a.get("estensione") in ESTENSIONI_AUDIO else ".ogg"
    dest = CACHE_DIR / f"{fid}{est}"
    arrivato, fermo = _scarica_dal_link(fid, a["url"], dest, a.get("byte"))
    if not arrivato:
        return None, fermo
    if metti_in_ogg(dest):
        print(
            F(
                "  {fid}…: opus grezzo di Plaud messo in un contenitore Ogg",
                "  {fid}…: raw Opus from Plaud put in an Ogg container",
            ).format(fid=fid[:8])
        )
    return dest, None


def make_clip(voice_n: int, members: list[dict], emb: dict, out_path: Path) -> bool:
    ""

    best = None
    for m in members:
        e = emb.get(m["file_id"]) or {}
        segs = _segments_of(e.get("date", ""), m["label"])
        tot = sum(en - st for st, en, _ in segs)
        if segs and (best is None or tot > best[0]):
            best = (tot, m["file_id"], m["label"], segs)
    if not best:
        print(f"voice {voice_n}: no segment found")
        return False
    _, fid, label, segs = best
    picks = []
    for st, en, txt in segs:
        dur = en - st
        if dur < MIN_SEG_S:
            continue
        picks.append((st, min(en, st + MAX_SEG_S), txt))
        if len(picks) >= CLIPS_PER_VOICE:
            break
    if not picks:
        picks = [(st, en, tx) for st, en, tx in segs[:CLIPS_PER_VOICE]]
    audio = _audio_for(fid)
    if not audio:
        return False



    pr = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(audio),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    try:
        audio_dur = float(pr.stdout.strip())
    except ValueError:
        audio_dur = 0.0
    if audio_dur > 5:
        picks = [(st, en, tx) for st, en, tx in picks if en <= audio_dur - 1]
        if not picks:
            picks = [
                (st, min(en, st + MAX_SEG_S), tx)
                for st, en, tx in segs
                if en <= audio_dur - 1 and (en - st) >= 3
            ][:CLIPS_PER_VOICE]
    if not picks:
        print(f"voice {voice_n}: nothing said inside the available audio ({audio_dur:.0f}s)")
        return False
    with tempfile.TemporaryDirectory() as td:
        parts = []
        for i, (st, en, _tx) in enumerate(picks):
            part = Path(td) / f"p{i}.m4a"
            subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{st:.2f}",
                    "-t",
                    f"{en - st:.2f}",
                    "-i",
                    str(audio),
                    "-ac",
                    "1",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "96k",
                    "-y",
                    str(part),
                ],
                check=True,
                capture_output=True,
                timeout=300,
            )
            if not part.exists() or part.stat().st_size < 2000:
                continue
            parts.append(part)
        parts = [p for p in parts if p.exists() and p.stat().st_size >= 2000]
        if not parts:
            print(f"voice {voice_n}: no usable part")
            return False
        listfile = Path(td) / "list.txt"
        listfile.write_text("".join(f"file '{p}'\n" for p in parts))
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(listfile),
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-y",
                str(out_path),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
    return out_path.exists()


def main() -> int:
    ap = argparse.ArgumentParser(description="Audio clips of the voices to name")
    ap.add_argument("--voice", type=int, nargs="*", help="voice numbers (default: all)")
    ap.add_argument("--min-slots", type=int, default=2)
    args = ap.parse_args()

    from tools.plaud.pl_baptism_queue import build_queue

    queue = build_queue(min_slots=args.min_slots)
    emb = json.loads((EMB_DIR / "speaker-embeddings.json").read_text())
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    wanted = set(args.voice or range(1, len(queue) + 1))
    done = 0
    for n, q in enumerate(queue, 1):
        if n not in wanted:
            continue
        out = OUT_DIR / f"voce-{n:02d}.m4a"
        ok = make_clip(n, q["members"], emb, out)
        if ok:
            size = out.stat().st_size / 1024
            print(f"voice #{n}: {out} ({size:.0f} KB)")
            done += 1
    print(f"\n{done} clips in {OUT_DIR}")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())

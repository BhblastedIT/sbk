#!/usr/bin/env python3
"""Transcribes your Voice Memos recordings locally with whisper.cpp (model in ~/whisper-models), in parallel, one
transcript per memo; the language comes from voice_memos.language.
"""





import argparse
import json
import logging
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    print("pip install pandas pyarrow")
    sys.exit(1)

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from sbk_config import (
    VOICE_MEMOS_DIR,
    VOICE_MEMOS_LANGUAGE,
    VOICE_MEMOS_TRANSCRIPTS_DIR,
    safe_write_parquet,
)



_MOTORE = str(_TOOLS_DIR / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402



VOICE_DIR = VOICE_MEMOS_DIR
TRANSCRIPTS_DIR = VOICE_MEMOS_TRANSCRIPTS_DIR
WHISPER_MODEL = str(Path.home() / "whisper-models" / "ggml-large-v3-turbo.bin")
# whisper.cpp language: sbk.config.json voice_memos.language or env SBK_VOICE_MEMOS_LANGUAGE,
# "auto" (default) detects it per memo.
LANGUAGE = VOICE_MEMOS_LANGUAGE


def get_duration(path: str) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", path],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return float(r.stdout.strip())
    except Exception:
        return 0.0



sys.path.insert(0, str(Path(__file__).resolve().parent))
from vm_nomi import da_trascrivere, slugify  # noqa: E402


def transcribe_one(m4a_path: str) -> dict:
    ""
    m4a = Path(m4a_path)
    name = m4a.stem
    slug = slugify(name)
    duration = get_duration(m4a_path)
    transcripts_dir = VOICE_MEMOS_TRANSCRIPTS_DIR
    out_json = transcripts_dir / f"{slug}.json"


    if out_json.exists():
        try:
            existing = json.loads(out_json.read_text())
            if existing.get("segments"):
                return {
                    "filename": m4a.name,
                    "slug": slug,
                    "duration_seconds": duration,
                    "duration_minutes": round(duration / 60, 1),
                    "segment_count": len(existing["segments"]),
                    "transcript_length": len(existing.get("raw_transcript", "")),
                    "transcript_path": str(out_json),
                    "status": "skipped",
                }
        except Exception:
            pass

    t0 = time.time()


    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name

    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", m4a_path, "-ar", "16000", "-ac", "1", wav_path],
            capture_output=True,
            timeout=120,
        )
        if not Path(wav_path).exists():
            return {"filename": m4a.name, "slug": slug, "status": "ffmpeg_failed"}
    except Exception as e:
        return {"filename": m4a.name, "slug": slug, "status": f"ffmpeg_error: {e}"}


    try:
        r = subprocess.run(
            ["whisper-cli", "-m", WHISPER_MODEL, "-l", LANGUAGE, "-t", "2", "-f", wav_path],
            capture_output=True,
            text=True,
            timeout=1800,
        )
        output = r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        Path(wav_path).unlink(missing_ok=True)
        return {"filename": m4a.name, "slug": slug, "status": "whisper_timeout"}

    Path(wav_path).unlink(missing_ok=True)


    pattern = re.compile(
        r"\[(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})\]\s*(.*)"
    )
    segments = []
    for line in output.splitlines():
        m = pattern.match(line.strip())
        if m:
            start_str, end_str, text = m.groups()
            text = text.strip()
            if text:
                segments.append({"start": start_str, "end": end_str, "text": text})

    raw_transcript = "\n".join(s["text"] for s in segments)
    elapsed = time.time() - t0


    transcript = {
        "filename": m4a.name,
        "slug": slug,
        "duration_seconds": duration,
        "duration_minutes": round(duration / 60, 1),
        "segments": segments,
        "raw_transcript": raw_transcript,
    }
    out_json.write_text(json.dumps(transcript, indent=2, ensure_ascii=False))

    return {
        "filename": m4a.name,
        "slug": slug,
        "duration_seconds": duration,
        "duration_minutes": round(duration / 60, 1),
        "segment_count": len(segments),
        "transcript_length": len(raw_transcript),
        "transcript_path": str(out_json),
        "status": "done",
        "elapsed": round(elapsed, 1),
    }







MASSIMO_SISTEMA = 10


FINO_A_S = 6600.0



PEGGIORE_PER_PEZZO_S = 900.0 + 300.0


def memo_di_sistema_da_trascrivere(radice: Path) -> tuple[list[dict], int]:
    ""


    from audio import au_trascrivi
    from audio.lettori import memo

    sistema, _ = memo.leggi_sistema(radice)
    try:
        gemelli = set(memo.gemelli_del_dato(radice, sistema).values())

    except Exception:  # noqa: BLE001
        gemelli = set()
    out, senza_audio = [], 0
    for e in sistema:
        if str(e.get("id")) in gemelli:
            continue
        cid = f"voicememos:{e['_slug']}"
        if au_trascrivi.trascrizione_memo(cid, radice).is_file():
            continue
        if not memo.audio_intero(e):
            senza_audio += 1
            continue
        out.append({**e, "_cattura": cid})
    out.sort(key=lambda e: str(e.get("inizio") or ""), reverse=True)
    return out, senza_audio


def _trascrivi_col_gesto(cattura_id: str, radice: Path) -> dict:
    ""

    from audio import au_trascrivi

    return au_trascrivi.trascrivi(cattura_id, radice=radice, intervallo_s=0, tentativi=1)


def trascrivi_sistema(
    radice: Path,
    *,
    massimo: int = MASSIMO_SISTEMA,
    fino_a_s: float = FINO_A_S,
    inizio: float | None = None,
    trascrivi=None,
    adesso=time.monotonic,
) -> dict:
    ""










    inizio = adesso() if inizio is None else inizio
    trascrivi = trascrivi or _trascrivi_col_gesto
    coda, senza_audio = memo_di_sistema_da_trascrivere(radice)
    conti = {
        "fatti": 0,
        "rimasti": len(coda),
        "senza_audio": senza_audio,
        "non_riusciti": 0,
        "troppo_lunghi": 0,
        "fermo": "",
    }
    from audio import au_trascrivi

    cominciati = 0
    for e in coda:
        if cominciati >= max(0, massimo):
            break
        peggiore = len(au_trascrivi.pezzi(e.get("durata_s"))) * PEGGIORE_PER_PEZZO_S
        if peggiore > fino_a_s:
            conti["troppo_lunghi"] += 1
            continue
        if adesso() - inizio + peggiore > fino_a_s:
            conti["fermo"] = "tempo"
            continue
        cominciati += 1
        esito = trascrivi(e["_cattura"], radice)
        stato = (esito or {}).get("stato")
        if stato == "pronta":
            conti["fatti"] += 1
            conti["rimasti"] -= 1
            continue
        motivo = (esito or {}).get("motivo")
        if motivo in ("memoria", "ricetta"):
            conti["fermo"] = motivo
            break
        if stato == "non_riuscita":

            conti["non_riusciti"] += 1
    return conti


def main():
    parser = argparse.ArgumentParser(description="Voice Memos Transcriber — SBK")
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Parallel workers. Default: computed from available memory "
        "(sbk_resources.cpu_workers()). Each worker loads a Whisper model, "
        "so too many in parallel can exhaust memory.",
    )
    parser.add_argument(
        "--massimo-sistema",
        type=int,
        default=MASSIMO_SISTEMA,
        help=f"system memos to transcribe in this run, from the most recent ({MASSIMO_SISTEMA})",
    )
    parser.add_argument(
        "--fino-a",
        type=float,
        default=FINO_A_S,
        help=f"after this many seconds it does not start a new memo ({int(FINO_A_S)})",
    )
    args = parser.parse_args()
    inizio = time.monotonic()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    log = logging.getLogger("transcribe")

    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)

    m4a_files = sorted(VOICE_DIR.glob("*.m4a"))
    radice = VOICE_DIR.parent
    try:
        coda_sistema, _ = memo_di_sistema_da_trascrivere(radice)

    except Exception as e:  # noqa: BLE001
        log.warning("system memos not read: %s", type(e).__name__)
        coda_sistema = []





    if da_trascrivere(VOICE_DIR, TRANSCRIPTS_DIR) or coda_sistema:
        try:
            from sbk_resources import SEG_ADMIT_MAX, pressure

            sotto_pressione = pressure().seg_ratio >= SEG_ADMIT_MAX
        except Exception:  # noqa: BLE001
            sotto_pressione = False
        if sotto_pressione:
            print(
                "skipped: the Mac has no free memory for Whisper right now, the memos are transcribed at the next run",
                flush=True,
            )
            sys.exit(75)

    if m4a_files:
        trascrivi_copie_a_mano(m4a_files, args.workers, log)
    else:
        log.warning("No .m4a files found in %s", VOICE_DIR)

    if not coda_sistema:
        return
    try:
        conti = trascrivi_sistema(
            radice, massimo=args.massimo_sistema, fino_a_s=args.fino_a, inizio=inizio
        )

    except Exception as e:  # noqa: BLE001
        log.warning("system memos not transcribed: %s", type(e).__name__)
        conti = {
            "fatti": 0,
            "rimasti": len(coda_sistema),
            "senza_audio": 0,
            "non_riusciti": 0,
            "troppo_lunghi": 0,
            "fermo": "errore",
        }
    print(
        f"memo di sistema: {conti['fatti']} trascritti, {conti['rimasti']} da trascrivere, "
        f"{conti['non_riusciti']} non riusciti, {conti['senza_audio']} con l'audio solo nella app"
        + (
            F(
                ", {n} troppo lunghi per un giro (si trascrivono col gesto «Trascrivi»)",
                ", {n} too long for one run (they are transcribed with the «Transcribe» action)",
            ).format(n=conti["troppo_lunghi"])
            if conti.get("troppo_lunghi")
            else ""
        )
        + (f" (fermo: {conti['fermo']})" if conti["fermo"] else ""),
        flush=True,
    )
    if conti["rimasti"]:



        n = conti["rimasti"]
        cosa = (
            F("un memo vocale da trascrivere", "one voice memo to transcribe")
            if n == 1
            else F("{n} memo vocali da trascrivere", "{n} voice memos to transcribe").format(n=n)
        )
        print(F("rimandato al giro dopo:", "postponed to the next run:"), cosa, flush=True)
    if conti["fermo"] == "memoria" and not conti["fatti"]:
        print(
            "skipped: the Mac has no free memory for Whisper right now, the memos are transcribed at the next run",
            flush=True,
        )
        sys.exit(75)


def trascrivi_copie_a_mano(m4a_files: list[Path], workers: int | None, log) -> None:
    ""
    if workers is None:
        try:
            from sbk_resources import budget, cpu_workers

            workers = cpu_workers()
            log.info("Workers computed from available memory: %d (%s)", workers, budget())
        except ImportError:
            workers = 2
            log.warning("sbk_resources not available: using 2 workers (conservative)")

    log.info(f"Found {len(m4a_files)} voice memos — launching {workers} parallel workers")

    rows = []
    t0 = time.time()

    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(transcribe_one, str(m4a)): m4a.stem for m4a in m4a_files}
        for future in as_completed(futures):
            name = futures[future]
            try:
                result = future.result()
                status = result.get("status", "?")
                if status == "skipped":
                    log.info(f"  {name}: skipped (already done)")
                elif status == "done":
                    log.info(
                        f"  {name}: {result['segment_count']} segments, "
                        f"{result['transcript_length']} chars in {result['elapsed']}s"
                    )
                else:
                    log.error(f"  {name}: {status}")
                rows.append(result)
            except Exception as e:
                log.error(f"  {name}: worker exception: {e}")

    elapsed = time.time() - t0
    log.info(f"All done in {elapsed:.0f}s")


    good_rows = [r for r in rows if r.get("duration_seconds")]
    if good_rows:
        df = pd.DataFrame(good_rows)
        out = VOICE_DIR / "voice-memos.parquet"
        safe_write_parquet(df, out, index=False)
        log.info(f"Saved index → {out} ({len(df)} memos)")

        total_dur = sum(r.get("duration_seconds", 0) for r in good_rows)
        total_chars = sum(r.get("transcript_length", 0) for r in good_rows)
        log.info(f"Total: {total_dur / 60:.0f} min audio, {total_chars} chars of transcript")


from pipeline_decorator import pipeline_step


@pipeline_step(name="l0-voice-memos-transcribe", source="voice-memos", stage="l0")
def run():
    main()


if __name__ == "__main__":
    run()

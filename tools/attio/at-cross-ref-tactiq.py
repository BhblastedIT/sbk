#!/usr/bin/env python3
""














import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from sbk_config import ATTIO_DIR

TACTIQ_RAW = Path(os.path.expanduser("~/.sbk-data/tactiq/raw"))
TRANSCRIPTS_DIR = ATTIO_DIR / "transcripts"

log = logging.getLogger("cross-ref")


def _normalize_title(title: str) -> str:
    ""
    title = title.lower().strip()

    title = re.sub(r"\d{2}[/-]\d{2}[/-]\d{4}", "", title)
    title = re.sub(r"\d{4}[/-]\d{2}[/-]\d{2}", "", title)

    title = re.sub(r"\s+", " ", title).strip()

    title = title.rstrip(" -_")
    return title


def _title_similarity(t1: str, t2: str) -> float:
    ""
    n1 = _normalize_title(t1)
    n2 = _normalize_title(t2)
    if not n1 or not n2:
        return 0.0
    return SequenceMatcher(None, n1, n2).ratio()


def _parse_date(date_str: str) -> "datetime | None":
    ""
    if not date_str:
        return None

    for fmt in ["%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"]:
        try:
            return datetime.strptime(date_str[:26].rstrip("Z"), fmt.rstrip("Z"))
        except ValueError:
            continue
    return None


def load_attio_transcripts() -> list[dict]:
    ""
    transcripts = []
    if not TRANSCRIPTS_DIR.exists():
        return transcripts

    for f in TRANSCRIPTS_DIR.glob("*.json"):
        if f.name.startswith("_"):
            continue
        try:
            data = json.loads(f.read_text())
        except (json.JSONDecodeError, OSError):
            continue

        segments = data.get("segments", [])
        if len(segments) == 0:
            continue

        transcripts.append(
            {
                "meeting_id": data.get("meeting_id", f.stem),
                "title": data.get("meeting_title", ""),
                "date": data.get("meeting_date", ""),
                "segment_count": len(segments),
                "file": str(f),
            }
        )

    return transcripts


def load_tactiq_index() -> list[dict]:
    ""
    index_path = TACTIQ_RAW / "_meeting_index.json"
    if not index_path.exists():
        log.error(f"Tactiq index not found: {index_path}")
        return []

    data = json.loads(index_path.read_text())
    if isinstance(data, list):
        return data

    return list(data.values())


def cross_reference(attio: list[dict], tactiq: list[dict]) -> dict:
    ""
    duplicates = []
    only_tactiq = []
    only_attio = list(attio)

    matched_attio_ids = set()

    for tq in tactiq:
        tq_date = _parse_date(tq.get("date", ""))
        tq_title = tq.get("title", "")
        tq_id = tq.get("id", "")

        best_match = None
        best_score = 0.0

        for at in attio:
            if at["meeting_id"] in matched_attio_ids:
                continue

            at_date = _parse_date(at.get("date", ""))


            if tq_date and at_date:
                delta = abs((tq_date - at_date).total_seconds())
                if delta > 86400:
                    continue
            elif tq_date or at_date:
                continue


            sim = _title_similarity(tq_title, at.get("title", ""))
            if sim > best_score:
                best_score = sim
                best_match = at

        if best_match and best_score >= 0.75:
            matched_attio_ids.add(best_match["meeting_id"])
            duplicates.append(
                {
                    "tactiq_id": tq_id,
                    "tactiq_title": tq_title,
                    "tactiq_date": tq.get("date", ""),
                    "attio_meeting_id": best_match["meeting_id"],
                    "attio_title": best_match.get("title", ""),
                    "attio_date": best_match.get("date", ""),
                    "attio_segments": best_match.get("segment_count", 0),
                    "title_similarity": round(best_score, 3),
                }
            )
        else:
            only_tactiq.append(
                {
                    "tactiq_id": tq_id,
                    "title": tq_title,
                    "date": tq.get("date", ""),
                }
            )


    unmatched_attio = [at for at in attio if at["meeting_id"] not in matched_attio_ids]

    return {
        "duplicates": duplicates,
        "only_tactiq": only_tactiq,
        "only_attio": [
            {
                "meeting_id": at["meeting_id"],
                "title": at.get("title", ""),
                "date": at.get("date", ""),
            }
            for at in unmatched_attio
        ],
        "stats": {
            "total_attio_with_transcript": len(attio),
            "total_tactiq": len(tactiq),
            "duplicates": len(duplicates),
            "only_tactiq": len(only_tactiq),
            "only_attio": len(unmatched_attio),
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Cross-reference Attio vs Tactiq transcripts")
    parser.add_argument(
        "--dry-run", action="store_true", help="Show matches without writing mapping file"
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S"
    )

    log.info("Loading Attio transcripts...")
    attio = load_attio_transcripts()
    log.info(f"  {len(attio)} Attio transcripts with data")

    log.info("Loading Tactiq index...")
    tactiq = load_tactiq_index()
    log.info(f"  {len(tactiq)} Tactiq meetings")

    log.info("Cross-referencing...")
    mapping = cross_reference(attio, tactiq)

    stats = mapping["stats"]
    log.info("Results:")
    log.info(f"  Duplicates (Attio wins): {stats['duplicates']}")
    log.info(f"  Only Tactiq (keep): {stats['only_tactiq']}")
    log.info(f"  Only Attio (already OK): {stats['only_attio']}")

    if mapping["duplicates"]:
        log.info("Duplicate matches:")
        for d in mapping["duplicates"]:
            log.info(
                f"  [{d['title_similarity']:.2f}] Tactiq: {d['tactiq_title'][:50]} ({d['tactiq_date']}) "
                f"→ Attio: {d['attio_title'][:50]} ({d['attio_date'][:10]}) [{d['attio_segments']} seg]"
            )

    if not args.dry_run:
        out_path = TRANSCRIPTS_DIR / "_attio_tactiq_mapping.json"
        out_path.write_text(json.dumps(mapping, indent=2, default=str))
        log.info(f"Saved mapping → {out_path}")
    else:
        log.info("Dry run, mapping not saved")


if __name__ == "__main__":
    main()

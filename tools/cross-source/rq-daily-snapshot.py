#!/usr/bin/env python3
""














from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from rq_event_store import EventStore
from rq_scoring_v4 import score_all_v4, score_person_v4



_MOTORE = str(_TOOLS_DIR / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F

log = logging.getLogger("rq.daily_snapshot")


def main() -> None:
    parser = argparse.ArgumentParser(description="RQV4 daily score snapshot")
    parser.add_argument(
        "--db", type=str, default=None, help="Path to DB (default: ~/.sbk-data/rq/events.db)"
    )
    parser.add_argument("--dry", action="store_true", help="Dry run: show stats but don't write")
    args = parser.parse_args()




    formato = logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s")
    normali = logging.StreamHandler(sys.stdout)
    normali.setLevel(logging.DEBUG)
    normali.addFilter(lambda r: r.levelno < logging.WARNING)
    normali.setFormatter(formato)
    problemi = logging.StreamHandler(sys.stderr)
    problemi.setLevel(logging.WARNING)
    problemi.setFormatter(formato)
    logging.basicConfig(level=logging.INFO, handlers=[normali, problemi])



    esito = _aggancia() if not args.dry and not os.environ.get("SBK_CODA_RUN") else None





    if not os.environ.get("SBK_CODA_RUN"):
        import un_run_alla_volta

        if chi := un_run_alla_volta.chi_gira():
            log.warning(
                "Snapshot skipped tonight: %s is already running (lock held). The rqv4_snapshot stage of the re-read does it.",
                ", ".join(chi),
            )
            _dichiara(
                esito, "skipped", f"already running {', '.join(chi)}: the re-read takes the snapshot"
            )
            return

    store = EventStore(db_path=args.db)


    if not store.db_path.exists():
        log.warning("Event store DB not found at %s — creating empty DB", store.db_path)
        store.create_db()


    stale = store.get_stale_person_ids()
    log.info("Found %d stale scores to recompute", len(stale))

    if stale and not args.dry:
        _ricalcola(store, stale)
        log.info("Recomputed %d stale scores", len(stale))


    all_pids = store.get_all_person_ids()
    cached = store.get_all_cached_scores()

    if len(all_pids) > 0 and len(cached) < len(all_pids) * 0.5:
        log.info(
            "Cache sparse (%d cached / %d total persons = %.0f%%), running full score_all_v4",
            len(cached),
            len(all_pids),
            len(cached) / len(all_pids) * 100 if all_pids else 0,
        )
        if not args.dry:
            score_all_v4(store=store, use_cache=False)
    else:



        mancanti = persone_mancanti(all_pids, cached)
        log.info(
            "Cache: %d cached / %d total persons, %d missing",
            len(cached),
            len(all_pids),
            len(mancanti),
        )
        if mancanti and not args.dry:
            fatti = _ricalcola(store, mancanti)
            log.info("Computed %d missing scores", fatti)


    if not args.dry:
        snapshot_count = store.snapshot_daily()
        log.info("Snapshot written: %d records", snapshot_count)
    else:
        log.info("[DRY RUN] Would snapshot %d cached scores", len(cached))







    stats = store.stats()
    log.info(
        "Done. Events: %d, Cached scores: %d (%d stale), History entries: %d days",
        stats.get("total_events", 0),
        stats.get("cached_scores", 0),
        stats.get("stale_scores", 0),
        stats.get("history_days", 0),
    )
    _dichiara(
        esito,
        "ok",

        F(
            f"eventi {stats.get('total_events', 0)}, voti {stats.get('cached_scores', 0)}, "
            f"giorni di storia {stats.get('history_days', 0)}",
            f"events {stats.get('total_events', 0)}, scores {stats.get('cached_scores', 0)}, "
            f"days of history {stats.get('history_days', 0)}",
        ),
    )


def persone_mancanti(all_pids: list[str], cached: list[dict]) -> list[str]:
    ""
    in_cache = {str(c.get("person_id")) for c in cached}
    return [pid for pid in all_pids if pid not in in_cache]


def _ricalcola(store: EventStore, pids: list[str]) -> int:
    ""
    from rq_scoring_blocklist import is_blocked, load_blocklist

    blocklist = load_blocklist()
    fatti = 0
    for pid in pids:
        if is_blocked(pid, blocklist):
            continue
        result = score_person_v4(pid, store=store)
        store.update_cache(
            pid,
            {
                "score": result.score,
                "confidence": result.confidence,
                "rel_type": result.rel_type,
                "dunbar_circle": result.dunbar_circle,
                "dims": result.dims,
                "momentum": result.momentum,
                "event_count": result.event_count,
                "last_event_at": result.last_event_at,
                "events_7d": result.events_7d,
                "events_30d": result.events_30d,
                "events_90d": result.events_90d,
            },
        )
        fatti += 1
    return fatti


def _aggancia():
    ""
    try:
        sys.path.insert(0, str(_TOOLS_DIR / "jobs"))
        import jb_auto

        jb_auto.aggancia("com.sbk.score-snapshot")
        return jb_auto.esito

    except Exception:  # noqa: BLE001
        return None


def _dichiara(esito, com_e: str, dettaglio: str) -> None:
    if esito:
        try:
            esito(com_e, dettaglio)
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    main()

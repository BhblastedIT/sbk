#!/usr/bin/env python3
""






















from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

_TOOLS_DIR = Path(__file__).resolve().parent.parent
for _d in (_TOOLS_DIR, Path(__file__).resolve().parent):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

from ll_fatti import normalizza_email, normalizza_linkedin  # noqa: E402

from sbk_config import DATA_ROOT, mark_last_run, safe_write_parquet  # noqa: E402

log = logging.getLogger("lemlist-l1")

LEMLIST_DIR = Path(os.environ.get("SBK_LEMLIST_DIR", str(DATA_ROOT / "lemlist")))


DATE_DA_ATTIVITA = {
    "linkedinVisitDone": "visited_at",
    "linkedinInviteDone": "invited_at",
    "linkedinInviteAccepted": "accepted_at",
    "linkedinSent": "linkedin_sent_at",
    "linkedinReplied": "replied_at",
    "emailsSent": "email_sent_at",
    "emailsOpened": "email_opened_at",
    "emailsReplied": "replied_at",
    "emailsBounced": "email_bounced_at",
    "linkedinWithdrawInvitationDone": "withdrawn_at",
}
COLONNE_DATA = sorted(set(DATE_DA_ATTIVITA.values()))


def _leggi_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def costruisci(cartella: Path) -> tuple[pd.DataFrame, dict]:
    leads_p, act_p = cartella / "leads.parquet", cartella / "activities.parquet"
    if not leads_p.exists():
        raise FileNotFoundError(f"{leads_p} is not there: run tools/lemlist/ll-l0-download.py first")
    leads = pd.read_parquet(leads_p)
    act = pd.read_parquet(act_p) if act_p.exists() else pd.DataFrame(columns=["leadId", "type"])

    campagne = {c["_id"]: c for c in _leggi_json(cartella / "raw" / "campaigns.json", [])}
    membri = {
        m["userId"]: m.get("name") for m in _leggi_json(cartella / "raw" / "team-members.json", [])
    }


    act = act[act["leadId"].notna()].copy()
    act["_col"] = act["type"].map(DATE_DA_ATTIVITA)
    date = (
        act[act["_col"].notna()]
        .groupby(["campaignId", "leadId", "_col"])["createdAt"]
        .min()
        .unstack("_col")
        .reindex(columns=COLONNE_DATA)
    )
    mittenti = (
        act[act["sendUserId"].notna()]
        .groupby(["campaignId", "leadId"])
        .agg(
            sender_ids=("sendUserId", lambda s: "|".join(sorted(set(s)))),
            sender_names=("sendUserName", lambda s: "|".join(sorted({x for x in s if x}))),
        )
    )
    quante = act.groupby(["campaignId", "leadId"]).agg(
        n_activities=("type", "size"), last_activity_at=("createdAt", "max")
    )

    righe = pd.DataFrame(
        {
            "campaign_id": leads["campaignId"],
            "lead_id": leads["_id"],
            "first_name": leads.get("firstName"),
            "last_name": leads.get("lastName"),
            "linkedin_url": leads.get("linkedinUrl", pd.Series(dtype=object)).map(
                normalizza_linkedin
            ),
            "email": leads.get("email", pd.Series(dtype=object)).map(normalizza_email),
            "company": leads.get("companyName"),
            "job_title": leads.get("jobTitle"),
            "country": leads.get("country"),
            "location": leads.get("location"),
            "lead_state": leads.get("state"),
        }
    )
    righe = righe.join(date, on=["campaign_id", "lead_id"])
    righe = righe.join(mittenti, on=["campaign_id", "lead_id"])
    righe = righe.join(quante, on=["campaign_id", "lead_id"])
    righe["n_activities"] = righe["n_activities"].fillna(0).astype(int)

    def _camp(cid, campo):
        return (campagne.get(cid) or {}).get(campo)

    righe.insert(1, "campaign_name", righe["campaign_id"].map(lambda c: _camp(c, "name")))
    righe.insert(2, "campaign_status", righe["campaign_id"].map(lambda c: _camp(c, "status")))
    righe.insert(
        3, "campaign_created_at", righe["campaign_id"].map(lambda c: _camp(c, "createdAt"))
    )
    righe.insert(
        4, "campaign_creator", righe["campaign_id"].map(lambda c: membri.get(_camp(c, "createdBy")))
    )
    for c in COLONNE_DATA + ["last_activity_at"]:
        righe[c] = righe[c].where(righe[c].notna(), None)

    senza_lead = int((~act["leadId"].isin(leads["_id"])).sum())
    sommario = {
        "quando": datetime.now(UTC).isoformat(timespec="seconds"),
        "righe": len(righe),
        "campagne": int(righe["campaign_id"].nunique()),
        "persone_distinte_per_linkedin": int(righe["linkedin_url"].nunique()),
        "con_linkedin": int(righe["linkedin_url"].notna().sum()),
        "con_email": int(righe["email"].notna().sum()),
        "invitati": int(righe["invited_at"].notna().sum()),
        "accettati": int(righe["accepted_at"].notna().sum()),
        "risposte": int(righe["replied_at"].notna().sum()),
        "attivita_senza_lead": senza_lead,
        "per_campagna_e_mittente": {
            f"{k[0]} · {k[1]}": int(v)
            for k, v in righe.fillna({"sender_names": "(no activity)"})
            .groupby(["campaign_name", "sender_names"])
            .size()
            .items()
        },
    }
    return righe, sommario


def main() -> int:
    ap = argparse.ArgumentParser(description="Lemlist L1: persone x campagne")
    ap.add_argument("--dir", type=Path, default=LEMLIST_DIR)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--incremental",
        action="store_true",
        help="accepted for the chain: redoes everything, it is small",
    )
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    try:
        righe, sommario = costruisci(a.dir)
    except FileNotFoundError as e:
        log.warning("%s — salto", e)
        return 0
    log.info(
        "lemlist L1: %s",
        json.dumps({k: v for k, v in sommario.items() if k != "per_campagna_e_mittente"}),
    )
    for k, v in sommario["per_campagna_e_mittente"].items():
        log.info("  %s: %d", k, v)
    if a.dry_run:
        log.info("DRY RUN, nothing written")
        return 0
    out = a.dir / "processed"
    out.mkdir(parents=True, exist_ok=True)
    safe_write_parquet(righe, out / "leads-lemlist.parquet")
    (out / "_lemlist_summary.json").write_text(
        json.dumps(sommario, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    mark_last_run("lemlist-l1")
    return 0


if __name__ == "__main__":
    sys.exit(main())

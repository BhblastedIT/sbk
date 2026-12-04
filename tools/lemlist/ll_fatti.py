""



























from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

import pandas as pd

ATTR_LINKEDIN = ("contact.linkedin_url", "contact.linkedin")
ATTR_EMAIL = ("contact.email", "contact.personal_email", "contact.email_work")

EVENTI = (
    ("relationship.lemlist_invited", "invited_at"),
    ("relationship.lemlist_accepted", "accepted_at"),
    ("relationship.lemlist_replied", "replied_at"),
    ("relationship.lemlist_emailed", "email_sent_at"),
)


def normalizza_linkedin(url) -> str | None:
    if not url or not isinstance(url, str):
        return None
    m = re.search(r"linkedin\.com/in/([^/?#\s]+)", url.strip(), re.I)
    if not m:
        return None
    slug = unquote(m.group(1)).strip().lower().rstrip("/")
    return f"https://www.linkedin.com/in/{slug}" if slug else None


def normalizza_email(e) -> str | None:
    if not e or not isinstance(e, str):
        return None
    e = e.strip().lower()
    return e if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e) else None


@dataclass(frozen=True)
class FattoLemlist:
    entity_id: str
    attribute: str
    value: str
    valid_from: str | None
    record_id: str
    aggancio: str


def indice_kb(cartella_persone: Path) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    ""
    per_url: dict[str, set[str]] = defaultdict(set)
    per_email: dict[str, set[str]] = defaultdict(set)
    if not cartella_persone.exists():
        return per_url, per_email
    for f in cartella_persone.glob("*.json"):
        try:
            e = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        eid = e.get("entity_id") or f.stem
        for x in e.get("facts") or []:
            a = x.get("attribute")
            if x.get("expired_at") or x.get("valid_to"):
                continue
            if a in ATTR_LINKEDIN:
                u = normalizza_linkedin(x.get("value"))
                if u:
                    per_url[u].add(eid)
            elif a in ATTR_EMAIL:
                m = normalizza_email(x.get("value"))
                if m:
                    per_email[m].add(eid)
    return per_url, per_email


def _testo(v) -> str | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    return s or None


def fatti(
    leads: pd.DataFrame,
    per_url: dict[str, set[str]],
    per_email: dict[str, set[str]],
) -> tuple[list[FattoLemlist], dict]:
    ""
    conti = defaultdict(int)
    out: list[FattoLemlist] = []
    for r in leads.itertuples(index=False):
        conti["righe"] += 1
        url = normalizza_linkedin(getattr(r, "linkedin_url", None))
        mail = normalizza_email(getattr(r, "email", None))
        eid, come = None, None
        if url and len(per_url.get(url, ())) == 1:
            eid, come = next(iter(per_url[url])), "linkedin"
        elif url and len(per_url.get(url, ())) > 1:
            conti["url_ambiguo"] += 1
        if eid is None and mail:
            n = len(per_email.get(mail, ()))
            if n == 1:
                eid, come = next(iter(per_email[mail])), "email"
            elif n > 1:
                conti["email_ambigua"] += 1
        if eid is None:
            conti["fuori_dal_kb"] += 1
            continue
        conti[f"agganciate_{come}"] += 1
        campagna = _testo(getattr(r, "campaign_name", None)) or _testo(r.campaign_id)
        mittente = _testo(getattr(r, "sender_names", None))
        valore = f"{campagna} · da {mittente.replace('|', ', ')}" if mittente else campagna
        rid = f"{r.campaign_id}:{r.lead_id}"

        def _data(col):
            v = _testo(getattr(r, col, None))
            return v[:10] if v else None

        inizio = _data("invited_at") or _data("campaign_created_at")
        out.append(FattoLemlist(eid, "relationship.lemlist_campaign", valore, inizio, rid, come))
        for attr, col in EVENTI:
            d = _data(col)
            if d:
                out.append(FattoLemlist(eid, attr, valore, d, rid, come))
    conti["fatti"] = len(out)
    conti["persone"] = len({f.entity_id for f in out})
    return out, dict(conti)

""



















from __future__ import annotations

import re


_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


_SENZA = ("null", "n/a", "none", "", "immediately", "immediatamente", "subito")


def normalize_deadline(raw_deadline: str | None, doc_date: str = "") -> str | None:
    ""
    if not raw_deadline:
        return None

    dl = str(raw_deadline).strip()
    if dl.lower() in _SENZA:
        return None

    m = _ISO_DATE_RE.search(dl)
    if m:
        return m.group(1)

    try:
        from dateutil import parser as dateutil_parser

        ref_date = None
        if doc_date:
            try:
                ref_date = dateutil_parser.parse(str(doc_date)[:10])
            except (ValueError, TypeError, OverflowError):
                pass


        if ref_date is None:
            return None

        parsed = dateutil_parser.parse(dl, default=ref_date, fuzzy=True)


        if parsed and parsed.date() >= ref_date.date():
            return parsed.strftime("%Y-%m-%d")
    except (ValueError, TypeError, OverflowError, ImportError):
        pass

    return None

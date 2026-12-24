#!/usr/bin/env python3
""


















from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casi_veri  # noqa: E402


_CASI = casi_veri.leggi("test_incremento") or {}
FUSA = _CASI.get("FUSA_ID", "person_assente_1")
CANON = _CASI.get("CANONICO_ID", "person_assente_2")

STORE_VERO = Path.home() / ".sbk-data" / "knowledge"
ARCHIVIATA = STORE_VERO / "archive" / "merged" / f"{FUSA}.json"
CANONICO = STORE_VERO / "entities" / "person" / f"{CANON}.json"
OUT_DIR = STORE_VERO / "test-fixtures" / "incremento"

CUTOFF = "2000-01-01"

_DATE_FIELDS = ("created_at", "ingested_at", "first_seen", "valid_from")


def _fact_birth(f: dict) -> str:
    for k in _DATE_FIELDS:
        v = f.get(k)
        if v:
            return str(v)[:10]
    return ""


def main() -> int:
    if not (ARCHIVIATA.exists() and CANONICO.exists()):
        print("real case not on this disk: nothing to freeze")
        return 1
    fusa = json.loads(ARCHIVIATA.read_text(encoding="utf-8"))
    canonico = json.loads(CANONICO.read_text(encoding="utf-8"))








    chiavi_fusa = {(f.get("attribute"), str(f.get("value"))) for f in fusa.get("facts", [])}
    tenuti, tolti_gemelli = [], 0
    for f in canonico.get("facts", []):
        if f.get("source_entity_id") == FUSA:
            tolti_gemelli += 1
            continue
        if (f.get("attribute"), str(f.get("value"))) in chiavi_fusa:
            tolti_gemelli += 1
            continue
        tenuti.append(f)



    email_key = next(f for f in fusa.get("facts", []) if f.get("attribute") == "contact.email")
    dup = dict(email_key)
    dup["fact_id"] = "dupfix-email"
    dup["entity_id"] = CANON
    dup.pop("source_entity_id", None)
    canonico["facts"] = tenuti + [dup]
    tolti_spostati = 0
    dup_storici = 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{FUSA}.json").write_text(
        json.dumps(fusa, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (OUT_DIR / f"{CANON}.json").write_text(
        json.dumps(canonico, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(
        f"congelate in {OUT_DIR}: fusa {len(fusa.get('facts', []))} fatti; canonico {len(tenuti)}"
        f" (via {tolti_spostati} spostati-di-allora, {tolti_gemelli} gemelli post-{CUTOFF};"
        f" duplicati storici rimasti: {dup_storici})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""History of the speaker names SBK wrote into Plaud transcripts and of the voices it enrolled, one JSON line per
write in <data root>/plaud/write_history.jsonl, so a rename can be looked up and reverted.

Usage: uv run python tools/plaud/pl_write_history.py [show]
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_DIR = Path(os.environ.get("SBK_DATA_ROOT") or Path.home() / ".sbk-data") / "plaud"
HISTORY_PATH = _DIR / "write_history.jsonl"

ESITO_IN_CORSO, ESITO_FATTO, ESITO_ERRORE = "in_corso", "fatto", "errore"

KIND_RILETTA = "riletta"

NON_SCRITTURE = ("esito", "ritorno", KIND_RILETTA)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def record_write(
    file_id: str,
    ops: dict[str, dict[str, str]],
    sources: list[str],
    *,
    note_title: str | None = None,
    copia_grezzo: str | None = None,
    copia_rifinito: str | None = None,
    esito: str | None = None,
    ts: str | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    ""



    entry: dict[str, Any] = {
        "ts": ts or _now_iso(),
        "kind": "rename",
        "file_id": file_id,
        "note_title": note_title,
        "sources": sources,
        "ops": ops,
    }
    for k, v in (
        ("copia_grezzo", copia_grezzo),
        ("copia_rifinito", copia_rifinito),
        ("esito", esito),
    ):
        if v is not None:
            entry[k] = v
    _append(entry, path)
    return entry


def record_rows(
    file_id: str,
    righe_per_slot: dict[str, dict[str, Any]],
    fonti: list[str],
    *,
    copia_grezzo: str | None = None,
    copia_rifinito: str | None = None,
    esito: str = ESITO_IN_CORSO,
    ts: str | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    ""



    entry = {
        "ts": ts or _now_iso(),
        "kind": "segment_relabel",
        "versione": 2,
        "file_id": file_id,
        "righe_per_slot": righe_per_slot,
        "fonti": fonti,
        "copia_grezzo": copia_grezzo,
        "copia_rifinito": copia_rifinito,
        "esito": esito,
    }
    _append(entry, path)
    return entry


def record_esito(
    file_id: str,
    voce_ts: str,
    esito: str,
    *,
    dettaglio: str | None = None,
    ts: str | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    ""
    entry = {
        "ts": ts or _now_iso(),
        "kind": "esito",
        "file_id": file_id,
        "voce_ts": voce_ts,
        "esito": esito,
        "dettaglio": dettaglio,
    }
    _append(entry, path)
    return entry


def record_ritorno(
    file_id: str,
    voce_ts: str,
    fonti: list[str],
    *,
    copia_grezzo: str | None = None,
    copia_rifinito: str | None = None,
    ts: str | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    ""

    entry = {
        "ts": ts or _now_iso(),
        "kind": "ritorno",
        "file_id": file_id,
        "voce_ts": voce_ts,
        "fonti": fonti,
        "copia_grezzo": copia_grezzo,
        "copia_rifinito": copia_rifinito,
        "esito": ESITO_IN_CORSO,
    }
    _append(entry, path)
    return entry


def record_riletta(
    file_id: str,
    voce_ts: str,
    *,
    ts: str | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    ""

    entry = {
        "ts": ts or _now_iso(),
        "kind": KIND_RILETTA,
        "file_id": file_id,
        "voce_ts": voce_ts,
    }
    _append(entry, path)
    return entry


def revert_rows(entry: dict[str, Any]) -> list[dict[str, Any]]:
    ""


    per_slot = entry.get("righe_per_slot")
    if entry.get("kind") != "segment_relabel" or not isinstance(per_slot, dict):
        return []
    out: list[dict[str, Any]] = []
    for slot, s in per_slot.items():
        for r in (s or {}).get("righe") or []:
            out.append(
                {
                    "slot": slot,
                    "start_time": r.get("start_time"),
                    "end_time": r.get("end_time"),
                    "segment_uid": r.get("segment_uid"),
                    "speaker_ora": r.get("dopo"),
                    "nome": r.get("prima"),
                }
            )
    return out


def scritture_valide(voci: list[Any]) -> list[tuple[int, dict[str, Any]]]:
    ""










    esiti: dict[tuple[Any, Any], Any] = {}
    disfatte: set[tuple[Any, Any]] = set()
    for w in voci:
        if not isinstance(w, dict) or not w.get("voce_ts"):
            continue
        if w.get("kind") == "esito":
            esiti[(w.get("file_id"), w["voce_ts"])] = w.get("esito")
        elif w.get("kind") == "ritorno":
            disfatte.add((w.get("file_id"), w["voce_ts"]))
    out: list[tuple[int, dict[str, Any]]] = []
    for n, w in enumerate(voci):
        if not isinstance(w, dict) or w.get("kind") in NON_SCRITTURE:
            continue
        chiave = (w.get("file_id"), w.get("ts"))
        if chiave in disfatte:
            continue
        if esiti.get(chiave, w.get("esito")) not in (None, ESITO_FATTO):
            continue
        out.append((n, w))
    return out


def scritture_nostre(voci: list[Any]) -> list[tuple[int, dict[str, Any], bool]]:
    ""









    sicure = {n for n, _ in scritture_valide(voci)}
    disfatte = scritture_disfatte(voci)
    out: list[tuple[int, dict[str, Any], bool]] = []
    for n, w in enumerate(voci):
        if not isinstance(w, dict) or w.get("kind") in NON_SCRITTURE:
            continue
        if (w.get("file_id"), w.get("ts")) in disfatte:
            continue
        out.append((n, w, n in sicure))
    return out


def rinomine_di_voce(w: Any) -> dict[str, dict[str, Any]]:
    ""







    if not isinstance(w, dict) or "righe_per_slot" in w or w.get("kind") in NON_SCRITTURE:
        return {}
    ops = w.get("ops")
    if not isinstance(ops, dict):
        return {}
    return {str(slot): op for slot, op in ops.items() if isinstance(op, dict) and op.get("new")}


def _epoca(ts: Any) -> float | None:
    try:
        return datetime.fromisoformat(str(ts)).timestamp()
    except ValueError:
        return None


def scritture_disfatte(voci: list[Any]) -> set[tuple[Any, Any]]:
    ""


    esiti: dict[tuple[Any, Any], Any] = {}
    for w in voci:
        if isinstance(w, dict) and w.get("kind") == "esito" and w.get("voce_ts"):
            esiti[(w.get("file_id"), w["voce_ts"])] = w.get("esito")
    out: set[tuple[Any, Any]] = set()
    for w in voci:
        if not isinstance(w, dict) or w.get("kind") != "ritorno" or not w.get("voce_ts"):
            continue
        if esiti.get((w.get("file_id"), w.get("ts")), w.get("esito")) in (None, ESITO_FATTO):
            out.add((w.get("file_id"), w["voce_ts"]))
    return out


def piano_ritorno(
    file_id: str, storia: list[dict[str, Any]], registro_copie: list[Any]
) -> dict[str, Any] | None:
    ""











    disfatte = scritture_disfatte(storia)
    voci = [
        e
        for e in storia
        if isinstance(e, dict)
        and e.get("file_id") == file_id
        and e.get("kind") in ("rename", "segment_relabel")
        and (file_id, e.get("ts")) not in disfatte
    ]
    if not voci:
        return None
    v = voci[-1]
    grezzo = v.get("copia_grezzo") or v.get("backup_raw")
    rifinito = v.get("copia_rifinito") or v.get("backup_polish")
    if not grezzo:
        limite = _epoca(v.get("ts"))
        copie = [
            r
            for r in registro_copie
            if getattr(r, "file_id", None) == file_id
            and limite is not None
            and float(getattr(r, "ts", 0) or 0) <= limite
        ]
        crude = [r for r in copie if (getattr(r, "meta", None) or {}).get("fonte") in (None, "raw")]
        if crude:
            ultima = max(crude, key=lambda r: float(r.ts))
            grezzo = ultima.backup_path
            rif = [
                r
                for r in copie
                if (getattr(r, "meta", None) or {}).get("fonte") == "polish"
                and float(r.ts) >= float(ultima.ts)
            ]
            if rif and not rifinito:
                rifinito = max(rif, key=lambda r: float(r.ts)).backup_path
    return {
        "file_id": file_id,
        "voce_ts": v.get("ts"),
        "kind": v.get("kind"),
        "copia_grezzo": grezzo,
        "copia_rifinito": rifinito,
    }


def record_enroll(
    file_id: str,
    enrolled: list[dict[str, Any]],
    *,
    ts: str | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    ""
    entry = {
        "ts": ts or _now_iso(),
        "kind": "enroll",
        "file_id": file_id,
        "enrolled": enrolled,
    }
    _append(entry, path)
    return entry


def revert_rename_ops(entry: dict[str, Any]) -> dict[str, str]:
    ""
    if entry.get("kind") != "rename":
        return {}
    return {sid: op["old"] for sid, op in entry.get("ops", {}).items() if "old" in op}


def load_history(path: Path | None = None) -> list[dict[str, Any]]:
    p = path or HISTORY_PATH
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def last_write_for(file_id: str, path: Path | None = None) -> dict[str, Any] | None:
    ""
    hits = [
        e for e in load_history(path) if e.get("kind") == "rename" and e.get("file_id") == file_id
    ]
    return hits[-1] if hits else None


def _append(entry: dict[str, Any], path: Path | None = None) -> None:
    p = path or HISTORY_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    import argparse



    import sys as _sys_aiuto
    from pathlib import Path as _Path_aiuto

    _sys_aiuto.path.append(str(_Path_aiuto(__file__).resolve().parents[1] / "secondbrain"))
    from sb_lingua import F

    _ap = argparse.ArgumentParser(
        description=F(
            __doc__,
            "History of the speaker names written into Plaud transcripts and of the enrolled voices, one JSON line per write, so a rename can be looked up and reverted.",
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _ap.add_argument("command", nargs="?", choices=["show"], help="show: print every entry")
    if _ap.parse_args().command == "show":
        for e in load_history():
            if e.get("kind") == "rename":
                ops = ", ".join(f"{k}:{v['old']}->{v['new']}" for k, v in e["ops"].items())
                print(f"{e['ts']} {e['file_id'][:12]} [{'+'.join(e['sources'])}] {ops}")
            elif e.get("kind") == "segment_relabel":
                per_slot = e.get("righe_per_slot") or {}
                righe = ", ".join(
                    f"{k}:{len((v or {}).get('righe') or [])} righe" for k, v in per_slot.items()
                )
                print(
                    f"{e['ts']} {e['file_id'][:12]} LINE BY LINE [{'+'.join(e.get('fonti') or [])}] {righe}"
                )
            elif e.get("kind") in ("esito", "ritorno"):
                print(
                    f"{e['ts']} {e['file_id'][:12]} {e['kind'].upper()} {e.get('esito')} di {e.get('voce_ts')}"
                )
            elif e.get("kind") == KIND_RILETTA:
                print(f"{e['ts']} {e['file_id'][:12]} REREAD the write of {e.get('voce_ts')}")
            else:
                print(f"{e['ts']} {e['file_id'][:12]} ENROLL {e.get('enrolled')}")
    else:
        print(f"Write history: {HISTORY_PATH}")
        print(f"Entries: {len(load_history())}")

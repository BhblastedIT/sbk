#!/usr/bin/env python3
""






























































import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

try:
    import pandas as pd
except ImportError:
    print("pip install pandas pyarrow requests")
    sys.exit(1)



_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from datetime import UTC, datetime, timedelta

import dati_propri  # noqa: E402
from attio import at_spazi  # noqa: E402

from sbk_config import (
    DATA_ROOT,
    compute_record_hash,
    get_last_run,
    load_record_hashes,
    mark_last_run,
    safe_write_parquet,
    save_record_hashes,
)





SPAZI = at_spazi.spazi()
WORKSPACES: dict[str, tuple[str, Path]] = {
    s.chiave: (s.nome, DATA_ROOT / s.cartella) for s in SPAZI
}


_SPAZIO_PREDEFINITO: str = dati_propri.carica(
    "at-l0-download", "SPAZIO_PREDEFINITO", "", facoltativa=True
) or next(iter(WORKSPACES), "")
WORKSPACE = os.environ.get("SBK_ATTIO_WORKSPACE", _SPAZIO_PREDEFINITO)
if WORKSPACE not in WORKSPACES:
    sys.exit(f"unknown Attio workspace: {WORKSPACE} (known: {', '.join(WORKSPACES)})")
SPAZIO = at_spazi.per_chiave(WORKSPACE, SPAZI)
ATTIO_DIR = WORKSPACES[WORKSPACE][1]

MARCA = SPAZIO.marca

METADATA_DIR = ATTIO_DIR / "metadata"
LOOKUPS_DIR = ATTIO_DIR / "lookups"
TRANSCRIPTS_DIR = ATTIO_DIR / "transcripts"
BASE_URL = "https://api.attio.com/v2"
MULTI_SEP = "|||"

log = logging.getLogger("at-l0-download")


def chiave_api() -> str | None:
    ""






    if SPAZIO.variabile_ambiente:
        key = os.environ.get(SPAZIO.variabile_ambiente)
        if key:
            return key
    try:
        from secrets_adapter import get_secret

        return get_secret(at_spazi.SERVIZIO_PORTACHIAVI, SPAZIO.portachiavi) or None

    except Exception as e:  # noqa: BLE001
        log.warning(f"Keychain not read for '{WORKSPACE}': {type(e).__name__}")
        return None


def get_api_key() -> str:
    ""
    key = chiave_api()
    if key:
        return key
    log.error(
        f"Attio key for '{WORKSPACE}' missing "
        f"(Keychain {at_spazi.SERVIZIO_PORTACHIAVI}/{SPAZIO.portachiavi})"
    )
    sys.exit(1)


def _ricevuta_chiave(presente: bool) -> None:
    ""

    ATTIO_DIR.mkdir(parents=True, exist_ok=True)
    (ATTIO_DIR / "_chiave.json").write_text(
        json.dumps(
            {
                "spazio": SPAZIO.nome,
                "chiave": "presente" if presente else "assente",
                "portachiavi": f"{at_spazi.SERVIZIO_PORTACHIAVI}/{SPAZIO.portachiavi}",
                "at": datetime.now(UTC).isoformat(),
            },
            indent=2,
        )
    )


def _gia_scaricato() -> bool:
    ""
    return (ATTIO_DIR / "call-recordings.parquet").exists() or (
        ATTIO_DIR / "meetings.parquet"
    ).exists()





REQUEST_TIMEOUT = 30



MAX_PAGES = 100_000


def _pagina_ripetuta(prima: list | None, adesso: list) -> bool:
    ""

    return bool(prima) and bool(adesso) and prima[0].get("id") == adesso[0].get("id")


MAX_RETRIES = 5
DEFAULT_WORKERS = 6


def _retry_after_seconds(resp: requests.Response, attempt: int) -> float:
    ""





    ra = resp.headers.get("Retry-After")
    if ra:
        try:
            return min(float(ra), 60.0)
        except ValueError:
            pass
    return min(2.0**attempt, 60.0)


class AttioClient:
    def __init__(self, api_key: str):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
        )

    def _request(self, method: str, path: str, *, params: dict = None, body: dict = None) -> dict:
        ""




        url = f"{BASE_URL}{path}"
        for attempt in range(MAX_RETRIES):
            try:
                if method == "GET":
                    r = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
                else:
                    r = self.session.post(url, json=body or {}, timeout=REQUEST_TIMEOUT)
                if r.status_code in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES - 1:
                    wait = _retry_after_seconds(r, attempt)
                    log.warning(
                        f"{method} {path} -> {r.status_code}, retry {attempt + 1}/{MAX_RETRIES} in {wait:.1f}s"
                    )
                    time.sleep(wait)
                    continue
                r.raise_for_status()
                return r.json()
            except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as e:
                if attempt < MAX_RETRIES - 1:
                    wait = 5 * (attempt + 1)
                    log.warning(
                        f"Timeout/connection on {method} {path}, retry {attempt + 1}/{MAX_RETRIES} in {wait}s: {e}"
                    )
                    time.sleep(wait)
                else:
                    raise

    def _get(self, path: str, params: dict = None) -> dict:
        return self._request("GET", path, params=params)

    def _post(self, path: str, body: dict = None) -> dict:
        return self._request("POST", path, body=body)



    def list_records(self, object_slug: str, page_size: int = 100) -> list:
        ""
        all_records = []
        offset = 0
        prima = None

        for _page in range(MAX_PAGES):
            body = {"limit": page_size, "offset": offset}
            resp = self._post(f"/objects/{object_slug}/records/query", body)
            data = resp.get("data", [])
            if _pagina_ripetuta(prima, data):
                raise RuntimeError(
                    f"{object_slug}: page repeated at offset {offset}, listing stopped"
                )
            prima = data
            all_records.extend(data)
            log.info(
                f"  {object_slug}: page {_page + 1}, got {len(data)} (total {len(all_records)})"
            )

            if len(data) < page_size:
                break
            offset += page_size
            time.sleep(0.3)
        else:
            raise RuntimeError(
                f"{object_slug}: cap of {MAX_PAGES} pages reached, incomplete list"
            )

        return all_records

    def list_lists(self) -> list:
        ""
        resp = self._get("/lists")
        return resp.get("data", [])

    def list_entries(self, list_id: str, page_size: int = 100) -> list:
        ""
        all_entries = []
        offset = 0
        prima = None

        for _page in range(MAX_PAGES):
            body = {"limit": page_size, "offset": offset}
            resp = self._post(f"/lists/{list_id}/entries/query", body)
            data = resp.get("data", [])
            if _pagina_ripetuta(prima, data):
                raise RuntimeError(
                    f"list {list_id}: page repeated at offset {offset}, listing stopped"
                )
            prima = data
            all_entries.extend(data)

            if len(data) < page_size:
                break
            offset += page_size
            time.sleep(0.3)
        else:
            raise RuntimeError(
                f"list {list_id}: cap of {MAX_PAGES} pages reached, incomplete list"
            )

        return all_entries

    def get_record(self, object_slug: str, record_id: str) -> dict:
        ""
        resp = self._get(f"/objects/{object_slug}/records/{record_id}")
        return resp.get("data", {})



    def list_notes(self, page_size: int = 50) -> list:
        ""
        all_notes = []
        offset = 0
        prima = None

        for _page in range(MAX_PAGES):
            resp = self._get("/notes", params={"limit": page_size, "offset": offset})
            data = resp.get("data", [])
            if _pagina_ripetuta(prima, data):
                raise RuntimeError(f"notes: page repeated at offset {offset}, listing stopped")
            prima = data
            all_notes.extend(data)

            if len(data) < page_size:
                break
            offset += page_size
            time.sleep(0.3)
        else:
            raise RuntimeError(f"notes: cap of {MAX_PAGES} pages reached, incomplete list")

        return all_notes



    def list_meetings(self, page_size: int = 50) -> list:
        ""
        all_meetings = []
        cursor = None
        visti: set[str] = set()

        for _page in range(MAX_PAGES):
            params = {"limit": page_size}
            if cursor:
                params["cursor"] = cursor
            resp = self._get("/meetings", params=params)
            data = resp.get("data", [])
            all_meetings.extend(data)

            pagination = resp.get("pagination", {})
            cursor = pagination.get("next_cursor")


            if not cursor:
                break
            if cursor in visti:
                raise RuntimeError("list_meetings: repeated cursor, listing stopped")
            visti.add(cursor)
            time.sleep(0.3)
            log.info(f"  meetings: page {_page + 1}, got {len(data)} (total {len(all_meetings)})")
        else:
            raise RuntimeError(f"list_meetings: reached MAX_PAGES={MAX_PAGES}, list truncated")

        return all_meetings



    def get_call_recordings(self, meeting_id: str) -> list:
        ""
        out: list = []
        cursor = None
        visti: set[str] = set()
        try:
            for _page in range(MAX_PAGES):
                params = {"cursor": cursor} if cursor else None
                resp = self._get(f"/meetings/{meeting_id}/call_recordings", params=params)
                out.extend(resp.get("data", []))
                cursor = (resp.get("pagination") or {}).get("next_cursor")
                if not cursor:
                    return out
                if cursor in visti:
                    raise RuntimeError(f"call_recordings {meeting_id}: repeated cursor")
                visti.add(cursor)
            raise RuntimeError(f"call_recordings {meeting_id}: reached MAX_PAGES")
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                return out
            raise

    def get_call_recording(self, meeting_id: str, recording_id: str) -> "dict | None":
        ""





        try:
            resp = self._get(f"/meetings/{meeting_id}/call_recordings/{recording_id}")
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                return None
            raise
        data = resp.get("data", resp) if isinstance(resp, dict) else None
        return data if isinstance(data, dict) else None

    def get_transcript(self, meeting_id: str, recording_id: str) -> "dict | None":
        ""




        all_segments = []
        raw_text_parts = []
        base_data = None

        try:
            cursor = None
            for _page in range(MAX_PAGES):
                params = {}
                if cursor:
                    params["cursor"] = cursor
                resp = self._get(
                    f"/meetings/{meeting_id}/call_recordings/{recording_id}/transcript",
                    params=params,
                )
                data = resp.get("data", resp)

                if base_data is None:
                    base_data = data


                segments = data.get("transcript", data.get("segments", data.get("entries", [])))
                all_segments.extend(segments)


                if data.get("raw_transcript"):
                    raw_text_parts.append(data["raw_transcript"])


                pagination = resp.get("pagination", {})
                next_cursor = pagination.get("next_cursor")
                if not next_cursor or len(segments) == 0:
                    break
                if next_cursor == cursor:
                    raise RuntimeError(f"transcript {recording_id}: repeated cursor")
                cursor = next_cursor
                time.sleep(0.3)

            else:
                raise RuntimeError(f"transcript {recording_id}: reached MAX_PAGES, truncated")

            if base_data is None:
                return None


            if "transcript" in base_data:
                base_data["transcript"] = all_segments
            elif "segments" in base_data:
                base_data["segments"] = all_segments
            elif "entries" in base_data:
                base_data["entries"] = all_segments
            else:
                base_data["transcript"] = all_segments

            if raw_text_parts:
                base_data["raw_transcript"] = "\n".join(raw_text_parts)

            if len(all_segments) >= 1000 and _page > 0:
                log.info(
                    f"  Transcript {recording_id}: paginated {_page + 1} pages, {len(all_segments)} total segments"
                )

            return base_data

        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                return None
            raise



    def list_tasks(self, page_size: int = 500) -> list:
        ""




        tutti = []
        offset = 0
        prima = None
        for _page in range(MAX_PAGES):
            resp = self._get("/tasks", params={"limit": page_size, "offset": offset})
            data = resp.get("data", [])
            if _pagina_ripetuta(prima, data):
                raise RuntimeError(f"tasks: page repeated at offset {offset}, listing stopped")
            prima = data
            tutti.extend(data)
            if len(data) < page_size:
                break
            offset += page_size
            time.sleep(0.3)
        else:
            raise RuntimeError(f"tasks: cap of {MAX_PAGES} pages reached, incomplete list")
        return tutti



    def get_object_attributes(self, object_slug: str) -> list:
        ""
        resp = self._get(f"/objects/{object_slug}/attributes")
        return resp.get("data", [])

    def get_select_options(self, object_id: str, attribute_id: str) -> list:
        ""
        try:
            resp = self._get(f"/objects/{object_id}/attributes/{attribute_id}/options")
            return resp.get("data", [])
        except requests.HTTPError:
            return []

    def get_statuses(self, object_id: str, attribute_id: str) -> list:
        ""
        try:
            resp = self._get(f"/objects/{object_id}/attributes/{attribute_id}/statuses")
            return resp.get("data", [])
        except requests.HTTPError:
            return []

    def get_workspace_members(self) -> list:
        ""
        resp = self._get("/workspace_members")
        return resp.get("data", [])





def _extract_single_value(item: dict) -> str | None:
    ""
    if not isinstance(item, dict):
        return str(item) if item is not None else None

    attr_type = item.get("attribute_type", "")


    if "value" in item:
        return item["value"]


    if "first_name" in item:
        return f"{item.get('first_name', '')} {item.get('last_name', '')}".strip()
    if "full_name" in item:
        return item["full_name"]


    if "email_address" in item:
        return item["email_address"]
    if "original_email_address" in item:
        return item["original_email_address"]


    if "domain" in item:
        return item["domain"]


    if "phone_number" in item:
        return item["phone_number"]


    if "option" in item:
        opt = item["option"]
        if isinstance(opt, dict):
            return opt.get("title", str(opt))
        return str(opt)


    if "status" in item:
        status = item["status"]
        if isinstance(status, dict):
            return status.get("title", str(status))
        return str(status)


    if "currency_value" in item:
        return item["currency_value"]


    if "target_object" in item:
        return item.get("target_record_id")


    if "referenced_actor_type" in item:
        return item.get("referenced_actor_id")


    if "interaction_type" in item:
        return item.get("interacted_at")


    if "title" in item:
        return item["title"]

    return str(item)


def flatten_attio_values(values: dict) -> dict:
    ""








    flat = {}
    for attr_slug, val_list in values.items():
        if not val_list:
            flat[attr_slug] = None
            continue

        if not isinstance(val_list, list):
            flat[attr_slug] = val_list
            continue


        first = val_list[0]
        if isinstance(first, dict) and "line_1" in first:
            parts = [
                first.get("line_1", ""),
                first.get("locality", ""),
                first.get("region", ""),
                first.get("country_code", ""),
            ]
            flat[attr_slug] = ", ".join(p for p in parts if p)
            lat = first.get("latitude")
            lon = first.get("longitude")
            if lat is not None:
                flat[f"{attr_slug}_lat"] = lat
            if lon is not None:
                flat[f"{attr_slug}_lon"] = lon
            continue


        extracted = [_extract_single_value(item) for item in val_list]
        extracted = [v for v in extracted if v is not None]

        if len(extracted) == 0:
            flat[attr_slug] = None
        elif len(extracted) == 1:
            flat[attr_slug] = extracted[0]
        else:
            flat[attr_slug] = MULTI_SEP.join(str(v) for v in extracted)

    return flat


def records_to_df(records: list, object_slug: str) -> pd.DataFrame:
    ""
    rows = []
    for rec in records:
        row = {
            "record_id": rec["id"]["record_id"],
            "created_at": rec.get("created_at"),
            "web_url": rec.get("web_url"),
        }
        values = rec.get("values", {})
        row.update(flatten_attio_values(values))
        rows.append(row)

    df = pd.DataFrame(rows)
    log.info(f"{object_slug}: {len(df)} records, {len(df.columns)} columns")
    return df


def entries_to_df(entries: list, list_name: str) -> pd.DataFrame:
    ""
    rows = []
    for entry in entries:
        row = {
            "entry_id": entry["id"]["entry_id"],
            "parent_record_id": entry.get("parent_record_id"),
            "parent_object": entry.get("parent_object"),
            "created_at": entry.get("created_at"),
        }
        values = entry.get("entry_values", entry.get("values", {}))
        row.update(flatten_attio_values(values))
        rows.append(row)

    df = pd.DataFrame(rows)
    log.info(f"List '{list_name}': {len(df)} entries, {len(df.columns)} columns")
    return df









_GIA_PRESENTI = {"chiesti": 0, "uguali": 0}


def _conta_gia_presenti(chiesti: int, uguali: int) -> None:
    _GIA_PRESENTI["chiesti"] += chiesti
    _GIA_PRESENTI["uguali"] += uguali


def righe_uguali_sul_disco(df: pd.DataFrame, out: Path, chiave: str) -> int:
    ""





    if not out.exists() or chiave not in df.columns:
        return 0
    try:
        vecchio = pd.read_parquet(out)
        if chiave not in vecchio.columns:
            return 0

        def _valore(v):
            if hasattr(v, "tolist") and not isinstance(v, str | bytes):
                return _valore(v.tolist())
            if isinstance(v, list | tuple):
                return [_valore(x) for x in v]
            return v

        def _righe(d: pd.DataFrame) -> dict:
            d = d.astype(object)
            fuori = {}
            for r in d.to_dict("records"):
                riga = {}
                for k, v in r.items():
                    v = _valore(v)
                    riga[k] = None if not isinstance(v, list) and pd.isna(v) else v
                fuori[str(riga[chiave])] = riga
            return fuori

        prima = _righe(vecchio)
        return sum(1 for k, r in _righe(df).items() if prima.get(k) == r)

    except Exception:  # noqa: BLE001
        return 0


def scrivi_il_conto(percorso: Path | None = None) -> None:
    ""


    try:
        import conto_lavoro

        conto_lavoro.scrivi(
            conto_lavoro.Conto(
                unita="elemento",
                fatti=max(0, _GIA_PRESENTI["chiesti"] - _GIA_PRESENTI["uguali"]),
                davanti=_GIA_PRESENTI["chiesti"],
                invariati=_GIA_PRESENTI["uguali"],
                richiesti_di_nuovo=_GIA_PRESENTI["uguali"],
            ),
            percorso,
        )
    except (ImportError, ValueError) as e:
        log.warning(f"work count not written: {e}")


def somma_dei_conti(base: Path, parti: list[Path], non_prima_di: float) -> None:
    ""


    try:
        import conto_lavoro

        letti = [c for p in parti if (c := conto_lavoro.leggi(p, non_prima_di=non_prima_di))]
        if not letti:
            return

        def _somma(campo: str) -> int | None:
            valori = [c.get(campo) for c in letti]
            return sum(valori) if all(isinstance(v, int) for v in valori) else None

        conto_lavoro.scrivi(
            conto_lavoro.Conto(
                unita="elemento",
                fatti=_somma("fatti") or 0,
                davanti=_somma("davanti"),
                invariati=_somma("invariati"),
                richiesti_di_nuovo=_somma("richiesti_di_nuovo"),
            ),
            base,
        )
    except (ImportError, ValueError, OSError):
        pass


def export_objects(client: AttioClient):
    ""
    for slug in ["companies", "people", "deals"]:
        log.info(f"Fetching {slug}...")
        t0 = time.time()
        records = client.list_records(slug)
        elapsed = time.time() - t0
        log.info(f"Fetched {len(records)} {slug} in {elapsed:.1f}s")

        if not records:
            log.warning(f"No {slug} found, skipping")
            continue




        old_hashes = load_record_hashes(f"{ATTIO_DIR.name}/{slug}")
        new_hashes = {}
        changed = 0
        for rec in records:
            rid = rec["id"]["record_id"]
            h = compute_record_hash(rec.get("values", {}))
            new_hashes[rid] = h
            if old_hashes.get(rid) != h:
                changed += 1

        _conta_gia_presenti(len(new_hashes), len(new_hashes) - changed)

        if changed == 0 and len(new_hashes) == len(old_hashes):
            log.info(f"{slug}: {len(records)} records, no changes (skipping write)")
            continue

        log.info(f"{slug}: {len(records)} records, {changed} changed")

        df = records_to_df(records, slug)
        out = ATTIO_DIR / f"{slug}.parquet"
        safe_write_parquet(df, out, index=False)
        log.info(f"Saved {slug} → {out}")


        raw_path = ATTIO_DIR / f"{slug}-raw.json"
        raw_path.write_text(json.dumps(records, indent=2, default=str))

        save_record_hashes(f"{ATTIO_DIR.name}/{slug}", new_hashes)


def export_lists(client: AttioClient):
    ""
    lists = client.list_lists()
    log.info(f"Found {len(lists)} lists")

    list_meta = []
    scritti: set[str] = set()
    for lst in lists:
        list_id = lst["id"]["list_id"]
        name = lst.get("name", "unnamed")
        slug = name.lower().replace(" ", "-").replace("&", "and")

        log.info(f"Fetching list '{name}' ({list_id})...")
        t0 = time.time()
        entries = client.list_entries(list_id)
        elapsed = time.time() - t0
        log.info(f"Fetched {len(entries)} entries from '{name}' in {elapsed:.1f}s")

        if not entries:
            log.warning(f"No entries in list '{name}', skipping")
            continue

        df = entries_to_df(entries, name)
        out = ATTIO_DIR / f"list-{slug}.parquet"
        safe_write_parquet(df, out, index=False)
        scritti.add(out.name)
        log.info(f"Saved list '{name}' → {out}")

        list_meta.append(
            {
                "list_id": list_id,
                "name": name,
                "slug": slug,
                "entry_count": len(entries),
                "parent_object": lst.get("parent_object"),
                "workspace_access": lst.get("workspace_access"),
            }
        )


    meta_path = ATTIO_DIR / "lists-meta.json"
    meta_path.write_text(json.dumps(list_meta, indent=2))
    log.info(f"Saved list metadata → {meta_path}")




    vecchie = [p for p in ATTIO_DIR.glob("list-*.parquet") if p.name not in scritti]
    if vecchie:
        parte = ATTIO_DIR / "_liste-vecchie"
        parte.mkdir(exist_ok=True)
        oggi = datetime.now().strftime("%Y%m%d")
        for p in vecchie:
            p.rename(parte / f"{oggi}-{p.name}")
            log.info(f"List no longer in Attio under this name, set aside: {p.name}")


def export_notes(client: AttioClient):
    ""
    log.info("Fetching notes...")
    t0 = time.time()
    notes = client.list_notes()
    elapsed = time.time() - t0
    log.info(f"Fetched {len(notes)} notes in {elapsed:.1f}s")

    if not notes:
        log.warning("No notes found")
        return

    rows = []
    for note in notes:
        note_id = note.get("id", {}).get("note_id", note.get("id"))


        parent_object = note.get("parent_object")
        parent_record_id = note.get("parent_record_id")


        content_plaintext = note.get("content_plaintext", "")
        content_markdown = note.get("content_markdown", "")

        if not content_plaintext:
            content_plaintext = note.get("plaintext", note.get("body_plaintext", ""))
        if not content_markdown:
            content_markdown = note.get("markdown", note.get("body_markdown", ""))


        created_by = note.get("created_by_actor", note.get("created_by", {}))
        created_by_type = created_by.get("type", "") if isinstance(created_by, dict) else ""
        created_by_id = created_by.get("id", "") if isinstance(created_by, dict) else ""

        rows.append(
            {
                "note_id": str(note_id) if isinstance(note_id, dict) else note_id,
                "parent_object": parent_object,
                "parent_record_id": parent_record_id,
                "title": note.get("title", ""),
                "content_plaintext": content_plaintext,
                "content_markdown": content_markdown,
                "created_by_type": created_by_type,
                "created_by_id": str(created_by_id),
                "created_at": note.get("created_at"),
            }
        )

    df = pd.DataFrame(rows)
    out = ATTIO_DIR / "notes.parquet"
    _conta_gia_presenti(len(df), righe_uguali_sul_disco(df, out, "note_id"))
    safe_write_parquet(df, out, index=False)
    log.info(f"Saved {len(df)} notes → {out}")


def export_meetings(client: AttioClient) -> list:
    ""
    log.info("Fetching meetings...")
    t0 = time.time()
    meetings = client.list_meetings()
    elapsed = time.time() - t0
    log.info(f"Fetched {len(meetings)} meetings in {elapsed:.1f}s")

    if not meetings:
        log.warning("No meetings found")
        return []

    rows = []
    for mtg in meetings:
        mtg_id = mtg.get("id", {})
        if isinstance(mtg_id, dict):
            mtg_id = mtg_id.get("meeting_id", str(mtg_id))


        participants = mtg.get("participants", [])
        participant_emails = []
        for p in participants:
            email = p.get("email_address", p.get("email", ""))
            if email:
                participant_emails.append(email)


        participants_json = json.dumps(
            [
                {
                    "email_address": p.get("email_address", p.get("email", "")) or "",
                    "name": p.get("name") or "",
                    "status": p.get("status") or "",
                    "is_organizer": bool(p.get("is_organizer")),
                }
                for p in participants
                if isinstance(p, dict)
            ],
            ensure_ascii=False,
        )


        linked = mtg.get("linked_records", mtg.get("record_associations", []))
        linked_ids = []
        for lr in linked if isinstance(linked, list) else []:
            rid = lr.get("record_id", lr.get("target_record_id", ""))
            if rid:
                linked_ids.append(rid)

        rows.append(
            {
                "meeting_id": str(mtg_id),
                "title": mtg.get("title", mtg.get("summary", "")),
                "description": mtg.get("description", ""),
                "start_dt": (mtg.get("start", {}) or {}).get("datetime", mtg.get("start_at")),
                "end_dt": (mtg.get("end", {}) or {}).get("datetime", mtg.get("end_at")),
                "is_all_day": mtg.get("is_all_day", False),
                "participants": MULTI_SEP.join(participant_emails) if participant_emails else None,
                "participant_count": len(participants),
                "linked_record_ids": MULTI_SEP.join(linked_ids) if linked_ids else None,
                "created_at": mtg.get("created_at"),
                "participants_json": participants_json,
                "created_by_actor": json.dumps(mtg.get("created_by_actor") or {}),
                "start_timezone": (mtg.get("start", {}) or {}).get("timezone"),
            }
        )

    df = pd.DataFrame(rows)
    out = ATTIO_DIR / "meetings.parquet"
    _conta_gia_presenti(len(df), righe_uguali_sul_disco(df, out, "meeting_id"))
    safe_write_parquet(df, out, index=False)
    log.info(f"Saved {len(df)} meetings → {out}")

    return meetings


def _extract_meeting_id(mtg: dict) -> str:
    ""
    mtg_id = mtg.get("id", {})
    if isinstance(mtg_id, dict):
        mtg_id = mtg_id.get("meeting_id", str(mtg_id))
    return str(mtg_id)


def _segmenti_puliti(transcript: dict) -> list[dict]:
    ""
    segments = transcript.get(
        "transcript", transcript.get("segments", transcript.get("entries", []))
    )
    out = []
    for seg in segments or []:
        speaker_raw = seg.get("speaker", "Unknown")
        speaker = (
            speaker_raw.get("name", "Unknown")
            if isinstance(speaker_raw, dict)
            else str(speaker_raw)
        )
        out.append(
            {
                "speaker": speaker,
                "text": seg.get("speech", seg.get("text", seg.get("content", ""))),
                "start": seg.get("start_time", seg.get("start", 0.0)),
                "end": seg.get("end_time", seg.get("end", 0.0)),
            }
        )
    return out


def _leggi_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except Exception:  # noqa: BLE001
        return None


def _testi() -> Path:
    ""
    return ATTIO_DIR / "transcripts"


def _file_per_recording(mtg_id: str, rec_id: str) -> Path:
    ""



    base = _testi() / f"{mtg_id}.json"
    esistente = _leggi_json(base) if base.exists() else None
    if esistente is None or str(esistente.get("recording_id", rec_id)) == rec_id:
        return base
    return _testi() / f"{mtg_id}__{rec_id}.json"


def _stato_testo(data: dict | None, segs: list) -> str:
    ""
    if segs:
        return "complete"
    return "transcript_404" if data is None else "empty_in_attio"


def _scrivi_testo(
    tp: Path, mtg_id: str, rec_id: str, titolo: str, data_riunione: str, rec: dict,
    segs: list, stato: str, n_prima: int, adesso: str,
) -> bool:
    ""
    if len(segs) < n_prima:
        return False
    out = {
        "meeting_id": mtg_id,
        "recording_id": rec_id,
        "meeting_title": titolo,
        "meeting_date": data_riunione,
        "recording_status": rec.get("status", ""),
        "web_url": rec.get("web_url", ""),
        "segments": segs,
        "raw_transcript": "\n".join(f"{g['speaker']}: {g['text']}" for g in segs),
        "_status": stato,
        "_checked_at": adesso,
    }
    tp.parent.mkdir(parents=True, exist_ok=True)
    tp.write_text(json.dumps(out, indent=2, default=str))
    return True


def _scan_meeting_recordings(client: AttioClient, mtg: dict, retry_stubs: bool = False) -> list:
    ""



    mtg_id = _extract_meeting_id(mtg)
    mtg_title = mtg.get("title", mtg.get("summary", ""))
    mtg_date = (mtg.get("start", {}) or {}).get("datetime", mtg.get("start_at", ""))
    adesso = datetime.now(UTC).isoformat()

    rows = []
    for rec in client.get_call_recordings(mtg_id):
        rec_id = rec.get("id", {})
        if isinstance(rec_id, dict):
            rec_id = rec_id.get("call_recording_id", str(rec_id))
        rec_id = str(rec_id)
        tp = _file_per_recording(mtg_id, rec_id)
        esistente = _leggi_json(tp) if tp.exists() else None
        n_prima = len((esistente or {}).get("segments") or [])
        stato_prima = (esistente or {}).get("_status", "")

        riga = {
            "recording_id": rec_id,
            "meeting_id": mtg_id,
            "meeting_title": mtg_title,
            "meeting_date": mtg_date,
            "status": rec.get("status", ""),
            "web_url": rec.get("web_url", ""),
            "created_at": rec.get("created_at"),
            "created_by_actor": json.dumps(rec.get("created_by_actor") or {}),
            "file": tp.name,
            "n_segments": n_prima,
            "transcript_status": stato_prima or ("complete" if n_prima else ""),
            "last_seen_in_api": adesso,

            "in_attio": True,
            "non_piu_su_attio_dal": "",
            "da_file": False,
        }

        da_scaricare = n_prima == 0 and (
            esistente is None or retry_stubs or stato_prima not in ("transcript_404",)
        )
        if da_scaricare:
            try:
                data = client.get_call_recording(mtg_id, rec_id)
            except Exception as e:  # noqa: BLE001
                riga["transcript_status"] = f"error: {type(e).__name__}"
                rows.append(riga)
                continue

            trovata = data is not None
            transcript = (data or {}).get("transcript")
            data = None
            segs = _segmenti_puliti(transcript) if isinstance(transcript, dict) else []
            stato = _stato_testo({} if trovata else None, segs)
            scritto = _scrivi_testo(
                tp, mtg_id, rec_id, mtg_title, mtg_date, rec, segs, stato, n_prima, adesso
            )
            if scritto and segs:
                log.info(f"  Saved transcript {mtg_id}/{rec_id} ({len(segs)} segmenti)")
            riga["n_segments"] = max(len(segs), n_prima)
            riga["transcript_status"] = stato if segs or not n_prima else "complete"
        rows.append(riga)
    return rows


def _marca_recording_sparite(meeting_visti: set[str], recording_viste: set[str]) -> int:
    ""


    marcati = 0
    for f in _testi().glob("*.json"):
        if f.name.startswith("_"):
            continue
        d = _leggi_json(f)
        if not d or d.get("segments") or d.get("_status") == "recording_gone":
            continue
        mid, rid = str(d.get("meeting_id", "")), str(d.get("recording_id", ""))
        if mid in meeting_visti and rid not in recording_viste:
            d["_status"] = "recording_gone"
            d["_checked_at"] = datetime.now(UTC).isoformat()
            f.write_text(json.dumps(d, indent=2, default=str))
            marcati += 1
    return marcati


def _inventario_precedente(out: Path) -> pd.DataFrame:
    ""




    parti = []
    backup_dir = out.parent / ".backup"
    if backup_dir.exists():
        for b in sorted(backup_dir.glob("call-recordings.parquet.*")):
            try:
                parti.append(pd.read_parquet(b))
            except Exception:  # noqa: BLE001
                continue
    if out.exists():
        parti.append(pd.read_parquet(out))
    if not parti:
        return pd.DataFrame()
    return pd.concat(parti, ignore_index=True).drop_duplicates("recording_id", keep="last")




COLONNE_AUDIO = (
    "audio_file",
    "audio_stato",
    "audio_codec",
    "audio_byte",
    "audio_durata_s",
    "video_byte",
    "audio_preso_il",
    "audio_errore",
)

AUDIO_SUL_DISCO = "sul_disco"
AUDIO_SENZA_VIDEO = "senza_video"


def _vuoto(x) -> bool:
    ""
    if x is None:
        return True
    if isinstance(x, float) and x != x:
        return True
    return isinstance(x, str) and not x.strip()


def _falso(x) -> bool:
    ""
    return not _vuoto(x) and not bool(x)


def _vero(x) -> bool:
    ""
    return not _vuoto(x) and bool(x)


def _intero(x) -> int:
    ""
    return 0 if _vuoto(x) else int(x)


def senza_testo(r: dict) -> bool:
    ""
    return not (r.get("transcript_status") == "complete" and _intero(r.get("n_segments")))


def _oggi() -> str:
    return datetime.now(UTC).date().isoformat()


def unisci_inventario(
    prima: list[dict], nuove: list[dict], completa: bool, oggi: str
) -> tuple[list[dict], dict]:
    ""



    vecchie = {str(r.get("recording_id")): r for r in prima if not _vuoto(r.get("recording_id"))}
    conti = {"riportate": 0, "tornate_su_attio": 0, "non_piu_su_attio_ora": 0}
    out: list[dict] = []
    viste: set[str] = set()
    for r in nuove:
        r = dict(r)
        rid = str(r.get("recording_id"))
        viste.add(rid)
        v = vecchie.get(rid) or {}
        riportata = False
        for c in COLONNE_AUDIO:
            if _vuoto(r.get(c)) and not _vuoto(v.get(c)):
                r[c] = v[c]
                riportata = True
        conti["riportate"] += riportata
        if v and _falso(v.get("in_attio")):
            conti["tornate_su_attio"] += 1
        out.append(r)
    for rid, v in vecchie.items():
        if rid in viste:
            continue
        v = dict(v)
        if completa and not _falso(v.get("in_attio")):
            v["in_attio"] = False
            if _vuoto(v.get("non_piu_su_attio_dal")):
                v["non_piu_su_attio_dal"] = oggi
            conti["non_piu_su_attio_ora"] += 1
        out.append(v)
    return out, conti


def righe_da_file(ids: set[str], oggi: str) -> list[dict]:
    ""


    out: list[dict] = []
    for f in sorted(_testi().glob("*.json")):
        if f.name.startswith("_"):
            continue
        d = _leggi_json(f)
        if not isinstance(d, dict) or not d.get("segments"):
            continue
        rid = str(d.get("recording_id") or "")
        if not rid or rid in ids:
            continue
        ids.add(rid)
        out.append(
            {
                "recording_id": rid,
                "meeting_id": str(d.get("meeting_id") or ""),
                "meeting_title": str(d.get("meeting_title") or ""),
                "meeting_date": str(d.get("meeting_date") or ""),
                "status": str(d.get("recording_status") or ""),
                "web_url": "",
                "created_at": None,
                "created_by_actor": "{}",
                "file": f.name,
                "n_segments": len(d.get("segments") or []),
                "transcript_status": "complete",
                "last_seen_in_api": None,
                "in_attio": False,
                "non_piu_su_attio_dal": oggi,
                "da_file": True,
            }
        )
    return out


def _audio_dir() -> Path:
    return ATTIO_DIR / "audio"


def _solo_qui_dir() -> Path:
    ""
    return ATTIO_DIR / "audio" / "solo-qui"


def _arrivo_dir() -> Path:
    ""
    return ATTIO_DIR / "audio" / ".in-arrivo"


def sposta_audio_sparite(righe: list[dict]) -> int:
    ""

    spostati = 0
    for r in righe:
        nome = r.get("audio_file")
        if _vuoto(nome):
            continue
        nome = str(nome)
        qui, solo = _audio_dir() / nome, _solo_qui_dir() / nome
        if _falso(r.get("in_attio")) and qui.exists() and not solo.exists():
            solo.parent.mkdir(parents=True, exist_ok=True)
            os.replace(qui, solo)
            spostati += 1
        elif not _falso(r.get("in_attio")) and solo.exists() and not qui.exists():
            os.replace(solo, qui)
            spostati += 1
    return spostati




GIORNI_REGISTRAZIONI_RECENTI = 7

MARCA_REGISTRAZIONI_TUTTE = f"{MARCA}-registrazioni-tutte"


def _data_meeting(mtg: dict) -> datetime | None:
    ""
    for chiave, piatta in (("end", "end_at"), ("start", "start_at")):
        blocco = mtg.get(chiave)
        valore = None
        if isinstance(blocco, dict):
            valore = blocco.get("datetime") or blocco.get("date")
        valore = valore or mtg.get(piatta)
        if not valore:
            continue
        try:
            d = datetime.fromisoformat(str(valore).replace("Z", "+00:00"))
        except ValueError:
            continue
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    return None


def meeting_con_testo_mancante(righe: list[dict]) -> set[str]:
    ""

    out: set[str] = set()
    for r in righe:
        if _vuoto(r.get("meeting_id")) or not senza_testo(r) or _falso(r.get("in_attio")):
            continue
        if str(r.get("transcript_status") or "") == "recording_gone":
            continue
        out.add(str(r.get("meeting_id")))
    return out


def meeting_da_scansionare(
    meetings: list,
    righe_prima: list[dict],
    adesso: datetime,
    giorni: int = GIORNI_REGISTRAZIONI_RECENTI,
) -> list:
    ""

    soglia = adesso - timedelta(days=giorni)
    vuoti = meeting_con_testo_mancante(righe_prima)
    scelti = []
    for m in meetings:
        d = _data_meeting(m)
        if d is None or d >= soglia or _extract_meeting_id(m) in vuoti:
            scelti.append(m)
    return scelti


def scansione_intera_dovuta(forza: bool = False) -> bool:
    ""

    if forza:
        return True
    ultima = get_last_run(MARCA_REGISTRAZIONI_TUTTE)
    return ultima is None or ultima.date() != datetime.now().date()


def export_transcripts(
    client: AttioClient,
    meetings: list = None,
    skip_existing: bool = True,
    retry_stubs: bool = False,
    workers: int = DEFAULT_WORKERS,
    intera: bool = True,
) -> dict:
    ""





    if meetings is None:
        log.info("Loading meetings for transcript scan...")
        meetings = client.list_meetings()

    _testi().mkdir(parents=True, exist_ok=True)
    out = ATTIO_DIR / "call-recordings.parquet"
    prima = _inventario_precedente(out)
    tutti = len(meetings)
    if not intera:
        meetings = meeting_da_scansionare(
            meetings, prima.to_dict("records") if len(prima) else [], datetime.now(UTC)
        )
        log.info(
            f"Recent scan: {len(meetings)} meetings out of {tutti} (ended less than "
            f"{GIORNI_REGISTRAZIONI_RECENTI} days ago, without a date or with a missing transcript); "
            "the full one is the first of the day"
        )
    log.info(f"Scanning {len(meetings)} meetings for call recordings ({workers} workers)...")

    righe: list[dict] = []
    errori: list[str] = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futures = {ex.submit(_scan_meeting_recordings, client, m, retry_stubs): m for m in meetings}
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                righe.extend(fut.result())

            except Exception as e:  # noqa: BLE001
                errori.append(_extract_meeting_id(futures[fut]))
                log.warning(f"  scan fallito {errori[-1]}: {str(e)[:100]}")
            if i % 500 == 0:
                log.info(f"  Scanned {i}/{len(meetings)} meetings, {len(righe)} recordings...")


    for mid in list(errori):
        mtg = next(m for m in meetings if _extract_meeting_id(m) == mid)
        try:
            righe.extend(_scan_meeting_recordings(client, mtg, retry_stubs))
            errori.remove(mid)
        except Exception as e:  # noqa: BLE001
            log.error(f"  scan failed again on retry {mid}: {str(e)[:100]}")

    marcati = _marca_recording_sparite(
        {_extract_meeting_id(m) for m in meetings}, {r["recording_id"] for r in righe}
    )

    nuovo = pd.DataFrame(righe)



    completa = intera and not errori
    oggi = _oggi()
    unite, conti = unisci_inventario(
        prima.to_dict("records") if len(prima) else [], righe, completa, oggi
    )
    aggiunte = righe_da_file({str(r.get("recording_id")) for r in unite}, oggi) if completa else []
    unite.extend(aggiunte)
    spostati = sposta_audio_sparite(unite)
    inventario = pd.DataFrame(unite)
    if len(inventario):
        inventario = inventario.drop_duplicates("recording_id", keep="last")
        safe_write_parquet(inventario, out, index=False)

    conta = nuovo["transcript_status"].value_counts().to_dict() if len(nuovo) else {}
    non_piu = (
        int(sum(_falso(x) for x in inventario["in_attio"]))
        if len(inventario) and "in_attio" in inventario.columns
        else 0
    )
    copertura = {
        "meetings": len(meetings),
        "meetings_in_attio": tutti,
        "scansione": "intera" if intera else "recenti",
        "recordings_in_api": len(nuovo),
        "inventario_totale": len(inventario),
        "per_stato": conta,
        "stub_marcati_recording_gone": marcati,
        "meeting_con_errore": errori,
        "scansione_completa": completa,
        "non_piu_su_attio": non_piu,
        "non_piu_su_attio_ora": conti["non_piu_su_attio_ora"],
        "tornate_su_attio": conti["tornate_su_attio"],
        "righe_da_file": len(aggiunte),
        "audio_spostati": spostati,
        "at": datetime.now(UTC).isoformat(),
    }
    (ATTIO_DIR / "_coverage.json").write_text(json.dumps(copertura, indent=2, default=str))
    log.info(f"Transcripts: {json.dumps(copertura, default=str)}")
    if errori:
        raise RuntimeError(f"{len(errori)} meeting non scansionati: {errori[:5]}")
    return copertura


def _scansione_registrazioni(client: AttioClient, meetings: list, args) -> None:
    ""
    intera = scansione_intera_dovuta(forza=args.force)
    copertura = export_transcripts(
        client,
        meetings,
        skip_existing=not args.force,
        retry_stubs=args.retry_stubs,
        workers=args.workers,
        intera=intera,
    )
    if intera and copertura.get("scansione_completa"):
        mark_last_run(MARCA_REGISTRAZIONI_TUTTE)






FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"


ESTENSIONE_DA_CODEC = {"aac": "m4a", "alac": "m4a", "mp3": "mp3"}
ESTENSIONE_ALTRA = "mka"

SCARTO_DURATA_S = 5.0
SCARTO_DURATA_QUOTA = 0.02

PEZZO_SCARICO = 1 << 20

TIMEOUT_SCARICO = (30, 300)
TIMEOUT_FFMPEG_S = 1800
TIMEOUT_FFPROBE_S = 120


class AudioFallito(Exception):
    ""


def _sonda(p: Path) -> dict:
    ""
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name:format=duration",
             "-of", "json", str(p)],
            capture_output=True, text=True, timeout=TIMEOUT_FFPROBE_S,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise AudioFallito(f"ffprobe_{type(e).__name__}") from None
    if r.returncode != 0:
        raise AudioFallito("ffprobe_non_legge")
    try:
        d = json.loads(r.stdout or "{}")
    except ValueError:
        raise AudioFallito("ffprobe_uscita_storta") from None
    try:
        durata = float((d.get("format") or {}).get("duration") or 0)
    except (TypeError, ValueError):
        durata = 0.0
    flussi = [
        (s.get("codec_type") or "", s.get("codec_name") or "") for s in d.get("streams") or []
    ]
    return {"flussi": flussi, "durata": durata}


def _scarica_video(url: str, dest: Path) -> int:
    ""


    n = 0
    try:
        with requests.get(url, stream=True, timeout=TIMEOUT_SCARICO) as r:
            if r.status_code != 200:
                raise AudioFallito(f"video_http_{r.status_code}")
            with open(dest, "wb") as f:
                for pezzo in r.iter_content(PEZZO_SCARICO):
                    if pezzo:
                        f.write(pezzo)
                        n += len(pezzo)
    except requests.RequestException as e:
        raise AudioFallito(f"video_{type(e).__name__}") from None
    if n == 0:
        raise AudioFallito("video_vuoto")
    return n


def _copia_traccia(video: Path, rid: str) -> tuple[Path, str, float, float]:
    ""


    s = _sonda(video)
    audio = [c for t, c in s["flussi"] if t == "audio"]
    if not audio:
        raise AudioFallito("senza_traccia_audio")
    codec = audio[0]
    est = ESTENSIONE_DA_CODEC.get(codec, ESTENSIONE_ALTRA)
    parte = _arrivo_dir() / f"{rid}.part.{est}"
    try:
        r = subprocess.run(
            [FFMPEG, "-nostdin", "-v", "error", "-y", "-i", str(video), "-map", "0:a:0", "-vn", "-sn", "-dn",
             "-c:a", "copy", str(parte)],
            capture_output=True, text=True, timeout=TIMEOUT_FFMPEG_S,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise AudioFallito(f"ffmpeg_{type(e).__name__}") from None
    if r.returncode != 0 or not parte.exists():
        raise AudioFallito("ffmpeg_non_copia")
    s2 = _sonda(parte)
    if len(s2["flussi"]) != 1 or s2["flussi"][0] != ("audio", codec):
        raise AudioFallito("copia_con_flussi_storti")
    if s2["durata"] <= 0:
        raise AudioFallito("copia_senza_durata")
    if s["durata"] > 0 and abs(s2["durata"] - s["durata"]) > max(
        SCARTO_DURATA_S, SCARTO_DURATA_QUOTA * s["durata"]
    ):
        raise AudioFallito("copia_di_durata_diversa")
    return parte, codec, s2["durata"], s["durata"]


def _audio_sul_disco(rid: str, nome: str | None = None) -> Path | None:
    ""
    candidati = []
    for cartella in (_audio_dir(), _solo_qui_dir()):
        if nome:
            candidati.append(cartella / nome)
        candidati.extend(sorted(cartella.glob(f"{rid}.*")) if cartella.is_dir() else [])
    for p in candidati:
        if p.is_file() and p.stat().st_size > 0 and ".part." not in p.name:
            return p
    return None


def da_prendere(righe: list[dict]) -> list[dict]:
    ""



    def manca(r: dict) -> bool:
        if _falso(r.get("in_attio")) or _vero(r.get("da_file")):
            return False
        stato = r.get("audio_stato")
        if stato == AUDIO_SENZA_VIDEO:
            return False
        if stato == AUDIO_SUL_DISCO:
            return _audio_sul_disco(str(r.get("recording_id")), r.get("audio_file") or None) is None
        return True

    def chiave(r: dict) -> tuple:
        return (
            0 if senza_testo(r) else 1,
            "" if _vuoto(r.get("created_at")) else str(r.get("created_at")),
        )

    scelte = [r for r in righe if manca(r)]

    scelte.sort(key=lambda r: chiave(r)[1], reverse=True)
    scelte.sort(key=lambda r: chiave(r)[0])
    return scelte


def prendi_audio(client: AttioClient, r: dict, adesso: str) -> dict:
    ""



    rid, mid = str(r["recording_id"]), str(r.get("meeting_id") or "")
    gia = _audio_sul_disco(rid, None if _vuoto(r.get("audio_file")) else str(r["audio_file"]))
    if gia is not None:
        s = _sonda(gia)
        return {
            "audio_file": gia.name,
            "audio_stato": AUDIO_SUL_DISCO,
            "audio_codec": next((c for t, c in s["flussi"] if t == "audio"), ""),
            "audio_byte": gia.stat().st_size,
            "audio_durata_s": round(s["durata"], 3),
            "audio_errore": "",
            "_rete": False,
        }
    data = client.get_call_recording(mid, rid)
    if data is None:
        return {"_sparita": True, "_rete": True}
    url = data.pop("video_url", None)
    transcript = data.get("transcript")
    data = None
    esito: dict = {"_rete": True}
    segs = _segmenti_puliti(transcript) if isinstance(transcript, dict) else []
    nome_testo = r.get("file")
    if segs and not _vuoto(nome_testo):
        tp = _testi() / str(nome_testo)
        n_prima = len(((_leggi_json(tp) if tp.exists() else None) or {}).get("segments") or [])
        if len(segs) > n_prima and _scrivi_testo(
            tp, mid, rid, str(r.get("meeting_title") or ""), str(r.get("meeting_date") or ""),
            {"status": r.get("status") or "", "web_url": r.get("web_url") or ""},
            segs, "complete", n_prima, adesso,
        ):
            esito |= {"n_segments": len(segs), "transcript_status": "complete"}
    if not url:
        return esito | {"audio_stato": AUDIO_SENZA_VIDEO, "audio_errore": ""}
    arrivo = _arrivo_dir()
    arrivo.mkdir(parents=True, exist_ok=True)
    video = arrivo / f"{rid}.mp4"
    parte: Path | None = None
    try:
        try:
            video_byte = _scarica_video(url, video)
        finally:
            url = None
        parte, codec, durata, _durata_video = _copia_traccia(video, rid)
        finale = _audio_dir() / f"{rid}.{parte.name.rsplit('.', 1)[-1]}"
        os.replace(parte, finale)
        parte = None
    finally:

        for p in (video, parte):
            if p is not None and p.exists():
                p.unlink()
    return esito | {
        "audio_file": finale.name,
        "audio_stato": AUDIO_SUL_DISCO,
        "audio_codec": codec,
        "audio_byte": finale.stat().st_size,
        "audio_durata_s": round(durata, 3),
        "video_byte": video_byte,
        "audio_preso_il": adesso,
        "audio_errore": "",
    }


def _ricevuta_audio(righe: list[dict], extra: dict) -> dict:
    sul_disco = sum(1 for r in righe if r.get("audio_stato") == AUDIO_SUL_DISCO)
    return {
        "spazio": SPAZIO.nome,
        "registrazioni": len(righe),
        "audio_sul_disco": sul_disco,
        "audio_da_prendere": len(da_prendere(righe)),
        "senza_video": sum(1 for r in righe if r.get("audio_stato") == AUDIO_SENZA_VIDEO),
        "non_piu_su_attio": sum(1 for r in righe if _falso(r.get("in_attio"))),
        "errori": sum(1 for r in righe if not _vuoto(r.get("audio_errore"))),
        "byte_audio": int(
            sum(
                int(r.get("audio_byte") or 0)
                for r in righe
                if r.get("audio_stato") == AUDIO_SUL_DISCO
            )
        ),
        **extra,
        "at": datetime.now(UTC).isoformat(),
    }


def export_audio(
    client: AttioClient | None,
    *,
    fino_a: float | None = None,
    quante: int | None = None,
    a_secco: bool = False,
) -> dict:
    ""



    logging.getLogger("urllib3").setLevel(logging.WARNING)
    out = ATTIO_DIR / "call-recordings.parquet"
    righe = pd.read_parquet(out).to_dict("records") if out.exists() else []
    coda = da_prendere(righe)
    n_senza_testo = sum(1 for r in coda if senza_testo(r))
    if a_secco:
        piano = {
            "spazio": SPAZIO.nome,
            "a_secco": True,
            "registrazioni": len(righe),
            "audio_da_prendere": len(coda),
            "prima_le_senza_testo": n_senza_testo,
            "gia_sul_disco": sum(1 for r in righe if r.get("audio_stato") == AUDIO_SUL_DISCO),
            "con_file_finale_senza_riga": sum(
                1 for r in coda if _audio_sul_disco(str(r.get("recording_id"))) is not None
            ),
            "senza_video": sum(1 for r in righe if r.get("audio_stato") == AUDIO_SENZA_VIDEO),
            "non_piu_su_attio": sum(1 for r in righe if _falso(r.get("in_attio"))),
            "ffmpeg": Path(FFMPEG).exists(),
            "ffprobe": Path(FFPROBE).exists(),
            "primi_id": [str(r.get("recording_id")) for r in coda[:10]],
            "si_fermerebbe": (f"after {quante} recordings" if quante else "")
            or (f"after {fino_a:.0f} seconds" if fino_a else "at the end of the queue"),
        }
        log.info(f"Audio a secco: {json.dumps(piano)}")
        print(json.dumps(piano, indent=1))
        return piano
    _audio_dir().mkdir(parents=True, exist_ok=True)

    if _arrivo_dir().is_dir():
        for p in _arrivo_dir().iterdir():
            if p.is_file():
                p.unlink()
    t0 = time.monotonic()
    per_id = {str(r.get("recording_id")): r for r in righe}
    presi = errori = sparite = 0
    byte_video = 0
    fermato = ""
    for i, r in enumerate(coda):
        if quante is not None and i >= quante:
            fermato = "quante"
            break
        if fino_a is not None and time.monotonic() - t0 >= fino_a:
            fermato = "fino_a"
            break
        rid = str(r.get("recording_id"))
        adesso = datetime.now(UTC).isoformat()
        try:
            esito = prendi_audio(client, r, adesso)
        except AudioFallito as e:
            esito = {"audio_errore": f"errore: {e}"}
            errori += 1

        except Exception as e:  # noqa: BLE001
            esito = {"audio_errore": f"errore: {type(e).__name__}"}
            errori += 1
        if esito.pop("_sparita", False):
            esito |= {"in_attio": False, "non_piu_su_attio_dal": _oggi()}
            sparite += 1
        esito.pop("_rete", None)
        per_id[rid].update(esito)
        if per_id[rid].get("audio_stato") == AUDIO_SUL_DISCO and "video_byte" in esito:
            presi += 1
            byte_video += int(esito.get("video_byte") or 0)
            log.info(f"  audio {rid}: {esito.get('audio_codec')}, {esito.get('audio_byte')} byte")
        elif esito.get("audio_errore"):
            log.warning(f"  audio {rid}: {esito['audio_errore']}")

        safe_write_parquet(pd.DataFrame(list(per_id.values())), out, index=False)
    sposta_audio_sparite(list(per_id.values()))
    ricevuta = _ricevuta_audio(
        list(per_id.values()),
        {
            "presi_in_questo_giro": presi,
            "errori_in_questo_giro": errori,
            "sparite_in_questo_giro": sparite,
            "byte_video_scaricati": byte_video,
            "fermato_per": fermato,
        },
    )
    (ATTIO_DIR / "_audio.json").write_text(json.dumps(ricevuta, indent=2, default=str))
    log.info(f"Audio: {json.dumps(ricevuta, default=str)}")
    return ricevuta


def export_tasks(client: AttioClient):
    ""
    log.info("Fetching tasks...")
    t0 = time.time()
    tasks = client.list_tasks()
    elapsed = time.time() - t0
    log.info(f"Fetched {len(tasks)} tasks in {elapsed:.1f}s")

    if not tasks:
        log.warning("No tasks found")
        return

    rows = []
    for task in tasks:
        task_id = task.get("id", {})
        if isinstance(task_id, dict):
            task_id = task_id.get("task_id", str(task_id))


        linked = task.get("linked_records", task.get("record_associations", []))
        linked_ids = []
        for lr in linked if isinstance(linked, list) else []:
            rid = lr.get("record_id", lr.get("target_record_id", ""))
            if rid:
                linked_ids.append(rid)


        assignees = task.get("assignees", [])
        assignee_ids = []
        for a in assignees if isinstance(assignees, list) else []:
            aid = a.get("id", a.get("workspace_member_id", ""))
            if isinstance(aid, dict):
                aid = aid.get("workspace_member_id", str(aid))
            if aid:
                assignee_ids.append(str(aid))

        rows.append(
            {
                "task_id": str(task_id),
                "content": task.get("content", task.get("title", "")),
                "is_completed": task.get("is_completed", task.get("completed", False)),
                "deadline_at": task.get("deadline_at", task.get("due_at")),
                "linked_record_ids": MULTI_SEP.join(linked_ids) if linked_ids else None,
                "assignee_ids": MULTI_SEP.join(assignee_ids) if assignee_ids else None,
                "created_at": task.get("created_at"),
            }
        )

    df = pd.DataFrame(rows)
    out = ATTIO_DIR / "tasks.parquet"
    _conta_gia_presenti(len(df), righe_uguali_sul_disco(df, out, "task_id"))
    safe_write_parquet(df, out, index=False)
    log.info(f"Saved {len(df)} tasks → {out}")


def export_metadata(client: AttioClient):
    ""
    METADATA_DIR.mkdir(parents=True, exist_ok=True)

    all_select_options = {}

    for slug in ["companies", "people", "deals"]:
        log.info(f"Fetching attributes for {slug}...")
        attrs = client.get_object_attributes(slug)
        out = METADATA_DIR / f"attributes-{slug}.json"
        out.write_text(json.dumps(attrs, indent=2, default=str))
        log.info(f"Saved {len(attrs)} attributes for {slug} → {out}")


        for attr in attrs:
            attr_slug = attr.get("api_slug", attr.get("slug", ""))
            attr_type = attr.get("type", "")
            if attr_type not in ("select", "status"):
                continue
            attr_id_obj = attr.get("id", {})
            object_id = attr_id_obj.get("object_id", "")
            attribute_id = attr_id_obj.get("attribute_id", "")
            if not object_id or not attribute_id:
                continue

            if attr_type == "status":
                options = client.get_statuses(object_id, attribute_id)
            else:
                options = client.get_select_options(object_id, attribute_id)
            time.sleep(0.2)

            if options:
                key = f"{slug}/{attr_slug}"
                all_select_options[key] = [
                    {"id": o.get("id"), "title": o.get("title", "")} for o in options
                ]
                log.info(f"  {slug}/{attr_slug}: {len(options)} options")


    out = METADATA_DIR / "select-options.json"
    out.write_text(json.dumps(all_select_options, indent=2, default=str))
    log.info(f"Saved select options for {len(all_select_options)} attributes → {out}")


    log.info("Fetching workspace members...")
    members = client.get_workspace_members()
    members_lookup = {}
    for m in members:
        mid = m.get("id", {})
        if isinstance(mid, dict):
            mid = mid.get("workspace_member_id", str(mid))
        name = m.get("name", "")
        if not name:
            first = m.get("first_name", "")
            last = m.get("last_name", "")
            name = f"{first} {last}".strip()
        email = m.get("email_address", m.get("email", ""))
        members_lookup[str(mid)] = {"name": name, "email": email}

    out = METADATA_DIR / "workspace-members.json"
    out.write_text(json.dumps(members_lookup, indent=2))
    log.info(f"Saved {len(members_lookup)} workspace members → {out}")


    deals_attrs_path = METADATA_DIR / "attributes-deals.json"
    if deals_attrs_path.exists():
        deals_attrs = json.loads(deals_attrs_path.read_text())
        stages = []
        for attr in deals_attrs:
            if attr.get("api_slug") in ("stage", "pipeline_stage") or attr.get("slug") == "stage":
                attr_id_obj = attr.get("id", {})
                object_id = attr_id_obj.get("object_id", "")
                attribute_id = attr_id_obj.get("attribute_id", "")
                if object_id and attribute_id:
                    raw_stages = client.get_statuses(object_id, attribute_id)
                    if not raw_stages:
                        raw_stages = client.get_select_options(object_id, attribute_id)
                    stages = [{"id": o.get("id"), "title": o.get("title", "")} for o in raw_stages]
                break
        out = METADATA_DIR / "deal-pipeline-stages.json"
        out.write_text(json.dumps(stages, indent=2))
        log.info(f"Saved {len(stages)} deal pipeline stages → {out}")


def export_lookups():
    ""
    LOOKUPS_DIR.mkdir(parents=True, exist_ok=True)


    companies_path = ATTIO_DIR / "companies.parquet"
    if companies_path.exists():
        df = pd.read_parquet(companies_path)
        name_col = "name" if "name" in df.columns else None
        if name_col:
            lookup = {
                str(row["record_id"]): str(row[name_col])
                for _, row in df.iterrows()
                if pd.notna(row.get("record_id")) and pd.notna(row.get(name_col))
            }
        else:
            lookup = {}
        out = LOOKUPS_DIR / "company-names.json"
        out.write_text(json.dumps(lookup, indent=2))
        log.info(f"Saved {len(lookup)} company name lookups → {out}")
    else:
        log.warning("companies.parquet not found, skipping company-names lookup")


    people_path = ATTIO_DIR / "people.parquet"
    if people_path.exists():
        df = pd.read_parquet(people_path)
        name_col = "name" if "name" in df.columns else None
        if name_col:
            name_lookup = {
                str(row["record_id"]): str(row[name_col])
                for _, row in df.iterrows()
                if pd.notna(row.get("record_id")) and pd.notna(row.get(name_col))
            }
        else:
            name_lookup = {}
        out = LOOKUPS_DIR / "people-names.json"
        out.write_text(json.dumps(name_lookup, indent=2))
        log.info(f"Saved {len(name_lookup)} people name lookups → {out}")


        email_col = "email_addresses" if "email_addresses" in df.columns else None
        if email_col:
            email_lookup = {
                str(row["record_id"]): str(row[email_col]).split(MULTI_SEP)[0]
                for _, row in df.iterrows()
                if pd.notna(row.get("record_id")) and pd.notna(row.get(email_col))
            }
        else:
            email_lookup = {}
        out = LOOKUPS_DIR / "people-emails.json"
        out.write_text(json.dumps(email_lookup, indent=2))
        log.info(f"Saved {len(email_lookup)} people email lookups → {out}")
    else:
        log.warning("people.parquet not found, skipping people lookups")




EXPORT_CHOICES = [
    "objects",
    "companies",
    "people",
    "deals",
    "lists",
    "notes",
    "meetings",
    "transcripts",
    "tasks",
    "metadata",
    "lookups",
    "all",


    "audio",
]

ESCE_SENZA_CHIAVE_NUOVO = 0



AMBIENTE_FINE = "SBK_ATTIO_AUDIO_FINE"


def _ora_di_fine(argv: list[str]) -> float | None:
    ""

    for i, a in enumerate(argv):
        valore = argv[i + 1] if a == "--fino-a" and i + 1 < len(argv) else None
        if a.startswith("--fino-a="):
            valore = a.split("=", 1)[1]
        if valore is not None:
            try:
                return time.time() + float(valore)
            except ValueError:
                return None
    return None


def _secondi_rimasti(fino_a: float | None) -> float | None:
    ""

    fine = os.environ.get(AMBIENTE_FINE)
    if fine:
        try:
            return max(0.0, float(fine) - time.time())
        except ValueError:
            pass
    return fino_a


def _tutti_i_workspace(scelta: str) -> int:
    ""
    import subprocess

    # "tutti" is the older Italian value, still accepted.
    nomi = list(WORKSPACES) if scelta in ("all", "tutti") else [scelta]
    ignoti = [n for n in nomi if n not in WORKSPACES]
    if ignoti:
        print(f"unknown Attio workspace: {', '.join(ignoti)}", file=sys.stderr)
        return 2
    argv = [
        a
        for i, a in enumerate(sys.argv[1:])
        if a != "--workspace" and sys.argv[i] != "--workspace" and not a.startswith("--workspace=")
    ]
    peggiore = 0


    fine = _ora_di_fine(argv)


    import conto_lavoro

    base = conto_lavoro.percorso_dato()
    parti: list[Path] = []
    inizio = time.time()
    for nome in nomi:
        print(f"=== Attio workspace {WORKSPACES[nome][0]} ===", flush=True)
        env = {**os.environ, "SBK_ATTIO_WORKSPACE": nome}
        if fine is not None:
            env[AMBIENTE_FINE] = f"{fine:.3f}"
        if base is not None:
            parti.append(base.with_name(f"{base.stem}.{nome}{base.suffix}"))
            env[conto_lavoro.VARIABILE] = str(parti[-1])
        rc = subprocess.run([sys.executable, __file__, *argv], env=env).returncode
        print(f"=== Attio workspace {WORKSPACES[nome][0]}: exit {rc} ===", flush=True)
        peggiore = max(peggiore, rc)
    if base is not None:
        somma_dei_conti(base, parti, inizio)
    return peggiore


def main():
    parser = argparse.ArgumentParser(description="Attio CRM export — SBK")
    parser.add_argument(
        "--only",
        choices=EXPORT_CHOICES,
        help="Export only one section (default: all)",
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Skip if last run was less than 1 hour ago",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force full re-download: skip time gate, re-download existing transcripts",
    )
    parser.add_argument(
        "--retry-stubs",
        action="store_true",
        help="Re-download transcripts with empty segments (Attio async processing)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help=f"Parallel workers for the transcript scan (default {DEFAULT_WORKERS})",
    )
    parser.add_argument(
        "--workspace",
        default="all",
        help=f"Attio workspace: {', '.join(WORKSPACES)} or 'all' (default)",
    )
    parser.add_argument(
        "--fino-a",
        type=float,
        default=None,
        help="only with --only audio: after these seconds it finishes the file in progress and exits 0 (the next round resumes)",
    )
    parser.add_argument(
        "--audio-quante",
        type=int,
        default=None,
        help="only with --only audio: at most this number of recordings in this round (a measured test)",
    )
    parser.add_argument(
        "--a-secco",
        action="store_true",
        help="only with --only audio: says what it would do, without network and without writing anything",
    )
    args = parser.parse_args()
    if (
        args.a_secco or args.fino_a is not None or args.audio_quante is not None
    ) and args.only != "audio":
        parser.error("--a-secco, --fino-a and --audio-quante only apply with --only audio")

    if "SBK_ATTIO_WORKSPACE" not in os.environ:
        sys.exit(_tutti_i_workspace(args.workspace))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    if args.only == "audio" and args.a_secco:

        export_audio(None, fino_a=args.fino_a, quante=args.audio_quante, a_secco=True)
        return

    api_key = chiave_api()
    if not api_key:
        nuovo = not _gia_scaricato()
        _ricevuta_chiave(False)
        if nuovo:
            log.warning(
                f"Attio space '{SPAZIO.nome}' without a key ({at_spazi.SERVIZIO_PORTACHIAVI}/{SPAZIO.portachiavi}): "
                "nothing is downloaded, the _chiave.json receipt says so"
            )
            sys.exit(ESCE_SENZA_CHIAVE_NUOVO)
        log.error(
            f"Attio key for '{WORKSPACE}' missing "
            f"(Keychain {at_spazi.SERVIZIO_PORTACHIAVI}/{SPAZIO.portachiavi}) and the space already has data"
        )
        sys.exit(1)
    _ricevuta_chiave(True)

    if args.only == "audio":
        marca_audio = f"{MARCA}-audio"
        if args.incremental and not args.force:
            last = get_last_run(marca_audio)
            if last and (datetime.now(UTC) - last.replace(tzinfo=UTC)).total_seconds() < 3600:
                log.info("Incremental: audio fetched less than an hour ago, skipping")
                return
        export_audio(
            AttioClient(api_key), fino_a=_secondi_rimasti(args.fino_a), quante=args.audio_quante
        )
        mark_last_run(marca_audio)
        return

    if args.incremental and not args.force:
        last = get_last_run(MARCA)
        if last:
            age_hours = (datetime.now(UTC) - last.replace(tzinfo=UTC)).total_seconds() / 3600
            if age_hours < 1:
                log.info(f"Incremental: last run {age_hours:.1f}h ago (< 1h) — skipping")
                return

    ATTIO_DIR.mkdir(parents=True, exist_ok=True)

    client = AttioClient(api_key)

    t0 = time.time()
    section = args.only

    if section in (None, "all"):

        export_objects(client)
        export_lists(client)
        export_notes(client)
        meetings = export_meetings(client)
        _scansione_registrazioni(client, meetings, args)
        export_tasks(client)
        export_metadata(client)
        export_lookups()
    elif section == "objects":
        export_objects(client)
    elif section in ("companies", "people", "deals"):
        log.info(f"Fetching {section}...")
        records = client.list_records(section)
        if records:
            df = records_to_df(records, section)
            out = ATTIO_DIR / f"{section}.parquet"
            safe_write_parquet(df, out, index=False)
            log.info(f"Saved {section} → {out}")
            raw_path = ATTIO_DIR / f"{section}-raw.json"
            raw_path.write_text(json.dumps(records, indent=2, default=str))
    elif section == "lists":
        export_lists(client)
    elif section == "notes":
        export_notes(client)
    elif section == "meetings":
        export_meetings(client)
    elif section == "transcripts":
        meetings = export_meetings(client)
        _scansione_registrazioni(client, meetings, args)
    elif section == "tasks":
        export_tasks(client)
    elif section == "metadata":
        export_metadata(client)
    elif section == "lookups":
        export_lookups()

    elapsed = time.time() - t0
    log.info(f"Attio export complete in {elapsed:.1f}s")

    if section in (None, "all"):
        scrivi_il_conto()
    mark_last_run(MARCA)


from pipeline_decorator import pipeline_step


@pipeline_step(name="l0-attio-download", source="attio", stage="l0", mark_run=False)
def run():
    main()


if __name__ == "__main__":

    if "--a-secco" in sys.argv[1:]:
        main()
    else:
        run()

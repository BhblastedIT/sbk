#!/usr/bin/env python3
"""Deep extraction with Claude: reads your long documents (meetings, calls, CRM notes, email, Slack, voice memos)
and extracts deep facts, commitments and decisions about people, with cost estimate (--dry-run), parallel or
Batch API runs and a cache. The documents are sent to the Anthropic API.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import logging
import os
import re
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pyarrow as pa



_THIS_DIR = Path(__file__).resolve().parent
_TOOLS_DIR = _THIS_DIR.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import dati_propri  # noqa: E402
from xs_anthropic_client import PermanentAPIError
from xs_l3_chunking import Chunk, chunk_document_semantic
from xs_l3_common import (
    SBKData,
    call_claude,
    chiave_con_taglio,
    chiede_il_secco,
    chiede_solo_aiuto,
    compute_source_hash,
    setup_logging,
    togli_coperte,
)
from xs_l3_email_filter import filter_emails as email_prefilter

from sbk_config import (
    ATTIO_WORKSPACE_DIRS,
    DATA_ROOT,
    DEEP_FACTS_FILE,
    DEEP_RESPONSES_DIR,
    EMAILS_DIR,
    STT_NAME_CORRECTIONS,
    VOICE_MEMOS_TRANSCRIPTS_DIR,
    acquire_pid_lock,
)

log = logging.getLogger("sbk-deep-extract")






_rel_script = _THIS_DIR / "xs-l3-extract-relationships.py"
spec = importlib.util.spec_from_file_location("xs_l3_extract_rel", _rel_script)
_rel_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(_rel_mod)
LOADERS: dict[str, callable] = dict(_rel_mod.LOADERS)



SONNET_MODEL = "claude-sonnet-4-5-20250929"


_PROVIDER = "anthropic"


DEEP_SOURCES = [
    "plaud",
    "tactiq",
    "attio_call",
    "attio_notes",
    "email",
    "slack",
    "slack_dm",
    "whatsapp",
    "chatgpt",
    "notion",
    "gdrive",
    "voice_memo",
]

MIN_DOC_CHARS_DEFAULT = 5000
CHUNK_MAX_CHARS = 25_000
CHUNK_OVERLAP_CHARS = 2_000




def load_email_documents() -> list[dict]:
    ""
    docs = []
    if not EMAILS_DIR.exists():
        log.warning(f"Emails dir not found: {EMAILS_DIR}")
        return docs
    for account_dir in sorted(EMAILS_DIR.iterdir()):
        if not account_dir.is_dir():
            continue
        pq = account_dir / "messages.parquet"
        if not pq.exists():
            continue
        try:
            df = pd.read_parquet(pq)
            account_name = account_dir.name
            for _, row in df.iterrows():
                body = str(row.get("body_text", "") or "")
                subject = str(row.get("subject", "") or "")
                if len(body.strip()) < 50:
                    continue
                text = f"Subject: {subject}\n\n{body}"
                date_val = row.get("date", "")
                date_str = ""
                if hasattr(date_val, "strftime"):
                    date_str = date_val.strftime("%Y-%m-%d")
                elif date_val:
                    date_str = str(date_val)[:10]
                from_addr = str(row.get("from_addr", "") or "")
                to_addr = str(row.get("to_addr", "") or "")
                msg_id = str(row.get("id", "") or row.get("message_id", "") or "")
                docs.append(
                    {
                        "source": "email",
                        "source_id": f"email_{account_name}_{msg_id}",
                        "title": subject[:100] if subject else "Email",
                        "date": date_str,
                        "participants": f"{from_addr} -> {to_addr}",
                        "text": text,
                        "file": str(pq),
                    }
                )
        except Exception as e:
            log.warning(f"Failed to load emails from {account_dir.name}: {e}")
    return docs




_NOME_DI_BATTESIMO = dati_propri.carica(
    "xs-l3-deep-extract", "NOME_DI_BATTESIMO", "", facoltativa=True
)


def load_voice_memo_documents() -> list[dict]:
    ""
    docs = []
    if not VOICE_MEMOS_TRANSCRIPTS_DIR.exists():
        log.warning(f"Voice memos transcripts dir not found: {VOICE_MEMOS_TRANSCRIPTS_DIR}")
        return docs
    for f in sorted(VOICE_MEMOS_TRANSCRIPTS_DIR.glob("*.json")):
        try:
            data = json.loads(f.read_text())
            segments = data.get("segments", [])
            raw_transcript = data.get("raw_transcript", "")
            if segments:
                text_parts = []
                for s in segments:
                    speaker = s.get("speaker") or "Speaker"
                    text_content = s.get("text", "")
                    if text_content:
                        text_parts.append(f"{speaker}: {text_content}")
                text = "\n".join(text_parts)
            elif raw_transcript:
                text = raw_transcript
            else:
                continue
            if len(text.strip()) < 50:
                continue

            date_str = ""
            fname = f.stem
            if len(fname) >= 10 and fname[4] == "-" and fname[7] == "-":
                date_str = fname[:10]
            title = data.get("filename", fname)
            docs.append(
                {
                    "source": "voice_memo",
                    "source_id": f.stem,
                    "title": title[:100] if title else f.stem,
                    "date": date_str,
                    "participants": _NOME_DI_BATTESIMO,
                    "text": text,
                    "file": str(f),
                }
            )
        except (json.JSONDecodeError, OSError) as e:
            log.warning(f"Failed to load voice memo {f.name}: {e}")
    return docs



if "email" not in LOADERS:
    LOADERS["email"] = load_email_documents
if "voice_memo" not in LOADERS:
    LOADERS["voice_memo"] = load_voice_memo_documents


def _nome(doc: dict) -> str:
    ""

    return chiave_con_taglio(doc["source_id"], doc)


def documenti_della_fonte(source: str) -> list[dict]:
    ""


    return togli_coperte(LOADERS[source](), "fatti_profondi")




DEEP_SYSTEM_PROMPT = """You are a deep intelligence analyst. Extract precise, actionable facts from this document.

CRITICAL: Return ONLY a raw JSON object. No markdown, no code blocks.

Extract these 6 categories:

1. financial: Financial information with exact numbers
   Each: {person_or_entity, fact_type, value, currency, context, confidence}
   Types: investment_amount, valuation, equity_stake, revenue, debt, collateral, fund_structure, fee_structure, salary, bonus
   ALWAYS extract exact numbers. "30 milioni" -> value: "30000000", currency: "EUR"
   "3 million dollars" -> value: "3000000", currency: "USD"

2. deal: Deal structures and terms
   Each: {parties: [str], term_type, description, value, conditions, context, confidence}
   Types: offer, counter_offer, condition, deadline, commitment, rejection, acceptance, equity_split, vesting

3. commitment: Firm and conditional commitments
   Each: {person, to_whom, commitment_type, description, amount, currency, deadline, conditions, context, confidence}
   Types: investment_commitment, payment_commitment, delivery_commitment, hire_commitment, resource_commitment
   IMPORTANT: "to_whom" is the person/entity the commitment was made TO.
   IMPORTANT: "deadline" MUST be ISO date format YYYY-MM-DD when extractable. Convert relative dates ("entro venerdi'", "next week") to absolute dates using the document date. If deadline cannot be determined, set to null.

4. negotiation: Negotiation positions and dynamics
   Each: {person, position_type, description, context, confidence}
   Types: red_line, flexibility, leverage, anchor_point, walkaway, concession

5. strategic: Business strategy and market intelligence
   Each: {entity, strategy_type, description, context, confidence}
   Types: market_entry, acquisition, partnership, pivot, hiring_plan, product_launch, competitive_move

6. operational: Tasks with clear ownership
   Each: {owner, task, deadline, resources, status, context, confidence}
   Status: committed, discussed, tentative

Rules:
- confidence: high (explicit statement with numbers), medium (clearly implied), low (inferred from context)
- context: exact verbatim quote, max 300 chars
- Extract EVERY number, amount, percentage, date mentioned
- If currency not specified, infer from context (Italian conversation -> EUR)
- For multi-party deals, list ALL parties
- For timeline mentions, convert to ISO date format when possible
- Return empty arrays if no facts found for a category
- Maximum 30 facts per chunk. Prioritize high-value financial and deal facts."""

DEEP_USER_PROMPT_TEMPLATE = """Analyze this {source_type} document for deep intelligence extraction.

Source: {source_label}
Date: {date}
Participants: {participants}

--- TEXT ---
{text}
--- END ---

Return JSON with exactly these 6 keys:
{{"financial": [...], "deal": [...], "commitment": [...], "negotiation": [...], "strategic": [...], "operational": [...]}}"""

CONSOLIDATION_PROMPT_TEMPLATE = """You are consolidating facts extracted from multiple chunks of the same document.
Review these facts and:
1. Remove exact duplicates
2. Resolve contradictions (keep the more specific/later mention)
3. Merge related facts (e.g. same deal mentioned in different chunks with different details)
4. Ensure all amounts are consistently formatted

CRITICAL: Return ONLY a raw JSON object. No markdown, no code blocks.

Input facts from {num_chunks} chunks:
{facts_json}

Return a single consolidated JSON with the same 6 category structure:
{{"financial": [...], "deal": [...], "commitment": [...], "negotiation": [...], "strategic": [...], "operational": [...]}}"""



_EXPECTED_KEYS = {"financial", "deal", "commitment", "negotiation", "strategic", "operational"}



_SUBCATEGORY_FIELD = {
    "financial": "fact_type",
    "deal": "term_type",
    "commitment": "commitment_type",
    "negotiation": "position_type",
    "strategic": "strategy_type",
    "operational": "status",
}




def parse_deep_response(response: str) -> dict | None:
    ""
    text = response.strip()


    if "```" in text:
        parts = text.split("```")
        if len(parts) >= 3 or len(parts) == 2:
            inner = parts[1]
            if inner.startswith(("json", "JSON")):
                inner = inner[4:].lstrip()
            text = inner


    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and any(k in parsed for k in _EXPECTED_KEYS):
            return parsed
    except json.JSONDecodeError:
        pass


    start = text.find("{")
    if start >= 0:
        depth = 0
        end = -1
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end > start:
            try:
                parsed = json.loads(text[start:end])
                if isinstance(parsed, dict) and any(k in parsed for k in _EXPECTED_KEYS):
                    return parsed
            except json.JSONDecodeError:
                pass


        remainder = text[start:]
        for suffix in ["]}}", "]}", "}", "]}]}}", '"]}}', '"]}']:
            try:
                parsed = json.loads(remainder + suffix)
                if isinstance(parsed, dict) and any(k in parsed for k in _EXPECTED_KEYS):
                    return parsed
            except json.JSONDecodeError:
                continue

    return None





def make_deep_fact_id(subject: str, predicate: str, obj: str, amount: str = "") -> str:
    ""
    raw = f"{subject.lower().strip()}|{predicate.lower().strip()}|{obj.lower().strip()}|{amount.strip()}"
    return hashlib.md5(raw.encode()).hexdigest()[:16]





def normalize_name(name: str) -> str:
    ""
    if not name:
        return name
    n = name.strip()
    nl = n.lower()
    for wrong, correct in STT_NAME_CORRECTIONS.items():
        if wrong in nl:
            nl = nl.replace(wrong, correct)
            n = nl.title()
    return n





def extract_deep_facts(
    parsed: dict,
    doc: dict,
    chunk_idx: int = 0,
    data: SBKData | None = None,
) -> list[dict]:
    ""
    facts = []
    source = doc["source"]
    source_id = doc["source_id"]
    source_date = doc.get("date", "")
    source_title = doc.get("title", "")
    now_iso = datetime.now(UTC).isoformat()

    for category in _EXPECTED_KEYS:
        items = parsed.get(category, [])
        if not isinstance(items, list):
            continue

        subcategory_field = _SUBCATEGORY_FIELD.get(category, "")

        for item in items:
            if not isinstance(item, dict):
                continue


            subject = ""
            predicate = ""
            obj = ""
            amount = ""
            currency = ""
            counterparty = ""
            conditions = ""
            timeline = ""
            subcategory = str(item.get(subcategory_field, "")) if subcategory_field else ""
            context = str(item.get("context", "") or "")[:300]
            confidence = str(item.get("confidence", "medium") or "medium")

            if category == "financial":
                subject = str(item.get("person_or_entity", "") or "")
                predicate = subcategory
                obj = str(item.get("value", "") or "")
                amount = str(item.get("value", "") or "")
                currency = str(item.get("currency", "") or "")

            elif category == "deal":
                parties = item.get("parties", [])
                if isinstance(parties, list) and parties:
                    subject = str(parties[0])
                    counterparty = ", ".join(str(p) for p in parties[1:])
                predicate = subcategory
                obj = str(item.get("description", "") or "")
                amount = str(item.get("value", "") or "")
                conditions = str(item.get("conditions", "") or "")

            elif category == "commitment":
                subject = str(item.get("person", "") or "")
                predicate = subcategory
                obj = str(item.get("description", "") or "")
                amount = str(item.get("amount", "") or "")
                currency = str(item.get("currency", "") or "")
                timeline = str(item.get("deadline", "") or "")
                conditions = str(item.get("conditions", "") or "")


                a_chi = item.get("to_whom", "")
                if isinstance(a_chi, list):
                    counterparty = ", ".join(str(p) for p in a_chi if p)
                else:
                    counterparty = str(a_chi or "")

            elif category == "negotiation":
                subject = str(item.get("person", "") or "")
                predicate = subcategory
                obj = str(item.get("description", "") or "")

            elif category == "strategic":
                subject = str(item.get("entity", "") or "")
                predicate = subcategory
                obj = str(item.get("description", "") or "")

            elif category == "operational":
                subject = str(item.get("owner", "") or "")
                predicate = "task"
                obj = str(item.get("task", "") or "")
                timeline = str(item.get("deadline", "") or "")

                resources = item.get("resources", "")
                if isinstance(resources, list):
                    conditions = ", ".join(str(r) for r in resources)
                else:
                    conditions = str(resources or "")


            if not subject.strip() and not obj.strip():
                continue


            subject = normalize_name(subject)
            counterparty = normalize_name(counterparty)


            subject_pid = ""
            counterparty_pid = ""
            if data and subject:
                pid = data.resolve_person_by_name(subject)
                if pid:
                    subject_pid = pid
            if data and counterparty:
                pid = data.resolve_person_by_name(counterparty)
                if pid:
                    counterparty_pid = pid

            fact_id = make_deep_fact_id(subject, predicate, obj, amount)

            facts.append(
                {
                    "fact_id": fact_id,
                    "source_type": source,
                    "source_id": source_id,
                    "source_date": source_date,
                    "source_title": source_title,
                    "category": category,
                    "subcategory": subcategory,
                    "subject": subject,
                    "subject_person_id": subject_pid,
                    "predicate": predicate,
                    "object": obj,
                    "amount": amount,
                    "currency": currency,
                    "counterparty": counterparty,
                    "counterparty_person_id": counterparty_pid,
                    "conditions": conditions,
                    "timeline": timeline,
                    "context": context,
                    "confidence": confidence,
                    "chunk_idx": chunk_idx,
                    "extracted_at": now_iso,
                }
            )

    return facts








def _postprocess_facts(facts: list[dict], data: SBKData | None = None) -> list[dict]:
    ""
    if not facts:
        return facts


    for f in facts:
        f["subject"] = normalize_name(f.get("subject", ""))
        f["counterparty"] = normalize_name(f.get("counterparty", ""))


    if data:
        for f in facts:
            if f["subject"] and not f.get("subject_person_id"):
                pid = data.resolve_person_by_name(f["subject"])
                if pid:
                    f["subject_person_id"] = pid
            if f["counterparty"] and not f.get("counterparty_person_id"):
                pid = data.resolve_person_by_name(f["counterparty"])
                if pid:
                    f["counterparty_person_id"] = pid




    seen: set[tuple] = set()
    deduped = []
    for f in facts:
        fid = f.get("fact_id", "")
        chiave = tuple(str(f.get(c, "") or "") for c in CHIAVE_DI_UNIONE)
        if fid and chiave in seen:
            continue
        seen.add(chiave)
        deduped.append(f)


    filtered = [f for f in deduped if f.get("subject", "").strip() or f.get("object", "").strip()]

    log.debug(f"Post-processing: {len(facts)} -> {len(filtered)} facts (dedup + filter)")
    return filtered



def _process_chunk(
    doc: dict,
    chunk: Chunk,
    force: bool = False,
) -> dict:
    ""
    source = doc["source"]
    source_id = doc["source_id"]
    idx = chunk.chunk_idx


    cache_dir = DEEP_RESPONSES_DIR / source
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{_nome(doc)}_chunk_{idx}.json"

    if cache_file.exists() and not force:
        try:
            parsed = json.loads(cache_file.read_text())

            saved_hash = parsed.pop("_content_hash", None)
            if saved_hash is not None:
                current_hash = compute_source_hash(chunk.text)
                if saved_hash != current_hash:
                    pass
                else:
                    return {
                        "doc": doc,
                        "chunk_idx": idx,
                        "parsed": parsed,
                        "cached": True,
                        "error": None,
                    }
            else:

                return {
                    "doc": doc,
                    "chunk_idx": idx,
                    "parsed": parsed,
                    "cached": True,
                    "error": None,
                }
        except (json.JSONDecodeError, OSError):
            pass


    prompt = DEEP_USER_PROMPT_TEMPLATE.format(
        source_type=source.replace("_", " ").title(),
        source_label=doc.get("title", source_id),
        date=doc.get("date", "unknown"),
        participants=doc.get("participants", "unknown"),
        text=chunk.text,
    )

    doc_provider = doc.get("_provider", _PROVIDER)

    try:
        for _attempt in range(2):
            response = call_claude(
                prompt=prompt,
                system=DEEP_SYSTEM_PROMPT,
                model=SONNET_MODEL,
                max_tokens=8192,
                temperature=0.1 if _attempt == 0 else 0.0,
                provider=doc_provider,
            )
            parsed = parse_deep_response(response)
            if parsed is not None:
                break
        if parsed is None:
            return {
                "doc": doc,
                "chunk_idx": idx,
                "parsed": None,
                "cached": False,
                "error": "Failed to parse response after 2 attempts",
            }


        cache_data = {**parsed, "_content_hash": compute_source_hash(chunk.text)}
        cache_file.write_text(json.dumps(cache_data, ensure_ascii=False, indent=2))
        return {"doc": doc, "chunk_idx": idx, "parsed": parsed, "cached": False, "error": None}

    except Exception as e:
        return {"doc": doc, "chunk_idx": idx, "parsed": None, "cached": False, "error": str(e)}


def _parse_batch_response(response: str, expected_count: int) -> list[dict | None]:
    ""




    text = response.strip()


    if "```" in text:
        parts = text.split("```")
        if len(parts) >= 3 or len(parts) == 2:
            inner = parts[1]
            if inner.startswith(("json", "JSON")):
                inner = inner[4:].lstrip()
            text = inner


    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            results = []
            for item in parsed:
                if isinstance(item, dict) and any(k in item for k in _EXPECTED_KEYS):
                    results.append(item)
                else:
                    results.append(None)
            return results
    except json.JSONDecodeError:
        pass


    start = text.find("[")
    if start >= 0:
        depth = 0
        end = -1
        for i in range(start, len(text)):
            if text[i] == "[":
                depth += 1
            elif text[i] == "]":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end > start:
            try:
                parsed = json.loads(text[start:end])
                if isinstance(parsed, list):
                    results = []
                    for item in parsed:
                        if isinstance(item, dict) and any(k in item for k in _EXPECTED_KEYS):
                            results.append(item)
                        else:
                            results.append(None)
                    return results
            except json.JSONDecodeError:
                pass


        remainder = text[start:]
        for suffix in ["}]", "]}}", "]}", "}]}]", '"}]', '"]}]']:
            try:
                parsed = json.loads(remainder + suffix)
                if isinstance(parsed, list):
                    results = []
                    for item in parsed:
                        if isinstance(item, dict) and any(k in item for k in _EXPECTED_KEYS):
                            results.append(item)
                        else:
                            results.append(None)
                    return results
            except json.JSONDecodeError:
                continue

    return []


def _process_chunk_batch(
    doc_chunk_pairs: list[tuple[dict, Chunk]],
    force: bool = False,
) -> list[dict]:
    ""







    results: list[dict] = []
    uncached_pairs: list[tuple[int, dict, Chunk]] = []


    for doc, chunk in doc_chunk_pairs:
        source = doc["source"]
        cache_dir = DEEP_RESPONSES_DIR / source
        cache_file = cache_dir / f"{_nome(doc)}_chunk_0.json"

        if cache_file.exists() and not force:
            try:
                parsed = json.loads(cache_file.read_text())
                results.append(
                    {
                        "doc": doc,
                        "chunk_idx": 0,
                        "parsed": parsed,
                        "cached": True,
                        "error": None,
                    }
                )
                continue
            except (json.JSONDecodeError, OSError):
                pass

        idx = len(results)
        results.append(
            {
                "doc": doc,
                "chunk_idx": 0,
                "parsed": None,
                "cached": False,
                "error": None,
            }
        )
        uncached_pairs.append((idx, doc, chunk))

    if not uncached_pairs:
        return results


    n = len(uncached_pairs)
    doc_blocks = []
    for i, (_, doc, chunk) in enumerate(uncached_pairs):
        title = doc.get("title", doc["source_id"])
        date = doc.get("date", "unknown")
        participants = doc.get("participants", "unknown")
        doc_blocks.append(
            f"--- DOCUMENT {i + 1} ---\n"
            f"Source: {title}\n"
            f"Date: {date}\n"
            f"Participants: {participants}\n\n"
            f"{chunk.text}\n"
            f"--- END DOCUMENT {i + 1} ---"
        )

    combined_text = "\n\n".join(doc_blocks)
    batch_system = (
        f"You are processing {n} documents. Return a JSON ARRAY of {n} objects, "
        f"one per document in order. Start with [ and end with ].\n\n" + DEEP_SYSTEM_PROMPT
    )
    prompt = (
        f"Analyze these {n} documents for deep intelligence extraction.\n\n"
        f"{combined_text}\n\n"
        f"Return a JSON ARRAY of {n} objects, each with exactly these 6 keys:\n"
        f'[{{"financial": [...], "deal": [...], "commitment": [...], '
        f'"negotiation": [...], "strategic": [...], "operational": [...]}}, ...]'
    )


    batch_provider = (
        uncached_pairs[0][1].get("_provider", _PROVIDER) if uncached_pairs else _PROVIDER
    )

    try:
        for _attempt in range(2):
            response = call_claude(
                prompt=prompt,
                system=batch_system,
                model=SONNET_MODEL,
                max_tokens=8192 * min(n, 4),
                temperature=0.1 if _attempt == 0 else 0.0,
                provider=batch_provider,
            )
            parsed_array = _parse_batch_response(response, n)
            if len(parsed_array) == n:
                break

            if _attempt == 0 and len(parsed_array) > 0:
                log.warning(f"Batch parse: expected {n} results, got {len(parsed_array)}, retrying")
                parsed_array = []


        if len(parsed_array) == n:
            for i, (result_idx, doc, _chunk) in enumerate(uncached_pairs):
                parsed = parsed_array[i]
                results[result_idx]["parsed"] = parsed
                if parsed is not None:
                    cache_dir = DEEP_RESPONSES_DIR / doc["source"]
                    cache_dir.mkdir(parents=True, exist_ok=True)
                    cache_file = cache_dir / f"{_nome(doc)}_chunk_0.json"
                    cache_file.write_text(json.dumps(parsed, ensure_ascii=False, indent=2))
                else:
                    results[result_idx]["error"] = "Parsed as None in batch"
        else:

            log.warning(
                f"Batch parse failed (got {len(parsed_array)}/{n}), "
                f"falling back to individual processing"
            )
            for result_idx, doc, chunk in uncached_pairs:
                individual = _process_chunk(doc, chunk, force=force)
                results[result_idx] = individual

    except Exception as e:

        log.warning(f"Batch API call failed ({e}), falling back to individual processing")
        for result_idx, doc, chunk in uncached_pairs:
            individual = _process_chunk(doc, chunk, force=force)
            results[result_idx] = individual

    return results


def _consolidate_chunks(
    doc: dict,
    chunk_results: list[dict],
    force: bool = False,
) -> dict | None:
    ""
    source = doc["source"]
    source_id = doc["source_id"]

    cache_dir = DEEP_RESPONSES_DIR / source
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{_nome(doc)}_consolidated.json"

    if cache_file.exists() and not force:
        try:
            return json.loads(cache_file.read_text())
        except (json.JSONDecodeError, OSError):
            pass


    combined: dict[str, list] = {k: [] for k in _EXPECTED_KEYS}
    for result in chunk_results:
        parsed = result.get("parsed")
        if not parsed:
            continue
        for cat in _EXPECTED_KEYS:
            items = parsed.get(cat, [])
            if isinstance(items, list):
                combined[cat].extend(items)


    total_facts = sum(len(v) for v in combined.values())
    if total_facts == 0:
        return None

    facts_json = json.dumps(combined, ensure_ascii=False, indent=2)
    num_chunks = len(chunk_results)

    prompt = CONSOLIDATION_PROMPT_TEMPLATE.format(
        num_chunks=num_chunks,
        facts_json=facts_json,
    )


    consolidation_provider = doc.get("_provider", _PROVIDER) if isinstance(doc, dict) else _PROVIDER

    try:
        for _attempt in range(2):
            response = call_claude(
                prompt=prompt,
                system="You are a fact consolidation engine. Merge, dedup, and resolve contradictions.",
                model=SONNET_MODEL,
                max_tokens=4096,
                temperature=0.1 if _attempt == 0 else 0.0,
                provider=consolidation_provider,
            )
            parsed = parse_deep_response(response)
            if parsed is not None:
                break
        if parsed is None:
            log.warning(f"Consolidation failed for {source}/{source_id}, using raw merged")
            parsed = combined

        cache_file.write_text(json.dumps(parsed, ensure_ascii=False, indent=2))
        return parsed

    except PermanentAPIError:



        raise
    except Exception as e:
        log.warning(f"Consolidation error for {source}/{source_id}: {e}")
        return combined


def process_document(
    doc: dict,
    data: SBKData | None = None,
    workers: int = 1,
    force: bool = False,
    min_chars: int = MIN_DOC_CHARS_DEFAULT,
) -> list[dict]:
    ""
    text = doc.get("text", "")
    if len(text) < min_chars:
        return []


    chunks = chunk_document_semantic(
        text, max_chars=CHUNK_MAX_CHARS, overlap_chars=CHUNK_OVERLAP_CHARS
    )


    chunk_results = []
    if workers <= 1 or len(chunks) <= 1:
        for chunk in chunks:
            result = _process_chunk(doc, chunk, force=force)
            chunk_results.append(result)
    else:
        with ThreadPoolExecutor(max_workers=min(workers, len(chunks))) as executor:
            futures = {
                executor.submit(_process_chunk, doc, chunk, force): chunk for chunk in chunks
            }
            for future in as_completed(futures):
                chunk_results.append(future.result())

        chunk_results.sort(key=lambda r: r.get("chunk_idx", 0))


    for result in chunk_results:
        if result.get("error"):
            log.warning(
                f"Chunk {result.get('chunk_idx', '?')} error for "
                f"{doc['source']}/{doc['source_id']}: {result['error']}"
            )


    successful_chunks = [r for r in chunk_results if r.get("parsed")]
    if not successful_chunks:
        return []
    if len(successful_chunks) < len(chunks):
        # The merge waits until every piece has an answer: a merge of only some pieces would stay in the cache
        # and later be read as the whole text.
        log.info(
            f"{doc['source']}/{doc['source_id']}: {len(successful_chunks)} of {len(chunks)} pieces with an "
            "answer, the rest at the next run"
        )
        return []

    if len(successful_chunks) > 1:
        consolidated = _consolidate_chunks(doc, successful_chunks, force=force)
        if consolidated:
            all_facts = extract_deep_facts(consolidated, doc, chunk_idx=-1, data=data)
        else:
            all_facts = []
            for r in successful_chunks:
                all_facts.extend(
                    extract_deep_facts(r["parsed"], doc, chunk_idx=r.get("chunk_idx", 0), data=data)
                )
    else:

        r = successful_chunks[0]
        all_facts = extract_deep_facts(r["parsed"], doc, chunk_idx=r.get("chunk_idx", 0), data=data)


    all_facts = _postprocess_facts(all_facts, data=data)

    return all_facts



def run_batch(
    docs: list[dict],
    data: SBKData | None = None,
    workers: int = 4,
    force: bool = False,
    min_chars: int = MIN_DOC_CHARS_DEFAULT,
    batch_size: int = 1,
) -> list[dict]:
    ""







    eligible = [d for d in docs if len(d.get("text", "")) >= min_chars]
    skipped = len(docs) - len(eligible)
    if skipped > 0:
        log.info(f"Skipping {skipped} documents shorter than {min_chars} chars")

    all_facts: list[dict] = []
    processed = 0
    errors = 0
    start_time = time.time()

    if batch_size <= 1:

        if workers <= 1:
            for doc in eligible:
                try:
                    facts = process_document(
                        doc, data=data, workers=1, force=force, min_chars=min_chars
                    )
                    all_facts.extend(facts)
                except Exception as e:
                    errors += 1
                    log.warning(f"Error processing {doc['source']}/{doc['source_id']}: {e}")
                processed += 1
                if processed % 10 == 0:
                    elapsed = time.time() - start_time
                    log.info(
                        f"Progress: {processed}/{len(eligible)} docs, "
                        f"{len(all_facts)} facts, {errors} errors ({elapsed:.0f}s)"
                    )
        else:

            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = {
                    executor.submit(process_document, doc, data, 1, force, min_chars): doc
                    for doc in eligible
                }
                for future in as_completed(futures):
                    doc = futures[future]
                    try:
                        facts = future.result()
                        all_facts.extend(facts)
                    except Exception as e:
                        errors += 1
                        log.warning(f"Error processing {doc['source']}/{doc['source_id']}: {e}")
                    processed += 1
                    if processed % 10 == 0:
                        elapsed = time.time() - start_time
                        log.info(
                            f"Progress: {processed}/{len(eligible)} docs, "
                            f"{len(all_facts)} facts, {errors} errors ({elapsed:.0f}s)"
                        )
    else:

        single_chunk_docs = []
        multi_chunk_docs = []
        for doc in eligible:
            text_len = len(doc.get("text", ""))
            if text_len <= CHUNK_MAX_CHARS:
                single_chunk_docs.append(doc)
            else:
                multi_chunk_docs.append(doc)

        log.info(
            f"Batch mode (batch_size={batch_size}): "
            f"{len(single_chunk_docs)} single-chunk, {len(multi_chunk_docs)} multi-chunk"
        )



        sc_pairs: list[tuple[dict, Chunk]] = []
        for doc in single_chunk_docs:
            chunks = chunk_document_semantic(
                doc["text"], max_chars=CHUNK_MAX_CHARS, overlap_chars=CHUNK_OVERLAP_CHARS
            )
            if chunks:
                sc_pairs.append((doc, chunks[0]))


        batches = [sc_pairs[i : i + batch_size] for i in range(0, len(sc_pairs), batch_size)]

        if workers <= 1:
            for batch in batches:
                try:
                    batch_results = _process_chunk_batch(batch, force=force)
                    for result in batch_results:
                        if result.get("error"):
                            errors += 1
                            log.warning(
                                f"Batch chunk error for "
                                f"{result['doc']['source']}/{result['doc']['source_id']}: "
                                f"{result['error']}"
                            )
                        if result.get("parsed"):
                            facts = extract_deep_facts(
                                result["parsed"],
                                result["doc"],
                                chunk_idx=0,
                                data=data,
                            )
                            all_facts.extend(facts)
                except Exception as e:
                    errors += len(batch)
                    log.warning(f"Batch processing error: {e}")
                processed += len(batch)
                if processed % 10 == 0:
                    elapsed = time.time() - start_time
                    log.info(
                        f"Progress: {processed}/{len(eligible)} docs, "
                        f"{len(all_facts)} facts, {errors} errors ({elapsed:.0f}s)"
                    )
        else:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = {
                    executor.submit(_process_chunk_batch, batch, force): batch for batch in batches
                }
                for future in as_completed(futures):
                    batch = futures[future]
                    try:
                        batch_results = future.result()
                        for result in batch_results:
                            if result.get("error"):
                                errors += 1
                                log.warning(
                                    f"Batch chunk error for "
                                    f"{result['doc']['source']}/{result['doc']['source_id']}: "
                                    f"{result['error']}"
                                )
                            if result.get("parsed"):
                                facts = extract_deep_facts(
                                    result["parsed"],
                                    result["doc"],
                                    chunk_idx=0,
                                    data=data,
                                )
                                all_facts.extend(facts)
                    except Exception as e:
                        errors += len(batch)
                        log.warning(f"Batch processing error: {e}")
                    processed += len(batch)
                    if processed % 10 == 0:
                        elapsed = time.time() - start_time
                        log.info(
                            f"Progress: {processed}/{len(eligible)} docs, "
                            f"{len(all_facts)} facts, {errors} errors ({elapsed:.0f}s)"
                        )


        if multi_chunk_docs:
            log.info(f"Processing {len(multi_chunk_docs)} multi-chunk documents individually")
            if workers <= 1:
                for doc in multi_chunk_docs:
                    try:
                        facts = process_document(
                            doc, data=data, workers=1, force=force, min_chars=min_chars
                        )
                        all_facts.extend(facts)
                    except Exception as e:
                        errors += 1
                        log.warning(f"Error processing {doc['source']}/{doc['source_id']}: {e}")
                    processed += 1
                    if processed % 10 == 0:
                        elapsed = time.time() - start_time
                        log.info(
                            f"Progress: {processed}/{len(eligible)} docs, "
                            f"{len(all_facts)} facts, {errors} errors ({elapsed:.0f}s)"
                        )
            else:
                with ThreadPoolExecutor(max_workers=workers) as executor:
                    futures = {
                        executor.submit(process_document, doc, data, 1, force, min_chars): doc
                        for doc in multi_chunk_docs
                    }
                    for future in as_completed(futures):
                        doc = futures[future]
                        try:
                            facts = future.result()
                            all_facts.extend(facts)
                        except Exception as e:
                            errors += 1
                            log.warning(f"Error processing {doc['source']}/{doc['source_id']}: {e}")
                        processed += 1
                        if processed % 10 == 0:
                            elapsed = time.time() - start_time
                            log.info(
                                f"Progress: {processed}/{len(eligible)} docs, "
                                f"{len(all_facts)} facts, {errors} errors ({elapsed:.0f}s)"
                            )


        all_facts = _postprocess_facts(all_facts, data=data)

    elapsed = time.time() - start_time
    log.info(
        f"DONE: {processed} docs processed, {len(all_facts)} facts extracted, "
        f"{errors} errors ({elapsed:.0f}s)"
    )
    return all_facts








def _richieste_batch(eligible: list[dict], force: bool = False, cache: dict | None = None):
    ""


    from xs_batch_api import BatchRequest, id_stabile

    seen_ids: set[str] = set()

    for doc in eligible:
        source = doc["source"]
        source_id = doc["source_id"]
        doc_key = f"{source}/{source_id}"
        text = doc.get("text", "")

        chunks = chunk_document_semantic(
            text, max_chars=CHUNK_MAX_CHARS, overlap_chars=CHUNK_OVERLAP_CHARS
        )

        for chunk in chunks:
            cache_dir = DEEP_RESPONSES_DIR / source
            cache_file = cache_dir / f"{_nome(doc)}_chunk_{chunk.chunk_idx}.json"


            if cache_file.exists() and not force:
                if cache is None:

                    continue
                try:
                    parsed = json.loads(cache_file.read_text())
                    cache.setdefault(doc_key, []).append((chunk.chunk_idx, parsed))
                    continue
                except (json.JSONDecodeError, OSError):
                    pass



            custom_id = id_stabile(source, _nome(doc), chunk.chunk_idx, prefisso="deep/")
            doppio = 1
            while custom_id in seen_ids:
                custom_id = id_stabile(
                    source, f"{_nome(doc)}#{doppio}", chunk.chunk_idx, prefisso="deep/"
                )
                doppio += 1
            seen_ids.add(custom_id)

            title = doc.get("title", source_id)
            date = doc.get("date", "unknown")
            participants = doc.get("participants", "unknown")

            prompt = DEEP_USER_PROMPT_TEMPLATE.format(
                source_type=source,
                source_label=title,
                date=date,
                participants=participants,
                text=chunk.text,
            )

            yield (
                BatchRequest(
                    custom_id=custom_id,
                    user_content=prompt,
                    system_prompt=DEEP_SYSTEM_PROMPT,
                    model=SONNET_MODEL,
                    max_tokens=8192,
                    temperature=0.1,
                ),
                doc,
                chunk.chunk_idx,
                len(chunks),
            )


def stima_unione_pezzi(docs: list[dict], force: bool = False) -> dict:
    ""




    from xs_batch_api import uscita_media
    from xs_l3_common import PRICING

    prezzi = PRICING.get(SONNET_MODEL, {"input": 3.0, "output": 15.0})
    per_pezzo = uscita_media(DEEP_RESPONSES_DIR) or 8192 / 4
    per_unione = min(uscita_media(DEEP_RESPONSES_DIR, escludi=("_chunk_",)) or 4096 / 4, 4096)
    unioni = 0
    tok_in = tok_out = 0.0
    for d in docs:
        testo = d.get("text", "")
        if len(testo) <= CHUNK_MAX_CHARS:
            continue
        unita = DEEP_RESPONSES_DIR / d["source"] / f"{_nome(d)}_consolidated.json"
        if unita.exists() and not force:
            continue
        pezzi = len(
            chunk_document_semantic(
                testo, max_chars=CHUNK_MAX_CHARS, overlap_chars=CHUNK_OVERLAP_CHARS
            )
        )
        if pezzi <= 1:
            continue
        unioni += 1
        tok_in += pezzi * per_pezzo + len(CONSOLIDATION_PROMPT_TEMPLATE) / 4
        tok_out += per_unione
    costo = (tok_in * prezzi["input"] + tok_out * prezzi["output"]) / 1_000_000
    return {
        "unioni": unioni,
        "est_input_tokens": int(tok_in),
        "est_output_tokens": int(tok_out),
        "est_cost_usd": round(costo, 2),
    }


def run_batch_api(
    docs: list[dict],
    data: SBKData | None = None,
    force: bool = False,
    min_chars: int = MIN_DOC_CHARS_DEFAULT,
) -> list[dict]:
    ""





    from xs_batch_api import chiudi_stato, run_batch_pipeline


    eligible = [d for d in docs if len(d.get("text", "")) >= min_chars]
    skipped = len(docs) - len(eligible)
    if skipped > 0:
        log.info(f"Skipping {skipped} documents shorter than {min_chars} chars")


    batch_requests: list = []
    request_map: dict[str, tuple[dict, int, int]] = {}
    cached_chunks: dict[str, list[tuple[int, dict]]] = {}
    for richiesta, doc, chunk_idx, n_chunks in _richieste_batch(
        eligible, force=force, cache=cached_chunks
    ):
        batch_requests.append(richiesta)
        request_map[richiesta.custom_id] = (doc, chunk_idx, n_chunks)

    log.info(
        f"Batch API: {len(eligible)} docs, "
        f"{sum(len(v) for v in cached_chunks.values())} cached chunks, "
        f"{len(batch_requests)} new chunks to process"
    )


    api_results: dict[str, dict] = {}
    if batch_requests:
        api_results = run_batch_pipeline(
            batch_requests,
            label="deep-extract",
            poll_interval=30,
            state_dir=DEEP_RESPONSES_DIR,
            tieni_stato=True,
        )



    doc_chunks: dict[str, dict[int, dict | None]] = {}
    doc_lookup: dict[str, tuple[dict, int]] = {}


    for doc_key, chunks_list in cached_chunks.items():
        if doc_key not in doc_chunks:
            doc_chunks[doc_key] = {}
        for chunk_idx, parsed in chunks_list:
            doc_chunks[doc_key][chunk_idx] = parsed


    errors = 0
    for custom_id, result in api_results.items():
        if custom_id not in request_map:
            continue
        doc, chunk_idx, total_chunks = request_map[custom_id]
        source = doc["source"]
        source_id = doc["source_id"]
        doc_key = f"{source}/{source_id}"

        if doc_key not in doc_chunks:
            doc_chunks[doc_key] = {}
        doc_lookup[doc_key] = (doc, total_chunks)

        if result.get("error"):
            errors += 1
            log.warning(f"Batch API error for {doc_key} chunk {chunk_idx}: {result['error']}")
            continue

        parsed = parse_deep_response(result.get("text", ""))
        if parsed is None:
            errors += 1
            log.warning(f"Failed to parse batch result for {doc_key} chunk {chunk_idx}")
            continue

        doc_chunks[doc_key][chunk_idx] = parsed


        cache_dir = DEEP_RESPONSES_DIR / source
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = cache_dir / f"{_nome(doc)}_chunk_{chunk_idx}.json"
        cache_file.write_text(json.dumps(parsed, ensure_ascii=False, indent=2))



    if batch_requests:
        chiudi_stato("deep-extract", DEEP_RESPONSES_DIR)


    for doc in eligible:
        doc_key = f"{doc['source']}/{doc['source_id']}"
        if doc_key in doc_chunks and doc_key not in doc_lookup:
            text = doc.get("text", "")
            total = max(
                1,
                len(
                    chunk_document_semantic(
                        text, max_chars=CHUNK_MAX_CHARS, overlap_chars=CHUNK_OVERLAP_CHARS
                    )
                ),
            )
            doc_lookup[doc_key] = (doc, total)


    all_facts: list[dict] = []

    for doc_key, chunk_map in doc_chunks.items():
        if doc_key not in doc_lookup:
            continue
        doc, total_chunks = doc_lookup[doc_key]

        successful = [(idx, p) for idx, p in sorted(chunk_map.items()) if p is not None]
        if not successful:
            continue
        if len(successful) < total_chunks:
            # Same rule as the sync run: the merge only with every piece read.
            log.info(
                f"{doc_key}: {len(successful)} of {total_chunks} pieces with an answer, the merge waits "
                "for the next run"
            )
            continue

        if len(successful) > 1:

            chunk_results = [{"doc": doc, "chunk_idx": idx, "parsed": p} for idx, p in successful]
            consolidated = _consolidate_chunks(doc, chunk_results, force=force)
            if consolidated:
                facts = extract_deep_facts(consolidated, doc, chunk_idx=-1, data=data)
            else:
                facts = []
                for idx, p in successful:
                    facts.extend(extract_deep_facts(p, doc, chunk_idx=idx, data=data))
        else:
            idx, p = successful[0]
            facts = extract_deep_facts(p, doc, chunk_idx=idx, data=data)

        all_facts.extend(facts)


    all_facts = _postprocess_facts(all_facts, data=data)

    log.info(f"Batch API complete: {len(doc_chunks)} docs, {len(all_facts)} facts, {errors} errors")
    return all_facts











# The answer files of the stage: the key of the call details and of a refusal, and the JSON read and write. The
# relationships stage of this edition does not carry them, so they live here, with the same values.
CHIAVE_RISPOSTA = "_risposta"
CHIAVE_RIFIUTO = "_rifiutato"


def _scrivi_json(percorso: Path, dati: dict) -> None:
    """Writes a JSON file in one step: a temporary file next to it, then the rename."""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(f".{percorso.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, percorso)


def _leggi_json(percorso: Path) -> dict | None:
    try:
        d = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None



SISTEMA_UNIONE = "You are a fact consolidation engine. Merge, dedup, and resolve contradictions."

PREFISSO_UNIONE = "deep-unione/"



def _richiesta_unione(doc: dict, pezzi: dict[int, dict]):
    ""

    from xs_batch_api import BatchRequest, id_stabile

    combined: dict[str, list] = {k: [] for k in _EXPECTED_KEYS}
    for idx in sorted(pezzi):
        for cat in _EXPECTED_KEYS:
            items = pezzi[idx].get(cat, [])
            if isinstance(items, list):
                combined[cat].extend(items)
    if sum(len(v) for v in combined.values()) == 0:
        return None
    prompt = CONSOLIDATION_PROMPT_TEMPLATE.format(
        num_chunks=len(pezzi),
        facts_json=json.dumps(combined, ensure_ascii=False, indent=2),
    )
    return BatchRequest(
        custom_id=id_stabile(doc["source"], _nome(doc), 0, prefisso=PREFISSO_UNIONE),
        user_content=prompt,
        system_prompt=SISTEMA_UNIONE,
    )


def rese_dalla_cache(
    docs: list[dict],
    data: SBKData | None = None,
    min_chars: int = MIN_DOC_CHARS_DEFAULT,
    pavimento: dict[str, str | None] | None = None,
) -> tuple[list[dict], dict]:
    """Reads the answers already in the cache and gets the finished documents ready for the save, with no call.

    The key path (--batch, --batch-api) first writes the answers of the pieces and the merges into the cache; then
    this function, --solo-dalla-cache and the dry count of the save read them the same way. A text is finished when
    every piece has an answer and, for a long text, the merge of the pieces is there too.
    """
    visti: set[str] = set()
    eligible: list[dict] = []
    for d in docs:
        if len(d.get("text", "")) < min_chars:
            continue
        chiave = f"{d['source']}/{d['source_id']}"
        if chiave in visti:
            continue
        visti.add(chiave)
        eligible.append(d)
    if len(docs) - len(eligible):
        log.info(
            f"From the cache: {len(docs) - len(eligible)} documents under {min_chars} characters or duplicated, "
            "skipped"
        )

    gia_scritti: dict[str, list[tuple[int, dict]]] = {}
    senza_risposta = 0
    pezzi_del_testo: dict[str, int] = {}
    for _r, doc, _idx, n in _richieste_batch(eligible, force=False, cache=gia_scritti):
        pezzi_del_testo[f"{doc['source']}/{doc['source_id']}"] = n
        if sotto_il_pavimento(doc, pavimento):
            continue
        senza_risposta += 1

    for chiave, lst in gia_scritti.items():
        pezzi_del_testo.setdefault(chiave, len(lst))

    log.info(
        f"From the cache: {len(eligible)} texts, {sum(len(v) for v in gia_scritti.values())} pieces already read, "
        f"{senza_risposta} pieces without an answer (no call)"
    )

    pezzi: dict[str, dict[int, dict]] = {}
    for chiave, lst in gia_scritti.items():
        for idx, p in lst:
            pezzi.setdefault(chiave, {})[idx] = p

    def _completo(chiave: str) -> bool:
        n = pezzi_del_testo.get(chiave, 0)
        return n > 0 and len(pezzi.get(chiave, {})) == n

    def _unione(doc: dict) -> Path:
        return DEEP_RESPONSES_DIR / doc["source"] / f"{_nome(doc)}_consolidated.json"

    rese: dict[tuple[str, str], Resa] = {}
    aspettano: dict[tuple[str, str], str] = {}
    pronti = 0
    incompleti = 0
    fuori_pavimento = 0

    data = _NomiRicordati(data) if data is not None else None
    for doc in eligible:
        chiave = f"{doc['source']}/{doc['source_id']}"
        documento = chiave_documento(doc["source"], doc["source_id"])
        n = pezzi_del_testo.get(chiave, 0)
        if not _completo(chiave):
            if sotto_il_pavimento(doc, pavimento):
                fuori_pavimento += 1
                aspettano[documento] = "pavimento"
                continue
            incompleti += 1
            aspettano[documento] = "pezzi"
            continue
        unita = _leggi_json(_unione(doc)) if n > 1 else None
        resa = rendi_documento(doc, pezzi[chiave], n, unita, data=data)
        if resa is None and sotto_il_pavimento(doc, pavimento):
            fuori_pavimento += 1
            aspettano[documento] = "pavimento"
            continue
        if resa is None:
            incompleti += 1
            aspettano[documento] = "senza_unione"
            continue
        pronti += 1
        rese[resa.chiave] = resa

    completo = incompleti == 0
    log.info(
        f"From the cache: {pronti} texts with the facts, {incompleti} without all the answers (retried at the "
        "next run)"
    )
    return [], {
        "testi": len(eligible),
        "pronti": pronti,
        "incompleti": incompleti,
        "richieste": senza_risposta,
        "completo": completo,
        "rese": rese,
        "aspettano": aspettano,
        "fuori_pavimento": fuori_pavimento,
    }





_OUTPUT_COLUMNS = [
    "fact_id",
    "source_type",
    "source_id",
    "source_date",
    "source_title",
    "category",
    "subcategory",
    "subject",
    "subject_person_id",
    "predicate",
    "object",
    "amount",
    "currency",
    "counterparty",
    "counterparty_person_id",
    "conditions",
    "timeline",
    "context",
    "confidence",
    "chunk_idx",
    "extracted_at",
]








SCHEMA_FATTI_PROFONDI = pa.schema(
    [
        pa.field(c, pa.int64() if c == "chunk_idx" else pa.string(), nullable=False)
        for c in _OUTPUT_COLUMNS
    ]
)


def nella_forma_del_file(df: pd.DataFrame) -> pd.DataFrame:
    ""





    nomi = SCHEMA_FATTI_PROFONDI.names
    in_piu = [c for c in df.columns if c not in nomi]
    mancano = [c for c in nomi if c not in df.columns]
    if in_piu or mancano:
        raise ValueError(
            f"deep facts out of shape: extra columns {in_piu}, missing columns {mancano}"
        )
    out = df[nomi].copy()
    vuoti: dict[str, int] = {}
    non_testo: dict[str, int] = {}
    for c in nomi:
        if c == "chunk_idx":
            if out[c].isna().any():
                raise ValueError(
                    f"deep facts out of shape: {int(out[c].isna().sum())} rows without chunk_idx"
                )

            if any(isinstance(v, bool) for v in out[c]) or str(out[c].dtype) == "bool":
                raise ValueError(
                    "deep facts out of shape: chunk_idx true or false, not an integer"
                )
            numeri = pd.to_numeric(out[c], errors="coerce")
            if numeri.isna().any() or (numeri % 1 != 0).any():
                raise ValueError(
                    "fatti profondi fuori forma: "
                    f"{int((numeri.isna() | (numeri % 1 != 0)).sum())} rows with a non-integer chunk_idx"
                )
            out[c] = numeri.astype("int64")
        else:
            vuoto = out[c].isna()
            if int(vuoto.sum()):
                vuoti[c] = int(vuoto.sum())

            n = sum(
                1
                for v, nullo in zip(out[c], vuoto, strict=True)
                if not nullo and not isinstance(v, str)
            )
            if n:
                non_testo[c] = n
            out[c] = out[c].fillna("").astype(str)
    if vuoti or non_testo:
        log.warning(
            "Deep facts: rows kept; empty fields written as empty text: %s; non-text values written as "
            "text: %s",
            ", ".join(f"{c} {n}" for c, n in vuoti.items()) or "nessuno",
            ", ".join(f"{c} {n}" for c, n in non_testo.items()) or "nessuno",
        )
    return out.reset_index(drop=True)


def scrivi_nella_forma(df: pd.DataFrame, dove: Path, *, copia_di_prima: bool = True) -> None:
    ""


    import pyarrow.parquet as pq

    tab = pa.Table.from_pandas(
        nella_forma_del_file(df), schema=SCHEMA_FATTI_PROFONDI, preserve_index=False
    ).replace_schema_metadata(None)
    dove.parent.mkdir(parents=True, exist_ok=True)
    if copia_di_prima and dove.exists():
        from sbk_config import _backup_file

        _backup_file(dove, keep=3)
    tmp = dove.with_name(dove.name + ".tmp")
    try:
        pq.write_table(tab, tmp)
        tmp.rename(dove)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    try:
        os.chmod(dove, 0o600)
    except OSError:
        pass



















CHIAVE_DI_UNIONE = ("source_type", "source_id", "fact_id")






VERSIONE_RESA = 2



_CODA_A_PEZZI = re.compile(r"^(?P<chiave>.+)_chunk_\d+$")
_CODA_A_PEZZI_IN_FONDO = r"(?<=.)_chunk_\d+$"


CHIAVE_ILLEGGIBILE = "_illeggibile"

NOME_REGISTRO = "deep-facts-impronte.json"
NOME_DEPOSITO = "deep-facts-deposito"
NOME_RICEVUTA = "ricevuta.json"
VERSIONE_REGISTRO = 1

SEGNI_CHE_TRATTENGONO = ("rifiuto", "illeggibile", "troncata")


def chiave_documento(source_type, source_id) -> tuple[str, str]:
    ""
    sid = "" if source_id is None else str(source_id)
    m = _CODA_A_PEZZI.match(sid)
    return ("" if source_type is None else str(source_type), m.group("chiave") if m else sid)


def _documenti_delle_righe(df: pd.DataFrame) -> pd.MultiIndex:
    ""
    st = df["source_type"].fillna("").astype(str)
    sid = df["source_id"].fillna("").astype(str).str.replace(_CODA_A_PEZZI_IN_FONDO, "", regex=True)
    return pd.MultiIndex.from_arrays([st, sid])


@dataclass
class Resa:
    ""






    chiave: tuple[str, str]
    fatti: list[dict] | None
    impronta: str
    segni: frozenset[str]
    taglio: bool
    estrai: Callable[[], list[dict]] | None = field(default=None, repr=False, compare=False)

    @property
    def fonte(self) -> str:
        return self.chiave[0]

    def i_fatti(self) -> list[dict]:
        ""
        if self.fatti is None:
            self.fatti = self.estrai() if self.estrai is not None else []
        return self.fatti


class _NomiRicordati:
    ""



    def __init__(self, data):
        self._data = data
        self._ricordo: dict[str, str | None] = {}
        self.chiamate = 0

    def resolve_person_by_name(self, name: str) -> str | None:
        if name not in self._ricordo:
            self.chiamate += 1
            self._ricordo[name] = self._data.resolve_person_by_name(name)
        return self._ricordo[name]

    def __getattr__(self, nome):
        return getattr(self._data, nome)

    def __bool__(self) -> bool:
        return bool(self._data)


def _impronta_degli_id(ids) -> str:
    ""
    return hashlib.sha256("\n".join(sorted({str(i) for i in ids})).encode()).hexdigest()


def impronta_del_contenuto(nome: str, file: list[tuple[str, dict]]) -> str:
    ""



    h = hashlib.sha256(f"versione_resa={VERSIONE_RESA}\nnome={nome}\n".encode())
    for etichetta, corpo in file:
        canonico = {
            "categorie": {k: corpo.get(k, []) for k in sorted(_EXPECTED_KEYS)},
            "unione": corpo.get("_unione"),
            "illeggibile": CHIAVE_ILLEGGIBILE in corpo,
            "rifiuto": CHIAVE_RIFIUTO in corpo,
        }
        testo = json.dumps(
            canonico, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
        )
        h.update(f"{etichetta}\0{testo}\n".encode())
    return h.hexdigest()


def _segni_dei_file(file: list[tuple[str, dict]]) -> frozenset[str]:
    segni = set()
    for _e, corpo in file:
        if CHIAVE_RIFIUTO in corpo:
            segni.add("rifiuto")
        if CHIAVE_ILLEGGIBILE in corpo:
            segni.add("illeggibile")
        risposta = corpo.get(CHIAVE_RISPOSTA)
        if isinstance(risposta, dict) and risposta.get("troncata"):
            segni.add("troncata")
    return frozenset(segni)


def rendi_documento(
    doc: dict, pezzi: dict[int, dict], n: int, unione: dict | None, data: SBKData | None = None
) -> Resa | None:
    ""



    if n <= 0 or len(pezzi) != n or any(i not in pezzi for i in range(n)):
        return None
    if n == 1:
        file = [("chunk_0", pezzi[0])]
        corpo, indice = pezzi[0], 0
    elif unione is not None:
        file = [("consolidated", unione)]
        corpo, indice = unione, -1
    elif _richiesta_unione(doc, pezzi) is None:

        file = [(f"chunk_{i}", pezzi[i]) for i in range(n)]
        corpo, indice = None, None
    else:
        return None
    chiave = (doc["source"], chiave_documento(doc["source"], doc["source_id"])[1])

    def estrai() -> list[dict]:
        if corpo is None:
            return []
        return _postprocess_facts(
            extract_deep_facts(corpo, doc, chunk_idx=indice, data=data), data=data
        )

    return Resa(
        chiave=chiave,
        fatti=None,
        impronta=impronta_del_contenuto(_nome(doc), file),
        segni=_segni_dei_file(file),
        taglio=bool(doc.get("taglio")),
        estrai=estrai,
    )





class RegistroIllegibile(Exception):
    ""


def percorso_registro() -> Path:
    return DEEP_FACTS_FILE.with_name(NOME_REGISTRO)


def percorso_deposito() -> Path:
    return DEEP_FACTS_FILE.with_name(NOME_DEPOSITO)


def registro_vuoto() -> dict:
    return {
        "versione": VERSIONE_REGISTRO,
        "versione_resa": VERSIONE_RESA,
        "scritto": "",
        "fonti": {},
    }


def leggi_registro() -> dict | None:
    ""
    p = percorso_registro()
    if not p.exists():
        return None
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RegistroIllegibile(f"{p.name}: {e}") from e
    if not isinstance(dati, dict) or not isinstance(dati.get("fonti"), dict):
        raise RegistroIllegibile(f"{p.name}: unknown shape")
    return dati


def scrivi_registro(reg: dict) -> None:
    ""
    from sbk_config import safe_write_json

    safe_write_json(percorso_registro(), reg, fsync=True)





@dataclass
class Piano:
    ""


    resi: set[tuple[str, str]]
    fatti: list[dict]
    registro: dict
    conti: dict[str, dict[str, int]]
    cambia_registro: bool


def _conti_vuoti() -> dict[str, int]:
    return {
        "nascita": 0,
        "finiti": 0,
        "invariati": 0,

        "documenti_uguali": 0,
        "documenti_con_nuove": 0,
        "documenti_con_solo_nel_file": 0,
        "documenti_con_tutte_e_due": 0,
        "coppie_nuove": 0,
        "coppie_solo_nel_file": 0,
        "entrano": 0,
        "diversi": 0,

        "diversi_restano": 0,
        "resi": 0,
        "sostituiti_diversi": 0,
        "trattenuti": 0,
        "tagliati": 0,
        "aspettano_con_righe": 0,
        "senza_unione_con_righe": 0,
        "registro_non_valido": 0,
        "registro_non_caricati": 0,
        "persone_diverse": 0,
        "righe_uscirebbero": 0,
        "righe_entrerebbero": 0,


        "senza_pezzi": 0,
        "senza_unione": 0,
        "senza_documento": 0,

        "fuori_pavimento": 0,
    }


def righe_del_file_per_documento(fonti) -> dict[tuple[str, str], dict[str, tuple[str, str]]]:
    ""

    fonti = set(fonti)
    if not DEEP_FACTS_FILE.exists() or not fonti:
        return {}
    colonne = ["source_type", "source_id", "fact_id", "subject_person_id", "counterparty_person_id"]
    df = pd.read_parquet(DEEP_FACTS_FILE, columns=colonne)
    df = df[df["source_type"].fillna("").astype(str).isin(fonti)]
    docs = _documenti_delle_righe(df)
    out: dict[tuple[str, str], dict[str, tuple[str, str]]] = {}
    sp = df["subject_person_id"].fillna("").astype(str).tolist()
    cp = df["counterparty_person_id"].fillna("").astype(str).tolist()
    for chiave, fid, a, b in zip(docs, df["fact_id"].astype(str).tolist(), sp, cp, strict=True):
        out.setdefault(tuple(chiave), {})[fid] = (a, b)
    return out


def _trattiene(resa: Resa, righe: dict) -> list[str]:
    ""


    if not righe:
        return []
    segni = set(resa.segni)
    if resa.taglio:
        segni.discard("troncata")
    return sorted(segni & set(SEGNI_CHE_TRATTENGONO))



SECONDI_FRA_LE_RIGHE_DEL_PIANO = 60


def piano_del_giro(
    rese: dict[tuple[str, str], Resa],
    fonti: list[str],
    registro: dict | None,
    *,
    ora: str,
    aspettano: dict[tuple[str, str], str] | None = None,
    caricati: set[tuple[str, str]] | None = None,
    sostituisci_diversi: bool = False,
) -> Piano:
    ""










    aspettano = aspettano or {}
    prima = registro or registro_vuoto()
    reg = json.loads(json.dumps(prima))
    reg.setdefault("fonti", {})
    file_per_doc = righe_del_file_per_documento(fonti)
    conti = {f: _conti_vuoti() for f in fonti}
    for f in fonti:
        if f not in reg["fonti"]:
            reg["fonti"][f] = {"nata": ora, "documenti": {}}
            conti[f]["nascita"] = 1
    resi: set[tuple[str, str]] = set()
    fatti: list[dict] = []

    def voce(resa: Resa, ids, esito: str, **altro) -> dict:
        return {
            "impronta": resa.impronta,
            "fatti": _impronta_degli_id(ids),
            "righe": len(set(ids)),
            "esito": esito,
            "quando": ora,
            **altro,
        }




    guardati = 0
    estratti = 0
    ultima_riga = time.monotonic()
    log.info(f"Fatti profondi, piano del giro: {len(rese)} documenti finiti da guardare")
    for chiave, resa in rese.items():
        if time.monotonic() - ultima_riga >= SECONDI_FRA_LE_RIGHE_DEL_PIANO:
            log.info(
                f"Fatti profondi, piano del giro: {guardati} documenti guardati su {len(rese)}, "
                f"{estratti} coi fatti estratti in questo giro"
            )
            ultima_riga = time.monotonic()
        guardati += 1
        f, sid = chiave
        if f not in conti:
            continue
        c = conti[f]
        c["finiti"] += 1
        righe = file_per_doc.get(chiave, {})
        documenti = reg["fonti"][f]["documenti"]
        vecchia = None if c["nascita"] else documenti.get(sid)
        valida = vecchia is not None and vecchia.get("fatti") == _impronta_degli_id(righe)
        if vecchia is not None and not valida:
            c["registro_non_valido"] += 1


        rivedi = sostituisci_diversi and valida and vecchia.get("esito") == "diverso"
        if rivedi:
            valida = False

        if valida and vecchia.get("impronta") == resa.impronta:
            c["invariati"] += 1
            continue



        if valida and vecchia.get("esito") == "diverso" and not sostituisci_diversi:
            c["diversi_restano"] += 1
            continue
        nuovi = {x["fact_id"]: x for x in resa.i_fatti()}
        estratti += 1
        for fid in righe.keys() & nuovi.keys():
            x = nuovi[fid]
            if righe[fid] != (
                str(x.get("subject_person_id") or ""),
                str(x.get("counterparty_person_id") or ""),
            ):
                c["persone_diverse"] += 1

        def sostituisci(
            esito: str, *, _resa=resa, _righe=righe, _nuovi=nuovi, _c=c, _sid=sid
        ) -> None:
            ferma = _trattiene(_resa, _righe)
            if ferma:
                _c["trattenuti"] += 1
                documenti[_sid] = voce(_resa, _righe, "trattenuto", motivo=ferma)
                return
            resi.add(_resa.chiave)
            fatti.extend(_resa.i_fatti())
            _c["righe_uscirebbero"] += len(_righe)
            _c["righe_entrerebbero"] += len(_nuovi)
            documenti[_sid] = voce(_resa, _nuovi, esito)

        if valida:
            c["resi"] += 1
            sostituisci("reso")
            continue

        if not righe:
            c["entrano"] += 1
            sostituisci("entrato")
            continue
        solo_cache = len(nuovi.keys() - righe.keys())
        solo_file = len(righe.keys() - nuovi.keys())
        c["coppie_nuove"] += solo_cache
        c["coppie_solo_nel_file"] += solo_file
        if solo_cache and solo_file:
            c["documenti_con_tutte_e_due"] += 1
        elif solo_cache:
            c["documenti_con_nuove"] += 1
        elif solo_file:
            c["documenti_con_solo_nel_file"] += 1
        else:
            c["documenti_uguali"] += 1
        if not solo_cache and not solo_file and not resa.taglio:
            documenti[sid] = voce(resa, righe, "uguale")
        elif not solo_cache and not solo_file:
            c["tagliati"] += 1
            sostituisci("tagliato")
        else:
            c["diversi"] += 1
            if sostituisci_diversi:
                c["sostituiti_diversi"] += 1
                sostituisci("sostituito")
            else:
                documenti[sid] = voce(
                    resa,
                    righe,
                    "diverso",
                    solo_cache=solo_cache,
                    solo_file=solo_file,
                )

    for chiave, motivo in aspettano.items():
        if chiave[0] in conti and chiave in file_per_doc:
            conti[chiave[0]]["aspettano_con_righe"] += 1
            if motivo == "senza_unione":
                conti[chiave[0]]["senza_unione_con_righe"] += 1
    if caricati is not None:


        for f in fonti:
            if conti[f]["nascita"]:
                continue
            for sid in reg["fonti"][f]["documenti"]:
                if (f, sid) not in caricati:
                    conti[f]["registro_non_caricati"] += 1
    cambia = reg != prima
    return Piano(resi=resi, fatti=fatti, registro=reg, conti=conti, cambia_registro=cambia)





def _sha_del_file(p: Path) -> str:
    if not p.exists():
        return ""
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for blocco in iter(lambda: fh.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def _nuova_cartella_del_deposito(base: Path) -> Path:
    nome = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    d = base / nome
    n = 1
    while d.exists():
        n += 1
        d = base / f"{nome}-{n}"
    d.mkdir(parents=True)
    return d


def _relativo(p: Path) -> str:
    try:
        return str(p.relative_to(DATA_ROOT))
    except ValueError:
        return p.name


def _scrivi_ricevuta(dove: Path, ric: dict) -> None:
    from sbk_config import safe_write_json

    safe_write_json(dove / NOME_RICEVUTA, ric, fsync=True)


def save_facts(
    facts: list[dict],
    *,
    resi,
    modo: str,
    ora: str | None = None,
) -> dict[str, int]:
    ""















    if modo != "sostituisci":
        raise ValueError(f"unknown mode: {modo!r}")
    adesso = ora or datetime.now(UTC).isoformat()
    resi = {tuple(k) for k in resi}
    conti = {
        "righe_prima": 0,
        "uscite": 0,
        "entrate": 0,
        "righe_dopo": 0,
        "documenti_resi": len(resi),
        "documenti_senza_fatti": 0,
        "deposito": 0,
    }
    new_df = pd.DataFrame(facts) if facts else pd.DataFrame(columns=_OUTPUT_COLUMNS)
    for col in _OUTPUT_COLUMNS:
        if col not in new_df.columns:

            new_df[col] = 0 if col == "chunk_idx" else ""
    new_df = new_df[_OUTPUT_COLUMNS]
    new_df["extracted_at"] = adesso
    new_df = new_df.drop_duplicates(subset=list(CHIAVE_DI_UNIONE), keep="first").reset_index(
        drop=True
    )


    new_df = nella_forma_del_file(new_df)
    doc_nuovi = _documenti_delle_righe(new_df)
    fuori = {tuple(k) for k in doc_nuovi} - resi
    if fuori:
        raise ValueError(f"{len(fuori)} documents with facts and not returned: caller defect")
    conti["documenti_senza_fatti"] = len(resi - {tuple(k) for k in doc_nuovi})

    esistenti = pd.read_parquet(DEEP_FACTS_FILE) if DEEP_FACTS_FILE.exists() else None
    if esistenti is None:
        esce = None
    else:
        conti["righe_prima"] = len(esistenti)
        doc_esistenti = _documenti_delle_righe(esistenti)
        if resi:
            esce = doc_esistenti.isin(list(resi))
        else:
            esce = pd.Series(False, index=esistenti.index).to_numpy()
    uscite = int(esce.sum()) if esce is not None else 0
    conti["uscite"] = uscite
    conti["entrate"] = len(new_df)
    conti["righe_dopo"] = conti["righe_prima"] - uscite + len(new_df)
    if uscite == 0 and new_df.empty:
        log.info(
            "Deep facts: nothing to remove and nothing to add, the file is not rewritten"
        )
        return conti

    if esistenti is not None:


        for col in new_df.columns:
            if col in esistenti.columns and new_df[col].dtype != esistenti[col].dtype:
                try:
                    new_df[col] = new_df[col].astype(esistenti[col].dtype)
                except (TypeError, ValueError):
                    log.warning(f"Deep facts: the column {col} does not take the file's type")
        colonne = list(esistenti.columns) + [
            c for c in new_df.columns if c not in esistenti.columns
        ]
        new_df = new_df.reindex(columns=colonne)



    parti = [esistenti[~esce]] if esistenti is not None else []
    if len(new_df):
        parti.append(new_df)
    combined = nella_forma_del_file(
        pd.concat(parti, ignore_index=True) if len(parti) > 1 else parti[0].reset_index(drop=True)
    )
    tolte = nella_forma_del_file(esistenti[esce]) if uscite else None

    deposito = None
    ricevuta: dict = {}
    if uscite:
        deposito = _nuova_cartella_del_deposito(percorso_deposito())
        per_doc_uscite: dict[tuple[str, str], int] = {}
        for k in _documenti_delle_righe(tolte):
            per_doc_uscite[tuple(k)] = per_doc_uscite.get(tuple(k), 0) + 1
        per_doc_entrate: dict[tuple[str, str], int] = {}
        for k in doc_nuovi if len(new_df) else []:
            per_doc_entrate[tuple(k)] = per_doc_entrate.get(tuple(k), 0) + 1
        ricevuta = {
            "versione": 1,
            "fatta": datetime.now().astimezone().isoformat(timespec="seconds"),
            "stato": "in_corso",
            "file": _relativo(DEEP_FACTS_FILE),
            "deposito": _relativo(deposito / DEEP_FACTS_FILE.name),
            "come_si_rimette": "by union on the document key and fact_id; the rows that entered with this receipt go out",
            "ora": adesso,
            "sha_prima": _sha_del_file(DEEP_FACTS_FILE),
            "righe_prima": conti["righe_prima"],
            "uscite": uscite,
            "entrate": len(new_df),
            "righe_dopo": conti["righe_dopo"],
            "documenti": [
                {
                    "source_type": k[0],
                    "source_id": k[1],
                    "uscite": per_doc_uscite.get(k, 0),
                    "entrate": per_doc_entrate.get(k, 0),
                }
                for k in sorted(set(per_doc_uscite) | (resi & set(per_doc_entrate)))
            ],
        }

        scrivi_nella_forma(tolte, deposito / DEEP_FACTS_FILE.name, copia_di_prima=False)
        try:
            os.chmod(deposito / DEEP_FACTS_FILE.name, 0o600)
        except OSError:
            pass
        _scrivi_ricevuta(deposito, ricevuta)
        conti["deposito"] = 1

    DEEP_FACTS_FILE.parent.mkdir(parents=True, exist_ok=True)


    scrivi_nella_forma(combined, DEEP_FACTS_FILE)
    log.info(
        f"Deep facts: {conti['righe_prima']} rows before, {uscite} out, {len(new_df)} in, "
        f"{len(combined)} after ({conti['documenti_resi']} documents returned)"
    )
    if deposito is not None:
        ricevuta.update({"stato": "scritto", "sha_dopo": _sha_del_file(DEEP_FACTS_FILE)})
        _scrivi_ricevuta(deposito, ricevuta)
    return conti


def salva_il_giro(piano: Piano, *, ora: str | None = None) -> dict[str, int]:
    ""


    adesso = ora or datetime.now(UTC).isoformat()
    conti = save_facts(piano.fatti, resi=piano.resi, modo="sostituisci", ora=adesso)
    if piano.cambia_registro:
        reg = dict(piano.registro)
        reg["versione"] = VERSIONE_REGISTRO
        reg["versione_resa"] = VERSIONE_RESA
        reg["scritto"] = adesso
        scrivi_registro(reg)
    return conti


def _dal_registro_o_esci(leggi):
    ""

    try:
        return leggi()
    except RegistroIllegibile as e:
        print(f"the register of the fingerprints of the deep facts cannot be read: {e}", file=sys.stderr)
        sys.exit(2)


def _registro_o_esci() -> dict | None:
    ""
    return _dal_registro_o_esci(leggi_registro)



_CONTI_NEL_LOG = (
    "nascita",
    "finiti",
    "invariati",
    "resi",
    "entrano",
    "documenti_uguali",
    "documenti_con_nuove",
    "documenti_con_solo_nel_file",
    "documenti_con_tutte_e_due",
    "coppie_nuove",
    "coppie_solo_nel_file",
    "diversi",
    "diversi_restano",
    "sostituiti_diversi",
    "tagliati",
    "trattenuti",
    "aspettano_con_righe",
    "senza_unione_con_righe",
    "registro_non_valido",
    "registro_non_caricati",
    "persone_diverse",
    "righe_uscirebbero",
    "righe_entrerebbero",
    "senza_pezzi",
    "senza_unione",
    "senza_documento",
    "fuori_pavimento",
)


def riga_dei_conti(fonte: str, c: dict[str, int]) -> str:
    return f"  conti {fonte}: " + ", ".join(f"{k} {c.get(k, 0)}" for k in _CONTI_NEL_LOG)


_NOME_DI_RISPOSTA = re.compile(r"^(?P<nome>.+)_(?:chunk_\d+|consolidated)\.json$")


def risposte_senza_documento(documenti: list[dict], fonti: list[str]) -> dict[str, int]:
    ""


    out: dict[str, int] = {}
    for fonte in fonti:
        nomi = {_nome(d) for d in documenti if d.get("source") == fonte}
        cartella = DEEP_RESPONSES_DIR / fonte
        trovati = set()
        if cartella.is_dir():
            for p in cartella.iterdir():
                m = _NOME_DI_RISPOSTA.match(p.name)
                if m and m.group("nome") not in nomi:
                    trovati.add(m.group("nome"))
        out[fonte] = len(trovati)
    return out


def piano_dell_abbonamento(
    esito: dict,
    fonti: list[str],
    documenti: list[dict],
    registro: dict | None,
    *,
    ora: str,
    sostituisci_diversi: bool = False,
) -> Piano:
    ""

    caricati = {chiave_documento(d["source"], d["source_id"]) for d in documenti}
    aspettano = esito.get("aspettano") or {}
    piano = piano_del_giro(
        esito.get("rese") or {},
        fonti,
        registro,
        ora=ora,
        aspettano=aspettano,
        caricati=caricati,
        sostituisci_diversi=sostituisci_diversi,
    )
    voce = {"senza_unione": "senza_unione", "pavimento": "fuori_pavimento"}
    for (fonte, _sid), motivo in aspettano.items():
        if fonte in piano.conti:
            piano.conti[fonte][voce.get(motivo, "senza_pezzi")] += 1
    for fonte, n in risposte_senza_documento(documenti, fonti).items():
        piano.conti[fonte]["senza_documento"] = n
    return piano


def salva_l_abbonamento(
    esito: dict,
    fonti: list[str],
    documenti: list[dict],
    registro: dict | None,
    *,
    sostituisci_diversi: bool = False,
) -> dict[str, int]:
    ""


    ora = datetime.now(UTC).isoformat()
    piano = piano_dell_abbonamento(
        esito, fonti, documenti, registro, ora=ora, sostituisci_diversi=sostituisci_diversi
    )
    log.info("Fatti profondi, documento per documento:")
    for f in fonti:
        log.info(riga_dei_conti(f, piano.conti[f]))
    conti = salva_il_giro(piano, ora=ora)
    try:
        import conto_lavoro

        invariati = sum(c["invariati"] + c["documenti_uguali"] for c in piano.conti.values())
        conto_lavoro.scrivi(
            conto_lavoro.Conto(
                unita="documento",
                fatti=len(piano.resi),
                davanti=int(esito.get("testi") or 0),
                invariati=invariati,
                da_riprendere=int(esito.get("incompleti") or 0),
            )
        )

    except (
        ImportError,
        ValueError,
    ) as e:  # pragma: no cover
        log.warning(f"work count not written: {e}")
    return conti





def stato_del_documento(doc: dict, min_chars: int = MIN_DOC_CHARS_DEFAULT) -> str:
    ""






    testo = doc.get("text", "") or ""
    if len(testo) < min_chars:
        return "mai"
    n = len(
        chunk_document_semantic(testo, max_chars=CHUNK_MAX_CHARS, overlap_chars=CHUNK_OVERLAP_CHARS)
    )
    cartella = DEEP_RESPONSES_DIR / doc["source"]
    pezzi = {i: _leggi_json(cartella / f"{_nome(doc)}_chunk_{i}.json") for i in range(n)}
    if any(p is None for p in pezzi.values()):
        return "aspetta"
    if n == 1 or (cartella / f"{_nome(doc)}_consolidated.json").exists():
        return "finito"
    return "finito" if _richiesta_unione(doc, pezzi) is None else "aspetta"






_TITOLARE = "the owner"


def main():
    parser = argparse.ArgumentParser(
        description="SBK Deep Intelligence Extraction (Claude Sonnet)"
    )
    parser.add_argument("--dry-run", action="store_true", help="Show estimate without processing")
    parser.add_argument("--batch", action="store_true", help="Process all documents")
    parser.add_argument(
        "--batch-api",
        action="store_true",
        help="Use Anthropic Message Batches API (50%% discount, async ~1h)",
    )
    parser.add_argument(
        "--source",
        action="append",
        choices=DEEP_SOURCES,
        help="Filter by source (repeatable)",
    )
    parser.add_argument(
        "--exclude-source",
        action="append",
        default=[],
        metavar="SRC",
        help="Exclude a source from the run (repeatable). The chain passes it for the sources the gate keeps out",
    )

    parser.add_argument("--workers", type=int, default=4, help="Parallel workers (default=4)")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reprocess even if cached (with --batch or --batch-api); in the dry run it also counts the texts "
        "already in cache",
    )
    parser.add_argument(
        "--force-source",
        choices=DEEP_SOURCES,
        metavar="SOURCE",
        help="(P6 point 13) On its own it is dry: it says how many cache files of a source it would move. With --si-svuota "
        "it moves the folder to l3/nlp/deep-responses-deposito/<data>/ with the receipt, and takes along the attempts "
        "of the source. It deletes nothing",
    )
    parser.add_argument(
        "--si-svuota",
        action="store_true",
        help="With --force-source: really moves the source's cache into the store",
    )
    parser.add_argument(
        "--rimetti-fonte",
        metavar="RICEVUTA",
        help="Brings back the cache of a source moved with --force-source (the store's ricevuta.json). Dry without "
        "--applica; refuses if the source folder has been recreated",
    )
    parser.add_argument(
        "--applica",
        action="store_true",
        help="With --rimetti-fonte: really puts it back",
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Only process new/modified documents",
    )
    parser.add_argument(
        "--solo-dalla-cache",
        action="store_true",
        help="(P6) The facts of the finished documents taken from the cached answers, with no call (no executor, "
        "no key). Texts without a piece or without a union and answers without a document are counted. Goes with "
        "--source, --exclude-source, --min-chars, --no-email-filter, --dry-run",
    )
    parser.add_argument(
        "--sostituisci-diversi",
        action="store_true",
        help="(P6) The documents that at the birth of the source have ids different from the file are replaced instead of staying "
        f"as they were. It is a choice about the data of {_TITOLARE}: off by default, and the counts of the differing ones are looked at first",
    )
    parser.add_argument(
        "--dal",
        metavar="AAAA-MM-GG",
        help="(P6) The date floor for all sources: older texts send no requests (they are counted in "
        "fuori_pavimento); if they already have the answers they are returned anyway. Without it: everything is read",
    )
    parser.add_argument(
        "--dal-fonte",
        action="append",
        default=[],
        metavar="FONTE=AAAA-MM-GG|tutto",
        help="The floor of one source, different from --dal (repeatable); «tutto» = no floor for that source",
    )
    parser.add_argument(
        "--json",
        metavar="PERCORSO",
        help="Only with --dry-run: the count per source in JSON (documenti, fuori_pavimento, senza_data, letti, "
        "da_leggere, richieste, caratteri_ingresso) with the floor used. No tokens",
    )
    parser.add_argument("--verbose", action="store_true", help="Debug logging")
    parser.add_argument(
        "--no-email-filter",
        action="store_true",
        help="Disable email pre-filter (send all emails to LLM)",
    )
    parser.add_argument(
        "--min-chars",
        type=int,
        default=MIN_DOC_CHARS_DEFAULT,
        help=f"Minimum document size in chars (default={MIN_DOC_CHARS_DEFAULT})",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1,
        help="Documents per API call for single-chunk docs (default=1, use 10 for Gemini)",
    )
    args = parser.parse_args()
    if (args.batch or args.batch_api) and args.solo_dalla_cache:
        parser.error("--solo-dalla-cache calls nobody: not together with --batch or --batch-api")
    if args.json and not args.dry_run:
        parser.error("--json only works with --dry-run")
    try:
        pavimento = pavimento_dagli_argomenti(args.dal, args.dal_fonte)
    except ValueError as e:
        parser.error(str(e))
    if args.solo_dalla_cache and (args.force or args.incremental):
        parser.error(
            "--solo-dalla-cache calls nobody and reads no new texts: it does not go with --force or --incremental"
        )

    setup_logging(verbose=args.verbose, name="sbk-deep-extract")


    if args.force_source:

        esito = svuota_fonte(args.force_source, applica=args.si_svuota and not args.dry_run)
        print(json.dumps(esito, ensure_ascii=False))
        return
    if args.rimetti_fonte:
        esito = rimetti_fonte(Path(args.rimetti_fonte), applica=args.applica)
        print(json.dumps(esito, ensure_ascii=False))
        if esito.get("rifiutata"):
            sys.exit(2)
        return

    sources_to_process = args.source if args.source else DEEP_SOURCES
    _excl = set(args.exclude_source or [])
    if _excl:
        sources_to_process = [x for x in sources_to_process if x not in _excl]
        log.info(f"Sources EXCLUDED from run: {sorted(_excl)} -> {len(sources_to_process)} remaining")


    if args.incremental:
        from sbk_config import check_inputs_changed


        _deep_input_dirs = [
            DATA_ROOT / "plaud" / "raw",
            DATA_ROOT / "tactiq" / "raw",
            DATA_ROOT / "attio" / "transcripts",
            *ATTIO_WORKSPACE_DIRS.values(),
            EMAILS_DIR,
            DATA_ROOT / "slack" / "conversations",
            DATA_ROOT / "slack" / "dm",
            DATA_ROOT / "whatsapp" / "chats",
            DATA_ROOT / "chatgpt" / "processed",
            DATA_ROOT / "notion" / "processed",
            DATA_ROOT / "gdrive" / "processed",
            VOICE_MEMOS_TRANSCRIPTS_DIR,
        ]
        invariati = not check_inputs_changed("l3-deep-extract", _deep_input_dirs)
        if invariati and not pavimento_ancora_valido(_pavimento_salvato_o_esci(), pavimento):


            log.info(
                "Incremental: inputs equal but floor further back than the checkpoint, running"
            )
            invariati = False
        if invariati:
            log.info("Incremental: inputs unchanged, skipping")
            if args.dry_run:
                if args.json:
                    scrivi_il_conto(
                        Path(args.json),
                        {f: dict.fromkeys(_CAMPI_DEL_CONTO, 0) for f in sources_to_process},
                        pavimento,
                        incrementale_invariato=True,
                    )

                print("\nInputs unchanged since the last real run: the stage would be skipped.")
                print("  New to process:   0")
                print("  Est. chunks:      0 (inputs unchanged, nothing to send)")
                print("  Est. total cost:  $0.00 (inputs unchanged, nothing to send)")
                return
            from sbk_config import mark_last_run

            mark_last_run("l3-deep-extract")
            return


    all_docs: list[dict] = []
    for source in sources_to_process:
        if not LOADERS.get(source):
            log.warning(f"No loader found for source: {source}")
            continue
        docs = documenti_della_fonte(source)
        log.info(f"  {source}: {len(docs)} documents")
        all_docs.extend(docs)

    log.info(f"Total: {len(all_docs)} documents from {len(sources_to_process)} sources")


    if not args.no_email_filter and any(d.get("source") == "email" for d in all_docs):
        email_docs = [d for d in all_docs if d.get("source") == "email"]
        other_docs = [d for d in all_docs if d.get("source") != "email"]
        kept_emails, filter_stats = email_prefilter(email_docs)
        log.info(
            f"Email pre-filter: {filter_stats['total']} -> {filter_stats['kept']} "
            f"({filter_stats['removal_pct']}% removed)"
        )
        all_docs = other_docs + kept_emails

    if args.solo_dalla_cache:
        _solo_dalla_cache(
            args, all_docs, [s for s in sources_to_process if LOADERS.get(s)], pavimento
        )
        return

    fonti_caricate = [s for s in sources_to_process if LOADERS.get(s)]


    if args.dry_run and args.json:

        salvataggio = None
        da_nascere = None
        if args.batch or args.batch_api:




            registro = _registro_o_esci()
            da_nascere = fonti_da_nascere(registro, fonti_caricate)
            if registro is not None and not da_nascere:
                salvataggio = _conti_del_salvataggio_a_secco(args, all_docs, fonti_caricate)
                da_nascere = None
            else:
                log.info(
                    "Save counts not computed: fingerprint registry %s, sources to be born with the "
                    "cache: %s",
                    "assente" if registro is None else "presente",
                    ", ".join(da_nascere) or "nessuna",
                )
                da_nascere = {"registro_esiste": registro is not None, "fonti": da_nascere}
        scrivi_il_conto(
            Path(args.json),
            conto_a_secco(all_docs, sources_to_process, args.min_chars, pavimento),
            pavimento,
            salvataggio=salvataggio,
            registro_da_nascere=da_nascere,
        )
    if args.dry_run:
        eligible = [d for d in all_docs if len(d.get("text", "")) >= args.min_chars]
        dentro = [d for d in eligible if not sotto_il_pavimento(d, pavimento)]
        conti = conto_a_secco(all_docs, sources_to_process, args.min_chars, pavimento)

        from xs_batch_api import stima_costo_richieste, uscita_media

        da_leggere: set[str] = set()

        def _richieste():
            for richiesta, doc, _pezzo, _pezzi in _richieste_batch(dentro, force=args.force):
                da_leggere.add(f"{doc['source']}/{doc['source_id']}")
                yield richiesta

        st = stima_costo_richieste(_richieste(), uscita_token=uscita_media(DEEP_RESPONSES_DIR))
        unione = stima_unione_pezzi(dentro, force=args.force)
        primo_passo = st["est_cost_usd_batch"] if args.batch_api else st["est_cost_usd_sync"]
        print(f"\n{'=' * 65}")
        print("DEEP EXTRACTION — DRY RUN SUMMARY")
        print(f"{'=' * 65}")
        for source in sources_to_process:
            count = sum(1 for d in all_docs if d["source"] == source)
            eligible_count = sum(1 for d in eligible if d["source"] == source)
            nuovi = sum(1 for k in da_leggere if k.split("/", 1)[0] == source)
            print(
                f"  {source:15s}: {count:5d} total, {eligible_count:5d} eligible, "
                f"{eligible_count - nuovi:5d} cached, {nuovi:5d} new"
            )
        print(f"{'=' * 65}")
        print(f"  Total documents:  {len(all_docs):6d}")
        print(f"  Eligible (>={args.min_chars}c): {len(eligible):6d}")
        print(f"  Skipped (short):  {len(all_docs) - len(eligible):6d}")
        print(f"  Cached (pass 1):  {len(eligible) - len(da_leggere):6d}")
        print(f"  New to process:   {len(da_leggere):6d}")
        print(f"  Est. chunks:      {st['richieste']:6d}")
        print(f"  Est. consolidate: {unione['unioni']:6d}")
        print(f"  Below the floor:  {sum(c['fuori_pavimento'] for c in conti.values()):6d}")
        print(f"  Without a date:   {sum(c['senza_data'] for c in conti.values()):6d}")
        print(f"  Est. input tok:   {st['est_input_tokens'] + unione['est_input_tokens']:,}")
        print(f"  Est. output tok:  {st['est_output_tokens'] + unione['est_output_tokens']:,}")
        print(f"  Provider:         {_PROVIDER}")
        print(f"  Model:            {SONNET_MODEL}")
        if args.batch_api:
            print("  Mode:             Anthropic Batch API (50% discount)")
            print(
                f"  Est. batch cost:  ${st['est_cost_usd_batch']:.2f} "
                f"(pass 1, vs ${st['est_cost_usd_sync']:.2f} sync)"
            )
        else:
            print(f"  Est. sync cost:   ${st['est_cost_usd_sync']:.2f} (pass 1)")
        print(f"  Est. direct cost: ${unione['est_cost_usd']:.2f} (consolidation, full price)")
        print(f"  Est. total cost:  ${primo_passo + unione['est_cost_usd']:.2f}")
        print(f"{'=' * 65}")
        return

    if args.batch or args.batch_api:
        data = SBKData()
        registro = _registro_o_esci()
        dentro = [d for d in all_docs if not sotto_il_pavimento(d, pavimento)]
        if len(dentro) < len(all_docs):
            log.info(
                f"Date floor: {len(all_docs) - len(dentro)} documents older than the floor send no requests"
            )
        # The calls write the answers into the cache (their facts are only counted in the log); the facts file
        # is written below from the cache, document by document, with the register of the fingerprints.
        if args.batch:
            run_batch(
                dentro,
                workers=args.workers,
                force=args.force,
                min_chars=args.min_chars,
                batch_size=args.batch_size,
            )
        else:
            run_batch_api(dentro, force=args.force, min_chars=args.min_chars)
        _fatti, esito = rese_dalla_cache(
            all_docs, data=data, min_chars=args.min_chars, pavimento=pavimento
        )
        salva_l_abbonamento(
            esito,
            fonti_caricate,
            all_docs,
            registro,
            sostituisci_diversi=args.sostituisci_diversi,
        )
        completo = esito["completo"]
        if not completo:
            log.info("Inputs checkpoint not saved: not all texts have the answers")

        una_parte = bool(args.source) or bool(args.exclude_source)
        if completo and una_parte:
            log.info("Inputs checkpoint not saved: the run was on a part of the sources")
        if completo and not una_parte:
            from sbk_config import mark_last_run, save_input_checkpoint

            _deep_input_dirs = [
                DATA_ROOT / "plaud" / "raw",
                DATA_ROOT / "tactiq" / "raw",
                DATA_ROOT / "attio" / "transcripts",
                *ATTIO_WORKSPACE_DIRS.values(),
                EMAILS_DIR,
                DATA_ROOT / "slack" / "conversations",
                DATA_ROOT / "slack" / "dm",
                DATA_ROOT / "whatsapp" / "chats",
                DATA_ROOT / "chatgpt" / "processed",
                DATA_ROOT / "notion" / "processed",
                DATA_ROOT / "gdrive" / "processed",
                VOICE_MEMOS_TRANSCRIPTS_DIR,
            ]
            save_input_checkpoint("l3-deep-extract", _deep_input_dirs)

            salva_il_pavimento(pavimento)
            mark_last_run("l3-deep-extract")
    else:
        parser.print_help()
        print(
            "\nUse --batch to run extraction, --batch-api for 50% discount, --dry-run to estimate cost."
        )








CAMPO_DATA_PAVIMENTO = "date_pavimento"
_GIORNO = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CHIAVE_PAVIMENTO = "pavimento_del_checkpoint"

STADIO_CATENA = "l3_deep_extract"
SCHEMA_CONTO = 1
_CAMPI_DEL_CONTO = (
    "documenti",
    "fuori_pavimento",
    "senza_data",
    "letti",
    "da_leggere",
    "richieste",
    "caratteri_ingresso",
)


def data_del_pavimento(doc: dict) -> str | None:
    ""



    import xs_pavimento  # noqa: PLC0415

    return xs_pavimento.data_del_documento(doc) or None


def sotto_il_pavimento(doc: dict, pavimento: dict[str, str | None] | None) -> bool:
    ""
    soglia = (pavimento or {}).get(doc.get("source"))
    data = data_del_pavimento(doc)
    return bool(soglia and data and data < soglia)


def pavimento_dagli_argomenti(
    dal: str | None, dal_fonte: list[str] | None
) -> dict[str, str | None]:
    ""

    if dal is not None and not _GIORNO.match(dal):
        raise ValueError(f"--dal wants AAAA-MM-GG, not {dal!r}")
    pav: dict[str, str | None] = dict.fromkeys(DEEP_SOURCES, dal)
    for voce in dal_fonte or []:
        fonte, sep, valore = voce.partition("=")
        if not sep or fonte not in pav:
            raise ValueError(
                f"--dal-fonte wants FONTE=AAAA-MM-GG or FONTE=tutto with a source of the stage: {voce!r}"
            )
        if valore == "tutto":
            pav[fonte] = None
        elif _GIORNO.match(valore):
            pav[fonte] = valore
        else:
            raise ValueError(f"--dal-fonte vuole FONTE=AAAA-MM-GG o FONTE=tutto: {voce!r}")
    return pav


def pavimento_ancora_valido(salvato: dict | None, oggi: dict[str, str | None]) -> bool:
    ""



    if salvato is None:
        return True
    for fonte in set(oggi) | set(salvato):
        o, s = oggi.get(fonte), salvato.get(fonte)
        if s is None:
            continue
        if o is None or s > o:
            return False
    return True


def pavimento_salvato() -> dict | None:
    reg = leggi_registro()
    v = (reg or {}).get(CHIAVE_PAVIMENTO)
    return v if isinstance(v, dict) else None


def salva_il_pavimento(pavimento: dict[str, str | None]) -> None:
    ""
    reg = leggi_registro() or registro_vuoto()
    if reg.get(CHIAVE_PAVIMENTO) == dict(pavimento):
        return
    reg[CHIAVE_PAVIMENTO] = dict(pavimento)
    scrivi_registro(reg)


def conto_a_secco(
    documenti: list[dict],
    fonti: list[str],
    min_chars: int,
    pavimento: dict[str, str | None] | None,
) -> dict[str, dict[str, int]]:
    ""







    conti = {f: dict.fromkeys(_CAMPI_DEL_CONTO, 0) for f in fonti}
    eligible = []
    for d in documenti:
        c = conti.get(d.get("source"))
        if c is None:
            continue
        c["documenti"] += 1
        if data_del_pavimento(d) is None:
            c["senza_data"] += 1
        if len(d.get("text", "") or "") < min_chars:
            c["letti"] += 1
        else:
            eligible.append(d)
    per_doc: dict[str, list] = {}
    gia: dict[str, list[tuple[int, dict]]] = {}
    for r, doc, _i, _n in _richieste_batch(eligible, cache=gia):
        per_doc.setdefault(f"{doc['source']}/{doc['source_id']}", []).append(r)
    visti: set[str] = set()
    for doc in eligible:
        chiave = f"{doc['source']}/{doc['source_id']}"
        if chiave in visti:
            continue
        visti.add(chiave)
        c = conti[doc["source"]]
        richieste = list(per_doc.get(chiave, []))
        pezzi = dict(gia.get(chiave, []))
        if not richieste and len(pezzi) > 1:
            unita = DEEP_RESPONSES_DIR / doc["source"] / f"{_nome(doc)}_consolidated.json"
            r = None if unita.exists() else _richiesta_unione(doc, pezzi)
            if r is not None:
                richieste.append(r)
        if not richieste:
            c["letti"] += 1
            continue
        if sotto_il_pavimento(doc, pavimento):
            c["fuori_pavimento"] += 1
            continue
        c["da_leggere"] += 1
        c["richieste"] += len(richieste)
        c["caratteri_ingresso"] += sum(
            len(r.user_content or "") + len(r.system_prompt or "") for r in richieste
        )
    return conti


def scrivi_il_conto(
    percorso: Path,
    conti: dict[str, dict[str, int]],
    pavimento: dict[str, str | None],
    *,
    incrementale_invariato: bool = False,
    salvataggio: dict[str, dict[str, int]] | None = None,
    registro_da_nascere: dict | None = None,
) -> None:
    ""



    totale = dict.fromkeys(_CAMPI_DEL_CONTO, 0)
    fonti = []
    for fonte, c in conti.items():
        fonti.append({"fonte": fonte, **{k: int(c[k]) for k in _CAMPI_DEL_CONTO}})
        for k in _CAMPI_DEL_CONTO:
            totale[k] += int(c[k])
    dati = {
        "schema": SCHEMA_CONTO,
        "stadio": STADIO_CATENA,
        "quando": datetime.now().astimezone().isoformat(timespec="seconds"),
        "pavimento": {f: pavimento.get(f) for f in DEEP_SOURCES},
        "incrementale_invariato": bool(incrementale_invariato),
        "fonti": fonti,
        "totale": totale,
    }
    if salvataggio is not None:
        dati["salvataggio"] = salvataggio
    if registro_da_nascere is not None:
        dati["salvataggio"] = None
        dati["registro_da_nascere"] = registro_da_nascere
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(f".{percorso.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, percorso)




NOME_DEPOSITO_RISPOSTE = "deep-responses-deposito"


def percorso_deposito_risposte() -> Path:
    return DEEP_RESPONSES_DIR.with_name(NOME_DEPOSITO_RISPOSTE)


def _file_dei_tentativi() -> Path:
    ""
    return DEEP_RESPONSES_DIR / "_tentativi" / f"{STADIO_CATENA}.tentativi"


def _leggi_tentativi() -> dict:
    d = _leggi_json(_file_dei_tentativi())
    return d if isinstance(d, dict) else {}


def _elenco_della_cartella(cartella: Path) -> list[dict]:
    ""
    out = []
    for p in sorted(x for x in cartella.rglob("*") if x.is_file()):
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for blocco in iter(lambda fh=fh: fh.read(1 << 20), b""):
                h.update(blocco)
        out.append(
            {
                "nome": str(p.relative_to(cartella)),
                "byte": p.stat().st_size,
                "sha256": h.hexdigest(),
            }
        )
    return out


def _impronta_dell_elenco(elenco: list[dict]) -> str:
    righe = "\n".join(f"{e['nome']}\0{e['byte']}" for e in elenco)
    return hashlib.sha256(righe.encode()).hexdigest()


def svuota_fonte(fonte: str, *, applica: bool) -> dict:
    ""




    cartella = DEEP_RESPONSES_DIR / fonte
    tentativi = {k: v for k, v in _leggi_tentativi().items() if k.startswith(f"{fonte}/")}
    if not cartella.is_dir():
        return {
            "fonte": fonte,
            "file": 0,
            "byte": 0,
            "tentativi": len(tentativi),
            "spostata": False,
        }
    elenco = _elenco_della_cartella(cartella)
    conto = {
        "fonte": fonte,
        "file": len(elenco),
        "byte": sum(e["byte"] for e in elenco),
        "tentativi": len(tentativi),
    }
    if not applica:
        log.info(
            f"--force-source {fonte} a secco: sposterebbe {conto['file']} file ({conto['byte']} byte) e "
            f"{conto['tentativi']} attempts; with --si-svuota it moves them into the store"
        )
        return {**conto, "spostata": False, "a_secco": True}
    deposito = _nuova_cartella_del_deposito(percorso_deposito_risposte())
    ricevuta = {
        "versione": 1,
        "fatta": datetime.now().astimezone().isoformat(timespec="seconds"),
        "stato": "in_corso",
        "fonte": fonte,
        "da": _relativo(cartella),
        "a": _relativo(deposito / fonte),
        **{k: conto[k] for k in ("file", "byte")},
        "impronta_elenco": _impronta_dell_elenco(elenco),
        "elenco": elenco,
        "tentativi": tentativi,
    }
    _scrivi_ricevuta(deposito, ricevuta)
    os.rename(cartella, deposito / fonte)
    if tentativi:
        resto = {k: v for k, v in _leggi_tentativi().items() if k not in tentativi}
        _scrivi_json(_file_dei_tentativi(), resto)
    ricevuta.update(
        {"stato": "spostata", "finita": datetime.now().astimezone().isoformat(timespec="seconds")}
    )
    _scrivi_ricevuta(deposito, ricevuta)
    log.info(
        f"--force-source {fonte}: {conto['file']} files and {conto['tentativi']} attempts in the store"
    )
    return {**conto, "spostata": True, "ricevuta": str(deposito / NOME_RICEVUTA)}


def rimetti_fonte(ricevuta_path: Path, *, applica: bool) -> dict:
    ""


    ric = _leggi_json(ricevuta_path)
    if not ric or ric.get("stato") != "spostata":
        return {"rifiutata": True, "perche": "receipt missing or not in the moved state"}
    fonte = str(ric["fonte"])
    dentro = ricevuta_path.parent / fonte
    qui = DEEP_RESPONSES_DIR / fonte
    if qui.exists():
        return {
            "rifiutata": True,
            "perche": "the source folder has been recreated",
            "fonte": fonte,
            "file_qui": sum(1 for x in qui.rglob("*") if x.is_file()),
            "file_nel_deposito": sum(1 for x in dentro.rglob("*") if x.is_file())
            if dentro.is_dir()
            else 0,
        }
    if not dentro.is_dir() or _impronta_dell_elenco(_elenco_della_cartella(dentro)) != ric.get(
        "impronta_elenco"
    ):
        return {
            "rifiutata": True,
            "perche": "the folder in the store is not the one of the receipt",
            "fonte": fonte,
        }
    tentativi = ric.get("tentativi") or {}
    if not applica:
        return {
            "fonte": fonte,
            "file": ric.get("file"),
            "tentativi": len(tentativi),
            "a_secco": True,
        }
    qui.parent.mkdir(parents=True, exist_ok=True)
    os.rename(dentro, qui)
    if tentativi:
        ora = _leggi_tentativi()
        for k, v in tentativi.items():
            ora.setdefault(k, v)
        _scrivi_json(_file_dei_tentativi(), ora)
    ric.update(
        {"stato": "rimessa", "rimessa": datetime.now().astimezone().isoformat(timespec="seconds")}
    )
    _scrivi_ricevuta(ricevuta_path.parent, ric)
    return {"fonte": fonte, "file": ric.get("file"), "tentativi": len(tentativi), "rimessa": True}


def _pavimento_salvato_o_esci() -> dict | None:
    return _dal_registro_o_esci(pavimento_salvato)


def fonti_da_nascere(registro: dict | None, fonti: list[str]) -> list[str]:
    ""


    nate = set(((registro or {}).get("fonti") or {}).keys())
    out = []
    for f in fonti:
        if f in nate:
            continue
        cartella = DEEP_RESPONSES_DIR / f
        if cartella.is_dir() and any(p.suffix == ".json" for p in cartella.iterdir()):
            out.append(f)
    return out


def _conti_del_salvataggio_a_secco(
    args, all_docs: list[dict], fonti: list[str]
) -> dict[str, dict[str, int]]:
    ""

    registro = _registro_o_esci()
    _f, esito = rese_dalla_cache(all_docs, data=SBKData(), min_chars=args.min_chars)
    piano = piano_dell_abbonamento(
        esito,
        fonti,
        all_docs,
        registro,
        ora=datetime.now(UTC).isoformat(),
        sostituisci_diversi=args.sostituisci_diversi,
    )
    for f in fonti:
        log.info(riga_dei_conti(f, piano.conti[f]))
    return piano.conti


def _solo_dalla_cache(
    args, all_docs: list[dict], fonti: list[str], pavimento: dict[str, str | None] | None = None
) -> None:
    ""

    registro = _registro_o_esci()
    data = SBKData()
    _fatti, esito = rese_dalla_cache(
        all_docs, data=data, min_chars=args.min_chars, pavimento=pavimento
    )
    if args.dry_run:
        piano = piano_dell_abbonamento(
            esito,
            fonti,
            all_docs,
            registro,
            ora=datetime.now(UTC).isoformat(),
            sostituisci_diversi=args.sostituisci_diversi,
        )
        print(f"\n{'=' * 65}")
        print("DEEP EXTRACTION — ONLY FROM THE CACHE, DRY RUN (no call, no write)")
        print(f"{'=' * 65}")
        for f in fonti:
            print(riga_dei_conti(f, piano.conti[f]))
        print(f"  Documents that would be returned: {len(piano.resi)}")
        print(f"{'=' * 65}")
        return
    conti = salva_l_abbonamento(
        esito, fonti, all_docs, registro, sostituisci_diversi=args.sostituisci_diversi
    )
    log.info(
        f"Only from the cache: {conti['uscite']} rows out, {conti['entrate']} in, {conti['righe_dopo']} in the file"
    )


def _acquire_lock():
    ""
    if not acquire_pid_lock("deep-extract", logger=log):


        log.warning("deep-extract: lock held by another instance, exit 75")
        sys.exit(75)




_LUCCHETTO_DELLA_PULIZIA = ("audio", "catena-deposito", "pulizia.lock")


def _lucchetto_della_pulizia() -> Path:
    return DATA_ROOT.joinpath(*_LUCCHETTO_DELLA_PULIZIA)


def _rispetta_la_pulizia() -> None:
    ""


    import fcntl

    p = _lucchetto_della_pulizia()
    if not p.exists():
        return
    with open(p, "rb") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log.warning("deep-extract: the audio zone cleanup is running, exit 75")
            sys.exit(75)
        fcntl.flock(fh, fcntl.LOCK_UN)


def _prima_del_giro(argv: list[str]) -> None:
    ""

    if chiede_il_secco(argv):
        return
    _acquire_lock()
    _rispetta_la_pulizia()


from pipeline_decorator import pipeline_step


@pipeline_step(name="l3-deep-extract", source="l3-deep-extract", stage="l3", mark_run=False)
def _pipeline_run():
    _prima_del_giro(sys.argv[1:])
    main()


if __name__ == "__main__":

    if chiede_solo_aiuto(sys.argv[1:]):
        main()
    else:
        _pipeline_run()

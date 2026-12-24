#!/usr/bin/env python3
""





























from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import threading as _threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests as _requests
import schedule
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
_CROSS_SOURCE_DIR = _TOOLS_DIR / "cross-source"
_PROJECT_ROOT = _TOOLS_DIR.parent

def _carica_env(percorso: Path) -> list:
    """Load the .env into the environment, as SBK did (override=True); nothing is left out."""
    from dotenv import load_dotenv

    load_dotenv(percorso, override=True)
    return []


def carica_ambiente() -> list:
    ""



    global SELF_ALERT_CHANNEL_ID
    saltati = _carica_env(_PROJECT_ROOT / ".env")
    SELF_ALERT_CHANNEL_ID = _canale_degli_avvisi_a_se()
    return saltati


import dati_propri  # noqa: E402
import slack_auth  # noqa: E402
from secrets_adapter import SegretoNonLeggibile, get_secret  # noqa: E402

from sbk_config import (  # noqa: E402
    DATA_ROOT,
    SLACK_CHANNEL_INDEX_FILE,
    SLACK_CONVERSATIONS_DIR,
    mark_last_run,
    safe_write_json,
    user_cfg,
    utc_now,
)


def _ledger_log(service, method, direction, caller, status="ok", detail=None, latency_ms=None):
    ""
    try:
        from monitoring.api_ledger import log_api_call

        log_api_call(
            service, method, direction, caller, status, detail=detail, latency_ms=latency_ms
        )
    except Exception:
        pass



STATE_FILE = DATA_ROOT / ".sync-state.json"
ALERTS_DIR = DATA_ROOT / "alerts"
MONITOR_LOG = DATA_ROOT / "monitor.log"




ASCOLTATORI_SPENTI = (
    "Ascoltatori in tempo reale spenti, il monitor guarda e avvisa, non scarica niente "
    "e non scrive le conversazioni di Slack. La pipeline si lancia a mano"
)


EMAILS_DIR = DATA_ROOT / "emails"
ACCOUNTS_FILE = EMAILS_DIR / "accounts.json"
GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]



# Your Slack user id: SLACK_USER_ID in your own data, otherwise resolved on first use with auth.test on
# your user token (see tools/slack_auth.py). The workspace is the one your token belongs to, so no team
# id is set or sent.
SLACK_USER_ID = dati_propri.carica("sbk-monitor", "SLACK_USER_ID", "")


def _own_slack_user_id() -> str:
    global SLACK_USER_ID
    if not SLACK_USER_ID:
        SLACK_USER_ID = slack_auth.own_user_id()
    return SLACK_USER_ID


def _mentions_you(text: str) -> bool:
    uid = _own_slack_user_id()
    return bool(uid) and f"<@{uid}>" in text


# Your consent to model jobs (SBK_MONITOR_MODEL=1 in .env, or --with-model). The monitor has no such
# job any more; the name stays so the setting and the flag keep their meaning.
MODEL_CONSENT_ENV = "SBK_MONITOR_MODEL"


ATTIO_API_KEY_ENV = "ATTIO_API_KEY"
ATTIO_API_BASE = "https://api.attio.com/v2"






_PAROLA_LEGALE = "legal"
ALERT_KEYWORDS_URGENT = [
    "urgente",
    "urgent",
    "asap",
    "emergenza",
    "emergency",
    "scadenza",
    "deadline",
    "critico",
    "critical",
    "legale",
    "tribunale",
    "avvocato",
    "lawyer",
    "contenzioso",
    _PAROLA_LEGALE,
]
ALERT_KEYWORDS_IMPORTANT = [
    "fundraising",
    "investitore",
    "investor",
    "term sheet",
    "due diligence",
    "closing",
    "bridge",
    "safe",
    "nda",
    "acquisizione",
    "acquisition",
    "partnership",
    "deal",
    "board",
    "assemblea",
    "delibera",
]



log = logging.getLogger("sbk-monitor")


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(name)s] %(levelname)s %(message)s"
    logging.basicConfig(level=level, format=fmt)

    from logging.handlers import RotatingFileHandler

    MONITOR_LOG.parent.mkdir(parents=True, exist_ok=True)
    fh = RotatingFileHandler(MONITOR_LOG, maxBytes=10_000_000, backupCount=5, encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(logging.Formatter(fmt))
    logging.getLogger().addHandler(fh)





def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {
        "slack": {"last_check": None, "channel_timestamps": {}},
        "email": {"last_check": None, "account_timestamps": {}},
        "calendar": {"last_check": None},
        "attio": {"last_check": None},
        "alerts_pending": [],
        "stats": {"total_checks": 0, "total_new_messages": 0, "total_alerts": 0},
    }


def save_state(state: dict):
    safe_write_json(STATE_FILE, state)


_state_lock = _threading.Lock()


def load_state_locked() -> dict:
    ""
    with _state_lock:
        return load_state()


def save_state_locked(state: dict) -> None:
    ""
    with _state_lock:
        save_state(state)





# Default activity windows (local hours). Adapt to your own routine or override
# from a schedule config: night quiet begins at _QUIET_START, daytime runs
# _DAY_START.._DAY_END, the rest of the evening is treated as ACTIVE.
_QUIET_START = 2
_DAY_START = 8
_DAY_END = 22


def get_tier() -> str:
    ""
    now = datetime.now()
    hour = now.hour
    weekday = now.weekday()
    is_weekend = weekday >= 5

    if _QUIET_START <= hour < _DAY_START:
        return "QUIET"
    elif is_weekend:
        if _DAY_START <= hour < _DAY_END:
            return "ACTIVE"
        else:
            return "QUIET"
    else:
        if _DAY_START <= hour < _DAY_END:
            return "PEAK"
        elif hour >= _DAY_END or hour < _QUIET_START:
            return "ACTIVE"
        else:
            return "QUIET"


_DEFAULT_TIER_INTERVALS = {

    "PEAK": (5, 5, 3),
    "ACTIVE": (15, 15, 10),
    "QUIET": (30, 60, 0),
}

_DEFAULT_SLACK_PRIORITY = {
    "PEAK": {"IMMEDIATE": 60, "HIGH": 300, "LOW": 43200},
    "ACTIVE": {"IMMEDIATE": 120, "HIGH": 900, "LOW": 43200},
    "QUIET": {"IMMEDIATE": 300, "HIGH": 1800, "LOW": 86400},
}


SCHEDULE_CONFIG = DATA_ROOT / "pipeline-schedule.json"


def _load_tier_config():
    ""
    try:
        config = json.loads(SCHEDULE_CONFIG.read_text())
        settings = config.get("_settings", {})
        tiers = settings.get("tiers", {})
        if tiers:
            return {
                tier: (v["slack_min"], v["email_min"], v["calendar_min"])
                for tier, v in tiers.items()
            }
    except (OSError, json.JSONDecodeError, KeyError):
        pass
    return _DEFAULT_TIER_INTERVALS


def _load_slack_priority_config():
    ""
    try:
        config = json.loads(SCHEDULE_CONFIG.read_text())
        return config.get("_settings", {}).get("slack_priority", _DEFAULT_SLACK_PRIORITY)
    except (OSError, json.JSONDecodeError):
        pass
    return _DEFAULT_SLACK_PRIORITY



TIER_INTERVALS = _load_tier_config()



SLACK_PRIORITY_INTERVALS = _load_slack_priority_config()


_PRIORITY_CONV_TYPES = {
    "IMMEDIATE": ["im", "mpim"],
    "HIGH": ["public_channel", "private_channel"],
    "LOW": ["public_channel", "private_channel"],
}






def _canale_degli_avvisi_a_se() -> str:
    return os.environ.get(
        "SBK_SELF_ALERT_CHANNEL",
        dati_propri.carica("sbk-monitor", "SELF_ALERT_CHANNEL_PREDEFINITO", ""),
    )


# The DM where the monitor's own alerts land, so they are not alerted on again.
SELF_ALERT_CHANNEL_ID = _canale_degli_avvisi_a_se()


_SLACK_MAX_RPM = 40


_SLACK_MAX_DM_PER_CYCLE = 50
_SLACK_DM_CURSOR_KEY = "dm_batch_cursor"

_DM_CHANNEL_IDS_KEY = "dm_channel_ids"
_SLACK_CYCLE_TIMEOUT_SECS = 120
_SLACK_CB_THRESHOLD = 3
_SLACK_CB_RESET_AFTER = 2


def _segreto_o_ripiego(servizio: str, conto: str) -> str | None:
    ""





    try:
        return get_secret(servizio, conto)
    except SegretoNonLeggibile as e:
        log.warning("Portachiavi: %s Si continua col ripiego.", e)
        return None






SENZA_TOKEN_SLACK = slack_auth.USER_TOKEN_HELP


def _get_slack_token() -> str | None:
    """Your personal Slack app's user token (Keychain sbk-slack/user-token, then SLACK_USER_TOKEN)."""
    return slack_auth.user_token()


_slack_rate_limited_this_cycle = 0


def _is_api_token(token: str) -> bool:
    ""
    return token.startswith(("xoxb-", "xoxp-", "xoxe.xoxp-", "xoxe.xoxb-"))


def _slack_api(method: str, token: str, params: dict = None, *, _retries: int = 2) -> dict | None:
    ""



    if params is None:
        params = {}

    if not _is_api_token(token):
        log.warning(f"Slack API {method}: not a Slack user or bot token, call skipped")
        return None

    for attempt in range(_retries + 1):
        t0 = time.monotonic()
        try:
            resp = _requests.post(
                f"https://slack.com/api/{method}",
                data=params,
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
            data = resp.json()
            latency = int((time.monotonic() - t0) * 1000)
            if data.get("ok"):
                _ledger_log("slack", method, "READ", "sbk_monitor", latency_ms=latency)
                return data
            else:
                err = data.get("error", "unknown")
                if err == "ratelimited" and attempt < _retries:
                    retry_after = int(resp.headers.get("Retry-After", 3))
                    retry_after = max(1, min(retry_after, 30))
                    log.info(
                        f"Slack API {method}: rate limited, waiting {retry_after}s (attempt {attempt + 1}/{_retries + 1})"
                    )
                    _ledger_log(
                        "slack",
                        method,
                        "READ",
                        "sbk_monitor",
                        "rate_limited",
                        detail=f"retry_after={retry_after}",
                        latency_ms=latency,
                    )
                    time.sleep(retry_after)
                    continue
                log.warning(f"Slack API {method} error: {err}")
                if err == "ratelimited":
                    global _slack_rate_limited_this_cycle
                    _slack_rate_limited_this_cycle += 1
                status = "rate_limited" if err == "ratelimited" else "error"
                _ledger_log(
                    "slack",
                    method,
                    "READ",
                    "sbk_monitor",
                    status,
                    detail=err,
                    latency_ms=latency,
                )
        except Exception as e:
            latency = int((time.monotonic() - t0) * 1000)
            log.warning(f"Slack API {method} failed: {e}")
            _ledger_log(
                "slack",
                method,
                "READ",
                "sbk_monitor",
                "error",
                detail=str(e)[:200],
                latency_ms=latency,
            )
    return None





def classify_slack_channels(state: dict) -> dict[str, str]:
    ""






    tiers: dict[str, str] = {}
    channel_ts = state["slack"].get("channel_timestamps", {})




    for ch_id in channel_ts:
        if ch_id.startswith("D") and ch_id != SELF_ALERT_CHANNEL_ID:
            tiers[ch_id] = "IMMEDIATE"




    for ch_id in state["slack"].get(_DM_CHANNEL_IDS_KEY, []):
        if ch_id and ch_id not in tiers and ch_id != SELF_ALERT_CHANNEL_ID:
            tiers[ch_id] = "IMMEDIATE"


    index_file = SLACK_CHANNEL_INDEX_FILE
    if index_file.exists():
        try:
            with open(index_file, encoding="utf-8") as fh:
                index = json.load(fh)
            for ch in index.get("channels", []):
                ch_id = ch.get("id", "")
                if ch_id in tiers:
                    continue
                if ch.get("is_member"):
                    tiers[ch_id] = "HIGH"
        except (json.JSONDecodeError, OSError):
            pass


    for ch_id in channel_ts:
        if ch_id not in tiers:
            tiers[ch_id] = "LOW"

    counts = {"IMMEDIATE": 0, "HIGH": 0, "LOW": 0}
    for t in tiers.values():
        counts[t] = counts.get(t, 0) + 1
    log.debug(f"Channel classification: {counts}")

    return tiers


def _discover_convos_by_types(token: str, channel_ts: dict, conv_types: list[str]) -> list[tuple]:
    ""


    active_convos = []
    for conv_type_filter in conv_types:
        cursor = None
        while True:
            params = {
                "types": conv_type_filter,
                "limit": "200",
                "exclude_archived": "true",
            }
            if cursor:
                params["cursor"] = cursor

            # users.conversations: only the conversations you are a member of.
            result = _slack_api("users.conversations", token, params)
            if not result:
                break

            if cursor:
                time.sleep(1.0)

            for ch in result.get("channels", []):
                ch_id = ch.get("id", "")
                if ch.get("is_im"):
                    ctype = "dm"
                elif ch.get("is_mpim"):
                    ctype = "group_dm"
                else:
                    ctype = "channel"

                last_seen = channel_ts.get(ch_id, "0")
                active_convos.append((ctype, ch_id, last_seen))

            next_cursor = result.get("response_metadata", {}).get("next_cursor", "")
            if not next_cursor:
                break
            cursor = next_cursor
    return active_convos


def _fetch_slack_history_timed(
    token: str,
    convos: list[tuple],
    channel_ts: dict,
    priority: str,
    deadline: float | None = None,
) -> list[dict]:
    ""




    if deadline is None:
        deadline = time.monotonic() + _SLACK_CYCLE_TIMEOUT_SECS

    new_messages = []
    throttle_delay = 1.5 if len(convos) > 20 else 0

    for idx, (conv_type, ch_id, last_ts) in enumerate(convos):

        if throttle_delay and idx > 0:
            time.sleep(throttle_delay)
        if time.monotonic() >= deadline:
            log.warning(
                f"Slack {priority}: timeout after {idx}/{len(convos)} convos, partial results saved"
            )
            break

        params = {"channel": ch_id, "limit": "50"}
        if last_ts and last_ts != "0":
            params["oldest"] = last_ts

        history = _slack_api("conversations.history", token, params)
        if not history:
            continue

        msgs = history.get("messages", [])
        max_ts_seen = last_ts

        for msg in msgs:
            ts = msg.get("ts", "0")
            if ts <= last_ts:
                continue
            if ts > max_ts_seen:
                max_ts_seen = ts

            subtype = msg.get("subtype", "")
            if subtype in (
                "bot_message",
                "channel_join",
                "channel_leave",
                "channel_topic",
                "channel_purpose",
                "channel_name",
                "pinned_item",
            ):
                continue

            user_id = msg.get("user", "")
            text = msg.get("text", "")
            if not text.strip():
                continue

            new_messages.append(
                {
                    "source": "slack",
                    "type": conv_type,
                    "channel_id": ch_id,
                    "user_id": user_id,
                    "text": text,
                    "ts": ts,
                    "timestamp": datetime.fromtimestamp(float(ts), tz=UTC).isoformat(),
                    "is_mention": _mentions_you(text),
                    "is_dm": conv_type in ("dm", "group_dm"),
                    "priority_tier": priority,
                }
            )


        if max_ts_seen and max_ts_seen != "0":
            channel_ts[ch_id] = max_ts_seen

    return new_messages


def check_slack_priority(state: dict) -> tuple[list[dict], bool]:
    ""







    global _slack_rate_limited_this_cycle
    _slack_rate_limited_this_cycle = 0

    token = _get_slack_token()
    if not token:
        log.warning(slack_auth.USER_TOKEN_HELP)
        return [], False

    tier = get_tier()
    intervals = SLACK_PRIORITY_INTERVALS[tier]
    now = time.time()
    deadline = time.monotonic() + _SLACK_CYCLE_TIMEOUT_SECS


    tier_checks = state["slack"].setdefault("tier_last_check", {})
    for k in ("IMMEDIATE", "HIGH", "LOW"):
        if k not in tier_checks:
            tier_checks[k] = 0


    for k, v in tier_checks.items():
        if isinstance(v, str) and v:
            try:
                tier_checks[k] = datetime.fromisoformat(v).timestamp()
            except (ValueError, TypeError):
                tier_checks[k] = 0


    due_tiers = []
    for priority in ["IMMEDIATE", "HIGH", "LOW"]:
        last = tier_checks.get(priority, 0)
        if now - last >= intervals[priority]:
            due_tiers.append(priority)

    if not due_tiers:
        return [], False


    channel_tiers = classify_slack_channels(state)
    state["slack"]["channel_tiers"] = channel_tiers

    channel_ts = state["slack"].get("channel_timestamps", {})
    all_new_messages = []


    if "IMMEDIATE" in due_tiers:
        log.info("Slack priority: checking IMMEDIATE (DMs/MPIMs)")
        convos = _discover_convos_by_types(token, channel_ts, ["im", "mpim"])
        total_dms = len(convos)
        if convos:
            state["slack"][_DM_CHANNEL_IDS_KEY] = sorted({c for _, c, _ in convos})


        if total_dms > _SLACK_MAX_DM_PER_CYCLE:
            convos.sort(key=lambda x: x[1])
            cursor = state["slack"].get(_SLACK_DM_CURSOR_KEY, 0)

            end = cursor + _SLACK_MAX_DM_PER_CYCLE
            if end <= total_dms:
                convos = convos[cursor:end]
            else:
                convos = convos[cursor:] + convos[: end - total_dms]
            new_cursor = (cursor + _SLACK_MAX_DM_PER_CYCLE) % total_dms
            state["slack"][_SLACK_DM_CURSOR_KEY] = new_cursor
            log.info(
                f"Slack IMMEDIATE: batch {cursor}->{cursor + _SLACK_MAX_DM_PER_CYCLE} "
                f"({len(convos)} convos, {total_dms} total)"
            )
        else:
            state["slack"][_SLACK_DM_CURSOR_KEY] = 0
            log.info(f"Slack IMMEDIATE: {total_dms} DM conversations (all)")

        msgs = _fetch_slack_history_timed(token, convos, channel_ts, "IMMEDIATE", deadline)
        all_new_messages.extend(msgs)
        tier_checks["IMMEDIATE"] = datetime.now(UTC).isoformat()


    channel_tiers_due = [t for t in ["HIGH", "LOW"] if t in due_tiers]
    if channel_tiers_due:
        log.info(f"Slack priority: checking {channel_tiers_due} (channels)")
        all_channel_convos = _discover_convos_by_types(
            token, channel_ts, ["public_channel", "private_channel"]
        )

        for priority in channel_tiers_due:
            priority_channels = {ch_id for ch_id, t in channel_tiers.items() if t == priority}
            filtered = [(t, c, last) for t, c, last in all_channel_convos if c in priority_channels]
            log.info(f"Slack {priority}: {len(filtered)} conversations to check")

            msgs = _fetch_slack_history_timed(token, filtered, channel_ts, priority, deadline)
            all_new_messages.extend(msgs)
            tier_checks[priority] = datetime.now(UTC).isoformat()

    state["slack"]["channel_timestamps"] = channel_ts
    state["slack"]["last_check"] = datetime.now(UTC).isoformat()

    was_rate_limited = _slack_rate_limited_this_cycle > 0

    if due_tiers:
        rl_tag = " [RATE-LIMITED]" if was_rate_limited else ""
        log.info(
            f"Slack priority: checked {due_tiers}, {len(all_new_messages)} new messages{rl_tag}"
        )

    return all_new_messages, was_rate_limited



_TIER_RECLASSIFY_INTERVAL = 6 * 3600


_tier_reclassify_running = False


def reclassify_channel_tiers(state: dict) -> None:
    ""







    global _tier_reclassify_running
    if _tier_reclassify_running:
        log.debug("Tier reclassify: previous run still active, skipping")
        return
    _tier_reclassify_running = True
    try:
        _reclassify_channel_tiers_inner(state)
    finally:
        _tier_reclassify_running = False


def _reclassify_channel_tiers_inner(state: dict) -> None:
    last_reclassify = state["slack"].get("tier_reclassify_ts")
    if last_reclassify:
        try:
            if isinstance(last_reclassify, str):
                last_ts = datetime.fromisoformat(last_reclassify).timestamp()
            else:
                last_ts = float(last_reclassify)
            if time.time() - last_ts < _TIER_RECLASSIFY_INTERVAL:
                return
        except (ValueError, TypeError):
            pass

    log.info("Channel tier reclassification: starting")


    tiers = classify_slack_channels(state)


    cutoff = datetime.now(UTC) - timedelta(days=30)
    cutoff_ts = str(cutoff.timestamp())
    owner_active_channels: set[str] = set()
    own_id = _own_slack_user_id()


    conv_dir = SLACK_CONVERSATIONS_DIR
    if conv_dir.exists():
        for jf in conv_dir.glob("*.json"):
            if jf.name.startswith("_"):
                continue
            try:
                with open(jf, encoding="utf-8") as fh:
                    data = json.load(fh)
                ch_id = data.get("channel_id", "")
                if not ch_id or ch_id.startswith("D"):
                    continue


                for msg in data.get("messages", []):
                    if own_id and msg.get("user") == own_id and msg.get("ts", "0") > cutoff_ts:
                        owner_active_channels.add(ch_id)
                        break
            except (json.JSONDecodeError, OSError):
                continue


    promoted = 0
    for ch_id in owner_active_channels:
        if tiers.get(ch_id) == "LOW":
            tiers[ch_id] = "HIGH"
            promoted += 1

    state["slack"]["channel_tiers"] = tiers
    state["slack"]["tier_reclassify_ts"] = datetime.now(UTC).isoformat()
    save_state_locked(state)

    counts = {"IMMEDIATE": 0, "HIGH": 0, "LOW": 0}
    for t in tiers.values():
        counts[t] = counts.get(t, 0) + 1
    log.info(
        f"Channel tier reclassification: done. "
        f"{promoted} promoted to HIGH. "
        f"IMMEDIATE={counts['IMMEDIATE']}, HIGH={counts['HIGH']}, LOW={counts['LOW']}"
    )





def _build_gmail_creds(account_name: str) -> Credentials | None:
    ""
    accounts = {}
    if ACCOUNTS_FILE.exists():
        accounts = json.loads(ACCOUNTS_FILE.read_text())

    if account_name not in accounts:
        return None

    acc = accounts[account_name]
    refresh_token = _segreto_o_ripiego("sbk-gmail", account_name)
    if not refresh_token:
        refresh_token = acc.get("refresh_token")
    if not refresh_token:
        return None

    client_id = os.environ.get("GOOGLE_OAUTH_CLIENT_ID", acc.get("client_id", ""))
    client_secret = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", acc.get("client_secret", ""))

    return Credentials(
        token=None,
        refresh_token=refresh_token,
        client_id=client_id,
        client_secret=client_secret,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=GMAIL_SCOPES,
    )


def check_email(state: dict) -> list[dict]:
    ""
    if not ACCOUNTS_FILE.exists():
        log.warning("Email: no accounts.json found")
        return []

    accounts = json.loads(ACCOUNTS_FILE.read_text())
    account_ts = state["email"].get("account_timestamps", {})
    new_messages = []

    for acct_name in accounts:
        creds = _build_gmail_creds(acct_name)
        if not creds:
            log.warning(f"Email [{acct_name}]: no credentials")
            continue

        try:
            service = build("gmail", "v1", credentials=creds)
        except Exception as e:
            log.warning(f"Email [{acct_name}]: service build failed: {e}")
            continue


        last_check = account_ts.get(acct_name)
        if last_check:

            try:
                dt = datetime.fromisoformat(last_check)
                after_str = dt.strftime("%Y/%m/%d")
                query = f"after:{after_str} in:inbox"
            except Exception:
                query = "in:inbox newer_than:1d"
        else:
            query = "in:inbox newer_than:1d"

        try:
            t0 = time.monotonic()
            resp = service.users().messages().list(userId="me", q=query, maxResults=50).execute()
            _ledger_log(
                "gmail",
                "messages.list",
                "READ",
                "sbk_monitor",
                latency_ms=int((time.monotonic() - t0) * 1000),
            )
        except Exception as e:
            log.warning(f"Email [{acct_name}]: list failed: {e}")
            _ledger_log(
                "gmail", "messages.list", "READ", "sbk_monitor", "error", detail=str(e)[:200]
            )
            continue

        msg_ids = [m["id"] for m in resp.get("messages", [])]
        log.info(f"Email [{acct_name}]: {len(msg_ids)} new messages")

        for msg_id in msg_ids[:50]:
            try:
                t0 = time.monotonic()
                msg = (
                    service.users()
                    .messages()
                    .get(
                        userId="me",
                        id=msg_id,
                        format="metadata",
                        metadataHeaders=["From", "To", "Subject", "Date"],
                    )
                    .execute()
                )
                _ledger_log(
                    "gmail",
                    "messages.get",
                    "READ",
                    "sbk_monitor",
                    latency_ms=int((time.monotonic() - t0) * 1000),
                )
            except Exception:
                _ledger_log("gmail", "messages.get", "READ", "sbk_monitor", "error")
                continue

            headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
            snippet = msg.get("snippet", "")

            new_messages.append(
                {
                    "source": "email",
                    "account": acct_name,
                    "msg_id": msg_id,
                    "from": headers.get("From", ""),
                    "to": headers.get("To", ""),
                    "subject": headers.get("Subject", ""),
                    "date": headers.get("Date", ""),
                    "snippet": snippet,
                    "labels": msg.get("labelIds", []),
                    "timestamp": datetime.now(UTC).isoformat(),
                }
            )

        account_ts[acct_name] = datetime.now(UTC).isoformat()


        mark_last_run(f"email-{acct_name}")

    state["email"]["account_timestamps"] = account_ts
    state["email"]["last_check"] = datetime.now(UTC).isoformat()
    log.info(f"Email: {len(new_messages)} new messages total")
    return new_messages





def _load_calendar_sync_tokens() -> dict:
    ""
    token_file = DATA_ROOT / ".calendar-sync-tokens.json"
    if token_file.exists():
        try:
            return json.loads(token_file.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_calendar_sync_tokens(tokens: dict) -> None:
    ""
    token_file = DATA_ROOT / ".calendar-sync-tokens.json"
    safe_write_json(token_file, tokens)


def _calendar_creds(label: str):
    """Credentials of the calendar plugin's own login (Keychain sbk-gcal/<label>)."""
    try:
        import google_oauth

        return google_oauth.stored_credentials("sbk-gcal", label)
    except Exception as e:
        log.warning(f"Calendar [{label}]: reading the stored login failed: {e}")
        return None


def calendar_account() -> str:
    """The Google account whose calendars the monitor watches.

    calendar.account in sbk.config.json; otherwise the first mailbox label in
    <data root>/emails/accounts.json; otherwise the first of email_accounts in
    sbk.config.json. Empty when none of them is set.
    """
    label = str(user_cfg("calendar.account", "") or "").strip()
    if label:
        return label
    if ACCOUNTS_FILE.exists():
        try:
            accounts = json.loads(ACCOUNTS_FILE.read_text())
        except (json.JSONDecodeError, OSError):
            accounts = {}
        if isinstance(accounts, dict) and accounts:
            return str(next(iter(accounts)))
    configured = user_cfg("email_accounts", []) or []
    return str(configured[0]) if configured else ""


def check_calendar(state: dict, days_ahead: int = 90) -> list[dict]:
    """Calendar events of the account chosen by calendar_account()."""
    label = calendar_account()
    if not label:
        log.warning(
            "Calendar: no Google account configured. Set calendar.account in sbk.config.json "
            "or add a mailbox to emails/accounts.json"
        )
        return []
    creds = _calendar_creds(label)
    if not creds:
        log.warning(
            f"Calendar: no calendar login for '{label}'. Sign in once with: "
            f"uv run python tools/calendar/ca-l0-download.py --account {label}"
        )
        return []

    try:
        service = build("calendar", "v3", credentials=creds)
    except Exception as e:
        log.warning(f"Calendar: service build failed: {e}")
        return []

    sync_tokens = _load_calendar_sync_tokens()
    api_calls = 0
    events = []
    changed_count = 0

    try:

        cal_list = service.calendarList().list().execute()
        api_calls += 1
        calendars = cal_list.get("items", [])

        for cal in calendars:
            cal_id = cal["id"]
            cal_name = cal.get("summary", cal_id)
            saved_token = sync_tokens.get(cal_id)

            try:
                if saved_token:

                    cal_events, new_token, was_reset = _calendar_incremental_sync(
                        service, cal_id, cal_name, saved_token, days_ahead
                    )
                    api_calls += 1
                    if was_reset:
                        api_calls += 1
                else:

                    cal_events, new_token = _calendar_full_fetch(
                        service, cal_id, cal_name, days_ahead
                    )
                    api_calls += 1

                if new_token:
                    sync_tokens[cal_id] = new_token

                changed_count += len(cal_events)
                events.extend(cal_events)

            except Exception as e:
                log.warning(f"Calendar [{cal_name}]: sync failed: {e}")

    except Exception as e:
        log.warning(f"Calendar: calendar list failed: {e}")

    _save_calendar_sync_tokens(sync_tokens)
    state["calendar"]["last_check"] = datetime.now(UTC).isoformat()
    log.info(
        f"Calendar: {len(events)} events ({changed_count} changed), "
        f"{api_calls} API calls, {len(sync_tokens)} calendars tracked"
    )
    return events


def _calendar_full_fetch(
    service, cal_id: str, cal_name: str, days_ahead: int
) -> tuple[list[dict], str | None]:
    ""
    now = datetime.now(UTC)
    time_min = now.isoformat()
    time_max = (now + timedelta(days=days_ahead)).isoformat()

    events = []
    next_sync_token = None
    page_token = None

    while True:
        params = {
            "calendarId": cal_id,
            "timeMin": time_min,
            "timeMax": time_max,
            "maxResults": 250,
            "singleEvents": True,
            "orderBy": "startTime",
        }
        if page_token:
            params["pageToken"] = page_token

        result = service.events().list(**params).execute()

        for ev in result.get("items", []):
            events.append(_parse_calendar_event(ev, cal_name, cal_id))

        page_token = result.get("nextPageToken")
        if not page_token:
            next_sync_token = result.get("nextSyncToken")
            break

    return events, next_sync_token


def _calendar_incremental_sync(
    service, cal_id: str, cal_name: str, sync_token: str, days_ahead: int
) -> tuple[list[dict], str | None, bool]:
    ""
    try:
        result = (
            service.events()
            .list(
                calendarId=cal_id,
                syncToken=sync_token,
            )
            .execute()
        )

        events = []
        for ev in result.get("items", []):

            if ev.get("status") == "cancelled":
                continue
            events.append(_parse_calendar_event(ev, cal_name, cal_id))

        new_token = result.get("nextSyncToken")
        if events:
            log.info(f"Calendar [{cal_name}]: {len(events)} changed events (incremental)")
        return events, new_token, False

    except Exception as e:
        error_str = str(e)
        if "410" in error_str or "Gone" in error_str or "Sync token" in error_str:

            log.info(f"Calendar [{cal_name}]: sync token expired, doing full fetch")
            evts, token = _calendar_full_fetch(service, cal_id, cal_name, days_ahead)
            return evts, token, True
        raise


def _parse_calendar_event(ev: dict, cal_name: str, cal_id: str) -> dict:
    ""
    start = ev.get("start", {}).get("dateTime") or ev.get("start", {}).get("date", "")
    end = ev.get("end", {}).get("dateTime") or ev.get("end", {}).get("date", "")
    attendees = [a.get("email", "") for a in ev.get("attendees", [])]

    return {
        "source": "calendar",
        "calendar": cal_name,
        "calendar_id": cal_id,
        "event_id": ev.get("id", ""),
        "summary": ev.get("summary", "(no title)"),
        "start": start,
        "end": end,
        "location": ev.get("location", ""),
        "attendees": attendees,
        "status": ev.get("status", ""),
        "description": ev.get("description", "")[:500],
    }





def classify_message(msg: dict) -> dict:
    ""


    if SELF_ALERT_CHANNEL_ID and msg.get("channel_id") == SELF_ALERT_CHANNEL_ID:
        msg["urgency"] = "normal"
        msg["self_alert"] = True
        msg["classified_at"] = datetime.now(UTC).isoformat()
        return msg

    text = msg.get("text", "") or msg.get("snippet", "") or msg.get("subject", "")
    text_lower = text.lower()


    urgency = "normal"
    for kw in ALERT_KEYWORDS_URGENT:
        if kw in text_lower:
            urgency = "urgent"
            break
    if urgency == "normal":
        for kw in ALERT_KEYWORDS_IMPORTANT:
            if kw in text_lower:
                urgency = "important"
                break


    if msg.get("is_dm") and urgency == "normal":
        urgency = "important"


    if msg.get("is_mention") and urgency == "normal":
        urgency = "important"

    msg["urgency"] = urgency
    msg["classified_at"] = datetime.now(UTC).isoformat()
    return msg





def check_attio(state: dict) -> list[dict]:
    ""
    api_key = os.environ.get(ATTIO_API_KEY_ENV)
    if not api_key:
        log.warning("Attio: no API key found")
        return []

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    attio_state = state.setdefault("attio", {})
    last_check = attio_state.get("last_check")
    changes = []


    for obj_slug in ("people", "companies"):
        try:

            payload = {
                "sorts": [{"attribute": "updated_at", "direction": "desc"}],
                "limit": 20,
            }
            t0 = time.monotonic()
            resp = _requests.post(
                f"{ATTIO_API_BASE}/objects/{obj_slug}/records/query",
                headers=headers,
                json=payload,
                timeout=30,
            )
            latency = int((time.monotonic() - t0) * 1000)
            if resp.status_code != 200:
                log.warning(f"Attio {obj_slug}: API returned {resp.status_code}")
                _ledger_log(
                    "attio",
                    f"records/query/{obj_slug}",
                    "READ",
                    "sbk_monitor",
                    "error",
                    detail=f"HTTP {resp.status_code}",
                    latency_ms=latency,
                )
                continue

            _ledger_log(
                "attio", f"records/query/{obj_slug}", "READ", "sbk_monitor", latency_ms=latency
            )
            data = resp.json()
            records = data.get("data", [])


            new_records = []
            for rec in records:
                updated = rec.get("updated_at")
                if updated and last_check:
                    try:
                        rec_ts = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                        check_ts = datetime.fromisoformat(last_check)
                        if check_ts.tzinfo is None:
                            check_ts = check_ts.replace(tzinfo=UTC)
                        if rec_ts <= check_ts:
                            continue
                    except (ValueError, TypeError):
                        pass
                new_records.append(rec)

            if new_records:
                log.info(f"Attio {obj_slug}: {len(new_records)} modified records")
                changes.extend(
                    [
                        {
                            "source": "attio",
                            "object": obj_slug,
                            "record_id": r.get("id", {}).get("record_id", "?"),
                            "updated_at": r.get("updated_at", ""),
                        }
                        for r in new_records
                    ]
                )

        except _requests.RequestException as e:
            log.warning(f"Attio {obj_slug} check failed: {e}")
            _ledger_log(
                "attio",
                f"records/query/{obj_slug}",
                "READ",
                "sbk_monitor",
                "error",
                detail=str(e)[:200],
            )
        except Exception as e:
            log.error(f"Attio {obj_slug} unexpected error: {e}")
            _ledger_log(
                "attio",
                f"records/query/{obj_slug}",
                "READ",
                "sbk_monitor",
                "error",
                detail=str(e)[:200],
            )

    if changes:

        log.info(f"Attio: {len(changes)} total changes detected")

    attio_state["last_check"] = datetime.now(UTC).isoformat()
    attio_state["last_changes"] = len(changes)
    save_state_locked(state)
    return changes








def _is_slack_cb_tripped(state: dict) -> bool:
    ""
    cb = state["slack"].get("circuit_breaker", {})
    return cb.get("tripped", False)


def _update_slack_cb_rate_limited(state: dict) -> None:
    ""
    cb = state["slack"].setdefault("circuit_breaker", {})
    consecutive_rl = cb.get("consecutive_rate_limited", 0) + 1
    cb["consecutive_rate_limited"] = consecutive_rl
    cb["clean_streak"] = 0
    if consecutive_rl >= _SLACK_CB_THRESHOLD:
        cb["tripped"] = True
        cb["tripped_at"] = datetime.now(UTC).isoformat()
        log.warning(
            f"Slack circuit breaker TRIPPED after {consecutive_rl} consecutive rate-limited cycles"
        )


def _update_slack_cb_clean(state: dict, msg_count: int) -> None:
    ""
    cb = state["slack"].setdefault("circuit_breaker", {})
    clean = cb.get("clean_streak", 0) + 1
    cb["clean_streak"] = clean
    if cb.get("tripped") and clean >= _SLACK_CB_RESET_AFTER:
        cb["tripped"] = False
        cb["consecutive_rate_limited"] = 0
        log.info(
            f"Slack circuit breaker RESET after {clean} clean cycles ({msg_count} msgs last cycle)"
        )




_slack_cycle_running = False
_email_cycle_running = False


def run_cycle(sources: list[str] | None = None):
    ""
    if sources is None:
        sources = ["slack", "email"]
    if "slack" in sources:
        _run_slack_cycle_inner()
    if "email" in sources:
        _run_email_cycle_inner()


def run_slack_cycle():
    ""
    global _slack_cycle_running
    if _slack_cycle_running:
        log.debug("Slack cycle: previous run still active, skipping")
        return
    t = _threading.Thread(target=_run_slack_cycle_thread, daemon=True)
    t.start()


def _run_slack_cycle_thread():
    ""
    global _slack_cycle_running
    _slack_cycle_running = True
    try:
        _run_slack_cycle_inner()
    finally:
        _slack_cycle_running = False


def _run_slack_cycle_inner():
    ""
    state = load_state_locked()
    tier = get_tier()
    cycle_start = time.time()
    log.info(f"─── Slack cycle start | Tier: {tier} ───")


    if _is_slack_cb_tripped(state):
        log.info("Slack: circuit breaker TRIPPED, skipping cycle")

        _update_slack_cb_clean(state, 0)
        save_state_locked(state)
        return

    try:
        slack_msgs, was_rl = check_slack_priority(state)



        for msg in slack_msgs:
            classify_message(msg)


        if was_rl:
            _update_slack_cb_rate_limited(state)
        else:
            _update_slack_cb_clean(state, len(slack_msgs))


        state["stats"]["total_checks"] = state["stats"].get("total_checks", 0) + 1
        state["stats"]["total_new_messages"] = state["stats"].get("total_new_messages", 0) + len(
            slack_msgs
        )


        urgent = [
            m
            for m in slack_msgs
            if m.get("urgency") in ("urgent", "important")
            and m.get("channel_id") != SELF_ALERT_CHANNEL_ID
            and not m.get("self_alert")
        ]
        if urgent:
            alerts_file = ALERTS_DIR / f"alerts-{utc_now().strftime('%Y%m%d')}.json"
            ALERTS_DIR.mkdir(parents=True, exist_ok=True)
            existing = []
            if alerts_file.exists():
                try:
                    existing = json.loads(alerts_file.read_text())
                except Exception as read_err:
                    log.warning("Alert file corrupted (%s), starting fresh", read_err)
            existing.extend(urgent)
            safe_write_json(alerts_file, existing)
            state["stats"]["total_alerts"] = state["stats"].get("total_alerts", 0) + len(urgent)
    except Exception as e:
        log.error(f"Slack cycle failed: {e}")

    save_state_locked(state)
    elapsed = time.time() - cycle_start
    log.info(f"─── Slack cycle done | {elapsed:.1f}s ───")


def run_email_cycle():
    ""




    global _email_cycle_running
    if _email_cycle_running:
        log.debug("Email cycle: previous run still active, skipping")
        return
    t = _threading.Thread(target=_run_email_cycle_thread, daemon=True)
    t.start()


def _run_email_cycle_thread():
    ""
    global _email_cycle_running
    _email_cycle_running = True
    try:
        _run_email_cycle_inner()
    finally:
        _email_cycle_running = False


def _run_email_cycle_inner():
    ""


    state = load_state_locked()
    tier = get_tier()
    cycle_start = time.time()
    log.info(f"─── Email cycle start | Tier: {tier} ───")

    email_msgs = []
    try:
        email_msgs = check_email(state)
        for msg in email_msgs:
            classify_message(msg)
    except Exception as e:
        log.error(f"Email cycle failed: {e}")


    state["stats"]["total_checks"] = state["stats"].get("total_checks", 0) + 1
    state["stats"]["total_new_messages"] = state["stats"].get("total_new_messages", 0) + len(
        email_msgs
    )


    urgent = [m for m in email_msgs if m.get("urgency") in ("urgent", "important")]
    if urgent:
        alerts_file = ALERTS_DIR / f"alerts-{utc_now().strftime('%Y%m%d')}.json"
        ALERTS_DIR.mkdir(parents=True, exist_ok=True)
        existing = []
        if alerts_file.exists():
            try:
                existing = json.loads(alerts_file.read_text())
            except Exception as read_err:
                log.warning("Alert file corrupted (%s), starting fresh", read_err)
        existing.extend(urgent)
        safe_write_json(alerts_file, existing)
        state["stats"]["total_alerts"] = state["stats"].get("total_alerts", 0) + len(urgent)

    save_state_locked(state)
    elapsed = time.time() - cycle_start
    log.info(f"─── Email cycle done | {len(email_msgs)} msgs | {elapsed:.1f}s ───")


_calendar_cycle_running = False


def run_calendar_cycle():
    ""
    global _calendar_cycle_running
    if _calendar_cycle_running:
        log.debug("Calendar cycle: previous run still active, skipping")
        return
    _calendar_cycle_running = True
    try:
        _run_calendar_cycle_inner()
    finally:
        _calendar_cycle_running = False


def _run_calendar_cycle_inner():
    ""
    state = load_state_locked()
    log.info("─── Calendar cycle start ───")
    events = check_calendar(state, days_ahead=90)
    if events:

        cal_file = DATA_ROOT / "calendar" / "upcoming-events.json"
        safe_write_json(cal_file, events)
        log.info(f"Calendar: saved {len(events)} events")
    save_state_locked(state)





def show_status():
    ""
    state = load_state()
    tier = get_tier()

    log.info("=" * 60)
    log.info("  SBK Monitor Status")
    log.info("=" * 60)
    log.info("  Current tier: %s", tier)
    pri = SLACK_PRIORITY_INTERVALS[tier]
    log.info("  Slack IMMEDIATE:    %ds (%dmin)", pri["IMMEDIATE"], pri["IMMEDIATE"] // 60)
    log.info("  Slack HIGH:         %ds (%dmin)", pri["HIGH"], pri["HIGH"] // 60)
    log.info("  Slack LOW:          %ds (%dh)", pri["LOW"], pri["LOW"] // 3600)
    log.info("  Email intervals:    %d min", TIER_INTERVALS[tier][1])
    log.info("  Calendar intervals: %d min", TIER_INTERVALS[tier][2])
    log.info("")
    log.info("  Slack last check:   %s", state["slack"].get("last_check", "never"))
    tier_checks = state["slack"].get("tier_last_check", {})
    for p in ("IMMEDIATE", "HIGH", "LOW"):
        log.info("    %10s last: %s", p, tier_checks.get(p, "never"))
    log.info("  Email last check:   %s", state["email"].get("last_check", "never"))
    log.info("  Calendar last check: %s", state["calendar"].get("last_check", "never"))
    log.info("")

    ch_tiers = state["slack"].get("channel_tiers", {})
    if ch_tiers:
        counts = {"IMMEDIATE": 0, "HIGH": 0, "LOW": 0}
        for t in ch_tiers.values():
            counts[t] = counts.get(t, 0) + 1
        log.info(
            "  Channel tiers:      IMMEDIATE=%d, HIGH=%d, LOW=%d",
            counts["IMMEDIATE"],
            counts["HIGH"],
            counts["LOW"],
        )
    log.info("  Slack channels tracked: %d", len(state["slack"].get("channel_timestamps", {})))

    dm_cursor = state["slack"].get(_SLACK_DM_CURSOR_KEY, 0)
    log.info("  DM batch cursor:        %d (max %d/cycle)", dm_cursor, _SLACK_MAX_DM_PER_CYCLE)

    cb = state["slack"].get("circuit_breaker", {})
    cb_status = "TRIPPED" if cb.get("tripped") else "OK"
    cb_rl = cb.get("consecutive_rate_limited", 0)
    cb_clean = cb.get("clean_streak", 0)
    log.info(
        "  Circuit breaker:        %s (rl_streak=%d, clean=%d, trip@%d, reset@%d)",
        cb_status,
        cb_rl,
        cb_clean,
        _SLACK_CB_THRESHOLD,
        _SLACK_CB_RESET_AFTER,
    )
    if cb.get("tripped_at"):
        log.info("    Tripped at:           %s", cb["tripped_at"])
    log.info("  Email accounts:         %d", len(state["email"].get("account_timestamps", {})))
    log.info("")
    stats = state.get("stats", {})
    log.info("  Total cycles:       %d", stats.get("total_checks", 0))
    log.info("  Total messages:     %d", stats.get("total_new_messages", 0))
    log.info("  Total alerts:       %d", stats.get("total_alerts", 0))

    token = _get_slack_token()
    log.info("  Slack token:        %s", "OK" if token else "NOT AVAILABLE (Keychain sbk-slack/user-token or SLACK_USER_TOKEN)")


    if ACCOUNTS_FILE.exists():
        accounts = json.loads(ACCOUNTS_FILE.read_text())
        for acct in accounts:
            has_creds = _build_gmail_creds(acct) is not None
            log.info("  Gmail [%s]:    %s", acct, "OK" if has_creds else "NO CREDS")

    cal_label = calendar_account()
    if not cal_label:
        log.info("  Calendar:           NOT SET (calendar.account in sbk.config.json)")
    else:
        log.info(
            "  Calendar [%s]:  %s",
            cal_label,
            "OK" if _calendar_creds(cal_label) is not None else "NO LOGIN (ca-l0-download.py --account)",
        )

    log.info("  Modelli:            nessuno, il monitor classifica per parole chiave")
    log.info("  %s", ASCOLTATORI_SPENTI)
    log.info("=" * 60)





COMMITMENT_TOOL = _TOOLS_DIR / "monitoring" / "commitment-tracker.py"


def _carica_scadenze():
    ""

    if not COMMITMENT_TOOL.exists():
        log.info(
            "Impegni: lo strumento degli impegni non c'è (%s), il digest salta",
            COMMITMENT_TOOL.name,
        )
        return None
    try:
        import importlib.util

        spec = importlib.util.spec_from_file_location("commitment_tracker_monitor", COMMITMENT_TOOL)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:  # noqa: BLE001
        log.warning(
            "Impegni: lo strumento degli impegni non si carica (%s), il digest salta",
            type(e).__name__,
        )
        return None
    funzione = getattr(mod, "scadenze", None)
    if not callable(funzione):
        log.info("Impegni: lo strumento degli impegni non ha ancora scadenze(), il digest salta")
        return None
    return funzione


def _riga_impegno(voce: dict, parola: str) -> str:
    chi = voce.get("chi") or "?"
    a_chi = voce.get("a_chi")
    verso = f"{chi} verso {a_chi}" if a_chi else chi
    cosa = str(voce.get("cosa") or "")[:120]
    return f"  • {verso}, {cosa} ({parola} il {voce.get('scadenza')})"


def check_commitments():
    ""


    from monitoring.slack_alerter import alert_custom

    scadenze = _carica_scadenze()
    if scadenze is None:
        return

    try:
        voci = scadenze(1) or []
    except Exception as e:  # noqa: BLE001
        log.warning("Impegni: scadenze() ha dato un errore (%s), il digest salta", type(e).__name__)
        return

    oggi = datetime.now().date()
    upcoming = []
    overdue = []
    for v in voci:
        try:
            giorno = datetime.strptime(str(v.get("scadenza"))[:10], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            continue
        (overdue if giorno < oggi else upcoming).append(v)

    if not upcoming:
        return

    log.info("Commitments check: %d in scadenza, %d scaduti", len(upcoming), len(overdue))
    lines = [f":warning: *{len(upcoming)} impegni in scadenza entro domani*"]
    lines += [_riga_impegno(v, "scade") for v in upcoming[:5]]
    if len(upcoming) > 5:
        lines.append(f"  _e altri {len(upcoming) - 5}_")
    if overdue:
        lines.append(f":red_circle: *{len(overdue)} commitments already overdue*")
        lines += [_riga_impegno(v, "scaduto") for v in overdue[:5]]
        if len(overdue) > 5:
            lines.append(f"  _e altri {len(overdue) - 5}_")

    alert_custom(
        title="Impegni in scadenza",
        body="\n".join(lines),
        alert_key=f"commitment_digest:{oggi.strftime('%Y-%m-%d')}",
    )


def _carica_freschezza():
    ""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "xs_util_freshness", _CROSS_SOURCE_DIR / "xs-util-freshness.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_freshness():
    ""

    from monitoring.slack_alerter import alert_source_critico

    try:
        mod = _carica_freschezza()
        sources = mod.collect_sources()
    except Exception as e:
        log.warning("Freshness check failed: %s", e)
        return
    for src in sources:
        try:
            dt = src.get("l1") or src.get("l2")
            if mod.freshness_status(dt, src["freq_days"]) != "CRITICO":
                continue
            nome = src.get("source", "unknown")
            passato = mod.elapsed_str(dt)
            alert_source_critico(nome, mod.format_date(dt), passato)
            log.warning("Freshness CRITICO: %s (elapsed: %s)", nome, passato)
        except Exception as e:
            log.warning("Freshness check failed on %s: %s", src.get("source"), e)


def check_disk_usage():
    ""
    try:
        import shutil

        from monitoring.slack_alerter import alert_custom

        usage = shutil.disk_usage(str(DATA_ROOT))
        pct_used = (usage.used / usage.total) * 100
        free_gb = usage.free / (1024**3)

        if pct_used >= 95:
            alert_custom(
                title="Data disk almost full",
                body=f"The data disk is {pct_used:.1f}% full, {free_gb:.1f} GB left free.",
                alert_key=f"disk_critico:{datetime.now(UTC).strftime('%Y-%m-%d')}",
            )
            log.critical("Disk usage CRITICO: %.1f%% used (%.1f GB free)", pct_used, free_gb)
        elif pct_used >= 90:
            log.warning("Disk usage WARNING: %.1f%% used (%.1f GB free)", pct_used, free_gb)
        else:
            log.debug("Disk usage OK: %.1f%% used (%.1f GB free)", pct_used, free_gb)
    except Exception as e:
        log.warning("Disk usage check failed: %s", e)


def check_vector_index_health():
    ""



    try:
        checkpoint = DATA_ROOT / "l3" / "vectordb" / "index-checkpoint.json"
        if not checkpoint.exists():
            log.warning("Vector index checkpoint not found")
            return
        data = json.loads(checkpoint.read_text())
        fonti = [v for v in data.values() if isinstance(v, dict)] if isinstance(data, dict) else []
        total_chunks = sum(int(v.get("count") or 0) for v in fonti)
        istanti = []
        for v in fonti:
            try:
                t = datetime.fromisoformat(str(v.get("timestamp")))
            except (ValueError, TypeError):
                continue
            istanti.append(t if t.tzinfo else t.replace(tzinfo=UTC))
        if not istanti:
            log.warning(
                "Vector index: no source with the date in the checkpoint (%d chunks)", total_chunks
            )
            return
        age_h = (datetime.now(UTC) - max(istanti)).total_seconds() / 3600
        if age_h > 72:
            log.warning(
                "Vector index stale: %.0fh since last update (%d chunks)", age_h, total_chunks
            )
        else:
            log.debug("Vector index OK: %.0fh old, %d chunks", age_h, total_chunks)
    except Exception as e:
        log.debug("Vector index health check skipped: %s", e)


def run_daemon():
    ""

    log.info("SBK Monitor starting...")
    log.info(ASCOLTATORI_SPENTI)


    _run_slack_cycle_inner()
    _run_email_cycle_inner()

    last_tier = None

    while True:
        tier = get_tier()


        if tier != last_tier:
            schedule.clear()

            _tier_cfg = _load_tier_config()
            _slack_pri_cfg = _load_slack_priority_config()
            slack_min, email_min, cal_min = _tier_cfg[tier]


            schedule.every(30).seconds.do(run_slack_cycle)
            pri = _slack_pri_cfg[tier]
            log.info(
                f"Slack: priority polling [threaded] "
                f"(IMMEDIATE={pri['IMMEDIATE']}s, "
                f"HIGH={pri['HIGH']}s, "
                f"LOW={pri['LOW']}s, "
                f"batch={_SLACK_MAX_DM_PER_CYCLE})"
            )


            schedule.every(email_min).minutes.do(run_email_cycle)
            log.info(f"Email: polling every {email_min}m")


            if cal_min > 0:
                schedule.every(cal_min).minutes.do(run_calendar_cycle)


            if cal_min > 0:
                schedule.every(cal_min).minutes.do(lambda: check_attio(load_state_locked()))


            schedule.every(6).hours.do(lambda: reclassify_channel_tiers(load_state_locked()))


            schedule.every(6).hours.do(check_commitments)


            from monitoring.slack_alerter import flush_digest

            schedule.every(4).hours.do(flush_digest)


            schedule.every(2).hours.do(check_api_anomalies)


            schedule.every(6).hours.do(check_freshness)


            schedule.every(2).hours.do(check_disk_usage)


            schedule.every(12).hours.do(check_vector_index_health)

            log.info(
                f"Schedule reconfigured for {tier}: "
                f"slack={slack_min}m [threaded], email={email_min}m, "
                f"cal={cal_min}m, attio={cal_min}m, "
                f"commitments=6h, anomalies=2h, digest=4h"
            )
            last_tier = tier

        schedule.run_pending()
        time.sleep(30)





def _show_api_stats():
    ""
    from monitoring.api_ledger import get_stats

    stats = get_stats(hours=1)
    by_svc = stats["by_service"]

    log.info("=== SBK API Calls (last 1h) ===")
    log.info(
        "%s %s %s %s %s",
        f"{'Service':<15}",
        f"{'READ':>6}",
        f"{'WRITE':>7}",
        f"{'Errors':>8}",
        f"{'Rate-Ltd':>10}",
    )
    log.info("-" * 50)

    total_r, total_w, total_e, total_rl = 0, 0, 0, 0
    for svc in sorted(by_svc):
        b = by_svc[svc]
        r, w, e, rl = b["READ"], b["WRITE"], b["errors"], b["rate_limited"]
        log.info("%s %6d %7d %8d %10d", f"{svc:<15}", r, w, e, rl)
        total_r += r
        total_w += w
        total_e += e
        total_rl += rl

    log.info("-" * 50)
    log.info("%s %6d %7d %8d %10d", f"{'TOTAL':<15}", total_r, total_w, total_e, total_rl)

    writes = stats["recent_writes"]
    if writes:
        log.info("Recent WRITE calls (%d):", len(writes))
        for entry in writes[-10:]:
            ts = entry.get("ts", "?")[11:16]
            svc = entry.get("service", "?")
            method = entry.get("method", "?")
            st = entry.get("status", "?")
            caller = entry.get("caller", "?")
            log.info("  %s  %s  %s  %s  (%s)", ts, svc, method, st, caller)

    errors = stats["recent_errors"]
    if errors:
        log.info("Recent errors (%d):", len(errors))
        for entry in errors[-10:]:
            ts = entry.get("ts", "?")[11:16]
            svc = entry.get("service", "?")
            method = entry.get("method", "?")
            st = entry.get("status", "?")
            detail = entry.get("detail", "")
            log.info("  %s  %s  %s  %s  %s", ts, svc, method, st, detail[:80])

    if not by_svc:
        log.info("No API calls recorded in the last hour.")


def check_api_anomalies():
    ""






    from monitoring.api_ledger import get_stats
    from monitoring.slack_alerter import alert_custom

    stats = get_stats(hours=1)
    by_svc = stats["by_service"]

    now_day = datetime.now(UTC).strftime("%Y-%m-%d")

    total_writes = sum(b["WRITE"] for b in by_svc.values())
    total_errors = sum(b["errors"] for b in by_svc.values())
    total_rate_limited = sum(b["rate_limited"] for b in by_svc.values())

    if total_writes > 50:
        alert_custom(
            title="API WRITE Flood",
            body=f"{total_writes} WRITE calls in the last hour. Check api-call-ledger for details.",
            alert_key=f"api_anomaly:write_flood:{now_day}",
        )

    if total_errors > 20:
        svc_errors = ", ".join(f"{s}={b['errors']}" for s, b in by_svc.items() if b["errors"])
        alert_custom(
            title="API Error Spike",
            body=f"{total_errors} API errors in the last hour ({svc_errors}).",
            alert_key=f"api_anomaly:error_spike:{now_day}",
        )

    if total_rate_limited > 10:
        svc_rl = ", ".join(
            f"{s}={b['rate_limited']}" for s, b in by_svc.items() if b["rate_limited"]
        )
        alert_custom(
            title="API Rate Limiting",
            body=f"Rate limiting active: {total_rate_limited} calls in the last hour ({svc_rl}).",
            alert_key=f"api_anomaly:rate_limit:{now_day}",
        )





def main():
    parser = argparse.ArgumentParser(description="SBK Live Monitor")
    parser.add_argument(
        "--once",
        choices=[
            "slack",
            "email",
            "calendar",
            "attio",
            "commitments",
            "all",
        ],
        help="Run a single check and exit",
    )
    parser.add_argument("--status", action="store_true", help="Show sync state")
    parser.add_argument("--api-stats", action="store_true", help="Show API call stats (last 1h)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Debug logging")
    parser.add_argument(
        "--with-model",
        action="store_true",
        help=(
            "Kept so existing commands keep working: the monitor no longer runs any job that "
            "sends your data to a model. Same as SBK_MONITOR_MODEL=1 in .env."
        ),
    )
    args = parser.parse_args()

    if args.with_model:
        os.environ[MODEL_CONSENT_ENV] = "1"

    setup_logging(args.verbose)
    carica_ambiente()

    if args.api_stats:
        _show_api_stats()
        return

    if args.status:
        show_status()
        return

    if args.once:
        if args.once == "slack":
            _run_slack_cycle_inner()
        elif args.once == "email":
            _run_email_cycle_inner()
        elif args.once == "calendar":
            run_calendar_cycle()
        elif args.once == "attio":
            check_attio(load_state_locked())
        elif args.once == "commitments":
            check_commitments()
        elif args.once == "all":
            run_cycle(sources=["slack", "email"])
            run_calendar_cycle()
        return


    import signal

    def _sigterm_handler(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _sigterm_handler)

    try:
        run_daemon()
    except (KeyboardInterrupt, SystemExit):
        log.info("Monitor stopped (signal or user)")


if __name__ == "__main__":
    main()

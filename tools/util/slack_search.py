#!/usr/bin/env python3
"""Search your Slack workspace with your user token (read only, scope search:read)."""







from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))


def get_token() -> str:
    """Your user token (xoxp-): Keychain sbk-slack/user-token, then SLACK_USER_TOKEN."""
    from dotenv import load_dotenv
    from secrets_adapter import get_secret

    load_dotenv(_TOOLS_DIR.parent / ".env", override=True)
    token = get_secret("sbk-slack", "user-token") or ""
    if not token.startswith("xoxp-"):
        token = os.environ.get("SBK_SLACK_USER_TOKEN") or os.environ.get("SLACK_USER_TOKEN") or ""
    if not token.startswith("xoxp-"):
        raise SystemExit(
            "No Slack user token (xoxp-) found: Keychain sbk-slack/user-token or SLACK_USER_TOKEN in .env."
        )
    return token


def _chiama(metodo: str, token: str, **params) -> dict:
    qs = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    req = urllib.request.Request(
        f"https://slack.com/api/{metodo}?{qs}",
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
        return json.load(resp)


def workspace(token: str) -> list[tuple[str, str]]:
    ""
    out, cursore = [], ""
    while True:
        d = _chiama("auth.teams.list", token, limit=100, cursor=cursore)
        if not d.get("ok"):
            raise SystemExit(f"auth.teams.list: {d.get('error')}")
        out += [(t["id"], t.get("name", t["id"])) for t in d.get("teams", [])]
        cursore = (d.get("response_metadata") or {}).get("next_cursor") or ""
        if not cursore:
            return out


def search(query: str, count: int, team_id: str, token: str | None = None) -> dict:
    return _chiama(
        "search.messages",
        token or get_token(),
        query=query,
        count=count,
        team_id=team_id,
        sort="timestamp",
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("query", help="Slack query (supports from:@user, in:#channel, after:YYYY-MM-DD)")
    ap.add_argument("--count", type=int, default=20, help="risultati per workspace (max 100)")
    ap.add_argument(
        "--team-id", default="tutti", help="a workspace of the Grid; without it, all the ones reached"
    )
    ap.add_argument("--after", help="shortcut for after:YYYY-MM-DD")
    ap.add_argument(
        "--json", action="store_true", help="raw JSON output, one entry per workspace"
    )
    args = ap.parse_args()

    query = f"{args.query} after:{args.after}" if args.after else args.query
    token = get_token()
    tutti = workspace(token)
    elenco = tutti if args.team_id == "tutti" else [(args.team_id, args.team_id)]

    grezzo, errori, totale, mostrati, visti = {}, [], 0, 0, set()
    for tid, ws in elenco:
        data = search(query, args.count, tid, token)
        grezzo[ws] = data
        if not data.get("ok"):
            errori.append(f"{ws} ({data.get('error')})")
            continue
        totale += data.get("messages", {}).get("total", 0)
        for m in data.get("messages", {}).get("matches", []):
            chiave = ((m.get("channel") or {}).get("id"), m.get("ts"))
            if args.json or chiave in visti:
                continue
            visti.add(chiave)
            mostrati += 1
            chan = m.get("channel", {}).get("name", "?")
            user = m.get("username") or m.get("user") or "?"
            text = " ".join((m.get("text") or "").split())
            print(f"[{m.get('ts')}] {ws} #{chan} <{user}>")
            print(f"  {text[:400]}")
            if m.get("permalink"):
                print(f"  {m['permalink']}")
            print()

    if args.json:
        print(json.dumps(grezzo, indent=2, ensure_ascii=False))
    riga = (
        f"cercato in {len(elenco) - len(errori)} workspace su {len(tutti)} · {totale} risultati, "
        f"mostrati {mostrati}"
    )
    if errori:
        riga += " · NOT searched in " + ", ".join(errori)
    if totale > mostrati and not args.json:
        riga += " · there are more (raise --count)"
    print(riga, file=sys.stderr if args.json else sys.stdout)
    if not args.json:
        print(
            "channels shared with other companies come in only with in:#channel; a zero here does not prove an absence"
        )
    return 1 if errori else 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Reads Slack with your user token, read-only: the channels you are in (canali), a channel's history (storia), a
thread (thread) and a user's profile (utente).
"""












from __future__ import annotations

import argparse
import atexit
import http.client
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.append(str(Path(__file__).resolve().parents[1]))
import dati_propri  # noqa: E402
import titolare  # noqa: E402

import slack_auth  # noqa: E402



_TEAM_PRINCIPALE = dati_propri.carica("slack_read", "TEAM_ID", "")

_TITOLARE = "the owner"
_TITOLARE_MAIUSCOLO = "THE OWNER"


_DOVE_DEL_FUSO: dict[str, str] = {}
METODI_LETTURA = {
    "auth.test",
    "auth.teams.list",
    "conversations.list",
    "users.conversations",
    "conversations.history",
    "conversations.replies",
    "conversations.info",
    "search.messages",
    "users.info",
    "users.list",
}
TIPI = "public_channel,private_channel,mpim,im"

_CACHE_UTENTI: dict[str, str] = {}


_WORKSPACE_TOCCATI: set[str] = set()
_ELENCHI_O_RICERCHE = 0
_CHIAMATE = 0
_FALLITE: list[tuple[str, str, str]] = []
_RICEVUTA_STAMPATA = False
_AVVISATO_TEAM_ID = False


def __getattr__(nome: str):
    ""
    global _AVVISATO_TEAM_ID
    if nome == "TEAM_ID":
        if not _AVVISATO_TEAM_ID:
            _AVVISATO_TEAM_ID = True
            print(
                "slack_read: TEAM_ID is ONE workspace of the Grid. To read everything use conversazioni_di_owner() "
                "or the leggi-tutto command.",
                file=sys.stderr,
            )
        return _TEAM_PRINCIPALE
    raise AttributeError(nome)


class Ricevuta:
    ""



    def __init__(self, fonte: str, da: float, fino: float, fuso: str, unita: str = "workspace"):
        self.fonte, self.da, self.fino, self.fuso, self.unita = fonte, da, fino, fuso, unita
        self.attese: list[str] = []
        self.lette: list[str] = []
        self.non_lette: dict[str, str] = {}
        self.elenco_di_ripiego = False
        self.conversazioni = 0
        self.con_novita = 0
        self.messaggi = 0
        self.thread_riaperti = 0
        self.thread_radice_vecchia = 0
        self.nascosti_dal_filtro = 0
        self.tag_a_owner = (
            0
        )
        self.obbligatori: dict[str, bool] = {}
        self.non_coperto: list[str] = []
        self.chiamate = 0
        self.secondi = 0.0

    def codice(self) -> int:
        if any(not v for v in self.obbligatori.values()):
            return 3
        if self.non_lette or self.elenco_di_ripiego:
            return 2
        return 0

    def esito(self) -> str:
        return {
            0: "COMPLETA",
            2: "INCOMPLETA",
            3: "INCOMPLETE, THE WORK PLACE WAS NOT READ",
        }[self.codice()]

    def _ora(self, t: float) -> str:
        return datetime.fromtimestamp(t, ZoneInfo(self.fuso)).strftime("%d/%m %H:%M")

    def righe(self) -> list[str]:
        r = [
            "",
            f"COVERAGE RECEIPT · {self.fonte} · from {self._ora(self.da)} to {self._ora(self.fino)} ({self.fuso})",
            f"esito {self.esito()}",
            f"{self.unita} read {len(self.lette)} of {len(self.attese)}"
            + (" · fallback list, not asked of the source" if self.elenco_di_ripiego else ""),
            f"conversations read {self.conversazioni}, with news {self.con_novita}, "
            f"messaggi nuovi {self.messaggi}",
            f"threads reopened for new replies {self.thread_riaperti}, of which with the root older than "
            f"the window {self.thread_radice_vecchia}",
            f"messaggi che taggano {_TITOLARE} {self.tag_a_owner} (segnati @TE, si riportano tutti anche se parlano d'altro)",
            f"chiamate {self.chiamate} in {self.secondi:.0f} secondi",
        ]
        if self.nascosti_dal_filtro:
            r.append(
                f"hidden by the filter {self.nascosti_dal_filtro} messages (shown without --persone)"
            )
        for nome, letto in self.obbligatori.items():
            r.append(f"posto del lavoro {nome} · {'LETTO' if letto else 'NON LETTO'}")
        if self.non_lette:
            r.append(f"not read ({len(self.non_lette)})")
            r += [f"  - {k} · {v}" for k, v in sorted(self.non_lette.items())]
        if self.non_coperto:
            r.append("not covered by construction")
            r += [f"  - {x}" for x in self.non_coperto]
        return r

    def righe_per_owner(self) -> list[str]:
        ""

        dove = _DOVE_DEL_FUSO.get(self.fuso, self.fuso)
        lavoro = ", ".join(
            f"{n} {'dentro' if ok else 'NON dentro'}" for n, ok in self.obbligatori.items()
        )
        letto = (
            f"Read {self.fonte} from {self._ora(self.da)[6:]} on {self._ora(self.da)[:5]} to "
            f"{self._ora(self.fino)[6:]} ({dove}), {len(self.lette)} {self.unita} su {len(self.attese)}, "
            f"{self.conversazioni} conversazioni"
            + (f", {lavoro}" if lavoro else "")
            + f", {self.thread_riaperti} old threads with new replies."
        )
        if self.non_lette or self.elenco_di_ripiego:
            voci = [f"{k} ({v})" for k, v in sorted(self.non_lette.items())]
            if self.elenco_di_ripiego:
                voci.append("the list of workspaces was not asked of Slack")
            resto = f" e altre {len(voci) - 4}" if len(voci) > 4 else ""
            non_letto = "Not read " + "; ".join(voci[:4]) + resto + "."
        else:
            non_letto = f"Nothing read among the conversations where {_TITOLARE} is a member."
        return [letto, non_letto]

    def stampa(self, out=None) -> None:
        out = out or sys.stdout
        print("\n".join(self.righe()), file=out)
        print(
            f"\nPASTE INTO THE REPLY TO {_TITOLARE_MAIUSCOLO}\n"
            + "\n".join(self.righe_per_owner()),
            file=out,
        )

    def salva(self, percorso: Path) -> None:
        dati = dict(vars(self)) | {"esito": self.esito(), "codice": self.codice()}
        percorso.write_text(json.dumps(dati, ensure_ascii=False, indent=1))


def token() -> str:
    """Your user token: Keychain sbk-slack/user-token, then SLACK_USER_TOKEN."""
    t = slack_auth.user_token()
    if not t:
        raise SystemExit(slack_auth.USER_TOKEN_HELP)
    return t


def api(metodo: str, _conta: bool = True, **params) -> dict:
    ""

    global _ELENCHI_O_RICERCHE, _CHIAMATE
    if metodo not in METODI_LETTURA:
        raise SystemExit(f"method not allowed (read only): {metodo}")
    if metodo in ("conversations.list", "users.conversations", "search.messages"):
        _ELENCHI_O_RICERCHE += 1
        if params.get("team_id"):
            _WORKSPACE_TOCCATI.add(params["team_id"])
    qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    req = urllib.request.Request(
        f"https://slack.com/api/{metodo}?{qs}",
        headers={"Authorization": f"Bearer {token()}"},
    )
    errore = "ratelimited"
    for tentativo in range(6):
        _CHIAMATE += 1
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:


            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After") or 5) + 1)
                continue
            errore = f"http {e.code}"
            break
        except (
            urllib.error.URLError,
            TimeoutError,
            ValueError,
            http.client.HTTPException,
            ConnectionError,
        ) as e:


            errore = f"rete: {e}"
            time.sleep(3 * (tentativo + 1))
            continue
        if data.get("ok"):
            return data
        errore = data.get("error") or "?"
        if errore == "ratelimited":
            time.sleep(3 * (tentativo + 1))
            continue
        break
    if _conta:
        _FALLITE.append((metodo, str(params.get("channel") or params.get("team_id") or ""), errore))
    raise SystemExit(f"{metodo}: {errore}")


def _pagine(metodo: str, chiave: str, _conta: bool = True, **params):
    ""
    cursore = None
    while True:
        d = api(metodo, _conta, cursor=cursore, **params)
        yield from d.get(chiave, [])
        cursore = (d.get("response_metadata") or {}).get("next_cursor")
        if not cursore:
            return


def workspace(_conta: bool = True) -> list[tuple[str, str]]:
    ""

    return [
        (t["id"], t.get("name", t["id"]))
        for t in _pagine("auth.teams.list", "teams", _conta, limit=100)
    ]




def conversazioni_di_owner(
    elenco: list[tuple[str, str]] | None = None,
) -> tuple[dict[str, dict], list[str], dict[str, str]]:
    ""


    elenco = workspace() if elenco is None else elenco
    conv: dict[str, dict] = {}
    letti: list[str] = []
    errori: dict[str, str] = {}
    for tid, nome in elenco:
        try:
            for c in _pagine(
                "users.conversations",
                "channels",
                types=TIPI,
                limit=200,
                exclude_archived="true",
                team_id=tid,
            ):
                c.setdefault("_workspace", nome)
                conv.setdefault(c["id"], c)
            letti.append(nome)
        except SystemExit as e:
            errori[nome] = str(e)
    return conv, letti, errori


@atexit.register
def _avviso_uscita() -> None:
    ""


    if _RICEVUTA_STAMPATA or (not _ELENCHI_O_RICERCHE and not _FALLITE):
        return
    righe = []
    try:
        if _ELENCHI_O_RICERCHE:
            tutti = {t for t, _ in workspace(False)}
            if tutti and not tutti <= _WORKSPACE_TOCCATI:
                righe.append(
                    f"LETTURA PARZIALE · elenchi e ricerche su {len(tutti & _WORKSPACE_TOCCATI)} workspace "
                    f"of {len(tutti)}: what is in the others was not looked at"
                )

    except (SystemExit, Exception):  # noqa: BLE001
        righe.append(
            "UNVERIFIED READING · I could not ask Slack how many workspaces there are"
        )
    if _FALLITE:
        righe.append(
            f"CHIAMATE FALLITE {len(_FALLITE)} · "
            + ", ".join(f"{m} {o} ({e})" for m, o, e in _FALLITE[:10])
            + (" e altre" if len(_FALLITE) > 10 else "")
        )
    if righe:
        print("\nslack_read · minimal receipt of this process\n  " + "\n  ".join(righe))


def nome_utente(uid: str) -> str:
    if not uid:
        return ""
    if uid not in _CACHE_UTENTI:
        try:
            u = api("users.info", False, user=uid)["user"]
            p = u.get("profile", {})
            _CACHE_UTENTI[uid] = p.get("display_name") or p.get("real_name") or u.get("name") or uid
        except SystemExit:
            _CACHE_UTENTI[uid] = uid
    return _CACHE_UTENTI[uid]


def quando(ts: str) -> str:

    return datetime.fromtimestamp(float(ts), tz=timezone.utc)  # noqa: UP017


def stampa_messaggi(msgs: list[dict], canale: str) -> None:
    for m in sorted(msgs, key=lambda x: float(x.get("ts", 0))):
        autore = nome_utente(m.get("user") or m.get("bot_id", ""))
        testo = (m.get("text") or "").replace("\n", "\n      ")
        extra = ""
        if m.get("reply_count"):
            extra = f"  [thread: {m['reply_count']} replies, ts={m['ts']}]"
        for f in m.get("files", []) or []:
            extra += (
                f"\n      [file] {f.get('name')} ({f.get('filetype')}) {f.get('permalink', '')}"
            )
        for a in m.get("attachments", []) or []:
            if a.get("title") or a.get("text"):
                extra += f"\n      [attachment] {a.get('title', '')} — {(a.get('text') or '')[:300]}"
        print(f"\n[{quando(m['ts'])}] {autore}{extra}\n      {testo}")


def _nome_conv(c: dict) -> str:
    if c.get("is_im"):
        return f"DM with {nome_utente(c.get('user', ''))}"
    if c.get("is_mpim"):
        return f"gruppo {c.get('name') or c['id']}"
    return f"#{c.get('name') or c['id']}"


def _ora(testo: str, fuso: str) -> float:
    ""
    tz = ZoneInfo(fuso)
    oggi = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    if testo == "oggi":
        return oggi.timestamp()
    if testo == "ieri":
        return (oggi - timedelta(days=1)).timestamp()
    forma = "%Y-%m-%d %H:%M" if " " in testo else "%Y-%m-%d"
    return datetime.strptime(testo, forma).replace(tzinfo=tz).timestamp()


def leggi_tutto(
    da: float,
    fuso: str,
    lavoro: list[str],
    finestra_giorni: int = 30,
    persone: set[str] | None = None,
    json_out: Path | None = None,
) -> int:
    ""







    global _RICEVUTA_STAMPATA
    partenza, chiamate_prima = time.time(), _CHIAMATE
    tz = ZoneInfo(fuso)
    io = api("auth.test").get("user_id", "")
    ric = Ricevuta(fonte="Slack", da=da, fino=time.time(), fuso=fuso)
    try:
        raggiunti = workspace()
    except SystemExit:
        noti = dati_propri.carica("sl-l0-download", "KNOWN_WORKSPACES", [])
        raggiunti = [(x[0], x[1]) for x in noti]
        ric.elenco_di_ripiego = True
    # Only the workspaces your token already reaches (auth.teams.list): the organization-level list is not read.
    org: dict[str, str] = {}
    tutti = dict(org) | dict(raggiunti)
    ric.attese = sorted(tutti.values())
    for tid, nome in org.items():
        if tid not in dict(raggiunti):
            ric.non_lette[f"workspace {nome}"] = (
                f"{_TITOLARE} is not in this workspace, the token cannot see it"
            )

    conv, ric.lette, errori = conversazioni_di_owner(raggiunti)
    for nome, errore in errori.items():
        ric.non_lette[f"workspace {nome}"] = errore
    print(
        f"workspace {len(ric.lette)} su {len(ric.attese)}, conversazioni {len(conv)}",
        file=sys.stderr,
    )


    voci_lavoro = [v.lstrip("#") for v in lavoro if v != "nessuno"]
    del_lavoro = {
        cid for cid, c in conv.items() if cid in voci_lavoro or c.get("name") in voci_lavoro
    }
    ordine = sorted(conv, key=lambda cid: (cid not in del_lavoro, cid))

    inizio = da - finestra_giorni * 86400
    letti: dict[str, tuple[dict, list[dict], list[dict], list[tuple[dict, list[dict]]]]] = {}
    for n, cid in enumerate(ordine, 1):
        c = conv[cid]
        try:
            storia = list(
                _pagine(
                    "conversations.history",
                    "messages",
                    channel=cid,
                    oldest=f"{inizio:.6f}",
                    limit=200,
                )
            )
        except SystemExit as e:
            ric.non_lette[f"{_nome_conv(c)} ({cid})"] = str(e)
            continue
        nuovi = [m for m in storia if float(m["ts"]) >= da]
        modificati = [
            m
            for m in storia
            if float(m["ts"]) < da and float((m.get("edited") or {}).get("ts") or 0) >= da
        ]
        thread = []
        for radice in (m for m in storia if float(m.get("latest_reply") or 0) >= da):
            try:
                risposte = _pagine(
                    "conversations.replies", "messages", channel=cid, ts=radice["ts"], limit=200
                )
                thread.append(
                    (
                        radice,
                        [r for r in risposte if r["ts"] != radice["ts"] and float(r["ts"]) >= da],
                    )
                )
            except SystemExit as e:
                ric.non_lette[f"{_nome_conv(c)} thread {radice['ts']}"] = str(e)
        letti[cid] = (c, nuovi, modificati, thread)
        if n % 50 == 0:
            print(f"lette {n} conversazioni su {len(ordine)}", file=sys.stderr)
    ric.conversazioni = len(letti)


    giorno = datetime.fromtimestamp(da - 86400, tz).strftime(
        "%Y-%m-%d"
    )
    vecchi: dict[str, set[str]] = {}
    for tid, nome in raggiunti:
        if nome not in ric.lette:
            continue
        pagina = 1
        while True:
            try:
                r = api(
                    "search.messages",
                    query=f"is:thread after:{giorno}",
                    count=100,
                    page=pagina,
                    sort="timestamp",
                    team_id=tid,
                )
            except SystemExit as e:
                ric.non_lette[f"search of the old threads in {nome}"] = str(e)
                break
            for x in r.get("messages", {}).get("matches", []):
                canale = (x.get("channel") or {}).get("id")
                q = urllib.parse.parse_qs(urllib.parse.urlparse(x.get("permalink", "")).query)
                rad = (q.get("thread_ts") or [""])[0]
                if canale in letti and rad and float(rad) < inizio and float(x["ts"]) >= da:
                    vecchi.setdefault(canale, set()).add(rad)
            if pagina >= int(r.get("messages", {}).get("paging", {}).get("pages") or 1):
                break
            pagina += 1
    for cid, radici in vecchi.items():
        c, nuovi, modificati, thread = letti[cid]
        for rad in sorted(radici):
            try:
                tutte = list(
                    _pagine("conversations.replies", "messages", channel=cid, ts=rad, limit=200)
                )
            except SystemExit as e:
                ric.non_lette[f"{_nome_conv(c)} thread {rad}"] = str(e)
                continue
            testa = next((m for m in tutte if m["ts"] == rad), {"ts": rad, "text": ""})
            thread.append((testa, [m for m in tutte if m["ts"] != rad and float(m["ts"]) >= da]))
            ric.thread_radice_vecchia += 1

    connect = sorted(_nome_conv(c) for c in conv.values() if c.get("is_ext_shared"))
    if connect:
        ric.non_coperto.append(
            f"{len(connect)} channels shared with other companies · new replies to threads opened more than "
            f"{finestra_giorni} days ago (the search without in: does not return them): {', '.join(connect[:8])}"
            + (f" e altri {len(connect) - 8}" if len(connect) > 8 else "")
        )
    mezzanotte = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    if da > mezzanotte:
        ric.non_coperto.append(
            f"what was written today before {datetime.fromtimestamp(da, tz).strftime('%H:%M')}: the window "
            "starts after the beginning of the day"
        )
    ric.non_coperto += [
        f"channels where {_TITOLARE} is not a member",
        "reactions added after the start time to old messages",
        "comments inside canvases and lists, huddle notes, deleted messages",
    ]


    if not voci_lavoro:
        ric.non_lette["posto del lavoro"] = (
            "non indicato (--lavoro nessuno): la prova che è dentro non è stata fatta"
        )
    for voce in lavoro:
        if voce == "nessuno":
            continue
        v = voce.lstrip("#")
        ids = [cid for cid, c in conv.items() if v in (cid, c.get("name"))]
        ric.obbligatori[voce] = bool(ids) and all(i in letti for i in ids)
        if not ids:
            try:
                info = api("conversations.info", False, channel=v)["channel"]
                ric.non_lette[voce] = (
                    f"exists but is not among the conversations read (is_member {info.get('is_member')})"
                )
            except SystemExit as e:
                ric.non_lette[voce] = f"not found among the conversations of {_TITOLARE} ({e})"


    def riga(m: dict, rientro: str = "") -> str:
        testo = m.get("text") or " / ".join(
            (a.get("text") or a.get("fallback") or "") for a in m.get("attachments") or []
        )
        file = [f.get("name") for f in m.get("files") or []]
        segno = " @TE" if io and f"<@{io}>" in (m.get("text") or "") else ""
        ora = datetime.fromtimestamp(float(m["ts"]), tz).strftime("%d/%m %H:%M")
        chi = nome_utente(m.get("user") or m.get("bot_id", ""))
        return f"{rientro}[{ora}]{segno} {chi}: {testo}" + (f"  FILE {file}" if file else "")

    def tenere(m: dict) -> bool:
        return not persone or m.get("user") in persone

    contati: set[tuple[str, str]] = set()
    for cid in sorted(letti, key=lambda k: (k not in del_lavoro, _nome_conv(letti[k][0]))):
        c, nuovi, modificati, thread = letti[cid]
        tutti_i_nuovi = nuovi + modificati + [r for _, rr in thread for r in rr]
        if not tutti_i_nuovi:
            continue
        ric.con_novita += 1
        contati |= {(cid, m["ts"]) for m in nuovi} | {
            (cid, r["ts"]) for _, rr in thread for r in rr
        }
        ric.thread_riaperti += sum(1 for _, rr in thread if rr)
        ric.nascosti_dal_filtro += sum(1 for m in tutti_i_nuovi if not tenere(m))
        ric.tag_a_owner += sum(1 for m in tutti_i_nuovi if io and f"<@{io}>" in (m.get("text") or ""))
        print(f"\n== {_nome_conv(c)} ({cid}) · {c.get('_workspace', '')} ==")
        for m in sorted(nuovi, key=lambda m: float(m["ts"])):
            if tenere(m):
                print(riga(m))
        for m in modificati:
            if tenere(m):
                print(riga(m) + "  (EDITED after the start time)")
        for testa, rr in thread:
            rr = [r for r in rr if tenere(r)]
            if rr:
                apertura = datetime.fromtimestamp(float(testa["ts"]), tz).strftime("%d/%m")
                print(f"  thread of {apertura} «{(testa.get('text') or '')[:80]}»")
                for r in sorted(rr, key=lambda m: float(m["ts"])):
                    print(riga(r, "    "))
    ric.messaggi = len(contati)
    ric.fino = time.time()
    ric.chiamate, ric.secondi = _CHIAMATE - chiamate_prima, time.time() - partenza
    ric.stampa()
    _RICEVUTA_STAMPATA = True
    if json_out:
        ric.salva(json_out)
    return ric.codice()


def main() -> None:
    ap = argparse.ArgumentParser(description="Slack reading (read-only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    lt = sub.add_parser(
        "leggi-tutto", help="everything from a given time, in every workspace, with the coverage receipt"
    )
    lt.add_argument("--da", required=True, help='"oggi", "ieri", "AAAA-MM-GG" or "AAAA-MM-GG HH:MM"')
    lt.add_argument(
        "--fuso",
        default=titolare.fuso() or "UTC",
        help=f"the time zone of {_TITOLARE}, never the one of the machine",
    )
    lt.add_argument(
        "--lavoro",
        action="append",
        required=True,
        help='work channel (name or id), repeatable; "nessuno" if there isn\'t one, and the receipt says so',
    )
    lt.add_argument("--finestra-giorni", type=int, default=30)
    lt.add_argument(
        "--persone",
        default="",
        help="user ids separated by commas: filters the printout, not the reading",
    )
    lt.add_argument("--json", type=Path, default=None, help="where to save the receipt in JSON")
    c = sub.add_parser("canali")
    c.add_argument("--filtro", default="")
    c.add_argument("--tipi", default=TIPI)
    h = sub.add_parser("storia")
    h.add_argument("canale")
    h.add_argument("--n", type=int, default=100)
    h.add_argument("--oldest", default=None)
    t = sub.add_parser("thread")
    t.add_argument("canale")
    t.add_argument("ts")
    u = sub.add_parser("utente")
    u.add_argument("uid")
    args = ap.parse_args()

    if args.cmd == "leggi-tutto":
        sys.exit(
            leggi_tutto(
                _ora(args.da, args.fuso),
                args.fuso,
                args.lavoro,
                args.finestra_giorni,
                set(filter(None, args.persone.split(","))),
                args.json,
            )
        )
    elif args.cmd == "canali":
        trovati, visti = 0, set()
        elenco = workspace()
        for tid, ws in elenco:
            for ch in _pagine(
                "conversations.list",
                "channels",
                types=args.tipi,
                limit=1000,
                exclude_archived="true",
                team_id=tid,
            ):
                if ch["id"] in visti:
                    continue
                visti.add(ch["id"])
                nome = ch.get("name") or ""
                if ch.get("is_im"):
                    nome = f"DM with {nome_utente(ch.get('user', ''))}"
                if args.filtro.lower() in nome.lower():
                    print(f"{ch['id']:<13} {ws:<24} {nome}")
                    trovati += 1
        print(f"\n({trovati} matches in {len(elenco)} workspace)", file=sys.stderr)
    elif args.cmd == "storia":
        msgs, cursore, troncata = [], None, False
        while True:
            d = api(
                "conversations.history",
                channel=args.canale,
                limit=min(args.n, 200),
                oldest=args.oldest,
                cursor=cursore,
            )
            msgs += d.get("messages", [])
            cursore = (d.get("response_metadata") or {}).get("next_cursor")
            if not d.get("has_more") or not cursore:
                break
            if len(msgs) >= args.n:
                troncata = True
                break
        stampa_messaggi(msgs, args.canale)
        if troncata:
            print(f"\nTRUNCATED at {len(msgs)} messages: there are more (raise --n or use --oldest)")
    elif args.cmd == "thread":
        risposte = _pagine(
            "conversations.replies", "messages", channel=args.canale, ts=args.ts, limit=200
        )
        stampa_messaggi(list(risposte), args.canale)
    elif args.cmd == "utente":
        u = api("users.info", user=args.uid)["user"]
        p = u.get("profile", {})
        print(
            json.dumps(
                {
                    "id": u["id"],
                    "name": u.get("name"),
                    "real_name": p.get("real_name"),
                    "title": p.get("title"),
                    "email": p.get("email"),
                },
                indent=1,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()

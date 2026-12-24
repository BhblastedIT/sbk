""










from __future__ import annotations

import importlib.util
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from controlli import Esito, nota_di_errore, peggiore, registra_tipo  # noqa: E402

TOOLS = Path(__file__).resolve().parents[1]

DISTANZA_S = 3.0

PAGINE = 5


class ErroreSlack(Exception):
    ""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


def _scaricatore():
    nome = "sl_l0_download"
    mod = sys.modules.get(nome)
    if mod is None:
        spec = importlib.util.spec_from_file_location(nome, TOOLS / "slack" / "sl-l0-download.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nome] = mod
        spec.loader.exec_module(mod)
    return mod


def _vero() -> tuple[Callable, list[str], set[str]]:
    ""
    mod = _scaricatore()
    token = mod.get_slack_token()
    if not token:
        raise ErroreSlack("not_authed")

    def chiama(metodo: str, params: dict) -> dict:
        r = mod.slack_api(metodo, token, params)
        if r is None:
            raise ConnectionError(metodo)
        return r

    try:
        esclusi = mod.load_exclusion_set()
    except SystemExit as e:

        raise ErroreSlack("indice_assente") from e
    return chiama, mod.discover_team_ids(token), esclusi


def controlla(
    sorgente,
    cursore: dict,
    *,
    adesso: datetime | None = None,
    chiama: Callable | None = None,
    workspace: list[str] | None = None,
    esclusi: set[str] | None = None,
    dormi: Callable[[float], None] = time.sleep,
    **_contesto,
) -> Esito:
    adesso = adesso or datetime.now()
    ora = f"{adesso.timestamp():.6f}"
    if chiama is None:
        try:
            chiama, workspace, esclusi = _vero()
        except Exception as e:  # noqa: BLE001
            return Esito(nota_di_errore(e))
    dopo = (cursore or {}).get("dopo")
    if not dopo:
        return Esito("primo_giro", cursore={"dopo": ora})
    soglia = float(dopo)
    giorno = (datetime.fromtimestamp(soglia, tz=UTC) - timedelta(days=1)).strftime("%Y-%m-%d")
    canali: dict[str, set[str]] = {}
    dm = 0
    troppi = False
    errori: list[str] = []
    chiamate = 0
    for team in workspace or []:
        for pagina in range(1, PAGINE + 1):
            if chiamate:
                dormi(DISTANZA_S)
            chiamate += 1
            try:
                r = chiama(
                    "search.messages",
                    {
                        "query": f"after:{giorno}",
                        "count": "100",
                        "page": str(pagina),
                        "sort": "timestamp",
                        "sort_dir": "desc",
                        "team_id": team,
                    },
                )
                if not r.get("ok", True):
                    raise ErroreSlack(str(r.get("error") or ""))
            except Exception as e:  # noqa: BLE001
                errori.append(nota_di_errore(e))
                break
            dati = r.get("messages") or {}
            vecchi = False
            for m in dati.get("matches") or []:
                try:
                    ts = float(m.get("ts") or 0)
                except ValueError:
                    continue
                if ts <= soglia:
                    vecchi = True
                    continue
                ch = m.get("channel") or {}
                cid = str(ch.get("id") or "")
                if ch.get("is_im") or ch.get("is_mpim"):
                    dm += 1
                elif cid and cid not in (esclusi or set()):
                    canali.setdefault(team, set()).add(cid)
            pagine = int((dati.get("paging") or {}).get("pages") or 1)
            if vecchi or pagina >= pagine:
                break
        else:
            troppi = True
    n_canali = sum(len(v) for v in canali.values())
    conti = {
        "workspace": len(workspace or []),
        "canali": n_canali,
        "diretti": dm,
        "errori": len(errori),
    }
    if errori and not (n_canali or dm):
        return Esito(peggiore(errori), conti=conti)

    ora = dopo if errori else ora
    if not (n_canali or dm or troppi):
        return Esito("niente_di_nuovo", cursore={"dopo": ora}, conti=conti)
    passi: list[str] = []
    argomenti: dict = {}
    if n_canali or troppi:
        passi.append("slack-canali")
        if not troppi:
            tutti = sorted({c for v in canali.values() for c in v})
            args: tuple[str, ...] = ("--channel", ",".join(tutti))
            if len(canali) == 1:
                args += ("--workspace", next(iter(canali)))
            argomenti["slack-canali"] = args
    if dm:
        passi.append("slack-dm")
    return Esito(
        "nuovi",
        nuovi=n_canali + dm,
        cursore={"dopo": ora},
        argomenti=argomenti,
        passi=tuple(passi),
        conti=conti,
    )


registra_tipo("slack", controlla)

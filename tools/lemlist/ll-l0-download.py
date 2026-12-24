#!/usr/bin/env python3
""

































from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from sbk_config import (  # noqa: E402
    DATA_ROOT,
    acquire_pid_lock,
    mark_last_run,
    release_pid_lock,
    safe_write_parquet,
)

log = logging.getLogger("lemlist-l0")

BASE = "https://api.lemlist.com/api"
LEMLIST_DIR = Path(os.environ.get("SBK_LEMLIST_DIR", str(DATA_ROOT / "lemlist")))


PERCORSI_VIETATI = ("inbox", "conversation")


PAUSA_S = 0.15
PAGINA = 100


CAMPI_SCARTATI = {
    "phone",
    "leadPhone",
    "picture",
    "leadPicture",
    "companyPicture",
    "telegram",
}


class Lemlist:
    ""

    def __init__(self, chiave: str | None = None):
        if chiave is None:
            import importlib.util

            spec = importlib.util.spec_from_file_location("ll", Path(__file__).with_name("ll.py"))
            ll = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ll)
            chiave = ll.chiave()
        if not chiave:
            raise RuntimeError("lemlist key missing from the Keychain (sbk-lemlist / api-key)")
        self._auth = "Basic " + base64.b64encode((":" + chiave).encode()).decode()
        self.richieste = 0

    def get(self, path: str, **params):
        controlla_percorso(path)
        url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
        for tentativo in range(5):
            req = urllib.request.Request(
                url, headers={"Authorization": self._auth, "Accept": "application/json"}
            )
            try:
                time.sleep(PAUSA_S)
                self.richieste += 1
                with urllib.request.urlopen(req, timeout=90) as r:
                    body = r.read().decode()
                return json.loads(body) if body else None
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and tentativo < 4:
                    attesa = 2 ** (tentativo + 1)
                    log.warning("  %s -> HTTP %s, riprovo fra %ss", path, e.code, attesa)
                    time.sleep(attesa)
                    continue
                raise
            except urllib.error.URLError:
                if tentativo < 4:
                    time.sleep(2 ** (tentativo + 1))
                    continue
                raise
        return None


def controlla_percorso(path: str) -> None:
    ""
    p = path.lower()
    for vietato in PERCORSI_VIETATI:
        if vietato in p:
            raise PermissionError(f"percorso vietato (inbox lemlist): {path}")


def _pulisci(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if k not in CAMPI_SCARTATI}


def _scrivi_json(path: Path, dato) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(dato, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def _come_testo(df: pd.DataFrame) -> pd.DataFrame:
    ""
    for c in df.columns:
        df[c] = df[c].map(
            lambda v: (
                None
                if v is None or (isinstance(v, float) and pd.isna(v))
                else json.dumps(v, ensure_ascii=False)
                if isinstance(v, dict | list)
                else str(v)
            )
        )
    return df




_GIA_PRESENTI = {"chiesti": 0, "uguali": 0}


def righe_gia_sul_disco(df: pd.DataFrame, path: Path) -> int:
    ""

    from collections import Counter

    if not path.exists() or df.empty:
        return 0
    try:
        vecchio = pd.read_parquet(path)

    except Exception:  # noqa: BLE001
        return 0

    def _righe(d: pd.DataFrame) -> Counter:
        d = d.astype(object).where(pd.notna(d), None)
        return Counter(json.dumps(r, sort_keys=True, default=str) for r in d.to_dict("records"))

    return sum((_righe(df) & _righe(vecchio)).values())


def scrivi_il_conto() -> None:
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
            )
        )
    except (ImportError, ValueError) as e:
        log.warning("work count not written: %s", e)


def scarica_campagne(api: Lemlist) -> list[dict]:
    viste: dict[str, dict] = {}
    for extra in ({}, {"status": "archived"}):
        pagina = 1
        while True:
            r = api.get("/campaigns", version="v2", limit=PAGINA, page=pagina, **extra)
            camps = r.get("campaigns", []) if isinstance(r, dict) else (r or [])
            for c in camps:
                viste.setdefault(c["_id"], c)
            pag = r.get("pagination", {}) if isinstance(r, dict) else {}
            if not camps or pagina >= int(pag.get("totalPage") or 1):
                break
            pagina += 1
    return list(viste.values())


def scarica_lead(api: Lemlist, campagne: list[dict]) -> tuple[list[dict], list[str]]:
    righe, fallite = [], []
    for c in campagne:
        cid = c["_id"]
        try:
            leads = api.get(f"/campaigns/{cid}/export/leads", state="all", format="json") or []
        except urllib.error.HTTPError as e:
            log.warning("  leads of %s: HTTP %s", cid, e.code)
            fallite.append(cid)
            continue
        if isinstance(leads, dict):
            leads = leads.get("leads") or leads.get("data") or []
        for x in leads:
            rec = _pulisci(x)
            rec["campaignId"] = cid
            rec["campaignName"] = c.get("name")
            righe.append(rec)
    return righe, fallite


def scarica_attivita(api: Lemlist, noti: set[str], *, completo: bool) -> list[dict]:
    ""
    nuove, offset = [], 0
    while True:
        pagina = api.get("/activities", version="v2", limit=PAGINA, offset=offset) or []
        if not pagina:
            break
        fresche = [a for a in pagina if a.get("_id") not in noti]
        _GIA_PRESENTI["chiesti"] += len(pagina)
        _GIA_PRESENTI["uguali"] += len(pagina) - len(fresche)
        for a in fresche:
            rec = _pulisci(a)
            rec.pop("lead", None)
            nuove.append(rec)
        if not completo and not fresche:
            break
        if len(pagina) < PAGINA:
            break
        offset += PAGINA
    return nuove


def scarica_compiti(api: Lemlist) -> list[dict]:
    tutti, pagina = [], 1
    while True:
        r = api.get("/v2/tasks", limit=PAGINA, page=pagina) or {}
        res = r.get("results", []) if isinstance(r, dict) else []
        tutti.extend(_pulisci(t) for t in res)
        totale = int(r.get("total") or 0) if isinstance(r, dict) else 0
        if not res or len(tutti) >= totale or pagina * PAGINA >= 10_000:
            break
        pagina += 1
    return tutti


def scarica(out: Path, *, completo: bool, dry_run: bool, api: Lemlist | None = None) -> dict:
    api = api or Lemlist()
    quando = datetime.now(UTC).isoformat(timespec="seconds")
    raw = out / "raw"
    cop: dict = {"quando": quando, "completo": completo, "fallite": {}}

    team = api.get("/team")
    membri = api.get("/team/members") or []
    mittenti_team = api.get("/team/senders") or []
    campagne = scarica_campagne(api)
    log.info("team: %d membri, %d campagne", len(membri), len(campagne))

    dettagli: dict[str, dict] = {}
    for c in campagne:
        cid = c["_id"]
        voce: dict = {"campagna": c}
        for chiave, path in (
            ("dettaglio", f"/campaigns/{cid}"),
            ("sequenze", f"/campaigns/{cid}/sequences"),
            ("mittenti", f"/campaigns/{cid}/senders"),
        ):
            try:
                voce[chiave] = api.get(path)
            except urllib.error.HTTPError as e:
                voce[chiave] = None
                cop["fallite"].setdefault(cid, []).append(f"{chiave}: HTTP {e.code}")
        dettagli[cid] = voce

    leads, lead_falliti = scarica_lead(api, campagne)
    for cid in lead_falliti:
        cop["fallite"].setdefault(cid, []).append("lead: export fallito")

    act_path = out / "activities.parquet"
    vecchie = pd.read_parquet(act_path) if act_path.exists() and not completo else pd.DataFrame()
    noti = set(vecchie["_id"]) if "_id" in vecchie.columns else set()
    nuove = scarica_attivita(api, noti, completo=completo)
    compiti = scarica_compiti(api)

    cop.update(
        membri=len(membri),
        campagne=len(campagne),
        lead=len(leads),
        attivita_nuove=len(nuove),
        attivita_gia_note=len(noti),
        compiti=len(compiti),
        richieste=api.richieste,
    )
    if dry_run:
        log.info("DRY RUN, nothing written: %s", {k: v for k, v in cop.items() if k != "fallite"})
        return cop

    _scrivi_json(raw / "team.json", team)
    _scrivi_json(raw / "team-members.json", membri)
    _scrivi_json(raw / "team-senders.json", mittenti_team)
    _scrivi_json(raw / "campaigns.json", campagne)
    for cid, voce in dettagli.items():
        _scrivi_json(raw / "campaigns" / f"{cid}.json", voce)
    _scrivi_json(raw / "tasks.json", compiti)

    if leads:
        df_lead = _come_testo(pd.DataFrame(leads))
        _GIA_PRESENTI["chiesti"] += len(df_lead)
        _GIA_PRESENTI["uguali"] += righe_gia_sul_disco(df_lead, out / "leads.parquet")
        safe_write_parquet(df_lead, out / "leads.parquet")
    if nuove or completo:
        df_n = _come_testo(pd.DataFrame(nuove))
        tutte = pd.concat([df_n, vecchie], ignore_index=True) if len(vecchie) else df_n
        if "_id" in tutte.columns:
            tutte = tutte.drop_duplicates("_id", keep="first")
        safe_write_parquet(tutte, act_path)
        cop["attivita_totali"] = len(tutte)
    else:
        cop["attivita_totali"] = len(vecchie)
    _scrivi_json(out / "_coverage.json", cop)
    return cop


def main() -> int:
    ap = argparse.ArgumentParser(description="Lemlist L0 (read only, never the inbox)")
    ap.add_argument("--out", type=Path, default=LEMLIST_DIR)
    ap.add_argument("--full", action="store_true", help="pages through all the activities again")
    ap.add_argument("--dry-run", action="store_true", help="counts without writing")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    if not acquire_pid_lock("lemlist-l0", logger=log):
        log.warning("lemlist-l0: lock held by another instance, exit 75")
        return 75
    try:
        a.out.mkdir(parents=True, exist_ok=True)
        cop = scarica(a.out, completo=a.full, dry_run=a.dry_run)
    finally:
        release_pid_lock("lemlist-l0")
    log.info(
        "lemlist: %s campaigns, %s leads, %s new activities (%s in all), %s tasks, %s requests",
        cop.get("campagne"),
        cop.get("lead"),
        cop.get("attivita_nuove"),
        cop.get("attivita_totali", "-"),
        cop.get("compiti"),
        cop.get("richieste"),
    )
    if cop["fallite"]:
        log.warning("parti fallite: %s", cop["fallite"])
    if not a.dry_run:
        scrivi_il_conto()
        mark_last_run("lemlist")
    return 1 if cop["fallite"] else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Status of your scheduled jobs: for each job in the catalog, how its last runs went and whether it ran on time.

It reads the catalog written by jb_catalog.py, the start/end events the jobs record (jb-record.py, jb.sh,
jb_auto.py) and their logs, and prints one line per job. --write also saves <data root>/jobs/status.json.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jb_catalog  # noqa: E402
import jb_siti  # noqa: E402
from jb_catalog import _loaded, next_cron, next_fire, prev_fire  # noqa: E402
from jb_model import (  # noqa: E402
    BATTITO_FERMO_S,
    CATALOG,
    JOBS_ROOT,
    MANUALE,
    PRESENCE,
    STATUS,
    battito_di,
    fermato_da_fuori,
    nome_segnale,
    now,
    parse,
    read_events,
    stamp,
)




if str(Path(__file__).resolve().parents[1] / "secondbrain") not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parents[1] / "secondbrain"))
from sb_lingua import F  # noqa: E402




GENERICO_AUTO = "ran and did not declare how it went"





GRACE_LOCAL = timedelta(minutes=20)






GRACE_REMOTE = timedelta(minutes=60)


def _presence() -> list[tuple[Any, Any]]:
    ""
    out = []
    if not PRESENCE.exists():
        return out
    for raw in PRESENCE.read_text(errors="replace").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            d = json.loads(raw)
            out.append((parse(d["from"]), parse(d["to"])))
        except (json.JSONDecodeError, KeyError, ValueError):
            continue
    return out


def _was_present(at: Any, windows: list[tuple[Any, Any]]) -> bool | None:
    if not windows:
        return None
    return any(a <= at <= b for a, b in windows)


def _misura_sfasamento(cat, events) -> tuple[float | None, int]:
    ""























    scarti: list[float] = []
    for j in cat["jobs"]:
        if not j.get("ours") or j.get("where") != "local" or j.get("keepalive"):
            continue
        cal = j.get("calendar") or []
        if not cal:
            continue





        istante = None
        if log := j.get("log_path"):
            try:
                istante = datetime.fromtimestamp(
                    os.path.getmtime(os.path.expanduser(log))
                ).astimezone()
            except OSError:
                istante = None
        if istante is None or (now() - istante) > timedelta(days=4):
            continue
        nominale = prev_fire(cal, istante)
        if not nominale:
            continue
        ore = (istante - nominale).total_seconds() / 3600








        if 0.25 <= ore <= 23:
            scarti.append(ore)
    if len(scarti) < 3:
        return None, len(scarti)
    minimo = min(scarti)


    concordi = sum(1 for s in scarti if s - minimo <= 0.5)
    if concordi < 3:
        return None, concordi
    return round(minimo * 4) / 4, concordi


def _sfasamento_vivo(dal_catalogo: dict[str, Any] | None) -> dict[str, Any]:
    ""

    try:
        vivo = jb_catalog.tz_skew()

    except Exception:  # noqa: BLE001
        vivo = None
    if isinstance(vivo, dict) and vivo.get("evaluator_started_at"):
        return vivo
    return dal_catalogo or {}


def _fuso_del_valutatore(skew: dict[str, Any] | None, events: list[dict[str, Any]]):
    ""













    if not (skew or {}).get("skewed"):
        return None
    try:
        inizio = parse(str(skew.get("evaluator_started_at")))
        cambio = parse(str(skew.get("tz_changed_at")))
    except (ValueError, TypeError):
        return None
    primo = None
    for e in events:
        try:
            t = parse(str(e.get("at") or ""))
        except (ValueError, TypeError):
            continue
        if inizio <= t < cambio and (primo is None or t < primo):
            primo = t
    scarto = primo.utcoffset() if primo is not None else None
    return timezone(scarto) if scarto is not None else None


def _rinfresca(cat: dict[str, Any]) -> None:
    ""















    for j in cat.get("jobs", []):
        if j.get("where", "local") != "local":
            prossimo = _prossimo_remoto(j)
            if prossimo:
                j["next_expected"] = prossimo
    vivi = _loaded()
    if not vivi:
        return
    for j in cat.get("jobs", []):
        if j.get("where", "local") != "local":
            continue
        v = vivi.get(j.get("key"))
        j["loaded"] = v is not None
        j["pid"] = v["pid"] if v else None
        j["last_exit"] = v["last_exit"] if v else None


        j["pid_adesso"] = True
        if j.get("calendar"):
            nf = next_fire(j["calendar"])
            j["next_expected"] = stamp(nf) if nf else None
    cat["volatile_refreshed_at"] = stamp()


def _prossimo_remoto(j: dict[str, Any]) -> str | None:
    ""




    crons = j.get("crons") or re.findall(r"cron (.+?) \(UTC\)", j.get("schedule") or "")
    prossimi = [n for c in crons if (n := next_cron(c))]
    return stamp(min(prossimi)) if prossimi else None









_GH_ESITO = {
    "success": "ok",
    "failure": "failed",
    "timed_out": "failed",
    "startup_failure": "failed",
    "cancelled": "skipped",
    "skipped": "skipped",
    "neutral": "nothing",
}


def _iso_locale(s: str | None) -> str | None:
    if not s:
        return None
    try:
        return stamp(datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone())
    except ValueError:
        return None


def _esiti_github(chiave: str, repo: str | None, workflow: str) -> list[dict[str, Any]]:
    ""





    if not repo or not workflow or not os.path.isdir(repo):
        return []
    try:
        r = subprocess.run(
            [
                "gh",
                "run",
                "list",
                "--workflow",
                workflow,
                "--limit",
                "14",
                "--json",
                "status,conclusion,createdAt,updatedAt,event",
            ],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    try:
        giri = json.loads(r.stdout)
    except json.JSONDecodeError:
        return []
    eventi: list[dict[str, Any]] = []
    for g in reversed(giri if isinstance(giri, list) else []):
        inizio = _iso_locale(g.get("createdAt"))
        if not inizio:
            continue
        segno = "" if g.get("event") == "schedule" else "[manuale]"
        eventi.append({"job": chiave, "phase": "start", "at": inizio, "detail": segno})
        if g.get("status") == "completed":
            conclusione = g.get("conclusion") or "unknown"
            eventi.append(
                {
                    "job": chiave,
                    "phase": "end",
                    "at": _iso_locale(g.get("updatedAt")) or inizio,
                    "outcome": _GH_ESITO.get(conclusione, "unknown"),
                    "detail": f"GitHub run: {conclusione} {segno}".strip(),
                }
            )
    return eventi











_CODA_LOG = 16_384
_ERRORE = re.compile(
    r"\[ERROR\]|\bERROR\b|\bHTTP [45]\d\d\b|\b\w*(?:Error|Exception)\b:|\bFATAL\b|\bfatal:"
    r"|\bTraceback\b"
)
_ISTANTE = re.compile(
    r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2})?)(?:[.,]\d+)?\s?(Z|[+-]\d{2}:?\d{2})?"
)
_SEGRETI = [
    re.compile(x)
    for x in (
        r"sk-ant-[A-Za-z0-9_-]{8,}",
        r"sk-[A-Za-z0-9]{16,}",
        r"gh[pousr]_[A-Za-z0-9]{16,}",
        r"xox[baprs]-[A-Za-z0-9-]{8,}",
        r"ph[xc]_[A-Za-z0-9]{16,}",
        r"AIza[A-Za-z0-9_-]{20,}",
        r"AKIA[A-Z0-9]{12,}",
        r"1//[A-Za-z0-9_-]{20,}",
        r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{6,}",
        r"(?i)(authorization|bearer)[: ]+[A-Za-z0-9._-]{12,}",
        r"(?i)(api[_-]?key|token|secret|password)[\"' ]*[:=][\"' ]*[A-Za-z0-9/+_-]{12,}",
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    )
]


def _redigi(testo: str) -> str:
    ""
    for s in _SEGRETI:
        testo = s.sub("[redacted]", testo)
    return testo


def _istante_riga(riga: str) -> datetime | None:
    ""
    m = _ISTANTE.search(riga[:60])
    if not m:
        return None
    data, ora, fuso = m.group(1), m.group(2), m.group(3)
    if len(ora) == 5:
        ora += ":00"
    try:
        if not fuso:
            return datetime.fromisoformat(f"{data}T{ora}").astimezone()
        if fuso == "Z":
            return datetime.fromisoformat(f"{data}T{ora}").replace(tzinfo=UTC)
        if ":" not in fuso:
            fuso = f"{fuso[:3]}:{fuso[3:]}"
        return datetime.fromisoformat(f"{data}T{ora}{fuso}")
    except ValueError:
        return None


def _riga_errore(path: str | None, dal: datetime | None) -> str:
    ""








    if not path:
        return ""
    p = os.path.expanduser(path)
    try:
        st = os.stat(p)
    except OSError:
        return ""
    margine = timedelta(minutes=1)
    if dal is not None and datetime.fromtimestamp(st.st_mtime).astimezone() < dal - margine:
        return ""
    try:
        with open(p, "rb") as f:
            if st.st_size > _CODA_LOG:
                f.seek(st.st_size - _CODA_LOG)
            dati = f.read()
    except OSError:
        return ""
    righe = dati.decode("utf-8", errors="replace").splitlines()
    if st.st_size > _CODA_LOG and righe:
        righe = righe[1:]
    blocco: list[str] = []
    corrente: datetime | None = None
    for riga in righe:
        t = _istante_riga(riga)
        if t is not None:
            corrente = t
        if dal is not None and corrente is not None and corrente < dal - margine:
            blocco = []
            continue
        blocco.append(riga)
    trovate = [r.strip() for r in blocco if _ERRORE.search(r)]
    if not trovate:
        return ""
    scelta = trovate[-1]
    if scelta.startswith("Traceback"):

        coda = [r.strip() for r in blocco if r.strip()]
        scelta = coda[-1] if coda else scelta
    return _redigi(scelta)[:220]


def _workflow(j: dict[str, Any]) -> str:
    return os.path.basename(j.get("remote_path") or str(j.get("key", "")).split(":", 2)[-1])







_CAMPI_DICHIARATI = (
    "title_it",
    "subject",
    "subject_it",
    "purpose_it",
    "damage_if_missed_it",
    "owner_area",
    "delicate",
    "off_note",
    "off_note_it",
    "off_note_since",
    "proof_of_success",
)
_VUOTO_DICHIARATO: dict[str, Any] = {"delicate": False}




GITHUB_CACHE = "github-esiti.json"
GITHUB_MAX_ETA_S = 900

DIARIO_COMANDI = "comandi.jsonl"

_SCELTI: dict[str, dict[str, Any]] = {}


def _leggi_json(p: Path) -> Any:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _scrivi_json(p: Path, dati: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=2))
    os.replace(tmp, p)


def _esiti_github_cache(
    righe: list[dict[str, Any]], rete: bool, max_eta_s: int, scrivi: bool
) -> tuple[dict[str, list[dict[str, Any]]], str | None]:
    ""


    f = JOBS_ROOT / GITHUB_CACHE
    cache = _leggi_json(f)
    if not isinstance(cache, dict):
        cache = {}
    letto = cache.get("letto_alle")
    eventi = cache.get("eventi") if isinstance(cache.get("eventi"), dict) else {}
    vecchia = True
    if isinstance(letto, str):
        try:
            vecchia = (now() - parse(letto)).total_seconds() >= max_eta_s
        except ValueError:
            vecchia = True
    if rete and vecchia:
        eventi = {
            j["key"]: _esiti_github(j["key"], j.get("repo"), _workflow(j))
            for j in righe
            if j.get("where") == "github" and j.get("ours", True)
        }
        stati = _stati_github(righe)
        letto = stamp()
        if scrivi:
            try:
                _scrivi_json(f, {"letto_alle": letto, "eventi": eventi, "stati": stati})
            except OSError:
                pass
    return eventi, letto if isinstance(letto, str) else None


def _stati_github(righe: list[dict[str, Any]]) -> dict[str, str]:
    ""

    out: dict[str, str] = {}
    per_repo: dict[str, list[dict[str, Any]]] = {}
    for j in righe:
        if j.get("where") == "github" and j.get("ours", True) and j.get("repo"):
            per_repo.setdefault(str(j["repo"]), []).append(j)
    for repo, lavori in per_repo.items():
        if not os.path.isdir(repo):
            continue
        stati = jb_siti.SITI.stati_workflow(repo)
        for j in lavori:
            if _workflow(j) in stati:
                out[j["key"]] = stati[_workflow(j)]
    return out


def _stati_github_cache() -> tuple[dict[str, str], str | None]:
    ""
    cache = _leggi_json(JOBS_ROOT / GITHUB_CACHE)
    if not isinstance(cache, dict) or not isinstance(cache.get("stati"), dict):
        return {}, None
    letto = cache.get("letto_alle")
    return cache["stati"], letto if isinstance(letto, str) else None


def _diario_comandi() -> list[dict[str, Any]]:
    out = []
    try:
        righe = (JOBS_ROOT / DIARIO_COMANDI).read_text(errors="replace").splitlines()
    except OSError:
        return out
    for raw in righe:
        try:
            v = json.loads(raw)
        except ValueError:
            continue
        if isinstance(v, dict):
            out.append(v)
    return out


def _dopo_di(a: str | None, b: str | None) -> bool:
    ""
    if not a:
        return False
    if not b:
        return True
    try:
        return parse(a) > parse(b)
    except ValueError:
        return False


def _siti_spenti(
    rows: list[dict[str, Any]], cat: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ""






    voci = _diario_comandi()
    stati, letto = _stati_github_cache()
    spenti_vercel = jb_siti.cron_spenti(voci)
    accesi, spenti = [], []
    for r in rows:
        if r.get("where") == "github":
            u = jb_siti.ultimo_stato(r["key"], voci)
            if u and _dopo_di(u.get("at"), letto):
                off = u["stato"] == "off"
                dal = u.get("at") if off else None
            else:
                off = stati.get(r["key"]) in jb_siti.STATI_SPENTI
                dal = u.get("at") if (off and u and u["stato"] == "off") else None
            if off:
                spenti.append(_riga_spenta_sito(r, dal, stati.get(r["key"])))
                continue
        if r.get("where") == "vercel" and r["key"] in spenti_vercel:
            continue
        accesi.append(r)
    dichiarati: dict[str, dict[str, Any]] = {}
    if spenti_vercel:
        try:
            dichiarati = jb_catalog.load_overlay()[0]

        except Exception:  # noqa: BLE001
            dichiarati = {}
    for chiave, v in spenti_vercel.items():
        _, repo, percorso = jb_siti.parti(chiave)
        orari = [str(c.get("schedule")) for c in v.get("_cron") or [] if c.get("schedule")]
        base = {
            "key": chiave,
            "title": f"{repo} {percorso}",
            "where": "vercel",
            "kind": "cron",
            "crons": orari,
            "schedule": " and ".join(f"cron {c} (UTC)" for c in orari),
            "remote_path": percorso,
        }
        for campo, valore in (dichiarati.get(chiave) or {}).items():
            if campo != "key":
                base[campo] = valore
        spenti.append(_riga_spenta_sito(base, v.get("at"), None))
    return accesi, spenti


def _sito_della_riga(chiave: str, progetti: dict[str, Any]) -> str | None:
    ""





    where, nome, _ = jb_siti.parti(chiave)
    if where not in ("github", "vercel") or not nome:
        return None
    prima = nome.split("-", 1)[0].split(".", 1)[0].lower()
    adatti = [
        str(pid)
        for pid in progetti
        if str(pid)
        and (
            str(pid).lower() == nome.lower()
            or (prima.startswith(str(pid).lower()) and 2 * len(str(pid)) > len(prima))
        )
    ]
    return max(adatti, key=len) if adatti else nome


def _riga_spenta_sito(
    r: dict[str, Any], dal: str | None, stato_github: str | None
) -> dict[str, Any]:
    row = {
        "key": r["key"],
        "title": r.get("title") or r["key"],
        "where": r.get("where"),
        "state": "off",
        "off_since": dal,
        "kind": r.get("kind") or "",
        "schedule": r.get("schedule", ""),
        "crons": r.get("crons") or [],
        "remote_path": r.get("remote_path"),
        "read_from": r.get("read_from"),
        "dispatch": bool(r.get("dispatch")),
        "purpose": r.get("purpose", ""),
        "damage_if_missed": r.get("damage_if_missed", ""),
        "calendar": [],
        "interval_seconds": None,
        "keepalive": False,
        "run_at_load": False,
        "attention": False,

        "off_by": "github_inattivo" if stato_github == "disabled_inactivity" else "",
    }
    for campo in _CAMPI_DICHIARATI:
        row[campo] = r.get(campo) if r.get(campo) is not None else _VUOTO_DICHIARATO.get(campo, "")
    return row


def _orari_scelti() -> dict[str, dict[str, Any]]:
    ""
    f = JOBS_ROOT / DIARIO_COMANDI
    out: dict[str, dict[str, Any]] = {}
    rimessi: set[str] = set()
    try:
        righe = f.read_text(errors="replace").splitlines()
    except OSError:
        return out
    voci = []
    for raw in righe:
        try:
            v = json.loads(raw)
        except ValueError:
            continue
        if isinstance(v, dict) and v.get("esito") == "ok":
            voci.append(v)
    for v in voci:
        if v.get("verbo") == "rimetti" and v.get("rimette"):
            rimessi.add(str(v["rimette"]))
    for v in voci:
        if v.get("verbo") == "orario" and v.get("id") not in rimessi:
            out[str(v.get("chiave"))] = {
                "valore": v.get("valore"),
                "id": v.get("id"),
                "at": v.get("at"),
            }
    return out


def orario_uguale(valore: Any, calendario: list[dict[str, Any]], intervallo: Any) -> bool:
    ""
    if not isinstance(valore, dict):
        return True
    if "intervallo_s" in valore:
        return intervallo == valore.get("intervallo_s")
    voci = valore.get("calendario")
    if not isinstance(voci, list):
        return True

    def norma(v: list[dict[str, Any]]) -> list[str]:
        return sorted(json.dumps(x, sort_keys=True) for x in v if isinstance(x, dict))

    return norma(voci) == norma(calendario or [])


def _orario_scelto(row: dict[str, Any], j: dict[str, Any]) -> None:
    ""
    scelto = _SCELTI.get(row["key"])
    row["orario_scelto"] = scelto["valore"] if scelto else None
    row["orario_rimesso"] = bool(
        scelto
        and not orario_uguale(scelto["valore"], j.get("calendar") or [], j.get("interval_seconds"))
    )


def _riga_spenta(j: dict[str, Any]) -> dict[str, Any]:
    ""
    row = {
        "key": j["key"],
        "title": j.get("title") or j["key"],
        "where": "local",
        "state": j.get("state") or "off",
        "off_since": j.get("off_since"),
        "kind": j.get("kind") or "",
        "run_at_load": bool(j.get("run_at_load")),
        "plist_name": j.get("plist_name"),
        "plist_path": j.get("plist_path"),
        "schedule": j.get("schedule", ""),
        "calendar": j.get("calendar") or [],
        "interval_seconds": j.get("interval_seconds"),
        "keepalive": bool(j.get("keepalive")),
        "purpose": j.get("purpose", ""),
        "damage_if_missed": j.get("damage_if_missed", ""),
        "program": j.get("program") or [],
        "attention": False,
    }
    for campo in _CAMPI_DICHIARATI:
        row[campo] = j.get(campo) if j.get(campo) is not None else _VUOTO_DICHIARATO.get(campo, "")
    return row


def conti(righe: list[dict[str, Any]], spenti: list[dict[str, Any]]) -> dict[str, int]:
    ""
    mac = [r for r in righe if r.get("where", "local") == "local"]


    spenti_siti = [s for s in spenti if s.get("where", "local") != "local"]
    spenti = [s for s in spenti if s.get("where", "local") == "local"]
    return {
        "tutti": len(righe) + len(spenti) + len(spenti_siti),
        "mac": len(mac) + len(spenti),
        "siti": len(righe) - len(mac) + len(spenti_siti),
        "siti_spenti": len(spenti_siti),
        "accesi": len(mac),
        "spenti": sum(1 for s in spenti if s.get("state") != "done"),
        "finiti": sum(1 for s in spenti if s.get("state") == "done"),
        "da_guardare": sum(1 for r in righe if r.get("attention")),
        "non_leggibili": sum(1 for r in righe if r.get("readable") is False),
        "zitti": sum(1 for r in mac if r.get("why_key") == "non_collegato"),
    }


def compute(
    rete: bool = True,
    github_max_eta_s: int = 0,
    scrivi_cache: bool = False,
    cat: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ""







    scrivi_cache = scrivi_cache and not secco()
    if cat is None:
        if not CATALOG.exists():
            return {"error": "no catalog: run jb_catalog.py --write", "jobs": []}
        cat = json.loads(CATALOG.read_text())
    _rinfresca(cat)
    _SCELTI.clear()
    _SCELTI.update(_orari_scelti())
    gh_eventi, gh_letto = _esiti_github_cache(
        cat.get("jobs", []), rete, github_max_eta_s, scrivi_cache
    )



    cat["tz_skew"] = _sfasamento_vivo(cat.get("tz_skew"))
    events = read_events(months=3)
    windows = _presence()
    by_job: dict[str, list[dict[str, Any]]] = {}
    for e in events:
        by_job.setdefault(e.get("job", "?"), []).append(e)

    fuso = _fuso_del_valutatore(cat.get("tz_skew"), events)

    rows = []
    for j in cat["jobs"]:



        if not j.get("ours", True):
            continue
        evs = by_job.get(j["key"], [])
        if j.get("where") == "github":
            evs = sorted(
                evs + list(gh_eventi.get(j["key"]) or []),
                key=lambda e: e.get("at") or "",
            )
        rows.append(_one(j, evs, windows, fuso))
    fatto = (cat.get("tz_skew") or {}).get("skewed") is True
    sfas, campioni = _misura_sfasamento(cat, events) if fatto else (None, 0)
    if fuso is not None:

        for r in rows:
            if r["where"] == "local" and r.get("calendar"):
                nf = next_fire(r["calendar"], tz=fuso)
                r["next_effective"] = stamp(nf.astimezone()) if nf else None
    elif sfas:



        for r in rows:
            if r["where"] == "local" and r["next_expected"]:
                try:
                    r["next_effective"] = stamp(parse(r["next_expected"]) + timedelta(hours=sfas))
                except ValueError:
                    pass
    rows.sort(key=lambda r: (not r["attention"], r["where"] != "local", r["key"]))
    spenti = [_riga_spenta(j) for j in cat.get("off_jobs") or [] if j.get("ours", True)]

    rows, spenti_siti = _siti_spenti(rows, cat)
    spenti += spenti_siti


    progetti = cat.get("projects") or {}
    for r in [*rows, *spenti]:
        if r.get("where") in ("github", "vercel") and not r.get("repo"):
            sito = _sito_della_riga(str(r.get("key") or ""), progetti)
            if sito:
                r["repo"] = sito
    return {
        "computed_at": stamp(),
        "tz_skew": cat.get("tz_skew", {}),
        "catalog_generated_at": cat.get("generated_at"),
        "skew_hours": sfas,
        "skew_samples": campioni,
        "evaluator_tz": stamp(now().astimezone(fuso))[-6:] if fuso is not None else None,
        "attention": sum(1 for r in rows if r["attention"]),


        "overlay_complaints": cat.get("overlay_complaints") or [],
        "jobs": rows,


        "off_jobs": spenti,
        "counts": conti(rows, spenti),
        "projects": cat.get("projects") or {},
        "github_read_at": gh_letto,
    }


def _pid_vivo(j: dict[str, Any]) -> int | None:
    ""

    pid = j.get("pid")
    if not j.get("pid_adesso") or j.get("keepalive") or not isinstance(pid, int) or pid <= 0:
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        return pid
    except OSError:
        return None
    return pid


def _peggiore(ends: list[dict[str, Any]], dal: str | None) -> dict[str, Any] | None:
    ""


    try:
        inizio = parse(dal) if dal else None
    except (ValueError, TypeError):
        inizio = None
    giro = []
    for e in ends:
        try:
            if inizio is None or parse(e.get("at") or "") >= inizio:
                giro.append(e)
        except (ValueError, TypeError):
            continue
    for esito in ("failed", "unknown"):
        for e in giro:
            if (
                e.get("outcome") == esito
                and (e.get("detail") or "")
                and not (e.get("detail") or "").startswith(GENERICO_AUTO)
            ):
                return e
    return None


def _one(j: dict[str, Any], evs: list[dict[str, Any]], windows, fuso=None) -> dict[str, Any]:
    key = j["key"]
    row: dict[str, Any] = {
        "key": key,
        "title": j.get("title") or key,
        "where": j.get("where", "local"),
        "schedule": j.get("schedule", ""),
        "next_expected": j.get("next_expected"),
        "next_effective": None,
        "loaded": j.get("loaded", False),
        "keepalive": j.get("keepalive", False),
        "log_path": j.get("log_path"),
        "log_paths": j.get("log_paths") or [],
        "last_exit": j.get("last_exit"),
        "program": j.get("program") or [],
        "calendar": j.get("calendar") or [],
        "purpose": j.get("purpose", ""),
        "damage_if_missed": j.get("damage_if_missed", ""),


        "pid": j.get("pid"),
        "plist_gone": bool(j.get("plist_gone")),
        "remote_path": j.get("remote_path"),
        "read_from": j.get("read_from"),
        "outcome": "unknown",
        "punctuality": "unknown",
        "last_run": None,
        "began_at": None,
        "detail": "",
        "history": [],
        "attention": False,
        "why": "",



        "state": j.get("state") or "on",
        "kind": j.get("kind") or "",
        "run_at_load": bool(j.get("run_at_load")),
        "plist_name": j.get("plist_name"),
        "interval_seconds": j.get("interval_seconds"),
        "crons": j.get("crons") or [],
        "why_key": "",
        "why_args": {},
        "why_keys": [],
        "readable": True,
        "why_unreadable": None,

        "dispatch": bool(j.get("dispatch")),
    }
    for campo in _CAMPI_DICHIARATI:
        row[campo] = j.get(campo) if j.get(campo) is not None else _VUOTO_DICHIARATO.get(campo, "")

    def perche(chiave: str, sostituisci: bool = False, **args: Any) -> None:
        ""

        if sostituisci:
            row["why_keys"] = []
        row["why_keys"].append({"key": chiave, "args": args})
        row["why_key"], row["why_args"] = row["why_keys"][0]["key"], row["why_keys"][0]["args"]














    def _escluso(e: dict[str, Any]) -> bool:
        d = e.get("detail") or ""
        return "[manuale]" in d or d == "dry run"

    schedulati: list[dict[str, Any]] = []
    for e in sorted(evs, key=lambda x: x.get("at") or ""):
        if e.get("phase") == "end" and _escluso(e):

            for i in range(len(schedulati) - 1, -1, -1):
                if schedulati[i].get("phase") == "start":
                    del schedulati[i]
                    break
                if schedulati[i].get("phase") == "end":
                    break
            continue
        if not _escluso(e):
            schedulati.append(e)
    starts = [e for e in schedulati if e.get("phase") == "start"]
    ends = [e for e in schedulati if e.get("phase") == "end"]









    row["history"] = [
        (MANUALE if _escluso(e) else "") + (e.get("outcome") or "unknown")
        for e in evs
        if e.get("phase") == "end"
    ][-14:]

    if ends:
        last = ends[-1]
        row["outcome"] = last.get("outcome", "unknown")
        row["last_run"] = last.get("at")
        row["detail"] = last.get("detail") or ""









        prima = [s["at"] for s in starts if s["at"] <= last.get("at", "")]
        row["began_at"] = (
            _inizio_del_giro(prima[-1], schedulati, j.get("calendar") or [], fuso)
            if prima
            else None
        )
    pid_vivo = _pid_vivo(j) if row["where"] == "local" else None
    if starts and (not ends or starts[-1]["at"] > ends[-1]["at"]):
        row["outcome"] = "running"
        row["last_run"] = starts[-1]["at"]

        row["began_at"] = _inizio_del_giro(
            starts[-1]["at"], schedulati, j.get("calendar") or [], fuso
        )
        began = parse(starts[-1]["at"])


        if pid_vivo is None and now() - began > timedelta(hours=6):
            row["outcome"], row["attention"] = "failed", True
            row["why"] = f"started {began:%d/%m %H:%M} and never said how it ended"
            perche("mai_finito", True, inizio=starts[-1]["at"])





    giro_vivo = False
    if pid_vivo is not None:
        try:
            dal = parse(row["began_at"]) if row["began_at"] else None
        except (ValueError, TypeError):
            dal = None
        try:
            battito = os.path.getmtime(battito_di(key))
        except OSError:
            battito = None

        momenti = [t for t in (battito, dal.timestamp() if dal else None) if t is not None]
        riferimento = max(momenti) if momenti else None
        if (
            battito is not None
            and riferimento is not None
            and now().timestamp() - riferimento > BATTITO_FERMO_S
        ):
            fermo = datetime.fromtimestamp(riferimento).astimezone()
            row["outcome"], row["attention"] = "failed", True
            row["fermo_dal"] = stamp(fermo)


            row["why"] = (
                f"alive, but its heartbeat stopped on {fermo:%d/%m at %H.%M}, so it is stuck"
            )
            perche("fermo", True, quando=stamp(fermo))
        else:
            giro_vivo = True
            row["outcome"] = "running"
            if starts:
                row["last_run"] = starts[-1]["at"]
            rotto = _peggiore(ends, row["began_at"]) if row["began_at"] else None
            if rotto is not None and rotto.get("outcome") == "failed":

                row["attention"] = True
                row["detail"] = rotto.get("detail") or ""
                row["why"] = f"running, and a part of this run already failed ({row['detail']})"
                perche("in_corso_parte_fallita", True)



    if row["plist_gone"]:
        row["attention"] = True
        quando = row["schedule"] if row["schedule"] != "no schedule" else "when launchd says"
        row["why"] = (
            f"loaded, but its plist is gone: it still fires ({quando}) until logout or restart"
        )
        perche("plist_sparito", True)


    if row["keepalive"]:
        row["punctuality"] = "on_time" if row["loaded"] else "missed"
        if not row["loaded"]:
            row["attention"], row["why"] = True, "daemon not loaded"
            perche("demone_non_caricato", True)
        elif row["pid"] is None:



            if not row["why"]:
                perche("demone_senza_pid")
            row["why"] = row["why"] or "loaded, but not running now (no pid)"
    elif not evs:


        row["punctuality"] = "unknown"
        if not row["why"]:


            if row["where"] == "vercel":
                perche("remoto_muto")
                row["readable"], row["why_unreadable"] = False, "vercel_no_access"
            elif row["where"] == "github":
                perche("github_senza_esiti")
                row["readable"], row["why_unreadable"] = False, "github_senza_esiti"
            else:
                perche("non_collegato")
        row["why"] = row["why"] or "not wired up yet: it does not declare how it ends"
    else:
        row["punctuality"], late_by = _punctuality(row, j, windows, fuso)
        if row["punctuality"] in ("missed", "stale"):
            row["attention"] = True
            if not row["why"]:
                if late_by:
                    ore = round(late_by.total_seconds() / 3600)
                    perche("nessun_giro_da", ore=ore, giorni=round(ore / 24))
                else:
                    perche("giro_mai_avvenuto")
            row["why"] = row["why"] or (
                _gap(late_by) if late_by else "the expected run never happened"
            )








    if row["last_run"] and row["log_path"] and not giro_vivo and pid_vivo is None:
        try:
            log_m = datetime.fromtimestamp(os.path.getmtime(row["log_path"])).astimezone()
            if log_m > parse(row["last_run"]) + timedelta(minutes=2):
                row["outcome"] = "unknown"
                row["attention"] = True
                row["detail"] = ""
                row["why"] = (
                    f"its log moved at {log_m:%d/%m %H:%M} but it reported nothing: "
                    "it ran again and we do not know how it went"
                )
                perche("log_mosso", True, quando=stamp(log_m))
        except (OSError, ValueError):
            pass















    codice_lc = j.get("last_exit") if pid_vivo is None else None
    generico = row["why"].startswith("not wired up yet")
    if codice_lc and codice_lc < 0 and fermato_da_fuori(-codice_lc):
        nota = (
            f"launchd: the last run was stopped by {nome_segnale(-codice_lc)} "
            "(by hand, launchctl, logout or shutdown), not a crash"
        )
        if row["outcome"] == "failed" and row["detail"] and not row["why"]:
            row["why"] = row["detail"]
            perche("fallito")
        perche("fermato_da_fuori", not row["why"] or generico, segnale=nome_segnale(-codice_lc))
        row["why"] = nota if (not row["why"] or generico) else f"{row['why']} · {nota}"
    elif codice_lc:
        row["attention"] = True
        if row["outcome"] in ("unknown", "nothing", "ok"):
            row["outcome"] = "failed"






        if codice_lc < 0:
            testo = f"launchd says the last run was killed by {nome_segnale(-codice_lc)}"
        else:
            testo = f"launchd says the last run ended with code {codice_lc}"



        if row["detail"].startswith(GENERICO_AUTO):
            row["detail"] = ""

        rotto = _peggiore(ends, row["began_at"]) if row["began_at"] else None
        if rotto is not None:
            row["detail"] = rotto.get("detail") or row["detail"]
        motivo = row["detail"]
        if not motivo:

            dal = None
            try:
                dal = parse(row["began_at"]) if row["began_at"] else None
            except ValueError:
                dal = None
            if dal is None and row["calendar"]:
                dal = prev_fire(row["calendar"])
            riga = _riga_errore(row["log_path"], dal)
            if riga:
                motivo = f"log: {riga}"
        codice = testo + (f" — {motivo}" if motivo else "")
        if codice_lc < 0:
            perche("ucciso", not row["why"] or generico, segnale=nome_segnale(-codice_lc))
        else:
            perche("codice_uscita", not row["why"] or generico, codice=codice_lc)
        row["why"] = codice if (not row["why"] or generico) else f"{row['why']} · {codice}"

    if row["outcome"] == "failed":
        row["attention"] = True
        if not row["why"]:
            perche("fallito")
        row["why"] = row["why"] or (row["detail"] or "last run failed")
    if not row["loaded"] and row["where"] == "local" and not row["keepalive"]:
        row["attention"] = True
        if not row["why"]:
            perche("non_caricato")
        row["why"] = row["why"] or "on disk but not loaded: it will never fire"
    _orario_scelto(row, j)
    return row




PEZZO_DELLO_STESSO_GIRO = timedelta(seconds=60)


def _inizio_del_giro(
    avvio: str, eventi: list[dict[str, Any]], cal: list[dict[str, int]] | None = None, fuso=None
) -> str:
    ""














    pos = next(
        (
            i
            for i in range(len(eventi) - 1, -1, -1)
            if eventi[i].get("phase") == "start" and eventi[i].get("at") == avvio
        ),
        None,
    )
    if pos is None or not cal:
        return avvio

    def _su_uno_slot(at: str) -> bool:
        try:
            t = parse(at)
        except (ValueError, TypeError):
            return False
        dovuto = prev_fire(cal, t, tz=fuso)
        return dovuto is not None and timedelta(0) <= t - dovuto <= GRACE_LOCAL

    inizio = avvio
    for _ in range(
        50
    ):
        if (
            pos == 0
            or eventi[pos - 1].get("phase") != "end"
            or _su_uno_slot(str(eventi[pos].get("at")))
        ):
            break
        try:
            scarto = parse(str(eventi[pos]["at"])) - parse(str(eventi[pos - 1]["at"]))
        except (ValueError, TypeError, KeyError):
            break
        if scarto > PEZZO_DELLO_STESSO_GIRO or scarto < timedelta(0):
            break

        prima = next((i for i in range(pos - 2, -1, -1) if eventi[i].get("phase") == "start"), None)
        if prima is None:
            break
        pos = prima
        inizio = str(eventi[pos].get("at"))
    return inizio


def _punctuality(row, j, windows, fuso=None):
    ""










    quando = row.get("began_at") or row["last_run"]
    last = parse(quando) if quando else None
    cal = j.get("calendar") or []
    if not last:
        return "unknown", None

    prev_due = prev_fire(cal, tz=fuso) if cal else None
    row["previous_due"] = stamp(prev_due.astimezone()) if prev_due else None
    if prev_due is None:


        return "unknown", None



    since = j.get("schedule_since")
    if since and prev_due < parse(since):
        return "unknown", None
    grace = GRACE_LOCAL if row["where"] == "local" else GRACE_REMOTE
    if last >= prev_due:
        return ("on_time" if last <= prev_due + grace else "late"), None
    gap = now() - last
    if gap > timedelta(days=3):
        return "stale", gap
    if _was_present(prev_due, windows) is False:
        return "missed", gap
    return "missed", gap


def write() -> dict[str, Any]:
    ""








    st = compute(scrivi_cache=True)
    return _scrivi_stato(st)


def _scrivi_stato(st: dict[str, Any]) -> dict[str, Any]:
    if st.get("error") or "computed_at" not in st:
        return st
    JOBS_ROOT.mkdir(parents=True, exist_ok=True)
    tmp = STATUS.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2))
    os.replace(tmp, STATUS)
    return st








QUADRO_MAX_ETA_S = 300
LUCCHETTO_STATO = "status.lock"


def secco() -> bool:
    ""

    return bool(os.environ.get("SB_AVVISI_SECCO") or os.environ.get("SB_LAVORI_SECCO"))


def _giovane(st: dict[str, Any] | None, max_eta_s: int) -> bool:
    if not isinstance(st, dict) or not st.get("computed_at"):
        return False
    try:
        return 0 <= (now() - parse(st["computed_at"])).total_seconds() < max_eta_s
    except (ValueError, TypeError):
        return False


def quadro(
    max_eta_s: int = QUADRO_MAX_ETA_S,
    *,
    github_max_eta_s: int = GITHUB_MAX_ETA_S,
    scrivi: bool = True,
    rete: bool = False,
    rifai_catalogo: bool = True,
) -> dict[str, Any]:
    ""











    import fcntl

    scrivi = scrivi and not secco()
    info: dict[str, Any] = {
        "letto_alle": stamp(),
        "da_file": False,
        "catalogo_riscritto": False,
        "occupato": False,
        "secco": not scrivi,
    }
    fd = None
    if scrivi:
        try:
            JOBS_ROOT.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(JOBS_ROOT / LUCCHETTO_STATO), os.O_RDWR | os.O_CREAT, 0o644)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if fd is not None:
                os.close(fd)
            st = _leggi_json(STATUS)
            if isinstance(st, dict):
                info.update(da_file=True, occupato=True)
                st["quadro"] = info
                return st
            fd = None
        except OSError:
            fd = None
    try:
        cat = _leggi_json(CATALOG)
        if not isinstance(cat, dict) or (
            rifai_catalogo and cat.get("firma_scoperta") != jb_catalog.firma_scoperta()
        ):
            cat = jb_catalog.build()
            info["catalogo_riscritto"] = True
            if scrivi:
                jb_catalog.write(cat)
        st = _leggi_json(STATUS)
        if (
            not info["catalogo_riscritto"]
            and not rete
            and _giovane(st, max_eta_s)
            and st.get("catalog_generated_at") == cat.get("generated_at")
            and "off_jobs" in st
        ):
            info["da_file"] = True
        else:
            st = compute(rete=rete, github_max_eta_s=github_max_eta_s, scrivi_cache=scrivi, cat=cat)
            if scrivi:
                _scrivi_stato(st)
        info["github_letto_alle"] = st.get("github_read_at")
        st["quadro"] = info
        return st
    finally:
        if fd is not None:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)


def _gap(d) -> str:
    ""
    h = d.total_seconds() / 3600
    return (
        F(f"nessun giro da {h:.0f}h", f"no run for {h:.0f}h")
        if h < 48
        else F(f"nessun giro da {h / 24:.0f} giorni", f"no run for {h / 24:.0f} days")
    )


_GLYPH = {"ok": "v", "nothing": "-", "failed": "X", "skipped": "s", "running": ">", "unknown": "?"}

if __name__ == "__main__":
    _ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ap.add_argument("--write", action="store_true", help="also save <data root>/jobs/status.json")
    _args = _ap.parse_args()
    st = write() if _args.write else compute()
    if st.get("error"):
        print(st["error"])
        raise SystemExit(1)
    skew = st.get("tz_skew") or {}
    print(f"{len(st['jobs'])} jobs - {st['attention']} need attention")
    if skew.get("skewed"):
        print(
            "  !! scheduled hours are skewed: the timezone changed at "
            f"{skew['tz_changed_at']} but the calendar evaluator is up since "
            f"{skew['evaluator_started_at']}. Logout or reboot fixes it."
        )
    print()
    for r in st["jobs"]:
        mark = "!!" if r["attention"] else "  "

        hist = (
            "".join("m" if h.startswith(MANUALE) else _GLYPH.get(h, "?") for h in r["history"])
            or "-"
        )
        nxt = (r["next_expected"] or "")[:16].replace("T", " ")
        print(
            f"{mark} {r['title'][:30]:32} {r['outcome']:8} {r['punctuality']:9} "
            f"{hist:>14}  next {nxt}"
        )
        if r["why"]:
            print(f"     {r['why'][:96]}")

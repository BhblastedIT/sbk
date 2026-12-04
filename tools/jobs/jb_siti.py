#!/usr/bin/env python3
""
























from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
from datetime import datetime, timedelta
from typing import Any


STATI_SPENTI = ("disabled_manually", "disabled_inactivity", "disabled_fork")

GIRI_APERTI = ("in_progress", "queued", "waiting", "requested", "pending")





class Siti:
    ""

    def _gh(self, repo: str | None, *args: str, entrata: str | None = None) -> tuple[int, str, str]:
        if not repo or not os.path.isdir(repo):
            return 1, "", "repo assente"
        try:
            r = subprocess.run(
                ["gh", *args],
                cwd=repo,
                capture_output=True,
                text=True,
                timeout=30,
                input=entrata,
            )
        except (OSError, subprocess.SubprocessError) as e:
            return 1, "", str(e)[:200]
        return r.returncode, r.stdout, (r.stderr or "").strip()[:200]

    def stati_workflow(self, repo: str | None) -> dict[str, str]:
        ""
        rc, out, _ = self._gh(repo, "workflow", "list", "--all", "--json", "path,state")
        if rc != 0:
            return {}
        try:
            voci = json.loads(out)
        except ValueError:
            return {}
        if not isinstance(voci, list):
            return {}
        return {
            os.path.basename(str(v.get("path"))): str(v.get("state") or "")
            for v in voci
            if isinstance(v, dict) and v.get("path")
        }

    def disattiva(self, repo: str | None, wf: str) -> tuple[int, str]:
        rc, _, err = self._gh(repo, "workflow", "disable", wf)
        return rc, err

    def attiva(self, repo: str | None, wf: str) -> tuple[int, str]:
        rc, _, err = self._gh(repo, "workflow", "enable", wf)
        return rc, err

    def avvia(self, repo: str | None, wf: str) -> tuple[int, str]:
        rc, _, err = self._gh(repo, "workflow", "run", wf)
        return rc, err

    def giri_aperti(self, repo: str | None, wf: str) -> list[int] | None:
        ""
        rc, out, _ = self._gh(
            repo, "run", "list", "--workflow", wf, "--limit", "20", "--json", "databaseId,status"
        )
        if rc != 0:
            return None
        try:
            giri = json.loads(out)
        except ValueError:
            return None
        return [
            int(g["databaseId"])
            for g in (giri if isinstance(giri, list) else [])
            if isinstance(g, dict) and g.get("status") in GIRI_APERTI and g.get("databaseId")
        ]

    def giri_aperti_a_mano(self, repo: str | None, wf: str, dal: datetime) -> list[int] | None:
        ""


        rc, out, _ = self._gh(
            repo,
            "run",
            "list",
            "--workflow",
            wf,
            "--event",
            "workflow_dispatch",
            "--limit",
            "20",
            "--json",
            "databaseId,status,event,createdAt",
        )
        if rc != 0:
            return None
        try:
            giri = json.loads(out)
        except ValueError:
            return None
        return [
            int(g["databaseId"])
            for g in (giri if isinstance(giri, list) else [])
            if isinstance(g, dict)
            and g.get("status") in GIRI_APERTI
            and g.get("databaseId")
            and g.get("event") == "workflow_dispatch"
            and creato_da(g.get("createdAt"), dal)
        ]

    def annulla(self, repo: str | None, giro: int) -> tuple[int, str]:
        rc, _, err = self._gh(repo, "run", "cancel", str(giro))
        return rc, err

    def leggi_file(self, repo: str | None, percorso: str) -> tuple[str | None, str | None]:
        ""
        rc, out, _ = self._gh(repo, "api", f"repos/{{owner}}/{{repo}}/contents/{percorso}")
        if rc != 0:
            return None, None
        try:
            d = json.loads(out)
            return base64.b64decode(d["content"]).decode("utf-8"), str(d["sha"])
        except (ValueError, KeyError, TypeError):
            return None, None

    def scrivi_file(
        self, repo: str | None, percorso: str, testo: str, sha: str, messaggio: str
    ) -> tuple[int, str, str | None]:
        ""

        corpo = json.dumps(
            {
                "message": messaggio,
                "content": base64.b64encode(testo.encode("utf-8")).decode("ascii"),
                "sha": sha,
            }
        )
        rc, out, err = self._gh(
            repo,
            "api",
            "-X",
            "PUT",
            f"repos/{{owner}}/{{repo}}/contents/{percorso}",
            "--input",
            "-",
            entrata=corpo,
        )
        if rc != 0:
            return rc, err, None
        try:
            return 0, "", str(json.loads(out)["content"]["sha"])
        except (ValueError, KeyError, TypeError):
            return 0, "", None

    def aggiorna(self, repo: str | None) -> None:
        ""

        if not repo or not os.path.isdir(repo):
            return
        try:
            subprocess.run(
                ["git", "-C", repo, "fetch", "--quiet", "origin"],
                capture_output=True,
                text=True,
                timeout=60,
            )
        except (OSError, subprocess.SubprocessError):
            pass


SITI = Siti()


def creato_da(quando: Any, dal: datetime) -> bool:
    ""
    try:
        t = datetime.fromisoformat(str(quando).replace("Z", "+00:00"))
    except ValueError:
        return False
    if t.tzinfo is None or dal.tzinfo is None:
        return False
    return t >= dal





def remoto(chiave: str) -> bool:
    return chiave.startswith(("vercel:", "github:"))


def parti(chiave: str) -> tuple[str, str, str]:
    ""
    p = chiave.split(":", 2)
    return (p[0], p[1], p[2]) if len(p) == 3 else ("", "", "")


def file_del_lavoro(r: dict[str, Any]) -> str:
    ""
    if r.get("where") == "github":
        return str(r.get("remote_path") or f".github/workflows/{parti(str(r.get('key')))[2]}")
    return "vercel.json"





def _scarto_min(adesso: datetime | None = None) -> int:
    ""
    t = (adesso or datetime.now()).astimezone()
    return int((t.utcoffset() or timedelta()).total_seconds() // 60)


def orario_da_cron(crons: list[str], adesso: datetime | None = None) -> dict[str, Any] | None:
    ""


    if not crons:
        return None
    scarto = _scarto_min(adesso)
    voci: list[dict[str, int]] = []
    for espr in crons:
        p = str(espr).split()
        if len(p) != 5 or p[2] != "*" or p[3] != "*" or not p[0].isdigit():
            return None
        if p[4] != "*" and not p[4].isdigit():
            return None
        for h in p[1].split(","):
            if not h.isdigit() or int(h) > 23 or int(p[0]) > 59:
                return None
            tot = int(h) * 60 + int(p[0]) + scarto
            giorni, minuti = divmod(tot, 1440)
            v = {"Hour": minuti // 60, "Minute": minuti % 60}
            if p[4] != "*":
                v["Weekday"] = (int(p[4]) + giorni) % 7
            voci.append(v)
    return {"calendario": voci}


def cron_da_orario(valore: Any, adesso: datetime | None = None) -> list[str] | None:
    ""

    if not isinstance(valore, dict) or not isinstance(valore.get("calendario"), list):
        return None
    voci = valore["calendario"]
    if not 1 <= len(voci) <= 24:
        return None
    scarto = _scarto_min(adesso)
    out = []
    for v in voci:
        if not isinstance(v, dict) or set(v) - {"Hour", "Minute", "Weekday"}:
            return None
        h, m, wd = v.get("Hour"), v.get("Minute"), v.get("Weekday")
        for x, lo, hi in ((h, 0, 23), (m, 0, 59)):
            if not isinstance(x, int) or isinstance(x, bool) or not lo <= x <= hi:
                return None
        if wd is not None and (not isinstance(wd, int) or isinstance(wd, bool) or not 0 <= wd <= 7):
            return None
        giorni, minuti = divmod(h * 60 + m - scarto, 1440)
        dow = "*" if wd is None else str((wd + giorni) % 7)
        out.append(f"{minuti % 60} {minuti // 60} * * {dow}")
    return out





def _righe_cron(righe: list[str]) -> list[int]:
    return [i for i, r in enumerate(righe) if "cron:" in r and not r.lstrip().startswith("#")]


def workflow_con_cron(testo: str, nuovi: list[str]) -> str | None:
    ""


    righe = testo.splitlines(keepends=True)
    idx = _righe_cron(righe)
    if not idx or not nuovi:
        return None
    modello = righe[idx[0]]
    testa = modello[: modello.index("cron:")]

    fine = "\r\n" if modello.endswith("\r\n") else "\n" if modello.endswith("\n") else ""
    nuove = [f'{testa}cron: "{c}"{fine}' for c in nuovi]
    resto = [r for i, r in enumerate(righe) if i > idx[0] and i not in idx]
    return "".join(righe[: idx[0]] + nuove + resto)


def _rientro_json(testo: str) -> int:
    for r in testo.splitlines()[1:]:
        if r.strip():
            return max(1, len(r) - len(r.lstrip(" "))) if r.startswith(" ") else 2
    return 2


def _scrivi_json(d: Any, modello: str) -> str:
    out = json.dumps(d, ensure_ascii=False, indent=_rientro_json(modello))
    return out + ("\n" if modello.endswith("\n") else "")


def vercel_cron(testo: str, percorso: str) -> list[dict[str, Any]]:
    ""
    try:
        d = json.loads(testo)
    except ValueError:
        return []
    return [c for c in (d.get("crons") or []) if isinstance(c, dict) and c.get("path") == percorso]


def vercel_con_orario(testo: str, percorso: str, schedule: str) -> str | None:
    ""




    try:
        d = json.loads(testo)
    except ValueError:
        return None
    voci = [c for c in (d.get("crons") or []) if isinstance(c, dict) and c.get("path") == percorso]
    if len(voci) != 1:
        return None
    voci[0]["schedule"] = schedule
    try:
        for a, b in _pezzi_dei_cron(testo) or []:
            v = json.loads(testo[a:b])
            if not (isinstance(v, dict) and v.get("path") == percorso):
                continue
            dove = _valore_in_oggetto(testo, a, "schedule")
            if dove is not None:
                nuovo = (
                    testo[: dove[0]] + json.dumps(schedule, ensure_ascii=False) + testo[dove[1] :]
                )
                if json.loads(nuovo) == d:
                    return nuovo
            break
    except (ValueError, IndexError):
        pass
    return _scrivi_json(d, testo)


def _fine_valore(testo: str, i: int) -> int:
    ""
    _, fine = json.JSONDecoder().raw_decode(testo, i)
    return fine


def _salta_spazi(testo: str, i: int) -> int:
    while i < len(testo) and testo[i] in " \t\r\n":
        i += 1
    return i


def _pezzi_dei_cron(testo: str) -> list[tuple[int, int]] | None:
    ""

    lista = _lista_dei_cron(testo)
    return None if lista is None else lista[1]


def _valore_in_oggetto(testo: str, i: int, voluta: str) -> tuple[int, int] | None:
    ""

    if testo[i] != "{":
        return None
    trovato = None
    i = _salta_spazi(testo, i + 1)
    while i < len(testo) and testo[i] != "}":
        chiave, i = json.JSONDecoder().raw_decode(testo, i)
        i = _salta_spazi(testo, i)
        if testo[i] != ":":
            return None
        i = _salta_spazi(testo, i + 1)
        fine = _fine_valore(testo, i)
        if chiave == voluta:
            trovato = (i, fine)
        i = _salta_spazi(testo, fine)
        if i < len(testo) and testo[i] == ",":
            i = _salta_spazi(testo, i + 1)
    return trovato


def testi_dei_cron(testo: str | None, percorso: str) -> list[str]:
    ""

    if not testo:
        return []
    try:
        out = []
        for a, b in _pezzi_dei_cron(testo) or []:
            v = json.loads(testo[a:b])
            if isinstance(v, dict) and v.get("path") == percorso:
                out.append(testo[a:b])
        return out
    except (ValueError, IndexError):
        return []


def _lista_dei_cron(testo: str) -> tuple[int, list[tuple[int, int]]] | None:
    ""

    i = _salta_spazi(testo, 0)
    if i >= len(testo) or testo[i] != "{":
        return None
    i = _salta_spazi(testo, i + 1)
    while i < len(testo) and testo[i] != "}":
        chiave, i = json.JSONDecoder().raw_decode(testo, i)
        i = _salta_spazi(testo, i)
        if testo[i] != ":":
            return None
        i = _salta_spazi(testo, i + 1)
        if chiave == "crons":
            if testo[i] != "[":
                return None
            pezzi, j = [], _salta_spazi(testo, i + 1)
            while testo[j] != "]":
                fine = _fine_valore(testo, j)
                pezzi.append((j, fine))
                j = _salta_spazi(testo, fine)
                if testo[j] == ",":
                    j = _salta_spazi(testo, j + 1)
            return i, pezzi
        i = _salta_spazi(testo, _fine_valore(testo, i))
        if i < len(testo) and testo[i] == ",":
            i = _salta_spazi(testo, i + 1)
    return None


def _senza_elemento(testo: str, pezzi: list[tuple[int, int]], k: int) -> str:
    ""
    inizio, fine = pezzi[k]
    if k > 0:

        return testo[: pezzi[k - 1][1]] + testo[fine:]
    if len(pezzi) > 1:

        return testo[:inizio] + testo[pezzi[1][0] :]

    return testo[:inizio] + testo[_salta_spazi(testo, fine) :]


def vercel_senza(testo: str, percorso: str) -> tuple[str | None, list[dict[str, Any]]]:
    ""




    try:
        d = json.loads(testo)
    except ValueError:
        return None, []
    crons = [c for c in (d.get("crons") or []) if isinstance(c, dict)]
    tolte = [c for c in crons if c.get("path") == percorso]
    if not tolte:
        return None, []
    d["crons"] = [c for c in crons if c.get("path") != percorso]
    nuovo: str | None = testo
    try:
        while nuovo is not None:
            pezzi = _pezzi_dei_cron(nuovo)
            if pezzi is None:
                nuovo = None
                break
            k = next(
                (
                    n
                    for n, (a, b) in enumerate(pezzi)
                    if (v := json.loads(nuovo[a:b]))
                    and isinstance(v, dict)
                    and v.get("path") == percorso
                ),
                None,
            )
            if k is None:
                break
            nuovo = _senza_elemento(nuovo, pezzi, k)
    except (ValueError, IndexError):
        nuovo = None
    if nuovo is not None and json.loads(nuovo) == d:
        return nuovo, tolte
    return _scrivi_json(d, testo), tolte


def vercel_con(
    testo: str, voci: list[dict[str, Any]], testi: list[str] | None = None
) -> str | None:
    ""





    try:
        d = json.loads(testo)
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    d["crons"] = [c for c in (d.get("crons") or []) if isinstance(c, dict)] + [
        dict(v) for v in voci
    ]
    elementi = [json.dumps(dict(v), ensure_ascii=False) for v in voci]
    try:
        if (
            testi
            and len(testi) == len(voci)
            and all(json.loads(t) == dict(v) for t, v in zip(testi, voci, strict=True))
        ):
            elementi = list(testi)
        lista = _lista_dei_cron(testo)
        if lista is not None and elementi:
            apre, pezzi = lista
            if pezzi:
                fine = pezzi[-1][1]
                sep = (
                    testo[pezzi[-2][1] : pezzi[-1][0]]
                    if len(pezzi) > 1
                    else "," + testo[apre + 1 : pezzi[0][0]]
                )
                nuovo = testo[:fine] + "".join(sep + e for e in elementi) + testo[fine:]
            else:
                dove = _salta_spazi(testo, apre + 1)
                nuovo = testo[:dove] + ", ".join(elementi) + testo[dove:]
            if json.loads(nuovo) == d:
                return nuovo
    except (ValueError, IndexError):
        pass
    return _scrivi_json(d, testo)


def ha_lancio_a_mano(testo: str | None) -> bool:
    ""
    return bool(testo) and "workflow_dispatch" in str(testo)


def impronta_testo(testo: str | None) -> str:
    return hashlib.sha256((testo or "").encode("utf-8")).hexdigest()[:16]





def ultimo_stato(chiave: str, voci: list[dict[str, Any]]) -> dict[str, Any] | None:
    ""
    for v in reversed(voci):
        if v.get("chiave") != chiave or v.get("esito") != "ok":
            continue
        stato = (v.get("dopo") or {}).get("stato")
        if stato in ("on", "off") and v.get("verbo") in ("spegni", "accendi", "rimetti"):
            return {"stato": stato, "at": v.get("at"), "voce": v}
    return None


def cron_spenti(voci: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    ""

    out: dict[str, dict[str, Any]] = {}
    chiavi = {
        str(v.get("chiave")) for v in voci if str(v.get("chiave") or "").startswith("vercel:")
    }
    for k in chiavi:
        u = ultimo_stato(k, voci)
        if not u or u["stato"] != "off":
            continue

        v = u["voce"]
        righe = (v.get("prima") or {}).get("cron") or (v.get("dopo") or {}).get("cron_tolto") or []
        out[k] = {**v, "_cron": righe}
    return out

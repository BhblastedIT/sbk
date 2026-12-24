#!/usr/bin/env python3
""































from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone  # noqa: UP017 -- vedi nota sotto
from pathlib import Path
from typing import Any
















JOBS_ROOT = Path(
    os.environ.get("SBK_JOBS_ROOT")
    or Path(os.environ.get("SBK_DATA_ROOT") or os.path.expanduser("~/.sbk-data")) / "jobs"
)
CATALOG = JOBS_ROOT / "catalog.json"
PRESENCE = JOBS_ROOT / "presence.jsonl"
STATUS = JOBS_ROOT / "status.json"
OVERLAY = JOBS_ROOT / "declared.json"


def events_file(when: datetime | None = None) -> Path:
    when = when or now()
    return JOBS_ROOT / f"events-{when:%Y%m}.jsonl"





def now() -> datetime:
    ""
    return datetime.now().astimezone()


def stamp(dt: datetime | None = None) -> str:
    ""




    dt = dt or now()
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.isoformat(timespec="seconds")


def parse(s: str) -> datetime:
    ""
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        raise ValueError(f"instant without offset, refusing to guess: {s!r}")
    return dt


def utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc)  # noqa: UP017


def fuso_locale() -> Any:
    ""











    try:
        from zoneinfo import ZoneInfo
    except ImportError:  # pragma: no cover -- older than 3.9
        return None
    name = os.environ.get("TZ", "").lstrip(":")
    if not name:
        try:
            target = os.path.realpath("/etc/localtime")
        except OSError:
            target = ""
        if "/zoneinfo/" in target:
            name = target.rsplit("/zoneinfo/", 1)[1]
    if not name:
        return None
    try:
        return ZoneInfo(name)
    except Exception:  # noqa: BLE001 -- an unknown name falls back to the fixed offset
        return None















SEGNALI_VOLUTI = {1: "SIGHUP", 2: "SIGINT", 15: "SIGTERM"}
SEGNALI_CRASH = {4: "SIGILL", 6: "SIGABRT", 8: "SIGFPE", 9: "SIGKILL", 10: "SIGBUS", 11: "SIGSEGV"}


def nome_segnale(n: int) -> str:
    return SEGNALI_VOLUTI.get(n) or SEGNALI_CRASH.get(n) or f"signal {n}"


def fermato_da_fuori(segnale: int) -> bool:
    ""
    return segnale in SEGNALI_VOLUTI


def stop_file(job: str) -> Path:
    ""






    return JOBS_ROOT / f"stop-{job}.txt"


def motivo_stop(job: str, dal: float) -> str:
    ""
    f = stop_file(job)
    try:
        if f.stat().st_mtime < dal - 1:
            return ""
        return " ".join(f.read_text(errors="replace").split())[:300]
    except OSError:
        return ""











BATTITO_FERMO_S = 45 * 60


def battito_di(job: str) -> Path:
    ""
    return JOBS_ROOT / f"battito-{job}"


def batti(job: str) -> None:
    ""
    try:
        JOBS_ROOT.mkdir(parents=True, exist_ok=True)
        f = battito_di(job)
        f.touch()
        os.utime(f, None)
    except OSError:
        pass


def battito_eta_s(job: str, adesso: float | None = None) -> float | None:
    ""
    import time

    try:
        return (adesso if adesso is not None else time.time()) - battito_di(job).stat().st_mtime
    except OSError:
        return None










LANCIO_VALE_S = 120


def lancio_file(job: str) -> Path:
    ""
    return JOBS_ROOT / f"lancio-{job}.txt"


def lanciato_dall_app(job: str, adesso: float | None = None, consuma: bool = True) -> bool:
    ""

    import time as _time

    f = lancio_file(job)
    try:
        eta = (adesso if adesso is not None else _time.time()) - f.stat().st_mtime
    except OSError:
        return False
    if eta < -5 or eta > LANCIO_VALE_S:
        return False
    if consuma:
        try:
            os.replace(f, f.with_name(f.name + ".usato"))
        except OSError:
            pass
    return True









SPENTO_DATATO = ".plist.disabled-"
FATTO = ".plist.fatto"


def stato_dal_nome(nome_file: str) -> tuple[str, str]:
    ""

    if nome_file.endswith(".plist"):
        return nome_file[: -len(".plist")], "on"
    if ".plist." not in nome_file:
        return "", ""
    label = nome_file.split(".plist.", 1)[0]
    if nome_file.endswith(FATTO):
        return label, "done"
    return label, "off"


def data_dal_nome(nome_file: str) -> str | None:
    ""
    if SPENTO_DATATO not in nome_file:
        return None
    coda = nome_file.rsplit(SPENTO_DATATO, 1)[1][:8]
    if len(coda) != 8 or not coda.isdigit():
        return None
    return f"{coda[:4]}-{coda[4:6]}-{coda[6:8]}"









OUTCOMES = (
    "ok",
    "nothing",
    "failed",
    "skipped",
    "running",
)





MANUALE = "manual:"


PUNCTUALITY = ("on_time", "late", "missed", "stale", "unknown")


_HOST: list[str] = []


def nome_mac() -> str:
    ""






    if not _HOST:
        nome = ""
        try:
            import subprocess

            r = subprocess.run(
                ["/usr/sbin/scutil", "--get", "LocalHostName"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if r.returncode == 0:
                nome = r.stdout.strip()
        except Exception:  # noqa: BLE001 -- a name is never worth a failed ledger line
            nome = ""
        _HOST.append(nome or os.uname().nodename.split(".")[0])
    return _HOST[0]


@dataclass
class Event:
    ""








    job: str
    phase: str
    at: str = field(default_factory=stamp)
    outcome: str | None = None
    detail: str = ""
    expected_at: str | None = None
    host: str = field(default_factory=nome_mac)
    pid: int = field(default_factory=os.getpid)

    def line(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, separators=(",", ":"))


def append_event(ev: Event) -> None:
    ""
    JOBS_ROOT.mkdir(parents=True, exist_ok=True)
    payload = (ev.line() + "\n").encode()
    fd = os.open(events_file(), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, payload)
    finally:
        os.close(fd)


def read_events(months: int = 2) -> list[dict[str, Any]]:
    ""





    out: list[dict[str, Any]] = []
    seen: set[Path] = set()
    cur = now()
    for back in range(months):
        y, m = cur.year, cur.month - back
        while m <= 0:
            m += 12
            y -= 1
        f = JOBS_ROOT / f"events-{y:04d}{m:02d}.jsonl"
        if f in seen or not f.exists():
            continue
        seen.add(f)
        for raw in f.read_text(errors="replace").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                continue
    out.sort(key=lambda e: e.get("at", ""))
    return out

#!/usr/bin/env python3
"""Pipeline control panel: what is running, how much memory it takes, and leftover jobs or stale locks (status, on, off, check, cleanup)."""

























from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import copia_ferma  # noqa: E402
from sbk_resources import (  # noqa: E402
    SEG_ADMIT_MAX,
    budget,
    descendants,
    phys_footprint,
    pressure,
)

from sbk_config import CASCADES_OFF_FLAG, DATA_ROOT, automatic_cascades_on  # noqa: E402

PROJECT_ROOT = _TOOLS_DIR.parent

COPIE = copia_ferma.cartella_copie()


LONG_LIVED = ("sbk-monitor", "uvicorn", "em-realtime", "sl-realtime")


def _ps_sbk() -> list[dict]:
    ""
    try:
        out = subprocess.run(
            ["ps", "-axo", "pid=,ppid=,etime=,command="],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (subprocess.SubprocessError, OSError):
        return []
    rows = []
    me = os.getpid()
    for line in out.stdout.splitlines():
        parts = line.split(None, 3)
        if len(parts) < 4:
            continue
        pid_s, ppid_s, etime, cmd = parts

        if str(PROJECT_ROOT) not in cmd and str(COPIE) not in cmd:
            continue
        try:
            pid, ppid = int(pid_s), int(ppid_s)
        except ValueError:
            continue
        if pid == me or "sb-pipeline-ctl" in cmd:
            continue
        script = next(
            (Path(tok).name for tok in cmd.split() if tok.endswith(".py")),
            cmd.split()[0].rsplit("/", 1)[-1],
        )
        rows.append(
            {
                "pid": pid,
                "ppid": ppid,
                "etime": etime,
                "script": script,
                "cmd": cmd,
                "footprint": phys_footprint(pid) or 0,
                "service": any(s in cmd for s in LONG_LIVED),
                "orphan": ppid == 1,
            }
        )
    return rows


def _locks() -> list[dict]:
    out = []
    for p in sorted(DATA_ROOT.glob("*.pid")):
        try:
            pid = int(p.read_text().strip())
        except (ValueError, OSError):
            out.append({"file": p, "pid": None, "alive": False, "stale": True})
            continue
        try:
            os.kill(pid, 0)
            alive = True
        except ProcessLookupError:
            alive = False
        except PermissionError:
            alive = True
        out.append({"file": p, "pid": pid, "alive": alive, "stale": not alive})
    return out


def _pending_events(ev_dir: Path | None = None) -> dict:
    ""






    import json

    ev_dir = DATA_ROOT / "events" if ev_dir is None else ev_dir
    fuori = {"n": 0, "dal": None, "al": None}
    if not ev_dir.exists():
        return fuori
    for f in ev_dir.glob("*.json"):
        try:
            ev = json.loads(f.read_text())
        except (ValueError, OSError):
            continue
        if not isinstance(ev, dict) or ev.get("processed"):
            continue
        fuori["n"] += 1
        giorno = str(ev.get("ts") or ev.get("emitted_at") or "")[:10] or None
        if giorno:
            fuori["dal"] = giorno if fuori["dal"] is None else min(fuori["dal"], giorno)
            fuori["al"] = giorno if fuori["al"] is None else max(fuori["al"], giorno)
    return fuori


def riga_eventi(pend: dict, autopilota_acceso: bool) -> str:
    ""
    n = pend["n"]
    riga = f"  eventi in coda: {n}"
    if not n:
        return riga
    if pend.get("dal"):
        riga += f" (dal {pend['dal']} al {pend['al']})"
    if autopilota_acceso:
        return riga + "  (li lavorano le cascate dell'autopilota)"
    return riga + (
        "  (nessun run li lavora: li lavorava solo l'autopilota, spento. Il Full run rilegge i file dello scarico e "
        "non questa coda, quindi non si perde niente; il numero sale a ogni scarico)"
    )


def _gb(n: int) -> str:
    return f"{n / 1024**3:.2f} GB"


def cmd_status() -> int:
    p = pressure()
    b = budget()
    print("── SBK · pipeline status ────────────────────────────────────")
    auto = automatic_cascades_on()
    print(
        "  automatic cascades: "
        + ("on (the next step starts on its own)" if auto else "off (you run the pipeline by hand)")
    )
    print(f"  memory       : {p}")
    print(
        f"  job budget   : {b.job_gb:.1f} GB · DuckDB {b.duckdb_memory_limit} · {b.threads} threads"
    )
    print(riga_eventi(_pending_events(), auto))

    procs = _ps_sbk()
    jobs = [x for x in procs if not x["service"]]
    svcs = [x for x in procs if x["service"]]
    print(f"\n  SERVICES ({len(svcs)})")
    for x in sorted(svcs, key=lambda r: -r["footprint"]):
        print(f"    {x['pid']:>7}  {_gb(x['footprint']):>10}  up {x['etime']:>11}  {x['script']}")
    print(f"\n  JOBS ({len(jobs)})" + ("  ← none: pipeline idle" if not jobs else ""))
    for x in sorted(jobs, key=lambda r: -r["footprint"]):
        flag = "  ORPHAN" if x["orphan"] else ""
        print(
            f"    {x['pid']:>7}  {_gb(x['footprint']):>10}  up {x['etime']:>11}  {x['script']}{flag}"
        )

    lk = _locks()
    if lk:
        print(f"\n  LOCKS ({len(lk)})")
        for x in lk:
            state = "alive" if x["alive"] else "STALE"
            print(f"    {x['file'].name:<34} PID {x['pid']}  {state}")
    tot = sum(x["footprint"] for x in procs)
    print(f"\n  total SBK footprint: {_gb(tot)}")
    return 0


def cmd_off() -> int:
    CASCADES_OFF_FLAG.parent.mkdir(parents=True, exist_ok=True)
    CASCADES_OFF_FLAG.write_text(
        "Automatic cascades: off. No step starts on its own.\n"
        "Events stay queued and are processed by the manual run:\n"
        "  uv run python tools/cross-source/xs-pipeline-run.py --propagate\n"
        "To switch them on:  uv run python tools/util/sb-pipeline-ctl.py on\n"
    )
    print("Automatic cascades: off.")
    print("  · no cascade starts on its own anymore")
    print("  · events keep being RECORDED (no data lost)")
    print("  · to process them: uv run python tools/cross-source/xs-pipeline-run.py --propagate")
    return 0


def cmd_on() -> int:
    CASCADES_OFF_FLAG.unlink(missing_ok=True)
    print("Automatic cascades: on. The next step starts on its own again.")
    return 0


def _ha_la_marca(pid: int, marca: bytes) -> bool:
    ""



    import ctypes
    import ctypes.util

    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    mib = (ctypes.c_int * 3)(1, 49, pid)
    size = ctypes.c_size_t(0)
    if libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or not size.value:
        return False
    buf = ctypes.create_string_buffer(size.value)
    if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
        return False
    return marca in buf.raw[: size.value]


def cmd_check(
    *,
    cleanup: bool = False,
    force: bool = False,
    ignora: tuple[int, ...] = (),
    del_run: str = "",
) -> int:
    ""










    problems = []
    procs = [x for x in _ps_sbk() if x["pid"] not in set(ignora)]
    if del_run:
        marca = f"SBK_CODA_RUN={del_run}".encode()
        procs = [x for x in procs if _ha_la_marca(x["pid"], marca)]
    jobs = [x for x in procs if not x["service"]]
    orphans = [x for x in procs if x["orphan"] and not x["service"]]
    lk = _locks()
    stale = [x for x in lk if x["stale"]]

    print("── shutdown check ──────────────────────────────────────────────")
    if jobs:
        problems.append(f"{len(jobs)} jobs still alive")
        print(f"  ⚠️  {len(jobs)} jobs still running:")
        for x in jobs:
            print(f"      PID {x['pid']}  {_gb(x['footprint'])}  up {x['etime']}  {x['script']}")
    else:
        print("  ✅ no leftover jobs")

    if orphans:
        print(f"  ⚠️  of which {len(orphans)} ORPHANS (parent dead):")
        for x in orphans:
            kids = descendants(x["pid"])
            print(
                f"      PID {x['pid']}  {x['script']}" + (f"  +{len(kids)} children" if kids else "")
            )

    if stale:
        print(f"  ⚠️  {len(stale)} stale locks (process dead, file left):")
        for x in stale:
            print(f"      {x['file'].name} (PID {x['pid']})")
            if cleanup:
                x["file"].unlink(missing_ok=True)
                print("        → removed")
        if not cleanup:
            problems.append(f"{len(stale)} stale locks")
    else:
        print("  ✅ no stale locks")

    p = pressure()
    if p.seg_ratio >= SEG_ADMIT_MAX:
        problems.append(f"memory still under pressure ({p.seg_ratio * 100:.0f}%)")
        print(f"  ⚠️  {p}")
    else:
        print(f"  ✅ memory ok — {p}")

    if cleanup and force and jobs:
        for x in jobs:
            print(f"  → terminating PID {x['pid']} ({x['script']})")
            try:
                os.kill(x["pid"], 15)
            except ProcessLookupError:
                pass

    if problems:
        print(f"\n  OUTCOME: NOT clean — {', '.join(problems)}")
        return 1
    print("\n  OUTCOME: everything closed correctly")
    return 0









ORFANI_CARTELLE = (
    DATA_ROOT / "work",
    Path.home() / ".sbk-data" / "work",
    Path("/private/tmp") / f"claude-{os.getuid()}",
)


def _ps_padre_uno() -> list[tuple[int, str, str]]:
    ""
    try:
        out = subprocess.run(
            ["ps", "-axo", "pid=,ppid=,lstart=,comm="],
            capture_output=True,
            text=True,
            timeout=15,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (subprocess.SubprocessError, OSError):
        return []
    righe = []
    for line in out.stdout.splitlines():

        parts = line.split(None, 7)
        if len(parts) < 8 or parts[1] != "1":
            continue
        try:
            righe.append((int(parts[0]), " ".join(parts[2:7]), parts[7]))
        except ValueError:
            continue
    return righe


def _pid_servizi_launchd() -> set[int]:
    ""
    try:
        out = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=15)
    except (subprocess.SubprocessError, OSError):
        return set()
    pids = set()
    for line in out.stdout.splitlines():
        tok = line.split(None, 1)
        if tok and tok[0].isdigit():
            pids.add(int(tok[0]))
    return pids


def _cartella_corrente(pid: int) -> str | None:
    ""
    import ctypes

    class _Stat(ctypes.Structure):
        _fields_ = [
            ("dev", ctypes.c_uint32),
            ("mode", ctypes.c_uint16),
            ("nlink", ctypes.c_uint16),
            ("ino", ctypes.c_uint64),
            ("uid", ctypes.c_uint32),
            ("gid", ctypes.c_uint32),
            ("tempi", ctypes.c_int64 * 8),
            ("size", ctypes.c_int64),
            ("blocks", ctypes.c_int64),
            ("blksize", ctypes.c_int32),
            ("flags", ctypes.c_uint32),
            ("gen", ctypes.c_uint32),
            ("rdev", ctypes.c_uint32),
            ("qspare", ctypes.c_int64 * 2),
        ]

    class _VnodeInfo(ctypes.Structure):
        _fields_ = [
            ("stat", _Stat),
            ("type", ctypes.c_int),
            ("pad", ctypes.c_int),
            ("fsid", ctypes.c_int32 * 2),
        ]

    class _VnodeInfoPath(ctypes.Structure):
        _fields_ = [("vi", _VnodeInfo), ("path", ctypes.c_char * 1024)]

    class _VnodePathInfo(ctypes.Structure):
        _fields_ = [("cdir", _VnodeInfoPath), ("rdir", _VnodeInfoPath)]

    try:
        lib = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    except OSError:
        return None
    v = _VnodePathInfo()
    n = lib.proc_pidinfo(pid, 9, ctypes.c_uint64(0), ctypes.byref(v), ctypes.sizeof(v))
    if n <= 0:
        return None
    return v.cdir.path.decode(errors="replace") or None


def _sotto(cartella: str, radici: tuple[Path, ...]) -> bool:
    return any(cartella == str(r) or cartella.startswith(str(r) + "/") for r in radici)




ORFANI_AIUTANTI = ("chrome_crashpad_handler",)


def _orfani() -> list[dict]:
    servizi = _pid_servizi_launchd()
    out = []
    for pid, avvio, eseguibile in _ps_padre_uno():
        if pid in servizi or pid == os.getpid():
            continue
        if eseguibile.rstrip("/").rsplit("/", 1)[-1] in ORFANI_AIUTANTI:
            continue
        cartella = _cartella_corrente(pid)
        if not cartella or not _sotto(cartella, ORFANI_CARTELLE):
            continue
        try:
            quando = dt.datetime.strptime(avvio, "%a %b %d %H:%M:%S %Y")
        except ValueError:
            quando = None
        out.append(
            {
                "pid": pid,
                "avvio": quando,
                "avvio_testo": quando.strftime("%d/%m %H:%M:%S") if quando else avvio,
                "nome": eseguibile.rstrip("/").rsplit("/", 1)[-1],
                "cartella": cartella,
            }
        )
    out.sort(key=lambda x: (x["avvio"] or dt.datetime.max, x["pid"]))
    return out


def cmd_orfani() -> int:
    casa = str(Path.home())
    righe = _orfani()
    print("── programs running without a parent (read only) ─────────────────")
    print(
        "  cartelle guardate: " + ", ".join(str(c).replace(casa, "~", 1) for c in ORFANI_CARTELLE)
    )
    if not righe:
        print("  ✅ nessuno")
        return 0
    print(f"  {len(righe)} with parent 1, not launchd services:")
    print(f"    {'PID':>7}  {'avvio':<14}  {'nome':<28}  cartella")
    for x in righe:
        cart = x["cartella"].replace(casa, "~", 1)
        print(f"    {x['pid']:>7}  {x['avvio_testo']:<14}  {x['nome'][:28]:<28}  {cart}")
    print(
        "\n  Nothing is closed from here: whoever opened them closes them (Postgres with `pg_ctl -D <cartella> stop"
        " -m fast`, never kill -9). Before closing, check that nobody is talking to its port."
    )
    return 0


def main() -> int:


    import sys as _sys_aiuto
    from pathlib import Path as _Path_aiuto

    _sys_aiuto.path.append(str(_Path_aiuto(__file__).resolve().parents[1] / "secondbrain"))
    from sb_lingua import F

    ap = argparse.ArgumentParser(
        description=F(
            __doc__,
            "Pipeline control panel: what is running, how much memory it takes, and leftover jobs or stale locks.",
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "comando",
        choices=["status", "on", "off", "check", "cleanup", "orfani"],
        help="status; on / off = automatic cascades on or off; check; cleanup; orfani",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="with 'cleanup': also terminate live jobs (default: only stale locks)",
    )
    ap.add_argument(
        "--ignora-pid",
        type=int,
        action="append",
        default=[],
        help="with 'check'/'cleanup': PIDs to not count among leftovers (the caller)",
    )
    ap.add_argument(
        "--del-run",
        default="",
        help="with 'check': only that run's processes count (SBK_CODA_RUN in their environment)",
    )
    a = ap.parse_args()
    if a.comando == "status":
        return cmd_status()
    if a.comando == "off":
        return cmd_off()
    if a.comando == "on":
        return cmd_on()
    if a.comando == "orfani":
        return cmd_orfani()
    if a.comando == "check":
        return cmd_check(ignora=tuple(a.ignora_pid), del_run=a.del_run)
    return cmd_check(cleanup=True, force=a.force, ignora=tuple(a.ignora_pid))


if __name__ == "__main__":
    sys.exit(main())

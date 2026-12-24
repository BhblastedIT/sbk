""












from __future__ import annotations

import atexit
import fcntl
import json
import os
import struct
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sbk_config import DATA_ROOT




if str(Path(__file__).resolve().parent / "secondbrain") not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent / "secondbrain"))
from sb_lingua import F  # noqa: E402


def _sigla_dell_edizione() -> str:
    ""


    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "sb_nome_app", Path(__file__).resolve().parent / "secondbrain" / "sb_nome_app.py"
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return str(modulo.SIGLA)

    except Exception:  # noqa: BLE001
        return "SB"



SIGLA_APP = _sigla_dell_edizione()


LOCK_RUN_APP = DATA_ROOT / "system" / "secondbrain-run.lock"

LOCKS_PIPELINE = ("pipeline-run", "l0-refresh")
NOMI = {
    "pipeline-run": F("una rilettura della pipeline", "a pipeline re-read"),
    "l0-refresh": F("il giro dello scarico", "the download run"),
}


def tenuto(percorso: Path) -> bool:
    ""
    if not percorso.exists():
        return False
    richiesta = struct.pack("qqihh", 0, 0, 0, fcntl.F_WRLCK, os.SEEK_SET)
    try:
        with percorso.open("rb") as fh:
            risposta = fcntl.fcntl(fh, fcntl.F_GETLK, richiesta)
    except OSError:
        return False
    return struct.unpack("qqihh", risposta)[3] != fcntl.F_UNLCK


def pid_del_lock(nome: str) -> int | None:
    ""
    try:
        testo = (DATA_ROOT / f"{nome}.pid").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return int(testo) if testo.isdigit() else None


def chi_gira(
    *, app: bool = True, locks: tuple[str, ...] = LOCKS_PIPELINE, salta: frozenset = frozenset()
) -> list[str]:
    ""
    chi = []
    if app and tenuto(LOCK_RUN_APP):
        try:
            dentro = json.loads(LOCK_RUN_APP.read_text(encoding="utf-8") or "{}")
        except (OSError, ValueError):
            dentro = {}
        chi.append(
            F(
                f"un run dell'app {SIGLA_APP} ({dentro.get('etichetta') or 'run'})",
                f"an app run ({dentro.get('etichetta') or 'run'})",
            )
        )
    for nome in locks:
        if not tenuto(DATA_ROOT / ".locks" / f"{nome}.lock"):
            continue
        pid = pid_del_lock(nome)
        if pid is not None and pid in salta:
            continue
        chi.append(f"{NOMI.get(nome, nome)} (lock {nome}, pid {pid if pid is not None else '?'})")
    return chi







DIARIO = DATA_ROOT / "system" / "runs-da-terminale.jsonl"
_APERTI: set[str] = set()


def _scrivi(voce: dict) -> None:
    try:
        DIARIO.parent.mkdir(parents=True, exist_ok=True)
        with DIARIO.open("a", encoding="utf-8") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            fh.write(json.dumps(voce, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _adesso() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def diario_inizio(
    tipo: str, argv: list[str] | None = None, cartella: str | None = None
) -> str | None:
    ""





    if os.environ.get("SBK_RUN_ID"):
        return None
    run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{tipo}-{os.getpid()}"
    _scrivi(
        {
            "run_id": run_id,
            "tipo": tipo,
            "pid": os.getpid(),
            "argomenti": list((sys.argv if argv is None else argv)[1:]),
            "cartella": cartella,
            "giro_pid": os.environ.get("SBK_GIRO_PID"),
            "inizio": _adesso(),
            "fine": None,
        }
    )
    _APERTI.add(run_id)
    atexit.register(diario_fine, run_id, None)
    return run_id


def diario_fine(run_id: str | None, rc: int | None) -> None:
    ""
    if run_id and run_id in _APERTI:
        _APERTI.discard(run_id)
        _scrivi({"run_id": run_id, "fine": _adesso(), "rc": rc})














SOLO_LETTURA = frozenset(
    {"--dry-run", "--controlla", "--sabota", "--help", "-h", "elenco", "--json-only"}
)

_CATENE = ("xs-l0-refresh.py", "xs-pipeline-run.py", "wa-l0l3-full.py")
_INTERPRETI = ("python", "zsh", "bash", "sh", "dash")

_NON_RUN_PREFISSI = ("sb-app", "sb-run", "xs-util-")
_NON_RUN = frozenset({"xs-l3-search.py", "sb-cerca.py"})


def _laterali_dichiarati() -> dict[str, tuple[str, bool]]:
    ""




    try:
        import sorgenti

        dichiarati = getattr(sorgenti, "scarichi_fuori_giro", None)
        dichiarati = dichiarati() if callable(dichiarati) else dichiarati
        return {str(k): (str(v[0]), bool(v[1])) for k, v in dict(dichiarati or {}).items()}

    except Exception:  # noqa: BLE001
        return {}


SCRIPT_LATERALI: dict[str, tuple[str, bool]] = _laterali_dichiarati()


@dataclass(frozen=True)
class ProcessoVivo:
    pid: int
    etime: str
    script: str

    genere: str

    fonte: str | None = None

    letto_dalla_catena: bool = True


def _ps_vero() -> str:
    return subprocess.run(
        ["ps", "-axo", "pid=,etime=,command="], capture_output=True, text=True, timeout=15
    ).stdout


def eseguito(argv: list[str]) -> str | None:
    ""

    if not argv or not Path(argv[0]).name.lower().startswith(_INTERPRETI):
        return None
    for t in argv[1:]:
        if t == "-c":
            return None
        if not t.startswith("-"):
            return Path(t).name
    return None


def _righe_ps(ps) -> list[tuple[int, str, list[str]]]:
    ""
    try:
        out = (ps or _ps_vero)()
    except (subprocess.SubprocessError, OSError):
        return []
    righe = []
    for riga in out.splitlines():
        parti = riga.split(None, 2)
        if len(parti) < 3 or not parti[0].isdigit():
            continue
        righe.append((int(parti[0]), parti[1], parti[2].split()))
    return righe


_PIANO_CARICATO: list = []


def _piano_del_giro():
    ""
    if not _PIANO_CARICATO:
        mod = sys.modules.get("xs_l0_refresh")
        if mod is None:
            import importlib.util

            percorso = Path(__file__).resolve().parent / "cross-source" / "xs-l0-refresh.py"
            spec = importlib.util.spec_from_file_location("xs_l0_refresh", percorso)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["xs_l0_refresh"] = mod
            spec.loader.exec_module(mod)
        _PIANO_CARICATO.append(tuple(mod.PIANO))
    return _PIANO_CARICATO[0]


def genere_dello_script(script: str, *, piano=None, laterali=None) -> tuple[str, str | None, bool]:
    ""
    if script in _CATENE or (script.startswith("full-run") and script.endswith(".sh")):
        return "catena", None, True
    for p in _piano_del_giro() if piano is None else piano:
        if any(Path(str(a)).name == script for a in p.args):
            return "scarico", p.sorgente, True
    lat = SCRIPT_LATERALI if laterali is None else laterali
    if script in lat:
        fonte, letto = lat[script]
        return "laterale", fonte, letto
    return "catena", None, True


def _della_pipeline(nome: str) -> bool:
    if nome.startswith(_NON_RUN_PREFISSI) or nome in _NON_RUN:
        return False
    if nome in _CATENE or (nome.startswith("full-run") and nome.endswith(".sh")):
        return True
    return nome.endswith(".py") and (
        nome.startswith(("xs-", "rq")) or "-l0-" in nome or "-l1-" in nome
    )


def processi_vivi(*, ps=None, piano=None, laterali=None, salta=None) -> list[ProcessoVivo]:
    ""



    io = os.getpid()
    vivi = []
    for pid, etime, argv in _righe_ps(ps):
        if pid == io:
            continue
        nome = eseguito(argv)
        if not nome or not _della_pipeline(nome) or SOLO_LETTURA & set(argv):
            continue
        if salta is not None and salta(pid):
            continue
        genere, fonte, letto = genere_dello_script(nome, piano=piano, laterali=laterali)
        vivi.append(ProcessoVivo(pid, etime, nome, genere, fonte, letto))
    return vivi


def pid_vivi(script: str, *, ps=None) -> list[int]:
    ""

    io = os.getpid()
    return [
        pid for pid, _e, argv in _righe_ps(ps) if pid != io and script and eseguito(argv) == script
    ]


def script_vivo(script: str, *, ps=None) -> bool:
    ""
    return bool(pid_vivi(script, ps=ps))

""






























from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path




if str(Path(__file__).resolve().parent / "secondbrain") not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent / "secondbrain"))
from sb_lingua import F  # noqa: E402


SEGNO = ".copia-ferma.json"

IN_USO = ".in-uso"

PERCORSI = ("tools", "pyproject.toml", "uv.lock", ".python-version")


COLLEGATI_IN_TOOLS: tuple[str, ...] = ()

ARGOMENTI_PERCORSO = ("--dir", "--riprendi", "--dopo-abbonamento")

A_SECCO = ("--dry-run", "-h", "--help")
GIT_TETTO_S = 300


class CopiaNonFatta(Exception):
    ""


def una_riga(testo: str) -> str:
    ""

    pezzi = [p.strip() for p in re.split(r"[\r\n\t]+", str(testo))]
    return " · ".join(p for p in pezzi if p)


def _rumore(rel: str) -> bool:
    ""

    p = Path(rel.rstrip("/"))
    return "__pycache__" in p.parts or p.suffix == ".pyc" or p.name == ".DS_Store"


@dataclass
class Copia:
    percorso: Path
    sha: str
    origine: Path

    fd_in_uso: int = -1

    esito: str = ""

    fuori: int = 0
    secondi: float = 0.0
    collegati: list[str] = field(default_factory=list)

    @property
    def nome(self) -> str:
        return self.percorso.name





def radice_dati() -> Path:
    ""
    return Path(os.environ.get("SBK_DATA_ROOT") or str(Path.home() / ".sbk-data"))


def cartella_copie() -> Path:
    ""
    return radice_dati() / "runtime" / "copie-codice"


def _git(
    args: list[str],
    cwd: Path,
    pass_fds: tuple[int, ...] = (),
    tetto: float = GIT_TETTO_S,
    entrata: str | None = None,
):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=tetto,
        pass_fds=pass_fds,
        env=env,
        **({"input": entrata} if entrata is not None else {"stdin": subprocess.DEVNULL}),
    )


def _accesa() -> bool:
    ""
    v = os.environ.get("SB_RUN_DA_COPIA", "").strip()
    if v == "0":
        return False
    if v == "1":
        return True
    return not (os.environ.get("PYTEST_CURRENT_TEST") and not os.environ.get("SBK_RUN_ID"))


def sha_da_fermare(radice: Path) -> str | None:
    ""





    if not _accesa():
        return None
    radice = Path(radice).resolve()
    try:
        r = _git(
            ["rev-parse", "--git-dir", "--git-common-dir", "--show-toplevel", "HEAD"],
            radice,
            tetto=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    righe = r.stdout.splitlines()
    if r.returncode != 0 or len(righe) != 4:
        return None
    git_dir, comune, cima, sha = righe
    if (radice / git_dir).resolve() != (radice / comune).resolve():
        return None
    if Path(cima).resolve() != radice:
        return None
    return sha.strip() or None





def _collega(dove: Path, bersaglio: Path) -> None:
    ""




    if dove.is_symlink():
        if os.path.realpath(dove) == os.path.realpath(bersaglio):
            return
    elif dove.exists():
        raise CopiaNonFatta(
            F(f"{dove} è un file vero, non un collegamento", f"{dove} is a real file, not a link")
        )
    dove.parent.mkdir(parents=True, exist_ok=True)
    tmp = dove.with_name(f".{dove.name}.collega-{os.getpid()}")
    if os.path.lexists(tmp):
        tmp.unlink()
    os.symlink(str(bersaglio), str(tmp))
    os.replace(tmp, dove)


def collegamenti(origine: Path, copia: Path, sha: str) -> list[str]:
    ""


    fatti: list[str] = []
    if os.path.lexists(origine / ".env"):
        _collega(copia / ".env", origine / ".env")
        fatti.append(".env")
    sb = origine / "sbk"
    if sb.is_dir():
        r = _git(["ls-tree", "--name-only", sha, "sbk/"], origine, tetto=30)

        tracciati = {Path(x).name for x in r.stdout.splitlines()} if r.returncode == 0 else set()
        for voce in sorted(sb.iterdir(), key=lambda p: p.name):
            if voce.name in tracciati:
                continue
            _collega(copia / "sbk" / voce.name, voce)
            fatti.append(f"sbk/{voce.name}")
    for rel in COLLEGATI_IN_TOOLS:
        if (origine / rel).exists():
            _collega(copia / rel, origine / rel)
            fatti.append(rel)
    return fatti





def _leggi_segno(copia: Path) -> dict:
    try:
        return json.loads((copia / SEGNO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _cartella_comune(cwd: Path) -> Path | None:
    ""
    try:
        r = _git(["rev-parse", "--git-common-dir"], cwd, tetto=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    p = Path(r.stdout.strip())
    return (p if p.is_absolute() else Path(cwd) / p).resolve()


def _metadati_della_copia(comune: Path | None, copia: Path) -> list[Path]:
    ""

    if comune is None:
        return []
    bersaglio = os.path.realpath(copia / ".git")
    voci = []
    try:
        cartelle = sorted((comune / "worktrees").iterdir())
    except OSError:
        return []
    for m in cartelle:
        try:
            punta = (m / "gitdir").read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if punta and os.path.realpath(punta) == bersaglio:
            voci.append(m)
    return voci


def _git_rotto(copia: Path) -> bool:
    ""

    try:
        testo = (copia / ".git").read_text(encoding="utf-8").strip()
    except OSError:
        return True
    if not testo.startswith("gitdir:"):
        return True
    gitdir = Path(testo.split(":", 1)[1].strip())
    return not (gitdir / "HEAD").is_file() or not (gitdir / "commondir").is_file()


def _inizializzando(metadati: list[Path]) -> bool:
    ""
    for m in metadati:
        try:
            if "initializing" in (m / "locked").read_text(encoding="utf-8"):
                return True
        except OSError:
            continue
    return False


def _dentro_le_copie(copia: Path) -> bool:
    ""
    try:
        return Path(copia).resolve().parent == cartella_copie().resolve()
    except OSError:
        return False


def _via_i_metadati(comune: Path | None, copia: Path) -> None:
    ""


    if os.path.lexists(copia):
        return
    for m in _metadati_della_copia(comune, copia):
        shutil.rmtree(m)


def _togli(origine: Path, copia: Path, lk: int) -> None:
    ""





    comune = _cartella_comune(origine)
    _git(["worktree", "remove", "-f", "-f", str(copia)], origine, pass_fds=(lk,))
    if os.path.lexists(copia):
        metadati = _metadati_della_copia(comune, copia)
        if not (_git_rotto(copia) or _inizializzando(metadati)):
            raise CopiaNonFatta(
                F(
                    f"una mezza copia che git non toglie: {copia}",
                    f"a half-made copy that git does not remove: {copia}",
                )
            )
        _git(["worktree", "unlock", str(copia)], origine, pass_fds=(lk,))
        if not _dentro_le_copie(copia) or not _solo_vuote_e_collegamenti(copia, con_git=True):
            raise CopiaNonFatta(
                F(
                    f"una copia rotta con file dentro, non la tolgo: {copia}",
                    f"a broken copy with files inside, I am not removing it: {copia}",
                )
            )
        shutil.rmtree(copia)
    _via_i_metadati(comune, copia)


def _fuori(origine: Path) -> int:
    ""
    try:
        r = _git(["--no-optional-locks", "status", "--porcelain", "--", "tools"], origine, tetto=60)
    except (OSError, subprocess.SubprocessError):
        return 0
    return len([x for x in r.stdout.splitlines() if x.strip()]) if r.returncode == 0 else 0


def _percorsi_dello_sha(origine: Path, sha: str) -> list[str]:
    r = _git(["ls-tree", "--name-only", sha, "--", *PERCORSI], origine, tetto=30)
    if r.returncode != 0:
        raise CopiaNonFatta(f"git ls-tree: {r.stderr.strip()[:200]}")
    presenti = [x for x in r.stdout.splitlines() if x.strip()]
    if "tools" not in presenti:
        raise CopiaNonFatta(
            F(f"lo sha {sha[:12]} non ha tools/", f"commit {sha[:12]} has no tools/")
        )
    return presenti


def _segna_fuori(copia: Path, percorsi: list[str], lk: int) -> None:
    ""



    r = _git(["ls-files", "-z", "--", ".", *(f":!{p}" for p in percorsi)], copia, pass_fds=(lk,))
    if r.returncode != 0:
        raise CopiaNonFatta(f"git ls-files: {r.stderr.strip()[:200]}")
    if not r.stdout.strip("\0"):
        return
    r = _git(
        ["update-index", "-z", "--skip-worktree", "--stdin"],
        copia,
        pass_fds=(lk,),
        entrata=r.stdout,
    )
    if r.returncode != 0:
        raise CopiaNonFatta(f"git update-index: {r.stderr.strip()[:200]}")


@dataclass
class StatoCopia:
    ""


    head: str = ""
    toccati: list[str] = field(default_factory=list)
    nuovi: list[str] = field(default_factory=list)
    letto: bool = False


def _stato_della_copia(copia: Path) -> StatoCopia:
    ""







    r = _git(
        [
            "status",
            "--porcelain=v2",
            "-z",
            "--branch",
            "--untracked-files=all",
            "--ignored=matching",
        ],
        copia,
        tetto=120,
    )
    if r.returncode != 0:
        return StatoCopia(nuovi=["?"])
    stato = StatoCopia(letto=True)
    voci = r.stdout.split("\0")
    i = 0
    while i < len(voci):
        voce = voci[i]
        i += 1
        if voce.startswith("# branch.oid "):
            stato.head = voce[len("# branch.oid ") :].strip()
        elif voce.startswith(("1 ", "u ")):
            stato.toccati.append(voce.split(" ", 8 if voce[0] == "1" else 10)[-1])
        elif voce.startswith("2 "):
            stato.toccati.append(voce.split(" ", 9)[-1])
            i += 1
        elif voce.startswith(("? ", "! ")):
            rel = voce[2:]
            if not rel.startswith("tools/") or _rumore(rel):
                continue
            if (copia / rel.rstrip("/")).is_symlink():
                continue
            stato.nuovi.append(rel)
    return stato


def _nuovi_in_tools(copia: Path) -> list[str]:
    ""


    return _stato_della_copia(copia).nuovi


def _riusabile(copia: Path, sha: str) -> bool:
    ""

    s = _stato_della_copia(copia)
    return s.letto and s.head == sha and not s.toccati and not s.nuovi


def _forma_di_prima(copia: Path) -> bool:
    ""

    try:
        r = _git(["ls-files", "-v", "--", ".", *(f":!{p}" for p in PERCORSI)], copia, tetto=60)
    except (OSError, subprocess.SubprocessError):
        return False
    if r.returncode != 0:
        return False
    return any(riga[:1] not in ("S", "s", "") for riga in r.stdout.splitlines())


def _in_uso_da_altri(copia: Path) -> bool:
    ""

    if not (copia / IN_USO).exists():
        return False
    fd = os.open(str(copia / IN_USO), os.O_RDWR)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    finally:
        os.close(fd)


def prepara(radice: Path, sha: str, *, prendi_in_uso: bool = True) -> Copia:
    ""





    t0 = time.monotonic()
    origine = Path(radice).resolve()
    base = cartella_copie()
    try:
        base.mkdir(parents=True, exist_ok=True)
        lk = os.open(str(base / f".crea-{sha[:12]}.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    except OSError as e:
        raise CopiaNonFatta(F(f"cartella delle copie: {e}", f"copies folder: {e}")) from e
    copia = base / sha[:12]
    try:
        fcntl.flock(lk, fcntl.LOCK_EX)
        segno = _leggi_segno(copia)
        esito = ""
        if segno.get("sha") == sha and (copia / ".git").exists() and _riusabile(copia, sha):
            esito = "riusata"
        if not esito:
            esito = "creata"

            percorsi = _percorsi_dello_sha(origine, sha)
            if os.path.lexists(copia):



                if _in_uso_da_altri(copia):
                    if _forma_di_prima(copia):
                        raise CopiaNonFatta(
                            F(
                                "copia allo sha in uso, fatta dal codice di prima",
                                "copy at the commit in use, made by the earlier code",
                            )
                        )
                    raise CopiaNonFatta(
                        F(
                            "copia allo sha in uso e toccata",
                            "copy at the commit in use has been modified",
                        )
                    )



                if segno:
                    veri = _file_veri(copia)
                    if veri:
                        raise CopiaNonFatta(
                            F(
                                f"nella copia ci sono {len(veri)} file scritti dentro, il primo {veri[0]}",
                                f"the copy has {len(veri)} files written inside, the first {veri[0]}",
                            )
                        )
                _togli(origine, copia, lk)
                esito = "rifatta"
            aggiungi = ["worktree", "add", "--detach", "--no-checkout", str(copia), sha]
            r = _git(aggiungi, origine, pass_fds=(lk,))
            if r.returncode != 0 and not os.path.lexists(copia):


                comune = _cartella_comune(origine)
                if _metadati_della_copia(comune, copia):
                    _via_i_metadati(comune, copia)
                    r = _git(aggiungi, origine, pass_fds=(lk,))
            if r.returncode != 0:
                raise CopiaNonFatta(f"git worktree: {r.stderr.strip()[:200]}")
            r = _git(["read-tree", sha], copia, pass_fds=(lk,))
            if r.returncode != 0:
                raise CopiaNonFatta(f"git read-tree: {r.stderr.strip()[:200]}")
            _segna_fuori(copia, percorsi, lk)
            r = _git(["checkout", "--", *percorsi], copia, pass_fds=(lk,))
            if r.returncode != 0:
                raise CopiaNonFatta(f"git checkout: {r.stderr.strip()[:200]}")
        fatti = collegamenti(origine, copia, sha)
        if esito != "riusata":
            tmp = copia / (SEGNO + ".tmp")
            tmp.write_text(
                json.dumps(
                    {
                        "sha": sha,
                        "origine": str(origine),
                        "creata": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                        "pid": os.getpid(),
                    }
                ),
                encoding="utf-8",
            )
            os.replace(tmp, copia / SEGNO)
        fd = -1
        if prendi_in_uso:
            fd = os.open(str(copia / IN_USO), os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(fd, fcntl.LOCK_SH)
            os.set_inheritable(fd, True)
    except CopiaNonFatta as e:

        raise CopiaNonFatta(una_riga(str(e))) from e
    except (OSError, subprocess.SubprocessError) as e:
        raise CopiaNonFatta(una_riga(f"{type(e).__name__}: {e}")) from e
    finally:
        try:
            fcntl.flock(lk, fcntl.LOCK_UN)
        finally:
            os.close(lk)
    return Copia(
        percorso=copia,
        sha=sha,
        origine=origine,
        fd_in_uso=fd,
        esito=esito,
        fuori=_fuori(origine),
        secondi=round(time.monotonic() - t0, 2),
        collegati=fatti,
    )


def _file_veri(copia: Path) -> list[str]:
    ""

    r = _git(["ls-files", "-z"], copia, tetto=60)
    if r.returncode != 0:
        raise CopiaNonFatta(f"git ls-files: {r.stderr.strip()[:200]}")
    tracciati = set(r.stdout.split("\0"))
    nostri = {SEGNO, IN_USO, ".git"}
    veri: list[str] = []
    for cartella, sotto, files in os.walk(copia):
        qui = Path(cartella)


        sotto[:] = [
            d
            for d in sotto
            if d != "__pycache__"
            and not (qui / d).is_symlink()
            and not (qui == copia and d in (".git", ".venv"))
        ]
        for f in files:
            p = qui / f
            rel = p.relative_to(copia).as_posix()

            if p.is_symlink() or rel in nostri or rel in tracciati or _rumore(rel):
                continue
            veri.append(rel)
    return veri


def _mapping_dentro(origine: Path, copia: Path) -> bool:
    ""

    venv = origine / ".venv"
    for finder in venv.glob("lib/python*/site-packages/__editable___*_finder.py"):
        try:
            for riga in finder.read_text(encoding="utf-8", errors="replace").splitlines():
                if riga.startswith("MAPPING") and str(copia) in riga:
                    return True
        except OSError:
            continue
    return False




_PROC_PIDVNODEPATHINFO = 9
_VNODEPATHINFO_BYTE = 2 * (152 + 1024)


def _parti_di_procargs(buf: bytes) -> tuple[list[bytes], bytes | None]:
    ""

    if len(buf) < 4:
        return [], None
    argc = int.from_bytes(buf[:4], sys.byteorder)
    resto = buf[4:]
    fine = resto.find(b"\0")
    if fine < 0:
        return [], None
    i = fine
    while i < len(resto) and resto[i] == 0:
        i += 1
    argomenti: list[bytes] = []
    while len(argomenti) < argc and i < len(resto):
        j = resto.find(b"\0", i)
        if j < 0:
            j = len(resto)
        argomenti.append(resto[i:j])
        i = j + 1
    ambiente = resto[i:]

    return argomenti, (b"\0" + ambiente) if ambiente.strip(b"\0") else None


def _cartella_corrente(libproc, pid: int) -> str | None:
    ""
    import ctypes

    buf = ctypes.create_string_buffer(_VNODEPATHINFO_BYTE)
    n = libproc.proc_pidinfo(
        pid, _PROC_PIDVNODEPATHINFO, ctypes.c_uint64(0), buf, _VNODEPATHINFO_BYTE
    )
    if n != _VNODEPATHINFO_BYTE:
        return None
    percorso = buf.raw[152 : 152 + 1024].split(b"\0", 1)[0]
    return percorso.decode("utf-8", "replace") or None


def _sta_dentro(percorso: str, cartelle: list[str]) -> bool:
    return any(percorso == c or percorso.startswith(c + "/") for c in cartelle)


def _processi_con_lo_sha(shas: set[str], copie: dict[str, Path] | None = None) -> set[str]:
    ""











    if not shas:
        return set()
    marche = {s: b"\0SB_COPIA_FERMA=" + s.encode() + (b"\0" if len(s) >= 40 else b"") for s in shas}
    cartelle: dict[str, list[str]] = {}
    for s, c in (copie or {}).items():
        if s in shas:
            cartelle[s] = sorted({str(c), os.path.realpath(c)})
    io, mio_uid = os.getpid(), os.getuid()
    trovati: set[str] = set()

    def _guarda(ambiente: bytes | None, argomenti: list[bytes], cwd) -> None:
        for s, m in marche.items():
            if s in trovati:
                continue
            if ambiente is not None and m in ambiente:
                trovati.add(s)
                continue
            dove = cartelle.get(s)
            if not dove:
                continue
            if any(
                _sta_dentro(a.decode("utf-8", "replace"), dove)
                or any((d + "/").encode() in a for d in dove)
                for a in argomenti
            ):
                trovati.add(s)
                continue
            if ambiente is None:
                qui = cwd()
                if qui and _sta_dentro(os.path.realpath(qui), dove):
                    trovati.add(s)

    proc = Path("/proc")
    if sys.platform.startswith("linux") and proc.is_dir():
        for p in proc.iterdir():
            if not p.name.isdigit() or int(p.name) == io:
                continue
            try:
                if p.stat().st_uid != mio_uid:
                    continue
                ambiente = b"\0" + (p / "environ").read_bytes()
                argomenti = (p / "cmdline").read_bytes().split(b"\0")
            except OSError:
                continue
            _guarda(ambiente, argomenti, lambda: None)
            if trovati == set(shas):
                break
        return trovati
    if sys.platform != "darwin":
        return trovati
    import ctypes

    try:
        out = subprocess.run(
            ["ps", "-axo", "pid=,uid="],
            capture_output=True,
            text=True,
            timeout=10,
            stdin=subprocess.DEVNULL,
        ).stdout
        libc = ctypes.CDLL("/usr/lib/libSystem.dylib", use_errno=True)
        libproc = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True) if cartelle else None
    except (OSError, subprocess.SubprocessError):
        return trovati
    for riga in out.splitlines():
        try:
            pid, uid = (int(x) for x in riga.split())
        except ValueError:
            continue
        if uid != mio_uid or pid == io:
            continue
        mib = (ctypes.c_int * 3)(1, 49, pid)
        size = ctypes.c_size_t(0)
        if libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or not size.value:
            argomenti, ambiente = [], None
        else:
            buf = ctypes.create_string_buffer(size.value)
            if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
                argomenti, ambiente = [], None
            else:
                argomenti, ambiente = _parti_di_procargs(buf.raw[: size.value])
        _guarda(
            ambiente,
            argomenti,
            (lambda p=pid: _cartella_corrente(libproc, p))
            if libproc is not None
            else (lambda: None),
        )
        if trovati == set(shas):
            break
    return trovati


def _scritti_dopo_il_segno(copia: Path) -> list[str]:
    ""

    try:
        t_segno = (copia / SEGNO).stat().st_mtime
    except OSError:
        return ["?"]
    nostri = {SEGNO, IN_USO, ".git"}
    veri: list[str] = []
    for cartella, sotto, files in os.walk(copia):
        qui = Path(cartella)
        sotto[:] = [
            d
            for d in sotto
            if d != "__pycache__"
            and not (qui / d).is_symlink()
            and not (qui == copia and d in (".git", ".venv"))
        ]
        for f in files:
            p = qui / f
            rel = p.relative_to(copia).as_posix()
            if p.is_symlink() or rel in nostri or _rumore(rel):
                continue
            try:
                if p.stat().st_mtime > t_segno:
                    veri.append(rel)
            except OSError:
                continue
    return veri


def _comune_della_copia(copia: Path) -> Path | None:
    ""

    try:
        testo = (copia / ".git").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not testo.startswith("gitdir:"):
        return None
    gitdir = Path(testo.split(":", 1)[1].strip())
    try:
        rel = (gitdir / "commondir").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    comune = (gitdir / rel).resolve()
    return comune if comune.is_dir() else None


def _e_una_cartella_comune(p: Path) -> bool:
    return (p / "HEAD").is_file() and (p / "objects").is_dir() and (p / "worktrees").is_dir()


def _comune_dal_gitdir(copia: Path) -> Path | None:
    ""


    try:
        testo = (copia / ".git").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    if not testo.startswith("gitdir:"):
        return None
    gitdir = Path(testo.split(":", 1)[1].strip())
    if not gitdir.is_absolute() or gitdir.parent.name != "worktrees":
        return None
    comune = gitdir.parent.parent
    return comune if _e_una_cartella_comune(comune) else None


def _comune_dell_origine(origine: Path) -> Path | None:
    ""

    g = Path(origine) / ".git"
    try:
        if g.is_dir():
            comune = g.resolve()
        else:
            testo = g.read_text(encoding="utf-8").strip()
            if not testo.startswith("gitdir:"):
                return None
            gitdir = Path(testo.split(":", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = Path(origine) / gitdir
            comune = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
    except (OSError, UnicodeDecodeError):
        return None
    return comune if _e_una_cartella_comune(comune) else None



_NOME_METADATI = re.compile(r"[0-9a-f]{12}[0-9]*")


def _metadati_rimasti(m: Path) -> bool:
    ""



    if not _NOME_METADATI.fullmatch(m.name) or m.is_symlink() or not m.is_dir():
        return False
    try:
        dentro = {p.name for p in m.iterdir()}
        if not dentro:
            return True

        bloccata = (m / "locked").read_text(encoding="utf-8").strip()
        if bloccata and "initializing" not in bloccata:
            return False
        punta = (m / "gitdir").read_text(encoding="utf-8").strip() if "gitdir" in dentro else ""
    except (OSError, UnicodeDecodeError):
        return False
    if not punta:
        return True
    git_della_copia = Path(os.path.realpath(punta))
    if git_della_copia.name != ".git":
        return False
    if git_della_copia.parent.parent != Path(os.path.realpath(cartella_copie())):
        return False
    return not os.path.lexists(git_della_copia)


def _via_i_metadati_rimasti(comuni: set[Path]) -> list[tuple[str, str]]:
    ""



    base = cartella_copie()
    out: list[tuple[str, str]] = []
    for comune in sorted(comuni):
        try:
            voci = sorted((comune / "worktrees").iterdir())
        except OSError:
            continue
        for m in voci:
            if not _metadati_rimasti(m):
                continue
            try:
                lk = os.open(str(base / f".crea-{m.name[:12]}.lock"), os.O_RDWR | os.O_CREAT, 0o600)
            except OSError as e:
                out.append(
                    (
                        m.name,
                        F(
                            f"resta: metadati, lucchetto di creazione: {e}",
                            f"kept: metadata, creation lock: {e}",
                        ),
                    )
                )
                continue
            try:
                try:
                    fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                if _metadati_rimasti(m):
                    shutil.rmtree(m)
            except OSError as e:
                out.append(
                    (
                        m.name,
                        F(
                            f"resta: metadati che non si tolgono ({e})",
                            f"kept: metadata that cannot be removed ({e})",
                        ),
                    )
                )
            finally:
                os.close(lk)
    return out


def _solo_vuote_e_collegamenti(copia: Path, *, con_git: bool = False) -> bool:
    ""

    for cartella, sotto, files in os.walk(copia):
        qui = Path(cartella)
        sotto[:] = [d for d in sotto if not (qui / d).is_symlink()]
        for f in files:
            if (qui / f).is_symlink() or f in (SEGNO, IN_USO, SEGNO + ".tmp"):
                continue
            if con_git and qui == Path(copia) and f == ".git":
                continue
            return False
    return True


def _guarda_e_togli(copia: Path, origine: Path | None, lk: int, usate: set[str]) -> str:
    ""
    if _in_uso_da_altri(copia):
        return F("resta: in uso", "kept: in use")
    segno = _leggi_segno(copia)
    sha = segno.get("sha") or ""
    if sha and sha in usate:
        return F(
            "resta: un processo del run la usa ancora", "kept: a process of the run still uses it"
        )
    if not (copia / SEGNO).exists():

        comune = _comune_della_copia(copia)
        if comune is not None:
            try:
                _togli(comune, copia, lk)
            except (CopiaNonFatta, OSError, subprocess.SubprocessError) as e:
                return F(
                    f"resta: mezza copia che non si toglie ({e})",
                    f"kept: half-made copy that cannot be removed ({e})",
                )
            return "tolta"



        if not _dentro_le_copie(copia) or not _solo_vuote_e_collegamenti(copia, con_git=True):
            return F("resta: mezza copia con file dentro", "kept: half-made copy with files inside")
        comune = _comune_dal_gitdir(copia)
        shutil.rmtree(copia)
        _via_i_metadati(comune, copia)
        return "tolta"
    if origine is None or not origine.is_dir():


        if not segno.get("origine"):
            return F(
                "resta: non so da quale albero viene",
                "kept: I do not know which tree it comes from",
            )
        scritti = _scritti_dopo_il_segno(copia)
        if scritti:
            return F(
                f"resta: l'origine non c'è più e dentro ci sono {len(scritti)} file scritti, il primo {scritti[0]}",
                f"kept: the origin is gone and there are {len(scritti)} files written inside, the first {scritti[0]}",
            )
        shutil.rmtree(copia)
        return "tolta"
    try:
        veri = _file_veri(copia)
    except (CopiaNonFatta, OSError, subprocess.SubprocessError) as e:
        return F(f"resta: non riesco a guardarla ({e})", f"kept: I cannot look inside it ({e})")
    if veri:
        return F(
            f"resta: {len(veri)} file scritti dentro, il primo {veri[0]}",
            f"kept: {len(veri)} files written inside, the first {veri[0]}",
        )
    if _mapping_dentro(origine, copia):
        return F(
            "resta: l'ambiente comune punta dentro questa copia",
            "kept: the shared environment points inside this copy",
        )

    try:
        r = _git(["worktree", "remove", "--force", str(copia)], origine, pass_fds=(lk,))
    except (OSError, subprocess.SubprocessError) as e:
        return F(
            f"resta: git worktree remove: {type(e).__name__}: {e}",
            f"kept: git worktree remove: {type(e).__name__}: {e}",
        )
    if r.returncode != 0 and os.path.lexists(copia):
        return F(
            f"resta: git worktree remove: {r.stderr.strip()[:120]}",
            f"kept: git worktree remove: {r.stderr.strip()[:120]}",
        )
    return "tolta"



_NOME_COPIA = re.compile(r"[0-9a-f]{12}")


def pulisci(tranne: str | None = None) -> list[tuple[str, str]]:
    ""






    base = cartella_copie()
    if not base.is_dir():
        return []
    tutte = [
        c
        for c in sorted(base.iterdir())
        if _NOME_COPIA.fullmatch(c.name) and c.is_dir() and not c.is_symlink()
    ]


    comuni = {
        comune
        for c in tutte
        if (o := _leggi_segno(c).get("origine")) and (comune := _comune_dell_origine(Path(o)))
    }
    candidate = [c for c in tutte if c.name != tranne]
    if not candidate:
        return _via_i_metadati_rimasti(comuni)


    copie = {s: c for c in candidate if (s := _leggi_segno(c).get("sha") or "")}
    usate = _processi_con_lo_sha(set(copie), copie)
    out: list[tuple[str, str]] = []
    for copia in candidate:
        segno = _leggi_segno(copia)
        origine = Path(segno["origine"]) if segno.get("origine") else None
        try:
            lk = os.open(str(base / f".crea-{copia.name}.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        except OSError as e:
            out.append(
                (copia.name, F(f"resta: lucchetto di creazione: {e}", f"kept: creation lock: {e}"))
            )
            continue
        try:
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                out.append((copia.name, "resta: si sta creando"))
                continue
            try:
                esito = _guarda_e_togli(copia, origine, lk, usate)
            except (OSError, subprocess.SubprocessError) as e:
                esito = f"resta: {type(e).__name__}: {e}"
            out.append((copia.name, esito))
        finally:
            os.close(lk)
    return out + _via_i_metadati_rimasti(comuni)





def _venv() -> Path | None:
    ""
    return Path(sys.prefix) if sys.prefix != sys.base_prefix else None


def ambiente(
    copia: Path,
    sha: str,
    env: dict | None = None,
    *,
    fuori: int | None = None,
    restano: list[tuple[str, str]] | None = None,
) -> dict:
    ""

    e = dict(os.environ if env is None else env)
    e["PYTHONPATH"] = os.pathsep.join(x for x in (str(copia), e.get("PYTHONPATH", "")) if x)
    venv = _venv()
    if venv is not None:
        e["PATH"] = os.pathsep.join(x for x in (str(venv / "bin"), e.get("PATH", "")) if x)
        e["VIRTUAL_ENV"] = str(venv)
    e["UV_NO_SYNC"] = "1"
    e["UV_FROZEN"] = "1"
    e["SB_COPIA_FERMA"] = sha


    e.pop("SB_COPIA_NON_FATTA", None)
    if fuori is not None:
        e["SB_COPIA_FUORI"] = str(fuori)

    if restano:
        e["SB_COPIE_RESTANO"] = frase_restano(restano)
    else:
        e.pop("SB_COPIE_RESTANO", None)
    return e


def senza_uv(cmd: list[str], copia: Path | None = None) -> list[str]:
    ""



    if cmd[:3] == ["uv", "run", "python"]:
        resto = list(cmd[3:])
        if (
            copia is not None
            and resto
            and not resto[0].startswith("-")
            and not os.path.isabs(resto[0])
        ):
            resto[0] = str(Path(copia) / resto[0])
        return [sys.executable, *resto]
    return list(cmd)



UV_TETTO_S = 600


def _sotto_prove() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def sincronizza_da_origine(origine: Path, env: dict | None = None) -> str:
    ""





    e = dict(os.environ if env is None else env)
    if _sotto_prove():
        return F("saltata sotto le prove", "skipped during tests")
    if e.get("UV_NO_SYNC"):
        return F("saltata, UV_NO_SYNC c'è già", "skipped, UV_NO_SYNC is already set")
    uv = shutil.which("uv", path=e.get("PATH"))
    if not uv:
        return F("non riuscita, uv non trovato nel PATH", "failed, uv not found in PATH")
    t0 = time.monotonic()
    try:
        r = subprocess.run(
            [uv, "run", "--project", str(origine), "python", "-c", ""],
            cwd=str(origine),
            capture_output=True,
            text=True,
            timeout=UV_TETTO_S,
            stdin=subprocess.DEVNULL,
            env={k: v for k, v in e.items() if not k.startswith("GIT_")},
        )
    except (OSError, subprocess.SubprocessError) as ex:
        return F(
            f"non riuscita, {type(ex).__name__} {str(ex)[:160]}",
            f"failed, {type(ex).__name__} {str(ex)[:160]}",
        )
    if r.returncode != 0:
        coda = (r.stderr.strip().splitlines() or [""])[-1][:160]
        return F(
            f"non riuscita, uv esce con {r.returncode} {coda}",
            f"failed, uv exited with {r.returncode} {coda}",
        ).rstrip()
    return F(
        f"fatta in {round(time.monotonic() - t0, 1)} s",
        f"done in {round(time.monotonic() - t0, 1)} s",
    )


def argomenti_assoluti(argv: list[str], cwd: str | None = None) -> list[str]:
    ""
    base = cwd or os.getcwd()
    out: list[str] = []
    dopo = False
    for a in argv:
        if dopo:
            out.append(os.path.join(base, a) if a and not os.path.isabs(a) else a)
            dopo = False
            continue
        nome, uguale, valore = a.partition("=")
        if nome in ARGOMENTI_PERCORSO and uguale:
            out.append(
                f"{nome}={os.path.join(base, valore) if not os.path.isabs(valore) else valore}"
            )
            continue
        out.append(a)
        dopo = a in ARGOMENTI_PERCORSO
    return out


def _lucchetti_presi() -> bool:
    ""

    for nome in ("sbk_config",):
        mod = sys.modules.get(nome)
        if mod is not None and getattr(mod, "_active_lock_fds", None):
            return True
    return False


def _radice_da(script: Path) -> Path:
    ""
    for p in script.parents:
        if p.name == "tools":
            return p.parent
    return script.parent


def cartella_nella_copia(cwd: Path, radice: Path, copia: Path) -> Path | None:
    ""


    try:
        rel = Path(cwd).resolve().relative_to(Path(radice).resolve())
    except ValueError:
        return None
    dove = Path(copia) / rel
    while not dove.is_dir() and dove != Path(copia):
        dove = dove.parent
    return dove


def _a_secco(argv: list[str], a_secco: tuple[str, ...]) -> bool:
    ""

    for a in argv:
        nome, _, valore = a.partition("=")
        if a in a_secco or nome in a_secco or (valore and valore in a_secco):
            return True
    return False


def rilancia(script_file: str, argv: list[str], *, a_secco: tuple[str, ...] = A_SECCO) -> None:
    ""






    if marca_vera(script_file):
        return
    if os.environ.get("SB_COPIA_FERMA"):


        print(
            F(
                "copia ferma · la marca SB_COPIA_FERMA ereditata non è di questo script, la ignoro",
                "frozen copy · the inherited SB_COPIA_FERMA mark is not this script's, I am ignoring it",
            ),
            file=sys.stderr,
        )
        os.environ.pop("SB_COPIA_FERMA", None)
        os.environ.pop("SB_COPIA_FUORI", None)
        os.environ.pop("SB_COPIE_RESTANO", None)

    if non_fatta := os.environ.get("SB_COPIA_NON_FATTA"):

        print(
            F(
                f"copia ferma non fatta, il run parte dal codice di oggi: {una_riga(non_fatta)}",
                f"no frozen copy made, the run uses the current code: {una_riga(non_fatta)}",
            ),
            file=sys.stderr,
        )
        return
    if _a_secco(argv, a_secco):
        return
    if _lucchetti_presi():
        print(
            F(
                "copia ferma · non rilancio, questo processo tiene già un lucchetto della pipeline",
                "frozen copy · not restarting, this process already holds a pipeline lock",
            ),
            file=sys.stderr,
        )
        return
    script = Path(script_file).resolve()
    radice = _radice_da(script)
    sha = sha_da_fermare(radice)
    if not sha:
        return
    copia = None
    cwd_prima: str | None = None
    try:
        cwd_prima = os.getcwd()
        dipendenze = sincronizza_da_origine(radice)
        if dipendenze.startswith(F("non riuscita", "failed")):
            print(
                F(
                    f"copia ferma · dipendenze {dipendenze}",
                    f"frozen copy · dependencies {dipendenze}",
                ),
                file=sys.stderr,
            )
        copia = prepara(radice, sha)
        restano: list[tuple[str, str]] = []
        try:
            restano = [(n, e) for n, e in pulisci(tranne=copia.nome) if e != "tolta"]

        except Exception as e:  # noqa: BLE001
            print(
                F(
                    f"copia ferma · pulizia non fatta, {una_riga(f'{type(e).__name__} {e}')}",
                    f"frozen copy · old copies not cleaned up, {una_riga(f'{type(e).__name__} {e}')}",
                ),
                file=sys.stderr,
            )


        if restano:
            print(
                F(
                    f"copia ferma · {frase_restano(restano)}",
                    f"frozen copy · {frase_restano(restano)}",
                ),
                file=sys.stderr,
            )
        bersaglio = copia.percorso / script.relative_to(radice)
        if not bersaglio.is_file():
            raise CopiaNonFatta(
                F(
                    f"nella copia manca {script.relative_to(radice)}",
                    f"the copy is missing {script.relative_to(radice)}",
                )
            )
        env = ambiente(copia.percorso, sha, fuori=copia.fuori, restano=restano)
        argomenti = argomenti_assoluti(argv, cwd_prima)
        nuova = cartella_nella_copia(Path(cwd_prima), radice, copia.percorso)
        if copia.fuori:
            print(
                F(
                    f"copia ferma · {copia.fuori} file non salvati non entrano, SB_RUN_DA_COPIA=0 per provarli",
                    f"frozen copy · {copia.fuori} unsaved files are left out, SB_RUN_DA_COPIA=0 to try them",
                ),
                file=sys.stderr,
            )
        for flusso in (sys.stdout, sys.stderr):
            try:
                flusso.flush()
            except (OSError, ValueError):
                pass
        if nuova is not None:
            os.chdir(nuova)
        os.execve(sys.executable, [sys.executable, str(bersaglio), *argomenti], env)

    except Exception as e:  # noqa: BLE001
        if cwd_prima is not None:
            try:
                os.chdir(cwd_prima)
            except OSError:
                pass
        if copia is not None and copia.fd_in_uso >= 0:
            try:
                os.close(copia.fd_in_uso)
            except OSError:
                pass
        perche = una_riga(str(e) if isinstance(e, CopiaNonFatta) else f"{type(e).__name__}: {e}")
        os.environ["SB_COPIA_NON_FATTA"] = perche
        print(
            F(
                f"copia ferma non fatta, il run parte dal codice di oggi: {perche}",
                f"no frozen copy made, the run uses the current code: {perche}",
            ),
            file=sys.stderr,
        )
        return


def frase_restano(restano: list[tuple[str, str]]) -> str:
    ""

    pezzi = [f"{n} {e.removeprefix(F('resta: ', 'kept: '))}" for n, e in restano[:3]]
    altre = len(restano) - len(pezzi)
    return una_riga(
        F(f"restano {len(restano)} copie vecchie (", f"{len(restano)} old copies remain (")
        + "; ".join(pezzi)
        + (F(f"; e altre {altre}", f"; and {altre} more") if altre > 0 else "")
        + ")"
    )


def marca_vera(file: str | Path | None = None, env: dict | None = None) -> str | None:
    ""


    e = os.environ if env is None else env
    sha = (e.get("SB_COPIA_FERMA") or "").strip()
    if not sha:
        return None
    try:
        qui = Path(__file__ if file is None else file).resolve()
        casa = (cartella_copie() / sha[:12]).resolve()
    except OSError:
        return None
    return sha if casa in qui.parents else None


def riga_del_diario(env: dict | None = None) -> tuple[str, str] | None:
    ""




    e = os.environ if env is None else env
    if sha := marca_vera(env=e):
        n = e.get("SB_COPIA_FUORI", "0")
        n = int(n) if n.isdigit() else 0
        testo = F(
            f"{sha[:12]} · {n} file non salvati in tools/ non entrano",
            f"{sha[:12]} · {n} unsaved files in tools/ are left out",
        )
        if restano := e.get("SB_COPIE_RESTANO"):
            testo += f" · {restano}"
        return "codice", una_riga(testo)
    if errore := e.get("SB_COPIA_NON_FATTA"):
        return "codice", una_riga(F(f"copia non fatta: {errore}", f"no copy made: {errore}"))
    return None


def py_del_run() -> list[str]:
    ""

    return [sys.executable] if marca_vera() else ["uv", "run", "python"]

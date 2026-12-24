#!/usr/bin/env python3
"""Encrypted backup of the data root and your config files, with rotation (--keep), a disk-space guard, an
encryption self-check and verification of each archive; --list shows the backups, --dry-run the plan.
"""

















































































from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import logging
import os
import re
import shutil
import signal
import stat as stat_mod
import subprocess
import sys
import tarfile
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from secrets_adapter import SegretoNonLeggibile, get_secret, set_secret

from sbk_config import DATA_ROOT, acquire_pid_lock, release_pid_lock




_MOTORE = str(Path(__file__).resolve().parent.parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

log = logging.getLogger("sbk.backup")




SCRIPT_VERSION = (
    "2.1.0"
)




DEFAULT_DESTINATION = Path.home() / "Backups" / "sbk"
DEFAULT_KEEP = 4
DEFAULT_MIN_FREE_RATIO = 0.8
MIN_FREE_ABS_BYTES = 20 * 1024**3
MIN_FREE_PERCENT = 0.03


ENC_SERVICE = "sbk-backup"
ENC_ACCOUNT = "enc-key"


ENC_MAGIC = b"SBKP"
ENC_VERSION = b"\x02"
ENC_HEADER_SIZE = 4 + 1 + 32 + 16
ENC_HMAC_SIZE = 32
PBKDF2_ITERATIONS = 600_000
LEGACY_OPENSSL_MAGIC = b"Salted__"



IMPRONTA_ETICHETTA = b"sbk-backup-impronta-v1"


SUFFISSO_PARZIALE = ".parziale"





SOGLIA_CALO_ROTAZIONE = 0.10



NOME_OK_CANCELLAZIONI = "cancellazioni-approvate.json"








COMPRESSIONE_LIVELLO = {3: 1}
COMPRESSIONE_DI_SEMPRE = 9




# The repo is wherever you cloned it: found from where this script sits (tools/infrastructure/).
REPO_DIR = Path(__file__).resolve().parents[2]
REPO_SBK_DIR = REPO_DIR / "sbk"

# Claude Code keeps a project's sessions and memory in a folder named after the project's path, with
# every character that is not a letter or a digit turned into "-". CLAUDE_CONFIG_DIR moves ~/.claude.
CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser()
_CLAUDE_PROJECT_DIR = CLAUDE_HOME / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(REPO_DIR))
_CLAUDE_MEMORY_DIR = _CLAUDE_PROJECT_DIR / "memory"

SOURCES: list[tuple[str, Path]] = [
    ("sbk-data", DATA_ROOT),
    ("repo-sbk", REPO_SBK_DIR),
    ("claude-memory", _CLAUDE_MEMORY_DIR),
]

TRANSCRIPT_SOURCE: tuple[str, Path] = ("transcripts", _CLAUDE_PROJECT_DIR)






EXCLUDE_DIR_BASENAMES = frozenset(
    {
        "secrets",
        "node_modules",
        ".venv",
        ".next",
        ".turbo",
        "__pycache__",
        ".backup",
        "pgdata",
        "dist",
        "__MACOSX",


        ".build",
        "DerivedData",
        ".svelte-kit",
        ".parcel-cache",
        ".output",
        ".astro",
        "ModuleCache",
    }
)


EXCLUDE_DIR_PREFIXES = ("backups-",)









EXCLUDE_DIR_SUFFIXES = (".unzipped",)


EXCLUDE_DIRS_SBK_DATA = frozenset(
    {
        "l3/vectordb",
        "l3/logs",
        "logs",
        "events",
    }
)


EXCLUDE_FILE_NAMES = frozenset({".DS_Store"})


EXCLUDE_FILE_SUFFIXES = frozenset({".log", ".tmp", ".lock"})


_BLOAT_RE = re.compile(
    r"\.bak($|\.)"
    r"|\.good-"
    r"|\.partial-"
    r"|\.pre-fix"
    r"|\.log\.\d+$"
)


TRANSCRIPT_EXT = ".jsonl"




CONFIG_FILES = [
    "noise-config.json",
    "pipeline-schedule.json",
    ".sync-state.json",
    ".realtime-state.json",
    "sbk-settings.json",
    "record-hashes.json",
    "last-runs.json",
    "event-watermarks.json",
]
CONFIG_DIRS = ["l1-checkpoints", "decisions"]


def _collect_config_files() -> list[Path]:
    ""
    files: list[Path] = []
    for name in CONFIG_FILES:
        p = DATA_ROOT / name
        if p.exists():
            files.append(p)
        if name == "record-hashes.json":
            for sub in DATA_ROOT.iterdir():
                if sub.is_dir():
                    rh = sub / name
                    if rh.exists():
                        files.append(rh)
    for dirname in CONFIG_DIRS:
        d = DATA_ROOT / dirname
        if d.exists() and d.is_dir():
            for f in d.rglob("*"):
                if f.is_file():
                    files.append(f)
    return files







def _should_exclude_dir(dirname: str, alla_radice: bool = True) -> bool:
    ""



    if dirname in EXCLUDE_DIR_BASENAMES:
        return True
    for prefix in EXCLUDE_DIR_PREFIXES if alla_radice else ():
        if dirname.startswith(prefix):
            return True
    for suffix in EXCLUDE_DIR_SUFFIXES:
        if dirname.endswith(suffix):
            return True
    return False


def _should_exclude_file(basename: str) -> bool:
    ""
    if basename in EXCLUDE_FILE_NAMES:
        return True
    for suffix in EXCLUDE_FILE_SUFFIXES:
        if basename.endswith(suffix):
            return True
    if _BLOAT_RE.search(basename):
        return True
    return False


def _is_excluded_sbk_root(rel_dir: str) -> bool:
    ""
    for excl in EXCLUDE_DIRS_SBK_DATA:
        if rel_dir == excl or rel_dir.startswith(excl + "/"):
            return True
    return False



def _should_exclude(member_name: str) -> bool:
    ""
    for excl_dir in EXCLUDE_DIRS_SBK_DATA:
        if member_name.startswith(excl_dir + "/") or member_name == excl_dir:
            return True
    if any(part in EXCLUDE_DIR_BASENAMES for part in member_name.split("/")):
        return True
    base = os.path.basename(member_name)
    if _should_exclude_file(base):
        return True
    return False


def _tar_filter(tarinfo: tarfile.TarInfo) -> tarfile.TarInfo | None:
    ""
    rel = tarinfo.name
    if rel == ".":
        return tarinfo
    if rel.startswith("./"):
        rel = rel[2:]
    if _should_exclude(rel):
        return None
    return tarinfo







class ChiaveNonDisponibile(RuntimeError):
    ""


def impronta_chiave(passphrase: str) -> str:
    ""
    return hmac.new(passphrase.encode(), IMPRONTA_ETICHETTA, hashlib.sha256).hexdigest()[:16]


# The key lives only in your Keychain: SBK writes no other copy. These are the commands you run
# yourself to keep an offline copy (it prints the key) and to put that copy back on a new machine.
EXPORT_KEY_HINT = f"uv run python -c \"import keyring; print(keyring.get_password('{ENC_SERVICE}', '{ENC_ACCOUNT}'))\""
IMPORT_KEY_HINT = (
    'uv run python -c "import getpass, keyring; '
    f"keyring.set_password('{ENC_SERVICE}', '{ENC_ACCOUNT}', getpass.getpass('key: '))\""
)


def _ultima_impronta(destination: Path) -> str | None:
    ""
    if not destination.exists():
        return None
    for m in sorted(destination.glob("sbk-*.manifest.json"), reverse=True):
        try:
            imp = json.loads(m.read_text()).get("impronta_chiave")
        except (OSError, ValueError):
            continue
        if imp:
            return imp
    return None


def _ensure_encryption_key(destination: Path | None = None) -> str:
    ""







    try:
        key = get_secret(ENC_SERVICE, ENC_ACCOUNT)
    except SegretoNonLeggibile as e:



        raise ChiaveNonDisponibile(str(e)) from e
    if key:
        attesa = _ultima_impronta(destination) if destination is not None else None
        if attesa and impronta_chiave(key) != attesa:
            raise ChiaveNonDisponibile(
                f"the key in the Keychain has fingerprint {impronta_chiave(key)}, the last archive {attesa}: "
                "I will not write archives with a different key. Put your offline copy of the key back in "
                f"the Keychain: {IMPORT_KEY_HINT}"
            )
        return key

    esistenti = (
        sorted(destination.glob("sbk-*.tar.gz.enc"))
        if destination is not None and destination.exists()
        else []
    )
    if esistenti:
        raise ChiaveNonDisponibile(
            f"backup key not readable from the Keychain ({ENC_SERVICE}/{ENC_ACCOUNT}), but there are "
            f"{len(esistenti)} encrypted archives: I will not generate a new one (the existing archives "
            f"would become unreadable). Put your offline copy of the key back in the Keychain: {IMPORT_KEY_HINT}"
        )

    log.info("No encryption key and no archive anywhere: generating the first one")
    raw = subprocess.run(["openssl", "rand", "-base64", "32"], capture_output=True, text=True)
    if raw.returncode != 0:
        raise RuntimeError("openssl rand failed -- cannot generate encryption key")
    key = raw.stdout.strip()

    set_secret(ENC_SERVICE, ENC_ACCOUNT, key)
    if get_secret(ENC_SERVICE, ENC_ACCOUNT) != key:
        # container mode stores nothing, and a key kept nowhere would make every archive unreadable
        raise ChiaveNonDisponibile(
            f"the new backup key could not be stored in the Keychain ({ENC_SERVICE}/{ENC_ACCOUNT}). "
            "In container mode set SBK_BACKUP_ENC_KEY to a key you keep yourself (e.g. openssl rand -base64 32)"
        )
    log.info(
        "Encryption key saved to the Keychain (%s/%s), fingerprint %s. It is the only copy: keep one "
        "offline yourself, printed by: %s",
        ENC_SERVICE,
        ENC_ACCOUNT,
        impronta_chiave(key),
        EXPORT_KEY_HINT,
    )
    return key







def _derive_keys(passphrase: str, salt: bytes) -> tuple[bytes, bytes]:
    ""
    from cryptography.hazmat.primitives import hashes as c_hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    kdf = PBKDF2HMAC(
        algorithm=c_hashes.SHA256(),
        length=64,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    derived = kdf.derive(passphrase.encode("utf-8"))
    return derived[:32], derived[32:]







class _EncryptingWriter:
    ""




    def __init__(self, path: Path, passphrase: str):
        from cryptography.hazmat.primitives import hashes as c_hashes
        from cryptography.hazmat.primitives import hmac as c_hmac
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        self.salt = os.urandom(32)
        self.iv = os.urandom(16)
        enc_key, mac_key = _derive_keys(passphrase, self.salt)

        cipher = Cipher(algorithms.AES(enc_key), modes.CTR(self.iv))
        self._encryptor = cipher.encryptor()
        self._mac = c_hmac.HMAC(mac_key, c_hashes.SHA256())
        self._sha256 = hashlib.sha256()
        self._f = open(path, "wb")  # noqa: SIM115
        self._finalized = False


        header = ENC_MAGIC + ENC_VERSION + self.salt + self.iv
        self._f.write(header)
        self._mac.update(header)

    def write(self, data: bytes) -> int:
        self._sha256.update(data)
        ct = self._encryptor.update(data)
        self._mac.update(ct)
        self._f.write(ct)
        return len(data)

    def flush(self) -> None:
        self._f.flush()

    def tell(self) -> int:
        return self._f.tell()

    def finalize(self) -> str:
        ""
        if self._finalized:
            return self._sha256.hexdigest()
        ct = self._encryptor.finalize()
        if ct:
            self._mac.update(ct)
            self._f.write(ct)
        tag = self._mac.finalize()
        self._f.write(tag)
        self._finalized = True
        return self._sha256.hexdigest()

    def close(self) -> None:
        if not self._finalized:
            self.finalize()
        self._f.close()

    @property
    def plaintext_sha256(self) -> str:
        return self._sha256.hexdigest()







class _DecryptingReader:
    ""

    def __init__(self, path: Path, passphrase: str):
        from cryptography.hazmat.primitives import hashes as c_hashes
        from cryptography.hazmat.primitives import hmac as c_hmac
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        self._f = open(path, "rb")  # noqa: SIM115
        file_size = os.fstat(self._f.fileno()).st_size

        header = self._f.read(ENC_HEADER_SIZE)
        if len(header) < ENC_HEADER_SIZE:
            raise ValueError("File too short for SBKP v2")
        if header[:5] != ENC_MAGIC + ENC_VERSION:
            raise ValueError(f"Not SBKP v2 (magic: {header[:5]!r})")

        salt = header[5:37]
        iv = header[37:53]
        enc_key, mac_key = _derive_keys(passphrase, salt)

        cipher = Cipher(algorithms.AES(enc_key), modes.CTR(iv))
        self._decryptor = cipher.decryptor()
        self._mac = c_hmac.HMAC(mac_key, c_hashes.SHA256())
        self._mac.update(header)

        self._ct_remaining = file_size - ENC_HEADER_SIZE - ENC_HMAC_SIZE
        if self._ct_remaining < 0:
            raise ValueError("File too short: no ciphertext")
        self._finalized_decryptor = False

    def read(self, size: int = -1) -> bytes:
        if self._ct_remaining <= 0:
            return b""
        if size < 0:
            size = self._ct_remaining
        to_read = min(size, self._ct_remaining)
        chunk = self._f.read(to_read)
        if not chunk:
            return b""
        self._ct_remaining -= len(chunk)
        self._mac.update(chunk)
        plaintext = self._decryptor.update(chunk)
        if self._ct_remaining <= 0 and not self._finalized_decryptor:
            final = self._decryptor.finalize()
            if final:
                plaintext += final
            self._finalized_decryptor = True
        return plaintext

    def verify(self) -> bool:
        ""
        from cryptography.exceptions import InvalidSignature

        stored_tag = self._f.read(ENC_HMAC_SIZE)
        if len(stored_tag) != ENC_HMAC_SIZE:
            log.error("HMAC tag missing or truncated")
            return False
        try:
            self._mac.verify(stored_tag)
            return True
        except InvalidSignature:
            log.error("HMAC verification FAILED")
            return False

    def close(self) -> None:
        self._f.close()

    def readable(self) -> bool:
        return True

    def writable(self) -> bool:
        return False

    def seekable(self) -> bool:
        return False







def _verify_encrypted_archive(
    enc_path: Path,
    expected_sha256: str,
    passphrase: str,
) -> tuple[bool, str]:
    ""
    try:
        reader = _DecryptingReader(enc_path, passphrase)
    except Exception as e:
        return False, f"Cannot open archive: {e}"
    sha = hashlib.sha256()
    try:
        chunk_size = 4 * 1024 * 1024
        while True:
            chunk = reader.read(chunk_size)
            if not chunk:
                break
            sha.update(chunk)
            _batti()
        if not reader.verify():
            return False, "HMAC verification failed"
        actual = sha.hexdigest()
        if actual != expected_sha256:
            return False, (
                f"SHA-256 mismatch: expected {expected_sha256[:16]}..., got {actual[:16]}..."
            )
        return True, "OK"
    except Exception as e:
        return False, f"Verification error: {e}"
    finally:
        reader.close()


def _verify_archive_gzip(archive_path: Path) -> bool:
    ""
    try:
        result = subprocess.run(
            ["gzip", "-t", str(archive_path)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            log.error("gzip -t: %s", (result.stderr or "").strip())
        return result.returncode == 0
    except Exception as e:
        log.warning("Could not run gzip -t on %s: %s", archive_path, e)
        return False



_verify_archive = _verify_archive_gzip


def _sha256_file(path: Path) -> str:
    ""




    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
            _batti()
    return h.hexdigest()



_sha256 = _sha256_file







def _check_disk_guard(
    destination: Path,
    estimated_bytes: int,
    ratio: float,
    skip: bool = False,
    liberabili: int = 0,
) -> tuple[bool, str]:
    ""









    gb = 1024**3
    usage = shutil.disk_usage(destination)
    free_vero = usage.free
    liberabili = max(int(liberabili or 0), 0)
    free = free_vero + liberabili
    total = usage.total
    needed_ratio = int(estimated_bytes * ratio)
    after_backup = free - estimated_bytes

    issues: list[str] = []
    pavimento = _pavimento_vero(total)
    if liberabili and free_vero - estimated_bytes < pavimento:
        issues.append(
            f"write: {free_vero / gb:.1f} GB really free, the write needs {estimated_bytes / gb:.1f} GB "
            f"plus the floor of {pavimento / gb:.1f} GB before the rotation removes the archives with the yes"
        )
    if after_backup < needed_ratio:
        issues.append(
            f"ratio: {free / gb:.1f} GB free, need {needed_ratio / gb:.1f} GB "
            f"({ratio:.0%} of {estimated_bytes / gb:.1f} GB)"
        )
    if after_backup < MIN_FREE_ABS_BYTES:
        issues.append(
            f"absolute: {after_backup / gb:.1f} GB would remain, "
            f"min {MIN_FREE_ABS_BYTES / gb:.0f} GB"
        )
    if total > 0 and after_backup / total < MIN_FREE_PERCENT:
        pct = after_backup / total * 100
        issues.append(f"percent: {pct:.1f}% would remain, min {MIN_FREE_PERCENT * 100:.0f}%")

    contati = (
        f" (counting {liberabili / gb:.1f} GB of archives with the yes that the rotation removes after the run, "
        f"{free_vero / gb:.1f} GB really free)"
        if liberabili
        else ""
    )
    if issues and not skip:
        return False, (
            "Insufficient free space. "
            + "; ".join(issues)
            + contati
            + ". Pass --skip-space-check to override."
        )
    return True, (
        f"Free space OK: {free / gb:.1f} GB free, "
        f"~{estimated_bytes / gb:.1f} GB needed, "
        f"{after_backup / gb:.1f} GB would remain" + contati
    )



_check_free_space = _check_disk_guard


def _spazio_richiesto(total: int, estimated_bytes: int, ratio: float) -> int:
    ""





    floor = max(int(estimated_bytes * ratio), MIN_FREE_ABS_BYTES, int(total * MIN_FREE_PERCENT))
    return estimated_bytes + floor


def _pavimento_vero(total: int) -> int:
    ""


    return max(MIN_FREE_ABS_BYTES, int(total * MIN_FREE_PERCENT))


def _spazio_richiesto_col_si(
    total: int, estimated_bytes: int, ratio: float, liberabili: int
) -> int:
    ""


    need = _spazio_richiesto(total, estimated_bytes, ratio)
    liberabili = max(int(liberabili or 0), 0)
    if not liberabili:
        return need
    return max(need - liberabili, estimated_bytes + _pavimento_vero(total))




CONTATI_DEL_TIPO = ", archives {tipo}"


def _motivo_spazio(
    destination: Path,
    estimated_bytes: int,
    ratio: float,
    liberabili: int = 0,
    tipo: str = "",
) -> str:
    ""




    gb = 1024**3
    try:
        usage = shutil.disk_usage(destination)
    except OSError:
        return f"not enough free disk (raw estimate {estimated_bytes / gb:.1f} GiB)"
    need = _spazio_richiesto_col_si(usage.total, estimated_bytes, ratio, liberabili)
    contati = (
        f", counting {liberabili / gb:.1f} GiB of archives with the yes that the rotation removes"
        + (CONTATI_DEL_TIPO.format(tipo=tipo) if tipo else "")
        if liberabili
        else ""
    )
    return (
        f"not enough free disk: {usage.free / gb:.1f} GiB free, guard needs {need / gb:.1f} GiB "
        f"(raw estimate {estimated_bytes / gb:.1f} GiB{contati})"
    )


def _esito(outcome: str, detail: str = "") -> None:
    ""









    try:
        from jb_auto import esito

        esito(outcome, detail)
    except Exception:  # noqa: BLE001 -- the ledger must never break the backup
        pass







def _walk_source(
    source_root: Path,
    prefix: str,
    tar: tarfile.TarFile | None,
    *,
    root_excl: frozenset[str] | None = None,
    transcript_only: bool = False,
) -> dict:
    ""



    root_excl = root_excl or frozenset()
    stats: dict = {
        "prefix": prefix,
        "root": str(source_root),
        "files": 0,
        "bytes": 0,
        "excluded_files": 0,
        "excluded_dirs": 0,
        "vanished": 0,
        "errors": 0,
        "symlinks": 0,
    }

    if not source_root.exists():
        log.warning("Source does not exist: %s", source_root)
        return stats

    for dirpath, dirnames, filenames in os.walk(str(source_root), followlinks=False):
        rel_dir = os.path.relpath(dirpath, str(source_root))
        if rel_dir == ".":
            rel_dir = ""


        if rel_dir and root_excl:
            if _is_excluded_sbk_root(rel_dir):
                dirnames.clear()
                stats["excluded_dirs"] += 1
                continue


        new_dirs: list[str] = []
        for d in sorted(dirnames):
            full_d = os.path.join(dirpath, d)
            try:
                if os.path.islink(full_d):
                    stats["symlinks"] += 1
                    continue
            except OSError:
                continue
            if _should_exclude_dir(d, alla_radice=not rel_dir and bool(root_excl)):
                stats["excluded_dirs"] += 1
                continue
            new_dirs.append(d)
        dirnames[:] = new_dirs

        for fname in sorted(filenames):
            if transcript_only and not fname.endswith(TRANSCRIPT_EXT):
                continue

            if _should_exclude_file(fname):
                stats["excluded_files"] += 1
                continue

            full = os.path.join(dirpath, fname)
            rel = os.path.relpath(full, str(source_root))
            arcname = f"{prefix}/{rel}"

            try:
                lst = os.lstat(full)

                if stat_mod.S_ISLNK(lst.st_mode):
                    stats["symlinks"] += 1
                    continue
                if not stat_mod.S_ISREG(lst.st_mode):
                    continue

                if tar is not None:
                    tar.add(full, arcname=arcname, recursive=False)

                stats["files"] += 1
                stats["bytes"] += lst.st_size

            except FileNotFoundError:
                stats["vanished"] += 1
                log.warning("File vanished: %s/%s", prefix, rel)
            except OSError as e:
                stats["errors"] += 1
                log.warning("Cannot read %s/%s: %s", prefix, rel, e)

    return stats


def _estimate_sources(
    sources: list[tuple[str, Path]],
    with_transcripts: bool = False,
) -> tuple[int, list[dict]]:
    ""
    all_stats: list[dict] = []
    total_bytes = 0

    for prefix, root in sources:
        root_excl = EXCLUDE_DIRS_SBK_DATA if prefix == "sbk-data" else None
        st = _walk_source(root, prefix, tar=None, root_excl=root_excl)
        all_stats.append(st)
        total_bytes += st["bytes"]

    if with_transcripts:
        tp, tr = TRANSCRIPT_SOURCE
        st = _walk_source(tr, tp, tar=None, transcript_only=True)
        all_stats.append(st)
        total_bytes += st["bytes"]

    return total_bytes, all_stats







def _write_manifest(
    manifest_path: Path,
    all_stats: list[dict],
    archive_sha256: str,
    duration_s: float,
    encrypted: bool,
    with_transcripts: bool,
    impronta: str | None = None,
    verificato: bool | None = None,
    extra: dict | None = None,
) -> None:
    ""




    sources: dict = {}




    totals = {
        "files": 0,
        "bytes": 0,
        "excluded": 0,
        "vanished": 0,
        "unreadable": 0,
        "symlinks": 0,
    }

    for st in all_stats:
        sources[st["prefix"]] = {
            "files": st["files"],
            "bytes": st["bytes"],
            "excluded_files": st["excluded_files"],
            "excluded_dirs": st["excluded_dirs"],
            "vanished": st["vanished"],
            "unreadable": st.get("errors", 0),
            "symlinks": st["symlinks"],
        }
        totals["files"] += st["files"]
        totals["bytes"] += st["bytes"]
        totals["excluded"] += st["excluded_files"] + st["excluded_dirs"]
        totals["vanished"] += st["vanished"]
        totals["unreadable"] += st.get("errors", 0)
        totals["symlinks"] += st["symlinks"]
        if st.get("attesi"):
            sources[st["prefix"]]["illeggibili_attesi"] = st["attesi"]



    attesi = sum(st.get("attesi", 0) for st in all_stats)

    manifest = {
        "version": SCRIPT_VERSION,
        "timestamp": datetime.now(UTC).isoformat(),
        "encrypted": encrypted,
        "with_transcripts": with_transcripts,
        "archive_sha256": archive_sha256,
        "sources": sources,
        "totals": totals,
        "duration_seconds": round(duration_s, 1),
    }
    if impronta:
        manifest["impronta_chiave"] = impronta
    if verificato is not None:
        manifest["verificato"] = verificato
    if attesi:
        manifest["illeggibili_attesi"] = {"file": attesi, "motivo": MOTIVO_ILLEGGIBILI_ATTESI}
    if extra:
        manifest.update(extra)

    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    try:
        os.chmod(manifest_path, 0o600)
    except OSError:
        pass







def _tighten_permissions(destination: Path) -> None:
    ""
    try:
        os.chmod(destination, 0o700)
    except OSError as e:
        log.warning("Could not chmod 0700 %s: %s", destination, e)
    for pattern in (
        "sbk-*.tar.gz",
        "sbk-*.tar.gz.enc",
        "sbk-*.manifest.json",
        "sbk-*.prova.json",
    ):
        for f in destination.glob(pattern):
            try:
                os.chmod(f, 0o600)
            except OSError as e:
                log.warning("Could not chmod 0600 %s: %s", f, e)







def _self_check_encryption() -> bool:
    ""
    test_key = "sbk-selfcheck-not-a-real-secret"
    tmpdir = Path(tempfile.mkdtemp(prefix="sbk-selfcheck-"))
    try:
        fixture = tmpdir / "fixture.tar.gz"
        with tarfile.open(str(fixture), "w:gz") as tar:
            data_file = tmpdir / "test.txt"
            data_file.write_text("self-check fixture data " * 100)
            tar.add(str(data_file), arcname="test.txt")

        plaintext_sha = _sha256_file(fixture)

        enc_path = tmpdir / "fixture.tar.gz.enc"
        writer = _EncryptingWriter(enc_path, test_key)
        with open(fixture, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                writer.write(chunk)
        pt_sha = writer.finalize()
        writer.close()

        if pt_sha != plaintext_sha:
            log.error("Self-check: SHA mismatch after encrypt")
            return False

        ok, msg = _verify_encrypted_archive(enc_path, pt_sha, test_key)
        if not ok:
            log.error("Self-check verify failed: %s", msg)
            return False

        restore_dir = tmpdir / "restored"
        restore_dir.mkdir()
        reader = _DecryptingReader(enc_path, test_key)
        try:
            with tarfile.open(mode="r|gz", fileobj=reader) as tar:
                tar.extractall(str(restore_dir), filter="data")
            if not reader.verify():
                log.error("Self-check: HMAC failed during restore")
                return False
        finally:
            reader.close()

        if not (restore_dir / "test.txt").exists():
            log.error("Self-check: restored file missing")
            return False

        return True
    except Exception as e:
        log.error("Self-check error: %s", e)
        return False
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)







def do_backup(
    destination: Path,
    config_only: bool = False,
    keep: int = DEFAULT_KEEP,
    dry_run: bool = False,
    min_free_ratio: float = DEFAULT_MIN_FREE_RATIO,
    skip_space_check: bool = False,
    verify: bool = True,
    encrypt: bool = True,
    with_transcripts: bool = False,
    livello: int | None = None,
    per_drive: bool = False,
) -> Path | None:
    ""



    destination.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(UTC).strftime("%Y-%m-%d-%H%M%S")
    suffix = "config" if config_only else "full"

    if livello is not None:
        if not dry_run and not acquire_pid_lock("sb-backup", logger=log):
            log.warning(
                F(
                    "Un altro backup e' in corso: esco senza fare niente (lock sb-backup)",
                    "Another backup is running: exiting without doing anything (lock sb-backup)",
                )
            )
            _esito(
                "nothing",
                F(
                    "un altro backup e' in corso (lock sb-backup)",
                    "another backup is running (lock sb-backup)",
                ),
            )
            return None
        try:
            return _do_level_backup(
                destination,
                livello,
                per_drive,
                ts,
                keep,
                min_free_ratio,
                skip_space_check,
                verify,
                dry_run=dry_run,
            )
        finally:
            if not dry_run:
                release_pid_lock("sb-backup")


    if config_only:
        files = _collect_config_files()
        if not files:
            log.warning("No config files found")
            _esito("failed", "config backup: no config files found")
            return None
        if dry_run:
            log.info("[dry-run] Config files: %d", len(files))
            for f in sorted(files):
                log.info("  %s", f.relative_to(DATA_ROOT))
            _esito("nothing", "dry run")
            return None

        archive_path = destination / f"sbk-{suffix}-{ts}.tar.gz"
        log.info("Creating config backup: %s", archive_path)
        with tarfile.open(str(archive_path), "w:gz") as tar:
            for f in files:
                tar.add(str(f), arcname=str(f.relative_to(DATA_ROOT)))
        log.info(
            "Config backup complete: %.1f MB, %d files",
            archive_path.stat().st_size / (1024 * 1024),
            len(files),
        )
        _tighten_permissions(destination)
        _rotate_backups(destination, suffix, keep, dry_run=False)
        _esito(
            "ok",
            f"config backup: {archive_path.stat().st_size / (1024 * 1024):.1f} MB, "
            f"{len(files)} files",
        )
        return archive_path


    if not dry_run:

        if not acquire_pid_lock("sb-backup", logger=log):
            log.warning(
                F(
                    "Un altro backup e' in corso: esco senza fare niente (lock sb-backup)",
                    "Another backup is running: exiting without doing anything (lock sb-backup)",
                )
            )
            _esito(
                "nothing",
                F(
                    "un altro backup e' in corso (lock sb-backup)",
                    "another backup is running (lock sb-backup)",
                ),
            )
            return None
        try:
            return _do_full_backup(
                destination,
                suffix,
                ts,
                keep,
                min_free_ratio,
                skip_space_check,
                verify,
                encrypt,
                with_transcripts,
            )
        finally:
            release_pid_lock("sb-backup")
    return _do_full_backup(
        destination,
        suffix,
        ts,
        keep,
        min_free_ratio,
        skip_space_check,
        verify,
        encrypt,
        with_transcripts,
        dry_run=True,
    )


class _Interrotto(BaseException):
    ""


def _parziali(destination: Path) -> list[Path]:
    return sorted(destination.glob(f"sbk-*{SUFFISSO_PARZIALE}"))


def _scrivi_cifrato(
    destination: Path,
    archive_name: str,
    passphrase: str,
    riempi: Callable[[tarfile.TarFile], list[dict]],
    verify: bool,
    compressione: int = COMPRESSIONE_DI_SEMPRE,
) -> tuple[Path, list[dict], str] | None:
    ""



    gb = 1024**3
    final_path = destination / archive_name
    archive_path = destination / (archive_name + SUFFISSO_PARZIALE)

    def _su_sigterm(_signum, _frame):
        raise _Interrotto()

    precedente = signal.signal(signal.SIGTERM, _su_sigterm)
    writer = _EncryptingWriter(archive_path, passphrase)
    try:
        with tarfile.open(mode="w|gz", fileobj=writer, compresslevel=compressione) as tar:
            stats = riempi(tar)
        plaintext_sha = writer.finalize()
    except BaseException:
        writer.close()
        archive_path.unlink(missing_ok=True)
        log.error(
            F("Backup interrotto: parziale tolto (%s)", "Backup interrupted: partial removed (%s)"),
            archive_path.name,
        )
        raise
    finally:
        signal.signal(signal.SIGTERM, precedente)

    writer.close()
    log.info("Encrypted backup written: %.1f GB", archive_path.stat().st_size / gb)

    if verify:
        log.info("Verifying (streaming decrypt + SHA-256)...")
        ok, vmsg = _verify_encrypted_archive(archive_path, plaintext_sha, passphrase)
        if ok:
            log.info("Integrity check passed")
        else:
            log.error("Integrity check FAILED: %s", vmsg)
            log.error("Removing corrupt archive; rotation skipped")
            archive_path.unlink(missing_ok=True)
            _esito(
                "failed",
                f"integrity check failed ({vmsg}): new archive removed, old backups kept",
            )
            return None

    archive_sha256 = _sha256_file(archive_path)
    os.replace(archive_path, final_path)
    return final_path, stats, archive_sha256


def _do_full_backup(
    destination: Path,
    suffix: str,
    ts: str,
    keep: int,
    min_free_ratio: float,
    skip_space_check: bool,
    verify: bool,
    encrypt: bool,
    with_transcripts: bool,
    dry_run: bool = False,
) -> Path | None:
    start_time = time.monotonic()
    sources = list(SOURCES)
    gb = 1024**3

    log.info("Estimating backup size...")
    total_bytes, est_stats = _estimate_sources(sources, with_transcripts)

    if dry_run:
        ok, msg = _check_disk_guard(destination, total_bytes, min_free_ratio)
        log.info("[dry-run] Estimated source: %.1f GB", total_bytes / gb)
        for st in est_stats:
            log.info(
                "[dry-run]   %s: %d files, %.2f GB, %d excluded, %d symlinks",
                st["prefix"],
                st["files"],
                st["bytes"] / gb,
                st["excluded_files"] + st["excluded_dirs"],
                st["symlinks"],
            )
        log.info("[dry-run] Disk guard: %s -- %s", "PASS" if ok else "FAIL", msg)
        log.info(
            "[dry-run] Encryption: %s",
            "AES-256-CTR + HMAC-SHA256" if encrypt else "disabled",
        )
        if not with_transcripts:
            tp, tr = TRANSCRIPT_SOURCE
            tst = _walk_source(tr, tp, tar=None, transcript_only=True)
            if tst["files"] > 0:
                log.info(
                    "[dry-run] Transcripts (--with-transcripts): %d files, %.1f MB",
                    tst["files"],
                    tst["bytes"] / (1024 * 1024),
                )
        _esito("nothing", "dry run")
        return None


    ok, msg = _check_disk_guard(destination, total_bytes, min_free_ratio, skip=skip_space_check)
    if not ok:
        log.error(msg)
        _esito("failed", _motivo_spazio(destination, total_bytes, min_free_ratio))
        return None
    log.info(msg)


    vecchi_parziali = _parziali(destination)
    if vecchi_parziali:
        log.warning(
            F(
                "Parziali di giri interrotti in %s: %s (%.1f GiB), da togliere a mano",
                "Partials from interrupted runs in %s: %s (%.1f GiB), remove by hand",
            ),
            destination,
            ", ".join(p.name for p in vecchi_parziali),
            sum(p.stat().st_size for p in vecchi_parziali) / gb,
        )


    impronta = None
    if encrypt:
        archive_name = f"sbk-{suffix}-{ts}.tar.gz.enc"
        try:
            passphrase = _ensure_encryption_key(destination)
        except ChiaveNonDisponibile as e:
            log.error("%s", e)
            _esito("failed", f"key: {e}")
            return None
        impronta = impronta_chiave(passphrase)

        log.info(
            F(
                "Creating encrypted backup: %s (impronta chiave %s)",
                "Creating encrypted backup: %s (key fingerprint %s)",
            ),
            destination / archive_name,
            impronta,
        )
        scritto = _scrivi_cifrato(
            destination,
            archive_name,
            passphrase,
            lambda tar: _add_all_sources(tar, sources, with_transcripts),
            verify,
        )
        if scritto is None:
            return None
        archive_path, actual_stats, archive_sha256 = scritto

    else:
        archive_name = f"sbk-{suffix}-{ts}.tar.gz"
        archive_path = destination / archive_name

        log.info("Creating plaintext backup: %s", archive_path)


        avviso = "Archive is NOT encrypted -- sensitive roots in cleartext"
        log.warning(avviso)

        with tarfile.open(str(archive_path), "w:gz") as tar:
            actual_stats = _add_all_sources(tar, sources, with_transcripts)

        if verify:
            if _verify_archive_gzip(archive_path):
                log.info("Integrity check passed: %s", archive_path.name)
            else:
                log.error("Integrity check FAILED: %s", archive_path.name)
                log.error("Removing corrupt archive; rotation skipped")
                archive_path.unlink(missing_ok=True)
                _esito(
                    "failed", "integrity check failed (gzip): new archive removed, old backups kept"
                )
                return None

        archive_sha256 = _sha256_file(archive_path)


    _tighten_permissions(destination)

    duration = time.monotonic() - start_time
    manifest_path = Path(str(archive_path) + ".manifest.json")
    _write_manifest(
        manifest_path,
        actual_stats,
        archive_sha256,
        duration,
        encrypt,
        with_transcripts,
        impronta=impronta,
        verificato=verify,
    )
    log.info("Manifest: %s", manifest_path.name)

    ruotato = _rotate_backups(
        destination, suffix, keep, dry_run=False, encrypted=encrypt, nuovo=archive_path
    )

    total_files = sum(s["files"] for s in actual_stats)
    total_vanished = sum(s["vanished"] for s in actual_stats)
    total_unreadable = sum(s.get("errors", 0) for s in actual_stats)
    size_gb = archive_path.stat().st_size / gb
    log.info(
        "Backup complete: %d files, %.1f GB, %d vanished, %d unreadable, %.0fs",
        total_files,
        size_gb,
        total_vanished,
        total_unreadable,
        duration,
    )
    riepilogo = _riepilogo_ok(size_gb, total_files, total_unreadable, total_vanished)
    if not ruotato:
        riepilogo += F(
            "; rotazione saltata per calo di dimensione (vedi log)",
            "; rotation skipped due to size drop (see log)",
        )
    if total_unreadable:


        _esito(
            "failed",
            riepilogo
            + F(
                f"; {total_unreadable} file illeggibili, vedi log",
                f"; {total_unreadable} unreadable files, see log",
            ),
        )
        return archive_path
    _esito("ok", riepilogo)
    return archive_path


def _riepilogo_ok(size_gb: float, files: int, unreadable: int, vanished: int) -> str:
    ""
    out = f"{size_gb:.1f} GiB, {files} files, {unreadable} unreadable"
    if vanished:
        out += f", {vanished} vanished"
    return out


def _add_all_sources(
    tar: tarfile.TarFile,
    sources: list[tuple[str, Path]],
    with_transcripts: bool,
) -> list[dict]:
    ""
    gb = 1024**3
    actual_stats: list[dict] = []
    for prefix, root in sources:
        root_excl = EXCLUDE_DIRS_SBK_DATA if prefix == "sbk-data" else None
        st = _walk_source(root, prefix, tar, root_excl=root_excl)
        actual_stats.append(st)
        log.info(
            "  %s: %d files (%.1f GB), %d vanished",
            prefix,
            st["files"],
            st["bytes"] / gb,
            st["vanished"],
        )
    if with_transcripts:
        tp, tr = TRANSCRIPT_SOURCE
        st = _walk_source(tr, tp, tar, transcript_only=True)
        actual_stats.append(st)
        log.info(
            "  %s: %d files (%.1f MB)",
            tp,
            st["files"],
            st["bytes"] / (1024 * 1024),
        )
    return actual_stats







REPO_NON_TRACCIATO_MAX = 50 * 1024**2

PREFISSI_LIVELLO = {"memoria-claude": "claude-memory", "sessioni-claude": "transcripts"}


ANCHE_A_MANO = False


_GIRO_ROSSO = False
USCITA_ROSSO = 3

PREFISSO_CARTELLE = "cartelle-illeggibili"

MOTIVO_ILLEGGIBILI_ATTESI = "permessi_che_nessuno_legge_in_un_banco_ricostruibile"



BATTITO_OGNI = 2000
BATTITO_MIN_S = 30.0




MEMBRI_IN_MEMORIA = 10000


def _svuota_membri(tar: tarfile.TarFile) -> None:
    ""
    if len(tar.members) >= MEMBRI_IN_MEMORIA:
        tar.members.clear()


_BATTITO_ULTIMO = [0.0]


def _batti() -> None:
    ""
    adesso = time.monotonic()
    if adesso - _BATTITO_ULTIMO[0] < BATTITO_MIN_S:
        return
    _BATTITO_ULTIMO[0] = adesso
    try:
        cartella = str(Path(__file__).resolve().parents[1] / "jobs")
        if cartella not in sys.path:
            sys.path.insert(0, cartella)
        import jb_model

        jb_model.batti("com.sbk.backup")

    except Exception:  # noqa: BLE001
        pass


def _conta(conti: dict | None, radice: str | None) -> None:
    if conti is not None and radice is not None:
        conti[radice] = conti.get(radice, 0) + 1


def _giudice():
    ""

    cartella = str(Path(__file__).resolve().parent)
    if cartella not in sys.path:
        sys.path.insert(0, cartella)
    import sb_backup_giudice

    return sb_backup_giudice


def _sb_livelli():
    ""
    cartella = str(Path(__file__).resolve().parent)
    if cartella not in sys.path:
        sys.path.insert(0, cartella)
    import sb_livelli

    return sb_livelli



_CONTI_WORKTREE: dict | None = None
_CONTI_DIARI: dict | None = None

PREFISSO_WORKTREE = "repo-worktree"


def _sb_backup_worktree():
    ""
    cartella = str(Path(__file__).resolve().parent)
    if cartella not in sys.path:
        sys.path.insert(0, cartella)
    import sb_backup_worktree

    return sb_backup_worktree



PREFISSO_PROGETTI = "repo-progetti"


BASE_PROGETTI: Path | None = None
_CONTI_PROGETTI: dict | None = None


def _base_progetti() -> Path:
    return BASE_PROGETTI if BASE_PROGETTI is not None else REPO_DIR.parent


def _sb_backup_progetti():
    ""
    cartella = str(Path(__file__).resolve().parent)
    if cartella not in sys.path:
        sys.path.insert(0, cartella)
    import sb_backup_progetti

    return sb_backup_progetti


def _progetti(cartella_tmp: Path | None, righe: list | None = None) -> tuple[list, dict]:
    ""
    try:
        bp = _sb_backup_progetti()
        return bp.raccogli(
            _base_progetti(),
            cartella_tmp,
            escludi=frozenset({REPO_DIR.name}),
            escludi_dir=frozenset(_sb_livelli().DIR_ESCLUSE),
            al_passo=_batti,
            righe=righe,
        )

    except Exception as e:  # noqa: BLE001
        log.error(
            F("Repo dei progetti non copiati: %s", "Project repos not copied: %s"), type(e).__name__
        )
        return [], {"errore": type(e).__name__}


def _aggiungi_progetti(tar: tarfile.TarFile, cartella_tmp: Path, stats: dict) -> dict:
    ""

    voci, conti = _progetti(cartella_tmp)
    if voci:
        _copia_progetti(tar, voci, conti, stats)



    if any(
        conti.get(k)
        for k in ("bundle_non_riusciti", "non_letti", "errore", "stash_non_letti", "file_non_letti")
    ):
        log.warning(
            F(
                "Repo dei progetti rimasti fuori: %d bundle non riusciti, %d repo o copie non letti, %d voci dello stash "
                "non lette, %d file non entrati%s: quello che manca non e' in questa copia",
                "Project repos left out: %d bundles failed, %d repos or copies not read, %d stash entries "
                "not read, %d files not added%s: what is missing is not in this copy",
            ),
            conti.get("bundle_non_riusciti", 0),
            conti.get("non_letti", 0),
            conti.get("stash_non_letti", 0),
            conti.get("file_non_letti", 0),
            F(f", errore {conti['errore']}", f", error {conti['errore']}")
            if conti.get("errore")
            else "",
        )
    return conti


def _copia_progetti(tar: tarfile.TarFile, voci: list, conti: dict, stats: dict) -> None:
    st = stats.setdefault(PREFISSO_PROGETTI, _stats_vuote(PREFISSO_PROGETTI, _base_progetti()))
    for arcname, p in voci:
        try:
            tar.add(str(p), arcname=arcname, recursive=False)
            st["files"] += 1
            st["bytes"] += p.stat().st_size
        except FileNotFoundError:
            st["vanished"] += 1
        except OSError:
            conti["file_non_letti"] = conti.get("file_non_letti", 0) + 1
    log.info(
        F(
            "  repo dei progetti: %d letti su %d, %d con bundle (%d commit), %d alberi con lavoro, %d non letti",
            "  project repos: %d read of %d, %d with a bundle (%d commits), %d trees with work, %d not read",
        ),
        conti.get("letti", 0),
        conti.get("repo", 0),
        conti.get("con_bundle", 0),
        conti.get("commit", 0),
        conti.get("con_lavoro", 0),
        conti.get("non_letti", 0),
    )


def _aggiungi_worktree(tar: tarfile.TarFile, cartella_tmp: Path, stats: dict) -> dict:
    ""

    try:
        wt = _sb_backup_worktree()
        voci, conti = wt.raccogli(REPO_DIR, cartella_tmp)

    except Exception as e:  # noqa: BLE001
        log.error(F("Worktree non copiati: %s", "Worktrees not copied: %s"), type(e).__name__)
        return {"errore": type(e).__name__}
    if not voci:
        return conti
    st = stats.setdefault(wt.PREFISSO, _stats_vuote(wt.PREFISSO, REPO_DIR))
    for arcname, p in voci:
        try:
            tar.add(str(p), arcname=arcname, recursive=False)
            st["files"] += 1
            st["bytes"] += p.stat().st_size
        except FileNotFoundError:
            st["vanished"] += 1
        except OSError:
            conti["file_non_letti"] = conti.get("file_non_letti", 0) + 1
    log.info(
        F(
            "  worktree: %d su %d con lavoro non committato, %d non letti, %d file oltre il tetto",
            "  worktrees: %d of %d with uncommitted work, %d not read, %d files over the cap",
        ),
        conti.get("con_lavoro", 0),
        conti.get("alberi", 0),
        conti.get("non_letti", 0),
        conti.get("oltre_il_tetto", 0),
    )
    return conti


def _stats_vuote(prefix: str, root: Path) -> dict:
    return {
        "prefix": prefix,
        "root": str(root),
        "files": 0,
        "bytes": 0,
        "excluded_files": 0,
        "excluded_dirs": 0,
        "vanished": 0,
        "errors": 0,
        "symlinks": 0,
    }


def _voci_livello(livello: int, per_drive: bool, ora: float | None = None):
    ""







    lv = _sb_livelli()
    basi = {f.nome: f.base for f in lv.FUORI}
    for n, (sorgente, p, size, es) in enumerate(
        lv.elenco(
            livello, "drive" if per_drive else "disco", ora, al_passo=_batti, a_mano=ANCHE_A_MANO
        )
    ):
        if n % BATTITO_OGNI == 0:
            _batti()
        if sorgente == "sbk-data":
            prefisso, base = "sbk-data", DATA_ROOT
        else:
            prefisso, base = PREFISSI_LIVELLO.get(sorgente, sorgente), basi[sorgente]
        yield prefisso, base, f"{prefisso}/{os.path.relpath(p, base)}", p, size, es.regola


def radici_vuote_e_sparite(
    stima: dict[str, int], viste: dict[str, int], coperte: dict[str, int]
) -> tuple[list[str], list[str]]:
    ""






    negate = [str(c) for c in _sb_livelli().CARTELLE_ILLEGGIBILI]

    def negata(r: str) -> bool:
        base = str(DATA_ROOT / r)
        return any(c == base or c.startswith(base + os.sep) for c in negate)

    vuote = sorted(
        r for r, n in stima.items() if n and not coperte.get(r) and (viste.get(r) or negata(r))
    )
    sparite = sorted(r for r, n in stima.items() if n and not viste.get(r) and not negata(r))
    return vuote, sparite


def _codice_repo(cartella_tmp: Path) -> tuple[list[tuple[str, Path]], int]:
    ""


    out: list[tuple[str, Path]] = []
    if not (REPO_DIR / ".git").exists():
        log.warning(
            F(
                "Repo SBK non trovato in %s: il codice resta fuori da L1",
                "SBK repo not found in %s: the code stays out of L1",
            ),
            REPO_DIR,
        )
        return out, 0
    git = ["git", "-C", str(REPO_DIR)]
    bundle = cartella_tmp / "sbk.bundle"


    _batti()
    r = subprocess.run(
        [*git, "bundle", "create", str(bundle), "--all"],
        capture_output=True,
        text=True,
        timeout=1800,
    )
    if r.returncode == 0 and bundle.exists():
        out.append(("repo-git/sbk.bundle", bundle))
    else:
        log.error(
            F("git bundle non riuscito: %s", "git bundle failed: %s"),
            (r.stderr or "").strip()[-300:],
        )
    patch = cartella_tmp / "non-committato.patch"



    with open(patch, "wb") as f:
        r = subprocess.run(
            [*git, "diff-index", "-p", "--binary", "--no-renames", "HEAD"],
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=600,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        )
    if r.returncode == 0:
        out.append(("repo-git/non-committato.patch", patch))
    else:
        log.error(
            F(
                "git diff non riuscito: il lavoro non committato resta fuori da L1",
                "git diff failed: the uncommitted work stays out of L1",
            )
        )
    r = subprocess.run(
        [*git, "ls-files", "--others", "--exclude-standard", "-z"],
        capture_output=True,
        timeout=600,
    )
    troppo_grandi = 0
    for rel in r.stdout.decode(errors="surrogateescape").split("\0"):
        if not rel:
            continue
        p = REPO_DIR / rel
        try:
            s = p.lstat()
        except OSError:
            continue
        if not stat_mod.S_ISREG(s.st_mode):
            continue
        if s.st_size > REPO_NON_TRACCIATO_MAX:
            troppo_grandi += 1
            continue
        out.append((f"repo-git/non-tracciati/{rel}", p))
    return out, troppo_grandi


def _aggiungi_livello(
    tar: tarfile.TarFile,
    livello: int,
    per_drive: bool,
    cartella_tmp: Path,
    per_regola: dict,
    per_radice: dict | None = None,
    viste: dict | None = None,
    ora: float | None = None,
) -> list[dict]:
    ""







    global _CONTI_WORKTREE, _CONTI_DIARI, _CONTI_PROGETTI
    _CONTI_WORKTREE = None
    _CONTI_PROGETTI = None
    stats: dict[str, dict] = {}
    lv = _sb_livelli()
    lv.CARTELLE_ILLEGGIBILI.clear()


    try:
        banchi = lv.banchi_ricostruibili()

    except Exception:  # noqa: BLE001
        banchi = ()
    try:
        diari = _sb_backup_worktree().ContaDiari(REPO_DIR)

    except Exception:  # noqa: BLE001
        diari = None
    for prefisso, base, arcname, p, size, regola in _voci_livello(livello, per_drive, ora):
        _svuota_membri(tar)
        st = stats.setdefault(prefisso, _stats_vuote(prefisso, base))
        radice = arcname.split("/")[1] if prefisso == "sbk-data" else None
        _conta(viste, radice)
        lst = None
        try:
            lst = os.lstat(p)
            if stat_mod.S_ISLNK(lst.st_mode):
                tar.add(str(p), arcname=arcname, recursive=False)
                st["symlinks"] += 1
                _conta(per_radice, radice)
                continue
            if not stat_mod.S_ISREG(lst.st_mode):
                _conta(per_radice, radice)
                continue
            tar.add(str(p), arcname=arcname, recursive=False)
            st["files"] += 1
            st["bytes"] += lst.st_size
            if diari is not None:
                diari.vedi(p, lst.st_size)
            c = per_regola.setdefault(regola, [0, 0])
            c[0] += 1
            c[1] += lst.st_size
            _conta(per_radice, radice)
        except FileNotFoundError:
            st["vanished"] += 1
            log.warning("File vanished: %s", arcname)
        except OSError as e:
            if (
                banchi
                and lst is not None
                and lv.illeggibile_atteso(Path(p), lst.st_mode, banchi)
            ):

                st["attesi"] = st.get("attesi", 0) + 1
                log.info(
                    F(
                        "Illeggibile atteso, fuori dall'archivio (permessi che nessuno puo' leggere, in un banco "
                        "ricostruibile): %s",
                        "Expected unreadable file, left out of the archive (permissions nobody can read, in a test bench "
                        "that can be rebuilt): %s",
                    ),
                    arcname,
                )
                continue
            st["errors"] += 1
            log.warning("Cannot read %s: %s", arcname, type(e).__name__)

    negate = sorted(set(lv.CARTELLE_ILLEGGIBILI))
    if negate:
        st = stats.setdefault(PREFISSO_CARTELLE, _stats_vuote(PREFISSO_CARTELLE, DATA_ROOT))
        st["errors"] += len(negate)
        for c in negate[:50]:
            log.warning(
                F(
                    "Cartella illeggibile, fuori dall'archivio: %s",
                    "Unreadable folder, left out of the archive: %s",
                ),
                c,
            )
    if livello == 1:
        codice, troppo_grandi = _codice_repo(cartella_tmp)
        st = stats.setdefault("repo-git", _stats_vuote("repo-git", REPO_DIR))
        st["excluded_files"] = troppo_grandi
        for arcname, p in codice:
            try:
                tar.add(str(p), arcname=arcname, recursive=False)
                st["files"] += 1
                st["bytes"] += p.stat().st_size
            except FileNotFoundError:
                st["vanished"] += 1
            except OSError:
                st["errors"] += 1
        _CONTI_WORKTREE = _aggiungi_worktree(tar, cartella_tmp, stats)
        _CONTI_PROGETTI = _aggiungi_progetti(tar, cartella_tmp, stats)
    _CONTI_DIARI = diari.conti() if diari is not None else None
    gb = 1024**3
    for st in stats.values():
        log.info(
            "  %s: %d files (%.2f GB), %d vanished, %d unreadable",
            st["prefix"],
            st["files"],
            st["bytes"] / gb,
            st["vanished"],
            st["errors"],
        )
    return list(stats.values())


def _do_level_backup(
    destination: Path,
    livello: int,
    per_drive: bool,
    ts: str,
    keep: int,
    min_free_ratio: float,
    skip_space_check: bool,
    verify: bool,
    dry_run: bool = False,
) -> Path | None:
    ""
    start_time = time.monotonic()
    gb = 1024**3
    suffix = f"l{livello}" + ("-drive" if per_drive else "")
    log.info(
        F("Livello %d %s: stima dei file...", "Level %d %s: estimating files..."),
        livello,
        F("per il Drive (senza i solo-disco)", "for the Drive (without disk-only)")
        if per_drive
        else F("per il disco (tutto il livello)", "for the disk (the whole level)"),
    )
    stima_regole: dict[str, list[int]] = {}
    stima_radici: dict[str, int] = {}
    stima = 0

    ora = time.time()
    for pre, _base, arc, _p, size, regola in _voci_livello(livello, per_drive, ora):
        stima += size
        c = stima_regole.setdefault(regola, [0, 0])
        c[0] += 1
        c[1] += size
        if pre == "sbk-data":
            radice = arc.split("/")[1]
            stima_radici[radice] = stima_radici.get(radice, 0) + 1
    righe_progetti: list[dict] = []
    conti_progetti: dict = {}
    if livello == 1:
        stima += sum(f.stat().st_size for f in (REPO_DIR / ".git").rglob("*") if f.is_file())

        _v, conti_progetti = _progetti(None, righe_progetti)
        for k in ("byte_bundle", "byte_stash", "byte_patch", "byte"):
            stima += int(conti_progetti.get(k) or 0)
    archive_name = f"sbk-{suffix}-{ts}.tar.gz.enc"


    col_si = _col_si_da_togliere(destination, suffix, keep, archive_name, verifica=verify)
    liberabili = sum(b for _n, b in col_si)
    if col_si:
        log.info(
            F(
                "Il guardiano del disco conta come liberi %.1f GiB degli archivi col si' che la rotazione toglie dopo il "
                "giro (%s)",
                "The disk guard counts as free %.1f GiB of archives with the yes that the rotation removes after the "
                "run (%s)",
            ),
            liberabili / gb,
            ", ".join(n for n, _b in col_si),
        )
    ok, msg = _check_disk_guard(
        destination, stima, min_free_ratio, skip=skip_space_check, liberabili=liberabili
    )

    if dry_run:
        n = sum(c[0] for c in stima_regole.values())
        log.info(
            F(
                "[dry-run] livello %d: %d file, %.1f GB grezzi",
                "[dry-run] level %d: %d files, %.1f GB raw",
            ),
            livello,
            n,
            stima / gb,
        )
        for regola, (nf, b) in sorted(stima_regole.items(), key=lambda kv: -kv[1][1]):
            log.info(
                F("[dry-run]   %8d file %8.2f GB  %s", "[dry-run]   %8d files %8.2f GB  %s"),
                nf,
                b / gb,
                regola,
            )
        per_motivo: dict[tuple[str, str, str], list[int]] = {}
        for r in _sb_livelli().lasciano_del_livello(livello, per_drive):
            come = (
                F("entra da un altro livello", "and coming in from another level")
                if r.get("entra")
                else F("e esce", "and leaving the level")
                if r["esce"]
                else F("e resta", "and staying in the level")
            )
            c = per_motivo.setdefault((r["regola"], r["motivo"], come), [0, 0])
            c[0] += r["file"]
            c[1] += r["byte"]
        for (regola, motivo, come), (nf, b) in sorted(per_motivo.items(), key=lambda kv: -kv[1][1]):
            log.info(
                F(
                    "[dry-run]   lascia %s %8d file %8.2f GB  %s (%s)",
                    "[dry-run]   changing rule %s %8d files %8.2f GB  %s (%s)",
                ),
                come,
                nf,
                b / gb,
                regola,
                motivo,
            )
        if livello == 1:
            mib = 1024**2
            for r in righe_progetti:
                if r["tipo"] == "repo" and (r["commit"] or r["stash"]):
                    log.info(
                        F(
                            "[dry-run]   repo dei progetti %-46s %-13s %6d commit %8.1f MiB, stash %d (%.1f MiB)",
                            "[dry-run]   project repos %-46s %-13s %6d commits %8.1f MiB, stash %d (%.1f MiB)",
                        ),
                        r["nome"],
                        r["modo"],
                        r["commit"],
                        r["byte"] / mib,
                        r["stash"],
                        r["byte_stash"] / mib,
                    )
                elif r["tipo"] == "albero":
                    log.info(
                        F(
                            "[dry-run]   copia di lavoro %-60s patch %.1f MiB, non tracciati %.1f MiB, fuori %d",
                            "[dry-run]   working copy %-60s patch %.1f MiB, untracked %.1f MiB, left out %d",
                        ),
                        r["nome"],
                        r["byte_patch"] / mib,
                        r["byte"] / mib,
                        r["oltre"],
                    )
            log.info(
                F("[dry-run]   repo dei progetti: %s", "[dry-run]   project repos: %s"),
                json.dumps(conti_progetti, ensure_ascii=False, sort_keys=True),
            )
        log.info("[dry-run] Disk guard: %s -- %s", "PASS" if ok else "FAIL", msg)
        _esito("nothing", "dry run")
        return None
    if not ok:
        log.error(msg)
        _esito("failed", _motivo_spazio(destination, stima, min_free_ratio, liberabili, suffix))
        return None
    log.info(msg)

    vecchi_parziali = _parziali(destination)
    if vecchi_parziali:
        log.warning(
            F(
                "Parziali di giri interrotti in %s: %s, da togliere a mano",
                "Partials from interrupted runs in %s: %s, remove by hand",
            ),
            destination,
            ", ".join(p.name for p in vecchi_parziali),
        )

    try:
        passphrase = _ensure_encryption_key(destination)
    except ChiaveNonDisponibile as e:
        log.error("%s", e)
        _esito("failed", f"key: {e}")
        return None
    impronta = impronta_chiave(passphrase)
    log.info(
        F(
            "Creating encrypted level backup: %s (impronta chiave %s)",
            "Creating encrypted level backup: %s (key fingerprint %s)",
        ),
        destination / archive_name,
        impronta,
    )
    per_regola: dict[str, list[int]] = {}
    per_radice: dict[str, int] = {}
    viste: dict[str, int] = {}
    with tempfile.TemporaryDirectory(
        prefix="sbk-codice-", suffix=SUFFISSO_PARZIALE, dir=destination
    ) as tmp:
        scritto = _scrivi_cifrato(
            destination,
            archive_name,
            passphrase,
            lambda tar: _aggiungi_livello(
                tar, livello, per_drive, Path(tmp), per_regola, per_radice, viste, ora
            ),
            verify,
            COMPRESSIONE_LIVELLO.get(livello, COMPRESSIONE_DI_SEMPRE),
        )
    if scritto is None:
        return None
    archive_path, actual_stats, archive_sha256 = scritto
    vuote, sparite = radici_vuote_e_sparite(stima_radici, viste, per_radice)


    if vuote:
        log.error(
            F(
                "Radici con file di L%d nel vivo e nessuno nell'archivio: %s",
                "Roots with L%d files in the live data and none in the archive: %s",
            ),
            livello,
            ", ".join(vuote),
        )


    if sparite:
        log.warning(
            F(
                "Radici sparite dal vivo durante il giro (nella stima, non piu' nella copia): %s",
                "Roots that vanished from the live data during the run (in the estimate, no longer in the copy): %s",
            ),
            ", ".join(sparite),
        )

    _tighten_permissions(destination)
    duration = time.monotonic() - start_time
    manifest_path = Path(str(archive_path) + ".manifest.json")
    _write_manifest(
        manifest_path,
        actual_stats,
        archive_sha256,
        duration,
        True,
        False,
        impronta=impronta,
        verificato=verify,
        extra={
            "livello": livello,
            "per_drive": per_drive,

            "anche_a_mano": ANCHE_A_MANO,

            "compressione": COMPRESSIONE_LIVELLO.get(livello, COMPRESSIONE_DI_SEMPRE),

            "radici": {
                s["prefix"]: s["root"]
                for s in actual_stats
                if s["prefix"]
                not in ("repo-git", PREFISSO_WORKTREE, PREFISSO_CARTELLE, PREFISSO_PROGETTI)
            },

            "regole": {r: {"files": n, "bytes": b} for r, (n, b) in sorted(per_regola.items())},

            "perimetro": _perimetro_del_giro(),


            "lasciano": _sb_livelli().lasciano_del_livello(livello, per_drive),
            "radici_vuote": vuote,
            "radici_sparite_nel_giro": sparite,

            **(
                {"worktree": _CONTI_WORKTREE}
                if livello == 1 and _CONTI_WORKTREE is not None
                else {}
            ),

            **(
                {"progetti": _CONTI_PROGETTI}
                if livello == 1 and _CONTI_PROGETTI is not None
                else {}
            ),
            **({"diari": _CONTI_DIARI} if _CONTI_DIARI is not None else {}),
        },
    )
    log.info("Manifest: %s", manifest_path.name)
    total_files = sum(s["files"] for s in actual_stats)
    total_vanished = sum(s["vanished"] for s in actual_stats)
    total_unreadable = sum(s.get("errors", 0) for s in actual_stats)



    global _GIRO_ROSSO
    _GIRO_ROSSO = bool(vuote) or total_unreadable > 0




    try:
        buona = _giudice().copia_buona_dal_manifest(json.loads(manifest_path.read_text()))

    except Exception as e:  # noqa: BLE001
        log.warning(
            F(
                "Giudice delle copie non letto (%s): vale la regola di prima",
                "No verdict from the copy judge (%s): the previous rule applies",
            ),
            type(e).__name__,
        )
        buona = not _GIRO_ROSSO
    in_attesa: list[str] = []
    ferma: dict = {}
    tolti_col_si: list[dict] = []
    if not buona:
        log.error(
            F(
                "Rotazione SALTATA: la copia nuova non e' buona (cartella protetta vuota o non verificata), "
                "gli archivi di prima restano",
                "Rotation SKIPPED: the new copy is not good (empty protected folder or not verified), "
                "the previous archives stay",
            )
        )
        ruotato = True
    else:
        if _GIRO_ROSSO:
            log.warning(
                F(
                    "Copia buona con una nota (illeggibili o radici vuote non protette): si ruota lo stesso",
                    "Good copy with a note (unreadable files or empty roots that are not protected): rotating anyway",
                )
            )
        ruotato = _rotate_backups(
            destination,
            suffix,
            keep,
            dry_run=False,
            encrypted=True,
            nuovo=archive_path,
            giro_rosso=_GIRO_ROSSO,
            in_attesa=in_attesa,
            ferma=ferma,
            tolti_col_si=tolti_col_si,
        )
        if in_attesa or ferma or tolti_col_si:
            _segna_rotazione(manifest_path, in_attesa, ferma, tolti_col_si)
    size_gb = archive_path.stat().st_size / gb
    log.info(
        "Level backup complete: L%d, %d files, %.1f GB, %d vanished, %d unreadable, %.0fs",
        livello,
        total_files,
        size_gb,
        total_vanished,
        total_unreadable,
        duration,
    )
    riepilogo = f"L{livello}: " + _riepilogo_ok(
        size_gb, total_files, total_unreadable, total_vanished
    )
    attesi = sum(s.get("attesi", 0) for s in actual_stats)
    if attesi:
        riepilogo += F(
            f"; {attesi} file illeggibili attesi in un banco di prova ricostruibile, fuori dall'archivio senza nota",
            f"; {attesi} expected unreadable files in a test bench that can be rebuilt, left out of the archive without a note",
        )
    if not ruotato and in_attesa:
        riepilogo += F(
            f"; rotazione ferma: {len(in_attesa)} archivi scritti prima del perimetro delle regole restano finche' non "
            f"c'e' un si' per il loro nome in {_file_ok_cancellazioni()}",
            f"; rotation stopped: {len(in_attesa)} archives written before the rules perimeter stay until there "
            f"is a yes for their name in {_file_ok_cancellazioni()}",
        )
        if _GIRO_ROSSO:


            nota = (
                [F(f"{total_unreadable} file illeggibili", f"{total_unreadable} unreadable files")]
                if total_unreadable
                else []
            )
            nota += (
                [F("cartelle vuote nell'archivio", "empty folders in the archive")] if vuote else []
            )
            riepilogo += F(
                f", e anche col si' restano finche' il giro ha una nota ({', '.join(nota) or 'nota del giro'})",
                f", and even with the yes they stay as long as the run has a note ({', '.join(nota) or 'run note'})",
            )
    if not ruotato and ferma and ferma.get("anche_col_si"):
        riepilogo += F(
            f"; rotazione ferma: {ferma['archivio']} resta anche col si' registrato perche' la copia nuova non basta "
            f"({ferma['motivo']})",
            f"; rotation stopped: {ferma['archivio']} stays even with the yes on record because the new copy is not enough "
            f"({ferma['motivo']})",
        )
    elif not ruotato and ferma:
        riepilogo += F(
            f"; rotazione ferma: {ferma['archivio']} resta perche' la copia vecchia non torna coi conti "
            f"({ferma['motivo']})",
            f"; rotation stopped: {ferma['archivio']} stays because the old copy does not add up "
            f"({ferma['motivo']})",
        )
    elif not ruotato and not in_attesa:
        riepilogo += F(
            "; rotazione saltata per calo di dimensione o perimetro nuovo non firmato (vedi log)",
            "; rotation skipped due to a size drop or a new perimeter that is not signed (see log)",
        )
    if tolti_col_si:
        riepilogo += F(
            "; tolti col si' registrato, coi conti che non tornavano: ",
            "; removed with the yes on record, with counts that did not add up: ",
        ) + ", ".join(t["archivio"] for t in tolti_col_si)
    if col_si:
        restano = [n for n, _b in col_si if (destination / n).exists()]
        riepilogo += F(
            f"; il guardiano del disco ha contato come liberi {liberabili / gb:.1f} GiB degli archivi col si' che la "
            f"rotazione toglie dopo il giro ({', '.join(n for n, _b in col_si)})",
            f"; the disk guard counted as free {liberabili / gb:.1f} GiB of archives with the yes that the "
            f"rotation removes after the run ({', '.join(n for n, _b in col_si)})",
        )
        if restano:
            riepilogo += F(
                f", ne restano {len(restano)} sul disco perche' la rotazione non li ha tolti ({', '.join(restano)})",
                f", {len(restano)} of them are still on the disk because the rotation did not remove them ({', '.join(restano)})",
            )
            log.warning(
                F(
                    "Archivi col si' contati come liberi dal guardiano e rimasti sul disco (%s)",
                    "Archives with the yes counted as free by the guard and still on the disk (%s)",
                ),
                ", ".join(restano),
            )
    if sparite:
        riepilogo += F(
            f"; radici sparite durante il giro: {', '.join(sparite)}",
            f"; roots that vanished during the run: {', '.join(sparite)}",
        )
    if vuote:
        _esito(
            "failed",
            riepilogo
            + F(
                f"; radici vuote nell'archivio: {', '.join(vuote)}",
                f"; empty roots in the archive: {', '.join(vuote)}",
            ),
        )
        return archive_path
    if total_unreadable:

        _esito(
            "failed",
            riepilogo
            + F(
                f"; {total_unreadable} file illeggibili, vedi log",
                f"; {total_unreadable} unreadable files, see log",
            ),
        )
        return archive_path
    _esito("ok", riepilogo)
    return archive_path







def _leggi_chiave_ripristino(chiave_da_stdin: bool) -> str | None:
    ""



    if not chiave_da_stdin:
        return get_secret(ENC_SERVICE, ENC_ACCOUNT)
    if sys.stdin.isatty():
        import getpass

        return (
            getpass.getpass(
                F("Chiave del backup (non viene mostrata): ", "Backup key (not shown): ")
            ).strip()
            or None
        )
    return sys.stdin.readline().strip() or None


def _impronta_del_manifest(archive_path: Path) -> str | None:
    try:
        return json.loads(Path(str(archive_path) + ".manifest.json").read_text()).get(
            "impronta_chiave"
        )
    except (OSError, ValueError):
        return None


def do_restore(
    archive_path: Path,
    target_dir: Path,
    *,
    chiave_da_stdin: bool = False,
    consenti_legacy: bool = False,
    consenti_in_chiaro: bool = False,
) -> bool:
    ""






    if target_dir.exists() and any(target_dir.iterdir()):
        log.error(
            F(
                "La cartella di ripristino deve essere vuota: %s",
                "The restore directory must be empty: %s",
            ),
            target_dir,
        )
        return False
    target_dir.mkdir(parents=True, exist_ok=True)

    with open(archive_path, "rb") as f:
        magic = f.read(8)

    if magic[:5] == ENC_MAGIC + ENC_VERSION:
        fatto = _restore_sbkp_v2(archive_path, target_dir, chiave_da_stdin=chiave_da_stdin)
        if fatto:
            _dici_worktree_ripristinati(target_dir)
            _dici_progetti_ripristinati(target_dir)
        return fatto
    if magic[:8] == LEGACY_OPENSSL_MAGIC:
        if not consenti_legacy:
            log.error("Old openssl-CBC archive, not authenticated: --allow-legacy is required")
            return False
        return _restore_legacy_openssl(archive_path, target_dir)
    if not consenti_in_chiaro:
        log.error(
            "Archive not encrypted and not authenticated: rejected. If you know where it comes from, --allow-plaintext "
            "(it is extracted anyway with the safety filter)"
        )
        return False
    return _restore_plaintext(archive_path, target_dir)


def _dici_worktree_ripristinati(target_dir: Path) -> None:
    ""


    if not (target_dir / PREFISSO_WORKTREE).is_dir():
        return

    try:
        wt = _sb_backup_worktree()
        lettura = wt.leggi(target_dir)
        in_ordine = wt.lettura_in_ordine(lettura)
        riga = wt.riassunto_lettura(lettura)

    except Exception as e:  # noqa: BLE001
        log.warning(
            F(
                "Worktree nell'archivio: il lettore dell'indice non gira (%s)",
                "Worktrees in the archive: the index reader does not run (%s)",
            ),
            type(e).__name__,
        )
        return
    (log.info if in_ordine else log.warning)("%s", riga)
    log.info(
        F(
            "Per rimetterli: python3 tools/infrastructure/sb_backup_worktree.py --leggi %s --percorsi",
            "To restore them: python3 tools/infrastructure/sb_backup_worktree.py --leggi %s --percorsi",
        ),
        target_dir,
    )


def _dici_progetti_ripristinati(target_dir: Path) -> None:
    ""


    if not (target_dir / PREFISSO_PROGETTI).is_dir():
        return
    try:
        lettura = _sb_backup_progetti().leggi(target_dir)
        voci, commit = _sb_backup_progetti().mancanti(lettura)
        errore = lettura.get("errore")

    except Exception as e:  # noqa: BLE001
        voci, commit, errore = 0, 0, type(e).__name__
    if errore:
        log.warning(
            F(
                "Repo degli altri progetti nell'archivio: l'indice non si legge (%s)",
                "Repos of the other projects in the archive: the index cannot be read (%s)",
            ),
            errore,
        )
    elif voci:
        log.warning(
            F(
                "Repo degli altri progetti nell'archivio: a %d repo o copie manca un pezzo, %d commit non sono nel backup",
                "Repos of the other projects in the archive: %d repos or copies are missing a piece, %d commits are not in the backup",
            ),
            voci,
            commit,
        )
    log.info(
        F(
            "Repo degli altri progetti nell'archivio. Per vedere che cosa c'e' e i comandi per rimetterli: "
            "python3 tools/infrastructure/sb_backup_progetti.py --leggi %s",
            "Repos of the other projects in the archive. To see what is there and the commands to restore them: "
            "python3 tools/infrastructure/sb_backup_progetti.py --leggi %s",
        ),
        target_dir,
    )


def _hmac_valido(archive_path: Path, passphrase: str) -> bool:
    ""
    try:
        reader = _DecryptingReader(archive_path, passphrase)
    except Exception as e:  # noqa: BLE001
        log.error(F("Archivio non apribile: %s", "Archive not openable: %s"), e)
        return False
    try:
        while reader.read(4 * 1024 * 1024):
            pass
        return reader.verify()
    finally:
        reader.close()


def _radici_dei_prefissi(manifest: dict) -> dict[str, Path]:
    ""
    radici = {p: r for p, r in SOURCES}
    radici[TRANSCRIPT_SOURCE[0]] = TRANSCRIPT_SOURCE[1]
    try:
        for f in _sb_livelli().FUORI:
            radici.setdefault(PREFISSI_LIVELLO.get(f.nome, f.nome), f.base)

    except Exception:  # noqa: BLE001 -- without the levels registry only the usual prefixes are tried
        pass
    radici["repo-git/non-tracciati"] = REPO_DIR
    if "livello" in manifest and "radici" not in manifest:


        radici["claude-memory"] = _CLAUDE_PROJECT_DIR
    for p, r in (manifest.get("radici") or {}).items():
        radici[p] = Path(r)
    return radici


def _vivo_di(arcname: str, radici: dict[str, Path]) -> Path | None:
    ""
    for prefisso in sorted(radici, key=len, reverse=True):
        if arcname.startswith(prefisso + "/"):
            return radici[prefisso] / arcname[len(prefisso) + 1 :]
    return None




SUFFISSO_PROVA = ".prova.json"

_ULTIMA_PROVA: dict = {}


def _scrivi_prova(archive_path: Path, esito: str, conti: dict, diversi: int) -> None:
    ""
    dati = {
        "quando": datetime.now().astimezone().isoformat(timespec="seconds"),
        "esito": esito,
        "provati": int(conti.get("provati") or 0),
        "diversi": int(diversi),
    }
    _ULTIMA_PROVA.clear()
    _ULTIMA_PROVA.update(dati)
    try:
        dest = Path(str(archive_path) + SUFFISSO_PROVA)
        tmp = dest.with_name(dest.name + ".tmp")
        tmp.write_text(json.dumps(dati, ensure_ascii=False) + "\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, dest)
    except OSError as e:
        log.warning(
            F(
                "Esito della prova non scritto accanto all'archivio: %s",
                "Test result not written next to the archive: %s",
            ),
            type(e).__name__,
        )


def prova_campione(archive_path: Path, quanti: int = 500, *, chiave_da_stdin: bool = False) -> bool:
    ""








    esito: str | None = None
    conti: dict = {}
    diversi: list[str] = []
    try:
        ok, esito = _prova_campione(archive_path, quanti, chiave_da_stdin, conti, diversi)
        return ok
    finally:
        if esito is not None:
            _scrivi_prova(archive_path, esito, conti, len(diversi))


def _prova_campione(
    archive_path: Path, quanti: int, chiave_da_stdin: bool, conti: dict, diversi: list[str]
) -> tuple[bool, str]:
    import random

    try:
        passphrase = _leggi_chiave_ripristino(chiave_da_stdin)
    except SegretoNonLeggibile as e:
        log.error(
            F(
                "Chiave del backup non leggibile dal Portachiavi: %s",
                "Backup key not readable from the Keychain: %s",
            ),
            type(e).__name__,
        )
        return False, "chiave_illeggibile"
    if not passphrase:
        log.error(
            "No key: Keychain empty. Use --key-from-stdin with your offline copy of the key."
        )
        return False, "chiave_illeggibile"
    attesa = _impronta_del_manifest(archive_path)
    if attesa and impronta_chiave(passphrase) != attesa:
        log.error(
            F(
                "La chiave ha impronta diversa da quella del manifest: chiave sbagliata",
                "The key has a different fingerprint from the manifest: wrong key",
            )
        )
        return False, "chiave_sbagliata"
    try:
        manifest = json.loads(Path(str(archive_path) + ".manifest.json").read_text())
    except (OSError, ValueError):
        manifest = {}
    totale = int((manifest.get("totals") or {}).get("files") or 0) or 1
    try:
        inizio = datetime.fromisoformat(manifest["timestamp"]).timestamp() - float(
            manifest.get("duration_seconds") or 0
        )
    except (KeyError, ValueError, TypeError):
        inizio = archive_path.stat().st_mtime
    radici = _radici_dei_prefissi(manifest)
    scelta = random.Random(archive_path.name)
    p = min(1.0, quanti / totale)
    conti.update(
        {
            "membri": 0,
            "provati": 0,
            "uguali": 0,
            "cambiati_dopo": 0,
            "spariti": 0,
            "generati": 0,
        }
    )
    spariti: list[str] = []
    reader = _DecryptingReader(archive_path, passphrase)
    try:
        with tarfile.open(mode="r|gz", fileobj=reader) as tar:
            for m in tar:
                _batti()
                _svuota_membri(tar)
                if not m.isfile():
                    continue
                conti["membri"] += 1
                if scelta.random() >= p:
                    continue
                vivo = _vivo_di(m.name, radici)
                if vivo is None:
                    conti["generati"] += 1
                    continue
                conti["provati"] += 1
                h = hashlib.sha256()
                src = tar.extractfile(m)
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    h.update(chunk)
                try:
                    s = vivo.lstat()
                except FileNotFoundError:
                    conti["spariti"] += 1
                    spariti.append(m.name)
                    continue
                if s.st_mtime > inizio:
                    conti["cambiati_dopo"] += 1
                    continue
                if _sha256_file(vivo) == h.hexdigest():
                    conti["uguali"] += 1
                else:
                    diversi.append(m.name)
        while reader.read(4 * 1024 * 1024):
            pass
        autentico = reader.verify()
    except Exception as e:  # noqa: BLE001
        log.error(F("Lettura dell'archivio non riuscita: %s", "Could not read the archive: %s"), e)
        return False, "archivio_rotto"
    finally:
        reader.close()
    log.info(
        F(
            "Prova a campione di %s: %d membri, %d provati, %d uguali al vivo, %d cambiati dopo il backup, "
            "%d spariti dal vivo, %d generati (bundle, patch), %d diversi; HMAC %s",
            "Sample test of %s: %d members, %d tested, %d equal to live, %d changed after the backup, "
            "%d gone from live, %d generated (bundle, patch), %d different; HMAC %s",
        ),
        archive_path.name,
        conti["membri"],
        conti["provati"],
        conti["uguali"],
        conti["cambiati_dopo"],
        conti["spariti"],
        conti["generati"],
        len(diversi),
        F("valido", "valid") if autentico else F("NON valido", "NOT valid"),
    )
    for d in diversi[:20]:
        log.error(
            F(
                "  diverso dal vivo senza essere cambiato dopo: %s",
                "  different from live without being changed after: %s",
            ),
            d,
        )
    for d in spariti[:20]:
        log.warning(
            F(
                "  non piu' nel vivo (spostato o tolto dopo il backup): %s",
                "  no longer in live (moved or removed after the backup): %s",
            ),
            d,
        )
    if manifest.get("totals") and conti["membri"] != int(manifest["totals"]["files"]):
        log.warning(
            F(
                "Il manifest dice %s file, l'archivio ne contiene %d",
                "The manifest says %s files, the archive contains %d",
            ),
            manifest["totals"]["files"],
            conti["membri"],
        )
    if not autentico:
        return False, "archivio_rotto"
    if diversi:
        return False, "diversa"
    if conti["provati"] == 0:
        return False, "non_provata"
    return True, "riaperta"


def _restore_sbkp_v2(
    archive_path: Path, target_dir: Path, *, chiave_da_stdin: bool = False
) -> bool:
    ""
    passphrase = _leggi_chiave_ripristino(chiave_da_stdin)
    if not passphrase:
        log.error(
            "No key: Keychain empty (%s/%s). Use --key-from-stdin with your offline copy of the key.",
            ENC_SERVICE,
            ENC_ACCOUNT,
        )
        return False

    attesa = _impronta_del_manifest(archive_path)
    if attesa and impronta_chiave(passphrase) != attesa:
        log.error(
            F(
                "La chiave ha impronta %s, il manifest dell'archivio %s: chiave sbagliata",
                "The key has fingerprint %s, the archive manifest %s: wrong key",
            ),
            impronta_chiave(passphrase),
            attesa,
        )
        return False

    log.info(
        F(
            "Autenticazione completa di %s prima di estrarre...",
            "Full authentication of %s before extracting...",
        ),
        archive_path.name,
    )
    if not _hmac_valido(archive_path, passphrase):
        log.error(
            F(
                "HMAC verification FAILED: niente e' stato estratto",
                "HMAC verification FAILED: nothing was extracted",
            )
        )
        return False

    log.info("Restoring SBKP v2: %s -> %s", archive_path.name, target_dir)
    reader = _DecryptingReader(archive_path, passphrase)
    try:
        with tarfile.open(mode="r|gz", fileobj=reader) as tar:
            tar.extractall(str(target_dir), filter="data")
        log.info(
            F(
                "Restore complete (autenticato prima dell'estrazione)",
                "Restore complete (authenticated before extraction)",
            )
        )
        return True
    except Exception as e:
        log.error("Restore failed: %s", e)
        return False
    finally:
        reader.close()


def _restore_legacy_openssl(archive_path: Path, target_dir: Path) -> bool:
    ""
    passphrase = get_secret(ENC_SERVICE, ENC_ACCOUNT)
    if not passphrase:
        log.error("No encryption key in Keychain (%s/%s)", ENC_SERVICE, ENC_ACCOUNT)
        return False

    log.info("Restoring legacy openssl-CBC: %s -> %s", archive_path.name, target_dir)
    try:
        decrypt = subprocess.Popen(
            [
                "openssl",
                "enc",
                "-d",
                "-aes-256-cbc",
                "-pbkdf2",
                "-in",
                str(archive_path),
                "-pass",
                "stdin",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        extract = subprocess.Popen(
            ["tar", "xzf", "-", "-C", str(target_dir)],
            stdin=decrypt.stdout,
        )
        decrypt.stdin.write(passphrase.encode() + b"\n")
        decrypt.stdin.close()
        if decrypt.stdout:
            decrypt.stdout.close()
        extract.wait()
        decrypt.wait()

        if decrypt.returncode != 0 or extract.returncode != 0:
            log.error(
                "Restore failed: openssl=%d, tar=%d",
                decrypt.returncode,
                extract.returncode,
            )
            return False
        log.info("Legacy restore complete")
        return True
    except Exception as e:
        log.error("Restore failed: %s", e)
        return False


def _restore_plaintext(archive_path: Path, target_dir: Path) -> bool:
    ""
    log.info("Restoring plaintext: %s -> %s", archive_path.name, target_dir)
    try:
        with tarfile.open(str(archive_path), "r:gz") as tar:
            tar.extractall(str(target_dir), filter="data")
        log.info("Restore complete")
        return True
    except Exception as e:
        log.error("Restore failed: %s", e)
        return False







def _byte_del_manifest(archive: Path) -> int | None:
    try:
        return int(json.loads(Path(str(archive) + ".manifest.json").read_text())["totals"]["bytes"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _manifest_di(archive: Path) -> dict:
    try:
        m = json.loads(Path(str(archive) + ".manifest.json").read_text())
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def _file_ok_cancellazioni() -> Path:
    ""
    return DATA_ROOT / "state" / "backup" / NOME_OK_CANCELLAZIONI


def _ok_cancellazioni() -> dict:
    ""

    try:
        d = json.loads(_file_ok_cancellazioni().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    voci = d.get("ok_owner") if isinstance(d, dict) else None
    if not isinstance(voci, dict):
        return {}
    return {
        str(nome): {"giorno": str(v["giorno"]).strip(), "dove": str(v["dove"]).strip()}
        for nome, v in voci.items()
        if isinstance(v, dict)
        and str(v.get("giorno") or "").strip()
        and str(v.get("dove") or "").strip()
    }


def _perimetro_del_giro() -> dict:
    ""

    p = dict(_sb_livelli().PERIMETRO)
    ok = _ok_cancellazioni()
    if ok:
        p["ok_owner"] = ok
    return p


def _giorno_del_manifest(m: dict) -> str | None:
    ""


    try:
        t = datetime.fromisoformat(str(m["timestamp"]))
        durata = float(m.get("duration_seconds") or 0)
    except (KeyError, TypeError, ValueError):
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return (t - timedelta(seconds=max(durata, 0.0))).astimezone().strftime("%Y-%m-%d")


def _versione_perimetro(m: dict) -> str | None:
    ""

    p = m.get("perimetro") if isinstance(m, dict) else None
    v = p.get("versione") if isinstance(p, dict) else None
    return str(v) if v else None


def _si_per(nuovo: dict, nome: str) -> bool:
    ""
    p = nuovo.get("perimetro") if isinstance(nuovo, dict) else None
    voci = p.get("ok_owner") if isinstance(p, dict) else None
    ok = voci.get(nome) if isinstance(voci, dict) else None
    return (
        isinstance(ok, dict)
        and bool(str(ok.get("giorno") or "").strip())
        and bool(str(ok.get("dove") or "").strip())
    )


def _calo_firmato(
    nuovo: dict, vecchio: dict, nome_vecchio: str = "", *, giro_rosso: bool = False
) -> tuple[bool, str]:
    ""























    if giro_rosso:
        return (
            False,
            F(
                "il giro ha una nota (file illeggibili o cartelle vuote): un calo cosi' non si firma",
                "the run has a note (unreadable files or empty folders): a drop like this is not signed",
            ),
        )
    totali = nuovo.get("totals") if isinstance(nuovo.get("totals"), dict) else {}
    if int(totali.get("unreadable") or 0) or nuovo.get("radici_vuote"):
        return (
            False,
            F(
                "il manifest nuovo ha file illeggibili o cartelle vuote: un calo cosi' non si firma",
                "the new manifest has unreadable files or empty folders: a drop like this is not signed",
            ),
        )
    p = nuovo.get("perimetro")
    if not isinstance(p, dict) or not p.get("versione"):
        return False, F(
            "il manifest nuovo non porta il perimetro",
            "the new manifest does not carry the perimeter",
        )
    versione_vecchio = _versione_perimetro(vecchio)
    if versione_vecchio == p["versione"]:
        return (
            False,
            F(
                f"stesso perimetro ({p['versione']}): il calo non viene da un cambio di regole",
                f"same perimeter ({p['versione']}): the drop does not come from a change of rules",
            ),
        )
    if versione_vecchio != p.get("da"):
        return False, (
            F(
                f"il perimetro {p['versione']} sa contare i cambi solo da {p.get('da') or 'prima del perimetro'}, "
                f"il vecchio e' del {versione_vecchio or 'prima del perimetro'}",
                f"the perimeter {p['versione']} can count the changes only from {p.get('da') or 'before the perimeter'}, "
                f"the old one is from {versione_vecchio or 'before the perimeter'}",
            )
        )
    if versione_vecchio is None:
        if not _si_per(nuovo, nome_vecchio):
            return False, (
                f"{nome_vecchio or 'the old archive'} was written before the perimeter of the rules: it is removed "
                f"only with a yes recorded for its name in {_file_ok_cancellazioni()} (ok_owner, with the day and where "
                "it was said)"
            )
    rn, rv = nuovo.get("regole"), vecchio.get("regole")
    if not isinstance(rn, dict) or not isinstance(rv, dict) or not rv:
        return False, F(
            "mancano i conti per regola in uno dei due manifest",
            "the counts per rule are missing in one of the two manifests",
        )
    giorno = _giorno_del_manifest(vecchio)
    if giorno is None:
        return False, F(
            "il manifest vecchio non dice quando e' stato scritto",
            "the old manifest does not say when it was written",
        )
    motivi = {str(x) for x in p.get("motivi") or []}
    usciti: dict[str, int] = {}
    entrati: dict[str, int] = {}
    entrati_da_fuori = 0
    uscito = 0
    senza_regola_nel_vecchio = 0
    for r in nuovo.get("lasciano") or []:
        if not isinstance(r, dict):
            continue
        b = int(r.get("byte") or 0)
        regola, oggi = str(r.get("regola")), r.get("regola_oggi")
        if r.get("entra"):

            entrati[str(oggi)] = entrati.get(str(oggi), 0) + b
            entrati_da_fuori += b
            continue
        if not r.get("esce"):
            if not isinstance(oggi, str):
                continue

            entrati[oggi] = entrati.get(oggi, 0) + b
        if r.get("motivo") not in motivi or not str(r.get("giorno") or "") < giorno:
            continue
        if regola not in rv:
            senza_regola_nel_vecchio += b
            continue
        usciti[regola] = usciti.get(regola, 0) + b
        if r.get("esce"):
            uscito += b
    if senza_regola_nel_vecchio:
        log.warning(
            F(
                "Rotazione: %.1f GiB di righe che lasciano regole che %s non ha: il cammino ha ricostruito male la "
                "regola di prima, quei byte non spiegano il calo",
                "Rotation: %.1f GiB of rows leave rules that %s does not have: the walk reconstructed the "
                "previous rule wrongly, those bytes do not explain the drop",
            ),
            senza_regola_nel_vecchio / 1024**3,
            nome_vecchio or F("l'archivio vecchio", "the old archive"),
        )


        return False, (
            F(
                f"{senza_regola_nel_vecchio / 1024**3:.1f} GiB di righe lasciano regole che il vecchio non ha: il "
                "cammino ha ricostruito male la regola di prima, i conti non si firmano",
                f"{senza_regola_nel_vecchio / 1024**3:.1f} GiB of rows leave rules that the old one does not have: the "
                "walk reconstructed the previous rule wrongly, the counts are not signed",
            )
        )
    for regola, c in rv.items():
        prima = int((c or {}).get("bytes") or 0)
        dopo = (
            int((rn.get(regola) or {}).get("bytes") or 0)
            - entrati.get(regola, 0)
            + usciti.get(regola, 0)
        )
        if prima and dopo < prima * (1 - SOGLIA_CALO_ROTAZIONE):
            return False, (
                F(
                    f"la regola «{regola[:80]}» cala da {prima / 1024**3:.1f} a {dopo / 1024**3:.1f} GiB anche contando "
                    f"i byte che il perimetro {p['versione']} le ha fatto lasciare e senza quelli che le sono entrati",
                    f"the rule “{regola[:80]}” drops from {prima / 1024**3:.1f} to {dopo / 1024**3:.1f} GiB even counting "
                    f"the bytes that the perimeter {p['versione']} made it leave and without those that entered it",
                )
            )
    tot_prima = int(((vecchio.get("totals") or {}).get("bytes")) or 0)
    tot_dopo = int(totali.get("bytes") or 0) - entrati_da_fuori + uscito
    if tot_prima and tot_dopo < tot_prima * (1 - SOGLIA_CALO_ROTAZIONE):
        return False, (
            F(
                f"il calo totale ({tot_prima / 1024**3:.1f} → {int(totali.get('bytes') or 0) / 1024**3:.1f} GiB) non si "
                f"spiega coi {uscito / 1024**3:.1f} GiB che il perimetro {p['versione']} ha fatto uscire",
                f"the total drop ({tot_prima / 1024**3:.1f} → {int(totali.get('bytes') or 0) / 1024**3:.1f} GiB) is not "
                f"explained by the {uscito / 1024**3:.1f} GiB that the perimeter {p['versione']} moved out",
            )
        )
    return True, F(
        f"cambio firmato dal perimetro {p['versione']} ({', '.join(sorted(motivi))})",
        f"change signed by the perimeter {p['versione']} ({', '.join(sorted(motivi))})",
    )


def _tolto_col_si(nuovo: dict, nome: str, *, giro_rosso: bool) -> bool:
    ""



    if giro_rosso or not isinstance(nuovo, dict) or not _si_per(nuovo, nome):
        return False
    totali = nuovo.get("totals") if isinstance(nuovo.get("totals"), dict) else {}
    return (
        nuovo.get("verificato") is not False
        and not int(totali.get("unreadable") or 0)
        and not nuovo.get("radici_vuote")
    )



META_COL_SI = 0.5



ANCHE_COL_SI_PICCOLA = "piccola"
ANCHE_COL_SI_RADICI = "radici_sparite"


def _anche_col_si(nuovo: dict, vecchio: dict) -> str:
    ""




    if isinstance(nuovo, dict) and nuovo.get("radici_sparite_nel_giro"):
        return ANCHE_COL_SI_RADICI
    try:
        b_nuovo = int(((nuovo or {}).get("totals") or {})["bytes"])
    except (KeyError, TypeError, ValueError):
        return ANCHE_COL_SI_PICCOLA
    try:
        b_vecchio = int(((vecchio or {}).get("totals") or {}).get("bytes") or 0)
    except (TypeError, ValueError, AttributeError):
        b_vecchio = 0
    if b_vecchio and b_nuovo < b_vecchio * META_COL_SI:
        return ANCHE_COL_SI_PICCOLA
    return ""


def _ultima_rotazione_ferma_altrove(destination: Path, nomi: set[str], si: dict) -> list[str]:
    ""








    def quando(n: str) -> tuple[datetime, str]:
        try:
            t = datetime.fromisoformat(str(_manifest_di(destination / n).get("timestamp")))
            t = t if t.tzinfo else t.replace(tzinfo=UTC)
        except (TypeError, ValueError):
            t = datetime.min.replace(tzinfo=UTC)
        return t, n

    def girata(m: dict) -> bool:

        try:
            return bool(_giudice().copia_buona_dal_manifest(m))

        except Exception:  # noqa: BLE001
            return m.get("verificato") is not False

    m: dict = {}
    for n in sorted(nomi, key=quando, reverse=True):
        m = _manifest_di(destination / n)
        if girata(m):
            break
    else:
        return []
    ferma = m.get("rotazione_ferma")
    tenuti = [str(ferma.get("archivio") or "")] if isinstance(ferma, dict) else []
    attesa = m.get("rotazione_in_attesa")
    tenuti += [str(n) for n in attesa] if isinstance(attesa, list) else []
    fermi = {n for n in tenuti if n and n in nomi and n not in si}
    if isinstance(ferma, dict) and ferma.get("anche_col_si"):

        anche = str(ferma.get("archivio") or "")
        if anche in nomi:
            fermi.add(anche)
    return sorted(fermi)


def _col_si_da_togliere(
    destination: Path, suffix: str, keep: int, nome_nuovo: str, *, verifica: bool = True
) -> list[tuple[str, int]]:
    ""













    if keep < 1 or not verifica:
        return []
    si = _ok_cancellazioni()
    if not si:
        return []
    nomi = {
        f.name
        for f in destination.glob(f"sbk-{suffix}-2*.tar.gz.enc")
        if not f.name.endswith(".manifest.json") and Path(str(f) + ".manifest.json").exists()
    }
    fermi = _ultima_rotazione_ferma_altrove(destination, nomi - {nome_nuovo}, si)
    if fermi:
        log.info(
            F(
                "Il guardiano del disco non conta gli archivi col si': l'ultima rotazione di %s e' ferma su %s, che non ha "
                "il si' o resta anche col si'",
                "The disk guard does not count the archives with the yes: the last rotation of %s is stopped on %s, which does not have "
                "the yes or stays even with the yes",
            ),
            suffix,
            ", ".join(fermi),
        )
        return []
    ordinati = sorted(nomi | {nome_nuovo})
    out: list[tuple[str, int]] = []
    for n in ordinati[: max(len(ordinati) - keep, 0)]:
        if n == nome_nuovo or n not in si:
            continue
        try:
            out.append((n, (destination / n).stat().st_size))
        except OSError:
            continue
    return out


def _segna_rotazione(
    manifest_path: Path,
    nomi: list[str],
    ferma: dict | None = None,
    tolti_col_si: list[dict] | None = None,
) -> None:
    ""





    try:
        m = json.loads(manifest_path.read_text())
        if nomi:
            m["rotazione_in_attesa"] = sorted(set(nomi))
        if ferma:
            m["rotazione_ferma"] = {
                "archivio": str(ferma.get("archivio") or ""),
                "motivo": str(ferma.get("motivo") or ""),
            }
            if ferma.get("anche_col_si"):

                m["rotazione_ferma"]["anche_col_si"] = str(ferma["anche_col_si"])
        if tolti_col_si:
            m["rotazione_col_si"] = [
                {"archivio": str(t.get("archivio") or ""), "conti": str(t.get("conti") or "")}
                for t in tolti_col_si
            ]
        tmp = manifest_path.with_name(manifest_path.name + ".tmp")
        tmp.write_text(json.dumps(m, indent=2) + "\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, manifest_path)
    except (OSError, ValueError) as e:
        log.warning(
            F(
                "Rotazione ferma non scritta nel manifest: %s",
                "Stopped rotation not written in the manifest: %s",
            ),
            type(e).__name__,
        )


def _rotate_backups(
    destination: Path,
    suffix: str,
    keep: int,
    *,
    dry_run: bool,
    encrypted: bool = True,
    nuovo: Path | None = None,
    giro_rosso: bool = False,
    in_attesa: list[str] | None = None,
    ferma: dict | None = None,
    tolti_col_si: list[dict] | None = None,
) -> bool:
    ""






























    if encrypted:
        pattern = f"sbk-{suffix}-2*.tar.gz.enc"
    else:
        pattern = f"sbk-{suffix}-2*.tar.gz"

    backups = sorted(
        f
        for f in destination.glob(pattern)
        if not f.name.endswith(".manifest.json") and Path(str(f) + ".manifest.json").exists()
    )

    if keep < 1:
        log.error(
            F(
                "Rotazione SALTATA: keep %d toglierebbe anche l'archivio appena scritto",
                "Rotation SKIPPED: keep %d would also remove the archive just written",
            ),
            keep,
        )
        return False
    if len(backups) <= keep:
        return True

    to_remove = backups[: len(backups) - keep]

    col_si: list[dict] = []
    if nuovo is not None:

        to_remove = [x for x in to_remove if x.name != nuovo.name]
        nuovo_b = _byte_del_manifest(nuovo)
        nuovo_m = _manifest_di(nuovo)
        versione_nuovo = _versione_perimetro(nuovo_m)

        di_livello = re.fullmatch(r"l\d(-drive)?", suffix) is not None or "livello" in nuovo_m
        if not nuovo_m or (di_livello and versione_nuovo is None):
            log.error(
                F(
                    "Rotazione SALTATA: il manifest di %s %s, non so con che cosa confrontare gli archivi di prima. "
                    "Niente e' stato cancellato.",
                    "Rotation SKIPPED: the manifest of %s %s, I do not know what to compare the previous archives with. "
                    "Nothing was deleted.",
                ),
                nuovo.name,
                F("non si legge", "cannot be read")
                if not nuovo_m
                else F("non porta il perimetro delle regole", "does not carry the rules perimeter"),
            )
            return False


        for x in to_remove:
            b = _byte_del_manifest(x)
            x_m = _manifest_di(x)
            cambio = _versione_perimetro(x_m) != versione_nuovo
            calo = nuovo_b is not None and bool(b) and nuovo_b < b * (1 - SOGLIA_CALO_ROTAZIONE)
            if not (cambio or calo):
                continue
            firmato, perche = _calo_firmato(nuovo_m, x_m, x.name, giro_rosso=giro_rosso)
            if firmato:
                log.warning(
                    F(
                        "Rotazione con %s: il nuovo archivio legge %.1f GiB, %s %.1f GiB; %s",
                        "Rotation with %s: the new archive reads %.1f GiB, %s %.1f GiB; %s",
                    ),
                    F("calo", "a drop") if calo else F("perimetro nuovo", "a new perimeter"),
                    (nuovo_b or 0) / 1024**3,
                    x.name,
                    (b or 0) / 1024**3,
                    perche,
                )
                continue
            anche = (
                _anche_col_si(nuovo_m, x_m)
                if _tolto_col_si(nuovo_m, x.name, giro_rosso=giro_rosso)
                else ""
            )
            if anche:


                perche_anche = (
                    F(
                        "cartelle sparite durante il giro della copia nuova",
                        "folders vanished during the run of the new copy",
                    )
                    if anche == ANCHE_COL_SI_RADICI
                    else F(
                        f"la copia nuova legge meno del {int(META_COL_SI * 100)}% della vecchia",
                        f"the new copy reads less than {int(META_COL_SI * 100)}% of the old one",
                    )
                )
                if in_attesa is not None and versione_nuovo is not None:
                    in_attesa.extend(
                        y.name
                        for y in to_remove
                        if _versione_perimetro(_manifest_di(y)) is None
                        and not _si_per(nuovo_m, y.name)
                    )
                if ferma is not None:
                    ferma.update(
                        archivio=x.name,
                        motivo=F(
                            f"col si', ma {perche_anche}; {perche}",
                            f"with the yes, but {perche_anche}; {perche}",
                        ),
                        anche_col_si=anche,
                    )
                log.error(
                    F(
                        "Rotazione SALTATA anche col si' registrato per %s: %s (il nuovo archivio legge %.1f GiB, il "
                        "vecchio %.1f GiB). Niente e' stato cancellato.",
                        "Rotation SKIPPED even with the yes on record for %s: %s (the new archive reads %.1f GiB, the "
                        "old one %.1f GiB). Nothing was deleted.",
                    ),
                    x.name,
                    perche_anche,
                    (nuovo_b or 0) / 1024**3,
                    (b or 0) / 1024**3,
                )
                return False
            if _tolto_col_si(nuovo_m, x.name, giro_rosso=giro_rosso):

                log.warning(
                    F(
                        "Rotazione col si' registrato per %s: il nuovo archivio legge %.1f GiB, il vecchio %.1f GiB; "
                        "i conti non tornano (%s), si toglie se nessun altro archivio ferma la rotazione",
                        "Rotation with the yes on record for %s: the new archive reads %.1f GiB, the old one %.1f GiB; "
                        "the counts do not add up (%s), it is removed if no other archive stops the rotation",
                    ),
                    x.name,
                    (nuovo_b or 0) / 1024**3,
                    (b or 0) / 1024**3,
                    perche,
                )
                col_si.append({"archivio": x.name, "conti": perche})
                continue
            if in_attesa is not None and versione_nuovo is not None:
                in_attesa.extend(
                    y.name
                    for y in to_remove
                    if _versione_perimetro(_manifest_di(y)) is None and not _si_per(nuovo_m, y.name)
                )
            come = (
                F(
                    f"calo oltre il {int(SOGLIA_CALO_ROTAZIONE * 100)}%",
                    f"drop over {int(SOGLIA_CALO_ROTAZIONE * 100)}%",
                )
                if calo
                else F(
                    "scritto con un altro perimetro delle regole",
                    "written with a different rules perimeter",
                )
            )


            aspetta_si = (
                versione_nuovo is not None
                and _versione_perimetro(x_m) is None
                and not _si_per(nuovo_m, x.name)
            )
            if ferma is not None and not aspetta_si:
                ferma.update(archivio=x.name, motivo=f"{come}; {perche}")
            log.error(
                F(
                    "Rotazione SALTATA: il nuovo archivio legge %.1f GiB, quello che toglierei %.1f GiB "
                    "(%s, %s). Niente e' stato cancellato.",
                    "Rotation SKIPPED: the new archive reads %.1f GiB, the one I would remove %.1f GiB "
                    "(%s, %s). Nothing was deleted.",
                ),
                (nuovo_b or 0) / 1024**3,
                (b or 0) / 1024**3,
                come,
                perche,
            )
            return False
    if tolti_col_si is not None:
        tolti_col_si.extend(col_si)
    for old in to_remove:
        if dry_run:
            log.info("[dry-run] Would remove: %s", old.name)
        else:
            old.unlink()
            log.info("Removed old backup: %s", old.name)
            manifest = Path(str(old) + ".manifest.json")
            if manifest.exists():
                manifest.unlink()
                log.info("Removed old manifest: %s", manifest.name)

            prova = Path(str(old) + SUFFISSO_PROVA)
            if prova.exists():
                prova.unlink()
                log.info("Removed old restore test: %s", prova.name)
    return True







def list_backups(destination: Path) -> None:
    ""
    if not destination.exists():
        print(f"No backup directory at {destination}")
        return

    backups = sorted(
        f
        for f in destination.glob("sbk-*")
        if (f.suffix in (".gz", ".enc")) and not f.name.endswith(".manifest.json")
    )
    if not backups:
        print(f"No backups found in {destination}")
        return

    gb = 1024**3
    mb = 1024**2
    print(f"Backups in {destination}:")
    print()
    total_size = 0
    for b in backups:
        size = b.stat().st_size
        total_size += size
        mtime = datetime.fromtimestamp(b.stat().st_mtime).astimezone()
        size_str = f"{size / gb:.1f} GB" if size >= gb else f"{size / mb:.1f} MB"
        enc = " [encrypted]" if b.name.endswith(".enc") else ""
        has_m = Path(str(b) + ".manifest.json").exists()
        mani = " +manifest" if has_m else ""
        print(f"  {b.name}  {size_str}  ({mtime:%Y-%m-%d %H:%M %Z}){enc}{mani}")
    print()
    total_str = f"{total_size / gb:.1f} GB" if total_size >= gb else f"{total_size / mb:.0f} MB"
    print(f"Total: {len(backups)} backups, {total_str}")







def _keep_valido(testo: str) -> int:
    ""
    n = int(testo)
    if n < 1:
        raise argparse.ArgumentTypeError(
            F(
                "--keep vuole almeno 1: con 0 si toglierebbe anche l'archivio nuovo",
                "--keep needs at least 1: with 0 the new archive would be removed too",
            )
        )
    return n


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SBK Backup -- multi-source encrypted backup with rotation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            f"The encryption key lives only in your Keychain ({ENC_SERVICE}/{ENC_ACCOUNT}); SBK writes no\n"
            "other copy. Keep one offline yourself (it prints the key):\n"
            f"  {EXPORT_KEY_HINT}\n"
            "Put it back on a new machine with:\n"
            f"  {IMPORT_KEY_HINT}\n"
            "or restore without the Keychain: --restore <archive> --to <dir> --key-from-stdin"
        ),
    )
    parser.add_argument("--config-only", action="store_true", help="Config files only")
    parser.add_argument(
        "--destination",
        type=Path,
        default=DEFAULT_DESTINATION,
        help=f"Destination dir (default: {DEFAULT_DESTINATION})",
    )
    parser.add_argument(
        "--keep",
        type=_keep_valido,
        default=DEFAULT_KEEP,
        help=f"Backups to retain (default: {DEFAULT_KEEP})",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without executing")
    parser.add_argument("--list", action="store_true", help="List backups")
    parser.add_argument(
        "--min-free-ratio",
        type=float,
        default=DEFAULT_MIN_FREE_RATIO,
        help=f"Free-space guard ratio (default: {DEFAULT_MIN_FREE_RATIO})",
    )
    parser.add_argument(
        "--skip-space-check",
        action="store_true",
        help="Skip the pre-backup free-space guard",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip the post-backup integrity check",
    )
    parser.add_argument(
        "--no-encrypt",
        action="store_true",
        help="Write plaintext .tar.gz (NOT recommended)",
    )
    parser.add_argument(
        "--with-transcripts",
        action="store_true",
        help="Include Claude session transcripts",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="Encryption round-trip self-check",
    )
    parser.add_argument(
        "--restore",
        type=Path,
        metavar="FILE",
        help="Restore an archive",
    )
    parser.add_argument(
        "--to",
        type=Path,
        metavar="DIR",
        help="Target directory for --restore",
    )
    parser.add_argument(
        "--key-from-stdin",
        dest="chiave_da_stdin",
        action="store_true",
        help="--restore: ask for the key (or read it from stdin) instead of the Keychain, e.g. on a new Mac",
    )
    parser.add_argument(
        "--allow-legacy",
        dest="consenti_legacy",
        action="store_true",
        help="--restore: accept the old openssl-CBC archives",
    )
    parser.add_argument(
        "--allow-plaintext",
        dest="consenti_in_chiaro",
        action="store_true",
        help="--restore: accept an unencrypted tar.gz (extracted anyway with the safety filter)",
    )
    parser.add_argument(
        "--trial",
        dest="prova",
        type=Path,
        metavar="ARCHIVE",
        help="restore trial without writing: HMAC and a sample of files compared with the live data",
    )
    parser.add_argument(
        "--sample",
        dest="campione",
        type=int,
        metavar="N",
        default=500,
        help="with --trial: how many files to compare with the live data (default 500)",
    )
    parser.add_argument(
        "--level",
        dest="livello",
        type=int,
        choices=(1, 2, 3),
        help="only the files of one level (tools/infrastructure/sb_livelli.py), always encrypted",
    )
    parser.add_argument(
        "--per-drive",
        action="store_true",
        help="with --level: leave out what is only on the disk (the roots marked disk-only)",
    )
    parser.add_argument(
        "--anche-a-mano",
        action="store_true",
        help=F(
            "con --livello: anche le cartelle che il giro non apre (~/Downloads, cartella protetta da macOS); solo a mano",
            "with --livello: also the folders the run does not open (~/Downloads, a folder protected by macOS); by hand only",
        ),
    )

    parser.add_argument("--encrypt", action="store_true", help=argparse.SUPPRESS)
    # Older Italian names, kept as hidden aliases.
    parser.add_argument("--chiave-da-stdin", dest="chiave_da_stdin", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--consenti-legacy", dest="consenti_legacy", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--consenti-in-chiaro", dest="consenti_in_chiaro", action="store_true", help=argparse.SUPPRESS
    )
    parser.add_argument("--prova", dest="prova", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--campione", dest="campione", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--livello", dest="livello", type=int, choices=(1, 2, 3), help=argparse.SUPPRESS)

    args = parser.parse_args()
    if args.livello is not None and (args.no_encrypt or args.config_only or args.with_transcripts):
        parser.error(
            "--level is always encrypted and chooses the transcripts itself: no --no-encrypt, --config-only, --with-transcripts"
        )
    if args.per_drive and args.livello is None:
        parser.error("--per-drive only applies with --level")
    if args.anche_a_mano and args.livello is None:
        parser.error(
            F(
                "--anche-a-mano vale solo con --livello",
                "--anche-a-mano is valid only with --livello",
            )
        )
    if args.anche_a_mano and os.environ.get("SB_BACKUP_GIRO") == "1":
        parser.error(
            F(
                "--anche-a-mano si lancia a mano, mai dal giro",
                "--anche-a-mano is run by hand, never from the scheduled run",
            )
        )
    global ANCHE_A_MANO
    ANCHE_A_MANO = args.anche_a_mano

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",

        datefmt="%d/%m/%Y %H:%M:%S %z",
    )

    if args.self_check:
        ok = _self_check_encryption()
        print("PASS" if ok else "FAIL")
        sys.exit(0 if ok else 1)

    if args.restore:
        if not args.to:
            parser.error("--restore requires --to <directory>")
        if not args.restore.exists():
            log.error("Archive not found: %s", args.restore)
            sys.exit(1)
        ok = do_restore(
            args.restore,
            args.to,
            chiave_da_stdin=args.chiave_da_stdin,
            consenti_legacy=args.consenti_legacy,
            consenti_in_chiaro=args.consenti_in_chiaro,
        )
        sys.exit(0 if ok else 1)

    if args.list:
        list_backups(args.destination)
        return

    if args.prova:
        ok = prova_campione(args.prova, args.campione, chiave_da_stdin=args.chiave_da_stdin)


        dettaglio = f"sample test of {Path(args.prova).name}"
        if not ok and _ULTIMA_PROVA.get("esito"):
            dettaglio += f": {_ULTIMA_PROVA['esito']}"
        _esito("ok" if ok else "failed", dettaglio)
        sys.exit(0 if ok else 1)

    result = do_backup(
        destination=args.destination,
        config_only=args.config_only,
        keep=args.keep,
        dry_run=args.dry_run,
        min_free_ratio=args.min_free_ratio,
        skip_space_check=args.skip_space_check,
        verify=not args.no_verify,
        encrypt=not args.no_encrypt,
        with_transcripts=args.with_transcripts,
        livello=args.livello,
        per_drive=args.per_drive,
    )

    if result:
        print(f"\nBackup saved: {result}")
        if args.livello is not None and _GIRO_ROSSO:

            sys.exit(USCITA_ROSSO)
    elif not args.dry_run and not args.list:
        sys.exit(1)



_NON_GIRI = ("--restore", "--list", "--self-check", "--dry-run")


def e_un_giro(argv: list[str], env: dict[str, str]) -> bool:
    ""






    nomi = {a.split("=", 1)[0] for a in argv}
    if nomi & set(_NON_GIRI):
        return False
    if "--prova" in nomi:
        return env.get("SB_BACKUP_GIRO") == "1"
    return True


if __name__ == "__main__":


    import sys as _sys
    from pathlib import Path as _P

    _sys.path.insert(0, str(_P(__file__).resolve().parents[2] / "tools" / "jobs"))

    def _uscita(_codice) -> None:
        return None

    try:
        from jb_auto import aggancia as _aggancia
        from jb_auto import uscita as _uscita

        if e_un_giro(_sys.argv[1:], dict(os.environ)):
            _aggancia("com.sbk.backup")

    except Exception:  # noqa: BLE001 -- the ledger must not break the work
        pass



    try:
        main()
    except SystemExit as _e:
        _uscita(_e.code)
        raise

""





















from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timedelta

SCHEMA = 1
GIORNI_TENUTI = 30
ATTESA_LUCCHETTO_S = 2.0


def percorso() -> str:
    ""

    da_env = os.environ.get("SB_AVVISI_DETTI")
    if da_env:
        return da_env
    radice = os.environ.get("SBK_DATA_ROOT") or os.path.join(
        os.path.expanduser("~"), ".sbk-data"
    )
    return os.path.join(radice, "system", "avvisi", "detti.json")


def _secco() -> bool:
    return os.environ.get("SB_AVVISI_SECCO", "") not in ("", "0")


def _adesso() -> datetime:
    return datetime.now().astimezone()


def _data(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso))
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


def impronta_di(*parti) -> str:
    ""
    testo = "|".join(str(p or "") for p in parti)
    return hashlib.sha1(testo.encode("utf-8")).hexdigest()[:12]


def _leggi(p: str) -> tuple[dict, bool]:
    ""
    try:
        with open(p, encoding="utf-8") as fh:
            dati = json.load(fh)
    except FileNotFoundError:
        return {}, True
    except Exception:  # noqa: BLE001
        return {}, False
    if (
        not isinstance(dati, dict)
        or dati.get("schema") != SCHEMA
        or not isinstance(dati.get("voci"), dict)
    ):
        return {}, False
    return {k: v for k, v in dati["voci"].items() if isinstance(v, dict)}, True


def gia_detto(chiave: str, impronta: str, finestra_ore: float | None = None) -> str | None:
    ""

    try:
        if not chiave:
            return None
        if finestra_ore is not None and float(finestra_ore) <= 0:
            return None
        voci, _ = _leggi(percorso())
        v = voci.get(str(chiave))
        if not v or v.get("impronta") != str(impronta):
            return None
        ultima = _data(v.get("ultima"))
        if ultima is None:
            return None
        if finestra_ore is not None and _adesso() - ultima > timedelta(hours=float(finestra_ore)):
            return None
        return v.get("ultima")
    except Exception:  # noqa: BLE001
        return None


class _Lucchetto:
    ""

    def __init__(self, p: str):
        self.p = p
        self.fd = None
        self.preso = False

    def __enter__(self):
        try:
            import fcntl

            os.makedirs(os.path.dirname(self.p), exist_ok=True)
            self.fd = os.open(self.p, os.O_RDWR | os.O_CREAT, 0o600)
            fine = time.time() + ATTESA_LUCCHETTO_S
            while True:
                try:
                    fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self.preso = True
                    break
                except BlockingIOError:
                    if time.time() >= fine:
                        break
                    time.sleep(0.05)
        except Exception:  # noqa: BLE001
            self.preso = False
        return self

    def __exit__(self, *_):
        if self.fd is not None:
            try:
                import fcntl

                fcntl.flock(self.fd, fcntl.LOCK_UN)
            except Exception:  # noqa: BLE001
                pass
            os.close(self.fd)


def _rinomina_rotto(p: str) -> str | None:
    nome = os.path.join(
        os.path.dirname(p), "detti.rotto-" + _adesso().strftime("%Y%m%d-%H%M%S") + ".json"
    )
    try:
        os.replace(p, nome)
        return nome
    except OSError:
        return None


def segna_molti(coppie) -> int:
    ""

    coppie = [(str(c), str(i)) for c, i in (coppie or []) if c]
    if not coppie or _secco():
        return 0
    p = percorso()
    try:
        with _Lucchetto(p[: -len(".json")] + ".lock" if p.endswith(".json") else p + ".lock") as lu:
            if not lu.preso:
                return 0
            voci, buono = _leggi(p)
            if not buono and os.path.exists(p):
                _rinomina_rotto(p)
            adesso = _adesso()
            limite = adesso - timedelta(days=GIORNI_TENUTI)
            voci = {k: v for k, v in voci.items() if (_data(v.get("ultima")) or adesso) >= limite}
            ora = adesso.isoformat(timespec="seconds")
            for chiave, impronta in coppie:
                prima = voci.get(chiave) or {}
                volte = int(prima.get("volte") or 0) + 1 if prima.get("impronta") == impronta else 1
                voci[chiave] = {"impronta": impronta, "ultima": ora, "volte": volte}
            os.makedirs(os.path.dirname(p), exist_ok=True)
            provvisorio = os.path.join(os.path.dirname(p), "." + os.path.basename(p) + ".tmp")
            with open(provvisorio, "w", encoding="utf-8") as fh:
                json.dump(
                    {"schema": SCHEMA, "voci": voci},
                    fh,
                    ensure_ascii=False,
                    indent=1,
                    sort_keys=True,
                )
            os.replace(provvisorio, p)
            return len(coppie)
    except Exception:  # noqa: BLE001
        return 0


def segna_detto(chiave: str, impronta: str) -> bool:
    return segna_molti([(chiave, impronta)]) == 1


def elenco(giorni: float = 7) -> dict:
    ""
    voci, buono = _leggi(percorso())
    limite = _adesso() - timedelta(days=float(giorni))
    dentro = [
        {"chiave": k, **v} for k, v in voci.items() if (_data(v.get("ultima")) or limite) > limite
    ]
    dentro.sort(key=lambda v: v.get("ultima") or "", reverse=True)
    return {"file": "ok" if buono else "illeggibile", "voci": dentro}

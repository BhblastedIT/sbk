""













from __future__ import annotations

import re
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


OPENSSL = "/usr/bin/openssl"

_UTC = timezone.utc  # noqa: UP017

_RIGA_IDENTITA = re.compile(r'\)\s+([0-9A-F]{40})\s+"([^"]+)"')
_CERTIFICATO = re.compile(
    r"SHA-1 hash: ([0-9A-F]{40})\s*\n(-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----)",
    re.S,
)


@dataclass(frozen=True)
class Identita:
    impronta: str
    nome: str
    scadenza: datetime
    team: str

    def giorni(self, adesso: datetime | None = None) -> int:
        return giorni_alla_scadenza(self.scadenza, adesso)


def _corri(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30, **kw)


def giorni_alla_scadenza(scadenza: datetime, adesso: datetime | None = None) -> int:
    ""
    adesso = adesso or datetime.now(_UTC)
    return int((scadenza - adesso).total_seconds() // 86400)


def _campi(uscita: str) -> tuple[datetime | None, str]:
    ""

    scadenza = None
    m = re.search(r"notAfter=(.+)", uscita)
    if m:
        try:
            scadenza = datetime.strptime(
                " ".join(m.group(1).split()), "%b %d %H:%M:%S %Y %Z"
            ).replace(tzinfo=_UTC)
        except ValueError:
            scadenza = None
    t = re.search(r"OU\s*=\s*([A-Z0-9]+)", uscita)
    return scadenza, (t.group(1) if t else "")


def identita_valide(tipo: str) -> list[Identita]:
    ""

    try:
        r = _corri(["security", "find-identity", "-v", "-p", "codesigning"])
        coppie = [(i, n) for i, n in _RIGA_IDENTITA.findall(r.stdout) if n.startswith(tipo + ":")]
        pem_di: dict[str, str] = {}
        for nome in sorted({n for _, n in coppie}):
            uscita = _corri(["security", "find-certificate", "-a", "-Z", "-p", "-c", nome]).stdout
            for impronta, pem in _CERTIFICATO.findall(uscita):
                pem_di[impronta] = pem
        out: list[Identita] = []
        viste: set[str] = set()
        for impronta, nome in coppie:

            if impronta in viste or impronta not in pem_di:
                continue
            viste.add(impronta)
            x = _corri([OPENSSL, "x509", "-noout", "-enddate", "-subject"], input=pem_di[impronta])
            scadenza, team = _campi(x.stdout)
            if scadenza:
                out.append(Identita(impronta, nome, scadenza, team))
        return out
    except (OSError, subprocess.SubprocessError):
        return []


def scegli(tipo: str, team: str | None = None, adesso: datetime | None = None) -> Identita | None:
    ""

    adesso = adesso or datetime.now(_UTC)
    candidate = [
        i for i in identita_valide(tipo) if (team is None or i.team == team) and i.scadenza > adesso
    ]
    return max(candidate, key=lambda i: i.scadenza) if candidate else None


def firma_dell_app(app: Path) -> Identita | None:
    ""


    try:
        with tempfile.TemporaryDirectory(prefix="sb-firma-") as d:
            prefisso = str(Path(d) / "certificato")
            _corri(["codesign", "-d", f"--extract-certificates={prefisso}", str(app)])
            primo = Path(prefisso + "0")
            if not primo.exists():
                return None
            x = _corri(
                [
                    OPENSSL,
                    "x509",
                    "-inform",
                    "DER",
                    "-in",
                    str(primo),
                    "-noout",
                    "-enddate",
                    "-subject",
                    "-fingerprint",
                    "-sha1",
                ]
            )
    except (OSError, subprocess.SubprocessError):
        return None
    scadenza, team = _campi(x.stdout)
    f = re.search(r"Fingerprint=([0-9A-Fa-f:]+)", x.stdout)
    nome = re.search(r"CN\s*=\s*([^/,\n]+)", x.stdout)
    if not scadenza:
        return None
    return Identita(
        (f.group(1).replace(":", "").upper() if f else ""),
        (nome.group(1).strip() if nome else ""),
        scadenza,
        team,
    )

#!/usr/bin/env python3
"""Versions of the app: the release manifest tools/secondbrain/versioni.json (current version and
history), and the proposal for the next version from the commits that touched the app since the last release.

Usage: uv run python tools/secondbrain/sb_versioni.py [--bump | --fotografa]   (prints the manifest, or the proposed
bump; --fotografa writes the merged history back into the manifest)
"""




from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path



if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_lingua import F  # noqa: E402

QUI = Path(__file__).resolve().parent
ROOT = QUI.parents[1]
MANIFEST = QUI / "versioni.json"


MODIFICHE = QUI / "modifiche.json"

AREA_APP = "tools/secondbrain/app"
AREA_BACKEND = ("tools/secondbrain/sb-app.py", "tools/secondbrain/sb_")


def _git(args: list[str], timeout: int = 30) -> str:
    try:
        r = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout
        )
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""






REGISTRO_VIVO = (
    Path(os.environ.get("SBK_DATA_ROOT", str(Path.home() / ".sbk-data")))
    / "system"
    / "secondbrain-versioni-installate.jsonl"
)


def _manifest() -> dict:
    ""
    try:
        d = json.loads(MANIFEST.read_text())
        if isinstance(d, dict) and "corrente" in d and isinstance(d.get("storia"), list):
            return d
    except Exception:
        pass
    return {"corrente": "0.0.0", "storia": []}


def _registro_vivo() -> list[dict]:
    ""
    out = []
    try:
        righe = REGISTRO_VIVO.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for r in righe:
        try:
            e = json.loads(r)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("versione"):
            out.append(e)
    return out


def leggi() -> dict:
    ""

    d = _manifest()
    vive = _registro_vivo()
    if not vive:
        return d
    viste = {e.get("contenuto") for e in d["storia"] if e.get("contenuto")}
    nuove = []
    for e in reversed(vive):
        c = e.get("contenuto")
        if c and c in viste:
            continue
        if c:
            viste.add(c)
        nuove.append(e)
    storia = sorted([*nuove, *d["storia"]], key=lambda e: str(e.get("data") or ""), reverse=True)
    swift = [str(e["versione"]) for e in vive if e.get("canale") == "swift"]
    corrente = max([str(d.get("corrente") or "0.0.0"), *swift], key=_ver_tuple)
    return {**d, "corrente": corrente, "storia": storia}


def _scrivi(d: dict) -> None:
    ""
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, MANIFEST)


def corrente() -> str:
    ""
    return str(leggi().get("corrente") or "0.0.0")






_UNIONE = re.compile(r"^Merge (branch|remote-tracking branch|pull request|commit|tag) ")


def _e_unione(s: str) -> bool:
    return bool(_UNIONE.match(str(s or "").strip()))


def storia() -> list[dict]:
    ""
    out = []
    for e in leggi().get("storia") or []:
        if isinstance(e.get("novita"), list) and any(_e_unione(n) for n in e["novita"]):
            e = {**e, "novita": [n for n in e["novita"] if not _e_unione(n)]}
        out.append(e)
    return out


def trova_per_impronta(contenuto: str) -> dict | None:
    ""

    if not contenuto:
        return None
    for e in storia():
        if e.get("contenuto") == contenuto:
            return e
    return None


def _ver_tuple(v: str) -> tuple[int, int, int]:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", v or "")
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)  # type: ignore[return-value]




def _sigla_dell_edizione() -> str:
    ""

    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(
            "sb_nome_app", Path(__file__).resolve().parent / "sb_nome_app.py"
        )
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return str(modulo.SIGLA)

    except Exception:  # noqa: BLE001
        return "SB"








CARTELLA_APP = Path.home() / "Library/Application Support/local.sbk.secondbrain"
ARCHIVIO_VERSIONI = CARTELLA_APP / "versioni.noindex"
ARCHIVIO_VECCHIO = CARTELLA_APP / "versioni"




APP_INSTALLATA = Path(f"/Applications/{_sigla_dell_edizione()}.app/Contents/Info.plist")
APP_INSTALLATA_VECCHIA = Path("/Applications/SecondBrain.app/Contents/Info.plist")


def plist_installata() -> Path:
    ""
    if not APP_INSTALLATA.exists() and APP_INSTALLATA_VECCHIA.exists():
        return APP_INSTALLATA_VECCHIA
    return APP_INSTALLATA


def cartelle_archiviate() -> list[Path]:
    ""
    out: list[Path] = []
    for base in (ARCHIVIO_VERSIONI, ARCHIVIO_VECCHIO):
        try:
            out += [d for d in base.iterdir() if d.is_dir()]
        except OSError:
            pass
    return out


def _versioni_viste() -> list[str]:
    ""

    viste: list[str] = []
    try:
        import plistlib

        viste.append(
            str(
                plistlib.loads(plist_installata().read_bytes()).get("CFBundleShortVersionString")
                or ""
            )
        )
    except (OSError, ValueError):
        pass
    viste += [d.name.split("+", 1)[0] for d in cartelle_archiviate()]
    return [v for v in viste if re.match(r"^\d+\.\d+\.\d+", v)]


def _commit_app_corrente() -> str:
    ""
    return _git(["log", "-1", "--format=%h", "--", AREA_APP])


def proponi_bump(da_commit: str | None = None) -> dict:
    ""



    base = leggi()



    attuale = max([str(base.get("corrente") or "0.0.0"), *_versioni_viste()], key=_ver_tuple)
    ma, mi, pa = _ver_tuple(attuale)

    if not da_commit:
        st = base.get("storia") or []
        da_commit = (st[0].get("commit") if st else "") or ""
    intervallo = f"{da_commit}..HEAD" if da_commit else "HEAD"
    grezzo = _git(["log", intervallo, "--format=%h%x09%s", "--", AREA_APP])
    righe = [r for r in grezzo.splitlines() if "\t" in r]
    soggetti = [r.split("\t", 1)[1].strip() for r in righe]
    novita = [_pulisci_soggetto(s) for s in soggetti if not _e_unione(s)]
    novita = [n for n in novita if n]
    if any(re.match(r"^feat(\(|:|!)", s) for s in soggetti):
        livello, prossima = "minor", f"{ma}.{mi + 1}.0"
    elif soggetti:
        livello, prossima = "patch", f"{ma}.{mi}.{pa + 1}"
    else:
        livello, prossima = "patch", f"{ma}.{mi}.{pa + 1}"
    return {
        "prossima": prossima,
        "livello": livello,
        "novita": novita,
        "commit": _commit_app_corrente(),
    }


_TIPO = re.compile(r"^(feat|fix|refactor|perf|chore|docs|content|style|test)(\([^)]*\))?(!)?:\s*")


def _pulisci_soggetto(s: str) -> str:
    ""

    s = _TIPO.sub("", s).strip()
    return s[:1].upper() + s[1:] if s else s



FIRMA_AD_HOC = "ad hoc signature (the Mac permissions are lost at every build)"

_FIRMA_TEAM = re.compile(r"team [A-Z0-9]+")
_FIRMA_PARENTESI = re.compile(r"([^()]*?)\s*\((.*)\)\s*", re.S)


def firma_per_registro(firma: str) -> tuple[str, bool]:
    ""



    f = str(firma or "")
    m = _FIRMA_PARENTESI.fullmatch(f)
    if "@" not in f and "(" not in f and ")" not in f:
        return f, False
    if m and "@" not in m.group(1) and (_FIRMA_TEAM.fullmatch(m.group(2)) or f == FIRMA_AD_HOC):
        return f, False
    testa = (m.group(1) if m else re.split(r"[()]", f, maxsplit=1)[0]).strip()
    testa = re.split(r"\s+\S*@", testa, maxsplit=1)[0].strip() if "@" in testa else testa
    testa = testa if testa and "@" not in testa else "firma"
    team = _FIRMA_TEAM.findall(m.group(2)) if m else []
    return (f"{testa} ({team[-1]})" if team else testa), True


def aggiungi_rilascio(
    versione: str,
    commit: str,
    contenuto: str,
    firma: str,
    canale: str,
    novita: list[str],
    data: str | None = None,
    sporco: bool = False,
    modifiche: Path | str | None = None,
) -> dict:
    ""

    import datetime

    d = leggi()
    st = d.get("storia") or []
    if st and st[0].get("contenuto") == contenuto and st[0].get("canale") == canale:
        return d
    firma, ridotta = firma_per_registro(firma)
    if ridotta:
        print(
            F(
                f"⚠️ la firma del rilascio non era nella forma attesa: scritta ridotta a «{firma}»",
                f"⚠️ the release signature was not in the expected form: shortened to “{firma}”",
            )
        )
    entry = {
        "versione": versione,
        "data": data or datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "commit": commit,
        "contenuto": contenuto,
        "firma": firma,
        "canale": canale,
        "novita": list(novita or []),
    }
    if sporco:

        entry["nota"] = F(
            f"costruita da {commit} con modifiche non ancora salvate ({commit}+)",
            f"built from {commit} with changes not saved yet ({commit}+)",
        )
    REGISTRO_VIVO.parent.mkdir(parents=True, exist_ok=True)
    riga = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(REGISTRO_VIVO, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, riga)
    finally:
        os.close(fd)
    if modifiche:
        dai_versione_alle_modifiche(modifiche, versione)
    return leggi()


def dai_versione_alle_modifiche(percorso: Path | str, versione: str) -> int:
    ""


    p = Path(percorso)
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    voci = dati.get("voci") if isinstance(dati, dict) else None
    if not isinstance(voci, list):
        return 0
    date = 0
    for v in voci:


        if (
            isinstance(v, dict)
            and v.get("canale") != "motore"
            and not str(v.get("versione") or "").strip()
        ):
            v["versione"] = versione
            date += 1
    if date:
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    return date


def fotografa() -> dict:
    ""

    d = leggi()
    _scrivi(d)
    return d


if __name__ == "__main__":
    import argparse

    _ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ap.add_argument("--bump", action="store_true", help="propose the next version from the commits since the last")
    _ap.add_argument(
        "--fotografa", action="store_true", help="write the merged history (manifest + live register) into the manifest"
    )
    _a = _ap.parse_args()
    if _a.bump:
        print(json.dumps(proponi_bump(), ensure_ascii=False, indent=2))
    elif _a.fotografa:
        d = fotografa()
        print(f"versioni.json: corrente {d['corrente']}, {len(d['storia'])} voci")
    else:
        print(json.dumps(leggi(), ensure_ascii=False, indent=2))

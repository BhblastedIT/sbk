#!/usr/bin/env python3
""


















































from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


_MOTORE = str(Path(__file__).resolve().parents[1] / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)

from audio import au_scheda as S  # noqa: E402
from sb_lingua import F  # noqa: E402


VARIABILE = "SB_MEMO_SISTEMA"

ESTENSIONI = (".m4a", ".qta")
DB = "CloudRecordings.db"
DB_FILE = (DB, f"{DB}-wal", f"{DB}-shm")

EPOCA_APPLE = dt.datetime(2001, 1, 1, tzinfo=dt.UTC)

_RX_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{7,63}$")
VERSIONE_ELENCO = 1

TOLTI = "tolti"


FRASI = {
    "non_indicata": "The Voice Memos folder is not set for this data root, the step does not read it.",
    "assente": "The Voice Memos folder is not on this Mac. The memos already copied stay as they are.",
    "permesso": "The Voice Memos folder cannot be read from here, it needs Full Disk Access. "
    "The memos already copied stay as they are.",
    "db": "The Voice Memos app list cannot be read. The memos already copied stay as they are.",
}


def cartella_vera() -> Path:
    ""
    return (
        Path.home()
        / "Library"
        / "Group Containers"
        / "group.com.apple.VoiceMemos.shared"
        / "Recordings"
    )


def _radice_di_casa(radice: Path) -> bool:
    try:
        return radice.resolve() == (Path.home() / ".sbk-data").resolve()
    except OSError:
        return False


def cartella_sistema(radice: Path) -> Path | None:
    ""
    if os.environ.get(VARIABILE):
        return Path(os.environ[VARIABILE])
    return cartella_vera() if _radice_di_casa(radice) else None


def data_apple(secondi: Any) -> str:
    ""
    try:
        return (EPOCA_APPLE + dt.timedelta(seconds=float(secondi))).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError):
        return ""


def _adesso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _iso_mtime(ns: int) -> str:
    return dt.datetime.fromtimestamp(ns / 1e9).astimezone().isoformat(timespec="seconds")


class NonSiLegge(Exception):
    ""

    def __init__(self, perche: str, dettaglio: str = "") -> None:
        super().__init__(perche)
        self.perche = perche
        self.dettaglio = dettaglio



VARIABILE_PROVA = "SB_MEMO_PROVA_ACCESSO"


def file_prova_accesso() -> list[Path]:
    ""


    if os.environ.get(VARIABILE_PROVA):
        return [Path(os.environ[VARIABILE_PROVA])]
    nome = Path("Library") / "Application Support" / "com.apple.TCC" / "TCC.db"
    return [Path.home() / nome, Path("/") / nome]


def accesso_completo() -> bool:
    ""





    for f in file_prova_accesso():
        try:
            with open(f, "rb") as fh:
                fh.read(1)
        except FileNotFoundError:
            continue
        except OSError:
            return False
        return True
    return False


def _nomi_nella_cartella(cartella: Path) -> set[str]:
    try:
        return set(os.listdir(cartella))
    except PermissionError as e:
        raise NonSiLegge("permesso", type(e).__name__) from e
    except (FileNotFoundError, NotADirectoryError) as e:
        raise NonSiLegge("assente", type(e).__name__) from e
    except OSError as e:
        raise NonSiLegge("permesso", type(e).__name__) from e


def leggi_db(cartella: Path) -> list[dict[str, Any]]:
    ""

    with tempfile.TemporaryDirectory(prefix="sb-memo-db-") as tmp:
        for nome in DB_FILE:
            sorgente = cartella / nome
            if not sorgente.exists():
                if nome == DB:
                    raise NonSiLegge("db", "senza_db")
                continue
            try:
                shutil.copyfile(sorgente, Path(tmp) / nome)
            except PermissionError as e:
                raise NonSiLegge("permesso", type(e).__name__) from e
            except OSError as e:
                raise NonSiLegge("db", type(e).__name__) from e
        try:
            con = sqlite3.connect(Path(tmp) / DB)
            try:
                con.row_factory = sqlite3.Row
                colonne = {r[1] for r in con.execute("PRAGMA table_info(ZCLOUDRECORDING)")}
                if not {"ZUNIQUEID", "ZPATH"} <= colonne:
                    raise NonSiLegge("db", "colonne")
                volute = (
                    "ZUNIQUEID",
                    "ZPATH",
                    "ZDATE",
                    "ZDURATION",
                    "ZENCRYPTEDTITLE",
                    "ZCUSTOMLABEL",
                    "ZLOCALDURATION",
                )
                scelte = ", ".join(c if c in colonne else f"NULL AS {c}" for c in volute)
                return [dict(r) for r in con.execute(f"SELECT {scelte} FROM ZCLOUDRECORDING")]
            finally:
                con.close()
        except sqlite3.Error as e:
            raise NonSiLegge("db", type(e).__name__) from e


def leggi_elenco(radice: Path) -> dict[str, dict[str, Any]]:
    ""
    try:
        d = json.loads(S.percorso("voicememos_elenco", radice).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    voci = d.get("memo") if isinstance(d, dict) else None
    return {str(e["id"]): e for e in voci or [] if isinstance(e, dict) and e.get("id")}


def _scrivi_elenco(radice: Path, memo: list[dict[str, Any]]) -> None:
    f = S.percorso("voicememos_elenco", radice)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp")
    d = {"versione": VERSIONE_ELENCO, "aggiornato": _adesso(), "memo": memo}
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, f)


def _clona(sorgente: Path, destinazione: Path) -> str:
    ""

    tmp = destinazione.with_name(f".{destinazione.name}.{os.getpid()}.tmp")
    come = "clone"
    try:
        r = subprocess.run(
            ["/bin/cp", "-c", str(sorgente), str(tmp)], capture_output=True, timeout=600
        )
        ok = r.returncode == 0 and tmp.is_file()
    except (OSError, subprocess.SubprocessError):
        ok = False
    if not ok:
        come = "copia"
        shutil.copyfile(sorgente, tmp)
    s = sorgente.stat()
    os.utime(tmp, ns=(s.st_atime_ns, s.st_mtime_ns))
    os.replace(tmp, destinazione)
    return come



QUOTA_AUDIO_INTERO = 0.9


def audio_intero(durata: Any, durata_locale: Any, peso: int) -> bool:
    ""


    if peso <= 0:
        return False
    if isinstance(durata, int | float) and isinstance(durata_locale, int | float) and durata > 0:
        return durata_locale >= QUOTA_AUDIO_INTERO * durata
    return True


def _lista_sul_disco(radice: Path) -> list | None:
    ""
    try:
        d = json.loads(S.percorso("voicememos_elenco", radice).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d.get("memo") if isinstance(d, dict) else None


def _sposta_in_tolti(copia_f: Path) -> str:
    ""


    cartella = copia_f.parent / TOLTI
    cartella.mkdir(parents=True, exist_ok=True)
    dest = cartella / copia_f.name
    n = 1
    while dest.exists():
        n += 1
        dest = cartella / f"{copia_f.stem}-{n}{copia_f.suffix}"
    os.rename(copia_f, dest)
    return f"{TOLTI}/{dest.name}"


def _metti_da_parte(copia_f: Path, uid: str, sc: os.stat_result) -> str:
    ""


    cartella = copia_f.parent / "prima"
    cartella.mkdir(parents=True, exist_ok=True)
    quando = dt.datetime.fromtimestamp(sc.st_mtime_ns / 1e9, dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = cartella / f"{uid}.{quando}{copia_f.suffix}"
    n = 1
    while dest.exists():
        n += 1
        dest = cartella / f"{uid}.{quando}-{n}{copia_f.suffix}"
    os.rename(copia_f, dest)
    return f"prima/{dest.name}"


def _titolo(riga: dict[str, Any]) -> tuple[str, str]:
    ""
    t = " ".join(str(riga.get("ZENCRYPTEDTITLE") or "").split())
    e = " ".join(str(riga.get("ZCUSTOMLABEL") or "").split())
    return t or e, e


def copia(
    radice: Path | None = None, *, cartella: Path | None = None, a_secco: bool = False
) -> dict[str, Any]:
    ""



    r = radice or S.radice_dato()
    esito: dict[str, Any] = {
        "ok": False, "letta": False, "perche": "", "frase": "", "a_secco": a_secco, "memo_nella_app": 0,
        "da_copiare": 0, "copiati": 0, "uguali": 0, "cloni": 0, "copie_normali": 0, "tolti_adesso": 0,
        "tolti_in_tutto": 0, "senza_file": 0, "altro_formato": 0, "saltati": 0, "da_mettere_da_parte": 0,
        "messi_da_parte": 0, "da_spostare_in_tolti": 0, "spostati_in_tolti": 0, "tornati": 0,
        "elenco_cambiato": False, "senza_audio": 0, "prova_audio": "", "prove_audio_nuove": 0, "errori": [],
        "elenco": S.RELATIVI["voicememos_elenco"],
    }
    sis = cartella or cartella_sistema(r)
    try:
        if sis is None:
            raise NonSiLegge("non_indicata")
        if cartella is None and not os.environ.get(VARIABILE) and not accesso_completo():

            raise NonSiLegge("permesso", "senza_accesso_completo")
        nomi = _nomi_nella_cartella(sis)
        righe = leggi_db(sis)
    except NonSiLegge as e:
        esito.update(perche=e.perche, frase=FRASI[e.perche])
        if e.dettaglio:
            esito["errori"].append(e.dettaglio)
        if sis is not None and not a_secco:
            _traccia(r, esito)
        return esito
    esito["letta"] = True
    prima = leggi_elenco(r)
    dove = S.percorso("voicememos_sistema", r)
    adesso = _adesso()
    nuovo: dict[str, dict[str, Any]] = {}
    for riga in righe:
        uid = str(riga.get("ZUNIQUEID") or "")
        nome = Path(str(riga.get("ZPATH") or "")).name
        est = Path(nome).suffix.lower()
        if not _RX_ID.fullmatch(uid) or not nome:
            esito["saltati"] += 1
            continue
        if est not in ESTENSIONI:
            esito["altro_formato"] += 1
            continue
        esito["memo_nella_app"] += 1
        titolo, etichetta = _titolo(riga)
        vecchia = prima.get(uid, {})
        voce: dict[str, Any] = {
            "id": uid,
            "file": f"{uid}{est}",
            "nome_originale": nome,
            "inizio": data_apple(riga.get("ZDATE")),
            "durata_s": round(float(riga["ZDURATION"]), 3)
            if isinstance(riga.get("ZDURATION"), int | float)
            else None,
            "titolo": titolo,
            "etichetta": etichetta,
            "durata_locale": round(float(riga["ZLOCALDURATION"]), 3)
            if isinstance(riga.get("ZLOCALDURATION"), int | float)
            else None,
            "nella_app": True,
            "tolto_il": "",
            "file_nel_sistema": nome in nomi,
            "visto_il": vecchia.get("visto_il") or adesso,
        }
        for k in ("peso", "modificato", "modificato_ns", "copiato_il", "prima"):
            if k in vecchia:
                voce[k] = vecchia[k]
        nuovo[uid] = voce
        if nome not in nomi:
            esito["senza_file"] += 1
            continue
        sorgente = sis / nome
        try:
            st = sorgente.stat()
        except OSError as e:
            esito["errori"].append(f"{uid}: {type(e).__name__}")
            continue
        copia_f = dove / voce["file"]
        tolta = dove / TOLTI / voce["file"]
        if not copia_f.exists() and tolta.is_file():

            esito["tornati"] += 1
            if not a_secco:
                try:
                    os.rename(tolta, copia_f)
                except OSError as e:
                    esito["errori"].append(f"{uid}: {type(e).__name__}")
                    continue
        try:
            sc: os.stat_result | None = (
                copia_f if copia_f.exists() or not a_secco else tolta
            ).stat()
        except OSError:
            sc = None

        voce["audio_intero"] = audio_intero(
            voce.get("durata_s"), voce.get("durata_locale"), st.st_size
        )
        if not voce["audio_intero"]:
            esito["senza_audio"] += 1

        if sc is not None and sc.st_size == st.st_size and sc.st_mtime_ns == st.st_mtime_ns:
            esito["uguali"] += 1
            if "peso" not in voce:
                voce.update(
                    peso=st.st_size,
                    modificato=_iso_mtime(st.st_mtime_ns),
                    modificato_ns=st.st_mtime_ns,
                )
            continue
        esito["da_copiare"] += 1

        segnaposto = vecchia.get("audio_intero") is False
        if sc is not None and not segnaposto:
            esito["da_mettere_da_parte"] += 1
        if a_secco:
            continue
        try:
            dove.mkdir(parents=True, exist_ok=True)
            if sc is not None and not segnaposto:

                voce["prima"] = [*voce.get("prima", []), _metti_da_parte(copia_f, uid, sc)]
                esito["messi_da_parte"] += 1
            come = _clona(sorgente, copia_f)
        except OSError as e:
            esito["errori"].append(f"{uid}: {type(e).__name__}")
            continue
        esito["copiati"] += 1
        esito["cloni" if come == "clone" else "copie_normali"] += 1
        voce.update(
            peso=st.st_size,
            modificato=_iso_mtime(st.st_mtime_ns),
            modificato_ns=st.st_mtime_ns,
            copiato_il=adesso,
        )


    for uid, vecchia in prima.items():
        if uid in nuovo:
            continue
        voce = dict(vecchia)
        if voce.get("nella_app", True):
            voce["nella_app"] = False
            voce["tolto_il"] = adesso
            esito["tolti_adesso"] += 1
        voce["file_nel_sistema"] = False
        nome_f = str(voce.get("file") or "")
        if nome_f and not nome_f.startswith(f"{TOLTI}/") and (dove / nome_f).is_file():
            esito["da_spostare_in_tolti"] += 1
            if not a_secco:
                try:
                    voce["file"] = _sposta_in_tolti(dove / nome_f)
                    esito["spostati_in_tolti"] += 1
                except OSError as e:
                    esito["errori"].append(f"{uid}: {type(e).__name__}")
        nuovo[uid] = voce
    esito["tolti_in_tutto"] = sum(1 for v in nuovo.values() if not v.get("nella_app", True))
    lista = sorted(nuovo.values(), key=lambda v: (v.get("inizio") or "", v["id"]))

    esito["elenco_cambiato"] = lista != _lista_sul_disco(r)
    if not a_secco and esito["elenco_cambiato"]:
        try:
            _scrivi_elenco(r, lista)
        except OSError as e:
            esito["errori"].append(f"elenco: {type(e).__name__}")
            esito["frase"] = (
                "The Voice Memos copies are done, but their list was not written."
            )
            _traccia(r, esito)
            return esito



    try:
        from audio.lettori import memo


        con_file = [
            {
                **v,
                "_percorso": dove / v["file"]
                if (dove / v["file"]).is_file()
                else sis / v["nome_originale"],
            }
            for v in nuovo.values()
            if v.get("file_nel_sistema") and v.get("nella_app", True)
        ]
        esito["prova_audio"] = memo.prova_audio_disponibile() or "ok"
        esito["gemelli"] = memo.conta_gemelli(r, con_file)
        if not a_secco:
            esito["prove_audio_nuove"] = memo.scrivi_prove(r)

    except Exception as e:  # noqa: BLE001
        esito["errori"].append(f"gemelli: {type(e).__name__}")
    esito["ok"] = True
    esito["frase"] = _frase(esito)
    if not a_secco:
        _traccia(r, esito)
    return esito


def _traccia(radice: Path, esito: dict[str, Any]) -> None:
    ""


    d = {"quando": _adesso(), "pid": os.getpid()}
    d.update(
        {k: esito.get(k) for k in ("ok", "letta", "perche", "memo_nella_app", "copiati", "uguali")}
    )
    f = S.percorso("memo_sistema_traccia", radice)
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        return


def _frase(e: dict[str, Any]) -> str:
    if e["a_secco"]:
        f = (
            f"Dry run of Voice Memos, {e['da_copiare']} to copy and {e['uguali']} already in the data. "
            "Nothing was written."
        )
    else:
        f = f"Voice Memos read, {e['copiati']} copied now and {e['uguali']} already in the data."
    if e["senza_audio"]:
        f += f" {e['senza_audio']} have their audio only in the app."
    if e["messi_da_parte"]:
        f += f" {e['messi_da_parte']} changed in the app, the previous version is kept aside."
    if e["tolti_in_tutto"]:
        f += f" {e['tolti_in_tutto']} removed from the app stay in the data."
    if e["errori"]:
        f += f" {len(e['errori'])} not copied, the next round tries again."
    return f


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=F(
            (__doc__ or "").partition("\n")[0],
            "The memos of the Voice Memos app, copied from the system folder into the data.",
        )
    )
    ap.add_argument(
        "--a-secco", action="store_true", help="says what it would do, writes nothing"
    )
    a = ap.parse_args(argv)
    esito = copia(a_secco=a.a_secco)
    print(json.dumps(esito, ensure_ascii=False))
    return 0 if esito["ok"] or esito["perche"] in ("non_indicata", "assente", "permesso") else 1


if __name__ == "__main__":
    sys.exit(main())

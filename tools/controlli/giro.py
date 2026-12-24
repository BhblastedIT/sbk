""
















from __future__ import annotations

import fcntl
import io
import json
import os
import subprocess
import sys
from collections.abc import Callable
from contextlib import redirect_stdout, suppress
from datetime import datetime, timedelta
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
sys.path[:0] = [str(TOOLS), str(TOOLS / "secondbrain")]

import impostazioni_pipeline as IMP  # noqa: E402
import sb_corsie as CORSIE  # noqa: E402
import sorgenti  # noqa: E402
import un_run_alla_volta  # noqa: E402
from controlli import TIPI, Esito, carica_tipi, nota_di_errore, stato  # noqa: E402

from sbk_config import DATA_ROOT  # noqa: E402

SB_RUN = TOOLS / "secondbrain" / "sb-run.py"
SB_CONTROLLI = TOOLS / "controlli" / "sb-controlli.py"
XPR = TOOLS / "cross-source" / "xs-pipeline-run.py"
EXIT_NON_ADESSO = 75
EXIT_RETE = 69


def lock_app(sid: str) -> Path:
    ""
    return DATA_ROOT / "system" / f"secondbrain-fonte-{sid}.lock"


def cartella_scarichi(adesso: datetime) -> Path:
    ""
    return DATA_ROOT / "work" / "sbk" / "pipeline-scarichi" / f"{adesso:%Y}-controlli"


def impostazioni() -> dict:
    return IMP.leggi()["controlli"]


def non_adesso() -> str | None:
    ""
    if un_run_alla_volta.chi_gira(app=True, locks=un_run_alla_volta.LOCKS_PIPELINE):
        return "aspetta_run"
    if un_run_alla_volta.tenuto(CORSIE.LOCK_RILETTURA):
        return "rilettura"
    return None


def _prendi(percorso: Path) -> int | None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(percorso, os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    os.set_inheritable(fd, False)
    return fd




_MOTIVI_75: dict[str, str] = {}

_RIGHE_75 = (("rileggendo", "rilettura"), ("memoria", "memoria"), ("scaricando", "occupata"))


def _motivo_75(testo: str) -> str | None:
    for riga in testo.splitlines():
        if "⛔" not in riga:
            continue
        for parola, nota in _RIGHE_75:
            if parola in riga:
                return nota
    return None


def _scarica_vero(sid: str, passi: tuple[str, ...], argomenti: dict, adesso: datetime) -> int:
    cart = cartella_scarichi(adesso)
    cart.mkdir(parents=True, exist_ok=True)
    detto = io.StringIO()
    with redirect_stdout(detto):
        rc = CORSIE.scarica_fonte(
            CORSIE.carica_giro(), sid, cart, passi=passi, argomenti=argomenti, da_controllo=True
        )

    print(detto.getvalue(), end="")
    if rc == EXIT_NON_ADESSO:
        motivo = _motivo_75(detto.getvalue())
        if motivo:
            _MOTIVI_75[sid] = motivo
    return rc


def _leggi_vero(sid: str) -> int:
    return subprocess.run(
        [sys.executable, str(XPR), "--lettura-corta", sid],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        check=False,
    ).returncode


def _nota_dello_scarico(rc: int, nota: str, sid: str | None = None) -> tuple[str, str]:
    ""
    if rc == 0:
        return nota, ""
    if rc == EXIT_RETE:
        return "rete", ""
    if rc == EXIT_NON_ADESSO:


        motivo = _MOTIVI_75.pop(sid, None) if sid else None
        if motivo:
            return motivo, ""
        if un_run_alla_volta.tenuto(CORSIE.LOCK_RILETTURA):
            return "rilettura", ""
        if sid and un_run_alla_volta.tenuto(CORSIE.lock_fonte(sid)):
            return "occupata", ""
        return "memoria", ""
    if rc == 130:
        return "occupata", ""
    return "errore", "scarico_non_chiuso"


def _occupata(sid: str, prima: dict, riga: dict, adesso: datetime, a_secco: bool) -> dict:
    ""


    riga["nota"] = "occupata"
    if not a_secco:
        stato.scrivi(sid, stato.dopo_il_giro(prima, nota="occupata", adesso=adesso))
    return riga


def una_fonte(sid: str, adesso: datetime, *, a_secco: bool = False, contesto: dict | None = None,
              scarica: Callable | None = None, leggi: Callable | None = None) -> dict:
    ""
    s = sorgenti.SORGENTI[sid]
    prima = stato.leggi(sid, adesso=adesso)
    riga: dict = {"fonte": sid, "nota": None, "nuovi": 0, "rc_scarico": None, "rc_lettura": None}
    fd_app = _prendi(lock_app(sid))
    if fd_app is None:
        return _occupata(sid, prima, riga, adesso, a_secco)
    fd_giro = None
    try:
        fd_giro = _prendi(CORSIE.lock_fonte(sid))
        if fd_giro is None:
            return _occupata(sid, prima, riga, adesso, a_secco)
        controlla = TIPI[s.controllo.tipo]
        try:
            esito = controlla(
                s,
                prima.get("cursore") or {},
                ultima_lettura=prima.get("ultima_lettura"),
                adesso=adesso,
                **(contesto or {}),
            )

        except (Exception, SystemExit) as e:  # noqa: BLE001
            esito = Esito(nota_di_errore(e))
        nota, errore = esito.nota, esito.errore
        riga.update(nota=nota, nuovi=esito.nuovi, conti=esito.conti)
        if a_secco:
            riga["a_secco"] = True
            return riga
        cursore = esito.cursore if nota in ("niente_di_nuovo", "primo_giro") else None
        if nota in ("nuovi", "cursore_scaduto"):
            os.close(fd_giro)
            fd_giro = None
            passi = esito.passi or s.controllo.passi
            rc = (scarica or (lambda *a: _scarica_vero(*a, adesso)))(sid, passi, esito.argomenti)
            riga["rc_scarico"] = rc
            nota, errore = _nota_dello_scarico(rc, nota, sid)
            if rc == 0:
                cursore = esito.cursore
                if s.controllo.leggi_dopo:
                    riga["rc_lettura"] = (leggi or _leggi_vero)(sid)
        riga["nota"] = nota
        if errore:
            riga["errore"] = errore
        stato.scrivi(
            sid,
            stato.dopo_il_giro(
                prima,
                nota=nota,
                adesso=adesso,
                cursore=cursore,
                nuovi=esito.nuovi,
                rc_scarico=riga["rc_scarico"],
                errore=errore,
                conti={
                    **esito.conti,
                    **(
                        {"rc_lettura": riga["rc_lettura"]} if riga["rc_lettura"] is not None else {}
                    ),
                },
            ),
        )
        return riga
    finally:
        if fd_giro is not None:
            os.close(fd_giro)
        os.close(fd_app)


def giro(*, una: str | None = None, a_secco: bool = False, adesso: datetime | None = None,
         imp: dict | None = None, contesto: dict | None = None, scarica: Callable | None = None,
         leggi: Callable | None = None) -> dict:
    ""
    adesso = adesso or datetime.now()
    imp = impostazioni() if imp is None else imp
    if not imp.get("acceso"):
        return {"rc": 0, "nota": "spenti", "fonti": []}
    perche = non_adesso()
    if perche:
        return {"rc": EXIT_NON_ADESSO, "nota": perche, "fonti": []}
    carica_tipi()
    righe = []
    for sid in stato.da_fare(imp, adesso, una=una):

        perche = non_adesso()
        if perche:
            return {"rc": EXIT_NON_ADESSO, "nota": perche, "fonti": righe}
        righe.append(
            una_fonte(
                sid,
                adesso,
                a_secco=a_secco,
                contesto=(contesto or {}).get(sid),
                scarica=scarica,
                leggi=leggi,
            )
        )
    note = [r["nota"] for r in righe]
    if righe and all(n == "rete" for n in note):
        rc = EXIT_RETE
    elif any(n in ("errore", "accesso_scaduto", "limite") for n in note):
        rc = 1
    else:
        rc = 0
    return {"rc": rc, "nota": None, "fonti": righe}


def tocca(*, adesso: datetime | None = None, lancia_giro: Callable | None = None) -> dict:
    ""

    adesso = adesso or datetime.now()
    imp = impostazioni()
    if not imp.get("acceso"):
        return {"acceso": False, "sveglia": None, "lanciato": None}
    schede = [stato.scheda(sid, imp, adesso) for sid in sorgenti.con_controllo()]
    out = {"acceso": True, "sveglia": stato.sveglia(schede, imp, adesso), "lanciato": None}
    if not stato.da_fare(imp, adesso):
        return out
    perche = non_adesso()
    if perche:


        out["fermo"] = perche
        out["sveglia"] = _aspetta(adesso, perche)
        return out
    r = (lancia_giro or lancia)()
    out["lanciato"] = r.get("run_id")
    if not r.get("ok"):
        out["fermo"] = r.get("motivo")
        out["sveglia"] = _aspetta(adesso, str(r.get("motivo") or "non_partito"))
    return out


def _aspetta(adesso: datetime, perche: str) -> str:
    ""

    fino = adesso + timedelta(minutes=stato.SVEGLIA_MASSIMA_MIN)
    with suppress(OSError):
        stato.scrivi_attesa(fino, perche)
    return fino.strftime(stato.FORMATO)


def lancia(*, una: str | None = None, adesso: datetime | None = None) -> dict:
    ""

    adesso = adesso or datetime.now()
    percorso = stato.lucchetto_giri()
    percorso.parent.mkdir(parents=True, exist_ok=True)
    lock = percorso.open("a+")
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"ok": False, "motivo": "gia_in_corso"}
        run_id = f"controlli-{adesso:%Y%m%d-%H%M%S}"
        cartella = stato.cartella() / "log"
        cartella.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(SB_CONTROLLI), "giro", *(["--una", una] if una else [])]
        voce = {
            "run_id": run_id,
            "etichetta": "controlli",
            "comando": " ".join(Path(c).name if c.startswith("/") else c for c in cmd),
            "log": str(cartella / f"{run_id}.log"),
            "cartella": str(cartella),
            "inizio": adesso.strftime("%Y-%m-%dT%H:%M:%S"),
            "fine": None,
        }
        lock.seek(0)
        lock.truncate()
        lock.write(json.dumps({"run_id": run_id}))
        lock.flush()
        registro = stato.registro_giri()
        registro.parent.mkdir(parents=True, exist_ok=True)
        with registro.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(voce, ensure_ascii=False) + "\n")
        proc = subprocess.Popen(
            [sys.executable, str(SB_RUN), run_id, str(cartella), "--", *cmd],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            pass_fds=(lock.fileno(),),
            env=dict(
                os.environ,
                PYTHONUNBUFFERED="1",
                SBK_RUN_LOCK_FD=str(lock.fileno()),
                SBK_RUN_REGISTRO=str(registro),
                SBK_RUN_LOCK=str(percorso),
            ),
        )
        return {"ok": True, **voce, "pid": proc.pid}
    finally:
        with suppress(OSError):
            lock.close()


def ultimi_giri(n: int = 10) -> list[dict]:
    ""
    per_id: dict[str, dict] = {}
    try:
        righe = stato.registro_giri().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for r in righe:
        try:
            d = json.loads(r)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("run_id"):
            per_id.setdefault(d["run_id"], {}).update({k: v for k, v in d.items() if v is not None})
    return list(per_id.values())[-n:]

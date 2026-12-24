#!/usr/bin/env python3
"""Downloads one lightweight L0 source in its own lane, so sources that do not clash can download side by side."""





































from __future__ import annotations

import argparse
import ctypes
import fcntl
import importlib.util
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager, suppress
from dataclasses import replace
from datetime import datetime
from pathlib import Path

_QUI = Path(__file__).resolve()
REPO = _QUI.parents[2]
TOOLS = REPO / "tools"
for _p in (TOOLS, TOOLS / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import copia_ferma  # noqa: E402
import sorgenti  # noqa: E402
import un_run_alla_volta as U  # noqa: E402

from sbk_config import DATA_ROOT  # noqa: E402



if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sb_lingua import F  # noqa: E402


def _accanto(nome: str):
    ""
    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(nome, _QUI.with_name(f"{nome}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod



RIPRESA = _accanto("sb_ripresa")

LOCK_DIR = DATA_ROOT / ".locks"

LOCK_RILETTURA = LOCK_DIR / "l0-rilettura.lock"







PAUSE_S = {"lock": 120.0, "altro": 60.0}

GUARDA_S = 1.0
CAMPIONA_S = 10.0

ATTESA_FONTE_S = 30.0

GRAZIA_STOP_S = 5.0


class Fermato(Exception):
    ""


class FonteOccupata(Exception):
    ""





def carica_giro():
    ""
    nome = "xs_l0_refresh"
    mod = sys.modules.get(nome)
    if mod is None:
        spec = importlib.util.spec_from_file_location(
            nome, TOOLS / "cross-source" / "xs-l0-refresh.py"
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nome] = mod
        spec.loader.exec_module(mod)

    mod._esito = _esito_sicuro
    return mod


def _esito_sicuro(esiti: Path, *campi: object) -> None:
    ""




    riga = "\t".join([datetime.now().strftime("%d/%m %H:%M:%S"), *map(str, campi)]) + "\n"
    esiti.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(esiti, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, riga.encode("utf-8"))
    finally:
        os.close(fd)


def _riga_corsia(cartella: Path, *campi: object) -> None:
    ""
    _esito_sicuro(cartella / "corsie.tsv", *campi)





def _prendi(percorso: Path, *, aspetta: bool) -> int | None:
    ""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(percorso, os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if aspetta else fcntl.LOCK_NB))
    except BlockingIOError:
        os.close(fd)
        return None
    os.set_inheritable(fd, False)
    return fd


def lock_fonte(sid: str) -> Path:
    return LOCK_DIR / f"l0-fonte-{sid}.lock"


def _script_vivo(script: str) -> bool:
    ""




    return bool(script) and U.script_vivo(script)


def fonti_in_scarico(L0R) -> set[str]:
    ""


    try:
        vivi = U.processi_vivi(piano=L0R.PIANO)

    except Exception:  # noqa: BLE001
        return set()
    return {
        p.fonte
        for p in vivi
        if p.fonte and p.genere in ("scarico", "laterale") and p.letto_dalla_catena
    }




_LIBC = ctypes.CDLL("/usr/lib/libSystem.dylib", use_errno=True)


_RUSAGE_V4, _PICCO_DI_VITA = 4, 30


def picco_di_vita(pid: int) -> int:
    ""
    buf = (ctypes.c_uint64 * 64)()
    if _LIBC.proc_pid_rusage(ctypes.c_int(pid), ctypes.c_int(_RUSAGE_V4), ctypes.byref(buf)) != 0:
        return 0
    return int(buf[_PICCO_DI_VITA])


def _picco_albero(pid: int, visti: dict[int, int]) -> None:
    ""
    from sbk_resources import descendants

    for p in (pid, *descendants(pid)):
        visti[p] = max(visti.get(p, 0), picco_di_vita(p))


def _misure_picchi(cartelle: list[Path]) -> dict[str, float]:
    ""
    picchi: dict[str, float] = {}
    for c in cartelle:
        f = c / "corsie.tsv"
        if not f.is_file():
            continue
        for riga in f.read_text(encoding="utf-8", errors="replace").splitlines():
            campi = riga.split("\t")
            if len(campi) >= 7 and campi[6].replace(".", "", 1).isdigit():
                picchi[campi[2]] = max(picchi.get(campi[2], 0.0), float(campi[6]))
    return picchi


def bisogno(passi: list[str], picchi: dict[str, float]) -> float:
    ""




    from sbk_resources import total_ram_bytes

    mb = max((picchi[p] for p in passi if p in picchi), default=0.0)
    if not mb:
        return 0.02
    return max(0.01, mb * 1.25 * 1024**2 / total_ram_bytes())


def ammetti_lease(nome: str, need_frac: float):
    ""
    from sbk_resources import Lease

    lz = Lease(f"l0-corsia-{nome}", need_frac=need_frac, klass="batch")
    return lz if lz.acquire() else None


class _SenzaLease:
    def release(self) -> None:
        pass


def ammetti_pressione(nome: str, need_frac: float):
    ""






    from sbk_resources import SEG_OK, pressure

    return _SenzaLease() if pressure().seg_ratio < SEG_OK else None


def ammetti_lease_o_pressione(nome: str, need_frac: float):
    ""






    return ammetti_lease(nome, need_frac) or ammetti_pressione(nome, need_frac)




_SCALA_STOP = ((signal.SIGINT, 30), (signal.SIGTERM, 15), (signal.SIGKILL, 5))
_SCALA_TIMEOUT = ((signal.SIGTERM, 60), (signal.SIGKILL, 60))


def _chiudi_gruppo(proc: subprocess.Popen, scala) -> None:
    ""
    for sig, attesa in scala:
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return
        try:
            proc.wait(timeout=attesa)
            return
        except subprocess.TimeoutExpired:
            continue


def _lancia(
    cmd: list[str],
    f,
    timeout_s: int,
    stop: threading.Event,
    cwd: Path,
    ambiente: dict[str, str] | None = None,
) -> tuple[int | None, float]:
    ""




    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=f,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env={
            **os.environ,
            "SBK_PASSO_LOG": str(getattr(f, "name", "")),
            **(ambiente or {}),
        },
    )
    fine = time.monotonic() + timeout_s
    prossimo = 0.0
    visti: dict[int, int] = {}
    try:
        while True:
            if time.monotonic() >= prossimo:
                _picco_albero(proc.pid, visti)
                prossimo = time.monotonic() + CAMPIONA_S
            try:
                rc = proc.wait(timeout=GUARDA_S)
                mb = sum(visti.values()) / 1024**2
                return (None if stop.is_set() and rc != 0 else rc), mb
            except subprocess.TimeoutExpired:
                pass
            if stop.is_set():


                try:
                    rc = proc.wait(timeout=GRAZIA_STOP_S)

                    return (None if rc != 0 else rc), sum(visti.values()) / 1024**2
                except subprocess.TimeoutExpired:
                    _chiudi_gruppo(proc, _SCALA_STOP)
                return None, sum(visti.values()) / 1024**2
            if time.monotonic() >= fine:
                _chiudi_gruppo(proc, _SCALA_TIMEOUT)
                return 124, sum(visti.values()) / 1024**2
    except BaseException:

        _chiudi_gruppo(proc, _SCALA_STOP)
        raise


def esegui_in_corsia(
    L0R,
    passo,
    cartella: Path,
    corsia: str,
    stop: threading.Event,
    *,
    py: list[str],
    cwd: Path,
    rc_ok: tuple[int, ...] = (0,),
    pause: dict[str, float] | None = None,
    aspetta_fonte: bool = True,
) -> bool:
    ""




    pause = pause or PAUSE_S
    nome, cmd = passo.nome, [*py, *passo.args]
    esiti = cartella / "esiti.tsv"
    log = cartella / "log" / f"{nome}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    script = Path(passo.args[0]).name if passo.args else ""


    if RIPRESA.aspetta_se_in_pausa(cartella, nome, _esito_sicuro, stop=stop):
        raise Fermato

    fd = None
    detto = False
    while fd is None:
        if stop.is_set():
            raise Fermato
        fd = _prendi(lock_fonte(passo.sorgente), aspetta=False)
        if fd is not None and _script_vivo(script):
            os.close(fd)
            fd = None
        if fd is not None:
            break
        if not aspetta_fonte:
            raise FonteOccupata(passo.sorgente)
        if not detto:
            _esito_sicuro(
                esiti, nome, "attesa", f"{passo.sorgente} is being downloaded by another process"
            )
            detto = True
        if stop.wait(ATTESA_FONTE_S):
            raise Fermato


    ambiente_di = getattr(L0R, "ambiente_del_passo", None)
    ambiente = ambiente_di(cartella, nome) if callable(ambiente_di) else None
    inizio_passo = time.time()

    prima = getattr(L0R, "prima_del_passo", None)
    if callable(prima):
        prima(cartella, nome)
    try:
        return _tentativi_in_corsia(
            L0R, passo, cartella, corsia, stop, cmd, log, esiti, rc_ok, pause, ambiente, cwd
        )
    finally:
        os.close(fd)
        dopo = getattr(L0R, "dopo_il_passo", None)
        if callable(dopo):
            dopo(esiti, nome, cartella, inizio_passo)


def _tentativi_in_corsia(
    L0R,
    passo,
    cartella: Path,
    corsia: str,
    stop: threading.Event,
    cmd: list[str],
    log: Path,
    esiti: Path,
    rc_ok: tuple[int, ...],
    pause: dict[str, float],
    ambiente: dict[str, str] | None,
    cwd: Path,
) -> bool:
    ""
    nome = passo.nome
    saltato_nel_log = getattr(L0R, "saltato_nel_log", None)
    for tentativo in (1, 2, 3):
        if stop.is_set():
            raise Fermato

        if tentativo > 1 and RIPRESA.aspetta_se_in_pausa(cartella, nome, _esito_sicuro, stop=stop):
            raise Fermato
        t0 = time.time()
        inizio = log.stat().st_size if log.exists() else 0
        with log.open("a", encoding="utf-8") as f:
            f.write(
                f"── attempt {tentativo} · {datetime.now():%d/%m %H:%M:%S} · {' '.join(cmd)}\n"
            )
            f.flush()
            try:
                rc, picco = _lancia(cmd, f, passo.timeout_s, stop, cwd, ambiente)
            except BaseException:
                _esito_sicuro(
                    esiti,
                    nome,
                    f"attempt.{tentativo}",
                    L0R.DIARIO_INTERROTTO,
                    f"{int(time.time() - t0)}s",
                )
                raise
        durata = f"{int(time.time() - t0)}s"
        if rc is None:
            _esito_sicuro(esiti, nome, f"attempt.{tentativo}", L0R.DIARIO_INTERROTTO, durata)
            _riga_corsia(
                cartella,
                corsia,
                nome,
                f"attempt.{tentativo}",
                L0R.DIARIO_INTERROTTO,
                durata,
                f"{picco:.0f}",
            )
            raise Fermato
        nota = ""
        if rc == 2 and 2 in rc_ok and not L0R._ingest_chiuso(log, inizio):
            nota = "rc 2 but the outcome is not only warnings (stages vanished or seriously skipped)"
        _esito_sicuro(esiti, nome, f"attempt.{tentativo}", f"rc={rc}", durata, nota)
        _riga_corsia(
            cartella, corsia, nome, f"attempt.{tentativo}", f"rc={rc}", durata, f"{picco:.0f}"
        )
        if rc in rc_ok and not nota:
            return True
        if rc == 75 and callable(saltato_nel_log) and (perche := saltato_nel_log(log, inizio)):


            _esito_sicuro(esiti, nome, L0R.RIGA_DIARIO_SALTATO, perche)
            return True
        if tentativo < 3 and stop.wait(pause["lock"] if rc == 75 else pause["altro"]):
            raise Fermato
    _esito_sicuro(esiti, nome, "NOT CLOSED AFTER 3 ATTEMPTS")
    return False


def campi_fine_saltati(L0R, esiti: Path) -> list[str]:
    ""

    leggi = getattr(L0R, "campi_fine_saltati", None)
    try:
        return list(leggi(esiti)) if callable(leggi) else []

    except Exception:  # noqa: BLE001
        return []





def corsie_del_piano(piano: list) -> tuple[list, dict[str, list]]:
    ""




    extra: dict[str, list] = {}
    base = []
    for p in piano:
        c = getattr(p, "corsia", "base") or "base"
        (base if c == "base" else extra.setdefault(c, [])).append(p)
    return base, extra




TENUTE = 30


def durate_della_stima() -> dict[str, list[float]]:
    ""



    try:
        import stima_run


        return {
            k: v
            for k, v in stima_run.durate_in_liste(stima_run.misure_dello_scarico()).items()
            if k.startswith("l0:") and v
        }
    except Exception:  # noqa: BLE001
        return {}


def _stima_passo(durate: dict[str, list[float]], nome: str) -> float | None:
    ""
    import statistics

    mis = [float(x) for x in (durate or {}).get(f"l0:{nome}") or [] if x is not None]
    return round(statistics.median(mis[-TENUTE:]), 1) if mis else None


def stima_corsia(passi: list, durate: dict[str, list[float]]) -> float | None:
    ""
    stime = [_stima_passo(durate, p.nome) for p in passi]
    noti = [s for s in stime if s is not None]
    return sum(noti) if noti else None


def ordina_per_durata(extra: dict[str, list], durate: dict[str, list[float]] | None) -> list[str]:
    ""

    nomi = list(extra)
    if not durate:
        return nomi
    stime = {c: stima_corsia(extra[c], durate) for c in nomi}
    return sorted(nomi, key=lambda c: (-(stime[c] or 0.0), nomi.index(c)))


def controlla_corsie(piano: list, durate: dict[str, list[float]] | None = None) -> list[str]:
    ""






    L0R = sys.modules.get("xs_l0_refresh")
    conosciute = tuple(getattr(L0R, "CORSIE", ("base", "drive", "slack", "clickup")))
    problemi: list[str] = []
    corsie_di: dict[str, set[str]] = {}
    for p in piano:
        c = getattr(p, "corsia", "base") or "base"
        corsie_di.setdefault(p.sorgente, set()).add(c)
        if c not in conosciute:
            problemi.append(
                F(
                    f"{p.nome}: corsia sconosciuta {c!r} (l'app conosce {', '.join(conosciute)})",
                    f"{p.nome}: unknown lane {c!r} (the app knows {', '.join(conosciute)})",
                )
            )
    for sid, cs in corsie_di.items():
        if len(cs) > 1:
            problemi.append(
                F(
                    f"{sid}: la stessa fonte in piu' corsie ({', '.join(sorted(cs))})",
                    f"{sid}: the same source in more than one lane ({', '.join(sorted(cs))})",
                )
            )
    if durate:
        base, extra = corsie_del_piano(piano)
        gruppi = {"base": base, **extra}
        stime = {c: stima_corsia(ps, durate) for c, ps in gruppi.items()}
        note = {c: s for c, s in stime.items() if s is not None}
        passi_noti = [s for p in piano if (s := _stima_passo(durate, p.nome)) is not None]
        if note and passi_noti:
            somma = sum(note.values())
            limite = max(max(passi_noti), somma / len(gruppi))
            lunga = max(note, key=note.__getitem__)
            if note[lunga] > 1.25 * limite:
                somme = ", ".join(f"{c} {int(s)} s" for c, s in note.items())
                problemi.append(
                    F(
                        f"si puo' ribilanciare: la corsia {lunga} fa {int(note[lunga])} s contro un limite di "
                        f"{int(limite)} s ({somme}; calcolo sulle mediane, non misura)",
                        f"it can be rebalanced: lane {lunga} takes {int(note[lunga])} s against a limit of "
                        f"{int(limite)} s ({somme}; computed from the medians, not measured)",
                    )
                )
    return problemi





def _parole():
    return _accanto("sb_parole")


def _sorgente_che_da_il_nome(passi: list) -> str:
    ""




    conti: dict[str, int] = {}
    for p in passi:
        conti[p.sorgente] = conti.get(p.sorgente, 0) + 1
    return max(conti, key=lambda s: (conti[s], -list(conti).index(s))) if conti else ""


def _nomi_fonti(passi: list) -> list[str]:
    P = _parole()
    return list(dict.fromkeys(P.nome_fonte(p.sorgente) for p in passi))


def nome_vista(passi: list) -> str:
    ""
    P = _parole()
    if not passi:
        return ""
    primo = P.nome_fonte(_sorgente_che_da_il_nome(passi))
    altre = len(_nomi_fonti(passi)) - 1
    if altre <= 0:
        return primo
    return P.K1_CORSIE["nome_e_altre"].format(fonte=primo, n=altre)


def _in_fila(nomi: list[str]) -> str:
    P = _parole()
    if len(nomi) < 2:
        return "".join(nomi)
    return P.K1_CORSIE["in_fila"].format(prima=", ".join(nomi[:-1]), ultima=nomi[-1])


def aiuto_vista(passi: list) -> str:
    ""
    P = _parole()
    nomi = _nomi_fonti(passi)
    if not nomi:
        return ""
    return P.K1_CORSIE["aiuto"].format(fonti=_in_fila(nomi))


def corsia_vista(sid: str, piano: list) -> dict | None:
    ""




    P = _parole()
    passi = [p for p in piano if p.sorgente == sid]
    if not passi:
        return None
    c = getattr(passi[0], "corsia", "base") or "base"
    W = P.K1_CORSIE
    if c == "base":
        return {"distintivo": "", "aiuto": "", "valore": W["in_fila_valore"]}
    _base, extra = corsie_del_piano(piano)
    altre = [n for n in _nomi_fonti(extra.get(c, [])) if n != P.nome_fonte(sid)]
    if not altre:
        return {"distintivo": W["sua"], "aiuto": W["sua_aiuto"], "valore": W["sua_valore"]}
    fonti = _in_fila(altre)
    return {
        "distintivo": W["divisa"],
        "aiuto": W["divisa_aiuto"].format(fonti=fonti),
        "valore": W["divisa_valore"].format(fonti=fonti),
    }


def arricchisci_avanzamento(
    av: dict, piano: list, durate: dict[str, list[float]] | None, adesso: float | None = None
) -> dict:
    ""






    if not isinstance(av, dict) or not av.get("corsie"):
        return av
    adesso = time.time() if adesso is None else adesso
    per_nome = {p.nome: p for p in piano}
    stato = {p.get("id"): p.get("stato") for p in av.get("passi") or [] if isinstance(p, dict)}
    da_s = {c.get("id"): c.get("da_s") for c in av.get("correnti") or [] if isinstance(c, dict)}
    finite_al = {}
    for c in av["corsie"]:
        passi = [per_nome[i] for i in c.get("passi") or [] if i in per_nome]
        c["nome_vista"] = nome_vista(passi) or c.get("nome", "")
        c["aiuto_vista"] = aiuto_vista(passi)
        resta = 0.0
        ignoto = False
        aperta = False
        for i in c.get("passi") or []:
            if stato.get(i) in ("fatto", "fallito", "saltato", "interrotto"):
                continue
            aperta = True
            attesa = _stima_passo(durate or {}, i)
            if attesa is None:
                ignoto = True
                break
            resta += max(0.0, attesa - float(da_s.get(i) or 0)) if i in da_s else attesa
        if not aperta or ignoto or av.get("fine") is not None:
            c["fine_stimata"] = None
        else:
            c["fine_stimata"] = datetime.fromtimestamp(adesso + resta).strftime("%Y-%m-%dT%H:%M:%S")
            finite_al[id(c)] = adesso + resta
        c["decide"] = False
    if finite_al:
        ultima = max(finite_al, key=finite_al.__getitem__)
        for c in av["corsie"]:
            c["decide"] = id(c) == ultima
    non_partite = av.get("corsie_non_partite") or []
    av["corsie_non_partite_nomi"] = [
        nome_vista([p for p in piano if (getattr(p, "corsia", "base") or "base") == c]) or c
        for c in non_partite
    ]
    return av


def scarica(
    L0R,
    cartella: Path,
    piano: list,
    *,
    stop: threading.Event | None = None,
    py: list[str] | None = None,
    cwd: Path | None = None,
    ammetti: Callable[[str, float], object | None] = ammetti_lease_o_pressione,
    pause: dict[str, float] | None = None,
    durate: dict[str, list[float]] | None = None,
) -> list[str]:
    ""





    stop = stop or threading.Event()
    py = py or list(L0R.PY)
    cwd = cwd or L0R.ROOT
    (cartella / "log").mkdir(parents=True, exist_ok=True)
    esiti = cartella / "esiti.tsv"
    ordine = {p.nome: i for i, p in enumerate(piano)}
    base, extra = corsie_del_piano(piano)
    picchi = _misure_picchi(sorted(cartella.parent.iterdir()) if cartella.parent.exists() else [])
    if durate is None:

        durate = durate_della_stima()

    leases: list = []
    corsie: list[tuple[str, list]] = []

    for nome in ordina_per_durata(extra, durate):
        passi = extra[nome]
        lz = ammetti(nome, bisogno([p.nome for p in passi], picchi))
        if lz is None:
            base.extend(passi)
            _esito_sicuro(
                esiti, f"corsia:{nome}", L0R.DIARIO_NON_PARTITA,
                "memory under pressure and no room in the shared budget: its steps go to the base",
            )
            continue
        leases.append(lz)
        corsie.append((nome, passi))
    base.sort(key=lambda p: ordine[p.nome])
    corsie.insert(0, ("base", base))
    for nome, passi in corsie:
        _esito_sicuro(esiti, f"corsia:{nome}", ", ".join(p.nome for p in passi))

    non_chiusi: list[str] = []
    mutex = threading.Lock()
    finite = threading.Event()
    vive = [len(corsie)]

    def corri(nome: str, passi: list) -> None:
        fatti = 0
        try:
            fd = _prendi(LOCK_DIR / f"l0-corsia-{nome}.lock", aspetta=False)
            if fd is None:
                _esito_sicuro(
                    esiti,
                    f"corsia:{nome}",
                    L0R.DIARIO_NON_PARTITA,
                    "the same lane is already running in another process",
                )
                with mutex:
                    non_chiusi.extend(p.nome for p in passi)
                return
            try:
                for p in passi:
                    ok = esegui_in_corsia(L0R, p, cartella, nome, stop, py=py, cwd=cwd, pause=pause)
                    fatti += 1
                    if not ok:
                        with mutex:
                            non_chiusi.append(p.nome)
            except Fermato:
                with mutex:
                    non_chiusi.extend(p.nome for p in passi[fatti:])

            except Exception as e:  # noqa: BLE001 — a broken lane declares itself, the others go on
                _esito_sicuro(
                    esiti, f"corsia:{nome}", "ERRORE", f"{type(e).__name__}: {str(e)[:200]}"
                )
                with mutex:
                    non_chiusi.extend(p.nome for p in passi[fatti:])
            finally:
                os.close(fd)
        finally:
            with mutex:
                vive[0] -= 1
                if not vive[0]:
                    finite.set()

    for c in corsie:
        threading.Thread(target=corri, args=c, name=f"corsia-{c[0]}", daemon=True).start()
    try:
        while not finite.wait(
            0.5
        ):
            pass
    except KeyboardInterrupt:
        stop.set()
        _aspetta_corsie(finite)
        raise
    finally:
        for lz in leases:
            with suppress(Exception):
                lz.release()
    return sorted(set(non_chiusi), key=lambda n: ordine.get(n, len(ordine)))


def _aspetta_corsie(finite: threading.Event) -> None:
    ""





    while True:
        try:
            if finite.wait(0.5):
                return
        except KeyboardInterrupt:
            continue


@contextmanager
def fonti_ferme(L0R, cartella: Path, stop: threading.Event | None = None):
    ""





    stop = stop or threading.Event()
    presi: list[int] = []
    try:
        presi.append(_prendi(LOCK_RILETTURA, aspetta=True))
        piano = {p.sorgente for p in L0R.PIANO}
        for sid in sorted(piano | (fonti_in_scarico(L0R) - piano)):
            detto = False
            while True:
                fd = _prendi(lock_fonte(sid), aspetta=False)
                if fd is not None and sid not in fonti_in_scarico(L0R):
                    break
                if fd is not None:
                    os.close(fd)
                if not detto:
                    _esito_sicuro(
                        cartella / "esiti.tsv", "rilettura", "attesa", f"{sid} is being downloaded"
                    )
                    detto = True
                if stop.wait(ATTESA_FONTE_S):
                    raise KeyboardInterrupt
            presi.append(fd)
        yield
    finally:
        for fd in presi:
            os.close(fd)









LEGGERE = sorgenti.da_sole()


def scarica_fonte(
    L0R, sid: str, cartella: Path, *, stop: threading.Event | None = None, ammetti=ammetti_lease_o_pressione,
    py: list[str] | None = None, cwd: Path | None = None, piano: list | None = None,
    passi: tuple[str, ...] | None = None, argomenti: dict[str, tuple[str, ...]] | None = None,
    da_controllo: bool = False,
) -> int:
    ""

    stop = stop or threading.Event()
    tutti = [p for p in (piano or L0R.PIANO) if p.sorgente == sid]
    if da_controllo:
        noti = {p.nome for p in tutti}
        if not passi or any(n not in noti for n in passi):
            print(
                F(
                    f"⛔ {sid}: il controllo chiede passi che il giro della fonte non ha",
                    f"⛔ {sid}: the check asks for steps that the source's run does not have",
                )
            )
            return 2
        argomenti = argomenti or {}
        tutti = [
            replace(p, args=(p.args[0], *argomenti[p.nome])) if p.nome in argomenti else p
            for p in tutti
            if p.nome in passi
        ]
    passi = tutti
    if not passi or (sid not in LEGGERE and not da_controllo):
        print(
            F(
                f"⛔ {sid}: non e' una fonte leggera del giro (LEGGERE)",
                f"⛔ {sid}: not a lightweight source of the run (LEGGERE)",
            )
        )
        return 2
    esiti = cartella / "esiti.tsv"
    ril = _prendi(LOCK_RILETTURA, aspetta=False)
    if ril is None:
        print(
            F(
                "⛔ il full run sta rileggendo: la fonte si scarica quando ha finito",
                "⛔ the full run is re-reading: the source can be downloaded once it finishes",
            )
        )
        return 75
    os.close(
        ril
    )
    lz = ammetti(f"fonte-{sid}", bisogno([p.nome for p in passi], _misure_picchi([cartella])))
    if lz is None:
        print(
            F(
                "⛔ adesso non c'e' memoria per un altro lavoro (budget condiviso): riprova piu' tardi",
                "⛔ no memory for another job right now (shared budget): try again later",
            )
        )
        return 75
    try:
        _esito_sicuro(esiti, "START", f"{len(passi)} steps", f"L0 only, source {sid}")
        chiusi = []
        try:
            for p in passi:
                chiusi.append(
                    esegui_in_corsia(
                        L0R,
                        p,
                        cartella,
                        f"fonte-{sid}",
                        stop,
                        py=py or list(L0R.PY),
                        cwd=cwd or L0R.ROOT,
                        aspetta_fonte=False,
                    )
                )
        except FonteOccupata:


            restano = [p.nome for p in passi[len(chiusi) :]]
            _esito_sicuro(
                esiti,
                L0R.DIARIO_FINE,
                ("not closed: " + ", ".join(restano)) if chiusi else L0R.DIARIO_NON_PARTITO,
                f"{sid} is already being downloaded by another process",
            )
            print(
                F(
                    f"⛔ {sid} la sta gia' scaricando il full run o un altro processo",
                    f"⛔ {sid} is already being downloaded by the full run or another process",
                )
            )
            return 75
        except (Fermato, KeyboardInterrupt):
            _esito_sicuro(esiti, L0R.DIARIO_FINE, L0R.DIARIO_FERMATO, "not closed: " + sid)
            return 130
        non = [p.nome for p, ok in zip(passi, chiusi, strict=False) if not ok]
        _esito_sicuro(
            esiti, "END", "not closed: " + (", ".join(non) or "none"), *campi_fine_saltati(L0R, esiti)
        )
        return 1 if non else 0
    finally:
        with suppress(Exception):
            lz.release()


def main() -> int:
    ap = argparse.ArgumentParser(
        description=((__doc__ or "").strip().splitlines() or ["Download one lightweight source"])[0]
    )
    ap.add_argument(
        "--fonte",
        required=True,
        help=F(
            "id del registro (tools/sorgenti.py), una fonte leggera",
            "registry id (tools/sorgenti.py), a lightweight source",
        ),
    )
    ap.add_argument(
        "--dir",
        type=Path,
        required=True,
        help=F("cartella del diario di questo scarico", "diary folder for this download"),
    )
    a = ap.parse_args()

    if riga_codice := copia_ferma.riga_del_diario():
        print("impostazioni · " + " · ".join(riga_codice), flush=True)

    signal.signal(signal.SIGTERM, lambda _s, _f: (_ for _ in ()).throw(KeyboardInterrupt()))
    stop = threading.Event()
    try:
        return scarica_fonte(carica_giro(), a.fonte, a.dir, stop=stop)
    except KeyboardInterrupt:
        stop.set()
        return 130


def __getattr__(nome: str):
    ""

    if nome == "CORSIE_IN_PIU":
        return carica_giro().corsie_in_piu()
    raise AttributeError(f"module {__name__!r} has no attribute {nome!r}")


if __name__ == "__main__":


    copia_ferma.rilancia(__file__, sys.argv[1:])
    sys.exit(main())

""









from __future__ import annotations

import errno
import fcntl
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest



ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "tools" / "cross-source"

PROTECTED_SCRIPTS = [
    "xs-pipeline-run.py",
    "xs-l3-index.py",
    "xs-l3-graph.py",
    "xs-l2-knowledge-extract.py",
    "xs-l3-deep-extract.py",
    "xs-l3-extract-relationships.py",
]





def test_acquire_and_release(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-lock") is True
    lock_file = tmp_path / "test-lock.pid"
    assert lock_file.exists()
    assert lock_file.read_text().strip() == str(os.getpid())

    release_pid_lock("test-lock")
    assert not lock_file.exists()


def test_double_acquire_returns_false(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-double") is True



    lock_file = tmp_path / "test-double.pid"
    lock_file.write_text(str(os.getpid()))

    assert acquire_pid_lock("test-double") is False

    release_pid_lock("test-double")


def test_stale_lock_cleanup(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    lock_file = tmp_path / "test-stale.pid"

    lock_file.write_text("999999999")

    assert acquire_pid_lock("test-stale") is True
    assert lock_file.read_text().strip() == str(os.getpid())

    release_pid_lock("test-stale")


def test_invalid_pid_in_lock(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    lock_file = tmp_path / "test-invalid.pid"
    lock_file.write_text("not-a-pid")

    assert acquire_pid_lock("test-invalid") is True
    release_pid_lock("test-invalid")


def test_permission_error_returns_false(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    lock_file = tmp_path / "test-perm.pid"
    lock_file.write_text(str(os.getpid()))

    with patch("os.kill", side_effect=PermissionError):
        assert acquire_pid_lock("test-perm") is False


def test_release_nonexistent_is_noop(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import release_pid_lock

    release_pid_lock("nonexistent-lock")















@pytest.fixture
def estraneo():
    ""
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    yield p
    if p.poll() is None:
        p.kill()
    p.wait(timeout=10)


def _orologio_avanti(m, secondi: float = 3600) -> None:
    ""

    vero = time.time
    m.setattr(time, "time", lambda: vero() + secondi)


def _flock_libero(percorso: Path) -> bool:
    if not percorso.exists():
        return True
    with percorso.open("a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        fcntl.flock(fh, fcntl.LOCK_UN)
        return True


def test_pid_passato_a_un_altro_processo_non_nega(tmp_path, monkeypatch, estraneo):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    lock_file = tmp_path / "test-riciclo.pid"
    lock_file.write_text(str(estraneo.pid))
    with monkeypatch.context() as m:
        _orologio_avanti(m)
        assert acquire_pid_lock("test-riciclo") is True
    assert lock_file.read_text().strip() == str(os.getpid())
    assert estraneo.poll() is None, "il processo col pid riciclato non si tocca"
    release_pid_lock("test-riciclo")
    assert not lock_file.exists()


def test_chi_puo_aver_scritto_il_file_nega_anche_col_flock_libero(tmp_path, monkeypatch, estraneo):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    time.sleep(0.2)
    lock_file = tmp_path / "test-scrittore.pid"
    lock_file.write_text(str(estraneo.pid))

    assert _flock_libero(tmp_path / ".locks" / "test-scrittore.lock")
    assert acquire_pid_lock("test-scrittore") is False
    assert lock_file.read_text() == str(estraneo.pid)
    assert _flock_libero(tmp_path / ".locks" / "test-scrittore.lock"), "chi nega lascia il flock"


def _indietro_con_utime(percorso: Path) -> None:
    vecchia = time.time() - 3600
    os.utime(percorso, (vecchia, vecchia))


def _indietro_con_una_copia(percorso: Path) -> None:
    ""
    _indietro_con_utime(percorso)
    copia = percorso.with_name(percorso.name + ".copia")
    shutil.copy2(percorso, copia)
    os.replace(copia, percorso)


@pytest.mark.parametrize(
    "indietro", [_indietro_con_utime, _indietro_con_una_copia], ids=["utime", "copia"]
)
def test_la_data_del_pidfile_portata_indietro_non_fa_concedere(
    tmp_path, monkeypatch, estraneo, indietro
):
    ""


    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    time.sleep(0.2)
    lock_file = tmp_path / "test-indietro.pid"
    lock_file.write_text(str(estraneo.pid))
    indietro(lock_file)
    assert lock_file.stat().st_mtime < time.time() - 3000, (
        "la data di modifica non e' tornata indietro"
    )

    assert _flock_libero(tmp_path / ".locks" / "test-indietro.lock")
    assert acquire_pid_lock("test-indietro") is False
    assert lock_file.read_text() == str(estraneo.pid)


def _ps_manca(cmd, *a, **k):
    raise FileNotFoundError(2, "No such file or directory (finto)", cmd[0])


def _ps_oltre_il_tetto(cmd, *a, **k):
    raise subprocess.TimeoutExpired(cmd, k.get("timeout"))


def _ps_vuoto(cmd, *a, **k):
    return subprocess.CompletedProcess(cmd, 0, "", "")


def _ps_rotto(cmd, *a, **k):
    return subprocess.CompletedProcess(cmd, 0, "1x:2y\n", "")


def _ps_con_errore(cmd, *a, **k):
    return subprocess.CompletedProcess(cmd, 1, "00:01\n", "")


@pytest.mark.parametrize(
    "finto",
    [_ps_manca, _ps_oltre_il_tetto, _ps_vuoto, _ps_rotto, _ps_con_errore],
    ids=["manca", "oltre-il-tetto", "vuoto", "rotto", "uscita-1"],
)
def test_un_errore_di_ps_nega(tmp_path, monkeypatch, estraneo, finto):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    lock_file = tmp_path / "test-ps.pid"
    lock_file.write_text(str(estraneo.pid))
    vero = subprocess.run
    chiamato = []

    def run(cmd, *a, **k):
        if cmd and cmd[0] == "/bin/ps":
            chiamato.append(cmd)
            return finto(cmd, *a, **k)
        return vero(cmd, *a, **k)

    with monkeypatch.context() as m:
        _orologio_avanti(m)
        m.setattr(subprocess, "run", run)
        assert acquire_pid_lock("test-ps") is False
    assert chiamato, "ps non e' stato chiesto"
    assert lock_file.read_text() == str(estraneo.pid)
    assert _flock_libero(tmp_path / ".locks" / "test-ps.lock")


def test_un_ps_lento_non_fa_concedere(tmp_path, monkeypatch, estraneo):
    ""


    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    time.sleep(0.2)
    lock_file = tmp_path / "test-lento.pid"
    lock_file.write_text(str(estraneo.pid))
    salto = [0.0]
    vero_time = time.time
    vero_run = subprocess.run

    def run(cmd, *a, **k):
        risposta = vero_run(cmd, *a, **k)
        if cmd and cmd[0] == "/bin/ps":
            salto[0] = 70.0
        return risposta

    with monkeypatch.context() as m:
        m.setattr(time, "time", lambda: vero_time() + salto[0])
        m.setattr(subprocess, "run", run)
        assert acquire_pid_lock("test-lento") is False
    assert salto[0] == 70.0, "ps non e' stato chiesto"
    assert lock_file.read_text() == str(estraneo.pid)


def test_chi_si_rilancia_con_execve_tiene_il_lucchetto(tmp_path, monkeypatch):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    pronto = tmp_path / "rilanciato"
    figlio = (
        "import os, sys\n"
        f"sys.path.insert(0, {str(ROOT / 'tools')!r})\n"
        "import sbk_config as c\n"
        "assert c.acquire_pid_lock('test-execve')\n"
        "codice = 'import pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(\"x\"); time.sleep(60)'\n"
        f"os.execv(sys.executable, [sys.executable, '-c', codice, {str(pronto)!r}])\n"
    )
    env = {**os.environ, "SBK_DATA_ROOT": str(tmp_path)}
    p = subprocess.Popen([sys.executable, "-c", figlio], env=env)
    try:
        fine = time.monotonic() + 30
        while time.monotonic() < fine and not pronto.exists() and p.poll() is None:
            time.sleep(0.05)
        assert pronto.exists(), f"il figlio non si e' rilanciato (uscita {p.poll()})"
        assert (tmp_path / "test-execve.pid").read_text().strip() == str(p.pid)
        assert _flock_libero(tmp_path / ".locks" / "test-execve.lock")
        assert acquire_pid_lock("test-execve") is False
    finally:
        if p.poll() is None:
            p.kill()
        p.wait(timeout=10)


def test_flock_tenuto_nega_anche_col_pid_morto_nel_file(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    (tmp_path / ".locks").mkdir()
    (tmp_path / "test-tenuto.pid").write_text("999999999")
    with (tmp_path / ".locks" / "test-tenuto.lock").open("w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert acquire_pid_lock("test-tenuto") is False


def test_col_flock_tenuto_il_pidfile_non_si_tocca(tmp_path, monkeypatch):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    (tmp_path / ".locks").mkdir()
    lock_file = tmp_path / "test-ordine.pid"
    lock_file.write_text("999999999")
    aperti = []
    vero_open = os.open

    def os_open(percorso, *a, **k):
        aperti.append(str(percorso))
        return vero_open(percorso, *a, **k)

    with (tmp_path / ".locks" / "test-ordine.lock").open("w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with monkeypatch.context() as m:
            m.setattr(os, "open", os_open)
            assert acquire_pid_lock("test-ordine") is False
    assert lock_file.read_text() == "999999999"
    assert str(lock_file) not in aperti, "chi nega ha provato a scrivere il suo pidfile"


def test_il_rilascio_toglie_il_pidfile_prima_di_lasciare_il_flock(tmp_path, monkeypatch):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-uscita") is True
    lock_file = tmp_path / "test-uscita.pid"
    visto = []
    vero_flock = fcntl.flock

    def flock(f, op):
        if op & fcntl.LOCK_UN:
            visto.append(lock_file.exists())
        return vero_flock(f, op)

    with monkeypatch.context() as m:
        m.setattr(fcntl, "flock", flock)
        release_pid_lock("test-uscita")
    assert visto == [False], f"pidfile ancora li' quando il flock si lascia: {visto}"
    assert not lock_file.exists()


def test_senza_flock_un_pid_vivo_nega_sempre(tmp_path, monkeypatch, estraneo):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    lock_file = tmp_path / "test-senza-flock.pid"
    lock_file.write_text(str(estraneo.pid))

    def flock(f, op):
        raise OSError(errno.EOPNOTSUPP, "flock non supportato (finto)")

    with monkeypatch.context() as m:
        _orologio_avanti(m)
        m.setattr(fcntl, "flock", flock)
        assert acquire_pid_lock("test-senza-flock") is False
    assert lock_file.read_text() == str(estraneo.pid)


def test_due_richieste_insieme_una_sola_passa(tmp_path, monkeypatch):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    for giro in range(30):
        nome = f"test-insieme-{giro}"
        via = threading.Barrier(2)
        esiti: list = []

        def chiedi(nome=nome, via=via, esiti=esiti):
            via.wait()
            esiti.append(acquire_pid_lock(nome))

        fili = [threading.Thread(target=chiedi) for _ in range(2)]
        for f in fili:
            f.start()
        for f in fili:
            f.join(timeout=30)
        assert sorted(esiti) == [False, True], (giro, esiti)
        release_pid_lock(nome)






_FIGLIO_DUE_PROCESSI = r"""
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import sbk_config as c

cartella, nome, ruolo = sys.argv[2], sys.argv[3], sys.argv[4]
altro = "lento" if ruolo == "svelto" else "svelto"


def aspetta(file, entro):
    fine = time.monotonic() + entro
    while time.monotonic() < fine and not os.path.exists(os.path.join(cartella, file)):
        time.sleep(0.002)


def segna(file, testo=""):
    with open(os.path.join(cartella, file + ".tmp"), "w") as fh:
        fh.write(testo)
    os.replace(os.path.join(cartella, file + ".tmp"), os.path.join(cartella, file))


vero_fstat = os.fstat


def fstat(fd):
    segna("letto-" + ruolo)
    aspetta("letto-" + altro, 1.0)
    if ruolo == "lento":
        time.sleep(0.3)
    return vero_fstat(fd)


os.fstat = fstat
segna("pronto-" + ruolo)
aspetta("via", 30)
ok = c.acquire_pid_lock(nome)
os.fstat = vero_fstat
esito = {"ok": ok, "pid": os.getpid()}
segna("risposta-" + ruolo)
if ok:
    try:
        os.close(os.open(os.path.join(cartella, "dentro"), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        esito["dentro_gia_preso"] = True
    aspetta("risposta-" + altro, 30)
    try:
        with open(os.path.join(str(c.DATA_ROOT), nome + ".pid")) as fh:
            esito["pidfile"] = fh.read()
    except FileNotFoundError:
        esito["pidfile"] = "mancante"
    c.release_pid_lock(nome)
segna("esito-" + ruolo, json.dumps(esito))
"""


def test_due_processi_che_chiedono_insieme_ne_passa_uno(tmp_path):
    ""


    env = {**os.environ, "SBK_DATA_ROOT": str(tmp_path)}
    for giro in range(3):
        nome = f"test-processi-{giro}"
        cartella = tmp_path / f"giro-{giro}"
        cartella.mkdir()
        (tmp_path / f"{nome}.pid").write_text("999999999")
        figli = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    _FIGLIO_DUE_PROCESSI,
                    str(ROOT / "tools"),
                    str(cartella),
                    nome,
                    ruolo,
                ],
                env=env,
            )
            for ruolo in ("svelto", "lento")
        ]
        try:
            fine = time.monotonic() + 60
            while time.monotonic() < fine and not all(
                (cartella / f"pronto-{r}").exists() for r in ("svelto", "lento")
            ):
                time.sleep(0.01)
            (cartella / "via").write_text("")
            for f in figli:
                f.wait(timeout=60)
        finally:
            for f in figli:
                if f.poll() is None:
                    f.kill()
                    f.wait(timeout=10)
        assert [f.returncode for f in figli] == [0, 0], giro
        esiti = [json.loads((cartella / f"esito-{r}").read_text()) for r in ("svelto", "lento")]
        passati = [e for e in esiti if e["ok"]]
        assert len(passati) == 1, (giro, esiti)
        assert passati[0]["pidfile"] == str(passati[0]["pid"]), (giro, esiti)
        assert not any(e.get("dentro_gia_preso") for e in esiti), (giro, esiti)


@pytest.mark.parametrize("testo", ["0", "-1", "99999999999999999999", "", "  \n", "12x"])
def test_pidfile_che_non_e_un_pid_non_nega(tmp_path, monkeypatch, testo):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    (tmp_path / "test-grezzo.pid").write_text(testo)
    assert acquire_pid_lock("test-grezzo") is True
    release_pid_lock("test-grezzo")


def test_il_secondo_rilascio_non_toglie_il_pidfile_di_un_altro(tmp_path, monkeypatch, estraneo):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-rilascio") is True
    release_pid_lock("test-rilascio")
    (tmp_path / "test-rilascio.pid").write_text(str(estraneo.pid))
    release_pid_lock("test-rilascio")
    assert (tmp_path / "test-rilascio.pid").read_text() == str(estraneo.pid)


def test_avvio_dopo_la_scrittura(estraneo):
    ""
    from sbk_config import _lucchetto_partito_dopo

    assert _lucchetto_partito_dopo(estraneo.pid, time.time() - 3600) is True
    assert _lucchetto_partito_dopo(estraneo.pid, time.time()) is False
    morto = subprocess.Popen([sys.executable, "-c", "pass"])
    morto.wait(timeout=10)
    assert _lucchetto_partito_dopo(morto.pid, time.time() - 3600) is None


@pytest.mark.parametrize(
    "uscita",
    [
        "",
        "abc",
        "-5-00:00:00",
        "-1:-30",
        "1:2:3:4",
        "61:00",
        "00:61",
        "25:00:00",
        "1_0:00",
        "١٢:00",
        "12345678-00:00:00",
        "00:00\n00:01",
        "+1:00",
        "1 :00",
    ],
)
def test_un_eta_di_ps_fuori_forma_non_si_sa(monkeypatch, uscita):
    ""


    from sbk_config import _lucchetto_partito_dopo

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, *a, **k: subprocess.CompletedProcess(cmd, 0, uscita + "\n", ""),
    )
    assert _lucchetto_partito_dopo(12345, time.time() - 365 * 86400) is None


@pytest.mark.parametrize(
    "uscita, atteso",
    [
        ("00:01", True),
        ("  1-02:03:04  ", True),
        ("23:59:59", True),
        ("400-00:00:00", False),
        ("9999999-00:00:00", False),
    ],
)
def test_un_eta_di_ps_buona(monkeypatch, uscita, atteso):
    ""

    from sbk_config import _lucchetto_partito_dopo

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, *a, **k: subprocess.CompletedProcess(cmd, 0, uscita + "\n", ""),
    )
    assert _lucchetto_partito_dopo(12345, time.time() - 30 * 86400) is atteso







_SOLO_MAC = pytest.mark.skipif(
    sys.platform != "darwin", reason="l'istante di nascita si legge con libproc di macOS"
)


def _identita(percorso: Path, pid: int, avvio: int) -> None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(f"{pid} {avvio}\n")


@_SOLO_MAC
def test_chi_prende_lascia_la_sua_identita_e_chi_rilascia_la_toglie(tmp_path, monkeypatch):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import _lucchetto_avvio, acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-identita") is True
    identita = tmp_path / ".locks" / "test-identita.avvio"
    avvio = _lucchetto_avvio(os.getpid())
    assert avvio is not None and avvio > 0
    assert identita.read_text() == f"{os.getpid()} {avvio}\n"
    assert (tmp_path / "test-identita.pid").read_bytes() == str(os.getpid()).encode()
    release_pid_lock("test-identita")
    assert not identita.exists()
    assert not (tmp_path / "test-identita.pid").exists()


@_SOLO_MAC
def test_il_rilascio_non_toglie_l_identita_di_un_altro(tmp_path, monkeypatch, estraneo):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import _lucchetto_avvio, acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-identita-altrui") is True
    identita = tmp_path / ".locks" / "test-identita-altrui.avvio"
    _identita(identita, estraneo.pid, _lucchetto_avvio(estraneo.pid))
    release_pid_lock("test-identita-altrui")
    assert identita.read_text() == f"{estraneo.pid} {_lucchetto_avvio(estraneo.pid)}\n"


@_SOLO_MAC
def test_il_rilascio_toglie_l_identita_prima_di_lasciare_il_flock(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-identita-uscita") is True
    identita = tmp_path / ".locks" / "test-identita-uscita.avvio"
    assert identita.exists()
    visto = []
    vero_flock = fcntl.flock

    def flock(f, op):
        if op & fcntl.LOCK_UN:
            visto.append(identita.exists())
        return vero_flock(f, op)

    with monkeypatch.context() as m:
        m.setattr(fcntl, "flock", flock)
        release_pid_lock("test-identita-uscita")
    assert visto == [False], f"identita' ancora li' quando il flock si lascia: {visto}"


@_SOLO_MAC
def test_chi_tiene_vivo_con_l_identita_che_combacia_nega_anche_con_l_orologio_avanti(
    tmp_path, monkeypatch, estraneo
):
    ""


    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import _lucchetto_avvio, acquire_pid_lock

    lock_file = tmp_path / "test-veto.pid"
    lock_file.write_text(str(estraneo.pid))
    _identita(tmp_path / ".locks" / "test-veto.avvio", estraneo.pid, _lucchetto_avvio(estraneo.pid))
    with monkeypatch.context() as m:
        _orologio_avanti(m)
        assert acquire_pid_lock("test-veto") is False
    assert lock_file.read_text() == str(estraneo.pid)
    assert _flock_libero(tmp_path / ".locks" / "test-veto.lock")


@_SOLO_MAC
def test_chi_si_rilancia_con_execve_tiene_il_lucchetto_anche_con_l_orologio_avanti(
    tmp_path, monkeypatch
):
    ""


    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock

    pronto = tmp_path / "rilanciato"
    figlio = (
        "import os, sys\n"
        f"sys.path.insert(0, {str(ROOT / 'tools')!r})\n"
        "import sbk_config as c\n"
        "assert c.acquire_pid_lock('test-execve-orologio')\n"
        "codice = 'import pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(\"x\"); time.sleep(60)'\n"
        f"os.execv(sys.executable, [sys.executable, '-c', codice, {str(pronto)!r}])\n"
    )
    env = {**os.environ, "SBK_DATA_ROOT": str(tmp_path)}
    p = subprocess.Popen([sys.executable, "-c", figlio], env=env)
    try:
        fine = time.monotonic() + 30
        while time.monotonic() < fine and not pronto.exists() and p.poll() is None:
            time.sleep(0.05)
        assert pronto.exists(), f"il figlio non si e' rilanciato (uscita {p.poll()})"
        assert (tmp_path / ".locks" / "test-execve-orologio.avvio").read_text().split()[0] == str(
            p.pid
        )
        assert _flock_libero(tmp_path / ".locks" / "test-execve-orologio.lock")
        with monkeypatch.context() as m:
            _orologio_avanti(m)
            assert acquire_pid_lock("test-execve-orologio") is False
    finally:
        if p.poll() is None:
            p.kill()
        p.wait(timeout=10)


def _identita_di_un_morto(percorso: Path, pid: int, avvio: int) -> None:
    _identita(percorso, pid, avvio + 1)


def _identita_di_un_altro_pid(percorso: Path, pid: int, avvio: int) -> None:
    _identita(percorso, pid + 1, avvio)


def _identita_rotta(percorso: Path, pid: int, avvio: int) -> None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(f"{pid} x{avvio}\n")


def _identita_vuota(percorso: Path, pid: int, avvio: int) -> None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text("")


def _identita_enorme(percorso: Path, pid: int, avvio: int) -> None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(f"{pid} {avvio}\n" + "9" * 100000)


def _identita_assente(percorso: Path, pid: int, avvio: int) -> None:
    pass


@_SOLO_MAC
@pytest.mark.parametrize(
    "scrivi",
    [
        _identita_di_un_morto,
        _identita_di_un_altro_pid,
        _identita_rotta,
        _identita_vuota,
        _identita_enorme,
        _identita_assente,
    ],
    ids=["di-un-morto", "altro-pid", "rotta", "vuota", "enorme", "assente"],
)
def test_il_pid_riciclato_passa_con_qualunque_identita_che_non_combacia(
    tmp_path, monkeypatch, estraneo, scrivi
):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import _lucchetto_avvio, acquire_pid_lock, release_pid_lock

    lock_file = tmp_path / "test-riciclo-identita.pid"
    lock_file.write_text(str(estraneo.pid))
    scrivi(
        tmp_path / ".locks" / "test-riciclo-identita.avvio",
        estraneo.pid,
        _lucchetto_avvio(estraneo.pid),
    )
    with monkeypatch.context() as m:
        _orologio_avanti(m)
        assert acquire_pid_lock("test-riciclo-identita") is True
    assert lock_file.read_text() == str(os.getpid())
    release_pid_lock("test-riciclo-identita")


def test_l_istante_che_non_si_legge_non_ferma_chi_prende(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    monkeypatch.setattr("sbk_config._lucchetto_avvio", lambda pid: None)
    from sbk_config import acquire_pid_lock, release_pid_lock

    assert acquire_pid_lock("test-senza-istante") is True
    assert not (tmp_path / ".locks" / "test-senza-istante.avvio").exists()
    release_pid_lock("test-senza-istante")
    assert not (tmp_path / "test-senza-istante.pid").exists()


def test_l_identita_che_non_si_scrive_non_ferma_chi_prende(tmp_path, monkeypatch):
    ""
    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import acquire_pid_lock, release_pid_lock

    (tmp_path / ".locks" / "test-identita-cartella.avvio").mkdir(parents=True)
    assert acquire_pid_lock("test-identita-cartella") is True
    assert (tmp_path / ".locks" / "test-identita-cartella.avvio").is_dir()
    release_pid_lock("test-identita-cartella")


@_SOLO_MAC
def test_l_istante_che_non_si_legge_a_chi_chiede_lascia_decidere_la_data(
    tmp_path, monkeypatch, estraneo
):
    ""

    monkeypatch.setattr("sbk_config.DATA_ROOT", tmp_path)
    from sbk_config import _lucchetto_avvio, acquire_pid_lock, release_pid_lock

    (tmp_path / "test-istante-chiede.pid").write_text(str(estraneo.pid))
    _identita(
        tmp_path / ".locks" / "test-istante-chiede.avvio",
        estraneo.pid,
        _lucchetto_avvio(estraneo.pid),
    )
    with monkeypatch.context() as m:
        _orologio_avanti(m)
        m.setattr("sbk_config._lucchetto_avvio", lambda pid: None)
        assert acquire_pid_lock("test-istante-chiede") is True
    release_pid_lock("test-istante-chiede")


@_SOLO_MAC
def test_l_istante_di_nascita(estraneo):
    ""

    from sbk_config import _lucchetto_avvio

    a = _lucchetto_avvio(estraneo.pid)
    assert a is not None and a == _lucchetto_avvio(estraneo.pid)
    assert _lucchetto_avvio(os.getpid()) not in (None, a)
    morto = subprocess.Popen([sys.executable, "-c", "pass"])
    morto.wait(timeout=10)
    assert _lucchetto_avvio(morto.pid) is None
    assert _lucchetto_avvio(1) is None





@pytest.mark.parametrize("script_name", PROTECTED_SCRIPTS)
def test_protected_script_has_pid_lock(script_name):
    ""
    script_path = TOOLS_DIR / script_name
    assert script_path.exists(), f"{script_name} not found at {script_path}"
    content = script_path.read_text(encoding="utf-8")
    assert "acquire_pid_lock" in content, f"{script_name} missing acquire_pid_lock import"


@pytest.mark.parametrize("script_name", PROTECTED_SCRIPTS)
def test_protected_script_has_release(script_name):
    ""
    script_path = TOOLS_DIR / script_name
    content = script_path.read_text(encoding="utf-8")


    has_release = "release_pid_lock" in content
    has_acquire = "acquire_pid_lock" in content
    assert has_release or has_acquire, f"{script_name} missing lock release mechanism"


def test_concurrency_check_script_exists():
    ""
    check_script = TOOLS_DIR / "xs-util-concurrency-check.py"
    assert check_script.exists()
    content = check_script.read_text(encoding="utf-8")
    assert "PROTECTED_SCRIPTS" in content
    assert "acquire_pid_lock" in content

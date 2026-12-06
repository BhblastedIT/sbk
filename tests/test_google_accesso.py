""






from __future__ import annotations

import importlib.util
import shutil
import sys
import types
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"

_N = [0]


def _carica_copia(cartella: Path, accesso: types.ModuleType | None = None):
    ""

    cartella.mkdir(parents=True, exist_ok=True)
    shutil.copy(TOOLS_DIR / "google_accesso.py", cartella / "google_accesso.py")
    _N[0] += 1
    if accesso is not None:
        (cartella / (accesso.__name__ + ".py")).write_text("", encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        "google_accesso_copia" + str(_N[0]), cartella / "google_accesso.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _LoginFinto(types.ModuleType):
    ""

    class NoLogin(Exception):
        pass

    def __init__(self, senza: bool = False):
        super().__init__("google_oauth")
        self.chiamate: list = []
        self.senza = senza

    def gmail_label(self, casella):
        self.chiamate.append(("gmail_label", casella))
        return "etichetta-di-" + casella, casella

    def credentials(self, servizio, etichetta, permessi):
        self.chiamate.append(("credentials", servizio, etichetta, permessi))
        if self.senza:
            raise self.NoLogin("no Google login stored as " + servizio + "/" + etichetta)
        return "credenziali-del-login"


@pytest.fixture(autouse=True)
def _cammino(monkeypatch):
    ""
    monkeypatch.setattr(sys, "path", list(sys.path))


@pytest.fixture
def login(monkeypatch):
    finto = _LoginFinto()
    monkeypatch.setitem(sys.modules, "google_oauth", finto)
    return finto


def test_senza_accesso_attaccato_la_posta_usa_il_login_di_chi_installa(tmp_path, login):
    g = _carica_copia(tmp_path / "prodotto")
    assert g.attaccato() is False
    assert g.chiave() == ""
    creds = g.credenziali("persona@example.com", ["https://www.googleapis.com/auth/gmail.readonly"])
    assert creds == "credenziali-del-login"
    assert login.chiamate == [
        ("gmail_label", "persona@example.com"),
        (
            "credentials",
            g.PORTACHIAVI_POSTA,
            "etichetta-di-persona@example.com",
            ["https://www.googleapis.com/auth/gmail.readonly"],
        ),
    ]


def test_senza_accesso_attaccato_gli_altri_dicono_il_loro_portachiavi(tmp_path, login):
    g = _carica_copia(tmp_path / "prodotto")
    g.credenziali(
        "persona@example.com", ["scope-finto"], portachiavi="portachiavi-finto", radice=tmp_path
    )
    assert login.chiamate == [
        ("credentials", "portachiavi-finto", "persona@example.com", ["scope-finto"])
    ]


def test_senza_accesso_attaccato_della_casella_non_da_niente(tmp_path, login):
    g = _carica_copia(tmp_path / "prodotto")
    assert g.della_casella("persona@example.com", ["scope-finto"]) is None
    assert login.chiamate == []


def test_senza_accesso_attaccato_la_casella_vuota_ferma(tmp_path, login):
    g = _carica_copia(tmp_path / "prodotto")
    with pytest.raises(SystemExit):
        g.credenziali("", ["scope-finto"])
    assert login.chiamate == []


def test_senza_login_si_ferma_e_lo_dice(tmp_path, monkeypatch):
    finto = _LoginFinto(senza=True)
    monkeypatch.setitem(sys.modules, "google_oauth", finto)
    g = _carica_copia(tmp_path / "prodotto")
    with pytest.raises(SystemExit) as e:
        g.credenziali("persona@example.com", ["scope-finto"], portachiavi="portachiavi-finto")
    assert "portachiavi-finto/persona@example.com" in str(e.value.code)


@pytest.fixture
def accesso(monkeypatch):
    ""
    _N[0] += 1
    finto = types.ModuleType("google_accesso_finto" + str(_N[0]))
    finto.CHIAMATE = []

    def credenziali(casella, permessi, chiave=None, radice=None):
        finto.CHIAMATE.append(("credenziali", casella, permessi, chiave, radice))
        return "credenziali-attaccate"

    def della_casella(casella, permessi):
        finto.CHIAMATE.append(("della_casella", casella, permessi))
        return "credenziali-della-casella" if casella.endswith("@example.com") else None

    finto.chiave = lambda: "chiave-finta.json"
    finto.credenziali = credenziali
    finto.della_casella = della_casella
    monkeypatch.setitem(sys.modules, finto.__name__, finto)
    return finto


def test_con_un_accesso_attaccato_le_credenziali_le_da_lui(tmp_path, login, accesso):
    g = _carica_copia(tmp_path / "con-accesso", accesso)
    assert g.ATTACCATO is accesso
    assert g.attaccato() is True
    assert g.chiave() == "chiave-finta.json"
    assert g.credenziali(
        "persona@example.com", ["scope-finto"], chiave="k.json", radice=tmp_path
    ) == ("credenziali-attaccate")
    assert g.della_casella("persona@example.com", ["scope-finto"]) == "credenziali-della-casella"
    assert g.della_casella("persona@acme.example", ["scope-finto"]) is None
    chiamate = g.ATTACCATO.CHIAMATE
    assert chiamate == [
        ("credenziali", "persona@example.com", ["scope-finto"], "k.json", tmp_path),
        ("della_casella", "persona@example.com", ["scope-finto"]),
        ("della_casella", "persona@acme.example", ["scope-finto"]),
    ]
    assert login.chiamate == []


def test_con_un_accesso_attaccato_la_casella_vuota_passa_a_lui(tmp_path, login, accesso):
    ""
    g = _carica_copia(tmp_path / "con-accesso", accesso)
    assert g.credenziali("", ["scope-finto"]) == "credenziali-attaccate"
    assert g.ATTACCATO.CHIAMATE == [("credenziali", "", ["scope-finto"], None, None)]


class _LoginConEtichette(_LoginFinto):
    ""


    def __init__(self, fatti: set, posta: dict):
        super().__init__()
        self.fatti = fatti
        self.posta = posta

    def gmail_label(self, casella):
        self.chiamate.append(("gmail_label", casella))
        for etichetta, indirizzo in self.posta.items():
            if casella in (etichetta, indirizzo):
                return etichetta, indirizzo
        raise SystemExit("Mailbox '" + casella + "' has no Gmail login")

    def credentials(self, servizio, etichetta, permessi):
        self.chiamate.append(("credentials", servizio, etichetta, permessi))
        if (servizio, etichetta) not in self.fatti:
            raise self.NoLogin("no Google login stored as " + servizio + "/" + etichetta)
        return "login-" + etichetta


def _con_etichette(monkeypatch, fatti, posta=None):
    finto = _LoginConEtichette(set(fatti), posta or {"lavoro": "persona@example.com"})
    monkeypatch.setitem(sys.modules, "google_oauth", finto)
    return finto


def test_senza_accesso_attaccato_un_login_con_l_etichetta_della_posta_si_trova(
    tmp_path, monkeypatch
):
    ""
    finto = _con_etichette(monkeypatch, {("portachiavi-ga", "lavoro")})
    g = _carica_copia(tmp_path / "prodotto")
    assert (
        g.credenziali("persona@example.com", ["s"], portachiavi="portachiavi-ga") == "login-lavoro"
    )
    assert [c[2] for c in finto.chiamate if c[0] == "credentials"] == [
        "persona@example.com",
        "lavoro",
    ]


def test_senza_accesso_attaccato_un_login_scritto_dallo_strumento_si_trova(tmp_path, monkeypatch):
    ""
    finto = _con_etichette(monkeypatch, {("sbk-gsc", "main")})
    radice = tmp_path / "dati"
    (radice / "gsc").mkdir(parents=True)
    (radice / "gsc" / "accounts.json").write_text('{"main": {"property": 3}}', encoding="utf-8")
    monkeypatch.setitem(sys.modules, "sbk_config", types.SimpleNamespace(DATA_ROOT=radice))
    g = _carica_copia(tmp_path / "prodotto")
    assert g.credenziali("persona@example.com", ["s"], portachiavi="sbk-gsc") == "login-main"
    assert [c[2] for c in finto.chiamate if c[0] == "credentials"] == [
        "persona@example.com",
        "lavoro",
        "main",
    ]


def test_senza_accesso_attaccato_l_etichetta_di_partenza_si_trova(tmp_path, monkeypatch):
    ""
    _con_etichette(monkeypatch, {("sbk-gdrive", "default")}, posta={})
    g = _carica_copia(tmp_path / "prodotto")
    assert g.credenziali("altra@example.com", ["s"], portachiavi="sbk-gdrive") == "login-default"


def test_senza_login_dice_che_cosa_ha_cercato_e_il_comando(tmp_path, monkeypatch):
    _con_etichette(monkeypatch, set())
    g = _carica_copia(tmp_path / "prodotto")
    with pytest.raises(SystemExit) as e:
        g.credenziali("persona@example.com", ["s"], portachiavi="sbk-gdrive")
    testo = str(e.value.code)
    for cercato in ("persona@example.com", "lavoro", "default"):
        assert "sbk-gdrive/" + cercato in testo
    assert "gd-l0-auth.py --account" in testo


def test_la_posta_cerca_solo_l_etichetta_della_casella(tmp_path, monkeypatch):
    ""
    finto = _con_etichette(monkeypatch, set())
    g = _carica_copia(tmp_path / "prodotto")
    with pytest.raises(SystemExit) as e:
        g.credenziali("persona@example.com", ["s"])
    assert [c[2] for c in finto.chiamate if c[0] == "credentials"] == ["lavoro"]
    assert g.PORTACHIAVI_POSTA + "/lavoro" in str(e.value.code)

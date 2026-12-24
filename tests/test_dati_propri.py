""





from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import dati_propri
import pytest


TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"


@pytest.fixture(autouse=True)
def _pulisci(monkeypatch):
    monkeypatch.delenv("SBK_PRIVATE_DIR", raising=False)
    monkeypatch.delenv("SBK_DATA_ROOT", raising=False)

    monkeypatch.delitem(sys.modules, "sbk_config", raising=False)
    dati_propri.dimentica()
    yield
    dati_propri.dimentica()


def _scrivi(cartella: Path, modulo: str, valori: dict) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / (modulo + ".json")).write_text(json.dumps(valori), encoding="utf-8")


def test_cartella_in_ordine(monkeypatch, tmp_path):
    ""
    import sb_personal

    casa = tmp_path / "casa"
    monkeypatch.setenv("HOME", str(casa))
    personale = casa / ".sbk-data" / Path(*sb_personal.CARTELLA_DATI)
    assert dati_propri.cartella() == personale
    (casa / ".sbk-data" / "common" / "private").mkdir(parents=True)
    assert dati_propri.cartella() == Path.home() / ".sbk-data" / "common" / "private"
    radice = tmp_path / "radice"
    monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    assert dati_propri.cartella() == radice / Path(*sb_personal.CARTELLA_DATI)
    (radice / "common" / "private").mkdir(parents=True)
    assert dati_propri.cartella() == radice / "common" / "private"
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path / "privata"))
    assert dati_propri.cartella() == tmp_path / "privata"


@pytest.mark.parametrize("prima_la_personale", [True, False])
@pytest.mark.parametrize("con_la_variabile", [True, False])
def test_personal_data_accanto_ai_dati_propri_non_vince_mai(
    monkeypatch, tmp_path, prima_la_personale, con_la_variabile
):
    ""

    if con_la_variabile:
        radice = tmp_path / "radice"
        monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    else:
        monkeypatch.setenv("HOME", str(tmp_path / "casa"))
        radice = tmp_path / "casa" / ".sbk-data"
    propri = radice / "common" / "private"
    personale = radice / "personal" / "data"
    ordine = [(personale, "fake-personal-value"), (propri, "fake-own-value")]
    if not prima_la_personale:
        ordine.reverse()
    for cartella, valore in ordine:
        _scrivi(cartella, "modulo-finto", {"A": valore, "SOLO": valore})
    _scrivi(personale, "solo-personale", {"B": "fake-personal-value"})
    assert dati_propri.cartella() == propri
    assert dati_propri.carica("modulo-finto", "A", None) == "fake-own-value"

    assert dati_propri.carica("solo-personale", "B", "predefinito") == "predefinito"
    assert dati_propri.percorso("x.json") == propri / "x.json"


def test_senza_i_dati_propri_si_legge_personal_data(monkeypatch, tmp_path, capsys):
    ""
    radice = tmp_path / "radice"
    monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    _scrivi(radice / "personal" / "data", "modulo-finto", {"A": ["fake-value"]})
    assert dati_propri.carica("modulo-finto", "A", []) == ["fake-value"]
    assert (
        dati_propri.percorso("sbk.config.json") == radice / "personal" / "data" / "sbk.config.json"
    )
    assert dati_propri.carica("modulo-finto", "B", 3) == 3
    assert "has no key B" in capsys.readouterr().err


def test_senza_niente_ogni_carica_da_il_predefinito(monkeypatch, tmp_path, capsys):
    ""
    radice = tmp_path / "radice"
    monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    assert dati_propri.carica("modulo-finto", "A", {"x": 1}) == {"x": 1}
    assert dati_propri.carica("altro-finto", "B", None) is None
    err = capsys.readouterr().err
    assert "modulo-finto.json" in err and "altro-finto.json" in err
    assert not radice.exists()


def test_il_nome_del_posto_personale_non_sta_scritto_qui():
    ""
    testo = (TOOLS_DIR / "dati_propri.py").read_text(encoding="utf-8")
    assert '"personal"' not in testo and "'personal'" not in testo
    assert "sb_personal.cartella_dati()" in testo


def test_carica_valore(monkeypatch, tmp_path):
    (tmp_path / "modulo-finto.json").write_text(
        json.dumps({"ALIAS": {"person one": "Person One"}, "VUOTA": []}), encoding="utf-8"
    )
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("modulo-finto", "ALIAS", {}) == {"person one": "Person One"}
    assert dati_propri.carica("modulo-finto", "VUOTA", None) == []


def test_carica_torna_una_copia(monkeypatch, tmp_path):
    (tmp_path / "modulo-finto.json").write_text(json.dumps({"LISTA": [{"a": 1}]}), encoding="utf-8")
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    prima = dati_propri.carica("modulo-finto", "LISTA", [])
    prima.append({"b": 2})
    prima[0]["a"] = 9
    assert dati_propri.carica("modulo-finto", "LISTA", []) == [{"a": 1}]


def test_file_mancante_avvisa_una_volta(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("non-esiste", "X", {"a": 1}) == {"a": 1}
    assert dati_propri.carica("non-esiste", "Y", []) == []
    err = capsys.readouterr().err
    assert err.count("non-esiste.json") == 1
    assert "missing file" in err


def test_chiave_mancante_avvisa(monkeypatch, tmp_path, capsys):
    (tmp_path / "modulo-finto.json").write_text(json.dumps({"A": 1}), encoding="utf-8")
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("modulo-finto", "B", 0) == 0
    err = capsys.readouterr().err
    assert "has no key B" in err


def test_file_rotto_non_alza(monkeypatch, tmp_path, capsys):
    (tmp_path / "rotto.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "lista.json").write_text("[1, 2]", encoding="utf-8")
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("rotto", "A", "x") == "x"
    assert dati_propri.carica("lista", "A", "y") == "y"
    err = capsys.readouterr().err
    assert "rotto.json" in err and "lista.json" in err


def test_percorso(monkeypatch, tmp_path):
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.percorso("registro-finto.json") == tmp_path / "registro-finto.json"


def test_controlla_trova_chiamate_e_mancanti(monkeypatch, tmp_path, capsys):
    radice = tmp_path / "repo"
    (radice / "tools").mkdir(parents=True)
    (radice / "tools" / "uno.py").write_text(
        'import dati_propri\nA = dati_propri.carica("uno", "A", [])\nB = dati_propri.carica("uno", "B", {})\n'
        'R = dati_propri.percorso("registro-finto.json")\n',
        encoding="utf-8",
    )
    privata = tmp_path / "privata"
    privata.mkdir()
    (privata / "uno.json").write_text(json.dumps({"A": ["fake-value"]}), encoding="utf-8")
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(privata))
    chiavi, interi = dati_propri.attesi(radice)
    assert chiavi == {"uno": {"A", "B"}}
    assert interi == {"registro-finto.json"}
    assert dati_propri.controlla(radice) == 1
    out = capsys.readouterr().out
    assert "B: " + "MISSING" in out and "A: ok" in out
    assert "fake-value" not in out
    (privata / "uno.json").write_text(json.dumps({"A": [], "B": {}}), encoding="utf-8")
    (privata / "registro-finto.json").write_text("{}", encoding="utf-8")
    assert dati_propri.controlla(radice) == 0





def test_facoltativa_che_manca_non_avvisa(monkeypatch, tmp_path, capsys):
    ""
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("modulo-finto", "A", "x", facoltativa=True) == "x"
    _scrivi(tmp_path, "altro-finto", {"B": 1})
    assert dati_propri.carica("altro-finto", "A", "y", facoltativa=True) == "y"
    assert dati_propri.carica("altro-finto", "B", 0, facoltativa=True) == 1
    assert capsys.readouterr().err == ""


def test_facoltativa_su_un_file_rotto_lo_dice(monkeypatch, tmp_path, capsys):
    ""
    (tmp_path / "rotto.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "lista.json").write_text("[1, 2]", encoding="utf-8")
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("rotto", "A", "x", facoltativa=True) == "x"
    assert dati_propri.carica("lista", "A", "y", facoltativa=True) == "y"
    err = capsys.readouterr().err
    assert "rotto.json" in err and "lista.json" in err


def test_dopo_una_facoltativa_le_altre_avvisano_come_prima(monkeypatch, tmp_path, capsys):
    ""

    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("non-esiste", "X", 1, facoltativa=True) == 1
    assert capsys.readouterr().err == ""
    assert dati_propri.carica("non-esiste", "Y", 2) == 2
    assert dati_propri.carica("non-esiste", "Z", 3) == 3
    err = capsys.readouterr().err
    assert err.count("non-esiste.json") == 1 and "missing file" in err
    _scrivi(tmp_path, "modulo-finto", {"A": 1})
    assert dati_propri.carica("modulo-finto", "B", 0, facoltativa=True) == 0
    assert capsys.readouterr().err == ""
    assert dati_propri.carica("modulo-finto", "B", 0) == 0
    assert dati_propri.carica("modulo-finto", "B", 0) == 0
    assert capsys.readouterr().err.count("has no key B") == 1


def test_senza_la_parola_si_avvisa_come_prima(monkeypatch, tmp_path, capsys):
    ""
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert dati_propri.carica("non-esiste", "X", 7, facoltativa=False) == 7
    assert "non-esiste.json" in capsys.readouterr().err


def _repo_finto(tmp_path: Path, codice: dict[str, str]) -> Path:
    radice = tmp_path / "repo"
    (radice / "tools").mkdir(parents=True)
    for nome, testo in codice.items():
        (radice / "tools" / nome).write_text(testo, encoding="utf-8")
    return radice


def test_controlla_una_facoltativa_che_manca_non_conta(monkeypatch, tmp_path, capsys):
    ""

    radice = _repo_finto(
        tmp_path,
        {
            "uno.py": 'import dati_propri\nA = dati_propri.carica("uno", "A", [])\n'
            'P = dati_propri.carica("uno",\n    "P",\n    {"a": (1, 2)},  # x )\n    facoltativa=True,\n)\n'
        },
    )
    privata = tmp_path / "privata"
    _scrivi(privata, "uno", {"A": []})
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(privata))
    assert dati_propri.attesi(radice) == ({"uno": {"A", "P"}}, set())
    assert dati_propri.facoltative(radice) == {"uno": {"P"}}
    assert dati_propri.controlla(radice) == 0
    out = capsys.readouterr().out.splitlines()
    assert "  P: " + "optional, not written" in out
    assert out[-1].endswith("missing: 0")
    _scrivi(privata, "uno", {"A": [], "P": ""})
    assert dati_propri.controlla(radice) == 0
    assert "  P: ok" in capsys.readouterr().out.splitlines()


def test_controlla_la_stessa_chiave_senza_parola_altrove_conta(monkeypatch, tmp_path, capsys):
    ""
    radice = _repo_finto(
        tmp_path,
        {
            "uno.py": 'import dati_propri\nP = dati_propri.carica("uno", "P", "", facoltativa=True)\n',
            "due.py": 'import dati_propri\nP = dati_propri.carica("uno", "P", "")\n',
        },
    )
    privata = tmp_path / "privata"
    _scrivi(privata, "uno", {})
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(privata))
    assert dati_propri.facoltative(radice) == {}
    assert dati_propri.controlla(radice) == 1
    assert "  P: " + "MISSING" in capsys.readouterr().out.splitlines()


def test_controlla_la_parola_conta_solo_scritta_e_vera(monkeypatch, tmp_path):
    ""
    radice = _repo_finto(
        tmp_path,
        {
            "uno.py": 'import dati_propri\nF = True\nA = dati_propri.carica("uno", "A", "", facoltativa=False)\n'
            'B = dati_propri.carica("uno", "B", "", facoltativa=F)\nC = dati_propri.carica("uno", "C", "")\n'
            "D = altro(facoltativa=True)\n"
        },
    )
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path / "privata"))
    assert dati_propri.facoltative(radice) == {}


def test_controlla_file_assente_o_rotto_con_la_facoltativa(monkeypatch, tmp_path, capsys):
    ""
    radice = _repo_finto(
        tmp_path,
        {
            "uno.py": 'import dati_propri\nP = dati_propri.carica("uno", "P", "", facoltativa=True)\n'
        },
    )
    privata = tmp_path / "privata"
    privata.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(privata))
    assert dati_propri.controlla(radice) == 0
    out = capsys.readouterr().out
    assert "MISSING" not in out
    (privata / "uno.json").write_text("{not json", encoding="utf-8")
    assert dati_propri.controlla(radice) == 1
    assert "  P: " + "MISSING" in capsys.readouterr().out.splitlines()


def test_controlla_la_principale_del_titolare_e_facoltativa(monkeypatch, tmp_path, capsys):
    ""

    assert "PRINCIPALE" in dati_propri.facoltative().get("titolare", set())
    assert "CASELLE" not in dati_propri.facoltative().get("titolare", set())
    assert "_leggi_file" not in (TOOLS_DIR / "titolare.py").read_text(encoding="utf-8")



_INTERPRETI = [p for p in ("/usr/bin/python3",) if Path(p).is_file()] + [sys.executable]


@pytest.mark.parametrize("interprete", _INTERPRETI)
def test_import_senza_eccezioni_col_python_di_sistema(tmp_path, interprete):
    codice = (
        f"import sys; sys.path.insert(0, {str(TOOLS_DIR)!r}); import dati_propri; "
        "print(dati_propri.carica('non-esiste', 'X', 7))"
    )
    env = {"SBK_PRIVATE_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"}
    esito = subprocess.run(
        [interprete, "-B", "-c", codice], capture_output=True, text=True, env=env, check=False
    )
    assert esito.returncode == 0
    assert esito.stdout.strip() == "7"
    assert "non-esiste.json" in esito.stderr


@pytest.mark.parametrize("interprete", _INTERPRETI)
def test_titolare_si_importa_col_lettore_e_dice_il_vuoto(tmp_path, interprete):
    ""
    codice = (
        f"import sys; sys.path.insert(0, {str(TOOLS_DIR)!r}); import titolare; "
        "print(repr(titolare.casella()), repr(titolare.caselle()))"
    )
    env = {
        "SBK_DATA_ROOT": str(tmp_path / "radice"),
        "HOME": str(tmp_path),
        "PATH": "/usr/bin:/bin",
    }
    esito = subprocess.run(
        [interprete, "-B", "-c", codice], capture_output=True, text=True, env=env, check=False
    )
    assert esito.returncode == 0, esito.stderr[-400:]
    assert esito.stdout.strip() == "'' {}"
    assert "titolare.json" in esito.stderr
    assert not (tmp_path / "radice").exists()


def test_titolare_senza_nome_prende_la_principale(monkeypatch, tmp_path, capsys):
    ""



    import titolare

    caselle = {"prima": "uno@example.com", "seconda": "due@example.com"}
    _scrivi(tmp_path, "titolare", {"CASELLE": caselle, "PRINCIPALE": "seconda"})
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert titolare.principale() == "seconda"
    assert titolare.casella() == "due@example.com"
    assert titolare.casella("prima") == "uno@example.com"
    assert capsys.readouterr().err == ""
    for valori in ({"CASELLE": caselle}, {"CASELLE": caselle, "PRINCIPALE": ""}):
        _scrivi(tmp_path, "titolare", valori)
        dati_propri.dimentica()
        assert titolare.principale() == ""
        assert titolare.casella() == "uno@example.com"
        assert titolare.casella("") == ""

        assert "PRINCIPALE" not in capsys.readouterr().err


def test_titolare_principale_storta_lo_dice_e_prende_la_prima(monkeypatch, tmp_path, capsys):
    import titolare

    caselle = {"prima": "uno@example.com", "seconda": "due@example.com"}
    _scrivi(tmp_path, "titolare", {"CASELLE": caselle, "PRINCIPALE": ["seconda"]})
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert titolare.casella() == "uno@example.com"
    assert "PRINCIPALE" in capsys.readouterr().err


def test_titolare_principale_che_non_e_fra_le_caselle_lo_dice(monkeypatch, tmp_path, capsys):
    ""
    import titolare

    _scrivi(tmp_path, "titolare", {"CASELLE": {"prima": "uno@example.com"}, "PRINCIPALE": "altra"})
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert titolare.casella() == ""
    err = capsys.readouterr().err
    assert "missing mailbox" in err and "altra" in err


def test_controlla_conosce_le_due_voci_nuove():
    ""
    chiavi, interi = dati_propri.attesi()
    assert {"CASELLE", "PRINCIPALE"} <= chiavi["titolare"]
    assert "attio_spazi.json" in interi


def test_titolare_senza_caselle_dice_la_chiave_e_il_file(monkeypatch, tmp_path, capsys):
    ""

    import titolare

    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert titolare.casella() == ""
    assert titolare.casella("prima") == ""
    err = capsys.readouterr().err
    assert err.count("CASELLE") == 2 and err.count(str(tmp_path / "titolare.json")) >= 2
    assert "missing mailbox" not in err

    _scrivi(tmp_path, "titolare", {"CASELLE": {}})
    dati_propri.dimentica()
    assert titolare.casella() == ""
    assert "CASELLE" in capsys.readouterr().err


def test_titolare_con_le_caselle_non_dice_niente(monkeypatch, tmp_path, capsys):
    ""

    import titolare

    _scrivi(tmp_path, "titolare", {"CASELLE": {"prima": "uno@example.com"}, "PRINCIPALE": "prima"})
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(tmp_path))
    assert titolare.casella() == "uno@example.com"
    assert capsys.readouterr().err == ""
    assert titolare.casella("altra") == ""
    err = capsys.readouterr().err
    assert "missing mailbox" in err and "CASELLE (" not in err


def test_le_frasi_seguono_la_lingua(tmp_path):
    ""




    codice = (
        f"import sys; sys.path.insert(0, {str(TOOLS_DIR)!r}); import dati_propri; "
        "dati_propri.carica('non-esiste', 'X', 7)"
    )
    err = {}
    for lingua in ("it", "en"):
        env = {"SBK_PRIVATE_DIR": str(tmp_path), "PATH": "/usr/bin:/bin", "SB_LINGUA": lingua}
        esito = subprocess.run(
            [sys.executable, "-B", "-c", codice],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert esito.returncode == 0, esito.stderr[-400:]
        err[lingua] = esito.stderr
    frase_en = "missing file "
    frase_it = "manca il file "
    assert frase_en in err["en"] and frase_it in err["it"]

    assert (err["it"] == err["en"]) == (frase_it == frase_en)

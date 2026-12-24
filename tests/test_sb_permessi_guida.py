""










from __future__ import annotations

import datetime
import importlib.util
import json
import os
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
TOOL = RADICE / "tools" / "infrastructure" / "sb-permessi.py"


def _iso(dt):
    return dt.isoformat(timespec="seconds")


ADESSO = datetime.datetime.now().astimezone()


def _sigla() -> str:
    ""
    spec = importlib.util.spec_from_file_location(
        "sb_nomi_edizione_permessi_guida", RADICE / "tools" / "secondbrain" / "sb_nomi_edizione.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.SIGLA




RESPONSABILE_PRIMA = _sigla()


@pytest.fixture
def perm(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SB_PERMESSI_DIR", str(tmp_path / "permessi"))
    spec = importlib.util.spec_from_file_location("sb_permessi_guida", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def vietato(*a, **k):
        raise AssertionError(f"chiamata al sistema vero: {a!r}")

    monkeypatch.setattr(mod.subprocess, "run", vietato)

    mod.chiamate = []
    mod.stati = {
        "accessibilita": "dato",
        "schermo": "dato",
        "input": "dato",
        "eventi": "dato",
    }
    monkeypatch.setattr(
        mod,
        "_responsabile_e_come",
        lambda: (None, mod._AGENTI, f"/Applications/{mod._AGENTI}.app", "prova"),
    )

    def automazione():
        mod.chiamate.append("automazione")
        return [
            {"id": "ae:com.google.Chrome", "nome": "Google Chrome", "stato": "dato", "serve": ""},
            {"id": "ae:com.apple.finder", "nome": "Finder", "stato": "dato", "serve": ""},
        ]

    def preventivi():
        mod.chiamate.append("preventivi")
        return [{"id": k, "nome": k, "stato": v, "serve": ""} for k, v in mod.stati.items()]

    def chrome_javascript():
        mod.chiamate.append("chrome")
        return [{"id": "chrome-js", "nome": "Chrome", "stato": "dato", "serve": ""}]

    def disco_completo():
        mod.chiamate.append("disco")
        return {"id": "disco", "nome": "Disco", "stato": "non dato", "serve": "", "scelta": True}

    def portachiavi():
        mod.chiamate.append("portachiavi")
        return [{"id": "portachiavi", "nome": "Portachiavi", "stato": "dato", "serve": ""}]

    monkeypatch.setattr(mod, "automazione", automazione)
    monkeypatch.setattr(mod, "preventivi", preventivi)
    monkeypatch.setattr(mod, "chrome_javascript", chrome_javascript)
    monkeypatch.setattr(mod, "disco_completo", disco_completo)
    monkeypatch.setattr(mod, "portachiavi", portachiavi)

    mod.avvio = (ADESSO - datetime.timedelta(hours=1)).timestamp()
    monkeypatch.setattr(mod, "_avvio_app", lambda app_id: mod.avvio)
    return mod


def _voci(m):
    return {v["id"]: v for g in m["gruppi"] for v in g["voci"]}


def _agenti(perm) -> str:
    ""


    return perm.ID_APP[perm._AGENTI]


def _nome_agenti(perm) -> str:
    ""
    return perm._chiave_file(perm._AGENTI)


def _file_agenti(tmp_path, perm) -> Path:
    ""
    return tmp_path / "permessi" / f"{_nome_agenti(perm)}.json"



ALTRA_APP = "altra-app"


def _scrivi_file(cartella, nome, quando, voci_per_gruppo):
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / f"{nome}.json").write_text(
        json.dumps(
            {
                "responsabile": RESPONSABILE_PRIMA,
                "quando": _iso(quando),
                "gruppi": [{"id": g, "titolo": g, "voci": voci} for g, voci in voci_per_gruppo],
            }
        ),
        encoding="utf-8",
    )





def test_serve_a_dice_per_app_che_cosa_serve(perm):
    s = perm.serve_a

    for vid in ("accessibilita", "schermo", "input", "eventi"):
        assert s(perm._ID, vid) == "no"

    assert s(perm._ID, "ae:local.sbk.secondbrain") == "si"
    for bid in ("com.google.Chrome", "com.apple.systemevents", "com.apple.finder"):
        assert s(perm._ID, f"ae:{bid}") == "no"
    assert s(perm._ID, "disco") == "scelta"
    assert s("chrome", "chrome-js") == "si"
    assert s("chrome", "chrome-js:Profile 2") == "scelta"

    assert s(perm._ID, "avvisi") == "si" and s(perm._ID, "microfono") == "si"


def test_mancano_per_app_non_conta_cio_che_a_quell_app_non_serve(perm):
    m = {
        "gruppi": [
            {
                "id": "sistema",
                "voci": [
                    {"id": "accessibilita", "stato": "manca"},
                    {"id": "schermo", "stato": "dato"},
                ],
            },
            {
                "id": "automazione",
                "voci": [{"id": "ae:local.sbk.secondbrain", "stato": "negato"}],
            },
        ]
    }
    assert [v["id"] for v in perm.mancano_per_app(m, perm._ID)] == ["ae:local.sbk.secondbrain"]

    assert [v["id"] for v in perm.mancano(m)] == ["accessibilita", "ae:local.sbk.secondbrain"]





def test_la_misura_intera_mette_l_ora_in_ogni_voce(perm, tmp_path):
    assert perm.main(["sb-permessi.py", "misura"]) == 0
    m = json.loads(_file_agenti(tmp_path, perm).read_text())
    assert all(v["quando"] == m["quando"] for v in _voci(m).values())
    assert [g["id"] for g in m["gruppi"]] == [
        "automazione",
        "sistema",
        "chrome",
        "disco",
        "portachiavi",
    ]


def test_solo_rifa_quelle_voci_e_tiene_le_altre_con_la_loro_ora(perm, tmp_path):
    prima = ADESSO - datetime.timedelta(hours=3)
    _scrivi_file(
        tmp_path / "permessi",
        _nome_agenti(perm),
        prima,
        [
            (
                "automazione",
                [{"id": "ae:com.google.Chrome", "stato": "dato", "quando": _iso(prima)}],
            ),
            (
                "sistema",
                [
                    {"id": "accessibilita", "stato": "manca", "quando": _iso(prima)},
                    {"id": "schermo", "stato": "manca", "quando": _iso(prima)},
                ],
            ),
        ],
    )
    assert perm.main(["sb-permessi.py", "misura", "--solo", "accessibilita"]) == 0
    m = json.loads(_file_agenti(tmp_path, perm).read_text())
    v = _voci(m)

    assert perm.chiamate == ["preventivi"]
    assert v["accessibilita"]["stato"] == "dato" and v["accessibilita"]["quando"] != _iso(prima)

    assert v["schermo"] == {"id": "schermo", "stato": "manca", "quando": _iso(prima)}
    assert v["ae:com.google.Chrome"]["quando"] == _iso(prima)

    assert m["quando"] == _iso(prima) and m["ultima"] == v["accessibilita"]["quando"]


def test_solo_senza_una_misura_di_prima_le_misura_tutte(perm, tmp_path):
    assert perm.main(["sb-permessi.py", "misura", "--solo", "accessibilita"]) == 0
    m = json.loads(_file_agenti(tmp_path, perm).read_text())
    assert set(perm.chiamate) == {"automazione", "preventivi", "chrome", "disco", "portachiavi"}
    assert "accessibilita" in _voci(m) and "portachiavi" in _voci(m)


def test_solo_con_una_voce_che_non_c_e_non_misura(perm, tmp_path, capsys):
    assert perm.main(["sb-permessi.py", "misura", "--solo", "boh"]) == 2
    assert perm.chiamate == []
    assert not _file_agenti(tmp_path, perm).exists()





def test_prima_e_da_riaprire_dopo_manca_dato_con_l_app_aperta_da_prima(perm, tmp_path):
    prima = ADESSO - datetime.timedelta(minutes=30)
    _scrivi_file(
        tmp_path / "permessi",
        _nome_agenti(perm),
        prima,
        [
            (
                "sistema",
                [
                    {"id": "schermo", "stato": "manca", "quando": _iso(prima)},
                    {"id": "accessibilita", "stato": "manca", "quando": _iso(prima)},
                ],
            )
        ],
    )

    assert perm.main(["sb-permessi.py", "misura", "--solo", "schermo,accessibilita"]) == 0
    v = _voci(json.loads(_file_agenti(tmp_path, perm).read_text()))
    assert v["schermo"]["prima"] == {"stato": "manca", "quando": _iso(prima)}
    assert v["schermo"]["da_riaprire"] is True
    assert v["schermo"]["ultima_manca"] == _iso(prima)
    assert v["schermo"]["dato_il"] == v["schermo"]["quando"]

    assert v["accessibilita"]["da_riaprire"] is False

    perm.main(["sb-permessi.py", "misura", "--solo", "schermo"])
    w = _voci(json.loads(_file_agenti(tmp_path, perm).read_text()))
    assert w["schermo"]["da_riaprire"] is True
    assert w["schermo"]["prima"]["stato"] == "dato"
    assert w["schermo"]["dato_il"] == v["schermo"]["dato_il"]

    perm.avvio = ADESSO.timestamp()
    perm.main(["sb-permessi.py", "misura", "--solo", "schermo"])
    z = _voci(json.loads(_file_agenti(tmp_path, perm).read_text()))
    assert z["schermo"]["da_riaprire"] is False


def test_da_riaprire_senza_l_avvio_dell_app_resta_falso(perm, tmp_path):
    prima = ADESSO - datetime.timedelta(minutes=30)
    _scrivi_file(
        tmp_path / "permessi",
        _nome_agenti(perm),
        prima,
        [("sistema", [{"id": "input", "stato": "manca", "quando": _iso(prima)}])],
    )
    perm.avvio = None
    perm.main(["sb-permessi.py", "misura", "--solo", "input"])
    v = _voci(json.loads(_file_agenti(tmp_path, perm).read_text()))
    assert v["input"]["stato"] == "dato" and v["input"]["da_riaprire"] is False





def test_solo_da_un_responsabile_che_non_e_un_app_di_owner_non_scrive(perm, tmp_path, monkeypatch):
    monkeypatch.setattr(perm, "_responsabile_e_come", lambda: (1, "Python", "/x", "sistema"))
    assert perm.main(["sb-permessi.py", "misura", "--solo", "accessibilita"]) == 0
    assert perm.main(["sb-permessi.py", "misura", "--se-serve"]) == 0
    assert not (tmp_path / "permessi").exists() or not list((tmp_path / "permessi").iterdir())





def _richiesta(tmp_path, **campi):
    (tmp_path / "permessi").mkdir(parents=True, exist_ok=True)
    (tmp_path / "permessi" / "richiesta.json").write_text(json.dumps(campi), encoding="utf-8")


def test_se_serve_con_la_misura_fresca_e_senza_richiesta_non_misura(perm, tmp_path):
    _scrivi_file(tmp_path / "permessi", _nome_agenti(perm), ADESSO, [("sistema", [])])
    assert perm.main(["sb-permessi.py", "misura", "--se-serve"]) == 0
    assert perm.chiamate == []


def test_se_serve_con_la_misura_vecchia_misura_tutto(perm, tmp_path):
    _scrivi_file(tmp_path / "permessi", _nome_agenti(perm), ADESSO, [("sistema", [])])
    vecchia = (ADESSO - datetime.timedelta(minutes=10)).timestamp()
    os.utime(_file_agenti(tmp_path, perm), (vecchia, vecchia))
    assert perm.main(["sb-permessi.py", "misura", "--se-serve", "--eta", "300"]) == 0
    assert set(perm.chiamate) == {"automazione", "preventivi", "chrome", "disco", "portachiavi"}


def test_la_richiesta_si_legge_misura_le_sue_voci_e_si_chiude(perm, tmp_path):
    prima = ADESSO - datetime.timedelta(minutes=1)
    _scrivi_file(
        tmp_path / "permessi",
        _nome_agenti(perm),
        prima,
        [("sistema", [{"id": "accessibilita", "stato": "manca", "quando": _iso(prima)}])],
    )
    _richiesta(tmp_path, app=_agenti(perm), voci=["accessibilita"], quando=_iso(ADESSO))
    assert perm.richiesta_aperta(_agenti(perm))["voci"] == ["accessibilita"]
    assert perm.richiesta_aperta(ALTRA_APP) is None
    assert perm.main(["sb-permessi.py", "misura", "--se-serve"]) == 0
    assert perm.chiamate == ["preventivi"]

    r = json.loads((tmp_path / "permessi" / "richiesta.json").read_text())["richieste"][
        _agenti(perm)
    ]
    assert r["chiusa"] and r["chiusa_da"] == _agenti(perm)
    assert perm.richiesta_aperta(_agenti(perm)) is None

    perm.chiamate.clear()
    assert perm.main(["sb-permessi.py", "misura", "--se-serve"]) == 0
    assert perm.chiamate == []


def test_la_richiesta_di_un_altra_app_resta_aperta(perm, tmp_path):
    _richiesta(tmp_path, app=ALTRA_APP, voci=[], quando=_iso(ADESSO))
    assert perm.main(["sb-permessi.py", "misura"]) == 0
    assert perm.richiesta_aperta(ALTRA_APP) is not None


def test_la_misura_intera_chiude_anche_la_richiesta_della_sua_app(perm, tmp_path):
    _richiesta(tmp_path, app=_agenti(perm), voci=[], quando=_iso(ADESSO))
    assert perm.main(["sb-permessi.py", "misura"]) == 0
    assert perm.richiesta_aperta(_agenti(perm)) is None





def test_una_richiesta_per_app(perm, tmp_path):
    ""

    perm.scrivi_richiesta(_agenti(perm), ["accessibilita"], _iso(ADESSO))
    perm.scrivi_richiesta(ALTRA_APP, [], _iso(ADESSO))
    assert perm.richiesta_aperta(_agenti(perm))["voci"] == ["accessibilita"]
    assert perm.richiesta_aperta(ALTRA_APP) is not None
    assert perm.main(["sb-permessi.py", "misura"]) == 0
    assert perm.richiesta_aperta(_agenti(perm)) is None
    assert perm.richiesta_aperta(ALTRA_APP) is not None

    _richiesta(tmp_path, app=_agenti(perm), voci=["schermo"], quando=_iso(ADESSO))
    assert perm.richiesta_aperta(_agenti(perm))["voci"] == ["schermo"]
    assert perm.richiesta_aperta(ALTRA_APP) is None
    perm.scrivi_richiesta(ALTRA_APP, [], _iso(ADESSO))
    assert perm.richiesta_aperta(_agenti(perm))["voci"] == ["schermo"]
    assert perm.richiesta_aperta(ALTRA_APP) is not None


def test_unisci_regge_un_file_di_prima_storto(perm, tmp_path):
    ""

    for gruppi in (
        {"sistema": {"voci": []}},
        [{"id": "sistema", "voci": ["accessibilita", {"id": "schermo", "stato": "manca"}]}],
        ["sistema", {"id": "automazione", "voci": "rotte"}],
    ):
        f = _file_agenti(tmp_path, perm)
        f.parent.mkdir(parents=True, exist_ok=True)
        storto = json.dumps(
            {"responsabile": RESPONSABILE_PRIMA, "quando": _iso(ADESSO), "gruppi": gruppi}
        )
        f.write_text(storto, encoding="utf-8")
        assert perm.main(["sb-permessi.py", "misura"]) == 0, gruppi
        m = json.loads(f.read_text())
        assert "accessibilita" in _voci(m) and "portachiavi" in _voci(m), gruppi

        f.write_text(storto, encoding="utf-8")
        assert perm.main(["sb-permessi.py", "misura", "--solo", "accessibilita"]) == 0, gruppi
        m = json.loads(f.read_text())
        assert _voci(m)["accessibilita"]["stato"] == "dato", gruppi





def test_i_pannelli_per_voce(perm):
    p = perm.pannello("accessibilita")
    assert (
        p["url"] == "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
    )
    assert (
        p["url_seconda"]
        == "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_Accessibility"
    )
    assert p["url_ripiego"] == "x-apple.systempreferences:com.apple.preference.security?Privacy"
    assert p["certezza"] == "da-provare" and p["piu"] is True
    assert p["chiave"] == "accessibilita"

    assert perm.pannello("eventi")["url"].endswith("?Privacy_Accessibility")
    assert perm.pannello("schermo")["url"].endswith("?Privacy_ScreenCapture")
    assert perm.pannello("input")["url"].endswith("?Privacy_ListenEvent")
    assert perm.pannello("input")["piu"] is True and perm.pannello("schermo")["piu"] is True
    a = perm.pannello("ae:com.google.Chrome")
    assert (
        a["url"].endswith("?Privacy_Automation")
        and a["chiave"] == "automazione"
        and a["piu"] is False
    )
    assert perm.pannello("microfono")["url"].endswith("?Privacy_Microphone")
    assert perm.pannello("disco")["url"].endswith("?Privacy_AllFiles")
    assert perm.pannello("avvisi")["url"] == (
        "x-apple.systempreferences:com.apple.Notifications-Settings.extension?id=local.sbk.secondbrain"
    )

    assert perm.pannello("chrome-js") is None and perm.pannello("chrome-js:Default") is None
    assert perm.pannello("portachiavi") is None and perm.pannello("portachiavi-servizi") is None

    assert {v["certezza"] for v in perm.PANNELLI.values()} == {"da-provare"}

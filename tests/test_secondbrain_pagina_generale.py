""









from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SWIFT = ROOT / "tools/secondbrain/app/Sources/SecondBrain/StoreAvvisi.swift"
CHIAVE = "lavoro_fallito|lavori|com.sbk.prova"


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location(
        "sb_app_generale", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_generale"] = mod
    spec.loader.exec_module(mod)
    return mod


def _capsula(**campi) -> dict:
    base = {
        "simbolo": "spunta",
        "salute": "ok",
        "frase": "Ultimo full run ieri alle 22:54",
        "aiuto": "",
        "run_id": "r-1",
        "azione": {"tipo": "apri_run", "arg": "r-1", "etichetta": "Vedi"},
    }
    return {**base, **campi}


def test_il_modulo_viene_dalla_copia(app):
    assert Path(app.__file__).resolve() == (ROOT / "tools/secondbrain/sb-app.py").resolve()


def test_ultimo_run_legge_la_capsula_e_le_righe_dell_esito(app):
    stato = {
        "capsula": _capsula(),
        "esito_run": {
            "righe": {
                "successo": "Finito oggi alle 03:27, dopo 4 h 33 min.",
                "manca": "",
                "da_fare": None,
            }
        },
        "avvisi": {"voci": [], "passati": []},
    }
    r = app._pagina_generale(stato)["ultimo_run"]
    assert r["titolo"] == "Ultimo full run ieri alle 22:54"
    assert r["testo"] == "Finito oggi alle 03:27, dopo 4 h 33 min."
    assert (r["salute"], r["simbolo"]) == ("ok", "spunta")

    assert r["azione"] == {
        "tipo": "apri_run",
        "arg": "r-1",
        "etichetta": app.P.GENERALE["apri_run"],
    }


def test_ultimo_run_senza_esito_apre_run_come_la_capsula_di_prima(app):
    r = app._pagina_generale({"capsula": _capsula(azione=None, run_id=None), "avvisi": {}})[
        "ultimo_run"
    ]
    assert r["testo"] == "" and r["azione"]["tipo"] == "apri_run" and r["azione"]["arg"] == ""


def test_senza_capsula_niente_riga_del_run(app):
    assert "ultimo_run" not in app._pagina_generale({"avvisi": {"voci": []}})


def test_passati_con_inizio_fine_e_se_era_nascosto(app):
    stato = {
        "avvisi": {
            "voci": [],
            "passati": [
                {
                    "id": "a",
                    "primo_visto": "2026-12-01T08:00:00+00:00",
                    "chiuso_il": "2026-12-02T09:30:00+00:00",
                    "era_nascosto": True,
                },
                {
                    "id": "b",
                    "serie": "2026-11-30T10:00:00+00:00",
                    "chiuso_il": "2026-12-01T11:00:00+00:00",
                },
                {"id": "c"},
                "storto",
            ],
        }
    }
    p = app._pagina_generale(stato)["passati"]
    assert set(p) == {"a", "b", "c"}
    assert (
        p["a"].startswith("Dal ")
        and " al " in p["a"]
        and p["a"].endswith(app.P.GENERALE["era_nascosto"])
    )
    assert "dicembre" in p["a"] and "novembre" in p["b"]
    assert app.P.GENERALE["era_nascosto"] not in p["b"]

    assert p["c"] == ""


def test_nascosti_hanno_la_data_e_gli_aperti_no(app):
    stato = {
        "avvisi": {
            "voci": [
                {"id": "n", "stato": "nascosto", "nascosto_il": "2026-12-03T09:10:00+00:00"},
                {"id": "o", "stato": "aperto"},
            ],
            "passati": [],
        }
    }
    n = app._pagina_generale(stato)["nascosti"]
    assert list(n) == ["n"] and n["n"].startswith("Nascosto il 3 dicembre")


def test_senza_avvisi_la_pagina_lo_dice(app):
    ""
    for stato in ({}, {"avvisi": None, "avvisi_errore": "OSError"}):
        out = app._pagina_generale(stato)
        assert out["muto"] == app.P.GENERALE["muto"] and "passati" not in out


def test_aggiungi_generale_aggiunge_solo_e_non_solleva(app, monkeypatch):
    stato = {
        "capsula": _capsula(),
        "avvisi": {"voci": [], "passati": []},
        "parole_app": {"avvisi": {"vedi": "Vedi"}},
    }
    app._aggiungi_generale(stato)
    assert stato["pagina_generale"]["schema"] == 1
    assert stato["parole_app"]["avvisi"] == {"vedi": "Vedi"}
    assert stato["parole_app"]["generale"] == app.P.GENERALE

    gia = {"pagina_generale": {"x": 1}, "parole_app": {"generale": {"y": "z"}}}
    app._aggiungi_generale(gia)
    assert gia == {"pagina_generale": {"x": 1}, "parole_app": {"generale": {"y": "z"}}}


    def rotta(_stato):
        raise KeyError("prova")

    monkeypatch.setattr(app, "_pagina_generale", rotta)
    s = {"capsula": _capsula()}
    app._aggiungi_generale(s)
    assert s["pagina_generale_errore"] == "KeyError" and "pagina_generale" not in s
    assert s["parole_app"]["generale"] == app.P.GENERALE


def _parole_in(lingua: str) -> dict:
    codice = "import json, sb_parole as P; print(json.dumps(P.GENERALE))"
    r = subprocess.run(
        [sys.executable, "-c", codice],
        cwd=ROOT / "tools/secondbrain",
        env={**os.environ, "SB_LINGUA": lingua},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr[-500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_le_parole_della_generale_stesse_chiavi_e_senza_divieti(app):
    it, en = _parole_in("it"), _parole_in("en")
    assert set(it) == set(en)
    for lingua, parole in (("it", it), ("en", en)):
        for k, v in parole.items():
            assert v.strip(), (lingua, k)
            assert app.problemi_di_parole(f"GENERALE[{k}]", v) == [], (lingua, k, v)

        assert {k: sorted(re.findall(r"{(\w+)}", v)) for k, v in parole.items()} == {
            k: sorted(re.findall(r"{(\w+)}", v)) for k, v in it.items()
        }





def _argomenti_dello_swift(gesto: str) -> list[str]:
    ""

    testo = SWIFT.read_text(encoding="utf-8")
    m = re.search(r'motore\.chiedi\(\["avvisi", "' + gesto + r'", id\]\)', testo)
    assert m, f"StoreAvvisi.swift non chiama avvisi {gesto} <id>"
    return ["avvisi", gesto]


@pytest.fixture()
def dati(tmp_path):
    cartella = tmp_path / "system" / "avvisi"
    cartella.mkdir(parents=True)
    voce = {
        "tipo": "lavoro_fallito",
        "oggetto": {"tipo": "lavori", "id": "com.sbk.prova"},
        "emittente": "lavori",
        "serie": "2026-12-02T22:03:00+00:00",
        "gravita": "errore",
        "primo_visto": "2026-12-03T09:00:00+00:00",
        "ultimo_visto": "2026-12-03T09:00:00+00:00",
        "stato": "aperto",
        "nascosto_il": None,
        "gravita_nascosta": None,
        "notificato_il": None,
        "chiuso_il": None,
        "nome_oggetto": "Il lavoro di prova",
    }
    (cartella / "registro.json").write_text(
        json.dumps({"schema": 1, "scritto": "2026-12-03T09:00:00+00:00", "voci": {CHIAVE: voce}}),
        encoding="utf-8",
    )
    return tmp_path


def _motore(dati: Path, *argv: str) -> dict:
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools/secondbrain/sb-motore.py"), *argv],
        cwd=ROOT,

        env={
            **{k: v for k, v in os.environ.items() if k != "SB_AVVISI_REGISTRO"},
            "SBK_DATA_ROOT": str(dati),
            "SB_LINGUA": "it",
        },
        capture_output=True,
        text=True,
        timeout=120,
    )
    righe = [x for x in r.stdout.splitlines() if x.startswith("{")]
    assert righe, (r.returncode, r.stdout[-300:], r.stderr[-800:])
    return json.loads(righe[-1])


def test_nascondi_e_mostra_con_gli_argomenti_dello_swift(app, dati):
    registro = dati / "system" / "avvisi" / "registro.json"
    assert _motore(dati, *_argomenti_dello_swift("nascondi"), CHIAVE)["ok"] is True
    vista = _motore(dati, "avvisi")
    voce = next(v for v in vista["voci"] if v["id"] == CHIAVE)
    assert voce["stato"] == "nascosto" and voce["nascosto_il"]

    assert app._pagina_generale({"avvisi": vista})["nascosti"][CHIAVE].startswith("Nascosto il ")
    assert _motore(dati, *_argomenti_dello_swift("mostra"), CHIAVE)["ok"] is True
    vista = _motore(dati, "avvisi")
    assert next(v for v in vista["voci"] if v["id"] == CHIAVE)["stato"] == "aperto"

    assert registro.is_file() and str(registro).startswith(str(dati))


def test_lo_swift_segna_notificato_dopo_la_notifica():
    testo = SWIFT.read_text(encoding="utf-8")
    assert 'motore.chiedi(["avvisi", "notificato", voce.id])' in testo

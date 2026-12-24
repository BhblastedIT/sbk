""

















from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))
sys.path.insert(0, str(ROOT / "tools"))

import sb_pagina_run as SPR  # noqa: E402
import sb_parole as P  # noqa: E402


def _ts(testo: str) -> float:
    return datetime.strptime(testo, "%Y-%m-%d %H:%M:%S").timestamp()



ADESSO = _ts("2026-12-07 15:40:00")
NOMI = {f["id"]: f["nome"] for f in P.FASI}
T = P.PAGINA_RUN


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location(
        "sb_app_barra_ora_scadenza", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_barra_ora_scadenza"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _senza_le_durate_vere_della_catena(request, monkeypatch):
    if "app" in request.fixturenames:
        mod = request.getfixturevalue("app")
        monkeypatch.setattr(mod.XPR, "durate_misurate", lambda: {})


def _av_modelli(**corrente) -> dict:
    return {
        "tipo": "stadi",
        "passi": [
            {"id": "l3_extract", "nome": "L3 Extract", "stato": "in_corso"},
            {"id": "l3_extract_rel", "nome": "L3 Extract Relationships", "stato": "da_fare"},
            {"id": "l3_decay", "nome": "L3 Decay", "stato": "da_fare"},
        ],
        "corrente": {"id": "l3_extract", "nome": "L3 Extract", **corrente},
    }


DURATE = {"L3 Extract": 250000.0, "L3 Extract Relationships": 100.0, "L3 Decay": 8.0}


def _fasi(p: dict) -> dict[str, dict]:
    return {x["fase"]: x for x in p["fasi"]}





def test_il_ritmo_tagliato_dal_tempo_dato_segna_la_fase_e_tiene_la_stima_vera(app, monkeypatch):
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: 150000.0)
    p = app.previsione(_av_modelli(da_s=12000, tempo_dato_s=126000), DURATE, ADESSO)
    f = _fasi(p)
    assert f[NOMI["estrazione"]]["alla_scadenza"] is True
    assert f[NOMI["grafo"]]["alla_scadenza"] is False

    r = p["dal_ritmo"]
    assert r["stadio"] == "l3_extract" and r["restano_s"] == 150000
    assert r["fase"] == NOMI["estrazione"] and r["nome"] == P.nome_stadio(
        "l3_extract", "L3 Extract"
    )
    assert r["fine"] == datetime.fromtimestamp(ADESSO + 150000).strftime("%Y-%m-%dT%H:%M:%S")

    assert r["poi"] == [P.nome_stadio("l3_extract_rel", "L3 Extract Relationships")]


def test_la_cifra_tipica_tagliata_dal_tempo_dato_segna_la_fase(app, monkeypatch):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    p = app.previsione(_av_modelli(da_s=12000, tempo_dato_s=126000), DURATE, ADESSO)
    assert _fasi(p)[NOMI["estrazione"]]["alla_scadenza"] is True
    assert "dal_ritmo" not in p


def test_il_ritmo_dentro_il_tempo_dato_non_segna_niente(app, monkeypatch):
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: 5000.0)
    p = app.previsione(_av_modelli(da_s=12000, tempo_dato_s=126000), DURATE, ADESSO)
    assert not any(x["alla_scadenza"] for x in p["fasi"])
    assert p["dal_ritmo"]["restano_s"] == 5000


def test_la_scadenza_della_catena_segna_la_fase_dei_modelli(app, monkeypatch):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    av = _av_modelli(da_s=12000)
    av["scadenza"] = "2026-12-08T15:40:00"
    p = app.previsione(av, {**DURATE, "L3 Extract Relationships": 127000.0}, ADESSO)
    f = _fasi(p)
    assert f[NOMI["estrazione"]]["alla_scadenza"] is True
    assert f[NOMI["grafo"]]["alla_scadenza"] is False

    assert "dal_ritmo" not in p


def test_senza_scadenza_nessuna_fase_e_segnata(app, monkeypatch):
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    p = app.previsione(_av_modelli(da_s=12000), DURATE, ADESSO)
    assert "alla_scadenza" not in p
    assert not any(x["alla_scadenza"] for x in p["fasi"])


def test_lo_stadio_senza_risposte_nell_ultima_ora_non_ha_fine(app, monkeypatch):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 5400)
    p = app.previsione(_av_modelli(da_s=12000, tempo_dato_s=126000), DURATE, ADESSO)
    r = p["dal_ritmo"]
    assert r["fermo_dal"] == datetime.fromtimestamp(ADESSO - 5400).strftime("%Y-%m-%dT%H:%M:%S")
    assert "fine" not in r and "restano_s" not in r

    assert _fasi(p)[NOMI["estrazione"]]["alla_scadenza"] is True
    assert p["rilettura_s"] == 126000 - 12000 + 108


def test_lo_stadio_fermo_senza_tempo_dato_non_ha_fine(app, monkeypatch):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 5400)
    p = app.previsione(_av_modelli(da_s=12000), DURATE, ADESSO)
    assert p["restano_s"] is None and p["fine_prevista"] is None
    assert p["frase"].startswith(("Fine non prevedibile", "End not predictable"))





def _esito_vivo() -> dict:
    fasi = [
        {"id": f, "esito": "fatto", "fine": "2026-12-07T14:00:00", "durata_s": 600}
        for f in SPR.FASI_IDS[:3]
    ]

    fasi.append({"id": "estrazione", "esito": "in_corso", "durata_s": 101})
    fasi += [{"id": f, "esito": "da_fare"} for f in SPR.FASI_IDS[4:]]
    return {"vivo": True, "fasi": fasi}


def _barra(previsione: dict) -> dict:
    return SPR.barra(
        _esito_vivo(),
        av={"tipo": "stadi", "previsione": previsione},
        stadi=[],
        durate={},
        fase_di={},
        nome_di={},
        durata=lambda s: "",
        adesso=ADESSO,
    )


def _previsione(tagliata: bool, dal_ritmo: dict | None = None) -> dict:
    p = {
        "scarico_s": 0,
        "fine_prevista": "2026-12-09T01:56:44",
        "alla_scadenza": tagliata,
        "fasi": [
            {
                "fase": NOMI[f],
                "restano_s": 120000 if f == "estrazione" else 600,
                "alla_scadenza": tagliata and f == "estrazione",
            }
            for f in SPR.FASI_IDS[3:]
        ],
    }
    if dal_ritmo:
        p["dal_ritmo"] = dal_ritmo
    return p


def test_la_fase_fermata_alla_scadenza_dice_fino_a_senza_tilde():
    ritmo = {
        "stadio": "l3_extract_rel",
        "nome": "Relazioni dai testi",
        "fase": NOMI["estrazione"],
        "restano_s": 69000,
        "fine": "2026-12-08T10:50:00",
        "poi": ["Fatti dai testi"],
    }
    tr = {x["id"]: x for x in _barra(_previsione(True, ritmo))["tratti"]}

    e = tr["estrazione"]
    assert e["sotto"] == T["tratto_si_ferma_giorno"].format(giorno="mer", ora="01:00")
    assert "~" not in e["sotto"]
    assert T["aiuto_scadenza_giorno"].format(giorno="mercoledì", ora="01:00") in e["aiuto"]
    ritmo_detto = T["aiuto_dal_ritmo_giorno"].format(
        nome="Relazioni dai testi", giorno="domani", ora="10:50"
    )
    poi = T["aiuto_poi"].format(nomi="Fatti dai testi")
    fermata = T["aiuto_scadenza_giorno"].format(giorno="mercoledì", ora="01:00")

    assert e["aiuto"].index(ritmo_detto) < e["aiuto"].index(poi) < e["aiuto"].index(fermata)

    assert e["aiuto"].startswith(
        T["aiuto_tratto"].format(nome=NOMI["estrazione"], stato=T["stato_in_corso"])
    )

    b = _barra(_previsione(True, ritmo))
    assert b["fine"] == T["fine_run_scadenza_giorno"].format(giorno="mercoledì", ora="01:56")
    assert "verso" not in b["fine"]

    assert tr["conoscenza"]["sotto"] == T["tratto_entro_giorno"].format(giorno="mer", ora="01:10")
    assert tr["grafo"]["sotto"] == T["tratto_entro_giorno"].format(giorno="mer", ora="01:30")
    assert T["aiuto_entro"] in tr["grafo"]["aiuto"]

    assert tr["scarico"]["sotto"] == "14:00"


def test_il_ritmo_oltre_la_fermata_non_dice_che_finisce():
    ""

    ritmo = {
        "stadio": "l3_extract_rel",
        "nome": "Relazioni dai testi",
        "fase": NOMI["estrazione"],
        "restano_s": 200000,
        "fine": "2026-12-09T23:13:20",
        "poi": ["Fatti dai testi"],
    }
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    assert e["id"] == "estrazione"
    assert (
        T["aiuto_dal_ritmo_oltre_giorno"].format(
            nome="Relazioni dai testi", giorno="mercoledì", ora="23:13"
        )
        in e["aiuto"]
    )
    assert T["aiuto_dal_ritmo_giorno"].split("{")[1].split("}")[1] not in e["aiuto"]
    assert T["aiuto_poi"].format(nomi="Fatti dai testi") not in e["aiuto"]


def test_lo_stadio_fermato_prima_della_fine_della_fase_non_finisce():
    ""

    ritmo = {
        "stadio": "l3_extract_rel",
        "nome": "Relazioni dai testi",
        "fase": NOMI["estrazione"],
        "restano_s": 20000,
        "fine": "2026-12-07T21:13:20",
        "fermata": "2026-12-07T18:26:00",
        "poi": ["Fatti dai testi"],
    }
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    assert T["aiuto_dal_ritmo_oltre"].format(nome="Relazioni dai testi", ora="21:13") in e["aiuto"]
    assert T["aiuto_poi"].format(nomi="Fatti dai testi") in e["aiuto"]


def test_sotto_l_ora_il_ritmo_e_quello_tenuto_finora():
    ""

    ritmo = {
        "stadio": "l3_extract_rel",
        "nome": "Relazioni dai testi",
        "fase": NOMI["estrazione"],
        "restano_s": 13245,
        "fine": "2026-12-07T21:13:20",
        "fermata": "2026-12-07T23:26:00",
        "poi": [],
        "finora": True,
    }
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    assert (
        T["aiuto_dal_ritmo_finora"].format(nome="Relazioni dai testi", ora="21:13") in e["aiuto"]
    ), e["aiuto"]
    assert T["aiuto_dal_ritmo"].format(nome="Relazioni dai testi", ora="21:13") not in e["aiuto"]

    ritmo["fermata"] = "2026-12-07T18:26:00"
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    assert (
        T["aiuto_dal_ritmo_finora_oltre"].format(nome="Relazioni dai testi", ora="21:13")
        in e["aiuto"]
    )

    del ritmo["finora"]
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    assert T["aiuto_dal_ritmo_oltre"].format(nome="Relazioni dai testi", ora="21:13") in e["aiuto"]

    ritmo.update(finora=True, fine="2026-12-08T10:50:00", fermata="2026-12-09T01:00:00")
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    detto = T["aiuto_dal_ritmo_finora_giorno"].format(
        nome="Relazioni dai testi", giorno="domani", ora="10:50"
    )
    assert detto in e["aiuto"], e["aiuto"]


def test_lo_stadio_dopo_senza_fermata_e_al_plurale():
    ""
    ritmo = {
        "stadio": "l3_extract",
        "nome": "Decisioni dai testi",
        "fase": NOMI["estrazione"],
        "restano_s": 5000,
        "fine": "2026-12-07T17:03:20",
        "poi": ["Relazioni dai testi", "Fatti dai testi"],
    }
    e = _barra(_previsione(False, ritmo))["tratti"][3]
    assert (
        T["aiuto_poi_libero_tanti"].format(nomi="Relazioni dai testi e Fatti dai testi")
        in e["aiuto"]
    )
    assert "fermata" not in e["aiuto"]
    ritmo["poi"] = ["Fatti dai testi"]
    e = _barra(_previsione(False, ritmo))["tratti"][3]
    assert T["aiuto_poi_libero"].format(nomi="Fatti dai testi") in e["aiuto"]
    e = _barra(_previsione(True, {**ritmo, "poi": ["Relazioni dai testi", "Fatti dai testi"]}))[
        "tratti"
    ][3]
    assert T["aiuto_poi_tanti"].format(nomi="Relazioni dai testi e Fatti dai testi") in e["aiuto"]


def test_senza_l_ora_della_fase_niente_fino_a_ne_entro():
    ""
    p = _previsione(True)
    p["fasi"][0]["restano_s"] = None
    tr = {x["id"]: x for x in _barra(p)["tratti"]}
    assert tr["estrazione"]["sotto"] == ""
    assert tr["conoscenza"]["sotto"] == "" and tr["grafo"]["sotto"] == ""
    assert T["aiuto_entro"] not in tr["grafo"]["aiuto"]


def test_in_pausa_niente_ore_ne_note():
    b = SPR.barra(
        _esito_vivo(),
        av={"tipo": "stadi", "previsione": _previsione(True)},
        stadi=[],
        durate={},
        fase_di={},
        nome_di={},
        durata=lambda s: "",
        adesso=ADESSO,
        in_pausa=True,
    )
    tr = {x["id"]: x for x in b["tratti"]}
    assert tr["estrazione"]["sotto"] == "" and tr["grafo"]["sotto"] == ""
    assert "La catena" not in tr["estrazione"]["aiuto"] and b["fine"] == ""


def test_lo_stadio_fermo_lo_dice_l_aiuto():
    ritmo = {
        "stadio": "l3_extract_rel",
        "nome": "Relazioni dai testi",
        "fase": NOMI["estrazione"],
        "fermo_dal": "2026-12-07T14:10:00",
        "fermata": "2026-12-08T10:00:00",
        "poi": ["Fatti dai testi"],
    }
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    assert T["aiuto_fermo"].format(nome="Relazioni dai testi", ora="14:10") in e["aiuto"]

    assert T["aiuto_poi"].format(nomi="Fatti dai testi") in e["aiuto"]
    assert "ritmo" not in e["aiuto"]


def test_senza_scadenza_la_barra_resta_una_previsione():
    ritmo = {
        "stadio": "l3_extract_rel",
        "nome": "Relazioni dai testi",
        "fase": NOMI["estrazione"],
        "restano_s": 69000,
        "fine": "2026-12-08T10:50:00",
    }
    tr = {x["id"]: x for x in _barra(_previsione(False, ritmo))["tratti"]}
    assert tr["estrazione"]["sotto"] == T["tratto_verso_giorno"].format(giorno="mer", ora="01:00")
    assert tr["grafo"]["sotto"] == T["tratto_verso_giorno"].format(giorno="mer", ora="01:30")
    assert T["aiuto_scadenza"].split("{")[0] not in tr["estrazione"]["aiuto"]
    assert T["aiuto_entro"] not in tr["grafo"]["aiuto"]

    assert "Relazioni dai testi" in tr["estrazione"]["aiuto"]
    assert "Relazioni dai testi" not in tr["conoscenza"]["aiuto"]


def test_le_parole_hanno_la_loro_gemella_inglese():
    ""
    chiavi = [
        "tratto_si_ferma",
        "tratto_si_ferma_giorno",
        "tratto_entro",
        "tratto_entro_giorno",
        "aiuto_scadenza",
        "aiuto_scadenza_giorno",
        "aiuto_dal_ritmo",
        "aiuto_dal_ritmo_giorno",
        "aiuto_dal_ritmo_oltre",
        "aiuto_dal_ritmo_oltre_giorno",
        "aiuto_dal_ritmo_finora",
        "aiuto_dal_ritmo_finora_giorno",
        "aiuto_dal_ritmo_finora_oltre",
        "aiuto_dal_ritmo_finora_oltre_giorno",
        "aiuto_poi",
        "aiuto_poi_tanti",
        "aiuto_poi_libero",
        "aiuto_poi_libero_tanti",
        "aiuto_fermo",
        "aiuto_fermo_giorno",
        "aiuto_entro",
        "fine_run_scadenza",
        "fine_run_scadenza_giorno",
    ]
    codice = (
        "import json, sys; sys.path.insert(0, 'tools/secondbrain'); import sb_parole as P; "
        f"print(json.dumps({{k: P.PAGINA_RUN[k] for k in {chiavi!r}}}))"
    )
    r = subprocess.run(
        [sys.executable, "-c", codice],
        cwd=ROOT,
        env={**os.environ, "SB_LINGUA": "en"},
        capture_output=True,
        text=True,
        check=True,
    )
    en = json.loads(r.stdout)
    for k in chiavi:
        assert "~" not in T[k] and "~" not in en[k]
        assert en[k] != T[k], k





def test_le_relazioni_contano_solo_i_pezzi(app, tmp_path, monkeypatch):
    ""

    cartella = tmp_path / "relationship-responses"
    (cartella / "email").mkdir(parents=True)
    (cartella / "_tentativi").mkdir()
    for nome in (
        "a_chunk_0.json",
        "a.json",
        "b_chunk_0.json",
        "b_chunk_1.json",
        "c_chunk_0.json",
        "c.json",
    ):
        (cartella / "email" / nome).write_text("{}")
    (cartella / "_tentativi" / "l3_extract_rel.tentativi").write_text("{}")

    vecchio = cartella / "email" / "d_chunk_0.json"
    vecchio.write_text("{}")
    os.utime(vecchio, (ADESSO - 3600, ADESSO - 3600))
    monkeypatch.setattr(app, "CACHE_PAGATA", {**app.CACHE_PAGATA, "l3_extract_rel": cartella})
    assert app._avanzamento_modelli("l3_extract_rel", ADESSO - 60)["letti"] == 4


def test_le_decisioni_contano_i_pezzi_e_i_documenti_senza_pezzi(app, tmp_path, monkeypatch):
    ""

    cartella = tmp_path / "batch-responses"
    (cartella / "_tentativi").mkdir(parents=True)
    for nome in ("a_chunk_0.json", "a_chunk_1.json", "a.json", "email_1.json"):
        (cartella / nome).write_text("{}")
    (cartella / "_tentativi" / "l3_extract.tentativi").write_text("{}")
    monkeypatch.setattr(app, "CACHE_PAGATA", {**app.CACHE_PAGATA, "l3_extract": cartella})
    assert app._avanzamento_modelli("l3_extract", ADESSO - 60)["letti"] == 3


def test_un_file_che_non_conta_resta_un_segno_di_lavoro(app, tmp_path, monkeypatch):
    ""

    cartella = tmp_path / "relationship-responses"
    (cartella / "email").mkdir(parents=True)
    pezzo = cartella / "email" / "a_chunk_0.json"
    pezzo.write_text("{}")
    os.utime(pezzo, (ADESSO, ADESSO))
    documento = cartella / "email" / "a.json"
    documento.write_text("{}")
    os.utime(documento, (ADESSO + 600, ADESSO + 600))
    monkeypatch.setattr(app, "CACHE_PAGATA", {**app.CACHE_PAGATA, "l3_extract_rel": cartella})
    a = app._avanzamento_modelli("l3_extract_rel", ADESSO - 60)
    assert a["letti"] == 1 and a["salvato_ts"] == ADESSO + 600
    os.utime(pezzo, (ADESSO - 3600, ADESSO - 3600))
    a = app._avanzamento_modelli("l3_extract_rel", ADESSO - 60)
    assert a["letti"] == 0 and a["salvato_ts"] == ADESSO + 600





def _av_tutto(corrente: dict | None) -> dict:
    dentro = {
        "tipo": "stadi",
        "passi": [
            {"id": "l3_extract", "nome": "L3 Extract", "stato": "fatto"},
            {"id": "l3_extract_rel", "nome": "L3 Extract Relationships", "stato": "in_corso"},
        ],
        "corrente": corrente,
    }
    return {
        "tipo": "giro",
        "passi": [{"id": "tutto", "nome": "tutto", "stato": "in_corso"}],
        "corrente": {"id": "tutto", "nome": "tutto"},
        "dentro": [dentro],
    }


def test_la_riga_in_alto_dice_la_fase_della_barra(app):
    ""

    riga = app._riga_avanzamento(
        _av_tutto({"id": "l3_extract_rel", "nome": "L3 Extract Relationships"})
    )
    assert riga.startswith(f"{NOMI['estrazione']}, step "), riga

    assert app._riga_avanzamento(_av_tutto(None)).startswith(("Lettura, ", "Read, "))





def _giro_vivo(dentro: dict) -> dict:
    ""
    return {
        "tipo": "giro",
        "passi": [
            {"id": "gmail", "nome": "Gmail", "stato": "fatto", "sorgente": "gmail"},
            {"id": "tutto", "nome": "tutto", "stato": "in_corso"},
        ],
        "corrente": {"id": "tutto", "nome": "tutto"},
        "dentro": [dentro],
    }


def test_nel_giro_vivo_lo_stadio_fermo_non_ha_fine(app, monkeypatch):
    ""

    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 5400)
    durate = {s.nome: 10.0 for s in app.XPR.perimetro("tutto")}
    dentro = {
        "tipo": "stadi",
        "passi": [],
        "corrente": {"id": "l3_extract_rel", "nome": "L3 Extract Relationships", "da_s": 12000},
    }
    p = app.previsione(_giro_vivo(dentro), durate, ADESSO)
    assert p["scarico_s"] == 0
    assert p["restano_s"] is None and p["fine_prevista"] is None
    assert "non riceve risposte" in p["frase"] or "no answers" in p["frase"]


def test_lo_stadio_fermo_col_tempo_dato_va_fino_al_tetto_e_non_alla_cifra_del_foglio(
    app, monkeypatch
):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 5400)
    durate = {**DURATE, "L3 Extract": 20000.0}
    p = app.previsione(_av_modelli(da_s=12000, tempo_dato_s=126000), durate, ADESSO)
    assert p["rilettura_s"] == 126000 - 12000 + 108


def test_lo_stadio_fermo_senza_tempo_dato_con_la_scadenza_va_fino_alla_scadenza(app, monkeypatch):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 5400)
    av = _av_modelli(da_s=12000)
    av["scadenza"] = datetime.fromtimestamp(ADESSO + 50000).strftime("%Y-%m-%dT%H:%M:%S")
    p = app.previsione(av, DURATE, ADESSO)
    assert p["rilettura_s"] == 50000 and p["alla_scadenza"] is True
    assert _fasi(p)[NOMI["estrazione"]]["alla_scadenza"] is True


def test_la_frase_del_fermo_dice_il_giorno_se_non_e_oggi(app, monkeypatch):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 86400)
    p = app.previsione(_av_modelli(da_s=100000), DURATE, ADESSO)
    assert p["frase"].endswith(("ieri.", "yesterday.")), p["frase"]

    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 5400)
    p = app.previsione(_av_modelli(da_s=100000), DURATE, ADESSO)
    assert p["frase"].endswith(("14:10.",)), p["frase"]


def test_da_fermo_alla_fine_della_fase_non_parte_niente_dopo():
    ""
    ritmo = {
        "stadio": "l3_extract_rel",
        "nome": "Relazioni dai testi",
        "fase": NOMI["estrazione"],
        "fermo_dal": "2026-12-07T14:10:00",
        "fermata": "2026-12-09T01:00:00",
        "poi": ["Fatti dai testi"],
    }
    e = _barra(_previsione(True, ritmo))["tratti"][3]
    assert T["aiuto_fermo"].format(nome="Relazioni dai testi", ora="14:10") in e["aiuto"]
    assert "Fatti dai testi" not in e["aiuto"]


def test_un_file_salvato_nell_ultima_ora_non_e_un_fermo(app, tmp_path, monkeypatch):
    ""
    adesso = time.time()
    monkeypatch.setattr(app, "_file_stima", lambda: tmp_path / "non-c-e.json")
    monkeypatch.setattr(
        app, "_tempi_delle_risposte", lambda stadio, da: ([adesso - 5000], adesso - 60)
    )
    corrente = {"id": "l3_extract_rel", "da_s": 6000, "avanzamento": {"letti": 1}}
    assert app._fermo_dal("l3_extract_rel", corrente) is None


def test_resto_e_fermo_leggono_la_cartella_una_volta(app, tmp_path, monkeypatch):
    ""
    adesso = time.time()
    letture = []

    def tempi(stadio, da):
        letture.append(stadio)
        return [adesso - 5000], 0.0

    monkeypatch.setattr(app, "_file_stima", lambda: tmp_path / "non-c-e.json")
    monkeypatch.setattr(app, "_tempi_delle_risposte", tempi)
    corrente = {"id": "l3_extract_rel", "da_s": 6000, "avanzamento": {"letti": 1}}
    assert app._resto_dal_passo("l3_extract_rel", corrente) is None
    assert app._fermo_dal("l3_extract_rel", corrente) == pytest.approx(adesso - 5000)
    assert len(letture) == 1


def test_un_file_che_non_conta_e_nessuna_risposta_nell_ultima_ora_non_fa_cadere_lo_stato(
    app, tmp_path, monkeypatch
):
    ""

    adesso = time.time()
    quando = datetime.fromtimestamp(adesso - 20000).astimezone().isoformat()
    f = tmp_path / "stima.json"
    f.write_text(
        json.dumps(
            {"stadi": [{"id": "l3_extract_rel", "richieste": 9000, "conto": {"quando": quando}}]}
        )
    )
    monkeypatch.setattr(app, "_file_stima", lambda: f)
    tempi = [adesso - 9000 + i for i in range(200)]
    monkeypatch.setattr(app, "_tempi_delle_risposte", lambda stadio, da: (tempi, adesso - 30))
    corrente = {"id": "l3_extract_rel", "da_s": 10000, "avanzamento": {"letti": 200}}
    assert app._resto_dal_passo("l3_extract_rel", corrente) is None
    assert app._fermo_dal("l3_extract_rel", corrente) is None


def test_lo_stadio_fermo_ultimo_con_la_scadenza_dice_fino_a(app, monkeypatch):
    ""
    monkeypatch.setattr(app, "_resto_dal_passo", lambda stadio, corrente: None)
    monkeypatch.setattr(app, "_fermo_dal", lambda stadio, corrente: ADESSO - 5400)
    av = {
        "tipo": "stadi",
        "passi": [{"id": "l3_extract", "nome": "L3 Extract", "stato": "in_corso"}],
        "corrente": {"id": "l3_extract", "nome": "L3 Extract", "da_s": 12000},
        "scadenza": datetime.fromtimestamp(ADESSO + 50000).strftime("%Y-%m-%dT%H:%M:%S"),
    }
    p = app.previsione(av, DURATE, ADESSO)
    assert p["alla_scadenza"] is True and _fasi(p)[NOMI["estrazione"]]["alla_scadenza"] is True


def test_le_parole_sono_quelle_della_revisione():
    ""
    assert T["aiuto_scadenza"] == (
        "La catena ferma gli stadi coi modelli alle {ora}, i testi rimasti vanno al run dopo."
    )
    assert T["aiuto_entro"] == "È l'ora al più tardi, gli stadi coi modelli possono finire prima."
    assert T["fine_run_scadenza"] == "finisce entro le {ora}, i testi rimasti vanno al run dopo"
    assert "testi coi modelli" not in " ".join(
        T[k] for k in ("aiuto_scadenza_giorno", "fine_run_scadenza_giorno", "aiuto_entro")
    )


def test_la_guardia_della_finestra_vuota_regge_da_sola(app, tmp_path, monkeypatch):
    ""
    adesso = time.time()
    quando = datetime.fromtimestamp(adesso - 20000).astimezone().isoformat()
    f = tmp_path / "stima.json"
    f.write_text(
        json.dumps(
            {"stadi": [{"id": "l3_extract_rel", "richieste": 9000, "conto": {"quando": quando}}]}
        )
    )
    monkeypatch.setattr(app, "_file_stima", lambda: f)
    tempi = [adesso - 9000 + i for i in range(200)]
    monkeypatch.setattr(app, "_tempi_delle_risposte", lambda stadio, da: (tempi, adesso - 30))
    corrente = {"id": "l3_extract_rel", "da_s": 10000, "avanzamento": {"letti": 200}}
    assert app._ritmo_letto("l3_extract_rel", corrente, adesso) == {}


def test_un_errore_nel_ritmo_non_fa_cadere_lo_stato_e_si_dice(app, monkeypatch, capsys):
    ""

    def rotta(stadio, corrente, adesso):
        raise ZeroDivisionError("prova")

    monkeypatch.setattr(app, "_ritmo_letto", rotta)
    corrente = {"id": "l3_extract_rel", "da_s": 10000, "avanzamento": {"letti": 200}}
    assert app._resto_dal_passo("l3_extract_rel", corrente) is None
    assert "ritmo di l3_extract_rel non calcolato: ZeroDivisionError" in capsys.readouterr().err

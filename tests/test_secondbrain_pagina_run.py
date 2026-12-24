""








from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))

import sb_pagina_run as SPR  # noqa: E402
import sb_parole as P  # noqa: E402


def durata(s):
    return "" if s is None else f"{int(s) // 60} min"


def esito(stato="finito", **altro):
    fasi = [
        {
            "id": f,
            "inizio": "2026-12-02T23:00:00",
            "fine": "2026-12-03T01:58:00",
            "durata_s": 600,
            "esito": "fatto",
        }
        for f in SPR.FASI_IDS
    ]
    e = {
        "run_id": "r1",
        "tipo": "full_run",
        "esito": stato,
        "salute": "ok",
        "simbolo": "spunta",
        "inizio": "2026-12-02T22:54:00",
        "fine": "2026-12-03T03:27:00",
        "fasi": fasi,
        "fonti": {"chiuse": 21, "totale": 21},
        "stadi": {"chiusi": 41, "totale": 41},
        "non_chiusi": [],
        "righe": {"successo": "S", "manca": "M", "da_fare": "", "titolo": "T"},
        "nome": "Full run",
        "azione": None,
        "niente_da_fare": True,
        "perche_niente": "",
        "vivo": stato == "in_corso",
    }
    e.update(altro)
    return e


def test_il_modulo_e_quello_della_copia():
    print(SPR.__file__)
    assert Path(SPR.__file__).resolve().is_relative_to(ROOT)





def test_tutto_chiuso_una_riga_sola_e_niente_da_fare():
    t = SPR.testa(esito())
    assert [r["etichetta"] for r in t["righe"]] == [P.PAGINA_RUN["riga_fatto"]]
    assert t["niente"] == P.ESITO_RUN["da_fare_niente"]
    assert t["destra"].endswith("22:54")


def test_una_fonte_non_chiusa_fatto_fermo_e_prossimo_run_con_l_azione():
    azione = {"tipo": "riprendi", "arg": "", "etichetta": "Riprendi"}
    e = esito(
        "incompleto",
        fonti={"chiuse": 20, "totale": 21},
        righe={
            "successo": "S",
            "manca": "Drive non ha chiuso",
            "da_fare": "Rifà Drive",
            "titolo": "T",
        },
        azione=azione,
        niente_da_fare=False,
    )
    t = SPR.testa(e)
    assert [(r["segno"], r["etichetta"]) for r in t["righe"]] == [
        ("ok", P.PAGINA_RUN["riga_fatto"]),

        ("attenzione", P.PAGINA_RUN["riga_non_chiuso"]),
        ("vuoto", P.PAGINA_RUN["riga_prossimo"]),
    ]
    assert "20" in t["righe"][0]["testo"] and "21" in t["righe"][0]["testo"]
    assert t["azione"] == azione and t["niente"] == ""


def test_il_rosso_solo_per_uno_stadio_morto():
    t = SPR.testa(
        esito(
            "fallito",
            niente_da_fare=False,
            righe={"successo": "S", "manca": "M", "da_fare": "D", "titolo": "T"},
        )
    )
    assert t["righe"][1]["segno"] == "errore"
    t = SPR.testa(esito("incompleto", niente_da_fare=False))
    assert t["righe"][1]["segno"] == "attenzione"


def test_senza_esito_niente_testa():
    assert SPR.testa(None) is None





def _barra(e, av=None, stadi=()):
    return SPR.barra(
        e, av=av, stadi=list(stadi), durate={}, fase_di={}, nome_di={}, durata=durata, adesso=0
    )


def test_sette_tratti_sempre_anche_senza_run():
    b = _barra(None)
    assert [x["id"] for x in b["tratti"]] == list(SPR.FASI_IDS)
    assert all(x["peso"] > 0 and x["stato"] == "da_fare" for x in b["tratti"])


def test_un_tratto_non_chiuso_dice_non_chiuso_e_il_fatto_l_ora():
    e = esito("incompleto")
    e["fasi"][0].update(esito="non_chiuso")
    b = _barra(e)
    assert b["tratti"][0]["sotto"] == P.PAGINA_RUN["tratto_non_chiuso"]


    assert b["tratti"][1]["sotto"] == "3 dic 01:58"
    from datetime import datetime

    oggi = SPR.barra(
        e,
        av=None,
        stadi=[],
        durate={},
        fase_di={},
        nome_di={},
        durata=durata,
        adesso=datetime(2026, 12, 3, 9, 0).timestamp(),
    )
    assert oggi["tratti"][1]["sotto"] == "01:58"
    assert not b["vivo"] and b["testa"] == ""


def test_il_run_vivo_dice_step_i_di_n_con_le_fonti_e_la_fine():
    e = esito("in_corso")
    for f in e["fasi"]:
        f.update(esito="da_fare", fine=None, durata_s=None)
    e["fasi"][0]["esito"] = "in_corso"
    av = {
        "tipo": "giro",
        "corrente": {"id": "gdrive"},
        "passi": [
            {"id": "gdrive", "nome": "Drive", "stato": "in_corso", "sorgente": "gdrive"},
            {"id": "email", "nome": "Email", "stato": "fatto", "sorgente": "email"},
            {"id": "ingest", "nome": "Rilettura", "stato": "da_fare"},
        ],
        "previsione": {"scarico_s": 3600, "fine_prevista": "2026-12-03T03:45:00", "fasi": []},
    }
    stadi = [{"id": "l0_download", "posizione": "Step 1 of 43 · Download"}]
    b = _barra(e, av, stadi)
    assert b["vivo"] and b["adesso"] == 0
    assert b["testa"].startswith("Step 1 of 43 · Download · ")
    assert "1" in b["testa"].split(" · ")[-1] and "2" in b["testa"].split(" · ")[-1]
    assert b["fine"].endswith("03:45")
    assert b["tratti"][0]["sotto"].startswith("~")


def test_durante_la_rilettura_la_posizione_e_quella_dello_stadio():
    av = {
        "tipo": "giro",
        "corrente": {"id": "ingest"},
        "passi": [{"id": "ingest", "nome": "Rilettura", "stato": "in_corso"}],
        "dentro": [{"corrente": {"id": "l3_extract"}}],
    }
    stadi = [{"id": "l3_extract", "posizione": "Step 13 of 43 · Extraction from texts"}]
    assert SPR.posizione_viva(av, stadi) == "Step 13 of 43 · Extraction from texts"


def test_larghezze_niente_parole_full_run_steps_nello_swift():
    ""
    testo = (ROOT / "tools/secondbrain/app/Sources/SecondBrain/PaginaRun.swift").read_text()
    codice = "\n".join(r for r in testo.splitlines() if not r.lstrip().startswith("//"))
    assert "full run steps" not in codice and "re-read steps" not in codice





def test_la_corsia_che_decide_sta_in_cima_e_ha_la_fine():
    av = {
        "passi": [
            {"id": "a", "nome": "Corta", "stato": "in_corso"},
            {"id": "b", "nome": "Lunga", "stato": "in_corso"},
            {"id": "c", "nome": "Altra", "stato": "da_fare"},
        ],
        "corsie": [
            {"nome": "uno", "passi": ["a"], "fatti": 0, "totale": 1, "corrente": "a"},
            {"nome": "due", "passi": ["b", "c"], "fatti": 0, "totale": 2, "corrente": "b"},
        ],
    }
    c = SPR.corsie(av, {"l0:a": 600, "l0:b": 3600, "l0:c": 3600}, adesso=0)
    assert c["voci"][0]["decide"] and c["voci"][0]["id"] == "due"
    assert c["voci"][0]["nome"] == P.PAGINA_RUN["corsia_piu"].format(perno="Lunga", n=1)
    assert c["voci"][1]["adesso"] == ""
    assert c["fine"] and c["insieme"] == P.PAGINA_RUN["corsie_insieme"].format(n=2)


def test_i_campi_di_k1_valgono_quando_ci_sono():
    av = {
        "passi": [{"id": "a", "nome": "A", "stato": "in_corso"}],
        "corsie": [
            {
                "nome": "uno",
                "passi": ["a"],
                "fatti": 0,
                "totale": 1,
                "corrente": "a",
                "nome_vista": "Posta",
                "frazione": 0.4,
                "fine_stimata": "2026-12-03T01:58:00",
                "decide": True,
            }
        ],
    }
    v = SPR.corsie(av, {}, adesso=0)["voci"][0]
    assert (
        v["nome"] == "Posta"
        and v["frazione"] == 0.4
        and v["fine"].endswith("01:58")
        and v["decide"]
    )


def test_senza_corsie_niente():
    assert SPR.corsie(None, {}) is None
    assert SPR.corsie({"passi": []}, {}) is None





def test_niente_di_nuovo_e_i_file_cambiati():
    c = SPR.coda_del_passo(
        {"lavoro": {"unita": "file", "fatti": 0, "davanti": 9, "da_riprendere": 0}}
    )
    assert c == {
        "testo": P.PAGINA_RUN["niente_di_nuovo"],
        "niente": True,
        "aiuto": P.PAGINA_RUN["niente_di_nuovo_aiuto"],
    }
    c = SPR.coda_del_passo(
        {"lavoro": {"unita": "file", "fatti": 12, "davanti": 1982, "da_riprendere": 0}}
    )
    assert not c["niente"] and "12" in c["testo"] and SPR.cifra(1982) in c["testo"]
    assert SPR.coda_del_passo({"id": "x"}) is None


def test_le_parti_al_prossimo_run():
    c = SPR.coda_del_passo(
        {"sorgente": "gdrive", "da_riprendere": ["una"], "ripresi": ["due", "tre"]}
    )
    assert P.RIPRESE["gdrive"][0] in c["testo"] and P.RIPRESE["gdrive"][1] in c["testo"]


def test_le_code_della_rilettura_dentro_il_giro():
    av = {
        "passi": [],
        "dentro": [{"passi": [{"id": "l3_index", "lavoro": {"unita": "pezzo", "fatti": 0}}]}],
    }
    assert SPR.code_dei_passi(av)["l3_index"]["niente"]





def test_fermo_per_un_altro_e_senza_una_fonte():
    stadi = [
        {"id": i, "nome": i.upper(), "posizione": f"Step {n}"}
        for n, i in enumerate(["a", "b", "m"], 1)
    ]
    e = esito(
        "fallito",
        non_chiusi=[
            {"passo": "a", "tipo": "rilettura", "fonte": None},
            {"passo": "gdrive", "tipo": "fonte", "fonte": "gdrive"},
        ],
    )
    out = SPR.stadi_della_pipeline(
        stadi, e, dipendenti=lambda s: ["b"], coi_modelli={"m"}, nome_fonte=lambda f: "Drive"
    )
    assert out["b"]["fermo_per"] == P.ESITO_RUN["fermo_per"].format(step="A")
    assert "fermo_per" not in out["a"]


    assert "senza_fonte" not in out["m"]
    stadi[2]["senza_fonte"] = "gdrive"
    out = SPR.stadi_della_pipeline(
        stadi, e, dipendenti=lambda s: ["b"], coi_modelli={"m"}, nome_fonte=lambda f: "Drive"
    )
    assert out["m"]["senza_fonte"] == P.ESITO_RUN["senza_fonte"].format(fonte="Drive")
    assert out["a"]["posizione"] == "Step 1"


def test_i_campi_di_k3_sullo_stadio_vincono():
    stadi = [{"id": "x", "nome": "X", "fermo_per": "y"}, {"id": "y", "nome": "Y"}]
    out = SPR.stadi_della_pipeline(stadi, None, dipendenti=None, coi_modelli=set(), nome_fonte=str)
    assert out["x"]["fermo_per"] == P.ESITO_RUN["fermo_per"].format(step="Y")


def test_i_pulsanti_seguono_la_voce_non_il_menu_intero():
    azioni = {
        "possibile": False,
        "perche": "Gira uno scarico da un terminale.",
        "menu": [
            {"id": "full", "tipo": "full", "possibile": True},
            {"id": "l0", "tipo": "l0"},
        ],
    }
    p = SPR.pulsanti(azioni)
    assert p["full"]["possibile"] is True
    assert p["l0"] == {"possibile": False, "perche": "Gira uno scarico da un terminale."}





STIMA = {
    "fasi": [
        {
            "id": f["id"],
            "nome": f["nome"],
            "etichetta": f["etichetta"],
            "s": None if f["id"] == "grafo" else 600,
            "misure_min": 2 if f["id"] == "conoscenza" else 5,
            "senza_misura": 1 if f["id"] == "grafo" else 0,
        }
        for f in P.FASI
    ],
    "step": [{"id": "l0_download", "fase": "scarico", "s": 600, "misure": 4}],
    "modelli": {"documenti": 1240},
    "totale_s": 3600,
    "almeno": True,
    "fine": "08:55",
    "fuori": [{"id": "l3_extract", "motivo": "arretrato", "documenti": 171248}],
    "abbonamento_libero": True,
}


def _foglio(stima, azioni=None, doppia=True):
    return SPR.foglio(
        stima,
        azioni=azioni,
        fonti_a_mano=["WhatsApp", "LinkedIn"],
        doppia_conferma=doppia,
        durata=durata,
        nome_stadio=lambda s: s,
    )


def test_il_foglio_dice_almeno_l_ora_e_sette_righe():
    f = _foglio(STIMA)
    assert f["cifra"] == P.PAGINA_RUN["foglio_almeno"].format(durata="60 min")
    assert f["fine"] == P.PAGINA_RUN["foglio_fine"].format(ora="08:55")
    assert len(f["righe"]) == 7 and len(f["tratti"]) == 7
    grafo = f["righe"][6]
    assert (
        grafo["durata"] == P.PAGINA_RUN["foglio_mai"]
        and grafo["nota"] == P.PAGINA_RUN["foglio_piu_mai_1"]
    )
    assert f["righe"][4]["poche"] and f["righe"][4]["misure"] == P.PAGINA_RUN[
        "foglio_misure_n"
    ].format(n=2)
    assert f["righe"][3]["sotto"].startswith(
        P.PAGINA_RUN["foglio_documenti"].format(n=SPR.cifra(1240))
    )
    assert f["fuori"][0] == P.PAGINA_RUN["foglio_arretrato"].format(n=SPR.cifra(171248))
    assert "WhatsApp" in f["fuori"][-1]


def test_il_foglio_senza_stima_c_e_e_lo_dice():
    f = _foglio(None)
    assert f["cifra"] == "" and f["nessuna_stima"] and f["righe"] == []


def test_la_voce_run_parte_col_run_unico_e_la_seconda_conferma_segue_la_soglia():
    assert _foglio(STIMA)["tipo"] == "full"
    assert _foglio(STIMA, {"principale": "run", "menu": []})["tipo"] == "run"
    assert _foglio(STIMA, doppia=False)["doppia_conferma"] is False
    assert _foglio(STIMA)["doppia_conferma"] is True


def test_senza_abbonamento_libero_lo_dice():
    f = _foglio({**STIMA, "abbonamento_libero": False})
    assert f["senza_abbonamento"] and P.PAGINA_RUN["foglio_senza_modelli"] in f["cifra"]


def test_nello_swift_il_pulsante_d_avvio_non_risponde_a_invio():
    testo = (ROOT / "tools/secondbrain/app/Sources/SecondBrain/TestaEsito.swift").read_text()
    foglio = testo[testo.index("struct FoglioRunUnico") :]
    assert ".keyboardShortcut(.defaultAction)" not in foglio





def test_le_parole_nelle_due_lingue_senza_due_punti_ne_trattini_lunghi():
    codice = (
        "import json, sb_parole as P; print(json.dumps({'r': P.PAGINA_RUN, 'c': P.CONTI_NOMI, "
        "'u': P.UNITA_LAVORO, 'p': P.RIPRESE}))"
    )
    lingue = {}
    for lingua in ("it", "en"):
        env = {**os.environ, "SB_LINGUA": lingua}
        r = subprocess.run(
            [sys.executable, "-c", codice],
            capture_output=True,
            text=True,
            env=env,
            cwd=ROOT / "tools" / "secondbrain",
            check=True,
        )
        lingue[lingua] = json.loads(r.stdout)
    it, en = lingue["it"], lingue["en"]
    for k in ("r", "c", "u", "p"):
        assert set(it[k]) == set(en[k]), k
    assert it["r"]["riga_fatto"] == "Fatto" and en["r"]["riga_fatto"] == "Done"
    for testo in [*it["r"].values(), *en["r"].values()]:
        assert ": " not in testo and "—" not in testo, testo
    assert set(it["c"]) >= {
        "stadi",
        "fasi",
        "passi_scarico",
        "fonti_scarico",
        "fonti_a_mano",
        "per_fase",
    }


def test_la_coda_in_inglese():
    codice = (
        "import json, sb_pagina_run as S; print(json.dumps(["
        "S.coda_del_passo({'lavoro': {'unita': 'file', 'fatti': 12, 'davanti': 1982}}),"
        "S.coda_del_passo({'sorgente': 'gdrive', 'da_riprendere': ['x']}),"
        "S.coda_del_passo({'lavoro': {'unita': 'file', 'fatti': 0, 'da_riprendere': 0}})]))"
    )
    env = {**os.environ, "SB_LINGUA": "en"}
    r = subprocess.run(
        [sys.executable, "-c", codice],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT / "tools" / "secondbrain",
        check=True,
    )
    a, b, c = json.loads(r.stdout)
    assert a["testo"] == "12 of 1,982 files changed"
    assert b["testo"] == "1 shared folder for the next run"
    assert c["testo"] == "nothing new"





@pytest.fixture()
def app(tmp_path, monkeypatch):
    ""

    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "sb_app_pagina_run", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_pagina_run"] = mod
    spec.loader.exec_module(mod)
    system = tmp_path / "system"
    system.mkdir()
    monkeypatch.setattr(mod, "SYSTEM", system)

    monkeypatch.setattr(mod, "DISCO_STORIA", system / "secondbrain-disco.jsonl")
    monkeypatch.setattr(mod, "RUNS", system / "secondbrain-app-runs.jsonl")
    monkeypatch.setattr(mod, "LOCK_RUN", system / "secondbrain-run.lock")
    monkeypatch.setattr(mod, "LOCKS_PIPELINE", ())
    monkeypatch.setattr(mod, "_processi_pipeline", lambda: [])
    import sb_avvisi

    monkeypatch.setattr(sb_avvisi.REGISTRO, "_percorso", system / "avvisi" / "registro.json")
    return mod


def test_lo_stato_porta_pagina_run(app):
    stato = app.cmd_stato()
    p = stato["pagina_run"]
    assert p["schema"] == SPR.SCHEMA
    assert [x["id"] for x in p["barra"]["tratti"]] == list(SPR.FASI_IDS)
    assert set(p["stadi"]) == {s["id"] for s in stato["stadi"]}
    assert p["sottotitolo_pipeline"] == stato["pipeline"]["sottotitolo"]
    assert p["foglio"]["avvia"]


def test_la_stima_del_run_si_legge_dal_file_della_stima(app):
    (app.SYSTEM / "secondbrain-app-stima.json").write_text(json.dumps({"run": STIMA}))
    assert app._stima_del_run() == STIMA
    (app.SYSTEM / "secondbrain-app-stima.json").write_text("rotto")
    assert app._stima_del_run() is None


def test_un_guasto_della_pagina_non_fa_cadere_lo_stato(app, monkeypatch):
    def rotto(*a, **k):
        raise RuntimeError("prova")

    monkeypatch.setattr(SPR, "pagina_run", rotto)
    stato = app.cmd_stato()
    assert "pagina_run" not in stato and stato["pagina_run_errore"] == "RuntimeError"
    assert stato["stadi"]

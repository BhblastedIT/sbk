""







from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))

import sb_esito_run as E  # noqa: E402

PIANO = {"gdrive": "gdrive", "slack-dm": "slack", "slack-canali": "slack", "calendar": "calendar"}
FASE_DI = {"l1_a": "lettura", "l2_merge": "unione", "l2_b": "conoscenza", "l3_c": "grafo"}


TESTI = {
    k: k
    for k in [
        "successo_in_corso",
        "successo_finito",
        "successo_incompleto_1",
        "successo_incompleto_n",
        "successo_scarico",
        "successo_fermato",
        "successo_interrotto",
        "successo_non_finito",
        "successo_fallito",
        "manca_niente",
        "manca_niente_fonti",
        "manca_una",
        "manca_lettura",
        "manca_tante",
        "manca_continua",
        "manca_fallito",
        "manca_scarico",
        "riprende_dopo",
        "da_fare_niente",
        "da_fare_prossimo",
        "discorda",
        "capsula_fallito",
        "titolo_in_corso",
        "titolo_finito",
        "titolo_scarico",
        "titolo_incompleto",
        "titolo_fermato",
        "titolo_interrotto",
        "titolo_non_finito",
        "titolo_fallito",
    ]
}
TESTI.update(
    {
        k: k
        for k in [
            "durante_scarico",
            "durante_copia",
            "durante_rilettura",
            "rileggi",
            "run_full",
            "nome_full_run",
            "nome_scarico",
            "nome_copia",
            "nome_rilettura",
            "e",
        ]
    }
)
TESTI.update(
    {
        "e_altri": "+{n}",
        "capsula_fallito": "capsula_fallito {stadio}",
        "titolo_fallito": "titolo_fallito {nome} {stadio}",
        "manca_una": "manca_una {nome} {n} {causa}",
        "manca_tante": "manca_tante {elenco}",
        "riprende_dopo": "riprende_dopo {cosa}",
    }
)
CAPSULA = {
    "full_run": "FR {quando}",
    "scarico": "SC {quando}",
    "senza_rilettura": "senza",
    "incompleto": "inc",
    "non_finito": "nf",
    "interrotto": "int",
    "fermato": "ferm",
    "in_corso": "corso",
}


def _passo(pid, stato="fatto", ora="2026-12-03T01:00:00", tentativi=1, **altro):
    return {
        "id": pid,
        "stato": stato,
        "ora": ora,
        "tentativi": tentativi,
        "durata_s": 10.0,
        **altro,
    }


def _letto(**cambi):
    passi = {
        "gdrive": _passo("gdrive", ora="2026-12-03T01:58:07", tentativi=2),
        "slack-dm": _passo("slack-dm", ora="2026-12-03T00:10:00"),
        "slack-canali": _passo("slack-canali", ora="2026-12-03T00:20:00"),
        "calendar": _passo("calendar", ora="2026-12-02T23:00:00"),
        "backup-kb": _passo("backup-kb", ora="2026-12-03T01:59:09"),
        "ingest": _passo("ingest", ora="2026-12-03T03:27:32", durata_totale_s=5302.0),
    }
    for k, v in cambi.items():
        passi[k] = {**passi[k], **v}
    return {"passi": list(passi.values())}


def _giro(**cambi):
    g = {
        "cartella": "/finto/2026-12-02-app-full-run-225442",
        "inizio": "2026-12-02T22:54:42",
        "fine": "2026-12-03T03:27:32",
        "fine_intera": "2026-12-03T03:27:32",
        "tipo": "full_run",
        "finale": "ingest",
        "esito": "finito",
        "vivo": False,
        "fermato": False,
        "non_chiusi_lista": [],
        "poi_ingest": True,
    }
    g.update(cambi)
    return g


def _stadi(**stati):
    base = {"l1_a": "fatto", "l2_merge": "fatto", "l2_b": "fatto", "l3_c": "fatto"}
    base.update(stati)
    ore = {"l1_a": "01:59:10", "l2_merge": "02:30:34", "l2_b": "02:35:00", "l3_c": "02:51:20"}
    return {
        "passi": [
            {"id": k, "stato": v, "inizio": ore[k], "durata_s": 60.0} for k, v in base.items()
        ]
    }


RUN_APP = {
    "run_id": "20261202-225442-full-run",
    "cartella": "/finto/2026-12-02-app-full-run-225442",
    "inizio": "2026-12-02T22:54:42",
    "esito": "ok",
    "vivo": False,
}


def _diagnosi(passo):
    return {"id": "drive-tetto-di-tempo", "chi": "app"} if passo == "gdrive" else None


def _fatti(giro=None, letto=None, runs=(RUN_APP,), stadi=None, critici=None, rilettura=None):
    return E.fatti(
        giro or _giro(),
        letto or _letto(),
        list(runs),
        PIANO,
        _stadi() if stadi is None else stadi,
        _diagnosi,
        critici,
        FASE_DI,
        rilettura,
    )


def _parole(fatti, ripresa=None, occupato=None, voce=None):
    return E.parole(
        fatti,
        ripresa,
        occupato,
        lambda f: f"F:{f}",
        lambda s: f"S:{s}",
        quando=lambda ts: f"q({ts})",
        durata=lambda s: f"d({s})",
        voce=voce,
        testi=TESTI,
        capsula_testi=CAPSULA,
    )


RIPRESA = {
    "possibile": True,
    "frase": "riprende",
    "azione": {"tipo": "riprendi", "arg": "/finto", "etichetta": "R"},
}





def test_il_run_del_02_12_e_finito_legato_per_cartella_con_le_sette_fasi():
    f = _fatti()
    assert (f["esito"], f["salute"], f["simbolo"]) == ("finito", "ok", "spunta")
    assert (f["run_id"], f["origine"]) == ("20261202-225442-full-run", "app")
    assert f["fonti"] == {"chiuse": 3, "totale": 3}
    assert f["stadi"] == {"chiusi": 4, "totale": 4}
    assert [x["id"] for x in f["fasi"]] == list(E.FASI)

    assert f["fasi"][0]["fine"] == "2026-12-03T01:58:07"
    assert f["copia"]["fine"] == "2026-12-03T01:59:09"
    assert f["durata_s"] == 16370

    assert next(x for x in f["fasi"] if x["id"] == "estrazione")["esito"] == "saltato"


def test_i_fatti_vanno_in_cache_e_non_portano_frasi():
    f = _fatti(letto=_letto(gdrive={"stato": "fallito"}))
    json.dumps(f)
    assert not {"righe", "nomi", "azione", "capsula"} & set(f)


def test_una_fonte_non_chiusa_fa_incompleto_con_la_causa_del_catalogo():
    f = _fatti(letto=_letto(gdrive={"stato": "fallito"}), giro=_giro(non_chiusi_lista=["gdrive"]))
    assert f["esito"] == "incompleto"
    assert f["fonti"] == {"chiuse": 2, "totale": 3}
    (n,) = f["non_chiusi"]
    assert (n["passo"], n["fonte"], n["tipo"], n["linea"]) == (
        "gdrive",
        "gdrive",
        "fonte",
        "avanti",
    )
    assert (n["causa_id"], n["chi"], n["tentativi"]) == ("drive-tetto-di-tempo", "app", 2)
    assert f["fasi"][0]["esito"] == "non_chiuso"


def test_il_verde_falso_una_lettura_non_chiusa_e_incompleto_mai_finito():
    ""
    f = _fatti(letto=_letto(ingest={"fonti_non_chiuse": ["gdrive"]}))
    assert f["esito"] == "incompleto"
    assert [(n["tipo"], n["fonte"]) for n in f["non_chiusi"]] == [("lettura", "gdrive")]

    g = _fatti(rilettura={"fonti_non_chiuse": ["slack"], "continua": ["l2_b"]})
    assert g["esito"] == "incompleto" and g["continua"] == ["l2_b"]


def test_il_verde_falso_dalla_riga_fine_fonti_e_step_al_giro_dopo():
    ""


    f = _fatti(giro=_giro(fonti_al_giro_dopo=["gdrive"], step_al_giro_dopo=["l3_extract"]))
    assert f["esito"] == "incompleto"
    assert [(n["tipo"], n["fonte"]) for n in f["non_chiusi"]] == [("lettura", "gdrive")]
    assert f["continua"] == ["l3_extract"]

    g = _fatti(
        giro=_giro(fonti_al_giro_dopo=["gdrive"]),
        letto=_letto(ingest={"fonti_non_chiuse": ["gdrive"]}),
    )
    assert [n["fonte"] for n in g["non_chiusi"]] == ["gdrive"]


def test_registro_peggiore_del_diario_vince_il_peggiore_e_discorda():
    f = _fatti(runs=[{**RUN_APP, "esito": "incompleto"}])
    assert (f["esito"], f["discorda"]) == ("incompleto", True)
    g = _fatti(runs=[{**RUN_APP, "esito": "fallito"}])
    assert (g["esito"], g["salute"], g["simbolo"]) == ("fallito", "errore", "errore")
    assert E.ESITO_VECCHIO["fallito"] == "non_finito"


def test_fermato_interrotto_non_finito_in_corso():
    assert _fatti(giro=_giro(fermato=True, esito="fermato"))["esito"] == "fermato"
    assert _fatti(runs=[{**RUN_APP, "esito": "fermato"}])["esito"] == "fermato"
    g = _giro(fine=None, fine_intera=None, esito="non_finito")
    assert _fatti(giro=g, runs=[{**RUN_APP, "esito": "interrotto"}])["esito"] == "interrotto"
    assert _fatti(giro=g, runs=[])["esito"] == "non_finito"
    assert _fatti(giro=_giro(vivo=True, esito="in_corso", fine=None))["esito"] == "in_corso"
    assert _fatti(runs=[{**RUN_APP, "vivo": True}])["esito"] == "in_corso"


def test_uno_stadio_critico_morto_e_fallito_solo_quando_la_catena_lo_dichiara():
    stadi = _stadi(l2_merge="fallito", l2_b="saltato", l3_c="saltato")
    prima = _fatti(stadi=stadi)
    assert prima["esito"] == "incompleto"
    assert prima["stadi"] == {"chiusi": 1, "totale": 4}
    dopo = _fatti(stadi=stadi, critici=lambda sid: sid == "l2_merge")
    assert dopo["esito"] == "fallito"
    assert next(n for n in dopo["non_chiusi"] if n["passo"] == "l2_merge")["linea"] == "ferma"
    assert next(x for x in dopo["fasi"] if x["id"] == "unione")["esito"] == "non_chiuso"


def test_diario_senza_registro_e_senza_giro():
    f = _fatti(runs=[])
    assert (f["run_id"], f["origine"]) == (None, "diario")
    assert E.fatti(None, None, [], PIANO, None, _diagnosi) is None

    r = {**RUN_APP, "run_id": "rilettura-1", "cartella": None, "da_terminale": True}
    assert _fatti(giro=_giro(rilettura="rilettura-1"), runs=[r])["origine"] == "terminale"


def test_uno_scarico_senza_rilettura_e_grigio_e_propone_rileggi():
    g = _giro(tipo="scarico", finale="ingest", poi_ingest=False)
    letto = _letto()
    letto["passi"] = [p for p in letto["passi"] if p["id"] not in ("backup-kb", "ingest")]
    f = _fatti(giro=g, letto=letto, stadi={})
    assert (f["tipo"], f["finale"], f["esito"], f["salute"], f["simbolo"]) == (
        "scarico",
        None,
        "finito",
        "neutra",
        "pallino",
    )
    p = _parole(f)
    assert p["azione"] == {"tipo": "modo", "arg": "ingest", "etichetta": "rileggi"}
    assert p["righe"]["manca"].startswith("manca_scarico")
    assert p["capsula"]["frase"].endswith(", senza")


def test_da_riprendere_non_cambia_l_esito_e_va_nella_riga_due():
    f = _fatti(letto=_letto(gdrive={"da_riprendere": ["Cartella A"]}))
    assert f["esito"] == "finito"
    assert f["da_riprendere"] == [{"passo": "gdrive", "fonte": "gdrive", "parti": ["Cartella A"]}]
    assert "riprende_dopo" in _parole(f)["righe"]["manca"]





def test_finito_niente_da_fare_e_nessun_pulsante():
    p = _parole(_fatti())
    assert p["azione"] is None and p["niente_da_fare"] is True
    assert p["righe"]["da_fare"] == "da_fare_niente"
    assert p["righe"]["successo"].startswith("successo_finito")
    assert p["righe"]["titolo"].startswith("titolo_finito")


def test_incompleto_propone_la_ripresa_e_il_run_quando_la_ripresa_non_c_e():
    f = _fatti(letto=_letto(gdrive={"stato": "fallito"}))
    p = _parole(f, ripresa=RIPRESA)
    assert p["azione"]["tipo"] == "riprendi" and p["righe"]["da_fare"] == "riprende"
    assert p["righe"]["successo"].startswith("successo_incompleto_1")
    q = _parole(f)
    assert q["azione"]["tipo"] == "full" and q["righe"]["da_fare"].startswith("da_fare_prossimo")
    r = _parole(f, ripresa={**RIPRESA, "possibile": False, "perche": "gira"})
    assert r["perche_niente"] == "gira"


def test_un_accesso_da_rifare_propone_l_azione_della_diagnosi():
    f = _fatti(letto=_letto(gdrive={"stato": "fallito", "diagnosi": {"id": "x", "chi": "tu"}}))

    def voce(cid, passo):
        return {
            "causa": "CAUSA",
            "rimedio": "RIMEDIO",
            "azione": {"tipo": "come_si_fa", "arg": "", "etichetta": "A"},
        }

    p = _parole(f, ripresa=RIPRESA, voce=voce)
    assert p["azione"]["tipo"] == "come_si_fa" and p["righe"]["da_fare"] == "RIMEDIO"
    assert "CAUSA" in p["righe"]["manca"]


def test_un_run_in_corso_non_propone_niente_e_dice_perche():
    p = _parole(_fatti(), occupato="un run alla volta")
    assert p["azione"] is None and p["perche_niente"] == "un run alla volta"
    assert p["niente_da_fare"] is False


def test_fallito_dice_dove_si_e_fermato_nella_pillola_e_nel_titolo():
    f = _fatti(stadi=_stadi(l2_merge="fallito"), critici=lambda s: s == "l2_merge")
    p = _parole(f, ripresa=RIPRESA)
    assert "S:l2_merge" in p["capsula"]["frase"] and "S:l2_merge" in p["righe"]["titolo"]
    assert p["righe"]["manca"] == "manca_fallito"


def test_tante_fonti_non_chiuse_si_elencano_con_e_altre():
    letto = _letto(
        gdrive={"stato": "fallito"},
        **{"slack-dm": {"stato": "fallito"}, "slack-canali": {"stato": "fallito"}},
        calendar={"stato": "fallito"},
    )
    p = _parole(_fatti(letto=letto))
    assert "+1" in p["righe"]["manca"]





@pytest.fixture()
def app(tmp_path, monkeypatch):
    ""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "sb_app_esito_stato", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_esito_stato"] = mod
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


def test_lo_stato_porta_esito_run_e_pipeline_con_i_campi_di_prima(app):
    stato = app.cmd_stato()

    for chiave in (
        "contratto",
        "verdetto",
        "fasi",
        "stadi",
        "fonti",
        "runs",
        "capsula",
        "ripresa",
        "tempo_ms",
    ):
        assert chiave in stato, chiave
    assert "esito_run" in stato and "pipeline" in stato
    p = stato["pipeline"]
    assert p and set(p) >= {"sottotitolo", "conti", "campione_data"}
    assert p["conti"]["stadi"] == len(stato["stadi"]) and p["conti"]["fasi"] == len(stato["fasi"])
    assert all(s.get("posizione") for s in stato["stadi"])
    json.dumps(stato, ensure_ascii=False)


def test_un_guasto_dell_esito_non_fa_cadere_lo_stato(app, monkeypatch, tmp_path):
    def rotto(*a, **k):
        raise RuntimeError("guasto piantato")



    _diario(tmp_path)
    monkeypatch.setattr(app, "FULLRUN", tmp_path / "pipeline-fullrun")
    monkeypatch.setattr(app.ESITO, "fatti", rotto)
    stato = app.cmd_stato()
    assert stato["esito_run"] is None
    assert stato["esito_run_errore"] == "RuntimeError"

    assert "run_id" not in (stato["capsula"] or {})
    assert stato["stadi"] and stato["fonti"]


def test_gli_avvisi_di_f2_entrano_come_campi_aggiunti_col_contratto_di_f2(app, monkeypatch):
    ""

    import types

    visto: dict = {}

    def campi_stato(contesto):
        visto.update(contesto)
        visto["righe_dati"] = contesto["dati_da_sistemare"]()
        return {
            "avvisi": {"schema": 1, "voci": []},
            "aree": [],
            "parole_app": {},
            "verdetto": "non mio",
        }

    monkeypatch.setitem(
        sys.modules, "sb_avvisi_fonti", types.SimpleNamespace(campi_stato=campi_stato)
    )
    stato = app.cmd_stato()
    chiavi = {
        "lavori",
        "copie",
        "disco",
        "runs",
        "esito_run",
        "verdetto",
        "nome_run",
        "dati_da_sistemare",
    }
    assert chiavi <= set(visto)
    righe, altri = visto["righe_dati"]
    assert isinstance(righe, list) and isinstance(altri, int)
    e = visto["esito_run"]
    if e:

        assert {"run_id", "esito", "nome", "inizio", "vivo"} <= set(e) and "manca" in e["righe"]
    assert (
        stato["avvisi"] == {"schema": 1, "voci": []}
        and stato["aree"] == []


        and isinstance(stato["parole_app"], dict)
        and "avvisi" not in stato["parole_app"]
    )
    assert stato["verdetto"] != "non mio"
    assert "avvisi_errore" not in stato


def test_un_modulo_degli_avvisi_che_cade_lascia_lo_stato_e_dice_il_tipo(app, monkeypatch):
    import types

    def rotto(contesto):
        raise ValueError("guasto piantato")

    monkeypatch.setitem(sys.modules, "sb_avvisi_fonti", types.SimpleNamespace(campi_stato=rotto))
    stato = app.cmd_stato()
    assert stato["avvisi_errore"] == "ValueError" and "avvisi" not in stato
    assert stato["fonti"] and "tempo_ms" in stato




_FIGLIO = r"""
import importlib.util, json, sys
from pathlib import Path
ROOT, CARTELLA = Path(sys.argv[1]), Path(sys.argv[2])
for p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
    sys.path.insert(0, str(p))
spec = importlib.util.spec_from_file_location("sb_app_esito", ROOT / "tools/secondbrain/sb-app.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["sb_app_esito"] = mod
spec.loader.exec_module(mod)
mod.FULLRUN = CARTELLA / "pipeline-fullrun"
mod.SYSTEM = CARTELLA / "system"
mod.SYSTEM.mkdir(exist_ok=True)
mod.RUNS = mod.SYSTEM / "secondbrain-app-runs.jsonl"
mod.DIARIO_TERMINALE = mod.SYSTEM / "runs-da-terminale.jsonl"
giro = mod._ultimo_giro_l0()
giro["vivo"] = False
giro.update(mod._giro_intero(giro, []))
cache = json.loads(sys.argv[3])
fatti = mod._esito_run_fatti(giro, [], cache)
esito = mod._esito_run(fatti, [], None, None)
letto = mod._leggi_giro(Path(giro["cartella"]), None, True, "ingest")
print(json.dumps({"file": mod.__file__, "fatti": fatti, "esito": esito, "cache": cache,
                  "capsula": mod._capsula(giro, esito), "letto": letto}, ensure_ascii=False))
"""


def _motore(lingua: str, cartella: Path, cache: dict | None = None) -> dict:
    r = subprocess.run(
        [sys.executable, "-c", _FIGLIO, str(ROOT), str(cartella), json.dumps(cache or {})],
        capture_output=True,
        text=True,
        timeout=180,
        env={**os.environ, "SB_LINGUA": lingua},
        cwd=str(cartella),
    )
    assert r.returncode == 0, r.stderr[-3000:]
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert Path(out["file"]).resolve() == (ROOT / "tools/secondbrain/sb-app.py").resolve()
    return out


def _gg(giorni: int, ora: str) -> str:
    return (datetime.now() - timedelta(days=giorni)).strftime(f"%d/%m {ora}")


def _diario(cartella: Path) -> Path:
    d = cartella / "pipeline-fullrun" / f"{datetime.now():%Y}-12-02-app-full-run-225442"
    (d / "log").mkdir(parents=True)
    (d / "esiti.tsv").write_text(
        "\n".join(
            [
                f"{_gg(1, '22:54:42')}\tINIZIO\t28 passi\tpoi-ingest",
                f"{_gg(0, '00:30:00')}\tgdrive\ttent.1\trc=1\t1000s\t",
                f"{_gg(0, '01:58:07')}\tgdrive\ttent.2\trc=0\t2959s\t",
                f"{_gg(0, '01:58:07')}\tgdrive\tda riprendere\tCartella A · Cartella B",
                f'{_gg(0, "01:58:07")}\tgdrive\tlavoro\t{{"unita": "file", "fatti": 12}}',
                f"{_gg(0, '01:59:09')}\tbackup-kb\trc=0\tcopia.tar.gz",
                f"{_gg(0, '03:27:32')}\tingest\ttent.1\trc=2\t5302s\t",
                f"{_gg(0, '03:27:32')}\tingest\tfonti non chiuse\tslack, gdrive",
                f"{_gg(0, '03:27:32')}\tFINE\tnon chiusi: nessuno",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return d


def test_leggi_giro_porta_ora_durata_totale_da_riprendere_lavoro_e_fine_letta(tmp_path):
    _diario(tmp_path)
    letto = _motore("it", tmp_path)["letto"]
    gd = next(p for p in letto["passi"] if p["id"] == "gdrive")
    assert gd["ora"].endswith("T01:58:07")
    assert (gd["durata_s"], gd["durata_totale_s"]) == (2959.0, 3959.0)
    assert gd["da_riprendere"] == ["Cartella A", "Cartella B"]
    assert gd["lavoro"] == {"unita": "file", "fatti": 12}
    assert gd["ripresi"] == [] and gd["stato"] == "fatto" and gd["tentativi"] == 2
    ing = next(p for p in letto["passi"] if p["id"] == "ingest")
    assert ing["fonti_non_chiuse"] == ["slack", "gdrive"]
    assert letto["fine_letta"]["presente"] and letto["fine_letta"]["non_chiusi"] == []


def test_la_fine_con_le_fonti_al_giro_dopo_toglie_il_verde_falso(tmp_path):
    ""

    d = _diario(tmp_path)
    righe = [
        r
        for r in (d / "esiti.tsv").read_text(encoding="utf-8").splitlines()
        if "fonti non chiuse" not in r
    ]
    righe[-1] += "\tfonti al giro dopo: slack\tstep al giro dopo: l3_extract"
    (d / "esiti.tsv").write_text("\n".join(righe) + "\n", encoding="utf-8")
    out = _motore("it", tmp_path)
    assert out["fatti"]["esito"] == "incompleto"
    assert [n["fonte"] for n in out["fatti"]["non_chiusi"]] == ["slack"]
    assert "l3_extract" in out["fatti"]["continua"]
    assert out["letto"]["fine_letta"]["fonti_al_giro_dopo"] == ["slack"]
    assert out["letto"]["fine_letta"]["step_al_giro_dopo"] == ["l3_extract"]


def test_i_fatti_sono_gli_stessi_nelle_due_lingue_e_le_frasi_no(tmp_path):
    _diario(tmp_path)
    it, en = _motore("it", tmp_path), _motore("en", tmp_path)
    assert it["fatti"] == en["fatti"]
    assert it["fatti"]["esito"] == "incompleto"
    assert it["esito"]["righe"]["successo"].startswith("Finito")
    assert en["esito"]["righe"]["successo"].startswith("Finished")
    for out in (it, en):
        cap = out["capsula"]
        assert (cap["simbolo"], cap["salute"]) == ("attenzione", "attenzione")

        assert cap["azione"]["tipo"] == "apri_run" and cap["run_id"] is None


def test_la_cache_tiene_solo_i_fatti_e_l_altra_lingua_li_riusa(tmp_path):
    _diario(tmp_path)
    en = _motore("en", tmp_path)
    salvato = en["cache"]["esito_run_fatti"]
    assert set(salvato) == {"impronta", "calcolo", "fatti"}
    assert "righe" not in salvato["fatti"]

    it = _motore("it", tmp_path, en["cache"])
    assert it["fatti"] == en["fatti"]
    assert it["esito"]["righe"]["successo"].startswith("Finito")




_CATALOGO = r"""
import json, sys
from pathlib import Path
ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))
import sb_errori as ERR
casi = json.loads(sys.argv[2])
out = {}
for chiave, riga in casi.items():
    passo = chiave.split("-errore")[0]
    tutte = ERR.tutte_le_diagnosi(passo, ["avvio", riga], 0)
    out[chiave] = [(d["id"], d["chi"], d["causa"]) for d in tutte]
    out[chiave + ":errore"] = ERR.diagnosi_errore(passo, ["avvio", riga], 0)
print(json.dumps(out, ensure_ascii=False))
"""


_CASI_CATALOGO = {
    "gdrive": "12:00:01 Da riprendere per il ritmo di Google: Cartella A, Cartella B",
    "gdrive-errore": "12:00:01 Da riprendere dopo un errore di Google: Cartella C",
}


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_le_parti_da_riprendere_sono_avvisi_del_catalogo_e_non_errori(lingua):
    r = subprocess.run(
        [sys.executable, "-c", _CATALOGO, str(ROOT), json.dumps(_CASI_CATALOGO)],
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "SB_LINGUA": lingua},
    )
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout.strip().splitlines()[-1])
    attese = {
        "gdrive": ("drive-cartelle-da-riprendere-ritmo", "nessuno"),
        "gdrive-errore": ("drive-cartelle-da-riprendere-errore", "app"),
    }
    for chiave, (vid, chi) in attese.items():
        trovate = out[chiave]
        assert trovate and (trovate[0][0], trovate[0][1]) == (vid, chi), (chiave, trovate)

        assert out[chiave + ":errore"] is None
    frase = out["gdrive"][0][2]
    assert frase.startswith("Google ha chiesto" if lingua == "it" else "Google asked")


def test_i_conti_della_pipeline_hanno_una_forma_sola(app, monkeypatch):
    ""

    dal_catalogo = app._conti_pipeline()

    def cade():
        raise RuntimeError("catalogo rotto")

    monkeypatch.setattr(app.XPR, "conteggi", cade)
    di_ripiego = app._conti_pipeline()
    for chiave in ("stadi", "fasi", "passi_scarico", "fonti_scarico", "fonti_a_mano", "per_fase"):
        assert dal_catalogo[chiave] == di_ripiego[chiave], chiave
    assert isinstance(dal_catalogo["per_fase"], dict)
    assert list(dal_catalogo["per_fase"]) == [f["id"] for f in app.P.FASI]
    assert set(dal_catalogo["fonti_a_mano_a_vista"]) <= set(dal_catalogo["fonti_a_mano"])
    assert dal_catalogo["fonti_a_mano_a_vista"] == di_ripiego["fonti_a_mano_a_vista"]

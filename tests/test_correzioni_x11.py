""






from __future__ import annotations

import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path

if not os.environ.get("SBK_DATA_ROOT") or not os.environ.get("SBK_DATA"):
    raise SystemExit(
        "X11: lanciare con SBK_DATA_ROOT e SBK_DATA su una cartella vuota, nel comando"
    )
if Path(os.environ["SBK_DATA_ROOT"]).resolve() == (Path.home() / ".sbk-data").resolve():
    raise SystemExit("X11: la radice e' quella vera, mi fermo")
os.environ["SB_AVVISI_SECCO"] = "1"

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _carica(nome: str, percorso: Path):
    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


XPR = _carica("xs_pipeline_run", ROOT / "tools/cross-source/xs-pipeline-run.py")
import stima_run as SR  # noqa: E402

ADESSO = datetime(2026, 12, 3, 22, 0)


def _app():
    return _carica("sb_app_x11", ROOT / "tools/secondbrain/sb-app.py")


def test_i_moduli_sono_della_copia():
    assert Path(SR.__file__).resolve().is_relative_to(ROOT)
    assert Path(XPR.__file__).resolve().is_relative_to(ROOT)





def _diario(radice: Path, nome: str, righe: list[str]) -> Path:
    giro = radice / "work" / "sbk" / "pipeline-fullrun" / nome
    giro.mkdir(parents=True, exist_ok=True)
    f = giro / "esiti.tsv"
    f.write_text("\n".join(righe) + "\n", encoding="utf-8")
    return f




RIGHE_02_12 = [
    "02/12 22:54:42\tINIZIO\t28 passi\tpoi-ingest",
    "02/12 22:54:45\tcorsia:base\tcalendar",
    "02/12 22:54:45\tcorsia:drive\tgdrive",
    "02/12 22:55:13\tcalendar\ttent.1\trc=0\t28s\t",
    "03/12 01:07:48\tgdrive\ttent.1\trc=1\t7982s\t",
    "03/12 01:58:07\tgdrive\ttent.2\trc=0\t2959s\t",
    "03/12 01:59:09\tbackup-kb\trc=0\tknowledge.tar.gz",
    "03/12 03:27:32\tingest\ttent.1\trc=0\t5302s\t",
    "03/12 03:27:32\tFINE\tnon chiusi: nessuno",
]


def test_v3a_14_il_passo_pesa_nel_giro_coi_ritentativi(tmp_path):
    ""

    diario = _diario(tmp_path, "2026-12-02-app-full-run-225442", RIGHE_02_12)
    per_giro = SR.durate_dello_scarico_per_giro([diario])
    assert per_giro["l0:gdrive"].secondi == 11001.0
    assert per_giro["l0:gdrive"].misure == 1
    run = SR.stima_prima(
        "tutto",
        abbonamento_libero=True,
        adesso=ADESSO,
        corsie=[["calendar"], ["gdrive"]],
        catena=XPR,
        righe_modelli=[],
        metrics=[tmp_path / "nessuna.jsonl"],
        diari=[diario],
    )
    scarico = next(s for s in run["step"] if s["id"] == "l0_download")

    assert scarico["s"] == 11001.0 + 62.0


def test_v3a_14_piu_giri_nello_stesso_diario_restano_giri_diversi(tmp_path):
    ""

    righe = []
    for g in ("01", "02", "03"):
        righe += [
            f"{g}/12 23:00:00\ta\ttent.1\trc=0\t100s",
            f"{g}/12 23:02:00\tc\ttent.1\trc=0\t200s",
        ]
    diario = _diario(tmp_path, "2026-12-03-tre", righe)
    per_giro = SR.durate_dello_scarico_per_giro([diario])
    assert per_giro["l0:a"].misure == 3 and per_giro["l0:a"].secondi == 100.0
    assert per_giro["l0:c"].secondi == 200.0


def _stima_con_poche_misure(tmp_path, diari):
    return SR.stima_prima(
        "tutto",
        abbonamento_libero=True,
        adesso=ADESSO,
        corsie=[["calendar"], ["gdrive"]],
        catena=XPR,
        righe_modelli=[],
        metrics=[tmp_path / "nessuna.jsonl"],
        diari=diari,
    )


def test_v3a_14_la_fase_dice_quanti_run_non_il_minimo_fra_i_passi(tmp_path):
    ""

    diari = []
    for k in range(5):
        righe = [f"0{k + 1}/12 23:00:00\tcalendar\ttent.1\trc=0\t20s"]
        if k == 4:
            righe.append(f"0{k + 1}/12 23:10:00\tgdrive\ttent.1\trc=0\t500s")
        diari.append(_diario(tmp_path, f"2026-12-0{k + 1}-giro", righe))
    run = _stima_con_poche_misure(tmp_path, diari)
    scarico = next(f for f in run["fasi"] if f["id"] == "scarico")
    assert scarico["run_misurati"] == 5
    foglio = _app().foglio_run(run, False, adesso=ADESSO)
    fase = next(f for f in foglio["fasi"] if f["id"] == "scarico")
    assert fase["nota"] == "" and fase["poco_misurata"] is False
    P = sys.modules["sb_parole"]
    righe_gdrive = [r for r in fase["step"] if r["id"] == "gdrive"]
    assert righe_gdrive and righe_gdrive[0]["nota"] == P.FOGLIO_RUN["misure_una"]


def test_v3a_14_il_foglio_dice_l_ultimo_run_quando_la_cifra_gli_sta_sotto(tmp_path):
    ""
    vero = _diario(tmp_path, "2026-12-02-app-full-run-225442", RIGHE_02_12)
    corto = _diario(
        tmp_path,
        "2026-11-30-corto",
        [
            "30/11 10:00:00\tcalendar\ttent.1\trc=0\t20s",
            "30/11 10:10:00\tgdrive\ttent.1\trc=0\t300s",
        ]
        * 1,
    )
    run = _stima_con_poche_misure(tmp_path, [corto, vero])
    assert run["ultimo_run"]["s"] == 16370.0
    assert run["ultimo_run"]["scarico_s"] == 11067.0
    app = _app()
    P = sys.modules["sb_parole"]

    run["totale_s"] = 600.0
    foglio = app.foglio_run(run, False, adesso=ADESSO)

    frase = P.RUN_E_STIMA["ultimo_run_senza_modelli"].format(durata=app.durata(16370.0))
    assert foglio["fine"] == frase

    run["totale_s"] = 20000.0
    assert frase not in app.foglio_run(run, False, adesso=ADESSO)["fine"]


@pytest.mark.parametrize(
    "inizio,fine",
    [
        ("02/12 22:54:42\tINIZIO\t28 passi\tpoi-ingest\triprende 2026-12-01-x", "nessuno"),
        ("02/12 22:54:42\tINIZIO\t28 passi\tpoi-ingest", "gdrive"),
        ("02/12 22:54:42\tINIZIO\t28 passi\tsolo L0", "nessuno"),
    ],
)
def test_v3a_14_l_ultimo_run_e_intero_finito_bene_e_della_stessa_forma(tmp_path, inizio, fine):
    ""
    righe = [inizio, "03/12 03:27:32\tFINE\tnon chiusi: " + fine]
    diario = _diario(tmp_path, "2026-12-02-x", righe)
    assert SR.ultimo_run_intero("tutto", [diario]) is None


def test_v3a_14_fermato_non_vale(tmp_path):
    righe = [RIGHE_02_12[0], "03/12 01:00:00\tFINE\tFERMATO\tnon chiusi: nessuno"]
    diario = _diario(tmp_path, "2026-12-02-x", righe)
    assert SR.ultimo_run_intero("tutto", [diario]) is None





def test_v1e_8_senza_nessuna_misura_non_dice_almeno_0_s(tmp_path):
    run = SR.stima_prima(
        "tutto",
        abbonamento_libero=True,
        adesso=ADESSO,
        corsie=[["a"], ["c"]],
        catena=XPR,
        righe_modelli=[],
        metrics=[tmp_path / "non-c-e.jsonl"],
        diari=[],
    )
    assert run["almeno"] is True and run["totale_s"] == 0.0
    foglio = _app().foglio_run(run, True, adesso=ADESSO)
    P = sys.modules["sb_parole"]
    assert foglio["cifra"] == P.FOGLIO_RUN_STIMA["nessuna_stima"]
    assert "0 s" not in foglio["cifra"]
    assert foglio["fine"] == ""


def test_v1e_9_la_copia_del_cervello_mai_misurata_rende_la_cifra_almeno(tmp_path):
    ""
    import json

    righe = []
    for p in XPR.perimetro("tutto"):
        if p.coi_modelli:
            continue
        for k in range(3):
            righe.append(
                {
                    "ts": f"2026-12-0{k + 1}T03:00:00",
                    "stadio_id": p.id,
                    "status": "completed",
                    "duration_s": 10.0,
                    "caller": "orchestrator",
                    "modo": "ingest",
                    "run_id": f"r{k}",
                }
            )
    metrics = tmp_path / "m.jsonl"
    metrics.write_text("\n".join(json.dumps(r) for r in righe) + "\n", encoding="utf-8")
    diario = _diario(tmp_path, "2026-12-01-x", ["01/12 23:00:00\ta\ttent.1\trc=0\t100s"])
    run = SR.stima_prima(
        "ingest",
        abbonamento_libero=True,
        adesso=ADESSO,
        corsie=[["a"]],
        catena=XPR,
        righe_modelli=[],
        metrics=[metrics],
        diari=[diario],
    )
    assert run["scarico"]["copia_s"] is None
    assert run["mai_misurati"] == []
    assert run["almeno"] is True and run["fine"] is None





def test_v1e_1_un_testo_vecchio_gia_letto_e_fra_i_letti(tmp_path):
    ""

    import xs_pavimento as PAV

    vecchio_letto = {"source": "plaud", "source_id": "a", "date": "2020-01-01"}
    vecchio_da_leggere = {"source": "plaud", "source_id": "b", "date": "2020-02-01"}
    nuovo_letto = {"source": "plaud", "source_id": "c", "date": "2026-11-01"}
    pav = {"plaud": "2025-12-03"}
    dentro, fuori = PAV.dividi([vecchio_letto, vecchio_da_leggere, nuovo_letto], pav)
    letti = {"a", "c"}
    voce = PAV.conta(["plaud"], dentro, fuori, lambda d: d["source_id"] in letti, [])[0]
    assert voce["fuori_pavimento"] == 1 and voce["fuori_pavimento_da_leggere"] == 1
    assert voce["letti"] == 2
    assert voce["documenti"] == voce["letti"] + voce["da_leggere"] + voce["fuori_pavimento"]
    percorso = tmp_path / "conto.json"
    PAV.scrivi_conto(percorso, stadio="l3_extract_rel", pavimento=pav, fonti=[voce])
    conto = SR.leggi_conto(percorso)
    run = SR.stima_prima(
        "tutto",
        conti={"l3_extract_rel": conto},
        abbonamento_libero=True,
        adesso=ADESSO,
        corsie=[],
        catena=XPR,
        righe_modelli=[],
        metrics=[tmp_path / "niente.jsonl"],
        diari=[],
    )
    assert run["modelli"]["fuori_pavimento"] == 1
    foglio = _app().foglio_run(run, False, adesso=ADESSO)
    vecchi = [f["testo"] for f in foglio["fuori"] if f["tipo"] == "piu_vecchi"]
    assert vecchi and vecchi[0].startswith("1 ")





def _deep():
    return _carica("xs_l3_deep_extract_x11", ROOT / "tools/cross-source/xs-l3-deep-extract.py")


@pytest.mark.parametrize("fonte", ["email", "voice_memo", "plaud", "tactiq"])
def test_v1e_2_i_fatti_profondi_leggono_date_se_manca_date_pavimento(fonte):
    ""

    import xs_pavimento as PAV

    deep = _deep()
    doc = {"source": fonte, "source_id": "x", "date": "2020-01-15", "text": "t"}
    pav = {fonte: "2025-12-03"}
    assert PAV.sotto_il_pavimento(doc, pav) is True
    assert deep.data_del_pavimento(doc) == "2020-01-15"
    assert deep.sotto_il_pavimento(doc, pav) is True

    assert deep.data_del_pavimento({**doc, "date_pavimento": "2026-11-30"}) == "2026-11-30"

    assert deep.data_del_pavimento({"source": fonte}) is None


def test_v1e_2_lo_stadio_e_rientrato_nel_run():
    ""
    assert hasattr(XPR.CATENA_PER_ID["l3_deep_extract"], "fuori_dal_regime")
    assert XPR.CATENA_PER_ID["l3_deep_extract"].fuori_dal_regime == ""





def test_v1a_5_il_secondo_tempo_non_mette_in_uso_senza_il_confronto(tmp_path, monkeypatch):
    ""

    import argparse

    import lancedb
    import tabella_ricerca as TR

    radice = tmp_path / "dato"
    monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    ix = _carica("xs_l3_index_x11", ROOT / "tools/cross-source/xs-l3-index.py")
    monkeypatch.setattr(ix, "VECTOR_DB_DIR", radice / "l3" / "vectordb")
    monkeypatch.setattr(ix, "_ID_STABILI", [False])

    def vettori(model, chunks, batch_size=256):
        return [[float(len(c.text)), 0.0, 1.0, 0.0] for c in chunks]

    pezzi = [ix.Chunk("uno", "ctx", "kb", "f1"), ix.Chunk("due", "ctx", "kb", "f1")]
    monkeypatch.setattr(ix, "SBKData", lambda: object())
    monkeypatch.setattr(ix, "scelte_della_zona", lambda nome: None)
    monkeypatch.setattr(ix, "collect_chunks", lambda sources, data, inc, **kw: (list(pezzi), []))
    monkeypatch.setattr(ix, "load_embedding_model", lambda *a, **k: (object(), "finto", 4))
    monkeypatch.setattr(ix, "embed_chunks", vettori)
    monkeypatch.setattr(ix, "rebuild_table_indices", lambda tbl: None)
    ix.VECTOR_DB_DIR.mkdir(parents=True)
    vecchia = [ix.Chunk("riga di prima", "ctx", "kb", "f1")]
    ix.build_lancedb_table(vecchia, vettori(None, vecchia), table_name="sbk_chunks")
    args = argparse.Namespace(
        tabella_nuova="sbk_chunks_v3",
        source=None,
        dry_run=False,
        model=None,
        device="auto",
        fp16=False,
        batch_size=8,
        deep_gdrive=False,
    )
    with pytest.raises(SystemExit) as uscita:
        ix._ricostruisci_con_id_stabili(args)
    assert "comparison of the 200 questions" in str(uscita.value)
    assert TR.stato() == {} and TR.nome() == "sbk_chunks"
    db = lancedb.connect(str(ix.VECTOR_DB_DIR))
    assert db.open_table("sbk_chunks_v3").count_rows() == 2, "la tabella nuova resta pronta"
    assert db.open_table("sbk_chunks").count_rows() == 1




_CHIAMATE_MODELLO = {"get_client", "call_claude", "Anthropic", "AsyncAnthropic", "OpenAI"}
_MODULI_MODELLO = {"xs_anthropic_client", "xs_batch_api", "anthropic", "openai"}



_FUORI_DAI_TRE_STADI: dict[str, str] = {}


def _tocca_il_modello(percorso: Path) -> set[str]:
    import ast

    trovati = set()
    for n in ast.walk(ast.parse(percorso.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Call):
            f = n.func
            nome = f.id if isinstance(f, ast.Name) else getattr(f, "attr", None)
            if nome in _CHIAMATE_MODELLO:
                trovati.add(nome)
        elif isinstance(n, ast.Import):
            trovati |= {a.name for a in n.names if a.name.split(".")[0] in _MODULI_MODELLO}
        elif isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] in _MODULI_MODELLO:
            trovati.add(n.module)
    return trovati


def test_v1c_6_il_modello_solo_nei_tre_stadi_anche_nelle_letture_l1():
    ""



    script: dict[str, tuple[str, bool]] = {}
    for p in XPR.CATENA:
        if p.script and str(p.script).endswith(".py") and Path(p.script).exists():
            script[str(p.script)] = (f"catena:{p.id}", bool(p.coi_modelli))
    gruppi = ("L1_SCRIPTS_PRE", "L1_SCRIPTS_BASE", "L1_SCRIPTS_DEPENDENT", "L1_SCRIPTS_WA_DEEP")
    for g in (*gruppi, "L1_SCRIPTS_SPEAKERS"):
        for fonte, s in (getattr(XPR, g, {}) or {}).items():
            if Path(s).exists():
                script.setdefault(str(s), (f"l1:{fonte}", False))
    letture = [s for s, (chi, _m) in script.items() if chi.startswith("l1:")]
    assert len(letture) >= 15, len(letture)
    fuori = []
    for s, (chi, coi_modelli) in script.items():
        trovati = _tocca_il_modello(Path(s))
        if trovati and not coi_modelli and Path(s).name not in _FUORI_DAI_TRE_STADI:
            fuori.append(f"{chi} ({Path(s).name}): {sorted(trovati)}")
    assert fuori == []

    sorgente = Path(XPR.__file__).read_text(encoding="utf-8")
    assert '"--vision"' not in sorgente and "'--vision'" not in sorgente




STADI = {
    "xs-l3-extract.py": "extract-decisions",
    "xs-l3-extract-relationships.py": "extract-relationships",
    "xs-l3-deep-extract.py": "deep-extract",
}


def _lancia_lo_stadio(radice: Path, script: str, *argomenti: str):
    import subprocess

    env = dict(
        os.environ,
        SBK_DATA_ROOT=str(radice),
        SBK_DATA=str(radice),
        PYTHONDONTWRITEBYTECODE="1",
    )
    return subprocess.run(
        [sys.executable, str(ROOT / "tools/cross-source" / script), *argomenti],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
        cwd=ROOT,
    )


def test_v1e_10_force_source_col_dry_run_non_sposta_niente(tmp_path):
    ""

    import fcntl

    deep = _deep()
    radice = tmp_path / "radice"
    cache = radice / "l3" / "nlp" / "deep-responses" / "plaud"
    cache.mkdir(parents=True)
    (cache / "x_chunk_0.json").write_text("{}")
    lucchetto = radice.joinpath(*deep._LUCCHETTO_DELLA_PULIZIA)
    lucchetto.parent.mkdir(parents=True)
    lucchetto.write_text("")
    with open(lucchetto, "rb") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        con = _lancia_lo_stadio(
            radice, "xs-l3-deep-extract.py", "--force-source", "plaud", "--si-svuota", "--dry-run"
        )
    assert con.returncode == 0, con.stderr[-300:]
    assert (cache / "x_chunk_0.json").exists()
    assert not list((radice / "l3" / "nlp").glob("deep-responses-deposito/*/plaud/*"))


@pytest.mark.parametrize("script", sorted(STADI))
def test_v5e_8_l_aiuto_dei_tre_stadi_non_prende_lucchetti_ne_scrive_misure(tmp_path, script):
    ""

    radice = tmp_path / "radice"
    radice.mkdir()
    r = _lancia_lo_stadio(radice, script, "--help")
    assert r.returncode == 0, r.stderr[-300:]
    assert "usage" in r.stdout.lower()
    assert not list(radice.rglob("*.lock")), [str(p) for p in radice.rglob("*.lock")]
    assert not (radice / "system" / "pipeline-metrics.jsonl").exists()


@pytest.mark.parametrize("script", ["xs-l3-extract.py", "xs-l3-extract-relationships.py"])
def test_v5e_8_il_conto_a_secco_di_decisioni_e_relazioni_non_prende_il_lucchetto(
    monkeypatch, script
):
    ""
    mod = _carica(f"x11_{script}", ROOT / "tools/cross-source" / script)
    chiamate = []
    monkeypatch.setattr(mod, "_acquire_lock", lambda: chiamate.append("lucchetto"))
    monkeypatch.setattr(mod, "main", lambda: chiamate.append("main"))
    corpo = getattr(mod._pipeline_run, "__wrapped__", mod._pipeline_run)
    monkeypatch.setattr(sys, "argv", [script, "--abbonamento", "--dry-run"])
    corpo()
    assert chiamate == ["main"]
    monkeypatch.setattr(sys, "argv", [script, "--abbonamento"])
    chiamate.clear()
    corpo()
    assert chiamate == ["lucchetto", "main"]

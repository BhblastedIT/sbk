""




import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(QUI)
SB = os.path.join(REPO, "tools", "secondbrain")
FILE = os.path.join(SB, "sb_notifiche.py")
PY = sys.executable


def _sigla() -> str:
    ""
    spec = importlib.util.spec_from_file_location(
        "sb_nomi_edizione_notifiche", os.path.join(SB, "sb_nomi_edizione.py")
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.SIGLA


@pytest.fixture
def no(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_AVVISI_DETTI", str(tmp_path / "detti.json"))
    monkeypatch.delenv("SB_AVVISI_SECCO", raising=False)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.syspath_prepend(SB)
    spec = importlib.util.spec_from_file_location("sb_notifiche_prova", FILE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _adesso():
    return datetime.now().astimezone()


def _esito(esito="in_corso", **k):
    base = {
        "run_id": "r42",
        "esito": esito,
        "nome": "Full run",
        "inizio": (_adesso() - timedelta(hours=1)).isoformat(timespec="seconds"),
        "fine": _adesso().isoformat(timespec="seconds") if esito != "in_corso" else None,
        "fasi": [{"id": "scarico", "esito": "fatto"}, {"id": "lettura", "esito": "in_corso"}],
        "stadi": {"chiusi": 10, "totale": 20},
        "non_chiusi": [],
        "nomi": {},
        "righe": {
            "successo": "Finito oggi alle 14, dopo 1 ora.",
            "manca": "Tutto chiuso, 30 fonti su 30 e 20 step su 20.",
            "da_fare": "Non c'è niente da fare.",
            "titolo": "Full run finito",
        },
    }
    base.update(k)
    return base


KW = {"nome_fase": lambda f: f.capitalize(), "quando": lambda ts: "alle 13"}


def test_il_modulo_viene_dalla_copia(no):
    assert os.path.realpath(no.__file__) == os.path.realpath(FILE)
    assert os.path.realpath(no._detti().__file__).startswith(os.path.realpath(REPO))


def test_fine_run_titolo_e_corpo_da_esito_run(no):
    [v] = no.voci_del_run(_esito("finito"), **KW)
    assert v["tipo"] == "fine_run" and v["id"] == "run-r42" and v["chiave"] == "run-r42-fine"
    assert v["titolo"] == "Full run finito"
    assert v["corpo"].startswith("Finito oggi alle 14") and "Non c'è niente da fare." in v["corpo"]
    assert v["gruppo"] == "run" and v["interruttore"] == "avvisoFine"
    assert v["azione"] == {"tipo": "apri_run", "arg": "r42", "etichetta": ""}
    assert v["togli"] == ["run-r42-fermi"]
    assert _sigla() not in v["titolo"] + v["corpo"]


def test_fine_run_vecchia_non_si_notifica(no):
    vecchio = _esito("finito", fine=(_adesso() - timedelta(hours=30)).isoformat(timespec="seconds"))
    assert no.voci_del_run(vecchio, **KW) == []


def test_run_in_corso_fase_meta_e_fermi(no):
    e = _esito(
        non_chiusi=[{"passo": "l1_phase2", "causa_id": "X"}],
        nomi={"l1_phase2": "Lettura di call"},
    )
    voci = no.voci_del_run(
        e, voce_errore=lambda c, p: {"causa": "Il token è scaduto."}, testi=_testi("it"), **KW
    )
    per_tipo = {v["tipo"]: v for v in voci}
    assert set(per_tipo) == {"fase_chiusa", "meta_run", "step_fermi"}
    assert per_tipo["fase_chiusa"]["titolo"] == "Fase Scarico chiusa"
    assert per_tipo["fase_chiusa"]["id"] == per_tipo["meta_run"]["id"] == "run-r42"
    assert per_tipo["meta_run"]["titolo"] == "Full run è a metà"
    f = per_tipo["step_fermi"]
    assert f["id"] == "run-r42-fermi" and f["titolo"] == "Lettura di call non ha chiuso"
    assert f["corpo"] == "Il token è scaduto. Il run va avanti."


def test_piu_step_fermi_una_riga_sola(no):
    e = _esito(
        fasi=[],
        stadi={"chiusi": 1, "totale": 20},
        non_chiusi=[{"passo": "a"}, {"passo": "b"}, {"passo": "c"}],
        nomi={"a": "Uno", "b": "Due", "c": "Tre"},
    )
    [f] = no.voci_del_run(e, testi=_testi("it"), **KW)
    assert (
        f["titolo"] == "3 step non hanno chiuso"
        and f["corpo"] == "Uno, Due e Tre. Il run va avanti."
    )


def test_avvisi_del_registro_una_notifica_per_serie(no):
    avvisi = {
        "voci": [
            {
                "id": "lavoro_fallito:blog",
                "area": "lavori",
                "titolo": "Il blog non riesce",
                "testo": "Dal 2 dicembre, 3 giri di fila.",
                "serie": "2026-12-02T10:00:00+01:00",
                "da_notificare": True,
                "azione": {"tipo": "apri_lavoro", "arg": "blog"},
                "oggetto": {"tipo": "lavoro", "id": "blog"},
            },
            {"id": "disco", "area": "mac", "titolo": "Disco", "da_notificare": False},
        ]
    }
    [v] = no.voci_degli_avvisi(avvisi)
    assert v["id"] == "avviso-lavoro_fallito:blog" and v["gruppo"] == "lavori"
    assert v["impronta"] == "2026-12-02T10:00:00+01:00" and v["interruttore"] == "avvisoLavori"
    assert v["titolo"] == "Il blog non riesce"


def test_da_mandare_toglie_le_dette_e_segna_dette_scrive(no):
    e = _esito("finito")
    [v] = no.da_mandare(e, None, **KW)
    r = no.segna_dette([{"chiave": v["chiave"], "impronta": v["impronta"]}])

    assert r == {"ok": True, "segnate": 1, "avvisi": 0, "registrate": 0}
    assert no.da_mandare(e, None, **KW) == []

    e2 = _esito("incompleto", righe={**e["righe"], "titolo": "Full run finito, incompleto"})
    assert [x["titolo"] for x in no.da_mandare(e2, None, **KW)] == ["Full run finito, incompleto"]
    assert no.dette()["voci"][0]["chiave"] == "run-r42-fine"


def test_segna_dette_a_secco_non_scrive(no, monkeypatch, tmp_path):
    monkeypatch.setenv("SB_AVVISI_SECCO", "1")
    assert no.segna_dette('[{"chiave": "k", "impronta": "i"}]')["segnate"] == 0
    assert not (tmp_path / "detti.json").exists()


def test_memoria_rotta_non_tace(no):
    voci = no.da_mandare(_esito("finito"), None, detto=lambda c, i: 1 / 0, **KW)
    assert len(voci) == 1


def _testi(lingua):
    r = subprocess.run(
        [PY, "-B", "-c", "import json, sb_parole as P; print(json.dumps(P.NOTIFICHE))"],
        capture_output=True,
        text=True,
        cwd=SB,
        env={**os.environ, "SB_LINGUA": lingua},
        timeout=60,
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.parametrize(
    "lingua,attesi",
    [
        (
            "it",
            {

                "fine": "Full run ha finito",
                "fase": "Fase Scarico chiusa",
                "uno": "Lettura non ha chiuso",
            },
        ),
        (
            "en",
            {
                "fine": "Full run finished",
                "fase": "Scarico phase closed",
                "uno": "Lettura didn't close",
            },
        ),
    ],
)
def test_titoli_nelle_due_lingue(lingua, attesi, tmp_path):
    ""
    codice = (
        "import json, sb_esito_run as E, sb_notifiche as N\n"
        "f = {'run_id': 'r1', 'esito': 'finito', 'tipo': 'full', 'non_chiusi': [], 'fasi': [], 'fonti': {}, "
        "'stadi': None, 'inizio': None, 'fine': None, 'durata_s': 10}\n"
        "p = E.parole(f, None, None, str, str, quando=lambda t: 'oggi', durata=lambda s: '1 ora')\n"
        "fine = N.voci_del_run(E.esito_run(f, p), nome_fase=str, quando=str)[0]['titolo']\n"
        "g = {'run_id': 'r1', 'esito': 'in_corso', 'nome': 'X', 'fasi': [{'id': 'Scarico', 'esito': 'fatto'}], "
        "'stadi': {'chiusi': 1, 'totale': 10}, 'non_chiusi': [{'passo': 'Lettura'}], 'nomi': {}}\n"
        "v = {x['tipo']: x['titolo'] for x in N.voci_del_run(g, nome_fase=str, quando=str)}\n"
        "print(json.dumps({'fine': fine, 'fase': v['fase_chiusa'], 'uno': v['step_fermi']}))\n"
    )
    env = {**os.environ, "SB_LINGUA": lingua, "SB_AVVISI_DETTI": str(tmp_path / "d.json")}
    r = subprocess.run(
        [PY, "-B", "-c", codice], capture_output=True, text=True, cwd=SB, env=env, timeout=60
    )
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == attesi


def test_le_parole_delle_notifiche_passano_il_guardiano():
    ""
    sys.path.insert(0, SB)
    import sb_parole as P

    assert set(P.NOTIFICHE_IT) == set(P.NOTIFICHE_EN)
    assert set(P.MODIFICHE_IT) == set(P.MODIFICHE_EN)
    for d in (P.NOTIFICHE_IT, P.NOTIFICHE_EN, P.MODIFICHE_IT, P.MODIFICHE_EN):
        for k, v in d.items():
            assert ":" not in v and "—" not in v and ".py" not in v and ".json" not in v, (k, v)

    assert P.NOTIFICHE_EN["fermo_titolo_1"].endswith("didn't close")
    assert P.NOTIFICHE_IT["fermo_titolo_1"].endswith("non ha chiuso")
    assert P.NOTIFICHE_EN["fase_titolo"] == "{fase} phase closed"
    assert P.NOTIFICHE_IT["fase_titolo"] == "Fase {fase} chiusa"





def _notifiche_app(tmp_path):
    p = tmp_path / "notifiche-app.jsonl"
    if not p.exists():
        return []
    return [json.loads(r) for r in p.read_text(encoding="utf-8").splitlines()]


def test_le_dette_col_titolo_vanno_nel_file_accanto_alla_memoria(no, tmp_path):
    ""
    elenco = [
        {
            "chiave": "run-r1-fine",
            "impronta": "i1",
            "tipo": "fine_run",
            "gruppo": "run",
            "titolo": "Full run finito",
            "sottotitolo": "",
            "corpo": "Tutto chiuso.",
            "esito": "mandata",
        },
        {
            "chiave": "run-r1-meta",
            "impronta": "i2",
            "titolo": "A metà",
            "corpo": "10 su 20",
            "esito": "spenta",
        },
        {
            "chiave": "k3",
            "impronta": "i3",
            "titolo": "Fatto ad app chiusa",
            "esito": "prima-lettura",
        },
        {"chiave": "k4", "impronta": "i4", "titolo": "Non uscita", "esito": "non-uscita"},
        {"chiave": "k5", "impronta": "i5", "titolo": "Esito strano", "esito": "boh"},

        {"chiave": "k6", "impronta": "i6"},
    ]
    r = no.segna_dette(json.dumps(elenco))
    assert r["segnate"] == 6 and r["registrate"] == 5
    righe = _notifiche_app(tmp_path)
    assert [x["esito"] for x in righe] == [
        "mandata",
        "spenta",
        "prima-lettura",
        "non-uscita",
        "sconosciuto",
    ]
    assert righe[0]["titolo"] == "Full run finito" and righe[0]["corpo"] == "Tutto chiuso."
    assert righe[0]["voce"] == "fine_run" and righe[0]["gruppo"] == "run"
    assert all(x["tipo"] == "notifica" and x["ora"] for x in righe)
    assert oct((tmp_path / "notifiche-app.jsonl").stat().st_mode & 0o777) == "0o600"


def test_le_dette_a_secco_non_scrivono_il_file(no, monkeypatch, tmp_path):
    monkeypatch.setenv("SB_AVVISI_SECCO", "1")
    no.segna_dette([{"chiave": "k", "impronta": "i", "titolo": "T", "esito": "mandata"}])
    assert not (tmp_path / "notifiche-app.jsonl").exists()


def test_il_file_delle_dette_si_sposta_e_non_ferma_il_verbo(no, monkeypatch, tmp_path):
    ""
    altrove = tmp_path / "altro" / "n.jsonl"
    monkeypatch.setenv("SB_NOTIFICHE_APP", str(altrove))
    no.segna_dette([{"chiave": "k", "impronta": "i", "titolo": "T", "esito": "mandata"}])
    assert json.loads(altrove.read_text())["titolo"] == "T"
    (tmp_path / "file").write_text("x")
    monkeypatch.setenv("SB_NOTIFICHE_APP", str(tmp_path / "file" / "sotto.jsonl"))
    r = no.segna_dette([{"chiave": "k2", "impronta": "i", "titolo": "T", "esito": "mandata"}])
    assert r["ok"] is True and r["registrate"] == 0 and r["segnate"] == 1


def test_lo_swift_manda_titolo_corpo_ed_esito_vero(no):
    ""

    with open(
        os.path.join(SB, "app", "Sources", "SecondBrain", "StoreNotifiche.swift"), encoding="utf-8"
    ) as fh:
        testo = fh.read()
    for pezzo in (
        '"titolo": v.titolo',
        '"corpo": v.corpo',
        '"esito"',
        '"mandata"',
        '"spenta"',
        '"prima-lettura"',
        '"non-uscita"',
        "partita = await Avvisi.manda(v)",
    ):
        assert pezzo in testo, pezzo
    assert "else { await Avvisi.manda(v) }" not in testo, (
        "il ritorno di Avvisi.manda si butta ancora"
    )
    assert set(no.ESITI_APP) == {"mandata", "spenta", "prima-lettura", "non-uscita"}


def test_notifiche_dette_dal_motore_veloce_segna_l_avviso_notificato(tmp_path):
    ""



    chiave = "lavoro_fallito|lavori|com.sbk.acme-autobuffer"
    cartella = tmp_path / "system" / "avvisi"
    cartella.mkdir(parents=True)
    voce = {
        "tipo": "lavoro_fallito",
        "oggetto": {"tipo": "lavori", "id": "com.sbk.acme-autobuffer"},
        "emittente": "lavori",
        "serie": "2026-12-02T22:03:00+01:00",
        "gravita": "errore",
        "primo_visto": "2026-12-03T09:00:00+01:00",
        "ultimo_visto": "2026-12-03T09:00:00+01:00",
        "stato": "aperto",
        "nascosto_il": None,
        "gravita_nascosta": None,
        "notificato_il": None,
        "chiuso_il": None,
        "nome_oggetto": "Il blog Acme",
    }
    registro = cartella / "registro.json"
    registro.write_text(
        json.dumps({"schema": 1, "scritto": "2026-12-03T09:00:00+01:00", "voci": {chiave: voce}}),
        encoding="utf-8",
    )
    env = {**os.environ, "SBK_DATA_ROOT": str(tmp_path)}
    for k in ("SB_AVVISI_REGISTRO", "SB_AVVISI_DETTI", "SB_NOTIFICHE_APP", "SB_AVVISI_SECCO"):
        env.pop(k, None)
    elenco = [
        {"chiave": chiave, "impronta": "i", "avviso": chiave, "titolo": "T", "esito": "mandata"}
    ]
    r = subprocess.run(
        [PY, "-B", os.path.join(SB, "sb-motore.py"), "notifiche", "dette", json.dumps(elenco)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        stdin=subprocess.DEVNULL,
    )
    assert r.returncode == 0, r.stderr[-800:]
    out = json.loads([x for x in r.stdout.splitlines() if x.startswith("{")][-1])
    assert out["ok"] is True and out["avvisi"] == 1 and out["segnate"] == 1
    assert json.loads(registro.read_text())["voci"][chiave]["notificato_il"]

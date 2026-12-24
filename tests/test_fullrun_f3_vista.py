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
for _p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import sb_errori as E  # noqa: E402
import sb_parole as P  # noqa: E402


@pytest.fixture(scope="module")
def app():
    spec = importlib.util.spec_from_file_location(
        "sb_app_f3_vista", ROOT / "tools/secondbrain/sb-app.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_app_f3_vista"] = mod
    spec.loader.exec_module(mod)
    return mod


_PERCORSO = re.compile(r"/|\.parquet|\.json|\.tsv|~")


def _senza_percorsi(testo: str) -> None:
    assert not _PERCORSO.search(testo), testo







FONTI_FERME = [
    (
        "email",
        1,
        [
            "[casella-a] ⛔ /dati/emails/casella-a/messages.parquet non si legge (ArrowInvalid): la casella si ferma "
            "invece di riscaricarla intera; riparato il file, il giro dopo riprende",
            "caselle con errori (niente marca): casella-a",
        ],
        "posta-file-illeggibile",
    ),
    (
        "gdrive",
        1,
        [
            "2026-12-04 19:00:00,000 gdrive ⛔ /dati/gdrive/_index.json non si legge (JSONDecodeError): Drive si ferma "
            "invece di riscaricare tutto; riparato l'indice, il giro dopo riprende",
        ],
        "drive-elenco-illeggibile",
    ),
    (
        "whoop",
        1,
        [
            "2026-12-04 19:00:00,000 whoop Failed to download sleep: /dati/whoop/raw/sleep.json non si legge "
            "(JSONDecodeError): l'endpoint si ferma invece di riscrivere il file coi soli record nuovi; riparato il "
            "file, il giro dopo riprende",
            "2026-12-04 19:00:01,000 whoop whoop: endpoint falliti sleep — run NON completo, exit 1",
        ],
        "whoop-file-illeggibile",
    ),
]


@pytest.mark.parametrize(("passo", "rc", "righe", "voce"), FONTI_FERME)
def test_una_fonte_ferma_su_un_file_illeggibile_ha_la_sua_cura(passo, rc, righe, voce):
    ""

    d = E.diagnosi_errore(passo, righe, rc=rc)
    assert d is not None and d["id"] == voce, d
    assert d["ritenta"] is False and d["chi"] == "claude", d
    assert "riprova" not in d["rimedio"].lower() or "riprovare non serve" in d["rimedio"].lower(), d
    assert (d["azione"] or {}).get("id") != "riprova", d


def test_slack_canali_fermi_e_un_avviso_del_passo_chiuso():
    ""
    righe = [
        "2026-12-04 19:00:00,000 slack ⛔ canali fermi per un file illeggibile: 1 (generale.json)"
    ]
    avvisi = [d for d in E.tutte_le_diagnosi("slack-canali", righe, 0) if d["gravita"] == "avviso"]
    assert [d["id"] for d in avvisi] == ["slack-canali-file-illeggibile"], avvisi
    assert "Riprovare non serve" in avvisi[0]["rimedio"]


def _rilettura(*blocco: str, esito: str) -> list[str]:
    return [*blocco, f"19:30:00 INFO Esito: {esito}"]


def test_la_porta_chiusa_ha_la_sua_voce_e_non_dice_riprova():
    ""
    righe = _rilettura(
        "19:00:00 INFO RUNNING: L3 Extract Relationships (xs-l3-extract-relationships.py --abbonamento)",
        "19:05:00 ERROR   PORTA CHIUSA (exit 1) dopo 300.0 s: il file non e' sceso, e' rimasto com'era",
        "19:05:00 ERROR ⛔ 'L3 Extract Relationships' non ha chiuso dopo 1 tentativi",
        esito="Pipeline FALLITA — morti: l3_extract_rel (18/42 eseguiti) (exit 1)",
    )
    stadi = E.diagnosi_della_rilettura(righe)
    d = next(s["diagnosi"] for s in stadi if s["stadio"] == "L3 Extract Relationships")
    assert d["id"] == "porta-chiusa" and d["ritenta"] is False, d
    assert "Non si è perso niente" in d["rimedio"]


def test_decadimento_illeggibile_ha_la_sua_voce():
    ""
    righe = _rilettura(
        "19:00:00 INFO RUNNING: L3 Decay (xs-l3-decay.py)",
        "stderr: 2026-12-04 19:00:01 ERROR Stato del decadimento illeggibile: /dati/l3/decay/decay-state.json non si "
        "legge (x). Non riparto da zero, che riscriverebbe tutte le baseline. Cura: rimettere la copia piu' recente "
        "da /dati/l3/decay/.backup/ e rilanciare lo stadio",
        "19:00:02 ERROR   FAILED (exit 2) in 1.0s",
        esito="Pipeline FALLITA — morti: l3_decay (30/42 eseguiti) (exit 1)",
    )
    d = next(s["diagnosi"] for s in E.diagnosi_della_rilettura(righe) if s["stadio"] == "L3 Decay")
    assert d["id"] == "decadimento-illeggibile" and d["ritenta"] is False, d


def test_events_db_sceso_ha_la_sua_voce():
    ""
    rimessa = [
        "19:00:00 INFO RUNNING: RQV4 Event Backfill (rq-05-backfill-events.py)",
        "19:01:00 INFO   OK in 60.0s",
        "19:01:00 ERROR   ⛔ events.db: righe scese dopo il backfill (events 10 -> 5): rimessa la copia di prima, "
        "stadio rosso",
    ]
    d = E.diagnosi_errore("rqv4_backfill", rimessa, rc=1)
    assert d["id"] == "events-db-sceso" and d["ritenta"] is False, d
    non = E.diagnosi_errore(
        "rqv4_backfill",
        [
            "19:01:00 ERROR   ⛔ events.db: righe scese dopo il backfill (events 10 -> 5) e la copia non si rimette "
            "(OSError): la copia buona e' /dati/rq/events.db.bak"
        ],
        rc=1,
    )
    assert non["id"] == "events-db-non-rimesso", non




RIGA_RIMESSA = (
    "19:10:00 ERROR   RIPRENDE AL GIRO DOPO (exit 0) dopo 61.0 s: L3 Extract Relationships aveva lasciato "
    "l3/nlp/relationship-facts.parquet con 4 chiavi perse (6 → 2 distinte, righe 6 → 2): rimesso com'era prima "
    "dello stadio. Si rifa' al giro dopo"
)


def test_la_guardia_che_rimette_e_un_avviso_e_la_rilettura_incompleta_non_dice_rileggi():
    ""

    righe = _rilettura(
        "19:09:00 INFO RUNNING: L3 Extract Relationships (xs-l3-extract-relationships.py --abbonamento)",
        "19:10:00 INFO   OK in 61.0s",
        RIGA_RIMESSA,
        esito="Pipeline INCOMPLETA — 40/42, saltati: l3_extract_rel (perdita_rimessa) — L3 Extract Relationships "
        "aveva lasciato l3/nlp/relationship-facts.parquet con 4 chiavi perse (6 → 2 distinte, righe 6 → 2): "
        "rimesso com'era prima dello stadio. Si rifa' al giro dopo (exit 2)",
    )
    ids = [s["diagnosi"]["id"] for s in E.diagnosi_della_rilettura(righe)]
    assert "guardia-rimette" in ids and "rilettura-incompleta" not in ids, ids
    altro = righe[:-1] + [
        "19:30:00 INFO Esito: Pipeline INCOMPLETA — 39/42, saltati: l2_knows (a_monte), l3_extract_rel "
        "(perdita_rimessa) (exit 2)"
    ]
    ids = [s["diagnosi"]["id"] for s in E.diagnosi_della_rilettura(altro)]
    assert "guardia-rimette" in ids and "rilettura-incompleta" in ids, ids


def test_le_perdite_da_rimettere_a_mano_hanno_la_loro_voce():
    ""
    righe = _rilettura(
        "19:00:00 INFO RUNNING: L2 Knowledge Extract (xs-l2-knowledge-extract.py)",
        "19:01:00 INFO   OK in 60.0s",
        "19:01:00 ERROR   ⛔ L2 Knowledge Extract ha lasciato knowledge/entities con 1 file spariti (fra questi "
        "person_1). Si rimettono a mano dalla copia del cervello: uv run python tools/util/sb-kb-ripara.py --entita "
        "<id> --apply",
        esito="Pipeline INCOMPLETA — 41/42, avvisi: 1 (exit 2)",
    )
    ids = [s["diagnosi"]["id"] for s in E.diagnosi_della_rilettura(righe)]
    assert "perdite-da-rimettere-a-mano" in ids, ids


NUOVE = (
    "porta-chiusa",
    "decadimento-illeggibile",
    "events-db-sceso",
    "events-db-non-rimesso",
    "guardia-rimette",
    "perdita-ripetuta",
    "guardia-spenta",
    "perdite-da-rimettere-a-mano",
    "posta-file-illeggibile",
    "drive-elenco-illeggibile",
    "whoop-file-illeggibile",
    "slack-canali-file-illeggibile",
    "scarico-fonte-ferma",
    "scarico-perdita",
    "scarico-fuori-regola",
    "schede-sparite-dopo-il-run",
    "schede-non-controllate",
)


def test_le_voci_nuove_hanno_l_inglese_e_nessuna_dice_riprova_una_volta():
    for vid in NUOVE:
        v = E.PER_ID[vid]
        assert not v.ritenta and v.azione != "riprova", vid
        assert "Riprova una volta" not in v.rimedio, vid

    codice = (
        "import sys; sys.path[:0]=['tools','tools/secondbrain']; import sb_errori as E, json; "
        f"print(json.dumps({{v: [E.PER_ID[v].causa, E.PER_ID[v].rimedio] for v in {list(NUOVE)!r}}}))"
    )
    env = {**os.environ, "SB_LINGUA": "en"}
    fuori = subprocess.run(
        [sys.executable, "-B", "-c", codice],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    inglese = json.loads(fuori.stdout.strip().splitlines()[-1])
    for vid, (causa, rimedio) in inglese.items():
        assert causa != E.PER_ID[vid].causa and rimedio != E.PER_ID[vid].rimedio, vid





def _giro(tmp_path: Path, righe_in_piu: list[str]) -> Path:
    c = tmp_path / "2026-12-04-app-full-run-190000"
    (c / "log").mkdir(parents=True)
    righe = ["04/12 19:00:00\tINIZIO\t2 passi\tpoi-tutto"]
    for n in ("email", "slack-canali"):
        righe.append(f"04/12 19:05:00\t{n}\ttent.1\trc=0\t10s")
        (c / "log" / f"{n}.log").write_text("── tentativo 1 · 04/12 19:04:50\n", encoding="utf-8")
    righe += righe_in_piu
    (c / "esiti.tsv").write_text("\n".join(righe) + "\n", encoding="utf-8")
    return c




PERDITA = (
    "04/12 19:05:01\temail\tperdita\temail: casella-a/messages.parquet ha 4 righe in meno (10 → 6)"
)
FUORI_REGOLA = (
    "04/12 19:05:01\temail\triscarico\tFUORI REGOLA: 3 messaggio gia' presenti chiesti di nuovo, e la sorgente "
    "dichiara «cambiati»"
)
SENZA_CONTO = (
    "04/12 19:05:01\tslack-canali\triscarico\tsenza conto: il passo non scrive il conto del lavoro"
)
SCHEDE = (
    "04/12 21:00:00\tschede-sparite\t2 schede\tperson_1 · person_2\telenco intero in schede-sparite.tsv\tper "
    "rimetterne una: uv run python tools/util/sb-kb-ripara.py --entita <id> --da /x/kb.tar.gz --apply"
)


def test_perdita_e_riscarico_fuori_regola_sono_avvisi_del_passo(tmp_path):
    ""
    c = _giro(tmp_path, [PERDITA, FUORI_REGOLA, SENZA_CONTO])
    esame = E.esame_del_passo(c, "email")
    per = {a["id"]: a for a in esame["avvisi"]}
    assert set(per) == {"scarico-perdita", "scarico-fuori-regola"}, per
    assert per["scarico-perdita"]["causa"] == P.GUARDIE_DEL_RUN["scarico_perdita"].format(
        cosa=P.GUARDIE_DEL_RUN["scarico_righe_n"].format(n=4, prima=10, dopo=6)
    )
    assert "3 messaggi" in per["scarico-fuori-regola"]["causa"], per
    for a in per.values():
        _senza_percorsi(a["causa"])
        _senza_percorsi(a["rimedio"])

    assert E.esame_del_passo(c, "slack-canali")["avvisi"] == []




FERMO_A = '04/12 19:05:02\tslack-canali\tfonte-ferma\t{"nome": "generale", "perche": "file_illeggibile", "tipo": "canale"}'
FERMO_B = '04/12 19:05:02\tslack-canali\tfonte-ferma\t{"nome": "vendite", "perche": "file_illeggibile", "tipo": "canale"}'
FERMO_FILE = (
    '04/12 19:05:02\tslack-canali\tfonte-ferma\t{"nome": "vecchio", "perche": "file_illeggibile_senza_canale", '
    '"tipo": "file"}'
)
FUORI_GIORNO = (
    "04/12 19:05:01\temail\triscarico\tFUORI REGOLA: 5 elemento gia' presenti chiesti di nuovo fuori dal giro intero "
    "del giorno"
)


def test_i_canali_fermi_hanno_il_loro_nome_e_tolgono_il_conto_dal_log(tmp_path):
    ""

    c = _giro(tmp_path, [FERMO_A, FERMO_B, FERMO_A, FERMO_FILE])
    (c / "log" / "slack-canali.log").write_text(
        "── tentativo 1 · 04/12 19:04:50\n⛔ canali fermi per un file illeggibile: 2 (generale.json, vendite.json)\n",
        encoding="utf-8",
    )
    avvisi = E.esame_del_passo(c, "slack-canali")["avvisi"]
    assert [a["id"] for a in avvisi] == ["scarico-fonte-ferma"], avvisi
    W = P.GUARDIE_DEL_RUN
    assert avvisi[0]["causa"] == (
        W["ferma_canale_n"].format(n=2, nomi="generale, vendite") + " " + W["ferma_file_1"]
    ), avvisi
    assert "Riprovare non serve" in avvisi[0]["rimedio"]
    solo = _giro(tmp_path / "uno", [FERMO_A])
    assert E.esame_del_passo(solo, "slack-canali")["avvisi"][0]["causa"] == W[
        "ferma_canale_1"
    ].format(nome="generale")




FERMA_DIRETTA = (
    '04/12 19:05:02\tslack-canali\tfonte-ferma\t{"id": "D0FINTO1", "nome": "una conversazione diretta", '
    '"perche": "file_illeggibile", "tipo": "diretta"}'
)
FERMA_DIRETTA_2 = FERMA_DIRETTA.replace("D0FINTO1", "G0FINTO2")
FERMA_DIRETTA_FILE = (
    '04/12 19:05:02\tslack-canali\tfonte-ferma\t{"nome": "una conversazione diretta", '
    '"perche": "file_illeggibile_senza_canale", "tipo": "diretta"}'
)
FERMA_DIRETTA_COL_NOME = FERMA_DIRETTA.replace("una conversazione diretta", "Nome Finto Persona")


def test_una_conversazione_diretta_ferma_si_vede_senza_nome_e_senza_id(tmp_path):
    ""

    W = P.GUARDIE_DEL_RUN
    c = _giro(tmp_path, [FERMO_A, FERMA_DIRETTA, FERMA_DIRETTA_2, FERMA_DIRETTA_FILE])
    avvisi = E.esame_del_passo(c, "slack-canali")["avvisi"]
    assert [a["id"] for a in avvisi] == ["scarico-fonte-ferma"], avvisi
    assert avvisi[0]["causa"] == " ".join(
        (
            W["ferma_canale_1"].format(nome="generale"),
            W["ferma_diretta_n"].format(n=2),
            W["ferma_file_1"],
        )
    ), avvisi
    for x in ("D0FINTO1", "G0FINTO2"):
        assert x not in avvisi[0]["causa"]
    uno = _giro(tmp_path / "una", [FERMA_DIRETTA_COL_NOME])
    causa = E.esame_del_passo(uno, "slack-canali")["avvisi"][0]["causa"]
    assert causa == W["ferma_diretta_1"] and "Nome Finto" not in causa, causa


def test_il_riscarico_fuori_dal_giro_intero_del_giorno_si_vede(tmp_path):
    c = _giro(tmp_path, [FUORI_GIORNO])
    avvisi = E.esame_del_passo(c, "email")["avvisi"]
    assert [a["id"] for a in avvisi] == ["scarico-fuori-regola"], avvisi
    assert avvisi[0]["causa"] == P.GUARDIE_DEL_RUN["scarico_fuori_regola_giorno_n"].format(
        n=5, unita=P.UNITA_LAVORO["elemento"][1]
    )


def test_la_pagina_del_run_mostra_avvisi_e_schede_sparite(app, tmp_path):
    c = _giro(tmp_path, [PERDITA, SCHEDE])
    av = app._leggi_giro(c, "email,slack", True, "tutto")
    email = next(p for p in av["passi"] if p["id"] == "email")
    assert [a["id"] for a in email.get("avvisi", [])] == ["scarico-perdita"], email
    run = av.get("diagnosi_run") or []
    assert [(r["stadio"], r["diagnosi"]["id"]) for r in run] == [
        ("schede-sparite", "schede-sparite-dopo-il-run")
    ]
    causa = run[0]["diagnosi"]["causa"]
    assert causa == P.GUARDIE_DEL_RUN["schede_n"].format(n=2), causa
    _senza_percorsi(causa)





def test_lo_stadio_rimesso_riprende_con_parole_dell_app_senza_percorsi(app):
    ""

    righe = [
        "19:09:00 INFO RUNNING: L3 Extract Relationships (xs-l3-extract-relationships.py --abbonamento)",
        "19:10:00 INFO   OK in 61.0s",
        RIGA_RIMESSA,
    ]
    a = app._leggi_orchestratore(righe, "tutto", None)
    passo = next(p for p in a["passi"] if p["id"] == "l3_extract_rel")
    W = P.GUARDIE_DEL_RUN
    assert passo["stato"] == "riprende", passo
    assert passo["nota"] == W["rimesso"].format(cosa=W["cosa_voci_n"].format(n=4, prima=6)), passo
    _senza_percorsi(passo["nota"])


def test_lo_stadio_fermo_dalla_porta_dice_perche_e_ha_la_cura(app):
    ""

    righe = [
        "19:00:00 INFO RUNNING: L3 Extract Relationships (xs-l3-extract-relationships.py --abbonamento)",
        "19:05:00 ERROR   PORTA CHIUSA (exit 1) dopo 300.0 s: il file non e' sceso, e' rimasto com'era",
        "19:05:00 ERROR ⛔ 'L3 Extract Relationships' non ha chiuso dopo 1 tentativi",
        "19:30:00 INFO Esito: Pipeline FALLITA — morti: l3_extract_rel (18/42 eseguiti) (exit 1)",
    ]
    a = app._leggi_orchestratore(righe, "tutto", None)
    passo = next(p for p in a["passi"] if p["id"] == "l3_extract_rel")
    assert passo["nota"] == P.GUARDIE_DEL_RUN["porta"], passo
    assert passo.get("diagnosi", {}).get("id") == "porta-chiusa", passo


@pytest.mark.parametrize(
    ("cosa", "attesa"),
    [
        ("4 righe in meno (6 → 2)", ("cosa_righe_n", {"n": 4, "prima": 6})),
        ("1 righe in meno (6 → 5), 2 colonne perse (a, b)", None),
        ("3 file in meno (9 → 6)", ("cosa_file_n", {"n": 3, "prima": 9})),
        ("non c'è più", ("cosa_tutto", {})),

        ("3 voci in meno nella sezione persone (3 → 0)", ("cosa_voci_n", {"n": 3, "prima": 3})),
        (
            "1 colonne con valori svuotati (quote 5 valori svuotati (6 → 1 pieni))",
            ("cosa_svuotate_1", {}),
        ),
        ("4 righe in meno (6 → 2), senza dichiararlo", ("cosa_righe_n", {"n": 4, "prima": 6})),
    ],
)
def test_ogni_forma_della_perdita_ha_le_sue_parole(app, cosa, attesa):
    W = P.GUARDIE_DEL_RUN
    detto = app._cosa_della_guardia(cosa, W)
    if attesa is None:
        assert detto == W["cosa_righe_1"].format(prima=6) + W["cosa_e"] + W[
            "cosa_colonne_n"
        ].format(n=2)
    else:
        assert detto == W[attesa[0]].format(**attesa[1])
    _senza_percorsi(detto)




PORTA_F1 = (
    "19:05:00 ERROR   RIPRENDE AL GIRO DOPO (exit 1) dopo 300.0 s: L3 Extract Relationships voleva lasciare "
    "l3/nlp/relationship-facts.parquet con 4 righe su 10 in meno: PORTA CHIUSA, il file e' rimasto com'era. Si rifa' "
    "al giro dopo"
)
EVENTS_F1 = (
    "19:01:00 ERROR   RIPRENDE AL GIRO DOPO (exit 0) dopo 60.0 s: righe di events.db scese (events 10 -> 5): rimessa "
    "la copia di prima dello stadio. Si rifa' al giro dopo"
)
RIPETUTA_F1 = (
    "19:10:00 ERROR   RIPRENDE AL GIRO DOPO (exit 0) dopo 61.0 s: L3 Extract Relationships perde "
    "l3/nlp/relationship-facts.parquet a ogni giro: serve una correzione (3 giri di fila). L3 Extract Relationships "
    "aveva lasciato l3/nlp/relationship-facts.parquet con 4 chiavi perse (6 → 2 distinte, righe 6 → 2): rimesso "
    "com'era prima dello stadio. Si rifa' al giro dopo"
)


@pytest.mark.parametrize(
    ("riga", "chiave", "campi"),
    [
        (PORTA_F1, "porta_riprende", {"cosa": "{n} righe su {prima}"}),
        (EVENTS_F1, "events", {}),
        (RIPETUTA_F1, "ripetuta", {"n": 3}),
    ],
)
def test_le_righe_di_f1_hanno_le_parole_dell_app(app, riga, chiave, campi):
    W = P.GUARDIE_DEL_RUN
    perche = riga.split(" s: ", 1)[1]
    attesa = W[chiave]
    if chiave == "porta_riprende":
        attesa = attesa.format(cosa=W["cosa_righe_porta"].format(n=4, prima=10))
    elif campi:
        attesa = attesa.format(**campi)
    detto = app._perche_riprende(perche)
    assert detto == attesa, detto
    _senza_percorsi(detto)


def test_la_porta_senza_la_sua_riga_dice_righe_senza_numeri(app):
    ""
    W = P.GUARDIE_DEL_RUN
    perche = (
        "L3 Extract voleva lasciare il suo file con righe in meno: PORTA CHIUSA, il file e' rimasto com'era. Si rifa' "
        "al giro dopo"
    )
    assert app._perche_riprende(perche) == W["porta_riprende"].format(
        cosa=W["cosa_righe_porta_generico"]
    )


def test_il_file_lasciato_illeggibile_ha_la_sua_frase(app):
    perche = (
        "L2 Entity Map Cleanup aveva lasciato enriched/entity-map.json con non si legge più: rimesso com'era prima "
        "dello stadio. Si rifa' al giro dopo"
    )
    assert app._perche_riprende(perche) == P.GUARDIE_DEL_RUN["rimesso_illeggibile"]



CHIUSO_MA = (
    "19:01:00 ERROR ⛔ FERMATA DI LINEA: RQV4 Event Backfill ha chiuso ma righe di events.db scese (events 50 -> 10) "
    "e la copia non si rimette: gli stadi che leggono la sua uscita non partono"
)


def test_events_db_senza_copia_e_rosso_nella_pagina_e_ha_la_sua_cura(app):
    righe = [
        "19:00:00 INFO RUNNING: RQV4 Event Backfill (rq-05-backfill-events.py)",
        "19:01:00 INFO   OK in 60.0s",
        CHIUSO_MA,
        "19:30:00 INFO Esito: Pipeline FALLITA — morti: rqv4_backfill (30/42 eseguiti) (exit 1)",
    ]
    stadi = E.diagnosi_della_rilettura(righe)
    d = next(s["diagnosi"] for s in stadi if s["stadio"] == "RQV4 Event Backfill")
    assert d["id"] == "events-db-non-rimesso", d
    a = app._leggi_orchestratore(righe, "tutto", None)
    passo = next(p for p in a["passi"] if p["id"] == "rqv4_backfill")
    assert passo["stato"] == "fallito" and passo["nota"] == P.GUARDIE_DEL_RUN["chiuso_ma"], passo
    assert passo.get("diagnosi", {}).get("id") == "events-db-non-rimesso", passo


def test_la_porta_con_la_riga_del_morto_prima_riprende_nella_pagina(app):
    ""

    righe = [
        "19:00:00 INFO RUNNING: L3 Extract Relationships (xs-l3-extract-relationships.py --abbonamento)",
        "19:05:00 ERROR   PORTA CHIUSA (exit 1) dopo 300.0 s: il file non e' sceso, e' rimasto com'era",
        "19:05:00 ERROR   ⛔ 'L3 Extract Relationships' non ha chiuso dopo 1 tentativi (classe: porta_chiusa)",
        PORTA_F1,
        "19:30:00 INFO Esito: Pipeline INCOMPLETA — 41/42, saltati: l3_extract_rel (perdita_rimessa) (exit 2)",
    ]
    a = app._leggi_orchestratore(righe, "tutto", None)
    passo = next(p for p in a["passi"] if p["id"] == "l3_extract_rel")
    assert passo["stato"] == "riprende" and "diagnosi" not in passo, passo


def test_le_schede_non_controllate_per_la_guardia_spenta_si_vedono(tmp_path):
    ""
    c = _giro(
        tmp_path,
        ["04/12 21:00:00\tschede-sparite\tnon controllate\tguardia spenta: OSError: disco"],
    )
    run = E.avvisi_del_run(c)
    assert [r["diagnosi"]["id"] for r in run] == ["schede-non-controllate"], run

    altro = _giro(
        tmp_path / "k2",
        [
            "04/12 21:00:00\tschede-sparite\tnon controllate\tla copia kb.tar.gz non ha l'elenco dei file"
        ],
    )
    assert E.avvisi_del_run(altro) == []


def test_la_porta_che_riprende_non_e_un_morto_e_la_perdita_ripetuta_copre_la_guardia():
    ""


    righe = _rilettura(
        "19:00:00 INFO RUNNING: L3 Extract Relationships (xs-l3-extract-relationships.py --abbonamento)",
        "19:05:00 ERROR   PORTA CHIUSA (exit 1) dopo 300.0 s: il file non e' sceso, e' rimasto com'era",
        PORTA_F1,
        "19:09:00 INFO RUNNING: L3 Decay (xs-l3-decay.py)",
        "19:09:30 INFO   OK in 30.0s",
        RIPETUTA_F1,
        "19:20:00 ERROR  ⛔ completed_with_warnings (2):",
        "19:20:00 ERROR      - perdita che si ripete: L3 Extract Relationships perde l3/nlp/relationship-facts.parquet "
        "a ogni giro: serve una correzione (3 giri di fila)",
        "19:20:00 ERROR      - guardia spenta: L3 Decay (OSError: x)",
        esito="Pipeline INCOMPLETA — 40/42, saltati: l3_decay (perdita_rimessa), l3_extract_rel (perdita_rimessa), "
        "avvisi: 2 (exit 2)",
    )
    stadi = E.diagnosi_della_rilettura(righe)
    ids = [s["diagnosi"]["id"] for s in stadi]
    assert "porta-chiusa" not in ids, ids
    assert "perdita-ripetuta" in ids and "guardia-rimette" not in ids, ids
    assert "guardia-spenta" in ids and "rilettura-incompleta" not in ids, ids


def test_due_file_rimessi_e_una_frase_che_l_app_non_conosce(app):
    W = P.GUARDIE_DEL_RUN
    due = (
        "X aveva lasciato a/b.parquet con 2 righe in meno (4 → 2): rimesso com'era prima dello stadio; X aveva "
        "lasciato c/d.json con 1 righe in meno (3 → 2): rimesso com'era prima dello stadio. Si rifa' al giro dopo"
    )
    assert app._perche_riprende(due) == W["rimessi"].format(n=2)
    assert app._perche_riprende("qualcosa di nuovo su /x/y.parquet") == W["riprende"]


def test_la_nota_e_in_inglese_con_l_app_in_inglese():
    codice = (
        "import importlib.util, sys; sys.path[:0]=['tools','tools/cross-source','tools/secondbrain']; "
        "s=importlib.util.spec_from_file_location('a','tools/secondbrain/sb-app.py'); "
        "m=importlib.util.module_from_spec(s); sys.modules['a']=m; s.loader.exec_module(m); "
        f"print(m._perche_riprende({RIGA_RIMESSA.split(' s: ', 1)[1]!r}))"
    )
    env = {**os.environ, "SB_LINGUA": "en"}
    fuori = subprocess.run(
        [sys.executable, "-B", "-c", codice],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    nota = fuori.stdout.strip().splitlines()[-1]
    assert (
        nota
        == "had lost 4 entries of 6 of what was there before, put back as it was and redone on the next run"
    )
    _senza_percorsi(nota)


def test_le_parole_hanno_le_stesse_chiavi_e_gli_stessi_segnaposto_nelle_due_lingue():
    codice = (
        "import sys, json; sys.path[:0]=['tools','tools/secondbrain']; import sb_parole as P; "
        "print(json.dumps(P.GUARDIE_DEL_RUN))"
    )
    env = {**os.environ, "SB_LINGUA": "en"}
    fuori = subprocess.run(
        [sys.executable, "-B", "-c", codice],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    en = json.loads(fuori.stdout.strip().splitlines()[-1])
    it = P.GUARDIE_DEL_RUN
    assert set(en) == set(it)
    for k in it:
        assert set(re.findall(r"\{\w+\}", en[k])) == set(re.findall(r"\{\w+\}", it[k])), k

    assert en["rimesso"] != it["rimesso"] and en["scarico_perdita"] != it["scarico_perdita"]

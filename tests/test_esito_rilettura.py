""







from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import esito_rilettura as ER  # noqa: E402


def _esito(stadi, rc=2, **kw) -> ER.EsitoRilettura:
    base = {
        "schema": ER.SCHEMA,
        "modo": "ingest",
        "exit_code": rc,
        "intestazione": "Pipeline INCOMPLETA",
        "inizio": "",
        "fine": "",
        "stadi": tuple(stadi),
    }
    base.update(kw)
    return ER.EsitoRilettura(**base)


def test_il_modulo_e_quello_della_copia():
    print(ER.__file__)
    assert Path(ER.__file__).resolve() == (ROOT / "tools" / "esito_rilettura.py").resolve()


def test_il_verdetto():
    chiuso = ER.EsitoStadio("a", "chiuso")
    assert _esito([chiuso], rc=0).verdetto() == "chiuso"

    riprende = ER.EsitoStadio("l3_deep_extract", "saltato", "riprende")
    senza = ER.EsitoStadio("l3_extract", "saltato", "senza_abbonamento")
    assert _esito([chiuso, riprende, senza]).verdetto() == "chiuso_continua"

    e = _esito([chiuso], fonti_non_chiuse=("gdrive",))
    assert e.verdetto() == "chiuso_continua"
    assert "fonte:gdrive" in e.riparte_al_giro_dopo

    assert _esito([chiuso, ER.EsitoStadio("b", "morto")]).verdetto() == "non_chiuso"
    assert _esito([ER.EsitoStadio("c", "fermo", "fermata_di_linea")]).verdetto() == "non_chiuso"
    assert _esito([ER.EsitoStadio("d", "saltato", "cancello_spesa")]).verdetto() == "non_chiuso"
    assert _esito([chiuso], rc=1).verdetto() == "non_chiuso"
    assert _esito([chiuso], coda_leggibile=False).verdetto() == "non_verificabile"


def test_riprende_e_senza_abbonamento_contano_chiuso_continua_in_tutti_i_lettori(tmp_path):
    ""

    log = tmp_path / "ingest.log"
    log.write_text(
        "13:00:00 INFO Esito: Pipeline INCOMPLETA — 40/42, saltati: l3_deep_extract (riprende) — tempo "
        "(exit 2)\n",
        encoding="utf-8",
    )
    stadi = [
        ER.EsitoStadio("a", "chiuso"),
        ER.EsitoStadio("l3_deep_extract", "saltato", "riprende"),
    ]
    ER.scrivi(ER.percorso_accanto(log), _esito(stadi))
    assert ER.ingest_chiuso(log, 0) is True

    assert ER.ingest_chiuso(log, 0, tmp_path / "non-c-e.json") is True
    assert ER.riga_chiusa(
        ["x", "ingest", "tent.1", "rc=2", "10s", "", "esito=chiuso_continua"], "ingest"
    )


def test_la_linea():
    morto = ER.EsitoStadio("rq_00_weights", "morto")
    fermo = ER.EsitoStadio("rq_01_decay", "fermo", "fermata_di_linea", per_colpa_di="rq_00_weights")
    assert _esito([morto, fermo]).linea == "ferma_per_dipendenza"
    assert _esito([ER.EsitoStadio("l2_merge", "morto", critico=True)]).linea == "ferma_tutta"
    assert _esito([morto], soglia_ferma_tutto=True).linea == "ferma_tutta"
    assert _esito([ER.EsitoStadio("a", "chiuso")], rc=0).linea == "corre"


def test_chiusi_salta_solo_quello_che_ha_chiuso():
    e = _esito(
        [
            ER.EsitoStadio("a", "chiuso"),
            ER.EsitoStadio("b", "saltato", "invariato"),
            ER.EsitoStadio("c", "morto"),
            ER.EsitoStadio("d", "fermo", "fermata_di_linea"),
            ER.EsitoStadio("e", "saltato", "riprende"),
            ER.EsitoStadio("f", "saltato", "fonte_non_chiusa"),
        ]
    )
    assert e.chiusi == frozenset({"a", "b"})


def test_il_file_va_e_torna(tmp_path):
    f = tmp_path / "log" / "tutto.esito.json"
    e = _esito(
        [ER.EsitoStadio("a", "chiuso", tentativi=2, tentativi_max=2, durata_s=3.5)],
        rc=0,
        livelli=({"fase": "unione", "stato": "fatto"},),
        pid=42,
    )
    ER.scrivi(f, e)
    d = json.loads(f.read_text(encoding="utf-8"))
    assert d["calcolati"]["verdetto"] == "chiuso" and d["continua"] == []
    letto = ER.leggi(f)
    assert letto == e

    assert [p.name for p in f.parent.iterdir()] == ["tutto.esito.json"]


def test_file_mancante_o_rotto_ripiega_sulla_riga_del_log(tmp_path):
    log = tmp_path / "ingest.log"
    log.write_text(
        "vecchio\n13:00:00 INFO Esito: Pipeline FALLITA — morti: rq_00_weights (40/42 eseguiti) (exit 1)\n",
        encoding="utf-8",
    )
    rotto = tmp_path / "ingest.esito.json"
    rotto.write_text('{"schema": 1, "exit_c', encoding="utf-8")
    assert ER.leggi(rotto) is None
    e = ER.del_tentativo(log, 0, rotto)
    assert e is not None and not e.dal_file
    assert e.morti == ("rq_00_weights",) and e.verdetto() == "non_chiuso"

    rotto.write_text(json.dumps({"schema": 99, "exit_code": 0}), encoding="utf-8")
    assert ER.leggi(rotto) is None


def test_il_file_di_un_tentativo_prima_non_vale(tmp_path):
    log = tmp_path / "ingest.log"
    log.write_bytes("tent 1 «»\n13:00:00 INFO Esito: Pipeline Complete — 42/42 (exit 0)\n".encode())
    inizio = log.stat().st_size
    with log.open("a", encoding="utf-8") as fh:
        fh.write(
            "13:30:00 INFO Esito: Pipeline FALLITA — morti: l3_graph (41/42 eseguiti) (exit 1)\n"
        )
    f = tmp_path / "ingest.esito.json"
    ER.scrivi(f, _esito([ER.EsitoStadio("a", "chiuso")], rc=0))
    vecchio = f.stat().st_mtime
    os.utime(f, (vecchio - 600, vecchio - 600))
    e = ER.del_tentativo(log, inizio, f, non_prima_di=vecchio)
    assert e is not None and not e.dal_file, (
        "il file di dieci minuti prima e' del tentativo vecchio"
    )
    assert e.morti == ("l3_graph",)


def test_da_frase_legge_i_pezzi():
    f = ER.da_frase(
        "13:00 INFO Esito: Pipeline INCOMPLETA — 38/42, fonti non chiuse: gdrive, indice clickup, saltati: "
        "l3_deep_extract (non_scelto) — x · rq_01_decay (precondizione) — y, avvisi: 2 (exit 2)"
    )
    assert f["rc"] == 2
    assert f["fonti_non_chiuse"] == ["gdrive", "indice clickup"]
    assert ("l3_deep_extract", "non_scelto") in f["saltati"]
    assert f["precondizione"] == "rq_01_decay"


@pytest.mark.parametrize(
    ("campi", "atteso"),
    [
        (["t", "ingest", "tent.1", "rc=0", "5s"], True),
        (["t", "ingest", "tent.1", "rc=2", "5s"], True),
        (["t", "ingest", "tent.1", "rc=2", "5s", "stadi spariti"], False),
        (["t", "ingest", "tent.1", "rc=2", "5s", "", "esito=non_chiuso"], False),
        (["t", "ingest", "tent.1", "rc=2", "5s", "nota", "esito=chiuso_continua"], True),
        (["t", "tutto", "tent.1", "rc=0", "5s"], False),
    ],
)
def test_la_riga_del_diario(campi, atteso):
    assert ER.riga_chiusa(campi, "ingest") is atteso




DUE_FORME = [
    (
        "13:00 INFO Esito: Pipeline INCOMPLETA — 38/42, fonti non chiuse: gdrive, indice clickup, saltati: "
        "l3_deep_extract (non_scelto) — x · rq_01_decay (precondizione) — y, avvisi: 2 (exit 2)",
        "13:00 INFO Outcome: Pipeline INCOMPLETE — 38/42, sources not closed: gdrive, indice clickup, skipped: "
        "l3_deep_extract (non_scelto) — x · rq_01_decay (precondizione) — y, warnings: 2 (exit 2)",
    ),
    (
        "13:30:00 INFO Esito: Pipeline FALLITA — morti: l3_graph, rq_00 (41/42 eseguiti), fonti non chiuse: gmail",
        "13:30:00 INFO Outcome: Pipeline FAILED — dead: l3_graph, rq_00 (41/42 run), sources not closed: gmail",
    ),
    (
        "INFO Esito: Pipeline INCOMPLETA — 40/42, stadi spariti senza essere dichiarati: l3_a, l3_b, "
        "fonti non chiuse: slack",
        "INFO Outcome: Pipeline INCOMPLETE — 40/42, stages vanished without being declared: l3_a, l3_b, "
        "sources not closed: slack",
    ),
    (
        "Esito: Pipeline ESITO NON VERIFICABILE — coda dei falliti illeggibile (3/42 stadi eseguiti)",
        "Outcome: Pipeline OUTCOME NOT VERIFIABLE — failure queue unreadable (3/42 stages run)",
    ),
    ("Esito: Pipeline Complete — 42/42 (exit 0)", "Outcome: Pipeline Complete — 42/42 (exit 0)"),
]


@pytest.mark.parametrize(("italiano", "inglese"), DUE_FORME)
def test_la_frase_d_esito_si_legge_nelle_due_forme(italiano, inglese):
    it, en = ER.da_frase(italiano), ER.da_frase(inglese)
    assert it == en

    assert it["rc"] in (0, 1, 2)
    if "morti" in italiano:
        assert it["morti"] == ["l3_graph", "rq_00"] and it["rc"] == 1
    if "spariti" in italiano:
        assert it["spariti"] == ["l3_a", "l3_b"] and it["fonti_non_chiuse"] == ["slack"]
    if "NON VERIFICABILE" in italiano:
        assert it["non_verificabile"] is True and it["rc"] == 1


def test_il_log_inglese_si_legge_come_quello_italiano(tmp_path):
    for nome, riga in (("it", DUE_FORME[1][0]), ("en", DUE_FORME[1][1])):
        log = tmp_path / f"{nome}.log"
        log.write_text("vecchio\n" + riga + " (exit 1)\n", encoding="utf-8")
        e = ER.da_log(log)
        assert (
            e is not None and e.morti == ("l3_graph", "rq_00") and e.fonti_non_chiuse == ("gmail",)
        )


@pytest.mark.parametrize(
    "dettaglio",
    [
        "prima non ha chiuso tutto: L2 Entity Map Cleanup saltato (perdita_rimessa)",
        "before did not close everything: L2 Entity Map Cleanup skipped (perdita_rimessa)",
    ],
)
def test_il_cancello_per_perdite_si_legge_nelle_due_forme(dettaglio):
    e = _esito(
        [
            ER.EsitoStadio("l2_entity_map_cleanup", "saltato", "perdita_rimessa", "rimessa"),
            ER.EsitoStadio("l3_extract", "saltato", "cancello_spesa", dettaglio),
        ]
    )
    assert e.cancello_per_perdite
    altro = _esito(
        [
            ER.EsitoStadio(
                "l3_extract", "saltato", "cancello_spesa", dettaglio + "; gmail non chiusa"
            )
        ]
    )
    assert not altro.cancello_per_perdite

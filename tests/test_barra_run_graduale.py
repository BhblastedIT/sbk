""











from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))
sys.path.insert(0, str(ROOT / "tools"))

import sb_esito_run as SER  # noqa: E402
import sb_pagina_run as SPR  # noqa: E402
import sb_parole as P  # noqa: E402


def _durata(s):
    return "" if s is None else f"{int(s) // 60} min"


def _esito(fasi_extra: dict[str, dict]) -> dict:
    fasi = []
    for f in SPR.FASI_IDS:
        fase = {"id": f, "fine": "2026-12-07T11:30:00", "durata_s": 600, "esito": "fatto"}
        fase.update(fasi_extra.get(f, {}))
        fasi.append(fase)
    return {"fasi": fasi, "vivo": False}


def _barra(e, durate=None, fase_di=None):
    return SPR.barra(
        e,
        av=None,
        stadi=[],
        durate=durate or {},
        fase_di=fase_di or {},
        nome_di={},
        durata=_durata,
        adesso=0,
    )


def test_il_conto_dei_passi_conta_solo_i_fatti():


    assert SER._conto_passi([]) is None
    c = SER._conto_passi(["fatto", "fatto", "fallito", "riprende", "saltato"])
    assert c == {"chiusi": 2, "totale": 5}


def _modulo_esito():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "prova_esito_run", ROOT / "tests" / "test_secondbrain_esito_run.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_fatti_scrive_il_conto_delle_fonti_e_degli_step():
    ""
    T = _modulo_esito()
    giro = T._giro(esito="incompleto", non_chiusi_lista=["gdrive"])
    letto = T._letto(gdrive={"stato": "fallito"})
    f = T._fatti(giro=giro, letto=letto, stadi=T._stadi(l2_b="saltato", l3_c="fallito"))
    per_id = {x["id"]: x for x in f["fasi"]}
    assert per_id["scarico"]["conto"] == {"chiusi": 2, "totale": 3, "unita": "fonti"}
    assert per_id["lettura"]["conto"] == {"chiusi": 1, "totale": 1}
    assert per_id["conoscenza"]["conto"] == {"chiusi": 0, "totale": 1}


def test_durante_lo_scarico_le_fasi_dopo_sono_da_fare():
    ""

    T = _modulo_esito()
    giro = T._giro(vivo=True, fine=None, fine_intera=None, esito=None)
    letto = T._letto(
        gdrive={"stato": "da_fare", "ora": None}, ingest={"stato": "da_fare", "ora": None}
    )
    f = T._fatti(giro=giro, letto=letto, stadi={"passi": []})
    stati = [x["esito"] for x in f["fasi"]]
    assert stati[0] == "in_corso"
    assert all(s == "da_fare" for s in stati[1:]), stati


def test_lo_scarico_non_chiuso_dice_la_porzione_e_riempie_il_resto():
    e = _esito(
        {
            "scarico": {
                "esito": "non_chiuso",
                "conto": {"chiusi": 20, "totale": 21, "unita": "fonti"},
            }
        }
    )
    t = _barra(e)["tratti"][0]
    assert t["sotto"] == P.PAGINA_RUN["tratto_fonti_non_chiuse"].format(n=1, totale=21)
    assert abs(t["parte"] - 20 / 21) < 1e-9
    assert P.PAGINA_RUN["aiuto_conto_fonti"].format(chiusi=20, totale=21) in t["aiuto"]


def test_una_fase_non_chiusa_dice_gli_step():
    e = _esito({"conoscenza": {"esito": "non_chiuso", "conto": {"chiusi": 3, "totale": 11}}})
    t = next(x for x in _barra(e)["tratti"] if x["id"] == "conoscenza")
    assert t["sotto"] == P.PAGINA_RUN["tratto_non_chiusi"].format(n=8, totale=11)


def test_la_fase_in_corso_si_riempie_per_i_passi_fatti():
    e = _esito(
        {"relazioni": {"esito": "in_corso", "fine": None, "conto": {"chiusi": 2, "totale": 9}}}
    )
    t = next(x for x in _barra(e)["tratti"] if x["id"] == "relazioni")
    assert abs(t["parte"] - 2 / 9) < 1e-9


def test_fatta_piena_da_fare_e_saltata_senza_parte():
    e = _esito(
        {
            "estrazione": {"esito": "saltato", "durata_s": None},
            "grafo": {"esito": "da_fare", "durata_s": None},
        }
    )
    per_id = {x["id"]: x for x in _barra(e)["tratti"]}
    assert per_id["lettura"]["parte"] == 1.0
    assert per_id["grafo"]["parte"] is None
    assert per_id["estrazione"]["parte"] is None


def test_la_fase_saltata_resta_stretta_anche_con_una_durata_tipica_lunga():
    e = _esito({"estrazione": {"esito": "saltato", "durata_s": None}})

    b = _barra(e, durate={"l3_extract": 4 * 3600.0}, fase_di={"l3_extract": "estrazione"})
    per_id = {x["id"]: x for x in b["tratti"]}
    assert per_id["estrazione"]["stato"] == "saltato"
    assert per_id["estrazione"]["peso"] == SPR.PESO_FUORI
    assert per_id["estrazione"]["peso"] < min(
        x["peso"] for x in b["tratti"] if x["id"] != "estrazione"
    )
    assert per_id["estrazione"]["sotto"] == P.PAGINA_RUN["tratto_fuori"]

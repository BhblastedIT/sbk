""









from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import guardia_scritture as GS  # noqa: E402

CALENDARIO = {"events.parquet": "cancellati.parquet"}
COLONNE = ["id", "summary", "status"]


def _foto(**righe: int) -> dict:
    ""
    r = {f"casella-finta/{nome}.parquet": (n, list(COLONNE)) for nome, n in righe.items()}
    return {"file": sorted(r), "righe": r}


def test_gli_eventi_cancellati_e_messi_da_parte_non_sono_una_perdita():
    ""
    prima = _foto(events=5947, cancellati=1001)
    dopo = _foto(events=5933, cancellati=1019)

    assert GS.perdite_scarico(prima, dopo, CALENDARIO) == []


def test_senza_la_dichiarazione_la_guardia_conta_come_prima():
    prima = _foto(events=5947, cancellati=1001)
    dopo = _foto(events=5933, cancellati=1019)

    assert GS.perdite_scarico(prima, dopo) == [
        "casella-finta/events.parquet ha 14 righe in meno (5947 → 5933)"
    ]


def test_quello_che_il_file_accanto_non_ha_preso_resta_una_perdita():
    ""
    prima = _foto(events=5947, cancellati=1001)
    dopo = _foto(events=5917, cancellati=1019)

    assert GS.perdite_scarico(prima, dopo, CALENDARIO) == [
        "casella-finta/events.parquet ha 12 righe in meno (5947 → 5917), "
        "18 messe da parte in cancellati.parquet"
    ]


def test_il_file_accanto_nato_fra_le_due_fotografie_conta_da_zero():
    prima = _foto(events=100)
    dopo = _foto(events=97, cancellati=3)

    assert GS.perdite_scarico(prima, dopo, CALENDARIO) == []


def test_se_il_file_accanto_non_cresce_la_perdita_si_dice_tutta():
    prima = _foto(events=100, cancellati=10)
    dopo = _foto(events=95, cancellati=10)

    assert GS.perdite_scarico(prima, dopo, CALENDARIO) == [
        "casella-finta/events.parquet ha 5 righe in meno (100 → 95)"
    ]


def test_il_file_dei_cancellati_che_scende_e_una_perdita_sua():
    ""
    prima = _foto(events=100, cancellati=10)
    dopo = _foto(events=100, cancellati=7)

    assert GS.perdite_scarico(prima, dopo, CALENDARIO) == [
        "casella-finta/cancellati.parquet ha 3 righe in meno (10 → 7)"
    ]


def test_l_app_legge_ancora_il_conto_dalla_riga_con_le_messe_da_parte():
    import sb_errori

    riga = (
        "calendar: casella-finta/events.parquet ha 12 righe in meno (5947 → 5917), "
        "18 messe da parte in cancellati.parquet"
    )
    trovato = sb_errori._RE_PERSE_RIGHE.search(riga)

    assert trovato is not None
    assert (trovato["n"], trovato["prima"], trovato["dopo"]) == ("12", "5947", "5917")


def test_il_giro_dello_scarico_dichiara_il_file_che_il_calendario_scrive_davvero():
    ""

    spec = importlib.util.spec_from_file_location(
        "xs_l0_refresh_messi_da_parte", ROOT / "tools/cross-source/xs-l0-refresh.py"
    )
    giro = importlib.util.module_from_spec(spec)
    sys.modules["xs_l0_refresh_messi_da_parte"] = giro
    spec.loader.exec_module(giro)

    assert giro._MESSI_DA_PARTE["calendar"] == CALENDARIO

    scaricatore = (ROOT / "tools/calendar/ca-l0-download.py").read_text(encoding="utf-8")
    assert re.search(r'output_path\.parent / "cancellati\.parquet"', scaricatore)

    import sorgenti

    s = sorgenti.SORGENTI["calendar"]
    assert "*/events.parquet" in s.dato_in
    assert "*/cancellati.parquet" in s.dato_in

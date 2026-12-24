""

from tools.plaud import pl_riassunti as R


def test_scaletta_in_ordine_coi_minuti_e_senza_temi_vuoti():
    grezza = [
        {"start_time": 394800, "end_time": 468340, "topic": "Contratti"},
        {"start_time": 190060, "end_time": 343000, "topic": "Accessi"},
        {"start_time": 500000, "end_time": 600000, "topic": "  "},
        "rotto",
    ]
    assert R.scaletta_da(grezza) == [
        {"da_ms": 190060, "a_ms": 343000, "minuto": "3:10", "tema": "Accessi"},
        {"da_ms": 394800, "a_ms": 468340, "minuto": "6:34", "tema": "Contratti"},
    ]
    assert R.scaletta_da(None) == []

""





from __future__ import annotations

import copy
import importlib.util
import time
from pathlib import Path

import titolare as _titolare  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MOTORE = ROOT / "tools" / "secondbrain" / "sb_inspiration.py"


def _bacheca(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_INSPIRATION_RADICE", str(tmp_path))
    spec = importlib.util.spec_from_file_location(f"sb_inspiration_p2r19_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m



STORIA = [
    {
        "quando": "2026-11-01T10:00:00",
        "cosa": "importato da giro-di-prima (dati v1, inbox, dossier)",
    },
    {"quando": "2026-11-01T10:05:00", "cosa": f"parere {_titolare.T.it.di} (testo col link)"},
    {
        "quando": "2026-11-02T09:00:00",
        "cosa": "archivio v3, campi nuovi aggiunti (tipo, cattura, copia, disponibilità, contenuto visto, pareri)",
        "evento": "archivio v3",
    },
    {
        "quando": "2026-11-03T09:00:00",
        "cosa": "reimportato da giro-di-prima (dati v2)",
    },
    {"quando": "2026-11-04T09:00:00", "cosa": f"ritorno letto {_titolare.T.it.da}"},
]


def test_p2_r19_le_righe_del_meccanismo_non_si_mostrano(tmp_path, monkeypatch):
    m = _bacheca(tmp_path, monkeypatch)
    prima = copy.deepcopy(STORIA)
    vista = m._storia_vista(STORIA)
    assert [x["cosa"] for x in vista] == [
        "Le tue parole, scritte accanto al link",
        "Hai letto il ritorno",
    ]
    assert not any(
        x["cosa"] in ("Ripreso dall'archivio di prima", "Archivio aggiornato, niente tolto")
        for x in vista
    )
    assert prima == STORIA, "il dato non si tocca"


def test_p2_r19_una_storia_fatta_solo_di_meccanismo_a_vista_e_vuota(tmp_path, monkeypatch):
    m = _bacheca(tmp_path, monkeypatch)
    assert m._storia_vista([STORIA[0], STORIA[2], STORIA[3]]) == []


def test_p2_r19_le_righe_vere_restano_come_prima(tmp_path, monkeypatch):
    ""
    m = _bacheca(tmp_path, monkeypatch)
    riga = {
        "quando": "2026-11-01T11:00:00",
        "cosa": "passaggio una tantum da «capito» a «da capire», il contenuto non era visto",
    }
    vista = m._storia_vista([riga])
    assert len(vista) == 1 and vista[0]["cosa"].startswith("Rimesso fra quelli da capire")
    assert vista[0]["cosa_originale"] == riga["cosa"]

""





from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
from conftest import xs_index

_RADICE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "cu_l1_enrich_cervello", _RADICE / "tools/clickup/cu-l1-enrich.py"
)
cu = importlib.util.module_from_spec(spec)
sys.modules["cu_l1_enrich_cervello"] = cu
spec.loader.exec_module(cu)


def test_il_task_tiene_il_testo_intero_e_i_commenti_in_ordine(tmp_path):
    task = {
        "id": "t1",
        "name": "Contratto fornitore",
        "text_content": "x" * 5000,
        "status": {"status": "in corso", "type": "custom"},
        "_comments": [
            {"comment_text": "seconda risposta", "date": "1760000000000", "user": {"username": "Nomedue"}, "reply_count": 2},
            {"comment_text": "primo commento", "date": "1750000000000", "user": {"username": "Nomeuno"}, "reply_count": 1},
            {"comment_text": "", "date": "1755000000000", "user": {"username": "Vuoto"}},
        ],
    }
    f = tmp_path / "t1.json"
    f.write_text(json.dumps(task))
    r = cu.leggi_task(f)
    assert len(r["testo"]) == 5000
    assert r["commenti_testo"].index("primo commento") < r["commenti_testo"].index(
        "seconda risposta"
    )
    assert "Nomeuno] primo commento" in r["commenti_testo"] and "Vuoto" not in r["commenti_testo"]
    assert r["n_commenti"] == 3 and r["n_risposte"] == 3


def test_la_ricerca_legge_i_task_e_i_commenti(tmp_path, monkeypatch):
    dest = tmp_path / "clickup" / "processed"
    dest.mkdir(parents=True)
    pd.DataFrame(
        [
            {"task_id": "t1", "nome": "Lancio Acme", "testo": "Il piano del lancio di ottobre.",
             "commenti_testo": "[2026-10-01 Nomeuno] La data e' confermata", "creatore_nome": "Owner",
             "assegnatari": ["Nomeuno"], "lista": "Roadmap", "space": "Acme", "stato": "in corso",
             "aggiornato": "2026-10-02T10:00:00+00:00", "creato": "2026-09-01T10:00:00+00:00"},
            {"task_id": "t2", "nome": "vuoto", "testo": "", "commenti_testo": "", "creatore_nome": "",
             "assegnatari": [], "lista": "", "space": "", "stato": "", "aggiornato": "", "creato": ""},
        ]
    ).to_parquet(dest / "tasks.parquet")
    monkeypatch.setattr(xs_index, "DATA_ROOT", tmp_path)
    chunks = xs_index.chunk_clickup_tasks()
    assert len(chunks) == 1
    c = chunks[0]
    assert c.source_type == "clickup" and c.source_id == "clickup:t1:0"
    assert "La data e' confermata" in c.text and "Il piano del lancio" in c.text
    assert c.participants == "Owner, Nomeuno" and c.date == "2026-10-02"
    assert "clickup" in xs_index.ALL_SOURCES and "clickup" in xs_index.SOURCE_DIRS


def test_le_risposte_stanno_sotto_il_loro_commento(tmp_path):
    task = {
        "id": "t9",
        "name": "Fornitore",
        "_comments": [
            {
                "comment_text": "serve il preventivo",
                "date": "1760000000000",
                "user": {"username": "Nomeuno"},
                "reply_count": 1,
                "_risposte": [
                    {
                        "comment_text": "arriva domani",
                        "date": "1760000500000",
                        "user": {"username": "Nomedue"},
                    }
                ],
            }
        ],
    }
    f = tmp_path / "t9.json"
    f.write_text(json.dumps(task))
    righe = cu.leggi_task(f)["commenti_testo"].splitlines()
    assert righe[0].endswith("Nomeuno] serve il preventivo")
    assert righe[1].startswith("  ↳ [") and righe[1].endswith("Nomedue] arriva domani")


def test_i_documenti_col_testo_delle_pagine_entrano_nella_ricerca(tmp_path, monkeypatch):
    docs = tmp_path / "clickup" / "backup" / "docs"
    docs.mkdir(parents=True)
    (docs / "d1.json").write_text(
        json.dumps({"id": "d1", "name": "Piano 2027", "date_updated": "1760000000000"})
    )
    (docs / "d1.pages.json").write_text(
        json.dumps(
            {
                "_date_updated": "1760000000000",
                "pages": [
                    {"name": "Obiettivi", "content": "Crescere del 30% nei prossimi due anni, con margini migliori e piu' clienti diretti",
                     "pages": [{"name": "Dettaglio", "content": "Tre mercati nuovi"}]}
                ],
            }
        )
    )
    monkeypatch.setattr(cu, "DOCS", [docs])
    righe = cu.leggi_documenti()
    assert len(righe) == 1 and righe[0]["nome"] == "Piano 2027"
    assert "# Obiettivi" in righe[0]["testo"] and "## Dettaglio" in righe[0]["testo"]
    dest = tmp_path / "clickup" / "processed"
    dest.mkdir(parents=True)
    pd.DataFrame(righe).to_parquet(dest / "documents.parquet")
    monkeypatch.setattr(xs_index, "DATA_ROOT", tmp_path)
    chunks = xs_index._chunk_clickup_documenti()
    assert len(chunks) == 1 and chunks[0].source_id == "clickup_doc:d1:0"
    assert "Tre mercati nuovi" in chunks[0].text

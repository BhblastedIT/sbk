""









from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/plaud/pl-l1-enrich.py"


def _risultato(nome: str) -> dict:
    return {
        "source_file": nome,
        "title": nome.replace(".json", ""),
        "category": "riunione",
        "total_segments": 2,
        "segments": [

            {
                "attribution": sys.modules["pl_l1_enrich_indice"]._ETICHETTA_TITOLARE,
                "confidence": 0.9,
            },
            {"attribution": "other", "confidence": 0.9},
        ],
        "speaker_map": {},
        "calendar_match": {"event": None, "attendees": []},
        "stats": {
            sys.modules["pl_l1_enrich_indice"].CHIAVE_SEGMENTI_TITOLARE: 1,
            "other_segments": 1,
            "uncertain_segments": 0,
            "avg_confidence": 0.9,
            "needs_review": False,
        },
    }


@pytest.fixture()
def pl(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("pl_l1_enrich_indice", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pl_l1_enrich_indice"] = mod
    spec.loader.exec_module(mod)
    raw, proc = tmp_path / "raw", tmp_path / "proc"
    raw.mkdir()
    proc.mkdir()
    monkeypatch.setattr(mod, "RAW_DIR", raw)
    monkeypatch.setattr(mod, "PROC_DIR", proc)
    monkeypatch.setattr(mod, "_WATERMARK_FILE", proc / "_file_watermarks.json")
    monkeypatch.setattr(mod, "mark_last_run", lambda *_a, **_k: None)
    fatti: list[str] = []

    def finto(file_info, _cal):
        fatti.append(file_info["filename"])
        return _risultato(file_info["filename"])

    monkeypatch.setattr(mod, "process_file", finto)
    (raw / "_calendar_crossref.json").write_text("{}")
    nomi = ["a.json", "b.json"]
    for n in nomi:
        (raw / n).write_text("[]")
    analisi = {"files": [{"filename": n, "segments": 3, "category": "riunione"} for n in nomi]}
    (raw / "_speaker_analysis.json").write_text(json.dumps(analisi))

    wm = {n: (raw / n).stat().st_mtime for n in nomi}
    (proc / "_file_watermarks.json").write_text(json.dumps(wm))
    (proc / "_full_results_v2.json").write_text(json.dumps([_risultato(n) for n in nomi]))
    mod._fatti, mod._proc = fatti, proc
    return mod


def _gira(pl, monkeypatch, *argomenti):
    monkeypatch.setattr(sys, "argv", ["pl-l1-enrich.py", "full", "--incremental", *argomenti])
    pl._fatti.clear()
    pl.main()
    assert pl._fatti == [], (
        "il giro deve passare dal ramo «skipping», senza rileggere registrazioni"
    )


def _indietro(percorso: Path, secondi: int) -> None:
    t = percorso.stat().st_mtime - secondi
    os.utime(percorso, (t, t))


def test_senza_niente_di_nuovo_l_indice_vecchio_si_rifa(pl, monkeypatch):
    indice = pl._proc / "_quality_index.json"

    indice.write_text(json.dumps({"a": {"quality_score": 0.5}}))
    _indietro(indice, 86400 * 13)
    _gira(pl, monkeypatch)
    dentro = json.loads(indice.read_text())
    assert len(dentro) == 2, f"l'indice deve seguire i risultati gia' scritti, ha {sorted(dentro)}"
    assert indice.stat().st_mtime >= (pl._proc / "_full_results_v2.json").stat().st_mtime


def test_senza_niente_di_nuovo_l_indice_che_manca_si_fa(pl, monkeypatch):
    indice = pl._proc / "_quality_index.json"
    assert not indice.exists()
    _gira(pl, monkeypatch)
    assert len(json.loads(indice.read_text())) == 2


def test_l_indice_piu_nuovo_dei_risultati_non_si_tocca(pl, monkeypatch):
    indice = pl._proc / "_quality_index.json"
    indice.write_text(json.dumps({"x": {"quality_score": 0.1}}))
    _indietro(pl._proc / "_full_results_v2.json", 3600)
    prima = indice.stat().st_mtime
    _gira(pl, monkeypatch)
    assert json.loads(indice.read_text()) == {"x": {"quality_score": 0.1}}
    assert indice.stat().st_mtime == prima


def test_a_secco_l_indice_non_si_scrive(pl, monkeypatch):
    indice = pl._proc / "_quality_index.json"
    _gira(pl, monkeypatch, "--dry-run")
    assert not indice.exists()

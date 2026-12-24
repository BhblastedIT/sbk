""






from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest


SCRIPT = Path(
    os.environ.get(
        "PL_L1_SCRIPT", Path(__file__).resolve().parents[1] / "tools/plaud/pl-l1-enrich.py"
    )
)


@pytest.fixture()
def pl(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("pl_l1_enrich_prova", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pl_l1_enrich_prova"] = mod
    spec.loader.exec_module(mod)
    raw, proc = tmp_path / "raw", tmp_path / "proc"
    raw.mkdir()
    proc.mkdir()
    monkeypatch.setattr(mod, "RAW_DIR", raw)
    monkeypatch.setattr(mod, "PROC_DIR", proc)
    monkeypatch.setattr(mod, "_WATERMARK_FILE", proc / "_file_watermarks.json")
    monkeypatch.setattr(mod, "mark_last_run", lambda *_a, **_k: None)
    import sbk_config

    monkeypatch.setattr(sbk_config, "save_input_checkpoint", lambda *_a, **_k: None)
    fatti: list[str] = []

    def finto(file_info, _cal):
        fatti.append(file_info["filename"])
        fn = file_info["filename"]
        return {
            "source_file": fn,
            "title": fn.replace(".json", ""),
            "category": "riunione",
            "total_segments": 2,
            "segments": [{"attribution": mod._ETICHETTA_TITOLARE}, {"attribution": "other"}],
            "speaker_map": {},
            "calendar_match": {"event": None, "attendees": []},
            "stats": {
                mod.CHIAVE_SEGMENTI_TITOLARE: 1,
                "other_segments": 1,
                "uncertain_segments": 0,
                "avg_confidence": 0.9,
                "needs_review": False,
            },
            "versione": len(fatti),
        }

    monkeypatch.setattr(mod, "process_file", finto)
    (raw / "_calendar_crossref.json").write_text("{}")
    mod._fatti = fatti
    mod._raw, mod._proc = raw, proc
    return mod


def _elenco(pl, nomi):
    for n in nomi:
        f = pl._raw / n
        if not f.exists():
            f.write_text("[]")
    analisi = {
        "files": [
            {"filename": n, "segments": 3, "category": "riunione", "duration_min": 10} for n in nomi
        ]
    }
    (pl._raw / "_speaker_analysis.json").write_text(json.dumps(analisi))


def _gira(pl, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["pl-l1-enrich.py", "full", "--incremental"])
    pl._fatti.clear()
    pl.main()
    return json.loads((pl._proc / "_full_results_v2.json").read_text())


def test_recupera_le_registrazioni_perse_e_tiene_le_altre(pl, monkeypatch):
    _elenco(pl, ["a.json", "b.json", "c.json"])

    wm = {n: (pl._raw / n).stat().st_mtime for n in ("a.json", "b.json", "c.json")}
    (pl._proc / "_file_watermarks.json").write_text(json.dumps(wm))
    vecchio = pl.process_file({"filename": "a.json"}, {}) | {"vecchio": True}
    pl._fatti.clear()
    (pl._proc / "_full_results_v2.json").write_text(json.dumps([vecchio]))
    risultati = _gira(pl, monkeypatch)
    assert pl._fatti == ["b.json", "c.json"]
    assert [r["source_file"] for r in risultati] == ["a.json", "b.json", "c.json"]
    assert risultati[0].get("vecchio") is True, "the one that was there stays as it was"


def test_rifa_solo_la_cambiata_e_tiene_le_altre(pl, monkeypatch):
    _elenco(pl, ["a.json", "b.json", "c.json"])
    _gira(pl, monkeypatch)
    c = pl._raw / "c.json"
    os.utime(c, (c.stat().st_atime + 100, c.stat().st_mtime + 100))
    risultati = _gira(pl, monkeypatch)
    assert pl._fatti == ["c.json"]
    assert [r["source_file"] for r in risultati] == ["a.json", "b.json", "c.json"]


def test_una_registrazione_sparita_esce_dai_risultati(pl, monkeypatch):
    _elenco(pl, ["a.json", "b.json", "c.json"])
    _gira(pl, monkeypatch)
    _elenco(pl, ["a.json", "c.json"])
    a = pl._raw / "a.json"
    os.utime(a, (a.stat().st_atime + 100, a.stat().st_mtime + 100))
    risultati = _gira(pl, monkeypatch)
    assert [r["source_file"] for r in risultati] == ["a.json", "c.json"]


def test_niente_di_nuovo_non_tocca_i_risultati(pl, monkeypatch):
    _elenco(pl, ["a.json"])
    prima = _gira(pl, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["pl-l1-enrich.py", "full", "--incremental"])
    pl._fatti.clear()
    pl.main()
    assert pl._fatti == []
    assert json.loads((pl._proc / "_full_results_v2.json").read_text()) == prima


def test_una_registrazione_tolta_esce_anche_senza_altri_cambi(pl, monkeypatch):
    ""
    _elenco(pl, ["a.json", "b.json"])
    _gira(pl, monkeypatch)
    _elenco(pl, ["a.json"])
    risultati = _gira(pl, monkeypatch)
    assert pl._fatti == []
    assert [r["source_file"] for r in risultati] == ["a.json"]

""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import sbk_config as cfg  # noqa: E402


def _workspace(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    spazio_uno = tmp_path / "attio" / "transcripts"
    secondo = tmp_path / "attio-secondo" / "transcripts"
    for d, nomi in ((spazio_uno, ["a.json", "_attio_tactiq_mapping.json"]), (secondo, ["b.json"])):
        d.mkdir(parents=True)
        for n in nomi:
            (d / n).write_text("{}")
    monkeypatch.setattr(cfg, "ATTIO_TRANSCRIPTS_DIR", spazio_uno)
    monkeypatch.setattr(cfg, "ATTIO_TRANSCRIPTS_DIRS", [spazio_uno, secondo])
    return spazio_uno, secondo


def test_legge_tutti_i_workspace_senza_file_di_servizio(tmp_path, monkeypatch):
    spazio_uno, secondo = _workspace(tmp_path, monkeypatch)
    assert cfg.attio_transcript_files() == [spazio_uno / "a.json", secondo / "b.json"]
    assert cfg.attio_transcript_files(spazio_uno) == [spazio_uno / "a.json", secondo / "b.json"]


def test_cartella_finta_legge_solo_se_stessa(tmp_path, monkeypatch):
    _workspace(tmp_path, monkeypatch)
    finta = tmp_path / "finta"
    finta.mkdir()
    (finta / "c.json").write_text("{}")
    assert cfg.attio_transcript_files(finta) == [finta / "c.json"]


def test_percorso_per_id_cerca_in_ogni_workspace(tmp_path, monkeypatch):
    spazio_uno, secondo = _workspace(tmp_path, monkeypatch)
    assert cfg.attio_transcript_path("b") == secondo / "b.json"
    assert cfg.attio_transcript_path("a") == spazio_uno / "a.json"
    assert cfg.attio_transcript_path("manca") == spazio_uno / "manca.json"

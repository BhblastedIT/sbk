""





from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "sb_backup_esito",
    Path(__file__).resolve().parents[1] / "tools" / "infrastructure" / "sb-backup.py",
)
sbb = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sbb)

GIB = 1024**3


class _Disco:
    def __init__(self, total: int, free: int):
        self.total, self.free, self.used = total, free, total - free


@pytest.fixture
def esiti(monkeypatch):
    visti: list[tuple[str, str]] = []
    monkeypatch.setattr(sbb, "_esito", lambda o, d="": visti.append((o, d)))
    return visti


def test_spazio_richiesto_e_la_stessa_aritmetica_della_guardia():

    assert sbb._spazio_richiesto(1858 * GIB, 200 * GIB, 0.8) == 360 * GIB

    need = sbb._spazio_richiesto(1858 * GIB, 1 * GIB, 0.8)
    assert need == 1 * GIB + int(1858 * GIB * sbb.MIN_FREE_PERCENT)


def test_guardia_spazio_dichiara_failed_coi_numeri(tmp_path, monkeypatch, esiti):
    monkeypatch.setattr(sbb, "_estimate_sources", lambda s, w=False: (200 * GIB, []))
    monkeypatch.setattr("shutil.disk_usage", lambda p: _Disco(1858 * GIB, 81 * GIB))
    assert sbb.do_backup(destination=tmp_path / "dest") is None
    assert esiti == [
        (
            "failed",
            "not enough free disk: 81.0 GiB free, guard needs 360.0 GiB (raw estimate 200.0 GiB)",
        )
    ]


def test_backup_con_illeggibili_resta_scritto_ma_dichiara_failed(tmp_path, monkeypatch, esiti):
    ""








    src = tmp_path / "sbk-data"
    src.mkdir()
    (src / "buono.txt").write_text("dati")
    chiuso = src / "chiuso.txt"
    chiuso.write_text("non si legge")
    os.chmod(chiuso, 0)
    try:
        monkeypatch.setattr(sbb, "DATA_ROOT", src)
        monkeypatch.setattr(sbb, "SOURCES", [("sbk-data", src)])
        monkeypatch.setattr(sbb, "TRANSCRIPT_SOURCE", ("transcripts", tmp_path / "nessuno"))
        monkeypatch.setattr("shutil.disk_usage", lambda p: _Disco(1000 * GIB, 500 * GIB))
        dest = tmp_path / "dest"
        archivio = sbb.do_backup(destination=dest, encrypt=False)
    finally:
        os.chmod(chiuso, 0o600)
    assert archivio is not None and archivio.exists()
    assert len(esiti) == 1
    esito, dettaglio = esiti[0]
    assert esito == "failed"
    assert "1 files, 1 unreadable" in dettaglio
    assert "1 file illeggibili" in dettaglio
    manifest = json.loads(Path(str(archivio) + ".manifest.json").read_text())
    assert manifest["totals"]["unreadable"] == 1
    assert manifest["sources"]["sbk-data"]["unreadable"] == 1


def test_verifica_fallita_dichiara_failed(tmp_path, monkeypatch, esiti):
    src = tmp_path / "sbk-data"
    src.mkdir()
    (src / "a.txt").write_text("x")
    monkeypatch.setattr(sbb, "DATA_ROOT", src)
    monkeypatch.setattr(sbb, "SOURCES", [("sbk-data", src)])
    monkeypatch.setattr(sbb, "TRANSCRIPT_SOURCE", ("transcripts", tmp_path / "nessuno"))
    monkeypatch.setattr("shutil.disk_usage", lambda p: _Disco(1000 * GIB, 500 * GIB))
    monkeypatch.setattr(sbb, "_verify_archive_gzip", lambda p: False)
    assert sbb.do_backup(destination=tmp_path / "dest", encrypt=False) is None
    assert esiti and esiti[-1][0] == "failed"
    assert esiti[-1][1].startswith("integrity check failed")


def test_dry_run_dichiara_nothing(tmp_path, monkeypatch, esiti):
    src = tmp_path / "sbk-data"
    src.mkdir()
    monkeypatch.setattr(sbb, "DATA_ROOT", src)
    monkeypatch.setattr(sbb, "SOURCES", [("sbk-data", src)])
    monkeypatch.setattr(sbb, "TRANSCRIPT_SOURCE", ("transcripts", tmp_path / "nessuno"))
    assert sbb.do_backup(destination=tmp_path / "dest", dry_run=True) is None
    assert esiti == [("nothing", "dry run")]


def test_riepilogo_ok():
    assert sbb._riepilogo_ok(54.5, 1483862, 42, 0) == "54.5 GiB, 1483862 files, 42 unreadable"
    assert sbb._riepilogo_ok(1.0, 3, 0, 2).endswith("0 unreadable, 2 vanished")

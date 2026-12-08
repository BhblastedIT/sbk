""






from __future__ import annotations

import json
import sys
import types

import pytest

from tools.plaud import pl_plan, pl_raw


def _scrivi(tmp_path, nome, dati):
    (tmp_path / nome).write_text(json.dumps(dati), encoding="utf-8")
    return nome


def test_lista_di_segmenti(tmp_path):
    segs = [{"speaker": "Speaker 1", "content": "ciao"}]
    assert pl_raw.load_raw_segments(_scrivi(tmp_path, "a.json", segs), raw_dir=tmp_path) == segs


@pytest.mark.parametrize("chiave", ["segments", "transcript"])
def test_dizionario_con_segmenti(tmp_path, chiave):
    segs = [{"speaker": "Speaker 2", "content": "x"}]
    nome = _scrivi(tmp_path, "b.json", {chiave: segs})
    assert pl_raw.load_raw_segments(nome, raw_dir=tmp_path) == segs


def test_dizionario_senza_segmenti_da_lista_vuota(tmp_path):

    nome = _scrivi(tmp_path, "c.json", {"trans_result": [{"speaker": "S"}]})
    assert pl_raw.load_raw_segments(nome, raw_dir=tmp_path) == []


def test_file_che_manca(tmp_path):
    with pytest.raises(FileNotFoundError):
        pl_raw.load_raw_segments("manca.json", raw_dir=tmp_path)


def test_cartella_predefinita_quella_di_sbk_config(monkeypatch, tmp_path):
    finto = types.ModuleType("sbk_config")
    finto.PLAUD_DIR = tmp_path
    monkeypatch.setitem(sys.modules, "sbk_config", finto)
    segs = [{"speaker": "S", "content": "y"}]
    assert pl_raw.load_raw_segments(_scrivi(tmp_path, "d.json", segs)) == segs


def test_pl_plan_legge_con_pl_raw(monkeypatch, tmp_path):
    finto = types.ModuleType("sbk_config")
    finto.PLAUD_DIR = tmp_path
    monkeypatch.setitem(sys.modules, "sbk_config", finto)
    segs = [{"speaker": "S", "content": "z"}]
    assert pl_plan._load_raw_segments(_scrivi(tmp_path, "e.json", {"segments": segs})) == segs


@pytest.fixture
def indice_finto(monkeypatch):
    chiamate = []
    finto = types.ModuleType("pl_name_index")

    def load_or_build():
        chiamate.append(1)
        if finto.rompi:
            raise RuntimeError("KB assente")
        return {"indice": "finto"}

    finto.rompi = False
    finto.load_or_build = load_or_build
    monkeypatch.setitem(sys.modules, "tools.plaud.pl_name_index", finto)
    monkeypatch.setitem(sys.modules, "pl_name_index", finto)
    pl_raw.reset_name_index_cache()
    yield finto, chiamate
    pl_raw.reset_name_index_cache()


def test_indice_dei_nomi_costruito_una_volta(indice_finto):
    _, chiamate = indice_finto
    assert pl_raw.get_name_index() == {"indice": "finto"}
    assert pl_raw.get_name_index() == {"indice": "finto"}
    assert len(chiamate) == 1


def test_indice_dei_nomi_a_tentativo(indice_finto):
    finto, chiamate = indice_finto
    finto.rompi = True
    assert pl_raw.get_name_index() is None
    assert pl_raw.get_name_index() is None
    assert len(chiamate) == 1
    pl_raw.reset_name_index_cache()
    finto.rompi = False
    assert pl_raw.get_name_index() == {"indice": "finto"}

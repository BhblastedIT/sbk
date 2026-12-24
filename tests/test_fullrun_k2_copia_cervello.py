""








from __future__ import annotations

import importlib.util
import os
import sys
import tarfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
CS = ROOT / "tools" / "cross-source"


def _carica(nome, percorso):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def giro(tmp_path, monkeypatch):
    mod = _carica("xs_l0_refresh_k2_copia", CS / "xs-l0-refresh.py")
    dati = tmp_path / "dati"
    (dati / "knowledge" / "entities" / "person").mkdir(parents=True)
    (dati / "knowledge" / "entities" / "person" / "person_0001.json").write_text(
        '{"canonical_name": "Nomefinto"}'
    )
    (dati / "knowledge" / "meta").mkdir()
    (dati / "knowledge" / "meta" / "last-extraction.json").write_text("{}")
    monkeypatch.setattr(mod, "DATA_ROOT", dati)
    monkeypatch.setattr(mod, "COPIE_DEL_CERVELLO", tmp_path / "copie")
    (tmp_path / "diario").mkdir()
    mod._dati = dati
    mod._diario = tmp_path / "diario"
    return mod


def _righe(diario: Path) -> list[list[str]]:
    return [r.split("\t") for r in (diario / "esiti.tsv").read_text().splitlines()]


def test_il_cervello_uguale_non_si_ricopia(giro, tmp_path):
    assert giro.backup_kb(giro._diario)
    (prima,) = list((tmp_path / "copie").glob("knowledge-*.tar.gz"))
    assert giro.leggi_elenco(prima) is not None, "next to the tar there is the list of files"
    os.utime(prima, (time.time() - 3 * 86400, time.time() - 3 * 86400))
    assert giro.backup_kb(giro._diario)
    assert list((tmp_path / "copie").glob("knowledge-*.tar.gz")) == [prima], "no new tar"
    assert _righe(giro._diario)[-1][1:] == ["backup-kb", "rc=0", f"riusa {prima.name}"]
    assert time.time() - prima.stat().st_mtime < 60, "the reused copy covers the brain of now"
    assert prima == giro.ULTIMA_COPIA


def test_il_cervello_cambiato_si_ricopia_e_la_prima_copia_resta(giro, tmp_path):
    assert giro.backup_kb(giro._diario)
    (prima,) = list((tmp_path / "copie").glob("knowledge-*.tar.gz"))
    (giro._dati / "knowledge" / "entities" / "person" / "person_0002.json").write_text("{}")
    assert giro.backup_kb(giro._diario)
    copie = sorted((tmp_path / "copie").glob("knowledge-*.tar.gz"))
    assert len(copie) == 2 and prima in copie, (
        "in the same minute the second copy does not take the place of the first"
    )
    nuova = next(c for c in copie if c != prima)
    with tarfile.open(nuova) as t:
        assert "knowledge/entities/person/person_0002.json" in t.getnames()
    assert nuova == giro.ULTIMA_COPIA
    assert _righe(giro._diario)[-1][1:] == ["backup-kb", "rc=0", nuova.name]


def test_l_elenco_non_si_confonde_con_una_copia(giro, tmp_path):
    ""
    giro.backup_kb(giro._diario)
    assert not any(
        p.name.endswith(".tar.gz") and "elenco" in p.name for p in (tmp_path / "copie").iterdir()
    )
    rip = _carica("sb_kb_ripara_k2", ROOT / "tools" / "util" / "sb-kb-ripara.py")
    assert rip.tar_piu_recente([tmp_path / "copie"]).name.endswith("-pre-ingest.tar.gz")


@pytest.fixture()
def xpr(tmp_path, monkeypatch):
    mod = _carica("xpr_k2_copia", CS / "xs-pipeline-run.py")
    (tmp_path / "knowledge" / "entities").mkdir(parents=True)
    (tmp_path / "knowledge" / "entities" / "a.json").write_text("{}")
    monkeypatch.setattr(mod, "DATA_ROOT", tmp_path)
    return mod


def _blocchi(xpr, monkeypatch, quando: float) -> dict:
    monkeypatch.setattr(xpr, "_tar_dello_store", lambda: (quando, "/copie/knowledge-finto.tar.gz"))

    monkeypatch.setattr(
        xpr,
        "perimetro",
        lambda modo: [p for p in xpr.CATENA if p.precondizioni == ("tar_dello_store",)][:1],
    )
    monkeypatch.setattr(xpr, "_ingressi_fermi", lambda dentro: [])
    blocchi, _avvisi = xpr.precondizioni("tutto")
    return blocchi


def test_la_rete_vuole_una_copia_piu_recente_dell_ultima_scrittura(xpr, tmp_path, monkeypatch):
    adesso = time.time()
    os.utime(tmp_path / "knowledge" / "entities" / "a.json", (adesso - 3600, adesso - 3600))
    os.utime(tmp_path / "knowledge" / "entities", (adesso - 3600, adesso - 3600))
    os.utime(tmp_path / "knowledge", (adesso - 3600, adesso - 3600))
    assert "tar_dello_store" not in _blocchi(xpr, monkeypatch, adesso - 60), (
        "copy after the last write: passes"
    )
    blocco = _blocchi(xpr, monkeypatch, adesso - 2 * 86400)
    assert "older than the last write" in blocco["tar_dello_store"], (
        "copy from two days before: no"
    )
    assert xpr.CURA_COPIA in blocco["tar_dello_store"]


def test_un_file_tolto_dal_cervello_conta_come_scrittura(xpr, tmp_path, monkeypatch):
    adesso = time.time()
    for p in (
        tmp_path / "knowledge" / "entities" / "a.json",
        tmp_path / "knowledge" / "entities",
        tmp_path / "knowledge",
    ):
        os.utime(p, (adesso - 3600, adesso - 3600))
    quando = adesso - 60
    (tmp_path / "knowledge" / "entities" / "a.json").rename(tmp_path / "fuori.json")
    assert xpr._ultima_scrittura_del_cervello() > quando


class _GiroFinto:
    ""

    SUFFISSO_ELENCO = ".elenco.tsv.gz"

    def __init__(self, copie: Path):
        self.copie = copie
        self.righe: list[tuple] = []

    def _esito(self, _esiti, *campi):
        self.righe.append(campi)

    def backup_kb(self, _cartella):
        self.copie.mkdir(exist_ok=True)
        rotta = self.copie / "knowledge-20261204-1800-pre-ingest.tar.gz"
        rotta.write_bytes(b"non e' un gzip")
        (self.copie / (rotta.name + self.SUFFISSO_ELENCO)).write_bytes(b"x")
        (
            self.copie
            / ("knowledge-20261204-1801-pre-ingest.tar.gz" + self.SUFFISSO_ELENCO + ".parziale")
        ).write_bytes(b"x")
        raise KeyboardInterrupt


def test_la_ripresa_mette_da_parte_anche_l_elenco_della_copia_rotta(tmp_path):
    rip = _carica("sb_ripresa_k2", ROOT / "tools" / "secondbrain" / "sb_ripresa.py")
    copie = tmp_path / "copie"
    finto = _GiroFinto(copie)
    with pytest.raises(KeyboardInterrupt):
        rip.copia_del_cervello(finto, tmp_path, copie)
    nomi = sorted(p.name for p in copie.iterdir())
    assert "knowledge-20261204-1800-pre-ingest.tar.gz.interrotta" in nomi
    assert "knowledge-20261204-1800-pre-ingest.tar.gz.interrotta.elenco.tsv.gz" in nomi
    assert not any(n.endswith(".tar.gz.elenco.tsv.gz") and "interrotta" not in n for n in nomi)
    assert (
        "backup-kb",
        "elenco a metà",
        "knowledge-20261204-1801-pre-ingest.tar.gz.elenco.tsv.gz.parziale",
    ) in finto.righe

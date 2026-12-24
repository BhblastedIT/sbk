""









from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
for _p in (str(TOOLS), str(TOOLS / "cross-source")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _carica(nome: str, percorso: Path):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def ddb(tmp_path, monkeypatch):
    mod = _carica("xs_l2_duckdb_setup_elenco", TOOLS / "cross-source" / "xs-l2-duckdb-setup.py")
    monkeypatch.setattr(mod, "DATA_ROOT", tmp_path)
    return mod


def _elenco_di_prima(mod) -> list[Path]:
    ""
    out = []
    for p in sorted(mod.DATA_ROOT.rglob("*.parquet")):
        rel = p.relative_to(mod.DATA_ROOT).parts
        if rel and rel[0] in mod._NON_DATO:
            continue
        if "test-fixtures" in rel or any(c in rel[:-1] for c in mod._CARTELLE_FUORI):
            continue
        out.append(p)
    return out


def _file(p: Path) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"PAR1")
    return p


def _albero(radice: Path) -> None:
    ""
    _file(radice / "cima.parquet")
    _file(radice / "whatsapp" / "processed" / "chat-texts.parquet")
    _file(radice / "a" / "b" / "c" / "profondo.parquet")
    _file(radice / "a" / "non-parquet.json")

    for escluso in ("work", "docs", "secrets", "runtime", "system"):
        _file(radice / escluso / "x" / "dentro.parquet")
        _file(radice / "l2" / escluso / "resta.parquet")
    _file(radice / "system-health" / "misure.parquet")

    _file(radice / "l3" / "test-fixtures" / "finto.parquet")
    _file(radice / "l3" / "deep-facts-deposito" / "vecchio.parquet")
    _file(radice / "l3" / "deep-responses-deposito" / "x" / "vecchio.parquet")
    _file(radice / "l2" / ".uscite" / "uscito.parquet")

    _file(radice / "l3" / "deep-facts-deposito.parquet")

    _file(radice / "l3" / "dataset.parquet" / "part-0.parquet")

    altrove = radice.parent / f"{radice.name}-altrove"
    _file(altrove / "fuori.parquet")
    (radice / "l3" / "link-file.parquet").symlink_to(radice / "cima.parquet")
    (radice / "l3" / "link-cartella").symlink_to(altrove, target_is_directory=True)
    (radice / "l3" / "link-cartella.parquet").symlink_to(altrove, target_is_directory=True)
    (radice / "l3" / "rotto.parquet").symlink_to(radice / "non-esiste.parquet")


def test_l_elenco_e_lo_stesso_della_versione_di_prima(tmp_path, ddb):
    radice = tmp_path / "dati"
    radice.mkdir()
    ddb.DATA_ROOT = radice
    _albero(radice)

    nuovo = ddb.find_all_parquets()
    prima = _elenco_di_prima(ddb)

    assert nuovo == prima

    rel = {p.relative_to(radice).as_posix() for p in nuovo}
    assert "cima.parquet" in rel and "a/b/c/profondo.parquet" in rel
    assert "l2/work/resta.parquet" in rel and "system-health/misure.parquet" in rel
    assert "l3/dataset.parquet" in rel and "l3/dataset.parquet/part-0.parquet" in rel
    assert "l3/deep-facts-deposito.parquet" in rel and "l3/rotto.parquet" in rel
    assert not any(r.startswith(("work/", "docs/", "system/", "secrets/", "runtime/")) for r in rel)
    assert not any("test-fixtures" in r or ".uscite" in r or "deposito/" in r for r in rel)


def test_la_camminata_non_entra_negli_alberi_esclusi(tmp_path, ddb, monkeypatch):
    ""
    radice = tmp_path / "dati"
    radice.mkdir()
    ddb.DATA_ROOT = radice
    _albero(radice)

    for i in range(50):
        _file(radice / "work" / f"sessione-{i}" / "x" / f"f{i}.parquet")

    visitate: list[str] = []
    vero_walk = os.walk

    def walk_che_registra(top, *a, **k):
        for cartella, sotto, file in vero_walk(top, *a, **k):
            visitate.append(os.path.relpath(cartella, radice))
            yield cartella, sotto, file

    monkeypatch.setattr(ddb.os, "walk", walk_che_registra)
    ddb.find_all_parquets()

    assert visitate, "la camminata non e' partita"
    prime = {v.split(os.sep)[0] for v in visitate}
    assert not prime & {"work", "docs", "secrets", "runtime", "system"}
    assert not any(
        p in v.split(os.sep)
        for v in visitate
        for p in ("test-fixtures", ".uscite", "deep-facts-deposito", "deep-responses-deposito")
    )
    assert not any("link-cartella" in v for v in visitate), "i link a cartella non si seguono"

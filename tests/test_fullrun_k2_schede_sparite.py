""








from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def _carica(nome, percorso):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def banco(tmp_path, monkeypatch):
    giro = _carica("xs_l0_refresh_k2_sparite", ROOT / "tools" / "cross-source" / "xs-l0-refresh.py")
    full = _carica("sb_full_k2_sparite", ROOT / "tools" / "secondbrain" / "sb-full.py")
    dati = tmp_path / "dati"
    persone = dati / "knowledge" / "entities" / "person"
    persone.mkdir(parents=True)
    for i in range(3):
        (persone / f"person_000{i}.json").write_text("{}")
    (persone / ".backup").mkdir()
    (persone / ".backup" / "person_0000.json.20261201-000000").write_text("{}")
    monkeypatch.setattr(giro, "DATA_ROOT", dati)
    monkeypatch.setattr(giro, "COPIE_DEL_CERVELLO", tmp_path / "copie")
    run = tmp_path / "run"
    run.mkdir()
    assert giro.backup_kb(run)
    return giro, full, run, persone


def _righe(run: Path) -> list[list[str]]:
    return [r.split("\t")[1:] for r in (run / "esiti.tsv").read_text().splitlines()]


def test_la_scheda_sparita_si_dice_col_comando_e_non_si_rimette(banco):
    giro, full, run, persone = banco
    (persone / "person_0001.json").rename(persone.parent.parent.parent / "fuori.json")
    assert full.schede_sparite(giro, run) == ["person_0001"]
    riga = _righe(run)[-1]
    assert riga[:3] == ["schede-sparite", "1 schede", "person_0001"]
    assert "sb-kb-ripara.py --entita <id> --da" in riga[-1] and str(giro.ULTIMA_COPIA) in riga[-1]
    assert (run / full.FILE_SCHEDE_SPARITE).read_text() == (
        "person_0001\tknowledge/entities/person/person_0001.json\n"
    )
    assert not (persone / "person_0001.json").exists(), (
        "the run does not put it back on its own (arbitration of 22/08)"
    )


def test_niente_di_sparito_si_dice_in_una_riga(banco):
    giro, full, run, _persone = banco
    assert full.schede_sparite(giro, run) == []
    assert _righe(run)[-1][:2] == ["schede-sparite", "nessuna"]


def test_le_copie_in_backup_non_contano(banco):
    ""

    giro, full, run, persone = banco
    (persone / ".backup" / "person_0000.json.20261201-000000").rename(
        persone.parent.parent.parent / "copia.json"
    )
    assert full.schede_sparite(giro, run) == []


def test_senza_copia_del_run_non_si_controlla_niente(banco):
    giro, full, run, _persone = banco
    giro.ULTIMA_COPIA = None
    prima = (run / "esiti.tsv").read_text()
    assert full.schede_sparite(giro, run) == []
    assert (run / "esiti.tsv").read_text() == prima


def test_il_full_run_lo_chiama_dopo_la_rilettura():
    testo = (ROOT / "tools" / "secondbrain" / "sb-full.py").read_text(encoding="utf-8")
    rilettura = testo.index("ok, esito_finale = _rileggi(args.modo, rilettura, cartella, L0R)")
    assert testo.index("schede_sparite(L0R, cartella)", rilettura) > rilettura

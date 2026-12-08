""







from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def ke():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_ke_impronte", REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_ke_impronte"] = mod
    spec.loader.exec_module(mod)
    return mod


def _fatto(ke, eid: str, attributo: str, valore, record: str = "r1"):
    from knowledge_schema import Fact, FactSource

    return Fact(
        fact_id=ke.generate_fact_id(),
        entity_id=eid,
        entity_type="person",
        attribute=attributo,
        value=valore,
        confidence=0.9,
        valid_from=None,
        valid_to=None,
        created_at=ke._now_iso(),
        expired_at=None,
        source=FactSource(source_type="email", source_file="f.parquet", record_id=record),
    )


def test_gli_stessi_fatti_hanno_la_stessa_impronta(ke):
    ""
    a = [_fatto(ke, "p1", "email.ultimo_contatto", "2009-10-20")]
    b = [_fatto(ke, "p1", "email.ultimo_contatto", "2009-10-20")]
    assert a[0].fact_id != b[0].fact_id
    assert ke._impronta_fatti(a) == ke._impronta_fatti(b)


def test_un_fatto_nuovo_fa_rileggere_solo_la_sua_entita(ke):
    prima = ke._impronta_fatti([_fatto(ke, "p1", "x", 1), _fatto(ke, "p2", "x", 1)])
    adesso = [
        _fatto(ke, "p1", "x", 1),
        _fatto(ke, "p2", "x", 1),
        _fatto(ke, "p2", "y", 2, record="r2"),
    ]
    fatti, saltate = ke._senza_le_invariate(adesso, ke._impronta_fatti(adesso), prima)
    assert saltate == 1
    assert {f.entity_id for f in fatti} == {"p2"}
    assert len(fatti) == 2


def test_la_data_della_scheda_non_conta_piu(ke):
    ""
    prima = ke._impronta_fatti([_fatto(ke, "p1", "email.conteggio", 10)])
    adesso = [_fatto(ke, "p1", "email.conteggio", 11)]
    fatti, saltate = ke._senza_le_invariate(adesso, ke._impronta_fatti(adesso), prima)
    assert saltate == 0 and len(fatti) == 1


def test_senza_impronte_si_legge_tutto_e_si_salvano(ke, tmp_path, monkeypatch):
    monkeypatch.setattr(ke, "IMPRONTE_FATTI", tmp_path / "impronte-fatti.json")
    assert ke._leggi_impronte() == {}
    (tmp_path / "impronte-fatti.json").write_text("{rotto", encoding="utf-8")
    assert ke._leggi_impronte() == {}, "a broken file counts as no fingerprints: everything is read"
    ke._salva_impronte({"p1": "abc"})
    assert ke._leggi_impronte() == {"p1": "abc"}


def test_il_filtro_sulla_data_della_scheda_non_torna(ke):
    testo = (REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py").read_text(
        encoding="utf-8"
    )
    assert "profile_path.stat().st_mtime >= cutoff" not in testo

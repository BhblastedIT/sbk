""













from __future__ import annotations

import argparse
import json

import pytest
import tabella_ricerca as TR
from conftest import CROSS_SOURCE_DIR, load_module


@pytest.fixture
def radice(tmp_path, monkeypatch):
    r = tmp_path / "dato"
    monkeypatch.setenv("SBK_DATA_ROOT", str(r))
    monkeypatch.delenv("SBK_DATA", raising=False)
    return r


@pytest.fixture
def ix(radice, monkeypatch):
    mod = load_module("xs_l3_index_stabile", CROSS_SOURCE_DIR / "xs-l3-index.py")
    print(mod.__file__, TR.__file__)
    monkeypatch.setattr(mod, "VECTOR_DB_DIR", radice / "l3" / "vectordb")
    monkeypatch.setattr(mod, "_ID_STABILI", [False])
    return mod


def _c(ix, testo, fonte="f1", tipo="kb", contesto="ctx"):
    return ix.Chunk(testo, contesto, tipo, fonte)


def test_i_moduli_sono_quelli_della_copia(ix):
    assert ix.__file__.endswith("tools/cross-source/xs-l3-index.py")
    assert TR.__file__.endswith("tools/tabella_ricerca.py")


def test_senza_stato_vale_la_tabella_di_oggi(radice):
    assert TR.nome() == "sbk_chunks" and not TR.id_stabili()


def test_lo_stato_sposta_la_tabella_e_segue_la_radice(radice, tmp_path, monkeypatch):
    with TR.lucchetto():
        s = TR.metti_in_uso("sbk_chunks_v3")
    assert s["precedente"] == "sbk_chunks"
    assert TR.nome() == "sbk_chunks_v3" and TR.id_stabili()
    assert (radice / "l3" / "vectordb" / "tabella-di-ricerca.json").exists()
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path / "altra"))
    assert TR.nome() == "sbk_chunks", "another root does not see the state of this one"


def test_un_nome_strano_nello_stato_non_vale(radice):
    c = radice / "l3" / "vectordb"
    c.mkdir(parents=True)
    (c / "tabella-di-ricerca.json").write_text(json.dumps({"tabella": "x; drop", "id": "stabile"}))
    assert TR.nome() == "sbk_chunks" and not TR.id_stabili()
    with pytest.raises(ValueError):
        TR.metti_in_uso("../fuori")


def test_gli_id_stabili_non_cambiano_col_testo(ix):
    prima = ix.rendi_stabili([_c(ix, "uno"), _c(ix, "due"), _c(ix, "altro", fonte="f2")])
    dopo = ix.rendi_stabili([_c(ix, "uno, cambiato"), _c(ix, "due"), _c(ix, "altro", fonte="f2")])
    assert [c.id for c in prima] == ["kb:f1#0", "kb:f1#1", "kb:f2#0"]
    assert [c.id for c in dopo] == [c.id for c in prima]
    assert ix.impronta_vettore(prima[0]) != ix.impronta_vettore(dopo[0])
    assert ix.impronta_vettore(prima[1]) == ix.impronta_vettore(dopo[1])


def test_l_id_di_oggi_cambia_col_testo(ix):
    ""
    assert _c(ix, "uno").id != _c(ix, "uno, cambiato").id


def test_l_impronta_guarda_anche_il_contesto(ix):
    assert ix.impronta_vettore(_c(ix, "uno", contesto="a")) != ix.impronta_vettore(
        _c(ix, "uno", contesto="b")
    )


def test_le_confidenze_a_fasce_solo_con_gli_id_stabili(ix):
    assert ix._confidenza(0.83) == "0.83", "off: as before"
    ix._ID_STABILI[0] = True
    assert [ix._confidenza(x) for x in (0.95, 0.81, 0.6, 0.31)] == [
        "alta",
        "alta",
        "media",
        "bassa",
    ]


class _Modello:
    pass


def _vettori(model, chunks, batch_size=256):
    return [[float(len(c.text)), 0.0, 1.0, 0.0] for c in chunks]


def _args(**kw):
    base = {
        "tabella_nuova": "sbk_chunks_v3",
        "source": None,
        "dry_run": False,
        "model": None,
        "device": "auto",
        "fp16": False,
        "batch_size": 8,
        "deep_gdrive": False,
    }
    base.update(kw)
    return argparse.Namespace(**base)


def _copia_finta(ix, monkeypatch, pezzi):
    import lancedb

    monkeypatch.setattr(ix, "SBKData", lambda: object())
    monkeypatch.setattr(ix, "scelte_della_zona", lambda nome: None)
    monkeypatch.setattr(ix, "collect_chunks", lambda sources, data, inc, **kw: (pezzi(), []))
    monkeypatch.setattr(ix, "load_embedding_model", lambda *a, **k: (_Modello(), "finto", 4))
    monkeypatch.setattr(ix, "embed_chunks", _vettori)
    monkeypatch.setattr(ix, "rebuild_table_indices", lambda tbl: None)


    monkeypatch.setattr(ix, "_confronto_delle_domande", lambda nuova: True)
    ix.VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)
    db = lancedb.connect(str(ix.VECTOR_DB_DIR))
    vecchia = [_c(ix, "riga di prima")]
    ix.build_lancedb_table(vecchia, _vettori(None, vecchia), table_name="sbk_chunks")
    return db


def test_il_secondo_tempo_su_una_copia_finta(ix, monkeypatch):
    db = _copia_finta(
        ix,
        monkeypatch,
        lambda: [_c(ix, "uno"), _c(ix, "due"), _c(ix, "tre", fonte="f2", tipo="mail")],
    )
    ix._ricostruisci_con_id_stabili(_args())
    nuova = db.open_table("sbk_chunks_v3").to_pandas()
    assert sorted(nuova["id"]) == ["kb:f1#0", "kb:f1#1", "mail:f2#0"]
    assert nuova["impronta_vettore"].str.len().eq(32).all()
    assert db.open_table("sbk_chunks").count_rows() == 1, "the previous table stays whole"
    s = TR.stato()
    assert (
        s["tabella"] == "sbk_chunks_v3"
        and s["id"] == "stabile"
        and s["precedente"] == "sbk_chunks"
    )


def test_il_secondo_tempo_a_secco_non_scrive(ix, monkeypatch):
    db = _copia_finta(ix, monkeypatch, lambda: [_c(ix, "uno")])
    ix._ricostruisci_con_id_stabili(_args(dry_run=True))
    assert "sbk_chunks_v3" not in db.table_names()
    assert TR.stato() == {}


def test_il_secondo_tempo_con_una_fonte_fallita_non_mette_in_uso(ix, monkeypatch):
    _copia_finta(ix, monkeypatch, lambda: [_c(ix, "uno")])

    def con_fallita(sources, data, inc, **kw):
        kw["fallite"]["kb"] = "rotta"
        return [_c(ix, "uno")], []

    monkeypatch.setattr(ix, "collect_chunks", con_fallita)
    with pytest.raises(SystemExit):
        ix._ricostruisci_con_id_stabili(_args())
    assert TR.stato() == {}


def test_con_gli_id_stabili_si_salta_solo_il_contenuto_uguale(ix, monkeypatch):
    _copia_finta(ix, monkeypatch, lambda: [_c(ix, "uno"), _c(ix, "due")])
    ix._ricostruisci_con_id_stabili(_args())
    ix._ID_STABILI[0] = True
    pezzi = ix.rendi_stabili([_c(ix, "uno"), _c(ix, "due cambiato")])
    nuovi, orfane = ix.da_incorporare("sbk_chunks_v3", "kb", pezzi)
    assert [c.id for c in nuovi] == ["kb:f1#1"]
    assert orfane == 0


def test_le_righe_sparite_si_contano_e_non_si_toccano(ix, monkeypatch):
    import lancedb

    _copia_finta(ix, monkeypatch, lambda: [_c(ix, "uno"), _c(ix, "due"), _c(ix, "tre")])
    ix._ricostruisci_con_id_stabili(_args())
    ix._ID_STABILI[0] = True
    _, orfane = ix.da_incorporare("sbk_chunks_v3", "kb", ix.rendi_stabili([_c(ix, "uno")]))
    assert orfane == 2
    assert lancedb.connect(str(ix.VECTOR_DB_DIR)).open_table("sbk_chunks_v3").count_rows() == 3

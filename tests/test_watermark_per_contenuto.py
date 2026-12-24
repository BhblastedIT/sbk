""

















import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))

import xs_l2_incremento as inc  # noqa: E402

PRIMA = "2026-12-10T10:00:00+00:00"
DOPO = "2026-12-17T20:00:00+00:00"
SORGENTE = "deep-facts.parquet"


def _righe(n, marca, **cambi):
    d = {
        "fact_id": [f"f{i}" for i in range(n)],
        "source_type": ["email"] * n,
        "source_id": [f"doc{i % 3}" for i in range(n)],
        "source_date": ["2026-11-01"] * n,
        "subject": [f"Persona {i}" for i in range(n)],
        "predicate": ["lavora con"] * n,
        "object": [f"Azienda {i}" for i in range(n)],
        "counterparty": [None] * n,
        "chunk_idx": list(range(n)),
        "extracted_at": [marca] * n,
    }
    d.update(cambi)
    return pd.DataFrame(d)


def _giro(p, df, sorgente=SORGENTE, salva=True):
    inc.azzera_contatori()
    w = inc.Watermark(percorso=p)
    letto = w.filtra(df, sorgente)
    if salva:
        w.salva()
    return w, letto





def test_una_riscrittura_identica_con_la_marca_nuova_non_si_rilegge(tmp_path):
    p = tmp_path / "wm.json"
    _giro(p, _righe(20, PRIMA))
    _, letto = _giro(p, _righe(20, DOPO), salva=False)
    assert len(letto) == 0, "le stesse righe rimarcate sono gia' state ingerite"
    assert inc.CONTATORI["gia_lette_per_contenuto"] == 20
    assert inc.CONTATORI["righe_saltate"] == 20


def test_controllo_positivo_una_riga_nuova_nello_stesso_documento_passa(tmp_path):
    p = tmp_path / "wm.json"
    _giro(p, _righe(20, PRIMA))
    dopo = pd.concat([_righe(20, DOPO), _righe(21, DOPO).iloc[[20]]], ignore_index=True)
    _, letto = _giro(p, dopo, salva=False)
    assert list(letto["fact_id"]) == ["f20"]


def test_lo_stesso_fact_id_con_la_controparte_cambiata_passa(tmp_path):
    p = tmp_path / "wm.json"
    _giro(p, _righe(20, PRIMA))
    cambiate = _righe(20, DOPO)
    cambiate.loc[3, "counterparty"] = "Azienda Alfa"
    _, letto = _giro(p, cambiate, salva=False)
    assert list(letto["fact_id"]) == ["f3"], "stesso id, contenuto nuovo: si legge"


def test_sotto_la_soglia_resta_saltata_anche_se_il_registro_non_la_conosce(tmp_path):
    ""
    p = tmp_path / "wm.json"
    _giro(p, _righe(5, PRIMA))
    p.with_name(inc.IMPRONTE_FILE.name).unlink()
    _, letto = _giro(p, _righe(5, PRIMA), salva=False)
    assert len(letto) == 0





def test_un_run_che_non_salva_non_tocca_il_registro(tmp_path):
    p = tmp_path / "wm.json"
    reg = p.with_name(inc.IMPRONTE_FILE.name)
    _giro(p, _righe(5, PRIMA), salva=False)
    assert not reg.exists(), "un run fallito o col conio rosso non chiama salva()"
    _giro(p, _righe(5, PRIMA))
    prima = reg.read_bytes()
    _giro(p, _righe(9, DOPO), salva=False)
    assert reg.read_bytes() == prima


def test_dopo_salva_il_registro_e_l_insieme_delle_impronte_del_file(tmp_path):
    p = tmp_path / "wm.json"
    _giro(p, _righe(5, PRIMA))
    secondo = pd.concat([_righe(5, DOPO), _righe(8, DOPO).iloc[5:]], ignore_index=True)
    _giro(p, secondo.iloc[2:].reset_index(drop=True))
    r = inc.RegistroImpronte(p.with_name(inc.IMPRONTE_FILE.name))
    atteso = set(inc.impronte_di(secondo.iloc[2:].reset_index(drop=True)).tolist())
    assert set(r.di(SORGENTE, "letta").tolist()) == atteso
    assert len(r.di(SORGENTE, "attesa")) == 0


def test_una_sorgente_non_letta_in_questo_giro_resta_com_era(tmp_path):
    p = tmp_path / "wm.json"
    _giro(p, _righe(4, PRIMA), sorgente="relationship-facts.parquet")
    _giro(p, _righe(6, PRIMA), sorgente=SORGENTE)
    r = inc.RegistroImpronte(p.with_name(inc.IMPRONTE_FILE.name))
    assert len(r.di("relationship-facts.parquet", "letta")) == 4
    assert len(r.di(SORGENTE, "letta")) == 6





def test_una_riga_trattenuta_resta_in_attesa_e_si_rilegge_sotto_la_soglia(tmp_path):
    p = tmp_path / "wm.json"
    inc.azzera_contatori()
    w = inc.Watermark(percorso=p)
    df = _righe(6, PRIMA)
    letto = w.filtra(df, SORGENTE)
    w.trattieni(SORGENTE, letto.index[4])
    assert inc.CONTATORI["trattenute"] == 1
    w.salva()
    r = inc.RegistroImpronte(p.with_name(inc.IMPRONTE_FILE.name))
    assert len(r.di(SORGENTE, "attesa")) == 1 and len(r.di(SORGENTE, "letta")) == 5

    w2, letto2 = _giro(p, df, salva=False)
    assert list(letto2["fact_id"]) == ["f4"]
    assert inc.CONTATORI["in_attesa_rilette"] == 1

    w2.salva()
    r = inc.RegistroImpronte(p.with_name(inc.IMPRONTE_FILE.name))
    assert len(r.di(SORGENTE, "attesa")) == 0 and len(r.di(SORGENTE, "letta")) == 6
    _, letto3 = _giro(p, df, salva=False)
    assert len(letto3) == 0





def test_i_vuoti_sono_un_vuoto_solo():
    forme = {inc.forma_canonica(v) for v in (None, float("nan"), pd.NaT, pd.NA, np.float64("nan"))}
    assert len(forme) == 1


def test_tipi_diversi_hanno_forme_diverse():
    forme = [inc.forma_canonica(v) for v in ("1", 1, 1.0, True, np.int64(1))]
    assert forme[0] != forme[1] != forme[2] != forme[3]
    assert forme[1] == forme[4], "un intero di numpy e' un intero"


def test_l_ordine_delle_colonne_non_conta_e_una_colonna_nuova_si():
    df = _righe(3, PRIMA)
    a = inc.impronte_di(df)
    b = inc.impronte_di(df[list(reversed(df.columns))])
    assert (a == b).all()
    c = inc.impronte_di(df.assign(colonna_nuova=None))
    assert not (a == c).any()


def test_la_marca_non_entra_nell_impronta():
    assert (inc.impronte_di(_righe(3, PRIMA)) == inc.impronte_di(_righe(3, DOPO))).all()


def test_object_e_stringhe_di_pyarrow_danno_la_stessa_impronta():
    df = _righe(4, PRIMA)
    tipizzata = df.astype(
        {c: "string[pyarrow]" for c in df.columns if c not in ("chunk_idx", "counterparty")}
    )
    assert (inc.impronte_di(df) == inc.impronte_di(tipizzata)).all()


def test_il_valore_dell_impronta_e_fissato():
    ""

    riga = pd.DataFrame(
        {
            "fact_id": ["f1"],
            "subject": ["Persona Uno"],
            "confidence": [0.85],
            "chunk_idx": [3],
            "counterparty": [None],
            "extracted_at": [PRIMA],
        }
    )
    assert inc.impronte_di(riga)[0].hex() == IMPRONTA_FISSATA



IMPRONTA_FISSATA = "daef04742f3268e27ec2c74ec54c9abc"


def test_gli_zeri_in_coda_di_un_impronta_restano(tmp_path):
    ""

    arr = np.array([b"\x01" * 15 + b"\x00", b"\x02" * 16], dtype="S16")
    r = inc.RegistroImpronte(tmp_path / "reg.parquet")
    r.per_sorgente = {"x": {"letta": arr}}
    r.scrivi()
    di_nuovo = inc.RegistroImpronte(tmp_path / "reg.parquet").di("x", "letta")
    assert di_nuovo.tobytes() == arr.tobytes()





@pytest.fixture
def seme():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_impronte_seme", REPO / "tools" / "cross-source" / "xs-l2-impronte-seme.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_il_seme_di_deep_semina_per_data_e_per_versioni_mai_per_fact_id(tmp_path, seme):
    nlp = tmp_path / "l3" / "nlp"
    (nlp / ".backup").mkdir(parents=True)
    vecchio = _righe(10, PRIMA)
    vecchio.to_parquet(nlp / ".backup" / "deep-facts.parquet.20261211-194002")
    oggi = _righe(12, DOPO)
    oggi.loc[0, "extracted_at"] = "2026-12-01T00:00:00+00:00"
    oggi.loc[5, "counterparty"] = "Azienda Alfa"
    oggi.to_parquet(nlp / "deep-facts.parquet")
    wm = inc.Watermark(percorso=tmp_path / "wm.json")
    wm._stato["sorgenti"][SORGENTE] = {"ultimo_extracted_at": "2026-12-10T10:59:38+00:00"}
    lette, cifre = seme.semina(nlp / "deep-facts.parquet", SORGENTE, wm, None)
    assert cifre["per_data"] == 1
    assert cifre["per_versioni"] == 8
    assert cifre["da_leggere"] == 3
    da_leggere = ~np.isin(inc.impronte_di(oggi), lette)
    assert sorted(oggi.loc[da_leggere, "fact_id"]) == ["f10", "f11", "f5"]


def test_il_seme_di_relationship_usa_anche_i_fact_id_del_kb(tmp_path, seme, monkeypatch):
    kb = tmp_path / "knowledge"
    (kb / "facts" / "person").mkdir(parents=True)
    (kb / "facts" / "person" / "person_x.jsonl").write_text(
        json.dumps({"source_file": "l3/nlp/relationship-facts.parquet", "record_id": "f2"}) + "\n"
    )
    (kb / "deposito").mkdir()
    (kb / "deposito" / "fatti.jsonl").write_text(
        json.dumps({"source_file": "l3/nlp/relationship-facts.parquet", "record_id": "f3"})
        + "\n"
        + json.dumps({"source_file": "l3/nlp/deep-facts.parquet", "record_id": "f4"})
        + "\n"
    )
    monkeypatch.setattr(seme, "KNOWLEDGE_DIR", kb)
    ids = seme._id_relazioni_nel_kb()
    assert ids == {"f2", "f3"}
    nlp = tmp_path / "l3" / "nlp"
    (nlp / ".backup").mkdir(parents=True)
    _righe(6, DOPO).to_parquet(nlp / "relationship-facts.parquet")

    _righe(6, DOPO).to_parquet(nlp / ".backup" / "relationship-facts.parquet.20261212-160817")
    wm = inc.Watermark(percorso=tmp_path / "wm.json")
    wm._stato["sorgenti"]["relationship-facts.parquet"] = {"ultimo_extracted_at": PRIMA}
    lette, cifre = seme.semina(
        nlp / "relationship-facts.parquet", "relationship-facts.parquet", wm, ids
    )
    assert cifre["per_fact_id"] == 2 and cifre["da_leggere"] == 4


def test_senza_watermark_il_seme_non_semina_niente(tmp_path, seme):
    nlp = tmp_path / "l3" / "nlp"
    nlp.mkdir(parents=True)
    _righe(3, PRIMA).to_parquet(nlp / "deep-facts.parquet")
    wm = inc.Watermark(percorso=tmp_path / "wm.json")
    lette, cifre = seme.semina(nlp / "deep-facts.parquet", SORGENTE, wm, None)
    assert len(lette) == 0 and cifre["lette"] == 0

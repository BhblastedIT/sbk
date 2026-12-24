""






















import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools" / "cross-source"))

import xs_l2_incremento as inc  # noqa: E402




SUBJECT_COMPOSITO = "Azienda Alfa, Persona Uno"
ID_PULITO = "person_2a585583"
ID_COMPOSITO = "person_576b25cf"



ID_ALTRO_SPAZIO = "p_0000a001"


ID_ARCHIVIATO_MORTO = "person_0000a002"
ID_SUCCESSORE = "person_0000a003"


@pytest.fixture
def store(tmp_path):
    ""
    ent = tmp_path / "entities" / "person"
    ent.mkdir(parents=True)
    for eid, nome in (
        (ID_PULITO, "Persona Uno"),
        (ID_SUCCESSORE, "Persona Due"),
    ):
        (ent / f"{eid}.json").write_text(json.dumps({"entity_id": eid, "canonical_name": nome}))
    arch = tmp_path / "archive" / "deduped"
    arch.mkdir(parents=True)
    (arch / f"{ID_ARCHIVIATO_MORTO}.json").write_text(
        json.dumps(
            {
                "entity_id": ID_ARCHIVIATO_MORTO,
                "canonical_name": "Persona Due",
                "merged_into": ID_SUCCESSORE,
            }
        )
    )
    inc.azzera_contatori()
    vivi = inc.RegistroVivi(radice=tmp_path / "entities")
    archivio = inc.Archivio(vivi, radice=tmp_path / "archive")
    return tmp_path, vivi, archivio


@pytest.fixture
def ke():
    ""
    perc = REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    spec = importlib.util.spec_from_file_location("ke_m3m4", perc)
    m = importlib.util.module_from_spec(spec)
    sys.modules["ke_m3m4"] = m
    spec.loader.exec_module(m)
    return m


def _innesta(ke, vivi, archivio, monkeypatch):
    ""
    monkeypatch.setattr(ke, "_VIVI", vivi)
    monkeypatch.setattr(ke, "_ARCHIVIO", archivio)

    monkeypatch.setattr(ke, "_DEDUP_INDEX", False)
    monkeypatch.setattr(ke, "_get_sentinella", lambda: None)



    monkeypatch.setattr(ke, "_verdetto_al_conio", lambda *a, **k: "")





def test_generate_entity_id_e_ancora_quello_che_credo(ke):
    ""

    assert ke.generate_entity_id("person", "Persona Uno") == ID_PULITO
    assert ke.generate_entity_id("person", SUBJECT_COMPOSITO) == ID_COMPOSITO


def test_il_caso_reale_lid_della_riga_batte_il_nome_composito(ke, store, monkeypatch):
    ""
    _, vivi, archivio = store
    _innesta(ke, vivi, archivio, monkeypatch)
    eid = ke._resolve_person_entity_id(SUBJECT_COMPOSITO, ID_PULITO)
    assert eid == ID_PULITO
    assert eid != ID_COMPOSITO, "the composite entity must not be born anymore"
    assert inc.CONTATORI["id_usati"] == 1
    assert inc.CONTATORI["nome_fallback"] == 0


def test_controllo_positivo_senza_id_il_composito_nasce_ancora(ke, store, monkeypatch):
    ""


    _, vivi, archivio = store
    _innesta(ke, vivi, archivio, monkeypatch)
    eid = ke._resolve_person_entity_id(SUBJECT_COMPOSITO, None)
    assert eid == ID_COMPOSITO
    assert inc.CONTATORI["id_offerti"] == 0
    assert inc.CONTATORI["nome_fallback"] == 1


def test_id_di_un_altro_spaziomonomi_non_si_usa(ke, store, monkeypatch):
    ""




    _, vivi, archivio = store
    _innesta(ke, vivi, archivio, monkeypatch)
    eid = ke._resolve_person_entity_id("Persona Uno", ID_ALTRO_SPAZIO)
    assert eid != ID_ALTRO_SPAZIO, "un id inventato non deve reggere 45.484 fatti"
    assert eid == ID_PULITO, "we go back to the name, which is clean here"
    assert inc.CONTATORI["id_scartati_inesistenti"] == 1
    assert inc.CONTATORI["nome_fallback"] == 1


def test_id_archiviato_morto_va_al_successore(store):
    ""
    _, vivi, archivio = store
    assert inc.id_da_riga(ID_ARCHIVIATO_MORTO, vivi, archivio) == ID_SUCCESSORE
    assert inc.CONTATORI["id_rediretti"] == 1





def test_il_conio_non_fa_rinascere_un_archiviato(store):
    ""
    _, vivi, archivio = store
    assert inc.redirige_al_conio(ID_ARCHIVIATO_MORTO, vivi, archivio) == ID_SUCCESSORE
    assert inc.CONTATORI["conio_redirette"] == 1


def test_un_id_vivo_non_si_tocca_anche_se_e_in_archivio(tmp_path):
    ""



    ent = tmp_path / "entities" / "person"
    ent.mkdir(parents=True)
    (ent / f"{ID_PULITO}.json").write_text("{}")
    arch = tmp_path / "archive" / "split"
    arch.mkdir(parents=True)
    (arch / f"{ID_PULITO}.json").write_text(
        json.dumps({"entity_id": ID_PULITO, "split_into": ["person_aaaaaaaa"]})
    )
    inc.azzera_contatori()
    vivi = inc.RegistroVivi(radice=tmp_path / "entities")
    archivio = inc.Archivio(vivi, radice=tmp_path / "archive")
    assert inc.redirige_al_conio(ID_PULITO, vivi, archivio) == ID_PULITO
    assert inc.CONTATORI["conio_redirette"] == 0


def test_split_ambiguo_non_si_indovina(tmp_path):
    ""
    ent = tmp_path / "entities" / "person"
    ent.mkdir(parents=True)
    for e in ("person_aaaaaaaa", "person_bbbbbbbb"):
        (ent / f"{e}.json").write_text("{}")
    arch = tmp_path / "archive" / "split"
    arch.mkdir(parents=True)
    (arch / "person_cccccccc.json").write_text(
        json.dumps(
            {"entity_id": "person_cccccccc", "split_into": ["person_aaaaaaaa", "person_bbbbbbbb"]}
        )
    )
    inc.azzera_contatori()
    vivi = inc.RegistroVivi(radice=tmp_path / "entities")
    archivio = inc.Archivio(vivi, radice=tmp_path / "archive")
    assert inc.redirige_al_conio("person_cccccccc", vivi, archivio) == "person_cccccccc"
    assert inc.CONTATORI["conio_split_ambiguo"] == 1
    assert inc.CONTATORI["conio_senza_uscita"] == 1


def test_una_catena_ciclica_non_gira_a_vuoto(tmp_path):
    ""

    ent = tmp_path / "entities" / "person"
    ent.mkdir(parents=True)
    arch = tmp_path / "archive" / "merged"
    arch.mkdir(parents=True)
    (arch / "person_11111111.json").write_text(
        json.dumps({"entity_id": "person_11111111", "merged_into": "person_22222222"})
    )
    (arch / "person_22222222.json").write_text(
        json.dumps({"entity_id": "person_22222222", "merged_into": "person_11111111"})
    )
    inc.azzera_contatori()
    vivi = inc.RegistroVivi(radice=tmp_path / "entities")
    archivio = inc.Archivio(vivi, radice=tmp_path / "archive")
    assert inc.redirige_al_conio("person_11111111", vivi, archivio) == "person_11111111"
    assert inc.CONTATORI["conio_cicli"] == 1





def _df(marche, source_date="2026-01-01", fact_id=True):
    d = {
        "extracted_at": marche,
        "source_date": [source_date] * len(marche),
        "subject": [f"s{i}" for i in range(len(marche))],
    }
    if fact_id:


        d["fact_id"] = [f"f{i}" for i in range(len(marche))]
    return pd.DataFrame(d)


def _senza_registro(p):
    ""


    p.with_name(inc.IMPRONTE_FILE.name).unlink()


def test_il_secondo_giro_legge_molte_meno_righe(tmp_path):
    ""
    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    df = _df(["2026-08-20T23:03:00+00:00"] * 100)
    w1 = inc.Watermark(percorso=p)
    assert len(w1.filtra(df, "relationship-facts.parquet")) == 100
    w1.salva()
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    assert len(w2.filtra(df, "relationship-facts.parquet")) == 0
    assert inc.CONTATORI["righe_saltate"] == 100


def test_una_riga_nuova_passa_anche_al_secondo_giro(tmp_path):
    ""
    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    w1 = inc.Watermark(percorso=p)
    w1.filtra(_df(["2026-08-20T23:03:00+00:00"] * 100), "r.parquet")
    w1.salva()
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    misto = _df(["2026-08-20T23:03:00+00:00"] * 100 + ["2026-08-23T10:00:00+00:00"] * 7)
    assert len(w2.filtra(misto, "r.parquet")) == 7


def test_la_riga_senza_marca_passa_sempre(tmp_path):
    ""



    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    w1 = inc.Watermark(percorso=p)
    w1.filtra(_df(["2026-08-20T23:03:00+00:00"] * 10), "r.parquet")
    w1.salva()
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    misto = _df(["2026-08-20T23:03:00+00:00"] * 10 + ["", None, "nan"])
    tenute = w2.filtra(misto, "r.parquet")
    assert len(tenute) == 3, "the three rows without a mark must pass"
    assert inc.CONTATORI["senza_marca"] == 3





def test_il_blocco_senza_marca_identico_non_si_rilegge(tmp_path):
    ""


    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    df = _df(["2026-08-20T23:03:00+00:00"] * 10 + ["", None, "nan"])
    w1 = inc.Watermark(percorso=p)
    assert len(w1.filtra(df, "r.parquet")) == 13, "on the first run everything passes"
    assert inc.CONTATORI["senza_marca"] == 3
    w1.salva()
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    assert len(w2.filtra(df, "r.parquet")) == 0, "second run on the same input: zero rows"
    assert inc.CONTATORI["senza_marca_saltate"] == 3
    assert inc.CONTATORI["senza_marca"] == 0


def test_una_riga_senza_marca_in_piu_fa_rileggere_tutto_il_blocco(tmp_path):
    ""


    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    w1 = inc.Watermark(percorso=p)
    w1.filtra(_df(["2026-08-20T23:03:00+00:00"] * 10 + ["", None]), "r.parquet")
    w1.salva()
    _senza_registro(p)
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    cresciuto = _df(["2026-08-20T23:03:00+00:00"] * 10 + ["", None, None])
    assert len(w2.filtra(cresciuto, "r.parquet")) == 3, "block changed: they all pass"
    assert inc.CONTATORI["senza_marca"] == 3
    assert inc.CONTATORI["senza_marca_saltate"] == 0


def test_senza_fact_id_non_si_salta_niente(tmp_path):
    ""

    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    df = _df(["2026-08-20T23:03:00+00:00"] * 5 + ["", None], fact_id=False)
    w1 = inc.Watermark(percorso=p)
    w1.filtra(df, "r.parquet")
    w1.salva()
    _senza_registro(p)
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    assert len(w2.filtra(df, "r.parquet")) == 2
    assert inc.CONTATORI["senza_marca_senza_chiave"] == 2
    assert inc.CONTATORI["senza_marca_saltate"] == 0


def test_ESCA_impronta_sorda_e_il_blocco_cambiato_sparirebbe(tmp_path, monkeypatch):
    ""



    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    w1 = inc.Watermark(percorso=p)
    w1.filtra(_df(["2026-08-20T23:03:00+00:00"] * 10 + ["", None]), "r.parquet")
    w1.salva()
    monkeypatch.setattr(inc.Watermark, "_impronta_di", lambda self, df, senza: "sempre-uguale")
    inc.azzera_contatori()
    w0 = inc.Watermark(percorso=p)
    w0.filtra(_df(["2026-08-20T23:03:00+00:00"] * 10 + ["", None]), "r.parquet")
    w0.salva()
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    cresciuto = _df(["2026-08-20T23:03:00+00:00"] * 10 + ["", None, None])
    assert len(w2.filtra(cresciuto, "r.parquet")) == 0, (
        "the bait does not bite: the fingerprint is not what decides whether the block is reread"
    )


def test_source_date_non_e_il_watermark(tmp_path):
    ""

    assert inc.Watermark.COLONNA == "extracted_at"
    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    w1 = inc.Watermark(percorso=p)
    w1.filtra(_df(["2026-08-20T23:03:00+00:00"] * 5, source_date="deli-by-pi"), "r.parquet")
    w1.salva()
    assert w1.ultimo("r.parquet").startswith("2026-08-20")
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    assert (
        len(w2.filtra(_df(["2026-08-20T23:03:00+00:00"] * 5, source_date="9999"), "r.parquet")) == 0
    )


def test_il_watermark_non_arretra(tmp_path):
    ""
    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    w1 = inc.Watermark(percorso=p)
    w1.filtra(_df(["2026-08-20T23:03:00+00:00"]), "r.parquet")
    w1.salva()
    w2 = inc.Watermark(percorso=p)
    w2._proposte["r.parquet"] = "2026-01-01T00:00:00+00:00"
    w2.salva()
    assert inc.Watermark(percorso=p).ultimo("r.parquet").startswith("2026-08-20")


def test_il_watermark_non_avanza_in_dry_run(tmp_path):
    ""

    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    w = inc.Watermark(percorso=p)
    w.filtra(_df(["2026-08-20T23:03:00+00:00"] * 50), "r.parquet")
    assert not p.exists()
    assert inc.Watermark(percorso=p).ultimo("r.parquet") is None





def test_ESCA_senza_la_validazione_un_id_inventato_passerebbe(ke, store, monkeypatch):
    ""







    _, vivi, archivio = store
    _innesta(ke, vivi, archivio, monkeypatch)
    monkeypatch.setattr(type(vivi), "vivo", lambda self, eid, tipo="person": True)

    eid = ke._resolve_person_entity_id("Persona Uno", ID_ALTRO_SPAZIO)


    assert eid == ID_ALTRO_SPAZIO, (
        "the bait does not bite: validation is not what stops an invented id, "
        "so the test that checks it proves nothing"
    )
    assert inc.CONTATORI["id_scartati_inesistenti"] == 0


def test_ESCA_senza_il_filtro_il_secondo_giro_rileggerebbe_tutto(tmp_path):
    ""




    inc.azzera_contatori()
    p = tmp_path / "wm.json"
    df = _df(["2026-08-20T23:03:00+00:00"] * 100)
    w1 = inc.Watermark(percorso=p)
    w1.filtra(df, "r.parquet")
    w1.salva()
    p.write_text(json.dumps({"version": 1, "sorgenti": {}}))
    _senza_registro(p)
    inc.azzera_contatori()
    w2 = inc.Watermark(percorso=p)
    assert len(w2.filtra(df, "r.parquet")) == 100, "without memory everything is reread"
    assert inc.CONTATORI["righe_saltate"] == 0





def test_solo_un_run_pieno_puo_chiudere_delle_righe():
    ""



    assert inc.puo_avanzare(dry_run=False, entity_id=None, domain=None) is True
    assert inc.puo_avanzare(dry_run=True, entity_id=None, domain=None) is False
    assert inc.puo_avanzare(dry_run=False, entity_id="person_2a585583", domain=None) is False
    assert inc.puo_avanzare(dry_run=False, entity_id=None, domain="organization") is False


def test_il_run_usa_davvero_la_guardia():
    ""

    sorgente = (REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py").read_text()
    assert sorgente.count("_get_watermark().salva()") == 1
    i = sorgente.index("_get_watermark().salva()")
    assert "puo_avanzare(" in sorgente[i - 900 : i], (
        "the watermark moves forward without going through the partial-run guard"
    )

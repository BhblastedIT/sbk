""

























from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

_RADICE = Path(__file__).resolve().parents[1]


def _carica(nome: str, percorso: Path):
    ""





    if nome in sys.modules:
        return sys.modules[nome]
    spec = importlib.util.spec_from_file_location(nome, percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


at_l1 = _carica("at_l1_enrich", _RADICE / "tools" / "attio" / "at-l1-enrich.py")
xs_merge = _carica("xs_l2_merge", _RADICE / "tools" / "cross-source" / "xs-l2-merge.py")
xs_extract = _carica(
    "xs_l2_knowledge_extract", _RADICE / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
)
ks = _carica("knowledge_schema", _RADICE / "tools" / "cross-source" / "knowledge_schema.py")




CASO_SCARTATA_ID = "a1000000-0000-4000-8000-000000000001"
CASO_SCARTATA_URL = f"https://app.attio.com/esempio/person/{CASO_SCARTATA_ID}"
CASO_SCARTATA_LINKEDIN = "https://www.linkedin.com/in/persona-uno-0a0000001"
CASO_SCARTATA_RUOLO = "Ruolo Esempio"

CASO_TENUTA_ID = "b2000000-0000-4000-8000-000000000002"
CASO_TENUTA_URL = f"https://app.attio.com/esempio/person/{CASO_TENUTA_ID}"
CASO_TENUTA_EMAIL = "persona.uno@example.com"
CASO_TENUTA_PERSON_ID = "person_cccc3333"







def test_l1_porta_il_web_url_accanto_al_record_id(tmp_path, monkeypatch):
    ""
    people = pd.DataFrame(
        [
            {
                "record_id": CASO_TENUTA_ID,
                "name": "Persona Uno",
                "email_addresses": CASO_TENUTA_EMAIL,
                "web_url": CASO_TENUTA_URL,
                "company": "",
                "job_title": "",
                "linkedin": "",
            }
        ]
    )
    people.to_parquet(tmp_path / "people.parquet")
    monkeypatch.setattr(at_l1, "ATTIO_DIR", tmp_path)
    monkeypatch.setattr(at_l1, "_load_company_lookup", lambda: {})
    monkeypatch.setattr(at_l1, "_count_notes_per_record", lambda _k: {})
    monkeypatch.setattr(at_l1, "_count_meetings_per_email", lambda: {})

    df = at_l1.build_contacts()

    assert len(df) == 1
    assert df.iloc[0]["attio_record_id"] == CASO_TENUTA_ID
    assert df.iloc[0]["attio_web_url"] == CASO_TENUTA_URL


def test_il_keep_cols_di_l2_non_butta_piu_il_puntatore(tmp_path, monkeypatch):
    ""





    contatti = pd.DataFrame(
        [
            {
                "email": CASO_TENUTA_EMAIL,
                "name": "Persona Uno",
                "company_name": "Azienda Alfa",
                "job_title": "",
                "linkedin": "",
                "attio_relationship_score": "",
                "attio_connection_strength": "Very weak",
                "attio_connection_strength_num": 1.0,
                "attio_sourcing_stage": "",
                "attio_notes_count": 0,
                "attio_meetings_count": 0,
                "attio_first_interaction": None,
                "attio_last_interaction": None,
                "attio_record_id": CASO_TENUTA_ID,
                "attio_web_url": CASO_TENUTA_URL,
            }
        ]
    )
    contatti.to_parquet(tmp_path / "contacts-attio.parquet")
    monkeypatch.setattr(xs_merge, "ATTIO_DIR", tmp_path)

    df = xs_merge.load_attio_data()

    assert df is not None
    assert "attio_record_id" in df.columns, "the pointer died again in keep_cols"
    assert "attio_web_url" in df.columns, "the URL died again in keep_cols"
    assert df.iloc[0]["attio_record_id"] == CASO_TENUTA_ID
    assert df.iloc[0]["attio_web_url"] == CASO_TENUTA_URL


def test_il_fatto_attio_sa_aprire_la_sua_pagina(tmp_path, monkeypatch):
    ""




    riga = {
        "name": "Persona Uno",
        "person_id": CASO_TENUTA_PERSON_ID,
        "has_attio": True,
        "attio_company": "Azienda Alfa",
        "attio_job_title": "",
        "attio_connection_strength": "Very weak",
        "attio_relationship_score": "",
        "attio_last_interaction": "2009-04-15",
        "attio_linkedin": "",
        "attio_sourcing_stage": "",
        "attio_record_id": CASO_TENUTA_ID,
        "attio_web_url": CASO_TENUTA_URL,
    }
    pd.DataFrame([riga]).to_parquet(tmp_path / "contacts-merged.parquet")
    monkeypatch.setattr(xs_extract, "ENRICHED_DIR", tmp_path)

    monkeypatch.setattr(
        xs_extract, "_resolve_person_entity_id", lambda *a, **k: CASO_TENUTA_PERSON_ID
    )

    fatti = xs_extract.extract_from_attio()

    assert fatti, "no fact extracted: the test proves nothing"
    for f in fatti:
        assert f.source.attio_record_id == CASO_TENUTA_ID, f.attribute
        assert f.source.attio_web_url == CASO_TENUTA_URL, f.attribute



        assert f.source.record_id == CASO_TENUTA_PERSON_ID, f.attribute

    attributi = {f.attribute for f in fatti}
    assert "crm.company" in attributi
    assert "identity.name" in attributi


def test_estrazione_senza_le_colonne_nuove_non_esplode(tmp_path, monkeypatch):
    ""




    riga = {
        "name": "Persona Uno",
        "person_id": CASO_TENUTA_PERSON_ID,
        "has_attio": True,
        "attio_company": "Azienda Alfa",
        "attio_job_title": "",
        "attio_connection_strength": "",
        "attio_relationship_score": "",
        "attio_last_interaction": None,
        "attio_linkedin": "",
        "attio_sourcing_stage": "",
    }
    pd.DataFrame([riga]).to_parquet(tmp_path / "contacts-merged.parquet")
    monkeypatch.setattr(xs_extract, "ENRICHED_DIR", tmp_path)
    monkeypatch.setattr(
        xs_extract, "_resolve_person_entity_id", lambda *a, **k: CASO_TENUTA_PERSON_ID
    )

    fatti = xs_extract.extract_from_attio()

    assert fatti
    for f in fatti:
        assert f.source.attio_record_id is None
        assert f.source.attio_web_url is None


def test_i_json_storici_restano_byte_identici():
    ""




    storico = {
        "source_type": "email",
        "source_file": "enriched/contacts-merged.parquet",
        "record_id": "person_abcd1234",
        "extracted_at": "2009-04-15T10:00:00+00:00",
    }
    rientrato = ks.fact_source_to_dict(ks.dict_to_fact_source(storico))

    assert rientrato == storico
    assert json.dumps(rientrato, sort_keys=True) == json.dumps(storico, sort_keys=True)
    assert "attio_record_id" not in rientrato
    assert "attio_web_url" not in rientrato


    con_link = dict(storico, source_type="attio")
    con_link["attio_record_id"] = CASO_TENUTA_ID
    con_link["attio_web_url"] = CASO_TENUTA_URL
    assert ks.fact_source_to_dict(ks.dict_to_fact_source(con_link)) == con_link







def _people_di_prova() -> pd.DataFrame:
    ""
    return pd.DataFrame(
        [
            {
                "record_id": CASO_SCARTATA_ID,
                "name": "Persona Uno",
                "email_addresses": None,
                "web_url": CASO_SCARTATA_URL,
                "linkedin": CASO_SCARTATA_LINKEDIN,
                "job_title": CASO_SCARTATA_RUOLO,
                "company": "e5000000-0000-4000-8000-000000000005",
                "relationship_score": "",
                "sourcing_stage": "",
            },
            {
                "record_id": CASO_TENUTA_ID,
                "name": "Persona Uno",
                "email_addresses": CASO_TENUTA_EMAIL,
                "web_url": CASO_TENUTA_URL,
                "linkedin": None,
                "job_title": None,
                "company": "e5000000-0000-4000-8000-000000000005",
                "relationship_score": "",
                "sourcing_stage": "",
            },
            {
                "record_id": "00000000-0000-0000-0000-0000000000ff",
                "name": "Nessun Omonimo",
                "email_addresses": None,
                "web_url": "https://app.attio.com/esempio/person/00000000-0000-0000-0000-0000000000ff",
                "linkedin": "",
                "job_title": "",
                "company": "",
                "relationship_score": "",
                "sourcing_stage": "",
            },
        ]
    )


@pytest.fixture
def l1_su_dato_finto(tmp_path, monkeypatch):
    _people_di_prova().to_parquet(tmp_path / "people.parquet")
    monkeypatch.setattr(at_l1, "ATTIO_DIR", tmp_path)
    monkeypatch.setattr(at_l1, "_load_company_lookup", lambda: {})
    monkeypatch.setattr(at_l1, "_count_notes_per_record", lambda _k: {})
    monkeypatch.setattr(at_l1, "_count_meetings_per_email", lambda: {})
    return tmp_path


def test_la_prima_classe_non_cambia_di_una_riga(l1_su_dato_finto):
    ""




    df = at_l1.build_contacts()

    assert len(df) == 1
    assert df.iloc[0]["email"] == CASO_TENUTA_EMAIL
    assert df.iloc[0]["attio_record_id"] == CASO_TENUTA_ID
    assert "seconda_classe" not in df.columns


def test_le_persone_senza_email_non_si_buttano_piu(l1_su_dato_finto):
    ""
    df = at_l1.build_contacts_seconda_classe()

    assert len(df) == 2
    ids = set(df["attio_record_id"])
    assert CASO_SCARTATA_ID in ids
    assert CASO_TENUTA_ID not in ids, "a person WITH an email is not second class"
    assert df["seconda_classe"].all(), "the rank must be written in the data"

    scartata = df[df["attio_record_id"] == CASO_SCARTATA_ID].iloc[0]
    assert scartata["attio_web_url"] == CASO_SCARTATA_URL
    assert scartata["linkedin"] == CASO_SCARTATA_LINKEDIN


def test_niente_collasso_su_email_vuota(l1_su_dato_finto):
    ""





    df = at_l1.build_contacts_seconda_classe()
    assert len(df) == len(set(df["attio_record_id"])) == 2


def test_la_corsia_e_spenta_di_default(tmp_path, monkeypatch):
    ""
    monkeypatch.delenv(at_l1.ENV_SECONDA_CLASSE, raising=False)
    assert at_l1.seconda_classe_attiva() is False
    assert at_l1.seconda_classe_attiva(cli_flag=True) is True






    processed = tmp_path / "processed"
    processed.mkdir()
    pd.DataFrame(
        [{"name": "Persona Uno", "attio_record_id": CASO_SCARTATA_ID, "attio_web_url": ""}]
    ).to_parquet(processed / xs_merge.SECONDA_CLASSE_PARQUET)
    monkeypatch.setattr(xs_merge, "ATTIO_DIR", tmp_path)
    monkeypatch.setattr(
        xs_merge, "ATTIO_SECONDA_CLASSE_PATH", processed / xs_merge.SECONDA_CLASSE_PARQUET
    )
    monkeypatch.delenv(xs_merge.ENV_ATTIO_SECONDA_CLASSE, raising=False)
    assert xs_merge.load_attio_seconda_classe_data() is None

    monkeypatch.setenv(xs_merge.ENV_ATTIO_SECONDA_CLASSE, "1")
    df = xs_merge.load_attio_seconda_classe_data()
    assert df is not None and len(df) == 1




_BANDIERE_FASE2 = (
    "has_linkedin",
    "has_slack",
    "has_whatsapp",
    "has_docusign",
    "has_iphone",
    "has_notion",
    "has_chatgpt_mention",
    "has_gdrive",
)


def _merged_di_prova() -> pd.DataFrame:
    ""
    righe = [
        {
            "email": CASO_TENUTA_EMAIL,
            "name": "Persona Uno",
            "attio_company": "Azienda Alfa",
            "attio_job_title": "",
            "attio_linkedin": "",
            "attio_record_id": CASO_TENUTA_ID,
            "has_attio_secondclass": False,
            "attio_sc_record_ids": "",
            "attio_sc_web_url": "",
        },
        {
            "email": "qualcun.altro@example.com",
            "name": "Qualcun Altro",
            "attio_company": "",
            "attio_job_title": "",
            "attio_linkedin": "",
            "attio_record_id": "",
            "has_attio_secondclass": False,
            "attio_sc_record_ids": "",
            "attio_sc_web_url": "",
        },
    ]
    df = pd.DataFrame(righe)
    for bandiera in _BANDIERE_FASE2:
        df[bandiera] = False
    return df


@pytest.fixture
def fase2_isolata(monkeypatch):
    ""






    monkeypatch.setattr(xs_merge, "load_gdrive_data", lambda: None)
    finto = types.ModuleType("rq_manual_contacts")
    finto.extract_manual_contacts = lambda: None
    monkeypatch.setitem(sys.modules, "rq_manual_contacts", finto)


def _corsia(merged, sc_df):
    ""
    return xs_merge.merge_contacts_phase2(
        merged,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        attio_sc_df=sc_df,
    )


def test_l_omonimo_non_viene_fuso_e_non_contagia(l1_su_dato_finto, fase2_isolata):
    ""









    sc_df = at_l1.build_contacts_seconda_classe()
    sc_df["name_normalized"] = sc_df["name"].apply(xs_merge.normalize_name_for_match)

    merged = _merged_di_prova()
    prima = merged.copy(deep=True)

    merged, stats = _corsia(merged, sc_df)


    assert len(merged) == len(prima) == 2


    riga = merged[merged["email"] == CASO_TENUTA_EMAIL].iloc[0]
    assert riga["has_attio_secondclass"] is True or riga["has_attio_secondclass"] == True  # noqa: E712
    assert CASO_SCARTATA_ID in riga["attio_sc_record_ids"]
    assert riga["attio_sc_web_url"] == CASO_SCARTATA_URL


    for colonna in ("email", "name", "attio_company", "attio_job_title", "attio_linkedin"):
        assert riga[colonna] == prima.iloc[0][colonna], f"contagion on column {colonna}"
    assert riga["attio_job_title"] != CASO_SCARTATA_RUOLO
    assert riga["attio_linkedin"] != CASO_SCARTATA_LINKEDIN
    assert riga["attio_record_id"] == CASO_TENUTA_ID, "the anchor of the kept one has been rewritten"


    altro = merged[merged["email"] == "qualcun.altro@example.com"].iloc[0]
    assert not altro["has_attio_secondclass"]
    assert altro["attio_sc_record_ids"] == ""



    assert stats["attio_seconda_classe"]["matched"] == 1
    assert stats["attio_seconda_classe"]["unmatched"] == 1


def test_le_non_appaiate_si_contano_mai_si_saltano(l1_su_dato_finto, fase2_isolata):
    ""
    sc_df = at_l1.build_contacts_seconda_classe()
    sc_df = sc_df[sc_df["attio_record_id"] != CASO_SCARTATA_ID].copy()
    sc_df["name_normalized"] = sc_df["name"].apply(xs_merge.normalize_name_for_match)

    merged, stats = _corsia(_merged_di_prova(), sc_df)

    assert stats["attio_seconda_classe"]["matched"] == 0
    assert stats["attio_seconda_classe"]["unmatched"] == len(sc_df) == 1
    assert not merged["has_attio_secondclass"].any()


def test_corsia_inerte_non_tocca_niente(fase2_isolata):
    ""





    merged = _merged_di_prova()
    prima = merged.copy(deep=True)

    merged, stats = _corsia(merged, None)

    assert len(merged) == len(prima)
    pd.testing.assert_frame_equal(merged[prima.columns], prima)
    assert not merged["has_attio_secondclass"].any()
    assert (merged["attio_sc_record_ids"] == "").all()
    assert "attio_seconda_classe" not in stats







def test_il_puntatore_sopravvive_anche_a_entity_resolution(tmp_path, monkeypatch):
    ""















    entity_map = {
        CASO_TENUTA_EMAIL: {
            "person_id": "p_esempio_1",
            "primary_email": CASO_TENUTA_EMAIL,
            "canonical_name": "Persona Uno",
            "all_emails": [CASO_TENUTA_EMAIL],
        }
    }
    (tmp_path / "entity-map.json").write_text(json.dumps(entity_map))
    monkeypatch.setattr(xs_merge, "ENRICHED_DIR", tmp_path)

    merged = _merged_di_prova()

    merged["email_last_seen"] = pd.to_datetime(["2009-04-15", "2009-01-01"], utc=True)
    merged["organization"] = ""
    merged["attio_web_url"] = [CASO_TENUTA_URL, ""]
    merged["attio_sc_record_ids"] = [CASO_SCARTATA_ID, ""]
    merged["attio_sc_web_url"] = [CASO_SCARTATA_URL, ""]
    merged.loc[0, "has_attio_secondclass"] = True

    out = xs_merge.apply_entity_resolution(merged)

    riga = out[out["person_id"] == "p_esempio_1"]
    assert len(riga) == 1, "the resolved row is not there: the test proves nothing"
    riga = riga.iloc[0]

    assert riga["attio_record_id"] == CASO_TENUTA_ID, (
        "the pointer died in the agg_rules allowlist of apply_entity_resolution"
    )
    assert riga["attio_web_url"] == CASO_TENUTA_URL, "attio_web_url morto in agg_rules"
    assert riga["attio_sc_record_ids"] == CASO_SCARTATA_ID, "attio_sc_record_ids morto in agg_rules"
    assert riga["attio_sc_web_url"] == CASO_SCARTATA_URL, "attio_sc_web_url morto in agg_rules"

    assert riga["has_attio_secondclass"] is True or riga["has_attio_secondclass"] == 1, (
        "has_attio_secondclass came out of the groupby as NaN: bool(nan) is True, "
        "that is, the flag lies the other way round on every resolved row"
    )

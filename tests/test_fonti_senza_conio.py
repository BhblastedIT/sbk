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

import impostazioni_pipeline as ip  # noqa: E402
import xs_l2_incremento as inc  # noqa: E402

import sbk_config  # noqa: E402

NOTO = "Persona Nota"
NUOVO = "Persona Nuova"
MARCA = "2026-12-17T20:00:00+00:00"


@pytest.fixture
def ke():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_ke_senza_conio", REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_ke_senza_conio"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def giro(tmp_path, ke, monkeypatch):
    ""

    kb = tmp_path / "knowledge"
    ent, meta = kb / "entities", kb / "meta"
    (ent / "person").mkdir(parents=True)
    (ent / "organization").mkdir(parents=True)
    meta.mkdir(parents=True)
    id_noto = ke.generate_entity_id("person", NOTO)
    (ent / "person" / f"{id_noto}.json").write_text(
        json.dumps({"entity_id": id_noto, "canonical_name": NOTO})
    )
    monkeypatch.setattr(ke, "KNOWLEDGE_ENTITIES_DIR", ent)
    monkeypatch.setattr(ke, "KNOWLEDGE_META_DIR", meta)
    monkeypatch.setattr(inc, "WATERMARK_FILE", meta / "wm.json")
    monkeypatch.setattr(inc, "IMPRONTE_FILE", meta / "l2-ingestione-impronte.parquet")
    monkeypatch.setattr(ip, "FILE", tmp_path / "system" / "impostazioni-pipeline.json")
    monkeypatch.setattr(
        ke,
        "_gia_organizzazione",
        lambda eid: eid == ke.generate_entity_id("person", "Azienda Beta"),
    )
    monkeypatch.setattr(
        ke,
        "_resolve_person_entity_id",
        lambda nome, pid=None, **kw: ke.generate_entity_id("person", nome),
    )
    monkeypatch.delenv("SBK_RUN_DIR", raising=False)
    monkeypatch.delenv("SBK_RUN_ID", raising=False)
    deep = tmp_path / "deep-facts.parquet"
    monkeypatch.setattr(sbk_config, "DEEP_FACTS_FILE", deep)

    def estrai(righe):
        pd.DataFrame(righe).to_parquet(deep)
        ke._reset_incremento()
        monkeypatch.setattr(ke, "_get_vivi", lambda: inc.RegistroVivi(radice=ent))
        return ke.extract_from_deep_facts()

    return estrai, ent, meta, id_noto


def _riga(i, soggetto, fonte="gdrive", marca=MARCA):
    return {
        "fact_id": f"d{i}",
        "source_type": fonte,
        "source_id": f"doc{i}",
        "source_date": "2026-11-01",
        "category": "work",
        "subcategory": None,
        "subject": soggetto,
        "subject_person_id": None,
        "predicate": "lavora a",
        "object": f"progetto {i}",
        "counterparty": None,
        "timeline": None,
        "context": "una frase",
        "confidence": "0.9",
        "extracted_at": marca,
    }


def _soggetti(fatti):
    return {f.entity_id for f in fatti}


def test_la_partenza_e_google_drive_e_lo_stadio_la_sa():
    assert ip.FONTI_SENZA_CONIO_PARTENZA == ("gdrive",)
    assert ip.fonti_senza_conio() == ["gdrive"]

    testo = (REPO / "tools" / "cross-source" / "xs-l2-knowledge-extract.py").read_text()
    assert 'frozenset({"gdrive"})' in testo


def test_drive_porta_i_fatti_di_chi_c_e_e_non_conia_chi_non_c_e(ke, giro):
    estrai, _, _, id_noto = giro
    fatti = estrai([_riga(0, NOTO), _riga(1, NUOVO), _riga(2, "Azienda Beta")])
    assert _soggetti(fatti) == {id_noto, ke.generate_entity_id("person", "Azienda Beta")}
    assert inc.CONTATORI["trattenute"] == 1
    st = ke._scrivi_proposte_persone(dry_run=True)
    assert (
        st["persone"] == 1
        and st["righe_trattenute"] == 1
        and st["persone_per_fonte"] == {"gdrive": 1}
    )


def test_controllo_positivo_la_stessa_riga_da_un_altra_fonte_conia(ke, giro):
    estrai, *_ = giro
    fatti = estrai([_riga(1, NUOVO, fonte="email")])
    assert _soggetti(fatti) == {ke.generate_entity_id("person", NUOVO)}
    assert inc.CONTATORI["trattenute"] == 0


def test_spento_l_interruttore_drive_conia(ke, giro):
    estrai, *_ = giro
    ok, _ = ip.imposta("kb", "senza_conio_gdrive", False)
    assert ok and ip.fonti_senza_conio() == []
    fatti = estrai([_riga(1, NUOVO)])
    assert _soggetti(fatti) == {ke.generate_entity_id("person", NUOVO)}


def test_un_id_dell_ignoto_non_e_una_nascita(ke, giro, monkeypatch):
    estrai, *_ = giro
    monkeypatch.setattr(
        ke, "_resolve_person_entity_id", lambda nome, pid=None, **kw: "ignoto_0000000a"
    )
    fatti = estrai([_riga(1, NUOVO)])
    assert _soggetti(fatti) == {"ignoto_0000000a"}, "va al deposito come sempre"


def test_la_riga_in_attesa_si_rilegge_e_entra_quando_la_persona_c_e(ke, giro):
    estrai, ent, meta, _ = giro
    righe = [_riga(0, NOTO), _riga(1, NUOVO)]
    estrai(righe)
    ke._get_watermark().salva()

    assert estrai(righe) == []
    assert (
        inc.CONTATORI["in_attesa_rilette"] == 1
    )
    assert inc.CONTATORI["trattenute"] == 1
    ke._get_watermark().salva()

    id_nuovo = ke.generate_entity_id("person", NUOVO)
    (ent / "person" / f"{id_nuovo}.json").write_text(
        json.dumps({"entity_id": id_nuovo, "canonical_name": NUOVO})
    )
    fatti = estrai(righe)
    assert _soggetti(fatti) == {id_nuovo}
    ke._get_watermark().salva()
    r = inc.RegistroImpronte(meta / "l2-ingestione-impronte.parquet")
    assert (
        len(r.di("deep-facts.parquet", "attesa")) == 0
        and len(r.di("deep-facts.parquet", "letta")) == 2
    )


def test_la_riga_in_attesa_passa_anche_sotto_la_soglia(ke, giro):
    estrai, *_ = giro
    righe = [_riga(1, NUOVO, marca="2026-12-01T00:00:00+00:00")]
    estrai(righe)
    ke._get_watermark().salva()
    assert inc.RegistroImpronte(inc.IMPRONTE_FILE).di("deep-facts.parquet", "attesa").size == 1
    estrai(righe)
    assert inc.CONTATORI["in_attesa_rilette"] == 1 and inc.CONTATORI["trattenute"] == 1


def test_il_file_di_proposta_sta_nella_cartella_del_run(ke, giro, tmp_path, monkeypatch):
    estrai, *_ = giro
    estrai([_riga(1, NUOVO), _riga(2, NUOVO), _riga(3, "Persona Tre")])
    monkeypatch.setenv("SBK_RUN_DIR", str(tmp_path / "runs"))
    monkeypatch.setenv("SBK_RUN_ID", "20261219-prova")
    st = ke._scrivi_proposte_persone(dry_run=False)
    dove = tmp_path / "runs" / "20261219-prova.persone-proposte.json"
    assert st["file"] == str(dove)
    d = json.loads(dove.read_text())
    assert d["persone"] == 2 and d["righe_trattenute"] == 3
    assert d["elenco"][0]["nome"] == NUOVO and d["elenco"][0]["righe"] == 2
    assert d["elenco"][0]["documenti"] == ["doc1", "doc2"]


def test_in_dry_run_la_proposta_non_si_scrive(ke, giro, tmp_path, monkeypatch):
    estrai, _, meta, _ = giro
    estrai([_riga(1, NUOVO)])
    st = ke._scrivi_proposte_persone(dry_run=True)
    assert st["persone"] == 1 and st["file"] == ""
    assert not (meta / "persone-proposte.json").exists()

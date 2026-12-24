""







from __future__ import annotations

import importlib.util
import json
import os
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

_RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_RADICE / "tools"))


def _carica(nome: str, env: str, percorso: str):
    ""
    spec = importlib.util.spec_from_file_location(
        nome, Path(os.environ.get(env, _RADICE / percorso))
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


ds0 = _carica("ds_l0_api_destinatari", "DS_L0_SCRIPT", "tools/docusign/ds-l0-api.py")
ds1 = _carica("ds_l1_enrich_destinatari", "DS_L1_SCRIPT", "tools/docusign/ds-l1-enrich.py")
xs = _carica("xs_l2_merge_destinatari", "XS_MERGE_SCRIPT", "tools/cross-source/xs-l2-merge.py")





def test_con_since_le_buste_gia_su_disco_restano(tmp_path, monkeypatch):
    monkeypatch.setattr(ds0, "OUT_DIR", tmp_path / "raw")
    monkeypatch.setattr(ds0, "ENVELOPES_FILE", tmp_path / "raw" / "envelopes-api.json")
    monkeypatch.setattr(ds0, "DETAILS_FILE", tmp_path / "raw" / "contract-details.json")
    monkeypatch.setattr(ds0, "METADATA_FILE", tmp_path / "contracts-metadata.json")

    def busta(eid, stato):
        return {"envelopeId": eid, "emailSubject": f"Contratto {eid}", "status": stato}

    ds0.scrivi([busta("vecchia", "completed"), busta("cambiata", "sent")])

    ds0.scrivi([busta("cambiata", "completed")])

    buste = json.loads(ds0.ENVELOPES_FILE.read_text())["envelopes"]
    assert {b["envelopeId"]: b["status"] for b in buste} == {
        "cambiata": "completed",
        "vecchia": "completed",
    }
    dettagli = json.loads(ds0.DETAILS_FILE.read_text())
    assert {d["envelopeId"] for d in dettagli} == {"cambiata", "vecchia"}


def test_i_ruoli_al_singolare():
    busta = {
        "recipients": {
            "signers": [{"name": "A", "email": "a@x-it.example"}],
            "carbonCopies": [{"name": "B", "email": "b@x-it.example"}],
            "certifiedDeliveries": [{"name": "C", "email": "c@x-it.example"}],
        }
    }
    assert [r["role"] for r in ds0.destinatari(busta)] == [
        "signer",
        "carbonCopy",
        "certifiedDelivery",
    ]





@pytest.fixture
def lettura(tmp_path, monkeypatch):
    raw = tmp_path / "docusign"
    (raw / "raw").mkdir(parents=True)
    processed = raw / "processed"
    monkeypatch.setattr(ds1, "RAW_DIR", raw)
    monkeypatch.setattr(ds1, "RAW_FILE", raw / "contracts-metadata.json")
    monkeypatch.setattr(ds1, "DETAILS_FILE", raw / "raw" / "contract-details.json")
    monkeypatch.setattr(ds1, "PROCESSED_DIR", processed)
    (raw / "contracts-metadata.json").write_text(
        json.dumps(
            [
                {"name": "NDA Alfa", "from": "Owner Example", "status": "Completed",
                 "date": "3/1/2009", "page": 0, "envelopeId": "e1"},
                {"name": "Contratto Beta", "from": "Owner Example", "status": "Completed",
                 "date": "4/1/2009", "page": 0, "envelopeId": "e2"},

                {"name": "Contratto servizi_Aziendatre Srl - Nometre Cognometre", "from": "Mittente Srl",
                 "status": "Completed", "date": "1/15/2008", "page": 3},
            ]
        )
    )
    (raw / "raw" / "contract-details.json").write_text(
        json.dumps(
            [
                {"envelopeId": "e1", "sender": {"name": "Owner Example", "email": "Titolare@esempio-invalid.example"},
                 "recipients": [
                     {"name": "Personauno Cognomeuno", "email": "Personauno.Cognomeuno@esempio-invalid.example", "role": "signer",
                      "status": "completed", "signedDateTime": "2009-03-02T10:00:00Z"},
                     {"name": "Ufficio HR", "email": "persona.n3@esempio-invalid.example", "role": "carbonCopie", "status": "completed"},
                 ]},
                {"envelopeId": "e2", "sender": {"name": "Owner Example", "email": "titolare@esempio-invalid.example"},
                 "recipients": [
                     {"name": "A. Cognomeuno", "email": "personauno.cognomeuno@esempio-invalid.example", "role": "signer", "status": "completed"},
                 ]},
            ]
        )
    )
    monkeypatch.setattr(sys, "argv", ["ds-l1-enrich.py"])
    ds1.main()
    return processed


def test_i_contratti_hanno_i_destinatari_veri(lettura):
    c = pd.read_parquet(lettura / "contracts.parquet").set_index("envelope_id")
    assert c.loc["e1", "recipients"] == "Personauno Cognomeuno, Ufficio HR"
    assert (
        c.loc["e1", "recipient_emails"]
        == "personauno.cognomeuno@esempio-invalid.example, persona.n3@esempio-invalid.example"
    )
    dettaglio = json.loads(c.loc["e1", "recipients_detail"])
    assert [(r["role"], r["signed"]) for r in dettaglio] == [
        ("signer", "2009-03-02"),
        ("carbonCopy", ""),
    ]
    assert c.loc["e1", "sender_email"] == "titolare@esempio-invalid.example"

    assert c.loc["", "recipients"] == "Aziendatre Srl, Nometre Cognometre"


def test_i_contatti_si_contano_per_email(lettura):
    k = pd.read_parquet(lettura / "contacts-docusign.parquet").set_index("email")

    assert k.loc["personauno.cognomeuno@esempio-invalid.example", "contract_count"] == 2
    assert k.loc["personauno.cognomeuno@esempio-invalid.example", "first_contract"] == "2009-03-01"
    assert k.loc["personauno.cognomeuno@esempio-invalid.example", "last_contract"] == "2009-04-01"
    nomi = pd.read_parquet(lettura / "contacts-docusign.parquet")["name"].tolist()
    assert "Nometre Cognometre" in nomi





def test_il_collegamento_aggancia_per_email_prima_che_per_nome(monkeypatch):
    monkeypatch.setattr(xs, "load_gdrive_data", lambda: None)
    finto = types.ModuleType("rq_manual_contacts")
    finto.extract_manual_contacts = lambda: None
    monkeypatch.setitem(sys.modules, "rq_manual_contacts", finto)
    merged = pd.DataFrame(
        [
            {
                "email": "personauno.cognomeuno@esempio-invalid.example",
                "name": "Personauno Cognomeuno",
            },
            {"email": "altro@esempio-invalid.example", "name": "Nomedue Altro"},
        ]
    )
    for bandiera in (
        "has_linkedin",
        "has_slack",
        "has_whatsapp",
        "has_docusign",
        "has_iphone",
        "has_notion",
        "has_chatgpt_mention",
        "has_gdrive",
    ):
        merged[bandiera] = False
    merged["docusign_contracts"] = 0

    for colonna in ("ds_last_contract", "ds_first_contract"):
        merged[colonna] = pd.array([pd.NaT] * len(merged), dtype="datetime64[ns, UTC]")

    ds = pd.DataFrame(
        [{"name": "A. V.", "email": "personauno.cognomeuno@esempio-invalid.example", "contract_count": 3,
          "first_contract": "2008-01-01", "last_contract": "2009-04-01"}]
    )
    ds["name_normalized"] = ds["name"].apply(xs.normalize_name_for_match)

    merged, _stats = xs.merge_contacts_phase2(merged, None, None, None, ds, None, None, None)
    personauno = merged[merged["email"] == "personauno.cognomeuno@esempio-invalid.example"].iloc[0]
    assert bool(personauno["has_docusign"]) and personauno["docusign_contracts"] == 3
    assert not merged[merged["email"] == "altro@esempio-invalid.example"].iloc[0]["has_docusign"]

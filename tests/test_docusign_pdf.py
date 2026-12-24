""






from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]/Contents 4 0 R"
    b"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n4 0 obj<</Length 44>>stream\n"
    b"BT /F1 18 Tf 10 100 Td (Bilancio 2025) Tj ET\nendstream endobj\n"
    b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
)


def _carica(nome: str, percorso: str):
    spec = importlib.util.spec_from_file_location(nome, ROOT / percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def _busta(eid, stato="completed", **altro):
    return {"envelopeId": eid, "status": stato, "emailSubject": f"Contratto {eid}", "sentDateTime": "2026-03-01T10:00:00Z",
            **altro}


def test_si_scaricano_i_contratti_una_volta_e_le_annullate_restano_un_elenco():
    l0 = _carica("ds_l0_pdf_piano", "tools/docusign/ds-l0-pdf.py")
    buste = [
        _busta("a"),
        _busta("b", "voided"),
        _busta("c", "sent"),
        _busta("d", purgeState="documents_and_metadata_queued"),
        _busta("e"),
    ]
    indice = pd.DataFrame([{"envelopeId": "e", "stato": "scaricato"}])
    fare, subito = l0.da_scaricare(buste, indice)
    assert [b["envelopeId"] for b in fare] == ["a", "c"]
    assert [(r["envelopeId"], r["stato"]) for r in subito] == [("d", "sparito")]


class _Sessione:
    def __init__(self, risposte):
        self.risposte = list(risposte)
        self.chiesti = []

    def get(self, url, params=None, timeout=None):
        self.chiesti.append(url)
        stato, corpo = self.risposte.pop(0)
        return SimpleNamespace(
            status_code=stato, content=corpo, text=corpo.decode("latin-1"), headers={}
        )


def test_lo_scarico_di_una_busta(tmp_path, monkeypatch):
    l0 = _carica("ds_l0_pdf_scarico", "tools/docusign/ds-l0-pdf.py")
    monkeypatch.setattr(l0.time, "sleep", lambda s: None)
    s = _Sessione([(429, b""), (200, PDF)])
    r = l0.scarica(_busta("a"), s, "https://eu.docusign.net", "acc", tmp_path)
    assert r["stato"] == "scaricato" and Path(r["percorso"]).read_bytes() == PDF
    assert s.chiesti[0].endswith("/envelopes/a/documents/combined"), "after the 429 it tries again"
    assert (
        l0.scarica(_busta("b"), _Sessione([(404, b"not found")]), "u", "acc", tmp_path)["stato"]
        == "sparito"
    )
    assert (
        l0.scarica(_busta("c"), _Sessione([(200, b"<html>")]), "u", "acc", tmp_path)["stato"]
        == "errore"
    )


def test_la_lettura_scrive_il_testo_e_chi_firma(tmp_path, monkeypatch):
    l1 = _carica("ds_l1_pdf_prova", "tools/docusign/ds-l1-pdf.py")
    pdf = tmp_path / "pdf" / "a.pdf"
    pdf.parent.mkdir()
    pdf.write_bytes(PDF)
    indice = tmp_path / "pdf" / "indice.parquet"
    pd.DataFrame(
        [{"envelopeId": "a", "status": "completed", "oggetto": "NDA Nomedue", "inviata": "2026-03-01T10:00:00Z",
          "cambiata": "", "percorso": str(pdf), "byte": len(PDF), "stato": "scaricato"}]
    ).to_parquet(indice)
    buste = tmp_path / "envelopes-api.json"
    buste.write_text(
        json.dumps(
            {"envelopes": [{"envelopeId": "a", "sender": {"userName": "Nomeuno", "email": "nomeuno@esempio.example"},
                            "recipients": {"signers": [{"name": "Nomedue Cognomedue", "email": "nomedue@esempio.example"}]}}]}
        )
    )
    for nome, valore in (
        ("INDICE", indice),
        ("BUSTE", buste),
        ("MEMORIA", tmp_path / "processed" / "pdf-testi.sqlite"),
        ("USCITA", tmp_path / "processed" / "contratti-testo.parquet"),
    ):
        monkeypatch.setattr(l1, nome, valore)
    monkeypatch.setattr(l1, "mark_last_run", lambda *a, **k: None)
    monkeypatch.setattr(l1, "firmatari", lambda: l1.__dict__["_firmatari_vero"](buste))
    l1.__dict__["_firmatari_vero"] = _carica(
        "ds_l1_pdf_firm", "tools/docusign/ds-l1-pdf.py"
    ).firmatari
    import sbk_config

    monkeypatch.setattr(sbk_config, "save_input_checkpoint", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["ds-l1-pdf.py"])
    assert l1.main() == 0
    uscita = pd.read_parquet(tmp_path / "processed" / "contratti-testo.parquet").iloc[0]
    assert "Bilancio 2025" in uscita["content_text"]
    assert (
        uscita["partecipanti"]
        == "Nomeuno <nomeuno@esempio.example>, Nomedue Cognomedue <nomedue@esempio.example>"
    )


def test_la_ricerca_prende_i_contratti(tmp_path, monkeypatch):
    from conftest import xs_index

    dest = tmp_path / "docusign" / "processed"
    dest.mkdir(parents=True)
    pd.DataFrame(
        [
            {"envelopeId": "a", "status": "completed", "oggetto": "NDA Nomedue", "inviata": "2026-03-01T10:00:00Z",
             "partecipanti": "Nomedue Cognomedue <nomedue@esempio.example>", "content_text": "Accordo di riservatezza fra le parti per la durata di tre anni, con penali in caso di violazione"},
            {"envelopeId": "b", "status": "sent", "oggetto": "Vuoto", "inviata": "", "partecipanti": "", "content_text": ""},
        ]
    ).to_parquet(dest / "contratti-testo.parquet")
    monkeypatch.setattr(xs_index, "DATA_ROOT", tmp_path)
    chunks = xs_index.chunk_docusign_contratti()
    assert [c.source_id for c in chunks] == ["docusign:a:0"]
    assert chunks[0].source_type == "docusign" and "NDA Nomedue" in chunks[0].context
    assert "docusign" in xs_index.SOURCE_DIRS and "docusign" in xs_index.ALL_SOURCES


def test_i_pdf_sono_collegati_a_giro_lettura_e_app():
    giro = _carica("xs_l0_refresh_ds", "tools/cross-source/xs-l0-refresh.py")
    nomi = [p.nome for p in giro.PIANO]
    assert nomi.index("docusign-pdf") == nomi.index("docusign") + 1
    import sorgenti

    assert ("docusign_pdf", "tools/docusign/ds-l1-pdf.py") in sorgenti.SORGENTI["docusign"].stadi_l1
    orch = _carica("xs_pipeline_run_ds", "tools/cross-source/xs-pipeline-run.py")
    assert orch.L1_SCRIPTS_BASE["docusign_pdf"].name == "ds-l1-pdf.py"
    assert "docusign_pdf" in orch.L1_INCREMENTAL
    sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))
    import sb_errori

    assert "docusign-pdf" in sb_errori.PASSI_GIRO
    assert sb_errori.sorgente_del_passo("docusign-pdf") == "docusign"


def test_una_busta_firmata_dopo_si_riprende():
    l0 = _carica("ds_l0_pdf_cambiata", "tools/docusign/ds-l0-pdf.py")
    indice = pd.DataFrame(
        [{"envelopeId": "a", "stato": "scaricato", "cambiata": "2026-01-01T10:00:00Z"},
         {"envelopeId": "b", "stato": "scaricato", "cambiata": "2026-01-01T10:00:00Z"}]
    )
    buste = [
        _busta("a", "completed", statusChangedDateTime="2026-02-01T10:00:00Z"),
        _busta("b", "sent", statusChangedDateTime="2026-01-01T10:00:00Z"),
    ]
    fare, _ = l0.da_scaricare(buste, indice)
    assert [b["envelopeId"] for b in fare] == ["a"], (
        "sent and then signed: the signed PDF is another one"
    )


def test_un_pdf_gia_sul_disco_si_segna_senza_riscaricarlo(tmp_path):
    l0 = _carica("ds_l0_pdf_disco", "tools/docusign/ds-l0-pdf.py")
    (tmp_path / "a.pdf").write_bytes(PDF)
    r = l0.scarica(_busta("a"), _Sessione([]), "u", "acc", tmp_path, gia_sul_disco=True)
    assert r["stato"] == "scaricato" and r["motivo"] == "already on disk"


def test_un_errore_di_rete_si_riprova(tmp_path, monkeypatch):
    import requests

    l0 = _carica("ds_l0_pdf_rete", "tools/docusign/ds-l0-pdf.py")
    monkeypatch.setattr(l0.time, "sleep", lambda s: None)

    class Rotta(_Sessione):
        def get(self, url, params=None, timeout=None):
            if not self.chiesti:
                self.chiesti.append(url)
                raise requests.exceptions.ConnectionError(
                    "Remote end closed connection without response"
                )
            return super().get(url, params, timeout)

    r = l0.scarica(_busta("a"), Rotta([(200, PDF)]), "u", "acc", tmp_path)
    assert r["stato"] == "scaricato"

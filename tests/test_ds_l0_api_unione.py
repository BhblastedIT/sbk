""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
_spec = importlib.util.spec_from_file_location(
    "ds_api", ROOT / "tools" / "docusign" / "ds-l0-api.py"
)
ds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ds)


def test_tiene_i_vecchi_che_l_api_non_restituisce(tmp_path, monkeypatch):
    meta = tmp_path / "contracts-metadata.json"
    meta.write_text(
        json.dumps(
            [
                {"name": "Contratto Aziendafinta X", "from": "Aziendafinta Srl"},
                {"name": "NDA Aziendauno Y", "from": "Aziendauno Srl"},
                {"name": "", "from": "vuoto"},
            ]
        )
    )
    monkeypatch.setattr(ds, "METADATA_FILE", meta)
    nuovi = [
        {"name": "NDA Aziendauno Y!", "envelopeId": "e1"},
        {"name": "Altro", "envelopeId": "e2"},
    ]
    out = ds.unisci_con_precedenti(nuovi)
    nomi = [r["name"] for r in out]
    assert nomi == ["NDA Aziendauno Y!", "Altro", "Contratto Aziendafinta X"], nomi


def test_senza_file_precedente_restano_i_nuovi(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "METADATA_FILE", tmp_path / "manca.json")
    assert ds.unisci_con_precedenti([{"name": "A", "envelopeId": "1"}]) == [
        {"name": "A", "envelopeId": "1"}
    ]


def test_stesso_nome_mittente_diverso_resta(tmp_path, monkeypatch):
    meta = tmp_path / "contracts-metadata.json"
    meta.write_text(json.dumps([{"name": "NDA", "from": "Aziendafinta Srl"}]))
    monkeypatch.setattr(ds, "METADATA_FILE", meta)
    out = ds.unisci_con_precedenti([{"name": "NDA", "from": "Aziendauno Srl", "envelopeId": "e1"}])
    assert len(out) == 2, "a contract of another account with the same subject does not disappear"

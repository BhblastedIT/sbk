""






from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
_spec = importlib.util.spec_from_file_location(
    "ds_api_incr", ROOT / "tools" / "docusign" / "ds-l0-api.py"
)
ds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ds)
import sbk_config  # noqa: E402

sys.path.insert(0, str(ROOT / "tools" / "cross-source"))


@pytest.fixture(autouse=True)
def cartelle(tmp_path, monkeypatch):
    raw = tmp_path / "docusign" / "raw"
    monkeypatch.setattr(ds, "OUT_DIR", raw)
    monkeypatch.setattr(ds, "ENVELOPES_FILE", raw / "envelopes-api.json")
    monkeypatch.setattr(ds, "DETAILS_FILE", raw / "contract-details.json")
    monkeypatch.setattr(ds, "METADATA_FILE", tmp_path / "docusign" / "contracts-metadata.json")
    monkeypatch.setattr(sbk_config, "LAST_RUNS_FILE", tmp_path / "last-runs.json")
    monkeypatch.setattr(ds.time, "sleep", lambda s: None)
    return tmp_path


def _busta(i: str, quando: str = "2026-11-20T10:00:00Z") -> dict:
    return {
        "envelopeId": i,
        "emailSubject": f"Contratto finto {i}",
        "status": "completed",
        "sentDateTime": quando,
        "completedDateTime": quando,
        "sender": {"userName": "Mittente Finto", "email": "mittente@esempio-it.example"},
        "recipients": {
            "signers": [
                {
                    "name": "Firmatario Finto",
                    "email": "firma@esempio-it.example",
                    "status": "completed",
                }
            ]
        },
    }


class Rete:
    ""

    def __init__(self, buste: list[dict]):
        self.buste, self.da = buste, []

    def post(self, url, data=None, timeout=None):
        return _Risposta({"access_token": "finto"})

    def get(self, url, headers=None, params=None, timeout=None):
        if url.endswith("/oauth/userinfo"):
            return _Risposta(
                {
                    "email": "x",
                    "accounts": [
                        {"account_id": "a1", "base_uri": "https://finto", "is_default": True}
                    ],
                }
            )
        self.da.append(params["from_date"])
        return _Risposta(
            {
                "envelopes": list(self.buste),
                "totalSetSize": len(self.buste),
                "endPosition": len(self.buste),
            }
        )


class _Risposta:
    status_code = 200
    headers: dict = {}

    def __init__(self, corpo):
        self.corpo = corpo

    def json(self):
        return self.corpo

    def raise_for_status(self):
        return None


@pytest.fixture
def rete(monkeypatch):
    r = Rete([_busta("e1"), _busta("e2")])
    monkeypatch.setattr(ds.requests, "post", r.post)
    monkeypatch.setattr(ds.requests, "get", r.get)
    monkeypatch.setattr(ds, "crea_jwt", lambda ik, uid: "jwt-finto")
    for k in ("DOCUSIGN_INTEGRATION_KEY", "DOCUSIGN_USER_ID"):
        monkeypatch.setenv(k, "finto")
    monkeypatch.setenv("DOCUSIGN_ACCOUNT_ID", "a1")
    return r


def _main(monkeypatch, *argomenti) -> int:
    monkeypatch.setattr(sys, "argv", ["ds-l0-api.py", *argomenti])
    return ds.main()


def _marche() -> dict:
    p = sbk_config.LAST_RUNS_FILE
    return json.loads(p.read_text()) if p.exists() else {}


def test_senza_marca_si_parte_dal_2015_e_poi_dall_ultimo_giro(rete, monkeypatch):
    assert _main(monkeypatch, "--incremental") == 0
    assert rete.da[-1] == ds.DAL_PRINCIPIO
    assert set(_marche()) == {"docusign", "docusign-dal-principio"}

    assert _main(monkeypatch, "--incremental") == 0
    attesa = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
    assert rete.da[-1] == f"{attesa}T00:00:00Z"


def test_il_giro_incrementale_fonde_e_non_perde_le_buste_non_rilette(rete, monkeypatch):
    assert _main(monkeypatch, "--incremental") == 0
    rete.buste = [
        _busta("e3", "2026-12-04T09:00:00Z")
    ]
    assert _main(monkeypatch, "--incremental") == 0
    salvate = json.loads(ds.ENVELOPES_FILE.read_text())["envelopes"]
    assert {e["envelopeId"] for e in salvate} == {"e1", "e2", "e3"}
    meta = json.loads(ds.METADATA_FILE.read_text())
    assert {r["envelopeId"] for r in meta} == {"e1", "e2", "e3"}


def test_la_prima_volta_del_giorno_si_riparte_dal_2015(rete, monkeypatch):
    ieri = (datetime.now() - timedelta(days=1)).isoformat()
    _main(monkeypatch, "--incremental")
    marche = _marche()
    marche["docusign-dal-principio"] = ieri
    sbk_config.LAST_RUNS_FILE.write_text(json.dumps(marche))
    assert _main(monkeypatch, "--incremental") == 0
    assert rete.da[-1] == ds.DAL_PRINCIPIO
    assert _marche()["docusign-dal-principio"] > ieri


def test_senza_il_file_delle_buste_si_riparte_dal_2015(rete, monkeypatch):
    _main(monkeypatch, "--incremental")
    ds.ENVELOPES_FILE.rename(ds.ENVELOPES_FILE.with_name("da-parte.json"))
    assert ds.partenza(None, True) == ds.DAL_PRINCIPIO


def test_since_esplicito_vince_e_senza_incremental_si_parte_dal_2015(rete, monkeypatch):
    _main(monkeypatch, "--incremental")
    assert ds.partenza("2026-06-01", True) == "2026-06-01T00:00:00Z"
    assert ds.partenza(None, False) == ds.DAL_PRINCIPIO


def test_un_giro_incrementale_non_scrive_la_marca_dal_principio(rete, monkeypatch):
    _main(monkeypatch, "--incremental")
    prima = _marche()["docusign-dal-principio"]
    _main(monkeypatch, "--incremental")
    assert _marche()["docusign-dal-principio"] == prima


def test_un_giro_fallito_non_scrive_nessuna_marca(rete, monkeypatch):
    def rotta(buste):
        raise RuntimeError("scrittura finta fallita")

    monkeypatch.setattr(ds, "scrivi", rotta)
    assert _main(monkeypatch, "--incremental") == 1
    assert _marche() == {}


def test_il_piano_passa_incremental_a_docusign():
    nome = "xs_l0_refresh_per_docusign"
    spec = importlib.util.spec_from_file_location(
        nome, ROOT / "tools" / "cross-source" / "xs-l0-refresh.py"
    )
    rf = importlib.util.module_from_spec(spec)
    sys.modules[nome] = rf
    spec.loader.exec_module(rf)
    passo = next(p for p in rf.PIANO if p.nome == "docusign")
    assert "--incremental" in passo.args

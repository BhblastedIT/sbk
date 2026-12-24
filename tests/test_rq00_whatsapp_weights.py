""







from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parents[1]
_TOOLS = _ROOT / "tools"
for _p in (_TOOLS, _TOOLS / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

_SPEC = importlib.util.spec_from_file_location(
    "rq00",
    _TOOLS / "cross-source" / "rq-00-weight-interactions.py",
)
rq00 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rq00)



def test_clamp_l1_weight_fuori_dominio():
    assert rq00._clamp_l1_weight(1.0) == 1.0
    assert rq00._clamp_l1_weight(0.5) == 0.5
    assert rq00._clamp_l1_weight(0.001) == 0.001

    assert rq00._clamp_l1_weight(None) == 1.0
    assert rq00._clamp_l1_weight(float("nan")) == 1.0
    assert rq00._clamp_l1_weight(0.0) == 1.0
    assert rq00._clamp_l1_weight(-0.3) == 1.0
    assert rq00._clamp_l1_weight(1.5) == 1.0
    assert rq00._clamp_l1_weight("ciao") == 1.0


def test_derive_participant_count():
    assert rq00._derive_participant_count(0.5) == 3
    assert rq00._derive_participant_count(0.25) == 5
    assert rq00._derive_participant_count(1.0) == 2
    assert rq00._derive_participant_count(0.00105) == 953


def test_peso_finale_per_caso():
    itype, w = rq00.whatsapp_interaction_weight(is_group=False, l1_weight_raw=1.0)
    assert itype == "wa_dm_1to1"
    assert w == pytest.approx(0.9)

    itype, w = rq00.whatsapp_interaction_weight(is_group=True, l1_weight_raw=0.5)
    assert itype == "wa_small_group"
    assert w == pytest.approx(0.4 * 0.5)

    itype, w = rq00.whatsapp_interaction_weight(is_group=True, l1_weight_raw=0.00105)
    assert itype == "wa_large_group"
    assert w == pytest.approx(0.15 * 0.00105)


    itype, w = rq00.whatsapp_interaction_weight(
        is_group=True, l1_weight_raw=0.5, participant_count=40
    )
    assert itype == "wa_large_group"


def test_gruppo_gigante_pesa_meno_di_gruppo_piccolo():
    _, small = rq00.whatsapp_interaction_weight(is_group=True, l1_weight_raw=0.5)
    _, big = rq00.whatsapp_interaction_weight(is_group=True, l1_weight_raw=0.00105)
    _, dm = rq00.whatsapp_interaction_weight(is_group=False, l1_weight_raw=1.0)
    assert dm > small > big > 0



def _write_wa_parquet(tmp_path: Path) -> Path:
    wa_dir = tmp_path / "whatsapp" / "processed"
    wa_dir.mkdir(parents=True)
    pd.DataFrame(
        {
            "from_name": ["Nomewaa", "Nomewab", "Nomewac", "Nomewad"],
            "to_name": ["Owner", "Owner", "Owner", "Owner"],
            "chat_name": ["Nomewaa", "Team", "BIG GROUP 3", "Family"],
            "timestamp": pd.to_datetime(["2009-08-01", "2009-08-02", "2009-08-03", "2009-08-04"]),
            "is_group": [False, True, True, True],
            "weight": [1.0, 0.5, 0.00105, float("nan")],
            "source": ["whatsapp"] * 4,
        }
    ).to_parquet(wa_dir / "interactions-whatsapp.parquet")
    return wa_dir


def test_process_whatsapp_usa_il_peso_l1(tmp_path, monkeypatch):
    wa_dir = _write_wa_parquet(tmp_path)
    monkeypatch.setattr(rq00, "WHATSAPP_DIR", wa_dir)

    out = rq00.process_whatsapp()
    assert len(out) == 4

    by_from = {r["from_addr"]: r for r in out.to_dict("records")}

    assert by_from["Nomewaa"]["interaction_type"] == "wa_dm_1to1"
    assert by_from["Nomewaa"]["weight"] == pytest.approx(0.9)

    assert by_from["Nomewab"]["interaction_type"] == "wa_small_group"
    assert by_from["Nomewab"]["weight"] == pytest.approx(0.2)

    assert by_from["Nomewac"]["interaction_type"] == "wa_large_group"
    assert by_from["Nomewac"]["weight"] == pytest.approx(0.0001575)


    assert by_from["Nomewad"]["interaction_type"] == "wa_small_group"
    assert by_from["Nomewad"]["weight"] == pytest.approx(0.4)


def test_process_whatsapp_senza_file(tmp_path, monkeypatch):
    monkeypatch.setattr(rq00, "WHATSAPP_DIR", tmp_path / "vuoto")
    assert rq00.process_whatsapp().empty

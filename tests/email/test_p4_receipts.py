""







from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest
import yaml

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, _TOOLS / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rec = _load("em_l1_receipts", "email/em-l1-receipts.py")

L0_COLS = ["id", "date", "from_addr", "subject", "body_text", "snippet"]


def _write_messages(root: Path, account: str, rows: list[dict]) -> Path:
    d = root / "emails" / account
    d.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    for c in L0_COLS:
        if c not in df.columns:
            df[c] = None
    df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce")
    p = d / "messages.parquet"
    df[L0_COLS].to_parquet(p, index=False)
    return p


def _rows() -> list[dict]:
    return [
        {
            "id": "r1",
            "date": "2026-07-01T10:00:00Z",
            "from_addr": "Stripe <receipt@stripe.com>",
            "subject": "Your receipt from Stripe",
            "body_text": "Amount paid $29.00. Thanks for your payment.",
            "snippet": "Your receipt from Stripe $29.00",
        },
        {
            "id": "r2",
            "date": "2026-07-02T10:00:00Z",
            "from_addr": "PayPal <service@paypal.it>",
            "subject": "Ricevuta del pagamento",
            "body_text": "Hai inviato €15,50 tramite PayPal.",
            "snippet": "Ricevuta del pagamento €15,50",
        },
        {

            "id": "r3",
            "date": "2026-07-03T10:00:00Z",
            "from_addr": "Shop <persona@shop.example>",
            "subject": "Order confirmation #A123",
            "body_text": "Total: €120,00 for your order.",
            "snippet": "Order confirmation Total €120,00",
        },
        {

            "id": "n1",
            "date": "2026-07-04T10:00:00Z",
            "from_addr": "Friend <friend@example.com>",
            "subject": "lunch tomorrow?",
            "body_text": "see you",
            "snippet": "see you",
        },
    ]


def _contract(tmp_path: Path, *, min_rows: int = 1) -> Path:
    doc = {
        "version": 1,
        "artifacts": {
            rec.ARTIFACT_ID: {
                "path": "finance/receipts.parquet",
                "tier": 1,
                "domain": "finance",
                "inventory_class": "curated",
                "rebuild_class": "rebuildable",
                "schema": {"columns": dict.fromkeys(rec.OUTPUT_COLUMNS, "str")},
                "sanity": {
                    "min_rows": min_rows,
                    "max_drop_pct": 50.0,
                    "sentinels": [
                        {"column": "message_id", "min_non_null_pct": 95.0},
                        {"column": "vendor", "min_non_null_pct": 80.0},
                    ],
                    "quota": {"min_present": 2},
                },
            }
        },
    }
    p = tmp_path / "artifacts-receipts.yaml"
    p.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return p


def test_build_receipts_parses(tmp_path):
    _write_messages(tmp_path, "aziendauno", _rows())
    cpath = _contract(tmp_path)
    receipt = rec.build(root=tmp_path, contract_path=cpath)
    assert receipt.status.value == "ok", receipt.detail
    assert receipt.records_seen == 3
    assert receipt.records_written == 3

    df = pd.read_parquet(rec._output_path(tmp_path)).set_index("message_id")
    assert df.loc["r1"]["amount"] == pytest.approx(29.0)
    assert df.loc["r1"]["currency"] == "USD"
    assert df.loc["r1"]["vendor"] == "Stripe"
    assert df.loc["r1"]["category"] == "saas"
    assert df.loc["r2"]["amount"] == pytest.approx(15.5)
    assert df.loc["r2"]["currency"] == "EUR"
    assert df.loc["r3"]["amount"] == pytest.approx(120.0)


def test_empty_confirmed(tmp_path):
    _write_messages(
        tmp_path,
        "aziendauno",
        [
            {
                "id": "x",
                "date": "2026-07-01T10:00:00Z",
                "from_addr": "a@example.com",
                "subject": "hi",
            }
        ],
    )
    cpath = _contract(tmp_path)
    receipt = rec.build(root=tmp_path, contract_path=cpath)
    assert receipt.status.value == "empty_confirmed"
    assert not rec._output_path(tmp_path).exists()


def test_write_guard_abort_blocks_write(tmp_path):
    _write_messages(tmp_path, "aziendauno", _rows())
    cpath = _contract(tmp_path, min_rows=10_000)
    receipt = rec.build(root=tmp_path, contract_path=cpath)
    assert receipt.status.value == "broken"
    assert not rec._output_path(tmp_path).exists()


def test_dry_run_no_write(tmp_path):
    _write_messages(tmp_path, "aziendauno", _rows())
    cpath = _contract(tmp_path)
    receipt = rec.build(root=tmp_path, contract_path=cpath, dry_run=True)
    assert receipt.status.value == "ok"
    assert not rec._output_path(tmp_path).exists()


def test_input_read_only(tmp_path):
    src = _write_messages(tmp_path, "aziendauno", _rows())
    mtime = src.stat().st_mtime
    cpath = _contract(tmp_path)
    rec.build(root=tmp_path, contract_path=cpath)
    assert src.stat().st_mtime == mtime


def test_output_under_root(tmp_path):
    _write_messages(tmp_path, "aziendauno", _rows())
    cpath = _contract(tmp_path)
    rec.build(root=tmp_path, contract_path=cpath)
    out = rec._output_path(tmp_path)
    assert str(out).startswith(str(tmp_path))
    assert out.parent.name == "finance"

""










from __future__ import annotations

import importlib.util
import inspect
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "tools" / "cross-source"
for p in (ROOT / "tools", CS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import rq_content_quality as cq  # noqa: E402
import rq_quality_signals as qs  # noqa: E402
import rq_type_detection as td  # noqa: E402

_SPEC = importlib.util.spec_from_file_location("rq03_f11", CS / "rq-03-type-detection.py")
rq03 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rq03)


def test_il_tipo_del_rapporto_non_ha_piu_il_ramo_col_modello():
    for nome in (
        "select_model",
        "should_escalate",
        "build_llm_prompt",
        "parse_llm_response",
        "SONNET_MODEL",
        "HAIKU_MODEL",
        "CLASSIFICATION_PROMPT",
    ):
        assert not hasattr(td, nome), nome
    firma = inspect.signature(td.classify_relationship).parameters
    for via in ("rules_only", "call_llm_fn", "composite_score", "interaction_samples"):
        assert via not in firma, via
    r = td.classify_relationship("x@ignoto.example", "X", {}, set(), interaction_count=10)
    assert (r["type"], r["method"], r["model_used"]) == ("unknown", "rules_fallback", None)


def test_rq03_non_legge_piu_la_posta_per_il_prompt():
    for nome in ("_load_email_messages", "_build_email_index", "_build_interaction_samples"):
        assert not hasattr(rq03, nome), nome
    testo = (CS / "rq-03-type-detection.py").read_text(encoding="utf-8")
    assert "filtered-messages" not in testo.replace("prima era `filtered-messages.parquet`", "")


def test_il_layer_c_della_qualita_dei_contenuti_e_tolto():
    for nome in (
        "extract_message_types_llm",
        "derive_relational_message_ratio",
        "derive_strategic_discussion_count",
        "MESSAGE_TYPE_PROMPT",
    ):
        assert not hasattr(cq, nome), nome


def _posta(cartella: Path, mittente: str) -> None:
    cartella.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "from_addr": [mittente],
            "to_addr": ["b@esempio.example"],
            "date": ["2026-12-01"],
            "body_text": ["un testo abbastanza lungo per contare"],
            "subject": ["oggetto"],
        }
    ).to_parquet(cartella)


def test_la_qualita_dei_contenuti_legge_le_caselle_vive_e_non_il_derivato_fermo(tmp_path):
    emails = tmp_path / "emails"
    _posta(emails / "filtered-messages.parquet", "vecchio@esempio.example")
    _posta(emails / "casella" / "messages.parquet", "vivo@esempio.example")
    df = cq._load_email_bodies(emails)
    assert list(df["from_addr"]) == ["vivo@esempio.example"]


def test_la_classificazione_dei_trascritti_e_tolta():
    assert not hasattr(qs, "_load_from_transcript_classifications")
    assert not (CS / "rq_transcript_quality.py").exists()
    import ast

    chiamate = {
        n.func.id
        for n in ast.walk(ast.parse(inspect.getsource(qs.load_quality_profiles)))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    assert "_load_from_transcript_classifications" not in chiamate

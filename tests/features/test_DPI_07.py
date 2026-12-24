""












from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "email"))





def _make_pdf(
    tmp_path: Path, text: str = "Hello world PDF content", filename: str = "test.pdf"
) -> Path:
    ""


    p = tmp_path / filename
    p.write_text(text)
    return p


def _make_txt(
    tmp_path: Path, text: str = "Hello world TXT content", filename: str = "test.txt"
) -> Path:
    ""
    p = tmp_path / filename
    p.write_text(text, encoding="utf-8")
    return p


def _make_csv(tmp_path: Path, filename: str = "data.csv") -> Path:
    ""
    p = tmp_path / filename
    p.write_text("name,age,city\nNomedra,30,Cittauno\nNomedrb,25,Cittadue\n", encoding="utf-8")
    return p


def _make_attachment_entry(
    path: str,
    ext: str = "pdf",
    sender: str = "test@example.com",
    timestamp: str = "2025-06-01T10:30:00+00:00",
    context: str = "Re: Test Subject",
    account: str = "aziendauno",
    size_bytes: int = 10000,
    filename: str | None = None,
) -> dict:
    ""
    return {
        "source": "email",
        "type": ext,
        "ext": ext,
        "path": path,
        "filename": filename or Path(path).name,
        "sender": sender,
        "timestamp": timestamp,
        "size_bytes": size_bytes,
        "context": context,
        "account": account,
    }





@pytest.fixture
def ext_mod():
    ""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "em_l1_extract_attachments",
        _TOOLS_DIR / "email" / "em-l1-extract-attachments.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod





class TestExtractTextFile:
    ""

    def test_txt_extraction(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "This is a test document with some content.")
        text, pages = ext_mod.extract_text_file(f)
        assert "test document" in text
        assert pages == 0

    def test_csv_extraction(self, ext_mod, tmp_path):
        ""
        f = _make_csv(tmp_path)
        text, pages = ext_mod.extract_text_file(f)
        assert "Nomedra" in text
        assert "name,age,city" in text
        assert pages == 0

    def test_large_text_truncated(self, ext_mod, tmp_path):
        ""
        big_text = "x" * (ext_mod.MAX_TEXT_CHARS + 1000)
        f = _make_txt(tmp_path, big_text)
        text, _ = ext_mod.extract_text_file(f)
        assert len(text) <= ext_mod.MAX_TEXT_CHARS

    def test_empty_file(self, ext_mod, tmp_path):
        ""
        f = tmp_path / "empty.txt"
        f.write_text("")
        text, _ = ext_mod.extract_text_file(f)
        assert text == ""





class TestFileSha256:
    ""

    def test_consistent_hash(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "Hello world")
        h1 = ext_mod.file_sha256(f)
        h2 = ext_mod.file_sha256(f)
        assert h1 == h2
        assert len(h1) == 64

    def test_different_content_different_hash(self, ext_mod, tmp_path):
        ""
        f1 = _make_txt(tmp_path, "Content A", "file1.txt")
        f2 = _make_txt(tmp_path, "Content B", "file2.txt")
        assert ext_mod.file_sha256(f1) != ext_mod.file_sha256(f2)





class TestSafeFilename:
    ""

    def test_special_chars_replaced(self, ext_mod):
        ""
        result = ext_mod.safe_filename("contratto (v2) — finale.pdf")
        assert "(" not in result or "_" in result
        assert len(result) <= 100

    def test_long_filename_truncated(self, ext_mod):
        ""
        long_name = "a" * 200 + ".pdf"
        result = ext_mod.safe_filename(long_name)
        assert len(result) <= 100





class TestExtractOneAttachment:
    ""

    def test_txt_extraction_full_flow(self, ext_mod, tmp_path):
        ""
        content = "This is an important contract document with detailed terms."
        f = _make_txt(tmp_path, content, "contract.txt")

        att = _make_attachment_entry(
            path=str(f),
            ext="txt",
            sender="persona.uno@example.com",
            context="Re: Contratto aggiornato",
            account="aziendauno",
        )

        msg_indexes = {"aziendauno": {str(f): "msg123"}}
        msg_stores = {
            "aziendauno": {
                "msg123": {
                    "subject": "Re: Contratto aggiornato",
                    "from_addr": "persona.uno@example.com",
                    "to_addr": "persona.n1@example.com",
                    "date": "2025-06-01T10:30:00",
                    "body_snippet": "Ecco il contratto aggiornato...",
                }
            }
        }

        result = ext_mod.extract_one_attachment(
            att, msg_indexes, msg_stores, 50 * 1024 * 1024, set()
        )

        assert result is not None
        assert result["_status"] != "failed" if "_status" in result else True
        assert result["message_id"] == "msg123"
        assert result["filename"] == "contract.txt"
        assert result["mime_type"] == "txt"
        assert "contract document" in result["text"]
        assert result["word_count"] > 0
        assert result["email_context"]["subject"] == "Re: Contratto aggiornato"
        assert result["email_context"]["sender"] == "persona.uno@example.com"
        assert result["email_context"]["to"] == "persona.n1@example.com"
        assert result["file_sha256"]
        assert result["account"] == "aziendauno"

    def test_missing_file_returns_none(self, ext_mod):
        ""
        att = _make_attachment_entry(path="/nonexistent/file.txt", ext="txt")
        result = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, set())
        assert result is None

    def test_unsupported_ext_returns_none(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "image data", "photo.png")
        att = _make_attachment_entry(path=str(f), ext="png")
        result = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, set())
        assert result is None

    def test_file_too_large_skipped(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "x" * 1000)
        att = _make_attachment_entry(path=str(f), ext="txt", size_bytes=1000)

        result = ext_mod.extract_one_attachment(att, {}, {}, 500, set())
        assert result is None

    def test_sha256_dedup(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "Same content everywhere")
        att = _make_attachment_entry(path=str(f), ext="txt")

        seen = set()
        r1 = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, seen)
        assert r1 is not None

        r2 = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, seen)
        assert r2 is None

    def test_empty_file_skipped(self, ext_mod, tmp_path):
        ""
        f = tmp_path / "empty.txt"
        f.write_bytes(b"")
        att = _make_attachment_entry(path=str(f), ext="txt")
        result = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, set())
        assert result is None

    def test_fallback_context_from_index(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "Some document content here for testing.")
        att = _make_attachment_entry(
            path=str(f),
            ext="txt",
            sender="test@example.com",
            context="Important Email Subject",
            account="aziendauno",
        )


        result = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, set())
        assert result is not None
        assert result["email_context"]["subject"] == "Important Email Subject"
        assert result["email_context"]["sender"] == "test@example.com"

    def test_extraction_error_returns_failed(self, ext_mod, tmp_path):
        ""
        f = tmp_path / "bad.pdf"
        f.write_bytes(b"not a real pdf")
        att = _make_attachment_entry(path=str(f), ext="pdf", account="aziendauno")

        result = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, set())

        if result is not None:
            assert result.get("_status") == "failed"





class TestOutputPath:
    ""

    def test_basic_path(self, ext_mod):
        ""
        p = ext_mod.output_path_for("aziendauno", "msg123", "contract.pdf")
        assert "aziendauno" in str(p)
        assert "msg123" in str(p)
        assert p.suffix == ".json"

    def test_special_chars_in_filename(self, ext_mod):
        ""
        p = ext_mod.output_path_for("aziendauno", "msg123", "contratto (v2) — finale.pdf")
        assert p.suffix == ".json"

        assert p.name





class TestLoadTopPersons:
    ""

    def test_loads_from_v3_scores_with_pids(self, ext_mod, tmp_path):
        ""
        import pandas as pd


        scores = pd.DataFrame(
            {
                "person": ["p_nomedra", "p_nomedrb", "p_nomedrc", "p_nomedrd"],
                "score_v3": [0.9, 0.8, 0.7, 0.6],
                "confidence": [0.9, 0.8, 0.7, 0.6],
            }
        )
        scores_path = tmp_path / "composite-scores-v3.parquet"
        scores.to_parquet(scores_path)


        contacts = pd.DataFrame(
            {
                "person_id": ["p_nomedra", "p_nomedrb", "p_nomedrc", "p_nomedrd"],
                "name": ["Nomedra", "Nomedrb", "Nomedrc", "Nomedrd"],
            }
        )
        enriched_dir = tmp_path / "enriched"
        enriched_dir.mkdir()
        contacts.to_parquet(enriched_dir / "contacts-merged.parquet")

        with (
            patch.object(ext_mod, "RQ_DIR", tmp_path),
            patch.object(ext_mod, "ENRICHED_DIR", enriched_dir),
        ):
            result = ext_mod.load_top_persons(2)

        assert len(result) == 2

        assert "p_nomedra" in result
        assert "p_nomedrb" in result
        assert result["p_nomedra"] == "Nomedra"
        assert result["p_nomedrb"] == "Nomedrb"

    def test_loads_from_v3_scores_with_names(self, ext_mod, tmp_path):
        ""
        import pandas as pd

        scores = pd.DataFrame(
            {
                "person": ["Nomedra", "Nomedrb", "Nomedrc"],
                "score_v3": [0.9, 0.8, 0.7],
                "confidence": [0.9, 0.8, 0.7],
            }
        )
        scores_path = tmp_path / "composite-scores-v3.parquet"
        scores.to_parquet(scores_path)

        contacts = pd.DataFrame(
            {
                "person_id": ["p_nomedra", "p_nomedrb"],
                "name": ["Nomedra", "Nomedrb"],
            }
        )
        enriched_dir = tmp_path / "enriched"
        enriched_dir.mkdir()
        contacts.to_parquet(enriched_dir / "contacts-merged.parquet")

        with (
            patch.object(ext_mod, "RQ_DIR", tmp_path),
            patch.object(ext_mod, "ENRICHED_DIR", enriched_dir),
        ):
            result = ext_mod.load_top_persons(2)

        assert len(result) == 2

        assert "p_nomedra" in result
        assert result["p_nomedra"] == "Nomedra"

    def test_person_filter(self, ext_mod, tmp_path):
        ""
        import pandas as pd

        scores = pd.DataFrame(
            {
                "person": ["p_nomedre_c", "p_nomedre_r", "p_nomedra"],
                "score_v3": [0.9, 0.8, 0.7],
                "confidence": [0.9, 0.8, 0.7],
            }
        )
        scores_path = tmp_path / "composite-scores-v3.parquet"
        scores.to_parquet(scores_path)

        contacts = pd.DataFrame(
            {
                "person_id": ["p_nomedre_c", "p_nomedre_r", "p_nomedra"],
                "name": ["Persona Uno", "Nomedre Cognomedrf", "Nomedra Cognomedrg"],
            }
        )
        enriched_dir = tmp_path / "enriched"
        enriched_dir.mkdir()
        contacts.to_parquet(enriched_dir / "contacts-merged.parquet")

        with (
            patch.object(ext_mod, "RQ_DIR", tmp_path),
            patch.object(ext_mod, "ENRICHED_DIR", enriched_dir),
        ):

            result = ext_mod.load_top_persons(10, person_filter="p_nomedre")

        assert len(result) == 2





class TestLoadAttachmentIndex:
    ""

    def test_loads_valid_index(self, ext_mod, tmp_path):
        ""
        idx = {
            "Nomedra": {
                "person_id": "p_nomedra",
                "sources": {"email": []},
                "totals": {},
                "total_count": 0,
            }
        }
        idx_file = tmp_path / "person-attachments-index.json"
        idx_file.write_text(json.dumps(idx))

        with patch.object(ext_mod, "ENRICHED_DIR", tmp_path):
            result = ext_mod.load_attachment_index()

        assert "Nomedra" in result
        assert result["Nomedra"]["person_id"] == "p_nomedra"

    def test_missing_index_returns_empty(self, ext_mod, tmp_path):
        ""
        with patch.object(ext_mod, "ENRICHED_DIR", tmp_path / "nonexistent"):
            result = ext_mod.load_attachment_index()
        assert result == {}





class TestExtractorRegistry:
    ""

    def test_all_extractable_exts_covered(self, ext_mod):
        ""
        for ext in ext_mod.EXTRACTABLE_EXTS:
            assert ext in ext_mod.EXTRACTORS, f"Missing extractor for '{ext}'"

    def test_extractors_are_callable(self, ext_mod):
        ""
        for ext, func in ext_mod.EXTRACTORS.items():
            assert callable(func), f"Extractor for '{ext}' is not callable"





class TestOutputFormat:
    ""

    def test_output_has_required_fields(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "Test document content for validation purposes.")
        att = _make_attachment_entry(
            path=str(f),
            ext="txt",
            sender="nomedra@example.com",
            context="Test Subject",
            account="aziendauno",
        )

        result = ext_mod.extract_one_attachment(
            att,
            {"aziendauno": {str(f): "msg456"}},
            {
                "aziendauno": {
                    "msg456": {
                        "subject": "Test Subject",
                        "from_addr": "nomedra@example.com",
                        "to_addr": "persona.n1@example.com",
                        "date": "2025-06-01",
                        "body_snippet": "Here is the doc...",
                    }
                }
            },
            50 * 1024 * 1024,
            set(),
        )

        assert result is not None
        required_fields = [
            "message_id",
            "filename",
            "mime_type",
            "file_size_bytes",
            "file_sha256",
            "text",
            "pages",
            "word_count",
            "extraction_method",
            "email_context",
            "person_ids",
            "account",
            "source_file",
            "extracted_at",
        ]
        for field in required_fields:
            assert field in result, f"Missing field: {field}"


        ec = result["email_context"]
        for sub in ["subject", "sender", "to", "date", "body_snippet"]:
            assert sub in ec, f"Missing email_context field: {sub}"

    def test_output_is_json_serializable(self, ext_mod, tmp_path):
        ""
        f = _make_txt(tmp_path, "Serialization test content here please.")
        att = _make_attachment_entry(path=str(f), ext="txt", account="aziendauno")
        result = ext_mod.extract_one_attachment(att, {}, {}, 50 * 1024 * 1024, set())
        assert result is not None

        serialized = json.dumps(result, ensure_ascii=False)
        assert len(serialized) > 0





class TestConstants:
    ""

    def test_extractable_exts_complete(self, ext_mod):
        ""
        expected = {"pdf", "docx", "doc", "xlsx", "xls", "csv", "txt", "pptx"}
        assert expected == ext_mod.EXTRACTABLE_EXTS

    def test_skip_exts_no_overlap(self, ext_mod):
        ""
        overlap = ext_mod.EXTRACTABLE_EXTS & ext_mod.SKIP_EXTS
        assert len(overlap) == 0, f"Overlap: {overlap}"

    def test_max_pages_reasonable(self, ext_mod):
        ""
        assert ext_mod.MAX_PAGES >= 50
        assert ext_mod.MAX_PAGES <= 500

    def test_max_text_chars_reasonable(self, ext_mod):
        ""
        assert ext_mod.MAX_TEXT_CHARS >= 100_000
        assert ext_mod.MAX_TEXT_CHARS <= 1_000_000
